---
name: personal-new-project
description: >-
  Starts a new project, repo, package or service on a boring stack at the
  latest stable versions looked up from registries, laid out to the
  personal standards, then applies the repo baseline. Use for "start a new
  project", "scaffold", "bootstrap", "set up a new repo/service/package",
  "create a new app"; not for upgrades.
disable-model-invocation: true
---

# personal-new-project

Run this before pinning anything. Every pinned version comes from a registry
lookup this session.

The rules are in
[`../personal-standards/standards/architecture.md`](../personal-standards/standards/architecture.md)
"Starting New Projects" and "Toolchain Floor and Pin" (read those two
sections, not the whole file). This skill is the procedure for applying them.

## 1. Confirm it's new

Check the target directory: `git log --oneline -1`, and whether manifests
already exist (`package.json`, `pyproject.toml`, `go.mod`, `Cargo.toml`,
`Gemfile`, `build.gradle*`, `Package.swift`). If the project already has
history or pinned dependencies, stop. Existing repos follow their own
upgrade cadence (`standards/versioning.md`); say so and ask how to proceed.

## 2. Settle the repo shape and the stack

A product is one monorepo (solo.md "Repos: monorepo by
default"). If the request is a new service, app or package of a
product that already has a repo (and isn't OSS), stop: it is a new unit in that
repo, not a new repo. Scaffold a repo of its own only for the three exceptions (the
public half of open core, a narrowly targeted OSS library, the
organization's infrastructure repo in infrastructure.md), and name the
exception in the stack proposal. OSS is one of them and starts as its own
repo: a library, or the public half of open core, is scaffolded as a repo of
its own (step 5), and the product's repo declares a dependency on its
published package once a first release exists (until then the product pins a
git reference to it). Nothing that may go public goes in the monorepo.

Pick a boring, proven stack. If the request doesn't name it, propose one
with a sentence of reasoning each, and wait for the Owner to confirm in a
dialog (core.md "Ask in chat, one decision per turn"): `Use this stack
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

Specs: `npm:`, `pypi:`, `go:<module>`, `crates:`, `gem:`,
`maven:<group>:<artifact>`, `github:<owner>/<repo>` (latest release),
`brew:<formula>`, and `eol:<product>` (endoflife.date cycles, LTS flag and
EOL dates).

For anything the script can't cover, or when it prints `error:`, use
WebSearch and the vendor's release notes. Never fill the gap from memory.

## 4. Choose and justify each pin

Using those facts, pick each version per architecture.md "Starting New
Projects", writing down the reason for any pre-release. Also:

- Prefer the current LTS where the product has one.
- Check that the picks are compatible with each other (framework versus
  runtime, plugin versus build tool). Where a registry lists several
  flavors (for example `-jre` and `-android`), pick the one that fits the
  target.

Present the table of component, version, source, and any reason for
deviating, with the project's stages (default `dev` and `prod`;
`versioning.md` "Stages") and the artifacts it ships, and wait for approval
before scaffolding (a dialog: `Approve`, or `Change` followed by a text
question for what to change).

## 5. Scaffold to the standards

For a product or the public half of an open core, start with
[`monorepo.md`](monorepo.md): the component folders (architecture.md "Repo
Layout"), the workspace per language and the `runbooks/monorepo.md` it copies
in (affected-only CI, an unplanned carve-out). For a narrow OSS library,
scaffold the single-package layout `monorepo.md` describes: one manifest at
the root, no component folders. There is no separate OSS template.

Then load only what the stack needs from `../personal-standards/standards/`:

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
- `versioning.md`: the repo is on the release tooling from the first commit.
  Follow the `personal-release` skill's
  [`setup.md`](../personal-release/setup.md): "Set up versioning in a repo"
  (`version.txt`), "Changelog fragments", "Build once and promote", and for a
  monorepo with more than one component "Several components" (which has the
  changelog index). Workflows: `build`, `cut`, `release`, `promote`, `branch`
  and `changelog`, plus `dev` where there is a `dev` stage (with several
  components, see "Several components"). Write `.github/release.json` with the
  approved stages ([`design.md`](../personal-release/design.md) "release.json")
- `makefile.md`: a self-documenting `Makefile` with the standard target
  vocabulary (the `personal-makefile` skill can audit it afterwards), and
  the `triage.yaml` its `doctor` runs, listing every tool `make ci` needs
  (step 6 wires in the versions)
- `git.md`: `.gitignore` essentials, including `.scratch/` and `.triage/`
- `secrets/README.md`, only if the project needs secrets

## 6. Record the baseline

Record the version baseline per architecture.md "Starting New Projects",
CI workflow versions included.

Set each runtime's floor and pin per architecture.md "Toolchain Floor and
Pin"; wire them into `triage.yaml` as `version:` / `recommended_from:`. A
new project's pin is the latest stable; its floor is the oldest version not
within ~6 months of EOL that the code actually runs on.

## 7. Apply the repo baseline

Finish with the
[`personal-repo-baseline`](../personal-repo-baseline/SKILL.md) skill. It
writes the repo's `.claude/settings.json`, which belongs in the first commit. Its GitHub merge settings wait
until the repo exists on GitHub; it asks before changing them.

It also asks the Owner for the repo's `Merge deploys: nothing|dev|prod` value,
in a choice dialog with no recommended option, and writes it into the new
repo's `AGENTS.md`. Never guess it: scaffolding a deploy workflow doesn't
answer it. A declined, dismissed or missing answer leaves `AGENTS.md` with no
line, which means root merges stay off for the repo and every merge waits for
the Owner. This skill asks nothing of its own; make sure the question was
asked before reporting done, and say which way it went. When the baseline's
dialog never ran (skipped, auto-resolved, or no dialog tool on a runner), report
"no Merge deploys line, root merges off" instead of done.

The closing report also lists what the Owner creates for the release tooling
([`setup.md`](../personal-release/setup.md)): the GitHub environments
(`release`, and one per stage; `<component>-<stage>` with several), the
release App and the rulesets.

A brand-new repo starts on `main`, a shared branch, so commits wait until
the Owner asks (core.md); a task branch can follow once `main` has its first
commit.
