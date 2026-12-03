# Plan: when to hand work to cards, sessions or subagents, and a cheaper orchestrator

## Context

Two asks from the Owner:

1. Expand `personal-plan-model-tiers`, `personal-plan-orchestrate` and their peers to weigh how, if and when to use cards (suggested-task cards, `spawn_task`; and `create_session` children on a runner) alongside subagents, STOP-and-swap and the orchestrate workflow, with Anthropic's guidance and other practice as evidence.
2. Analyze how this has gone in the Owner's own session history, weigh Karl Steddom's "Orchestrator context cost proposal" (Agerpoint, 2026-12-03), and propose how to make it better and more context and cost efficient.

The Owner suspects numbered card sets are what the standards funnel him into rather than the best shape. The history supports a narrower verdict: **one session per PR is right; what's wrong is how those sessions start, how long they live, and the coordinator that stays open over them.**

## Evidence

### Session history, Nov 13 to Dec 3 (400 sessions)

| Mode | Count |
|---|---|
| Cards (tier-tagged, desktop) | ~101, plus ~18 local CLI |
| `create_session` children | ~40 |
| Orchestrate runs | 1 (r6, $60.71) |
| Merge-train / milestone coordinators | 2-3 |
| Model-tiers wave sessions | 6 |
| Direct sessions | ~230 |

Findings, biggest first:

1. **Long-lived coordinators cost more than the work they coordinate.** r8 merge train $135 (22.6 h, 400M cache reads); m11 Fable coordinator $111 (884k context, 24 cold restarts); orchestrate r6 $61 (~750k parent context, ~94% of cost is resent context, Opus 96% of spend); m12 parent $35 against $64 for its five cards. Karl's audit put the parent at 52% of a run; here it is worse.
2. **Cards start on the queuing session's model.** 8 of 11 sampled cards started on the wrong model; the preflight caught 7; one `[fast]` fix ran wholly on Opus ($11.65, ~31x its Haiku cost); two preflight stops were abandoned at ~100k tokens each. `create_session` children: 5 of 5 right from the start.
3. **Cold resumes rebuild 400-900k tokens.** m12.s3 spent 20% of its cost on a "recheck" ten hours after merge whose answer was "nothing changed".
4. **ship-pr wakes at full context.** The orchestrate parent woke four times in four minutes after its PR (CI, Copilot, "still green", merge) at $0.31-0.49 each on ~740k context. Sessions stay open 11-22 h after merge.
5. **Duplicate and already-done work.** Two cards rediscovered #333's fix ($4.07 over 8 h, and $0.82 in 2 min); five cleanup-otter children re-run as cards; `spawn_task` timeouts left duplicate cards.
6. **The floor:** a new session is ~100-136k tokens before its first answer (harness, always-on standards, tool and skill lists). Every card and every resume pays it.

Active time is 1.5-3% of wall clock on the sessions sampled: almost all elapsed time is waiting on CI, review or the Owner.

Card sets measured as a hypothesis (cost from `get_session` `usage.cost_usd`):

| Plan | How it ran | PRs | Wall clock | Cost (coordinator share) | Per PR |
|---|---|---|---|---|---|
| r7 remediation | Opus parent + 4 `create_session` children + 1 card, parallel | 5 | 1 h 58 m | ~$17 (parent $4.95) | **~$3.4** |
| r1 nowline | ~16 cards, 8 of them parallel | ~15 | 11.5 h | ~$97 (~11%) | ~$6.5 |
| m12 | 7 serial cards + coordinator | ~11 | 32.6 h (17.5 h waiting on m11) | $114 (31%) | ~$10.4 |
| m11 | 11 serial cards + Fable coordinator | ~20 | 24.5 h | $234 (47%) | ~$11.7 |
| Orchestrate r6 | Opus parent + Workflow | 3 | 25 h | $61 | ~$20 |
| Item breaks | one direct Fable session, 799k context | 6 | 26.7 h | $168 | ~$28 |

Read: small fresh sessions on the right model, parallel where the dependencies allow and archived within minutes of merge (r7), beat everything else. Cards beat one huge session 2-3x, but lose to children on clicks (one start and usually one model switch per card) and on coordinator cost. Splitting by step also spawned bookkeeping-only PRs (m11 #212, #213, #215 just edited plan and spec markers) and two sessions tracking the same PR (#218). Strict serial chains made the Owner's availability the wall clock.

### Anthropic

- Desktop docs: cards are framed for out-of-scope findings; **Options sets model, environment, worktree and permissions before start** (the standards assume a card can't set a model). Nothing documents `spawn_task` fields, branch or effort.
- Best practices: write the spec, then start a fresh session to build from it; a subagent gives parallelism or fresh eyes, not a smarter answer; a person approves the merge.
- Subagents doc: keep phases that share significant context in one conversation; subagents for self-contained work that returns a summary.
- Long-running harnesses post: discrete sessions, one feature each, progress file as handoff. Multi-agent research post: ~15x chat tokens; coding has fewer truly parallel pieces than research.

### Outside practice

Cognition (keep writes single-threaded; clean-context verifiers help), Copilot coding agent (one branch, one PR per task; keep design-consistency work for yourself), Codex (one chat per coherent unit, about an hour), Cursor, Willison, Osmani, Garg on martinfowler.com (each split agent pays orientation again; review caps useful parallelism at 2-5). Consensus: a separate session per PR-sized, independently reviewable unit; subagents for bounded or read-only work; coupled steps stay together; hand state over in files. No one has measured handoff context loss.

## The rule this plan writes down

**The PR is the unit of handoff.**

- **Inside one PR:** one session. It runs the steps itself, with subagents for bounded steps, or under orchestrate when the PR is multi-wave and unattended or spans working directories. Never cards or child sessions for steps of the same PR.
- **Across PRs:** one session per PR, started on the tier's model, living only as long as its PR needs it.
  - **On a runner with `create_session`:** the planning session starts the independent sessions (one dialog, fail closed as today), and each session starts its own dependents when its PR is merged or stackable (a baton pass). This replaces the parent's 55-minute `send_later` polling and any coordinator that stays open. The Owner's yes in the dialog covers the dependents it lists.
  - **On a workstation, or when the Owner wants the click as the gate:** numbered cards, as today, with the model in the `tldr` and a line telling the Owner to set it with Options before Start.
- **Cards are for:** out-of-scope follow-ups (Anthropic's documented use), sets on a surface without `create_session`, and anything the Owner asks to queue. Not for a plan's own waves on a runner.
- **Session lifetime:** no session waits on a human or a PR at a big context. At a wait expected to outlast the cache (any human gate, CI, review), a session over ~150k tokens saves and ends, and resumes in a fresh one from its files. ship-pr's watch moves to a small session (Sonnet, started on the PR's branch) when the session that opened the PR is large. Post-merge "anything changed?" is answered by a fresh session or by `gh`, never by resuming a big one.
- **Split by PR, not by step.** A step that only updates the plan, spec markers or a Done line rides in its work PR; no bookkeeping-only PRs. Steps that share files or a mental model stay in one session (Garg, Cognition).
- **Parallel where the `after` lines allow,** capped by what the Owner can review (2-5 open PRs at once); dependents stack (git.md "Stacked PRs") rather than wait on a merge, so the chain doesn't run at the Owner's pace.
- **Archive within minutes of merge** (r7's children did, at ~$0 extra): ship-pr ends at merge with 🏁 and unsubscribes.
- **Before work, a new session checks the work isn't done already** (queue line, finding id, PR search) and refuses duplicate titles in the open set, before loading much.

## Owner decisions (2026-12-03)

- **Children first.** On a runner a plan's PRs start as `create_session` children; cards only for out-of-scope follow-ups, workstations, or when asked.
- **Sonnet parent after PR C, with an escape hatch** (below).
- **Long waits are normal.** The Owner multitasks and sleeps; sessions will wait hours for an answer. Design so a wait costs almost nothing (end at the wait, resume small), not so waits are rare.
- **More of the beginning and end unattended.** Starting the set and closing each session out after merge shouldn't need the Owner.
- **Bookkeeping may live in an artifact,** or on the branch.
- **Scope:** PR A in this session; B and C as parallel children after A merges, D after C.

### Designs those decisions add

- **Unattended start:** the dialog that starts the independent sessions also carries the standing yes for every dependent it lists, so the baton pass needs no further click; nothing outside the listed set starts.
- **Unattended end:** at merge, ship-pr closes out without the Owner: unsubscribes, starts its dependents (baton), updates the set's digest, retitles 🏁, and pings its parent. Archiving: the merge counts as the Owner's acknowledgement, so the session that started a child (or the child itself) archives it once 🏁 with nothing open. That's a change to core.md's 🏁 rule; PR A writes it and the PR flags it `[study]`.
- **Set digest:** one artifact per queue set, reusing `personal-merge-train/templates/digest.html` and its runtime db: rows per session (tier, model, branch, PR, state, cost), written by each session at start, PR open and merge. It replaces a coordinator session as the place set state lives (PRs come and go, so a branch file can't hold cross-PR state). Fallback where artifacts aren't available: the queue lines plus PR search, as today. Built in PR D with the merge-train coordinator rework; PR A names it.
- **Parent escape hatch:** the Kickoff mode line gains `parent sonnet|opus` (default sonnet after PR D), the Owner can set it at the kickoff question or by a short message mid-run; the parent hands any call past bookkeeping (gate 0, re-plan, step-up, a second CONCERNS on a group, an ambiguous `needs_info`) to an Opus subagent and logs it as `escalated: <reason>` on the Review log line. Evaluation: completion reports escalations, fix-ups and spend against expected; after five Sonnet-parent runs, compare with r6 and the pre-change runs and decide whether the default stays.

## Response to Karl's proposal

Agree with the diagnosis; the Owner's data is stronger (parent ~94% resent context against 82%). On his four changes:

1. **End the parent at every wait:** yes, generalized beyond orchestrate (rule above), with a threshold so a gate answered in minutes on a small context doesn't pay a fresh start.
2. **Small resume entry point:** yes. Split orchestrate into a wave-loop file of a few thousand tokens that a resumed parent loads, with kickoff, gates and completion loaded only in their phase; never load plan-execution.md whole in the loop. Ship with 1.
3. **Fewer, larger parent calls:** yes, and likely the biggest lever (68% of Opus parent cost on Bash-only calls). `plan_state.py next` returns the next action and its commands; one `wave_end.py` runs check, tally, done marks, Review log, Status, handoff, commit and push.
4. **Sonnet parent:** yes, after 3. Once bookkeeping is a script, the parent's judgment is gate decisions and re-plans; the reviewers already carry the Opus judgment over each wave. Sonnet high parent, Opus subagent for gate 0, re-plans and step-up decisions.

Additions: hand ship-pr off at completion instead of waking the parent; one rule for every coordinator (merge train, milestone parents), not just orchestrate; cut the ~100k session floor (separate investigation).

## Changes

### PR A: the handoff rule and session lifetime (docs only)

- `plugins/personal/skills/personal-standards/standards/plan-execution.md`:
  - "Execution recommendation": add a fifth mode, `a session per PR`, with a ladder rule ahead of rule 4 (the plan lands as more than one PR → one session per PR, each running its steps by the other rules); each session's own mode is recorded per PR in `## Execution`.
  - "Handing work to another session" / "Pick the way": runner prefers `create_session` for a plan's units (cite 8/11 vs 0/5); cards name the model in `tldr` and say to set it with Options; the baton pass replaces parent polling for dependents; duplicate check before queuing; the "already done" check in the preflight.
  - New subsection "Session lifetime and context": the threshold rule, ending at waits, ship-pr handoff, no post-merge resume of a big session, coordinators keep state in files.
  - "Driver fit": refresh the parent-cost figures with the r6 numbers.
- `plugins/personal/skills/personal-standards/core.md` "Queue sessions" and "Stack dependent PRs" summaries; then `make -C agents cursor-core-rule`.
- `personal-plan-tag-tiers/SKILL.md`: the fifth mode in step 5 and the readout.
- `personal-plan-model-tiers/SKILL.md`: fit-check options gain `a session per PR`; steps 6-7 prefer `create_session` on a runner, Options line on a card; "On a runner" note.
- `personal-plan-orchestrate/kickoff.md` fit check and `adapters/claude-code.md` "A new session": same mode, Options line.
- `personal-ship-pr/SKILL.md`: the watch handoff when the opener is large; the unattended close-out at merge (unsubscribe, baton, digest row, 🏁, parent ping, archive).
- `core.md` "Say where a session stands": a merged PR is the Owner's acknowledgement for archiving a 🏁 child; "Queue sessions": children first on a runner, the standing yes for listed dependents, long waits as normal.
- `personal-codebase-review`, `personal-review-walk`, `personal-merge-train` remediation and car starts: point at the new pick-the-way rule (wording only; merge-train's coordinator rework is PR D).
- `card_guard.py`: also require the model in `tldr` for `spawn_task`; refuse a card whose title matches one already queued this session (it sees the session's earlier calls only if the hook input carries them; otherwise drop this half).
- `specs/session-queuing.md`: add "History review, 2026-12" with the numbers above and the Anthropic Options finding; update the Recommendation table.
- Docs map: `plugins/personal/README.md` sections for the changed skills, `plugins/README.md` example lines if they name card sets.
- Tier: `[deep]` for plan-execution.md and the rule; `[exec]` for the skill edits that apply it.

### PR B: stateless orchestrate parent (Karl 1 + 2)

- Split `SKILL.md` into a short core plus `loop.md` (the per-unit loop, a few thousand tokens); kickoff, gates, completion stay in their files and load by phase. The Kickoff prompt and handoff point a resumed session at `loop.md`.
- End the parent at every stop over the threshold: save, ask, and print the resume line with the question; on a runner, the answer may start a fresh session from the Kickoff prompt.
- Completion: open the draft PR, then hand ship-pr to a fresh Sonnet session on the task branch and end.
- Tests: `orchestrate_check.py` consistency for the split; resume at each kind of wait (gate, needs_info, guard, completion).
- Tier `[deep]`.

### PR C: fewer parent calls (Karl 3)

- `plan_state.py next` (the next action with its exact commands) and `scripts/wave_end.py` (check, tally, marks, Review log, Status, handoff refresh, commit, push), with tests in `tests/`. `loop.md` calls them.
- Measure one run with `token_tally.py` before and after.
- Tier `[exec]`, with a `[deep]` step for the `wave_end.py` contract.

### PR D: parent model and other coordinators (Karl 4)

- Orchestrate parent to Sonnet high with the escape hatch above (`parent` on the mode line, escalation to an Opus subagent logged on the Review log, five-run evaluation); `SKILL.md` "The parent", the tiers table, the Cost table's orchestrator row, `plan_state.py` mode parsing, `orchestrate_check.py`, gate tests.
- Set digest artifact for queue sets, from the merge-train template; `plan-execution.md` points at it.
- `personal-merge-train`: coordinator state in the digest, ends at waits, cars start their successors (baton).
- Tier `[deep]`.

### Follow-up card (not this plan)

- `[deep]` Cut the new-session floor: measure what the ~100-136k first-turn context holds (always-on standards parts, tool and skill lists, MCP instructions) and propose what to defer.

## Order and how to run it

PR A first: the others cite its rule. B and C can run at once after A merges (different files); D after C. By PR A's own rule, each is one session on its tier's model; this session (Opus, plan mode) does A after the Owner says start, and starts B and C with `create_session` once A merges, on the Owner's yes in the dialog.

A short reply to Karl, in the Owner's voice, goes in chat with the analysis once the Owner has read the plan.

## Verification

- `make -C agents validate test` after every change under `plugins/` or `agents/` (AGENTS.md); `make -C agents cursor-core-rule` after core.md.
- PR A: the `make test` check that every skill has its README section passes; read the new plan-execution.md sections against the ladder by tagging one sample plan with `personal-plan-tag-tiers` and confirming it picks `a session per PR` for a two-PR plan and `this session` for a direct-sized one.
- PR B: `orchestrate_check.py`, the gate tests, a dry run on a fixture plan that stops at a gate and resumes in a fresh session from `loop.md` only.
- PR C: unit tests for `next` and `wave_end.py`; a token tally on one real run against r6's figures.
