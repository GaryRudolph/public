# OpenCode rollback inventory

For an agent rolling back the OpenCode dotfiles integration. The person-facing
steps are in [README.md](README.md#rollback).

**Rollback commits** (one per repo — revert these to undo all OpenCode dotfiles work):

| Repo | Commit | Message |
| ---- | ------ | ------- |
| `~/Projects/personal/public` | [`c2e78ff`](https://github.com/GaryRudolph/public/commit/c2e78ff) | `feat(dotfiles): add OpenCode multi-profile setup` |
| `~/Projects/personal/private` | [`837956a`](https://github.com/GaryRudolph/private/commit/837956a) | `feat(fish): set OPENCODE_APPNAME for agerpoint context` |

Parent before OpenCode (if you need pre-change baselines): public `3c97e60`, private `24c727b`.

If later commits only touch `dotfiles/opencode/README.md` or this file, revert those first (newest first), then `c2e78ff`.

## Public repo — `~/Projects/personal/public` (`c2e78ff`)

| Path | Status | Notes |
| ---- | ------ | ----- |
| `dotfiles/opencode/personal.json` | **added** | minimal `$schema` only |
| `dotfiles/opencode/agerpoint.json` | **added** | minimal `$schema` only |
| `dotfiles/opencode/README.md` | **added** | install + this rollback doc |
| `dotfiles/Makefile` | **modified** | `link-opencode` target; wired into `install` |
| `dotfiles/fish/conf.d/65-aliases.apps.fish` | **modified** | `_opencode_launch_desktop`, `opencode` function |
| `dotfiles/fish/README.md` | **modified** | OpenCode routing paragraph |
| `setup/mac.md` (now `setup/mac/README.md`) | **modified** | OpenCode install bullets |

## Private repo — `~/Projects/personal/private` (`837956a`)

| Path | Status | Notes |
| ---- | ------ | ----- |
| `dotfiles/fish/conf.d/context-registry.fish` | **modified** | `OPENCODE_APPNAME=opencode-agerpoint` on agerpoint |

## Machine-local only (not in git)

| Path | Created by |
| ---- | ---------- |
| `~/.config/opencode/opencode.json` | `make link-opencode` → `personal.json` |
| `~/.config/opencode-agerpoint/opencode.json` | `make link-opencode` → `agerpoint.json` |
| `~/.local/share/opencode/` | OpenCode auth/sessions (optional delete) |
| `~/.local/share/opencode-agerpoint/` | same for agerpoint profile |
| `~/.cache/opencode*` | caches |
| `/Applications/OpenCode.app` | manual install (optional delete) |

## Agent handoff (copy-paste)

```text
Roll back the OpenCode dotfiles integration.

Repos (one revert each; revert any later README-only commits on public first):
  cd ~/Projects/personal/public && git revert c2e78ff
  cd ~/Projects/personal/private && git revert 837956a

Machine:
  rm -f ~/.config/opencode/opencode.json ~/.config/opencode-agerpoint/opencode.json
  rmdir ~/.config/opencode ~/.config/opencode-agerpoint 2>/dev/null || true
  context reload   # or new fish tab

Do NOT touch cursor/claude/code wrappers or other context markers (AWS, gcloud, etc.).
Optional: remove ~/.local/share/opencode*, ~/.cache/opencode*, OpenCode.app.

Full instructions: ~/Projects/personal/public/dotfiles/opencode/README.md#rollback
Commits: public c2e78ff, private 837956a
```

Or inspect what those commits changed:

```sh
git -C ~/Projects/personal/public show c2e78ff --stat
git -C ~/Projects/personal/private show 837956a --stat
```
