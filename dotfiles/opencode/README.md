# OpenCode dotfiles

Multi-profile OpenCode config mirroring the Cursor / Claude Code setup in
[`dotfiles/fish/conf.d/65-aliases.apps.fish`](../fish/conf.d/65-aliases.apps.fish).

**Rollback:** if you decide not to use OpenCode, see [Rollback](#rollback) below.

## Layout

| Source (this repo) | Symlink target |
| ------------------ | -------------- |
| `personal.json` | `~/.config/opencode/opencode.json` |
| `agerpoint.json` | `~/.config/opencode-agerpoint/opencode.json` |
| `ussander.json` | `~/.config/opencode-ussander/opencode.json` |

OpenCode always reads `opencode.json` inside each profile's config directory.
Only the repo-side filenames use the flat `personal.json` / `agerpoint.json`
shape (same idea as `dotfiles/git/agerpoint.gitconfig`).

## Profile routing

| Context | Profile |
| ------- | ------- |
| `agerpoint` | `OPENCODE_APPNAME=opencode-agerpoint` |
| `ussander` | `OPENCODE_APPNAME=opencode-ussander` |
| personal, lolay, nowline, deskhound | default (no marker) |

Inside `~/Projects/agerpoint/` or `~/Projects/ussander/`, the fish context switcher sets
`OPENCODE_APPNAME` automatically. The bare `opencode` wrapper routes by path
when launched from outside the tree (see [`dotfiles/fish/README.md`](../fish/README.md)).

Without the CLI installed, bare `opencode` launches the desktop app via
`open -a OpenCode`.

## Install

```sh
cd ~/Projects/personal/public/dotfiles
make link-opencode
```

Or `make install` (includes git, ghostty, and opencode links).

## One-time auth (per machine)

Credentials live in runtime data dirs — never symlinked or committed:

- Personal: `~/.local/share/opencode/auth.json`
- Agerpoint: `~/.local/share/opencode-agerpoint/auth.json`
- US Sander: `~/.local/share/opencode-ussander/auth.json`

After linking configs, authenticate once per profile:

```sh
opencode auth login
OPENCODE_APPNAME=opencode-agerpoint opencode auth login
OPENCODE_APPNAME=opencode-ussander opencode auth login
```

OAuth (Claude Pro/Max login) is recommended for daily use. Re-run on a new
machine the same way you re-login Claude Code or Grok Build Desktop.

## Optional API key fallback

To use a pay-as-you-go API key instead of (or in addition to) OAuth, add to
the relevant JSON file:

```json
{
  "provider": {
    "anthropic": {
      "options": {
        "apiKey": "{file:~/Projects/personal/private/dotfiles/agerpoint/anthropic-key}"
      }
    }
  }
}
```

If both OAuth and an API key are configured, OpenCode tends to prefer the
API key — omit `apiKey` unless you intentionally want pay-as-you-go billing.

## What not to symlink

- `~/.local/share/opencode/` — auth, sessions, logs (machine-local)
- `~/.local/share/opencode-agerpoint/` — same for agerpoint profile
- `~/.cache/opencode*` — caches and provider packages

Session history under `project/` stays on each machine by design.

## Rollback

Use this section to undo the OpenCode dotfiles integration. Nothing here touches
Cursor, Claude Code, or your other context markers (AWS, gcloud, etc.) except
removing `OPENCODE_APPNAME` from the agerpoint registry.

For an agent doing the rollback, the commits, the files each touched and a
copy-paste prompt are in [rollback-inventory.md](rollback-inventory.md).

### Option A — Stop using OpenCode on this machine (keep repo files)

Reversible. Dotfiles stay in git; you only detach the machine.

**1. Remove config symlinks**

```sh
rm -f ~/.config/opencode/opencode.json
rm -f ~/.config/opencode-agerpoint/opencode.json ~/.config/opencode-ussander/opencode.json
rmdir ~/.config/opencode ~/.config/opencode-agerpoint ~/.config/opencode-ussander 2>/dev/null || true
```

**2. Disable the fish wrapper** (pick one)

- Open a shell where `type opencode` shows the real binary/ nothing, not the
  function — e.g. temporarily `functions -e opencode` in the current session, or
- Revert `65-aliases.apps.fish` from git (Option B step 2) while keeping the
  rest of the repo.

**3. Remove the agerpoint and ussander context markers** (private repo)

Edit `~/Projects/personal/private/dotfiles/fish/conf.d/context-registry.fish`
and delete the `OPENCODE_APPNAME=opencode-agerpoint \` and `OPENCODE_APPNAME=opencode-ussander \` lines (and trim the
OpenCode mention in the header comment if you like). Then:

```sh
context reload   # or open a new fish tab
```

**4. Optional — remove OpenCode app and runtime data**

```sh
# Quit OpenCode first (Cmd+Q)
rm -rf ~/.local/share/opencode ~/.local/share/opencode-agerpoint ~/.local/share/opencode-ussander
rm -rf ~/.cache/opencode ~/.cache/opencode-agerpoint ~/.cache/opencode-ussander
rm -rf ~/Library/Application\ Support/ai.opencode.desktop   # desktop app state
# rm -rf /Applications/OpenCode.app                          # if you installed the .app
# brew uninstall opencode                                    # if you installed the CLI
```

**5. Verify**

```sh
type opencode          # should NOT be a fish function (or command not found)
context show agerpoint # should not list OPENCODE_APPNAME
ls ~/.config/opencode* 2>/dev/null || echo "config symlinks gone"
```

Cursor, Claude, and VS Code wrappers are unchanged.

### Option B — Remove OpenCode from the dotfiles repos (full rollback)

Do Option A first, then revert repo changes (the commits are listed in [rollback-inventory.md](rollback-inventory.md)).

**Public repo** (`~/Projects/personal/public`):

```sh
cd ~/Projects/personal/public
git revert c2e78ff
```

**Private repo** (`~/Projects/personal/private`):

```sh
cd ~/Projects/personal/private
git revert 837956a
```

Open a new fish tab after reverting `65-aliases.apps.fish`.

### Option C — Keep configs, drop fish integration only

If you might return to OpenCode later but want `opencode` out of fish:

1. Option A steps 2–3 only (leave symlinks and JSON files in place).
2. Launch OpenCode from Spotlight or `open -a OpenCode` manually.

### After rollback

- No `make install` change needed unless you removed `link-opencode` from the
  Makefile (Option B); otherwise future `make install` will re-link OpenCode
  configs until you revert the Makefile too.
- OpenCode is **not** part of [`agents/`](../../agents/README.md); no `make
  uninstall` there.
- To try again later: `make link-opencode`, restore fish/registry changes from
  git, `context reload`, auth per [One-time auth](#one-time-auth-per-machine).
