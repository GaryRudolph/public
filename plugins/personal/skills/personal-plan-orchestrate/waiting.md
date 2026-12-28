# Waiting, children and the budget

How the root waits without paying for it, what it does about each child at
a wake, and when a child is archived. The rule is
[solo.md](../personal-standards/standards/solo.md#waiting-cheaply): every
wake re-reads the root's whole context, so fewer wakes is the lever.

Contents: [Ending a turn](#ending-a-turn) · [The fallback wake](#the-fallback-wake) ·
[Checking a child](#checking-a-child) · [Archiving](#archiving) ·
[Compaction](#compaction) · [Budget](#budget)

## Ending a turn

At any wait (CI, a child, the Owner) the root writes the file, commits,
pushes and ends the turn. It never polls, never sleeps in a shell and never
takes a turn to say it is standing by.

What may start the next turn: a child's message, a returned subagent, the
fallback wake, the harness reporting a child's failed turn, or the Owner.
None of them is an answer to a question the root asked the Owner. Only the
Owner's own message is. Nor is any of them a reason to ask again: the
question stays in the file, the Status line and the title, a push
notification tells the Owner where the harness has one, and the root never
schedules a wake to see whether the Owner has answered.

- **The root never subscribes to a PR.** CI runs, bot reviews and comments
  wake the PR's driver.
- **Workers end with their unit.** A subagent returns its summary and is
  gone; nothing on a costly tier stays alive to watch CI.
- **Drivers report three states** (merge-ready, blocked, merged), plus
  `built` when a later PR is cut from their branch, so a driver's fix
  round wakes nobody.

## The fallback wake

A child that ends cleanly may never report, so while any child session runs
the root keeps exactly one scheduled wake for itself, about 90 minutes out,
or about 10 minutes out while a child is `PENDING`
([`waves.md`](waves.md) "Runner pools").

- At the end of every turn with a child running: delete the pending wake and
  schedule a new one, so it always counts from the last time the root
  looked.
- With no child running: delete it, even mid-walk or with a question open
  to the Owner. A wake with nothing to look at costs a full read of the
  context.
- After a compaction or a restart, find it in the harness's list instead of
  trusting memory.
- No session exists to watch the others, and no child schedules anything.

When it fires and nothing changed, the root says so in one sentence,
schedules the next and ends the turn, with no commit.

## Checking a child

At every wake, ask the harness about each live child the file names. The
adapter has the calls.

| The harness shows | The root |
| --- | --- |
| Working, with something new since the last look | Leaves it |
| Idle after its report | Nothing: the report is in the file |
| Idle or finished, with no report | Reads its last message and applies it as the report. If that says nothing final, sends "check and report" ([`briefs.md`](briefs.md)) |
| Waiting on a question | Treats it as a blocked child ([`rubric.md`](rubric.md)) |
| Waiting on a permission prompt | Can't answer it. Queues a `decision` item naming the call, and runs the unit another way if one exists |
| `PENDING`, no runner yet | Under about 20 minutes: leaves it, with the short wake. Past it: treats the pool as constrained, starts no more children, says so in its own chat and on the Status line, and uses subagents for new units ([`waves.md`](waves.md) "Runner pools") |
| Failed, or disconnected | Reads its last events. Its pushed branch holds its work. Sends one message to restart it. Still down at the next wake: start a replacement on the same branch (paced as any start), archive the dead one, log a Deviation |
| Working, with nothing new since the last fallback wake: no event, no commit on its branch, no change on its PR | Reads its last events. A loop (a rate limit, a retry) is interrupted and messaged once, then replaced |

A child's status line and title are its own. The Owner reads the file.

## Archiving

The root archives every session it started, once that session's work is in
the file: a driver after its `merged` report is applied or its PR is closed,
any other child after its one report is applied, a replaced child at once.
Nothing waits for the Owner to say recheck. In a project the child resolves
itself ([`adapters/claude-project.md`](adapters/claude-project.md)).

Before the call, check on live state that nothing of the child lives only
in its transcript:

- its commits are on the remote, at the commit it last reported;
- every decision, deviation and follow-up it reported is in the file;
- it holds no open PR and started no session.

The plugin's archive guard (`scripts/archive_guard.py` at the plugin root)
denies the first archive call for each session and hands back this check as
its reason. Expect the deny, run the check above, and call again: the second
call goes through.

The root and the planning session are the Owner's to archive.

## Compaction

The root sheds context by compacting, never by handing the run to a new
session
([solo.md](../personal-standards/standards/solo.md#sessions-and-worktrees)).
The point is the close of a check-in walk, when the file is current and
every answer is recorded: if the root's context is over about 150k tokens,
its last walk turn tells the Owner in one line that this is a good point to
`/compact`, and the Owner runs it. The root can't run `/compact` itself, and
it never compacts on a timer or hands the run to a successor. The harness's
own auto-compact is the other point. After a compaction, whichever ran, it
re-reads `SKILL.md` and the file's header, runs `plan_state.py`, and goes on
at "Every wake". Whatever the summary says it remembers, the file wins.

## Budget

The file's `Budget:` line is the plan's one budget. At each check-in the
root adds up the spend and writes it on that line:

- its own session and the subagents it ran, from `python3 -I
  $K/token_tally.py --session-dir <its session directory>`;
- each child's figure from its report. A child that couldn't measure is
  counted as `unknown` and named.

Crossing the budget adds a `decision` item (raise it, or stop after this
milestone). It stops nothing by itself, but from then on the root takes no
optional spend, such as a step-up to a higher tier, without the answer.
