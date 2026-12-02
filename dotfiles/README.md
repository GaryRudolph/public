# Dotfiles

My shell, git, terminal and editor config, kept here and symlinked into
place on each machine.

## Install

`make -C dotfiles install` runs the managed targets, all idempotent:

- `link-git`: links `git/*.gitconfig` into `~/.config/git/`
- `link-ghostty`: links `ghostty/config` into `~/.config/ghostty/` (backs up an existing file to `config.bak`)
- `link-opencode`: links the three `opencode/*.json` profiles into `~/.config/opencode*/`

`make -C dotfiles help` lists them. Everything else (fish, `gitconfig`,
`zshrc`, `exrc`) I still link by hand, per [fish/README.md](fish/README.md)
and [git/README.md](git/README.md).

## What's here

- [fish](fish/README.md): my current shell. Public config in the standard `~/.config/fish/` layout, with per-host files and an optional private layer.
- [git](git/README.md): commit email picked by directory per org.
- [opencode](opencode/README.md): one OpenCode profile per account.
- `ghostty/config`: Ghostty terminal settings (quick terminal, fish shell integration).
- `gitconfig`: base git config with my identity and the per-directory `includeIf` routing to the `git/` fragments.
- `exrc`: three `vi` settings (`showmode`, `tabstop=4`, `ruler`).
- `zshrc`: my legacy zsh config, from before fish. Fish is a translation of it.
- `zshrc-<host>`: per-machine environment exports (Java, Android, Maven and tool paths), named by the machine's short hostname; only `dollie` has one today. `zshrc` sources the one matching `hostname -s` automatically, then `~/.zshrc-local` for anything that stays out of git, as fish does with `fish/host/<hostname>.fish`.
