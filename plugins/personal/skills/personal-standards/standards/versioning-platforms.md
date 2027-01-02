# Versioning by Platform

What each surface's fields carry, app flavors, the version string grammars,
where a build's constants are baked in, the health document's `build` object,
and model and data assets. The rules are [versioning.md](versioning.md); the
worked flows are [versioning-flows.md](versioning-flows.md).

Contents: [Per-platform surfaces](#per-platform-surfaces) · [App flavors](#app-flavors) · [Version string grammars](#version-string-grammars) · [Baked-in values](#baked-in-values) · [Backend service](#backend-service) · [Model and data assets](#model-and-data-assets)

## Per-platform surfaces

**Why:** each channel limits what its fields can hold, so the practice stays the same and only the form it is written in changes.

The practice is constant and the fields differ. Example: `0.2.0` is
released and `main` is on `0.2.1`.

| Artifact | Fields | A `dev` build | A candidate | The release | `prod` promotion |
| --- | --- | --- | --- | --- | --- |
| iOS, macOS app | `CFBundleShortVersionString`, `CFBundleVersion`, About | `0.2.1`, `147600`, `0.2.1-dev+…` | `0.2.1`, `148000`, `0.2.1-rc.1+…` | `0.2.1`, `148500`, `0.2.1+…` | The Prod upload is submitted, then released |
| Android app | `versionName`, `versionCode` | `0.2.1-dev`, `147600` | `0.2.1-rc.1`, `148000` | `0.2.1`, `148500` | Promote the release to production |
| Service | Image digest, `/health` | `0.2.1-dev+abc1234` | `0.2.1-rc.1+def5678` | `0.2.1+7d8e9f0` | Deploy the digest, shift traffic |
| Web app | Bundle, `/health.json` | `0.2.1-dev+abc1234` | `0.2.1-rc.1+def5678` | `0.2.1+7d8e9f0` | Release it to the live channel |
| CLI | `--version`, release assets, tap and bucket | `0.2.1-dev+abc1234 (147600)` | `0.2.1-rc.1+def5678 (148000)` | `0.2.1+7d8e9f0 (148500)` | Publish the GitHub Release, then point `foo` at it |
| npm package | `package.json`, dist-tag | `0.2.1-dev.147600` on `dev`, if published | `0.2.1-rc.1` | `0.2.1` | Publish |
| PyPI package | The package version | `0.2.1.dev147600` | `0.2.1rc1` | `0.2.1` | Publish |
| VS Code extension | `package.json` | `0.2.147600`, installed from the file | `0.2.148000` | `0.2.1` | Publish to Marketplace and Open VSX |
| GitHub Action | Tags | `main` | `v0.2.1-rc.1` | `v0.2.1` | Move `v0` and `v0.2` |
| Go module, Swift package | Tags | A pseudo-version or branch | `v0.2.1-rc.1`, installable on request | `v0.2.1`, public at the tag | None |
| Public image | Tags on a digest | `sha-abc1234`, `dev` | `0.2.1-rc.1` | `0.2.1` | Move `0.2`, `0`, `latest` |
| Terraform root | The tag | Applied from `main` | Applied to `test` from the tag | Applied to `test` from the tag | Applied to `prod` from the tag |
| Model pack | Pack id, manifest | Local, version `0` | None: a pack is cut as a release | Archive and manifest on the GitHub Release | The same file to the Prod record |

- **Apple's version fields take dotted integers only**, so every build of a
  version is `0.2.1` there and the build number tells them apart. Play shows
  `versionName`, so it carries the label, never the `+<sha>`
- **An Android hotfix takes no build code override.** When the internal
  track holds a higher code, its bundle waits on the tag's GitHub Release,
  and the `prod` promotion uploads it straight to production. Google's docs
  don't cover that last case, so the first Android app to ship checks it live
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
- **On npm, PyPI and VS Code, only `prod` publishes `X.Y.Z`.** Their
  candidates still go to `beta`, and a release promoted to `beta` publishes
  nothing there. On npm, `prod` also moves the `beta` dist-tag up to the
  release, so the beta is never behind it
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
  first to adopt it settles the details. A second pair of repos,
  `homebrew-tap-nonprod` and `scoop-bucket-nonprod` beside the main
  `homebrew-tap` and `scoop-bucket`, carries `foo-dev`, `foo-test` and
  `foo-staging`. A tester installs and upgrades them the way anyone
  installs `foo` (`brew install lolay/tap-nonprod/foo-test`), and the main
  tap never sees them.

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
    repo, without touching the main tap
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
- **`foo-beta` stays on our tap and bucket, wherever `foo` lives.** If `foo`
  moves to the official registries (homebrew-core, Scoop's main bucket),
  the beta doesn't follow: they carry stable releases only, and their
  maintainers decide when a version lands, not `promote.yml`. So a
  promotion to `beta` works as before, on our tap. A promotion to `prod`
  publishes the GitHub Release and opens or triggers the registry's
  update, and the registry's own merge is outside the pipeline
- **A static bundle is promotable only if it learns its servers at
  runtime**: it derives the API host from its own
  ([Environment Domains](architecture.md#environment-domains)).
  A bundle with the host compiled in is built once per server environment,
  from the tag, in the tag's run
- **One registry for the image.** Every server environment pulls the
  digest from a registry they can all read, or the promotion copies it
- **A GitHub Release exists only for an exact tag.** `vX` and `vX.Y` are
  plain tags that move, which is what lets the release be immutable
- **An action's `prod` promotion moves `v0` and `v0.2`**, so nobody on `@v0`
  gets a build early. Its `beta` is the `beta` tag. A
  [mirror repo](architecture.md#repo-layout) gets its tags from its source
  repo's promotion
- **A TestFlight build expires after 90 days.** A tag older than that is
  cut again

### Crates, Maven, Linux packages and Windows installers

The same example.

| Channel | Field | A `dev` build | The release |
| --- | --- | --- | --- |
| crates.io | `Cargo.toml#package.version` | `0.2.1`, the working version | `0.2.1` |
| Maven Central | `<version>` | `0.2.1-SNAPSHOT`, not published | `0.2.1` |
| deb | `Version:` (`[epoch:]upstream[-revision]`) | `0.2.1~dev+abc1234-1` | `0.2.1-1` |
| rpm | `Version-Release` | `0.2.1-0.dev.abc1234` | `0.2.1-1` |
| Snap | `version:` (32 characters at most) | `0.2.1-dev+abc1234` | `0.2.1` |
| Flatpak | Metadata | `0.2.1-dev+abc1234` | `0.2.1` |
| AppImage | Filename | `Foo-0.2.1-dev+abc1234-x86_64.AppImage` | `Foo-0.2.1-x86_64.AppImage` |
| MSI, EXE | `FileVersion`, `ProductVersion` | `0.2.1.${buildCode & 0xFFFF}` | `0.2.1.0` |
| MSI, EXE | `DisplayVersion`, About | `0.2.1-dev+abc1234` | `0.2.1` |

- **Cargo strips `+<sha>` on publish**, and deb orders `~dev` before the
  release it heads for
- **Each part of a Windows version is a `uint16`.** The build code passes
  65535 early, being the commit count times 100, so only its low 16 bits go
  in. They wrap about every 655 commits, so that part neither identifies a
  build nor orders one

### Web apps and crash reporters

- **The build header is `{Product}-Build`** (`Example-Build`), never
  `X-Version` ([Custom Headers](architecture.md#custom-headers)). A
  cross-origin browser client reads it only if `Access-Control-Expose-Headers`
  lists it
- **Crash reporters take `release` and `dist` as separate fields**:
  `release="app@0.2.1-rc.1"`, `dist="148000"` (the build code)

## App flavors

**Why:** a tester can hold a dev, a beta and the real app side by side, and no build can touch the wrong servers' data.

Each flavor is its own bundle ID, URL scheme and store record, so flavors
install side by side and a dev build can't touch prod data on the device.

| Flavor | Bundle ID | Built from | Delivered by | Talks to |
| --- | --- | --- | --- | --- |
| Debug | `dev.foo.app.debug` | A local or IDE build | Xcode | dev |
| Dev | `dev.foo.app` | Every merge, by `dev.yml` | TestFlight | dev |
| Test | `works.foo.app` | Every candidate and release tag | TestFlight | test |
| Staging | `show.foo.app` | Every candidate and release tag | TestFlight | staging |
| Beta | `com.foo.app.beta` | Every candidate and release tag | TestFlight | prod |
| Prod | `com.foo.app` | A release tag; a candidate's too when `beta` is a group on this record | TestFlight, then the App Store | prod |

- **The bundle ID is the server environment's domain, reversed**
  ([Environment Domains](architecture.md#environment-domains)):
  `foo.dev` gives `dev.foo.app`, `foo.works` gives `works.foo.app`,
  `foo.show` gives `show.foo.app`, and `foo.com` gives `com.foo.app`. So
  the ID says which servers a build talks to. Two flavors that share a
  server environment are told apart by a suffix: `.debug` beside Dev, and
  `.beta` beside Prod
- **A merge uploads Dev and nothing else.** Beta and Prod talk to prod's
  servers, which move only at a release, so a build of `main` can call what
  prod doesn't have yet
- **A tag's flavors share one version and one build code.** They differ
  only in flavor config
- **Promotion is distribution.** `test` releases the Test upload to its
  group, `staging` the Staging upload, `beta` the Beta upload, and `prod` submits the Prod upload that
  has been on TestFlight since the release was built. Nothing is rebuilt
  for review
- **A flavor needs a reason**: a different server environment, or sitting
  beside Prod. An app with no servers has Debug, Dev and Prod, and its
  `beta` is an external TestFlight group on the Prod record, so its Prod flavor
  is built from candidates too, and only a release is submitted
- **Universal links use the server environment's own host**
  ([Environment Domains](architecture.md#environment-domains)). Flavors that
  share a server environment share it, and its `apple-app-site-association`
  lists each of their app IDs

## Version string grammars

The forms we **produce**. What each surface accepts is in
[Per-platform surfaces](#per-platform-surfaces).

```bnf
; Common
<digit>           ::= "0" | "1" | "2" | ... | "9"
<positive-digit>  ::= "1" | "2" | ... | "9"
<digits>          ::= <digit> | <digit> <digits>
<numeric-id>      ::= "0" | <positive-digit> | <positive-digit> <digits>
<hex-char>        ::= <digit> | "a" | "b" | "c" | "d" | "e" | "f"
<sha-short>       ::= 7 to 12 <hex-char>

<release>         ::= <numeric-id> "." <numeric-id> "." <numeric-id>
<label>           ::= "debug" | "dev" | "rc." <numeric-id>
<version>         ::= <release> ["-" <label>]
<build-version>   ::= <version> "+" <build-meta>
<build-meta>      ::= <sha-short> [".dirty"]
<build-code>      ::= <numeric-id>    ; (commits at the branch point × 100) + first-parent commits since + build-offset.txt
<release-tag>     ::= [<component-path> "/"] "v" <release> ["-rc." <numeric-id> | "+" <numeric-id>]
                                      ; <component-path> is the component's folder: "api", "web/app"
<contract-version> ::= "v" <numeric-id>

; iOS and macOS
<cfbundle-short>  ::= <numeric-id> ["." <numeric-id> ["." <numeric-id>]]   ; 1-3 dotted ints; no "+", "-", letters
<cfbundle>        ::= <numeric-id> ["." <numeric-id> ["." <numeric-id>]]   ; unique per <cfbundle-short>
<ios-about>       ::= <build-version> " (" <build-code> ")"

; Android
<version-name-play> ::= <version>     ; never "+sha"
<version-code>    ::= <numeric-id>    ; 1..2_100_000_000; rises per upload, a hotfix's apart
<android-about>   ::= <build-version> " (" <build-code> ")"

; Web app and service
<web-display>     ::= <build-version>
<build-header>    ::= <build-version> ; {Product}-Build: 0.2.1+7d8e9f0
<package-json-app> ::= <release>      ; "private": true, never published to npm
<sentry-release>  ::= "<app-name>@" <version>
<health-build-version> ::= <build-version>
<health-build-code>    ::= <build-code>
<health-build-commit>  ::= <full sha>

; Registries and packages
<npm-publish>     ::= <release> | <release> "-rc." <numeric-id> | <release> "-dev." <build-code>
<dist-tag>        ::= "latest" | "beta" | "dev"
<pypi-version>    ::= <release> ["rc" <numeric-id> | ".dev" <build-code>]
<vscode-version>  ::= <numeric-id> "." <numeric-id> "." <numeric-id>      ; integers only; no "-", no "+"

; GitHub Releases and Homebrew
<gh-asset-name>   ::= <name> "-" <version> "-" <platform> "-" <arch> ["+" <build-meta>]
                    | <name> "-" <version> "." <ext>
<homebrew-version> ::= <release> ["-rc." <numeric-id>]                    ; foo-dev's form is in the tap table above

; Docker and OCI, many tags to one digest
<docker-tag>      ::= <release>                      ; "0.2.1", exact pin
                    | <release-major-minor>          ; "0.2", moves to the latest patch
                    | <release-major>                ; "0", moves to the latest minor
                    | "latest"                       ; the latest release
                    | <release> "-" <variant>        ; "0.2.1-amd64", "0.2.1-alpine"
                    | "sha-" <sha-short>             ; "sha-abc1234", a dev build
                    | "dev"                          ; the latest build of main
                    | <release> "-rc." <numeric-id>  ; a candidate
                    | "beta"

; Windows installers
<win-product>     ::= <numeric-id> "." <numeric-id> "." <numeric-id> "." <numeric-id>   ; 4 dotted uint16
```

## Baked-in values

**Why:** a build answers for itself, so its version is a constant inside the artifact, never a lookup.

Bake `<version>` (label included), `<sha>` and `<buildCode>` in at compile
time. Per language:

| Language | Mechanism |
| --- | --- |
| Go | `go build -ldflags "-X main.Version=$VERSION -X main.Sha=$SHA -X main.BuildCode=$BUILD_CODE"` |
| Rust | `build.rs` writes `src/build_info.rs` with `pub const VERSION: &str = "..."`; or use `vergen` |
| Node (CLI bundled with esbuild or tsup) | Define-replace at bundle time: `--define:__VERSION__='"0.2.1"' --define:__SHA__='"7d8e9f0"' --define:__BUILD_CODE__='"148500"'` |
| Python | Generate `_version.py` in `pyproject.toml`'s build hook (`setuptools-scm` style) |
| Java, Kotlin | Filter resources at build time; read `META-INF/foo-version.properties` at runtime |

At runtime `foo --version` reads the constants and prints
`foo $VERSION+$SHA ($BUILD_CODE)`. **The binary owns the rich version
string**: a package manager shows its own short field (`foo 0.2.1`), and
`--version` shows `foo 0.2.1+7d8e9f0 (148500)`.

## Backend service

**Why:** a deploy can be verified by polling the build it serves.

An HTTP service and a static site report their own build in the `build` object
of their health document ([architecture.md](architecture.md#health)).

| Channel | `build.version` | `build.buildCode` | `build.ref` | `build.environment` |
| --- | --- | --- | --- | --- |
| Local | `0.2.1-debug+abc1234` | `147600` | The branch | `local` |
| Dev deploy | `0.2.1-dev+abc1234` | `147600` | `main` | `dev` |
| A candidate in `test` | `0.2.1-rc.1+def5678` | `148000` | `v0.2.1-rc.1` | `test` |
| Prod deploy | `0.2.1+7d8e9f0` | `148500` | `v0.2.1` | `prod` |

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Vary: Accept
Example-Request-Id: 7c1e3a0b-5f2d-4c8e-9a6b-2d4f8e1c3b5a

{
  "status": "pass",
  "service": "example-api",
  "checkedAt": "2026-11-29T19:52:07Z",
  "build": {
    "version": "0.2.1+7d8e9f0",
    "buildCode": 148500,
    "commit": "7d8e9f0c9d2f41a7b0e3c58d1f6a2b9e7c4d0a13",
    "ref": "v0.2.1",
    "environment": "prod",
    "runId": "46204891541"
  }
}
```

- **The build's constants are baked in**, the same ones as a CLI binary's
  ([Baked-in values](#baked-in-values)): passed in by the build (a Cloud Build
  substitution, a Docker build arg, a bundler define), never read from git at
  runtime. `environment` is the exception, since a build doesn't change when it
  moves ([Stages](versioning.md#stages))
- **Only its own build**: the document is unauthenticated, so it names only the
  surface's own build, plus `<app>Version` for a bundled open-source engine
  ([Health, Security](architecture.md#security))
- **`no-store`** on every health response
  ([Health, Headers](architecture.md#headers))
- **Deploy check**: the pipeline polls `/health.json` until `build.commit`
  names the commit it shipped, or for a static site until the live files equal
  the ones it shipped ([Deploy verification](architecture.md#deploy-verification))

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
