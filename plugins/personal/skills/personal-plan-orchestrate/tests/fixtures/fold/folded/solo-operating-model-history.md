# The n=1 operating model: history

Finished milestones folded out of [`solo-operating-model.md`](solo-operating-model.md) at its check-ins. Ids are the run's own:
a `D`, `C` or deviation number here is never reused there.

## Steps

### ✅ m1 - Standards (done)

#### ✅ s1 - [deep] Write `standards/solo.md` and the core.md bullets (done)
State: done `a4ff0e3`, PR 1. solo.md and the core.md bullets, by an Opus subagent.
The operating model above; core.md gets "Optimize for the Owner's time",
"Size the ask", the monorepo default, and the rewritten Queue sessions,
approval, walk and merge bullets; Cursor rule regenerated.

#### ✅ s2 - [exec] Apply conflicts 1-23 to the standards files (done)
State: done `632a36b`, PR 1. Conflicts 1-22 across the standards; 23 went to the walk (D13).
Link back to solo.md rather than restating it.

#### ✅ s3 - [fast] Docs map and validation (done)
State: done `4bb8396`, PR 1. The docs map, by a Haiku subagent; review fixes `d77c02c`.
standards/README.md, plugins/README.md examples, README.md, `make -C agents
-j4 -O validate test`.

### ✅ m2 - Orchestrator and walk (done)

#### ✅ s1 - [xdeep] Redesign `personal-plan-orchestrate` around the milestone file (done)
State: done `db01951`, PR 2. The skill rebuilt around this file, by a Fable xhigh subagent.
The worth-orchestrating call, per-wave choice (self, subagent, child session),
worktree per unit, start and crash-resume from the file, the per-PR Sonnet
driver, review layers, check-in walk, child checks at each wake, child
archive, merge-train's rubric folded in.

#### ✅ s2 - [exec] Scripts and tests (done)
State: done `bb0aae8`, PR 2. `merge_gate.py` with 49 tests, `plan_state.py` as the file parser, the gate-era scripts deleted.
Every orchestrate script that encodes today's gates (`plan_state.py`,
`wave_end.py`, `worker_guard`, `reviewer_guard`, `orchestrate_gate`,
`check_wave`, `cost_table`, `token_tally`): keep, change or delete each, with
tests. Add the merge-gate script (path risk floor, GitHub facts, deploy
check) with a test per refusal.

#### ✅ s3 - [exec] `personal-walk` (done)
State: done `fef4d8f`, PR 2. `personal-walk`; the codebase review walks itself, no card.
Rename and generalize review-walk; `personal-codebase-review` calls it.

#### ✅ s4 - [deep] `personal-plan` (done)
State: done `efcddc0`, PR 2. The planning entry skill, by an Opus subagent.
The entry skill: spec with milestones, tier tags through
`personal-plan-tag-tiers`, the Owner's review, the Execute or Orchestrate
call, "Start the orchestrator now?", the fresh session, then 🏁.

#### ✅ s5 - [exec] Retire what's folded in (done)
State: done `459c574`, PR 2. model-tiers, merge-train and plan-markers.md gone; ship-pr's baton stripped.
Delete `personal-plan-model-tiers` and `personal-merge-train` (and
`personal-plan-segment` if unused); strip ship-pr's baton and recheck paths;
`card_guard.py` if it only served session-per-PR; plugin README rows.

#### ✅ s6 - [exec] Align the skills m1's standards contradict (done)
State: done `a1fc94c`, PR 2. tag-tiers, ship-pr and the Copilot template aligned; review fixes `56f5c9e`.
Follow-up from m1 (D5): `personal-plan-tag-tiers`' mode ladder and
ultracode rule, `personal-ship-pr`'s "Pause after each step" citation and
merge text, `personal-repo-baseline`'s Copilot security line (conflict 14).

### ✅ m3 - Repo shape (done)

#### ✅ s1 - [exec] `personal-new-project` scaffolds a monorepo (done)
State: done `2547b50`, PR 3. Repo shape first, a per-language workspace layout, a runbook template.
Workspace layout per language, import-clean `oss/` packages, and a short
runbook for the day CI time hurts (affected-only CI) and the day a package
goes public (subtree split or Copybara).

## Decision log

- **D1, reversible: run branch `run/solo-operating-model`.** The harness
  surfaced no assigned branch to this root, so it cut the spec's fallback
  name. Undo: rename the branch and the Status line.

- **D2, reversible: one child session per milestone PR, a Sonnet high
  driver that sends each step to a subagent on its tier's model.** Section 2
  has a builder on the tier's model plus a Sonnet driver per PR; merging the
  two into one Sonnet session per PR keeps one assigned branch per PR (the
  runner opens PRs reliably only from one) and keeps the subscription off
  Opus and Fable. Undo: start separate builder and driver sessions.

- **D3, reversible: m2 and m3 stack on m1's PR once its PR review is done,
  and run in parallel with each other.** m1 rewrites core.md and the
  standards both cite; it touches agent rules, so it waits for the Owner, and
  section 5 says stack rather than park. Its `[study]` review finishes first
  (section 2). Undo: rebase either onto `main` after m1 merges.

- **D4, reversible: children's branches set with `outcome_branch`.**
  session-handover.md says leave it out for new work; this runner didn't
  surface the root's own assigned branch, so naming it is the only way the
  root knows each PR's branch before the child reports. Undo: none needed.

- **D5, reversible: m1's follow-ups become m2.s6.** m1's child found skills
  its standards now contradict (`personal-plan-tag-tiers`' mode ladder,
  `personal-ship-pr`'s "Pause after each step" and "never merges",
  `personal-repo-baseline`'s "security issues are always blocking"). They
  are skill edits, m2's ground, so they joined m2 as a step rather than a
  card or a new PR. Undo: split s6 into its own PR.

- **D6, reversible: m2 fills in the names m1 left as roles.** Undo: restore the role wording; PR 2. m1 wrote "the
  planning entry skill", "the walk skill" and "the merge-gate script" so its
  PR passes validation without skills that don't exist yet; m2.s2-s4 name
  them in core.md and solo.md when they create them.

- **D7, reversible: m2 doesn't touch the allowlist.** Undo: none needed; D13 later answered it. Conflict 23 widens
  unprompted permissions; m1's child declined it as a security boundary and
  the root agrees, so it's check-in item C1, not a step.

- **D11, reversible: m1's own decisions** Undo: per item in #194's "Decisions to confirm"; PR 1. (in #194's "Decisions to confirm"; confirmed by D16):
  STOP, Kickoff, token and cost sections kept with "inside a run, solo.md
  wins" notes instead of deleted (m2.s5 now deletes what only the retired
  skills used); secrets and release/version files added to the risk floor,
  and "until the gate script exists, nothing clears"; "a yes to a kickoff
  proposing unattended" dropped from "Wait for approval"; `run/<topic>` in
  core.md and git.md branch naming, the approved spec as the run branch's
  first commit; audit-shaped `[xdeep]` steps run as a child session with
  `ultracode`; "Pause after each step" folded into "Wait for approval", and
  the walk bullet renamed "Walk decisions one item at a time".

- **D12, reversible: m3's own decisions** Undo: per item in #195's "Decisions to confirm"; PR 3. (in #195's "Decisions to confirm"; superseded in part by D17):
  import-clean proved by a `check-oss` target that builds each `oss/`
  package alone from a copy; `oss/` packages standalone with their own
  lockfile, no workspace inheritance; directories only when the product has
  something for them; layout names `services/`, `apps/`, `packages/`,
  `oss/`; affected-only CI suggested past about 10 minutes median to green;
  the runbook prefers subtree split unless the monorepo must stay the
  source of truth, then Copybara.

- **D10, reversible: the root restacked PR 2 and PR 3 itself.** Neither
  child woke when #194 merged. Section 2 has the root resolve mechanical
  conflicts at restack, and waking PR 2's 424k-context driver to do it
  would cost more than the root doing it. `restack.py` onto the squash,
  as a merge commit, fast-forward pushes; PR 2's two conflicts with #196
  (`agents/Makefile` test lists, `specs/README.md` rows) kept both sides;
  Cursor rule regenerated; `make -C agents -j4 -O validate test` green.
  The diffs against `main` are unchanged, so no new review round. Undo:
  reset either branch to its pre-restack head (`56f5c9e`, `2547b50`).

- **D8, reversible: m3's recommended test for the `check-oss` recipe is
  m3.s2, parked until PR 2 merges.** It edits `agents/` beside m2's changes,
  so running it now would collide. Undo: drop the step.

- **D9, reversible: no restack for #196.** `#196` (personal-owner-runbook,
  outside this run) merged to `main` at 05:10 UTC and touches core.md,
  documentation.md and both plugin READMEs. The root checked: main merges
  into PR 1 with no conflict, the regenerated Cursor rule matches, and
  `#196`'s core.md change is one additive bullet. PR 1 stays as is (core.md
  "merge `main` in only on a conflict"). Undo: merge `main` in.

- **D14, one-way (Owner, 06:21 UTC): merge PR 1 alone (C2).** The Owner merged #194 before PR 2, rather than back to back.

- **D15, one-way (Owner, 06:32 UTC): merge PRs 2 and 3 (C3).** After the root's restack (D10).

- **D16, reversible (Owner, 06:58 UTC): confirm m1's decisions (C4).** Undo: as D11. D11 stands.

- **D20, reversible (Owner, 07:10 UTC): confirm m2's decisions (C8).** Undo: per item in #197's "Decisions to confirm"; PR 2. Root merges opt in per repo with `Merge deploys:`; the gate merges itself; and the rest of #197's "Decisions to confirm".

## Deviations

1. **Parent model.** Skill: parent on Sonnet high, Opus reviewer subagent
   for escalations (`parent sonnet`). Spec: root on Opus high, no advisor.
   Did: Opus high root, no escalation subagent.

2. **Kickoff question and mode line.** Skill: a kickoff question (gated or
   unattended) and a Kickoff block with a `mode:` line written into the
   plan. Spec: approving the plan approves the run. Did: no kickoff
   question, no Kickoff block; the session prompt's `Done when` and the
   spec's approval are the go.

3. **Run files.** Skill: `specs/handoffs/plan-{topic}-{word}.md` plus a
   handoff file, Review and Token logs, snapshot files. Spec: the spec's own
   Run sections are the one source of truth. Did: the Run sections only, on
   the run branch.

4. **Dispatch unit and branch.** Skill: one `plan-segment` workflow per wave
   in the parent's working directory, all on one task branch, one draft PR
   at completion. Spec: one PR per milestone, each driven by its own child;
   the run branch never opens a PR until the end. Did: a child session per
   milestone PR on its own branch (the runner opens PRs reliably only from
   a session's assigned branch, git.md); no `plan_state.py`, `check_wave.py`
   or `wave_end.py` (they read a Kickoff-shaped plan this spec isn't).

5. **Who opens PRs.** Skill: workers never take an outward action; the
   parent opens one draft PR at completion. Spec: each PR's driver opens and
   ships it. Did: each child opens its draft PR and runs
   `personal-ship-pr` to merge-ready.

6. **Who starts sessions.** Skill and core.md "Queue sessions": ask the
   Owner "Start N sessions now", then a baton pass between sessions. Spec:
   the plan's approval covers it, only the root starts sessions, no baton.
   Did: started children without asking; children are told never to start
   sessions, cards or scheduled tasks, and to report to the root.

7. **Stacking on a `[study]` PR.** git.md "Stacked PRs" condition 2 forbids
   it before a person approves; spec section 5 and conflict 16 allow it in a
   run. Did: stack m2 and m3 on m1 after m1's PR review finishes.

8. **Scope of this run.** Spec, under Steps: "m2 and m3 run under the new
   model once m2 lands". The Owner's prompt for this run covers m1 through
   m3 now. Did: the prompt.

9. **Merges.** Spec: the root merges what the merge-gate script clears.
   Script doesn't exist. Did: every merge is a check-in item.

10. **Self-wake interval.** Spec: one scheduled self-wake about 90 minutes
    out while a child runs. This runner ends a session after 60 minutes
    with no messages. Did: a self-wake every 50 minutes while children run.

11. **Review per unit.** Skill: one read-only `plan-reviewer` per working
    directory per unit, at the tier's reviewer model. Spec: three layers,
    each once (the worker verifies, `/code-review` in the PR's draft round,
    a main review per check-in). Did: the spec's layers; each child also
    reads its subagents' diffs before building on them.

12. **Follow-ups.** core.md and the skill: an out-of-scope follow-up becomes
    a card. Spec: a step in the file, the root decides. Did: m1's follow-ups
    became m2.s6, m3's became m3.s2 (parked), the allowlist became C1.

13. **Children's reports.** Both finished children reported once, at
    merge-ready, as the spec asks. m1's report was also the root's cue to
    stack m2 and m3 (section 2 has a `[study]` PR finish its review first),
    a use the spec's terminal-states list doesn't name.

14. **Where the money went.** PR 2's child cost $54.05: Fable $28.20 for
    the one `[xdeep]` worker, Sonnet $20.48 for the driver and its Sonnet
    workers, Opus $5.38. The root first read the driver as the main cost
    from its running total; the per-model split corrects that: the Fable
    worker was the largest line. The driver still re-read a context that
    grew to 430k through its subagents' runs (97M cached Sonnet tokens), so
    a driver started after the build, or a builder that ends when its units
    return, would still save most of the Sonnet line.

15. **The root's own file edits.** Two of the root's scripted edits to this
    file missed their anchors silently and dropped sections (the Check-in
    queue and deviations 10-14 were missing from 04:20 to 05:15 UTC, and the
    restore duplicated PR 3's row until 06:35 UTC). A
    file this hot wants edits that fail loudly, or a script that owns the
    Run sections; input for m2.s2.

16. **Main review at the check-in.** Spec: `personal-codebase-review`
    incremental on `main` once per check-in. Nothing from this run is on
    `main` yet, so there was nothing to review; it runs after the merges.

17. **Who restacks.** git.md and ship-pr: the upper PR's session restacks
    when the lower merges, watching the PR below. Spec: the root resolves
    mechanical conflicts at restack. In practice the children never woke:
    a merge of the PR below isn't an event on the upper PR's subscription.
    The Owner noticed the conflicts first. Did: the root restacked (D10).
    Input for the redesign: the root, which sees the whole graph, restacks
    on its own wake after any merge; children don't watch other PRs.

18. **Archiving children.** Spec: the root archives a child once its work
    is in the file. The plugin's archive guard (the old rule, removed by
    #197 but still loaded in this session) refuses until the child's title
    starts with 🏁 and its last status line isn't 📌. Did: once each child
    had reported its PR merged and ended with a 🏁 status line, the root
    set the 🏁 title the child never set (19) and archived it (m1, m2).

19. **Children never retitled.** core.md "Say where a session stands" and
    ship-pr "Status" have every session carry its status emoji in its
    title. None of the three children ever renamed itself: m1's child
    confirmed `set_session_title` was loaded, never called, and its status
    lines (🔄 ⏳ ✅ 🏁) went only to chat. A rule buried in a long standard
    is skipped under a long task. Input for a follow-up: the root sets its
    children's titles from their reports (spec conflict 9 already makes the
    root's status what the Owner reads), or a hook enforces it.

20. **A released child can't take a message.** m3's child had ended its
    turn and its runner was released; the root's restack note queued a
    turn that never started (`spawn_state: stuck`). Its work was done, so
    the root archived it. A root message to an idle child isn't free or
    certain: report-driven state in the file, not pings, is what holds.

21. **The guard changed mid-run.** The plugin resynced from `main` after
    #197 merged, so m3's archive met #197's new guard (work in the file),
    not the 🏁-title one m1 and m2 met. A run that changes its own
    tooling sees both halves.

23. **m3.s2 removed.** D17 removes the `check-oss` recipe it would have tested.

## Check-in items

### C2 Merge PR 1
Kind: merge
Rec: (a) merge PR 1 alone (b) merge PRs 1-3 back to back
Outcome: decided: (a) merge PR 1 alone
Note: D14

### C3 Merge PRs 2 and 3
Kind: merge
Rec: (a) merge both after the root's restack
Outcome: decided: (a) merge both
Note: D15

### C4 m1's decisions to confirm (D11)
Kind: decision
Rec: (a) confirm all (b) revisit some (name them)
Outcome: decided: (a) confirm all
Note: D16

### C5 Where OSS code starts
Kind: decision
Rec: (a) in its own repo, consumed as a published package (b) in the monorepo's `oss/`
Outcome: decided: (a) its own repo
Note: D17

### C8 m2's decisions to confirm
Kind: decision
Rec: (a) confirm all (b) revisit some (name them)
Outcome: decided: (a) confirm all
Note: D20
