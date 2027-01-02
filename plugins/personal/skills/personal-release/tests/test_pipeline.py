#!/usr/bin/env python3
"""What happens to a tag after its cut: release.py, against a fake GitHub.

Each case is a scratch repo whose origin is a local bare repo, cut by cut.py.
test-release.sh runs this; needs only git and python3.
"""

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import fakes  # noqa: E402  (puts templates/ on the path)
from fakes import FakeGitHub, World, check, refusal  # noqa: E402

import build_info  # noqa: E402
import github  # noqa: E402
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
          [("promote.yml", "main", {"tag": "v0.2.1-rc.1", "stage": "test", "dry_run": "false"})])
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


def main():
    fakes.isolate()
    with tempfile.TemporaryDirectory() as scratch:
        base = Path(scratch).resolve()  # macOS: /var is a link to /private/var
        print("test_pipeline.py")
        attaching(base)
        github_py()
    if fakes.failures:
        print(f"test_pipeline: {fakes.failures} failure(s)", file=sys.stderr)
        return 1
    print("test_pipeline: all passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
