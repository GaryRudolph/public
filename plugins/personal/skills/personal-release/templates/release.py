#!/usr/bin/env python3
"""Attaches a tag's build to its GitHub Release. Copy to scripts/release.py,
with build_info.py and github.py. release.yml runs it, on a checkout of the tag,
once the tag's ci and build jobs have passed.

    release.py --tag TAG [--dist DIR] [--records FILE]

The Release (a draft: the cut made it) gets every file in DIR, then
manifest.json, which lists them with their digests and whatever FILE lists that
isn't a file: an image's digest, a build number a store has taken. Then it
starts promote.yml for the stage the tag reaches by itself. Run again, it skips
what is done: once the manifest is there, nothing is attached again. In a repo
with several components the tag's prefix says whose release it is: api/v0.2.1.

Exits 0, 1 when it refuses, 2 on a bad command line.

Python 3.9's standard library, git, and gh.
"""

import argparse
import hashlib
import json
import os
import re
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True  # a scripts/__pycache__/ would make the tree dirty

from build_info import Refusal, Repo, Tag, clean, flat_files  # noqa: E402
from github import (MANIFEST, Summary, artifact_problem, connect, has_manifest, promote_command,  # noqa: E402
                    refused)

# GitHub renames an asset with anything else in its name, and the manifest has to name what is there
ASSET_NAME = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.+-]*(?<!\.)")


def digest(path):
    found = hashlib.sha256()
    with open(path, "rb") as source:
        for chunk in iter(lambda: source.read(1 << 20), b""):
            found.update(chunk)
    return f"sha256:{found.hexdigest()}"


class Attach:
    def __init__(self, repo, github, dist="dist", records=None, run_url=None):
        """`records` is a JSON list of the artifacts that aren't files; `run_url` goes in the manifest."""
        self.start = self.repo = repo  # apply() sees the repo as the tag's component
        self.github, self.run_url = github, run_url
        self.dist = repo.root / dist
        self.records = repo.root / records if records else None

    def files(self):
        """{asset name: path} for every file under dist/."""
        found = flat_files(self.dist)
        for name in found:
            if not ASSET_NAME.fullmatch(name) or name == MANIFEST:
                why = "the manifest's own name" if name == MANIFEST else "GitHub would rename it"
                raise Refusal(f"dist/ holds {clean(name)}", why,
                              next="name every file in dist/ with letters, digits, '.', '_', '+' and '-'")
        return found

    def recorded(self):
        if not self.records or not self.records.is_file():
            return []
        try:
            listed = json.loads(self.records.read_text(encoding="utf-8"))
        except (ValueError, UnicodeDecodeError):
            listed = None
        problems = (["it isn't a JSON list"] if not isinstance(listed, list) else
                    [p for p in map(artifact_problem, listed) if p] +
                    ["a file goes in dist/" for a in listed if isinstance(a, dict) and a.get("kind") == "file"])
        if problems:
            raise Refusal(f"{clean(self.records.name)} can't be used", "; ".join(problems),
                          next="fix the step in release.yml that writes it")
        return listed

    def find(self, tag):
        """The tag's Release, made here for a tag that was pushed by hand."""
        release = self.github.releases().get(tag.name)
        if release:
            return release, False
        if self.repo.cut_here(tag.name):
            raise Refusal(f"{tag.name} was withdrawn",
                          "the cut made its draft Release before it pushed the tag, and that Release is gone",
                          next="nothing; cut the next version when there is one to ship")
        self.github.create_draft(tag.name, "")
        release = self.github.releases().get(tag.name)
        if not release:
            raise Refusal("the draft Release couldn't be made", "GitHub doesn't list the one just asked for",
                          next="re-run the failed job")
        return release, True

    def attach(self, release, files, manifest):
        """Upload what isn't there, then the manifest. Returns how many files were uploaded."""
        there = {asset.name: asset for asset in release.assets}
        uploaded = 0
        for entry in manifest["artifacts"]:
            name = entry["name"]
            if entry["kind"] != "file":
                continue
            if name in there:
                if there[name].state == "uploaded" and there[name].digest == entry["digest"]:
                    continue
                self.github.delete_asset(there[name].id)  # half an upload, or an earlier attempt's
            self.github.upload_asset(release, files[name], name)
            uploaded += 1
        if MANIFEST in there:  # only a failed upload's: a whole one stops apply() before this
            self.github.delete_asset(there[MANIFEST].id)
        with tempfile.TemporaryDirectory() as scratch:
            path = Path(scratch) / MANIFEST
            path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
            self.github.upload_asset(release, path, MANIFEST)
        return uploaded

    def apply(self, name):
        repo = self.start
        if self.github.name is None:
            raise Refusal("origin isn't on GitHub", "a tag's build is attached to its GitHub Release",
                          next="run it from release.yml")
        # a checkout of a tag can leave it without its message, which says whether cut.py made it
        repo.git("fetch", "-q", "--tags", "--force", "origin")
        self.repo, name = repo.for_tag(name)  # after the fetch: the tag names the component
        repo = self.repo
        tag = Tag.parse(name)
        stamp = repo.stamp_tag(name)
        config = repo.component()
        commit, code = stamp["COMMIT"], stamp["BUILD_CODE"]
        release, made = self.find(tag)
        did = ["made the draft Release, which the tag didn't have"] if made else []

        if has_manifest(release.assets):
            did.append("attached nothing: the Release already has its manifest")
        elif release.state != "draft":
            raise Refusal(f"the Release {name} is already out, with no manifest",
                          "what people can download is never changed",
                          next="cut the next version; cut.py makes a draft for each tag")
        else:
            files = self.files()
            artifacts = [{"kind": "file", "name": n, "digest": digest(p)} for n, p in files.items()]
            artifacts += self.recorded()
            if not artifacts and not config.tag_publishes:
                raise Refusal("there is nothing to attach", "dist/ is empty and no other artifact was recorded",
                              next="check that build.yml's artifacts are named dist-<something>")
            manifest = {"manifest": "v1", "tag": name, "component": tag.component,
                        "version": tag.semver, "commit": commit, "buildCode": int(code),
                        "run": self.run_url, "artifacts": artifacts}
            count = self.attach(release, files, manifest)
            did.append(f"attached {count} of {len(files)} files and the manifest")

        pipeline = (repo.root / ".github/workflows/promote.yml").is_file()
        auto = config.auto if pipeline and not (tag.candidate and config.auto == "prod") else None
        if auto:
            # forward_only: a late or re-run release run must not roll the stage back
            self.github.dispatch("promote.yml", "main",
                                 {"tag": name, "stage": auto, "dry_run": "false", "forward_only": "true"})
            did.append(f"started promote.yml for {auto}")

        summary = Summary(f"Attached the build of {name}")
        summary.add("Asked", f"tag={name}")
        summary.add("Did", ", ".join(did), links={"the draft Release": release.url})
        summary.add("Build", f"{stamp['VERSION']}+{repo.short(commit)} ({code})")
        summary.add("Release", f"{release.state} {name}", links={name: release.url})
        if not pipeline:
            summary.add("Now", "there is no promote.yml here, so nothing promotes it")
            summary.add("Next", "publish or deploy it with the repo's own jobs")
            return summary
        summary.add("Now", f"promote.yml is taking it to {auto}" if auto else "it waits for a promotion")
        following = config.after(auto, tag.candidate)
        if following == "release":
            branch = repo.branch_of(name)
            which = "" if repo.name == "." else f" -f component={repo.name}"
            at = f" -f at={branch}" if branch else ""
            summary.add("Next", f"gh workflow run cut.yml -f type=release -f level=patch{which}{at} -f dry_run=false",
                        code=True)
        elif following:
            summary.add("Next", promote_command(name, following), code=True)
        else:
            summary.add("Next", "nothing; it goes to prod by itself")
        return summary


def main(argv):
    parser = argparse.ArgumentParser(prog="release.py", allow_abbrev=False,
                                     description="Attach a tag's build to its GitHub Release.")
    parser.add_argument("--tag", required=True,
                        help="the candidate or release tag that was pushed, such as v0.2.1 or api/v0.2.1")
    parser.add_argument("--dist", default="dist", help="the folder of files to attach (dist)")
    parser.add_argument("--records", help="a JSON list of the artifacts that aren't files")
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(errors="replace")

    asked = f"tag={clean(args.tag)}"
    run_url = None
    if os.environ.get("GITHUB_RUN_ID"):
        run_url = (f"{os.environ.get('GITHUB_SERVER_URL', 'https://github.com')}/"
                   f"{os.environ.get('GITHUB_REPOSITORY')}/actions/runs/{os.environ['GITHUB_RUN_ID']}")
    try:
        repo = Repo.here()
        summary = Attach(repo, connect(repo), args.dist, args.records, run_url).apply(args.tag)
    except Refusal as refusal:
        refused("attach the build", refusal, asked).show(sys.stderr)
        return 1
    summary.show()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
