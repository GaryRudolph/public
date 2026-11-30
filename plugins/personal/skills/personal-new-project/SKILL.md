---
name: personal-new-project
description: >-
  Start a new project, repo, package, or service to the personal standards: choose a boring
  stack, look up the current latest stable version of every language,
  runtime, framework, SDK, build tool, and library from its registry (never
  from training data), check end-of-life dates, record the version baseline,
  and lay the project out per the architecture, testing, documentation,
  Makefile, and git standards, then apply the per-repo agent baseline
  (personal-repo-baseline). Use when asked to "start a new project",
  "scaffold", "bootstrap", "set up a new repo/service/package", or "create
  a new app". Not for upgrading an existing repo.
---

# personal-new-project

Run this before pinning anything. Model training data is routinely 6 to 24
months behind, so every version comes from a registry lookup made during
this session.

The canonical rules are in
[`../personal-standards/standards/architecture.md`](../personal-standards/standards/architecture.md)
under "Starting New Projects". This skill is the procedure for applying them.

## 1. Confirm it's new

Check the target directory: `git log --oneline -1`, and whether manifests
already exist (`package.json`, `pyproject.toml`, `go.mod`, `Cargo.toml`,
`Gemfile`, `build.gradle*`, `Package.swift`). If the project already has
history or pinned dependencies, stop. Existing repos follow their own
upgrade cadence (`standards/versioning.md`); say so and ask how to proceed.

## 2. Settle the stack

Prefer boring, proven *stacks* (React, Django, FastAPI, Spring, Rails, Go's
standard library, Postgres). "Boring" is about the choice, not the version.
If the request doesn't name the stack, propose one with a sentence of
reasoning each, and wait for the Owner to confirm: a choice dialog where the
harness has one (Claude Code's `AskUserQuestion`), `Use this stack
(Recommended)` plus an alternative where one is close, with Other for their
own pick.

Then list every component that will get pinned: language and runtime,
framework, test framework, linter and formatter, build tool, key libraries,
container base image, and CI actions.

## 3. Look up current versions

```bash
python3 scripts/latest_versions.py \
    eol:python pypi:fastapi pypi:pydantic pypi:pytest pypi:ruff \
    eol:nodejs npm:react npm:vite npm:typescript \
    go:github.com/gin-gonic/gin crates:serde gem:rails \
    maven:org.springframework.boot:spring-boot github:astral-sh/uv brew:node
```

| Spec | Registry |
| --- | --- |
| `npm:<pkg>` | npm `latest` dist-tag |
| `pypi:<pkg>` | PyPI current release |
| `go:<module>` | Go module proxy `@latest` |
| `crates:<crate>` | crates.io `max_stable_version` |
| `gem:<gem>` | RubyGems latest |
| `maven:<group>:<artifact>` | Highest non-pre-release version in `maven-metadata.xml` |
| `github:<owner>/<repo>` | Latest GitHub release (excludes pre-releases) |
| `brew:<formula>` | Homebrew stable |
| `eol:<product>` | endoflife.date: recent release cycles, LTS flag, and EOL dates |

The script reports what each registry says and the URL it asked. It makes
no recommendation. For anything it can't cover, or when it prints
`error:`, use WebSearch and the vendor's release notes. Never fill the gap
from memory.

## 4. Choose and justify each pin

Using those facts:

- Pin the latest **stable** release, never a pre-release, beta, RC, or
  nightly, unless there's a documented reason (a required feature,
  framework lifecycle, ecosystem maturity). Write the reason down.
- For runtimes and frameworks, avoid a release cycle within about six
  months of its EOL date. Prefer the current LTS where the product has one.
- Check that the picks are compatible with each other (framework versus
  runtime, plugin versus build tool). Where a registry lists several
  flavors (for example `-jre` and `-android`), pick the one that fits the
  target.

Present the table of component, version, source, and any reason for
deviating, and wait for approval before scaffolding (a dialog: `Approve`,
or `Change` followed by a text question for what to change).

## 5. Scaffold to the standards

Load only what the stack needs from `../personal-standards/standards/`:

- `architecture.md` plus `<language>/architecture.md`: layering, constructor
  injection with a single composition root, error handling; for an HTTP
  service or a deployed static site, the health document and its paths,
  with dependency checks for a service, and a `verify-deploy` step in the
  deploy workflow (architecture.md "Health")
- `code-style.md` plus `<language>/code-style.md`: linter and formatter
  config at the pinned versions
- `testing.md` plus `<language>/testing.md`: test layout and the first test
- `documentation.md`: `README.md` with a "Requirements" section listing the
  version baseline; specs go in `specs/`
- `versioning.md`: `version.txt`, `CHANGELOG.md` with `.changelog/`
  fragments from the first commit, and the Release and Changelog
  workflows (the `personal-release` skill's "Set up versioning in a repo"
  and "Changelog fragments" sections)
- `makefile.md`: a self-documenting `Makefile` with the standard target
  vocabulary (the `personal-makefile` skill can audit it afterwards), and
  the `triage.yaml` its `doctor` runs, listing every tool `make ci` needs
  (step 6 wires in the versions)
- `git.md`: `.gitignore` essentials, including `.scratch/` and `.triage/`
- `secrets/README.md`, only if the project needs secrets

## 6. Record the baseline

Pin versions where the ecosystem expects them (`package.json`,
`pyproject.toml`, `go.mod`, `Cargo.toml`, `Gemfile`, `.tool-versions`,
the `Dockerfile` base image, CI workflow versions) and repeat the list in
the README's "Requirements" section, so future upgrades have a clear
starting point.

For each runtime, decide the floor and the pin separately
(`../personal-standards/standards/architecture.md` "Toolchain Floor and
Pin"). A library or anything else with consumers gets both: the floor
where the ecosystem enforces it (`engines`, `go.mod`, `requires-python`,
`rust-version`), the pin in the version manager's file (`.nvmrc`,
`.go-version`, `.python-version`, `rust-toolchain.toml`). A new project
starts the pin on the latest stable; the floor is the oldest version
still supported (not within ~6 months of EOL) that the code actually
runs on, and CI tests it in one cell. Wire both into `triage.yaml` as
`version:` (floor) and `recommended_from:` (pin file). A service with no
consumers can use the pin as the floor.

Don't copy a stack snapshot from an older sibling project. Re-run step 3
for every new repo.

## 7. Apply the repo baseline

Finish with the
[`personal-repo-baseline`](../personal-repo-baseline/SKILL.md) skill. It
writes `.claude/settings.json` with the agent attribution the plugin can't
carry, which belongs in the first commit. Its GitHub merge settings wait
until the repo exists on GitHub; it asks before changing them.

Follow the core working agreements throughout: pause after each step,
and commit per `core.md`. A brand-new repo starts on `main`, so commits
wait until the Owner asks; a task branch can follow once `main` has its first
commit.
