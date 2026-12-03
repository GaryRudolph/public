# Grok Build support (ex-Cursor): execution plan

Status: m3 and m2 done (3d0991a); PR 1 opening as a draft. Next: m1 + m4 (PR 2). Branch `claude/sharp-goldberg-0d0h0g`.

## Context

Cursor became Grok Build on 2026-11-30.
- The **desktop app** still reads `.cursor/`: `permissions.json`, `hooks.json`,
  `.mdc` rules, skills and `.cursor-plugin`.
- The **`grok` TUI** reads `~/.grok/` and `.grok/` (config.toml `[permission]`,
  skills, `hooks/*.json`, rules). It also scans `.cursor/` and `.claude/` for
  compatibility, but never reads `permissions.json` or `cli-config.json`, and
  never loads `.mdc` files.
- The legacy **`agent` CLI** still runs, but its permissions doc is gone.

What this means today:
- `grok` gets no allows, no denies and no core rule from this repo.
- The desktop deny hook fails open if `grok` scans it.
- `core.md:69` says "Cursor runs no plugin hooks", which is wrong.
- The cursor.com/docs links redirect, and the CLI ones land on `grok` pages.

The Owner's goal is to support Grok Build only, with nothing legacy:
- add `grok` as a full install target;
- drop the `agent` CLI target;
- rename the prose to Grok Build, keeping identifiers that name the `.cursor`
  directory.

## How it runs

- This session on Opus does all of it, on `claude/sharp-goldberg-0d0h0g`.
- The first commit writes this plan to `specs/handoffs/plan-grok-build-<word>.md`.
- **PR 1** (`[study]`, `[security]`) holds m3, then m2, plus the `core.md`
  claim fix.
- **PR 2** (`[skim]`) holds the m1 rename and the m4 docs. It's stacked on
  PR 1, and a Sonnet subagent does the rename while PR 1 is in review.
- Each PR runs through `personal-ship-pr`.
- I pause after each milestone.

## m3 - Remove the legacy `agent` CLI target `[exec]` (PR 1) (done)

- `agents/lib/allowlists.sh`:
  - drop the `cursor_cli` kind (`Shell()` and `Mcp()` rendering,
    `cli-config.json`, the WSL copy);
  - keep a one-time cleanup that takes our managed entries back out of
    `~/.cursor/cli-config.json` through the existing sidecars, as already
    happens for the old Claude Code entries.
- `allowlists-test.sh`: remove or rework T41 to T43, the CLI asserts and T34
  and T35, and add a test for the cleanup.
- Scout (`plugins/workstation/skills/personal-allowlist-scout/`): drop the
  `cursor_cli` harness and the reads and writes of `.cursor/cli.json` and
  `cli-config.json`.
- Close r2.f15 as "target removed".

Decision for m2 (2026-12-03, pending the Owner's go): render into
`~/.grok/managed_config.toml`, the per-user managed layer below
`config.toml`, which the installer can own outright (Gemini-style: header,
no parsing of the user's file). The docs don't say whether `config.toml`'s
own `[permission]` lists replace or join it; m5 checks that. Allow
`Bash(<entry>)`; deny `Bash(<entry>)` plus `Bash(<entry> *)`.

## m2 - `grok` TUI as an install target `[deep]` (PR 1) (done)

- s1, rendering. Add a `grok` kind to `allowlists.sh` that writes a managed
  `[permission]` block into `~/.grok/config.toml` (`GROK_HOME`, with a WSL
  twin):
  - allow is `Bash(<entry>)`, exact;
  - deny is `Bash(<entry>*)`;
  - MCP is `MCPTool(server__tool)`;
  - read and write denies are `Read()` and `Edit()`.

  It uses the same sidecar and union model. TOML goes through a Python helper,
  since jq can't do TOML. Tests go in `allowlists-test.sh`.
- s2, compatibility. The same managed block sets `[compat.cursor] hooks = false`,
  so the desktop deny hook can't load in `grok` and fail open. `grok` needs no
  deny hook of its own, because native deny applies in every mode.
- s3, core rule. In `blocks.sh`, write the core into `grok`'s global rules
  under `~/.grok/`, or record why the Claude plugin's SessionStart already
  covers it.
- s4, scout. Add a `grok` harness that reads and writes the repo's
  `.grok/config.toml` `[permission].allow`.
- s5, docs. Update the allowlists README tables, `agents/README.md`,
  `runbook.md` and `maintaining.md`, per the AGENTS.md docs map.
- Fix the `core.md` claim, then run `make -C agents cursor-core-rule`.

## m1 + m4 - Rename, links, orchestration docs `[exec]` / `[deep]` (PR 2)

- Rename the prose: Cursor IDE becomes Grok Build desktop, and the TUI is
  `grok`. Identifiers stay, except the adapter file
  (`adapters/cursor.md` becomes the desktop name).
- Repoint every cursor.com/docs link to docs.grok.com/build, and re-date
  "What each harness offers" to 2026-12-03.
- In `plan-execution.md` and the orchestrate skill, recheck the Grok Build
  rows: `spawn_subagent`, `grok-build-0.1` and `grok usage`. Replace
  `agent -p` and `agent --list-models` with their checked equivalents.

## Owner observation (2026-12-03)

The fresh `Grok Build.app` came up signed in, with every setting in place,
reading the `.cursor` locations. No `.grok*` folder exists anywhere. That
fits the docs: `~/.grok` belongs to the `grok` TUI and appears only once
`grok` is installed. The desktop installer paths stay as they are, and the
m5 settings-survival check is answered.

## m1.s4 - Desktop app launcher `[fast]` (PR 2)

The Owner confirmed (2026-12-03) that an in-place update rebranded
`/Applications/Cursor.app` to show as "Grok Build". The fresh download
installs a separate `/Applications/Grok Build.app`. Only the new bundle is
supported; the old one gets deleted.

- **Fish launcher.** Today `dotfiles/fish/conf.d/65-aliases.apps.fish:82-86`
  defines `function cursor`, which runs
  `env (_context_clean_env) cursor $argv`. That runs the shell command the
  *old* bundle installed, which breaks once `Cursor.app` is deleted.
  - Repoint it at `Grok Build.app`. If that bundle ships a CLI
    (`Contents/Resources/app/bin/<name>`), call the CLI with the clean env, as
    today.
  - If it doesn't ship one (the Agents Window no longer runs on VS Code
    internals), use `open -a "Grok Build.app" $argv`. LaunchServices doesn't
    hand the shell env to the app, so `_context_clean_env` isn't needed.
  - One plain function, `grok-build`. It has no profile routing and isn't
    path-aware, since the Owner has a single Grok account (2026-12-03). The
    `cursor` function goes, with no alias kept.
  - `grok` (the TUI) gets no wrapper, no per-profile variants and no
    `macos-launchers` entry.
- **`setup/mac/README.md`.** At `:167`, the "Cursor" entry becomes
  "Grok Build (desktop; download from the Grok Build downloads page)", plus a
  note to delete an old `Cursor.app` that shows as "Grok Build". At
  `:393-399`, retitle the settings section and keep each setting only if it
  still exists in the new app (m5 check).
- **`personal.json`.** The allows `cursor --version` and `cursor --help`
  (`:179-180`) move to the new CLI name, or are dropped if there's no CLI.
- **Docs.** Update `dotfiles/fish/README.md` (`:244-266`),
  `macos-launchers/README.md` (`:24-25`) and the comment at
  `dotfiles/zshrc:227`.

## m5 - Owner checks on a Mac `[fast]`

- Launcher check (needed before m1.s4 is final):
  - `ls "/Applications/Grok Build.app/Contents/Resources/app/bin"`
  - `defaults read "/Applications/Grok Build.app/Contents/Info" CFBundleIdentifier`
  - `realpath (command -v cursor)`
- After deleting the old `Cursor.app`:
  - `~/.cursor` is untouched;
  - the new app still sees the rules, skills, hooks and permissions;
  - ⇧⌘J "Submit message with ⌘↩" and the `keybindings.json` overrides still
    exist (the new app may keep its own settings store).

- `grok inspect` lists the core.
- `/hooks` in `grok` doesn't show the desktop deny hook.
- `/skills` shows no duplicates.
- `git push --force` is refused.
- `git status` runs and `git status -s` prompts.
- Desktop preToolUse `{}` doesn't block.
- `Task` with `grok-4-7[...]` runs Grok.
- `~/.cursor/cli-config.json` is back to what it held before.

## Verification

- `make -C agents validate test` after every milestone.
- `make -C agents cursor-core-rule` and its `--check` target.
- The scout's tests (`plugins/workstation/skills/personal-allowlist-scout/tests/`).
- CI on each PR.
- The m5 checklist, run by the Owner.
