# Monorepo scaffold

Loaded from `SKILL.md` step 5 when the new thing is a product (the default,
solo.md "Repos: monorepo by default"). A repo that is one of the three
exceptions gets the single-package layout instead: no `services/`, `apps/`
or `packages/` split, one manifest at the root.

Create only the directories the product has today. An empty `apps/` or
`oss/` is scaffolding for a future nobody asked for.

## Layout

```
<product>/
  services/<name>/     deployables, one per service
  apps/<name>/         clients: web, iOS, Android
  packages/<name>/     internal libraries shared by the above
  oss/<name>/          packages that may go public (import-clean)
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
several git repos; here there is one repo. `ci` gains `check-oss` when
`oss/` gets its first package, not before (see Import-clean).

## Workspace per language

The unit manifests are the language's own; the root file only lists members.
Floor goes in each unit's manifest and the pin in one file at the root
(architecture.md "Toolchain Floor and Pin"). Look up and pin versions as in
`SKILL.md` steps 3 and 4; this file names no versions.

| Language | Root file | Members | What `oss/` must not do |
| --- | --- | --- | --- |
| Node / TypeScript | `pnpm-workspace.yaml` | globs for `services/*`, `apps/*`, `packages/*`, `oss/*` | list a `workspace:` dependency on a package outside `oss/` |
| Python | root `pyproject.toml` with `[tool.uv.workspace]`, one `uv.lock` | `members` list | name a workspace member outside `oss/` in `[tool.uv.sources]` |
| Go | committed `go.work` | one `go.mod` per module, `use` each | `require` or `replace` a sibling module outside `oss/` |
| Rust | root `Cargo.toml` with `[workspace]`, one `Cargo.lock` | `members` list | have a `path =` dependency that leaves `oss/` |
| Kotlin | `settings.gradle.kts`, version catalog in `gradle/libs.versions.toml` | `include(...)` each project | depend on a `project(":...")` outside `oss/` |
| Swift | one `Package.swift` per package; the app project references them | local packages | have a `.package(path:)` that leaves `oss/` |

A product in several languages keeps each language's workspace inside its
own subtrees. Only the root `Makefile` crosses between them.

## Import-clean

Dependencies run one way: product code may depend on `oss/`, never the
reverse. An `oss/` package may depend on other `oss/` packages and on
published third-party packages, nothing else. It also carries its own
`README.md`, `LICENSE` (the Owner picks it when the package goes public;
scaffold a placeholder note, not a license) and a manifest whose name could
be published. No hostnames, project ids, internal package names or ticket
ids in its code, comments, tests or fixtures.

It is also standalone: it does not inherit from the workspace root, so no
`workspace = true` fields in Rust, no pnpm `catalog:` versions, no shared
Gradle settings or version catalog. It carries its own lockfile (and its own
`settings.gradle.kts` for Kotlin), which makes the copy below build against
the pins it will publish with. Members outside `oss/` may inherit freely.

The check is the definition: the package builds and tests alone. Add this
to the root `Makefile` with the first `oss/` package, and add it to `ci`:

```make
check-oss: ## Prove each oss/ package builds and tests on its own
	@for p in oss/*/; do \
	  [ -d "$$p" ] || continue; \
	  d=$$(mktemp -d) || exit 1; cp -R "$$p". "$$d"; \
	  $(MAKE) -C "$$d" build test; rc=$$?; rm -rf "$$d"; \
	  [ $$rc -eq 0 ] || exit $$rc; \
	done
```

It catches the dependency a manifest hides (a relative import, a path
dependency, a workspace link) because the copy has no neighbors. It does not
catch internal names; the runbook's pre-publish audit does.

## Runbook

Copy `templates/monorepo-runbook.md` to `runbooks/monorepo.md`, link it from
the new repo's `README.md`, and add this row to its `AGENTS.md` docs map
(`personal-repo-baseline` writes the map): "Change the layout, the `oss/`
rules or CI scoping | `runbooks/monorepo.md`". Don't pre-build what the
runbook describes: no path-scoped CI, no Copybara config, no split script.
Those wait for their trigger.
