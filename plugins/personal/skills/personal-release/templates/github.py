#!/usr/bin/env python3
"""What GitHub says, and the run summary. Copy to scripts/github.py.

Imported by cut.py and its siblings, never run. Every call to GitHub goes
through `gh api` here, so the tests can put a fake in its place. Needs
build_info.py beside it, Python 3.9's standard library, and `gh` for a repo
whose origin is on GitHub (GH_TOKEN in a workflow, `gh auth login` elsewhere).
"""

import json
import os
import re
import subprocess
import sys
from collections import namedtuple
from urllib.parse import urlsplit

sys.dont_write_bytecode = True  # a scripts/__pycache__/ would make the tree dirty

from build_info import Refusal, clean  # noqa: E402

# state is "draft", "prerelease" or "published"
Release = namedtuple("Release", "state url")

WORKFLOWS = ".github/workflows/"
NOTES_LIMIT = 125000  # GitHub's limit on a Release body


class GitHub:
    """One repo on GitHub, read and written with `gh api`."""

    def __init__(self, name, run=subprocess.run, host="github.com"):
        self.name, self.run, self.host = name, run, host
        self._drafts = {}  # {tag: id} of the drafts this run made

    def _api(self, path, method="GET", body=None, what="GitHub can't be read"):
        """Every JSON document the call prints: --paginate prints one per page."""
        command = ["gh", "api", "--hostname", self.host, "--method", method]
        if method == "GET":
            command.append("--paginate")
        command.append(f"repos/{self.name}/{path}")
        if body is not None:
            command += ["--input", "-"]
        why = "the release tooling reads releases and CI there, and never guesses"
        fix = "sign in with gh auth login (in a workflow, give the step GH_TOKEN)"
        try:
            result = self.run(command, capture_output=True, encoding="utf-8", errors="replace",
                              input=None if body is None else json.dumps(body))
        except OSError:
            raise Refusal(what, f"gh isn't installed or won't start; {why}", next=f"install gh, then {fix}")
        if result.returncode != 0:
            error = (result.stderr or result.stdout).strip().splitlines()
            raise Refusal(what, f"gh said '{clean(error[-1] if error else 'nothing')}'; {why}",
                          next=f"{fix}; if origin's host isn't {self.host}, set GH_HOST")
        documents, text, decoder = [], result.stdout.strip(), json.JSONDecoder()
        while text:
            try:
                document, end = decoder.raw_decode(text)
            except ValueError:
                raise Refusal(what, f"gh printed something that isn't JSON; {why}", next=fix)
            documents.append(document)
            text = text[end:].strip()
        return documents

    def _release_list(self):
        # /releases/tags/{tag} never returns a draft, so read them all
        return [item for page in self._api("releases?per_page=100") for item in page]

    def releases(self):
        """{tag: Release}. The furthest state wins when a tag has more than one."""
        rank = {"draft": 0, "prerelease": 1, "published": 2}
        found = {}
        for item in self._release_list():
            state = "draft" if item["draft"] else "prerelease" if item["prerelease"] else "published"
            tag = item["tag_name"]
            if tag not in found or rank[state] > rank[found[tag].state]:
                found[tag] = Release(state, item["html_url"])
        return found

    def ci(self, sha):
        """("passed" | "failed" | "running" | "missing", URL or None) for a commit.

        Passed: one completed run that is a green ci.yml, or a dev.yml or
        release.yml whose `ci / <job>` jobs are all green, so a failed deploy
        in the same run doesn't count against it.
        """
        runs = [run for page in self._api(f"actions/runs?head_sha={sha}&per_page=100")
                for run in page["workflow_runs"]]
        running = failed = None
        for run in runs:
            path = run.get("path", "").split("@")[0]
            if run.get("head_sha") != sha or path not in (WORKFLOWS + "ci.yml", WORKFLOWS + "dev.yml",
                                                          WORKFLOWS + "release.yml"):
                continue
            url = run.get("html_url")
            if run.get("status") != "completed":
                running = running or url
                continue
            if path == WORKFLOWS + "ci.yml":
                results = [run.get("conclusion")]
            else:
                jobs = [job for page in self._api(f"actions/runs/{int(run['id'])}/jobs?per_page=100&filter=latest")
                        for job in page["jobs"]]
                results = [job.get("conclusion") for job in jobs
                           if job.get("name") == "ci" or job.get("name", "").startswith("ci / ")]
                if not results:
                    continue
            if "success" in results and all(result in ("success", "skipped") for result in results):
                return "passed", url
            failed = failed or url
        if running:
            return "running", running
        return ("failed", failed) if failed else ("missing", None)

    def create_draft(self, tag, notes):
        """An empty draft Release for a tag about to be pushed. Returns its URL."""
        body = {"tag_name": tag, "name": tag, "body": notes[:NOTES_LIMIT], "draft": True}
        made = self._api("releases", method="POST", body=body, what="the draft Release couldn't be made")
        if not made:
            return None
        self._drafts[tag] = int(made[0]["id"])
        return made[0]["html_url"]

    def delete_draft(self, tag):
        """Delete the draft this run made for the tag, never another cut's."""
        if tag in self._drafts:
            self._api(f"releases/{self._drafts.pop(tag)}", method="DELETE")


class NoGitHub:
    """For an origin that is a path on disk, or none: a scratch repo or a test.

    None means "not checked": every release tag counts as published, CI isn't
    asked, and no draft is made.
    """

    name = None

    def releases(self):
        return None

    def ci(self, sha):
        return None

    def create_draft(self, tag, notes):
        return None

    def delete_draft(self, tag):
        return None


def _on_disk(url):
    """True only for a path or file://. Anything else, known or not, is a remote."""
    if "://" in url:
        return url.startswith("file://")
    return ":" not in url.split("/", 1)[0]  # git reads host:path as ssh


def _owner_and_name(url):
    if "://" in url:
        parts = urlsplit(url)
        host, path = parts.hostname or "", parts.path
    else:
        host, _, path = url.partition(":")
        host = host.rsplit("@", 1)[-1]
    segments = path.strip("/").split("/")
    owner, name = (segments[-2], segments[-1]) if len(segments) > 1 else ("", "")
    name = name[:-4] if name.endswith(".git") else name
    if (not host or not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_-]*", owner)
            or not re.fullmatch(r"[A-Za-z0-9_.-]+", name) or name in (".", "..")):
        raise Refusal("GitHub can't be read", f"origin is {clean(url)}, which doesn't name an owner and a repo",
                      next="point origin at the GitHub repo")
    return {"ssh.github.com": "github.com", "www.github.com": "github.com"}.get(host, host), f"{owner}/{name}"


def connect(repo, run=subprocess.run):
    """GitHub for the repo's origin, or NoGitHub when every URL of it is on disk."""
    urls = []
    for extra in ((), ("--push",)):  # a push URL may differ from the fetch URL
        urls += (repo.try_git("remote", "get-url", "--all", *extra, "origin") or "").splitlines()
    remote = [url for url in urls if not _on_disk(url)]
    if not remote:
        return NoGitHub()
    host, name = _owner_and_name(remote[-1])
    return GitHub(name, run, os.environ.get("GH_HOST") or host)


def _markdown(text):
    """Inline Markdown that renders as the characters it holds."""
    text = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return re.sub(r"([\\`*_\[\]()#|!~])", r"\\\1", text)


def _fence(lines):
    ticks = max([2] + [len(run) for line in lines for run in re.findall(r"`+", line)]) + 1
    return ["`" * ticks + "text", *lines, "`" * ticks]


class Summary:
    """A run's summary: a title, then labels and values, as text and as Markdown.

    Values and lines must already be one line each (build_info.clean).
    """

    def __init__(self, title):
        self.title, self.rows = title, []

    def add(self, label, value="", lines=(), links=None, code=False):
        """`lines` go under the label; `code` marks a value to copy; `links` is {words: URL}."""
        self.rows.append((label, value, list(lines), links or {}, code))

    def text(self):
        out = [self.title]
        for label, value, lines, _, _ in self.rows:
            out.append(f"{label}: {value}" if value else f"{label}:")
            out += [f"  {line}" for line in lines]
        return "\n".join(out)

    def markdown(self):
        out = [f"### {_markdown(self.title)}", ""]
        for label, value, lines, links, code in self.rows:
            if code and value:
                out += [f"**{label}:**", "", *_fence([value]), ""]
                continue
            shown = _markdown(value)
            for words, url in links.items():
                if url and url.startswith("https://") and not re.search(r"[\s()<>]", url):
                    shown = shown.replace(_markdown(words), f"[{_markdown(words)}]({url})", 1)
            out += [f"**{label}:** {shown}".rstrip(), ""]
            if lines:
                out += [*_fence(lines), ""]
        return "\n".join(out) + "\n"

    def show(self, stream=None):
        """Print it, and add it to the Actions run summary where there is one."""
        print(self.text(), file=stream or sys.stdout)
        path = os.environ.get("GITHUB_STEP_SUMMARY")
        if path:
            try:
                with open(path, "a", encoding="utf-8") as out:
                    out.write(self.markdown())
            except OSError as error:
                print(f"warning: the run summary wasn't written: {clean(error)}", file=sys.stderr)
