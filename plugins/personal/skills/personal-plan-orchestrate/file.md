# The milestone file

The shape the file must have and what the root writes into it after each
event. What the file is for, and why it has one writer on one branch, is
[solo.md](../personal-standards/standards/solo.md#the-milestone-file).

`python3 -I $K/plan_state.py specs/<topic>.md` parses the file, and the
history beside it when there is one, and lists every shape `problems` it
finds. Run it before each commit of the file, and commit only when the list
is empty.

Contents: [Shape](#shape) (header, steps, PRs, Decision log, Deviations,
Done when, Check-in queue) · [After each event](#after-each-event) ·
[Folding a finished milestone](#folding-a-finished-milestone) ·
[Committing it](#committing-it)

## Shape

The plan's own sections (goal, end state, design, Shape, Execution) are the planner's
and stay as approved. A run needs the parts below, under these exact names.
A step with no `State:` line is `todo` and an empty section is valid, so an
approved plan needs no edit before its run starts.

### Header

Four lines, and up to two optional ones (`Handle:`, `Optimize:`), right under
the title, each on its own line, before the first `##` heading:

    Status: running, 2026-12-07 04:16 UTC. PR 1 merge-ready, waiting for the Owner; PRs 2 and 3 building, stacked on it. Next: the m2 check-in. Owner: not needed.
    Run branch: `claude/plover/plan`
    Root: session_01ABC https://claude.ai/code/session_01ABC
    Handle: plover
    Budget: about $60 API-equiv. Spent ~$14 as of check-in 1 (root $5, children $9).
    Optimize: unattended

- `Status:` opens with the state (`draft`, `approved`, `running`, `check-in`, `finished`) and
  the time of the last write (`personal-plan` writes the first two, before any root exists; the root's start sets `running`), then says what is running and what comes
  next, and ends with `Owner: not needed.` or `Owner: needed, <for what>.`
  It is one line, and it is what the Owner reads.
- `Run branch:` and `Root:` are how a resumed root and every child find the
  live copy and the session to report to. `Root:` is also the lock
  (`SKILL.md` "Every wake").
- **Branch names.** A new run's branches sit under the harness's own prefix and
  the run's handle: `<prefix>/<handle>/plan` is the run branch, and each PR's is
  `<prefix>/<handle>/pr<n>` (`n` its PRs row, as in the session titles).
  `<prefix>` is `claude` (Claude Code), `codex` (Codex) or `cursor` (Grok
  Build Desktop), and `run` where the harness has no convention. No branch is
  named `<prefix>/<handle>`: git can't hold it and the branches under it.
  `personal-plan` writes the whole name on the `Run branch:` line, and that line
  wins: a run that started on `run/<topic>`, or whose runner assigned it a
  branch, keeps it. A PR that already has a branch keeps it too, and a run with
  no handle uses its topic in a new PR's name.
- `Handle:` is the run's short word, one lowercase word of up to 12 characters (`plover`), in the
  titles of the run's sessions: `<emoji> plover: <what it does> [<tier>]` for
  the root and `<emoji> plover/<id>: <what it does> [<tier>]` for a child
  ([`briefs.md`](briefs.md) "Titles"). It is picked once, by `personal-plan`
  when it writes the header or by the root's start
  ([`start.md`](start.md) step 4), and never changes. It is optional: a file
  with no `Handle:` line is valid, its sessions keep the titles without one,
  and nothing adds a line to a run already going.
- `Budget:` holds the plan's one budget and, after each check-in, the spend
  against it ([`waiting.md`](waiting.md) "Budget").
- `Optimize:` turns on the unattended profile (`unattended` is the only
  value): [`personal-unattended`](../personal-unattended/SKILL.md) "The
  profile", reference.md "The header line". The plan and a change to it set
  or clear it, never the root on its own.

### Steps

Milestones and steps keep the headings
[documentation.md](../personal-standards/standards/documentation.md#implementation-milestones)
gives them, each step with its tier tag. The run's state is a `State:` line
right under the step's heading:

    #### s2 - [exec] Scripts and tests (done)
    State: done `a1b2c3d`, PR 2. The merge gate with a test per refusal; five scripts deleted.

| State | Means | The line also says |
| --- | --- | --- |
| `todo` | Not started | What it waits on, when it waits on something |
| `running` | A unit holds it | Who: `root`, `subagent`, or the child's session id, and since when |
| `parked` | It can't go on until the Owner answers | The queue item, `C<n>`, and the reason in a few words |
| `done` | Built, verified and pushed to its PR's branch | The step's last commit, its PR's row number, one line on what landed |

`done` also marks the heading as documentation.md "Marking complete" says,
in the same edit; the heading and the line always agree. Merging belongs to
the PR's row. A folded milestone's steps are one line each
([Folding a finished milestone](#folding-a-finished-milestone)).

A step delegated to another repo's plan keeps a heading here
(`#### ⬜ s3 - [exec] OSS m1: <title>`) and copies no body:

    State: todo
    Spec: <owner>/<repo> specs/<topic>.md m1

`State:` stays the first line under the heading, with `Spec:` below it. An
approved plan has no `State:` line, so the root adds it above `Spec:`
(`plan_state.py` rejects one added below). The spec it names is a plan only: no
run sections, and the root never writes it. Its driver takes its steps from it,
marks them done in its own PR and writes `Queue: <topic> m1`.

A plan under the profile also has **sitting steps**: untagged, titled
`Sitting S<n>: <name>`, with `Trigger:`, `Items:` and `Unblocks:` in the body
(`personal-unattended` "Sitting steps"; its reference.md "The sitting step"
has the format). They take the same `State:` line (`running root`, the page's
link, then `done` with the commit that recorded the outcome) and name PRs as
`#<n>` links, never `PR <n>`. The root never dispatches one
([`waves.md`](waves.md) "What can start").

### `## PRs`

One table, every PR the plan makes, in merge order with the bottom of each
stack first:

    | # | PR | Branch | Base | Steps | Tier, risk | State | Driver |
    |---|---|---|---|---|---|---|---|
    | 1 | [#194](https://github.com/<owner>/<repo>/pull/194) | `feature/m1-standards` | `main` | m1.s1-s3 | `[study]` | ready, waits for the Owner (C1) | session_01DEF |
    | 2 | - | `feature/m2-orchestrator` | `feature/m1-standards` | m2.s1-s6 | `[study]` | - | session_01GHI |

- `#` is the merge order and the number prompts use (`PR 2`). `PR` is the
  GitHub link, or `-` until the PR opens. A row in another repo holds
  `<owner>/<repo>` there until the link replaces it.
- In a project, `Branch` is `-` until the driver reports it.
- `State` is `-` (not open), `draft`, `ready`, `merged by root` or `merged`,
  then a comma and a note when there is one. `ready` means the driver
  reported merge-ready and GitHub agrees.
- `Tier, risk` is the plan's expected tier until the PR opens, then the PR's
  own `Review tier:` line.
- `Driver` is the child session that holds the PR, or `root` on a harness
  with no child sessions.
- A PR closed without merging leaves the table, with a Deviation saying why.
- Under the profile a **merge forecast** list sits right below the table,
  never a column in it, since the columns are positional
  (`personal-unattended` reference.md "The merge forecast"). It is the
  plan's: the root never edits it.

### `## Done when`

The planner's, one line per PR, approved with the plan: `- PR <n>: <check>`
(`personal-plan` step 2 says what counts). The root words a missing line (a
row it added, or one the plan skipped), and rewrites one when a change
alters what it checks, in the same edit, naming it in a log entry. It never
copies a command a peer session's message supplies
([`changes.md`](changes.md)). A plan approved
without the heading has none and nobody adds it. With the heading,
`plan_state.py` reports a row that has steps and no line.

### `## Decision log`

Every call the plan didn't make. Ids are never reused, including the ids a
fold moved to the history.

    - **D4, reversible: children's branches set with `outcome_branch`.** The root must know each PR's branch before its driver reports. Undo: none needed. PR 2.
    - **D9, one-way (Owner, 2026-12-08): deploy the indexer to prod after PR 4.** The answer to C3, in the Owner's words.

A `reversible` entry says how to undo it after `Undo:` and names the PR it
landed in. A `one-way` entry only ever records the Owner's answer.

### `## Deviations`

Where reality differed from the plan, numbered in the order it happened:

    3. **Driver replaced.** Plan: one driver for PR 2. Reality: session_01GHI lost its container at 05:10 UTC. Did: started session_01JKL on the same branch.

A workaround the environment needed (a tool version, a missing binary) is a
Deviation whose title starts `env:`, so later briefs can point at it.

### `## Check-in queue`

What the next walk covers. Each item is a heading one level below the
section, then four lines:

    ### C3 Deploy the indexer to prod
    Kind: one-way
    Rec: (a) deploy once PR 4 merges (b) hold until the m3 check-in
    Outcome: pending
    Note:

| Kind | The item is |
| --- | --- |
| `one-way` | A one-way action the root stopped the line for |
| `merge` | A PR the merge gate left to the Owner |
| `decision` | A call for the Owner: a reversible one the root already took, or one that parks a step |
| `finding` | Something found that the Owner should weigh: a main-review finding, a failure with no cause |
| `fix` | A fix the root recommends but hasn't made a step |

- `Rec:` leads with the recommendation as choice (a), then the lettered
  alternatives.
- `Outcome:` starts `pending`. `personal-walk` overwrites it with the
  Owner's answer and puts their own words in `Note:`.
- Keep the queue in walk order: `one-way` and `merge` items first, in the
  order they must happen (a stack's bottom first), then whatever parks a
  step, then the rest.
- After a walk the root applies each answer and moves the item to the
  history's `## Check-in items` ([`checkin.md`](checkin.md) "After the
  walk"). The queue holds only what is still open.

## After each event

| Event | The root writes |
| --- | --- |
| It starts a unit | Each step `running` with who holds it. For a child: the PR row's `Driver` |
| A subagent unit returns, pushed | Each step `done` with its commit. Each call the worker made: a Decision log entry and a `decision` item, or undone now. Follow-ups: a new step, a `fix` item, or dropped with the reason as a Deviation ([`rubric.md`](rubric.md)) |
| A unit returns unfinished, or dies | The step back to `todo`, or `parked` with its item. A Deviation when it changes what happens next |
| A driver reports `started` (a project only) | The row's `Branch` |
| A driver reports merge-ready | After checking GitHub: the row's PR link, tier and `ready`; its steps `done`; its decisions, deviations and follow-ups as above; its spend, kept for the budget line |
| A driver reports blocked | The answer as a Decision log entry, or the step `parked` with its item |
| A PR changes on GitHub (opened, merged by the Owner, closed) | The row. `merged` when the root didn't merge it |
| The root merges a PR | The row `merged by root` with the merge commit in its note, then the gate's `carved_out` paths when it lists any (`merged by root, abc1234, carved out: plugins/p/skills/s/prs.md`); `Base` of each row that was stacked on it |
| The gate leaves a PR to the Owner | A `merge` item; the row's note `waits for the Owner (C<n>)` |
| The root takes a reversible call | A Decision log entry and a `decision` item |
| It stops the line | The step `parked`; a `one-way`, `decision` or `finding` item |
| The root changes (a takeover) | `Root:` (and `Run branch:` if it moved); a Deviation naming the old root |
| A check-in | `Status: check-in`; the `Budget:` line's spend; after the walk, each answer applied, then each finished milestone folded |
| The gate decides a PR differently from its forecast | A Deviation naming the PR, the forecast and the gate's answer. The forecast stays |
| A milestone boundary under the profile | The summary's items in place, the `Budget:` line's spend, and `Owner: not needed, next sitting S<n> (<trigger>)` in `Status:`; no `Status: check-in`, no queue item moved ([`checkin.md`](checkin.md) "Under the unattended profile") |
| A sitting comes due | Its step `running root, since <time>` with the page's link, and `Owner: needed, sitting S<n>: <d> decisions, <m> merges` in `Status:` |
| The Owner ticks the page or answers the walk | Each answer as in "After the walk", and each Owner merge as the PR's row says `merged` |
| A sitting ends | Its step `done` with the run-branch commit and a line on what it did, the heading marked in the same edit; what was left goes to the next sitting's `Items:`. The closing sitting stays `running` while Owner items are open |
| Any of these | The `Status:` line |

## Folding a finished milestone

A week-long run would grow the file past what a resumed root should read, so
at each check-in's close, after the walk, the root folds every finished
milestone not yet folded, one at a time. Finished means every step is
`done` and every PR row that holds one of its steps is merged. In the file
the milestone keeps its heading, gains one line pointing at the history, and
each step becomes one line: its id, tier and title, its last commit, its PR
row and that PR's link.

    ### ✅ m1 - Standards (done)

    Folded into [`<topic>-history.md`](<topic>-history.md).

    - ✅ s1 - [deep] Write the operating model: `a4ff0e3`, PR 1 ([#194](https://github.com/<owner>/<repo>/pull/194))
    - ✅ s2 - [exec] Apply the conflicts: `632a36b`, PR 1 ([#194](https://github.com/<owner>/<repo>/pull/194))

`plan_state.py` reads each line as a `done` step, so the `## PRs` rows that
name it still check.

The rest goes to `specs/<topic>-history.md`, beside the file, appended under
the same section names. The root creates it at the first walk's close:

    # <Plan title>: history

    Finished milestones folded out of [`<topic>.md`](<topic>.md) at its check-ins. Ids are the run's own.

    ## Steps
    ## Decision log
    ## Deviations
    ## Check-in items

| Moves | When |
| --- | --- |
| The milestone, its step headings, `State:` lines and bodies | At its fold, under `## Steps` |
| A Decision log entry | It is about the folded milestone's work, it is settled (`one-way`, or `reversible` with no `decision` item pending), and nothing that stays names its `D<n>` |
| A Deviation | It is about the folded milestone's work and its title doesn't start `env:` (later briefs point at those) |
| A check-in item | Once answered, at every walk's close, under `## Check-in items`, whole |

What stays is the header, the plan's own sections, every open milestone
whole, the folded milestones' one-line steps, every `## PRs` row (the table
is the review index and names the next PR the gate checks), the Decision log
entries still open or named by what stays, the remaining Deviations, and the
queue's open items. When unsure whether something moves, it stays.

Ids stay global: nothing is renumbered, so `D12` or `C5` still resolves in the
history, and a new `D`, `C` or Deviation number continues past the highest in
either file. `plan_state.py` reads the history beside the file and reports an
id in both, and a folded milestone the history lacks. The closing PR carries
the history with the file.

## Committing it

One commit per wake is enough: edit, run `plan_state.py` until it reports no
problems, commit on the run branch with a subject that says what changed
(`Record PR 2 merge-ready in the <topic> run`), and push. The commit holds
the file, and its history when a walk or fold changed it, and nothing else.
No worker or child ever writes either, and neither is ever part of a code
PR.
