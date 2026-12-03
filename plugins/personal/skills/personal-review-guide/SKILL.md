---
name: personal-review-guide
description: >
  Write the review guide for an agent-made change so a human understands it
  in about 2 minutes on a phone: tag each area [study], [check], [skim] or
  [skip], set the PR's tier (the highest tag), blast radius and review time,
  read the code at the base commit and at head, show the before and after
  (a table, a Mermaid pair where structure changed, or the repo's own review
  surface), and write the PR description for a reader who hasn't seen the
  session or the plan, collapsible by tier. Three modes: plan (the
  shape of the change, previewed when cheap), walkthrough (the draft
  description before opening the draft PR), pr (publish or refresh the
  description). Triggers: "walk me through it", "explain the change",
  "review guide", "write the PR description", "before and after", "what
  should I review", before opening a PR, and when a plan changes a
  contract, a flow, a schema or a review surface.
---

# personal-review-guide

Runs the procedure in
[`../personal-standards/standards/review.md`](../personal-standards/standards/review.md),
which says what a good guide looks like: the tiers and their checklists,
the description layout, the before and after, evidence, diagrams, the
plan-time preview, review surfaces, and the draft. Read it first; this file doesn't repeat it.
[`reference.md`](reference.md) has the bucket table, the diagram recipe, the
review time arithmetic, and the shapes of the plan section and the terminal
summary.

Harnesses already write PR bodies, so this isn't a template. What it adds
is the reading: the guide comes from the code at the base commit and at
head, the tags come from the standard's checklists, and the before/after is
drawn or rendered, never recalled.

## Modes

| Mode | When | Writes |
| --- | --- | --- |
| `plan` | A plan changes a contract, a flow, a schema, or a review surface | A "Shape of the change" section in the plan |
| `walkthrough` | The work is done and you're about to open the draft PR, or the Owner asks for a walkthrough | The draft, shown as an Artifact page where the harness has one, plus the terminal summary |
| `pr` | Opening a PR, or a push that changes a tagged area, the tier, or the evidence | The PR description, from the draft |

Not every turn needs a walkthrough. The pre-PR one is the one that counts.

## Procedure

### 1. Facts

```bash
python3 -I "${CLAUDE_PLUGIN_ROOT:-<plugin root>}/skills/personal-review-guide/scripts/review_facts.py" [--base <ref>] [--committed]
```

It prints the base and merge-base, commits, each changed file with
`+added -deleted`, its bucket, totals, test lines removed, paths naming a
risk area, the changed files that are hotspots, each file's GitHub diff
anchor and the GitHub `owner/repo`, the repo's review surfaces (and other `AGENTS.md` or
`CLAUDE.md` headings about before/after, renders or snapshots), the PR
template, and the plan, handoff and review files. Use `--committed` in `pr`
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
"Before and after" picks the form by what changed:

- Who can do what, a contract or config, behavior for given inputs: a
  before/after table, three or four narrow columns, one row per actor,
  field or case.
- Control flow, lifecycle, data: a before/after Mermaid pair, only where the
  structure changed (reference.md "Diagram recipe").
- Review surfaces: run each surface the change touches, per its `Render`
  and `Before` lines, into `.scratch/`. Never switch branches or add a
  worktree to get the before; use the surface's own recipe, or
  `git archive <merge_base> | tar -x -C .scratch/base`. In `plan` mode
  follow the surface's `Preview` (`if-cheap` when omitted); a plan's preview
  images are the same combined, labelled image in the aspect-fit layout
  (review.md "Visual changes"), the mockup side labelled `After (mockup)`.
- Text output (CLI output, an infrastructure plan): the same visibility check
  as images (`gh api repos/<owner>/<repo> --jq .private`, public if it
  fails) decides whether it may be pasted; review.md "Before and after" has
  the rule.
- A visual: if it fits in the description, put it there (review.md "Visual
  changes"). A diagram explains it: Mermaid, as above. A person looks at it
  (a screen, a render, a generated image or PDF, a surface's output):
  before and after as one combined image. If the set would make the
  description excessively long, keep the one pair that shows the point
  inline and link the rest where the repo publishes them (a gallery, a CI
  artifact); never swap a pair that fits for a link. Render the same
  fixture both ways, crop to what changed, and compose one image with
  `Before` and `After` labels (`montage -label Before before.png -label After
  after.png -tile 2x1 -geometry +12+12 -pointsize 28 -background white
  combined.png`;
  `-tile 1x2` to stack; pick by the aspect fit and stay within the width caps, both in the
  "Pick the layout by aspect fit" bullet of review.md "Visual changes"),
  500 KB or less, with an opaque background. Unless the repo
  already serves the images, first decide whether they may be committed at
  all (review.md "Visual changes" has the table). Customer data, secrets or
  personal data never go in any repo, private included: re-render from
  fixtures. Otherwise check who may see them:
  `gh api repos/<owner>/<repo> --jq .private` (public if it fails). On a
  public repo, proprietary or unsure images go on a private page, never the
  repo. A private repo's images render on the web and in mobile Safari but
  not in the GitHub iOS app's in-app view: end the section with `_Images
  blank in the GitHub app? Tap the image to open it._` Only then copy them to
  `specs/handoffs/<topic>-<word>-review/` (`<name>.png`), commit that
  folder alone and push, and put
  `<a href="https://github.com/<owner>/<repo>/blob/<sha>/<path>"><img
  src="https://github.com/<owner>/<repo>/raw/<sha>/<path>"
  alt="Before and after: ..."></a>` (always wrapped in the blob link: it is the iOS
  fallback), `<sha>` being that commit's. Don't rebase over it. If the after can't be rendered, say
  `not rendered: <why>` under Validation and keep the table.

Choose the one view that explains the change for the visible
`## Before and after` section; the rest go in the tier blocks. With nothing
to show, the section is `None: <reason>`.

### 5. Tier, blast radius, review time

The PR tier is the highest area tag. Write the blast radius as who or what
breaks and how reversible it is. Estimate the review time with the
arithmetic in reference.md; above about 30 minutes, say so and propose a
split.

### 6. Write the draft

Follow review.md "Description layout": what's true today, what changes,
`## Before and after`, `## Review guide`, Validation, Rollback, then one
`<details>` per tier, deepest first, with `[study]` open, then Decisions.
Validation lists only what ran, with results, and `not run` with a reason
for the rest. Keep the visible part near 300 words.

Write it for a reader who has seen neither this session nor the plan.
Before showing it, reread it as that reader and fix what they couldn't
follow:

- The first paragraph says what's true today and what goes wrong, from the
  base read in step 3, not "per the plan".
- Every plan, decision, issue or PR it leans on has its one-line content
  inline, a plan in another repo included.
- No label this session or the plan coined (a decision number, "change 2",
  "release A", a queue name) without what it means beside it; a `Queue:`
  line sits above the trailer paragraph.
- Each reading-order line says what to confirm in that file, in one line,
  not what the diff contains.
- The title names the change the tier comes from. Link each path in the reading order, `[skip]`
included, to its diff with the anchor from step 1 (review.md "Description layout"):
the compare view in the draft, the PR's changed files once it's open.

The draft goes where plans go, named after the plan with `-review` added
(review.md "The draft"): `specs/handoffs/plan-{topic}-{word}-review.md` on a
runner, committed and pushed with the step, or `.scratch/` on a
workstation; `{topic}-{word}-review.md` when there's no plan. Overwrite it
on every run. Once the PR is open the description is the copy: a runner
writes later drafts to `.scratch/` and doesn't commit them.

If the repo has a PR template, keep its sections and order, and put the
review guide's sections in after its summary and motivation (the today and
change paragraphs); an AI assistance or trailer section stays last.

### 7. Show it

- `plan`: put the "Shape of the change" section in the plan (reference.md)
  and let it ride the plan's approval. If the preview isn't cheap, write
  `Preview skipped: <reason>; before/after at completion`. A surface with
  `Preview: required` stops for agreement before implementing.
- `walkthrough`: publish the draft as an Artifact page when the harness
  has one (it renders Mermaid and embeds the same before/after images), and print the
  terminal summary (reference.md). Without Artifacts, print the summary and
  the draft's path.
- `pr`: the PR opens as a draft without asking (`personal-ship-pr` runs
  the loop after it); opening one ready for review waits for the Owner. The
  description is the draft, with the trailer paragraph last. On a runner,
  `git rm` the committed draft, commit and push, then open the PR with the
  draft's text as the body, so the file can't reach `main` if the PR
  merges before a cleanup commit; restore it if the PR doesn't open. The
  image folder stays until the push before ready (git.md "Merging"): the
  description's links are pinned to the commit that added it, so they
  outlive its removal. Once
  it's open, update the description with the GitHub MCP tool
  (`update_pull_request`; `gh api` on Claude Code's cloud proxy moves the
  harness footer below the trailers again), so the diff links point at
  `/pull/<n>/files` instead of the compare view, a multi-repo session's
  default `Generated with Claude Code` line is gone, and `Assisted-by:`
  is the last line, and read it back to check (git.md "PR Body"). On later
  pushes to a PR this session opened or drives, regenerate the draft and
  update the description when a tagged area, the tier, or the evidence
  changed, and say in the report what changed in the guide. On Claude
  Code's cloud proxy, open the PR over REST (`gh api` or the GitHub MCP
  tools), not `gh pr create`, which goes through GraphQL, and edit its
  description with the GitHub MCP tools only.

The personal plugin's PreToolUse hook denies creating a PR whose body has
no `## Review guide` heading or `Review tier:` line, or whose tier is
`[study]` or `[check]` with no `## Before and after` heading. A repo or machine that
doesn't want it sets `PERSONAL_REVIEW_GUIDE=0` in the harness environment.

## Don't

- Don't describe a check that didn't run as passing, or draw a before from
  memory.
- Don't explain by reference: a reviewer who has to open the plan or the
  session to follow the description hasn't been given a guide.
- Don't pad: drop sections and tiers with nothing to say.
- Don't review your own change and call it reviewed. The guide is the
  author's account; a fresh-context reviewer (Claude Code Review,
  `/code-review`, a subagent) checks the code against it.
