# Documentation Standards

Contents:

- [What to Document](#what-to-document), [Code Comments](#code-comments) (TODO format), [Filename Case Conventions](#filename-case-conventions)
- [Doc Audience](#doc-audience): each doc is for a person or an agent; [README Ladder](#readme-ladder): gist first, one rung at a time; [Docs Map in AGENTS.md](#docs-map-in-agentsmd): which change updates which doc
- [Product and Technical Specs](#product-and-technical-specs): the `specs/` layout; [Runbooks](#runbooks); [Shell Snippets](#shell-snippets): fish
- [Implementation Milestones](#implementation-milestones): `m{N}` / `s{N}` naming, launchable bars, ⬜/✅ markers and a trailing (done), milestone handoffs
- [Diagrams](#diagrams): Mermaid, or a generated SVG where it can't draw one; durable ones in docs and specs, a PR's in its description
- [Architecture Decision Records](#architecture-decision-records)
- [Changelog](#changelog): entries ship as `.changelog/` fragments, not edits to `CHANGELOG.md`
- [Documentation Review Checklist](#documentation-review-checklist)

## What to Document

**Always**: public APIs, complex business logic, architecture decisions, setup/configuration, non-obvious behavior, workarounds

**Don't**: self-explanatory code, implementation details that may change, what the code does (code should be self-documenting)

## Doc Audience

Every doc has one reader: a person or an agent. A doc written for both gives the person agent instructions to wade through and gives the agent a pitch to read around, so pick one and link to the other.

| Reader | Files | Written as |
| --- | --- | --- |
| Person | `README.md`, `docs/`, `runbooks/`, `specs/`, `CONTRIBUTING.md` | Gist first, why before how, concrete examples |
| Agent | `AGENTS.md` (and `CLAUDE.md`, `GEMINI.md`), `SKILL.md` and the files a skill reads, `.github/copilot-instructions.md`, `.cursor/rules/` | Rules and triggers, imperative, no pitch |

- **A human doc carries no agent instructions.** "When you change X, also update Y" belongs in `AGENTS.md`'s [docs map](#docs-map-in-agentsmd). A procedure an agent runs belongs in a skill, or in an agent file the README links to.
- **An agent doc links the human docs and never restates them.** `AGENTS.md` names the README that explains the layout; it doesn't copy the layout. Two copies drift, and the agent trusts its own.
- **Two exceptions.** Standards are shared reference, rules a person and an agent both read, so each stays one file, written as rules, and each rule lives in one file: any other file that needs it links that file and adds only what's its own (a language file gives its language's mechanism). A how-to a person hands to an agent by URL (the agent fetches one page) may end with one section headed `Instructions for Claude` (or the agent's name), with nothing agent-facing above it.

## README Ladder

A reader decides within a screen whether to keep going. So a repo's docs are a ladder: each rung gives the gist and links one rung down, and the reader stops wherever they've learned enough.

- **The root README is one screen.** What the repo is, in a sentence or two. Why a reader would care, shown with two or three concrete examples (what you type, what you get) rather than adjectives. Then where to go next. Setup, layout and reference sit below that screen or one rung down.
- **Every directory a reader would open gets a landing README**: what's in it, the gist of each part, and links. A folder with one file, or one only tools read (`.github/`, generated output), doesn't need one.
- **Each rung summarizes and links; it never copies the rung below.** A one-line gist and a link is the most a rung says about each child, so the full description lives in one file and a change updates one file.
- **Agent-facing files are the bottom rung.** A person reaches a `SKILL.md` or a spec only after a human-facing rung has said what it is and why they'd open it.
- **Maintainer docs are a side rung.** How the repo is built, loader rules and release mechanics go in their own file (`maintaining.md`, `CONTRIBUTING.md`) that the README links, not in its first screen.

## Docs Map in AGENTS.md

The ladder drifts unless whoever changes the code knows which doc describes it. A repo's `AGENTS.md` carries a `## Docs` section: the ladder's map, then the changes that trigger a doc update, each naming the files. It sits beside [review-visuals.md](review-visuals.md) "Review surfaces", the other structured `AGENTS.md` section.

```markdown
## Docs

Ladder: `README.md` -> `docs/README.md` -> `docs/<area>.md` -> `specs/`. Maintainers: `CONTRIBUTING.md`.

| When you | Update |
| --- | --- |
| Add or change an endpoint | `docs/api.md`, and any README example that calls it |
| Add, rename or remove a CLI flag or environment variable | `README.md` "Setup" and `docs/configuration.md` |
| Add a top-level directory | the root `README.md` contents, and a landing README if a reader would open it |
| Change a deploy or recovery step | its runbook in `runbooks/` |
```

- **A trigger names a change and a file**, never "keep the docs current", so the agent can check it against its own diff.
- **The update lands in the same PR as the change.** A doc fixed in a later PR was wrong on `main` in between. A copy published from the repo (a design-system page, mocks, a canvas) is generated from the repo by a script into a committed file that publishing pushes, and `make` fails when regenerating changes that file; otherwise it's deleted: a hand-kept copy goes stale within a day.
- **The PR is checked against the table before it's marked ready.** The agent matches each row's "When you" to the diff, updates the docs of every row that applies, and says so on the review guide's `Docs:` line ([review.md](review.md) "Description layout"). Whether a row applies is the agent's call, not a script's.
- **CI holds what a script can tell**: relative links resolve (`lychee --offline`, which `personal-repo-baseline` sets up), plus any coverage fact the repo needs (every skill has a README section). Whether an example is still true is judgment: the trigger table at PR time, and the drift pass in [codebase-review.md](codebase-review.md) for what slipped past it.

## Code Comments

- Explain **why**, not what
- Document non-obvious algorithms, performance trade-offs, and workarounds

### TODO Format

- `TODO:` — work to be done
- `TODO(username):` — assigned to someone
- `TODO: [TICKET-123]` — linked to a ticket
- `FIXME:` — known bug or broken behavior
- `HACK:` — temporary workaround, explain why and when to remove
- `NOTE:` — important context for the reader

## Filename Case Conventions

Markdown (and other doc) filenames follow three patterns, in priority order:

1. **Well-established root-level meta filenames → `ALL_CAPS.md`.** Reserved for filenames that tools, platforms, or long-standing Unix/open-source convention expect by that exact name:
   - `README.md`, `LICENSE`, `CHANGELOG.md`, `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, `SECURITY.md`, `AUTHORS`, `NOTICE`, `COPYING`, `TODO.md`
   - AI tool entry points: `AGENTS.md`, `CLAUDE.md`, `GEMINI.md`
   - Do **not** invent new ALL_CAPS names for project-specific docs — those go in bucket 3
2. **Companion docs for a non-Markdown file → mirror that file's casing.** When a Markdown doc documents a specific tool/config file, use the same casing as the file it describes plus `.md`:
   - `Makefile.md` (documents `Makefile`)
   - `Dockerfile.md` (documents `Dockerfile`)
   - `Procfile.md`, `Brewfile.md`, etc.
3. **Everything else → `lowercase-kebab-case.md`.** All other docs — guides, project-specific setup docs, specs, architecture notes, handoffs, FAQs — use lowercase letters with `-` as the separator:
   - `apple-developer.md`, `deployment-guide.md`, `getting-started.md`
   - `specs/product.md`, `specs/search-engine.md`, `specs/handoffs/handoff-m3-search-ui.md`

Case-sensitivity note: macOS is case-insensitive by default but Linux is case-sensitive. Lowercase-kebab is safe everywhere; `README.md` vs. `readme.md` would conflict on macOS but be distinct on Linux. Stick to the buckets above and this won't come up.

## Product and Technical Specs

Substantive project documents — product specs, technical designs, RFCs, and ADRs that describe "what we are building and why" — live in `{project-root}/specs/`. Keep them in version control alongside the code they describe. Handoff notes between milestones live in `{project-root}/specs/handoffs/`.

- New spec → `{project-root}/specs/{topic}.md` (e.g. `specs/product.md`, `specs/search-engine.md`, `specs/data-model.md`). The `specs/` folder already implies "this is a spec" — don't append a `-spec` or `_SPEC` suffix.
- Specs folder landing page (optional) → `specs/README.md` — a table of contents or short orientation for the folder. This is the one `ALL_CAPS.md` filename allowed inside `specs/` (see "Filename Case Conventions" bucket 1).
- Milestone handoffs → `{project-root}/specs/handoffs/handoff-m{N}-{topic}.md` (see "Implementation Milestones" below)
- Throwaway drafts, research, spikes → `.scratch/` (gitignored)
- A runner session's plan, session handoff, and asked-for drafts or research → `{project-root}/specs/handoffs/` under their usual names, removed or promoted before the branch merges (a runner's `.scratch/` dies with the container). A run's milestone file is not a handoff: it lives on the run branch ([solo.md](solo.md#the-milestone-file)). See [git.md](git.md) "AI Agent Behavior"

Do not scatter spec-level docs across the repo root or language-specific folders. The only exception is when a tool expects a fixed filename at the root (e.g. `README.md`, `AGENTS.md`, `CLAUDE.md`).

### Spec Structure Conventions

- Use `##` for top-level sections, `###` for subsections. Don't duplicate section numbers (e.g. avoid two `## 8.` headings)
- Prefer tables over long prose wherever data is tabular
- Code samples in fenced blocks with a language tag
- Cross-reference spec sections with `§{N}` or `§{N.M}` (e.g. "see §6.2 for details")
- Don't embed absolute filesystem paths or machine-specific values — keep specs portable

### Spec Authoring Workflow

- **Specs are living.** Superseded text is replaced, not appended to or struck through; an answered open question moves to the spec's decisions; a `Status:` line says what's built and what's still planned; and a spec that disagrees with the code is a review finding. Spec edits follow core.md "Wait for approval" like any other step, with an FYI checkpoint where the edit fixes a shape
- When in doubt about scope, ask before adding content — it's cheaper to agree on the outline than to rewrite prose

## Runbooks

Operational procedures (environment setup, deploys, verification checks, incident and recovery steps) live in `{project-root}/runbooks/{topic}.md` (e.g. `runbooks/setup.md`, `runbooks/public-cache-check.md`). Not `ops/`: "ops" names the platform operations plane, meaning the ops console, ops API and `OPS` role that staff use to run the product for customers. A runbook says what to do. The reasoning behind it belongs in a spec or ADR, linked from the runbook.

## Shell Snippets

My interactive shell is fish, so a command written for me to paste (chat, handoffs, plans, a PR's test steps, runbooks in my own repos) is fish, fenced `fish`. bash syntax mostly runs until it sets a variable, and that's where it fails quietly or loudly. Translate these:

| bash | fish |
| --- | --- |
| `export NAME=value` | `set -gx NAME value` |
| `NAME=value` (local) | `set NAME value` |
| `NAME=value cmd` | same (fish 3.1+) |
| `unset NAME` | `set -e NAME` |
| `export PATH="$HOME/bin:$PATH"` | `fish_add_path $HOME/bin` |
| `` `cmd` `` or `$(cmd)` | `(cmd)` |
| `$?` | `$status` |
| `cmd1 && cmd2`, `cmd1 \|\| cmd2` | same, or `cmd1; and cmd2`, `cmd1; or cmd2` |
| `{ cmd1; cmd2; }` | `begin; cmd1; cmd2; end` |
| `source .venv/bin/activate` | `source .venv/bin/activate.fish` |
| `eval "$(tool init bash)"` | `tool init fish \| source` |
| `if [ -f x ]; then ...; fi` | `if test -f x; ...; end` |
| `for f in *.md; do ...; done` | `for f in *.md; ...; end` |
| `cmd <<EOF ... EOF` | `printf '%s\n' ... \| cmd` |

A sequence for me to run (three or more commands, or one whose output decides what's next) goes on a runbook page, not in chat: `personal-owner-runbook`. A command that starts something and the command that watches it count as one: a workflow dispatch and `gh run watch`, a deploy and its status, a job and its log tail. The rules here still apply to each command on it.

Keep the `set` lines and the commands that use them in one fenced block, so copying a single block can't drop a variable. A value only one command needs goes inline as `NAME=value cmd` rather than `set -gx`, so it doesn't linger in my session.

This covers what I run by hand. Scripts with a shebang, Makefiles, CI steps, and git hooks stay POSIX `sh` or bash, and an agent's own tool calls use whatever shell the harness gives it. In a repo whose README or runbooks are written for a team in another shell, follow the repo.

### Handing me a workflow dispatch

When a step is "dispatch workflow X" and it's mine to do (the agent has no way to run it, or a repo rule reserves it to me, such as an apply or drift job only the repo owner may start), the handoff is the command, not the instruction. "Dispatch `drift.yml` on the repos stack" makes me open the Actions tab and find the input names; the command doesn't. Give a fish block with the dispatch, then the watch (the pair counts as one command toward the runbook threshold, [Shell Snippets](#shell-snippets)):

```fish
gh workflow run drift.yml --repo lolay/infrastructure --ref main -f stack=stacks/github/repos -f mode=drift
gh run watch --repo lolay/infrastructure (gh run list --repo lolay/infrastructure --workflow drift.yml --limit 1 --json databaseId --jq '.[0].databaseId')
```

- `--repo <owner>/<repo>` always, so it runs from any directory without the right clone. `--ref` is the branch the workflow file runs from (the "Use workflow from" box): name it even when it's `main`, and use the release branch for a cut on it.
- Fill in every input. Read the file's `on.workflow_dispatch.inputs` and take the required ones from the conversation or the repo; don't guess a value, and say so if one is missing instead of leaving a `<placeholder>`.
- After the block, one or two sentences on what to read when it finishes (a run summary, an artifact, a plan section) and anything the result line will mislead about. Not a recap of why the workflow exists.
- If the agent may dispatch it (`mcp__github__actions_run_trigger` or `gh workflow run` works from its session and no rule reserves it to me), it does that itself and reports the run link; the block is for the case it can't.

## Implementation Milestones

Large projects are broken into ordered milestones, each producing a user- or developer-visible deliverable before the next starts.

- **Naming:** prefix `m{N}` (lowercase) — `m1`, `m2`, …, `m13`. Avoid ambiguous generic terms like "Step" or "Phase" for this concept; reserve those for procedural steps within a milestone, algorithm steps, or onboarding-flow steps.
- **Section heading in specs:** `### m{N} - {Short Title}` (e.g. `### m3 - Search UI (Noop Models)`)
- **Widening order:** the first milestone is the narrowest end-to-end slice that works; each later one widens it with more cases, inputs or surfaces, never a horizontal layer (all the schema, then all the API). The higher-priority widening goes first, and the plan marks its [launchable bars](#launchable-bars) on that order; a set of fixes keeps its merge order (`personal-plan` reference.md "A set of fixes"). A spec's `## End state` says where the widening is headed (`personal-plan` reference.md "Skeleton").
- **Cross-references:** write `m7` inline (not "Step 7", not "milestone 7")
- **Commits and branches:** may reference the milestone tag, e.g. `m3 add floating search panel` or `feature/m3-search-ui`
- **Marking complete:** no strikethrough, ever. A milestone heading starts with an empty checkbox emoji, `### ⬜ m3 - Search UI (Noop Models)`, switches it to `✅` when the milestone ships, and appends ` (done)`, which stays authoritative where the two disagree: `### ✅ m3 - Search UI (Noop Models) (done)`. The emoji leads the heading text, before the `m{N}` ID. Apply the same ⬜/✅ lead to any tracking lists or tables of contents that enumerate milestones (e.g. a `specs/README.md` checklist). Don't mark inline `m{N}` cross-references in prose, only the milestone's own heading and list entries.

### Launchable bars

Launch is not an event a plan builds toward. A plan keeps its milestones in the widening order above, higher priority first, and marks bars on that one list: each bar is the smallest run of milestones, from m1, that an audience can use for real. Argue about the order and where the bars sit, never about what's "in launch". Cut the bars to these defaults unless the product's spec says otherwise:

- **`dogfoodable`**: the Owner uses it for real, on their own platform for one use case, to feel whether it works and shape it before the build is committed. No billing; setup by hand or in the ops console is fine.
- **`friends & family-able`**: invited people come in and kick the tires; it's for feedback and a little market validation. Invitees get in without the Owner's help; still no billing.
- **`launchable`**: it can be announced. For a paid product, billing starts here, with a trial up front; paid tiers (Pro, Pro+, Enterprise) are ordered milestones like any other.

The rules:

- **Mark the bars once**, on one line at the top of the plan's `## Steps`: `Bars: dogfoodable after m3, friends & family-able after m5, launchable after m7`. A plan names the bars its product hasn't reached: launchable for something people outside the team will use, the other two only where the plan uses them. A plan for internal work (a refactor, a set of fixes, the team's own tooling) or a product already past launchable names none.
- **Each milestone after a bar says why that bar doesn't need it**, in one line under its heading, naming the nearest bar before it: `After dogfoodable: the Owner can set accounts up by hand.`, `After launchable: sizing it needs usage data from launch.` Everything after the launchable bar is an ordered milestone, not a launch requirement.
- **Building never pauses at a bar.** No milestone or step waits for a launch or freezes for one; release work (a store submission, a tag) is an ordinary step that holds nothing after it. When an audience gets the product, on purpose or not, it gets every milestone done by then; if the next one finishes first, it's in.
- **A part may launch first**, the rest "coming soon": one platform (Android coming soon), one cloud (Google Cloud and AWS, Azure coming soon), an open core's OSS half before its paid half. The later part gets its own bar on the same line, `launchable (Android) after m9`, and never holds the product's.

### Steps within a milestone

When a milestone's plan has ordered steps, prefix them `s{N}` (lowercase). Step numbering is **scoped to its parent milestone** and restarts at `s1` for each milestone — so an `m1` plan may have `s1, s2, s3` and an `m2` plan may also have `s1, s2, s3, s4`.

- **Naming:** prefix `s{N}` (lowercase) — `s1`, `s2`, … Use for the ordered tasks an agent will execute to complete a milestone (e.g. inside a `.scratch/plan-{topic}-{word}.md` or a `### m{N}` spec subsection).
- **Section heading:** `#### s{N} - {Short Title}` when steps live as subsections under an `### m{N}` heading
- **Checkpoint:** a step that fixes a shape later steps build on carries a `Checkpoint: <the shape>` line under its heading; when it finishes, the session posts an FYI checkpoint ([collaboration.md](collaboration.md#three-ways-to-reach-the-owner)) and keeps going.
- **Cross-references:** within the same milestone, write `s2` inline. To reference a step in a different milestone, qualify it as `m{N}.s{M}` (e.g. `m3.s2`). Don't write "Step 2" or "step two" for these.
- **Commits and branches:** may reference the step alongside the milestone, e.g. `m3.s2 wire search results to view model` or `feature/m3-s2-search-results`
- **Marking complete:** same convention as milestones: `#### ⬜ s2 - Wire search results` becomes `#### ✅ s2 - Wire search results (done)`. In a tagged plan the tag still follows the separator (`#### ✅ s2 - [exec] Wire search results (done)`); see "Marking steps done" and "Tag placement" in [plan-execution.md](plan-execution.md). Apply to checklists and TOC entries that enumerate steps.
- **The spec moves with the step's PR.** (Inside a run only the root writes the spec, on the run branch. `main` already holds the approved spec, and the run's last PR carries only what the run changed to it and the fold: finished milestones shrink to a line per step, their bodies in `specs/<topic>-history.md` ([solo.md](solo.md#the-milestone-file)).) The plan leaves with its PR; the spec is what `main` keeps. So the PR that lands a step also updates the spec's status for it, the way it updates the plan's ` (done)` markers ([plan-progress.md](plan-progress.md)): the step marked done, the PR that landed it (added once the PR is open), and, where the repo applies or releases after merge, that result (`apply: pending` until it runs; the next PR to touch the spec records it). A status line or table that summarizes the milestone ("nothing built", "s1 to s3 merged") changes in the same PR. A spec that says less than `main` has built is drift, the same as a stale doc.

Reserve plain "step" prose for procedural steps in user-facing docs (onboarding flows, tutorials, algorithm walk-throughs) — not for plan execution.

### Plan execution

Model-tier tagging, the model picker and price table, progress marks, the fail-closed rule, and subagent delegation are in [plan-execution.md](plan-execution.md). A run's milestone file is [solo.md](solo.md#the-milestone-file).

A plan that changes a contract, a flow, a schema, or a repo's review surface carries a **Shape of the change** section: the areas it touches with their expected review tags, and a before/after preview when one is cheap (else `Preview skipped: <reason>; before/after at completion`). See [review-visuals.md](review-visuals.md) "Plan-time preview".

### Handoffs between milestones

When work transitions from one milestone to the next (m{N} → m{N+1}), the agent finishing m{N} writes a handoff file to `{project-root}/specs/handoffs/handoff-m{N+1}-{topic}.md`, with the contents the `personal-handoff` skill lists under "Contents" ("Milestone handoff").

Handoff files go in version control; they are part of the project's working record.

This rule supersedes the general-purpose `.scratch/handoff-{topic}-{word}.md` convention only for **milestone transitions on a project that has a `specs/` folder**. Ad-hoc handoffs (session wrap-ups, research, one-off spikes) still go to `.scratch/`. One case uses `specs/handoffs/` instead, under its usual names, removed or promoted before the branch merges: a runner session, where `.scratch/` dies with the container (its plan, session handoff, and asked-for drafts). See [git.md](git.md) "AI Agent Behavior" and the `personal-handoff` skill.

## Diagrams

Draw diagrams in Mermaid, in the Markdown they explain, so they diff and render on GitHub without an image pipeline. A diagram that should outlive a change (a system's architecture, a protocol, a lifecycle) lives in the repo's docs or `specs/`, next to the prose it illustrates, and is updated in the same PR as the code it describes. A diagram that explains one change (before and after) lives in that PR's description; [review.md](review.md) "Diagrams" covers which kind to draw and how to keep it readable on a phone.

A generated SVG is allowed where Mermaid can't draw the diagram, with its generator and data committed, so a change is a regeneration, never a hand edit.

## Architecture Decision Records

```markdown
# ADR-001: Title

## Status
Accepted | Proposed | Deprecated

## Context
Why a decision was needed.

## Decision
What was decided.

## Consequences
### Positive
### Negative

## Alternatives Considered
```

## Changelog

Follow [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) format: `Added`, `Changed`, `Deprecated`, `Removed`, `Fixed`, `Security`

**Entries ship as fragments, not edits to `CHANGELOG.md`.** Every PR that appends to `## [Unreleased]` edits the same lines, so open PRs conflict with each other and each merge forces the rest to be fixed up (a merge queue just ejects them). Instead, as HashiCorp does, each PR adds its own file to `.changelog/` beside the `CHANGELOG.md` it feeds, and the cut assembles the files into the `## [vX.Y.Z]` section and deletes them; a release cut dates it ([versioning.md](versioning.md#cut)):

- **File**: `.changelog/<name>.txt`, any unique name: the branch slug (`serve-grayscale-theme.txt`) or the PR number. An agent usually commits before the PR exists, so the slug is the default.
- **Body**: one fenced block per entry, ` ```release-note:<kind> `, where the kind is a Keep a Changelog section in lowercase (`added`, `changed`, `deprecated`, `removed`, `fixed`, `security`). Write the entry as it should read in the changelog; one file can hold several blocks.
- **No user-visible change, no fragment**: label the PR `no-changelog`. A CI check fails a PR with neither, and a PR that adds an entry or heading to `CHANGELOG.md` above its latest release; only the cut writes new entries.
- **Order** is merge order: when each file landed on the branch, not its name.
- **Released entries live only in `CHANGELOG.md`.** The cut deletes the fragments it used, so `.changelog/` holds exactly what's pending. HashiCorp keeps every file and diffs git refs to find each release's set; that buys nothing here once the entry is in `CHANGELOG.md` and git history, and costs a directory that grows forever. To fix a released entry, edit `CHANGELOG.md`; the check allows it.
- **More than one changelog** (a repo with several components): each gets its own `.changelog/` beside it. A change needs a fragment in every component it touches, shared code counted for every component that links it (a change that is only what a cut writes needs none), and the root `CHANGELOG.md` is an index of the others ([versioning.md](versioning.md#components)).
- `.changelog/README.md` documents the format for contributors and keeps the directory in git between releases.

The `personal-release` skill ships the tooling (`changelog.py`, the CI check, the README) and the steps to adopt it in an existing repo. Repos that haven't adopted it keep appending to `## [Unreleased]`.

## Documentation Review Checklist

- [ ] Accurate and up-to-date with code?
- [ ] Examples working and tested?
- [ ] Clear and easy to understand?
- [ ] Links working?
- [ ] Formatting consistent?

Include documentation changes in code reviews. Docs change in the same PR as the code, and the repo's [docs map](#docs-map-in-agentsmd) says which ones.

## Language-Specific Guidelines

- **[Python](python/documentation.md)**
- **[Swift](swift/documentation.md)**
- **[Kotlin](kotlin/documentation.md)**
- **[Go](go/documentation.md)**
