# Plan tagging

How a plan's steps get their tiers and how the plan says to run: the tiers and their checklists, where tags go, the Shape section, driver fit and the execution recommendation. Part of the plan-execution standard; [plan-execution.md](plan-execution.md) is the index and holds the rules every reader needs (review gate, STOP gate semantics, delegating).

Contents:

- [Tiers](#tiers)
- [`[xdeep]` upgrade checklist](#xdeep-upgrade-checklist)
- [`[fast]` downgrade checklist](#fast-downgrade-checklist)
- [Tag placement](#tag-placement)
- [Shape](#shape)
- [Driver fit](#driver-fit)
- [Execution recommendation](#execution-recommendation)

## Tiers

- `[xdeep]` — frontier reasoning, one rung above `[deep]`. For steps where a strong `[deep]` model is likely to be wrong, or already was: novel designs with nothing to copy from, security and correctness arguments (auth, crypto, concurrency, distributed consistency), migrations that can't be rolled back, and long-horizon analysis over a very large context. It runs Fable 5.2 at xhigh, a stronger model than `[deep]`'s and one that fails differently; an audit-shaped step under the passive driver runs Opus 5.5 at xhigh plus ultracode instead (see [Model picker](plan-models.md#model-picker)). It buys about 8% on code over `[deep]` for about 5× the cost, and an ultracode audit about 47× (see [Expected cost](plan-cost.md#expected-cost)), so the tag has to pass the [upgrade checklist](#xdeep-upgrade-checklist).
- `[deep]` — top-tier reasoning. Architecture decisions, ambiguous requirements, non-obvious debugging, security-sensitive review, library/stack trade-offs, anywhere the cost of getting it wrong is high.
- `[exec]` — standard implementation. Multi-file changes with cross-file reasoning, refactors with a clear target but real judgment, test writing where cases need thought, work that must read repo patterns first to extend them.
- `[fast]` — mechanical, fully-specified, single-concern work. Renames, format changes, fixture moves, doc edits, commit rewords, plan bookkeeping edits, applying a decided design or a design note line by line, well-bounded ports.

**Doubt resolves down, to `[exec]`.** There is no default-up bias: a step in doubt between `[exec]` and `[deep]` is tagged `[exec]`, since the unit's review runs Opus and a failed or `CONCERNS` step escalates to `[deep]` anyway (the orchestrate retry, or a step-up at gate 6), while a `[deep]` tag that wasn't needed costs 2.6× on every such step. Every `[deep]` tag carries a one-line reason in the tagging readout, so the premium is visible. Doubt between `[deep]` and `[xdeep]` resolves to `[deep]`: the [upgrade checklist](#xdeep-upgrade-checklist) is the gate, and a misclassified `[xdeep]` wastes real money. The one downward gate is the [`[fast]` checklist](#fast-downgrade-checklist): a misclassified `[fast]` produces bad output, not a costlier one.

**Split decide from build.** A build step tagged `[deep]` only for one design choice inside it (an `[exec]` step with a "choose the strategy" clause) is two steps: a short `[deep]` step whose output is a design note (the options, the choice, why), and an `[exec]` step that applies it. The tagger proposes the split in its readout and applies it on the Owner's yes, before any wave marker exists. A step that is the Owner's own decision gets no tag: it is a gate, not work.

## `[xdeep]` upgrade checklist

A step only earns `[xdeep]` if it is clearly `[deep]` work **and** at least one of these is true:

- A `[deep]` attempt already failed it, or its review beat returned `CONCERNS` on the same design question twice.
- A mistake would be expensive and quiet: a security boundary, auth or crypto design, a data migration that can't be rolled back, concurrency or consistency correctness.
- The design is novel: nothing in the repo, the standards, or the dependencies to copy from, and it spans more than one system.
- The step needs sustained reasoning over a very large context where a `[deep]` model loses the thread: a cross-repo plan, or an **audit-shaped** step (a whole-codebase or cross-repo audit, or a broad sweep over many files). Only audit-shaped steps take ultracode, and only under the passive driver: orchestrate runs `[xdeep]` without it.

None true → tag `[deep]`.

## `[fast]` downgrade checklist

A step only earns `[fast]` if **all** of these are true:

- The step lists exact files and the change is fully spec'd at line-level.
- No cross-file invariants — the change is scoped to a single concern.
- An existing similar pattern in the repo can be copied from.
- Tests cover the change (fast feedback if the model misses).
- Reversal cost is low (small diff, easy revert).
- The unit's review (Sonnet high after a `[fast]` wave; [Model picker](plan-models.md#model-picker)) and the repo's tests check the output before the plan builds on it.

Any `no` → tag `[exec]`.

## Tag placement

Tag **executable steps only** — not milestone, phase, or section headings.
The executable level is typically the deepest heading level in the plan. If
the plan uses only one heading level, tag every heading at that level.

**One rule:** the tag goes immediately after the title separator (the first
`-`, `:`, or `.` followed by whitespace) and before the title text. If the
heading has no separator, the tag goes immediately after the heading marker.
A leading status emoji (`⬜` open, `✅` done; see [Marking steps
done](plan-progress.md#marking-steps-done)) comes first, between the heading marker and the
ID, and is not part of the ID or the title: `#### ⬜ s2 - [exec] Wire search
results`. The tag still follows the separator, and with no separator it goes
after the emoji (`#### ⬜ [exec] Wire Redis client`), never ahead of it.

Do not rewrite IDs, renumber, change casing, add separators, or coin new
identifiers. This convention works with any plan structure — `m{N}`/`s{N}`
is the recommended naming shape for new plans (see "Steps within a milestone"
in [documentation.md](documentation.md)), but the skill adapts to whatever
structure already exists. Since `s{N}` restarts in each milestone, a step's
ID outside its heading (in dispatches, commit subjects, cross-references) is
`m{N}.s{K}`: `#### s2` under `### m3` is `m3.s2`.

**A step ID is one token.** It leads every commit subject (`m3.s2 Wire the
results view`), and `check_wave.py` reads the subject's first token as the
ID, so a prefix with whitespace (`#### Phase 1: [exec] Auth` has the ID
`Phase 1`) can never match a commit. `plan_state.py` reports such a heading
as gate 0, naming the line. Fix it before tagging: `#### phase-1 - [exec]
Auth`, or the `s{N}` shape. A heading with no prefix at all gets its
title's slug as its ID (`#### [exec] Wire Redis client` is
`wire-redis-client`), which is already one token.

    #### s1 - [xdeep] Design token-revocation protocol
    #### s1 - [deep] Decide debounce strategy
    #### s2 - [exec] Wire search results to view model
    #### s3 - [fast] Bump search-event version string
    #### Phase 1: [exec] Auth
    #### 3. [exec] Add tests
    #### [exec] Wire Redis client

Edge cases:

- **Internal `.` inside a prefix** (`m3.s2 - Foo`): the `.` between `m3`
  and `s2` has no whitespace after it, so it isn't the separator — the `-`
  is. Result: `#### m3.s2 - [exec] Foo`.
- **Multiple separators in one heading** (`#### m3 - Search UI: Detail`):
  the first separator wins; the tag slots after the `-`.
- **No prefix, no separator**: tag goes right after `####`.

To find tagged headings use the regex: `^#+\s+.*\[(xdeep|deep|exec|fast)\]`

## Shape

Over-decomposition is visible in a plan before a line of code exists: how many new modules and public functions it will create. So `personal-plan-tag-tiers` writes a **`## Shape`** section when it tags, and the Owner trims it before anything runs. It goes before the first milestone heading, below the Kickoff block and Cost table when those exist (they are added later and go above it):

    ## Shape

    Creates:
    - `src/search/debounce.py` — no existing module owns timing; one new unit
    Modifies:
    - `src/search/view_model.py`
    - `tests/search/test_view_model.py`

- **Creates** lists every file the plan will add, one per line, each with one line on why a new file is needed rather than an existing one extended. **Modifies** lists the files it will change, bare. Tests and docs count in both lists.
- The tagger reads the repo to tell new from existing, and writes the section from the steps' text; a step that names no files gets its best guess, marked `(guess)`.
- The section is idempotent: a tagger re-run keeps it and adds a line per step added since; it never removes a line the Owner trimmed.
- The drivers show it in the kickoff question (orchestrate) or with the Kickoff (the passive driver), and the Owner trims it: a file struck from Creates means "extend an existing file instead". The [consolidation step](plan-waves.md#consolidation-step) reads its Creates count.
- Every worker and reviewer gets it. A worker that creates a file Creates lacks reports it under `newFiles` with one line on why; the reviewer treats a new file that is neither in Creates nor explained in `newFiles` as a finding.
- `plan_state.py` emits the section's text as `shape`, so the orchestrate launch carries it without the parent retyping it.

## Driver fit

Both drivers cost something before any step runs. Orchestrate cuts a task branch, writes a Kickoff block, a Cost table and a handoff, asks the kickoff question, and adds a parent turn (about $0.45 on its default Sonnet high parent, $0.90 on Opus high), a review subagent (about $0.54) and a handoff commit (about $0.1) to every wave. The passive driver adds STOP markers, a review beat per wave and a model swap at every boundary. On a small plan that overhead outweighs the work: a review can cost more than the `[fast]` wave it reads ([Expected cost](plan-cost.md#expected-cost)). Those per-wave figures are the floor, not the bill: what a parent really costs is the context it carries across waits. The one orchestrate run in the Owner's 2026-11 history cost $61 for three PRs over 25 hours, with a parent near 750k tokens and about 94% of its spend resent context ([Session lifetime and context](session-handover.md#session-lifetime-and-context)). So the parent now holds no state worth keeping: past about 150k tokens it ends at every stop with the plan's Kickoff prompt beside its question, so a late answer costs a fresh session's start (the start-up row of the [Orchestrator row](plan-cost.md#expected-cost) table) rather than a rebuild of the whole parent, and at completion it opens the draft PR and hands the PR's watch to a Sonnet high session. A resumed parent reads the skill's core and its `loop.md`, not the kickoff or this standard.

A plan is **direct-sized** when all of these hold: one working directory; one wave after the no-thrash grouping, or three executable steps or fewer; no `[xdeep]` step; and the whole plan fits one context. Run a direct-sized plan in the current session, with the usual pause-after-each-step and commit rules (core.md "Workflow"): no Kickoff block, Cost table or handoff, on the [model picker](plan-models.md#model-picker) row of the plan's highest execution tier. Switch to that row before the first step, in either direction: up when the session runs below it, down when it runs above it (an `[exec]`-topped plan runs on Sonnet high, not Opus, which costs about 2.6× a step for nothing the tags ask for). The tags stay, so the plan still shows its shape.

This is the agent's call from the tagged plan, not a script verdict. A short plan with a step that would hurt to get wrong (an irreversible migration, an auth change) can still earn orchestrate's review subagents, and the Owner can ask for a driver anyway. `personal-plan-tag-tiers` records its pick in the plan ([Execution recommendation](#execution-recommendation)), and both drivers offer the recommended mode right after grouping, before they write a Kickoff block.

**When orchestrate pays off, and when it doesn't.** Beyond the direct-sized rule, judge the plan's shape. Orchestrate earns its overhead when the work spans repos, needs unattended hours, or has independent chains that can run at once in separate working directories. A single-repo feature with a written spec that one engineer could do in a day is one session's work, on the model of its highest execution tier: run it directly, with subagents for the steps worth handing off, or under the passive driver when the model swaps are worth driving. Splitting such a feature into a dozen workers, each seeing one step's excerpt, produces more code than one session would and code that is harder to read (the 2026-10 review of the Agerpoint runs measured 16,000 lines in a day against 5,000 in an hour for the same spec). The tagger's rule 6 or 7 ([Execution recommendation](#execution-recommendation)) and both drivers' fit checks name this case when they see it; it is a judgement, not a rule, and the Owner decides.

## Execution recommendation

Every tagged plan says how to run it. There are five modes; "session" in their names is a count, never a model, and every recommendation names the model and effort from the [model picker](plan-models.md#model-picker). **The PR is the unit of handoff:** the steps of one PR stay in one session (alone, with subagents, or under a driver), and only a plan that lands as more than one PR hands work to other sessions.

- **`this session`**: the plan runs here, directly, under core.md's pause-after-each-step and commit rules, with no Kickoff block, Cost table or handoff, on the row of the plan's highest execution tier, switched to in either direction before the first step ([Driver fit](#driver-fit)).
- **`this session with subagents`**: this session runs the steps it keeps, on the row of the highest tier among them, and hands each delegated step or wave to one subagent on its own tier's row ([Delegating execution to subagents](plan-execution.md#delegating-execution-to-subagents)), one at a time, reviewing each diff before the next starts: two agents committing in one checkout collide, so work that should run in parallel belongs in separate working directories under `personal-plan-orchestrate`. No Kickoff block, Cost table, handoff or review subagent. A subagent is not a new session: handing work to a session is [Handing work to another session](session-handover.md#handing-work-to-another-session).
- **`personal-plan-model-tiers`**: STOP-and-swap, a human swapping models at each tier boundary.
- **`personal-plan-orchestrate`**: auto-dispatch, a Sonnet parent sending each wave to subagents and its gate calls and re-plans to an Opus one (`parent opus` for an Opus parent).
- **`a session per PR`**: the plan lands as more than one PR and isn't direct-sized (a direct-sized plan stays in `this session` by rule 1, even across two PRs). Each PR gets one session, started on the model of its highest tier, which runs that PR's steps by one of the other four modes (usually `this session` or `this session with subagents`; orchestrate for a PR that is several waves run unattended or spans working directories). The sessions start, wait and end as [Handing work to another session](session-handover.md#handing-work-to-another-session) and [Session lifetime and context](session-handover.md#session-lifetime-and-context) say; the session that planned the set doesn't stay open over them.

The tagger picks one by the first rule that matches, counting prospective waves with the [no-thrash rule](plan-waves.md#no-thrash-rule) in memory (it writes no markers):

1. Direct-sized ([Driver fit](#driver-fit)) → `this session`. It needs no subagent, so the harness doesn't matter.
2. The plan lands as more than one PR (its milestones merge separately, a repo rule wants a merge or an apply between them, a PR would pass about 400 changed lines, or its fixes are independent) → `a session per PR`, then this ladder again on each PR's steps for that session's own mode. Split by PR, never by step: a step that only updates the plan, a spec's markers or a Done line rides in its work PR, and steps that share files or a design stay in one PR's session.
3. An audit-shaped `[xdeep]` step → `personal-plan-model-tiers`, the only driver that runs ultracode.
4. More than one execution tier, and a harness that can't set a model and effort per subagent (Codex, Antigravity CLI, Gemini CLI, `grok` (its subagent slugs carry an effort on Grok 4.7 only, refused on the Free plan and untested above it), Muse Code, or a Claude Code `Agent` tool with no `model` parameter) → `personal-plan-model-tiers`.
5. The work spans working directories, needs unattended hours, or has independent chains → `personal-plan-orchestrate` on Claude Code or Grok Build Desktop; on any other harness, `personal-plan-model-tiers`, since orchestrate doesn't drive it.
6. At least one step below the highest tier is worth delegating → `this session with subagents`. A step is worth it when its brief costs less than its work and it needs nothing only this session holds: a self-contained new file modeled on an existing one goes; three wording edits that apply evidence this session gathered stay.
7. Otherwise → `this session`.

Why the PR, from the Owner's 2026-11 history (`specs/session-queuing.md` "History review, 2026-12"): five fixes run as parallel child sessions on the right models cost about $3.4 a PR and two hours end to end; numbered card sets ran $6.5 to $11.7 a PR, a third to a half of it in the coordinator session that stayed open over them; one orchestrate run about $20 a PR; and one long session about $28. Anthropic's guidance points the same way (a fresh session to build from a written spec; subagents for self-contained work that returns a summary), and so does other published practice (one branch and one PR per agent task; keep work that shares a design in one thread).

The Owner wanting to drive each swap overrides to `personal-plan-model-tiers`. A choice dialog holds at most four options, so when the plan lands as more than one PR, `a session per PR` takes the place of `this session with subagents` among them (each PR's session can still use subagents). The pick goes in a `## Execution` section right after [Shape](#shape):

    ## Execution

    Recommended: this session with subagents, Opus high (s1 [deep] is the highest tier kept here). One repo, one PR, 5 steps in 3 prospective waves, no [xdeep] (rule 6).
    - s1, s4 stay here: s4 applies s1's design note across three files.
    - s2 -> Sonnet high subagent: a new client modeled on src/api/orders.py.
    - s3 -> Haiku medium subagent: fixture renames.
    Runner-up: this session, Opus high, if the s2 brief ends up longer than the client.

- `Recommended:` names the mode, the model and effort (the current harness's row: Sonnet high is `[exec]` in Claude Code, not in Grok Build Desktop or Codex), why that model, the counts, and the rule that matched. For `this session with subagents`, one line per delegated step with its model and why it travels, and the steps that stay. For `a session per PR`, one line per PR: its number and `after` waits as the queue titles will carry them, its steps, its session's model and effort, and that session's own mode (`- 2 after 1 [exec] m1 s3-s5: Sonnet high, this session`).
- `Runner-up:` names the next mode and what would flip it.
- Whoever runs the plan appends `Chosen: <mode>, <model> (<date>)` once the Owner picks (for `a session per PR`, `Chosen: a session per PR (<date>)`, with the per-PR lines carrying each session's model): the tagger when invoked directly, a driver at its fit check. When the pick isn't the recommended mode, work out that mode's own model by the rules above (`this session` runs on the plan's highest tier, whatever the recommendation named), and for `this session with subagents` write its per-step lines under `Chosen:` when the recommendation had none. A re-tag refreshes `Recommended:` and `Runner-up:` and never touches a `Chosen:` line or the lines under it.
- A driver that finds a tagged plan with no `## Execution` section (tagged before the section existed, or by hand) gets one first from `personal-plan-tag-tiers` step 5, as it does for a missing `## Shape`.
