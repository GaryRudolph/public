#!/usr/bin/env python3
"""PR facts for ordering a sitting: what GitHub says about each PR, and the chains they form. No verdicts.

    sitting_facts.py --repo OWNER/REPO --pr N [--pr M ...]
    sitting_facts.py --repo OWNER/REPO --author LOGIN        the author's open PRs
    sitting_facts.py ... --fixture FILE                       read the calls from FILE, never GitHub

Prints one JSON object (core.md "Facts in script, judgment in agent"): the repo and its `default_branch`, one
entry per PR in `prs`, and the formal `chains`. Which PR merges first, which waits, and whether the Owner or
the root merges is the agent's call; nothing here says.

Per PR: `number`, `title`, `state`, `draft`, `author`, `base`, `head_ref`, `head_sha`, `files` (every changed path;
a rename adds `renamed_from`), `ci` (check runs and commit statuses on the head, rolled up: `state` is `failure`
if any failed, else `pending` if any hasn't finished, else `success`, or `none` when nothing ran; with the counts
and the names that failed or are pending), `mergeable` and `mergeable_state` as GitHub reports them (null while
GitHub computes them), the review guide's `review_tier` (the leading tier tag of the `Review tier:` line),
`risk_tags`, `tier_line` and `risk_line` (the `Blast radius:` line, which is where the guide states risk and
reversibility), each read outside code fences, `stacked_on` (each `Stacked on <owner>/<repo>#<n>` line of the
body), and `native_stack`.

`native_stack` comes from GitHub's stacks REST endpoint (native_stack() below holds the one URL):
`{"status": "in_stack", "number", "size", "position", "pull_requests": [...]}`, `{"status": "none"}`, or
`{"status": "unknown", "reason": ...}` when GitHub can't say (the endpoint refused or isn't there). `unknown` is
never read as `none`.

`chains` are the groups of listed PRs linked by base: a PR whose base is another listed PR's head ref is stacked on
it. Each chain has `prs` (bottom first, a PR after the one it's stacked on, ties by number), `edges`
(`{"pr", "on", "kind"}`, `kind` being `native` when both are in the same native stack, `unknown` when either's
stack status is unknown, else `plain`), `linear` (true when no PR has two PRs stacked directly on it), `bottom_base`
(the base ref of the bottom PR) and `kind`: the edges' kind when they all agree, else `mixed`. A PR stacked on a PR
that isn't listed starts its own chain only when something else is stacked on it; a lone PR is in `prs`, not
`chains`.

Everything comes from GitHub's REST API through `gh api` (a cloud runner refuses GraphQL, and `gh pr` is GraphQL).
The API callable is an argument of facts() and main() so tests run offline; `--fixture FILE` is the CLI's way to
the same: a JSON object whose keys are API paths (a path's query string is tried first, then the path alone) and
whose values are the responses. A list endpoint's value is its whole list (the fixture pages it by `per_page` and
`page`); a value `{"_status": 404}` makes that call fail with that HTTP status.

Exit 0 on facts, 2 for a usage error (argparse's own exit) or when a read failed (the output still holds every PR that read,
and the failed one has an `error`). Standard library only; runs on Python 3.9.
"""

import argparse
import json
import re
import subprocess
import sys

PER_PAGE = 100
MAX_PAGES = 100
FILE_PAGES = 30  # GitHub lists at most 3,000 files of a PR
LINE_MAX = 300
NAMES_MAX = 20  # CI names listed per outcome; the count says the rest

TIERS = ("study", "check", "skim", "skip")
RISK_TAGS = ("security", "financial", "pii", "concurrency", "hotspot")  # review.md "Risk tags"
TAG = r"\[[ \t]*([A-Za-z-]+)[ \t]*\]"
PASSED = {"success", "neutral", "skipped"}  # any other completed check conclusion fails
STATUS_FAILED = {"failure", "error"}


class ApiError(Exception):
    """A `gh api` call failed. `status` is the HTTP status when gh printed one."""

    def __init__(self, message, status=None):
        super().__init__(message)
        self.status = status


def gh_api(path, method="GET", fields=None):
    """One `gh api` call, parsed. The only code that talks to GitHub."""
    argv = ["gh", "api", "-X", method, path]
    for key, value in (fields or {}).items():
        argv += ["-f", f"{key}={value}"]
    try:
        r = subprocess.run(argv, capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise ApiError(f"gh: {e}")
    if r.returncode != 0:
        text = (r.stderr or r.stdout).strip()
        m = re.search(r"HTTP (\d{3})", text)
        raise ApiError(f"gh api {method} {path.split('?')[0]}: {text[:200]}", int(m.group(1)) if m else None)
    try:
        return json.loads(r.stdout) if r.stdout.strip() else None
    except ValueError as e:
        raise ApiError(f"gh api {method} {path.split('?')[0]}: not JSON ({e})")


def fixture_api(routes):
    """An api callable that answers from a dict of API paths (see the module docstring). A list is paged the way
    GitHub pages it, by `per_page` and `page`."""
    def cut(items, per, n):
        return items[(n - 1) * per: n * per]

    def api(path, method="GET", fields=None):
        base, _, query = path.partition("?")
        if method != "GET":
            raise ApiError(f"the fixture has no {method} calls", 405)
        per = re.search(r"(?:^|&)per_page=(\d+)", query)
        page = re.search(r"(?:^|&)page=(\d+)", query)
        rest = "&".join(q for q in query.split("&") if q and not q.startswith(("per_page=", "page=")))
        key = next((k for k in (path, f"{base}?{rest}" if rest else base, base) if k in routes), None)
        if key is None:
            raise ApiError(f"the fixture has no route {base}", 404)
        value = routes[key]
        if isinstance(value, dict) and "_status" in value:
            raise ApiError(f"fixture: HTTP {value['_status']} on {base}", value["_status"])
        if per and page:
            n, size = int(page.group(1)), int(per.group(1))
            if isinstance(value, list):
                return cut(value, size, n)
            if isinstance(value, dict):
                return {k: (cut(v, size, n) if isinstance(v, list) else v) for k, v in value.items()}
        return value
    return api


def short(text, limit=LINE_MAX):
    """Text from outside made safe to print: no control characters, bounded."""
    text = re.sub(r"[\x00-\x1f\x7f]", " ", str(text))
    return text if len(text) <= limit else text[: limit - 3] + "..."


def pages(api, path, key=None, limit=MAX_PAGES):
    """Every item of a list endpoint, page by page (`key` names the list in an object response)."""
    sep = "&" if "?" in path else "?"
    out = []
    for n in range(1, limit + 1):
        data = api(f"{path}{sep}per_page={PER_PAGE}&page={n}")
        items = data if key is None else (data.get(key) if isinstance(data, dict) else None)
        if not isinstance(items, list):
            raise ApiError(f"{path.split('?')[0]}: expected a list")
        out += items
        if len(items) < PER_PAGE:
            return out
    return out  # a full last page at the cap: GitHub's own limit for files, an absurd count elsewhere


# --- the body: review guide and stacked-on lines -----------------------------------------------------------

def unfenced_lines(body):
    """The lines of a PR body outside fenced code."""
    out, fence = [], None
    for line in re.split(r"\r\n|\n|\r", body or ""):
        m = re.match(r"\s*(`{3,}|~{3,})", line)
        if m:
            mark = m.group(1)[0]
            if fence is None:
                fence = mark
            elif fence == mark:
                fence = None
            continue
        if fence is None:
            out.append(line)
    return out


def review_guide(body):
    """The guide's facts from a PR body: the first `Review tier:` line (its leading tier tag and every risk tag on
    it) and the first `Blast radius:` line. Missing lines are null."""
    tier_line = risk_line = None
    for line in unfenced_lines(body):
        m = re.match(r"\s*Review tier\s*:(.*)$", line, re.IGNORECASE)
        if m and tier_line is None:
            tier_line = m.group(0).strip()
        m = re.match(r"\s*Blast radius\s*:(.*)$", line, re.IGNORECASE)
        if m and risk_line is None:
            risk_line = m.group(0).strip()
    tier, tags = None, []
    if tier_line:
        rest = re.sub(r"^Review tier\s*:", "", tier_line, flags=re.IGNORECASE)
        lead = re.match(r"\s*((?:" + TAG + r"[ \t]*)*)", rest).group(1)
        for tag in (t.lower() for t in re.findall(TAG, lead)):
            if tag in TIERS:
                tier = tier or tag
        for tag in (t.lower() for t in re.findall(TAG, rest)):
            if tag in RISK_TAGS and tag not in tags:
                tags.append(tag)
    return {"review_tier": f"[{tier}]" if tier else None, "risk_tags": [f"[{t}]" for t in tags],
            "tier_line": short(tier_line) if tier_line else None, "risk_line": short(risk_line) if risk_line else None}


def stacked_on(body):
    """Each `Stacked on <owner>/<repo>#<n>` line of the body (outside fences): {"repo", "number", "line"}.
    A bare `#<n>` has a null repo."""
    out = []
    for line in unfenced_lines(body):
        m = re.match(r"\s*Stacked on\s+(?:([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+))?#(\d+)", line, re.IGNORECASE)
        if m:
            out.append({"repo": m.group(1), "number": int(m.group(2)), "line": short(line.strip())})
    return out


# --- CI -----------------------------------------------------------------------------------------------------

def ci_state(repo, head, api):
    """Check runs and commit statuses on `head`, rolled up."""
    runs = pages(api, f"repos/{repo}/commits/{head}/check-runs", "check_runs")
    statuses = pages(api, f"repos/{repo}/commits/{head}/status", "statuses")
    passed, failed, pending = [], [], []
    for r in runs:
        name = short(r.get("name") or "?", 100)
        if r.get("status") != "completed":
            pending.append(name)
        elif r.get("conclusion") in PASSED:
            passed.append(name)
        else:
            failed.append(name)
    for s in statuses:
        name = short(s.get("context") or "?", 100)
        if s.get("state") in STATUS_FAILED:
            failed.append(name)
        elif s.get("state") == "success":
            passed.append(name)
        else:
            pending.append(name)
    state = "failure" if failed else "pending" if pending else "success" if passed else "none"
    return {"state": state, "check_runs": len(runs), "statuses": len(statuses),
            "passed": len(passed), "failed": len(failed), "pending": len(pending),
            "failed_names": failed[:NAMES_MAX], "pending_names": pending[:NAMES_MAX]}


# --- native stacks ------------------------------------------------------------------------------------------

# GitHub's REST API for stacked PRs (docs.github.com/en/rest/pulls/stacks, API version 2026-03-10):
# GET /repos/{owner}/{repo}/stacks?pull_request=N lists the stacks holding PR N, each
# {id, number, open, base: {ref}, pull_requests: [{number, state, draft, merged_at, head: {ref, sha}}]},
# bottom first. The docs page doesn't say whether the endpoint is preview or GA.
STACKS_PATH = "repos/{repo}/stacks?pull_request={number}"


def native_stack(api, repo, number, pr=None):
    """The native stack PR `number` belongs to: in_stack, none, or unknown. The only code that reads the stacks
    endpoint. When the lookup fails, the PR's own `stack` object (GitHub adds it to a PR in a stack) still says
    in_stack, with whatever it carries; with neither, the answer is `unknown`, never `none`."""
    own = (pr or {}).get("stack")
    try:
        stacks = api(STACKS_PATH.format(repo=repo, number=number))
        if not isinstance(stacks, list):
            raise ApiError("the stacks endpoint returned something that isn't a list")
    except ApiError as e:
        if isinstance(own, dict) and own:
            return {"status": "in_stack", "number": own.get("number"), "size": own.get("size"),
                    "position": own.get("position"), "pull_requests": None, "source": "pull_request.stack"}
        return {"status": "unknown", "reason": short(f"{e} (HTTP {e.status})" if e.status else str(e))}
    for stack in stacks:
        members = [p.get("number") for p in stack.get("pull_requests") or []]
        if number in members and stack.get("open") is not False:
            return {"status": "in_stack", "number": stack.get("number"), "size": len(members),
                    "position": members.index(number) + 1, "pull_requests": members, "source": "stacks"}
    if isinstance(own, dict) and own:  # the PR says it's in a stack the list didn't show
        return {"status": "in_stack", "number": own.get("number"), "size": own.get("size"),
                "position": own.get("position"), "pull_requests": None, "source": "pull_request.stack"}
    return {"status": "none"}


# --- the PRs ------------------------------------------------------------------------------------------------

def pr_facts(repo, number, api):
    pr = api(f"repos/{repo}/pulls/{number}")
    head = pr["head"]["sha"]
    files = []
    for f in pages(api, f"repos/{repo}/pulls/{number}/files", limit=FILE_PAGES):
        name = short(f["filename"], 500)
        files.append({"path": name, "renamed_from": short(f["previous_filename"], 500)} if f.get("previous_filename") else {"path": name})
    guide = review_guide(pr.get("body"))
    return {"number": number, "title": short(pr.get("title") or ""), "state": pr.get("state"), "draft": bool(pr.get("draft")),
            "merged": bool(pr.get("merged")), "author": (pr.get("user") or {}).get("login"),
            "base": pr["base"]["ref"], "head_ref": pr["head"]["ref"], "head_sha": head,
            "files": [f["path"] for f in files], "renames": [f for f in files if "renamed_from" in f],
            "ci": ci_state(repo, head, api),
            "mergeable": pr.get("mergeable"), "mergeable_state": pr.get("mergeable_state"),
            **guide, "stacked_on": stacked_on(pr.get("body")), "native_stack": native_stack(api, repo, number, pr)}


def chains_of(prs):
    """The formal chains among the listed PRs (see the module docstring)."""
    by_head = {}
    for p in prs:
        by_head.setdefault(p["head_ref"], []).append(p)
    under = {}  # number -> the listed PR it's stacked on
    for p in prs:
        below = [q for q in by_head.get(p["base"], []) if q["number"] != p["number"]]
        if below:
            under[p["number"]] = min(below, key=lambda q: q["number"])  # two PRs on one head ref: the lowest number
    # undirected components over the under links
    parent = {p["number"]: p["number"] for p in prs}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    for n, q in under.items():
        parent[find(n)] = find(q["number"])
    groups = {}
    for p in prs:
        groups.setdefault(find(p["number"]), []).append(p)
    by_number = {p["number"]: p for p in prs}
    chains = []
    for members in groups.values():
        if len(members) < 2:
            continue
        depth = {}

        def level(n, seen=()):
            if n not in depth:
                # two PRs naming each other's branch as base would recurse forever: cut the cycle there
                depth[n] = 0 if n not in under or under[n]["number"] in seen else level(under[n]["number"], seen + (n,)) + 1
            return depth[n]
        for p in members:
            level(p["number"])
        ordered = sorted(members, key=lambda p: (depth[p["number"]], p["number"]))
        edges = []
        for p in ordered:
            if p["number"] in under:
                low = by_number[under[p["number"]]["number"]]
                edges.append({"pr": p["number"], "on": low["number"], "kind": edge_kind(p, low)})
        kinds = {e["kind"] for e in edges}
        children = {}
        for e in edges:
            children[e["on"]] = children.get(e["on"], 0) + 1
        chains.append({"prs": [p["number"] for p in ordered], "edges": edges,
                       "linear": all(c == 1 for c in children.values()),
                       "bottom_base": ordered[0]["base"],
                       "kind": kinds.pop() if len(kinds) == 1 else "mixed"})
    return sorted(chains, key=lambda c: c["prs"][0])


def edge_kind(upper, lower):
    a, b = upper["native_stack"], lower["native_stack"]
    if "unknown" in (a["status"], b["status"]):
        return "unknown"
    if a["status"] == b["status"] == "in_stack":
        if a.get("number") is None or b.get("number") is None:
            return "unknown"  # both say they are in a stack but not which: never read that as plain
        if a["number"] == b["number"]:
            return "native"
    return "plain"


def author_prs(repo, author, api):
    """Numbers of the author's open PRs, in number order."""
    found = pages(api, f"repos/{repo}/pulls?state=open")
    return sorted(p["number"] for p in found if ((p.get("user") or {}).get("login") or "").lower() == author.lower())


def facts(repo, numbers, api, author=None):
    """The whole output as a dict. A PR whose reads fail is listed with an `error` and left out of the chains."""
    if author is not None:
        numbers = author_prs(repo, author, api)
    out = {"repo": repo, "default_branch": api(f"repos/{repo}")["default_branch"], "prs": [], "chains": []}
    if author is not None:
        out["author"] = author
    for n in dict.fromkeys(numbers):
        try:
            out["prs"].append(pr_facts(repo, n, api))
        except Exception as e:  # noqa: BLE001 - report the PR's failed read and carry on with the rest
            status = f" (HTTP {e.status})" if isinstance(e, ApiError) and e.status else ""
            out["prs"].append({"number": n, "error": short(f"{type(e).__name__}: {e}{status}")})
    out["chains"] = chains_of([p for p in out["prs"] if "error" not in p])
    return out


def main(argv, api=None):
    """The CLI. `api` is the tests' seam; --fixture is the command line's."""
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--repo", required=True)
    p.add_argument("--pr", type=int, action="append", default=[])
    p.add_argument("--author")
    p.add_argument("--fixture", help="JSON file of API responses by path; GitHub is not called")
    args = p.parse_args(argv)
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", args.repo):
        p.error("--repo must be OWNER/REPO")
    if bool(args.pr) == bool(args.author):
        p.error("give one or more --pr N, or --author LOGIN, not both")
    if any(n < 1 for n in args.pr):
        p.error("--pr takes a PR number")
    if args.author is not None and not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]*(\[bot\])?", args.author):
        p.error("--author must be a GitHub login")
    if args.fixture:
        try:
            with open(args.fixture) as f:
                api = fixture_api(json.load(f))
        except (OSError, ValueError) as e:
            print(json.dumps({"error": short(f"can't read the fixture: {e}")}))
            return 2
    api = api or gh_api
    try:
        out = facts(args.repo, args.pr, api, args.author)
    except Exception as e:  # noqa: BLE001 - the repo or the PR list couldn't be read: no facts to print
        status = f" (HTTP {e.status})" if isinstance(e, ApiError) and e.status else ""
        print(json.dumps({"repo": args.repo, "error": short(f"{type(e).__name__}: {e}{status}")}, indent=2))
        return 2
    print(json.dumps(out, indent=2))
    return 2 if any("error" in pr for pr in out["prs"]) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
