#!/usr/bin/env python3
"""Facts about one pull request, from GitHub's REST API through `gh api`, as JSON.

    pr_state.py [--repo OWNER/REPO] [--pr N]
    pr_state.py ... --wait-until checks-done|review-on-head|conflict|change
                [--reviewer PREFIX ...] [--interval S] [--timeout S] [--grace S]

Without --wait-until it prints the state once. With it, it polls every
--interval seconds and prints the state when the condition holds (exit 0),
or when --timeout passes first (exit 3, "timed_out": true):

- checks-done: no check run or commit status on the head commit is still
  pending, and the same checks were there on the previous poll of that
  commit (so a fast check that finishes before slower CI registers doesn't
  end the wait), or --grace seconds have passed on that commit with none
  (a repo without CI). A push during the wait starts both over.
- review-on-head: a review of the head commit by a login that starts with
  any one --reviewer prefix, case-insensitive (default `copilot`; `any`
  for anyone). It's any-of: wait once per reviewer to wait for several.
- conflict: GitHub reports the PR conflicts with its base
  (`mergeable_state` is `dirty`), or is out of date where the repo requires
  an up-to-date branch (`behind`, which GitHub reports only then), or it's
  no longer open (merged or closed), so a parked watch ends either way.
  For a stacked PR it also ends when the base PR is no longer open or the
  PR's base branch changes (GitHub retargets it once the base merges), so
  one watch covers both PRs.
- change: anything in the state differs from the first poll.

Lists (check runs, statuses, reviews, review comments, the PR's files) are
read across every page.

`review_requests` lists the PR timeline's `ready_for_review`,
`review_requested` and `review_request_removed` events in order, with a
user's login or a team's slug, and for each request `answered_at`: the
first review after it by that reviewer, or null. Copilot leaves
`requested_reviewers` once it starts work, minutes before its review
posts, so step 4 reads this too.

The snapshot also carries what personal-ship-pr step 5 checks by hand:
`draft`, `mergeable` and `mergeable_state`, and `branch_files`: the paths
the PR adds or changes (its files, via `pulls/N/files`, skipping removed
ones; not the head tree, which truncates on large repos) that step 5 says
must be gone, i.e. under `specs/handoffs/` a plan (`plan-*.md`), session
handoff (`handoff-*.md`, but not a milestone handoff `handoff-m<N>-*.md`),
walk (`walk-*.md`), review-guide draft (`*-review.md`) or anything inside a
`*-review/` folder. `branch_files_complete` is false when GitHub lists fewer
files than the PR changed (it stops at 3,000), so `branch_files` may miss
some and the agent can't call the tree clean from it.

`base_pr` is set when the PR's base isn't the repo's default branch and a
PR in this repo has that branch as its head (the latest one, open or not):
its `number`, `state`, `merged`, `merge_commit_sha` and `head_sha`, what a
restack needs. Otherwise it's null.

Two facts read the PR's commits (up to GitHub's 250) and so come only with
the printed snapshot, not every poll:

- `since_green`: the newest commit whose checks had all finished with none
  failed or cancelled (`sha`, null when none has), and the diff from it to
  the head: `commits`, `additions`, `deletions` and per-file `files`. A
  fast-lane push cancels its own CI, so this is the diff the fast lane
  judges. A base merge in that range counts its lines too: `since_review`
  flags merges.
- `since_review`: for each reviewer the timeline shows requested (a user,
  matched by login prefix as in `review_requests`; a team can't be), their
  latest submitted review's commit (`review_sha`, null when none) and the
  commits after it, oldest first, each with `merge` (more than one parent)
  and its subject. `commits` is null when the reviewed commit is no longer
  in the PR's history (a force-push).

It reports facts and emits no verdicts: which failure the change caused,
what a finding means and what to do next are the agent's calls
(personal-ship-pr). The repo defaults to origin's GitHub owner/repo and the
PR to the open one whose head is the current branch. Exit 1 when gh or git
can't answer at the start; a poll that fails later is retried.
"""

import argparse
import importlib.util
import json
import re
import subprocess
import sys
import time
import urllib.parse
from pathlib import Path

ORIGIN_PY = Path(__file__).resolve().parents[3] / "scripts" / "origin.py"


def load_origin():
    """The plugin's origin.py (plugins/personal/scripts), or None when this copy of the skill has no plugin root above it."""
    try:
        spec = importlib.util.spec_from_file_location("origin", ORIGIN_PY)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    except Exception:  # noqa: BLE001 - fail open: callers report why, they never crash
        return None


FAILED = {"failure", "timed_out", "cancelled", "action_required", "startup_failure", "stale"}
PER_PAGE = 100


HANDOFFS = "specs/handoffs/"
LEFTOVER = re.compile(r"(plan-.*|walk-.*|handoff-(?!m\d+-).*|.*-review)\.md")


def leftover(path):
    """True for a path step 5 says must not be on the branch (milestone handoffs are allowed)."""
    if not path.startswith(HANDOFFS):
        return False
    parts = path[len(HANDOFFS):].split("/")
    if any(d.endswith("-review") for d in parts[:-1]):
        return True
    return len(parts) == 1 and bool(LEFTOVER.fullmatch(parts[0]))


class Unavailable(Exception):
    pass


def run(*argv):
    try:
        r = subprocess.run(argv, capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise Unavailable(f"{argv[0]}: {e}")
    if r.returncode != 0:
        raise Unavailable(f"{' '.join(argv[:3])}: {(r.stderr or r.stdout).strip()[:300]}")
    return r.stdout


def api(path):
    return json.loads(run("gh", "api", path) or "null")


def api_list(path, key=None):
    """Every item across every page: a list endpoint's items, or each page's `key` list for an object endpoint."""
    pages = json.loads(run("gh", "api", "--paginate", "--slurp", path) or "[]")
    items = []
    for page in pages:
        items.extend(page if key is None else (page or {}).get(key, []))
    return items


def default_repo():
    origin = load_origin()
    if origin is None:
        raise Unavailable(f"can't read origin (origin.py unavailable at {ORIGIN_PY}); pass --repo OWNER/REPO")
    found = origin.read(".")
    if found.host_class == "none":
        raise Unavailable("no origin remote here (or not in a git repo); pass --repo OWNER/REPO")
    if not found.is_github:
        raise Unavailable("origin is not a GitHub remote; pass --repo OWNER/REPO")
    return f"{found.owner}/{found.repo}"


def default_pr(repo):
    branch = run("git", "branch", "--show-current").strip()
    if not branch:
        raise Unavailable("detached HEAD; pass --pr N")
    owner = repo.split("/")[0]
    head = urllib.parse.quote(f"{owner}:{branch}", safe=":/")
    pulls = api(f"repos/{repo}/pulls?head={head}&state=open&per_page=5")
    if not pulls:
        raise Unavailable(f"no open PR with head {owner}:{branch}; pass --pr N")
    return pulls[0]["number"]


def snapshot(repo, number):
    pr = api(f"repos/{repo}/pulls/{number}")
    head = pr["head"]["sha"]
    checks = checks_of(repo, head)
    reviews = api_list(f"repos/{repo}/pulls/{number}/reviews?per_page={PER_PAGE}")
    comments = api_list(f"repos/{repo}/pulls/{number}/comments?per_page={PER_PAGE}")
    files = api_list(f"repos/{repo}/pulls/{number}/files?per_page={PER_PAGE}")
    timeline = api_list(f"repos/{repo}/issues/{number}/timeline?per_page={PER_PAGE}")

    pending = [c["name"] for c in checks if c["state"] == "pending"]
    failed = [c["name"] for c in checks if c["state"] in FAILED or c["state"] == "error"]

    threads = {}
    for c in sorted(comments, key=lambda c: c["id"]):
        root = c.get("in_reply_to_id") or c["id"]
        t = threads.setdefault(root, {"id": root, "path": c.get("path"), "line": c.get("line"),
                                      "author": c["user"]["login"], "commit_id": c.get("commit_id"),
                                      "on_head": c.get("commit_id") == head, "replies": 0})
        if root != c["id"]:
            t["replies"] += 1
        t["last_author"] = c["user"]["login"]

    return {
        "repo": repo, "number": number, "url": pr.get("html_url"), "state": pr["state"],
        "draft": pr.get("draft", False), "merged": pr.get("merged", False),
        "mergeable": pr.get("mergeable"), "mergeable_state": pr.get("mergeable_state"),
        "head_sha": head, "head_ref": pr["head"]["ref"], "base_ref": pr["base"]["ref"],
        "requested_reviewers": [u["login"] for u in pr.get("requested_reviewers", [])],
        "review_requests": review_requests(timeline, reviews),
        "checks": {"total": len(checks), "pending": pending, "failed": failed, "all": checks},
        "reviews": [{"id": r["id"], "author": r["user"]["login"], "state": r["state"],
                     "commit_id": r.get("commit_id"), "on_head": r.get("commit_id") == head,
                     "submitted_at": r.get("submitted_at"), "body_chars": len(r.get("body") or "")}
                    for r in reviews],
        "threads": list(threads.values()),
        "branch_files": sorted(f["filename"] for f in files
                               if f.get("status") != "removed" and leftover(f["filename"])),
        "branch_files_complete": len(files) >= pr.get("changed_files", len(files)),
        "base_pr": base_pr(repo, pr),
    }


def base_pr(repo, pr):
    """The PR whose head is this PR's base branch, when that isn't the default branch; else None."""
    base = pr["base"]["ref"]
    if base == ((pr["base"].get("repo") or {}).get("default_branch")):
        return None
    owner = repo.split("/")[0]
    head = urllib.parse.quote(f"{owner}:{base}", safe=":/")
    pulls = api(f"repos/{repo}/pulls?head={head}&state=all&sort=created&direction=desc&per_page=5")
    if not pulls:
        return None
    b = pulls[0]
    return {"number": b["number"], "state": b["state"], "merged": bool(b.get("merged_at")),
            "merge_commit_sha": b.get("merge_commit_sha"), "head_sha": b["head"]["sha"]}


def checks_of(repo, sha):
    """Every check run and commit status on one commit, as {name, kind, state}, sorted."""
    runs = api_list(f"repos/{repo}/commits/{sha}/check-runs?per_page={PER_PAGE}", "check_runs")
    statuses = api_list(f"repos/{repo}/commits/{sha}/status?per_page={PER_PAGE}", "statuses")
    checks = [{"name": c["name"], "kind": "check_run",
               "state": c["conclusion"] if c["status"] == "completed" else "pending"} for c in runs]
    checks += [{"name": s["context"], "kind": "status", "state": s["state"]} for s in statuses]
    return sorted(checks, key=lambda c: (c["kind"], c["name"]))


def green(checks):
    return bool(checks) and not any(c["state"] == "pending" or c["state"] in FAILED or c["state"] == "error"
                                    for c in checks)


def history(repo, state):
    """`since_green` and `since_review`: the facts that read the PR's commits, for the printed snapshot only."""
    number, head = state["number"], state["head_sha"]
    commits = api_list(f"repos/{repo}/pulls/{number}/commits?per_page={PER_PAGE}")
    shas = [c["sha"] for c in commits]

    # The head first, from the checks already read: a PR past 250 commits has it missing from `shas`.
    last = head if green(state["checks"]["all"]) else next(
        (sha for sha in reversed(shas) if sha != head and green(checks_of(repo, sha))), None)
    since_green = {"sha": last}
    if last:
        diff = api(f"repos/{repo}/compare/{last}...{head}") if last != head else {}
        files = [{"path": f["filename"], "additions": f.get("additions", 0), "deletions": f.get("deletions", 0)}
                 for f in diff.get("files", [])]
        since_green.update(commits=len(diff.get("commits", [])), files=files,
                           additions=sum(f["additions"] for f in files),
                           deletions=sum(f["deletions"] for f in files))

    def after(sha):
        if sha not in shas:
            return None
        return [{"sha": c["sha"], "merge": len(c.get("parents", [])) > 1,
                 "subject": (c.get("commit", {}).get("message") or "").split("\n")[0]}
                for c in commits[shas.index(sha) + 1:]]

    since_review = []
    for who in dict.fromkeys(r["reviewer"] for r in state["review_requests"]
                             if r["event"] == "review_requested" and r["reviewer"]):
        theirs = [r for r in state["reviews"] if r["state"] != "PENDING" and r.get("submitted_at")
                  and r["author"].lower().startswith(who.lower())]
        sha = max(theirs, key=lambda r: r["submitted_at"])["commit_id"] if theirs else None
        since_review.append({"reviewer": who, "review_sha": sha, "commits": after(sha) if sha else None})
    return {"since_green": since_green, "since_review": since_review}


def review_requests(timeline, reviews):
    """The timeline's ready and review-request events in order. A request's `answered_at` is the first review
    submitted after it by a login starting with the requested name (`Copilot` posts as `copilot-pull-request-reviewer`)."""
    out = []
    for e in timeline:
        if e.get("event") not in ("ready_for_review", "review_requested", "review_request_removed"):
            continue
        who = (e.get("requested_reviewer") or {}).get("login") or (e.get("requested_team") or {}).get("slug")
        item = {"event": e["event"], "at": e.get("created_at"), "reviewer": who}
        if e["event"] == "review_requested":
            after = sorted(r["submitted_at"] for r in reviews
                           if who and r.get("submitted_at") and r["submitted_at"] > (e.get("created_at") or "")
                           and r["user"]["login"].lower().startswith(who.lower()))
            item["answered_at"] = after[0] if after else None
        out.append(item)
    return out


def fingerprint(s):
    return json.dumps(s, sort_keys=True)


def check_names(s):
    return sorted((c["kind"], c["name"]) for c in s["checks"]["all"])


def met(condition, s, first, prev, elapsed, reviewers, grace):
    if condition == "checks-done":
        if s["checks"]["pending"]:
            return False
        if s["checks"]["total"] == 0:
            return elapsed >= grace
        return prev is not None and check_names(prev) == check_names(s)
    if condition == "review-on-head":
        return any(r["on_head"] and r["state"] != "PENDING"
                   and ("any" in reviewers or r["author"].lower().startswith(reviewers))
                   for r in s["reviews"])
    if condition == "conflict":
        base = s["base_pr"]
        return (s["mergeable_state"] in ("dirty", "behind") or s["state"] != "open" or s["merged"]
                or (base is not None and base["state"] != "open") or s["base_ref"] != first["base_ref"])
    return fingerprint(s) != fingerprint(first)


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--repo")
    p.add_argument("--pr", type=int)
    p.add_argument("--wait-until", choices=["checks-done", "review-on-head", "conflict", "change"])
    p.add_argument("--reviewer", action="append")
    p.add_argument("--interval", type=float, default=60)
    p.add_argument("--timeout", type=float, default=3600)
    p.add_argument("--grace", type=float, default=180)
    a = p.parse_args()
    reviewers = tuple(r.lower() for r in (a.reviewer or ["copilot"]))

    try:
        repo = a.repo or default_repo()
        number = a.pr or default_pr(repo)
        first = state = snapshot(repo, number)
    except (Unavailable, KeyError, TypeError, ValueError) as e:
        print(f"pr_state: {e}", file=sys.stderr)
        return 1

    start = head_start = time.monotonic()
    prev, fresh = None, True
    while a.wait_until:
        now = time.monotonic()
        if fresh and met(a.wait_until, state, first, prev, now - head_start, reviewers, a.grace):
            break
        if now - start >= a.timeout:
            state["timed_out"] = True
            break
        time.sleep(max(0, min(a.interval, a.timeout - (now - start))))
        try:
            prev, state, fresh = state, snapshot(repo, number), True
        except (Unavailable, KeyError, TypeError, ValueError) as e:
            print(f"pr_state: poll failed, retrying: {e}", file=sys.stderr)
            fresh = False  # judge conditions only on a snapshot just read, never the stale one
            continue
        if state["head_sha"] != prev["head_sha"]:  # a push: this commit's checks start from nothing
            prev, head_start = None, time.monotonic()

    try:
        state.update(history(repo, state))
    except (Unavailable, KeyError, TypeError, ValueError) as e:
        print(f"pr_state: commit history unavailable: {e}", file=sys.stderr)
        state.update(since_green=None, since_review=None)
    if a.wait_until:
        state["condition"] = a.wait_until
        state["elapsed_s"] = round(time.monotonic() - start)
    print(json.dumps(state, indent=2))
    return 3 if state.get("timed_out") else 0


if __name__ == "__main__":
    sys.exit(main())
