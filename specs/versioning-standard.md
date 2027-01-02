# Versioning and release standard (proposed)

The rules that would replace `standards/versioning.md`, written in that
file's form so it can be read as the standard. The reasons, the variants
that were turned down and the evidence from the repos are in
[versioning-tradeoffs.md](versioning-tradeoffs.md).

Status: proposed, not in force. `standards/versioning.md` is unchanged. It
follows the flow the Owner walked on 2027-01-01 (tradeoffs §12, "Decided")
and the recommended answer to each decision still open there. The plan
that applies it runs `personal-mvb` over each rule here before any of them
is written into `plugins/`.

| Today's standard | Proposed |
| --- | --- |
| A tag is a release: the tag push builds and publishes | Two kinds of cut: a candidate, `vX.Y.Z-rc.N`, and the release, `vX.Y.Z`. Each tag is built once and **promoted** through stages |
| No pre-release suffixes | `-rc.N` on candidates, `-dev` on what `dev.yml` builds, `-debug` on every other build. Only the real release reads `X.Y.Z` |
| `version.txt` holds the last release; a dev build is `2.4.0+abc1234` | `version.txt` holds the version `main` is working toward; a dev build is `2.4.1-dev+abc1234` |
| No stages between the tag and the public | Up to five stages, in order: `dev`, `test`, `staging`, `beta`, `prod`. Only `dev` and `prod` are required |
| Every server environment rebuilds | A tag is built once and the same bytes move |
| Registries, taps and rolling tags move at the tag | They move at the `prod` promotion, and only forward |
| A failed release costs its number | A version is used up when it is published, not when it is tagged |
| A hotfix line is long-lived | A release branch is short-lived: one per component at a time, merged back and deleted once its release is promoted |
| Release workflow, plus per-platform publish workflows | `dev.yml`, `cut.yml`, `release.yml`, `promote.yml`, `branch.yml`: one trigger each, the same names in every repo |
| Build code is the commit count | The commit count times 100, plus commits on a line, so a hotfix has room |
| Model assets not covered | A pack is an artifact with a contract, a version, a digest and stages |
| Contract hotfixes named `v2.1` | The name stays `v2`. The contract's document carries `2.1.0` |
| Unchanged | SemVer, integer-major contracts, one version per component, the Owner picks the level at the cut, `+<sha> (<buildCode>)` |

Contents: [Words](#words) · [Two regimes](#two-regimes) · [Version and build](#version-and-build) · [Stages](#stages) · [Cut](#cut) · [Release](#release) · [Promote](#promote) · [When something fails](#when-something-fails) · [Per-platform surfaces](#per-platform-surfaces) · [App flavors](#app-flavors) · [Components](#components) · [Model and data assets](#model-and-data-assets) · [Release branches](#release-branches) · [Worked flows](#worked-flows) · [Workflows](#workflows)

## Words

"Environment" means three things, so it is never written bare.

| Term | Means | Values |
| --- | --- | --- |
| Stage | Where a build is in its life | `dev`, `test`, `staging`, `beta`, `prod` |
| Server environment | Where servers and data run: a cloud project and a domain | dev, test, staging, prod |
| GitHub environment | The GitHub Actions settings object that holds a job's secrets and deploy rules | One per component and stage, such as `api-prod` |

The server environments and their domains are defined in
[Environment Domains](../plugins/personal/skills/personal-standards/standards/architecture.md#environment-domains),
which takes precedence over anything said about them here.

`beta` is a stage with no server environment of its own. It uses prod's.
`staging` is a stage with a server environment of its own, the `.show`
domain: the last stop before anything touches prod's servers. It may also
be used for demos. It is planned for and not stood up until a product
needs it.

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
  a `{Product}-Version` header, a line in the file, a pack id) and the
  artifact that implements it is tagged under Regime 2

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
  level raises it. Only `cut.yml` rewrites it; a repo adopting this sets it
  once by hand
- **That version is a working target, not a promise.** The next patch is
  the default because most releases are one. What has merged decides the
  real number at the cut: `level=minor` or `level=major` raises it then,
  so builds that read `0.2.1-dev` can be followed by `0.3.0-rc.1`. Nothing
  sorts wrong, since `0.2.1-dev` is below every `0.3.0`. To have dev builds
  read the higher number before the cut, raise it through the workflow
  ([Raising the working version](#raising-the-working-version)), never by
  editing the file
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
- **Only a real release reads `X.Y.Z`.** Anyone looking at an About screen
  or `--version` can tell a local build, a dev build, a candidate and the
  release apart without looking anything up
- **They sort the way they happened**: `0.2.0` < `0.2.1-debug` <
  `0.2.1-dev` < `0.2.1-rc.1` < `0.2.1-rc.2` < `0.2.1`. Builds that share
  a label are ordered among themselves by build code
- **Three labels only.** No `-alpha` or `-beta`: every merge to `dev` is the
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
  the point the branch left `main`, times 100, plus the commits on the
  branch since. On `main` that is the count times 100. A line's builds so
  sit above the release they fix and below `main`'s next build, and no two
  commits share a number. A line has room for 99 commits, and the build
  fails on its 100th. The way out is forward: merge the branch back,
  close it, and cut the next patch from `main`, whose build code is
  already higher. A patch cut on the same branch wouldn't help, because
  the build code comes from the commit count, not the version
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
| `test` | test | The Owner, testers | Every release tag, automatically, where the repo has the stage |
| `staging` | staging | The Owner, testers, a customer being shown a demo | Promotion |
| `beta` | prod | Release-candidate testers | Promotion |
| `prod` | prod | Everyone | Promotion of a release, never of a candidate |

- **Stand up `dev` and `prod` first.** Add `test` when there is something
  to test that `dev` can't show, `staging` when a pre-release needs
  servers that aren't prod's, and `beta` when there are testers. A repo
  skips the stages it doesn't have; the order of the rest doesn't change
- **A repo says which stages it has, and which one a release tag reaches
  by itself.** With a `test` stage that is `test`. With no stage between
  `dev` and `prod` it can be `prod`: cutting a release then publishes it, with no
  promotion to dispatch. That is a supported setup, and what most CLIs and
  libraries will use
- **`beta` uses prod's servers**, so only a client has one: an app flavor,
  a web preview channel, a package dist-tag. A service has no beta
- **The stage is not in the version and not in the artifact.** A build
  doesn't change when it moves. A service reads `build.environment` from
  its deploy-time configuration, and a static site's deploy writes it into
  `health.json`, the one file a promotion may rewrite. The exception is an
  app flavor, whose bundle ID and server are signed in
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

1. Refuse unless CI is green at `at`; unless the component has no open
   release branch other than the one named; and unless the component's
   last release has been promoted to `prod`, or this cut is that release
   again (`level=build`).
2. Work out where the commit goes. The head of `main`: on `main`. An open
   release branch: on it. A tag or a commit that `main` has moved past:
   open a release branch there and use it
   ([Release branches](#release-branches)).
3. Work out the target, `X.Y.Z`. On `main`: the component's last published
   release, bumped by the level, or what `version.txt` holds if that is
   higher. On a release branch: the version it was
   opened at for a candidate's release or for `level=build`, else its next
   patch.
4. Write the target into `version.txt` and the fields that follow it, if it
   isn't there. Fold the pending `.changelog/` fragments into
   `## [vX.Y.Z]`, adding to that section if an earlier candidate started
   it, and delete them. A release cut dates the section.
5. Commit: `cut vX.Y.Z-rc.N` or `release vX.Y.Z`. The commit may touch only
   version files, `CHANGELOG.md` and `.changelog/`.
6. Tag it, annotated: `vX.Y.Z-rc.N` with the next free `N`; or `vX.Y.Z`; or
   for `level=build`, `vX.Y.Z+N` with the next free `N`.
7. For a release on `main`, commit once more: `version.txt` to the next
   patch.
8. Push the branch and the tags in one `git push --atomic`.

- **The level is relative to the last published release**, not to
  `version.txt`. After `0.2.0`, `patch` means `0.2.1` however many times it
  is cut, so a second candidate is the same dispatch as the first. There is
  no "none"
- **`build` is the fourth level**, named for SemVer's own fourth part:
  `MAJOR.MINOR.PATCH+BUILD`. It cuts the same version again, as `+2`, then
  `+3`. It is accepted only on a release branch, and only while nobody has
  received that version. On a release branch the level is `patch`, the
  default, or `build`
- **`build` is allowed, never required.** Nothing says a fix to an
  unreceived release must keep its version: cutting the next patch is
  always valid, and is what a tag-published artifact does every time
  ([Release branches](#release-branches)). `build` is for when the number
  is worth keeping. The usual case: App Review rejects `0.2.1`. Nobody has
  it, the release notes and the store listing already say `0.2.1`, so the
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
  cut. Dispatched on a branch it runs that branch's copy of the workflow.
  To release exactly what a candidate tested after `main` has moved on,
  give the candidate's tag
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
  needed, and the release itself can be cut again as `+N` on its release
  branch. A release that won't ship is withdrawn by deleting its GitHub
  Release while that is still a draft or a pre-release, which frees the
  component and leaves the version unused
- **A release needs no candidate first.** A repo with no `test`, `staging`
  or `beta` stage cuts `type=release` directly
- **A version is used up when somebody receives it, not when it is
  tagged.** A release that a store's review rejected is cut again, on a
  release branch, with `level=build`, as `vX.Y.Z+2`, then `+3`. It is the same version and the
  same changelog section, and its artifacts read `X.Y.Z`. The tag's `+2`
  and an artifact's `+<sha>` are separate: neither appears in the other
- **The cut builds nothing and uploads nothing.** The tag push starts
  `release.yml`
- **Pushed by a GitHub App token** held in the `release` GitHub
  environment. A `GITHUB_TOKEN` push starts no workflow, and a PAT is one
  person's access
- **A tag that was pushed is never moved or deleted.** Clones and module
  proxies keep the old one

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
- The next cut takes the higher of its own level and `version.txt`, so a
  default `level=patch` cut after a bump to `0.3.0` cuts `v0.3.0-rc.1`,
  not `v0.2.1-rc.1`
- `components` works here too, each component with its own level
- `dry_run` is the default, as for any cut

## Release

**Why:** a tag is built once, in one place, by the pipeline, after its tests pass. Everything a later stage gets is those bytes, so what was tested is what ships and nobody rebuilds under pressure.

`release.yml`, when a release tag is pushed: `vX.Y.Z-rc.N`, `vX.Y.Z` or
`vX.Y.Z+N`.

1. Checks the tag's `X.Y.Z` equals `version.txt` at that commit.
2. Builds every artifact once, with the tag's label.
3. Attaches them to a GitHub Release for the tag, with a manifest of their
   digests. The Release starts as a draft, for a candidate and a release
   alike ([its state follows the stage](#promote)).
4. Dispatches `promote.yml` for the stage the repo reaches by itself:
   `test` where it has one, `prod` where it has no stage between `dev` and
   `prod`.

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
  release. The dry run shows which tag that is, and the command it prints
  names it. A workflow's dropdown can't list tags: its options are fixed
  in the file

- **It runs on a named tag, with `main`'s pipeline.** The code is today's;
  the bytes are the tag's. It reads the manifest from the tag's GitHub
  Release, moves what the manifest names, and refuses a tag with no
  manifest. It never builds
- **A candidate goes to `test`, `staging` and `beta`. Only a release goes
  to `prod`.**
  So nothing in `prod` ever reads `-rc`
- **A promotion brings the earlier stages along**, each one the repo has,
  in order. Promoting to `beta` first puts the tag in `test` and
  `staging` if it isn't there, and promoting to `prod` first puts it in
  `test`, `staging` and `beta`. So `prod` never holds something an earlier
  stage doesn't. It only ever raises a stage: one that already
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
  | `prod` | Published, and marked latest if it is the newest | Everyone |

  So what only the team is trying stays private, what goes to people
  outside it can be downloaded, and only `prod` is what GitHub calls a
  release. A candidate never gets past pre-release, since it never
  reaches `prod`.

  "Latest" in that table is GitHub's own marker, not a stage's. A repo has
  one, GitHub never gives it to a pre-release, and it is what
  `/releases/latest`, install scripts and update checkers follow, so it
  has to mean the newest thing in `prod`. Every stage still has a latest
  of its own: the newest tag promoted to it, which is its GitHub
  environment's latest deployment, what `promote.yml -f tag=latest`
  resolves for that stage, and what `foo-beta` or the `beta` dist-tag
  points at
- **The promotion to `prod` publishes**, in order: everything that can
  refuse the release (deploy and verify, submit to a store, publish to a
  registry); then the GitHub Release is published, which is what uses up
  the version; then the pointers
- **Pointers only move forward.** `latest`, a Homebrew formula, a Scoop
  manifest, `vX` and `vX.Y`, an image's `2.5` and `2`: each moves only when
  the release is the newest version. A hotfix to an older release gets its
  own release and nothing else
- **Every step skips what is already done**, so a promotion that stops
  partway is dispatched again
- **The dispatch is the approval.** No required reviewers: below GitHub
  Enterprise they exist only for public repos, and for one person a second
  click adds nothing. An agent promotes to `prod`, or cuts, only on the
  Owner's word for that tag
- **Verify every deploy** by polling the health document until
  `build.commit` is the tag's commit ([architecture.md](../plugins/personal/skills/personal-standards/standards/architecture.md#deploy-verification))
- **Roll back by promoting an earlier release** to that stage. A registry
  can't roll back: deprecate or yank, and fix forward
- **Order across artifacts**: a service change a client needs is in `prod`
  before that client's `beta`. Infra first, then services, then clients

## When something fails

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
- **A promotion's bug is never a new tag**, since its code is `main`'s
- **`+N` is SemVer's own slot for "the same version, another build"**, so
  every tool that reads the tag still reads `X.Y.Z`. Precedence ignores it,
  which is right: only one of them is ever public
- **`+N` can't rescue a tag-published artifact.** Go turns a tag with build
  metadata into a pseudo-version, Swift Package Manager treats `0.2.1` and
  `0.2.1+2` as the same version, and either way the first tag was already
  fetchable. For those, cut a candidate first: an `rc` costs nothing to
  leave behind, and a consumer can install it by name to try it

## Per-platform surfaces

The practice is constant and the fields differ. Example: `0.2.0` is
released and `main` is on `0.2.1`. The BNF grammars and the per-language
bake-in table in today's `versioning.md` carry over as they are.

| Artifact | Fields | A `dev` build | A candidate | The release | `prod` promotion |
| --- | --- | --- | --- | --- | --- |
| iOS, macOS app | `CFBundleShortVersionString`, `CFBundleVersion`, About | `0.2.1`, `147600`, `0.2.1-dev+…` | `0.2.1`, `148000`, `0.2.1-rc.1+…` | `0.2.1`, `148500`, `0.2.1+…` | The Prod upload is submitted, then released |
| Android app | `versionName`, `versionCode` | `0.2.1-dev+abc1234`, `147600` | `0.2.1-rc.1`, `148000` | `0.2.1`, `148500` | Promote the release to production |
| Service | Image digest, `/health` | `0.2.1-dev+abc1234` | `0.2.1-rc.1+def5678` | `0.2.1+7d8e9f0` | Deploy the digest, shift traffic |
| Web app | Bundle, `/health.json` | `0.2.1-dev+abc1234` | `0.2.1-rc.1+def5678` | `0.2.1+7d8e9f0` | Release it to the live channel |
| CLI | `--version`, release assets, tap and bucket | `0.2.1-dev+abc1234 (147600)` | `0.2.1-rc.1+def5678 (148000)`. `beta` makes its GitHub Release a pre-release and points the `foo-beta` formula and manifest at it | `0.2.1+7d8e9f0 (148500)` | Publish the GitHub Release, then point `foo` at it |
| npm package | `package.json`, dist-tag | `0.2.1-dev.147600` on `dev`, if published | `0.2.1-rc.1`; `beta` publishes it on the `beta` dist-tag | `0.2.1` | Publish, or move `latest` to it if `beta` already published it |
| PyPI package | The package version | `0.2.1.dev147600` | `0.2.1rc1`; `beta` publishes it, and `pip install --pre` finds it | `0.2.1` | Publish |
| VS Code extension | `package.json` | `0.2.147600`, installed from the file | `0.2.148000`; `beta` publishes it to the listing's pre-release channel | `0.2.1` | Publish to Marketplace and Open VSX |
| GitHub Action | Tags | `main` | `v0.2.1-rc.1`; `beta` moves the `beta` tag to it | `v0.2.1` | Move `v0` and `v0.2` |
| Go module, Swift package | Tags | A pseudo-version or branch | `v0.2.1-rc.1`, installable on request | `v0.2.1`, public at the tag | None |
| Public image | Tags on a digest | `sha-abc1234`, `dev` | `0.2.1-rc.1`; `beta` moves the `beta` tag to it | `0.2.1` | Move `0.2`, `0`, `latest` |
| Terraform root | The tag | Applied from `main` | Applied to `test` from the tag | Applied to `test` from the tag | Applied to `prod` from the tag |
| Model pack | Pack id, manifest | Local, version `0` | None: a pack is cut as a release | Archive and manifest on the GitHub Release | The same file to the Prod record |

- **Store fields take dotted integers only**, so every build of a version
  is `0.2.1` there and the store tells them apart by build number. The
  label lives in the About string, which is ours
- **`beta` is an opt-in pointer on the production path, named `beta`
  wherever the platform lets us name it.** A tester asks for it; nobody
  gets it by default:

  | Artifact | Its `beta` | A tester opts in by |
  | --- | --- | --- |
  | Store app | The Beta flavor, its own app | Accepting the TestFlight or Play invite |
  | CLI | The `foo-beta` formula and manifest | `brew install lolay/tap/foo-beta` |
  | npm package | The `beta` dist-tag on the same package | `npm install foo@beta` |
  | PyPI package | A pre-release version on the same project | `pip install --pre foo` |
  | VS Code extension | The pre-release channel of the same listing | "Switch to Pre-Release Version" |
  | Image | The `beta` tag | Pulling `foo:beta` |
  | GitHub Action | The `beta` tag | `uses: org/foo@beta` |
  | Go module, Swift package | The candidate's exact tag | Asking for `@v0.2.1-rc.1` |
  | Web app | A preview channel on the prod site | Its URL |

- **The VS Code Marketplace takes only `major.minor.patch`**, never a
  suffix, and never the same version twice. So a candidate is published
  there as `X.Y.<buildCode>`, which is numeric, unique and above every
  release in its minor, and the release is published as plain `X.Y.Z`.
  The extension's own About string still reads `0.2.1-rc.1+<sha>`. Someone
  on the pre-release channel moves to a release when it is the higher
  version, which the next minor always is
- **A pre-release on a registry always has an explicit dist-tag**, `beta`
  for a candidate and `dev` for a dev build, never `latest`
- **A CLI's `beta` is a second formula and manifest, `foo-beta`**, the way
  an app's is the Beta flavor. Promoting any tag to `beta`, candidate or
  release, points `foo-beta` at that tag's binaries; promoting a release to
  `prod` points `foo` at it, after `foo-beta`, so the beta is never behind
  the release. It installs the binary as `foo-beta`, beside
  `foo`, so `brew install lolay/tap/foo-beta` is something a tester asks
  for and a normal `brew upgrade` never touches. The name says the stage,
  not what is in it: `foo-beta --version` says whether it is an `rc`
- **The main tap and bucket carry `foo-beta` and `foo`, and nothing
  else.** No formula for `dev`, `test` or `staging` goes there: they would
  fill it with entries almost nobody installs
- **A CLI tied to a server environment gets a non-prod tap and bucket.**
  Provisional: penciled in on 2027-01-02, and no CLI uses one yet, so the
  first to adopt it settles the details. A second pair of repos, apart
  from the main tap, carries `foo-dev`, `foo-test` and `foo-staging`. A tester installs and upgrades them the way anyone
  installs `foo`, and the main tap never sees them.

  | Formula | In | Talks to | Moved by |
  | --- | --- | --- | --- |
  | `foo-dev` | The non-prod tap | dev | `dev.yml`, on every merge |
  | `foo-test` | The non-prod tap | test | A promotion to `test` |
  | `foo-staging` | The non-prod tap | staging | A promotion to `staging` |
  | `foo-beta` | The main tap | prod | A promotion to `beta` |
  | `foo` | The main tap | prod | A promotion to `prod` |

  - Each formula points at the binaries built once at the tag, so what a
    tester runs is what will ship. The non-prod tap keeps its own copy of
    them, as the TestFlight of a CLI: a tag in `test` has only a draft
    Release, which a tester can't download from, and a dev build has no
    Release at all. The copies are pruned with the tap. The binary is installed under the
    formula's name and takes its default server environment from that
    name, so nothing is compiled in and nobody passes a flag
  - The non-prod tap is disposable, and pruned. A formula is overwritten
    in place, so the only thing that grows is the repo's history, and
    nothing in it is worth keeping. It is cut back to its last 100
    commits whenever it passes that, by force-push or by recreating the
    repo, without touching the main tap. A fixed count is simpler to run
    than an age check; pruning after 90 days, the way TestFlight expires
    a build, is the alternative. It can also be private, which limits it
    to whoever can read the repo
  - A formula's version is what the package manager compares, so it has
    to rise with every build it should offer. The binary's own string
    doesn't change: `foo-dev --version` still prints
    `0.2.1-dev+abc1234 (147600)`.

    | Formula | Its version field | Why it rises |
    | --- | --- | --- |
    | `foo-dev` | `0.2.1-dev.147600`: the working version, the label, the build code | The build code rises on every merge, and the version after a release |
    | `foo-test`, `foo-staging`, `foo-beta` | The tag's: `0.2.1-rc.1`, `0.2.1-rc.2`, `0.2.1` | Candidates sort below their release |
    | `foo` | The tag's: `0.2.1` | |

    `foo-dev`'s is the form a dev package already takes on npm. No SHA:
    a package manager takes no `+`. A dev build makes no tag and uses up
    no version. A release cut
    again as `v0.2.1+2` keeps `0.2.1` and raises the formula's revision,
    so an install of the first build upgrades to the second
  - A CLI that talks to no servers of ours has no non-prod tap: `foo-beta`
    and `foo` are all it needs. Something that embeds the CLI, such as an
    MCP server, builds and bundles its own copy
- **`foo-beta` stays on our tap and bucket, wherever `foo` lives.** If `foo`
  moves to the official registries (homebrew-core, Scoop's main bucket),
  the beta doesn't follow: they carry stable releases only, and their
  maintainers decide when a version lands, not `promote.yml`. So a
  promotion to `beta` works as before, on our tap. A promotion to `prod`
  publishes the GitHub Release and opens or triggers the registry's
  update, and the registry's own merge is outside the pipeline, the way a
  store's review is
- **A static bundle is promotable only if it learns its servers at
  runtime**: it derives the API host from its own
  ([Environment Domains](../plugins/personal/skills/personal-standards/standards/architecture.md#environment-domains)).
  A bundle with the host compiled in is built once per server environment,
  from the tag, in the tag's run
- **One registry for the image.** Every server environment pulls the
  digest from a registry they can all read, or the promotion copies it
- **A GitHub Release exists only for an exact tag.** `vX` and `vX.Y` are
  plain tags that move, which is what lets the release be immutable
- **An action repo follows the same flow.** Its artifact is the tag: a
  candidate is an exact tag a tester pins (`@v0.2.1-rc.1`), the release is
  `v0.2.1`, and the `prod` promotion is what moves `v0` and `v0.2`, so
  nobody on `@v0` gets it early. Its `beta` is pinning the exact tag. A
  mirror repo that exists only to publish an action (one built from
  another repo's source) gets its tags from that repo's promotion
- **A TestFlight build expires after 90 days.** A tag older than that is
  cut again

## App flavors

Each flavor is its own bundle ID, URL scheme and store record, so flavors
install side by side and a dev build can't touch prod data on the device.

| Flavor | Bundle ID | Built from | Delivered by | Talks to |
| --- | --- | --- | --- | --- |
| Debug | `dev.foo.app.debug` | A local or IDE build | Xcode | dev |
| Dev | `dev.foo.app` | Every merge, by `dev.yml` | TestFlight | dev |
| Test | `works.foo.app` | Every release tag | TestFlight | test |
| Staging | `show.foo.app` | Every release tag | TestFlight | staging |
| Beta | `com.foo.app.beta` | Every release tag | TestFlight | prod |
| Prod | `com.foo.app` | A release tag only, never a candidate | TestFlight, then the App Store | prod |

- **The bundle ID is the server environment's domain, reversed**
  ([Environment Domains](../plugins/personal/skills/personal-standards/standards/architecture.md#environment-domains)):
  `foo.dev` gives `dev.foo.app`, `foo.works` gives `works.foo.app`,
  `foo.show` gives `show.foo.app`, and `foo.com` gives `com.foo.app`. So
  the ID says which servers a build talks to. Two flavors that share a
  server environment are told apart by a suffix: `.debug` beside Dev, and
  `.beta` beside Prod
- **Environment Domains wins.** It is where the server environments and
  their domains are defined. This table is derived from it, and where the
  two differ, this one is wrong and gets corrected

- **A merge uploads Dev and nothing else.** Beta and Prod talk to prod's
  servers, which move only at a release, so a build of `main` can call what
  prod doesn't have yet
- **A tag's flavors share one version and one build code.** They differ
  only in flavor config
- **Promotion is distribution.** `test` releases the Test upload to its
  group, `staging` the Staging upload, `beta` the Beta upload, and `prod` submits the Prod upload that
  has been on TestFlight since the release was built. Nothing is rebuilt
  for review
- **A rejected binary is a hotfix that keeps its version**
  ([Release branches](#release-branches)): the store still has `0.2.1` open, and the new build
  has a higher build number
- **A flavor needs a reason**: a different server environment, or sitting
  beside Prod. An app with no servers has Debug, Dev and Prod, and its
  `beta` is an external TestFlight group on the Prod record

## Components

**Why:** a change to one part should release that part alone, and the rule shouldn't depend on how the code happens to be split across repos.

One rule whether the code is a monorepo, one repo or many: every
releasable component has its own version.

- **A component is a folder that is released on its own**: `api/`,
  `web/app/`, `apple/`, `infra/`. In a repo with one component it is the
  root
- **A kind with one member isn't nested; a kind with several is.** A
  project with one API keeps it in `api/`. A project with more than one
  gives each its own folder under the kind: `api/public/` and `api/ops/`,
  `web/app/` and `web/ops/`. So the examples here show both, and which a
  project has depends on what it ships, not on a choice of style. When a
  second member arrives, the first moves down a level (`api/` becomes
  `api/public/`): its version and changelog move with the folder, its old
  tags keep their names, and its next tag carries the new path
- **A member is named for who it serves.** `api/public/` is the API
  customers and clients call, and `api/ops/` the one operators do. Not
  `api/rest/`, which names a protocol the ops API shares. Not `api/main/`,
  whose tags and release branch would read `api/main/v0.2.1` and
  `release/api/main/v0.2` and look like the `main` branch. Not `api/app/`,
  which makes the API sound like one app's backend: an API is a product
  of its own, with its own version and release, whatever calls it.
  `public` says who may call it, not that it is open: it still
  authenticates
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
- **A change to shared code needs a fragment in every component that links
  it**, and CI checks for each. Every one of them ships the change at its
  own next cut, and says so in its own changelog
- **What isn't released has no version**: `shared/`, `internal/`, `tests/`
- **The root `CHANGELOG.md` is an index**, not a changelog: a line saying
  each component keeps its own changelog and fragments, and a link to each
  one. It changes only when a component is added or removed. The repo's
  GitHub Releases page is the list of releases in order
- **Specs, plans and handoffs stay at the root.** They span components,
  which is the point of sharing a repo
- **Packages that are installed together are one component**: one version,
  every package published at every release
- **The build code is repo-wide**: every component built from a commit
  carries the same one
- **GitHub environments are per component and stage**: `api-prod`,
  `web-app-test`
- **A component's number means something only for that component.** A
  backend rewrite can be a major for `api/` and leaves every other
  component's version alone

## Model and data assets

**Why:** a pack changes on its own schedule, is expensive to produce, and breaks its consumer silently when the shape changes. Versioning it like any component gives it a changelog and a promotion path; putting the contract in its name lets the consumer refuse a pack it can't read.

A model pack is a component like any other: its own folder
(`models/embedding-example-768d/`), `version.txt`, changelog and tags
(`models/embedding-example-768d/v1.0.1`), cut, built and promoted by the
same workflows. Three things are particular to it.

| Identity | For a pack |
| --- | --- |
| Contract | The version's major, and the suffix of the id the pack is hosted under: version `2.1.0` is served as `embedding-example-768d-v2`. It changes when data stored against the pack stops being valid |
| Version | SemVer in `version.txt`, whose major is the contract |
| Build | The archive's sha256, with its provenance |
| Stage | Which app record serves it: `test` is the Dev record, `prod` the Prod record |

| Change | Bump | Consumers |
| --- | --- | --- |
| A different model, dimension, pooling, normalization or tokenizer | Major: a new pack id, beside the old one | Rebuild what they stored. Installed apps keep the old pack |
| Retrained or requantized, equivalent by a stated test | Minor | Nothing required |
| Repackaged: metadata, config, a re-conversion of the same weights | Patch | Nothing |

- **Pin every source**: the upstream repo at a revision, a checksum for
  every download, a lockfile for the toolchain. The manifest records them
  with the converter's commit
- **A pack has no candidates.** A conversion isn't byte-identical between
  runs and the version is written inside the archive, so a release rebuilt
  after an `rc` would be different bytes from the ones tested. A pack is
  cut as a release, tried in `test`, and cut again as `+2` if it fails
- **Convert once, then move the file.** The tag can't rebuild the archive,
  so its GitHub Release holds the only copy, with its manifest, and every
  promotion uploads that file
- **It builds where its toolchain is**: a Mac runner with the pinned
  converter, not a hosted one
- **The consumer checks the contract exactly**, not by prefix, and records
  it with what it stores. A mismatch means rebuild
- **A store's own upload counter is delivery, not identity.** It differs
  per app record. Record it beside the digest
- **A hosted pack has one live version for every installed app**, so a
  pack an app version needs is promoted with that app or before it (Apple:
  in the same submission), and a pack no installed app can read is never
  promoted under an existing id
- **Fixture and sample files** fetched by CI or a build are pinned by
  sha256 in a committed manifest, and the fetch verifies them
- **On-disk formats, database schemas and index formats are contracts**:
  integers with migrations, unrelated to the app's version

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
| A hotfix to a release people have | `branch.yml -f action=open -f tag=v0.2.1`, then the fix by PR | The next patch, `v0.2.2` |
| A fix to a release nobody received, as when a store's review rejected it | The same | With `level=build`, the same version again: `v0.2.1+2` |
| Releasing a candidate after `main` has taken later work, or stabilizing one for a stated reason | `cut.yml -f at=v0.2.1-rc.2`, which opens it | The candidate's version, `v0.2.1` |

1. Open it at a tag.
2. PR any fix to it. `ci.yml` checks each PR.
3. Cut on it: `cut.yml -f type=release -f at=release/v0.2`, or `type=rc`
   first to try the fix in `test`.
4. The tag's release goes to `test` by itself. Promote it to `prod`.
5. Bring it back: merge `main` into the branch, open the branch's PR to
   `main`, and merge it. This is an agent's work or the Owner's, since the
   merge isn't always simple.
6. Close it: `branch.yml -f action=close`. It checks the release has been
   promoted to `prod` and the branch's PR is merged, then deletes the
   branch.

- **One release branch per component at a time.** While it is open,
  `cut.yml` refuses that component on `main`, and `promote.yml` moves only
  tags cut on the branch. A candidate from `main` wouldn't have the fix,
  and there is one `test` to try things in
- **`main` is merged into the branch last.** That merge settles conflicts
  on the branch, and after it nothing is cut there, so no tag on the
  branch ever contains `main`'s later work
- **`branch.yml` checks; it doesn't resolve.** If the branch's PR is open,
  up to date and green, closing merges it. Anything less and it stops,
  says what is missing, and prints the prompt for an agent: merge `main`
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
- **For something whose tag is its publication** (a Go module, a Swift
  package, an action) the release is always a new version, never `+N`
- **Nothing on the branch reaches `dev`.** `dev` is one slot, and it is
  `main`'s. The branch's work is seen first in `test`, from a cut
- **Its build codes sit between the release it starts from and `main`'s
  next build**, so the stores take them without an override. A branch
  opened later at the `+2` tag carries on from there
- **A fix that can wait for `main` needs no branch.** It merges to `main`
  and ships as the next release (flow 3)
- **Not covered: a branch kept alive for months**, such as an old major
  that still gets fixes. It waits until a product has to support two at
  once. When one does, it is treated as another product: its own release
  pipeline, bundle IDs and the rest

## Worked flows

Made-up commits, in a repo with one component. Each picture shows a flow's
branches and tags, what a build of each commit reads, what ran, and the
stage it reached; the table under it says the same in words. The pictures
are drawn from [flows.json](../plugins/personal/skills/personal-standards/standards/versioning-flows/flows.json)
by `personal-release/scripts/flows.py`.

| Stage | Servers it uses | An app | A package or CLI |
| --- | --- | --- | --- |
| `dev` | dev | Dev flavor | `dev` dist-tag |
| `test` | test | Test flavor | `foo-test` in the non-prod tap, for a CLI tied to servers |
| `staging` | staging | Staging flavor | `foo-staging` in the non-prod tap, for a CLI tied to servers |
| `beta` | prod | Beta flavor | `foo-beta`, the `beta` dist-tag |
| `prod` | prod | Prod flavor, then the store | `latest`, tap, bucket |

### 1. The happy path

![The happy path: branches, tags, what a build reads, what ran and the stage reached](../plugins/personal/skills/personal-standards/standards/versioning-flows/flow-1.svg)

| Commit | What happened | What ran | A build reads | Lands in |
| --- | --- | --- | --- | --- |
| `91c3e5a` | `0.2.0` is live | | `0.2.0+91c3e5a (146000)` | `prod` |
| `a1f0c22` | The same cut left `version.txt` at `0.2.1` | `dev.yml` | `0.2.1-dev+a1f0c22 (146100)` | `dev` |
| `abc1234` | A feature PR merged | `dev.yml` | `0.2.1-dev+abc1234 (146200)` | `dev` |
| `def5678` | `cut.yml -f type=rc -f level=patch` | `release.yml`, then `promote.yml -f tag=v0.2.1-rc.1 -f stage=test` by itself | `0.2.1-rc.1+def5678 (146300)` | `test` |
| | The Owner promotes | `promote.yml -f tag=v0.2.1-rc.1 -f stage=beta` | The same build | `beta` |
| `0a1b2c3` | A bug found in beta; the fix merged | `dev.yml` | `0.2.1-dev+0a1b2c3 (146400)` | `dev` |
| `5c6d7e8` | `cut.yml -f type=rc -f level=patch` | `release.yml`, then `test` by itself; the Owner promotes to `beta` | `0.2.1-rc.2+5c6d7e8 (146500)` | `test`, `beta` |
| `7d8e9f0` | `cut.yml -f type=release -f level=patch` | `release.yml`, then `test` by itself | `0.2.1+7d8e9f0 (146600)` | `test` |
| | The Owner promotes | `promote.yml -f tag=v0.2.1 -f stage=prod` | The same build | `beta`, then `prod`: servers, the stores, registries |
| `b2c3d4e` | The same cut left `version.txt` at `0.2.2` | `dev.yml` | `0.2.2-dev+b2c3d4e (146700)` | `dev` |

A cut's commit is also a commit on `main`, so `dev.yml` builds it as a dev
build too.

### 2. App Review rejects the release

The Prod upload of `v0.2.1` was submitted and rejected, and the fix needs
a new binary. Nobody received `0.2.1`, so the fix keeps the version.

![App Review rejects the release: branches, tags, what a build reads, what ran and the stage reached](../plugins/personal/skills/personal-standards/standards/versioning-flows/flow-2.svg)

| Commit | Branch | What happened | What ran | A build reads | Lands in |
| --- | --- | --- | --- | --- | --- |
| `7d8e9f0` | `main` | The release, submitted | `promote.yml -f tag=v0.2.1 -f stage=prod` | `0.2.1+7d8e9f0 (146600)` | `beta`, then `prod`: rejected. Its GitHub Release stays a pre-release |
| `b2c3d4e` | `main` | The same cut left `version.txt` at `0.2.2` | `dev.yml` | `0.2.2-dev+b2c3d4e (146700)` | `dev` |
| `c4d5e6f` | `release/v0.2` | `branch.yml -f action=open -f tag=v0.2.1`, then the fix merges to the branch | `ci.yml` | Built and tested | Nowhere |
| `4e5f6a7` | `release/v0.2` | `cut.yml -f type=release -f level=build -f at=release/v0.2`. Nobody received `0.2.1`, so it can be cut again as `v0.2.1+2` | `release.yml`, then `test` by itself | `0.2.1+4e5f6a7 (146602)` | `test` |
| | | The Owner promotes | `promote.yml -f tag=v0.2.1+2 -f stage=prod` | The same build. The store sees `0.2.1`, build `146602` | `beta`, then `prod`: submitted again |
| `f1a2b3c` | `release/v0.2` | Submitted. An agent merges `main` into the branch and opens its PR | `ci.yml` | Built and tested | Nowhere |
| `d6e7f80` | `main` | The PR merges: the fix and the changelog. `main` stays at `0.2.2` | `dev.yml` | `0.2.2-dev+d6e7f80 (146800)` | `dev` |
| | `release/v0.2` | `branch.yml -f action=close` checks it was promoted and merged, then deletes the branch | | | |

The tag's `+2` and the build's `+4e5f6a7` are separate things.

### 3. A fix that goes forward from `main`

`0.2.1` is live and `main` holds nothing else unreleased, so the fix is
simply the next release. No branch.

![A fix that goes forward from main: branches, tags, what a build reads, what ran and the stage reached](../plugins/personal/skills/personal-standards/standards/versioning-flows/flow-3.svg)

| Commit | What happened | What ran | A build reads | Lands in |
| --- | --- | --- | --- | --- |
| `e1f2a3b` | The fix merged | `dev.yml` | `0.2.2-dev+e1f2a3b (146800)` | `dev` |
| `f3a4b5c` | `cut.yml -f type=release -f level=patch`, with no candidate first | `release.yml`, then `test` by itself | `0.2.2+f3a4b5c (146900)` | `test` |
| | The Owner promotes | `promote.yml -f tag=v0.2.2 -f stage=prod` | The same build | `beta`, then `prod` |

### 4. A hotfix to a published release

`0.2.1` is live and `main` has later work. The mechanism is flow 2's; the
tag is the next patch because people have `0.2.1`. Nothing is cut from
`main` until the branch is back in.

![A hotfix to a published release: branches, tags, what a build reads, what ran and the stage reached](../plugins/personal/skills/personal-standards/standards/versioning-flows/flow-4.svg)

| Commit | Branch | What happened | What ran | A build reads | Lands in |
| --- | --- | --- | --- | --- | --- |
| `11aa22b` | `main` | Later work merged | `dev.yml` | `0.2.2-dev+11aa22b (146800)` | `dev` |
| `9a8b7c6` | `release/v0.2` | `branch.yml -f action=open -f tag=v0.2.1`, then the fix merges to the branch. From here `main` can't cut | `ci.yml` | Built and tested | Nowhere |
| `6f5e4d3` | `release/v0.2` | `cut.yml -f type=release -f at=release/v0.2` | `release.yml`, then `test` by itself | `0.2.2+6f5e4d3 (146602)` | `test` |
| | | The Owner promotes | `promote.yml -f tag=v0.2.2 -f stage=prod` | The same build | `beta`, then `prod` |
| `a7b6c5d` | `release/v0.2` | Released. An agent merges `main` into the branch and opens its PR | `ci.yml` | Built and tested | Nowhere |
| `5d4c3b2` | `main` | The PR merges: the fix, the `[v0.2.2]` changelog section, and `version.txt` at `0.2.3` | `dev.yml` | `0.2.3-dev+5d4c3b2 (146900)` | `dev` |
| | `release/v0.2` | `branch.yml -f action=close` checks it was promoted and merged, then deletes the branch | | | |
| `33cc44d` | `main` | With the branch gone, `main` can cut again: `cut.yml -f type=rc -f level=minor` | `release.yml`, then `test` by itself | `0.3.0-rc.1+33cc44d (147000)` | `test`, with the fix in it |

The branch's build codes, `146601` to `146603`, sit between the release
it starts from (`146600`) and `main`'s next commit (`146700`).

### 5. Releasing exactly what a candidate tested

`rc.2` passed, and `main` has since taken work meant for later. The cut is
given the candidate's tag and opens the release branch itself.

![Releasing exactly what a candidate tested: branches, tags, what a build reads, what ran and the stage reached](../plugins/personal/skills/personal-standards/standards/versioning-flows/flow-5.svg)

| Commit | Branch | What happened | What ran | A build reads | Lands in |
| --- | --- | --- | --- | --- | --- |
| `aa11bb2`, `cc33dd4` | `main` | Later work merged | `dev.yml` | `0.2.1-dev+cc33dd4 (146700)` | `dev` |
| `e7f8a9b` | `release/v0.2` | `cut.yml -f type=release -f at=v0.2.1-rc.2`. `main` has moved past the tag, so the cut opens the branch there | `release.yml`, then `test` by itself | `0.2.1+e7f8a9b (146501)` | `test`; then `beta` and `prod` on one promotion |
| `b8c9d0e` | `release/v0.2` | Released. An agent merges `main` into the branch and opens its PR | `ci.yml` | Built and tested | Nowhere |
| `6a5b4c3` | `main` | The PR merges: the dated changelog section, and `version.txt` at `0.2.2` | `dev.yml` | `0.2.2-dev+6a5b4c3 (146800)` | `dev` |
| | `release/v0.2` | `branch.yml -f action=close` checks it was promoted and merged, then deletes the branch | | | |

### Where a cut can be pointed

| `at` | The cut's commit lands on | Use it for |
| --- | --- | --- |
| `main` | `main` | A candidate. A release, when `main` holds nothing the candidate didn't |
| An open release branch | That branch | A hotfix |
| A tag or a commit that is `main`'s head | `main` | The same as `main` |
| A tag or a commit `main` has moved past | A release branch, opened there by the cut | A release of exactly what that candidate tested |

The cut refuses if the component already has a release branch open
somewhere else.

## Workflows

**Why:** a person or an agent should be able to operate any repo without learning it first. The same few files with the same names and inputs everywhere make that true, and one trigger per file means a run's name says why it ran.

| File | Trigger | Does |
| --- | --- | --- |
| `ci.yml` | A PR, and called by `dev.yml` and `release.yml` | Lint and tests. On a PR it also calls `build.yml` to prove it builds. Uploads nothing |
| `build.yml` | Called by the others, never started on its own | Builds a component's artifacts: the one place the build is written down |
| `dev.yml` | A merge to `main` | Calls `ci.yml` and `build.yml`, and when both pass deploys `dev`: dev's servers, the Dev flavor to TestFlight and Play's internal track, a dev package. No tag, no promotion |
| `cut.yml` | Dispatch: `component` and `level`, or `components`; `type`; `at` | Changelog, version files, the commit and the tag. Builds nothing |
| `release.yml` | A release tag is pushed | Calls `ci.yml` and `build.yml` for the tag, and when both pass attaches the artifacts to the tag's GitHub Release and starts the promotion to `test` |
| `promote.yml` | Dispatch from `main`: `tag`, `stage` | Moves what that tag's release built to a stage. Never builds |
| `branch.yml` | Dispatch: `action`, and a `tag` to open at | Opens a release branch, or closes one: checks it was promoted and merged, then deletes it |

```mermaid
flowchart TD
  PR["a pull request"] --> CI["ci.yml<br/>lint and tests"]
  MERGE["a merge to main"] --> DEV["dev.yml<br/>deploys the dev stage"]
  WHO["a dispatch, by the Owner<br/>or an agent"] --> CUT["cut.yml<br/>the commit and the tag"]
  WHO --> PROMOTE["promote.yml<br/>moves a tag's build to a stage"]
  WHO --> BRANCH["branch.yml<br/>opens or closes a release branch"]
  CUT -- "pushes a release tag" --> REL["release.yml<br/>builds the tag once"]
  REL -- "starts, for test" --> PROMOTE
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
  "`latest`, or a tag such as `api/v0.2.1-rc.2`"; `components` reads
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
  calls, so the run's step list reads as the procedure. The templates are
  the worked example of this, and a repo that adapts one keeps both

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
  `gh workflow run cut.yml -f type=rc -f level=patch`, then
  `gh workflow run promote.yml -f tag=v0.2.1-rc.1 -f stage=beta`
- **`promote.yml` is the only workflow that touches a stage after `dev`.**
  `release.yml` reaches `test` by dispatching it
- **Nothing is deployed or stored untested.** `dev.yml` and `release.yml`
  each call `ci.yml` and `build.yml` side by side and go on only when both
  pass. A squash merge can make a `main` no PR ever tested, and a tag's
  commit is new, so a green PR isn't taken as proof. `ci.yml` has no
  trigger of its own on `main`, so nothing runs twice
- **All three call `build.yml`**, so a tag is never the first run of a
  build step. `dev.yml` and `release.yml` share nothing else: `dev.yml`
  always ships, may float dependencies, and uses dev's credentials.
  `ci.yml` keeps its name: it is the required check on every PR
- **A repo with many components keeps one of each file**, calling a
  reusable workflow per component
- **`personal-release` carries the templates** and the facts script
