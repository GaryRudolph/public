#!/usr/bin/env python3
"""What GitHub says, and the run summary. Copy to scripts/github.py.

Imported by cut.py, dev.py, release.py, promote.py, branch.py and deploy.py, never run. Every call to GitHub goes
through `gh api` here, so the tests can put a fake in its place. Needs
build_info.py beside it, Python 3.9's standard library, and `gh` for a repo
whose origin is on GitHub (GH_TOKEN in a workflow, `gh auth login` elsewhere).
"""

import json
import os
import re
import subprocess
import sys
import textwrap
from collections import namedtuple
from urllib.parse import quote, urlsplit

sys.dont_write_bytecode = True  # a scripts/__pycache__/ would make the tree dirty

from build_info import Refusal, clean  # noqa: E402

# state is "draft", "prerelease" or "published"; assets are Asset tuples
Release = namedtuple("Release", "state url id assets upload", defaults=(None, (), None))
# state is "uploaded", or "starter" for the empty asset a failed upload can leave
Asset = namedtuple("Asset", "id name digest state", defaults=(None, "uploaded"))
Deployment = namedtuple("Deployment", "id ref")
# state is "open" or "closed". head and merge_sha are commits. mergeable (True, False, or None while
# GitHub works it out) and merge_state are only in the answer for one pull request
Pull = namedtuple("Pull", "number url state merged head merge_sha draft mergeable merge_state",
                  defaults=(None, False, None, None))

TASK = "promote"  # marks promote.py's deployments: a job that names an `environment:` records its own
DEV_TASK = "dev"  # marks dev.py's: what a component's dev holds, written only after its deploy

MANIFEST = "manifest.json"  # the asset that says a tag's build is attached, uploaded last
# what a manifest lists, and the key that pins each: a file is an asset of the same Release
KINDS = {"file": "digest", "image": "digest", "testflight": "build", "play": "build"}
RANK = {"draft": 0, "prerelease": 1, "published": 2}
WORKFLOWS = ".github/workflows/"
NOTES_LIMIT = 125000  # GitHub's limit on a Release body


class GitHub:
    """One repo on GitHub, read and written with `gh api`."""

    def __init__(self, name, run=subprocess.run, host="github.com"):
        self.name, self.run, self.host = name, run, host
        self._drafts = {}  # {tag: id} of the drafts this run made

    WHY = "the release tooling reads releases and CI there, and never guesses"
    FIX = "sign in with gh auth login (in a workflow, give the step GH_TOKEN)"

    def _gh(self, args, what, input=None, binary=False):
        """What one `gh api` call prints, as text or as bytes."""
        command = ["gh", "api", "--hostname", self.host, *args]
        text = {} if binary else {"encoding": "utf-8", "errors": "replace"}
        try:
            result = self.run(command, capture_output=True, input=input, **text)
        except OSError:
            raise Refusal(what, f"gh isn't installed or won't start; {self.WHY}", next=f"install gh, then {self.FIX}")
        if result.returncode != 0:
            said = result.stderr or result.stdout
            error = (said.decode("utf-8", "replace") if binary else said).strip().splitlines()
            raise Refusal(what, f"gh said '{clean(error[-1] if error else 'nothing')}'; {self.WHY}",
                          next=f"{self.FIX}; if origin's host isn't {self.host}, set GH_HOST")
        return result.stdout

    def _api(self, path, method="GET", body=None, what="GitHub can't be read"):
        """Every JSON document the call prints: --paginate prints one per page."""
        args = ["--method", method]
        if method == "GET":
            args.append("--paginate")
        args.append(f"repos/{self.name}/{path}")
        if body is not None:
            args += ["--input", "-"]
        documents, decoder = [], json.JSONDecoder()
        text = self._gh(args, what, input=None if body is None else json.dumps(body)).strip()
        while text:
            try:
                document, end = decoder.raw_decode(text)
            except ValueError:
                raise Refusal(what, f"gh printed something that isn't JSON; {self.WHY}", next=self.FIX)
            documents.append(document)
            text = text[end:].strip()
        return documents

    def _release_list(self):
        # /releases/tags/{tag} never returns a draft, so read them all
        return [item for page in self._api("releases?per_page=100") for item in page]

    def releases(self):
        """{tag: Release}. The furthest state wins when a tag has more than one,
        and among equals the one that has its manifest."""
        found, best = {}, {}
        for item in self._release_list():
            state = "draft" if item["draft"] else "prerelease" if item["prerelease"] else "published"
            assets = tuple(Asset(int(a["id"]), a["name"], a.get("digest"), a.get("state", "uploaded"))
                           for a in item.get("assets") or ())
            tag, key = item["tag_name"], (RANK[state], has_manifest(assets))
            if tag not in found or key > best[tag]:
                found[tag], best[tag] = Release(state, item["html_url"], item.get("id"), assets,
                                                item.get("upload_url")), key
        return found

    def require_drafts(self, tag):
        """Refuse unless this token is shown draft Releases, which takes write access.

        The repo endpoint's `permissions` field isn't reliable for an App's
        token, so ask for the notes of a release of `tag`: GitHub lists that
        under Contents write, and it saves nothing.
        """
        what = "this token may not see draft Releases"
        why = "GitHub shows drafts only to a token that can write, and a draft that isn't listed reads as withdrawn"
        then = "run it with a token that has Contents write, as branch.yml does"
        try:
            made = self._api("releases/generate-notes", method="POST",
                             body={"tag_name": tag, "target_commitish": "main"}, what=what)
        except Refusal as refusal:
            raise Refusal(what, f"{why}. {refusal.why}", next=then)
        if not (made and isinstance(made[0], dict) and "body" in made[0]):
            raise Refusal(what, f"{why}. GitHub's answer wasn't release notes", next=then)

    def upload_asset(self, release, path, name):
        """Attach a file to a Release, under `name`."""
        url = f"{release.upload.split('{')[0]}?name={quote(name, safe='')}"
        out = self._gh(["--method", "POST", "-H", "Content-Type: application/octet-stream", url,
                        "--input", str(path)], f"{name} couldn't be uploaded")
        made = json.loads(out)
        return Asset(int(made["id"]), made["name"], made.get("digest"))

    def delete_asset(self, asset_id):
        self._api(f"releases/assets/{int(asset_id)}", method="DELETE", what="an asset couldn't be deleted")

    def asset(self, asset_id):
        """An asset's bytes, a draft's too."""
        return self._gh(["-H", "Accept: application/octet-stream",
                         f"repos/{self.name}/releases/assets/{int(asset_id)}"], "an asset can't be read", binary=True)

    def dispatch(self, workflow, ref, inputs):
        """Start a workflow. A GITHUB_TOKEN with actions: write may: dispatch is its exception."""
        self._api(f"actions/workflows/{workflow}/dispatches", method="POST",
                  body={"ref": ref, "inputs": inputs}, what=f"{workflow} couldn't be started")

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

    def jobs(self, run_id):
        """(name, conclusion, attempt) of every job of a workflow run, every attempt's."""
        path = f"actions/runs/{int(run_id)}/jobs?per_page=100&filter=all"
        return [(job.get("name", ""), job.get("conclusion"), job.get("run_attempt") or 1)
                for page in self._api(path) for job in page["jobs"]]

    def create_draft(self, tag, notes):
        """An empty draft Release for a tag about to be pushed. Returns its URL.

        It names no target_commitish, so its target is the default branch. Editing
        a Release whose target differs from that branch under .github/workflows/
        takes a permission GITHUB_TOKEN can't have, and promote.py edits these.
        """
        body = {"tag_name": tag, "name": tag, "body": notes[:NOTES_LIMIT], "draft": True}
        made = self._api("releases", method="POST", body=body, what="the draft Release couldn't be made")
        if not made:
            return None
        self._drafts[tag] = int(made[0]["id"])
        return made[0]["html_url"]

    def set_release(self, release, tag, state, latest):
        """Make a Release a pre-release, or publish it (marked latest or not)."""
        body = {"tag_name": tag, "draft": False, "prerelease": state == "prerelease",
                "make_latest": "true" if latest and state == "published" else "false"}
        self._api(f"releases/{int(release.id)}", method="PATCH", body=body,
                  what=f"the Release {tag} couldn't be changed")

    def deployments(self, environment, task=TASK):
        """Every promotion recorded in a GitHub environment, newest first; with
        DEV_TASK, what dev.py recorded there."""
        path = f"deployments?environment={quote(environment, safe='')}&task={task}&per_page=100"
        found = [Deployment(int(item["id"]), item["ref"]) for page in self._api(path) for item in page]
        return sorted(found, reverse=True)  # by id: the API doesn't promise an order

    def succeeded(self, deployment_id):
        """The description of a deployment's success, or None when it never had one.

        A later success in the same environment marks it inactive; it still counts.
        """
        for page in self._api(f"deployments/{int(deployment_id)}/statuses?per_page=100"):
            for status in page:  # newest first
                if status.get("state") == "success":
                    return status.get("description") or ""
        return None

    def record_deployment(self, ref, environment, description, url=None, task=TASK):
        """A promotion of `ref` to an environment, or with DEV_TASK a merge's deploy
        to dev, with its success."""
        body = {"ref": ref, "environment": environment, "task": task, "auto_merge": False,
                "required_contexts": [], "description": description,
                "production_environment": environment.split("-")[-1] == "prod"}
        what = f"the deployment of {ref} to {environment} couldn't be recorded"
        made = self._api("deployments", method="POST", body=body, what=what)
        status = {"state": "success", "description": description}
        if url:
            status["log_url"] = url
        self._api(f"deployments/{int(made[0]['id'])}/statuses", method="POST", body=status, what=what)

    def delete_draft(self, tag):
        """Delete the draft this run made for the tag, never another cut's."""
        if tag in self._drafts:
            self._api(f"releases/{self._drafts.pop(tag)}", method="DELETE")

    def _pull(self, item):
        return Pull(int(item["number"]), item["html_url"], item["state"], bool(item.get("merged_at")),
                    item["head"]["sha"], item.get("merge_commit_sha"), bool(item.get("draft")),
                    item.get("mergeable"), item.get("mergeable_state"))

    def pulls(self, base, head=None):
        """Every pull request into `base`, open or not. With `head`, only those from
        that branch of this repo: a fork's branch of the same name isn't it."""
        path = f"pulls?state=all&base={quote(base, safe='')}&per_page=100"
        if head:
            path += f"&head={quote(self.name.split('/')[0] + ':' + head, safe=':')}"

        def ours(item):
            source = (item["head"].get("repo") or {}).get("full_name") or ""
            return head is None or (item["head"].get("ref") == head and source.lower() == self.name.lower())

        return [self._pull(item) for page in self._api(path) for item in page
                if item["base"]["ref"] == base and ours(item)]

    def pull(self, number):
        return self._pull(self._api(f"pulls/{int(number)}")[0])

    def merge_pull(self, number, sha):
        """Squash-merge a pull request whose head is still `sha`: GitHub refuses a moved one."""
        self._api(f"pulls/{int(number)}/merge", method="PUT", body={"sha": sha, "merge_method": "squash"},
                  what=f"pull request #{int(number)} couldn't be merged")


class NoGitHub:
    """For an origin that is a path on disk, or none: a scratch repo or a test.

    None means "not checked": every release tag counts as published, CI isn't
    asked, and no draft is made.
    """

    name = None

    def releases(self):
        return None

    def require_drafts(self, tag):
        return None

    def ci(self, sha):
        return None

    def create_draft(self, tag, notes):
        return None

    def delete_draft(self, tag):
        return None

    def upload_asset(self, release, path, name):
        return None

    def delete_asset(self, asset_id):
        return None

    def asset(self, asset_id):
        return None

    def dispatch(self, workflow, ref, inputs):
        return None

    def set_release(self, release, tag, state, latest):
        return None

    def jobs(self, run_id):
        return None

    def deployments(self, environment, task=TASK):
        return None

    def succeeded(self, deployment_id):
        return None

    def record_deployment(self, ref, environment, description, url=None, task=TASK):
        return None

    def pulls(self, base, head=None):
        return None

    def pull(self, number):
        return None

    def merge_pull(self, number, sha):
        return None


def promoted(github, environment, tag):
    """Whether a promotion of the tag to the environment ever succeeded, a store submission included."""
    return any(deployment.ref == tag and github.succeeded(deployment.id) is not None
               for deployment in github.deployments(environment) or ())


def in_flight(repo, github, releases):
    """The component's release tags cut and not yet in prod, the highest first. A store
    submission is in prod. One stops counting once a higher release that
    descends from it is there: its fix went out under another number.
    `releases` is GitHub's {tag: Release}, or None, which counts every one as out."""
    if releases is None:
        return []
    shipped, waiting = [], []
    prod = repo.component().environment("prod")
    for tag in sorted((tag for tag in repo.tags() if not tag.candidate), key=lambda tag: tag.key(), reverse=True):
        state = repo.release_state(tag, releases)
        if state == "published" or state == "unpublished" and promoted(github, prod, tag.name):
            shipped.append(tag.name)
        elif state == "unpublished" and not any(
                repo.is_ancestor(f"refs/tags/{tag.name}", f"refs/tags/{higher}") for higher in shipped):
            waiting.append(tag)
    return waiting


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


def has_manifest(assets):
    return any(asset.name == MANIFEST and asset.state == "uploaded" for asset in assets)


def artifact_problem(artifact):
    """What is wrong with a manifest's artifact, or None."""
    if not isinstance(artifact, dict):
        return "it isn't an object"
    kind, name = artifact.get("kind"), artifact.get("name")
    if kind not in KINDS:
        return f"kind '{clean(kind)}' isn't one of {', '.join(KINDS)}"
    if not isinstance(name, str) or not name:
        return f"a {kind} needs a name"
    if not isinstance(artifact.get(KINDS[kind]), str) or not artifact[KINDS[kind]]:
        return f"{clean(name)} needs a {KINDS[kind]}"
    return None


def promote_command(tag, stage):
    return f"gh workflow run promote.yml -f tag={tag} -f stage={stage} -f dry_run=false"


def refused(verb, refusal, asked):
    """The summary of a run that stopped: "Refused to <verb>: <what>"."""
    summary = Summary(f"Refused to {verb}: {refusal.what}")
    summary.add("Asked", asked)
    summary.add("Why", refusal.why)
    summary.add("Did", refusal.did)
    if refusal.prompt:
        lines = []
        for line in refusal.prompt.split("\n"):
            if line.startswith(("gh ", "git ", "python3 ")):  # a command to copy stays whole
                lines.append(line)
            else:
                lines += map(clean, textwrap.wrap(line, 78, break_long_words=False, break_on_hyphens=False))
        summary.add("Prompt", lines=lines)
    if refusal.next:
        summary.add("Next", refusal.next)
    return summary
