# Plan tokens

Where a session's token counts come from. Part of the plan-execution standard; [plan-execution.md](plan-execution.md) is the index and holds the rules every reader needs (the fail-closed rule, delegating).

Inside a run, [solo.md](solo.md#waiting-cheaply) wins: the milestone file's header carries one budget, each check-in reports spend against it, and crossing it is a check-in item. `personal-plan-orchestrate`'s `token_tally.py` does the counting for Claude Code from the rules below ([`waiting.md`](../../personal-plan-orchestrate/waiting.md#budget)); a child on another harness reports its own figure, and one that can't measure is `unknown`. Nothing is written into a plan file per wave.

## Token accounting — source precedence

Take token counts from the most accurate source available, in this order. Each source yields four counts: uncached input (`input`), cache read, cache write and output. Dollars are the [cache-aware formula](plan-models.md#model-price-table) over those counts at the model's rate, and a total sums each model's dollars at its own rate, never a blended rate over summed tokens.

**1. Real usage the agent can read.**

| Harness | Where to read | Fields | Normalize |
|---|---|---|---|
| Claude Code | `~/.claude/projects/<slug>/<session-id>.jsonl`, where `<slug>` is the working directory with every character other than a letter or digit turned into `-` (`/Users/gary/src/github.com/x` is `-Users-gary-src-github-com-x`; a slug over 200 characters is cut there and gets a hash suffix, so match it by prefix) and the id is `$CLAUDE_CODE_SESSION_ID` (without it, the newest `.jsonl` there). Subagents and workflow agents: `<session-id>/subagents/**/agent-*.jsonl` | `message.usage` on assistant lines: `input_tokens` (uncached), `cache_read_input_tokens`, `cache_creation.ephemeral_5m_input_tokens` and `ephemeral_1h_input_tokens`, `output_tokens` (thinking included). Price by `message.model` | One call spans several lines that repeat its usage, so dedupe by `message.id`; summing lines counts about 2×. Take a call's usage from its line with `stop_reason`, which carries the final counts; main-session lines always have one. A call without one (almost every Opus call in a subagent file) logs a streaming placeholder (1-24) as `output_tokens`: keep its exact input-side counts, estimate its output at about 1,000 tokens, and label the figure `(output est.)` |
| Codex | `$CODEX_HOME/sessions/**/rollout-*-<thread-id>.jsonl` (default `~/.codex`; the id is `$CODEX_THREAD_ID`) | `token_count` events, `info.total_token_usage`: `input_tokens`, `cached_input_tokens`, `cache_write_input_tokens`, `output_tokens`, `reasoning_output_tokens` | `input_tokens` includes cached tokens: input = `input_tokens` - cached - cache write. `output_tokens` already includes reasoning. Subagents write their own rollout files, linked by `session_id` and `parent_thread_id`; the parent's totals exclude them, so add them |
| Gemini CLI | The newest `~/.gemini/tmp/<project>/chats/*.jsonl` (the shell carries no session id). Subagents: `chats/<parentSessionId>/` | Per-message `tokens`: `input`, `cached`, `output`, `thoughts` | `input` is the whole prompt, cached included: input = `input` - `cached`. `thoughts` sits outside `output` but bills as output: output = `output` + `thoughts`. There is no cache-write field (implicit caching has no write charge), so cache write is 0 |
| `grok` | `grok usage <session-id>`, the id from the newest row of `grok sessions list` in the working directory (`$GROK_SESSION_ID` is set only for hooks; the agent's shell gets `GROK_AGENT=1`). A headless `grok -p --output-format json` run carries the counts in its result | `grok usage`: `session`: `inputTokens`, `cachedReadTokens`, `cacheCreationTokens`, `outputTokens`, and `modelUsage` per model. Headless: `usage`: `inputTokens`, `cacheReadTokens`, `cacheWriteTokens`, `outputTokens`, and `modelUsage` | `grok usage`: `inputTokens` includes cached tokens: input = `inputTokens` - cache read - cache write. Headless `usage.inputTokens` is already uncached. `outputTokens` includes reasoning in both. Finished subagents are included; `grok usage <subagent_id>` shows one |
| Grok Build Desktop, Muse Code, Antigravity CLI | Nothing: their transcripts carry no usage (Antigravity CLI: none documented as of 2026-12-03) | | Grok Build Desktop: source 2, else 3. Muse Code and Antigravity CLI: source 3 |

A unit run in its own session is that session's total plus its subagents'. When one session ran more than one unit, take only that unit's calls, or the difference between the cumulative totals at its start and end. The in-progress final turn isn't flushed yet: a small tail, ignore it.

- **Exact Claude Code totals after the session ends.** When the session process exits, Claude Code appends a cumulative `cost-state` record to the main transcript: `modelUsage.<model>` with `inputTokens`, `cacheReadInputTokens`, `cacheCreationInputTokens`, `outputTokens` (which already includes `thinkingTokens`) and `costUSD`, plus `totalCostUSD`, covering the main loop and its subagents. It is exact but absent while the chat is live, so a figure marked `(output est.)` for a session that has ended can be replaced from it. Headless `claude -p --output-format json` returns the same `modelUsage` and `total_cost_usd`.
- **Never price** the `Agent` tool result's `usage` or `totalTokens`, or a Workflow notification's `subagent_tokens`: each covers only an agent's final request.

Real usage is exact. An `(output est.)` figure is good to about ±20% on dollars: output is about 30% of an agent's cost, and real calls average about 600-1,200 output tokens.

**2. Usage the Owner pastes.** On the Grok Build Desktop, that is the [usage dashboard](https://grok.com/dashboard/usage)'s CSV export (the rows for the wave's models and time span; a subagent's usage shows on its model's row). In the CSV, `Input (w/o Cache Write)` is input and `Input (w/ Cache Write)` is cache write, next to `Cache Read` and `Output Tokens`; check that the four sum to `Total Tokens` (the columns are as Cursor's export had them; recheck them on the first export). The legacy `agent -p --output-format json` is gone with its CLI. Price with the formula above, not the CSV's `Cost` column. Pasted usage is exact.

**3. Accumulation heuristic.** For the Grok Build Desktop, Muse Code and any other harness without readable usage. Over the stretch of a chat the figure covers, count the model calls `N` (about one per tool-call round, plus the final reply), the characters read (prompts, file reads, tool outputs) and the characters written (chat text, tool-call arguments, file writes):

    S            = 50_000                                          base context sent with every call
    T0           = transcript tokens before the stretch            0 for a chat's first stretch
    T            = (chars_read + chars_written) / 2.5 + 500 × N    transcript tokens the stretch adds
    C0           = S + T0                                          context at the stretch's first call
    billed_input = N × C0 + N × T / 2
    cache_write  = T + the whole context at each cold start
    cache_read   = max(0, billed_input - cache_write)
    output       = 500 × N + chars_written / 2.5
    input        = 0

`T0` is the same count, characters / 2.5 plus 500 per call, over the chat's earlier calls. A **cold start** is a chat's first call, or the first call after a pause longer than the 5-minute cache TTL (a gate waiting on a human, or a parent idle while its subagent works): that call writes the whole context again, which is `C0` at the stretch's first call and more after a later pause. A chat covered by a single figure has `T0` = 0 and one cold start, so its cache write is `S + T` and its billed input `N × S + N × T / 2`.

Every call re-sends the whole context, so billed input grows with calls × context, almost all of it cache reads. The 500 tokens per call cover hidden thinking and tool-call framing, and Claude's tokenizer averages about 2.4 characters per token. A single count of the characters seen misses all of that and understates dollars about 7×. Label the figure `(heuristic)`.

Fitted on whole Claude Code agents running Opus 5.5 at xhigh on research, review and markdown editing, the heuristic lands within ±25% of real dollars there (median real/predicted 0.94; 91% of agents within 1.25×). App-code steps that run builds and tests have bigger tool outputs and different call counts, so expect a wider spread on them. Off Claude Code its constants are uncalibrated: GPT and Gemini tokenizers run nearer 4 characters per token, and the Grok Build Desktop's base prompt size is unknown, so a figure there can be off by 2× or more.

The Model price table covers every harness in the picker; use its row for the model the unit ran on. Every figure is API-equivalent at list rates ([Model price table](plan-models.md#model-price-table)), not the bill.
