# Versioning adoption

Status: check-in, 2027-01-02 08:37 UTC. Check-in 2: PRs 4 and 8 merged, m3 done. PR 5 (release branches) building meanwhile. Next: PR 6 (components) once PR 5 is merge-ready. Owner: needed, 0 items to walk.
Run branch: `claude/kestrel/plan`
Root: session_01BNKwNZV1xb7utWLMtPKJxU https://claude.ai/code/session_01BNKwNZV1xb7utWLMtPKJxU
Handle: kestrel
Budget: about $50 for the run (API-equivalent). Spent ~$54 as of check-in 2 (root $13; children $41: PR 1 $8.60, PR 2 $2.30, PR 3 $13.50, PR 4 $11.80, PR 8 $3.00, PR 5 $1.40 so far). Over budget: C20.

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
| 4 | [#265](https://github.com/GaryRudolph/public/pull/265) | `feature/m3-release-promote` | `main` | m3.s1-s3 | `[study]` `[security]` `[concurrency]` | merged, 7481434, by the Owner (C16) | session_01BNKwNbn1iVGJgh32nxZ26b |
| 5 | - | `feature/m4-release-branches` | `main` | m4.s1-s2 | `[study]` | - | session_01BNKwNZD6jqMfSP2DJjBdzs |
| 6 | - | `feature/m5-components` | `feature/m4-release-branches` | m5.s1-s2 | `[check]` | - | |
| 7 | - | `feature/m6-adoption-kit` | `feature/m5-components` | m6.s1-s3 | `[check]` | - | |
| 8 | [#266](https://github.com/GaryRudolph/public/pull/266) | `feature/m3-standard-answers` | `main` | m3.s4 | `[check]` | merged by root, 7841315, carved out: plugins/personal/skills/personal-standards/standards/architecture.md, plugins/personal/skills/personal-standards/standards/git.md, plugins/personal/skills/personal-standards/standards/versioning-flows.md, plugins/personal/skills/personal-standards/standards/versioning-platforms.md, plugins/personal/skills/personal-standards/standards/versioning.md | session_01BNKwNXfWgGYQFJ4565KZ5C |

PRs 1 and 8 are Markdown (PR 1 with the generated Cursor rule), which this
repo's `Merge prose rules: yes` lets the root merge at `[check]`. Every other PR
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
- PR 8: read: each of D12 to D17 and each reading m3.s4 lists is stated once in `standards/`; `grep -n "receiv" standards/versioning.md` finds no line that decides when a version is used up; `make -C agents versioning-flows` rewrites nothing; no link to a heading in the three files is broken.

## Decision log

D1 to D11 were confirmed at check-in 1 and are in [the history](versioning-adoption-history.md#decision-log).

- **D12, one-way (Owner, 2027-01-02): a store release stays a pre-release until the store approves it.** The same `prod` promotion, dispatched again, then publishes it. No dispatch type of its own. From C7. PRs 4, 8.
- **D13, one-way (Owner, 2027-01-02): an npm release skips `beta`.** Only `prod` publishes `X.Y.Z`; candidates still go to the `beta` dist-tag. From C9. PRs 4, 8.
- **D14, one-way (Owner, 2027-01-02): a release branch can also close when nothing was cut on it, or everything cut on it was withdrawn.** A branch with a published or submitted release still closes only after its merge back. The dry run lists the commits `main` doesn't have. From C10. PRs 5, 8.
- **D15, one-way (Owner, 2027-01-02): a version is used up when its GitHub Release is published at `prod`.** Testers don't count. An artifact whose tag is its publication stays used up at the cut. From C6. PR 8.
- **D16, one-way (Owner, 2027-01-02): an agent needs the Owner's word to cut and to promote past `test`, and the word can be given in advance.** In a plan or in chat, naming the component and the stage. From C8. PRs 4, 8.
- **D17, one-way (Owner, 2027-01-02): no build code override for an Android hotfix.** Its Play upload goes straight to production when the internal track holds a higher code. Google's docs don't cover that last case, so the first Android app to ship checks it live. From C11. PRs 4, 8.
- **D18, one-way (Owner, 2027-01-02): one prose PR writes the readings, the three contradictions and the walk's answers into the standard.** From C4. PR 8.
- **D19, one-way (Owner, 2027-01-02): `main` is reviewed after this run, in a session of its own with its own budget.** The whole range since `f334cef`, in slices. No later check-in of this run runs a main review. From C15.
- **D20, reversible: `promote.yml` takes a `forward_only` input, which `release.yml` sets.** A late or re-run release build can't roll a stage back. Undo: drop the input. PR 4.
- **D21, reversible: a higher published release holds every stage's pointers, `foo-test` included.** Undo: drop the check in `Promote.newer`. PR 4.
- **D22, reversible: a build a store still has before `prod`, as in TestFlight's external review, is recorded `submitted` and doesn't hold `prod` back.** Undo: refuse it in `Promote.apply`. PR 4.
- **D23, reversible: one promote job per stage, each in its own GitHub environment, with a tap written by an App token from that environment.** A stage's job sees only its own secrets. Undo: one job and repo secrets. PR 4.
- **D24, reversible: `actionlint` is pinned in this repo's CI and its `client-id` messages are ignored for `cut.yml`, `dev.yml` and `promote.yml`.** 1.7.12, the newest, doesn't know the input. Undo: drop the ignores when a release does. PR 4.
- **D25, reversible: an Android hotfix's bundle waits on the tag's GitHub Release, and the `prod` promotion uploads it.** D17 didn't say where it waits; the standard already keeps bundles there. Undo: cut the clause from the Android bullet in `versioning-platforms.md`. PR 8.
- **D26, reversible: cut steps 1, 3 and 7 let a model pack be cut again as `+N` from `main`, and never lower `version.txt`.** Undo: revert those sentences with the `build` bullet. PR 8.

## Deviations

1. **PR branches keep the plan's names.** Plan: the PRs table names `feature/m1-versioning-standard` and so on. Reality: the orchestrator's file.md would name them `claude/kestrel/pr<n>`. Did: kept the table's names, since those are the branches the Owner approved.
5. **env: the worker guard denies `make -C agents test-release`.** It matches on the target's name. Did: workers run `make -C agents -j4 -O validate test`, which covers it.
6. **Follow-ups from PRs 1 and 3 fold into later steps.** m3.s2 also confirms, from GitHub's docs, that a draft Release can name a tag not pushed yet and that an immutable pre-release can still become published. m3 settles `actionlint`'s complaint about `client-id` in `cut.yml`. m6.s1 also fixes `release_facts.py`, which finds the last tag by ancestry and counts candidates, and `personal-new-project`, which names only the Release and Changelog workflows. Did: each goes in its PR's prompt.
10. **PR 8 and step m3.s4 added.** Plan: seven PRs. Reality: check-in 1 decided changes to the merged standard (D18). Did: a prose PR of its own off `main`, limited to `standards/`, since PR 4 holds `personal-release/`. PR 4 takes the walk's answers that fall in its files.
11. **`release.py` and `deploy.py` are templates of their own.** Plan: the Shape section lists neither. Reality: `release.yml`'s logic is testable only as a script, and the deploy hook m3.s3 asks for needs a file the repo fills in. Did: accepted both.
12. **PR 4's follow-ups.** `cut.yml` shares one concurrency group between dry runs and real cuts, so a dry run can replace a queued cut: PR 5 fixes it. `migrate.md` (m6.s2) tells an adopting repo to add a tag ruleset on `v*`, since anyone with write access can tag a commit and promote it. Cutting back the non-prod tap's history is dropped until a CLI uses that tap.
13. **PR 8's follow-ups go to m6.s3 (PR 7).** The subtitle of flow 2 in `flows.json` still says "Nobody received 0.2.1": reword it and regenerate. `design.md`'s "Readings of the standard" and "Received is Published" are in the standard now: trim them. The comment in `build.yml` on `store-<something>` gains D25's exception. m4.s1's text said "received" and now says "used up" (D15).

## Check-in queue

Check-in 1's items are in [the history](versioning-adoption-history.md#check-in-items).

### C16 Merge PR 4, build, release and promote ([#265](https://github.com/GaryRudolph/public/pull/265), `[study]` `[security]` `[concurrency]`)
Kind: merge
Rec: (a) merge (b) change something first
Outcome: decided: merge
Note: The Owner merged it on GitHub at 08:35 UTC, as 7481434.

### C20 The run is over its budget
Kind: decision
Rec: (a) raise it to about $85 and finish the plan (b) finish m4, then stop and plan m5 and m6 later (c) stop now and close PR 5
Outcome: decided: raise the budget to about $85 and finish the plan
Note: About $54 of $50 is spent. What is left, by what PRs 1 to 4 cost: PR 5 about $11 more, PRs 6 and 7 about $6 each, the closing PR and the root about $7.

### C17 Is a naming rule enough to keep store files out of a public Release?
Kind: decision
Rec: (a) yes: a build names such an artifact `store-<something>`, and `release.py` leaves it out (b) make `release.py` refuse the file types that give it away, in PR 5
Outcome: decided: keep the naming rule; release.py checks nothing
Note: `/code-review` found that an image saved in `dist/` would be attached to the Release. It is public only where the repo is public, whose code is public too. `release.py` doesn't check that the rule was followed. Since PR 8 an Android hotfix's bundle belongs on the Release (D25), so a refusal by file type would need an exception.

### C21 Does the npm rule for `beta` cover PyPI and VS Code too?
Kind: decision
Rec: (a) yes: on every registry only `prod` publishes `X.Y.Z`, and `prod` also moves npm's `beta` tag to the release (b) PyPI and VS Code as in (a), and npm's `beta` tag stays on the last candidate (c) npm only, as it is now
Outcome: decided: both; on every registry only prod publishes X.Y.Z, and prod moves npm's beta tag to the release
Note: Neither registry takes a version twice, which was the reason for D13. At `prod`, `foo-beta` already moves so that the beta is never behind the release; npm's `beta` tag doesn't. The change would go in PR 7.

### C18 The small calls in PRs 4 and 8 (D20 to D26, `release.py` and `deploy.py`)
Kind: decision
Rec: (a) keep them all as built (b) name the one to undo
Outcome: decided: keep them all
Note:

### C19 Live check: three things only a real GitHub repo can show
Kind: decision
Rec: (a) the first repo that adopts this checks them, as the first step of its handoff (b) check them now in a throwaway private repo
Outcome: decided: the first repo that adopts this checks them, as the first step of its handoff
Note: A draft Release that names a tag not pushed yet creates no ref; `GITHUB_TOKEN` can publish an older tag's Release after the workflows changed; `gh api` uploads a Release asset.

## Steps

### ✅ m1 - The standard, in force (done)

Folded into [`versioning-adoption-history.md`](versioning-adoption-history.md).

- ✅ s1 - [deep] Audit the draft's rules: `5b7f115`, PR 1 ([#262](https://github.com/GaryRudolph/public/pull/262))
- ✅ s2 - [exec] Write the standard: `ae111fe`, PR 1 ([#262](https://github.com/GaryRudolph/public/pull/262))
- ✅ s3 - [exec] Bring the citing standards into line: `35392c9`, PR 1 ([#262](https://github.com/GaryRudolph/public/pull/262))
- ✅ s4 - [exec] core.md, the skill's prose and the READMEs: `da1ae31`, PR 1 ([#262](https://github.com/GaryRudolph/public/pull/262))
- ✅ s5 - [exec] Move the flow pictures into the plugin: `10360c1`, PR 2 ([#263](https://github.com/GaryRudolph/public/pull/263))

### ✅ m2 - A cut, for one component on `main` (done)

Folded into [`versioning-adoption-history.md`](versioning-adoption-history.md).

- ✅ s1 - [deep] Design note: how the tooling reads state: `3f20a97`, PR 3 ([#264](https://github.com/GaryRudolph/public/pull/264))
- ✅ s2 - [exec] `build_info.py`: `130e474`, PR 3 ([#264](https://github.com/GaryRudolph/public/pull/264))
- ✅ s3 - [exec] `cut.py` and `cut.yml`, on `main`: `b4ae680`, PR 3 ([#264](https://github.com/GaryRudolph/public/pull/264))

### ✅ m3 - A tag is built once and promoted (done)

The tag a cut pushes is built, shelved and promoted by templates a repo can copy.

#### ✅ s1 - [exec] `build.yml`, `dev.yml` and the `ci.yml` contract (done)
State: done `1581c84`, PR 4. `build.yml`, `dev.yml`, and what a repo's `ci.yml` must accept.

`build.yml` as a called workflow with the inputs the others pass (the ref,
the label). `dev.yml` calling `ci.yml` and `build.yml` side by side and
deploying only when both pass. The template states what a repo's own
`ci.yml` must accept to be called. Each typed input's description shows a
sample.

#### ✅ s2 - [exec] `release.yml` and the manifest (done)
State: done `47d111d`, PR 4. `release.yml`, `release.py` and the manifest. A `+` in a tag downloads fine.

On a release tag: check the tag against `version.txt`, call `ci.yml` and
`build.yml`, attach the artifacts and the manifest to the tag's GitHub
Release (a draft, for a candidate and a release alike), dispatch
`promote.yml` for the stage the repo reaches by itself: `test`, or `prod`
in a repo with neither `test` nor `beta`, read from one setting. Confirm by test that a `+` in a tag survives in a
release download URL, since a Homebrew formula and a Scoop manifest would
carry one; if it doesn't, log the deviation and keep `+N` to store apps.

#### ✅ s3 - [exec] `promote.py` and `promote.yml` (done)
State: done `7926505`, PR 4. Built in `8b44a55`, with `deploy.py` as the repo's hook; review fixes in `3f61046`, check-in 1's answers in `7926505`.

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

#### ✅ s4 - [exec] Write check-in 1's answers into the standard (done)
State: done `3d9278a`, PR 8. D12 to D17, the readings and the three contradictions, in five standards files.

In PR 8, off `main`, in `standards/` only. Run `personal-mvb` on the
changes first. `versioning.md`, `versioning-platforms.md` and
`versioning-flows.md` take:

- D12 to D17, each stated once, where the rule it changes is now. "Used
  up" means published at `prod` everywhere, in place of "received"
- the readings in `design.md` "Readings of the standard" that D12 and D15
  don't already cover: the cut makes the empty draft Release before it
  pushes the tag; only a cut and a tag's build fail at a branch's 100th
  commit; commits since the branch point are first-parent; a tag from
  before adoption counts as published; `type=bump` needs green CI
- the three contradictions: a model pack may be cut again as `+N` from
  `main`; only version tags never move (`vX`, `vX.Y` and `beta` do); the
  steps for closing a release branch name whatever stages the repo has

### ⬜ m4 - Release branches

A hotfix, a store rejection and a release of an earlier candidate all work, on one kind of branch.

#### ⬜ s1 - [exec] `branch.py`, `branch.yml` and the cut's `at`
State: running session_01BNKwNZD6jqMfSP2DJjBdzs, since 2027-01-02 08:32 UTC

`branch.yml -f action=open|close`, from `main` or from the branch. Open
creates `release/<component>/vX.Y` at a tag (`latest` by default) and
refuses a second one. Close checks the release was promoted to `prod` and
the branch's PR merged, or that nothing was cut on the branch or all of it was withdrawn
(D14; its dry run lists the commits `main` lacks), merges that PR itself only when it is open, up to
date and green, and deletes the branch. `cut.py --at` takes a branch, a tag
or a commit, opens the branch itself when `main` has moved past, and on a
release branch tags the next patch, or with `--level build` the same
version again as `+N`, which it refuses once that version is used up
(D15).

#### ⬜ s2 - [exec] The locks and the refusals
State: running session_01BNKwNZD6jqMfSP2DJjBdzs, since 2027-01-02 08:32 UTC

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
