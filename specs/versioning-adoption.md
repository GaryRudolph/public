# Versioning adoption

Status: check-in, 2027-01-02 11:22 UTC. Check-in 3: every planned PR is built; PRs 5 (release branches), 6 (components) and 7 (adoption kit) are stacked and wait for the Owner. Next: the walk, the merges in that order, then the closing PR. Owner: needed, 0 items to walk.
Run branch: `claude/kestrel/plan`
Root: session_01BNKwNZV1xb7utWLMtPKJxU https://claude.ai/code/session_01BNKwNZV1xb7utWLMtPKJxU
Handle: kestrel
Budget: about $85 for the run (API-equivalent), raised from $50 at check-in 2 (D30). Spent ~$87, so it is crossed: C26 (root $18; children $69: PR 1 $8.60, PR 2 $2.30, PR 3 $13.50, PR 4 $11.80, PR 8 $3.20, PR 5 $12.00, PR 6 $9.30, PR 7 $8.20).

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
| 5 | [#267](https://github.com/GaryRudolph/public/pull/267) | `feature/m4-release-branches` | `main` | m4.s1-s2 | `[study]` `[security]` `[concurrency]` | ready, at eaf2192, waits for the Owner (C22, C23) | session_01BNKwNZD6jqMfSP2DJjBdzs |
| 6 | [#268](https://github.com/GaryRudolph/public/pull/268) | `feature/m5-components` | `feature/m4-release-branches` | m5.s1-s2 | `[study]` `[security]` `[concurrency]` | ready, at b330080, stacked on PR 5, waits for the Owner (C25) | session_01BNKwNYMqq2acXE6q1LXHL3 |
| 7 | [#269](https://github.com/GaryRudolph/public/pull/269) | `feature/m6-adoption-kit` | `feature/m5-components` | m6.s1-s4 | `[study]` `[security]` `[hotspot]` | ready, at a351148, stacked on PR 6, waits for the Owner (C28) | session_01BNKwNXJ4bXJQEtpPSWXtdN |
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
- PR 7: read: `migrate.md` has a section for each starting point (today's standard, tag-derived, run-number build codes, no versions at all), each ending in the files to copy and the one-time commands; `personal-release/templates/` no longer has `bump_version.py`; `specs/versioning-standard.md` points at the standard and keeps no rule of its own; `versioning-platforms.md` and `deploy.py` say that on npm, PyPI and VS Code only `prod` publishes `X.Y.Z`, and that `prod` moves npm's `beta` tag.
- PR 8: read: each of D12 to D17 and each reading m3.s4 lists is stated once in `standards/`; `grep -n "receiv" standards/versioning.md` finds no line that decides when a version is used up; `make -C agents versioning-flows` rewrites nothing; no link to a heading in the three files is broken.

## Decision log

D1 to D11, D18, D20 to D24 and D26 are settled and in [the history](versioning-adoption-history.md#decision-log).

- **D12, one-way (Owner, 2027-01-02): a store release stays a pre-release until the store approves it.** The same `prod` promotion, dispatched again, then publishes it. No dispatch type of its own. From C7. PRs 4, 8.
- **D13, one-way (Owner, 2027-01-02): an npm release skips `beta`.** Only `prod` publishes `X.Y.Z`; candidates still go to the `beta` dist-tag. From C9. PRs 4, 8.
- **D14, one-way (Owner, 2027-01-02): a release branch can also close when nothing was cut on it, or everything cut on it was withdrawn.** A branch with a published or submitted release still closes only after its merge back. The dry run lists the commits `main` doesn't have. From C10. PRs 5, 8.
- **D15, one-way (Owner, 2027-01-02): a version is used up when its GitHub Release is published at `prod`.** Testers don't count. An artifact whose tag is its publication stays used up at the cut. From C6. PR 8.
- **D16, one-way (Owner, 2027-01-02): an agent needs the Owner's word to cut and to promote past `test`, and the word can be given in advance.** In a plan or in chat, naming the component and the stage. From C8. PRs 4, 8.
- **D17, one-way (Owner, 2027-01-02): no build code override for an Android hotfix.** Its Play upload goes straight to production when the internal track holds a higher code. Google's docs don't cover that last case, so the first Android app to ship checks it live. From C11. PRs 4, 8.
- **D19, one-way (Owner, 2027-01-02): `main` is reviewed after this run, in a session of its own with its own budget.** The whole range since `f334cef`, in slices. No later check-in of this run runs a main review. From C15.
- **D25, reversible: an Android hotfix's bundle waits on the tag's GitHub Release, and the `prod` promotion uploads it.** D17 didn't say where it waits; the standard already keeps bundles there. Undo: cut the clause from the Android bullet in `versioning-platforms.md`. PR 8. Confirmed at check-in 2 (C18).
- **D27, one-way (Owner, 2027-01-02): a naming rule keeps store files out of a public Release.** A build names such an artifact `store-<something>`, and `release.py` checks nothing. From C17.
- **D28, one-way (Owner, 2027-01-02): on every registry only `prod` publishes `X.Y.Z`, and `prod` moves npm's `beta` tag to the release.** PyPI and VS Code follow D13. New step m6.s4, and a clause in PR 7's `Done when`. From C21. PR 7.
- **D29, one-way (Owner, 2027-01-02): the first repo that adopts this makes the three live checks.** `design.md` lists them, and they are the first step of that repo's handoff. From C19. `migrate.md` says so (m6.s2). PR 7.
- **D30, one-way (Owner, 2027-01-02): the budget goes up to about $85, and the run finishes the plan.** From C20.
- **D31, reversible: `cut.yml` and `branch.yml` share one concurrency group.** Neither runs under the other, and a third queued run replaces the one waiting. Undo: give `branch.yml` its own group. PR 5.
- **D32, reversible: any release not in `prod` is in flight, not only the newest, and a branch can't open while one the tag doesn't hold is.** Undo: narrow `github.in_flight`, drop the check in `Branch.plan_open`. PR 5.
- **D33, reversible: `close` refuses when the branch has commits past its merged PR's head, and when nothing was cut but its PR is open.** Undo: edit `Branch.plan_close`. PR 5.
- **D34, reversible: a cut on a release branch is the next patch even where `version.txt` is higher, skips a withdrawn number, and `+N` takes in the notes of a candidate cut on the branch.** A branch opened again at an earlier branch's tag doesn't count that tag as its own. Undo: edit `Cut.plan_in`, `Cut.nearest`. PR 5.
- **D35, reversible: `close` squash-merges a PR that passed `ci.yml` and that GitHub doesn't call blocked, conflicted, draft or unknown.** Undo: edit `Branch.ready`. PR 5.
- **D36, reversible: a candidate cut on `main` just before a branch opens doesn't reach `test` by itself.** The standard's wording. Undo: relax `Promote.require_unlocked`. PR 5.
- **D37, reversible: `release.json` maps shared code as `"shared": {folder: [components]}`, and refuses nested components, `.` beside others, and two names that give one environment name.** Undo: rename the key or drop the check in `read_config`. PR 6.
- **D38, reversible: the changelog check fails a fragment that sits outside every component, and the `no-changelog` label skips the shared-code check too.** Undo: edit `changelog.check`. PR 6.
- **D39, reversible: `promote.yml` queues per component with `queue: max`, so two promotions of one component can take turns stage by stage.** GitHub documents the setting: up to 100 wait. Undo: one `promote` group. PR 6.
- **D40, reversible: when a cut of more than three components fails after its first push, nothing is undone and the run prints the commands that finish it.** Undo: edit `Cut.push_rest`. PR 6.
- **D41, reversible: GitHub's one "latest" mark goes to whichever component published last.** Undo: none needed; a repo can switch it off. PR 6.
- **D42, reversible: `prod` moves npm's `beta` tag up to the release and never down**, so a hotfix on an old line can't pull the beta back. Undo: drop "up" in `versioning-platforms.md`, `deploy.py` and `design.md`. PR 7.
- **D43, reversible: the live checks of D29, now nine, are one list in `migrate.md`, and three of them run before anything is copied.** The rest need the templates in place, so they run on trial candidates before the first release. Undo: move the list back to `design.md`. PR 7.
- **D44, reversible: the version tag ruleset is part of `setup.md`, so new repos get it too.** A repo with rolling tags uses `v*.*.*`. Undo: move it to `migrate.md`. PR 7.
- **D45, reversible: `personal-new-project` always writes `release.json`, and asks for stages and artifacts in the one approval it already has.** Undo: ask separately. PR 7.
- **D46, reversible: `release_facts.py` imports the templates instead of reading tags its own way, and on a release branch counts from that branch's release.** Undo: edit the script. PR 7.
- **D47, reversible: the release skill keeps its by-hand flow for a repo that still has its own `bump_version.py`.** Undo: delete the two mentions once none does. PR 7.
- **D48, one-way (Owner, 2027-01-02): `cut.yml` and `branch.yml` run from `main` and from `release/**`.** Whoever can create such a branch can read the release App's key; the ruleset on `release/**` is what limits that. From C22. PR 5 stays as built.

## Deviations

1. **PR branches keep the plan's names.** Plan: the PRs table names `feature/m1-versioning-standard` and so on. Reality: the orchestrator's file.md would name them `claude/kestrel/pr<n>`. Did: kept the table's names, since those are the branches the Owner approved.
5. **env: the worker guard denies `make -C agents test-release`.** It matches on the target's name. Did: workers run `make -C agents -j4 -O validate test`, which covers it.
6. **Follow-ups from PRs 1 and 3 fold into later steps.** m3.s2 also confirms, from GitHub's docs, that a draft Release can name a tag not pushed yet and that an immutable pre-release can still become published. m3 settles `actionlint`'s complaint about `client-id` in `cut.yml`. m6.s1 also fixes `release_facts.py`, which finds the last tag by ancestry and counts candidates, and `personal-new-project`, which names only the Release and Changelog workflows. Did: each goes in its PR's prompt.
12. **PR 4's follow-ups.** `cut.yml` shares one concurrency group between dry runs and real cuts, so a dry run can replace a queued cut: PR 5 fixes it. `migrate.md` (m6.s2) tells an adopting repo to add a tag ruleset on `v*`, since anyone with write access can tag a commit and promote it. Cutting back the non-prod tap's history is dropped until a CLI uses that tap.
13. **PR 8's follow-ups go to m6.s3 (PR 7).** The subtitle of flow 2 in `flows.json` still says "Nobody received 0.2.1": reword it and regenerate. `design.md`'s "Readings of the standard" and "Received is Published" are in the standard now: trim them. The comment in `build.yml` on `store-<something>` gains D25's exception. m4.s1's text said "received" and now says "used up" (D15).
14. **PR 5's follow-ups.** m5.s1 (PR 6) makes the `prod` stage and the branch-name pattern work per component, and has `close` refuse a token that can't see drafts, which it reads as withdrawn. `migrate.md` (m6.s2, PR 7) adds three live checks to D29's: whether the App needs the Workflows permission, what `mergeable_state` reads while `branch.yml` runs on the head, and fetching `refs/pull/N/head`. Not built: `+N` from `main` for a model pack, which D26 allows and `cut.py` refuses, since `release.json` can't say that a repo is one. Trigger: the first model pack repo to adopt this.
15. **PR 6 is `[study]`, and its follow-ups.** Plan: `[check]`. Reality: it changes the tag and `release.json` contracts. Did: PR 7 waited for its review. m6.s1 (PR 7) also gives `branch.py open` the check `close` has for a token that can't see drafts. m6.s2 says that a renamed component's old tags can't be promoted, and adds two live checks: `generate-notes` refuses a read-only token, and a download URL with `%2F` in the tag works. `dev.yml` and `ci.yml`'s call of `build.yml` don't know components yet: C26.
16. **PR 7 is `[study]`, and its follow-ups.** Plan: `[check]`. Reality: it touches who may tag and how `open` reads a token. The closing PR fixes the plan's row in `specs/README.md`, `monorepo.md` (a repo with one shipping unit keeps its `version.txt` at the root, as `versioning.md` says) `setup.md` step 9 (when `release.json` is written, as D45), and `setup.md` "Several components", which gains a line: list `api/contract` under `shared` with its clients (C25). C26 (a) rewords the lines there and in `personal-new-project` that say no `dev.yml` exists for several components. `release_facts.py` has run only against fakes.

## Check-in queue

The items of check-ins 1 and 2 are in [the history](versioning-adoption-history.md#check-in-items).

### C22 Which branches may run the workflows that hold the release App's key?
Kind: decision
Rec: (a) `main` only: dispatch from `main` and name the branch with `at` (b) `main` and `release/**`, as built and as the standard says, with a ruleset on who may create such a branch
Outcome: decided: (b) `main` and `release/**`, as built and as the standard says
Note: Under (b) whoever can create a `release/x` branch can put their own workflow on it and read the key. A ruleset doesn't stop an agent that pushes as the Owner, who is on its bypass list. `cut.py --at` already cuts on a branch from `main`, and `branch.yml` runs from `main` too. (a) is rework in PR 5 before it merges: both workflows, `setup.md`, `design.md` and a line or two in `versioning.md`.

### C23 Merge PR 5, release branches ([#267](https://github.com/GaryRudolph/public/pull/267), `[study]` `[security]` `[concurrency]`)
Kind: merge
Rec: (a) merge, once C22's answer is in it (b) change something else first
Outcome: decided: (a) merge
Note:

### C25 Merge PR 6, components ([#268](https://github.com/GaryRudolph/public/pull/268), `[study]` `[security]` `[concurrency]`)
Kind: merge
Rec: (a) merge, after PR 5 and its restack (b) change something first
Outcome: decided: (a) merge, after PR 5 and its restack; the closing PR adds the contract line to `setup.md`
Note: The Owner: you can cut `api` without cutting `web/app` if nothing changed in the interface. That holds at any time; the line says to list `api/contract` under `shared` with the clients that use it, so a contract change needs a fragment in each.

### C28 Merge PR 7, the adoption kit ([#269](https://github.com/GaryRudolph/public/pull/269), `[study]` `[security]` `[hotspot]`)
Kind: merge
Rec: (a) merge, after PR 6 and its restack (b) change something first
Outcome: decided: (a) merge, after PR 6 and its restack
Note:

### C26 Build `dev.yml` for a repo with several components, and how far may the budget go?
Kind: decision
Rec: (a) yes, in a PR of its own, budget about $105 (b) leave it to the first repo with several components that adopts this, budget about $95
Outcome: decided: (a) build it now in a PR of its own, budget about $105
Note: The standard says `dev.yml` builds the components whose paths changed, from one path map that `ci.yml` reads too. The plan left that out. Until it exists, such a repo can cut, build and promote, but has no template for what a merge to `main` deploys. Spend is ~$87 of $85; the restacks and the closing PR are about $8 more either way, and this PR about $8. The same map would let the changelog check catch a change in `api/` whose only fragment is in `web/app/`, which passes today.

### C24 PR 5's small calls (D31 to D36)
Kind: decision
Rec: (a) keep them all as built (b) name the one to undo
Outcome: decided: (a) keep them all as built
Note:

### C27 PR 6's and PR 7's small calls (D37 to D47)
Kind: decision
Rec: (a) keep them all as built (b) name the one to undo
Outcome: decided: (a) keep them all as built
Note:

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

A hotfix, a store rejection and a release of an earlier candidate all work, on one kind of branch.

#### ✅ s1 - [exec] `branch.py`, `branch.yml` and the cut's `at` (done)
State: done `21c3de5`, PR 5. Open, close and `at`, with `+N`; review fixes in `eaf2192`.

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

#### ✅ s2 - [exec] The locks and the refusals (done)
State: done `2bff11a`, PR 5. The locks in `cut.py` and `promote.py`; flows 2, 4 and 5 pass.

`cut.py` refuses on `main` while the component has a release branch open,
and while its last release isn't promoted to `prod`; `promote.py` moves
only the branch's tags while one is open. Every refusal's summary names the
precondition and prints a prompt to hand an agent. `test_flows.py` passes
flows 2, 4 and 5.

### ✅ m5 - Components (done)

A repo with several components cuts and promotes each on its own, or several in one cut.

#### ✅ s1 - [exec] Component tags and a cut of several (done)
State: done `7f51e77`, PR 6. Also per-component `prod` and branch names, and `close` refusing a token that can't see drafts; review fixes in `b330080`.

`--component`, path-prefixed tags and branch names, `release.yml` reading
the component from the tag's prefix, and `--components "api:minor
web/app:patch"`: one commit, one tag each, tags pushed three at a time.

#### ✅ s2 - [exec] Shared-code fragments and the changelog index (done)
State: done `17a7050`, PR 6. The `shared` map in `release.json`, the check and the index template.

The changelog check reads a map of shared folders to the components that
link them and fails a shared change that lacks a fragment in any of them.
`changelog-index.md` is the root `CHANGELOG.md` a multi-component repo
copies.

### ✅ m6 - The adoption kit (done)

Everything a per-repo handoff needs to point at.

#### ✅ s1 - [exec] `release_facts.py` and `personal-new-project` (done)
State: done `ba276dd`, PR 7. Also `branch.py open` refusing a token that can't see drafts, and the version tag ruleset in `setup.md`; review fixes in `a351148`.

The facts script reports the new things: the labelled build string, the
last published release, a release in flight, an open release branch, what
each stage holds. `personal-new-project` scaffolds `version.txt`, the
workflow templates and, for a monorepo, the changelog index. It asks
which stages the project has (the default is `dev` and `prod`) and which
artifacts it ships, writes the repo's stage list where m2.s1's design note
puts it, and lists the GitHub environments to create, so a new repo is on
the standard from its first commit and never needs `migrate.md`.

#### ✅ s2 - [exec] `migrate.md` (done)
State: done `8b64f70`, PR 7; review fixes in `a351148`.

One section per starting point found in the audit (tradeoffs §3): a repo
on today's standard; a repo that derives versions from tags; a repo whose
build number is a CI run number and needs `build-offset.txt`; a repo with
no versions that deploys `main`; an app that uploads every flavor on every
merge. Each ends in the files to copy and the one-time commands.

#### ✅ s3 - [fast] Retire the old pieces and close the specs (done)
State: done `11b7830`, PR 7.

Remove `bump_version.py`. Shrink `specs/versioning-standard.md` to a
pointer at the standard. Set the tradeoffs doc's status to decided and
applied. Update `specs/README.md`, the skill and plugin READMEs, and
`AGENTS.md`'s docs table for the new standards files and templates.

#### ✅ s4 - [exec] One `beta` rule for every registry (done)
State: done `259d24a`, PR 7.

D28. Run `personal-mvb` on the change first. `versioning-platforms.md`: a
release promoted to `beta` publishes nothing on npm, PyPI or VS Code, whose
candidates still go there, and `prod` moves npm's `beta` dist-tag to the
release, so the beta is never behind it. The comment in `deploy.py` says the
same.

## Open questions

- **Q1. What happens to the `staging` server environment (`.show`)?** The walk settled three server environments, dev, test and prod, and `architecture.md` has a fourth for demos. (a) Keep it as an optional demo server environment that is not a release stage (Recommended): it is for showing, not for promoting through, and the domain rule already exists. (b) Drop it from the standard. Answered: (a), 2027-01-02. Plan for it; none is stood up yet. Changed by the Owner the same day: `staging` is a stage, a pre-release one between `test` and `beta`, with its own server environment. It may also be used for demos. Still optional, and none is stood up yet.
- **Q2. A shared-code change needs a changelog fragment in every component that links it.** Proposed in the walk and not confirmed. (a) Yes, checked by CI (Recommended): today the other component ships the change with nothing in its changelog. (b) One fragment in any of them, as nowline-commercial does now. Answered: (a), 2027-01-02.
- **Q3. The scenario file also drives the tooling's tests.** Proposed in the walk and not confirmed. (a) Yes (Recommended): the pictures and the tests can then never disagree about what a flow does. (b) Keep it for the pictures only, and write the tests' cases separately. Answered: (a), 2027-01-02.
- **Q4. When does a release's GitHub Release stop being a draft?** The standard keeps it a draft until `prod`, and a draft's files can't be downloaded without signing in. So a release promoted to `beta` can't be installed from `foo-beta`, and the same holds for `foo-test` and `foo-staging` in the non-prod tap. Candidates are unaffected: theirs is a pre-release. Found 2027-01-02, after the plan was approved. (a) Publish it as a pre-release the first time it is promoted to a stage a formula serves, and mark it the latest at `prod` (Recommended): it matches "a version is used up when somebody receives it". The cost: withdrawing a release by deleting its draft, and cutting it again with `level=build`, work only before that first promotion. (b) Keep it a draft until `prod`, and have `promote.yml` copy the binaries to a bucket the formulae download from: the withdraw rule stays whole, at the price of a bucket per CLI. Answered 2027-01-02 with the Owner's own rule, which replaces both: the Release's state follows the furthest stage the tag has reached. A draft in `test`, a pre-release in `staging` and `beta`, published at `prod`; a dev build has no Release. It applies to candidates too, so a candidate is a draft until it reaches `staging` or `beta`.
