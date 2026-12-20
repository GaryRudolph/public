<!--
A review guide in two layers (personal standards, review.md). Everything
above the first <details> is the TL;DR: in about 2 minutes on a phone, an
engineering manager should understand the problem and the change, judge
the risk and what it costs, and see what needs their call, at system
level: anything customer- or product-facing named exactly (an endpoint and
its payload, a flag, a config key, a table, a new component or class other
code builds on), no implementation detail (private helpers, how a function's
inside changed). The reading order and the rest, for the engineer reading
the code, are collapsed under it. Every claim points at where it can be
checked. Write for someone who hasn't seen the session or the plan: what's
true today before what changes, a linked plan's or issue's one-line
content inline, no label they'd have to look up.

Tag each area of the diff with what the reviewer should do with it; the PR's
tier is the highest tag, and an area that could take two takes the deeper.

- [study] read every line: contracts, schema, auth, concurrency, anything
  hard to undo.
- [check] read the named hunks: control flow, error handling, rewritten
  tests, behavior-changing config.
- [skim] glance: refactors covered by tests, docs, renames.
- [skip] trust the tool: generated code, lockfiles, formatter passes.

Drop any section, line or tier with nothing to say. A [skim] or [skip] PR
also drops Before and after, Trade-off and Proof; a [study] or [check] PR
keeps them, as "None: <reason>", "Trade-off: none found; <how checked>" and
"Proof: none, <reason>" when there's nothing to show.
-->

Today <what's true now, and what goes wrong or is missing>.

This <what changes>. Closes #

## Before and after

<!--
The one view that explains the change, read from the base commit and from head, from the outside in: what a user, caller or operator sees, one row per case they'd hit, with the result before and after. Where the system's shape changed, draw it. Forms: a table for who can do what, a contract or config, or behavior per input; for an API, the method and URI with a key payload snippet; a C4 pair for components or services; a UML class or entity-relationship pair for classes or tables; a Mermaid pair for a flow or lifecycle. Implementation only when nothing at system level changed.

If it fits in this description, show it here: Mermaid for a diagram, or for anything a person looks at (a screen, a rendered diagram, a generated image) the before and after as one combined image (Before and After labelled, side by side or stacked by aspect fit, review-visuals.md "Visual changes"). If that would make the PR excessively long, keep the one pair that shows the point here, visible, and put the rest in a closed <details> block or link them (a gallery, a CI artifact). Customer data, secrets and personal data never go in any repo, private included: re-render from fixtures. On a public repo, or when you can't tell, also never commit images that are proprietary, from outside the repo, or that you're unsure about: link a private page instead. Otherwise crop to what changed, render both sides the same way, commit the images to specs/handoffs/<topic>-<word>-review/ in a commit of their own, and link them by that commit's SHA in the image line below, which makes the image a link to its blob/<sha>/<path> page (review-visuals.md "Visual changes"). On a private repo the GitHub iOS app's in-app view shows no committed images (Safari does), so end this section with _Images blank in the GitHub app? Tap the image to open it._ The image line sits outside this comment so it renders: fill it in, or delete it when there's no image. The table below says what to look for in the images.

Text output (CLI output, an infrastructure plan) follows the same visibility check: on a public repo, or when you can't tell, the description keeps only a summary of types and counts (no IDs, ranges, emails or values) and the full output goes on a private page the reviewers can sign in to (never a public bucket or an unsigned URL). Paste it only on a private repo, and never customer data, secrets or personal data: use a fixture or redact it (review.md "Before and after").
-->

<a href="https://github.com/<owner>/<repo>/blob/<sha>/specs/handoffs/<topic>-<word>-review/<name>.png"><img src="https://github.com/<owner>/<repo>/raw/<sha>/specs/handoffs/<topic>-<word>-review/<name>.png" alt="Before and after: <what to look at>"></a>

| <what> | Before | After |
| --- | --- | --- |
| <actor, field or case> | | |

## Review guide

Review tier: [check], because <reason>.
Blast radius: <who or what breaks if it's wrong; how reversible, and how to undo it when a revert alone doesn't>.
Trade-off: <what it gives up if it's right: speed, memory, money, behavior, flexibility, compatibility, harder-to-change code; or "none found; <how that was checked>">.
Proof: <what it shows, in plain words; then the check that fails on base and passes on head: `<test>`, a render, a fixture>
Needs your call: <an open finding or decision only the Owner can settle; drop the line when there's none>
Review time: ~N min

<details>
<summary>Reading order and validation</summary>

<!-- Reading order, for the engineer reading the code: contracts and the tests that define new behavior first. One line per area, saying what to confirm there, not what the diff contains. Link each path to its diff. -->

1. [check] `path`: <what to confirm there>
2. [skim] `path`

Validation:

<!-- One line per check: what ran, with its result, and what applies but didn't run, with why. -->

- `<command>`: pass, fail, or not run (why)
- Docs: <each docs-map row the change matches, and whether its docs are in this PR; or "no row applies">

</details>

<!-- One collapsible block per tier present, deepest first, all closed. Keep the blank line after <summary> or the Markdown inside won't render. -->

<details>
<summary>[check] Control flow and error handling</summary>

<further before/after for this tier's areas: contracts table, Mermaid diagrams, data, error handling>

</details>

<details>
<summary>Decisions</summary>

<alternatives ruled out, and why>

</details>
