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
moving its changelog to fragments: read [setup.md](setup.md), and first
[migrate.md](migrate.md) in a repo that ships already. How the release
scripts read state, what they refuse and what they print:
[design.md](design.md).

**An agent cuts, or promotes past `test`, only on the Owner's word.** The word
can be given in advance, in a plan or in chat, naming the component and the
stage.

## What runs today

The standard is ahead of the tooling. In `templates/` now, for one component or
several: `cut.yml` with `cut.py` (a candidate, a release or a raise of the
working version, on `main` or a release branch), `build.yml`, `dev.yml`,
`release.yml` with `release.py` (a tag built once and attached to its Release),
`promote.yml` with `promote.py` and `deploy.py` (that build moved stage by
stage), `branch.yml` with `branch.py` (a release branch opened and closed),
`build_info.py` and the changelog check. Still waiting:

| Flow | Waits for | Today |
| --- | --- | --- |
| Dev builds per changed component | `dev.yml` reading a path map | `dev.yml` works in a repo with one component |

`templates/bump_version.py` is the earlier flow, there until it is removed:
don't copy it into a repo.

**A repo with no `scripts/cut.py`** releases with what it has, from `main` or a
`release/vX.Y` branch, with a clean tree, CI green on HEAD, no tag for HEAD yet
and every version field matching `version.txt`. There `version.txt` holds the
last released version, so don't move it by hand. Propose the level as "Cut a
release" step 1 does, then, on the Owner's word (above):

- **It has a Release workflow:** `gh workflow run release.yml -f level=<level>`
  (`--ref release/vX.Y` on a release branch), then watch it
- **It doesn't:** `python3 scripts/bump_version.py <level>` (`--line vX.Y` on a
  release branch), review the diff, commit `release vX.Y.Z`,
  `git tag -a vX.Y.Z -m vX.Y.Z`, and confirm again before pushing the branch and
  the tag

Moving it to `cut.py` is [setup.md](setup.md).

## Cut, promote and branch

The standard's three dispatches (versioning.md "Cut", "Promote", "Release
branches"). Each is a dry run by default: dispatch it, show the Owner the run
summary, then run the command it ends with, which carries `-f dry_run=false`.

- **Cut**: "Cut a release" below
- **Promote**, where the repo has the workflow:
  `gh workflow run promote.yml -f tag=v0.2.1-rc.1 -f stage=beta`. `tag=latest`
  is the default. Rolling back is promoting an earlier release. Past `test`,
  run it for real only on the Owner's word (above)
- **Branch**, where the repo has the workflow: "Hotfix" below

**Several components** (versioning.md "Components"; `.github/release.json`
lists them): name the one on `cut.yml` and `branch.yml` with `-f
component=api` (`--component api` on a laptop), and a promotion's in its tag,
`-f tag=api/v0.2.1-rc.1` or `tag=api/latest`. To cut several at once, on `main`
only: `-f components="api:minor web/app:patch"`.

## Start with the facts

```bash
python3 scripts/release_facts.py            # add --next patch|minor|major to preview
```

It reports the branch, whether the tree is clean or the clone is shallow, the
tags by version, and for each component the local build string, the last
published release, the newest release tag and candidate, a release in flight, an
open release branch, what each stage holds and the commits since the last
published release. Then every version field and whether it matches the root
`version.txt`, pre-release suffixes, the CHANGELOG's Unreleased entries, release
tooling and checkout depth, the platform surfaces the repo appears to ship, and
`/api/vN` contract paths. It only reads, and what it says it didn't check, it
didn't: don't fill it in. It makes no recommendation. Decide from these facts.
With `cut.py`, `version.txt` is the version `main` is working toward, so leave
`--next` off: the cut's dry run names the next version.

## Cut a release

1. **Propose the type and the level.** `rc` when something should try it first,
   `release` for the real one, `bump` only to raise the working version. Read
   the commits and the pending entries since the last release:
   - `major`: a breaking change to the public API, CLI, or schema
   - `minor`: a backward-compatible feature
   - `patch`: bug fixes only

   On `0.x`, a breaking change may be a minor, but call it out in the
   changelog. Give the Owner the type, the level and a sentence of evidence.
   **The Owner picks both**, in a choice dialog where the harness has one
   (Claude Code's `AskUserQuestion`): `rc`, `release` or `bump`, and `patch`,
   `minor` or `major`, the proposed one first and marked `(Recommended)`.
2. **Check the changelog.** `python3 scripts/changelog.py preview` should
   describe what ships. Offer to fill gaps from the commits, but don't invent
   entries.
3. **Dry run.** One release is in flight at a time: once one is cut, nothing
   else is until it is in `prod` or withdrawn, and the dry run says so.
   `gh workflow run cut.yml -f type=<type> -f level=<level>`, or
   with no workflow `python3 scripts/cut.py --type <type> --level <level>
   --dry-run`. A refusal says what to fix, with a prompt where an agent can.
4. **Cut.** On the Owner's word, run the command the dry run ends with. With
   none given in advance, ask: a dialog naming the exact command and the tag
   the dry run shows, `vX.Y.Z-rc.N` or `vX.Y.Z`: `Cut <tag>` or `Not yet`.
5. **After.** The tag push starts the build; check it ran. On GitHub a tag's
   cut also leaves a draft Release.
   - With `release.yml` and `promote.yml`: the build is attached to that draft
     and goes to `test` by itself. Promote it on from there
     (`gh workflow run promote.yml -f tag=vX.Y.Z -f stage=prod`, a dry run,
     then, on the Owner's word, the command it ends with).
   - Without them: the repo's own jobs build and publish. Publish a release's
     draft once the version has shipped, on the Owner's word:
     `gh release edit vX.Y.Z --draft=false --latest` (`--latest=false` for a
     hotfix older than a published release). Until then the next cut doesn't
     count it as the last published release.

Never put `+sha` into a published version field (`package.json`,
`pyproject.toml`, `Info.plist`, the Play `versionName`).
versioning-platforms.md "Per-platform surfaces" says which field gets which
form.

## Hotfix

The flow is versioning.md "Release branches". Each dispatch is a dry run
first, and a refusal says what is missing, with a prompt where an agent can
fix it. On a laptop, `scripts/branch.py` and `scripts/cut.py` take the same
values as flags.

While the branch is open nothing is cut from `main`, and only its tags are
promoted, or a release back to a stage it has been in.

1. **Open** at the released tag: `gh workflow run branch.yml -f action=open -f
   tag=v0.2.1` (`latest`, the default, is the newest published release). A
   release of a candidate `main` has moved past skips this: its cut opens the
   branch.
2. **PR the fix into the branch.**
3. **Cut on it**, on the Owner's word: `gh workflow run cut.yml -f type=release
   -f at=release/v0.2`. For a release that isn't published yet, as after a
   store's rejection, `-f level=build` keeps the version, as `v0.2.1+2`. For
   the candidate case, `-f at=v0.2.1-rc.2`.
4. **Promote** it to `prod`, on the Owner's word.
5. **Bring it back**: merge `main` into the branch, open the branch's PR to
   `main`, label it `no-changelog` (the release already folded the fragment)
   and merge it. Leave `version.txt` above the release.
6. **Close**: `gh workflow run branch.yml -f action=close`. It merges that PR
   itself when it is up to date and green.

**By hand**, in a repo with no `scripts/cut.py`: `git switch -c release/v2.4
v2.4.1` and push, one branch at a time, and cut nothing from `main` while it is
open. PR the fix into it, release from it as the next patch on the Owner's word
(`release.yml` with `--ref release/vX.Y`, or `bump_version.py patch --line
vX.Y`), bring it back as in step 5, and delete it once the release is in `prod`
and that PR has merged.

**Android Play**: never override the build code. The Play upload goes straight
to production when the internal track holds a higher code; the first Android
app checks it live. iOS needs nothing.

## Contract versions (Regime 1)

A breaking change to an API path, RPC schema, or file format: versioning.md
"Two regimes" sets the version. Keep the old version serving until consumers
move.

## What version is this build

The standard's string is `<version>+<sha>[.dirty] (<buildCode>)`, labelled by
who built it (versioning.md "Version and build"). A repo with
`scripts/build_info.py` ([template](templates/build_info.py)) has one answer:
`python3 scripts/build_info.py` for a local build (`-debug`), with `--label dev`
or `--tag <tag>` for a pipeline's. `release_facts.py` prints the `-debug` one
in any repo with a `version.txt`, and in a repo without `build_info.py` also
what the earlier templates build: `version.txt`, the short HEAD SHA (`.dirty` if
the tree has uncommitted changes) and `git rev-list --count HEAD`, with no
label. A shallow clone undercounts that count, and `build_info.py` refuses it;
fetch the full history first.
