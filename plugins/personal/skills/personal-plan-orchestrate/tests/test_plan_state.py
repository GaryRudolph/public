#!/usr/bin/env python3
"""Tests for plan_state.py, the milestone file's parser and shape check. Usage: test_plan_state.py <scripts-dir>"""

import json
import subprocess
import sys
import tempfile
from pathlib import Path

scripts = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(scripts))
from plan_state import parse  # noqa: E402

GOOD = """# Plan: Solo orchestrator

Status: running, 2026-12-07 04:16 UTC. PR 1 ready, waiting for the Owner; PR 2 building, stacked on it. Next: the m2 check-in. Owner: needed, 1 item to walk.
Run branch: `run/solo`
Root: session_01ABC https://claude.ai/code/session_01ABC
Budget: about $60 API-equiv. Spent ~$14 as of check-in 1 (root $5, children $9).

## Goal

Prose. A fenced example is ignored:

```
#### s9 - [deep] Not a step (done)
State: done `deadbeef`
```

## Milestones

### m1 - Standards

#### s1 - [xdeep] Write the model (done)
State: done `a1b2c3d`, PR 1. The standards landed.

#### s2 - [deep] Cite it (done)
State: done `b2c3d4e`, PR 1. Cited.

### m2 - Orchestrator

#### s1 - [exec] Scripts
State: running subagent, since 05:00 UTC.

#### s2 - [exec] Skill text
State: parked C1, waits on the deploy call.

#### s3 - [fast] Docs

#### s4 - [deep] A note, no PR
State: todo, waits on s1.

## PRs

| # | PR | Branch | Base | Steps | Tier, risk | State | Driver |
|---|---|---|---|---|---|---|---|
| 1 | [#194](https://github.com/o/r/pull/194) | `feature/m1` | `main` | m1.s1-s2 | `[study]` | ready, waits for the Owner (C1) | session_01DEF |
| 2 | - | `feature/m2` | `feature/m1` | m2.s1-s3 | `[check]` `[security]` | - | session_01GHI |

## Decision log

- **D1, reversible: branches set with `outcome_branch`.** The root must know each branch. Undo: none needed. PR 2.
- **D2, one-way (Owner, 2026-12-08): deploy after PR 4.** The answer to C1.

## Deviations

1. **Driver replaced.** Plan: one driver. Reality: it died. Did: started another.
2. **env: no node.** A tool was missing.

## Check-in queue

### C1 Deploy the indexer to prod
Kind: one-way
Rec: (a) deploy once PR 4 merges (b) hold
Outcome: pending
Note:

### C2 Merge PR 1
Kind: merge
Rec: (a) merge
Outcome: decided: merge
Note: go ahead
"""

cases = []


def case(fn):
    cases.append(fn)
    return fn


def swap(old, new, text=GOOD):
    assert text.count(old) == 1, (old, text.count(old))
    return text.replace(old, new)


def problems(text):
    return parse(text)["problems"]


def has(text, *needles):
    got = problems(text)
    assert any(all(n in p for n in needles) for p in got), (needles, got)


@case
def a_good_file_parses_with_no_problems():
    out = parse(GOOD)
    assert out["problems"] == [], out["problems"]
    assert out["status"]["state"] == "running" and out["status"]["owner_needed"] is True
    assert out["status"]["text"].startswith("running, 2026-12-07 04:16 UTC.")
    assert out["run_branch"] == "run/solo"
    assert out["root"] == {"id": "session_01ABC", "url": "https://claude.ai/code/session_01ABC"}
    assert out["budget"].startswith("about $60")
    assert out["deviations"] == 2


@case
def steps_carry_their_milestone_tier_state_and_facts():
    steps = {s["id"]: s for s in parse(GOOD)["steps"]}
    assert list(steps) == ["m1.s1", "m1.s2", "m2.s1", "m2.s2", "m2.s3", "m2.s4"], list(steps)  # the fenced s9 is skipped
    assert steps["m1.s1"]["tier"] == "xdeep" and steps["m1.s1"]["state"] == "done"
    assert steps["m1.s1"]["commit"] == "a1b2c3d" and steps["m1.s1"]["pr"] == 1
    assert steps["m2.s1"]["state"] == "running" and steps["m2.s1"]["holder"] == "subagent"
    assert steps["m2.s2"]["state"] == "parked" and steps["m2.s2"]["item"] == "C1"
    assert steps["m2.s3"]["state"] == "todo" and steps["m2.s3"]["tier"] == "fast"  # no State line is todo
    assert steps["m2.s4"]["state"] == "todo" and steps["m2.s1"]["line"] < steps["m2.s2"]["line"]


@case
def a_child_session_can_hold_a_running_step():
    out = parse(swap("running subagent, since 05:00 UTC.", "running session_01XYZ, since 05:00 UTC."))
    assert out["problems"] == [] and out["steps"][2]["holder"] == "session_01XYZ"


@case
def pr_rows_expand_ranges_and_split_the_tier_from_risk_tags():
    prs = parse(GOOD)["prs"]
    assert prs[0] == {"n": 1, "number": 194, "branch": "feature/m1", "base": "main", "steps": ["m1.s1", "m1.s2"],
                      "tier": "[study]", "risk_tags": [], "state": "ready", "driver": "session_01DEF"}, prs[0]
    assert prs[1]["number"] is None and prs[1]["state"] == "-" and prs[1]["steps"] == ["m2.s1", "m2.s2", "m2.s3"]
    assert prs[1]["tier"] == "[check]" and prs[1]["risk_tags"] == ["[security]"] and prs[1]["base"] == "feature/m1"


@case
def decisions_and_queue_are_listed():
    out = parse(GOOD)
    assert out["decisions"] == [{"id": "D1", "kind": "reversible"}, {"id": "D2", "kind": "one-way"}], out["decisions"]
    assert out["queue"] == [{"id": "C1", "kind": "one-way", "outcome": "pending", "title": "Deploy the indexer to prod"},
                            {"id": "C2", "kind": "merge", "outcome": "decided: merge", "title": "Merge PR 1"}], out["queue"]


@case
def a_milestone_free_plan_and_qualified_headings_both_parse():
    text = swap("#### s1 - [exec] Scripts", "#### m2.s1 - [exec] Scripts")
    assert [s["id"] for s in parse(text)["steps"]] == ["m1.s1", "m1.s2", "m2.s1", "m2.s2", "m2.s3", "m2.s4"]
    bare = "# P\n\nStatus: running, now. Owner: not needed.\nRun branch: `r`\nRoot: x\nBudget: b\n\n## S\n\n#### s1 - [exec] One\n\n#### ✅ s2 - [fast] Two (done)\nState: done `abcdef1`\n"
    out = parse(bare)
    assert out["problems"] == [] and [s["id"] for s in out["steps"]] == ["s1", "s2"], out["problems"]
    assert out["root"] == {"id": "x", "url": None}


@case
def an_approved_plan_with_no_run_sections_has_no_problems():
    text = "# P\n\nStatus: running, now. Next: start. Owner: not needed.\nRun branch: `r`\nRoot: s https://x\nBudget: b\n\n## Goal\n\nx\n"
    out = parse(text)
    assert out["problems"] == [] and out["steps"] == [] and out["prs"] == [] and out["queue"] == [] and out["deviations"] == 0


@case
def a_missing_header_line_is_a_problem():
    for name in ("Status", "Run branch", "Root", "Budget"):
        line = next(l for l in GOOD.splitlines() if l.startswith(name + ":"))
        has(GOOD.replace(line + "\n", ""), f"`{name}:`")


@case
def a_handle_line_is_optional_and_parsed():
    assert parse(GOOD)["handle"] is None and parse(GOOD)["problems"] == []  # no `Handle:` line: still valid
    with_handle = swap("Budget: about", "Handle: plover\nBudget: about")
    out = parse(with_handle)
    assert out["problems"] == [] and out["handle"] == "plover", out["problems"]
    assert parse(swap("Budget: about", "Handle: plover2\nBudget: about"))["handle"] == "plover2"
    # a Handle line below the first `##` heading is no header line
    assert parse(swap("## Goal\n", "## Goal\n\nHandle: plover\n"))["handle"] is None


@case
def a_handle_that_is_not_one_short_word_is_a_problem():
    for bad in ("Plover", "two words", "plover/pr8", "plover:", "9lives", "plo ver", "a" * 13):
        out = parse(swap("Budget: about", f"Handle: {bad}\nBudget: about"))
        assert out["handle"] is None, bad
        assert any("Handle" in p and "one short lowercase word" in p for p in out["problems"]), (bad, out["problems"])
    out = parse(swap("Budget: about", "Handle:\nBudget: about"))  # an empty value is the same fault
    assert any("Handle" in p for p in out["problems"]), out["problems"]


@case
def a_status_state_outside_the_three_is_a_problem():
    has(swap("Status: running,", "Status: finished-ish,"), "Status state", "finished-ish")
    has(swap("Status: running,", "Status: paused,"), "Status state")
    assert problems(swap("Status: running,", "Status: check-in,")) == []
    assert problems(swap("Status: running,", "Status: finished,")) == []


@case
def a_status_line_without_the_owner_clause_is_a_problem():
    has(swap(" Owner: needed, 1 item to walk.", ""), "Owner:")
    assert parse(swap("Owner: needed, 1 item to walk.", "Owner: not needed."))["status"]["owner_needed"] is False


@case
def a_step_state_outside_the_vocabulary_is_a_problem():
    has(swap("State: running subagent", "State: finished subagent"), "State `finished` is not one of todo, running, parked, done")


@case
def a_done_step_needs_a_commit():
    has(swap("State: done `a1b2c3d`, PR 1.", "State: done, PR 1."), "m1.s1", "no commit")


@case
def a_running_step_needs_a_holder():
    has(swap("State: running subagent, since 05:00 UTC.", "State: running"), "m2.s1", "no holder")


@case
def a_parked_step_names_a_queue_item_that_exists():
    has(swap("State: parked C1, waits", "State: parked, waits"), "m2.s2", "names no queue item")
    has(swap("State: parked C1, waits", "State: parked C7, waits"), "m2.s2", "C7", "not in the Check-in queue")


@case
def the_heading_and_the_state_line_must_agree_about_done():
    has(swap("#### s1 - [xdeep] Write the model (done)", "#### s1 - [xdeep] Write the model"), "m1.s1", "disagree")
    has(swap("#### s1 - [exec] Scripts\nState: running subagent, since 05:00 UTC.", "#### s1 - [exec] Scripts (done)\nState: running subagent"), "m2.s1", "disagree")


@case
def a_state_line_must_come_right_under_its_heading():
    has(swap("#### s3 - [fast] Docs\n", "#### s3 - [fast] Docs\n\nSome prose.\nState: done `abcdef1`\n"), "first line under the step heading")


@case
def a_pr_row_with_an_unknown_state_is_a_problem():
    has(swap("| `[check]` `[security]` | - |", "| `[check]` `[security]` | reviewing |"), "PR row 2", "reviewing")


@case
def a_pr_row_naming_a_missing_step_is_a_problem():
    has(swap("m2.s1-s3", "m2.s1-s9"), "PR row 2", "m2.s9", "does not exist")
    has(swap("| m1.s1-s2 |", "| m5.s1 |"), "PR row 1", "m5.s1", "does not exist")


@case
def a_step_in_two_pr_rows_is_a_problem():
    has(swap("m2.s1-s3", "m1.s2, m2.s1-s3"), "m1.s2", "PR rows 1 and 2")


@case
def a_ready_or_merged_row_needs_every_step_done():
    text = swap("State: done `b2c3d4e`, PR 1. Cited.", "State: running subagent")
    text = swap("#### s2 - [deep] Cite it (done)", "#### s2 - [deep] Cite it", text)
    has(text, "PR row 1", "ready", "m1.s2", "not done")
    merged = swap("| ready, waits for the Owner (C1) |", "| merged |", text)
    has(merged, "PR row 1", "merged", "not done")
    assert not any("PR row 2" in p for p in problems(merged))  # an open row with unfinished steps is fine


@case
def a_step_in_no_pr_row_is_allowed():
    assert any(s["id"] == "m2.s4" for s in parse(GOOD)["steps"]) and problems(GOOD) == []


@case
def a_duplicate_number_is_a_problem():
    has(swap("| 2 | - |", "| 1 | - |"), "PR row 1 appears twice")
    has(swap("- **D2, one-way", "- **D1, one-way"), "D1 appears twice")
    has(swap("### C2 Merge PR 1", "### C1 Merge PR 1"), "C1 appears twice")


@case
def a_reversible_decision_needs_an_undo():
    has(swap(" Undo: none needed.", ""), "D1", "Undo:")
    assert problems(swap("D2, one-way (Owner, 2026-12-08): deploy after PR 4.** The answer to C1.", "D2, one-way: deploy.**")) == []


@case
def a_decision_kind_outside_the_two_is_a_problem():
    has(swap("**D2, one-way", "**D2, maybe"), "D2", "maybe")


@case
def a_decision_that_wraps_keeps_its_undo():
    text = swap("The root must know each branch. Undo: none needed. PR 2.", "The root must know\neach branch.\nUndo: none needed. PR 2.")
    assert problems(text) == []


@case
def a_queue_item_needs_kind_rec_and_outcome():
    has(swap("Kind: one-way\n", ""), "C1", "`Kind:`")
    has(swap("Rec: (a) deploy once PR 4 merges (b) hold\n", ""), "C1", "`Rec:`")
    has(swap("Outcome: pending\n", ""), "C1", "`Outcome:`")
    assert problems(swap("Note:\n\n### C2", "\n### C2")) == []  # Note is optional


@case
def a_queue_kind_outside_the_five_is_a_problem():
    has(swap("Kind: merge", "Kind: question"), "C2", "question")
    for kind in ("one-way", "merge", "decision", "finding", "fix"):
        assert problems(swap("Kind: merge", f"Kind: {kind}")) == [], kind


@case
def deviations_are_counted_from_their_numbers():
    assert parse(swap("2. **env: no node.** A tool was missing.\n", ""))["deviations"] == 1
    assert parse(GOOD + "\n3. **Late.**\n")["deviations"] == 2  # a numbered line after the queue is the queue's text


@case
def problems_name_their_line_in_file_order():
    text = swap("State: running subagent", "State: finished subagent")
    got = problems(text)
    n = next(i for i, l in enumerate(text.splitlines(), 1) if "finished subagent" in l)
    assert got[0].startswith(f"line {n}:"), got


@case
def the_script_exits_0_1_and_2_and_prints_json():
    with tempfile.TemporaryDirectory() as d:
        ok, bad = Path(d) / "ok.md", Path(d) / "bad.md"
        ok.write_text(GOOD)
        bad.write_text(swap("State: running subagent", "State: finished subagent"))
        run = lambda p: subprocess.run([sys.executable, "-I", str(scripts / "plan_state.py"), str(p)], capture_output=True, text=True)
        r = run(ok)
        assert r.returncode == 0 and json.loads(r.stdout)["problems"] == [], (r.returncode, r.stderr)
        r = run(bad)
        assert r.returncode == 1 and json.loads(r.stdout)["problems"], (r.returncode, r.stderr)
        r = run(Path(d) / "missing.md")
        assert r.returncode == 2 and "can't read" in r.stderr, (r.returncode, r.stderr)
        assert subprocess.run([sys.executable, "-I", str(scripts / "plan_state.py")], capture_output=True, text=True).returncode == 2


failed = 0
for fn in cases:
    try:
        fn()
        print(f"ok   {fn.__name__}")
    except Exception as e:
        failed += 1
        print(f"FAIL {fn.__name__}: {type(e).__name__} {e}")
print(f"{len(cases) - failed}/{len(cases)} passed")
sys.exit(1 if failed else 0)
