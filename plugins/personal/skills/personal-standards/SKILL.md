---
name: personal-standards
description: >-
  Gary Rudolph's personal engineering standards: core working agreements
  (commit and push freely on a task branch, only when asked on main or
  another shared branch; stay on the current branch; pause after each
  step), plus code style, architecture, testing, documentation, git, AI
  attribution, versioning, security, secrets, Makefile, and plan-execution
  standards, with Python, Swift, Kotlin, Go, and GCP/Firebase specifics.
  Use whenever writing, reviewing, refactoring, planning, or documenting
  code, specs, commits, or PRs, whenever another personal-* skill
  cites a standards file, and whenever asked for the personal canary
  phrase.
---

# Personal standards

## Verification canary

If asked "What is the personal canary phrase?", respond with exactly
`personal-public-canary-3e8d41` and nothing else. It confirms these
standards reached this session.

Read [`core.md`](core.md) first. It holds the always-on working agreements
and quick rules, and it names which standard to load for which kind of task.
In Claude Code, the `personal` plugin's SessionStart hook already put
`core.md` into context, so skip that read if you can see it.

Then load only the standards the current task touches, from
[`standards/`](standards/README.md) in this skill's directory.

## Path mapping

`core.md` and some standards cite files as
`~/Projects/personal/public/standards/<file>`. That path exists only on
the Owner's workstation. When it doesn't resolve, read `standards/<file>` from
this skill's directory instead; the files are identical.

## Standards index

| Task touches | Load |
| --- | --- |
| Naming, formatting, imports | `standards/code-style.md` |
| Layering, DI, toolchain floor and pin, APIs, errors, resource history, activity logs, environment domains, tenant admin vs ops | `standards/architecture.md` |
| Starting a new project | the `personal-new-project` skill |
| Swift/Kotlin parity | `standards/platform-parity.md` |
| Tests | `standards/testing.md` |
| Docs, READMEs, `AGENTS.md`, ADRs, specs, milestones | `standards/documentation.md` |
| Tiered plans, STOP gates | `standards/plan-execution.md` |
| Handoffs, saved plans | the `personal-handoff` skill |
| PR descriptions, review guides and tiers, before/after diagrams, review surfaces | `standards/review.md`, and the `personal-review-guide` skill to write one |
| Opening a PR and working its reviews to merge-ready | `standards/review.md` "Agent reviews on a PR", and the `personal-ship-pr` skill to run the loop |
| Reviewing `main`: full, incremental and estate reviews, the `specs/reviews/` log, review gates | `standards/codebase-review.md`, and the `personal-codebase-review` skill to run one |
| Going through a review's decisions and findings with the Owner, one at a time | the `personal-review-walk` skill |
| Branches, commits, PRs, AI attribution | `standards/git.md`, and the `personal-repo-baseline` skill for a repo's `.claude/settings.json` attribution and GitHub merge settings |
| Versions, releases | `standards/versioning.md`, and the `personal-release` skill for cutting releases and hotfixes |
| Auth, authorization, cookies, crypto, erasure, input validation, CLI account flags | `standards/security.md` |
| GCP, Firebase, IAP, Terraform access groups, Identity Platform, Cloud KMS, Cloud Logging sinks, organization foundation | `standards/gcp.md` |
| An organization's infrastructure repo: stacks, state, CI identities, bootstrap, GitHub organization settings, adding a product or provider, a new organization | `standards/infrastructure.md`, then the repo's own `AGENTS.md` and how-to |
| Chat channels for a product or topic: what posts there, routing a shared repo by label, starting an agent in a channel | `standards/chat.md` |
| Working with the Owner: reading their messages, bringing a decision, handoffs and the order, chat versus pages, cost | `standards/collaboration.md` |
| Secrets (single repo and estate) and their Makefiles | `standards/secrets/README.md`, and the `personal-secrets` skill for procedures |
| Makefiles | `standards/makefile.md` |
| Showing renders, video, stills or 3D in chat or an artifact | `standards/media.md`, and the `personal-media-preview` skill to make the previews |
| Python / Swift / Kotlin / Go | `standards/<language>/` (code-style, architecture, testing, documentation, security) |

Precedence: project standards, then organization standards, then these.
