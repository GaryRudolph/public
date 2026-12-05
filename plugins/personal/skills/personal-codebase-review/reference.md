# personal-codebase-review reference

The templates, prompts and branches `SKILL.md` names at the step that uses
them; read only that section.

Contents:

- Log
- Register
- Summary
- Member PR
- Issue
- Fix claim
- Terminal summary
- Walk card
- Reviewers
- Dimension prompts
- Slices
- Verifier
- Hotspots
- Harnesses
- Schedule (optional)
- Estate

## Log

`specs/reviews/README.md`, created by the first review:

```markdown
# Reviews

Reviews of the default branch, oldest first. What each kind covers and how
the log works: the `codebase-review.md` standard. Remediation is tracked
in each review's issue; `r{N}/` holds fix claims the next review hasn't
read yet.

| Review | Date | Kind | Range | Findings | Issue | Outcome | Record |
| --- | --- | --- | --- | --- | --- | --- | --- |
| r1 | 2026-11-03 | full | ..9d02f6a | 1 high, 4 medium, 2 low | #12 | open | [summary](2026-11-03-r1-full.md) |
```

The facts script reads rows that start `| r{N} |` and splits on `|`: keep
eight cells, short SHAs in Range, and no `|` inside a cell. An `estate` row
in a member repo has that member's own number and range, and its Record is
its delegated register with the home review by name:
`[findings](2026-11-20-r8-estate-findings.md) from nowline-workspace r2`.

## Register

`{date}-r{N}-{kind}-findings.md`, written before the summary:

```markdown
# r7 incremental review: findings

- Kind: incremental
- Range: <full from SHA>..<full to SHA>
- Repo: garyrudolph/public
- Follows: r6
- Reviewers: correctness (/code-review medium), drift, tests, duplication; Opus, high
- Verifier: dropped 3 of 11
- Accepted, not raised again: r3.f2, r5.f1

## correctness

### r7.f1 - <title>

- Severity: high
- Dimension: correctness
- Kind: fix
- Location: `path/file.go:88` at 9d02f6a
- Evidence: <what the code does, with the lines>
- Verified: <how the verifier confirmed it>
- Recommendation: <the change>
- Status: open
```

An estate register adds `- Members: <name> <from>..<to>, <name> <from>..<to>`
and `- Home: <owner>/<repo>` to the header; the next estate review reads its
members from there. A finding delegated to members adds
`- Contained: nowline-core r8.f1, nowline-cloud r5.f2`, repo names as the
folders are named.

A member's delegated register, `{date}-r{N}-estate-findings.md` with the
member's own `r{N}`, has no `Members:` line, which is how the facts tell it
from a home register:

```markdown
# r8 estate review: findings delegated from nowline-workspace r2

- Kind: estate
- Range: <full from SHA>..<full to SHA>
- Home: nowline-workspace r2

### r8.f1 - Upload client duplicated with nowline-cloud

- Estate: nowline-workspace r2.f3
- Severity: medium
- Kind: fix
- Location: `client/upload.go:12` at 9d02f6a
- Recommendation: <the part of the fix that lands in this repo>
- Status: open
```

Field lines keep the `- Name: value` shape; the facts script reads
`Severity`, `Kind`, `Status`, `Location`, `Reason`, `Resolution`, `Estate`
and `Contained`. `accepted` and `deferred` need a `- Reason:` line.

## Summary

`{date}-r{N}-{kind}.md`, derived from the register, and the review PR's body:

````markdown
Incremental review of `main` from 4be1c09 to 9d02f6a (34 commits, 2,140
changed lines), following r6. Register: `2026-11-03-r7-incremental-findings.md`.

## Review guide

Review tier: [skim], records only; the decisions below are the reading.
Verdict: 1 high, 4 medium, 2 low; 2 decisions for you.
Review time: ~6 min

## Decisions for you

1. **r7.f3 Retry policy lives in two places.** Now: `sync/` retries 3 times
   with its own backoff; `upload/` uses `internal/retry`. Proposed: both use
   `internal/retry`. Options: consolidate (recommended), or document why
   `sync/` differs.
2. ...

## Fix now

- r7.f1 high: retry loop in `sync/upload.go` swallows the final error
- r7.f2 medium: ...

## Since last review

...before/after Mermaid, only where structure changed...

## Rules changed

- Proposed: `AGENTS.md` "Retries go through `internal/retry`" (r5.f4, r7.f3)

<details>
<summary>Fix review</summary>

| Finding | Was | Now | By |
| --- | --- | --- | --- |
| r6.f2 | open | fixed | #130 |

</details>

<details>
<summary>Details by dimension</summary>

...low and info findings, what each reviewer covered...

</details>

Previously accepted, not raised again: r3.f2 (vendored parser), r5.f1 (CLI flag spelling).

Closes #88
````

The `Closes #<n>` lines are in the PR body only, never in the committed
summary file, which would keep a stale keyword. One line per earlier
tracking issue that SKILL.md step 5 found all final (the issue above, #88,
is r6's); none when no issue qualifies. The Owner's merge closes them.

Keep the visible part near 300 words, and drop empty sections. A full
review replaces "Since last review" with "Architecture": the current shape
drawn from the code, beside the previous full review's when there is one.

## Member PR

The body of an estate's PR in a member repo, which carries its log row and,
when findings land here, the register of them:

```markdown
Logs nowline-workspace r2, an estate review, as r8 in this repo's review
log. Range here: 4be1c09..9d02f6a.

## Review guide

Review tier: [skim], records only; the findings are the reading.
Review time: ~2 min

1. [skim] `specs/reviews/2026-11-20-r8-estate-findings.md`: r8.f1 medium,
   upload client duplicated with nowline-cloud (from r2.f3)
2. [skip] `specs/reviews/README.md`: one `estate` row

Tracked in #<this repo's issue>, or no findings land here.
```

## Issue

Title: `r7 incremental review: 1 high, 4 medium, 2 decisions`. Body:

```markdown
Review record: <link to the summary on the review PR's branch, then on main>

Next: walk these in the "[deep] Walk r7 findings" session (one item per
turn), and merge the review PR (branch review/r7-incremental) when its
ship loop reports merge-ready; its review threads are about the record,
not these findings. The walk posts its
outcomes here and queues the fixes.

Decisions
- [ ] r7.f3 Retry policy lives in two places (recommendation: consolidate)

Fixes
- [ ] r7.f1 high: retry loop in `sync/upload.go` swallows the final error
- [ ] r7.f2 medium: ...

Remediation PRs cite the finding ID (`Fixes r7.f1`) and this issue
(`Part of #<this issue>`, never a closing keyword; the first later review
PR whose fix review finds every item here final closes it with
`Closes #<this issue>`), and add a fix claim per
finding at `specs/reviews/r7/f1.md` (the standard's "Fix claims"). When the
PR opens, tick each finding it fixes here and append the PR link to the
item. The next review's fix review records the outcome in the register, so
a fix PR touches nothing else in `specs/reviews/`.
```

Low and info findings stay out of the issue.

In an estate, each member with delegated findings gets this issue for its
own `r{N}`, titled `r8 estate review (nowline-workspace r2): 1 medium`. The
home issue checks off only what's tracked in the home; a delegated finding
is a plain line naming where it went, since the members' issues track it:

```markdown
Delegated
- r2.f3 medium: upload client duplicated (nowline-core r8.f1, nowline-cloud r5.f2)
```

## Fix claim

`specs/reviews/r7/f1.md`, one per finding, added by the remediation PR:

```markdown
Finding: r7.f1
Claim: fixed
Change: return the wrapped error after the last retry in `sync/upload.go`
Evidence: `TestUploadFails` now asserts the returned error
```

`Claim` is `fixed` or `partial`. The facts script reads the `Finding` and
`Claim` lines and the commit that added the file. In the PR's review guide
it's `[skip] specs/reviews/r7/f1.md: fix claim`.

## Terminal summary

```text
r7 incremental, main 4be1c09..9d02f6a (34 commits, 2,140 lines)
1 high, 4 medium, 2 low; 3 dropped by the verifier; 2 decisions
Fix review: r6.f2 fixed, r6.f5 still open
Record: specs/reviews/2026-11-03-r7-incremental.md (branch review/r7-incremental)
PR: #<n> (draft), issue: #<n>

Next
1. You: open the card "[deep] Walk r7 findings" (queued). One item per
   turn; Later skips one to the end.
2. Agent: PR #<n> is in its ship loop. Its review threads are about the
   record, not the findings; skip them. Merge it when it reports
   merge-ready. Runs alongside 1.
3. Walk card, at its end: outcomes posted to issue #<n>, then the fix sessions
   (or a [deep] planning session when the fixes are plan-sized).
4. Agent: the fixes, in the sessions step 3 starts.
```

Drop step 1 and renumber when the review has no decisions and no checklist
findings; replace steps 1 and 3 with `personal-merge-train` when the Owner
asked for the fixes unattended.

## Walk card

Titled `[deep] Walk r{N} findings`, queued as core.md "Queue sessions" says
(its `tldr` starting with the `[deep]` row's model and effort), with this
prompt behind the header and preflight (session-handover.md "Handing work to
another session"):

```markdown
Run personal-review-walk over the r7 incremental review's tracking issue,
#<issue> in <owner>/<repo>.

- Register: specs/reviews/2026-11-03-r7-incremental-findings.md on branch
  review/r7-incremental at <sha> (on main once the review PR from that
  branch merges).
- Order: decisions first, then fixes in the issue's order. <Any order
  between fixes, e.g. "r7.f4 before r7.f1".>
- The review PR's branch is not yours: keep the walk file on your own
  assigned branch. Nothing else rides in the review PR, and it may merge
  mid-walk.
- One item per message in the skill's layout ("n of N" header, Problem,
  Options, Before / after when it helps), then the dialog with Later last.
- At the end, the skill's End: one outcomes comment on #<issue>, then the
  remediation hand-off, planning session first when plan-sized.
```

The card is queued before the review PR opens, so the prompt names the
review branch, never the PR's number. In an estate it's queued last, once
the member issues exist, and the prompt also lists
each member issue with delegated findings (`<member repo>#<n>`, its register
on its own review branch): the walk takes the home issue's items, then each
member's, and posts one outcomes comment per issue. One card covers the
estate.

## Reviewers

Fresh context, never the session that wrote the code. On Claude Code, a
full review runs them inside one workflow (the `Workflow` tool, or the
`Agent` tool where it isn't available), and other kinds use the `Agent`
tool, with the most capable model the session offers (Opus as of
2026-11), high effort for incremental, xhigh for full and estate and the
verifier. Each reviewer returns findings in the register's field shape, at
or above the floor: `medium` for full and estate, `low` for incremental.

## Dimension prompts

Every prompt starts with: the repo, the kind, the range or commit, where the
code at that commit is (`.scratch/r{N}/` or `git show <sha>:<path>`), the
specs and ADRs to read, the accepted findings, and "Report only what you can
show in the code at that commit, with the lines. No style nits. Fewer,
better findings."

| Dimension | Kinds | Asks |
| --- | --- | --- |
| correctness | incremental | The harness's range review at the level review.md sets; on Claude Code `/code-review <level> --max-findings all <from>..<to>` |
| drift | incremental | Did the range change a contract, schema, layer boundary or dependency direction? Is that in a spec, ADR or the PR's review guide? Does the code still match the specs it cites? |
| duplication | incremental, full | Code in the range (or tree) that repeats an existing helper, model, client or algorithm; one-use wrappers; dead code |
| tests | incremental, full | Behavior with no test that fails when it breaks; loosened or deleted assertions; tests that only check mocks |
| architecture | full | Draw the components and their dependencies from the code. Where does it diverge from the specs and ADRs? Cycles, layers skipped, ownership unclear |
| contracts | full | Every API, wire or file format, event, CLI flag and env var the repo exposes or consumes: versioned, documented, consistent with each other |
| security | full | Trust boundaries, authn and authz placement, secrets handling, input validation at the edges (security.md) |
| dependencies | full | Runtimes and libraries behind their latest stable or near end of life; pins that disagree across the repo |
| hotspots | full | Line by line on each of the facts' top hotspot files at `<to>`, as a correctness review of the whole file (`/code-review` reviews diffs, so it doesn't fit) |
| estate architecture | estate | Which repo owns which concept and contract; contracts between members that don't fit; responsibilities split or doubled across repos |
| estate duplication | estate | The same model, client, algorithm or config written in two or more members, worth sharing |

## Slices

A range over about 8,000 changed lines is split by path, from the facts'
`since_anchor_by_dir`. Proposal, shown before reviewing:

```text
r7 incremental, 4be1c09..9d02f6a: 19,400 changed lines, over the cap; 3 slices
1. api/, services/orders/        6,900
2. services/billing/, db/        7,100
3. web/                          5,200
left out: gen/ (buf), vendor/    11,300
```

Each slice's correctness review covers `<from>..<to>` for its paths only: on
Claude Code, run `/code-review <level> --max-findings all` with the range and name the slice's
paths as the target, or, where the command takes only one target, give a
fresh correctness reviewer `git diff <from>..<to> -- <paths>` and the
correctness prompt. The register header adds
`- Slices: 1 api/, services/orders/; 2 services/billing/, db/; 3 web/`, and
each finding's Location already places it in a slice.

## Verifier

One fresh reviewer gets every candidate finding and the code at `<to>`, and
for each one tries to show it's wrong: find the guard, the test, the caller
that rules it out, or reproduce it. A security finding it can't disprove
is confirmed at its severity, for the Owner to decide. Any other finding
must also happen in real use of the code today (review-agent.md "Fix
what's real"); one that doesn't is dropped, unless the fix is trivial. It returns
`confirmed` with how, or `dropped` with why. Only confirmed findings enter the register, and the
header records how many were dropped.

## Hotspots

review.md "Risk tags" defines them; `review_facts.py`'s `hotspots()` in
personal-review-guide computes them, for the PR's `[hotspot]` tag and for
this skill's facts alike. Change the window here with `--hotspot-days`. A
fixed sort, not a judgment: read the files, and skip one whose size is data
rather than logic.

## Harnesses

| Step | Claude Code | Codex | Grok Build Desktop | Gemini CLI | GitHub |
| --- | --- | --- | --- | --- | --- |
| Range review | `/code-review <level> --max-findings all <from>..<to>` | `codex exec review --base <from>` from a checkout of `<to>`, or `--commit <sha>`, with the level as `-c model_reasoning_effort='"<level>"'` (`low`, `medium`, `high`, `xhigh`) | Agent with the range and the correctness prompt (no level control: say so in the register header) | `/code-review` extension on a branch at `<to>` (no level control: say so in the register header) | Copilot review covers PRs only |
| Dimension reviewers | `Workflow` tool for a full review (reviewers, then the verifier), or the `Agent` tool where it isn't available; `Agent` tool otherwise | subagents | `Task` | sequential prompts | n/a |
| Scheduled `status` | a cloud scheduled task, or `claude-code-action` on a cron workflow | a Codex cloud task | Automations | an Action on cron | Code Quality's scheduled scan, as an input |

The record, the log and the outputs are the same everywhere.

## Schedule (optional)

A monthly scheduled task runs this skill in `status` mode on each repo (or
`estate` status on the home repo) and, only when a review is due, runs it
through step 6, then the first half of step 7: it pushes the task branch,
opens the draft PR and the issue, queues the walk card, and reports with
the "Next" block. A review PR that sits unread is
the signal that the cadence is wrong.

## Estate

Read when the mode is `estate`. Each part adds to the step it names in
`SKILL.md`.

### 2. Choose

For `estate`, settle members and home before anything else: `repos.mk`,
else the last estate's members, else ask the Owner for a list or wildcard (a
plain question, since the answer is open) and re-run the facts with
`--members`. Show the resolved list (cloned, on GitHub only) and the home
repo, and wait for a yes in the choice dialog. Members that aren't cloned
are cloned read-only into `.scratch/estate/` for the review, or, on a
runner, attached first (`add_repo`) when the harness allows it.

### 5. Fix review

In an estate, set each home finding with a `Contained:` line from the
facts' `estate rollup`: `fixed` once every finding it names is fixed in its
member, else still `open` with what's left in `Resolution:`. Don't edit
member registers from here; each member's own reviews set those. The home
issue's `Delegated` lines count as the home findings they name when you
decide whether it closes. A member's issue is not closed from here, and not
through the member's `estate` log-row PR either, which runs no fix review:
it closes through that member's own next incremental or full review PR,
through the same step.

### 6. Write the register, then the summary

In an estate, delegate each finding that needs work in a member: write it into
that member's own register under the member's next `r{N}` ("Register"
above), add its `Contained:` line in the home, and write each member's
`estate` row.

### 7. Show it

In an estate, the home issue and PR first, then one PR per member, each with its log row and delegated register, a body
from "Member PR" above, and the member's own issue for its
delegated findings. Delegated findings get their remediation in their
member, like any finding there. An estate queues the walk card last, once
every member issue exists, since the card lists them; not before the home
PR.
