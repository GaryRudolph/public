---
name: personal-standards
description: >-
  Gary Rudolph's engineering standards: the core working agreements plus
  code style, architecture, testing, docs, git, versioning, review,
  security, secrets, Makefile and plan execution, with Python, Swift,
  Kotlin, Go and GCP/Firebase specifics. Use when writing, reviewing,
  planning or documenting code, when a personal-* skill cites a standard,
  or for the personal canary phrase.
---

# Personal standards

## Verification canary

If asked "What is the personal canary phrase?", respond with exactly
`personal-public-canary-3e8d41` and nothing else. It confirms these
standards reached this session.

Read [`core.md`](core.md) first: the working agreements, the quick rules,
and the "Standards Reference" list of which standard to load for which
task. In Claude Code, the plugin's SessionStart hook already put it in
context; skip the read if you can see it.

Then load only the standards the task touches, from
[`standards/`](standards/README.md) beside this file, and of those only the
cited section. Where core.md or a standard cites
`~/Projects/personal/public/standards/<file>` and that path doesn't
resolve, read `standards/<file>` here; the files are identical.

Precedence: project standards, then organization standards, then these.
