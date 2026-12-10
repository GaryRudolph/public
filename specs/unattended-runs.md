# Unattended runs and Owner sittings

Status: finished, 2026-12-10 01:58 UTC. All four PRs merged (#226, #227, #229, #230); Sitting S1 closed, squash trial passed; milestones folded. The closing PR (row 5) brings this file to main. Spent ~$32 of $32. Owner: not needed.
Run branch: `run/unattended-runs`
Root: session_01BNKwNbZVtAidLzcaacRMfX https://claude.ai/code/session_01BNKwNbZVtAidLzcaacRMfX
Handle: heron
Budget: about $32 for the run (API-equivalent), raised from $20 at S1 (C5). Spent ~$32 at the finish (root $15.0, its subagents $7.3, drivers $2.5 + $2.3 + $2.9 + $1.7), before the closing PR's driver.
Optimize: unattended

## Goal

Let the Owner mark a plan `Optimize: unattended` and get a run shaped to
need them as few times as possible, at moments they can plan for. The run
model already works unattended between check-ins (solo.md "When it involves
the Owner"), and the merge gate already lets the root merge low-risk PRs.
What's missing is shaping the plan for that:

- The plan doesn't arrange PRs so that most of them clear the gate.
- Nothing stops an Owner-held PR from sitting at the bottom of a chain and
  holding the low-risk work stacked on it.
- What would stall a run hours in isn't front-loaded: the `Merge deploys:`
  opt-in, credentials, and registrations with outside lead time.
- The Owner is asked at every milestone boundary, whenever that lands, with
  merges and by-hand commands scattered across the walk.

Done looks like this:

- A new skill, `personal-unattended`, holds the rules: the profile, shaping
  PRs for the gate, stretches and sittings, S0 Preflight, and how a sitting
  is built and run. `personal-plan`, `personal-plan-tag-tiers` and
  `personal-plan-orchestrate` delegate to it, the way they delegate to
  `personal-walk` and `personal-owner-runbook`, and carry no copy of its
  rules.
- A plan can carry `Optimize: unattended`. It's opt-in, and most plans stay
  as they are.
- Under it, the plan shapes the PRs for the gate:
  - floor paths and `[study]` areas go in their own small PRs;
  - Owner-held PRs stay off the bottom of chains whose merged code a later
    stretch needs;
  - each PR gets a merge forecast (`root` or `Owner: <why>`) and an undo
    line;
  - each sitting is an explicit step in the milestone it closes, so the
    plan shows where the Owner comes in among the work.
- The root holds Owner items for the next planned sitting instead of asking
  at each milestone.
- At a sitting the Owner gets a walk of the decisions, then one runbook page
  (`personal-owner-runbook`) with the merges in stack order, the by-hand
  steps and the live checks.
- **Without a plan**, `personal-unattended` runs on its own for two things:
  - a sitting over open PRs no plan made ("set up a sitting for my open
    PRs");
  - a preflight before the Owner leaves work queued as separate sessions
    ("check these cards will run unattended").

  Shaping PRs and root merges stay inside a run, because outside one the
  Owner merges everything.

**Not planned:**

- Lowering the merge gate's bar, or any root merge outside a run. The gate,
  its floor and its "text can only say no" rule stay as they are (Q3).
- Cross-repo sittings shared by two runs. Passbroker showed the need, but
  two roots writing one sitting breaks "one writer". Each run keeps its own
  sittings and the Owner holds them back to back. Revisit when a second
  two-repo plan runs.
- Changes to `plan_state.py`. The forecast sits below the PRs table, since
  the table's columns are positional. The parser already ignores the new
  header line, and it already reads an untagged step (a sitting) as a step
  with no tier. m1.s2 adds a fixture to prove it. Revisit if a real run
  mis-reads a sitting.

## Research

**The earlier session** (`session_01BNKwNXJ7ZwTa6ddgsMv6Vp`, the passbroker
roadmaps) worked this out by hand. These ideas come from it:

- **The sitting order:**
  1. walk the decisions;
  2. merge the high-risk PRs in merge order;
  3. do the by-hand steps from a runbook page, pasting output back;
  4. releases and applies;
  5. checks on real devices or with real credentials;
  6. start the next stretch.
- **Stretches** of unattended work between sittings.
- **Starting lead-time items** (OAuth verification, store review, provider
  apps) at the earliest sitting.
- **Floor-path PRs landing early** so later PRs clear the gate.
- **The `Merge deploys:` line is the Owner's to add.** The auto-mode
  classifier refused it when the agent tried ("an agent may not grant itself
  merges"), so it belongs in S0. That session also named the two gaps this
  plan closes: batching per milestone only, and no way to mark a step as
  the Owner's with a runbook attached.

**Prior art** supports self-merging two-way-door changes gated by tests,
and surfacing them afterwards:

- Ship/Show/Ask's "Show" (martinfowler.com/articles/ship-show-ask.html).
- Renovate and Dependabot automerge: tests are the gate, a failure goes to
  a person, nothing merges in the run that opened the PR
  (docs.renovatebot.com/key-concepts/automerge).
- ITIL standard changes: pre-approved, low-risk, rollback planned.
- Bezos's one-way and two-way doors. The failure he warns about is a
  one-way decision run through the light process.
- Anthropic's harness posts: the agent that builds is not the agent that
  judges; leave a clean, mergeable state at the end of each stretch.
- Anthropic's autonomy study: monitor and redirect rather than approve each
  action.

The current design already matches most of this. The gate is a
deterministic path floor, not the agent's own judgment; the reviewer is not
the author; and a root merge needs CI green. The findings that change this
plan:

1. **Stack position overrides tier.** A low-risk PR on an Owner-held base
   isn't self-mergeable until the base merges. prs.md already holds a
   stacked PR at `base`. The plan-time answer is to keep low-risk work off
   Owner-held chains (m1.s1).
2. **Queues decay into rubber-stamping**
   (workos.com/blog/curating-queues-beats-approving-actions). A sitting
   reports how many logged decisions the Owner overturned and the age of
   its oldest item (m1.s1). The four-layer stack cap already limits how far
   work runs ahead of a sitting.
3. **A rollback counts only if it's easy.** Google CRE's guidance is
   "reversible" only when a revert alone undoes it, so the test in m2.s2 is
   literal: revert the squash and nothing else.
4. **GitHub native stacks are no longer a preview-only, UI-only feature.**
   GitHub's docs now name REST endpoints to create, extend and dissolve
   stacks, plus a `gh stack` extension. The research agent reported GA
   (October 2026); the docs page itself doesn't say, so treat GA as
   unverified. git.md's "in preview; the Owner turns a chain into one" text
   is stale (m2.s3). The Owner has used native stacks, including in
   orchestrated plans, and they worked, so a stack the rules call for is
   native (Q4).
5. **Copilot's coding agent can never merge its own PR.** That's a stricter
   default than ours. Our root merges only in a repo whose Owner added
   `Merge deploys:`. Nothing changes, but the opt-in stays the Owner's.

**Skills worth borrowing from, none adopted wholesale:**

- `zskills` `/run-plan` (github.com/zeveck/zskills-dev): phased plan runs
  with a fresh-context verifier.
- `overnight-workflows` (github.com/wan-huiyan/overnight-workflows): an
  Owner-approved Phase 0, the same idea as S0, and stacking so the night
  doesn't wait on a merge.
- GitHub's `gh-stack` agent skill.

No Anthropic skill gates auto-merge. Ours stays the gate script.


## Shape

New files:

- `plugins/personal/skills/personal-unattended/SKILL.md`: the rules and the procedure for sittings and preflight, which the plan skills and orchestrate delegate to (m1.s1)
- `plugins/personal/skills/personal-unattended/reference.md`: the sitting page's rows, the forecast and sitting-step formats, and worked examples (m1.s1)
- `plugins/personal/skills/personal-unattended/scripts/sitting_facts.py`: PR facts for ordering, with no verdicts (m1.s2)
- `plugins/personal/skills/personal-unattended/tests/test_sitting_facts.py` and fixtures (m1.s2)
- `plugins/personal/skills/personal-plan-orchestrate/tests/` a sitting-step fixture and test (m1.s2)

Modified:

- `plugins/personal/skills/personal-standards/standards/solo.md`
- `plugins/personal/skills/personal-standards/standards/review.md`
- `plugins/personal/skills/personal-standards/standards/git.md`
- `plugins/personal/skills/personal-plan/SKILL.md`
- `plugins/personal/skills/personal-plan/reference.md`
- `plugins/personal/skills/personal-plan-tag-tiers/SKILL.md`
- `plugins/personal/skills/personal-plan-change/SKILL.md`
- `plugins/personal/skills/personal-plan-orchestrate/SKILL.md`
- `plugins/personal/skills/personal-plan-orchestrate/changes.md`
- `plugins/personal/skills/personal-plan-orchestrate/checkin.md`
- `plugins/personal/skills/personal-plan-orchestrate/start.md`
- `plugins/personal/skills/personal-plan-orchestrate/waves.md`
- `plugins/personal/skills/personal-plan-orchestrate/prs.md`
- `plugins/personal/skills/personal-plan-orchestrate/file.md`
- `plugins/personal/skills/personal-ship-it/reference.md`
- `plugins/personal/README.md`
- `plugins/README.md`
- `specs/README.md`
- `agents/Makefile` (guess: wiring the new tests into `make test`)

## Execution

Recommended: personal-plan-orchestrate, Opus high. One repo, 4 PRs split by merge (one Owner-held PR with the new skill and its script, then three root-mergeable prose PRs that delegate to it), 14 steps: 1 [deep], 11 [exec], 1 [fast], and 1 untagged sitting, no [xdeep] (rule 2).

- m1.s1 is [deep] because it designs the rules and the sitting procedure; the rest apply that design.

Runner-up: this session with subagents, Opus high, if the three prose PRs fold into one (the merge forecast is the same for one PR or three).

Chosen: personal-plan-orchestrate, Opus high (2026-12-09)

## PRs

| # | PR | Branch | Base | Steps | Tier, risk | State | Driver |
|---|---|---|---|---|---|---|---|
| 1 | [#226](https://github.com/GaryRudolph/public/pull/226) | `feature/m1-personal-unattended` | `main` | m1.s1-s3 | `[check]` | merged, `9a10ae5`, taken in by #227's squash merge in native stack 228 | session_01BNKwNbNnxVMGKsuYxGXf72 |
| 2 | [#230](https://github.com/GaryRudolph/public/pull/230) | `feature/m2-unattended-standards` | `main` | m2.s1-s4 | `[check]` | merged, `0e1a3ab`, by the Owner at S1 (C6) | session_01BNKwNXeApeAHsNzrqUgUjW |
| 3 | [#229](https://github.com/GaryRudolph/public/pull/229) | `feature/m3-unattended-plan-time` | `main` | m3.s1-s3 | `[check]` | merged by root, `506ab31`, carved out: plugins/personal/README.md, personal-plan-change/SKILL.md, personal-plan-orchestrate/changes.md, personal-plan-tag-tiers/SKILL.md, personal-plan/SKILL.md, personal-plan/reference.md | session_01BNKwNXjLcyt6sfwWdUKSLJ |
| 4 | [#227](https://github.com/GaryRudolph/public/pull/227) | `feature/m4-unattended-run-time` | `feature/m1-personal-unattended` (native stack) | m4.s1-s4 | `[check]` | merged, `58a6884`, by the root on the Owner's order (C3), squash through `merge-async` | session_01BNKwNboYEzGTuusHautJUP |
| 5 | - | `run/unattended-runs` | `main` | - | `[skim]` | - | |

Merge forecast (this repo: `Merge deploys: dev`, `Merge prose rules: yes`):

- PR 1: Owner, at S1. It adds a new `SKILL.md` (its frontmatter is on the
  floor), a script, tests for it and for `plan_state.py` and `merge_gate.py`,
  and `agents/` test wiring. Undo: revert the
  squash.
- PRs 2, 3: root, once PR 1 has merged and each has restacked. Each is a
  two-layer plain chain on PR 1, stacked because it links to the new skill
  (git.md condition 1).
- PR 4: Owner, at S1, as the squash trial. It's a native stack on PR 1,
  and merging it takes PR 1 in with it (m4.s5). If the trial fails, it
  becomes a plain chain and the root merges it. They're
  all Markdown under the prose carve-out, at `[check]`. Undo: revert the
  squash.
- **Why the Owner-held PR is at the bottom here.** PRs 2 to 4 link to the
  new skill, so they can't build without it. Nothing in this run needs
  their merged code before S1, so holding them until the Owner merges PR 1
  at S1 costs no stretch. That's m1.s1's refined rule: an Owner-held base
  only costs something when a later stretch needs the merged code (a dev
  deploy for a live check, another repo, a dependent run).

## Decision log

None open. D1 to D25 are settled and in [`unattended-runs-history.md`](unattended-runs-history.md).

## Deviations

1. **env: no `personal:plan-worker` agent type.** Plan: workers run as the plugin's `plan-worker`, under its worker guard. Reality: this cloud session has no personal plugin loaded, so neither that agent type nor the plugin's hooks (worker guard, card guard, merge_allow) exist here. Did: workers run as `general-purpose` with the brief's limits as the only fence; the root checks each unit's commits and pushes itself.
7. **No main review at the run's end.** Plan: checkin.md runs `personal-codebase-review` incrementally on `main` at the last check-in. Reality: the run reached about $32 of its $32 budget at S1, and a `[deep]` review child would cost several dollars more. Did: skipped it; the four merged PRs (#226, #227, #229, #230) are first in line for the Owner's next scheduled review.

## Check-in queue

None open. C1 to C6 were answered at S1 and are in the history.

## Steps

### ✅ m1 - personal-unattended (done)

Folded into [`unattended-runs-history.md`](unattended-runs-history.md).

- ✅ s1 - [deep] The rules and the sitting procedure: `30ddc50`, PR 1 ([#226](https://github.com/GaryRudolph/public/pull/226))
- ✅ s2 - [exec] The facts script: `526256e`, PR 1 ([#226](https://github.com/GaryRudolph/public/pull/226))
- ✅ s3 - [fast] Docs map entries: `2e5a9c3`, PR 1 ([#226](https://github.com/GaryRudolph/public/pull/226))

### ✅ m2 - The standards point to it (done)

Folded into [`unattended-runs-history.md`](unattended-runs-history.md).

- ✅ s1 - [exec] solo.md: a short Unattended runs section: `0557325`, PR 2 ([#230](https://github.com/GaryRudolph/public/pull/230))
- ✅ s2 - [exec] review.md: reversible without a major rewrite: `9ed2509`, PR 2 ([#230](https://github.com/GaryRudolph/public/pull/230))
- ✅ s3 - [exec] git.md: native stacks when a stack is needed: `92cc93b`, PR 2 ([#230](https://github.com/GaryRudolph/public/pull/230))
- ✅ s4 - [exec] prs.md: the merge-ready sync holds for native stacks: `543612c`, PR 2 ([#230](https://github.com/GaryRudolph/public/pull/230))

### ✅ m3 - Plan time delegates (done)

Folded into [`unattended-runs-history.md`](unattended-runs-history.md).

- ✅ s1 - [exec] personal-plan: `9a660df`, PR 3 ([#229](https://github.com/GaryRudolph/public/pull/229))
- ✅ s2 - [exec] personal-plan-tag-tiers: `9cc7104`, PR 3 ([#229](https://github.com/GaryRudolph/public/pull/229))
- ✅ s3 - [exec] personal-plan-change: `92db6b3`, PR 3 ([#229](https://github.com/GaryRudolph/public/pull/229))

### ✅ m4 - Run time delegates (done)

Folded into [`unattended-runs-history.md`](unattended-runs-history.md).

- ✅ s1 - [exec] checkin.md: `b4f1054`, PR 4 ([#227](https://github.com/GaryRudolph/public/pull/227))
- ✅ s2 - [exec] start.md, waves.md and prs.md: `e9656e5`, PR 4 ([#227](https://github.com/GaryRudolph/public/pull/227))
- ✅ s3 - [exec] prs.md: native stacks: `3906cb5`, PR 4 ([#227](https://github.com/GaryRudolph/public/pull/227))
- ✅ s4 - [exec] file.md, the Phases table, the README: `d122604`, PR 4 ([#227](https://github.com/GaryRudolph/public/pull/227))
- ✅ s5 - Sitting S1: Close: `410eb56`, the closing sitting

## Open questions

- **Q1. Where does it live?** Answered: (a), with the rules in a skill of
  their own, 2026-12-09. A new `personal-unattended` skill holds the rules
  and builds sittings. The plan skills and orchestrate delegate to it, as
  they do to `personal-walk` and `personal-owner-runbook`. It also runs on
  its own, for sittings over open PRs and preflight before queued sessions.
  This replaces the earlier draft's `sitting.md` and `personal-sitting`.
- **Q2. Check-ins under the profile.** Answered: (a), 2026-12-09.
  Milestone check-ins ask nothing. Items wait for the next planned sitting,
  and only "Nothing can start" pulls one forward. Also asked: each sitting
  shows in the plan as an explicit step. It's an untagged step at the end
  of the milestone it closes, with `Trigger:`, `Items:` and `Unblocks:`, and
  it replaces the `## Sittings` section (m1.s1, m3.s1, m4.s2).
- **Q3. Merges outside a run.** Answered: (a), 2026-12-09. On its own,
  `personal-unattended` only orders the PRs and hands over commands; the
  Owner merges every PR. The gate's authority comes from an approved plan.
- **Q4. GitHub native stacks.** Answered: (b), 2026-12-09, with two
  limits. The Owner has used native stacks, including in orchestrated
  plans, and they work. When to stack doesn't change: only when git.md's
  conditions call for it, with at most four layers. When they do, the stack
  is native wherever the repo allows one, with a plain chain as the
  fallback. GitHub rebases the layers. The gate's `base` refusal is what
  keeps a root merge to one PR, so PR 1 tests it (m1.s2, m2.s3, m4.s3).
  Squash merge must keep working, one squash commit per PR. GitHub
  documents squash for stacks, but not whether a one-click merge of several
  layers lands one squash commit per PR, so S1 tries it on PR 4 before the
  rules merge (m4.s5).
