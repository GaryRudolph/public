# Plan models

Which model and effort runs each tier in each harness, and what each model costs. The one file here with model names, prices and benchmark scores that change month to month. Part of the plan-execution standard; [plan-execution.md](plan-execution.md) is the index and holds the rules every reader needs (the fail-closed rule, delegating).

Contents:

- [Model picker](#model-picker)
- [Harness notes](#harness-notes)
- [How the tiers compare](#how-the-tiers-compare)
- [Model price table](#model-price-table)

## Model picker

*As of 2026-12-22.* One row per harness, one column per tier, effort in parentheses. "Switch harness" means the harness has nothing at that tier: run that wave in Claude Code or the Grok Build Desktop. Cursor became Grok Build on 2026-11-30: the Grok Build Desktop row is the app formerly called Cursor, and the `grok` row is the Grok Build CLI (the `grok` command) on Grok Build's own models. Gemini 4 runs only in Antigravity CLI (`agy`), which replaced Gemini CLI for everyone but Code Assist Enterprise.

| Harness | `[xdeep]` | `[deep]` | `[exec]` | `[fast]` |
|---|---|---|---|---|
| Claude Code | `/model fable` (xhigh); audit-shaped as a child session: `/model opus` (xhigh) plus ultracode | `/model opus` (high) | `/model sonnet` (high) | `/model haiku` (medium) |
| Grok Build Desktop | `claude-fable-5-2[effort=xhigh]` | `claude-opus-5-6[effort=high]` | `grok-4-7[effort=high,fast=false]` (alt: `claude-sonnet-5-6[effort=high]`) | `claude-haiku-5-5[effort=medium]` |
| Codex | switch harness | `gpt-6.2-sol` (max) | `gpt-6.2-sol` (medium) | `gpt-6-luna` (low) |
| Antigravity CLI | `gemini-4-neon` (xhigh) | `gemini-4-neon` (medium) | `gemini-4-hydrogen` (medium) | `gemini-4-hydrogen` (low) |
| Muse Code | switch harness | `muse-wonder-1.0` (xhigh) | `muse-spark-1.3` (max) | `muse-ember-1.0` (low) |
| `grok` | switch harness | `grok-4.7` (xhigh) | `grok-4.6` (xhigh) | `grok-4.6` (low) |

The rubric, five rules:

1. **Name the effort every time.** Claude Code starts Fable, Opus, Sonnet and Haiku at `medium`, so a bare `/model` runs every tier but `[fast]` below its row.
2. **Escalate by model, not effort.** A step that stalls moves up one tier (`[fast]` → `[exec]` → `[deep]` → `[xdeep]` → the Owner). Never raise effort inside a row: Sonnet at xhigh (49.9%, $3.13) is no better than Opus at medium (50.0%, $2.85), and below Opus at high.
3. **No `max` on a Claude model.** On CursorBench 4.1 it buys 1.4 to 2.5 points for 1.8× to 2.7× the cost (Opus 5.5 58.1% at $11.88 against 56.7% at $6.54; Fable 5.2 61.3% at $48.11 against 58.8% at $17.84), and Claude Code's docs call it prone to overthinking.
4. **Doubt resolves down** ([Tiers](plan-tagging.md#tiers)).
5. **The author never judges its own work.** The reviews are the harness's own, at the level review-agent.md sets (the review routing note below).

Notes:
- **Claude Code uses version-less aliases.** `fable`, `opus`, `sonnet`, and `haiku` resolve to the newest model of each family (Fable 5.2, Opus 5.6, Sonnet 5.6, Haiku 5.5 today), so the row never needs a version bump. Set effort with `/effort <level>`. A level typed after `/effort`, or confirmed with `Enter` in its slider, is saved as that model's default and carries into its next chat, so every Next model row names its level, even a model's default; `s` in the slider (v2.1.257+) keeps a level to the session. On Pro, Max, and Team plans Fable bills to usage credits and asks for consent first.
- **Review routing.** The reviews are the harness's own, not a model this file pins: `/code-review` in a PR's draft round at the level [review-agent.md](review-agent.md#agent-reviews-on-a-pr) "Review levels" gives its tier and risk tags, and `personal-codebase-review` at the main review ([solo.md](solo.md#review-in-three-layers-each-once)). Each run costs about 0.6× a [medium step](plan-cost.md#expected-cost), mostly input (cache reads and writes are about 70% of it), so point it at the diff rather than the whole repo: cost scales with calls × context. Where a harness has no review of its own, the reviewer is a fresh read-only subagent on the row one above the author's, capped at Opus, and never the author's own model at the same effort.

Before an ultracode run, or on any harness but Claude Code, read your part of [Harness notes](#harness-notes): effort flags, model IDs, billing and limits.

## Harness notes

- **Ultracode** is Claude Code's multi-agent orchestration mode: Claude writes and runs workflow scripts that fan the work out to many subagents in parallel, keeping intermediate results in script variables instead of its context. Turn it on for one prompt with the keyword `ultracode`, for a session with `/effort ultracode` (it keeps the session's level, so xhigh after `/effort xhigh`), or launch with `claude --effort ultracode` (xhigh with ultracode on), and off with `/effort ultracode off`. It opts into large runs (no 25-agent warning, no approval prompts in auto mode, up to 1,000 agents a run), so keep it off by default and use it only on audit-shaped `[xdeep]` steps ([upgrade checklist](plan-tagging.md#xdeep-upgrade-checklist)): don't leave `"ultracode": true` on in settings. Ultracode's agents run on the session's model unless the script names one, which is why an audit-shaped step runs on Opus rather than Fable: on Opus it costs about 22× a solo xhigh step ([Expected cost](plan-cost.md#expected-cost)). Anthropic measured fan-out saving money only on work larger than one context or split into independent pieces with workers on a cheaper model; when the work is one dependent chain, or fits in one context, the solo model came out ahead in every case measured. So a cross-repo plan, one dependent chain, runs without it. It fans out inside one unit, so the plan's unit boundaries still hold. The Grok Build Desktop has no ultracode equivalent. `personal-plan-orchestrate` runs an audit-shaped `[xdeep]` step as a child session whose prompt opens with `ultracode` (`personal-plan-orchestrate`'s `briefs.md` "Other children"); a unit the root or a subagent runs never gets it, and its `[xdeep]` steps are Fable at xhigh alone.
- **Grok Build billing: one included pool, and third-party models at list price.** On The X Subscription, one weekly pool covers Grok Build's own models (Grok 4.7, 4.6 and 4.5, Composer 2.5) in the desktop and `grok` alike. Third-party models (Anthropic, OpenAI, Google) bill at provider list price from prepaid credit, and only on Premium and above: Plus and Free have none, so there the Claude slugs aren't offered and the desktop runs the `grok` row's models. Legacy Cursor plans keep two monthly pools, Included Models and Other Models. A subagent that names a third-party model bills as third-party usage even under an Auto or Grok parent. Auto's Cost mode draws from the pool whatever model serves it; on Teams and Enterprise its Balance and Intelligence modes bill the routed model. Teams and Enterprise add the Grok Build Token Rate, $0.25/Mtok, on third-party models; Grok Build's own models are exempt. Pin the model at every tier.
- **In the desktop, prefer the included pool when it's close.** Take Grok over a third-party model when it scores within about 5 points on CursorBench. That puts `[exec]` on Grok 4.7 at high: 46.0% on CursorBench 4.1, ahead of the Sonnet alt at high (43.8%). The pool is the saving, not the per-task price: at list, Grok 4.7 high costs $6.88 a task against Sonnet high's $1.41. `[deep]` stays on Opus 5.6 (Grok 4.7 at xhigh is 48.6%). Once the weekly pool runs out and more use bills from credit, move `[exec]` to the Sonnet alt. This decides the model only; cost figures still use list rates ([Model price table](#model-price-table)).
- **Desktop `[fast]` is Haiku 5.5 at medium**, as in Claude Code: 34.2% at $0.17 a task on CursorBench 4.1. Composer 2.5, the old pick from the included pool, has no CursorBench 4.1 result and no successor, so it left the picker.
- **Desktop slugs** use the bracket parameters from the desktop's [subagent docs](https://docs.grok.com/build/agents-window/subagents#model-configuration) (`[effort=...]`, `[fast=false]`). Grok Build publishes no full ID list, and the legacy `agent --list-models` is gone with its CLI: confirm an ID in the desktop's model picker. `grok models` lists what the same account offers, under `grok`'s own spellings (`grok-4.7`, not `grok-4-7`). Every slug names its effort, since the desktop's defaults differ from Claude Code's. Fable in the desktop needs the data-retention opt-in under Privacy Mode, and the desktop reroutes guardrail-tripped Fable requests to Opus; where Fable isn't offered, `[xdeep]` runs `claude-opus-5-6[effort=xhigh]`.
- **Codex** runs the GPT-6.2 family (2026-11-17). Set effort with `/model` → "More reasoning…", `model_reasoning_effort` in `config.toml` (`low` through `max`), or `-c model_reasoning_effort='"max"'`. Skip `ultra`: it hands delegation to the model, and these plans do their own delegation. `[xdeep]` switches harness: on FrontierCode 2.0, GPT-6.2 Astra at max (44.2%, $5.97) is no better than Sol at max (43.8%, $1.29), and both trail Opus 5.5 (47.3%) and Fable 5.2 (50.2%). Sol at max is the cheapest strong row in the picker.
- **Antigravity CLI** (`agy`) sets effort with `--effort`, `/effort` or `/model` ("Extra" is `xhigh`); only Neon and Hydrogen take `xhigh`. Confirm the plain model IDs with `agy models`: Google documents only `gemini-4-neon-xhigh`. Neon and Carbon need a Pro, Ultra or Enterprise plan. On CursorBench 4.1 Gemini 4 Neon leads every model (xhigh 65.4% at $10.67; medium 57.7% at $3.07, above Opus 5.5 high), but on FrontierCode 2.0 Neon at high (46.2%) trails Opus 5.5 and Fable 5.2, so the Claude rows stay. Hydrogen at low is weak (23.9%); use it only for steps that pass the [`[fast]` checklist](plan-tagging.md#fast-downgrade-checklist). Gemini CLI says it isn't tuned for Gemini 4.
- **Muse Code** runs Meta's Muse family: Wonder 1.0 (2026-10-12) for `[deep]` (FrontierCode 2.0 25.3% at $3.79, far below the Claude rows), Spark 1.3 for `[exec]` (CursorBench 4.1 41.9% at max), Ember 1.0 (2026-11-09) for `[fast]`, unbenchmarked at low. Meta documents no effort control for Muse Code; confirm `--reasoning-effort` or `/effort` still work. Don't use the `-contributor` models on private code: they cost a tenth as much because Meta trains on your data.
- **`grok`** (the Grok Build CLI, 2.x) sets effort with `/model <id> <effort>`, `/effort`, `grok --effort <level>`, or `[models] default_reasoning_effort` in `~/.grok/config.toml`; `grok models` lists the IDs. Its `Task` subagents take the effort in the model slug (`grok-4.7-low` to `grok-4.7-xhigh`, checked on 2.0.9 on 2026-12-03); on the Free plan a spawn naming `grok-4.7-low` was refused, and only spawns that name no `model` ran, on the parent's model. On CursorBench 4.1 Grok 4.6 beats 4.7 below xhigh: 44.3% at $5.26 at xhigh against 4.7 medium's 42.5%, and 33.1% at $1.76 at low against 4.7 low's 31.5%. The `grok-build-0.1` model is gone; `grok-build` in `config.toml` now names `grok`'s default agent, not a model. Since 2.0, `/model` also lists third-party models on Premium and above; where `grok models` shows the Claude IDs, the desktop row's Claude models run in `grok` too, at the same list rates.
- **`[xdeep]` outside Claude Code and the Grok Build Desktop.** Only Antigravity CLI has a model clearly above its own `[deep]` pick. Codex, Muse Code and `grok` on its own models switch harness for `[xdeep]` waves.

## How the tiers compare

Claude Code's rows on [CursorBench 4.1](https://cursor.com/evals) (2026-11-18), the one public coding benchmark that runs all four at these efforts with a cost per task. The Opus and Sonnet figures here and below were measured on 5.5 and stand in for 5.6, which lists at the same rates. "Better" is the relative gain in score; points are in parentheses.

| Tier | Model (effort) | Score | $/task | Over the tier below | Over Sonnet high (`[exec]`) |
|---|---|---|---|---|---|
| `[fast]` | Haiku 5.5 (medium) | 34.2% | $0.17 | n/a | 22% worse (−9.6) for 12% of the cost |
| `[exec]` | Sonnet 5.5 (high) | 43.8% | $1.41 | 28% better (+9.6) for 8.3× the cost | baseline |
| `[deep]` | Opus 5.5 (high) | 54.5% | $3.87 | 24% better (+10.7) for 2.7× | 24% better (+10.7) for 2.7× |
| `[xdeep]` | Fable 5.2 (xhigh) | 58.8% | $17.84 | 8% better (+4.3) for 4.6× | 34% better (+15.0) for 12.7× |

Each rung up buys less and costs more. `[deep]` over `[exec]` is the best trade on the ladder; `[xdeep]` over `[deep]` is the worst, which is why the [upgrade checklist](plan-tagging.md#xdeep-upgrade-checklist) gates it. Other coding results agree on the order at the top: [FrontierCode 2.0](https://cognition.com/frontiercode) (2026-11-24) has Fable 5.2 xhigh at 50.2% against Opus 5.5's best, 47.3% at max, and FrontierSWE v2 69.9% against 62.3%.

The runners-up, and why they lost:

| Instead of | Runner-up | Why not |
|---|---|---|
| Haiku medium | Sonnet low: 31.8%, $0.44 | Lower score at 2.6× the cost |
| Sonnet high | Sonnet medium: 34.3%, $0.63 | 9.5 points down; re-running its misses at high costs more than running high |
| Opus high | Opus medium: 50.0%, $2.85 | 4.5 points down to save about $1 a task |
| Fable xhigh | Opus xhigh: 56.7%, $6.54 | Only 2.2 points over Opus high, and the same model that just failed the step. Kept for audit-shaped steps under ultracode, where a Fable fan-out would multiply the 4.6× |
| Fable xhigh | Fable high: 56.5%, $10.51 | No better than Opus xhigh, at 1.6× its cost |

One to watch, no change: Haiku 5.5 at xhigh (45.2%, $0.56) edges Sonnet high on CursorBench 4.1, but Sonnet high beats Haiku at max on Terminal-Bench 4.0 (43.0% against 39.2%).

## Model price table

Standard list rates in USD per million tokens for every model in the picker. Grok Build charges provider list price for third-party models with no markup, apart from the Teams and Enterprise token rate above. Effort and bracket parameters don't change the rate; Fast variants do.

**Agent costs are API-equivalent.** Every agent cost a standard or skill computes (expected costs, the run budget, `token_tally.py`'s figures) prices tokens at these provider API list rates, cache tiers included, whatever the harness actually bills. Included usage, subscriptions, credits, Grok Build's pools and harness surcharges don't change the figure. That keeps costs comparable across harnesses and over time, and measures what a plan consumed rather than what a billing plan absorbed. Label the figures `API-equiv`. Pools and plan limits only inform which model runs a wave (the Grok Build Desktop bullets above). A model with no published API rate shows `n/a` and stays out of totals.

| Model | Used by | Input | Cached input | Output |
|---|---|---|---|---|
| `claude-fable-5-2` | `[xdeep]`: Claude Code `fable`, Grok Build Desktop | $8.00 | $0.20 | $40.00 |
| `claude-opus-5-6` | `[deep]`, audit-shaped `[xdeep]`: Claude Code `opus`, Grok Build Desktop | $4.00 | $0.20 | $20.00 |
| `claude-sonnet-5-6` | `[exec]`: Claude Code `sonnet`, Grok Build Desktop alt | $2.00 | $0.10 | $10.00 |
| `claude-opus-5-5` | older token lines | $4.00 | $0.20 | $20.00 |
| `claude-sonnet-5-5` | older token lines | $2.00 | $0.10 | $10.00 |
| `claude-haiku-5-5` | `[fast]`: Claude Code `haiku` (prompts of 100k tokens or less; $0.50 / $0.05 / $2.50 above) | $0.10 | $0.01 | $0.50 |
| `claude-haiku-4-5` | older token lines | $1.00 | $0.10 | $5.00 |
| `grok-4-7` / `grok-4.7` | Grok Build Desktop, `grok` | $2.00 | $0.50 | $6.00 |
| `grok-4.6` | `grok` | $2.00 | $0.50 | $6.00 |
| `gpt-6.2-sol` | Codex | $2.00 | $0.10 | $10.00 |
| `gpt-6-luna` | Codex | $0.10 | $0.01 | $0.50 |
| `gemini-4-neon` | Antigravity CLI | $3.00 | $0.15 | $15.00 |
| `gemini-4-hydrogen` | Antigravity CLI | $1.50 | $0.075 | $7.50 |
| `muse-wonder-1.0` | Muse Code | $4.00 | $0.20 | $20.00 |
| `muse-spark-1.3` | Muse Code | $1.25 | $0.15 | $4.25 |
| `muse-ember-1.0` | Muse Code | $0.10 | $0.004 | $0.50 |

Long-context surcharges: Grok 4.7 past 256k input runs as Grok 4.7 500k in Grok Build, at double every rate (past 200k on xAI's API). GPT-6.2 Sol is $4.00 / $0.20 / $15.00 above 272k. Claude Haiku 5.5 is $0.50 / $0.05 / $2.50 for a call whose prompt (input plus cache reads and writes) is over 100k; the other Anthropic models have none. Muse Ember 1.0's rates hold to 200k.

*As of 2026-10-01 (Claude rates: 2026-12-22; Grok Build: 2026-12-04). Sources: [Claude pricing](https://platform.claude.com/docs/en/about-claude/pricing), [Grok Build models and pricing](https://docs.grok.com/build/agents-window/models-and-pricing), [OpenAI pricing](https://developers.openai.com/api/docs/pricing), [Gemini pricing](https://ai.google.dev/gemini-api/docs/pricing), [Meta pricing](https://dev.meta.ai/docs/pricing-rate-limits), [xAI pricing](https://docs.x.ai/developers/pricing).*

On Claude Code, price by the model the alias resolved to (read it from `message.model`).

Cache-aware cost formula, which prices every token figure:

    cost_usd ≈ ( uncached_input      × in_rate
               + cache_read_input    × cached_rate
               + cache_write_5m      × in_rate × 1.25
               + cache_write_1h      × in_rate × 2.00
               + output_tokens       × out_rate ) / 1_000_000

`output_tokens` includes reasoning tokens; [source precedence](plan-tokens.md#token-accounting--source-precedence) says how to normalize each harness's counts to these terms. `cached_rate` is the table's cached-input column. The write multipliers are Anthropic's (5-minute write = 1.25×, 1-hour write = 2.00× the input rate); GPT-6 also bills writes at 1.25×. The other providers charge no write premium, so their cache writes price at 1.00× the input rate.
