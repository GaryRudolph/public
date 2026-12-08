#!/usr/bin/env python3
"""Check that the copies of the orchestrate kit that still exist agree.

- The Claude manifest is named for the org, lists exactly the agent files
  present (plan-worker alone), has no `workflows` field, and its hooks register
  worker_guard.py on PreToolUse Bash as its own fail-open entry (one hook, no
  exit-2 fallback), and once more on PreToolUse with worker_guard.py's
  HOOK_MATCHER (its WRITE_TOOLS on any MCP server), with no entry that names
  a script that is gone.
- MUST_DENY, a literal list kept apart from WRITE_TOOLS (merge, auto-merge,
  push, file writes, PR open and edit, reviews, comments, issue edits,
  workflow runs), is denied by the guard and matched by HOOK_MATCHER and by
  the registered write-tool hook: a tool dropped from WRITE_TOOLS and its
  copies alike still fails.
- plan-worker keeps `model: inherit` and a `tools` allowlist (without one it
  inherits every tool) drawn only from PERMITTED, so a tool added there
  (Workflow, SendMessage, EnterWorktree) fails until this list is reviewed;
  the message also names any MCP tool, wildcard or one of FORBIDDEN: worker_guard.py's WRITE_TOOLS as `mcp__github__<tool>`, Agent
  and Task (a worker's own subagents would run outside the guard), and the
  session, card and scheduled-task tools. No other agent file is left over. A
  worker_guard.py that doesn't import is a failure; the other checks still run.
- Every link in SKILL.md resolves to a file.
- The state, PR-state, queue-kind, header-state and decision-kind vocabularies
  in file.md equal plan_state.py's, each folded step line in file.md's fold
  example is one plan_state.py reads, and the example history's sections are
  its HISTORY_SECTIONS.
- The refusal reasons and risk-floor classes scripts.md lists appear in
  merge_gate.py (and its `--floor` output), and review.md's risk tags equal its
  RISK_TAGS. A missing merge_gate.py, one that doesn't import, and a missing
  review.md are each a failure; the other checks still run.
- No file of the skill outside tests/ carries a model id or a tier-to-model
  table: the model picker in plan-models.md is the one copy.

Skips when the org's plugin has no orchestrate kit (ORG=agerpoint before it's
ported).

Usage: orchestrate_check.py <plugin-root>
"""

import json
import re
import subprocess
import sys
from pathlib import Path

root = Path(sys.argv[1])
org = root.name
kit = root / f"skills/{org}-plan-orchestrate"
if not (kit / "scripts/plan_state.py").exists():
    print(f"orchestrate-check: no Claude kit in {kit}, skipping")
    sys.exit(0)
errors = []
sys.path.insert(0, str(kit / "scripts"))
import plan_state  # noqa: E402


def front(path):
    """The frontmatter as a dict: `key: value` lines, and a `key:` followed by `- item` lines as a list."""
    fields, key = {}, None
    for line in path.read_text().split("---")[1].strip().splitlines():
        if line.lstrip().startswith("- ") and key is not None:
            if not isinstance(fields[key], list):
                fields[key] = []
            fields[key].append(line.lstrip()[2:].strip())
        elif ": " in line or line.endswith(":"):
            key, _, value = line.partition(":")
            fields[key] = value.strip()
    return fields


# The agents: plan-worker alone, on the caller's model.
agents = {p.stem: front(p) for p in sorted((kit / "claude-agents").glob("*.md"))}
if set(agents) != {"plan-worker"}:
    errors.append(f"agent files {sorted(agents)} != ['plan-worker']")
elif agents["plan-worker"].get("model") != "inherit":
    errors.append(f"plan-worker model {agents['plan-worker'].get('model')} != inherit")
# The GitHub write tools are worker_guard.py's WRITE_TOOLS, the one list: the hooks route them to the guard on any
# server (HOOK_MATCHER, checked below), and the agent's tools allowlist may name none of them.
try:
    import worker_guard  # noqa: E402 - scripts/ is on sys.path above
    WRITE_TOOLS, HOOK_MATCHER = tuple(worker_guard.WRITE_TOOLS), worker_guard.HOOK_MATCHER
except Exception as e:  # noqa: BLE001 - report it, run the rest
    WRITE_TOOLS, HOOK_MATCHER = (), None
    errors.append(f"worker_guard.py does not import: {type(e).__name__}: {str(e)[:200]}")
# The write tools that must stay denied, named here and not read from WRITE_TOOLS: the checks below derive from that
# list, so dropping a tool from it (and from the matcher alike) would otherwise pass. The guard and the hook's matcher
# must each name every one.
MUST_DENY = (
    "merge_pull_request", "enable_pr_auto_merge", "disable_pr_auto_merge", "push_files", "create_or_update_file",
    "create_pull_request", "update_pull_request", "pull_request_review_write", "add_issue_comment", "issue_write",
    "actions_run_trigger",
)
for t in MUST_DENY if HOOK_MATCHER is not None else ():
    call = {"agent_type": f"{org}:plan-worker", "tool_name": f"mcp__github__{t}", "tool_input": {}}
    if t not in WRITE_TOOLS or not worker_guard.deny_reason(call):
        errors.append(f"worker_guard.py does not deny mcp__github__{t}, which must stay denied (MUST_DENY)")
    if not re.fullmatch(HOOK_MATCHER, f"mcp__github__{t}"):
        errors.append(f"worker_guard.HOOK_MATCHER does not match mcp__github__{t}, which must stay denied (MUST_DENY)")
# The only tools a worker may be given: it edits, runs checks and commits in its worktree, and loads standards.
PERMITTED = {"Bash", "Read", "Edit", "Write", "Glob", "Grep", "Skill", "NotebookEdit"}
# tools is a comma-separated string or a YAML list; tool_names() reads both.
FORBIDDEN = [f"mcp__github__{t}" for t in dict.fromkeys(MUST_DENY + WRITE_TOOLS)] + [
    "Agent", "Task",
    "mcp__claude-code-remote__create_session", "mcp__claude-code-remote__archive_session",
    "mcp__claude-code-remote__unarchive_session", "mcp__claude-code-remote__interrupt_session",
    "mcp__claude-code-remote__send_message", "mcp__claude-code-remote__switch_environment",
    "mcp__claude-code-remote__request_computer_folder",
    "mcp__claude-code-remote__add_repo", "mcp__claude-code-remote__subscribe_pr_activity",
    "mcp__claude-code-remote__unsubscribe_pr_activity",
    "mcp__claude-code-remote__watch_url", "mcp__claude-code-remote__unwatch_url",
    "mcp__claude-code-remote__create_environment",
    "mcp__claude-code-remote__update_environment",
    "mcp__ccd_session__spawn_task",
    "mcp__claude-code-remote__send_later", "mcp__claude-code-remote__create_trigger",
    "mcp__claude-code-remote__update_trigger", "mcp__claude-code-remote__delete_trigger",
    "mcp__claude-code-remote__fire_trigger", "CronCreate", "CronDelete", "ScheduleWakeup",
]


def tool_names(value):
    """The names in a tools value: a comma-separated string, or a list (a YAML list or a flow list), or None
    when it is neither."""
    if isinstance(value, str):
        value = value.strip()
        if value.startswith("[") and value.endswith("]"):
            value = value[1:-1]
        value = value.split(",")
    if not isinstance(value, (list, tuple)):
        return None
    return {str(t).strip().strip("'\"") for t in value if str(t).strip()}


if "plan-worker" in agents:
    allowed = tool_names(agents["plan-worker"].get("tools", ""))
    if allowed is None:
        errors.append(f"plan-worker tools is a {type(agents['plan-worker'].get('tools')).__name__}, "
                      "not a comma-separated string or a list")
    elif not allowed:
        errors.append("plan-worker has no tools allowlist; without one it inherits every tool")
    else:
        bad = sorted(t for t in allowed if t not in PERMITTED or t in FORBIDDEN or t.startswith("mcp__") or "*" in t)
        if bad:
            errors.append(f"plan-worker tools allows {bad}")
if (kit / "claude-workflows").exists():
    errors.append("claude-workflows/ is gone from the design and must not come back")

# The manifest and its hooks.
manifest = json.loads((root / ".claude-plugin/plugin.json").read_text())
if manifest.get("name") != org:
    errors.append(f"manifest name {manifest.get('name')} != plugin folder {org}; agentType namespaces would break")
if {Path(p).stem for p in manifest.get("agents", [])} != set(agents):
    errors.append(f"manifest agents {manifest.get('agents')} != files {sorted(agents)}")
for p in manifest.get("agents", []):
    if not (root / p).exists():
        errors.append(f"manifest agent {p} does not exist")
if "workflows" in manifest:
    errors.append("manifest has a workflows field; the workflow is deleted")
hooks = manifest.get("hooks")
hooks = [hooks] if isinstance(hooks, str) else hooks or []
entries = [(event, e) for h in hooks if isinstance(h, str) and (root / h).exists()
           for event, es in json.loads((root / h).read_text()).get("hooks", {}).items() for e in es]
ours = f"skills/{org}-plan-orchestrate/scripts/"
guard = [e for ev, e in entries if ev == "PreToolUse" and e.get("matcher") == "Bash"
         and any("worker_guard.py" in c.get("command", "") and ours in c.get("command", "") for c in e.get("hooks", []))]
if len(guard) != 1:
    errors.append(f"manifest hooks register worker_guard.py on PreToolUse Bash {len(guard)} times under {ours}, not once")
elif len(guard[0]["hooks"]) != 1 or "exit 2" in guard[0]["hooks"][0].get("command", ""):
    errors.append("worker_guard.py is its own PreToolUse entry, one hook, and fails open: no exit-2 fallback")
# ... and on the GitHub write tools of any MCP server, with the matcher worker_guard.py derives from WRITE_TOOLS.
tools_guard = [e for ev, e in entries if ev == "PreToolUse" and e.get("matcher") != "Bash"
               and any("worker_guard.py" in c.get("command", "") and ours in c.get("command", "") for c in e.get("hooks", []))]
if HOOK_MATCHER is not None:
    if len(tools_guard) != 1 or tools_guard[0].get("matcher") != HOOK_MATCHER:
        errors.append(f"manifest hooks must register worker_guard.py on PreToolUse once with the matcher {HOOK_MATCHER} "
                      f"(worker_guard.HOOK_MATCHER); found {[e.get('matcher') for e in tools_guard]}")
    elif len(tools_guard[0]["hooks"]) != 1 or "exit 2" in tools_guard[0]["hooks"][0].get("command", ""):
        errors.append("worker_guard.py's write-tool entry is one hook, and fails open: no exit-2 fallback")
for e in tools_guard:  # the registered matcher itself, whatever HOOK_MATCHER says
    for t in MUST_DENY:
        if not re.fullmatch(e.get("matcher") or "", f"mcp__github__{t}"):
            errors.append(f"the write-tool hook's matcher does not match mcp__github__{t}, which must stay denied (MUST_DENY)")
for ev, e in entries:
    for c in e.get("hooks", []):
        for name in re.findall(re.escape(ours) + r"([\w.-]+)", c.get("command", "")):
            if not (kit / "scripts" / name).exists():
                errors.append(f"a {ev} hook names {ours}{name}, which does not exist")

# SKILL.md: every link resolves.
skill = kit / "SKILL.md"
for target in re.findall(r"\]\(([^)#\s]+)(?:#[^)]*)?\)", skill.read_text()):
    if not target.startswith(("http:", "https:", "mailto:")) and not (skill.parent / target).exists():
        errors.append(f"SKILL.md links to {target}, which does not exist")


# file.md's vocabularies equal plan_state.py's.
def section(text, heading):
    m = re.search(r"^#+ " + re.escape(heading) + r"\n(.*?)(?=^#+ |\Z)", text, re.M | re.S)
    return m.group(1) if m else ""


def first_cells(body):
    return tuple(re.findall(r"^\| `([^`|]+)` \|", body, re.M))


filemd = (kit / "file.md").read_text()
header_states = tuple(re.findall(r"`(\w[\w-]*)`", (re.search(r"`Status:` opens with the state \(([^)]*)\)", filemd) or [0, ""])[1]))
pr_text = (re.search(r"`State` is (.*?),\s+then a comma", section(filemd, "`## PRs`"), re.S) or [0, ""])[1]
pr_states = tuple(re.findall(r"`([^`]+)`", pr_text))
decision_kinds = tuple(re.findall(r"\bA `([\w-]+)` entry", section(filemd, "`## Decision log`")))
for what, theirs, ours_ in (
        ("header state", header_states, plan_state.HEADER_STATES),
        ("step state", first_cells(section(filemd, "Steps")), plan_state.STEP_STATES),
        ("PR state", pr_states, plan_state.PR_STATES),
        ("decision kind", decision_kinds, plan_state.DECISION_KINDS),
        ("queue kind", first_cells(section(filemd, "`## Check-in queue`")), plan_state.QUEUE_KINDS)):
    if tuple(theirs) != tuple(ours_):
        errors.append(f"file.md {what}s {tuple(theirs)} != plan_state.py's {tuple(ours_)}")

# file.md's fold example: each one-line step is a folded `done` step to plan_state.py, and the history's sections
# are the ones it reads.
fold = section(filemd, "Folding a finished milestone")
folded_lines = re.findall(r"^    ([-*] ✅ .*)$", fold, re.M)
if not folded_lines:
    errors.append("file.md \"Folding a finished milestone\" has no folded step line example")
for line in folded_lines:
    m = plan_state.FOLDED_STEP.match(line)
    if not m or not plan_state.COMMIT.search(m.group(3)) or not re.search(r"\bPR\s+\d+", m.group(3)):
        errors.append(f"file.md's folded step example `{line[:60]}` is not one plan_state.py reads (id, tier, commit, PR)")
history_sections = tuple(re.findall(r"^    ## (.+)$", fold, re.M))
if history_sections != plan_state.HISTORY_SECTIONS:
    errors.append(f"file.md history sections {history_sections} != plan_state.py's {plan_state.HISTORY_SECTIONS}")

# scripts.md's merge gate reasons and floor classes appear in merge_gate.py.
gate = kit / "scripts/merge_gate.py"
if not gate.exists():
    errors.append(f"{gate.relative_to(kit)} is missing: the merge gate is not optional")
else:
    scripts_md = (kit / "scripts.md").read_text()
    reasons = first_cells(section(scripts_md, "The merge gate").split("**The deploy declaration.**")[0].split("**Refusals.**")[-1])
    classes = first_cells(section(scripts_md, "The merge gate").split("**The risk floor.**")[-1])
    source = gate.read_text()
    for r in reasons:
        if f'"{r}"' not in source and f"'{r}'" not in source:
            errors.append(f"scripts.md lists the refusal reason {r}, which merge_gate.py never names")
    floor = subprocess.run([sys.executable, "-I", str(gate), "--floor"], capture_output=True, text=True)
    if floor.returncode != 0:
        errors.append(f"merge_gate.py --floor exits {floor.returncode}: {floor.stderr.strip()[:200]}")
    for c in classes:
        if not re.search(r"\b" + re.escape(c) + r"\b", floor.stdout):
            errors.append(f"scripts.md lists the floor class {c}, which merge_gate.py --floor does not print")
    if not reasons or not classes:
        errors.append("scripts.md's refusal or risk floor tables could not be read")
    # the gate's risk tags are review.md's "Risk tags" table, row for row
    try:
        import merge_gate  # noqa: E402 - scripts/ is on sys.path above
    except Exception as e:  # noqa: BLE001 - a syntax error or the import-time LIFTED check: report it, run the rest
        merge_gate = None
        errors.append(f"merge_gate.py does not import: {type(e).__name__}: {str(e)[:200]}")
    review = root / f"skills/{org}-standards/standards/review.md"
    if not review.exists():
        errors.append(f"{review.relative_to(root)} is missing: merge_gate.py's RISK_TAGS have no table to match")
    elif merge_gate is not None:
        ours_tags = tuple(f"[{t}]" for t in merge_gate.RISK_TAGS)
        theirs_tags = first_cells(section(review.read_text(), "Risk tags"))
        if theirs_tags != ours_tags:
            errors.append(f"review.md's risk tags {theirs_tags} != merge_gate.py's RISK_TAGS {ours_tags}")

# No model ids and no tier-to-model table outside the tests.
MODEL_ID = re.compile(r"\bclaude-(?:fable|opus|sonnet|haiku)-\d|\b(?:gpt|grok|gemini|muse)-[\w.]*\d")
TIER_ROW = re.compile(r"^\|.*\[(?:xdeep|deep|exec|fast)\].*\b(?:Fable|Opus|Sonnet|Haiku)\b|^\|.*\b(?:Fable|Opus|Sonnet|Haiku)\b.*\[(?:xdeep|deep|exec|fast)\]", re.M)
for path in sorted(kit.rglob("*")):
    if not path.is_file() or "tests" in path.relative_to(kit).parts or "__pycache__" in path.parts or path.suffix not in (".md", ".py", ".json", ".sh", ".js"):
        continue
    text = path.read_text()
    rel = path.relative_to(kit)
    if MODEL_ID.search(text):
        errors.append(f"{rel} carries a model id: plan-models.md's picker is the one copy")
    if TIER_ROW.search(text):
        errors.append(f"{rel} carries a tier-to-model table row: plan-models.md's picker is the one copy")

for e in errors:
    print(f"FAIL: {e}", file=sys.stderr)
print("orchestrate-check: the kit's copies agree" if not errors else "")
sys.exit(1 if errors else 0)
