# Waves

A **unit** is the work one worker or child does and hands back: usually one
PR's steps, sometimes a single step. A **wave** is every unit that can start
now. The root starts every unit it can and never holds one unit back to
watch another; children are the exception, paced by
[Runner pools](#runner-pools). The rule it applies is the table in
[solo.md](../personal-standards/standards/solo.md#how-the-root-runs-a-wave);
this file is how to apply it.

Contents: [What can start](#what-can-start) · [How a unit runs](#how-a-unit-runs) ·
[The default for a plan with several PRs](#the-default-for-a-plan-with-several-prs) ·
[Worktrees](#worktrees) · [Runner pools](#runner-pools) ·
[Starting a child](#starting-a-child) · [When a unit returns](#when-a-unit-returns)

## What can start

A unit can start when all of these hold:

- **Its steps are `todo` and what they depend on is `done`.** Code in a PR
  that is merge-ready but not merged is no reason to wait: stack on it
  ([`prs.md`](prs.md) "Stacks"). A step that depends on an open decision is
  `parked` with its queue item.
- **Its files don't overlap a running unit's.** Take a unit's files from its
  steps' text and the plan's Shape section
  ([plan-tagging.md](../personal-standards/standards/plan-tagging.md#shape)).
  For a running unit, also read what it has pushed: `git diff --name-only
  <base>...origin/<branch>`. Hot files count
  ([git.md](../personal-standards/standards/git.md#hot-files)). Units that
  overlap run one after the other.
- **The repo's own rules allow it** ([`start.md`](start.md) step 6).

## How a unit runs

| Way | Use it when | It costs |
| --- | --- | --- |
| The root itself | The unit is small: its brief would be longer than the work, in files the root has already read. Or it sits on the root's own tier and needs what only the root holds, the Decision log and the view across PRs | Root context: every line it reads is read again at each later wake |
| A subagent on the tier's model, in a worktree | The root needs the result to choose what runs next, the unit fits one context, and nothing about it has to outlive the root's container | A start of seconds and a summary in the root's context. It dies with the root's container |
| A child session on the tier's model | The unit has to run while the root sleeps: it ships a PR through CI and reviews, runs for hours, lives in another repo, or needs `ultracode` (an audit-shaped `[xdeep]` step, [plan-tagging.md](../personal-standards/standards/plan-tagging.md#xdeep-upgrade-checklist)) | A cold start ([session-handover.md](../personal-standards/standards/session-handover.md#session-lifetime-and-context) has the figure), its own container and branch, a check at every wake and an archive at the end. On a shared pool, a runner it may wait hours for ([Runner pools](#runner-pools)) |

A step whose output is a decision or a design note, with no code, has no
PR. The root runs it, on its own tier itself and otherwise in a subagent
that returns the note, and writes the result into the file, where the steps
that apply it read it.

## The default for a plan with several PRs

**One driver per PR.** For each PR in the wave the root starts one child
session on the `[exec]` row of the table in
[session-handover.md](../personal-standards/standards/session-handover.md#handing-work-to-another-session),
on a branch the root names. The driver sends each of its steps to a subagent
on that step's tier, opens the PR, runs
[`personal-ship-pr`](../personal-ship-pr/SKILL.md) to merge-ready and ends
there: it reports, unsubscribes, and the root archives it
([`briefs.md`](briefs.md) "Driver prompt"). One child per PR gives each PR
one assigned branch and keeps every CI and review event off the root and
off the costlier models while the PR is built.

**Why it ends instead of waiting for the merge.** A driver parked on its
subscription holds a runner for hours, and on a capped pool that starves the
children queued behind it. The cost of ending: nothing watches the PR from
merge-ready on. The root finds an Owner's merge, a conflict or a red check at
its next wake, restacks what is mechanical itself
([`prs.md`](prs.md) "Stacks") and starts a replacement driver for anything
that needs a build or an answer, which is a cold start and a place in the
queue for a runner. The alternative, the root shipping every PR itself, puts
every CI and review event on the Opus root and costs more wakes; it is the
fallback below, not the default.

**Build without the driver** when one of these holds:

- the PR's steps are small or on the root's tier, by the table above: the
  root builds them in a worktree of the PR's branch;
- their result decides what the next wave is, so a subagent in this turn
  beats a child's cold start;
- the harness has no child sessions;
- the pool is tight: [Runner pools](#runner-pools) says when.

Push the commits to the PR's branch, then start the driver with the prompt's
"the steps are built" line: it only ships. Where the harness has child
sessions and the pool has runners, a PR gets its driver, so the subscription
never lands on the root. Where it hasn't, the root ships the PR itself with
[`personal-ship-pr`](../personal-ship-pr/SKILL.md), as the adapter's
workstation case does.

## Worktrees

The root's checkout stays on the run branch, so no unit works in it
([solo.md](../personal-standards/standards/solo.md#sessions-and-worktrees)).

- **Every subagent gets its own worktree**, from the root and from a driver
  alike. The adapter has the call.
- **The brief names the base.** A harness worktree may start from the
  default branch, not from the branch the unit builds on, so the worker's
  first command fast-forwards to the base the brief names.
- **Work the root does itself** goes in a worktree it adds for the PR's
  branch beside the checkout
  ([git.md](../personal-standards/standards/git.md#worktrees)), and removes
  after the push.
- **On one machine, at most two units run their checks at once**, fewer on a
  small runner. A test that times out under load is rerun, never loosened.

## Runner pools

A pool's runners are the operator's, shared with the Owner's other runs, and
the count can change. `mac-vm-gary` has 4, shared: an example, and even that
number can't be relied on. The root never assumes a runner per child, so a
wave's size is not the number of children it starts. A child with no runner
sits `PENDING` (seen 2026-12-07: six of seven children on that pool, 12
hours).

- **One at a time, three live at most.** Live means started and not yet
  archived. Start one child, then check it once with the adapter's call: a
  child already past `PENDING` (running) lets the next start in the same
  turn. One still `PENDING` is recorded with its start time, the one
  fallback wake is set about 10 minutes out (not 90) and the turn ends: the
  next start waits for that wake. The root never polls or sleeps for it.
- **A unit past the cap stays `todo`** until a live child ends. It starts
  then, or runs as a subagent when "How a unit runs" puts it there.
- **A child `PENDING` for about 20 minutes** stops all further starts.
  The root says so in its own chat, in one line (the pool if it knows it,
  the child, how long): the Owner reads it there and can restart runners.
  It records a Deviation, then goes on with every unit that has no child,
  building in subagents and shipping those PRs itself. It leaves the
  pending child and its unit alone: that child may still get a runner. Only
  once nothing else is left to do, or when the Owner says, does it take the
  unit over, and it archives the pending child first so two sessions never
  build one branch. A child that gets its runner later returns the root to
  one-at-a-time starts for what is still `todo`.
- **`create_session` denied**, or no child able to get a runner at all: the
  same, from the first unit. The run builds in subagents, ships its PRs
  itself and records one Deviation.
- A child that started and disconnected is "Checking a child"'s
  replacement, which waits its turn under the same two rules.

## Starting a child

1. Cut the PR's branch from its base and push it, without touching the
   checkout: `git push origin <base commit>:refs/heads/<PR branch>`. The
   base is the default branch's head, or the lower PR's for a stacked one.
   A child can only start from a revision the remote has, and the file then
   holds each PR's branch before its driver reports.
2. Check [Runner pools](#runner-pools): fewer than three live, and no child
   `PENDING` past the threshold. Otherwise the unit waits or the root builds
   it.
3. Start it on that branch with the adapter's call and the prompt from
   [`briefs.md`](briefs.md).
4. Record it ([`file.md`](file.md)): the row's `Driver`, the steps
   `running`.
5. Leave (`SKILL.md` "Every wake" step 5). The root never waits on a child
   inside a turn.

## When a unit returns

1. **Read the summary and `git log --stat <base>..<unit branch>`**, not the
   whole diff. The root reviews no lines ([`prs.md`](prs.md) "Review
   layers").
2. **Check what the summary claims** against the branch: a commit for each
   step, the checks it says passed, files inside the unit's scope, a
   one-line reason for any new file the Shape section lacks.
3. **Push at once**: `git push origin <unit branch>:<PR branch>`,
   fast-forward only. A lost container then costs at most the unit in
   flight.
4. **Record it** ([`file.md`](file.md) "After each event"). Each call the
   worker made that the plan didn't goes through
   [`rubric.md`](rubric.md): kept and logged, or undone now.
5. **Not done.** Run one more unit on the same tier with the failure quoted.
   A second failure moves the step one tier up
   ([plan-models.md](../personal-standards/standards/plan-models.md#model-picker),
   "Escalate by model, not effort"), logged as a decision. A third, or a
   step-up that would cross the budget, parks the step: the root looks for
   the cause itself, and a failure it can't attribute stops the line.
6. **A broken limit** (a push, an edit outside the worktree, an outward
   command): what left the machine decides. Nothing did: discard the unit
   and run it again. Something did: stop the line with a `one-way` item
   that says what.
