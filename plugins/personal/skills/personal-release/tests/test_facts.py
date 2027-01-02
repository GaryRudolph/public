#!/usr/bin/env python3
"""What release_facts.py reports of tags and releases: scripts/release_facts.py
driven with a fake GitHub against scratch repos with a local bare origin.

Run by test-release.sh. Exits 1 on any failure. Needs only git and Python
3.9's standard library: nothing reaches GitHub.
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True

import fakes  # noqa: E402  (puts the templates on the path)
from fakes import FakeGitHub, World, check  # noqa: E402

sys.path.insert(0, str(fakes.HERE.parent / "scripts"))

import build_info  # noqa: E402
import github  # noqa: E402
import release_facts  # noqa: E402

class Fake(FakeGitHub):
    """The fake, with the read of dev's deployments that only the facts make."""

    def __init__(self):
        super().__init__()
        self.to_dev = {}  # {deployment id: commit}

    def dev_deploy(self, commit, environment="dev", succeeds=True):
        number = self._id()
        self.deployed.append((number, "main", environment, "" if succeeds else None))
        self.to_dev[number] = commit

    def dev_deployments(self, environment):
        return [(number, ref, self.to_dev[number]) for number, ref, where, _ in reversed(self.deployed)
                if where == environment and number in self.to_dev]


def lines(repo, client):
    return release_facts.Facts(repo, client).report()


def section(report, title="== releases"):
    """The lines of one section, unindented."""
    start = report.index(title) + 1
    end = report.index("", start) if "" in report[start:] else len(report)
    return [line[2:] for line in report[start:end]]


def said(found, label):
    """What follows "<label>: " in a section's lines, or None."""
    return next((line[len(label) + 2:] for line in found if line.startswith(f"{label}: ")), None)


def refs(world):
    """Everything a read must leave alone."""
    return (world.git("for-each-ref"), world.git("status", "--porcelain"),
            world.git_in(world.origin, "for-each-ref"))


def tagged(world, fake, name, state=None):
    world.tag(name)
    if state:
        fake.states[name] = state


def hotfix_world(base, name):
    """v0.2.0 and a hotfix v0.2.1 published, v0.2.2 cut on the branch and in
    flight, and a candidate of 0.3.0 on main: only main's history is at HEAD."""
    world, fake = World(base, name), Fake()
    world.start("0.2.0")
    world.write(".github/release.json",
                json.dumps({"components": {".": {"stages": ["dev", "test", "beta", "prod"], "auto": "test"}}}))
    world.commit("release v0.2.0")
    tagged(world, fake, "v0.2.0", "published")
    world.git("switch", "-q", "-c", "release/v0.2")
    world.write("version.txt", "0.2.1\n")
    world.commit("the hotfix", push=False)
    tagged(world, fake, "v0.2.1", "published")
    world.write("version.txt", "0.2.2\n")
    world.commit("another fix", push=False)
    tagged(world, fake, "v0.2.2", "draft")
    world.push_branch("release/v0.2")
    world.write("version.txt", "0.3.0\n")
    world.commit("bump to v0.3.0")
    world.commit("a feature")
    tagged(world, fake, "v0.3.0-rc.1", "prerelease")
    world.commit("after the candidate")
    fake.dev_deploy(world.git("rev-parse", "HEAD~1"))
    fake.dev_deploy(world.git("rev-parse", "HEAD"), succeeds=False)
    fake.record_deployment("v0.3.0-rc.1", "test", "live")
    fake.record_deployment("v0.2.0", "beta", "live")
    fake.record_deployment("v0.2.1", "beta", "live")
    fake.record_deployment("v0.2.1", "prod", "live")
    return world, fake


def hotfix(base):
    print("\nrelease_facts.py, a hotfix behind main")
    world, fake = hotfix_world(base, "hotfix")
    before = refs(world)
    report = lines(world.repo, fake)
    found = section(report)
    sha, count = world.git("rev-parse", "--short=7", "HEAD"), int(world.git("rev-list", "--count", "HEAD"))
    check("tags are ordered by version, a candidate below its release", section(report, "== tags"),
          ["v-tags (newest first): v0.3.0-rc.1 v0.2.2 v0.2.1 v0.2.0"])
    check("the labelled build string", said(found, "build string (a local build of this checkout)"),
          f"0.3.0-debug+{sha} ({count * 100})")
    check("the last published release, off HEAD's history", said(found, "last published release"), "v0.2.1")
    check("the newest release tag, not yet published", said(found, "newest release tag"), "v0.2.2 (draft Release)")
    check("a candidate newer than the last release isn't a release", said(found, "newest candidate"),
          "v0.3.0-rc.1 (pre-release)")
    check("the release in flight", said(found, "release in flight"), "v0.2.2")
    head = world.branches()["release/v0.2"]
    check("the open release branch", said(found, "open release branch"), f"release/v0.2 at {head[:7]}")
    check("what dev holds: the last deployment that succeeded", said(found, "stage dev"),
          f"{world.git('rev-parse', '--short=7', 'HEAD~1')} (deployed from main)")
    check("what the other stages hold", [said(found, f"stage {s}") for s in ("test", "beta", "prod")],
          ["v0.3.0-rc.1", "v0.2.1", "v0.2.1"])
    since = next(line for line in found if line.startswith("commits since"))
    check("commits count from the last published release", since,
          "commits since v0.2.1 (the last published release; not in HEAD's history): 3")
    check("  ...and are listed", [line.split(" ", 3)[-1] for line in found[found.index(since) + 1:]],
          ["after the candidate", "a feature", "bump to v0.3.0"])
    check("it writes nothing", refs(world), before)
    check("  ...and makes no draft", (fake.drafted, fake.deleted), (set(), []))

    fake.record_deployment("v0.2.2", "prod", "submitted")
    found = section(lines(world.repo, fake))
    check("a release submitted to a store is in prod, and not published",
          (said(found, "stage prod"), said(found, "release in flight"), said(found, "last published release")),
          ("v0.2.2 (submitted to a store)", "none", "v0.2.1"))
    del fake.states["v0.2.2"]
    found = section(lines(world.repo, fake))
    check("a cut tag with no Release was withdrawn", said(found, "newest release tag"),
          "v0.2.2 (withdrawn: it has no GitHub Release)")


def release_line(base):
    print("\nrelease_facts.py, on a release branch")
    world, fake = hotfix_world(base, "line")
    tagged(world, fake, "v0.3.0", "published")
    world.git("switch", "-q", "release/v0.2")
    found = section(lines(world.repo, fake))
    since = next(line for line in found if line.startswith("commits since"))
    check("a higher release from main isn't what this line counts from", since,
          "commits since v0.2.1 (the last published release in this branch's history): 1")
    check("  ...and its own commit is listed", [line.split(" ", 3)[-1] for line in found[found.index(since) + 1:]],
          ["another fix"])


def unread(base):
    print("\nrelease_facts.py, what it can't read")
    world, fake = hotfix_world(base, "unread")

    found = section(lines(world.repo, github.NoGitHub()))
    why = "not checked: origin isn't on GitHub"
    check("an origin on disk: nothing of GitHub's is guessed",
          [said(found, label) for label in ("last published release", "release in flight",
                                            "what the stages hold")], [why] * 3)
    check("  ...the tags are still named", (said(found, "newest release tag"), said(found, "newest candidate")),
          ("v0.2.2", "v0.3.0-rc.1"))
    check("  ...and origin's branch", (said(found, "open release branch") or "").startswith("release/v0.2 at "))
    check("  ...commits count from the newest release tag, and say so",
          any(line.startswith("commits since v0.2.2 (the newest release tag here; whether it is published wasn't "
                              "checked") for line in found))

    def signed_out(command, **kwargs):
        if command[0] != "gh":
            return subprocess.run(command, **kwargs)
        return subprocess.CompletedProcess(command, 1, "", "gh: please run: gh auth login\n")

    found = section(lines(world.repo, release_facts.FactsGitHub("o/r", signed_out)))
    check("signed out: says why", all((said(found, label) or "").startswith("not checked: GitHub can't be read: gh said")
                                      for label in ("last published release", "what the stages hold")))

    found = section(lines(world.repo, release_facts.Unreadable(build_info.Refusal("GitHub can't be read", "why"))))
    check("an origin that names no repo: says why", said(found, "last published release"),
          "not checked: GitHub can't be read: why")

    fake.reads_only = True
    found = section(lines(world.repo, fake))
    drafts = "not checked: this token may not see draft Releases: gh said 'HTTP 403'"
    check("a token that isn't shown drafts: no release in flight is claimed", said(found, "release in flight"), drafts)
    check("  ...a tag cut.py made, with no Release it sees, isn't published or called withdrawn",
          (said(found, "newest release tag"), said(found, "last published release")), ("v0.2.2", "v0.2.1"))
    check("  ...the stages are read", said(found, "stage prod"), "v0.2.1")
    world.git("tag", "v0.2.3")  # by hand: it counts as published, unless it has a draft
    world.git("push", "-q", "origin", "v0.2.3")
    found = section(lines(world.repo, fake))
    check("  ...a higher tag from before cut.py may be a draft, so it isn't guessed",
          said(found, "last published release"),
          "v0.2.1; v0.2.3, above it, has no Release this token sees, so it wasn't checked")
    world.git("tag", "-d", "v0.2.3")
    world.git("push", "-q", "origin", ":refs/tags/v0.2.3")
    fake.reads_only = False

    real = fake.deployments
    fake.deployments = lambda environment: (_ for _ in ()).throw(build_info.Refusal("GitHub can't be read", "403"))
    found = section(lines(world.repo, fake))
    check("deployments that can't be read", (said(found, "stage prod"), said(found, "release in flight")),
          ("not checked: GitHub can't be read: 403",) * 2)
    fake.deployments = real

    world.git("tag", "v8.0.0")
    found = section(lines(world.repo, fake))
    check("a tag that was never pushed isn't counted",
          (said(found, "tags only here, not on origin, and not counted"), said(found, "newest release tag")),
          ("v8.0.0", "v0.2.2 (draft Release)"))
    world.git("tag", "-d", "v8.0.0")

    world.git_in(world.origin, "tag", "v0.4.0", "refs/heads/main")
    before = refs(world)
    found = section(lines(world.repo, fake))
    stale = "origin has tags this checkout doesn't, or has them elsewhere: v0.4.0"
    check("a tag only origin has is named", found[1], f"{stale} (git fetch --tags --force, then run this again)")
    check("  ...as the newest", said(found, "newest release tag"), "v0.4.0")
    check("  ...and nothing that rests on every tag is claimed",
          (said(found, "last published release"), said(found, "release in flight")), (f"not checked: {stale}",) * 2)
    check("  ...nothing is fetched", refs(world), before)

    world.git("remote", "set-url", "origin", str(base / "gone.git"))
    found = section(lines(world.repo, fake))
    check("an origin that can't be read", (said(found, "open release branch") or "").startswith(
        "not checked: origin can't be read:"))
    check("  ...nor its tags", (said(found, "last published release") or "").startswith(
        "not checked: origin's tags couldn't be read:"))
    world.git("remote", "remove", "origin")
    found = section(lines(world.repo, github.NoGitHub()))
    check("no origin", (said(found, "open release branch"), said(found, "last published release")),
          ("not checked: there is no origin",) * 2)
    os.remove(world.root / "version.txt")
    found = section(lines(world.repo, github.NoGitHub()))
    check("no version.txt", (said(found, "build string") or "").startswith("not known: there is no version.txt"))
    world.write(".github/release.json", "not JSON")
    report = lines(world.repo, github.NoGitHub())
    check("a release.json that can't be used is named, and the tags still are",
          (report[1].startswith("  .github/release.json can't be used"), "== releases" in report), (True, True))


def components(base):
    print("\nrelease_facts.py, two components")
    world, fake = World(base, "parts"), Fake()
    world.several(fake, {"api": "0.2.0", "web/app": "1.4.0"})
    plan, _ = world.cut(fake, "release", component="api")
    world.git("switch", "-q", "main")
    fake.record_deployment("web/app/v1.4.0", "web-app-prod", "live")
    fake.dev_deploy(world.git("rev-parse", "HEAD"), "api-dev")
    report = lines(world.repo, fake)
    api, web = section(report, "== releases: api"), section(report, "== releases: web/app")
    check("each component's tags", section(report, "== tags"),
          [f"api/v-tags (newest first): {plan.tag} api/v0.2.0", "web/app/v-tags (newest first): web/app/v1.4.0"])
    sha = world.git("rev-parse", "--short=7", "HEAD")
    check("  ...build string", said(api, "build string (a local build of this checkout)").split(" ")[0],
          f"{world.git('show', 'HEAD:api/version.txt')}-debug+{sha}")
    check("  ...last published release", (said(api, "last published release"), said(web, "last published release")),
          ("api/v0.2.0", "web/app/v1.4.0"))
    check("  ...release in flight", (said(api, "release in flight"), said(web, "release in flight")),
          (plan.tag, "none"))
    check("  ...stages, each from its own environments",
          (said(api, "stage prod"), said(web, "stage prod"), said(api, "stage dev")),
          ("no successful deployment recorded", "web/app/v1.4.0", f"{sha} (deployed from main)"))
    # a job's own deployment says success even where it deployed nothing: dev.py's record wins
    fake.record_deployment("a" * 40, "api-dev", "live", task="dev")
    fake.dev_deploy("b" * 40, "api-dev")
    check("  ...and with a record of dev.py's, what that says",
          said(section(lines(world.repo, fake), "== releases: api"), "stage dev"), "aaaaaaa (recorded by dev.yml)")


def command_line(base):
    print("\nrelease_facts.py, run as a script")
    world, _ = hotfix_world(base, "cli")
    world.write("sub/package.json", '{ "name": "x", "version": "0.3.0" }\n')
    world.commit("a package")
    before = refs(world)
    plugin = base / "plugin"  # a copy, so nothing another test compiled is counted
    for folder in ("scripts", "templates"):
        shutil.copytree(fakes.HERE.parent / folder, plugin / folder, ignore=shutil.ignore_patterns("__pycache__"))
    script = plugin / "scripts" / "release_facts.py"
    run = subprocess.run([sys.executable, str(script)], cwd=str(world.root / "sub"), capture_output=True,
                         encoding="utf-8")
    check("exits 0 with an origin on disk", (run.returncode, run.stderr), (0, ""))
    check("  ...reports releases and version fields",
          all(words in run.stdout for words in ("== releases", "last published release: not checked",
                                                "build-version for HEAD: 0.3.0+", "sub/package.json: version")))
    check("  ...writes nothing", refs(world), before)
    check("  ...not even bytecode", list(plugin.rglob("__pycache__")), [])
    (world.root / "scripts").mkdir()
    world.write("scripts/build_info.py", "")
    run = subprocess.run([sys.executable, str(script)], cwd=str(world.root), capture_output=True, encoding="utf-8")
    check("a repo with scripts/build_info.py has the one build string",
          ("build-version for HEAD" in run.stdout, "-debug+" in run.stdout), (False, True))


def main():
    fakes.isolate()
    with tempfile.TemporaryDirectory() as scratch:
        base = Path(scratch).resolve()  # macOS: /var is a link to /private/var
        print("test_facts.py")
        hotfix(base)
        release_line(base)
        unread(base)
        components(base)
        command_line(base)
    if fakes.failures:
        print(f"test_facts: {fakes.failures} failure(s)", file=sys.stderr)
        return 1
    print("test_facts: all passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
