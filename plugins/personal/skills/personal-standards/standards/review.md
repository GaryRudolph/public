# Review Guides

How an agent hands a change to a human reviewer. Agents write code faster than anyone can read it line by line, so the goal is the least human review that doesn't raise reverts or incidents: the reviewer studies what can hurt (contracts, data, auth, concurrency), checks what changes behavior (orchestration, error handling), and skims or skips the rest. The agent's job is to say which is which, show evidence, and draw what changed shape.

Contents:

- [Review tiers](#review-tiers): `[study]`, `[check]`, `[skim]`, `[skip]` per area; the PR's tier is the highest; risk tags; blast radius; trade-off
- [Time to understand](#time-to-understand): about 2 minutes for the visible TL;DR, on a phone, at an engineering manager's altitude
- [Three moments](#three-moments): plan, pre-PR, PR
- [Giving feedback](review-agent.md#giving-feedback): a label on every comment; `blocking:` names a trigger that happens in real use
- [Agent reviews on a PR](review-agent.md#agent-reviews-on-a-pr): review levels by tier and risk, `/code-review` in the draft, Copilot once ready, each finding tiered before the agent's triage, one push per round, the tally
- [Description layout](#description-layout): the PR description in two layers: a visible TL;DR for an engineering manager (today and the change, the before and after, the tier, blast radius and trade-off), then collapsed blocks for the engineer reading the code
- [Evidence](#evidence): commands and results, "not run" when it wasn't
- [Before and after](#before-and-after): required and visible on a `[study]` or `[check]` PR; a table, a diagram pair or images, by what changed
- [Visual changes](review-visuals.md#visual-changes): if the visual fits in the description, show it there (Mermaid for a diagram, images for what a person looks at); if it makes the PR excessively long, keep the key pair visible and collapse or link the rest
- [Diagrams](#diagrams): before from the base commit, after from head, only where structure changed
- [Plan-time preview](review-visuals.md#plan-time-preview): when cheap, else at completion
- [Review surfaces](review-visuals.md#review-surfaces): a repo's own before/after renderers, in `AGENTS.md`
- [The draft](#the-draft): `-review.md` on the branch until the PR opens, then the description itself
- [Ownership](#ownership)

Two companions, by reader: [review-agent.md](review-agent.md) for whoever runs the review of a PR (feedback labels, review levels, triage, the [Fast lane](review-agent.md#fast-lane)), and [review-visuals.md](review-visuals.md) for a change a person looks at (images and where they may live, the plan-time preview, review surfaces). A PR with no visual change needs neither of the second.

The `personal-review-guide` skill runs the procedure. This file says what good looks like.

## Review tiers

Each area of a change (a group of files, or one hunk that matters) gets one tag saying what the reviewer should do with it:

| Tag | Reviewer | Typical areas |
| --- | --- | --- |
| `[study]` | Reads every line and questions the design | Public contracts, schema, auth, concurrency, irreversible operations |
| `[check]` | Reads the named hunks and confirms them against the evidence | Orchestration, error handling, rewritten tests, behavior-changing config |
| `[skim]` | Glances for surprises | Refactors covered by tests, docs, renames |
| `[skip]` | Trusts the tooling | Generated files, lockfiles, vendored code, formatting |

**Default-up bias**: when an area could take either of two tags, it takes the deeper one. A `[skim]` that should have been `[study]` is how a bad change merges; a `[study]` that should have been `[skim]` costs a few minutes.

### `[study]` checklist

An area is `[study]` if any of these is true:

- It changes a contract other code or people depend on: an API path, request or response shape, wire or file format, event, CLI flag, environment variable, or public type.
- It changes persisted data: a schema, a migration, a backfill, what gets written where.
- It touches auth, authorization, crypto, secrets, or input validation at a trust boundary.
- It changes concurrency or delivery: threads, async tasks or goroutines sharing state, locking, ordering, retries, idempotency, timeouts that guard other work.
- It does something hard to undo: deletes data, sends email or money, writes to an external system.
- A repo [review surface](review-visuals.md#review-surfaces) tags it `[study]`.

### `[check]` checklist

Not `[study]`, and any of these is true:

- It changes control flow across components: orchestration, the order of calls, what calls what.
- It changes error handling: what's caught, retried, swallowed, logged, or surfaced to a user.
- It deletes or rewrites existing tests, or loosens an assertion. Read these early: a rewritten test can hide a changed behavior.
- It changes config, feature flags, infra, or dependencies in a way that changes runtime behavior.

### `[skim]` and `[skip]`

`[skim]` needs all of: behavior is preserved or the change is local to one unit, tests that cover it ran, and nothing above applies. `[skip]` is for output a tool produced (generated code, a regenerated lockfile, vendored code, a formatter pass) where that tool ran; name the tool.

### PR tier

A PR gets one tier: the highest tag among its areas. Contracts at `[study]` and tests at `[skim]` make a `[study]` PR. The areas keep their own tags, so the reader still sees which parts don't need studying. The change sets the tier, not the author: an agent's change isn't riskier for being an agent's, and a senior engineer's isn't safer.

The tier suggests how many people review it. The repo's rules decide.

| PR tier | Suggested human reviewers |
| --- | --- |
| `[study]` | Two, one of whom knows the contract or data |
| `[check]` | One |
| `[skim]`, `[skip]` | None beyond the author reading the guide |

An agent's review (Claude Code Review, Copilot, Codex) is a sensor, not a verdict, and never counts as a person's, even where a repo lets its approval satisfy a required approval ([Agent reviews on a PR](review-agent.md#agent-reviews-on-a-pr)). The intent paragraph is what a review bot should check the diff against; a repo using Claude Code Review can say so in its `REVIEW.md`.

### Risk tags

A tier says how deep to read; a risk tag says why, and what to read for. Tag an area with any that apply, after its tier: `[study] [security]`. The PR carries the union on its tier line: `Review tier: [study] [security] [hotspot]`.

| Tag | The area | Read it for |
| --- | --- | --- |
| `[security]` | Auth, authorization, sessions, crypto, secrets, input validation at a trust boundary | Who can now do what, what's trusted, what leaks |
| `[financial]` | Money moves or is computed: payments, billing, refunds, pricing, ledgers, payouts | Rounding, idempotency, double charges, currency, audit trail |
| `[pii]` | Personal data is read, stored, logged, exported or deleted | What's collected, where it ends up (logs included), retention and deletion |
| `[concurrency]` | Threads, async tasks, goroutines or workers share state; locks, queues, retries, ordering or idempotency change | Races, deadlocks, lost or doubled work, ordering under failure; tests rarely catch these |
| `[hotspot]` | A file among the repo's 15 hottest: commits touching it in the last 180 days times its lines, in source, orchestration, api or schema paths | Defects cluster where code is both big and churning; read the surrounding code, not just the hunk |

The first four come from the change: path names hint (the facts script lists them), the code decides. `[hotspot]` is a fact about the file; the script computes it, and the same list feeds a full review ([codebase-review.md](codebase-review.md)). Risk is the harm if the change is wrong, not its size, so a one-line change to a refund path is `[financial]`. A risk tag usually comes with `[study]` (the checklist above covers security and data), but `[hotspot]` can sit on a `[skim]` refactor. Tags tell the human what to look for and set the agent review's level ([Agent reviews on a PR](review-agent.md#agent-reviews-on-a-pr)).

A repo that wants a tag enforced, not just stated, maps it to paths in `CODEOWNERS` or a reviewer tool's path instructions (Copilot's `.instructions.md` `applyTo`, CodeRabbit's `path_instructions`). That's repo config, not this standard.

### Blast radius

Next to the tier, one line on who or what breaks if the change is wrong (callers, users, stored data, deploys) and how reversible it is, with how to undo it when a revert alone doesn't (a flag, a down migration). "Every `/v1/orders` client; additive field, revert is safe" tells the reviewer more than a risk word.

**Reversible without a major rewrite.** A PR is reversible when reverting its squash commit restores the prior behavior with nothing else to do. It is not reversible when any of these hold:

- it writes data in a shape old code can't read;
- a consumer outside the repo starts depending on it;
- a later merged PR builds on it, so reverting it drags that PR too;
- undoing it needs a coordinated change elsewhere.

Only revert-alone counts: a rollback that takes a migration, a second PR or a change in another repo isn't one. The test applies to every merge the root makes, in a run under any profile or not, and it can only make the root decline: a PR that fails it waits for the Owner, and passing it grants nothing the merge gate hasn't already cleared.

### Trade-off

Under the blast radius, one line on what the change gives up if it's right: speed, memory, money, output or behavior, flexibility, compatibility, or code that's harder to change safely. The blast radius says what breaks if the change is wrong; the trade-off says what it costs if it's right, so the Owner doesn't have to ask. Weigh each kind that could apply before writing the line, and when none does, say how that was checked: `Trade-off: none found; every render byte-identical (354 of 354), memory down`. A cost the change accepts on purpose is named with why ("adds up to 2 s to an order read when the carrier is slow; a webhook would need an inbound endpoint"). A `[study]` or `[check]` PR always has the line; a `[skim]` or `[skip]` one drops it when there's nothing to say.

## Time to understand

The visible part of the description is the TL;DR the Owner decides to approve from, in about 2 minutes on a phone. It's written for an engineering manager at system level: someone who knows what the system does and who uses it, and reads its shape (components, contracts, data) rather than its implementation. Anything customer- or product-facing is named exactly: an endpoint and its payload, a CLI flag, a config key, a setting, an event, a table and its columns, a message a user sees. So is the system's shape: a new service, component, class or public function that other code or people build on. What stays below the fold is implementation: private helpers, local variables, how the inside of a function changed. A diagram or a contract beats prose ([Before and after](#before-and-after)). From it they should understand the problem and the change (the today paragraph, the before and after, the proof), judge the risk and the price (the tier, the blast radius and the trade-off), and see what needs their call. Test it before showing it: could that reader say what changed, why, and what it cost, in one sentence each, without opening the code? To go deep, one tap opens the reading order: where to look and what to confirm there, written for the engineer reading the code. Every claim points at where it can be checked: approval comes from understanding, not from trusting the author. The TL;DR is roughly 300 words, tables included. Each collapsed block fits on about one phone screen. If it doesn't fit, the writing is too long or the PR is too big.

The guide states `Review time: ~N min`: the agent's estimate of reading the guide plus each area at its tag. A rough rate is a minute per 25 changed lines at `[study]`, per 75 at `[check]`, per 250 at `[skim]`, and nothing for `[skip]`. Above about 30 minutes, say so in the guide and propose a split; [git.md](git.md) already asks for PRs under 400 changed lines.

## Three moments

The same document serves three moments, so it's written once and kept current.

| Moment | When | What the human sees |
| --- | --- | --- |
| Plan | A plan changes a contract, a flow, a schema, or a review surface | A "Shape of the change" section in the plan: the areas with expected tags, and a before/after [preview](review-visuals.md#plan-time-preview) |
| Pre-PR | The work is done and the agent is about to open the draft PR, or the human asks for a walkthrough | The draft PR description. Where the harness has Artifact pages (they render Mermaid), publish it as one; the terminal gets the PR tier, review time and reading order |
| PR | Opening the PR, and each push after | The description itself, regenerated when a push changes a tagged area, the tier, or the evidence |

Not every back-and-forth in a session needs a walkthrough: the pre-PR one is the one that counts.

## Description layout

Everything goes in the PR description, because that's what a reviewer opens on GitHub, often from a phone, and because the squash copies it to `main` as the commit message ([git.md](git.md) "PR Body"). It has two layers. The TL;DR is visible and written for an engineering manager ([Time to understand](#time-to-understand)): what's true today and what changes, the before and after, and the review guide's decision lines. Everything for the engineer reading the code is collapsed under it, one tap away: the reading order with validation, then one `<details>` block per tier present, deepest first, then Decisions. Every block starts closed.

````markdown
Today `GET /v1/orders/{id}` says nothing about shipping, so the mobile app
can't show progress and support answers "where's my order" by hand.

This adds a `fulfillment` status to that response, filled by polling the
carrier. Closes #123. Plan: `specs/fulfillment.md`.

## Before and after

`GET /v1/orders/{id}` gains one field; the rest of the response is unchanged:

```json
"fulfillment": {"status": "shipped", "carrier": "ups", "updateTime": "2026-12-14T18:02:00Z"}
```

| Case | Before | After |
| --- | --- | --- |
| Carrier is down | not called | 200, `status: unknown` |

## Review guide

Review tier: [study], because the order API's response gains a field.
Blast radius: every orders client; the field is additive, a revert is safe.
Trade-off: an order read now asks the carrier, adding up to 2 s when it's slow; a webhook would avoid that but needs an inbound endpoint to secure.
Proof: a carrier that times out gives `unknown`, not an error; `TestCarrierTimeout` fails on base and passes on head.
Review time: ~12 min

<details>
<summary>Reading order and validation</summary>

1. [study] [`api/orders.proto`](https://github.com/acme/orders/pull/124/files#diff-<sha256>): the field is optional, so old clients still parse the response
2. [check] [`orders/service.go`](https://github.com/acme/orders/pull/124/files#diff-<sha256>): a carrier timeout returns `unknown`, never an error
3. [check] [`orders/service_test.go`](https://github.com/acme/orders/pull/124/files#diff-<sha256>): the two rewritten cases still assert the old fields
4. [skim] [`docs/orders.md`](https://github.com/acme/orders/pull/124/files#diff-<sha256>)
5. [skim] [`orders/carrier.go`](https://github.com/acme/orders/pull/124/files#diff-<sha256>): nil check on an empty tracking number (tagalong: found while wiring the timeout)
6. [skip] `gen/`, [`go.sum`](https://github.com/acme/orders/pull/124/files#diff-<sha256>) (buf, go mod tidy)

Validation:

- `make test`: pass, 412 tests
- `make e2e`: not run, needs staging credentials
- Docs: "Add or change an endpoint" applies; `docs/orders.md` updated (item 4)

</details>

<details>
<summary>[study] Contracts</summary>

| `status` | Means |
| --- | --- |
| `pending` | no carrier scan yet |
| `shipped`, `delivered` | the carrier's last scan |
| `unknown` | the carrier didn't answer in 2 s |

</details>

<details>
<summary>[check] Control flow and error handling</summary>

...before/after diagram of the carrier call, what's retried, what's surfaced...

</details>

<details>
<summary>Decisions</summary>

- Polled the carrier instead of a webhook: no inbound endpoint to secure yet.

</details>
````

- **Title**: names the change the PR's tier comes from, in the TL;DR's words: what changes for users or the system, not the function that changed ("Restore the layout speed lost in #402", not "Snapshot layout state only when a lower level is tried"). A PR that carries two changes names both, or the deeper one, never only the easier one ([git.md](git.md) has the format).
- **Today and the change**: two short paragraphs, no heading. The first says what's true today and what goes wrong or is missing; the second says what this PR changes, with the issue, spec or plan it closes or follows. Both are written for a reader who has seen neither the session nor the plan, since that's who reviews it and who reads `main` later:
  - A link is for depth, not for understanding. A plan, decision, issue or other PR the paragraphs lean on gets its one-line content inline, a plan in another repo included.
  - No label a session or a plan coined (a decision number, "change 2", "release A", a queue or milestone name) unless the same sentence says what it is. The same goes for the rest of the description.
  - System level, not implementation ([Time to understand](#time-to-understand)): name what's customer- or product-facing and the system's shape exactly (an endpoint, a CLI flag, a config key, a table, a new component or a class other code builds on), and say what the implementation does instead of naming its parts ("layout saved a full copy of its working state before every item", not "`snapshotSequencing(ctx)` ran before every item"). The same holds for the rest of the TL;DR; the `Proof:` line may also name the test to open.
  - Bookkeeping lines (`Queue: <set> <n>`, a session link) go at the end, never first.
  - A repo template with Summary and Motivation headings keeps them: Motivation is the today paragraph.
- **Before and after**: its own visible section on a `[study]` or `[check]` PR; see [Before and after](#before-and-after).
- **Review guide**: the decision lines, visible: the `Review tier:` line with its reason, the blast radius, the [trade-off](#trade-off), the `Proof:` line, a `Needs your call:` line when there is one, and the review time. Then, collapsed under `<summary>Reading order and validation</summary>`, the reading order as a numbered, tagged list, followed by Validation. The reading order is for the engineer reading the code, so implementation names belong here. Contracts and the tests that define new behavior come first. Each line says what to confirm there, as a claim the diff can prove or refute ("a carrier timeout returns `unknown`, never an error"), in one line; listing what the diff contains (each field, each validation) is the diff's job. A tagalong ([git.md](git.md) "Creating") is an area like any other, tagged on its own merits and ending `(tagalong: <why>)`. Each path in the reading order links straight to its diff, `https://github.com/<owner>/<repo>/pull/<n>/files#diff-<sha256 of the path>`, the anchor GitHub gives each file in the PR's changed files; `[skip]` paths too, since a link is markup and adds nothing to the length on a phone. An area that's a directory links its main file, or nothing. The PR number doesn't exist until the PR opens, so the draft links the compare view (`/compare/<base>...<branch>#diff-<sha256>`, same anchor) and the description switches to the PR's links once it's open, since the compare view dies with the branch.
- **`Proof:` line**: the one check that shows the change does what it says, as a fact the reviewer can open, said first in the TL;DR's words (what it shows) and then by name (the test or render to open): the test that fails on base and passes on head, a render, a fixture scored cold. Not the suite that passed; that's Validation. A `[study]` or `[check]` PR with nothing that can show it (a prose rule a reader judges) says `Proof: none, <reason>`.
- **`Needs your call:` line**: what the Owner must settle before approving, in one line each: a review finding left open, a decision the change didn't make, a doc only the Owner can change. Never only in Validation or a collapsed block. Dropped when there's none. A call found after the PR opens goes on the line then; one the Owner (in a run, the root) settles comes off before the merge, into Decisions with the answer, so the squash never lands an open call on `main`.
- **`Docs:` line**: the last line of Validation; the repo's [docs map](documentation.md#docs-map-in-agentsmd) checked against the diff. Name each row whose "When you" the change matches and whether its "Update" docs are in this PR; a row that looks close but doesn't apply gets a clause on why. A row that applies and isn't updated is fixed in this PR before it's marked ready, not listed as open, unless it needs the Owner (a doc in another repo, a call on what it should say): then the line names it and so does `Needs your call:`. `Docs: no row applies` or `Docs: no docs map` when that's the answer.
- **Validation**: see [Evidence](#evidence). A list, one check per line, ending with the `Docs:` line, in the reading-order block after the list. A repo template with its own Validation heading keeps it, collapsed the same way. There's no Rollback section: the [blast radius](#blast-radius) says how to undo the change.
- **Tier blocks**: collapsed, deepest first; inside each, whichever of these the tier's areas need beyond the visible before and after: Contracts (a before/after table), Control flow (before/after diagrams), Data and schema, Error handling (new failure modes, retries, what's swallowed). Leave a blank line after `<summary>` or the Markdown inside won't render.
- **Decisions**: alternatives ruled out and why, collapsed, last.
- Drop any section, line or tier with nothing to say, except Before and after and `Proof:` on a `[study]` or `[check]` PR, which say there's none and why (`None: <reason>`, `Proof: none, <reason>`) instead. A `[skip]` block, if any, is just the linked file list with the tool that produced each.
- Keep tables to three or four narrow columns; wider ones scroll sideways on a phone.

`<details>` tags and Mermaid source land on `main` through the squash. That's accepted: the design record sits with the change.

## Evidence

Show, don't assert. Validation lists each check that was run with its result (`pass`, `fail`, or the count), and each check that applies but wasn't run as `not run` with the reason. Never describe an unrun check as passing. Separate failures that exist on the base branch from new ones. When behavior changed, the guide's `Proof:` line names the test that fails if the change is reverted. A screenshot or a rendered output is evidence for a visual change; a paragraph saying it looks right isn't.

## Before and after

A `[study]` or `[check]` PR shows what changed as a before and an after, in a `## Before and after` section between the opening paragraphs and the review guide. It's visible, not collapsed: it's the fastest way to understand a change, and it's what gets left out when it's optional. Pick the form by what changed:

| What changed | Show |
| --- | --- |
| Who can do what: access, permissions, protection rules | A table, one row per actor or action |
| An API: a new or changed endpoint | The method and URI with a key snippet of the request or response payload, before and after; a table when many fields change |
| A contract or config: fields, flags, settings, defaults, limits | A table, one row per field or setting |
| Behavior for given inputs: validation, a guard or lint, a parser, error handling | A table, one row per input or case, with the result before and after |
| Components or services: what's added, split or connected | A C4 diagram pair at container or component level, drawn as a flowchart ([Diagrams](#diagrams)) |
| Classes or interfaces other code builds on | A UML class diagram pair |
| A table design or data model | A UML entity-relationship diagram pair |
| A call path, orchestration, a lifecycle | A Mermaid pair ([Diagrams](#diagrams)) |
| Something a person looks at: a screen, a rendered diagram, a generated image, PDF or chart, a [review surface's](review-visuals.md#review-surfaces) render | The before and after as one combined image in the description when it fits; the key pair visible and the rest collapsed or linked when they'd make it excessively long ([Visual changes](review-visuals.md#visual-changes)), with a table of what differs |
| Text output: CLI output, an infrastructure plan | A fenced before block and after block, with a table that sums it up (an infrastructure plan only where the visibility rule below allows) |

- **System level, from the outside in**: the section is part of the TL;DR, so it shows what a user, caller or operator sees, one row per case they'd hit, with the result before and after; an exact message beats "rejected". A config change, say, is each old key, flag or tool argument someone might send and what it does now, new cases marked `n/a` before. Where the system's shape changed, draw it: C4 for components and services, UML for classes and tables, the URI and a payload snippet for an API. Implementation (a private call path, a helper) is the view only when nothing at system level changed, and a performance change shows the numbers.
- **Before from the base commit, after from head**, read from the code, never from memory or the plan ([Diagrams](#diagrams) has the same rule). Keep a row the reader would worry about even when it didn't change, marked unchanged.
- **Text output follows the images' visibility rule** ([Visual changes](review-visuals.md#visual-changes), "Hosting the images"). Pasted text output, an infrastructure plan above all, can expose resource IDs, IP ranges, service-account emails or unmarked sensitive values, so on a public repo the description keeps only a summary of types and counts (no IDs, ranges, emails or values) and the full output goes on the [private page](review-visuals.md#images-on-a-private-page) the images use, which holds text as well as images (no tokens or setup added to the repo for it). Link CI-published output only where that location is access-controlled. Paste it only when the repo is private, and never customer data, secrets or personal data, even there: use a fixture or redact it.
- **One view above the fold**: the table (about six rows) or the one diagram pair that explains the change. Further views go in the tier blocks.
- **Nothing existed before**: show the after alone and say so.
- **Nothing to show**: the section is one line, `None: <reason>`, such as a behavior-preserving change tagged `[check]` by default-up bias. A small diff isn't a reason.
- A `[skim]` or `[skip]` PR drops the section.

The personal plugin's hook checks that the section is there when a `[study]` or `[check]` PR is created (`personal-review-guide`); what's in it is the author's.

## Diagrams

Draw only where structure changed, and pick the diagram that fits:

| What changed | Mermaid diagram |
| --- | --- |
| Components, services, containers and what connects them (C4) | `flowchart TD`, each node `name<br/>[technology]<br/>purpose`, each edge labelled. Mermaid's own `C4Container` draws its text too small to read on a phone |
| Classes and interfaces (UML) | `classDiagram` |
| A request or call path between components | `sequenceDiagram` |
| Orchestration, a pipeline, branching control flow | `flowchart TD` |
| A lifecycle or status field | `stateDiagram-v2` |
| Tables, entities, relations (UML entity-relationship) | `erDiagram` |

- **Before from the base commit**, read from the code at the merge-base (`git show <base>:<path>`), never from memory or from the plan. **After from head.** Use the same node names in both so the difference is the only difference.
- Mark what changed in the after diagram with a thick stroke and what went away in the before diagram with a dashed one, rather than fill colors, so both read in GitHub's light and dark themes.
- Under 15 nodes, top to bottom so it fits a phone's width. Split a bigger picture into one diagram per concern.
- Regenerate on every push that changes the drawn code. A diagram that describes an earlier push is worse than none.
- Durable architecture diagrams belong in the repo's docs or specs; the PR's diagrams describe this change.

GitHub's web and mobile browser render Mermaid in PR descriptions. Rendered output (SVG or PNG from a review surface) goes in as images when it fits, and is collapsed or linked when it would make the description excessively long ([Visual changes](review-visuals.md#visual-changes)); the pre-PR Artifact page embeds the same files.

## The draft

The description is drafted in a file the skill regenerates from, kept where plans are kept: `specs/handoffs/` on a runner, committed and pushed so it survives the container; `.scratch/` on a workstation. Its name is the plan's name with `-review` added, so they sort together: `plan-auth-otter.md` and `plan-auth-otter-review.md`. Without a plan it's `{topic}-{word}-review.md`.

The draft is a working copy until the PR opens; from then on the description is the copy. The squash copies the description to `main`, so the draft file must not ride along, and a PR can merge minutes after it opens, before any cleanup commit. So a runner removes the draft (`git rm`) in the push that opens the PR: commit the removal, push, then open the PR with the draft's text as the body, and restore the file if the PR doesn't open. Later runs on that PR write the draft to `.scratch/` and publish it straight to the description, which is what outlives the container. A workstation's draft is in `.scratch/` and never reaches the branch. Plans and session handoffs in `specs/handoffs/` come out in the push before the PR is marked ready ([git.md](git.md) "Merging"), and so does the `<topic>-<word>-review/` folder of before/after images ([Visual changes](review-visuals.md#visual-changes)): the description's links are pinned to the commit that added it, so they outlive the removal.

## Ownership

Whoever directed the agent owns the guide as much as the code: read it before the PR opens, because a confident, wrong review guide is worse than none. The agent that wrote the change writes the guide, since it knows the intent; a fresh-context reviewer, not the author, checks the code against it.

This is the review of a change on its way in. A review of `main` after changes land, full, incremental or across repos, is [codebase-review.md](codebase-review.md); a branch's own pre-PR review is its draft round ([Agent reviews on a PR](review-agent.md#agent-reviews-on-a-pr)), and stays out of `specs/reviews/`.
