#!/usr/bin/env python3
"""Check that the copies of the Claude Code tier routing agree: the Claude
Code row of plan-execution.md's model picker, the ROUTE table in
plan-segment.js, the worker and reviewer columns of SKILL.md's "Tiers and
models" table (the reviewer column against plan-segment.js's REVIEWER
table), and the agent frontmatter; that the parent's copies agree (SKILL.md
"The parent" and plan-execution.md's active Kickoff variant on the picker's
[exec] row, its escalations on the [deep] row, plan_state.py's PARENTS on
both); that reviewers are read-only;
and that the Claude manifest is named for the org and lists exactly the
agent files, the workflows folder, the gate hook on Workflow, and the
reviewer and worker guards on Bash, each its own entry with no exit-2
fallback. Skips when the org's plugin has no orchestrate kit (ORG=agerpoint
before it's ported).

Usage: orchestrate_check.py <plugin-root>
"""

import json
import re
import sys
from pathlib import Path

root = Path(sys.argv[1])
org = root.name
kit = root / f"skills/{org}-plan-orchestrate"
wf = kit / "claude-workflows/plan-segment.js"
if not wf.exists():
    print(f"orchestrate-check: no Claude kit in {kit}, skipping")
    sys.exit(0)
errors = []

row = next(l for l in (root / f"skills/{org}-standards/standards/plan-execution.md").read_text().splitlines()
           if l.startswith("| Claude Code |"))
cells = [c.strip() for c in row.strip("|").split("|")][1:5]
picked = {}
for tier, cell in zip(("xdeep", "deep", "exec", "fast"), cells):
    m = re.search(r"`/model (\w+)` \((\w+)", cell)  # the first word in the parentheses is the default effort
    picked[tier] = (m.group(1), None if m.group(2) == "none" else m.group(2))

src = wf.read_text()


def table(name):
    """One routing table of plan-segment.js, by its const name: tier -> (model, effort)."""
    block = re.search(r"^const " + name + r" = \{\n(.*?)^\}", src, re.M | re.S)
    if not block:
        errors.append(f"plan-segment.js has no {name} table")
        return {}
    return {m.group(1): (m.group(2), m.group(3)) for m in
            re.finditer(r"^\s+(\w+): \{ model: '(\w+)'(?:, effort: '(\w+)')? \},?$", block.group(1), re.M)}


route, reviewer = table("ROUTE"), table("REVIEWER")
if route != picked:
    errors.append(f"plan-segment.js ROUTE {route} != picker {picked}")

# SKILL.md "Tiers and models": the worker column is ROUTE and the reviewer column is REVIEWER, tier by tier.
skill_rows = {}
for line in (kit / "SKILL.md").read_text().splitlines():
    m = re.match(r"^\| (?:`\[(\w+)\]`|(Check-only) fix-up\b[^|]*) \|([^|]*)\|([^|]*)\|$", line)
    if m:
        cells = []
        for cell in (m.group(3), m.group(4)):
            mm = re.search(r"\b(Opus|Sonnet|Haiku|Fable) (\w+)\b", cell)
            cells.append((mm.group(1).lower(), mm.group(2)) if mm else None)
        skill_rows[(m.group(1) or m.group(2)).lower()] = tuple(cells)
for tier in ("xdeep", "deep", "exec", "fast"):
    row = skill_rows.get(tier)
    if not row:
        errors.append(f"SKILL.md \"Tiers and models\" has no [{tier}] row")
        continue
    if row[0] != route.get(tier):
        errors.append(f"SKILL.md [{tier}] worker {row[0]} != plan-segment.js ROUTE {route.get(tier)}")
    if row[1] != reviewer.get(tier):
        errors.append(f"SKILL.md [{tier}] reviewer {row[1]} != plan-segment.js REVIEWER {reviewer.get(tier)}")
if skill_rows.get("check-only") != (route.get("fast"), reviewer.get("fast")):
    errors.append(f"SKILL.md check-only fix-up row {skill_rows.get('check-only')} != the [fast] routing {(route.get('fast'), reviewer.get('fast'))}")

# The parent: Sonnet high by default (the picker's [exec] row), Opus high escalations and parent opus (the [deep] row).
skill = (kit / "SKILL.md").read_text()
sec = re.search(r"^## The parent\n(.*?)^## ", skill, re.M | re.S)
sec = sec.group(1) if sec else ""
m = re.search(r"`/model (\w+)` at `/effort\s+(\w+)`", sec)
if not m or (m.group(1), m.group(2)) != picked["exec"]:
    errors.append(f"SKILL.md \"The parent\" default {m and m.groups()} != the picker's [exec] row {picked['exec']}")
m = re.search(r"`model: (\w+)`, `effort: (\w+)`", sec)
if not m or (m.group(1), m.group(2)) != picked["deep"]:
    errors.append(f"SKILL.md \"The parent\" escalation {m and m.groups()} != the picker's [deep] row {picked['deep']}")
pe = (root / f"skills/{org}-standards/standards/plan-execution.md").read_text()
m = re.search(r"^Active variant .*?^\s+Claude Code:\s+/model (\w+)\s+\(/effort (\w+)\)", pe, re.M | re.S)
if not m or (m.group(1), m.group(2)) != picked["exec"]:
    errors.append(f"plan-execution.md active Kickoff variant {m and m.groups()} != the picker's [exec] row {picked['exec']}")
parents = {n: (a, e) for n, a, e in re.findall(r'"(\w+)": \{"model": "[\w-]+", "alias": "(\w+)", "effort": "(\w+)"\}',
                                              (kit / "scripts/plan_state.py").read_text())}
if parents != {"sonnet": picked["exec"], "opus": picked["deep"]}:
    errors.append(f"plan_state.py PARENTS {parents} != sonnet {picked['exec']}, opus {picked['deep']}")


def front(path):
    block = path.read_text().split("---")[1]
    return dict(l.split(": ", 1) for l in block.strip().splitlines())


agents = {p.stem: front(p) for p in sorted((kit / "claude-agents").glob("*.md"))}
want = {"plan-worker": ("inherit", None), "plan-reviewer": picked["deep"]}
for name, (model, effort) in want.items():
    a = agents.get(name)
    if not a:
        errors.append(f"missing agent {name}")
        continue
    if (a.get("model"), a.get("effort")) != (model, effort):
        errors.append(f"{name}: frontmatter {a.get('model')}/{a.get('effort')}, expected {model}/{effort}")
    if "reviewer" in name and {t.strip() for t in a.get("tools", "Edit").split(",")} - {"Read", "Grep", "Glob", "Bash"}:
        errors.append(f"{name}: tools must be read-only (Read, Grep, Glob, Bash)")
for n in (":plan-worker", ":plan-reviewer"):
    if n not in src:
        errors.append(f"plan-segment.js never builds an agentType with {n}")
extra = set(agents) - set(want)
if extra:
    errors.append(f"unexpected agent files {sorted(extra)}")

manifest = json.loads((root / ".claude-plugin/plugin.json").read_text())
if manifest.get("name") != org:
    errors.append(f"manifest name {manifest.get('name')} != plugin folder {org}; agentType namespaces would break")
if {Path(p).stem for p in manifest.get("agents", [])} != set(agents):
    errors.append(f"manifest agents {manifest.get('agents')} != files {sorted(agents)}")
if not (root / manifest.get("workflows", "missing")).joinpath("plan-segment.js").exists():
    errors.append("manifest workflows does not point at the folder with plan-segment.js")
hooks = manifest.get("hooks")
hooks = [hooks] if isinstance(hooks, str) else hooks or []
entries = [e for h in hooks if isinstance(h, str) and (root / h).exists()
           for e in json.loads((root / h).read_text()).get("hooks", {}).get("PreToolUse", [])]
for matcher, script in (("Workflow", "orchestrate_gate.py"), ("Bash", "reviewer_guard.py"), ("Bash", "worker_guard.py")):
    if not any(e.get("matcher") == matcher and any(script in c.get("command", "") and f"skills/{org}-plan-orchestrate/" in c.get("command", "")
                                                   for c in e.get("hooks", [])) for e in entries):
        errors.append(f"manifest hooks do not register {script} on PreToolUse {matcher} under skills/{org}-plan-orchestrate/")
guards = [e for e in entries if e.get("matcher") == "Bash" and any("_guard.py" in c.get("command", "") for c in e.get("hooks", []))]
if any(len(e.get("hooks", [])) != 1 for e in guards):
    errors.append("each Bash guard is its own PreToolUse entry, one hook per entry")
if any("exit 2" in c.get("command", "") for e in guards for c in e.get("hooks", [])):
    errors.append("the Bash guards fail open: their hook commands have no exit-2 fallback")

for e in errors:
    print(f"FAIL: {e}", file=sys.stderr)
print("orchestrate-check: tier routing agrees" if not errors else "")
sys.exit(1 if errors else 0)
