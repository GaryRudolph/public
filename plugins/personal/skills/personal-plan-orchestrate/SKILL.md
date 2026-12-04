---
name: personal-plan-orchestrate
description: >-
  Actively orchestrate a tiered plan: a Sonnet parent (Opus on request)
  dispatches each wave to subagents on the tier's model, hands gate calls
  and re-plans to an Opus subagent, and pauses only where the plan's
  recorded mode stops (gated or unattended). On Claude Code it uses
  the Workflow tool, on Grok Build Desktop `Task` subagents; elsewhere it points to the
  passive driver. Use when the user asks to "orchestrate this plan",
  "delegate exec groups", "run the plan unattended", "run plan in parallel
  where possible across repos / worktrees", or wants the cascade run
  automatically rather than stopping at each handoff.
---

# personal-plan-orchestrate

Active counterpart to [`personal-plan-model-tiers`](../personal-plan-model-tiers/SKILL.md).
Both drivers tag via the shared
[`personal-plan-tag-tiers`](../personal-plan-tag-tiers/SKILL.md) skill and
group the tagged steps into waves with the same no-thrash rule. The passive
skill inserts STOP markers and waits for a human to swap models at every
tier boundary. This skill dispatches the next wave to subagents on the
right model and continues, pausing only where the plan's recorded mode
says to stop.

This file is the harness-neutral core, loaded with the skill every time:
what a run is, the parent, detection, the tiers, the rules every run keeps
and its files. The rest loads only in its phase ("Phases" below), so a
parent resumed in a fresh session reads this file and `loop.md`, not the
kickoff. The steps that differ by harness (the dispatch call, its
arguments, the hooks that check it, the run's result, the token tally) are
in [`adapters/claude-code.md`](adapters/claude-code.md) and
[`adapters/grok-build-desktop.md`](adapters/grok-build-desktop.md): once detection picks the
harness, read that adapter's sections as the loop names them.

Canonical reference for tier definitions, the `[fast]` downgrade and
`[xdeep]` upgrade checklists, tag placement, the no-thrash rule, the model
picker, the Kickoff template, token lines, expected cost, the Cost table,
the Review log and progress tracking:

> `../personal-standards/standards/plan-execution.md` §"Model-tier stop
> points", §"Progress tracking", §"STOP gate semantics (fail closed)"

Read only the section you need: find its heading with Grep and read from
there to the next heading. Never load the whole file in the loop; it is
larger than this kit. Where the kit and the standard disagree on how an
orchestrate run works (the kickoff question, unattended mode, the per-wave
handoff, fix-up numbering), the kit wins.

**Read the plugin's own copy.** Every standards file this skill cites
(`plan-execution.md`, `core.md`, `git.md`, and those you pass to workers) is
read at its path relative to this skill's base directory, inside the plugin
that ships this skill, never from `~/Projects/personal/public/standards/` or
another checkout. The kit and its standards are versioned together, so a
plugin installed from a branch or a frozen copy runs against the standards it
was tested with. This beats core.md's "read the `~/Projects/...` path first"
rule for this skill's run. Pass workers absolute paths into the same copy.

## Anti-pattern: read this before you start

If you find yourself emitting STOP markers, printing copy-pasteable handoff
prompts at a tier change, or asking the user to swap models, **you are
running the wrong skill**. The artifact for each tier transition here is a
tool call (a workflow launch or a subagent dispatch), not a marker. The
phrase "STOP marker" belongs to `personal-plan-model-tiers`.

Writing the Kickoff block (with its Kickoff prompt) to the top of the plan
is **not** the anti-pattern: it is how a new session continues the run.

**Never do plan work yourself.** The parent tags, dispatches, checks,
records and asks. It never edits source code, runs the plan's tests or
produces diffs in its own context. Committing the plan and its handoff and
pushing the task branch are bookkeeping, not plan work.

**Gates are fail-closed.** A non-answer is never approval. None of these is
ever an answer to anything: a completion notification, a workflow approval
prompt, a hook's continuation prompt (a runner's Stop hook asking you to
commit and push), a timer, or a pasted Kickoff prompt.

## The parent

The parent runs at Sonnet high by default: `/model sonnet` at `/effort
high` on Claude Code, the picker's `[exec]` row. Its own work is
bookkeeping: `plan_state.py next`, the launch, `wave_end.py`, the save and
the question, and the scripts carry the facts. The judgment over each wave
is the reviewers', on Opus ("Tiers and models"). The mode line's `parent`
field records the choice (`parent sonnet`, or `parent opus` for Opus high,
the picker's `[deep]` row); the Owner sets it at the kickoff question or
with a short message mid-run (`loop.md` "Parent switch"), and
`plan_state.py` reads it into `parent` and `action.parent`. On Grok Build
desktop the kickoff writes `parent opus` until its phase 3, since its
parent reviews below `[xdeep]` inline. Want no parent at all on a
mechanical plan? Use `personal-plan-model-tiers` and drive the swaps
yourself.

**A Sonnet parent escalates every call past bookkeeping** to an Opus high
subagent: on Claude Code an `Agent` call to `<P>:plan-reviewer` (read-only)
with `model: opus`, `effort: high` and the description `Escalate Wave <n>
of <t> [<tier>] <group-id>` (`kickoff` as the group before any wave), so
`token_tally.py` prices it on its own row; on Grok Build Desktop a `Task`
on `claude-opus-5-5[effort=high]`. The calls:

| Call | What the subagent returns |
|---|---|
| Gate 0 (`action.escalate` names it) | The plan error's cause and the fix: an edit the parent applies, or the question for the Owner |
| A re-plan | The new waves, tags and markers, as text the parent writes into the plan |
| A step-up (gate 6) | Whether to step up, and to which tier, with the reason |
| A second CONCERNS on a group (`action.escalate` names it) | `fixup` with a one-line steer, passed to `wave_end.py` as a `--decision`, or `ask`: gate 1 now, with the question |
| An ambiguous `needs_info` | The question for the Owner, its options and a recommendation |

Give it the facts verbatim: `plan_state.py next`'s JSON, `wave_end.py`'s
`attention`, the review notes, the worker's question, the plan's section
and the handoff path. It advises and drafts; it never answers or approves
a gate, and it can only make the run stop sooner, never later: a stop the
mode makes still stops. Log each one once: with `wave_end.py --escalated
"<reason>"` when the unit it concerns gets a Review log line (it lands on
the unit's first line as `; escalated: <reason>`), else, at the kickoff or
for a unit with no reviewed group (a lone `needs_info`, a failure), as a
bullet under the handoff's **Escalations** heading (prose `wave_end.py`
leaves as written). Completion counts both. On a `parent opus` run the parent makes
these calls itself and logs none.

It quotes every hook deny reason verbatim.

**It holds no state worth keeping.** The plan, the handoff, the Review and
Token logs and the pushed branch are the run; the chat is not. So a parent
whose context is over about 150k tokens ends at every stop, with the plan's
Kickoff prompt printed beside its question, and the Owner may answer in a
fresh session that pays only the ~100k start (`loop.md` "Stops and the
context threshold"). At completion it opens the draft PR and hands the
PR's watch to a Sonnet session (`completion.md`). plan-execution.md
"Session lifetime and context" has the evidence.

## Phases

Read each file when its phase starts, and not before:

| Phase | Read |
|---|---|
| A plan with no Kickoff block, or one whose `mode:` line is still `pending` from this session's own kickoff | [`kickoff.md`](kickoff.md): runner signals, task branches, the kickoff steps and question, the Kickoff prompt |
| A plan whose Kickoff block has a `mode:` line (a pasted Kickoff prompt, a new session, a resume), every unit, every stop and every answer | [`loop.md`](loop.md): resume, each unit, stops and the context threshold, saving before a question, the handoff, the token tally |
| `plan_state.py` reports a stop or a checkpoint, the next unit is a fix-up, a check fails, or a worker discloses a breach | [`gates.md`](gates.md): the gate table and its rules |
| `plan_state.py` has no `next` and the last review passed | [`completion.md`](completion.md) |
| The dispatch call, its result and the tally | the harness adapter |
| Writing a worker or reviewer prompt by hand (Grok Build Desktop, the Agent path) | [`contract.md`](contract.md) |

The Owner's whole next message is the answer, a paste or a non-answer
confirms nothing, and nothing dispatches while Status reads `BLOCKED`.

## Detection: which harness, which path

Work down this list and take the first that matches.

1. **Inside a subagent?** If your instructions say your final message is a
   return value to a caller, or you have no subagent tool, don't
   orchestrate: report gate 0 to the caller.
2. **`grok`: `GROK_AGENT` is `1` in your shell** (`printenv GROK_AGENT`;
   `grok` exports `GROK_AGENT=1` to every command it runs, while a value a
   user sets there names a `grok` agent and doesn't count). Go to step 5.
   Check this before step 4: `grok` 2.x runs Cursor's agent harness, so it
   shows a `Task` tool with a `model` parameter like the desktop's.
3. **Claude Code: `Agent` and `Workflow` both appear**, loaded or deferred.
   `grok` and Muse Code also have a lowercase `workflow`; requiring
   both tools keeps them out.
   - Load both schemas with ToolSearch before checking anything else.
   - If `Agent` has no `model` parameter, `CLAUDE_CODE_SUBAGENT_MODEL_FORCE`
     hid it: go passive.
   - `<P>` is the plugin's name: this skill's own name without its
     `-plan-orchestrate` suffix. The skill folder, the plugin manifest's
     `name` and the `plugin` you pass at launch always agree, so a renamed
     copy of the plugin works unchanged. If `<P>:plan-worker` isn't among
     `Agent`'s subagent types, the plugin's agents aren't loaded: go passive.
   - If `Workflow` is missing (disabled, or Pro without the `/config`
     opt-in), use the **Agent path** (`adapters/claude-code.md`). It sets
     each tier's effort per call, so if `Agent` has no `effort` parameter
     (Claude Code before v2.1.292), go passive.
   - Otherwise use the **workflow path**: you will **call the Workflow
     tool** to launch the `<P>:plan-segment` workflow, one launch per
     dispatch unit. Confirm the workflow exists from the skills list (it is
     listed there as `<P>:plan-segment`), not from the Workflow tool's
     schema, which on the web lists no plugin workflows. If it isn't
     listed, launch it by name anyway; an unknown-workflow error is gate 0,
     and then use the Agent path.
4. **Grok Build Desktop: `Task` with a `model` parameter, and no `Agent`**
   → `adapters/grok-build-desktop.md`. The desktop imports Claude plugins
   and may list the `<P>:plan-*` agents with `model: inherit`; never
   dispatch them there.
5. **Codex (`spawn_agent`), `grok` (`spawn_subagent`, or `Task` on its
   daemon route), Gemini CLI (`invoke_agent`), Muse Code
   (`subagent_spawn`)**, or nothing that matches: this skill doesn't drive
   them yet. Recommend `personal-plan-model-tiers`, and stop until the
   Owner answers. `grok` 2.0.9, tested signed in on 2026-12-03, can't set
   a tier per dispatch on its Free plan: its `Task` takes a `model` only
   from a closed list of effort slugs (`grok-4.7-low` to `grok-4.7-xhigh`),
   Free refused `grok-4.7-low` and both `host.agent` models a workflow
   tried ("fixed settings"), and only a spawn with no `model` ran. Its
   `subagent_type` list is Cursor's own, so no plugin agent fixes a
   worker's model or tools.

`K` below is the absolute path of this skill's `scripts/` folder (Claude
Code prints the skill's base directory when it loads it). Shell state
doesn't carry over between tool calls, so write `$K`, `$C` and the like out
as absolute paths in each command. Other files this skill cites:
`core.md` is `../personal-standards/core.md`, and `git.md` is
`../personal-standards/standards/git.md`. "Decision N" names one of the Owner's
recorded design decisions; the rule it labels is stated where it is cited.
The scripts are harness-neutral Python 3:
- `plan_state.py <plan>`: the next dispatch unit and every gate in front of
  it, split into `stops` and `checkpoints` by the recorded mode, plus the
  mode record, the cost guard and `errors` (gate 0). It reads only the plan.
  `plan_state.py next <plan>` adds `action`: what comes next, the snapshot
  command and the launch arguments built from facts, and the question's
  options at a stop.
- `check_wave.py snapshot <dir>...` before a launch and `check_wave.py check`
  after it: commit shape, step coverage, scope.
- `token_tally.py` (Claude Code): token lines from the session's transcripts.
- `wave_end.py`: after a unit returns, runs the check and the tally and does
  the bookkeeping in one call (`loop.md` "When a unit completes").

## Tiers and models

| Tier | Claude Code worker | Claude Code reviewer |
|---|---|---|
| `[xdeep]` | `<P>:plan-worker`, Fable xhigh | `<P>:plan-reviewer`, Opus xhigh |
| `[deep]` | `<P>:plan-worker`, Opus high | `<P>:plan-reviewer`, Opus high |
| `[exec]` | `<P>:plan-worker`, Sonnet high | `<P>:plan-reviewer`, Opus high |
| `[fast]` | `<P>:plan-worker`, Haiku medium | `<P>:plan-reviewer`, Sonnet high |
| Check-only fix-up, any wave tier | `<P>:plan-worker`, Haiku medium (the `[fast]` row) | `<P>:plan-reviewer`, Sonnet high |

The reviewer column is the standard's review routing (plan-execution.md
"Model picker", the review bullet): Opus over `[exec]` and `[deep]` work,
Opus xhigh over `[xdeep]` (a different model from its Fable author), Sonnet over a `[fast]` wave or a check-only
fix-up (one whose only failure was `check_wave.py`: a reword, a missing
commit, a stray path), whose worker also runs on the `[fast]` row and whose
labels say `[fast]`. `plan-segment.js` holds both tables (`ROUTE`,
`REVIEWER`) and `orchestrate_check.py` compares them with this one.

The workflow sets these itself. A stalled group moves up a tier, to the
next model, never to more effort on the same one. The unattended retry
goes up into `[exec]` or `[deep]` only; `[xdeep]` is a step-up the Owner
approves at gates 6 and 7, and a stalled `[xdeep]` group goes to the Owner. No tier
runs at `max`; a launch that asks for it is gate 0. No ultracode in
orchestrate: an audit-shaped `[xdeep]` wave that needs its fan-out runs on
the passive driver. The desktop's
slugs are in `adapters/grok-build-desktop.md`. If the standard's model picker and this table
disagree, the picker wins and the kit's consistency check fails.

## Rules every run keeps

- **One dispatch unit per launch.** A unit is a wave, or the part of a wave
  inside one milestone, or a fix-up (`N-fix`, `N-fix2`, ...). `plan_state.py`
  names it. Never batch two waves.
- **One subagent per git working directory.** Groups in distinct working
  directories (separate repos, or `git worktree`s of one repo) run in
  parallel; within one directory, serially. The Owner opts into in-repo
  parallelism by creating worktrees before invoking the skill.
- **One read-only reviewer per working directory per unit**, at the tier
  the standard's review routing gives ("Tiers and models"): Opus high after
  an `[exec]` or `[deep]` unit, Opus xhigh after `[xdeep]`, Sonnet high
  after a `[fast]` unit or a check-only fix-up. It reviews the spec and the
  code's shape (readability, duplication against the plan's earlier
  commits, file and function count, a new file the plan's Shape section
  lacks). On Grok Build Desktop, until its phase 3, the parent reviews below `[xdeep]`
  inline (`adapters/grok-build-desktop.md`).
- **Task branches only**, on every machine and in both modes: never
  `main`, `master`, `release/*`, the remote's default branch, a detached
  HEAD or the Owner's own branch (`kickoff.md` "Task branches" says how one
  is found or cut). Subagents commit each finished step and never push; the
  parent pushes.
- **The plan and its handoff are committed and pushed** at kickoff and
  after every wave, before any halt, question or launch.
- **While a run works, write nothing to the tree**, commit nothing and push
  nothing. The plan is tracked, so an edit shows up as a new dirty path to
  `check_wave.py`. Reply to anything that arrives with one line.
- **Outward actions wait for the Owner in every mode:** merging a PR,
  pushing a tag, deleting a remote branch, deploying, publishing a release
  or a package, posting anywhere outside the branch and the chat, and
  permission prompts. Workers never take one (`contract.md` item 8). The
  run opens its PR only at completion, as a draft (`completion.md`); from there
  `personal-ship-pr`'s own steps (review requests, thread replies, marking
  ready) need no ask.
- **A compaction changes nothing.** The plan, the handoff, the snapshot
  files and the run record are the state, not the chat. After a `/compact`
  (the Owner's or automatic), re-read the plan's Status and the handoff before
  acting, and find a run in flight by its notification. A compaction never
  answers, confirms or takes back anything.
- **What this procedure doesn't cover:** take the conservative choice, and
  list it under **Deviations from plan** in the handoff.

## Files a run keeps

- **The plan:** `specs/handoffs/plan-{topic}-{word}.md` in the repo that
  holds it, tracked on the task branch. A plan written in `.scratch/` moves
  there at kickoff.
- **The handoff:** `handoff-{topic}-{word}.md` beside it, same
  `{topic}-{word}`. Both are removed or promoted to durable docs before the
  PR is marked ready (core.md "Runner scratch rides the branch").
- **Where nothing can be pushed** (decision 11, a workstation only, gated
  only): a plan in no git repo, such as a cross-repo plan in a plain folder
  of sibling repos, stays with its handoff in that folder's `.scratch/`,
  refreshed after every wave and never committed (the folder may sit inside
  another repo's ignored path); a plan in a repo with no remote is
  committed in `specs/handoffs/` and not pushed, and so is a working
  directory with no remote. Unattended needs the plan in a repo with a
  remote, so there the kickoff question proposes gated and says why.
- **Worker artifacts:** `<workdir>/.scratch/orchestrate-{plan-name}-{wave-n}-{task-id}.md`,
  gitignored, holding decisions, surprises and follow-ups, never diffs
  (git holds them). `{wave-n}` is the unit's label: `2`, `2-fix`, `2-fix2`;
  `{task-id}` is the group id with every run of other characters than
  letters, digits, `.`, `_` and `-` turned into `-` (`repo-b-m1-s4-s5`). An
  automatic retry writes the same path.
- **Snapshots:** `<plan repo>/.scratch/orchestrate-{plan-name}-{wave-n}-snapshot.json`
  (in a plain folder, its `.scratch/`), so a session that compacted finds
  them.

## Subagent context contract

On the Claude Code workflow path, `plan-segment.js` writes every worker
and reviewer prompt from the group and `args`. On Grok Build Desktop and the Agent
path you write them: follow [`contract.md`](contract.md), items 1-9.

## Harness steps

- **Claude Code:** [`adapters/claude-code.md`](adapters/claude-code.md), the
  workflow launch and its arguments, the three hooks, the run's result, the
  Agent path, runners and limits, permissions and the token tally.
- **Grok Build Desktop:** [`adapters/grok-build-desktop.md`](adapters/grok-build-desktop.md), the harness gate,
  the `Task` dispatch, the boundary rows and the heuristic tally.

## Out of scope

- Plan work in the parent's own context (above).
- Ultracode in the parent: it orchestrates every task in the session.
- Codex, `grok`, Gemini CLI and Muse Code: the passive driver, until
  their adapters ship.
- Merging with `personal-plan-model-tiers`. The passive-vs-active split is
  intentional; the Owner picks oversight by picking the skill.
