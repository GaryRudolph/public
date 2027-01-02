#!/usr/bin/env python3
"""The repo's own deploys. Copy to scripts/deploy.py, with build_info.py and
github.py, and fill it in: promote.py imports Hooks and dev.yml runs it.

    deploy.py dev [--component NAME] [--dist DIR]

In a repo with several components dev.yml runs it once for each component a
merge touched, with BUILD_COMPONENT set: dev() reads which from self.repo.name.

Hooks has one method for each thing a pipeline asks of the repo. Each skips
what is already done, since a run that stopped is run again.

    deploy(stage, built)  everything that can refuse a promotion: deploy and
                          verify, submit to a store, publish to a registry.
                          Returns "live", or "submitted" when a store has it
                          and hasn't released it yet
    point(stage, built)   move what follows the newest version (a formula, a
                          manifest, vX, an image's 2.5), and say what moved.
                          promote.py calls it only for the newest
    dev(dist)             deploy a merge to main's build to dev

`built` is promote.py's Built: tag, component ("." or its folder), version,
candidate, revision, commit, build_code, artifacts, files() and bytes(name).
A repo with several components tells them apart by `built.component`, and in
dev() by `self.repo.name`.

What is written here is the CLI case. Set CLI: its formulae and manifests are
then pushed to the tap and bucket (foo-dev, foo-test and foo-staging in the
non-prod tap, foo-beta and foo in the main one). For anything else, replace
the methods' bodies: a service shifts traffic and polls /health until it names
built.commit; a static site writes the stage's build.environment into
health.json and renders health.html from it again, the only two files a
promotion may rewrite; an app submits the upload.

On npm, PyPI and VS Code only prod publishes X.Y.Z, since a registry takes no
version twice: at beta, deploy() publishes a candidate there (npm's beta
dist-tag) and does nothing for a release. At prod, npm's point() also moves the
beta dist-tag up to the release, never down, so the beta is never behind it.

TAP_TOKEN is a GitHub App's token with Contents write on the tap and bucket.
Python 3.9's standard library and git.
"""

import argparse
import base64
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from collections import namedtuple
from pathlib import Path
from urllib.parse import quote, urlsplit

sys.dont_write_bytecode = True  # a scripts/__pycache__/ would make the tree dirty

from build_info import Refusal, Repo, clean, flat_files  # noqa: E402
from github import Summary, refused  # noqa: E402

# tap, bucket and nonprod are "owner/repo"; nonprod is only for a CLI tied to a server environment.
Cli = namedtuple("Cli", "name description tap bucket nonprod", defaults=(None, None, None))

# Fill in for a CLI, such as:
#   CLI = Cli("foo", "What foo does", tap="OWNER/homebrew-tap", bucket="OWNER/scoop-bucket",
#             nonprod="OWNER/homebrew-tap-nonprod")
CLI = None

SUFFIX = {"dev": "-dev", "test": "-test", "staging": "-staging", "beta": "-beta", "prod": ""}
NONPROD = ("dev", "test", "staging")  # their files are copied: a draft's can't be downloaded
SYSTEMS = (("darwin", "on_macos"), ("linux", "on_linux"))
ARCHES = (("arm64", "on_arm", "arm64"), ("amd64", "on_intel", "64bit"))  # Homebrew's and Scoop's words
BOT = "github-actions[bot]"
BOT_EMAIL = "41898282+github-actions[bot]@users.noreply.github.com"


def github_remote(repository):
    return f"https://github.com/{repository}.git"


def ruby(text):
    """A Ruby string literal that says exactly `text`: #{, #@ and #$ interpolate."""
    return json.dumps(text).replace("#", "\\#")


def archives(name, version, names):
    """{(system, arch): file name} for the archives named <name>-<version>-<system>-<arch>."""
    pattern = re.compile(rf"{re.escape(name)}-{re.escape(version)}-(darwin|linux|windows)-(arm64|amd64)"
                         r"(?:\+[0-9A-Za-z.]+?)?\.(tar\.gz|zip)")
    found = {}
    for each in sorted(names):
        match = pattern.fullmatch(each)
        if match:
            found[match.group(1), match.group(2)] = each
    return found


def formula(cli, name, version, revision, downloads, homepage):
    """A Homebrew formula. `downloads` is {(system, arch): (url, sha256)}."""
    lines = ["# Written by the release pipeline. Change scripts/deploy.py, not this file.",
             f"class {''.join(part.capitalize() for part in re.split('[-_]', name))} < Formula",
             f"  desc {ruby(cli.description)}", f"  homepage {ruby(homepage)}", f"  version {ruby(version)}"]
    if revision > 0:
        lines.append(f"  revision {revision}")
    for system, block in SYSTEMS:
        here = [(arm, downloads[system, arch]) for arch, arm, _ in ARCHES if (system, arch) in downloads]
        if here:
            lines += ["", f"  {block} do"]
            for arm, (url, sha) in here:
                lines += [f"    {arm} do", f"      url {ruby(url)}", f"      sha256 {ruby(sha)}", "    end"]
            lines.append("  end")
    installed = ruby(cli.name) if name == cli.name else f"{ruby(cli.name)} => {ruby(name)}"
    lines += ["", "  def install", f"    bin.install {installed}", "  end", "end"]
    return "\n".join(lines) + "\n"


def manifest(cli, name, version, downloads, homepage):
    """A Scoop manifest, or None when there is nothing for Windows."""
    architecture = {scoop: {"url": downloads["windows", arch][0], "hash": downloads["windows", arch][1]}
                    for arch, _, scoop in ARCHES if ("windows", arch) in downloads}
    if not architecture:
        return None
    program = f"{cli.name}.exe"
    return json.dumps({"version": version, "description": cli.description, "homepage": homepage,
                       "architecture": architecture,
                       "bin": program if name == cli.name else [[program, name]]}, indent=4) + "\n"


class Tap:
    """A tap or bucket repo, changed by one commit and a push."""

    def __init__(self, url, token=None, run=subprocess.run):
        self.url, self.run = url, run
        self.env = dict(os.environ, GIT_TERMINAL_PROMPT="0", GIT_AUTHOR_NAME=BOT, GIT_AUTHOR_EMAIL=BOT_EMAIL,
                        GIT_COMMITTER_NAME=BOT, GIT_COMMITTER_EMAIL=BOT_EMAIL)
        parts = urlsplit(url)
        if token and parts.scheme == "https":  # in the environment: never in a URL, an argument or a file
            basic = base64.b64encode(f"x-access-token:{token}".encode()).decode()
            self.env.update(GIT_CONFIG_COUNT="1", GIT_CONFIG_KEY_0=f"http.https://{parts.netloc}/.extraheader",
                            GIT_CONFIG_VALUE_0=f"AUTHORIZATION: basic {basic}")

    def git(self, where, *args, check=True):
        result = self.run(["git", *args], cwd=str(where), env=self.env, capture_output=True, encoding="utf-8",
                          errors="replace")
        if check and result.returncode != 0:
            error = (result.stderr or result.stdout).strip().splitlines()
            raise Refusal(f"{clean(self.url)} couldn't be written", clean(" / ".join(error[-3:])),
                          next="check that TAP_TOKEN can write to it, then run the same again")
        return result

    def reachable(self):
        with tempfile.TemporaryDirectory() as scratch:
            self.git(scratch, "ls-remote", "-q", self.url)

    def publish(self, files, message, replace=()):
        """Write {path: str or bytes}, after removing the folders in `replace`.
        Returns False when the repo already reads that way."""
        with tempfile.TemporaryDirectory() as scratch:
            work = Path(scratch) / "tap"
            self.git(scratch, "clone", "-q", "--depth", "1", self.url, str(work))
            for folder in replace:
                shutil.rmtree(work / folder, ignore_errors=True)
            for path, content in files.items():
                (work / path).parent.mkdir(parents=True, exist_ok=True)
                (work / path).write_bytes(content.encode("utf-8") if isinstance(content, str) else content)
            self.git(work, "add", "-A")
            if not self.git(work, "status", "--porcelain").stdout.strip():
                return False
            self.git(work, "commit", "-q", "-m", message)
            for _ in range(2):  # another repo's promotion may have pushed in between
                if self.git(work, "push", "-q", "origin", "HEAD", check=False).returncode == 0:
                    return True
                self.git(work, "pull", "-q", "--rebase")
            self.git(work, "push", "-q", "origin", "HEAD")
            return True


class Hooks:
    def __init__(self, repo, cli=CLI, remote=github_remote, env=None, run=subprocess.run):
        """`remote` turns "owner/repo" into the URL to clone, so tests push to a scratch repo."""
        self.repo, self.cli, self.remote, self.run = repo, cli, remote, run
        self.env = os.environ if env is None else env

    def require(self):
        if self.cli is None:
            raise Refusal("deploy.py isn't filled in",
                          "a promotion records that a stage has the tag, so something has to put it there",
                          prompt="Fill in scripts/deploy.py for this repo as its docstring says, open a PR and "
                                 "merge it once green.")

    def tap(self, repository):
        token = self.env.get("TAP_TOKEN")
        url = self.remote(repository)
        if url.startswith("https://") and not token:
            raise Refusal("TAP_TOKEN isn't set", f"{repository} is written with a GitHub App's token",
                          next="give the stage's GitHub environment TAP_APP_CLIENT_ID, TAP_APP_PRIVATE_KEY "
                               "and TAP_REPOSITORIES")
        return Tap(url, token, self.run)

    def targets(self, stage):
        """(the tap, the bucket) a stage's formula and manifest go to; either may be None."""
        if stage in NONPROD:
            return self.cli.nonprod, None
        return self.cli.tap, self.cli.bucket

    def found(self, built_as, names):
        found = archives(self.cli.name, built_as, names)
        if not found:
            raise Refusal("there is no archive to point at",
                          f"none is named {self.cli.name}-{built_as}-<system>-<arch>.tar.gz or .zip",
                          next="fix the names build.yml gives its files, and cut again")
        return found

    def move(self, stage, version, revision, built_as, names, read, homepage, url_for):
        """Write the stage's formula and manifest, at `version`, for the archives in
        `names`, which carry `built_as`. `read(name)` gives a file's bytes and
        digest; `url_for(name)` is where a beta or prod download is."""
        cli, name = self.cli, self.cli.name + SUFFIX[stage]
        nonprod = stage in NONPROD
        repository, bucket = self.targets(stage)
        if not repository and not bucket:
            return []
        downloads, copies = {}, {}
        for key, file in self.found(built_as, names).items():
            data, sha = read(file)
            if nonprod:
                path = f"files/{name}/{version}/{file}"
                copies[path] = data
                url = f"https://raw.githubusercontent.com/{repository}/HEAD/{quote(path)}"
            else:
                url = url_for(file)
            downloads[key] = (url, sha)
        moved, writes = [], []
        if repository and any(system != "windows" for system, _ in downloads):
            writes.append((repository, f"Formula/{name}.rb",
                           formula(cli, name, version, revision, downloads, homepage), copies,
                           [f"files/{name}"] if nonprod else []))
        if bucket:
            text = manifest(cli, name, version, downloads, homepage)
            if text:
                writes.append((bucket, f"bucket/{name}.json", text, {}, []))
        for where, path, text, extra, replace in writes:
            changed = self.tap(where).publish({path: text, **extra}, f"{name} {version}", replace)
            moved.append(f"{name} {'→' if changed else 'already reads'} {version} in {where}")
        return moved

    # what the pipeline asks for

    def deploy(self, stage, built):
        """A CLI's files are on its Release already, so this moves nothing. It
        checks what point() needs, while a refusal still leaves the Release as it was."""
        self.require()
        targets = [repository for repository in self.targets(stage) if repository]
        if targets:
            self.found(built.version, [a["name"] for a in built.files()])
        for repository in targets:
            self.tap(repository).reachable()
        return "live"

    def point(self, stage, built):
        self.require()
        digests = {a["name"]: a["digest"].split(":", 1)[-1] for a in built.files()}

        def read(file):
            if stage not in NONPROD:
                return None, digests[file]
            data = built.bytes(file)
            if hashlib.sha256(data).hexdigest() != digests[file]:
                raise Refusal(f"{file} isn't what the manifest lists", "only what was built is copied",
                              next="cut the next version")
            return data, digests[file]

        base = f"https://github.com/{built.repository}"
        return self.move(stage, built.version, max((built.revision or 1) - 1, 0), built.version, digests, read,
                         base, lambda file: f"{base}/releases/download/{quote(built.tag, safe='')}/{quote(file)}")

    def dev(self, dist):
        self.require()
        if not self.cli.nonprod:
            return ["nothing to move: only a CLI with a non-prod tap has a dev formula"]
        stamp = self.repo.stamp(label="dev", rev="HEAD")
        files = flat_files(Path(self.repo.root, dist))

        def read(file):
            data = files[file].read_bytes()
            return data, hashlib.sha256(data).hexdigest()

        # a package manager takes no "+", and the build code rises on every merge
        version = f"{stamp['RELEASE']}-dev.{stamp['BUILD_CODE']}"
        origin = self.repo.try_git("remote", "get-url", "origin") or ""
        slug = re.search(r"[:/]([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+?)(?:\.git)?\s*$", origin)
        return self.move("dev", version, 0, stamp["VERSION"], files, read,
                         f"https://github.com/{slug.group(1) if slug else self.cli.nonprod}", None)


def main(argv):
    parser = argparse.ArgumentParser(prog="deploy.py", allow_abbrev=False,
                                     description="Deploy a merge to main's build to dev.")
    parser.add_argument("stage", choices=("dev",), help="promote.py deploys the other stages")
    parser.add_argument("--component", help="the component that was built, in a repo with several")
    parser.add_argument("--dist", default="dist", help="what build.yml made (dist)")
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(errors="replace")

    asked = "stage=dev"
    try:
        repo = Repo.here().pick(args.component or os.environ.get("BUILD_COMPONENT") or None)
        head = repo.rev("HEAD")
        which = "" if repo.name == "." else f" component={repo.name}"
        asked = f"stage=dev{which} at={repo.short(head)}"
        stamp = repo.stamp(label="dev", rev=head)
        did = Hooks(repo).dev(args.dist)
    except Refusal as refusal:
        refused("deploy to dev", refusal, asked).show(sys.stderr)
        return 1
    summary = Summary("Deployed to dev")
    summary.add("Asked", asked)
    summary.add("Did", lines=did)
    summary.add("Build", f"{stamp['BUILD_VERSION']} ({stamp['BUILD_CODE']})")
    which = "" if repo.name == "." else f" -f component={repo.name}"
    summary.add("Next", f"gh workflow run cut.yml -f type=rc -f level=patch{which} -f dry_run=false", code=True)
    summary.show()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
