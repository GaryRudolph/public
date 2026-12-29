# Waves

A **unit** is the work one worker or child does and hands back: usually one
PR's steps, sometimes a single step. A **wave** is every unit that can start
now. The root starts every unit it can and never holds one unit back to
watch another; children are the exception, paced by
[Runner pools](#runner-pools).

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
  [`run.md`](../personal-unattended/run.md#a-sitting) "A sitting" says. What it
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

Two things that don't hold a unit back the way they look:

- **An open PR outside the run.** List the open PRs that aren't in the PRs
  table, in each repo the unit touches, and read their files. An overlap
  doesn't hold the unit: name the PR in its brief.
- **Nothing stacks across repos.** A unit that pins another repo's commit
  waits for that row's `merged`. One that needs a release waits on a
  `one-way` item, since publishing is the Owner's.

## How a unit runs

| Way | Use it when | It costs |
| --- | --- | --- |
| The root itself | The unit is small: its brief would be longer than the work, in files the root has already read. Or it sits on the root's own tier and needs what only the root holds, the Decision log and the view across PRs | Root context: every line it reads is read again at each later wake |
| A subagent or workflow on the tier's model, in a worktree | The root needs the result to choose what runs next, the unit fits one context, and nothing about it has to outlive the root's container | A start of seconds and a summary in the root's context. It dies with the root's container |
| A child session on the tier's model | The unit isn't one for the root itself and is independent of the rest (another directory, an independent milestone), or it has to run while the root sleeps: it holds a PR's subscription, runs for hours, lives in another repo, or needs `ultracode` (an audit-shaped `[xdeep]` step, [plan-tagging.md](../personal-standards/standards/plan-tagging.md#xdeep-upgrade-checklist)) | A cold start ([session-handover.md](../personal-standards/standards/session-handover.md#session-lifetime-and-context) has the figure), its own container and branch, a check at every wake and an archive at the end |

**Lean toward the driver.** The root's context is the run's dearest: Opus,
read again at every later wake for the life of the run. A unit whose result
doesn't decide the next wave, and doesn't need the Decision log, goes to its
PR's driver, which picks its own subagents, even though the driver starts
slower than a subagent would. A constrained pool is the exception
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
- the harness has no child sessions, or the pool is constrained
  ([Runner pools](#runner-pools)), which is logged as a Deviation.

Never in a project ([`adapters/claude-project.md`](adapters/claude-project.md)
"Starting drivers").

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

A pool's runners are the operator's, shared with the Owner's other runs, and
the count can change. `mac-vm-gary` has 4, shared: an example, and even that
number can't be relied on. The root never assumes a runner per child, so a
wave's size is not the number of children it starts. A child with no runner
sits `PENDING` (seen 2026-12-07: six of seven children on that pool, 12
hours). The Owner may get more runners, and a run on a pool with room behaves
as it always did: the rules below cost it nothing but the order of starts.

- **One at a time, three live at most** (the Owner's number for now; a larger
  pool is the Owner's to raise). Live means started and not yet archived.
  Start one child, then check it once with the adapter's call: a child
  already past `PENDING` (running) lets the next start in the same turn. One
  still `PENDING` is recorded with its start time, the one fallback wake is
  set about 10 minutes out (not 90) and the turn ends: the next start waits
  for that wake. The root never polls or sleeps for it.
- **A unit past the cap stays `todo`** until a live child ends.
- **A project has no pool** and no `PENDING`. Live means a driver thread not
  yet resolved, and the cap of three holds.
- **A child `PENDING` for about 20 minutes** stops all further starts. The
  run is stalled, and the root says so in its own chat, in one line (the
  pool if it knows it, the child, how long), and on the file's Status line:
  the Owner reads both and can restart runners or add them. The root does
  not take the work on itself: no building the waiting unit in a subagent,
  no shipping its PR, no replacing or archiving the pending child, which
  starts when a runner frees. It goes on with what it does anyway: merges,
  restacks, answers, and the children already running. When the child
  leaves `PENDING`, starts continue one at a time.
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

1. Cut the PR's branch, named as [`file.md`](file.md) "Header" says, from its
   base and push it, without touching the
   checkout: `git push origin <base commit>:refs/heads/<PR branch>`. The
   base is the default branch's head, or the lower PR's for a stacked one
   (the head its built report names). A child can only start from a revision the remote has, and the file then
   holds each PR's branch before its driver reports.
2. Check [Runner pools](#runner-pools): fewer than three live, and no child
   `PENDING` past the threshold. Otherwise the unit stays `todo`.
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
