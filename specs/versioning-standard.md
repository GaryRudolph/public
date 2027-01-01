# Versioning and release standard (proposed)

The rules that would replace `standards/versioning.md`, written in that
file's form so it can be read as the standard. The reasons, the variants
that were turned down and the evidence from the repos are in
[versioning-tradeoffs.md](versioning-tradeoffs.md).

Status: proposed, and it assumes the recommended answer to each open
decision in the tradeoffs doc (§12). Not in force: `standards/versioning.md`
is unchanged. The plan that applies it runs `personal-mvb` over each rule
here before any of them is written into `plugins/`. Two decisions would
change the examples throughout: the dev build name and the build number
(tradeoffs §12 k and l). This draft shows today's forms.

| Today's standard | Proposed |
| --- | --- |
| A tag is a release: the tag push builds and publishes | A tag is a **candidate**: the tag push builds once, and that build is **promoted** to `prod` |
| No stages between the tag and the public | `dev`, `test`, `beta`, `prod`, each optional but the first and last |
| Every environment rebuilds | Build once at the tag, move the same bytes |
| Registries, taps and rolling tags move at the tag | They move at the `prod` promotion, and only forward |
| One version line per deployable | One version line per repo, and a cut builds only what changed |
| Release workflow, plus per-platform publish workflows | `dev.yml`, `cut.yml`, `release.yml` and `promote.yml`: one trigger each, the same names in every repo |
| Model assets not covered | A pack is an artifact with a contract, a version, a digest and stages |
| Contract hotfixes named `v2.1` | The name stays `v2`. The contract's document carries `2.1.0` |
| Unchanged | SemVer, integer-major contracts, `version.txt` holds the last cut, the lazy bump, `<version>+<sha> (<buildCode>)`, commit-count build code, no suffixes by default, hotfix lines |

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
- **`version.txt` holds the last cut version**, never the next. Only the
  cut rewrites it. Other version fields (`package.json`, `Cargo.toml`,
  `pyproject.toml`) are rewritten with it or read it at build time
- **No pre-release suffixes**, with one opt-in: [Candidate](#candidate)
- **Between cuts, `main` carries the last cut version.** `2.4.0+abc1234`
  means "past 2.4.0, next version not yet picked". Never a guessed `2.5.0`,
  never `2.4.0-abc1234` (that sorts before `2.4.0`)

### Build

```text
2.4.0+abc1234 (1469)          a build of main after v2.4.0 was cut
2.5.0+def5678 (1470)          the candidate cut as v2.5.0, in every stage it reaches
2.5.0+def5678.dirty (1470)    a local build with uncommitted changes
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
- **The same string on a tagged build.** A cut build is
  `2.5.0+def5678 (1470)`, not a bare `2.5.0`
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
| `test` | test | The Owner, testers | The tag's release run |
| `beta` | prod | Release-candidate testers | Promotion |
| `prod` | prod | Everyone | Promotion |

- **Stand up `dev` and `prod` first.** Add `test` when there is something
  to test that `dev` can't show, and `beta` when there are testers. A repo
  with neither runs tag, build, `prod`
- **`beta` is on the prod backend**, so only a client has one: an app
  flavor, a web preview channel, a package dist-tag. A service has no beta
- **`dev` may float, a candidate may not.** A dev build can track an
  unreleased dependency (`@next`). A candidate builds from the lockfile
- **An artifact has only the stages that mean something for it**
  ([Per-platform surfaces](#per-platform-surfaces))

## Cut

`cut.yml`, dispatched with `level: patch | minor | major`.

1. Refuse unless on `main` or a line branch ([Hotfix](#hotfix)), the tree
   is clean, and CI is green on `HEAD`.
2. Bump `version.txt` and the fields that follow it. Assemble the
   `.changelog/` fragments into `## [vX.Y.Z] - YYYY-MM-DD` and delete them.
3. Commit `release vX.Y.Z`. The commit may touch only version files,
   `CHANGELOG.md` and `.changelog/`.
4. Tag `vX.Y.Z`, annotated. Refuse a tag that exists.
5. Push the branch and the tag in one `git push --atomic`.

- **The Owner picks the level.** The agent proposes one with a sentence of
  evidence: the pending fragment kinds and the commits since the last tag
- **The cut builds nothing and uploads nothing.** The tag push starts
  `release.yml`
- **Pushed by a GitHub App token** held in the `release` environment, which
  only `main` and line branches may enter. A `GITHUB_TOKEN` push starts no
  workflow, and a PAT is one person's access
- **Never re-run the cut to repair a release.** It would bump again.
  Re-dispatch `release.yml` from the tag

## Candidate

A tag is a candidate. `release.yml`, on the tag push:

1. Checks the tag equals `version.txt`.
2. Builds every artifact once.
3. Puts them on the shelf with a manifest of their digests.
4. Dispatches `promote.yml` for each stage the repo marks automatic.

- **A store upload is shelving, not distribution.** `release.yml` uploads
  each cut flavor to TestFlight and Play's internal track, so processing
  and validation are done before anyone wants the build. Nobody outside
  the team receives it until a promotion
- **`test` is the automatic stage**, where a repo has one. `beta` and
  `prod` wait for the Owner. A repo with neither may mark `prod`
  automatic, which is the tag-publishes flow it has today

- **The shelf** is a draft GitHub Release for the tag (binaries, tarballs,
  bundles, the manifest), plus the registry or store that holds what can't
  be a file: an image by digest, a TestFlight or Play internal build
- **Nothing public moves at the cut.** No registry publish, no tap, no
  rolling tag, no `latest`
- **A candidate that fails is abandoned.** The fix lands on `main` and is
  cut as the next patch. Never move or delete a pushed tag, and never reuse
  a version. Released versions may skip numbers; the changelog keeps the
  abandoned section, since the next one reads on top of it
- **Opt-in: `-rc.N` tags**, only for an artifact whose tag is its
  publication and whose ecosystem has a pre-release idiom: a Go module, a
  Swift package, a public npm package that wants outside testers.
  `vX.Y.Z-rc.N` tags the candidate, the final `vX.Y.Z` goes on the commit
  of the one that passed, and default installs (`@latest`, a tap, `vX`)
  never resolve to an `rc`. A repo that opts in records it in its release
  doc

## Promote

`promote.yml`, dispatched from the tag with a `stage`:
`gh workflow run promote.yml --ref v2.5.0 -f stage=prod`.

- **A promotion makes no tag and no commit.** The cut's tag names the
  candidate. The promotion is recorded as a deployment in the stage's
  GitHub environment, with the tag as its ref, so "what is in `prod`" is
  that environment's latest deployment
- **The run's ref is the candidate.** It reads the manifest from the tag's
  GitHub Release and deploys what the manifest names. A run from a branch
  is refused by the environment

- **Promotion moves the shelf's bytes. It never builds.** If the artifact
  isn't on the shelf, the run fails
- **Stages go in order.** Skipping one is the Owner's call, made in the
  dispatch
- **The dispatch is the approval.** No required reviewers: below GitHub
  Enterprise they exist only for public repos, and for one person a second
  click adds nothing. Each stage is a GitHub environment restricted to
  version tags, for its secrets and its deployment record. An agent
  promotes to `prod` only on the Owner's word for that tag
- **The `prod` promotion publishes**: the GitHub Release leaves draft,
  packages reach their registry, and the pointers move
- **Pointers only move forward.** `latest`, a Homebrew formula, a Scoop
  manifest, `vX` and `vX.Y`, an image's `2.5` and `2`: each moves only when
  the tag is the newest version. A hotfix to an old line gets its release
  and nothing else
- **Verify every deploy** by polling the health document until
  `build.commit` is the tag's commit ([architecture.md](../plugins/personal/skills/personal-standards/standards/architecture.md#deploy-verification))
- **Roll back by promoting an earlier tag** to that stage. A registry can't
  roll back: deprecate or yank, and fix forward
- **Order across artifacts**: a service change a client needs is in `prod`
  before that client's `beta`. Infra first, then services, then clients

## Per-platform surfaces

The practice is constant and the fields differ. Example: `2.4.0` was the
last cut, and the next is `2.5.0` at build `1470`. The BNF grammars and the
per-language bake-in table in today's `versioning.md` carry over as they
are.

| Artifact | Fields | A `dev` build | The cut build | `beta` | `prod` promotion |
| --- | --- | --- | --- | --- | --- |
| iOS, macOS app | `CFBundleShortVersionString`, `CFBundleVersion` | `2.4.0`, `1469`, Dev flavor | `2.5.0`, `1470`, each cut flavor | Beta flavor to its testers | The Prod upload is submitted, then released |
| Android app | `versionName`, `versionCode` | `2.4.0+abc1234`, `1469`, Firebase | `2.5.0`, `1470`, Play internal track | Closed track | Promote the release to production |
| Service | Image digest, `/health` | `2.4.0+abc1234` | `2.5.0+def5678`, one digest | None | Deploy the digest, shift traffic |
| Web app | Bundle, `/health.json` | `2.4.0+abc1234` | `2.5.0+def5678`, one bundle | Preview channel on the prod site | Release it to the live channel |
| CLI | `--version`, release assets | `2.4.0+abc1234 (1469)` | `2.5.0+def5678 (1470)`, draft release | None | Publish the release, then tap and bucket |
| npm package | `package.json`, dist-tag | `2.4.1-dev.1469` on `next`, if a canary is published | `2.5.0` tarball on the shelf | `next` | `latest` |
| PyPI, crates, Maven | The package version | Local only | `2.5.0` on the shelf | None | Publish |
| VS Code extension | `package.json` | `2.4.0` | `2.5.0` `.vsix` on the shelf | Install from the file | Publish to Marketplace and Open VSX |
| GitHub Action | Tags | `main` | `v2.5.0` | Pin `v2.5.0` | Move `v2` and `v2.5` |
| Public image | Tags on one digest | `sha-abc1234`, `dev` | `2.5.0` | None | Move `2.5`, `2`, `latest` |
| Terraform root | The tag | Applied from `main` | Applied to `test` from the tag | None | Applied to `prod` from the same tag |
| Model pack | Pack id, manifest | Local, version `0` | Archive and manifest on the shelf | Dev app record | The same file to the Prod record |

- **Store fields take dotted integers only.** `+sha` lives in the About
  string
- **A registry that needs an orderable dev version** gets
  `<next patch>-dev.<buildCode>`: `2.4.1-dev.1469` on npm, `2.4.1.dev1469`
  on PyPI. It is a projection for the registry, and the artifact's own
  display stays `2.4.0+abc1234 (1469)`
- **A dev build never goes to the app record that releases.** Apple doesn't
  let a released version number be used again, so `2.4.0` builds after
  `2.4.0` ships are rejected there. They go to the Dev flavor
- **A TestFlight build expires after 90 days.** A candidate older than that
  is cut again
- **A GitHub Release exists only for the exact tag.** `vX` and `vX.Y` are
  plain tags that move, which is what lets the release be immutable
- **An `rc` on npm is published with an explicit dist-tag**, never `latest`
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
| Test | `com.foo.app.test` | From the tag | TestFlight | test |
| Beta | `com.foo.app.beta` | From the tag | TestFlight | prod |
| Prod | `com.foo.app` | From the tag | TestFlight, then the App Store | prod |

- **The tag's release builds Test, Beta and Prod together**, with one
  version and one build code. They differ only in flavor config
- **Beta and Prod are never built from `main`.** They talk to the prod
  backend, which moves only at a cut, so a build of `main` can call what
  prod doesn't have yet. Dev is the only flavor a merge uploads
- **Promotion is distribution.** `test` releases the Test upload to its
  group, `beta` the Beta upload, and `prod` submits the Prod upload that
  has been on TestFlight since the tag's release. Nothing is rebuilt for
  review
- **A flavor needs a reason**: a different backend, or sitting beside Prod.
  An app with no backend has Debug, Dev and Prod, and its `beta` is an
  external TestFlight group on the Prod record: the same upload, submitted
  later

## Monorepos

One version line per repo.

- **One sequence, one tag per cut**: the root `version.txt` and `vX.Y.Z`
- **Each deployable keeps its own `version.txt`**, holding the cut that
  last built it. That is its version: in its build string, its health
  document, its store fields
- **A cut builds only what changed.** The cut script lists the deployables
  whose paths changed since their own version, shared code counted for
  every deployable that links it, and writes the new version into those
  `version.txt` files only. The release run builds a deployable only when
  its `version.txt` equals the tag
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
4. Promote as any candidate. Its pointers don't move unless it is the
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
| `release.yml` | The tag push | Builds the candidate once and shelves it, store uploads included |
| `promote.yml` | Dispatch from the tag: `stage` | Moves what that tag's release built. Never builds |

- **One trigger per file.** A workflow that does different things
  depending on how it was started has to be worked out before a run can be
  read
- **The same names in every repo**, so a handoff reads the same
  everywhere: `gh workflow run cut.yml -f level=minor`, then
  `gh workflow run promote.yml --ref v2.5.0 -f stage=prod`
- **`promote.yml` is the only workflow that touches a stage after `dev`.**
  `release.yml` reaches one by dispatching it
- **`dev.yml` and `release.yml` share the build**, as make targets or a
  reusable workflow, so a candidate is never the first run of a build step.
  They share nothing else: `dev.yml` always ships, may float dependencies,
  and uses dev credentials
- **A repo with many deployables keeps one of each file**, calling a
  reusable workflow per deployable
- **`personal-release` carries the templates** and the facts script
