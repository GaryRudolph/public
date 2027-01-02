# Versioning and promotion: tradeoffs

How a version gets its number, how a build is told apart from the next one,
and how one build moves from `dev` to `prod`, for every kind of thing the
Owner ships: store apps, web apps, services, CLIs, packages, actions,
infrastructure and model assets. It compares what the repos do today with
what others do, lays out four variants, and recommends one. The rules that
follow from the recommendation are in force in
`standards/versioning.md` and its two companion files
([versioning-standard.md](versioning-standard.md) points at them).

Status: decided and applied. The Owner's decisions in §12 are in the standard. Repo facts were read on
2027-01-01 from `lolay/ghx`, `triage`, `triage-action`, `passbroker`,
`nowline`, `nowline-action`, `nowline-commercial`, `deskhound`,
`agent-images`, `homebrew-tap` and `scoop-bucket`, and from
`passbroker-commercial` for its flavors and release flow.

## 1. Recommendation

The flow the Owner walked on 2027-01-01, Variant F in §7. Keep SemVer and
`+<sha> (<buildCode>)`, and change the rest:

- **Two kinds of cut.** A candidate, `v0.2.1-rc.1`, and the release,
  `v0.2.1`. A candidate that fails is left behind for `rc.2`.
- **Every build says what it is.** A dev build reads `0.2.1-dev`, a
  candidate `0.2.1-rc.1`, and only the real release `0.2.1`, in About and
  `--version`.
- **Each tag is built once and promoted.** `test` automatically, then
  `beta` and `prod` on a dispatch. Only a release reaches `prod`, and
  nothing public is published before that.
- **The release is its own build**, cut and built after the last candidate
  passes, as open source does it. It is not the candidate's bytes.
- **A version is used up when it is published, not when it is tagged.** A
  release that a store's review rejects is cut again as `v0.2.1+2`.

| Decision | Pick | Instead of |
| --- | --- | --- |
| Scheme | SemVer for anything cut, integer majors for contracts (unchanged) | A single number, CalVer |
| When the level is picked | At the cut, by the Owner (unchanged) | From commit messages |
| What `main` is called | `version.txt` holds the next patch after a release; a dev build reads `0.2.1-dev+<sha> (<buildCode>)` | The last release's number, which ties with it |
| Candidate | `vX.Y.Z-rc.N`, shown in the artifact | Abandoning a failed candidate's number; an `rc` a person can't see |
| A failed release | Cut again as `vX.Y.Z+N` while it is unpublished | The next patch |
| Build number | The commit count times 100, plus commits on a line, so a hotfix has room | Plain commit count, CI run number, commit time |
| Promotion | A tag is built once and the same bytes move between stages | Rebuild per server environment |
| Workflows | One trigger each: `dev.yml`, `cut.yml`, `release.yml`, `promote.yml` | One workflow that tags and publishes |
| App flavors | Dev gets every merge. Test, Beta and Prod are built from release tags | One app record for everything |
| Components | Every releasable component has its own version, changelog and tags, in a monorepo or out of one (unchanged) | One version line per repo |
| Hotfix | Always on a branch from the tag, one at a time, deleted after its PR back. An App Review rejection is one | Cutting again on `main`; long-lived lines |
| Model assets | A pack is an artifact: SemVer whose major is its compatibility contract, a sha256, and stages | A hand-written signature string and an upload counter |

The two that reverse something recent, and so deserve the hardest look, are
the monorepo line (nowline-commercial gave Free and Pro their own lines on
2026-12-30) and moving registry publishes from the tag to the prod stage.

## 2. What it has to do

The criteria the variants are scored against, from the ask.

1. SemVer, not a single number.
2. `dev` ships on every merge to `main`, to a dev site or TestFlight.
3. Every build shows a build number and a commit hash.
4. A release is cut. Uploading every flavor on every merge is no longer
   required.
5. An optional `test` environment to promote to first.
6. Beta apps run against prod and are the release candidate.
7. A cut that makes a tag, and a release that runs off the tag.
8. One mechanism for every artifact type, model assets included.
9. A monorepo whose parts overlap (Free and Pro sharing `web/shared`) has a
   clear answer.

## 3. What you do today

Six mechanisms across twelve repos.

| Repo | Version lives in | A `main` build is called | Build number | Cut | After the tag |
| --- | --- | --- | --- | --- | --- |
| ghx, passbroker | `version.txt`, last released | `0.4.3+abc1234 (412)` | Commit count | `release.yml` dispatch, PAT | `publish.yml` rebuilds, publishes release, tap and bucket |
| triage | The latest git tag | `git describe` output, commit, date | None | Job in `release.yml` | Same file rebuilds, publishes, moves `v0` and `v0.5` |
| triage-action | `VERSION` (also the CLI pin) | n/a | None | Automatic when `VERSION` changes on `main` | Moves `v0` and `v0.5` |
| nowline (22 npm packages, VS Code, MCP, action) | Every `package.json`, lock-step, last released | `0.17.3+abc1234`; npm canary `0.0.0-dev.<time>.g<sha>` on `next` | None | Job in `release.yml`, GitHub App | Same file rebuilds and publishes everything |
| nowline-commercial api, web, site | `version.txt` per component | `0.8.1+abc1234`, build code in `/health` | Commit count, repo-wide | `release.yml` dispatch (component, level), GitHub App | `<component>-deploy-prod.yml` rebuilds in the prod project |
| passbroker-commercial api, web, site | `version.txt` per component, all `0.0.0`: nothing cut yet | Last release plus SHA | Commit count, repo-wide | `release.yml` dispatch (component, level), GitHub App | `deploy.yml` rebuilds for prod |
| passbroker-commercial apple, android | `version.txt` per app | `0.0.0 (<count>)` in every flavor | Commit count | Same `release.yml` | The tag triggers nothing. Every merge that touches the app uploads Dev, Beta and Prod to TestFlight and Play's internal track; the stores are by hand |
| nowline-commercial infra | The latest `infra/v*` tag | `1.25.0+abc1234` on the deployment record | None | Same | `infra-apply-prod.yml` plans and applies from the tag |
| deskhound app | `MAJOR.MINOR` in `project.yml` | `0.1.96 (100096)`: the patch is the CI run number | Base of 100,000 plus the run number | `bump.yml`, never run, makes no tag | Nothing is tag-driven. Every merge uploads the prod bundle to TestFlight; the App Store is by hand |
| deskhound site | `package.json`, static `0.1.0` | Version and commit in `/health.json` | None | None | Deployed by hand, rebuilt per environment |
| deskhound model packs | A signature string in the converter | n/a | Apple's per-upload integer | None | Uploaded by hand, the same file to both app records |
| agent-images | Nothing: images are `<date>-<sha>` | n/a | CI run id in VM image names | None | A merge deploys prod: build, smoke in a `-next` slot, promote the same digest |

What that adds up to:

- **The standard is followed where it was applied.** ghx, passbroker and
  nowline-commercial's api, web and site implement `version.txt`, the lazy
  bump, the commit-count build code and cut-then-publish as written.
- **No repo has a `test` or `beta` stage.** nowline-commercial is dev and
  prod only, with no gate that the dev deploy of the same commit was green
  before a cut.
- **Almost everything is rebuilt at the tag.** The exceptions promote the
  same bytes, and each found its own way: agent-images by digest through a
  `-next` slot, deskhound from TestFlight to the App Store by hand, and
  deskhound's model packs ("upload that exact file to both records",
  because a Core ML conversion isn't byte-identical between runs).
- **A build number and a commit hash are both visible in three of the
  eleven repos audited in full.** nowline and triage have no build number. The deskhound app
  embeds no commit and has no version in its UI. nowline-commercial shows
  both, in `/health` only.
- **The newest repo is the old "everything is always submitted" model on
  the new standard.** passbroker-commercial has the full flavor set (Debug,
  Dev, Beta, Prod, with Test held for a `.works` environment) and uploads
  Dev, Beta and Prod on every merge. Its Beta is its own app on the prod
  backend, which is the `beta` stage of §5, but it carries `main`, not a
  candidate (§9).
- **deskhound is the old single-number model with a dot in it.** `0.1.96`
  is "build 96". Every merge is already submitted, and promotion is one
  manual step. It has no tags, changelog or release record.
- **Tags publish instantly.** In every tag-driven repo the tag push builds
  and publishes to the public channel in one run.
- **Hotfix lines disagree.** ghx documents that a hotfix from an old line
  moves the Homebrew tap and Scoop bucket *back*. passbroker gates them on
  "is this the newest tag". triage would move `v0` back. nowline-commercial
  releases from `main` only.

Smaller drift, each cheap to converge: annotated tags (ghx, passbroker,
commercial) against lightweight (triage, nowline, the actions); one atomic
push against two pushes; a GitHub App token against a PAT against
`GITHUB_TOKEN`; changelog fragments (passbroker, nowline, commercial)
against a hand-edited `Unreleased` (ghx, triage, triage-action); `[vX.Y.Z]`
headings against `[X.Y.Z]`; `+sha` kept on a tagged build (commercial, ghx)
against dropped (nowline's CLI, infra); rolling `vX` and `vX.Y` (triage)
against `vX` only (nowline-action) against none.

## 4. What others do

Checked against primary sources on 2027-01-01 (§13). Nobody's scheme
covers every artifact type: each is shaped by one platform.

| Who | Scheme | How a candidate becomes a release |
| --- | --- | --- |
| Chrome | `MAJOR.MINOR.BUILD.PATCH`. `BUILD.PATCH` is the identity; `MAJOR.MINOR` is "a scheduling or marketing decision" | A build moves through canary, dev, beta and stable. Which build is called the release is decided afterwards |
| Firefox, Rust | Trains: nightly, beta, release, every two and six weeks | Firefox's RC build "is released as the next major version" |
| Kubernetes, Go, Node, Terraform, Angular | SemVer with `-alpha`, `-beta` and `-rc.N` tags, on release branches | An `rc` tag, then a separate final tag |
| Apple, Google Play | A marketing version plus a build number | The same upload is picked for review, or promoted between tracks |
| Tailscale | SemVer where an odd minor is unstable and an even one stable, `VERSION.txt` as the base, a commit hash suffix | Patch RCs move from the RC track to stable under the same number |
| Signal Android | `versionName`, and `versionCode = canonical × 100 + hotfix slot` | Room for hotfixes is reserved in the build number |
| Stripe | API: dated versions with named majors (`2026-12-16.endive`). SDKs: SemVer | The two-regime split: a contract and an artifact versioned apart |
| Sentry self-hosted, pip, Ubuntu, JetBrains | CalVer | Released on a calendar |
| Vercel, Netlify, Slack web, Facebook web, Uber | No version. A deploy is a commit | Vercel promotes a staged production build "without rebuilding" |
| Google, internally | No versions inside the monorepo. Every binary reports its build date, revision and build identifier | Cherry-picks onto a release branch, rebuilt |

The variants in §7 each have a home: A is the default flow of release
tools (release-please, semantic-release), B is how stores and hosting
platforms work (TestFlight, Play tracks, Cloud Run revisions, Firebase
Hosting clones), C is the open-source infrastructure habit, and D is the
mobile and browser train.

What the literature agrees on:

- **Build once.** Continuous Delivery: "Only build packages once. We want
  to be sure the thing we're deploying is the same thing we've tested."
  DORA and Twelve-Factor say the same; Twelve-Factor adds that a release is
  a build plus config, in an append-only ledger.
- **Branch late.** Trunk-based development: "wait for a bug that needs
  fixing before creating a branch from the release tag." That is the
  hotfix flow as written today.
- **Show the build.** Google SRE: "All binaries support a flag that
  displays the build date, the revision number, and the build identifier."

The tools, by who picks the number:

| Tool | Version lives in | The bump is picked by | Note |
| --- | --- | --- | --- |
| release-please | A manifest, changed by a release PR | Commit messages | Merging the PR is the cut. Needs Conventional Commits |
| changesets | `package.json`, with an intent file per change | Each PR's author | Fragments that also carry the level. "Prereleases are very complicated!" |
| semantic-release | Tags only | Commit messages | Nobody decides at the cut |
| setuptools-scm, MinVer, GitVersion | The tag, computed | The tag, plus commits since | Source of the next-patch dev form. Need full history and tags |
| Nerdbank.GitVersioning | `version.json`, plus git height | A person editing the file | The nearest relative of today's standard: "No dependency on tags… Clones may not fetch tags" |
| GoReleaser | The tag | A person | `prerelease: auto` keeps an `rc` off the tap and bucket. Snapshots aren't uploaded |

Platform rules the variants have to live with:

| Platform | Rule |
| --- | --- |
| SemVer | Build metadata is ignored for precedence. A pre-release sorts below its version |
| Apple | Versions ascend and are never reused. iOS build numbers are unique per version; **macOS build numbers must rise across versions**. A TestFlight build lasts 90 days and can be submitted as it is |
| Google Play | `versionCode` at most 2,100,000,000, never reused. A build can be reused on another track. New personal accounts need a 14-day closed test with 12 testers before production |
| npm | A published version is permanent. A pre-release needs an explicit dist-tag. Staged publishing now holds a publish until a maintainer approves it |
| Go | `@latest` ignores pre-releases when a release exists. `retract` hides a bad version. A module in a subfolder needs `subdir/vX.Y.Z` tags |
| VS Code Marketplace | No pre-release tags. Pre-releases use an odd minor |
| GitHub | A `GITHUB_TOKEN` push starts no workflow; a dispatch does. Environments can be limited to tag patterns. Required reviewers need a public repo below Enterprise. `paths:` filters aren't evaluated for tag pushes. An immutable release locks its tag and assets once published |
| Cloud Run, Firebase Hosting | A revision is pinned to a digest and can be tagged with no traffic. A tested Hosting version can be cloned to live |

## 5. Three identities and four stages

Every variant below uses the same three names. Most versioning trouble is
one of them doing another's job.

| Identity | Answers | Form | Who sets it | Changes on |
| --- | --- | --- | --- | --- |
| **Version** | What is this, to a person or a consumer? | SemVer `2.5.0` | The Owner, at a cut | A cut |
| **Build** | Which exact build is this? | `+def5678 (1470)`: short SHA and build code | Computed from git | Every commit |
| **Stage** | Where is it running, and who can reach it? | `dev`, `test`, `beta`, `prod` | A promotion | A promotion |

The full string is `<version>+<sha> (<buildCode>)`, as today. The stage is
never part of it, because a build doesn't change when it moves.

| Stage | Backend | Who reaches it | How a build arrives |
| --- | --- | --- | --- |
| `dev` | dev | You | Every merge to `main`, by CI |
| `test` | test | You and testers | A promotion (the stage is optional) |
| `beta` | **prod** | Release-candidate testers | A promotion |
| `prod` | prod | Everyone | A promotion |

`beta` sits on the prod backend, so it exists only for things with a
client: an app flavor, a web preview, a pre-release package. A backend
service has no beta. Its nearest equivalent is a prod revision that takes
no traffic yet. An artifact has only the stages that mean something for it
(§9).

## 6. The decisions

### 6.1 SemVer, a single number, or the date

| Scheme | Good for | Weak at |
| --- | --- | --- |
| SemVer | Anything a consumer pins or upgrades: CLIs, packages, actions, apps in a store | Deployables nobody pins (a hosted web app, an infra root), where minor against patch is a label |
| Single number | "Which is newer" and nothing else. Zero decisions per release | Says nothing about compatibility. Stores still want a marketing version |
| CalVer | Products released on a calendar, or where age matters more than compatibility | Two releases a day need a counter, and it still says nothing about compatibility |

Pick: SemVer wherever something is cut, for one reason beyond
compatibility: one rule for every repo is cheaper to run than the right
scheme per artifact. The single number you liked survives as the build
code. It is already monotonic, repo-wide, and the same for every component
built from a commit. Contracts keep integer majors.

The evidence that SemVer is only a label for some deployables is
`infra/v1.25.0`: 36 releases in seven months, and 25 minor bumps since
`1.0.0`, because prod applies only from a tag and every change needs one.

### 6.2 Where the version lives

| Source | Used by | For | Against |
| --- | --- | --- | --- |
| A committed file | ghx, passbroker, commercial, nowline (`package.json`) | Readable without git, in a shallow clone, a Docker context, a tarball. One per component works | A second source beside the tag, so publish checks they agree |
| The tag only | triage, commercial infra | One source. No bump commit | Needs tags fetched: triage once computed `v0.0.0` without them. Awkward with path-prefixed tags |

Pick: the file. The repos that derive from tags converge when next touched.

### 6.3 When the number is picked

| When | How | For | Against |
| --- | --- | --- | --- |
| At the cut (today) | The Owner picks `patch`, `minor` or `major` from the evidence | No guessing. One decision, when the facts are in | Dev builds carry the last version, not the next |
| Ahead, in the repo | `version.txt` holds the next version and PRs edit it | Every build already has its final name | A guess that PRs must keep correcting |
| From the changes | Changelog fragment kinds or commit messages compute it | No decision at all | The level is only as good as every PR's label. 0.x rules and judgment calls don't fit a table |

Pick: at the cut. The fragment kinds are the evidence for the proposal
(`fixed` only suggests a patch, `added` a minor), and the Owner still picks.

### 6.4 What a dev build is called

After `2.4.0` ships, a build of `main` can say:

| Form | Example | For | Against |
| --- | --- | --- | --- |
| Last version plus metadata (today) | `2.4.0+abc1234 (1469)` | No guess. One format everywhere | Equal to `2.4.0` in SemVer ordering, so a registry can't take it |
| Next patch, pre-release | `2.4.1-dev.1469+abc1234` | Sorts correctly after `2.4.0`. Legal on npm and PyPI. Go's own pseudo-versions have this shape | Claims `2.4.1` when the release may be `2.5.0`. A second display format |
| No version | `0.0.0-dev.<time>.g<sha>` (nowline's canary) | Honest: it's no release | Says nothing about which line it's on |

How each sorts, which is where today's form is weakest. SemVer ignores
build metadata for precedence, so `0.2.1+abc1234` doesn't sort after
`0.2.1`: it ties with it, and with every other dev build on that version.

| Form | Order under SemVer |
| --- | --- |
| Today's | `0.2.1` = `0.2.1+abc1234` = `0.2.1+def5678` < `0.2.2` < `0.3.0` < `1.0.0` |
| Next patch, pre-release | `0.2.1` < `0.2.2-dev.1469` < `0.2.2-dev.1473` < `0.2.2` < `0.3.0` < `1.0.0` |

Both put a dev build before the next release whatever that turns out to
be. Only the second puts it after the last one, and orders dev builds
among themselves. Under today's form that order exists only in the build
code, outside the version, so anything that compares versions (a registry,
an updater, a store's version field) can't see it.

Decided (Owner, 2027-01-01): the next patch, marked. A release cut leaves
`version.txt` at the next patch, and a build that isn't from a release tag
is labelled `-dev`: `0.2.1-dev+abc1234 (1476)`. It sorts after the last
release and before the candidates and the release of its own version
(`dev` sorts before `rc`), and nobody can mistake it for the real `0.2.1`.
The guess is the smallest one there is, and a cut at a higher level
corrects it. On a registry it is `0.2.1-dev.<buildCode>`.

The label comes from who built the artifact, not from `version.txt`, which
holds plain `0.2.1`. So cutting a candidate doesn't edit the version file,
and `main` keeps reading `-dev` while a candidate is out.

One platform rule forces the flavor layout (§6.8): Apple doesn't let a
version number be reused, and App Store Connect closes a version to new
builds once it's approved (the error is reported on Apple's forums, not in
its docs). A dev build named for the last release can't be uploaded to the
app record that released it, so dev builds go to the Dev flavor's own
record.

### 6.5 What a candidate is called

The decision the variants turn on.

| Candidate is | A failed one | For | Against |
| --- | --- | --- | --- |
| Nothing (today) | Can't exist | Simplest | Prod is the first place the release build runs |
| The cut's version (B) | Is abandoned. The fix is `2.5.1` | One tag per cut. The tested bytes ship. No pre-release forms | Numbers skip. A tag is public for tag-published artifacts |
| `-rc.N` (C) | Is followed by `rc.N+1` | Final numbers don't skip. Registries understand pre-releases | A pre-release rule per platform. The final is a rebuild wherever the version is baked in |
| Version plus build (D) | Is followed by the next build | Native to the App Store and Play | Two builds share a name. The tag comes last |
| `-rc.N` on the tag only (E) | Is followed by `rc.N+1` | Final numbers don't skip, and the tested bytes ship: the artifact never said `rc` | Two candidates of a version differ only by build code and SHA. The final tag comes at `prod` |

Decided (Owner, 2027-01-01): `-rc.N`, in the artifact's own version. A
failed `rc.1` is left behind and the next cut is `rc.2`. A person looking
at About or `--version` sees which candidate they have, and sees plain
`0.2.1` only on the real release. That is Variant C's labelling, and it is
what Kubernetes, Go, Node and Terraform do: the release is cut and built on
its own. Variant E (the `rc` on the tag only, the candidate's bytes
shipped) was turned down because the only way to tell a candidate from the
release would have been the commit hash.

### 6.6 The build number

The one integer a store orders by: Apple's build number (`CFBundleVersion`),
Android's `versionCode`, this standard's build code. The stores' rules
differ, and the strictest one decides:

| Store | Rule |
| --- | --- |
| iOS | Unique within a version. A new version may use a lower number |
| Mac App Store | Must rise with every upload, across versions |
| Google Play | Never reused. Users move only to a higher one |
| All three | A version below the released one can't ship, so a store hotfix is always a fix to the live release, never to an older line |

| Source | Hotfix to the live release | Hotfix when a newer candidate is already uploaded | Same commit, same number | Looks like |
| --- | --- | --- | --- | --- |
| Commit count (today) | Works only while `main` has more commits since the tag than the line does, and only if `main`'s builds never went to the Prod record. Otherwise an override by hand | Override on Mac | Yes | `1505` |
| Commit count with room: count at the branch point times 100, plus commits on the line | Always: the line's numbers sit between the release and `main`'s next build | Override on Mac, or cut from `main` | Yes | `150500`, hotfix `150502` |
| Commit time: seconds since a fixed date | Always | Always: a later commit is a higher number on any branch | Yes | `63072000` |
| CI run number (deskhound) | Always | Always | No: a re-run changes it, and local builds have none | `96` |

How today's scheme fails, with `2.5.0` cut at build `1505`: the hotfix
line's first commits are `1506` and `1507`, which are also two different
commits on `main`. If `main`'s builds reached the same store record, Play
has already seen `1507`, and the Mac App Store has seen higher. That is
passbroker-commercial as wired today, where every merge uploads the Prod
flavor.

Tailscale hit the same wall ("issues when doing cherrypick stable builds
from a release branch after unstable builds from HEAD") and moved its Mac
build number to the commit date. Signal reserves a hundred hotfix slots
under every Android build number.

Decided (Owner, 2027-01-01): commit count with room, the second row. The
two paragraphs below are how it was weighed.

As first drafted: commit count, plus an optional committed offset so a
repo whose store record already holds a higher number can adopt it
(deskhound is past 100,096) and a merged or split repo stays monotonic,
with a by-hand override for hotfixes. Today's standard also says Apple is
unaffected, which is true of iOS only.

The alternative that won: commit count with room. It keeps the number
readable and derived from git, and makes the ordinary hotfix need no
override. It depends on §6.8's rule that only a cut uploads to the Prod
record: if `main`'s builds go there too, no amount of room helps. The cost
is two more digits on every build in every repo, and a one-time jump in
each repo's number (upward, so the stores accept it). The case it doesn't
cover, a Mac hotfix while a newer candidate is already on TestFlight, is
cut from `main` or overridden. Commit time covers that too, at the price
of a number nobody can read aloud.

### 6.7 Rebuild or promote

| | Rebuild per stage (today) | Build once, promote |
| --- | --- | --- |
| What prod runs | A build nobody ran before | The bytes that passed the earlier stages |
| Needs | Nothing | A shelf for the candidate, and builds that don't bake in the environment |
| Roll back | Rebuild an old tag | Redeploy an artifact already on the shelf |
| Can't apply to | Nothing | App flavors (the bundle ID is signed in), and anything built with the environment compiled in |

Pick: build once. Where a rebuild is unavoidable, rebuild from the same tag
in the same run, so the version and build code still match (§9).

### 6.8 App flavors

| | One record per flavor (today's standard) | One app record, TestFlight groups |
| --- | --- | --- |
| Beta beside Prod on one device | Yes | No |
| Dev builds can't touch prod data on the device | Yes | No |
| The beta binary is the prod binary | No: same tag and build code, different bundle ID | Yes |
| Dev builds named for the last release | Fine | Rejected after that release is approved |

Pick: flavors, with two refinements. Test, Beta and Prod are built together
from the tag, so the Prod binary is on TestFlight for a final check before
it's submitted, and the build that is submitted is that exact upload. And a
flavor exists only where it has a different backend to talk to or a reason
to sit beside Prod: an on-device app with no backend (deskhound) needs Dev
and Prod, with beta as a TestFlight group on the Prod record.

### 6.9 The workflows

| Shape | Used by | For | Against |
| --- | --- | --- | --- |
| One file: dispatch cuts, the tag push re-enters it to publish | triage, nowline | One file | Two triggers with opposite meanings. No place for a stage |
| Cut file and publish file | ghx, passbroker, commercial | The cut never builds. The publish can be re-run for a tag | Named differently in each repo: Release and Publish, or `release.yml` and `<component>-deploy-prod.yml` |

Decided (Owner, 2027-01-01): the same file names everywhere, one trigger
per file.

| File | Trigger | Does |
| --- | --- | --- |
| `dev.yml` | A merge to `main` | Builds and deploys `dev`: dev's servers, the Dev flavor to TestFlight and Play's internal track, a dev package. No tag, no promotion |
| `cut.yml` | Dispatch on a ref, with a type (`rc` or `release`) and a level | Changelog, version files, the commit and the tag. Builds nothing, uploads nothing |
| `release.yml` | A release tag is pushed, candidate or final | Builds every artifact once, attaches them to the tag's GitHub Release, starts the promotion to `test` |
| `promote.yml` | Dispatch from `main`, naming a tag and a stage | Moves what that tag's release built. Never builds |

An earlier draft put the last two in one file with two triggers. That is
the smell this section holds against triage and nowline: a file that does
different things depending on how it was started.

`dev.yml` is separate for more than its trigger. It always ships, it may
float dependencies, it uses dev's credentials, and nothing it builds is
ever promoted. What it shares with `release.yml` is the build itself, as
make targets or a reusable workflow, so a tag isn't the first time a build
step runs.

**The cut goes where it is pointed.** Dispatched on a branch, its commit
lands on that branch. Dispatched on a tag, it first creates `release/vX.Y`
at the tag and commits there. That one rule covers a candidate from `main`,
a release of exactly what `rc.2` tested after `main` has moved on (point it
at `v0.2.1-rc.2`), and a hotfix line. An earlier draft had the cut work out
the right commit by itself and a separate workflow prepare hotfix lines;
pointing is simpler, and the cut's summary says what it would ship that no
candidate covered. A cut that isn't on `main` opens a PR carrying its
commits back.

**The level is relative to the last published release**, so `patch` after
`0.2.0` means `0.2.1` every time and a second candidate is the same
dispatch as the first. No "none" is needed.

**Uploading to a store is part of `release.yml`**, never of `cut.yml`. An
upload is storage, not distribution: nobody outside the team gets the
build until a promotion adds it to a tester group or submits it.

**`promote.yml` runs from `main` and takes the tag as an input.** A
promotion never builds, so nothing is lost by using today's pipeline code
to move bytes that are already fixed, and two things are gained. A bug in
the promotion is fixed on `main` and the same tag is promoted again. And an
old release can still be rolled back to after its own workflow file has
rotted, which nowline-commercial has already met (`app/v0.11.0` can't be
dispatched, because its workflow is gone from `main`). A tag's build is
the opposite case: it runs from the tag, with the tag's own workflow and
scripts, because what it makes has to be a function of the tag alone.

**A promotion makes no tag.** What moves is a pointer:

| What | Where it's recorded |
| --- | --- |
| Which build | The dispatch's input: `gh workflow run promote.yml -f tag=v0.2.1 -f stage=prod` |
| What it is made of | The manifest on the tag's GitHub Release: image digests, file checksums, store build numbers |
| What is in each stage | The stage's GitHub environment: each promotion records a deployment there for the tag |
| That it's public | The GitHub Release leaves draft, and the platform's own pointer moves: traffic, a Play track, a dist-tag, `v0` |

**A version is used up when it is published, not when it is tagged.** The
release is tagged before it is built, as open source does, which leaves one
real failure: the release's own build breaks, or App Review rejects the
binary and the fix needs a new one. Nobody outside has `0.2.1` at that
point, so the next release cut at the same target tags `v0.2.1+2`. `+N` is
SemVer's own slot for "the same version, another build": every tool still
reads the tag as `0.2.1`, the artifact reads `0.2.1`, and the changelog
section is the same one. `v0.2.1b` was the other spelling considered; it
isn't valid SemVer, so tag filters and version parsers would stop
recognising it. The exception is anything whose tag is its publication (a
Go module, a Swift package, an action): there the first tag was public the
moment it was pushed, and a fault is the next patch.

| What failed | What to do | What it is called |
| --- | --- | --- |
| A tag's build, on a flake or an outage | Re-run the failed jobs | The same tag |
| A candidate's build, or the candidate in testing | Fix it, cut `type=rc` again | `rc.N+1`: the same version, the same changelog section |
| A promotion, on a flake or an outage | Re-run it | The same tag |
| A promotion, on a bug in the pipeline | Fix it on `main`, dispatch again | The same tag |
| A release, before it is published | Fix it, cut `type=release` again | `vX.Y.Z+2`: the same version, the same changelog section |
| A release, after it is published | The next patch | `vX.Y.(Z+1)` |

Not yet checked: that a `+` in a tag survives every place a release URL is
built, which matters for a Homebrew formula or a Scoop manifest pointing at
`releases/download/v0.2.1+2/…`. It is fine for the stores, where this case
comes from.

The button is the dispatch, not an approval inside a run. Required
reviewers exist only for public repos below GitHub Enterprise, and for one
person a second click on the same run adds nothing. nowline-commercial
already decided this ("the release dispatch is the approval"). Each stage
is still a GitHub environment, for its secrets and its deployment record.
The alternative for the pointer was a moving tag or branch per stage
(`prod` pointing at a commit), which is a second thing in git to
force-move and keep honest.

"Environment" is three words from here on: a **stage** is where a build is
in its life, a **server environment** is where servers and data run, and a
**GitHub environment** is the Actions settings object that holds a job's
secrets. Beta is a stage with no server environment of its own.

## 7. Variants

The running example: `2.4.0` shipped at build `1460`. Nine PRs have merged
since, and the next release is a minor.

### Variant A: lazy bump, the tag publishes (today)

The version is picked at the last moment, and the tag push builds and
publishes straight to prod.

```mermaid
flowchart TD
  M["merge to main<br/>2.4.0+abc1234 (1469)"] --> D["dev<br/>auto"]
  M --> C["Release workflow<br/>level=minor"]
  C --> T["commit + tag v2.5.0<br/>build 1470"]
  T --> P["build and publish<br/>2.5.0+def5678 (1470)<br/>prod"]
```

| Step | Version string | Where |
| --- | --- | --- |
| Merge | `2.4.0+abc1234 (1469)` | dev |
| Soak (no defined step) | `2.4.0+abc1234 (1469)` | Test and Beta flavors, if built |
| Release, `level=minor` | `2.5.0+def5678 (1470)` | prod, the first time this build exists |

What it costs: nothing that testers ran is what ships. A Beta build said
`2.4.0`, the version already in the store, and the prod build is made after
the decision to ship. There is no stage between "tagged" and "public".

### Variant B: cut a candidate, promote the build

The cut picks the version and tags it. The tag builds once. That build is
promoted stage by stage, and anything public is published only at the last
one.

```mermaid
flowchart TD
  M["merge to main<br/>2.4.0+abc1234 (1469)"] --> D["dev<br/>auto"]
  M --> C["cut.yml<br/>level=minor"]
  C --> T["commit + tag v2.5.0<br/>build once: 2.5.0+def5678 (1470)"]
  T --> TE["test<br/>auto"]
  TE --> BE["beta<br/>promote.yml stage=beta"]
  BE --> PR["prod<br/>promote.yml stage=prod"]
  BE -. "candidate fails" .-> F["fix on main<br/>cut v2.5.1"]
```

| Step | Version string | Where |
| --- | --- | --- |
| Merge | `2.4.0+abc1234 (1469)` | dev |
| Cut, `level=minor` | `2.5.0+def5678 (1470)` | test, automatically |
| Promote to beta | `2.5.0+def5678 (1470)` | beta, on the prod backend |
| Promote to prod | `2.5.0+def5678 (1470)` | prod, and the public registries |
| Candidate fails instead | `2.5.1+0a1b2c3 (1473)` | test again. `2.5.0` never ships |

What it costs: a failed candidate uses up its number, so released versions
can skip (`2.4.0`, then `2.5.1`), and the changelog keeps a section for a
version nobody received. And for artifacts whose git tag *is* the
publication (a Go module, a Swift package, an action pinned by exact tag),
`v2.5.0` is reachable the moment it's cut, promoted or not.

A repo with no `test` or `beta` runs this as tag, build, prod, which is
Variant A. That is why B is an extension of today's flow and not a
replacement.

### Variant C: release-candidate tags

The cut tags `v2.5.0-rc.1`. Candidates iterate as `rc.2`, `rc.3`. The final
tag `v2.5.0` goes on the commit of the candidate that passed.

```mermaid
flowchart TD
  M["merge to main<br/>2.4.0+abc1234 (1469)"] --> D["dev<br/>auto"]
  M --> C["cut.yml<br/>level=minor"]
  C --> T["tag v2.5.0-rc.1<br/>2.5.0-rc.1+def5678 (1470)"]
  T --> TE["test, then beta"]
  TE -. "fails" .-> R2["fix on main<br/>tag v2.5.0-rc.2 (1473)"]
  R2 --> TE
  TE --> FT["tag v2.5.0<br/>on the same commit"]
  FT --> PR["prod<br/>2.5.0+0a1b2c3 (1473)"]
```

| Step | Version string | Where |
| --- | --- | --- |
| Merge | `2.4.0+abc1234 (1469)` | dev |
| Cut | `2.5.0-rc.1+def5678 (1470)` | test, beta |
| Re-cut after a fix | `2.5.0-rc.2+0a1b2c3 (1473)` | test, beta |
| Release | `2.5.0+0a1b2c3 (1473)` | prod |

What it costs: every platform needs a pre-release rule (Apple and the
VS Code Marketplace accept none, npm needs a dist-tag, Homebrew should skip
them), which is the table today's standard avoided by banning suffixes. The
cut gains a state: "is a candidate cycle open, and for which version".
Wherever the version is baked into the artifact (a CLI binary, an npm
tarball) the final is a rebuild of the candidate's commit, not the
candidate's bytes. On Apple and Play the `rc.N` can't appear in the binary
at all, so there this variant and B differ only in what the tags are
called.

### Variant D: version train

`version.txt` holds the version being built toward, not the last one
shipped. Every merge builds every flavor at that version, and a release is
a button that promotes an existing build and tags it. This is the old
"everything is always submitted, one press to distribute" model with a
SemVer number on it, and it is what deskhound does today.

```mermaid
flowchart TD
  M["merge to main<br/>2.5.0+abc1234 (1469)"] --> D["dev<br/>auto"]
  M --> U["all flavors built<br/>and uploaded"]
  U --> TE["test<br/>button"]
  TE --> BE["beta<br/>button"]
  BE --> PR["prod<br/>button<br/>tag v2.5.0 at that commit"]
  PR --> N["bump version.txt<br/>to the next version"]
```

| Step | Version string | Where |
| --- | --- | --- |
| Merge | `2.5.0+abc1234 (1469)` | dev, and uploaded for test, beta and prod |
| Promote | `2.5.0+abc1234 (1469)` | test, beta, prod: the same build |
| Next merge after the release | `2.5.1+9f8e7d6 (1471)` | dev |

What it costs: the next version has to be known while it's being built. It
is stored in the repo and corrected by PRs (a feature PR raises `2.5.1` to
`2.6.0`), or computed from pending changelog fragments, and either way it's
one more thing every PR can get wrong. Two different builds both named
`2.5.0` exist until one ships, so the build code carries the whole
distinction. The tag comes after the build, so the release doesn't run off
a tag, and the tagged commit doesn't contain its own changelog entry. Every
merge pays for every flavor's build and upload.

### Variant E: candidate tags, the build promoted

Chosen for a few hours and then turned down (§6.5). B's promotion with
C's tags. The cut tags `v2.5.0-rc.1`. The artifact built from it says
`2.5.0`, never `rc`. A failed candidate is left behind and the
next cut is `rc.2`. The promotion to `prod` puts the final tag `v2.5.0` on
the candidate's commit and publishes the candidate's own files.

```mermaid
flowchart TD
  M["merge to main<br/>2.4.0+abc1234 (1469)"] --> D["dev<br/>dev.yml"]
  M --> C["cut.yml<br/>level=minor"]
  C --> T["commit + tag v2.5.0-rc.1<br/>built once<br/>2.5.0+def5678 (1470)"]
  T --> TE["test<br/>auto"]
  TE --> BE["beta<br/>promote.yml rc.1, beta"]
  BE -. "fails" .-> R2["fix on main, cut again<br/>v2.5.0-rc.2 (1473)"]
  R2 --> TE
  BE --> PR["prod<br/>promote.yml rc.2, prod<br/>adds tag v2.5.0"]
```

| Step | Tag | Version string | Where |
| --- | --- | --- | --- |
| Merge | none | `2.4.0+abc1234 (1469)` | dev |
| Cut, `level=minor` | `v2.5.0-rc.1` | `2.5.0+def5678 (1470)` | test, automatically |
| Promote to beta | the same | `2.5.0+def5678 (1470)` | beta, on the prod backend |
| It fails; fix merged; cut again | `v2.5.0-rc.2` | `2.5.0+0a1b2c3 (1473)` | test, then beta |
| Promote to prod | `v2.5.0` added | `2.5.0+0a1b2c3 (1473)` | prod, and the public registries |
| Merge after the release | none | `2.5.0+9f8e7d6 (1476)` | dev |

What it costs: two candidates of one version differ only by build code and
SHA, so a tester's build reads `2.5.0`, not `2.5.0-rc.1`. The store apps
work this way already. The final tag is made at the end, by the promotion,
not by the cut. And the cut has to know whether it is starting a version
or continuing one, which it reads from the tags: the level is always
relative to the last final release, and the candidate number is one more
than the candidates that version already has.

Where a registry needs its own copy of a candidate (a public npm package
that wants outside testers on `next`), that copy is relabelled
`2.5.0-rc.1`: the registry won't take `2.5.0` twice. It is a twin of the
shelved tarball, differing only in its version field, and the shelved one
is what ships.

### Variant F: candidates you can see, a release that is cut (chosen)

C's labelling, with promotion for everything short of `prod`. A candidate
is tagged `v2.5.0-rc.N` and reads `2.5.0-rc.N`. When one passes, the
release is cut as `v2.5.0` and built on its own. `main` reads
`2.5.1-dev` from then on.

```mermaid
flowchart TD
  M["merge to main<br/>2.5.0-dev+abc1234 (146900)"] --> D["dev<br/>dev.yml"]
  M --> C["cut.yml<br/>type=rc"]
  C --> T["tag v2.5.0-rc.1<br/>release.yml builds<br/>2.5.0-rc.1+def5678 (147000)"]
  T --> TE["test<br/>auto"]
  TE --> BE["beta<br/>promote.yml"]
  BE -. "fails" .-> R2["fix, cut type=rc<br/>v2.5.0-rc.2 (147300)"]
  R2 --> TE
  BE --> RC["cut.yml<br/>type=release"]
  RC --> RT["tag v2.5.0<br/>release.yml builds<br/>2.5.0+7d8e9f0 (147400)"]
  RT --> TE2["test<br/>auto"]
  TE2 --> PR["prod<br/>promote.yml"]
```

| Step | Tag | Version string | Where |
| --- | --- | --- | --- |
| Merge | none | `2.5.0-dev+abc1234 (146900)` | dev |
| Cut a candidate | `v2.5.0-rc.1` | `2.5.0-rc.1+def5678 (147000)` | test, automatically; beta on a promotion |
| It fails; fix merged; cut again | `v2.5.0-rc.2` | `2.5.0-rc.2+0a1b2c3 (147300)` | test, then beta |
| Cut the release | `v2.5.0` | `2.5.0+7d8e9f0 (147400)` | test, automatically; then beta and prod on a promotion |
| App Review rejects it; fix; cut the release again | `v2.5.0+2` | `2.5.0+4e5f6a7 (147700)` | test, then prod |
| Merge after the release | none | `2.5.1-dev+9f8e7d6 (147900)` | dev |

What it costs: the release isn't the bytes the candidates' testers ran. It
is their source plus a commit that changes only version files and the
changelog, and it is built, and goes through `test`, once more. Every
platform needs a rule for the labels, though most are "the field can't
hold one" (the stores, the VS Code Marketplace) or "a pre-release with its
own dist-tag" (npm, PyPI). And `version.txt` now holds a guess at the next
version, the smallest one possible.

### Scorecard

| Criterion (§2) | A | B | C | D | E | F |
| --- | --- | --- | --- | --- | --- | --- |
| 1. SemVer, no guessing ahead | Yes | Yes | Yes | No: guessed or computed | Yes | The next patch, marked `-dev` |
| 2. Dev ships on every merge | Yes | Yes | Yes | Yes | Yes | Yes |
| 3. Build number and commit visible | Yes | Yes | Yes | Yes | Yes | Yes |
| 4. A release is cut | Yes | Yes | Yes | No: a build is picked | Yes | Yes |
| 5. A test stage first | No place for it | Yes | Yes | Yes | Yes | Yes |
| 6. Beta is the release candidate | No: beta runs a dev build | Yes | Yes | Yes | Yes | Yes |
| What was tested is what ships | No | Yes | Stores yes, baked-version artifacts no | Yes | Yes | The source, not the bytes: the release is rebuilt |
| A person can tell a candidate from the release | No candidates | By number | Yes | By build code only | By build code only | Yes |
| 7. Cut makes a tag, release runs off it | Yes, with no gap between them | Yes | Yes, with two tags | No: the tag comes last | Yes: the candidate tag. The final tag is added at prod | Yes, for both kinds of cut |
| 8. One mechanism for every artifact | Yes | Yes, though a tag-published artifact is public at the cut | A pre-release rule per platform | Weak for libraries | Yes. Only a registry copy of a candidate is relabelled | Yes, with a label rule per platform |
| A failed candidate | Can't happen | Uses up the number | `rc.N+1`, number kept | Next build, number kept | `rc.N+1`, number kept | `rc.N+1`; a failed release is `+N`. Number kept |
| Workflows to keep | 1 or 2 | 3 | 3, plus the candidate cycle | 2, plus every-flavor builds per merge | 3, plus the candidate cycle | 4: dev, cut, release, promote |
| Distance from today's standard | None | Small | Medium: reverses "no suffixes" | Large: reverses the lazy bump | Small to medium: suffixes on tags only | Medium: suffixes, and `main` is named for the next version |

## 8. Each platform under each variant

What each platform's own fields hold. `dev` is the build after `2.4.0`
shipped. "Candidate" is what testers get before prod.

| Platform and field | A | B | C | D |
| --- | --- | --- | --- | --- |
| iOS, macOS: `CFBundleShortVersionString` and `CFBundleVersion` | Dev `2.4.0 (1469)`. Release `2.5.0 (1470)` built at the tag, straight to review | Dev `2.4.0 (1469)`. Cut: `2.5.0 (1470)` for Test, Beta and Prod on TestFlight. The Prod upload is the one submitted | The same binaries as B. A re-cut is `2.5.0 (1473)`, in the same train | Every merge `2.5.0 (1469)` on every flavor. One is picked |
| Android: `versionName` and `versionCode` | As iOS | As iOS. The Play release is promoted from the internal track to production | As B | As iOS |
| Service: `/health` `build.version` | Dev `2.4.0+abc1234`. Prod `2.5.0+def5678`, a second build | `2.5.0+def5678` in test and prod: one image digest | Test `2.5.0-rc.1+def5678`. Prod `2.5.0+...`, rebuilt or relabelled | `2.5.0+abc1234` in every stage |
| Web app: `/health.json` and the build header | As the service | One built bundle, deployed to each stage's site | As the service | As the service |
| CLI: `--version`, GitHub Release, Homebrew | `2.5.0+def5678 (1470)`, release and tap at the tag | Draft release from the tag. Published, and the tap updated, at prod | Pre-release `v2.5.0-rc.1`, tap untouched. The final is rebuilt | Snapshots say `2.5.0`. The release tags one |
| npm: `package.json` and dist-tag | `2.5.0` on `latest` at the tag | Packed from the tag. That tarball goes to `next` at beta and `latest` at prod | `2.5.0-rc.1` on `next`, then `2.5.0` on `latest`, rebuilt | Canary `2.5.0-dev.1469` |
| VS Code extension | `2.5.0` at the tag | `.vsix` built from the tag, published at prod | No pre-release form. As B | As A |
| GitHub Action: tags | `v2.5.0` and `v2` move together | `v2.5.0` at the cut. `v2` moves at prod | `v2.5.0-rc.1`, then `v2.5.0` and `v2` | As A |
| Container image: tags on one digest | `2.5.0`, `2.5`, `2`, `latest` at the tag | `2.5.0` at the cut. `2.5`, `2`, `latest` at prod | `2.5.0-rc.1`, then the rest | `sha-abc1234`, then `2.5.0` |
| Terraform root | Prod applied from the tag | Test applied from the tag, then prod from the same tag | As B with an rc tag | Applied from a picked commit |

Variant E reads as column B with two differences: the candidate's tag is
`v2.5.0-rc.N`, and the plain `v2.5.0` arrives at `prod`. So an action is
pinned at `v2.5.0-rc.1` for its beta and gets `v2.5.0` and a moved `v2` at
prod; an image is tagged `2.5.0-rc.1`, then `2.5.0`, `2.5`, `2` and
`latest` on the same digest; a CLI's binaries sit on a GitHub pre-release
and are attached unchanged to the release; a Go module or Swift package is
installable at the `rc` tag by anyone who asks for it, and never by
default.

The pattern in column B is the whole idea: the exact version is fixed at the
cut and never moves, and each stage is a pointer that moves to it (a Play
track, a dist-tag, `v2`, `latest`, a Hosting channel, a traffic split).

## 9. Promotion by artifact type

Under the recommended variant. "Shelf" is where the candidate waits between
the cut and prod.

| Artifact | Built from the tag | Shelf | test | beta | prod | Same bytes? |
| --- | --- | --- | --- | --- | --- | --- |
| Store app with a backend | Test, Beta and Prod flavors, one version and build code | TestFlight, Play internal track | Test flavor | Beta flavor | The Prod upload is submitted and released | Per flavor yes. Across flavors no |
| Store app, on-device only | Prod flavor | TestFlight | n/a | External TestFlight group | The same upload, submitted | Yes |
| Service (container) | One image | Registry, by digest | Deploy the digest | Prod revision with no traffic | Shift traffic | Yes |
| Web app (static) | One bundle | Release asset, or the hosting provider's version | Deploy to the test site | Preview channel on the prod site | Live channel | Yes, if the API host is derived at runtime |
| CLI | Binaries and checksums | Draft GitHub Release | n/a | n/a, or published as a pre-release | Publish the release, update tap and bucket | Yes |
| npm package | Tarballs | Release asset | n/a | Dist-tag `next` | Dist-tag `latest` | Yes |
| VS Code extension | `.vsix` | Release asset | n/a | Install from the file | Publish to Marketplace and Open VSX | Yes |
| GitHub Action | The tag | Git | n/a | Pin the exact tag | Move `vX` and `vX.Y` | Yes |
| Public image | One image | Registry | n/a | Tag `2.5.0` | Move `2.5`, `2`, `latest` | Yes |
| Terraform root | Nothing: the tag is the artifact | Git | Apply the tag | n/a | Apply the tag | Same config, a fresh plan per stage |
| Model pack | The pack archive and its manifest | Release asset, by sha256 | Dev app record | Beta | Prod app record | Yes, and it has to be (§11) |

For a store app, "promote" never moves a binary between flavors, because
it can't: each flavor is its own signed binary on its own app record, with
its own asset-pack uploads. The cut builds every flavor's binary at once,
from one tag, and uploads them all to TestFlight then, so Apple holds
them. Promotion is distribution of an upload that already exists: release
the Test build to its group, then the Beta build to its group, then submit
the Prod build for review. The only step where the same bytes move is
TestFlight to the App Store, on the Prod record. What ties the flavors
together is the tag, the version and the build code, not the binary.

Most of these have a native "hold, then release" that the shelf can use
instead of a file: a TestFlight build (for 90 days), a Play track, a Cloud
Run revision tagged with no traffic, a Firebase Hosting version cloned from
the tested channel to live, npm's staged publish, and a GitHub Release
kept in draft.

Three things stand between today's repos and this table:

1. **A shelf.** nowline-commercial creates no GitHub Releases and its dev
   and prod projects have separate registries, each building its own image.
   Promoting a digest needs one registry both can read, or a copy step.
2. **Builds that don't know their stage.** nowline-commercial's web dev
   build floats the engine to `@next` while prod uses the lockfile. That
   stays a `dev`-only difference: the candidate is built from the tag with
   the lockfile, once.
3. **Order between artifacts.** A Beta app talks to prod services, so a
   service change the app needs has to be in prod first. The contract's
   integer major, not the versions, says what's compatible.

### The worked example: passbroker-commercial's beta

The one repo with every artifact type: a service, a web app, a site,
Apple and Android apps in four flavors, and a public CLI and contract in
`lolay/passbroker` that talk to the same prod API.

| | Today | Under the recommended variant |
| --- | --- | --- |
| A merge touching the app | Dev, Beta and Prod flavors all upload | Dev uploads |
| What Beta runs | `main`, against the prod API | The candidate, against the prod API |
| What Beta is called | The last release's version, with a new build code | The candidate's version |
| A cut of the app | A release commit, which is a merge like any other, so the same three uploads happen at the new version. The tag starts nothing | The tag builds Beta and Prod once and uploads both. `beta` releases the Beta build to testers; `prod` submits the Prod upload |
| A cut of the service | The tag rebuilds and deploys prod | The tag builds once; the same image goes to prod |

Three things follow from today's column:

1. **Beta can be ahead of the backend it talks to.** The Dev flavor and the
   dev API both move on every merge, so they stay in step. Beta also moves
   on every merge, but the prod API moves only at a cut. A merge that adds
   an endpoint and the screen that calls it reaches Beta testers before the
   endpoint reaches prod.
2. **The Prod upload will start failing after the first App Store release.**
   Every merge uploads the Prod flavor at the last released version, and
   Apple doesn't accept new builds of a version it has released. The
   uploads work again at the next cut.
3. **One part is already right**: the build that gets submitted is an
   upload that has been on TestFlight, not a rebuild.

Building Beta and Prod from the tag fixes the first two. The next-patch dev
name (§12 k) fixes only the second. So this repo is the case for the
variant, and a reason the dev name alone isn't enough.

## 10. Monorepos

Decided (Owner, 2027-01-01): a version per component, M3 below, which is
what the standard and both commercial repos already do. The test applied:
the rules have to work the same in a monorepo, a single repo and many
repos, and only a component that owns its own version, changelog and tags
passes it. Lift `api/` into a repo of its own and nothing about its
versioning changes. The example that settled it: a backend rewrite is a
major for the backend, and under one repo-wide line the app's next release
would inherit a major it didn't earn. This section's recommendation of M2
is kept below as the analysis it was.

What follows from the decision:

| Question | Answer |
| --- | --- |
| Where `version.txt` lives | In the component's folder. A root file listing every version would have two cuts editing the same lines, and a bump to one component would read as a change to all |
| Changelog fragments | Per component, in its own `.changelog/`, as today |
| A shared-code change | Needs a fragment in every component that links the shared code, checked by CI. Today's check asks for one |
| A root changelog | None. The repo's GitHub Releases page already lists every component's releases in order |
| Specs, plans, handoffs | At the root: they span components |
| The cost that stays | A change that spans components is one cut each. An engine bump in nowline-commercial is three |

The question: one version for the repo, with only some artifacts built at
each cut, or a version per component. The worked example is
nowline-commercial, where `web/free` and `web/pro` both link `web/shared`.

What the repo's own history says:

- Free and Pro have never been released apart. All 12 releases were
  `app/v*` tags. The split into `web/free` and `web/pro` versions was
  decided on 2026-12-30 because Pro is about to ship while Free is live.
- Of the seven releases since both apps existed, six changed code and all
  six changed both apps, five because of an engine bump both must take.
  The repo's own count: separate versions would have taken 12 releases.
- An engine bump also moves the API's pin, and a check fails if web and the
  API disagree. So the most common release reason touches three
  components: three dispatches, run one at a time.
- The API's three services share one version on purpose. Splitting them was
  counted at 21 releases against 11 and rejected, with "one answer per
  environment" among the reasons.
- A `web/shared` change needs a changelog fragment in only one of the two
  apps. The other ships the same change at its next release with nothing
  in its changelog.
- Nothing computes "what changed since this component's last tag", so
  nothing stops cutting an unchanged component or forgetting one that
  changed.
- The build code is already repo-wide: every component built from a commit
  reports the same number.

| Model | Example | A `web/shared` fix | An engine bump | "What's in prod?" | Each version means |
| --- | --- | --- | --- | --- | --- |
| M1: one version, everything rebuilt | nowline (22 packages) | 1 cut, everything builds | 1 cut | One number | The repo at that tag |
| M2: one version, only what changed is built | The question | 1 cut, Free and Pro build | 1 cut, three build | One number per deployable, all on one line | "Last changed at this repo version" |
| M3: a version per component (today) | nowline-commercial | 2 cuts | 3 cuts | One number per deployable, on separate lines | That component's own history |
| M4: a version per component, cut as a set | M3 with a multi-select | 1 cut, 2 tags | 1 cut, 3 tags | As M3 | As M3 |
| M5: a version per group that shares code | `web/` for Free and Pro | 1 cut | 2 cuts | One number per group | The group's history |

What others do: M2 is Lerna's default, "fixed" mode ("a single version
line… you only publish a new version of a package when you need to"), and
changesets' `linked` groups. M1 is changesets' `fixed` groups and Rush's
lock-step policy, which Rush recommends for "selectable components of a
unified product". M3 is the "independent" mode of all three. Babel and the
AWS SDK run one line; React shares one version across its core packages
and versions the rest apart. Kubernetes ships every core component under
one version. Uber builds only the services a commit affects, worked out
from the build graph, and Google has no versions inside its monorepo at
all. Kargo, the GitOps promotion tool, promotes
"freight": "a set of multiple artifacts that must make the journey
together".

How M2 works, since it is the least familiar: the repo has one sequence and
one tag per cut (`v1.26.0`). The cut script lists the deployables whose
paths, shared code included, changed since each one's current version, and
writes the new number into those deployables' `version.txt` only. The tag's
candidate build covers a deployable only if its `version.txt` equals the
tag's version.
It has to work that way: GitHub doesn't evaluate `paths:` filters for a
tag push, so one tag can't pick workflows by what changed.

| Cut | Changed | Built | Versions afterwards |
| --- | --- | --- | --- |
| `v1.26.0` | Engine bump | api, free, pro | api `1.26.0`, free `1.26.0`, pro `1.26.0`, site `1.22.0` |
| `v1.26.1` | A Pro fix | pro | pro `1.26.1`, the rest as before |
| `v1.27.0` | `web/shared` feature | free, pro | free `1.27.0`, pro `1.27.0`, api `1.26.0`, site `1.22.0` |
| `v1.27.1` | A site page | site | site `1.27.1` |

| | M2: one line | M3: per component |
| --- | --- | --- |
| Cuts for a change that spans components | One | One each, in sequence |
| Comparing two deployables | `1.27.0` is newer than `1.26.0`, whichever they are | Not comparable |
| "Is this commit in prod?" | Find the first tag containing it; prod has it if that deployable's version is at least that tag | The same, per component's own tags |
| A set tested together in `test` | Has a name: the tag | Is a list of versions |
| Versions per component | Skip numbers | Contiguous |
| SemVer level | The highest change anywhere in the cut | The component's own |
| Hotfix line | `release/v1.26` covers every deployable | One branch per component |
| Shared-code attribution | One changelog, entries labelled by component | A fragment per affected component, unenforced today |
| Who decides what's built | A script, from the path map CI already has | The Owner, per dispatch |
| Holding one component back | Cut anyway, don't promote it. Its changelog entry is ahead of prod | Don't cut it |
| A part with outside consumers (a published package, a CLI) | Needs its own line | Natural |

Pick: **M2 as the default for a product monorepo**, M1 for a package
monorepo whose packages are consumed together (nowline), and a separate
line only for a part with its own outside consumers or a store review
cycle. The reasons are the ones the repo already recorded for the API's
three services: one answer per environment, no missed change, and fewer
releases.

For nowline-commercial itself the move isn't free: tag filters, environment
tag rules and the identity conditions that name tag patterns all change,
and the new line has to start above `infra/v1.25.0`. M4 is the cheap step
if that cost isn't worth paying now: it removes the three-dispatch tax and
changes no identities. §12 asks.

## 11. Model and data assets

deskhound's three Core ML embedding packs are the example. Today each has
four identities and no version:

| Identity today | What it is | What it does |
| --- | --- | --- |
| `signature.txt` | A hand-written string, such as `nomic-embed-text-v1.5.0`, checked by prefix | Stamped on every indexed chunk. A change drops and rebuilds the index |
| `buildHash` | 12 hex characters of a sha256 over the compiled model | Diagnostic. The upload ledger shows `n/a` for every row |
| Apple's version | An integer Apple assigns per upload, per app record | Delivery only, and different on each record |
| The ledger | A table in git, appended by the upload script | The only record of what was uploaded where |

What that leaves open:

- **Nothing is pinned.** The Hugging Face models load with no revision, one
  model downloads from a `main` branch with no checksum, and the Python
  dependencies are ranges. The same command can produce a different model
  next month.
- **The bytes have no shelf.** A pack exists in a local build folder and on
  Apple's servers. A new app record, or a lost laptop, has nothing to
  upload.
- **An old app accepts a new model.** The signature is checked by prefix,
  and Apple serves one live version of a pack to every user ("any previous
  versions of the asset pack will be replaced"), with no pinning per app
  version. A new model uploaded to the prod record reaches every installed
  version, and each one rebuilds its index.
- **The conversion isn't reproducible**, which the repo already handles
  correctly: convert once, test that file, upload that file to every
  record.

A model pack fits the same three identities, with one addition:

| Identity | For a pack | Today's equivalent |
| --- | --- | --- |
| Contract | An integer in the pack's id: `embedding-nomic-768d-v1`. It changes when stored data built with the pack stops being valid | The signature string |
| Version | SemVer. Major is the contract. Minor is a compatible change in behavior. Patch is a repackaging of the same weights | None |
| Build | The archive's sha256, with its provenance: upstream repo, pinned revision, upstream checksum, converter commit, tool lock | `buildHash` and the ledger |
| Stage | Which app record or manifest points at it | The ledger's rows |

| Change | Bump | Consumers |
| --- | --- | --- |
| A different model, dimension, pooling, normalization or tokenizer | Major: a new pack id beside the old one | Re-embed. Old app versions keep the old pack |
| Retrained or requantized, same space by a stated equivalence test | Minor | Nothing required |
| Repackaged: metadata, config, the same weights re-converted | Patch | Nothing |

The major rule is the contract regime's own: a breaking version ships
beside the old one, which keeps serving until consumers move. For a hosted
pack, "beside" means a new pack id, so an installed app never downloads a
model it wasn't built for.

There is no settled industry scheme to adopt here: the proposals for
SemVer on models disagree on where a retrain sits. What is settled is the
shape. Registries moved from stages as a property of a version to aliases
that point at one (MLflow deprecated its stages for `@champion`-style
aliases; Vertex AI and Weights & Biases work the same way), Hugging Face
says to pin a revision by commit hash, and the vector databases are
explicit that a changed embedding model means re-embedding everything,
"even when the successor model produces embeddings with the same number of
dimensions".

A pack is cut and promoted like anything else: tag `models/<pack>/v1.2.0`,
the archive and a manifest (sha256, size, provenance) on that tag's
release, uploaded first to the Dev app record and then, the same file, to
Prod. The one difference from code is that the tag doesn't reproduce the
artifact, so the shelf isn't a convenience. It is the only copy.

Other data assets, by the same rule:

| Asset | Today | Same rule |
| --- | --- | --- |
| CI fixture files (deskhound's `test-samples`) | Replaced in place under a fixed tag, no checksums | A committed manifest with a sha256 per file. The tag can stay fixed: the manifest is the pin |
| Screenshot fixtures | A manifest with sha256, verified on fetch | Already there |
| On-disk formats and database schemas | Integer migrations, per-feature version integers | Contracts: integers, unrelated to the app version. Already there |
| A bundled engine or CLI (commercial's engine pin) | A pinned release, shown as `nowlineVersion` in `/health` | Already there |

## 12. Open decisions

Decided by the Owner, 2027-01-01:

- **The variant**: F. Candidates are `-rc.N`, a failed one is left behind
  for the next, and the release is cut and built on its own.
- **The label is in the artifact**: `-debug`, `-dev`, `-rc.N`, or nothing
  for the real release, so a person can tell them apart. `-dev` is only
  what `dev.yml` builds for the `dev` stage; a local, IDE or pull-request
  build is `-debug`. `.dirty` stays the suffix for uncommitted changes.
- **`main` after a release**: `version.txt` goes to the next patch.
- **A release branch is not for stabilization**: releases are cut from
  `main`, and the branch is primarily for a hotfix. It may be used to
  stabilize a candidate when there is a stated reason.
- **Component folders**: a kind with one member isn't nested (`api/`); a
  kind with several is, each named for who it serves (`api/public/`,
  `api/ops/`). `rest`, `main` and `app` were considered and turned down.
- **App flavor bundle IDs follow the server environment's domain**:
  `dev.foo.app.debug`, `dev.foo.app`, `works.foo.app`, `show.foo.app`,
  `com.foo.app.beta`, `com.foo.app`. Today's `versioning.md` has them all
  under `com.foo.app.*`, which was never what the apps use. Environment
  Domains in `architecture.md` takes precedence over the versioning
  standard on server environments, domains and anything derived from them.
- **A tag's GitHub Release follows the furthest stage it has reached**: a
  draft in `test`, a pre-release in `staging` and `beta`, published at
  `prod`. A dev build has none. Candidates follow the same rule.
- **The tap and bucket carry only `foo-beta` and `foo`.** A CLI tied to a
  server environment also gets a non-prod tap and bucket for `foo-dev`,
  `foo-test` and `foo-staging`: disposable, and cut back to its last 100 commits
  when it grows past that (pruning after 90 days is the alternative).
  `foo-dev`'s formula version is `X.Y.Z-dev.<buildCode>`. Penciled in: provisional until a CLI adopts it. Per-stage formulae in the main tap, and downloads
  served from each environment, were considered and turned down.
  The pair is named `homebrew-tap-nonprod` and `scoop-bucket-nonprod`,
  because none of its formulae talks to prod (decided 2027-01-02). Turned
  down: `-staging`, already one of its three stages; `-prerelease`, which also
  describes `foo-beta` in the main tap; `-internal`, which reads as private
  when its files are public.
- **A CLI's beta stays on our tap and bucket** even if the release moves
  to homebrew-core or Scoop's main bucket.
- **Each mechanism states its intent**: in the standard every mechanism
  opens with a **Why:** line (why there is a bump, a candidate, a release
  branch), so a reader can judge a case the rules don't cover.
- **A hand bump goes through the workflow**: `cut.yml` with `type=bump`
  and `level=minor` or `major` raises `version.txt` on `main` with a commit
  and no tag, so dev builds read the higher number before the cut. The
  next cut never goes below it.
- **Workflows**: `dev.yml`, `cut.yml`, `release.yml`, `promote.yml` and
  `branch.yml`, one trigger each. No `candidate.yml`.
- **The cut**: a type (`rc` or `release`) and a level, on the ref it is
  pointed at. A release tag is built, attached to its GitHub Release and
  promoted to `test` automatically; `beta` and `prod` are dispatched.
- **The release is tagged before it is built.**
- **Words**: stage, server environment, GitHub environment.
- **The stage is called `test`** (was g). So is its server environment:
  the standards said `qa` in nine places (`architecture.md` Environment
  Domains and the health `environment` field, and one row of
  `versioning.md`), renamed to `test` on 2027-01-02 in the same PR as the
  plan. No `qa` or `test` environment had been stood up.
- **The build number** (was l): the commit count at the branch point times
  100, plus commits on the branch. A multiplier of 1,000 was considered on
  2027-01-02 and turned down: 100 is what Signal reserves for the same
  purpose, and it keeps the number a digit shorter.
- **Components** (was d and e): every releasable component has its own
  version, in its own folder, with its own tags. Nothing moves in
  nowline-commercial.
- **Release branches**: one kind of branch for a hotfix and for releasing
  a commit `main` has moved past. Always from a tag, one per component at
  a time, named `release/<component>/vX.Y`. While one is open, nothing is
  cut from `main` for that component. It closes once its release is
  promoted to `prod` (for a store, submitted): `main` is merged into it,
  its PR merges to `main`, and it is deleted. An App Review rejection is
  one of these and keeps its version as `vX.Y.Z+N`; a second rejection
  opens a new branch at the `+2` tag. For a Go module, a Swift package or
  an action it is always a new version.
- **A workflow opens and closes release branches**, `branch.yml`, so the
  checks run before a branch goes.
- **The cut takes `at`**: `main`, a release branch, a tag or a commit. Given
  a tag or commit `main` has moved past, it opens the release branch
  itself, and fails if one is already open.
- **Several components in one cut**: one commit, one tag each, each with
  its own level, beside the single-component dispatch.
- **The root `CHANGELOG.md` is an index** pointing at each component's
  changelog.
- **No "none" level, and a fourth one, `build`**: the level is relative to
  the last published release and defaults to `patch`. `build` cuts the
  same version again as `+N`, on a release branch, while nobody has
  received it.
- **Straight to prod is a supported setup**: a repo with neither `test`
  nor `beta` can have a release tag reach `prod` by itself.
- **`staging` is a stage**: optional, between `test` and `beta`, with its
  own server environment (`.show`). A pre-release stop that may also be
  used for demos. None is stood up yet. Where sections 5 to 9 say four
  stages, this is the fifth.
- **Nothing on a release branch reaches `dev`.**
- **`branch.yml` checks and deletes; it doesn't merge.** Bringing the
  branch back to `main` is an agent's work. Closing merges the branch's PR
  only when it is open, up to date and green.
- **A refusal explains itself**: `cut.yml` and `branch.yml` say which
  precondition failed and print a prompt to hand an agent.
- **`cut.yml` and `branch.yml` run from `main` or from a release branch.**
- **`build.yml`** holds the build, called by `ci.yml`, `dev.yml` and
  `release.yml`. `ci.yml` keeps its name.
- **Model packs** (was i): components like any other, with their own
  version, tags and promotion. The contract is the major and the suffix of
  the hosted pack id. No candidates: a pack is cut as a release.
- **Checks before anything ships**: `dev.yml` and `release.yml` call
  `ci.yml` as well as `build.yml`, and go on only when both pass.
- **A CLI's beta** is a second formula and manifest, `foo-beta`, installed
  beside `foo`, that a tester asks for by name. Like the Beta app it holds
  whatever was promoted to `beta`, a candidate or a release.
- **Every artifact's beta is an opt-in pointer named `beta`** where the
  platform allows a name: the `beta` dist-tag on npm, a `beta` tag on an
  image or an action, the pre-release channel of a VS Code listing (where
  a candidate is published as `X.Y.<buildCode>`, since the Marketplace
  takes no suffix).
- **A promotion brings the earlier stages along**: promoting to `prod`
  first puts the tag in `test` and `beta` if they are behind.
- **One release in flight**: once a release is cut, nothing else is cut for
  that component until it is promoted to `prod`.
- **`latest` and a dry run**: a `tag` input takes `latest` and defaults to
  it, and `cut.yml`, `promote.yml` and `branch.yml` default to
  `dry_run=true`, ending with the exact command to run for real.
- **The worked flows are generated pictures**: scenarios in a data file,
  drawn by a script, committed as SVG (`standards/versioning-flows/`). The
  small Mermaid graphs they replace are gone.
- **Publishing** (was c): at the `prod` promotion.

- **Shared-code fragments**: a shared-code change needs a changelog
  fragment in every component that links it, checked by CI.

- **One scenario file**: `flows.json` draws the pictures and is what the
  release tooling's tests assert against.

Open. The draft standard assumes the first answer to each.

| | Decision | Recommended | Alternative |
| --- | --- | --- | --- |
| h | deskhound | Adopt at 1.0: `version.txt`, commit count plus offset, merges to the Dev record, a cut for each Prod candidate | Keep the train until after launch |
| j | Tag-derived repos (triage, infra) | Move to `version.txt` when next touched | Leave them |

## 13. Sources

Fetched 2027-01-01. Two claims rest on weaker evidence and are marked where
they're used: the closed version train (Apple's forums, not its docs), and
SemVer for models (no primary source; the rule in §11 is this doc's own).

Specs and principles

- SemVer 2.0.0: <https://semver.org/>
- Continuous Delivery patterns: <https://continuousdelivery.com/implementing/patterns/>
- Twelve-Factor, build, release, run: <https://12factor.net/build-release-run>
- DORA, deployment automation: <https://dora.dev/capabilities/deployment-automation/>
- Trunk-based development: <https://trunkbaseddevelopment.com/branch-for-release/>, <https://trunkbaseddevelopment.com/release-from-trunk/>
- Google SRE, release engineering: <https://sre.google/sre-book/release-engineering/>
- Kargo concepts: <https://docs.kargo.io/user-guide/core-concepts/>

Platforms

- Apple build and version numbers: <https://developer.apple.com/library/archive/technotes/tn2420/_index.html>, <https://developer.apple.com/documentation/xcode/setting-the-next-build-number-for-xcode-cloud-builds>
- TestFlight: <https://developer.apple.com/testflight/>
- Apple-hosted asset packs: <https://developer.apple.com/help/app-store-connect/manage-asset-packs/upload-apple-hosted-asset-packs>, <https://developer.apple.com/help/app-store-connect/manage-submissions-to-app-review/submit-apple-hosted-asset-packs>
- Android versioning and Play tracks: <https://developer.android.com/studio/publish/versioning>, <https://support.google.com/googleplay/android-developer/answer/9859348>
- npm dist-tags, unpublish, staged publishing: <https://docs.npmjs.com/cli/v11/commands/npm-dist-tag>, <https://docs.npmjs.com/policies/unpublish>, <https://docs.npmjs.com/staged-publishing>
- Go modules: <https://go.dev/ref/mod>
- VS Code pre-release extensions: <https://code.visualstudio.com/api/working-with-extensions/publishing-extension#prerelease-extensions>
- GitHub workflow triggers, environments, path filters: <https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/trigger-a-workflow>, <https://docs.github.com/en/actions/reference/workflows-and-actions/deployments-and-environments>, <https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax>
- GitHub immutable releases, and actions under them: <https://docs.github.com/en/code-security/concepts/supply-chain-security/immutable-releases>, <https://docs.github.com/en/actions/how-tos/create-and-publish-actions/using-immutable-releases-and-tags-to-manage-your-actions-releases>
- Cloud Run rollouts: <https://cloud.google.com/run/docs/rollouts-rollbacks-traffic-migration>
- Firebase Hosting versions and clone: <https://firebase.google.com/docs/hosting/manage-hosting-resources>
- GoReleaser releases and snapshots: <https://goreleaser.com/customization/release/>, <https://goreleaser.com/customization/snapshots/>

Projects

- Chromium version numbers and release cycle: <https://www.chromium.org/developers/version-numbers/>, <https://chromium.googlesource.com/chromium/src/+/main/docs/process/release_cycle.md>
- Firefox: <https://firefox-source-docs.mozilla.org/contributing/pocket-guide-shipping-firefox.html>
- Kubernetes releases: <https://github.com/kubernetes/community/blob/master/contributors/devel/sig-release/release.md>
- Go release cycle: <https://go.dev/wiki/Go-Release-Cycle>
- Tailscale versions: <https://tailscale.com/kb/1168/versions>, <https://github.com/tailscale/tailscale/blob/main/version/mkversion/mkversion.go>
- Signal Android build file: <https://github.com/signalapp/Signal-Android/blob/main/app/build.gradle.kts>
- Stripe API versioning: <https://docs.stripe.com/api/versioning>
- Vercel promotion: <https://vercel.com/docs/deployments/promoting-a-deployment>
- Uber continuous deployment: <https://www.uber.com/blog/continuous-deployment/>

Tools and monorepos

- release-please: <https://github.com/googleapis/release-please/blob/main/docs/manifest-releaser.md>
- changesets, fixed and linked packages: <https://github.com/changesets/changesets/blob/maintenance/v2/docs/fixed-packages.md>, <https://github.com/changesets/changesets/blob/maintenance/v2/docs/linked-packages.md>
- Lerna version and publish: <https://lerna.js.org/docs/features/version-and-publish>
- Rush version policies: <https://rushjs.io/pages/configs/version-policies_json/>
- Nerdbank.GitVersioning: <https://github.com/dotnet/Nerdbank.GitVersioning>
- MinVer: <https://github.com/adamralph/minver>

Models

- Hugging Face revisions: <https://huggingface.co/docs/huggingface_hub/guides/download>
- MLflow model registry: <https://mlflow.org/docs/latest/ml/model-registry/>
- Vertex AI model aliases: <https://cloud.google.com/vertex-ai/docs/model-registry/model-alias>
- Embedding model migration: <https://qdrant.tech/documentation/tutorials-operations/embedding-model-migration/>, <https://www.mongodb.com/docs/voyageai/tutorials/migrate-embedding-model/>
