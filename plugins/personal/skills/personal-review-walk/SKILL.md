---
name: personal-review-walk
description: >-
  Walk the Owner through a review's outcomes one item at a time, in chat,
  usually in its own [deep] session that personal-codebase-review queues as
  a card: for each decision, finding or recommendation, one concise message
  (an "n of N" header, the problem, the options and their trade-offs, a
  before/after when it helps), then the choices for that item alone in a
  dialog, with Later to come back to it, the answer recorded, then the next
  item. Answers go into a walk file in specs/handoffs/ that is
  committed (and on a runner pushed) after every answer, so a respawned
  session resumes at the first open item. Ends with a tally, one summary on
  the source, and a remediation session per fix group, or a planning session
  first when the fixes are many; it never fixes anything itself. Sources: a
  personal-codebase-review tracking issue and its findings register, a PR's
  review comments, /code-review output, a plan's open questions. Triggers:
  "walk me through the findings", "go through the decisions", "one by one",
  "triage the review", "let's go through issue #N", "continue the walk",
  "where were we".
---

# personal-review-walk

The Owner decides; this skill paces it. One item per turn, so each answer
gets the Owner's full attention and nothing is decided in a batch by
default. It runs in chat, where the Owner can push back and attach
screenshots, and in a session of its own, so the walk's turns don't re-send
a review's long context.

## Where this sits

After a codebase review, in this order (`personal-codebase-review` prints the
same list as its "Next" block):

1. The review session opens the tracking issue, queues this walk as a
   `[deep]` card, then opens the draft review PR. It doesn't walk. An
   estate review queues the card last instead, once every member issue
   exists, so the card can list them (`personal-codebase-review` "Show
   it").
2. The review PR runs its own ship loop. Its Copilot threads are about the
   record, not the findings; the Owner only merges it when it reports
   merge-ready. That runs alongside the walk.
3. The Owner opens the walk card, and this skill takes the items one per
   turn.
4. At the end: the tally, one comment on the tracking issue, then the
   remediation sessions, or a `[deep]` planning session when the fixes are
   plan-sized.

A walk over a PR's threads, `/code-review` output or a plan's questions
skips 1 and 2 and starts at 3, in whatever session the Owner asks.

If you're the review session and the Owner asks to walk, queue the card
(`personal-codebase-review` "Show it") and point at it rather than walking
here.

## Start

1. **Find a walk already under way.** Look for `specs/handoffs/walk-*.md`
   and `.scratch/walk-*.md` whose `Source:`
   matches. If one exists, this is a resume: skip to "Each item" at its
   first `Outcome: pending` item, or to "End" when none is pending (its
   `skipped` items still get their second pass). Trust the file, not the conversation: a
   respawned or summarized session may remember answers the file never got,
   and the file wins.
2. **Collect the items.** From a tracking issue, its checkboxes, with each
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
   lists decisions first, then fixes in its stated order). Otherwise
   decisions first, then by severity, keeping items that touch the same
   files next to each other.
4. **Write the walk file** before the first question, every item snapshotted
   as pending, so the order survives a respawn. Where the source isn't
   durable (`/code-review` output, a plan's questions held only in the
   conversation), copy each item's location, evidence or failure scenario,
   and recommendation into its section, so a respawned session can brief
   it without the old conversation; an issue, register or PR thread only
   needs its link. Note any order the source requires between fixes
   (#45: f11 before f1). Commit it (see "Save every
   answer"). Say how many items there are and roughly how long it'll take.

## The walk file

`{project-root}/specs/handoffs/walk-{topic}-{word}.md`, named like a
handoff (`personal-handoff`; `{topic}` such as `r1-full`). On a
workstation's shared branch, where nothing gets committed without a yes,
`.scratch/walk-{topic}-{word}.md` instead. If a task branch is cut
mid-walk, move the file to `specs/handoffs/` and commit it there.

Which branch: a task branch with no open PR, or, when the items are a PR's
own review threads, that PR's branch. Never a review PR's branch: nothing
else rides in a review PR (codebase-review.md), and it can merge mid-walk.
After `personal-codebase-review`, that's the walk card's own assigned branch
(on a workstation, a task branch cut for the walk), never the review
session's. The walk file there is resume state only: what lasts is the
outcomes comment on the source, and the branch ends with no net change.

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
| `decided: <choice>` | A decision taken; the choice in a few words | `decided` |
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
```

- **The header**: position (`n of N`, counting every item, so a resumed walk
  shows its real place), ID, kind, severity, title; then the location, and
  `At head:` when the code moved since the review.
- **Problem**: where and how bad, in a short paragraph.
- **Options**: for a plain fix with no real alternative, what the fix
  touches and what accepting it as is would cost. Apply review.md's "Fix
  what's real": when it doesn't happen in real use today and the fix isn't
  trivial, recommend `Accept as is` and put it first.
- **Before / after**, only when it helps the call: what changes for a
  contract, a flow, a command's output or a config. Chat forms only
  (review.md "Before and after"): a short table, or a fenced before block
  and after block. A structure change gets the table, not a diagram; an
  image pair is a link. Before is the code at head; after is the
  recommended fix, and the heading says so when it isn't obvious.

Keep it to what the choice needs, phone-readable without scrolling much;
link the register entry for the rest.

**The choices, in a dialog.** One `AskUserQuestion` call, for this item
only, with the recommended option first and marked `(Recommended)`, and
`Later` last. For a decision, the real alternatives (up to two), `Defer`
and `Later`; a third alternative goes in the Options paragraph and can be
picked under "Other". For a fix, `Queue a fix`, `Accept as is`, `Defer` and
`Later`, plus a second question, `Group with <id>?`, when a neighbour lands
in the same files. When the item looks already fixed at head, that option
goes first and takes `Defer`'s slot (`Defer` stays available under
"Other"), so the call still has four options. Up to four questions in the
call, all about this item.
The dialog can cover the message, so the question names the item's ID and
title and the trade-off in a clause. Never put a second item's question in
the call.

**The answer.** A pick records its outcome. Words under "Other" are the
Owner's answer: record what they chose, put their words in `Note:`, and
ask again only if the choice is unclear. A question back is a conversation
turn: answer it and ask again. A dismissed or empty dialog records nothing
(fail closed): ask again. `Later` (or "skip") records `skipped`, walked
again in the second pass.

**Attachments.** The Owner may attach screenshots, logs or files to any
item. Use them for the answer, and put their point in `Note:` in the
Owner's words, since the walk file can't hold the attachment and the
outcomes comment is what lasts.

## Save every answer

After each answer and before the next item's message:

1. Update the item's `Outcome:` and `Note:` lines and the `Status:` line.
2. On a task branch (always, on a runner), commit only the walk file:
   `record r1.f18 outcome: decided` (72-character subject, the usual
   trailers).
3. On a runner, push. A rejected push gets the usual retries; if it still
   fails, stop and say so before asking anything else, since an unpushed
   answer dies with the container.

The next question may be the container's last turn, which is why the push
comes before it, every time. On a workstation's shared branch nothing is
committed; the `.scratch/` file holds the state.

## End

1. **Skipped items.** Walk each `skipped` item once more. A second skip
   records `skipped twice`, listed in the tally.
2. **Tally.** Counts by outcome and the `fix` groups, as one short block.
3. **One choice dialog** for what happens next, each a separate question.
   Record the answers, and each action as it's done with its link (the
   comment, the cards), on an `End:` line under `Status:`, committed (on a
   runner, pushed) like an answer, so a respawn finishes only what's left:
   - Post the outcomes to the source: on a tracking issue, one comment
     (in an estate, one per issue, each listing only its own items)
     listing every item's outcome and note (the next review's fix review
     can cite it as the `Resolution:` for `decided`, `accepted` and
     `deferred` findings), ending with the GitHub comment footer; on a PR,
     a reply on each thread, and one comment for the body-only findings.
     Don't tick checkboxes: a tick means a
     remediation PR opened.
   - Hand off the remediation: the `fix` groups and the `decided` items
     that need work (r1.f18's `test.yml`). For a register source, first
     judge whether the set is
     plan-sized (codebase-review.md "Planning the remediation"): more than
     three groups, an order between groups, a group that spans repos, or
     a `decided` item that needs design before code. Then ask, the
     recommended option first:
     - `Plan the remediation in a new session`, recommended when
       plan-sized: one `[deep]` session, handed over as core.md "Queue
       sessions" describes, titled `[deep] Plan r{N} remediation`. Its
       prompt carries every group and item with its outcome and note, the
       source and the register, and asks for codebase-review.md's
       planning session. The planning session queues the fix cards, not
       this one.
     - `One session per group`, recommended otherwise: one session per
       `fix` group and per `decided` item that needs work (each is its own
       PR), handed over as core.md "Queue sessions" describes (on a runner,
       started on its tier's model after one dialog; elsewhere a card),
       each title starting with the fix's tier, numbered with `after`
       where the source requires an order.
     - `Not now`.

     Only a register source gets the planning option: the planning
     session posts to the tracking issue and its cards carry fix claims,
     which other sources don't have. They get the other two.

     Findings from a register get `personal-codebase-review` "Show it"'s
     prompt (finding IDs, the tracking issue, fix claims); others cite
     their PR thread or carry the finding's text. A walk over a PR's own
     threads skips the question and makes its `fix` items in that PR,
     after the walk, as review.md's triage does.
   - Record a decision that sets a lasting rule as an ADR or a spec edit,
     on the walk's task branch, shipped with `personal-ship-pr`. A walk
     that ran on a workstation's shared branch proposes a task branch
     first (core.md "Cut a task branch off a shared branch").
4. **The walk file.** Once its content is posted or promoted, `git rm` it
   and commit (on a runner, push); on a workstation's shared branch,
   delete the `.scratch/` file and commit nothing. After `Not now` with
   nothing posted, keep it and say so: it's the only record of the fix
   groups. A walk on a PR's branch
   removes it in its last push; `personal-ship-pr`'s merge-ready check
   catches one left behind. If the branch ends with no net change, say so:
   deleting it is the Owner's call.

## Don't

- Don't batch items into one dialog, or decide one the Owner skipped.
- Don't walk a codebase review in the session that ran it: its context is
  long and every turn re-sends it. Queue the walk card instead.
- Don't run the walk through a page. A walk on an Artifact page with picks
  and discuss flags was tried and dropped: no attachments, and every action
  that needed an agent woke a session anyway.
- Don't fix anything in the walk session, mid-walk or at the end, and
  don't plan the remediation here either. A `fix` outcome queues work; the
  walk keeps going, and the work runs in sessions started for it, each at
  its own tier. The one exception is a walk over a PR's own threads,
  whose fixes land in that PR after the walk (End, step 3). The walk's context is long and every call re-sends it, so
  a fresh session is the cheaper place to plan and fix.
- Don't edit `specs/reviews/`. The register's status is the next review's
  call; the walk's outcomes reach it through the source.
- Don't post to GitHub item by item. The commits carry the state; the
  source gets one summary at the end, after the Owner says yes.
