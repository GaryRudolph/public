Cursor became Grok Build on 2026-11-30. The desktop app (formerly Cursor) still reads `~/.cursor`, the terminal app is `grok` with its own `~/.grok`, and the legacy `agent` CLI is gone. GaryRudolph/public#158 moved the installer over; the docs and skills still said "Cursor" throughout, linked cursor.com pages that now 308 to docs.grok.com, and told agents to run `agent --list-models` and `agent -p`, which no longer exist. The fish `cursor` function called a CLI that the deleted Cursor.app installed.

This renames the prose (Grok Build desktop, `grok`, the legacy `agent` CLI), repoints every cursor.com/docs link, rechecks the orchestration docs against `grok` 2.0.9, and replaces the `cursor` fish function with `grok-build`. Identifiers that name the `.cursor` directory stay: `CURSOR_DATA_HOME`, `CURSOR_MODE`, `.cursor-plugin`, `cursor/rules/`, `cursor_ide`, and the plan's `harness=cursor` token (it now names the desktop).

## Before and after

| | Before | After |
| --- | --- | --- |
| Orchestrate detection in `grok` | Assumes `spawn_subagent`; `grok` 2.x can show Cursor's `Task`, so it could match the desktop's step | `GROK_AGENT` (exported by `grok` to every command) is checked first; `grok` goes to the passive driver |
| Model IDs | `agent --list-models` | the desktop's model picker; `grok models` |
| `grok` token usage | `grok usage "$GROK_SESSION_ID"` (that variable exists only in hooks) | `grok usage <id>` with the id from `grok sessions list`, or `grok -p --output-format json` |
| Desktop billing | Two pools, Cursor Models and Other Models | One weekly included pool; third-party models at list price on Premium and above (two pools only on legacy plans) |
| Fish launcher | `cursor` → `cursor` CLI | `grok-build` → the bundle's `grok-build` CLI (PATH, else `/Applications/Grok Build.app/Contents/Resources/app/bin/grok-build`) |
| Allowlist | `cursor --version`, `cursor --help` | `grok-build --version`, `grok-build --help` |

## Review guide

Review tier: [check]
Blast radius: docs and skills agents read, plus one fish function and two allows on the Owner's Mac; nothing in the installer's code paths changes. Revert restores everything.
Review time: ~20 min

1. [check] [`personal-plan-orchestrate/SKILL.md`]({U}#diff-59530c5acc8379e031c4a06910fa36cd48f528b5d13b9850630d9ef0485cf94f) "Detection": the `GROK_AGENT` check comes before the desktop's `Task` check, and the renumbered steps still read in order
2. [check] [`plan-execution.md`]({U}#diff-e60c1d503447fa58c5d17cc350a5335d5c12bf1a5be635b6c17c97c284cf7b4e) "Model picker" through "Token accounting": the billing bullet, the `grok` usage row and source 2 match the cited docs
3. [check] [`65-aliases.apps.fish`]({U}#diff-06669be6d957d8bd473ce8b48695d0c848f4c311eb21bcda276cd86ab27294a0): `env` runs the binary, so the function can't call itself; [`personal.json`]({U}#diff-aa0ab1641187d66fc9efb431996dceea054aeb8897a07cb1544f377efeb130a0) swaps two read-only allows one for one
4. [skim] the rename: [`agents/README.md`]({U}#diff-80ec9f41ff856af706ce4d5c9108b82e563d1c76257e4260403dd81ee7b5efc6), [`allowlists/README.md`]({U}#diff-1b44a51721715fc3d873af0ac12437385ef8ea146f1abd0fb14de5e6bed45118) (re-dated 2026-12-04 against the desktop docs), [`maintaining.md`]({U}#diff-aad4bb4da3aef912a137902e78c539278b74c6815002faa0623cfdf56ae9ef88), [`adapters/grok-build-desktop.md`]({U}#diff-e55eb20c1aeb4acd1755643ce6c029c954aa39d9681f8d742e0ab6cb70beb643) (renamed from `cursor.md`), [`kickoff.md`]({U}#diff-f1209843a7d638c2d3357e17207c27dc4dafcfca2046c42aeb5f2103de0c6028), [`personal-plan-model-tiers`]({U}#diff-d8d197c7dffa9f28fc0390537498ac0987b4838bb6074bf0a98c2144c82f9d72), [`setup/mac/README.md`]({U}#diff-2189f97fb90328512efbc2cce7096f773cd86f882443ffa73f02e94f907bb3aa), [`dotfiles/fish/README.md`]({U}#diff-a435f8cd45195343642412b0c74037517ff2f728d35412ae8addfdf2ec350ee7), and the remaining READMEs and specs
5. [skip] [`personal-core.mdc`]({U}#diff-39a8d78a12609c027a769b918fbe42135cdb4da5ab7deaa55bb03bb12d504a79) (`make -C agents cursor-core-rule`), [`claude-managed-settings.json`]({U}#diff-390b8a7e096245364c15f501c17e92aaa6a40bc2ccde9715190593bcf9058379) (`make -C agents/org render`)

## Validation

- `make -C agents -j4 -O validate test` on Linux after rebasing on main: pass
- Every new docs.grok.com link: HTTP 200; each old cursor.com/docs link 308s to the one that replaced it
- `grok` facts: its public docs plus the strings in the `grok` 2.0.9 linux-x86_64 binary (checksum verified, not run), which embeds its manual
- Fish function: not run (no fish on the runner); not tried on a Mac with Grok Build installed
- `grok` detection and usage commands: not run (no signed-in `grok` here)

## Rollback

Revert the squash commit. On the Mac, `exec fish` picks the old function back up; `make install` re-renders the allowlists.

<details>
<summary>[check] What the grok 2.0.9 binary says</summary>

- `spawn_subagent` takes `prompt`, `description`, `run_in_background`, `isolation`, `resume_from`, `cwd`, and an optional `model` (hidden when `subagent_model_inheritance` is on and every picker model is xAI's). No effort: that comes from an agent file, persona or role.
- Two routes: the "shell" route (`workflow` tool, Rhai) and the "daemon" route (Cursor's harness, `Execute` for JS workflows, children started "with Task"). The public workflow docs describe the daemon route.
- Every command shell gets `export GROK_AGENT=1`. `GROK_SESSION_ID` is injected only into hook processes.
- `grok usage <session-id>` prints JSON with `sessionId`, `updatedAt`, `session`, `turns`. Headless JSON `usage.inputTokens` is uncached, next to `cacheReadTokens`, `cacheWriteTokens`, `outputTokens`.
- `grok-build` in `config.toml` is the default agent's name, not a model.

</details>

<details>
<summary>Decisions</summary>

- No `grok` orchestrate adapter: `spawn_subagent` takes a model and JS workflows set one per agent, so one is possible, but nothing can test it here. A follow-up card proposes it.
- The launcher runs the bundle's CLI through `env (_context_clean_env)`, as `cursor` did. The Owner listed `Contents/Resources/app/bin`: `code`, `code-tunnel`, `cursor`, `cursor-tunnel`, `grok-build`.
- `specs/reviews/**` and the phase-1 report keep "Cursor": they're dated records.

</details>

https://claude.ai/code/session_01BNKwNaiTNekmX6RA1TrzPo

Assisted-by: Claude Code
