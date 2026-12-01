# Plugins

This repo is a plugin marketplace for Claude, Codex, and Cursor, with two
plugins that also work as Gemini CLI extensions. Every skill lives in exactly
one of them, and every tool reads that one copy: through its plugin system,
or through the symlinks `make install` creates.

| Tool | Marketplace | Plugin manifest |
| --- | --- | --- |
| Claude (Code, Cowork, chat) | `.claude-plugin/marketplace.json` | `plugins/<name>/.claude-plugin/plugin.json` |
| Codex / ChatGPT | `.agents/plugins/marketplace.json` | `plugins/<name>/.codex-plugin/plugin.json` |
| Cursor | `.cursor-plugin/marketplace.json` | `plugins/<name>/.cursor-plugin/plugin.json` |
| Gemini CLI | none (installed from a local path) | `plugins/<name>/gemini-extension.json` |

All four use the same `skills/<name>/SKILL.md` layout, so the manifests are
the only per-vendor files, with these exceptions, all Claude Code's or one
harness's:

- `hooks/claude-hooks.json`, which the Claude manifest's `hooks` field loads
  beside `hooks/hooks.json`: a `PreToolUse` gate on `Workflow` and two
  guards on `Bash`, one keeping the orchestrate reviewers read-only and one
  keeping its workers from outward commands, plus `personal-review-guide`'s
  check that a new PR's body has a review guide, and a before and after
  when its tier is `[study]` or `[check]` (on `Bash` and MCP
  `create_pull_request`), and a `PostToolUse` hook from `personal-ship-pr`
  that starts its loop once a PR opens, and `scripts/card_guard.py`'s check
  that a session card or cloud `create_session` carries a tier and a
  `Model:`/`Preflight:` header.
- `claude-agents/` and `claude-workflows/` inside `personal-plan-orchestrate`:
  its five plan worker and reviewer agents and the `plan-segment` workflow,
  named in the Claude manifest's `agents` and `workflows` fields.
- `adapters/` inside `personal-plan-orchestrate`: one markdown file per
  harness, which that harness's agent reads after `SKILL.md`.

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
    hooks/claude-hooks.json         <- Claude only: Workflow gate, reviewer and worker Bash guards, PR hooks, card guard
    hooks/cursor-hooks.json         <- empty; keeps Cursor off hooks.json
    cursor/rules/personal-core.mdc  <- GENERATED from core.md; Cursor's always-on core
    scripts/session-start.sh        <- prints core.md in parts
    scripts/session-doctor.py       <- on a runner, runs each repo's doctor at session start; elsewhere tells the agent to
    scripts/origin.py               <- parses origin (host class, owner, repo, masked URL); the facts scripts load it
    scripts/card_guard.py           <- Claude only: a session card or create_session needs a tier and a Model/Preflight header
    scripts/pr_create.py            <- finds `gh pr create` and `gh api …/pulls` runs in a Bash command, outside quotes; the two PR hooks load it
    tests/                          <- session-doctor and origin tests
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
      personal-ship-pr/             <- draft PR to merge-ready: /code-review, CI, Copilot rounds; pr_state.py, hook + tests
      personal-codebase-review/     <- reviews of main: full, incremental, estate; log facts script + tests
      personal-review-walk/         <- a review's outcomes, one item per turn; walk file committed per answer
      personal-plan-tag-tiers/ personal-plan-model-tiers/
      personal-plan-orchestrate/
        SKILL.md                    <- harness-neutral core
        adapters/                   <- claude-code.md, cursor.md
        claude-agents/              <- 5 worker and reviewer agents (Claude only)
        claude-workflows/           <- plan-segment.js (Claude only)
        scripts/  tests/            <- plan_state, check_wave, gate hook, tally; offline tests
      personal-makefile/
      personal-media-preview/       <- phone-sized previews of renders, video, stills, 3D; preview.py + tests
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
quietly on some surfaces, so CI runs `make -C agents validate test` on every PR.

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
  milliseconds, so each script bounds its own run time. Cursor's hook
  format differs, so its manifest points at the empty
  `hooks/cursor-hooks.json` instead, and Cursor gets the core
  from `cursor/rules/personal-core.mdc` (`alwaysApply: true`). That rule is
  generated from `core.md`; `make -C agents test` fails when it's stale.
- **No `version` field** in the Claude, Codex, or Cursor manifests. Without one, the version is the commit SHA, so
  every push to `main` is an update. Pin a version only if you want to hold
  everyone on a release.
- **Cite files relative to the skill.** Use `../personal-standards/standards/<file>`,
  not `~/Projects/...`, so the path works in the plugin cache and through
  `~/.agents/skills` symlinks.

## Surfaces and what they load

| Surface | Skills | Always-on core | How it gets the plugin |
| --- | --- | --- | --- |
| Claude Code, this Mac | Yes | Hook (`make install` removes the personal `~/.claude/CLAUDE.md` block) | Local marketplace for live edits, or claude.ai sync |
| Claude Code cloud and self-hosted runner | Yes | Hook | claude.ai sync |
| Cowork | Yes | Hook | claude.ai account |
| Claude chat | Yes | None (chat ignores hooks) | claude.ai account |
| Codex CLI / ChatGPT | Yes | Hook, or the `~/.codex/AGENTS.md` block | `codex plugin marketplace add GaryRudolph/public`, or `~/.agents/skills` |
| Cursor, including Cloud Agents | Yes | The plugin's `personal-core` rule (or `~/AGENTS.md` in home mode) | Customize > From GitHub Repository, or `~/.cursor/skills` |
| Gemini CLI | Yes | Hook, or the `~/.gemini/GEMINI.md` block | `gemini extensions link <path>`, or `~/.agents/skills` |

On the Mac, pick one route per tool. Codex and Cursor don't merge two copies
of a skill with the same name, so installing their plugin on top of the
`make install` symlinks shows each skill twice. Gemini does: user skills
(the symlinks) override extension skills.

## Adding a skill

1. Create `plugins/personal/skills/personal-<name>/SKILL.md` with `name` and
   `description` frontmatter. The name is lowercase with hyphens and starts
   with `personal-`. Use `workstation` instead if the skill needs
   local files. A skill that only makes sense inside one repo belongs in
   that repo's `.agents/skills/` instead, with no prefix: the prefix only
   keeps home-directory installs apart from other installers. The notes
   repo's MacWhisper skills work this way.
2. Keep everything the skill reads inside its own folder or its plugin.
3. Run `make -C agents validate test install`. A new plugin also needs an
   entry in all three marketplaces and all four manifests.
4. Push to `main`. Claude surfaces pick it up at their next session start.

## Removing a skill

Delete the folder, run `make -C agents install` so orphaned symlinks are
cleaned up, then push.

## Current skills

| Plugin | Skill | What it does |
| --- | --- | --- |
| `personal` | `personal-standards` | Index of the personal standards; loads core rules and topic standards on demand |
| `personal` | `personal-handoff` | Write session handoffs and saved plans to `.scratch/` (`specs/handoffs/` on a runner), and milestone handoffs to `specs/handoffs/`, with the right names and contents |
| `personal` | `personal-new-project` | Start a new project on a boring stack at current stable versions (looked up from each registry, with EOL dates), laid out to the standards |
| `personal` | `personal-secrets` | Run SOPS + age secrets in a private repo's own `secrets/` folder or the estate's secrets repo: set up from tested kits, edit secrets in cleartext beside ciphertext, mint and rotate CI and environment keys, grant estate access, wire CI and deploy syncs with least privilege |
| `personal` | `personal-release` | Cut SemVer releases and hotfixes: propose the level from what changed, bump every version in lock-step, move the changelog, tag; set up version.txt and a Release workflow |
| `personal` | `personal-repo-baseline` | Audit and apply the per-repo settings the plugin can't carry: `.claude/settings.json` attribution (`Assisted-by: Claude Code`), GitHub squash-only merge settings, the review-guide PR template, Copilot review instructions (feedback labels, the real-use bar), and CI that runs on draft PRs. Dry-run first; re-run to bring a repo up to the current baseline |
| `personal` | `personal-review-guide` | Write the review guide for a change: tag areas `[study]` / `[check]` / `[skim]` / `[skip]`, read base and head, show the before and after (a table, a diagram pair where structure changed, or the repo's review surfaces), and write the PR description for a reader who hasn't seen the session, collapsible by tier. Modes: plan, walkthrough, pr |
| `personal` | `personal-ship-pr` | Take a finished change from draft PR to merge-ready unattended: open the draft with the review guide as soon as the work is done, the harness's `/code-review` at the level the tier and risk tags set (or say why it's skipped), fix CI, remove runner handoff files, mark ready, work Copilot's review in rounds until every comment has an outcome, waiting on CI and reviews itself (`pr_state.py`, PR events), then notify and report the tally. A `PostToolUse` hook starts it when a PR opens. Never merges |
| `personal` | `personal-codebase-review` | Review `main`, not a diff: incremental (every line since the last logged review, via `/code-review` on the range), full (architecture, contracts, boundaries, hotspots) or estate (architecture and duplication across repos, with or without a workspace). Writes a findings register and a PR-shaped summary to `specs/reviews/`, logs the range, and drafts the review PR and a tracking issue. Modes: status, incremental, full, estate |
| `personal` | `personal-review-walk` | Go through a review's decisions, findings or recommendations with the Owner one item per turn: a paragraph on the problem, one on the fix and its trade-offs, that item's choices in a dialog, the answer recorded in a walk file committed (and on a runner pushed) after every answer so a respawned session resumes where it left off. Ends with one summary on the source and remediation cards |
| `personal` | `personal-plan-tag-tiers` | Shared tagging layer: tag plan steps `[xdeep]` / `[deep]` / `[exec]` / `[fast]` to show complexity, and write a `## Execution` recommendation (this session, with subagents, or a driver, with its model). The two drivers call it automatically |
| `personal` | `personal-plan-model-tiers` | Passive driver: group tagged steps into waves (no-thrash) and insert STOP markers with handoff blocks at tier boundaries |
| `personal` | `personal-plan-orchestrate` | Active driver: same tagging and waves, but delegates each wave to a subagent on the right model, on Claude Code (a plugin workflow, gated by a hook) and Cursor (`Task`), and pauses only where its recorded mode stops (gated: every STOP gate; unattended: questions, failures, premium work and the cost guard) |
| `personal` | `personal-makefile` | Audit and align Makefiles to the personal standard. Dry-run first; apply repo by repo with confirmation |
| `personal` | `personal-my-voice` | Gary's writing voice (direct and concise everywhere; dry, Gen X humor internally) for drafting email and Slack as him; the my-voice profile voice skills such as `playbook-my-voice` look for |
| `personal` | `personal-media-preview` | Make phone-sized previews before showing output: a 720p H.264 clip (10 s, 8 MB) or labelled flyover (60 s, 15 MB), stills, a contact sheet, a decimated GLB; prints facts per output |
| `workstation` | `personal-allowlist-scout` | Propose safe build commands missing from the per-harness allowlists, repo by repo |

The MacWhisper skills (`whisper-*`) live in the notes repo's `.agents/skills/`.
