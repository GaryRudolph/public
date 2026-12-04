# Plan Execution

How multi-step plans are executed across models of different cost and capability: tagging steps by tier, grouping them into execution waves, stopping (or delegating to a subagent) at tier boundaries, tracking progress across chat handoffs, budgeting and tallying token cost, and the STOP-gate semantics that keep human oversight intact. This file is the canonical reference. The operational skills implement it in two layers: a shared **tagging** skill (`personal-plan-tag-tiers`) that tags executable steps with honest complexity tiers and records how to run the plan ([Execution recommendation](#execution-recommendation)), and two **execution drivers** (`personal-plan-model-tiers`, `personal-plan-orchestrate`) that group the tagged steps into waves, apply the no-thrash rule, and either emit STOP markers or dispatch subagents.

Contents:

- [Model-tier stop points](#model-tier-stop-points)
  - [Tiers](#tiers)
  - [`[xdeep]` upgrade checklist](#xdeep-upgrade-checklist)
  - [`[fast]` downgrade checklist](#fast-downgrade-checklist)
  - [Tag placement](#tag-placement)
  - [Shape](#shape)
  - [No-thrash rule](#no-thrash-rule)
  - [Consolidation step](#consolidation-step)
  - [Driver fit](#driver-fit)
  - [Execution recommendation](#execution-recommendation)
  - [Wave annotation format](#wave-annotation-format)
  - [Model picker](#model-picker)
  - [Model price table](#model-price-table)
  - [Token accounting — source precedence](#token-accounting--source-precedence)
  - [Token line format](#token-line-format)
  - [Expected cost](#expected-cost)
  - [Wave title format](#wave-title-format)
  - [STOP marker template](#stop-marker-template)
  - [Review beat](#review-beat)
  - [Review log](#review-log)
  - [Kickoff template](#kickoff-template)
  - [Printing a prompt in chat](#printing-a-prompt-in-chat)
  - [Handing work to another session](#handing-work-to-another-session)
  - [Session lifetime and context](#session-lifetime-and-context)
  - [Cost table](#cost-table)
- [Who updates progress, and how](#who-updates-progress-and-how)
- [Progress tracking](#progress-tracking)
  - [Two surfaces](#two-surfaces)
  - [Marking steps done](#marking-steps-done)
  - [Updating the Status line](#updating-the-status-line)
  - [Final completion (all groups done)](#final-completion-all-groups-done)
- [STOP gate semantics (fail closed)](#stop-gate-semantics-fail-closed)
- [Delegating execution to subagents](#delegating-execution-to-subagents)

## Model-tier stop points

Plans are executed by agents of different cost and capability. To make the most of both, tag every executable step with one of four tiers, group consecutive same-tier steps into execution waves, and emit a STOP marker at every tier boundary so the model can be swapped (or the wave delegated to a subagent) before continuing.

This section is the canonical reference for the convention. The work splits into two responsibilities:

- **Tagging** — assigning each executable step its honest `[xdeep]` / `[deep]` / `[exec]` / `[fast]` tier. This is owned by `personal-plan-tag-tiers`, a small shared skill. Tags reflect true complexity and are **never** rewritten for thrash reasons, so a tagged plan always shows how hard the work actually is. Run it first when you just want to see the complexity of a plan before deciding how to execute it.
- **Execution** — grouping the tagged steps into waves (the no-thrash rule), then either emitting STOP markers for a human-driven model swap or dispatching subagents. This is owned by the two driver skills, which call `personal-plan-tag-tiers` automatically when a plan is not tagged yet.

`personal-plan-model-tiers` is the passive driver (any harness that supports skills — Grok Build Desktop, Claude Code — stopping at each tier boundary for a human model swap); `personal-plan-orchestrate` is the active counterpart: its parent (Sonnet high by default, with Opus escalations; Opus high under `parent opus`) delegates each wave to subagents on the tier's model (a plugin workflow on Claude Code, `Task(model=...)` on Grok Build Desktop) and stops only where the mode recorded at its kickoff says to.

### Tiers

- `[xdeep]` — frontier reasoning, one rung above `[deep]`. For steps where a strong `[deep]` model is likely to be wrong, or already was: novel designs with nothing to copy from, security and correctness arguments (auth, crypto, concurrency, distributed consistency), migrations that can't be rolled back, and long-horizon analysis over a very large context. It runs Fable 5.2 at xhigh, a stronger model than `[deep]`'s and one that fails differently; an audit-shaped step under the passive driver runs Opus 5.5 at xhigh plus ultracode instead (see [Model picker](#model-picker)). It buys about 8% on code over `[deep]` for about 5× the cost, and an ultracode audit about 47× (see [Expected cost](#expected-cost)), so the tag has to pass the [upgrade checklist](#xdeep-upgrade-checklist).
- `[deep]` — top-tier reasoning. Architecture decisions, ambiguous requirements, non-obvious debugging, security-sensitive review, library/stack trade-offs, anywhere the cost of getting it wrong is high.
- `[exec]` — standard implementation. Multi-file changes with cross-file reasoning, refactors with a clear target but real judgment, test writing where cases need thought, work that must read repo patterns first to extend them.
- `[fast]` — mechanical, fully-specified, single-concern work. Renames, format changes, fixture moves, doc edits, commit rewords, plan bookkeeping edits, applying a decided design or a design note line by line, well-bounded ports.

**Doubt resolves down, to `[exec]`.** There is no default-up bias: a step in doubt between `[exec]` and `[deep]` is tagged `[exec]`, since the unit's review runs Opus and a failed or `CONCERNS` step escalates to `[deep]` anyway (the orchestrate retry, or a step-up at gate 6), while a `[deep]` tag that wasn't needed costs 2.6× on every such step. Every `[deep]` tag carries a one-line reason in the tagging readout, so the premium is visible. Doubt between `[deep]` and `[xdeep]` resolves to `[deep]`: the [upgrade checklist](#xdeep-upgrade-checklist) is the gate, and a misclassified `[xdeep]` wastes real money. The one downward gate is the [`[fast]` checklist](#fast-downgrade-checklist): a misclassified `[fast]` produces bad output, not a costlier one.

**Split decide from build.** A build step tagged `[deep]` only for one design choice inside it (an `[exec]` step with a "choose the strategy" clause) is two steps: a short `[deep]` step whose output is a design note (the options, the choice, why), and an `[exec]` step that applies it. The tagger proposes the split in its readout and applies it on the Owner's yes, before any wave marker exists. A step that is the Owner's own decision gets no tag: it is a gate, not work.

### `[xdeep]` upgrade checklist

A step only earns `[xdeep]` if it is clearly `[deep]` work **and** at least one of these is true:

- A `[deep]` attempt already failed it, or its review beat returned `CONCERNS` on the same design question twice.
- A mistake would be expensive and quiet: a security boundary, auth or crypto design, a data migration that can't be rolled back, concurrency or consistency correctness.
- The design is novel: nothing in the repo, the standards, or the dependencies to copy from, and it spans more than one system.
- The step needs sustained reasoning over a very large context where a `[deep]` model loses the thread: a cross-repo plan, or an **audit-shaped** step (a whole-codebase or cross-repo audit, or a broad sweep over many files). Only audit-shaped steps take ultracode, and only under the passive driver: orchestrate runs `[xdeep]` without it.

None true → tag `[deep]`.

### `[fast]` downgrade checklist

A step only earns `[fast]` if **all** of these are true:

- The step lists exact files and the change is fully spec'd at line-level.
- No cross-file invariants — the change is scoped to a single concern.
- An existing similar pattern in the repo can be copied from.
- Tests cover the change (fast feedback if the model misses).
- Reversal cost is low (small diff, easy revert).
- The unit's review (Sonnet high after a `[fast]` wave; [Model picker](#model-picker)) and the repo's tests check the output before the plan builds on it.

Any `no` → tag `[exec]`.

### Tag placement

Tag **executable steps only** — not milestone, phase, or section headings.
The executable level is typically the deepest heading level in the plan. If
the plan uses only one heading level, tag every heading at that level.

**One rule:** the tag goes immediately after the title separator (the first
`-`, `:`, or `.` followed by whitespace) and before the title text. If the
heading has no separator, the tag goes immediately after the heading marker.
A leading status emoji (`⬜` open, `✅` done; see [Marking steps
done](#marking-steps-done)) comes first, between the heading marker and the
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

### Shape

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
- The drivers show it in the kickoff question (orchestrate) or with the Kickoff (the passive driver), and the Owner trims it: a file struck from Creates means "extend an existing file instead". The [consolidation step](#consolidation-step) reads its Creates count.
- Every worker and reviewer gets it. A worker that creates a file Creates lacks reports it under `newFiles` with one line on why; the reviewer treats a new file that is neither in Creates nor explained in `newFiles` as a finding.
- `plan_state.py` emits the section's text as `shape`, so the orchestrate launch carries it without the parent retyping it.

### No-thrash rule

The no-thrash rule runs at the **execution-grouping layer**, not the tagging layer. Tagging (owned by `personal-plan-tag-tiers`) records the honest complexity of each step and is **never** rewritten for thrash reasons — a `[fast]` step stays `[fast]` in the plan so the true shape of the work stays visible. The no-thrash rule only decides how the tagged steps are grouped into **execution waves** and which model tier each wave runs on. The driver skills (`personal-plan-model-tiers`, `personal-plan-orchestrate`) apply it; the tagging skill does not.

Walk the tagged steps in order and collect consecutive same-tier steps into candidate waves. (A "wave" is the same unit the Status line and todo list call a *group*; the terms are interchangeable. "Wave" is used here to stress that a wave's execution tier can differ from a folded step's tag.) Then decide wave boundaries:

1. Always split (insert a STOP / dispatch boundary) at any boundary involving `[xdeep]`. `[xdeep]` work stays in its own waves, so its premium is spent only on the steps that earned the tag.
2. Always split at any `[deep]` ↔ `[exec]` boundary.
3. Always split at any `[deep]` ↔ `[fast]` boundary.
4. **Conditionally** split at an `[exec]` ↔ `[fast]` boundary:
   - If the `[fast]` block has **≥ 3 contiguous fast steps**, keep it as its own wave and split.
   - Otherwise, **fold those fast steps into the adjacent `[exec]` wave** (no split): they execute on the `[exec]` model so you don't spend more time swapping models than working — but their `[fast]` tags stay in the plan untouched. Folding is an execution-grouping decision, never a re-tag.
5. After folding, re-merge adjacent waves of the same **execution tier** before placing STOPs / dispatch boundaries.

**Execution tier vs. tag.** A wave's *execution tier* is the model it runs on; a step's *tag* is its honest complexity. They usually match. They differ only when a short `[fast]` run is folded into a neighboring `[exec]` wave: those steps keep their `[fast]` tags but execute at `[exec]`. The Kickoff "first wave tier", STOP markers, and subagent dispatches all key off the **execution tier** — never off a tag that has been folded.

### Consolidation step

Workers that each see one step's excerpt write adjacent code without seeing each other's, so a plan of several waves accretes duplicated helpers, one-use wrappers and near-identical readers that no single worker was positioned to merge. The one step in the process whose job is to make the code smaller is a **consolidation step**, appended by the driver at grouping, after the no-thrash pass and before any marker is written, when at least one of these holds:

- two or more waves change source code (not only tests, docs or config);
- the [Shape](#shape) section's Creates lists three or more source files (tests and docs excluded);
- a wave runs in more than one working directory of the same repo (worktrees), so its groups wrote the same codebase blind to each other.

It is skipped when the plan is docs-only, when every code change sits in one wave (that worker already saw the whole change), or when every code step touches disjoint files. The driver says in chat which criterion fired, or why it skipped the step, and the Owner may add or remove it before the kickoff question (orchestrate) or before the first wave runs (the passive driver).

The step is the last step of the last milestone, numbered after its last `s{K}`, tagged `[deep]`, and always in **its own wave** with its own `--- WAVE N [deep] ---` marker, never merged into the previous wave even when that wave is `[deep]`: one worker reads the whole diff. Its text, verbatim apart from the placeholders:

    #### s{K+1} - [deep] Consolidate the plan's code

    Read `git diff <plan start>..HEAD` (the `<from>` of the first Review log line; before any wave, the task branch's first commit) as one change. Merge duplicated helpers, inline one-use wrappers and thin indirections, delete dead code, and tighten names, across every file the plan touched. No behaviour change: the repo's tests are the check, and a test that fails after a merge means the merge was wrong, not the test. Prefer fewer files and fewer public functions; a helper that exists only to keep a function under a length rule is inlined. Commit under this step's ID, one commit per cohesive merge where that reads better than one. Added because: <the criterion that fired>.

Its [Cost table](#cost-table) row is a medium `[deep]` step plus its review. It is gated like any wave (gate 2 or 3 when it follows an `[exec]` or `[fast]` wave), and its review reads the whole range, so it also serves as the plan's whole-diff review at the end.

### Review gate

The per-wave reviews and the consolidation step read the plan's own diff on its task branch. Once a milestone lands on the default branch, `main` gets its own review ([codebase-review.md](codebase-review.md)): incremental from the repo's last logged anchor (full when the repo has no `specs/reviews/` log), so it also sees what other work merged meanwhile.

It's a gate between milestones, not a plan step. The review dispatches its own fresh reviewers, records itself on its own branch and PR, and can change the next milestone's plan; a plan worker may do none of those, and a plan's files leave the branch before its PR merges ([git.md](git.md) "Merging"). So it sits where milestones already hand over:

- **Milestones that land as separate PRs run as separate plans.** The durable milestone list is the spec (`### m{N}` headings); each milestone's plan lives on its own task branch and leaves with its PR; the [milestone handoff](documentation.md#handoffs-between-milestones) carries what's next.
- **The session that finishes `m{N}`** writes the `m{N+1}` handoff with `Review: pending, after m{N}'s PR merges`. Where the harness can start or queue sessions, it hands over `1 [deep]: Review m{N} on main` and `2 after 1 [deep]: Start m{N+1}` as [Handing work to another session](#handing-work-to-another-session) says (core.md "Queue sessions"); otherwise the handoff tells the next session to run the review first.
- **The session that starts `m{N+1}`** checks the handoff. If the review is pending and `m{N}` has merged, it runs `personal-codebase-review` in its own context before planning, and folds the summary's decisions and high findings into `m{N+1}`'s plan: a high finding in code the previous milestone wrote is a step, not a follow-up. If `m{N}` hasn't merged, it stops and says so.
- **A plan that ships as one PR**, however many milestones it has, gets the review after that PR merges: its [Completion summary](#final-completion-all-groups-done) lists it under Follow-ups, and the session queues the review card if it can. Inside one PR `main` doesn't change, so there's nothing to review between its milestones.

The drivers don't dispatch the review: `personal-plan-orchestrate` never sends it to a worker, and neither driver writes it as a step. Both name the gate at grouping when the plan is one milestone of several.

### Driver fit

Both drivers cost something before any step runs. Orchestrate cuts a task branch, writes a Kickoff block, a Cost table and a handoff, asks the kickoff question, and adds a parent turn (about $0.45 on its default Sonnet high parent, $0.90 on Opus high), a review subagent (about $0.54) and a handoff commit (about $0.1) to every wave. The passive driver adds STOP markers, a review beat per wave and a model swap at every boundary. On a small plan that overhead outweighs the work: a review can cost more than the `[fast]` wave it reads ([Expected cost](#expected-cost)). Those per-wave figures are the floor, not the bill: what a parent really costs is the context it carries across waits. The one orchestrate run in the Owner's 2026-11 history cost $61 for three PRs over 25 hours, with a parent near 750k tokens and about 94% of its spend resent context ([Session lifetime and context](#session-lifetime-and-context)). So the parent now holds no state worth keeping: past about 150k tokens it ends at every stop with the plan's Kickoff prompt beside its question, so a late answer costs a fresh session's start (the start-up row of the [Orchestrator row](#expected-cost) table) rather than a rebuild of the whole parent, and at completion it opens the draft PR and hands the PR's watch to a Sonnet high session. A resumed parent reads the skill's core and its `loop.md`, not the kickoff or this standard.

A plan is **direct-sized** when all of these hold: one working directory; one wave after the no-thrash grouping, or three executable steps or fewer; no `[xdeep]` step; and the whole plan fits one context. Run a direct-sized plan in the current session, with the usual pause-after-each-step and commit rules (core.md "Workflow"): no Kickoff block, Cost table or handoff, on the [model picker](#model-picker) row of the plan's highest execution tier. Switch to that row before the first step, in either direction: up when the session runs below it, down when it runs above it (an `[exec]`-topped plan runs on Sonnet high, not Opus, which costs about 2.6× a step for nothing the tags ask for). The tags stay, so the plan still shows its shape.

This is the agent's call from the tagged plan, not a script verdict. A short plan with a step that would hurt to get wrong (an irreversible migration, an auth change) can still earn orchestrate's review subagents, and the Owner can ask for a driver anyway. `personal-plan-tag-tiers` records its pick in the plan ([Execution recommendation](#execution-recommendation)), and both drivers offer the recommended mode right after grouping, before they write a Kickoff block.

**When orchestrate pays off, and when it doesn't.** Beyond the direct-sized rule, judge the plan's shape. Orchestrate earns its overhead when the work spans repos, needs unattended hours, or has independent chains that can run at once in separate working directories. A single-repo feature with a written spec that one engineer could do in a day is one session's work, on the model of its highest execution tier: run it directly, with subagents for the steps worth handing off, or under the passive driver when the model swaps are worth driving. Splitting such a feature into a dozen workers, each seeing one step's excerpt, produces more code than one session would and code that is harder to read (the 2026-10 review of the Agerpoint runs measured 16,000 lines in a day against 5,000 in an hour for the same spec). The tagger's rule 6 or 7 ([Execution recommendation](#execution-recommendation)) and both drivers' fit checks name this case when they see it; it is a judgement, not a rule, and the Owner decides.

### Execution recommendation

Every tagged plan says how to run it. There are five modes; "session" in their names is a count, never a model, and every recommendation names the model and effort from the [model picker](#model-picker). **The PR is the unit of handoff:** the steps of one PR stay in one session (alone, with subagents, or under a driver), and only a plan that lands as more than one PR hands work to other sessions.

- **`this session`**: the plan runs here, directly, under core.md's pause-after-each-step and commit rules, with no Kickoff block, Cost table or handoff, on the row of the plan's highest execution tier, switched to in either direction before the first step ([Driver fit](#driver-fit)).
- **`this session with subagents`**: this session runs the steps it keeps, on the row of the highest tier among them, and hands each delegated step or wave to one subagent on its own tier's row ([Delegating execution to subagents](#delegating-execution-to-subagents)), one at a time, reviewing each diff before the next starts: two agents committing in one checkout collide, so work that should run in parallel belongs in separate working directories under `personal-plan-orchestrate`. No Kickoff block, Cost table, handoff or review subagent. A subagent is not a new session: handing work to a session is [Handing work to another session](#handing-work-to-another-session).
- **`personal-plan-model-tiers`**: STOP-and-swap, a human swapping models at each tier boundary.
- **`personal-plan-orchestrate`**: auto-dispatch, a Sonnet parent sending each wave to subagents and its gate calls and re-plans to an Opus one (`parent opus` for an Opus parent).
- **`a session per PR`**: the plan lands as more than one PR and isn't direct-sized (a direct-sized plan stays in `this session` by rule 1, even across two PRs). Each PR gets one session, started on the model of its highest tier, which runs that PR's steps by one of the other four modes (usually `this session` or `this session with subagents`; orchestrate for a PR that is several waves run unattended or spans working directories). The sessions start, wait and end as [Handing work to another session](#handing-work-to-another-session) and [Session lifetime and context](#session-lifetime-and-context) say; the session that planned the set doesn't stay open over them.

The tagger picks one by the first rule that matches, counting prospective waves with the [no-thrash rule](#no-thrash-rule) in memory (it writes no markers):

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

### Wave annotation format

After the no-thrash grouping pass, each driver skill writes a **wave marker** into the plan file immediately before the first executable heading of each wave. Wave markers are written by `personal-plan-model-tiers` and `personal-plan-orchestrate`; `personal-plan-tag-tiers` does not write them.

Format (1-based wave counter, execution tier in brackets):

    --- WAVE N [execution-tier] ---

Example after grouping a plan with a folded `[fast]` run and a later `[deep]` wave:

    --- WAVE 1 [exec] ---
    #### s1 - [fast] Rename helper method
    #### s2 - [exec] Wire search results to view model

    --- STOP: tier change [exec] -> [deep] ---
      …
    ---

    --- WAVE 2 [deep] ---
    #### s3 - [deep] Decide cache invalidation strategy

No closing marker is needed — the next `--- WAVE …` marker, `--- STOP: …` marker, or end-of-file delimits the wave.

**The ≤ constraint.** For every executable step inside a wave, the step's tag must be **equal to or lesser than** the wave's execution tier. Tier ordering (most to least capable): `[xdeep]` > `[deep]` > `[exec]` > `[fast]`.

| Wave execution tier | Permitted step tags |
|---|---|
| `[xdeep]` | `[xdeep]` only (rule 1 never folds into or out of it) |
| `[deep]` | `[deep]`, `[exec]`, `[fast]` |
| `[exec]` | `[exec]`, `[fast]` |
| `[fast]` | `[fast]` |

The folded-step case (`[fast]` steps inside an `[exec]` wave) always satisfies the constraint. If a step's tag is *greater* than the wave tier — for example, a `[deep]` step inside an `[exec]` wave — that is a tagging error. The driver must **flag the violation and refuse to write wave markers** until the tagging is corrected. The user must either re-tag the step downward or widen the wave to `[deep]` by re-running the no-thrash pass. A lower-tagged step inside an `[xdeep]` wave is also an error, since rule 1 always splits there: re-run the no-thrash pass.

**Idempotence.** If wave markers are already present in the plan (re-entry into a partially-executed plan), the driver skips the wave-marker-writing pass but still validates the ≤ constraint for any unmarked waves. Do not add duplicate markers.

**Fix-up waves.** A wave added to resolve a `CONCERNS` review of wave N is numbered `N-fix` (`--- WAVE 1-fix [exec] ---`). If that fix-up draws another `CONCERNS` (or a failed check) in a row, the next is `N-fix2`, then `N-fix3` (never `N-fix1`). The label goes wherever a wave number appears: its marker, [wave title](#wave-title-format), [Cost table](#cost-table) row and [token lines](#token-line-format). A retry of a wave is not a new wave and keeps its number.

**Regex to find wave markers:** `^--- WAVE \d+(-fix([2-9]|[1-9]\d+)?)? \[(xdeep|deep|exec|fast)\] ---$`

### Model picker

*As of 2026-12-04.* One row per harness, one column per tier, effort in parentheses. "Switch harness" means the harness has nothing at that tier: run that wave in Claude Code or the Grok Build Desktop. Cursor became Grok Build on 2026-11-30: the Grok Build Desktop row is the app formerly called Cursor, and the `grok` row is the Grok Build CLI (the `grok` command) on Grok Build's own models. Gemini 4 runs only in Antigravity CLI (`agy`), which replaced Gemini CLI for everyone but Code Assist Enterprise.

| Harness | `[xdeep]` | `[deep]` | `[exec]` | `[fast]` |
|---|---|---|---|---|
| Claude Code | `/model fable` (xhigh); audit-shaped under the passive driver: `/model opus` (xhigh) plus ultracode | `/model opus` (high) | `/model sonnet` (high) | `/model haiku` (medium) |
| Grok Build Desktop | `claude-fable-5-2[effort=xhigh]` | `claude-opus-5-5[effort=high]` | `grok-4-7[effort=high,fast=false]` (alt: `claude-sonnet-5-5[effort=high]`) | `claude-haiku-5-5[effort=medium]` |
| Codex | switch harness | `gpt-6.2-sol` (max) | `gpt-6.2-sol` (medium) | `gpt-6-luna` (low) |
| Antigravity CLI | `gemini-4-neon` (xhigh) | `gemini-4-neon` (medium) | `gemini-4-hydrogen` (medium) | `gemini-4-hydrogen` (low) |
| Muse Code | switch harness | `muse-wonder-1.0` (xhigh) | `muse-spark-1.3` (max) | `muse-ember-1.0` (low) |
| `grok` | switch harness | `grok-4.7` (xhigh) | `grok-4.6` (xhigh) | `grok-4.6` (low) |

The rubric, five rules:

1. **Name the effort every time.** Claude Code starts Fable, Opus, Sonnet and Haiku at `medium`, so a bare `/model` runs every tier but `[fast]` below its row.
2. **Escalate by model, not effort.** A step that stalls moves up one tier (`[fast]` → `[exec]` → `[deep]` → `[xdeep]` → the Owner). Never raise effort inside a row: Sonnet at xhigh (49.9%, $3.13) is no better than Opus at medium (50.0%, $2.85), and below Opus at high.
3. **No `max` on a Claude model.** On CursorBench 4.1 it buys 1.4 to 2.5 points for 1.8× to 2.7× the cost (Opus 5.5 58.1% at $11.88 against 56.7% at $6.54; Fable 5.2 61.3% at $48.11 against 58.8% at $17.84), and Claude Code's docs call it prone to overthinking.
4. **Doubt resolves down** ([Tiers](#tiers)).
5. **Review one row up, capped at Opus** (the review routing note below).

#### How the tiers compare

Claude Code's rows on [CursorBench 4.1](https://cursor.com/evals) (2026-11-18), the one public coding benchmark that runs all four at these efforts with a cost per task. "Better" is the relative gain in score; points are in parentheses.

| Tier | Model (effort) | Score | $/task | Over the tier below | Over Sonnet high (`[exec]`) |
|---|---|---|---|---|---|
| `[fast]` | Haiku 5.5 (medium) | 34.2% | $0.17 | n/a | 22% worse (−9.6) for 12% of the cost |
| `[exec]` | Sonnet 5.5 (high) | 43.8% | $1.41 | 28% better (+9.6) for 8.3× the cost | baseline |
| `[deep]` | Opus 5.5 (high) | 54.5% | $3.87 | 24% better (+10.7) for 2.7× | 24% better (+10.7) for 2.7× |
| `[xdeep]` | Fable 5.2 (xhigh) | 58.8% | $17.84 | 8% better (+4.3) for 4.6× | 34% better (+15.0) for 12.7× |

Each rung up buys less and costs more. `[deep]` over `[exec]` is the best trade on the ladder; `[xdeep]` over `[deep]` is the worst, which is why the [upgrade checklist](#xdeep-upgrade-checklist) gates it. Other coding results agree on the order at the top: [FrontierCode 2.0](https://cognition.com/frontiercode) (2026-11-24) has Fable 5.2 xhigh at 50.2% against Opus 5.5's best, 47.3% at max, and FrontierSWE v2 69.9% against 62.3%.

The runners-up, and why they lost:

| Instead of | Runner-up | Why not |
|---|---|---|
| Haiku medium | Sonnet low: 31.8%, $0.44 | Lower score at 2.6× the cost |
| Sonnet high | Sonnet medium: 34.3%, $0.63 | 9.5 points down; re-running its misses at high costs more than running high |
| Opus high | Opus medium: 50.0%, $2.85 | 4.5 points down to save about $1 a task |
| Fable xhigh | Opus xhigh: 56.7%, $6.54 | Only 2.2 points over Opus high, and the same model that just failed the step. Kept for audit-shaped steps under ultracode, where a Fable fan-out would multiply the 4.6× |
| Fable xhigh | Fable high: 56.5%, $10.51 | No better than Opus xhigh, at 1.6× its cost |

One to watch, no change: Haiku 5.5 at xhigh (45.2%, $0.56) edges Sonnet high on CursorBench 4.1, but Sonnet high beats Haiku at max on Terminal-Bench 4.0 (43.0% against 39.2%).

Notes:
- **Ultracode** is Claude Code's multi-agent orchestration mode: Claude writes and runs workflow scripts that fan the work out to many subagents in parallel, keeping intermediate results in script variables instead of its context. Turn it on for one prompt with the keyword `ultracode`, for a session with `/effort ultracode` (it keeps the session's level, so xhigh after `/effort xhigh`), or launch with `claude --effort ultracode` (xhigh with ultracode on), and off with `/effort ultracode off`. It opts into large runs (no 25-agent warning, no approval prompts in auto mode, up to 1,000 agents a run), so keep it off by default and use it only on audit-shaped `[xdeep]` steps ([upgrade checklist](#xdeep-upgrade-checklist)): don't leave `"ultracode": true` on in settings. Ultracode's agents run on the session's model unless the script names one, which is why an audit-shaped step runs on Opus rather than Fable: on Opus it costs about 22× a solo xhigh step ([Expected cost](#expected-cost)). Anthropic measured fan-out saving money only on work larger than one context or split into independent pieces with workers on a cheaper model; when the work is one dependent chain, or fits in one context, the solo model came out ahead in every case measured. So a cross-repo plan, one dependent chain, runs without it. It fans out inside one wave, so the plan's wave boundaries still hold. The Grok Build Desktop has no ultracode equivalent. `personal-plan-orchestrate` never uses ultracode: its Claude Code workers don't spawn subagents, and ultracode in its parent is rejected, so an orchestrated `[xdeep]` wave is Fable at xhigh alone, audit-shaped steps included, and a plan whose audit needs the fan-out runs that wave on the passive driver. Orchestrate's opt-in extra is `xdeepDrafts`: 2 to 4 drafts and a judge for one `[xdeep]` wave, approved at gate 7 in every mode.
- **Claude Code uses version-less aliases.** `fable`, `opus`, `sonnet`, and `haiku` resolve to the newest model of each family (Fable 5.2, Opus 5.5, Sonnet 5.5, Haiku 5.5 today), so the row never needs a version bump. Set effort with `/effort <level>`. A level typed after `/effort`, or confirmed with `Enter` in its slider, is saved as that model's default and carries into its next chat, so every Next model row names its level, even a model's default; `s` in the slider (v2.1.257+) keeps a level to the session. On Pro, Max, and Team plans Fable bills to usage credits and asks for consent first.
- **Grok Build billing: one included pool, and third-party models at list price.** On The X Subscription, one weekly pool covers Grok Build's own models (Grok 4.7, 4.6 and 4.5, Composer 2.5) in the desktop and `grok` alike. Third-party models (Anthropic, OpenAI, Google) bill at provider list price from prepaid credit, and only on Premium and above: Plus and Free have none, so there the Claude slugs aren't offered and the desktop runs the `grok` row's models. Legacy Cursor plans keep two monthly pools, Included Models and Other Models. A subagent that names a third-party model bills as third-party usage even under an Auto or Grok parent. Auto's Cost mode draws from the pool whatever model serves it; on Teams and Enterprise its Balance and Intelligence modes bill the routed model. Teams and Enterprise add the Grok Build Token Rate, $0.25/Mtok, on third-party models; Grok Build's own models are exempt. Pin the model at every tier.
- **In the desktop, prefer the included pool when it's close.** Take Grok over a third-party model when it scores within about 5 points on CursorBench. That puts `[exec]` on Grok 4.7 at high: 46.0% on CursorBench 4.1, ahead of the Sonnet alt at high (43.8%). The pool is the saving, not the per-task price: at list, Grok 4.7 high costs $6.88 a task against Sonnet high's $1.41. `[deep]` stays on Opus 5.5 (Grok 4.7 at xhigh is 48.6%). Once the weekly pool runs out and more use bills from credit, move `[exec]` to the Sonnet alt. This decides the model only; cost figures still use list rates ([Model price table](#model-price-table)).
- **Desktop `[fast]` is Haiku 5.5 at medium**, as in Claude Code: 34.2% at $0.17 a task on CursorBench 4.1. Composer 2.5, the old pick from the included pool, has no CursorBench 4.1 result and no successor, so it left the picker.
- **Desktop slugs** use the bracket parameters from the desktop's [subagent docs](https://docs.grok.com/build/agents-window/subagents#model-configuration) (`[effort=...]`, `[fast=false]`). Grok Build publishes no full ID list, and the legacy `agent --list-models` is gone with its CLI: confirm an ID in the desktop's model picker. `grok models` lists what the same account offers, under `grok`'s own spellings (`grok-4.7`, not `grok-4-7`). Every slug names its effort, since the desktop's defaults differ from Claude Code's. Fable in the desktop needs the data-retention opt-in under Privacy Mode, and the desktop reroutes guardrail-tripped Fable requests to Opus; where Fable isn't offered, `[xdeep]` runs `claude-opus-5-5[effort=xhigh]`.
- **Review routing.** A [review beat](#review-beat) or orchestrate's review subagent reads the wave's diff and emits a short verdict. Its cost is mostly input (cache reads and writes are about 70% of it), about 0.6× a [medium step](#expected-cost) at the reviewer's model. The reviewer is pinned per tier of the unit it reads, never left to Auto: **Sonnet at `high`** after a `[fast]` wave or a check-only fix-up, where an Opus review would cost several times the wave it reads; **Opus at `high`** after an `[exec]` or `[deep]` wave; **Opus at `xhigh`** after an `[xdeep]` wave, a different model from its Fable author. A check-only fix-up (one whose only failure was `check_wave.py`: a reword, a missing commit, a stray path) runs its worker on the `[fast]` row too, since the script is the real check. In the desktop the Sonnet review is `claude-sonnet-5-5[effort=high]`; orchestrate on the desktop reviews inline until its phase 3. Point every review at the diff and the plan rather than the whole repo, since its cost scales with calls × context.
- **Codex** runs the GPT-6.2 family (2026-11-17). Set effort with `/model` → "More reasoning…", `model_reasoning_effort` in `config.toml` (`low` through `max`), or `-c model_reasoning_effort='"max"'`. Skip `ultra`: it hands delegation to the model, and these plans do their own delegation. `[xdeep]` switches harness: on FrontierCode 2.0, GPT-6.2 Astra at max (44.2%, $5.97) is no better than Sol at max (43.8%, $1.29), and both trail Opus 5.5 (47.3%) and Fable 5.2 (50.2%). Sol at max is the cheapest strong row in the picker.
- **Antigravity CLI** (`agy`) sets effort with `--effort`, `/effort` or `/model` ("Extra" is `xhigh`); only Neon and Hydrogen take `xhigh`. Confirm the plain model IDs with `agy models`: Google documents only `gemini-4-neon-xhigh`. Neon and Carbon need a Pro, Ultra or Enterprise plan. On CursorBench 4.1 Gemini 4 Neon leads every model (xhigh 65.4% at $10.67; medium 57.7% at $3.07, above Opus 5.5 high), but on FrontierCode 2.0 Neon at high (46.2%) trails Opus 5.5 and Fable 5.2, so the Claude rows stay. Hydrogen at low is weak (23.9%); use it only for steps that pass the [`[fast]` checklist](#fast-downgrade-checklist). Gemini CLI says it isn't tuned for Gemini 4.
- **Muse Code** runs Meta's Muse family: Wonder 1.0 (2026-10-12) for `[deep]` (FrontierCode 2.0 25.3% at $3.79, far below the Claude rows), Spark 1.3 for `[exec]` (CursorBench 4.1 41.9% at max), Ember 1.0 (2026-11-09) for `[fast]`, unbenchmarked at low. Meta documents no effort control for Muse Code; confirm `--reasoning-effort` or `/effort` still work. Don't use the `-contributor` models on private code: they cost a tenth as much because Meta trains on your data.
- **`grok`** (the Grok Build CLI, 2.x) sets effort with `/model <id> <effort>`, `/effort`, `grok --effort <level>`, or `[models] default_reasoning_effort` in `~/.grok/config.toml`; `grok models` lists the IDs. Its `Task` subagents take the effort in the model slug (`grok-4.7-low` to `grok-4.7-xhigh`, checked on 2.0.9 on 2026-12-03); on the Free plan a spawn naming `grok-4.7-low` was refused, and only spawns that name no `model` ran, on the parent's model. On CursorBench 4.1 Grok 4.6 beats 4.7 below xhigh: 44.3% at $5.26 at xhigh against 4.7 medium's 42.5%, and 33.1% at $1.76 at low against 4.7 low's 31.5%. The `grok-build-0.1` model is gone; `grok-build` in `config.toml` now names `grok`'s default agent, not a model. Since 2.0, `/model` also lists third-party models on Premium and above; where `grok models` shows the Claude IDs, the desktop row's Claude models run in `grok` too, at the same list rates.
- **`[xdeep]` outside Claude Code and the Grok Build Desktop.** Only Antigravity CLI has a model clearly above its own `[deep]` pick. Codex, Muse Code and `grok` on its own models switch harness for `[xdeep]` waves.

### Model price table

Standard list rates in USD per million tokens for every model in the picker. Grok Build charges provider list price for third-party models with no markup, apart from the Teams and Enterprise token rate above. Effort and bracket parameters don't change the rate; Fast variants do.

**Agent costs are API-equivalent.** Every agent cost a standard or skill computes (expected costs, [token lines](#token-line-format), the [Cost table](#cost-table)) prices tokens at these provider API list rates, cache tiers included, whatever the harness actually bills. Included usage, subscriptions, credits, Grok Build's pools and harness surcharges don't change the figure. That keeps costs comparable across harnesses and over time, and measures what a plan consumed rather than what a billing plan absorbed. Label the figures `API-equiv`. Pools and plan limits only inform which model runs a wave (the Grok Build Desktop bullets above). A model with no published API rate shows `n/a` and stays out of totals.

| Model | Used by | Input | Cached input | Output |
|---|---|---|---|---|
| `claude-fable-5-2` | `[xdeep]`: Claude Code `fable`, Grok Build Desktop | $8.00 | $0.20 | $40.00 |
| `claude-opus-5-5` | `[deep]`, reviews, audit-shaped `[xdeep]`: Claude Code `opus`, Grok Build Desktop | $4.00 | $0.20 | $20.00 |
| `claude-sonnet-5-5` | `[exec]`, `[fast]` reviews: Claude Code `sonnet`, Grok Build Desktop alt | $2.00 | $0.10 | $10.00 |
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

*As of 2026-10-01 (Claude rates: 2026-10-19; Grok Build: 2026-12-04). Sources: [Claude pricing](https://platform.claude.com/docs/en/about-claude/pricing), [Grok Build models and pricing](https://docs.grok.com/build/agents-window/models-and-pricing), [OpenAI pricing](https://developers.openai.com/api/docs/pricing), [Gemini pricing](https://ai.google.dev/gemini-api/docs/pricing), [Meta pricing](https://dev.meta.ai/docs/pricing-rate-limits), [xAI pricing](https://docs.x.ai/developers/pricing).*

On Claude Code, price by the model the alias resolved to (read it from `message.model`).

Cache-aware cost formula, which prices every [token line](#token-line-format):

    cost_usd ≈ ( uncached_input      × in_rate
               + cache_read_input    × cached_rate
               + cache_write_5m      × in_rate × 1.25
               + cache_write_1h      × in_rate × 2.00
               + output_tokens       × out_rate ) / 1_000_000

`output_tokens` includes reasoning tokens; [source precedence](#token-accounting--source-precedence) says how to normalize each harness's counts to these terms. `cached_rate` is the table's cached-input column. The write multipliers are Anthropic's (5-minute write = 1.25×, 1-hour write = 2.00× the input rate); GPT-6 also bills writes at 1.25×. The other providers charge no write premium, so their cache writes price at 1.00× the input rate.

### Token accounting — source precedence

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

- **Exact Claude Code totals after the session ends.** When the session process exits, Claude Code appends a cumulative `cost-state` record to the main transcript: `modelUsage.<model>` with `inputTokens`, `cacheReadInputTokens`, `cacheCreationInputTokens`, `outputTokens` (which already includes `thinkingTokens`) and `costUSD`, plus `totalCostUSD`, covering the main loop and its subagents. It is exact but absent while the chat is live, so [Final completion](#final-completion-all-groups-done) uses it to replace the `(output est.)` lines of sessions that have ended, found by the `session <id>` those lines carry. Headless `claude -p --output-format json` returns the same `modelUsage` and `total_cost_usd`.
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

The Model price table covers every harness in the picker; use its row for the model the wave ran on. Every figure is API-equivalent at list rates ([Model price table](#model-price-table)), not the bill.

### Token line format

Every actual token figure a driver reports, logs or sums is a **token line**, one per row, group and model (a parallel orchestrate wave has one per working directory):

    tokens <row> <group-id> (<model>): input ~X / cache read ~R / cache write ~W / output ~Y | ~$C API-equiv

For example:

    tokens wave-2 m2-s1-s3 (claude-sonnet-5-5): input ~1.2k / cache read ~2.1M / cache write ~48k / output ~22k | ~$0.76 API-equiv

- `<row>` names what spent the tokens: `wave-N` for a wave's work (its chat, or a subagent; `wave-N-fix`, `wave-N-fix2`, ... for a [fix-up wave](#wave-annotation-format)), `review-wave-N` for a [review beat](#review-beat) or orchestrate's review subagent, `kickoff` for the passive driver's kickoff chat, and `orchestrator-kickoff` (the session that kicked off), `orchestrator-resume` (a later session's start) or `orchestrator-wave-N` for orchestrate's parent; each session's last stretch is logged before it waits or ends. A step-up retry keeps its wave's `wave-N`.
- `<group-id>` is the wave's group identifier with hyphens (`m2-s1-s3`, orchestrate's `{task-id}`). A `kickoff`, `orchestrator-kickoff` or `orchestrator-resume` line uses the plan's base name.
- `<model>` is the slug the tokens ran on, without Grok Build Desktop's bracket parameters or a date suffix (`claude-haiku-4-5-20251001` is `claude-haiku-4-5`), so it names one [price table](#model-price-table) row. A wave that ran two models has two lines.
- `input` is uncached input. A plain `cache write` count is 5-minute writes, or the provider's only kind. Mark 1-hour writes `1h`, and show both kinds when both occur: `cache write ~40k 5m + ~8k 1h`. [Source precedence](#token-accounting--source-precedence) says how to normalize each harness's counts to these four terms.
- Round counts to two significant figures with `k` or `M`. The dollars are the [cache-aware formula](#model-price-table) over the four counts at the model's rates, so the line alone reproduces them. A model with no published rate shows `n/a API-equiv`.
- **Billed tokens** are input + cache read + cache write + output. Every token total, the [Cost table](#cost-table)'s included, is billed tokens.
- Append `(heuristic)` only when the line came from the accumulation heuristic, and `(output est.)` when only output was estimated (Claude Code calls without a `stop_reason` line). A line with neither label is real usage. An `(output est.)` line ends with `session <id>`, the Claude Code session whose transcript it came from, so a later chat can replace it from that session's `cost-state` record.
- A total sums its lines' counts. Its dollars are the sum of the lines' dollars, each at its own model's rates, never a blended rate applied to the summed tokens.

**Token log.** Both drivers append every token line to a `## Token log` section at the bottom of the plan file, below its counting header, as each row's work finishes, so the lines survive across chats. The kickoff creates the section. The [Cost table](#cost-table)'s actual columns are summed from it. A line from a better source (usage the Owner pastes, or a `cost-state` record) replaces the lines it covers: the same row, group and model over the same span. Usage that can't be split by row (Grok Build Desktop's CSV can't tell the Opus parent from an Opus `[deep]` subagent in the same minutes) replaces every line for that model in its span with one line, under the row that did most of the work, ending `(combined: <rows>)`.

**Counting header.** The kickoff that writes the Kickoff and the Cost table also writes a counting header directly under the `## Token log` heading, above every token line. It holds what a chat needs to write its own lines for this plan in the harness the waves are expected to run in (at kickoff, the one the Cost table's label names), so a pasted wave or review chat counts and prices from the plan alone, outside the cases the header's last line names. It is a bold label line naming that harness and a short list, about 1-2 KB:

- The line format, in backticks so no header line starts with `tokens`, with the row labels a pasted chat writes (`wave-N`, `review-wave-N`, and `wave-N-fix` and `review-wave-N-fix` for a fix-up wave), the group id with hyphens, the model as its price row names it, and the rounding rule.
- Where that harness keeps usage and how to normalize it: its row of the [source precedence](#token-accounting--source-precedence) table, which on Claude Code includes the dedupe by `message.id` and the `(output est.)` rule. On Grok Build Desktop, Muse Code and Antigravity CLI, the accumulation heuristic instead, in its form for a chat covered by one line (`T0` = 0), with what it counts, its constants, the cold start after each pause past the cache TTL and the `(heuristic)` label.
- One [price table](#model-price-table) row for each model this plan's waves and reviews run in that harness, alts the Next model rows name included, with any long-context surcharge.
- The cache-aware formula in one line, with the cache-write multipliers of those models.
- One line naming the cases that read this standard instead: a chat in another harness (its source-precedence row), a model the header doesn't list (the price table) and, on Grok Build Desktop, usage the Owner pastes (source 2).

A plan carries one counting header. On Claude Code's orchestrate workflow path it isn't used to count, since the parent writes every token line from `token_tally.py` (see [Who updates progress, and how](#who-updates-progress-and-how)); the plan still carries it for a pasted or passive chat. Replacing the Kickoff or re-entering the plan keeps it, and refreshes it in place when the waves will now run in another harness or on other models (a re-grouping that adds a tier, a [Model picker](#model-picker) change); a plan without one gets one. Never add a second header, and leave the token lines below it as they are. For a Claude Code plan whose waves run Sonnet, Opus and Haiku:

    ## Token log

    **Counting header (Claude Code)**

    - Line, one per model a chat ran, appended below: `tokens <row> <group-id> (<model>): input ~X / cache read ~R / cache write ~W / output ~Y | ~$C API-equiv`. `<row>` is `wave-N`, `review-wave-N`, or `wave-N-fix` and `review-wave-N-fix` for a fix-up wave; `<group-id>` is the wave's group id with hyphens (`m2-s1-s3`); `<model>` is `message.model` without a date suffix (`claude-haiku-4-5-20251001` is `claude-haiku-4-5`). Round counts to two significant figures with `k` or `M`.
    - Usage: `~/.claude/projects/<slug>/$CLAUDE_CODE_SESSION_ID.jsonl` (`<slug>` is the working directory with every character but a letter or digit turned into `-`, matched by prefix when long; without the id, the newest `.jsonl` there), plus its subagents' `<session-id>/subagents/**/agent-*.jsonl` in the same directory. Sum `message.usage` over assistant lines once per `message.id`, from the line with `stop_reason`: input `input_tokens`, cache read `cache_read_input_tokens`, cache write `cache_creation.ephemeral_5m_input_tokens` (with `ephemeral_1h_input_tokens` too, `cache write ~40k 5m + ~8k 1h`), output `output_tokens`. A call with no `stop_reason` line keeps its input-side counts, takes output as about 1,000, and its line ends `(output est.) session <id>`.
    - Rates by `<model>`, $ per Mtok input / cached / output: `claude-opus-5-5` 4.00 / 0.20 / 20.00; `claude-sonnet-5-5` 2.00 / 0.10 / 10.00; `claude-haiku-5-5` 0.10 / 0.01 / 0.50 (0.50 / 0.05 / 2.50 for a call whose prompt is over 100k tokens).
    - `$C` = (input × in + cache read × cached + 5m write × in × 1.25 + 1h write × in × 2.00 + output × out) / 1M.
    - In another harness, or on a model not listed here, count and price per plan-execution.md "Token accounting" and "Model price table" instead.

### Expected cost

The [Cost table](#cost-table) budgets each wave at kickoff from per-step anchors. The unit is one **medium plan step**: one FrontierCode v1.1 extended-set rollout, a maintainer-written issue turned into one mergeable patch with tests, median 308 lines over 6 files. Tokens are [billed tokens](#token-line-format). Dollars are API-equiv at the [Model price table](#model-price-table)'s rates. Rows marked "est." have no direct measurement and are rounded coarsely.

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

**Per wave.** Price each step at the row for the model and effort that run the wave's execution tier in the harness the estimate assumes ([Model picker](#model-picker)), so a folded `[fast]` step takes the `[exec]` row, and only an audit-shaped `[xdeep]` step takes the ultracode row. Then add the wave's review:

    wave tokens  = sum over its steps of (row tokens  × size factor) + review tokens
    wave dollars = sum over its steps of (row dollars × size factor) + review dollars

- **Review beat** (passive driver) and **review subagent** (orchestrate: one per working directory): 0.6× a medium step at the reviewer's model, in tokens and dollars (range 0.4-1.2×). After a `[deep]` or `[exec]` wave that is Opus 5.5 (high): about 1.0M and $0.54. After a `[fast]` wave, or for a check-only fix-up, it is Sonnet 5.5 (high): about 0.6M and $0.21 ([Model picker](#model-picker), review routing). After an `[xdeep]` wave it is Opus 5.5 (xhigh) without ultracode: about 1.9M and $1.1 (up to about $1.3 at 0.7×, the ratio read-only work shows at max). On another harness it is 0.6× that harness's row at the review's tier: its `[deep]` row (GPT-6.2 Sol max: about $0.32), its `[exec]` row after a `[fast]` wave, or its `[xdeep]` row after an `[xdeep]` wave (Gemini 4 Neon xhigh: about $1.5). A review's cost follows calls × context, not output, so even at Sonnet the review of a small `[fast]` wave can cost more than the wave.
- **Orchestrate's review after an `[xdeep]` wave** is the same 0.6× of the Opus 5.5 (xhigh) row, about 1.9M and $1.1, for each working directory the wave touched.

**Kickoff row** (passive driver). The kickoff chat reads the skill and plan, tags, and writes the markers, the Kickoff and the Cost table, the same work as the orchestrator's kickoff part below: about 1.5M and $1.0 on Opus 5.5 (high).

**Orchestrator row** (orchestrate only). The parent runs Sonnet 5.5 (high) by default, or Opus 5.5 (high) under `parent opus`. Its work is resending its own context, not writing, so its tokens don't change with the model and its dollars follow the rates: Sonnet is half of Opus at every rate ([Model price table](#model-price-table)). Where its review is inline (Grok Build Desktop, until its phase 3) the review is part of its wave share below; where it is a subagent, the wave's row carries it:

| Part | ~Tokens | ~$ Sonnet high | ~$ Opus high |
|---|---|---|---|
| Kickoff: read the skill and plan, tag, write the wave markers, Kickoff and Cost table, seed todos, git checks (priced at the kickoff session's model, often the planning session's Opus) | 1.5M | $0.50 | $1.0 |
| Start-up of the orchestrating chat after the new-chat handoff (a workstation, or a kickoff session on another model than the parent's) | 0.9M | $0.38 | $0.75 |
| Each wave: summary review, Review log line, plan bookkeeping, and the handoff refresh, commit and push | 1.1M, plus 0.16M per earlier wave | $0.48, plus $0.06 per earlier wave | $0.95, plus $0.11 per earlier wave |
| Each gate that waits on a human past the 5-minute cache TTL | 0.45M | $0.40 (a parent past ~150k tokens: the start-up row, answered in a fresh session) | $0.8 |

**Escalations** (a Sonnet parent only): each is an Opus 5.5 (high) read-only subagent over the plan's facts, about 0.3× a medium step, so about 0.5M and $0.27. They are unplanned, like fix-ups: the Cost table carries an `escalations` row with expected `—`, and its actual sums the `escalate-wave-*` [token lines](#token-line-format). *The Sonnet column is est.: the Opus figures at Sonnet's rates. Refresh it from the first Sonnet-parent runs.*

The per-wave share grows with the parent's context, by about 16k tokens a wave. A wave outlasts the cache TTL while the parent makes no calls, so each wave starts by re-writing the parent's whole context at the write rate. The waits follow the mode the kickoff proposes. Gated: count the canary gate, which waits when the first unit has more than one group and no group of the plan has passed yet (a one-group first unit has none; on a runner, each session's first multi-group unit waits again), and each gate 2, 3, 4 or 7 the plan crosses; gates asked in one question count as one wait. Unattended: those gates are logged, not asked, so count one wait, the kickoff answer. These figures come from the accumulation heuristic with Claude Code's 50k base context; Grok Build Desktop's base is unknown.

**Example** (Claude Code, passive driver; the [Cost table](#cost-table) shows the result):

- Wave 1 `[exec]`, 3 medium steps on Sonnet 5.5 (high): 3 × (1.0M, $0.35) = 3.0M and $1.05, plus its review, 0.6 × (1.7M, $0.90) = 1.0M and $0.54. About 4.0M and $1.6.
- Wave 2 `[deep]`, 1 large step on Opus 5.5 (high): 3 × (1.7M, $0.90) = 5.1M and $2.70, plus its review. About 6.1M and $3.2.
- Wave 3 `[fast]`, 4 small steps on Haiku 5.5 (medium): 4 × 0.3 × (2.6M, $0.05) = 3.1M and $0.06, plus its Sonnet review, 0.6 × (1.0M, $0.35) = 0.6M and $0.21. About 3.7M and $0.27.
- Kickoff on Opus 5.5 (high): about 1.5M and $1.0.
- Total: about 15M and $6.1. The reviews are 21% of it, and wave 3's review still costs about three times the wave.

**Accuracy.** A single step's figure is good to about 2-3× either way, and so are a wave's and a plan total's: the largest errors (the harness's base context, how a plan step compares to a FrontierCode task) are shared by every wave, so they don't cancel. Token counts also depend on the assumed cache split, while the dollars don't, since the anchors are dollars. Harness matters: Grok 4.7 (xhigh) costs $7.0 a FrontierCode step in Grok Build, about 2.9× what CursorBench's cost ratios predict. The Opus and Sonnet rows come from Claude Code runs that carried about 23-36k tokens of context per model call on average (input backed out of FrontierCode's dollars, over its call counts), so a setup with a 50k base context (skills, MCP and tool listings) runs above them: the cache reads of the extra base alone take the Opus 5.5 rows at high and xhigh to at least about 1.35× and 1.15×, and the Sonnet 5.5 row at high to about 1.3×.

*As of 2026-10-07; rows marked est. that cite CursorBench 4.1 (2026-11-18) or FrontierCode 2.0 (2026-11-24) were added 2026-12-03. Sources: [FrontierCode v1.1](https://cognition.com/frontiercode) (Cognition; extended set, cost per rollout in each vendor's own harness at list prices; leaderboard of 2026-09-29; v1 for the Gemini 3.1 Pro and Flash-Lite rows), [CursorBench 4.0](https://cursor.com/evals) (2026-09-10), Anthropic's [SWE-bench Pro subset](https://platform.claude.com/docs/en/about-claude/models/optimizing-for-cost-and-intelligence) (runs of 2026-09-19 and 20) and [Terminal-Bench 4.0 results](https://www.anthropic.com/claude-opus-5-5) (2026-09-22), the [Artificial Analysis Coding Agent Index](https://artificialanalysis.ai/agents/coding-agents) v1.5 (2026-10-05), [swebench.com](https://www.swebench.com/) bash-only trajectories (2026-02), and 97 Claude Code work agents on Opus 5.5 at xhigh (of 131 analysed) in this standards repo (2026-10) for the ultracode, review and orchestrator figures.*

**Refresh** the anchors when completed plans' actuals keep landing outside 0.5×-2× of expected, and re-derive a row when the [Model picker](#model-picker) changes its model or effort.

### Wave title format

Both drivers label each wave with the same human-scannable title so a wave is identifiable wherever it surfaces:

    Wave {n} of {t} [{tier}] {group-id}

For example, `Wave 2 of 3 [exec] repo-A m2 s1-s3`. Fill it in as:

- `{n}` — the 1-based wave number the title refers to, `N-fix`, `N-fix2`, ... for a [fix-up wave](#wave-annotation-format) (the wave a STOP marker is launching is the *next* wave; a Kickoff always refers to wave 1).
- `{t}` — the total wave count after the no-thrash folding pass (the same `N` as the Kickoff `Status:` line).
- `{tier}` — that wave's execution tier (`[xdeep]` / `[deep]` / `[exec]` / `[fast]`).
- `{group-id}` — the group identifier: heading IDs when the plan has them (e.g. `m2 s1-s3`), otherwise exact title text. For a parallel orchestrate wave, prefix each subagent's title with its working directory (repo or worktree name), e.g. `repo-B m2 s4-s6`.

Where the title surfaces:

- `personal-plan-orchestrate` passes it as the subagent's `description` (Grok Build Desktop `Task`, Claude Code's `Agent` path) or label (Claude Code's workflow), so it becomes the subagent's name in the agents list; on Claude Code `token_tally.py` reads it back to label the token lines. It is fixed at spawn — Grok Build Desktop exposes no supported way to update it later.
- `personal-plan-model-tiers` emits it as a `Suggested chat title:` line in every STOP marker and the Kickoff block, so the user can paste it as the new chat's name. There is no API for a foreground chat to set its own title, so this is **advisory** — emit it even though there is no guarantee the harness will use it.

### STOP marker template

Each STOP marker carries four things, formatted so the user can paste them straight into a new chat: a `Suggested chat title:` line ([Wave title format](#wave-title-format)), the tier transition direction, the next model + thinking level for **both** Grok Build Desktop and Claude Code, and a copy-pasteable prompt that names the next group, references the plan file by its absolute path, and includes a hard scope limit so the next agent halts at the next STOP.

Template (a `[deep] -> [exec]` transition):

    --- STOP: tier change [deep] -> [exec] ---

      Suggested chat title: Wave <n> of <t> [exec] <next group>

      Next model
        Grok Build Desktop: grok-4-7[effort=high,fast=false]   (or claude-sonnet-5-5[effort=high])
        Claude Code:        /model sonnet              (/effort high)

      Prompt to paste into the next chat:
        Wave <n> of <t> [exec] <next group>
        Read <absolute path to the plan file>. Execute <next group>.
        On branch <name> (task branch): commit each finished step.
        Before you stop, update plan progress: append ` (done)` to the
        headings you finished and flip ⬜ to ✅, update the Kickoff Status line, and flip the
        matching todos. Append one line per model this chat ran to the
        plan's "## Token log", counted and priced per its counting header:
          tokens wave-<n> <group-id> (<model>): input ~X / cache read ~R / cache write ~W / output ~Y | ~$C API-equiv
        Then stop at the next STOP marker and report what you changed and
        any deviations from the plan.

    ---

For an `[exec] -> [fast]` transition, the prompt should also remind the model not to generalize:

    --- STOP: tier change [exec] -> [fast] ---

      Suggested chat title: Wave <n> of <t> [fast] <next group>

      Next model
        Grok Build Desktop: claude-haiku-5-5[effort=medium]
        Claude Code:        /model haiku               (/effort medium)

      Prompt to paste into the next chat:
        Wave <n> of <t> [fast] <next group>
        Read <absolute path to the plan file>. Execute <next group>.
        On branch <name> (task branch): commit each finished step.
        These are mechanical edits -- apply exactly what the plan
        specifies; do not refactor, rename, or generalize. Before you
        stop, update plan progress (mark the headings you finished
        ` (done)` and flip ⬜ to ✅, update the Status line, flip the matching todos). Append
        one line per model this chat ran to the plan's "## Token log",
        counted and priced per its counting header:
          tokens wave-<n> <group-id> (<model>): input ~X / cache read ~R / cache write ~W / output ~Y | ~$C API-equiv
        Then stop at the next STOP marker and report back.

    ---

For an escalation back to `[deep]` (after `[exec]` or `[fast]`):

    --- STOP: tier change [exec] -> [deep] ---

      Suggested chat title: Wave <n> of <t> [deep] <next group>

      Next model
        Grok Build Desktop: claude-opus-5-5[effort=high]
        Claude Code:        /model opus                (/effort high)

      Prompt to paste into the next chat:
        Wave <n> of <t> [deep] <next group>
        Read <absolute path to the plan file>. Design <next group> (do not
        implement). The previous wave is reviewed in its own REVIEW beat
        (see the Review beat section), so do not re-review it here.
        On branch <name> (task branch): commit each finished step.
        Before you stop, update plan progress (mark the headings you finished
        ` (done)` and flip ⬜ to ✅, update the Status line, flip the matching todos). Append
        one line per model this chat ran to the plan's "## Token log",
        counted and priced per its counting header:
          tokens wave-<n> <group-id> (<model>): input ~X / cache read ~R / cache write ~W / output ~Y | ~$C API-equiv
        Stop after the design is written and report back.

    ---

For an escalation to `[xdeep]` (from any tier), use the `[deep]` escalation body above with the `[xdeep]` model row from the [Model picker](#model-picker):

      Next model
        Grok Build Desktop: claude-fable-5-2[effort=xhigh]
        Claude Code:        /model fable               (/effort xhigh)

For an audit-shaped wave ([upgrade checklist](#xdeep-upgrade-checklist)), use `/model opus` (`/effort xhigh`) instead and start the prompt with the keyword `ultracode` so that turn runs under ultracode; for one that may take more than one turn, run `/effort ultracode` in that chat instead. Grok Build Desktop has no ultracode, so its audit-shaped wave stays on Fable alone. Add one line naming the [upgrade checklist](#xdeep-upgrade-checklist) condition each step met. Never name max ([Model picker](#model-picker)).

Rules for filling in the template:

- `<absolute path to the plan file>` is the **fully-qualified absolute path** to the plan file, resolved when the plan was identified — for example: `/Users/gary/Projects/personal/public/.scratch/plan-topic-word.md`. Never emit a bare filename or a repo-relative path — the next chat may start from a different working directory. The one exception is a plan tracked in `specs/handoffs/` on a runner: give its repo-relative path, because the branch (named on the `On branch` line) is reopened on another machine where the container's absolute path means nothing.
- The `Next model` block names Grok Build Desktop and Claude Code. When the plan runs in Codex, Antigravity CLI, Muse Code, or the `grok` CLI, replace the Grok Build Desktop row with that harness's row from the [Model picker](#model-picker).
- Name the next group using whatever identifiers the plan uses: if headings
  carry IDs, use those (e.g. `m2 s1-s4`); if not, use exact title text
  (e.g. `the "Wire Redis client" through "Write integration tests" steps`).
- Always include the `Suggested chat title:` line in the [Wave title format](#wave-title-format). `{n}` is the **next** wave (the one this STOP launches), `{t}` the total wave count, and `{group-id}` the same identifier used to name the next group above. It is advisory — a foreground chat cannot set its own title, so emit it for the user to paste even though there is no guarantee the harness will use it.
- Always include the "Stop at the next STOP marker" hard limit so the cascade is preserved.
- `On branch <name> (task branch)` names the task branch the plan runs on. Each wave is a new chat, so a branch cut in an earlier one isn't "cut this session"; on a workstation, the Owner pasting the prompt names the branch for the work (git.md "Task branches and shared branches"), so a chat on `<name>` commits there without asking again. On a runner with an assigned branch, that branch wins even when it isn't `<name>`: the chat brings `<name>` onto it first (`git fetch origin <name>`, then `git merge --ff-only origin/<name>`, else `git merge origin/<name>`), so the plan and the earlier waves' commits come along, says in its first report that it isn't `<name>`, and puts its own branch on the remaining prompts' `On branch` lines (`<name>` stays as is). On a workstation, it proposes switching to `<name>` and waits, committing nothing until the Owner answers. With no task branch yet (a workstation on a shared branch), leave the line out; the chat that cuts one adds it to the remaining prompts with its first commit. The REVIEW prompt carries it only when the plan file is tracked (in `specs/handoffs/` on a runner), as `On branch <name> (task branch): commit the plan update before you stop.`; a plan in gitignored `.scratch/` stays uncommitted (never `git add -f`).
- Always include the **progress-update reminder** spelled out inline in the prompt body (append ` (done)` to finished headings and flip ⬜ to ✅, update the Kickoff Status line, flip the matching todos). The pasted chat usually does **not** re-load the driver skill, so this inline reminder is the only way the [Progress tracking](#progress-tracking) convention reaches it — never drop it. Do not factor it out into a separate checklist block in the plan; keep it in the prompt.
- Always include the **token-line reminder** the same way, with `<n>` and `<group-id>` (the group identifier with hyphens, `m2-s1-s3`) filled in. It sends the chat to the Token log's [counting header](#token-line-format) for how to count and price the line, never to this standard, so a pasted chat reads only the plan. The [Cost table](#cost-table)'s actual columns are summed from the Token log, and the prompt is the only place a pasted chat learns to write its line.
- Use `->` ASCII arrows rather than Unicode em-dash arrows so the marker is safe in terminals and grep.
- If the next group is a `[deep]` block being delegated to a parent, the prompt should say "design only, do not implement"; if it's `[exec]` or `[fast]`, the prompt should say "implement <next group>, stop at next STOP marker."

### Review beat

A **review beat** is a dedicated, read-only pass over the work a wave just produced, run **after every wave** before the next one starts. It exists so cheaper-tier output, and even `[deep]` output, is checked against the spec by a model at or above the author's tier before the plan builds further on it. Reviewing `[exec]` or `[deep]` work is `[deep]` work (catching architectural drift, broken contracts, security smells, duplication across the plan's earlier commits), so the beat pins Opus at high for those waves. A `[fast]` wave's beat runs Sonnet at high (`--- REVIEW: wave-N [exec] ---`): the wave is mechanical and specified line by line, and an Opus review would cost several times the wave. A wave that ran at `[xdeep]` gets an `[xdeep]` review (`--- REVIEW: wave-N [xdeep] ---`, Opus 5.5 at xhigh effort without ultracode; see the note after the template): a reviewer below the author's tier caps the review at its own level. The routing is the [Model picker](#model-picker)'s review bullet.

Whatever its tier, a review asks the code-shape questions as well as the spec ones: could an engineer who didn't write it understand it in one reading; does it duplicate something already in the repo or in this plan's earlier commits (name the pair); could it be fewer files or fewer public functions with no loss; does any helper exist only to satisfy a length rule (extraction that threads intermediate state through new parameters is a finding, not a fix). About 50 lines a function is a smell test, not a gate (code-style.md). A `consolidate` finding that names the files to merge is a legitimate `CONCERNS`, and a new file that the plan's [Shape](#shape) section lacks and the worker didn't explain is one too.

Cadence is recorded in the Kickoff block as a `review:` line. The default is `review: every-wave` — a beat follows every wave, including same-tier `[exec] -> [exec]` boundaries. (Contrast `personal-plan-orchestrate`, whose review is a read-only subagent per working directory after each wave, at the author's tier (on Grok Build Desktop, until its phase 3, the parent reviews inline), with the parent writing the same verdict to the [Review log](#review-log). It participates **log-only** and adds no human review gate beyond the gates of its recorded mode; see [Who updates progress, and how](#who-updates-progress-and-how).)

A review beat is **read-only and fail-closed**:

- It **reports**, it does not fix. A concern becomes a follow-up wave (or folds into the next wave's prompt) so the reviewing model and the fixing model stay separate and intentional.
- It does **not** start the next wave.
- It records a verdict line to the [Review log](#review-log).
- On `CONCERNS`, it blocks: set the Kickoff `Status:` line to `BLOCKED at gate review-wave-N`, re-post the concern, and end the turn. This is a fail-closed gate per [STOP gate semantics](#stop-gate-semantics-fail-closed) — the next wave does not start until a human resolves it.

In the passive flow, the beat is emitted as a marker immediately **after** the just-finished wave's last heading and **before** the next `--- WAVE …` / `--- STOP …` marker. It is cheap to run despite pinning Opus — see the cost note under [Model picker](#model-picker).

Template:

    --- REVIEW: wave-N [deep] ---

      Suggested chat title: Review wave <n> of <t> [deep] <just-finished group>

      Next model
        Grok Build Desktop: claude-opus-5-5[effort=high]
        Claude Code:        /model opus                (/effort high)

      Prompt to paste into the next chat:
        Review wave <n> of <t> [deep] <just-finished group>
        Read <absolute path to the plan file>. Review the work completed in
        wave <n> (<group-id>) against its spec: read `git diff <from>` and
        `git status`, where <from> is the commit after `..` on the last
        Review log line (for the first review, `git merge-base HEAD
        origin/<default branch>`), and check it against the plan steps and
        any acceptance criteria. This is READ-ONLY -- do not fix anything
        yourself and do not start the next wave. Append one line to the
        "## Review log" section of the plan file (create the section if
        absent), with <to> from `git rev-parse --short HEAD`:
          review wave-<n> (<group-id>) <from>..<to>: PASS|CONCERNS - <one-line note> - <YYYY-MM-DD>
        Append one line per model this chat ran to "## Token log",
        counted and priced per its counting header:
          tokens review-wave-<n> <group-id> (<model>): input ~X / cache read ~R / cache write ~W / output ~Y | ~$C API-equiv
        If the verdict is CONCERNS, also set the Kickoff Status line to
        `BLOCKED at gate review-wave-<n>`, re-post the concern, and stop.
        On PASS, update the Status line `last review:` field and report back.
        On branch <name> (task branch): commit the plan update before you
        stop.

    ---

Keep that last line only when the plan file is tracked (the [STOP fill-in rules](#stop-marker-template)); a plan in `.scratch/` isn't committed. The token-line reminder follows the same fill-in rule as in the STOP prompts.

The last wave's review also does the plan's [final completion](#final-completion-all-groups-done), since no chat runs after it. Its prompt adds, after the `On PASS` line:

        On PASS, this was the last wave, so also finish the plan: replace
        the Kickoff marker line with `--- KICKOFF: plan complete ---` and
        its Status line with `N/N groups done | completed <YYYY-MM-DD>`,
        add the `actual tokens` and `actual $` columns to the Cost table
        from "## Token log" (your own lines included), and append the
        Completion summary, per plan-execution.md "Final completion".

On a plan that runs `review:` off, the last wave's own prompt carries the same instructions instead. When the last wave's review returns `CONCERNS`, its fix-up wave's review becomes the last review and carries them; when the Owner waives the concern instead, the chat that records the waiver runs final completion.

For a wave that ran at `[xdeep]`, change `[deep]` to `[xdeep]` in the marker, the chat title, and the prompt's first line, and use these rows:

      Next model
        Grok Build Desktop: claude-opus-5-5[effort=xhigh]
        Claude Code:        /model opus                (/effort xhigh)

Leave ultracode off for the review, in Claude Code too: a review is one read-only verdict, and fan-out would multiply its tokens. The reviewer is Opus 5.5 at xhigh after every `[xdeep]` wave, a different model from the Fable that wrote it.

For a wave that ran at `[fast]`, the marker is `--- REVIEW: wave-N [exec] ---`, the chat title and the prompt's first line say `[exec]`, and the rows are:

      Next model
        Grok Build Desktop: claude-sonnet-5-5[effort=high]
        Claude Code:        /model sonnet              (/effort high)

### Review log

The **Review log** is a durable `## Review log` section at the bottom of the plan file (parallel to the [`## Token log`](#token-line-format) the drivers maintain). It persists review verdicts across separate chats so a fresh session — or the final wave — can see the full review history. Both drivers write to it: the passive driver from each review beat, `personal-plan-orchestrate` from its parent after each wave.

One line per reviewed wave:

    review wave-<n> (<group-id>) <from>..<to>: PASS|CONCERNS - <one-line note> - <YYYY-MM-DD>

For example:

    review wave-1 (m1-s1-s5) 3f2a9c1..8d0e4b7: PASS - standards wording is internally consistent - 2026-06-07
    review wave-2 (m2-s1-s2) 8d0e4b7..c41f0a2: CONCERNS - s2 skips the orchestrate log-only note - 2026-06-07

- `<from>..<to>` is the commit range the review read (`git diff <from>` also covers uncommitted work). The next review starts from this line's `<to>`. On a shared branch, where waves stay uncommitted, both ends are the same commit.

- `<n>` is the wave's label: `2`, or `2-fix`, `2-fix2` for a [fix-up wave](#wave-annotation-format).
- `PASS` verdicts let the next wave proceed; `CONCERNS` is fail-closed (see [Review beat](#review-beat) above). Under orchestrate, the first `CONCERNS` of a group gets its `N-fix` wave with no gate in either mode, unless it records a worker's disclosed breach (below).
- **A failed check.** Orchestrate checks each group's commits with `check_wave.py` (commit shape, step coverage, scope). A failed check is logged as that group's line with verdict `CONCERNS` and a note that starts `check_wave.py:`, quotes the failing output on one line, and ends `; review PASS` or `; review CONCERNS: <the review's note>`:

      review wave-2 (repo-b m1 s4) 846932b..518e99f: CONCERNS - check_wave.py: repo-b: m1.s4 has no commit; review PASS - 2026-10-06

  The line keeps the grammar above, so the failure makes the group's fix-up like any other `CONCERNS`. A scope breach (an edit in a directory with no group, or a `from` that is no longer an ancestor) gets no such line: it stops at gate 1, since no fix-up can repair it.
- **A worker's disclosed breach.** A rule of its prompt a worker reports breaking or trying to break (an outward command, an edit outside its directory, a push), blocked or ran, is logged as that group's line with verdict `CONCERNS` and a note that starts `worker disclosed: <its words>` and ends with the review's verdict. It stops at gate 1 in both modes, and its fix-up is gate 1 too, never an automatic one.
- **Streaks.** The k-th `CONCERNS` line in a row for a group, a failed check included, makes its next unit the fix-up `N-fix` (k = 1), `N-fix2`, `N-fix3`. A `PASS` or `WAIVED` line ends the streak.
- **A waiver.** At a gate 1 that a streak raised, the Owner may accept the concern instead of approving the next fix-up. The parent logs it as `review wave-<n> (<group-id>) <from>..<to>: WAIVED - <the Owner's answer, whitespace collapsed> - <YYYY-MM-DD>`, which ends the streak as a `PASS` does. The words are the Owner's message verbatim; a pasted Kickoff prompt never waives.
- **An escalation.** A Sonnet orchestrate parent hands its judgment calls (gate 0, a re-plan, a step-up, a second `CONCERNS` on a group, an unclear `needs_info`) to an Opus subagent, and the unit's line ends its note with `; escalated: <reason>` for each, after any `; passed unattended: …`. It changes no verdict; the Completion summary counts them.
- The verdict also surfaces in the Kickoff `Status:` line `last review:` field (see [Updating the Status line](#updating-the-status-line)) so re-entry sees the latest result without scanning the log.

### Kickoff template

A Kickoff block tells the next agent how to **start** executing a tagged plan: which model to run on and what prompt to paste. Same shape as a STOP marker, but emitted once at the top of the plan file rather than at each tier transition. Every plan that has been processed by `personal-plan-model-tiers` or `personal-plan-orchestrate` should carry exactly one Kickoff block at the top.

Placement and idempotence:

- The skill writes the Kickoff block at the **top of the plan file**, above the first heading, inside a fenced code block so it pastes cleanly.
- The block is idempotent: if a Kickoff block already exists at the top of the file (matching the marker line `--- KICKOFF: ... ---`), the skill **replaces** it with the appropriate variant rather than appending. A plan never carries more than one Kickoff block.
- The [Cost table](#cost-table) goes directly below the Kickoff block. Replacing the Kickoff keeps it, under the Cost table's own idempotence rule.
- The kickoff writes the [counting header](#token-line-format) at the top of `## Token log`, creating the section at the bottom of the plan. Replacing the Kickoff keeps it, under the header's own idempotence rule.
- Skills must not modify any other content in the plan when writing the Kickoff, apart from that Cost table and counting header. Tagging rules, STOP markers, and existing prose all stay where they are.

Ask-user rule (after writing the Kickoff):

> Continue execution in this chat, or hand off to a new chat for clean context? (default: new chat)

Where the harness has a choice dialog (Claude Code's `AskUserQuestion`), ask it there, with two options: `New session (Recommended)` and `This session`. On a Claude Code cloud runner with `create_session`, the new-session option splits in two: `Start a new session now (Recommended)`, whose description names the repo, the first wave's model and the task branch, and `Queue a card`. Treat any non-affirmative answer (silence, dismissal, a declined dialog, ambiguous reply) as **new chat**, and on such a runner as a card: nothing starts spending without a yes. On new chat, halt and hand the Kickoff prompt over as [Handing work to another session](#handing-work-to-another-session) says: a session started on the task branch (`source_revision` and `outcome_branch` both the task branch, so the run keeps one branch), else a card, and either way print the prompt on its own ([Printing a prompt in chat](#printing-a-prompt-in-chat)). On current chat, continue per the skill's procedure; nothing needs copying.

`personal-plan-orchestrate` folds this question into its **kickoff question**, asked once per plan run after the Kickoff, the Cost table and the counting header are written and saved. That one question proposes a mode (`Proposed mode: gated.` or `unattended.`), names the waves, the expected total, the gates the plan crosses and, on a workstation, the task branch it will cut. A workstation's answer is also the yes to cut the branch. Where the harness has a choice dialog, the question becomes one dialog with a mode question, a session question (this session or a new one) and a parent question (Sonnet high or Opus high); typed, new chat stays a workstation's default (`here` in the answer keeps this chat), and a runner goes on in the same session. The question's answer is read as [STOP gate semantics](#stop-gate-semantics-fail-closed) describes.

Two variants. The **passive** variant (used by `personal-plan-model-tiers`) picks the model from the first tagged group's tier; the **active** variant (used by `personal-plan-orchestrate`) names the parent's model: the `[exec]` Sonnet row by default, the `[deep]` Opus row under `parent opus`.

Passive variant — `[exec]` first wave (the most common shape):

    --- KICKOFF: begin execution at [exec] ---

      Status: 0/N groups done | last review: — | current: <first group> [exec] | updated YYYY-MM-DD

      review: every-wave

      Suggested chat title: Wave 1 of N [exec] <first group>

      Next model
        Grok Build Desktop: grok-4-7[effort=high,fast=false]   (or claude-sonnet-5-5[effort=high])
        Claude Code:        /model sonnet              (/effort high)

      Prompt to paste into the next chat:
        Read <absolute path to the plan file>. Begin execution at the top
        of the plan.
        On branch <name> (task branch): commit each finished step.
        Before you stop, update plan progress: append ` (done)` to the
        headings you finished and flip ⬜ to ✅, update the Kickoff Status line, and flip the
        matching todos. Append one line per model this chat ran to the
        plan's "## Token log", counted and priced per its counting header:
          tokens wave-1 <group-id> (<model>): input ~X / cache read ~R / cache write ~W / output ~Y | ~$C API-equiv
        Then stop at the next STOP marker and report what you changed and
        any deviations from the plan.

    ---

Passive variant — `[fast]` first wave (prompt body adds the "no refactor" reminder):

    --- KICKOFF: begin execution at [fast] ---

      Status: 0/N groups done | last review: — | current: <first group> [fast] | updated YYYY-MM-DD

      review: every-wave

      Suggested chat title: Wave 1 of N [fast] <first group>

      Next model
        Grok Build Desktop: claude-haiku-5-5[effort=medium]
        Claude Code:        /model haiku               (/effort medium)

      Prompt to paste into the next chat:
        Read <absolute path to the plan file>. Begin execution at the top
        of the plan.
        On branch <name> (task branch): commit each finished step.
        These are mechanical edits -- apply exactly what the
        plan specifies; do not refactor, rename, or generalize. Before you
        stop, update plan progress (mark the headings you finished
        ` (done)` and flip ⬜ to ✅, update the Status line, flip the matching todos). Append
        one line per model this chat ran to the plan's "## Token log",
        counted and priced per its counting header:
          tokens wave-1 <group-id> (<model>): input ~X / cache read ~R / cache write ~W / output ~Y | ~$C API-equiv
        Then stop at the next STOP marker and report back.

    ---

For a `[deep]` or `[xdeep]` first wave, use the same body as the `[exec]` example with that tier's model row from the [Model picker](#model-picker) above. An `[xdeep]` first wave also takes the additions from the [STOP marker](#stop-marker-template) `[xdeep]` note: the `ultracode` opt-in for an audit-shaped wave and the checklist line.

Active variant — orchestrate (a Sonnet parent by default), as written once the kickoff question is answered:

    --- KICKOFF: begin orchestration ---

      Status: 0/N groups done | last review: — | current: <first group> [<tier>] | updated YYYY-MM-DD

      mode: <gated|unattended> | proposed <gated|unattended> (harness=<h> runner=<r>; <short note>) | guard 3x min $50 | fixups 2 | parent sonnet | confirmed YYYY-MM-DD session <id>: <the answer>

      review: every-wave (log-only)

      Next model
        Grok Build Desktop: claude-opus-5-5[effort=high]   (parent opus there until its phase 3)
        Claude Code:        /model sonnet              (/effort high)

      Prompt to paste into the next chat:
        In <owner>/<repo>, read specs/handoffs/plan-<topic>-<word>.md. The plan is already tagged.
        On branch <name> (task branch): subagents commit each finished step.
        Run in <unattended|gated> mode.
        Run the personal-plan-orchestrate skill and resume at its loop.md:
        dispatch subagents per its procedure and pause only where the
        recorded mode stops. Do not execute plan work inline. The mode line
        above is the kickoff answer. If the Status line shows BLOCKED,
        re-post that question and wait; otherwise record the mode, print the
        kickoff summary and begin dispatching.

    ---

Rules for filling in the template:

- `<absolute path to the plan file>` is the **fully-qualified absolute path** to the plan file, resolved when the plan was identified — for example: `/Users/gary/Projects/personal/public/.scratch/plan-topic-word.md`. Never emit a bare filename or a repo-relative path — the next chat may start from a different working directory. The one exception is a plan tracked in `specs/handoffs/` on a runner: give its repo-relative path, because the branch (named on the `On branch` line) is reopened on another machine where the container's absolute path means nothing.
- For the passive variant, the `<tier>` is the **execution tier of the first wave** after the no-thrash folding pass (see [No-thrash rule](#no-thrash-rule)). This is normally the tag on the first executable heading, walking top-down — higher-level grouping headings (milestones, phases) are untagged and ignored, per [Tag placement](#tag-placement). The one exception: when a short leading `[fast]` run (< 3 steps) is folded into the following `[exec]` wave, the first wave executes at `[exec]`, so the Kickoff shows `[exec]` even though those headings keep their honest `[fast]` tags.
- The `On branch <name> (task branch)` line follows the [STOP marker](#stop-marker-template) rule: the task branch when there is one, left out until a task branch exists. In the active variant the line is always present, since orchestrate runs only on a task branch: it names the plan repo's branch, and when a working repo's branch differs it lists each (`On branches public feature/auth-otter, api feature/auth-otter-quill (task branches): subagents commit each finished step.`). The parent passes the branch to every dispatch as the git instruction.
- For the active variant, the model is the parent's, whatever the first wave's tier: `/model sonnet` at `/effort high` under `parent sonnet` (the default), `/model opus` at `/effort high` under `parent opus`; on Grok Build Desktop the kickoff writes `parent opus`, so `claude-opus-5-5[effort=high]`, since its parent reviews inline until its phase 3. A Sonnet parent hands gate 0, re-plans, step-ups, a second CONCERNS on a group and an unclear `needs_info` to an Opus high subagent and logs each as `; escalated: <reason>` on the [Review log](#review-log) line (the skill's "The parent"). Older plans whose marker reads `begin orchestration at [deep]` keep it: only the `--- KICKOFF:` prefix is read.
- The active variant's **`mode:` line** sits right under `Status:`. Before the kickoff answer it reads `mode: pending | proposed <mode> (harness=<h> runner=<r>; <short note>) | guard 3x min $50 | fixups 2 | parent sonnet`, with Status `BLOCKED at gate mode`; `harness` is `claude-code`, `cursor`, `codex`, `grok`, `gemini` or `muse`, and `runner` is `cloud`, `self-hosted`, `ci` or `none` (a workstation). The answer replaces `pending` with the mode and appends ` | confirmed <date> session <id>: <the answer, whitespace collapsed>`; the Owner's words come last, so they never set `guard` or `fixups`. `guard` is the cost guard's multiple of the Cost table's Total and its dollar floor; `fixups` is the automatic fix-up cap per group; `parent` is `sonnet` or `opus` (absent reads as `sonnet`; any other value is gate 0), set by the kickoff answer or a short message mid-run, never by the words after `confirmed`.
- The active variant's prompt has the **plan line** first, in place of the absolute path above: `In <owner>/<repo>, read <repo-relative path>.`, the repo as `<owner>/<repo>` from its origin URL (its folder name when it has no remote). A plan in no git repo (decision 11) uses `Read <absolute path>.`, which works only on that machine. The **mode line**, `Run in unattended mode.` or `Run in gated mode.` on its own line, is written with the kickoff answer and never before it: until then the prompt has no mode line, so a prompt copied early confirms nothing. Only a mode switch rewrites it afterward, and a cloud session that keeps its own branch rewrites the `On branch` line. The **last sentence** (re-post a `BLOCKED` question, otherwise record the mode and begin) is what makes pasting the prompt continue the run.
- Use `->` ASCII arrows rather than Unicode em-dash arrows so the marker is safe in terminals and grep.
- Fill in the `Status:` line with the total group count (`N`), the first group's identifier, and today's date. Update it as execution progresses (see [Progress tracking](#progress-tracking) below).
- For the passive variants, include the `Suggested chat title:` line in the [Wave title format](#wave-title-format) for the first wave (`Wave 1 of N [<tier>] <first group>`). It is advisory — a foreground chat cannot set its own title, so emit it for the user to paste even though the harness may ignore it. The active orchestrate variant has no such line: its per-wave titles are its dispatches' descriptions.
- For the passive variants, always keep the **progress-update reminder** spelled out inline in the prompt body (append ` (done)` to finished headings and flip ⬜ to ✅, update the Status line, flip the matching todos). A fresh chat that pastes this prompt usually does **not** re-load the driver skill, so this line is the only way the [Progress tracking](#progress-tracking) convention reaches the worker — it is the single most common reason a wave finishes without being marked done, so never drop it. Keep the token-line reminder too, filled in per the [STOP fill-in rules](#stop-marker-template). (The active orchestrate variant re-loads the skill, so its parent applies the updates per the skill procedure instead; see [Who updates progress, and how](#who-updates-progress-and-how).)
- For both variants, write the Token log's [counting header](#token-line-format) for the harness the Cost table names. The passive prompts send every pasted chat to it, and the orchestrate parent on Grok Build Desktop quotes it into each dispatch prompt (Claude Code's workflow path needs no quote: the parent writes the token lines).

### Printing a prompt in chat

The Kickoff block and each STOP marker live in the plan, where the prompt is one part of a larger fenced block. When a driver hands the Owner a prompt to start a new session, it prints the prompt **on its own**, so a copy button copies exactly the prompt:

- A ```` ```text ```` fence at the left margin, never inside a list item or a quote, holding only the prompt's lines with their indentation removed: no marker, `Status:`, `mode:` line, `Next model` rows or `Prompt to paste into the next chat:` header.
- The chat title and the model to pick (`/model opus`, `/effort high`; Grok Build Desktop's slug) go as prose above the fence.
- The prompt never holds a ```` ``` ```` line, which would end the fence early and break the rendering.
- Orchestrate prints its Kickoff prompt only once the prompt has its mode line (after the kickoff answer); an earlier copy confirms nothing and makes the next session ask again.
- Where the harness can queue or start the session itself (Claude's suggested-task card, or `create_session` on a Claude Code runner), hand it over as [Handing work to another session](#handing-work-to-another-session) says, with the same prompt behind the header, and still print it for when the card is dismissed or the session fails to start. The header goes inside the fence too, so a paste carries its preflight; orchestrate's Kickoff prompt is the exception (below).

The plan's copy stays where it is: `plan_state.py` reads the orchestrate prompt from inside the Kickoff fence.

### Handing work to another session

Any session that hands work to a new one (a driver's Kickoff, STOP or REVIEW prompt, a milestone's review card, a codebase-review remediation, a follow-up) picks the way, opens the prompt with the header and preflight, and, for a set with waits, adds queue lines. core.md "Queue sessions" is the summary; this is the procedure. The evidence and the probe behind it are in the public repo's `specs/session-queuing.md`.

**Tier it first.** Every handed-over unit gets its tier before anything else, plan or no plan: a follow-up bug, a review card or a one-line "queue this" is tagged by [Tiers](#tiers) the same way a plan step is, doubt resolving down, with the one-line reason for a `[deep]` or `[xdeep]`. The tier picks the model, the model decides whether a card can land right, and both go in the title and the header. The plugin's `card_guard.py` hook refuses a card or a `create_session` whose title has no tier or whose prompt has no `Model:` or `Preflight:` line; it checks presence only, never which tier.

**Pick the way.** The steps of one PR never go to another session ([Execution recommendation](#execution-recommendation)); what's handed over is a PR's worth of work, a review, or a follow-up.

1. **On a Claude Code runner with `create_session`, start sessions.** A child started with the tier's `model` and `effort` lands right; a card starts on this session's model. In the Owner's 2026-11 history 8 of 11 sampled cards started on the wrong model (one `[fast]` fix ran wholly on Opus, at about 31× its Haiku cost) and all 5 sampled children started right (`specs/session-queuing.md` "History review, 2026-12"). Ask once with `AskUserQuestion`: `Start N sessions now (Recommended)`, its description listing each session's repos, model, branch and title, and, when the set has waits, adding `and each dependent as its prerequisites are ready` with the dependents listed too; and `Queue cards`. A yes covers every session and dependent it listed, and nothing else: it is the standing yes the baton pass under **Order** runs on, so the set needs no further click. Anything else (declined, dismissed, timed out, typed words that aren't a yes) queues cards, which still wait for a click. A session in plan mode queues cards: a child in plan mode stalls at plan approval.
2. **A card** (Claude's suggested-task card, `spawn_task`) for an out-of-scope follow-up (the use Anthropic documents for cards), on a surface without `create_session` (a workstation's desktop app or CLI), or when the Owner asks to queue. A card's session takes this session's repo and starts on this session's current model unless the Owner changes it first: the card's **Options** button sets model, environment, worktree and permissions before Start (Claude desktop docs, "Start a task that Claude suggests"). So the title carries the tier, the `tldr` starts with the model and effort to pick (`Sonnet high: backfill the status column`), and the preflight catches a card started as it came. Read the card tool's schema when you load it and set every field it offers for repos, model, effort or branch; today it has `title`, `tldr` and `prompt`. When the tool grows those fields, this rule sets them with no change here.
3. **Neither tool** (Grok Build Desktop, Codex, Gemini, Muse, `grok`): print the prompt ([Printing a prompt in chat](#printing-a-prompt-in-chat)).

Print every prompt as well, for when a card is dismissed or a session fails to start.

**Before handing over, check it isn't done or queued.** Search the repo's merged and open PRs for the finding id, the step id or the `Queue:` line, and skip a title this set already queued or started (`list_sessions` with `mine: true` finds started ones; a `spawn_task` that timed out may still have queued its card, so look before retrying). In the 2026-12 history two cards rediscovered a fix that had already merged, one of them after eight hours open, and timeouts left duplicate cards.

**Starting a session.** One session per repo; a session that only reads another repo attaches it read-only with `add_repo`. Pass:

- `source_url`: the repo, `https://github.com/<owner>/<repo>`.
- `source_revision`: the branch to start from, pushed first (an unpushed branch fails at start with `ref_not_found`, and the session can't recover). Leave it out to start from the default branch.
- `outcome_branch`: the branch the session is assigned, and opens its PR from. For `On branch X`, X (with `source_revision` X too), so the work stays on one branch. For new work and for `Base branch X`, leave it out and the harness assigns a `claude/…` branch.
- `model`: from the table below. `effort`: from the table, when the tool offers it. `permission_mode`: this session's (`get_session` with no id); left unset, the probe's child got `default`.
- `title`: the card title it would have had. `prompt`: the header, then the prompt.

The session starts checked out on `source_revision` (or the default branch), not on its assigned branch, so when the two differ the prompt says to `git switch -c <assigned branch> --no-track` before the first commit; the harness says so too, but don't rely on it. After starting them, `get_session` each and report their ids. The parent hears back only when a child's turn fails; otherwise it checks with `get_session` and `list_events`.

| Tier | `model` | Effort in the header |
|---|---|---|
| `[xdeep]` | `claude-fable-5-2` (`claude-opus-5-5` when audit-shaped) | xhigh; `ultracode` as the prompt's first word when audit-shaped |
| `[deep]` | `claude-opus-5-5` | high |
| `[exec]` | `claude-sonnet-5-5` | high |
| `[fast]` | `claude-haiku-5-5` | medium |

These follow the [Model picker](#model-picker)'s Claude Code row; change both together. Pass the table's effort to `create_session` as its `effort` field when the tool offers one. A card's tool can't set model or effort, so its `tldr` and header name both, the Owner picks them under Options, and the session asks for them when it started as it came.

**The header and preflight.** Every handed-over prompt opens with these lines, the brackets filled in or dropped:

    Repos: <owner>/<repo> (primary)[, <owner>/<repo>]
    Model: <model id> (/model <alias>), effort <level> (/effort <level>)
    Branch: work on your assigned branch (on a workstation, cut fix/<slug> off the default branch)
    [Queue: <set> <n>[ after <m>[ (<owner>/<repo>)][, <k>]]. Put "Queue: <set> <n>" in your PR description.]
    [Digest: <the set digest's URL>]
    Preflight: before anything else, check that `git remote get-url origin` is the primary repo and that you run the model above (on a runner, get_session with no id; elsewhere, your system prompt). If either is wrong, do no work and recover as plan-execution.md "Handing work to another session" says. Say in your first line the effort this wants, in case you aren't at it. Then check the work isn't done already: search the default branch and open PRs for <the finding id, step id or queue line>; if it is, say where in one line and stop. [Then check the queue prerequisites, same section.] [Then write your row in the set digest, same section.]

A prompt whose steps should run to merge-ready without the Owner approving each one says what done means in a `Done when:` line, which is the approval in a session started from a card or `create_session` ([STOP gate semantics](#stop-gate-semantics-fail-closed)); a prompt printed for the Owner to paste gets no such approval, and leave the line out when the Owner should approve step by step. The `Branch:` line is `Branch: Base branch X: open your PR against X` when the PR should land on X, and is dropped when the prompt carries its own `On branch` line (git.md "Task branches and shared branches" says how a runner reads both). Orchestrate's Kickoff prompt goes over verbatim, with no header: its hook matches a paste against the prompt in the plan, and its Claude Code adapter sets the model itself.

**Recovering from a wrong repo or model.** The session does no work and never starts another session: a relaunch would leave this one holding its runner until idle release. After its reply it ends the turn, so the wrong session spends one short turn.

When the repo is right and only the model is wrong, on a harness that switches models in a session (Claude Code, local or cloud), the session has just started and holds nothing but the prompt, so switching in place costs less than a new session. Its whole reply is:

    Wrong model: this wants claude-sonnet-5-5 at high effort; this session runs claude-opus-5-5.
    Switch here, then say go:
    /model <alias>
    /effort, then pick <level> and press s to keep it to this session

The effort line is there because the session can't see its own level, and a level typed after `/effort` or confirmed with Enter becomes that model's default, while `s` in the slider keeps it to the session ([Model picker](#model-picker) notes). On go, it runs the preflight again and starts the prompt. When the repo is wrong, or the harness can't switch models in a session, the whole reply is, in order:

1. One line naming what's wrong: origin's URL and the primary it wants, or the model it wants and the one it runs.
2. The prompt, header included, in a `text` fence ([Printing a prompt in chat](#printing-a-prompt-in-chat)).
3. What to set for the new session, all three every time, below the fence so they're the last thing on screen:

       Repos:
       - <owner>/<repo> (primary)
       - <owner>/<repo>
       /model <alias>
       /effort <level>

   One bullet per repo, from the header's `Repos:` line, the primary first with ` (primary)` after it.

**The set digest.** A set started as sessions gets one page the Owner can read instead of a coordinator session: an Artifact published from `personal-merge-train`'s `templates/digest.html` with the `db` capability, `meta/run.shape` `queue`, and a row per session (`cars/c-<n>`: queue number, title, tier, model, `after`, branch, base, PR, state, session, cost; that skill's `reference.md` "Queue set digest" has the shape). Where the Artifact tools exist, the session that starts the set publishes it (load `artifact-capabilities` first), writes `meta/run` and every row `pending`, and puts `Digest: <URL>` in every prompt's header and every `Then start:` prompt. Each session in the set keeps its own row with `ArtifactData`: at start, after its preflight and prerequisite check (`working`, its session URL, model, branch); when its PR opens (`draft`, the PR); at merge-ready (`ready`); and at merge (`merged`, its cost from `token_tally.py` over its own session directory with `--parent-window start:end`, else what the harness shows, else `—`), with `meta/run.updated` each time. A session that starts a dependent writes that row's `session` and `working` right after `create_session`. The digest is a view and a claim, never the authority: a merged or open PR is read from GitHub. Where the tools aren't there, or a prompt's header has no `Digest:` line, the queue lines and the PR search below are the state, as before; a failed row write is retried once, then said in the session's report, and never stops the work.

**Order.** When any unit must wait on another, number them, put each wait right after its number, then the tier, and end every numbered title's prefix with a colon: `1 [deep]: Add status column`, `2 after 1 [exec]: Backfill status`. An unnumbered title starts with its tier (`[fast] Fix stale badge`). One with no `after` can start now; one with no ties to the others gets no number; name only direct prerequisites (`3 after 2`, not `3 after 1, 2`, when 2 already waited on 1). The session list reorders once they start, so the title is the only place the order survives, and a queued title can't change: if the set changes, dismiss the cards that haven't started and queue them again, renumbered. Name the set `<topic>-<word>` (the handoff naming). Each prompt's header carries its queue line, so each PR description carries `Queue: <set> <n>`. After the preflight, a dependent checks each prerequisite by finding its PR (the digest's row names it once it's open, a shortcut; the search is the check): `gh api -X GET search/issues -f q='repo:<owner>/<repo> is:pr in:body "Queue: <set> <m>"'` (where `gh` can't reach the repo, the GitHub tools' PR list, reading bodies). A merged PR means go, from the default branch. An open one means stack on it when git.md "Stacked PRs" says all four hold (for "waiting costs something", hold when it's already merge-ready: out of draft, required checks green, no requested review pending) and it's the only prerequisite still open, with every merged one already in its branch: for each merged prerequisite, its pre-merge `head.sha` or its `merge_commit_sha` is an ancestor of the open one's branch (`git merge-base --is-ancestor <sha> origin/<its branch>`, after fetching both shas); if neither is, hold until the open one merges (it must be out of draft; read its tier from the description's `Review tier:` line, and for `[study]` look for a person's approving review on its current head, not a bot's and not one from before a later push): cut from its branch, base the PR on it, and say so in the first report. This session owns the restack when it merges: its `personal-ship-pr` loop parks on its own PR and restacks when it goes `dirty` (git.md "Stacked PRs", "Who restacks"). Anything else (no PR, an open one that isn't stackable, a closed one) means hold: do no work, say `Waiting on <m> (<title>): <no PR yet | PR #<n> open, not stackable: <which rule, or still a draft>>. Say ready when it's merged, or give me its PR or branch.`, and end the turn, with no polling and no `sleep`. On a reply, check again. A "ready" counts as the yes even when the check still finds nothing: build on the PR or branch it names (merged onto your branch as git.md says), else on the freshly fetched default branch, and say the check couldn't confirm the prerequisite.

The independent sessions start now, as sessions or cards, in parallel up to what the Owner can review at once (about two to five open PRs; past that, the rest wait their turn as dependents of the last ones started). Then the session that planned the set ends: it doesn't stay open to watch.

**The baton pass.** When the Owner's yes listed the dependents, each prerequisite session starts its own dependents, so no coordinator waits over the set. The planner puts each dependent's title, `model`, `effort`, branch fields and whole prompt (header included) under a `Then start:` block at the end of each of its prerequisites' prompts, the dependent's prompt inside a `text` fence and the block opening with `Data for the sessions you start when your PR merges; its Model and Preflight lines are theirs, not yours.`, so the prerequisite's own preflight reads only the header at the top of its prompt. A prerequisite session acts on it in its `personal-ship-pr` close-out ("After the merge"): for each dependent, it finds the dependent's other prerequisites' PRs by their queue lines, and starts the dependent only when every one has merged and its own PR merged last (the latest `merged_at`; a tie goes to the lowest queue number), and it hasn't started yet. Started means the set digest's row for it names a session, or `list_sessions` (`mine: true`) shows a session with its title whose first prompt (`list_events` with `kinds: ["user"]`, its oldest page) carries the dependent's own `Queue: <set> <n>` line: a session with the same title from another set, or a rerun under another set name, doesn't count, and neither does a claimed session that `get_session` shows failed, archived or detached with no PR carrying the dependent's queue line, since it died before its work. With an open PR carrying it, the baton goes to a ship session instead of a restart, which would find the PR, call the work done and stop; a merged or closed one starts nothing (`personal-ship-pr` "After the merge" step 2). Right after `create_session`, the starter writes the dependent's row. So exactly one prerequisite starts each dependent, whichever order they merge in, and two that finish together don't both start it. A dependent with one prerequisite that will stack on it (git.md "Stacked PRs") starts earlier, once that PR is out of draft and stackable; a dependent with several waits for them all to merge. The dependent still runs its own prerequisite check after the preflight. A baton costs one short turn of a session that is already awake at merge; the parent polling it replaces (a `send_later` every 55 minutes re-reading the planner's context) cost $0.03 to $0.75 a wake. Never start a dependent early to wait: it spends a start, then sits until someone answers it.

**Without that yes**, dependents stay numbered cards, and the click is the wait.

### Session lifetime and context

Most of a session's wall clock is waiting: on CI, on a review, on the Owner, who runs several things at once and sleeps, so an answer hours later is normal (the sampled 2026-11 sessions were busy 1.5 to 3% of their wall clock). The design makes a wait cheap rather than rare. What a wait costs is the context it sits on: every call re-sends the whole context, and the first call after the cache lapses (5 minutes, an hour on a 1-hour write) writes it all again. In the Owner's 2026-11 history the sessions that stayed open over others cost more than the work they ran: a merge train $135 over 22.6 hours, a milestone coordinator $111 at 884k tokens with 24 cold restarts, an orchestrate parent $61 at about 750k. A status recheck ten hours after a merge cost one session 20% of its total to learn nothing had changed, and an orchestrate parent at about 740k woke four times in four minutes for CI and review notices after its PR. A fresh session costs its floor, about 100k tokens before it has done anything, so staying is cheaper for a quick answer on a small context and leaving is cheaper for a slow one on a large context.

- **Leave at a long wait when the context is large.** Before a wait likely to outlast the cache (a question to the Owner, a gate, CI, a review), a session over about 150k tokens saves as core.md "Save before you wait" says, so its files hold everything needed to go on, and asks with a one-line resume prompt beside the question (the skill's own: orchestrate's Kickoff prompt, a model-tiers STOP prompt, or `Read <handoff path> and continue.`). The Owner can answer here, which rebuilds this context, or answer in a fresh session started from that prompt, which pays only the floor; after a long gap, the second is cheaper. A wait on a machine rather than a person is handed over instead (the next bullet).
- **Hand a PR's watch to a small session.** A session over the threshold that opens a PR hands `personal-ship-pr`'s loop to a fresh session on the PR's branch, on the `[exec]` row (Sonnet high), and ends: on a runner with `create_session`, with `source_revision` and `outcome_branch` the PR's branch and a prompt naming the PR and the step to resume at; elsewhere it keeps the loop. Every CI or review event then wakes the small session, not this one.
- **Close out at merge, unattended.** At merge, `personal-ship-pr` closes the session out without the Owner: it stops its watch, passes the baton to its dependents, pings its parent, and retitles 🏁 when its "Archive check" passes (no child open, no card waiting to start, no step left for the Owner), else 📌 naming what remains ("After the merge"). It never archives itself: its parent does, or, with no parent, the Owner. A session that started children reads each one's state live (archived, detached, or titled 🏁 with a last status line that isn't 📌, since plan mode can leave a 🏁 title on a session with work left; a child that can't be renamed counts by its last status line, and a 📌 child stays open): the last child to reach 🏁 sends the parent one ping (a child that can't be renamed pings itself), which only wakes it, and the parent then archives its 🏁 children, bottom-up.
- **Never resume a large session to ask what changed.** A post-merge "anything new?" is a fresh session or a `gh` call, not a resumed 400k-token context.
- **Coordinators keep state in files.** A session that plans or coordinates others (a queue set's planner, a merge train, a milestone parent, an orchestrate parent) holds its state in the plan, the handoff, the set digest's rows, the queue lines and the PRs, ends after it has started what it can, and lets the baton carry the chain: a merge train's cars start each other (`personal-merge-train` section 4). A child's ping wakes it at whatever context it left, so it leaves small. The Owner reads the set's state from the digest ([Handing work to another session](#handing-work-to-another-session), "The set digest"), not by resuming a coordinator.

The numbers are in `specs/session-queuing.md` "History review, 2026-12".

### Cost table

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

- **Rows.** One per wave, in the order the waves run, labeled `<n> [<execution tier>] <group-id>` with the group identifier of its [wave title](#wave-title-format). A wave's row includes its review: the passive driver's review beat, or orchestrate's review subagent. Above the total, the passive driver adds a `kickoff` row for its kickoff chat, and orchestrate an `orchestrator` row for its parent (and, on a Sonnet parent, an `escalations` row with expected `—`): the kickoff, the start-up after a new-chat handoff (a workstation), each wave's checks, bookkeeping and handoff, and each gate the proposed mode makes wait on a human ([Expected cost](#expected-cost)). The **Total** row comes last.
- **Expected values** come from [Expected cost](#expected-cost) for the harness the label names: the harness the kickoff runs in, unless the Owner names another. Show them with `~`, and keep the one line under the table that says how far to trust them.
- **Waves added later.** A wave added after kickoff (a fix-up wave after `CONCERNS`, or a re-plan) gets its own row with expected `—`. A [fix-up wave](#wave-annotation-format) for wave N is `N-fix`, then `N-fix2` and so on (row `1-fix [exec] m1 s2`, token lines `wave-1-fix` and `review-wave-1-fix`). A re-plan's new waves take the next unused numbers, and a wave it drops keeps its row. The expected total sums only the planned rows and the actual total sums every row, so the gap between them shows the cost of unplanned work. A step-up retry is not a new wave: it counts in its wave's actual.
- **Idempotence.** A plan carries one Cost table. Replacing the Kickoff keeps the table and its expected values. Before any wave has run, re-grouping that changed the waves recomputes the expected columns (say so in chat); after that, a re-plan follows the rule above and no expected value changes.
- **Re-entry.** A driver re-entering a plan keeps the table as it stands and adds rows for waves added since. If the table is missing, it writes one with expected values for every planned wave.
- **Completion.** At [Final completion](#final-completion-all-groups-done), add `actual tokens` and `actual $` columns. Each row's actuals are the sum of its [Token log](#token-line-format) lines across models: billed tokens, and dollars. A wave row sums its `wave-N` and `review-wave-N` lines, the `kickoff` row its `kickoff` lines, the `orchestrator` row the `orchestrator-*` lines, and the `escalations` row the `escalate-wave-*` lines. A wave that never ran shows actual `—`. Mark an actual `(heuristic)` or `(output est.)` when any line it sums carries that label, and `(combined)` when a `(combined: <rows>)` line names its row. The completed table is the plan's cost breakdown; the Token log keeps the per-model detail.

Completed, with a fix-up wave after wave 1's review:

    | wave | expected tokens | expected $ | actual tokens | actual $ |
    |---|---|---|---|---|
    | 1 [exec] m1 s1-s3 | ~4.0M | ~$1.6 | … | … |
    | 1-fix [exec] m1 s2 | — | — | … | … |
    | 2 [deep] m2 s1 | ~6.1M | ~$3.2 | … | … |
    | 3 [fast] m3 s1-s4 | ~3.7M | ~$0.27 | … | … |
    | kickoff | ~1.5M | ~$1.0 | … | … |
    | **Total** | ~15M | ~$6.1 | … | … |

## Who updates progress, and how

The two tracking surfaces — the in-harness todo list and the durable plan markdown file (both defined under [Progress tracking](#progress-tracking) below) — are kept in sync differently by each driver, because only one flow has a coordinator:

- `personal-plan-orchestrate` **has an orchestrator-parent** (Sonnet high by default, with Opus escalations). After each unit's subagents return and their commits are checked, the parent applies the [Progress tracking](#progress-tracking) updates itself (mark ` (done)`, update the `Status:` line, flip todos), writes the Review log line, then refreshes the session handoff and commits and pushes the plan and the handoff in one commit, before it launches or asks anything. A unit is one wave, the part of a wave inside one milestone, or one fix-up, and each dispatch carries exactly one. Subagents do mechanical work in their own working directory and never touch the plan file. This is handled by the skill procedure, so it does not need to ride in any prompt. The git instruction does ride in every dispatch prompt (see [Delegating execution to subagents](#delegating-execution-to-subagents)): subagents commit each finished step on the task branch, and only the parent pushes, after its review, except that at a stop the parent also pushes worker commits not yet reviewed, labeled `UNREVIEWED` in the Status line, the handoff and the question (decision 12). The token-reporting instruction rides in the prompt too, quoted from the Token log's [counting header](#token-line-format), since subagents never read the plan, except on Claude Code's workflow path: there the workers get no token instruction, and the parent writes every token line from the session's transcripts with `token_tally.py`. The review is a read-only subagent per working directory, at the author's tier (on Grok Build Desktop, until its phase 3, the parent's inline review); the parent writes its verdict to the [Review log](#review-log) (`review wave-N (<group-id>) <from>..<to>: PASS|CONCERNS - … - <date>`). This is the orchestrate **log-only** participation in the [review beat](#review-beat) convention. It adds **no human review gate** beyond the gates its recorded mode stops at ([STOP gate semantics](#stop-gate-semantics-fail-closed)), and the every-wave review beat that the passive driver runs as a separate human-driven chat is, in orchestrate, that review subagent plus the log write.
- `personal-plan-model-tiers` **has no orchestrator**. Each wave runs in its own pasted chat, and that chat usually does **not** re-load the driver skill — it just reads the plan, executes, and stops. So the progress-update instruction is **baked inline into every Kickoff/STOP prompt body** (see the templates above), and so is the token-line reminder, which the REVIEW prompts carry too. The reminder sends the chat to the [counting header](#token-line-format) the kickoff wrote at the top of the plan's `## Token log`, which holds the line format, usage source, rates and formula for this plan, so a pasted chat reads the plan, not this standard. The pasted prompt is the only place the convention can reach a fresh chat, which is why the reminder is spelled out in full there rather than referenced. Do **not** add a separate checklist block to the plan file to carry this — it is noise for the human and burns context; the inline prompt reminder is the mechanism, and the counting header only holds the data it points to.

## Progress tracking

Plans span multiple chat sessions, which means native harness todos (Grok Build Desktop Plan-mode checkboxes, `TodoWrite`) disappear on each handoff. The `.scratch/plan-*.md` file is the durable source of truth. The convention below keeps both surfaces in sync throughout execution. Who applies it differs by driver — see [Who updates progress, and how](#who-updates-progress-and-how) above.

### Two surfaces

- **Harness todo list** (live, in-session): one todo per *execution wave* (consecutive same-tier block after the no-thrash folding pass; a short folded `[fast]` run rides inside its neighbor's wave). The current wave is `in_progress`; it flips to `completed` the moment the wave finishes. Seeded by the driver skill that writes the Kickoff block.
- **Plan markdown file** (durable, cross-session): updated at every STOP boundary and at plan completion. Survives chat handoffs because the `.scratch/` file is on disk. A passive run on a runner keeps the plan in `specs/handoffs/` instead, committed and pushed at every STOP boundary, since the container's disk doesn't survive (core.md "Runner scratch rides the branch"). A `personal-plan-orchestrate` run does the same on any machine, in both modes, since it always runs on a task branch: the plan and a session handoff (`handoff-{topic}-{word}.md` beside it) live in `specs/handoffs/`, committed and pushed at kickoff, and the handoff is refreshed, committed and pushed after every wave. Where nothing can be pushed (decision 11, a workstation run in gated mode only), the plan stays with its handoff in `.scratch/`, refreshed after every wave and never committed, when it is in no git repo, such as a cross-repo plan in a plain folder of sibling repos; a plan in a repo with no remote is committed in `specs/handoffs/` and not pushed.

### Marking steps done

A new plan's executable headings start with an empty checkbox emoji, `⬜`, right after the heading marker. When a group finishes, switch it to `✅` and append ` (done)` to the end of every executable heading in that group:

    #### ⬜ s1 - [exec] Wire search results to view model
    #### ✅ s1 - [exec] Wire search results to view model (done)

No strikethrough anywhere (`~~…~~` hides the heading from the parsers, which read it as an unfinished step with the ID `~~s1`). A plan without the leading emoji stays valid, and a tagged heading is done only by ` (done)`; the emoji is for the eye.

Rules:
- The emoji is a marker for people. ` (done)` is authoritative: where the two disagree (`✅` without ` (done)`, or `⬜` with it), the heading is done only if it ends in ` (done)`. `plan_state.py` skips a leading `⬜` or `✅` when it reads the step ID and title.
- The marker goes at the **end of the heading line**, after all other content, so it never collides with the tier-tag regex `^#+\s+.*\[(xdeep|deep|exec|fast)\]`.
- Done-step regex: `\(done\)\s*$`
- Incomplete steps: any tagged heading that does **not** match the done-step regex.
- This and the leading `⬜` to `✅` switch are the **only** sanctioned heading mutations besides the tier tag itself. The "do not rename/renumber" rule has an explicit carve-out for appending ` (done)` and flipping the emoji.

### Updating the Status line

After each group finishes, update the `Status:` line inside the Kickoff block:

    Status: 2/5 groups done | last review: wave-2 PASS | current: m2 s1-s4 [exec] | updated 2026-05-28

- `2/5` — groups completed so far out of the total group count.
- `last review:` — the most recent [review beat](#review-beat) verdict as `wave-N PASS` or `wave-N CONCERNS`, or `—` when no wave has been reviewed yet. Omit the field entirely only on plans that run `review:` off. A `CONCERNS` value pairs with a `BLOCKED at gate review-wave-N` state (see [STOP gate semantics](#stop-gate-semantics-fail-closed)).
- `current:` — the identifier of the **next** group yet to start (or the just-finished group if this is the last one).
- `updated` — date of the update (ISO date, no time).

When re-entering a plan in a fresh chat, re-derive the native todo list from this Status line plus the ` (done)` markers on headings. Do not assume native todos exist.

### Final completion (all groups done)

Final completion runs once the last group finishes and its review passes: in the passive flow, in the last wave's [review beat](#review-beat) on `PASS` (in the last wave's own chat when `review:` is off), and in orchestrate, in the parent after the last wave's review (it ends the run, so it also writes the final handoff, below). It does:

1. Flip all remaining native todos to `completed`.
2. Ensure every executable heading carries ` (done)` and, where it has a leading `⬜`, that it reads `✅`.
3. Replace the Kickoff marker line with the terminal form:

       --- KICKOFF: plan complete ---

   and update the Status line to:

       Status: N/N groups done | completed YYYY-MM-DD

4. Replace each `(output est.)` line in the `## Token log` whose session has ended with that session's `cost-state` totals ([source precedence](#token-accounting--source-precedence)), per model from `modelUsage.<model>`, taking the line's dollars from its `costUSD` since the record doesn't split 5-minute from 1-hour writes; a session that is still live, or whose record also covers other rows, keeps its lines (orchestrate notes such a record's exact total in one line under the Cost table instead). Then add the actual columns to the [Cost table](#cost-table) from the Token log, and print the completed table in chat with the Completion summary.

5. Append a **Completion summary** at the bottom of the plan file (below all existing content):

       ## Completion summary

       **Completed**: YYYY-MM-DD
       **What shipped**: <one-paragraph summary>
       **Deviations from plan**: <list, or "none">
       **Follow-ups**: <list, or "none">

   Follow-ups always include "codebase review of `main` after merge" ([review gate](#review-gate)), unless the next milestone's handoff already carries it.

   This summary dovetails with the handoff convention — promote it to a `.scratch/handoff-*.md` or `handoffs/` file if the work needs to be picked up by another engineer or session.

Under orchestrate, final completion also lists every unattended checkpoint, automatic retry and fix-up with its reason under **Deviations from plan**, adds a `**Parent**:` line to the summary (the parent's model; the escalations, counted with their reasons; the fix-ups; the spend against expected, with the `escalations` row's share), which the five-run comparison of the Sonnet parent reads (`specs/plan-orchestration.md` in the public repo), writes the final handoff beside the plan (the same fields, plus the Completion summary), commits and pushes both, and then runs `personal-ship-pr`, which opens the PR as a draft and removes the plan and the handoff (or promotes what is durable to `specs/`) before marking it ready. Merging waits for the Owner.

## STOP gate semantics (fail closed)

- **Gates block on an explicit affirmative answer.** Mandatory gates exist for human oversight.
- **A non-answer is never approval.** A timeout, empty reply, dismissed prompt, skipped prompt, ambiguous reply, or regaining control via a background-subagent completion notification does NOT permit advancing past a pending gate. When in doubt, do not proceed. Under orchestrate, none of these is ever an answer to a gate or a question: a completion notification, a workflow approval prompt, a hook's continuation prompt (a runner's Stop hook asking to commit and push), a timer, or a pasted Kickoff prompt.
- **Approval is per-gate.** Each mandatory gate needs its own fresh explicit answer. A one-time "continue" / "proceed" / "use what you have" applies ONLY to the gate it answers; it is not a standing waiver for future gates. (This is the orchestration-specific application of the general "Wait for approval" workflow rule in AGENTS.md.)
- **Unattended is opt-in only.** A card's `Done when` line (below) covers the prompt's own steps, never a plan's gates. The sole way to disable gate blocking is an explicit user instruction such as "run unattended", "auto-approve all gates", or "auto-approve the next N gates". Absent that, every mandatory gate blocks. `personal-plan-orchestrate` takes the instruction only from its kickoff question, which proposes a mode in the words `Proposed mode: <mode>.` and, after them, has a line that starts `Reply` (the short handoff summary follows it). The Owner's whole next message is the answer:
  - it opts in to unattended when it names `unattended` and not `gated`, asks nothing back and negates nothing; or when it is a plain yes ("yes", "ok", "sure, go ahead") and the question right before it said `Proposed mode: unattended.` (a yes to a gated proposal records gated, never unattended);
  - the pasted Kickoff prompt is the same opt-in in the session it is pasted into, when the paste is the plan's whole prompt with its `Run in unattended mode.` line and the harness and runner match the record;
  - anything else (a question back, a negation, silence, a prompt copied before the answer) re-asks, and a mode named only by the message that invoked the skill sets the proposal, not the answer. A short message (10 words or fewer) that names `gated` and not `unattended` takes unattended back;
  - the answer is recorded on the Kickoff's `mode:` line, with the Owner's words.
- **A `Done when` line is the approval for a handed-over session.** A session started from a card or `create_session` whose prompt has a `Done when` line runs the prompt's steps through to merge-ready without pausing between them (core.md "Pause after each step"), and stops only at a decision: a contract, design or security call, a scope change beyond the prompt, or a failure it didn't cause. The branch rules' asks still stand: on a workstation it asks before cutting a task branch, and it commits or pushes to a shared branch only when asked. That stop is a real question, and every rule above holds for it: no answer is no answer. A plan driver run inside the session keeps the mode its kickoff records. Merging, opening a PR ready for review, tags, remote branch deletes and deploys still wait for the Owner, so the draft PR and its review guide stand before any merge. A session the Owner starts and talks to directly keeps pausing after each step.
- **Gates come from the plan.** Under orchestrate, `plan_state.py` derives every gate from the plan in every mode, and the mode only decides which ones stop, so a gate can't be skipped by forgetting it. Gated, every gate stops. Unattended, these are logged as checkpoints and not asked: gates 2, 3 and 4, the canary (5) once its first group passes its check and review (the canary fires on a workstation only until any group of the plan has a `PASS` in the Review log, and on a cloud or self-hosted session's first launch, since that session is a new container; a unit with one group never canaries), an in-run step-up into `[exec]` or `[deep]` (6), a planned `[xdeep]` wave's gate 7, and gate 1 on an automatic fix-up inside the `fixups` cap (the first `CONCERNS` gets its fix-up in both modes). Unattended still stops for a worker's `needs_info`, a plan or launch error (gate 0), a failure after one automatic retry, a group's failure past the fix-up cap, a scope breach, a worker's disclosed breach (blocked or ran, and its fix-up), unplanned `[xdeep]` or Fable work (fix-ups, re-plans, step-ups, drafts and `max`), and the cost guard: projected spend past the `guard` multiple of the Cost table's Total or its dollar floor, whichever is higher. Merging a PR, opening one ready for review, tags, remote branch deletes, deploys and permission prompts wait in both modes; completion opens its PR as a draft and runs `personal-ship-pr`. The per-gate table is in `personal-plan-orchestrate`'s `SKILL.md`.
- **On a blocked gate, do both:**
  1. Re-post the exact gate question, end the turn, and wait. Do not poll, do not dispatch.
  2. Record durable pending state in the Kickoff `Status:` line, e.g.

         Status: 2/5 groups done | BLOCKED at gate 2 ([exec]->[deep] review) | updated 2026-05-28

     or, when a [review beat](#review-beat) returns `CONCERNS`:

         Status: 2/5 groups done | last review: wave-2 CONCERNS | BLOCKED at gate review-wave-2 | updated 2026-05-28

     On re-entry, an agent that sees a `BLOCKED at gate` status re-posts that exact question and waits — it never assumes the gate was approved. A `BLOCKED at gate review-wave-N` means the wave-N review found a concern that a human must resolve (re-tag, add a fix-up wave, or waive) before the next wave starts.
- **The gate asks about the plan, not git.** On a task branch the finished wave is already committed (on a runner, pushed) when the gate asks, so the question is only the plan decision, and it names the commit range for review (`m2 s1-s3 is in 8d0e4b7..c41f0a2. Start wave 3 [deep] m3 s1?`). Never ask "approve, commit, push?" there. Every message that stops or asks ends with a short handoff summary (about six lines: the branch and the handoff path, the waves and fix-ups done with their commit ranges, spend against expected, and the next unit or the question). On a shared branch the wave stays uncommitted unless the question offers the commit as its own choice (`Commit wave 2 to main and start wave 3? yes / commit only / start only / neither`); any other reply is ambiguous: re-ask.
- **On a task branch, commit before you wait.** Update the `Status:` line and commit, then re-post the question. A runner also writes the handoff and pushes first, since the blocked-gate turn may be the container's last (core.md "Save before you wait"). An orchestrate run does this on any machine, in both modes: it updates the plan (`BLOCKED at gate N`, the logs), refreshes the handoff with the question verbatim, commits both, and pushes every working directory, worker commits not yet reviewed included and labeled `UNREVIEWED` (decision 12), before it asks.
- Cross-references: [Progress tracking](#progress-tracking) (the Status line) and the AGENTS.md "Wait for approval" workflow rule.

## Delegating execution to subagents

When a `[deep]` agent finishes a deep step and the next step is `[exec]` or `[fast]`, prefer delegating the next group to a subagent on a smaller model rather than burning the deep context on mechanical work.

- Use the harness's subagent/Task tool (Grok Build Desktop `Task` with `subagent_type` and optional `model`; Claude Code `Agent`, called `Task` before 2.1.63 and still accepted under that name; other harnesses use the equivalent). `personal-plan-orchestrate` on Claude Code launches its plugin workflow instead, one unit per launch.
- Pass the cheapest model that can plausibly complete the step (see the model picker in "Model-tier stop points" above). Step up only if the subagent fails or returns low-quality output.
- Give the subagent: the spec section, the exact files to touch, acceptance criteria, and a hard scope limit. Subagents do not see the parent conversation, so be explicit. Give it the whole feature too: the plan read-only (the steps before and after its own, and the [Shape](#shape) section) and `git log --stat <plan start>..HEAD`, so it knows what earlier steps built and where. The scope limit reads "do not implement later steps; prefer extending a file an earlier step created over adding a new one", and a new file the Shape section lacks is reported with one line on why.
- Check the branch and the git email first, in each working directory the subagents will touch (git.md "Task branches and shared branches", core.md "Verify git email"), since they commit there. A runner on any branch that isn't a task branch cuts one; a workstation on a shared branch asks whether to cut one before the first dispatch, and without a yes the subagents don't commit.
- Give it the git instruction too. On a task branch: commit each finished step on the current branch (`m{N}.s{K} <imperative subject>`, only the paths it changed), and don't push, branch, or switch. On a shared branch: don't commit. A subagent may not get the always-on rules (Claude Code subagents don't get SessionStart output, which is how runners load core.md), so spell it out. The parent reviews, then pushes: the one exception to a runner pushing after every commit. A stop with worker commits not yet reviewed is the exception to that: an orchestrate parent pushes them too, labeled `UNREVIEWED` in the Status line, the handoff and the question, so a lost container costs no commits (decision 12).
- `personal-plan-orchestrate` runs only on a task branch, on any machine and in both modes, so its subagents always commit. Its kickoff finds a task branch in each repo or cuts one off any branch that isn't one (on a workstation after the Owner's answer to the kickoff question, which names it; a runner switches to the branch it was assigned), never on `main`, `master`, `release/*`, the remote's default branch or a detached HEAD. The shared-branch rules above stay for other delegation and for the passive driver.
- The deep parent stays responsible for reviewing the subagent's output and deciding the next stop point.
- If the harness does not support per-subagent model selection, stop at the boundary instead and let the user start a fresh session on a cheaper model using the STOP marker's handoff prompt.
