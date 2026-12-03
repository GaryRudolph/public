Make the orchestrate parent stateless: short core, loop.md, end large parents at stops

Today `personal-plan-orchestrate` keeps one parent session open across the whole run. Its `SKILL.md` (5,500 words) loads in full every time, a resumed session also reads `kickoff.md`, and a gate the Owner answers hours later rebuilds the parent's whole context. The one orchestrate run in the Owner's history cost $61 for 3 PRs with the parent near 750k tokens, about 94% of it resent context (`specs/session-queuing.md` "History review, 2026-12"). The parent also stays open after its PR to watch CI and reviews.

This PR makes a wait cheap. `SKILL.md` becomes a short core that routes by phase, and the per-unit loop moves to `loop.md`, which is all a resumed parent reads. At every stop the parent measures its context; past about 150k tokens it asks in text and prints the plan's Kickoff prompt under the question, so the Owner can answer in a fresh session that costs ~100k to start. At completion it opens the draft PR and hands `personal-ship-pr` to a Sonnet high session. The gate hook now checks a fresh session's guard raise, fix-up cap raise or waiver against the plan as committed before that session began; before, a session with no launch checked none of them.

## Before and after

| Moment | Before | After |
|---|---|---|
| Owner answers a gate 6 hours later | The old parent wakes and re-sends its whole context (up to ~750k) | Under ~150k: the same. Over it: the Owner can paste the printed Kickoff prompt into a fresh session (~100k) and answer there |
| A fresh session resumes a BLOCKED unattended plan | Re-posts the question first; the hook then denies the launch (mode confirmed in another session) | Records the paste's confirmation for itself, commits, then re-posts; the answer launches |
| A fresh session raises the cost guard or writes a waiver before its first launch | Unchecked: the hook compared only against this session's launches | Checked against the plan as committed before the session started |
| What a resumed parent loads | `SKILL.md` (5.5k words) + `kickoff.md` (3.7k) | `SKILL.md` core (2.6k) + `loop.md` (3.8k) |
| After the draft PR opens | The parent runs the CI and review loop itself | A Sonnet high session runs it; the parent ends |

## Review guide

Review tier: [study] [security]
Blast radius: every orchestrate run from the next plugin sync. A bad rule stalls a run at a gate or lets a fresh session launch without the right approval; the hook still fails closed. Revert the PR to undo; plans written by the old Kickoff template keep working ("from the top" routes through the core's phase table).
Review time: about 25 minutes. Most of `loop.md` is moved text: `git diff --color-moved=dimmed-zebra 4fbd2a7 HEAD` shows only what's new.

Reading order:
1. [`loop.md`](LINK:loop.md) [study]: "Resume" step 2 records the confirmation before re-posting; "Stops and the context threshold" is the new rule; "After an answer" first checks that no other session took the answer.
2. [`completion.md`](LINK:completion.md) [study]: step 6 hands off exactly as `personal-ship-pr` "Waiting" does, and keeps the loop where there's no `create_session`.
3. [`SKILL.md`](LINK:SKILL.md) [study]: the "Phases" table sends each phase to the right file, and nothing the old core had was dropped.
4. [`orchestrate_gate.py`](LINK:orchestrate_gate.py) [check] [security]: `committed_before` picks the newest commit authored before the transcript's first timestamp, and is used only when this session has no launch of the plan.
5. [`test_orchestrate_gate.py`](LINK:test_orchestrate_gate.py) [check]: the guard, fix-up cap and waiver cases deny only with the new baseline; the gate, `needs_info` and completion cases pin the resume order the docs now rely on.

## Validation

- `make -C agents validate test`: passed, including `test-orchestrate` (66 gate cases, 61 plan_state, 11 token_tally, `orchestrate_check.py`, plan-segment) — VALIDATION-RESULT.
- Rebased onto GaryRudolph/public#147 (Fable for `[xdeep]`), with its edits ported into the sections this PR moved: the parent line, the tiers table, gate rows 6 and 7, and the step-up line in "After an answer".
- Not run: a live orchestrate run on a runner (no plan in flight to resume).

## Rollback

Revert the squash commit. Old plans keep working. Plans kicked off in between carry a Kickoff prompt that names `loop.md`, which a revert removes; the old `SKILL.md` still runs them from the top.

<details open>
<summary>[study] The loop, stops and completion</summary>

- `loop.md` "Stops and the context threshold": over ~150k the question goes in text, never a dialog, so the turn ends and nothing stays pending in the old session. The parent doesn't start the fresh session itself, since it would pay its start now and again once the cache lapses before the answer. On Claude Code the count comes from `token_tally.py --context`, because `get_session`'s `context_usage` read 0 in this very session. Cursor has no count, so every stop there counts as over.
- On a runner a fresh session's first launch re-runs the canary (one group first) when its unit has several groups, so in gated mode a resume adds a gate-5 stop. That is called out, not fixed.
- `completion.md` hands off whatever the parent's size: at completion it carries the whole run, and the rest is waiting.
- Moves with no rule change: the gate table to `gates.md`, "Task branches" to `kickoff.md`, re-entry from `kickoff.md` to `loop.md` "Resume", and final completion to `completion.md`.
</details>

<details>
<summary>[check] The hook baseline and the tests</summary>

- With no launch of this plan in the session, `prior_state` comes from `git show <sha>:plan` at the newest commit whose author time is before the transcript's first `timestamp`. Author time, so a reword fix-up's rebase doesn't move it. No timestamp, or no earlier commit (the kickoff session), keeps the old behavior. A git error raises, and the hook denies.
- New tests: a resume at a gate (gated and unattended), at `needs_info`, at the guard (and the fix-up cap), at a gate-1 waiver, and at completion; `test_plan_state` checks that re-recording the mode keeps every stop; `test_token_tally` covers `--context`.
</details>

<details>
<summary>[skim] References and docs</summary>

- Both adapters repoint section references to `loop.md` and `gates.md`; the Claude Code adapter documents hook rules 8 and 10's new baseline and `--context`.
- `plan-execution.md`: the Kickoff template's skill line, "Driver fit", and the gate-wait row of the Orchestrator cost table.
- `plugins/personal/README.md`, `specs/plan-orchestration.md`, and `specs/session-queuing.md` (marks this item done).
</details>

Decisions: closing the hook's cross-session gap was not in the original ask; it's here because answering in a fresh session becomes the normal path.

Queue: session-handoff-heron 1

Claude-Session: https://claude.ai/code/session_01BNKwNYVKHPBdLAotvZMWPB

Assisted-by: Claude Code
