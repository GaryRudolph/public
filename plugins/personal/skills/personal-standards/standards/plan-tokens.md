# Plan tokens

Where a run's token counts come from and how they're written into the plan. Part of the plan-execution standard; [plan-execution.md](plan-execution.md) is the index and holds the rules every reader needs (review gate, STOP gate semantics, delegating).

Inside a run, [solo.md](solo.md) wins where it differs. A run keeps one token budget in the milestone file's header, reports spend against it at each check-in, and treats crossing it as a check-in item ([solo.md](solo.md#waiting-cheaply)). The Token log below is for a plan run the old way and stays until the orchestrator rework retires its scripts.

Contents:

- [Token accounting — source precedence](#token-accounting--source-precedence)
- [Token line format](#token-line-format)

## Token accounting — source precedence

Take token counts from the most accurate source available, in this order. Each source yields the four counts a [token line](#token-line-format) shows: uncached input, cache read, cache write and output.

**1. Real usage the agent can read.**

| Harness | Where to read | Fields | Normalize |
|---|---|---|---|
| Claude Code | `~/.claude/projects/<slug>/<session-id>.jsonl`, where `<slug>` is the working directory with every character other than a letter or digit turned into `-` (`/Users/gary/src/github.com/x` is `-Users-gary-src-github-com-x`; a slug over 200 characters is cut there and gets a hash suffix, so match it by prefix) and the id is `$CLAUDE_CODE_SESSION_ID` (without it, the newest `.jsonl` there). Subagents and workflow agents: `<session-id>/subagents/**/agent-*.jsonl` | `message.usage` on assistant lines: `input_tokens` (uncached), `cache_read_input_tokens`, `cache_creation.ephemeral_5m_input_tokens` and `ephemeral_1h_input_tokens`, `output_tokens` (thinking included). Price by `message.model` | One call spans several lines that repeat its usage, so dedupe by `message.id`; summing lines counts about 2×. Take a call's usage from its line with `stop_reason`, which carries the final counts; main-session lines always have one. A call without one (almost every Opus call in a subagent file) logs a streaming placeholder (1-24) as `output_tokens`: keep its exact input-side counts, estimate its output at about 1,000 tokens, and label the line `(output est.)` |
| Codex | `$CODEX_HOME/sessions/**/rollout-*-<thread-id>.jsonl` (default `~/.codex`; the id is `$CODEX_THREAD_ID`) | `token_count` events, `info.total_token_usage`: `input_tokens`, `cached_input_tokens`, `cache_write_input_tokens`, `output_tokens`, `reasoning_output_tokens` | `input_tokens` includes cached tokens: input = `input_tokens` - cached - cache write. `output_tokens` already includes reasoning. Subagents write their own rollout files, linked by `session_id` and `parent_thread_id`; the parent's totals exclude them, so add them |
| Gemini CLI | The newest `~/.gemini/tmp/<project>/chats/*.jsonl` (the shell carries no session id). Subagents: `chats/<parentSessionId>/` | Per-message `tokens`: `input`, `cached`, `output`, `thoughts` | `input` is the whole prompt, cached included: input = `input` - `cached`. `thoughts` sits outside `output` but bills as output: output = `output` + `thoughts`. There is no cache-write field (implicit caching has no write charge), so cache write is 0 |
| `grok` | `grok usage <session-id>`, the id from the newest row of `grok sessions list` in the working directory (`$GROK_SESSION_ID` is set only for hooks; the agent's shell gets `GROK_AGENT=1`). A headless `grok -p --output-format json` run carries the counts in its result | `grok usage`: `session`: `inputTokens`, `cachedReadTokens`, `cacheCreationTokens`, `outputTokens`, and `modelUsage` per model. Headless: `usage`: `inputTokens`, `cacheReadTokens`, `cacheWriteTokens`, `outputTokens`, and `modelUsage` | `grok usage`: `inputTokens` includes cached tokens: input = `inputTokens` - cache read - cache write. Headless `usage.inputTokens` is already uncached. `outputTokens` includes reasoning in both. Finished subagents are included; `grok usage <subagent_id>` shows one |
| Grok Build Desktop, Muse Code, Antigravity CLI | Nothing: their transcripts carry no usage (Antigravity CLI: none documented as of 2026-12-03) | | Grok Build Desktop: source 2, else 3. Muse Code and Antigravity CLI: source 3 |

A wave run in its own chat is that session's total plus its subagents'. When one chat ran more than one wave, take only that wave's calls, or the difference between the cumulative totals at its start and end. The in-progress final turn isn't flushed yet: a small tail, ignore it.

- **Exact Claude Code totals after the session ends.** When the session process exits, Claude Code appends a cumulative `cost-state` record to the main transcript: `modelUsage.<model>` with `inputTokens`, `cacheReadInputTokens`, `cacheCreationInputTokens`, `outputTokens` (which already includes `thinkingTokens`) and `costUSD`, plus `totalCostUSD`, covering the main loop and its subagents. It is exact but absent while the chat is live, so [Final completion](plan-progress.md#final-completion-all-groups-done) uses it to replace the `(output est.)` lines of sessions that have ended, found by the `session <id>` those lines carry. Headless `claude -p --output-format json` returns the same `modelUsage` and `total_cost_usd`.
- **Never price** the `Agent` tool result's `usage` or `totalTokens`, or a Workflow notification's `subagent_tokens`: each covers only an agent's final request.

Real usage is exact. An `(output est.)` line is good to about ±20% on dollars: output is about 30% of an agent's cost, and real calls average about 600-1,200 output tokens.

**2. Usage the Owner pastes.** On the Grok Build Desktop, that is the [usage dashboard](https://grok.com/dashboard/usage)'s CSV export (the rows for the wave's models and time span; a subagent's usage shows on its model's row). In the CSV, `Input (w/o Cache Write)` is input and `Input (w/ Cache Write)` is cache write, next to `Cache Read` and `Output Tokens`; check that the four sum to `Total Tokens` (the columns are as Cursor's export had them; recheck them on the first export). The legacy `agent -p --output-format json` is gone with its CLI. Price with the formula above, not the CSV's `Cost` column. Pasted usage is exact.

**3. Accumulation heuristic.** For the Grok Build Desktop, Muse Code and any other harness without readable usage. Over the stretch of a chat the line covers, count the model calls `N` (about one per tool-call round, plus the final reply), the characters read (prompts, file reads, tool outputs) and the characters written (chat text, tool-call arguments, file writes):

    S            = 50_000                                          base context sent with every call
    T0           = transcript tokens before the stretch            0 for a chat's first line
    T            = (chars_read + chars_written) / 2.5 + 500 × N    transcript tokens the stretch adds
    C0           = S + T0                                          context at the stretch's first call
    billed_input = N × C0 + N × T / 2
    cache_write  = T + the whole context at each cold start
    cache_read   = max(0, billed_input - cache_write)
    output       = 500 × N + chars_written / 2.5
    input        = 0

`T0` is the same count, characters / 2.5 plus 500 per call, over the chat's earlier calls. A **cold start** is a chat's first call, or the first call after a pause longer than the 5-minute cache TTL (a gate waiting on a human, or a parent idle while its subagent works): that call writes the whole context again, which is `C0` at the stretch's first call and more after a later pause. A chat covered by a single line has `T0` = 0 and one cold start, so its cache write is `S + T` and its billed input `N × S + N × T / 2`.

Every call re-sends the whole context, so billed input grows with calls × context, almost all of it cache reads. The 500 tokens per call cover hidden thinking and tool-call framing, and Claude's tokenizer averages about 2.4 characters per token. A single count of the characters seen misses all of that and understates dollars about 7×. Label the line `(heuristic)`.

Fitted on whole Claude Code agents running Opus 5.5 at xhigh on research, review and markdown editing, the heuristic lands within ±25% of real dollars there (median real/predicted 0.94; 91% of agents within 1.25×). App-code steps that run builds and tests have bigger tool outputs and different call counts, so expect a wider spread on them. Off Claude Code its constants are uncalibrated: GPT and Gemini tokenizers run nearer 4 characters per token, and the Grok Build Desktop's base prompt size is unknown, so a line there can be off by 2× or more.

The Model price table covers every harness in the picker; use its row for the model the wave ran on. Every figure is API-equivalent at list rates ([Model price table](plan-models.md#model-price-table)), not the bill.

## Token line format

Every actual token figure a driver reports, logs or sums is a **token line**, one per row, group and model (a parallel orchestrate wave has one per working directory):

    tokens <row> <group-id> (<model>): input ~X / cache read ~R / cache write ~W / output ~Y | ~$C API-equiv

For example:

    tokens wave-2 m2-s1-s3 (claude-sonnet-5-5): input ~1.2k / cache read ~2.1M / cache write ~48k / output ~22k | ~$0.76 API-equiv

- `<row>` names what spent the tokens: `wave-N` for a wave's work (its chat, or a subagent; `wave-N-fix`, `wave-N-fix2`, ... for a [fix-up wave](plan-waves.md#wave-annotation-format)), `review-wave-N` for a [review beat](plan-waves.md#review-beat) or orchestrate's review subagent, `kickoff` for the passive driver's kickoff chat, and `orchestrator-kickoff` (the session that kicked off), `orchestrator-resume` (a later session's start) or `orchestrator-wave-N` for orchestrate's parent; each session's last stretch is logged before it waits or ends. A step-up retry keeps its wave's `wave-N`.
- `<group-id>` is the wave's group identifier with hyphens (`m2-s1-s3`, orchestrate's `{task-id}`). A `kickoff`, `orchestrator-kickoff` or `orchestrator-resume` line uses the plan's base name.
- `<model>` is the slug the tokens ran on, without Grok Build Desktop's bracket parameters or a date suffix (`claude-haiku-4-5-20251001` is `claude-haiku-4-5`), so it names one [price table](plan-models.md#model-price-table) row. A wave that ran two models has two lines.
- `input` is uncached input. A plain `cache write` count is 5-minute writes, or the provider's only kind. Mark 1-hour writes `1h`, and show both kinds when both occur: `cache write ~40k 5m + ~8k 1h`. [Source precedence](#token-accounting--source-precedence) says how to normalize each harness's counts to these four terms.
- Round counts to two significant figures with `k` or `M`. The dollars are the [cache-aware formula](plan-models.md#model-price-table) over the four counts at the model's rates, so the line alone reproduces them. A model with no published rate shows `n/a API-equiv`.
- **Billed tokens** are input + cache read + cache write + output. Every token total, the [Cost table](plan-cost.md#cost-table)'s included, is billed tokens.
- Append `(heuristic)` only when the line came from the accumulation heuristic, and `(output est.)` when only output was estimated (Claude Code calls without a `stop_reason` line). A line with neither label is real usage. An `(output est.)` line ends with `session <id>`, the Claude Code session whose transcript it came from, so a later chat can replace it from that session's `cost-state` record.
- A total sums its lines' counts. Its dollars are the sum of the lines' dollars, each at its own model's rates, never a blended rate applied to the summed tokens.

**Token log.** Both drivers append every token line to a `## Token log` section at the bottom of the plan file, below its counting header, as each row's work finishes, so the lines survive across chats. The kickoff creates the section. The [Cost table](plan-cost.md#cost-table)'s actual columns are summed from it. A line from a better source (usage the Owner pastes, or a `cost-state` record) replaces the lines it covers: the same row, group and model over the same span. Usage that can't be split by row (Grok Build Desktop's CSV can't tell the Opus parent from an Opus `[deep]` subagent in the same minutes) replaces every line for that model in its span with one line, under the row that did most of the work, ending `(combined: <rows>)`.

**Counting header.** The kickoff that writes the Kickoff and the Cost table also writes a counting header directly under the `## Token log` heading, above every token line. It holds what a chat needs to write its own lines for this plan in the harness the waves are expected to run in (at kickoff, the one the Cost table's label names), so a pasted wave or review chat counts and prices from the plan alone, outside the cases the header's last line names. It is a bold label line naming that harness and a short list, about 1-2 KB:

- The line format, in backticks so no header line starts with `tokens`, with the row labels a pasted chat writes (`wave-N`, `review-wave-N`, and `wave-N-fix` and `review-wave-N-fix` for a fix-up wave), the group id with hyphens, the model as its price row names it, and the rounding rule.
- Where that harness keeps usage and how to normalize it: its row of the [source precedence](#token-accounting--source-precedence) table, which on Claude Code includes the dedupe by `message.id` and the `(output est.)` rule. On Grok Build Desktop, Muse Code and Antigravity CLI, the accumulation heuristic instead, in its form for a chat covered by one line (`T0` = 0), with what it counts, its constants, the cold start after each pause past the cache TTL and the `(heuristic)` label.
- One [price table](plan-models.md#model-price-table) row for each model this plan's waves and reviews run in that harness, alts the Next model rows name included, with any long-context surcharge.
- The cache-aware formula in one line, with the cache-write multipliers of those models.
- One line naming the cases that read this standard instead: a chat in another harness (its source-precedence row), a model the header doesn't list (the price table) and, on Grok Build Desktop, usage the Owner pastes (source 2).

A plan carries one counting header. On Claude Code's orchestrate workflow path it isn't used to count, since the parent writes every token line from `token_tally.py` (see [Who updates progress, and how](plan-progress.md#who-updates-progress-and-how)); the plan still carries it for a pasted or passive chat. Replacing the Kickoff or re-entering the plan keeps it, and refreshes it in place when the waves will now run in another harness or on other models (a re-grouping that adds a tier, a [Model picker](plan-models.md#model-picker) change); a plan without one gets one. Never add a second header, and leave the token lines below it as they are. For a Claude Code plan whose waves run Sonnet, Opus and Haiku:

    ## Token log

    **Counting header (Claude Code)**

    - Line, one per model a chat ran, appended below: `tokens <row> <group-id> (<model>): input ~X / cache read ~R / cache write ~W / output ~Y | ~$C API-equiv`. `<row>` is `wave-N`, `review-wave-N`, or `wave-N-fix` and `review-wave-N-fix` for a fix-up wave; `<group-id>` is the wave's group id with hyphens (`m2-s1-s3`); `<model>` is `message.model` without a date suffix (`claude-haiku-4-5-20251001` is `claude-haiku-4-5`). Round counts to two significant figures with `k` or `M`.
    - Usage: `~/.claude/projects/<slug>/$CLAUDE_CODE_SESSION_ID.jsonl` (`<slug>` is the working directory with every character but a letter or digit turned into `-`, matched by prefix when long; without the id, the newest `.jsonl` there), plus its subagents' `<session-id>/subagents/**/agent-*.jsonl` in the same directory. Sum `message.usage` over assistant lines once per `message.id`, from the line with `stop_reason`: input `input_tokens`, cache read `cache_read_input_tokens`, cache write `cache_creation.ephemeral_5m_input_tokens` (with `ephemeral_1h_input_tokens` too, `cache write ~40k 5m + ~8k 1h`), output `output_tokens`. A call with no `stop_reason` line keeps its input-side counts, takes output as about 1,000, and its line ends `(output est.) session <id>`.
    - Rates by `<model>`, $ per Mtok input / cached / output: `claude-opus-5-5` 4.00 / 0.20 / 20.00; `claude-sonnet-5-5` 2.00 / 0.10 / 10.00; `claude-haiku-5-5` 0.10 / 0.01 / 0.50 (0.50 / 0.05 / 2.50 for a call whose prompt is over 100k tokens).
    - `$C` = (input × in + cache read × cached + 5m write × in × 1.25 + 1h write × in × 2.00 + output × out) / 1M.
    - In another harness, or on a model not listed here, count and price per plan-tokens.md "Token accounting — source precedence" and plan-models.md "Model price table" instead.
