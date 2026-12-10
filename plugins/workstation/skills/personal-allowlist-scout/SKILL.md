---
name: personal-allowlist-scout
description: >-
  Scans the open workspace's git repos for build commands and proposes the
  safe, read-only and build-and-test subset missing from each harness's
  allowlist, repo by repo. Use for "propose agent allowlist", "what
  commands are safe to auto-run", "which make targets should I allowlist",
  "add missing allowlist entries".
disable-model-invocation: true
---

# Allowlist Scout Skill

`reference.md` (in this skill's directory) is the single source of truth for
the classification taxonomy, stack detection, harness token formats and
prefix-matching caveats. Read it only where a step says: §1 when
`repos[*].unclassified` is non-empty; §3–4 only if `render.py` refuses or the
scan output is unclear. §2, §5 and §6 describe what `scan.py` and `render.py`
already do.

## Safety invariants (always enforce)

1. **Allow-only**: never write a `deny` / `ask_user` / `confirmationRequired`
   entry to any harness file.
2. **No new metadata file**: the harness allowlist files themselves are the
   source of truth. Do not create any new file to track proposals.
3. **Fail closed**: absent an explicit approval, write nothing.
4. **Workspace-scoped**: operate only on the git repos reachable from the
   currently open workspace (argv targets or CWD). Never scan `~/Projects` or
   any other workspace unless it *is* the open workspace.
5. **Never-propose classes**: Remote Write, Sensitive, Destructive,
   Long-running, and Unclassified (after deep-eval) commands are omitted and
   never written — not even to a denylist.
6. **Drift-aware writes**: a confirmed command is added only to the harness
   files that are missing it, never blindly to all harnesses.
7. **No global meta-source edits**: global promotion emits a copy-paste list
   only. The skill never writes to either `agerpoint.json` or `personal.json`.

## Global promotion routing

When a command is a global-promotion candidate, route it to the correct
meta-source based on which workspace the repo belongs to:

- **Agerpoint repos** (repos under `~/Projects/agerpoint/` or repos whose
  remote URL contains `agerpoint`) → `agents/allowlists/agerpoint.json` in
  the agerpoint bok. Emit the copy-paste bullet and note it goes to the
  agerpoint bok agent.
- **All other repos** → `agents/allowlists/personal.json` in the personal/public
  bok (`~/Projects/personal/public/agents/allowlists/personal.json`). Emit the
  copy-paste bullet and note it goes to the personal bok agent.

The bullets are for a subsequent bok-agent session (invariant 7).

## Workflow

### Step 1 — Scan

Run `scan.py` against the workspace roots (arguments provided by the user, or
CWD if none):

```
python3 <skill-dir>/scripts/scan.py [<workspace-root> ...] [--max-depth N]
```

The script emits a JSON proposal on stdout and optionally a human-readable
summary under `.scratch/`. Parse the JSON output for the subsequent steps;
show the user the summary path so they can review it independently.

### Step 2 — Deep-eval any Unclassified commands

When `repos[*].unclassified` is non-empty, read `reference.md` §1. For each
entry:

1. Read the command's actual definition using the `evidence` field (Makefile
   recipe body, `package.json` script value, or script file contents).
2. Reason about what the command *accesses or does* against §1's taxonomy.
3. Assign a real class:
   - **Inspect** or **Build & test** → move the command into this repo's
     proposable pool (into the group it belongs to in Step 3).
   - A never-propose class (invariant 5) → omit; record the class in the
     session notes.
   - Still genuinely indeterminate → remains **Unclassified**; omit; surface
     to the user as "needs manual classification" with the evidence.

### Step 3 — Repo-by-repo confirmation

Process one repo at a time. For each repo that has any proposable entries:

1. **Present** the groups:
   - **Group 1** — commands missing from every harness; propose adding to all
     four per-repo harness files.
   - **Group 2** — drift; for each command, show which harnesses already have
     it and which are missing it.
   - For each command suppressed by a broad existing prefix, note the
     suppression (e.g. `"suppressed in cursor_ide by broad prefix 'make'"`).

2. **Ask** for this repo in a dialog (core.md "Ask in chat, one decision per turn"): **Approve** (all proposals as listed), **Approve with input**
   (followed by a text question: the user removes commands or restricts them
   to specific harnesses; apply the amended list), or **Skip** (write
   nothing). Anything else is Skip.

3. **On explicit approval**, call `render.py` in batch mode (stdin JSON) for
   the approved commands, each with only the harnesses that lack it:

   ```
   python3 <skill-dir>/scripts/render.py --stdin <<'EOF'
   {
     "repo": "<abs-path>",
     "gemini_policy_name": "project",
     "commands": [
       {"segment": "make test", "harnesses": ["cursor_ide", "claude"]},
       ...
     ]
   }
   EOF
   ```

4. Move to the next repo.

### Step 4 — Global-promotion candidates

After all repos, for each entry in `global_promotion_candidates` (commands
recurring across ≥ 2 repos and not fully covered globally), ask in a dialog
(up to four candidates per call); anything else is Skip:

- **Promote to global** — pick the meta-source per § Global promotion routing
  above and collect a copy-paste bullet for that bok agent.
- **Add to per-repo allowlists instead** — call `render.py` (same stdin JSON
  flow as Step 3) to write the command into the per-repo files of the repos
  that surfaced it.
- **Skip** — do nothing.

At the end, if any global-promotion bullets were collected, print them grouped
by destination meta-source:

```
## Commands to promote to the agerpoint global allowlist
(paste into an agerpoint bok-agent session)

- make test
- swift build

## Commands to promote to the personal global allowlist
(paste into a personal bok-agent session)

- pytest
```
