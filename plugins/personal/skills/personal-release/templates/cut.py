#!/usr/bin/env python3
"""The cut: names a version, writes its changelog section, commits and tags.
Copy to scripts/cut.py, with build_info.py, github.py and changelog.py.

Implements "Cut", "Raising the working version" and "Components" of the
versioning standard; cut.yml runs it.

    cut.py --type rc|release|bump [--component NAME] [--level patch|minor|major|build]
           [--at REF] [--date YYYY-MM-DD] [--dry-run]
    cut.py --type rc|release|bump --components "api:minor web/app:patch" ...

rc tags a candidate, vX.Y.Z-rc.N. release tags vX.Y.Z. bump only raises
version.txt. --at is a branch, a tag or a commit, and the branch HEAD is on by
default. On main the level counts from the last published release,
version.txt wins when it is higher, and a release then commits the next patch
into version.txt. A tag or a commit main has moved past gets a release branch,
release/vX.Y, opened by the same push. On a release branch a cut is the next
patch, or with --level build the same version again, as vX.Y.Z+N. A cut on a
branch that isn't checked out is made in a throwaway worktree.

Nothing is cut on main while a release branch is open, and nothing while a
release is cut and not yet in prod, except on that release's own branch.

A repo with several components (.github/release.json) cuts each on its own,
with --component: its folder holds version.txt and the changelog, its tags are
api/vX.Y.Z and its release branch release/api/vX.Y, and the two locks above
are its own. --components cuts several on main at once, all of them or none:
one commit, one tag each. With more than three tags the rest are pushed three
at a time, since GitHub starts no workflow for more in one push.

It writes version.txt and the version fields that follow it (package.json,
pyproject.toml [project], Cargo.toml [package]), folds the .changelog/
fragments into the version's section, commits, tags, makes an empty draft
Release on GitHub and pushes the branch and the tag atomically. When that
fails it undoes what it made. It builds nothing and uploads nothing.

--dry-run shows what would happen and changes nothing. Exits 0, 1 when it
refuses, 2 on a bad command line.

Python 3.9's standard library, git, and gh for a repo on GitHub.
"""

import argparse
import contextlib
import datetime
import json
import os
import posixpath
import re
import shlex
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True  # a scripts/__pycache__/ would make the tree dirty

import changelog  # noqa: E402
from build_info import (BRANCH_ROOM, RELEASE_BRANCH, Refusal, Repo, Tag, clean, release_branch_name,  # noqa: E402
                        version_text)
from github import Summary, connect, in_flight, refused  # noqa: E402

LEVELS = ("patch", "minor", "major", "build")
SHOWN_COMMITS = 20
TAGS_A_PUSH = 3  # GitHub starts no workflow for tags when more than three arrive in one push


def bump(version, level):
    major, minor, patch = version
    return {"major": (major + 1, 0, 0), "minor": (major, minor + 1, 0), "patch": (major, minor, patch + 1)}[level]


def plural(count, word):
    return f"{count} {word}" if count == 1 else f"{count} {word}s"


# The version fields that follow version.txt, edited in place: the rest of each
# file is left byte-for-byte.

class Field:
    """One version field: its file, its value, and how to rewrite it."""

    def __init__(self, path, label, text, span):
        self.path, self.label, self.text, self.span = path, label, text, span
        self.value = text[span[0]:span[1]]

    def rewritten(self, version):
        return self.text[:self.span[0]] + version + self.text[self.span[1]:]


def package_json_field(path, text):
    try:
        data = json.loads(text)
    except ValueError:
        raise Refusal(f"{clean(path)} isn't valid JSON", "its version has to follow version.txt",
                      prompt=f"Fix {clean(path)} and merge it.")
    if not isinstance(data, dict) or "version" not in data:
        return None
    # The top-level "version" key: the first one at brace depth 1.
    depth, i, in_string = 0, 0, False
    while i < len(text):
        c = text[i]
        if in_string:
            if c == "\\":
                i += 2
                continue
            if c == '"':
                in_string = False
        elif c == '"':
            if depth == 1:
                match = re.compile(r'"version"\s*:\s*"([^"]*)"').match(text, i)
                if match:
                    return Field(path, "version", text, match.span(1))
            in_string = True
        elif c in "{[":
            depth += 1
        elif c in "}]":
            depth -= 1
        i += 1
    raise Refusal(f"{clean(path)}'s top-level version can't be located", "its version has to follow version.txt",
                  prompt=f'Make {clean(path)}\'s top-level "version" a plain string and merge it.')


def toml_field(path, text, section):
    current, offset = None, 0
    for line in text.splitlines(keepends=True):
        stripped = line.strip()
        if stripped.startswith("["):
            current = stripped
        elif current == f"[{section}]":
            match = re.match(r'(\s*version\s*=\s*")([^"]*)"', line)
            if match:
                return Field(path, f"[{section}] version", text, (offset + match.start(2), offset + match.end(2)))
        offset += len(line)
    return None


def version_fields(repo):
    """Every tracked field of the component that follows its version.txt. Vendored and built trees are
    left alone."""
    kinds = (("package.json", package_json_field),
             ("pyproject.toml", lambda path, text: toml_field(path, text, "project")),
             ("Cargo.toml", lambda path, text: toml_field(path, text, "package")))
    fields = []
    for name, read in kinds:
        listed = repo.git("ls-files", "-z", "--", name, f"*{name}").split("\0")
        for path in sorted(set(listed)):
            parts = path[len(repo.prefix):].split("/")
            if not path.startswith(repo.prefix) or parts[-1] != name or changelog.SKIP_DIRS & set(parts) \
                    or (repo.root / path).is_symlink():
                continue
            text = repo.read(path)
            field = read(path, text) if text is not None else None
            if field:
                fields.append(field)
    return fields


class Plan:
    """Everything a cut would do, worked out before it does any of it."""

    def __init__(self, **values):
        self.__dict__.update(values)


class Cut:
    def __init__(self, repo, github, today, script="scripts/cut.py", dated=False):
        """`today` dates a release's section; `script` and `dated` shape the command printed."""
        self.repo, self.github, self.today = repo, github, today
        self.script, self.dated = script, dated
        self.actions = os.environ.get("GITHUB_ACTIONS") == "true"
        self.retry = None  # what "run it again" means, where this cut is one of several

    # the commands a summary hands back

    def which(self):
        """How a command names the component: not at all for the root."""
        if self.repo.name == ".":
            return ""
        return f" -f component={self.repo.name}" if self.actions else f" --component {self.repo.name}"

    def command(self, kind, level, at=None):
        at = clean(at) if at else None  # a dispatch input, printed on a line of its own
        if self.actions:
            # a dispatch is on main unless told otherwise
            ref = f" -f {shlex.quote(f'at={at}')}" if at and at != "main" else ""
            return f"gh workflow run cut.yml -f type={kind} -f level={level}{self.which()}{ref} -f dry_run=false"
        ref = f" --at {shlex.quote(at)}" if at else ""
        date = f" --date {self.today}" if self.dated else ""
        return f"python3 {shlex.quote(self.script)} --type {kind} --level {level}{self.which()}{ref}{date}"

    def together_command(self, kind, pairs, at=None):
        listed = clean(" ".join(f"{name}:{level}" for name, level in pairs))
        at = clean(at) if at and at != "main" else None
        if self.actions:
            words = shlex.quote(f"components={listed}")
            ref = f" -f {shlex.quote(f'at={at}')}" if at else ""
            return f"gh workflow run cut.yml -f type={kind} -f {words}{ref} -f dry_run=false"
        ref = f" --at {shlex.quote(at)}" if at else ""
        date = f" --date {self.today}" if self.dated else ""
        return f"python3 {shlex.quote(self.script)} --type {kind} --components {shlex.quote(listed)}{ref}{date}"

    def promote_command(self, tag, stage):
        if self.actions:
            return f"gh workflow run promote.yml -f tag={tag} -f stage={stage} -f dry_run=false"
        script = posixpath.join(posixpath.dirname(self.script), "promote.py")
        return f"python3 {shlex.quote(script)} --tag {tag} --stage {stage}"

    def branch_command(self, action):
        if self.actions:
            return f"gh workflow run branch.yml -f action={action}{self.which()} -f dry_run=false"
        script = posixpath.join(posixpath.dirname(self.script), "branch.py")
        return f"python3 {shlex.quote(script)} --action {action}{self.which()}"

    def at_commit(self, at):
        """The commit a tag, a branch on origin or a revision names, or None."""
        commit = None
        for ref in (f"refs/tags/{at}", f"refs/remotes/origin/{at}", at):
            commit = commit or (None if ref.startswith("-") else self.repo.rev(ref))
        return commit

    def where_asked(self, at):
        repo = self.repo
        name, commit = at or repo.branch() or "HEAD", self.at_commit(at) if at else repo.rev("HEAD")
        return f"{clean(name)} ({repo.short(commit)})" if commit else clean(name) if at else "a repo with no commit"

    def asked(self, kind, level, at=None):
        which = "" if self.repo.name == "." else f" component={self.repo.name}"
        return f"type={kind} level={level}{which} at={self.where_asked(at)}"

    def asked_together(self, kind, pairs, at=None):
        listed = clean(" ".join(f"{name}:{level}" for name, level in pairs))
        return f"type={kind} components={listed} at={self.where_asked(at)}"

    # plan: reads only

    def plan(self, kind, level, at=None):
        """Refuse by the first precondition that doesn't hold, else return what apply() would do."""
        repo = self.repo
        # a dispatch is on main unless told otherwise, so a retry on a release branch names it
        here = repo.branch()
        said = at or (here if here and RELEASE_BRANCH.fullmatch(here) else None)
        again = self.retry or self.command(kind, level, said)
        where = self.github.name or repo.root.name
        if kind == "bump" and level not in ("minor", "major"):
            raise Refusal("a bump takes minor or major", "patch is where version.txt already is",
                          next=f"{self.command('bump', 'minor', said)} (or level major)")
        if level == "build" and kind != "release":
            raise Refusal("level=build cuts a release again", "a candidate that failed is cut again as the next rc.N",
                          prompt=f"In {where}, cut it at level=patch, which makes the next rc.N for a candidate:\n"
                                 f"{self.command(kind, 'patch', said)}")
        has_origin = self.sync(again)
        open_branches = repo.release_branches()
        branch, head = self.where_to_cut(at, open_branches, has_origin, where, again)
        if branch in open_branches:
            repo.have(head, f"refs/heads/{branch}")
        if branch and repo.branch() == branch and repo.rev("HEAD") != head:
            raise Refusal(f"{branch} isn't origin/{branch}", "the cut pushes it, so it starts from what is there",
                          next=f"bring {branch} level with origin/{branch} (pull, or PR what is only local), "
                               f"then {again}")
        if branch == "main" and level == "build":
            raise Refusal("level=build repeats a release on its release branch", "on main every cut is a new version",
                          prompt=f"In {where}, open a release branch at the release to cut again, with "
                                 f"{self.branch_command('open')}, PR the fix into it, then run\n"
                                 f"{self.command(kind, level, 'release/vX.Y')}")
        if branch != "main":
            if kind == "bump":
                raise Refusal("a bump is made on main", "a release branch's version comes from what is cut on it",
                              prompt=f"In {where}, raise the working version on main:\n"
                                     f"{self.command(kind, level, 'main')}")
            if level in ("minor", "major"):
                raise Refusal(f"level={level} isn't cut on a release branch",
                              "it is the next patch there, or with level=build the same version again",
                              prompt=f"In {where}, a release branch's cut takes level=patch:\n"
                                     f"{self.command(kind, 'patch', at or branch)}\n"
                                     f"A {level} release is cut from main, once no release branch is open.")
            self.require_no_main(head, branch, where, again)

        releases = self.github.releases()
        self.require_unlocked(branch, head, open_branches, releases, where, again)
        if releases is not None:
            self.require_ci(head, branch, where, again)
        with self.checkout(branch, head) as tree:
            return self.plan_in(tree, kind, level, at, branch, head, releases, has_origin, where, again)

    def sync(self, again):
        """origin as it is now, and a tree a cut may write. Returns whether there is an origin."""
        repo = self.repo
        has_origin = repo.has_origin()
        if has_origin:
            # --force: a rolling tag such as v1 moves on origin, and a release tag never does
            fetched = repo.result("fetch", "--tags", "--force", "origin")
            if fetched.returncode != 0:
                error = fetched.stderr.strip().splitlines()
                raise Refusal("origin can't be fetched", clean(" / ".join(error[-3:])),
                              next=f"fix the access to origin, then {again}")
        changes = repo.changes()
        if changes:
            listed = ", ".join(clean(line[3:]) for line in changes[:5]) + (", …" if len(changes) > 5 else "")
            raise Refusal("the tree has uncommitted changes",
                          "a cut commits only what it writes, and undoing a failed one resets the branch",
                          next=f"commit or remove {listed}, then {again}")
        repo.require_full_history()
        return has_origin

    def where_to_cut(self, at, open_branches, has_origin, where, again):
        """(branch, commit) that `at` names. The branch is None when the cut has to open one."""
        repo = self.repo
        here = repo.branch()
        main = repo.rev("refs/remotes/origin/main" if has_origin else "refs/heads/main")
        if at is None:
            if here != "main" and not (here and RELEASE_BRANCH.fullmatch(here)):
                on = f"on {clean(here)}" if here else "detached"
                raise Refusal(f"HEAD is {on}, not main or a release branch",
                              "a cut is made there, so every later build and cut sees it",
                              next=f"git switch main, then {again}")
            at = here
        named = clean(at)
        if at == "main":
            branch, commit = "main", main
        elif RELEASE_BRANCH.fullmatch(at):
            if not repo.is_release_branch(at):
                whose = RELEASE_BRANCH.fullmatch(at).group("component")
                raise Refusal(f"{named} is {clean(whose) if whose else 'the root'}'s release branch",
                              "a release branch is one component's, and its cut is that component's",
                              next="cut on main, or name the component the branch is for")
            if at not in open_branches:
                raise Refusal(f"there is no branch {named} on origin", "a release branch is open only while it is there",
                              prompt=f"In {where}, there is no {named} on origin. Open one at the release to fix with\n"
                                     f"{self.branch_command('open')}")
            branch, commit = at, open_branches[at]
        else:
            commit = self.at_commit(at)
            if not commit:
                raise Refusal(f"there is no branch, tag or commit {named}", "at= names where to cut", prompt=(
                    f"In {where}, nothing is called {named}. Find what was meant with git fetch --tags, then "
                    f"git branch -r and git tag --list '{repo.prefix}v*', and run the cut again with at= set to main, a release "
                    "branch, a version tag or a commit."))
            branch = next((name for name, head in open_branches.items() if head == commit), None)
            if not branch and commit == main:
                branch = "main"
            if not branch:
                on_main = main and commit in repo.first_parents(main)
                if not on_main and commit not in repo.tags_by_commit():
                    raise Refusal(f"{named} isn't a commit of main or of a version tag",
                                  "a release branch is opened where main has been, or where something was cut",
                                  prompt=f"In {where}, get what is on {named} to main through a pull request, or into "
                                         "an open release branch, then cut there.")
        if not has_origin and (branch != "main" or here != "main"):
            raise Refusal("there is no origin", "a release branch lives there, and a cut elsewhere than here is pushed",
                          next="add the origin, or cut on main from a checkout of main")
        return branch, commit

    def require_no_main(self, head, branch, where, again):
        """main is merged into a release branch last: nothing is cut after that."""
        repo = self.repo
        line = repo.main_line()
        point = repo.own_commits(head, line)[1]
        if line & set(repo.git("rev-list", head, f"^{point}").split()):
            name = clean(branch or "the commit")
            raise Refusal(f"main was merged into {name}",
                          "that merge comes last, or a tag on the branch would hold main's later work",
                          prompt=f"In {where}, main was merged into {name}, so nothing more is cut on it. Merge its "
                                 f"pull request into main, then run\n{self.branch_command('close')}\n"
                                 "For another fix, open a new release branch at the newest tag and PR it there.")

    def require_unlocked(self, branch, head, open_branches, releases, where, again):
        """One release branch at a time, nothing from main while it is open, and one release in flight."""
        others = [name for name in open_branches if name != branch]
        if others:
            other = others[0]
            why = (f"a candidate from main wouldn't have the fix on {other}" if branch == "main"
                   else "one release branch is open at a time")
            raise Refusal(f"{other} is open", why, prompt=(
                f"In {where}, bring {other} back to main: merge main into it, resolve the conflicts, keep main's "
                f"{self.repo.prefix}version.txt above the release, open its pull request labelled no-changelog "
                "and merge it once "
                f"green. Then run\n{self.branch_command('close')}\nand run the cut again:\n{again}"))
        waiting = in_flight(self.repo, self.github, releases)
        if branch != "main":  # a release's own branch may cut again: its history holds the release
            history = set(self.repo.first_parents(head))
            waiting = [tag for tag in waiting if self.repo.rev(f"refs/tags/{tag.name}") not in history]
        if waiting:
            name = waiting[0].name
            raise Refusal(f"{name} isn't in prod yet", "one release is in flight at a time", prompt=(
                f"In {where}, {name} is cut and not in prod, so nothing else is cut until it is. With the Owner's "
                f"word, promote it with\n{self.promote_command(name, 'prod')}\n(with no promote.yml, publish its "
                f"GitHub Release once it has shipped), or the Owner withdraws it, by deleting that Release. Then "
                f"run\n{again}\nA fix to {name} itself is cut on a release branch opened at it:\n"
                f"{self.branch_command('open')} {'-f tag=' if self.actions else '--tag '}{name}"))

    def require_ci(self, head, branch, where, again):
        state, url = self.github.ci(head)
        released = branch not in (None, "main")
        if state == "missing" and released:
            # a squash merge has no run of its own there: read the one on the pull request it merged
            for pull in self.github.pulls(base=branch):
                if pull.merged and pull.merge_sha == head:
                    state, url = self.github.ci(pull.head)
                    break
        if state == "passed":
            return
        short = self.repo.short(head)
        on = f"{branch} at {short}" if released else f"main at {short}" if branch else short
        why = "only a commit that passed ci.yml is cut"
        at = f" ({clean(url)})" if url else ""
        if state == "running":
            raise Refusal(f"ci.yml is still running on {short}", why, next=f"wait for it{at}, then {again}")
        if state == "failed":
            fix = f"a PR into {branch}" if released else "a PR"
            raise Refusal(f"ci.yml failed on {short}", why, prompt=(
                f"In {where}, ci.yml failed on {on}{at}. Fix it in {fix} and merge it once green. "
                f"Then run\n{again}"))
        how = (f"A release branch's commit is read through the pull request that merged it into {branch}, so put the "
               "change through one, and have ci.yml run on pull requests into release branches."
               if released else
               "It runs on main's head when dev.yml or release.yml calls it as their ci job, or when ci.yml has a "
               "push trigger on main. Find out why it didn't, fix that or re-run it, and wait for it to pass.")
        raise Refusal(f"ci.yml hasn't run on {short}", why, prompt=(
            f"In {where}, no run of ci.yml covers {on}. {how} Then run\n{again}"))

    @contextlib.contextmanager
    def checkout(self, branch, head):
        """The files a cut reads and writes: this checkout when it is the branch
        being cut, else a worktree of `head` that is removed afterwards."""
        if branch and self.repo.branch() == branch:
            yield self.repo
            return
        with tempfile.TemporaryDirectory() as scratch:
            path = Path(scratch).resolve() / "cut"  # macOS: /var is a link to /private/var
            self.repo.git("worktree", "add", "-q", "--detach", str(path), head)
            try:
                yield Repo(path, self.repo.run, self.repo.name)
            finally:
                self.repo.try_git("worktree", "remove", "--force", str(path))

    def nearest(self, head, releases, to_repeat=False):
        """The candidate or release tag a release branch's cut counts from: the
        first on `head`'s first-parent history. A withdrawn candidate is passed
        over, and `to_repeat`, for level=build, passes over one cut on the
        branch too: it was a trial of the fix."""
        tagged = self.repo.tags_by_commit()
        line = self.repo.main_line() if to_repeat else ()
        for commit in self.repo.first_parents(head):
            for tag in tagged.get(commit, ()):
                if tag.candidate and to_repeat and commit not in line:
                    continue
                if not (tag.candidate and self.repo.release_state(tag, releases) == "withdrawn"):
                    return tag
        return None

    def plan_in(self, tree, kind, level, at, branch, head, releases, has_origin, where, again):
        """The rest of the plan, read from the files at `head`."""
        repo = self.repo
        prefix = repo.prefix
        config = tree.component()
        version = tree.version()
        current = version_text(version)
        fields = version_fields(tree)
        differ = [f"{clean(f.path)} {f.label} is {clean(f.value)}" for f in fields if f.value != current]
        if differ:
            raise Refusal("the version fields are out of step with version.txt", "one cut writes them all",
                          prompt=f"In {where}, {prefix}version.txt holds {current} but {'; '.join(differ)}. Make "
                                 f"them match it, open a PR and merge it once green. Then run\n{again}")
        if kind != "bump":
            self.require_changelog(tree, where, again)

        tags = repo.tags()
        release_tags = [tag for tag in tags if not tag.candidate]
        states = {tag.name: repo.release_state(tag, releases) for tag in release_tags}
        published = max((tag for tag in release_tags if states[tag.name] == "published"), default=None)
        nearest, build = None, None
        if branch == "main":
            bumped = bump(published.version if published else (0, 0, 0), level)
            if kind == "bump":
                target = bumped
                if target <= version:
                    raise Refusal(f"{prefix}version.txt already holds {current}", "a bump only raises it",
                                  next=f"nothing, unless a higher level is meant: {self.command(kind, 'major')}")
            else:
                target = max(bumped, version)
            highest = max(release_tags, default=None)
            if highest and target <= highest.version:
                raise Refusal(f"{version_text(target)} isn't above {highest.name}",
                              "a version that has a release tag is never cut again from main",
                              next=f"choose a higher level, or raise {prefix}version.txt: "
                                   f"{self.command('bump', 'minor')}")
        else:
            nearest = self.nearest(head, releases)
            if level == "build":
                repeated = self.nearest(head, releases, to_repeat=True)
                patch = self.command(kind, "patch", at or branch)
                target, build = self.again(repeated, release_tags, states, config, where, again, patch)
            else:
                target = version if not nearest else nearest.version if nearest.candidate else \
                    bump(nearest.version, "patch")
                if not (nearest and nearest.candidate):  # a withdrawn release keeps its tag: go past it
                    while {states[t.name] for t in release_tags if t.version == target} == {"withdrawn"}:
                        target = bump(target, "patch")
                taken = max((t for t in release_tags if t.version == target), default=None)
                if taken:
                    raise Refusal(f"{taken.name} is already tagged", "a version tag is never moved or made twice",
                                  prompt=f"In {where}, {taken.name} is tagged and isn't in this branch's history. "
                                         f"Close the branch, open one at {taken.name}, PR the fix into it, "
                                         f"then run\n{again}")

        text = version_text(target)
        tag = None
        if kind == "rc":
            number = 1 + max((t.rc for t in tags if t.candidate and t.version == target), default=0)
            tag = f"{prefix}v{text}-rc.{number}"
        elif kind == "release":
            tag = f"{prefix}v{text}+{build}" if build else f"{prefix}v{text}"
        if tag and releases and tag in releases:
            raise Refusal(f"GitHub already has a Release for {tag}, which isn't tagged",
                          "the cut makes that Release itself, and would delete it if the push failed",
                          next=f"delete the Release {tag} on GitHub, then {again}")

        opens = branch is None
        if opens:
            branch = release_branch_name(target, prefix)
        own, point = ([], head) if branch == "main" else repo.own_commits(head)
        if len(own) >= BRANCH_ROOM:
            raise Refusal(f"{branch} has no room for another commit", f"the build code has room for {BRANCH_ROOM}",
                          prompt=f"In {where}, {branch} has {len(own)} commits of its own. Merge its pull request into "
                                 f"main, close it, and cut from main.")
        # the new commit is one above HEAD: the next on main, or the next on the branch
        count = (repo.count(head) + 1) * 100 if branch == "main" else repo.count(point) * 100 + len(own) + 1

        version_txt = tree.read(f"{prefix}version.txt")
        writes = {f"{prefix}version.txt": version_txt.replace(current, text, 1)}
        writes.update({field.path: field.rewritten(text) for field in fields})
        deletes, notes, section = [], "", None
        if kind != "bump":
            withdrawn = {t.version for t in release_tags if states[t.name] == "withdrawn"}
            withdrawn -= {t.version for t in release_tags if states[t.name] != "withdrawn"}
            if build:
                withdrawn.add(target)  # cut again, it keeps its section
            folder = tree.root / repo.name  # the root's is the whole repo, a component's only its own
            try:
                changed, removed, _ = changelog.release(
                    folder, text, self.today if kind == "release" else None,
                    [version_text(v) for v in withdrawn], prefix=prefix)
            except changelog.Problem as problem:
                raise self.bad_changelog([clean(prefix + e) for e in problem.errors[:-1]], where, again)
            for path, content in changed.items():
                writes[path.relative_to(tree.root).as_posix()] = content
            deletes = [path.relative_to(tree.root).as_posix() for path in removed]
            # the component's own changelog names the section and fills the draft Release
            first = folder / "CHANGELOG.md"
            first = first if first in changed else changelog.targets(folder)[0]
            label = changelog.release_label(first.read_text(encoding="utf-8"), text)
            section = label[3:]
            heading = re.search(rf"^{re.escape(label)}[^\n]*$", changed[first], re.M)
            notes = re.split(r"^## ", changed[first][heading.end():], flags=re.M)[0].strip()

        writes = {path: content for path, content in writes.items()
                  if content.encode("utf-8") != (tree.root / path).read_bytes()}
        next_version, bump_writes = None, {}
        if kind == "release" and branch == "main":
            next_version = version_text(bump(target, "patch"))
            bump_writes = {f"{prefix}version.txt": version_txt.replace(current, next_version, 1)}
            bump_writes.update({field.path: field.rewritten(next_version) for field in fields})
        for path in [*writes, *deletes, *bump_writes]:
            if tree.try_git("--literal-pathspecs", "ls-files", "--error-unmatch", "--", path) is None:
                raise Refusal(f"{clean(path)} isn't tracked by git", "a failed cut couldn't put it back",
                              next=f"commit it or remove it, then {again}")

        since, unit = published if branch == "main" else nearest, "Commits"
        if kind == "release":
            candidate = max((t for t in tags if t.candidate and t.version == target), default=None)
            if branch == "main":
                unit, since = "Untested", candidate or published
            elif not nearest or nearest.candidate:
                unit = "Untested"
        span = f"refs/tags/{since.name}..{head}" if since else head
        log = repo.git("log", f"-n{SHOWN_COMMITS}", "--abbrev=7", "--format=%h %s", span)
        commits = [clean(line) for line in log.split("\n") if line]
        total = repo.count(span)
        if total > len(commits):
            commits.append(f"and {total - len(commits)} more")

        used = at or (branch if branch != "main" else None)  # what the command that does it names
        shown = at or (branch if not opens else None) or repo.branch()
        return Plan(kind=kind, level=level, at=used, branch=branch, opens=opens, head=head, text=text, tag=tag,
                    repo=repo, component=repo.name, ref=tag or f"{prefix}v{text}",
                    next_ref=f"{prefix}v{next_version}" if next_version else None,
                    command=self.command(kind, level, used),
                    writes=writes, deletes=deletes, bump_writes=bump_writes, next_version=next_version, notes=notes,
                    section=section, published=published, releases=releases, config=config, has_origin=has_origin,
                    asked=f"type={kind} level={level}{'' if repo.name == '.' else f' component={repo.name}'} "
                          f"at={clean(shown)} ({repo.short(head)})", unit=unit,
                    commits=commits,
                    total=f"{total} since {since.name if since else 'the start (no release yet)'}",
                    # without promote.yml the repo's own jobs build a tag, and nothing promotes it
                    pipeline=(tree.root / ".github/workflows/promote.yml").is_file(),
                    code=count + tree.offset())

    # several components at once

    def plan_together(self, kind, pairs, at=None):
        """A plan for each (component, level), all for one commit on main. It is
        all of them or none: a plan only reads, and the first refusal stops."""
        cuts = [(Cut(self.repo.pick(name), self.github, self.today, self.script, self.dated), level)
                for name, level in pairs]
        command = self.together_command(kind, pairs, at)
        has_origin = self.sync(command)
        here = self.repo.branch()
        asked_head = None  # main's head, where at= names it
        if at is None:
            other = here if here and RELEASE_BRANCH.fullmatch(here) else None
        else:
            main = self.repo.rev("refs/remotes/origin/main" if has_origin else "refs/heads/main")
            commit = self.at_commit(at)
            other = at if RELEASE_BRANCH.fullmatch(at) or (at != "main" and commit and commit != main) else None
            if commit and commit == main and not other:
                # a release branch may be at this commit too, and one plan on it would take the rest with it
                at, asked_head = "main", commit
        if other:
            where = self.github.name or self.repo.root.name
            raise Refusal(f"{clean(other)} isn't main", "several components are cut together only on main", prompt=(
                f"In {where}, cut them on main with\n{self.together_command(kind, pairs)}\n"
                f"or cut one component at a time, naming it and at={clean(other)}."))
        plans = []
        for one, level in cuts:
            one.retry = command
            try:
                plan = one.plan(kind, level, at)
            except Refusal as refusal:
                refusal.what = f"{one.repo.name}: {refusal.what}"
                raise
            plan.command = command
            plans.append(plan)
        if len({plan.head for plan in plans} | ({asked_head} if asked_head else set())) > 1:
            raise Refusal("main moved while the cut was being planned", "one commit holds them all", next=command)
        return plans

    def again(self, nearest, release_tags, states, config, where, again, patch):
        """(version, N) of a release cut again as vX.Y.Z+N, refused once it is used up."""
        if not nearest or nearest.candidate:
            last = f"{nearest.name} was the last cut here" if nearest else "nothing was cut here"
            raise Refusal("there is no release to cut again", f"level=build repeats a release, and {last}",
                          prompt=f"In {where}, level=build repeats the last release on this branch, and {last}. "
                                 f"Cut the next one with\n{patch}")
        text = version_text(nearest.version)
        same = [t for t in release_tags if t.version == nearest.version]
        used = next((t.name for t in same if states[t.name] == "published"), None)
        if config.tag_publishes or used:
            why = ("this repo's tag is its publication, so the version was used up at the cut" if config.tag_publishes
                   else f"{used}'s GitHub Release is published, so {text} is used up")
            raise Refusal(f"v{text} can't be cut again", why,
                          prompt=f"In {where}, {why}. Cut the next patch with\n"
                                 f"{patch}")
        return nearest.version, max(max(t.build or 1 for t in same), 1) + 1

    def bad_changelog(self, errors, where, again):
        listed = "; ".join(errors)
        return Refusal("the changelog can't be written", listed, prompt=(
            f"In {where}, the cut can't write the changelog: {listed}. Fix that in a PR and merge it once green. "
            f"Then run\n{again}"))

    def require_changelog(self, tree, where, again):
        try:
            targets = changelog.targets(tree.root / tree.name)
            if not targets:
                raise Refusal(f"there is no {tree.prefix}CHANGELOG.md with a .changelog/ beside it",
                              "the cut writes the section from the fragments there", prompt=(
                                  f"In {where}, set up changelog fragments as personal-release's setup.md says, "
                                  f"open a PR and merge it once green. Then run\n{again}"))
            errors = [f"{clean(path.relative_to(tree.root))}: {clean(problem)}"
                      for target in targets for path in changelog.fragments(target.parent / changelog.FRAGMENT_DIR)
                      for problem in changelog.parse_fragment(path)[1]]
            for target in targets:
                target.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            errors = ["a changelog or fragment file isn't UTF-8"]
        if errors:
            raise self.bad_changelog(errors, where, again)

    # the summaries

    def not_checked(self, plan, summary):
        if plan.releases is None:
            published = f", or whether {plan.published.name} was published" if plan.published else ""
            origin = "origin isn't on GitHub" if plan.has_origin else "there is no origin"
            summary.add("Not checked", f"ci.yml{published}. {origin}")

    def label(self, plan):
        if plan.kind == "bump":
            return "dev"
        return plan.tag.split("-", 1)[1] if plan.kind == "rc" else None

    def build(self, plan, sha):
        """The plan's build string. Its code is the plan's: a commit made in a
        worktree isn't on a branch yet for build_info to count."""
        label = self.label(plan)
        return f"{plan.text}{f'-{label}' if label else ''}+{sha} ({plan.code})"

    def add_builds(self, plans, summary, sha):
        if len(plans) == 1:
            summary.add("Build", self.build(plans[0], sha))
        else:
            summary.add("Build", lines=[f"{plan.ref}: {self.build(plan, sha)}" for plan in plans])

    def folds(self, plans, did=False):
        """One "fold 2 fragments into [vX.Y.Z]" a component."""
        words = "folded" if did else "fold"
        return [f"{words} {plural(len(plan.deletes), 'fragment')} into {plan.section}"
                + (f" of {plan.component}" if len(plans) > 1 else "") for plan in plans]

    def preview(self, *plans):
        """The dry run's summary, of one cut or of several made together."""
        first, many = plans[0], len(plans) > 1
        refs = ", ".join(plan.ref for plan in plans)
        if first.kind == "bump":
            title = f"Would bump to {refs}"
            steps = [f'commit "bump to {refs}"', "push it"]
        else:
            title = f"Would cut {refs}"
            verb = "cut" if first.kind == "rc" else "release"
            steps = [*self.folds(plans), f'commit "{verb} {refs}"', f"tag {refs}"]
            if first.opens:
                steps.insert(0, f"open {first.branch} at {self.repo.short(first.head)}")
            if first.next_version:
                steps += [f'commit "bump to {", ".join(plan.next_ref for plan in plans)}"', "push all"]
            else:
                steps.append("push all" if many else "push both")
            if len(plans) > TAGS_A_PUSH:
                steps[-1] = "push with the first three tags, then the other tags three at a time"
        if not first.has_origin:
            steps[-1] = "push nothing"
        writes = [path for plan in plans for path in plan.writes]
        files = [clean(path) for path in writes]
        files += [f"{clean(path)} (removed)" for plan in plans for path in plan.deletes]
        files += [f"{clean(path)} (bump commit)" for plan in plans for path in plan.bump_writes if path not in writes]
        summary = Summary(title)
        summary.add("Asked", self.asked_of(plans))
        if first.branch != "main":
            summary.add("On", f"{first.branch}{', which this cut would open' if first.opens else ''}")
        summary.add("Would", ", ".join(steps))
        summary.add("Files", ", ".join(files) or "none; the commit is empty")
        for plan in plans:
            summary.add(f"{plan.unit} ({plan.component})" if many else plan.unit, plan.total, plan.commits)
        self.add_builds(plans, summary, "(the new commit)")
        self.not_checked(first, summary)
        summary.add("Now", "nothing has changed")
        summary.add("Next", first.command, code=True)
        return summary

    def asked_of(self, plans):
        if len(plans) == 1:
            return plans[0].asked
        first = plans[0]
        listed = " ".join(f"{plan.component}:{plan.level}" for plan in plans)
        return f"type={first.kind} components={listed} at=main ({self.repo.short(first.head)})"

    def whats_next(self, plan, summary):
        auto, candidate, pipeline = plan.config.auto, plan.kind == "rc", plan.pipeline
        branch = None if plan.branch == "main" else plan.branch
        if not plan.has_origin:
            now = "nothing was pushed, so nothing is building it"
        elif plan.releases is None:
            now = "origin isn't on GitHub, so nothing is building it"
        elif plan.kind == "bump":
            now = f"no tag, so release.yml doesn't run; the next dev build reads {plan.text}-dev"
        elif not pipeline:
            now = "the tag push starts the repo's own build and publish jobs"
            if not candidate:
                now += "; publish its draft Release once it has shipped"
        elif auto and not (candidate and auto == "prod"):
            now = f"release.yml is building it, then it goes to {auto} by itself"
        else:
            now = "release.yml is building it"
        summary.add("Now", now)
        if branch and not candidate:
            summary.add("Then", f"once it is in prod, merge main into {branch}, merge its pull request into main, "
                                f"then {self.branch_command('close')}")

        if plan.kind == "bump":
            summary.add("Next", self.command("rc", "patch"), code=True)
        elif not pipeline and candidate:
            summary.add("Next", self.command("release", plan.level, branch), code=True)
        elif not pipeline:
            if plan.releases is None:
                summary.add("Next", "nothing to run")
            else:
                older = plan.published and plan.published.version > Tag.parse(plan.tag).version
                latest = "--latest=false" if older else "--latest"
                summary.add("Next", f"gh release edit {plan.tag} --draft=false {latest}", code=True)
        elif candidate:
            stages = [stage for stage in plan.config.stages if stage not in ("dev", "prod")]
            if auto in stages:
                stages = stages[stages.index(auto) + 1:]
            summary.add("Next", self.promote_command(plan.tag, stages[0]) if stages
                        else self.command("release", plan.level, branch), code=True)
        elif auto == "prod":
            summary.add("Next", "nothing; it goes to prod by itself")
        else:
            summary.add("Next", self.promote_command(plan.tag, "prod"), code=True)

    # apply: does it

    def write(self, tree, writes, deletes=()):
        for path, content in writes.items():
            (tree.root / path).write_bytes(content.encode("utf-8"))
        for path in deletes:
            (tree.root / path).unlink()

    def commit(self, tree, paths, message):
        if paths:
            tree.git("--literal-pathspecs", "add", "-A", "--", *paths)
        # a second candidate with nothing new to write still gets its own commit and build code
        tree.git("commit", "-q", "--allow-empty", "-m", message)
        return tree.rev("HEAD")

    def on_origin(self, ref, sha):
        """Whether origin has `ref` at `sha`: True, False, or None when it can't be asked."""
        listed = self.repo.try_git("ls-remote", "origin", ref)
        if listed is None:
            return None
        return f"{sha}\t{ref}" in listed.splitlines()

    def push(self, plan, commit, marker, tags):
        """The branch and the first tags, atomically. Returns None, or what origin said when it didn't land.

        A release branch is pushed with a lease on what the plan read (nothing,
        for one this cut opens), so a branch deleted or moved meanwhile is
        neither made again nor pushed over. `marker` is the (ref, sha) that
        says whether the push landed.
        """
        ref = f"refs/heads/{plan.branch}"
        lease = [] if plan.branch == "main" else [f"--force-with-lease={ref}:{'' if plan.opens else plan.head}"]
        refs = [f"{commit}:{ref}", *(f"refs/tags/{tag}:refs/tags/{tag}" for tag in tags)]
        result = self.repo.result("push", "--atomic", "--no-follow-tags", *lease, "origin", *refs)
        if result.returncode == 0:
            return None
        if self.on_origin(*marker):  # the connection dropped after origin took it
            return None
        return self.said(result)

    def said(self, result):
        """What origin answered to a push it didn't take."""
        lines = [line.strip() for line in result.stderr.splitlines()]
        told = [line for line in lines if line.startswith(("remote:", "!", "error:", "fatal:"))]
        # a line a ref: with several, what origin itself said mustn't fall off the top
        above = [line for line in told[:-4] if line.startswith("remote:")]
        return clean(" / ".join([*above[-2:], *(told or lines)[-4:]]))

    def push_rest(self, plans, commit):
        """The tags past the first three, three at a time. main and the first tags
        are out by now, and a pushed tag is never taken back: a batch that fails
        says how to finish."""
        tags = [plan.tag for plan in plans if plan.tag]
        for at in range(TAGS_A_PUSH, len(tags), TAGS_A_PUSH):
            batch = tags[at:at + TAGS_A_PUSH]
            result = self.repo.result("push", "--atomic", "--no-follow-tags", "origin",
                                      *(f"refs/tags/{tag}:refs/tags/{tag}" for tag in batch))
            if result.returncode == 0 or all(self.on_origin(
                    f"refs/tags/{tag}", self.repo.git("rev-parse", f"refs/tags/{tag}").strip()) for tag in batch):
                continue
            pushed, left = tags[:at], tags[at:]
            short = self.repo.short(commit)
            commands = [line for plan in plans if plan.tag in left for line in (
                f"git tag -f -a -m {plan.tag} -m {shlex.quote(f'Build: {self.build(plan, short)}')} {plan.tag} {commit}",
                f"git push origin refs/tags/{plan.tag}")]
            where = self.github.name or self.repo.root.name
            drafts = ", and their draft Releases wait for them" if plans[0].releases is not None else ""
            raise Refusal("not every tag was pushed", self.said(result),
                          did=f"committed {short}, pushed {plans[0].branch} and {', '.join(pushed)}",
                          prompt="\n".join([f"In {where}, {', '.join(left)} didn't reach origin{drafts}. Don't cut "
                                            "again: push each tag on its own, so each starts release.yml:",
                                            "git fetch origin", *commands]))

    def undo(self, tree, plan, tagged, drafted):
        """Take back what apply() made. Returns what it couldn't."""
        left = []
        for tag in drafted:
            try:
                self.github.delete_draft(tag)
            except Exception:  # whatever went wrong there, the rest is still undone
                left.append(f"a draft Release {tag} on GitHub, to delete")
        for tag in tagged:
            if self.repo.try_git("tag", "-d", tag) is None:
                left.append(f"the tag {tag}")
        if tree.try_git("reset", "-q", "--hard", plan.head) is None:
            left.append(f"{plan.branch}, to reset to {plan.head}")
        return left

    def apply(self, *plans):
        """Do what the plans say, and return the run's summary. Undone if any of it fails."""
        here = None if plans[0].opens else plans[0].branch
        with self.checkout(here, plans[0].head) as tree:
            return self.apply_in(tree, plans)

    def apply_in(self, tree, plans):
        repo, first = self.repo, plans[0]
        failing, detail = "the files couldn't be written", None
        tagged, drafted, urls = [], [], {}
        marker = None  # the (ref, sha) that says whether the push landed, once it has started
        refs = ", ".join(plan.ref for plan in plans)
        verb = {"rc": "cut", "release": "release", "bump": "bump to"}[first.kind]
        try:
            for plan in plans:
                self.write(tree, plan.writes, plan.deletes)
            failing = "the commit failed"
            commit = self.commit(tree, [path for plan in plans for path in [*plan.writes, *plan.deletes]],
                                 f"{verb} {refs}")
            short = repo.short(commit)
            for plan in plans:
                if plan.tag:
                    failing = "the tag couldn't be made"
                    tree.git("tag", "-a", "-m", plan.tag, "-m", f"Build: {self.build(plan, short)}", plan.tag, commit)
                    tagged.append(plan.tag)
            after = None
            if first.next_version:
                failing = "the commit failed"
                for plan in plans:
                    self.write(tree, plan.bump_writes)
                after = self.commit(tree, [path for plan in plans for path in plan.bump_writes],
                                    f"bump to {', '.join(plan.next_ref for plan in plans)}")
            if first.has_origin:
                for plan in plans:
                    if plan.tag:
                        failing = "the draft Release couldn't be made"
                        drafted.append(plan.tag)
                        urls[plan.tag] = self.github.create_draft(plan.tag, plan.notes)
                failing = "the push failed"
                for plan in plans:
                    others = [name for name in plan.repo.release_branches() if name != plan.branch]
                    if others:  # opened since the plan, which only a look this late can see
                        raise Refusal(f"{others[0]} is open", "it was opened while this cut was being made")
                ref = f"refs/tags/{first.tag}" if first.tag else f"refs/heads/{first.branch}"
                marker = (ref, repo.git("rev-parse", ref).strip() if first.tag else commit)
                detail = self.push(first, after or commit, marker, tagged[:TAGS_A_PUSH])
                if detail is not None:
                    if "stale info" in detail:  # the lease: someone else was there first
                        detail = f"{first.branch} was moved, made or deleted on origin meanwhile: {detail}"
                    # if origin can't be asked, the drafts stay: a pushed tag without one reads as withdrawn
                    unsure = self.on_origin(*marker) is None
                    if unsure and drafted:
                        stay = (f"the draft Release {drafted[0]} stays" if len(drafted) == 1
                                else f"the draft Releases {', '.join(drafted)} stay")
                        drafted = []
                        detail += f". origin can't be asked whether it landed, so {stay}"
                    raise Refusal(failing, detail)
        except BaseException as error:
            if marker and not isinstance(error, Refusal):  # cut off mid-push: ask before undoing
                landed = self.on_origin(*marker)
                if landed:
                    raise  # it is out, so nothing here is taken back
                drafted = drafted if landed is not None else []
            left = self.undo(tree, first, tagged, drafted)
            if not isinstance(error, Exception):
                raise
            why = f"{error.what}: {error.why}" if isinstance(error, Refusal) and error.what != failing else (
                error.why if isinstance(error, Refusal) else clean(error))
            undone = "nothing: what the cut made here was undone"
            if left:
                undone = "not all of it was undone; left: " + "; ".join(left)
            raise Refusal(failing, why, did=undone, next=f"fix that, then {first.command}")
        if first.has_origin:
            self.push_rest(plans, commit)

        many = len(plans) > 1
        pushed = {"bump": "it", "rc": "all" if many else "both",
                  "release": "all" if many or first.next_version else "both"}[first.kind] \
            if first.has_origin else "nothing"
        if first.kind == "bump":
            title = f"Bumped to {refs}"
            did = [f'committed {short} "bump to {refs}"']
        else:
            title = f"Cut {refs}"
            did = [*self.folds(plans, did=True), f"committed {short}", f"tagged {refs}"]
            if first.opens:
                did.insert(0, f"opened {first.branch} at {repo.short(first.head)}")
            if after:
                did.append(f'committed {repo.short(after)} "bump to {", ".join(plan.next_ref for plan in plans)}"')
        summary = Summary(title)
        summary.add("Asked", self.asked_of(plans))
        if first.branch != "main":
            summary.add("On", first.branch)
        summary.add("Did", ", ".join([*did, f"pushed {pushed}"]),
                    links={plan.tag: urls.get(plan.tag) for plan in plans if plan.tag})
        self.add_builds(plans, summary, short)
        self.not_checked(first, summary)
        self.add_next(plans, summary)
        return summary

    def add_next(self, plans, summary):
        """Each component's Now and Next, under one label each."""
        if len(plans) == 1:
            self.whats_next(plans[0], summary)
            return
        found = {}
        for plan in plans:
            part = Summary("")
            Cut(plan.repo, self.github, self.today, self.script, self.dated).whats_next(plan, part)
            for label, value, *_ in part.rows:
                found.setdefault(label, []).append(value if label == "Next" else f"{plan.component}: {value}")
        for label, lines in found.items():
            summary.add(label, lines=lines)


def main(argv):
    parser = argparse.ArgumentParser(prog="cut.py", allow_abbrev=False,
                                     description="Cut a candidate or a release, or raise version.txt.")
    parser.add_argument("--type", required=True, choices=("rc", "release", "bump"))
    parser.add_argument("--component", help="the component to cut, in a repo with several")
    parser.add_argument("--level", choices=LEVELS,
                        help="patch (the default), minor, major, or build: a release branch's last release again, as +N")
    parser.add_argument("--components", help='several at once on main, such as "api:minor web/app:patch"')
    parser.add_argument("--at", help="a branch, a tag or a commit to cut at; the branch HEAD is on by default")
    parser.add_argument("--date", help="a release section's date, YYYY-MM-DD; today by default")
    parser.add_argument("--dry-run", action="store_true", help="show what would happen, and change nothing")
    args = parser.parse_args(argv)
    if args.date and not (re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", args.date) and _is_date(args.date)):
        parser.error("--date must be a date, YYYY-MM-DD")
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(errors="replace")
    pairs = []
    if args.components:
        if args.component or args.level:
            parser.error("--components takes the place of --component and --level")
        for word in args.components.split():
            name, _, level = word.rpartition(":")
            if not name or level not in LEVELS:
                parser.error(f"--components takes component:level pairs, such as api:minor; not {clean(word)}")
            pairs.append((name, level))
        if not pairs or len({name for name, _ in pairs}) < len(pairs):
            parser.error("--components names each component once")

    at, level = args.at or None, args.level or "patch"
    asked = f"type={args.type} " + (f"components={clean(args.components)}" if pairs else f"level={level}")
    try:
        repo = Repo.here()
        if not pairs:
            repo = repo.pick(args.component or None)
        cut = Cut(repo, connect(repo), args.date or datetime.date.today().isoformat(),
                  script=sys.argv[0], dated=bool(args.date))
        if pairs:
            asked = cut.asked_together(args.type, pairs, at)
            plans = cut.plan_together(args.type, pairs, at)
        else:
            asked = cut.asked(args.type, level, at)
            plans = [cut.plan(args.type, level, at)]
        summary = cut.preview(*plans) if args.dry_run else cut.apply(*plans)
    except Refusal as refusal:
        refused("cut", refusal, asked).show(sys.stderr)
        return 1
    summary.show()
    return 0


def _is_date(text):
    try:
        datetime.date.fromisoformat(text)
    except ValueError:
        return False
    return True


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
