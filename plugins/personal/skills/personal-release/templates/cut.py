#!/usr/bin/env python3
"""The cut: names a version, writes its changelog section, commits and tags.
Copy to scripts/cut.py, with build_info.py, github.py and changelog.py.

Implements "Cut" and "Raising the working version" of the versioning
standard, on main and for a repo's root component; cut.yml runs it.

    cut.py --type rc|release|bump [--level patch|minor|major]
           [--date YYYY-MM-DD] [--dry-run]

rc tags a candidate, vX.Y.Z-rc.N. release tags vX.Y.Z and then commits the
next patch into version.txt. bump only raises version.txt. The level counts
from the last published release, and version.txt wins when it is higher.

It writes version.txt and the version fields that follow it (package.json,
pyproject.toml [project], Cargo.toml [package]), folds the .changelog/
fragments into the version's section, commits, tags, makes an empty draft
Release on GitHub and pushes main and the tag atomically. When that fails it
undoes what it made. It builds nothing and uploads nothing.

--dry-run shows what would happen and changes nothing. Exits 0, 1 when it
refuses, 2 on a bad command line.

Python 3.9's standard library, git, and gh for a repo on GitHub.
"""

import argparse
import datetime
import json
import os
import posixpath
import re
import shlex
import sys
import textwrap
from pathlib import Path

sys.dont_write_bytecode = True  # a scripts/__pycache__/ would make the tree dirty

import changelog  # noqa: E402
from build_info import Refusal, Repo, Tag, clean, version_text  # noqa: E402
from github import Summary, connect  # noqa: E402

LEVELS = ("patch", "minor", "major")
SHOWN_COMMITS = 20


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
    """Every tracked field that follows version.txt. Vendored and built trees are left alone."""
    kinds = (("package.json", package_json_field),
             ("pyproject.toml", lambda path, text: toml_field(path, text, "project")),
             ("Cargo.toml", lambda path, text: toml_field(path, text, "package")))
    fields = []
    for name, read in kinds:
        listed = repo.git("ls-files", "-z", "--", name, f"*{name}").split("\0")
        for path in sorted(set(listed)):
            parts = path.split("/")
            if parts[-1] != name or changelog.SKIP_DIRS & set(parts) or (repo.root / path).is_symlink():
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

    # the commands a summary hands back

    def command(self, kind, level):
        if self.actions:
            return f"gh workflow run cut.yml -f type={kind} -f level={level} -f dry_run=false"
        date = f" --date {self.today}" if self.dated else ""
        return f"python3 {shlex.quote(self.script)} --type {kind} --level {level}{date}"

    def promote_command(self, tag, stage):
        if self.actions:
            return f"gh workflow run promote.yml -f tag={tag} -f stage={stage} -f dry_run=false"
        script = posixpath.join(posixpath.dirname(self.script), "promote.py")
        return f"python3 {shlex.quote(script)} --tag {tag} --stage {stage}"

    def asked(self, kind, level):
        head = self.repo.rev("HEAD")
        at = f"{clean(self.repo.branch() or 'HEAD')} ({self.repo.short(head)})" if head else "a repo with no commit"
        return f"type={kind} level={level} at={at}"

    # plan: reads only

    def state(self, tag, releases):
        """"published", "unpublished" (its Release is a draft or pre-release) or "withdrawn"."""
        if releases is None:
            return "published"
        if tag.name in releases:
            return "published" if releases[tag.name].state == "published" else "unpublished"
        built = any(line.startswith("Build: ") for line in self.repo.tag_message(tag.name).splitlines())
        return "withdrawn" if built else "published"  # no Build line: tagged before cut.py

    def plan(self, kind, level):
        """Refuse by the first precondition that doesn't hold, else return what apply() would do."""
        repo, again = self.repo, self.command(kind, level)
        where = self.github.name or repo.root.name
        if kind == "bump" and level == "patch":
            raise Refusal("a bump takes minor or major", "patch is where version.txt already is",
                          next=f"{self.command('bump', 'minor')} (or level major)")
        has_origin = repo.try_git("remote", "get-url", "origin") is not None
        if has_origin:
            # --force: a rolling tag such as v1 moves on origin, and a release tag never does
            fetched = repo.result("fetch", "--tags", "--force", "origin")
            if fetched.returncode != 0:
                error = fetched.stderr.strip().splitlines()
                raise Refusal("origin can't be fetched", clean(" / ".join(error[-3:])),
                              next=f"fix the access to origin, then {again}")

        branch = repo.branch()
        if branch != "main":
            on = f"on {clean(branch)}" if branch else "detached"
            raise Refusal(f"HEAD is {on}, not main", "a cut is made on main, so every later build and cut sees it",
                          next=f"git switch main, then {again}")
        changes = repo.changes()
        if changes:
            listed = ", ".join(clean(line[3:]) for line in changes[:5]) + (", …" if len(changes) > 5 else "")
            raise Refusal("the tree has uncommitted changes",
                          "a cut commits only what it writes, and undoing a failed one resets main",
                          next=f"commit or remove {listed}, then {again}")
        repo.require_full_history()
        head = repo.rev("HEAD")
        if has_origin and repo.rev("refs/remotes/origin/main") != head:
            raise Refusal("main isn't origin/main", "the cut pushes main, so it starts from what is there",
                          next=f"bring main level with origin/main (pull, or PR what is only local), then {again}")

        releases = self.github.releases()
        config = repo.component()
        if releases is not None:
            self.require_ci(head, where, again)

        version = repo.version()
        current = version_text(version)
        fields = version_fields(repo)
        differ = [f"{clean(f.path)} {f.label} is {clean(f.value)}" for f in fields if f.value != current]
        if differ:
            raise Refusal("the version fields are out of step with version.txt", "one cut writes them all",
                          prompt=f"In {where}, version.txt holds {current} but {'; '.join(differ)}. Make them match "
                                 f"version.txt, open a PR and merge it once green. Then run\n{again}")
        if kind != "bump":
            self.require_changelog(where, again)

        tags = repo.tags()
        release_tags = [tag for tag in tags if not tag.candidate]
        states = {tag.name: self.state(tag, releases) for tag in release_tags}
        published = max((tag for tag in release_tags if states[tag.name] == "published"), default=None)
        bumped = bump(published.version if published else (0, 0, 0), level)
        if kind == "bump":
            target = bumped
            if target <= version:
                raise Refusal(f"version.txt already holds {current}", "a bump only raises it",
                              next=f"nothing, unless a higher level is meant: {self.command(kind, 'major')}")
        else:
            target = max(bumped, version)
        highest = max(release_tags, default=None)
        if highest and target <= highest.version:
            raise Refusal(f"{version_text(target)} isn't above {highest.name}",
                          "a version that has a release tag is never cut again from main",
                          next=f"choose a higher level, or raise version.txt: {self.command('bump', 'minor')}")

        text = version_text(target)
        tag = None
        if kind == "rc":
            number = 1 + max((t.rc for t in tags if t.candidate and t.version == target), default=0)
            tag = f"v{text}-rc.{number}"
        elif kind == "release":
            tag = f"v{text}"
        if tag and releases and tag in releases:
            raise Refusal(f"GitHub already has a Release for {tag}, which isn't tagged",
                          "the cut makes that Release itself, and would delete it if the push failed",
                          next=f"delete the Release {tag} on GitHub, then {again}")

        version_txt = repo.read("version.txt")
        writes = {"version.txt": version_txt.replace(current, text, 1)}
        writes.update({field.path: field.rewritten(text) for field in fields})
        deletes, notes, section = [], "", None
        if kind != "bump":
            withdrawn = {t.version for t in release_tags if states[t.name] == "withdrawn"}
            withdrawn -= {t.version for t in release_tags if states[t.name] != "withdrawn"}
            try:
                changed, removed, _ = changelog.release(
                    repo.root, text, self.today if kind == "release" else None,
                    [version_text(v) for v in withdrawn])
            except changelog.Problem as problem:
                raise self.bad_changelog([clean(e) for e in problem.errors[:-1]], where, again)
            for path, content in changed.items():
                writes[path.relative_to(repo.root).as_posix()] = content
            deletes = [path.relative_to(repo.root).as_posix() for path in removed]
            # the root's changelog names the section and fills the draft Release
            first = repo.root / "CHANGELOG.md"
            first = first if first in changed else changelog.targets(repo.root)[0]
            label = changelog.release_label(first.read_text(encoding="utf-8"), text)
            section = label[3:]
            heading = re.search(rf"^{re.escape(label)}[^\n]*$", changed[first], re.M)
            notes = re.split(r"^## ", changed[first][heading.end():], flags=re.M)[0].strip()

        writes = {path: content for path, content in writes.items()
                  if content.encode("utf-8") != (repo.root / path).read_bytes()}
        next_version, bump_writes = None, {}
        if kind == "release":
            next_version = version_text(bump(target, "patch"))
            bump_writes = {"version.txt": version_txt.replace(current, next_version, 1)}
            bump_writes.update({field.path: field.rewritten(next_version) for field in fields})
        for path in [*writes, *deletes, *bump_writes]:
            if repo.try_git("--literal-pathspecs", "ls-files", "--error-unmatch", "--", path) is None:
                raise Refusal(f"{clean(path)} isn't tracked by git", "a failed cut couldn't put it back",
                              next=f"commit it or remove it, then {again}")

        since, unit = published, "Commits"
        if kind == "release":
            unit = "Untested"
            since = max((t for t in tags if t.candidate and t.version == target), default=published)
        span = f"refs/tags/{since.name}..{head}" if since else head
        log = repo.git("log", f"-n{SHOWN_COMMITS}", "--abbrev=7", "--format=%h %s", span)
        commits = [clean(line) for line in log.split("\n") if line]
        total = repo.count(span)
        if total > len(commits):
            commits.append(f"and {total - len(commits)} more")

        return Plan(kind=kind, level=level, head=head, text=text, tag=tag, writes=writes, deletes=deletes,
                    bump_writes=bump_writes, next_version=next_version, notes=notes, section=section,
                    published=published, releases=releases, config=config, has_origin=has_origin,
                    asked=self.asked(kind, level), unit=unit, commits=commits,
                    total=f"{total} since {since.name if since else 'the start (no release yet)'}",
                    # the new commit is on main, one above HEAD
                    code=(repo.count(head) + 1) * 100 + repo.offset())

    def require_ci(self, head, where, again):
        state, url = self.github.ci(head)
        if state == "passed":
            return
        short = self.repo.short(head)
        why = "only a commit that passed ci.yml is cut"
        at = f" ({clean(url)})" if url else ""
        if state == "running":
            raise Refusal(f"ci.yml is still running on {short}", why, next=f"wait for it{at}, then {again}")
        if state == "failed":
            raise Refusal(f"ci.yml failed on {short}", why, prompt=(
                f"In {where}, ci.yml failed on main at {short}{at}. Fix it in a PR and merge it once green. "
                f"Then run\n{again}"))
        raise Refusal(f"ci.yml hasn't run on {short}", why, prompt=(
            f"In {where}, no run of ci.yml covers main at {short}. It runs on main's head when dev.yml or "
            "release.yml calls it as their ci job, or when ci.yml has a push trigger on main. Find out why it "
            f"didn't, fix that or re-run it, and wait for it to pass. Then run\n{again}"))

    def bad_changelog(self, errors, where, again):
        listed = "; ".join(errors)
        return Refusal("the changelog can't be written", listed, prompt=(
            f"In {where}, the cut can't write the changelog: {listed}. Fix that in a PR and merge it once green. "
            f"Then run\n{again}"))

    def require_changelog(self, where, again):
        try:
            targets = changelog.targets(self.repo.root)
            if not targets:
                raise Refusal("there is no CHANGELOG.md with a .changelog/ beside it",
                              "the cut writes the section from the fragments there", prompt=(
                                  f"In {where}, set up changelog fragments as personal-release's setup.md says, "
                                  f"open a PR and merge it once green. Then run\n{again}"))
            errors = [f"{clean(path.relative_to(self.repo.root))}: {clean(problem)}"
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

    def preview(self, plan):
        """The dry run's summary."""
        if plan.kind == "bump":
            title = f"Would bump to v{plan.text}"
            steps = [f'commit "bump to v{plan.text}"', "push it"]
        else:
            title = f"Would cut {plan.tag}"
            verb = "cut" if plan.kind == "rc" else "release"
            steps = [f"fold {plural(len(plan.deletes), 'fragment')} into {plan.section}",
                     f'commit "{verb} {plan.tag}"', f"tag {plan.tag}"]
            if plan.kind == "release":
                steps += [f'commit "bump to v{plan.next_version}"', "push all"]
            else:
                steps.append("push both")
        if not plan.has_origin:
            steps[-1] = "push nothing"
        files = [clean(path) for path in plan.writes] + [f"{clean(path)} (removed)" for path in plan.deletes]
        files += [f"{clean(path)} (bump commit)" for path in plan.bump_writes if path not in plan.writes]
        label = self.label(plan)
        summary = Summary(title)
        summary.add("Asked", plan.asked)
        summary.add("Would", ", ".join(steps))
        summary.add("Files", ", ".join(files) or "none; the commit is empty")
        summary.add(plan.unit, plan.total, plan.commits)
        summary.add("Build", f"{plan.text}{f'-{label}' if label else ''}+(the new commit) ({plan.code})")
        self.not_checked(plan, summary)
        summary.add("Now", "nothing has changed")
        summary.add("Next", self.command(plan.kind, plan.level), code=True)
        return summary

    def whats_next(self, plan, summary):
        auto, candidate = plan.config.auto, plan.kind == "rc"
        # without promote.yml the repo's own jobs build a tag, and nothing promotes it
        pipeline = (self.repo.root / ".github/workflows/promote.yml").is_file()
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

        if plan.kind == "bump":
            summary.add("Next", self.command("rc", "patch"), code=True)
        elif not pipeline and candidate:
            summary.add("Next", self.command("release", plan.level), code=True)
        elif not pipeline:
            if plan.releases is None:
                summary.add("Next", "nothing to run")
            else:
                summary.add("Next", f"gh release edit {plan.tag} --draft=false --latest", code=True)
        elif candidate:
            stages = [stage for stage in plan.config.stages if stage not in ("dev", "prod")]
            if auto in stages:
                stages = stages[stages.index(auto) + 1:]
            summary.add("Next", self.promote_command(plan.tag, stages[0]) if stages
                        else self.command("release", plan.level), code=True)
        elif auto == "prod":
            summary.add("Next", "nothing; it goes to prod by itself")
        else:
            summary.add("Next", self.promote_command(plan.tag, "prod"), code=True)

    # apply: does it

    def write(self, writes, deletes=()):
        for path, content in writes.items():
            (self.repo.root / path).write_bytes(content.encode("utf-8"))
        for path in deletes:
            (self.repo.root / path).unlink()

    def commit(self, paths, message):
        if paths:
            self.repo.git("--literal-pathspecs", "add", "-A", "--", *paths)
        # a second candidate with nothing new to write still gets its own commit and build code
        self.repo.git("commit", "-q", "--allow-empty", "-m", message)
        return self.repo.rev("HEAD")

    def on_origin(self, ref):
        """Whether origin has `ref` at what it is here: True, False, or None when it can't be asked."""
        listed = self.repo.try_git("ls-remote", "origin", ref)
        if listed is None:
            return None
        return f"{self.repo.git('rev-parse', ref).strip()}\t{ref}" in listed.splitlines()

    def push(self, plan):
        """main and the tag, atomically. Returns None, or what origin said when it didn't land."""
        tags = [f"refs/tags/{plan.tag}"] if plan.tag else []
        refs = ["refs/heads/main", *tags]
        result = self.repo.result("push", "--atomic", "--no-follow-tags", "origin", *(f"{r}:{r}" for r in refs))
        if result.returncode == 0:
            return None
        if self.on_origin(refs[-1]):  # the connection dropped after origin took it
            return None
        lines = [line.strip() for line in result.stderr.splitlines()]
        told = [line for line in lines if line.startswith(("remote:", "!", "error:", "fatal:"))]
        return clean(" / ".join((told or lines)[-4:]))

    def undo(self, plan, tagged, drafted):
        """Take back what apply() made. Returns what it couldn't."""
        left = []
        if drafted:
            try:
                self.github.delete_draft(plan.tag)
            except Exception:  # whatever went wrong there, the rest is still undone
                left.append(f"a draft Release {plan.tag} on GitHub, to delete")
        if tagged and self.repo.try_git("tag", "-d", plan.tag) is None:
            left.append(f"the tag {plan.tag}")
        if self.repo.try_git("reset", "-q", "--hard", plan.head) is None:
            left.append(f"main, to reset to {plan.head}")
        return left

    def apply(self, plan):
        """Do what the plan says, and return the run's summary. Undone if any of it fails."""
        repo = self.repo
        failing, tagged, drafted, url, detail = "the files couldn't be written", False, False, None, None
        pushing = None  # the ref that says whether the push landed, once it has started
        verb = {"rc": f"cut {plan.tag}", "release": f"release {plan.tag}", "bump": f"bump to v{plan.text}"}
        try:
            self.write(plan.writes, plan.deletes)
            failing = "the commit failed"
            commit = self.commit([*plan.writes, *plan.deletes], verb[plan.kind])
            stamp = repo.stamp(label=self.label(plan), rev=commit)
            build = f"{stamp['BUILD_VERSION']} ({stamp['BUILD_CODE']})"
            if plan.tag:
                failing = "the tag couldn't be made"
                repo.git("tag", "-a", "-m", plan.tag, "-m", f"Build: {build}", plan.tag, commit)
                tagged = True
            after = None
            if plan.next_version:
                failing = "the commit failed"
                self.write(plan.bump_writes)
                after = self.commit(list(plan.bump_writes), f"bump to v{plan.next_version}")
            if plan.has_origin:
                if plan.tag:
                    failing, drafted = "the draft Release couldn't be made", True
                    url = self.github.create_draft(plan.tag, plan.notes)
                failing = "the push failed"
                pushing = f"refs/tags/{plan.tag}" if plan.tag else "refs/heads/main"
                detail = self.push(plan)
                if detail is not None:
                    # if origin can't be asked, the draft stays: a pushed tag without one reads as withdrawn
                    unsure = self.on_origin(pushing) is None
                    if unsure and drafted:
                        drafted = False
                        detail += f". origin can't be asked whether it landed, so the draft Release {plan.tag} stays"
                    raise Refusal(failing, detail)
        except BaseException as error:
            if pushing and not isinstance(error, Refusal):  # cut off mid-push: ask before undoing
                landed = self.on_origin(pushing)
                if landed:
                    raise  # it is out, so nothing here is taken back
                drafted = drafted and landed is not None
            left = self.undo(plan, tagged, drafted)
            if not isinstance(error, Exception):
                raise
            why = f"{error.what}: {error.why}" if isinstance(error, Refusal) and error.what != failing else (
                error.why if isinstance(error, Refusal) else clean(error))
            undone = "nothing: what the cut made here was undone"
            if left:
                undone = "not all of it was undone; left: " + "; ".join(left)
            raise Refusal(failing, why, did=undone, next=f"fix that, then {self.command(plan.kind, plan.level)}")

        pushed = {"bump": "it", "rc": "both", "release": "all"}[plan.kind] if plan.has_origin else "nothing"
        if plan.kind == "bump":
            title = f"Bumped to v{plan.text}"
            did = [f'committed {repo.short(commit)} "bump to v{plan.text}"']
        else:
            title = f"Cut {plan.tag}"
            did = [f"folded {plural(len(plan.deletes), 'fragment')} into {plan.section}",
                   f"committed {repo.short(commit)}", f"tagged {plan.tag}"]
            if after:
                did.append(f'committed {repo.short(after)} "bump to v{plan.next_version}"')
        summary = Summary(title)
        summary.add("Asked", plan.asked)
        summary.add("Did", ", ".join([*did, f"pushed {pushed}"]), links={plan.tag: url} if plan.tag else None)
        summary.add("Build", build)
        self.not_checked(plan, summary)
        self.whats_next(plan, summary)
        return summary


def refused(refusal, asked):
    summary = Summary(f"Refused to cut: {refusal.what}")
    summary.add("Asked", asked)
    summary.add("Why", refusal.why)
    summary.add("Did", refusal.did)
    if refusal.prompt:
        prose, *commands = refusal.prompt.split("\n")
        wrapped = textwrap.wrap(prose, 78, break_long_words=False, break_on_hyphens=False)
        summary.add("Prompt", lines=[*map(clean, wrapped), *commands])
    if refusal.next:
        summary.add("Next", refusal.next)
    return summary


def main(argv):
    parser = argparse.ArgumentParser(prog="cut.py", allow_abbrev=False,
                                     description="Cut a candidate or a release, or raise version.txt.")
    parser.add_argument("--type", required=True, choices=("rc", "release", "bump"))
    parser.add_argument("--level", default="patch", choices=LEVELS)
    parser.add_argument("--date", help="a release section's date, YYYY-MM-DD; today by default")
    parser.add_argument("--dry-run", action="store_true", help="show what would happen, and change nothing")
    args = parser.parse_args(argv)
    if args.date and not (re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", args.date) and _is_date(args.date)):
        parser.error("--date must be a date, YYYY-MM-DD")
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(errors="replace")

    asked = f"type={args.type} level={args.level}"
    try:
        repo = Repo.here()
        cut = Cut(repo, connect(repo), args.date or datetime.date.today().isoformat(),
                  script=sys.argv[0], dated=bool(args.date))
        asked = cut.asked(args.type, args.level)
        plan = cut.plan(args.type, args.level)
        summary = cut.preview(plan) if args.dry_run else cut.apply(plan)
    except Refusal as refusal:
        refused(refusal, asked).show(sys.stderr)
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
