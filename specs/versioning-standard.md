# Versioning and release standard (proposed)

The rules that would replace `standards/versioning.md`, written in that
file's form so it can be read as the standard. The reasons, the variants
that were turned down and the evidence from the repos are in
[versioning-tradeoffs.md](versioning-tradeoffs.md).

Status: proposed, and behind the walk. The Owner has since chosen
rc-labelled builds, a separately cut release and a `release.yml` in place
of `candidate.yml` (tradeoffs §12, "Decided"); the Cut, Candidate and
Promote sections below still describe the earlier same-bytes design and
are rewritten when the flow is agreed. It assumes the recommended answer
to each open decision in the tradeoffs doc (§12). Not in force: `standards/versioning.md`
is unchanged. The plan that applies it runs `personal-mvb` over each rule
here before any of them is written into `plugins/`. One open decision
would change the examples throughout: the build number (tradeoffs §12 l).
This draft shows today's form.

| Today's standard | Proposed |
| --- | --- |
| A tag is a release: the tag push builds and publishes | A cut tags a **candidate**, `vX.Y.Z-rc.N`. It is built once, and that build is **promoted**. The one that reaches `prod` is tagged `vX.Y.Z` |
| No pre-release suffixes | `-rc.N`, on candidate tags only. An artifact's own version never carries it |
| No stages between the tag and the public | `dev`, `test`, `beta`, `prod`, each optional but the first and last |
| Every environment rebuilds | Build once at the tag, move the same bytes |
| Registries, taps and rolling tags move at the tag | They move at the `prod` promotion, and only forward |
| One version line per deployable | One version line per repo, and a cut builds only what changed |
| Release workflow, plus per-platform publish workflows | `dev.yml`, `cut.yml`, `candidate.yml` and `promote.yml`: one trigger each, the same names in every repo |
| Model assets not covered | A pack is an artifact with a contract, a version, a digest and stages |
| Contract hotfixes named `v2.1` | The name stays `v2`. The contract's document carries `2.1.0` |
| Unchanged | SemVer, integer-major contracts, `version.txt` holds the last cut, the lazy bump, `<version>+<sha> (<buildCode>)`, commit-count build code, hotfix lines |

Contents: [Two regimes](#two-regimes) · [Version, build, stage](#version-build-stage) · [Stages](#stages) · [Cut](#cut) · [Candidate](#candidate) · [Promote](#promote) · [Per-platform surfaces](#per-platform-surfaces) · [App flavors](#app-flavors) · [Monorepos](#monorepos) · [Model and data assets](#model-and-data-assets) · [Hotfix](#hotfix) · [Workflows](#workflows)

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
  Consumers address the major and nothing else, because additive and
  corrective changes never ask them to choose. The contract's own document
  may carry the full version, with its major equal to the name: an OpenAPI
  `info.version: 1.3.0` behind `/api/v1`, where the minor counts additions
  and the patch corrections. Minor and patch never appear in a path, a
  header or a file's version line
- **A contract is not a tag.** It lives where it is exposed (a path segment,
  a `{Product}-Version` header, a line in the file, a pack id) and the
  artifact that implements it is tagged under Regime 2

## Version, build, stage

Three identities, never mixed.

| Identity | Answers | Form | Set by |
| --- | --- | --- | --- |
| Version | What is this? | `2.5.0` | The Owner, at a cut |
| Build | Which exact build? | `+def5678 (1470)` | Git, at build time |
| Stage | Where is it? | `dev`, `test`, `beta`, `prod` | A promotion |

### Version

- **`MAJOR`** breaks the public API, CLI or schema. **`MINOR`** adds,
  compatibly. **`PATCH`** fixes. On `0.x` a minor may break: say so in the
  changelog
- **`version.txt` holds the last cut version**: the one in candidacy, or
  once its final tag exists, the one released. Never a guess at the next.
  Only the cut rewrites it. Other version fields (`package.json`, `Cargo.toml`,
  `pyproject.toml`) are rewritten with it or read it at build time
- **The only suffix is `-rc.N`, and only on a candidate's tag.** No
  artifact's own version carries it, so the candidate that passes ships as
  it is. No `-beta`, no `-alpha`, and never a letter run onto the version
  (`2.5.0b` isn't SemVer)
- **Every build of a version is one train, ordered by build code.**
  `2.5.0+abc1234 (1472)` is a build of `main` on `2.5.0`; whether it is
  before or after the release is its build code against the release's.
  SemVer ignores build metadata, so these builds tie as versions: that is
  why the build code is always shown beside it

### Build

```text
2.4.0+abc1234 (1469)          a build of main after v2.4.0 was released
2.5.0+def5678 (1470)          the candidate tagged v2.5.0-rc.1, in every stage it reaches
2.5.0+0a1b2c3 (1473)          the candidate tagged v2.5.0-rc.2, and v2.5.0 once it reaches prod
2.5.0+0a1b2c3.dirty (1473)    a local build with uncommitted changes
```

- **`+<sha>`** is the short commit, as SemVer build metadata. It appears
  where a person reads the version, never in a registry or store identity
  field
- **`<buildCode>`** is `git rev-list --count HEAD`, plus the integer in
  `build-offset.txt` when the repo has one. The offset exists so a repo can
  adopt the scheme above a number its store record already holds, or stay
  monotonic across a repo merge or split. It is only ever raised
- **Full history in CI**: `fetch-depth: 0` on every checkout that computes
  a build code
- **The same string on a tagged build.** A candidate is
  `2.5.0+def5678 (1470)`, not a bare `2.5.0` and not `2.5.0-rc.1`
- **Baked in at build time**, never read from git or the environment at
  runtime, so the answer is the artifact's own
- **Shown where a person can reach it**:

  | Artifact | Where |
  | --- | --- |
  | App | About screen, and any diagnostics export |
  | CLI | `--version` |
  | Web app | `/health.json` and its HTML page, the `{Product}-Build` header, a footer or About |
  | Service | `/health` `build` object, the startup log line |
  | Image | OCI labels `org.opencontainers.image.version` and `.revision` |
  | Model pack | Its manifest, and the app's diagnostics |

### Stage

- **The stage is not in the version string and not in the artifact.** A
  build doesn't change when it moves. No stage labels such as "beta" beside it
- **The runtime reports its stage from deploy-time data**: a service reads
  `build.environment` from its environment, and a static site's deploy
  writes it into `health.json`, the one file a promotion may rewrite
- **The exception is an app flavor**, whose bundle ID and backend are
  signed in ([App flavors](#app-flavors))

## Stages

| Stage | Backend | Who reaches it | A build arrives by |
| --- | --- | --- | --- |
| `dev` | dev | The Owner | Every merge to `main` |
| `test` | test | The Owner, testers | The candidate's build, automatically |
| `beta` | prod | Release-candidate testers | Promotion |
| `prod` | prod | Everyone | Promotion |

- **Stand up `dev` and `prod` first.** Add `test` when there is something
  to test that `dev` can't show, and `beta` when there are testers. A repo
  with neither may promote a candidate to `prod` automatically
- **`beta` is on the prod backend**, so only a client has one: an app
  flavor, a web preview channel, a package dist-tag. A service has no beta
- **`dev` may float, a candidate may not.** A dev build can track an
  unreleased dependency (`@next`). A candidate builds from the lockfile
- **An artifact has only the stages that mean something for it**
  ([Per-platform surfaces](#per-platform-surfaces))

## Cut

`cut.yml`, dispatched with `level: patch | minor | major`. The level is
always relative to the last final release.

1. Refuse unless on `main` or a line branch ([Hotfix](#hotfix)), the tree
   is clean, and CI is green on `HEAD`.
2. Work out the target, `X.Y.Z`: the last final tag bumped by the level.
   The candidate number `N` is one more than the `vX.Y.Z-rc.*` tags that
   exist.
3. Write the target into `version.txt` and the fields that follow it, if
   it isn't there already. Fold the pending `.changelog/` fragments into
   `## [vX.Y.Z] - YYYY-MM-DD`, adding to that section if an earlier
   candidate started it, and delete them.
4. Commit `candidate vX.Y.Z-rc.N`. The commit may touch only version
   files, `CHANGELOG.md` and `.changelog/`.
5. Tag `vX.Y.Z-rc.N`, annotated.
6. Push the branch and the tag in one `git push --atomic`.

- **The Owner picks the level.** The agent proposes one with a sentence of
  evidence: the pending fragment kinds and the commits since the last
  final tag
- **A second cut at the same level is the next candidate.** Nothing is
  bumped; `rc.1` is left where it is and `rc.2` is tagged
- **A different level changes the target.** The open changelog section is
  retitled and the candidates start again at `rc.1`. The version that was
  in candidacy was never released, so nothing is lost
- **The cut builds nothing and uploads nothing.** The tag push starts
  `candidate.yml`
- **Pushed by a GitHub App token** held in the `release` environment, which
  only `main` and line branches may enter. A `GITHUB_TOKEN` push starts no
  workflow, and a PAT is one person's access
- **A tag that was pushed is never moved or deleted.** Clones and module
  proxies keep the old one, and the stores and registries won't take a
  version twice. A candidate that fails is what `rc.N+1` is for

## Candidate

`candidate.yml`, when a `vX.Y.Z-rc.N` tag is pushed:

1. Checks the tag's version equals `version.txt`.
2. Builds every artifact once. Each says `X.Y.Z+<sha> (<buildCode>)`.
3. Puts them on the shelf with a manifest of their digests.
4. Dispatches `promote.yml` for each stage the repo marks automatic.

- **The shelf** is a GitHub pre-release for the candidate tag (binaries,
  tarballs, bundles, the manifest), plus the registry or store that holds
  what can't be a file: an image by digest, a TestFlight or Play internal
  build
- **A store upload is shelving, not distribution.** `candidate.yml` uploads
  each cut flavor to TestFlight and Play's internal track, so processing
  and validation are done before anyone wants the build. Nobody outside
  the team receives it until a promotion
- **`test` is the automatic stage**, where a repo has one. `beta` and
  `prod` wait for the Owner. A repo with neither may mark `prod`
  automatic, which is the tag-publishes flow it has today
- **Nothing public moves for a candidate.** No registry publish, no tap,
  no rolling tag, no `latest`. A default install never resolves to an
  `rc`: Go's `@latest`, a Swift package range and `vX` all skip it
- **A registry's copy of a candidate is relabelled.** Where outside
  testers need one (npm's `next`, a PyPI pre-release), publish a twin of
  the shelved package as `X.Y.Z-rc.N`, with an explicit dist-tag. The
  registry won't take `X.Y.Z` twice, and the shelved `X.Y.Z` is what ships
- **A candidate that fails is left behind.** The fix lands on `main` and
  the next cut is `rc.N+1`

## Promote

`promote.yml`, dispatched from `main` with a `candidate` and a `stage`:
`gh workflow run promote.yml -f candidate=v2.5.0-rc.2 -f stage=prod`.

- **It runs from `main`, on a named candidate.** The pipeline's code is
  today's; the bytes are the candidate's. It reads the manifest from the
  candidate's pre-release and deploys what the manifest names, and refuses
  an input that isn't a candidate tag with a manifest. Prod credentials go
  only to this workflow on `main`
- **A promotion to `test` or `beta` makes no tag and no commit.** It
  records a deployment for the candidate's tag in the stage's GitHub
  environment, so "what is in `beta`" is that environment's latest
  deployment
- **The promotion to `prod` makes the release.** In order: everything that
  can refuse it (deploy and verify, submit to a store, publish to a
  registry); then the tag `vX.Y.Z` on the candidate's commit and a GitHub
  Release for it holding the candidate's own files; then the pointers,
  which only point at that release. The final tag is pushed with the job's
  token, so it starts no build
- **Every step skips what is already done**, so a promotion that stops
  partway is dispatched again. Never repair one by removing a tag
- **Once the final tag exists, the version is released.** A fault found
  after that is the next patch
- **Promotion moves the shelf's bytes. It never builds.** If the artifact
  isn't on the shelf, the run fails
- **Stages go in order.** Skipping one is the Owner's call, made in the
  dispatch
- **The dispatch is the approval.** No required reviewers: below GitHub
  Enterprise they exist only for public repos, and for one person a second
  click adds nothing. Each stage is a GitHub environment, for its secrets
  and its deployment record. An agent promotes to `prod` only on the
  Owner's word for that candidate
- **Pointers only move forward.** `latest`, a Homebrew formula, a Scoop
  manifest, `vX` and `vX.Y`, an image's `2.5` and `2`: each moves only when
  the tag is the newest version. A hotfix to an old line gets its release
  and nothing else
- **Verify every deploy** by polling the health document until
  `build.commit` is the candidate's commit ([architecture.md](../plugins/personal/skills/personal-standards/standards/architecture.md#deploy-verification))
- **Roll back by promoting an earlier release's candidate** to that stage. A registry can't
  roll back: deprecate or yank, and fix forward
- **Order across artifacts**: a service change a client needs is in `prod`
  before that client's `beta`. Infra first, then services, then clients

### When something fails

No failure uses up a version. Before the final tag, every retry is the
same `X.Y.Z`.

| What failed | What to do | A new tag? |
| --- | --- | --- |
| The candidate's build, on a flake or an outage | Re-run the failed jobs. A job skips what is already on the shelf, such as a build number a store has taken | No |
| The candidate's build, on a bug in the pipeline or the code | Fix it on `main`, cut again at the same level | `rc.N+1`: the same version and the same changelog section |
| The candidate, in testing | Fix it on `main`, cut again at the same level | `rc.N+1` |
| A promotion, on a flake or an outage | Re-run it | No |
| A promotion, on a bug in the pipeline | Fix it on `main`, dispatch again for the same candidate | No |
| The `prod` promotion, partway through | The same. Each step skips what is done, and the final tag goes on only after everything that can refuse the release has taken it | No |
| The release, after its final tag exists | The next patch | `vX.Y.(Z+1)-rc.1` |

- **A candidate's build runs from its tag**, with the tag's own workflow
  and scripts, so a bug there is a commit, and a commit is a new
  candidate. That is cheap: nothing is bumped and the changelog section is
  the same one
- **A promotion's bug is never a new candidate**, since its code is
  `main`'s

## Per-platform surfaces

The practice is constant and the fields differ. Example: `2.4.0` was the
last cut, and the next is `2.5.0` at build `1470`. The BNF grammars and the
per-language bake-in table in today's `versioning.md` carry over as they
are.

| Artifact | Fields | A `dev` build | A candidate (`v2.5.0-rc.1`) | `beta` | `prod` promotion (adds `v2.5.0`) |
| --- | --- | --- | --- | --- | --- |
| iOS, macOS app | `CFBundleShortVersionString`, `CFBundleVersion` | `2.4.0`, `1469`, Dev flavor | `2.5.0`, `1470`, each cut flavor, on TestFlight | Beta flavor to its testers | The Prod upload is submitted, then released |
| Android app | `versionName`, `versionCode` | `2.4.0+abc1234`, `1469`, Dev flavor | `2.5.0`, `1470`, Play internal track | Closed track | Promote the release to production |
| Service | Image digest, `/health` | `2.4.0+abc1234` | `2.5.0+def5678`, one digest | None | Deploy the digest, shift traffic |
| Web app | Bundle, `/health.json` | `2.4.0+abc1234` | `2.5.0+def5678`, one bundle | Preview channel on the prod site | Release it to the live channel |
| CLI | `--version`, release assets | `2.4.0+abc1234 (1469)` | `2.5.0+def5678 (1470)`, on a GitHub pre-release | The pre-release itself | Attach the same binaries to the release, then tap and bucket |
| npm package | `package.json`, dist-tag | `0.0.0-dev.1469.gabc1234` on `next`, if a canary is published | `2.5.0` tarball on the shelf | A `2.5.0-rc.1` twin on `next`, if wanted | The shelved `2.5.0` on `latest` |
| PyPI, crates, Maven | The package version | Local only | `2.5.0` on the shelf | A pre-release twin, if wanted | Publish |
| VS Code extension | `package.json` | `2.4.0` | `2.5.0` `.vsix` on the shelf | Install from the file | Publish to Marketplace and Open VSX |
| GitHub Action | Tags | `main` | `v2.5.0-rc.1` | Pin `v2.5.0-rc.1` | `v2.5.0`, then move `v2` and `v2.5` |
| Go module, Swift package | Tags | A pseudo-version or branch | `v2.5.0-rc.1`, installable on request | The same | `v2.5.0` |
| Public image | Tags on one digest | `sha-abc1234`, `dev` | `2.5.0-rc.1` | None | Add `2.5.0`, move `2.5`, `2`, `latest` |
| Terraform root | The tag | Applied from `main` | Applied to `test` from the candidate tag | None | Applied to `prod` from the same commit |
| Model pack | Pack id, manifest | Local, version `0` | Archive and manifest on the shelf | Dev app record | The same file to the Prod record |

- **Store fields take dotted integers only.** `+sha` lives in the About
  string
- **A dev build published to a registry sits outside the version line**:
  `0.0.0-dev.<buildCode>.g<sha>`, under a dist-tag, never `latest`. It
  claims no place before or after any release
- **A dev build never goes to the app record that releases.** Apple doesn't
  let a released version number be used again, so `2.4.0` builds after
  `2.4.0` ships are rejected there. They go to the Dev flavor
- **A TestFlight build expires after 90 days.** A candidate older than that
  is cut again, as the next `rc`
- **A GitHub Release exists only for the exact tag.** `vX` and `vX.Y` are
  plain tags that move, which is what lets the release be immutable
- **A static bundle is promotable only if it learns its backend at
  runtime**: it derives the API host from its own
  ([Environment Domains](../plugins/personal/skills/personal-standards/standards/architecture.md#environment-domains)).
  A bundle with the host compiled in is rebuilt per stage, from the tag, in
  the tag's run
- **One registry for the image.** Every stage's project pulls the digest
  from a registry they can all read, or the promotion copies it. No stage
  builds its own

## App flavors

Each flavor is its own bundle ID, URL scheme and store record, so flavors
install side by side and a dev build can't touch prod data on the device.

| Flavor | Bundle ID | Built | Delivered by | Talks to |
| --- | --- | --- | --- | --- |
| Debug | `com.foo.app.debug` | Locally | Xcode | dev |
| Dev | `com.foo.app.dev` | Every merge | TestFlight | dev |
| Test | `com.foo.app.test` | From the candidate tag | TestFlight | test |
| Beta | `com.foo.app.beta` | From the candidate tag | TestFlight | prod |
| Prod | `com.foo.app` | From the candidate tag | TestFlight, then the App Store | prod |

- **The candidate's build makes Test, Beta and Prod together**, with one
  version and one build code. They differ only in flavor config
- **Beta and Prod are never built from `main`.** They talk to the prod
  backend, which moves only at a cut, so a build of `main` can call what
  prod doesn't have yet. Dev is the only flavor a merge uploads
- **Promotion is distribution.** `test` releases the Test upload to its
  group, `beta` the Beta upload, and `prod` submits the Prod upload that
  has been on TestFlight since its candidate was built. Nothing is rebuilt for
  review
- **A flavor needs a reason**: a different backend, or sitting beside Prod.
  An app with no backend has Debug, Dev and Prod, and its `beta` is an
  external TestFlight group on the Prod record: the same upload, submitted
  later

## Monorepos

One version line per repo.

- **One sequence, one tag per cut**: the root `version.txt` and `vX.Y.Z-rc.N`
- **Each deployable keeps its own `version.txt`**, holding the cut that
  last built it. That is its version: in its build string, its health
  document, its store fields
- **A cut builds only what changed.** The cut script lists the deployables
  whose paths changed since their own version, shared code counted for
  every deployable that links it, and writes the new version into those
  `version.txt` files only. A candidate's build covers a deployable only
  when its `version.txt` equals the tag's version, and each new `rc`
  rebuilds all of those
- **One path map** says what each deployable is made of. CI, the dev deploy
  triggers and the cut all read it, so they can't disagree
- **The Owner sees the list before the cut**, and the level is the highest
  change in it
- **Shared code carries its own fragments.** A `.changelog/` in a shared
  folder folds into the changelog of every deployable that links it, so one
  fragment covers a fix both apps ship
- **Promotion is per deployable.** One that is built but held back stays on
  the shelf at that version
- **A package monorepo is lock-step**: every package takes every version
  and is published at every cut, changed or not, because consumers install
  them together
- **A separate line needs a reason**: the part has outside consumers of its
  own version (a published CLI or package inside a product repo), or a
  review cycle the rest shouldn't wait for (a store app). It then has its
  own `version.txt`, `CHANGELOG.md`, and tags prefixed with its folder
  (`cli/v1.4.0`; patterns need `**/v*.*.*`, since `*` stops at `/`)
- **What isn't released has no version**: `shared/`, `internal/`, `tests/`
- **The build code is repo-wide**: every deployable built from a commit
  carries the same one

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
  between runs, so the tested archive is the only candidate. The tag can't
  rebuild it, which makes the shelf the only copy: attach the archive and
  its manifest to the pack's release (`models/<pack>/vX.Y.Z`)
- **The consumer checks the contract exactly**, not by prefix, and records
  it with what it stores. A mismatch means rebuild, never "close enough"
- **A store's own upload counter is delivery, not identity.** It differs
  per app record. Record it beside the digest
- **A hosted pack has one live version for every installed app**, so a
  pack an app version needs is promoted with that app or before it (Apple:
  in the same submission), and a pack no installed app can read is never
  promoted under an existing id
- **Fixture and sample files** fetched by CI or a build are pinned by
  sha256 in a committed manifest, and the fetch verifies them. The store
  they sit in may keep a fixed name
- **On-disk formats, database schemas and index formats are contracts**:
  integers with migrations, unrelated to the app's version

## Hotfix

When a released line needs a fix without newer work.

1. Branch from the tag: `release/v2.4` for a minor line (patches only),
   `release/v2` for a major line (patches and minors).
2. PR the fix to the line, labelled `backport main`. Get the same fix onto
   `main`.
3. Dispatch `cut.yml` from the line branch. It refuses a level that leaves
   the line.
4. Promote it as any candidate. Its pointers don't move unless it is the
   newest version ([Promote](#promote)).

- **A line's build code is lower than `main`'s** and can equal one `main`
  used. The SHA tells them apart
- **Play and the Mac App Store need a build number above the one in
  production**, across versions. Override the build code for that upload
  and note it in the release. iOS needs nothing: its build numbers are
  unique per version
- **In a monorepo the line covers every deployable**, and the cut on it
  builds the ones the fix touched

## Workflows

| File | Trigger | Does |
| --- | --- | --- |
| `ci.yml` | PRs, `main` | Tests. Builds what a release builds, uploads nothing |
| `dev.yml` | A merge to `main` | Builds and deploys `dev`: the dev environment, the Dev flavor to TestFlight and Play's internal track, a canary package. No tag, no shelf, no promotion |
| `cut.yml` | Dispatch: `level` | The release commit and the tag. Builds nothing, uploads nothing |
| `candidate.yml` | A `vX.Y.Z-rc.N` tag is pushed | Builds the candidate once and shelves it, store uploads included |
| `promote.yml` | Dispatch from `main`: `candidate`, `stage` | Moves what that candidate's build made. Never builds. At `prod`, adds the final tag |

- **One trigger per file.** A workflow that does different things
  depending on how it was started has to be worked out before a run can be
  read
- **The same names in every repo**, so a handoff reads the same
  everywhere: `gh workflow run cut.yml -f level=minor`, then
  `gh workflow run promote.yml -f candidate=v2.5.0-rc.1 -f stage=prod`
- **`promote.yml` is the only workflow that touches a stage after `dev`.**
  `candidate.yml` reaches one by dispatching it
- **`dev.yml` and `candidate.yml` share the build**, as make targets or a
  reusable workflow, so a candidate is never the first run of a build step.
  They share nothing else: `dev.yml` always ships, may float dependencies,
  and uses dev credentials
- **A repo with many deployables keeps one of each file**, calling a
  reusable workflow per deployable
- **`personal-release` carries the templates** and the facts script
