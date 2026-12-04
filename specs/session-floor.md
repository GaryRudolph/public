# The new-session floor

What a fresh Claude Code cloud session holds before its first answer, and what could wait until a task needs it. This is a measurement and a proposal: it changes no rule. The Owner decides each move under [Proposal](#proposal).

## Summary

A new cloud session's first call is about 120k tokens. About half of it is the tool schemas, cached across sessions and cheap to read. The other half, about 59k tokens, is written fresh for each session at the 1-hour cache-write rate. That half holds everything this repo and the Owner's account control: core.md (about 17k tokens), the deferred tool names of the claude.ai connectors (about 12k), the skills list (about 12k) and the MCP server instructions (about 4k).

The biggest cut touches no rule. Three connectors that coding sessions never call (Roboflow, Intuit QuickBooks, Resend) are 81% of the deferred tool names, and with their server instructions they come to about 11k tokens. Slimming core.md, by turning bullets whose rule already lives in a skill or standards file into one-line triggers, saves about 6k more. Together with the smaller moves, the floor drops from about 120k to about 100k tokens. That's about $0.17 off every Opus cold start, and the room under plan-execution.md's 150k handover point grows from about 30k to about 50k.

## Why it matters

`session-queuing.md` finding 6 measured the floor at 100k to 136k tokens. Every card, child session and resume pays it, and session-handover.md "Session lifetime and context" relies on a fresh session being cheap compared with a large one waking up. Its handover point is about 150k tokens. With a 120k floor, a session gets only about 30k tokens of real work before the rule tells it to save and hand over at the next long wait.

## Method

The session that wrote this spec read its own transcript (`~/.claude/projects/<slug>/<session-id>.jsonl`, the source plan-tokens.md "Token accounting" names) on 2026-12-03:

- **Real usage:** the first assistant line's `message.usage`.
- **Parts:** the attachments logged before that line. These are the SessionStart hook output, the skills list, the deferred tool names, the MCP server instructions, CLAUDE.md and AGENTS.md, and the agent list.
- **System prompt and tools:** the `prompt_snapshot` attachment, with the system prompt's blocks and the 59 tool schemas.
- **Recipe:** in the [appendix](#appendix-re-measuring).

The session was a runner session on the self-hosted pool, opened from a card, in plan mode, with this repo only. A card in the 2026-12 history review measured 122,391, so this one is typical.

**Calibration.** Characters / 2.4 is a fair guess for prose but wrong for tool schemas:

| Part of the call | Chars | Real tokens | Chars per token |
|---|---|---|---|
| Cache read: the shared prefix (tool schemas and the system prompt up to its dynamic boundary) | about 279k | 61,277 | about 4.6 |
| Cache write: everything after the boundary (the rest of the system prompt and the first user turn) | about 151k | 58,801 | about 2.57 |

The token figures below use 2.57 for prose and 4.6 for schemas, each fitted to its real total. A part's token count is therefore an estimate, but the two halves add up to the real usage.

## What the first call holds

First call: **120,080 tokens** = 61,277 cache read + 58,801 cache write (1-hour) + 2 uncached.

| # | Part | Chars | ~Tokens | Cached across sessions | Who controls it |
|---|---|---|---|---|---|
| 1 | Tool schemas, built-in (Artifact alone 58.7k chars, Workflow 9.3k, Agent 8.6k, ScheduleWakeup 7.9k) | 143.0k | ~31k | yes | harness |
| 2 | Tool schemas, `claude-code-remote` MCP (`create_environment` 15.2k, `update_environment` 14.2k) | 130.1k | ~28k | yes | runner |
| 3 | core.md, via the personal plugin's SessionStart hook (5 parts) | 42.9k | ~16.7k | no | this repo |
| 4 | Deferred tool names (connectors and a few built-ins) | 32.0k | ~12.4k | no | Owner's connectors |
| 5 | Skills list (names and descriptions) | 29.9k | ~11.6k | no | mixed |
| 6 | Harness system prompt after the boundary (the runner block alone 10.3k) | 14.1k | ~5.5k | no | harness |
| 7 | MCP server instructions | 11.2k | ~4.4k | no | Owner's connectors |
| 8 | Runner image CLAUDE.md (4.0k) and this repo's AGENTS.md (2.6k) | 6.9k | ~2.7k | no | lolay/agent-images, this repo |
| 9 | Agent list | 3.0k | ~1.2k | no | harness, plugins |
| 10 | The prompt, plan-mode text, MCP auth and failure notices, attribution reminder, environment (by difference) | ~9k | ~3.7k | no | mixed |
| | Tool schemas from Claude Docs, the system prompt up to the boundary | 5.7k | ~1.2k | yes | harness |

Breakdowns of the three lists the Owner can trim:

| Deferred names (part 4) | Tools | Chars |
|---|---|---|
| Roboflow | 367 | 14,837 |
| Intuit QuickBooks | 120 | 6,538 |
| Resend | 143 | 4,420 |
| GitHub | 51 | 1,578 |
| Slack, Gmail, Google Drive, Sheets, Calendar, Slides, Docs, Meetings, Claude Data, Claude Docs | 121 | 3,977 |
| Built-in deferred tools | 32 | 602 |

| Skills list (part 5) | Skills | Chars |
|---|---|---|
| `personal` plugin | 18 | 14,225 (measured before GaryRudolph/public#153 merged; it trims 11 descriptions by about 670 words) |
| Built-in and user skills | 17 | 7,858 |
| `anthropic-skills` | 14 | 4,329 |
| `engineering` plugin | 10 | 2,821 |
| `workstation`, `code-review` | 2 | 673 |

MCP instructions (part 7): Roboflow 2,084, Meetings 2,047, Claude Docs 1,948, GitHub 1,837, Google Drive 1,319, Claude Data 1,046, and seven more under 250 each. The `engineering` plugin adds seven MCP servers that need sign-in or fail to connect in every runner session, and their notices cost about 1.6k chars.

## Ranked by size and need

How often a session needs a part decides whether it belongs in the floor. Size decides how much a move is worth.

| Rank | Part | ~Tokens | How often a session in this repo needs it | Verdict |
|---|---|---|---|---|
| 1 | Built-in tool schemas | ~31k | Bash, Read, Edit, Grep, Skill, Agent: always. Artifact (~13k alone), Workflow, onboarding and plugin-suggestion tools: rarely | harness feedback; cached, so mostly a context-size cost |
| 2 | `claude-code-remote` schemas | ~28k | session, title and PR-watch tools: often. environment and computer-folder tools (~10k): rarely | runner feedback |
| 3 | core.md | ~16.7k | git, approval and status rules: every session. Planning, review-walk, handoff and naming bullets: only in those tasks | **slim** (proposal 2) |
| 4 | Deferred names | ~12.4k | Roboflow, QuickBooks, Resend: never in a coding session | **cut** (proposal 1) |
| 5 | Skills list | ~11.6k | `personal` skills: often. `engineering`: rarely | trim (PR #153, proposal 3) |
| 6 | Harness system prompt | ~5.5k | always | harness |
| 7 | MCP instructions | ~4.4k | Roboflow, QuickBooks: never | cut with their connectors |
| 8 | CLAUDE.md, AGENTS.md | ~2.7k | always | trim the image block (proposal 4) |

The cached half (ranks 1 and 2) costs little in dollars. At Opus 5.5's $0.20 per million cached-input tokens, 61k tokens cost about $0.012 a call. Its cost is context size: it counts toward the 150k handover point and every compaction. The written half costs the most. Its first call bills at the 1-hour write rate, twice the input rate.

## core.md, bullet by bullet

At the measured commit (926031c), core.md is 41,804 characters (42,010 bytes), and its Workflow section is about 32k of that. It has since grown to 42,709 with GaryRudolph/public#147, #155 and #156; the bullet sizes below are from 926031c. The hook delivers 42,945, since each part adds a header line and part 1 a path note. Each bullet below sits in one of three groups. For each bullet that would shrink, the rule's full text was checked in its destination file on this branch. Only "Facts in script" has no home outside core.md.

**Keep in full (must hold from turn one).** Core Preferences, Working With Me, Standards Precedence, Code Style Quick Rules, Branching, Commits and PRs, and the git-safety bullets:

- Task branches and shared branches
- On a shared branch, commit and push only when asked
- On a task branch, commit without asking
- Subagents commit only when told
- Runners
- Cut a task branch off a shared branch
- Stay on the current branch
- Verify git email
- Save before you wait
- Runner scratch rides the branch

Also kept: the approval gates (Pause after each step, Wait for approval, Wait for answers, Ask fixed choices in a dialog), Write shell commands for me in fish (it overrides the harness's `bash` default), Name the account on every CLI command (security, and a session's first remote command may come on turn one), Read the doctor, virtual environments and project-local packages, `.scratch/` and `.gitignore`, Stay in the conversation, Say where a session stands (the status line), and the canary. Total: about 23k characters.

**Shrink to a one-line trigger.** A bullet that overrides a harness default keeps that override in its line. For example, the harness says "Do NOT create a pull request unless the user explicitly asks", so core.md still has to say "open the draft unasked" from turn one.

| Bullet | Chars | Full rule already in | One line keeps |
|---|---|---|---|
| Queue sessions | 2,744 | session-handover.md "Handing work to another session" | tier every handed-over unit first; the PR is the unit of handoff |
| Take a finished change from draft PR to merge-ready | 1,680 | `personal-ship-pr`, review-agent.md "Agent reviews on a PR", "Fast lane" | open the draft unasked; never merge; the loop is pre-approved |
| AI attribution (footer mechanics) | 1,239 | git.md "AI Agent Behavior" | the `Assisted-by: Claude Code` trailer, no agent `Co-authored-by`, the `---` footer on GitHub posts |
| Hand over a review guide, not a diff | 1,074 | review.md, `personal-review-guide` | the PR description is a review guide |
| Stack dependent PRs, sparingly | 1,011 | git.md "Stacked PRs" | stack only when git.md's four conditions hold |
| Walk review outcomes one item at a time | 988 | `personal-review-walk` | (the skill's description triggers it) |
| Review main, not only the diff | 887 | codebase-review.md, `personal-codebase-review`, `personal-ship-pr` (the "Review due" line) | nothing starts a review unasked |
| Milestone naming, step naming, model-tier stop points | 1,528 | documentation.md "Implementation Milestones", "Steps within a milestone"; plan-execution.md | `m{N}`, `s{N}`, tag every step |
| Write handoff files; Save ephemeral agent plans; Write a milestone handoff | 1,193 | `personal-handoff`, documentation.md "Handoffs between milestones" | names and places (`.scratch/`, or `specs/handoffs/` on a runner) |
| Facts in script, judgment in agent | 687 | **nowhere else**: move it to `plugins/maintaining.md` first | (none; it applies only when writing skills) |
| Start new projects on the latest stable versions | 590 | architecture.md "Starting New Projects", `personal-new-project` | (the skill triggers it) |
| Hand me the `gh` command to dispatch a workflow | 536 | documentation.md "Handing me a workflow dispatch" | a filled-in `gh workflow run`, never "dispatch X" |
| Show me previews, not originals | 426 | media.md, `personal-media-preview` | (the skill triggers it) |
| Versioning | 389 | versioning.md, `personal-release` | SemVer tags at release time only |
| Write specs, filename case, docs ladder (into one bullet) | 1,311 | documentation.md "README Ladder", "Docs Map in AGENTS.md", "Filename Case Conventions" | `specs/{topic}.md`; a doc is for a person or an agent; the AGENTS.md docs map |
| Standards Reference descriptions | 3,480 | standards/README.md | the file names (about 1.2k) |

These come to about 19.8k characters and would become about 4k.

**Dedupe without changing a rule.** "Task branches and shared branches", "Cut a task branch off a shared branch" and "Stay on the current branch" each restate the runner and workstation cases. "Say where a session stands" carries the parent and child archiving detail, which `personal-ship-pr` "Status" already holds. Tightening them saves about 2k more.

Result: on paper, core.md goes from about 42k to about 24k characters. Allowing for one-line triggers that run longer than planned, call it about 26k characters and about 6k tokens saved, with every rule still stated in full in its destination file.

The risk is in the triggers. A skill loads on its description, which is reliable for the named skills above. A standards file loads only when the agent decides to read it, which is why each shrunk bullet keeps its one line and why the "keep" group is broad. The Workflow bullets that changed after the 2026-12 history review ("Queue sessions", "Save before you wait", "Say where a session stands") were written to hold from turn one. "Queue sessions" shrinks only to its first clause: tier every handed-over unit before anything else, with the PR as the unit of handoff.

## Proposal

Expected savings are per session, taken from the cache-write half.

| # | Move | Who and how | ~Tokens | Rule risk |
|---|---|---|---|---|
| 1 | Take Roboflow, QuickBooks and Resend out of Claude Code sessions (names and instructions) | Owner. See [Turning connectors off](#turning-connectors-off) | ~10.9k | none |
| 2 | Slim core.md as above | Owner decides; then one `[deep]` PR that moves "Facts in script" to `plugins/maintaining.md` first | ~6k | low, with every destination checked |
| 3 | Turn the `engineering` plugin off where it isn't used (10 skills, 7 MCP servers that need sign-in or fail) | Owner: turn it off in the claude.ai account or organization plugin settings (sure); or `"engineering@<marketplace>": false` in a repo's `.claude/settings.json` (documented for synced plugins, untested on a runner) | ~1.7k | none |
| 4 | Halve the runner image's CLAUDE.md "This machine" block | a card on lolay/agent-images | ~0.8k | none |
| 5 | Trim 11 personal skill descriptions | landed in GaryRudolph/public#153 after this measurement | ~1.6k | none (merged) |
| 6 | Artifact schema (~13k), `claude-code-remote` environment tools (~10k), the runner block (~4k) | harness and runner feedback, no action here | cached | n/a |

**Total under the Owner's control, PR #153 included (already merged): about 21k tokens, so the floor goes from about 120k to about 100k.**

What that saves, at the plan-models.md "Model price table" list rates (API-equivalent):

| | Opus 5.5 | Sonnet 5.5 |
|---|---|---|
| First call today (61k read, 59k 1-hour write) | ~$0.49 | ~$0.24 |
| Saved on each cold start (first call, or the first call after the cache lapses): 21k × 2 × input rate | ~$0.17 | ~$0.08 |
| Saved on every later call: 21k × cached rate | ~$0.004 | ~$0.002 |
| Saved by a card with 80 calls and 3 cold starts | ~$0.80 | ~$0.40 |

The sessions in the 2026-12 history cost $3 to $10 per PR, so the saving is single-digit percent per card. The larger gain is headroom: a session gets about 50k tokens of work instead of about 30k before "Session lifetime and context" asks it to hand over at a long wait. That means fewer handovers, each of which pays the floor again.

### Turning connectors off

Facts from Claude Code's docs (the MCP, Settings, Permissions and Plugin loading pages, read 2026-12-03):

- **Locally,** a claude.ai connector can be turned off for Claude Code alone, and chat keeps it. The ways: the `/mcp` toggle per project, `"disableClaudeAiConnectors": true` in any settings scope, `ENABLE_CLAUDEAI_MCP_SERVERS=false` for one shell, or `deniedMcpServers` naming the connector (for example `"claude.ai Roboflow"`).
- **In a cloud session,** the cloud host passes connectors in, and `disableClaudeAiConnectors` and `ENABLE_CLAUDEAI_MCP_SERVERS` don't act there. A cloud session does read the repo's committed `.claude/settings.json`, so a `deniedMcpServers` entry there is the documented per-repo route. The docs don't say whether it filters connectors the host passes in, so it needs one test. It covers only repos that carry it; no account-wide cloud-only switch is documented.
- A bare-name `permissions.deny` on a tool "removes the tool from Claude's context". The docs don't say whether a deny on `mcp__server__*` also drops the server's names from the deferred list.
- Plugins: the Plugin loading page says a synced plugin set to `false` in a repo's committed `.claude/settings.json` stays out of that repo "in every environment". This repo's own evidence cuts the other way for enabling: cloud sessions read that file but don't load the plugins it turns on (`agent-distribution.md`, option D). So turning one off per repo needs the same one-session test, and user settings don't help, since cloud sessions don't read `~/.claude`. The sure route is the claude.ai account or organization plugin setting.

So proposal 1 has two routes. The per-repo route: commit `deniedMcpServers` (and, if names linger, a `permissions.deny` on `mcp__Roboflow__*`) to a repo's `.claude/settings.json`, start one cloud session, and re-measure with the appendix recipe; if the names are gone, add it to each repo's baseline (`personal-repo-baseline`). The account route: disconnect the three connectors in claude.ai, which covers every session at once but chat loses them too.

## Open questions for the Owner

1. Proposal 1: test the per-repo `deniedMcpServers` route in one cloud session first, or disconnect the three connectors in claude.ai?
2. Proposal 2: slim core.md as laid out? It would be one `[deep]` PR, run in its own session.
3. Proposal 3: turn the `engineering` plugin off in the account or organization plugin settings, or test the per-repo `false` first?
4. The 150k handover point in "Session lifetime and context" was set against a floor of about 100k. Should it stay a fixed number, or become "the floor plus about 50k" so it moves with the floor? This is a rule question, so it isn't part of this proposal.

## Appendix: re-measuring

Run this against a session's transcript right after its first answer. On a runner, the transcript sits under `$CLAUDE_CONFIG_DIR/projects/<slug>/`; on a workstation, under `~/.claude/projects/<slug>/`. It prints the real first-call usage, the size of each part in characters, and the deferred names by server. It only gathers facts; the reading is yours.

```python
import collections, json, re, sys

rows = [json.loads(line) for line in open(sys.argv[1])]

first = next(r["message"]["usage"] for r in rows if r.get("type") == "assistant")
total = first["input_tokens"] + first["cache_read_input_tokens"] + first["cache_creation_input_tokens"]
print(f"first call: {total:,} = read {first['cache_read_input_tokens']:,}"
      f" + write {first['cache_creation_input_tokens']:,} + input {first['input_tokens']:,}")

def size(value):
    return len(value) if isinstance(value, str) else len(json.dumps(value, ensure_ascii=False))

# Only what the model saw on its first call: everything before the first assistant line.
cut = next(i for i, r in enumerate(rows) if r.get("type") == "assistant")
attachments = [r["attachment"] for r in rows[:cut] if r.get("type") == "attachment"]
# The prompt snapshot (system prompt and tool schemas) is logged after the first reply.
snap = next(r["attachment"] for r in rows if r.get("type") == "attachment"
            and r["attachment"]["type"] == "prompt_snapshot" and r["attachment"].get("tools"))

tools = collections.Counter()
for tool in snap["tools"]:
    name = tool["name"]
    tools["mcp:" + name.split("__")[1] if name.startswith("mcp__") else "built-in"] += size(tool)
blocks = [b if isinstance(b, str) else b.get("text", "") for b in snap["systemPrompt"]]
print("tool schemas", dict(tools), "system prompt", sum(map(len, blocks)))

parts = collections.Counter()
for a in attachments:
    kind = a["type"]
    if kind in ("prompt_snapshot", "deferred_tools_record"):
        continue
    if kind == "hook_success":
        content = a.get("content") or ""
        if content:
            parts["hook:core.md" if "personal standards, part" in content else "hook:other"] += len(content)
        continue
    if kind == "deferred_tools_delta":
        parts[kind] += sum(len(line) + 1 for line in a["addedLines"])
        continue
    parts[kind] += max((size(v) for k, v in a.items() if k != "type"), default=0)
for kind, chars in parts.most_common():
    print(f"  {kind:28} {chars:>7,}")

by_server = collections.Counter()
deferred = next((a for a in attachments if a["type"] == "deferred_tools_delta"), {"addedLines": []})
for line in deferred["addedLines"]:
    match = re.match(r"mcp__(.+?)__", line)
    by_server[match.group(1) if match else "built-in"] += len(line) + 1
print("deferred names by server", by_server.most_common())
```

Save it as `floor.py` and run `python3 -I floor.py <transcript>.jsonl`. The transcript format is Claude Code's own and undocumented (checked on version 2.1.336), so a field may move in a later release. Each SessionStart hook logs two lines; only the one with `content` reached the model.
