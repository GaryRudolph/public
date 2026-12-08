#!/usr/bin/env python3
"""The mechanical half of personal-ship-it's fast lane, through `gh api`, with the facts as JSON.

    fast_lane.py [--repo OWNER/REPO] [--pr N] [--no-cancel-runs] [--dry-run]

It does exactly what SKILL.md "Fast lane" prescribes before the report:

- Remove the pending review request: every login in the PR's
  `requested_reviewers` that starts with `copilot` (case-insensitive) is
  removed with `DELETE repos/{o}/{r}/pulls/{n}/requested_reviewers`.
  Other reviewers stay requested.
- Cancel the push's CI runs, unless --no-cancel-runs (a new PR's first run
  must not be cancelled): every run on the head commit and PR branch (any
  event, all pages) that is `queued` or `in_progress` with `run_attempt` 1
  gets `POST .../actions/runs/<id>/cancel`. A higher attempt is a re-run
  someone started by hand and is left alone. So is a run in any other
  status: `completed`, or held as `waiting` (an approval gate), `pending`
  or `requested`; the report lists it with its status, so the agent can
  name it.

A call GitHub or a proxy refuses (gh exits non-zero) is recorded under
"refusals" with its error text, never retried and never fatal. --dry-run
prints what it would do ("would_remove_reviewers", "would_cancel_runs") and
changes nothing.

It prints facts and no verdict: head sha, reviewers removed, reviewers still
requested, runs cancelled (id, name, event), runs left alone and why, and
refusals. Whether to wait anyway and what to tell the Owner stay the
agent's. The repo and PR default as in pr_state.py (origin's GitHub
owner/repo; the open PR whose head is the current branch). Exit 0 once the
PR has been read, 1 when gh or git can't answer at the start.
"""

import argparse
import importlib.util
import json
import sys
import urllib.parse
from pathlib import Path


def load_pr_state():
    """The sibling pr_state.py, loaded by path (`python3 -I` leaves this folder off sys.path)."""
    path = Path(__file__).resolve().with_name("pr_state.py")
    spec = importlib.util.spec_from_file_location("pr_state", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


ps = load_pr_state()
CANCELLABLE = ("queued", "in_progress")


def attempt(run):
    return run.get("run_attempt") or 1


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--repo")
    p.add_argument("--pr", type=int)
    p.add_argument("--no-cancel-runs", action="store_true")
    p.add_argument("--dry-run", action="store_true")
    a = p.parse_args()

    try:
        repo = a.repo or ps.default_repo()
        number = a.pr or ps.default_pr(repo)
        pr = ps.api(f"repos/{repo}/pulls/{number}")
        head, ref = pr["head"]["sha"], pr["head"]["ref"]
        requested = [u["login"] for u in pr.get("requested_reviewers", [])]
    except (ps.Unavailable, KeyError, TypeError, ValueError) as e:
        print(f"fast_lane: {e}", file=sys.stderr)
        return 1

    out = {"repo": repo, "number": number, "head_sha": head, "head_ref": ref, "dry_run": a.dry_run,
           "reviewers_removed": [], "reviewers_still_requested": [], "runs_cancelled": [],
           "runs_left_alone": [], "refusals": []}
    if a.dry_run:
        out["would_remove_reviewers"] = []
        out["would_cancel_runs"] = []

    def act(what, argv, detail):
        """Run one mutating gh call; True on success, else record the refusal."""
        try:
            ps.run("gh", "api", *argv)
            return True
        except ps.Unavailable as e:
            out["refusals"].append({"action": what, **detail, "error": str(e)})
            return False

    for login in requested:
        if not login.lower().startswith("copilot"):
            out["reviewers_still_requested"].append(login)
        elif a.dry_run:
            out["would_remove_reviewers"].append(login)
            out["reviewers_still_requested"].append(login)
        elif act("remove_reviewer", ["-X", "DELETE", f"repos/{repo}/pulls/{number}/requested_reviewers",
                                     "-f", f"reviewers[]={login}"], {"reviewer": login}):
            out["reviewers_removed"].append(login)
        else:
            out["reviewers_still_requested"].append(login)

    if a.no_cancel_runs:
        out["cancel_runs"] = "skipped (--no-cancel-runs)"
    else:
        query = f"head_sha={head}&branch={urllib.parse.quote(ref, safe='/')}&per_page={ps.PER_PAGE}"
        try:
            runs = ps.api_list(f"repos/{repo}/actions/runs?{query}", "workflow_runs")
        except (ps.Unavailable, ValueError) as e:
            out["refusals"].append({"action": "list_runs", "error": str(e)})
            runs = []
        for r in runs:
            info = {"id": r["id"], "name": r.get("name"), "event": r.get("event")}
            if r.get("status") not in CANCELLABLE:
                out["runs_left_alone"].append({**info, "reason": "already completed" if r.get("status") == "completed"
                                               else f"status {r.get('status')}"})
            elif attempt(r) > 1:
                out["runs_left_alone"].append({**info, "reason": f"run_attempt {attempt(r)} > 1"})
            elif a.dry_run:
                out["would_cancel_runs"].append(info)
            elif act("cancel_run", ["-X", "POST", f"repos/{repo}/actions/runs/{r['id']}/cancel"], {"run_id": r["id"]}):
                out["runs_cancelled"].append(info)

    print(json.dumps(out, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
