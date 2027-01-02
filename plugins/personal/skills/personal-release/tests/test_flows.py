#!/usr/bin/env python3
"""The cut against the versioning standard's worked flows, and github.py against a stand-in.

Each flow of flows.json is built in a scratch repo whose origin is a local bare
repo, cut by templates/cut.py with a fake GitHub, and compared commit by
commit: the tag, what version.txt holds, the build code, the build string and
the changelog section. design.md "test_flows.py" says what each `test` field
means. test-release.sh runs this; needs only git and python3.
"""

import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True

HERE = Path(__file__).resolve().parent
FLOWS = HERE.parents[1] / "personal-standards" / "standards" / "versioning-flows" / "flows.json"
sys.path.insert(0, str(HERE))

import fakes  # noqa: E402  (puts templates/ on the path)
from fakes import FakeGitHub, FakeHooks, World, check, refusal  # noqa: E402

import build_info  # noqa: E402
import changelog  # noqa: E402
import cut  # noqa: E402
import github  # noqa: E402
import promote  # noqa: E402
import release  # noqa: E402

RUNS = (1, 3)
NOT_RUN = "needs the release branches branch.py and cut.py's `at` bring (m4)"


def release_state(stages):
    """A tag's GitHub Release follows the furthest stage the tag has reached."""
    if stages.get("prod") not in (None, "rejected"):
        return "published"
    return "prerelease" if {"prod", "beta", "staging"} & set(stages) else "draft"


def ship(world, fake, tag, stages):
    """What happens to a cut tag: release.py attaches its build, then promote.py
    takes it to the furthest stage the flow says it reached."""
    world.git("switch", "-q", "--detach", tag)
    world.write(f"dist/foo-{tag[1:].split('+')[0]}-linux-amd64.tar.gz", tag)
    release.Attach(world.repo, fake).apply(tag)
    world.git("switch", "-q", "main")
    (world.root / "dist" / f"foo-{tag[1:].split('+')[0]}-linux-amd64.tar.gz").unlink()
    reached = [stage for stage in ("test", "staging", "beta", "prod") if stage in stages]
    hooks = FakeHooks(fake)
    hooks.answers["prod"] = "submitted" if stages.get("prod") == "rejected" else "live"
    promoter = promote.Promote(world.repo, fake, hooks)
    promoter.apply(promoter.plan(tag, reached[-1]))


def run_flow(base, flow):
    number, events = flow["number"], flow["events"]
    world, fake = World(base, f"flow{number}"), FakeGitHub()
    world.start(events[0]["test"]["version"], events[0]["test"]["build_code"] // 100)
    world.write(".github/release.json", json.dumps({"components": {".": {"stages": ["dev", "test", "beta", "prod"],
                                                                        "auto": "test"}}}))
    world.write(".github/workflows/promote.yml", "name: Promote\n")
    shas, built = {}, []

    for event in events:
        test, name = event["test"], event["commit"]
        label = f"flow {number} {name}"
        how = test["do"]
        if how == "seed":
            world.write("version.txt", test["version"] + "\n")
            section = test.get("section")
            if section:
                date = " - 2026-01-01" if section["dated"] else ""
                entries = "".join(f"- Change {entry}\n" for entry in section["entries"])
                world.write("CHANGELOG.md", f"# Changelog\n\n## [{section['version']}]{date}\n\n{entries}")
            world.commit(event["what"][0])
        elif how == "merge":
            world.fragment(name, test["fragment"])
            world.commit(event["what"][0])
        elif how == "cut":
            plan, _ = world.cut(fake, test["cut"]["type"], test["cut"]["level"])
            check(f"{label}: cut {event['tag']}", plan.tag, event["tag"])
        elif how == "tail":
            check(f"{label}: the cut before it made this commit",
                  world.git("log", "-1", "--format=%s"), f"bump to v{test['version']}")
        else:
            check(f"{label}: a `do` this runner knows", how, "seed, merge, cut or tail")
            return

        tag = event.get("tag")
        commit = world.git("rev-parse", f"{tag}^{{commit}}" if tag and how == "cut" else "HEAD")
        if tag and how == "seed":
            world.tag(tag)
        shas[name] = commit[:7]
        built.append((label, commit, test["build_code"]))
        check(f"{label}: version.txt", world.git("show", f"{commit}:version.txt"), test["version"])
        check(f"{label}: build code", world.repo.build_code(commit), test["build_code"])

        if "reads" in event:
            world.git("switch", "-q", "--detach", commit)
            stamp = (world.repo.stamp_tag(tag) if test["built_by"] == "tag"
                     else world.repo.stamp(label=test["built_by"]))
            world.git("switch", "-q", "main")
            want = [event["reads"][0], event["reads"][1].replace(name, shas[name])]
            check(f"{label}: reads", [stamp["VERSION"], f"+{stamp['SHA']} ({stamp['BUILD_CODE']})"], want)

        if "section" in test:
            text = world.git("show", f"{commit}:CHANGELOG.md") + "\n"
            newest = changelog.newest_section(text)
            entries = [line[len("- Change "):] for line in text[newest.body:newest.end].splitlines()
                       if line.startswith("- ")]
            check(f"{label}: changelog section",
                  {"version": "v" + newest.version, "dated": newest.dated, "entries": entries}, test["section"])

        if tag and how == "cut":
            stages = event["stages"]
            ship(world, fake, tag, stages)
            check(f"{label}: the Release follows the furthest stage", fake.states[tag], release_state(stages))
            check(f"{label}: a deployment in each stage it reached",
                  [where for where, ref in fake.recorded if ref == tag],
                  [stage for stage in ("test", "staging", "beta", "prod") if stage in stages])
        elif tag:
            fake.states[tag] = release_state(event.get("stages", {}))

    for label, commit, code in built:
        if world.repo.build_code(commit) != code:
            check(f"{label}: build code at the flow's end", world.repo.build_code(commit), code)
    check(f"flow {number}: every build code holds at the end", True)
    check(f"flow {number}: origin has main and every tag", world.heads(world.origin), world.heads(world.root))
    check(f"flow {number}: nothing left uncommitted", world.repo.changes(), [])


# The cut with a GitHub that answers: what a run on git alone can't reach.

def released(world, fake):
    """v0.2.0 published, main working toward 0.2.1 with one fragment."""
    world.start("0.2.0")
    world.commit("release v0.2.0")
    world.tag("v0.2.0")
    fake.states["v0.2.0"] = "published"
    world.write("version.txt", "0.2.1\n")
    world.commit("bump to v0.2.1")
    world.fragment("fix", "fixed")
    world.commit("fix")


def cut_against_github(base):
    print("\ncut.py with a GitHub")
    world, fake = World(base, "github"), FakeGitHub()
    released(world, fake)
    cutter = cut.Cut(world.repo, fake, "2026-02-01")
    head = world.git("rev-parse", "HEAD")

    for state in ("failed", "running", "missing"):
        fake.checks[head] = state
        raised = refusal("ci.yml", lambda: cutter.plan("rc", "patch"))
        check(f"  ...{state}: an agent's prompt, unless only waiting helps",
              bool(raised.prompt) != bool(raised.next) and bool(raised.next) == (state == "running"))
    del fake.checks[head]

    fake.states["v0.2.1-rc.1"] = "draft"
    refusal("already has a Release for v0.2.1-rc.1", lambda: cutter.plan("rc", "patch"))
    del fake.states["v0.2.1-rc.1"]

    # origin turns the push down: the draft, the tag and the commits go
    hook = world.origin / "hooks" / "pre-receive"
    hook.write_text("#!/bin/sh\necho no pushes today >&2\nexit 1\n")
    hook.chmod(0o755)
    for kind in ("rc", "release", "bump"):
        level = "minor" if kind == "bump" else "patch"
        before = world.heads(world.root)
        plan = cutter.plan(kind, level)
        raised = refusal("the push failed", lambda: cutter.apply(plan))
        check(f"  ...{kind}: says what origin said", "no pushes today" in raised.why)
        check(f"  ...{kind}: main and the tags are as they were", world.heads(world.root), before)
        check(f"  ...{kind}: the tree is clean", world.repo.changes(), [])
        check(f"  ...{kind}: no draft is left", sorted(fake.states), ["v0.2.0"])
    check("  ...the two tagged kinds deleted their drafts", fake.deleted, ["v0.2.1-rc.1", "v0.2.1"])
    hook.unlink()

    # the draft can't be made: nothing is pushed
    def no_draft(tag, notes):
        raise build_info.Refusal("the draft Release couldn't be made", "gh said no")

    fake.create_draft, remote = no_draft, world.heads(world.origin)
    plan = cutter.plan("rc", "patch")
    refusal("the draft Release couldn't be made", lambda: cutter.apply(plan))
    check("  ...nothing pushed, nothing left", (world.heads(world.origin), world.heads(world.root)),
          (remote, remote))
    del fake.create_draft

    plan, summary = world.cut(fake, "release")
    check("the draft carries the changelog section", fake.notes["v0.2.1"], "### Fixed\n\n- Change fix")
    check("  ...and the summary links the tag to it",
          "[v0.2.1](https://github.com/example/flows/releases/tag/v0.2.1)" in summary.markdown())

    # A release that is only a draft hasn't been received: the level still counts from 0.2.0
    world.fragment("more")
    world.commit("more")
    check("a draft release isn't the last published", cutter.plan("rc", "minor").tag, "v0.3.0-rc.1")
    check("  ...version.txt, higher, wins over a patch", cutter.plan("rc", "patch").tag, "v0.2.2-rc.1")

    # Withdrawn (its Release deleted): the version is left unused and its section is renamed
    del fake.states["v0.2.1"]
    plan, _ = world.cut(fake, "rc")
    text = (world.root / "CHANGELOG.md").read_text()
    check("a withdrawn release's section becomes the next one's", plan.tag, "v0.2.2-rc.1")
    check("  ...renamed, undated, with both entries",
          "## [v0.2.2]\n" in text and "[v0.2.1]" not in text and "Change fix" in text and "Change more" in text)

    # A pre-release isn't published either; a published one moves the line on
    fake.states.update({"v0.2.2-rc.1": "prerelease", "v0.2.0": "published"})
    plan, _ = world.cut(fake, "release")
    fake.states[plan.tag] = "published"
    check("after it is published, patch counts from it", cutter.plan("rc", "patch").tag, "v0.2.3-rc.1")

    # Release tags with no Release and no Build line are from before cut.py: published
    old = World(base, "adopting")
    old.start("1.4.0")
    old.commit("1.4.0")
    old.tag("v1.4.0", built=False)
    old.commit("next")
    check("a tag from before cut.py counts as published",
          cut.Cut(old.repo, FakeGitHub(), "2026-02-01").plan("rc", "patch").tag, "v1.4.1-rc.1")

    # A CHANGELOG that never dated a released version isn't taken for a candidate's
    old.write("CHANGELOG.md", "# Changelog\n\n## [1.4.0]\n\n- Shipped\n")
    old.commit("undated")
    old.fragment("later")
    old.commit("later")
    old.cut(FakeGitHub(), "rc")
    text = (old.root / "CHANGELOG.md").read_text()
    check("a released section with no date is kept", "## [1.4.1]" in text and "## [1.4.0]\n\n- Shipped" in text)

    # Cut off mid-push: what landed is left alone, what didn't is undone
    for landed in (True, False):
        world, fake = World(base, f"cut-off-{landed}"), FakeGitHub()
        released(world, fake)
        cutter = cut.Cut(world.repo, fake, "2026-02-01")
        plan, before = cutter.plan("release", "patch"), world.heads(world.root)
        push = cutter.push

        def interrupted(*args, push=push, landed=landed):
            if landed:
                push(*args)
            raise KeyboardInterrupt

        cutter.push = interrupted
        try:
            cutter.apply(plan)
            check("an interrupted cut re-raises", False)
        except KeyboardInterrupt:
            pass
        if landed:
            check("interrupted after the push landed: the draft stays", fake.states.get("v0.2.1"), "draft")
            check("  ...and so does the tag", world.git("tag", "--list", "v0.2.1"), "v0.2.1")
        else:
            check("interrupted before it landed: undone", world.heads(world.root), before)
            check("  ...the draft too", "v0.2.1" not in fake.states)


def checkout_of(world):
    """What a cut must leave alone in the caller's checkout."""
    return (world.git("rev-parse", "HEAD"), world.git("symbolic-ref", "HEAD"), world.git("status", "--porcelain"),
            world.git("worktree", "list", "--porcelain").count("worktree "),
            world.git("for-each-ref", "--format=%(refname) %(objectname)", "refs/heads", "refs/tags"))


def on_origin(world):
    return world.git_in(world.origin, "for-each-ref", "--format=%(refname) %(objectname)", "refs/heads",
                        "refs/tags")


def moved_past(base, name):
    """v0.2.1-rc.1 in test, then more work on main."""
    world, fake = World(base, name), FakeGitHub()
    released(world, fake)
    world.cut(fake, "rc")
    world.fragment("later")
    world.commit("later")
    return world, fake


def refuse_pushes(world, said="no pushes today"):
    hook = world.origin / "hooks" / "pre-receive"
    hook.write_text(f"#!/bin/sh\necho {said} >&2\nexit 1\n")
    hook.chmod(0o755)
    return hook


def cut_at(base):
    print("\ncut.py --at")
    world, fake = moved_past(base, "at")
    cutter = cut.Cut(world.repo, fake, "2026-02-01")
    rc = world.git("rev-parse", "v0.2.1-rc.1^{commit}")

    before, there = checkout_of(world), on_origin(world)
    plan = cutter.plan("release", "patch", "v0.2.1-rc.1")
    text = cutter.preview(plan).text()
    check("a tag main has moved past: the cut would open the branch",
          (plan.branch, plan.opens, plan.tag, plan.head), ("release/v0.2", True, "v0.2.1", rc))
    check("  ...and says so", f"Would: open release/v0.2 at {rc[:7]}, fold" in text and
          "On: release/v0.2, which this cut would open" in text and "--at v0.2.1-rc.1" in text)
    check("  ...with no bump commit", "bump to" not in text and "push both" in text)
    check("  ...changing nothing", (checkout_of(world), on_origin(world)), (before, there))

    hook = refuse_pushes(world)
    raised = refusal("the push failed", lambda: cutter.apply(plan))
    check("a failed cut --at says what origin said", "no pushes today" in raised.why)
    check("  ...leaves origin as it was, with no branch", on_origin(world), there)
    check("  ...and the caller's checkout, with no tag or worktree", checkout_of(world), before)
    check("  ...and no draft", "v0.2.1" not in fake.states)
    hook.unlink()

    summary = cutter.apply(cutter.plan("release", "patch", "v0.2.1-rc.1"))
    head = world.branches()["release/v0.2"]
    check("the cut opens the branch and tags it, in one push",
          (world.git("rev-parse", "v0.2.1^{commit}"), world.git("rev-parse", f"{head}~1")), (head, rc))
    check("  ...leaving the caller on main, with no local branch",
          (world.git("symbolic-ref", "--short", "HEAD"), world.git("branch", "--list", "release/*")), ("main", ""))
    check("  ...version.txt on the branch is the candidate's",
          world.git("show", f"{head}:version.txt"), "0.2.1")
    check("  ...the summary says what it opened", f"opened release/v0.2 at {rc[:7]}" in summary.text()
          and "Then: once it is in prod, merge main into release/v0.2" in summary.text())

    # the branch moves, or goes, between the plan and the push
    world.fix("release/v0.2", "hotfix")
    fake.states["v0.2.1"] = "published"
    fake.record_deployment("v0.2.1", "prod", "live")
    plan = cutter.plan("release", "patch", "release/v0.2")
    world.fix("release/v0.2", "meanwhile")
    there = on_origin(world)
    raised = refusal("the push failed", lambda: cutter.apply(plan))
    check("a moved release branch isn't pushed over", (on_origin(world), "moved, made or deleted" in raised.why),
          (there, True))
    plan = cutter.plan("release", "patch", "release/v0.2")
    world.git_in(world.origin, "update-ref", "-d", "refs/heads/release/v0.2")
    refusal("the push failed", lambda: cutter.apply(plan))
    check("a deleted release branch isn't made again", world.branches(), {})
    check("  ...and the tag isn't left behind", world.git("tag", "--list", "v0.2.2"), "")

    world, fake = moved_past(base, "raced")
    cutter = cut.Cut(world.repo, fake, "2026-02-01")
    plan = cutter.plan("release", "patch", "v0.2.1-rc.1")
    world.git_in(world.origin, "update-ref", "refs/heads/release/v0.2", "refs/heads/main")
    there = on_origin(world)
    refusal("the push failed", lambda: cutter.apply(plan))
    check("a branch opened meanwhile isn't pushed over", on_origin(world), there)

    # what at= refuses
    world, fake = moved_past(base, "bad-at")
    cutter = cut.Cut(world.repo, fake, "2026-02-01")
    refusal("there is no branch, tag or commit nonsense", lambda: cutter.plan("rc", "patch", "nonsense"))
    refusal("there is no branch, tag or commit --help", lambda: cutter.plan("rc", "patch", "--help"))
    refusal("there is no branch release/v0.9 on origin", lambda: cutter.plan("rc", "patch", "release/v0.9"))
    world.git("switch", "-q", "-c", "topic")
    world.commit("topic", push=False)
    world.git("push", "-q", "origin", "topic")
    refusal("topic isn't a commit of main or of a version tag", lambda: cutter.plan("rc", "patch", "topic"))
    refusal("HEAD is on topic, not main", lambda: cutter.plan("rc", "patch"))
    check("at= reaches main from any checkout", cutter.plan("rc", "patch", "main").branch, "main")
    world.git("switch", "-q", "main")
    check("at= a commit that is main's head cuts on main", cutter.plan("rc", "patch", "HEAD").branch, "main")
    refusal("level=build repeats a release on its release branch",
            lambda: cutter.plan("release", "build"))
    refusal("level=build cuts a release again", lambda: cutter.plan("rc", "build"))


def cut_on_branch(base):
    print("\ncut.py on a release branch")
    world, fake = moved_past(base, "branch")
    world.cut(fake, "release")
    cutter = cut.Cut(world.repo, fake, "2026-02-01")
    world.git("push", "-q", "origin", "v0.2.1^{commit}:refs/heads/release/v0.2")
    refusal("level=minor isn't cut on a release branch",
            lambda: cutter.plan("release", "minor", "release/v0.2"))
    refusal("a bump is made on main", lambda: cutter.plan("bump", "minor", "release/v0.2"))

    # D15: the same version again, until its GitHub Release is published
    plan = cutter.plan("release", "build", "release/v0.2")
    check("level=build on an unpublished release is +2", plan.tag, "v0.2.1+2")
    fake.states["v0.2.1"] = "prerelease"
    check("  ...a pre-release isn't used up", cutter.plan("release", "build", "release/v0.2").tag, "v0.2.1+2")
    fake.states["v0.2.1"] = "published"
    raised = refusal("v0.2.1 can't be cut again", lambda: cutter.plan("release", "build", "release/v0.2"))
    check("  ...because it is published", "v0.2.1's GitHub Release is published" in raised.why and bool(raised.prompt))
    fake.states["v0.2.1"] = "draft"
    world.on_branch("release/v0.2")
    world.write(".github/release.json", json.dumps({"components": {".": {"stages": ["dev", "prod"],
                                                                        "tag_publishes": True}}}))
    world.commit("a library", push=False)
    world.push_branch("release/v0.2")
    raised = refusal("v0.2.1 can't be cut again", lambda: cutter.plan("release", "build", "release/v0.2"))
    check("  ...and never where the tag is the publication", "tag is its publication" in raised.why)

    # cut from a checkout of the branch: in place
    world.on_branch("release/v0.2")
    world.git("reset", "-q", "--hard", "HEAD~1")
    world.git("push", "-q", "--force", "origin", "release/v0.2")
    world.fix("release/v0.2", "hotfix")
    world.on_branch("release/v0.2")
    plan, summary = world.cut(fake, "release")
    check("on a checkout of the branch, no at= is needed",
          (plan.branch, plan.tag, plan.opens), ("release/v0.2", "v0.2.2", False))
    check("  ...the local branch moves with origin's",
          world.git("rev-parse", "HEAD"), world.branches()["release/v0.2"])
    world.commit("not pushed", push=False)
    refusal("release/v0.2 isn't origin/release/v0.2", lambda: cutter.plan("rc", "patch"))
    world.git("reset", "-q", "--hard", "origin/release/v0.2")
    world.git("switch", "-q", "main")
    refusal("v0.2.2 is already tagged",
            lambda: (world.git("push", "-q", "--force", "origin", "v0.2.1^{commit}:refs/heads/release/v0.2"),
                     cutter.plan("release", "patch", "release/v0.2")))
    world.git("push", "-q", "--force", "origin", "v0.2.2^{commit}:refs/heads/release/v0.2")

    # a squash-merged fix has no run of its own: its pull request's is read
    world.fix("release/v0.2", "squashed")
    head = world.branches()["release/v0.2"]
    fake.checks[head] = "missing"
    raised = refusal("ci.yml hasn't run", lambda: cutter.plan("rc", "patch", "release/v0.2"))
    check("  ...says how a branch's commit is read", "pull request that merged it into release/v0.2" in raised.prompt)
    number = fakes.open_pull(fake, world, "release/v0.2", base="release/v0.2")
    tested = world.git("rev-parse", "HEAD")
    fake.prs[number].update(state="closed", merged=True, head=tested, merge_sha=head)
    check("with it, the pull request's run counts", cutter.plan("rc", "patch", "release/v0.2").tag, "v0.2.3-rc.1")
    fake.checks[tested] = "failed"
    refusal("ci.yml failed", lambda: cutter.plan("rc", "patch", "release/v0.2"))
    del fake.checks[head]

    # main goes into the branch last
    world.fragment("on-main")
    world.commit("on main")
    world.merge_main("release/v0.2", "0.2.3")
    raised = refusal("main was merged into release/v0.2", lambda: cutter.plan("rc", "patch", "release/v0.2"))
    check("  ...with a prompt", bool(raised.prompt))

    # the build code has room for 99 commits on a branch
    world, fake = moved_past(base, "full")
    world.git("push", "-q", "origin", "v0.2.1-rc.1^{commit}:refs/heads/release/v0.2")
    world.on_branch("release/v0.2")
    for number in range(99):
        world.git("commit", "-q", "--allow-empty", "-m", f"fix {number}")
    world.push_branch("release/v0.2")
    refusal("release/v0.2 has no room", lambda: cut.Cut(world.repo, fake, "2026-02-01").plan("rc", "patch",
                                                                                            "release/v0.2"))


class Answers:
    """Stands in for subprocess.run: saved `gh api` output by a part of the path."""

    def __init__(self, answers, code=0, error=""):
        self.answers, self.code, self.error, self.calls = answers, code, error, []

    def __call__(self, command, **kwargs):
        self.calls.append((command, kwargs.get("input")))
        out = next((text for part, text in self.answers if any(part in word for word in command)), "[]")
        return subprocess.CompletedProcess(command, self.code, out, self.error)


def item(tag, draft=False, prerelease=False, number=1):
    return {"id": number, "tag_name": tag, "draft": draft, "prerelease": prerelease,
            "html_url": f"https://github.com/o/r/releases/{number}"}


def workflow(path, status="completed", conclusion="success", number=1, sha="a" * 40):
    return {"id": number, "path": f".github/workflows/{path}", "status": status, "conclusion": conclusion,
            "head_sha": sha, "html_url": f"https://github.com/o/r/actions/runs/{number}"}


def github_py():
    print("\ngithub.py")

    def public(kind):
        return sorted(name for name in dir(kind) if not name.startswith("_") and callable(getattr(kind, name)))

    check("the fake has GitHub's public methods", public(FakeGitHub), public(github.GitHub))
    check("  ...and so has NoGitHub", public(github.NoGitHub), public(github.GitHub))

    pages = json.dumps([item("v1.0.0", draft=True), item("v1.1.0", prerelease=True, number=2)]) + "\n" + json.dumps(
        [item("v1.0.0", number=3), item("v1.2.0", draft=True, number=4)])
    answers = Answers([("releases?", pages)])
    found = github.GitHub("o/r", answers).releases()
    check("releases() reads every page, the furthest state winning",
          {tag: release.state for tag, release in found.items()},
          {"v1.0.0": "published", "v1.1.0": "prerelease", "v1.2.0": "draft"})
    check("  ...through gh api, paginated, on the host",
          answers.calls[0][0], ["gh", "api", "--hostname", "github.com", "--method", "GET", "--paginate",
                                "repos/o/r/releases?per_page=100"])

    def ci(*runs, jobs=()):
        answers = Answers([("runs?head_sha", json.dumps({"workflow_runs": list(runs)})),
                           ("/jobs?", json.dumps({"jobs": [{"name": n, "conclusion": c} for n, c in jobs]}))])
        return github.GitHub("o/r", answers).ci("a" * 40)[0]

    check("ci: a green ci.yml passed", ci(workflow("ci.yml")), "passed")
    check("ci: none for the commit", ci(), "missing")
    check("ci: another commit's doesn't count", ci(workflow("ci.yml", sha="b" * 40)), "missing")
    check("ci: nor another workflow's", ci(workflow("lint.yml")), "missing")
    check("ci: still running", ci(workflow("ci.yml", status="in_progress", conclusion=None)), "running")
    check("ci: failed", ci(workflow("ci.yml", conclusion="failure")), "failed")
    check("ci: one green run is enough",
          ci(workflow("ci.yml", conclusion="failure"), workflow("ci.yml", number=2)), "passed")
    check("ci: dev.yml with green ci jobs, its deploy failed",
          ci(workflow("dev.yml", conclusion="failure"),
             jobs=[("ci / test", "success"), ("ci / build", "skipped"), ("deploy", "failure")]), "passed")
    check("ci: release.yml with a red ci job",
          ci(workflow("release.yml", conclusion="failure"), jobs=[("ci / test", "failure")]), "failed")
    check("ci: a skipped ci job proves nothing",
          ci(workflow("dev.yml"), jobs=[("ci", "skipped")]), "failed")
    check("ci: dev.yml with no ci job doesn't count", ci(workflow("dev.yml"), jobs=[("deploy", "success")]),
          "missing")

    answers = Answers([("repos/o/r/releases", json.dumps(item("v1.0.0", draft=True)))])
    github.GitHub("o/r", answers).create_draft("v1.0.0", "notes @someone")
    check("create_draft posts a draft as JSON on stdin", json.loads(answers.calls[0][1]),
          {"tag_name": "v1.0.0", "name": "v1.0.0", "body": "notes @someone", "draft": True})
    answers = Answers([("repos/o/r/releases", json.dumps(item("v1.0.0", draft=True, number=7)))])
    client = github.GitHub("o/r", answers)
    client.delete_draft("v1.0.0")
    check("delete_draft deletes nothing this run didn't make", answers.calls, [])
    client.create_draft("v1.0.0", "")
    client.delete_draft("v1.0.0")
    check("  ...and only the draft it did, by id",
          [command[-1] for command, _ in answers.calls if "DELETE" in command], ["repos/o/r/releases/7"])

    def missing(*args, **kwargs):
        raise FileNotFoundError("gh")

    refusal("GitHub can't be read", github.GitHub("o/r", missing).releases)
    raised = refusal("GitHub can't be read",
                     github.GitHub("o/r", Answers([], code=1, error="error\nnot logged in\n")).releases)
    check("  ...with what gh said", "not logged in" in raised.why)

    summary = github.Summary("Would cut v1")
    summary.add("Commits", "1 since v0", ["abc ``` <img src=x> ##[add-mask] end"])
    summary.add("Why", "a `tick` <b> [x](http://e) | #1")
    text = summary.markdown()
    check("the Markdown summary escapes a value", r"a \`tick\` &lt;b&gt; \[x\]\(http://e\) \| \#1" in text)
    check("  ...and fences lines in more ticks than they hold", "````text\n" in text)
    check("clean() breaks runner commands and hides URL credentials",
          build_info.clean("::error::x\n##[warning] https://u:secret@h/r\x1b[31m"),
          ": error::x ## [warning] https://***@h/r[31m")
    check("  ...indented ones too", build_info.clean("  ::add-mask::x"), "  : add-mask::x")


def connecting(base):
    print("\nconnect()")
    os.environ.pop("GH_HOST", None)

    def connect(*url, push=None):
        world = World(base, f"connect{len(list(base.iterdir()))}")
        world.git("remote", "remove", "origin")
        if url:
            world.git("remote", "add", "origin", url[0])
        if push:
            world.git("remote", "set-url", "--push", "origin", push)
        found = github.connect(world.repo)
        return None if isinstance(found, github.NoGitHub) else (found.host, found.name)

    check("no origin is a scratch repo", connect(), None)
    for url in ("/srv/x.git", "../x.git", "file:///srv/x.git", "./a:b/x"):
        check(f"{url} is on disk", connect(url), None)
    for url, want in (("https://github.com/o/r.git", ("github.com", "o/r")),
                      ("https://token:x@github.com/o/r", ("github.com", "o/r")),
                      ("git@github.com:o/r.git", ("github.com", "o/r")),
                      ("ssh://git@ssh.github.com:443/o/r.git", ("github.com", "o/r")),
                      ("https://git.example.com/o/r.git", ("git.example.com", "o/r"))):
        check(f"{url} is a remote", connect(url), want)
    check("a push URL that isn't on disk isn't a scratch repo",
          connect("/srv/x.git", push="git@github.com:o/r.git"), ("github.com", "o/r"))
    refusal("GitHub can't be read", lambda: connect("git@host:onlyone"))
    os.environ["GH_HOST"] = "github.com"
    check("GH_HOST names the host behind an ssh alias", connect("git@alias:o/r"), ("github.com", "o/r"))
    del os.environ["GH_HOST"]


def main():
    fakes.isolate()
    flows = json.loads(FLOWS.read_text(encoding="utf-8"))["flows"]
    with tempfile.TemporaryDirectory() as scratch:
        base = Path(scratch).resolve()  # macOS: /var is a link to /private/var
        print("test_flows.py")
        ran = []
        for flow in flows:
            if flow["number"] in RUNS:
                before = fakes.failures
                with contextlib.redirect_stdout(io.StringIO()) as quiet:  # the failures go to stderr
                    run_flow(base, flow)
                ran.append(flow["number"])
                result = "ok  " if fakes.failures == before else "FAIL"
                print(f"  {result}  flow {flow['number']} ({flow['title']}): "
                      f"{len(quiet.getvalue().splitlines())} checks passed")
            else:
                print(f"  not run: flow {flow['number']} ({flow['title']}): {NOT_RUN}")
        check("flows run", ran, list(RUNS))
        cut_against_github(base)
        cut_at(base)
        cut_on_branch(base)
        github_py()
        connecting(base)
    if fakes.failures:
        print(f"test_flows: {fakes.failures} failure(s)", file=sys.stderr)
        return 1
    print("test_flows: all passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
