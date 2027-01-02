#!/usr/bin/env python3
"""What happens to a tag after its cut: release.py, promote.py, deploy.py and the
release branches of branch.py, against a fake GitHub and scratch taps.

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

import branch  # noqa: E402
import build_info  # noqa: E402
import cut  # noqa: E402
import deploy  # noqa: E402
import dev  # noqa: E402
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

def shipped(world, fake, kind="release", level="patch", at=None, past=()):
    """Cut a tag and attach its build, as cut.yml and release.yml do.

    `past` are releases left in flight that the cut gets past, as tags made
    before the lock can be: what a promotion does with several is tested here.
    """
    kept = {tag: fake.states[tag] for tag in past}
    fake.states.update({tag: "published" for tag in past})
    plan, _ = world.cut(fake, kind, level, at)
    fake.states.update(kept)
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
    candidate = shipped(world, fake, "rc", past=(tag,))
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
    newer = shipped(world, fake, "release", "minor", past=(tag,))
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


def brancher(world, fake):
    return branch.Branch(world.repo, fake)


def open_at(world, fake, tag="latest"):
    opener = brancher(world, fake)
    return opener.apply(opener.plan("open", tag))


def close(world, fake):
    closer = brancher(world, fake)
    return closer.apply(closer.plan("close"))


def closing(world, fake):
    return lambda: brancher(world, fake).plan("close")


def released_and_in_prod(base, name):
    """v0.2.1 published, with release/v0.2 open at it."""
    world, fake = pipeline_world(base, name)
    tag = shipped(world, fake)
    move(world, fake, tag, "prod")
    open_at(world, fake)
    return world, fake


def hotfixed(base, name):
    """...and v0.2.2 cut on the branch, not yet promoted."""
    world, fake = released_and_in_prod(base, name)
    world.fix("release/v0.2", "hotfix")
    return world, fake, shipped(world, fake, at="release/v0.2")


def opening(base):
    print("\nbranch.py --action open")
    world, fake = pipeline_world(base, "open")
    tag = shipped(world, fake)
    more(world, "next")
    opener = brancher(world, fake)
    raised = refusal("v0.2.1 isn't in prod yet", lambda: opener.plan("open"))
    check("  ...a branch behind a release in flight couldn't cut: open it at that release",
          "--action open --tag v0.2.1" in raised.prompt and opener.plan("open", tag).branch == "release/v0.2")
    fake.reads_only = True  # the draft in flight isn't listed, so it would read as withdrawn and be opened past
    refusal("this token may not see draft Releases", lambda: opener.plan("open"))
    check("  ...no branch is made", world.branches(), {})
    fake.reads_only = False
    fake.record_deployment(tag, "prod", "submitted")
    plan = opener.plan("open")
    text = opener.preview(plan).text()
    check("latest is the newest published release, not a draft", plan.tag.name, "v0.2.0")
    check("  ...the dry run names it",
          "Would open release/v0.2 at v0.2.0" in text and "tag=latest (v0.2.0)" in text and
          "Next: python3 scripts/branch.py --action open --tag v0.2.0" in text)
    check("  ...changing nothing", world.branches(), {})
    summary = open_at(world, fake, tag)
    head = world.git("rev-parse", "v0.2.1^{commit}")
    check("open makes the branch at the tag", world.branches(), {"release/v0.2": head})
    check("  ...asked, did and next, with level=build for an unpublished release", all(
        line in summary.text() for line in (
            "Asked: action=open tag=v0.2.1", f"Did: made release/v0.2 on origin at {head[:7]}",
            "Next: python3 scripts/cut.py --type release --level build --at release/v0.2")))
    raised = refusal("release/v0.2 is already open", lambda: opener.plan("open", "v0.2.0"))
    check("  ...a second one is refused, with a prompt", "--at release/v0.2" in raised.prompt)

    world, fake = pipeline_world(base, "open-none")
    del fake.states["v0.2.0"]
    refusal("there is no published release", lambda: brancher(world, fake).plan("open"))
    refusal("there is no release or candidate tag v9.9.9", lambda: brancher(world, fake).plan("open", "v9.9.9"))
    refusal("no release branch is open", closing(world, fake))
    fake.states["v0.2.0"] = "published"
    opener = brancher(world, fake)
    plan = opener.plan("open")
    world.git_in(world.origin, "update-ref", "refs/heads/release/v0.2", "refs/heads/main")
    taken = world.branches()
    refusal("release/v0.2 is already open", lambda: opener.apply(plan))
    # made between that look and the push: the empty lease turns it down
    look, world.repo.release_branches = world.repo.release_branches, lambda: {}
    refusal("release/v0.2 couldn't be made", lambda: opener.apply(plan))
    world.repo.release_branches = look
    check("  ...one made meanwhile is left where it is", world.branches(), taken)
    world.git_in(world.origin, "update-ref", "refs/heads/release/v0.3", "refs/heads/main")
    refusal("more than one release branch is open", closing(world, fake))


def closing_unused(base):
    print("\nbranch.py --action close: nothing cut, or all of it withdrawn")
    world, fake = released_and_in_prod(base, "unused")
    head = world.branches()["release/v0.2"]
    closer = brancher(world, fake)
    plan = closer.plan("close")
    text = closer.preview(plan).text()
    check("nothing cut: it may go", "Why: nothing new was cut on it since" in text or "Why: nothing was cut on it" in text)
    check("  ...changing nothing on a dry run", world.branches(), {"release/v0.2": head})
    summary = close(world, fake)
    check("  ...deleted, with the head and how to restore it", (world.branches(), all(
        line in summary.text() for line in (
            "Did: deleted release/v0.2", f"Deleted: release/v0.2 at {head}",
            f"Restore: gh api repos/example/flows/git/refs -f ref=refs/heads/release/v0.2 -f sha={head}",
            "Next: python3 scripts/cut.py --type rc --level patch"))), ({}, True))

    world, fake = released_and_in_prod(base, "uncut")
    world.fix("release/v0.2", "unshipped")
    closer = brancher(world, fake)
    text = closer.preview(closer.plan("close")).text()
    check("a fix never cut: the dry run lists what main doesn't have",
          "Why: nothing was cut on it" in text and "Not on main:\n  " in text and " unshipped" in text)
    head = world.branches()["release/v0.2"]
    summary = close(world, fake)
    check("  ...and the close prints the head", (world.branches(), f"at {head}" in summary.text()), ({}, True))

    world, fake, tag = hotfixed(base, "withdrawn")
    refusal("v0.2.2 isn't in prod", closing(world, fake))
    del fake.states[tag]
    summary = close(world, fake)
    check("everything cut on it withdrawn: it closes without a merge",
          (world.branches(), "Why: everything cut on it was withdrawn" in summary.text()), ({}, True))

    world, fake = released_and_in_prod(base, "candidate")
    world.fix("release/v0.2", "hotfix")
    candidate = shipped(world, fake, "rc", at="release/v0.2")
    raised = refusal(f"{candidate} was cut and never released", closing(world, fake))
    check("  ...says how to finish or withdraw it", "--type release" in raised.prompt and "withdraws" in raised.prompt)
    del fake.states[candidate]
    close(world, fake)
    check("  ...and once it is withdrawn, closes", world.branches(), {})

    world, fake = released_and_in_prod(base, "open-pr")
    world.fix("release/v0.2", "wanted")
    fakes.open_pull(fake, world, "release/v0.2")
    refusal("pull request #1 is still open", closing(world, fake))
    fake.prs[1]["state"] = "closed"
    close(world, fake)
    check("  ...closed unmerged, the branch goes", world.branches(), {})


def closing_released(base):
    print("\nbranch.py --action close: after a release")
    world, fake, tag = hotfixed(base, "released")
    more(world, "on-main")
    raised = refusal("v0.2.2 isn't in prod", closing(world, fake))
    check("  ...with a prompt that waits for the Owner's word",
          "Owner's word" in raised.prompt and "--tag v0.2.2 --stage prod" in raised.prompt)
    move(world, fake, tag, "prod")
    raised = refusal("release/v0.2 isn't back in main", closing(world, fake))
    check("  ...with the merge-back prompt", all(words in raised.prompt for words in (
        "merge main into it", "no-changelog", "version.txt above the release")))

    head = world.branches()["release/v0.2"]
    number = fakes.open_pull(fake, world, "release/v0.2")
    raised = refusal(f"pull request #{number} isn't ready", closing(world, fake))
    check("  ...behind main", "it is behind main" in raised.why)
    world.merge_main("release/v0.2", "0.2.3")
    head = world.branches()["release/v0.2"]
    # a pull request merged earlier doesn't stop an open one from bringing the rest back
    earlier = fakes.open_pull(fake, world, "release/v0.2")
    fake.prs[earlier].update(state="closed", merged=True, head=world.git("rev-parse", f"{head}~1"))
    check("  ...with an earlier one merged, the open one is still used", closing(world, fake)().merge.number, number)
    del fake.prs[earlier]
    for state, words in (("failed", "ci.yml failed"), ("running", "still running"), ("missing", "hasn't run")):
        fake.checks[head] = state
        check(f"  ...{state}", words in refusal("isn't ready to merge", closing(world, fake)).why)
    del fake.checks[head]
    for field, value, words in (("draft", True, "a draft"), ("mergeable", False, "conflicts"),
                                ("merge_state", "blocked", "required check"), ("mergeable", None, "working out")):
        kept = fake.prs[number][field]
        fake.prs[number][field] = value
        check(f"  ...{words}", words in refusal("isn't ready to merge", closing(world, fake)).why)
        fake.prs[number][field] = kept
    main = world.git("rev-parse", "origin/main")

    closer = brancher(world, fake)
    plan = closer.plan("close")
    text = closer.preview(plan).text()
    check("ready: the dry run would merge it and delete the branch",
          f"Would: squash-merge #{number} into main, delete release/v0.2 at {head[:7]}" in text)
    check("  ...changing nothing", (world.branches(), fake.prs[number]["merged"]), ({"release/v0.2": head}, False))
    asked = []
    merge = fake.merge_pull
    fake.merge_pull = lambda pr, sha: (asked.append((pr, sha)), merge(pr, sha))
    summary = closer.apply(closer.plan("close"))
    del fake.merge_pull
    check("close merges it with the head it checked", asked, [(number, head)])
    check("  ...then deletes the branch", (world.branches(), f"squash-merged #{number} into main, deleted release/v0.2"
                                           in summary.text()), ({}, True))
    world.git("fetch", "-q", "origin")
    check("  ...main has the merge", world.git("rev-parse", "origin/main~1"), main)
    world.git("merge", "-q", "--ff-only", "origin/main")

    # merged by hand first, and a squash leaves none of its commits on main
    world, fake, tag = hotfixed(base, "merged")
    move(world, fake, tag, "prod")
    more(world, "on-main")
    world.merge_main("release/v0.2", "0.2.3")
    world.merge_back(fake, "release/v0.2")
    head = world.branches()["release/v0.2"]
    closer = brancher(world, fake)
    plan = closer.plan("close")
    check("a squash-merged branch is known to be back by its pull request",
          (plan.merge, plan.why), (None, "v0.2.2 is in prod, and the branch is back in main"))
    world.fix("release/v0.2", "late")
    late = world.branches()["release/v0.2"]
    raised = refusal("release/v0.2 has commits past what #1 merged", closing(world, fake))
    check("a commit pushed after the merge isn't deleted: 1 named, with both ways out",
          "1 of them would be deleted" in raised.why and "Open another pull request" in raised.prompt
          and f"--force-with-lease=refs/heads/release/v0.2:{late}" in raised.prompt)
    raised = refusal("release/v0.2 moved while closing", lambda: closer.apply(plan))
    check("  ...nor one pushed between the check and the delete", world.branches(), {"release/v0.2": late})
    world.git_in(world.origin, "update-ref", "refs/heads/release/v0.2", head)
    plan = closer.plan("close")
    world.git_in(world.origin, "update-ref", "-d", "refs/heads/release/v0.2")
    check("a branch already gone is said to be",
          "found release/v0.2 already deleted" in closer.apply(plan).text())

    # a push lands after the checks and before the merge: GitHub refuses the moved head
    world, fake, tag = hotfixed(base, "raced-merge")
    move(world, fake, tag, "prod")
    world.merge_main("release/v0.2", "0.2.3")
    number = fakes.open_pull(fake, world, "release/v0.2")
    closer = brancher(world, fake)
    plan = closer.plan("close")
    world.fix("release/v0.2", "raced")
    there = world.branches()
    refusal("couldn't be merged", lambda: closer.apply(plan))
    check("  ...nothing merged, nothing deleted", (world.branches(), fake.prs[number]["merged"]), (there, False))

    # the repo deletes a merged PR's branch itself
    world, fake, tag = hotfixed(base, "auto-delete")
    move(world, fake, tag, "prod")
    world.merge_main("release/v0.2", "0.2.3")
    number = fakes.open_pull(fake, world, "release/v0.2")
    merge = fake.merge_pull
    fake.merge_pull = lambda pr, sha: (merge(pr, sha),
                                       world.git_in(world.origin, "update-ref", "-d", "refs/heads/release/v0.2"))
    check("GitHub deleting it on the merge is fine",
          "found release/v0.2 already deleted" in close(world, fake).text())


def closing_again(base):
    print("\nbranch.py --action close: a second branch at an earlier branch's tag")
    world, fake = pipeline_world(base, "again")
    tag = shipped(world, fake)
    hooks = FakeHooks(fake)
    hooks.answers["prod"] = "submitted"
    move(world, fake, tag, "prod", hooks)
    more(world, "on-main")
    open_at(world, fake, tag)
    world.fix("release/v0.2", "rejected")
    again = shipped(world, fake, level="build", at="release/v0.2")
    check("the rejected release is cut again", again, "v0.2.1+2")
    check("  ...a freshly cut +2, the branch's head, isn't closed away", world.branches()["release/v0.2"],
          world.git("rev-parse", "v0.2.1+2^{commit}"))
    refusal("v0.2.1+2 isn't in prod", closing(world, fake))
    move(world, fake, again, "prod", hooks)
    refusal("release/v0.2 isn't back in main", closing(world, fake))
    world.merge_main("release/v0.2", "0.2.2")
    world.merge_back(fake, "release/v0.2")
    summary = close(world, fake)
    check("a submitted release, merged back, closes", "open a branch at it" in summary.text())

    open_at(world, fake, again)
    closer = brancher(world, fake)
    plan = closer.plan("close")
    check("opened at +2 with nothing new done, it closes",
          (plan.why, plan.merge),
          ("nothing was cut on it since the tag it was opened at, which is already back in main", None))
    close(world, fake)
    check("  ...gone", world.branches(), {})

    open_at(world, fake, again)
    world.fix("release/v0.2", "second")
    third = shipped(world, fake, level="build", at="release/v0.2")
    check("a second rejection cuts +3", third, "v0.2.1+3")
    move(world, fake, third, "prod", hooks)
    refusal("release/v0.2 isn't back in main", closing(world, fake))
    world.merge_main("release/v0.2", "0.2.2")
    world.merge_back(fake, "release/v0.2")
    close(world, fake)
    check("  ...and closes once it is back", world.branches(), {})


def branch_command_line(base):
    print("\nbranch.py, from the command line")
    world, fake = pipeline_world(base, "branch-cli")
    real, here = branch.connect, Path.cwd()
    branch.connect = lambda repo: fake
    try:
        os.chdir(world.root)
        for args, code, wanted in (
                (["--action", "open", "--dry-run"], 0, "Would open release/v0.2 at v0.2.0"),
                (["--action", "close"], 1, "Refused to close the release branch: no release branch is open"),
                (["--action", "open", "--tag", "nope"], 1, "Refused to open a release branch: there is no"),
                (["--action", "open"], 0, "Opened release/v0.2 at v0.2.0"),
                (["--action", "close", "--dry-run"], 0, "Would close release/v0.2")):
            out = io.TextIOWrapper(io.BytesIO(), encoding="utf-8", write_through=True)
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
                got = branch.main(args)
            check(f"{' '.join(args)}", (got, wanted in out.buffer.getvalue().decode()), (code, True))
        with contextlib.redirect_stderr(io.StringIO()):
            try:
                branch.main(["--action", "close", "--tag", "v0.2.0"])
                got = None
            except SystemExit as stop:
                got = stop.code
        check("--tag with close is a bad command line", got, 2)
    finally:
        branch.connect = real
        os.chdir(here)


def locked_promotion(base):
    print("\npromote.py while a release branch is open")
    world, fake = pipeline_world(base, "lock")
    old = shipped(world, fake)
    move(world, fake, old, "prod")
    more(world, "next")
    tag = shipped(world, fake)
    move(world, fake, tag, "prod")
    more(world, "later")
    first = shipped(world, fake, "rc")
    move(world, fake, first, "test")
    more(world, "latest-work")
    second = shipped(world, fake, "rc")
    move(world, fake, second, "test")
    open_at(world, fake, tag)
    before = list(fake.recorded)

    mover = promoter(world, fake)
    raised = refusal(f"release/v0.2 is open, and {second} wasn't cut on it", lambda: mover.plan(second, "beta"))
    check("  ...says why, with a prompt naming the branch and the commands", all(
        words in raised.prompt for words in (
            "release/v0.2 is open", "branch.py --action close", f"promote.py --tag {second} --stage beta")))
    check("  ...latest, a candidate from main, too", "wasn't cut on it" in refusal(
        "release/v0.2 is open", lambda: mover.plan("latest", "beta")).what)
    refusal("wasn't cut on it", lambda: mover.plan(first, "test"))  # a candidate doesn't go back
    check("a tag holding its stage is run again", [s.action for s in mover.plan(second, "test").steps], ["done"])
    move(world, fake, old, "prod")
    check("a release goes back to a stage it has been in", fake.recorded[len(before):][-1], ("prod", old))
    move(world, fake, tag, "prod")
    before = list(fake.recorded)

    world.fix("release/v0.2", "hotfix")
    candidate = shipped(world, fake, "rc", at="release/v0.2")
    # what release.yml starts for a branch's tag
    _, _, inputs = fake.dispatched[-1]
    auto = promoter(world, fake)
    auto.apply(auto.plan(inputs["tag"], inputs["stage"], forward_only=inputs["forward_only"] == "true"))
    check("release.yml's own promotion of a branch's tag goes through",
          fake.recorded[len(before):], [("test", candidate)])
    move(world, fake, candidate, "beta")
    check("  ...and on to beta", fake.recorded[-1], ("beta", candidate))
    refusal(f"{second} wasn't cut on it", lambda: mover.plan(second, "beta"))
    text = refusal("wasn't cut on it", lambda: mover.plan(second, "beta")).prompt
    check("  ...offering the tag that can go", f"One cut on it can go now: {candidate}" in " ".join(text.split()))
    fix = shipped(world, fake, at="release/v0.2")
    move(world, fake, fix, "prod")
    check("the branch's release goes to prod", fake.states[fix], "published")

    # where a promote.yml job starts from: main checked out, the branch only on origin
    world.git("branch", "-q", "-D", "release/v0.2")
    world.git("update-ref", "-d", "refs/remotes/origin/release/v0.2")
    check("the lock reads the branch from origin", [s.action for s in mover.plan(fix, "prod").steps],
          ["done", "done", "done"])
    refusal("wasn't cut on it", lambda: mover.plan(second, "beta"))
    world.git_in(world.origin, "update-ref", "-d", "refs/heads/release/v0.2")
    check("with the branch gone, main's tags move again",
          [s.action for s in mover.plan(second, "beta").steps][-1], "deploy")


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


# Several components (m5): each one's tags, stages, environments, locks and branch.

def component_world(base, name):
    """api and web/app, each with a release built and waiting."""
    world, fake = World(base, name), FakeGitHub()
    world.start_empty()
    world.several(fake, {"api": "0.2.0", "web/app": "1.4.0"})
    tags = []
    for component in ("api", "web/app"):
        plan, _ = world.cut(fake, "release", component=component)
        built(world, plan.tag)
        attach(world, fake, plan.tag)
        world.git("switch", "-q", "main")
        shutil.rmtree(world.root / "dist")
        tags.append(plan.tag)
    return world, fake, tags


def component_pipeline(base):
    print("\nrelease.py and promote.py, with several components")
    world, fake, (api, web) = component_world(base, "components-pipeline")
    check("the manifest names its component",
          {key: manifest(fake, web)[key] for key in ("tag", "component", "version")},
          {"tag": "web/app/v1.4.1", "component": "web/app", "version": "1.4.1"})
    check("  ...and release.yml's promotion carries the tag", [d[2]["tag"] for d in fake.dispatched], [api, web])

    mover = promoter(world, fake)
    refusal("latest doesn't say which component", lambda: mover.plan("latest", "prod"))
    refusal("v0.2.1 names no component", lambda: mover.plan("v0.2.1", "prod"))
    refusal("no release or candidate tag nonsense", lambda: mover.plan("nonsense", "prod"))
    plan = mover.plan("api/latest", "prod")
    text = mover.preview(plan).text()
    check("<component>/latest is that component's newest", plan.tag.name, api)
    check("  ...named in the dry run", f"tag=api/latest ({api})" in text)
    check("  ...and one mover reads the next tag's component", mover.plan("web/app/latest", "beta").tag.name, web)
    move(world, fake, "api/latest", "prod")
    check("each component has its own GitHub environments", fake.recorded,
          [("api-test", api), ("api-beta", api), ("api-prod", api)])
    move(world, fake, web, "test")
    check("  ...a slash a dash", fake.recorded[-1], ("web-app-test", web))
    check("api in prod frees only api",
          ([t.name for t in github.in_flight(world.repo.pick("api"), fake, fake.releases())],
           [t.name for t in github.in_flight(world.repo.pick("web/app"), fake, fake.releases())]), ([], [web]))

    branch_of = lambda name: branch.Branch(world.repo.pick(name), fake)
    plan = branch.Branch(world.repo, fake).plan("open", "api/latest")
    check("open takes the component from the tag", (plan.branch, plan.tag.name), ("release/api/v0.2", api))
    refusal("latest doesn't say which component", lambda: branch.Branch(world.repo, fake).plan("open"))
    refusal("the component isn't named", lambda: branch.Branch(world.repo, fake).plan("close"))
    refusal("is web/app's, not api's", lambda: branch_of("api").plan("open", web))
    opener = branch_of("api")
    plan = opener.plan("open")
    summary = opener.apply(plan)
    check("its branch carries the component's path", list(world.branches("api")), ["release/api/v0.2"])
    check("  ...with the cut's component in what is next", "--component api --at release/api/v0.2" in summary.text())

    # a branch open in api holds nothing back in web/app, and the other way round
    move(world, fake, web, "prod")
    check("web/app is promoted while api's branch is open", fake.recorded[-1], ("web-app-prod", web))
    plan, _ = world.cut(fake, "rc", component="web/app")
    built(world, plan.tag)
    attach(world, fake, plan.tag)
    world.git("switch", "-q", "main")
    move(world, fake, plan.tag, "beta")
    check("  ...and a new candidate of it too", fake.recorded[-1], ("web-app-beta", plan.tag))

    refusal("no release branch is open", lambda: branch_of("web/app").plan("close"))

    # a token that can't see drafts would read api's hotfix as withdrawn, and delete the branch
    world.on_branch("release/api/v0.2")
    world.fragment("hotfix", "fixed", "api")
    world.commit("hotfix", push=False)
    world.push_branch("release/api/v0.2")
    plan, _ = world.cut(fake, "release", at="release/api/v0.2", component="api")
    head = world.branches("api")["release/api/v0.2"]
    fake.reads_only = True
    refusal("this token may not see draft Releases", lambda: branch_of("api").plan("close"))
    check("  ...the branch stays", world.branches("api"), {"release/api/v0.2": head})
    fake.reads_only = False
    refusal(f"{plan.tag} isn't in prod", lambda: branch_of("api").plan("close"))
    built(world, plan.tag)
    attach(world, fake, plan.tag)
    world.git("switch", "-q", "main")
    # a store still holds it: prod is recorded, in api's own environment, and nothing is published
    fake.record_deployment(plan.tag, "api-prod", "submitted")
    number = fakes.open_pull(fake, world, "release/api/v0.2")
    refusal(f"pull request #{number} isn't ready", lambda: branch_of("api").plan("close"))
    world.on_branch("release/api/v0.2")
    world.tick()
    world.git("merge", "-q", "--no-ff", "--no-commit", "-X", "ours", "origin/main")
    world.write("api/version.txt", "0.2.3\n")
    world.git("add", "-A")
    world.git("commit", "-q", "-m", "merge main")
    world.push_branch("release/api/v0.2")
    closer = branch_of("api")
    closer.apply(closer.plan("close"))
    check("close merges api's pull request and deletes only its branch", (world.branches("api"),
          fake.prs[number]["merged"]), ({}, True))

    # a release.yml run, and one promotion each, for tags cut together
    world, fake = World(base, "components-plan"), FakeGitHub()
    world.start_empty()
    world.several(fake, {"api": "0.2.0", "web/app": "1.4.0"})
    cutter = cut.Cut(world.repo, fake, "2026-02-01")
    cutter.apply(*cutter.plan_together("rc", [("api", "minor"), ("web/app", "patch")]))
    for tag in ("api/v0.3.0-rc.1", "web/app/v1.4.1-rc.1"):
        built(world, tag)
        attach(world, fake, tag)
        world.git("switch", "-q", "main")
    real, here = promote.connect, Path.cwd()
    promote.connect = lambda repo: fake
    try:
        os.chdir(world.root)
        out = io.TextIOWrapper(io.BytesIO(), encoding="utf-8", write_through=True)
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = promote.main(["--tag", "web/app/latest", "--stage", "beta", "--plan"])
        check("--plan says what goes before a stage in the GitHub environment",
              (code, out.buffer.getvalue().decode()),
              (0, 'tag=web/app/v1.4.1-rc.1\nstages=["test", "beta"]\nprefix=web-app-\n'))
    finally:
        promote.connect = real
        os.chdir(here)


def dev_world(base, name):
    """api and web/app, linking shared/, with a component that has no dev stage beside them."""
    world, fake = World(base, name), FakeGitHub()
    entries = {part: {"stages": ["dev", "prod"], "auto": None} for part in ("api", "web/app")}
    entries["site"] = {"stages": ["prod"], "auto": None}
    world.write(".github/release.json", json.dumps(
        {"components": entries, "shared": {"shared": ["api", "web/app"]}}))
    for part in entries:
        world.write(f"{part}/version.txt", "0.1.0\n")
    world.write("README.md", "scratch\n")
    world.commit("start")
    return world, fake


def merge(world, *paths):
    """A merge to main that changes each path. Returns its commit."""
    for path in paths:
        target = world.root / path
        world.write(path, (target.read_text() if target.is_file() else "") + "more\n")
    world.commit(f"change {' '.join(paths)}")
    return world.git("rev-parse", "HEAD")


def outputs(call):
    """(exit code, {name: value} of what a dev.py command wrote for $GITHUB_OUTPUT, its stderr)."""
    out, err = io.StringIO(), io.TextIOWrapper(io.BytesIO(), encoding="utf-8", write_through=True)
    real = io.TextIOWrapper(io.BytesIO(), encoding="utf-8", write_through=True)
    with contextlib.redirect_stdout(real), contextlib.redirect_stderr(err):
        code = call()
    out = real.buffer.getvalue().decode()
    return code, dict(line.split("=", 1) for line in out.splitlines() if "=" in line), err.buffer.getvalue().decode()


def dev_deploys(base):
    print("\ndev.py, which components a merge builds, with several")
    world, fake = dev_world(base, "dev-several")
    part = dev.Dev(world.repo, fake)
    names = lambda: part.plan()[0]

    def deployed(*which):
        for each in which:
            part.record(each)

    check("nothing deployed yet: every component with a dev stage", names(), ["api", "web/app"])
    check("  ...one with none is built by no merge", part.plan()[1]["site"], "no dev stage: no merge builds it")
    deployed("api", "web/app")
    first = world.git("rev-parse", "HEAD")
    check("a record is the commit, in the component's dev environment, marked as dev.py's",
          (fake.recorded, sorted(fake.tasks.values())),
          ([("api-dev", first), ("web-app-dev", first)], ["dev", "dev"]))
    check("nothing since: nothing to build", names(), [])

    merge(world, "api/code.txt")
    check("a change in api/ names api alone", names(), ["api"])
    deployed("api")
    merge(world, "shared/lib.txt")
    check("one in the shared folder names both", names(), ["api", "web/app"])
    check("  ...saying which folder", part.plan()[1]["web/app"], f"changed since {first[:7]}: shared/")
    deployed("api", "web/app")
    merge(world, "README.md", "docs/notes.md", "site/page.txt", "apiary/x.txt")
    check("one in a root doc, or a folder that only starts like a component's, names none", names(), [])

    # a deploy that failed records nothing: the next merge, whatever it changes, names it again
    good = fake.recorded[-2:]
    merge(world, "api/code.txt")
    check("api's deploy fails", names(), ["api"])
    merge(world, "README.md")
    check("  ...and the next merge names it again", (names(), fake.recorded[-2:]), (["api"], good))
    # so does a change that a later merge took back: dev may hold half of the one that failed
    world.git("revert", "--no-edit", "HEAD~1")
    world.git("push", "-q", "origin", "main")
    check("  ...and one a later merge reverted", names(), ["api"])

    # only dev.py's record counts: not what GitHub writes for a job that names the environment
    fake.record_deployment(world.git("rev-parse", "HEAD"), "api-dev", "live", task="deploy")
    check("GitHub's own deployment of the job doesn't read as deployed", names(), ["api"])
    fake.record_deployment(world.git("rev-parse", "HEAD"), "api-dev", None, task="dev")
    check("  ...nor a record with no success", names(), ["api"])

    # a recorded commit that is gone, or isn't behind this one, counts as never deployed
    deployed("api")
    fake.record_deployment("f" * 40, "api-dev", "live", task="dev")
    check("a recorded commit that isn't here", (names(), "isn't here" in part.plan()[1]["api"]), (["api"], True))
    world.git("switch", "-q", "-c", "side")
    world.commit("side", push=False)
    side = world.git("rev-parse", "HEAD")
    world.git("switch", "-q", "main")
    fake.record_deployment(side, "api-dev", "live", task="dev")
    check("  ...or isn't an ancestor", (names(), "isn't behind this commit" in part.plan()[1]["api"]),
          (["api"], True))
    fake.record_deployment("main", "api-dev", "live", task="dev")
    check("  ...and a record that isn't a commit is passed over",
          part.held("api-dev"), side)

    check("the matrix a workflow runs", part.matrix(["api", "web/app"]),
          [{"component": "api", "environment": "api-dev", "suffix": "@api"},
           {"component": "web/app", "environment": "web-app-dev", "suffix": "@web-app"}])

    print("\ndev.py check, before a component's deploy")
    world, fake = dev_world(base, "dev-check")
    part = dev.Dev(world.repo, fake, run_id="7")
    older = merge(world, "api/code.txt")
    ok = [("build api / build", "success", 1), ("build web/app / build", "failure", 1), ("ci / test", "success", 1)]
    fake.run_jobs["7"] = ok
    check("api's build passed: deploy it, whatever web/app's did", part.check("api")[1], None)
    refusal("web/app's build didn't pass", lambda: part.check("web/app"))
    fake.run_jobs["7"] = ok + [("build web/app / build", "success", 2)]
    check("  ...and once it is re-run and passes", part.check("web/app")[1], None)
    fake.run_jobs["7"] = ok + [("build api / sign", "skipped", 1), ("build api / extra", "failure", 1)]
    refusal("api's build didn't pass", lambda: part.check("api"))
    fake.run_jobs["7"] = [("build api-two / build", "success", 1)]
    refusal("api's build didn't pass", lambda: part.check("api"))
    fake.run_jobs["7"] = ok
    newer = merge(world, "api/code.txt")
    part.record("api")
    world.git("switch", "-q", "--detach", older)
    check("an older run that gets there late leaves the newer merge", part.check("api")[1], newer)
    world.git("switch", "-q", "main")
    check("  ...the same commit is deployed again", part.check("api")[1], None)
    refusal("there is no component ../api", lambda: part.check("../api"))
    refusal("there is no component api; rm -rf x", lambda: part.record("api; rm -rf x"))
    refusal("site has no dev stage", lambda: part.check("site"))

    # a newer deploy than this job's checkout is fetched before it is judged
    clone = base / "dev-late"
    World.git_in(base, "clone", "-q", str(world.origin), str(clone))
    World.git_in(clone, "reset", "-q", "--hard", older)
    latest = merge(world, "api/code.txt")
    part.record("api")
    late = dev.Dev(build_info.Repo(clone), fake, run_id="7")
    check("a newer merge this job never checked out is still seen", late.check("api")[1], latest)
    unfetched = base / "dev-unfetched"
    World.git_in(base, "clone", "-q", str(world.origin), str(unfetched))
    World.git_in(unfetched, "reset", "-q", "--hard", older)
    newest = merge(world, "api/code.txt")
    part.record("api")
    World.git_in(unfetched, "remote", "set-url", "origin", str(base / "gone"))
    stuck = dev.Dev(build_info.Repo(unfetched), fake, run_id="7")
    refusal("origin's main couldn't be fetched", lambda: stuck.check("api"))

    print("\ndev.py, as dev.yml and ci.yml run it")
    real, here, real_env = dev.connect, Path.cwd(), os.environ.get("GITHUB_RUN_ID")
    dev.connect = lambda repo: fake
    try:
        os.chdir(world.root)
        os.environ["GITHUB_RUN_ID"] = "7"
        base_sha = world.git("rev-parse", "HEAD")
        code, got, said = outputs(lambda: dev.main(["plan"]))
        check("plan: the matrix for $GITHUB_OUTPUT, and that there are several",
              (code, [p["component"] for p in json.loads(got["matrix"])], got["several"]),
              (0, ["web/app"], "true"))
        check("  ...and what it decided, for a person", "Building web/app for dev" in said)
        merge(world, "web/app/page.txt")
        code, got, said = outputs(lambda: dev.main(["plan", "--base", base_sha]))
        check("plan --base: what the pull request touches, deployed or not",
              (code, [p["component"] for p in json.loads(got["matrix"])]), (0, ["web/app"]))
        merge(world, "site/page.txt")
        code, got, _ = outputs(lambda: dev.main(["plan", "--base", base_sha]))
        check("  ...a component with no dev stage is still built there",
              [p["component"] for p in json.loads(got["matrix"])], ["web/app", "site"])
        code, got, said = outputs(lambda: dev.main(["plan", "--base", "nothing-such"]))
        check("  ...and refuses a base it can't find", (code, got, "there is no commit nothing-such" in said),
              (1, {}, True))
        code, got, _ = outputs(lambda: dev.main(["check", "--component", "api"]))
        check("check: deploy=true", (code, got), (0, {"deploy": "true"}))
        world.git("switch", "-q", "--detach", older)
        code, got, said = outputs(lambda: dev.main(["check", "--component", "api"]))
        check("  ...deploy=false where dev holds a newer merge",
              (code, got, "api-dev holds a newer merge" in said), (0, {"deploy": "false"}, True))
        world.git("switch", "-q", "main")
        code, _, said = outputs(lambda: dev.main(["record", "--component", "web/app"]))
        check("record: marks dev as holding HEAD",
              (code, fake.recorded[-1], "Recorded web/app in web-app-dev" in said),
              (0, ("web-app-dev", world.git("rev-parse", "HEAD")), True))
        code, _, said = outputs(lambda: dev.main(["record", "--component", "$(id)"]))
        check("  ...refusing a name release.json doesn't list", (code, "there is no component $(id)" in said),
              (1, True))

        # nothing is read or written for a repo with one component at its root
        single, _ = pipeline_world(base, "dev-single")
        os.chdir(single.root)
        dev.connect = lambda repo: None  # a read of GitHub would fail
        code, got, _ = outputs(lambda: dev.main(["plan"]))
        check("one component at its root: every merge builds it, unasked",
              (code, json.loads(got["matrix"]), got["several"]),
              (0, [{"component": ".", "environment": "dev", "suffix": ""}], "false"))
    finally:
        dev.connect = real
        os.chdir(here)
        os.environ.pop("GITHUB_RUN_ID", None)
        if real_env:
            os.environ["GITHUB_RUN_ID"] = real_env

    print("\ndeploy.py dev, with several components")
    world, fake = dev_world(base, "dev-deploy")
    world.write("web/app/version.txt", "0.4.0\n")
    world.commit("bump web/app")
    seen = []

    class Recording(deploy.Hooks):
        def dev(self, dist):
            seen.append((self.repo.name, self.repo.version()))
            return ["deployed"]

    real_hooks, here = deploy.Hooks, Path.cwd()
    deploy.Hooks = Recording
    try:
        os.chdir(world.root)
        os.environ["BUILD_COMPONENT"] = "web/app"
        code, _, _ = outputs(lambda: deploy.main(["dev"]))
        check("dev() gets the repo as the component BUILD_COMPONENT names", (code, seen),
              (0, [("web/app", (0, 4, 0))]))
        del os.environ["BUILD_COMPONENT"]
        code, _, said = outputs(lambda: deploy.main(["dev"]))
        check("  ...and refuses with none named", (code, "the component isn't named" in said), (1, True))
        os.environ["BUILD_COMPONENT"] = "../api"
        code, _, said = outputs(lambda: deploy.main(["dev"]))
        check("  ...or one release.json doesn't list", (code, "there is no component ../api" in said), (1, True))
    finally:
        deploy.Hooks = real_hooks
        os.environ.pop("BUILD_COMPONENT", None)
        os.chdir(here)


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
    github.GitHub("o/r", run('{"name": "v0.0.0", "body": "notes"}')).require_drafts("api/v0.0.0")
    check("require_drafts() asks for release notes, which takes Contents write and saves nothing",
          (calls[0][0][4:7], json.loads(calls[0][1])),
          (["--method", "POST", "repos/o/r/releases/generate-notes"],
           {"tag_name": "api/v0.0.0", "target_commitish": "main"}))

    def failing(*args, **kwargs):
        return subprocess.CompletedProcess(args, 1, "", "HTTP 403: Resource not accessible by integration\n")

    def missing(*args, **kwargs):
        raise FileNotFoundError("gh")

    for what, stand_in, said in (("a 403", failing, "HTTP 403"), ("no gh", missing, "gh isn't installed"),
                                 ("an answer that isn't notes", run("{}"), "wasn't release notes"),
                                 ("no answer", run(""), "wasn't release notes"),
                                 ("not JSON", run("oops"), "isn't JSON")):
        raised = refusal("this token may not see draft Releases",
                         lambda: github.GitHub("o/r", stand_in).require_drafts("v0.0.0"))
        check(f"  ...{what} refuses", said in raised.why)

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
    del calls[:]
    github.GitHub("o/r", run("[]")).deployments("api-dev", github.DEV_TASK)
    check("  ...or dev.py's records", calls[0][0][-1],
          "repos/o/r/deployments?environment=api-dev&task=dev&per_page=100")
    del calls[:]
    github.GitHub("o/r", run('{"id": 8}')).record_deployment("a" * 40, "api-dev", "live", task=github.DEV_TASK)
    check("  ...which record_deployment writes under their own task",
          [json.loads(calls[0][1])[key] for key in ("task", "environment", "production_environment")],
          ["dev", "api-dev", False])
    del calls[:]
    listed = '{"jobs": [{"name": "build api / build", "conclusion": "success", "run_attempt": 2}]}'
    check("jobs() reads every attempt's",
          (github.GitHub("o/r", run(listed)).jobs("7"), calls[0][0][-1]),
          ([("build api / build", "success", 2)], "repos/o/r/actions/runs/7/jobs?per_page=100&filter=all"))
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
        opening(base)
        closing_unused(base)
        closing_released(base)
        closing_again(base)
        branch_command_line(base)
        locked_promotion(base)
        component_pipeline(base)
        dev_deploys(base)
        deploying(base)
        github_py()
    if fakes.failures:
        print(f"test_pipeline: {fakes.failures} failure(s)", file=sys.stderr)
        return 1
    print("test_pipeline: all passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
