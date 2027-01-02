# personal-release setup

Read when setting up versioning in a repo or moving its changelog to
fragments. The cut, promote and branch flows are in [SKILL.md](SKILL.md).
These steps install today's templates. The standard's `cut.yml`,
`promote.yml`, `branch.yml`, `build.yml` and `dev.yml` aren't in
`templates/` yet (SKILL.md "What runs today").

Contents:

- Set up versioning in a repo
- Changelog fragments
  - Set it up
  - Adopt it in an existing repo

## Set up versioning in a repo

1. Create `version.txt` with the last released version, or `0.1.0` if none
   has shipped, and make every package version field match it. That is what
   `bump_version.py` reads; the standard's working version waits for
   `cut.py`.
2. Copy [`templates/bump_version.py`](templates/bump_version.py) to
   `scripts/bump_version.py`. It bumps `version.txt`, every `package.json`
   outside `node_modules`, `pyproject.toml` `[project]`, and `Cargo.toml`
   `[package]` in lock-step, moves the changelog entries, and refuses if the
   fields already disagree. Other surfaces (Info.plist, Gradle, Maven,
   Docker tags, Windows resources) should read `version.txt` at build time;
   versioning-platforms.md "Per-platform surfaces" gives each projection.
3. Copy [`templates/release.yml`](templates/release.yml) to
   `.github/workflows/release.yml`, and add a `RELEASE_TOKEN` secret that can
   push. `GITHUB_TOKEN` pushes don't trigger the tag workflows.
4. Set `fetch-depth: 0` on every checkout that computes a build code.
5. Bake `<version>`, `<sha>`, and `<buildCode>` into the binary or app at
   build time, so `--version` and About screens show the full string.
   versioning-platforms.md "Baked-in values" lists the mechanism per
   language.
6. Add `CHANGELOG.md` and set up changelog fragments (next section). A new
   repo starts on fragments; its `CHANGELOG.md` is just the title, the
   preamble, and no `## [Unreleased]` heading.

## Changelog fragments

Each PR adds `.changelog/<name>.txt` instead of editing `CHANGELOG.md`;
the release step assembles them. The format and rules are in
[`documentation.md`](../personal-standards/standards/documentation.md#changelog).
It fixes conflicts with or without a merge queue, so it fits repos that
can't have one (Team plan private repos) or don't need one.

### Set it up

1. Copy [`templates/changelog.py`](templates/changelog.py) to
   `scripts/changelog.py`, beside `scripts/bump_version.py`, which then
   assembles the fragments on its own. A repo with its own release script
   calls `python3 scripts/changelog.py release X.Y.Z` in place of its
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
