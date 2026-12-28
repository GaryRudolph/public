# Check-in

The one place a run asks for the Owner: a main review, one summary, then a
walk of the queue
([solo.md](../personal-standards/standards/solo.md#when-it-involves-the-owner)).

Contents: [When](#when) · [The main review](#the-main-review) ·
[The summary](#the-summary) · [The walk](#the-walk) ·
[After the walk](#after-the-walk) · [The fold](#the-fold) ·
[Under the unattended profile](#under-the-unattended-profile)

## When

- **A milestone boundary**: every step of the milestone is `done` or
  `parked`, and each of its PRs is merged or `ready` and waiting for the
  Owner.
- **Nothing can start**: every remaining step is `parked`, or waits on one
  that is.
- **The end of the run**, before the closing PR ([`prs.md`](prs.md)).

A check-in holds nothing else back. Units in later milestones that don't
need its answers keep running, and new ones start as usual. A plan with
`Optimize: unattended` in its header follows
[Under the unattended profile](#under-the-unattended-profile) instead.

Before the summary, gather what only the Owner can do into the queue once:
every live check that needs a workstation (a WebSocket, a device) goes into
one `decision` item per milestone, titled `Live check: ...`, never one per
PR.

## The main review

Once per check-in, before the summary:
[`personal-codebase-review`](../personal-codebase-review/SKILL.md) in its
incremental mode on the default branch. Skip it when nothing merged since
the last check-in, or when everything that merged was `[skim]` or `[skip]`.

- It runs as a unit of its own on the `[deep]` row, never in the root's
  context: a child session where the harness has them, else a subagent
  ([`waves.md`](waves.md)). Its brief says to queue no card and start no
  walk, and to report its findings to the root.
- Its register lands on a branch of its own and ships through a driver like
  any PR.
- It is never a full review: those stay on the Owner's schedule.
- Each finding goes through [`rubric.md`](rubric.md). A fix in code this run
  wrote is a new step. A call for the Owner is a `finding` item.

## The summary

One message, short enough for a phone:

1. The file's link on the run branch, and the run's state in a sentence.
2. **Landed** since the last check-in: each merged PR with its link and
   tier, and whether the root or the Owner merged it. Under each PR the
   root merged, **Rule changes merged without you**: the `carved_out` paths
   its row records, when there are any.
3. **Waiting for the Owner**: each `ready` PR with its link, in merge order,
   and why the gate left it.
4. **Still running**: which units, where.
5. **Deviations** since the last check-in.
6. **Spend** against the budget ([`waiting.md`](waiting.md) "Budget").
7. The walk: how many items, and how many of them hold work up.

Write `Status: check-in` with `Owner: needed, <n> items to walk.` before
sending it.

## The walk

Run `personal-walk` on the file's `## Check-in queue` in this session, in
the same turn as the summary. Its contract: one item per turn, the choices
as a lettered reply line with the recommendation first, each answer written
to the file before the next item, one-way items first, then `[study]` and
risk-tagged `merge` items in merge order. It fixes nothing.
Because it runs here, the root is still the file's only writer. Commit and
push the file after each answer.

**Fail closed.** An item with no answer stays `pending`. Silence, a timeout,
a child's message or a notification is never an answer, and a yes covers
only the item it answers. When the Owner leaves a walk partway, the answers
given stand, the root goes on with everything that doesn't need the open
items, and the rest come back when the Owner returns or at the next
check-in.

**The compact point.** When the last answer is recorded and the file is
current, if the root's context is over about 150k tokens (it reads its own
size from `get_session` with no id, its `external_metadata.context_usage`),
the last walk turn says in one line that this is a good point to
`/compact`. The root can't run
it; the Owner does, and the root then takes
[`waiting.md`](waiting.md) "Compaction".

## After the walk

Apply each answered item in queue order, then move it out of the queue to
the end of the history's `## Check-in items`
([`file.md`](file.md) "Folding a finished milestone"), so its `C<n>` still
resolves.

| The answer | The root |
| --- | --- |
| A `merge` item, `decided: merge` | The Owner merged it on GitHub, or told the root to. Then the root makes that one merge as [git.md](../personal-standards/standards/git.md#merging) says for a merge it was asked to make, outside the gate, since the decision is the Owner's. Record `merged` and restack what sat on it. A stack merges bottom first, each layer after its restack. The answer for a layer stands through a restack that left its diff unchanged; otherwise the item goes back in the queue |
| A `merge` item, `decided:` a change | The rework is a new step for the PR's driver ([`prs.md`](prs.md) "Stacks", step 8) |
| A `one-way` item, `decided:` go | Do exactly the action the item names, once. Log a `one-way (Owner, <date>)` decision and take the step out of `parked` |
| A `one-way` item, `decided:` no | The step stays out of the run, with a Deviation |
| A `decision` item the plan parked a step on (the step's `State:` names it; no Decision log entry), `decided:` one of its `Rec:` options (this row wins over the two below) | Write that option into the step's text, log a decision citing `C<n>`, and set the step to `todo`. Any other answer but `no` keeps the item in the queue and the step parked, for the next walk |
| The same item, `decided: no` | The step stays out of the run, with a Deviation |
| A `decision` item confirming what the root did | Mark the Decision log entry confirmed |
| A `decision` item, `decided:` something else | Undo as the entry's `Undo:` says, in a new step, and log the Owner's choice |
| `fix` | A new step ([`rubric.md`](rubric.md) "Follow-ups") |
| `accepted: <reason>` | Log it. Nothing changes |
| `deferred: <reason>; revisit when <trigger>` | Log it with its trigger. The work leaves this run |
| `skipped` | The item stays in the queue |

Then fold ([The fold](#the-fold)), write `Status: running`, and go on at
`SKILL.md` "Every wake" step 4.

The check-in is also the milestone's handoff: the file and its history hold
what a milestone handoff would, so a run writes no file under
`specs/handoffs/`.

## The fold

At the check-in's close, once every answer is applied, fold each finished
milestone not yet folded, once per milestone: its steps to one line each in
the file, its body, settled decisions and deviations to
`specs/<topic>-history.md` ([`file.md`](file.md) "Folding a finished
milestone"). A milestone whose PR still waits for the Owner isn't finished
and folds at a later check-in. Run `plan_state.py` until it reports no
problems, then commit both files together. The fold changes no step's
state, no PR row and no rule, so it needs no answer from the Owner.

## Under the unattended profile

With `Optimize: unattended` in the header, the rules are
[`personal-unattended`](../personal-unattended/SKILL.md) "The profile" and
"Stretches and sittings". Its sittings are the plan's untagged steps; this
is what the root does at each.

- **A milestone boundary** asks nothing. It runs [The main review](#the-main-review),
  writes the summary's items into the file where each already lives (the PR
  rows, the queue, the Deviations, the `Budget:` line's spend), sends no
  message and starts no walk. The queue keeps its items, live checks
  included, for the next planned sitting. Status:
  `Owner: not needed, next sitting S<n> (<trigger>)`, naming the next
  sitting step that isn't `done` and its `Trigger:`.
- **A sitting comes due** at its `Trigger:`, at "Nothing can start" (the
  next sitting that isn't `done`, pulled forward), or at the run's end
  (the closing sitting, before the closing PR). Then the root:
  1. builds it with `personal-unattended` "Building a sitting": the main
     review first when [that rule](#the-main-review) calls for one, then the
     items, the order and the page;
  2. writes the page's link into the sitting's State line and the Status
     line: `Owner: needed, sitting S<n>: <d> decisions, <m> merges`;
  3. sends the summary (`personal-unattended` reference.md "The
     summary") and runs
     [The walk](#the-walk) in the same turn. A `merge` item isn't a walk
     question there: its merge step on the page is;
  4. reads the page's ticks at each wake, and restacks after each Owner
     merge ([`prs.md`](prs.md) "Stacks"), as `personal-unattended` "In a
     run" says. The walk's answers apply as [After the walk](#after-the-walk)
     says; the sitting ends as "Sitting steps" says.
- **A sitting holds back only what its `Unblocks:` names.** Everything else
  keeps running ([`waves.md`](waves.md) "What can start").
