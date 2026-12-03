---
name: personal-plan-tag-tiers
description: >-
  Tag every executable step in a plan as [xdeep], [deep], [exec], or [fast],
  then recommend how to run it and write that into the plan's ## Execution
  section: this session, this session with subagents, personal-plan-model-tiers
  (STOP-and-swap), personal-plan-orchestrate (auto-dispatch) or a session per
  PR (one session per PR the plan lands as), always with the model and effort. This is the shared tagging layer: it writes no wave
  markers, STOP markers or Kickoff blocks and runs no step. Tags reflect honest
  complexity and are never rewritten for thrash reasons. Use when the user asks
  to "tag the tiers", "tag xdeep / deep / exec / fast", "show how complex this
  plan is", "how should I run this plan", "which driver", or wants the
  readout before choosing how to run it. The two driver skills call this one
  automatically when a plan is not tagged yet.
---

# personal-plan-tag-tiers

Shared tagging layer for tiered plans. The canonical reference for tier
definitions, the `[fast]` downgrade checklist, the `[xdeep]` upgrade
checklist, tag placement, the Shape section and the execution modes lives in:

> `../personal-standards/standards/plan-execution.md` §"Model-tier stop
> points"

Read that section's "Tiers", "`[fast]` downgrade checklist", "`[xdeep]`
upgrade checklist", "Tag placement", "Shape" and "Execution recommendation"
subsections first when in doubt. This file does not duplicate them.

## What this skill does — and does not do

**Does:** identify the plan, tag every executable step `[xdeep]`,
`[deep]`, `[exec]`, or `[fast]` to reveal the true shape of the work, propose
splitting a build step whose only deep part is one design choice, write the
plan's Shape section (the files it will create and modify), recommend one of
the five execution modes with its model and write it as the plan's
`## Execution` section, print a short readout, and, when the Owner invoked it
directly, ask which mode to run.

**Does not:** write wave markers, insert STOP markers, write a Kickoff block,
or seed todos; those belong to the execution drivers,
[`personal-plan-model-tiers`](../personal-plan-model-tiers/SKILL.md) (passive,
STOP-and-swap) and [`personal-plan-orchestrate`](../personal-plan-orchestrate/SKILL.md)
(active, auto-dispatch). It counts prospective waves with the no-thrash rule
only to pick a mode, and writes none of them down. It runs no step except on
the Owner's answer in step 7.

Keeping tagging separate is the whole point: the **tags stay honest**. The
no-thrash logic in the drivers may run a short `[fast]` run on the `[exec]`
model to avoid a model swap, but it never rewrites the `[fast]` tag. So a
tagged plan always shows how complex the task actually was, independent of how
it ends up being executed.

## Procedure

### 1. Identify the plan

In priority order:

1. File path the user names explicitly.
2. The most recent `plan-*.md` in `.scratch/` or `specs/handoffs/` (a
   runner session leaves it in the latter).
3. The plan visible in the current conversation.

Read it fully before tagging anything.

### 2. Tag every executable step

Following the tag placement rule in the standards section above, add
`[xdeep]`, `[deep]`, `[exec]`, or `[fast]` to each heading at the executable level
(typically the deepest heading level). Leave higher-level grouping headings
(milestones, phases, sections) untagged. Apply the `[fast]` downgrade
checklist before assigning `[fast]` and the `[xdeep]` upgrade checklist
before assigning `[xdeep]`. There is no default-up bias: doubt between
`[exec]` and `[deep]` resolves to `[exec]` (the unit's review and the
escalation path catch a step that needed more); doubt between `[deep]` and
`[xdeep]` resolves to `[deep]`. Every `[deep]` tag needs a one-line reason
(what in the step needs top-tier reasoning), which goes in the readout, not
the heading. A step that is the Owner's own decision gets no tag: it is a gate,
not work. Do not rename, renumber, or otherwise change any other content. A
leading `⬜` or `✅` on a heading stays where it is, ahead of the ID; the tag
still goes after the separator (`#### ⬜ s1 - [exec] Title`). Don't add one to
a plan that has none.

A step ID must be one token (standard §"Tag placement"): a heading whose
prefix has whitespace (`#### Phase 1: Auth`) can never match a commit
subject and is gate 0 under orchestrate. Say so in the readout and propose
the fix (`#### phase-1 - Auth`, or the `s{N}` shape); don't rewrite the
heading yourself.

Tagging is **idempotent**: if a step is already tagged, leave its tag as-is
unless it is clearly miscategorized. Do not introduce thrash-driven tag
changes here — that is not this skill's job, and there is no thrash concept at
the tagging layer.

### 3. Propose splits

A build step tagged `[deep]` only because one design choice sits inside it
(an implementation step with a "choose the strategy" or "decide the
layout" clause) is two steps: a short `[deep]` step whose output is a
design note (the options, the choice, why), and an `[exec]` step that
applies it. List each such step in the readout as a proposed split:

    s3 [deep] "Wire the cache" -> s3 [deep] decide the invalidation strategy
    (design note); s4 [exec] wire the cache per s3; s4..s6 become s5..s7

Apply a split only on the Owner's yes, and only while the plan has no wave
marker (after that, the drivers own the numbering): split the heading and
its text, renumber the later steps of that milestone, and update every
cross-reference in the plan to the renumbered steps. Without a yes, the
tags stand as they are.

### 4. Write the Shape section

Write the `## Shape` section the standard describes (§"Shape"): every file
the plan will create, one per line with one line on why a new file is
needed, and every file it will modify, bare. Read the repo to tell new from
existing; a step that names no files gets your best guess, marked
`(guess)`. Put it before the first milestone heading (below a Kickoff
block and Cost table when those exist). If the plan already has one, keep
it and add a line per step added since; never remove a line the Owner trimmed.

### 5. Recommend how to run it

Pick one mode by the ladder in the standard's §"Execution recommendation"
(first match wins): `this session`, `this session with subagents`,
[`personal-plan-model-tiers`](../personal-plan-model-tiers/SKILL.md),
[`personal-plan-orchestrate`](../personal-plan-orchestrate/SKILL.md) or
`a session per PR`. Count prospective waves with the no-thrash rule in
memory for the direct-sized test; write no markers. Name the harness
you're on for rules 3 and 4.

The PR is the unit of handoff. Read the plan for how it lands: its
milestones' PRs, a repo rule that wants a merge or an apply between
steps, a change past about 400 lines, independent fixes. More than one
PR is rule 2, `a session per PR`, unless rule 1 already kept a
direct-sized plan in `this session`: group the steps into PRs (split by PR,
never by step; a bookkeeping-only step rides in its work PR), number them
with their `after` waits as core.md "Queue sessions" titles them, and run
the ladder again on each PR's steps for that session's own mode and
model.

"Session" is a count, not a model. Every recommendation names the model
and effort from the current harness's model picker row for the highest
execution tier it runs here: an `[exec]`-topped plan is `this session` on
the `[exec]` row (Sonnet high in Claude Code), never on the `[deep]` row.
For `a session per PR`, write one line per PR (the standard's format)
and no top-level model: each PR's session has its own. For `this session
with subagents`, judge each step below that tier on its own: it travels when its brief costs less than its work and it needs
nothing only this session holds; list where each goes. Delegated steps run
one at a time.

Write the `## Execution` section in the standard's format, right after
`## Shape`: `Recommended:`, the per-step lines for subagents, and
`Runner-up:` with what would flip it. On a re-run, refresh `Recommended:`
and `Runner-up:` and leave any `Chosen:` line alone.

### 6. Report the readout

After tagging, print a short summary so the Owner can size the work:

- Tag counts: `X xdeep / N deep / M exec / K fast`, and the prospective
  wave count.
- The top-down tier sequence (e.g. `xdeep, deep, exec, exec, fast, fast, deep`).
- For each `[deep]` step, its one-line reason.
- For each `[xdeep]` step, the checklist condition it met and whether it is
  audit-shaped (a whole-codebase or cross-repo audit, or a broad sweep over
  many files: the one case that takes ultracode in Claude Code, and only
  under the passive driver), so the `[xdeep]` spend is easy to second-guess.
- The proposed splits (step 3), if any, and any step ID that isn't one
  token.
- The Shape summary: `N new files, M modified`, naming the new ones, so the
  plan's decomposition is visible before a line is written.
- The `## Execution` section as written, so the recommendation, its model
  and the rule that matched are on screen.

### 7. Ask, or hand back

- **A driver invoked this skill:** stop here and return to it. Its fit
  check reads `## Execution` and asks.
- **The Owner invoked it directly:** ask which mode to run, as a choice
  dialog where the harness has one, else in text: the recommended mode
  first, marked `(Recommended)`, each option's description naming its
  model and effort, then each other mode that applies, never repeating
  the recommended one (leave out a driver
  the harness can't run, and offer `a session per PR` only when the plan
  lands as more than one PR, in place of `this session with subagents`, so
  the dialog keeps to four options). Append `Chosen: <mode>, <model> (<date>)` to
  `## Execution` on the answer, with that mode's own model and, for
  subagents picked against the recommendation, its per-step lines
  (standard §"Execution recommendation"), then:
  - `this session` or `this session with subagents`: if this session
    isn't on the named model, say which `/model` and `/effort` to switch
    to and wait for the Owner's go; then work the plan under core.md's
    rules, delegating as the section lists.
  - a driver: run that skill on this plan.
  - `a session per PR`: hand the PRs over as the standard's "Handing work
    to another session" says (on a runner, `create_session` children on
    each PR's model with one dialog; elsewhere numbered cards), each
    prompt naming the plan, its PR's steps and that session's own mode,
    dependents in their prerequisites' `Then start:` blocks; then end the
    turn, 📌 with those sessions as its open children, archiving each as
    it pings `done` (core.md "Say where a session stands").

  A dismissed dialog or any other non-answer runs nothing (fail closed,
  core.md "Wait for approval"); the tags and the section stand.

## See also

- [`personal-plan-model-tiers`](../personal-plan-model-tiers/SKILL.md) —
  passive driver. Groups the tagged steps into execution waves (no-thrash),
  inserts STOP markers + a passive Kickoff block, and hands each model swap
  off to you.
- [`personal-plan-orchestrate`](../personal-plan-orchestrate/SKILL.md) —
  active driver, on Claude Code and Cursor. Same wave grouping, but the
  `[deep]` parent dispatches each wave to subagents on the tier's model and
  pauses only where its recorded mode stops.
- `../personal-standards/standards/plan-execution.md` §"Model-tier stop
  points" — canonical reference for tiers, the downgrade checklist, tag
  placement, the Shape section, and the execution modes and their ladder
  (§"Execution recommendation").
