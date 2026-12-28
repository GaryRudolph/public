# Decisions

One rubric for every call the plan didn't make, whoever raises it: the root,
a worker's return, a driver's `blocked`, a review finding (from
[solo.md](../personal-standards/standards/solo.md#when-it-involves-the-owner)).

Contents: [The rubric](#the-rubric) · [Examples](#examples) ·
[What each outcome writes](#what-each-outcome-writes) ·
[A blocked child](#a-blocked-child) · [Follow-ups](#follow-ups) ·
[A set of fixes](#a-set-of-fixes)

## The rubric

Ask in this order and stop at the first yes.

1. **Already answered?** The plan, the repo's rules or a recorded decision
   says what to do. Do that. Nothing is logged.
2. **One-way?** It is a prod apply or deploy, a merge that deploys to prod
   or runs a migration, deleting data, sending to people, spending money or
   changing a public contract already consumed, it moves a security
   boundary, or it is a failure with no cause the root can name. **Stop the
   line**: park that step and keep working on the rest.
3. **Reversible?** All five hold:
   - undoing it later is a revert or a small edit in one PR, with no
     migration, data change or published release in between;
   - the repo's own specs, `AGENTS.md` and the standards already point this
     way, and the call only picks among options they allow;
   - every published contract (CLI flags, exit codes, file formats, API
     shapes, tool schemas) keeps its behavior, unless the change makes the
     code match a spec that already says otherwise;
   - it weakens no check, widens no access, moves no size or spend budget
     and adds no credential;
   - the repo reserves nothing about it to the Owner.

   **Take the recommendation, log it, queue it for the walk, and go on.**
4. **Neither, clearly?** Treat it as one-way. Doubt stops the line for that
   step only.

## Examples

| The call | Is |
| --- | --- |
| A helper's name, where a file goes, which existing pattern to copy | Already answered by the repo, or reversible |
| Scope folded into a PR, a recommendation not taken, a follow-up dropped | Reversible, and logged: the Owner may not expect it |
| A new flag's default, the wording of a message nothing parses | Reversible |
| A published flag, exit code, file format, API shape or tool schema changes | One-way, unless the spec already says so |
| Raising a timeout, a size budget or a golden to get a check green | Never the fix. Find the cause ([`prs.md`](prs.md) "Flakes") or stop the line |
| A new credential, wider access, a weaker check, a wider allowlist | A security boundary: stop the line |
| A migration, a backfill, deleting data, a prod apply or deploy, an email or a payment | One-way |
| A step the repo keeps for the Owner (a visual sign-off, a contract review) | The Owner's: stop the line |
| A hardening finding that needs a second human (required approvals, CODEOWNERS, signing) | Declined, naming its trigger (a second human with write access, or a customer asking), unless leaving it out closes off adding it later ([solo.md](../personal-standards/standards/solo.md#security-in-reviews-and-plans)) |
| A finding the code doesn't bear out, or one that repeats an accepted finding | Dropped, with the reason |

## What each outcome writes

| Outcome | In the file ([`file.md`](file.md)) |
| --- | --- |
| Already answered | Nothing |
| Reversible | A Decision log entry with its `Undo:` and PR, and a `decision` item whose `Rec:` leads with what was done |
| Stop the line | The step `parked` naming its item: `one-way` for a one-way action, `decision` for a security call, `finding` for a failure with no cause |
| Dropped | A Deviation with the reason, when someone recommended it |

A parked step holds only itself and what needs its result. Everything else
in the wave starts as usual.

## A blocked child

A driver or worker that stops with a question has handed the root a call.
Read the question and what it has pushed, apply the rubric, and reply with
[`briefs.md`](briefs.md) "Messages to a child": the answer and its `D<n>`
when the call is reversible, `Parked as C<n>` when it isn't. Never guess a
one-way call to keep a child moving. A parked driver stays alive and idle,
and gets the Owner's answer from the root after the walk.

## Follow-ups

Work a child or worker found beyond its unit is the root's to place:

- **A new step**, when the run should fix it: in the PR it belongs to while
  that PR's review is still open and
  [git.md](../personal-standards/standards/git.md#creating) "Related work
  rides along" lets it, else as a new PR row in the current milestone. Give
  it its tier
  ([`personal-plan-tag-tiers`](../personal-plan-tag-tiers/SKILL.md); doubt
  resolves down) and the next free `s{N}`. Added steps and PRs are a
  Deviation.
- **A `fix` item for the walk**, when the root isn't sure the run should
  grow.
- **Dropped with a reason**, when the code doesn't bear it out.

Never a card, and never left only in a child's report.

## A set of fixes

A list of fixes (a review's findings, a batch of issues) becomes a run only
after `personal-plan` has made it a plan: one milestone per group of fixes
that ship together, each fix a step. The planner sorts each item first, and
the root uses the same sort for anything that arrives mid-run:

| Outcome | When |
| --- | --- |
| Fix | The fix's form is decided, and it is small or medium |
| Decide, then fix | Its recommended option passes the rubric's five lines |
| Ask | It fails a line: a check-in item, with its step parked |
| Defer | It needs design before code, or it is large: a later milestone |
| Decline | The code no longer bears it out, or it repeats an accepted finding |

Grouping, for the planner and for steps the root adds:

- Items that touch the same files ride in one PR; a group too big for one
  review splits.
- Order by what later work needs: records first, then rules and specs
  before the code that cites them, then shared helpers before their users.
- Then low risk before high, so a `[study]` PR holds nothing behind it.
- Stack only where one fix needs another's code ([`prs.md`](prs.md)
  "Stacks").
