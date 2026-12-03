Cursor became Grok Build on 2026-11-30. The desktop app (formerly Cursor) still reads `~/.cursor`, so the allowlist and deny hook this repo installs there keep working. But the terminal side split in two. The old `agent` CLI still runs, yet its permissions doc is gone, so the `Shell(<base>:<args>)` rules the installer writes into `~/.cursor/cli-config.json` now rest on an undocumented format (review finding r2.f15 asked whether they match exactly). Its successor, the Grok Build TUI (`grok`), keeps its own `~/.grok` and reads none of what the installer writes: no allows, no denies, and no core standards, since it skips `.mdc` rules and never walks up to `~/AGENTS.md`. Worse, `grok` also scans Cursor's `hooks.json`, where the desktop deny hook gets input in a format it doesn't parse and so lets every command through.

This drops the `agent` CLI target, makes `grok` a full install target, and corrects `core.md`, which said "Cursor runs no plugin hooks" (the desktop does; the personal plugin just gives it none). Plan: `specs/handoffs/plan-grok-build-lantern.md`, removed before this is marked ready; a second PR renames the remaining Cursor prose.

## Before and after

| Harness, file | Before | After |
| --- | --- | --- |
| Desktop, `~/.cursor/permissions.json` + deny hook | rendered | unchanged |
| `agent` CLI, `~/.cursor/cli-config.json` | `Shell()`/`Mcp()` allows and denies | ours taken out once (yours kept); never written again |
| `grok`, `~/.grok/managed_config.toml` | nothing | exact `Bash()` allows, denies, `MCPTool()`; `[compat.cursor] hooks = false` |
| `grok`, `~/.grok/AGENTS.md` | nothing | the core, inlined (`GROK_MODE=home`) |
| Allowlist scout | `cursor_ide`, `cursor_cli`, `claude`, `gemini` | `cursor_ide`, `grok`, `claude`, `gemini` |

## Review guide

Review tier: [study] [security], because it changes what `grok` auto-approves and denies.
Blast radius: the Owner's Mac (and WSL's Windows side) on the next `make install`; every write is backed up to `.history/`, and uninstall removes it.
Review time: ~30 min (the scout harness, items 5 and 9, could split out if that's too long)

1. [study] [`agents/lib/allowlist.jq`](LINK#diff-471573eb272131741df7032f31a4fd022a6c4e53c614835bbdcaa17d0604e9a2): an allow is only ever the exact command; a deny covers the command and the command with arguments, never a neighbor (`sudo` vs `sudoedit`)
2. [study] [`agents/lib/allowlists.sh`](LINK#diff-4e5964bcd418ec0b78ed29d961f19d9e5277a6784e224c5faabe9090e9db6d9e) (the "Grok Build TUI" section): a `managed_config.toml` without our header is never written over; two orgs' sidecars union; uninstall re-renders without ours
3. [check] same file, "Retired targets": `cli-config.json` cleanup reuses the Claude `settings.json` code path unchanged, only parametrized by stem
4. [check] [`agents/lib/allowlists-test.sh`](LINK#diff-6173c3c7684e5cbe52650c479a0c7f4335af0fcccbe2523e982cd5ce4a366545): T53 (cleanup keeps the user's and a peer's entries) and T54 to T57 (grok forms, two orgs, foreign file, restore) assert the claims above; every runner pins `GROK_DATA_HOME` to the sandbox
5. [check] [`render.py`](LINK#diff-6c402bd1d7488e9056af990a1cbdd2ad0fdb21c26bd3ccc06d79608ccba209d2), [`scan.py`](LINK#diff-f3dd3193617cf699f178a55dc31c43feb318a8a6d9298f0be32ea5f73a4bb9c1): the scout only appends to a repo's `.grok/config.toml`, refuses an inline `rules = [...]` or bad TOML, and writes no glob
6. [check] [`agents/lib/blocks.sh`](LINK#diff-739ae1aca1ada5962cab9786a9f8ad015186f472e05fa9e8e31cac94c09feed4), [`agents/Makefile`](LINK#diff-f636515ed16c6c062d2e31157b8ff5e38dd1fb03ce19f1dcc0cf5c4441b9d4ee): `GROK_MODE` behaves like the other modes; `GROK_DATA_HOME` reaches the installer
7. [skim] [`core.md`](LINK#diff-c1e2d2bf9b7fab8b83d3edd958794a2bf08b42577e5266e9ccf8a9673588c443): the one corrected sentence (`personal-core.mdc` is regenerated from it)
8. [skim] [`agents/allowlists/README.md`](LINK#diff-1b44a51721715fc3d873af0ac12437385ef8ea146f1abd0fb14de5e6bed45118), [`agents/README.md`](LINK#diff-80ec9f41ff856af706ce4d5c9108b82e563d1c76257e4260403dd81ee7b5efc6), [`agents/runbook.md`](LINK#diff-397a2ef4aea9aaf65ae3439f911db4dc92d3006528b0c0477a05f8953b941d30) (new m7.s5), [`enforce-denylist.sh`](LINK#diff-e272933772c7c2203e67e55053f2c533bc08847a01ea6a0a55403ad1be9cc387) (header only)
9. [skim] [scout `reference.md`](LINK#diff-cffe8a3546fa098f9bd7883c4f7c1453dab3d0afea926162ad3f37e6a5289164), [`test_render_scan.py`](LINK#diff-1a8dc52bb8472ea43bf380a22a5fa084dcd4421662bfffe4dc0107149f7140d0), [`blocks-test.sh`](LINK#diff-da8f4745ea7c77f2f4634cd7e269e1e39d307919ed75ef89accb6470606fa1f1), [`roundtrip-test.sh`](LINK#diff-1591b9ba2f9ccaeef21634ab01ee692d8a572f0cfd29f69d8e811fd326d15a5f), [`test-allowlist-scout.sh`](LINK#diff-78fd2d47ecafd3fb17bef3948d314282745374339b7b2c158f8fecfff1644460), [r2 findings](LINK#diff-13fa2fe29f021843febde3ee7e798314e6409c82d15cdc7a3167d85e8d926d4c) (r2.f15 fixed)
10. [skip] [`personal-core.mdc`](LINK#diff-39a8d78a12609c027a769b918fbe42135cdb4da5ab7deaa55bb03bb12d504a79) (`make -C agents cursor-core-rule`)

## Validation

- `make -C agents validate test` on Linux, after rebasing on main: pass
- The real `personal.json` installed into a temp home: `managed_config.toml` parses with `tomllib`, 394 rules; a second org and both uninstalls behave
- On a Mac with `grok` signed in: not run (none here). The runbook's m7.s5 lists the checks: `grok inspect` lists `~/.grok/AGENTS.md`, `/hooks` shows no Cursor hook, `git status -s` prompts, `git push --force` is refused

## Rollback

Revert the squash commit and run `make install`: it rewrites `permissions.json` as before, and `make uninstall` before the revert removes `managed_config.toml` and the `~/.grok/AGENTS.md` block. The `cli-config.json` cleanup isn't undone by a revert; its pre-cleanup copy is `~/.cursor/.history/cli-config.json.1`.

<details open>
<summary>[study] Security: what grok auto-approves and denies</summary>

| Meta entry | `grok` rule | Why |
| --- | --- | --- |
| allow `git status` | `Bash(git status)` | no glob, so only that command |
| allow `make test*` | none | a glob would approve more than the entry |
| deny `sudo` | `Bash(sudo)`, `Bash(sudo *)` | blocks `sudo rm`, not `sudoedit` |
| deny `rm -rf /*` | `Bash(rm -rf /*)` | already ends in `*` |
| mcp `notion:notion-search` | `MCPTool(notion__notion-search)` | named tool, no server wildcard |
| read deny `~/.ssh/**` | `Read(~/.ssh/**)` | as Claude Code's |

grok evaluates deny before ask before allow, and applies deny even in always-approve mode, so it needs no hook. Two things the docs leave open, both in the runbook's checks: whether a `[permission]` list in the user's own `config.toml` replaces the managed one or joins it, and whether a compound command (`git status && rm -rf x`) is checked per part.

</details>

<details>
<summary>[check] Files the installer now owns</summary>

`~/.grok/managed_config.toml` is grok's per-user managed layer, below `~/.grok/config.toml`, which the installer never touches. Each org writes `.managed_config.<org>-managed.json` beside it and the TOML is regenerated from all of them, so agerpoint and personal can share it. A file without the installer's first-line header (written by hand, or an admin's) is left alone and listed under "conflicts". An empty `~/.grok` the installer created is removed on uninstall.

</details>

<details>
<summary>Decisions</summary>

- `managed_config.toml`, not a managed section inside `config.toml` (Owner, 2026-12-03): no parsing or rewriting of a file the Owner edits; the cost is the replace-or-join question above.
- No grok deny hook: grok enforces its own denies in every mode, unlike the desktop, which ignores `terminalDenylist`.
- `GROK_MODE=home` by default: grok may also run the Claude plugin's SessionStart hook; if the canary arrives twice, `GROK_MODE := plugin` drops the block.
- Web fetch rules aren't rendered for grok: its `WebFetch` pattern syntax isn't documented.
- The scout scripts' Agerpoint copy (kept byte-identical elsewhere) now differs and needs the same change there.

</details>

Assisted-by: Claude Code
