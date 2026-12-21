---
name: personal-review-guide
description: >-
  Writes the review guide for an agent-made change: tags areas [study] to
  [skip], sets the PR tier, shows the before and after, and writes a PR
  description readable on a phone in two minutes. Use before opening a PR,
  for "walk me through it", "review guide", "write the PR description",
  "what should I review", or a plan that changes a contract, flow, schema
  or review surface.
---

# personal-review-guide

Runs the procedure in
[`../personal-standards/standards/review.md`](../personal-standards/standards/review.md),
which says what a good guide looks like: the tiers and their checklists,
the description layout, the before and after, evidence, diagrams and the
draft. Read it first; this file doesn't repeat it. For a visual change, a
plan's preview or a repo's review surface, also read
[`review-visuals.md`](../personal-standards/standards/review-visuals.md).
[`reference.md`](reference.md) has the bucket table, the diagram recipe, the
review time arithmetic, and the shapes of the plan section and the terminal
summary.

Harnesses already write PR bodies, so this isn't a template. What it adds
is the reading: the guide comes from the code at the base commit and at
head, the tags come from the standard's checklists, and the before/after is
drawn or rendered, never recalled.

## Modes

One mode per moment in review.md "Three moments", which says when each
runs:

| Mode | Moment | Writes |
| --- | --- | --- |
| `plan` | Plan | A "Shape of the change" section in the plan |
| `walkthrough` | Pre-PR | The draft, shown as an Artifact page where the harness has one, plus the terminal summary |
| `pr` | PR | The PR description, from the draft |

## Procedure

### 1. Facts

```bash
python3 -I "${CLAUDE_PLUGIN_ROOT:-<plugin root>}/skills/personal-review-guide/scripts/review_facts.py" [--base <ref>] [--committed]
```

It prints the base and merge-base, commits, each changed file with
`+added -deleted`, its bucket, totals, test lines removed, paths naming a
risk area, paths a person may look at (reference.md "Visual paths"), the
changed files that are hotspots, each file's GitHub diff
anchor and the GitHub `owner/repo`, the repo's review surfaces (and other `AGENTS.md` or
`CLAUDE.md` headings about before/after, renders or snapshots), each row of
its docs map (`## Docs`) with the changed files each doc it names matches,
the PR template, and the plan, handoff and review files. Use `--committed` in `pr`
mode, so the guide describes what's pushed. In `plan` mode the diff is
usually empty: work from the plan and the base code.

Buckets are path hints, not tags. A `source` file can be `[study]` and an
`api` file `[skim]`.

### 2. Group and tag

Group the changed files into areas, by what a reviewer would read
together: a contract and its handler, a migration and the code that reads
the new column. Tag each with the review.md checklists, deepest first, with
default-up bias. A review surface's `Tag` is the floor for any area that
touches it. Read every file in a `[study]` or `[check]` area; for `[skim]`
read enough to be sure nothing in the checklists applies; for `[skip]`,
name the tool that produced it. Then add the review.md risk tags each area
earns: `[hotspot]` for a file the facts list as one, the others from the
code (a risk-area path name is a reason to read, not a tag). Put the PR's
union of risk tags on its `Review tier:` line, after the tier.

### 3. Read base and head

For each `[study]` and `[check]` area, read the code at the merge-base
(`git show <merge_base>:<path>`) and at head. The before side of every
table and diagram comes from the base read, not from the plan or memory.

### 4. Draw and render

A `[study]` or `[check]` PR always gets a before and after; review.md
"Before and after" picks the form by what changed. Never switch branches
or add a worktree to get the before.

- Who can do what, a contract or config, behavior for given inputs: a
  before/after table, three or four narrow columns, one row per actor,
  field or case.
- An API: the method and URI with a key snippet of the payload, before and
  after.
- Components or services: a C4 pair; classes other code builds on: a UML
  class pair; tables: an entity-relationship pair.
- Control flow, lifecycle: a before/after Mermaid pair, only where the
  structure changed (reference.md "Diagram recipe").
- Review surfaces: run each surface the change touches, per its `Render`
  and `Before` lines, into `.scratch/`, the before from the surface's own
  recipe or `git archive <merge_base> | tar -x -C .scratch/base`. In `plan` mode
  follow the surface's `Preview` (`if-cheap` when omitted); a plan's preview
  images are the same combined, labelled image in the aspect-fit layout
  (review-visuals.md "Visual changes"), the mockup side labelled `After (mockup)`.
- Text output (CLI output, an infrastructure plan): paste it only where
  review.md "Before and after" (the images' visibility rule) allows.
- A visual (a diagram, or something a person looks at): read
  review-visuals.md "Visual changes" and follow it, from the combined image to where it may
  be hosted and the link that embeds it. Customer data, secrets or personal
  data never go in any repo, private included: re-render from fixtures.

Choose the one view that explains the change for the visible
`## Before and after` section; the rest go in the tier blocks. With nothing
to show, the section is `None: <reason>`.

When the facts list paths a person may look at, the change is a visual one
until the code shows otherwise, whether or not the repo names a review
surface, and a table or a design mockup doesn't stand in for it. Render the
before and after: the surface's commands, the repo's screenshot tooling
(run from the merge base with `git archive`, as for a surface), or a
headless browser. If that can't be done here, write `not rendered: <why>`
under Validation (the tool that's missing, the permission the runner
lacks, the PR it waits on) and keep the table; a screen check moved to a
runbook still gets that line. A UI-path change with nothing visibly
different says `not rendered: no visible change` and why.

### 5. Tier, blast radius, trade-off, proof, review time, docs

The PR tier is the highest area tag. Write the blast radius as who or what
breaks and how reversible it is, with how to undo it when a revert alone
doesn't. Write the trade-off (review.md "Trade-off"): what the change
gives up if it's right. Weigh speed, memory, money, output or behavior,
flexibility, compatibility and how hard the code is to change, from the
diff and the checks that ran, and when nothing is given up, say how that
was checked. Name the proof: the one check that fails on base and passes on
head (review.md "Description layout", `Proof:`); run it against the base
when you can rather than assume it fails there. Collect what only the
Owner can settle (an open finding, an unmade decision) for the
`Needs your call:` line. Estimate the review time with the
arithmetic in reference.md; above about 30 minutes, say so and propose a
split.

Then check the change against the docs map from step 1. For each row, read
its "When you" against what the change does, not only its paths: a row can
apply with none of its docs in the diff, and that's the case to catch. The
facts' `not changed` is a fact, not a verdict. A row that applies and whose
docs the change didn't update gets them updated now, in this change
(documentation.md "Docs Map in AGENTS.md"); a doc in another repo, or one
that needs the Owner's call, goes on `Needs your call:` and to the report as
what waits on the Owner.
In a repo with milestone specs, a change that lands a plan step also counts
as touching its spec's status (documentation.md "Steps within a
milestone"). Write the result as the `Docs:` line, the last line of Validation
(review.md "Description layout").

### 6. Write the draft

Follow review.md "Description layout", two layers. The visible TL;DR:
what's true today, what changes, `## Before and after` from the outside
in, and `## Review guide`'s decision lines (tier, blast radius, trade-off,
proof, needs your call, review time). Collapsed under it: the reading
order with Validation, one `<details>` per tier, deepest first, then
Decisions, every block closed. Validation lists only what ran, with
results, and `not run` with a reason for the rest. Keep the TL;DR near
300 words.

Write the TL;DR for an engineering manager who has seen neither this
session nor the plan, at system level: customer- and product-facing names
and the system's shape exactly, no implementation detail (review.md "Time
to understand" and "Description layout"). Before showing it, reread it as
that reader: could they say what changed, why, and what it cost, in one
sentence each, without opening the code? Fix
what fails, then reread the reading order as the engineer who'll open
the diff; the today paragraph comes from the base read
in step 3, not "per the plan". Link each reading-order path to its diff
with the anchor from step 1.

The draft's name and place are review.md "The draft"'s
(`specs/handoffs/plan-{topic}-{word}-review.md` on a runner, committed
and pushed with the step; `.scratch/` on a workstation). Overwrite it on
every run.

If the repo has a PR template, keep its sections and order, and put the
review guide's sections in after its summary and motivation (the today and
change paragraphs).

### 7. Show it

- `plan`: put the "Shape of the change" section in the plan (reference.md)
  and let it ride the plan's approval. If the preview isn't cheap, write
  `Preview skipped: <reason>; before/after at completion`. A surface with
  `Preview: required` stops for agreement before implementing.
- `walkthrough`: publish the draft as an Artifact page when the harness
  has one (it renders Mermaid and embeds the same before/after images), and print the
  terminal summary (reference.md). Without Artifacts, print the summary and
  the draft's path.
- `pr`: the PR opens as a draft without asking (`personal-ship-it` runs
  the loop after it); opening one ready for review waits for the Owner. The
  description is the draft. On a runner, remove the committed draft in
  the push that opens the PR and keep the image folder until the push
  before ready, as review.md "The draft" says. Once
  it's open, update the description so the diff links point at
  `/pull/<n>/files` instead of the compare view. On later
  pushes to a PR this session opened or drives, regenerate the draft and
  update the description when a tagged area, the tier, the evidence, or
  an Owner call (opened or settled) changed, and say in the report what changed in the guide. On Claude
  Code's cloud proxy, open the PR over REST (`gh api` or the GitHub MCP
  tools), not `gh pr create`, which goes through GraphQL, and edit its
  description with the GitHub MCP tools only.

The plugin's PR hook (`scripts/pr_body_guard.py`) denies a body without
`## Review guide` and `Review tier:`, or a `[study]` or `[check]` one
without `## Before and after` or a `Trade-off:` line. It also denies a `[study]` or `[check]`
body when the PR's diff changes a path a person may look at and the body
has no image, `Images: <link>` line or `not rendered:` line; it passes
when it can't work out the diff. Nothing inside an HTML comment counts, so
a template's example image or heading left in one doesn't pass. Its message says how a repo turns it off.

## Don't

- Don't describe a check that didn't run as passing, or draw a before from
  memory.
- Don't explain by reference: a reviewer who has to open the plan or the
  session to follow the description hasn't been given a guide.
- Don't pad: drop sections and tiers with nothing to say.
- Don't review your own change and call it reviewed. The guide is the
  author's account; a fresh-context reviewer (Claude Code Review,
  `/code-review`, a subagent) checks the code against it.
