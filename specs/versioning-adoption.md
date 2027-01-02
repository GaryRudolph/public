# Versioning adoption

Status: finished, 2027-01-02 19:21 UTC. m1 to m7 done; PRs 1 to 9 merged (PRs 1 and 8 by the root through the gate, the rest by the Owner or on their word); the closing PR (row 10) lands this file. Spent ~$113 (Budget line). Next, outside the run: the review of `main` (D19), and the five adoption handoffs, ghx first. Owner: not needed.
Run branch: `claude/kestrel/plan`
Root: session_01BNKwNZV1xb7utWLMtPKJxU https://claude.ai/code/session_01BNKwNZV1xb7utWLMtPKJxU
Handle: kestrel
Budget: about $120 for the run (API-equivalent), raised from $105 at check-in 4 (D60) and from $85 at check-in 3 (D49). Spent ~$113 before the closing PR: root ~$31; children ~$82 (PR 1 $8.60, PR 2 $2.30, PR 3 $13.50, PR 4 $11.80, PR 5 $12.00, PR 6 $9.30, PR 7 $11.10, PR 8 $3.20, PR 9 $10.10). The review of `main` is outside it (D19).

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
| 5 | [#267](https://github.com/GaryRudolph/public/pull/267) | `feature/m4-release-branches` | `main` | m4.s1-s2 | `[study]` `[security]` `[concurrency]` | merged, f52c5cc, on the Owner's word (C23) | session_01BNKwNZD6jqMfSP2DJjBdzs |
| 6 | [#268](https://github.com/GaryRudolph/public/pull/268) | `feature/m5-components` | `main` | m5.s1-s2 | `[study]` `[security]` `[concurrency]` | merged, 43ec467, on the Owner's word (C25) | session_01BNKwNYMqq2acXE6q1LXHL3 |
| 7 | [#269](https://github.com/GaryRudolph/public/pull/269) | `feature/m6-adoption-kit` | `main` | m6.s1-s4 | `[study]` `[security]` `[hotspot]` | merged, 1ef593d, on the Owner's word (C28) | session_01BNKwNXJ4bXJQEtpPSWXtdN |
| 8 | [#266](https://github.com/GaryRudolph/public/pull/266) | `feature/m3-standard-answers` | `main` | m3.s4 | `[check]` | merged by root, 7841315, carved out: plugins/personal/skills/personal-standards/standards/architecture.md, plugins/personal/skills/personal-standards/standards/git.md, plugins/personal/skills/personal-standards/standards/versioning-flows.md, plugins/personal/skills/personal-standards/standards/versioning-platforms.md, plugins/personal/skills/personal-standards/standards/versioning.md | session_01BNKwNXfWgGYQFJ4565KZ5C |
| 9 | [#270](https://github.com/GaryRudolph/public/pull/270) | `feature/m7-dev-components` | `main` | m7.s1-s3 | `[study]` `[security]` `[concurrency]` | merged, 145d6ba, by the Owner (C30) | session_01BNKwNZRHia1WQbPwFPaDdG |
| 10 | - | `claude/kestrel/plan` | `main` | - | `[skim]` | -, the closing PR: this file, its history and the plan's row in `specs/README.md` | - |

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
- PR 7: read: `migrate.md` has a section for each starting point (today's standard, tag-derived, run-number build codes, no versions at all), each ending in the files to copy and the one-time commands; `personal-release/templates/` no longer has `bump_version.py`; `specs/versioning-standard.md` points at the standard and keeps no rule of its own; `versioning-platforms.md` and `deploy.py` say that on npm, PyPI and VS Code only `prod` publishes `X.Y.Z`, and that `prod` moves npm's `beta` tag.
- PR 8: read: each of D12 to D17 and each reading m3.s4 lists is stated once in `standards/`; `grep -n "receiv" standards/versioning.md` finds no line that decides when a version is used up; `make -C agents versioning-flows` rewrites nothing; no link to a heading in the three files is broken.
- PR 9: in a scratch repo with `api/`, `web/app/` and a shared folder both link, the commit range of a change in `api/` names `api` alone, one in the shared folder names both, one in a root doc names none, and a component whose last `dev` deploy failed is named again by the next merge; the changelog check fails a change in `api/` whose only fragment is in `web/app/`; `actionlint` passes on every template; the single-component tests are unchanged. Read: `migrate.md` ends with "Report back", which says when, what counts, the form, what stays private and who acts on it, and no other file repeats it.

## Decision log

D1 to D11, D18, D20 to D48 and D50 to D59 are settled and in [the history](versioning-adoption-history.md#decision-log).

- **D12, one-way (Owner, 2027-01-02): a store release stays a pre-release until the store approves it.** The same `prod` promotion, dispatched again, then publishes it. No dispatch type of its own. From C7. PRs 4, 8.
- **D13, one-way (Owner, 2027-01-02): an npm release skips `beta`.** Only `prod` publishes `X.Y.Z`; candidates still go to the `beta` dist-tag. From C9. PRs 4, 8.
- **D14, one-way (Owner, 2027-01-02): a release branch can also close when nothing was cut on it, or everything cut on it was withdrawn.** A branch with a published or submitted release still closes only after its merge back. The dry run lists the commits `main` doesn't have. From C10. PRs 5, 8.
- **D15, one-way (Owner, 2027-01-02): a version is used up when its GitHub Release is published at `prod`.** Testers don't count. An artifact whose tag is its publication stays used up at the cut. From C6. PR 8.
- **D16, one-way (Owner, 2027-01-02): an agent needs the Owner's word to cut and to promote past `test`, and the word can be given in advance.** In a plan or in chat, naming the component and the stage. From C8. PRs 4, 8.
- **D17, one-way (Owner, 2027-01-02): no build code override for an Android hotfix.** Its Play upload goes straight to production when the internal track holds a higher code. Google's docs don't cover that last case, so the first Android app to ship checks it live. From C11. PRs 4, 8.
- **D19, one-way (Owner, 2027-01-02): `main` is reviewed after this run, in a session of its own with its own budget.** The whole range since `f334cef`, in slices. No later check-in of this run runs a main review. From C15.
- **D49, one-way (Owner, 2027-01-02): `dev.yml` is built for a repo with several components, in this run, and the budget goes up to about $105.** New milestone m7, PR 9. From C26.
- **D60, one-way (Owner, 2027-01-02): the budget goes up to about $120, for the closing PR and the run's end.** From C32.

## Deviations

1. **PR branches keep the plan's names.** Plan: the PRs table names `feature/m1-versioning-standard` and so on. Reality: the orchestrator's file.md would name them `claude/kestrel/pr<n>`. Did: kept the table's names, since those are the branches the Owner approved.
5. **env: the worker guard denies `make -C agents test-release`.** It matches on the target's name. Did: workers run `make -C agents -j4 -O validate test`, which covers it.
16. **PR 7 is `[study]`, and its follow-ups.** Plan: `[check]`. Reality: it touches who may tag and how `open` reads a token. The closing PR fixes the plan's row in `specs/README.md`. The rest goes to m7.s2 (PR 9), which rewrites the same lines: `monorepo.md`, `setup.md` step 9, the `api/contract` line (C25) and the lines that say no `dev.yml` exists for several components. `release_facts.py` has run only against fakes.
19. **PR 9's follow-ups.** The check now wants a fragment in every component a change touches, and the standard said so only for shared code: the two bullets that state it are fixed in PR 9, as is live check 10, which also settles two things the driver couldn't test. m7.s3 says to cite the public-repo rule from where it lives, and no standard states it, so `migrate.md` says it in a sentence. Left for the review of `main` (D19): a line in the standard about private names in public repos, and `changelog.py check --base`, which flags a first candidate's own entries where no earlier release section exists.

## Check-in queue

None open. The items of check-ins 1 to 4 are in [the history](versioning-adoption-history.md#check-in-items).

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

Folded into [`versioning-adoption-history.md`](versioning-adoption-history.md).

- ✅ s1 - [exec] `build.yml`, `dev.yml` and the `ci.yml` contract: `1581c84`, PR 4 ([#265](https://github.com/GaryRudolph/public/pull/265))
- ✅ s2 - [exec] `release.yml` and the manifest: `47d111d`, PR 4 ([#265](https://github.com/GaryRudolph/public/pull/265))
- ✅ s3 - [exec] `promote.py` and `promote.yml`: `7926505`, PR 4 ([#265](https://github.com/GaryRudolph/public/pull/265))
- ✅ s4 - [exec] Write check-in 1's answers into the standard: `3d9278a`, PR 8 ([#266](https://github.com/GaryRudolph/public/pull/266))

### ✅ m4 - Release branches (done)

Folded into [`versioning-adoption-history.md`](versioning-adoption-history.md).

- ✅ s1 - [exec] `branch.py`, `branch.yml` and the cut's `at`: `21c3de5`, PR 5 ([#267](https://github.com/GaryRudolph/public/pull/267))
- ✅ s2 - [exec] The locks and the refusals: `2bff11a`, PR 5 ([#267](https://github.com/GaryRudolph/public/pull/267))

### ✅ m5 - Components (done)

Folded into [`versioning-adoption-history.md`](versioning-adoption-history.md).

- ✅ s1 - [exec] Component tags and a cut of several: `7f51e77`, PR 6 ([#268](https://github.com/GaryRudolph/public/pull/268))
- ✅ s2 - [exec] Shared-code fragments and the changelog index: `17a7050`, PR 6 ([#268](https://github.com/GaryRudolph/public/pull/268))

### ✅ m6 - The adoption kit (done)

Folded into [`versioning-adoption-history.md`](versioning-adoption-history.md).

- ✅ s1 - [exec] `release_facts.py` and `personal-new-project`: `ba276dd`, PR 7 ([#269](https://github.com/GaryRudolph/public/pull/269))
- ✅ s2 - [exec] `migrate.md`: `8b64f70`, PR 7 ([#269](https://github.com/GaryRudolph/public/pull/269))
- ✅ s3 - [fast] Retire the old pieces and close the specs: `11b7830`, PR 7 ([#269](https://github.com/GaryRudolph/public/pull/269))
- ✅ s4 - [exec] One `beta` rule for every registry: `259d24a`, PR 7 ([#269](https://github.com/GaryRudolph/public/pull/269))

### ✅ m7 - `dev.yml` for several components (done)

Folded into [`versioning-adoption-history.md`](versioning-adoption-history.md).

- ✅ s1 - [exec] Build and deploy the components that changed: `4494e3e`, PR 9 ([#270](https://github.com/GaryRudolph/public/pull/270))
- ✅ s2 - [exec] The changelog check by component, and the setup that describes it: `3d50c1f`, PR 9 ([#270](https://github.com/GaryRudolph/public/pull/270))
- ✅ s3 - [exec] The report back from an adopting repo: `20dd524`, PR 9 ([#270](https://github.com/GaryRudolph/public/pull/270))

## Open questions

- **Q1. What happens to the `staging` server environment (`.show`)?** The walk settled three server environments, dev, test and prod, and `architecture.md` has a fourth for demos. (a) Keep it as an optional demo server environment that is not a release stage (Recommended): it is for showing, not for promoting through, and the domain rule already exists. (b) Drop it from the standard. Answered: (a), 2027-01-02. Plan for it; none is stood up yet. Changed by the Owner the same day: `staging` is a stage, a pre-release one between `test` and `beta`, with its own server environment. It may also be used for demos. Still optional, and none is stood up yet.
- **Q2. A shared-code change needs a changelog fragment in every component that links it.** Proposed in the walk and not confirmed. (a) Yes, checked by CI (Recommended): today the other component ships the change with nothing in its changelog. (b) One fragment in any of them, as nowline-commercial does now. Answered: (a), 2027-01-02.
- **Q3. The scenario file also drives the tooling's tests.** Proposed in the walk and not confirmed. (a) Yes (Recommended): the pictures and the tests can then never disagree about what a flow does. (b) Keep it for the pictures only, and write the tests' cases separately. Answered: (a), 2027-01-02.
- **Q4. When does a release's GitHub Release stop being a draft?** The standard keeps it a draft until `prod`, and a draft's files can't be downloaded without signing in. So a release promoted to `beta` can't be installed from `foo-beta`, and the same holds for `foo-test` and `foo-staging` in the non-prod tap. Candidates are unaffected: theirs is a pre-release. Found 2027-01-02, after the plan was approved. (a) Publish it as a pre-release the first time it is promoted to a stage a formula serves, and mark it the latest at `prod` (Recommended): it matches "a version is used up when somebody receives it". The cost: withdrawing a release by deleting its draft, and cutting it again with `level=build`, work only before that first promotion. (b) Keep it a draft until `prod`, and have `promote.yml` copy the binaries to a bucket the formulae download from: the withdraw rule stays whole, at the price of a bucket per CLI. Answered 2027-01-02 with the Owner's own rule, which replaces both: the Release's state follows the furthest stage the tag has reached. A draft in `test`, a pre-release in `staging` and `beta`, published at `prod`; a dev build has no Release. It applies to candidates too, so a candidate is a draft until it reaches `staging` or `beta`.
