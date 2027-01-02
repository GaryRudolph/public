#!/usr/bin/env python3
"""What happens to a tag after its cut: release.py, promote.py and deploy.py,
against a fake GitHub and scratch taps.

Each case is a scratch repo whose origin is a local bare repo, cut by cut.py.
test-release.sh runs this; needs only git and python3.
"""

import contextlib
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import types
from pathlib import Path

sys.dont_write_bytecode = True

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import fakes  # noqa: E402  (puts templates/ on the path)
from fakes import FakeGitHub, FakeHooks, World, check, refusal  # noqa: E402

import build_info  # noqa: E402
import deploy  # noqa: E402
import github  # noqa: E402
import promote  # noqa: E402
import release  # noqa: E402

STAGES = ["dev", "test", "beta", "prod"]


def pipeline_world(base, name, stages=STAGES, auto="test", promote=True):
    """A repo that has adopted the pipeline: v0.2.0 published, one fix waiting."""
    world, fake = World(base, name), FakeGitHub()
    world.start("0.2.0")
    world.write(".github/release.json", json.dumps({"components": {".": {"stages": stages, "auto": auto}}}))
    if promote:
        world.write(".github/workflows/promote.yml", "name: Promote\n")
    world.write(".gitignore", "dist/\nrelease-records.json\n")
    world.commit("release v0.2.0")
    world.tag("v0.2.0")
    fake.states["v0.2.0"] = "published"
    world.write("version.txt", "0.2.1\n")
    world.commit("bump to v0.2.1")
    world.fragment("fix", "fixed")
    world.commit("fix")
    return world, fake


def built(world, tag, files=None):
    """The release job's checkout: the tag, with its build in dist/."""
    world.git("switch", "-q", "--detach", tag)
    shutil.rmtree(world.root / "dist", ignore_errors=True)
    version = tag[1:].split("+")[0]
    for name, text in (files if files is not None else {f"foo-{version}-darwin-arm64.tar.gz": "mac",
                                                       f"foo-{version}-linux-amd64.tar.gz": "linux"}).items():
        world.write(f"dist/{name}", text)


def attach(world, fake, tag, **kwargs):
    return release.Attach(world.repo, fake, **kwargs).apply(tag)


def manifest(fake, tag):
    return json.loads(fake.files[tag]["manifest.json"][1])


def attaching(base):
    print("\nrelease.py")
    world, fake = pipeline_world(base, "attach")
    plan, _ = world.cut(fake, "rc")
    built(world, plan.tag)
    summary = attach(world, fake, plan.tag, run_url="https://github.com/example/flows/actions/runs/7")
    text = summary.text()
    check("attaches every file, the manifest last",
          fake.uploads, ["foo-0.2.1-rc.1-darwin-arm64.tar.gz", "foo-0.2.1-rc.1-linux-amd64.tar.gz",
                         "manifest.json"])
    found = manifest(fake, plan.tag)
    commit = world.git("rev-parse", "v0.2.1-rc.1^{commit}")
    check("  ...the manifest says what was built",
          {key: found[key] for key in found if key != "artifacts"},
          {"manifest": "v1", "tag": "v0.2.1-rc.1", "component": ".", "version": "0.2.1-rc.1", "commit": commit,
           "buildCode": world.repo.build_code(commit), "run": "https://github.com/example/flows/actions/runs/7"})
    check("  ...and pins each file", found["artifacts"][0],
          {"kind": "file", "name": "foo-0.2.1-rc.1-darwin-arm64.tar.gz",
           "digest": release.digest(world.root / "dist" / "foo-0.2.1-rc.1-darwin-arm64.tar.gz")})
    check("  ...the Release stays a draft", fake.states[plan.tag], "draft")
    check("  ...and test is started, from main", fake.dispatched,
          [("promote.yml", "main", {"tag": "v0.2.1-rc.1", "stage": "test", "dry_run": "false",
                                    "forward_only": "true"})])
    check("  ...asked, did and next", all(line in text for line in (
        "Asked: tag=v0.2.1-rc.1", "Did: attached 2 of 2 files and the manifest, started promote.yml for test",
        "Next: gh workflow run promote.yml -f tag=v0.2.1-rc.1 -f stage=beta -f dry_run=false")))

    del fake.uploads[:]
    built(world, plan.tag, {"foo-0.2.1-rc.1-darwin-arm64.tar.gz": "rebuilt"})
    summary = attach(world, fake, plan.tag)
    check("run again: the first build is kept", (fake.uploads, "already has its manifest" in summary.text()),
          ([], True))
    check("  ...and the promotion is started again", len(fake.dispatched), 2)

    # A run that stopped before the manifest: what is right stays, what isn't is replaced
    del fake.files[plan.tag]["manifest.json"]
    built(world, plan.tag)
    world.write("dist/foo-0.2.1-rc.1-linux-amd64.tar.gz", "linux, again")
    attach(world, fake, plan.tag)
    check("a half-attached Release is finished", fake.uploads,
          ["foo-0.2.1-rc.1-linux-amd64.tar.gz", "manifest.json"])
    check("  ...with the manifest matching what is there",
          all(a["digest"] == next(x.digest for x in fake.releases()[plan.tag].assets if x.name == a["name"])
              for a in manifest(fake, plan.tag)["artifacts"]))

    # An upload that failed leaves an empty asset behind: it counts as not there
    del fake.uploads[:]
    names = ("manifest.json", "foo-0.2.1-rc.1-linux-amd64.tar.gz")
    fake.starters.update(fake.files[plan.tag][name][0] for name in names)
    built(world, plan.tag)
    world.write("dist/foo-0.2.1-rc.1-linux-amd64.tar.gz", "linux, again")
    refusal("has no manifest", lambda: promoter(world, fake).plan(plan.tag, "test"))
    attach(world, fake, plan.tag)
    check("a half-made asset and manifest are replaced", fake.uploads,
          ["foo-0.2.1-rc.1-linux-amd64.tar.gz", "manifest.json"])
    check("  ...and the tag can be promoted", promoter(world, fake).plan(plan.tag, "test").tag.name, plan.tag)

    # What isn't a file comes from the records the workflow's own steps write
    del fake.files[plan.tag]
    image = {"kind": "image", "name": "us-docker.pkg.dev/foo/api/foo-api", "digest": "sha256:41ab"}
    built(world, plan.tag, {})
    world.write("release-records.json", json.dumps([image]))
    attach(world, fake, plan.tag, records="release-records.json")
    check("an image is listed without being a file", manifest(fake, plan.tag)["artifacts"], [image])
    del fake.files[plan.tag]
    for bad, why in (([{"kind": "image", "name": "x"}], "needs a digest"),
                     ([{"kind": "ftp", "name": "x"}], "isn't one of"),
                     ([{"kind": "file", "name": "x", "digest": "d"}], "a file goes in dist/"), ({}, "JSON list")):
        world.write("release-records.json", json.dumps(bad))
        raised = refusal("release-records.json can't be used",
                         lambda: attach(world, fake, plan.tag, records="release-records.json"))
        check(f"  ...{why}", why in raised.why)
    (world.root / "release-records.json").unlink()

    refusal("nothing to attach", lambda: attach(world, fake, plan.tag, records="release-records.json"))
    built(world, plan.tag, {"foo 1.tar.gz": "x"})
    refusal("dist/ holds foo 1.tar.gz", lambda: attach(world, fake, plan.tag))
    built(world, plan.tag, {"a/manifest.json": "x"})
    refusal("dist/ holds manifest.json", lambda: attach(world, fake, plan.tag))
    built(world, plan.tag, {"a/same": "1", "b/same": "2"})
    refusal("dist/ holds same twice", lambda: attach(world, fake, plan.tag))

    built(world, plan.tag)
    fake.states[plan.tag] = "prerelease"
    refusal("is already out, with no manifest", lambda: attach(world, fake, plan.tag))
    del fake.states[plan.tag]
    refusal("v0.2.1-rc.1 was withdrawn", lambda: attach(world, fake, plan.tag))
    world.git("switch", "-q", "main")
    world.commit("later")
    refusal("isn't at HEAD", lambda: attach(world, fake, plan.tag))

    # A tag pushed by hand has no draft, and no Build line to say one was deleted
    world.tag("v0.2.1-rc.2", built=False)
    built(world, "v0.2.1-rc.2")
    summary = attach(world, fake, "v0.2.1-rc.2")
    check("a tag pushed by hand gets its draft", fake.states["v0.2.1-rc.2"], "draft")
    check("  ...and the summary says so", "made the draft Release" in summary.text())

    # A checkout of a tag can leave it lightweight: the message is read from origin
    world.git("switch", "-q", "main")
    world.fragment("again", "fixed")
    world.commit("again")
    plan, _ = world.cut(fake, "rc")
    built(world, plan.tag)
    world.git("tag", "-f", plan.tag, f"{plan.tag}^{{commit}}")
    del fake.states[plan.tag]
    refusal("was withdrawn", lambda: attach(world, fake, plan.tag))

    # Which stage a tag reaches by itself
    for stages, auto, kind, promote, dispatched, after in (
            (["dev", "prod"], "prod", "rc", True, [], "-f type=release"),
            (["dev", "prod"], "prod", "release", True, ["prod"], "nothing; it goes to prod by itself"),
            (["dev", "beta", "prod"], None, "rc", True, [], "-f stage=beta"),
            (["dev", "beta", "prod"], None, "release", True, [], "-f stage=prod"),
            (STAGES, "test", "release", True, ["test"], "-f tag=v0.2.1 -f stage=prod"),
            (STAGES, "test", "rc", False, [], "the repo's own jobs")):
        name = f"auto-{auto}-{kind}-{int(promote)}-{len(stages)}"
        world, fake = pipeline_world(base, name, stages, auto, promote)
        plan, _ = world.cut(fake, kind)
        built(world, plan.tag)
        text = attach(world, fake, plan.tag).text()
        what = f"{kind} with stages {','.join(stages)}{'' if promote else ' and no promote.yml'}"
        check(f"{what}: starts {dispatched or 'nothing'}", [d[2]["stage"] for d in fake.dispatched], dispatched)
        check(f"  ...then {after}", after in text.split("Next: ")[1])

    check("a run on git alone refuses: the Release is on GitHub",
          refusal("origin isn't on GitHub", lambda: attach(world, github.NoGitHub(), plan.tag)).did, "nothing")


# The flow up to a built tag: cut it, then attach its build.

def shipped(world, fake, kind="release", level="patch"):
    """Cut a tag and attach its build, as cut.yml and release.yml do."""
    plan, _ = world.cut(fake, kind, level)
    built(world, plan.tag)
    attach(world, fake, plan.tag)
    world.git("switch", "-q", "main")
    shutil.rmtree(world.root / "dist")
    return plan.tag


def more(world, name):
    world.fragment(name, "fixed")
    world.commit(name)


def promoter(world, fake, hooks=None):
    return promote.Promote(world.repo, fake, hooks or FakeHooks(fake))


def move(world, fake, name, stage, hooks=None, only=None):
    mover = promoter(world, fake, hooks)
    return mover.apply(mover.plan(name, stage, only))


def lines(summary, label):
    return next(entry for entry in summary.rows if entry[0] == label)[2]


def promoting(base):
    print("\npromote.py")
    world, fake = pipeline_world(base, "promote")
    tag = shipped(world, fake)
    more(world, "next")
    candidate = shipped(world, fake, "rc")
    hooks = FakeHooks(fake)
    mover = promoter(world, fake, hooks)

    plan = mover.plan("latest", "prod")
    text = mover.preview(plan).text()
    check("latest for prod is the newest release, not a newer candidate", plan.tag.name, "v0.2.1")
    check("  ...the dry run names it", "Would promote v0.2.1 to prod" in text and "tag=latest (v0.2.1)" in text)
    check("  ...lists the stages in order, leaving out staging", lines(mover.preview(plan), "Would"),
          ["test: nothing → v0.2.1", "beta: nothing → v0.2.1", "prod: nothing → v0.2.1"])
    check("  ...says what the Release becomes", "Release: draft → published v0.2.1" in text)
    check("  ...and the command names the tag", "Next: python3 scripts/promote.py --tag v0.2.1 --stage prod" in text)
    check("  ...changing nothing", (fake.recorded, fake.states[tag], hooks.calls), ([], "draft", []))
    check("latest for beta is the newest of all", mover.plan("latest", "beta").tag.name, candidate)
    refusal("is a candidate", lambda: mover.plan(candidate, "prod"))

    summary = mover.apply(mover.plan("latest", "prod"))
    check("the run records three deployments, in order", fake.recorded,
          [("test", tag), ("beta", tag), ("prod", tag)])
    check("  ...publishes the Release and marks it latest", (fake.states[tag], fake.latest), ("published", tag))
    check("  ...deploys and points stage by stage, the Release changing before the pointer", hooks.calls,
          [("deploy", "test", tag), ("point", "test", tag, "draft"), ("deploy", "beta", tag),
           ("point", "beta", tag, "prerelease"), ("deploy", "prod", tag), ("point", "prod", tag, "published")])
    text = summary.text()
    check("  ...asked, did and next", all(line in text for line in (
        "Asked: tag=latest (v0.2.1) stage=prod", "  prod: nothing → v0.2.1",
        "Release: draft → published v0.2.1, marked latest", "Now: prod has v0.2.1", "Next: nothing")))
    check("  ...and links each stage's deployments",
          "[beta](https://github.com/example/flows/deployments/beta)" in summary.markdown())

    del hooks.calls[:]
    summary = mover.apply(mover.plan(tag, "prod"))
    check("run again: nothing is deployed or recorded",
          ([c[0] for c in hooks.calls], len(fake.recorded)), (["point"] * 3, 3))
    check("  ...and it says so", lines(summary, "Did"),
          [f"{stage}: already holds {tag}" for stage in ("test", "beta", "prod")])

    # A newer release is published: the older one moves no pointer, and lowers nothing
    newer = shipped(world, fake, "release", "minor")
    move(world, fake, newer, "prod")
    more(world, "later")
    old_recorded = list(fake.recorded)
    hooks = FakeHooks(fake)
    summary = move(world, fake, tag, "prod", hooks)
    check("a promotion to prod leaves newer earlier stages alone", lines(summary, "Did"),
          [f"test: keeps {newer}, which is newer", f"beta: keeps {newer}, which is newer",
           f"prod: {newer} → {tag} (a roll back)"])
    check("  ...records only the roll back", fake.recorded[len(old_recorded):], [("prod", tag)])
    check("  ...and moves no pointer", ([c for c in hooks.calls if c[0] == "point"], fake.latest), ([], newer))
    check("  ...saying why", f"prod: none moved, {newer} is newer" in summary.text())

    # An older tag that was never promoted: three deployments, no pointer
    world, fake = pipeline_world(base, "older")
    tag = shipped(world, fake)
    more(world, "next")
    newer = shipped(world, fake, "release", "minor")
    fake.states[newer] = "published"
    fake.record_deployment(newer, "nowhere", "live")
    hooks = FakeHooks(fake)
    summary = move(world, fake, tag, "prod", hooks)
    check("an older tag: a deployment in each stage", [w for w, ref in fake.recorded if ref == tag],
          ["test", "beta", "prod"])
    check("  ...and no pointer moves, even where the newer one never was",
          [c for c in hooks.calls if c[0] == "point"], [])
    check("  ...published, not marked latest", (fake.states[tag], fake.latest), ("published", None))

    # Four stages, and a candidate
    world, fake = pipeline_world(base, "four", ["dev", "test", "staging", "beta", "prod"])
    tag = shipped(world, fake, "rc")
    mover = promoter(world, fake)
    check("latest before any release is the candidate", mover.plan("latest", "beta").tag.name, tag)
    refusal("v0.2.0's Release has no manifest", lambda: mover.plan("latest", "prod"))  # from before the pipeline
    move(world, fake, tag, "staging")
    check("staging brings test along, and the Release is a pre-release",
          (fake.recorded, fake.states[tag]), ([("test", tag), ("staging", tag)], "prerelease"))
    release_tag = shipped(world, fake)
    plan = mover.plan("latest", "prod")
    check("  ...prod lists all four in order",
          [s.stage for s in plan.steps], ["test", "staging", "beta", "prod"])
    move(world, fake, candidate_of := tag, "beta")
    check("  ...a candidate stops at beta", fake.states[candidate_of], "prerelease")
    check("  ...with the cut of the release next",
          "Next: python3 scripts/cut.py --type release" in move(world, fake, tag, "beta").text())

    # One job a stage, as promote.yml runs it
    hooks = FakeHooks(fake)
    refusal("test doesn't hold v0.2.1 yet", lambda: move(world, fake, release_tag, "prod", hooks, only="prod"))
    check("  ...having done nothing", hooks.calls, [])
    for stage in ("test", "staging", "beta"):
        summary = move(world, fake, release_tag, "prod", hooks, only=stage)
        check(f"--only {stage} does that stage alone", [c[1] for c in hooks.calls if c[0] == "deploy"][-1], stage)
        check("  ...and says the run goes on", "Next: this run goes on to prod" in summary.text())
    move(world, fake, release_tag, "prod", hooks, only="prod")
    check("  ...then prod publishes", fake.states[release_tag], "published")
    refusal("isn't on the way", lambda: mover.plan(release_tag, "beta", only="prod"))

    # A store has it: submitted, then released
    world, fake = pipeline_world(base, "store")
    tag = shipped(world, fake)
    hooks = FakeHooks(fake)
    hooks.answers["prod"] = "submitted"
    summary = move(world, fake, tag, "prod", hooks)
    check("submitted: the Release stays a pre-release", fake.states[tag], "prerelease")
    check("  ...prod is recorded as submitted", fake.deployed[-1][1:], (tag, "prod", "submitted"))
    check("  ...prod's pointer waits", [c[1] for c in hooks.calls if c[0] == "point"], ["test", "beta"])
    check("  ...and the next step is the same command",
          f"Next: python3 scripts/promote.py --tag {tag} --stage prod" in summary.text())
    count = len(fake.deployed)
    move(world, fake, tag, "prod", hooks)
    check("still submitted: nothing new is recorded", len(fake.deployed), count)
    hooks.answers["prod"] = "live"
    summary = move(world, fake, tag, "prod", hooks)
    check("released by the store: published, recorded and pointed",
          (fake.states[tag], fake.deployed[-1][3], hooks.calls[-1][:2]), ("published", "live", ("point", "prod")))

    # A store can hold a build at beta too (Apple reviews an external TestFlight build)
    world, fake = pipeline_world(base, "review")
    tag = shipped(world, fake)
    hooks = FakeHooks(fake)
    hooks.answers["test"] = "submitted"
    move(world, fake, tag, "test", hooks)
    check("submitted at test: the Release stays a draft, not public", fake.states[tag], "draft")
    hooks.answers.update(test="live", beta="submitted")
    move(world, fake, tag, "beta", hooks)
    check("submitted at beta: a pre-release, its pointer waiting",
          (fake.states[tag], [c[1] for c in hooks.calls if c[0] == "point"]), ("prerelease", ["test"]))
    move(world, fake, tag, "prod", hooks, only="prod")
    check("  ...which doesn't hold prod back", fake.states[tag], "published")

    # It stops partway
    world, fake = pipeline_world(base, "partway")
    tag = shipped(world, fake)
    hooks = FakeHooks(fake)
    hooks.fails.add("beta")
    raised = refusal("beta couldn't be deployed", lambda: move(world, fake, tag, "prod", hooks))
    check("  ...says what was done", raised.did.startswith("test: nothing → v0.2.1. What is done is skipped"))
    check("  ...and the command to run again", raised.next, f"python3 scripts/promote.py --tag {tag} --stage prod")
    check("  ...prod untouched", (fake.recorded, fake.states[tag]), ([("test", tag)], "draft"))
    hooks.fails.clear()
    move(world, fake, tag, "prod", hooks)
    check("  ...and the next run finishes", [w for w, _ in fake.recorded], ["test", "beta", "prod"])

    def crash(stage, built):
        raise KeyError("boom")

    world, fake = pipeline_world(base, "crash")
    tag = shipped(world, fake)
    hooks = FakeHooks(fake)
    hooks.deploy = crash
    with contextlib.redirect_stderr(io.StringIO()) as quiet:
        refusal("a step failed", lambda: move(world, fake, tag, "test", hooks))
    check("  ...with the traceback in the log", "KeyError" in quiet.getvalue())
    hooks.deploy = lambda stage, built: None
    refusal("deploy.py's answer can't be used", lambda: move(world, fake, tag, "test", hooks))


def forward_only(base):
    print("\npromote.py --forward-only, as release.yml starts it")
    world, fake = pipeline_world(base, "late")
    older = shipped(world, fake, "rc")
    more(world, "next")
    newer = shipped(world, fake, "rc")
    move(world, fake, newer, "test")
    before = list(fake.recorded)
    hooks = FakeHooks(fake)
    mover = promoter(world, fake, hooks)
    plan = mover.plan(older, "test", forward_only=True)
    summary = mover.apply(plan)
    check("a late run leaves the newer candidate in test", (fake.recorded, hooks.calls), (before, []))
    check("  ...and says how to roll it back if that is wanted",
          f"Now: test keeps {newer}, which is newer" in summary.text()
          and f"Next: to roll test back: python3 scripts/promote.py --tag {older} --stage test" in summary.text())
    check("  ...without it, naming the stage rolls it back",
          [s.action for s in mover.plan(older, "test").steps], ["deploy"])
    check("  ...and a newer tag still moves forward",
          [s.action for s in mover.plan(newer, "beta", forward_only=True).steps], ["done", "deploy"])
    real, here = promote.connect, Path.cwd()
    promote.connect = lambda repo: fake
    try:
        os.chdir(world.root)
        out, err = (io.TextIOWrapper(io.BytesIO(), encoding="utf-8", write_through=True) for _ in range(2))
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = promote.main(["--tag", older, "--stage", "test", "--forward-only", "--plan"])
    finally:
        promote.connect = real
        os.chdir(here)
    check("--plan with nothing to do: an empty list for the workflow, a summary on stderr",
          (code, out.buffer.getvalue().decode(), "Nothing to promote" in err.buffer.getvalue().decode()),
          (0, f"tag={older}\nstages=[]\n", True))


def refusing(base):
    print("\npromote.py refusals")
    world, fake = pipeline_world(base, "refuses", ["dev", "test", "prod"])
    tag = shipped(world, fake)
    mover = promoter(world, fake)
    refusal("dev isn't a stage to promote to", lambda: mover.plan(tag, "dev"))
    refusal("beta isn't a stage to promote to", lambda: mover.plan(tag, "beta"))
    empty = World(base, "empty")
    empty.start("0.1.0")
    empty.commit("start")
    refusal("nothing can go to prod yet", lambda: promoter(empty, FakeGitHub()).plan("latest", "prod"))
    refusal("no release or candidate tag v9.9.9", lambda: mover.plan("v9.9.9", "test"))
    refusal("no release or candidate tag nonsense", lambda: mover.plan("nonsense", "test"))
    world.tag("v0.1.0", built=False)
    refusal("v0.1.0 has no GitHub Release", lambda: promoter(world, fake).plan("v0.1.0", "test"))
    refusal("origin isn't on GitHub", lambda: promoter(world, github.NoGitHub()).plan(tag, "test"))

    good = manifest(fake, tag)
    number = fake.files[tag]["manifest.json"][0]
    for why, change in (("manifest 'v2' isn't one", {"manifest": "v2"}),
                        ("kind 'ftp' isn't one", {"artifacts": [{"kind": "ftp", "name": "x"}]}),
                        ("it is another tag's", {"tag": "v0.2.2"}),
                        ("names another commit", {"commit": "0" * 40}),
                        ("isn't on the Release", {"artifacts": [{"kind": "file", "name": "x", "digest": "sha256:1"}]}),
                        ("isn't the shape", {"buildCode": "many"})):
        fake.files[tag]["manifest.json"] = (number, json.dumps(dict(good, **change)).encode())
        raised = refusal("manifest can't be used", lambda: mover.plan(tag, "test"))
        check(f"  ...{why}", why in raised.why)
    del fake.files[tag]["manifest.json"]
    refusal("has no manifest", lambda: mover.plan(tag, "test"))

    del fake.states[tag]
    refusal("v0.2.1 was withdrawn", lambda: mover.plan(tag, "test"))
    check("latest passes over a withdrawn tag", mover.resolve("latest", "prod", fake.releases()).name, "v0.2.0")


def command_line(base):
    print("\npromote.py, from the command line")
    world, fake = pipeline_world(base, "cli")
    tag = shipped(world, fake)
    real, here = promote.connect, Path.cwd()
    promote.connect = lambda repo: fake
    try:
        os.chdir(world.root)
        for args, code, wanted in (
                (["--stage", "prod", "--plan"], 0, f'tag={tag}\nstages=["test", "beta", "prod"]\n'),
                (["--tag", "", "--stage", "prod", "--dry-run"], 0, "Would promote v0.2.1 to prod"),
                (["--tag", tag, "--stage", "staging", "--dry-run"], 1, "Refused to promote: staging isn't")):
            out = io.TextIOWrapper(io.BytesIO(), encoding="utf-8", write_through=True)
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
                got = promote.main(args)
            check(f"{' '.join(args)}", (got, wanted in out.buffer.getvalue().decode()), (code, True))
    finally:
        promote.connect = real
        os.chdir(here)
    check("  ...none of which changed anything", (fake.recorded, fake.states[tag]), ([], "draft"))


def scratch_repo(base, name):
    """A bare tap or bucket with one commit on main."""
    bare, work = base / f"{name}.git", base / f"{name}.work"
    World.git_in(base, "init", "-q", "--bare", str(bare))
    World.git_in(bare, "symbolic-ref", "HEAD", "refs/heads/main")
    World.git_in(base, "init", "-q", str(work))
    World.git_in(work, "symbolic-ref", "HEAD", "refs/heads/main")
    World.git_in(work, "-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-q", "--allow-empty",
                 "-m", "start")
    World.git_in(work, "push", "-q", str(bare), "main")
    return bare


def show(bare, path):
    return World.git_in(bare, "show", f"main:{path}")


def tree(bare):
    return World.git_in(bare, "ls-tree", "-r", "--name-only", "main").split()


def deploying(base):
    print("\ndeploy.py, the CLI case")
    world, fake = pipeline_world(base, "deploying", ["dev", "test", "staging", "beta", "prod"])
    repos = {f"o/{name}": scratch_repo(base, name) for name in ("tap", "bucket", "nonprod")}
    cli = deploy.Cli("foo", 'Says "foo" #{not ruby}', "o/tap", "o/bucket", "o/nonprod")
    hooks = deploy.Hooks(world.repo, cli, remote=lambda name: str(repos[name]), env={})

    def files(version):
        return {f"foo-{version}-{system}": f"{system} {version}" for system in
                ("darwin-arm64.tar.gz", "darwin-amd64.tar.gz", "linux-amd64.tar.gz", "windows-amd64.zip")}

    def release_of(kind):
        plan, _ = world.cut(fake, kind)
        built(world, plan.tag, files(plan.tag[1:]))
        attach(world, fake, plan.tag)
        world.git("switch", "-q", "main")
        shutil.rmtree(world.root / "dist")
        return plan.tag

    tag = release_of("release")
    summary = move(world, fake, tag, "prod", hooks)
    check("the non-prod tap gets foo-test and foo-staging, each with its own copy of the files",
          [p for p in tree(repos["o/nonprod"]) if "linux" in p],
          ["files/foo-staging/0.2.1/foo-0.2.1-linux-amd64.tar.gz",
           "files/foo-test/0.2.1/foo-0.2.1-linux-amd64.tar.gz"])
    check("  ...the main tap only foo-beta and foo", tree(repos["o/tap"]), ["Formula/foo-beta.rb", "Formula/foo.rb"])
    check("  ...and so the bucket", tree(repos["o/bucket"]), ["bucket/foo-beta.json", "bucket/foo.json"])
    text = show(repos["o/tap"], "Formula/foo-beta.rb")
    sha = hashlib.sha256(b"linux-amd64.tar.gz 0.2.1").hexdigest()
    check("foo-beta downloads the tag's own asset, pinned", all(line in text for line in (
        'class FooBeta < Formula', 'version "0.2.1"',
        'url "https://github.com/example/flows/releases/download/v0.2.1/foo-0.2.1-linux-amd64.tar.gz"',
        f'sha256 "{sha}"', 'bin.install "foo" => "foo-beta"', r'desc "Says \"foo\" \#{not ruby}"')))
    check("  ...an Intel Mac and an Arm Mac each theirs", text.count("on_arm do") + text.count("on_intel do"), 3)
    check("  ...foo installs under its own name", 'bin.install "foo"\n' in show(repos["o/tap"], "Formula/foo.rb"))
    text = show(repos["o/nonprod"], "Formula/foo-test.rb")
    check("foo-test downloads the tap's copy",
          'url "https://raw.githubusercontent.com/o/nonprod/HEAD/files/foo-test/0.2.1/'
          'foo-0.2.1-linux-amd64.tar.gz"' in text)
    found = json.loads(show(repos["o/bucket"], "bucket/foo-beta.json"))
    check("the Scoop manifest", (found["version"], found["bin"], sorted(found["architecture"])),
          ("0.2.1", [["foo.exe", "foo-beta"]], ["64bit"]))
    check("  ...and the summary says what moved", "prod: foo → 0.2.1 in o/tap" in summary.text())

    heads = [World.git_in(bare, "rev-parse", "main") for bare in repos.values()]
    summary = move(world, fake, tag, "prod", hooks)
    check("run again: no commit, and it says so", ([World.git_in(b, "rev-parse", "main") for b in repos.values()],
                                                  "prod: foo already reads 0.2.1 in o/tap" in summary.text()),
          (heads, True))

    more(world, "candidate")
    candidate = release_of("rc")
    move(world, fake, candidate, "test", hooks)
    check("a new candidate in test replaces foo-test's copies",
          [p for p in tree(repos["o/nonprod"]) if p.startswith("files/foo-test/") and "linux" in p],
          ["files/foo-test/0.2.2-rc.1/foo-0.2.2-rc.1-linux-amd64.tar.gz"])

    text = deploy.formula(cli, "foo", "0.2.1", 1, {("linux", "amd64"): ("u", "s")}, "h")
    check("v0.2.1+2 keeps the version and raises the revision", '  version "0.2.1"\n  revision 1\n' in text)
    check("an asset may end in its +sha", deploy.archives("foo", "0.2.1", ["foo-0.2.1-linux-amd64+abc1234.tar.gz"]),
          {("linux", "amd64"): "foo-0.2.1-linux-amd64+abc1234.tar.gz"})

    # Names point() can't use refuse at deploy(), before anything is published
    named, names = pipeline_world(base, "badnames", ["dev", "prod"], None)
    plan, _ = named.cut(names, "release")
    built(named, plan.tag, {"foo_0.2.1_linux_amd64.tar.gz": "x"})
    attach(named, names, plan.tag)
    named.git("switch", "-q", "main")
    bad = deploy.Hooks(named.repo, cli, remote=lambda name: str(repos[name]), env={})
    refusal("there is no archive to point at", lambda: move(named, names, plan.tag, "prod", bad))
    check("  ...the Release is still a draft, nothing recorded", (names.states[plan.tag], names.recorded),
          ("draft", []))
    gone = deploy.Hooks(named.repo, cli, remote=lambda name: str(base / "no-such-repo"), env={})
    built_tag = types.SimpleNamespace(version="0.2.1", files=lambda: [{"name": "foo-0.2.1-linux-amd64.tar.gz"}])
    refusal("couldn't be written", lambda: gone.deploy("prod", built_tag))

    # dev: every merge, from the files the run built
    stamp = world.repo.stamp(label="dev", rev="HEAD")
    for name, data in files(stamp["VERSION"]).items():
        world.write(f"dist/{name}", data)
    did = hooks.dev("dist")
    version = f"{stamp['RELEASE']}-dev.{stamp['BUILD_CODE']}"
    check("dev moves foo-dev in the non-prod tap", did, [f"foo-dev → {version} in o/nonprod"])
    check("  ...its version rising with the build code",
          f'version "{version}"' in show(repos["o/nonprod"], "Formula/foo-dev.rb"))

    without = deploy.Hooks(world.repo, cli._replace(nonprod=None), remote=lambda name: str(repos[name]), env={})
    check("no non-prod tap: dev has nothing to move", "nothing to move" in without.dev("dist")[0])
    refusal("deploy.py isn't filled in", lambda: deploy.Hooks(world.repo, None).deploy("test", None))
    refusal("TAP_TOKEN isn't set", lambda: deploy.Hooks(world.repo, cli, env={}).tap("o/tap"))
    tap = deploy.Hooks(world.repo, cli, env={"TAP_TOKEN": "secret"}).tap("o/tap")
    check("the token is in the environment, never in the URL",
          ("secret" in tap.url, tap.env["GIT_CONFIG_KEY_0"]), (False, "http.https://github.com/.extraheader"))

    done = subprocess.run([sys.executable, str(fakes.TEMPLATES / "deploy.py"), "dev"], cwd=str(world.root),
                          capture_output=True, encoding="utf-8")
    check("the template's own deploy.py refuses until it is filled in",
          (done.returncode, "Refused to deploy to dev: deploy.py isn't filled in" in done.stderr), (1, True))


def github_py():
    print("\ngithub.py, assets and dispatch")
    calls = []

    def run(answer):
        def stand_in(command, **kwargs):
            calls.append((command, kwargs.get("input")))
            out = answer if "encoding" in kwargs or isinstance(answer, bytes) else answer.encode()
            return subprocess.CompletedProcess(command, 0, out, "" if "encoding" in kwargs else b"")
        return stand_in

    item = {"id": 5, "tag_name": "v1.0.0", "draft": True, "prerelease": False, "html_url": "u",
            "upload_url": "https://uploads.github.com/repos/o/r/releases/5/assets{?name,label}",
            "assets": [{"id": 9, "name": "manifest.json", "digest": "sha256:ab"}]}
    twice = [dict(item, id=4, assets=[]), item]
    found = github.GitHub("o/r", run(json.dumps(twice))).releases()["v1.0.0"]
    check("releases() reads the assets, preferring the draft with the manifest",
          (found.id, found.assets), (5, (github.Asset(9, "manifest.json", "sha256:ab"),)))

    del calls[:]
    github.GitHub("o/r", run('{"id": 10, "name": "a+b.tgz"}')).upload_asset(found, "/tmp/a+b.tgz", "a+b.tgz")
    check("upload_asset posts the file to the Release's upload URL", calls[0][0][4:],
          ["--method", "POST", "-H", "Content-Type: application/octet-stream",
           "https://uploads.github.com/repos/o/r/releases/5/assets?name=a%2Bb.tgz", "--input", "/tmp/a+b.tgz"])
    del calls[:]
    data = github.GitHub("o/r", run(b"\x00\xff")).asset(9)
    check("asset() returns the bytes", (data, calls[0][0][-1]), (b"\x00\xff", "repos/o/r/releases/assets/9"))
    del calls[:]
    github.GitHub("o/r", run("")).dispatch("promote.yml", "main", {"tag": "v1.0.0"})
    check("dispatch() sends the ref and the inputs", (calls[0][0][-3], json.loads(calls[0][1])),
          ("repos/o/r/actions/workflows/promote.yml/dispatches", {"ref": "main", "inputs": {"tag": "v1.0.0"}}))

    del calls[:]
    client = github.GitHub("o/r", run("{}"))
    client.set_release(found, "v1.0.0", "prerelease", latest=True)
    client.set_release(found, "v1.0.0", "published", latest=False)
    check("set_release: a pre-release, then published, never latest unless asked",
          [(c[-3], json.loads(body)) for c, body in calls],
          [("repos/o/r/releases/5", {"tag_name": "v1.0.0", "draft": False, "prerelease": True,
                                     "make_latest": "false"}),
           ("repos/o/r/releases/5", {"tag_name": "v1.0.0", "draft": False, "prerelease": False,
                                     "make_latest": "false"})])
    del calls[:]
    two = '[{"id": 3, "ref": "v1.0.0"}, {"id": 4, "ref": "v1.1.0"}]'
    listed = github.GitHub("o/r", run(two)).deployments("api-prod")
    check("deployments() asks for promotions only, and puts the newest first", (listed, calls[0][0][-1]),
          ([github.Deployment(4, "v1.1.0"), github.Deployment(3, "v1.0.0")],
           "repos/o/r/deployments?environment=api-prod&task=promote&per_page=100"))
    statuses = '[{"state": "inactive"}, {"state": "success", "description": "submitted"}]'
    check("succeeded() counts a success that was later marked inactive",
          (github.GitHub("o/r", run(statuses)).succeeded(3),
           github.GitHub("o/r", run('[{"state": "failure"}]')).succeeded(3)), ("submitted", None))
    del calls[:]
    github.GitHub("o/r", run('{"id": 8}')).record_deployment("v1.0.0", "prod", "live", "https://run")
    (made, body), (status, status_body) = calls
    check("record_deployment records the deployment, then its success",
          (json.loads(body), status[-3], json.loads(status_body)),
          ({"ref": "v1.0.0", "environment": "prod", "task": "promote", "auto_merge": False, "required_contexts": [],
            "description": "live", "production_environment": True},
           "repos/o/r/deployments/8/statuses", {"state": "success", "description": "live",
                                                "log_url": "https://run"}))


def main():
    fakes.isolate()
    with tempfile.TemporaryDirectory() as scratch:
        base = Path(scratch).resolve()  # macOS: /var is a link to /private/var
        print("test_pipeline.py")
        attaching(base)
        promoting(base)
        forward_only(base)
        refusing(base)
        command_line(base)
        deploying(base)
        github_py()
    if fakes.failures:
        print(f"test_pipeline: {fakes.failures} failure(s)", file=sys.stderr)
        return 1
    print("test_pipeline: all passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
