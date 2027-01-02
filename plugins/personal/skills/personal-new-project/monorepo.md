# Monorepo scaffold

Loaded from `SKILL.md` step 5 when the new thing is a product (the default,
solo.md "Repos: monorepo by default"), or the public half of an open core,
which uses the same folders. A narrow OSS library, the other exception that
holds code, gets the single-package layout instead: one manifest at the root,
no component folders. New OSS is a repo of its own either way, and the
product repo declares a dependency on its published package once a first
release exists (until then it pins a git reference to it).

Create only the directories the product has today. An empty `web/` or
`shared/` is scaffolding for a future nobody asked for.

## Layout

The folder names, nesting, `shared/`, ops and the open-core split are
architecture.md "Repo Layout"; versions and tags are versioning.md
"Components". A product with an API, a web app and ops planned:

```
<product>/
  api/<name>/          services, one per folder
  api/contract/        the API's definition
  web/<name>/          web apps
  web/shared/<lib>/    code the web apps share
  site/                the marketing site
  specs/               specs and handoffs (documentation.md)
  runbooks/monorepo.md from templates/monorepo-runbook.md
  Makefile  triage.yaml  AGENTS.md  README.md
```

Each unit (a component, or each nested one) carries its own manifest, its own
`Makefile` with the standard vocabulary (makefile.md leaf repo), its own tests
and its own README. One that ships also has its own `version.txt`,
`CHANGELOG.md` and `.changelog/`, except that a repo with one shipping unit
keeps them at the root (its one component is `.`). The root `Makefile`
follows the leaf contract in full, `help`, `init` and `doctor` included
(`doctor` runs the one root `triage.yaml`, which names every toolchain). Its
`build`, `lint`, `format`, `test`, `ci` and `clean` loop over a `UNITS` list of
the units that exist, calling each unit's own target. This is not makefile.md's
"workspace repo", which orchestrates several git repos; here there is one repo.

## Workspace per language

The unit manifests are the language's own; the root file only lists members.
Floor goes in each unit's manifest and the pin in one file at the root
(architecture.md "Toolchain Floor and Pin"). Look up and pin versions as in
`SKILL.md` steps 3 and 4; this file names no versions.

| Language | Root file | Members |
| --- | --- | --- |
| Node / TypeScript | `pnpm-workspace.yaml` | per stack folder: `web/pnpm-workspace.yaml` with globs `*` and `shared/*`; at the root, listing members, when packages are shared across components |
| Python | root `pyproject.toml` with `[tool.uv.workspace]`, one `uv.lock` | `members` list |
| Go | none: one `go.mod` per top-level component (`api/go.mod`), or one at the root when components share Go code or a public repo releases as one | packages under it, shared code in `internal/` |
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
