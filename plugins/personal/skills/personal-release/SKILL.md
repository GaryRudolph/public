---
name: personal-release
description: >-
  Cuts releases to the personal versioning standard: picks the SemVer
  bump, updates version.txt, packages and CHANGELOG, tags, runs hotfixes
  from release branches, computes build strings, sets up versioning and
  .changelog/ fragment files. Use for "cut a release", "release this",
  "bump the version", "tag v…", "ship a hotfix", "what version is this
  build", "changelog fragments".
---

# personal-release

The canonical rules are in
[`versioning.md`](../personal-standards/standards/versioning.md), with
platform fields in
[`versioning-platforms.md`](../personal-standards/standards/versioning-platforms.md)
and worked flows in
[`versioning-flows.md`](../personal-standards/standards/versioning-flows.md);
core.md "Versioning" has the summary. Setting up versioning in a repo, or
moving its changelog to fragments: read [setup.md](setup.md).

**An agent promotes to `prod`, or cuts, only on the Owner's word for that
tag.**

## What runs today

The standard is ahead of the tooling. A flow whose template isn't in
`templates/` yet runs the way the last column says.

| Flow | Waits for | Today |
| --- | --- | --- |
| Cut a release | `cut.yml`, `cut.py` | "Cut a release" below, on `release.yml` and `bump_version.py` |
| Cut a candidate, raise the working version | `cut.yml`, `cut.py` | Not available. Never hand-tag a candidate: a publish job on `v*.*.*` would ship it |
| Build a tag once | `build.yml`, `dev.yml`, the rewritten `release.yml` | The tag push starts the repo's own build and publish jobs |
| Promote | `promote.yml`, `promote.py` | The repo's own deploy and publish steps |
| Release branches | `branch.yml`, `branch.py` | "Hotfix" below, by hand |

In a repo on today's templates, `version.txt` holds the last released
version, which is what `bump_version.py` bumps from. Don't move it to the
next one.

## Cut, promote and branch

For a repo that has the workflows (versioning.md "Cut", "Promote",
"Release branches"). Each is a dry run by default: dispatch it, show the
Owner the run summary, then run the command it ends with, which carries
`-f dry_run=false`.

- **Cut**: `gh workflow run cut.yml -f type=rc -f level=patch` (or
  `type=release`, `type=bump`). Propose the type, level and `at` with
  evidence: the pending fragment kinds, and the commits at `at` since the
  last candidate. The Owner picks
- **Promote**: `gh workflow run promote.yml -f tag=v0.2.1-rc.1 -f stage=beta`.
  `tag=latest` is the default. Rolling back is promoting an earlier release
- **Branch**: `gh workflow run branch.yml -f action=open -f tag=v0.2.1`, the
  fix by PR, then `cut.yml -f type=release -f at=release/v0.2`, bring the
  branch back to `main`, and `branch.yml -f action=close`

## Start with the facts

```bash
python3 scripts/release_facts.py            # add --next patch|minor|major to preview
```

It reports the branch, whether the tree is clean or the clone is shallow,
the commit count, the last v-tag and the commits since it, every version field
and whether it matches `version.txt`, pre-release suffixes, the CHANGELOG's
Unreleased entries, release tooling and checkout depth, the platform surfaces
the repo appears to ship, and `/api/vN` contract paths. It makes no
recommendation. Decide from these facts.

## Cut a release

1. **Preconditions.** On `main`, or a release branch (`release/vX.Y`). Clean
   tree, CI green on HEAD, not already tagged, every version field matching
   `version.txt`. Stop and report anything that isn't met.
2. **Propose the level.** Read the commits and the pending entries since
   the last tag:
   - `major`: a breaking change to the public API, CLI, or schema
   - `minor`: a backward-compatible feature
   - `patch`: bug fixes only

   On `0.x`, a breaking change may be a minor, but call it out in the
   changelog. Give the Owner the level and a sentence of evidence. **The Owner picks**,
   in a choice dialog where the harness has one (Claude Code's
   `AskUserQuestion`): `patch`, `minor`, `major`, the proposed one first
   and marked `(Recommended)`.
3. **Check the changelog.** Unreleased (or, with fragments,
   `python3 scripts/changelog.py preview`) should describe what ships.
   Offer to fill gaps from the commits, but don't invent entries.
4. **Release.** With the Owner's go-ahead (a dialog naming the exact command and
   version: `Release vX.Y.Z` or `Not yet`):
   - If the repo has a Release workflow:
     `gh workflow run release.yml -f level=<level>` (add
     `--ref release/vX.Y` on a release branch), then watch it.
   - Otherwise, locally: `python3 scripts/bump_version.py <level>` (on a
     release branch add `--line vX.Y`, so the bump can't leave it), review
     the diff, commit `release vX.Y.Z`, `git tag -a vX.Y.Z -m vX.Y.Z`, and
     push the branch and the tag. Pushing is outward-facing, so confirm first
     (`Push` or `Not yet`).
5. **After.** The tag push starts the per-platform publish jobs. Check they
   ran. From then on, dev builds read `X.Y.Z+<sha>`.

Never put `+sha` into a published version field (`package.json`,
`pyproject.toml`, `Info.plist`, the Play `versionName`).
versioning-platforms.md "Per-platform surfaces" says which field gets which
form.

## Hotfix

The flow is versioning.md "Release branches"; by hand until `branch.yml`:

1. **Open the branch** at the released tag, one per component at a time:
   `git switch -c release/v2.4 v2.4.1`, then push. Cut nothing from `main`
   while it's open.
2. PR the fix against the branch.
3. **Release from it** ("Cut a release" step 4) with `level=patch`.
4. **Bring it back**: merge `main` into the branch, open the branch's PR to
   `main` and merge it. `main`'s `version.txt` is never lowered.
5. **Delete the branch** once the release is in `prod` and that PR has
   merged.
6. **Android Play**, while the build code is the plain commit count:
   override `BUILD_CODE` for the upload so it exceeds the production
   `versionCode`, and note the override in the release notes. iOS needs
   nothing.

## Contract versions (Regime 1)

A breaking change to an API path, RPC schema, or file format: versioning.md
"Two regimes" sets the version. Keep the old version serving until consumers
move.

## What version is this build

The standard's string is `<version>+<sha>[.dirty] (<buildCode>)`, labelled by
who built it (versioning.md "Version and build"). A repo with
`scripts/build_info.py` ([template](templates/build_info.py)) has one answer:
`python3 scripts/build_info.py` for a local build (`-debug`), with `--label dev`
or `--tag <tag>` for a pipeline's. Without it, `release_facts.py` prints what
the earlier templates build: `version.txt`, the short HEAD SHA (`.dirty` if the
tree has uncommitted changes) and `git rev-list --count HEAD`, with no label. A
shallow clone undercounts the count; fetch the full history first.
