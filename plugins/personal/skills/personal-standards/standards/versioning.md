# Versioning Standards

How a version is numbered, cut, built and promoted. Platform fields, app
flavors, grammars and model packs are
[versioning-platforms.md](versioning-platforms.md); the worked flows are
[versioning-flows.md](versioning-flows.md).

Contents: [Words](#words) · [Two regimes](#two-regimes) · [Version and build](#version-and-build) · [Stages](#stages) · [Cut](#cut) · [Release](#release) · [Promote](#promote) · [When something fails](#when-something-fails) · [Components](#components) · [Release branches](#release-branches) · [Workflows](#workflows)

## Words

"Environment" means three things, so it is never written bare.

| Term | Means | Values |
| --- | --- | --- |
| Stage | Where a build is in its life | `dev`, `test`, `staging`, `beta`, `prod` |
| Server environment | Where servers and data run: a cloud project and a domain | dev, test, staging, prod |
| GitHub environment | The GitHub Actions settings object that holds a job's secrets and deploy rules | One per component and stage, such as `api-prod` (`prod` in a repo with one component), plus `release`, which holds the cut's App token |

The server environments and their domains are defined in
[Environment Domains](architecture.md#environment-domains), which takes
precedence over anything said about them here, the flavors' bundle IDs
included.

## Two regimes

**Why:** a contract's consumers care about one thing, whether it broke, and a shipped artifact's users need to know which of two builds is newer. One number can't serve both, so each gets the scheme that answers its question.

Pick the regime by what is being versioned. The two coexist: a service at
`2.4.1` serves `/api/v1` and writes `example v3` files.

| Regime | Use for | Format |
| --- | --- | --- |
| 1. Integer major | What consumers code or store data against: URL API paths, wire and RPC schemas, file formats, database and index formats, a model's embedding space | `v1`, `v2` |
| 2. SemVer 2.0 | What ships: service images, apps, CLIs, packages, extensions, actions, infra roots, model packs | `MAJOR.MINOR.PATCH`, tagged `vMAJOR.MINOR.PATCH` |

- **A contract bumps only when it breaks**, and the new major ships beside
  the old one, which keeps serving until its consumers have moved
- **The integer is a SemVer major with the rest left off the name.**
  Consumers address the major and nothing else. The contract's own document
  may carry the full version, with its major equal to the name: an OpenAPI
  `info.version: 1.3.0` behind `/api/v1`. Minor and patch never appear in a
  path, a header or a file's version line
- **A contract is not a tag.** It lives where it is exposed (a path segment,
  a [`{Product}-Version` header](architecture.md#custom-headers), never `X-`,
  a line in the file, a pack id) and the artifact that implements it is tagged
  under Regime 2. A consumer pins the release tag the contract came from

## Version and build

```text
0.2.0+91c3e5a (146000)              the release v0.2.0
0.2.1-debug+abc1234 (147600)        a local build of that commit on main
0.2.1-debug+abc1234.dirty (147600)  the same, with uncommitted changes
0.2.1-dev+abc1234 (147600)          dev.yml's build of it, in the dev stage
0.2.1-rc.1+def5678 (148000)         the candidate v0.2.1-rc.1
0.2.1-rc.2+0a1b2c3 (148400)         the candidate v0.2.1-rc.2
0.2.1+7d8e9f0 (148500)              the release v0.2.1
```

### Version

**Why:** anyone holding a build (a tester, a support thread, the Owner at 1am) should be able to tell what it is from the string alone: which release it is or is heading for, and whether it came from a laptop, from `main`, from a candidate or from the real release.

- **`MAJOR`** breaks the public API, CLI or schema. **`MINOR`** adds,
  compatibly. **`PATCH`** fixes. On `0.x` a minor may break: say so in the
  changelog. Always three numbers: `0.2.0`, never `0.2` or `0.2.1.1`
- **`version.txt` holds the version `main` is working toward**, as plain
  `X.Y.Z`. A release cut leaves it at the next patch, and a cut at a higher
  level raises it. Two things write it: `cut.yml`, and the PR that brings a
  [release branch](#release-branches) back. A repo adopting this sets it once
  by hand
- **That version is a working target, not a promise.** What has merged
  decides the real number at the cut, so builds that read `0.2.1-dev` can be
  followed by `0.3.0-rc.1`, and nothing sorts wrong. To have dev builds read
  the higher number sooner, [raise it](#raising-the-working-version)
- **The label comes from who built it**, never from `version.txt`:

  | Built by | Label | Reads |
  | --- | --- | --- |
  | A local build, an IDE, a pull request's CI build | `-debug` | `0.2.1-debug` |
  | `dev.yml`, from a merge to `main` | `-dev` | `0.2.1-dev` |
  | `release.yml`, from a candidate tag | `-rc.N` | `0.2.1-rc.1` |
  | `release.yml`, from a release tag | none | `0.2.1` |

- **`-dev` means the pipeline built it for the `dev` stage.** Nothing else
  carries it. `-debug` means the pipeline didn't build it for a stage,
  whatever the build configuration: a release-configuration binary built
  on a laptop still reads `-debug`. The label says who built it; `.dirty`
  says whether the source matched the commit
- **They sort the way they happened**: `0.2.0` < `0.2.1-debug` <
  `0.2.1-dev` < `0.2.1-rc.1` < `0.2.1-rc.2` < `0.2.1`. Builds that share
  a label are ordered among themselves by build code
- **Three labels only.** No `-alpha` or `-beta`: a dev build is the
  alpha, and beta is a stage a candidate is promoted to. Never a letter run
  onto the version (`0.2.1b` isn't SemVer)

### Build

**Why:** the stores want an integer that only rises, and a person wants to find the exact commit. The build code is the first, the SHA the second, and the code leaves gaps so a hotfix fits between a release and `main`'s next build.

- **`+<sha>`** is the short commit, as SemVer build metadata. It appears
  where a person reads the version, never in a registry or store identity
  field
- **`.dirty`** is added by the build when `git status --porcelain` isn't
  empty. Nobody types it, and CI never shows it
- **`<buildCode>`** is the commit count with room for a line: the count at
  the point the branch left `main`, times 100, plus the first-parent commits
  on the branch since, so a merge counts once. On `main` that is the count
  times 100. A branch's builds so sit above the release they fix and below
  `main`'s next build, and no two builds that are cut share a number. A
  branch has room for 99 commits: a cut and a tag's build fail on its 100th,
  saying to bring the branch back and cut from `main`. A `-debug` build
  doesn't fail
- **`build-offset.txt`**, when a repo has one, is added to it, so a repo can
  adopt the scheme above a number its store record already holds
- **Full history in CI**: `fetch-depth: 0` on every checkout that computes
  a build code
- **Baked in at build time**, never read from git or the server at runtime,
  so the answer is the artifact's own
- **An IDE build computes it too.** Pressing Run in Xcode or Android Studio
  doesn't go through make, so the project has a build phase (a Run Script
  phase, a Gradle task) that writes the same constants from git. It is
  always a `-debug` build
- **Shown where a person can reach it**:

  | Artifact | Where |
  | --- | --- |
  | App | About screen, and any diagnostics export |
  | CLI | `--version` |
  | Web app | `/health.json` and its HTML page, the `{Product}-Build` header, a footer or About |
  | Service | `/health` `build` object, the startup log line |
  | Image | OCI labels `org.opencontainers.image.version` and `.revision` |
  | Model pack | Its manifest, and the app's diagnostics |

## Stages

**Why:** a build should meet a widening audience before it meets everyone, and each stop should cost something only when it is used. So the stages are a fixed order a repo takes a subset of, not a pipeline every repo must stand up.

| Stage | Server environment | Who reaches it | A build arrives by |
| --- | --- | --- | --- |
| `dev` | dev | The Owner | Every merge to `main` |
| `test` | test | The Owner, testers | Every candidate and release tag, automatically, where the repo has the stage |
| `staging` | staging | The Owner, testers, a customer being shown a demo | Promotion |
| `beta` | prod | Release-candidate testers | Promotion |
| `prod` | prod | Everyone | Promotion of a release, never of a candidate |

- **Stand up `dev` and `prod` first.** Add `test` when there is something
  to test that `dev` can't show, `staging` when a pre-release needs
  servers that aren't prod's, and `beta` when there are testers. A repo
  skips the stages it doesn't have; the order of the rest doesn't change
- **A repo says which stages it has, and which one a tag reaches by
  itself.** That is `test`, where the repo has it. Where no stage sits between
  `dev` and `prod`, a release can reach `prod` by itself: cutting it publishes
  it, and a candidate is built and goes nowhere. That is a supported setup. In
  any other repo the first stage is a dispatch
- **`beta` uses prod's servers**, so only a client has one: an app flavor,
  a web preview channel, a package dist-tag. A service has no beta
- **`staging` has servers of its own**, the `.show` domain: the last stop
  before anything touches prod's. It may also be used for demos. None is
  stood up until a product needs it
- **The stage is not in the version and not in the artifact.** A build
  doesn't change when it moves. A service reads `build.environment` from
  its deploy-time configuration, and a static site's deploy writes it into
  `health.json` and renders `health.html` from that again, the only two files
  a promotion may rewrite. The exception is an app flavor, whose bundle ID
  and server are signed in
- **`dev` may float, a tagged build may not.** A dev build can track an
  unreleased dependency (`@next`). A candidate or a release builds from
  the lockfile

## Cut

**Why:** deciding that something is a release is a person's call and should happen once, on the record. The cut is that act and nothing else: it names the version, writes the changelog and makes the tag. Building and shipping follow from the tag mechanically. Candidates exist so that what testers hold is visibly not the release, and a failed one costs a number nobody was attached to.

`cut.yml`, dispatched from `main` or from a release branch.

| Input | Values | Means |
| --- | --- | --- |
| `component`, `level` | A component's folder, and `patch` (the default), `minor`, `major` or `build` | The usual cut: one component |
| `components` | `api:minor web/app:patch` | Several components on one commit, each with its own level. Given in place of the two above |
| `type` | `rc`, `release`, `bump` | A candidate, the real release, or a raise of the working version with no tag ([below](#raising-the-working-version)) |
| `at` | A branch, a tag or a commit. The default is the branch the workflow was dispatched on | Where to cut |
| `dry_run` | `true` (the default), `false` | Show what the cut would do, and change nothing |

1. Refuse unless `ci.yml` passed for the commit at `at`: the run `dev.yml`
   or `release.yml` called or, on a release branch, the one on the PR that was
   merged. Refuse while the component has a release branch open other than the
   one this cut lands on, and while its last release isn't promoted to `prod`,
   unless this cut lands on that release's own branch (the one it was cut on,
   one opened at its tag, or `main` for a model pack's `+N`).
2. Work out where the commit goes. The head of `main`: on `main`. An open
   release branch: on it. A tag or a commit that `main` has moved past:
   open a release branch there and use it
   ([Release branches](#release-branches)).
3. Work out the target, `X.Y.Z`. With `level=build`, the version being cut
   again. Otherwise, on `main`: the component's last published release bumped
   by the level, or what `version.txt` holds if that is higher. On a release
   branch opened at a candidate: that candidate's version until it is
   released. On any other: the next patch.
4. Write the target into `version.txt` and the fields that follow it, if it
   isn't there. Fold the pending `.changelog/` fragments into `## [vX.Y.Z]`
   and delete them. If the newest section is undated (an earlier candidate's)
   or its release was withdrawn, it becomes this section, renamed when the
   number differs. A release cut dates the section.
5. Commit: `cut vX.Y.Z-rc.N` or `release vX.Y.Z`. The commit may touch only
   version files, `CHANGELOG.md` and `.changelog/`.
6. Tag it, annotated: `vX.Y.Z-rc.N` with the next free `N`; or `vX.Y.Z`; or
   for `level=build`, `vX.Y.Z+N` with the next free `N`.
7. For a release on `main`, commit once more: `version.txt` to the next
   patch, never below what it held.
8. Make each tag's GitHub Release, an empty draft, so that a cut tag with
   no Release is a withdrawn one. Then push the branch and the tags in one
   `git push --atomic`; with more than three tags, the rest follow three at a
   time.

- **The level is relative to the last published release**, not to
  `version.txt`. After `0.2.0`, `patch` means `0.2.1` however many times it
  is cut, so a second candidate is the same dispatch as the first. There is
  no "none"
- **`build` is the fourth level**, named for SemVer's own fourth part:
  `MAJOR.MINOR.PATCH+BUILD`. It cuts the same version again, as `+2`, then
  `+3`. It is accepted only on a release branch, or from `main` for a model
  pack, which has no candidates, and only until that version is used up. On
  a release branch the level is `patch`, the default, or `build`
- **`build` is allowed, never required.** Nothing says a fix to an
  unpublished release must keep its version: cutting the next patch is
  always valid, and is what a tag-published artifact does every time
  ([Release branches](#release-branches)). `build` is for when the number
  is worth keeping. The usual case: App Review rejects `0.2.1`. It was never
  published, the release notes and the store listing already say `0.2.1`, so the
  fix goes out as `v0.2.1+2` and users never see a skipped `0.2.1`. Had
  the same fix gone out as `v0.2.2`, nothing would be wrong, only a number
  would be missing from the store's history
- **Several components can be cut together**: one commit, one tag each, the
  same SHA and build code, each at its own level. Only on `main`. Each tag
  then starts its own `release.yml` run, so every component is built and
  promoted on its own. GitHub
  starts no workflow for tags when more than three arrive in one push, so
  a cut of more than three components pushes its tags three at a time
- **It cuts where `at` says**, and without `at`, on the branch it was
  dispatched on: `--ref release/v0.2` and `-f at=release/v0.2` are the same
  cut. Dispatched on a branch it runs that branch's copy of the workflow
- **A dry run comes first.** `cut.yml`, `promote.yml` and `branch.yml` all
  default to `dry_run=true`: the run resolves everything, shows it in its
  summary (the version, the tag, the commits, where it would land) and ends
  with the exact command that does it for real. What gets confirmed is
  that command, with every value spelled out
- **A refusal explains itself.** When `cut.yml` or `branch.yml` stops on a
  precondition, its run summary says which one, and where an agent can fix
  it, carries a prompt to hand one: the repo, the branch, what to do and
  the command to run again
- **The Owner picks the type, the level and `at`.** The agent proposes them
  with evidence: the pending fragment kinds, and the commits at `at` since
  the last candidate, which a release cut there would ship untested
- **One release in flight.** Once a release is cut, nothing else is cut
  for that component until it has been promoted to `prod`, which for a
  store means submitted. Candidates before it can be cut as often as
  needed, and the release itself can be fixed and cut again. A release that won't ship is withdrawn by deleting its GitHub
  Release while that is still a draft or a pre-release, which frees the
  component and leaves the version unused
- **A release needs no candidate first.** A repo with no `test`, `staging`
  or `beta` stage cuts `type=release` directly
- **A version is used up when its GitHub Release is published at `prod`**,
  not when it is tagged, and testers don't count. An artifact whose tag is
  its publication (a Go module, a Swift package, an action) uses it up at
  the cut. A release tag from before the repo adopted this, with no GitHub
  Release, counts as published. A release cut again as `+N` is the same
  version and the same changelog section, and its artifacts read `X.Y.Z`. The tag's `+2` and an
  artifact's `+<sha>` are separate: neither appears in the other
- **The cut builds nothing and uploads nothing.** The tag push starts
  `release.yml`
- **Pushed by a GitHub App token** held in the `release` GitHub
  environment. A `GITHUB_TOKEN` push starts no workflow, and a PAT is one
  person's access
- **A version tag that was pushed is never moved or deleted**: `vX.Y.Z`,
  with any `-rc.N` or `+N`. Clones and module proxies keep the old one.
  `vX`, `vX.Y` and `beta` are pointers, which a promotion moves

### Raising the working version

**Why:** once it is known that the next release is a minor or a major,
there is no reason for dev builds to keep posing as a patch until the
cut. Raising the number then tells everyone holding a dev build what is
coming, and doing it through the workflow keeps `version.txt` a file
nobody edits by hand.

`cut.yml -f type=bump -f level=minor` (or `major`) raises `version.txt`
without cutting anything.

- It writes the last published release bumped by the level into
  `version.txt` and the fields that follow it, commits `bump to vX.Y.Z`,
  and pushes. No tag, no changelog change, and `release.yml` doesn't run.
  The next merge's dev build reads `0.3.0-dev`
- Only on `main`, and only `minor` or `major`: `patch` is where
  `version.txt` already is. It only raises. A bump to a version at or
  below the one `version.txt` holds is refused
- It is refused wherever a cut would be ([Cut](#cut), step 1), so its commit
  needs a green `ci.yml` too
- `components` works here too, each component with its own level

## Release

**Why:** a tag is built once, in one place, by the pipeline, after its tests pass. Everything a later stage gets is those bytes, so what was tested is what ships and nobody rebuilds under pressure.

`release.yml`, when a candidate or release tag is pushed: `vX.Y.Z-rc.N`,
`vX.Y.Z` or `vX.Y.Z+N`.

1. Checks the tag's `X.Y.Z` equals `version.txt` at that commit.
2. Calls `ci.yml` and `build.yml` ([both must pass](#workflows)). Every
   artifact is built once, with the tag's label.
3. Attaches them, with a manifest of their digests, to the draft GitHub
   Release the cut made (it makes one only for a tag pushed by hand). It
   starts as a draft for a candidate and a release alike
   ([its state follows the stage](#promote)).
4. Dispatches `promote.yml` for the stage the tag reaches by itself, if there
   is one ([Stages](#stages)).

- **The GitHub Release is where the binaries wait**: archives, tarballs,
  bundles and the manifest. What can't be a file waits where it lives: an
  image in the registry by digest, an app build on TestFlight or Play's
  internal track
- **A store upload is storage, not distribution.** `release.yml` uploads
  each flavor the tag builds, so the store's processing and validation are
  done before anyone wants the build. Nobody outside the team receives it
  until a promotion
- **Nothing public moves here.** No registry publish, no tap, no rolling
  tag, no `latest`. A default install never resolves to a candidate: Go's
  `@latest`, a Swift package range and `vX` all skip a pre-release
- **The release is its own build**, not the last candidate's. Its source is
  the candidate's plus the release commit, which changes only version
  files and the changelog

## Promote

**Why:** building something and giving it to people are separate decisions, often days apart and sometimes reversed. Keeping them apart means a rollback is another promotion, and "what is in prod" has one answer.

`promote.yml`, dispatched with a `tag` and a `stage`:
`gh workflow run promote.yml -f tag=v0.2.1 -f stage=prod -f dry_run=false`.

- **`tag` can be `latest`, and is when nothing is given**: the component's
  newest tag that is allowed in that stage, so for `prod` the newest
  release. In a repo with several components it is `<component>/latest`, such
  as `api/latest`, because the tag is what names the component. `branch.yml`
  reads it the same way. The dry run shows which tag that is, and the command
  it prints names it. A workflow's dropdown can't list tags: its options are
  fixed in the file
- **It runs on a named tag, with `main`'s pipeline.** The code is today's;
  the bytes are the tag's. It reads the manifest from the tag's GitHub
  Release, moves what the manifest names, and refuses a tag with no
  manifest. It never builds
- **A candidate goes to `test`, `staging` and `beta`. Only a release goes
  to `prod`.** So nothing in `prod` ever reads `-rc`
- **A promotion brings the earlier stages along**, each one the repo has,
  in order. Promoting to `beta` first puts the tag in `test` and
  `staging` if it isn't there, and promoting to `prod` first puts it in
  `test`, `staging` and `beta`. So `prod` never holds something an earlier
  stage doesn't. Bringing along only ever raises a stage: one that already
  holds a newer tag, as `beta` can during a hotfix, is left alone
- **A promotion makes no tag and no commit.** It records a deployment for
  the tag in the stage's GitHub environment, so "what is in `beta`" is that
  GitHub environment's latest deployment
- **A tag's GitHub Release follows the furthest stage the tag has
  reached.** A promotion sets it, and it only moves forward.

  | Furthest stage | The GitHub Release is | Who can see it and download its files |
  | --- | --- | --- |
  | `dev` | Nothing: a dev build has no tag, so no Release | |
  | `test` | A draft | People with write access to the repo |
  | `staging`, `beta` | A pre-release | Everyone. It is labelled so and is never "latest" |
  | `prod` | Published once nothing can still refuse it, and marked latest if it is the newest | Everyone |

  So what only the team is trying stays private, what goes to people
  outside it can be downloaded, and only `prod` is what GitHub calls a
  release. A candidate never gets past pre-release, since it never
  reaches `prod`.

  "Latest" in that table is GitHub's own marker: a repo has one, and
  `/releases/latest`, install scripts and update checkers follow it. A
  stage's latest is its GitHub environment's latest deployment
- **The promotion to `prod` publishes**, in order: everything that can
  refuse the release (deploy and verify, a store's review, publish to a
  registry); then the GitHub Release is published, which is what uses up
  the version; then the pointers. A review outlasts the run, so the
  promotion that submits leaves the Release a pre-release and moves no
  pointer: the same promotion, dispatched again once the store approves,
  publishes it
- **Pointers only move forward.** `latest`, a Homebrew formula, a Scoop
  manifest, `vX` and `vX.Y`, an image's `2.5` and `2`: each moves only when
  the release is the newest version. A hotfix to an older release gets its
  own release and nothing else
- **Every step skips what is already done**, so a promotion that stops
  partway is dispatched again
- **The dispatch is the approval.** No required reviewers: below GitHub
  Enterprise they exist only for public repos, and for one person a second
  click adds nothing. An agent cuts, or promotes past `test`, only on the
  Owner's word, which can be given in advance, in a plan or in chat, naming
  the component and the stage
- **Verify every deploy** by polling the health document until
  `build.commit` is the tag's commit ([architecture.md](architecture.md#deploy-verification))
- **Roll back by promoting an earlier release** to that stage: the one case
  where a stage's tag goes down. Earlier stages and pointers stay where they
  are. A registry can't roll back: deprecate or yank, and fix forward
- **Order across artifacts**: a service change a client needs is in `prod`
  before that client's `beta`. Infra first, then services, then clients

## When something fails

**Why:** a failure at 1am should have one obvious next step, and a new number only when the old one is already published.

| What failed | What to do | What it is called |
| --- | --- | --- |
| A tag's build, on a flake or an outage | Re-run the failed jobs. A job skips what is already stored, such as a build number a store has taken | The same tag |
| A candidate's build, or the candidate in testing | Fix it, cut `type=rc` again | `rc.N+1`: the same version, the same changelog section |
| A promotion, on a flake or an outage | Re-run it | The same tag |
| A promotion, on a bug in the pipeline | Fix it on `main`, dispatch again | The same tag |
| A release, before it is published: its build breaks, or a store's review rejects the binary | A hotfix on a branch from its tag, cut with `level=build` | `vX.Y.Z+2`: the same version, the same changelog section |
| A release, after it is published | A hotfix on a branch from its tag, or the next release from `main` | `vX.Y.(Z+1)` |
| A release of something whose tag is its publication (a Go module, a Swift package, an action) | The same, and always a new version: the tag was public the moment it was pushed | `vX.Y.(Z+1)` |

- **A tag's build runs from the tag**, with the tag's own workflow and
  scripts, so a bug there is a commit, and a commit is a new tag
- **`+N` is SemVer's own slot for "the same version, another build"**, so
  every tool that reads the tag still reads `X.Y.Z`. Precedence ignores it,
  which is right: only one of them is ever published
- **`+N` can't rescue a tag-published artifact.** Go turns a tag with build
  metadata into a pseudo-version, Swift Package Manager treats `0.2.1` and
  `0.2.1+2` as the same version, and either way the first tag was already
  fetchable. For those, cut a candidate first: an `rc` costs nothing to
  leave behind, and a consumer can install it by name to try it

## Components

**Why:** a change to one part should release that part alone, and the rule shouldn't depend on how the code happens to be split across repos.

One rule whether the code is a monorepo, one repo or many: every
releasable component has its own version.

- **A component is a folder that is released on its own**: `api/`,
  `web/app/`, `apple/`, `infra/`. In a repo with one component it is the
  root
- **Folders follow [Repo Layout](architecture.md#repo-layout)**: a kind with
  one member isn't nested (`api/`), a kind with several is (`api/public/`,
  `api/ops/`). When a second member arrives, the first moves down a level: its
  version and changelog move with the folder, its old tags keep their names,
  and its next tag carries the new path and carries on from the last number
- **A member is named for who it serves**: `api/public/` is the API customers
  and clients call, `api/ops/` the operators'. Not `api/rest/` (a protocol the
  ops API shares), `api/main/` (its tags read like the `main` branch) or
  `api/app/` (an API isn't one app's backend)
- **A rename starts new tags, not a new line**: the old tags stay where they
  are and the version carries on from the last one (after `app/v0.10.0`,
  `web/app/v0.10.1` or later)
- **Everything about its version lives in its folder**: `version.txt`,
  `CHANGELOG.md` and `.changelog/`. Lift the folder into a repo of its own
  and nothing about its versioning changes. There is no root file listing
  versions: two cuts would edit the same lines, and a bump to one
  component would read as a change to all of them
- **Its tags and its release branch carry its path**: `api/v0.2.1-rc.1`,
  `web/app/v1.4.0`, `apple/v2.0.0+2`, `release/api/v0.2`. The root component's tags have no prefix. Patterns
  need `**/v*.*.*`, since `*` stops at `/`
- **The tag says which component.** `cut.yml` takes a `component`,
  `release.yml` reads it from the prefix of the tag that was pushed, and
  `promote.yml` from its `tag` input. GitHub doesn't evaluate `paths:`
  filters for a tag push, so the prefix is the only thing that can say
- **`dev.yml` builds the components whose paths changed**, shared code
  counted for every component that links it. One path map says what each
  component is made of, and `ci.yml` and `dev.yml` both read it
- **A change needs a fragment in every component it touches**, shared code
  counted for every component that links it, and CI checks for each. Every
  one of them ships the change at its own next cut, and says so in its own
  changelog. A change that is only what a cut writes needs none
- **What isn't released has no version**: `shared/`, `internal/`, `tests/`
- **The root `CHANGELOG.md` is an index**, not a changelog: a line saying
  each component keeps its own changelog and fragments, and a link to each
  one. It changes only when a component is added or removed. The repo's
  GitHub Releases page is the list of releases in order
- **Parts that release together are one component**: packages installed
  together, or a public repo whose CLI, contract and fake ship as one release.
  One version, every package published at every release; a repo holding only
  that one keeps a root `version.txt` and plain `vX.Y.Z` tags
- **The build code is repo-wide**: every component built from a commit
  carries the same one
- **Two halves in one service** (ops) keep two versions, one per container
  ([gcp.md](gcp.md#ops-plane-on-iap)). A promotion of either deploys its image
  with the image the other container is running now, passing both. Both
  deploys share one concurrency group and read the running image inside it, so
  promotions close together can't put an old half back. The first deploy needs
  both images. The About shows both versions

## Release branches

**Why:** `main` keeps moving, and a fix to what shipped can't wait for, or drag along, whatever has merged since. The branch is the one place such a fix is cut, and it is short-lived so there is never a second line of development to maintain.

A release branch is where a cut happens when it can't happen on `main`: a
hotfix, or a release of a commit `main` has moved past. There is one kind
of branch for both. It is named for its component and minor:
`release/v0.2`, or `release/api/v0.2`.

**A release branch is not where a release is stabilized.** Releases are
cut from `main`: a candidate is cut there, what testing finds is fixed
there, and the release is cut there. Nobody branches off ahead of a
release to harden it while `main` moves on. That keeps one line of
development and makes `main` the thing that is always close to
shippable. The branch is primarily for a hotfix.

It can still be used to stabilize when there is a reason, and the
mechanism is the same as the third row below: cut the candidate, let
`main` take later work, and fix the candidate on a branch opened at its
tag. A reason looks like `main` having to take a change the release must
not carry, such as the start of the next major. Convenience isn't one.
Say the reason when the branch is opened.

| Used for | Opened by | Its release is tagged |
| --- | --- | --- |
| A hotfix to a published release | `branch.yml -f action=open -f tag=v0.2.1`, then the fix by PR | The next patch, `v0.2.2` |
| A fix to a release not yet published, as when a store's review rejected it | The same | With `level=build`, the same version again: `v0.2.1+2` |
| Releasing a candidate after `main` has taken later work, or stabilizing one for a stated reason | `cut.yml -f at=v0.2.1-rc.2`, which opens it | The candidate's version, `v0.2.1` |

1. Open it at a tag.
2. PR any fix to it. `ci.yml` checks each PR.
3. Cut on it: `cut.yml -f type=release -f at=release/v0.2`, or `type=rc`
   first to try the fix.
4. Promote the release to `prod`, unless it got there by itself
   ([Stages](#stages)).
5. Bring it back: merge `main` into the branch, open the branch's PR to
   `main`, and merge it. This is an agent's work or the Owner's, since the
   merge isn't always simple. The cut already folded the fix's changelog
   fragment, so label that PR `no-changelog`.
6. Close it: `branch.yml -f action=close`. It checks the release has been
   promoted to `prod` and the branch's PR is merged, or that nothing was cut
   on the branch, or everything cut on it was withdrawn. Then it deletes the
   branch. Its dry run lists the branch's commits that `main` doesn't have.

- **One release branch per component at a time.** While it is open,
  `cut.yml` refuses that component on `main`, and `promote.yml` moves only
  tags cut on the branch, or a release going back to a stage it has already
  been in. A candidate from `main` wouldn't have the fix,
  and each stage holds one build at a time
- **`main` is merged into the branch last.** That merge settles conflicts
  on the branch, and after it nothing is cut there, so no tag on the
  branch ever contains `main`'s later work
- **`branch.yml` checks; it doesn't resolve.** If the branch's PR is open,
  up to date and green, closing merges it. Where step 6 still isn't met, it
  stops, says what is missing, and prints the prompt for an agent: merge `main`
  into the branch, resolve the conflicts, get the PR merged, run close
  again
- **It runs from `main` or from the branch itself**, like the cut
- **`tag` defaults to `latest` when opening**: the component's newest
  published release, which is what a hotfix usually starts from
- **The PR to `main` carries the fix and the changelog section**, and
  leaves `main`'s `version.txt` above the release: untouched after a `+N`,
  the next patch after a new version, and never lowered
- **Closing doesn't wait for a store's answer.** Once the release is
  submitted the branch can be merged back and closed. The tag still holds its commits, so a
  second rejection opens a new release branch at the `+2` tag and cuts
  `+3`
- **After a squash merge the tagged commits are in no branch.** The tag
  keeps them, and git never prunes what a tag points at. `main` has the
  change but not the tag in its history, so nothing here looks up tags by
  what `main` can reach
- **Nothing on the branch reaches `dev`.** `dev` is one slot, and it is
  `main`'s. The branch's work is seen first from a cut
- **A fix that can wait for `main` needs no branch.** It merges to `main`
  and ships as the next release (flow 3)
- **Not covered: a branch kept alive for months**, such as an old major
  that still gets fixes. It waits until a product has to support two at
  once

## Workflows

**Why:** a person or an agent should be able to operate any repo without learning it first. The same few files with the same names and inputs everywhere make that true, and one trigger per file means a run's name says why it ran.

| File | Trigger | Does |
| --- | --- | --- |
| `ci.yml` | A PR, and called by `dev.yml` and `release.yml` | Lint and tests. On a PR it also calls `build.yml` to prove it builds. Uploads nothing |
| `build.yml` | Called by the others, never started on its own | Builds a component's artifacts: the one place the build is written down |
| `dev.yml` | A merge to `main` | Calls `ci.yml` and `build.yml`, and when both pass deploys `dev`: dev's servers, the Dev flavor to TestFlight and Play's internal track, a dev package. No tag, no promotion |
| `cut.yml` | Dispatch: `component` and `level`, or `components`; `type`; `at` | Changelog, version files, the commit and the tag, or only raises `version.txt` (`type=bump`). Builds nothing |
| `release.yml` | A candidate or release tag is pushed | Calls `ci.yml` and `build.yml` for the tag, and when both pass attaches the artifacts to the tag's GitHub Release and starts the promotion to the stage a tag reaches by itself |
| `promote.yml` | Dispatch from `main`: `tag`, `stage` | Moves what that tag's release built to a stage. Never builds |
| `branch.yml` | Dispatch: `action`, and a `tag` to open at | Opens a release branch, or closes one: checks it is done with, then deletes it |

```mermaid
flowchart TD
  PR["a pull request"] --> CI["ci.yml<br/>lint and tests"]
  MERGE["a merge to main"] --> DEV["dev.yml<br/>deploys the dev stage"]
  WHO["a dispatch, by the Owner<br/>or an agent"] --> CUT["cut.yml<br/>the commit and the tag"]
  WHO --> PROMOTE["promote.yml<br/>moves a tag's build to a stage"]
  WHO --> BRANCH["branch.yml<br/>opens or closes a release branch"]
  CUT -- "pushes a candidate or release tag" --> REL["release.yml<br/>builds the tag once"]
  REL -- "starts, if the tag reaches a stage by itself" --> PROMOTE
  DEV -- calls --> CI
  REL -- calls --> CI
  CI -- "calls, on a PR" --> BUILD["build.yml<br/>the build"]
  DEV -- calls --> BUILD
  REL -- calls --> BUILD
```

- **One trigger per file.** A workflow that does different things
  depending on how it was started has to be worked out before a run can be
  read
- **Every typed input shows a sample.** GitHub prints an input's
  description above its field, so each one says what to type: `tag` reads
  "`latest` (`api/latest` with several components), or a tag such as
  `api/v0.2.1-rc.2`"; `components` reads
  "`api:minor web/app:patch`: one `component:level` pair per component,
  separated by spaces"; `at` reads "a branch, a tag or a commit; leave
  empty for this branch"
- **Every run says what it did, to a person.** Each workflow writes a run
  summary, on success as much as on a refusal, that stands on its own:
  what was asked (the inputs as resolved, so `latest` shows the tag it
  became), what happened (the tag, the labelled version and build code,
  each stage before and after, links to the GitHub Release and the
  deployments), and what comes next, as the command to run. A step is
  named for what it does in plain words ("Fold changelog fragments into
  v0.2.1", "Refuse if a release is in flight"), never for the script it
  calls, so the run's step list reads as the procedure. A template
  `personal-release` ships for the file is the worked example of this, and a
  repo that adapts one keeps both

  ```text
  Cut v0.2.1-rc.2 (api)
  Asked: type=rc level=patch at=main (0a1b2c3)
  Did: folded 1 fragment into [v0.2.1], committed 5c6d7e8, tagged v0.2.1-rc.2
  Build: 0.2.1-rc.2+5c6d7e8 (146500)
  Now: release.yml is building it, then it goes to test by itself
  Next: gh workflow run promote.yml -f tag=v0.2.1-rc.2 -f stage=beta -f dry_run=false
  ```

- **The same names in every repo**, so a handoff reads the same
  everywhere:
  `gh workflow run cut.yml -f type=rc -f level=patch -f dry_run=false`, then
  `gh workflow run promote.yml -f tag=v0.2.1-rc.1 -f stage=beta -f dry_run=false`
- **`promote.yml` is the only workflow that touches a stage after `dev`.**
  `release.yml` dispatches it for the stage a tag reaches by itself
- **Nothing is deployed or stored untested.** `dev.yml` and `release.yml`
  each call `ci.yml` and `build.yml` side by side and go on only when both
  pass. A squash merge can make a `main` no PR ever tested, and a tag's
  commit is new, so a green PR isn't taken as proof. `ci.yml` has no
  trigger of its own on `main`, so nothing runs twice
- **`ci.yml` keeps its name**: it is the required check on every PR
- **A repo with many components keeps one of each file**, calling a
  reusable workflow per component
- **`personal-release` carries the templates** and the facts script; its
  skill says which templates exist yet
