# Versioning adoption: history

Finished milestones folded out of [`versioning-adoption.md`](versioning-adoption.md) at its check-ins. Ids are the run's own.

## Steps

### ✅ m1 - The standard, in force (done)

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

### ✅ m2 - A cut, for one component on `main` (done)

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

## Decision log

- **D1, reversible: PR 2 keeps its own paragraph on the pictures in `versioning-flows.md` at its restack.** PR 1's wording says the pictures are still to come, and PR 2 is the PR that brings them. Undo: edit the paragraph. PR 2. Confirmed at check-in 1.
- **D2, reversible: the stale-picture check compares with the working tree, not `HEAD`.** A developer sees the failure before committing. Undo: compare with `git show HEAD:` in `flows.py`. PR 2. Confirmed at check-in 1.
- **D3, reversible: the picture generator writes only the SVGs that changed.** Undo: drop the `continue` in `flows.py`. PR 2. Confirmed at check-in 1.
- **D4, reversible: `standards/versioning-flows/` has no README of its own.** `versioning-flows.md` beside it says what the folder is. Undo: add one. PR 2. Confirmed at check-in 1.
- **D5, reversible: the cut makes the empty draft GitHub Release, before it pushes the tag.** The spec has `release.yml` make it. Made by the cut, a cut tag with no Release can only mean withdrawn. Undo: make it in `release.yml` and drop the "withdrawn" state. PR 3. Confirmed at check-in 1.
- **D6, reversible: how the tooling reads the standard where it is silent or says two things.** `design.md` "Readings of the standard": `prod` is reached at store submission and the Release publishes later; "received" means published; only a cut and a tag's build fail at the 100th branch commit; commits since the branch point are first-parent; a tag from before adoption counts as published; `type=bump` needs green CI. Undo: edit that table and the code it names, before PR 4 builds on it. PR 3. Confirmed at check-in 1.
- **D7, reversible: a repo's stages, its automatic stage and `tag_publishes` live in `.github/release.json`.** A file the Shape section lacks. Workflow `env` can't be read by a script, and GitHub's environment list has no order. Undo: move the keys. PR 3. Confirmed at check-in 1.
- **D8, reversible: cut.py's smaller calls.** Without `promote.yml` the summary names only what exists; an undated changelog section is a candidate's only when no release tag has it; `changelog.py` skips nested worktrees and submodules; `cut.yml` reads the App's `RELEASE_APP_CLIENT_ID` and `RELEASE_APP_PRIVATE_KEY`; `bump_version.py` and the old `release.yml` stay until later PRs, with the docs saying not to copy them. Undo: each is one function or one setup line, named in PR 3's description. PR 3. Confirmed at check-in 1.
- **D9, reversible: the standard is three files.** `versioning.md`, `versioning-platforms.md` and `versioning-flows.md`, as m1.s2 proposed. Undo: concatenate them and retarget the links. PR 1. Confirmed at check-in 1.
- **D10, reversible: wording edits on rules the Owner decided.** Deduplication only, but for one: a release branch can cut while its own release isn't in `prod`, which flow 2's `+2` needs and the draft's lock forbade. Undo: revert that sentence. PR 1. Confirmed at check-in 1.
- **D11, reversible: what the rewrite kept and dropped from the old file.** Kept though the draft left them out: the crates, Maven, Linux and Windows tables, ops two versions, universal links per flavor, crash reporter fields, the build header, the health surface, and that a consumer pins the contract tag. Dropped: the Gradle and TypeScript sketches, the CI run-number fallback, GitLab `GIT_DEPTH`, the design-principles prose, and a `prod`-only-on-my-word line in `core.md` that the standard and the skill already carry. Undo: restore from `b8c7bfd`. PR 1. Confirmed at check-in 1.
- **D18, one-way (Owner, 2027-01-02): one prose PR writes the readings, the three contradictions and the walk's answers into the standard.** From C4. PR 8.
- **D20, reversible: `promote.yml` takes a `forward_only` input, which `release.yml` sets.** A late or re-run release build can't roll a stage back. Undo: drop the input. PR 4. Confirmed at check-in 2 (C18).
- **D21, reversible: a higher published release holds every stage's pointers, `foo-test` included.** Undo: drop the check in `Promote.newer`. PR 4. Confirmed at check-in 2 (C18).
- **D22, reversible: a build a store still has before `prod`, as in TestFlight's external review, is recorded `submitted` and doesn't hold `prod` back.** Undo: refuse it in `Promote.apply`. PR 4. Confirmed at check-in 2 (C18).
- **D23, reversible: one promote job per stage, each in its own GitHub environment, with a tap written by an App token from that environment.** A stage's job sees only its own secrets. Undo: one job and repo secrets. PR 4. Confirmed at check-in 2 (C18).
- **D24, reversible: `actionlint` is pinned in this repo's CI and its `client-id` messages are ignored for `cut.yml`, `dev.yml` and `promote.yml`.** 1.7.12, the newest, doesn't know the input. Undo: drop the ignores when a release does. PR 4. Confirmed at check-in 2 (C18).
- **D26, reversible: cut steps 1, 3 and 7 let a model pack be cut again as `+N` from `main`, and never lower `version.txt`.** Undo: revert those sentences with the `build` bullet. PR 8. Confirmed at check-in 2 (C18).
- **D30, one-way (Owner, 2027-01-02): the budget goes up to about $85, and the run finishes the plan.** From C20.
- **D31, reversible: `cut.yml` and `branch.yml` share one concurrency group.** Neither runs under the other, and a third queued run replaces the one waiting. Undo: give `branch.yml` its own group. PR 5. Confirmed at check-in 3 (C24).
- **D32, reversible: any release not in `prod` is in flight, not only the newest, and a branch can't open while one the tag doesn't hold is.** Undo: narrow `github.in_flight`, drop the check in `Branch.plan_open`. PR 5. Confirmed at check-in 3 (C24).
- **D33, reversible: `close` refuses when the branch has commits past its merged PR's head, and when nothing was cut but its PR is open.** Undo: edit `Branch.plan_close`. PR 5. Confirmed at check-in 3 (C24).
- **D34, reversible: a cut on a release branch is the next patch even where `version.txt` is higher, skips a withdrawn number, and `+N` takes in the notes of a candidate cut on the branch.** A branch opened again at an earlier branch's tag doesn't count that tag as its own. Undo: edit `Cut.plan_in`, `Cut.nearest`. PR 5. Confirmed at check-in 3 (C24).
- **D35, reversible: `close` squash-merges a PR that passed `ci.yml` and that GitHub doesn't call blocked, conflicted, draft or unknown.** Undo: edit `Branch.ready`. PR 5. Confirmed at check-in 3 (C24).
- **D36, reversible: a candidate cut on `main` just before a branch opens doesn't reach `test` by itself.** The standard's wording. Undo: relax `Promote.require_unlocked`. PR 5. Confirmed at check-in 3 (C24).
- **D48, one-way (Owner, 2027-01-02): `cut.yml` and `branch.yml` run from `main` and from `release/**`.** Whoever can create such a branch can read the release App's key; the ruleset on `release/**` is what limits that. From C22. PR 5 stays as built.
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
- **D50, reversible: a repo whose only component is a folder needs no `--component`, and `changelog.py release` refuses to run where components are folders.** In PR 6's first report and description, but left out of C27. Undo: edit `Repo.pick`, or drop the check in `changelog.main`. PR 6. Confirmed at check-in 4 (C29).
- **D51, one-way (Owner, 2027-01-02): every adoption handoff evaluates this repo's standard, skill and templates, and ends in a report back that can be used to change them.** In their words: "change the handoffs, to evaluate changes to the public repo / standard / skill for this. My recommendation is to provide a handoff / report back that can be used to make changes". The procedure is `migrate.md` "Report back" (m7.s3), and the five handoffs on `claude/charming-galileo-y9bqez` cite it. PR 9.
- **D52, reversible: what a component's `dev` holds is a deployment record that `dev.py` writes after each deploy.** A failed deploy is named again by the next merge, and re-running an old run never lowers `dev`. Undo: drop `check` and `record`. PR 9. Confirmed at check-in 4 (C31).
- **D53, reversible: one component's failed build holds back no other's deploy, and deploys of one component queue with `queue: max`.** Undo: require the whole build, or drop the line. PR 9. Confirmed at check-in 4 (C31).
- **D54, reversible: changes are read commit by commit, so one that was later reverted still builds its component.** Undo: compare the two ends. PR 9. Confirmed at check-in 4 (C31).
- **D55, reversible: a pull request that changes only what a cut writes needs no fragment, in a repo with several components.** Undo: `needs_fragment` returns true. PR 9. Confirmed at check-in 4 (C31).
- **D56, reversible: such a repo requires one `builds` check, and not a check per component.** A component a pull request doesn't touch never reports its own. Undo: drop the job and `setup.md` step 8. PR 9. Confirmed at check-in 4 (C31).
- **D57, reversible: a `shared` key may name a lockfile, such as `uv.lock`.** A path in no component and under no `shared` key builds nothing, so the setup says to list it. Undo: refuse it again. PR 9. Confirmed at check-in 4 (C31).
- **D58, reversible: one `dev.yml` serves both kinds of repo.** One with several components deletes the top-level `concurrency` block, and one with a single component carries two permissions it doesn't use and builds on every merge as today. Undo: two templates. PR 9. Confirmed at check-in 4 (C31).
- **D59, reversible: live check 10 is new, and checks 8 to 10 fall to the first repo with several components.** Undo: edit `migrate.md`. PR 9. Confirmed at check-in 4 (C31).

## Deviations

2. **PR 1 and PR 2 are a plain chain, not a GitHub native stack.** Plan: prs.md "Stacks" item 9 makes any stack native. Reality: PR 1 is minutes from merge, and a native stack would have GitHub rewrite PR 2's branch while PR 3 is being built on it. Did: left the pair plain, so PR 2 restacks with `restack.py`; the root makes the stack native from PR 2 up when PR 3 opens.
3. **The cut writes to GitHub from m2.** Plan: `github.py` is only what the three scripts share, and m2 pushes a tag. Reality: the cut also makes the draft Release (D5), so `github.py` starts in PR 3. Did: accepted it.
4. **PR 1's driver went quiet.** Plan: it reports merge-ready. Reality: it ended its turn at 06:13 UTC waiting for CI and no event woke it when CI passed. Did: asked it to check and report.
7. **No main review at check-in 1.** Plan: checkin.md runs an incremental review of `main` first. Reality: the last logged review ends at `f334cef`, so the range is 51 commits and about 17,000 changed lines, one commit of it this run's, and the review skill splits a range that size only on the Owner's yes. Did: queued it as C15. PR 1 had its own `/code-review`.
8. **PRs 2 and 3 stay a plain chain for now.** Plan: Deviation 2 made the stack native once PR 3 opened. Reality: PR 4 is being built on PR 3's branch, and a native stack would rewrite that branch when PR 2 merges. Did: restack with `restack.py` instead.
9. **C12 withdrawn from the check-in queue.** Plan: ask whether contracts get their `vN.x` hotfix names back, since PR 1's audit found no decision behind dropping them. Reality: the draft the Owner approved in #261 lists the change ("The name stays `v2`. The contract's document carries `2.1.0`", `specs/versioning-standard.md`). Did: kept the merged wording and asked nothing. C5, C13 and C14 were folded into C1 and C4 before the walk.
10. **PR 8 and step m3.s4 added.** Plan: seven PRs. Reality: check-in 1 decided changes to the merged standard (D18). Did: a prose PR of its own off `main`, limited to `standards/`, since PR 4 holds `personal-release/`. PR 4 takes the walk's answers that fall in its files.
11. **`release.py` and `deploy.py` are templates of their own.** Plan: the Shape section lists neither. Reality: `release.yml`'s logic is testable only as a script, and the deploy hook m3.s3 asks for needs a file the repo fills in. Did: accepted both.
6. **Follow-ups from PRs 1 and 3 fold into later steps.** m3.s2 also confirms, from GitHub's docs, that a draft Release can name a tag not pushed yet and that an immutable pre-release can still become published. m3 settles `actionlint`'s complaint about `client-id` in `cut.yml`. m6.s1 also fixes `release_facts.py`, which finds the last tag by ancestry and counts candidates, and `personal-new-project`, which names only the Release and Changelog workflows. Did: each goes in its PR's prompt.
12. **PR 4's follow-ups.** `cut.yml` shares one concurrency group between dry runs and real cuts, so a dry run can replace a queued cut: PR 5 fixes it. `migrate.md` (m6.s2) tells an adopting repo to add a tag ruleset on `v*`, since anyone with write access can tag a commit and promote it. Cutting back the non-prod tap's history is dropped until a CLI uses that tap.
13. **PR 8's follow-ups go to m6.s3 (PR 7).** The subtitle of flow 2 in `flows.json` still says "Nobody received 0.2.1": reword it and regenerate. `design.md`'s "Readings of the standard" and "Received is Published" are in the standard now: trim them. The comment in `build.yml` on `store-<something>` gains D25's exception. m4.s1's text said "received" and now says "used up" (D15).
14. **PR 5's follow-ups.** m5.s1 (PR 6) makes the `prod` stage and the branch-name pattern work per component, and has `close` refuse a token that can't see drafts, which it reads as withdrawn. `migrate.md` (m6.s2, PR 7) adds three live checks to D29's: whether the App needs the Workflows permission, what `mergeable_state` reads while `branch.yml` runs on the head, and fetching `refs/pull/N/head`. Not built: `+N` from `main` for a model pack, which D26 allows and `cut.py` refuses, since `release.json` can't say that a repo is one. Trigger: the first model pack repo to adopt this.
15. **PR 6 is `[study]`, and its follow-ups.** Plan: `[check]`. Reality: it changes the tag and `release.json` contracts. Did: PR 7 waited for its review. m6.s1 (PR 7) also gives `branch.py open` the check `close` has for a token that can't see drafts. m6.s2 says that a renamed component's old tags can't be promoted, and adds two live checks: `generate-notes` refuses a read-only token, and a download URL with `%2F` in the tag works. `dev.yml` and `ci.yml`'s call of `build.yml` don't know components yet: C26.
17. **m7 and PR 9 are new.** Plan: six milestones, PRs 1 to 7, and nothing for the standard's line that `dev.yml` builds the components whose paths changed. Reality: the Owner chose to build it in this run (C26, D49). Did: added both, stacked on PR 7, which has had its review.
18. **m7.s3 is new, and the handoffs changed.** Plan: the per-repo handoffs follow this plan and stay out of it. Reality: the Owner asked mid-run for each to report back (D51). Did: added the step to PR 9, since PR 7's diff is approved, and edited the five handoffs on their own branch. They now start on PR 9's merge instead of PR 7's, ghx's has the live checks, and passbroker's has the two that need several components.

## Check-in items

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
Outcome: decided: after this run, in a session of its own, the whole range in slices
Note: The range is `f334cef..e49d1ea`, 51 commits, 50 of them from before this run.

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
