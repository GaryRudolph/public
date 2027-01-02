#!/usr/bin/env python3
"""What build is this? Copy to scripts/build_info.py.

The one place a build's label, SHA, dirty flag and build code are computed,
to the versioning standard's "Version and build". A Makefile, a CI step or an
IDE build phase calls it; cut.py and its siblings import it. Python 3.9's
standard library and git, nothing else.

    build_info.py [--component NAME] [--label debug|dev | --tag TAG] [--env | --field NAME]

Prints 0.2.1-debug+def5678 (146300). The label is "debug" unless the caller
says otherwise: dev.yml passes --label dev, release.yml passes --tag with the
tag it runs for. BUILD_LABEL and BUILD_TAG in the environment mean the same,
and a flag wins over both. --env prints every part as NAME=value lines that
can be appended to $GITHUB_ENV or $GITHUB_OUTPUT; --field prints one of them.

A repo with several components (.github/release.json) names the one being
built: --component, BUILD_COMPONENT, or the prefix of --tag. --env then ends
with BUILD_SUFFIX, what ends its run artifacts' names, and BUILD_COMPONENT.

components_touched() reads release.json's map, and says which components a
change touches: dev.py and changelog.py import it.

Exits 0, 1 when it refuses (nothing is printed on stdout), 2 on a bad
command line.
"""

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

NUMBER = r"(?:0|[1-9][0-9]*)"
VERSION = re.compile(rf"({NUMBER})\.({NUMBER})\.({NUMBER})")
STAGES = ("dev", "test", "staging", "beta", "prod")
BRANCH_ROOM = 99  # commits above the branch point that the build code has room for
# A component is "." (the root) or its folder: plain names, so it is safe in a path, a ref and a command
FOLDER = r"[A-Za-z0-9_](?:[A-Za-z0-9_-]|\.(?=[A-Za-z0-9_-]))*"
COMPONENT_PATH = rf"{FOLDER}(?:/{FOLDER})*"
SHARED_PATH = rf"\.?{FOLDER}(?:/\.?{FOLDER})*"  # a shared folder is only compared with, so .github/x may be one
# any component's release branch: release/v0.2, release/web/app/v0.2
RELEASE_BRANCH = re.compile(rf"release/(?:(?P<component>{COMPONENT_PATH})/)?v{NUMBER}\.{NUMBER}")
FIELDS = ("VERSION", "SHA", "BUILD_CODE", "BUILD_VERSION", "RELEASE", "COMMIT", "DIRTY")


class Refusal(Exception):
    """A precondition that doesn't hold. Nothing has been changed, unless `did` says.

    `what` finishes "Refused to ...:", `why` says why the precondition exists.
    `prompt` is for an agent, when one can fix it; `next` for the Owner.
    """

    def __init__(self, what, why, prompt=None, next=None, did="nothing"):
        super().__init__(what)
        self.what, self.why, self.prompt, self.next, self.did = what, why, prompt, next, did


def clean(text):
    """One safe line out of text this script didn't write (subjects, paths, errors).

    Drops control characters and newlines, hides credentials in URLs, and
    breaks the two forms the GitHub Actions runner reads as commands.
    """
    text = str(text).encode("utf-8", "replace").decode("utf-8")
    text = "".join(" " if c in "\r\n\t" else c for c in text)
    text = "".join(c for c in text if c.isprintable())
    text = re.sub(r"(://)[^/@\s]+@", r"\1***@", text)
    text = text.replace("##[", "## [")
    rest = text.lstrip()  # the runner reads an indented command too
    return f"{text[:len(text) - len(rest)]}: {rest[2:]}" if rest.startswith("::") else text


def flat_files(folder):
    """{name: path} for every file under a folder, which may hold no name twice:
    each build's artifact arrives in a folder of its own, and they ship as one list."""
    found = {}
    for path in sorted(Path(folder).rglob("*")):
        if not path.is_file():
            continue
        if path.name in found:
            raise Refusal(f"{Path(folder).name}/ holds {clean(path.name)} twice", "a Release's files are one flat list",
                          next="give each build's files their own names")
        found[path.name] = path
    return found


def parse_version(text):
    """(major, minor, patch) for a plain X.Y.Z, else None."""
    match = VERSION.fullmatch(text)
    return tuple(int(part) for part in match.groups()) if match else None


def version_text(version):
    return ".".join(str(part) for part in version)


def path_prefix(component):
    """What goes before a component's files, tags and branch version: "api/", or "" for the root."""
    return "" if component == "." else f"{component}/"


def release_branch_name(version, prefix=""):
    return f"release/{prefix}v{version[0]}.{version[1]}"


class Tag:
    """A release (vX.Y.Z, vX.Y.Z+N) or candidate (vX.Y.Z-rc.N) tag, with its
    component's folder and a "/" before it where that isn't the root.

    Ordered by version, never by date: -rc.N below its release, +N above it.
    Only one component's tags are compared.
    """

    PATTERN = re.compile(rf"(?:({COMPONENT_PATH})/)?v({NUMBER}\.{NUMBER}\.{NUMBER})"
                         rf"(?:-rc\.([1-9][0-9]*)|\+([1-9][0-9]*))?")

    def __init__(self, name, version, rc, build, component="."):
        self.name, self.version, self.rc, self.build, self.component = name, version, rc, build, component

    @classmethod
    def parse(cls, name):
        match = cls.PATTERN.fullmatch(name)
        if not match:
            return None
        component, version, rc, build = match.groups()
        return cls(name, parse_version(version), int(rc) if rc else None, int(build) if build else None,
                   component or ".")

    @property
    def semver(self):
        """The version an artifact of this tag reads: no prefix, no v, no +N."""
        return version_text(self.version) + (f"-rc.{self.rc}" if self.candidate else "")

    @property
    def candidate(self):
        return self.rc is not None

    def key(self):
        return (self.version, 0, self.rc) if self.candidate else (self.version, 1, self.build or 0)

    def __lt__(self, other):
        return self.key() < other.key()


class Component:
    """One component's entry in .github/release.json."""

    def __init__(self, stages=("dev", "prod"), auto=None, tag_publishes=False, name="."):
        self.stages, self.auto, self.tag_publishes, self.name = tuple(stages), auto, tag_publishes, name

    @property
    def environment_prefix(self):
        """What goes before a stage in this component's GitHub environment: "web-app-", or ""."""
        return "" if self.name == "." else self.name.replace("/", "-") + "-"

    @property
    def artifact_suffix(self):
        """What ends the name of this component's run artifacts: "@web-app", or "".
        No component's name holds "@", so dist-*@app never matches web-app's."""
        return "" if self.name == "." else "@" + self.name.replace("/", "-")

    def environment(self, stage):
        return self.environment_prefix + stage

    def after(self, reached, candidate):
        """What follows a tag that has reached `reached` (a stage, or None): the
        stage to promote it to next, "release" to cut one, or None. A candidate
        never goes to prod, and a release goes there in one promotion."""
        if not candidate:
            return None if reached == "prod" else "prod"
        done = STAGES.index(reached) if reached else 0
        later = [s for s in self.stages if STAGES.index(s) > done and s != "prod"]
        return later[0] if later else "release"


def read_config(text):
    """({name: Component}, {shared folder: [names]}) from release.json's text,
    None for a repo with no file: the root alone, with dev and prod."""
    if text is None:
        return {".": Component()}, {}

    def bad(why):
        return Refusal(".github/release.json can't be used", why,
                       prompt="Fix .github/release.json to the shape personal-release's design.md gives, "
                              "and merge it.")

    def plain(name, pattern):
        return (isinstance(name, str) and re.fullmatch(pattern, name)
                and not any(part.endswith(".lock") for part in name.split("/")))

    try:
        data = json.loads(text)
        entries, shared = data["components"].items(), data.get("shared", {}).items()
        if not entries:
            raise KeyError("components")
    except (ValueError, KeyError, TypeError, AttributeError):
        raise bad('it needs {"components": {".": {"stages": [...], "auto": ...}}}, and any "shared" is an object')

    components = {}
    for name, entry in entries:
        if name != "." and not plain(name, COMPONENT_PATH):
            raise bad(f"component '{clean(name)}' isn't \".\" or a plain folder path such as web/app: letters, "
                      "digits, '_', '-' and single dots, no leading '-', '.' or '/'")
        try:
            stages, auto = entry["stages"], entry.get("auto")
            publishes = entry.get("tag_publishes", False)
        except (KeyError, TypeError, AttributeError):
            raise bad(f"component {name} needs \"stages\" and \"auto\"")
        if not isinstance(stages, list) or not stages or stages != [s for s in STAGES if s in stages]:
            raise bad(f"stages must be a list from {', '.join(STAGES)}, in that order")
        allowed = ["test"] if "test" in stages else [None, "prod"] if stages == ["dev", "prod"] else [None]
        if auto not in allowed:
            raise bad("auto is test where stages has it, otherwise null (or prod when stages is just dev and prod)")
        if not isinstance(publishes, bool):
            raise bad("tag_publishes is true or false")
        components[name] = Component(stages, auto, publishes, name)

    if "." in components and len(components) > 1:
        raise bad('"." is the root, and only a repo\'s one component: with several, the root holds their index')
    seen = {}
    for name, component in components.items():
        inside = next((other for other in components if name.startswith(other + "/")), None)
        if inside:
            raise bad(f"{name} is inside {inside}: a component is a folder released on its own")
        # GitHub reads an environment's name without its case
        other = seen.setdefault(component.environment_prefix.lower(), name)
        if other != name:
            raise bad(f"{other} and {name} would share the GitHub environments "
                      f"{component.environment_prefix}<stage>: rename one")

    folders = {}
    for folder, linked in shared:
        # no ref is made of it, so unlike a component it may end in ".lock": a root uv.lock
        if not isinstance(folder, str) or not re.fullmatch(SHARED_PATH, folder):
            raise bad(f"shared folder '{clean(folder)}' isn't a plain folder path: no leading '/' or '-', "
                      "no '..', no trailing '/'")
        if not isinstance(linked, list) or not linked or any(
                not isinstance(name, str) or name not in components for name in linked):
            raise bad(f"shared folder {folder} lists the components that link it, each one in \"components\"")
        folders[folder] = linked
    return components, folders


def components_touched(paths, components, shared):
    """Which components `paths` touch, by release.json: {name: [folders]}, in its order.

    A component is its own folder and each "shared" folder that lists it; the
    folders given are those of them that a path is in, its own first. The root
    component holds every path. `components` is the names, as read_config()'s.
    """
    def holds(folder):
        if folder == ".":
            return bool(paths)
        return any(path == folder or path.startswith(f"{folder}/") for path in paths)

    found = {}
    for name in components:
        folders = [name] if holds(name) else []
        folders += [folder for folder, linked in shared.items() if name in linked and holds(folder)]
        if folders:
            found[name] = folders
    return found


class Repo:
    """What git and the repo's files say, for one component: its version.txt,
    tags and release branches. `name` is "." or its folder; the build code and
    main are the whole repo's."""

    def __init__(self, root, run=subprocess.run, name="."):
        self.root, self.run, self.name = Path(root), run, name

    @property
    def prefix(self):
        return path_prefix(self.name)

    @classmethod
    def here(cls, run=subprocess.run):
        repo = cls(Path.cwd(), run)
        top = repo.try_git("rev-parse", "--show-toplevel")
        if not top:
            raise Refusal("this isn't a git checkout", "versions and build codes come from git's history",
                          next="run it inside the repo")
        return cls(top.rstrip("\n"), run)

    # components

    def config(self):
        """read_config() of this checkout's .github/release.json."""
        return read_config(self.read(".github/release.json"))

    def pick(self, name=None):
        """This repo, seen as the component `name`. Without one, the only component there is.

        A name comes from an input or a tag, so it is checked against
        release.json before it goes near a path, a ref or a command.
        """
        components = self.config()[0]
        listed = ", ".join(components)
        if name is None:
            if len(components) > 1:
                raise Refusal("the component isn't named", "this repo releases several, each on its own",
                              next=f"name one of {listed}: --component, or -f component= on a workflow")
            name = next(iter(components))
        elif name not in components:
            raise Refusal(f"there is no component {clean(name)}", f".github/release.json lists {listed}",
                          next=f"name one of {listed}")
        return self if name == self.name else Repo(self.root, self.run, name)

    def for_tag(self, text, component=None):
        """(this repo as the component a tag input means, the tag's name or "latest").

        The tag says which component: api/v1.2.0, api/latest. A bare "latest"
        is `component`'s, or that of the component this is already seen as, or
        of the only one there is.
        """
        components = self.config()[0]
        head, _, last = text.rpartition("/")
        tag = Tag.parse(text)
        named = (head or None) if last == "latest" else tag.component if tag else None
        name = "latest" if last == "latest" else text
        seen = component or (self.name if self.name in components else None)
        if named and seen and named != seen:
            whose = "the root's" if named == "." else f"{clean(named)}'s"
            raise Refusal(f"{clean(text)} is {whose}, not {'the root' if seen == '.' else seen}'s",
                          "a tag names its component", next="give a tag of the component meant")
        chosen = named or seen
        if chosen is None and len(components) > 1:
            if last == "latest":
                raise Refusal("latest doesn't say which component", "this repo releases several",
                              next="name it: " + ", ".join(f"{each}/latest" for each in components))
            raise Refusal(f"there is no release or candidate tag {clean(text)}",
                          "a tag here is <component>/vX.Y.Z",
                          next="give one such as " + f"{next(iter(components))}/v0.1.0, or <component>/latest")
        if chosen == "." and "." not in components:
            raise Refusal(f"{clean(text)} names no component", "a tag here is <component>/vX.Y.Z",
                          next="give one of " + ", ".join(f"{each}/{clean(text)}" for each in components))
        return self.pick(chosen), name

    # git

    def result(self, *args):
        return self.run(["git", *args], cwd=str(self.root), capture_output=True, encoding="utf-8",
                        errors="surrogateescape")

    def git(self, *args):
        result = self.result(*args)
        if result.returncode != 0:
            words = [a for a in args if not a.startswith("-")]
            error = (result.stderr or result.stdout).strip().splitlines()
            raise Refusal(f"git {words[0] if words else args[0]} failed", clean(" / ".join(error[-3:])))
        return result.stdout

    def try_git(self, *args):
        result = self.result(*args)
        return result.stdout if result.returncode == 0 else None

    def branch(self):
        """The branch HEAD is on, or None when detached."""
        out = self.try_git("symbolic-ref", "-q", "--short", "HEAD")
        return out.strip() if out else None

    def rev(self, name):
        """The commit `name` points at, or None."""
        out = self.try_git("rev-parse", "-q", "--verify", f"{name}^{{commit}}")
        return out.strip() if out else None

    def short(self, rev):
        return self.git("rev-parse", "--short=7", rev).strip()

    def shallow(self):
        return self.git("rev-parse", "--is-shallow-repository").strip() == "true"

    def require_full_history(self, why="the build code counts every commit"):
        if self.shallow():
            raise Refusal("the clone is shallow", why,
                          next="run git fetch --unshallow (in a workflow, checkout with fetch-depth: 0)")

    def changes(self):
        """`git status --porcelain`, one line per change."""
        return self.git("status", "--porcelain", "--untracked-files=normal").splitlines()

    def changed_paths(self, since, until="HEAD"):
        """Every path the commits after `since` up to `until` changed, a commit at a
        time along main's line, so a change a later commit undid is still there."""
        listed = self.git("log", "-z", "--first-parent", "--diff-merges=first-parent", "--no-renames",
                          "--no-show-signature", "--name-only", "--format=", f"{since}..{until}")
        return sorted({path for path in listed.split("\0") if path})

    def touched(self, since, until="HEAD"):
        """components_touched() for the commits after `since` up to `until`."""
        components, shared = self.config()
        return components_touched(self.changed_paths(since, until), components, shared)

    # origin and its release branches

    def has_origin(self):
        return self.try_git("remote", "get-url", "origin") is not None

    def is_release_branch(self, name):
        """Whether `name` is a release branch of this component."""
        match = RELEASE_BRANCH.fullmatch(name)
        return bool(match) and (match.group("component") or ".") == self.name

    def release_branches(self):
        """{name: head} of the component's release branches on origin, which is what "open" means."""
        if not self.has_origin():
            return {}
        result = self.result("ls-remote", "--heads", "origin", "refs/heads/release/*")
        if result.returncode != 0:
            error = result.stderr.strip().splitlines()
            raise Refusal("origin can't be read", clean(" / ".join(error[-3:])),
                          next="fix the access to origin, then run it again")
        heads = (line.split("\t", 1) for line in result.stdout.splitlines() if "\t" in line)
        found = {ref[len("refs/heads/"):]: sha for sha, ref in heads}
        return {name: sha for name, sha in sorted(found.items()) if self.is_release_branch(name)}

    def have(self, commit, ref):
        """Make sure `commit` is here, fetching `ref` from origin when it isn't."""
        if self.rev(commit):
            return
        self.result("fetch", "-q", "--no-tags", "origin", ref)
        if not self.rev(commit):
            raise Refusal(f"{clean(ref)} can't be fetched", f"its commit {commit[:7]} isn't here",
                          next="run git fetch origin, then run it again")

    def is_ancestor(self, commit, of):
        result = self.result("merge-base", "--is-ancestor", commit, of)
        if result.returncode not in (0, 1):
            raise Refusal("git merge-base failed", clean(result.stderr.strip()))
        return result.returncode == 0

    def first_parents(self, rev):
        """`rev` and its first-parent history, newest first."""
        return self.git("rev-list", "--first-parent", rev).split()

    def own_commits(self, tip, line=None):
        """(commits, branch point): the first-parent commits above where `tip`
        left main, newest first, and that commit. On main: ([], tip)."""
        line = line or self.main_line()
        above = []
        for sha in self.first_parents(tip):
            if sha in line:
                return above, sha
            above.append(sha)
        raise Refusal("this commit doesn't come from main", "the build code counts from where a branch left main")

    def branch_of(self, tag):
        """The open release branch the tag was cut on, or None. None too when it
        can't be told: it only shapes a command a summary suggests."""
        commit = self.rev(f"refs/tags/{tag}")
        try:
            for name, head in self.release_branches().items():
                self.have(head, f"refs/heads/{name}")
                if commit in self.own_commits(head)[0]:
                    return name
        except Refusal:
            pass
        return None

    # tags

    def tags(self):
        """The component's version tags."""
        names = self.git("tag", "--list", f"{self.prefix}v*").splitlines()
        return sorted(tag for tag in map(Tag.parse, names) if tag and tag.component == self.name)

    def tags_by_commit(self):
        """{commit: [Tag, ...]} of the component's tags, the highest first."""
        listed = self.git("for-each-ref", "--format=%(refname:lstrip=2) %(objectname) %(*objectname)",
                          f"refs/tags/{self.prefix}v*")
        found = {}
        for line in listed.splitlines():
            name, *shas = line.split()
            tag = Tag.parse(name)
            if tag and tag.component == self.name:
                found.setdefault(shas[-1], []).append(tag)  # an annotated tag lists its commit last
        return {commit: sorted(tags, key=Tag.key, reverse=True) for commit, tags in found.items()}

    def tag_message(self, name):
        return self.git("for-each-ref", "--format=%(contents)", f"refs/tags/{name}")

    def cut_here(self, name):
        """Whether cut.py made the tag: its message carries the build. Fetch
        tags first: a checkout can leave one without its message."""
        return any(line.startswith("Build: ") for line in self.tag_message(name).splitlines())

    def release_state(self, tag, releases):
        """"published", "unpublished" (its Release is a draft or pre-release) or
        "withdrawn". `releases` is GitHub's {tag: Release}, or None when unread."""
        if releases is None:
            return "published"
        if tag.name in releases:
            return "published" if releases[tag.name].state == "published" else "unpublished"
        return "withdrawn" if self.cut_here(tag.name) else "published"  # else tagged before cut.py

    # files

    def read(self, name):
        """A file at the root, newlines as they are, or None when it isn't there."""
        path = self.root / name
        try:
            return path.read_bytes().decode("utf-8") if path.is_file() else None
        except UnicodeDecodeError:
            raise Refusal(f"{name} isn't UTF-8", "the release tooling reads and rewrites it")

    def version(self):
        """What the component's version.txt holds, as (major, minor, patch)."""
        path = f"{self.prefix}version.txt"
        text = self.read(path)
        if text is None:
            where = f"in {self.name}/" if self.prefix else "at the repo root"
            raise Refusal(f"there is no {path}", "it holds the version main is working toward",
                          next=f"create it {where} with that version, such as 0.1.0, and merge it")
        version = parse_version(text.strip())
        if version is None:
            raise Refusal(f"{path} holds '{clean(text.strip())}'", "it must be plain X.Y.Z: no v, no suffix",
                          prompt=f"Set {path} to the version main is working toward, as X.Y.Z, and merge it.")
        return version

    def offset(self):
        text = self.read("build-offset.txt")
        if text is None:
            return 0
        if not re.fullmatch(r"[0-9]+", text.strip()):
            raise Refusal(f"build-offset.txt holds '{clean(text.strip())}'", "it must be a whole number",
                          next="fix build-offset.txt")
        return int(text.strip())

    def component(self):
        """This component's entry in .github/release.json."""
        components = self.config()[0]
        if self.name not in components:
            what = "the root" if self.name == "." else self.name
            raise Refusal(f"{what} isn't a component here", f".github/release.json lists {', '.join(components)}",
                          next=f"name one of {', '.join(components)}")
        return components[self.name]

    # the build

    def main_line(self):
        """Every commit on main's first-parent history, the local main and origin's together."""
        refs = [ref for ref in ("refs/heads/main", "refs/remotes/origin/main") if self.rev(ref)]
        if not refs:
            raise Refusal("there is no main to count from", "the build code counts from where a branch left main",
                          next="run git fetch origin main (in a workflow, checkout with fetch-depth: 0)")
        return set(self.git("rev-list", "--first-parent", *refs).split())

    def count(self, rev):
        return int(self.git("rev-list", "--count", rev).strip())

    def build_code(self, rev="HEAD", capped=True):
        """The count at the branch point x 100, plus the commits above it, plus the offset."""
        self.require_full_history()
        own, point = self.own_commits(rev)
        above = len(own)
        if capped and above > BRANCH_ROOM:
            raise Refusal(f"this branch has {above} commits of its own", f"the build code has room for {BRANCH_ROOM}",
                          next="bring the branch back to main and cut from main")
        return self.count(point) * 100 + above + self.offset()

    def stamp(self, label=None, rev=None):
        """Every part of the build string, for HEAD and its tree, or for a commit.

        A labelled or final build that goes somewhere is held to the branch's
        room; a debug build isn't, since a long feature branch has to build.
        """
        commit = self.rev(rev or "HEAD")
        if not commit:
            raise Refusal("there is no commit yet", "the build string names one")
        dirty = rev is None and bool(self.changes())
        code = self.build_code(commit, capped=label not in ("debug", "dev"))
        release = version_text(self.version())
        version = f"{release}-{label}" if label else release
        sha = self.short(commit) + (".dirty" if dirty else "")
        return {"VERSION": version, "SHA": sha, "BUILD_CODE": str(code), "BUILD_VERSION": f"{version}+{sha}",
                "RELEASE": release, "COMMIT": commit, "DIRTY": "true" if dirty else "false"}

    def stamp_tag(self, name):
        """stamp() for a tag's own build: the tag must be at HEAD and match version.txt."""
        tag = Tag.parse(name)
        commit = self.rev(f"refs/tags/{name}") if tag and tag.component == self.name else None
        if not commit:
            raise Refusal(f"there is no tag {clean(name)}", "--tag names the release or candidate tag being built",
                          next="run git fetch --tags, then check the tag's name")
        if commit != self.rev("HEAD"):
            raise Refusal(f"{name} isn't at HEAD", "a tag's build is of the tag's commit",
                          next=f"check out {name}")
        if tag.version != self.version():
            raise Refusal(f"{self.prefix}version.txt holds {version_text(self.version())}, not {name}'s",
                          "a tag's build reads its version from version.txt", next="cut the tag again with cut.py")
        return self.stamp(label=f"rc.{tag.rc}" if tag.candidate else None)


def main(argv):
    parser = argparse.ArgumentParser(prog="build_info.py", allow_abbrev=False,
                                     description="Print this build's version, SHA and build code.")
    parser.add_argument("--component", help="the component being built, in a repo with several")
    who = parser.add_mutually_exclusive_group()
    who.add_argument("--label", choices=("debug", "dev"), help="debug is the default")
    who.add_argument("--tag", help="the release or candidate tag being built")
    show = parser.add_mutually_exclusive_group()
    show.add_argument("--env", action="store_true", help="every part, as NAME=value lines")
    show.add_argument("--field", choices=FIELDS, metavar="NAME", help="one part: " + ", ".join(FIELDS))
    args = parser.parse_args(argv)

    if args.tag == "":
        parser.error("--tag needs a tag's name")
    label, tag = args.label, args.tag
    if label is None and tag is None:
        label, tag = os.environ.get("BUILD_LABEL") or None, os.environ.get("BUILD_TAG") or None
        if label and tag:
            parser.error("BUILD_LABEL and BUILD_TAG are both set; set one, or pass --label or --tag")
        if label not in (None, "debug", "dev"):
            parser.error("BUILD_LABEL must be debug or dev")

    component = args.component or os.environ.get("BUILD_COMPONENT") or None

    try:
        if tag:
            repo, tag = Repo.here().for_tag(tag, component)
            parts = repo.stamp_tag(tag)
        else:
            repo = Repo.here().pick(component)
            parts = repo.stamp(label=label or "debug")
    except Refusal as refusal:
        print(f"Refused to stamp the build: {refusal.what}", file=sys.stderr)
        print(f"Why: {refusal.why}", file=sys.stderr)
        print(f"Did: {refusal.did}", file=sys.stderr)
        for name, value in (("Prompt", refusal.prompt), ("Next", refusal.next)):
            if value:
                print(f"{name}: {value}", file=sys.stderr)
        return 1

    if args.env:
        print("\n".join(f"{name}={parts[name]}" for name in FIELDS))
        if repo.name != ".":  # so a Makefile's own call, in the same build, says the same
            print(f"BUILD_SUFFIX={repo.component().artifact_suffix}")  # build.yml names its artifacts with it
            print(f"BUILD_COMPONENT={repo.name}")
    elif args.field:
        print(parts[args.field])
    else:
        print(f"{parts['BUILD_VERSION']} ({parts['BUILD_CODE']})")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
