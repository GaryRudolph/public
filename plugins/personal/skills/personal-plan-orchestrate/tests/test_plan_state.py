#!/usr/bin/env python3
"""Tests for plan_state.py, the milestone file's parser and shape check. Usage: test_plan_state.py <scripts-dir>"""

import json
import re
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
def a_dropped_step_names_the_item_that_dropped_it():
    out = parse(swap("State: parked C1, waits on the deploy call.", "State: dropped C7, the Owner said no."))
    assert out["problems"] == [], out["problems"]  # an answered item has left the queue
    step = next(s for s in out["steps"] if s["id"] == "m2.s2")
    assert (step["state"], step["item"]) == ("dropped", "C7"), step
    has(swap("State: parked C1, waits on the deploy call.", "State: dropped, no."), "m2.s2", "dropped and names no queue item")


@case
def a_ready_row_may_hold_a_dropped_step():
    text = swap("Cite it (done)\nState: done `b2c3d4e`, PR 1. Cited.", "Cite it\nState: dropped C2, not wanted.")
    assert problems(text) == [], problems(text)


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
def a_done_when_section_covers_every_pr_row_that_has_steps():
    one = "## Done when\n\n- PR 1: `make search` finds the empty query.\n"
    both = one + "- PR 2: read: specs/x.md names the flow.\n"
    closing = "| 3 | - | `run/solo` | `main` | - | `[skim]` | - | |\n"
    text = swap("## Decision log", both + "\n## Decision log", swap("\n## Decision log", closing + "\n## Decision log"))
    assert not problems(text), problems(text)
    has(swap("## Decision log", one + "\n## Decision log"), "PR row 2 has no `- PR 2:` line")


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


# A fold of GOOD's m1 (file.md "Folding a finished milestone"): its steps one line each, its body, a decision, a
# deviation and a walked item in the history beside it.
M1 = """### m1 - Standards

#### s1 - [xdeep] Write the model (done)
State: done `a1b2c3d`, PR 1. The standards landed.

#### s2 - [deep] Cite it (done)
State: done `b2c3d4e`, PR 1. Cited.
"""
M1_FOLDED = """### ✅ m1 - Standards (done)

Folded into [`solo-history.md`](solo-history.md).

- ✅ s1 - [xdeep] Write the model: `a1b2c3d`, PR 1 ([#194](https://github.com/o/r/pull/194))
- ✅ s2 - [deep] Cite `x` and `cafe` here: `b2c3d4e`, PR 1 ([#194](https://github.com/o/r/pull/194))
"""
FOLDED = swap("| ready, waits for the Owner (C1) |", "| merged |", swap(M1, M1_FOLDED))
HISTORY = f"""# Plan: Solo orchestrator: history

Finished milestones folded out of [`solo.md`](solo.md) at its check-ins. Ids are the run's own.

## Steps

{M1.replace("### m1 - Standards", "### ✅ m1 - Standards (done)")}
## Decision log

- **D3, reversible: m1 stacks nothing.** Undo: none needed. PR 1.

## Deviations

3. **Late start.** Plan: 04:00. Reality: 04:20.

## Check-in items

### C3 Confirm m1's decisions
Kind: decision
Rec: (a) confirm all
Outcome: decided: (a) confirm all
Note: yes
"""


@case
def a_folded_milestones_lines_are_done_steps_the_pr_rows_still_name():
    out = parse(FOLDED, HISTORY)
    assert out["problems"] == [], out["problems"]
    assert out["folded"] == ["m1"]
    steps = {s["id"]: s for s in out["steps"]}
    assert list(steps) == ["m1.s1", "m1.s2", "m2.s1", "m2.s2", "m2.s3", "m2.s4"], list(steps)
    assert steps["m1.s1"] == {"id": "m1.s1", "tier": "xdeep", "state": "done", "commit": "a1b2c3d", "pr": 1, "holder": None,
                              "item": None, "line": steps["m1.s1"]["line"], "folded": True}, steps["m1.s1"]
    assert steps["m1.s2"]["commit"] == "b2c3d4e"  # the last backticked sha, after any code in the title
    assert not steps["m2.s1"]["folded"]
    assert out["prs"][0]["steps"] == ["m1.s1", "m1.s2"] and out["prs"][0]["state"] == "merged"
    assert out["history"] == {"milestones": ["m1"], "steps": ["m1.s1", "m1.s2"], "decisions": ["D3"], "deviations": [3],
                              "items": ["C3"]}, out["history"]


@case
def a_file_with_nothing_folded_needs_no_history():
    out = parse(GOOD)
    assert out["folded"] == [] and out["history"] is None and out["problems"] == []
    assert all(s["folded"] is False for s in out["steps"])


@case
def a_folded_milestone_needs_its_history():
    has(FOLDED, "milestone m1 is folded", "no `<topic>-history.md`")
    got = parse(FOLDED, HISTORY.replace("### ✅ m1 - Standards (done)", "### ✅ m9 - Standards (done)"))["problems"]
    assert any("m1 heading under `## Steps`" in p for p in got), got


@case
def a_folded_step_missing_from_its_history_is_a_problem():
    # the history holds m1's heading but only s1 under it: s2's body was never moved
    text = HISTORY.split("#### s2 - [deep] Cite it (done)")[0] + "## Decision log" + HISTORY.split("## Decision log")[1]
    got = parse(FOLDED, text)["problems"]
    assert any("folded step m1.s2 is not under m1" in p for p in got) and not any("m1.s1" in p for p in got), got


@case
def a_progress_checklist_above_step_headings_is_prose():
    # documentation.md "Steps within a milestone": a checklist of the steps, then their headings, in a milestone not folded
    checklist = "### m2 - Orchestrator\n\n- ✅ s1 - [exec] Scripts: `abcdef1`, PR 2\n- ⬜ s2 - [exec] Skill text\n"
    out = parse(swap("### m2 - Orchestrator\n", checklist))
    assert out["problems"] == [] and out["folded"] == [], out["problems"]
    assert [s["id"] for s in out["steps"]] == ["m1.s1", "m1.s2", "m2.s1", "m2.s2", "m2.s3", "m2.s4"], out["steps"]


@case
def an_id_in_the_file_and_its_history_is_a_problem():
    for old, new, needle in (("- **D3, reversible", "- **D2, reversible", "decision D2"),
                             ("### C3 Confirm", "### C2 Confirm", "queue item C2"),
                             ("3. **Late start.**", "1. **Late start.**", "deviation 1")):
        got = parse(FOLDED, HISTORY.replace(old, new))["problems"]
        assert any(needle in p and "never reused" in p for p in got), (needle, got)


@case
def the_historys_own_shape_faults_are_named_as_the_historys():
    got = parse(FOLDED, HISTORY.replace(" Undo: none needed. PR 1.", ""))["problems"]
    assert any(p.startswith("history line") and "D3" in p and "Undo:" in p for p in got), got


@case
def the_history_is_read_by_the_section_names_the_kit_check_compares():
    # orchestrate_check compares HISTORY_SECTIONS with file.md; history_of must read the same names, so renaming a
    # section in both can't pass the check while every folded milestone reads an empty history
    import plan_state
    renamed = ("Folded steps", "Decisions", "Departures", "Walked items")
    text = HISTORY
    for old, new in zip(plan_state.HISTORY_SECTIONS, renamed):
        text = text.replace(f"\n## {old}\n", f"\n## {new}\n")
    want = {"milestones": ["m1"], "steps": ["m1.s1", "m1.s2"], "decisions": ["D3"], "deviations": [3], "items": ["C3"]}
    assert parse(FOLDED, text)["history"] == {k: [] for k in want}  # the old names find nothing in the renamed file
    kept = plan_state.HISTORY_SECTIONS
    plan_state.HISTORY_SECTIONS = renamed
    try:
        out = parse(FOLDED, text)
    finally:
        plan_state.HISTORY_SECTIONS = kept
    assert out["history"] == want and out["problems"] == [], (out["history"], out["problems"])


@case
def a_folded_dropped_step_keeps_its_id_and_needs_no_commit():
    text = swap("- ✅ s2 - [deep] Cite `x` and `cafe` here: `b2c3d4e`, PR 1 ([#194](https://github.com/o/r/pull/194))",
                "- ⬜ s2 - [deep] Cite it: dropped, C2", FOLDED)
    out = parse(text, HISTORY)
    assert out["problems"] == [], out["problems"]
    step = next(s for s in out["steps"] if s["id"] == "m1.s2")
    assert (step["state"], step["item"], step["folded"], step["commit"]) == ("dropped", "C2", True, None), step
    got = parse(swap("Cite it: dropped, C2", "Cite it", text), HISTORY)["problems"]
    assert any("doesn't parse" in p for p in got), got


@case
def a_folded_step_needs_a_commit():
    text = swap("Write the model: `a1b2c3d`, PR 1", "Write the model, PR 1", FOLDED)
    got = parse(text, HISTORY)["problems"]
    assert any("folded step m1.s1 has no commit" in p for p in got), got


@case
def a_milestone_is_folded_whole_or_not_at_all():
    text = swap("- ✅ s2 - [deep] Cite `x` and `cafe` here: `b2c3d4e`, PR 1 ([#194](https://github.com/o/r/pull/194))\n",
                "\n#### s2 - [deep] Cite it (done)\nState: done `b2c3d4e`, PR 1. Cited.\n", FOLDED)
    got = parse(text, HISTORY)["problems"]
    assert any("milestone m1 mixes folded step lines with step headings" in p for p in got), got


@case
def a_milestone_folds_only_once_its_prs_merged():
    text = swap("| merged |", "| ready, waits for the Owner (C1) |", FOLDED)
    got = parse(text, HISTORY)["problems"]
    assert any("PR row 1 is ready, not merged, but step m1.s1 is folded" in p for p in got), got
    assert parse(swap("| merged |", "| merged by root, abc1234 |", FOLDED), HISTORY)["problems"] == []


@case
def a_list_line_under_the_folded_marker_that_doesnt_parse_is_a_problem():
    # a bullet with no check mark would vanish as a step: it is named, and the lines around it are untouched
    bad = "- s3 - [exec] No check mark: `c3d4e5f`, PR 1\n"
    text = swap("\n- ✅ s1 -", "\n" + bad + "- ✅ s1 -", FOLDED)
    out = parse(text, HISTORY)
    at = text.split("\n").index(bad.strip()) + 1
    assert out["problems"] == [f"line {at}: folded step line doesn't parse (want `- ✅ s1 - [exec] <title>: `<sha>`, PR 2` or `- ⬜ s1 - [exec] <title>: dropped, C1`)"], out["problems"]
    assert [s["id"] for s in out["steps"] if s["folded"]] == ["m1.s1", "m1.s2"], out["steps"]
    for line in ("* s3 - star bullet, no check mark: `c3d4e5f`", "- ✅ sx - a bad id: `c3d4e5f`"):
        got = parse(swap("\n- ✅ s1 -", f"\n{line}\n- ✅ s1 -", FOLDED), HISTORY)["problems"]
        assert len(got) == 1 and "doesn't parse" in got[0], (line, got)
    # prose and blank lines under the marker, and a checklist in a milestone not folded, are not list lines
    text = swap("\n- ✅ s1 -", "\nA sentence.\n\n- ✅ s1 -", FOLDED)
    assert parse(text, HISTORY)["problems"] == []


@case
def a_folded_looking_bullet_outside_a_milestone_is_prose():
    text = swap("Prose. A fenced", "- ✅ s7 - [exec] Not a step: `abcdef1`, PR 1\n\nProse. A fenced")
    assert "s7" not in {s["id"] for s in parse(text)["steps"]} and problems(text) == []
    text = swap("## PRs\n", "## PRs\n\n- ✅ s8 - [exec] Not one either: `abcdef1`\n", FOLDED)
    out = parse(text, HISTORY)
    assert "m2.s8" not in {s["id"] for s in out["steps"]} and out["problems"] == [], out["problems"]


@case
def a_heading_at_the_folded_milestones_level_ends_its_scope():
    # a `###` that is not a milestone, right after the folded m1 (also `###`), ends m1: its bullets are prose, so a
    # plain bullet is no "doesn't parse" problem and a folded-looking `- ✅ s1` line is no second m1.s1
    notes = "### Notes\n\n- a plain bullet\n- ✅ s1 - [exec] Not a step: `abcdef1`, PR 1\n\n### m2 - Orchestrator\n"
    text = swap("### m2 - Orchestrator\n", notes, FOLDED)
    out = parse(text, HISTORY)
    assert out["problems"] == [], out["problems"]
    assert [s["id"] for s in out["steps"]] == ["m1.s1", "m1.s2", "m2.s1", "m2.s2", "m2.s3", "m2.s4"], out["steps"]
    assert {s["commit"] for s in out["steps"] if s["id"] == "m1.s1"} == {"a1b2c3d"}
    # a deeper heading stays inside the folded milestone, so the bullets under it are still read
    deeper = swap("### Notes\n", "#### Notes\n", text)
    assert any("doesn't parse" in p for p in parse(deeper, HISTORY)["problems"])


@case
def a_folded_line_with_two_shas_reads_the_last_as_its_commit():
    # the title may hold a backticked sha of its own; the step's commit is the one after the title's colon
    text = swap("- ✅ s1 - [xdeep] Write the model: `a1b2c3d`, PR 1",
                "- ✅ s1 - [xdeep] Revert `0f1e2d3` in the model: `a1b2c3d`, PR 1", FOLDED)
    out = parse(text, HISTORY)
    assert out["problems"] == [], out["problems"]
    steps = {s["id"]: s for s in out["steps"]}
    assert (steps["m1.s1"]["commit"], steps["m1.s1"]["pr"]) == ("a1b2c3d", 1), steps["m1.s1"]


# The run's own file, at the m4 check-in, before and after folding m1-m3 (tests/fixtures/fold, see its note).
FOLD = Path(__file__).resolve().parent / "fixtures" / "fold"
RUN_UNFOLDED = (FOLD / "unfolded" / "solo-operating-model.md").read_text()
RUN_FOLDED = (FOLD / "folded" / "solo-operating-model.md").read_text()
RUN_HISTORY = (FOLD / "folded" / "solo-operating-model-history.md").read_text()


@case
def the_runs_own_file_parses_before_and_after_its_fold():
    before, after = parse(RUN_UNFOLDED), parse(RUN_FOLDED, RUN_HISTORY)
    assert before["problems"] == [] and before["folded"] == [], before["problems"]
    assert after["problems"] == [] and after["folded"] == ["m1", "m2", "m3"], after["problems"]
    assert [s["id"] for s in after["steps"]] == [s["id"] for s in before["steps"]]
    for b, a in zip(before["steps"], after["steps"]):
        assert (a["state"], a["commit"], a["pr"], a["tier"]) == (b["state"], b["commit"], b["pr"], b["tier"]), (b, a)
    # every PR row stays, merged or open, so the gate's next PR and the table the Owner reviews from are whole
    assert after["prs"] == before["prs"], [(b, a) for b, a in zip(before["prs"], after["prs"]) if b != a]
    assert [p["n"] for p in after["prs"] if p["state"] not in ("merged", "merged by root")] == [9, 10]
    assert {k: after[k] for k in ("status", "run_branch", "root", "budget", "handle")} == \
        {k: before[k] for k in ("status", "run_branch", "root", "budget", "handle")}
    # without its history beside it, the folded file says so
    assert any("no `<topic>-history.md`" in p for p in parse(RUN_FOLDED)["problems"])


# A sitting is an untagged step (the Owner's, no tier; personal-unattended), with the `Optimize: unattended` header
# line, a merge forecast below the PRs table and `Trigger:` / `Unblocks:` lines under the step. None of that is a shape fault.
SITTING = Path(__file__).resolve().parent / "fixtures" / "sitting" / "plan.md"


@case
def an_untagged_sitting_step_parses_with_no_problems():
    out = parse(SITTING.read_text())
    assert out["problems"] == [], out["problems"]
    steps = {s["id"]: s for s in out["steps"]}
    assert list(steps) == ["m1.s1", "m1.s2", "m2.s1", "m2.s2"], list(steps)  # the fenced s9 is skipped
    done, running = steps["m1.s2"], steps["m2.s2"]
    assert (done["tier"], done["state"], done["commit"]) == (None, "done", "b2c3d4e"), done
    assert (running["tier"], running["state"], running["holder"]) == (None, "running", "root"), running
    assert steps["m1.s1"]["tier"] == "exec" and steps["m1.s1"]["state"] == "done"
    assert [(p["number"], p["steps"], p["state"]) for p in out["prs"]] == [(194, ["m1.s1"], "merged"), (195, ["m2.s1"], "draft")], out["prs"]
    # a sitting that says done with no commit is the same fault as any step's
    no_commit = SITTING.read_text().replace("State: done `b2c3d4e`, merged", "State: done, merged")
    assert any("m1.s2" in p and "no commit" in p for p in parse(no_commit)["problems"]), parse(no_commit)["problems"]


def run_sections(text):
    """`## <name>` -> body, for the run's sections."""
    parts = re.split(r"^## (.*)$", text, flags=re.M)
    return {parts[i]: parts[i + 1] for i in range(1, len(parts), 2)}


@case
def the_folded_file_is_bounded_by_its_open_milestones():
    before, after = len(RUN_UNFOLDED.encode()), len(RUN_FOLDED.encode())
    assert after < 0.85 * before, (after, before)
    moved = len(RUN_HISTORY.encode())
    assert before - after > 0.8 * moved, (before - after, moved)  # what left the file is what the history holds
    b, a = run_sections(RUN_UNFOLDED), run_sections(RUN_FOLDED)
    assert len(a["Deviations"]) < 0.15 * len(b["Deviations"])
    # no finished milestone keeps its body: no step heading or State line between m1 and m4
    folded = a["Steps"].split("### ⬜ m4")[0]
    assert not re.search(r"^#{4} |^State:", folded, re.M), folded
    assert folded.count("\n- ✅ s") == 10
    # the open milestone and the plan's own sections are untouched
    assert a["Steps"].split("### ⬜ m4")[1] == b["Steps"].split("### ⬜ m4")[1]
    for name in ("Goal", "The model", "Shape", "PRs", "Open questions"):
        assert a[name] == b[name], name


@case
def ids_stay_global_and_resolve_in_the_history():
    before, after = parse(RUN_UNFOLDED), parse(RUN_FOLDED, RUN_HISTORY)
    hist = after["history"]
    assert "D11" in hist["decisions"] and "C4" in hist["items"], hist
    assert re.search(r"^- \*\*D11, reversible", RUN_HISTORY, re.M) and re.search(r"^### C4 ", RUN_HISTORY, re.M)
    for kind, was, now, there in (("decision", before["decisions"], after["decisions"], hist["decisions"]),
                                  ("item", before["queue"], after["queue"], hist["items"])):
        held = {x["id"] for x in was}
        here = {x["id"] for x in now}
        assert held == here | set(there) and not here & set(there), (kind, held ^ (here | set(there)))
    assert before["deviations"] == after["deviations"] + len(hist["deviations"])
    # a D the folded file still names resolves in the file or its history (an open step names C5, folded away)
    named = set(re.findall(r"\bD\d+\b", RUN_FOLDED))
    assert named <= {d["id"] for d in after["decisions"]} | set(hist["decisions"]), named
    assert "C5" in re.search(r"^#### ✅ s4 - .*$", RUN_FOLDED, re.M).group(0) and "C5" in hist["items"]


@case
def the_script_reads_the_history_beside_the_file():
    with tempfile.TemporaryDirectory() as d:
        spec, beside = Path(d) / "solo-operating-model.md", Path(d) / "solo-operating-model-history.md"
        spec.write_text(RUN_FOLDED)
        run = lambda: subprocess.run([sys.executable, "-I", str(scripts / "plan_state.py"), str(spec)], capture_output=True, text=True)
        r = run()
        assert r.returncode == 1 and any("history" in p for p in json.loads(r.stdout)["problems"]), (r.returncode, r.stdout[-300:])
        beside.write_text(RUN_HISTORY)
        r = run()
        out = json.loads(r.stdout)
        assert r.returncode == 0 and out["problems"] == [] and out["history"]["milestones"] == ["m1", "m2", "m3"], r.stdout[-300:]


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
