#!/usr/bin/env python3
"""Tests for plan_state.py. Usage: test_plan_state.py <scripts-dir>"""

import json
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, sys.argv[1])
from plan_state import kickoff_prompt, md_section, next_action, state, step_spec, waves, write_markers  # noqa: E402

KICK = """```
--- KICKOFF: begin orchestration at [deep] ---

  Status: {status}

  review: every-wave (log-only)
{mode}
#### s9 - [deep] example heading inside the fence is ignored
```
"""


GATED = "  mode: gated | proposed gated (harness=claude-code runner=none) | guard 2x | confirmed 2026-10-06 session s1: gated"
UNATTENDED = "  mode: unattended | proposed unattended (harness=claude-code runner=cloud) | guard 2x | confirmed 2026-10-06 session s1: yes"
COST = """
**Cost (API-equiv, Claude Code models)**

| wave | expected tokens | expected $ |
|---|---|---|
| 1 [fast] m1 s1-s3 | ~3.4M | ~$0.90 |
| 2 [exec] m1 s4-s5 | ~4.0M | ~$1.6 |
| 3 [deep] m2 s1 | ~6.1M | ~$3.2 |
| 4 [xdeep] m2 s2-s3 | ~19M | ~$14 |
| orchestrator | ~6M | ~$5.0 |
| **Total** | ~38M | ~$25 |

Expected values are estimates, good to about 2-3× per wave.
"""


def plan(body, status="0/4 groups done | last review: — | current: m1 s1-s3 [fast] | updated 2026-10-06", log="",
         mode=GATED, cost=COST, tokens=""):
    text = KICK.format(status=status, mode=mode) + cost + "# Plan: x\n\n## m1 - Files\n\n" + body
    if log:
        text += "\n## Review log\n\n" + log
    if tokens:
        text += "\n## Token log\n\n" + tokens
    return text


BASE = """--- WAVE 1 [fast] ---
#### m1.s1 - [fast] One{d1}
#### m1.s2 - [fast] Two{d2}
#### m1.s3 - [fast] Three{d3}

--- WAVE 2 [exec] ---
#### m1.s4 - [exec] Four{d4}
#### m1.s5 - [fast] Five, folded{d5}

## m2 - Logic

--- WAVE 3 [deep] ---
#### m2.s1 - [deep] Decide{d6}

--- WAVE 4 [xdeep] ---
#### m2.s2 - [xdeep] Protocol{d7}
#### m2.s3 - [xdeep] Migration{d8}
"""


def marked(n):
    return BASE.format(**{f"d{i}": " (done)" if i <= n else "" for i in range(1, 9)})


tests = []


def test(fn):
    tests.append(fn)
    return fn


@test
def fresh_plan_starts_at_wave_1_with_no_gates():
    s = state(plan(marked(0)))
    assert s["errors"] == [], s["errors"]
    assert s["t"] == 4 and s["total"] == 8
    assert s["next"]["wave"] == 1 and s["next"]["steps"] == ["m1.s1", "m1.s2", "m1.s3"] and s["next"]["start"]
    assert s["prev"] is None and s["gates"] == []


@test
def fast_to_exec_in_one_milestone_needs_no_gate():
    s = state(plan(marked(3)))
    assert s["next"]["wave"] == 2 and s["next"]["tier"] == "exec" and s["gates"] == []
    assert s["prev"] == {"wave": 1, "tier": "fast", "milestone": "m1"}


@test
def exec_to_deep_across_a_milestone_needs_gates_4_and_2():
    s = state(plan(marked(5)))
    assert s["next"]["wave"] == 3 and s["next"]["milestone"] == "m2"
    assert s["gates"] == ["gate-4", "gate-2"], s["gates"]


@test
def deep_to_xdeep_needs_gate_7_only_at_wave_start():
    assert state(plan(marked(6)))["gates"] == ["gate-7"]
    s = state(plan(marked(7)))
    assert s["next"]["steps"] == ["m2.s3"] and not s["next"]["start"] and s["gates"] == []


@test
def a_blocked_status_line_is_a_gate_to_approve():
    s = state(plan(marked(1), status="1/4 groups done | BLOCKED at gate 5 (canary) | updated 2026-10-06"))
    assert s["blocked"] == "gate-5" and s["gates"] == ["gate-5"]
    assert s["next"]["steps"] == ["m1.s2", "m1.s3"] and not s["next"]["start"]


@test
def one_concerns_line_schedules_a_fix_up_and_two_need_gate_1():
    one = "review wave-2 (repo-b m1 s4) 846932b..518e99f: CONCERNS - gamma lacks a newline - 2026-10-06\n"
    s = state(plan(marked(5), log=one))
    assert s["next"]["kind"] == "fixup" and s["next"]["groups"] == ["repo-b m1 s4"] and s["gates"] == []
    assert s["concerns"][0]["from"] == "846932b"
    two = one + "review wave-2 (repo-b m1 s4) 846932b..9abcdef: CONCERNS - still no newline - 2026-10-06\n"
    assert state(plan(marked(5), log=two))["gates"] == ["gate-1"]
    fixed = two + "review wave-2 (repo-b m1 s4) 846932b..1234567: PASS - newline added - 2026-10-06\n"
    s = state(plan(marked(5), log=fixed))
    assert s["next"]["kind"] == "wave" and s["next"]["wave"] == 3


@test
def a_tag_above_its_wave_is_gate_0():
    s = state(plan(marked(0).replace("#### m1.s4 - [exec] Four", "#### m1.s4 - [deep] Four")))
    assert s["gates"][0] == "gate-0" and any("<= constraint" in e for e in s["errors"])


@test
def a_step_before_any_wave_marker_is_gate_0():
    s = state(plan("#### m1.s0 - [exec] Early\n" + marked(0)))
    assert s["gates"][0] == "gate-0"


@test
def a_wave_that_spans_milestones_splits_into_units_with_gate_4():
    body = "--- WAVE 1 [exec] ---\n#### m1.s1 - [exec] A (done)\n#### m2.s1 - [exec] B\n"
    s = state(plan(body))
    assert s["next"]["wave"] == 1 and s["next"]["milestone"] == "m2" and s["next"]["start"]
    assert s["gates"] == ["gate-4"]


@test
def milestone_comes_from_the_enclosing_heading_when_ids_lack_it():
    body = "--- WAVE 1 [exec] ---\n#### s1 - [exec] A (done)\n\n## m2 - Next\n\n--- WAVE 2 [exec] ---\n#### s2 - [exec] B\n"
    s = state(plan(body))
    assert s["next"]["milestone"] == "m2" and s["gates"] == ["gate-4"]
    assert s["next"]["steps"] == ["m2.s2"]


@test
def a_leading_status_emoji_is_not_part_of_the_step_id_or_title():
    plain = state(plan("--- WAVE 1 [exec] ---\n#### s1 - [exec] Wire it\n#### s2 - [exec] Test it\n"))
    for lead in ("\u2b1c", "\u2705", "\u2b1c\ufe0f"):
        body = f"--- WAVE 1 [exec] ---\n#### {lead} s1 - [exec] Wire it\n#### {lead}s2 - [exec] Test it\n"
        s = state(plan(body))
        assert s["errors"] == plain["errors"] == [], (lead, s["errors"])
        assert s["next"]["steps"] == plain["next"]["steps"] == ["m1.s1", "m1.s2"], (lead, s["next"]["steps"])


@test
def the_emoji_does_not_change_done_and_done_is_still_the_marker():
    body = ("--- WAVE 1 [exec] ---\n#### \u2705 m1.s1 - [exec] A (done)\n"
            "#### \u2705 m1.s2 - [exec] B\n#### \u2b1c m1.s3 - [exec] C (done)\n#### \u2b1c m1.s4 - [exec] D\n")
    s = state(plan(body))
    assert s["next"]["steps"] == ["m1.s2", "m1.s4"], s["next"]["steps"]


@test
def an_emoji_on_milestone_and_untagged_headings_and_slug_ids():
    body = ("## \u2b1c m2 - Next\n\n--- WAVE 1 [exec] ---\n#### \u2b1c s1 - [exec] A\n"
            "#### \u2b1c [exec] Wire Redis client\n")
    s = state(plan(body))
    assert s["next"]["milestone"] == "m2" and s["next"]["steps"] == ["m2.s1", "wire-redis-client"], s["next"]


# ---- step IDs: s{K} restarts in each milestone (documentation.md), so the ID is m{N}.s{K} ----
STANDARD = """--- WAVE 1 [exec] ---
#### s1 - [exec] One{d1}
#### s2 - [fast] Two{d2}

## m2 - Phase 1: Claude Code

--- WAVE 2 [deep] ---
#### s1 - [deep] Decide{d3}
#### s2 - [deep] Build{d4}
"""


def standard(n):
    return STANDARD.format(**{f"d{i}": " (done)" if i <= n else "" for i in range(1, 5)})


@test
def steps_restarting_at_s1_in_each_milestone_get_qualified_ids():
    s = state(plan(standard(0)))
    assert s["errors"] == [], s["errors"]
    assert s["next"]["steps"] == ["m1.s1", "m1.s2"] and s["next"]["milestone"] == "m1"
    s = state(plan(standard(2)))
    assert s["errors"] == [], s["errors"]
    assert s["next"]["steps"] == ["m2.s1", "m2.s2"] and s["next"]["milestone"] == "m2"
    assert s["gates"] == ["gate-4", "gate-2"], s["gates"]


@test
def a_level_3_milestone_heading_qualifies_its_steps_too():
    body = standard(2).replace("## m2 - Phase 1", "### m2 - Phase 1")
    s = state(plan(body))
    assert s["errors"] == [] and s["next"]["steps"] == ["m2.s1", "m2.s2"], (s["errors"], s["next"])


@test
def a_real_duplicate_within_a_milestone_is_still_gate_0():
    s = state(plan(standard(0).replace("#### s2 - [deep] Build", "#### s1 - [deep] Build")))
    assert s["gates"][0] == "gate-0" and "step id m2.s1 appears twice" in s["errors"], s["errors"]
    s = state(plan(standard(0).replace("#### s1 - [deep] Decide", "#### m1.s1 - [deep] Decide")))
    assert "step id m1.s1 appears twice" in s["errors"], s["errors"]  # an explicit ID equal to a qualified one


@test
def explicit_and_bare_prefixes_in_one_milestone_give_the_same_ids():
    mixed = state(plan(standard(2).replace("#### s1 - [deep] Decide", "#### m2.s1 - [deep] Decide")))
    assert mixed["errors"] == [] and mixed["next"]["steps"] == ["m2.s1", "m2.s2"], (mixed["errors"], mixed["next"])
    assert state(plan(marked(0)))["next"]["steps"] == ["m1.s1", "m1.s2", "m1.s3"]


@test
def a_plan_with_no_milestones_keeps_bare_ids():
    text = KICK.format(status="0/1 groups done | updated 2026-10-06", mode=GATED) + "# Plan: x\n\n## Steps\n\n" \
        + "--- WAVE 1 [exec] ---\n#### s1 - [exec] One\n#### s2 - [exec] Two\n#### [exec] Wire Redis client\n"
    s = state(text)
    assert s["errors"] == [] and not s["milestones"], s["errors"]
    assert s["next"]["steps"] == ["s1", "s2", "wire-redis-client"] and s["next"]["milestone"] is None
    s = state(text.replace("#### s2 - [exec] Two", "#### s1 - [exec] Two"))
    assert "step id s1 appears twice" in s["errors"], s["errors"]


@test
def done_steps_after_the_first_open_step_are_gate_0():
    s = state(plan(marked(0).replace("Four", "Four (done)")))
    assert s["gates"][0] == "gate-0"


@test
def a_finished_plan_has_no_next_unit():
    s = state(plan(marked(8)))
    assert s["next"] is None and s["gates"] == []


@test
def misnumbered_wave_markers_are_gate_0():
    s = state(plan(marked(0).replace("WAVE 3", "WAVE 5")))
    assert s["gates"][0] == "gate-0"


@test
def a_plan_with_no_confirmed_mode_dispatches_nothing():
    assert state(plan(marked(0), mode=""))["stops"] == ["gate-mode"]
    pending = "  mode: pending | proposed unattended (harness=claude-code runner=cloud) | guard 2x"
    s = state(plan(marked(0), mode=pending))
    assert s["mode"]["value"] == "pending" and s["mode"]["proposed"] == "unattended" and s["stops"] == ["gate-mode"]
    assert state(plan(marked(8), mode=""))["gates"] == []  # nothing left to dispatch


@test
def the_mode_line_keeps_the_words_verbatim():
    m = state(plan(marked(0), mode="  mode: unattended | proposed gated (harness=claude-code runner=none; CLAUDE_CODE_REMOTE unset) | guard 3x | confirmed 2026-10-06 session ab-12: unattended | no stops, thanks"))["mode"]
    assert m == {"value": "unattended", "proposed": "gated", "signal": "harness=claude-code runner=none; CLAUDE_CODE_REMOTE unset",
                 "harness": "claude-code", "runner": "none", "guard": 3.0, "guard_min": 50.0, "fixups": 2, "parent": "sonnet",
                 "date": "2026-10-06", "session": "ab-12", "via": "answer", "words": "unattended | no stops, thanks"}
    m = state(plan(marked(0), mode="  mode: gated | guard 2x | fixups 3 | confirmed 2026-10-06 session s1: gated, guard 9x, fixups 9"))["mode"]
    assert (m["guard"], m["fixups"]) == (2.0, 3)  # fields come only from before "confirmed"


@test
def the_parent_defaults_to_sonnet_and_comes_only_from_before_confirmed():
    assert state(plan(marked(0)))["parent"] == "sonnet"
    s = state(plan(marked(0), mode=GATED.replace("| confirmed", "| parent opus | confirmed")))
    assert s["parent"] == "opus" and s["mode"]["parent"] == "opus" and not s["errors"]
    s = state(plan(marked(0), mode=GATED.replace(": gated", ": gated, parent opus")))
    assert s["parent"] == "sonnet"  # the Owner's words never set a field
    s = state(plan(marked(0), mode=GATED.replace("| confirmed", "| parent haiku | confirmed")))
    assert "gate-0" in s["gates"] and any("parent haiku" in e for e in s["errors"])


@test
def escalations_are_read_back_from_review_log_notes():
    log = ("review wave-1 (repo m1 s1-s3) a1..b2: CONCERNS - s2 misses the guard; escalated: second CONCERNS, fix-up with a steer - 2026-10-06\n"
           "review wave-1 (repo m1 s1-s3) b2..c3: PASS - fixed; passed unattended: gate 1 (fix-up 1 of 2); escalated: step-up to [exec] - 2026-10-06\n")
    s = state(plan(marked(3), log=log))
    assert s["escalations"] == [{"wave": 1, "group": "repo m1 s1-s3", "reason": "second CONCERNS, fix-up with a steer"},
                                {"wave": 1, "group": "repo m1 s1-s3", "reason": "step-up to [exec]"}]


@test
def gated_mode_stops_at_every_gate():
    s = state(plan(marked(5)))
    assert s["stops"] == ["gate-4", "gate-2"] and s["checkpoints"] == []


@test
def unattended_mode_turns_review_and_milestone_gates_into_checkpoints():
    s = state(plan(marked(5), mode=UNATTENDED))
    assert s["gates"] == ["gate-4", "gate-2"] and s["checkpoints"] == ["gate-4", "gate-2"] and s["stops"] == []


@test
def unattended_gate_7_is_a_checkpoint_only_on_a_planned_xdeep_wave():
    assert state(plan(marked(6), mode=UNATTENDED))["checkpoints"] == ["gate-7"]
    unplanned = COST.replace("| 4 [xdeep] m2 s2-s3 | ~19M | ~$14 |\n", "")
    assert state(plan(marked(6), mode=UNATTENDED, cost=unplanned))["stops"] == ["gate-7"]


@test
def an_xdeep_fix_up_is_gate_7_and_stops_unattended():
    log = "review wave-4 (repo-a m2 s2-s3) 1111111..2222222: CONCERNS - replay window - 2026-10-06\n"
    s = state(plan(marked(8), log=log, mode=UNATTENDED))
    assert s["next"]["kind"] == "fixup" and s["next"]["label"] == "4-fix"
    assert s["stops"] == ["gate-7"] and s["checkpoints"] == []


@test
def a_blocked_gate_stops_even_unattended():
    s = state(plan(marked(5), status="5/8 | BLOCKED at gate 4 (milestone) | updated 2026-10-06", mode=UNATTENDED))
    assert "gate-4" in s["stops"] and "gate-2" in s["checkpoints"]


@test
def unattended_needs_the_cost_table():
    s = state(plan(marked(0), mode=UNATTENDED, cost=""))
    assert s["stops"][0] == "gate-0" and any("Cost table" in e for e in s["errors"])


@test
def the_cost_guard_trips_on_projected_spend_in_every_mode():
    under = "tokens wave-1 repo-a-m1-s1-s3 (claude-haiku-4-5): input ~1k / cache read ~1M / cache write ~0.1M / output ~20k | ~$30.00 API-equiv\n"
    s = state(plan(marked(5), tokens=under))
    assert s["cost"]["actual"] == 30.0 and s["cost"]["next_expected"] == 3.2 and s["cost"]["projected"] == 33.2
    assert not s["cost"]["tripped"]  # 33.2 <= 2 x 25
    over = under.replace("$30.00", "$48.00")
    for mode in (GATED, UNATTENDED):
        s = state(plan(marked(5), tokens=over, mode=mode))
        assert s["cost"]["tripped"] and "gate-guard" in s["stops"], s
    raised = UNATTENDED.replace("guard 2x", "guard 3x")
    assert "gate-guard" not in state(plan(marked(5), tokens=over, mode=raised))["gates"]


@test
def the_cost_guard_never_trips_below_its_floor():
    small = COST.replace("~$25 |", "~$10 |")
    under = "tokens wave-1 repo-a-m1-s1-s3 (claude-haiku-4-5): input ~1k / cache read ~1M / cache write ~0.1M / output ~20k | ~$40.00 API-equiv\n"
    s = state(plan(marked(5), tokens=under, mode=UNATTENDED.replace("guard 2x", "guard 3x min $50"), cost=small))
    assert s["cost"]["limit"] == 50.0 and s["cost"]["projected"] == 43.2 and not s["cost"]["tripped"], s["cost"]  # past 3 x 10, under $50
    over = under.replace("$40.00", "$47.00")
    s = state(plan(marked(5), tokens=over, mode=UNATTENDED.replace("guard 2x", "guard 3x min $50"), cost=small))
    assert s["cost"]["tripped"] and "gate-guard" in s["stops"], s["cost"]  # 50.2 > max(30, 50)
    big = COST.replace("~$25 |", "~$78 |")
    s = state(plan(marked(5), tokens=under.replace("$40.00", "$200.00"), mode=UNATTENDED.replace("guard 2x", "guard 3x min $50"), cost=big))
    assert s["cost"]["limit"] == 234.0 and not s["cost"]["tripped"], s["cost"]  # 3 x 78 wins over the floor
    default = UNATTENDED.replace(" | guard 2x", "")
    assert state(plan(marked(5), tokens=under, mode=default, cost=small))["cost"]["limit"] == 50.0  # defaults: 3x, $50


@test
def a_continuation_adds_nothing_to_the_projection():
    over = "tokens wave-4 repo-a-m2-s2-s3 (claude-opus-5-5): input ~1k / cache read ~1M / cache write ~0.1M / output ~20k | ~$45.00 API-equiv (output est.) session s1\n"
    s = state(plan(marked(7), tokens=over, mode=UNATTENDED))
    assert not s["next"]["start"] and s["cost"]["projected"] == 45.0 and not s["cost"]["tripped"]


@test
def a_fix_up_review_logged_as_wave_n_fix_resets_the_streak():
    log = ("review wave-2 (repo-b m1 s4) 846932b..518e99f: CONCERNS - gamma lacks a newline - 2026-10-06\n"
           "review wave-2-fix (repo-b m1 s4) 846932b..1234567: PASS - newline added - 2026-10-06\n")
    s = state(plan(marked(5), log=log))
    assert s["next"]["kind"] == "wave" and s["next"]["wave"] == 3
    again = log.replace("PASS - newline added", "CONCERNS - still no newline")
    assert state(plan(marked(5), log=again))["stops"] == ["gate-1"]


# ---- v4: automatic fix-ups (unattended), fix-up numbering ----

C1 = "review wave-2 (repo-b m1 s4) 846932b..518e99f: CONCERNS - gamma lacks a newline - 2026-10-06\n"
CHECK1 = "review wave-2 (repo-b m1 s4) 846932b..518e99f: CONCERNS - check_wave.py: repo-b: m1.s4 has no commit - 2026-10-06\n"


def again(n, note="still wrong"):
    return f"review wave-2-fix{'' if n == 1 else n} (repo-b m1 s4) 846932b..{n}{n}{n}{n}{n}{n}{n}: CONCERNS - {note} - 2026-10-06\n"


@test
def check_failure_unattended_is_an_automatic_fix_up():
    s = state(plan(marked(5), log=CHECK1, mode=UNATTENDED))
    n = s["next"]
    assert (n["kind"], n["label"], n["fix"], n["groups"]) == ("fixup", "2-fix", 1, ["repo-b m1 s4"]), n
    assert s["concerns"][0]["source"] == "check" and s["concerns"][0]["note"].startswith("check_wave.py: repo-b")
    assert s["gates"] == ["gate-1"] and s["checkpoints"] == ["gate-1"] and s["stops"] == [], s


@test
def check_failure_gated_still_stops():
    s = state(plan(marked(5), log=CHECK1))
    assert s["next"]["label"] == "2-fix" and s["stops"] == ["gate-1"] and s["checkpoints"] == []


@test
def a_disclosed_breach_is_gate_1_in_both_modes_blocked_or_ran():
    for how in ("blocked by the auto-mode classifier", "it ran"):
        note = f"worker disclosed: ran scripts/publish-formula.sh without DRY_RUN=1, {how}; review PASS: no tag or release"
        log = f"review wave-2 (repo-b m1 s4) 846932b..518e99f: CONCERNS - {note} - 2026-10-06\n"
        for mode in (GATED, UNATTENDED):
            s = state(plan(marked(5), log=log, mode=mode))
            assert s["next"]["label"] == "2-fix" and s["concerns"][0]["source"] == "disclosed", s["next"]
            assert s["gates"] == ["gate-1"] and s["stops"] == ["gate-1"] and s["checkpoints"] == [], (mode, s)
    # Another group's automatic fix-up in the same wave stays a checkpoint once the disclosed one is waived.
    waived = "review wave-2 (repo-b m1 s4) 846932b..518e99f: WAIVED - fine, nothing left the machine - 2026-10-06\n"
    s = state(plan(marked(5), log=log + waived + CHECK1.replace("repo-b m1 s4", "repo-c m1 s5"), mode=UNATTENDED))
    assert s["next"]["groups"] == ["repo-c m1 s5"] and s["checkpoints"] == ["gate-1"] and s["stops"] == [], s


@test
def a_first_review_concerns_needs_no_gate_in_either_mode():
    for mode in (GATED, UNATTENDED):
        s = state(plan(marked(5), log=C1, mode=mode))
        assert s["next"]["label"] == "2-fix" and s["gates"] == [] and s["concerns"][0]["source"] == "review"


@test
def concerns_twice_unattended_is_fix_up_2():
    s = state(plan(marked(5), log=C1 + again(1), mode=UNATTENDED))
    assert (s["next"]["label"], s["next"]["fix"]) == ("2-fix2", 2)
    assert s["checkpoints"] == ["gate-1"] and s["stops"] == []
    assert s["concerns"][0]["notes"] == ["gamma lacks a newline", "still wrong"]


@test
def a_check_failure_after_a_concerns_extends_the_streak():
    log = C1 + "review wave-2-fix (repo-b m1 s4) 846932b..9abcdef: CONCERNS - check_wave.py: repo-b: 9abcdef: no blank line after the subject - 2026-10-06\n"
    s = state(plan(marked(5), log=log, mode=UNATTENDED))
    assert s["next"]["label"] == "2-fix2" and s["checkpoints"] == ["gate-1"] and s["concerns"][0]["source"] == "check"


@test
def a_third_failure_stops_unattended():
    s = state(plan(marked(5), log=C1 + again(1) + again(2), mode=UNATTENDED))
    assert (s["next"]["label"], s["next"]["fix"]) == ("2-fix3", 3)
    assert s["stops"] == ["gate-1"] and s["checkpoints"] == []


@test
def concerns_twice_gated_still_stops():
    s = state(plan(marked(5), log=C1 + again(1)))
    assert s["next"]["label"] == "2-fix2" and s["stops"] == ["gate-1"]


@test
def the_fix_up_cap_comes_from_the_mode_line():
    three = UNATTENDED.replace("guard 2x", "guard 2x | fixups 3")
    assert state(plan(marked(5), log=C1 + again(1) + again(2), mode=three))["checkpoints"] == ["gate-1"]
    assert state(plan(marked(5), log=C1 + again(1) + again(2) + again(3), mode=three))["stops"] == ["gate-1"]
    one = UNATTENDED.replace("guard 2x", "guard 2x | fixups 1")
    assert state(plan(marked(5), log=C1 + again(1), mode=one))["stops"] == ["gate-1"]
    zero = UNATTENDED.replace("guard 2x", "guard 2x | fixups 0")
    s = state(plan(marked(5), log=C1, mode=zero))
    assert s["stops"][0] == "gate-0" and any("fixups 0" in e for e in s["errors"])


@test
def a_pass_on_fix_up_2_ends_the_streak():
    log = C1 + again(1) + "review wave-2-fix2 (repo-b m1 s4) 846932b..7777777: PASS - fixed - 2026-10-06\n"
    s = state(plan(marked(5), log=log, mode=UNATTENDED))
    assert s["next"]["kind"] == "wave" and s["next"]["wave"] == 3 and s["concerns"] == []


@test
def the_longest_streak_goes_first():
    other = "review wave-2 (repo-c m1 s5) 1111111..2222222: CONCERNS - delta - 2026-10-06\n"
    s = state(plan(marked(5), log=C1 + other + again(1), mode=UNATTENDED))
    assert s["next"]["groups"] == ["repo-b m1 s4"] and s["next"]["label"] == "2-fix2"
    log = C1 + other + again(1) + "review wave-2-fix2 (repo-b m1 s4) 846932b..7777777: PASS - fixed - 2026-10-06\n"
    s = state(plan(marked(5), log=log, mode=UNATTENDED))
    assert s["next"]["groups"] == ["repo-c m1 s5"] and s["next"]["label"] == "2-fix" and s["gates"] == []


@test
def an_xdeep_fix_up_2_still_stops_at_gate_7():
    log = ("review wave-4 (repo-a m2 s2-s3) 1111111..2222222: CONCERNS - replay window - 2026-10-06\n"
           "review wave-4-fix (repo-a m2 s2-s3) 1111111..3333333: CONCERNS - still open - 2026-10-06\n")
    s = state(plan(marked(8), log=log, mode=UNATTENDED))
    assert s["next"]["label"] == "4-fix2" and s["stops"] == ["gate-7"] and s["checkpoints"] == ["gate-1"]


@test
def fix_up_cost_rows_are_unplanned_and_the_guard_still_applies():
    cost = COST.replace("| 3 [deep] m2 s1 |", "| 2-fix [exec] repo-b m1 s4 | — | — |\n| 2-fix2 [exec] repo-b m1 s4 | — | — |\n| 3 [deep] m2 s1 |")
    spent = "tokens wave-2-fix repo-b-m1-s4 (claude-sonnet-5-5): input ~1k / cache read ~1M / cache write ~0.1M / output ~20k | ~$20.00 API-equiv\n"
    s = state(plan(marked(5), log=C1 + again(1), mode=UNATTENDED, cost=cost, tokens=spent))
    assert s["cost"]["next_expected"] is None and s["cost"]["projected"] == 20.0 and s["cost"]["expected_total"] == 25
    assert s["stops"] == []
    over = spent.replace("$20.00", "$51.00")
    s = state(plan(marked(5), log=C1 + again(1), mode=UNATTENDED, cost=cost, tokens=over))
    assert s["stops"] == ["gate-guard"] and s["checkpoints"] == ["gate-1"]


@test
def a_fix_up_marker_keeps_the_numbering_and_labels_its_unit():
    body = marked(5).replace("## m2 - Logic", "--- WAVE 2-fix [exec] ---\n#### m1.s6 - [exec] Newline fix\n\n## m2 - Logic")
    s = state(plan(body, mode=UNATTENDED))
    assert s["errors"] == [] and s["t"] == 4, s["errors"]
    assert (s["next"]["kind"], s["next"]["label"], s["next"]["wave"], s["next"]["steps"]) == ("wave", "2-fix", 2, ["m1.s6"])
    assert s["checkpoints"] == [] and s["stops"] == []


@test
def a_waived_line_ends_the_streak_and_is_listed():
    waive = "review wave-2-fix (repo-b m1 s4) 846932b..1111111: WAIVED - waive it - the newline doesn't matter - 2026-10-06\n"
    for mode in (GATED, UNATTENDED):
        s = state(plan(marked(5), log=CHECK1 + again(1) + waive, mode=mode))
        assert s["next"]["kind"] == "wave" and s["next"]["wave"] == 3 and s["concerns"] == [], s["next"]
        assert s["waivers"] == [{"wave": 2, "group": "repo-b m1 s4", "words": "waive it - the newline doesn't matter", "at": 2}], s["waivers"]
    assert state(plan(marked(5), log=C1))["waivers"] == []


@test
def fix_up_labels_outside_the_grammar_are_gate_0():
    body = marked(5).replace("## m2 - Logic", "--- WAVE 2-fix1 [exec] ---\n#### m1.s6 - [exec] Newline fix\n\n## m2 - Logic")
    s = state(plan(body))
    assert s["stops"][0] == "gate-0" and any("2-fix1" in e and "not a wave marker" in e for e in s["errors"]), s["errors"]
    s = state(plan(marked(5), log=C1.replace("wave-2 ", "wave-2-fix1 ")))
    assert s["stops"][0] == "gate-0" and any("doesn't parse" in e for e in s["errors"]), s["errors"]
    s = state(plan(body.replace("2-fix1 [exec]", "2-fix10 [exec]")))
    assert s["errors"] == [] and s["next"]["label"] == "2-fix10", s["errors"]


# ---- v6: the Kickoff prompt carries the confirmed mode ----

def prompted(mode_line, prompt_mode):
    """A Kickoff block with its prompt; prompt_mode None leaves the prompt's mode line out, as before the kickoff answer."""
    lines = ["In example/repo, read specs/handoffs/plan-x.md. The plan is already tagged.",
             "On branch feature/x (task branch): subagents commit each finished step."]
    lines += [f"Run in {prompt_mode} mode."] if prompt_mode else []
    lines += ["Run the personal-plan-orchestrate skill and resume at its resume.md."]
    return mode_line + "\n\n  Prompt to paste into the next chat:\n" + "".join(f"    {x}\n" for x in lines) + "\n---"


BY_PROMPT = "  mode: unattended | proposed unattended (harness=claude-code runner=cloud) | guard 2x | confirmed 2026-10-07 session b2 by Kickoff prompt: Run in unattended mode."


@test
def the_kickoff_prompt_carries_the_confirmed_mode():
    s = state(plan(marked(0), mode=prompted(UNATTENDED, "unattended")))
    assert s["errors"] == [] and s["prompt_mode"] == "unattended" and s["mode"]["via"] == "answer", s["errors"]
    text = plan(marked(0), mode=prompted(BY_PROMPT, "unattended"))
    s = state(text)
    assert s["errors"] == [] and (s["mode"]["via"], s["mode"]["session"], s["mode"]["words"]) == ("prompt", "b2", "Run in unattended mode.")
    assert kickoff_prompt(text).splitlines()[2] == "Run in unattended mode." and len(kickoff_prompt(text).splitlines()) == 4
    pending = "  mode: pending | proposed unattended (harness=claude-code runner=cloud) | guard 2x"
    s = state(plan(marked(0), mode=prompted(pending, None)))
    assert s["errors"] == [] and s["prompt_mode"] is None and s["stops"] == ["gate-mode"]
    assert state(plan(marked(0)))["prompt_mode"] is None and kickoff_prompt(plan(marked(0))) is None


@test
def a_kickoff_prompt_that_disagrees_with_the_mode_line_is_gate_0():
    for mode_line, prompt_mode, why in ((UNATTENDED, "gated", "names gated mode, but the confirmed mode is unattended"),
                                        (GATED, None, "has no mode line, but the confirmed mode is gated"),
                                        ("  mode: pending | proposed gated (harness=claude-code runner=none)", "gated", "no mode is confirmed yet")):
        s = state(plan(marked(0), mode=prompted(mode_line, prompt_mode)))
        assert s["stops"][0] == "gate-0" and any(why in e for e in s["errors"]), s["errors"]
    s = state(plan(marked(0), mode=prompted(GATED, "gated").replace("Run in gated mode.", "Run in gated mode, please.")))
    assert s["prompt_mode"] is None and s["stops"][0] == "gate-0"  # only the exact line counts


@test
def an_unattended_record_needs_a_signal_in_the_token_grammar():
    for signal in ("CLAUDE_CODE_REMOTE=true", "CLAUDE_CODE_REMOTE is true", "cloud session", "harness=claude-code runner=moon"):
        s = state(plan(marked(0), mode=UNATTENDED.replace("harness=claude-code runner=cloud", signal)))
        assert s["stops"][0] == "gate-0" and any("harness=<h> runner=" in e for e in s["errors"]), (signal, s["errors"])
    s = state(plan(marked(0), mode=GATED.replace("harness=claude-code runner=none", "no runner signal")))
    assert s["errors"] == [] and s["mode"]["runner"] is None  # gated relaxes nothing; the parent re-asks on a mismatch
    s = state(plan(marked(0), mode=UNATTENDED.replace("harness=claude-code", "harness=codex")))
    assert s["errors"] == [] and (s["mode"]["harness"], s["mode"]["runner"]) == ("codex", "cloud")


@test
def a_cursor_cloud_agent_records_its_unattended_proposal_by_the_cloud_mcp_signal():
    signal = "harness=cursor runner=cloud; Cursor Cloud MCP run-info answered"
    s = state(plan(marked(0), mode=UNATTENDED.replace("harness=claude-code runner=cloud", signal)))
    assert s["errors"] == [] and s["mode"]["value"] == "unattended" and s["mode"]["proposed"] == "unattended"
    assert (s["mode"]["harness"], s["mode"]["runner"]) == ("cursor", "cloud")


@test
def a_kickoff_prompt_must_name_the_plans_repo_and_path():
    s = state(plan(marked(0), mode=prompted(UNATTENDED, "unattended")))
    assert s["prompt_plan"] == {"repo": "example/repo", "path": "specs/handoffs/plan-x.md"}, s["prompt_plan"]
    bare = prompted(UNATTENDED, "unattended").replace("In example/repo, read", "Read")
    s = state(plan(marked(0), mode=bare))
    assert s["stops"][0] == "gate-0" and any("names no repo and plan" in e for e in s["errors"]), s["errors"]
    loose = prompted(GATED, "gated").replace("In example/repo, read specs/handoffs/plan-x.md", "Read /Users/gary/work/.scratch/plan-x.md")
    s = state(plan(marked(0), mode=loose))  # decision 11: a plan in no git repo keeps its absolute path
    assert s["errors"] == [] and s["prompt_plan"] == {"repo": None, "path": "/Users/gary/work/.scratch/plan-x.md"}, s["errors"]



# ---- resume.md "Resume": a fresh session answers the stop the last one saved ----

@test
def a_resume_re_records_the_mode_and_keeps_every_kind_of_stop():
    # The fresh session records "by Kickoff prompt" for itself before it re-posts the question: the edit clears nothing.
    concerns = "review wave-1 (repo m1 s1-s3) 1111111..2222222: CONCERNS - check_wave.py: missing trailer; review PASS - 2026-10-06\n"
    for gate, log in (("2", ""), ("1", ""), ("1", concerns), ("guard", ""), ("7", "")):
        status = f"0/8 groups done | BLOCKED at gate {gate} | updated 2026-10-06"
        before = state(plan(marked(0), status=status, log=log, mode=prompted(UNATTENDED, "unattended")))
        after = state(plan(marked(0), status=status, log=log, mode=prompted(BY_PROMPT, "unattended")))
        assert after["errors"] == [] and after["mode"]["session"] == "b2", after["errors"]
        assert f"gate-{gate}" in before["stops"] and after["stops"] == before["stops"], (gate, before["stops"], after["stops"])
        assert after["next"] == before["next"], gate


@test
def a_resume_at_completion_finds_nothing_to_dispatch():
    text = plan(marked(8), status="8/8 groups done | completed 2026-10-09", mode=prompted(BY_PROMPT, "unattended")) \
        .replace("--- KICKOFF: begin orchestration at [deep] ---", "--- KICKOFF: plan complete ---")
    s = state(text)
    assert s["errors"] == [] and s["next"] is None and s["stops"] == [] and s["checkpoints"] == [], s
    assert kickoff_prompt(text) is not None  # the prompt still parses, so a paste is recognized and answers nothing

# ---- m2.s2: the guard on split waves, the fix-up marker grammar ----

@test
def a_split_waves_later_unit_adds_nothing_to_the_projection():
    body = "--- WAVE 1 [exec] ---\n#### m1.s1 - [exec] A (done)\n#### m2.s1 - [exec] B\n"
    cost = COST.replace("| 1 [fast] m1 s1-s3 | ~3.4M | ~$0.90 |", "| 1 [exec] m1 s1, m2 s1 | ~3.4M | ~$9.0 |")
    tokens = "tokens wave-1 repo-a-m1-s1 (claude-sonnet-5-5): input ~1k / cache read ~1M / cache write ~0.1M / output ~20k | ~$45.00 API-equiv\n"
    s = state(plan(body, mode=UNATTENDED, cost=cost, tokens=tokens))
    assert s["next"]["start"] and s["next"]["milestone"] == "m2", s["next"]  # a unit of its own, gate 4
    assert s["cost"]["next_expected"] == 9.0 and s["cost"]["projected"] == 45.0 and not s["cost"]["tripped"], s["cost"]
    fresh = state(plan(body.replace(" (done)", ""), mode=UNATTENDED, cost=cost, tokens=tokens))
    assert fresh["cost"]["projected"] == 54.0 and fresh["cost"]["tripped"], fresh["cost"]  # its first unit counts the row


@test
def the_shape_section_rides_along_verbatim():
    shape = "## Shape\n\nCreates:\n- `src/a.py` — one new unit\nModifies:\n- `src/b.py`\n\n"
    s = state(plan(marked(0)).replace("# Plan: x\n\n", "# Plan: x\n\n" + shape))
    assert s["errors"] == [] and s["next"]["wave"] == 1, s["errors"]
    assert s["shape"] == shape.split("\n", 2)[2].strip(), s["shape"]  # the body, without its heading
    assert state(plan(marked(0)))["shape"] == ""


@test
def plan_start_and_canary_passed_come_from_the_review_log():
    fresh = state(plan(marked(0)))
    assert fresh["plan_start"] is None and fresh["canary_passed"] is False
    log = "review wave-1 (repo-b m1 s1-s3) 846932b..518e99f: CONCERNS - gamma lacks a newline - 2026-10-06\n"
    s = state(plan(marked(3), log=log))
    assert s["plan_start"] == "846932b" and s["canary_passed"] is False
    log += "review wave-1-fix (repo-b m1 s1-s3) 846932b..9a1b2c3: PASS - fixed - 2026-10-06\n"
    s = state(plan(marked(3), log=log))
    assert s["plan_start"] == "846932b" and s["canary_passed"] is True, s


@test
def a_step_id_with_whitespace_is_gate_0():
    body = marked(0).replace("#### m1.s1 - [fast] One", "#### Phase 1: [fast] One")
    s = state(plan(body))
    assert "gate-0" in s["gates"] and any("'Phase 1'" in e and "phase-1" in e for e in s["errors"]), s["errors"]
    slug = marked(0).replace("#### m1.s1 - [fast] One", "#### [fast] Wire Redis client")
    s = state(plan(slug))
    assert s["errors"] == [] and s["next"]["steps"][0] == "wire-redis-client", s


@test
def wave_markers_follow_the_standards_fix_up_grammar():
    import re
    standard = re.compile(r"^--- WAVE \d+(-fix([2-9]|[1-9]\d+)?)? \[(xdeep|deep|exec|fast)\] ---$")  # proposal §4 (b)
    for label in ("2", "2-fix", "2-fix2", "2-fix9", "2-fix10", "2-fix23", "2-fix1", "2-fix0", "2-fix01", "2-fix-2", "2fix"):
        line = f"--- WAVE {label} [exec] ---"
        body = marked(5).replace("## m2 - Logic", f"{line}\n#### m1.s6 - [exec] Fix\n\n## m2 - Logic") if label != "2" else marked(0)
        ok = not any("not a wave marker" in e for e in state(plan(body))["errors"])
        assert ok == bool(standard.match(line)), (label, ok)


def plan_file(body, handoff=None, **kw):
    """A plan in a temporary folder that is no git repo, so its working directory is the folder itself."""
    d = Path(tempfile.mkdtemp()).resolve() / "specs" / "handoffs"  # resolved: macOS temp dirs sit behind a /var symlink
    d.mkdir(parents=True)
    (d / "plan-x-owl.md").write_text(plan(body, **kw))
    if handoff is not None:
        (d / "handoff-x-owl.md").write_text(handoff)
    return d / "plan-x-owl.md"


@test
def next_says_complete_when_every_step_is_done():
    out = next_action(plan_file(marked(8)))
    assert out["action"]["do"] == "complete" and "launch" not in out["action"] and out["state"]["next"] is None


@test
def next_says_fix_plan_on_a_plan_error():
    out = next_action(plan_file(marked(0).replace("#### m1.s1 - [fast] One", "#### Phase 1: [fast] One")))
    assert out["action"]["do"] == "fix_plan" and "Phase 1" in out["action"]["reason"] and "launch" not in out["action"]


@test
def next_asks_at_the_stops_and_still_holds_the_launch_for_an_answer():
    a = next_action(plan_file(marked(5)))["action"]
    assert a["do"] == "ask" and a["ask"]["status"] == "BLOCKED at gate 4"
    assert a["ask"]["options"][:2] == ["Continue wave 3 [deep] m2 s1", "Stop here"], a["ask"]["options"]
    assert [g["gate"] for g in a["ask"]["gates"]] == ["gate-4", "gate-2"] and all(g["fires"] for g in a["ask"]["gates"])
    assert a["launch"]["approved_if_answered"] == [{"gate": "gate-4", "wave": 3}, {"gate": "gate-2", "wave": 3}]


@test
def next_never_offers_gate_0_or_gate_mode_for_approval():
    pending = "  mode: pending | proposed gated (harness=claude-code runner=none)"
    a = next_action(plan_file(marked(5), mode=pending))["action"]
    assert "gate-mode" in a["reason"] and all(x["gate"] not in ("gate-mode", "gate-0") for x in a["launch"]["approved_if_answered"])


@test
def next_gives_the_snapshot_command_the_spec_and_the_group():
    f = plan_file(marked(0))
    a = next_action(f, canary_done=True)["action"]
    scratch = f.parent / ".scratch"
    assert a["do"] == "launch" and a["unit"]["name"] == "m1 s1-s3" and a["unit"]["label"] == "1"
    assert a["snapshot"]["path"] == str(scratch / "orchestrate-plan-x-owl-1-snapshot.json") and "baseline" not in a["snapshot"]
    assert a["snapshot"]["command"].startswith(f"mkdir -p {scratch} && python3 ") and a["snapshot"]["command"].endswith(f"> {a['snapshot']['path']}")
    args = a["launch"]["args"]
    assert args["plugin"] == "personal", args["plugin"]
    assert args["canaryDone"] is True and args["approved"] == [] and "approval" not in args and "state" not in args
    assert "trailers" not in args
    g = args["groups"][0]
    assert g["id"] == "handoffs m1 s1-s3" and g["steps"] == ["m1.s1", "m1.s2", "m1.s3"] and g["acceptance"] == "" and g["standards"] == []
    assert g["spec"].count("#### m1.s") == 3 and g["spec"].startswith("#### m1.s1 - [fast] One")
    assert list(a["launch"]["step_specs"]) == ["m1.s1", "m1.s2", "m1.s3"]
    assert "plan_state.py" not in a["after"]["command"] and " --plan " + str(f) in a["after"]["command"] and "--trailer" not in a["after"]["command"]


@test
def next_keeps_a_plain_folders_snapshots_in_the_folders_own_scratch():
    f = plan_file(marked(0))
    dst = f.parents[2] / ".scratch"
    dst.mkdir()
    (dst / f.name).write_text(f.read_text())
    a = next_action(dst / f.name)["action"]
    assert a["snapshot"]["path"] == str(dst / "orchestrate-plan-x-owl-1-snapshot.json"), a["snapshot"]["path"]


@test
def next_state_is_todays_output_verbatim():
    f = plan_file(marked(2))
    assert next_action(f)["state"] == state(f.read_text())
    plain = subprocess.run([sys.executable, "-I", str(Path(sys.argv[1]) / "plan_state.py"), str(f)], capture_output=True, text=True)
    assert json.loads(plain.stdout) == state(f.read_text()) and "action" not in json.loads(plain.stdout)


@test
def next_reads_the_handoffs_two_carry_forward_sections_and_skips_a_placeholder():
    h = "# Handoff\n\n## Decisions so far\n\n- use the ledger API\n\n## Environment notes\n\n- none yet\n"
    args = next_action(plan_file(marked(0), handoff=h))["action"]["launch"]["args"]
    assert args["decisions"] == "- use the ledger API" and "environment" not in args


@test
def next_fixup_gets_the_waves_snapshot_as_baseline_and_the_groups_own_from():
    log = "review wave-1 (repo-a m1 s1-s3) aaa1111..bbb2222: CONCERNS - s2 skips the note - 2026-10-06\n"
    a = next_action(plan_file(marked(3), log=log))["action"]
    assert a["do"] == "launch" and a["unit"]["kind"] == "fixup" and a["unit"]["label"] == "1-fix"
    assert a["snapshot"]["path"].endswith("orchestrate-plan-x-owl-1-fix-snapshot.json")
    assert a["snapshot"]["baseline"]["path"].endswith("orchestrate-plan-x-owl-1-snapshot.json") and a["snapshot"]["baseline"]["exists"] is False
    g = a["launch"]["args"]["groups"][0]
    assert g["id"] == "repo-a m1 s1-s3" and g["from"] == "aaa1111" and g["steps"] == ["m1.s1", "m1.s2", "m1.s3"]



@test
def next_names_the_parent_and_what_a_sonnet_parent_escalates():
    a = next_action(plan_file(marked(0)))["action"]
    assert a["parent"] == {"model": "claude-sonnet-5-5", "alias": "sonnet", "effort": "high"} and "escalate" not in a
    a = next_action(plan_file(marked(0).replace("#### m1.s1 - [fast] One", "#### Phase 1: [fast] One")))["action"]
    assert a["escalate"][0].startswith("gate 0: ") and "Phase 1" in a["escalate"][0]
    log = ("review wave-1 (repo-a m1 s1-s3) aaa1111..bbb2222: CONCERNS - s2 skips the note - 2026-10-06\n"
           "review wave-1 (repo-a m1 s1-s3) aaa1111..ccc3333: CONCERNS - s2 still skips it - 2026-10-06\n")
    a = next_action(plan_file(marked(3), log=log))["action"]
    assert a["escalate"] == ["second CONCERNS on repo-a m1 s1-s3 (fix-up 2)"], a.get("escalate")
    a = next_action(plan_file(marked(3), log=log, mode=GATED.replace("| confirmed", "| parent opus | confirmed")))["action"]
    assert a["parent"]["model"] == "claude-opus-5-5" and "escalate" not in a  # an Opus parent decides inline


@test
def next_quotes_every_path_and_picks_the_harness_form():
    import os
    import re
    import shlex
    d = Path(tempfile.mkdtemp()).resolve() / "my dir" / "specs" / "handoffs"
    d.mkdir(parents=True)
    f = d / "plan-x-owl.md"
    f.write_text(plan(marked(0)))
    old = os.environ.pop("CLAUDE_CODE_SESSION_ID", None)
    try:
        a = next_action(f)["action"]
        parts = shlex.split(a["after"]["command"].replace("<", "_").replace(">", "_"))
        assert parts[parts.index("--plan") + 1] == str(f) and parts[parts.index("--snapshot") + 1].endswith("snapshot.json")
        assert "--group" in parts and "--token-line" in parts and "--run" not in parts and "--session-dir" not in parts
        assert a["after"]["placeholders"] == ["the group JSON", "the review verdicts", "the token lines"]
        sess = Path(tempfile.mkdtemp()).resolve() / "cfg"
        os.environ.update(CLAUDE_CODE_SESSION_ID="sid-1", CLAUDE_CONFIG_DIR=str(sess))
        assert "--run" not in next_action(f)["action"]["after"]["command"]  # no such session directory: no Claude form
        (sess / "projects" / re.sub(r"[^A-Za-z0-9]", "-", os.getcwd()) / "sid-1").mkdir(parents=True)
        parts = shlex.split(next_action(f)["action"]["after"]["command"].replace("<", "_").replace(">", "_"))
        assert parts[parts.index("--run") + 1].endswith("/workflows/_runId_.json") and "--group" not in parts
        assert parts[parts.index("--session-dir") + 1].endswith("sid-1")
    finally:
        os.environ.pop("CLAUDE_CODE_SESSION_ID", None)
        os.environ.pop("CLAUDE_CONFIG_DIR", None)
        if old:
            os.environ["CLAUDE_CODE_SESSION_ID"] = old


@test
def next_snapshots_the_plans_repo_beside_the_workers_when_they_differ():
    f = plan_file(marked(0))
    subprocess.run(["git", "init", "-q", str(f.parents[2])], check=True)
    worker = Path(tempfile.mkdtemp()).resolve()
    a = next_action(f, workdirs=[str(worker)])["action"]
    assert str(worker) in a["snapshot"]["command"] and str(f.parents[2]) in a["snapshot"]["command"]
    assert [w["path"] for w in a["launch"]["workdirs"]] == [str(worker)]
    assert str(f.parents[2]) in next_action(f)["action"]["snapshot"]["command"]

@test
def next_cli_takes_workdirs_and_the_canary_flag():
    f = plan_file(marked(0))
    wd = f.parent
    r = subprocess.run([sys.executable, "-I", str(Path(sys.argv[1]) / "plan_state.py"), "next", str(f), "--workdir", str(wd), "--canary-done",
                        ], capture_output=True, text=True)
    args = json.loads(r.stdout)["action"]["launch"]["args"]
    assert r.returncode == 0 and args["canaryDone"] is True and args["groups"][0]["workdir"] == str(wd.resolve())
    bad = subprocess.run([sys.executable, "-I", str(Path(sys.argv[1]) / "plan_state.py"), "next", str(f), "--bogus"], capture_output=True, text=True)
    assert bad.returncode != 0


@test
def next_does_not_assemble_groups_across_several_workdirs():
    f = plan_file(marked(0))
    a = next_action(f, workdirs=[str(f.parent), str(f.parent.parent)])["action"]
    assert "groups" not in a["launch"]["args"] and a["launch"]["step_specs"] and len(a["launch"]["workdirs"]) == 2
    assert any("split step_specs" in x for x in a["launch"]["parent_adds"])


@test
def step_spec_stops_at_the_next_heading_or_wave_marker_and_ignores_hashes_in_fences():
    text = "## m1\n#### s1 - [exec] A\nbody\n```\n# not a heading\n#### nor this\n```\nmore\n\n#### s2 - [exec] B\n\n--- WAVE 2 [exec] ---\n#### s3 - [exec] C\n"
    lines = text.splitlines()
    assert step_spec(lines, 2) == "#### s1 - [exec] A\nbody\n```\n# not a heading\n#### nor this\n```\nmore"
    assert step_spec(lines, 10) == "#### s2 - [exec] B"


@test
def md_section_returns_a_sections_body_and_nothing_for_a_placeholder():
    t = "# T\n\n## Decisions so far\n\n- a\n- b\n\n## Other\n\nx\n"
    assert md_section(t, "decisions so far") == "- a\n- b" and md_section(t, "missing") == ""
    assert md_section("## Environment notes\n\n- none yet\n", "environment notes") == ""


def tags(*steps):
    """An unmarked plan: one '## mN' heading per milestone, then '#### sK - [tag] title' steps."""
    out, ms = ["# P", ""], None
    for sid, tag, *title in steps:
        m, k = sid.split(".")
        if m != ms:
            out += [f"## {m} - M", ""]
            ms = m
        out.append(f"#### {k} - [{tag}] {title[0] if title else 'step ' + sid}")
    return "\n".join(out) + "\n"


def grouped(text):
    return [(w["tier"], w["steps"], w["folded"]) for w in waves(text)["waves"]]


@test
def waves_fold_a_short_fast_run_into_the_adjacent_exec_wave_and_keep_its_tag():
    t = tags(("m1.s1", "fast"), ("m1.s2", "exec"), ("m1.s3", "fast"), ("m1.s4", "fast"), ("m1.s5", "deep"))
    assert grouped(t) == [("exec", ["m1.s1", "m1.s2", "m1.s3", "m1.s4"], ["m1.s1", "m1.s3", "m1.s4"]),
                          ("deep", ["m1.s5"], [])], grouped(t)


@test
def waves_keep_three_or_more_fast_steps_as_their_own_wave():
    t = tags(("m1.s1", "exec"), ("m1.s2", "fast"), ("m1.s3", "fast"), ("m1.s4", "fast"))
    assert grouped(t) == [("exec", ["m1.s1"], []), ("fast", ["m1.s2", "m1.s3", "m1.s4"], [])], grouped(t)


@test
def waves_never_fold_fast_into_deep_or_xdeep():
    t = tags(("m1.s1", "deep"), ("m1.s2", "fast"), ("m1.s3", "xdeep"), ("m1.s4", "xdeep"))
    assert grouped(t) == [("deep", ["m1.s1"], []), ("fast", ["m1.s2"], []), ("xdeep", ["m1.s3", "m1.s4"], [])], grouped(t)


@test
def waves_cross_milestones_and_name_each_part():
    w = waves(tags(("m1.s1", "exec"), ("m1.s2", "exec"), ("m2.s1", "exec")))["waves"]
    assert len(w) == 1 and w[0]["name"] == "m1 s1-s2, m2 s1", w


@test
def the_consolidation_step_gets_its_own_wave_even_after_a_deep_one():
    t = tags(("m1.s1", "deep"), ("m1.s2", "deep", "Consolidate the plan's code"))
    assert grouped(t) == [("deep", ["m1.s1"], []), ("deep", ["m1.s2"], [])], grouped(t)


@test
def write_markers_puts_each_marker_above_its_first_heading():
    t = tags(("m1.s1", "fast"), ("m1.s2", "exec"), ("m1.s3", "deep"))
    out = write_markers(t, waves(t))
    assert "\n\n--- WAVE 1 [exec] ---\n#### s1 - [fast]" in out and "#### s2 - [exec] step m1.s2\n\n--- WAVE 2 [deep] ---\n#### s3" in out, out
    again = waves(out)
    assert again["markers_present"] and not again["violations"] and not again["waves"], again


@test
def marked_plans_are_checked_not_regrouped():
    t = "# P\n\n--- WAVE 1 [exec] ---\n#### s1 - [deep] Too deep\n#### s2 - [fast] ok\n\n--- WAVE 2 [xdeep] ---\n#### s3 - [deep] Not xdeep\n"
    w = waves(t)
    assert w["markers_present"] and w["waves"] == [] and len(w["violations"]) == 2, w
    assert "[deep] step s1 (line 4) is inside an [exec] wave" in w["violations"][0], w
    assert "holds only [xdeep] steps" in w["violations"][1], w


@test
def waves_cli_writes_once_and_exits_2_on_a_violation():
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "plan.md"
        p.write_text(tags(("m1.s1", "exec"), ("m1.s2", "deep")))
        cli = [sys.executable, "-I", str(Path(sys.argv[1]) / "plan_state.py"), "waves", str(p), "--write"]
        r = subprocess.run(cli, capture_output=True, text=True)
        assert r.returncode == 0 and json.loads(r.stdout)["wrote"] is True, r
        assert p.read_text().count("--- WAVE") == 2
        r = subprocess.run(cli, capture_output=True, text=True)
        assert r.returncode == 0 and json.loads(r.stdout)["wrote"] is False and p.read_text().count("--- WAVE") == 2, r
        p.write_text("--- WAVE 1 [fast] ---\n#### s1 - [exec] x\n")
        before = p.read_text()
        r = subprocess.run(cli, capture_output=True, text=True)
        assert r.returncode == 2 and json.loads(r.stdout)["violations"] and p.read_text() == before, r


failed = 0
for fn in tests:
    try:
        fn()
        print(f"ok   {fn.__name__}")
    except AssertionError as e:
        failed += 1
        print(f"FAIL {fn.__name__}: {e}")
print(f"{len(tests) - failed}/{len(tests)} passed")
sys.exit(1 if failed else 0)
