# Unattended runs and Owner sittings

Status: draft, 2026-12-09. Next: the Owner's review. Owner: needed, approval and 4 open questions.
Run branch: `run/unattended-runs`
Root: none yet
Handle: heron
Budget: about $20 for the run (API-equivalent). Spent: none.
Optimize: unattended

## Goal

Let the Owner mark a plan `Optimize: unattended` and get a run shaped to
need them as few times as possible, at moments they can plan for. The run
model already works unattended between check-ins (solo.md "When it involves
the Owner"), and the merge gate already lets the root merge low-risk PRs.
What's missing is shaping the plan for that:

- The plan doesn't arrange PRs so that most of them clear the gate.
- Nothing stops an Owner-held PR from sitting at the bottom of a chain and
  holding the low-risk work stacked on it.
- What would stall a run hours in isn't front-loaded: the `Merge deploys:`
  opt-in, credentials, and registrations with outside lead time.
- The Owner is asked at every milestone boundary, whenever that lands, with
  merges and by-hand commands scattered across the walk.

Done looks like this:

- A plan can carry `Optimize: unattended`. It's opt-in, and most plans stay
  as they are.
- Under it, `personal-plan` and `personal-plan-tag-tiers` shape the PRs for
  the gate:
  - floor paths and `[study]` areas go in their own small PRs;
  - Owner-held PRs go at the top of their chains, not the bottom;
  - each PR gets a merge forecast (`root` or `Owner: <why>`) and an undo
    line;
  - a `## Sittings` section says when the Owner is needed.
- The root holds Owner items for the next planned sitting instead of asking
  at each milestone.
- At a sitting the Owner gets a walk of the decisions, then one runbook page
  (`personal-owner-runbook`) with the merges in stack order, the by-hand
  steps and the live checks.
- A new small skill, `personal-sitting`, builds the same sitting from a set
  of open PRs that no plan made. That's how the idea applies outside
  planning.

**Not planned:**

- Lowering the merge gate's bar, or any root merge outside a run. The gate,
  its floor and its "text can only say no" rule stay as they are (Q3).
- Cross-repo sittings shared by two runs. Passbroker showed the need, but
  two roots writing one sitting breaks "one writer". Each run keeps its own
  sittings and the Owner holds them back to back. Revisit when a second
  two-repo plan runs.
- Changes to `plan_state.py`. The forecast sits below the PRs table, since
  the table's columns are positional, and the parser already ignores the new
  header line and section. Revisit if a real run mis-reads a sitting.
- The root creating GitHub native stacks (Q4).

## Research

**The earlier session** (`session_01BNKwNXJ7ZwTa6ddgsMv6Vp`, the passbroker
roadmaps) worked this out by hand. These ideas come from it:

- **The sitting order:**
  1. walk the decisions;
  2. merge the high-risk PRs in merge order;
  3. do the by-hand steps from a runbook page, pasting output back;
  4. releases and applies;
  5. checks on real devices or with real credentials;
  6. start the next stretch.
- **Stretches** of unattended work between sittings.
- **Starting lead-time items** (OAuth verification, store review, provider
  apps) at the earliest sitting.
- **Floor-path PRs landing early** so later PRs clear the gate.
- **The `Merge deploys:` line is the Owner's to add.** The auto-mode
  classifier refused it when the agent tried ("an agent may not grant itself
  merges"), so it belongs in S0. That session also named the two gaps this
  plan closes: batching per milestone only, and no way to mark a step as
  the Owner's with a runbook attached.

**Prior art** supports self-merging two-way-door changes gated by tests,
and surfacing them afterwards:

- Ship/Show/Ask's "Show" (martinfowler.com/articles/ship-show-ask.html).
- Renovate and Dependabot automerge: tests are the gate, a failure goes to
  a person, nothing merges in the run that opened the PR
  (docs.renovatebot.com/key-concepts/automerge).
- ITIL standard changes: pre-approved, low-risk, rollback planned.
- Bezos's one-way and two-way doors. The failure he warns about is a
  one-way decision run through the light process.
- Anthropic's harness posts: the agent that builds is not the agent that
  judges; leave a clean, mergeable state at the end of each stretch.
- Anthropic's autonomy study: monitor and redirect rather than approve each
  action.

The current design already matches most of this. The gate is a
deterministic path floor, not the agent's own judgment; the reviewer is not
the author; and a root merge needs CI green. The findings that change this
plan:

1. **Stack position overrides tier.** A low-risk PR on an Owner-held base
   isn't self-mergeable until the base merges. prs.md already holds a
   stacked PR at `base`. The plan-time answer is to keep low-risk work off
   Owner-held chains (m1.s2).
2. **Queues decay into rubber-stamping**
   (workos.com/blog/curating-queues-beats-approving-actions). A sitting
   reports how many logged decisions the Owner overturned and the age of
   its oldest item (m3.s1). The four-layer stack cap already limits how far
   work runs ahead of a sitting.
3. **A rollback counts only if it's easy.** Google CRE's guidance is
   "reversible" only when a revert alone undoes it, so the test in m1.s3 is
   literal: revert the squash and nothing else.
4. **GitHub native stacks are no longer a preview-only, UI-only feature.**
   GitHub's docs now name REST endpoints to create, extend and dissolve
   stacks, plus a `gh stack` extension. The research agent reported GA
   (October 2026); the docs page itself doesn't say, so treat GA as
   unverified. git.md's "in preview; the Owner turns a chain into one" text
   is stale (m1.s4, Q4).
5. **Copilot's coding agent can never merge its own PR.** That's a stricter
   default than ours. Our root merges only in a repo whose Owner added
   `Merge deploys:`. Nothing changes, but the opt-in stays the Owner's.

**Skills worth borrowing from, none adopted wholesale:**

- `zskills` `/run-plan` (github.com/zeveck/zskills-dev): phased plan runs
  with a fresh-context verifier.
- `overnight-workflows` (github.com/wan-huiyan/overnight-workflows): an
  Owner-approved Phase 0, the same idea as S0, and stacking so the night
  doesn't wait on a merge.
- GitHub's `gh-stack` agent skill.

No Anthropic skill gates auto-merge. Ours stays the gate script.

## Shape

New files:

- `plugins/personal/skills/personal-plan-orchestrate/sitting.md`: the procedure for building a sitting, shared by the root and `personal-sitting` (m3.s1)
- `plugins/personal/skills/personal-sitting/SKILL.md`: the entry point for sittings outside a run (m4.s1)
- `plugins/personal/skills/personal-sitting/scripts/sitting_facts.py`: PR facts for ordering, with no verdicts (m4.s1)
- `plugins/personal/skills/personal-sitting/tests/test_sitting_facts.py` and fixtures (m4.s1)

Modified:

- `plugins/personal/skills/personal-standards/standards/solo.md`
- `plugins/personal/skills/personal-standards/standards/review.md`
- `plugins/personal/skills/personal-standards/standards/git.md`
- `plugins/personal/skills/personal-plan/SKILL.md`
- `plugins/personal/skills/personal-plan/reference.md`
- `plugins/personal/skills/personal-plan-tag-tiers/SKILL.md`
- `plugins/personal/skills/personal-plan-change/SKILL.md`
- `plugins/personal/skills/personal-plan-orchestrate/SKILL.md`
- `plugins/personal/skills/personal-plan-orchestrate/changes.md`
- `plugins/personal/skills/personal-plan-orchestrate/checkin.md`
- `plugins/personal/skills/personal-plan-orchestrate/start.md`
- `plugins/personal/skills/personal-plan-orchestrate/prs.md`
- `plugins/personal/skills/personal-plan-orchestrate/file.md`
- `plugins/personal/README.md`
- `plugins/README.md`
- `specs/README.md`
- `agents/Makefile` (guess: wiring the new tests into `make test`)

## Execution

Recommended: personal-plan-orchestrate, Opus high. One repo, 4 PRs split by merge (three root-mergeable prose PRs, then one Owner-held PR with a skill and a script), 12 steps: 1 [deep], 10 [exec], 1 [fast], no [xdeep] (rule 2).

- m3.s1 is [deep] because it is the design of the sitting procedure; the rest apply the design from the standard.

Runner-up: this session with subagents, Opus high, if Q1 lands on (b): no new skill, which leaves 3 prose PRs that could become one.

## PRs

| # | PR | Branch | Base | Steps | Tier, risk | State | Driver |
|---|---|---|---|---|---|---|---|
| 1 | - | `feature/m1-unattended-standard` | `main` | m1.s1-s4 | `[check]` | - | |
| 2 | - | `feature/m2-unattended-plan-time` | `main` | m2.s1-s3 | `[check]` | - | |
| 3 | - | `feature/m3-orchestrate-sittings` | `main` | m3.s1-s3 | `[check]` | - | |
| 4 | - | `feature/m4-sitting-skill` | `main` | m4.s1-s2 | `[check]` | - | |

Merge forecast (this repo: `Merge deploys: dev`, `Merge prose rules: yes`):

- PR 1, 2, 3: root. All Markdown under the prose carve-out, at `[check]`.
  Undo: revert the squash.
- PR 4: Owner, at S1. It adds a `SKILL.md` (frontmatter), a script, tests,
  and `agents/` test wiring. Undo: revert the squash.
- PR 4 cites PR 3's `sitting.md`, so it's cut from `main` after PR 3
  merges. The Owner-held PR sits on top of the low-risk ones, and no
  low-risk work waits on the Owner. That's m1.s2's rule, dogfooded.

## Decision log

None yet.

## Deviations

None yet.

## Check-in queue

None yet.

## Steps

### ⬜ m1 - The standard: what unattended means

solo.md, review.md and git.md define the profile, sittings and the
reversibility test. Nothing behaves differently yet.

#### ⬜ s1 - [exec] Unattended runs section in solo.md

Add a `## Unattended runs` section to
`plugins/personal/skills/personal-standards/standards/solo.md`, after "When
it involves the Owner". Keep it short; it cites rather than restates.

- **The profile.**
  - `Optimize: unattended` in a plan's header. It's opt-in per plan.
  - It's set by the Owner's words ("optimize for unattended", "run this
    overnight"), or `personal-plan` proposes it in the review and the
    Owner's yes sets it. The proposal comes only for an Orchestrate plan
    whose tag-tiers rule 2 matched on "needs unattended hours".
  - `personal-plan-change` can set or clear it mid-run.
  - Without the line, nothing changes.
- **Stretches and sittings.**
  - A stretch is unattended time between two sittings.
  - A sitting is one planned block of the Owner's attention, always in this
    order:
    0. show what merged without the Owner since the last sitting, with each
       PR's undo;
    1. walk the decisions, one-way first;
    2. merge the Owner-held PRs in merge order;
    3. do the by-hand steps from the page;
    4. releases, applies and dispatches;
    5. live checks;
    6. start the next stretch.
  - Every plan under the profile has S0 Preflight and a closing sitting.
  - A middle sitting exists only where later work can't go on without the
    Owner: a one-way action it needs, or an Owner-held base when the stack
    is already at its four-layer cap.
- **S0 Preflight** clears what would stall a stretch hours in:
  - the repo's `Merge deploys:` line, which the Owner adds (an agent may
    not grant itself merges);
  - the root's allowlist, the merge-gate command included;
  - credentials and network hosts;
  - the runner pool;
  - anything with an outside wait, started now.
- **In the run.**
  - Milestone check-ins still run their main review and write their summary
    into the file, but ask nothing. Their items wait for the next sitting.
  - A stop-the-line item that leaves nothing to start (checkin.md "When",
    "Nothing can start") pulls a sitting forward.

Checks: `make -C agents -j4 -O validate test`. The section names no tier,
rule or threshold without citing where it's defined.

#### ⬜ s2 - [exec] Shaping PRs for the gate

Add a paragraph to solo.md "PRs and merges" for plans under the profile.
The plan forecasts each PR's merge from the gate's own conditions (floor
paths, tier, risk tags, `Merge deploys:`), then arranges the PRs so as many
as possible clear:

- Floor paths and `[study]` or risk-tagged areas go in their own small PRs.
  They're never bundled with low-risk work that would otherwise clear.
- **Owner-held PRs go at the top of a chain, not the bottom.**
  - Low-risk work built on an Owner-held PR waits for the Owner however the
    stack is built.
  - So the plan first looks for a way to cut the dependency: an additive
    interface, the new path behind a flag that's off, or expand before
    contract. Only then does it stack.
- Floor-path PRs that later work needs land in the first stretch, so the
  Owner merges them at the first sitting and later PRs clear the gate.
- The forecast is the plan's; the gate decides at run time. A mismatch is a
  Deviation, not a rule change.

Checks: as s1.

#### ⬜ s3 - [exec] Reversible without a major rewrite

In `plugins/personal/skills/personal-standards/standards/review.md` "Blast
radius", define the test. The root applies it before any merge, and it can
only make the root decline, never grant a merge.

A PR is reversible when reverting its squash commit restores the prior
behavior with nothing else to do. It is not reversible when any of these
hold:

- it writes data in a shape old code can't read;
- a consumer outside the repo starts depending on it;
- a later merged PR builds on it, so reverting it drags that PR too (the
  "major rewrite");
- undoing it needs a coordinated change elsewhere.

Under the profile, every PR's forecast carries an `Undo:`. A PR whose undo
isn't a squash revert is `Owner`, whatever the gate says. Cite the test
from solo.md "PRs and merges".

Checks: as s1.

#### ⬜ s4 - [exec] Native stacks are no longer UI-only

Update the closing paragraph of
`plugins/personal/skills/personal-standards/standards/git.md` "Stacked PRs"
from what GitHub's docs say at build time:

- the REST endpoints to list, create, extend and dissolve stacks;
- the `gh stack` extension;
- the feature's status, which is GA only if the changelog says so.

Keep it the Owner's optional switch unless Q4 says otherwise. Note the
gate's consequence: merging a native-stack layer merges everything below
it, so `merge_gate.py` must never merge a layer whose base isn't the
default branch. It already refuses with `base`.

Checks: as s1. Each claim cites a GitHub docs URL.

### ⬜ m2 - Plan time

`personal-plan` writes an unattended plan: the header line, the merge
forecast and the Sittings section. Tag-tiers proposes the gate-shaped
splits.

#### ⬜ s1 - [exec] personal-plan: the profile in the skeleton and the review

Edit `plugins/personal/skills/personal-plan/SKILL.md` and `reference.md`:

- **Skeleton:**
  - the optional `Optimize: unattended` header line;
  - under it, a `Merge forecast:` list below the PRs table, one line per
    PR: `root (<why>)` or `Owner: <why>`, plus `Undo:`;
  - a `## Sittings` section: S0 Preflight, any middle sitting with its
    trigger, and the closing sitting. Each sitting gets `Trigger:`,
    `Items:` and `State: planned | due | open | done`.
- **Step 1:** propose the profile when it fits (m1.s1's rule). Never set it
  without the Owner's yes.
- **Step 5:** the review shows `N of M PRs forecast to merge by the root`,
  and the sittings, one line each.

Checks: as m1. Run `plan_state.py` on this spec and on a fixture with the
new parts: no new problems.

#### ⬜ s2 - [exec] personal-plan-tag-tiers: gate-shaped splits

Edit `plugins/personal/skills/personal-plan-tag-tiers/SKILL.md`:

- **Step 3**, under the profile, also proposes:
  - PR splits that move floor paths or `[study]` areas out of a PR that
    would otherwise clear;
  - reorders that put an Owner-held PR above the work that doesn't need it,
    not below it.
- These apply only on the Owner's yes, as splits do today.
- **Step 6:** the readout adds the root-merge forecast count.

Checks: as m1.

#### ⬜ s3 - [exec] personal-plan-change: set or clear the profile mid-run

Edit `plugins/personal/skills/personal-plan-change/SKILL.md` and
`personal-plan-orchestrate/changes.md`:

- Setting or clearing the profile on a live run is a reversible change the
  root applies.
- Clearing it makes the next milestone boundary a normal check-in, and the
  queued items go to that walk.
- Setting it writes S0 (marked `done` when nothing is outstanding) and a
  closing sitting.

Checks: as m1.

### ⬜ m3 - Run time

Under the profile, the root holds Owner items for sittings and opens each
sitting with a page.

#### ⬜ s1 - [deep] sitting.md: how the root builds a sitting

Add `plugins/personal/skills/personal-plan-orchestrate/sitting.md`, cited
from SKILL.md's Phases table. It's the procedure both the root and
`personal-sitting` follow.

- **Items.**
  - The Check-in queue, the PRs waiting on the Owner, parked steps, and the
    sitting's planned items.
  - Root merges since the last sitting, for step 0, each with its
    `carved_out` paths and undo.
- **Order.**
  - Formal stacks bottom first.
  - Informal order: `Stacked on <repo>#<n>` lines, PRs whose files overlap
    (the later one will conflict), and decision dependencies.
  - `[study]` first within a level, so the slowest review starts earliest.
  - Facts come from the file's PRs table and `gh api`. The root does the
    ordering.
- **The page.**
  - One `personal-owner-runbook` page per sitting, its phases in the
    sitting order.
  - A merge step per PR: its link, tier, why the gate held it, the fish
    `gh pr merge --squash` with the account (`GH_TOKEN`), and `after` its
    base. Stop if CI is red or `mergeable` is false.
  - A layer above a PR that was just merged stays `pending` until its
    restack lands, so the page never shows a merge that will conflict.
- **The summary** adds two lines:
  - how many logged decisions the Owner has overturned so far (a run
    overturning none across sittings is a sign of rubber-stamping, and
    goes in the summary);
  - the age of the oldest waiting item.
- **One writer.** The walk runs in the root, and the page's ticks are read
  at each wake. Only the root writes the file.

Checks: `make -C agents -j4 -O validate test`. The Owner reads it at S1.

#### ⬜ s2 - [exec] checkin.md: sittings replace asking check-ins

Edit `plugins/personal/skills/personal-plan-orchestrate/checkin.md`.

Under the profile:

- A milestone boundary runs the main review, writes the summary into the
  file, and asks nothing. The Status line reads `Owner: not needed, next
  sitting S<n> (<trigger>)`.
- A sitting is due at its trigger, at "Nothing can start", or at the run's
  end. Then the root:
  1. builds it by `sitting.md`;
  2. writes the page link into the sitting's row and the Status line
     (`Owner: needed, sitting S<n>: <d> decisions, <m> merges`);
  3. sends the summary and walks;
  4. reads the page's ticks at each wake, and restacks after each Owner
     merge.

Checks: as s1.

#### ⬜ s3 - [exec] start.md, prs.md, file.md

- `start.md`: under the profile, check that S0 is `done` before the first
  unit. If it isn't, open S0 as a sitting and start nothing that needs its
  items.
- `prs.md` "Merging": add the reversibility test (m1.s3) to the root's
  "still says no" list.
- `file.md`: document `Optimize:`, the merge forecast and `## Sittings`,
  and what each event writes into them.
- `plugins/personal/README.md`'s `personal-plan-orchestrate` section: one
  line on sittings.

Checks: as s1.

### ⬜ m4 - Sittings outside a run

`personal-sitting` builds a sitting from open PRs that no plan made.

#### ⬜ s1 - [exec] The skill and its facts script

Add `plugins/personal/skills/personal-sitting/` with `SKILL.md`,
`scripts/sitting_facts.py` and `tests/`.

- **Triggers:** "set up a sitting", "organize my open PRs for merging",
  "what order do I merge these".
- **It follows `personal-plan-orchestrate/sitting.md`**, with two
  differences:
  - its items come from open PRs in named repos, by author or by a list;
  - it writes nothing to any repo. The runbook page is its record, and the
    decisions go through `personal-walk`.
- **Nothing merges but the Owner (Q3).** A layer waiting on a restack is
  `pending` until the Owner says "fix the conflict on <repo>#<n>" (git.md
  "Who restacks").
- **The script** takes `--repo`, and either `--pr`s or `--author`. It
  prints facts only (core.md "Facts in script, judgment in agent"):
  - per PR: its base, head, changed files, CI state, `mergeable`, the
    review guide's tier and risk line, and its `Stacked on` lines;
  - the formal chains.
- Wire its tests into `agents/` `make test`.

Checks: `make -C agents -j4 -O validate test`. The script against a
fixture of two stacked PRs prints one chain.

#### ⬜ s2 - [fast] Docs map entries

Add a `## personal-sitting` section to `plugins/personal/README.md` and a
"Skills" row to `plugins/README.md`; `make test` fails until both exist.
Add a `plugins/README.md` "A day with it" line on an unattended plan with
two sittings, and a `specs/README.md` row for this spec.

Checks: `make -C agents test`.

## Sittings

- **S0 Preflight.** Trigger: before the first unit. Items: none. This repo
  already has `Merge deploys: dev` and `Merge prose rules: yes`, and the
  root's calls are on the allowlist. State: planned.
- **S1 Close.** Trigger: every step is done. Items:
  - what the root merged (PRs 1 to 3) and each PR's undo;
  - the walk of logged decisions;
  - merge PR 4;
  - read `sitting.md` (m3.s1).

  The page for this sitting is built by m3.s1's own procedure. State:
  planned.

## Open questions

- **Q1. Where does it live?**
  - (a) (Recommended) A profile in the existing skills (`personal-plan`,
    tag-tiers, orchestrate), plus one new small skill, `personal-sitting`,
    for open PRs outside any run. Shaping only makes sense inside a plan.
    "Organize my merges into a sitting" is as useful for PRs no plan made:
    several `personal-ship-it` sessions, or a codebase review's fixes.
    Cost: one more skill in the docs map.
  - (b) No new skill. The ad hoc case becomes a mode of `personal-walk` or
    `personal-owner-runbook`, which muddles both.
  - (c) A `personal-plan-unattended` wrapper skill. It duplicates
    personal-plan's steps and drifts.
- **Q2. Check-ins under the profile.**
  - (a) (Recommended) Milestone check-ins ask nothing. Items wait for the
    next planned sitting, and only "Nothing can start" pulls one forward.
  - (b) Keep asking at each milestone, with a runbook page. Fewer moving
    parts, but the Owner gets pinged whenever a boundary lands.
- **Q3. Merges outside a run.**
  - (a) (Recommended) `personal-sitting` only orders the PRs and hands over
    commands; the Owner merges every PR. The gate's authority comes from an
    approved plan, and widening it is a security boundary call.
  - (b) Let the gate run outside a run, on PRs the agent authored.
- **Q4. GitHub native stacks.**
  - (a) (Recommended) Plain base-branch chains: the page orders them and
    the root restacks. Native stacks stay the Owner's optional switch.
    Revisit once the changelog confirms GA and a run has tried the REST
    endpoints by hand.
  - (b) The root turns each formal chain into a native stack through the
    REST API, so the Owner merges a chain with one click. That changes what
    a merge does (a layer takes everything below it in), so the gate's
    `base` refusal becomes load-bearing.
