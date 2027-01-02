# Adopting the release tooling in a repo that ships already

Read when moving an existing repo onto `personal-release`'s templates; a
per-repo handoff cites one section of this file. A new repo never needs it
(`personal-new-project`). [setup.md](setup.md) is the install; this file adds
what an existing repo does first, and what it retires.

Contents: [The first repo](#the-first-repo-check-these-live) · [Every repo](#every-repo) · [Today's standard](#a-repo-on-todays-standard) · [Versions from tags](#versions-from-tags) · [Run-number build codes](#run-number-build-codes) · [No versions](#no-versions-deploys-main) · [Every flavor on every merge](#every-flavor-on-every-merge) · [Report back](#report-back)

## The first repo: check these live

The tooling rests on these, and GitHub's docs settle none of them. The first
repo to adopt it makes them as the first step of its handoff: 1, 6 and 7
before anything is copied, the rest on trial candidates once the templates are
in, before a release. Write each answer in that repo's PR. A wrong one goes in
its [report back](#report-back), to be fixed here before a second repo copies
the templates. Checks 8 to 10 need several components, so they fall to the
first repo that has them.

| # | Check | How | Right when |
| --- | --- | --- | --- |
| 1 | A draft Release leaves its tag uncreated; the cut's atomic push needs it | Commands below | `ls-remote` prints nothing |
| 2 | `GITHUB_TOKEN` can publish a Release whose tag has other workflow files than `main` | Promote a tag to `prod` after `main` changed a workflow | The Release is published |
| 3 | `release.py` uploads through `gh api` (only ever run against a stand-in) | The first tag's `release.yml` run | The draft has the files and `manifest.json` |
| 4 | The release App needs no Workflows permission to push a branch at an old tag with other workflow files, or to merge a pull request that changes one | Open a release branch at such a tag, then close one whose fix touches a workflow | Neither is refused; if one is, give the App Workflows write |
| 5 | What `mergeable_state` reads while a `branch.yml` run is on the pull request's head (only where it runs there: [setup.md](setup.md#set-up-versioning-in-a-repo) says which branches may) | A `close` dry run, dispatched there | Not `blocked` or `unknown`, which `close` refuses |
| 6 | `refs/pull/N/head` of a squash-merged pull request, its branch deleted, still fetches | `git fetch origin refs/pull/N/head` | It fetches |
| 7 | `releases/generate-notes` refuses a token with read access only, which is how `branch.py` knows it can't see drafts | Commands below | HTTP 403 |
| 8 | Components only: a download URL works with the tag's `/` written `%2F` | `curl -fsIL https://github.com/OWNER/REPO/releases/download/api%2Fv0.2.1/NAME` on a published release | HTTP 200 |
| 9 | A job-level `concurrency` with `queue: max` queues more than one waiting run (GitHub's example is at workflow level) | Components only: dispatch three promotions of one component back to back | All three finish; none is cancelled |
| 10 | Components only: a `dev` deploy finds its own build's jobs by name (`build <component> / …`), and one component's failed build holds back no other; the healthy one deploying also settles that an artifact name may hold `@` and that `GITHUB_TOKEN` can write the `task=dev` deployment | Merge a change to two components, one of whose builds fails | The other is deployed and recorded; the broken one is refused for its build |

Check 1. The tag name matches no workflow trigger:

```fish
gh release create zz-check --repo OWNER/REPO --draft --title zz-check --notes check
git ls-remote --tags origin zz-check
gh release delete zz-check --repo OWNER/REPO --yes
```

Check 7, with a fine-grained token that has Contents read-only on the repo:

```fish
read -gx -s -P 'Read-only token: ' GH_TOKEN
gh api -X POST repos/OWNER/REPO/releases/generate-notes -f tag_name=v0.0.0
set -e GH_TOKEN
```

## Every repo

Do these before the templates land:

- **Read what the tags already say.** `vX.Y.Z` and `<folder>/vX.Y.Z` tags are
  releases. One with no Release counts as published. One whose Release is a
  draft or a pre-release reads as a release in flight, which refuses every
  cut: publish it if it went out, and delete the Release if it never did.
  Either way its version then counts as published, since a pushed tag is never
  deleted: the next cut goes past it and commits are counted from it, so name
  the tag when opening a branch at an older one. Tags of any other shape (`api-v1.0.0`, `v1.0.0-beta.1`, `v0`) are ignored, so set
  `version.txt` above them by hand
- **Close old release branches.** Any `release/vX.Y` or
  `release/<folder>/vX.Y` on `origin` reads as open and stops every cut on
  `main`. Finish it the old way and delete it
- **Finish what is in flight**, and cut nothing the old way once the templates
  are in
- **`main` is the branch the build code counts from.** Rename another default
  branch first
- **A component's tags carry its folder.** A renamed or moved component's old
  tags can't be promoted, and don't count as its releases
- **No rolling back to a tag from before adoption** through `promote.yml`: it
  has no manifest. Note how to redeploy the last one before you remove the job
  that did it

The **base set** of files, which each section below adds to or trims.
[setup.md](setup.md) says how each is filled in:

- `scripts/`: `build_info.py`, `github.py`, `cut.py`, `changelog.py`,
  `branch.py`, `release.py`, `promote.py`, `deploy.py`, `dev.py`
- `.github/workflows/`: `cut.yml`, `branch.yml`, `build.yml`, `dev.yml`,
  `release.yml`, `promote.yml`, `changelog.yml`
- `version.txt`, `CHANGELOG.md`, `.changelog/README.md`,
  `.github/release.json`

With several components, follow [setup.md "Several components"](setup.md#several-components)
too. With no `dev` stage, leave `dev.yml` out, and with one component `dev.py`
too ([setup.md "Build once and promote"](setup.md#build-once-and-promote)).

Then, once: the release App, the `release` environment, the ruleset on
`release/**`, a tag ruleset on `v*` (`**/v*` too with several components; where
`point()` moves `v0`, `v*.*.*` and `**/v*.*.*` instead), and a GitHub
environment per stage. Without the tag ruleset, anyone with write
access can tag a commit and promote it. [setup.md](setup.md#set-up-versioning-in-a-repo)
has each one's settings. These are the Owner's.

## A repo on today's standard

`version.txt` holds the last release, a `release.yml` dispatch tags, and a
publish job rebuilds at the tag.

1. In one PR, raise `version.txt` to the next patch.
2. Move the publish job's build into `build.yml`'s "Build into dist/", and its
   publish and deploy into `deploy.py`.
3. Delete the publish job's workflow, the old `release.yml` (the template
   takes its name) and `scripts/bump_version.py`.
4. Leave a hand-edited `## [Unreleased]` where it is: the next cut folds it in
   ([setup.md "Adopt it in an existing repo"](setup.md#adopt-it-in-an-existing-repo)).

**Copy:** the base set.

**One-time commands**, before the PR:

```fish
git fetch --tags --force origin
git tag --list --sort=-v:refname 'v*' '*/v*'
gh release list --repo OWNER/REPO --limit 200
git ls-remote --heads origin 'release/*'
```

After it merges, the first cut's dry run:

```fish
gh workflow run cut.yml --repo OWNER/REPO --ref main -f type=rc -f level=patch
```

## Versions from tags

The version is whatever `git describe` or the latest tag says.

1. Add `version.txt`: the next patch after the highest release tag.
2. Replace every `git describe`, and every version injected from the tag name,
   with `build_info.py` ([setup.md](setup.md#set-up-versioning-in-a-repo), the
   "Bake the build string" step).
3. A repo whose tag is its publication (a Go module, a Swift package, an
   action) sets `tag_publishes` in `release.json`.
4. A version file that triggers a release when it changes becomes
   `version.txt`, and the trigger goes. Manifests that carry a version
   (`package.json` and the rest) are set to match it.
5. Rolling tags (`v0`, `v0.5`) move in `deploy.py`'s `point()`, at `prod`:
   delete the job that moved them at the tag.
6. Tags under a prefix that is a folder, such as `infra/v*`, are that
   component's.

**Copy:** the base set, with `"tag_publishes": true` where step 3 applies.

**One-time commands**, before the PR, and the first dry run after it:

```fish
git fetch --tags --force origin
git tag --list --sort=-v:refname 'v*' '*/v*'
gh release list --repo OWNER/REPO --limit 200
gh workflow run cut.yml --repo OWNER/REPO --ref main -f type=rc -f level=patch
```

## Run-number build codes

The build number is a CI run number, often on a base, so the stores hold a
number far above the commit count.

1. Add `version.txt` as `X.Y.Z`, with a real patch.
2. Read the highest build number either store has, for every app record.
3. The build code is `main`'s commit count times 100, plus the offset. Write
   `build-offset.txt` so that it clears step 2's number: highest + 1 minus the
   count times 100, rounded up to a round number. No file when that is zero or
   less.
4. Feed `CFBundleVersion` and `versionCode` from `build_info.py`, and delete
   the run-number arithmetic and any bump workflow.

**Copy:** the base set, plus `build-offset.txt`.

**One-time commands.** The first prints what step 3 multiplies; the second,
once `build_info.py` and the file are in, must print a number above step 2's:

```fish
git rev-list --count origin/main
python3 scripts/build_info.py --field BUILD_CODE
```

## No versions, deploys main

Nothing has a version, and a merge to `main` deploys production.

1. Add `version.txt` at `0.1.0`, and a `release.json` with the stages.
2. The merge deploy moves to `dev.yml`, and deploys **dev**. `prod` then moves
   only by promotion, so it stays on its last deploy until the first release
   reaches it. Cut that release soon, and say so in the PR.
3. There has to be a dev environment to deploy to: `dev` and `prod` are both
   required. Standing one up comes first, and is the Owner's.
4. Images named by date or commit are named by the release from here: the
   build records the digest ([`release.yml`](templates/release.yml), the
   comment in its `release` job).

**Copy:** the base set.

**One-time commands**, once `version.txt` is on `main`:

```fish
gh workflow run cut.yml --repo OWNER/REPO --ref main -f type=release -f level=patch
```

Without `-f dry_run=false` that is a dry run, which names the command to run
for real.

## Every flavor on every merge

An app whose merges upload Dev, Beta and Prod to TestFlight or Play.

1. A merge uploads Dev and nothing else: that upload moves to `deploy.py`'s
   `dev()`.
2. Test, Staging, Beta and Prod are built from the tag, once, and uploaded by
   `release.yml`; `promote.py` releases each to its group, and submits Prod
   (versioning-platforms.md "App flavors"). Delete the merge-triggered uploads.
3. `release.json` lists the stages the app has. Where `beta` is a TestFlight
   group, it is a stage.
4. Build numbers from the commit count need no offset: the new scheme is a
   hundred times higher.

**Copy:** the base set.

**One-time commands:** the store setup is by hand, in each console. Check no
old build number is above what the new scheme makes:

```fish
python3 scripts/build_info.py --field BUILD_CODE
```

## Report back

Every handoff that adopts the standard ends by saying what the repo showed about
the standard, this skill and its templates. The adopting session changes
nothing in the repo this guide lives in: it works around what doesn't fit, and
reports it.

**When:** once the adoption PR is merge-ready, and finished when the trial
candidates have run; for a plan, at the end of its run. A finding that would
hit the next repo too is reported as soon as it is found.

**What counts:** a live check that came out wrong, a template changed outside
its fill-in places, a rule that didn't fit or that two places state
differently, a step in this guide that was missing, wrong or out of order, and
a guess the session had to make.

**The form:** a prompt for a session on this guide's repo, opening with the header of
[session-handover.md](../personal-standards/standards/session-handover.md#header-preflight-and-model),
printed in chat and kept in the adoption PR's description, where the next repo
reads what blocks it. It holds the live checks' answers and one row a finding.
With nothing to change, it is one line and those answers.

| File and section here | What happened, and the evidence | Kind: standard, skill, template or guide | Proposed change | Blocks the next repo? |
| --- | --- | --- | --- | --- |

This guide's repo is public, so a private repo's code, names and data stay out of the
rows. Describe the shape ("a repo with two web components").

**Who acts:** the session that gets the prompt checks each row against `main`,
scores a rule change with `personal-mvb`, and asks the Owner which to make. A
row that blocks the next repo is merged before that repo starts.
