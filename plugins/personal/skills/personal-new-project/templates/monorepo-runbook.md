# Monorepo runbook

Two days this repo's shape asks something of you: the day CI is too slow, and
the day a package goes public. Until then, one repo and one CI run is the
design. The rule behind it is in the personal standards, solo.md "Repos:
monorepo by default".

## Where things live

`services/` and `apps/` are what ships. `packages/` is internal code shared
between them. `oss/` is for packages that may go public one day, and they
stay import-clean: an `oss/` package depends only on other `oss/` packages
and published third-party ones, so `make check-oss` can build and test each
one alone. Product code may use `oss/`; `oss/` never uses product code.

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
   When `packages/` or `oss/` changes, include every unit that depends on
   it. For Node, `pnpm --filter "...[origin/main]" test` selects changed
   packages plus their dependents; Turborepo and Nx have the same idea
   (`--filter=...[origin/main]`, `nx affected`). In other languages, keep the
   path-to-unit map by hand until it is wrong twice, then adopt a build tool
   with a dependency graph (Nx, Turborepo or Bazel).
5. Add one aggregator job, `ci`, and make it the only required check. Give it
   `if: always()` and have it fail when any `needs.*.result` is `failure` or
   `cancelled`; passed and skipped are fine. Without `always()`, a failed
   job skips `ci`, and GitHub counts a skipped required check as passing. A
   workflow-level `paths:` filter leaves a required check that never reports, and a matrix
   skipped by `if:` reports under its unexpanded name.
6. Run the full suite on pushes to `main` and in merge groups. That is the
   net for a dependency the map missed.

## The day a package goes public

Before anything moves, in `oss/<pkg>`:

- `make check-oss` passes.
- The Owner has chosen the license, and `LICENSE` and the manifest say so.
- No internal names (hostnames, project ids, ticket ids, internal package
  names) or secrets anywhere in the tree. The history is the risk: a split
  publishes every commit that touched the package, messages included. Scan
  both before the first push, and decide whether the history ships or starts
  fresh from a squashed first commit.
- The public name is free on the registry and on GitHub.

Then pick by who owns the code afterwards.

**The public repo becomes the home** (the usual case, and the simpler one):
split the history out, push it, and make the monorepo consume the released
package.

```fish
git subtree split --prefix=oss/<pkg> -b split/<pkg>
git push git@github.com:<owner>/<pkg>.git split/<pkg>:main
```

Then add the public repo's own CI and release setup (versioning.md), publish
a first release, replace `oss/<pkg>` in the monorepo with a dependency on
that release, and delete the directory. If the audit found messages to
scrub, rewrite them with `git filter-repo` on a throwaway clone before
pushing; `subtree split` carries them as they are.

**The monorepo stays the source of truth** and the public repo is a mirror:
use Copybara. A `copy.bara.sky` takes `oss/<pkg>` from this repo, moves it to
the destination's root, applies any scrubbing transformations, and runs from
CI on merges to `main`. It costs more to keep running, and outside pull
requests need a reverse workflow to come back in. Choose it only when the
package has to keep moving in lockstep with the product.

Either way, from that day the package is a narrowly targeted OSS library, one
of the standards' exceptions that gets its own repo.
