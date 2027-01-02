# Versioning adoption

Status: check-in, 2027-01-02 07:53 UTC. Check-in 1 covers m1 and m2: PRs 1, 2 and 3 merged, PR 4 (build, release and promote) in its review round and restacking onto `main`. Next: the walk, then PR 5. Owner: needed, 1 item to walk.
Run branch: `claude/kestrel/plan`
Root: session_01BNKwNZV1xb7utWLMtPKJxU https://claude.ai/code/session_01BNKwNZV1xb7utWLMtPKJxU
Handle: kestrel
Budget: about $50 for the run (API-equivalent). Spent ~$29 as of check-in 1 (root $5; children $24: PR 1 $8.60, PR 2 $2.30, PR 3 $13.50; PR 4 still running, not counted).

## Goal

Put the versioning and release flow the Owner walked on 2027-01-01 into
force in this repo: the standards say it, `personal-release` does it, and a
repo can adopt it by copying templates. Done means an agent that loads the
standards cuts a candidate or a release, promotes it through `test`, `staging`,
`beta` and `prod`, and opens and closes a release branch the way
[versioning-standard.md](versioning-standard.md) describes, with the cut
logic tested against the five worked flows. The reasons are in
[versioning-tradeoffs.md](versioning-tradeoffs.md).

Applying it to other repos (ghx, triage, passbroker, the nowline pair,
deskhound, agent-images) is not in this plan. It follows as one handoff per
repo or group of repos, written after this plan is approved, and m6 builds
what those handoffs cite.

## End state

Known: partial
Where this goes: every lolay repo on the same four workflows and one cut script, adopted repo by repo from the handoffs that follow this plan.
Reuse goals: the templates and the migration guide are copied by each adopting repo; the scenario file is the tooling's test fixture and the source of the standard's pictures.
Built for it now (under ~10% extra): a migration guide per starting point (m6.s2), so a handoff is a pointer and a repo's facts; the scenario file read by both the generator and the tests (m2.s1).
Deferred, with trigger: a long-lived release branch for an old major, when a product has to support two at once; store submission automation beyond "submit the Prod upload", when the first app adopts this; signing, SBOM and attestation, at a product's launch.

## Shape

Creates:
- `plugins/personal/skills/personal-standards/standards/versioning-platforms.md` — per-platform surfaces, app flavors, grammars and model assets, split out so the core file is one readable load
- `plugins/personal/skills/personal-standards/standards/versioning-flows.md` — the five worked flows with their pictures and tables
- `plugins/personal/skills/personal-standards/standards/versioning-flows/flows.json` — the scenarios, moved from `specs/versioning-flows/`
- `plugins/personal/skills/personal-standards/standards/versioning-flows/flow-1.svg` to `flow-5.svg` — the generated pictures, moved with it
- `plugins/personal/skills/personal-release/scripts/flows.py` — the picture generator, moved from `specs/versioning-flows/generate.py`; a script belongs with the skill, not in the standards folder
- `plugins/personal/skills/personal-release/design.md` — m2.s1's design note: how the tooling reads state, and the module layout
- `plugins/personal/skills/personal-release/templates/build_info.py` — the one place a build's label, SHA, dirty flag and build code are computed
- `plugins/personal/skills/personal-release/templates/cut.py` — the cut; replaces `bump_version.py`, which can't express candidates, `at` or several components
- `plugins/personal/skills/personal-release/templates/promote.py` — resolves `latest`, brings earlier stages along, moves pointers forward only
- `plugins/personal/skills/personal-release/templates/branch.py` — opens and closes a release branch, with its checks
- `plugins/personal/skills/personal-release/templates/github.py` — the GitHub reads and writes the three scripts share, so tests can fake them
- `plugins/personal/skills/personal-release/templates/build.yml`, `dev.yml`, `cut.yml`, `promote.yml`, `branch.yml` — the workflow templates; `release.yml` exists and is rewritten
- `plugins/personal/skills/personal-release/templates/changelog-index.md` — the root `CHANGELOG.md` index for a repo with several components
- `plugins/personal/skills/personal-release/tests/test_flows.py` — asserts the cut logic against `flows.json`
- `plugins/personal/skills/personal-release/migrate.md` — how a repo moves from each starting point; what the per-repo handoffs cite

Modifies:
- `plugins/personal/skills/personal-standards/standards/versioning.md`
- `plugins/personal/skills/personal-standards/standards/git.md`
- `plugins/personal/skills/personal-standards/standards/architecture.md`
- `plugins/personal/skills/personal-standards/standards/documentation.md`
- `plugins/personal/skills/personal-standards/standards/gcp.md`
- `plugins/personal/skills/personal-standards/standards/infrastructure.md`
- `plugins/personal/skills/personal-standards/standards/go/architecture.md`
- `plugins/personal/skills/personal-standards/standards/README.md`
- `plugins/personal/skills/personal-standards/core.md`
- `plugins/personal/cursor/rules/personal-core.mdc`
- `plugins/personal/skills/personal-release/SKILL.md`
- `plugins/personal/skills/personal-release/setup.md`
- `plugins/personal/skills/personal-release/scripts/release_facts.py`
- `plugins/personal/skills/personal-release/templates/changelog.py`
- `plugins/personal/skills/personal-release/templates/changelog.yml`
- `plugins/personal/skills/personal-release/templates/release.yml`
- `plugins/personal/skills/personal-release/tests/test-release.sh`
- `plugins/personal/skills/personal-new-project/SKILL.md`
- `plugins/personal/skills/personal-new-project/monorepo.md`
- `plugins/personal/README.md`
- `plugins/README.md`
- `agents/Makefile`
- `AGENTS.md`
- `specs/versioning-standard.md`
- `specs/versioning-tradeoffs.md`
- `specs/README.md`

Removes:
- `plugins/personal/skills/personal-release/templates/bump_version.py`
- `specs/versioning-flows/`

## Execution

Recommended: personal-plan-orchestrate, Opus high. One repo, 7 PRs that merge separately (prose the root may merge, and tooling under `plugins/` and `agents/` that stays with the Owner), 16 steps in about 8 prospective waves, no [xdeep] (rule 2).
Runner-up: this session with subagents, Opus high, if the tooling milestones were cut to one PR; they aren't, because each is a review of its own.
Chosen: personal-plan-orchestrate, Opus high (2027-01-02)

## PRs

| # | PR | Branch | Base | Steps | Tier, risk | State | Driver |
|---|---|---|---|---|---|---|---|
| 1 | [#262](https://github.com/GaryRudolph/public/pull/262) | `feature/m1-versioning-standard` | `main` | m1.s1-s4 | `[check]` | merged by root, e49d1ea, carved out: plugins/personal/README.md, plugins/personal/cursor/rules/personal-core.mdc, plugins/personal/skills/personal-new-project/monorepo.md, plugins/personal/skills/personal-release/SKILL.md, plugins/personal/skills/personal-release/setup.md, plugins/personal/skills/personal-standards/core.md, plugins/personal/skills/personal-standards/standards/README.md, plugins/personal/skills/personal-standards/standards/architecture.md, plugins/personal/skills/personal-standards/standards/documentation.md, plugins/personal/skills/personal-standards/standards/gcp.md, plugins/personal/skills/personal-standards/standards/git.md, plugins/personal/skills/personal-standards/standards/go/architecture.md, plugins/personal/skills/personal-standards/standards/infrastructure.md, plugins/personal/skills/personal-standards/standards/versioning-flows.md, plugins/personal/skills/personal-standards/standards/versioning-platforms.md, plugins/personal/skills/personal-standards/standards/versioning.md | session_01BNKwNY7DkGJ2arfavYFhJG |
| 2 | [#263](https://github.com/GaryRudolph/public/pull/263) | `feature/m1-flow-pictures` | `main` | m1.s5 | `[skim]` | merged, d28e65c | session_01BNKwNb43qaATYMJZSHFteP |
| 3 | [#264](https://github.com/GaryRudolph/public/pull/264) | `feature/m2-cut` | `main` | m2.s1-s3 | `[study]` `[security]` `[concurrency]` | merged, 00cab76, on the Owner's word (C3) | session_01BNKwNbJ9f1ST2AyBZcQFdr |
| 4 | [#265](https://github.com/GaryRudolph/public/pull/265) | `feature/m3-release-promote` | `main` | m3.s1-s3 | `[study]` | draft | session_01BNKwNbn1iVGJgh32nxZ26b |
| 5 | - | `feature/m4-release-branches` | `feature/m3-release-promote` | m4.s1-s2 | `[study]` | - | |
| 6 | - | `feature/m5-components` | `feature/m4-release-branches` | m5.s1-s2 | `[check]` | - | |
| 7 | - | `feature/m6-adoption-kit` | `feature/m5-components` | m6.s1-s3 | `[check]` | - | |

PR 1 is Markdown and the generated Cursor rule, which this repo's
`Merge prose rules: yes` lets the root merge at `[check]`. Every other PR
touches scripts, templates, tests or `agents/`, which stay with the Owner.

## Done when

Run on each PR's final head before it is merge-ready; the PR description says what it showed.

- PR 1: read: `standards/versioning.md` and its two split files. Every rule the tradeoffs doc lists under §12 "Decided" is stated once, no sentence still describes the tag-publishes flow, and `grep -rn "versioning.md#" plugins/` finds no link to a heading that no longer exists.
- PR 2: `make -C agents versioning-flows` rewrites nothing, and after editing one tag in `flows.json` the same target changes exactly that flow's SVG and `make -C agents test-release` fails until it is committed.
- PR 3: in a scratch git repo with a `v0.2.0` tag and two fragments, `python3 cut.py --type rc --level patch --dry-run` prints tag `v0.2.1-rc.1`, the files it would write and the command to run for real; without `--dry-run` it makes the commit and the tag, and a second run makes `v0.2.1-rc.2` into the same changelog section. `build_info.py` on that commit prints `0.2.1-rc.1+<sha> (<count>00)`. In a fresh copy of that repo, `cut.py --type bump --level minor` commits `version.txt` at `0.3.0` with no tag, and the next `--type rc --level patch` prints `v0.3.0-rc.1`.
- PR 4: against the fake GitHub, `promote.py --tag latest --stage prod --dry-run` names the newest release tag and lists `test`, `staging`, `beta`, `prod` in that order, leaving out a stage the repo doesn't have; the real run records three deployments and moves no pointer for a tag that isn't the newest. `actionlint` passes on all six workflow templates. A real run of each script writes a summary with its asked, did and next lines, and no template step is named for a script file.
- PR 5: `test_flows.py` passes for flows 2, 4 and 5: the tags come out `v0.2.1+2`, `v0.2.2` and `v0.2.1`, the build codes `146602`, `146602` and `146501`; a cut on `main` while a release branch is open exits non-zero with a summary that names the branch and prints an agent prompt.
- PR 6: in a scratch repo with `api/` and `web/app/`, `cut.py --components "api:minor web/app:patch"` makes one commit and the tags `api/v0.3.0-rc.1` and `web/app/v1.4.1-rc.1`; the changelog check fails a change under a shared folder that has a fragment in only one of the two components linking it.
- PR 7: read: `migrate.md` has a section for each starting point (today's standard, tag-derived, run-number build codes, no versions at all), each ending in the files to copy and the one-time commands; `personal-release/templates/` no longer has `bump_version.py`; `specs/versioning-standard.md` points at the standard and keeps no rule of its own.

## Decision log

- **D1, reversible: PR 2 keeps its own paragraph on the pictures in `versioning-flows.md` at its restack.** PR 1's wording says the pictures are still to come, and PR 2 is the PR that brings them. Undo: edit the paragraph. PR 2.
- **D2, reversible: the stale-picture check compares with the working tree, not `HEAD`.** A developer sees the failure before committing. Undo: compare with `git show HEAD:` in `flows.py`. PR 2.
- **D3, reversible: the picture generator writes only the SVGs that changed.** Undo: drop the `continue` in `flows.py`. PR 2.
- **D4, reversible: `standards/versioning-flows/` has no README of its own.** `versioning-flows.md` beside it says what the folder is. Undo: add one. PR 2.
- **D5, reversible: the cut makes the empty draft GitHub Release, before it pushes the tag.** The spec has `release.yml` make it. Made by the cut, a cut tag with no Release can only mean withdrawn. Undo: make it in `release.yml` and drop the "withdrawn" state. PR 3.
- **D6, reversible: how the tooling reads the standard where it is silent or says two things.** `design.md` "Readings of the standard": `prod` is reached at store submission and the Release publishes later; "received" means published; only a cut and a tag's build fail at the 100th branch commit; commits since the branch point are first-parent; a tag from before adoption counts as published; `type=bump` needs green CI. Undo: edit that table and the code it names, before PR 4 builds on it. PR 3.
- **D7, reversible: a repo's stages, its automatic stage and `tag_publishes` live in `.github/release.json`.** A file the Shape section lacks. Workflow `env` can't be read by a script, and GitHub's environment list has no order. Undo: move the keys. PR 3.
- **D8, reversible: cut.py's smaller calls.** Without `promote.yml` the summary names only what exists; an undated changelog section is a candidate's only when no release tag has it; `changelog.py` skips nested worktrees and submodules; `cut.yml` reads the App's `RELEASE_APP_CLIENT_ID` and `RELEASE_APP_PRIVATE_KEY`; `bump_version.py` and the old `release.yml` stay until later PRs, with the docs saying not to copy them. Undo: each is one function or one setup line, named in PR 3's description. PR 3.
- **D9, reversible: the standard is three files.** `versioning.md`, `versioning-platforms.md` and `versioning-flows.md`, as m1.s2 proposed. Undo: concatenate them and retarget the links. PR 1.
- **D10, reversible: wording edits on rules the Owner decided.** Deduplication only, but for one: a release branch can cut while its own release isn't in `prod`, which flow 2's `+2` needs and the draft's lock forbade. Undo: revert that sentence. PR 1.
- **D11, reversible: what the rewrite kept and dropped from the old file.** Kept though the draft left them out: the crates, Maven, Linux and Windows tables, ops two versions, universal links per flavor, crash reporter fields, the build header, the health surface, and that a consumer pins the contract tag. Dropped: the Gradle and TypeScript sketches, the CI run-number fallback, GitLab `GIT_DEPTH`, the design-principles prose, and a `prod`-only-on-my-word line in `core.md` that the standard and the skill already carry. Undo: restore from `b8c7bfd`. PR 1.

## Deviations

1. **PR branches keep the plan's names.** Plan: the PRs table names `feature/m1-versioning-standard` and so on. Reality: the orchestrator's file.md would name them `claude/kestrel/pr<n>`. Did: kept the table's names, since those are the branches the Owner approved.
2. **PR 1 and PR 2 are a plain chain, not a GitHub native stack.** Plan: prs.md "Stacks" item 9 makes any stack native. Reality: PR 1 is minutes from merge, and a native stack would have GitHub rewrite PR 2's branch while PR 3 is being built on it. Did: left the pair plain, so PR 2 restacks with `restack.py`; the root makes the stack native from PR 2 up when PR 3 opens.
3. **The cut writes to GitHub from m2.** Plan: `github.py` is only what the three scripts share, and m2 pushes a tag. Reality: the cut also makes the draft Release (D5), so `github.py` starts in PR 3. Did: accepted it.
4. **PR 1's driver went quiet.** Plan: it reports merge-ready. Reality: it ended its turn at 06:13 UTC waiting for CI and no event woke it when CI passed. Did: asked it to check and report.
5. **env: the worker guard denies `make -C agents test-release`.** It matches on the target's name. Did: workers run `make -C agents -j4 -O validate test`, which covers it.
6. **Follow-ups from PRs 1 and 3 fold into later steps.** m3.s2 also confirms, from GitHub's docs, that a draft Release can name a tag not pushed yet and that an immutable pre-release can still become published. m3 settles `actionlint`'s complaint about `client-id` in `cut.yml`. m6.s1 also fixes `release_facts.py`, which finds the last tag by ancestry and counts candidates, and `personal-new-project`, which names only the Release and Changelog workflows. Did: each goes in its PR's prompt.
7. **No main review at check-in 1.** Plan: checkin.md runs an incremental review of `main` first. Reality: the last logged review ends at `f334cef`, so the range is 51 commits and about 17,000 changed lines, one commit of it this run's, and the review skill splits a range that size only on the Owner's yes. Did: queued it as C15. PR 1 had its own `/code-review`.
8. **PRs 2 and 3 stay a plain chain for now.** Plan: Deviation 2 made the stack native once PR 3 opened. Reality: PR 4 is being built on PR 3's branch, and a native stack would rewrite that branch when PR 2 merges. Did: restack with `restack.py` instead.
9. **C12 withdrawn from the check-in queue.** Plan: ask whether contracts get their `vN.x` hotfix names back, since PR 1's audit found no decision behind dropping them. Reality: the draft the Owner approved in #261 lists the change ("The name stays `v2`. The contract's document carries `2.1.0`", `specs/versioning-standard.md`). Did: kept the merged wording and asked nothing. C5, C13 and C14 were folded into C1 and C4 before the walk.

## Check-in queue

### C2 Merge PR 2, the flow pictures ([#263](https://github.com/GaryRudolph/public/pull/263), `[skim]`)
Kind: merge
Rec: (a) merge, after PR 1 (b) change something first
Outcome: decided: merge
Note: Merged on GitHub at 07:46 UTC, before an answer in chat.

### C3 Merge PR 3, the cut ([#264](https://github.com/GaryRudolph/public/pull/264), `[study]` `[security]` `[concurrency]`)
Kind: merge
Rec: (a) merge, after PR 2 (b) change something first
Outcome: decided: merge once the restack is green
Note: The restack left the diff unchanged, so the root merged it at b3cd2a2, 07:53 UTC.

### C7 A store release stays a pre-release until the store approves it (audit R78)
Kind: decision
Rec: (a) yes, and the same promotion run again publishes it (b) keep the decided wording, where submission publishes
Outcome: decided: wait for the store's approval, and the same promotion run again publishes it
Note: Under (b) a store rejection finds the version already used up, so flow 2's `+2` is refused. The tooling already does (a), D6. The Owner asked whether the second run needs a type of its own: no. `promote.py` asks the store again and publishes only when it says live.

### C9 An npm release skips `beta` (audit R97)
Kind: decision
Rec: (a) keep the merged wording: `beta` publishes `X.Y.Z` under the `beta` dist-tag, and `prod` moves `latest` to it (b) skip `beta`, so only `prod` publishes `X.Y.Z`
Outcome: decided: skip `beta` for npm; only `prod` publishes `X.Y.Z`
Note: The Owner chose (b), for npm. Candidates still publish to the `beta` dist-tag. The audit's reason was that `prod` couldn't publish the same version twice. `versioning-platforms.md` and `deploy.py` already avoid that by moving `latest`. What is left: under (a) a release found broken in `beta` needs a new patch number.

### C10 A release branch can close with nothing in flight (audit R151)
Kind: decision
Rec: (a) also allow the close when nothing cut on the branch is in flight (b) keep it at "only after `prod` and the merge back"
Outcome: decided: also allow the close when nothing cut on the branch is in flight; the dry run lists unmerged commits
Note: Under (b) a branch whose release was withdrawn or abandoned can never close, and it blocks every cut on `main`. PR 5 builds the close.

### C6 When is a version used up? (audit R44)
Kind: decision
Rec: (a) when its GitHub Release is published at `prod`; testers don't count (b) keep the wording as decided: "when somebody receives it"
Outcome: decided: when its GitHub Release is published at `prod`; testers don't count
Note: The standard mixes "received", "published" and "used up", and a pre-release in `beta` can be downloaded by anyone. The tooling already reads it as (a), D6. After C9 no registry takes `X.Y.Z` before `prod`, so the audit's registry clause is gone.

### C8 An agent needs the Owner's word for any promotion past `test` (audit R82)
Kind: decision
Rec: (a) yes: `staging` and `beta` put a build in front of people and make its files public (b) keep it at cuts and `prod`, as the plan says
Outcome: decided: yes, and the word can be given in advance, in a plan or in chat
Note: The Owner: "a, but allow to put approval in advance in plan or chat". Read as: it holds for cuts and for every promotion past `test`, `prod` included, when the plan or message names the component and the stage. After C9 no npm publish happens before `prod`, so the audit's "permanent" reason is gone.

### C11 Android hotfix build codes
Kind: decision
Rec: (a) no override: a hotfix's Play upload goes straight to production when the internal track holds a higher code, and the first Android app to ship checks it live (b) bring back the override, which gives the Play upload a build code of its own
Outcome: decided: no override; the upload goes straight to production when the internal track holds a higher code
Note: Google's docs (read 2027-01-02) ask for a code never used before and, on activation, one above the release it replaces. A hotfix's `146501` passes both against production's `146500`. The docs don't say what happens when a lower code follows a higher one on the same track, and the standard stores uploads on the internal track. `personal-release/SKILL.md` still tells an agent to override.

### C4 How the tooling reads the standard, and three contradictions left in it (D5, D6)
Kind: decision
Rec: (a) keep the readings, and add one prose PR that writes them and the walk's other answers into the standard and fixes the contradictions (b) keep them in `design.md` only (c) name the one to change
Outcome: decided: one prose PR takes the readings, the contradictions and the walk's answers
Note: As put to the Owner: model packs may use `+N` from `main`; only version tags never move; the close names whatever stages the repo has. Takes in C14. The contradictions: a model pack's `+2` against "a build number only on a release branch"; "a pushed tag is never moved" against the moving `vX` and `beta` tags; closing a release branch assumes the repo has a `test` stage.

### C1 The small calls already made in PRs 1 to 3 (D1 to D4, D7 to D11)
Kind: decision
Rec: (a) keep them all as built (b) name the one to undo
Outcome: decided: keep them all as built
Note: Takes in C5 and C13.

### C15 When to review `main`
Kind: decision
Rec: (a) at the end of the run, in a session of its own, the whole range since r4 in slices (b) now, in slices (c) only this run's commits, leaving the other 50 unreviewed in the log
Outcome: pending
Note: The range is `f334cef..e49d1ea`, 51 commits, 50 of them from before this run.

## Steps

### ⬜ m1 - The standard, in force

The standards describe the new flow, and nothing in them still describes the old one.

#### ✅ s1 - [deep] Audit the draft's rules (done)
State: done `5b7f115`, PR 1. The audit's verdicts (181 directives) are in PR 1's review guide; `5b7f115` is the first commit that applies them.

Run `personal-mvb` (read its `SKILL.md` and `reference.md`; it is
user-invoked) over every directive in `specs/versioning-standard.md`. Give
each one verdict. A rule the Owner decided in the walk (tradeoffs §12
"Decided") that comes out `change` or `cut` is not applied: it goes to the
check-in queue as a decision with the verdict as its recommendation. Every
other verdict is applied in s2. The one-line list goes in PR 1's review
guide under `MVB`.

Checkpoint: the verdict list, since s2 writes only what survives it.

#### ✅ s2 - [exec] Write the standard (done)
State: done `ae111fe`, PR 1. The standard, split in three files; review fixes in `3ffb8f5` and `ae111fe`.

Replace `standards/versioning.md` with the draft, applying s1's verdicts,
and split it in three so each is one load: `versioning.md` (words, regimes,
version and build, stages, cut, release, promote, failures, components,
release branches, workflows), `versioning-platforms.md` (per-platform
surfaces, app flavors, the grammars and bake-in table carried from today's
file, model and data assets) and `versioning-flows.md` (the worked flows;
its pictures arrive in s5, so it links the tables only until then). Links
stay inside `standards/`. The split is the root's call to reverse if the
core file reads better whole: log it either way. Every mechanism keeps its
**Why:** line from the draft, first under its heading: a rule whose intent
can't be stated in a sentence or two is one s1 should have cut.

Check: no heading another file links to disappears without its link being
updated (`grep -rn "versioning.md#" plugins/ agents/ README.md`).

#### ✅ s3 - [exec] Bring the citing standards into line (done)
State: done `35392c9`, PR 1. git, architecture, documentation, gcp, infrastructure, go and the standards index.

- `git.md`: the Versioning headlines, the release branch naming line and
  the hotfix references now describe short-lived release branches
- `architecture.md`: the health `build` object (the labelled version, the
  build code formula, `environment` read at deploy time), and Environment
  Domains, where `staging` (`.show`) is an
  optional stage between `test` and `beta`, with its own server
  environment (Q1)
- `documentation.md`: a shared-code change needs a fragment in every
  component that links it; the root `CHANGELOG.md` is an index; a generated
  SVG is allowed where Mermaid can't draw the diagram, with its generator
  and data committed
- `gcp.md`, `infrastructure.md`, `go/architecture.md`: the one mention each
- `standards/README.md`: the Versioning entry, and entries for the two new
  files (the docs map requires them)

#### ✅ s4 - [exec] core.md, the skill's prose and the READMEs (done)
State: done `da1ae31`, PR 1. core.md, the Cursor rule, personal-release's prose and the plugin README.

- `core.md`: the Branching and Versioning bullets, inside the 14,500
  character cap, then `make -C agents cursor-core-rule`
- `personal-release/SKILL.md` and `setup.md`: the cut, promote and branch
  flows, the dry run, and the rule that an agent cuts or promotes to `prod`
  only on the Owner's word. Until m2 to m5 land, the skill says which
  template each flow waits for. No frontmatter change
- `plugins/personal/README.md`'s `personal-release` section, and any
  example in `plugins/README.md` or the root `README.md` that shows a
  version string or the release flow

Check: `make -C agents -j4 -O validate test`.

#### ✅ s5 - [exec] Move the flow pictures into the plugin (done)
State: done `10360c1`, PR 2, the restack on `79d32bb`. Scenarios and SVGs under standards/, the generator in personal-release/scripts/flows.py, checked by test-release.

Move `specs/versioning-flows/flows.json` and the SVGs to
`standards/versioning-flows/`, and `generate.py` to
`personal-release/scripts/flows.py` reading that folder. Add
`make -C agents versioning-flows` and run its `--check` from
`test-release`. Link the pictures from `versioning-flows.md`. Remove
`specs/versioning-flows/`.

### ⬜ m2 - A cut, for one component on `main`

A single-component repo can cut a candidate and a release with the new script, and every build reads the new string.

#### ✅ s1 - [deep] Design note: how the tooling reads state (done)
State: done `3f20a97`, PR 3. `personal-release/design.md`: the state model, the module layout and the summaries; `flows.json` has the test fields.

Write `personal-release/design.md`. It settles, with the options and the
choice for each: how "published", "the last published release" and "a
release in flight" are read (tags, GitHub Releases, deployments); how a
release branch and its branch point are found for the build code; the
manifest a tag's GitHub Release carries; the module layout (`cut.py`,
`promote.py`, `branch.py`, `build_info.py`, `github.py`) with constructor
injection so tests fake GitHub; the run summary format for a dry run, for
a real run (asked, did, build, now, next) and for a refusal with its agent
prompt, and the rule that a workflow step is named for what it does; and how `test_flows.py` turns a flow
in `flows.json` into a scratch repo and expected outputs. Add to
`flows.json` whatever fields the tests need (each cut's inputs and expected
tag, version and build code).

Checkpoint: the state model and module layout, which m2.s3 to m5 build on.

#### ✅ s2 - [exec] `build_info.py` (done)
State: done `130e474`, PR 3. The label, SHA, dirty flag and build code, with tests.

The label (`-debug`, `-dev`, `-rc.N`, none) from who is building and which
tag (`-dev` only when `dev.yml` says so; `-debug` is the default), the
short SHA, `.dirty`, and the build code: the commit count at the branch
point times 100, plus commits since, plus `build-offset.txt`. Prints the
full string and each part, for a Makefile, a CI step or an IDE build phase
to call. Tests in `test-release.sh`.

#### ✅ s3 - [exec] `cut.py` and `cut.yml`, on `main` (done)
State: done `b4ae680`, PR 3. Built in `095a17f`, review fixes in `b4ae680`. Flows 1 and 3 pass.

`--type rc|release|bump`, `--level major|minor|patch` (default `patch`, relative
to the last published release; `bump` raises `version.txt` with a commit and
no tag, and a later cut never goes below it), `--dry-run` (the default in the workflow). Writes
`version.txt` and the fields that follow it, folds fragments into the
version's section (extending `changelog.py` to add to an existing section),
commits, tags, bumps to the next patch after a release, pushes atomically.
Replaces `bump_version.py`; its tests move over. `test_flows.py` passes
flows 1 and 3.

### ⬜ m3 - A tag is built once and promoted

The tag a cut pushes is built, shelved and promoted by templates a repo can copy.

#### ⬜ s1 - [exec] `build.yml`, `dev.yml` and the `ci.yml` contract
State: running session_01BNKwNbn1iVGJgh32nxZ26b, since 2027-01-02 07:16 UTC

`build.yml` as a called workflow with the inputs the others pass (the ref,
the label). `dev.yml` calling `ci.yml` and `build.yml` side by side and
deploying only when both pass. The template states what a repo's own
`ci.yml` must accept to be called. Each typed input's description shows a
sample.

#### ⬜ s2 - [exec] `release.yml` and the manifest
State: running session_01BNKwNbn1iVGJgh32nxZ26b, since 2027-01-02 07:16 UTC

On a release tag: check the tag against `version.txt`, call `ci.yml` and
`build.yml`, attach the artifacts and the manifest to the tag's GitHub
Release (a draft, for a candidate and a release alike), dispatch
`promote.yml` for the stage the repo reaches by itself: `test`, or `prod`
in a repo with neither `test` nor `beta`, read from one setting. Confirm by test that a `+` in a tag survives in a
release download URL, since a Homebrew formula and a Scoop manifest would
carry one; if it doesn't, log the deviation and keep `+N` to store apps.

#### ⬜ s3 - [exec] `promote.py` and `promote.yml`
State: running session_01BNKwNbn1iVGJgh32nxZ26b, since 2027-01-02 07:16 UTC

`--tag` (with `latest`), `--stage`, `--dry-run`. A candidate stops at
`beta`. Earlier stages that are behind are brought along first, and none is
lowered. Records a deployment per stage. At `prod`: what can refuse, then
the GitHub Release is published, then pointers, forward only. A promotion
also sets the Release's state from the furthest stage reached: a draft in
`test`, a pre-release in `staging` and `beta`, published at `prod` (Q4). Each step
skips what is done. The deploy itself is a hook the repo fills in per
artifact type; the template ships the CLI case (tap and bucket, with the
`-beta` formula) as the worked one, with the non-prod tap's `foo-test` and
`foo-staging` for a CLI tied to a server environment.

### ⬜ m4 - Release branches

A hotfix, a store rejection and a release of an earlier candidate all work, on one kind of branch.

#### ⬜ s1 - [exec] `branch.py`, `branch.yml` and the cut's `at`

`branch.yml -f action=open|close`, from `main` or from the branch. Open
creates `release/<component>/vX.Y` at a tag (`latest` by default) and
refuses a second one. Close checks the release was promoted to `prod` and
the branch's PR merged, merges that PR itself only when it is open, up to
date and green, and deletes the branch. `cut.py --at` takes a branch, a tag
or a commit, opens the branch itself when `main` has moved past, and on a
release branch tags the next patch, or with `--level build` the same
version again as `+N`, which it refuses once anybody has received that
version.

#### ⬜ s2 - [exec] The locks and the refusals

`cut.py` refuses on `main` while the component has a release branch open,
and while its last release isn't promoted to `prod`; `promote.py` moves
only the branch's tags while one is open. Every refusal's summary names the
precondition and prints a prompt to hand an agent. `test_flows.py` passes
flows 2, 4 and 5.

### ⬜ m5 - Components

A repo with several components cuts and promotes each on its own, or several in one cut.

#### ⬜ s1 - [exec] Component tags and a cut of several

`--component`, path-prefixed tags and branch names, `release.yml` reading
the component from the tag's prefix, and `--components "api:minor
web/app:patch"`: one commit, one tag each, tags pushed three at a time.

#### ⬜ s2 - [exec] Shared-code fragments and the changelog index

The changelog check reads a map of shared folders to the components that
link them and fails a shared change that lacks a fragment in any of them.
`changelog-index.md` is the root `CHANGELOG.md` a multi-component repo
copies.

### ⬜ m6 - The adoption kit

Everything a per-repo handoff needs to point at.

#### ⬜ s1 - [exec] `release_facts.py` and `personal-new-project`

The facts script reports the new things: the labelled build string, the
last published release, a release in flight, an open release branch, what
each stage holds. `personal-new-project` scaffolds `version.txt`, the
workflow templates and, for a monorepo, the changelog index. It asks
which stages the project has (the default is `dev` and `prod`) and which
artifacts it ships, writes the repo's stage list where m2.s1's design note
puts it, and lists the GitHub environments to create, so a new repo is on
the standard from its first commit and never needs `migrate.md`.

#### ⬜ s2 - [exec] `migrate.md`

One section per starting point found in the audit (tradeoffs §3): a repo
on today's standard; a repo that derives versions from tags; a repo whose
build number is a CI run number and needs `build-offset.txt`; a repo with
no versions that deploys `main`; an app that uploads every flavor on every
merge. Each ends in the files to copy and the one-time commands.

#### ⬜ s3 - [fast] Retire the old pieces and close the specs

Remove `bump_version.py`. Shrink `specs/versioning-standard.md` to a
pointer at the standard. Set the tradeoffs doc's status to decided and
applied. Update `specs/README.md`, the skill and plugin READMEs, and
`AGENTS.md`'s docs table for the new standards files and templates.

## Open questions

- **Q1. What happens to the `staging` server environment (`.show`)?** The walk settled three server environments, dev, test and prod, and `architecture.md` has a fourth for demos. (a) Keep it as an optional demo server environment that is not a release stage (Recommended): it is for showing, not for promoting through, and the domain rule already exists. (b) Drop it from the standard. Answered: (a), 2027-01-02. Plan for it; none is stood up yet. Changed by the Owner the same day: `staging` is a stage, a pre-release one between `test` and `beta`, with its own server environment. It may also be used for demos. Still optional, and none is stood up yet.
- **Q2. A shared-code change needs a changelog fragment in every component that links it.** Proposed in the walk and not confirmed. (a) Yes, checked by CI (Recommended): today the other component ships the change with nothing in its changelog. (b) One fragment in any of them, as nowline-commercial does now. Answered: (a), 2027-01-02.
- **Q3. The scenario file also drives the tooling's tests.** Proposed in the walk and not confirmed. (a) Yes (Recommended): the pictures and the tests can then never disagree about what a flow does. (b) Keep it for the pictures only, and write the tests' cases separately. Answered: (a), 2027-01-02.
- **Q4. When does a release's GitHub Release stop being a draft?** The standard keeps it a draft until `prod`, and a draft's files can't be downloaded without signing in. So a release promoted to `beta` can't be installed from `foo-beta`, and the same holds for `foo-test` and `foo-staging` in the non-prod tap. Candidates are unaffected: theirs is a pre-release. Found 2027-01-02, after the plan was approved. (a) Publish it as a pre-release the first time it is promoted to a stage a formula serves, and mark it the latest at `prod` (Recommended): it matches "a version is used up when somebody receives it". The cost: withdrawing a release by deleting its draft, and cutting it again with `level=build`, work only before that first promotion. (b) Keep it a draft until `prod`, and have `promote.yml` copy the binaries to a bucket the formulae download from: the withdraw rule stays whole, at the price of a bucket per CLI. Answered 2027-01-02 with the Owner's own rule, which replaces both: the Release's state follows the furthest stage the tag has reached. A draft in `test`, a pre-release in `staging` and `beta`, published at `prod`; a dev build has no Release. It applies to candidates too, so a candidate is a draft until it reaches `staging` or `beta`.
