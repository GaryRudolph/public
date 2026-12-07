# The milestone file

The shape the file must have and what the root writes into it after each
event. What the file is for, and why it has one writer on one branch, is
[solo.md](../personal-standards/standards/solo.md#the-milestone-file).

`python3 -I $K/plan_state.py specs/<topic>.md` parses the file and lists
every shape `problems` it finds. Run it before each commit of the file, and
commit only when the list is empty.

Contents: [Shape](#shape) (header, steps, PRs, Decision log, Deviations,
Check-in queue) · [After each event](#after-each-event) ·
[Committing it](#committing-it)

## Shape

The plan's own sections (goal, design, Shape, Execution) are the planner's
and stay as approved. A run needs the parts below, under these exact names.
A step with no `State:` line is `todo` and an empty section is valid, so an
approved plan needs no edit before its run starts.

### Header

Four lines, and an optional fifth, right under the title, each on its own
line, before the first `##` heading:

    Status: running, 2026-12-07 04:16 UTC. PR 1 merge-ready, waiting for the Owner; PRs 2 and 3 building, stacked on it. Next: the m2 check-in. Owner: not needed.
    Run branch: `run/<topic>`
    Root: session_01ABC https://claude.ai/code/session_01ABC
    Handle: plover
    Budget: about $60 API-equiv. Spent ~$14 as of check-in 1 (root $5, children $9).

- `Status:` opens with the state (`draft`, `approved`, `running`, `check-in`, `finished`) and
  the time of the last write (`personal-plan` writes the first two, before any root exists; the root's start sets `running`), then says what is running and what comes
  next, and ends with `Owner: not needed.` or `Owner: needed, <for what>.`
  It is one line, and it is what the Owner reads.
- `Run branch:` and `Root:` are how a resumed root and every child find the
  live copy and the session to report to. `Root:` is also the lock
  (`SKILL.md` "Every wake").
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
the PR's row.

### `## PRs`

One table, every PR the plan makes, in merge order with the bottom of each
stack first:

    | # | PR | Branch | Base | Steps | Tier, risk | State | Driver |
    |---|---|---|---|---|---|---|---|
    | 1 | [#194](https://github.com/<owner>/<repo>/pull/194) | `feature/m1-standards` | `main` | m1.s1-s3 | `[study]` | ready, waits for the Owner (C1) | session_01DEF |
    | 2 | - | `feature/m2-orchestrator` | `feature/m1-standards` | m2.s1-s6 | `[study]` | - | session_01GHI |

- `#` is the merge order and the number prompts use (`PR 2`). `PR` is the
  GitHub link, or `-` until the PR opens.
- `State` is `-` (not open), `draft`, `ready`, `merged by root` or `merged`,
  then a comma and a note when there is one. `ready` means the driver
  reported merge-ready and GitHub agrees.
- `Tier, risk` is the plan's expected tier until the PR opens, then the PR's
  own `Review tier:` line.
- `Driver` is the child session that holds the PR, or `root` on a harness
  with no child sessions.
- A PR closed without merging leaves the table, with a Deviation saying why.

### `## Decision log`

Every call the plan didn't make. Ids are never reused.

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
- After a walk the root applies each answer and moves the item out
  ([`checkin.md`](checkin.md) "After the walk"). The queue holds only what
  is still open.

## After each event

| Event | The root writes |
| --- | --- |
| It starts a unit | Each step `running` with who holds it. For a child: the PR row's `Driver` |
| A subagent unit returns, pushed | Each step `done` with its commit. Each call the worker made: a Decision log entry and a `decision` item, or undone now. Follow-ups: a new step, a `fix` item, or dropped with the reason as a Deviation ([`rubric.md`](rubric.md)) |
| A unit returns unfinished, or dies | The step back to `todo`, or `parked` with its item. A Deviation when it changes what happens next |
| A driver reports merge-ready | After checking GitHub: the row's PR link, tier and `ready`; its steps `done`; its decisions, deviations and follow-ups as above; its spend, kept for the budget line |
| A driver reports blocked | The answer as a Decision log entry, or the step `parked` with its item |
| A PR changes on GitHub (opened, merged by the Owner, closed) | The row. `merged` when the root didn't merge it |
| The root merges a PR | The row `merged by root` with the merge commit in its note, then the gate's `carved_out` paths when it lists any (`merged by root, abc1234, carved out: plugins/p/skills/s/prs.md`); `Base` of each row that was stacked on it |
| The gate leaves a PR to the Owner | A `merge` item; the row's note `waits for the Owner (C<n>)` |
| The root takes a reversible call | A Decision log entry and a `decision` item |
| It stops the line | The step `parked`; a `one-way`, `decision` or `finding` item |
| The root changes (a takeover) | `Root:` (and `Run branch:` if it moved); a Deviation naming the old root |
| A check-in | `Status: check-in`; the `Budget:` line's spend; after the walk, each answer applied |
| Any of these | The `Status:` line |

## Committing it

One commit per wake is enough: edit, run `plan_state.py` until it reports no
problems, commit on the run branch with a subject that says what changed
(`Record PR 2 merge-ready in the <topic> run`), and push. The commit holds
the file and nothing else. No worker or child ever writes the file, and it
is never part of a code PR.
