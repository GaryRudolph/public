# personal-release setup

Read when setting up versioning in a repo or moving its changelog to
fragments. The cut, promote and branch flows are in [SKILL.md](SKILL.md).
These steps install the templates there are: the cut, the build string and the
changelog check. `build.yml`, `dev.yml`, `release.yml`, `promote.yml` and
`branch.yml` aren't ready (SKILL.md "What runs today"), so the repo keeps its
own build and publish jobs. Don't copy `templates/release.yml` or
`templates/bump_version.py`: they are the earlier flow.

Contents:

- Set up versioning in a repo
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
4. Copy [`templates/cut.yml`](templates/cut.yml) to
   `.github/workflows/cut.yml`. It needs a GitHub App installed on the repo
   (Contents read and write, Actions read, allowed to push to `main`) and a
   `release` GitHub environment with the variable `RELEASE_APP_CLIENT_ID` and
   the secret `RELEASE_APP_PRIVATE_KEY`. Limit the environment's deployment
   branches to `main`, or a workflow on any branch can read the key. Creating
   the App, the environment and the key are the Owner's.
5. Make sure `ci.yml`, by that name, runs on `main`'s head: the cut refuses a
   commit it didn't pass. Until there is a `dev.yml` that calls it, give it a
   `push: {branches: [main]}` trigger.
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
9. Only for a repo with stages besides `dev` and `prod`, or whose tag is its
   publication (a Go module, a Swift package, an action): write
   `.github/release.json` (design.md "release.json").

A repo moving from `bump_version.py` does the same, and in one PR raises
`version.txt` to the next patch and removes that script and the workflow that
ran it.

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
