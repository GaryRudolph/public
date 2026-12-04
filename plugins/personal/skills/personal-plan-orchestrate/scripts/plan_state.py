#!/usr/bin/env python3
"""Compute the next dispatch unit of a tagged plan and the STOP gates before it.

Harness-neutral: every orchestrate parent runs it before each dispatch, and on
Claude Code the plan-segment workflow refuses to spawn unless the approvals
cover the gates it reports (the PreToolUse hook re-runs it from disk).

Reads only the plan file: wave markers, tagged headings and their (done)
markers, the Kickoff Status and mode lines and its prompt, the Cost table,
the Shape section, the Review log and the Token log.

A step's ID is its heading prefix, qualified by its milestone: step numbers
restart at s1 in each milestone (documentation.md "Steps within a
milestone"), so "#### s2 - [exec] ..." under "## m3 - ..." is m3.s2, the
prefix its commits carry. An explicit m3.s2 prefix is the same ID; a step in
no milestone keeps its bare prefix, and one with no prefix gets its title's
slug. An ID is one token: a prefix with whitespace ("#### Phase 1: ...") can
never lead a commit subject, so it is gate 0.

Three plan facts ride along for the launch: `shape`, the body of the plan's
"## Shape" section without its heading (plan-tagging.md "Shape"); `plan_start`, the <from> of
the first Review log line, the commit the plan's work began at; and
`canary_passed`, true once any Review log line is a PASS, after which a
workstation session launches whole waves (the canary fires per plan there,
and per session on a runner, whose session is a new container).

Every gate derives from the plan in every mode. The mode only splits them:
in gated mode every gate stops; in unattended mode gates 2, 3, 4, a planned
wave's gate 7, and gate 1 on an automatic fix-up within the mode line's cap
become checkpoints (logged, not asked), and the rest stop. The cost guard
(gate-guard) and an unconfirmed mode (gate-mode) stop in every mode.

Fix-ups come from the Review log. The k-th CONCERNS line in a row for a group
of wave N makes the next unit its fix-up, labeled N-fix for k = 1 and N-fix<k>
after (plan-waves.md "Fix-up waves"). A check_wave.py failure is logged as
a CONCERNS line whose note starts "check_wave.py:", so it starts or extends
the same streak, and it is gate 1. A worker's disclosed breach is logged as a
CONCERNS line whose note starts "worker disclosed:", and its fix-up is gate 1
in both modes, never an automatic one. A streak of two or more is gate 1 too.
A PASS ends the streak, and so does a WAIVED line, which carries the Owner's
answer to that gate 1 verbatim (the hook checks the words).

The Kickoff prompt carries the confirmed mode on a line of its own, "Run in
unattended mode." or "Run in gated mode.", so pasting it confirms the mode in
a new session ("by Kickoff prompt" on the mode line). A prompt whose mode line
doesn't match the confirmed mode is gate 0, and so is one with no line that
names the plan's repo and path ("In <owner>/<repo>, read specs/handoffs/...",
or "Read /<absolute path>." for a plan in no git repo).

The mode line's head also names the parent, "parent sonnet" (the default when
the field is absent) or "parent opus" (SKILL.md "The parent"). Any other value
is gate 0. A Sonnet parent hands gate 0 and a second CONCERNS on a group to an
Opus subagent, so `next` lists those under `action.escalate`; the parent logs
each with wave_end.py --escalated, and `escalations` reads them back from the
Review log notes ("; escalated: <reason>").

The proposal's signal is fixed tokens, "harness=<h> runner=<r>", optionally
followed by "; <note>", so a new session can compare its own environment with
the one the mode was proposed for. An unattended record whose signal doesn't
parse is gate 0.

Usage: plan_state.py <plan.md>     prints one JSON object
       plan_state.py next <plan.md> [--workdir D]... [--canary-done]
           prints {"state": <the object above, verbatim>, "action": {...}}: what the
           parent does next and the exact commands and launch arguments for it, all
           derived from the plan, the handoff and git. It states facts and the
           documented gate table; whether a message answers a stop stays the parent's.
       plan_state.py waves <plan.md> [--write]
           groups the tagged steps into waves by plan-waves.md's no-thrash rule and
           checks the <= constraint: {"markers_present", "waves": [{n, tier, name,
           steps, folded, line}], "violations", "wrote"}. A consolidation step
           ("Consolidate the plan's code") always gets a wave of its own. With markers
           already in the plan it groups nothing and checks every marked step against
           its marker. --write puts "--- WAVE N [tier] ---" above each wave's first
           heading, only when the plan has no markers and nothing violates; a
           violation exits 2 and writes nothing.
"""

import json
import os
import re
import shlex
import subprocess
import sys
from pathlib import Path

ORDER = {"fast": 0, "exec": 1, "deep": 2, "xdeep": 3}
# A fix-up of wave N is N-fix, then N-fix2, N-fix3 (plan-waves.md "Fix-up waves"); never N-fix1 or N-fix02.
FIX = r"-fix(?:[2-9]|[1-9]\d+)?"
WAVE_RE = re.compile(r"^--- WAVE (\d+)(" + FIX + r")? \[(xdeep|deep|exec|fast)\] ---\s*$")
HEADING_RE = re.compile(r"^(#+)\s+(?:[\u2b1c\u2705]\ufe0f?\s*)?(.*?)\s*$")  # a leading \u2b1c/\u2705 is the status emoji, not part of the ID or title
TAG_RE = re.compile(r"\[(xdeep|deep|exec|fast)\]")
DONE_RE = re.compile(r"\(done\)\s*$")
MILESTONE_RE = re.compile(r"^(?:m(\d+)\b|milestone\s+(\d+)\b)", re.I)
BARE_STEP_RE = re.compile(r"^s\d+$")  # a step heading's s{K} prefix with no m{N} before it
BLOCKED_RE = re.compile(r"BLOCKED at gate ([\w-]+)")
# A fix-up's review is logged as wave-N-fix, wave-N-fix2, ...; it counts toward wave N's group.
# WAIVED is never a review: it records the Owner's answer to a gate 1, verbatim, and ends the streak.
REVIEW_RE = re.compile(
    r"^\s*(?:[-*]\s+)?`?review wave-(\d+)(?:" + FIX + r")? \((.+?)\) (\S+)\.\.(\S+): (PASS|CONCERNS|WAIVED) - (.*) - (\d{4}-\d\d-\d\d)`?\s*$")
REVIEW_START_RE = re.compile(r"^\s*(?:[-*]\s+)?`?review wave-")
# Kickoff mode line. The Owner's words come last, verbatim, so they may hold any character:
#   mode: unattended | proposed unattended (harness=claude-code runner=cloud) | guard 3x min $50 | fixups 2 | parent sonnet | confirmed 2026-10-06 session <id>: <words>
# A new session that the Owner started by pasting the Kickoff prompt records the prompt's mode line as the words:
#   ... | confirmed 2026-10-07 session <id> by Kickoff prompt: Run in unattended mode.
MODE_RE = re.compile(r"^mode:\s*(gated|unattended|pending)\b(.*)$")
CONFIRMED_RE = re.compile(r"\|\s*confirmed (\d{4}-\d\d-\d\d) session (\S+?)( by Kickoff prompt)?: (.*)$")
PROMPT_START = "Prompt to paste into the next chat:"
PROMPT_MODE_RE = re.compile(r"^Run in (gated|unattended) mode\.$")
PROPOSED_RE = re.compile(r"\|\s*proposed (gated|unattended)(?: \(([^)]*)\))?")
# The proposal's signal: which harness proposed the mode, and which runner it ran on (none: a workstation).
SIGNAL_RE = re.compile(r"^harness=(claude-code|codex|cursor|grok|gemini|muse) runner=(cloud|self-hosted|ci|none)(?:;.*)?$")
# The Kickoff prompt's plan line names the repo that holds the plan and the plan's path in it.
PROMPT_PLAN_RE = re.compile(r"^(?:In (\S+), read (specs/handoffs/plan-[\w.-]+\.md)|Read (/\S+\.md))\.(?:\s|$)")
GUARD_RE = re.compile(r"\|\s*guard (\d+(?:\.\d+)?)x(?: min \$(\d+(?:\.\d+)?))?(?=\s|\||$)")
FIXUPS_RE = re.compile(r"\|\s*fixups (\d+)\b")
PARENT_RE = re.compile(r"\|\s*parent (\S+?)(?=\s|\||$)")
# The parent's model and effort per the mode line's parent field (SKILL.md "The parent"); the picker's [exec] and [deep] rows.
PARENTS = {"sonnet": {"model": "claude-sonnet-5-5", "alias": "sonnet", "effort": "high"},
           "opus": {"model": "claude-opus-5-5", "alias": "opus", "effort": "high"}}
DEFAULT_PARENT = "sonnet"
ESCALATED_RE = re.compile(r";\s*escalated: ([^;]+?)\s*(?=;|$)")  # a Review log note's escalation, logged by wave_end.py --escalated
COST_ROW_RE = re.compile(r"^\|\s*(\d+(?:" + FIX + r")?) \[(?:xdeep|deep|exec|fast)\][^|]*\|[^|]*\|\s*(~?\$([\d.]+)|\u2014|-)\s*\|")
COST_TOTAL_RE = re.compile(r"^\|\s*\*\*Total\*\*\s*\|[^|]*\|\s*~?\$([\d.]+)\s*\|")
TOKEN_RE = re.compile(r"^\s*(?:[-*]\s+)?`?tokens \S+ .*\|\s*(?:~\$([\d.]+)|n/a) API-equiv")
DEFAULT_GUARD = 3.0  # stop when projected spend passes this multiple of the expected total...
DEFAULT_GUARD_MIN = 50.0  # ...and this floor in API-equiv dollars, whichever is higher
DEFAULT_FIXUPS = 2  # automatic fix-ups per group, unattended
CHECK_NOTE = "check_wave.py:"  # a Review log note that records a failed check, not a review
DISCLOSED_NOTE = "worker disclosed:"  # a Review log note that records a rule a worker disclosed breaking
UNATTENDED_CHECKPOINTS = {"gate-2", "gate-3", "gate-4"}


def milestone_of(text):
    m = MILESTONE_RE.match(text)
    return f"m{m.group(1) or m.group(2)}" if m else None


def fix_label(wave, k):
    return f"{wave}-fix" if k == 1 else f"{wave}-fix{k}"


def source_of(note):
    """What a CONCERNS line records: a failed check, a worker's disclosed breach, or a review's concern."""
    return "check" if note.startswith(CHECK_NOTE) else "disclosed" if note.startswith(DISCLOSED_NOTE) else "review"


def mode_of(line):
    m = MODE_RE.match(line)
    if not m:
        return None
    rest, c = m.group(2), CONFIRMED_RE.search(m.group(2))
    head = rest[:c.start()] if c else rest  # the words after "confirmed" are the Owner's, never fields
    p, g, f, par = PROPOSED_RE.search(head), GUARD_RE.search(head), FIXUPS_RE.search(head), PARENT_RE.search(head)
    sig = SIGNAL_RE.match((p and p.group(2) or "").strip())
    return {"value": m.group(1) if c else "pending", "proposed": p and p.group(1), "signal": p and p.group(2),
            "harness": sig and sig.group(1), "runner": sig and sig.group(2),
            "guard": float(g.group(1)) if g else DEFAULT_GUARD,
            "guard_min": float(g.group(2)) if g and g.group(2) else DEFAULT_GUARD_MIN, "fixups": int(f.group(1)) if f else DEFAULT_FIXUPS,
            "parent": par.group(1) if par else DEFAULT_PARENT,
            "date": c and c.group(1), "session": c and c.group(2), "via": c and ("prompt" if c.group(3) else "answer"),
            "words": c and c.group(4).strip()}


def parse(text):
    errors, steps, reviews, shape, tagged = [], [], [], [], []
    status, mode, wave, fence, kickoff_fence = None, None, None, False, False
    prompt, in_prompt = None, False  # the Kickoff prompt's lines, stripped
    enclosing = {}  # heading level -> milestone of the latest heading at that level
    markers = []
    section = None  # the current "## " section, lowercased
    cost = {"rows": {}, "total": None, "actual": 0.0}
    in_cost = False
    for no, line in enumerate(text.splitlines(), 1):
        if line.lstrip().startswith("```"):
            fence, kickoff_fence, in_prompt = not fence, False, False
            continue
        if fence:
            kickoff_fence = kickoff_fence or "--- KICKOFF:" in line
            if kickoff_fence and in_prompt:
                if line.strip() == "---":
                    in_prompt = False
                elif line.strip():
                    prompt.append(line.strip())
            elif kickoff_fence and prompt is None and line.strip() == PROMPT_START:
                prompt, in_prompt = [], True
            if kickoff_fence and status is None and line.strip().startswith("Status:"):
                status = line.strip()
            if kickoff_fence and mode is None:
                mode = mode_of(line.strip())
            continue
        if line.startswith("**Cost ("):
            in_cost = True
            continue
        if in_cost:
            if line.startswith("|"):
                r, t = COST_ROW_RE.match(line), COST_TOTAL_RE.match(line)
                if r:
                    cost["rows"][r.group(1)] = float(r.group(3)) if r.group(3) else None
                elif t:
                    cost["total"] = float(t.group(1))
                continue
            if line.strip() and not line.startswith("Expected values"):
                in_cost = False
        if line.startswith("## "):
            section = line.strip().lower()
        elif section == "## shape":
            shape.append(line)
            continue
        if section == "## review log":
            m = REVIEW_RE.match(line)
            if m:
                reviews.append({"wave": int(m.group(1)), "group": m.group(2), "from": m.group(3), "to": m.group(4),
                                "verdict": m.group(5), "note": m.group(6)})
            elif REVIEW_START_RE.match(line):
                errors.append(f"line {no}: a Review log line the grammar doesn't parse: {line.strip()[:80]!r}")
            continue
        if section == "## token log":
            m = TOKEN_RE.match(line)
            if m and m.group(1):
                cost["actual"] += float(m.group(1))
            continue
        m = WAVE_RE.match(line)
        if m:
            wave = {"n": int(m.group(1)), "tier": m.group(3), "label": m.group(1) + (m.group(2) or ""),
                    "fix": bool(m.group(2))}
            markers.append(wave)
            continue
        if line.startswith("--- WAVE"):
            errors.append(f"line {no}: {line.strip()!r} is not a wave marker (N, N-fix, or N-fix<k> for k of 2 or more)")
            continue
        h = HEADING_RE.match(line)
        if not h:
            continue
        level, body = len(h.group(1)), h.group(2)
        tag = TAG_RE.search(body)
        if not tag:
            enclosing = {k: v for k, v in enclosing.items() if k < level}
            enclosing[level] = milestone_of(body)
            continue
        prefix = body[:tag.start()].strip().rstrip("-:.").strip()
        title = DONE_RE.sub("", body[tag.end():]).strip()
        sid = prefix or re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
        ms = milestone_of(prefix) or next((v for k, v in sorted(enclosing.items(), reverse=True) if k < level and v), None)
        if ms and BARE_STEP_RE.match(prefix):
            sid = f"{ms}.{prefix}"  # s{K} restarts in each milestone (documentation.md), so its ID is m{N}.s{K}, as in commits
        if re.search(r"\s", sid):
            errors.append(f"line {no}: step ID {sid!r} has whitespace, so no commit subject can start with it; "
                          f"make the prefix one token ({re.sub(r'[^A-Za-z0-9.]+', '-', sid).strip('-').lower()}, or the s{{K}} shape)")
        tagged.append({"id": sid, "tag": tag.group(1), "title": title, "milestone": ms, "line": no,
                       "label": wave and wave["label"], "tier": wave and wave["tier"]})
        if wave is None:
            errors.append(f"line {no}: tagged step {sid} comes before any wave marker")
            continue
        steps.append({"id": sid, "tag": tag.group(1), "done": bool(DONE_RE.search(body)), "wave": wave["n"],
                      "label": wave["label"], "tier": wave["tier"], "milestone": ms, "line": no})
    return status, mode, cost, markers, steps, reviews, errors, prompt, "\n".join(shape).strip(), tagged


def kickoff_prompt(text):
    """The Kickoff block's prompt to paste into the next chat, one stripped line per line, or None."""
    prompt = parse(text)[7]
    return "\n".join(prompt) if prompt is not None else None


def units_of(steps):
    """Consecutive steps under the same marker and in the same milestone: one dispatch unit."""
    units = []
    for s in steps:
        if units and units[-1]["label"] == s["label"] and units[-1]["milestone"] == s["milestone"]:
            units[-1]["steps"].append(s)
        else:
            units.append({"wave": s["wave"], "label": s["label"], "tier": s["tier"], "milestone": s["milestone"],
                          "steps": [s]})
    return units


def state(text):
    status, mode, cost, markers, steps, reviews, errors, prompt, shape, _ = parse(text)
    ns = [w["n"] for w in markers if not w["fix"]]  # a fix-up marker reuses its wave's number
    if ns != list(range(1, len(ns) + 1)):
        errors.append(f"wave markers are numbered {ns}, expected 1..{len(ns)} in order")
    for s in steps:
        if ORDER[s["tag"]] > ORDER[s["tier"]]:
            errors.append(f"{s['id']}: [{s['tag']}] step inside a [{s['tier']}] wave (the <= constraint)")
        if s["tier"] == "xdeep" and s["tag"] != "xdeep":
            errors.append(f"{s['id']}: [{s['tag']}] step inside an [xdeep] wave; re-run the no-thrash pass")
    seen = set()
    for s in steps:
        if s["id"] in seen:
            errors.append(f"step id {s['id']} appears twice")
        seen.add(s["id"])
    if not steps:
        errors.append("no tagged steps")

    out = {"version": 3, "t": len(ns), "done": sum(s["done"] for s in steps), "total": len(steps),
           "status": status, "mode": mode, "blocked": None, "concerns": [], "prev": None, "next": None, "gates": [],
           "stops": [], "checkpoints": [], "waivers": [], "cost": None, "milestones": any(s["milestone"] for s in steps),
           "prompt_mode": None, "prompt_plan": None, "shape": shape,
           "parent": (mode or {}).get("parent", DEFAULT_PARENT),
           "escalations": [{"wave": r["wave"], "group": r["group"], "reason": e.group(1)}
                           for r in reviews for e in ESCALATED_RE.finditer(r["note"])],
           "plan_start": reviews[0]["from"] if reviews else None,
           "canary_passed": any(r["verdict"] == "PASS" for r in reviews), "errors": errors}
    if prompt is not None:  # the prompt carries the confirmed mode, and nothing before it is confirmed
        out["prompt_mode"] = next((m.group(1) for m in map(PROMPT_MODE_RE.match, prompt) if m), None)
        confirmed = mode["value"] if mode and mode["value"] != "pending" else None
        if out["prompt_mode"] != confirmed:
            has = f"names {out['prompt_mode']} mode" if out["prompt_mode"] else "has no mode line"
            errors.append(f"the Kickoff prompt {has}, but " + (f"the confirmed mode is {confirmed}: write \"Run in {confirmed} mode.\""
                          if confirmed else "no mode is confirmed yet: the mode line comes with the kickoff answer"))
        at = next((m for m in map(PROMPT_PLAN_RE.match, prompt) if m), None)
        if at:
            out["prompt_plan"] = {"repo": at.group(1), "path": at.group(2) or at.group(3)}
        else:
            errors.append("the Kickoff prompt names no repo and plan: start it \"In <owner>/<repo>, read specs/handoffs/plan-<topic>-<word>.md.\" "
                          "(\"Read /<absolute path>.\" for a plan in no git repo)")
    if out["parent"] not in PARENTS:
        errors.append(f"parent {out['parent']} on the mode line: it is sonnet or opus")
    if mode and mode["value"] == "unattended" and not mode["runner"]:
        errors.append(f"the mode line's proposed ({mode['signal']}) signal must read harness=<h> runner=<cloud|self-hosted|ci|none>, "
                      "so a new session can tell whether its environment matches")
    m = BLOCKED_RE.search(status or "")
    if m:
        out["blocked"] = "gate-" + m.group(1)

    # Review log: the trailing run of CONCERNS per (wave, group), with its notes oldest first.
    streak, last = {}, {}
    for r in reviews:
        key = (r["wave"], r["group"])
        streak[key] = streak.get(key, []) + [r["note"]] if r["verdict"] == "CONCERNS" else []
        last[key] = r
    out["concerns"] = [{"wave": k[0], "group": k[1], "count": len(notes), "note": last[k]["note"], "notes": notes,
                        "source": source_of(last[k]["note"]),
                        "from": last[k]["from"], "to": last[k]["to"]} for k, notes in streak.items() if notes]
    # "at" is the line's place in the Review log, so a waiver moved after a later CONCERNS line reads as a new one.
    out["waivers"] = [{"wave": r["wave"], "group": r["group"], "words": r["note"], "at": i}
                      for i, r in enumerate(reviews) if r["verdict"] == "WAIVED"]
    cap = mode["fixups"] if mode else DEFAULT_FIXUPS
    if cap < 1:
        errors.append(f"fixups {cap} on the mode line: the cap counts the first fix-up, so it is 1 or more")

    units = units_of(steps)
    gates = []
    if out["blocked"]:
        gates.append(out["blocked"])
    if out["concerns"]:
        first = min(c["wave"] for c in out["concerns"])
        k = max(c["count"] for c in out["concerns"] if c["wave"] == first)
        mine = [c for c in out["concerns"] if c["wave"] == first and c["count"] == k]  # the longest streak goes first
        u = next((u for u in units if u["label"] == str(first)), None)
        out["next"] = {"kind": "fixup", "wave": first, "label": fix_label(first, k), "fix": k,
                       "tier": u["tier"] if u else None, "milestone": u["milestone"] if u else None,
                       "groups": sorted(c["group"] for c in mine), "steps": [], "start": False}
        if k >= 2 or any(c["source"] in ("check", "disclosed") for c in mine):
            gates.append("gate-1")  # a failed check, a disclosed breach, or a fix-up that drew CONCERNS again
        if u and u["tier"] == "xdeep":
            gates.append("gate-7")  # every [xdeep] dispatch; a fix-up row is unplanned (expected "—")
        if u is None:
            errors.append(f"Review log names wave {first}, which the plan has no steps for")
    else:
        idx = next((i for i, s in enumerate(steps) if not s["done"]), None)
        if idx is not None:
            u = next(u for u in units if steps[idx] in u["steps"])
            later_done = [s["id"] for s in steps[idx + 1:] if s["done"] and s not in u["steps"]]
            if later_done:
                errors.append(f"steps marked done after the first open step {steps[idx]['id']}: {', '.join(later_done)}")
            start = u["steps"][0] is steps[idx] and not any(s["done"] for s in u["steps"])
            pu = None
            if start and idx > 0:
                pu = next(x for x in units if steps[idx - 1] in x["steps"])
            elif not start:
                pu = u
            out["prev"] = pu and {"wave": pu["wave"], "tier": pu["tier"], "milestone": pu["milestone"]}
            out["next"] = {"kind": "wave", "wave": u["wave"], "label": u["label"], "fix": 0, "tier": u["tier"],
                           "milestone": u["milestone"], "steps": [s["id"] for s in u["steps"] if not s["done"]],
                           "groups": [], "start": start}
            if start and pu:
                if pu["milestone"] != u["milestone"] and (pu["milestone"] or u["milestone"]):
                    gates.append("gate-4")
                if ORDER[pu["tier"]] <= ORDER["exec"] and ORDER[u["tier"]] >= ORDER["deep"]:
                    gates.append("gate-3" if pu["tier"] == "fast" else "gate-2")
            wave_started = any(s["done"] for s in steps if s["label"] == u["label"])
            if u["tier"] == "xdeep" and not wave_started:
                gates.append("gate-7")
    nxt = out["next"]
    unattended = bool(mode) and mode["value"] == "unattended"
    if nxt:
        if mode is None or mode["value"] == "pending":
            gates.insert(0, "gate-mode")  # no confirmed answer to the kickoff question: dispatch nothing
        row = cost["rows"].get(nxt["label"])
        # A wave's expected $ counts once, before any of its steps is done: not again for a canary's continuation or
        # for a later unit of a wave split across milestones, whose start is true but whose wave has begun.
        begun = nxt["kind"] == "wave" and any(s["done"] for s in steps if s["label"] == nxt["label"])
        spend_next = (row or 0.0) if (nxt["kind"] == "fixup" or not begun) else 0.0
        guard = mode["guard"] if mode else DEFAULT_GUARD
        guard_min = mode["guard_min"] if mode else DEFAULT_GUARD_MIN
        out["cost"] = {"expected_total": cost["total"], "actual": round(cost["actual"], 2), "next_expected": row,
                       "projected": round(cost["actual"] + spend_next, 2), "guard": guard, "guard_min": guard_min,
                       "limit": None, "tripped": False}
        if cost["total"]:
            out["cost"]["limit"] = round(max(guard * cost["total"], guard_min), 2)
            out["cost"]["tripped"] = out["cost"]["projected"] > out["cost"]["limit"]
            if out["cost"]["tripped"]:
                gates.append("gate-guard")
        elif unattended:
            errors.append("unattended mode needs the Cost table's Total row for the cost guard")
    if errors:
        gates.insert(0, "gate-0")
    out["gates"] = list(dict.fromkeys(gates))
    planned = bool(nxt) and nxt["kind"] == "wave" and cost["rows"].get(nxt["label"]) is not None
    # Past the cap gate 1 stops, and so does a disclosed breach's fix-up, in both modes.
    auto_fix = bool(nxt) and nxt["kind"] == "fixup" and nxt["fix"] <= cap and not any(
        c["source"] == "disclosed" for c in out["concerns"] if c["wave"] == nxt["wave"] and c["group"] in nxt["groups"])
    soft = UNATTENDED_CHECKPOINTS | ({"gate-7"} if planned else set()) | ({"gate-1"} if auto_fix else set())
    blocked = out["blocked"]
    out["checkpoints"] = [g for g in out["gates"] if unattended and g in soft and g != blocked]
    out["stops"] = [g for g in out["gates"] if g not in out["checkpoints"]]
    return out


# One line per gate plan_state can report, from SKILL.md's "Gates" table: a question to the Owner quotes it.
GATE_FIRES = {
    "gate-mode": "no confirmed kickoff answer",
    "gate-0": "a plan or launch error",
    "gate-1": "a failed, repeated or disclosed concern, or a scope breach",
    "gate-2": "a [deep] or [xdeep] unit right after an [exec] unit",
    "gate-3": "a [deep] or [xdeep] unit right after a [fast] unit",
    "gate-4": "a unit in another milestone",
    "gate-7": "an [xdeep] unit's first launch, or a fix-up of one",
    "gate-guard": "projected spend passes the cost guard",
}
NO_ENTRY_RE = re.compile(r"[-*\s(]*(none( yet)?|n/a)[).\s]*", re.I)  # a handoff section holding only a placeholder


def unit_name(milestone, ids):
    """'m1 s4-s5': a unit's steps without their milestone prefix, the form Status and group ids use."""
    short = [i[len(milestone) + 1:] if milestone and i.startswith(milestone + ".") else i for i in ids]
    body = short[0] if len(short) == 1 else f"{short[0]}-{short[-1]}" if short else ""
    return f"{milestone} {body}".strip() if milestone else body


CONSOLIDATE = "Consolidate the plan's code"  # plan-waves.md "Consolidation step": always a wave of its own


def group_waves(tagged):
    """plan-waves.md "No-thrash rule": runs of one tag; a [fast] run of fewer than 3 next to an [exec] run folds into
    it (its tags unchanged); then adjacent waves of one execution tier merge. A consolidation step never merges."""
    runs = []
    for s in tagged:
        alone = s["title"] == CONSOLIDATE
        if runs and runs[-1]["tag"] == s["tag"] and not alone and not runs[-1]["alone"]:
            runs[-1]["steps"].append(s)
        else:
            runs.append({"tag": s["tag"], "tier": s["tag"], "steps": [s], "alone": alone})
    for i, r in enumerate(runs):
        near = [runs[j] for j in (i - 1, i + 1) if 0 <= j < len(runs) and not runs[j]["alone"]]
        if r["tag"] == "fast" and len(r["steps"]) < 3 and not r["alone"] and any(n["tag"] == "exec" for n in near):
            r["tier"] = "exec"
    waves = []
    for r in runs:
        if waves and waves[-1]["tier"] == r["tier"] and not r["alone"] and not waves[-1]["alone"]:
            waves[-1]["steps"] += r["steps"]
        else:
            waves.append({"tier": r["tier"], "steps": list(r["steps"]), "alone": r["alone"]})
    return waves


def violation(step, tier):
    """plan-waves.md "The <= constraint": a step tagged above its wave's tier, or anything but [xdeep] in an [xdeep] wave."""
    if ORDER[step["tag"]] > ORDER[tier]:
        return f"[{step['tag']}] step {step['id']} (line {step['line']}) is inside an [{tier}] wave"
    if tier == "xdeep" and step["tag"] != "xdeep":
        return f"[{step['tag']}] step {step['id']} (line {step['line']}) is inside an [xdeep] wave, which holds only [xdeep] steps"
    return None


def group_name(steps):
    """A wave's group id: its steps as unit_name gives them, one part per milestone ('m1 s4-s5, m2 s1')."""
    parts = []
    for s in steps:
        if parts and parts[-1][0] == s["milestone"]:
            parts[-1][1].append(s["id"])
        else:
            parts.append((s["milestone"], [s["id"]]))
    return ", ".join(unit_name(m, ids) for m, ids in parts)


def waves(text):
    """The grouping and the <= check for `waves`; markers already in the plan are checked, never regrouped."""
    parsed = parse(text)
    markers, tagged = parsed[3], parsed[9]
    out = {"markers_present": bool(markers), "waves": [], "violations": [], "wrote": False}
    if markers:
        out["violations"] = [v for s in tagged for v in [violation(s, s["tier"]) if s["tier"] else
                             f"[{s['tag']}] step {s['id']} (line {s['line']}) comes before any wave marker"] if v]
        return out
    for n, w in enumerate(group_waves(tagged), 1):
        out["waves"].append({"n": n, "tier": w["tier"], "name": group_name(w["steps"]),
                             "steps": [s["id"] for s in w["steps"]],
                             "folded": [s["id"] for s in w["steps"] if s["tag"] != w["tier"]],
                             "line": w["steps"][0]["line"]})
        out["violations"] += [v for s in w["steps"] for v in [violation(s, w["tier"])] if v]
    return out


def write_markers(text, grouped):
    """The plan with a wave marker above each wave's first heading, a blank line before it where there was none."""
    lines = text.split("\n")
    for w in reversed(grouped["waves"]):
        i = w["line"] - 1
        marker = [f"--- WAVE {w['n']} [{w['tier']}] ---"]
        lines[i:i] = ([""] if i and lines[i - 1].strip() else []) + marker
    return "\n".join(lines)


def wave_progress(steps):
    """(waves done, waves total): a wave is done once every step under its marker is."""
    waves = {}
    for s in steps:
        waves[s["wave"]] = waves.get(s["wave"], True) and s["done"]
    return sum(waves.values()), len(waves)


def unit_summary(st, steps):
    """The next unit as Status and group ids name it, or None when the plan is complete."""
    nxt = st["next"]
    if not nxt:
        return None
    u = next((x for x in units_of(steps) if x["label"] == str(nxt["wave"]) and x["milestone"] == nxt["milestone"]), None)
    ids = nxt["steps"] if nxt["kind"] == "wave" or not u else [s["id"] for s in u["steps"]]
    name = unit_name(nxt["milestone"], ids)
    return {"label": nxt["label"], "tier": nxt["tier"], "kind": nxt["kind"], "wave": nxt["wave"], "steps": nxt["steps"],
            "ids": ids, "milestone": nxt["milestone"], "name": f"{nxt['label']} {name}" if nxt["kind"] == "fixup" else name}


def step_spec(lines, line_no):
    """A step's heading and body verbatim: through the line before the next heading of its level or higher, or the next wave marker."""
    level = len(re.match(r"#+", lines[line_no - 1]).group(0))
    out, fence = [lines[line_no - 1]], False
    for line in lines[line_no:]:
        if line.lstrip().startswith("```"):
            fence = not fence
        elif not fence:
            m = re.match(r"(#+)\s", line)
            if (m and len(m.group(1)) <= level) or line.startswith("--- WAVE"):
                break
        out.append(line)
    return "\n".join(out).rstrip()


def md_section(text, title):
    """The body of a '## <title>' section (lowercase title), stripped; empty when absent or only a placeholder."""
    out, on, fence = [], False, False
    for line in text.splitlines():
        if line.lstrip().startswith("```"):
            fence = not fence
        if not fence and line.startswith("## "):
            on = line[3:].strip().lower() == title
            continue
        if on:
            out.append(line)
    body = "\n".join(out).strip()
    return "" if NO_ENTRY_RE.fullmatch(body) else body


def handoff_path(plan):
    return plan.with_name("handoff-" + plan.name[len("plan-"):]) if plan.name.startswith("plan-") else None


def git_out(d, *a):
    r = subprocess.run(["git", "-C", str(d), *a], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else ""


def plan_repo(plan, workdirs):
    """The git repo that holds the plan, or None when it is in none (decision 11): not in a work tree, or ignored by one
    that holds no working directory, as a plain folder of sibling repos nested in another repo keeps its plan in .scratch/."""
    top = git_out(plan.parent, "rev-parse", "--show-toplevel")
    if not top:
        return None
    ignored = subprocess.run(["git", "-C", str(plan.parent), "check-ignore", "-q", str(plan)], capture_output=True).returncode == 0
    return top if not ignored or top in {git_out(d, "rev-parse", "--show-toplevel") for d in workdirs} else None


def session_dir():
    """Claude Code's per-session transcript directory, when the session id is in the environment."""
    sid = os.environ.get("CLAUDE_CODE_SESSION_ID")
    if not sid:
        return None
    config = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")
    found = config / "projects" / re.sub(r"[^A-Za-z0-9]", "-", str(Path.cwd())) / sid
    return str(found) if found.is_dir() else None  # the slug follows the working directory, which may not be the session's


def next_action(plan_path, workdirs=None, canary_done=False):
    """{"state", "action"}: the next action and the exact commands and launch arguments for it (module docstring)."""
    plan = Path(plan_path).resolve()
    text = plan.read_text()
    st = state(text)
    steps = parse(text)[4]
    nxt, stops, k = st["next"], st["stops"], Path(__file__).resolve().parent
    # In no git repo (decision 11) the plan sits in its folder's own .scratch/, which is where its snapshots go too.
    repo = plan_repo(plan, [str(Path(d).resolve()) for d in workdirs or []])
    top = repo or str(plan.parent.parent if plan.parent.name == ".scratch" else plan.parent)
    dirs = [str(Path(d).resolve()) for d in (workdirs or [top])]
    do = "fix_plan" if st["errors"] else "complete" if not nxt else "ask" if stops else "launch"
    reason = {"fix_plan": "; ".join(st["errors"][:3]), "complete": "no unfinished steps",
              "ask": "stops: " + ", ".join(stops), "launch": "no stops" + (", checkpoints: " + ", ".join(st["checkpoints"]) if st["checkpoints"] else "")}[do]
    act = {"do": do, "reason": reason, "parent": PARENTS.get(st["parent"])}
    # A Sonnet parent hands these calls to an Opus subagent (SKILL.md "The parent"); the others come from a unit's result.
    if st["parent"] == "sonnet":
        esc = (["gate 0: " + "; ".join(st["errors"][:3])] if st["errors"] else []) + \
              [f"second CONCERNS on {g} (fix-up {nxt['fix']})" for g in (nxt or {}).get("groups", []) if nxt["fix"] >= 2]
        if esc:
            act["escalate"] = esc
    unit = unit_summary(st, steps)
    if unit:
        act["unit"] = {x: unit[x] for x in ("label", "tier", "kind", "steps", "milestone", "name")}
    if do not in ("ask", "launch"):
        return {"state": st, "action": act}

    phrase = f"wave {unit['label']} [{unit['tier']}] {unit['name']}" if unit["kind"] == "wave" else f"wave {unit['name']} [{unit['tier']}]"
    if do == "ask":
        options = [f"Continue {phrase}", "Stop here"] + [f"Waive: {c['note']}" for c in st["concerns"] if c["wave"] == unit["wave"]]
        act["ask"] = {"status": "BLOCKED at gate " + stops[0].removeprefix("gate-"), "options": options,
                      "gates": [{"gate": g, "fires": GATE_FIRES.get(g)} for g in stops]}

    name, scratch = plan.stem, Path(top) / ".scratch"
    snap = scratch / f"orchestrate-{name}-{unit['label']}-snapshot.json"
    watched = dirs + ([top] if top not in dirs and repo else [])  # an edit in the plan's repo is a scope breach only if it was snapshotted
    command = (f"mkdir -p {shlex.quote(str(scratch))} && python3 {shlex.quote(str(k / 'check_wave.py'))} snapshot "
               f"{' '.join(map(shlex.quote, watched))} > {shlex.quote(str(snap))}")
    act["snapshot"] = {"path": str(snap), "command": command}
    base = None
    if unit["kind"] == "fixup":  # a fix-up's check re-checks what the wave it fixes left behind
        base = scratch / f"orchestrate-{name}-{unit['wave']}-snapshot.json"
        act["snapshot"]["baseline"] = {"path": str(base), "exists": base.exists()}

    lines = text.splitlines()
    specs = {s["id"]: step_spec(lines, s["line"]) for s in steps if s["id"] in unit["ids"]}
    heads = [{"path": d, "branch": git_out(d, "symbolic-ref", "--quiet", "--short", "HEAD"),
              "from": git_out(d, "rev-parse", "--short", "HEAD")} for d in dirs]
    args = {"plugin": k.parent.name.removesuffix("-plan-orchestrate"), "plan": {"name": name, "path": str(plan)},
            "canaryDone": canary_done, "approved": []}
    h = handoff_path(plan)
    htext = h.read_text() if h and h.exists() else ""
    for key, title in (("decisions", "decisions so far"), ("environment", "environment notes")):
        if md_section(htext, title):
            args[key] = md_section(htext, title)
    gid = None
    if len(dirs) == 1 and (unit["kind"] == "wave" or len(nxt["groups"]) == 1):  # one directory, one group: nothing to split
        c = next((c for c in st["concerns"] if c["wave"] == nxt["wave"] and c["group"] in nxt["groups"]), None)
        gid = f"{Path(dirs[0]).name} {unit['name']}" if unit["kind"] == "wave" else c["group"]
        args["groups"] = [{"id": gid, "workdir": dirs[0], "branch": heads[0]["branch"], "steps": unit["ids"],
                           "spec": "\n\n".join(specs[i] for i in unit["ids"] if i in specs), "acceptance": "", "standards": [],
                           "from": heads[0]["from"] if unit["kind"] == "wave" else c["from"]}]
    act["launch"] = {"tool": "Workflow", "name": f"{args['plugin']}:plan-segment", "args": args, "workdirs": heads, "step_specs": specs,
                     "approved_if_answered": [{"gate": g, "wave": unit["wave"]} for g in stops if g not in ("gate-0", "gate-mode")],
                     "parent_adds": ["args.state: the top-level state, verbatim",
                                     "args.approval: the Owner's message verbatim, only in the turn their answer starts",
                                     "groups[].acceptance and standards" + ("" if "groups" in args else ", and the groups themselves: split step_specs by working directory")]}
    sd = session_dir()
    q = shlex.quote
    row = "orchestrator-wave-%s %s" % (unit["wave"], gid or "<group id>")
    cmd = [f"python3 {q(str(k / 'wave_end.py'))} --plan {q(str(plan))} --snapshot {q(str(snap))}" + (f" --baseline {q(str(base))}" if base else "")]
    if sd:  # Claude Code: the workflow run's record lists the groups, and the transcripts feed the tally
        cmd += [f"--run {q(sd + '/workflows/')}<runId>.json", "--review '<JSON per group: {\"id\",\"verdict\",\"note\"}>'",
                f"--session-dir {q(sd)} --parent-window <prevRunId|start>:<runId> --parent-row {q(row)}"]
    else:  # no run record or transcripts (Cursor, or Claude Code with no session id): the groups and token lines are passed by hand
        cmd += ["--group '<JSON per group: {\"id\",\"workdir\",\"steps\",\"from\"}>'", "--review '<JSON per group: {\"id\",\"verdict\",\"note\"}>'",
                "--token-line '<one per token line the subagents and the parent wrote>'"]
    act["after"] = {"command": " ".join(cmd), "placeholders": ["<runId>", "<prevRunId|start>", "the review verdicts"] if sd
                    else ["the group JSON", "the review verdicts", "the token lines"]}
    return {"state": st, "action": act}


def main():
    argv = sys.argv[1:]
    if argv[:1] == ["next"]:
        plan, workdirs, canary, i = None, [], False, 1
        while i < len(argv):
            if argv[i] == "--workdir" and i + 1 < len(argv):
                workdirs.append(argv[i + 1])
                i += 2
            elif argv[i] == "--canary-done":
                canary, i = True, i + 1
            elif plan is None and not argv[i].startswith("--"):
                plan, i = argv[i], i + 1
            else:
                sys.exit(f"unknown or incomplete argument {argv[i]}")
        if plan is None:
            sys.exit("next needs a plan path")
        print(json.dumps(next_action(plan, workdirs, canary), separators=(",", ":")))
        return
    if argv[:1] == ["waves"]:
        rest = [a for a in argv[1:] if a != "--write"]
        if len(rest) != 1 or rest[0].startswith("--"):
            sys.exit("Usage: plan_state.py waves <plan.md> [--write]")
        path = Path(rest[0])
        text = path.read_text()
        out = waves(text)
        if "--write" in argv and not out["markers_present"] and out["waves"] and not out["violations"]:
            path.write_text(write_markers(text, out))
            out["wrote"] = True
        print(json.dumps(out, separators=(",", ":")))
        sys.exit(2 if out["violations"] else 0)
    if len(argv) != 1:
        sys.exit("Usage: plan_state.py <plan.md> | plan_state.py next <plan.md> [--workdir D]... [--canary-done]")
    print(json.dumps(state(Path(argv[0]).read_text()), separators=(",", ":")))


if __name__ == "__main__":
    main()
