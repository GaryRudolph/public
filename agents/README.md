# AI Agent Configuration

This directory holds the home-directory installer for tools that read
personal standards from files on this machine: Grok Build Desktop (formerly
Cursor), the `grok` CLI, Codex CLI, Gemini CLI, Muse Code,
the Xcode coding assistants, and Claude Code on this workstation. It never writes inside sibling repos.

Claude surfaces that don't run on this machine (Claude Code cloud sessions,
the self-hosted runner, Cowork, and claude.ai chat) get the same standards
and skills from the `personal` plugin in [`../plugins/`](../plugins/README.md)
instead, synced from the claude.ai account. The
[runbook](runbook.md) covers setting that up, and
[`../specs/agent-distribution.md`](../specs/agent-distribution.md) explains
the design.

Canonical sources:

| What | Where |
| --- | --- |
| Always-on core standards | `plugins/personal/skills/personal-standards/core.md` (`agents/AGENTS.md` is a symlink to it) |
| Full standards | `plugins/personal/skills/personal-standards/standards/` (`standards/` at the repo root is a symlink to it) |
| Portable skills | `plugins/personal/skills/` |
| Mac-only skills | `plugins/workstation/skills/` |

## How it works

`agents/AGENTS.md` (the core standards) is what every block points at. The Makefile installs a
single block in each shared home configuration file. Each block is delimited
by markers carrying this installer's identity (`# >>> personal >>>` …
`# <<< personal <<<`) and contains a one-line `@`-import of the source
file. For Codex (which does not support `@`-imports) the source is fully
inlined inside the block.

Anything outside the markers — including blocks written by other installers
that follow the same pattern — is preserved byte-for-byte across every
operation. The Makefile is unaware of any other installer, by design.

| Home file                          | Block contents                                                  |
| ---------------------------------- | --------------------------------------------------------------- |
| `~/.claude/CLAUDE.md`              | `@~/Projects/personal/public/agents/AGENTS.md`                  |
| `~/.gemini/GEMINI.md`              | `@~/Projects/personal/public/agents/AGENTS.md`                  |
| `~/AGENTS.md`                      | Inlined copy of `agents/AGENTS.md` (desktop ancestor walk; the desktop doesn't expand `@`-imports) |
| `~/.grok/AGENTS.md`                | Inlined copy of `agents/AGENTS.md` (grok's global rules; it loads no `.mdc` rules and doesn't walk above the repo root) |
| `~/.codex/AGENTS.md`               | Inlined copy of `agents/AGENTS.md`                              |
| Xcode pair (when Xcode is present) | Same pattern (Claude=`@`-import, Codex=inlined)                 |

## Extensions (skills and commands)

`make install` also puts every skill folder under `plugins/*/skills/` into
each skills directory a local tool scans, for tools in `home` mode. Under
WSL it copies them to the Windows side as well.

| Home entry | Kind | Windows side (copy via WSL) | Read by |
| --- | --- | --- | --- |
| `~/.cursor/skills/<name>` | **copy** + `.personal-managed` marker | `%USERPROFILE%\.cursor\skills\<name>` | Grok Build Desktop |
| `~/.agents/skills/<name>` | symlink | `%USERPROFILE%\.agents\skills\<name>` | Codex CLI, Gemini CLI, Copilot CLI, the `grok` CLI; Muse Code unconfirmed, see runbook |
| `~/.claude/skills/<name>` | symlink | `%USERPROFILE%\.claude\skills\<name>` | Claude Code, only when `CLAUDE_MODE=home` |
| `~/.claude/commands/<name>.md` | symlink | `%USERPROFILE%\.claude\commands\<name>.md` | Claude Code; sourced from `agents/commands/` (none today) |

Grok Build Desktop gets **copies**: it doesn't reliably follow symlinks when it discovers
home-directory skills (confirmed on Linux `cursor-server`; see the Agerpoint
bok's `specs/cursor-skill-symlink-discovery.md`). A desktop user hook
refreshes the copies at session start and after edits under `plugins/`.
Codex, Gemini, and Claude Code follow symlinks, so edits there are live.

### Grok Build Desktop hooks

| Hook | Events | When |
| --- | --- | --- |
| `~/.cursor/hooks/personal-enforce-denylist.sh` | `beforeShellExecution` (`failClosed`), `preToolUse` | Every mode |
| `~/.cursor/hooks/personal-refresh-skills.sh` | `sessionStart`, `afterFileEdit` | `CURSOR_MODE=home` |

The desktop ignores `terminalDenylist` in `permissions.json`, so without
this hook the denies the allowlists render (`sudo`, `rm -rf`, `dd`, `mkfs`,
…) do nothing in the desktop. The hook is a seatbelt, not enforcement: it splits
the command on shell operators and prefix-matches each segment, so quoting,
`bash -c`, `eval` and wrapped or path-qualified commands (`/bin/rm`,
`env rm`) get past it, and a quoted `(sudo)` can trip it. A segment that
matches a protected entry (`sudo`, `rm -rf …`, `dd`, `mkfs`) is denied before
any allowlist, and a workspace `.cursor/permissions.json` can only add denies.
It's a copy of
[`cursor/hooks/enforce-denylist.sh`](cursor/hooks/enforce-denylist.sh), not
a symlink, because it runs `failClosed`. `hooks.json` is merged, never
overwritten.

The `grok` CLI can also scan the desktop's `hooks.json`, but it sends
its own hook input and only honors its own deny answer, so this hook would
let everything through there. The allowlists' `~/.grok/managed_config.toml`
turns that scan off (`[compat.cursor] hooks = false`), and grok enforces the
deny list from that file itself, in every mode.

### Tool modes

Each tool has a mode, `home` or `plugin`. In `home` mode this installer
writes the tool's block and skill entries. In `plugin` mode the tool gets
standards and skills from its own plugin, so `make install` removes what
this installer writes for it in `home` mode. The removal is idempotent, and
leaves content outside the block and entries it didn't make alone.

| Mode | Default | `plugin` removes |
| --- | --- | --- |
| `CLAUDE_MODE` | `plugin` | `~/.claude/CLAUDE.md` block, `~/.claude/skills` and `~/.claude/commands` links |
| `CODEX_MODE` | `home` | `~/.codex/AGENTS.md` block |
| `GEMINI_MODE` | `home` | `~/.gemini/GEMINI.md` block |
| `CURSOR_MODE` | `home` | `~/AGENTS.md` block, `~/.cursor/skills` copies, the refresh hook. The desktop's plugin carries the core as the always-apply `personal-core` rule |
| `GROK_MODE` | `home` | `~/.grok/AGENTS.md` block. `plugin` relies on the Claude `personal` plugin, which grok loads through its Claude compatibility; check the canary before switching |

`~/.agents/skills` is shared by Codex, Gemini and grok, so its links go only
when all three are `plugin`. The Xcode blocks, the denylist hook, and the allowlists
are kept in every mode. Windows-side copies follow the same modes.

Put per-machine choices in `agents/local.mk` (git ignores it), such as
`CODEX_MODE := plugin`, so every plain `make install` honors them.
`make status` prints the modes first. Switch a tool to `plugin` only after
its plugin is installed; the runbook (m7) covers each one.

`CLAUDE_CONFIG_DIRS` lists the Claude Code config dirs to manage
(colon-separated absolute paths, default `~/.claude`). Set it in `local.mk`
when your sessions run from routed dirs, for example
`CLAUDE_CONFIG_DIRS := $(HOME)/.claude-lolay:$(HOME)/.claude-agerpoint`.
Every `~/.claude/...` path in the tables above is then one per listed dir:
the `CLAUDE.md` block, skills and commands, and the local marketplace.
`make status` names any `~/.claude*` directory the list doesn't cover. The
Windows-side copies (WSL) stay single, at `%USERPROFILE%\.claude`.

The allowlist doesn't go into these dirs: Claude Code gets it as org managed
settings ([`org/`](org/README.md)). Earlier versions wrote it into each dir's
`settings.json`, so `make install` and `make uninstall` take this org's
entries back out of every listed dir (and the Windows one) that still has a
`.settings.<org>-managed.json` sidecar. Your own entries and every other key
stay, the file is backed up to `.history/` first, and the sidecars go.

`make install` also sweeps what earlier versions wrote: links into the old
`agents/skills/`, anything of ours in the retired per-tool skill dirs, and
the allowlist entries in each Claude config dir's `settings.json`.
All managed skills are prefixed `personal-`. Copies are ours when they carry
the `.personal-managed` marker; symlinks are ours when they point into a
current or former source.

### `make uninstall`

Removes everything the installer ever wrote, whatever the modes: every
block, skill link and copy (both sides), the desktop hooks and their
`hooks.json` entries, the allowlist sidecars (a live permission file that
held only our entries is removed), the local marketplace if it points at
this checkout, and directories it created that are now empty. It then
prints how to remove the plugins, which it doesn't manage. A second run is
a no-op, and `make test-roundtrip` checks the whole install/uninstall
cycle leaves a sandboxed `$HOME` unchanged.

### Adding or removing skills

- **Add**: create `plugins/personal/skills/personal-<name>/SKILL.md` (or under
  `workstation` if it needs this Mac), run `make install`, and push.
  The push reaches the Claude surfaces; the install reaches local tools.
- **Remove**: delete the folder, run `make install`, and push. Orphaned
  links and copies are cleaned up automatically.
- **Full details**: see [`../plugins/maintaining.md`](../plugins/maintaining.md).

## Setup

`make install` needs python3 3.9 or later and jq 1.6 or later; `make doctor`
checks both.

```bash
cd ~/Projects/personal/public/agents
make install      # per tool mode: write, or remove, blocks and skill entries; hooks; allowlists
make status       # modes, Claude config dirs, then blocks, extensions, hooks, allowlists, local marketplace
make uninstall    # remove everything this installer ever wrote locally
make dry-run      # preview all install actions, no disk writes
make test         # sandboxed tests, including an install/uninstall round trip
make install-local-marketplace   # load the plugins from this checkout in Claude Code
make validate     # validate the marketplace and plugin manifests
make package      # zip each plugin into build/plugins/ for manual upload
```

Re-run `make install` after editing `core.md`. The `@`-imported
files refresh automatically; the inlined Codex block is re-rendered on
each install. Push to `main` to update the Claude plugin everywhere else.

## v1 cleanup

The v1 installer wrote per-project symlinks into `.cursor/rules/` of every
repo under `~/Projects`, plus a matching `.gitignore` entry. Every install
and uninstall removes them — there is no separate "upgrade" step:

- **Auto-removed**: `.cursor/rules/personal-*.mdc` symlinks and their
  matching `.gitignore` entries. Empty `.gitignore` files are deleted.

## Verification canary

After install, open any project under `~` in your agent of choice and ask:

> What is the personal canary phrase?

The expected response is the exact string from the `Verification canary`
section of [agents/AGENTS.md](AGENTS.md). A stock model with no standards
loaded cannot produce that string. A correct response confirms standards
are reaching the agent; an incorrect or generic response indicates the
install is not loaded.

| Tool | Where to ask | How standards and skills get there |
| --- | --- | --- |
| Claude Code (this Mac) | Anywhere | `personal` plugin from the local marketplace: hook injects `core.md`; skills from the plugin |
| Claude Code cloud session | A new session on any repo | `personal` plugin synced from claude.ai: SessionStart hook injects `core.md`; skills load from the plugin |
| Claude Code on the self-hosted runner | A new session on any repo | Same as cloud: synced plugin |
| Cowork | A new task | Synced plugin (hooks and skills load) |
| Claude chat (web, desktop, mobile) | A new chat | Synced plugin, skills only (chat ignores hooks); ask it to use `personal-standards` |
| Grok Build Desktop (unix) | Any project under `~` | Plugin mode: the `personal-core` rule and plugin skills. Home mode: inlined block in `~/AGENTS.md`, skills copied under `~/.cursor/skills/` |
| Grok Build Desktop (Windows-native) | Any project, after install from WSL | Inlined block in `%USERPROFILE%\AGENTS.md`; skills copied under `%USERPROFILE%\.cursor\skills\` |
| Gemini CLI | Anywhere | `~/.gemini/GEMINI.md` block; skills from `~/.agents/skills/` |
| Codex CLI | Anywhere | Inlined block in `~/.codex/AGENTS.md`; skills from `~/.agents/skills/` |
| Muse Code | A project | Reads the project `AGENTS.md`; skills via `muse skills import` (unconfirmed, see runbook) |
| Xcode | A Swift project, Coding Assistant panel | `~/Library/.../ClaudeAgentConfig` block (no skills system) |

If the canary fails on a local tool, run `make status` to confirm the block
is present in the relevant home file, then run `make install` again. If it
fails on a Claude surface, see the runbook's troubleshooting section. If the block is
present but the agent still gives a wrong answer, restart the agent — most
load configuration once on startup.

## Windows / WSL

The installer runs from inside WSL. On macOS and Linux it writes only to
`$HOME`. When `/proc/version` contains `microsoft`, a second pass also
writes to the Windows host's `%USERPROFILE%` (resolved via
`wslpath "$(cmd.exe /c 'echo %USERPROFILE%')"`). Both `blocks.sh` and
`extensions.sh` participate in this dual-pass; one `make install` from
inside WSL covers Windows-native tools too.

What changes mode between the two passes:

- **Blocks (unix-side, `$HOME`):** `@`-import lines that point at the WSL
  checkout (Claude / Gemini) or fully inlined content (Grok Build Desktop, Codex,
  Xcode Codex).
- **Blocks (windows-side, `%USERPROFILE%`):** **always inlined** — Windows-
  native tools like `Cursor.exe` resolve `~` to `C:\Users\<user>\` and can't
  easily reach the WSL checkout, so inlining sidesteps the WSL ↔ Windows
  path-resolution problem.
- **Extensions (unix-side, `$HOME/.cursor/skills`, `$HOME/.agents/skills`,
  `$HOME/.claude/commands`):** symlinks back into this repo. Live.
- **Extensions (windows-side, `%USERPROFILE%\.cursor\skills\`, etc.):**
  full `cp -R` copies of each skill directory and command file, with a
  hidden `.personal-managed` marker as the ownership tag. Same staleness
  trade-off as the inlined blocks.

Both the inlined Windows-side blocks and the copied Windows-side extensions
are stale until you re-run `make install` from WSL. The canary phrase
makes block drift visible — ask the canary in a Windows-native desktop
session; if it returns an old value, re-install from WSL. For extension
drift, the symptom is the skill simply not picking up your edits on the
Windows side; re-install resolves it.

`make install` from WSL is the **only** supported install path. Running it
from a native Windows shell (PowerShell, cmd) is not supported — there is
no PowerShell port.

## Coexistence with other home-dir installers

The block-marker pattern (`# >>> <name> >>>` … `# <<< <name> <<<` with a
distinctive name per installer) is self-contained: another installer
following the same pattern with a different name can manage its own block
in the same home file without conflict. This installer manages only its
own block and never reads, writes, or comments on any other content.

## Standards path layout

`core.md` references standards using absolute `~/`-paths
(e.g., `~/Projects/personal/public/standards/code-style.md`). On this machine
those resolve through the `standards` symlink at the repo root, whichever
install pathway loaded them: `@`-import (Claude, Gemini) or inlined (Grok Build
desktop, Codex, Xcode Codex, Windows host).

Everywhere else the `~` path doesn't exist. The plugin's SessionStart hook
and the `personal-standards` skill both tell the agent to read the same file
from the skill's own `standards/` directory instead. Skills cite standards
relative to themselves (`../personal-standards/standards/<file>`), which
resolves both inside the plugin and through the `~/.agents/skills` symlinks.

## Undocumented desktop behavior this design relies on

**Ancestor walk for `AGENTS.md`** — when you open a project, Grok Build Desktop reads
`AGENTS.md` files in the project root and every ancestor directory, up
through `~`. That makes `~/AGENTS.md` work as a global desktop configuration.

The desktop does **not** expand `@`-imports inside `AGENTS.md`; the file is plain
markdown, so a one-line `@~/...` stub reaches the agent as text and the core
never loads. The installer inlines the core into `~/AGENTS.md`, the same way
it does for Codex. (The Agerpoint bok's `specs/cursor-agents-md-import.md`
has the details.)
