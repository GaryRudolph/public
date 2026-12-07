---
name: personal-codebase-review
description: >-
  Reviews the default branch, not a diff: incremental since the last
  logged review, full, or estate across coordinating repos, with a
  findings register in specs/reviews/. Use for "review main", "codebase
  review", "full review", "incremental review", "review since the last
  review", "estate review", "review across repos", "is a review due", or a
  the review before a milestone's check-in.
---

# personal-codebase-review

Runs [`../personal-standards/standards/codebase-review.md`](../personal-standards/standards/codebase-review.md),
which says what each kind covers, when one is due, what the record looks
like, and what the outputs are. Read it first; this file doesn't repeat it.
[`reference.md`](reference.md) has the templates, the dimension prompts, the
hotspot formula, and the harness table.

This is a review of `main`, not of a branch. A branch's own review is its
PR's draft round ([`personal-ship-pr`](../personal-ship-pr/SKILL.md)).
Where the harness already reviews code (Claude Code's `/code-review`,
`codex exec review`), call it; this skill adds the range, the dimensions
the harness doesn't cover, the verifier and the record.

## Modes

| Mode | Does | Writes |
| --- | --- | --- |
| `status` | Reports the last review, the anchor, days and churn since, and whether a review is due | Nothing |
| `incremental` | Line-level review of `<anchor>..<head>`, drift pass, fix review | Register, summary, log row |
| `full` | Architecture, contracts, boundaries, hotspots at `<head>`, fix review | Register, summary, log row |
| `estate` | Architecture and duplication across member repos | Register and summary in the home repo; in every member, a log row and the findings delegated to it |

With no mode, run `status` and propose one. A `Review due` line in a
shipped PR's report is for the Owner to act on, not a trigger.

## Procedure

### 1. Facts

```bash
python3 -I "${CLAUDE_PLUGIN_ROOT:-<plugin root>}/skills/personal-codebase-review/scripts/review_log_facts.py" [--members <list|glob>] [<repo>]
```

It fetches the default branch and prints the facts the steps below read
(among them each logged review's tracking issue beside its findings'
statuses, `review_issues`); it decides nothing. A
`found=outside local history` anchor means the fetch couldn't deepen: fix
that, don't fall back to a full review. A
`github: error` line means `gh` couldn't list the owner's repos (a runner
bound to its own repos): use the harness's repo listing (`list_repos`) or
ask.

In `estate` mode, read reference.md "Estate" now: it adds to steps 2, 5, 6
and 7.

### 2. Choose

Apply the standard's "When" table to the facts. Say which kind and why in
one line. `status` stops here. Switch to `full` only when there's no log or
the anchor isn't reachable from the default branch. A large range stays
incremental, split into path slices from the facts' `since_anchor_by_dir`
(the standard's "Large ranges"; reference.md "Slices"): show them and wait
for a yes.

### 3. Branch

The record lands through a PR, so it's written on a task branch cut from the
fetched default branch (core.md "Cut a task branch off a shared branch"):
`review/r{N}-{kind}`, or the harness's assigned branch. In an estate, the
home repo and every member get their own branch. Never review the checked-
out branch's working tree: read the default branch at its head SHA
(`git show <sha>:<path>`, `git archive <sha> | tar -x -C .scratch/r{N}`).

### 4. Review

Dispatch fresh-context reviewers, one per dimension, fewer than 10, on the
strongest model the harness has (reference.md "Reviewers"). Each gets its
prompt from reference.md "Dimension prompts", the range or scope, the
repo's specs and ADRs, the accepted findings (id, location, reason) as
known and not to be raised again unless the code there changed, and the
severity floor.

- `incremental`: correctness is the harness's range review. Its level
  comes from the range's commits: the highest `Review tier:` sets it
  (`[skim]`/`[skip]` low, `[check]` medium, `[study]` high), any risk tag
  adds one, up to `xhigh`; a commit with no `Review tier:` line counts as
  `[check]`. On Claude Code, run
  `/code-review <level> --max-findings all <from>..<to>`; elsewhere,
  reference.md "Harnesses". A split range: reference.md "Slices". Then the
  drift, tests and duplication reviewers on the whole range.
- `full`: architecture, contracts, boundaries, test strategy, dependencies
  and security posture over the whole tree at `<to>`, then hotspots: the
  facts' top files split across at most two fresh correctness reviewers,
  each reading its files whole at `<to>` (the harness's `/code-review`
  reviews a diff, and a hotspot needs the file). On Claude Code, run the
  dimension reviewers and the verifier as one workflow (the Workflow tool;
  load the `workflow-authoring` skill first, keep it under 10 agents).
  Asking for a full review is the Owner's opt-in to that workflow. Where
  the Workflow tool isn't available, dispatch the same fresh reviewers and
  verifier with the `Agent` tool.
- `estate`: one reviewer for architecture across the members (who owns
  what, the contracts between them), one for duplicated code across them.
  No line review.

Then one verifier, also fresh, tries to disprove each finding (reference.md
"Verifier"). Drop what it can't support; keep the count.

### 5. Fix review

For every open finding in the facts, read its fix claims (the facts'
`fix_claims`, with the commit that added each), its issue and any PR citing
its ID, and the code at its location at `<to>`. Set the new status, write
it back in this review's PR and `git rm` every claim you read, as
codebase-review.md "Closing the loop" says. Report `other_status_findings`
too, and normalize their status while you're there.

Then list the earlier tracking issues this review closes
(codebase-review.md "Closing the loop", "Closing issues"). Start from the
facts' `review_issues`: for each earlier review's issue, read the issue
(`gh issue view <n> --json state,body`, a read; elsewhere the harness's
GitHub tools) to see which findings it lists, since low and info findings
have no item, and skip one that's already closed. An issue qualifies when
every finding it lists is final at the status you just set: `fixed`,
`accepted` or `deferred` (a `decided` finding is not final until you
set it `fixed`, having found its work done in the code). The facts print statuses as registered before this review, and
whether they add up to final is your call. Keep the list for step 7; one
`Closes #<n>` line per issue goes in the PR body. An estate adds to this:
reference.md "Estate".

### 6. Write the register, then the summary

The register first, from the verified findings (reference.md "Register").
Then the summary, derived from the register (reference.md "Summary"): it
follows review.md's layout and the standard's sections, with the
decisions as before/after and a recommendation each, diagrams only where
structure changed (before at `<from>`, after at `<to>`, review.md
"Diagrams"), and "Previously accepted" last. Add the log row; create
`specs/reviews/README.md` from reference.md "Log" if it's missing.

Propose a rule for findings that recur, in "Rules changed"
(codebase-review.md "Closing the loop"). Write rules only to the repo under
review, and only as part of this PR when they're a line in its `AGENTS.md`
or `REVIEW.md`; anything else is a decision.

### 7. Show it

Publish the summary as an Artifact page where the harness has one, and
print the terminal summary (reference.md). Commit the record on the task
branch (on a runner, push). Then, without asking (codebase-review.md
"Outputs"), in this order: open the tracking issue, which follows
reference.md "Issue"; put its number in the log row and commit (on a runner,
push); then open the review PR as a draft and run
[`personal-ship-pr`](../personal-ship-pr/SKILL.md) on it, and when it
reports merge-ready, walk the findings (below). Opening the PR
starts the ship loop, so every commit the record needs lands before it.
The PR body is the summary, with its `Review tier: [skim]` line and,
after it, the step 5 list as `Closes #<n>` lines (reference.md "Summary").
The PR body guard needs both the `## Review guide` heading and the
`Review tier:` line; the summary template has them. An estate changes this order: reference.md
"Estate".

The walk, started without asking once the review PR is merge-ready: run
[`personal-walk`](../personal-walk/SKILL.md) over the tracking issue in
this session, with the register's full entries as its items (reference.md
"Walk" has what to hand it). No card is queued: the walk is the
mechanism of the check-in and of every other review, and the review
session is its home. The walk takes the decisions first, then the
checklist findings. A review with no decisions and no checklist findings
skips the walk and says so. The ship loop holds the session while CI
runs, which is why the walk follows it; the walk's items don't depend on
the PR, so the Owner may merge the PR mid-walk.

End the report with the "Next" block (reference.md "Terminal summary"), so
the Owner knows the order: the review PR's ship loop (its review threads
are the agent's; the Owner only merges), the walk, then what the walk
hands off.

No fixes here. The walk hands the remediation to `personal-plan` as a set
of fixes (codebase-review.md "Outputs"), which asks "Start the
orchestrator now?" and runs it in a fresh session. If the Owner asked for
the fixes unattended too ("fix them unattended", "make everything merge
ready"), run `personal-plan` on the register and the tracking issue once
the record is pushed instead of walking, with the register's own
recommendations as the plan's decisions: reversible ones go ahead, and
the one-way ones reach the Owner's walk at the run's first check-in.

## Don't

- Don't review a task branch and log it: squash merges erase its SHAs.
- Don't fix findings in the review PR. Remediation is its own PRs.
- Don't close a tracking issue yourself, and don't put a closing keyword
  in a remediation PR (`Part of #N`). Only the review PR's `Closes #N`
  does, through the Owner's merge.
- Don't raise an accepted finding again unless the code under it changed;
  cite the old ID when it did.
- Don't let the reviewer that wrote the code review it, and don't count an
  agent's review as a person's.
- Don't decide a `decision` finding. Recommend, and wait for the Owner.
