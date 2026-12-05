# personal-review-walk reference

Rare branches for [`SKILL.md`](SKILL.md), read when it names them.

Contents:

- [Where this sits](#where-this-sits): the order after a codebase review.
- [Hand off the remediation](#hand-off-the-remediation): End, step 3.
- [Don't](#dont): why the walk isn't a page.

## Where this sits

After a codebase review, in this order (`personal-codebase-review` prints the
same list as its "Next" block):

1. The review session opens the tracking issue, queues this walk as a
   `[deep]` card, then opens the draft review PR. It doesn't walk. An
   estate review queues the card last instead, once every member issue
   exists, so the card can list them (`personal-codebase-review`
   reference.md "Estate").
2. The review PR runs its own ship loop. Its review threads are about the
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

## Hand off the remediation

From SKILL.md "End", step 3:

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
    started on its tier's model after one question; elsewhere a card),
    each title starting with the fix's tier, numbered with `after`
    where the source requires an order.
  - `Not now`.

  Only a register source gets the planning option: the planning
  session posts to the tracking issue and its cards carry fix claims,
  which other sources don't have. They get the other two.

  Findings from a register get the remediation prompt
     codebase-review.md "Outputs" describes (finding IDs, the tracking issue, fix claims); others cite
  their PR thread or carry the finding's text. A walk over a PR's own
  threads skips the question and makes its `fix` items in that PR,
  after the walk, as review.md's triage does.

## Don't

A walk on an Artifact page with picks
and discuss flags was tried and dropped: no attachments, and every action
that needed an agent woke a session anyway.
