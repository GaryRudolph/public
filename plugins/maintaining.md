# Maintaining the plugins

How the plugins are built and the rules they have to follow. What they do
for you is in [README.md](README.md).

This repo is a plugin marketplace for Claude, Codex, and Grok Build Desktop
(formerly Cursor), with two plugins that also work as Gemini CLI extensions. Every skill lives in exactly
one of them, and every tool reads that one copy: through its plugin system,
or through the symlinks `make install` creates.

| Tool | Marketplace | Plugin manifest |
| --- | --- | --- |
| Claude (Code, Cowork, chat) | `.claude-plugin/marketplace.json` | `plugins/<name>/.claude-plugin/plugin.json` |
| Codex / ChatGPT | `.agents/plugins/marketplace.json` | `plugins/<name>/.codex-plugin/plugin.json` |
| Grok Build Desktop | `.cursor-plugin/marketplace.json` | `plugins/<name>/.cursor-plugin/plugin.json` |
| Gemini CLI | none (installed from a local path) | `plugins/<name>/gemini-extension.json` |

All four use the same `skills/<name>/SKILL.md` layout, so the manifests are
the only per-vendor files, with these exceptions, all Claude Code's or one
harness's:

- `hooks/claude-hooks.json`, which the Claude manifest's `hooks` field loads
  beside `hooks/hooks.json`: a `PreToolUse` guard on `Bash` keeping
  orchestrate's workers from outward commands (its own fail-open entry),
  and the same guard on the GitHub write tools of any MCP server
  (`mcp__.+__(...)`, `worker_guard.py`'s `HOOK_MATCHER`),
  plus `personal-review-guide`'s
  check that a new PR's body has a review guide, and a before and after
  and a `Trade-off:` line when its tier is `[study]` or `[check]`, none of it
  inside an HTML comment (on `Bash` and MCP `create_pull_request`), and a `PostToolUse` hook from `personal-ship-it`
  that starts its loop once a PR opens, and `scripts/card_guard.py`'s check
  that a session card or cloud `create_session` carries a tier and a
  `Model:`/`Preflight:` header, and `scripts/archive_guard.py`, which puts
  `personal-plan-orchestrate`'s archive check in front of the agent before a cloud
  `archive_session` and holds a session's own archive while its tree has
  unsaved work, and a `Stop` hook, `scripts/title_guard.py`, that keeps a
  session's title on its status: where the session can be renamed, it
  blocks a stop once when the turn's last status line and the title lead
  with different emoji, or the title was never set, and names the
  `set_session_title` call to make, changing only the title's leading emoji.
  It reads the transcript, since the current title isn't in the hook's
  input (the latest of a `set_session_title` call that names this session, a
  `get_session` result for it, or a `custom-title` row; a title set from
  outside and never read is unknown, and the block says to `get_session`
  first). A ❓ line labelled `**Waiting on you:**` and then an item's position
  (`3 of 26`, a `personal-walk` item's question) expects a 🚶 title instead. It does nothing in plan mode, when the
  turn has no status line, or where the session can't be renamed: no
  `CLAUDE_CODE_REMOTE_SESSION_ID` and no rename call in the transcript.
  It writes no log; its only state is a once-per-turn marker in a per-user
  0700 directory, `personal-title-guard-<uid>/` under the system temp
  directory (`$TMPDIR`, else `/tmp`; or `PERSONAL_TITLE_GUARD_DIR`), never
  written through a symlink and pruned after a week. A state directory that
  fails those checks (a symlink, not owned by the user, or writable by group
  or others, as one made under umask 002 is) makes the hook allow every stop,
  which turns it off; it prints one stderr line naming the directory and the
  failed check. `PERSONAL_TITLE_GUARD=0` turns
  it off; the script's docstring has the rest. A second `PreToolUse` entry on `Bash`, `scripts/merge_allow.py`,
  lets the root's merge command through without a prompt (D30): it prints an
  `allow` only for exactly `python3 -I <this plugin's merge_gate.py> --repo
  <owner/repo> --pr <digits> --merge`, after refusing any shell syntax and
  splitting with `shlex`, and prints nothing for everything else (a call from
  any subagent, whose hook input has an `agent_type`, included), never a
  `deny` or `ask`, so the usual prompt decides. `PERSONAL_MERGE_ALLOW=0`
  turns it off. What the Claude Code hooks and permissions docs say of an
  `allow`: it skips the permission prompt in default and acceptEdits modes,
  for plugin hooks too; deny and ask rules still win over it; plan mode
  ignores it; whether it bypasses the auto-mode classifier is undocumented,
  which is safe either way because the hook only ever allows the one exact
  form.
- `claude-agents/` inside `personal-plan-orchestrate`: its one `plan-worker`
  agent, named in the Claude manifest's `agents` field. The manifest has no
  `workflows` field. The agent's `tools` frontmatter is an allowlist (Bash,
  Read, Edit, Write, Glob, Grep, Skill), so every MCP tool is out: the GitHub
  write tools (`worker_guard.py`'s `WRITE_TOOLS`, 25 in all, which the hook
  entry above also denies on any server's name), the session, card,
  environment and PR-watch tools (a worker inside a driver could drop the
  driver's PR watch), and so are `Agent` and `Task` (a subagent of its own
  would run outside `worker_guard.py`) and the scheduled-task tools.
  `tests/orchestrate_check.py` fails when the allowlist is missing or names
  anything outside its `PERMITTED` set (an MCP tool, a wildcard, `Workflow`), reading a string
  or a YAML list.
- `adapters/` inside `personal-plan-orchestrate`: one markdown file per
  harness, which that harness's agent reads after `SKILL.md`. In a Claude
  project that is `claude-project.md`, with the parts of `claude-code.md` it
  names.

`make -C agents test` fails if the manifests' names, descriptions, or
marketplace listings drift apart, and `make -C agents validate` runs
`claude plugin validate` on each plugin.

```
.claude-plugin/marketplace.json     <- marketplace "personal"
plugins/
  personal/                         <- portable: works anywhere Claude runs
    .claude-plugin/plugin.json  .codex-plugin/plugin.json
    .cursor-plugin/plugin.json  gemini-extension.json
    hooks/hooks.json                <- SessionStart for Claude, Codex, Gemini
    hooks/claude-hooks.json         <- Claude only: worker Bash guard, PR hooks, card and archive guards, merge allow, Stop title guard
    hooks/cursor-hooks.json         <- empty; keeps the desktop off hooks.json
    cursor/rules/personal-core.mdc  <- GENERATED from core.md; the desktop's always-on core
    scripts/session-start.sh        <- prints core.md in parts
    scripts/session-doctor.py       <- on a runner, runs each repo's doctor at session start; elsewhere tells the agent to
    scripts/origin.py               <- parses origin (host class, owner, repo, masked URL); the facts scripts load it
    scripts/card_guard.py           <- Claude only: a session card or create_session needs a tier and a Model/Preflight header
    scripts/archive_guard.py        <- Claude only: archive_session first gets the archive check; a session's own needs a clean, pushed tree
    scripts/merge_allow.py          <- Claude only: a PreToolUse hook on Bash; allows only the exact merge_gate.py --merge form, else silent
    scripts/title_guard.py          <- Claude only: a Stop hook; blocks a turn once when its last status line's emoji and the session title's differ
    scripts/pr_create.py            <- finds `gh pr create` and `gh api …/pulls` runs in a Bash command, outside quotes; the two PR hooks load it
    tests/                          <- session-doctor, origin, card, archive, title and merge-allow tests
    skills/
      personal-standards/
        SKILL.md                    <- index; loads standards on demand
        core.md                     <- always-on core (agents/AGENTS.md -> here)
        standards/                  <- full standards (repo-root standards/ -> here)
      personal-handoff/             <- handoff and saved-plan files
      personal-new-project/         <- new repos on current stable versions
      personal-secrets/             <- SOPS + age secrets, single repo and estate: procedures + tested kits
      personal-release/             <- cut releases and hotfixes; bump script + workflow
      personal-repo-baseline/       <- per-repo settings the plugin can't carry; facts + merge scripts
      personal-ship-it/             <- draft PR to merge-ready: /code-review, CI, requested-review rounds; pr_state.py, fast_lane.py, hook + tests
      personal-codebase-review/     <- reviews of main: full, incremental, estate; log facts script + tests
      personal-session-retro/       <- one session looked back on: signals, open tests, proposals; session_events.py + tests
      personal-walk/                <- decisions one item per turn: a check-in queue, a review's outcomes; answers recorded before the next item; walk_state.py + tests
      personal-plan-tag-tiers/
      personal-plan-orchestrate/
        SKILL.md                    <- harness-neutral core
        adapters/                   <- claude-code.md, claude-project.md, grok-build-desktop.md
        claude-agents/              <- plan-worker (Claude only)
        scripts/  tests/            <- plan_state (the milestone file's parser), merge_gate, restack, token_tally, worker_guard; offline tests; scripts.md is their README
      personal-plan-change/         <- the Owner's discussion of a change to a running plan; sends the root one message, writes nothing
      personal-makefile/
      personal-media-preview/       <- phone-sized previews of renders, video, stills, 3D; preview.py + tests
      personal-icon-badge/          <- a logo's badged variants (GitHub app, dev, stg); badge.py + tests
      personal-owner-runbook/       <- commands the Owner runs by hand, as a runbook page; template + tests
      personal-runners/             <- which runner a task belongs on: the project's default and the exception pools
  workstation/             <- needs this Mac's files
    .claude-plugin/  .codex-plugin/  .cursor-plugin/  gemini-extension.json
    skills/
      personal-allowlist-scout/
```

## Why two plugins

`personal` only needs what's inside it, so it works in a cloud VM, on the
self-hosted runner, in Cowork, and in chat. `workstation` reads local repos
and harness config files. Anywhere else it would only add skill descriptions
to every session's context, so enable it only on this Mac.

## Rules a plugin has to follow

These come from the Claude plugin loader and claude.ai. Breaking one fails
quietly on some surfaces, so CI runs `make -C agents validate test` on every PR
except one that touches only content (the skip-list in `ci.yml`'s `changes` job).

- **Nothing outside the plugin folder.** Installed plugins are copied into a
  cache without anything above their root, and symlinks that point outside
  are rejected. That's why the standards live inside `personal-standards`,
  with the repo-root `standards` symlink pointing in rather than out.
- **No top-level `bin/`.** claude.ai and Cowork refuse a plugin that has one.
  Put scripts in `scripts/` and call them as `${CLAUDE_PLUGIN_ROOT}/scripts/…`.
- **Hook output is capped at 10,000 characters.** Past the cap, Claude sees
  a 2,000-character preview. `core.md` is longer, so `hooks.json` runs
  `session-start.sh` once per part (with one spare entry) and each run prints one part.
- **One hook file, three dialects.** Claude Code, Codex, and Gemini read
  `hooks/hooks.json` in the same shape. The command uses
  `${CLAUDE_PLUGIN_ROOT:-${extensionPath}}`: Claude and Codex export the
  first, and Gemini substitutes the second. `session-start.sh` and
  `session-doctor.py` print plain text for Claude and Codex and a single
  JSON object for Gemini, which rejects anything else. No entry sets
  `timeout`: Claude Code and Codex count it in seconds and Gemini in
  milliseconds, so each script bounds its own run time. Grok Build Desktop's
  hook format differs, so its manifest points at the empty
  `hooks/cursor-hooks.json` instead, and the desktop gets the core
  from `cursor/rules/personal-core.mdc` (`alwaysApply: true`). That rule is
  generated from `core.md`; `make -C agents test` fails when it's stale.
- **No `version` field** in the Claude, Codex, or Grok Build Desktop manifests. Without one, the version is the commit SHA, so
  every push to `main` is an update. Pin a version only if you want to hold
  everyone on a release.
- **Cite files relative to the skill.** Use `../personal-standards/standards/<file>`,
  not `~/Projects/...`, so the path works in the plugin cache and through
  `~/.agents/skills` symlinks.

## Writing for context

What a skill costs is what it puts in context, and when.
[specs/context-budget.md](../specs/context-budget.md) has the measurements
and the sources; `make -C agents test` runs `agents/lib/context-budget.py`.

- **The description routes; it holds no rules.** Third person, what the
  skill does, then the phrases that should trigger it, key use case first,
  at most 400 characters. It loads into every session, and Claude Code
  drops the least-used descriptions when the listing overflows. A rule
  belongs in the body.
- **A skill only the Owner starts is user-invoked.** Set
  `disable-model-invocation: true` and its description leaves every
  session's listing; its slash command still loads it. Another skill that
  runs it reads its `SKILL.md` by path, since the Skill tool won't load it.
  Keep the flag off a skill that must load on its own (`personal-ship-it`
  when work is done) or that other skills call through the Skill tool.
- **core.md is for rules that must hold from turn one.** Anything a task
  reaches later goes to its skill or standard, with a pointer in core.md
  "On demand"; `context-budget.py` caps core.md at `CORE_CHARS_MAX`.
- **The hot path fits in 20,000 bytes.** After compaction Claude Code keeps
  only a skill's first 5,000 tokens. Put the order, the gates and the exits
  first; move rare branches to a `reference.md` (or a named file) that
  `SKILL.md` links one level deep with a "read when …" line, headings kept
  so citations still land. A file in `OVER_BUDGET` may shrink but not grow.
- **A rule that must hold every time is a hook.** Prose can be skipped or
  compacted away; the PR, card, archive, title, merge-allow and worker
  guards can't.
- **Cite the smallest thing that holds the rule.** Name the file and the
  section, and keep cited files under about 25 KB; split a standard by
  reader rather than citing one section of a large file. A reference file
  over 100 lines starts with a contents list.
- **Say it once.** A rule lives in core.md, one standard, or one skill;
  everywhere else cites it. Don't restate what a script prints or what
  core.md already says.
- **Directive, one clause of why.** An imperative, plus the reason only
  when it changes how the rule is applied. History and evidence go to
  `specs/`.
- **Time-sensitive facts in one place.** Model names, prices and benchmark
  scores live in one file with an as-of date; templates point at it.

## Surfaces and what they load

| Surface | Skills | Always-on core | How it gets the plugin |
| --- | --- | --- | --- |
| Claude Code, this Mac | Yes | Hook (`make install` removes the personal `~/.claude/CLAUDE.md` block) | Local marketplace for live edits, or claude.ai sync |
| Claude Code cloud and self-hosted runner | Yes | Hook | claude.ai sync |
| Cowork | Yes | Hook | claude.ai account |
| Claude chat | Yes | None (chat ignores hooks) | claude.ai account |
| Codex CLI / ChatGPT | Yes | Hook, or the `~/.codex/AGENTS.md` block | `codex plugin marketplace add GaryRudolph/public`, or `~/.agents/skills` |
| Grok Build Desktop, including Cloud Agents | Yes | The plugin's `personal-core` rule (or `~/AGENTS.md` in home mode) | Customize > From GitHub Repository, or `~/.cursor/skills` |
| Gemini CLI | Yes | Hook, or the `~/.gemini/GEMINI.md` block | `gemini extensions link <path>`, or `~/.agents/skills` |

On the Mac, pick one route per tool. Codex and Grok Build Desktop don't merge two copies
of a skill with the same name, so installing their plugin on top of the
`make install` symlinks shows each skill twice. Gemini does: user skills
(the symlinks) override extension skills.

## Adding a skill

1. Create `plugins/personal/skills/personal-<name>/SKILL.md` with `name` and
   `description` frontmatter, sized per "Writing for context". The name is lowercase with hyphens and starts
   with `personal-`. Use `workstation` instead if the skill needs
   local files. A skill that only makes sense inside one repo belongs in
   that repo's `.agents/skills/` instead, with no prefix: the prefix only
   keeps home-directory installs apart from other installers. The notes
   repo's MacWhisper skills work this way.
2. Keep everything the skill reads inside its own folder or its plugin.
   Its scripts follow core.md "Facts in script, judgment in agent": they
   gather mechanical facts (inventories, parsing, layout detection, presence
   checks) and emit no verdicts, classifications or findings, and the agent
   applies the standard and reasons about meaning, reading the actual file
   contents where meaning matters. Script-emitted judgments get trusted
   unreasoned, encode context-blind rules and go stale. The exception is
   sorting by a fixed table the skill documents, such as the allowlist
   scout's access classes in its `reference.md`: the script applies the
   table, and the agent shows the result for review before anything is
   written.
3. Run `make -C agents validate test install`. A new plugin also needs an
   entry in all three marketplaces and all four manifests.
4. Give it a section in its plugin's `README.md` and a row in
   [README.md](README.md) "Skills" (`AGENTS.md` "Docs"); `make -C agents
   test` fails until both exist.
5. Push to `main`. Claude surfaces pick it up at their next session start.

### Adding a repo-baseline item

Keep the baseline to what the plugin can't carry. A new item gets a row in the
table in `personal-repo-baseline/SKILL.md` "The baseline" (and its "Why it's
per repo" row in that skill's `reference.md`), a template or target values in
`templates/`, its facts in `scripts/repo-facts.sh` (facts only), an apply step
under Step 4, and cases in `tests/test-repo-baseline.sh`. Re-running the skill
then brings existing repos up to date.

## Removing a skill

Delete the folder and its README section and row, run `make -C agents
install` so orphaned symlinks are cleaned up, then push.
