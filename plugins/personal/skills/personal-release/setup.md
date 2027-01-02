# personal-release setup

Read when setting up versioning in a repo or moving its changelog to
fragments. The cut, promote and branch flows are in [SKILL.md](SKILL.md).
These steps install the templates there are: the cut, the release branch, the
build, the promotion and the changelog check.
A repo that ships already reads [migrate.md](migrate.md) first.

Contents:

- Set up versioning in a repo
- Build once and promote
- Several components
- Changelog fragments
  - Set it up
  - Adopt it in an existing repo

## Set up versioning in a repo

1. Create `version.txt` with the version `main` is working toward, as `X.Y.Z`:
   the next patch after the last release, or `0.1.0` if none has shipped. Make
   every `package.json`, `pyproject.toml` `[project]` and `Cargo.toml`
   `[package]` version match it: the cut writes them together and refuses if
   they differ. Other surfaces (Info.plist, Gradle, Maven, Docker tags, Windows
   resources) read `version.txt` at build time; versioning-platforms.md
   "Per-platform surfaces" gives each projection. The cut doesn't rewrite
   `Cargo.lock` or `uv.lock`, so CI that runs `--locked` fails on a cut's
   commit.
2. Copy [`templates/cut.py`](templates/cut.py),
   [`templates/build_info.py`](templates/build_info.py),
   [`templates/github.py`](templates/github.py) and
   [`templates/changelog.py`](templates/changelog.py) to `scripts/`.
3. Add `CHANGELOG.md` and set up changelog fragments (next section); `cut.py`
   refuses without them. A new repo starts on fragments: its `CHANGELOG.md` is
   just the title, the preamble, and no `## [Unreleased]` heading.
4. Copy [`templates/cut.yml`](templates/cut.yml) and
   [`templates/branch.yml`](templates/branch.yml) to `.github/workflows/`, and
   [`templates/branch.py`](templates/branch.py) to `scripts/`. They need a
   GitHub App installed on the repo (Contents and Pull requests read and write,
   Actions and Deployments read, allowed to push to `main` and `release/**`)
   and a `release` GitHub environment with the variable `RELEASE_APP_CLIENT_ID`
   and the secret `RELEASE_APP_PRIVATE_KEY`. Limit the environment's deployment
   branches to `main` and `release/**`, and give `release/**` a ruleset that
   restricts creations and deletions and requires a pull request, with the App
   and the Owner on its bypass list. Creation counts: a workflow on a branch the
   environment allows can read the key, so whoever can make a `release/x` can
   read it. Deletion counts too: "delete head branches" would otherwise drop a
   release branch when its PR merges, and `close` deletes it as the App.
   Add a tag ruleset on `v*` (and `**/v*` with several components) too, that
   restricts creating, updating and deleting tags, with the App and the Owner on
   its bypass list: anyone with write access can otherwise tag a commit and
   promote it. A repo whose promotion moves rolling tags such as `v0` (an
   action) uses `v*.*.*` (and `**/v*.*.*`) instead, which still covers every tag
   that can be promoted.
   Creating the App, the environment, the rulesets and the key are the Owner's.
5. Make sure `ci.yml`, by that name, runs on `main`'s head and on pull requests
   into `release/**`: the cut refuses a commit it didn't pass. Until there is a
   `dev.yml` that calls it, give it a `push: {branches: [main]}` trigger. With
   no `release.yml` to run it on a tag, add `release/**` to that push trigger:
   a candidate's own commit on a release branch has no pull request.
6. Check every workflow a tag push starts. `v*` and `v*.*.*` match
   `v0.2.1-rc.1` too, so a publish job excludes candidates
   (`tags: ['v*.*.*', '!v*-rc.*']`), and a job that makes the tag's GitHub
   Release uploads to the draft the cut made instead.
7. Set `fetch-depth: 0` on every checkout that computes a build code.
8. Bake the build string into the binary or app at build time, from
   `python3 scripts/build_info.py --env`, so `--version` and About screens show
   it. A tag's build passes `--tag <tag>` (or sets `BUILD_TAG`) and a build of
   a merge to `main` passes `--label dev`: with neither it reads `-debug`.
   versioning-platforms.md "Baked-in values" lists the mechanism per
   language.
9. Write `.github/release.json` (design.md "release.json");
   `personal-new-project` always does. By hand, only a repo with one component
   at its root, just `dev` and `prod`, no automatic stage and a tag that isn't
   its publication can leave it out: that is what no file means.

A repo moving from `bump_version.py`: [migrate.md](migrate.md#a-repo-on-todays-standard).

## Build once and promote

After the steps above. It replaces the repo's own tag-triggered build, publish
and deploy jobs, so move what they do first.

1. Copy [`templates/build.yml`](templates/build.yml) to
   `.github/workflows/`, and fill its "Build into dist/" step.
2. Make `ci.yml` callable, as the head of
   [`templates/dev.yml`](templates/dev.yml) lists: `workflow_call`, and a call
   to `build.yml` on pull requests. With a `dev` stage, remove its `push`
   trigger on `main`, since `dev.yml` runs it there. With no `dev` stage, keep
   that trigger: nothing else tests `main`, and every cut would be refused.
3. Copy [`templates/dev.yml`](templates/dev.yml),
   [`templates/release.yml`](templates/release.yml) and
   [`templates/promote.yml`](templates/promote.yml) to `.github/workflows/`,
   and [`templates/release.py`](templates/release.py),
   [`templates/promote.py`](templates/promote.py),
   [`templates/deploy.py`](templates/deploy.py) and
   [`templates/dev.py`](templates/dev.py) to `scripts/`. Leave `dev.yml` and
   `dev.py` out of a repo with no `dev` stage.
4. Fill in `scripts/deploy.py`. A CLI sets `CLI`; anything else writes
   `deploy`, `point` and `dev` (design.md "deploy.py"). It refuses until then.
5. List the repo's stages in `.github/release.json` (step 9 above).
6. Create a GitHub environment for each stage, with its secrets, deployment
   branches limited to `main`. A tap or bucket needs a second GitHub App
   (Contents read and write on those repos only) whose client id, key and repo
   names are that environment's `TAP_APP_CLIENT_ID`, `TAP_APP_PRIVATE_KEY` and
   `TAP_REPOSITORIES`. Creating the App, the environments and the keys are the
   Owner's.
7. A repo that lints its workflows with actionlint ignores the messages
   design.md "dev.yml and the ci.yml contract" names.

## Several components

For a repo that releases more than one (versioning.md "Components"): the steps
above and the fragments below, with these differences.

1. Write `.github/release.json` with an entry for each component's folder
   (design.md "release.json"), and none for `"."`.
2. Give each folder its own `version.txt`, `CHANGELOG.md` and `.changelog/`;
   no `version.txt` at the root. The root `CHANGELOG.md` is
   [`templates/changelog-index.md`](templates/changelog-index.md), with a link
   per component and no `.changelog/` beside it.
3. List each shared folder under `shared` in release.json with the components
   that link it; `api/contract` goes there with the clients that use it
   (`"shared": {"api/contract": ["web"]}`). The changelog check and the dev
   build read it, so `build_info.py` is copied beside `changelog.py`. A path
   outside every component and `shared` key builds nothing, so list a root
   lockfile there too, with the components it locks (`"uv.lock": ["api"]`).
4. Create each stage's GitHub environment for each component,
   `<component>-<stage>` with each `/` a `-` (`api-prod`, `web-app-prod`).
   `release` stays one.
5. A tag pattern of the repo's own needs `**/` before it (`**/v*.*.*`).
6. Make build.yml's "Build into dist/" step build only `$BUILD_COMPONENT`, which
   every workflow's build sets. A local build passes
   `build_info.py --component api`.
7. Copy [`templates/dev.py`](templates/dev.py) to `scripts/` whether or not
   any component has a `dev` stage: `ci.yml` runs it too. In `dev.yml`, delete
   the top-level `concurrency` block; each component's deploy has a group of
   its own. With no `dev` stage in any component, leave `dev.yml` out and keep
   `ci.yml`'s `push` trigger on `main`.
8. Give `ci.yml` the three jobs the head of
   [`templates/dev.yml`](templates/dev.yml) lists, so a pull request builds
   each component it touches. Require `builds`, which fails when any of those
   builds did, and never a `build <component>` check: a pull request that
   doesn't touch the component never reports it.

## Changelog fragments

Each PR adds `.changelog/<name>.txt` instead of editing `CHANGELOG.md`;
the release step assembles them. The format and rules are in
[`documentation.md`](../personal-standards/standards/documentation.md#changelog).
It fixes conflicts with or without a merge queue, so it fits repos that
can't have one (Team plan private repos) or don't need one.

### Set it up

1. Copy [`templates/changelog.py`](templates/changelog.py) to
   `scripts/changelog.py`. `cut.py` imports it. A repo with its own release
   script calls `python3 scripts/changelog.py release X.Y.Z` in place of its
   changelog step.
2. Create `.changelog/` beside each `CHANGELOG.md` that ships (a monorepo
   package with its own changelog gets its own), each with
   [`templates/changelog-readme.md`](templates/changelog-readme.md) as its
   `README.md`.
3. Copy [`templates/changelog.yml`](templates/changelog.yml) to
   `.github/workflows/changelog.yml`, create a `no-changelog` label, and
   once it has run, make the `changelog` job a required check. Ask before
   changing labels or branch protection (`Apply` or `Skip`): they're
   outward-facing.
4. Make the release commit stage the deletions. `git commit -am` does;
   a workflow that `git add`s named paths needs the `.changelog/`
   directories added to its list.
5. Rewrite every place that tells contributors or agents to append to
   `## [Unreleased]`: `AGENTS.md`, `CONTRIBUTING.md`, the PR template, the
   release doc, agent workflow prompts. `grep -rn Unreleased` finds them.

### Adopt it in an existing repo

Do steps 1 to 5 in one PR, plus:

- **Leave the pending Unreleased entries where they are.** The next
  release folds them in ahead of the fragments, under the same headings,
  and drops the `## [Unreleased]` heading. Splitting them into fragments
  is churn that conflicts with every open PR.
- **Rewrite the preamble** so it points at `.changelog/` instead of
  `## [Unreleased]`.
- **Open PRs that already add a `CHANGELOG.md` entry** fail the new check.
  Each moves its entry into a fragment: a small edit, and it can't
  conflict. Pending legacy entries can't be reworded until they ship.
- **Retire the old changelog-promotion script** and its tests, and point
  any Make target at `changelog.py`.
- **Prove it before merging**: `changelog.py release <next> --dry-run`
  on the branch, and diff its output against the old script's.
