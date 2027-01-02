# Versioning adoption

Status: check-in 4, 2027-01-02 19:15 UTC. PRs 1 to 9 merged. Next: the rest of the walk, then the closing PR. Owner: needed, 0 items to walk.
Run branch: `claude/kestrel/plan`
Root: session_01BNKwNZV1xb7utWLMtPKJxU https://claude.ai/code/session_01BNKwNZV1xb7utWLMtPKJxU
Handle: kestrel
Budget: about $105 for the run (API-equivalent), raised from $85 at check-in 3 (D49). Spent ~$89 as of its close (root ~$20; children $69: PR 1 $8.60, PR 2 $2.30, PR 3 $13.50, PR 4 $11.80, PR 8 $3.20, PR 5 $12.00, PR 6 $9.30, PR 7 $8.20). Since: PR 7 $11.10 in all, PR 9 $9.90 in all, root ~$29: ~$110, over the budget (C32).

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

D1 to D11, D18, D20 to D24, D26, D30 to D36 and D48 are settled and in [the history](versioning-adoption-history.md#decision-log).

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
- **D37, reversible: `release.json` maps shared code as `"shared": {folder: [components]}`, and refuses nested components, `.` beside others, and two names that give one environment name.** Undo: rename the key or drop the check in `read_config`. PR 6. Confirmed at check-in 3 (C27).
- **D38, reversible: the changelog check fails a fragment that sits outside every component, and the `no-changelog` label skips the shared-code check too.** Undo: edit `changelog.check`. PR 6. Confirmed at check-in 3 (C27).
- **D39, reversible: `promote.yml` queues per component with `queue: max`, so two promotions of one component can take turns stage by stage.** GitHub documents the setting: up to 100 wait. Undo: one `promote` group. PR 6. Confirmed at check-in 3 (C27).
- **D40, reversible: when a cut of more than three components fails after its first push, nothing is undone and the run prints the commands that finish it.** Undo: edit `Cut.push_rest`. PR 6. Confirmed at check-in 3 (C27).
- **D41, reversible: GitHub's one "latest" mark goes to whichever component published last.** Undo: none needed; a repo can switch it off. PR 6. Confirmed at check-in 3 (C27).
- **D42, reversible: `prod` moves npm's `beta` tag up to the release and never down**, so a hotfix on an old line can't pull the beta back. Undo: drop "up" in `versioning-platforms.md`, `deploy.py` and `design.md`. PR 7. Confirmed at check-in 3 (C27).
- **D43, reversible: the live checks of D29, now nine, are one list in `migrate.md`, and three of them run before anything is copied.** The rest need the templates in place, so they run on trial candidates before the first release. Undo: move the list back to `design.md`. PR 7. Confirmed at check-in 3 (C27).
- **D44, reversible: the version tag ruleset is part of `setup.md`, so new repos get it too.** A repo with rolling tags uses `v*.*.*`. Undo: move it to `migrate.md`. PR 7. Confirmed at check-in 3 (C27).
- **D45, reversible: `personal-new-project` always writes `release.json`, and asks for stages and artifacts in the one approval it already has.** Undo: ask separately. PR 7. Confirmed at check-in 3 (C27).
- **D46, reversible: `release_facts.py` imports the templates instead of reading tags its own way, and on a release branch counts from that branch's release.** Undo: edit the script. PR 7. Confirmed at check-in 3 (C27).
- **D47, reversible: the release skill keeps its by-hand flow for a repo that still has its own `bump_version.py`.** Undo: delete the two mentions once none does. PR 7. Confirmed at check-in 3 (C27).
- **D49, one-way (Owner, 2027-01-02): `dev.yml` is built for a repo with several components, in this run, and the budget goes up to about $105.** New milestone m7, PR 9. From C26.
- **D50, reversible: a repo whose only component is a folder needs no `--component`, and `changelog.py release` refuses to run where components are folders.** In PR 6's first report and description, but left out of C27. Undo: edit `Repo.pick`, or drop the check in `changelog.main`. PR 6.
- **D51, one-way (Owner, 2027-01-02): every adoption handoff evaluates this repo's standard, skill and templates, and ends in a report back that can be used to change them.** In their words: "change the handoffs, to evaluate changes to the public repo / standard / skill for this. My recommendation is to provide a handoff / report back that can be used to make changes". The procedure is `migrate.md` "Report back" (m7.s3), and the five handoffs on `claude/charming-galileo-y9bqez` cite it. PR 9.
- **D52, reversible: what a component's `dev` holds is a deployment record that `dev.py` writes after each deploy.** A failed deploy is named again by the next merge, and re-running an old run never lowers `dev`. Undo: drop `check` and `record`. PR 9.
- **D53, reversible: one component's failed build holds back no other's deploy, and deploys of one component queue with `queue: max`.** Undo: require the whole build, or drop the line. PR 9.
- **D54, reversible: changes are read commit by commit, so one that was later reverted still builds its component.** Undo: compare the two ends. PR 9.
- **D55, reversible: a pull request that changes only what a cut writes needs no fragment, in a repo with several components.** Undo: `needs_fragment` returns true. PR 9.
- **D56, reversible: such a repo requires one `builds` check, and not a check per component.** A component a pull request doesn't touch never reports its own. Undo: drop the job and `setup.md` step 8. PR 9.
- **D57, reversible: a `shared` key may name a lockfile, such as `uv.lock`.** A path in no component and under no `shared` key builds nothing, so the setup says to list it. Undo: refuse it again. PR 9.
- **D58, reversible: one `dev.yml` serves both kinds of repo.** One with several components deletes the top-level `concurrency` block, and one with a single component carries two permissions it doesn't use and builds on every merge as today. Undo: two templates. PR 9.
- **D59, reversible: live check 10 is new, and checks 8 to 10 fall to the first repo with several components.** Undo: edit `migrate.md`. PR 9.

## Deviations

1. **PR branches keep the plan's names.** Plan: the PRs table names `feature/m1-versioning-standard` and so on. Reality: the orchestrator's file.md would name them `claude/kestrel/pr<n>`. Did: kept the table's names, since those are the branches the Owner approved.
5. **env: the worker guard denies `make -C agents test-release`.** It matches on the target's name. Did: workers run `make -C agents -j4 -O validate test`, which covers it.
6. **Follow-ups from PRs 1 and 3 fold into later steps.** m3.s2 also confirms, from GitHub's docs, that a draft Release can name a tag not pushed yet and that an immutable pre-release can still become published. m3 settles `actionlint`'s complaint about `client-id` in `cut.yml`. m6.s1 also fixes `release_facts.py`, which finds the last tag by ancestry and counts candidates, and `personal-new-project`, which names only the Release and Changelog workflows. Did: each goes in its PR's prompt.
12. **PR 4's follow-ups.** `cut.yml` shares one concurrency group between dry runs and real cuts, so a dry run can replace a queued cut: PR 5 fixes it. `migrate.md` (m6.s2) tells an adopting repo to add a tag ruleset on `v*`, since anyone with write access can tag a commit and promote it. Cutting back the non-prod tap's history is dropped until a CLI uses that tap.
13. **PR 8's follow-ups go to m6.s3 (PR 7).** The subtitle of flow 2 in `flows.json` still says "Nobody received 0.2.1": reword it and regenerate. `design.md`'s "Readings of the standard" and "Received is Published" are in the standard now: trim them. The comment in `build.yml` on `store-<something>` gains D25's exception. m4.s1's text said "received" and now says "used up" (D15).
14. **PR 5's follow-ups.** m5.s1 (PR 6) makes the `prod` stage and the branch-name pattern work per component, and has `close` refuse a token that can't see drafts, which it reads as withdrawn. `migrate.md` (m6.s2, PR 7) adds three live checks to D29's: whether the App needs the Workflows permission, what `mergeable_state` reads while `branch.yml` runs on the head, and fetching `refs/pull/N/head`. Not built: `+N` from `main` for a model pack, which D26 allows and `cut.py` refuses, since `release.json` can't say that a repo is one. Trigger: the first model pack repo to adopt this.
15. **PR 6 is `[study]`, and its follow-ups.** Plan: `[check]`. Reality: it changes the tag and `release.json` contracts. Did: PR 7 waited for its review. m6.s1 (PR 7) also gives `branch.py open` the check `close` has for a token that can't see drafts. m6.s2 says that a renamed component's old tags can't be promoted, and adds two live checks: `generate-notes` refuses a read-only token, and a download URL with `%2F` in the tag works. `dev.yml` and `ci.yml`'s call of `build.yml` don't know components yet: C26.
16. **PR 7 is `[study]`, and its follow-ups.** Plan: `[check]`. Reality: it touches who may tag and how `open` reads a token. The closing PR fixes the plan's row in `specs/README.md`. The rest goes to m7.s2 (PR 9), which rewrites the same lines: `monorepo.md`, `setup.md` step 9, the `api/contract` line (C25) and the lines that say no `dev.yml` exists for several components. `release_facts.py` has run only against fakes.
17. **m7 and PR 9 are new.** Plan: six milestones, PRs 1 to 7, and nothing for the standard's line that `dev.yml` builds the components whose paths changed. Reality: the Owner chose to build it in this run (C26, D49). Did: added both, stacked on PR 7, which has had its review.

18. **m7.s3 is new, and the handoffs changed.** Plan: the per-repo handoffs follow this plan and stay out of it. Reality: the Owner asked mid-run for each to report back (D51). Did: added the step to PR 9, since PR 7's diff is approved, and edited the five handoffs on their own branch. They now start on PR 9's merge instead of PR 7's, ghx's has the live checks, and passbroker's has the two that need several components.

19. **PR 9's follow-ups.** The check now wants a fragment in every component a change touches, and the standard said so only for shared code: the two bullets that state it are fixed in PR 9, as is live check 10, which also settles two things the driver couldn't test. m7.s3 says to cite the public-repo rule from where it lives, and no standard states it, so `migrate.md` says it in a sentence. Left for the review of `main` (D19): a line in the standard about private names in public repos, and `changelog.py check --base`, which flags a first candidate's own entries where no earlier release section exists.

## Check-in queue

The items of check-ins 1 to 3 are in [the history](versioning-adoption-history.md#check-in-items).

### C30 Merge PR 9 (#270): `dev.yml` for several components, and the report back
Kind: merge
Rec: (a) merge at 9eaa059 (b) rework
Outcome: decided: merge
Note: Merged on GitHub from the Owner's account, 145d6ba, 19:12 UTC; neither the root nor the driver merged it. Holds up the closing PR and the five handoffs. The gate leaves it: `[study]`, risk tags, scripts and templates.

### C31 PR 9's smaller calls (D52 to D59)
Kind: decision
Rec: (a) keep them as built (b) name the one to undo
Outcome: decided: keep all eight
Note:

### C29 Two more small calls in PR 6 (D50)
Kind: decision
Rec: (a) keep them as built (b) name the one to undo
Outcome: decided: keep both
Note: PR 6 merged on C25 with these in it; C27 listed the rest.

### C32 The budget: ~$110 spent against about $105
Kind: decision
Rec: (a) raise it to about $120, for the closing PR and the run's end (b) stop after PR 9, and leave the closing PR out
Outcome: decided: raise it to about $120 and finish
Note: The review of `main` is outside this budget (D19).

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

### ✅ m7 - `dev.yml` for several components (done)

A merge to `main` in a repo with several components builds and deploys only
the ones it touched. Added at check-in 3 (D49).

#### ✅ s1 - [exec] Build and deploy the components that changed (done)
State: done `4494e3e`, PR 9. The new `dev.py`; review fixes in `5aba5f1`.

What a component is made of is already in `release.json`: its own folder, and
each folder under `shared` that lists it. One function in the scripts reads
that map and says which components a range of commits touches; `dev.yml`,
`ci.yml`'s call of `build.yml` and the changelog check all use it, and
`release.json` gets no new key. `build.yml` takes a component and names its
artifact for it. `dev.yml` runs the build and the deploy once per touched
component, each in that component's `dev` GitHub environment (`api-dev`) and
its own concurrency group. The range starts at the commit that component last
deployed to `dev`, not at the push's `before`: a run that failed, or that a
newer one replaced while it waited, must not lose its changes. A component
never deployed counts as touched, one with no `dev` stage is built by no
merge, and a merge that touches none deploys nothing and passes. A repo with one
component at its root behaves exactly as it does now.

#### ✅ s2 - [exec] The changelog check by component, and the setup that describes it (done)
State: done `3d50c1f`, PR 9; review fixes in `5aba5f1`, text fixes in `9eaa059` (Deviation 19).

A change inside a component's folder needs a fragment in that component, as
a shared change already does in each that links it; `no-changelog` still skips
both. `setup.md` "Several components" says how to set up `dev.yml` and
`ci.yml`, and that `api/contract` goes under `shared` with the clients that use it
(C25). `migrate.md` and `personal-new-project` lose the lines that say no
`dev.yml` exists for such a repo. Also from Deviation 16: `monorepo.md` says a
repo with one shipping unit keeps its `version.txt` at the root, and
`setup.md` step 9 says when `release.json` is written, as D45 has it.

#### ✅ s3 - [exec] The report back from an adopting repo (done)
State: done `20dd524`, PR 9.

Every handoff that adopts this standard ends by saying what the repo showed
about the standard, the skill and the templates, in a form a session here can
act on (D51). `migrate.md` gains a last section, "Report back", and is the
only place that says how; each handoff cites it. It says:

- The adopting session changes nothing in this repo. It works around what
  doesn't fit, and reports it.
- When: once the adoption PR is merge-ready, and finished when the trial
  candidates have run. For a plan, at the end of its run. A finding that would
  hit the next repo too is reported as soon as it is found.
- What counts: a live check that came out wrong, a template changed outside
  its fill-in places, a rule that didn't fit or that two places state
  differently, a step in `migrate.md` that was missing, wrong or out of order,
  and a guess the session had to make.
- Each finding is one row: the file and section here, what happened and the
  evidence, its kind (standard, skill, template or guide), the change it
  proposes, and whether it blocks the next repo.
- The form: a prompt for a session on this repo, with the header of
  `session-handover.md` and the rows in it, printed in chat and kept in the
  adoption PR's description, where the next repo reads what blocks it. With
  nothing to change it is one line, plus the live checks' answers.
- This repo is public, so a private repo's code, names and data stay out of
  the rows. They describe the shape instead ("a repo with two web
  components").
- The session that gets the prompt checks each row against `main`, scores a
  rule change with `personal-mvb`, and asks the Owner which to make. A row that
  blocks the next repo is merged before that repo starts.

"The first repo" section points to it for a wrong live check, and says that
checks 8 and 9 fall to the first repo with several components. The same
section of `migrate.md` on today's standard says a hand-edited `Unreleased`
moves to fragments, while `setup.md` says to leave it for the next cut to fold
in: `setup.md` is right, and `migrate.md` says the same.

`personal-mvb`, run on this proposal: keep, goals 1 and 3. Agents don't do it
unasked: in the retro of 2026-12-11 the Owner had to ask mid-session for a
prompt to update the standards, and this tooling has only ever run against
fakes. It costs the Owner one paste per repo, and none when there is nothing to
change. The public-repo rule is cited from where it lives, not restated.

## Open questions

- **Q1. What happens to the `staging` server environment (`.show`)?** The walk settled three server environments, dev, test and prod, and `architecture.md` has a fourth for demos. (a) Keep it as an optional demo server environment that is not a release stage (Recommended): it is for showing, not for promoting through, and the domain rule already exists. (b) Drop it from the standard. Answered: (a), 2027-01-02. Plan for it; none is stood up yet. Changed by the Owner the same day: `staging` is a stage, a pre-release one between `test` and `beta`, with its own server environment. It may also be used for demos. Still optional, and none is stood up yet.
- **Q2. A shared-code change needs a changelog fragment in every component that links it.** Proposed in the walk and not confirmed. (a) Yes, checked by CI (Recommended): today the other component ships the change with nothing in its changelog. (b) One fragment in any of them, as nowline-commercial does now. Answered: (a), 2027-01-02.
- **Q3. The scenario file also drives the tooling's tests.** Proposed in the walk and not confirmed. (a) Yes (Recommended): the pictures and the tests can then never disagree about what a flow does. (b) Keep it for the pictures only, and write the tests' cases separately. Answered: (a), 2027-01-02.
- **Q4. When does a release's GitHub Release stop being a draft?** The standard keeps it a draft until `prod`, and a draft's files can't be downloaded without signing in. So a release promoted to `beta` can't be installed from `foo-beta`, and the same holds for `foo-test` and `foo-staging` in the non-prod tap. Candidates are unaffected: theirs is a pre-release. Found 2027-01-02, after the plan was approved. (a) Publish it as a pre-release the first time it is promoted to a stage a formula serves, and mark it the latest at `prod` (Recommended): it matches "a version is used up when somebody receives it". The cost: withdrawing a release by deleting its draft, and cutting it again with `level=build`, work only before that first promotion. (b) Keep it a draft until `prod`, and have `promote.yml` copy the binaries to a bucket the formulae download from: the withdraw rule stays whole, at the price of a bucket per CLI. Answered 2027-01-02 with the Owner's own rule, which replaces both: the Release's state follows the furthest stage the tag has reached. A draft in `test`, a pre-release in `staging` and `beta`, published at `prod`; a dev build has no Release. It applies to candidates too, so a candidate is a draft until it reaches `staging` or `beta`.
