# Plan cost

What a plan is expected to cost before it runs, and the Cost table that compares the estimate with the actuals. Part of the plan-execution standard; [plan-execution.md](plan-execution.md) is the index and holds the rules every reader needs (review gate, STOP gate semantics, delegating).

Inside a run, [solo.md](solo.md) wins where it differs. A run keeps one budget in the milestone file's header and no Cost table or cost-guard stop: crossing the budget is a check-in item ([solo.md](solo.md#waiting-cheaply)). The tables below stay for estimating a plan and for a run made the old way until the orchestrator rework retires its scripts.

Contents:

- [Expected cost](#expected-cost)
- [Cost table](#cost-table)

## Expected cost

The [Cost table](#cost-table) budgets each wave at kickoff from per-step anchors. The unit is one **medium plan step**: one FrontierCode v1.1 extended-set rollout, a maintainer-written issue turned into one mergeable patch with tests, median 308 lines over 6 files. Tokens are [billed tokens](plan-tokens.md#token-line-format). Dollars are API-equiv at the [Model price table](plan-models.md#model-price-table)'s rates. Rows marked "est." have no direct measurement and are rounded coarsely.

| Model (effort) | Used at | ~Tokens / step | ~$ / step (API-equiv) | Basis |
|---|---|---|---|---|
| Opus 5.5 (xhigh) + ultracode | Claude Code `[xdeep]`, audit-shaped steps | ~100M | ~$42 | The 9 Opus xhigh workflows of 5 or more agents in this standards repo: median $37, plus $5.8 for the parent's share. Range $15-55. Assumes one workflow per step |
| Fable 5.2 (xhigh) | `[xdeep]` (Claude Code, Grok Build Desktop) | ~4M | ~$5 | est.: the Opus 5.5 (xhigh) row ×2.7 for dollars (CursorBench 4.1's Fable 5.2 xhigh / Opus 5.5 xhigh cost per task, $17.84 / $6.54) and ×1.4 for tokens (that ratio over the 2× list-price ratio). No FrontierCode v1.1 run yet |
| Opus 5.5 (xhigh) | `[xdeep]` review beats; Grok Build Desktop `[xdeep]` where Fable isn't offered | 3.1M | $1.9 | FrontierCode ($1.86, 49k output) |
| Opus 5.5 (high) | `[deep]` (Claude Code, Grok Build Desktop); review beats; orchestrate's escalations and a `parent opus` | 1.7M | $0.90 | FrontierCode ($0.90, 21k output) |
| Sonnet 5.5 (high) | Claude Code `[exec]`; Grok Build Desktop `[exec]` alt; orchestrate parent | 1.0M | $0.35 | FrontierCode ($0.35, 11k output) |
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

**Per wave.** Price each step at the row for the model and effort that run the wave's execution tier in the harness the estimate assumes ([Model picker](plan-models.md#model-picker)), so a folded `[fast]` step takes the `[exec]` row, and only an audit-shaped `[xdeep]` step takes the ultracode row. Then add the wave's review:

    wave tokens  = sum over its steps of (row tokens  × size factor) + review tokens
    wave dollars = sum over its steps of (row dollars × size factor) + review dollars

- **Review beat** (passive driver) and **review subagent** (orchestrate: one per working directory): 0.6× a medium step at the reviewer's model, in tokens and dollars (range 0.4-1.2×). After a `[deep]` or `[exec]` wave that is Opus 5.5 (high): about 1.0M and $0.54. After a `[fast]` wave, or for a check-only fix-up, it is Sonnet 5.5 (high): about 0.6M and $0.21 ([Model picker](plan-models.md#model-picker), review routing). After an `[xdeep]` wave it is Opus 5.5 (xhigh) without ultracode: about 1.9M and $1.1 (up to about $1.3 at 0.7×, the ratio read-only work shows at max). On another harness it is 0.6× that harness's row at the review's tier: its `[deep]` row (GPT-6.2 Sol max: about $0.32), its `[exec]` row after a `[fast]` wave, or its `[xdeep]` row after an `[xdeep]` wave (Gemini 4 Neon xhigh: about $1.5). A review's cost follows calls × context, not output, so even at Sonnet the review of a small `[fast]` wave can cost more than the wave.
- **Orchestrate's review after an `[xdeep]` wave** is the same 0.6× of the Opus 5.5 (xhigh) row, about 1.9M and $1.1, for each working directory the wave touched.

**Kickoff row** (passive driver). The kickoff chat reads the skill and plan, tags, and writes the markers, the Kickoff and the Cost table, the same work as the orchestrator's kickoff part below: about 1.5M and $1.0 on Opus 5.5 (high).

**Orchestrator row** (orchestrate only). The parent runs Sonnet 5.5 (high) by default, or Opus 5.5 (high) under `parent opus`; in a run the root is always Opus high ([solo.md](solo.md#how-the-root-runs-a-wave)). Its work is resending its own context, not writing, so its tokens don't change with the model and its dollars follow the rates: Sonnet is half of Opus at every rate ([Model price table](plan-models.md#model-price-table)). Where its review is inline (Grok Build Desktop, until its phase 3) the review is part of its wave share below; where it is a subagent, the wave's row carries it:

| Part | ~Tokens | ~$ Sonnet high | ~$ Opus high |
|---|---|---|---|
| Kickoff: read the skill and plan, tag, write the wave markers, Kickoff and Cost table, seed todos, git checks (priced at the kickoff session's model, often the planning session's Opus) | 1.5M | $0.50 | $1.0 |
| Start-up of the orchestrating chat after the new-chat handoff (a workstation, or a kickoff session on another model than the parent's) | 0.9M | $0.38 | $0.75 |
| Each wave: summary review, Review log line, plan bookkeeping, and the handoff refresh, commit and push | 1.1M, plus 0.16M per earlier wave | $0.48, plus $0.06 per earlier wave | $0.95, plus $0.11 per earlier wave |
| Each gate that waits on a human past the 5-minute cache TTL | 0.45M | $0.40 (a parent past ~150k tokens: the start-up row, answered in a fresh session) | $0.8 |

**Escalations** (a Sonnet parent only): each is an Opus 5.5 (high) read-only subagent over the plan's facts, about 0.3× a medium step, so about 0.5M and $0.27. They are unplanned, like fix-ups: the Cost table carries an `escalations` row with expected `—`, and its actual sums the `escalate-wave-*` [token lines](plan-tokens.md#token-line-format). *The Sonnet column is est.: the Opus figures at Sonnet's rates. Refresh it from the first Sonnet-parent runs.*

The per-wave share grows with the parent's context, by about 16k tokens a wave. A wave outlasts the cache TTL while the parent makes no calls, so each wave starts by re-writing the parent's whole context at the write rate. The waits follow the mode the kickoff proposes. Gated: count the canary gate, which waits when the first unit has more than one group and no group of the plan has passed yet (a one-group first unit has none; on a runner, each session's first multi-group unit waits again), and each gate 2, 3, 4 or 7 the plan crosses; gates asked in one question count as one wait. Unattended: those gates are logged, not asked, so count one wait, the kickoff answer. These figures come from the accumulation heuristic with Claude Code's 50k base context; Grok Build Desktop's base is unknown.

**Example** (Claude Code, passive driver; the [Cost table](#cost-table) shows the result):

- Wave 1 `[exec]`, 3 medium steps on Sonnet 5.5 (high): 3 × (1.0M, $0.35) = 3.0M and $1.05, plus its review, 0.6 × (1.7M, $0.90) = 1.0M and $0.54. About 4.0M and $1.6.
- Wave 2 `[deep]`, 1 large step on Opus 5.5 (high): 3 × (1.7M, $0.90) = 5.1M and $2.70, plus its review. About 6.1M and $3.2.
- Wave 3 `[fast]`, 4 small steps on Haiku 5.5 (medium): 4 × 0.3 × (2.6M, $0.05) = 3.1M and $0.06, plus its Sonnet review, 0.6 × (1.0M, $0.35) = 0.6M and $0.21. About 3.7M and $0.27.
- Kickoff on Opus 5.5 (high): about 1.5M and $1.0.
- Total: about 15M and $6.1. The reviews are 21% of it, and wave 3's review still costs about three times the wave.

**Accuracy.** A single step's figure is good to about 2-3× either way, and so are a wave's and a plan total's: the largest errors (the harness's base context, how a plan step compares to a FrontierCode task) are shared by every wave, so they don't cancel. Token counts also depend on the assumed cache split, while the dollars don't, since the anchors are dollars. Harness matters: Grok 4.7 (xhigh) costs $7.0 a FrontierCode step in Grok Build, about 2.9× what CursorBench's cost ratios predict. The Opus and Sonnet rows come from Claude Code runs that carried about 23-36k tokens of context per model call on average (input backed out of FrontierCode's dollars, over its call counts), so a setup with a 50k base context (skills, MCP and tool listings) runs above them: the cache reads of the extra base alone take the Opus 5.5 rows at high and xhigh to at least about 1.35× and 1.15×, and the Sonnet 5.5 row at high to about 1.3×.

*As of 2026-10-07; rows marked est. that cite CursorBench 4.1 (2026-11-18) or FrontierCode 2.0 (2026-11-24) were added 2026-12-03. Sources: [FrontierCode v1.1](https://cognition.com/frontiercode) (Cognition; extended set, cost per rollout in each vendor's own harness at list prices; leaderboard of 2026-09-29; v1 for the Gemini 3.1 Pro and Flash-Lite rows), [CursorBench 4.0](https://cursor.com/evals) (2026-09-10), Anthropic's [SWE-bench Pro subset](https://platform.claude.com/docs/en/about-claude/models/optimizing-for-cost-and-intelligence) (runs of 2026-09-19 and 20) and [Terminal-Bench 4.0 results](https://www.anthropic.com/claude-opus-5-5) (2026-09-22), the [Artificial Analysis Coding Agent Index](https://artificialanalysis.ai/agents/coding-agents) v1.5 (2026-10-05), [swebench.com](https://www.swebench.com/) bash-only trajectories (2026-02), and 97 Claude Code work agents on Opus 5.5 at xhigh (of 131 analysed) in this standards repo (2026-10) for the ultracode, review and orchestrator figures.*

**Refresh** the anchors when completed plans' actuals keep landing outside 0.5×-2× of expected, and re-derive a row when the [Model picker](plan-models.md#model-picker) changes its model or effort.

## Cost table

The **Cost table** budgets the plan per wave at kickoff and records what each wave actually cost at completion. The driver writes it directly below the Kickoff fenced block, as a real markdown table outside any fence so it renders, and prints it in chat with the Kickoff. A bold label line introduces it and names the harness the estimate assumed. The label is not a heading, so the tagger never treats it as a step.

At kickoff, for the [Expected cost](#expected-cost) example:

    **Cost (API-equiv, Claude Code models)**

    | wave | expected tokens | expected $ |
    |---|---|---|
    | 1 [exec] m1 s1-s3 | ~4.0M | ~$1.6 |
    | 2 [deep] m2 s1 | ~6.1M | ~$3.2 |
    | 3 [fast] m3 s1-s4 | ~3.7M | ~$0.27 |
    | kickoff | ~1.5M | ~$1.0 |
    | **Total** | ~15M | ~$6.1 |

    Expected values are estimates, good to about 2-3× per wave.

- **Rows.** One per wave, in the order the waves run, labeled `<n> [<execution tier>] <group-id>` with the group identifier of its [wave title](plan-waves.md#wave-title-format). A wave's row includes its review: the passive driver's review beat, or orchestrate's review subagent. Above the total, the passive driver adds a `kickoff` row for its kickoff chat, and orchestrate an `orchestrator` row for its parent (and, on a Sonnet parent, an `escalations` row with expected `—`): the kickoff, the start-up after a new-chat handoff (a workstation), each wave's checks, bookkeeping and handoff, and each gate the proposed mode makes wait on a human ([Expected cost](#expected-cost)). The **Total** row comes last.
- **Expected values** come from [Expected cost](#expected-cost) for the harness the label names: the harness the kickoff runs in, unless the Owner names another. Show them with `~`, and keep the one line under the table that says how far to trust them.
- **Waves added later.** A wave added after kickoff (a fix-up wave after `CONCERNS`, or a re-plan) gets its own row with expected `—`. A [fix-up wave](plan-waves.md#wave-annotation-format) for wave N is `N-fix`, then `N-fix2` and so on (row `1-fix [exec] m1 s2`, token lines `wave-1-fix` and `review-wave-1-fix`). A re-plan's new waves take the next unused numbers, and a wave it drops keeps its row. The expected total sums only the planned rows and the actual total sums every row, so the gap between them shows the cost of unplanned work. A step-up retry is not a new wave: it counts in its wave's actual.
- **Idempotence.** A plan carries one Cost table. Replacing the Kickoff keeps the table and its expected values. Before any wave has run, re-grouping that changed the waves recomputes the expected columns (say so in chat); after that, a re-plan follows the rule above and no expected value changes.
- **Re-entry.** A driver re-entering a plan keeps the table as it stands and adds rows for waves added since. If the table is missing, it writes one with expected values for every planned wave.
- **Completion.** At [Final completion](plan-progress.md#final-completion-all-groups-done), add `actual tokens` and `actual $` columns. Each row's actuals are the sum of its [Token log](plan-tokens.md#token-line-format) lines across models: billed tokens, and dollars. A wave row sums its `wave-N` and `review-wave-N` lines, the `kickoff` row its `kickoff` lines, the `orchestrator` row the `orchestrator-*` lines, and the `escalations` row the `escalate-wave-*` lines. A wave that never ran shows actual `—`. Mark an actual `(heuristic)` or `(output est.)` when any line it sums carries that label, and `(combined)` when a `(combined: <rows>)` line names its row. The completed table is the plan's cost breakdown; the Token log keeps the per-model detail.

Completed, with a fix-up wave after wave 1's review:

    | wave | expected tokens | expected $ | actual tokens | actual $ |
    |---|---|---|---|---|
    | 1 [exec] m1 s1-s3 | ~4.0M | ~$1.6 | … | … |
    | 1-fix [exec] m1 s2 | — | — | … | … |
    | 2 [deep] m2 s1 | ~6.1M | ~$3.2 | … | … |
    | 3 [fast] m3 s1-s4 | ~3.7M | ~$0.27 | … | … |
    | kickoff | ~1.5M | ~$1.0 | … | … |
    | **Total** | ~15M | ~$6.1 | … | … |
