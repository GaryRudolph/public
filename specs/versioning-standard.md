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
| No pre-release suffixes | `-rc.N` on candidates and `-dev` on everything else that isn't a release. Only the real release reads `X.Y.Z` |
| `version.txt` holds the last release; a dev build is `2.4.0+abc1234` | `version.txt` holds the version `main` is working toward; a dev build is `2.4.1-dev+abc1234` |
| No stages between the tag and the public | `dev`, `test`, `beta`, `prod` |
| Every server environment rebuilds | A tag is built once and the same bytes move |
| Registries, taps and rolling tags move at the tag | They move at the `prod` promotion, and only forward |
| A failed release costs its number | A version is used up when it is published, not when it is tagged |
| A hotfix line is long-lived | A hotfix branch is short-lived: one at a time, deleted once its release is out and its PR back is merged |
| Release workflow, plus per-platform publish workflows | `dev.yml`, `cut.yml`, `release.yml`, `promote.yml`: one trigger each, the same names in every repo |
| Build code is the commit count | The commit count times 100, plus commits on a line, so a hotfix has room |
| Model assets not covered | A pack is an artifact with a contract, a version, a digest and stages |
| Contract hotfixes named `v2.1` | The name stays `v2`. The contract's document carries `2.1.0` |
| Unchanged | SemVer, integer-major contracts, one version per component, the Owner picks the level at the cut, `+<sha> (<buildCode>)` |

Contents: [Words](#words) · [Two regimes](#two-regimes) · [Version and build](#version-and-build) · [Stages](#stages) · [Cut](#cut) · [Release](#release) · [Promote](#promote) · [When something fails](#when-something-fails) · [Per-platform surfaces](#per-platform-surfaces) · [App flavors](#app-flavors) · [Components](#components) · [Model and data assets](#model-and-data-assets) · [Hotfix](#hotfix) · [Worked flows](#worked-flows) · [Workflows](#workflows)

## Words

"Environment" means three things, so it is never written bare.

| Term | Means | Values |
| --- | --- | --- |
| Stage | Where a build is in its life | `dev`, `test`, `beta`, `prod` |
| Server environment | Where servers and data run: a cloud project and a domain | dev, test, prod |
| GitHub environment | The GitHub Actions settings object that holds a job's secrets and deploy rules | One per component and stage, such as `api-prod` |

`beta` is a stage with no server environment of its own. It uses prod's.

## Two regimes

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
0.2.0+91c3e5a (146000)            the release v0.2.0
0.2.1-dev+abc1234 (147600)        a build of main after it
0.2.1-dev+abc1234.dirty (147600)  the same, built locally with uncommitted changes
0.2.1-rc.1+def5678 (148000)       the candidate v0.2.1-rc.1
0.2.1-rc.2+0a1b2c3 (148400)       the candidate v0.2.1-rc.2
0.2.1+7d8e9f0 (148500)            the release v0.2.1
```

### Version

- **`MAJOR`** breaks the public API, CLI or schema. **`MINOR`** adds,
  compatibly. **`PATCH`** fixes. On `0.x` a minor may break: say so in the
  changelog. Always three numbers: `0.2.0`, never `0.2` or `0.2.1.1`
- **`version.txt` holds the version `main` is working toward**, as plain
  `X.Y.Z`. A release cut leaves it at the next patch, and a cut at a higher
  level raises it. Only the cut rewrites it; a repo adopting this sets it
  once by hand
- **The label comes from who built it**, never from `version.txt`:

  | Built by | Label | Reads |
  | --- | --- | --- |
  | `dev.yml`, a local build, an IDE | `-dev` | `0.2.1-dev` |
  | `release.yml`, from a candidate tag | `-rc.N` | `0.2.1-rc.1` |
  | `release.yml`, from a release tag | none | `0.2.1` |

- **Only a real release reads `X.Y.Z`.** Anyone looking at an About screen
  or `--version` can tell a dev build, a candidate and the release apart
  without looking anything up
- **They sort the way they happened**: `0.2.0` < `0.2.1-dev` <
  `0.2.1-rc.1` < `0.2.1-rc.2` < `0.2.1`. Dev builds share one label and
  are ordered among themselves by build code
- **Two labels only.** No `-alpha` or `-beta`: every merge to `dev` is the
  alpha, and beta is a stage a candidate is promoted to. Never a letter run
  onto the version (`0.2.1b` isn't SemVer)

### Build

- **`+<sha>`** is the short commit, as SemVer build metadata. It appears
  where a person reads the version, never in a registry or store identity
  field
- **`.dirty`** is added by the build when `git status --porcelain` isn't
  empty. Nobody types it, and CI never shows it
- **`<buildCode>`** is the commit count with room for a line: the count at
  the point the branch left `main`, times 100, plus the commits on the
  branch since. On `main` that is the count times 100. A line's builds so
  sit above the release they fix and below `main`'s next build, and no two
  commits share a number. A line has room for 99 commits
- **`build-offset.txt`**, when a repo has one, is added to it, so a repo can
  adopt the scheme above a number its store record already holds
- **Full history in CI**: `fetch-depth: 0` on every checkout that computes
  a build code
- **Baked in at build time**, never read from git or the server at runtime,
  so the answer is the artifact's own
- **An IDE build computes it too.** Pressing Run in Xcode or Android Studio
  doesn't go through make, so the project has a build phase (a Run Script
  phase, a Gradle task) that writes the same constants from git. It is
  always a `-dev` build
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

| Stage | Server environment | Who reaches it | A build arrives by |
| --- | --- | --- | --- |
| `dev` | dev | The Owner | Every merge to `main` |
| `test` | test | The Owner, testers | Every release tag, automatically |
| `beta` | prod | Release-candidate testers | Promotion |
| `prod` | prod | Everyone | Promotion of a release, never of a candidate |

- **Stand up `dev` and `prod` first.** Add `test` when there is something
  to test that `dev` can't show, and `beta` when there are testers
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

`cut.yml`, dispatched with a `type` and a `level`, on the ref to cut from.

| Input | Values | Means |
| --- | --- | --- |
| `component` | A component's folder | Which component, in a repo with more than one |
| `type` | `rc`, `release` | A candidate, or the real release |
| `level` | `patch`, `minor`, `major` | How far the target is from the last published release |
| The ref | A branch or a tag | Where the cut's commit goes |

1. Refuse unless the tree is clean and CI is green on the ref's head.
2. Work out the target, `X.Y.Z`. On `main`: the component's last published
   release, bumped by the level. On a hotfix branch: the release it was
   branched from if that was never published, else its next patch.
3. Write the target into `version.txt` and the fields that follow it, if it
   isn't there. Fold the pending `.changelog/` fragments into
   `## [vX.Y.Z]`, adding to that section if an earlier candidate started
   it, and delete them. A release cut dates the section.
4. Commit: `cut vX.Y.Z-rc.N` or `release vX.Y.Z`. The commit may touch only
   version files, `CHANGELOG.md` and `.changelog/`.
5. Tag it, annotated: `vX.Y.Z-rc.N` with the next free `N`, or `vX.Y.Z`.
6. For a release on `main`, commit once more: `version.txt` to the next
   patch.
7. Push the branch and the tag in one `git push --atomic`.

- **The level is relative to the last published release**, not to
  `version.txt`. After `0.2.0`, `patch` means `0.2.1` however many times it
  is cut, so a second candidate is the same dispatch as the first. There is
  no "none"
- **It cuts where it is pointed.** On a branch, the commit goes on that
  branch. On a tag, it first creates `release/vX.Y` at the tag and commits
  there. To release exactly what a candidate tested after `main` has moved
  on, point the release cut at the candidate's tag
- **A cut that isn't on `main` opens a PR** carrying its commits to `main`,
  and is a hotfix ([Hotfix](#hotfix)): its level is always `patch`
- **The Owner picks the type, the level and the ref.** The agent proposes
  them with evidence: the pending fragment kinds, and the commits on the
  ref since the last candidate, which a release cut from there would ship
  untested
- **A release needs no candidate first.** A repo with no `test` or `beta`
  stage cuts `type=release` directly
- **A version is used up when it is published, not when it is tagged.** If
  `vX.Y.Z` exists and was never published, a release cut on its hotfix
  branch tags `vX.Y.Z+2`, then `+3`. It is the same version and the same
  changelog section, and its artifacts read `X.Y.Z`. The tag's `+2` and an
  artifact's `+<sha>` are separate: neither appears in the other
- **The cut builds nothing and uploads nothing.** The tag push starts
  `release.yml`
- **Pushed by a GitHub App token** held in the `release` GitHub
  environment. A `GITHUB_TOKEN` push starts no workflow, and a PAT is one
  person's access
- **A tag that was pushed is never moved or deleted.** Clones and module
  proxies keep the old one

## Release

`release.yml`, when a release tag is pushed: `vX.Y.Z-rc.N`, `vX.Y.Z` or
`vX.Y.Z+N`.

1. Checks the tag's `X.Y.Z` equals `version.txt` at that commit.
2. Builds every artifact once, with the tag's label.
3. Attaches them to a GitHub Release for the tag, with a manifest of their
   digests: a pre-release for a candidate, a draft for a release.
4. Dispatches `promote.yml` for `test`, where the repo has that stage.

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

`promote.yml`, dispatched from `main` with a `tag` and a `stage`:
`gh workflow run promote.yml -f tag=v0.2.1 -f stage=prod`.

- **It runs from `main`, on a named tag.** The pipeline's code is today's;
  the bytes are the tag's. It reads the manifest from the tag's GitHub
  Release, moves what the manifest names, and refuses a tag with no
  manifest. It never builds
- **A candidate goes to `test` and `beta`. Only a release goes to `prod`.**
  So nothing in `prod` ever reads `-rc`
- **A promotion makes no tag and no commit.** It records a deployment for
  the tag in the stage's GitHub environment, so "what is in `beta`" is that
  GitHub environment's latest deployment
- **The promotion to `prod` publishes**, in order: everything that can
  refuse the release (deploy and verify, submit to a store, publish to a
  registry); then the GitHub Release leaves draft, which is what uses up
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
| A release, before it is published: its build breaks, or a store's review rejects the binary | A hotfix on a branch from its tag | `vX.Y.Z+2`: the same version, the same changelog section |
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
| Android app | `versionName`, `versionCode` | `0.2.1-dev+abc1234`, `147600` | `0.2.1-rc.1`, `148000` | `0.2.1`, `1485` | Promote the release to production |
| Service | Image digest, `/health` | `0.2.1-dev+abc1234` | `0.2.1-rc.1+def5678` | `0.2.1+7d8e9f0` | Deploy the digest, shift traffic |
| Web app | Bundle, `/health.json` | `0.2.1-dev+abc1234` | `0.2.1-rc.1+def5678` | `0.2.1+7d8e9f0` | Release it to the live channel |
| CLI | `--version`, release assets | `0.2.1-dev+abc1234 (147600)` | `0.2.1-rc.1+def5678 (148000)`, on a GitHub pre-release | `0.2.1+7d8e9f0 (148500)` | Publish the GitHub Release, then tap and bucket |
| npm package | `package.json`, dist-tag | `0.2.1-dev.147600` on `dev`, if published | `0.2.1-rc.1` on `next`, if published | `0.2.1` | `latest` |
| PyPI package | The package version | `0.2.1.dev147600` | `0.2.1rc1` | `0.2.1` | Publish |
| VS Code extension | `package.json` | `0.2.1`, installed from the file | `0.2.1`, installed from the file | `0.2.1` | Publish to Marketplace and Open VSX |
| GitHub Action | Tags | `main` | `v0.2.1-rc.1` | `v0.2.1` | Move `v0` and `v0.2` |
| Go module, Swift package | Tags | A pseudo-version or branch | `v0.2.1-rc.1`, installable on request | `v0.2.1`, public at the tag | None |
| Public image | Tags on a digest | `sha-abc1234`, `dev` | `0.2.1-rc.1` | `0.2.1` | Move `0.2`, `0`, `latest` |
| Terraform root | The tag | Applied from `main` | Applied to `test` from the tag | Applied to `test` from the tag | Applied to `prod` from the tag |
| Model pack | Pack id, manifest | Local, version `0` | Archive and manifest on the GitHub Release | The same | The same file to the Prod record |

- **Store fields take dotted integers only**, so every build of a version
  is `0.2.1` there and the store tells them apart by build number. The
  label lives in the About string, which is ours
- **The VS Code Marketplace takes no pre-release tags**, so a dev build or
  a candidate is installed from its `.vsix`, never published
- **A pre-release on a registry always has an explicit dist-tag**, never
  `latest`
- **A static bundle is promotable only if it learns its servers at
  runtime**: it derives the API host from its own
  ([Environment Domains](../plugins/personal/skills/personal-standards/standards/architecture.md#environment-domains)).
  A bundle with the host compiled in is built once per server environment,
  from the tag, in the tag's run
- **One registry for the image.** Every server environment pulls the
  digest from a registry they can all read, or the promotion copies it
- **A GitHub Release exists only for an exact tag.** `vX` and `vX.Y` are
  plain tags that move, which is what lets the release be immutable
- **A TestFlight build expires after 90 days.** A tag older than that is
  cut again

## App flavors

Each flavor is its own bundle ID, URL scheme and store record, so flavors
install side by side and a dev build can't touch prod data on the device.

| Flavor | Bundle ID | Built from | Delivered by | Talks to |
| --- | --- | --- | --- | --- |
| Debug | `com.foo.app.debug` | A local or IDE build | Xcode | dev |
| Dev | `com.foo.app.dev` | Every merge, by `dev.yml` | TestFlight | dev |
| Test | `com.foo.app.test` | Every release tag | TestFlight | test |
| Beta | `com.foo.app.beta` | Every release tag | TestFlight | prod |
| Prod | `com.foo.app` | A release tag only, never a candidate | TestFlight, then the App Store | prod |

- **A merge uploads Dev and nothing else.** Beta and Prod talk to prod's
  servers, which move only at a release, so a build of `main` can call what
  prod doesn't have yet
- **A tag's flavors share one version and one build code.** They differ
  only in flavor config
- **Promotion is distribution.** `test` releases the Test upload to its
  group, `beta` the Beta upload, and `prod` submits the Prod upload that
  has been on TestFlight since the release was built. Nothing is rebuilt
  for review
- **A rejected binary is a hotfix that keeps its version**
  ([Hotfix](#hotfix)): the store still has `0.2.1` open, and the new build
  has a higher build number
- **A flavor needs a reason**: a different server environment, or sitting
  beside Prod. An app with no servers has Debug, Dev and Prod, and its
  `beta` is an external TestFlight group on the Prod record

## Components

One rule whether the code is a monorepo, one repo or many: every
releasable component has its own version.

- **A component is a folder that is released on its own**: `api/`,
  `web/app/`, `apple/`, `infra/`. In a repo with one component it is the
  root
- **Everything about its version lives in its folder**: `version.txt`,
  `CHANGELOG.md` and `.changelog/`. Lift the folder into a repo of its own
  and nothing about its versioning changes. There is no root file listing
  versions: two cuts would edit the same lines, and a bump to one
  component would read as a change to all of them
- **Its tags carry its path**: `api/v0.2.1-rc.1`, `web/app/v1.4.0`,
  `apple/v2.0.0+2`. The root component's tags have no prefix. Patterns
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
- **No root changelog.** The repo's GitHub Releases page already lists
  every component's releases in order. A curated one waits until someone
  needs it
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

A model pack is an artifact. It gets the same identities, and one more.

| Identity | For a pack |
| --- | --- |
| Contract | An integer in the pack id: `embedding-example-768d-v1`. It changes when data stored against the pack stops being valid |
| Version | SemVer, whose major is the contract |
| Build | The archive's sha256, with its provenance |
| Stage | Which app record or manifest serves it |

| Change | Bump | Consumers |
| --- | --- | --- |
| A different model, dimension, pooling, normalization or tokenizer | Major: a new pack id, beside the old one | Rebuild what they stored. Installed apps keep the old pack |
| Retrained or requantized, equivalent by a stated test | Minor | Nothing required |
| Repackaged: metadata, config, a re-conversion of the same weights | Patch | Nothing |

- **Pin every source**: the upstream repo at a revision, a checksum for
  every download, a lockfile for the toolchain. The manifest records them
  with the converter's commit
- **Convert once, then move the file.** A conversion isn't byte-identical
  between runs, so the tested archive is the only one that ships. The tag
  can't rebuild it, so the GitHub Release holds the only copy: attach the
  archive and its manifest to the pack's release (`models/<pack>/vX.Y.Z`)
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

## Hotfix

A fix to something already cut, without what `main` has taken since. It
always happens on a branch.

1. Create the branch at the tag being fixed: `release/v0.2`, or
   `release/api/v0.2` for a component. A cut pointed at a tag creates it. A
   fix that has to land first needs the branch first, which is one command.
2. PR the fix to the branch. `ci.yml` builds and tests it.
3. Dispatch `cut.yml` on the branch with `type=release`, or `type=rc` first
   to try it in `test`.
4. The tag's release goes to `test` by itself. Promote it to `prod`.
5. Merge the cut's PR back to `main`, and delete the branch.

- **The tag depends on whether the release being fixed was published.**
  Published: the next patch, `v0.2.2`. Never published, as when a store's
  review rejected it: the same version again, `v0.2.1+2`
- **For something whose tag is its publication** (a Go module, a Swift
  package, an action) it is always the next patch
- **The PR back carries the fix and the changelog section**, and leaves
  `main`'s `version.txt` above the hotfix: untouched after a `+N`, the
  patch after a new version, and never lowered. `main` never has to step
  its number back
- **One hotfix branch at a time, per component.** While it exists,
  `cut.yml` refuses that component on `main` and `promote.yml` moves only
  the hotfix's tags. Anything released from `main` meanwhile would ship
  without the fix
- **The branch is closed by deleting it**, once its release is published
  and its PR back is merged. A second rejection before that is another fix
  on the same branch and the next `+N`
- **Nothing on the branch reaches `dev`.** `dev` is one slot, and it is
  `main`'s. A hotfix is seen first in `test`, from a cut
- **Its build codes sit between the release it fixes and `main`'s next
  build**, so the stores take them without an override
- **The Mac App Store wants every upload to a record to be higher than the
  last.** If a later candidate from `main` was already uploaded to the
  Beta record before the hotfix began, the hotfix's Beta upload is
  refused. Skip that flavor
- **A fix that can wait for `main` isn't a hotfix.** It merges to `main`
  and ships as the next release (flow 3)
- **Not covered: a line kept alive for months**, such as an old major that
  still gets fixes. It waits until a product has to support two at once

## Worked flows

Made-up commits. Each table row is a commit or a dispatch: what ran, what a
build from it reads, and where it landed.

| Stage | Servers it uses | An app | A package or CLI |
| --- | --- | --- | --- |
| `dev` | dev | Dev flavor | `dev` dist-tag |
| `test` | test | Test flavor | None |
| `beta` | prod | Beta flavor | A pre-release, `next` |
| `prod` | prod | Prod flavor, then the store | `latest`, tap, bucket |

### 1. The happy path

```mermaid
gitGraph
  commit id: "91c3e5a" tag: "v0.2.0"
  commit id: "a1f0c22"
  commit id: "abc1234"
  commit id: "def5678" tag: "v0.2.1-rc.1"
  commit id: "0a1b2c3"
  commit id: "5c6d7e8" tag: "v0.2.1-rc.2"
  commit id: "7d8e9f0" tag: "v0.2.1"
  commit id: "b2c3d4e"
```

| Commit | What happened | What ran | A build reads | Lands in |
| --- | --- | --- | --- | --- |
| `91c3e5a` | `0.2.0` is live | | `0.2.0+91c3e5a (146000)` | `prod` |
| `a1f0c22` | The same cut left `version.txt` at `0.2.1` | `dev.yml` | `0.2.1-dev+a1f0c22 (146100)` | `dev` |
| `abc1234` | A feature PR merged | `dev.yml` | `0.2.1-dev+abc1234 (146200)` | `dev` |
| `def5678` | `cut.yml --ref main -f type=rc -f level=patch` | `release.yml`, then `promote.yml -f tag=v0.2.1-rc.1 -f stage=test` by itself | `0.2.1-rc.1+def5678 (146300)` | `test` |
| | The Owner promotes | `promote.yml -f tag=v0.2.1-rc.1 -f stage=beta` | The same build | `beta` |
| `0a1b2c3` | A bug found in beta; the fix merged | `dev.yml` | `0.2.1-dev+0a1b2c3 (146400)` | `dev` |
| `5c6d7e8` | `cut.yml --ref main -f type=rc -f level=patch` | `release.yml`, then `test` by itself; the Owner promotes to `beta` | `0.2.1-rc.2+5c6d7e8 (146500)` | `test`, `beta` |
| `7d8e9f0` | `cut.yml --ref main -f type=release -f level=patch` | `release.yml`, then `test` by itself | `0.2.1+7d8e9f0 (146600)` | `test` |
| | The Owner promotes | `promote.yml -f tag=v0.2.1 -f stage=prod` | The same build | `prod`: servers, the stores, registries |
| `b2c3d4e` | The same cut left `version.txt` at `0.2.2` | `dev.yml` | `0.2.2-dev+b2c3d4e (146700)` | `dev` |

A cut's commit is also a commit on `main`, so `dev.yml` builds it as a dev
build too.

### 2. App Review rejects the release

A hotfix to a release nobody received. The Prod upload of `v0.2.1` was
submitted and rejected, and the fix needs a new binary. Nothing was
published, so the hotfix keeps the version.

```mermaid
gitGraph
  commit id: "7d8e9f0" tag: "v0.2.1"
  branch release/v0.2
  checkout main
  commit id: "b2c3d4e"
  checkout release/v0.2
  commit id: "c4d5e6f"
  commit id: "4e5f6a7" tag: "v0.2.1+2"
  checkout main
  commit id: "d6e7f80"
```

| Commit | Branch | What happened | What ran | A build reads | Lands in |
| --- | --- | --- | --- | --- | --- |
| `7d8e9f0` | `main` | The release, submitted | `promote.yml -f tag=v0.2.1 -f stage=prod` | `0.2.1+7d8e9f0 (146600)` | Rejected. Its GitHub Release stays a draft |
| `b2c3d4e` | `main` | The same cut left `version.txt` at `0.2.2` | `dev.yml` | `0.2.2-dev+b2c3d4e (146700)` | `dev` |
| `c4d5e6f` | `release/v0.2` | The branch is created at `v0.2.1`, and the fix merges to it | `ci.yml` | Built and tested | Nowhere |
| `4e5f6a7` | `release/v0.2` | `cut.yml --ref release/v0.2 -f type=release`. `0.2.1` was never published, so the tag is `v0.2.1+2` | `release.yml`, then `test` by itself | `0.2.1+4e5f6a7 (146602)` | `test` |
| | | The Owner promotes | `promote.yml -f tag=v0.2.1+2 -f stage=prod` | The same build. The store sees `0.2.1`, build `146602` | `prod`. Its GitHub Release is published |
| `d6e7f80` | `main` | The cut's PR back: the fix and the changelog. `main` stays at `0.2.2`. The branch is deleted | `dev.yml` | `0.2.2-dev+d6e7f80 (146800)` | `dev` |

The tag's `+2` and the build's `+4e5f6a7` are separate things.

### 3. A hotfix from `main`

`0.2.1` is live and `main` holds nothing else unreleased, so the fix goes
forward as the next release. No branch, and not a hotfix in the sense
above.

```mermaid
gitGraph
  commit id: "7d8e9f0" tag: "v0.2.1"
  commit id: "b2c3d4e"
  commit id: "e1f2a3b"
  commit id: "f3a4b5c" tag: "v0.2.2"
  commit id: "a9b8c7d"
```

| Commit | What happened | What ran | A build reads | Lands in |
| --- | --- | --- | --- | --- |
| `e1f2a3b` | The fix merged | `dev.yml` | `0.2.2-dev+e1f2a3b (146800)` | `dev` |
| `f3a4b5c` | `cut.yml --ref main -f type=release -f level=patch`, with no candidate first | `release.yml`, then `test` by itself | `0.2.2+f3a4b5c (146900)` | `test` |
| | The Owner promotes | `promote.yml -f tag=v0.2.2 -f stage=prod` | The same build | `prod` |

### 4. A hotfix to a published release

`0.2.1` is live. `main` already carries `0.3.0` work, with a candidate in
beta. The mechanism is flow 2's; the tag is the next patch because `0.2.1`
was published.

```mermaid
gitGraph
  commit id: "7d8e9f0" tag: "v0.2.1"
  branch release/v0.2
  checkout main
  commit id: "b2c3d4e"
  commit id: "11aa22b"
  commit id: "33cc44d" tag: "v0.3.0-rc.1"
  checkout release/v0.2
  commit id: "9a8b7c6"
  commit id: "6f5e4d3" tag: "v0.2.2"
  checkout main
  commit id: "5d4c3b2"
```

| Commit | Branch | What happened | What ran | A build reads | Lands in |
| --- | --- | --- | --- | --- | --- |
| `33cc44d` | `main` | `cut.yml --ref main -f type=rc -f level=minor` | `release.yml`; promoted to `beta` | `0.3.0-rc.1+33cc44d (146900)` | `test`, `beta` |
| `9a8b7c6` | `release/v0.2` | The branch is created at `v0.2.1`, and the fix merges to it. From here `main` can't cut or promote | `ci.yml` | Built and tested | Nowhere |
| `6f5e4d3` | `release/v0.2` | `cut.yml --ref release/v0.2 -f type=release` | `release.yml`, then `test` by itself | `0.2.2+6f5e4d3 (146602)` | `test` |
| | | The Owner promotes | `promote.yml -f tag=v0.2.2 -f stage=prod` | The same build | `prod`. `0.3.0` isn't released, so `0.2.2` is the newest and the pointers move |
| `5d4c3b2` | `main` | The cut's PR back: the fix and the `[v0.2.2]` changelog section. The branch is deleted, and `main` can cut again | `dev.yml` | `0.3.0-dev+5d4c3b2 (147000)` | `dev` |

The branch's build codes, `146601` and `146602`, sit between the release
they fix (`146600`) and `main`'s next commit (`146700`).

### 5. Releasing exactly what a candidate tested

`rc.2` passed, and `main` has since taken work meant for later. The release
cut is pointed at the candidate's tag, and makes the branch itself.

```mermaid
gitGraph
  commit id: "5c6d7e8" tag: "v0.2.1-rc.2"
  branch release/v0.2
  checkout main
  commit id: "aa11bb2"
  commit id: "cc33dd4"
  checkout release/v0.2
  commit id: "e7f8a9b" tag: "v0.2.1"
  checkout main
  commit id: "6a5b4c3"
```

| Commit | Branch | What happened | What ran | A build reads | Lands in |
| --- | --- | --- | --- | --- | --- |
| `aa11bb2`, `cc33dd4` | `main` | Later work merged | `dev.yml` | `0.2.1-dev+cc33dd4 (146700)` | `dev` |
| `e7f8a9b` | `release/v0.2` | `cut.yml --ref v0.2.1-rc.2 -f type=release -f level=patch`. The cut creates the branch at the tag | `release.yml`, then `test` by itself | `0.2.1+e7f8a9b (146501)` | `test`, then `prod` on a promotion |
| `6a5b4c3` | `main` | The cut's PR back: the dated changelog section, and `version.txt` at `0.2.2`. The branch is deleted | `dev.yml` | `0.2.2-dev+6a5b4c3 (146800)` | `dev` |

### Where a cut can be pointed

| `--ref` | The cut's commit lands on | Use it for |
| --- | --- | --- |
| `main` | `main` | A candidate. A release, when `main` holds nothing the candidate didn't |
| A hotfix branch, `release/v0.2` | That branch | A hotfix |
| A tag, `v0.2.1-rc.2` | `release/v0.2`, created at the tag | A release of exactly what that candidate tested |
| A bare commit | Nowhere: GitHub dispatches on a branch or a tag | Branch or tag it first |

## Workflows

| File | Trigger | Does |
| --- | --- | --- |
| `ci.yml` | PRs, `main`, hotfix branches | Tests. Builds what a release builds, uploads nothing |
| `dev.yml` | A merge to `main` | Builds and deploys `dev`: dev's servers, the Dev flavor to TestFlight and Play's internal track, a dev package. No tag, no promotion |
| `cut.yml` | Dispatch on a ref: `component`, `type`, `level` | Changelog, version files, the commit and the tag. Builds nothing |
| `release.yml` | A release tag is pushed | Builds every artifact once, attaches them to the tag's GitHub Release, starts the promotion to `test` |
| `promote.yml` | Dispatch from `main`: `tag`, `stage` | Moves what that tag's release built to a stage. Never builds |

- **One trigger per file.** A workflow that does different things
  depending on how it was started has to be worked out before a run can be
  read
- **The same names in every repo**, so a handoff reads the same
  everywhere:
  `gh workflow run cut.yml --ref main -f type=rc -f level=patch`, then
  `gh workflow run promote.yml -f tag=v0.2.1-rc.1 -f stage=beta`
- **`promote.yml` is the only workflow that touches a stage after `dev`.**
  `release.yml` reaches `test` by dispatching it
- **`dev.yml` and `release.yml` share the build**, as make targets or a
  reusable workflow, so a tag is never the first run of a build step. They
  share nothing else: `dev.yml` always ships, may float dependencies, and
  uses dev's credentials
- **A repo with many components keeps one of each file**, calling a
  reusable workflow per component
- **`personal-release` carries the templates** and the facts script
