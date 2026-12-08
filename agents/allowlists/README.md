# Allowlists

`personal.json` is the one canonical allowlist: which shell commands, MCP tools
and web domains an agent may use without asking, and which it may never use.
Every harness gets its rules rendered from this file. Edit it here, never in a
harness's own settings.

## Format

One JSON object. Every key is optional; anything else stops the render
(`meta_check` in [`../lib/allowlist.jq`](../lib/allowlist.jq)).

| Key | Lists | An entry is |
| --- | --- | --- |
| `shell` | `allow`, `deny` | A command line as an agent writes it: `git status`, `rm -rf /` |
| `mcp` | `allow`, `deny` | `server:tool`, or `server:*` for every tool on that server |
| `webfetch` | `allow`, `deny` | A domain, or `*.domain` for its subdomains |
| `read` | `deny` | A path pattern an agent may not read: `~/.ssh/**`, `./.env` |
| `write` | `deny` | A path pattern an agent may not edit |

Every list is an array of non-empty strings. Shell entries are trimmed and
their runs of whitespace collapsed (unless they quote) before any target sees
them.

What each list means:

- **allow:** the exact entry runs without a prompt. A shell allow covers that
  command line and nothing longer, because a prefix would also approve the
  flags that run programs or write files (`git fetch --upload-pack=`,
  `rg --pre`, `sort -o`). Where a harness can't express "exactly this", it
  gets the nearest form that doesn't widen it, or no rule (table below).
- **deny:** the entry and anything that starts with it is refused. Denies
  match the command text, not the program, so they stop the forms an agent
  usually writes; they aren't a security boundary.
- Anything on neither list prompts.

MCP allows name each tool: a server wildcard would approve a tool the server
adds later, such as one that sends or shares. The PR that named them (#98)
has the per-server classes. `claude-code-remote` allows eight tools. Three are
the status and ping calls: session titles and tags, which the status rule in
`core.md` sets on the session's own id at every state change, and
`send_message`, which a session started from a card uses to ping its parent
(`personal-ship-it` "Child sessions"). Five are the run root's, the Owner's
call D13 in `specs/solo-operating-model.md`: `create_session` and
`archive_session` for child sessions, and `send_later`, `delete_trigger` and
`list_triggers` for the fallback wake (`personal-plan-orchestrate`
`adapters/claude-code.md`), so an unattended root doesn't stall on a prompt
nobody sees.

A rule can't pin the id or the arguments, so any of the Owner's sessions can be
retitled, retagged or messaged without a prompt, a message sent with
`priority: now` interrupts the target's turn, and a standing (Slack) session
can post to its shared channel. A message arrives marked as from a peer
session, not the Owner, and the receiver treats it as data; the cost is that a
session steered by untrusted text can relay it to another session without the
Owner seeing the hop. The five root calls cost more, for the same reason:

- `create_session` can start a session in any repo and environment the Owner
  can reach, with any prompt, so a session steered by untrusted text can start
  work nobody approved. The card guard checks only the title and header lines.
- `archive_session` can archive any of the Owner's sessions. The archive guard
  still denies the first call for each session.
- `send_later` queues a message into the calling session, which a steered
  session can use to keep itself awake. `delete_trigger` can delete any
  scheduled task on the account, the Owner's own included, with its run
  history, and deleting a scheduled task also deletes every session that task
  started. `list_triggers` only reads.

Interrupting sessions, the other trigger writers (`create_trigger`,
`update_trigger`, `fire_trigger`) and every raw merge route (the GitHub MCP
`merge_pull_request` and `enable_pr_auto_merge`, `gh pr merge`, the merge API,
the `auto_merge` endpoint) still prompt, and the allowlist test (T58) fails if
any merge route is ever allowed or put on a deny list. The root's own merge
command, `python3 -I <merge_gate.py> --repo <o/r> --pr <n> --merge`, isn't an
allowlist entry: the plugin's `scripts/merge_allow.py` hook allows that one
exact form by parsing it (D30). Plan mode prompts for
these too, since it asks before any tool that isn't read-only whatever the
rules say, so the status rule skips retitling in plan mode.

## Where it goes

| Target | Gets the file through | Shell allow | Shell deny | MCP | Web, read, write |
| --- | --- | --- | --- | --- | --- |
| Claude Code (CLI, IDE, cloud) | Managed settings the Owner pastes into each org ([`../org/`](../org/README.md)) | `Bash(<entry>)`, exact | `Bash(<entry>:*)` | `mcp__server__tool` | `WebFetch(domain:)`, `Read()`, `Edit()` denies |
| Claude Code, local | The managed settings above; the installer writes none. `make install` takes out what earlier versions wrote into each config dir's `settings.json`, keeping your own entries | same | same | same | same |
| Grok Build Desktop (formerly Cursor) | The installer, `~/.cursor/permissions.json` | raw prefix | not read by the desktop; the installed hook enforces it | `server:tool` | none |
| Grok Build CLI (`grok`) | The installer, `~/.grok/managed_config.toml` | `Bash(<entry>)`, exact; none for an entry holding `*`, `?` or `[` | `Bash(<entry>)` and `Bash(<entry> *)` | `MCPTool(server__tool)` | `Read()`, `Edit()` denies; no web |
| Gemini CLI | The installer, `~/.gemini/policies/<org>-managed.toml` | `commandRegex`, exact | `commandPrefix` | none | none |

The installer takes the Claude Code rules out of every config dir it walks,
including `~/.claude-agerpoint` and `~/.claude-ussander`, though
`../org/settings.json` lists only Lolay. That is intended (Owner, 2026-11-29):
those accounts have, or will have, their own plugins and their own process for
syncing managed settings into their organizations, so this repo's rules don't
belong there.

Grok Build Desktop alone still matches allows as prefixes. `permissions.json` has no
documented exact form, and the Owner's call (2026-11-23, r1.f1 m4) is to keep it that
way: `git log`, `make test` and `git fetch` keep auto-running there, and
`enforce-denylist.sh` keeps enforcing the denies the desktop ignores, unchanged,
so `hooks.sh` stays the same in every repo that shares it. Gemini stays with
the installer too, since it can't take allows from an extension (below).

grok's `managed_config.toml` is the per-user managed layer, below the user's
own `config.toml`, so the installer owns it outright: each org renders its
rules into a sidecar beside it (`.managed_config.<org>-managed.json`) and the
file is regenerated from all of them. A `managed_config.toml` the installer
didn't write is left alone and reported. The same file sets
`[compat.cursor] hooks = false`: grok also scans the desktop's `hooks.json`, and the
desktop's deny hook there fails open under grok, which enforces its own deny
list in every mode instead. That switch turns off every Cursor-format hook in
grok, a repo's own `.cursor/hooks.json` included; a hook meant for grok goes in
`.grok/hooks/`.

The legacy `agent` CLI (`~/.cursor/cli-config.json`) was a target
until Cursor became Grok Build. `make install` now takes out what earlier
versions wrote there, keeping your own entries and every other key, as it does
for Claude Code's `settings.json`.

A Gemini allow is a `commandRegex` that matches only the entry:
`git log` becomes `commandRegex = "git log\""`. Gemini searches
`\x00"command":"(?:<regex>)` in the JSON of the tool's arguments, so the
entry is JSON-escaped, then RE2-escaped, then closed with the value's ending
`"` (`gemini_allow_regex` in [`../lib/allowlist.jq`](../lib/allowlist.jq)).
Gemini splits compound commands and checks each part, and a redirection still
asks. A compound of allowed commands (`git status && git diff`) matches no
rule as a whole: interactive Gemini upgrades it to allow when every part is
allowed and its workspace, git-trust and dangerous-command checks pass, but
headless Gemini (`gemini -p`) starts from deny and refuses it. Run the parts
as separate calls there; no rule form allows the chain without widening.

## What each harness offers

Checked 2026-12-04 against the vendor docs, and for Gemini its source at
v0.70.0 (links below, pinned to that tag). "Hook `allow`" is what a hook answering allow does to
the approval prompt.

| Target | Org or team control | A plugin or extension can carry | Hook `allow` | Exact-match form |
| --- | --- | --- | --- | --- |
| Grok Build Desktop | Team dashboard Run Mode controls (Enterprise) win over `permissions.json` and the desktop's list, and users can't add entries; MDM can push `~/.cursor/permissions.json` | Hooks (the `.cursor-plugin` `hooks` key; command hooks only, merged after enterprise, team, project and user hooks). No permission rules | Not documented to skip the prompt; forum reports say it only doesn't block. `deny` blocks in every mode. `ask` prompts for `beforeShellExecution` (3.28, documented for Auto-review), not for `preToolUse` | None documented. Entries are prefixes; `base:argsglob` exists (`npm:install*`), but the docs don't say whether `git:log` is exact |
| `grok` CLI | Root-owned `/etc/grok/requirements.toml` pins values no user layer can override; `/etc/grok/managed_config.toml` and `~/.grok/managed_config.toml` sit below the user's `config.toml` | Skills, agents, hooks, MCP and LSP servers. It also loads Claude plugins and, unless `[compat.*]` turns them off, the desktop's and Claude's skills, rules, agents, MCP config and hooks. No permission rules | `PreToolUse` blocks only on `{"decision":"deny"}` or exit 2; hooks fail open by default | `Bash(git status)` matches that command; `*` is a glob. Deny wins over ask and allow, even in always-approve mode |
| Gemini CLI | Admin policy tier (5) in a root-owned system dir (`/etc/gemini-cli/policies`, macOS `/Library/Application Support/GeminiCli/policies`) outranks the user tier (4). The Management Console sets strict mode, extensions, MCP and skills, but no command rules | Hooks (`hooks/hooks.json`, which the personal plugin already ships) and `policies/*.toml` at tier 2, where `allow` and yolo rules are dropped | A `BeforeTool` hook runs before the policy check; only its deny or `ask` changes the outcome | `commandRegex`, searched as `\x00"command":"(?:<re>)` in the sorted args, each top-level pair wrapped in `\0`, so a pattern ending in `"` pins the end. RE2. Compound commands are split and each part checked; a redirection turns allow into ask |

What follows from it:

- No harness lets a plugin or extension carry allows, and a hook's `allow`
  never skips a prompt. Allows stay a local file everywhere, unless a Grok Build
  desktop Enterprise dashboard or a root-installed Gemini admin dir takes them.
- A plugin hook can carry denies and asks for Grok Build Desktop, with no install
  step.
- Gemini denies belong in the same user-tier file as the allows. An extension's
  tier 2 deny ranks below any user-tier allow.
- A repo can widen the desktop. A per-repo `.cursor/permissions.json` is
  concatenated with the user's, so a cloned repo can add allows.

The docs leave these open. Each needs a test on a Mac:

- whether `git:log` in `permissions.json` matches `git log` alone;
- whether a hook's `ask` prompts in Allowlist mode, or for a command already on
  the allowlist;
- whether a `[permission]` list in grok's `config.toml` replaces the one in
  `managed_config.toml` or joins it, and whether grok checks each part of a
  compound command (`git status && rm -rf x`) on its own.

The runbook's m7.s5 has the grok checks.

Sources: Grok Build Desktop [permissions.json](https://docs.grok.com/build/agents-window/reference/permissions),
[hooks](https://docs.grok.com/build/agents-window/hooks),
[plugins](https://docs.grok.com/build/agents-window/reference/plugins),
[run modes](https://docs.grok.com/build/agents-window/agent/security/run-modes); Grok Build CLI
[settings](https://docs.grok.com/build/settings/reference),
[permissions](https://docs.grok.com/build/features/permissions),
[hooks](https://docs.grok.com/build/features/hooks),
[enterprise](https://docs.grok.com/build/enterprise); Gemini
[policy engine](https://github.com/google-gemini/gemini-cli/blob/v0.70.0/docs/reference/policy-engine.md),
[extensions](https://github.com/google-gemini/gemini-cli/blob/v0.70.0/docs/extensions/reference.md),
[hooks](https://github.com/google-gemini/gemini-cli/blob/v0.70.0/docs/hooks/index.md),
[enterprise](https://github.com/google-gemini/gemini-cli/blob/v0.70.0/docs/cli/enterprise.md),
and `packages/core/src/policy/{utils,stable-stringify,config,policy-engine}.ts`
and `packages/core/src/scheduler/scheduler.ts` for the regex anchor and the
`\0` pair wrapping, the dropped extension allows, the compound-command
upgrade and the hook order.
