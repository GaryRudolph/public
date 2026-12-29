# Monorepo runbook

One day this repo's shape asks something of you: the day CI is too slow. Until
then, one repo and one CI run is the design. The rule behind it is in the
personal standards, solo.md "Repos: monorepo by default".

## Where things live

Each top-level folder is a component that ships (`api/`, `web/`, `site/`,
`apple/`, `android/`, `cli/`), several of a kind nested one level down.
`shared/` (`internal/` in Go) is code they share, in the lowest folder that
holds everything using it. The names are in the personal standards,
architecture.md "Repo Layout". Open-source code does not live here: it is a
repo of its own, and this repo depends on its published package.

## The day CI time hurts

The trigger is waiting on CI becoming the slowest part of a typical PR. A
median of ten minutes to green is a fair line; write down yours here when you
change it: `<minutes>`.

1. Take the cheap wins first: cache dependencies, run units as parallel
   jobs, drop duplicate work. Many repos stop here.
2. Add a `changes` job that lists the files the PR touched:
   `git diff --name-only --no-renames <base-sha>...<head-sha>` (checkout with
   `fetch-depth: 0` so the merge base exists). Map path prefixes to units.
3. Keep a shared-inputs list that runs everything: root manifests and
   lockfiles, the root `Makefile`, `triage.yaml`, `.github/`, anything every
   unit reads. A skip-list of paths that provably affect nothing is safer
   than a list of inputs, because a new input then runs everything by default.
4. Make each unit's jobs `needs: changes` with an `if:` on that unit's output.
   When a `shared/` or `internal/` folder or `api/contract/` changes, include
   every unit that depends on it, the clients of the API included. For Node,
   `pnpm --filter "...[origin/main]" test` selects changed packages plus their
   dependents; Turborepo and Nx have the same idea
   (`--filter=...[origin/main]`, `nx affected`). In other languages, keep the
   path-to-unit map by hand until it is wrong twice, then adopt a build tool
   with a dependency graph (Nx, Turborepo or Bazel).
5. Add one aggregator job, `ci`, and make it the only required check. Its
   `needs` lists `changes` and every unit job: a failed `changes` skips the
   units, and a skip counts as fine otherwise. Give it
   `if: always()` and have it fail when any `needs.*.result` is `failure` or
   `cancelled`; passed and skipped are fine. Without `always()`, a failed
   job skips `ci`, and GitHub counts a skipped required check as passing. A
   workflow-level `paths:` filter leaves a required check that never reports, and a matrix
   skipped by `if:` reports under its unexpanded name.
6. Run the full suite on pushes to `main` and in merge groups. That is the
   net for a dependency the map missed.

## An unplanned carve-out

If code already here turns out to be worth publishing, `git subtree split
--prefix=<dir> -b split/<name>` carries it, with its history, into a repo of
its own. Scan the history for internal names and secrets before the first
push, then replace `<dir>` with a dependency on its first release.
