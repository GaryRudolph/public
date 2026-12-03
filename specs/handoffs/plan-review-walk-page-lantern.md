# Plan: make the post-review order obvious, and walk on a page

Status: mock in progress. Page: https://claude.ai/artifact/6KbTcDLSAFffuPYZd6yXwP
(six r2 findings, replayed at 0dcb5e6). Next: the Owner works the page,
then says "triage the walk". No skill or standard edited yet.

## Context

After a codebase review (lolay/infrastructure r9), the Owner gets four things at
once: a summary artifact, a draft review PR in its ship loop (Copilot threads
arriving), a tracking issue, and an offer to walk. Nothing says which comes
first or which are the agent's. The Owner went to the review PR's feedback
first, which is the one thing that's entirely the agent's job.

The walk itself is chat-only: one item per turn, each turn re-sending a long
context. For 20+ items that's the most expensive way to collect answers that
are mostly "take the recommendation". The Owner wants to read and pick on a
page, bring only real discussions to chat, and never discuss on the page.

## Diagnosis

1. No "you are here". `personal-codebase-review` "Show it" ends with the PR,
   the issue, the walk offer and the remediation offer in one paragraph; the
   terminal summary lists artifacts, not next steps.
2. Agent work and Owner work aren't split. The review PR's Copilot round is
   `personal-ship-pr`'s; the Owner's only act on that PR is merge.
3. Two pages for one job: the summary shows the decisions, the walk asks
   about them again in chat.
4. The walk can't start where the review ran (never on the review PR's
   branch), so on a runner it's a card the Owner has to know about.
5. Chat per item is costly and gives no overview.

## Proposal

### A. One fixed order, printed everywhere the Owner looks

A numbered "Next" block in the terminal summary, on the page, and at the top
of the tracking issue, each step saying who acts:

1. You: work the walk page.
2. Agent: the review PR's ship loop. Its Copilot threads are about the
   record, not the findings; you merge when it reports merge-ready.
3. You: say "triage the walk". Picks are recorded; one discussion card is
   queued per flagged item.
4. You: run the discussion cards, each writing its answer back to the page.
5. You: say "close the walk" once every item shows decided. Outcomes go to
   the issue; remediation is offered.
6. Agent: remediation.

Steps 1 and 2 run in parallel; 3 needs 1, not 2. With no flags, 3 and 5 are
one turn.

### B. The summary page is the walk page

`personal-codebase-review` "Show it" publishes one page: the summary on top,
then a card per decision and checklist finding in walk order (decisions,
then fixes in the source's order, same-file neighbours together). Each card:

- header: `3 of 26 · r9.f17 · decision · medium`, a status chip, the location,
  and an "At head" note when the code changed since the review.
- tabs, so a card stays short: Brief (the two paragraphs, default) and
  Before / after (only when the item has one).
  Before/after uses review.md's forms ("Visual changes", "Before and
  after"): a table, a text pair, a Mermaid pair, or one combined image in
  the page's `assets` store. Before is the code at the review's head;
  after is the recommended fix, and the tab says so.
- below the tabs, always visible: choices as radio buttons, recommended
  first and labelled, none preselected (unpicked is pending); a note box
  that warns when accept has no reason or defer no trigger; then a
  "Discuss now" button with a "Discuss later" checkbox beside it. Either one
  makes the pick a lean only: the discussion decides the item, and triage
  doesn't record the pick as an outcome.
- Discuss now sends a comment to Claude (`comments` capability,
  `sendToClaude`) anchored on the card, carrying the item ID, note and lean.
  The watching session answers by queuing that item's discussion card at
  once and writing `discussions/<id>` so the card shows it's queued. The
  page can't start a session itself: the Claude Code Remote connector
  doesn't load for a page (seen in the mock), so that stretch is dropped.
- A "Next: triage" panel at the end of the page (and a button in the
  sticky bar) once anything is answered: what triage will record and queue,
  then pre-checks with a jump link each (no pick yet; accept without a
  reason; defer without a trigger; a fix grouped with an item that isn't a
  fix), then "Send to triage", which sends "Triage the walk." to Claude the
  same way Discuss now does. The mock had no next step until this.
- Discuss later carries the Owner's note and lean into the discussion
  card's prompt at triage, the same as Discuss now.
- No Ask box. A quick question is a note or a Discuss now; the mock's
  `sample` Ask didn't work and blurred the line with discussions.

State in the `db` capability: `meta/walk` and `items/*` written by Claude,
`picks/*` written by the page (the Owner's; Claude never writes picks),
`discussions/*` written when a discussion card is queued, `outcomes/*`
written by triage and the discussion cards. Same
pattern as `personal-merge-train`'s digest.

### C. The walk skill: page mode and chat mode

`personal-review-walk/SKILL.md` gets a `## Where this sits` section (the A
order) and two modes.

Page mode, the default where the harness has Artifact and `db`:

1. Page: the Owner picks and notes; Discuss now queues a card right away
   (one short turn here); Discuss later waits for triage. No discussion on
   the page.
2. Triage: read the rows once, write an outcome for every picked item not
   marked for discussion, queue one card per Discuss later item (`[deep] Discuss r9.f17 <title>`), each prompt
   standing alone (brief, note, lean, page URL, source). Three or more
   flags: offer one card that walks them in sequence, since each card
   reloads the standards. Unpicked items stay pending.
3. Discussion cards: today's "Each item" flow and dialog for one item; the
   answer is written to `outcomes/<id>`, then the card ends.
4. Close: when every item has an outcome, write the walk file from the rows,
   then End as today (tally, one comment on the source, remediation offer).

Chat mode (no Artifact tool, or "walk it in chat"): today's flow unchanged.

The rows are the state while the walk is open; a respawn reads them first.
The walk file is written once at close, not after every page answer.


### D. Standards and docs that move with it

- `standards/core.md` "Walk review outcomes": page first, cards for flagged
  items; then `make -C agents cursor-core-rule`.
- `standards/codebase-review.md` "Outputs": one sentence on the order.
- `personal-codebase-review/reference.md`: the Next block in "Terminal
  summary" and "Issue"; "Summary" notes the page carries the walk cards.
- `plugins/personal/README.md` sections for both skills; `plugins/README.md`
  "A day with it" if it shows the walk.

## Files

- `plugins/personal/skills/personal-review-walk/SKILL.md`
- `plugins/personal/skills/personal-review-walk/templates/walk.html` (new,
  from the mock)
- `plugins/personal/skills/personal-review-walk/reference.md` (new: row schema)
- `plugins/personal/skills/personal-codebase-review/SKILL.md` "Show it",
  `reference.md`
- `plugins/personal/skills/personal-standards/core.md`, `standards/codebase-review.md`,
  generated `plugins/personal/cursor/rules/personal-core.mdc`
- `plugins/personal/README.md`, `plugins/README.md`

## Verification

- `make -C agents validate test`.
- The mock: picks, one Ask, one unpicked, one flag; triage records and queues
  one card; the card writes its outcome back; close shows the comment and
  remediation offer without posting.
- Phone width check of the template.

## Not doing

- No change to the per-item content rules, the outcome vocabulary, or "the
  walk never fixes".
- No change to the ship loop on the review PR.
