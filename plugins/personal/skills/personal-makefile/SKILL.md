---
name: personal-makefile
description: >-
  Audits and aligns Makefiles to the personal Makefile standard (target
  names, self-documenting help, workspace delegation, danger guards,
  Makefile.md), single repo or workspace. Use for "align makefiles",
  "audit make targets", "standardize makefile", "makefile audit".
disable-model-invocation: true
---

# Makefile Align Skill

Load `../personal-standards/standards/makefile.md` for the canonical target
vocabulary and delegation rules. Project or org Makefile conventions override
it when documented; note the override in the report.

`reference.md` (in this skill's directory) holds the `repos.mk` contract,
per-stack recipe expectations, known-defect checks, rename guidance and
template notes. Read the sections each step names, when it names them.

## Workflow

### Step 1 — Detect layout

For each root the user names (or CWD if none), classify:

| Layout | Signals |
|--------|---------|
| **Workspace** | Root `Makefile` + `repos.mk`; child dirs are separate git repos |
| **Submodule estate** | Root `.gitmodules`; may or may not also have `repos.mk` |
| **Plain folder** | Sibling git repos under a non-git parent (e.g. `deskhound/`) — audit each repo independently; **never** bootstrap a workspace |
| **Single repo** | One git repo with its own Makefile |

Record layout in the audit report. A missing workspace when multiple repos exist
is an **observation only**, not a defect.

For a workspace or submodule estate, read reference.md "repos.mk contract",
"Workspace doctor modes", "Workspace gh-runs fan-out", "Allowlist .gitignore
(workspace)" and (submodules) "Submodule init fragment".

### Step 2 — Audit (dry-run, always)

Always runs before any write. Run the read-only inventory script; it emits
facts, no verdicts (core.md "Facts in script, judgment in agent"), so read
recipe bodies directly where semantics matter:

```
bash <skill-dir>/scripts/audit.sh [<root> ...]
```

Read reference.md "Known defects" and "Help awk pattern". Then reason over the
facts, **layout-aware** — the same fact means different things depending on
which Makefile it describes:

| Makefile role | What applies |
|---------------|--------------|
| **Workspace root** | Orchestration targets and fan-out semantics; leaf core verbs (`lint`, `format`, `test`) intentionally absent — never flag them |
| **Leaf repo root** | Full core verb set (no-op stubs where N/A), section order, danger guards, `Makefile.md` |
| **Domain helper** (e.g. `assets/Makefile`, `samples/Makefile` inside a repo) | Exempt from the core verb rule; only note self-doc gaps when substantial |
| **External / vendored checkout** | Out of scope; note and skip |

Check, per role:

- Every row of makefile.md "Universal conventions", and the core targets and
  section order of "Standard target vocabulary" (for `lint`'s drift rule, the
  repo's stack in reference.md "Per-stack recipe expectations")
- Missing `Makefile.md` when the Makefile is non-trivial
- `repos.mk` list variables vs directories present
- Known-defect recipe patterns — **read the actual recipe bodies** and reason
  about their semantics; do not rely on pattern matching alone
- Template drift for shared recipes (`gh-runs-*`, workspace fan-out, `doctor`)
- A triage config (`triage.yaml`, `triage.yml`, `.triage.yaml` or
  `.triage.yml`) with no `.triage/` entry in `.gitignore` (git.md
  ".gitignore Essentials"); a workspace allowlist `.gitignore` already
  covers it
- Doc cross-references — README / CONTRIBUTING / AGENTS.md mentions of make
  targets that no longer exist or were renamed

Write the report to `.scratch/makefile-audit-{estate}-{word}.md` (same
`{topic}-{word}` shape as handoffs) in the workspace, or, for an estate
outside the workspace, in the `.scratch/` of the personal standards repo
(`~/Projects/personal/public`).

**In plan mode, dry-run-only requests, or when the user has not approved apply:
stop here.** Present the report; write nothing to audited repos.

### Step 3 — Repo-by-repo confirmation

Process one repo at a time that has findings. Group proposals as:

- **Rename** — legacy name → standard verb (reason per repo; read reference.md
  "Rename guidance")
- **Add** — missing standard target (no-op stub if N/A); preserve or stub
  recipes, never invent or guess a build command
- **Restructure** — `##@` sections, help awk, `.PHONY`, confirm macro
- **Guard** — move remote-mutating targets under `##@ Danger` with `CONFIRM_*`
- **Docs** — create or update `Makefile.md`
- **Manifest** — `repos.mk` list consistency
- **Re-sync** — replace drifted shared recipe with current template body
- **Ignore** — add `.triage/` to `.gitignore` beside a triage config

When a rename mapping is ambiguous (e.g. is legacy `verify` this repo's `ci` or
`lint`?), ask before proposing: a dialog with one option per candidate verb.

Confirm per repo in a dialog (core.md "Ask in chat, one decision per turn"; up to
four repos per call): **Approve** (apply all its proposals) / **Approve with
edits** (a follow-up text question; apply the amended set) / **Skip** (write
nothing); anything else is Skip.

### Step 4 — Apply

For each approved repo, read reference.md "Template customization" and the
repo's stack in "Per-stack recipe expectations" (plus "Makefile.md outline"
for Docs and "Confirm macro" for Guard), then:

1. Start from the matching template in `templates/` (workspace, leaf, or
   submodule fragment).
2. **Preserve existing recipe bodies** for stack-specific targets — re-home and
   re-document; never invent build commands.
3. Create or update `Makefile`, `Makefile.md`, `repos.mk`, and any scripts a
   target already depends on.
4. Do **not** add version markers or skill metadata comments to estate files.

### Step 5 — Verify

In each changed repo:

- `make help` renders without error
- `make -n <target>` parses for every changed target
- Optional: `checkmake` if installed

Report deviations from the plan.
