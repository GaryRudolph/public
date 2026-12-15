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
[Worktrees](#worktrees) · [Runner pools](#runner-pools) · [Heads](#heads) ·
[Starting a child](#starting-a-child) · [When a unit returns](#when-a-unit-returns)

## What can start

A unit can start when all of these hold:

- **Its steps are `todo` and what they depend on is `done`.** Code in a PR
  that is built (its draft is open and its checks are green) is no reason to
  wait, though it hasn't reached merge-ready or merged: stack on it
  ([`prs.md`](prs.md) "Stacks"). A step that depends on an open decision is
  `parked` with its queue item.
- **It holds no sitting.** An untagged step is never dispatched: a
  `Sitting S<n>` step is the root's, with the Owner, and comes due as
  [`checkin.md`](checkin.md) "Under the unattended profile" says. What it
  `Unblocks:` waits until it is `done`; nothing else waits on it.
- **Its files don't overlap a running unit's.** Take a unit's files from its
  steps' text and the plan's Shape section
  ([plan-tagging.md](../personal-standards/standards/plan-tagging.md#shape)).
  For a running unit, also read what it has pushed: `git diff --name-only
  <base>...origin/<branch>`. Hot files count
  ([git.md](../personal-standards/standards/git.md#hot-files)). Units that
  overlap run one after the other.
- **Its head is free**, when it needs one ([Heads](#heads)).
- **The repo's own rules allow it** ([`start.md`](start.md) step 6).

## How a unit runs

| Way | Use it when | It costs |
| --- | --- | --- |
| The root itself | The unit is small: its brief would be longer than the work, in files the root has already read. Or it sits on the root's own tier and needs what only the root holds, the Decision log and the view across PRs | Root context: every line it reads is read again at each later wake |
| A subagent on the tier's model, in a worktree | The root needs the result to choose what runs next, the unit fits one context, and nothing about it has to outlive the root's container | A start of seconds and a summary in the root's context. It dies with the root's container |
| A child session on the tier's model | The unit has to run while the root sleeps: it holds a PR's subscription, runs for hours, lives in another repo, or needs `ultracode` (an audit-shaped `[xdeep]` step, [plan-tagging.md](../personal-standards/standards/plan-tagging.md#xdeep-upgrade-checklist)) | A cold start ([session-handover.md](../personal-standards/standards/session-handover.md#session-lifetime-and-context) has the figure), its own container and branch, a check at every wake and an archive at the end |

**Lean toward the driver.** The root's context is the run's dearest: Opus,
read again at every later wake for the life of the run. A unit whose result
doesn't decide the next wave, and doesn't need the Decision log, goes to its
PR's driver, which picks its own subagents, even though the driver starts
slower than a subagent would. A pool at its cap or stalled is the exception
([Runner pools](#runner-pools)).

A step whose output is a decision or a design note, with no code, has no
PR. The root runs it, on its own tier itself and otherwise in a subagent
that returns the note, and writes the result into the file, where the steps
that apply it read it.

## The default for a plan with several PRs

**One driver per PR.** For each PR in the wave the root starts one child
session on the `[exec]` row of the table in
[session-handover.md](../personal-standards/standards/session-handover.md#handing-work-to-another-session),
on a branch the root names. The driver sends a step on another tier to a
subagent on that tier's model, builds a step on its own tier itself or in a
subagent, whichever keeps its context leaner, then opens the PR, runs
[`personal-ship-it`](../personal-ship-it/SKILL.md) to merge-ready and holds
the PR's subscription until it merges ([`briefs.md`](briefs.md) "Driver
prompt"). One child per PR gives each PR one assigned branch and keeps every
CI and review event off the root and off the costlier models.

**Build without the driver** when one of these holds:

- the PR's steps are small or on the root's tier, by the table above: the
  root builds them in a worktree of the PR's branch;
- their result decides what the next wave is, so a subagent in this turn
  beats a child's cold start;
- the harness has no child sessions, or the pool is at its cap or stalled
  ([Runner pools](#runner-pools)).

Push the commits to the PR's branch, then start the driver with the prompt's
"the steps are built" line: it only ships. Where the harness has child
sessions and runners come, a PR always gets its driver, so the subscription
never lands on the root. With no driver, the root ships the PR itself.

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

A child holds a runner from a pool for as long as it lives, working or
parked on its PR. A child with no runner sits `PENDING` (seen 2026-12-07:
six of seven children on `mac-vm-gary`, 12 hours). The cap on live children
is the pool's, not the run's; live means started and not yet archived.

| Pool | Live children |
| --- | --- |
| **Fixed**: a set number of runners, shared with the Owner's other runs (`mac-vm-gary`: 4, a count that can change) | Three, started one at a time (the Owner's number for now; raising it is the Owner's) |
| **Per session**: a runner starts for each session and goes when it ends, none idle (`gcp-linux`: a Cloud Run job per session) | No cap. Start them together: a live child bills while it lives, but a run's total is about the same however many run at once |
| Not known, or the root can't name the pool its children start in | As fixed |

- **One at a time on a fixed pool.** Start one child, then check it once
  with the adapter's call: a child already past `PENDING` (running) lets
  the next start in the same turn. One still `PENDING` is recorded with its
  start time, the one fallback wake is set about 10 minutes out (not 90) and
  the turn ends: the next start waits for that wake. The root never polls or
  sleeps for it.
- **A unit past the cap is built in a subagent**, which holds no runner
  ([Build without the driver](#the-default-for-a-plan-with-several-prs)).
  Its PR's ship-only driver starts when a live child ends.
- **A child `PENDING` for about 20 minutes**, on any pool, stops all further
  starts. The run is stalled, and the root says so in its own chat, in one
  line (the pool if it knows it, the child, how long), and on the file's
  Status line: the Owner reads both and can restart runners or add them.
  The pending child keeps its unit: the root doesn't build that unit, ship
  its PR, or replace or archive the child, which starts when a runner frees.
  Other units are built in subagents as past the cap, and while the stall
  lasts the root ships their PRs itself, with a Deviation. It goes on with
  merges, restacks, answers, and the children already running. When the
  child leaves `PENDING`, starts continue at the pool's pace.
- A child that started and disconnected is "Checking a child"'s
  replacement, which waits its turn under the same rules.

## Heads

A **head** is machine state one unit can use at a time: an iOS simulator, an
Android emulator, a headed browser or desktop app on the display, a fixed
port. Worktrees keep files apart, not this. Two subagents on one machine
booting the same simulator, or sharing the Xvfb display (one screen, no
window manager, so a screenshot of the root window sees both and a window
resize hits every match), collide in ways that look like flaky tests.

- **Default off.** A unit needs no head, except macOS, iOS and Android work,
  which defaults on, and any unit whose checks or previews boot a device or a
  headed app. Headless browsers, file-only previews (`preview.py`),
  libraries, backends and web work need none. A step's `Needs:` in the plan
  ([plan-tagging.md](../personal-standards/standards/plan-tagging.md#shape))
  overrides either way; `Needs: none` is how a platform step that boots no
  device opts out. A platform step whose checks might boot a device, where
  the root can't tell, is treated as needing one: a false yes only
  serializes work.
- **Placement, in order.** A child session when the pool gives one: its own
  machine, its own heads, in parallel. Else one subagent on the root's
  runner, which has the head only if it is the right kind of machine (an iOS
  simulator needs macOS), and the root itself uses none, so there is one
  head slot, first in, first out. Else the unit stays `todo` and the root
  says it waits for a capable runner, in its chat and on the Status line.
- **Units with no head** run as above, and may run beside the head unit.
- **A driver applies the same rule inside its own runner**: at most one
  head-needing subagent at a time ([`briefs.md`](briefs.md)).
- **Assumed, to confirm:** one session per runner. If a runner can host two
  sessions, their heads collide too, and each session would need its own
  device name and ports.

## Starting a child

1. Cut the PR's branch from its base and push it, without touching the
   checkout: `git push origin <base commit>:refs/heads/<PR branch>`. The
   base is the default branch's head, or the lower PR's for a stacked one
   (the head its built report names). A child can only start from a revision the remote has, and the file then
   holds each PR's branch before its driver reports.
2. Check [Runner pools](#runner-pools): fewer live than the pool's cap, and
   no child `PENDING` past the threshold. Otherwise the steps go to a
   subagent, and a driver for steps already built waits for a slot.
3. Start it on that branch with the adapter's call and the prompt from
   [`briefs.md`](briefs.md). A driver whose PR a later unit will stack on
   gets the prompt's built-report part.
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
