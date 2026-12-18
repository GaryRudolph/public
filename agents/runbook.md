# Runbook: standards and skills on every agent

One-time setup that gets `personal` standards and skills into every surface
the Owner uses. Background and design:
[`../specs/agent-distribution.md`](../specs/agent-distribution.md).

Do the milestones in order. m2 has to come before m3: m3's `make install`
removes the old Claude pieces (the `~/.claude/CLAUDE.md` block and the
`~/.claude/skills` symlinks), which is only safe once the plugin is on the
account.

| Surface | What you change | Milestone |
| --- | --- | --- |
| claude.ai account (chat, Cowork, synced Claude Code) | Add the marketplace, install `personal` | m2 |
| Claude Code on the Mac | Version, sign-in, local marketplace, `make install` | m3 |
| Self-hosted runner | Nothing, or an optional fallback file | m4 |
| Claude Code cloud sessions | Nothing | m5 |
| Team organization (optional) | Org plugin sync or managed `claudeMd` | m6 |
| Codex, Grok Build Desktop, Gemini CLI, Muse Code | Nothing on the Mac; their plugin or extension elsewhere | m7 |

### m1 - Merge the repo change

#### s1 - Review and merge

Review the branch `claude/standards-skills-evaluation-0lf34z` and merge it
to `main`. Synced surfaces read `main` only.

#### s2 - Pull on the Mac

```bash
cd ~/Projects/personal/public && git pull
make -C agents validate test
```

### m2 - claude.ai account

These settings travel with the account, so they cover chat, Cowork, and
every Claude Code session you sign in to, including cloud and the runner.

#### s1 - Confirm Skills is on for the organization

As Team Owner: **Organization settings > Capabilities**, turn **Skills** on.
When Skills is off, plugins don't sync either.

#### s2 - Check the marketplace restrictions

In **Admin settings > Claude Code > Managed settings**, make sure
`strictKnownMarketplaces` (if set) includes `GaryRudolph/public` and
`blockedMarketplaces` doesn't list it. If neither is set, skip this step.

#### s3 - Add the marketplace to your account

In claude.ai or the desktop app: **Customize > Plugins > Add > add
marketplace from GitHub**, then enter `GaryRudolph/public`. Public GitHub
repos are allowed for marketplaces you add yourself. Auto-update is on by
default for marketplaces added this way.

#### s4 - Install the plugins on the account

- Install **`personal`**. This is the one that has to be on the account.
  Besides skills it now carries pieces only Claude Code uses, named in the
  Claude manifest: one agent (`plan-worker`) and
  `hooks/claude-hooks.json` with five `PreToolUse` hooks (six entries) and a
  `Stop` hook.
  The worker guard, `worker_guard.py` on `Bash` as its own
  entry, keeps the plan workers from outward commands such as `git push` or the repo's own publish, release and
  deploy scripts without their dry-run form; its write-tool entry runs the same
  script on the 25 GitHub write tools of any `mcp__*` server (merge,
  auto-merge, push, PR and issue edits, comments, reviews and review threads,
  Copilot hand-offs, workflow runs) and denies them for a plan worker; it is for
  `personal-plan-orchestrate`, and the other tools ignore it. The PR-body guard,
  `pr_body_guard.py` on `Bash` and MCP `create_pull_request`, denies
  creating a PR whose body has no `## Review guide` heading or
  `Review tier:` line, or no `## Before and after` heading or `Trade-off:`
  line when the tier is `[study]` or `[check]`, or, at those tiers, no image, `Images:` line or
  `not rendered:` line when the PR's diff changes a path a person may look
  at (`personal-review-guide`); `PERSONAL_REVIEW_GUIDE=0` in the
  environment turns it off.
  The card guard, `card_guard.py` on `spawn_task` and the cloud `create_session`,
  denies a card or session whose title has no tier tag or whose prompt has no
  `Model:` or `Preflight:` line;
  `PERSONAL_CARD_GUARD=0` turns it off. The archive guard, `archive_guard.py` on
  the cloud `archive_session`, denies the first archive of each session
  with `personal-plan-orchestrate`'s archive check as the reason (work in
  the milestone file, or outside a run its PR merged or its report read; no
  open PR, no live child), and denies a session's own
  archive while its tree has uncommitted or unpushed work;
  `PERSONAL_ARCHIVE_GUARD=0` turns it off.
  The merge allow hook, `merge_allow.py` on `Bash`, lets the root's one merge command
  (`python3 -I <this plugin's merge_gate.py> --repo <o/r> --pr <n> --merge`)
  through without a prompt and says nothing about any other command or any
  subagent's call; `PERSONAL_MERGE_ALLOW=0` turns it off.
  The `Stop` hook, `title_guard.py`, blocks a stop once when the session's
  title and the turn's last status line lead with different emoji, or the
  title was never set; `PERSONAL_TITLE_GUARD=0` turns it off.
- **Permissions for orchestrate.** The root's privileged calls
  (`create_session`, `archive_session`, `send_later` and the merge inside
  `merge_gate.py --merge`) don't raise a prompt on an account with the
  allowlist: `create_session`, `archive_session` and `send_later` are on it
  (D13), and the merge command passes through `merge_allow.py`. Without the
  allowlist or the hook each one may raise a prompt, and whether to allow
  them is the Owner's call. A headless run (`claude -p`, the SDK) has no one to
  answer, so a call it doesn't allow is denied and the run falls back as the
  adapter says. Allow `git add`, `git commit`, `git push` and the repo's test
  commands there, and leave `gh pr`, tag and deploy commands out.
  `plugins/personal/skills/personal-plan-orchestrate/adapters/claude-code.md`
  "Permissions" has the rest.
- Leave **`workstation`** off the account and install it locally in m3.s4,
  so cloud and runner sessions don't carry a Mac-only skill description.
  The whisper skills Cowork runs live in the notes repo (see their
  `COWORK.md` there).

#### s5 - Optional: a nudge for chat

Chat doesn't run hooks, so the always-on core isn't injected there. If you
want coding chats to reach for it without being asked, add a line under
**Settings > Profile > personal preferences**, for example: "For coding,
specs, commits, or reviews, use my personal-standards skill."

### m3 - Claude Code on the Mac

#### s1 - Update Claude Code

```bash
claude update && claude --version     # need 2.1.273 or later for plugin sync
```

#### s2 - Refresh the sign-in

If you last signed in on an older version, run `/login` once so the token
covers plugin sync.

#### s3 - Check user settings

In `~/.claude/settings.json` (and the `settings.json` in each other config dir
you run Claude Code from), make sure `syncClaudeAiPlugins` isn't set to
`false`. No other user-settings change is needed.

#### s4 - Add the local marketplace for live edits

The synced copy tracks `main`. For edits that take effect without a push,
install from the working tree. A marketplace plugin outranks a synced one
with the same name, so the two don't load twice.

```bash
claude plugin marketplace add ~/Projects/personal/public
claude plugin install personal@personal --scope user
claude plugin install workstation@personal --scope user
```

These commands act on one config dir, whichever `CLAUDE_CONFIG_DIR` points
at (`~/.claude` when it's unset). To register the marketplace in every dir
in `CLAUDE_CONFIG_DIRS` instead (s5 sets it), run
`make install-local-marketplace` in `agents/`; it repeats the same steps per
dir with `CLAUDE_CONFIG_DIR` set to it.

A marketplace added from a local directory loads plugins in place: edits
apply at the next session start, or after `/reload-plugins`.

#### s5 - Re-run the installer

```bash
cd ~/Projects/personal/public/agents
make dry-run      # expect: Claude block and ~/.claude/skills links removed,
                  #         ~/.agents/skills links added
make install
make status       # modes line first; ~/.claude/CLAUDE.md "no personal block (plugin mode)"
```

`CLAUDE_MODE` defaults to `plugin`, so this install removes what the
installer writes for Claude Code in `home` mode: the `~/.claude/CLAUDE.md`
block and the `~/.claude/skills` symlinks, including any still pointing at
the old `agents/skills/`. Anything else in those places is left alone.
From then on, Claude Code on the Mac gets the core the same way cloud and
the runner do, from the plugin's hook. With the local marketplace from s4,
that hook reads your working tree, so edits still apply without a push.

The other tools stay on `home` until you move them (m7). Each tool has a
mode: `CLAUDE_MODE`, `CODEX_MODE`, `GEMINI_MODE`, `CURSOR_MODE`, `GROK_MODE`, each `home` or
`plugin`. Set per-machine choices in `agents/local.mk`, which git ignores,
so a plain `make install` keeps honoring them:

```make
# agents/local.mk
CODEX_MODE := plugin
```

If your Claude Code sessions run from a config dir other than `~/.claude`
(`CLAUDE_CONFIG_DIR` set by a shell function or an app launcher), list every
dir in `CLAUDE_CONFIG_DIRS`. Colon-separated absolute paths (a space in a path
is fine); the default is `~/.claude`. Match what your routing actually sets: the
fish `claude` function in `dotfiles/fish/conf.d/65-aliases.apps.fish` and the
launchers in `macos-launchers/apps/claude.applescript` use
`~/.claude-lolay` (the default) and `~/.claude-agerpoint` inside Agerpoint
work, plus `~/.claude-<slug>` for each launcher profile.

```make
# agents/local.mk
CLAUDE_CONFIG_DIRS := $(HOME)/.claude-lolay:$(HOME)/.claude-agerpoint
```

Or export it from the shell instead, which the Makefile reads when `local.mk`
doesn't set it. `dotfiles/fish/conf.d/65-aliases.apps.fish` and
`dotfiles/zshrc` do that next to the routing, and the allowlist scout reads
the same exported list (plus the session's own `CLAUDE_CONFIG_DIR`), so in
those shells `local.mk` needs no copy. A shell without the export falls back
to `~/.claude`. The agents tests unset it, so they never touch the real dirs:

```fish
set -gx CLAUDE_CONFIG_DIRS "$HOME/.claude-lolay:$HOME/.claude-agerpoint"
```

Every Claude target loops over the list, and each dir keeps its own
`CLAUDE.md` block, skills and commands links, and local marketplace and plugin
installs. The allowlist isn't one of them any more (s6).
`make install` and `make uninstall` handle all of them together. `make status`
starts with the managed dirs and names any other `~/.claude*` directory it
finds (`? not managed`), which is the sign the list is missing a profile, and
says so when such a dir still holds our files (a dir dropped from the list
after an install; list it again and run `make uninstall` to clear it).
Nothing is ever written to a dir that isn't listed.
`CLAUDE_HOME`, `CLAUDE_DATA_HOME`, `CLAUDE_SKILLS_HOME` and `CLAUDE_COMMANDS_HOME`
no longer exist; `make` stops with an error if `local.mk` still sets one.

#### s6 - Check the allowlist moved to managed settings

Claude Code gets its permission rules as org managed settings
([`org/README.md`](org/README.md)), not from the installer. On a Mac an
earlier version installed, `make install` takes them back out of each config
dir's `settings.json`: the entries recorded in its
`.settings.personal-managed.json` sidecar go, your own entries and every other
key stay, the file is backed up to `.history/settings.json.<N>` first, and the
sidecars are deleted.

```bash
make dry-run-allowlists     # expect: settings.json "would remove <N> personal entries",
                            #   or "would remove (only held personal entries)", and its sidecars
make install
test -f ~/.claude/settings.json && jq '.permissions' ~/.claude/settings.json   # only your own rules; no output if it held only ours
make status-allowlists      # no settings.json line: nothing left to clear
```

Then open a session and run `/permissions`: the rules are still listed, now
from the managed settings. A second `make install` doesn't touch
`settings.json`.

#### s7 - Verify

```bash
claude plugin list        # personal@personal enabled; personal@synced "not loaded" (shadowed)
```

In a new session, ask "What is the personal canary phrase?" and
"Which personal- skills do you have?" Expect
`personal-public-canary-3e8d41`, plus the ten `personal` skills and the
one `workstation` skill.

### m4 - Self-hosted runner

#### s1 - Confirm the prerequisites

Host setup (the runner user, the LaunchAgent, the self-hosted environment)
is in [`../setup/mac/claude/runner.md`](../setup/mac/claude/runner.md). For
standards and skills, nothing more is needed: the runner user has no Claude
login of its own, but each session runs as the claude.ai account that
started it and downloads that account's synced plugins into its
per-session config (`CLAUDE_CODE_SYNC_PLUGINS=1` is already set). Two things
to check:

- The runner's Claude Code is 2.1.273 or later. It had 2.1.283 when this
  was written: `claude --version` on the runner, or the `AI_AGENT`
  variable in a session.
- The runner can reach `api.anthropic.com` and `github.com`. It already
  does, for the checkout.

The runner is started with `--confine-repo-settings enforce`, which refuses
repos whose committed settings reach outside the workspace. This repo's
`.claude/settings.json` only allows a few `make -C agents` commands, so it
passes.

#### s2 - Optional fallback, if account sync is off

If you ever turn account sync off, the plugin can be pinned with a managed
settings file on the runner host. Two cautions:

- **It applies to every macOS user on the Mac.** The file lives under
  `/Library`, so on a host with one runner user per org
  ([`runner.md`](../setup/mac/claude/runner.md)) it would put your personal
  plugin into every org's sessions. Don't use it on a shared host; keep
  account sync on instead.
- **It only applies while the Team has no server-managed settings.** Claude
  Code uses the first managed source that sets any key, checking
  server-managed first.

`/Library/Application Support/ClaudeCode/managed-settings.json`:

```json
{
  "extraKnownMarketplaces": {
    "personal": { "source": { "source": "github", "repo": "GaryRudolph/public" } }
  },
  "enabledPlugins": { "personal@personal": true }
}
```

#### s3 - Verify

Start a runner session on any repo and ask for the canary phrase. It
should answer with the phrase from the synced plugin's hook, without any
`~/Projects` checkout on the runner.

### m5 - Claude Code cloud sessions

#### s1 - Nothing to configure

Cloud sessions don't read `~/.claude`, and they ignore `extraKnownMarketplaces`
in a repo's settings. They do load plugins synced from the account, and
they run plugin SessionStart hooks, so m2 already covers them.

#### s2 - Verify

Start a cloud session on any repo (claude.ai/code, or `claude --cloud "What
is the personal canary phrase?"`) and check the answer.

### m6 - Team organization (optional)

Skip this unless you want the standards to apply to every member of the
lolay Team, or want them marked **Required**. Both options below apply to
the whole organization.

#### s1 - Org plugin sync

Organization sync needs a private marketplace repo. Create one, for example
`GaryRudolph/claude-marketplace`, holding only
`.claude-plugin/marketplace.json`, with public `git-subdir` sources that
point into this repo:

```json
{
  "name": "personal",
  "owner": { "name": "Gary Rudolph" },
  "plugins": [
    {
      "name": "personal",
      "source": {
        "source": "git-subdir",
        "url": "https://github.com/GaryRudolph/public.git",
        "path": "plugins/personal"
      }
    }
  ]
}
```

Then go to **Organization settings > Plugins & skills > Add > Sync from
GitHub**, pick that repo, leave **Sync automatically** on, and set the
plugin to **Installed by default** or **Required**. If you do this, remove
the personal install from m2.s3–s4 so there's only one source.

#### s2 - Managed `claudeMd`

The server-managed settings key `claudeMd` (**Admin settings > Claude Code
> Managed settings**) injects instruction text into every member's Claude
Code sessions, with no approval prompt. It's an alternative to the hook for
the always-on core, but it applies to everyone, has to be pasted by hand,
and would duplicate the hook. Not recommended while the plugin covers it.

### m7 - Other tools

Each tool has two routes. On the Mac, the `make install` symlinks from m3.s5
already cover it. The plugin route is for other machines and each vendor's
cloud agents. Use one route per tool on a given machine: Codex and Grok Build
desktop show a skill twice if it arrives both ways.

None of these three CLIs was available where this was written, so the
manifests were checked for agreement (`make -C agents test`) but not loaded
by the tools. Treat the first install of each as the real validation.

#### s1 - Codex CLI and ChatGPT

- **Mac:** the `~/.codex/AGENTS.md` block plus `~/.agents/skills`. Nothing
  more to do. Check that the skills show up in `$`-mention autocomplete.
- **Plugin (other machines, ChatGPT, Codex cloud):**

  ```bash
  codex plugin marketplace add GaryRudolph/public
  ```

  Then install `personal` from Codex's plugin browser. Codex reads the
  marketplace from `.agents/plugins/marketplace.json` and each plugin from
  `.codex-plugin/plugin.json`. It runs the same SessionStart hook as Claude,
  so the core comes with it. Plugins are shared between Codex and ChatGPT.
  To use the plugin on the Mac too, add `CODEX_MODE := plugin` to
  `agents/local.mk` and run `make install`. That removes the
  `~/.codex/AGENTS.md` block, since the plugin's hook brings the core. The
  `~/.agents/skills` links stay until Gemini also moves to `plugin`, because
  the two share that directory, so skills show twice in Codex until then.
  Whether a Codex *cloud* task loads account plugins is unconfirmed; check
  it with the canary.

#### s2 - Grok Build Desktop (formerly Cursor)

- **Mac:** `~/AGENTS.md` plus copied `~/.cursor/skills` (refreshed by a
  desktop hook), until you move to the plugin.
- **Plugin (cloud agents, other machines):** in the desktop, go to
  **Customize > From GitHub Repository** and enter `GaryRudolph/public`.
  It reads `.cursor-plugin/marketplace.json`. Then install `personal`.
  If you also want the plugin on the Mac, add `CURSOR_MODE := plugin` to
  `agents/local.mk` and run `make install`, which removes the
  `~/AGENTS.md` block, the `~/.cursor/skills` copies, and the refresh hook.
  The plugin carries the core as the always-apply `personal-core` rule
  (generated from `core.md` by `make -C agents cursor-core-rule`), so check
  **Rules** lists it before switching. The denylist hook (a seatbelt, not
  enforcement) stays in both modes.
- **Without the plugin:** turning on **Sync Skills for Cloud Agents** copies
  `~/.cursor/skills` to cloud agents. Re-sync after edits.

#### s3 - Gemini CLI

- **Mac:** the `~/.gemini/GEMINI.md` block plus `~/.agents/skills`.
- **Extension (other machines with a checkout):**

  ```bash
  gemini extensions link ~/Projects/personal/public/plugins/personal
  ```

  Gemini only installs straight from GitHub when `gemini-extension.json`
  sits at the repo root, so these subfolder extensions install from a local
  path. The extension runs the SessionStart hook, which returns JSON for
  Gemini, and its skills are overridden by same-named user skills, so
  linking it on the Mac doesn't duplicate anything. To rely on the
  extension on the Mac, add `GEMINI_MODE := plugin` to `agents/local.mk`
  and run `make install`, which removes the `~/.gemini/GEMINI.md` block.
  Check with `/skills list` and `/extensions list`.

#### s4 - Muse Code

Muse Code reads Claude-format plugins, so the plugin is the first route.
`muse plugins validate` (checked on Muse Code 1.3.0, without installing)
reports `plugins/personal` as a valid Claude-compatible plugin with its skills
and hooks. It warned, when the manifest still had a `workflows` field (since
removed, so recheck), that the `agents` declare unsupported behavior and the
`workflows` are ignored. The remaining `agents` entry is the orchestrate kit's
Claude Code `plan-worker`, and Muse runs the passive skill. Muse also loads
`hooks/claude-hooks.json`; its five `PreToolUse` hooks do nothing for a
tool call that isn't a plan worker's Bash or GitHub write-tool call, the creation of a PR, a
session card or `create_session`, or `archive_session`, apart from
`merge_allow.py`, which looks at every Bash call and prints nothing unless
it is exactly the root's merge command, and its `Stop`
hook (the title guard) does nothing where the session can't be renamed. The
install steps below aren't confirmed; check them on first use:

```bash
muse plugins validate ~/Projects/personal/public/plugins/personal
muse plugins install ~/Projects/personal/public/plugins/personal
muse plugins inspect personal      # approve its hooks if Muse asks (muse plugins approve)
```

Without the plugin, Muse reads the project `AGENTS.md` (falling back to
`CLAUDE.md`) and repo-local `.claude/skills` and `.codex/skills`. To bring in
just the personal skills:

```bash
muse skills import --from codex     # reads ~/.agents/skills
muse skills list
```

If import only looks at `~/.claude/skills`, run
`make install CLAUDE_MODE=home` first, import, then `make install` again. Muse's user-level config is reported to live in
`~/.config/muse/`; where it reads global instructions is still unconfirmed.

#### s5 - Grok Build CLI (`grok`)

Cursor became Grok Build on 2026-11-30. The desktop app is s2 (it still reads
`~/.cursor`). The terminal app, `grok`, keeps its own `~/.grok`, which appears
the first time you run it, and reads none of the desktop's permission files or
`.mdc` rules. `make install` gives it:

- `~/.grok/AGENTS.md`: the core, inlined (`GROK_MODE=home`, the default);
- `~/.grok/managed_config.toml`: the allowlist as `[permission]` allow and deny
  rules, plus `[compat.cursor] hooks = false` so the desktop's deny hook, which
  fails open in grok, stays out. It's the managed layer below your own
  `config.toml`, which the installer never touches;
- skills through `~/.agents/skills`, which grok reads.

These rest on grok's docs, not a signed-in run. On first use, in a repo:

```bash
grok inspect
```

It should list `~/.grok/AGENTS.md`. Then check that `/hooks` shows no
desktop deny hook, `/skills` shows each skill once, `git status` runs without a prompt
while `git status -s` asks, and `git push --force` is refused. If you put a
`[permission]` list in `config.toml`, check a deny still holds: the docs don't
say whether that list replaces the managed one or joins it.

grok also loads Claude plugins. If the canary arrives twice (from
`~/.grok/AGENTS.md` and from the `personal` plugin's hook), add
`GROK_MODE := plugin` to `agents/local.mk` and run `make install`, which
removes the `~/.grok/AGENTS.md` block.

### m8 - Verification matrix

Ask "What is the personal canary phrase?" in each surface. Expect
`personal-public-canary-3e8d41`.

| Surface | Expected source | Pass |
| --- | --- | --- |
| Claude Code, Mac | Plugin hook (local marketplace) | ☐ |
| Claude Code, cloud | Synced plugin hook | ☐ |
| Claude Code, runner | Synced plugin hook | ☐ |
| Cowork | Synced plugin hook | ☐ |
| Chat | `personal-standards` skill (ask it to use the skill) | ☐ |
| Codex CLI | `~/.codex/AGENTS.md` | ☐ |
| Gemini CLI | `~/.gemini/GEMINI.md` | ☐ |
| Grok Build Desktop | `~/AGENTS.md` | ☐ |
| Grok Build CLI (`grok`) | `~/.grok/AGENTS.md`, or the `personal` plugin in `GROK_MODE=plugin` | ☐ |
| Muse Code | The plugin, or project `AGENTS.md` or an imported skill | ☐ |

## Troubleshooting

- **Canary fails in cloud or on the runner.** In the session, ask Claude to
  run `claude plugin list`, or read `/status`. If `personal@synced` is
  missing, check m2.s1 (Skills on), m2.s4 (installed on the account), and
  the Claude Code version. A plugin enabled mid-session arrives at the next
  session start.
- **Canary works but standards files can't be found.** The agent tried
  `~/Projects/...`. The hook's first part gives the in-plugin path; make sure
  part 1 appears in `/context`.
- **Skills appear twice on the Mac.** Something still symlinks into
  `~/.claude/skills`. Run `make status`: the modes line should say
  `CLAUDE_MODE=plugin`, and `agents/local.mk` shouldn't override it.
- **A tool lost its standards after `make install`.** Its mode is `plugin`
  but its plugin isn't installed. Set it back to `home` in `agents/local.mk`
  and run `make install`, or install the plugin (m2 for Claude, m7 for the
  others).
- **Only a 2,000-character preview of the standards appears.** A hook part
  went over 10,000 characters. Check that `max_chars` in
  `plugins/personal/scripts/session-start.sh` is still 9000, and that the
  third hook entry is still in `hooks.json`.
- **claude.ai rejects the plugin.** `make validate`; a top-level `bin/`
  inside a plugin folder is the usual cause.
- **Gemini reports a failed SessionStart hook.** Something printed non-JSON
  text. Run `GEMINI_PROJECT_DIR=. plugins/personal/scripts/session-start.sh 1`
  and check that the output is exactly one JSON object.
- **A skill shows up twice in Codex or Grok Build Desktop.** Both the plugin and the
  `make install` symlinks are active on that machine. Keep one (m7).

## Rollback

- Take one surface out: `claude plugin disable personal@synced` (Mac or
  runner user settings), or uninstall it under **Customize > Plugins**.
- Put Claude back on home mode: add `CLAUDE_MODE := home` to
  `agents/local.mk` and run `make -C agents install`. That restores the
  `~/.claude/CLAUDE.md` block and the skill symlinks.
- Remove everything the installer wrote, for every tool:
  `make -C agents uninstall`. It ignores the modes, sweeps links to the old
  `agents/skills/`, and prints how to remove the plugins, which it doesn't
  manage.
- Undo the repo change: revert the merge commit. The old `standards/` and
  `agents/AGENTS.md` paths come back as real files.
