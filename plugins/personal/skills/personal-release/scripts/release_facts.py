#!/usr/bin/env python3
"""Facts for the personal-release skill. Run from anywhere inside a repo.

Prints what a release decision needs: git state, tags, and for each component
the local build string, the last published release, the newest candidate, a
release in flight, an open release branch, what each stage holds and the commits
since the last published release. Then every version field found and its value,
CHANGELOG state, release tooling, and which platform surfaces the repo appears
to ship. Makes no recommendation (not even a bump level): the agent decides.

"Newest" is highest by version across all tags, and a candidate is never a
release. It only reads: it writes nothing and fetches nothing. What it couldn't
read from origin or GitHub it names, with why, and never guesses.

It is the plugin's own, never copied to a repo, and reads through the release
templates beside it.

Usage:
    release_facts.py                 # facts
    release_facts.py --next minor    # also print version.txt bumped by a level
"""

import json
import os
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import quote

sys.dont_write_bytecode = True  # neither the plugin nor the repo gets a __pycache__/
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "templates"))

import github  # noqa: E402
from build_info import Refusal, Repo, Tag, clean  # noqa: E402
from promote import Promote  # noqa: E402

RELEASE = re.compile(r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)$")
PRERELEASE = re.compile(r"-(rc|beta|alpha|pre|dev|snapshot)", re.IGNORECASE)
SKIP_DIRS = {"node_modules", ".git", "vendor", "target", "build", "dist", ".venv", "venv", "Pods", ".build", "DerivedData"}
MAX_COMMITS_LISTED = 30
MAX_TAGS_LISTED = 10
# what a read of GitHub can fail with, an answer of another shape included
UNREAD = (Refusal, OSError, ValueError, KeyError, TypeError)
STATES = {"draft": "draft Release", "prerelease": "pre-release", "published": "published"}


def quiet(command, **kwargs):
    """subprocess.run for a script that only reads: no prompt, and no index refresh."""
    if kwargs.get("input") is None:
        kwargs["stdin"] = subprocess.DEVNULL
    kwargs["env"] = dict(os.environ, GIT_OPTIONAL_LOCKS="0", GIT_TERMINAL_PROMPT="0", GH_PROMPT_DISABLED="1")
    return subprocess.run(command, **kwargs)


def git(*args, check=False):
    result = quiet(["git", *args], capture_output=True, text=True)
    if check and result.returncode:
        raise SystemExit(f"git {' '.join(args)} failed: {result.stderr.strip()}")
    return result.stdout.strip() if result.returncode == 0 else ""


# the tags and releases, read through the release templates

class FactsGitHub(github.GitHub):
    """GitHub, plus the one read no release script makes: what was last deployed to dev."""

    def dev_deployments(self, environment):
        """The latest deployments of any task, newest first, as (id, ref, commit). dev.yml's
        jobs make ones that aren't a promotion's, so deployments() passes over them."""
        path = f"repos/{self.name}/deployments?environment={quote(environment, safe='')}&per_page=30"
        listed = json.loads(self._gh([path], "GitHub can't be read"))
        return sorted(((int(d["id"]), d["ref"], d["sha"]) for d in listed), reverse=True)


class Unreadable:
    """In GitHub's place when origin doesn't name a repo: the read says why."""

    def __init__(self, refusal):
        self.refusal = refusal

    def releases(self):
        raise self.refusal


def connect(repo):
    try:
        found = github.connect(repo, quiet)
    except Refusal as refusal:
        return Unreadable(refusal)
    return FactsGitHub(found.name, quiet, found.host) if isinstance(found, github.GitHub) else found


def said(error):
    """One line for why something couldn't be read."""
    if isinstance(error, Refusal):
        return clean(f"{error.what}: {error.why}")
    return clean(f"{type(error).__name__}: {error}")


class Pushed(Repo):
    """A component's Repo whose version tags are only those in `only`, where that
    is given: a tag origin doesn't have isn't a release."""

    def __init__(self, root, run, name, only=None):
        super().__init__(root, run, name)
        self.only = only

    def tags(self):
        return [tag for tag in super().tags() if self.only is None or tag.name in self.only]


class Facts:
    """The tags and releases of every component, read and never written."""

    def __init__(self, repo, github):
        self.repo, self.github = repo, github

    # read once, for every component

    def read_origin(self):
        """Sets origin_tags ({name: object}, None when not read) and unread, why an
        origin's tags weren't."""
        self.origin_tags, self.unread = None, None
        self.has_origin = self.repo.has_origin()
        if not self.has_origin:
            return
        listed = self.repo.result("ls-remote", "--tags", "--refs", "origin")
        if listed.returncode != 0:
            error = listed.stderr.strip().splitlines()
            self.unread = clean(f"origin's tags couldn't be read: {' / '.join(error[-3:])}")
            return
        pairs = (line.split("\t", 1) for line in listed.stdout.splitlines() if "\t" in line)
        self.origin_tags = {ref[len("refs/tags/"):]: sha for sha, ref in pairs}

    def read_github(self):
        """Sets releases ({tag: Release}, None when not read), why not, and hidden,
        why drafts may be missing from them."""
        self.releases, self.why, self.hidden = None, None, None
        try:
            self.releases = self.github.releases()
        except UNREAD as error:
            self.why = said(error)
            return
        if self.releases is None:
            self.why = "origin isn't on GitHub" if self.has_origin else "there is no origin"
            return
        try:
            self.github.require_drafts("v0.0.0")  # saves nothing
        except UNREAD as error:
            self.hidden = said(error)

    def view(self, name):
        """(the component's repo, its tags on origin that aren't here, the names of
        its tags that are only here)."""
        if self.origin_tags is None:
            return Pushed(self.repo.root, self.repo.run, name), [], []
        listed = self.repo.git("for-each-ref", "--format=%(refname:lstrip=2) %(objectname)", "refs/tags")
        here = dict(line.split() for line in listed.splitlines())
        there = {}
        for each, sha in self.origin_tags.items():
            tag = Tag.parse(each)
            if tag and tag.component == name:
                there[each] = sha
        missing = [Tag.parse(each) for each, sha in there.items() if here.get(each) != sha]
        same = {each for each, sha in there.items() if here.get(each) == sha}
        unpushed = [tag.name for tag in Repo(self.repo.root, self.repo.run, name).tags() if tag.name not in there]
        return Pushed(self.repo.root, self.repo.run, name, same), missing, unpushed

    # the report

    def report(self):
        """Every line of the tags and releases sections."""
        self.read_origin()
        self.read_github()
        out = []
        try:
            names = list(self.repo.config()[0])
        except Refusal as refusal:
            names, out = ["."], ["== release.json", f"  {said(refusal)}", ""]
        self.shallow = self.repo.shallow()
        views = [self.view(name) for name in names]
        out += self.tag_lines(views)
        for view, missing, unpushed in views:
            out += ["", "== releases" if view.name == "." else f"== releases: {view.name}"]
            out += [f"  {line}" for line in self.component(view, missing, unpushed)]
        return out

    def tag_lines(self, views):
        out = ["== tags"]
        for view, missing, _ in views:
            ordered = sorted(view.tags() + missing, key=Tag.key, reverse=True)
            shown = " ".join(tag.name for tag in ordered[:MAX_TAGS_LISTED]) or "none"
            out.append(f"  {view.prefix}v-tags (newest first): {shown}")
        other = [name for name in self.repo.git("tag", "--list", "v[0-9]*").splitlines() if not Tag.parse(name)]
        rolling = [name for name in other if re.match(r"^v\d+(\.\d+)?$", name)]
        odd = [name for name in other if name not in rolling]
        if rolling:
            out.append(f"  rolling tags: {clean(' '.join(rolling[:MAX_TAGS_LISTED]))}")
        if odd:
            out.append(f"  tags not matching vMAJOR.MINOR.PATCH: {clean(' '.join(odd[:MAX_TAGS_LISTED]))}")
        if self.repo.rev("HEAD"):
            on_head = [name for name in self.repo.git("tag", "--points-at", "HEAD").splitlines()
                       if Tag.parse(name) or name in other]
            if on_head:
                out.append(f"  HEAD is tagged: {clean(' '.join(on_head))}")
        return out

    def component(self, view, missing, unpushed):
        """The lines of one component's releases section."""
        out = []
        try:
            stamp = view.stamp(label="debug")
            out.append(f"build string (a local build of this checkout): {clean(stamp['BUILD_VERSION'])} "
                       f"({stamp['BUILD_CODE']})")
        except Refusal as refusal:
            out.append(f"build string: not known: {said(refusal)}")

        # why the tags here may not be origin's: nothing that rests on all of them is said then
        stale = self.unread
        if missing:
            names = " ".join(tag.name for tag in sorted(missing, key=Tag.key, reverse=True)[:MAX_TAGS_LISTED])
            stale = f"origin has tags this checkout doesn't, or has them elsewhere: {names}"
            out.append(f"{stale} (git fetch --tags --force, then run this again)")
        elif stale:
            out.append(f"{stale}, so the tags here may be behind")
        if unpushed:
            out.append(f"tags only here, not on origin, and not counted: {' '.join(unpushed[:MAX_TAGS_LISTED])}")

        releases = [tag for tag in view.tags() if not tag.candidate]
        published, known = None, False
        if self.releases is None or stale:
            out.append(f"last published release: not checked: {self.why or stale}")
        elif self.hidden:
            # a token that isn't shown drafts: only a Release it sees as published is certain
            published = max((t for t in releases if t.name in self.releases
                             and self.releases[t.name].state == "published"), default=None)
            unsure = max((t for t in releases if t.name not in self.releases and not view.cut_here(t.name)
                          and (not published or published < t)), default=None)
            known = not unsure
            line = f"last published release: {published.name if published else 'none that this token sees'}"
            if unsure:
                line += f"; {unsure.name}, above it, has no Release this token sees, so it wasn't checked"
            out.append(line)
        else:
            published = max((t for t in releases if view.release_state(t, self.releases) == "published"), default=None)
            known = True
            out.append(f"last published release: {published.name if published else 'none'}")

        every = view.tags() + missing
        for label, candidate in (("newest release tag", False), ("newest candidate", True)):
            newest = max((tag for tag in every if tag.candidate == candidate), default=None)
            out.append(f"{label}: {newest.name + self.note(view, newest, missing) if newest else 'none'}")

        out.append(f"release in flight: {self.in_flight(view, stale)}")
        out.append(f"open release branch: {self.open_branch(view)}")
        out += self.stages(view)
        if self.repo.rev("HEAD"):
            out += self.since(view, published, known, releases)
        return out

    def note(self, view, tag, missing):
        """What GitHub says of a tag, in brackets, or nothing where that wasn't read."""
        if self.releases is None:
            return ""
        if tag.name in self.releases:
            return f" ({STATES[self.releases[tag.name].state]})"
        if self.hidden or tag.name in [other.name for other in missing]:
            return ""
        if view.cut_here(tag.name):
            return " (withdrawn: it has no GitHub Release)"
        return " (no GitHub Release, and tagged before cut.py, so it counts as published)"

    def in_flight(self, view, stale):
        why = self.why or stale or self.hidden or ("the clone is shallow" if self.shallow else None)
        if why:
            return f"not checked: {why}"
        try:
            waiting = github.in_flight(view, self.github, self.releases)
        except UNREAD as error:
            return f"not checked: {said(error)}"
        return " ".join(tag.name for tag in waiting) or "none"

    def open_branch(self, view):
        if not self.has_origin:
            return "not checked: there is no origin"
        try:
            found = view.release_branches()
        except Refusal as refusal:
            return f"not checked: {said(refusal)}"
        return ", ".join(f"{name} at {sha[:7]}" for name, sha in found.items()) or "none"

    def stages(self, view):
        if self.releases is None:
            return [f"what the stages hold: not checked: {self.why}"]
        try:
            config = view.component()
        except Refusal as refusal:
            return [f"what the stages hold: not checked: {said(refusal)}"]
        out = []
        for stage in config.stages:
            try:
                holds = self.holds(config.environment(stage), stage == "dev", view.name != ".")
            except UNREAD as error:
                holds = f"not checked: {said(error)}"
            out.append(f"stage {stage}: {holds}")
        return out

    def holds(self, environment, dev, component):
        """What a stage's GitHub environment last had deployed with success."""
        if dev:
            if component:  # dev.py's record: a job's own says success when it deployed nothing
                for deployment in self.github.deployments(environment, github.DEV_TASK) or ():
                    if self.github.succeeded(deployment.id) is not None:
                        return f"{clean(deployment.ref[:7])} (recorded by dev.yml)"
            for number, ref, commit in self.github.dev_deployments(environment):
                if self.github.succeeded(number) is not None:
                    return f"{clean(commit[:7])} (deployed from {clean(ref)})"
        else:
            deployments = self.github.deployments(environment) or ()
            tag, status = Promote(self.repo, self.github, None).holding(deployments)
            if tag:
                return clean(tag) + (" (submitted to a store)" if status == "submitted" else "")
        return "no successful deployment recorded"

    def since(self, view, published, known, releases):
        """The commits since the last published release, or, where that wasn't
        checked, since the newest release tag here, said so. On a release branch
        only its own line counts: a higher release from main isn't in it."""
        on_line = re.match(r"^release/(.+/)?v\d+(\.\d+)?$", view.git("branch", "--show-current").strip())
        where = ""
        if on_line:
            releases = [t for t in releases if view.is_ancestor(f"refs/tags/{t.name}", "HEAD")]
            where = " in this branch's history"
            if known:
                published = max((t for t in releases if view.release_state(t, self.releases) == "published"),
                                default=None)
        base = published if known else max(releases, default=None)
        if not base:
            what = "no release is published yet" if known else "there is no release tag here"
            return [f"commits since the last published release: {what}{where}"]
        span = f"refs/tags/{base.name}..HEAD"
        count = view.count(span)
        notes = [f"the last published release{where}" if known else
                 f"the newest release tag{where or ' here'}; whether it is published wasn't checked"]
        if view.name != ".":
            notes.append("counting the whole repo's commits")
        if self.shallow:
            notes.append("a shallow clone undercounts")
        elif not view.is_ancestor(f"refs/tags/{base.name}", "HEAD"):
            notes.append("not in HEAD's history")
        out = [f"commits since {base.name} ({'; '.join(notes)}): {count}"]
        log = view.git("log", "--no-merges", "--format=%h %s", f"-{MAX_COMMITS_LISTED}", span)
        out += [f"  {clean(line)}" for line in log.split("\n") if line]
        listed = int(view.git("rev-list", "--count", "--no-merges", span).strip())
        if listed > MAX_COMMITS_LISTED:
            out.append(f"  ... {listed - MAX_COMMITS_LISTED} more")
        return out


def tracked_files(root):
    # From the root, not the cwd: `git ls-files` lists paths relative to where it runs.
    # Bytes, decoded per path: -z prints names raw, and one that isn't UTF-8 would fail a text decode.
    result = quiet(["git", "-C", str(root), "ls-files", "-z"], capture_output=True)
    listed = [os.fsdecode(p) for p in result.stdout.split(b"\0") if p] if result.returncode == 0 else []
    if listed:
        paths = [root / p for p in listed]
    else:
        paths = [p for p in root.rglob("*") if p.is_file()]
    return [p for p in paths if p.is_file() and not SKIP_DIRS & set(p.relative_to(root).parts)]


def bump(version, level):
    match = RELEASE.match(version)
    if not match:
        raise SystemExit(f"version.txt holds {version!r}, not MAJOR.MINOR.PATCH")
    major, minor, patch = (int(p) for p in match.groups())
    if level == "major":
        return f"{major + 1}.0.0"
    if level == "minor":
        return f"{major}.{minor + 1}.0"
    if level == "patch":
        return f"{major}.{minor}.{patch + 1}"
    raise SystemExit("level must be patch, minor, or major")


def toml_section_value(text, section, key):
    in_section = False
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("["):
            in_section = stripped == f"[{section}]"
            continue
        if in_section:
            m = re.match(rf'{key}\s*=\s*"([^"]*)"', stripped)
            if m:
                return m.group(1)
    return None


def version_fields(root, files):
    """Yield (path, field, value, note) for every version field found."""
    for path in files:
        rel = path.relative_to(root).as_posix()
        name = path.name
        try:
            if name == "version.txt":
                yield rel, "(file)", path.read_text().strip(), "source of truth"
            elif name == "package.json":
                data = json.loads(path.read_text())
                notes = []
                if data.get("private"):
                    notes.append("private")
                if "vscode" in (data.get("engines") or {}):
                    notes.append("VS Code extension")
                if "version" in data:
                    yield rel, "version", str(data["version"]), ", ".join(notes)
            elif name == "pyproject.toml":
                value = toml_section_value(path.read_text(), "project", "version") \
                    or toml_section_value(path.read_text(), "tool.poetry", "version")
                if value:
                    yield rel, "project.version", value, ""
            elif name == "Cargo.toml":
                value = toml_section_value(path.read_text(), "package", "version")
                if value:
                    yield rel, "package.version", value, ""
            elif name == "pom.xml":
                text = re.sub(r"<parent>.*?</parent>", "", path.read_text(), flags=re.S)
                m = re.search(r"<version>([^<]+)</version>", text)
                if m:
                    yield rel, "<version>", m.group(1), ""
            elif name in ("build.gradle", "build.gradle.kts"):
                text = path.read_text()
                for key in ("versionName", "version"):
                    m = re.search(rf'^\s*{key}\s*=?\s*"([^"]+)"', text, re.M)
                    if m:
                        yield rel, key, m.group(1), ""
            elif name == "project.pbxproj":
                for value in sorted(set(re.findall(r"MARKETING_VERSION = ([^;]+);", path.read_text()))):
                    yield rel, "MARKETING_VERSION", value.strip('"'), ""
            elif name == "Info.plist":
                m = re.search(r"<key>CFBundleShortVersionString</key>\s*<string>([^<]+)</string>", path.read_text())
                if m:
                    yield rel, "CFBundleShortVersionString", m.group(1), ""
            elif name.endswith(".csproj"):
                m = re.search(r"<Version>([^<]+)</Version>", path.read_text())
                if m:
                    yield rel, "<Version>", m.group(1), ""
            elif name == "snapcraft.yaml":
                m = re.search(r"^version:\s*['\"]?([^'\"\n]+)", path.read_text(), re.M)
                if m:
                    yield rel, "version", m.group(1), ""
            elif rel.startswith("Formula/") and name.endswith(".rb"):
                m = re.search(r'^\s*version\s+"([^"]+)"', path.read_text(), re.M)
                if m:
                    yield rel, "version", m.group(1), "Homebrew formula"
        except (OSError, ValueError, UnicodeDecodeError) as exc:
            yield rel, "?", f"unreadable: {exc}", ""


def surfaces(root, files):
    names = {p.name for p in files}
    rels = [p.relative_to(root).as_posix() for p in files]
    found = []

    def has(pred):
        return any(pred(r) for r in rels)

    if "project.pbxproj" in names or has(lambda r: r.endswith("Info.plist")):
        found.append("iOS/Apple (CFBundleShortVersionString, CFBundleVersion)")
    if has(lambda r: r.endswith(("build.gradle", "build.gradle.kts"))) and has(lambda r: r.endswith("AndroidManifest.xml")):
        found.append("Android (versionName, versionCode)")
    for p in files:
        if p.name == "package.json":
            try:
                data = json.loads(p.read_text())
            except (OSError, ValueError):
                continue
            rel = p.relative_to(root).as_posix()
            if "vscode" in (data.get("engines") or {}):
                found.append(f"VS Code extension ({rel})")
            elif data.get("private"):
                found.append(f"web app / private package ({rel})")
            else:
                found.append(f"npm package ({rel})")
    if "pyproject.toml" in names:
        found.append("Python package (pyproject.toml)")
    if "Cargo.toml" in names:
        found.append("Rust crate (Cargo.toml)")
    if "pom.xml" in names:
        found.append("Maven artifact (pom.xml)")
    if has(lambda r: r.startswith("Formula/")) or has(lambda r: ".goreleaser" in r):
        found.append("Homebrew / GitHub Releases")
    if has(lambda r: Path(r).name.startswith("Dockerfile")):
        found.append("Docker / OCI image")
    if "snapcraft.yaml" in names or has(lambda r: r.endswith((".spec", "debian/control"))):
        found.append("Linux packages")
    if has(lambda r: r.endswith((".csproj", ".wxs", ".iss"))):
        found.append("Windows installer / .NET")
    if "go.mod" in names:
        found.append("Go module/binary (version via -ldflags at build)")
    return found


def main(argv):
    root = Path(git("rev-parse", "--show-toplevel") or ".").resolve()
    if not (root / ".git").exists():
        raise SystemExit("not inside a git repository")
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(errors="replace")
    files = tracked_files(root)
    # a repo with build_info.py has one build string; without it, builds may still be the earlier templates'
    earlier = not (root / "scripts/build_info.py").is_file()

    print("== git")
    branch = git("branch", "--show-current") or "(detached)"
    sha = git("rev-parse", "--short=7", "HEAD")
    dirty = bool(git("status", "--porcelain"))
    shallow = git("rev-parse", "--is-shallow-repository") == "true"
    build_code = git("rev-list", "--count", "HEAD")
    print(f"  branch: {branch}")
    line = re.match(r"^release/v(\d+)(?:\.(\d+))?$", branch)
    if line:
        kind = "minor line: patches only" if line.group(2) is not None else "major line: patches and minors"
        print(f"  release line: v{line.group(1)}{'.' + line.group(2) if line.group(2) is not None else ''} ({kind})")
    print(f"  head: {sha}")
    print(f"  working tree: {'dirty' if dirty else 'clean'}")
    print(f"  shallow clone: {'yes (commit counts undercount; fetch full history)' if shallow else 'no'}")
    if earlier:
        print(f"  buildCode (git rev-list --count HEAD): {build_code}")
    upstream = git("rev-parse", "--abbrev-ref", "@{upstream}")
    if upstream:
        ahead_behind = git("rev-list", "--left-right", "--count", f"{upstream}...HEAD").split()
        if len(ahead_behind) == 2:
            print(f"  vs {upstream}: behind {ahead_behind[0]}, ahead {ahead_behind[1]}")

    repo = Repo(root, quiet)
    print()
    try:
        print("\n".join(Facts(repo, connect(repo)).report()))
    except Refusal as refusal:
        print(f"== releases\n  not checked: {said(refusal)}")

    print("\n== version fields")
    fields = list(version_fields(root, files))
    source = next((v for p, f, v, _ in fields if p == "version.txt"), None)
    if not fields:
        print("  none found")
    for path, field, value, note in fields:
        flags = []
        if PRERELEASE.search(value):
            flags.append("has a pre-release/dev suffix")
        if "+" in value:
            flags.append("has +build metadata")
        if source and path != "version.txt" and value != source:
            flags.append(f"differs from version.txt ({source})")
        extra = "; ".join(x for x in [note, *flags] if x)
        print(f"  {path}: {field} = {value}" + (f"  [{extra}]" if extra else ""))
    if source is None:
        print("  no version.txt at the repo root")
    if source and earlier:
        suffix = ".dirty" if dirty else ""
        print(f"  build-version for HEAD: {source}+{sha}{suffix} ({build_code})")

    print("\n== changelog")
    changelog = root / "CHANGELOG.md"
    if changelog.exists():
        text = changelog.read_text()
        m = re.search(r"^## \[Unreleased\][^\n]*\n(.*?)(?=^## |\Z)", text, re.M | re.S)
        if m:
            entries = [l for l in m.group(1).splitlines() if l.strip().startswith(("-", "*"))]
            print(f"  ## [Unreleased]: {len(entries)} entr{'y' if len(entries) == 1 else 'ies'}")
        else:
            print("  no ## [Unreleased] section")
        latest = re.search(r"^## \[(v?\d[^\]]*)\]", text, re.M)
        print(f"  latest released heading: {latest.group(1) if latest else 'none'}")
    else:
        print("  no CHANGELOG.md")
    for directory in sorted({p.parent for p in files if p.parent.name == ".changelog"}):
        kinds, bare = {}, 0
        fragment_files = sorted(directory.glob("*.txt"))
        for frag in fragment_files:
            found = re.findall(r"^```release-note:([A-Za-z-]*)", frag.read_text(errors="replace"), re.M)
            bare += not found
            for kind in found:
                kinds[kind] = kinds.get(kind, 0) + 1
        blocks = ", ".join(f"{k} {n}" for k, n in sorted(kinds.items())) or "none"
        print(f"  {directory.relative_to(root).as_posix()}/: {len(fragment_files)} fragment file(s); "
              f"release-note blocks: {blocks}" + (f"; {bare} file(s) with no block" if bare else ""))

    print("\n== release tooling")
    rels = [p.relative_to(root).as_posix() for p in files]
    for rel in rels:
        if re.search(r"(^|/)bump[-_]version\.|(^|/)scripts/(changelog|cut|release|promote|branch|deploy|dev)\.py$", rel) \
                or re.match(r"\.github/workflows/(.*(release|backport|publish|deploy|changelog).*|cut|promote|branch|dev|build)\.ya?ml$", rel):
            print(f"  {rel}")
    for rel in rels:
        if rel.startswith(".github/workflows/") and rel.endswith((".yml", ".yaml")):
            text = (root / rel).read_text(errors="replace")
            depths = sorted(set(re.findall(r"fetch-depth:\s*(\d+)", text)))
            if "actions/checkout" in text:
                print(f"  {rel}: checkout fetch-depth {', '.join(depths) or 'default (1, shallow)'}")

    print("\n== surfaces")
    for s in surfaces(root, files) or ["none detected"]:
        print(f"  {s}")

    print("\n== contract versions in source (Regime 1, counts)")
    counts = {}
    for p in files:
        if p.suffix in {".png", ".jpg", ".pdf", ".zip", ".jar", ".lock"} or p.name.endswith(".min.js"):
            continue
        try:
            for hit in re.findall(r"/api/v\d+\b", p.read_text(errors="ignore")):
                counts[hit] = counts.get(hit, 0) + 1
        except OSError:
            continue
    if counts:
        for hit, n in sorted(counts.items()):
            print(f"  {hit}: {n}")
    else:
        print("  no /api/vN paths found")

    if len(argv) >= 2 and argv[0] == "--next":
        if not source:
            raise SystemExit("--next needs version.txt")
        print(f"\n== next\n  {argv[1]}: {source} -> {bump(source, argv[1])}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
