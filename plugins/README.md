# Plugins

The `personal` plugin is how my coding agents learn my standards. A short
core loads at the start of every session: how to branch and commit, when to
stop and ask, how to report where things stand. The full standards and a set
of skills load only when the task needs them. It runs in Claude Code (on my
Mac and in the cloud), Cowork, Claude chat, Grok Build Desktop (formerly
Cursor), Codex and Gemini CLI.

A second plugin, `workstation`, holds the one skill that needs my Mac's
files.

## A day with it

| I say | The agent |
| --- | --- |
| "ship it" | Opens a draft PR whose description is a review guide, runs code review at the depth the risk calls for, fixes CI, tiers each comment from any review the repo's rulesets request (Copilot's, say) before working it in rounds, and stops at merge-ready with a tally. I merge. "ship it fast" skips the reviews and stops once CI is green. |
| `/personal-new-project` | Looks up the latest stable version of every dependency from its registry (its training data is months stale), records them, and lays the repo out to the standards. |
| `/personal-plan-tag-tiers` on a plan | Marks each step `[xdeep]`, `[deep]`, `[exec]` or `[fast]` and says how to run it, so the mechanical steps go to a cheaper model. |
| merging a plan's spec PR | The merge approves the plan and starts one fresh session on the run's branch (`claude/<handle>/plan` on Claude), cut from main, working from its milestone file. It merges only what the merge gate clears, stops at each check-in with one summary and a walk of what it queued, and stops in between only for a one-way action or a call only I can make ([solo operating model](personal/skills/personal-standards/standards/solo.md)). |
| "what's next?" | Checks the live state first (what merged, what another session already did), then answers with a numbered list: who acts, what can run in parallel, and every prompt ready to paste. |
| "review main" | Reviews every line merged since the last logged review, logs the range, opens a tracking issue for what it found, closes earlier ones the fix review finds finished (in the PR, so my merge does it), and, when there's something to walk and I didn't ask for the fixes unattended, walks me through it one item at a time once its PR is merge-ready. |
| "set up secrets for this repo" | Sets up SOPS and age from a tested kit, with its own key for CI and for any privileged job such as `terraform apply`. |
| nothing at all | Ends every turn with a status line and, outside plan mode, prefixes the session title with it (🔄 working, ❓ question, ✅ merge-ready), so I can tell from my phone which sessions need me. In a run the title also carries the run's handle and the tier (`⏳ plover/plan: m6.2 wave 1 [deep]`), and only the emoji changes. |

## What the standards get right the first time

The standards are the rules an agent would otherwise guess at. A few that
save a review round:

- **No lost updates.** Reads return an `ETag`, writes require `If-Match`, and
  a stale write gets `412` instead of silently overwriting someone else's.
- **Retries leave no trace.** A write that changes nothing creates no
  revision and keeps the ETag.
- **A retried create makes one resource.** `POST` takes an `Idempotency-Key`,
  and a retry gets `303 See Other` to what the first call made, not a
  second copy or a cached response.
- **No setters.** Values are built whole and validated in the constructor;
  a change returns a new copy, so a shared value needs no lock and a retry
  can't half-apply.
- **IDs don't hotspot.** Random UUIDv4, never ULID or UUIDv7; lists sort on
  `(createdAt, id)` so ties can't skip or repeat a row.
- **Timestamps read back as written.** UTC with `Z`, truncated to
  microseconds on write, set by the server.
- **Errors don't leak.** Authorization runs before the `412` and `409`
  checks, so a caller who can't see a resource gets `404` either way.
- **A bad apply can't lock you out.** You grant yourself one cloud role by
  hand and Terraform grants the rest, and every plan is checked so none can
  remove your access.
- **A database outage doesn't restart the fleet.** Health returns `200` with
  the failing dependency in the body, never a `5xx`.

All of them, one file per topic:
[standards/](personal/skills/personal-standards/standards/README.md).

## Skills

Each links to a short description with an example. The agent picks a skill
from what you say; you rarely name one.

**Shipping**

| Skill | What it does |
| --- | --- |
| [personal-ship-it](personal/README.md#personal-ship-it) | Draft PR to merge-ready: code review, CI, rounds on requested reviews. Never merges itself: the Owner does, or the run's root |
| [personal-review-guide](personal/README.md#personal-review-guide) | A PR description with a TL;DR an engineering manager reads on a phone in two minutes, detail collapsed |
| [personal-release](personal/README.md#personal-release) | Cut a SemVer release or hotfix and tag it |

**Planning**

| Skill | What it does |
| --- | --- |
| [personal-plan](personal/README.md#personal-plan) | Write the plan for big work, take my review, and start its run in a fresh session |
| [personal-plan-tag-tiers](personal/README.md#personal-plan-tag-tiers) | Tag each plan step by how hard it is, and say how to run the plan |
| [personal-plan-orchestrate](personal/README.md#personal-plan-orchestrate) | Run an approved plan from its milestone file: one root, a driver per PR, merges through a gate, check-ins with a walk |
| [personal-plan-change](personal/README.md#personal-plan-change) | Change a running plan from any session: discuss it, then send the run's root one message |
| [personal-unattended](personal/README.md#personal-unattended) | Shape a run to need me rarely: PRs the gate can merge, planned sittings, a preflight; or a sitting over my open PRs |
| [personal-handoff](personal/README.md#personal-handoff) | Write a handoff or plan file the next session can pick up |

**Reviewing**

| Skill | What it does |
| --- | --- |
| [personal-codebase-review](personal/README.md#personal-codebase-review) | Review `main`: every line since the last review, the architecture, or duplication across repos |
| [personal-walk](personal/README.md#personal-walk) | Go through decisions with me one at a time: a check-in, a review's findings, PR threads |
| [personal-mvb](personal/README.md#personal-mvb) | Test a rule or skill against why the standards exist: keep, change, cut or test |
| [personal-session-retro](personal/README.md#personal-session-retro) | Look back at one session: what the standards got right or wrong, what to add, and the tests an earlier retro left open |

**Setting up repos**

| Skill | What it does |
| --- | --- |
| [personal-new-project](personal/README.md#personal-new-project) | Start a project on current versions, laid out to the standards (a monorepo for a product) |
| [personal-repo-baseline](personal/README.md#personal-repo-baseline) | The per-repo settings the plugin can't carry: merge settings, PR template, docs map, the `Merge deploys:` line |
| [personal-makefile](personal/README.md#personal-makefile) | Align Makefiles to one target vocabulary |
| [personal-secrets](personal/README.md#personal-secrets) | SOPS and age secrets, in one repo or across many |

**Everything else**

| Skill | What it does |
| --- | --- |
| [personal-standards](personal/README.md#personal-standards) | The standards themselves, loaded by topic |
| [personal-runners](personal/README.md#personal-runners) | Keep work on the project's runner, and name the right pool when it needs another |
| [personal-my-voice](personal/README.md#personal-my-voice) | Draft email, Slack and one-pagers the way I write them |
| [personal-media-preview](personal/README.md#personal-media-preview) | Phone-sized previews of renders, video and 3D before showing them |
| [personal-icon-badge](personal/README.md#personal-icon-badge) | A logo's badged variants: a GitHub App icon, a dev or stg build |
| [personal-owner-runbook](personal/README.md#personal-owner-runbook) | Commands for me to run by hand as a page of steps to copy, check and tick |
| [personal-allowlist-scout](workstation/README.md#personal-allowlist-scout) | Find safe build commands to stop permission prompts for (`workstation`) |

## Install

These are my preferences, so you'd likely fork the repo and make them yours.
To try it as is:

```bash
claude plugin marketplace add GaryRudolph/public
claude plugin install personal@personal
```

Codex: `codex plugin marketplace add GaryRudolph/public`, then install
`personal` from its plugin browser. Grok Build Desktop: Customize > From GitHub
Repository. Gemini CLI: `gemini extensions link <clone>/plugins/personal`.

How the plugins are built, the rules each one has to follow, and how to add
a skill: [maintaining.md](maintaining.md).
