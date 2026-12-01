# Plan: tag-tiers writes an execution recommendation into the plan

## Context

`personal-plan-tag-tiers` step 5 already prints a "one-line recommendation",
but only in chat, and its four bullets overlap (two of them both mean "this
session") and leave out a real option: this session as the `[deep]` parent,
delegating `[exec]`/`[fast]` waves to cheaper subagents per
plan-execution.md §"Delegating execution to subagents", without
orchestrate's per-wave overhead. The recommendation also needs a wave count
the skill is told not to compute, and nothing downstream reads it: both
drivers' fit checks re-derive fit and offer only `Run directly` vs the
driver. `personal-plan-model-tiers`' description still claims tagging
triggers that belong to tag-tiers.

A second defect, seen live on 2026-12-01: a session ran an all-`[exec]`
plan on Opus because tag-tiers' readout says "one Opus session" and
plan-execution.md §"Driver fit" says "one Opus session's work". Both mean
one session instead of many workers, not a model, yet read as a model
pick. §"Driver fit" also says only "if the session's model is below the
plan's highest execution tier, switch first", so nothing ever says switch
down, and orchestrate's kickoff.md "Run directly" says nothing about the
model at all. An `[exec]`-topped plan belongs on Sonnet high; Opus costs
about 2.6x per step for nothing the tags ask for.

Outcome: every tagged plan carries a `## Execution` section with one of
four modes, picked by a fixed ladder; the drivers' fit checks offer the same
four; direct invocation of tag-tiers ends with a choice dialog.

## After `claude/vibrant-sagan-aj5qma`

That session's plan ("Make every queued card carry a tier and the model
header") lands first: core.md "Queue sessions" opens with "tier every unit
you hand over", plan-execution.md "Handing work to another session" gains
"Tier it first" and the verified card-model rule, and a new
`plugins/personal/scripts/card_guard.py` PreToolUse hook refuses a
`spawn_task` or `create_session` whose title has no leading tier or whose
prompt lacks `Model:`/`Preflight:`.

- Start by merging the freshly fetched `main` (with that PR) into this
  branch. No textual overlap expected: core.md and plan-execution.md edits
  are in different bullets and sections; `personal-core.mdc` is regenerated
  in s5 after the merge anyway.
- Its plan's hand-written `## Execution` section ("s2 goes to a Sonnet
  subagent ... s1 stays here ... disjoint files, so s1 runs while s2 is in
  flight") is the shape this plan standardizes. s1 adopts two of its
  criteria and lets `this session with subagents` list per-step placement
  (see s1).
- The two "hand-over" ideas stay distinct in the text: a subagent (this
  plan's new mode, `Agent` with `model`) versus a new session (cards and
  `create_session`, which their tier-first rule and guard govern).

## Shape

Creates: none.
Modifies:
- `plugins/personal/skills/personal-standards/standards/plan-execution.md`
- `plugins/personal/skills/personal-plan-tag-tiers/SKILL.md`
- `plugins/personal/skills/personal-plan-model-tiers/SKILL.md`
- `plugins/personal/skills/personal-plan-orchestrate/kickoff.md`
- `plugins/personal/skills/personal-standards/core.md`
- `plugins/personal/cursor/rules/personal-core.mdc` (generated)
- `plugins/README.md`

## Execution

Recommended: this session, Opus high (s1 `[deep]` is the highest tier).
One repo, 6 steps, no `[xdeep]`, docs only. s2-s4 are `[exec]` but apply
s1's exact definitions across cross-referenced files, so a brief would cost
about what the edit does; s5-s6 are too small to brief. Runner-up: this
session with subagents, s2-s4 on Sonnet high, if s1's definitions end up
short enough to hand over verbatim.
Chosen: this session, Opus high (2026-12-01)

### m1 - Execution recommendation

#### s1 - [deep] Define the four modes and the ladder in the standard (done)

In plan-execution.md, add `### Execution recommendation` under §"Driver
fit" (and its TOC entry). Modes, by name used everywhere:

- `this session`: direct, core.md rules, no Kickoff/Cost/handoff, on the
  model-picker row of the plan's highest execution tier. Switch to it in
  either direction before the first step: up for quality, down for cost
  (an `[exec]`-topped plan runs on Sonnet high, not Opus).
- `this session with subagents`: this session runs on the row of the
  highest tier among the steps it keeps, runs those itself, hands each
  delegated step or wave to one `Agent` subagent on its tier's model per
  §"Delegating execution to subagents", and reviews each diff before the
  next. No Kickoff, Cost table, handoff or review subagent.

"Session" in these names is a count, never a model. Every mode line in
`## Execution` names the model and effort explicitly (`Recommended: this
session, Sonnet high ([exec] is the highest tier)`), so no reader has to
infer one. In §"Driver fit": replace "switch first" (upward only) with the
either-direction rule, and "one Opus session's work" with "one session's
work, on the model of its highest tier".
- `personal-plan-model-tiers`: STOP-and-swap.
- `personal-plan-orchestrate`: auto-dispatch.

Ladder, first match wins:
1. An audit-shaped `[xdeep]` step → model-tiers (the only driver that runs
   ultracode).
2. More than one execution tier and the harness can't set a per-subagent
   model (Codex, Gemini CLI, Grok Build, Muse Code, or `Agent` without
   `model`) → model-tiers.
3. Spans working directories, needs unattended hours, or has independent
   chains → orchestrate.
4. Direct-sized → this session.
5. At least one `[exec]`/`[fast]` step is worth delegating → this session
   with subagents. A step is worth it when its brief costs less than its
   work and it doesn't need evidence only this session holds (the
   vibrant-sagan plan kept a 3-edit standards step for exactly that reason
   and sent a self-contained new-file step to Sonnet).
6. Otherwise → this session.

The Owner wanting to drive swaps overrides to model-tiers. Format of the
`## Execution` section (after `## Shape`): `Recommended: <mode>.` plus one
sentence naming the rule that matched and the counts, and `Runner-up:
<mode>` with what would flip it. For `this session with subagents`, one
line per delegated step (`s2 -> Sonnet high subagent: <why>`), the steps
that stay here, and whether any run in parallel (disjoint files). After the
Owner picks, the driver or session appends `Chosen: <mode> (<date>)`. Tighten the "Driver fit" closing
sentence and "When orchestrate pays off" to point here rather than restate.

#### s2 - [exec] tag-tiers: write and offer the recommendation (done)

`personal-plan-tag-tiers/SKILL.md`:
- New step 5 "Recommend how to run": count prospective waves with the
  no-thrash rule in memory only (no markers; resolves the current
  contradiction), apply the ladder from s1, write `## Execution` (idempotent:
  refresh `Recommended`/`Runner-up`, never touch a `Chosen` line).
- Readout (now step 6): replace the four overlapping bullets (including
  "one Opus session") with the `## Execution` text, its model and effort,
  plus the prospective wave count.
- When invoked directly, end with a choice dialog of the four modes,
  recommended first; the answer records `Chosen` and hands off to that
  driver or starts work. When a driver invoked it, skip the dialog: the
  driver's fit check asks.
- "Does / does not" and the description: say it recommends a mode and
  writes it into the plan; add triggers "how should I run this plan",
  "which driver".

#### s3 - [exec] model-tiers: read the recommendation, fix the description (done)

`personal-plan-model-tiers/SKILL.md`:
- Description: the passive STOP-and-swap driver; drop the "tag xdeep /
  deep / exec / fast" and "evaluate each step" triggers that collide with
  tag-tiers.
- Step 3 fit check: run on every plan without a Kickoff (not only
  direct-sized), read `## Execution`, and when it isn't model-tiers offer
  the recommended mode first, then `STOP-and-swap anyway`. `This session
  with subagents` runs per the standard's definition and ends the skill.
  Record `Chosen`. Lines 135-136 ("switching model first if the session is
  below the plan's highest execution tier") become the either-direction
  switch, naming the model.
- Fold the existing "Delegating to subagents" section into a pointer to
  that mode.

#### s4 - [exec] orchestrate kickoff: same fit check (done)

`personal-plan-orchestrate/kickoff.md` step 2 "Fit check": read
`## Execution`; when it isn't orchestrate, offer the recommended mode first
and `Orchestrate anyway`, including `This session with subagents`; record
`Chosen`. "Run directly" gains the same either-direction model switch,
which it lacks today. Keep the `runner=ci` exception and the "not the
kickoff question" rule.

#### s5 - [fast] core.md, Cursor rule, README (done)

- core.md "Plan around model-tier stop points": `personal-plan-tag-tiers`
  "to tag and recommend how to run".
- `make -C agents cursor-core-rule` (after the merge of `main`, so it
  carries the vibrant-sagan "Queue sessions" change too).
- `plugins/README.md` skills table row for tag-tiers.

#### s6 - [fast] Validate (done)

`make -C agents validate test`; fix anything it flags.

## Verification

- `make -C agents validate test` passes (includes `orchestrate_check.py`,
  which reads the standard's tables, and the merged `card_guard.py` tests).
- `grep -rn "Opus session" plugins/` returns nothing, and no "switch first"
  text is upward-only.
- Dry run: an all-`[exec]` single-repo plan gets `Recommended: this session,
  Sonnet high`.
- Dry run: tag a sample three-shape plan set in `.scratch/` (direct-sized,
  single-repo mostly-`[exec]`, cross-repo) and check each gets the ladder's
  mode in `## Execution` and that re-running tag-tiers doesn't duplicate the
  section or touch `Chosen`.
- `python3 plugins/personal/skills/personal-plan-orchestrate/scripts/plan_state.py`
  on a plan with `## Execution` still reports no `errors` (the new section
  must not trip gate 0).
