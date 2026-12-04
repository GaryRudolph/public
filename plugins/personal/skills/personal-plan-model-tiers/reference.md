# personal-plan-model-tiers reference

Parts of the driver read once per run or only on a branch. `SKILL.md` names
each where it applies; read only that section.

Contents:

- Fit check
- `[xdeep]` STOP extras
- Cost table and counting header
- Token tally on report-back
- Delegating to subagents
- On a runner
- See also

## Fit check

If the plan has no Kickoff block yet, read its
`## Execution` section; a tagged plan without one gets it first from the
tagging skill's step 5 (standard §"Execution recommendation"). A `Chosen:` line naming
this skill skips this. A recommendation of it skips the question too: the
Owner invoking this driver is the pick, so append `Chosen:
personal-plan-model-tiers, the waves' own models (<date>)` and go on.
Otherwise ask before
writing anything else, as a choice dialog where the harness has one, else
in text: name the waves, step count and tiers and the rule that matched,
with the recommended mode first, marked `(Recommended)`, then
`STOP-and-swap anyway`, then each other mode that applies, never
repeating the recommended one (`This session`, `This session with
subagents`, and `personal-plan-orchestrate` on a harness it drives; when
the plan lands as more than one PR, `A session per PR` in place of `This
session with subagents`, so the dialog keeps to four options), each
option's description naming its model and effort. Append `Chosen: <mode>, <model>
(<date>)` to `## Execution` on the answer, with that mode's own model and,
for subagents picked against the recommendation, its per-step lines
(standard §"Execution recommendation").
- **`This session`** or **`This session with subagents`:** keep the tags
  and wave markers, write no REVIEW or STOP markers and no Kickoff block,
  and work the plan in this session under core.md's rules, delegating as
  the `Chosen:` line lists. If this session isn't on the model `Chosen:`
  names, first say which `/model` and `/effort` to switch to, in either
  direction (standard §"Driver fit"), and wait for the Owner's go. This
  skill ends there.
- **`A session per PR`:** hand the PRs over as `personal-plan-tag-tiers`
  step 7 says for that mode; a PR whose own steps cross tiers on a
  harness that can't set a subagent's model runs this skill in its own
  session. This one ends.
- **`STOP-and-swap anyway`:** go on to step 4.
- **`personal-plan-orchestrate`:** run that skill on this plan; this one
  ends.

Any other answer, or none, re-asks.

## `[xdeep]` STOP extras

For a STOP into an `[xdeep]` wave, the extras from the standards'
   `[xdeep]` escalation note: for an audit-shaped wave (a whole-codebase or
   cross-repo audit, or a broad sweep over many files), name Opus at xhigh
   in place of Fable and start the prompt with the keyword `ultracode` so
   that turn runs under ultracode (for a wave that may take more than one
   turn, run `/effort ultracode` in that chat instead); otherwise the wave
   runs Fable at xhigh with no ultracode. Add one line naming the `[xdeep]`
   upgrade checklist condition each step met. Grok Build Desktop has no ultracode
   equivalent; its `[xdeep]` row is Fable at xhigh alone. Never name max.

## Cost table and counting header

**Write the Cost table directly below the Kickoff block** (standards
§"Cost table"). Estimate each wave per standards §"Expected cost": each
step at the row for the model and effort that run the wave's execution
tier in this harness (or the harness the user names), with only an
audit-shaped `[xdeep]` step on the ultracode row, times the step's size
factor, plus the wave's review beat. Label the table with that harness (e.g.
`**Cost (API-equiv, Claude Code models)**`), give it one row per wave, a
`kickoff` row for this chat (standards §"Expected cost", "Kickoff row")
and a **Total** row, and keep the one-line accuracy note under it. Print
the Kickoff block and the table in chat. When you replace an existing
Kickoff, keep the table; recompute its expected columns only when
re-grouping changed the waves before any wave has run, and say so. After
a wave has run, a re-plan adds rows with expected `—` instead.

**Write the counting header at the top of `## Token log`** (standards
§"Token line format", "Counting header"), creating the section at the
bottom of the plan. For the harness the Cost table names, it carries the
token line format and row labels, that harness's usage source and how to
normalize it (the accumulation heuristic on Grok Build Desktop and Muse Code), the
price rows of the models this plan's waves and reviews run (alts the Next
model rows name included), and the one-line formula: everything a pasted
wave or review chat needs to write its lines without reading the
standard. When you replace an existing Kickoff or re-enter the plan, keep
the header, refreshing it in place when the waves will now run in another
harness or on other models; never write a second one.

## Token tally on report-back

This chat ends its report-back with one token line per model it ran, in
the canonical format of `../personal-standards/standards/plan-tokens.md`
§"Token line format":

- **Kickoff** (both branches of step 7): `kickoff <plan-name>`, for the
  work through writing the Kickoff block, the Cost table and the counting
  header.
- **Wave 1** (current-chat branch only): `wave-1 <group-id>`, for the work
  since the kickoff line: only those calls when the harness has real
  usage, or the heuristic's form for part of a chat (`T0` is the kickoff's
  tokens).

`<group-id>` is the group identifier from the plan with hyphens (e.g.
`m1-s1-s3`). Later wave chats and review-beat chats write their own
`wave-N` and `review-wave-N` lines, from the token-line reminder in the
prompts they paste (step 4), counted and priced per the counting header
step 5 writes, so they read the plan, not the standard.

Take the counts from the **source precedence** in the same standards file
(§"Token accounting — source precedence"):

- **Claude Code**: this chat's session transcript, deduped by `message.id`
  (exact). A subagent this chat delegated to adds the exact input-side
  counts from its own transcript, with output estimated for the calls the
  standards table names, so that model's line carries `(output est.)` and
  ends with `session <id>`.
- **Codex, Gemini CLI, the `grok` CLI**: that harness's usage, normalized per
  the standards table.
- **Grok Build Desktop**: usage the user pastes, else the accumulation heuristic,
  labeled `(heuristic)`.
- **Muse Code**: the accumulation heuristic, labeled `(heuristic)`.

Accuracy follows the source, as the standards section states. Price each
line with the cache-aware formula and its model's list rates (§"Model price
table"): API-equivalent, whatever the harness bills. The counting header
(step 5) carries these rules cut to the harness the Cost table names, with
the rates of the models the plan's waves and reviews run.

**Also write the lines to the plan file.** Append them to the `## Token log`
section at the bottom of the plan file, below its counting header (step 5
creates both). This persists the lines across separate chats, and the Cost
table's actual columns come from it.

At final completion (the last wave's review beat, step 7), the actual
tokens and actual $ columns come from the `## Token log` (standards §"Cost
table": each wave row sums its `wave-N` and `review-wave-N` lines across
models, and the `kickoff` row its `kickoff` lines), and the completed table
prints alongside the Completion summary. The Token log keeps the per-model
detail.

## Delegating to subagents

This is the in-chat form of the standard's `this session with subagents`
mode, applied inside a wave's chat. When a `[deep]` parent reaches an
`[exec]` or `[fast]` group, prefer delegating to a subagent on the cheaper
model from the picker rather than burning the deep context on mechanical
work, when the brief costs less than the work. Pass: the spec section, the
exact files to touch, acceptance criteria, and a hard scope limit naming
the exact steps to implement and instructing the subagent to stop and report
back after completing them. Spell out the git instruction too: on a task
branch, commit each finished step and don't push or switch branches; on a
shared branch, don't commit. The deep parent reviews the subagent output
before moving to the next STOP marker, and only the parent pushes. Count
the subagent's tokens in the wave's token lines, one line per model. See the
standards section "Delegating execution to subagents" for the full
guidance.

## On a runner

This driver has no unattended mode. Each STOP is a model swap, and only a
human can make one: `/model` in the session, or a new session started from
the STOP prompt. On a runner (a cloud or self-hosted session) it saves at
each STOP (the plan, the handoff with the pending question, a commit and a
push, per core.md "Save before you wait") and stops, as it does anywhere,
and the Owner starts the next wave on the model the marker names. On Claude Code
with the plugin loaded, say in one line that
[`personal-plan-orchestrate`](../personal-plan-orchestrate/SKILL.md) can run
the plan instead, since it sets the model per subagent. Don't run every
wave on the session's model to remove the stops: it spends `[deep]` rates on
`[fast]` work. Each wave's chat ending at its STOP is what the standard's
§"Session lifetime and context" asks for: the next wave starts small. On a
runner, start it with `create_session` (step 7), which lands on the wave's
model; a card lands on this session's model unless the Owner sets it under
Options.

## See also

- [`personal-plan-tag-tiers`](../personal-plan-tag-tiers/SKILL.md) — the
  shared tagging skill this one invokes when a plan isn't tagged. Run it
  directly first when you only want to see a plan's complexity before
  choosing a driver.
- [`personal-plan-orchestrate`](../personal-plan-orchestrate/SKILL.md) —
  active counterpart, on Claude Code and Grok Build Desktop. Same tagging and model
  picks, but the parent delegates each wave to subagents on the tier's model
  (a plugin workflow on Claude Code, `Task(model=...)` on Grok Build Desktop) and
  continues automatically, pausing only where its recorded mode stops (every
  STOP gate when gated, or only questions, failures, premium work and the
  cost guard when unattended). Use it when you want the cascade run for you
  instead of stopping at every tier boundary.
