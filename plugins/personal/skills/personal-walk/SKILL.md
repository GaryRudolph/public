---
name: personal-walk
description: >-
  Walks the Owner through decisions one item per turn, recording each
  answer before the next; never fixes. Sources: an orchestrator check-in
  queue, a codebase review, PR comments, /code-review output, a plan's open
  questions. Use for "walk me through the findings", "check-in", "one by
  one", "triage the review", "continue the walk", "where were we".
---

# personal-walk

The Owner decides; this skill paces it. One item per turn, so each answer
gets the Owner's full attention and nothing is decided in a batch by
default. It runs in chat, where the Owner can push back and attach
screenshots. It is the mechanism of the check-in ([solo.md](../personal-standards/standards/solo.md#the-walk))
and of every other review walk: one skill, whoever hands it items.

## Where this sits

Whoever holds the items runs the walk in its own session, and nothing
queues a card for it: the orchestrator root at a check-in
(`personal-plan-orchestrate`), `personal-codebase-review` at the end of a
review, or whatever session the Owner asks for a PR's threads,
`/code-review` output or a plan's questions. Two homes for the state:

- **Inside a run**, the items are the milestone file's `## Check-in queue`
  and each answer is written to that item's `Outcome:` and `Note:` lines on
  the run branch. There is no walk file. The root is the file's only
  writer, so the root is the one that walks; a child never does. An item
  that cites a decision, deviation or earlier answer of a folded milestone
  finds it in `specs/<topic>-history.md`, beside the file, under the same id
  ([`file.md`](../personal-plan-orchestrate/file.md) "Folding a finished
  milestone"); read it there and never re-ask what it records.
- **Anywhere else**, a walk file (below).

## Session title

Where the session can be renamed, the turn that asks an item's question
(the `❓ **Waiting on you:** 3 of 26 ...` line) retitles the session 🚶 in place of ❓,
so the Owner sees at a glance that it's a walk. Only the leading emoji
changes (handle, tier and id stay). Any other line keeps its own emoji: 🔄
while posting the outcomes, 🛑 when the walk is blocked on something other
than an item (a push that won't land), ❓ for a plain `**Question:**`, 🏁
once End's actions are done. Keep the `Waiting on you:` label for item
questions and only those, with the item's position (`3 of 26`) right after
it: the plugin's `title_guard.py` Stop hook reads the two together to expect
🚶, and the label without a position as a plain ❓.

## Start

`scripts/walk_state.py <walk file>` (in a run,
`walk_state.py <milestone file> --section "Check-in queue"`) prints where a walk stands: counts by
outcome, the `phase` (first pass, second pass over `skipped` items, end),
the `next` item with its `n of N` position, the `fix_groups`, the Status
line the file should carry, and `problems` (an outcome the table below
doesn't allow, a missing reason). Facts only; the calls stay yours.

1. **Find a walk already under way.** In a run, the queue's items with an
   outcome are done; a queue with `pending` items is the walk. Elsewhere look
   for `specs/handoffs/walk-*.md` and `.scratch/walk-*.md` whose `Source:`
   matches. If one exists, this is a resume: run `walk_state.py` and go to
   "Each item" at its `next`, or to "End" at phase `end`. Trust the file,
   not the conversation: a
   respawned or summarized session may remember answers the file never got,
   and the file wins.
2. **Collect the items.** From a run's check-in queue, its items as the root
   wrote them (`### C<n> <title>` with `Kind:` and `Rec:`); the root makes
   the queue complete before it starts. From a tracking issue, its checkboxes, with each
   finding's full entry from the register it links (on the review branch if
   the review PR hasn't merged). From a PR, its unresolved review threads
   and the findings only in a review's body, where they need the Owner's
   call. From an estate's home issue, its own checklist items, then each
   member issue the prompt lists (the home issue only names delegated
   findings, so they'd be missed otherwise), each with its own register.
   From `/code-review`, its findings. From a
   plan, its open questions. Skip items that already have an outcome at the
   source (a ticked box with a PR link, a resolved thread).
3. **Order them.** The source's order when it gives one (a tracking issue
   lists decisions first, then fixes in its stated order). A run's check-in
   goes one-way items first (kind `one-way`, and merges of `[study]` or
   risk-tagged PRs in merge order), then discussion items. Otherwise
   decisions first, then by severity, keeping items that touch the same
   files next to each other.
4. **Write the walk file** (not in a run: the queue is already durable) before the first question, every item snapshotted
   as pending, so the order survives a respawn. Where the source isn't
   durable (`/code-review` output, a plan's questions held only in the
   conversation), copy each item's location, evidence or failure scenario,
   and recommendation into its section, so a respawned session can brief
   it without the old conversation; an issue, register or PR thread only
   needs its link. Note any order the source requires between fixes
   (#45: f11 before f1). Commit it (see "Save every
   answer"). Say how many items there are and roughly how long it'll take.

## The walk file

Outside a run only. In a run the items live in the milestone file and the
outcome table below applies to each item's `Outcome:` line unchanged.

`{project-root}/specs/handoffs/walk-{topic}-{word}.md`, named like a
handoff (`personal-handoff`; `{topic}` such as `r1-full`). On a
workstation's shared branch, where nothing gets committed without a yes,
`.scratch/walk-{topic}-{word}.md` instead. If a task branch is cut
mid-walk, move the file to `specs/handoffs/` and commit it there.

Which branch: a task branch with no open PR, or, when the items are a PR's
own review threads, that PR's branch. Never a review PR's branch: nothing
else rides in a review PR (codebase-review.md), and it can merge mid-walk.
After `personal-codebase-review`, that's a task branch cut for the walk off
the default branch, not the review PR's. The walk file there is resume
state only: what lasts is the outcomes comment on the source, and the
branch ends with no net change.

```markdown
# Walk: r1 full review

Source: #45, register specs/reviews/2026-11-04-r1-full-findings.md at 3f2c1a9
Order: decisions, then fixes in the issue's installer order
Status: 3 of 26 recorded; next r1.f17

## r1.f18 No CI runs `make test` on agent-authored PRs
Kind: decision
Outcome: decided: required test.yml on Ubuntu with sops and age; macOS job non-blocking
Note: macOS stays advisory until it's under five minutes

## r1.f17 Installer configures ~/.claude, sessions run from ~/.claude-lolay
Kind: decision
Outcome: pending
```

`decided`, `accepted` and `deferred` are the register's own statuses, so
the next review's fix review can set them from the posted summary as
written. `fix` leaves the finding `open` until a remediation PR fixes it,
and `skipped` is the walk's own and never leaves it:

| Outcome | Meaning | Register |
| --- | --- | --- |
| `decided: <choice>` | A decision taken; the choice in a few words. In a run, a merge, a rework or a stop-the-line call is a `decided` too: the root acts on it after the walk | `decided` |
| `fix` or `fix: with <id>` | Queue a remediation; `with` groups items that land in one PR | `open` |
| `accepted: <reason>` | Won't change; the reason is required. A finding the Owner thinks is wrong is `accepted: not a defect, <why>` | `accepted` |
| `deferred: <reason>; revisit when <trigger>` | Later, with what brings it back | `deferred` |
| `skipped` | Come back to it at the end | `open` |
| `skipped twice` | Skipped again on the second pass; not asked a third time | `open` |

`Note:` holds anything the Owner added beyond the choice, in their words.

## Each item

Read the code at the item's location at the current head first: if it
changed since the review and the item looks already fixed, say so and
offer that as the first option.

**One message, the same layout every time**, so the Owner always knows
where they are and what's being asked:

```markdown
**3 of 26 · r1.f17 · decision · medium** Installer configures ~/.claude, sessions run from ~/.claude-lolay
`agents/lib/claude-dirs.sh:12-40` · At head: unchanged

**Problem.** What's wrong or what's being decided, and what it costs if
left alone: who hits it, how often, how bad.

**Options.** The recommendation and each real alternative, with what each
costs (effort, risk, what it breaks or locks in), then why the
recommendation wins.

**Before / after**
| | Before | After |
| --- | --- | --- |
| Config dir the installer writes | `~/.claude` | each dir in `CLAUDE_CONFIG_DIRS` |

❓ **Waiting on you:** 3 of 26 · r1.f17 **(a)** per-dir install (recommended, simplest) **(b)** single dir **(c)** defer **(d)** later, or something else?
```

- **The header**: position (`walk_state.py`'s `next.position` of `total`), ID,
  kind, severity, title; then the location, and
  `At head:` when the code moved since the review. The status line repeats
  the position and ID, so progress shows at the bottom of the message, where
  the Owner is reading when they answer.
- **Problem**: where and how bad, in a short paragraph.
- **Options**: mark the simplest viable option; when the recommendation
  isn't it, say what the extra buys (collaboration.md "Ask 'is this worth
  it?'"). For a plain fix with no real alternative, what the fix
  touches and what accepting it as is would cost. Apply review-agent.md's
  "Fix what's real": when it doesn't happen in real use today and the fix isn't
  trivial, recommend `Accept as is` and put it first.
- **Before / after**, only when it helps the call: what changes for a
  contract, a flow, a command's output or a config. Chat forms only:
  a short table, or a fenced before block
  and after block. A structure change gets the table, not a diagram; an
  image pair is a link. Before is the code at head; after is the
  recommended fix, and the heading says so when it isn't obvious.

Keep it to what the choice needs, phone-readable without scrolling much;
link the register entry for the rest.

**The choices, as a reply line**, never a dialog: in the app an open
dialog can hide the turn's text, and the Problem and Options are what the
Owner decides from. End the message with the item's status line, as in the
layout above, and end the turn. Each choice is a bold letter and a label
of a few words, inline with no separators, the recommendation `(a)` and
marked `(recommended)`, then "or something else?". For a decision, the
real alternatives (a third only when Options names it), then `defer` and
`later`. For a fix, `fix` (or `fix with <id>` when a neighbour lands in
the same files) and `accept`, recommended first, then `defer` and `later`.
When the item looks already fixed at head, `already fixed` is `(a)`. Every
item gets the full layout, a rule proposal or a plan question included:
the message is the whole interface.

**The answer.** A letter or label records its outcome. Any other
reply that says what the Owner chose records that, their words in `Note:`;
ask again only if the choice is unclear. A question back is a conversation
turn: answer it and end with the reply line again. A message that doesn't
answer records nothing (fail closed): answer what it asked, and end with
the item's one-line `❓ **Waiting on you:**` status line, not the full item
again. `later` (or
"skip") records `skipped`, walked again in the second pass.

**Only the Owner's reply moves the walk.** Ask each item once and end the
turn arming nothing: no scheduled wake, cron or background waiter to see
whether they've answered. The 🚶 title and the push tell them. A wake from
anything else (a PR event, a child's report, a fallback wake, a hook)
records nothing and doesn't re-post the item: do the work it brings, say
what changed in one sentence or not at all, with no status line, so the
title keeps its 🚶 (core.md "Save before you wait"), and end the turn. The Owner may
answer hours later; the walk file holds the place.

**Attachments.** The Owner may attach screenshots, logs or files to any
item. Use them for the answer, and put their point in `Note:` in the
Owner's words, since the walk file can't hold the attachment and the
outcomes comment is what lasts.

## Save every answer

After each answer and before the next item's message:

1. Update the item's `Outcome:` and `Note:` lines, then run
   `walk_state.py <walk file> --write-status`, which sets the `Status:`
   line, and fix anything it lists under `problems`. In a run, rerun it with
   `--section` for the `problems` only: the Status line is the root's.
2. On a task branch (always, on a runner), commit only the walk file, or in
   a run only the milestone file on the run branch: `record r1.f18 outcome:
   decided` (72-character subject).
3. On a runner, push. A rejected push gets the usual retries; if it still
   fails, stop and say so before asking anything else, since an unpushed
   answer dies with the container.

The next question may be the container's last turn, which is why the push
comes before it, every time. On a workstation's shared branch nothing is
committed; the `.scratch/` file holds the state.

## End

1. **Skipped items.** In `walk_state.py`'s second pass, walk each
   `skipped` item once more. A second skip records `skipped twice`.
2. **Tally.** Its `counts` and `fix_groups`, as one short block.
3. **What happens next.** In a run, the walk is over: hand the tally back
   to the root's check-in procedure (`personal-plan-orchestrate`), which acts
   on every outcome (merges what the Owner chose, reworks, adds steps, logs
   decisions) and clears the queue; ask nothing more here. Elsewhere, ask
   what happens next as numbered questions in one message, each
   with the reply line's bold-letter choices, ending `❓ Waiting on you:`
   with an example reply (`1a, 2a start now`). Record the answers, and each action as it's done with its link (the
   comment, the plan), on an `End:` line under `Status:`, committed (on a
   runner, pushed) like an answer, so a respawn finishes only what's left:
   - Post the outcomes to the source: on a tracking issue, one comment
     (in an estate, one per issue, each listing only its own items)
     listing every item's outcome and note (the next review's fix review
     can cite it as the `Resolution:` for `decided`, `accepted` and
     `deferred` findings); on a PR,
     a reply on each thread, and one comment for the body-only findings.
     Don't tick checkboxes: a tick means a
     remediation PR opened. A repo rule that gates GitHub writes (an ask
     before a comment) beats this default: offer the gated path or a file
     the Owner posts, never an edit that gets around the gate.
   - Hand off the remediation: the `fix` groups and the `decided` items
     that need work go to `personal-plan` as a set of fixes, as
     reference.md "Hand off the remediation" says (read it on reaching
     End), `Not now` among the options. A walk over a PR's own threads
     skips the question and makes its `fix` items in that PR, after the
     walk.
   - Record a decision that sets a lasting rule as an ADR or a spec edit,
     on the walk's task branch, shipped with `personal-ship-it`. A walk
     that ran on a workstation's shared branch proposes a task branch
     first (core.md "Cut a task branch off a shared branch").
4. **The walk file.** Once its content is posted or promoted, `git rm` it
   and commit (on a runner, push); on a workstation's shared branch,
   delete the `.scratch/` file and commit nothing. After `Not now` with
   nothing posted, keep it and say so: it's the only record of the fix
   groups. A walk on a PR's branch
   removes it in its last push; `personal-ship-it`'s merge-ready check
   catches one left behind. If the branch ends with no net change, say so:
   deleting it is the Owner's call.
5. **Status.** 🏁 once every `End:` action is done. A session the walk
   started (a planning session, through `personal-plan`) is not a reason to
   wait: the plan's session is standalone and the walk never hands its
   remediation up to a parent. In a run the root's own status line stands, not the walk's.

## Don't

- Don't put two items in one turn, or decide one the Owner skipped.
- Don't run the walk through a page (reference.md "Don't" says why).
- Don't fix anything in the walk session, mid-walk or at the end. A `fix`
  outcome queues work; the walk keeps going, and at the end the work goes to
  `personal-plan`, which hands execution to a fresh session. The one
  exception is a walk over a PR's own threads, whose fixes land in that PR
  after the walk (End, step 3). The walk's context is long and every call
  re-sends it, so a fresh session is the cheaper place to fix.
- Don't edit `specs/reviews/`. The register's status is the next review's
  call; the walk's outcomes reach it through the source.
- Don't post to GitHub item by item. The commits carry the state; the
  source gets one summary at the end, after the Owner says yes.
