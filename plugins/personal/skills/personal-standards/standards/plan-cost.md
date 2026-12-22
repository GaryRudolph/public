# Plan cost

What a plan is expected to cost before it runs. Part of the plan-execution standard; [plan-execution.md](plan-execution.md) is the index and holds the rules every reader needs (the fail-closed rule, delegating).

Inside a run, [solo.md](solo.md#waiting-cheaply) wins: the milestone file's header holds one budget, the plan writes it from this estimate, each check-in reports spend against it (`personal-plan-orchestrate`'s `waiting.md` "Budget"), and crossing it is a check-in item. There is no per-wave table and no cost-guard stop.

## Expected cost

The run budget comes from per-step anchors. The unit is one **medium plan step**: one FrontierCode v1.1 extended-set rollout, a maintainer-written issue turned into one mergeable patch with tests, median 308 lines over 6 files. Tokens are billed tokens: input, cache read, cache write and output together. Dollars are API-equiv at the [Model price table](plan-models.md#model-price-table)'s rates. Rows marked "est." have no direct measurement and are rounded coarsely. The Opus 5.6 and Sonnet 5.6 rows carry the figures measured on 5.5, which lists at the same rates; the Basis column names the model measured.

| Model (effort) | Used at | ~Tokens / step | ~$ / step (API-equiv) | Basis |
|---|---|---|---|---|
| Opus 5.6 (xhigh) + ultracode | Claude Code `[xdeep]`, audit-shaped steps | ~100M | ~$42 | The 9 Opus 5.5 xhigh workflows of 5 or more agents in this standards repo: median $37, plus $5.8 for the parent's share. Range $15-55. Assumes one workflow per step |
| Fable 5.2 (xhigh) | `[xdeep]` (Claude Code, Grok Build Desktop) | ~4M | ~$5 | est.: the Opus 5.5 (xhigh) row ×2.7 for dollars (CursorBench 4.1's Fable 5.2 xhigh / Opus 5.5 xhigh cost per task, $17.84 / $6.54) and ×1.4 for tokens (that ratio over the 2× list-price ratio). No FrontierCode v1.1 run yet |
| Opus 5.6 (xhigh) | Grok Build Desktop `[xdeep]` where Fable isn't offered | 3.1M | $1.9 | FrontierCode on Opus 5.5 ($1.86, 49k output) |
| Opus 5.6 (high) | `[deep]` (Claude Code, Grok Build Desktop); reviews; the run's root | 1.7M | $0.90 | FrontierCode on Opus 5.5 ($0.90, 21k output) |
| Sonnet 5.6 (high) | Claude Code `[exec]`; Grok Build Desktop `[exec]` alt; a PR's driver | 1.0M | $0.35 | FrontierCode on Sonnet 5.5 ($0.35, 11k output) |
| Haiku 5.5 (medium) | Claude Code `[fast]` | ~2.6M | ~$0.05 | est.: CursorBench 4.1 puts Haiku 5.5 medium at 0.12× Sonnet 5.5 high's cost per task ($0.17 / $1.41), which gives $0.04 on the Sonnet row; tokens are Sonnet 5.5 high's volume ×1.8 (the Haiku 4.5 / Sonnet 4.5 input ratio on SWE-bench Verified) ×1.3 for Haiku 5.5's tokenizer. About 5× the dollars where calls pass 100k. No FrontierCode run yet |
| Grok 4.7 (high), Grok Build Desktop | Grok Build Desktop `[exec]` | ~2.7M | ~$1.7 | est.: the Sonnet 5.5 (high) row ×4.9, CursorBench 4.1's Grok 4.7 high / Sonnet 5.5 high cost per task ($6.88 / $1.41) |
| GPT-6.2 Sol (max) | Codex `[deep]` | ~2.0M | ~$0.53 | est.: FrontierCode 2.0's $1.29 over Opus 5.5 max's $12.82, applied to Opus 5.5 max's FrontierCode v1.1 step ($5.28) |
| GPT-6.2 Sol (medium) | Codex `[exec]` | ~1.3M | ~$0.33 | est.: the max row ×0.63, GPT-6.1 Sol's medium/xhigh ratio on FrontierCode v1.1 |
| GPT-6 Luna (low) | Codex `[fast]` | 1.2M | $0.018 | FrontierCode |
| Gemini 4 Neon (xhigh) | Antigravity CLI `[xdeep]` | ~6M | ~$2.5 | est.: the Opus 5.5 (high) row ×2.8, CursorBench 4.1's Neon xhigh / Opus 5.5 high cost per task |
| Gemini 4 Neon (medium) | Antigravity CLI `[deep]` | ~1.8M | ~$0.71 | est.: the Opus 5.5 (high) row ×0.79, the same ratio at medium |
| Gemini 4 Hydrogen (medium) | Antigravity CLI `[exec]` | ~1.5M | ~$0.30 | est.: the Opus 5.5 (high) row ×0.33, the same ratio |
| Gemini 4 Hydrogen (low) | Antigravity CLI `[fast]` | ~0.3M | ~$0.07 | est.: the Opus 5.5 (high) row ×0.07, the same ratio |
| Muse Wonder 1.0 (xhigh) | Muse Code `[deep]` | ~2.9M | ~$1.6 | est.: FrontierCode 2.0's $3.79 over Opus 5.5 max's $12.82, applied to Opus 5.5 max's v1.1 step ($5.28) |
| Muse Spark 1.3 (max) | Muse Code `[exec]` | ~4M | ~$0.67 | est.: the Opus 5.5 (high) row ×0.75, CursorBench 4.1's Spark max / Opus 5.5 high cost per task |
| Muse Ember 1.0 (low) | Muse Code `[fast]` | ~2.6M | ~$0.05 | est., unmeasured: priced like Haiku 5.5 (medium), whose list rates it shares |
| Grok 4.7 (xhigh) | `grok` `[deep]` | 11M | $7.0 | FrontierCode (Grok Build) |
| Grok 4.6 (xhigh), `grok` | `grok` `[exec]` | ~5.7M | ~$3.6 | est.: the Grok 4.7 (xhigh) row ×0.52, CursorBench 4.1's Grok 4.6 xhigh / Grok 4.7 xhigh cost per task |
| Grok 4.6 (low), `grok` | `grok` `[fast]` | ~1.9M | ~$1.2 | est.: the Grok 4.7 (xhigh) row ×0.17, the same ratio at low |

**Size factors** multiply both tokens and dollars:

| Size | Factor | Basis |
|---|---|---|
| small (about 100 lines over 4 files, fully specified) | 0.3× | Anthropic's SWE-bench Pro subset over FrontierCode for Opus 5.5: 0.30× at medium, 0.32× at high, 0.39× at xhigh. Its harness is leaner than Claude Code's, so treat 0.3× as a floor |
| medium (about 300 lines over 6 files) | 1× | FrontierCode v1.1 extended |
| large (long-horizon or ambiguous, several hundred lines or more) | 3× | CursorBench 4.0 over FrontierCode, same model and effort: median 2.96× over 15 Anthropic rows (range 0.6-4.8×). Anthropic's Terminal-Bench 4.0 over FrontierCode for Opus: median 3.95× |

**Per run.** Price each step at the row for the model and effort that run its execution tier in the harness the estimate assumes ([Model picker](plan-models.md#model-picker)), so a folded `[fast]` step takes the `[exec]` row, and only an audit-shaped `[xdeep]` step takes the ultracode row. Then add the reviews and the root:

    run tokens  = sum over steps of (row tokens  × size factor) + review tokens + root tokens
    run dollars = sum over steps of (row dollars × size factor) + review dollars + root dollars

- **PR review** (`/code-review` in the draft round, once per PR that isn't `[skim]` or `[skip]` with no risk tag) and the **main review** (once per check-in): 0.6× a medium step at the review's model, in tokens and dollars (range 0.4-1.2×). On Opus 5.6 (high) that is about 1.0M and $0.54; at `[xdeep]` it is Opus 5.6 (xhigh) without ultracode, about 1.9M and $1.1. A review's cost follows calls × context, not output, so even at Sonnet the review of a small `[fast]` PR can cost more than the work.
- **Drivers**: each PR's driver is a Sonnet 5.6 (high) session that waits on its subscription and fixes review and CI findings. Budget about 0.5× a medium step of Sonnet per PR for its rounds (est., unmeasured: refresh it from `token_tally.py`), more on a PR with several review rounds.
- **The root** runs Opus 5.6 (high) ([solo.md](solo.md#how-the-root-runs-a-wave)). Its work is resending its own context, not writing, so its tokens follow the number of wakes and its dollars the rates: about 1.5M and $1.0 to start the run, and about 1.1M and $0.95 per wake that does work, plus 0.16M and $0.11 per earlier wake as its context grows. A wake past the 5-minute cache TTL re-writes the whole context at the write rate. These figures are est.: they come from the accumulation heuristic with Claude Code's 50k base context ([plan-tokens.md](plan-tokens.md#token-accounting--source-precedence)); refresh them from the first runs' `token_tally.py` output.

**Example** (Claude Code; three PRs, one root):

- PR 1, 3 medium `[exec]` steps on Sonnet 5.6 (high): 3 × (1.0M, $0.35) = 3.0M and $1.05, plus its `/code-review`, 0.6 × (1.7M, $0.90) = 1.0M and $0.54. About 4.0M and $1.6.
- PR 2, 1 large `[deep]` step on Opus 5.6 (high): 3 × (1.7M, $0.90) = 5.1M and $2.70, plus its review. About 6.1M and $3.2.
- PR 3, 4 small `[fast]` steps on Haiku 5.5 (medium): 4 × 0.3 × (2.6M, $0.05) = 3.1M and $0.06, no review (`[skim]`, no risk tag).
- Root: about 1.5M and $1.0 to start, and 5 working wakes at about 1.1M and $0.95 each, plus their growth.
- Drivers: 3 × (0.5M, $0.18), about 1.5M and $0.5.
- Total: about 23M and $12, which the plan rounds up and writes as the run's budget. The reviews are about 9% of it.

**Accuracy.** A single step's figure is good to about 2-3× either way, and so are a unit's and a plan total's: the largest errors (the harness's base context, how a plan step compares to a FrontierCode task) are shared by every wave, so they don't cancel. Token counts also depend on the assumed cache split, while the dollars don't, since the anchors are dollars. Harness matters: Grok 4.7 (xhigh) costs $7.0 a FrontierCode step in Grok Build, about 2.9× what CursorBench's cost ratios predict. The Opus and Sonnet rows come from Claude Code runs that carried about 23-36k tokens of context per model call on average (input backed out of FrontierCode's dollars, over its call counts), so a setup with a 50k base context (skills, MCP and tool listings) runs above them: the cache reads of the extra base alone take the Opus 5.5 rows at high and xhigh to at least about 1.35× and 1.15×, and the Sonnet 5.5 row at high to about 1.3×.

*As of 2026-10-07; rows marked est. that cite CursorBench 4.1 (2026-11-18) or FrontierCode 2.0 (2026-11-24) were added 2026-12-03. Sources: [FrontierCode v1.1](https://cognition.com/frontiercode) (Cognition; extended set, cost per rollout in each vendor's own harness at list prices; leaderboard of 2026-09-29; v1 for the Gemini 3.1 Pro and Flash-Lite rows), [CursorBench 4.0](https://cursor.com/evals) (2026-09-10), Anthropic's [SWE-bench Pro subset](https://platform.claude.com/docs/en/about-claude/models/optimizing-for-cost-and-intelligence) (runs of 2026-09-19 and 20) and [Terminal-Bench 4.0 results](https://www.anthropic.com/claude-opus-5-5) (2026-09-22), the [Artificial Analysis Coding Agent Index](https://artificialanalysis.ai/agents/coding-agents) v1.5 (2026-10-05), [swebench.com](https://www.swebench.com/) bash-only trajectories (2026-02), and 97 Claude Code work agents on Opus 5.5 at xhigh (of 131 analysed) in this standards repo (2026-10) for the ultracode, review and orchestrator figures.*

**Refresh** the anchors when completed plans' actuals keep landing outside 0.5×-2× of expected, and re-derive a row when the [Model picker](plan-models.md#model-picker) changes its model or effort.
