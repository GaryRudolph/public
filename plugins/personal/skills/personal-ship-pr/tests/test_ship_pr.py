#!/usr/bin/env python3
"""Offline tests for scripts/pr_state.py (against a fake `gh`) and scripts/ship_pr_hook.py (as the hook runs it)."""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(HERE, "..", "scripts")
STATE = os.path.join(SCRIPTS, "pr_state.py")
FAST = os.path.join(SCRIPTS, "fast_lane.py")
HOOK = os.path.join(SCRIPTS, "ship_pr_hook.py")
HOOKS_FILE = os.path.join(HERE, "..", "..", "..", "hooks", "claude-hooks.json")
failures = 0

# A fake gh: `gh api [--paginate --slurp] [-X M] [-f k=v] <path>` answers from $FAKE_GH/<key>.<n>.json for its nth call of that
# path, else <key>.json. With --slurp the answer is wrapped as one page, unless the fixture is <key>.pages.json,
# which holds every page already. A non-GET call is appended to calls.log as [method, path, fields], answers `{}`,
# or fails with the text of <METHOD>_<key>.fail when that file exists.
FAKE_GH = r'''#!/usr/bin/env python3
import json, os, re, sys
d = os.environ["FAKE_GH"]
args = sys.argv[1:]
if args[:1] != ["api"]:
    sys.exit("fake gh: only `gh api`")
method, paths, fields, i = "GET", [], [], 1
while i < len(args):
    if args[i] in ("-X", "-f", "-F"):
        if args[i] == "-X":
            method = args[i + 1]
        else:
            fields.append(args[i + 1])
        i += 2
        continue
    if not args[i].startswith("-"):
        paths.append(args[i])
    i += 1
if len(paths) != 1:
    sys.exit("fake gh: one path")
slurp = "--slurp" in args
key = re.sub(r"[^A-Za-z0-9]+", "_", paths[0]).strip("_")
if method != "GET":
    with open(os.path.join(d, "calls.log"), "a") as log:
        log.write(json.dumps([method, paths[0], fields]) + "\n")
    key = method + "_" + key
    if os.path.exists(os.path.join(d, key + ".fail")):
        sys.exit(open(os.path.join(d, key + ".fail")).read())
    sys.stdout.write("{}")
    sys.exit(0)
count = os.path.join(d, "." + key)
n = int(open(count).read()) + 1 if os.path.exists(count) else 1
open(count, "w").write(str(n))
if slurp and os.path.exists(os.path.join(d, key + ".pages.json")):
    sys.stdout.write(open(os.path.join(d, key + ".pages.json")).read())
    sys.exit(0)
for name in (f"{key}.{n}.json", f"{key}.json"):
    if os.path.exists(os.path.join(d, name)):
        body = open(os.path.join(d, name)).read()
        sys.stdout.write("[" + body + "]" if slurp else body)
        sys.exit(0)
sys.exit(f"fake gh: no fixture for {key}")
'''

REPO = "acme/orders"
HEAD = "h2"


def key(path):
    return re.sub(r"[^A-Za-z0-9]+", "_", path).strip("_")


def check(name, ok, detail=""):
    global failures
    print(f"  {'ok  ' if ok else 'FAIL'}  {name}" + ("" if ok else f": {detail}"))
    if not ok:
        failures += 1


class Fake:
    def __init__(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = self.tmp.name
        self.bin = os.path.join(self.dir, "bin")
        os.mkdir(self.bin)
        gh = os.path.join(self.bin, "gh")
        open(gh, "w").write(FAKE_GH)
        os.chmod(gh, 0o755)
        self.base()

    def put(self, path, data, n=None):
        name = key(path) + (f".{n}" if n else "") + ".json"
        open(os.path.join(self.dir, name), "w").write(json.dumps(data))

    def base(self):
        self.put(f"repos/{REPO}/pulls/7", {"number": 7, "html_url": "https://github.com/acme/orders/pull/7",
                                           "state": "open", "draft": True, "merged": False, "mergeable": True,
                                           "mergeable_state": "clean", "head": {"sha": HEAD, "ref": "feature/x"},
                                           "base": {"ref": "main", "repo": {"default_branch": "main"}},
                                           "requested_reviewers": [{"login": "Copilot"}]})
        self.checks(pending=True)
        self.put(f"repos/{REPO}/pulls/7/commits?per_page=100", [
            {"sha": "h1", "parents": [{"sha": "h0"}], "commit": {"message": "add a.go\n\nbody"}},
            {"sha": HEAD, "parents": [{"sha": "h1"}], "commit": {"message": "fix b.go"}}])
        self.put("repos/acme/orders/commits/h1/check-runs?per_page=100",
                 {"check_runs": [{"name": "test", "status": "completed", "conclusion": "success"}]})
        self.put("repos/acme/orders/commits/h1/status?per_page=100", {"statuses": []})
        self.put(f"repos/{REPO}/compare/h1...{HEAD}", {"commits": [{"sha": HEAD}], "files": [
            {"filename": "b.go", "additions": 2, "deletions": 1}, {"filename": "README.md", "additions": 1}]})
        self.put(f"repos/{REPO}/pulls/7/files?per_page=100", [{"filename": "README.md", "status": "modified"}])
        self.put(f"repos/{REPO}/issues/7/timeline?per_page=100", [
            {"event": "ready_for_review", "created_at": "t1"},
            {"event": "review_requested", "created_at": "s", "requested_reviewer": {"login": "Copilot"}},
            {"event": "commented", "created_at": "t3"},
            {"event": "review_requested", "created_at": "t4", "requested_team": {"slug": "core"}},
            {"event": "review_requested", "created_at": "u", "requested_reviewer": {"login": "Copilot"}}])
        self.put(f"repos/{REPO}/commits/{HEAD}/status?per_page=100", {"statuses": [{"context": "lint", "state": "success"}]})
        self.put(f"repos/{REPO}/pulls/7/reviews?per_page=100", [
            {"id": 1, "user": {"login": "copilot-pull-request-reviewer[bot]"}, "state": "COMMENTED",
             "commit_id": "h1", "submitted_at": "t", "body": "found 2"}])
        self.put(f"repos/{REPO}/pulls/7/comments?per_page=100", [
            {"id": 10, "user": {"login": "copilot-pull-request-reviewer[bot]"}, "path": "a.go", "line": 3,
             "commit_id": "h1"},
            {"id": 11, "in_reply_to_id": 10, "user": {"login": "gary"}, "path": "a.go", "line": 3, "commit_id": "h1"},
            {"id": 12, "user": {"login": "copilot-pull-request-reviewer[bot]"}, "path": "b.go", "line": 9,
             "commit_id": HEAD}])

    def checks(self, pending=False, failed=False, none=False, n=None):
        runs = [] if none else [
            {"name": "test", "status": "in_progress" if pending else "completed",
             "conclusion": None if pending else ("failure" if failed else "success")},
            {"name": "build", "status": "completed", "conclusion": "success"}]
        self.put(f"repos/{REPO}/commits/{HEAD}/check-runs?per_page=100", {"check_runs": runs}, n)

    def calls(self):
        path = os.path.join(self.dir, "calls.log")
        return [json.loads(line) for line in open(path)] if os.path.exists(path) else []

    def run(self, *args, script=STATE):
        env = {**os.environ, "FAKE_GH": self.dir, "PATH": self.bin + os.pathsep + os.environ["PATH"]}
        r = subprocess.run([sys.executable, "-I", script, "--repo", REPO, "--pr", "7", *args],
                           capture_output=True, text=True, env=env, timeout=30)
        try:
            out = json.loads(r.stdout) if r.stdout.strip() else None
        except ValueError:
            out = None
        return r.returncode, out, r.stderr


print("pr_state.py: one snapshot")
f = Fake()
rc, s, err = f.run()
check("exits 0", rc == 0, err)
check("head and draft", s and s["head_sha"] == HEAD and s["draft"] is True, s)
check("pending check named", s and s["checks"]["pending"] == ["test"], s and s["checks"])
check("statuses counted with check runs", s and s["checks"]["total"] == 3, s and s["checks"])
check("review on an old commit isn't on head", s and s["reviews"][0]["on_head"] is False, s and s["reviews"])
check("review body size reported", s and s["reviews"][0]["body_chars"] == 7, s and s["reviews"])
threads = {t["id"]: t for t in (s or {}).get("threads", [])}
check("reply folds into its thread", threads.get(10, {}).get("replies") == 1 and threads[10]["last_author"] == "gary",
      threads)
check("new thread on head", threads.get(12, {}).get("on_head") is True, threads)
check("review requests from the timeline, in order, each answered by the first later review or not",
      s and s["review_requests"] == [
          {"event": "ready_for_review", "at": "t1", "reviewer": None},
          {"event": "review_requested", "at": "s", "reviewer": "Copilot", "answered_at": "t"},
          {"event": "review_requested", "at": "t4", "reviewer": "core", "answered_at": None},
          {"event": "review_requested", "at": "u", "reviewer": "Copilot", "answered_at": None}],
      s and s.get("review_requests"))
check("no verdict fields", s and not {"verdict", "ready", "ok"} & set(s), s and list(s))

print("pr_state.py: merge-ready facts")
check("mergeable facts", s and s["mergeable"] is True and s["mergeable_state"] == "clean", s)
check("no leftover files on a clean PR", s and s["branch_files"] == [], s and s["branch_files"])
check("file list is complete when GitHub listed every changed file", s and s["branch_files_complete"] is True, s)
f = Fake()
pr = json.load(open(os.path.join(f.dir, key(f"repos/{REPO}/pulls/7") + ".json")))
f.put(f"repos/{REPO}/pulls/7", {**pr, "changed_files": 3001})
rc, s, err = f.run()
check("file list is flagged incomplete when the PR changed more files than GitHub listed",
      rc == 0 and s and s["branch_files_complete"] is False, (rc, s and s.get("branch_files_complete"), err))
f = Fake()
H = "specs/handoffs/"
f.put(f"repos/{REPO}/pulls/7/files?per_page=100", [
    {"filename": H + "plan-x-fern.md", "status": "added"},
    {"filename": H + "handoff-x-fern.md", "status": "added"},
    {"filename": H + "handoff-m2-x.md", "status": "added"},
    {"filename": H + "walk-x.md", "status": "added"},
    {"filename": H + "x-fern-review.md", "status": "added"},
    {"filename": H + "codebase-review/finding-1.png", "status": "added"},
    {"filename": H + "gone-review/notes.md", "status": "removed"},
    {"filename": H + "plan-old.md", "status": "removed"},
    {"filename": "docs/plan-x.md", "status": "added"},
    {"filename": "README.md", "status": "modified"}])
rc, s, err = f.run()
check("branch_files lists plan, handoff, walk and review-folder paths; not milestone handoffs, removed or other paths",
      rc == 0 and s and s["branch_files"] == sorted([H + "codebase-review/finding-1.png", H + "handoff-x-fern.md",
                                                     H + "plan-x-fern.md", H + "walk-x.md",
                                                     H + "x-fern-review.md"]), (rc, s and s["branch_files"], err))

print("fast_lane.py")
RUNS = f"repos/{REPO}/actions/runs?head_sha={HEAD}&branch=feature/x&per_page=100"
DELETE = f"DELETE_{key(f'repos/{REPO}/pulls/7/requested_reviewers')}"


def lane_fake(reviewers=({"login": "Copilot"}, {"login": "gary"})):
    f = Fake()
    pr = json.load(open(os.path.join(f.dir, key(f"repos/{REPO}/pulls/7") + ".json")))
    f.put(f"repos/{REPO}/pulls/7", {**pr, "requested_reviewers": list(reviewers)})
    f.put(RUNS, {"workflow_runs": [
        {"id": 1, "name": "ci", "event": "pull_request", "status": "in_progress", "run_attempt": 1},
        {"id": 2, "name": "ci", "event": "push", "status": "queued", "run_attempt": 1},
        {"id": 3, "name": "lint", "event": "pull_request", "status": "completed", "run_attempt": 1},
        {"id": 4, "name": "ci", "event": "pull_request", "status": "in_progress", "run_attempt": 2},
        {"id": 5, "name": "deploy", "event": "push", "status": "waiting", "run_attempt": 1}]})
    return f


f = lane_fake()
rc, s, err = f.run(script=FAST)
check("exits 0", rc == 0 and s, err)
check("removes only the Copilot request",
      f.calls()[0] == ["DELETE", f"repos/{REPO}/pulls/7/requested_reviewers", ["reviewers[]=Copilot"]]
      and s["reviewers_removed"] == ["Copilot"] and s["reviewers_still_requested"] == ["gary"], (f.calls(), s))
check("cancels only attempt-1 queued/in_progress runs",
      [c[1] for c in f.calls()[1:]] == [f"repos/{REPO}/actions/runs/1/cancel", f"repos/{REPO}/actions/runs/2/cancel"]
      and all(c[0] == "POST" for c in f.calls()[1:]) and [r["id"] for r in s["runs_cancelled"]] == [1, 2], f.calls())
check("reports run name and event", s["runs_cancelled"][1] == {"id": 2, "name": "ci", "event": "push"}, s["runs_cancelled"])
check("leaves a re-run, a completed run and a held (waiting) run alone, with why",
      {r["id"]: r["reason"] for r in s["runs_left_alone"]} == {3: "already completed", 4: "run_attempt 2 > 1",
                                                                5: "status waiting"},
      s["runs_left_alone"])
check("reports the head and no refusals", s["head_sha"] == HEAD and s["refusals"] == [], s)
check("no verdict fields", not {"verdict", "ready", "ok"} & set(s), list(s))

f = lane_fake()
rc, s, err = f.run("--no-cancel-runs", script=FAST)
check("--no-cancel-runs: removes the request, cancels nothing",
      rc == 0 and [c[0] for c in f.calls()] == ["DELETE"] and s["runs_cancelled"] == [], (f.calls(), s))

f = lane_fake()
rc, s, err = f.run("--dry-run", script=FAST)
check("--dry-run: changes nothing, says what it would do",
      rc == 0 and f.calls() == [] and s["would_remove_reviewers"] == ["Copilot"]
      and [r["id"] for r in s["would_cancel_runs"]] == [1, 2] and s["runs_cancelled"] == []
      and s["reviewers_removed"] == [], (f.calls(), s))

f = lane_fake(reviewers=[{"login": "gary"}])
rc, s, err = f.run(script=FAST)
check("no Copilot request: no DELETE", rc == 0 and [c[0] for c in f.calls()] == ["POST", "POST"], f.calls())

f = lane_fake()
open(os.path.join(f.dir, DELETE + ".fail"), "w").write("gh: Resource not accessible (HTTP 403)")
rc, s, err = f.run(script=FAST)
check("a refused DELETE is recorded, not fatal, and the runs are still cancelled",
      rc == 0 and s["reviewers_removed"] == [] and "Copilot" in s["reviewers_still_requested"]
      and len(s["refusals"]) == 1 and s["refusals"][0]["reviewer"] == "Copilot"
      and "HTTP 403" in s["refusals"][0]["error"] and len(s["runs_cancelled"]) == 2, (rc, s))

f = lane_fake()
open(os.path.join(f.dir, f"POST_{key(f'repos/{REPO}/actions/runs/1/cancel')}.fail"), "w").write("gh: HTTP 409")
rc, s, err = f.run(script=FAST)
check("a refused cancel is recorded, not retried",
      rc == 0 and [r["id"] for r in s["runs_cancelled"]] == [2] and s["refusals"][0]["run_id"] == 1
      and len([c for c in f.calls() if c[1].endswith("runs/1/cancel")]) == 1, (rc, s))

f = Fake()
os.remove(os.path.join(f.dir, key(f"repos/{REPO}/pulls/7") + ".json"))
rc, s, err = f.run(script=FAST)
check("gh can't answer at the start: exit 1", rc == 1 and "fast_lane:" in err, (rc, err))

print("pr_state.py: waits")
f = Fake()
f.checks(pending=True, n=1)
f.checks(failed=True, n=2)
rc, s, err = f.run("--wait-until", "checks-done", "--interval", "0")
check("checks-done returns when nothing is pending", rc == 0 and s and s["checks"]["failed"] == ["test"], (rc, s, err))
check("  ...names the condition", s and s.get("condition") == "checks-done", s)

f = Fake()
f.checks(none=True, n=1)
f.checks(pending=True, n=2)
f.checks(n=3)
f.checks(n=4)
rc, s, err = f.run("--wait-until", "checks-done", "--interval", "0")
check("a fast check alone doesn't end the wait before CI registers",
      rc == 0 and s and s["checks"]["total"] == 3 and not s["checks"]["pending"], (rc, s and s["checks"], err))

f = Fake()
rc, s, err = f.run("--wait-until", "checks-done", "--interval", "0", "--timeout", "0")
check("timeout: exit 3, timed_out", rc == 3 and s and s.get("timed_out") is True, (rc, err))

f = Fake()
f.checks(none=True)
f.put(f"repos/{REPO}/commits/{HEAD}/status?per_page=100", {"statuses": []})
rc, s, err = f.run("--wait-until", "checks-done", "--interval", "0", "--grace", "0")
check("no CI: done after the grace period", rc == 0 and s and s["checks"]["total"] == 0, (rc, err))
rc, s, err = f.run("--wait-until", "checks-done", "--interval", "0", "--grace", "100", "--timeout", "0")
check("no CI, inside the grace period: not done", rc == 3, (rc, err))

f = Fake()
f.put(f"repos/{REPO}/pulls/7/reviews?per_page=100", [
    {"id": 1, "user": {"login": "copilot-pull-request-reviewer[bot]"}, "state": "COMMENTED", "commit_id": "h1"},
    {"id": 2, "user": {"login": "copilot-pull-request-reviewer[bot]"}, "state": "COMMENTED", "commit_id": HEAD}], n=2)
rc, s, err = f.run("--wait-until", "review-on-head", "--interval", "0")
check("review-on-head: waits for Copilot on the head commit", rc == 0 and s and len(s["reviews"]) == 2, (rc, err))
f = Fake()
f.put(f"repos/{REPO}/pulls/7/reviews?per_page=100", [
    {"id": 3, "user": {"login": "someone"}, "state": "APPROVED", "commit_id": HEAD}])
rc, s, err = f.run("--wait-until", "review-on-head", "--interval", "0", "--timeout", "0")
check("  ...someone else's review doesn't count", rc == 3, (rc, err))
rc, s, err = f.run("--wait-until", "review-on-head", "--reviewer", "any", "--interval", "0")
check("  ...unless --reviewer any", rc == 0, (rc, err))
f = Fake()
f.put(f"repos/{REPO}/pulls/7/reviews?per_page=100", [
    {"id": 4, "user": {"login": "gary"}, "state": "PENDING", "commit_id": HEAD}])
rc, s, err = f.run("--wait-until", "review-on-head", "--reviewer", "any", "--interval", "0", "--timeout", "0")
check("  ...an unsubmitted (PENDING) review doesn't count", rc == 3, (rc, err))

f = Fake()
f.checks(pending=True, n=1)
f.checks(pending=True, n=2)
f.checks(failed=True, n=3)
rc, s, err = f.run("--wait-until", "change", "--interval", "0")
check("change: returns on the first difference", rc == 0 and s and s["checks"]["failed"] == ["test"], (rc, err))

f = Fake()
pr = json.load(open(os.path.join(f.dir, key(f"repos/{REPO}/pulls/7") + ".json")))
f.put(f"repos/{REPO}/pulls/7", {**pr, "mergeable": False, "mergeable_state": "dirty"}, n=2)
rc, s, err = f.run("--wait-until", "conflict", "--interval", "0")
check("conflict: returns when GitHub says dirty", rc == 0 and s and s["mergeable_state"] == "dirty", (rc, err))
f = Fake()
rc, s, err = f.run("--wait-until", "conflict", "--interval", "0", "--timeout", "0")
check("  ...a clean PR keeps waiting", rc == 3, (rc, err))
f = Fake()
f.put(f"repos/{REPO}/pulls/7", {**pr, "state": "closed", "merged": True}, n=2)
rc, s, err = f.run("--wait-until", "conflict", "--interval", "0")
check("  ...and ends when the PR merges", rc == 0 and s and s["merged"] is True, (rc, err))
f = Fake()
f.put(f"repos/{REPO}/pulls/7", {**pr, "mergeable_state": "behind"}, n=2)
rc, s, err = f.run("--wait-until", "conflict", "--interval", "0")
check("  ...and when it falls behind where the repo requires up to date",
      rc == 0 and s and s["mergeable_state"] == "behind", (rc, err))

print("pr_state.py: Copilot round 1")
f = Fake()
pending_page = {"check_runs": [{"name": "e2e", "status": "queued", "conclusion": None}]}
done_page = {"check_runs": [{"name": "test", "status": "completed", "conclusion": "success"}]}
open(os.path.join(f.dir, key(f"repos/{REPO}/commits/{HEAD}/check-runs?per_page=100") + ".pages.json"), "w").write(
    json.dumps([done_page, pending_page]))
rc, s, err = f.run()
check("a pending check on page 2 is seen", rc == 0 and s and s["checks"]["pending"] == ["e2e"], (rc, s and s["checks"]))

f = Fake()
H3 = "h3"
f.put(f"repos/{REPO}/pulls/7", {**pr, "head": {"sha": H3, "ref": "feature/x"}}, n=2)
f.put(f"repos/{REPO}/pulls/7", {**pr, "head": {"sha": H3, "ref": "feature/x"}})
f.checks(n=1)
same_done = {"check_runs": [{"name": "test", "status": "completed", "conclusion": "success"},
                            {"name": "build", "status": "completed", "conclusion": "success"}]}
same_running = {"check_runs": [{"name": "test", "status": "in_progress", "conclusion": None},
                               {"name": "build", "status": "completed", "conclusion": "success"}]}
f.put(f"repos/{REPO}/commits/{H3}/check-runs?per_page=100", same_done, 1)
f.put(f"repos/{REPO}/commits/{H3}/check-runs?per_page=100", same_running, 2)
f.put(f"repos/{REPO}/commits/{H3}/check-runs?per_page=100", same_done)
f.put(f"repos/{REPO}/commits/{H3}/status?per_page=100", {"statuses": [{"context": "lint", "state": "success"}]})
rc, s, err = f.run("--wait-until", "checks-done", "--interval", "0")
h3_calls = int(open(os.path.join(f.dir, "." + key(f"repos/{REPO}/commits/{H3}/check-runs?per_page=100"))).read())
check("a push mid-wait starts the new commit's checks over", rc == 0 and s and s["head_sha"] == H3 and h3_calls >= 3,
      (rc, h3_calls, err))

f = Fake()
f.put(f"repos/{REPO}/pulls/7/reviews?per_page=100", [
    {"id": 1, "user": {"login": "copilot-pull-request-reviewer[bot]"}, "state": "DISMISSED", "commit_id": "h1",
     "submitted_at": "t", "body": "found 2"}], n=2)
f.checks(pending=True, n=2)
rc, s, err = f.run("--wait-until", "change", "--interval", "0", "--timeout", "1")
check("change: a dismissed review (same id) counts", rc == 0 and s and s["reviews"][0]["state"] == "DISMISSED", (rc, err))
f = Fake()
f.put(f"repos/{REPO}/pulls/7", {**pr, "requested_reviewers": []}, n=2)
rc, s, err = f.run("--wait-until", "change", "--interval", "0", "--timeout", "1")
check("  ...and so does a reviewer request ending", rc == 0 and s and s["requested_reviewers"] == [], (rc, err))

print("pr_state.py: history since green and since review")
f = Fake()
rc, s, err = f.run()
check("since_green: the newest all-finished, none-failed commit, and the diff from it to head",
      rc == 0 and s and s["since_green"] == {"sha": "h1", "commits": 1, "additions": 3, "deletions": 1, "files": [
          {"path": "b.go", "additions": 2, "deletions": 1}, {"path": "README.md", "additions": 1, "deletions": 0}]},
      (rc, s and s.get("since_green"), err))
check("since_review: each requested user's latest review and the commits after it; a team has none",
      s and s["since_review"] == [
          {"reviewer": "Copilot", "review_sha": "h1",
           "commits": [{"sha": HEAD, "merge": False, "subject": "fix b.go"}]},
          {"reviewer": "core", "review_sha": None, "commits": None}], s and s.get("since_review"))
f = Fake()
f.put(f"repos/{REPO}/pulls/7/commits?per_page=100", [
    {"sha": "h1", "parents": [{"sha": "h0"}], "commit": {"message": "add a.go"}},
    {"sha": "m1", "parents": [{"sha": "h1"}, {"sha": "main9"}], "commit": {"message": "Merge main"}},
    {"sha": HEAD, "parents": [{"sha": "m1"}], "commit": {"message": "fix b.go"}}])
f.put("repos/acme/orders/commits/m1/check-runs?per_page=100",
      {"check_runs": [{"name": "test", "status": "completed", "conclusion": "cancelled"}]})
f.put("repos/acme/orders/commits/m1/status?per_page=100", {"statuses": []})
f.put(f"repos/{REPO}/compare/h1...{HEAD}", {"commits": [{"sha": "m1"}, {"sha": HEAD}], "files": []})
rc, s, err = f.run()
check("a cancelled run isn't green: since_green reaches back past it", rc == 0 and s and s["since_green"]["sha"] == "h1"
      and s["since_green"]["commits"] == 2, (rc, s and s.get("since_green"), err))
check("a merge commit after the review is flagged",
      s and [c["merge"] for c in s["since_review"][0]["commits"]] == [True, False], s and s.get("since_review"))
f.checks()
rc, s, err = f.run()
check("head green: since_green is the head, with an empty diff",
      rc == 0 and s and s["since_green"] == {"sha": HEAD, "commits": 0, "files": [], "additions": 0, "deletions": 0},
      (rc, s and s.get("since_green"), err))
f = Fake()
f.put("repos/acme/orders/commits/h1/check-runs?per_page=100", {"check_runs": []})
rc, s, err = f.run()
check("no commit with finished checks: since_green.sha is null", rc == 0 and s and s["since_green"] == {"sha": None},
      (rc, s and s.get("since_green"), err))
f = Fake()
f.put(f"repos/{REPO}/pulls/7/commits?per_page=100", [{"sha": HEAD, "parents": [{"sha": "x"}], "commit": {"message": "x"}}])
rc, s, err = f.run()
check("a reviewed commit gone from history (force-push): commits is null",
      rc == 0 and s and s["since_review"][0] == {"reviewer": "Copilot", "review_sha": "h1", "commits": None},
      (rc, s and s.get("since_review"), err))
f = Fake()
os.remove(os.path.join(f.dir, key(f"repos/{REPO}/pulls/7/commits?per_page=100") + ".json"))
rc, s, err = f.run()
check("history unreadable: the rest still prints, both null, stderr says why",
      rc == 0 and s and s["since_green"] is None and s["since_review"] is None and "history unavailable" in err,
      (rc, err))

print("pr_state.py: a stacked PR's base PR")
BASE_Q = f"repos/{REPO}/pulls?head=acme:feature/base&state=all&sort=created&direction=desc&per_page=5"


def stacked(base_states):
    """A Fake whose PR targets feature/base; base_states[i] is the base PR on poll i+1 (the last one repeats)."""
    f = Fake()
    pr = json.load(open(os.path.join(f.dir, key(f"repos/{REPO}/pulls/7") + ".json")))
    f.put(f"repos/{REPO}/pulls/7", {**pr, "base": {"ref": "feature/base", "repo": {"default_branch": "main"}}})
    for i, (state, merged_at) in enumerate(base_states, 1):
        b = [{"number": 6, "state": state, "merged_at": merged_at, "merge_commit_sha": "sq6" if merged_at else "tmp6",
              "head": {"sha": "b6"}}]
        f.put(BASE_Q, b, None if i == len(base_states) else i)
    return f, pr


f, pr = stacked([("open", None)])
rc, s, err = f.run()
check("base_pr: the PR whose head is this PR's base, with what a restack needs",
      rc == 0 and s and s["base_pr"] == {"number": 6, "state": "open", "merged": False, "merge_commit_sha": "tmp6",
                                         "head_sha": "b6"}, (rc, s and s.get("base_pr"), err))
f = Fake()
rc, s, err = f.run()
check("base_pr is null when the base is the default branch, with no lookup",
      rc == 0 and s and s["base_pr"] is None and not os.path.exists(os.path.join(f.dir, "." + key(BASE_Q))), (rc, err))
f, pr = stacked([])
f.put(BASE_Q, [])
rc, s, err = f.run()
check("base_pr is null when no PR heads the base branch", rc == 0 and s and s["base_pr"] is None, (rc, err))
f, pr = stacked([("open", None), ("closed", "2026-12-04T10:00:00Z")])
rc, s, err = f.run("--wait-until", "conflict", "--interval", "0")
check("conflict: ends when the base PR merges",
      rc == 0 and s and s["base_pr"]["merged"] is True and s["base_pr"]["merge_commit_sha"] == "sq6", (rc, err))
f, pr = stacked([("open", None)])
rc, s, err = f.run("--wait-until", "conflict", "--interval", "0", "--timeout", "0")
check("  ...an open base PR keeps waiting", rc == 3, (rc, err))
f, pr = stacked([("open", None)])
f.put(f"repos/{REPO}/pulls/7", {**pr, "base": {"ref": "main", "repo": {"default_branch": "main"}}}, n=2)
rc, s, err = f.run("--wait-until", "conflict", "--interval", "0")
check("  ...and when GitHub retargets the PR, which hides the base PR",
      rc == 0 and s and s["base_ref"] == "main" and s["base_pr"] is None, (rc, err))

print("pr_state.py: errors")
f = Fake()
os.remove(os.path.join(f.dir, key(f"repos/{REPO}/pulls/7") + ".json"))
rc, s, err = f.run()
check("gh can't answer at the start: exit 1", rc == 1 and "pr_state:" in err, (rc, err))
f = Fake()
f.checks(pending=True, n=1)
os.rename(os.path.join(f.dir, key(f"repos/{REPO}/pulls/7") + ".json"),
          os.path.join(f.dir, key(f"repos/{REPO}/pulls/7") + ".1.json"))
f.put(f"repos/{REPO}/commits/{HEAD}/check-runs?per_page=100", {"check_runs": []}, n=3)
rc, s, err = f.run("--wait-until", "checks-done", "--interval", "0.05", "--timeout", "0.3")
check("a failed poll later is retried, not fatal", rc == 3 and s is not None and "retrying" in err, (rc, err))
f = Fake()
f.checks(none=True)
f.put(f"repos/{REPO}/commits/{HEAD}/status?per_page=100", {"statuses": []})
os.rename(os.path.join(f.dir, key(f"repos/{REPO}/pulls/7") + ".json"),
          os.path.join(f.dir, key(f"repos/{REPO}/pulls/7") + ".1.json"))
rc, s, err = f.run("--wait-until", "checks-done", "--interval", "0.05", "--grace", "0.1", "--timeout", "0.4")
check("grace never passes on a stale snapshot while polls fail", rc == 3, (rc, err))


print("pr_state.py: the repo from origin")


def run_without_repo(f, origin_url, script=STATE):
    """Run pr_state with no --repo, in a fixture repo whose origin is origin_url; returns (rc, state, stderr)."""
    with tempfile.TemporaryDirectory() as d:
        subprocess.run(["git", "init", "-q", d], check=True)
        if origin_url:
            subprocess.run(["git", "-C", d, "remote", "add", "origin", origin_url], check=True)
        env = {**os.environ, "FAKE_GH": f.dir, "PATH": f.bin + os.pathsep + os.environ["PATH"]}
        r = subprocess.run([sys.executable, "-I", script, "--pr", "7"], capture_output=True, text=True, env=env,
                           cwd=d, timeout=30)
    try:
        out = json.loads(r.stdout) if r.stdout.strip() else None
    except ValueError:
        out = None
    return r.returncode, out, r.stderr


for url in (f"git@github.com-work:{REPO}.git", f"ssh://git@ssh.github.com:443/{REPO}.git",
            f"http://local_proxy@127.0.0.1:41923/git/{REPO}", f"https://github.com/{REPO}"):
    rc, s, err = run_without_repo(Fake(), url)
    check(f"origin {url.split('@')[-1]}: owner/repo found", rc == 0 and s and s["head_sha"] == HEAD, (rc, err))
for url in (f"https://gitlab.com/{REPO}.git", f"https://attacker.example/{REPO}.git"):
    rc, s, err = run_without_repo(Fake(), url)
    check(f"origin {url}: not a GitHub remote, asks for --repo",
          rc != 0 and "origin is not a GitHub remote; pass --repo OWNER/REPO" in err, (rc, err))
rc, s, err = run_without_repo(Fake(), None)
check("no origin remote: says so, asks for --repo",
      rc != 0 and "no origin remote here" in err and "pass --repo OWNER/REPO" in err, (rc, err))
with tempfile.TemporaryDirectory() as lone:
    os.makedirs(os.path.join(lone, "scripts"))
    shutil.copy(STATE, os.path.join(lone, "scripts", "pr_state.py"))
    rc, s, err = run_without_repo(Fake(), f"https://github.com/{REPO}", os.path.join(lone, "scripts", "pr_state.py"))
    check("no origin.py beside the plugin root: says where it looked, asks for --repo",
          rc != 0 and "origin.py unavailable at" in err and "pass --repo OWNER/REPO" in err, (rc, err))


print("ship_pr_hook.py")


def hook(event, env_extra=None, raw=None):
    env = {k: v for k, v in os.environ.items() if k != "PERSONAL_SHIP_PR"}
    env.update(env_extra or {})
    r = subprocess.run([sys.executable, "-I", HOOK], input=raw if raw is not None else json.dumps(event),
                       capture_output=True, text=True, env=env)
    if r.returncode != 0:
        return f"exit {r.returncode}"
    if not r.stdout.strip():
        return None
    out = json.loads(r.stdout)["hookSpecificOutput"]
    return out["additionalContext"] if out.get("hookEventName") == "PostToolUse" else "wrong event"


def bash(command, stdout=None, stderr=""):
    event = {"tool_name": "Bash", "tool_input": {"command": command}}
    if stdout is not None:
        event["tool_response"] = {"stdout": stdout, "stderr": stderr, "interrupted": False}
    return event


def fires(name, got, want):
    check(name, (got is not None and "personal-ship-pr" in got) == want and not str(got).startswith(("exit", "wrong")),
          repr(got))


fires("MCP create_pull_request", hook({"tool_name": "mcp__github__create_pull_request", "tool_input": {}}), True)
fires("gh pr create --draft", hook(bash("gh pr create --draft -t x -F body.md")), True)
fires("after cd &&", hook(bash("cd repo && gh pr create --fill")), True)
fires("gh pr create --web: no PR yet", hook(bash("gh pr create --web")), False)
fires("gh api POST pulls", hook(bash("gh api -X POST repos/a/b/pulls -f title=x -f head=y -f base=main")), True)
fires("gh api with fields, no method", hook(bash("gh api repos/a/b/pulls -f title=x")), True)
fires("gh api GET pulls", hook(bash("gh api repos/a/b/pulls")), False)
fires("gh api -X GET with fields", hook(bash("gh api -X GET repos/a/b/pulls -f state=open")), False)
fires("gh api PATCH a PR", hook(bash("gh api -X PATCH repos/a/b/pulls/3 -f draft=false")), False)
fires("gh pr list", hook(bash("gh pr list")), False)
fires("gh pr create --dry-run", hook(bash("gh pr create --dry-run -t x -b y")), False)
fires("gh pr create that printed the PR URL",
      hook(bash("gh pr create -t x -F b.md", "https://github.com/a/b/pull/12\n")), True)
fires("gh api that returned the PR", hook(bash("gh api -X POST repos/a/b/pulls -f title=x",
                                                 '{"html_url": "https://github.com/a/b/pull/12"}')), True)
fires("gh pr create that failed (no URL, error on stderr)",
      hook(bash("gh pr create -t x -F b.md", "", "pull request create failed: GraphQL: No commits")), False)
fires("gh api that failed (HTTP 422)",
      hook(bash("gh api -X POST repos/a/b/pulls -f title=x", "", "gh: Validation Failed (HTTP 422)")), False)
fires("gh api --jq .number: no URL, no error", hook(bash("gh api -X POST repos/a/b/pulls -f title=x --jq .number",
                                                           "12\n")), True)
fires("gh pr create with stdout redirected: progress on stderr only",
      hook(bash("gh pr create -t x -F b.md > /dev/null", "", "Creating pull request for x into main in a/b")), True)
fires("MCP call flagged as an error", hook({"tool_name": "mcp__github__create_pull_request",
                                            "tool_response": {"isError": True}}), False)
fires("gh pr create --help", hook(bash("gh pr create --help")), False)
fires("gh api ... pulls -h", hook(bash("gh api -X POST repos/a/b/pulls -h")), False)
fires("--dry-run on a continued line", hook(bash("gh pr create --body-file pr.md \\\n  --dry-run")), False)
fires("--web on a continued line", hook(bash("gh pr create -t x \\\n  --web")), False)
fires("a continued gh pr create still counts", hook(bash("gh pr create --draft \\\n  -t x -F b.md")), True)
ctx = hook({"tool_name": "mcp__github__create_pull_request"}) or ""
check("context asks to confirm a new PR exists first", "First confirm it did" in ctx, ctx)
fires("heredoc mentioning gh pr create", hook(bash("cat > n.md <<'EOF'\ngh pr create --fill\nEOF")), False)
# Quote-aware: the same cases as the PR body guard's tests (#109 and r2.f2), for the fire/quiet side.
fires("title with a ; before --web: no PR yet", hook(bash('gh pr create --title "a; b" --web')), False)
fires("title with a ; before --dry-run: no PR yet", hook(bash("gh pr create --title 'a; b' --dry-run")), False)
fires("title with | and & before --draft: still a PR", hook(bash("gh pr create --title 'a | b & c' --draft")), True)
fires("gh api, quoted ; in a field, pulls path after: a PR",
      hook(bash('gh api -f title="x; y" -f body=z repos/o/r/pulls')), True)
fires("gh api, quoted ; before -X GET: not a PR",
      hook(bash("gh api -f title='x; y' -X GET repos/o/r/pulls")), False)
fires("gh api, quoted ; before -h: help only",
      hook(bash("gh api -X POST -f title='x; y' repos/o/r/pulls -h")), False)
fires("multi-line quoted title before --web", hook(bash("gh pr create --title 'a\nb' --web")), False)
fires("redirect before --web", hook(bash("gh pr create -t x 2>&1 --web")), False)
fires("--web in a later command isn't this one's", hook(bash("gh pr create -t x; echo --web")), True)
fires("--web after a comment isn't this one's", hook(bash("gh pr create -t x  # don't\necho --web")), True)
fires("url=$( ) with a ; before --web", hook(bash("url=$(gh pr create -t `printf a; printf b` --web)")), False)
fires("url=$( ) with a ; before --draft", hook(bash("url=$(cd repo; gh pr create --draft)")), True)
fires("CRLF continuation before --web", hook(bash("gh pr create -t x \\\r\n  --web")), False)
for name, cmd in [
    ("grep with \\| alternation", 'grep -rn "gh api\\|gh pr create" plugins/'),
    ("rg with a group", 'rg -n "(gh pr create|gh api)" .'),
    ("commit message with a ;", 'git commit -m "Guard PR bodies; gh pr create needs a review guide"'),
    ("commit message line starting with it", 'git commit -m "Guard\n\ngh pr create --fill needs a guide"'),
    ("commit message heredoc", "git commit -m \"$(cat <<'EOF'\nGuard\n\ngh pr create --fill\nEOF\n)\""),
    ("echo with a &", 'echo "a & gh api repos/o/r/pulls -f title=x"'),
]:
    fires(name + " is not a run", hook(bash(cmd)), False)
fires("env prefix with a quoted value holding a space", hook(bash('GH_TOKEN="a b" gh pr create --draft')), True)
fires("ANSI-C string with an escaped quote, then a real call", hook(bash("echo $'it\\'s'; gh pr create --draft")), True)
fires("env prefix with a $( ) value", hook(bash("GH_TOKEN=$(gh auth token) gh pr create --draft")), True)
fires("env prefix with a $( ) value, --web", hook(bash("GH_TOKEN=$(gh auth token) gh pr create --web")), False)
fires("quoted <<EOF is not a heredoc", hook(bash("printf '%s\\n' '<<EOF'\ngh pr create --draft")), True)
fires("<<EOF in a comment is not a heredoc", hook(bash("echo hi # <<EOF\ngh pr create --draft")), True)
fires("a real call after a heredoc's terminator", hook(bash("cat <<'EOF'\nnotes\nEOF\ngh pr create --draft")), True)
fires("$( ) inside an arithmetic expansion", hook(bash("value=$(( $(gh pr create --draft) + 1 ))")), True)
fires("ANSI-C string with a $ before a quoted separator, --web", hook(bash("gh pr create --title $'a$; b' --web")), False)
fires("quoted non-identifier heredoc delimiter: body isn't a run", hook(bash("cat <<'EOF-1'\ngh pr create --draft\nEOF-1")), False)
fires("...and the call after it is", hook(bash("cat <<'EOF-1'\nnotes\nEOF-1\ngh pr create --draft")), True)
fires("numeric heredoc delimiter: body isn't a run", hook(bash("cat <<1\ngh pr create --draft\n1")), False)
fires("escaped heredoc delimiter: body isn't a run", hook(bash("cat <<\\EOF\ngh pr create --draft\nEOF")), False)
fires("concatenated-quote delimiter: the call after the terminator",
      hook(bash("cat <<'EOF'-1\nnotes\nEOF-1\ngh pr create --draft")), True)
fires("nested subshells ((cd repo; gh pr create) && ...): the call is seen",
      hook(bash("((cd repo; gh pr create --draft) && echo ok)")), True)
fires("heredoc delimiter followed by a subshell close: body isn't a run",
      hook(bash("( cat <<EOF)\ngh pr create --draft\nEOF")), False)
fires("backslash-newline inside a double-quoted delimiter is joined",
      hook(bash('cat <<"E\\\nF"\ngh pr create --draft\nEF')), False)
fires("(( 1<<2 )) is arithmetic: the call after it", hook(bash("(( x = 1<<2 ))\ngh pr create --draft")), True)
fires("<<- with a tab-indented terminator", hook(bash("cat <<-EOF\n\tgh pr create --draft\n\tEOF")), False)
fires("here-string before a real call", hook(bash('cat <<< "hi"\ngh pr create --draft')), True)
fires("a real gh pr create after a quoted mention", hook(bash('echo "gh pr create --fill"; gh pr create --fill')), True)
fires("a real gh pr create inside double quotes' $( )", hook(bash('echo "opened $(gh pr create --draft)"')), True)
fires("--web with a quoted body that mentions the commands: no PR yet",
      hook(bash("gh pr create --web -t x -b 'Run\ngh pr create --fill\ngh api repos/o/r/pulls -f title=x'")), False)
fires("a real gh pr create whose body mentions the commands: one PR",
      hook(bash("gh pr create -t x -b 'Run\ngh pr create --dry-run\ngh api -X GET repos/o/r/pulls -f a=b'")), True)
with tempfile.TemporaryDirectory() as d:
    deep = os.path.join(d, "a", "b", "c")
    os.makedirs(deep)
    lone = os.path.join(deep, "ship_pr_hook.py")
    shutil.copy(HOOK, lone)
    r = subprocess.run([sys.executable, "-I", lone], input=json.dumps(bash("gh pr create --fill")),
                       capture_output=True, text=True)
    check("a copy with no pr_create.py above it fails open", r.returncode == 0 and not r.stdout.strip(),
          (r.returncode, r.stdout, r.stderr))
fires("other MCP tool", hook({"tool_name": "mcp__github__update_pull_request", "tool_input": {}}), False)
fires("PERSONAL_SHIP_PR=0 turns it off", hook({"tool_name": "mcp__github__create_pull_request"},
                                               {"PERSONAL_SHIP_PR": "0"}), False)
fires("not JSON: fails open", hook(None, raw="nope"), False)
ctx = hook({"tool_name": "mcp__github__create_pull_request"}) or ""
check("context says not to merge and how to skip review", "Never merge" in ctx and "Skipping /code-review" in ctx, ctx)

try:
    entries = json.load(open(HOOKS_FILE))["hooks"]["PostToolUse"]
    mine = [e for e in entries if any("personal-ship-pr/scripts/ship_pr_hook.py" in h["command"] for h in e["hooks"])]
    m = re.compile(mine[0]["matcher"])
    ok = (len(mine) == 1 and m.fullmatch("Bash") and m.fullmatch("mcp__github__create_pull_request")
          and not m.fullmatch("Read") and "exit 2" not in mine[0]["hooks"][0]["command"])
    check("claude-hooks.json registers the hook on PostToolUse, failing open", bool(ok), mine)
except (KeyError, IndexError, OSError, ValueError) as e:
    check("claude-hooks.json registers the hook on PostToolUse, failing open", False, e)

if failures:
    print(f"{failures} ship-pr test(s) failed", file=sys.stderr)
    sys.exit(1)
print("all ship-pr tests passed")
