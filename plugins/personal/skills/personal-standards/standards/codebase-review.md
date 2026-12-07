# Codebase Review

How `main` gets reviewed after integration, beside the review of each change. [review.md](review.md) covers a change on its way in: its guide, its tiers, its fresh-context reviewer. This file covers what that can't see: drift across many changes, and across repos that coordinate. The `personal-codebase-review` skill runs it; `specs/codebase-review.md` in the public repo has the reasoning and sources.

Contents:

- [Kinds](#kinds): incremental, full, estate; a branch's own review is the PR's
- [When](#when): milestone gates in a plan, "Review due" outside one, churn, an optional schedule
- [Anchors](#anchors): commits on the default branch only
- [The record](#the-record): `specs/reviews/`, the log, the register, the summary, fix claims
- [Findings](#findings): fields, statuses, accepted findings
- [Outputs](#outputs): a review PR, a tracking issue, remediation PRs
- [Estates](#estates): several repos, with or without a workspace
- [Reviewers](#reviewers): fresh context, strongest model, verified findings
- [Closing the loop](#closing-the-loop): fix review, closing issues, rules
- [Ownership](#ownership)

## Kinds

| Kind | Reads | Range | Logged |
| --- | --- | --- | --- |
| `incremental` | Every changed line since the anchor, plus drift on what changed | `<anchor>..<head>` of the default branch | Yes, and moves the anchor |
| `full` | Structure at one commit: architecture, contracts, boundaries, hotspots | `..<head>` | Yes, and moves the anchor |
| `estate` | Architecture across repos and major duplicated code between them | each member's `<anchor>..<head>` | Yes, in the home repo and in every member; doesn't move a member's anchor |

**Incremental** is the line-level review. It runs the harness's range review over the commits since the anchor, at the level [review-agent.md](review-agent.md#agent-reviews-on-a-pr) sets from the range's highest tier and risk tags, with every finding reported (Claude Code: `/code-review <level> --max-findings all <from>..<to>`), then a drift pass on what the range changed: a contract or schema altered, a layer reaching past its neighbor, a helper written again beside an existing one, a test loosened, a doc that the repo's [docs map](documentation.md#docs-map-in-agentsmd) ties to the change left as it was. It ends with the [fix review](#closing-the-loop). Above about 8,000 changed lines, it's still incremental: split the range into slices by path, each under the cap, and review every slice (see [Large ranges](#large-ranges)). A full review is no substitute, since it doesn't read the changed lines.

**Full** doesn't read every line; each line was read once as a diff. It reads structure: the architecture against the repo's specs and ADRs (draw it, from the code), every contract the repo exposes or consumes, module boundaries and the direction of dependencies, module-level duplication, test strategy (what has no tests that should, what's tested only through mocks), dependency and toolchain currency against end-of-life dates, and security posture at the design level (trust boundaries, where secrets live, who can call what). Then it reads hotspots ([review.md](review.md#risk-tags) defines them) line by line, as whole files rather than diffs.

**Estate** is [below](#estates). A branch's own review before merge isn't a kind here: it's the draft round of its PR ([review-agent.md](review-agent.md#agent-reviews-on-a-pr), the `personal-ship-pr` skill), and it never touches the log, because nothing it anchors to survives a squash merge.

## When

| Trigger | Kind |
| --- | --- |
| A repo adopts this standard (no log yet) | `full` |
| `m{N}` lands on the default branch and `m{N+1}` follows | `incremental`, run by the session that starts `m{N+1}`, before planning it ([plan-execution.md](plan-execution.md) "Review gate") |
| A plan that shipped as one PR merges | `incremental`, from the plan's Completion summary |
| More than about 8,000 changed lines since the anchor | `incremental`, split into path slices ([Large ranges](#large-ranges)) |
| Before a major release, or after a large migration | `full` |
| Repos that coordinate each reached a milestone, or the cross-repo shape changed | `estate` |
| Optional schedule, at most monthly | `status`, then `incremental` only if it's due |

A review is **due** when 20 or more commits have landed on the default branch since the anchor, or more than about 8,000 changed lines (one big squash-merged PR is one commit), or when a trigger above fired and no review covers it. Commits, not days: a quiet repo doesn't need one, a busy one needs it sooner. `status` reports the facts (days, commits, changed lines since the anchor) and says whether one is due; on a schedule, it does nothing when none is.

Outside a plan, nothing starts a review on its own except a schedule the Owner set up. When a PR merges in a repo with a `specs/reviews/` log, the `personal-ship-pr` session's final report adds `Review due: <count> commits, <lines> changed lines on <default> since r<id>` once one is due, and the Owner decides whether to start one. A risky PR doesn't trigger one: its own draft round and any requested review covered the diff, and a review of `main` is about what accumulates.

### Large ranges

A range over the cap is split, never skipped or traded for a full review. The facts script prints changed lines by directory; group directories into slices that each stay under about 8,000 changed lines and keep together what a reviewer would read together (a contract and its handlers, a migration and the code reading the new column). Generated and vendored paths get no slice. Show the slices, with their line counts, and wait for a yes before reviewing. Each slice gets its own correctness review of `<from>..<to>` limited to its paths; the drift, tests and duplication passes still look across the whole range, since drift crosses slice lines. It's one review: one `r{N}`, one register listing the slices in its header, one summary, one log row.

## Anchors

An anchor is a full commit SHA on the default branch. A logged review covers `<from>..<to>`, both on the default branch, and the next incremental starts at the last logged `<to>` of an `incremental` or `full` row. Review `origin/<default>` at a fetched SHA, and read the log and registers from it too, never from a task branch: squash merges erase a branch's commits, so its SHAs can't anchor anything. If the last anchor isn't reachable from the default branch (a force-push, a rewritten history), say so in the summary and run a full review.

## The record

```
specs/reviews/
  README.md                              # the log, one row per review
  2026-11-03-r7-incremental.md           # the summary, for humans
  2026-11-03-r7-incremental-findings.md  # the register, the detail
  r7/f2.md                               # a fix claim, until the next review reads it
```

Reviews are numbered `r{N}` per repo and findings `r{N}.f{K}`, as milestones and steps are ([documentation.md](documentation.md) "Implementation Milestones"). Files are `{date}-r{N}-{kind}.md` and `{date}-r{N}-{kind}-findings.md`; the date first keeps them in order without padding. `specs/reviews/` isn't a scratch folder: everything in it lands on the default branch.

### The log

`specs/reviews/README.md` opens with one line saying what the folder is and links this standard, then holds one table, oldest row first:

```markdown
| Review | Date | Kind | Range | Findings | Issue | Outcome | Record |
| --- | --- | --- | --- | --- | --- | --- | --- |
| r6 | 2026-09-28 | full | ..4be1c09 | 2 high, 6 medium, 3 low | #88 | 9 fixed, 2 accepted | [summary](2026-09-28-r6-full.md) |
| r7 | 2026-11-03 | incremental | 4be1c09..9d02f6a | 1 high, 4 medium | #123 | open | [summary](2026-11-03-r7-incremental.md) |
| r8 | 2026-11-20 | estate | 9d02f6a..c41e0b7 | 1 medium | #131 | open | [findings](2026-11-20-r8-estate-findings.md) from nowline-workspace r2 |
```

- **Range**: short SHAs in the table; the summary carries the full ones. A full review's range is `..<to>`.
- **Findings**: counts by severity, `none` when there were none.
- **Outcome**: `open` until a later review's fix review sets it, then the counts by status.
- **Record**: the summary, or for an estate row in a member repo, the register of findings delegated to it and the home review by name.

### The register

Written first, by the reviewers and the verifier. The intent line (kind, range with full SHAs, scope, reviewer model), then one `###` per finding in [Findings](#findings) form, grouped by dimension, highest severity first.

### The summary

Written second, from the register, for a human who has about 2 minutes. It follows [review.md](review.md) "Description layout" (a visible part near 300 words, a collapsed block per area, Mermaid only where structure changed, readable on a phone), with these sections:

- **Intent**, no heading: the kind, the range, the scope, and the previous review it follows.
- **Verdict**: one line, with the counts by severity and the review time to read it.
- **Decisions for you**: each finding of kind `decision`, numbered, with the current state, the proposed state, the options, and a recommendation. This is the before/after: what the code does now and what it would do.
- **Fix now**: findings of kind `fix` at high or medium, one line each with its ID.
- **Since last review**: what changed shape between `<from>` and `<to>`, before/after diagrams drawn from each commit ([review.md](review.md) "Diagrams"). A full review draws the current architecture instead, against the previous full review's if there is one.
- **Rules changed**: rules this review added or proposes (see [Closing the loop](#closing-the-loop)).
- **Fix review**, collapsed: the previous reviews' open findings and their new status.
- **Details**, collapsed, one block per dimension: low and info findings, and what each reviewer covered.
- **Previously accepted**, last: `Not raised again: r3.f2, r5.f1`, with titles.

Drop a section with nothing to say.

### Fix claims

A remediation PR records what it claims to have fixed in one file per finding, `specs/reviews/r{N}/f{K}.md`, so `ls specs/reviews/r7/` shows what's been addressed since r7 and not yet verified. The path is the finding ID, so parallel fix PRs never touch the same file.

```markdown
Finding: r7.f2
Claim: fixed
Change: return the wrapped error after the last retry in `sync/upload.go`
Evidence: `TestUploadFails` now asserts the returned error
```

- **Claim**: `fixed`, or `partial` with what's left in Change.
- **Change** and **Evidence**: a line or two each. It's a pointer for the next reviewer, not the PR description.
- No PR field: the PR doesn't exist when the file is written, and the squash commit that adds it carries the number.

A claim is the fixer's word, not a status. The next review's fix review reads it with the issue and the code, sets the finding's status in the register, and deletes the claim. An estate finding's fix lands in a member against the member's own delegated finding ([Estates](#estates)), so its claim is an ordinary one in that member.

## Findings

```markdown
### r7.f2 - Retry loop in `sync/upload.go` swallows the final error

- Severity: high
- Dimension: correctness
- Kind: fix
- Location: `sync/upload.go:88` at 9d02f6a
- Evidence: after the third retry the error is logged and `nil` is returned; `TestUploadFails` asserts only the log line.
- Verified: reproduced with a fake that always fails; the caller marks the upload done.
- Recommendation: return the wrapped error after the last attempt, and assert it in the test.
- Status: open
```

| Field | Values |
| --- | --- |
| Severity | `high` (wrong behavior, data loss, a security hole, a broken contract), `medium` (likely to cause one, or significant drift), `low` (cost or clarity), `info` (worth knowing, no action) |
| Kind | `fix` (the answer is clear) or `decision` (more than one reasonable answer, and it's the Owner's call) |
| Status | `open`, `fixed`, `decided` (a decision was made; link it; the fix review sets it `fixed` once the work it calls for is done), `accepted` (won't change; reason required), `deferred` (later; reason and the trigger to revisit) |
| Resolution | The PR, commit, issue comment or ADR that changed the status |
| Estate | In a member's register only: the home finding this was delegated from, by name (`nowline-workspace r2.f3`) |
| Contained | In the home's register only: the member findings this was delegated to, by name (`nowline-core r8.f1, nowline-cloud r5.f2`) |

**Accepted findings** are a decision not to change something. They're handed to every later reviewer as known, with their reason, and listed under "Previously accepted" instead of raised again, unless the code at their location materially changed since, in which case the new finding cites the old ID. The registers are the only list; the skill's facts script collects them.

## Outputs

A review produces three things (the tracking issue opens just before the review PR, and remediation follows both):

1. **The review PR**, on a task branch off the default branch: the register, the summary, the log row, the fix review's status updates to earlier registers, and the deletion of the fix claims it read. Its description is the summary, which carries the `## Review guide` heading and the `Review tier: [skim]` line the PR body guard needs (nothing in it changes behavior). It opens as a draft without asking, like any other PR ([git.md](git.md) "Creating"), once the record is written and the repo's checks pass locally, and the `personal-ship-pr` loop takes it from there; CI runs on the draft before it's marked ready. When its fix review leaves every finding an earlier review's tracking issue lists final ([Closing the loop](#closing-the-loop) "Closing issues"), its description also carries `Closes #<that issue>`, one line per issue, so the merge closes it. Nothing else rides in it: no fixes.
2. **A tracking issue**, titled `r{N} {kind} review: <verdict>`, listing each decision and each fix as a checklist item with its ID and a link to the register. Opened just before the PR, so its number is already in the log row the PR carries.
3. **Remediation PRs**, ordinary changes with ordinary review guides, each citing the finding IDs it addresses (`Fixes r7.f2`) and the tracking issue (`Part of #123`, never a closing keyword, which would close the whole issue; the review PR above is the only PR that closes a tracking issue). Each adds a [fix claim](#fix-claims) per finding it addresses, and when the PR opens, its author ticks those findings' boxes in the tracking issue and appends the PR link to the item. Beyond its claims, a remediation PR doesn't edit `specs/reviews/`: a finding's status is the next review's call against the code, not the fixer's, and remediation PRs run in parallel, so register or log edits would conflict. The next review's fix review records the outcome.

Low and info findings stay in the register and don't get checklist items.

**The order after a review.** Inside a run no card is queued: the root runs the incremental review before each check-in and walks its findings in the check-in ([solo.md](solo.md#review-in-three-layers-each-once)). Otherwise the review session queues a walk card (`[deep] Walk r{N} findings`, the walk skill) without asking, just before it opens the review PR (an estate queues it last, once every member issue exists; a review with nothing to walk, or one whose fixes run unattended under `personal-merge-train`, queues none), and ends its report with a numbered "Next" block: the Owner opens the walk card; the review PR runs its own ship loop alongside (its review threads are about the record, so the Owner only merges it); the walk ends with one outcomes comment on the tracking issue and the remediation hand-off below. The review session doesn't walk: its context is long and every turn re-sends it.

**Who writes the fixes.** A remediation PR is written in a session started for it, at the tier its fix needs, never in the session that reviewed or walked the findings: that context is long, every call re-sends it, and its model was picked for reviewing, not for the fix.

**Planning the remediation.** The fixes are plan-sized when any of these hold: more than three groups of findings that land together, an order between groups, a group that spans repos, or a decision that needs design before code. Then one planning session goes first, in a new session at `[deep]`. It reads the register and the outcomes it was handed (or the outcomes comment on the tracking issue), groups the fixes into PRs, orders them, and tags each PR's steps (`personal-plan-tag-tiers`), so the highest tag in a PR picks its session's model. It isn't `personal-plan-model-tiers`: that drives one plan on one branch, which is one PR, and remediation is several. It posts the plan as one comment on the tracking issue, then hands over one session per PR ([plan-execution.md](session-handover.md#handing-work-to-another-session)), each prompt standing alone (finding IDs, the issue, the steps, the fix claims), numbered with `after` where the order matters. It changes no code and opens no PR. A PR whose own plan isn't direct-sized runs a driver in its session, whose kickoff question settles this session or a new one. A set that isn't plan-sized skips the planning session: one session per group, handed over the same way, each titled with its tier. When the Owner asks for the fixes unattended in one run, `personal-merge-train` replaces both: it decides what its rubric allows, asks the rest once, and lands the groups as PRs stacked in merge order, with a digest of the order and the decisions.

## Estates

Estates are the exception: a product is one repo by default ([solo.md](solo.md#repos-monorepo-by-default)), so an estate is mainly an open-core product and its OSS half, and a review session works one repo unless the estate review asks for the rest.

An estate is several repos that coordinate: a product split across services, an OSS core and its commercial repos. The estate review reads what no single repo's review can see: which repo owns what, whether the contracts between them still fit the architecture, and major duplicated code (the same model, client or algorithm written in two repos). It doesn't read lines; each member's incremental does that. Breaking changes to a contract between repos belong in CI gates on each repo (`buf breaking`, oasdiff, Pact), not here.

**Members**, first match wins:

1. A workspace's `repos.mk` ([makefile.md](makefile.md)), when run from one.
2. The member list in the previous estate review's register.
3. A list or wildcard from the Owner (`nowline*`), matched against the folders beside the home repo (for a workspace, inside it and then beside it) and the GitHub owner's repos through `gh`. Where `gh` can't list them (a runner bound to its own repos), use the harness's repo listing, or ask. Show the resolved list and wait for a yes before reviewing.

No workspace repo is required. **Home**: the workspace if there is one, else the repo the Owner names, by default the one the session runs in. The home repo holds the register, the summary, an `estate` row in its log, and the tracking issue.

**Every member logs it too**: an `estate` row in its own `specs/reviews/README.md`, numbered in the member's own sequence, with its own range. The row doesn't move the member's incremental anchor. It lands through a small PR in that repo (its body: the skill's member template). A workspace home's allowlist `.gitignore` needs `!/specs`.

**Findings are delegated, by name.** A finding that needs work in a member is written into that member too, under the member's own IDs: the member's estate row is `r8`, so its share of the home's `r2.f3` is `r8.f1`, in `{date}-r8-estate-findings.md` beside the row. That register holds only the findings delegated there, each with `- Estate: nowline-workspace r2.f3` and the part that lands in that repo (its location, its recommendation). The home finding lists where it went: `- Contained: nowline-core r8.f1, nowline-cloud r5.f2`. Names, never links: each repo stays readable on its own.

From then on a delegated finding is the member's own: the member's issue, its remediation PRs and fix claims, and its next incremental's fix review, like any other finding there. The home doesn't write to member registers. The next estate review reads them (the facts print the rollup) and sets each home finding with a `Contained:` line to `fixed` once every finding it contains is fixed, or names what's still open in its `Resolution:` line. A home finding that needs no work in any one member (a decision across repos, or a change to the home's own files) stays only in the home and is tracked there like any other.

**Estate issues close the same way, each by the review that sets its last finding** ([Closing the loop](#closing-the-loop)). The home issue closes through a later estate review's PR in the home, whose fix review sets the home findings (the `Delegated` lines on it count as the home findings they name). A member's issue closes through that member's own next incremental or full review PR, whose fix review sets the delegated findings, not through the member's `estate` log-row PR: that PR carries a row and a register and runs no fix review, and the home doesn't write to member registers, so nothing in it sets a status. A member's issue therefore stays open until the member's next review.

## Reviewers

- **Fresh context**: the session or subagent that reviews didn't write the code. The author's account (the review guide, the plan) is input, not evidence.
- **The strongest model the harness has**, at high effort for incremental and xhigh for full and estate reviews. A second model family isn't required: on code, a fresh session of the same model does as well, and reviewer strength matters more than family.
- **By dimension**: correctness (the range review), security, architecture and spec drift, duplication and code health, tests, docs, dependencies. Each reviewer gets the dimension, the range or scope, the repo's specs and ADRs, the accepted findings, and a severity floor. Fewer than 10 reviewers per review.
- **Verified**: a separate pass tries to disprove each finding before it enters the register: reproduce it, find the test that covers it, or read the code that rules it out. A finding it can't support is dropped, and the register says how many were. A reviewer asked to find problems always finds some, so a finding has to earn its place.

## Closing the loop

A log that only accumulates findings changes nothing. Three habits keep it working:

- **Fix review**: every review starts by reading the previous reviews' open findings, sets each one's status from its fix claims, issue, PRs and the code at `<to>`, and writes it back in the review PR: the `Status:` and `Resolution:` lines in the earlier register, and that review's Outcome cell in the log. It deletes every claim it read, whatever it concluded; a claim the code doesn't bear out goes in the finding's `Resolution:` line (`#130 claimed fixed; still swallows the error on timeout`). The register is the only place later reviews read status from. A finding fixed in the code with no PR citing it is still `fixed`; one with a claim or a closed checkbox and unchanged code is still `open`.
- **Closing issues**: a tracking issue closes when every finding it lists is final, and the review PR whose fix review sets the last one closes it. That PR's description carries `Closes #<issue>`, one line per issue (one review can close several earlier ones), and a person's merge does the close. Count the issue's items (decisions and fixes; low and info findings have none) at the statuses this fix review set, not the ones registered before it; an issue already closed gets no line. Final means:
  - `fixed` or `accepted`.
  - `decided` is not final: the facts list it with the open findings, and the fix review sets it `fixed` once the work the decision calls for is done in the code, recording it in `Resolution:`. A decision that needs no work is `accepted` or `fixed` when recorded.
  - `deferred`. The register keeps tracking it and every fix review reads it again, and when its revisit trigger fires the review raises a new finding that cites the old ID (as for an accepted finding whose code changed). Counting it open would let one parked item hold an issue open indefinitely, which is the problem this solves.
  - `open` isn't final, whatever a fix claim or a ticked box says: the register is the only place status comes from.

  Remediation PRs keep `Part of #N`: a fix PR merges while other items are still open, and a fix is the fixer's claim, not a status. The review PR differs because it records the final status its fix review just set, so the issue is complete at that merge. No agent edits the issue's state, which a repo's `AGENTS.md` may gate.
- **Rules**: when a finding class shows up in two reviews, or three times in one, the answer is a rule, not another fix: a line in the repo's `AGENTS.md` or `REVIEW.md`, a lint rule, a CI check, or a proposal for these standards. The summary's "Rules changed" names it.

## Ownership

The reviewers' findings are a sensor, not a verdict, and never count as a person's review. Decisions are the Owner's: the summary recommends, and the decision is recorded (an issue comment, or an ADR when it's architectural) before its finding moves to `decided`. Whoever runs the review reads the summary before opening the PR: a confident, wrong review is worse than none.
