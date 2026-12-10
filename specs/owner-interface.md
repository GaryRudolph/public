# Owner interface

Status: done 2026-12-10, all steps built; the PR waits for the Owner's merge. Owner: needed, merge. Branch: `claude/great-ride-somi4j`.
Run branch: none (Execute: the task branch this plan is committed on)
Root: none yet
Handle: dipper
Budget: about $11 for the run (API-equivalent). Spent: about $16 (the session; over budget: the walk resent a large context each turn, and two cold-scoring subagents).

## Goal

Write down why the agent standards exist, so that every rule can be tested
against that purpose and agents can tell a rule that earns its place from
bureaucracy. The purpose has three goals: cut the Owner's cognitive load at
the agent/Owner interface; build trust in the what (and sometimes the how)
before execution, with validation at the points where the Owner can still
shape the work cheaply; and encode how the Owner builds things
(architecture, recipes) so work lands right the first time. A rule earns
its place when it lowers the Owner's net involvement through one of the
three: Minimal Viable Bureaucracy for agents. What an agent proposes for the
product stays simple, at the scale one engineer builds and keeps running
alone.

Done means: the principle sits in `core.md`; every agent-to-Owner touch is
one of three kinds with a fixed shape (FYI, decision, action), the FYI
checkpoint being new; reversible work keeps going outside runs too, with
FYI checkpoints instead of a pause after every step; specs say where the
work is going (`## End state`) and build toward it in widening order; and a
`personal-mvb` skill audits any rule against a rubric and gives a keep,
change, cut or test verdict, required for rule changes in this repo.

## End state

Known: partial
Where this goes: every rule in the stack has passed `personal-mvb`, and the
Owner touches a session only through the three shapes. The standards get
shorter over time, as audits cut what agents do by default and rules that
cost more involvement than they save.
Reuse goals: the `personal-mvb` rubric is the one test for any process
change, in this repo or an organization's standards; the FYI template is
the one shape every skill uses for a non-blocking update.
Built for it now (under ~10% extra): the rubric lives in the skill's
`reference.md`, so another repo's standards can cite it.
Deferred, with trigger: the open `test` verdicts, each settled by its first sample: reversible-means-go and the per-step FYI (the next five ad-hoc task-branch sessions: more than about one redirect or revert in five pauses at shape-fixing steps only), the FYI checkpoint template, widening order and End state (the next three plans: no reply to a checkpoint, an unchanged first milestone or an End state that changes no step cuts it), core.md's readability, consistency and comments lines (one feature built with and without them), "Verify git email" (agent commits' emails since 2026-04), and "Read the doctor" (one runner session in a repo whose doctor fails); a full audit of the existing standards (the rest of
the standards beyond `core.md`, once m3.s3 shows the rubric holds up); a measured,
with-and-without eval per rule (when a `test` verdict comes up on a rule
that costs the Owner touches).

## Shape

Creates:
- `plugins/personal/skills/personal-mvb/SKILL.md` — no skill audits rules today; one new skill
- `plugins/personal/skills/personal-mvb/reference.md` — the rubric and worked examples, kept out of the always-listed skill body
Modifies:
- `plugins/personal/skills/personal-standards/core.md`
- `plugins/personal/cursor/rules/personal-core.mdc` (generated)
- `plugins/personal/skills/personal-standards/standards/collaboration.md`
- `plugins/personal/skills/personal-standards/standards/plan-execution.md`
- `plugins/personal/skills/personal-standards/standards/plan-tagging.md`
- `plugins/personal/skills/personal-standards/standards/solo.md` (guess)
- `plugins/personal/skills/personal-standards/standards/documentation.md`
- `plugins/personal/skills/personal-plan/SKILL.md`
- `plugins/personal/skills/personal-plan/reference.md`
- `plugins/personal/README.md`
- `plugins/README.md`
- `plugins/personal/skills/personal-standards/standards/README.md` (guess)
- `AGENTS.md`

## Execution

Recommended: this session, Opus high (m1.s1, m1.s2, m1.s3, m3.s1 and m3.s3 are [deep]: each is a judgment about how agents should behave). One repo, one PR, 7 steps, no [xdeep] (rule 1: lands as one PR).
Runner-up: this session with subagents, m2.s1 and m3.s2 on Sonnet high, if the [deep] steps leave the context heavy.
Chosen: this session (Execute), Opus high (2026-12-09)

## Steps

### ✅ m1 - The principle and the touch shapes (done)

Agents read why the standards exist, touch the Owner in three fixed
shapes, and keep going on reversible work.

#### ✅ s1 - [deep] Purpose statement in core.md (done)

A short section near the top of `core.md` (about five lines): the three
goals, the net-involvement test (a rule earns its place by lowering the
Owner's net involvement through one of them), and that product proposals
stay simple at solo-engineer scale (solo.md). It replaces nothing; trim
any `core.md` line it makes redundant. Regenerate the Cursor rule (`make -C
agents cursor-core-rule`). Done when `make -C agents -j4 -O validate test`
passes and the section reads in under 30 seconds.

#### ✅ s2 - [deep] Three touch kinds and the FYI checkpoint (done)

In `collaboration.md`, a section on the three ways an agent touches the
Owner, as a table: FYI (no reply needed, rides 🔄), decision (❓, the walk
item layout from `personal-walk` "Each item" for any decision, not just in
walks) and action (🛑, a runbook page from `personal-owner-runbook` for
three or more commands). Add the FYI checkpoint template:

    FYI checkpoint: <step>
    Built: <what exists now, link>
    Shape choice: <the call later work builds on>
    Locks in: <what gets expensive to change after the next step>
    Redirect now costs: <small>; after <next step>: <larger>
    Continuing with: <next step>. Reply to steer; I won't wait.

In `core.md` "Say where a session stands", one clause: an FYI rides the
🔄 line and never changes the emoji. A reply to an FYI is a change to the
work in hand, applied without re-asking. Done when the three shapes are in
one place and `core.md` points at it.

#### ✅ s3 - [deep] Reversible means go, outside runs (done)

Per Q1. Change `core.md` "Wait for approval" so that a session on a task
branch keeps going through reversible steps and informs as it goes: an FYI
checkpoint where the plan or the work fixes a shape, and in ad-hoc work
with no plan, a short FYI after each step (what changed, its commit, what's
next), never a pause. It stops only for solo.md's
stop-the-line list (one-way actions, security boundaries) or a decision (a
contract, design or security call, scope beyond the ask). Fail closed on
questions stays as it is. Align `plan-execution.md` "STOP gate semantics"
(the "A session with neither keeps pausing" sentence) and
`plan-tagging.md` "Driver fit" ("pausing after each step"). `Done when`
stays as the definition of done, no longer the permission to run. Done when
no standard still says a session pauses after every reversible step, and
`make -C agents -j4 -O validate test` passes.

### ✅ m2 - End state and widening order (done)

Specs say where the work is going and build toward it from the narrowest
working slice.

#### ✅ s1 - [exec] End state section and widening order (done)

Add `## End state` to the skeleton in `personal-plan/reference.md`,
between Goal and Shape, in the form this file uses (Known, Where this goes,
Reuse goals, Built for it now, Deferred with trigger), and a bullet in
`personal-plan/SKILL.md` step 2: with a known end state, each step that
could serve a reuse goal says whether that costs under about 10% more, then
builds it or defers it with its trigger; with `Known: no`, the plan builds
in widening order. In `documentation.md` "Implementation Milestones",
define widening order (the first milestone is the narrowest end-to-end
slice that works; each later one widens it with more cases, inputs or
surfaces, never a horizontal layer) and a step's optional `Checkpoint:`
line, where the session posts an FYI checkpoint. Done when
`make -C agents test-orchestrate` passes (`plan_state.py` reads the
skeleton) and this file's own End state matches the skeleton.

### ✅ m3 - personal-mvb (done)

A skill that audits a rule against the principle and says whether it
stays.

#### ✅ s1 - [deep] Write the skill (done)

`personal-mvb/SKILL.md` restates the `core.md` principle in two lines,
then runs the rubric from `reference.md` on a rule, a skill, a proposed
change or a diff, and gives one verdict per rule: keep, change (with the
change), cut, or test (with how to test it). The rubric, each item scored
pass, fail or unknown with its evidence:

1. Goal: which of the three goals it serves. None: cut.
2. Default: whether agents would do it anyway without the rule, with
   evidence (a session or PR where the default fell short). No evidence:
   test.
3. Net involvement: Owner touches it adds per unit of work against the
   touches and rework it saves. Net positive: change or cut.
4. Shape: a template, check or script, or a broad declaration that could
   be one. A declaration that could be structure: change.
5. Cost: always loaded or on demand, the maintenance it brings (tests,
   README rows), and overlap or conflict with other rules.
6. Simplest form: whether it could be smaller, merged into an existing
   rule, or moved on demand.

The verdict comes from the scores, as `reference.md` tabulates: a fail on
1 or 3 is never keep. The output is phone-sized: one line per rule, the
detail in a table. Per Q3, user-invoked (`disable-model-invocation: true`,
so `/personal-mvb` and no listing in every session), with a description
naming "is this rule worth it", "audit this rule", "MVB check"; where a
rule requires it, the agent reads its `SKILL.md` and follows it, as
`personal-plan` does `personal-plan-tag-tiers`. Add its section to `plugins/personal/README.md`, its row in
`plugins/README.md` "Skills", its entry in `core.md` "On demand", and to
`AGENTS.md` a line that whenever a new skill or rule is proposed, or one
under `plugins/` is changed (in chat, a plan or a PR), `personal-mvb` runs
on that proposal before it is written, and its verdict goes in the review
guide. The skill's default scope is the proposal or the diff in front of
it, never the whole repo; a sweep (like s3's) runs only when the Owner asks
for one.
Done when `make -C agents -j4 -O validate test` passes (it fails until both
README entries exist).

#### ✅ s2 - [exec] Check the rubric on known cases (done)

Run `personal-mvb` on three fixtures and record the verdicts in the PR
description: the retired baton pass (from git history; expected cut, since
it added an Owner touch per handoff and saved none), the status emoji
(expected keep: goal 1, fewer touches), and each rule m1 and m2 added. A
fixture that comes out wrong means the rubric is wrong: fix `reference.md`,
not the verdict. A change or cut verdict on one of this plan's own rules
is applied in this PR if reversible, else raised as a decision. Done when
both fixtures match and every rule this plan added has a verdict.

#### ✅ s3 - [deep] Audit core.md (done)

Per Q2, after s2 passes. Run `personal-mvb` on every rule in `core.md`.
Where a verdict looks wrong or the rubric has nothing to say about a rule,
fix the rubric in `reference.md` (a missing criterion, a weight, a worked
example) and re-run the rules it touches, noting each rubric change in the
PR. Keep verdicts need nothing. Each change or cut verdict is a design call
(Q1), so it goes to the Owner as a walk item through `personal-walk`, one
per turn, and is applied on the answer. Done when every `core.md` rule has a
verdict, the walk has ended, the answers are applied, and `make -C agents
-j4 -O validate test` passes.

## Open questions

- **Q1. Reversible means go: how wide?** (a) Every session on a task branch (Recommended): reversible steps continue with FYI checkpoints; stops only at stop-the-line items and decisions. The widest cut in Owner touches; you lose the chance to redirect between steps of a small session, which the checkpoints replace. (b) Only sessions with a plan or a `Done when` line: today's rule, plus FYI checkpoints. (c) Opt-in per repo through its `AGENTS.md`.
  Answered: (a), 2026-12-09. Note: "even in ad-hoc work it needs to inform as it goes." s3 adds a short FYI after each step in ad-hoc work.
- **Q2. personal-mvb scope in this run.** (a) Build it and check it on the fixtures and this plan's own rules (Recommended): proves the rubric before trusting it with cuts. A full audit of the standards is the next run, with its own plan. (b) Also audit every rule in `core.md` in this run: more value now, but a larger PR and verdicts from an untested rubric.
  Answered: (a) then (b), 2026-12-09. Note: "Do a pass on a, make sure that works right. Then let's do it on core.md as we will find tweaking or missing rules in the skill." m3.s3 added.
- **Q3. Who invokes personal-mvb?** (a) The model may invoke it, and `AGENTS.md` requires it on rule changes in this repo (Recommended): the check happens without you remembering to ask. (b) User-invoked only (`disable-model-invocation`): no surprise audits, but it runs only when you call it.
  Answered: both, 2026-12-09: user-invoked (no listing cost, no unprompted audits), and `AGENTS.md` requires it on rule PRs, where the agent reads and follows its `SKILL.md`. Owner, same day: audited when a new skill or rule is proposed, not the entire repo each time.
