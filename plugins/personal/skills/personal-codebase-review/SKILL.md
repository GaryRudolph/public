---
name: personal-codebase-review
description: >
  Review the default branch rather than a diff: an incremental review of
  every line since the last logged review (the harness's own review on the
  commit range, at the level its PRs' tiers and risk tags set, plus a drift
  pass and a fix review of open findings), a
  full review of architecture, contracts, boundaries and hotspots at one
  commit, or an estate review of architecture and duplicated code across
  repos that coordinate, with or without a workspace repo. Writes a
  findings register and a PR-shaped summary to specs/reviews/, logs the
  review with its commit range so the next incremental knows where to
  start, and drafts the review PR and a tracking issue; remediation is
  separate, or personal-merge-train when the Owner asks for the fixes
  unattended too. Modes: status, incremental, full, estate. Triggers:
  "review main", "codebase review", "full review", "incremental review",
  "review since the last review", "estate review", "review across repos",
  "is a review due", and a milestone's review gate. A "Review due"
  line in a shipped PR's report is information for the Owner, not a
  trigger.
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

With no mode, run `status` and propose one.

## Procedure

### 1. Facts

```bash
python3 -I "${CLAUDE_PLUGIN_ROOT:-<plugin root>}/skills/personal-codebase-review/scripts/review_log_facts.py" [--members <list|glob>] [<repo>]
```

It fetches the default branch (unshallowing a shallow clone, so anchors and
hotspots are real) and reads the log and registers from it, not from the
checked-out branch. It prints, per repo: the default branch and
its head SHA, the log's rows, the last anchor and whether it's still on the
default branch, days and changed lines since it by bucket, hotspots, the
open, accepted and oddly-statused findings in earlier registers, the fix
claims not yet read, the findings delegated from an estate, unmerged
`review/r*` branches, the last estate's members, and the next `r{N}` (past
any unmerged review). Across an estate it ends with the `estate rollup`:
each home finding's `Contained:` names and their status in each member. A `found=outside local history` anchor means the fetch
couldn't deepen: fix that, don't fall back to a full review. From a workspace it reads `repos.mk` and looks
for each member inside the workspace, then beside it (how a runner clones
repos), and says which matched; with `--members`
it matches names or a glob against the folders beside the repo (for a
workspace, inside it and then beside it) and, with
`gh`, the owner's GitHub repos; a `github: error` line means `gh` couldn't
list them (a runner bound to its own repos), so use the harness's repo
listing (`list_repos`) or ask. It decides nothing.

### 2. Choose

Apply the standard's "When" table to the facts. Say which kind and why in
one line. `status` stops here. Switch to `full` only when there's no log or
the anchor isn't reachable from the default branch. A large range stays
incremental: over about 8,000 changed lines, propose path slices from the
facts' `since_anchor_by_dir` (each under the cap, related paths together,
generated and vendored paths left out), show them with their line counts,
and wait for a yes (the standard's "Large ranges").

For `estate`, settle members and home before anything else: `repos.mk`,
else the last estate's members, else ask the Owner for a list or wildcard (a
plain question, since the answer is open) and re-run the facts with
`--members`. Show the resolved list (cloned, on GitHub only) and the home
repo, and wait for a yes in the choice dialog. Members that aren't cloned
are cloned read-only into `.scratch/estate/` for the review, or, on a
runner, attached first (`add_repo`) when the harness allows it.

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

- `incremental`: correctness is the harness's range review, at the level
  review.md "Review levels" sets from the highest `Review tier:` line and
  risk tags among the range's commits. On Claude Code, run
  `/code-review <level> --max-findings all <from>..<to>`; elsewhere,
  reference.md "Harnesses". A split range
  gets one correctness review per slice, limited to the slice's paths
  (reference.md "Slices"). Then the drift, tests and duplication reviewers
  on the whole range.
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
its ID, and the code at its location at `<to>`. Set the new status per the
standard and write it back in this review's PR: the `Status:` and
`Resolution:` lines in the earlier register, and the Outcome cell of each
earlier review touched. `git rm` every claim you read, borne out or not; a
claim the code doesn't bear out goes in the `Resolution:` line. Report `other_status_findings` too, and normalize
their status while you're there.

In an estate, set each home finding with a `Contained:` line from the
facts' `estate rollup`: `fixed` once every finding it names is fixed in its
member, else still `open` with what's left in `Resolution:`. Don't edit
member registers from here; each member's own reviews set those.

### 6. Write the register, then the summary

The register first, from the verified findings (reference.md "Register").
Then the summary, derived from the register (reference.md "Summary"): it
follows review.md's layout and the standard's sections, with the
decisions as before/after and a recommendation each, diagrams only where
structure changed (before at `<from>`, after at `<to>`, review.md
"Diagrams"), and "Previously accepted" last. Add the log row; create
`specs/reviews/README.md` from reference.md "Log" if it's missing. In an
estate, delegate each finding that needs work in a member: write it into
that member's own register under the member's next `r{N}` (reference.md
"Register"), add its `Contained:` line in the home, and write each member's
`estate` row.

Name findings that recur (twice across reviews, or three times in this one)
and propose the rule in "Rules changed". Write rules only to the repo under
review, and only as part of this PR when they're a line in its `AGENTS.md`
or `REVIEW.md`; anything else is a decision.

### 7. Show it

Publish the summary as an Artifact page where the harness has one, and
print the terminal summary (reference.md). Commit the record on the task
branch (on a runner, push). Then, without asking (codebase-review.md
"Outputs"), in this order: open the tracking issue, which follows
reference.md "Issue"; put its number in the log row and commit (on a runner,
push); queue the walk card (below), so the Owner can start walking while
the PR's loop runs; and only then open the review PR as a draft and run
[`personal-ship-pr`](../personal-ship-pr/SKILL.md) on it. Opening the PR
starts the ship loop, so every commit the record needs lands before it.
The PR body is the summary, with its `Review tier: [skim]` line. The PR body guard
needs both the `## Review guide` heading and the `Review tier:` line; the
summary template has them. In an estate, the home issue and PR first, then
one PR per member, each with its log row and delegated register, a body
from reference.md "Member PR", and the member's own issue for its
delegated findings. Delegated findings get their remediation in their
member, like any finding there. An estate queues the walk card last, once
every member issue exists, since the card lists them; not before the home
PR.

The walk, queued without asking: one card,
`[deep] Walk r{N} findings`, that runs
[`personal-review-walk`](../personal-review-walk/SKILL.md) over the
tracking issue in a session of its own (reference.md "Walk card" has the
prompt). `[deep]` because the walk is back and forth and its calls are
design and security judgment. A card, not a started session, even on a
runner with `create_session` (core.md "Queue sessions"): the walk waits on
the Owner from its first message, so starting it early buys nothing. This session doesn't walk, even when asked:
its context is long and every turn re-sends it, so point at the card. A
review with no decisions and no checklist findings skips the card and says
so. On a workstation without cards, offer to start the walk in a new
session, and print the prompt.

End the report with the "Next" block (reference.md "Terminal summary"), so
the Owner knows the order: the walk card, the review PR's ship loop (its
Copilot threads are the agent's; the Owner only merges), then what the walk
hands off.

Remediation isn't part of this run, and no fix is written in this session,
unless the Owner asked for the fixes too ("fix them unattended", "make
everything merge ready"): then run
[`personal-merge-train`](../personal-merge-train/SKILL.md) once the record
is pushed, with the register and the tracking issue as its source, and
queue no walk card (the train asks its own questions once).
Otherwise the walk card hands off the remediation at its end, as separate
PRs that cite finding IDs: when the fixes are
plan-sized, one `[deep]` planning session first, as codebase-review.md
"Planning the remediation" says: its prompt names the register, the
tracking issue and the finding IDs, and asks for that planning session,
which queues the per-group prompts below. Otherwise one card or session per group of
findings that land together, handed over as plan-execution.md "Handing work to another
session" says, each prompt behind its header (the repo the findings land
in, the model for the fix's tier). Without a planning session,
a group waits only where the source requires an order, numbered with
`after` (core.md "Queue sessions"); the rest are unnumbered and can start at
once. Each prompt names
its finding IDs and the tracking issue, and says: cite both in the PR
description (`Fixes r7.f1`, `Part of #<issue>`, no closing keyword); add a
fix claim per finding at `specs/reviews/r{N}/f{K}.md` (reference.md "Fix
claim"), and touch nothing else in `specs/reviews/`; when the PR opens,
tick those findings' boxes in the issue and append the PR link. A remediation prompt names no branch to cut: "work on your assigned branch (on a
workstation, cut `fix/<slug>` off the default branch)" (git.md "Task
branches and shared branches").

## Don't

- Don't review a task branch and log it: squash merges erase its SHAs.
- Don't fix findings in the review PR. Remediation is its own PRs.
- Don't raise an accepted finding again unless the code under it changed;
  cite the old ID when it did.
- Don't let the reviewer that wrote the code review it, and don't count an
  agent's review as a person's.
- Don't decide a `decision` finding. Recommend, and wait for the Owner.
