# Makefile Align — Reference

Canonical vocabulary: `../personal-standards/standards/makefile.md`.

Contents:

- repos.mk contract
- Workspace doctor modes
- Workspace gh-runs fan-out
- Help awk pattern
- Confirm macro
- Per-stack recipe expectations (Go, pnpm / Node, Terraform, Xcode / Swift)
- Rename guidance
- Known defects
- Makefile.md outline
- Allowlist .gitignore (workspace)
- Submodule init fragment
- External practices
- Template customization
- Files in this skill

## repos.mk contract

Include from the workspace root Makefile with `include repos.mk`.

| Variable | Purpose |
|----------|---------|
| `REPOS` | All repo directory names (as cloned) |
| `REPO_URL.<dir>` | Expected `origin` URL for roster checks and clone |
| `REPO_BRANCH.<dir>` | Default branch for `git clone --branch` |
| `REPOS_MAKE_INIT` | Repos whose `make init` the workspace invokes |
| `REPOS_BUILD_ORDER` | Strict dependency order for `make build` |
| `REPOS_MAKE_CI` | Repos in `make ci` / `make pre-commit` pass-through |
| `REPOS_MAKE_CLEAN` | Repos that define `make clean` |
| `REPOS_FOLLOW_ONLY` | Generated mirrors; skip push; tag in roster |
| `REPOS_GH` | Repos with Actions workflows; typically `$(filter-out $(REPOS_FOLLOW_ONLY),$(REPOS))` |

Variable names use dots and hyphens in the suffix (`REPO_URL.example-api`) — GNU Make
permits this.

Internal helper at parse time:

```make
_REPO_SPECS := $(foreach r,$(REPOS),$r:$(REPO_URL.$r):$(REPO_BRANCH.$r))
```

Parse in bash: `dir="${spec%%:*}"`, `rest="${spec#*:}"`, `url="${rest%:*}"`,
`branch="${rest##*:}"`.

## Workspace doctor modes

**Preferred:** workspace root has `triage.yaml` with `delegate:`
entries. `make doctor` runs `triage --profile $(MODE)` once from the workspace root,
with `--strict` when `STRICT=1`.

**Fallback:** no root `triage.yaml`. Loop `$(MAKE) -C <r> doctor MODE=$(MODE) STRICT=$(STRICT)` for
each repo in `REPOS_MAKE_CI`.

## Workspace gh-runs fan-out

Canon pattern:

- Iterate `REPOS_GH`, not raw `REPOS`
- `$(MAKE) --no-print-directory -C "$$r" gh-runs-<verb> GH_LIMIT=$(GH_LIMIT) || true`
- One repo's failure must not abort the sweep

## Help awk pattern

Workspace and leaf templates use:

```make
help: ## Show this help
	@awk 'BEGIN {FS = ":.*##"} /^[a-zA-Z0-9_.-]+:.*?##/ {printf "  \033[36m%-16s\033[0m %s\n", $$1, $$2} /^##@/ {printf "\n\033[1m%s\033[0m\n", substr($$0,5)}' $(MAKEFILE_LIST)
```

Adjust column width (`%-16s`) per repo if needed.

## Confirm macro

```make
confirm = @if [ -z "$($(1))" ]; then \
  printf 'Refusing to run "make %s": %s\nThis pushes to a remote. Re-run with %s=1.\n' "$@" "$(2)" "$(1)"; \
  exit 1; \
fi
```

Two-tier prod guard: separate `CONFIRM_APPLY=1` (dev) from
`CONFIRM_APPLY_PROD=1` (prod/org/platform stacks).

## Per-stack recipe expectations

These are **expectations**, not prescriptions — preserve existing recipes when
aligning; only add stubs when a core verb is missing.

Every stack's `lint` fails on drift in anything its `format` rewrites (see
`makefile.md`). Flag a row whose `lint` can pass on unformatted code.

### Go (example-api, triage)

| Target | Typical recipe |
|--------|----------------|
| `init` | `go mod download` |
| `build` | `go build ./...` |
| `lint` | `go tool golangci-lint run` + `go mod tidy -diff` |
| `format` | `go tool golangci-lint fmt` + `go mod tidy` |
| `test` | `go test ./...` |
| `ci` | `build lint test` |
| `doctor` | `triage --profile $(MODE)`, plus `--strict` when `STRICT=1` |

- `golangci-lint run` runs `go vet` and the formatters in `.golangci.yml`
  (`gofmt`, `goimports`), reporting drift without rewriting; `fmt` rewrites
  with the same formatters. Config: `../personal-standards/standards/go/code-style.md`.
- `go mod tidy -diff` (Go 1.23+) prints the changes `go mod tidy` would make
  and exits non-zero if there are any.
- `govulncheck` runs as its own blocking PR check and on a schedule
  (`go/security.md`); the standard doesn't fix which target runs it.

### pnpm / Node (example, example-app, example-site)

| Target | Typical recipe |
|--------|----------------|
| `init` | `pnpm install --frozen-lockfile` |
| `build` | package-specific build |
| `lint` | biome / eslint static check |
| `format` | biome format or documented no-op |
| `typecheck` | tsc / astro check (domain target, not core) |
| `ci` | repo-specific gate chain |
| `doctor` | `triage --profile $(MODE)`, plus `--strict` when `STRICT=1` |

Doesn't meet the drift rule: `biome lint` and eslint skip formatting.
`biome check` (no `--write`) or `prettier --check` in `lint` does.

### Terraform (example-infra)

| Target | Typical recipe |
|--------|----------------|
| `init` | `terraform init` per stack (`STACK=` required) |
| `lint` | custom lint + optional tflint |
| `format` | `terraform fmt -recursive` |
| `ci` | `fmt-check lint validate-all` |
| `doctor` | `triage --profile $(MODE)`, plus `--strict` when `STRICT=1` |

Legacy `fmt` / `fmt-check` targets should converge on `format` (writes) and drift
checking inside `lint` — propose per repo, do not auto-rename without confirmation.

### Xcode / Swift (deskhound-mac)

| Target | Typical recipe |
|--------|----------------|
| `init` | `xcodegen generate` |
| `build` | `debug` or `release` xcodebuild chain |
| `test` | xcodebuild test + coverage |
| `lint` | swiftlint |
| `format` | swiftformat |
| `ci` | often absent — propose adding gate matching CI |

Doesn't meet the drift rule: swiftlint doesn't check what swiftformat
rewrites. Add `swiftformat --lint .` to `lint`.

Domain families (`assets-*`, `secrets-*`, `profiles-*`) stay under their own `##@`
sections.

## Rename guidance

There is **no maintained migration map**. For each legacy target:

1. Read the recipe body and CI workflow references.
2. Map to the closest standard verb by **purpose**, not name similarity.
3. Propose in the confirmation step; ask when ambiguous.

Worked examples (illustrations only):

| Legacy | Often maps to | Ask when |
|--------|---------------|----------|
| `fmt` | `format` | Also used as alias target name |
| `check`, `verify` | `ci` or `lint` | Recipe runs tests vs static-only |
| `bump-major`, `bump-minor` | `bump LEVEL=major/minor` | Different versioning scheme |

## Known defects

Audit recipe bodies for these patterns:

### gh-runs-status two-bucket logic

**Defect:** treats every non-`success` conclusion as failure (red ✗), including
`skipped` and `neutral`.

**Detect:** shell branch like `if [ "$$conclusion" = "success" ]; then … else … ✗`
without a `skipped`/`neutral` branch.

**Fix:** three buckets — `success` → ✓, `skipped`/`neutral` → dim ⊘ or `-`, else → ✗.
See `templates/leaf.Makefile` for the canonical recipe (includes age column).

### help regex too narrow

**Defect:** awk uses `[a-zA-Z_-]+` only.

**Fix:** `[a-zA-Z0-9_.-]+`.

### Missing workspace gh-runs resilience

**Defect:** workspace `gh-runs-*` iterates all `REPOS` without `|| true` or uses
`REPOS` instead of `REPOS_GH`.

**Fix:** match `templates/workspace.Makefile`.

## Makefile.md outline

1. Opening paragraph — Makefile is source of truth; `make help` for quick list
2. Target overview — mermaid graph (solid = ordered, dotted = pass-through)
3. Target tables by section
4. Narrative for complex targets (`init`, `doctor`, `ci`, git fan-out, danger guards)
5. `repos.mk` variable reference (workspace only)
6. Worktree / submodule notes if applicable

## Allowlist .gitignore (workspace)

```gitignore
# allowlist: /* ignores root; !/ entries un-ignore tracked workspace files
/*
!/.gitignore
!/README.md
!/Makefile
!/Makefile.md
!/AGENTS.md
!/repos.mk
!/triage.yaml
# … add other tracked root files
```

Child repo directories and worktree siblings stay ignored without listing them.

## Submodule init fragment

Use `templates/workspace-submodules.init.mk` when `.gitmodules` is present. Combines
`git submodule update --init --recursive` with optional per-submodule `make init`.

## External practices

| Practice | When |
|----------|------|
| `checkmake` | Optional lint in CI or pre-commit |
| `make --output-sync=target` | Parallel fan-out with readable interleaved output |
| Env-var guards | Required inputs for deploy/apply targets at recipe boundary |
| Recursion at repo boundaries only | Workspace delegates; leaf owns build graph |

## Template customization

Templates use `{{PLACEHOLDER}}` markers. Replace:

| Placeholder | Example |
|-------------|---------|
| `{{ESTATE_NAME}}` | `example` |
| `{{ESTATE_TITLE}}` | `example-workspace` |
| `{{REPOS}}` | space-separated dir list |
| `{{INIT_SKIP_NOTES}}` | comments for repos skipped in workspace init |
| `{{STACK_INIT_RECIPE}}` | leaf `init` recipe body |
| `{{STACK_CI_RECIPE}}` | leaf `ci` prerequisite chain |

After rendering, remove unfilled placeholders — they must not ship in estate files.

## Files in this skill

| File | Purpose |
|------|---------|
| `SKILL.md` | Workflow |
| `reference.md` | This file: repos.mk, stacks, known defects, rename guidance |
| `templates/` | Customizable skeletons for workspace and leaf Makefiles |
| `scripts/audit.sh` | Read-only target inventory and layout detection (JSON stdout; facts only, no verdicts) |
