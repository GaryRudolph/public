Today two parts of `personal-ship-pr` are mechanics written as prose the agent re-derives on every run. The fast lane tells the agent to read `requested_reviewers`, find Copilot's login, `DELETE` it, list the head commit's Actions runs and cancel only the `queued`/`in_progress` ones on their first attempt. Step 5's merge-ready checklist asks the agent to check by hand that no plan, session handoff, walk file or review image folder is left under `specs/handoffs/`. Both are rules an agent can get subtly wrong (cancelling a manual re-run, flagging a milestone handoff).

This moves them into scripts that report facts and take only the actions the skill already prescribes. New `scripts/fast_lane.py` removes Copilot's request and cancels first-attempt runs, recording refusals instead of retrying, with `--dry-run` and `--no-cancel-runs` (a new PR's first run). `pr_state.py`'s snapshot gains `branch_files`: the leftover handoff paths the PR adds or changes, excluding milestone handoffs. SKILL.md now points at both and keeps the GitHub MCP route for cloud sessions without `gh`. Policy is unchanged.

## Before and after

| Step | Before | After |
| --- | --- | --- |
| Fast lane, with `gh` | Agent runs 3+ `gh api` calls from prose | `fast_lane.py --pr <n>`, reads its JSON |
| Fast lane, no `gh` (web) | MCP `actions_run_trigger` | unchanged |
| Manual re-run (attempt 2) | Left alone if the agent reads the rule | Left alone in code, tested |
| Step 5 leftover files | Agent lists `specs/handoffs/` itself | `pr_state.py` `branch_files`; agent judges |
| Step 5 verdict | Agent's | Agent's (scripts emit no verdict) |

## Review guide

Review tier: [check], because `fast_lane.py` changes GitHub state (cancels CI runs, removes a review request).
Blast radius: PRs driven by `personal-ship-pr` in the fast lane; a bad filter could cancel a run it shouldn't. Revert is safe, nothing persists.
Review time: ~12 min

1. [check] [`scripts/fast_lane.py`](https://github.com/GaryRudolph/public/compare/main...claude/nifty-edison-c5sb1k#diff-82c6ba22a2c1445cadab7f9474f9c949b2585e632fea25bb49de85162e96515e): only `copilot*` logins removed; only `queued`/`in_progress` with `run_attempt` 1 cancelled; a refusal is recorded, never fatal; `--dry-run` mutates nothing
2. [check] [`scripts/pr_state.py`](https://github.com/GaryRudolph/public/compare/main...claude/nifty-edison-c5sb1k#diff-96f08d4e88305c0b7f65c9555d8ddf9a48f22458d6f984a135f33c2266067fa8): `leftover()` matches plan/handoff/walk/`*-review/` under `specs/handoffs/` and skips `handoff-m<N>-*.md`; existing keys and exit codes unchanged
3. [check] [`SKILL.md`](https://github.com/GaryRudolph/public/compare/main...claude/nifty-edison-c5sb1k#diff-b6b86f5e3d025c550dd4a4f335a3b64a40d07953e1392be893da684f44abadfc): Fast lane and step 5 keep the same policy; the no-`gh` path survives
4. [skim] [`tests/test_ship_pr.py`](https://github.com/GaryRudolph/public/compare/main...claude/nifty-edison-c5sb1k#diff-cb936fde61a28c2a5574a6f1b16d1e492bb69959bd1719c8fa7cc643f78f8e61): the fake `gh` now accepts `-X`/`-f` and logs calls; the 8 removed lines are its old single-mode parser
5. [skim] [`plugins/personal/README.md`](https://github.com/GaryRudolph/public/compare/main...claude/nifty-edison-c5sb1k#diff-21377a66ca83881799f2f5ba51b698c8e27bad7da47396c97de2172c10f3b78b), [`plugins/maintaining.md`](https://github.com/GaryRudolph/public/compare/main...claude/nifty-edison-c5sb1k#diff-aad4bb4da3aef912a137902e78c539278b74c6815002faa0623cfdf56ae9ef88)

## Validation

- `make -C agents -j4 -O validate test`: pass (includes `test-ship-pr` with the new fast-lane and `branch_files` cases)
- Against a live PR: not run; the fast lane needs a PR in that state, and the first real fast-lane PR exercises it

## Rollback

Revert the squash commit. The scripts only read GitHub, or cancel/remove things the prose already told the agent to cancel/remove.

<details>
<summary>[check] What the scripts don't do</summary>

- `branch_files` reads `pulls/N/files`, so a leftover handoff already on the base branch isn't flagged (the head tree was the alternative; it truncates on large repos).
- A failure to list runs is a `refusals` entry (`list_runs`), not exit 1: the agent reports it and doesn't wait.
- `pr_state.py` makes one more paginated call per poll.

</details>

<details>
<summary>Decisions</summary>

- Didn't delegate this loop to Claude Code's built-in `/ship`: it starts only from a typed command, a skill can't invoke it, it doesn't run in cloud sessions (mobile), and it lacks tiers, Copilot handling, the round cap and the fast lane. Scripts shrink what the agent re-derives instead.

</details>
