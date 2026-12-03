Today the model picker in `plan-execution.md` runs `[xdeep]` on Opus 5.5 at xhigh, only 2.2 points above `[deep]`'s Opus high on CursorBench 4.1, and its own note said to revisit when the next Fable shipped. Fable 5.2 shipped on 2026-11-09. Each tier also carries an alternate effort or model, `max` is allowed "where a gain is measured", and about 15 bullets of benchmark citations hide the actual levels. The rows for other harnesses date from 2026-10-01 and name models that have since been replaced.

This makes the picker a short rubric: one model at one effort per tier, stalls escalate by model and never by effort, and no Claude tier runs at `max`. `[xdeep]` moves to Fable 5.2 at xhigh, except audit-shaped steps under ultracode, which stay on Opus. Orchestrate's workflow follows: `[xdeep]` workers run Fable, and the separate Fable step-up and the `max` launch option are gone. Every harness row is refreshed as of 2026-12-03, and the standards README gets the tier comparison for people.

## Before and after

Claude Code, by tier:

| Tier | Before | After | CursorBench 4.1 |
| --- | --- | --- | --- |
| `[xdeep]` | Opus xhigh (alt Fable 5.1 xhigh; `max` where measured) | Fable 5.2 xhigh; Opus xhigh + ultracode when audit-shaped | 58.8%, $17.84 |
| `[deep]` | Opus high (medium for interactive planning) | Opus high | 54.5%, $3.87 |
| `[exec]` | Sonnet high | Sonnet high | 43.8%, $1.41 |
| `[fast]` | Haiku medium (alt Sonnet low) | Haiku medium | 34.2%, $0.17 |

Orchestrate launch arguments (`plan-segment.js`):

| Argument | Before | After |
| --- | --- | --- |
| `[xdeep]` worker | Opus xhigh | Fable xhigh |
| `stepUp: "fable"` | Fable xhigh worker, gates 6 and 7 | gate 0 (nothing above `[xdeep]`) |
| `max: true` | `[xdeep]` or Fable worker at max, gate 7 | gate 0 |
| `[xdeep]` reviewer | Opus xhigh | Opus xhigh (unchanged) |

Other harness rows (`[xdeep]` / `[deep]` / `[exec]` / `[fast]`):

| Harness | Before | After |
| --- | --- | --- |
| Cursor | Opus xhigh / Opus high / Grok 4.7 high / Composer 2.5 | Fable 5.2 xhigh / Opus high / Grok 4.7 high / Haiku medium |
| Codex | 6 Astra xhigh / 6.1 Sol xhigh / 6.1 Sol medium / Luna low | switch / 6.2 Sol max / 6.2 Sol medium / Luna low |
| Gemini CLI → Antigravity CLI | switch / 3.1 Pro high / 3.8 Flash high / 3.5 Flash-Lite low | Neon xhigh / Neon medium / Hydrogen medium / Hydrogen low |
| Muse Code | switch / Spark 1.3 xhigh / medium / low | switch / Wonder 1.0 xhigh / Spark 1.3 max / Ember 1.0 low |
| Grok Build | switch / 4.7 xhigh / 4.7 high / grok-build-0.1 | switch / 4.7 xhigh / 4.6 xhigh / 4.6 low |

## Review guide

Review tier: [study], every plan's model routing changes and two orchestrate launch arguments now fail at gate 0
Blast radius: every tagged plan and orchestrate run; an `[xdeep]` step costs about 5× a `[deep]` step instead of about 2×. Docs and one workflow script; revert is clean
Review time: ~10 min

1. [study] [plan-execution.md](https://github.com/GaryRudolph/public/compare/main...claude/gracious-gauss-cenxfj#diff-e60c1d503447fa58c5d17cc350a5335d5c12bf1a5be635b6c17c97c284cf7b4e): the rubric's five rules and the comparison table say what you want; the other harness rows match the sources cited
2. [check] [plan-segment.js](https://github.com/GaryRudolph/public/compare/main...claude/gracious-gauss-cenxfj#diff-61ba8e1bff88d5fc5f33eb456c12ed2babcb328d7f2409ee7e508d041d8a9087): `ROUTE.xdeep` is Fable, `fable` is out of `CHAIN`, `max` is rejected rather than ignored
3. [check] [plan-segment-test.mjs](https://github.com/GaryRudolph/public/compare/main...claude/gracious-gauss-cenxfj#diff-91d2ca0dc16cb2a924482e8f842674ab2bfb27ebf2a17f924df51002a85a104c), [orchestrate_check.py](https://github.com/GaryRudolph/public/compare/main...claude/gracious-gauss-cenxfj#diff-8046015a64927386f63934ea19fe1a2ecdd603b1769809d3ea39a8e8e90508fa), [test_token_tally.py](https://github.com/GaryRudolph/public/compare/main...claude/gracious-gauss-cenxfj#diff-97086f127476dcfd9362ab009476fa603b188818ee765aed6f8531bd049d8fef): the rewritten step-up and max tests still cover gates 6, 7 and 0
4. [skim] orchestrate and model-tiers docs, the Cursor adapter, `token_tally.py`, the two READMEs

## Validation

- `make -C agents validate test`: pass. Orchestrate suites: plan_state 59/59, check_wave 22/22, orchestrate_gate 61/61, token_tally 10/10, plan-segment 60/60; `orchestrate_check.py` agrees.
- Model IDs for Antigravity CLI (`agy models`), Muse Code's effort flag and Cursor's bracket slugs: not run, no access to those harnesses here; the picker says to confirm each.

## Rollback

Revert the squash commit. Nothing persists: a plan whose Kickoff already names Opus xhigh for `[xdeep]` runs whatever the picker says at launch.

<details open>
<summary>[study] The rubric</summary>

- Five rules: name the effort every time (Claude Code defaults all four models to medium); escalate by model, not effort; no `max` on a Claude model; doubt resolves down; review one row up, capped at Opus.
- "How the tiers compare" gives each tier's CursorBench 4.1 score and cost, against the tier below and against Sonnet high. A runners-up table says why each alternate lost.
- Sources: CursorBench 4.1 (2026-11-18), FrontierCode 2.0 (2026-11-24), Anthropic's Fable 5.2 announcement and effort docs, Claude Code's model-config docs. New expected-cost rows are marked est. with their basis.
- Pruned from the price table: Fable 5.1, Composer 2.5, GPT-6 Astra, GPT-6.1 Sol, Gemini 3.x, grok-build-0.1. Kept `claude-haiku-4-5`, since token-tally tests price it.

</details>

<details>
<summary>[check] Orchestrate routing</summary>

- `ROUTE` and `REVIEWER` lose their `fable` rows; `PREMIUM` is `[xdeep]` alone, so drafts apply only there and the unattended retry still never runs at `[xdeep]`.
- A launch with `max` or a step-up past `[xdeep]` is gate 0 and spawns nothing; tests assert both.
- `token_tally`'s forced-model check now flags an Opus-run `[xdeep]` worker as misrouted.

</details>

<details>
<summary>[skim] Docs</summary>

- Orchestrate `SKILL.md`, `gates.md`, `kickoff.md` and both adapters drop the Fable step-up and `max`. The Cursor adapter moves `[fast]` from Composer to Haiku.
- The standards README's Plan Execution entry carries the tier table; the plugin README links to it from tag-tiers.

</details>

Decisions: Cursor's `[deep]` stays on Opus although Gemini 4 Neon medium beats it on CursorBench 4.1 (57.7% vs 54.5%), because FrontierCode 2.0 puts Neon below Opus. Cursor was renamed Grok Build on 2026-11-30; the rename is left to a separate change.

Assisted-by: Claude Code

https://claude.ai/code/session_01BNKwNY8xSRcii56djLApQj
