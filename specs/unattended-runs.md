# Unattended runs and Owner sittings

Status: check-in, 2026-12-10 01:50 UTC. Sitting S1: every PR merged (#226, #227, #229, #230); squash trial passed. Left: C4, then the fold and the closing PR. Owner: needed, sitting S1: 1 decision (C4).
Run branch: `run/unattended-runs`
Root: session_01BNKwNbZVtAidLzcaacRMfX https://claude.ai/code/session_01BNKwNbZVtAidLzcaacRMfX
Handle: heron
Budget: about $32 for the run (API-equivalent), raised from $20 at S1 (C5). Spent ~$25 as of the S1 merge (root $11.6, its subagents $7.3, drivers $2.5 + $2.3 + about $1.6 for PR 3).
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

- A new skill, `personal-unattended`, holds the rules: the profile, shaping
  PRs for the gate, stretches and sittings, S0 Preflight, and how a sitting
  is built and run. `personal-plan`, `personal-plan-tag-tiers` and
  `personal-plan-orchestrate` delegate to it, the way they delegate to
  `personal-walk` and `personal-owner-runbook`, and carry no copy of its
  rules.
- A plan can carry `Optimize: unattended`. It's opt-in, and most plans stay
  as they are.
- Under it, the plan shapes the PRs for the gate:
  - floor paths and `[study]` areas go in their own small PRs;
  - Owner-held PRs stay off the bottom of chains whose merged code a later
    stretch needs;
  - each PR gets a merge forecast (`root` or `Owner: <why>`) and an undo
    line;
  - each sitting is an explicit step in the milestone it closes, so the
    plan shows where the Owner comes in among the work.
- The root holds Owner items for the next planned sitting instead of asking
  at each milestone.
- At a sitting the Owner gets a walk of the decisions, then one runbook page
  (`personal-owner-runbook`) with the merges in stack order, the by-hand
  steps and the live checks.
- **Without a plan**, `personal-unattended` runs on its own for two things:
  - a sitting over open PRs no plan made ("set up a sitting for my open
    PRs");
  - a preflight before the Owner leaves work queued as separate sessions
    ("check these cards will run unattended").

  Shaping PRs and root merges stay inside a run, because outside one the
  Owner merges everything.

**Not planned:**

- Lowering the merge gate's bar, or any root merge outside a run. The gate,
  its floor and its "text can only say no" rule stay as they are (Q3).
- Cross-repo sittings shared by two runs. Passbroker showed the need, but
  two roots writing one sitting breaks "one writer". Each run keeps its own
  sittings and the Owner holds them back to back. Revisit when a second
  two-repo plan runs.
- Changes to `plan_state.py`. The forecast sits below the PRs table, since
  the table's columns are positional. The parser already ignores the new
  header line, and it already reads an untagged step (a sitting) as a step
  with no tier. m1.s2 adds a fixture to prove it. Revisit if a real run
  mis-reads a sitting.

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
   Owner-held chains (m1.s1).
2. **Queues decay into rubber-stamping**
   (workos.com/blog/curating-queues-beats-approving-actions). A sitting
   reports how many logged decisions the Owner overturned and the age of
   its oldest item (m1.s1). The four-layer stack cap already limits how far
   work runs ahead of a sitting.
3. **A rollback counts only if it's easy.** Google CRE's guidance is
   "reversible" only when a revert alone undoes it, so the test in m2.s2 is
   literal: revert the squash and nothing else.
4. **GitHub native stacks are no longer a preview-only, UI-only feature.**
   GitHub's docs now name REST endpoints to create, extend and dissolve
   stacks, plus a `gh stack` extension. The research agent reported GA
   (October 2026); the docs page itself doesn't say, so treat GA as
   unverified. git.md's "in preview; the Owner turns a chain into one" text
   is stale (m2.s3). The Owner has used native stacks, including in
   orchestrated plans, and they worked, so a stack the rules call for is
   native (Q4).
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

- `plugins/personal/skills/personal-unattended/SKILL.md`: the rules and the procedure for sittings and preflight, which the plan skills and orchestrate delegate to (m1.s1)
- `plugins/personal/skills/personal-unattended/reference.md`: the sitting page's rows, the forecast and sitting-step formats, and worked examples (m1.s1)
- `plugins/personal/skills/personal-unattended/scripts/sitting_facts.py`: PR facts for ordering, with no verdicts (m1.s2)
- `plugins/personal/skills/personal-unattended/tests/test_sitting_facts.py` and fixtures (m1.s2)
- `plugins/personal/skills/personal-plan-orchestrate/tests/` a sitting-step fixture and test (m1.s2)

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
- `plugins/personal/skills/personal-plan-orchestrate/waves.md`
- `plugins/personal/skills/personal-plan-orchestrate/prs.md`
- `plugins/personal/skills/personal-plan-orchestrate/file.md`
- `plugins/personal/skills/personal-ship-it/reference.md`
- `plugins/personal/README.md`
- `plugins/README.md`
- `specs/README.md`
- `agents/Makefile` (guess: wiring the new tests into `make test`)

## Execution

Recommended: personal-plan-orchestrate, Opus high. One repo, 4 PRs split by merge (one Owner-held PR with the new skill and its script, then three root-mergeable prose PRs that delegate to it), 14 steps: 1 [deep], 11 [exec], 1 [fast], and 1 untagged sitting, no [xdeep] (rule 2).

- m1.s1 is [deep] because it designs the rules and the sitting procedure; the rest apply that design.

Runner-up: this session with subagents, Opus high, if the three prose PRs fold into one (the merge forecast is the same for one PR or three).

Chosen: personal-plan-orchestrate, Opus high (2026-12-09)

## PRs

| # | PR | Branch | Base | Steps | Tier, risk | State | Driver |
|---|---|---|---|---|---|---|---|
| 1 | [#226](https://github.com/GaryRudolph/public/pull/226) | `feature/m1-personal-unattended` | `main` | m1.s1-s3 | `[check]` | merged, `9a10ae5`, taken in by #227's squash merge in native stack 228 | session_01BNKwNbNnxVMGKsuYxGXf72 |
| 2 | [#230](https://github.com/GaryRudolph/public/pull/230) | `feature/m2-unattended-standards` | `main` | m2.s1-s4 | `[check]` | merged, `0e1a3ab`, by the Owner at S1 (C6) | session_01BNKwNXeApeAHsNzrqUgUjW |
| 3 | [#229](https://github.com/GaryRudolph/public/pull/229) | `feature/m3-unattended-plan-time` | `main` | m3.s1-s3 | `[check]` | merged by root, `506ab31`, carved out: plugins/personal/README.md, personal-plan-change/SKILL.md, personal-plan-orchestrate/changes.md, personal-plan-tag-tiers/SKILL.md, personal-plan/SKILL.md, personal-plan/reference.md | session_01BNKwNXjLcyt6sfwWdUKSLJ |
| 4 | [#227](https://github.com/GaryRudolph/public/pull/227) | `feature/m4-unattended-run-time` | `feature/m1-personal-unattended` (native stack) | m4.s1-s4 | `[check]` | merged, `58a6884`, by the root on the Owner's order (C3), squash through `merge-async` | session_01BNKwNboYEzGTuusHautJUP |

Merge forecast (this repo: `Merge deploys: dev`, `Merge prose rules: yes`):

- PR 1: Owner, at S1. It adds a new `SKILL.md` (its frontmatter is on the
  floor), a script, tests for it and for `plan_state.py` and `merge_gate.py`,
  and `agents/` test wiring. Undo: revert the
  squash.
- PRs 2, 3: root, once PR 1 has merged and each has restacked. Each is a
  two-layer plain chain on PR 1, stacked because it links to the new skill
  (git.md condition 1).
- PR 4: Owner, at S1, as the squash trial. It's a native stack on PR 1,
  and merging it takes PR 1 in with it (m4.s5). If the trial fails, it
  becomes a plain chain and the root merges it. They're
  all Markdown under the prose carve-out, at `[check]`. Undo: revert the
  squash.
- **Why the Owner-held PR is at the bottom here.** PRs 2 to 4 link to the
  new skill, so they can't build without it. Nothing in this run needs
  their merged code before S1, so holding them until the Owner merges PR 1
  at S1 costs no stretch. That's m1.s1's refined rule: an Owner-held base
  only costs something when a later stretch needs the merged code (a dev
  deploy for a live check, another repo, a dependent run).

## Decision log

- **D1, reversible: on its own, the walk's place and the runbook's no-Artifact fallback live in an uncommitted `.scratch/` file.** Keeps "writes nothing to any repo" true. Undo: edit personal-unattended SKILL.md "On its own". PR 1.
- **D2, reversible: a `merge` item isn't asked in the walk; its merge step on the page is the question and the Owner's tick, checked on GitHub, the answer.** Undo: edit SKILL.md "Building a sitting". PR 1.
- **D3, reversible: each Owner-held PR gets a review step before its merge step; a root-mergeable layer a native merge takes in is ticked by the agent once its driver reports merge-ready.** Undo: edit reference.md "The sitting page". PR 1.
- **D4, reversible: a sitting stopped early is `done` and its leftovers go to the next sitting; the closing sitting stays `running` instead.** Undo: edit SKILL.md "Sitting steps". PR 1.
- **D5, reversible: the rubber-stamp warning shows from the second sitting on while the overturned count is zero; overturned means a `reversible` entry whose walk answer wasn't the root's call.** Undo: edit reference.md "The summary". PR 1.
- **D6, reversible: a native-stack merge step carries no command unless GitHub's docs say how a command-line merge treats a stack layer.** Undo: edit reference.md "The sitting page". PR 1.
- **D7, reversible: `merge_gate.py --merge` squash-merges a native-stack PR through `PUT .../merge-async` (`merge_action=direct_merge`, polled, only `merged` with a sha counts) and reads the stacks endpoint on every merge; the result's sha is read from `details.sha`, unconfirmed until S1's trial.** The spec asked for it if the docs required it; they do. Undo: revert `1b87647`. PR 1.
- **D8, reversible: scripts.md "The merge gate" gained a paragraph on the async merge, outside m1.s2's listed files, because the docs map requires it when `--merge` changes.** Undo: drop the paragraph. PR 1.
- **D9, reversible: m2, m3 and m4 build in subagents on PR 1's built head while its driver opens it, instead of waiting for the driver's `built` report.** The steps were verified locally (`validate test` green); the rework risk is agent time only. Their branches are pushed only after PR 1's CI is green. The time stamps on this run's first two Status lines (21:40, 22:05) were guessed ahead of the clock; the real start was about 21:22. Undo: none needed.
- **D10, reversible: "writes the summary into the file" at a profile boundary means each item where it already lives (PR rows, queue, Deviations, Budget spend) plus the Status line; no message is sent.** Undo: edit checkin.md "Under the unattended profile". PR 4.
- **D11, reversible: "Nothing can start" pulls forward the next sitting that isn't `done`.** Undo: edit that bullet. PR 4.
- **D12, reversible: a sitting that comes due runs the main review first when checkin.md "The main review" calls for one.** Undo: edit checkin.md. PR 4.
- **D13, reversible: dissolving a native stack is logged as a Deviation.** Undo: change prs.md "Stacks" item 11. PR 4.
- **D14, reversible: a native stack shows in a PR row's note as `native stack <n>`; file.md's four event rows beyond the spec's list are the worker's wording.** Undo: edit file.md. PR 4.
- **D15, reversible: personal-plan proposes the profile in step 5's review, since rule 2's match is known only after step 3.** Undo: move the sentence to step 1. PR 3.
- **D16, reversible: clearing the profile drops sitting steps not yet started and sends their `Items:` to the next walk; a sitting whose page is open finishes first.** Undo: edit changes.md "The unattended profile". PR 3.
- **D17, reversible: setting the profile on a live run writes S0 in the running milestone with `Trigger:` the next wake, re-splits no built PR and writes no forecast.** Undo: edit the Setting bullet. PR 3.
- **D18, reversible: plan-change's `Class:` gains `the unattended profile, set | cleared`, handled in its own changes.md section rather than as a fifth class.** Undo: remove both. PR 3.
- **D19, reversible: standards/README.md's Git Workflow and Solo lines updated for native stacks and the reversibility test, since the docs map requires it where a README quotes a changed rule.** Undo: revert those two lines. PR 2.
- **D20, reversible: git.md reads GitHub's "history the same as merging each pull request individually, starting from the bottom" as one squash commit per PR, with no "trial pending" note; S1's trial checks it.** Undo: edit git.md's squash bullet. PR 2.
- **D21, reversible: this run applies its own profile ahead of its merge, as the plan's S1 intends: the m1 to m4 boundaries ask nothing, their items wait for S1, and S1 comes due once PRs 1 and 4 report merge-ready (every other step is already built).** No main review at those boundaries: nothing has merged to `main`. Undo: hold a check-in at the next wake instead.
- **D22, reversible: from PR 3's review, setting the profile on a live run also writes the merge forecast for unmerged PRs, and clearing it deletes every unstarted sitting step, the closing one included.** Undo: drop the clause in changes.md "The unattended profile". PR 3.
- **D23, one-way (Owner, 2026-12-10): merge #227 with squash, taking #226 in.** The answer to C3, "merge". The root made it through `PUT .../pulls/227/merge-async` (squash, `direct_merge`, the PR's title and description), polled to `merged`; the result's `details.sha` was the merge commit, which confirms D7.
- **D24, one-way (Owner, 2026-12-10): the run's budget is about $32.** The answer to C5, "a".
- **D25, reversible: C2's answer becomes m2.s4 in PR 2, built by PR 2's driver: prs.md "Stacks" item 4's merge-ready sync holds for native stacks, citing S1.** One sentence, and PR 2 already carries the native-stack standards. Undo: drop the commit. PR 2.

## Deviations

1. **env: no `personal:plan-worker` agent type.** Plan: workers run as the plugin's `plan-worker`, under its worker guard. Reality: this cloud session has no personal plugin loaded, so neither that agent type nor the plugin's hooks (worker guard, card guard, merge_allow) exist here. Did: workers run as `general-purpose` with the brief's limits as the only fence; the root checks each unit's commits and pushes itself.
2. **GitHub native stacks are GA.** Plan: Research finding 4 treated GA as unverified. Reality: GitHub's changelog (https://github.blog/changelog/2026-10-06-stacked-pull-requests-generally-available/) announces GA on github.com on 2026-10-06; git.md says so. Did: nothing else changes.
3. **Two follow-ups dropped.** The m2 worker suggested prs.md cite git.md's native-stack bullets instead of naming the endpoints, and noted personal-unattended's shaping rule 2 restates the reversibility test. Dropped: the endpoints are one line in prs.md, and m1.s1 asked for the restatement so the skill stands alone.
4. **PR 2 waits for a driver slot.** Plan: four drivers. Reality: three live is the cap (waves.md "Runner pools"), and drivers 1, 3 and 4 hold their PRs until merge. Did: PR 2 stays built and unopened until a driver ends, at latest after S1 merges PRs 1 and 4; its root merge comes after that.
5. **Spend past the budget before C5 was answered.** Plan: about $20. Reality: about $25 by the S1 merge (root $11.6, its subagents $7.3, drivers $2.5 + $2.3 + about $1.6 so far for PR 3); the root's own context cost about twice what was planned. The root also started PR 2's driver right after the merge, before C5 had an answer. Did: C5 restated with the real figure; PR 2's driver can be stopped if the Owner picks (b).
6. **The forecast missed PR 2's floor path.** Plan: PR 2 root-merged under the prose carve-out. Reality: the gate holds `standards/review.md`, which matches its `REVIEW.md` agent-rules pattern at any depth and stays on the floor. Did: PR 2 is a `merge` item for the Owner at S1 (C6, page steps M4 and M5). A forecast that says root for a PR touching `review.md` is wrong; personal-unattended's shaping rules could name it.

## Check-in queue

### C6 Merge PR 2 (#230)
Kind: merge
Rec: (a) review and merge it at S1 (page M4, M5), or say merge and the root makes it (b) hold it for a later sitting
Outcome: decided: merge
Note: the Owner merged it on GitHub, 2026-12-10 01:48 UTC, as `0e1a3ab`. Held for `standards/review.md` (Deviation 6). Undo: revert the squash.

### C5 Budget: about $25 spent against $20, with PRs 2 and 3 to merge
Kind: decision
Rec: (a) raise the budget to $32 to finish: PR 2's driver, PR 3's restack, the two root merges and the closing PR, about $5 to $7 more (b) stop here: the root archives PR 2's driver, leaves #229 and PR 2 open for the Owner, and opens the closing PR
Outcome: decided: (a) raise to $32
Note: "a" (Owner, 2026-12-10).

### C3 Merge PR 1 (#226), and with it the squash trial on PR 4 (#227)
Kind: merge
Rec: (a) at S1, review #226 and #227, then merge #227 with squash, which takes #226 in (native stack 228); the root checks `main` shows two squash commits (b) merge #226 alone first, then #227
Outcome: decided: merge
Note: "merge" (Owner, 2026-12-10 00:44 UTC). The gate holds #226 for its floor paths (new SKILL.md frontmatter, scripts, tests, agents/ wiring). Undo: revert the squash.

### C1 Confirm the workers' calls (D1 to D8, D10 to D20, D22)
Kind: decision
Rec: (a) keep all eight as built (b) name the ones to change
Outcome: decided: (a) keep all as built
Note: "a" (Owner, 2026-12-10). D1 to D8, D10 to D20 and D22 confirmed.

### C2 What a native stack does at a lower layer's merge-ready sync
Kind: finding
Rec: (a) decide after S1's squash trial: if GitHub rebases layers on a lower push too, prs.md "Stacks" item 4's merge-in applies to plain chains only (b) settle it now as plain-only
Outcome: decided: (a) keep item 4 for native stacks, citing S1
Note: "a" (Owner, 2026-12-10). prs.md item 4 tells an upper driver to merge the lower branch in when the lower reports merge-ready; in a native stack that may fight GitHub's own rebase. Neither the spec nor git.md says. Found by the m4 worker.

### C4 Should the gate fall back to a plain merge when the stacks endpoint refuses?
Kind: finding
Rec: (a) keep failing closed: a 403 or 422 from the stacks lookup merges nothing (D7), revisit if a repo hits it (b) treat 403/422 as no readable stack and try the plain merge, which GitHub refuses for a stacked PR anyway
Outcome: pending
Note: from PR 1's review, declined there as a gate-safety call for the Owner. The endpoint answers 200 on this repo.

## Steps

### ⬜ m1 - personal-unattended

The skill that holds the rules, builds sittings and runs preflight, inside a
run or on its own.

#### ✅ s1 - [deep] The rules and the sitting procedure (done)
State: done `30ddc50`, PR 1. SKILL.md and reference.md: profile, shaping rules 1-6, sitting order 0-6, sitting steps, preflight, building a sitting, the two modes; the root added the `unknown` stack rule.

Add `plugins/personal/skills/personal-unattended/SKILL.md` and
`reference.md`. Follow `plugins/maintaining.md` for a new skill and the
shape of `personal-walk` and `personal-owner-runbook`: callers name the
skill and its sections, and the skill holds the rules once.

- **Description and triggers.**
  - Triggers: "optimize for unattended", "set up a sitting", "organize my
    open PRs for merging", "check these will run unattended".
  - It must not fire on core.md's "run unattended", which only means "don't
    pause between steps" on a single task. The description says so.
- **The profile.**
  - `Optimize: unattended` in a plan's header. It's opt-in per plan.
  - It's set by the Owner's words, or `personal-plan` proposes it in the
    review and the Owner's yes sets it. The proposal comes only for an
    Orchestrate plan whose tag-tiers rule 2 matched on "needs unattended
    hours".
  - Without the line, nothing changes.
- **Shaping PRs for the gate.**
  - Forecast each PR's merge from the gate's own conditions (floor paths,
    tier, risk tags, `Merge deploys:`), with an `Undo:` line.
  - Floor paths and `[study]` or risk-tagged areas go in their own small
    PRs.
  - Floor-path PRs that later work needs land in the first stretch.
  - An Owner-held base costs something only when a later stretch needs its
    merged code. When one does, first look for a way to cut the dependency
    (an additive interface, a flag that's off, expand before contract), then
    move the Owner-held PR to the top of its chain, and stack only as a last
    resort.
  - A PR whose undo isn't a squash revert (review.md, m2.s2) is `Owner`.
  - The forecast is the plan's; the gate decides. A mismatch is a
    Deviation, not a rule change.
- **Stretches and sittings.**
  - A sitting always runs in this order:
    0. show what merged without the Owner since the last sitting, with each
       PR's undo;
    1. walk the decisions, one-way first;
    2. merge the Owner-held PRs in merge order;
    3. do the by-hand steps from the page;
    4. releases, applies and dispatches;
    5. live checks;
    6. start the next stretch.
  - Every plan under the profile has a closing sitting. It has S0
    Preflight only when planning finds something outstanding (below). A
    middle sitting exists only where later work can't go on without the
    Owner: a one-way action it needs, or a stack already at four layers on
    an Owner-held base.
- **A sitting is a step.**
  - It's an untagged step (plan-tagging.md: an Owner step gets no tag; it's
    a gate, not work), titled `Sitting S<n>: <name>`.
  - It goes at the end of the milestone whose work it collects. A closing
    sitting is the last step of the last milestone, and S0 is the first
    step of the first.
  - Its body holds `Trigger:` (when it comes due), `Items:` (what's planned
    for it) and `Unblocks:` (the steps or milestones that wait on it).
    Everything not listed keeps running.
  - The root never dispatches it. Its state goes `todo`, then `running`
    while its page is open, then `done` with the run-branch commit that
    recorded its outcome. The State line names PRs as `#<n>` links, never
    `PR <n>`, which `plan_state.py` reads as a PR row.
  - There's no separate `## Sittings` section: the steps are the one
    record.
- **Preflight** clears what would stall a stretch hours in. At plan time,
  check each item; only what's still outstanding becomes S0's items. With
  nothing outstanding, there's no S0 step. It covers:
  - the repo's `Merge deploys:` line, which the Owner adds (an agent may
    not grant itself merges);
  - the allowlist, the merge-gate command included;
  - credentials and network hosts;
  - the runner pool;
  - anything with an outside wait, started now.
- **Building a sitting.**
  - **Items:** the Check-in queue, the PRs waiting on the Owner, parked
    steps, the sitting's planned items, and the root merges since the last
    sitting (with their `carved_out` paths).
  - **Order:**
    - formal stacks bottom first;
    - informal order: `Stacked on` lines, PRs whose files overlap, and
      decision dependencies;
    - `[study]` first within a level.
    - Facts come from the file's PRs table or `sitting_facts.py`. The
      agent does the ordering.
  - **The page:** one `personal-owner-runbook` page per sitting, its phases
    in the sitting order.
    - A merge step per PR: its link, tier, why the gate held it, the fish
      `gh pr merge --squash` with `GH_TOKEN` for the account, and `after`
      its base. Stop if CI is red or `mergeable` is false.
    - A native stack (Q4) gets one merge step per run of layers the Owner
      merges together. Merging a layer takes in everything below it, so the
      step names every PR it includes, and `after` covers each one's
      review.
    - In a plain chain, a layer above a just-merged PR stays `pending`
      until its restack lands. A native stack rebases on GitHub, so there's
      nothing to wait for.
  - **The summary** adds how many logged decisions the Owner has overturned
    so far and the age of the oldest waiting item. A run that overturns
    none across sittings is a sign of rubber-stamping.
- **Two modes.**
  - **In a run**, the root calls it. The skill returns rows and the page,
    the walk runs in the root, and only the root writes the file.
  - **On its own**, it covers open PRs by repo, author or list, and
    preflight for sessions about to be queued. It writes nothing to any
    repo; the page is the record. Nothing merges but the Owner (Q3). A
    layer waiting on a restack stays `pending` until the Owner says "fix
    the conflict on <repo>#<n>".

Checks: `make -C agents -j4 -O validate test`. The Owner reads the skill at
S1.

#### ✅ s2 - [exec] The facts script (done)
State: done `526256e`, PR 1. sitting_facts.py with tests (`make -C agents test-unattended`); plan_state needed no fix; merge_gate refuses a native layer with `base` and squash-merges a native bottom layer through the async merge API.

Add `plugins/personal/skills/personal-unattended/scripts/sitting_facts.py`
and `tests/`.

- It takes `--repo`, and either `--pr`s or `--author`.
- It prints facts only (core.md "Facts in script, judgment in agent"):
  - per PR: its base, head, changed files, CI state, `mergeable`, the
    review guide's tier and risk line, its `Stacked on` lines, and the
    native stack it belongs to, if any, from the REST stacks endpoint;
  - the formal chains, marked native or plain.
- Wire its tests into `agents/` `make test`.

- Add a `plan_state.py` fixture and test in
  `personal-plan-orchestrate/tests/`: a plan with an untagged sitting step,
  `running` and `done`, parses with no problems. If it doesn't, the smallest
  fix to `plan_state.py` goes in this step.
- Add a `merge_gate.py` test in the same folder: a PR in a native stack
  whose base isn't the default branch refuses with `base`. With native
  stacks, merging a layer merges everything below it, so this refusal is
  what keeps a root merge to one PR. If the refusal doesn't hold, the fix
  goes in this step.
- GitHub's docs say a PR in a stack merges through the asynchronous merge
  API. Check how `merge_gate.py --merge` merges the bottom layer of a native
  stack. If it needs that API, add it, still squash only, with a test.

Checks: `make -C agents -j4 -O validate test`. The script against a
fixture of two stacked PRs prints one chain.

#### ✅ s3 - [fast] Docs map entries (done)
State: done `2e5a9c3`, PR 1. Built by the root. personal/README.md section, plugins/README.md Planning row, specs/README.md row.

Add a `## personal-unattended` section to `plugins/personal/README.md` and
a "Skills" row to `plugins/README.md`; `make test` fails until both exist.
Add a `specs/README.md` row for this spec.

Checks: `make -C agents test`.

### ⬜ m2 - The standards point to it

solo.md, review.md and git.md carry what every run needs and point to the
skill for the rest.

#### ✅ s1 - [exec] solo.md: a short Unattended runs section (done)
State: done `0557325`, PR 2. `## Unattended runs` after "When it involves the Owner", and a pointer in "PRs and merges".

Add a short `## Unattended runs` section to
`plugins/personal/skills/personal-standards/standards/solo.md`, after "When
it involves the Owner", the way "The walk" points to `personal-walk`:

- what the profile changes in a run: milestone check-ins ask nothing, and
  their items wait for the next sitting (Q2);
- that `personal-unattended` holds the rules.

Add a line to "PRs and merges" pointing to the skill's shaping rules.

Checks: `make -C agents -j4 -O validate test`.

#### ✅ s2 - [exec] review.md: reversible without a major rewrite (done)
State: done `9ed2509`, PR 2. The four-condition reversibility test in "Blast radius"; it only makes the root decline.

In `plugins/personal/skills/personal-standards/standards/review.md` "Blast
radius", define the test. It applies to every root merge, not only under
the profile, and it can only make the root decline, never grant a merge.

A PR is reversible when reverting its squash commit restores the prior
behavior with nothing else to do. It is not reversible when any of these
hold:

- it writes data in a shape old code can't read;
- a consumer outside the repo starts depending on it;
- a later merged PR builds on it, so reverting it drags that PR too;
- undoing it needs a coordinated change elsewhere.

Checks: as s1.

#### ✅ s3 - [exec] git.md: native stacks when a stack is needed (done)
State: done `92cc93b`, PR 2. "Native stacks" closing paragraph citing docs and the 2026-10-06 GA changelog; ship-it reference.md "Restacking" matched.

Rewrite the closing paragraph of
`plugins/personal/skills/personal-standards/standards/git.md` "Stacked PRs"
from GitHub's docs at build time (Q4):

- Whether to stack doesn't change. Stack only when the four conditions
  above hold: the code depends on the lower PR, its shape is settled,
  waiting costs something, and the stack fits in at most four layers.
- Squash-and-merge stays the only merge method, native or plain. GitHub
  documents squash for stacks, and says the history matches merging each
  PR on its own from the bottom up: one squash commit per PR.
- When they do hold, the stack is a GitHub native stack wherever the repo
  allows one. The agent that stacks a PR creates or extends the native
  stack through the REST endpoints (`gh api`, which works on cloud runners;
  the `gh stack` extension on a workstation). The four-layer limit counts
  native layers the same way.
- A plain base-branch chain is the fallback: a repo or host without native
  stacks, an API refusal, or S1's trial failing (m4.s5).
- GitHub rebases the layers above a merge itself, so `restack.py` is for
  plain chains only. Fetch before pushing to any branch in a native stack.
- Merging a layer merges everything below it. Nobody merges a layer whose
  lower layers haven't been reviewed at their tier, and the gate never
  merges a layer whose base isn't the default branch (it refuses with
  `base`).
- State the feature's status as GitHub's changelog does; GA only if it
  says so.
- Update `personal-ship-it` reference.md's native-stack paragraph to
  match.

Checks: as s1. Each claim about GitHub cites a docs URL.

#### ✅ s4 - [exec] prs.md: the merge-ready sync holds for native stacks (done)
State: done `543612c`, PR 2. One sentence on item 4, citing S1's trial.

Added at S1 from C2 (D25). In `plugins/personal/skills/personal-plan-orchestrate/prs.md` "Stacks", say item 4's merge-ready sync applies to native stacks too, citing the S1 trial: #227's driver merged #226's new head in, and native stack 228 still squash-merged as two commits.

Checks: `make -C agents -j4 -O validate test`.

### ⬜ m3 - Plan time delegates

#### ✅ s1 - [exec] personal-plan (done)
State: done `9a660df`, PR 3. Step 1 proposes the profile (in step 5's review), steps 2 and 5 cite the skill's shaping rules, the skeleton gains the new parts, the review shows the forecast count.

Edit `plugins/personal/skills/personal-plan/SKILL.md` and `reference.md`:

- Step 1 proposes the profile when `personal-unattended` says it fits, and
  never sets it without the Owner's yes.
- Under the profile, steps 2 and 5 follow the skill's shaping rules. The
  skeleton gets the `Optimize:` line, the `Merge forecast:` list and the
  sitting steps, in the formats the skill's reference.md gives.
- Step 5's review shows `N of M PRs forecast to merge by the root`, and the
  sittings, one line each.

Checks: `make -C agents -j4 -O validate test`. `plan_state.py` reports no
new problems on this spec or on a fixture with the new parts.

#### ✅ s2 - [exec] personal-plan-tag-tiers (done)
State: done `9cc7104`, PR 3. Step 3 proposes shaping splits on the Owner's yes; step 6 adds the forecast count; a sitting takes no tag.

Edit `plugins/personal/skills/personal-plan-tag-tiers/SKILL.md`:

- Under the profile, step 3 also proposes the splits and reorders that
  `personal-unattended`'s shaping rules call for. They apply only on the
  Owner's yes, as splits do today.
- Step 6's readout adds the root-merge forecast count.

Checks: as s1.

#### ✅ s3 - [exec] personal-plan-change (done)
State: done `92db6b3`, PR 3. changes.md "The unattended profile": set or clear is reversible and applied; README sentences for the three skills.

Edit `plugins/personal/skills/personal-plan-change/SKILL.md` and
`personal-plan-orchestrate/changes.md`:

- Setting or clearing the profile on a live run is a reversible change the
  root applies.
- Clearing it sends the queued items to the next check-in's walk.
- Setting it writes S0 and a closing sitting.

Checks: as s1.

### ⬜ m4 - Run time delegates

#### ✅ s1 - [exec] checkin.md (done)
State: done `b4f1054`, PR 4. "Under the unattended profile": boundaries ask nothing, a sitting comes due and the root's four steps.

Edit `plugins/personal/skills/personal-plan-orchestrate/checkin.md`.

Under the profile:

- A milestone boundary runs the main review, writes the summary into the
  file, and asks nothing. The Status line reads `Owner: not needed, next
  sitting S<n> (<trigger>)`.
- A sitting is due at its trigger, at "Nothing can start", or at the run's
  end. Then the root:
  1. builds it with `personal-unattended`;
  2. writes the page link into the sitting's row and the Status line
     (`Owner: needed, sitting S<n>: <d> decisions, <m> merges`);
  3. sends the summary and walks;
  4. reads the page's ticks at each wake, and restacks after each Owner
     merge.

Checks: `make -C agents -j4 -O validate test`.

#### ✅ s2 - [exec] start.md, waves.md and prs.md (done)
State: done `e9656e5`, PR 4. start.md step 8 opens S0 first; waves.md never dispatches an untagged step; prs.md adds the reversibility test to the no-list.

- `start.md`: under the profile, when the plan has an S0 step that isn't
  `done`, open it as a sitting first and start nothing it `Unblocks:`.
- `waves.md`: an untagged step is never dispatched. A `Sitting` step comes
  due as `checkin.md` says, and the steps it `Unblocks:` wait on it.
- `prs.md` "Merging": add review.md's reversibility test (m2.s2) to the
  root's "still says no" list.

Checks: as s1.

#### ✅ s3 - [exec] prs.md: native stacks (done)
State: done `3906cb5`, PR 4. prs.md "Stacks" items 9 to 11: create or extend, no restack message, unstack logged.

Edit `plugins/personal/skills/personal-plan-orchestrate/prs.md` "Stacks"
to match git.md (m2.s3):

- The root still stacks only where solo.md "PRs and merges" and git.md's
  conditions call for it, with at most four layers. Every merge is a
  squash. Then:
  - it creates the native stack, or extends the one its base is in;
  - it records the stack in the PR rows' notes;
  - it logs a Deviation when it falls back to a plain chain.
- After a base merges, GitHub rebases the layers. The root sends the
  driver no restack message for a native stack. It checks the rebase
  landed, then runs the gate on the new bottom layer.
- A rebase GitHub can't finish (a real conflict) goes to the layer's
  driver like any conflict (`prs.md` "Conflicts").
- Dissolving a stack (the walk changed a base, a layer dropped) goes
  through the REST endpoint and is logged.

Checks: `make -C agents -j4 -O validate test`.

#### ✅ s4 - [exec] file.md, the Phases table, the README (done)
State: done `d122604`, PR 4. file.md documents `Optimize:`, the forecast and sitting steps with five event rows; a Phases row; one README sentence.

- `file.md`: document `Optimize:`, the merge forecast and sitting steps,
  and what each event writes into them.
- `SKILL.md`'s Phases table: a row for a sitting, pointing to
  `personal-unattended`.
- `plugins/personal/README.md`'s `personal-plan-orchestrate` section: one
  line on sittings.

Checks: as s1.

#### ⬜ s5 - Sitting S1: Close
State: running root, since 22:05 UTC. Page https://claude.ai/artifact/T4gTZusC2N2Un2mLhLmeuZ, built by hand from m1.s1's rules. Squash trial passed: [#226](https://github.com/GaryRudolph/public/pull/226) then [#227](https://github.com/GaryRudolph/public/pull/227) landed as `9a10ae5` and `58a6884`, each its own squash commit with its title and description. Left: the walk (C1, C2, C4, C5), then the root merges #229 and PR 2.

Trigger: every other step is done. Unblocks: nothing; it ends the run.

Items:

- the walk of logged decisions;
- merge PR 1;
- read `personal-unattended`'s SKILL.md;
- **the squash trial for native stacks.** PR 4 is a native stack on PR 1.
  The Owner reviews both and merges PR 4 with squash, which takes PR 1 in
  with it. The root then checks `main`:
  - it should show two squash commits, PR 1's then PR 4's, each with its
    PR's title and description;
  - PRs 2 and 3, plain chains on PR 1, should retarget to `main`.

  If it shows anything else (one combined commit, a merge commit, a lost
  description), the root reworks PRs 2 and 4 to plain chains only, logs it
  as a Deviation, and leaves native stacks the Owner's optional switch.
  PRs 2 and 4 haven't merged yet, so this costs a revision, not a revert;
- the root then restacks PRs 2 and 3 and merges them.

The run can't use the new skill for this sitting, because it isn't on
`main` yet. The root builds the page by hand from m1.s1's rules and records
whatever the skill got wrong as a step.

There's no S0: this repo already has `Merge deploys: dev` and `Merge prose
rules: yes`, and the root's calls are on the allowlist.

## Open questions

- **Q1. Where does it live?** Answered: (a), with the rules in a skill of
  their own, 2026-12-09. A new `personal-unattended` skill holds the rules
  and builds sittings. The plan skills and orchestrate delegate to it, as
  they do to `personal-walk` and `personal-owner-runbook`. It also runs on
  its own, for sittings over open PRs and preflight before queued sessions.
  This replaces the earlier draft's `sitting.md` and `personal-sitting`.
- **Q2. Check-ins under the profile.** Answered: (a), 2026-12-09.
  Milestone check-ins ask nothing. Items wait for the next planned sitting,
  and only "Nothing can start" pulls one forward. Also asked: each sitting
  shows in the plan as an explicit step. It's an untagged step at the end
  of the milestone it closes, with `Trigger:`, `Items:` and `Unblocks:`, and
  it replaces the `## Sittings` section (m1.s1, m3.s1, m4.s2).
- **Q3. Merges outside a run.** Answered: (a), 2026-12-09. On its own,
  `personal-unattended` only orders the PRs and hands over commands; the
  Owner merges every PR. The gate's authority comes from an approved plan.
- **Q4. GitHub native stacks.** Answered: (b), 2026-12-09, with two
  limits. The Owner has used native stacks, including in orchestrated
  plans, and they work. When to stack doesn't change: only when git.md's
  conditions call for it, with at most four layers. When they do, the stack
  is native wherever the repo allows one, with a plain chain as the
  fallback. GitHub rebases the layers. The gate's `base` refusal is what
  keeps a root merge to one PR, so PR 1 tests it (m1.s2, m2.s3, m4.s3).
  Squash merge must keep working, one squash commit per PR. GitHub
  documents squash for stacks, but not whether a one-click merge of several
  layers lands one squash commit per PR, so S1 tries it on PR 4 before the
  rules merge (m4.s5).
