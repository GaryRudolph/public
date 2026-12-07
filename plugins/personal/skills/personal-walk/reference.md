# personal-walk reference

Rare branches for [`SKILL.md`](SKILL.md), read when it names them.

Contents:

- [Hand off the remediation](#hand-off-the-remediation): End, step 3.
- [After a codebase review](#after-a-codebase-review): where the walk sits in its order.
- [Don't](#dont): why the walk isn't a page.

## Hand off the remediation

From SKILL.md "End", step 3. The walk fixes nothing and starts no sessions
itself. A `fix` group or a `decided` item that needs work is a set of fixes,
and a set of fixes is a plan: `personal-plan` turns it into
`specs/<topic>.md` with one milestone per group, tags it, takes the
Owner's review, makes the Execute or Orchestrate call and hands the run to a
fresh session ([solo.md](../personal-standards/standards/solo.md#execution-starts-fresh)).
So the question at End is one, recommended option first:

- `Plan the remediation now`: start `personal-plan` in this session with
  every group and item, its outcome and note, the source and, for a register
  source, the register and fix claims codebase-review.md "Outputs"
  describes. The plan's own review is the Owner's next stop.
- `Not now`: keep the walk file (SKILL.md "End", step 4), since it is the
  only record of the fix groups.

A walk over a PR's own threads skips the question and makes its `fix` items
in that PR after the walk, as review.md's triage does.

Findings from a register carry the finding IDs, the tracking issue
(`Part of #N`, never a closing keyword) and fix claims into each step, so a
remediation PR cites them as codebase-review.md "Outputs" says. Other
sources carry their PR thread or the finding's text.

## After a codebase review

`personal-codebase-review` runs this skill over its tracking issue itself,
once the record is pushed, the issue is open and the review PR is a draft;
it queues no card. In an estate the home issue's items come first, then each
member issue the review lists (the home issue only names delegated
findings), each with its own register. The review PR runs its ship loop
alongside: its review threads are about the record, not the findings, so
they are the agent's to work and the Owner only merges the PR when it
reports merge-ready.

## Don't

A walk on an Artifact page with picks and discuss flags was tried and
dropped: no attachments, and every action that needed an agent woke a
session anyway.
