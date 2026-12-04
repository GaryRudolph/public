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
[`../personal-standards/standards/versioning.md`](../personal-standards/standards/versioning.md);
core.md "Versioning" has the summary. Setting up versioning in a repo, or
moving its changelog to fragments: read [setup.md](setup.md).

## Start with the facts

```bash
python3 scripts/release_facts.py            # add --next patch|minor|major to preview
```

It reports the branch, whether the tree is clean or the clone is shallow,
the build code, the last v-tag and the commits since it, every version field
and whether it matches `version.txt`, pre-release suffixes, the CHANGELOG's
Unreleased entries, release tooling and checkout depth, the platform surfaces
the repo appears to ship, and `/api/vN` contract paths. It makes no
recommendation. Decide from these facts.

## Cut a release

1. **Preconditions.** On `main`, or a release line branch (`release/vX` or
   `release/vX.Y`) for a hotfix. Clean tree,
   CI green on HEAD, not already tagged, every version field matching
   `version.txt`. Stop and report anything that isn't met.
2. **Propose the level.** Read the commits and the Unreleased entries since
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
     `--ref release/vX` or `--ref release/vX.Y` for a hotfix), then watch it.
   - Locally on a line branch, pass `--line vX` or `--line vX.Y` to
     `bump_version.py` so the bump can't leave the line.
   - Otherwise, locally: `python3 scripts/bump_version.py <level>`, review
     the diff, commit `release vX.Y.Z`, `git tag -a vX.Y.Z -m vX.Y.Z`, and
     push the branch and the tag. Pushing is outward-facing, so confirm first
     (`Push` or `Not yet`).
5. **After.** The tag push starts the per-platform publish jobs. Check they
   ran. From then on, dev builds read `X.Y.Z+<sha>`.

Never tag with a suffix (`-rc.1`, `-beta`) or put `+sha` into a published
version field (`package.json`, `pyproject.toml`, `Info.plist`, the Play
`versionName`). versioning.md "Per-platform surfaces" says which field gets
which form.

## Hotfix

The flow is versioning.md "Hotfix flow"; the skill's part:

1. **Pick the line.** `release/vX.Y` (for example `release/v2.4`) when
   users are pinned to `X.Y`; `release/vX` (for example `release/v2`) when
   `main` has moved to the next major and the old major still gets fixes or
   backported features. `git switch -c release/v2.4 v2.4.1` (or
   `release/v2`), then push. Reuse the branch if it already exists.
2. PR the fix against the line branch, labelled `backport main`. Once it's
   merged, get the same fix onto `main` (the backport workflow, or a
   cherry-pick PR).
3. Release from the line branch ("Cut a release" step 4, with `--ref` or
   `--line`): `level=patch`, or `level=minor` on a `release/vX` line. The
   hotfix tag doesn't need to be on `main`.
4. **Android Play:** override `BUILD_CODE` for the upload
   (versioning.md "Android Play caveat for hotfixes"), and note the override
   in the release notes. iOS needs nothing.

## Contract versions (Regime 1)

A breaking change to an API path, RPC schema, or file format: versioning.md
"Regime 1: Integer-major (contracts)" sets the version. Keep the old version
serving until consumers move.

## What version is this build

`<release>+<sha>[.dirty] (<buildCode>)`: `version.txt`, the short HEAD SHA
(`.dirty` if the tree has uncommitted changes), and
`git rev-list --count HEAD`. `release_facts.py` prints it. A shallow clone
undercounts the build code; fetch the full history first.
