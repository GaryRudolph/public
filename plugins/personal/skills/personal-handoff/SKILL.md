---
name: personal-handoff
description: >-
  Writes session handoffs, saved plans and milestone handoffs with the
  right name, folder and contents. Use for "handoff", "write a handoff",
  "save the plan", "write the plan to a file", when plan mode produces a
  plan, or when moving from milestone m{N} to m{N+1}.
---

# personal-handoff

Three kinds of file, one naming shape. Run
[`scripts/handoff-facts.sh`](scripts/handoff-facts.sh) first and use its
facts; decide the topic and the contents yourself.

## Which file

Which file goes where, and when it's tracked: core.md "Write handoff and plan
files" and "Runner scratch rides the branch".

- **`.scratch/`**: core.md "Use .scratch/". If the script reports it isn't
  ignored, add `.scratch/` to `.gitignore` first; never commit its files.
- **On a runner** (the script prints `claude_code_remote: true`, or the
  harness says the session is remote): write to `specs/handoffs/` (create it
  if needed), and commit and push before every turn that waits (core.md
  "Runner scratch rides the branch").
- **A `personal-plan-orchestrate` run** keeps its plan and handoff in
  `specs/handoffs/` on any machine; that skill owns their fields, timing and
  its one exception ("Files a run keeps").

## Naming

- `{topic}` is a short kebab-case name you derive from the work, such as
  `auth-api` or `pipeline-refactor`.
- `{word}` is a single random kebab-case word, such as `meadow`, `harbor`,
  or `quartz`. It keeps history across same-topic re-runs without a
  timestamp. The script suggests one that isn't taken.
- An adjective-noun pair (`eager-fox`) or a short hex hash (`b9d4e0d3`) is
  fine when the producing tool already emits one.
- Reuse an existing `{word}` only when you mean to overwrite that file.

Examples: `handoff-auth-api-meadow.md`, `plan-pipeline-refactor-harbor.md`,
`specs/handoffs/handoff-m3-search-engine.md`.

## Contents

**Session handoff** (`.scratch/handoff-…`). Keep it short and actionable:

- What was done
- What's pending
- Key decisions made
- Gotchas for the next session
- The branch, and whether it's a task branch, so the resume prompt can
  name it
- On a runner also: that the branch name was a guess, if it was, the pending
  question verbatim, and how to resume

**Saved plan** (`.scratch/plan-…`). The plan as produced. If it becomes
durable, promote it to a spec in `specs/` or to a milestone handoff.

**Milestone handoff** (`specs/handoffs/…`). Write it before starting
`m{N+1}`:

- **Where we are**: what landed in `m{N}` that the next milestone depends
  on, and what was left partly done or skipped
- **What `m{N+1}` needs to deliver**: concrete deliverables from the spec
- **Key decisions already made**, so the next session doesn't re-debate them
- **Suggested plan**: a short ordered task list to start from
- **Gotchas**: traps, known bugs, unwired dependencies, platform quirks
- **Files to reference**: specific paths the next agent should read first
- **Review**: `pending, after m{N}'s PR merges` until the codebase review of
  `m{N}` on `main` runs, then its `specs/reviews/` record and issue; the
  session starting `m{N+1}` runs a pending one before planning
  ([codebase-review.md](../personal-standards/standards/codebase-review.md);
  plan-execution.md "Review gate")
