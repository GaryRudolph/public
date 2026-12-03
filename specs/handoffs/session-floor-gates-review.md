A new Claude Code cloud session reads about 120k tokens before its first answer. `specs/session-queuing.md` found that every card, child session and resume pays this floor, and plan-execution.md "Session lifetime and context" hands a session over at about 150k tokens, which leaves only about 30k for real work. Nothing measured what the floor holds.

This adds `specs/session-floor.md`. It measures a fresh session's first call from its own transcript (120,080 tokens), ranks every part by size and by how often a session needs it, and proposes what to defer. It changes no rule; each move is the Owner's call.

## Before and after

| Floor part (cache-write half, per session) | Today | If the proposal is taken |
|---|---|---|
| Deferred tool names and MCP instructions (Roboflow, QuickBooks, Resend) | ~10.9k tokens | 0 |
| core.md via SessionStart | ~16.7k | ~10.7k (bullets whose rule already lives in a skill or standard become one-line triggers) |
| `engineering` plugin skills and failing MCP notices | ~1.7k | 0 |
| Personal skill descriptions (open PR GaryRudolph/public#153) | ~5.5k | ~3.9k |
| Runner image CLAUDE.md | ~1.5k | ~0.8k |
| **First call** | **~120k** | **~100k** |

Room under the 150k handover point grows from about 30k to about 50k tokens. An Opus cold start costs about $0.17 less.

## Review guide

Review tier: [check]
Blast radius: none until the Owner acts on it; it's a spec. A revert is safe.
Review time: ~8 min

1. [check] [`specs/session-floor.md`](https://github.com/GaryRudolph/public/pull/<n>/files#diff-bfac4a583e9db1efcd46a9d564f35a3b55b320819a8f1c915069e37636e6e2c0): the "keep in full" group holds every rule that must apply from turn one (git safety, approval gates, status line, CLI identity); each "shrink" row names a destination that already holds the rule; the cost table matches the plan-execution.md price table.
2. [skim] [`specs/README.md`](https://github.com/GaryRudolph/public/pull/<n>/files#diff-00b1d791c652b7d601291cb1555d2feebfc02c6681602802ac272c1ce52295b3), [`specs/session-queuing.md`](https://github.com/GaryRudolph/public/pull/<n>/files#diff-a975e2ac6694bbb2fb36baf94b222046d817f97535ef35ec9b6526e80c0b6838): one index row and one pointer, with no rule text.

## Validation

- Real usage: the first assistant line of this session's transcript showed 61,277 cache read + 58,801 cache write (1-hour) + 2 uncached.
- The appendix recipe re-run against that transcript reproduces every character count in the spec.
- Each "shrink" destination was checked with grep on this branch. Only "Facts in script" has no home outside core.md, and the spec says so.
- Connector and plugin settings come from Claude Code's MCP, Settings, Permissions and Plugin loading docs, read 2026-12-03. Whether `deniedMcpServers` reaches a cloud session isn't documented, and the spec marks it untested.
- `make -C agents validate test`: pass (20 tests, roundtrip and docs-map checks)

## Rollback

Revert the commit.

<details>
<summary>[check] What to look for in the spec</summary>

- Calibration: characters / 2.4 holds for prose (2.57 fitted) but overstates the tool schemas, which run about 4.6 characters per token. Each half's token figures are fitted to its real total.
- The cached half (tool schemas, about 61k tokens) costs about $0.012 a call at Opus's cached rate. It matters for context size, not dollars. The written half bills at twice the input rate on every cold start, which is why the proposal targets it.
- Proposal 1 (connectors) has no cloud-only switch documented. The choice is to disconnect them in claude.ai, which chat loses too, or to test `deniedMcpServers` in one cloud session and re-measure.
- Open question 4 asks whether the 150k handover point should move with the floor. That's a rule, so this PR only asks.

</details>

Assisted-by: Claude Code

https://claude.ai/code/session_01BNKwNYDwKc6PxLeEqwPCb5
