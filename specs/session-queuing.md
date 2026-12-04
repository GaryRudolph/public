# Session queuing: task cards and create_session

How a session that hands work to another session should do it: a suggested-task card the Owner clicks, or a session it starts itself with `mcp__claude-code-remote__create_session`. This is the evaluation and the probe behind the rules now in core.md "Queue sessions" and plan-execution.md "Handing work to another session".

Status: implemented, 2026-11-06; revised 2026-12-03 after the history review below (children first on a runner, the baton pass, session lifetime). Part 1 of the same work (a runner's assigned branch beats a branch a prompt names) is already in `git.md` "Task branches and shared branches".

## The problem

Cards (`mcp__ccd_session__spawn_task`) take three fields: `title`, `tldr`, `prompt`. The card starts a session in the spawning session's repo, locally or in the cloud, on the spawning session's current model (observed 2026-12-01; see Card model below). So a card for work in another repo lands in the wrong primary repo, a card for an `[exec]` wave starts on Opus or a card for a `[deep]` wave on Sonnet, and order and branch have to live in titles and prompts ("Number ordered task cards").

`create_session` takes `source_url`, `source_revision`, `outcome_branch`, `model`, `effort`, `permission_mode` (no wider than the parent's), `title`, `tags`, `environment_id` and `prompt`, and starts at once. It exists only in Claude Code cloud sessions. The parent hears back only when a child's turn fails; otherwise it checks with `get_session` and `list_events`.

## The probe

One throwaway session, 2026-11-06 (historical: its no-effort result is superseded, see Model choice), from this session (a Claude Code cloud runner on Opus): `create_session` with `source_url` GaryRudolph/public, `source_revision` and PR base `claude/peaceful-volta-be4jqf` (this session's branch), `outcome_branch` `claude/outcome-probe-wren`, `model` `claude-haiku-5-5`. It committed one file, pushed, opened a draft PR, then started a grandchild on `claude-sonnet-5-5` and archived it. Cost: $0.024.

| Question | Result |
|---|---|
| Does `outcome_branch` become the child's assigned branch? | Yes. The child's record lists it as the session's outcome branch, and the harness told the child to develop there. |
| Does a PR from it open under the proxy? | Yes, first try, as a draft ([GaryRudolph/public#47](https://github.com/GaryRudolph/public/pull/47)). |
| Can the PR target a non-default branch? | Yes: base was `claude/peaceful-volta-be4jqf`. So `Base branch X` (a stacked PR onto X) works. |
| Where is the child checked out at start? | On `source_revision`, **not** on `outcome_branch`. The child had to create `claude/outcome-probe-wren` itself. A careless child would have committed onto the parent's branch. |
| Does `model` stick? | Yes, `claude-haiku-5-5` in the record and as the served model. |
| Can a child start a session on a pricier model than its own? | Yes: the Haiku child started a Sonnet grandchild (`configured_model` and `session_context.model` both `claude-sonnet-5-5`). |
| What effort does the child get? | Unknown at the probe: `create_session` took no effort then, and the child's record had no `effort_level` (the parent's showed `high`). Since then the tool has gained an `effort` field; see Model choice. |
| Permission mode | The child got `default` while the parent's record still read `plan` (the record lagged; the parent had left plan mode). Unclear what it inherits; pass it explicitly. |
| `source_revision` that isn't on the remote yet | The session fails at start (`ref_not_found`, not recoverable). Push before you start a child from your branch. |
| Can the runner delete the branch afterwards? | Not tried; part 1's evidence says no. The Owner deleted it. |

Still unverified: whether a child with no `source_revision` starts on its `outcome_branch`; branch and PR behavior for a repo added with `add_repo` rather than `source_url`.

## Card model

A card's session starts on the spawner's current model, not the app default. On 2026-12-01 a Fable 5.2 session in lolay/nowline queued two ad-hoc cards, neither tiered nor carrying the header. Both child records show `configured_model` `claude-fable-5-2` and `user_switched_model` `claude-sonnet-5-5`: they started on Fable, and the Owner switched them by hand. So a card lands right only when its tier's model is the one the spawner runs, and a card queued from a Fable session (Fable is no tier's primary) never does: until someone switches it, it bills usage credits. The tier tag and the header's `Model:` line are what let the Owner or the child's preflight catch that, so the plugin's `card_guard.py` hook refuses a card or `create_session` without them.

## Branching

`outcome_branch` makes the child's assigned branch whatever the parent names, and PRs from it work. That settles the case part 1 couldn't: continuing existing work on X keeps one branch when the parent starts the child with `source_revision` X and `outcome_branch` X. The plan-wave flow stops leaving one branch per wave, which closes the other half of r1.f26. For `Base branch X`, the parent passes `source_revision` X and a fresh `outcome_branch`, and the child opens its PR against X.

Two rules fall out of the probe: push the branch before naming it in `source_revision`, and when `outcome_branch` differs from `source_revision`, the child's prompt says to `git switch -c <outcome_branch> --no-track` before its first commit (the harness says so too, but the prompt shouldn't depend on it).

A card's session gets a fresh `claude/…` branch off the default branch, so it handles `On branch X` and `Base branch X` by merging X in (git.md). That works, but each wave leaves a branch the runner can't delete.

## Approval

A card waits for a click; a session starts spending at once. "Wait for approval" and fail-closed hold if starting sessions is always its own question: `AskUserQuestion` with "Start N sessions now" first, listing each session's repo(s), model, branch and title, and "Queue cards instead" second. A declined, dismissed or timed-out dialog queues cards, which still wait for a click, so nothing starts without a yes. A yes covers the sessions it listed, not later ones. A parent in plan mode doesn't start children (a plan-mode child stalls at plan approval).

## Ordering

For a set where some sessions wait on others, three ways, priced at the [plan-execution.md](../plugins/personal/skills/personal-standards/standards/plan-execution.md) price table:

| Way | Extra cost | Idle time | Needs |
|---|---|---|---|
| (a) Start the independent sessions; the parent subscribes to their PRs and starts each dependent when its prerequisite merges or is stackable | One parent wake per merge or stackable check (it also reads the prerequisite PR's draft state, tier and approvals). Within the 1-hour cache, a 150k-token Opus context re-read is about $0.03; past it, about $0.60-0.75 (input at $4/M, cache write a bit more). Plus a short `create_session` turn. | Minutes after a merge, or after the prerequisite leaves draft | A standing yes for the dependents too, named in the dialog |
| (b) Start all now; dependents check their prerequisite and stop | One wasted start per dependent: the standards and prompt load, about 30-60k input tokens, $0.12-0.24 on Opus, less on Sonnet or Haiku. Then each needs a human "go" later, re-reading that context. Dead sessions clutter the list. | Until the Owner pokes it | Nothing new, but risks a dependent working ahead |
| (c) Start the independent sessions; queue dependents as numbered cards | None | Until the Owner clicks | Today's card numbering |

Recommend (c) by default, and (a) when the Owner picks it in the dialog ("start the rest as their prerequisites are ready"). Never (b).

A dependent card still has to know when it may start, and it can't know its prerequisite's branch (a card's session gets a fresh `claude/…` one) or a PR that doesn't exist yet. So each set gets a name, every prompt has its PR description carry `Queue: <set> <n>`, and a dependent searches the repo's PRs for its prerequisite's line. Merged means go. Open means stack on it when the stacking rules hold (git.md "Stacked PRs": a code dependency, a settled lower PR, a wait that costs, and a stack that fits), added 2026-12-03 so a dependent stops idling behind a PR waiting only on review. Anything else means hold: no work, one line asking the Owner to say ready, end of turn, no polling. A "ready" is the yes even when the search still finds nothing. Clicking a dependent card early then costs one short turn. For (a), the parent finds the prerequisite's PR the same way before it can subscribe to it.

## Model choice

`create_session` takes a model id. From the [Model picker](../plugins/personal/skills/personal-standards/standards/plan-execution.md#model-picker), Claude Code row:

| Tier | `model` | Effort the picker wants | Gap on a card |
|---|---|---|---|
| `[xdeep]` | `claude-fable-5-2` (`claude-opus-5-5` when audit-shaped) | xhigh, plus `ultracode` as the prompt's first word when audit-shaped | Effort can't be set (Fable defaults to medium) |
| `[deep]` | `claude-opus-5-5` | high | Opus defaults to medium |
| `[exec]` | `claude-sonnet-5-5` | high | Sonnet defaults to medium |
| `[fast]` | `claude-haiku-5-5` | medium | none (Haiku defaults to medium) |

Effort is the gap on the card path: a card can't set it. There the prompt's header names the effort, and the child's first report repeats it so the Owner can run `/effort` if it's wrong. `create_session` now takes an `effort` field (the tool gained it after the 2026-11-06 probe), so the spawner passes the tier's effort there. Whether a child inherits the parent's saved effort when none is passed is still open.

Without `create_session` (a workstation, Grok Build Desktop, Codex, Gemini): cards where `spawn_task` exists, else printed prompts, both with the header below.

## Multi-repo

One session per repo, each with its own `source_url`, `outcome_branch` and PR, is what the probe verified. One session that attaches the other repos with `add_repo` is unverified for branches and PRs, and part 1's evidence says a PR from a branch the proxy didn't assign can fail. Recommend one session per repo; a session that must read across repos attaches the others read-only.

## Cards, fixed as far as they go

Cards are the easiest path and keep the Owner's click, so they stay the default whenever they can land right. Two things make that more often true, and a third catches the rest.

1. **Set what the tool lets you set.** The spawner reads the card tool's schema when it loads it and sets every field the tool offers for repos, model, effort or branch. Today that's none, so everything below falls to the prompt. If the harness adds those fields, the same rule sets them and the header and preflight shrink, with no rule change; the rule names no field names, so it doesn't go stale.
2. **Put the tier in the title**: `2 after 1 [exec]: Backfill status`, so the model is visible before the click.
3. **A header and a preflight in the prompt.** The prompt opens with what the work needs and a check:

       Repos: GaryRudolph/public (primary), lolay/nowline
       Model: claude-sonnet-5-5 (/model sonnet), effort high (/effort high)
       Branch: work on your assigned branch (on a workstation, cut `fix/<slug>` off the default branch)
       Preflight: before anything else, check `git remote get-url origin` against the primary repo and your model (a runner: `get_session`; elsewhere, your system prompt) against the model above. If either is wrong, do no work and recover as the standards say.

   On a mismatch the session does no work. When only the model is wrong and the harness can switch models in a session (Claude Code), it recommends switching in place: one line naming what's wrong, then `/model` and `/effort` to run here before saying go. The session has just started, so a switch is cheaper than a new session. When the repo is wrong, or the harness can't switch, it prints one line naming what's wrong, the prompt in a `text` fence (plan-execution.md "Printing a prompt in chat"), then the repos as a bulleted list with the primary first and marked `(primary)`, the `/model` and the `/effort`, for a new session. Either way the wrong session spends one short turn.

   It used to relaunch itself with `create_session` when the right model cost no more. Dropped 2026-11-13: the wrong session stayed up until the runner's idle release, holding a self-hosted runner's container and its one slot while the relaunched session queued behind it.

## Recommendation by surface

| Surface | Use |
|---|---|
| Claude Code cloud runner (has `create_session` and `spawn_task`) | Start sessions: one dialog, "Start N sessions now" (listing the dependents the baton will start) vs "Queue cards", failing closed to cards. Cards only for out-of-scope follow-ups or when the Owner asks. Plan waves and orchestrate's next session: `create_session` with `source_revision` and `outcome_branch` the task branch, so the run keeps one branch. |
| Claude desktop or CLI on a workstation (`spawn_task`, no `create_session`) | Cards with the title tier, the model at the start of the `tldr` (the Owner sets it under Options), header and preflight; printed prompt as fallback. |
| Grok Build Desktop, Codex, Gemini, Muse, `grok` | Printed prompt with the same header. |

## Rule changes (implemented)

- **core.md "Number ordered task cards"**: renamed "Queue sessions"; it says: a card when it can land right, else offer to start sessions on a runner (one dialog, fail closed to cards); set whatever repo, model, effort and branch fields the card tool offers; tier in the title; every handed-over prompt opens with the header and preflight; dependents stay numbered cards unless the Owner picks auto-start, and find their prerequisite by its queue line.
- **plan-execution.md**: a "Handing work to another session" section holding the header and preflight template, the relaunch and printed-prompt recovery, the tier-to-`model` table and the ordering choice; "Printing a prompt in chat" points to it; the ask-user rule (~740) uses it.
- **personal-plan-model-tiers step 7 and STOP hand-off**: on a runner with `create_session`, offer to start the next wave with `source_revision` and `outcome_branch` the task branch and `model` the wave's tier (closes r1.f26); else a card with header and preflight.
- **personal-plan-orchestrate `adapters/claude-code.md` "A new session"**: already uses `create_session`; add the push-first rule and pass `permission_mode` explicitly.
- **personal-codebase-review remediation offer**: one session or card per finding group with the header; remediation PRs are independent, so all can start at once.
- **Wrong-model recovery** (2026-11-13): print only, never relaunch; the repos, `/model` and `/effort` follow the fenced prompt.
- **History review** (2026-12-03, below): the PR is the unit of handoff (a fifth execution mode, `a session per PR`); on a runner, sessions first and cards for follow-ups; a card's `tldr` names its model (card guard); the baton pass replaces parent polling; "Session lifetime and context" in plan-execution.md; ship-pr hands a large session's watch to a small one and closes out and archives at merge; the preflight checks the work isn't already done.

## History review, 2026-12

Whether numbered card sets are the right shape, or just what the standards funneled the Owner into. Evidence: 400 of the Owner's cloud sessions from 2026-11-13 to 2026-12-03 (records and transcripts read with `list_sessions`, `get_session` and `list_events`; costs are `usage.cost_usd`, API-equivalent), Anthropic's documentation, and published practice elsewhere.

### What ran

| Mode | Sessions |
|---|---|
| Cards (tier-tagged, desktop app) | about 101, plus about 18 local CLI |
| `create_session` children | about 40 |
| Orchestrate runs | 1 |
| Merge-train and milestone coordinators | 2 to 3 |
| Model-tiers wave sessions | 6 |
| Direct sessions | about 230 |

### Cost per PR by shape

| Plan | How it ran | PRs | Wall clock | Cost (coordinator share) | Per PR |
|---|---|---|---|---|---|
| r7 remediation | Opus parent, 4 `create_session` children and 1 card, in parallel | 5 | 1 h 58 m | about $17 (parent $4.95) | about $3.4 |
| r1 nowline | about 16 cards, 8 of them in parallel | about 15 | 11.5 h | about $97 (about 11%) | about $6.5 |
| m12 | 7 serial cards and a coordinator | about 11 | 32.6 h (17.5 h waiting on m11) | $114 (31%) | about $10.4 |
| m11 | 11 serial cards and a Fable coordinator | about 20 | 24.5 h | $234 (47%) | about $11.7 |
| Orchestrate r6 | Opus parent and a Workflow | 3 | 25 h | $61 | about $20 |
| Item breaks | one direct Fable session, 799k context | 6 | 26.7 h | $168 | about $28 |

About half of r1's cards and two of r7's children are estimated from the rest; PR counts come from session summaries.

### Findings

1. **Sessions that stay open over others cost more than the work they run.** The r8 merge train cost $135 over 22.6 hours; the m11 coordinator $111 at 884k context, with 24 cold restarts; the r6 orchestrate parent about $61 at about 750k, where about 94% of the spend was resent context (72% cache reads, 22% cache writes); the m12 coordinator $35 against $64 for its five cards.
2. **Cards start on the queuing session's model.** 8 of 11 sampled cards started on the wrong model for their tier. The preflight caught 7; the eighth, a `[fast]` fix, ran wholly on Opus ($11.65, about 31 times its Haiku cost). Two preflight stops were abandoned at about 100k tokens each. All 5 sampled `create_session` children started on the right model.
3. **Waits are long and normal; big contexts make them expensive.** The sampled sessions were busy 1.5 to 3% of their wall clock. A status recheck ten hours after a merge rebuilt about 410k tokens and cost its card 20% of its total, to learn nothing had changed. After its PR, the orchestrate parent at about 740k woke four times in four minutes for CI and review notices, at $0.31 to $0.49 each. Sessions stayed open 11 to 22 hours after their PRs merged; r7's children were archived within 20 to 25 minutes.
4. **Splitting by step costs work.** m11 opened bookkeeping-only PRs (#212, #213, #215: plan and spec markers, a Done line); two sessions tracked #218; serial chains made the Owner's availability the wall clock.
5. **Duplicate and already-done work.** Two cards rediscovered a fix that had merged (one after 8 hours open, $4.07; one in 2 minutes, $0.82); five child sessions were re-run as cards; `spawn_task` timeouts left duplicate cards.
6. **The floor.** A new session is about 100k to 136k tokens before its first answer (the first call of one card: 122k, about half of it a shared cached prefix). Every card and every resume pays it.

### Anthropic and others

- Claude's desktop docs ("Start a task that Claude suggests") frame suggested tasks as work noticed outside the current task, with Start session, **Options** (model, environment, worktree, permissions) and Do it here. No official page documents `spawn_task`'s fields, a branch or effort for a card, or `create_session`.
- Claude Code best practices: write the spec, then start a fresh session to build from it; a subagent buys parallelism or fresh eyes, not a smarter answer; a person approves the merge. The subagents page keeps phases that share significant context in one conversation. The long-running harness post works in discrete sessions, one feature each, with a progress file as the handoff. The multi-agent research post measures about 15 times a chat's tokens and notes coding has fewer truly parallel pieces than research.
- Elsewhere: Cognition (writes stay single-threaded; a clean-context verifier helps), GitHub's Copilot coding agent (one branch and one PR per task; keep design-consistency work for yourself), OpenAI's Codex guidance (one chat per coherent unit, about an hour of work), Cursor, Simon Willison, Addy Osmani and Rahul Garg (review caps useful parallelism at about two to five; each split agent pays orientation again). No one publishes a measured cost of context lost at a handoff.

### Verdict

One session per PR is the right shape; card sets aren't wrong for being separate sessions. What cost money was how the sessions started (on the wrong model, one click each), how long they and their coordinator lived (open across long waits at large contexts), and splitting by step instead of by PR. Small sessions on the right model, in parallel where the waits allow, archived soon after merge (r7), beat every other shape in this history.

### Rules it changed

plan-execution.md "Execution recommendation" (`a session per PR`), "Handing work to another session" (sessions first on a runner, the card's `tldr` and Options, the done-or-queued check, the baton pass) and "Session lifetime and context"; core.md "Queue sessions", "Save before you wait" and "Say where a session stands"; `personal-ship-pr` "Waiting" and "After the merge"; the plan skills' fit checks; `card_guard.py`.

### What's next

For the orchestrate parent, in this order: end the parent at every wait and give a resumed parent a small entry point (one PR; done, `Queue: session-handoff-heron 1`: `loop.md`, the ~150k stop rule, the completion handoff to a Sonnet session), then fewer, larger parent calls (`plan_state.py next` and one wave-end script; done, `Queue: session-handoff-heron 2`), then a Sonnet parent with Opus kept for gate decisions, re-plans and step-ups, behind a `parent` setting the Owner can raise, and judged after five runs. The same lifetime rule then reaches the merge-train coordinator, with a digest artifact as the set's state instead of a session. Done, `Queue: session-handoff-heron 3`: the Sonnet parent (plan-orchestration.md decision 13), a digest per queue set, and a merge train whose cars start each other. Separately: measure what the new-session floor holds and defer what can wait ([session-floor.md](session-floor.md) has the measurement and a proposal).

