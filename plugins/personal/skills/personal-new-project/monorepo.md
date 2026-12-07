# Monorepo scaffold

Loaded from `SKILL.md` step 5 when the new thing is a product (the default,
solo.md "Repos: monorepo by default"). A repo that is one of the three
exceptions gets the single-package layout instead: no `services/`, `apps/`
or `packages/` split, one manifest at the root. New OSS is one of those
exceptions: a library, or the public half of open core, is scaffolded as a
repo of its own with this single-package layout, and the product repo
declares a dependency on its published package once a first release exists
(until then it pins a git reference to the library).

Create only the directories the product has today. An empty `apps/` or
`packages/` is scaffolding for a future nobody asked for.

## Layout

```
<product>/
  services/<name>/     deployables, one per service
  apps/<name>/         clients: web, iOS, Android
  packages/<name>/     internal libraries shared by the above
  specs/               specs and handoffs (documentation.md)
  runbooks/monorepo.md from templates/monorepo-runbook.md
  Makefile  triage.yaml  version.txt  AGENTS.md  README.md
```

Each unit carries its own manifest, its own `Makefile` with the standard
vocabulary (makefile.md leaf repo), its own tests and its own README. The
root `Makefile` follows the leaf contract in full, `help`, `init` and
`doctor` included (`doctor` runs the one root `triage.yaml`, which names
every toolchain). Its `build`, `lint`, `format`, `test`, `ci` and `clean`
loop over a `UNITS` list of the units that exist, calling each unit's own
target. This is not makefile.md's "workspace repo", which orchestrates
several git repos; here there is one repo.

## Workspace per language

The unit manifests are the language's own; the root file only lists members.
Floor goes in each unit's manifest and the pin in one file at the root
(architecture.md "Toolchain Floor and Pin"). Look up and pin versions as in
`SKILL.md` steps 3 and 4; this file names no versions.

| Language | Root file | Members |
| --- | --- | --- |
| Node / TypeScript | `pnpm-workspace.yaml` | globs for `services/*`, `apps/*`, `packages/*` |
| Python | root `pyproject.toml` with `[tool.uv.workspace]`, one `uv.lock` | `members` list |
| Go | committed `go.work` | one `go.mod` per module, `use` each |
| Rust | root `Cargo.toml` with `[workspace]` and `resolver = "3"` (a virtual workspace gets no resolver from its members' edition), one `Cargo.lock` | `members` list |
| Kotlin | `settings.gradle.kts`, version catalog in `gradle/libs.versions.toml` | `include(...)` each project |
| Swift | one `Package.swift` per package; the app project references them | local packages |

A product in several languages keeps each language's workspace inside its
own subtrees. Only the root `Makefile` crosses between them.

## Runbook

Copy `templates/monorepo-runbook.md` to `runbooks/monorepo.md`, link it from
the new repo's `README.md`, and add this row to its `AGENTS.md` docs map
(`personal-repo-baseline` writes the map): "Change the layout or CI scoping |
`runbooks/monorepo.md`". Don't pre-build what the runbook describes: no
path-scoped CI, no split script. Those wait for their trigger.
