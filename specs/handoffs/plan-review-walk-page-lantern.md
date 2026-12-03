# Plan: make the post-review order obvious, and walk in a card

Status: design settled after a mock. The page-based walk was tried
(https://claude.ai/artifact/6KbTcDLSAFffuPYZd6yXwP) and dropped: too clunky,
and it can't take screenshots or other attachments. The walk stays in chat,
in its own `[deep]` card. No skill or standard edited yet.

## Context

After a codebase review (lolay/infrastructure r9), the Owner gets four things at
once: a summary artifact, a draft review PR in its ship loop (Copilot threads
arriving), a tracking issue, and an offer to walk. Nothing says which comes
first or which are the agent's. The Owner went to the review PR's feedback
first, which is the one thing that's entirely the agent's job.

The walk belongs in chat: one item at a time, with room to push back and
attach screenshots. Run in the review session it bloats a context that's
already long, and every turn re-sends it. Run in its own card it starts
lean: the standards, the register and the walk file.

## What the mock taught

- Picking on a page was fine for clear-cut items and clunky for anything
  else; real discussions want chat.
- Every page action that needed an agent (Discuss now, Send to triage)
  went through a comment that woke the review session anyway.
- Worth keeping: a fixed "what's next" order, a position header per item,
  before/after when it helps, and "discuss later" as a deliberate skip.

## Proposal

### A. One fixed order, printed where the Owner looks

The review session ends its last report, the summary page and the tracking
issue with a numbered "Next" block, each step saying who acts:

1. You: open the walk card (`[deep] Walk r9 findings`), already queued.
2. Agent: the review PR is in its ship loop. Its Copilot threads are about
   the record, not the findings; skip them. You merge when it reports
   merge-ready. Runs alongside 1.
3. You, in the walk card: one item per turn. Pick, push back, attach
   screenshots. "Later" skips an item to the second pass.
4. Walk card, at the end: tally, one comment on the tracking issue, then the
   remediation cards (or a `[deep]` planning session when plan-sized).
5. Agent: remediation, in the sessions step 4 starts.

### B. The review session queues the walk card unasked

`personal-codebase-review` "Show it": after the issue and the draft PR, queue
the walk card without asking (a runner: a card; a workstation: offer a new
session, as now). Tier `[deep]` (Opus, high effort): the walk is back and
forth, and the calls are design and security judgment. The prompt stands
alone: the header and preflight, the register path and the commit it's at on
the review branch, the tracking issue, the item order, and "run
`personal-review-walk`". The review session doesn't walk, even when asked
mid-session; it points at the card.

### C. The walk skill runs as that card

`personal-review-walk/SKILL.md`:

- New `## Where this sits`: the A order, so a card knows its place.
- Start: a walk normally runs in its own `[deep]` session started from the
  review's card. Its branch is that session's own assigned branch, never the
  review PR's (nothing else rides in a review PR, and it can merge
  mid-walk). The walk file there is resume state only; the record that
  lasts is the outcomes comment on the tracking issue (and the next review's
  fix review reads it from there).
- Each item is one concise chat message in a fixed layout that mirrors the
  mock's card, then the dialog:

  ```markdown
  **1 of 5 · r2.f1 · fix · high** Cursor hook rewrite drops `cd X &&`
  `agents/cursor/hooks/enforce-denylist.sh:136-185`

  **Problem.** One short paragraph: what's wrong, who hits it, how bad.

  **Options.** One short paragraph: the recommendation, each real
  alternative and its cost, why the recommendation wins.

  **Before / after** (only when it helps the call)
  | Command | Before | After |
  | --- | --- | --- |
  | `cd build && rm -rf *` | `rm -rf *` | unchanged |
  ```

  Then the `AskUserQuestion` dialog with the same options, recommended
  first. An "At head" line goes under the location when the code changed
  since the review. Before/after uses chat forms only (review.md "Before and
  after": a table or a fenced before/after pair; an image pair as a link).
  The `Status:` line in the walk file carries the same `n of N`.
- The dialog gains `Later` as the plain word for skip: recorded `skipped`,
  walked again in the second pass, as today.
- Attachments: the Owner can drop screenshots or files on any item; record
  their point in `Note:` in the Owner's words, since the walk file can't
  hold the image.
- End stays as it is (tally, comment, remediation, `git rm` the walk file).

### D. Standards and docs that move with it

- `standards/core.md` "Walk review outcomes": runs in its own `[deep]` card
  the review queues; then `make -C agents cursor-core-rule`.
- `standards/codebase-review.md` "Outputs": the order, and the walk card
  queued unasked.
- `personal-codebase-review/reference.md`: the Next block in "Terminal
  summary", "Summary" and "Issue"; a "Walk card" prompt template.
- `plugins/personal/README.md` sections for both skills; `plugins/README.md`
  "A day with it" if it shows the walk.
- Remove `specs/handoffs/review-walk-mock.html` and this plan before the PR
  is marked ready.

## Files

- `plugins/personal/skills/personal-review-walk/SKILL.md`
- `plugins/personal/skills/personal-codebase-review/SKILL.md`, `reference.md`
- `plugins/personal/skills/personal-standards/core.md`,
  `standards/codebase-review.md`, generated
  `plugins/personal/cursor/rules/personal-core.mdc`
- `plugins/personal/README.md`, `plugins/README.md`

## Verification

- `make -C agents validate test`.
- Read the review skill's "Show it" end to end as a fresh agent would: the
  card is queued, the Next block printed, nothing asks the Owner where to go.
- Dry-run the walk card prompt against r2's register: it starts, resumes
  from a walk file, and ends with the comment text shown, not posted.

## Not doing

- No page-based walk, no artifact database for the walk.
- No change to the outcome vocabulary or "the walk never fixes".
- No change to the ship loop on the review PR.
