# Versioning Worked Flows

The rules are [versioning.md](versioning.md); platform detail is
[versioning-platforms.md](versioning-platforms.md).

Made-up commits, in a repo with one component and every stage but `staging`.
Commands leave out `-f dry_run=false`. Each table shows a flow's commits, what
ran, what a build of each commit reads and the stage it reached.

Each picture shows a flow's branches and tags, what a build of each commit
reads, what ran and the stage it reached; the table under it says the same in
words. The pictures are generated from
[versioning-flows/flows.json](versioning-flows/flows.json) by
`personal-release/scripts/flows.py`, so don't edit an SVG by hand: edit the
scenario file, run `make -C agents versioning-flows` where the standards live
and commit both. The release tooling's tests are to assert against the same
file, so a picture and a test can't disagree about what a flow does.

Contents: [The happy path](#1-the-happy-path) · [App Review rejects the release](#2-app-review-rejects-the-release) · [A fix that goes forward from main](#3-a-fix-that-goes-forward-from-main) · [A hotfix to a published release](#4-a-hotfix-to-a-published-release) · [Releasing exactly what a candidate tested](#5-releasing-exactly-what-a-candidate-tested)

## 1. The happy path

![The happy path: branches, tags, what a build reads, what ran and the stage reached](versioning-flows/flow-1.svg)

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

A candidate's commit is also `main`'s head, so `dev.yml` builds it as a dev
build too.

## 2. App Review rejects the release

The Prod upload of `v0.2.1` was submitted and rejected, and the fix needs
a new binary. `0.2.1` isn't published, so the fix keeps the version.

![App Review rejects the release: branches, tags, what a build reads, what ran and the stage reached](versioning-flows/flow-2.svg)

| Commit | Branch | What happened | What ran | A build reads | Lands in |
| --- | --- | --- | --- | --- | --- |
| `7d8e9f0` | `main` | The release, submitted | `promote.yml -f tag=v0.2.1 -f stage=prod` | `0.2.1+7d8e9f0 (146600)` | `beta`, then `prod`: rejected. Its GitHub Release stays a pre-release |
| `b2c3d4e` | `main` | The same cut left `version.txt` at `0.2.2` | `dev.yml` | `0.2.2-dev+b2c3d4e (146700)` | `dev` |
| `c4d5e6f` | `release/v0.2` | `branch.yml -f action=open -f tag=v0.2.1`, then the fix merges to the branch | `ci.yml` | Built and tested | Nowhere |
| `4e5f6a7` | `release/v0.2` | `cut.yml -f type=release -f level=build -f at=release/v0.2`. `0.2.1` isn't published, so it can be cut again as `v0.2.1+2` | `release.yml`, then `test` by itself | `0.2.1+4e5f6a7 (146602)` | `test` |
| | | The Owner promotes | `promote.yml -f tag=v0.2.1+2 -f stage=prod` | The same build. The store sees `0.2.1`, build `146602` | `beta`, then `prod`: submitted again |
| `f1a2b3c` | `release/v0.2` | Submitted. An agent merges `main` into the branch and opens its PR | `ci.yml` | Built and tested | Nowhere |
| `d6e7f80` | `main` | The PR merges: the fix and the changelog. `main` stays at `0.2.2` | `dev.yml` | `0.2.2-dev+d6e7f80 (146800)` | `dev` |
| | `release/v0.2` | `branch.yml -f action=close` checks it was promoted and merged, then deletes the branch | | | |

The tag's `+2` and the build's `+4e5f6a7` are separate things.

## 3. A fix that goes forward from `main`

`0.2.1` is live and `main` holds nothing else unreleased, so the fix is
simply the next release. No branch.

![A fix that goes forward from main: branches, tags, what a build reads, what ran and the stage reached](versioning-flows/flow-3.svg)

| Commit | What happened | What ran | A build reads | Lands in |
| --- | --- | --- | --- | --- |
| `e1f2a3b` | The fix merged | `dev.yml` | `0.2.2-dev+e1f2a3b (146800)` | `dev` |
| `f3a4b5c` | `cut.yml -f type=release -f level=patch`, with no candidate first | `release.yml`, then `test` by itself | `0.2.2+f3a4b5c (146900)` | `test` |
| | The Owner promotes | `promote.yml -f tag=v0.2.2 -f stage=prod` | The same build | `beta`, then `prod` |

## 4. A hotfix to a published release

`0.2.1` is live and `main` has later work. The mechanism is flow 2's; the
tag is the next patch because `0.2.1` is published. Nothing is cut from
`main` until the branch is back in.

![A hotfix to a published release: branches, tags, what a build reads, what ran and the stage reached](versioning-flows/flow-4.svg)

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

## 5. Releasing exactly what a candidate tested

`rc.2` passed, and `main` has since taken work meant for later. The cut is
given the candidate's tag and opens the release branch itself.

![Releasing exactly what a candidate tested: branches, tags, what a build reads, what ran and the stage reached](versioning-flows/flow-5.svg)

| Commit | Branch | What happened | What ran | A build reads | Lands in |
| --- | --- | --- | --- | --- | --- |
| `aa11bb2`, `cc33dd4` | `main` | Later work merged | `dev.yml` | `0.2.1-dev+cc33dd4 (146700)` | `dev` |
| `e7f8a9b` | `release/v0.2` | `cut.yml -f type=release -f at=v0.2.1-rc.2`. `main` has moved past the tag, so the cut opens the branch there | `release.yml`, then `test` by itself | `0.2.1+e7f8a9b (146501)` | `test`; then `beta` and `prod` on one promotion |
| `b8c9d0e` | `release/v0.2` | Released. An agent merges `main` into the branch and opens its PR | `ci.yml` | Built and tested | Nowhere |
| `6a5b4c3` | `main` | The PR merges: the dated changelog section, and `version.txt` at `0.2.2` | `dev.yml` | `0.2.2-dev+6a5b4c3 (146800)` | `dev` |
| | `release/v0.2` | `branch.yml -f action=close` checks it was promoted and merged, then deletes the branch | | | |
