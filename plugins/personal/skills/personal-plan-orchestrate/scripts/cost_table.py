#!/usr/bin/env python3
"""Print a plan's expected Cost table from plan-cost.md's own tables.

    cost_table.py <plan.md> --driver orchestrate|model-tiers [--harness H]
        [--parent sonnet|opus] [--size <step id>=small|large]... [--audit <step id>]...
        [--reviews <wave label>=<n>]... [--waits N] [--workstation] [--table plan-cost.md] [--json]

The waves are the plan's wave markers (write them first: plan_state.py waves
--write). Each step is priced at plan-cost.md's "Expected cost" anchor row for
the model that runs its wave's execution tier in the harness (plan-models.md's
Model picker, mirrored in HARNESS_ROWS below), times its size factor, so a
folded [fast] step takes the [exec] row. Then each wave adds its review at the
standard's factor of a medium step on the reviewer's row (orchestrate: one per
working directory, --reviews; on Grok Build Desktop a review is inline, so
the orchestrator row carries it, except an [xdeep] wave's review subagent).

Below the waves: the passive driver's `kickoff` row (the orchestrator table's
Kickoff part at Opus high), or orchestrate's `orchestrator` row (Kickoff, the
start-up after a new-chat handoff with --workstation, each wave's share growing
by wave, and --waits gate waits, at the parent's column) and, under a Sonnet
parent, an `escalations` row with expected `—`. A fix-up wave's row has `—`.

The numbers live only in plan-cost.md: this reads them at run time. What it
takes as input is the judgment: each step's size (default medium), which
[xdeep] steps are audit-shaped, how many working directories each wave's
review covers and how many gate waits the proposed mode makes. Exit 1 when the
standard's tables can't be read or the harness has no row for a wave's tier.
"""

import argparse
import importlib.util
import json
import re
import sys
from pathlib import Path

_SKILL = Path(__file__).resolve().parents[1]
ORG = _SKILL.name.removesuffix("-plan-orchestrate")
DEFAULT_TABLE = _SKILL.parent / f"{ORG}-standards/standards/plan-cost.md"
ACCURACY = "Expected values are estimates, good to about 2-3× per wave."

# plan-models.md "Model picker": the anchor row (plan-cost.md "Expected cost", first column) per harness and tier.
HARNESS_ROWS = {
    "claude-code": {"xdeep": "Fable 5.2 (xhigh)", "deep": "Opus 5.5 (high)", "exec": "Sonnet 5.5 (high)",
                    "fast": "Haiku 5.5 (medium)"},
    "grok-build-desktop": {"xdeep": "Fable 5.2 (xhigh)", "deep": "Opus 5.5 (high)",
                           "exec": "Grok 4.7 (high), Grok Build Desktop", "fast": "Haiku 5.5 (medium)"},
    "codex": {"deep": "GPT-6.2 Sol (max)", "exec": "GPT-6.2 Sol (medium)", "fast": "GPT-6 Luna (low)"},
    "antigravity": {"xdeep": "Gemini 4 Neon (xhigh)", "deep": "Gemini 4 Neon (medium)",
                    "exec": "Gemini 4 Hydrogen (medium)", "fast": "Gemini 4 Hydrogen (low)"},
    "muse": {"deep": "Muse Wonder 1.0 (xhigh)", "exec": "Muse Spark 1.3 (max)", "fast": "Muse Ember 1.0 (low)"},
    "grok": {"deep": "Grok 4.7 (xhigh)", "exec": "Grok 4.6 (xhigh), `grok`", "fast": "Grok 4.6 (low), `grok`"},
}
HARNESS_NAMES = {"claude-code": "Claude Code", "grok-build-desktop": "Grok Build Desktop", "codex": "Codex",
                 "antigravity": "Antigravity CLI", "muse": "Muse Code", "grok": "`grok`"}
AUDIT_ROW = "Opus 5.5 (xhigh) + ultracode"  # an audit-shaped [xdeep] step on Claude Code
# plan-cost.md "Review beat": on Claude Code and Grok Build Desktop the reviewer is one row up, capped at Opus.
CLAUDE_REVIEW = {"fast": "Sonnet 5.5 (high)", "exec": "Opus 5.5 (high)", "deep": "Opus 5.5 (high)",
                 "xdeep": "Opus 5.5 (xhigh)"}
# Elsewhere it is that harness's own row: [deep] after [exec] or [deep], [exec] after [fast], [xdeep] after [xdeep].
OTHER_REVIEW = {"fast": "exec", "exec": "deep", "deep": "deep", "xdeep": "xdeep"}
NUM = r"(\d+(?:\.\d+)?)"


class Unreadable(Exception):
    pass


def cells(line):
    return [c.strip() for c in line.strip().strip("|").split("|")]


def amount(text, unit=""):
    """The first number in a cell like '~2.6M' or '~$0.05' (unit 'M' or '$'), as a float."""
    m = re.search((re.escape(unit) if unit == "$" else "") + NUM + (unit if unit == "M" else ""), text)
    if not m:
        raise Unreadable(f"no {unit or 'number'} in {text!r}")
    return float(m.group(1))


def figures(text, unit):
    """Every '<n>M' or '$<n>' in a cell, in order: '$0.48, plus $0.06 per earlier wave' is [0.48, 0.06]."""
    return [float(x) for x in re.findall((r"\$" if unit == "$" else "") + NUM + ("M" if unit == "M" else ""), text)]


def table_after(lines, header_start):
    """The data rows of the first markdown table whose header row starts with header_start."""
    for i, line in enumerate(lines):
        if line.startswith(header_start):
            rows = []
            for row in lines[i + 2:]:
                if not row.startswith("|"):
                    break
                rows.append(cells(row))
            return rows
    raise Unreadable(f"no table starting {header_start!r}")


def load(path):
    """plan-cost.md's anchors, size factors, review factor and orchestrator parts."""
    text = Path(path).read_text()
    lines = text.splitlines()
    anchors = {r[0]: {"tokens": amount(r[2], "M"), "dollars": amount(r[3], "$")}
               for r in table_after(lines, "| Model (effort) |")}
    sizes = {r[0].split()[0]: amount(r[1]) for r in table_after(lines, "| Size | Factor |")}
    review = re.search(NUM + r"× a medium step at the reviewer's model", text)
    if not review:
        raise Unreadable("no review factor ('<n>× a medium step at the reviewer's model')")
    parts = {}
    for r in table_after(lines, "| Part |"):
        key = {"Each gate": "gate", "Each wave": "wave"}.get(" ".join(r[0].replace(":", "").split()[:2]), r[0].split()[0].rstrip(":").lower())
        tok, son, opu = figures(r[1], "M"), figures(r[2], "$"), figures(r[3], "$")
        if not (tok and son and opu):
            raise Unreadable(f"orchestrator part {r[0][:30]!r} has no figures")
        parts[key] = {"tokens": tok, "sonnet": son, "opus": opu}
    for k in ("kickoff", "start-up", "wave", "gate"):
        if k not in parts:
            raise Unreadable(f"orchestrator table has no {k} part")
    return {"anchors": anchors, "sizes": sizes, "review": float(review.group(1)), "parts": parts}


def load_plan_state():
    path = Path(__file__).resolve().with_name("plan_state.py")
    spec = importlib.util.spec_from_file_location("plan_state", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def plan_waves(text):
    """[(label, tier, name, [step ids], is_fixup)] in plan order, from the wave markers."""
    ps = load_plan_state()
    steps = ps.parse(text)[4]
    out = []
    for s in steps:
        if out and out[-1][0] == s["label"]:
            out[-1][3].append(s)
        else:
            out.append((s["label"], s["tier"], None, [s], "-fix" in s["label"]))
    return [(label, tier, ps.group_name(ss), [s["id"] for s in ss], fix) for label, tier, _, ss, fix in out]


def row_for(data, harness, tier):
    name = HARNESS_ROWS[harness].get(tier)
    if not name:
        raise Unreadable(f"{HARNESS_NAMES[harness]} has no [{tier}] row (Model picker: switch harness)")
    if name not in data["anchors"]:
        raise Unreadable(f"plan-cost.md has no anchor row {name!r}")
    return data["anchors"][name]


def review_row(data, harness, tier):
    if harness in ("claude-code", "grok-build-desktop"):
        return data["anchors"][CLAUDE_REVIEW[tier]]
    return row_for(data, harness, OTHER_REVIEW[tier])


def build(text, data, a):
    sizes = dict(kv.split("=", 1) for kv in a.size or [])
    reviews = {k: int(v) for k, v in (kv.split("=", 1) for kv in a.reviews or [])}
    audit = set(a.audit or [])
    waves = plan_waves(text)
    if not any(not fix for *_, fix in waves):
        raise Unreadable("no wave markers in the plan: run plan_state.py waves --write first")
    known_ids = {sid for *_, ids, _ in waves for sid in ids}
    unknown = sorted((set(sizes) | audit) - known_ids) + sorted(set(reviews) - {w[0] for w in waves})
    if unknown:
        raise Unreadable(f"no step or wave {', '.join(unknown)} in the plan (steps: {', '.join(sorted(known_ids))})")
    rows, planned = [], 0
    for label, tier, name, ids, fix in waves:
        row = {"row": f"{label} [{tier}] {name}", "tokens": None, "dollars": None}
        if not fix:
            planned += 1
            tok = dol = 0.0
            for sid in ids:
                size = sizes.get(sid, "medium")
                if size not in data["sizes"]:
                    raise Unreadable(f"size {size!r} for {sid}: plan-cost.md's sizes are {', '.join(data['sizes'])}")
                on_audit = sid in audit and a.harness == "claude-code"
                anchor = data["anchors"][AUDIT_ROW] if on_audit else row_for(data, a.harness, tier)
                tok += anchor["tokens"] * data["sizes"][size]
                dol += anchor["dollars"] * data["sizes"][size]
            inline = a.driver == "orchestrate" and a.harness == "grok-build-desktop" and tier != "xdeep"
            n = 0 if inline else reviews.get(label, 1) if a.driver == "orchestrate" else 1
            rv = review_row(data, a.harness, tier)
            row.update(tokens=tok + n * data["review"] * rv["tokens"], dollars=dol + n * data["review"] * rv["dollars"])
        rows.append(row)
    p = data["parts"]
    if a.driver == "model-tiers":
        rows.append({"row": "kickoff", "tokens": p["kickoff"]["tokens"][0], "dollars": p["kickoff"]["opus"][0]})
    else:
        col = a.parent
        tok = p["kickoff"]["tokens"][0]
        dol = p["kickoff"][col][0]
        if a.workstation:
            tok, dol = tok + p["start-up"]["tokens"][0], dol + p["start-up"][col][0]
        w_tok, w_dol = p["wave"]["tokens"], p["wave"][col]
        for i in range(planned):
            tok += w_tok[0] + i * (w_tok[1] if len(w_tok) > 1 else 0)
            dol += w_dol[0] + i * (w_dol[1] if len(w_dol) > 1 else 0)
        tok += a.waits * p["gate"]["tokens"][0]
        dol += a.waits * p["gate"][col][0]
        rows.append({"row": "orchestrator", "tokens": tok, "dollars": dol})
        if a.parent == "sonnet":
            rows.append({"row": "escalations", "tokens": None, "dollars": None})
    priced = [r for r in rows if r["tokens"] is not None]
    total = {"row": "**Total**", "tokens": sum(r["tokens"] for r in priced), "dollars": sum(r["dollars"] for r in priced)}
    return rows + [total]


def fmt_tokens(m):
    return "—" if m is None else f"~{m:.0f}M" if m >= 10 else f"~{m:.1f}M"


def fmt_dollars(d):
    return "—" if d is None else f"~${d:.0f}" if d >= 10 else f"~${d:.1f}" if d >= 1 else f"~${d:.2f}"


def markdown(rows, harness):
    out = [f"**Cost (API-equiv, {HARNESS_NAMES[harness]} models)**", "",
           "| wave | expected tokens | expected $ |", "|---|---|---|"]
    out += [f"| {r['row']} | {fmt_tokens(r['tokens'])} | {fmt_dollars(r['dollars'])} |" for r in rows]
    return "\n".join(out + ["", ACCURACY])


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("plan")
    p.add_argument("--driver", required=True, choices=["orchestrate", "model-tiers"])
    p.add_argument("--harness", default="claude-code", choices=sorted(HARNESS_ROWS))
    p.add_argument("--parent", default="sonnet", choices=["sonnet", "opus"])
    p.add_argument("--size", action="append", metavar="ID=small|large")
    p.add_argument("--audit", action="append", metavar="ID")
    p.add_argument("--reviews", action="append", metavar="LABEL=N")
    p.add_argument("--waits", type=int, default=0)
    p.add_argument("--workstation", action="store_true")
    p.add_argument("--table", default=str(DEFAULT_TABLE))
    p.add_argument("--json", action="store_true")
    a = p.parse_args()
    try:
        rows = build(Path(a.plan).read_text(), load(a.table), a)
    except (Unreadable, OSError, ValueError, KeyError) as e:
        print(f"cost_table: {e}", file=sys.stderr)
        return 1
    print(json.dumps(rows, indent=2) if a.json else markdown(rows, a.harness))
    return 0


if __name__ == "__main__":
    sys.exit(main())
