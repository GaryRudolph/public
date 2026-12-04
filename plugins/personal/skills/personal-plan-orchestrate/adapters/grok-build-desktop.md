# Grok Build Desktop adapter

How `personal-plan-orchestrate` runs on Grok Build Desktop (formerly Cursor),
where the dispatch tool is
`Task` with a per-call `model`. [`SKILL.md`](../SKILL.md) is the core and
[`loop.md`](../loop.md) the loop. This file is the desktop-specific rest:
the models and what to check before using them, the dispatch call, the
boundary rows, the tally, and what the harness can't enforce. Read
`SKILL.md` first.

The desktop fixes (the list at the end) are phase 3 of the orchestrate-native
plan; until they ship, the parent applies the core by hand: it runs
`plan_state.py` before every dispatch and applies its stops itself (no hook
checks them), and reviews `[deep]`, `[exec]` and `[fast]` units inline
(the spec check and `contract.md` item 10's shape questions, the worker's
`newFiles` against the plan's Shape section included) and `[xdeep]` units
with a read-only Opus xhigh subagent. It applies the canary itself, by the
standard's rule: on a workstation, until `plan_state.py`'s `canary_passed`
is true (a group of the plan has a PASS), and on a cloud agent on every
session's first dispatch, only the first group of a unit with more than
one goes out, and that unit stops at gate 5 (gated) or passes it as a
checkpoint (unattended); a one-group unit goes out whole with no gate 5. A worker that discloses a rule it broke, blocked or ran, is gate 1
in both modes, from its summary (`loop.md` "When a unit completes"): no
retry, and its fix-up waits for the Owner.

Contents: [Runner signal](#runner-signal) · [Harness gate: verify before proceeding](#harness-gate-verify-before-proceeding) · [Dispatch](#dispatch) · [Boundaries](#boundaries) · [Cost table and counting header](#cost-table-and-counting-header) · [Tokens](#tokens) · [Mode on Grok Build Desktop](#mode-on-grok-build-desktop) · [Phase 3](#phase-3)

## Runner signal

A Grok Build Desktop cloud agent is recorded as `harness=cursor runner=cloud` and
proposes unattended (`kickoff.md` "Runner signals"); the Owner may still answer
gated. The signal is the Cloud MCP, which the docs describe as "a
built-in diagnostics server available during Cloud Agent runs"
(<https://docs.grok.com/build/agents-window/cloud-agent/capabilities>, checked
2026-10-11, when the docs were Cursor's):
- **Look** for its `run-info` tool in your tool list (the name may carry a
  server prefix, such as `cursor-cloud-run-info`), and call it once. It is
  read-only and returns the run's identity, metadata and URL.
- **It answers with a run:** a cloud agent. Record `runner=cloud`, with the
  run URL in the mode line's note.
- **The tool is absent or errors:** `runner=none`, a local session, which
  proposes gated. A team admin can turn the Cloud MCP off, so a cloud agent
  without it is treated as local; that errs toward stopping.

No environment variable marks a cloud agent: the cloud agent and setup
pages name none, and `CURSOR_AGENT`, the one the terminal page documents
(<https://docs.grok.com/build/agents-window/agent/tools/terminal>), marks any
desktop agent's terminal, local ones included, so it is not a signal.

## Harness gate: verify before proceeding

This path assumes the desktop's `Task` tool with a per-invocation `model`
parameter and the desktop slugs from the standard's model picker:

- `[xdeep]`: `claude-fable-5-2[effort=xhigh]`, or
  `claude-opus-5-5[effort=xhigh]` where Fable isn't offered (its Opus
  xhigh review is then same-model; say so in the gate-7 question); never
  `[effort=max]`
- `[deep]` and the parent: `claude-opus-5-5[effort=high]`. The kickoff
  writes `parent opus` here (`SKILL.md` "The parent"): until phase 3 the
  parent reviews `[deep]`, `[exec]` and `[fast]` units inline, so a Sonnet
  parent would also be a Sonnet reviewer. An Owner who sets `parent
  sonnet` anyway gets `claude-sonnet-5-5[effort=high]` with its
  escalations as `Task` calls on `claude-opus-5-5[effort=high]`; say in
  the kickoff summary that its inline reviews run on Sonnet then.
- `[exec]`: `grok-4-7[effort=high,fast=false]`, or `claude-sonnet-5-5[effort=high]`
  once the included weekly pool runs out
- `[fast]`: `claude-haiku-5-5[effort=medium]`

If the standard's model picker and this list disagree, the picker wins.

**Default for Grok Build Desktop: proceed.** Inspect your tool list. If a `Task` tool's
`model` parameter accepts these slugs, or takes a free-form model string,
assume it works and continue. The schema is enough evidence; don't ask the Owner
to confirm, and don't verify that the parameter "actually takes effect"
beyond the schema.

**Bracket parameters.** The `[effort=...]` and `[fast=false]` forms come
from the desktop's subagent docs, which don't list the `Task` enum and list only
`high` and `max` as Claude efforts, so `xhigh`, `medium` and `low` are
unverified. A dropped value runs the desktop's default (medium on Opus 5.5). If
the enum offers plain or suffixed IDs instead, dispatch the entry for the
same model at the same or nearest effort, and tell the Owner to refresh the
standard's model picker.

**Use the newest version of each family.** The desktop has no version-less
alias, so these slugs go stale. If the enum offers a newer entry of the same
family at the same effort, dispatch that one and tell the Owner to refresh the
picker. A missing exact slug is not a reason to stop while a newer entry of
the same family is present.

**Stop and ask the Owner** only when one of these is true:
- `Task` is absent from your tool list.
- `Task` has no `model` parameter, or its enum lacks Opus, Haiku, or
  both Grok and Sonnet: recommend `personal-plan-model-tiers` and wait. A
  missing Fable entry moves `[xdeep]` to Opus xhigh; say so in the gate-7
  question.
- No xhigh entry exists for the `[xdeep]` model or its Opus reviewer, or
  `model` takes free text so nothing confirms `[effort=xhigh]`: say so in
  the gate-7 question and dispatch the effort the Owner picks, for the wave
  and its review.

When you stop, name the specific concern, recommend the fallback, and wait
for an explicit answer.

## Dispatch

Issue real `Task` tool calls, never text for the Owner to run, and never a code
block of calls: one per working directory, all in one assistant message,
each with:
- `description`: the wave title in the standard's [Wave title
  format](../../personal-standards/standards/plan-waves.md#wave-title-format),
  `Wave {n} of {t} [{tier}] {group-id}` (`Wave 2-fix2 of 4 [exec] repo-B m2
  s4`). `{n}` is the unit's label, `{t}` the total wave count (the `N` in
  Status), `{group-id}` the working-directory-scoped id. It is the
  subagent's title in the desktop's agent list and fixed at spawn: it has no
  supported way to rename it.
- `subagent_type: "generalPurpose"`.
- `model`: the slug above.
- `prompt`: the full contract (`contract.md`),
  scoped to that directory, with item 7 below; item 1's Shape section is
  the plan's `## Shape` body, quoted, and its `<plan start>` is
  `plan_state.py`'s `plan_start` or the group's `from`.

Every `[deep]` wave goes out too, even on one working directory: the
parent's context never holds a wave's diffs. Groups in distinct working
directories run in parallel; the Owner opts into in-repo parallelism by creating
worktrees (the desktop's `/worktree`, or `git worktree add`) before invoking the
skill.

**Worked example: a 2-repo `[exec]` wave.** The next `[exec]` group has
steps `m2 s1-s3` in repo A and `m2 s4-s6` in repo B, distinct working
directories. One assistant message calls `Task` twice, with `description`
`Wave 2 of 3 [exec] repo-A m2 s1-s3` and `Wave 2 of 3 [exec] repo-B m2
s4-s6`, `model: "grok-4-7[effort=high,fast=false]"`, and each prompt scoped to its
repo. After both return, collect the summaries and drop the full outputs
(they are on disk), then go on to `loop.md` "When a unit completes". A fix-up of that
wave is the same with `Wave 2-fix of 3` (`2-fix2` for the second).

**Worked example: a 2-repo `[deep]` wave.** The next group is an
architectural decision in repo A and a sibling decision in repo B. The
parent takes neither inline: one message, two `Task` calls with
`model: "claude-opus-5-5[effort=high]"`, one per directory. Quote the spec
verbatim and give the full standards-pointer set (architecture work: don't
skimp). The parent reads only the summaries, and re-reads an artifact when
needed, so it never holds the diffs even though it runs on the same model.
That is the always-dispatch rule: the parent supervises, whatever the tier.

## Boundaries

What each boundary dispatches. A gate in the row stops or is a checkpoint
per the mode (`gates.md`); the parent dispatches only after it.

| Boundary | Dispatch |
|---|---|
| `[deep]` or `[xdeep]` to `[exec]`, one working directory | one `Task` on the `[exec]` model |
| the same, several working directories | one `Task` per directory, all on the `[exec]` model |
| to `[fast]`, three or more contiguous `[fast]` steps | `claude-haiku-5-5[effort=medium]`, one per directory |
| to `[fast]`, fewer than three | the run was folded into the adjacent `[exec]` wave (its `[fast]` tags stay): treat as `[exec]` |
| `[exec]` to `[fast]` | the same no-thrash split: three or more, a `[fast]` wave; fewer, folded into the `[exec]` wave |
| a check-only fix-up (the group's latest failure is a `check_wave.py:` note with no `; review CONCERNS:`) | `claude-haiku-5-5[effort=medium]`, one per directory, labeled `[fast]`, whatever the wave's tier; a fix-up with a review concern keeps the wave's row |
| `[exec]` or `[fast]` to `[deep]` | gate 2 or 3, then `claude-opus-5-5[effort=high]`, one per directory; the parent never runs the group itself |
| into `[xdeep]` | gate 7 (and 2 or 3 from `[exec]` or `[fast]`), then `claude-fable-5-2[effort=xhigh]`, one per directory |
| leaving `[xdeep]` | the rows for leaving `[deep]` |
| `[deep]` to `[deep]` | `claude-opus-5-5[effort=high]`, one per directory; always dispatch, even on a single directory |
| a milestone boundary mid-walk | gate 4 before the next dispatch |

**Step-up on failure:** Haiku, then the `[exec]` model at high, then
Opus high (re-tag `[deep]`), then Fable xhigh (re-tag `[xdeep]`, gates 6
and 7), then the Owner. Escalate by model, never by effort: `[exec]` never
goes past high. Quote
the re-attempt's expected cost from the standard's §"Expected cost" at the
gate.

**Checking.** `check_wave.py check --snapshot <s> --group '<json>'` per
group (`{"id","workdir","steps","from"}`), where `steps` are the
IDs `plan_state.py` reports (`m2.s1` for an `s1` heading under `m2`, the
prefix its commits carry). The desktop has no run record, so there is no `--run`.
To record the unit, `wave_end.py` takes the same `--group` flags with `--plan`,
`--snapshot` and a `--review '{"id","verdict","note"}'` per group, and one
`--token-line '<line>'` for each token line the subagents and the parent
wrote (the desktop has no tally to run, so leave out `--session-dir`).

## Cost table and counting header

Write the Cost table with `scripts/cost_table.py --harness
grok-build-desktop` (`kickoff.md` step 5): it labels it for this harness,
prices each wave at the desktop row for its tier and gives only `[xdeep]`
rows a review subagent, the rest reviewing inline.

The counting header at the top of `## Token log` is the desktop form (the
standard's §"Token line format", "Counting header"): the token line format
and row labels, the accumulation heuristic, the price rows of the models
the plan runs (Opus for this parent, the `[deep]` waves and the `[xdeep]`
reviews; Fable for `[xdeep]`; Grok and the Sonnet alt for `[exec]`; Haiku
for `[fast]`), and the one-line formula.
Contract item 7 quotes from it. On re-entry keep the header, refreshing it
in place when the plan's models changed; never write a second one.

## Tokens

**Contract item 7.** A `Task` subagent can't read its own usage. End its
returned summary with one token line per model it ran on:
`tokens wave-<label> <task-id> (<slug>): input ~X / cache read ~R / cache write ~W / output ~Y | ~$C API-equiv (heuristic)`
(`review-wave-<label>` for the `[xdeep]` reviewer). Quote into the prompt,
from the counting header, the accumulation heuristic, the cache-aware
formula and its model's rate row, so the subagents count from that one
copy, and keep the `(heuristic)` label. The parent can recompute a line's
dollars from its four counts when a subagent omits or miscomputes them.

**The parent's lines.** The desktop exposes no usage to an agent, so the
parent's own lines use the same heuristic, in the standard's form for part
of a chat: `T0` is the tokens of this chat's earlier lines, and the first
call after a subagent run or a gate wait that outlasted the 5-minute cache
TTL is a cold start. `orchestrator-kickoff <plan name>` comes once the
kickoff is written, then `orchestrator-wave-<N> <group-id>` after each
wave's review and bookkeeping, each covering the parent's tokens since its
previous line in this chat, gates included. Inline review work counts
there, not as `review-wave-N` lines; only the `[xdeep]` reviewer subagent
reports its own.

**Pasted usage.** Desktop usage the Owner pastes replaces the lines it covers
(the standard's §"Token line format", "Token log"). CSV rows that can't
tell the parent from an Opus subagent become one `(combined: <rows>)` line.
Never blend the parent's and the subagents' counts into one line: they run
on different models, and each line is priced at its own model's list rates
(the standard's §"Model price table", "Agent costs are API-equivalent").

**The running block**, printed at every stop with the Token log lines so
far and their total (`loop.md` "Token tally" says when):

```
tokens so far:
  tokens orchestrator-kickoff <plan-name> (claude-opus-5-5): input ~… / cache read ~… / cache write ~… / output ~… | ~$… API-equiv (heuristic)
  tokens wave-1 m1-s1-s3 (grok-4-7): input ~… / cache read ~… / cache write ~… / output ~… | ~$… API-equiv (heuristic)
  …
  RUNNING TOTAL: input ~… / cache read ~… / cache write ~… / output ~… | ~$… API-equiv (heuristic)
```

The RUNNING TOTAL's dollars are the sum of the lines' dollars, not a
blended rate applied to the summed tokens. It carries `(heuristic)` when any
line does.

## Mode on Grok Build Desktop

A desktop session proposes the mode its runner token says (`kickoff.md`
"Runner signals"): unattended on a cloud agent the Cloud MCP confirms,
gated anywhere else. No hook checks an unattended confirmation or the gates
on the desktop, so the kickoff question says the mode rests on the parent there,
and the Owner may answer either mode.

Questions are typed answers, read by `question.md` "Reading the answer", unless
the session offers a multiple-choice tool; then ask the same choices with
it. A new session is a pasted prompt: print it on its own (the standard's
§"Printing a prompt in chat").

Grok Build Desktop shows the parent no count of its own context, so every stop counts
as over the threshold (`loop.md` "Stops and the context threshold"): the
question goes in text with the Kickoff prompt under it, and the Owner picks
where to answer.

## Phase 3

Not built yet; the parent applies the core by hand until it is:
- The gates `plan_state.py` computes enforced in code at dispatch, not only
  applied by the parent from its output.
- A review subagent per working directory, routed by the unit's tier as
  on Claude Code (Opus high after `[exec]` and `[deep]`,
  `claude-sonnet-5-5[effort=high]` after `[fast]` or a check-only fix-up,
  Opus xhigh after `[xdeep]`), in place of the inline review.
- An optional fail-closed `subagentStart` hook that checks a dispatch the
  way the Claude Code hook checks a launch. A cloud agent reads only
  `.cursor/hooks.json`, so the hook has to live there.
