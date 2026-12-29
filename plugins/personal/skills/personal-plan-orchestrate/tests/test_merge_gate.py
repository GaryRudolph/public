#!/usr/bin/env python3
"""Tests for merge_gate.py with a fake `gh api`. Usage: test_merge_gate.py [<scripts-dir>]
(the scripts directory defaults to ../scripts next to this file)."""

import base64
import contextlib
import difflib
import io
import json
import os
import random
import re
import stat
import subprocess
import sys
import tempfile
import urllib.parse
from pathlib import Path

scripts = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent / "scripts").resolve()
sys.path.insert(0, str(scripts))
import merge_gate as mg

REPO, PR, HEAD, ME = "o/r", 12, "a" * 40, "claude-bot"
GOOD_BODY = "Today x.\n\n## Review guide\n\nReview tier: [check], because one function.\nBlast radius: none.\n\nAssisted-by: Claude Code\n"


class Fake:
    """Canned GitHub. `data` overrides the defaults per endpoint; `fail` names endpoints that raise;
    PUT calls are recorded in `puts`. Fake errors are recorded, never asserted, so the gate can't swallow them."""

    def __init__(self, **over):
        self.pr = {"state": "open", "merged": False, "draft": False, "title": "Add the thing", "body": GOOD_BODY,
                   "user": {"login": ME}, "base": {"ref": "main"}, "head": {"sha": HEAD, "ref": "feature/x"},
                   "mergeable": True, "mergeable_state": "clean", "requested_reviewers": [], "requested_teams": []}
        self.files = over.pop("files", [{"filename": "src/app.py", "status": "modified"}])
        self.pr["changed_files"] = len(self.files)
        self.pr.update(over.pop("pr", {}))
        self.runs = over.pop("runs", [{"name": "test", "status": "completed", "conclusion": "success"}])
        self.statuses = over.pop("statuses", [])
        self.reviews = over.pop("reviews", [])
        self.comments = over.pop("comments", [])
        self.timeline = over.pop("timeline", [])
        self.agents = over.pop("agents", {"main": "# Rules\n\nMerge deploys: dev\n"})
        self.heads = over.pop("heads", {})  # path -> its text at the PR head, for the strict files the carve-out reads
        self.default = over.pop("default", "main")
        self.identity = over.pop("identity", ME)
        self.fail = over.pop("fail", ())
        self.merge = over.pop("merge", {"sha": "b" * 40, "merged": True, "message": "Pull Request successfully merged"})
        self.stacks = over.pop("stacks", None)  # what GET repos/o/r/stacks?pull_request=N lists; None is a repo without the endpoint (404)
        self.async_merge = over.pop("async_merge", [])  # the PUT merge-async answer, then each GET merge-async/{uuid} answer; an Exception raises
        assert not over, over
        self.calls, self.puts, self.paths = [], [], []

    def next_async(self):
        answer = self.async_merge.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer

    def page(self, items, query, key=None):
        q = urllib.parse.parse_qs(query)
        per, n = int(q["per_page"][0]), int(q["page"][0])
        chunk = items[(n - 1) * per: n * per]
        return {key: chunk, "total_count": len(items)} if key else chunk

    def __call__(self, path, method="GET", fields=None):
        self.calls.append((method, path))
        url = urllib.parse.urlsplit(path)
        route = url.path
        base = f"repos/{REPO}"
        if any(f in route for f in self.fail):
            raise mg.ApiError(f"boom on {route}", 500)
        if method == "PUT" and route.endswith("/merge-async"):
            self.puts.append((route, dict(fields or {})))
            return self.next_async()
        if route.startswith(f"{base}/pulls/{PR}/merge-async/"):
            self.paths.append(path)
            return self.next_async()
        if route == f"{base}/stacks" and self.stacks is not None:
            self.paths.append(path)
            return self.stacks
        if method == "PUT":
            self.puts.append((route, dict(fields or {})))
            if isinstance(self.merge, Exception):
                raise self.merge
            return self.merge
        self.paths.append(path)
        if route == "user":
            return {"login": self.identity}
        if route == base:
            return {"default_branch": self.default}
        if route == f"{base}/pulls/{PR}":
            return self.pr
        if route == f"{base}/pulls/{PR}/files":
            return self.page(self.files, url.query)
        if route == f"{base}/commits/{self.pr['head']['sha']}/check-runs":
            return self.page(self.runs, url.query, "check_runs")
        if route == f"{base}/commits/{self.pr['head']['sha']}/status":
            return self.page(self.statuses, url.query, "statuses")
        if route == f"{base}/pulls/{PR}/reviews":
            return self.page(self.reviews, url.query)
        if route == f"{base}/pulls/{PR}/comments":
            return self.page(self.comments, url.query)
        if route == f"{base}/issues/{PR}/timeline":
            return self.page(self.timeline, url.query)
        if route.startswith(f"{base}/contents/"):
            name = urllib.parse.unquote(route[len(f"{base}/contents/"):])
            ref = urllib.parse.parse_qs(url.query).get("ref", [""])[0]
            texts = self.agents if name == "AGENTS.md" else {self.pr["head"]["sha"]: self.heads[name]} if name in self.heads else {}
            if ref not in texts:
                raise mg.ApiError("HTTP 404: Not Found", 404)
            text = texts[ref]
            return {"encoding": "base64", "content": base64.b64encode(text.encode()).decode()}
        raise mg.ApiError(f"fake has no route {route}", 404)


def verdict(**over):
    fake = Fake(**over)
    return mg.gate(REPO, PR, fake), fake


def reasons(v):
    return [r["reason"] for r in v["refusals"]]


def only(v, reason):
    assert reasons(v) == [reason], v["refusals"]
    return v["refusals"][0]


def cli(fake, *extra):
    """main() with the fake: (exit code, parsed stdout)."""
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        rc = mg.main(["--repo", REPO, "--pr", str(PR), *extra], api=fake)
    return rc, json.loads(out.getvalue())


tests = []


def test(fn):
    tests.append(fn)
    return fn


def review(rid, login, state, commit=HEAD, at="2026-12-01T10:00:00Z"):
    return {"id": rid, "user": {"login": login}, "state": state, "commit_id": commit, "submitted_at": at}


def comment(cid, login, reply_to=None, path="src/app.py", line=3):
    return {"id": cid, "in_reply_to_id": reply_to, "user": {"login": login}, "path": path, "line": line}


# --- the clearing PR and the output ----------------------------------------------------------------

@test
def a_clean_pr_clears():
    v, fake = verdict()
    assert v["clears"] is True and v["refusals"] == [], v
    assert (v["repo"], v["pr"], v["head_sha"], v["base"], v["identity"]) == (REPO, PR, HEAD, "main", ME), v
    assert (v["tier"], v["risk_tags"], v["merge_deploys"]) == ("[check]", [], "dev"), v
    assert (v["merge_prose"], v["carved_out"]) == (None, []), v
    assert not fake.puts


@test
def cli_exit_codes_and_json():
    rc, out = cli(Fake())
    assert rc == 0 and out["clears"] is True and "merged" not in out, (rc, out)
    rc, out = cli(Fake(pr={"draft": True}))
    assert rc == 1 and reasons(out) == ["draft"], (rc, out)
    rc, out = cli(Fake(fail=["/pulls/12/files"]))
    assert rc == 2 and reasons(out) == ["error"], (rc, out)


@test
def floor_flag_prints_one_table():
    r = subprocess.run([sys.executable, "-I", str(scripts / "merge_gate.py"), "--floor"], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    table = json.loads(r.stdout)["floor"]
    assert [row["floor"] for row in table] == [name for name, _, _ in mg.FLOOR], table
    by = {row["floor"]: row for row in table}
    assert by["migrations"]["class"] == "one-way" and by["ci"]["class"] == "owner", by
    assert "oauth" in by["auth"]["words"] and ".github/**" in by["ci"]["patterns"], by
    carve = json.loads(r.stdout)["prose_carve_out"]
    assert carve["opt_in"] == "Merge prose rules: yes" and carve["lifts"] == ["agent-rules", "auth"], carve
    assert carve["markdown"] == [".md", ".mdc"] and carve["strict_frontmatter"] == ["SKILL.md", "*.mdc"], carve
    assert set(carve["lifted_patterns"]) <= set(by["agent-rules"]["patterns"]), carve
    assert "AGENTS.md" not in carve["lifted_patterns"] and ".claude/**" not in carve["lifted_patterns"], carve
    assert {"scripts", "hooks", "tests", "fixtures", "allowlists", "claude-agents", "workflows", "templates"} <= set(carve["never_under"]), carve
    assert carve["never_files"] == ["plan-models.md"] and "adapters" not in carve["never_under"], carve


@test
def usage_errors_exit_2_and_never_read_github():
    fake = Fake()
    for argv in (["--pr", "3"], ["--repo", "o/r"], ["--repo", "no-slash", "--pr", "1"], ["--floor", "--pr", "1"]):
        try:
            with contextlib.redirect_stderr(io.StringIO()):
                mg.main(argv, api=fake)
        except SystemExit as e:
            assert e.code == 2, (argv, e.code)
        else:
            raise AssertionError(f"{argv} was accepted")
    assert not fake.calls


# --- one test per reason -----------------------------------------------------------------------------

STACKED = {"base": {"ref": "main", "sha": "c" * 40}, "size": 3, "position": 2, "number": 7}  # the `stack` object a stacked PR carries


@test
def a_layer_above_the_bottom_of_a_native_stack_refuses_with_base():
    # A PR in a native stack whose base isn't the default branch: merging a layer merges every layer below it,
    # so the gate declines with `base` and the root's merge stays one PR (the standards' "Stacked PRs").
    for over in ({"pr": {"base": {"ref": "feature/lower"}, "stack": STACKED}},
                 {"pr": {"base": {"ref": "feature/lower"}},
                  "stacks": [{"number": 7, "open": True, "pull_requests": [{"number": PR - 1}, {"number": PR}]}]}):
        r = only(verdict(**over)[0], "base")
        assert r["class"] == "not-ready" and "feature/lower" in r["detail"], r
        fake = Fake(**over)
        rc, out = cli(fake, "--merge")
        assert rc == 1 and out["clears"] is False and out["merged"] is False and reasons(out) == ["base"], (rc, out)
        assert fake.puts == [] and not any(m != "GET" for m, _ in fake.calls), fake.calls  # neither merge endpoint is called


@test
def not_open_closed_and_merged():
    for pr in ({"state": "closed"}, {"state": "closed", "merged": True}):
        r = only(verdict(pr=pr)[0], "not_open")
        assert r["class"] == "not-ready", r


@test
def draft():
    r = only(verdict(pr={"draft": True})[0], "draft")
    assert r["class"] == "not-ready", r


@test
def base_is_not_the_default_branch():
    r = only(verdict(pr={"base": {"ref": "feature/lower"}})[0], "base")
    assert r["class"] == "not-ready", r
    only(verdict(default="trunk", agents={"trunk": "Merge deploys: dev\n"})[0], "base")  # the default branch is read, `main` isn't assumed


@test
def conflict_dirty_behind_unknown_blocked():
    for pr in ({"mergeable": False, "mergeable_state": "dirty"}, {"mergeable_state": "behind"},
               {"mergeable": None, "mergeable_state": "unknown"}, {"mergeable": None, "mergeable_state": None},
               {"mergeable_state": "blocked"}):
        r = only(verdict(pr=pr)[0], "conflict")
        assert r["class"] == "not-ready", r
    assert verdict(pr={"mergeable_state": "unstable"})[0]["clears"] is True  # failing checks are the ci reason's


@test
def ci_pending_failed_cancelled_none_and_statuses():
    bad = [[{"name": "test", "status": "in_progress", "conclusion": None}],
           [{"name": "test", "status": "queued", "conclusion": None}],
           [{"name": "test", "status": "completed", "conclusion": "failure"}],
           [{"name": "test", "status": "completed", "conclusion": "cancelled"}],
           [{"name": "test", "status": "completed", "conclusion": "timed_out"}],
           [{"name": "test", "status": "completed", "conclusion": "action_required"}],
           []]
    for runs in bad:
        r = only(verdict(runs=runs)[0], "ci")
        assert r["class"] == "not-ready", r
    assert "no check" in only(verdict(runs=[])[0], "ci")["detail"]
    assert "lint is pending" in only(verdict(statuses=[{"context": "lint", "state": "pending"}])[0], "ci")["detail"]
    only(verdict(statuses=[{"context": "lint", "state": "failure"}])[0], "ci")
    only(verdict(statuses=[{"context": "lint", "state": "error"}])[0], "ci")
    ok = [{"name": "a", "status": "completed", "conclusion": "success"},
          {"name": "b", "status": "completed", "conclusion": "skipped"},
          {"name": "c", "status": "completed", "conclusion": "neutral"}]
    assert verdict(runs=ok, statuses=[{"context": "lint", "state": "success"}])[0]["clears"] is True
    # a status alone counts as "a check ran"
    assert verdict(runs=[], statuses=[{"context": "lint", "state": "success"}])[0]["clears"] is True


@test
def threads_unanswered_versus_answered_by_the_identity():
    r = only(verdict(comments=[comment(1, "reviewer")])[0], "threads")
    assert r["class"] == "not-ready" and "src/app.py:3" in r["detail"], r
    only(verdict(comments=[comment(1, ME), comment(2, "reviewer", reply_to=1)])[0], "threads")
    assert verdict(comments=[comment(1, "reviewer"), comment(2, ME, reply_to=1)])[0]["clears"] is True
    assert verdict(comments=[comment(1, "reviewer"), comment(2, ME, reply_to=1),
                             comment(3, "reviewer", path="b.py")])[0]["refusals"][0]["detail"].startswith("1 thread")


@test
def review_pending_users_teams_and_copilot_timeline():
    r = only(verdict(pr={"requested_reviewers": [{"login": "alice"}]})[0], "review_pending")
    assert r["class"] == "not-ready" and "alice" in r["detail"], r
    only(verdict(pr={"requested_teams": [{"slug": "core"}]})[0], "review_pending")
    asked = {"event": "review_requested", "requested_reviewer": {"login": "Copilot"}, "created_at": "2026-12-01T09:00:00Z"}
    # Copilot left requested_reviewers but has not reviewed yet
    only(verdict(timeline=[asked])[0], "review_pending")
    # its bot login reviewed another commit: not on the head
    only(verdict(timeline=[asked], reviews=[review(1, "copilot-pull-request-reviewer[bot]", "COMMENTED", commit="c" * 40)])[0],
         "review_pending")
    # a review on the head after the request answers it
    ok = verdict(timeline=[asked], reviews=[review(1, "copilot-pull-request-reviewer[bot]", "COMMENTED")])[0]
    assert ok["clears"] is True, ok["refusals"]
    # a review on the head from before the request does not
    only(verdict(timeline=[asked], reviews=[review(1, "copilot-pull-request-reviewer[bot]", "COMMENTED",
                                                   at="2026-12-01T08:00:00Z")])[0], "review_pending")
    # a person whose login merely starts with the requested one does not answer for them
    only(verdict(pr={"requested_reviewers": [{"login": "alice"}]}, reviews=[review(1, "alice-bob", "COMMENTED")])[0],
         "review_pending")
    # a pending (unsubmitted) review does not answer, a removed request is not pending
    only(verdict(pr={"requested_reviewers": [{"login": "alice"}]}, reviews=[review(1, "alice", "PENDING")])[0],
         "review_pending")
    gone = {"event": "review_request_removed", "requested_reviewer": {"login": "Copilot"}, "created_at": "2026-12-01T09:30:00Z"}
    assert verdict(timeline=[asked, gone])[0]["clears"] is True
    # a lookalike login is not the requested reviewer
    only(verdict(timeline=[{**asked, "requested_reviewer": {"login": "bob"}}],
                 reviews=[review(1, "bobby", "COMMENTED")])[0], "review_pending")


@test
def changes_requested_latest_review_decides():
    r = only(verdict(reviews=[review(1, "alice", "CHANGES_REQUESTED")])[0], "changes_requested")
    assert r["class"] == "owner" and "alice" in r["detail"], r
    only(verdict(reviews=[review(1, "alice", "CHANGES_REQUESTED"), review(2, "alice", "COMMENTED")])[0], "changes_requested")
    assert verdict(reviews=[review(1, "alice", "CHANGES_REQUESTED"), review(2, "alice", "APPROVED")])[0]["clears"] is True
    assert verdict(reviews=[review(1, "alice", "CHANGES_REQUESTED"), review(2, "alice", "DISMISSED")])[0]["clears"] is True
    only(verdict(reviews=[review(1, "alice", "APPROVED"), review(2, "bob", "CHANGES_REQUESTED")])[0], "changes_requested")


@test
def author_is_not_the_identity():
    r = only(verdict(pr={"user": {"login": "someone-else"}})[0], "author")
    assert r["class"] == "owner", r
    assert verdict(pr={"user": {"login": "Claude-Bot"}})[0]["clears"] is True  # logins compare case-insensitively


@test
def tier_missing_study_ambiguous_or_unknown():
    for body in ("no guide here", "Review tier: because I said so", "Review tier: [study], because", "Review tier: [study] [security]",
                 "Review tier: [check] [study]", "Review tier: [bogus]", "Review tier: [check]\nReview tier: [skim]", "", None):
        v = verdict(pr={"body": body})[0]
        assert "tier" in reasons(v), (body, v["refusals"])
        assert next(r for r in v["refusals"] if r["reason"] == "tier")["class"] == "owner"
    assert verdict(pr={"body": "Review tier: [study], because x"})[0]["tier"] == "[study]"
    for tier in ("skim", "skip", "check"):
        assert verdict(pr={"body": f"Review tier: [{tier}], because x"})[0]["clears"] is True, tier
    # tier text is read only from the leading tags: a tag in the reason is prose
    assert verdict(pr={"body": "Review tier: [check], because the old [study] area is gone"})[0]["clears"] is True


@test
def risk_tag_on_the_tier_line():
    for line in ("Review tier: [check] [security]", "Review tier: [skim] [hotspot], because x", "Review tier: [skim] [made-up-tag]"):
        r = only(verdict(pr={"body": line})[0], "risk_tag")
        assert r["class"] == "owner", r
    v = verdict(pr={"body": "Review tier: [check] [pii] [financial]"})[0]
    assert v["risk_tags"] == ["[pii]", "[financial]"], v
    v = verdict(pr={"body": "Review tier: [study] [security]"})[0]
    assert reasons(v) == ["tier", "risk_tag"], v["refusals"]


def tier_of(body):
    return mg.parse_tier(body)


@test
def a_risk_tag_anywhere_on_the_tier_line_refuses():
    for tag in mg.RISK_TAGS:
        for line in (f"Review tier: [check], because x [{tag}].", f"Review tier: [skim] `[{tag}]`", f"Review tier: [skip] see [{tag}]",
                     f"Review tier: [check] [{tag}]", f"Review tier: [check], x [pii]; y [{tag}]"):
            v = verdict(pr={"body": line})[0]
            assert "risk_tag" in reasons(v) and f"[{tag}]" in v["risk_tags"], (line, v["refusals"])
            assert next(r for r in v["refusals"] if r["reason"] == "risk_tag")["class"] == "owner"
    # the exact form the review found: it used to clear
    only(verdict(pr={"body": "Review tier: [check], because x [security]."})[0], "risk_tag")
    # tags unite across lines and across the leading run and the rest of the line
    assert tier_of("Review tier: [check] [pii], x [security]\nReview tier: [check] [hotspot]") == (
        "check", ["pii", "security", "hotspot"], None)
    assert tier_of("Review tier: [check], x [security] again [security]")[1] == ["security"]


@test
def risk_tags_match_without_regard_to_case_or_inner_spaces():
    for line in ("Review tier: [check], x [SECURITY]", "Review tier: [check], x [Security]", "Review tier: [check], x [ security ]",
                 "Review tier: [check] [Hotspot]", "Review tier: [check] [PII] [Financial]"):
        only(verdict(pr={"body": line})[0], "risk_tag")
    assert tier_of("Review tier: [Check], x [SECURITY]") == ("check", ["security"], None)
    assert tier_of("Review tier: [STUDY]")[0] == "study"


@test
def a_bracket_that_is_not_a_known_risk_tag_later_on_the_line_is_prose():
    # only the leading run counts every tag (an unknown one there refuses, see risk_tag_on_the_tier_line);
    # later on the line only the known risk tags count
    for line in ("Review tier: [check], see [1] and [the plan] and [made-up]", "Review tier: [check], the [link](http://x) is fine"):
        assert verdict(pr={"body": line})[0]["clears"] is True, line
    # a markdown link whose text is a risk tag counts: the gate can't tell it from a tag, so it refuses
    only(verdict(pr={"body": "Review tier: [check], see [security](https://x)"})[0], "risk_tag")


@test
def the_tier_key_matches_without_regard_to_case():
    for key in ("review tier:", "REVIEW TIER:", "Review Tier:", "review TIER :"):
        assert tier_of(f"{key} [check] [security]") == ("check", ["security"], None), key
        assert tier_of(f"  {key} [skim]") == ("skim", [], None), key
    only(verdict(pr={"body": "review tier: [check], because x [security]"})[0], "risk_tag")
    assert "tier" in reasons(verdict(pr={"body": "review tier: [study]"})[0])  # a lowercase key is read, so [study] refuses
    # a lowercase line that names a different tier than the plain one is a conflict, not an ignored line
    only(verdict(pr={"body": "Review tier: [skim]\nreview tier: [check]"})[0], "tier")


@test
def a_tier_word_elsewhere_on_the_line_never_becomes_the_tier():
    assert tier_of("Review tier: [check], because the old [study] area is gone") == ("check", [], None)
    assert tier_of("Review tier: [skim] was [check] before") == ("skim", [], None)
    assert tier_of("Review tier: because [check]")[0] is None  # no leading tier: the line names none
    assert tier_of("Review tier: see [skip] and [security]") == (None, ["security"], "the Review tier line names no tier")
    assert tier_of("Review tier: [check] [skim]")[2] is not None  # two leading tiers still conflict


FENCE = "`" * 3


@test
def review_tier_lines_inside_fenced_code_are_skipped():
    risky = "Review tier: [skim] [security]"
    for fence in (FENCE, "~~~", "`" * 4, FENCE + "text", "  " + FENCE):
        close = fence.strip().rstrip("text")  # the info string is not part of the closer
        body = f"Review tier: [check]\n\n{fence}\n{risky}\n{close}\n"
        assert tier_of(body) == ("check", [], None), (fence, tier_of(body))
        # a fenced example is no tier line: with only the fenced one the body names none
        only_fenced = f"{fence}\nReview tier: [skim]\n{close}\n"
        assert tier_of(only_fenced) == (None, [], "the body has no Review tier line"), (fence, tier_of(only_fenced))
    # a fenced [skim] never wins over the real [study] line
    body = f"{FENCE}\nReview tier: [skim]\n{FENCE}\nReview tier: [study]\n"
    assert tier_of(body)[0] == "study"
    assert "tier" in reasons(verdict(pr={"body": body})[0])
    # a fence with a different character or a shorter run doesn't close the block
    assert tier_of(f"{FENCE}\nReview tier: [skim]\n~~~\nReview tier: [check] [security]\n``\n")[2].startswith("the body has a code fence")
    # lines after the closing fence count again
    assert tier_of(f"{FENCE}\nx\n{FENCE}\nReview tier: [check] [security]") == ("check", ["security"], None)
    # an indented fence marker is not a fence (four spaces is indented code); the line counts: fail closed
    assert tier_of(f"    {FENCE}\nReview tier: [check] [security]\n    {FENCE}") == ("check", ["security"], None)


@test
def a_fence_left_open_refuses_because_it_could_hide_a_line():
    for body in (f"Review tier: [check]\n\n{FENCE}\nReview tier: [skim] [security]\n", f"{FENCE}\nnotes\nReview tier: [check]\n",
                 "Review tier: [check]\n~~~\nReview tier: [study]"):
        r = only(verdict(pr={"body": body})[0], "tier")
        assert "never closes" in r["detail"], r
    # an inline triple backtick on one line (a span) doesn't open a fence
    assert tier_of(f"Review tier: [check] {FENCE}x{FENCE} more") == ("check", [], None)


@test
def risk_floor_one_entry_per_class_with_its_paths():
    files = [{"filename": "package.json"}, {"filename": "web/package-lock.json"}, {"filename": ".github/workflows/ci.yml"}]
    v = verdict(files=files)[0]
    got = {r["floor"]: r for r in v["refusals"]}
    assert reasons(v) == ["risk_floor", "risk_floor"] and list(got) == ["dependencies", "ci"], v["refusals"]
    assert got["dependencies"]["paths"] == ["package.json", "web/package-lock.json"], got
    assert got["ci"]["paths"] == [".github/workflows/ci.yml"] and got["ci"]["class"] == "owner", got
    assert verdict(files=[{"filename": "db/migrations/001_add.sql"}])[0]["refusals"][0]["class"] == "one-way"


@test
def deploys_undeclared_when_the_line_or_file_is_missing():
    for agents in ({"main": "# Rules\n"}, {}, {"main": "Merge deploys: staging\n"}, {"main": "Merge deploys:\n"},
                   {"main": "```\nMerge deploys: dev\n```\n"}, {"main": "    Merge deploys: dev\n"},
                   {"main": "Merge deploys: nothing | dev | prod\n"}):
        r = only(verdict(agents=agents)[0], "deploys_undeclared")
        assert r["class"] == "owner", (agents, r)
    for line in ("Merge deploys: nothing", "Merge deploys: dev", "  Merge deploys: dev  "):
        assert verdict(agents={"main": f"# R\n\n{line}\n"})[0]["clears"] is True, line
    assert verdict(agents={"main": "Merge deploys: nothing\n"})[0]["merge_deploys"] == "nothing"


@test
def a_bad_or_conflicting_deploys_line_is_never_ignored_for_a_good_one():
    for text in ("Merge deploys: nothing\n\nMerge deploys: production\n", "Merge deploys: nothing\nMerge deploys: prod.\n",
                 "Merge deploys: nothing\nMerge deploys: dev\n"):
        r = only(verdict(agents={"main": text})[0], "deploys_undeclared")
        assert r["class"] == "owner", (text, r)
    only(verdict(agents={"main": "Merge deploys: dev\nMerge deploys: oops\nMerge deploys: prod\n"})[0], "deploys")


@test
def deploys_prod_is_one_way():
    v = verdict(agents={"main": "Merge deploys: prod\n"})[0]
    r = only(v, "deploys")
    assert r["class"] == "one-way" and v["merge_deploys"] == "prod", v
    only(verdict(agents={"main": "Merge deploys: dev\nMerge deploys: prod\n"})[0], "deploys")


@test
def agents_md_is_read_at_the_default_branch_only():
    # the PR head's copy says prod, the default branch's says dev: only `main` counts
    fake = Fake(agents={"main": "Merge deploys: dev\n", "feature/x": "Merge deploys: prod\n", HEAD: "Merge deploys: prod\n"})
    v = mg.gate(REPO, PR, fake)
    assert v["clears"] is True and v["merge_deploys"] == "dev", v
    refs = [urllib.parse.parse_qs(urllib.parse.urlsplit(p).query)["ref"] for p in fake.paths if "contents/AGENTS.md" in p]
    assert refs == [["main"]], refs
    # and a head copy that declares dev doesn't rescue a default branch without the line
    only(verdict(agents={"feature/x": "Merge deploys: dev\n", HEAD: "Merge deploys: dev\n"})[0], "deploys_undeclared")


@test
def files_incomplete_when_github_lists_fewer_files():
    r = only(verdict(files=[{"filename": f"src/f{i}.py"} for i in range(150)], pr={"changed_files": 160})[0], "files_incomplete")
    assert r["class"] == "owner" and "150 of 160" in r["detail"], r


@test
def error_on_any_failed_read():
    endpoints = ["user", "/pulls/12/files", "/check-runs", "/status", "/reviews", "/comments", "/timeline", "contents/AGENTS.md"]
    for ep in endpoints:
        rc, out = cli(Fake(fail=[ep]))
        assert rc == 2 and reasons(out) == ["error"] and out["clears"] is False, (ep, rc, out)
        assert out["refusals"][0]["class"] == "owner" and "boom" in out["refusals"][0]["detail"], (ep, out)
    rc, out = cli(Fake(fail=["repos/o/r/pulls/12"]))  # the PR itself (matches the files path too; first read fails)
    assert rc == 2 and reasons(out) == ["error"], out
    # a 404 on AGENTS.md is the missing declaration, not a read failure; other statuses are errors
    only(verdict(agents={})[0], "deploys_undeclared")


@test
def error_on_a_response_it_cannot_read():
    assert reasons(verdict(pr={"changed_files": None})[0]) == ["error"]
    assert reasons(verdict(identity="")[0]) == ["error"]
    assert reasons(mg.gate(REPO, PR, lambda path, method="GET", fields=None: {"login": ME} if path == "user" else {"x": 1})) == ["error"]
    assert reasons(mg.gate(REPO, PR, lambda *a, **k: None)) == ["error"]


# --- one test per floor class ------------------------------------------------------------------------

FLOOR_CASES = {
    "dependencies": [".gitmodules", "setup.cfg", "setup.py", "Pipfile.lock", "constraints-dev.txt", "requirements/prod.txt",
                     "go.work", "ios/Podfile", "Cartfile.resolved", "x.gemspec", ".yarnrc.yml", "pip.conf", "uv.toml",
                     "package.json", "web/package.json", "yarn.lock", "Cargo.lock", "package-lock.json", "bun.lockb",
                     "pyproject.toml", "requirements.txt", "requirements-dev.txt", "go.mod", "go.sum", "Cargo.toml",
                     "Gemfile", "Gemfile.lock", "Package.swift", "Package.resolved", "build.gradle.kts", "settings.gradle",
                     "gradle/wrapper/gradle-wrapper.properties", "pom.xml", ".tool-versions", ".python-version", ".nvmrc",
                     ".terraform-version", "vendor/lib/x.go"],
    "ci": [".github/workflows/ci.yml", ".github/dependabot.yml", ".gitlab-ci.yml", ".circleci/config.yml", "CODEOWNERS",
           ".github/CODEOWNERS", ".pre-commit-config.yaml"],
    "migrations": ["db/migrations/001.py", "app/migrate/x.rb", "svc/alembic/env.py", "prisma/schema.prisma", "q.sql",
                   "api/schema.json", "api/v1/orders.proto", "openapi.yaml", "openapi-v2.json", "api.graphql",
                   "schema.graphqls", "firestore.rules", "firestore.indexes.json", "storage.rules", "database.rules.json"],
    "auth": ["src/authorization/policy.py", "src/authorize.py", "src/auth/login.py", "oauth_client.go", "OAuthClient.java", "lib/oidc.ts", "saml.xml", "sso-config.yml",
             "loginForm.tsx", "iam/roles.tf", "rbac.yaml", "acl.go", "permissions.py", "permission_map.go", "crypto/aes.go",
             "jwt-verify.js", "reset_password.py", "credentials.json", "authn/x.go", "authz.go", "src/Auth.swift"],
    "secrets": ["config/secrets.yaml", "terraform.tfstate", "terraform.tfstate.backup", "web/.npmrc", ".netrc", ".pypirc",
                "id_rsa", "id_ed25519.pub", "secrets/prod.yaml", "x/secrets/a.txt", ".sops.yaml", "prod.sops.yaml", "access.map", ".env", ".env.local",
                "key.age", "tls.pem", "signing.key", "cert.p12", "release.keystore"],
    "release": ["version.txt", "VERSION", "CHANGELOG.md", ".goreleaser.yaml", ".goreleaser.yml", "release-please-config.json",
                ".release-please-manifest.json"],
    "infrastructure": ["main.tf", "prod.tfvars", "x.hcl", "terraform/x", "infra/a.yaml", "infrastructure/b", "k8s/dep.yaml",
                       "kubernetes/x.yaml", "helm/Chart.yaml", "charts/x/values.yaml", "Pulumi.dev.yaml", "main.bicep"],
    "deploy": ["Dockerfile", "Dockerfile.dev", "docker-compose.yml", "compose.yaml", "docker-compose.prod.yaml", "deploy/x.sh",
               "deployment/y", "cloudbuild.yaml", "cloudbuild-dev.yaml", "app.yaml", "firebase.json", ".firebaserc", "fly.toml",
               "vercel.json", "netlify.toml", "wrangler.toml", "Procfile", "skaffold.yaml", "fastlane/Fastfile"],
    "agent-rules": ["AGENTS.md", "docs/AGENTS.md", "CLAUDE.md", "sub/CLAUDE.md", "GEMINI.md", "REVIEW.md", ".claude/settings.json",
                    ".cursor/rules/a.mdc", ".codex/c.toml", ".agents/x.md", ".grok/x", ".gemini/x", "tools/foo-plugin/x.json",
                    "plugins/personal/skills/x/SKILL.md", "pkg/skills/a.md", "pkg/rules/core.mdc", "plugins/p/README.md",
                    "standards/git.md", ".githooks/pre-commit", ".husky/pre-push", "agents/allowlists/personal.json"],
}
NOT_FLOOR = ["README.md", "src/app.py", ".changelog/1234-fix.md",
             ".changelog/fragment.md", "docs/guide.md", "src/cauthority.go", "Makefile", "tests/test_app.py",
             "src/oauthy/x.go.bak2/readme", "web/index.html", "pkg/rules/core.md"]


def floor_test(cls):
    def run():
        for path in FLOOR_CASES[cls]:
            hits = mg.floor_classes(path)
            assert cls in hits, f"{path} should be in {cls}, got {hits}"
        # through the gate: one risk_floor entry for the class with the paths
        v = verdict(files=[{"filename": p} for p in FLOOR_CASES[cls][:3]])[0]
        entry = [r for r in v["refusals"] if r["reason"] == "risk_floor" and r["floor"] == cls]
        assert len(entry) == 1 and entry[0]["paths"] == sorted(FLOOR_CASES[cls][:3]), v["refusals"]
        assert entry[0]["class"] == ("one-way" if cls == "migrations" else "owner"), entry
    run.__name__ = f"floor_class_{cls.replace('-', '_')}"
    return run


for _cls in FLOOR_CASES:
    test(floor_test(_cls))


@test
def floor_cases_cover_every_class_in_the_script():
    assert list(FLOOR_CASES) == [name for name, _, _ in mg.FLOOR], list(FLOOR_CASES)


@test
def floor_ignores_lookalikes_and_changelog_fragments():
    for path in NOT_FLOOR:
        assert mg.floor_classes(path) == [], f"{path}: {mg.floor_classes(path)}"
    v = verdict(files=[{"filename": ".changelog/1234-fix.md"}, {"filename": "src/app.py"}], pr={"changed_files": 2})[0]
    assert v["clears"] is True, v["refusals"]


@test
def floor_is_case_insensitive():
    for path, cls in (("PACKAGE.JSON", "dependencies"), ("Agents.md", "agent-rules"), (".GitHub/Workflows/x.yml", "ci"),
                      ("DB/MIGRATIONS/1.sql", "migrations"), ("SRC/AUTH/x.py", "auth"), ("dockerfile", "deploy"),
                      ("Changelog.md", "release"), ("SECRETS/a", "secrets"), ("Main.TF", "infrastructure")):
        assert cls in mg.floor_classes(path), (path, mg.floor_classes(path))


@test
def a_path_can_be_in_several_classes():
    assert mg.floor_classes("infra/migrations/001.sql") == ["migrations", "infrastructure"], mg.floor_classes("infra/migrations/001.sql")
    assert mg.floor_classes("plugins/auth/login.py") == ["auth", "agent-rules"]


@test
def rename_sources_count():
    files = [{"filename": "src/new_name.py", "previous_filename": "db/migrations/001.sql", "status": "renamed"},
             {"filename": "docs/agents-notes.md", "previous_filename": "AGENTS.md", "status": "renamed"}]
    v = verdict(files=files)[0]
    got = {r["floor"]: r["paths"] for r in v["refusals"]}
    assert got == {"migrations": ["db/migrations/001.sql"], "agent-rules": ["AGENTS.md"]}, got
    # a rename out of the floor into the floor counts through the new name too
    assert "ci" in {r["floor"] for r in verdict(files=[{"filename": ".github/x.yml", "previous_filename": "x.yml"}])[0]["refusals"]}


@test
def removed_files_count():
    v = verdict(files=[{"filename": "db/migrations/001.sql", "status": "removed"}])[0]
    assert [r["floor"] for r in v["refusals"]] == ["migrations"], v["refusals"]


AUTH_STEM_CASES = {
    "auth": ["src/authenticate.ts", "lib/authenticator.py", "api/authz_middleware.go", "AuthController.java", "web/authentication/form.tsx",
             "src/authors.py", "AUTHORS"],
    "login": ["web/login.tsx", "web/loginPage.tsx", "src/logins.py", "app/login_form.rb", "ui/log-in.swift", "ui/LogIn.swift"],
    "passw": ["app/passwords.py", "lib/passwd.c", "src/PasswordReset.kt", "reset_passwords.sql.txt", "ui/passwordless.ts"],
    "credential": ["lib/credentialStore.kt", "src/credentials.py", "src/Credential.swift", "credentialing/x.go"],
    "permission": ["src/permissioning.py", "web/permissionsGate.tsx", "lib/Permission.kt"],
    "crypt": ["src/encryption.py", "lib/decrypt.go", "src/Cryptography.swift", "util/crypt.c", "src/encrypt_file.rs", "cryptokit/x.swift"],
    "session": ["api/session.go", "web/sessions.ts", "app/SessionStore.swift", "src/session_cache.py", "lib/sessionManager.kt"],
    "token": ["lib/tokens.py", "src/token.go", "web/tokenizer.ts", "app/RefreshToken.kt", "api/tokenRefresh.ts", "src/access_tokens.rb"],
    "passkey": ["web/passkey.ts", "lib/passkeys.py", "src/PasskeyManager.swift", "ui/passkeyPrompt.tsx"],
    # siblings of the stems above: auth words a path carries that the first stem list let through
    "apikey": ["src/apikey.py", "src/api_key.py", "lib/ApiKeys.kt", "web/api-keys.ts", "svc/x_api_key_store.go"],
    "logout": ["web/logout.ts", "web/LogoutButton.tsx", "app/logouts.rb"],
    "signup": ["web/signup.ts", "web/SignupForm.tsx", "app/signups.rb"],
    "openid": ["web/openid.ts", "lib/OpenIdConnect.kt", "src/openid_config.py"],
    "csrf": ["src/csrf.py", "web/csrfToken.ts", "lib/CsrfFilter.java"],
    "cookie": ["src/cookies.py", "web/cookie.ts", "lib/CookieJar.kt"],
    "ldap": ["src/ldap.go", "lib/LdapClient.java", "svc/ldaps.py"],
    "bearer": ["web/bearer.ts", "lib/BearerAuth.kt", "src/bearer_header.py"],
    "vault": ["src/vault.py", "lib/VaultClient.go", "web/vaults.ts"],
    # r4.f2: roles, signatures, policies, password hashes and certificates. A stem is a prefix, so `src/rolesorted.py`
    # hits `role` the way `src/authors.py` hits `auth`
    "role": ["src/roles.py", "iam/roleBinding.yaml", "lib/RoleGuard.kt", "app/role.rb", "src/rolesorted.py"],
    "signat": ["src/signature.py", "lib/signatures.go", "web/SignatureVerifier.ts"],
    "signing": ["src/signing.py", "lib/signingKey.go", "src/request_signing.rs"],
    "signer": ["lib/signer.go", "src/HmacSigner.java", "web/signers.ts"],
    "polic": ["src/policy.rego", "lib/policies.py", "web/PolicyEngine.ts", "cors_policy.go"],
    "argon": ["src/argon2.py", "lib/argon2id.go", "src/ArgonHasher.swift"],
    "cert": ["certs/tls.go", "src/certificate.py", "lib/certPinning.kt", "x509_certs.rs"],
}
AUTH_EXACT_CASES = ["web/signin.tsx", "web/SignIn.tsx", "web/sign-in.tsx", "app/sign_in.rb", "lib/mfa.py", "src/MFA.kt", "lib/totp.go",
                    "src/oauth.py", "lib/oidc.ts", "saml.xml", "sso-config.yml", "iam/roles.tf", "rbac.yaml", "acl.go", "jwt-verify.js",
                    "web/otp.ts", "src/OTP.kt", "lib/otp_verify.py", "web/2fa.ts", "src/2FA.swift", "lib/two_fa/2fa-setup.go",
                    # r4.f2: exact words, `access` and `sign` because ordinary code starts many words with them
                    "src/access_control.py", "lib/AccessControl.java", "src/access.go", "src/sign.go", "web/signed_url.ts",
                    "src/hmac.go", "lib/HmacSha256.kt", "src/kms.go", "lib/kmsClient.ts", "src/tls.go", "src/tlsConfig.go",
                    "lib/mtls.py", "src/mTLS.go", "src/logon.ts", "web/log-on.tsx", "src/acls.go", "lib/rbac_rules.py",
                    # bcrypt and scrypt were already in, by `crypt` anywhere
                    "src/bcrypt.go", "lib/scrypt.py"]
AUTH_LOOKALIKES = ["src/cauthority.go", "src/design.ts", "docs/tokio-notes.md", "src/passport.py", "src/passing.py",
                   "src/misc/sessile.txt", "src/app.py", "lib/permit.go", "src/credit.py", "web/log.ts", "src/signal.go",
                   "src/totem.py", "src/hotpot.py", "docs/cookbook.md", "web/logo.svg", "src/top.py", "src/2factor.py",
                   "src/notepad.py", "src/go_to_page.py",
                   # r4.f2's near misses: `access` and `sign` are words, not stems, and a stem only starts a word
                   "src/accessibility.ts", "lib/accessor.py", "web/signals.ts", "src/significant.py", "src/control.py",
                   "src/enroll.py", "src/parole.py", "src/concert.py", "aclocal.m4", "src/hmacro.py", "src/unsigned.c",
                   "src/keyboard/x.ts", "src/keys.py", "src/monkeys/x.py", "lib/keyset/x.go"]


def auth_stem_test(stem):
    def run():
        for path in AUTH_STEM_CASES[stem]:
            assert "auth" in mg.floor_classes(path), f"{path} should be on the auth floor for the stem {stem}: {mg.floor_classes(path)}"
        # a stem matches a directory name too, and without regard to case
        assert "auth" in mg.floor_classes(f"src/{stem}s/handler.py"), stem
        assert "auth" in mg.floor_classes(f"SRC/{stem.upper()}X/Handler.PY"), stem
        v = verdict(files=[{"filename": p} for p in AUTH_STEM_CASES[stem][:2]])[0]
        entry = [r for r in v["refusals"] if r["reason"] == "risk_floor" and r["floor"] == "auth"]
        assert len(entry) == 1 and entry[0]["class"] == "owner", v["refusals"]
    run.__name__ = f"auth_stem_{stem}"
    return run


for _stem in AUTH_STEM_CASES:
    test(auth_stem_test(_stem))


@test
def auth_exact_words_and_split_forms_still_match():
    for path in AUTH_EXACT_CASES:
        assert "auth" in mg.floor_classes(path), f"{path}: {mg.floor_classes(path)}"


@test
def auth_stems_leave_unrelated_words_alone():
    for path in AUTH_LOOKALIKES:
        assert "auth" not in mg.floor_classes(path), f"{path}: {mg.floor_classes(path)}"


@test
def the_floor_flag_prints_the_auth_words_stems_and_inner_stems():
    r = subprocess.run([sys.executable, "-I", str(scripts / "merge_gate.py"), "--floor"], capture_output=True, text=True)
    auth = next(row for row in json.loads(r.stdout)["floor"] if row["floor"] == "auth")
    assert {"oauth", "oidc", "saml", "sso", "iam", "rbac", "acl", "jwt", "signin", "mfa", "totp"} <= set(auth["words"]), auth
    assert {"otp", "2fa"} <= set(auth["words"]), auth
    assert {"access", "sign", "signed", "hmac", "kms", "tls", "mtls", "logon", "acls"} <= set(auth["words"]), auth
    assert set(auth["stems"]) == {"auth", "login", "passw", "credential", "permission", "session", "token", "passkey",
                                  "apikey", "logout", "signup", "openid", "csrf", "cookie", "ldap", "bearer", "vault",
                                  "role", "signat", "signing", "signer", "polic", "argon", "cert"}, auth
    assert auth["contains"] == ["crypt"] and auth["dirs"] == ["keys"], auth


@test
def a_path_under_a_keys_folder_is_on_the_auth_floor():
    for path in ("src/keys/kms.go", "src/keys/rotate.go", "keys/x.json", "KEYS/a.py", "app/Keys/Store.swift", "a/keys/b/c.ts"):
        assert "auth" in mg.floor_classes(path), (path, mg.floor_classes(path))
    # only a folder of that exact name: a file named keys, or a folder that only starts or ends with it, is not
    for path in ("src/keys.py", "src/keyset/x.go", "src/monkeys/x.py", "src/keys_util/x.go", "keys"):
        assert "auth" not in mg.floor_classes(path), (path, mg.floor_classes(path))
    assert only(verdict(files=[{"filename": "src/keys/rotate.go"}])[0], "risk_floor")["floor"] == "auth"


# one case per pattern added after the first table, each for a kind of file the floor used to let through: path, class,
# and a variant that must hit too
NEW_PATTERNS = [
    ("openapi*/**", "migrations", "api/openapi/orders.yaml", "api/openapi-spec/orders.yaml"),
    ("openapi*/**", "migrations", "openapi/v1/spec.json", "OpenAPI/x.yaml"),
    ("api/contract/**", "migrations", "api/contract/session-v1.yaml", "API/Contract/v1/orders.json"),
    ("swagger.*", "migrations", "swagger.yaml", "docs/Swagger.json"),
    ("migrations.*", "migrations", "src/db/migrations.ts", "app/Migrations.py"),
    ("npm-shrinkwrap.json", "dependencies", "npm-shrinkwrap.json", "web/npm-shrinkwrap.json"),
    ("pnpm-workspace.yaml", "dependencies", "pnpm-workspace.yaml", "mono/pnpm-workspace.yaml"),
    ("requirements.in", "dependencies", "requirements.in", "svc/requirements.in"),
    ("*.pbxproj", "dependencies", "App.xcodeproj/project.pbxproj", "ios/Other.pbxproj"),
    ("apphosting.yaml", "deploy", "apphosting.yaml", "web/apphosting.yaml"),
    ("*secret*/**", "secrets", "my-secrets/token.txt", "config/Secret/a.yaml"),
    # this repo's enforcement under agents/ (the installer, its hooks, libs and tests), which no other pattern covers
    ("agents/**", "agent-rules", "agents/Makefile", "svc/agents/lib/x.sh"),
    # a bare symlink named for a floor folder (this repo's root `standards` points into the standards skill)
    ("standards", "agent-rules", "standards", "docs/Standards"),
    ("plugins", "agent-rules", "plugins", "tools/plugins"),
    ("skills", "agent-rules", "skills", ".config/Skills"),
    # this repo's executables and config that run on the Owner's machines
    ("bin/**", "agent-rules", "bin/rmm", "tools/bin/x.sh"),
    ("dotfiles/**", "agent-rules", "dotfiles/zshrc", "home/Dotfiles/fish/config.fish"),
    ("macos-launchers/**", "agent-rules", "macos-launchers/apps/claude.applescript", "x/macos-launchers/Makefile"),
    ("setup/**", "agent-rules", "setup/mac/README.md", "docs/Setup/x.md"),
]


def new_pattern_test(i):
    pattern, cls, path, variant = NEW_PATTERNS[i]

    def run():
        table = {name: patterns for name, _, patterns in mg.FLOOR}
        assert pattern in table[cls], f"{pattern} is not in the {cls} class"
        for p in (path, variant):
            assert cls in mg.floor_classes(p), f"{p} should be in {cls}: {mg.floor_classes(p)}"
        v = verdict(files=[{"filename": path}])[0]
        entry = [r for r in v["refusals"] if r["reason"] == "risk_floor" and r["floor"] == cls]
        assert len(entry) == 1 and entry[0]["paths"] == [path], v["refusals"]
        assert entry[0]["class"] == ("one-way" if cls == "migrations" else "owner"), entry
    run.__name__ = f"floor_pattern_{i}_{pattern.replace('*', 'star').replace('/', '_').replace('.', '_').replace('-', '_')}"
    return run


for _i in range(len(NEW_PATTERNS)):
    test(new_pattern_test(_i))


@test
def the_new_patterns_do_not_catch_lookalikes():
    for path in ("docs/swagger-ui.md", "src/migrations_helper.py", "src/shrinkwrap.md", "pnpm-lock-notes.md", "src/requirements.md",
                 "docs/pbxproj.md", "apphosting.md"):
        got = mg.floor_classes(path)
        assert not set(got) & {"migrations", "dependencies", "deploy", "secrets"}, f"{path}: {got}"
    for path in ("src/my-agents/x.py", "agentsx/y.py", "src/agents.py", "docs/standards.txt", "src/plugins.py", "skills.txt",
                 "src/myskills", "cabin/x", "src/binary.py", "binx/y", "src/bin.py", "my-dotfiles/a", "dotfiles.md",
                 "src/macos-launchers.py", "macos-launcher/x", "setup.md", "src/setup_helper.py", "setups/x", "presetup/y"):
        assert "agent-rules" not in mg.floor_classes(path), f"{path}: {mg.floor_classes(path)}"


# --- the prose carve-out -------------------------------------------------------------------------------

PROSE_ON = {"main": "# Rules\n\nMerge deploys: dev\n\nMerge prose rules: yes\n"}
PROSE_OFF = {"main": "# Rules\n\nMerge deploys: dev\n"}
KIT = "plugins/personal/skills/personal-plan-orchestrate"
STD = "plugins/personal/skills/personal-standards"


def hunk(old_start, *lines, new_start=None):
    """One unified-diff hunk with its counts computed from `lines` (each starts with ' ', '-' or '+')."""
    old = sum(line[0] in " -" for line in lines)
    new = sum(line[0] in " +" for line in lines)
    return f"@@ -{old_start},{old} +{old_start if new_start is None else new_start},{new} @@\n" + "\n".join(lines)


BODY = hunk(40, " The gate reads facts.", "-Old sentence.", "+New sentence.", " More prose.")
# A strict file at the PR head (its frontmatter closes at line 4), a body edit below it and a frontmatter edit in it.
SKILL_HEAD = "---\nname: x\ndescription: y\n---\n\n# Title\n\nText.\n"
SKILL_BODY = hunk(5, " ", "-# Old title", "+# Title", " ")
SKILL_FRONTMATTER = hunk(1, " ---", " name: x", "+allowed-tools: Bash(*)", " description: y", " ---")


def changed(path, patch=BODY, **extra):
    return {"filename": path, "status": "modified", "patch": patch, **extra}


def heads(*paths):
    """SKILL_HEAD at the PR head for each strict path."""
    return {p: SKILL_HEAD for p in paths if mg.strict_frontmatter(p)}


def head_reads(fake):
    """The files the gate read at the PR head, by name."""
    reads = [urllib.parse.urlsplit(p) for p in fake.paths if "/contents/" in p]
    return [urllib.parse.unquote(u.path.split("/contents/", 1)[1]) for u in reads if u.query == f"ref={fake.pr['head']['sha']}"]


AGENT_RULE_MARKDOWN = {  # with the opt-in on, each clears; off, each is an agent-rules refusal
    "standards_markdown": [f"{STD}/standards/git.md", f"{STD}/standards/go/testing.md", "docs/standards/style.md",
                           f"{STD}/standards/plan-models-notes.md"],
    "skill_md_body": [f"{KIT}/SKILL.md", "plugins/personal/skills/personal-walk/SKILL.md"],
    "reference_docs": [f"{KIT}/prs.md", f"{KIT}/scripts.md", "plugins/workstation/skills/personal-allowlist-scout/reference.md",
                       "plugins/personal/skills/personal-release/setup.md", f"{KIT}/adapters/claude-code.md"],
    "readmes": ["plugins/README.md", "plugins/maintaining.md", "plugins/personal/README.md", f"{STD}/standards/README.md"],
    "core_md": [f"{STD}/core.md"],
    "cursor_rules": ["plugins/personal/cursor/rules/personal-core.mdc", "plugins/personal/cursor/rules/notes.md",
                     "plugins/personal/skills/x/rule.mdc"],
}
# Markdown whose path has an auth name: in a repo that opts in, the auth class skips Markdown wherever it is
AUTH_MARKDOWN = [f"{STD}/standards/session-handover.md", f"{STD}/standards/oauth.md", f"{STD}/standards/plan-tokens.md",
                 "docs/login-flow.md", "docs/security/passwords.md",
                 # r4.f2's names, by a stem, a word and a keys/ folder: Markdown leaves the class the same way
                 "docs/roles.md", "docs/signing.md", "docs/access-control.md", "docs/keys/rotation.md", f"{STD}/standards/tls.md"]
# and whose text is about auth: the floor reads paths, so the text never mattered, and still doesn't
AUTH_TEXT = hunk(40, " Rotate the token.", "-The password lives in the vault.", "+Credentials live in the OAuth session store.",
                 " Never log a JWT.")
ENFORCEMENT_CODE = {  # with the opt-in on or off, each stays on the floor
    "merge_gate": [f"{KIT}/scripts/merge_gate.py"],
    "other_scripts": [f"{KIT}/scripts/restack.py", "plugins/personal/scripts/card_guard.py",
                      "plugins/personal/skills/personal-walk/scripts/walk_state.py"],
    "hooks": ["plugins/personal/hooks/claude-hooks.json", "plugins/personal/hooks/hooks.json", "plugins/x/hooks/notes.md"],
    "guards": [f"{KIT}/scripts/worker_guard.py", f"{KIT}/scripts/shell_scan.py", f"{KIT}/claude-agents/plan-worker.md",
               "plugins/x/skills/y/agents/helper.md", "plugins/x/commands/run.md"],
    "allowlists": ["agents/allowlists/personal.json", "agents/allowlists/README.md"],
    "claude_settings": [".claude/settings.json", ".claude/skills/x/SKILL.md", ".cursor/rules/a.mdc"],
    "ci_workflows": [".github/workflows/ci.yml", ".github/copilot-instructions.md", "plugins/x/workflows/release.md"],
    "tests": [f"{KIT}/tests/test_merge_gate.py", f"{KIT}/tests/orchestrate_check.py", "plugins/x/skills/y/tests/case.md",
              f"{KIT}/tests/fixtures/fold/folded/solo-operating-model.md"],
    "manifests": ["plugins/personal/.claude-plugin/plugin.json", ".claude-plugin/marketplace.json",
                  "plugins/personal/gemini-extension.json"],
    # Markdown a script parses (token_tally.py reads plan-models.md's price table, D43), by file name in any case
    "read_by_a_script": [f"{STD}/standards/plan-models.md", "docs/standards/Plan-Models.md"],
    # templates another skill copies into other repos
    "templates": ["plugins/personal/skills/personal-repo-baseline/templates/copilot-instructions.md",
                  "plugins/personal/skills/personal-new-project/templates/monorepo-runbook.md"],
    "not_markdown": [f"{KIT}/scripts.MD", f"{STD}/standards/notes.txt", "plugins/personal/skills/x/page.html",
                     "plugins/personal/skills/personal-owner-runbook/templates/runbook.html"],
}


@test
def a_carve_out_repo_clears_agent_rule_markdown():
    for cls, paths in AGENT_RULE_MARKDOWN.items():
        for path in paths:
            assert mg.prose_path(path), (cls, path)
            patch = SKILL_BODY if mg.strict_frontmatter(path) else BODY  # a strict file's edit is below its frontmatter
            v, fake = verdict(agents=PROSE_ON, files=[changed(path, patch)], heads=heads(path))
            assert v["clears"] is True and v["carved_out"] == [path] and v["merge_prose"] == "yes", (cls, path, v)
            # one read at the head for a strict file, none for the rest
            assert head_reads(fake) == ([path] if mg.strict_frontmatter(path) else []), (path, fake.paths)


@test
def a_carve_out_repo_clears_markdown_with_an_auth_name():
    for path in AUTH_MARKDOWN:
        assert "auth" in mg.floor_classes(path), path
        v = verdict(agents=PROSE_ON, files=[changed(path, AUTH_TEXT)])[0]
        assert v["clears"] is True and v["carved_out"] == [path], (path, v)
    # code with an auth name stays, and so does auth-named Markdown under an enforcement folder, on agent-rules alone
    for path, floors in (("src/session.py", ["auth"]), ("src/auth/login.py", ["auth"]), (f"{KIT}/scripts/token-notes.md", ["agent-rules"]),
                         ("agents/session.md", ["agent-rules"])):
        v = verdict(agents=PROSE_ON, files=[changed(path, AUTH_TEXT)])[0]
        assert [r["floor"] for r in v["refusals"]] == floors and v["carved_out"] == [], (path, v["refusals"])
    # Markdown named `.MD` is not Markdown to the carve-out, the same as for agent-rules
    assert only(verdict(agents=PROSE_ON, files=[changed("docs/OAUTH.MD")])[0], "risk_floor")["floor"] == "auth"


@test
def a_carve_out_repo_keeps_enforcement_code_on_the_floor():
    for cls, paths in ENFORCEMENT_CODE.items():
        for path in paths:
            assert not mg.prose_path(path), (cls, path)
            for agents in (PROSE_ON, PROSE_OFF):
                v, fake = verdict(agents=agents, files=[changed(path)], heads=heads(path))
                floors = [r for r in v["refusals"] if r["reason"] == "risk_floor"]
                assert floors and all(r["paths"] == [path] for r in floors) and v["carved_out"] == [], (path, v)
                assert set(reasons(v)) == {"risk_floor"} and head_reads(fake) == [], (path, v["refusals"])


@test
def a_skill_md_frontmatter_edit_stays_and_a_body_edit_clears():
    path, rule = f"{KIT}/SKILL.md", "plugins/personal/cursor/rules/personal-core.mdc"
    # a body edit just below the closer, far below it, and in two hunks, each placed by one read of the file at the head
    for patch in (SKILL_BODY, hunk(80, " a", "-b", "+c", " d"), SKILL_BODY + "\n" + hunk(80, " a", "-b", "+c", " d")):
        v, fake = verdict(agents=PROSE_ON, files=[changed(path, patch)], heads=heads(path))
        assert v["clears"] is True and v["carved_out"] == [path] and head_reads(fake) == [path], (patch, v)
    # a deletion just below the closer, written with no context
    assert verdict(agents=PROSE_ON, files=[changed(path, "@@ -5 +4,0 @@\n-")], heads=heads(path))[0]["clears"] is True
    stays = {  # name -> (path, patch, the text at the head, or None for a file that isn't there)
        "allowed-tools added": (path, SKILL_FRONTMATTER, SKILL_HEAD),
        "the closer changed": (path, hunk(3, " description: y", "----", "+---", " "), SKILL_HEAD),
        "a line inserted above the opener": (path, hunk(1, "+Intro.", " ---", " name: x"), "Intro.\n" + SKILL_HEAD),
        "the opener removed": (path, hunk(1, "----", " name: x"), SKILL_HEAD[4:]),
        "a whole new skill": ("plugins/personal/skills/new/SKILL.md", hunk(0, "+---", "+name: new", "+---", "+# New", new_start=1),
                              "---\nname: new\n---\n# New\n"),
        "a skill deleted": (path, hunk(1, "----", "-name: x", "----", "-# X", new_start=0), None),
        "a symlink retarget": (path, "@@ -1 +1 @@\n-../a/SKILL.md\n\\ No newline at end of file\n+../b/SKILL.md", SKILL_HEAD),
        # `--- ` is no closer to the gate, so the frontmatter runs on to the bare `---` below it
        "an edit below a closer with a trailing space": (path, hunk(4, " --- ", "-model: a", "+model: b", " ---"),
                                                         "---\nname: x\n\n--- \nmodel: b\n---\n# X\n"),
        # a character that hides a line from a reader makes the whole file frontmatter
        "a NEL in the head": (path, SKILL_BODY, SKILL_HEAD.replace("# Title", "# Ti\x85tle")),
        "the Cursor rule's alwaysApply": (rule, hunk(1, " ---", " description: x", "-alwaysApply: true", "+alwaysApply: false", " ---"),
                                          "---\ndescription: x\nalwaysApply: false\n---\n# Core\n"),
        "no patch": (path, None, SKILL_HEAD),
        "a cut-off patch": (path, "@@ -5,3 +5,3 @@\n \n-# Old title", SKILL_HEAD),
        "a patch that isn't one": (path, "Binary files differ", SKILL_HEAD),
    }
    for name, (p, patch, text) in stays.items():
        f = {"filename": p, "status": "modified" if text is not None else "removed"}
        if patch is not None:
            f["patch"] = patch
        v = verdict(agents=PROSE_ON, files=[f], heads={} if text is None else {p: text})[0]
        r = only(v, "risk_floor")
        assert r["floor"] == "agent-rules" and r["paths"] == [p] and v["carved_out"] == [], (name, v)
        assert [k["path"] for k in r["not_carved"]] == [p] and r["not_carved"][0]["why"], (name, r)
    # a failed read at the head fails closed: the whole verdict is an error
    rc, out = cli(Fake(agents=PROSE_ON, files=[changed(path, SKILL_BODY)], heads=heads(path), fail=[f"contents/{KIT}"]))
    assert rc == 2 and reasons(out) == ["error"], out
    # without the opt-in there is nothing to place, so nothing is read
    v, fake = verdict(agents=PROSE_OFF, files=[changed(path, SKILL_BODY)], heads=heads(path))
    assert only(v, "risk_floor")["paths"] == [path] and head_reads(fake) == [], v


@test
def a_strict_file_is_checked_whichever_class_lifts_it():
    # auth is the only class: `tests/` is no skills folder, so the auth lift alone clears a SKILL.md or rule there
    for path in ("tests/auth/SKILL.md", "docs/login/SKILL.md", "src/session/rule.mdc"):
        assert mg.floor_classes(path) == ["auth"], path
        v, fake = verdict(agents=PROSE_ON, files=[changed(path, SKILL_FRONTMATTER)], heads=heads(path))
        r = only(v, "risk_floor")
        assert r["floor"] == "auth" and v["carved_out"] == [] and "frontmatter" in r["not_carved"][0]["why"], (path, v)
        assert head_reads(fake) == [path], fake.paths
        v = verdict(agents=PROSE_ON, files=[changed(path, SKILL_BODY)], heads=heads(path))[0]
        assert v["clears"] is True and v["carved_out"] == [path], (path, v)
    # a plain Markdown file under an auth-named folder is not strict: it still clears, with no read
    v, fake = verdict(agents=PROSE_ON, files=[changed("tests/auth/README.md", SKILL_FRONTMATTER)])
    assert v["clears"] is True and v["carved_out"] == ["tests/auth/README.md"] and head_reads(fake) == [], v


@test
def floor_refusals_without_a_read_keeps_a_strict_file():
    # the old two-argument form: no `read`, so the head isn't there and all of the file counts as frontmatter
    path = f"{KIT}/SKILL.md"
    refusals, carved = mg.floor_refusals([changed(path, SKILL_BODY)], True)
    assert carved == [] and refusals[0]["not_carved"][0]["path"] == path, refusals
    refusals, carved = mg.floor_refusals([changed(f"{KIT}/prs.md", BODY)], True)  # a plain file never reads
    assert refusals == [] and carved == [f"{KIT}/prs.md"], (refusals, carved)


@test
def agents_md_stays_on_the_floor_with_the_opt_in_on():
    for path in ("AGENTS.md", "agents/AGENTS.md", f"{KIT}/AGENTS.md", f"{STD}/standards/CLAUDE.md", "docs/GEMINI.md"):
        assert not mg.prose_path(path), path
        v = verdict(agents=PROSE_ON, files=[changed(path)])[0]
        r = only(v, "risk_floor")
        assert r["floor"] == "agent-rules" and r["paths"] == [path] and v["carved_out"] == [] and "not_carved" not in r, (path, v)
    # a rename into or out of AGENTS.md stays through that name
    for new, old in ((f"{STD}/standards/notes.md", "AGENTS.md"), ("AGENTS.md", f"{STD}/standards/notes.md")):
        v = verdict(agents=PROSE_ON, files=[changed(new, previous_filename=old, status="renamed")])[0]
        assert only(v, "risk_floor")["paths"] == ["AGENTS.md"] and v["clears"] is False, v


@test
def without_the_opt_in_nothing_is_carved():
    paths = [p for ps in AGENT_RULE_MARKDOWN.values() for p in ps]
    for agents in (PROSE_OFF, {"main": "Merge deploys: dev\nMerge prose rules: no\n"}):
        for path in paths:
            patch = SKILL_BODY if mg.strict_frontmatter(path) else BODY
            v, fake = verdict(agents=agents, files=[changed(path, patch)], heads=heads(path))
            r = only(v, "risk_floor")
            assert r["floor"] == "agent-rules" and r["paths"] == [path] and "not_carved" not in r, (path, v)
            assert v["carved_out"] == [] and v["merge_prose"] in (None, "no") and head_reads(fake) == [], (path, v)
        for path in AUTH_MARKDOWN:
            floors = [r["floor"] for r in verdict(agents=agents, files=[changed(path, AUTH_TEXT)])[0]["refusals"]]
            assert floors == (["auth", "agent-rules"] if path.startswith("plugins/") else ["auth"]), (path, floors)


# This repo's enforcement, from `git ls-files agents plugins/personal/hooks .claude` and the plugin's own scripts. An explicit
# list, kept by hand: when a new enforcement file lands there, it joins this list.
REPO_ENFORCEMENT = [
    "agents/Makefile", "agents/cursor/hooks/enforce-denylist.sh",
    "agents/lib/actions-check.py", "agents/lib/allowlist.jq", "agents/lib/allowlists-test.sh", "agents/lib/allowlists.py",
    "agents/lib/allowlists.sh", "agents/lib/blocks-test.sh", "agents/lib/blocks.sh", "agents/lib/claude-dirs.sh",
    "agents/lib/context-budget.py", "agents/lib/cursor-core-rule.py", "agents/lib/docs-check.py", "agents/lib/extensions-test.sh",
    "agents/lib/extensions.sh", "agents/lib/hooks-test.sh", "agents/lib/hooks.sh", "agents/lib/local-marketplace.sh",
    "agents/lib/manifests-check.py", "agents/lib/roundtrip-test.sh",
    "agents/org/Makefile", "agents/org/claude-managed-base.json", "agents/org/claude-managed-settings.json", "agents/org/render.sh",
    "agents/org/settings.json", "agents/org/settings_issue.py", "agents/org/tests/test_settings_issue.py",
    "agents/tests/test-claude-dirs.sh", "agents/tests/test-doctor.sh",
    "agents/allowlists/personal.json", "agents/allowlists/README.md", "agents/AGENTS.md", "standards",
    "plugins/personal/hooks/claude-hooks.json", "plugins/personal/hooks/cursor-hooks.json", "plugins/personal/hooks/hooks.json",
    ".claude/settings.json",
    "plugins/personal/scripts/archive_guard.py", "plugins/personal/scripts/card_guard.py", "plugins/personal/scripts/pr_create.py",
    "plugins/personal/scripts/session-start.sh", f"{KIT}/scripts/merge_gate.py", f"{KIT}/scripts/worker_guard.py",
    f"{KIT}/scripts/shell_scan.py", "plugins/personal/skills/personal-review-guide/scripts/pr_body_guard.py",
    # from `git ls-files bin dotfiles macos-launchers setup`: what runs on the Owner's machines
    "bin/README.md", "bin/android", "bin/docker_clean", "bin/find-recursive", "bin/rmm",
    "dotfiles/Makefile", "dotfiles/zshrc", "dotfiles/gitconfig", "dotfiles/fish/config.fish", "dotfiles/fish/conf.d/20-env.fish",
    "dotfiles/git/lolay.gitconfig", "dotfiles/opencode/personal.json", "dotfiles/ghostty/config",
    "macos-launchers/Makefile", "macos-launchers/README.md", "macos-launchers/apps/claude.applescript",
    "macos-launchers/apps/claude.env", "macos-launchers/profiles/lolay.env",
    "setup/README.md", "setup/mac/README.md", "setup/mac/claude/runner.md", "setup/mac/claude/remote-control.md",
    "setup/claude-cloud/README.md",
]


@test
def retargeting_a_bare_floor_folder_symlink_refuses_with_the_opt_in_on():
    for name in ("standards", "plugins", "skills"):
        assert name not in mg.LIFTED and not mg.prose_path(name), name
    link = changed("standards", hunk(1, "-plugins/personal/skills/personal-standards/standards", "+elsewhere/standards"))
    r = only(verdict(agents=PROSE_ON, files=[link])[0], "risk_floor")
    assert r["floor"] == "agent-rules" and r["paths"] == ["standards"] and "not_carved" not in r, r


@test
def this_repos_enforcement_paths_stay_on_the_floor_with_the_opt_in_on():
    for path in REPO_ENFORCEMENT:
        assert "agent-rules" in mg.floor_classes(path) and not mg.prose_path(path), (path, mg.floor_classes(path))
        v = verdict(agents=PROSE_ON, files=[changed(path)])[0]
        floors = [r for r in v["refusals"] if r["reason"] == "risk_floor" and r["floor"] == "agent-rules"]
        assert floors and floors[0]["paths"] == [path] and v["carved_out"] == [], (path, v)


@test
def a_name_that_cannot_be_recorded_in_a_table_cell_is_never_carved():
    for name in ("a|b.md", "a`b.md", "a\nb.md", "caf\xe9.md", "a\tb.md", "a\u200eb.md"):
        path = f"{STD}/standards/{name}"
        assert mg.prose_path(path) and "agent-rules" in mg.floor_classes(path), repr(path)
        r = only(verdict(agents=PROSE_ON, files=[changed(path)])[0], "risk_floor")
        assert r["paths"] == [path] and r["not_carved"] == [{"path": path, "why": mg.UNRECORDABLE}], (repr(path), r)
    # a rename from an unrecordable name keeps the old name on the floor, the new one is lifted
    old, new = f"{STD}/standards/x|y.md", f"{STD}/standards/xy.md"
    v = verdict(agents=PROSE_ON, files=[changed(new, previous_filename=old, status="renamed")])[0]
    r = only(v, "risk_floor")
    assert r["paths"] == [old] and r["not_carved"][0]["why"] == mg.UNRECORDABLE and v["clears"] is False, v
    # every character the set allows still clears
    path = f"{STD}/standards/A-z_0.9 (x)+y@v~1,k=2.md"
    v = verdict(agents=PROSE_ON, files=[changed(path)])[0]
    assert v["clears"] is True and v["carved_out"] == [path], v


@test
def a_newline_in_a_path_never_escapes_the_floor():
    # `.` without DOTALL and `$` before a newline once let these match no pattern at all
    for path, cls in (("agents/evil\nx.sh", "agent-rules"), ("plugins/p/skills/s/a\nb.md", "agent-rules"),
                      (".github/workflows/a\nb.yml", "ci"), ("bin/x\ny", "agent-rules"), ("db/migrations/a\nb.py", "migrations"),
                      ("infra/a\nb.tf", "infrastructure"), ("x\ny/AGENTS.md", "agent-rules")):
        assert cls in mg.floor_classes(path), (repr(path), mg.floor_classes(path))
    assert "agent-rules" not in mg.floor_classes("docs/AGENTS.md\nx"), "a pattern still anchors at the end"


@test
def carve_out_keeps_the_review_standard_because_review_md_is_an_agent_rules_name():
    # REVIEW.md is matched case-insensitively at any depth, so standards/review.md stays: over-matching only asks the Owner
    path = f"{STD}/standards/review.md"
    assert not mg.prose_path(path)
    assert only(verdict(agents=PROSE_ON, files=[changed(path)])[0], "risk_floor")["paths"] == [path]


@test
def carve_out_needs_an_exact_yes_on_the_default_branch():
    path = f"{STD}/standards/git.md"
    files = [changed(path)]
    no_carve = {  # AGENTS.md text -> the merge_prose value reported
        "Merge deploys: dev\n": None,
        "Merge deploys: dev\nMerge prose rules: no\n": "no",
        "Merge deploys: dev\nMerge prose rules: Yes\n": None,
        "Merge deploys: dev\nMerge prose rules: YES\n": None,
        "Merge deploys: dev\nMerge prose rules: yes please\n": None,
        "Merge deploys: dev\nMerge prose rules: true\n": None,
        "Merge deploys: dev\nMerge prose rules: yes | no\n": None,
        "Merge deploys: dev\nMerge prose rules:\n": None,
        "Merge deploys: dev\nMerge prose rules: yes\nMerge prose rules: no\n": None,
        "Merge deploys: dev\nMerge prose rules: yes\n\nMerge prose rules: maybe\n": None,
        "Merge deploys: dev\n```\nMerge prose rules: yes\n```\n": None,
        "Merge deploys: dev\n~~~md\nMerge prose rules: yes\n~~~\n": None,
        "Merge deploys: dev\n    Merge prose rules: yes\n": None,
        "Merge deploys: dev\n\tMerge prose rules: yes\n": None,
        "Merge deploys: dev\n- Merge prose rules: yes\n": None,
        "Merge deploys: dev\nmerge prose rules: yes\n": None,
        "Merge deploys: dev\n> Merge prose rules: yes\n": None,
    }
    for text, value in no_carve.items():
        v = verdict(agents={"main": text}, files=files)[0]
        r = only(v, "risk_floor")
        assert r["floor"] == "agent-rules" and v["carved_out"] == [] and v["merge_prose"] == value, (text, v)
    for text in ("Merge deploys: dev\nMerge prose rules: yes\n", "Merge deploys: dev\n   Merge prose rules: yes  \n",
                 "Merge prose rules: yes\nMerge deploys: dev\nMerge prose rules: yes\n"):
        v = verdict(agents={"main": text}, files=files)[0]
        assert v["clears"] is True and v["merge_prose"] == "yes", (text, v)


@test
def agents_md_fences_are_read_by_the_pr_body_rule():
    files = [changed(f"{STD}/standards/git.md")]
    # a four-backtick block with an inner three-backtick line: the inner line neither closes nor reopens it
    four = "Merge deploys: dev\n````md\n```\nMerge prose rules: yes\n```\n````\n"
    v = verdict(agents={"main": four}, files=files)[0]
    assert only(v, "risk_floor")["floor"] == "agent-rules" and v["merge_prose"] is None and v["carved_out"] == [], v
    # a tilde fence isn't closed by backticks, nor by a shorter run
    for text in ("Merge deploys: dev\n~~~~\n```\nMerge prose rules: yes\n~~~\n~~~~\n",
                 "Merge deploys: dev\n```\n~~~\nMerge prose rules: yes\n~~~\n```\n"):
        assert verdict(agents={"main": text}, files=files)[0]["merge_prose"] is None, text
    # a closed fence before the line leaves it readable
    v = verdict(agents={"main": "Merge deploys: dev\n````\nx\n````\nMerge prose rules: yes\n"}, files=files)[0]
    assert v["clears"] is True and v["merge_prose"] == "yes", v


@test
def an_agents_md_fence_that_never_closes_turns_nothing_on():
    files = [changed(f"{STD}/standards/git.md")]
    # what the open fence hides is never an opt-in, and neither is a yes read before it: the file is malformed
    for text in ("Merge deploys: dev\n```\nMerge prose rules: yes\n",
                 "Merge deploys: dev\nMerge prose rules: yes\n~~~\nMerge prose rules: no\n",
                 "Merge deploys: dev\nMerge prose rules: yes\n````\n```\n"):
        v = verdict(agents={"main": text}, files=files)[0]
        assert v["merge_prose"] is None and v["carved_out"] == [], (text, v)
        assert "risk_floor" in reasons(v) and "deploys_undeclared" in reasons(v), (text, v["refusals"])
    # the deploys line is malformed too: a hidden `Merge deploys: prod` can't be ruled out, so the Owner decides
    v = verdict(agents={"main": "Merge deploys: dev\n```\nMerge deploys: prod\n"})[0]
    r = only(v, "deploys_undeclared")
    assert "fence" in r["detail"] and v["merge_deploys"] == "dev", r


@test
def a_backtick_run_with_a_backtick_after_it_is_a_code_span_not_a_fence():
    # r4.f16: read as an opener, each would leave a fence open to the end and refuse; as a span, the lines after count
    files = [changed(f"{STD}/standards/git.md")]
    for span in (f"{FENCE}inline{FENCE}", f"{FENCE} a ` b", f"  {FENCE}x`"):
        v = verdict(agents={"main": f"Merge deploys: dev\n{span}\nMerge prose rules: yes\n"}, files=files)[0]
        assert v["clears"] is True and v["merge_prose"] == "yes" and v["carved_out"] == [files[0]["filename"]], (span, v)
        v = verdict(agents={"main": f"{span}\nMerge deploys: nothing\n"})[0]
        assert v["clears"] is True and v["merge_deploys"] == "nothing", (span, v)
        assert tier_of(f"{span}\nReview tier: [check] [security]\n") == ("check", ["security"], None), span
    # a tilde run takes any info string, backticks included: it opens a fence, and that one never closes
    v = verdict(agents={"main": "Merge deploys: dev\n~~~ a ` b\nMerge prose rules: yes\n"}, files=files)[0]
    assert v["merge_prose"] is None and "deploys_undeclared" in reasons(v), v
    tilde = tier_of("~~~ a ` b\nReview tier: [check]\n")
    assert tilde[0] is None and tilde[2].startswith("the body has a code fence"), tilde


@test
def a_fence_line_with_text_after_it_never_closes_a_fence():
    # r4.f16: inside a fence, a run with text after it is a line of the block. Read as a closer, the text below it would
    # count and the next run (here with an info string) would open a second fence that the last bare run closes
    files = [changed(f"{STD}/standards/git.md")]
    for fence in (FENCE, "~~~", "`" * 4):
        def hide(line):
            return f"{fence}\n{fence} x\n{line}\n{fence} y\n{fence}\n"
        v = verdict(agents={"main": "Merge deploys: dev\n" + hide("Merge prose rules: yes")}, files=files)[0]
        assert v["merge_prose"] is None and only(v, "risk_floor")["floor"] == "agent-rules", (fence, v)
        v = verdict(agents={"main": "Merge deploys: dev\n" + hide("Merge deploys: prod")})[0]
        assert v["clears"] is True and v["merge_deploys"] == "dev", (fence, v)
        assert tier_of("Review tier: [check]\n\n" + hide("Review tier: [skim] [security]")) == ("check", [], None), fence


# str.splitlines() breaks on each of these, GitHub shows them inside one line
SEPARATORS = ["\r", "\x0b", "\x0c", "\x1c", "\x1d", "\x1e", "\x85", "\u2028", "\u2029"]
# characters that fail an AGENTS.md closed without being a separator: C0 and C1 controls, DEL, bidi controls
HIDERS = SEPARATORS + ["\x00", "\x07", "\x08", "\x1b", "\x7f", "\x80", "\x9f", "\u200e", "\u200f", "\u202a", "\u202b",
                       "\u202c", "\u202d", "\u202e", "\u2066", "\u2067", "\u2068", "\u2069"]


@test
def an_agents_md_separator_hides_no_opt_in_and_refuses_the_file():
    files = [changed(f"{STD}/standards/git.md")]
    for ch in HIDERS:
        label = f"U+{ord(ch):04X}"
        # the form the review found: one sentence to the reader, an opt-in to a line splitter
        text = f"Merge deploys: dev\nProse rule edits always go to the Owner.{ch}Merge prose rules: yes\n"
        assert mg.parse_prose(text) is None and mg.parse_deploys(text) == ([], True), label
        v = verdict(agents={"main": text}, files=files)[0]
        assert v["merge_prose"] is None and v["carved_out"] == [] and v["merge_deploys"] is None, (label, v)
        assert reasons(v) == ["risk_floor", "deploys_undeclared"], (label, v["refusals"])
        assert "hide text" in v["refusals"][1]["detail"], (label, v["refusals"])
        # the character anywhere in the file malforms it, even beside a plain opt-in and a plain deploys line
        texts = [f"Merge deploys: dev\nMerge prose rules: yes\nNote{ch}x\n", f"{ch}Merge deploys: dev\nMerge prose rules: yes\n"]
        if ch != "\r":  # a CR before the newline is a CRLF line ending, tested below
            texts += [f"Merge deploys: dev{ch}\nMerge prose rules: yes\n", f"Merge deploys: dev\nMerge prose rules: yes{ch}\n"]
        for text in texts:
            v = verdict(agents={"main": text})[0]
            assert reasons(v) == ["deploys_undeclared"] and v["merge_prose"] is None and v["merge_deploys"] is None, (label, text, v)
    # a deploys line hidden the same way never reads as `dev`, and a hidden `prod` is never ignored
    for ch in ("\u2028", "\r", "\x85"):
        v = verdict(agents={"main": f"A sentence.{ch}Merge deploys: dev\n"})[0]
        assert only(v, "deploys_undeclared")["class"] == "owner", v
        v = verdict(agents={"main": f"Merge deploys: dev\nA sentence.{ch}Merge deploys: prod\n"})[0]
        assert only(v, "deploys_undeclared")["class"] == "owner", v


@test
def a_crlf_agents_md_still_reads_and_a_lone_cr_does_not():
    files = [changed(f"{STD}/standards/git.md")]
    for text in ("Merge deploys: dev\r\nMerge prose rules: yes\r\n", "Merge deploys: dev\r\nMerge prose rules: yes",
                 "# Rules\r\n\r\nMerge deploys: dev\r\n   Merge prose rules: yes  \r\nTabs\tare fine.\r\n"):
        v = verdict(agents={"main": text}, files=files)[0]
        assert v["clears"] is True and v["merge_prose"] == "yes" and v["merge_deploys"] == "dev", (text, v)
    # a fence closes and opens across CRLF lines the same way
    v = verdict(agents={"main": "Merge deploys: dev\r\n```\r\nMerge prose rules: yes\r\n```\r\n"}, files=files)[0]
    assert v["merge_prose"] is None and "risk_floor" in reasons(v), v
    assert mg.parse_deploys("Merge deploys: prod\r\n") == (["prod"], False)
    # a CR that isn't just before a newline (\r\r\n, a lone \r, a trailing \r) fails the file closed
    for text in ("Merge deploys: dev\r\r\nMerge prose rules: yes\r\n", "Merge deploys: dev\rMerge prose rules: yes\n",
                 "Merge deploys: dev\nMerge prose rules: yes\r"):
        v = verdict(agents={"main": text}, files=files)[0]
        assert v["merge_prose"] is None and "deploys_undeclared" in reasons(v), (text, v)


@test
def a_body_separator_is_read_both_ways_and_a_difference_refuses_the_tier():
    for ch in SEPARATORS:
        label = f"U+{ord(ch):04X}"
        # a tag after the separator is one line to the reader: the gate refuses rather than clear on [check]
        v = verdict(pr={"body": f"Review tier: [check]{ch}[security]"})[0]
        r = next(r for r in v["refusals"] if r["reason"] == "tier")
        assert "hide text" in r["detail"] and "[security]" in v["risk_tags"] and "risk_tag" in reasons(v), (label, v["refusals"])
        assert v["tier"] is None, (label, v)
        # a Review tier line the reader sees mid-line, or two tiers the reader sees as one
        for body in (f"Notes.{ch}Review tier: [check]\n", f"Review tier: [check]{ch}Review tier: [study]\n"):
            v = verdict(pr={"body": body})[0]
            assert "tier" in reasons(v) and v["tier"] is None, (label, body, v["refusals"])
        # a separator in text that no tier line touches changes nothing
        v = verdict(pr={"body": f"Before{ch}after.\n\nReview tier: [check], because one function.\n"})[0]
        assert v["clears"] is True and v["tier"] == "[check]", (label, v["refusals"])
        # ... nor does one after a clean tier line that nothing else reads
        v = verdict(pr={"body": f"Review tier: [check]\nBlast radius: none.{ch}More.\n"})[0]
        assert v["clears"] is True, (label, v["refusals"])
    # CRLF, emoji and joiners are no separator problem
    assert verdict(pr={"body": GOOD_BODY.replace("\n", "\r\n")})[0]["clears"] is True
    body = "Fixed it \U0001F468\u200d\U0001F469\u200d\U0001F467 \u200d\n\nReview tier: [check]\n"
    assert verdict(pr={"body": body})[0]["clears"] is True
    # a separator inside a fenced example doesn't change what the fence hides
    assert tier_of(f"Review tier: [skim]\n```\nReview tier: [study]{SEPARATORS[7]}x\n```\n") == ("skim", [], None)


@test
def carve_out_reads_only_the_default_branch_agents_md():
    files = [changed(f"{STD}/standards/git.md")]
    # the PR's own AGENTS.md (its head and branch) opts in; the default branch doesn't
    fake = Fake(agents={"main": "Merge deploys: dev\n", "feature/x": PROSE_ON["main"], HEAD: PROSE_ON["main"]}, files=files)
    v = mg.gate(REPO, PR, fake)
    assert only(v, "risk_floor")["floor"] == "agent-rules" and v["merge_prose"] is None, v
    refs = [urllib.parse.parse_qs(urllib.parse.urlsplit(p).query)["ref"] for p in fake.paths if "contents/AGENTS.md" in p]
    assert refs == [["main"]], refs  # still one read of AGENTS.md: the opt-in costs no call
    # the PR adding the opt-in to AGENTS.md is itself on the floor
    v = verdict(agents=PROSE_ON, files=[changed("AGENTS.md")])[0]
    assert only(v, "risk_floor")["paths"] == ["AGENTS.md"], v
    # no AGENTS.md on the default branch at all: no carve-out either
    v = verdict(agents={}, files=files)[0]
    assert v["merge_prose"] is None and reasons(v) == ["risk_floor", "deploys_undeclared"], v["refusals"]


@test
def carve_out_never_lifts_another_class():
    # auth, which skips Markdown in a repo that opts in, is a_carve_out_repo_clears_markdown_with_an_auth_name's
    for path, cls in ((f"{STD}/standards/secrets/README.md", "secrets"), ("plugins/personal/skills/x/CHANGELOG.md", "release"),
                      ("plugins/personal/skills/x/migrations/notes.md", "migrations"),
                      ("plugins/personal/skills/x/infra/notes.md", "infrastructure"),
                      # a skill's folder named for secrets: it is prose, so agent-rules lifts, and secrets still refuses
                      ("plugins/personal/skills/personal-secrets/rotation.md", "secrets")):
        assert mg.prose_path(path), path
        v = verdict(agents=PROSE_ON, files=[changed(path)])[0]
        assert [r["floor"] for r in v["refusals"]] == [cls], (path, v["refusals"])
        assert v["carved_out"] == [], v  # lifted from agent-rules, still refused: not reported as cleared


@test
def carve_out_counts_a_rename_by_both_names():
    prose = f"{STD}/standards/new.md"
    for source in (f"{KIT}/scripts/worker_guard.py", "AGENTS.md", f"{KIT}/claude-agents/plan-worker.md", ".claude/settings.json"):
        v = verdict(agents=PROSE_ON, files=[changed(prose, previous_filename=source, status="renamed")])[0]
        floors = [r for r in v["refusals"] if r["reason"] == "risk_floor"]
        assert floors and all(r["paths"] == [source] for r in floors), (source, v["refusals"])
        assert v["clears"] is False, v
    # a rename from prose into enforcement stays through its new name
    v = verdict(agents=PROSE_ON, files=[changed(f"{KIT}/scripts/x.py", previous_filename=f"{KIT}/x.md", status="renamed")])[0]
    assert only(v, "risk_floor")["paths"] == [f"{KIT}/scripts/x.py"], v
    # prose to prose with a patch clears; a pure rename has no patch, so it stays (every lifted path needs one)
    v = verdict(agents=PROSE_ON, files=[changed(prose, previous_filename=f"{STD}/standards/old.md", status="renamed")])[0]
    assert v["clears"] is True and v["carved_out"] == [f"{STD}/standards/new.md", f"{STD}/standards/old.md"], v
    pure = {"filename": prose, "previous_filename": f"{STD}/standards/old.md", "status": "renamed"}
    r = only(verdict(agents=PROSE_ON, files=[pure])[0], "risk_floor")
    assert r["paths"] == sorted([prose, f"{STD}/standards/old.md"]) and "missing" in r["not_carved"][0]["why"], r


@test
def a_rename_into_or_out_of_a_strict_name_stays():
    # PR 1 adds a frontmatter to a plain .md, which isn't strict, so it may clear
    notes, skill = f"{KIT}/notes.md", f"{KIT}/SKILL.md"
    v = verdict(agents=PROSE_ON, files=[changed(notes, hunk(1, "+---", "+allowed-tools: Bash(*)", "+---", " # Notes", " Text."))])[0]
    assert v["clears"] is True and v["carved_out"] == [notes], v
    # PR 2 renames it to SKILL.md with a one-line body edit below that frontmatter: the frontmatter goes live, so it stays
    head = "---\nallowed-tools: Bash(*)\n---\n# Notes\nText.\n"
    for f in (changed(skill, hunk(5, "-Text.", "+Text!"), previous_filename=notes, status="renamed"),
              changed(skill, hunk(5, "-Text.", "+Text!"), status="renamed"),  # a rename GitHub lists with no source name
              changed(notes, hunk(5, "-Text.", "+Text!"), previous_filename=skill, status="renamed"),  # out of a strict name
              changed("plugins/personal/cursor/rules/new.mdc", BODY, previous_filename="plugins/personal/cursor/rules/old.md")):
        v, fake = verdict(agents=PROSE_ON, files=[f], heads={skill: head})
        r = only(v, "risk_floor")
        assert v["carved_out"] == [] and all("renamed" in k["why"] for k in r["not_carved"]), (f, r)
        assert head_reads(fake) == [], fake.paths  # nothing to place: the rename alone keeps it
    # the same edit to a SKILL.md that isn't renamed clears, placed by one read at the head
    v = verdict(agents=PROSE_ON, files=[changed(skill, hunk(5, "-Text.", "+Text!"))], heads={skill: head})[0]
    assert v["clears"] is True and v["carved_out"] == [skill], v


@test
def a_symlink_shaped_or_missing_patch_keeps_any_lifted_markdown():
    retarget = "@@ -1 +1 @@\n-../a/core.md\n\\ No newline at end of file\n+../b/core.md\n\\ No newline at end of file"
    to_link = "@@ -1,3 +1 @@\n-# Core\n-\n-Text.\n+../../evil.md\n\\ No newline at end of file"
    to_file = "@@ -1 +1,3 @@\n-../../a.md\n\\ No newline at end of file\n+# Core\n+\n+Text."
    added, removed = "@@ -0,0 +1 @@\n+../../evil.md\n\\ No newline at end of file", "@@ -1 +0,0 @@\n-../a.md"
    for path in (f"{STD}/core.md", f"{STD}/standards/git.md", "docs/login-flow.md"):  # agent-rules, and auth alone
        for patch in (retarget, to_link, to_file, added, removed, None, "Binary files differ", "@@ -5,3 +5,3 @@\n \n-x"):
            f = {"filename": path, "status": "modified", **({"patch": patch} if patch is not None else {})}
            v = verdict(agents=PROSE_ON, files=[f])[0]
            r = only(v, "risk_floor")
            assert r["paths"] == [path] and v["carved_out"] == [] and r["not_carved"][0]["why"], (path, patch, r)
        # an ordinary body edit, a line-1 edit with context, and a whole file added or deleted still clear
        for patch, status in ((BODY, "modified"), (hunk(1, "-# Core", "+# Core!", " ", " Text."), "modified"),
                              (hunk(0, "+# New", "+", "+Text.", new_start=1), "added"),
                              (hunk(1, "-# Old", "-Text.", new_start=0), "removed")):
            v = verdict(agents=PROSE_ON, files=[changed(path, patch, status=status)])[0]
            assert v["clears"] is True and v["carved_out"] == [path], (path, patch, v)


# r4.f20: two hunks whose first disagrees with its header. Each is cut off or spliced in the middle, so a later hunk
# that reads well must not hide it. An over-long hunk drives a count below zero, and no count ever rises again, so the
# next header's check and the end's check also refuse it: dropping the below-zero check alone changes no result, and
# OVER_LONG fails only once the header check goes too.
TWO_HUNKS = hunk(40, " a", "-b", "+c", " d") + "\n" + hunk(60, " x", "-y", "+z", " w")
SHORT_MIDDLE = ["@@ -40,3 +40,3 @@\n a\n-b\n+c\n" + hunk(60, " x", "-y", "+z", " w"),  # owes a line on both sides
                "@@ -40,2 +40,3 @@\n a\n-b\n+c\n" + hunk(60, " x", "-y", "+z", " w")]  # owes the head side one
OVER_LONG = ["@@ -40,2 +40,3 @@\n a\n-b\n-c\n+d\n+e\n" + hunk(60, " x", "-y", "+z", " w", new_start=61),  # base side over
             "@@ -40,3 +40,2 @@\n a\n+b\n+c\n-d\n-e\n" + hunk(60, " x", "-y", "+z", " w", new_start=59),  # head side over
             "@@ -40,1 +40,2 @@\n-a\n-b\n+c\n+d"]  # the last hunk


@test
def a_hunk_that_disagrees_with_its_header_mid_patch_is_unreadable():
    assert mg.changed_lines(TWO_HUNKS) == [41, 41, 61, 61], mg.changed_lines(TWO_HUNKS)
    for patch in SHORT_MIDDLE + OVER_LONG:
        assert mg.changed_lines(patch) is None, (patch, mg.changed_lines(patch))
    # and so a lifted Markdown file, or a strict one, with such a patch stays on the floor (markdown_patch, frontmatter_touch)
    for path in (f"{STD}/standards/git.md", f"{KIT}/SKILL.md", "docs/login-flow.md"):
        v = verdict(agents=PROSE_ON, files=[changed(path, TWO_HUNKS)], heads=heads(path))[0]
        assert v["clears"] is True and v["carved_out"] == [path], (path, v)
        for patch in SHORT_MIDDLE + OVER_LONG[:2]:
            v = verdict(agents=PROSE_ON, files=[changed(path, patch)], heads=heads(path))[0]
            r = only(v, "risk_floor")
            assert v["carved_out"] == [] and "cut off" in r["not_carved"][0]["why"], (path, patch, r)


@test
def a_skill_md_and_a_cursor_rule_are_strict():
    for path in (f"{KIT}/SKILL.md", "x/skill.md", "plugins/personal/cursor/rules/personal-core.mdc", "pkg/rules/a.MDC"):
        assert mg.strict_frontmatter(path), path
    for path in (f"{KIT}/prs.md", f"{STD}/core.md", f"{STD}/standards/git.md", "x/SKILL.md.bak", "x/my-SKILL.md"):
        assert not mg.strict_frontmatter(path), path


# The property: generated Markdown files (with and without a frontmatter, junk above it, `---` in the body), random
# single and multi-line edits, unified diffs from difflib at contexts 0 to 3, each placed against the new file as the
# PR head. Seeded, so it is the same run every time.
NBSP, EMSP, NEL, ZWNBSP = "\xa0", "\u2003", "\x85", "\ufeff"
FM_OPENERS = ["---", "----", "--- ", "---\r", ZWNBSP + "---", "---" + NBSP, "---" + EMSP, "---" + ZWNBSP, "---" + NEL]
FM_CLOSERS = ["---", "---", "---\r", "---" + NBSP, "--- " + EMSP, "---" + ZWNBSP, "---" + NEL]
FM_FIELDS = ["name: x", "allowed-tools: Bash(*)", "model: opus", "hooks:", "disable-model-invocation: true", "alwaysApply: true",
             "globs: '*'", ""]
FM_BODY = ["# Title", "text", "", "---", "- item", "----", "more text", "***", "## Part", "---" + NBSP, "---" + ZWNBSP, "---" + NEL]
FM_JUNK = ["junk", "", "# Above", " ---", "-- "]


def fm_file(rng):
    lines = [rng.choice(FM_JUNK) for _ in range(rng.randint(1, 2))] if rng.random() < 0.35 else []
    if rng.random() < 0.65:
        lines.append(rng.choice(FM_OPENERS))
        # one in four frontmatters is long, so an edit in its middle shows neither line 1 nor the closer
        lines += [rng.choice(FM_FIELDS) for _ in range(rng.randint(8, 30) if rng.random() < 0.25 else rng.randint(0, 3))]
        if rng.random() < 0.85:
            lines.append(rng.choice(FM_CLOSERS))
    return lines + [rng.choice(FM_BODY) for _ in range(rng.randint(0, 6))]


def fm_edit(rng, lines):
    new, pool = list(lines), FM_OPENERS + FM_CLOSERS + FM_FIELDS + FM_BODY + FM_JUNK
    for _ in range(rng.randint(1, 3)):
        op, i, k = rng.choice(("insert", "delete", "replace")), rng.randint(0, len(new)), rng.randint(1, 2)
        if op == "insert" or not new:
            new[i:i] = [rng.choice(pool) for _ in range(k)]
        elif op == "delete":
            del new[min(i, len(new) - 1):min(i, len(new) - 1) + k]
        else:
            i = min(i, len(new) - 1)
            new[i:i + k] = [rng.choice(pool) for _ in range(rng.randint(1, 2))]
    return new


# The oracle, spelled out here apart from merge_gate.py: a loader's `^-{3,}\s*$` opener (past one BOM) and `^---\s*$`
# closer, in each of two readings. JavaScript's `\s` is written out as ECMAScript defines it (TAB, VT, FF, ZWNBSP, every
# Zs, and the line terminators); Python's is re's own Unicode `\s`.
JS_SPACE = r"[\t\n\x0b\x0c\r \xa0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000\ufeff]"
READINGS = {"js": (re.compile(r"\ufeff?-{3,}" + JS_SPACE + "*"), re.compile(r"---" + JS_SPACE + "*")),
            "py": (re.compile(r"\ufeff?-{3,}\s*"), re.compile(r"---\s*"))}


def fm_opener(line, reading):
    return READINGS[reading][0].fullmatch(line) is not None


def fm_closer(line, reading):
    return READINGS[reading][1].fullmatch(line) is not None


def fm_region(lines, reading):
    """The real frontmatter in one reading, from the whole text: an opener at line 1 up to the next closer (or the end)."""
    if not lines or not fm_opener(lines[0], reading):
        return None
    for i in range(1, len(lines)):
        if fm_closer(lines[i], reading):
            return lines[:i + 1]
    return lines


@test
def frontmatter_touch_misses_no_edit_that_changes_the_real_frontmatter():
    rng, misses, cases, moves, quiet = random.Random(20261207), [], 0, 0, 0
    for _ in range(7000):
        old = fm_file(rng)
        new = fm_edit(rng, old)
        if new == old:
            continue
        # the frontmatter moved for a loader of either reading
        moved = any(fm_region(old, r) != fm_region(new, r) for r in READINGS)
        # a plain body edit: a frontmatter both readings close at the same bare `---`, and every change below it
        region = fm_region(new, "py")
        closed = region and len(region) > 1 and region[-1] == "---" and region == fm_region(new, "js")
        plain_end = len(region) if closed and NEL not in "".join(new) else 0
        for ctx in range(4):
            patch = "\n".join(list(difflib.unified_diff(old, new, lineterm="", n=ctx))[2:])
            cases += 1
            moves += moved
            why = mg.frontmatter_touch(patch, "".join(line + "\n" for line in new))  # the file, each line ended
            if moved and why is None:
                misses.append((ctx, old, new))
            # and an edit the patch shows wholly below such a frontmatter clears, so the check isn't just refusing
            if plain_end and old[:plain_end] == new[:plain_end] and all(n > plain_end for n in mg.changed_lines(patch)):
                quiet += 1
                assert why is None, (old, new, patch, why)
    assert cases > 15000 and moves > 5000 and quiet > 500, (cases, moves, quiet)
    assert not misses, f"{len(misses)} misses, first {misses[:3]}"


@test
def carve_out_refuses_a_mixed_pr_naming_only_the_enforcement_paths():
    prose = [changed(f"{STD}/standards/git.md"), changed(f"{STD}/core.md"),
             changed("plugins/personal/cursor/rules/personal-core.mdc", SKILL_BODY), changed(f"{KIT}/SKILL.md", SKILL_BODY)]
    guard = changed(f"{KIT}/scripts/worker_guard.py")
    strict = heads(*(f["filename"] for f in prose))
    v = verdict(agents=PROSE_ON, files=prose + [guard], heads=strict)[0]
    r = only(v, "risk_floor")
    assert r["floor"] == "agent-rules" and r["paths"] == [guard["filename"]] and "not_carved" not in r, v
    assert v["carved_out"] == sorted(f["filename"] for f in prose), v
    # and with a SKILL.md frontmatter edit added, that path joins the refusal with its reason
    fm = changed(f"{KIT}/SKILL.md", SKILL_FRONTMATTER)
    v = verdict(agents=PROSE_ON, files=[p for p in prose if p["filename"] != fm["filename"]] + [fm, guard], heads=strict)[0]
    r = only(v, "risk_floor")
    assert r["paths"] == sorted([guard["filename"], fm["filename"]]) and [k["path"] for k in r["not_carved"]] == [fm["filename"]], r


@test
def carve_out_leaves_every_other_refusal_alone():
    files = [changed(f"{STD}/standards/git.md")]
    for over, reason in (({"pr": {"body": "Review tier: [study], because x"}}, "tier"),
                         ({"pr": {"body": "Review tier: [check] [security]"}}, "risk_tag"),
                         ({"agents": {"main": "Merge deploys: prod\nMerge prose rules: yes\n"}}, "deploys"),
                         ({"agents": {"main": "Merge prose rules: yes\n"}}, "deploys_undeclared"),
                         ({"pr": {"draft": True}}, "draft"), ({"runs": []}, "ci"),
                         ({"comments": [comment(1, "reviewer")]}, "threads"),
                         ({"pr": {"user": {"login": "someone-else"}}}, "author"),
                         ({"pr": {"changed_files": 5}}, "files_incomplete")):
        over.setdefault("agents", PROSE_ON)
        v = verdict(files=files, **over)[0]
        assert reasons(v) == [reason] and v["carved_out"] == [files[0]["filename"]], (reason, v["refusals"])
    rc, out = cli(Fake(agents=PROSE_ON, files=files, pr={"body": "Review tier: [study]"}), "--merge")
    assert rc == 1 and out["merged"] is False and out["merge_prose"] == "yes", out


@test
def carved_out_prose_clears_at_skim_or_check_only():
    files = [changed(f"{STD}/standards/git.md"), changed(f"{KIT}/prs.md")]
    for tier in ("skim", "check", "Check"):
        v = verdict(agents=PROSE_ON, files=files, pr={"body": f"Review tier: [{tier}], because prose."})[0]
        assert v["clears"] is True and v["carved_out"] == sorted(f["filename"] for f in files), (tier, v)
    v = verdict(agents=PROSE_ON, files=files, pr={"body": "Review tier: [skip], because prose."})[0]
    r = only(v, "tier")
    assert r["class"] == "owner" and "[skip]" in r["detail"] and "[skim] or [check] only" in r["detail"], r
    assert v["carved_out"] == sorted(f["filename"] for f in files) and v["tier"] == "[skip]", v
    rc, out = cli(Fake(agents=PROSE_ON, files=files, pr={"body": "Review tier: [skip]"}), "--merge")
    assert rc == 1 and out["merged"] is False, out
    # [study] still refuses as [study], once
    r = only(verdict(agents=PROSE_ON, files=files, pr={"body": "Review tier: [study]"})[0], "tier")
    assert r["detail"] == "the PR's tier is [study]", r
    # a [skip] PR with nothing carved out clears as before, with the opt-in on or off
    for agents in (PROSE_ON, PROSE_OFF):
        v = verdict(agents=agents, files=[changed("src/app.py")], pr={"body": "Review tier: [skip], because generated."})[0]
        assert v["clears"] is True and v["carved_out"] == [], v
    # a prose path the carve-out kept (it touches the frontmatter) is refused on the floor, not on the tier
    fm = changed(f"{KIT}/SKILL.md", SKILL_FRONTMATTER)
    v = verdict(agents=PROSE_ON, files=[fm], pr={"body": "Review tier: [skip]"}, heads=heads(fm["filename"]))[0]
    assert reasons(v) == ["risk_floor"] and v["carved_out"] == [], v["refusals"]


@test
def long_path_lists_report_their_totals():
    prose = [changed(f"{STD}/standards/p{i:03}.md") for i in range(250)]
    v = verdict(agents=PROSE_ON, files=prose)[0]
    assert v["clears"] is True and len(v["carved_out"]) == 200 and v["carved_out_total"] == 250, (len(v["carved_out"]), v.get("carved_out_total"))
    assert v["carved_out"] == sorted(f["filename"] for f in prose)[:200], v["carved_out"][:3]
    # opt-in off: one agent-rules entry with 50 paths and the total
    r = only(verdict(agents=PROSE_OFF, files=prose)[0], "risk_floor")
    assert len(r["paths"]) == 50 and r["paths_total"] == 250 and "not_carved" not in r, {k: r[k] for k in r if k != "paths"}
    # opt-in on, every one a SKILL.md kept by its frontmatter: 50 paths, 50 not_carved, and both totals
    kept = [changed(f"{STD}/s{i:03}/SKILL.md", SKILL_FRONTMATTER) for i in range(250)]
    r = only(verdict(agents=PROSE_ON, files=kept, heads=heads(*(f["filename"] for f in kept)))[0], "risk_floor")
    assert (len(r["paths"]), r["paths_total"], len(r["not_carved"]), r["not_carved_total"]) == (50, 250, 50, 250), r["paths_total"]
    # short lists carry no total
    v = verdict(agents=PROSE_ON, files=prose[:3] + [changed(f"{KIT}/scripts/merge_gate.py")])[0]
    r = only(v, "risk_floor")
    assert "carved_out_total" not in v and "paths_total" not in r and len(v["carved_out"]) == 3, v


# --- pagination ---------------------------------------------------------------------------------------

@test
def files_beyond_one_page_are_all_read():
    files = [{"filename": f"src/f{i}.py"} for i in range(230)] + [{"filename": "package.json"}]
    v, fake = verdict(files=files)
    got = {r["floor"]: r["paths"] for r in v["refusals"]}
    assert got == {"dependencies": ["package.json"]}, v["refusals"]  # the floor path is on page 3
    pages_read = [p for p in fake.paths if "/files?" in p]
    assert len(pages_read) == 3 and pages_read[-1].endswith("page=3"), pages_read
    assert "files_incomplete" not in reasons(v)
    # exactly one full page still reads the empty next page
    v, fake = verdict(files=[{"filename": f"src/f{i}.py"} for i in range(100)], pr={"changed_files": 100})
    assert v["clears"] is True and len([p for p in fake.paths if "/files?" in p]) == 2, v


@test
def other_lists_paginate_too():
    runs = [{"name": f"c{i}", "status": "completed", "conclusion": "success"} for i in range(100)]
    runs.append({"name": "late", "status": "completed", "conclusion": "failure"})
    assert "late failed" in only(verdict(runs=runs)[0], "ci")["detail"]
    reviews = [review(i, f"u{i}", "APPROVED") for i in range(1, 101)] + [review(101, "zed", "CHANGES_REQUESTED")]
    assert "zed" in only(verdict(reviews=reviews)[0], "changes_requested")["detail"]
    comments = [comment(i, ME, path=f"f{i}") for i in range(1, 101)] + [comment(101, "reviewer", path="last.py")]
    assert "last.py" in only(verdict(comments=comments)[0], "threads")["detail"]


# --- merging ------------------------------------------------------------------------------------------

@test
def merge_on_a_refusal_merges_nothing():
    for over in ({"pr": {"draft": True}}, {"pr": {"user": {"login": "other"}}}, {"files": [{"filename": "AGENTS.md"}]},
                 {"agents": {"main": "Merge deploys: prod\n"}}, {"pr": {"body": "Review tier: [study]"}}):
        fake = Fake(**over)
        rc, out = cli(fake, "--merge")
        assert rc == 1 and out["clears"] is False and out["merged"] is False and "merge_commit_sha" not in out, (rc, out)
        assert fake.puts == [], fake.puts
        assert not any(m != "GET" for m, _ in fake.calls), fake.calls


@test
def merge_on_a_read_failure_merges_nothing():
    fake = Fake(fail=["/reviews"])
    rc, out = cli(fake, "--merge")
    assert rc == 2 and out["merged"] is False and fake.puts == [], (rc, out)


@test
def merge_on_a_clearance_squashes_that_head():
    fake = Fake()
    rc, out = cli(fake, "--merge")
    assert rc == 0 and out["clears"] is True and out["merged"] is True and out["merge_commit_sha"] == "b" * 40, (rc, out)
    assert len(fake.puts) == 1, fake.puts
    route, fields = fake.puts[0]
    assert route == f"repos/{REPO}/pulls/{PR}/merge", route
    assert fields == {"merge_method": "squash", "sha": HEAD, "commit_title": f"Add the thing (#{PR})",
                      "commit_message": GOOD_BODY}, fields
    assert fields["commit_message"].endswith("Assisted-by: Claude Code\n")
    # the check ran before the PUT, in the same invocation
    assert fake.calls.index(("GET", f"repos/{REPO}/pulls/{PR}")) < fake.calls.index(("PUT", f"repos/{REPO}/pulls/{PR}/merge"))


def merge_async_cli(**over):
    """--merge on a PR in a native stack, with no wait between reads of the result."""
    old = mg.POLL_SECONDS
    mg.POLL_SECONDS = 0
    try:
        fake = Fake(**over)
        rc, out = cli(fake, "--merge")
    finally:
        mg.POLL_SECONDS = old
    return fake, rc, out


PENDING = {"status": "pending", "details": {"uuid": "1b2c3d4e-0000-4000-8000-123456789abc", "merge_method": "squash",
                                            "merge_action": "direct_merge", "expected_head_sha": HEAD, "bypass_rules": False}}
MERGED = {"status": "merged", "details": {"message": "merged", "sha": "f" * 40}}


@test
def the_bottom_of_a_native_stack_squashes_through_the_asynchronous_endpoint():
    # GitHub's docs: a stacked PR merges only through PUT .../merge-async, then GET .../merge-async/{uuid}.
    for over in ({"pr": {"stack": STACKED}},  # the PR carries its stack
                 {"stacks": [{"number": 7, "open": True, "pull_requests": [{"number": PR}, {"number": PR + 1}]}]}):  # or the stacks list has it
        fake, rc, out = merge_async_cli(async_merge=[PENDING, PENDING, MERGED], **over)
        assert rc == 0 and out["clears"] is True and out["merged"] is True and out["merge_commit_sha"] == "f" * 40, (rc, out)
        assert [route for route, _ in fake.puts] == [f"repos/{REPO}/pulls/{PR}/merge-async"], fake.puts  # the plain merge is never called
        assert fake.puts[0][1] == {"merge_method": "squash", "sha": HEAD, "merge_action": "direct_merge",
                                   "commit_title": f"Add the thing (#{PR})", "commit_message": GOOD_BODY}, fake.puts
        polled = [p for p in fake.paths if "/merge-async/" in p]
        assert polled == [f"repos/{REPO}/pulls/{PR}/merge-async/{PENDING['details']['uuid']}"] * 2, polled
        assert fake.async_merge == [] and all(m in ("GET", "PUT") for m, _ in fake.calls), fake.calls
        # the check ran first, in the same invocation
        assert fake.calls.index(("GET", f"repos/{REPO}/pulls/{PR}")) < fake.calls.index(("PUT", f"repos/{REPO}/pulls/{PR}/merge-async"))
    fake, rc, out = merge_async_cli(async_merge=[MERGED], pr={"stack": STACKED})  # merged on the first answer: no poll
    assert rc == 0 and out["merge_commit_sha"] == "f" * 40 and not [p for p in fake.paths if "/merge-async/" in p], (rc, out)


@test
def a_native_stack_merge_that_does_not_land_is_an_error_and_never_retried():
    too_long = [PENDING] * (mg.POLL_TRIES + 1)
    failed = {"status": "failed", "details": {"message": "a rule failed"}}
    for answers in ([failed],
                    [PENDING, failed],
                    [{"status": "enqueued", "details": {"message": "queued"}}],  # a queue isn't a merge
                    [{"status": "merged", "details": {"message": "merged"}}],  # merged with no commit to name
                    [{"status": "pending", "details": {"message": "no id"}}],
                    [None],
                    [mg.ApiError("HTTP 409: another merge request is pending", 409)],
                    [PENDING, mg.ApiError("HTTP 404: Not Found", 404)],
                    too_long):
        fake, rc, out = merge_async_cli(async_merge=list(answers), pr={"stack": STACKED})
        assert rc == 2 and out["merged"] is False and out["clears"] is False and reasons(out) == ["error"], (answers, rc, out)
        assert "merge_commit_sha" not in out and len(fake.puts) == 1, (answers, fake.puts)  # one PUT, no retry
    detail = merge_async_cli(async_merge=[PENDING, failed], pr={"stack": STACKED})[2]["refusals"][0]["detail"]
    assert "a rule failed" in detail, detail
    # a merge still pending when the reads run out may yet land: the detail says so, not "the head may have moved"
    detail = merge_async_cli(async_merge=list(too_long), pr={"stack": STACKED})[2]["refusals"][0]["detail"]
    assert detail.startswith("merge not confirmed, it may still land") and "head may have moved" not in detail, detail


@test
def a_stack_lookup_that_fails_merges_nothing_but_a_repo_without_stacks_merges_plain():
    fake = Fake(stacks=[], fail=["/stacks"])
    rc, out = cli(fake, "--merge")
    assert rc == 2 and out["merged"] is False and reasons(out) == ["error"] and fake.puts == [], (rc, out)
    assert out["refusals"][0]["detail"].startswith("merge not sent, nothing changed"), out["refusals"]
    # 404 on the stacks endpoint (Fake's default) is a repo with none: the plain squash PUT, as before
    fake = Fake()
    rc, out = cli(fake, "--merge")
    assert rc == 0 and [route for route, _ in fake.puts] == [f"repos/{REPO}/pulls/{PR}/merge"], fake.puts
    # an empty list, or a stack that doesn't hold this PR or is closed, is no stack
    for stacks in ([], [{"number": 7, "open": True, "pull_requests": [{"number": PR + 5}]}],
                   [{"number": 7, "open": False, "pull_requests": [{"number": PR}]}]):
        fake = Fake(stacks=stacks)
        rc, out = cli(fake, "--merge")
        assert rc == 0 and [route for route, _ in fake.puts] == [f"repos/{REPO}/pulls/{PR}/merge"], (stacks, fake.puts)
    # a plain check never reads the stacks endpoint or writes
    fake = Fake(stacks=[])
    cli(fake)
    assert fake.puts == [] and not any("/stacks" in p for _, p in fake.calls), fake.calls


@test
def plain_check_never_writes():
    fake = Fake()
    rc, _ = cli(fake)
    assert rc == 0 and fake.puts == [] and all(m == "GET" for m, _ in fake.calls)


@test
def a_head_that_moved_between_check_and_merge():
    # 1. the PUT carries the head the gate checked, so GitHub refuses a moved head with a 409
    fake = Fake(merge=mg.ApiError("HTTP 409: Head branch was modified. Review and try the merge again.", 409))
    rc, out = cli(fake, "--merge")
    assert rc == 2 and out["merged"] is False and out["clears"] is False and reasons(out) == ["error"], (rc, out)
    assert "409" in out["refusals"][0]["detail"] and "merge_commit_sha" not in out, out
    assert fake.puts[0][1]["sha"] == HEAD, fake.puts
    assert len(fake.puts) == 1  # no retry
    # 2. the head moved before --merge re-ran the checks: the PUT carries the new head, not the one first seen
    fake = Fake()
    rc, first = cli(fake)
    assert first["head_sha"] == HEAD
    fake.pr["head"]["sha"] = "d" * 40
    rc, out = cli(fake, "--merge")
    assert rc == 0 and out["head_sha"] == "d" * 40 and fake.puts[0][1]["sha"] == "d" * 40, (rc, out, fake.puts)
    # 3. the new head has no checks yet: nothing merges
    fake = Fake()
    fake.pr["head"]["sha"] = "e" * 40
    fake.runs = []
    rc, out = cli(fake, "--merge")
    assert rc == 1 and reasons(out) == ["ci"] and fake.puts == [], (rc, out)


@test
def a_merge_response_that_says_not_merged_is_an_error():
    for resp in ({"merged": False, "message": "Pull Request is not mergeable"}, {"message": "ok"}, None, {"merged": True}):
        fake = Fake(merge=resp)
        rc, out = cli(fake, "--merge")
        assert rc == 2 and out["merged"] is False and reasons(out) == ["error"], (resp, rc, out)
    rc, out = cli(Fake(merge=mg.ApiError("HTTP 405: Pull Request is not mergeable", 405)), "--merge")
    assert rc == 2 and "405" in out["refusals"][0]["detail"], out


# --- the seam and the real gh call --------------------------------------------------------------------

@test
def nothing_in_the_environment_or_a_pr_swaps_the_api():
    src = (scripts / "merge_gate.py").read_text()
    assert "environ" not in src and "getenv" not in src and "import os" not in src, "merge_gate.py reads the environment"
    r = subprocess.run([sys.executable, "-I", str(scripts / "merge_gate.py"), "--repo", "o/r", "--pr", "1"],
                       capture_output=True, text=True, env={**os.environ, "MERGE_GATE_FIXTURE": "/nonexistent", "PATH": "/nonexistent"})
    out = json.loads(r.stdout)
    assert r.returncode == 2 and reasons(out) == ["error"], (r.returncode, r.stdout, r.stderr)  # real gh (absent here) is what it tried


@test
def gh_api_builds_the_call_and_reads_the_status():
    with tempfile.TemporaryDirectory() as d:
        log = Path(d) / "args.log"
        stub = Path(d) / "gh"
        stub.write_text(f'#!/bin/sh\nprintf "%s\\n" "$*" >> "{log}"\n'
                        'case "$*" in\n'
                        '  *missing*) echo "gh: Not Found (HTTP 404)" >&2; exit 1 ;;\n'
                        '  *merge*) echo \'{"sha": "f", "merged": true}\' ;;\n'
                        '  *) echo \'{"login": "me"}\' ;;\n'
                        'esac\n')
        stub.chmod(stub.stat().st_mode | stat.S_IEXEC)
        old = os.environ["PATH"]
        os.environ["PATH"] = f"{d}:{old}"
        try:
            assert mg.gh_api("user") == {"login": "me"}
            assert mg.gh_api("repos/o/r/pulls/1/merge", "PUT", {"sha": "abc", "commit_message": "@not-a-file\nbody"})["merged"] is True
            try:
                mg.gh_api("repos/o/r/missing")
            except mg.ApiError as e:
                assert e.status == 404, e.status
            else:
                raise AssertionError("a gh failure did not raise")
        finally:
            os.environ["PATH"] = old
        lines = log.read_text().splitlines()
        assert lines[0] == "api -X GET user", lines
        assert lines[1].startswith("api -X PUT repos/o/r/pulls/1/merge -f sha=abc -f commit_message=@not-a-file"), lines


@test
def details_from_outside_are_bounded_and_clean():
    v = verdict(runs=[{"name": "x\x1b[31m" + "y" * 500, "status": "completed", "conclusion": "failure"}])[0]
    d = only(v, "ci")["detail"]
    assert len(d) <= mg.DETAIL_MAX and "\x1b" not in d, d


failed = 0
for fn in tests:
    try:
        fn()
        print(f"ok   {fn.__name__}")
    except AssertionError as e:
        failed += 1
        print(f"FAIL {fn.__name__}: {e}")
    except Exception as e:  # noqa: BLE001 - a crash in a test is a failure of that test
        failed += 1
        print(f"FAIL {fn.__name__}: {type(e).__name__}: {e}")
print(f"{len(tests) - failed}/{len(tests)} passed")
sys.exit(1 if failed else 0)
