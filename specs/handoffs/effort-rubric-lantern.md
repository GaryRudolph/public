# Effort rubric review

Research for the Owner, 2026-12-03. Evaluates the effort levels behind
`[fast]` / `[exec]` / `[deep]` / `[xdeep]` in
`plugins/personal/skills/personal-standards/standards/plan-execution.md`
"Model picker" (snapshot dated 2026-10-01) and proposes a short rubric.
Nothing in the standard or the skills has changed yet.

## Verdict

Three of four tiers are at the right level. `[xdeep]` is stale: the
picker's own revisit trigger ("Revisit when the next Fable ships") fired
on 2026-11-09 with Fable 5.2. The bigger problem is the format: the
levels are buried in about 15 bullets of benchmark citations.

| Tier | Today (Claude Code) | Proposed | Why |
|---|---|---|---|
| `[fast]` | Haiku medium (alt Sonnet low) | Haiku medium, drop the alt | Haiku medium 34.2% at $0.17 beats Sonnet low 31.8% at $0.44 on CursorBench 4.1. Anthropic's start level for agentic coding on Haiku |
| `[exec]` | Sonnet high | Sonnet high (no change) | Medium drops 9.5 points (34.3% vs 43.8%). Sonnet xhigh (49.9%, $3.13) is worse value than Opus medium (50.0%, $2.85), so "never past high, escalate to Opus" still holds |
| `[deep]` | Opus high (medium for interactive planning) | Opus high, drop the medium exception | Medium is 4.5 points down (50.0% vs 54.5%) to save about $1 a task. One level per tier |
| `[xdeep]` | Opus xhigh (alt Fable 5.1 xhigh) | Fable xhigh (Fable 5.2); Opus xhigh only where Fable isn't available | Opus xhigh is only +2.2 over Opus high. Fable 5.2 xhigh leads every coding result published: CursorBench 4.1 58.8% vs 56.7%, FrontierCode 2.0 49.1% vs 45.5%, FrontierSWE v2 69.9% vs 62.3%. A different model also fails differently, which is the point of a step-up after `[deep]` failed |

Fable 5.2 at high (56.5%, $10.51) is no better than Opus xhigh (56.7%,
$6.54) on CursorBench 4.1, so if `[xdeep]` moves to Fable it moves at
xhigh, not high. Cost: about $17.84 a CursorBench task against $3.87 for
`[deep]` (4.6×), against today's 1.7×. The upgrade checklist already
keeps `[xdeep]` rare; that gate matters more after this change.

Audit-shaped `[xdeep]` with ultracode stays on Opus xhigh: ultracode's
agents run on the session model, and a Fable fan-out would multiply the
4.6×.

## Proposed rubric

| Tier | Use when | Claude Code | Cursor | Stalls → |
|---|---|---|---|---|
| `[fast]` | Passes the `[fast]` checklist | `haiku` medium | `composer-2.5[fast=false]` | `[exec]` |
| `[exec]` | Build work with a clear target | `sonnet` high | `grok-4-7[effort=high,fast=false]` | `[deep]` |
| `[deep]` | Design, ambiguity, non-obvious debugging | `opus` high | `claude-opus-5-5[effort=high]` | `[xdeep]` |
| `[xdeep]` | Passes the upgrade checklist | `fable` xhigh | `claude-fable-5-2[effort=xhigh]` | the Owner |

Five rules:

1. **Set effort every time.** Claude Code defaults all four models to
   medium, so a bare `/model` runs below its tier.
2. **Escalate by model, not effort.** A stalled step moves down one row.
   Never raise effort inside a row.
3. **No `max`.** It buys 1.4 to 2.5 points at 1.8× to 2.7× the cost on
   CursorBench 4.1, and Claude Code's docs call it prone to overthinking.
4. **Doubt resolves down** (unchanged).
5. **Review one row up, capped at Opus.** `[fast]` work is reviewed by
   Sonnet high; `[exec]` and `[deep]` by Opus high; `[xdeep]` by Opus
   xhigh, a different model from its Fable author.

Everything else in the picker notes (benchmark tables, cost derivations,
the non-Claude harness rows) moves to a dated evidence appendix that the
rubric links to, refreshed when a model ships.

## Other stale items found

- CursorBench 4.1 (2026-11-18) replaced 4.0: Opus high 56.0% → 54.5%,
  Sonnet high 47.8% → 43.8%. The picker's table and notes quote 4.0.
- Haiku 5.5 now has a measurement (CursorBench 4.1: medium 34.2% at
  $0.17); the Expected cost row still says "unmeasured".
- Gemini 4 tops CursorBench 4.1 (Neon xhigh 65.4%, Neon medium 57.7% at
  $3.07). The Gemini CLI row ("switch harness" at `[xdeep]`, 3.1 Pro at
  `[deep]`) is out of date. Out of scope here; worth its own refresh.
- Cursor `[exec]` on Grok 4.7 high got stronger: 46.0% against the Sonnet
  alt's 43.8%. Composer 2.5 isn't on the 4.1 board.
- One watch item, no change: Haiku 5.5 xhigh (45.2%, $0.56) beats Sonnet
  high on CursorBench 4.1, but Sonnet high beats Haiku max on
  Terminal-Bench 4.0 (43.0% vs 39.2%). One benchmark isn't enough to move
  `[exec]`.

## Scope if applied

About ten files carry tier effort: `plan-execution.md` (Model picker,
Expected cost, tier text), `personal-plan-orchestrate` (`SKILL.md` "Tiers
and models", `kickoff.md`, `adapters/cursor.md`,
`claude-workflows/plan-segment.js` and its test),
`personal-plan-model-tiers/SKILL.md`, `review.md`, `codebase-review.md`,
`personal-codebase-review/reference.md`. Orchestrate's "Fable step-up"
row and `xdeepDrafts` need a rethink once `[xdeep]` is Fable already.
Tier `[deep]` for the rewrite, `[exec]` for the propagation.

## Sources

- Anthropic, Introducing Claude Fable 5.2 and Mythos 5.2:
  https://www.anthropic.com/claude-fable-and-mythos-5-2
- Claude API docs, Effort: https://platform.claude.com/docs/en/build-with-claude/effort
- Claude Code docs, Model configuration: https://code.claude.com/docs/en/model-config
- CursorBench 4.1: https://cursor.com/evals
- Haiku 5.5 vs Sonnet 5.5 (secondary): https://apidog.com/blog/claude-haiku-5-5-benchmarks/
