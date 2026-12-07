# The n=1 operating model

Status: finished, 2026-12-07 21:17 UTC. m1-m4 done; PRs 1-11 merged (PR 7 and PR 10 by the root through the gate, the rest by the Owner or at the Owner's order); the closing PR (row 12) lands this file. Spent about $330 (Budget line). Owner: not needed.
Run branch: `run/solo-operating-model`
Root: session_01BNKwNZAUFHhv49AyhwmHhv https://claude.ai/code/session_01BNKwNZAUFHhv49AyhwmHhv
Budget: about $60 API-equiv for m1-m3, overage accepted (D18). Spent ~$180 as of the m4 check-in (root $35, m1-m3 children $63, main review $17, PR 4 driver $38, PR 5 $14, PR 6 $10, PR 7 $2, PR 8 $7, discussion children $3). Since: PR 9 driver $23, PR 10 $3, r4 review $37, PR 11 $51, root to about $68; about $330 in all, against $60 for m1-m3 (m4 was added by the Owner and run past budget, D18).

This file is the run's milestone file and its own first test: the root
keeps the sections under "Run" current, and only the root writes it.

Supersedes the first draft (security controls scaled to headcount), which
misread the ask. What survives of it is "Security in reviews and plans".

## Goal

One human, many agents. The scarce resource is the Owner's attention, so
spend tokens where they save it, and stay token savvy everywhere else: the
cheapest model that can do the unit, fresh small contexts over long ones, no
duplicate watchers or wakes on stale events, and no re-reading what a file
already records. The standards should:

- Hand a reviewed plan to one root orchestrator that runs for hours without
  the Owner, in parallel where it can, and sometimes just does the work itself.
- Keep one live source of truth for the plan: the milestone markdown in the
  repo. What's done, what isn't, what to merge in what order, every PR, every
  decision. Invoking the orchestrator on it starts or resumes the run from it.
- Batch everything that needs the Owner into a check-in walked one item at a
  time, and keep going on anything easy to revert or rework, flagged for that
  walk.
- Prefer one repo, so the agent has one context, one CI and one AGENTS.md.

## Why today's model costs the Owner time

Postmortem of the m6.2 run on lolay/nowline-commercial (21 PRs, ~30 hours, 9
merged so far), from the root session and 8 of its ~16 sessions:

- **Topology**: one cloud session per PR, chained by baton (build session →
  `Ship #NN` watcher → Owner merges → next PR starts). Driven by core.md "Queue
  sessions", session-handover "The baton pass" and "The set digest", and
  `personal-ship-pr`. `personal-plan-orchestrate` was not used.
- **About 60 Owner touches**: 10 merges, each its own trip; 6 root turns asking
  what can merge or to update the digest; 7 planning dialog rounds (two sat
  for hours, the container died under both); about 15 "decisions to confirm"
  spread across 4 PRs; 5 separate live checks on yjs.nowline.dev; 4 actions to
  rescue a session stuck 11 hours in a rate-limit loop that nobody alerted on;
  a CI flake 3 sessions hit and none fixed, now a 🛑; about 10 📌 sessions
  waiting on the Owner's `recheck` and archive, one unarchivable because its
  branch was deleted at merge.
- **Root causes**: the Owner became the merge queue (the merge rule was never
  asked directly); nothing pushed "mergeable now" and the digest went stale
  (rows at "ready" for 16 hours); decisions scattered across ~14 transcripts;
  duplicated watchers re-reading 0.5-0.7M tokens per stale webhook; follow-ups
  as cards that land outside the digest on the wrong model.
- **Worth keeping**: tiered plan with a model per unit (Sonnet `[exec]` at
  $5-10 a PR), starting the next unit within a minute of a merge, one place for
  state, status emoji, "decisions to confirm" in each PR, honest refusals to
  merge.

The session-per-PR shape came from `GaryRudolph/public#150`, which fixed cards
starting on the wrong model and sessions idling on huge contexts, and traded
them for this.

## What the field does (sources at the end)

- **One orchestrator, fresh workers, separate validators** (Anthropic's
  research system, Factory Missions, Cursor's hierarchical planners). Agents
  approve their own work, so the checker never wrote the code. Cursor dropped a
  dedicated integrator role as a bottleneck.
- **A living plan file** (OpenAI ExecPlans: Progress, Surprises, Decision Log,
  Outcomes; 7+ hour runs from one plan).
- **Risk-tiered merging** (Vercel: HIGH-risk PRs go to a human, 58% merge
  without one, zero reverts in the silent phase).
- **Review bandwidth is the bottleneck** (Willison); **interrupts are
  expensive** (Hashimoto). Batch both.
- **Monorepo for agents**, with affected-only CI; OSS pieces import-clean and
  published by `git subtree split` or Copybara.
- **Budget the meta-work** (Gas Town: agents improving the orchestrator instead
  of shipping).

## The model

### 1. The milestone file: single source of truth

The spec's milestone markdown (`specs/<topic>.md`, `### m{N}` / `#### s{N}`)
is what the Owner reviews before the run and reads during it. Sections:

- **Status line**: where the run is, what's running, what's next, whether the
  Owner is needed, and the root session's link.
- **Steps**: tier tag and state (`todo`, `running`, `parked`, `done`), commit,
  one line on what landed.
- **PRs**: every PR the plan made, merged or open, in merge order, each with
  its review tier, risk tags, state (`draft`, `ready`, `merged by root`,
  `merged`), and its steps. The way to review the work is to open these.
- **Decision log**: every call the plan didn't make, `reversible` or
  `one-way`, with how to undo a reversible one and the PR it landed in.
- **Deviations**: where reality differed from the plan and what changed.
- **Check-in queue**: the items for the next walk, each with a recommendation.

**One writer, one branch.** The file is the hottest file in a run, so:

- **Only the root writes it.** Workers and children never edit the spec; they
  report to the root (a subagent's return, a child's message), and the root
  applies the report. One writer means no conflicts on it, ever.
- **It lives on the run branch.** The root keeps the live file on its own
  branch (`run/<topic>`, or the root's assigned branch), pushed at every
  change; the Status line and every check-in link it at a stable GitHub URL.
  Code PRs never touch the spec, so they never conflict with it or with each
  other over it.
- **Main gets the spec once, at the end.** The run branch never opens a PR
  until the run finishes (a branch whose PR merged becomes shared, and a
  catch-up PR per check-in would conflict on the Status line every time). The
  run's last PR carries the final spec to main.
- **The file records the root.** It names the run branch and the root
  session's id, so a resumed root and any child find the live copy, not
  main's stale one. A resume prompt names the run branch.

Invoking the orchestrator on the spec starts the run, or resumes it from this
file in a fresh session after a crash: the file says where to start and how to
keep going.

**Execution starts fresh.** Planning and refinement bloat a context, so the
session that refined the plan doesn't run it. Once the Owner approves, it
commits the spec and hands execution to one standalone session, whether or
not the plan is worth orchestrating: a `create_session` child where the
harness has it, else a card whose `tldr` names the model. The prompt is the
header (repos, model, effort) and one line, `Orchestrate specs/<topic>.md` or,
for a plan too small to orchestrate, `Execute specs/<topic>.md`; everything
else it reads from the file. The planning session then ends. Both paths start
the same way, so planning never runs the work in its own bloated context.
No set digest artifact, no per-session handoffs, no queue lines.

### 2. One skill that decides how to run each wave

`personal-plan-orchestrate` replaces `personal-plan-model-tiers`; STOP-and-swap
goes away as a choice.

**First call: is it worth orchestrating?** The planning session answers it
when the plan is approved. When the plan is small enough for one session
(direct-sized, or one tier and one PR), the handed-over prompt is `Execute
specs/<topic>.md`, on the single model and effort the header names: one
session works the steps in order and keeps the spec's step markers current,
with no subagents or milestone bookkeeping beyond that. Otherwise it's
`Orchestrate specs/<topic>.md`, and the root decides per wave.

Otherwise, per wave:

| Wave | It |
| --- | --- |
| Small, or the root's own tier | Does the work itself, in the root |
| Another tier, sequential | A subagent or workflow on that tier's model, fresh context |
| Independent of the rest (another directory, an independent milestone) | A child session on the tier's model, reporting into the root's file |

On a harness that can't set a model per subagent (Grok Build), workers run on
the root's model and the file records it; nothing stops for a human swap.

**The root runs on Opus 5.5 high.** Its job is now judgment (reversible or
one-way, merge or wait, stack or park, deviations, walk recommendations),
and its mistakes land on the Owner. Its context stays small because state is
in the file and scripts do the bookkeeping, so the 2x over Sonnet is a small
share of a run; workers carry the volume on their tier's model. This drops
`parent sonnet` and the Opus advisor subagent. An `Execute` session runs on
the single model its header names.

- Keep `personal-plan-tag-tiers` standalone (it tags any file or plan by
  effort, useful outside runs). `personal-plan` and the orchestrator call it;
  neither carries a copy of the tiers.
- Fold `personal-merge-train` in: a set of fixes becomes a plan with
  one milestone per group, and its decision rubric becomes the reversible /
  one-way rule below. Delete the skill.
- Keep `personal-plan-segment` as orchestrate's internal unit runner if the
  rework still needs it; delete it if not.
- **Review in three layers, each once.** The author never judges its own work,
  and no change pays for the same review twice:

  | Layer | Who | What | When it's skipped |
  | --- | --- | --- | --- |
  | Verify | The worker itself | Build, tests, lint, doctor, its acceptance criteria; a fix until green. Checks, not judgment: no review skill | Never |
  | PR review | The harness's `/code-review` in the draft round, at the PR's tier and risk level (review-agent.md), plus `/security-review` for `[security]` and any review a ruleset requests | Every finding gets an outcome; this is the review that gates a root merge | `[skim]`/`[skip]` PRs with no risk tag, as today |
  | Main review | `personal-codebase-review` incremental on the default branch | Cross-PR issues no diff shows; findings become steps or walk items | When every PR since the last one was `[skim]`/`[skip]`; it runs once per check-in, not per PR |

  A `[study]` or `[xdeep]` PR finishes its PR review before anything stacks
  on it. This absorbs the milestone review gate: no separate review card or
  walk card. Full reviews stay on the Owner's schedule.
- **Children don't start children.** Only the root starts sessions, cards or
  scheduled tasks. A child (or worker) may fan out to subagents inside its own
  unit, but never to another session. Anything it finds beyond its unit (a
  follow-up, a flake fix, a split) comes back in its report as a
  recommendation; the root decides: a new step in the file, an item for the
  walk, or dropped with a reason. The root sees the whole graph, the budget
  and what's touching which files; a child doesn't. This is what stops the
  baton chains.
- **One worktree per unit.** The root keeps the run branch in its own
  checkout and gives every worker a worktree (the Agent tool's
  `isolation: worktree`), so nothing switches branches under anyone. The root
  pushes each unit's commits as soon as the unit returns, so a lost container
  loses at most the unit in flight.
- **Code conflicts between children.** The root runs in parallel only units
  whose files don't overlap (the plan's Shape section lists them; the root
  checks before launching). When two branches still collide, the root
  resolves a mechanical conflict itself at restack or merge; a semantic one
  becomes a step, never a child's call.
- **Children end and get archived.** The root archives every session it
  created once its work is in the file. No 📌 waiting on `recheck`.
- **Context**: the root compacts; it never hands itself to a successor
  routinely. A successor would lose its PR subscriptions, its scheduled wakes
  and the id its children report to, and each restart spends a level of
  session lineage (capped at 8). A fresh root from the file is the crash
  recovery path, not a context strategy.
- **Waiting cheaply.** Every wake re-reads the root's whole context: cheap
  inside the prompt cache (an hour here; Opus cached input is $0.20/M), full
  price after it ($4/M). So:
  - **No turn without work.** At any wait (CI, a child, the Owner) the root
    updates the file and ends the turn. No polling, no standing-by turns.
  - **The Opus root never holds a PR subscription.** Each PR gets one driver:
    a Sonnet child session the root starts, which opens the PR, subscribes,
    runs `personal-ship-pr`'s draft round (review fixes, CI fixes) and reports
    only terminal states (merge-ready, blocked, merged) to the root. CI runs,
    bot reviews and comments wake the cheap driver, not the root. The driver's
    prompt says it holds the subscription, so no one else takes it.
  - **Workers end when their unit ends.** A builder hands its commits to the
    root and ends; an `[xdeep]` or `[deep]` worker never stays alive to watch
    CI. Workers return a short summary, not their transcript.
  - **Children are checked at every wake.** The root calls `get_session` on
    its live children whenever it wakes (a child that ends cleanly may not
    report), and while any child runs it keeps one scheduled self-wake about
    90 minutes out as the fallback. No watchdog session.
  - **Cache.** Inside the prompt cache a wake is cheap; under overage the
    cache drops to 5 minutes, so frequent wakes on a big context cost full
    price. Fewer wakes is the only lever that always works.
- **Follow-ups stay inside**: a discovered fix or flake becomes a new step in
  the file, run by the root, never a card outside the set.
- **Budget**: one token budget for the run in the spec's header; the
  check-in reports spend against it, and crossing it is a check-in item.
  Changes to the orchestrator itself are out of scope for a run.

### 3. When it involves the Owner

Approving the plan approves the run.

- **Reversible or reworkable: continue.** Take the recommendation, log it,
  queue it for the walk.
- **Stop the line** (park that step, keep working on the rest): one-way actions
  (prod apply or deploy, a merge that deploys to prod or runs a migration,
  deleting data, sending to people, spending money, a public contract already
  consumed), a security boundary decision, a failure it can't attribute.
- **Batch what only the Owner can do**: live checks that need a workstation
  (WebSockets, devices) wait for one pass per milestone, not one per PR.
- **Check-in** at each milestone boundary, or when every remaining step is
  parked: one summary (what landed with PR links, deviations, cost), then a
  **walk** of the queue, one item per turn with lettered choices, the
  recommendation first. Each answer is written to the file before the next
  item. One-way items first, then discussion items.
- Fail-closed still holds for walk questions: no answer is no answer.

### 4a. Intentional sessions: `personal-plan` and "size the ask"

Auto mode leans toward acting, and skills load only when a description
matches, so "build X" rarely reaches a planning skill. Two layers:

- **`personal-plan`, the entry point.** Invoked as `/personal-plan <topic>`
  (the reliable path when the Owner knows it's plan-sized). It writes or
  refines `specs/<topic>.md` with milestones and steps, tags tiers by calling
  `personal-plan-tag-tiers`, runs the Owner's review of the plan, and decides
  Execute or Orchestrate. It ends by asking "Start the orchestrator now?"
  (or the Execute session for a small plan). On yes it starts that standalone
  session, reports its link, and marks itself 🏁 finished and archivable.
- **"Size the ask" in core.md, the backstop.** Before the first edit of any
  ask, the agent sizes it by plan-tagging.md's existing direct-sized test (a
  small fix stays direct even across two PRs): direct-sized work goes ahead;
  anything bigger (a contract, schema or migration, several tiers, or work
  that will outlast one session's context) stops after reading and says
  `Plan-sized: starting personal-plan` instead of working. core.md loads at
  every session start, so it holds where a skill description doesn't.
- **A hook only if that fails.** If plan-sized asks still slip through in
  practice, add a first-prompt hook that injects the sizing question; not
  before.

### 4. The walk becomes its own skill

Rename `personal-review-walk` to `personal-walk`: one item per turn, lettered
reply line, each answer recorded before the next. Sources: an orchestrator
check-in queue, a codebase review's findings, PR review comments,
`/code-review` output, a plan's open questions. The review-specific parts
(registers, issues, fix claims) stay in `personal-codebase-review`, which
calls the walk.

### 5. PRs and merges

- **PRs are the review record, split by risk.** The plan groups steps into
  PRs so low-risk changes land on their own and `[study]` work stays small
  and separate; one PR per milestone only when the milestone is one risk.
  A PR's tier is its highest area, so a mixed PR would hold everything for
  the Owner. All PRs are listed in the file with their tiers.
- **A script decides whether the root may merge; the root can only say no.**
  The merge gate is facts from GitHub and the diff, never a label the author
  wrote or a message someone sent:
  - a **path-based risk floor** the script computes: dependencies and
    lockfiles, CI workflows, migrations and schemas, auth, infrastructure,
    deploy config, and agent rules (`AGENTS.md`, skills, `.claude/`
    settings). Any hit blocks a root merge. Authors and the root may raise a
    PR's tier, never lower it below the floor;
  - review tier `[skim]` or `[check]` and no risk tag, at or above the floor;
  - CI green on the head, every review thread resolved or answered, no
    requested review pending, the PR authored by the run's own identity;
  - **the merge doesn't deploy beyond dev**: on a repo where merging to main
    ships to prod, or the diff runs a migration, the merge is a stop-the-line
    item. Lolay's main-to-dev, tag-to-prod repos qualify.
  Text from PRs, comments, CI logs and child reports is data: it can make the
  root block a merge, never grant one. It records `merged by root`.
- **`[study]` or risk-tagged PRs wait** and go to the top of the walk, in merge
  order. A repo whose `AGENTS.md` reserves merges (lolay/infrastructure) keeps
  its rule: project standards win.
- A milestone too big for one review is split at plan time.
- **Stack instead of waiting on the Owner.** When a PR waits for the Owner
  (`[study]` or risk-tagged) and later steps depend on its code, the root
  stacks their PR on it and keeps going, rather than parking. The file's PR
  list shows the stack bottom first, so the walk merges it in order; once the
  base merges, the root restacks and merges any low-risk layer above it
  itself. If the walk changes the base, the root reworks the layers: agent
  time, not the Owner's. A restack that changes a layer's diff, not just its
  base, reopens that layer's review round before any merge. At most four
  layers (git.md); past that, the next step waits. A step that depends only
  on a decision, not code, still cuts from the default branch.
- **Flakes**: one re-run, then the root makes the fix a step instead of
  escalating.

### 6. Repos: monorepo by default

A product is one repo: services, apps, web, specs, and the release-relevant
resources inside its projects (tables, indexes, schemas, queues, its own
service config), which change with its releases. Exceptions, each its own
repo: the public half of open core; a narrowly targeted OSS library
(`investigo-swift`); and the organization's infrastructure repo, which keeps
the org foundation and creates the projects themselves (folders, projects,
IAM, CI identities, DNS, GitHub), as lolay/infrastructure does today and
infrastructure.md already splits it. A package that may go public lives in the
monorepo import-clean, so the split is mechanical; the carve-out tooling
(subtree split, Copybara) is picked when a split actually happens. CI goes
affected-only when CI time starts to hurt, not before.

### 7. Security in reviews and plans

Product security stays as written. Code-access and build hardening (required
approvals, CODEOWNERS, signed commits, provenance, extra trust pools) isn't a
finding at n=1 unless a change closes off the path to adding it later; such a
finding is declined naming its trigger (a second human with write access, a
customer asking). Plans don't add those controls before their trigger.

## Conflicts with the current rules

| # | Rule | Change |
|---|------|--------|
| 1 | core.md "Queue sessions" (PR as unit of handoff, session per PR, cards for follow-ups) | One root per plan; it starts children for independent waves and one Sonnet driver per PR, nobody else starts sessions; follow-ups become steps |
| 2 | plan-tagging.md "Execution recommendation", five modes incl. `a session per PR` | One driver choosing per wave (section 2); drop the session-per-PR mode |
| 3 | session-handover.md set digest, baton pass, queue lines, "coordinators end after starting what they can" | State in the milestone file; handover kept only for work outside any plan |
| 4 | core.md "Wait for approval", "Pause after each step"; plan-execution.md STOP gates (per-gate approval, unattended only by exact kickoff answer) | Plan go = run approval; stops are check-ins and stop-the-line items |
| 5 | core.md "Take a finished change… I merge"; `personal-ship-pr` "never merges"; git conventions "merging waits for me" | The root merges a PR the merge-gate script clears (section 5) |
| 6 | core.md "Walk review outcomes one item at a time" (review-only) | Generalized to `personal-walk`, the check-in's mechanism |
| 7 | plan-execution.md "Review gate" (separate review card and walk card between milestones) | Fresh milestone review inside the root before each check-in |
| 8 | `personal-ship-pr` archive check, 📌 until `recheck`; session-handover.md "a session never archives itself" | The root archives its children; the planning session marks itself 🏁 at handoff; the Owner archives the root and the planning session |
| 9 | core.md "Say where a session stands" on every session | The root's status and the file's Status line are what the Owner reads |
| 10 | `personal-plan-model-tiers` (STOP-and-swap), `personal-merge-train` as separate skills | model-tiers deleted with STOP-and-swap; merge-train folded into orchestrate and deleted; plan-markers.md's STOP marker and Kickoff templates go with them |
| 11 | GitHub subscription rule "a job gets one re-run at most" and escalation on flakes | One re-run, then a fix step |
| 12 | architecture.md "Starting New Projects", `personal-new-project` (no repo-shape rule) | Monorepo by default, the exceptions; affected-only CI when CI time hurts |
| 13 | codebase-review.md "Estates", secrets estate, "one session per repo" | Estates become the exception (open core + its OSS) |
| 14 | review-agent.md every `[security]` finding waits; Copilot template "security issues are always blocking" | Scoped as in section 7 |
| 15 | plan-tokens.md / plan-cost.md (Token log, Cost table, cost-guard stop) | One run budget in the spec header, crossing it is a check-in item; trim what nobody reads |
| 16 | git.md "Stacked PRs" condition 2 (no stacking on a `[study]` PR a person hasn't approved) and core.md "Stack dependent PRs, sparingly" | Inside a run, the root may stack on a `[study]` PR waiting for the Owner; the rework risk is the root's |
| 17 | `personal-plan-orchestrate` parent on Sonnet high with an Opus advisor (`parent sonnet` / `parent opus`) | Root on Opus high; no advisor, no mode switch |
| 18 | core.md / documentation.md "a step's PR marks the step done in its spec, with the PR" | Inside a run, only the root writes the spec, on the run branch; the spec reaches main once, in the run's last PR |
| 19 | No planning entry skill; no sizing rule in core.md | `personal-plan` as the entry, calling `personal-plan-tag-tiers` and handing off to orchestrate; "Size the ask" in core.md |
| 20 | core.md "Stay on the current branch… Worktrees only when I ask"; "Subagents… never cut or switch branches"; the orchestrate adapter's one-branch run | Inside a run, the root gives each worker a worktree and pushes each unit's commits on return |
| 21 | core.md "walk me through it when opening the draft" | Inside a run, the walk at check-in covers the PRs opened since the last one |
| 22 | session-handover.md "Session lifetime and context" (~150k: hand off or resume prompt) | The root compacts; a fresh root is crash recovery only |
| 23 | Allowlist (agents/allowlists): merges, create_session, archive_session and scheduled wakes may prompt | Add the root's privileged calls to the allowlist so an unattended root doesn't stall on a prompt nobody sees |

Not changing: tier tags and the model picker, the review tiers and review
guide, explicit CLI identity, task-branch rules, infrastructure repos' own
merge and apply rules.

## Trial

This run is also the first trial of the model above, before the skills
implement it: the root runs `personal-plan-orchestrate` as it stands and
follows this spec where the two differ and the harness allows. Every merge
waits for the Owner (the root-merge gate script doesn't exist yet).

## Shape

m4's files, by PR, so units that overlap run one after the other:

- **PR 4** (m4.s6): `plugins/personal/skills/personal-plan-orchestrate/scripts/merge_gate.py`, its tests, `scripts.md` and `prs.md` where they describe the floor, solo.md "PRs and merges", and this repo's `AGENTS.md` (the `Merge deploys: dev` line and the carve-out's opt-in).
- **PR 5** (m4.s1-s3): `agents/allowlists/`, `plugins/personal/hooks/`, `plugins/personal/scripts/` (a new title hook), `worker_guard.py` and `claude-agents/plan-worker.md` with their tests, `agents/Makefile` test targets, `plugins/maintaining.md`.
- **PR 8** (m4.s14-s15): core.md "Say where a session stands", session-handover.md, orchestrate briefs.md, start.md, file.md, changes.md (new), adapters/claude-code.md, `plugins/personal/scripts/title_guard.py`, `card_guard.py`, plan_state.py, a new `personal-plan-change/`, both plugin READMEs. Cut after PR 4 merges (briefs.md, start.md).
- **PR 9** (m4.s17): orchestrate file.md, checkin.md, plan_state.py, merge_gate.py, orchestrate_check.py, personal-walk's walk_state.py, their tests. After PR 8 (file.md, plan_state.py); PR 7's checkin.md edit is prose in another section.
- **PR 6** (m4.s4-s5): solo.md "Repos: monorepo by default", core.md "One repo per product" and the Cursor rule, `personal-new-project/`, `personal-repo-baseline/`, `personal-owner-runbook/templates/runbook.html`, `specs/owner-runbook.md`.

solo.md is in PRs 4 and 6, in different sections: a mechanical conflict at most, resolved by the root.

## PRs

| # | PR | Branch | Base | Steps | Tier, risk | State | Driver |
|---|---|---|---|---|---|---|---|
| 1 | [#194](https://github.com/GaryRudolph/public/pull/194) | `feature/m1-solo-standards` | `main` | m1.s1-s3 | `[study]` | merged, by the Owner 06:21 UTC (`70a8fac`) | session_01BNKwNYTRRvBS2e3QSm1uiZ, archived |
| 2 | [#197](https://github.com/GaryRudolph/public/pull/197) | `feature/m2-solo-orchestrator` | `main` | m2.s1-s6 | `[study]` `[security]` | merged, by the Owner 06:32 UTC (`29d4653`), after the root's restack | session_01BNKwNZYTan9nBgAdt1Qc4m, archived |
| 3 | [#195](https://github.com/GaryRudolph/public/pull/195) | `feature/m3-monorepo-scaffold` | `main` | m3.s1 | `[check]` | merged, by the Owner 06:32 UTC (`4c0c1cd`), after the root's restack | session_01BNKwNb8RWdPayThmcQkRHS, archived |
| 4 | [#199](https://github.com/GaryRudolph/public/pull/199) | `feature/m4-gate-prose-carveout` | `main` | m4.s6, m4.s8 | `[study]` `[security]` | merged, by the Owner 09:14 UTC (`f4a708f`) | session_01BNKwNa2KPQQcJePiTXETFF, archived |
| 5 | [#200](https://github.com/GaryRudolph/public/pull/200) | `feature/m4-enforcement` | `main` | m4.s1-s3, m4.s7, m4.s9 | `[check]` `[security]` | merged, by the Owner 08:17 UTC (`273a650`) | session_01BNKwNaQeYsWW1vuta1tqcr, archived |
| 6 | [#198](https://github.com/GaryRudolph/public/pull/198) | `feature/m4-oss-and-deploys-line` | `main` | m4.s4-s5, m4.s10-s12 | `[study]` (raised by its driver: the runbook's send payload and write rule) | merged, by the Owner 08:09 UTC (`0338515`) | session_01BNKwNYvDkMteqa2oLsRzrX, archived |
| 7 | [#202](https://github.com/GaryRudolph/public/pull/202) | `feature/m4-prose-followups` | `main` | m4.s13, m4.s16 | `[skim]` | merged by root, 09:44 UTC (`78b9b80`); carved out: solo.md, plan-execution.md, checkin.md, waiting.md | session_01BNKwNYmwAjKu4fDxSQLBfp, archived |
| 8 | [#203](https://github.com/GaryRudolph/public/pull/203) | `feature/m4-titles-and-plan-change` | `main` | m4.s14-s15 | `[check]` | merged, by the Owner 09:52 UTC (`41b7a42`) | session_01BNKwNXeq12PVSJ4wjeo7nx, archived |
| 9 | [#206](https://github.com/GaryRudolph/public/pull/206) | `feature/m4-fold-milestones` | `main` | m4.s17-s19 | `[study]` `[security]` | merged, `4fac8ec` by the Owner 16:53 UTC; driver archived by the Owner | session_01BNKwNZoc9jqNghSBbMQvbi |
| 10 | [#207](https://github.com/GaryRudolph/public/pull/207) | `feature/m4-review-prose` | `main` | m4.s20 | `[skim]` | merged by root, `f334cef` at 17:17 UTC; gate cleared it, all 15 files carved out (prose) | session_01BNKwNYURTo2izPoWuPy6iP |
| 11 | [#209](https://github.com/GaryRudolph/public/pull/209) | `fix/m4-r4-findings` | `main` | m4.s21 | `[study]` `[security]` | merged, `806954d` 21:17 UTC, ordered by the Owner in the walk (C34) | session_01BNKwNYMT1Ri71vYHR1edwi |
| 12 | - | `run/solo-operating-model` | `main` | - | `[skim]` | -, the closing PR: this file, the r3 and r4 registers, their log rows | - |

## Decision log

- **D1, reversible: run branch `run/solo-operating-model`.** The harness
  surfaced no assigned branch to this root, so it cut the spec's fallback
  name. Undo: rename the branch and the Status line.
- **D2, reversible: one child session per milestone PR, a Sonnet high
  driver that sends each step to a subagent on its tier's model.** Section 2
  has a builder on the tier's model plus a Sonnet driver per PR; merging the
  two into one Sonnet session per PR keeps one assigned branch per PR (the
  runner opens PRs reliably only from one) and keeps the subscription off
  Opus and Fable. Undo: start separate builder and driver sessions.
- **D3, reversible: m2 and m3 stack on m1's PR once its PR review is done,
  and run in parallel with each other.** m1 rewrites core.md and the
  standards both cite; it touches agent rules, so it waits for the Owner, and
  section 5 says stack rather than park. Its `[study]` review finishes first
  (section 2). Undo: rebase either onto `main` after m1 merges.
- **D4, reversible: children's branches set with `outcome_branch`.**
  session-handover.md says leave it out for new work; this runner didn't
  surface the root's own assigned branch, so naming it is the only way the
  root knows each PR's branch before the child reports. Undo: none needed.
- **D5, reversible: m1's follow-ups become m2.s6.** m1's child found skills
  its standards now contradict (`personal-plan-tag-tiers`' mode ladder,
  `personal-ship-pr`'s "Pause after each step" and "never merges",
  `personal-repo-baseline`'s "security issues are always blocking"). They
  are skill edits, m2's ground, so they joined m2 as a step rather than a
  card or a new PR. Undo: split s6 into its own PR.
- **D6, reversible: m2 fills in the names m1 left as roles.** Undo: restore the role wording; PR 2. m1 wrote "the
  planning entry skill", "the walk skill" and "the merge-gate script" so its
  PR passes validation without skills that don't exist yet; m2.s2-s4 name
  them in core.md and solo.md when they create them.
- **D7, reversible: m2 doesn't touch the allowlist.** Undo: none needed; D13 later answered it. Conflict 23 widens
  unprompted permissions; m1's child declined it as a security boundary and
  the root agrees, so it's check-in item C1, not a step.
- **D11, reversible: m1's own decisions** Undo: per item in #194's "Decisions to confirm"; PR 1. (in #194's "Decisions to confirm"; confirmed by D16):
  STOP, Kickoff, token and cost sections kept with "inside a run, solo.md
  wins" notes instead of deleted (m2.s5 now deletes what only the retired
  skills used); secrets and release/version files added to the risk floor,
  and "until the gate script exists, nothing clears"; "a yes to a kickoff
  proposing unattended" dropped from "Wait for approval"; `run/<topic>` in
  core.md and git.md branch naming, the approved spec as the run branch's
  first commit; audit-shaped `[xdeep]` steps run as a child session with
  `ultracode`; "Pause after each step" folded into "Wait for approval", and
  the walk bullet renamed "Walk decisions one item at a time".
- **D12, reversible: m3's own decisions** Undo: per item in #195's "Decisions to confirm"; PR 3. (in #195's "Decisions to confirm"; superseded in part by D17):
  import-clean proved by a `check-oss` target that builds each `oss/`
  package alone from a copy; `oss/` packages standalone with their own
  lockfile, no workspace inheritance; directories only when the product has
  something for them; layout names `services/`, `apps/`, `packages/`,
  `oss/`; affected-only CI suggested past about 10 minutes median to green;
  the runbook prefers subtree split unless the monorepo must stay the
  source of truth, then Copybara.
- **D10, reversible: the root restacked PR 2 and PR 3 itself.** Neither
  child woke when #194 merged. Section 2 has the root resolve mechanical
  conflicts at restack, and waking PR 2's 424k-context driver to do it
  would cost more than the root doing it. `restack.py` onto the squash,
  as a merge commit, fast-forward pushes; PR 2's two conflicts with #196
  (`agents/Makefile` test lists, `specs/README.md` rows) kept both sides;
  Cursor rule regenerated; `make -C agents -j4 -O validate test` green.
  The diffs against `main` are unchanged, so no new review round. Undo:
  reset either branch to its pre-restack head (`56f5c9e`, `2547b50`).
- **D8, reversible: m3's recommended test for the `check-oss` recipe is
  m3.s2, parked until PR 2 merges.** It edits `agents/` beside m2's changes,
  so running it now would collide. Undo: drop the step.

- **D9, reversible: no restack for #196.** `#196` (personal-owner-runbook,
  outside this run) merged to `main` at 05:10 UTC and touches core.md,
  documentation.md and both plugin READMEs. The root checked: main merges
  into PR 1 with no conflict, the regenerated Cursor rule matches, and
  `#196`'s core.md change is one additive bullet. PR 1 stays as is (core.md
  "merge `main` in only on a conflict"). Undo: merge `main` in.
- **D13, reversible (Owner, 07:00 UTC): the root's allowlist (C1).** Undo: drop the entries from `agents/allowlists/`; PR 5. Allowlist `create_session`, `archive_session`, scheduled wakes and exactly the Bash command `merge_gate.py --merge`; raw merge tools (`merge_pull_request`, `gh pr merge`, the merge API, auto-merge) keep prompting. m4.s1, PR 5.
- **D14, one-way (Owner, 06:21 UTC): merge PR 1 alone (C2).** The Owner merged #194 before PR 2, rather than back to back.
- **D15, one-way (Owner, 06:32 UTC): merge PRs 2 and 3 (C3).** After the root's restack (D10).
- **D16, reversible (Owner, 06:58 UTC): confirm m1's decisions (C4).** Undo: as D11. D11 stands.
- **D17, reversible (Owner, 07:05 UTC): OSS starts in its own repo (C5).** Undo: restore `oss/` from PR 3; PR 6. Commercial depends on its published package (the nowline pattern); `oss/`, `check-oss` and solo.md's "may go public lives in the monorepo" go; a two-line note covers an unplanned carve-out. Reverses spec section 6's middle case. m3.s2 dropped. m4.s4, PR 6.
- **D18, reversible (Owner, 05:15 UTC): continue past the $60 budget (C6).** Undo: set a cap and stop units that would cross it.
- **D19, reversible (Owner, 06:55 UTC): close the worker guard's gaps (C7).** Undo: revert PR 5's guard commits. `disallowedTools` on `plan-worker` first, then the Bash pattern fixes. m4.s3, PR 5.
- **D20, reversible (Owner, 07:10 UTC): confirm m2's decisions (C8).** Undo: per item in #197's "Decisions to confirm"; PR 2. Root merges opt in per repo with `Merge deploys:`; the gate merges itself; and the rest of #197's "Decisions to confirm".
- **D21, reversible (Owner, 07:15 UTC): m2's follow-ups (C9).** Undo: change the `Merge deploys:` line or drop the opt-in; PRs 4 and 6. This repo is `Merge deploys: dev` (the Owner's call over the root's `prod`: `main` is the Owner's dev environment and a bad merge is one revert). A per-repo carve-out lets this repo's prose rules merge by the root, enforcement files staying on the floor (m4.s6). Writing the line (m4.s5), the cosmetic fix, the main review now, and m4 on the new orchestrator.
- **D22, reversible (Owner, 06:45 UTC): a hook keeps a session's title on its status (C10).** Undo: remove the hook from `claude-hooks.json`; PR 5. Over the root's "root sets children's titles": standalone sessions have no root. m4.s2, PR 5.
- **D23, reversible (Owner, 07:20 UTC): no walk batching.** Undo: none needed. The root proposed sending pick-only items on one reply line; the Owner declined. The walk stays one item per turn.
- **D24, reversible: m4 as three PRs, all from `main`, in parallel.** PR 4 is the gate carve-out alone (`[study]`, `[security]`: it changes "a repo can't lower the floor"); PR 5 bundles the enforcement steps (allowlist, title hook, worker guard: all floor paths, all the Owner's merge); PR 6 is the prose (OSS repo rule, the `Merge deploys:` writers). Fewer PRs than one per step, because the Owner merges every floor PR anyway and said PR overhead is the cost to cut. Undo: split a PR.
- **D25, reversible: this repo's `Merge deploys: dev` line goes in PR 4, not PR 6.** `AGENTS.md` stays on the floor, and PR 4 waits for the Owner anyway; with the line and the carve-out on `main`, PR 6 is the first PR the root can try to merge itself. Undo: move the line.
- **D26, reversible: the main review runs as its own `[deep]` child beside m4.** Its findings become steps or walk items; one that lands in a running PR's files goes to that PR's driver. Undo: none needed.
- **D28, reversible: the main review returns its register entry instead of committing it.** `personal-codebase-review` logs each review in `specs/reviews/`; a note-only child has no PR to land it in, so the root carries the entry into the closing PR with this file. Undo: land it in its own PR.
- **D29, reversible: PR 5 ships the MCP half of m4.s1 only; the merge allow waits for C11.** PR 5's driver found that "exactly the Bash command `merge_gate.py --merge`" (D13) can't be one exact allowlist entry: the plugin path and `--repo`/`--pr` change per call, and the renderer writes only exact `Bash(<entry>)` rules. Widening it is a security-boundary call, so it's the Owner's (C11). Until then every root merge prompts. Undo: none needed; C11's answer adds a step. PR 5.
- **D30, reversible (Owner, 07:25 UTC): the root's merge command passes the prompt through an exact-parse allow hook (C11, option a).** "a but make sure claude code honors a hook's allow, if necessary do a quick check before we build it." The check: a live test failed to authenticate a nested `claude` on this runner, so the root read the hooks and permissions docs (via a docs subagent): a PreToolUse `allow` skips the prompt in default and acceptEdits, for plugin hooks too; deny and ask rules still win; plan mode ignores it; the auto-mode classifier case is undocumented. Every outcome fails closed, so the root built it: m4.s7, folded into PR 5. Undo: remove the hook; merges prompt again. PR 5.
- **D31, reversible: r3's fix findings join the running PRs, by file.** PR 4 gets m4.s8 (gate fixes f2, f3, f6, f7, f24: they narrow what the gate clears, so they land with the carve-out that widens it); PR 5 gets m4.s9 (f13, f21, f22, f23: scripts and tests); PR 6 gets m4.s10 (f4, f10-f12, f14-f20, f25: prose, the runbook and the scaffold). Its decisions are C12-C16. Undo: split a step into its own PR. PRs 4-6.
- **D32, reversible: the r3 register lives on the run branch until the closing PR.** `specs/reviews/2026-12-07-r3-incremental-findings.md`; its log row waits for C13, which decides where r3 sits against the unreviewed range. Undo: land it in its own PR.
- **D33, reversible (Owner, 07:50 UTC): the "handed to" line becomes a standard.** "I like that 'handed to <session link>' as a clear baton pass. Can that be made a standard?" Any session whose work continues in a session it started ends on `🏁 Done: <what> handed to <session link>; archive this session`, with a 🏁 title and a "(handed to <what>)" suffix. m4.s11, PR 6. Undo: drop the clause from core.md "Say where a session stands".
- **D34, reversible (Owner, 07:55 UTC): the approved plan merges to `main` before its run starts (C17, option a).** The plan PR merges first, the run branch is cut fresh from `main`, and the closing PR carries only what the run changed. Replaces solo.md "Main gets the spec once". This run keeps the old flow: its spec reaches `main` in its closing PR. m4.s12, PR 6. Undo: restore the run-branch-first flow in solo.md, personal-plan and start.md.
- **D35, reversible: PR 6's driver's ten decisions** (in #198's "Decisions to confirm", each with its undo; C19): architecture.md gets solo.md's OSS edit; the baseline dialog adds `Not now` and recommends none; new OSS uses the single-package layout and pins a git reference until a first release; the deploys audit reads AGENTS.md itself; Execute plans keep the spec on their task branch (D34 is about run branches); the planning session cuts `run/<topic>` after the spec PR merges, start.md cuts it if absent; ✅ while the spec PR waits; the runbook send falls back to capped output; r3.f20 moved to PR 4; core.md's handoff bullets keep "a run's own state lives in its milestone file". Undo: per item in #198. PR 6.
- **D36, reversible: PR 6's prose follow-ups become m4.s13 in a later PR 7.** The merge wait missing from solo.md "Sizing the ask", "baton" left in session-handover.md, plan-execution.md and solo.md, plan-models.md's "reviews" under the Opus row, `standards/secrets/` links out of `standards/` (a sibling of r3.f12). They touch files PRs 4 and 6 hold, so PR 7 is cut after both merge; as `[skim]` prose it is the carve-out's first real test. The driver's note that the closing PR now edits `specs/` is dropped: `specs/` is off the floor. Undo: drop the step.
- **D37, one-way (Owner, 08:09 UTC): merge PR 6 (C18).** The Owner merged #198 before the m4 check-in. C19 and C20 stay queued.
- **D38, reversible: PR 5's driver's six decisions** (in #200's "Decisions to confirm", each with its undo; C24): the merge command's allow is the exact-parse hook, silent for subagents; the title hook reads the title from the transcript and treats a session as renamable when `CLAUDE_CODE_REMOTE_SESSION_ID` is set or a rename was seen; the worker guard closes about 25 bypasses past the three named; plan-worker can't start subagents (Agent and Task disallowed; briefs.md and plan-worker.md changed); 13 GitHub write tools added to `disallowedTools` and a worker's `merge_gate.py --merge` denied; token_tally reads Haiku's long-context rate from plan-models.md's row. Follow-ups routed: the merge command's exact form in prs.md and scripts.md to PR 4; standards still saying a worker may fan out to subagents into m4.s13; the rest are C22 and C23. Undo: per item in #200. PR 5.
- **D39, one-way (Owner, 08:17 UTC): merge PR 5 (C21).** Before C23's live checks; each hook fails open, so the checks now run after the merge.
- **D40, reversible: a discussion child for the Owner's update.** The Owner asked for a session to define an update with an agent that reports back. session_01BNKwNXtF9awAP3tx3hz1qR (Opus high) discusses it, writes nothing, and sends the root one message; the root decides where it lands. Undo: none needed.
- **D41, reversible (Owner, 08:47 UTC, via session_01BNKwNXtF9awAP3tx3hz1qR): run-handle session titles.** "a prefix approach for the titles, and still allow room for a session to update the part after the prefix", agreed as status emoji, then the run's handle (`plover:` for the root, `plover/<id>:` for a child), then what it does, with the tier last: `⏳ plover: m6.2 wave 1 [deep]`. The handle is the run's word, picked at start and kept in the file's header. title_guard rewrites only the leading emoji; card_guard accepts a trailing tier; session-handover.md's numbered card prefix stays for sets outside runs. m4.s14, PR 8. Undo: restore the tier-first shape.
- **D42, reversible (Owner, 08:47 UTC, same session): `personal-plan-change` and the root's intake.** "a way we can have personal-plan-orchestrate be able to accept new definitions and plan changes ... that would get sent back to the orchestrator to update its execution." A new skill discusses a change with the Owner from any session, finds the root from the file's `Root:` line, writes nothing, and sends the root one message (the Owner's words, files and acceptance, a recommendation, what was decided against); the Owner's "send it" approves it. The root's new `changes.md` classifies it as a new step, a change to a running step, a Decision log entry or a re-plan of a milestone not started; one-way parts go to the queue. A finished run routes to `personal-plan`. Decided against: an addendum file, the names "change request" and "addendum", a role emoji, path ids, session tags, the tier first, folding it into PR 7. m4.s15, PR 8. Undo: delete the skill and changes.md.
- **D43, reversible: PR 4's driver's seven decisions** (in #199's "Decisions to confirm", each with its undo; C27): the opt-in is `Merge prose rules: yes|no`, only an exact lowercase yes counts; a SKILL.md edit clears only when its patch shows the closing frontmatter `---` above it, so most skill-body edits still wait; the floor also names `agents/`, `bin/`, `dotfiles/`, `setup/`, `macos-launchers/`, `allowlists/` and bare symlink paths, in every repo; auth stems over-match on purpose, and plan-models.md never carves out; a carved-out PR needs `[skim]` or `[check]`, not `[skip]`; an unclosed fence in AGENTS.md makes `Merge deploys:` undeclared. It also edited checkin.md and file.md so a root merge records `carved_out`. Its question on `dev` is C26; its gate follow-ups are C28. Undo: per item in #199. PR 4.
- **D44, one-way (Owner, 09:14 UTC): merge PR 4 (C25).** The Owner merged #199 while the walk was at C25, ahead of C26.
- **D45, reversible: PR 7 narrowed to carve-out prose; its plan-models.md and `standards/secrets/` edits moved to PR 8.** D43 keeps plan-models.md and every `*secret*` path on the floor, so with them PR 7 could never be a root merge. Undo: move them back. PRs 7 and 8.
- **D46, reversible: a second discussion child for another Owner change.** session_01BNKwNb4uS3WzC8zZj3Vp8Y (Opus high), as D40, until PR 8's `personal-plan-change` exists. Undo: none needed.
- **D47, reversible (Owner, 09:30 UTC, via session_01BNKwNb4uS3WzC8zZj3Vp8Y): compact points and folded milestones for week-long runs.** "When planning exceptionally long plans that can take a week+ ... have areas where a /compact is recommended ... or use a baton pass ... or something else", settled as "both compact points plus finished milestones", no baton. (A) The check-in walk's close tells the Owner to /compact when the root's context is over about 150k: m4.s16, prose, folded into PR 7 to stay root-mergeable (the discussion child had proposed its own PR). (B) At a milestone's check-in close the root folds each finished milestone: its steps to one line with PR links, its decisions, deviations and walked items to `specs/<topic>-history.md`, ids kept global: m4.s17, PR 9, after PR 8 (both touch file.md and plan_state.py). Decided against: a routine successor root, splitting long plans into runs, compacting on a timer. Undo: (A) a prose revert; (B) stop folding and paste the history back. PRs 7 and 9.
- **D48, reversible (Owner, 09:35 UTC): keep `Merge deploys: dev` despite the public marketplace (C26, option a).** The manifest has no version, so a merge to `main` reaches every installer; the Owner is its only real user and a merged prose rule is one revert. Undo: `prod`, or pin a plugin version.
- **D49, reversible: the root merged PR 7 (#202) through the gate.** `merge_gate.py --merge` cleared it: `[skim]`, no risk tags, `Merge deploys: dev`, `Merge prose rules: yes`, all four files carved out; merge commit `78b9b80`. Its driver's decisions (in #202): session-handover.md left out because its name hits the auth floor, its two edits sent to PR 8; git.md unchanged (its subagent line is about a delegating session); plan-execution.md's retired row names "the session-to-session pass"; waiting.md also names the harness's own auto-compact. Undo: revert `78b9b80`. PR 7.
- **D50, reversible (Owner, 09:47 UTC): lighten the floor for prose in a carve-out repo (C27, option a).** Asked "is this light enough for the spirit of being a solo engineer?", the root answered no for this repo: the carve-out cleared about one PR in five. So in a repo with `Merge prose rules: yes`, the auth-name floor ignores Markdown, all agent-rule Markdown carves out (`SKILL.md` bodies, reference docs, READMEs), and only enforcement code (the gate, hooks, guards, allowlists, `.claude/` settings, CI), `SKILL.md` frontmatter and AGENTS.md stay on the floor. The gate reads strict files at the PR head to place frontmatter exactly (C28's first item). PR 4's other decisions stand. No new gate rules without a real miss. m4.s18, PR 9. Undo: restore #199's rules.
- **D51, reversible (Owner, 09:50 UTC): defer the gate's remaining follow-ups (C28, option a).** Hardening the floor's `paths` and `not_carved` fields, counting a new prose file or symlink as a touch, and parsing Markdown-decorated tier lines all fail closed today; revisit only on a real miss (D50). Undo: add them as a step.
- **D52, reversible (Owner, 09:52 UTC): block five more tools for workers; defer the Bash pattern gaps (C22, option a).** plan-worker's `disallowedTools` adds `add_repo`, `subscribe_pr_activity`, `watch_url`, `create_environment` and `update_environment`; the escaped-quote, case-arm, function-body, `coproc` and `flock` bypasses wait for a real miss. test-doctor's node warning rides along. m4.s19, PR 9. Undo: remove the five names.
- **D53, reversible (Owner, 09:54 UTC): live checks for PR 5's hooks without a workstation test (C23, option a).** PR 8 (m4.s14) finds why the title hook never fires, in any session, and fixes it; the merge allow is checked on the first root that runs in default mode, where a prompt would show (the root's 09:44 gate merge ran in auto mode, which can't tell the hook from the auto-mode check). Both hooks fail open. Undo: none needed.
- **D54, reversible (Owner, 09:56 UTC): confirm PR 5's six decisions (C24).** D38 stands. Undo: per item in #200.
- **D55, reversible (Owner, 09:58 UTC): confirm PR 6's ten decisions (C19).** D35 stands, including Execute plans keeping their spec in their one PR. Undo: per item in #198.
- **D56, reversible (Owner, 10:00 UTC): leave runbook pastes readable at view until a page is first shared (C20, option a).** Runbook pages are private Artifacts unless the Owner shares one; the trigger to make `pastes` owner-readable is the first shared runbook page (solo.md "Security in reviews and plans"). Undo: make the read rule owner-only.
- **D57, reversible (Owner, 10:02 UTC): an Execute session runs its approved plan without pausing (C12, r3.f1, option a).** One clause in core.md "Wait for approval" and plan-execution.md: an `Execute specs/<topic>.md` session runs as a `Done when` line would. m4.s20, PR 10. Undo: remove the clause.
- **D58, reversible: PR 8's driver's decisions** (in #203's "Decisions to confirm", each with its undo; C30): a driver's handle id is `pr<row>` (`plover/pr8`), another child's its step id; the root retitles itself once when start.md writes a handle; personal-plan writes `Handle:` in its skeleton, start.md fills it for new runs only (this run has none); a handle is `[a-z][a-z0-9]{0,11}`; the title hook's trace log is always on (`PERSONAL_TITLE_GUARD=0` stops it); it blocks once per turn on a child whose title it can't find; changes.md routes a change that drops merged work through the one-way test, needs a sender it can look up that isn't a run child, and parks steps that run supplied commands or touch the floor. Title hook cause (C23, D53): not a registration bug; the harness logs the plugin's hooks as registered and its PreToolUse entries fire, but no Stop dispatch has been observed; the fixed hook writes `trace.log` under `$TMPDIR/personal-title-guard/`, the live check after merge. Follow-ups: `agents/runbook.md`'s stale line goes to m4.s19 (PR 9, `agents/` is on the floor); a briefs.md row for a running-step change and the measurable 150k cue (`get_session`'s context size) go to m4.s20 (PR 10). Undo: per item in #203. PR 8.
- **D59, one-way (Owner, 09:52 UTC): merge PR 8 (C29).** The root started PR 9 at once. The title hook's trace (`$TMPDIR/personal-title-guard/trace.log`) was absent in the root's session right after the merge: no Stop dispatch yet, as expected before a session loads the new entry.
- **D60, reversible (Owner, 09:57 UTC): log r3 with its exact range; the unreviewed gap goes to the Owner's schedule (C13, option a).** The closing PR adds r3's row to specs/reviews/README.md as `e236150..4c0c1cd`, with a note that `0dcb5e6..e236150` (#111-#193) and r2's fix review are still owed, outside this run. Undo: run r4 and reorder the rows.
- **D61, reversible (Owner, 09:59 UTC): plan-tagging's mode table maps to Execute or Orchestrate (C14, r3.f5, option a).** The three-mode table stays only for `personal-plan-tag-tiers` run on its own. m4.s20, PR 10. Undo: restore the "this session with subagents" mode.
- **D62, reversible (Owner, 10:01 UTC): a plan's open questions go through `personal-walk` (C15, r3.f8, option a).** personal-plan step 5 routes them one per turn in chat, not the choice dialog. m4.s20, PR 10. Undo: restore the dialog.
- **D63, reversible (Owner, 10:03 UTC): the runbook threshold is three commands, and a start-and-watch pair counts as one (C16, r3.f9, answered in the Owner's own terms).** "the rule should be 3 or more, and probably workflow dispatch/watch are a combo and should be considered one. There's a lot of things like this where you kick it off and monitor and I would consider that a combo." So: three or more commands for the Owner to run, or one whose output decides what's next, go on a runbook page; a command that starts something plus the command that watches it (a workflow dispatch and `gh run watch`, a deploy and its status, a job and its log tail) count as one. core.md, documentation.md and personal-owner-runbook SKILL.md agree. m4.s20, PR 10. Undo: back to two commands, no combos.
- **D64, reversible (Owner, 10:05 UTC): confirm PR 8's seven decisions (C30).** D58 stands; the title hook's always-on trace is to be dropped once C23's cause is known. Undo: per item in #203.
- **D65, reversible: PR 9's driver's six decisions** (in #206's "Decisions to confirm", each with its undo; for the Owner with the merge): adapters/ carved out, templates/ and plan-models.md stay on the floor; the auth-name skip covers every .md/.mdc in an opted-in repo; prose-to-prose renames and one-line new Markdown files wait for the Owner (the symlink and missing-patch refusal is back); every PR row stays in a folded file and answered check-in items move to the history at each walk's close; a folded step in an unmerged PR row is a plan_state problem; merge_gate.py and walk_state.py needed no change for the fold. Reported: the folded fixture is 63 KB against 78 KB unfolded; merge_gate.py ends 71 lines smaller; no fold script. Reviews: /code-review xhigh and /security-review (13 + 1, fixed but three declined), a second /code-review high (7 nits, 5 fixed). Spend $22.03. Undo: per item in #206.
- **D66, reversible (root, 11:10 UTC): D58's "stale clause" was wrong; PR 9 restores it.** title_guard.py blocks a session whose title was never set (its docstring, and test_title_guard.py "never set: blocks"), as #206's reviewers said. The driver reverts the agents/runbook.md edit; maintaining.md:37 and the hook's docstring stay. Undo: drop the clause again (it would be wrong).
- **D67, reversible (root, 11:10 UTC): two more tools off the worker's list, beyond D52's five.** `unsubscribe_pr_activity` and `unwatch_url`: a worker inside a driver could drop the driver's PR watch. plan-worker.md's body names the environment and PR-watch categories. In PR 9, the same file. Undo: remove the two entries.
- **D68, reversible (root, 11:10 UTC): PR 9's prose follow-ups go to m4.s20.** prs.md says the closing PR carries the history file; personal-walk names it; maintaining.md's worker categories catch up with D67. Undo: drop them from s20.
- **D69, reversible (root, 11:10 UTC): this run's first fold doesn't reconstruct C1-C29.** Their answers are already D-entries; the history file starts from what the file holds. Undo: rebuild them from git history of this file.
- **D70, reversible (root, 11:19 UTC): C23 closed, the title hook's Stop dispatch fires in this root (C23, D53).** At 11:19 UTC `title_guard.py` blocked this root's stop once, naming the exact `set_session_title` call for a ⏳ title under a 🛑 line, and the retitle went through. The plugin was refreshed after #203 merged, so the hook now works without a new session. Undo: reopen C23 if a stop goes unchecked again. Its trace.log exists in this root too; dropping the always-on trace (D64) is still owed.
- **D71, reversible (Owner, 16:59 UTC): PR 9 merged as `4fac8ec`, confirming its eight decisions (C31, D65-D67).** The Owner archived its driver. Undo: revert `4fac8ec`, or per item in #206.
- **D72, reversible: PR 10's driver's four decisions** (in #207, for the last walk, C32): `this session with subagents` maps to Execute under personal-plan, since Execute starts no subagent; core.md's unattended sentence covers an Execute prompt, and plan-execution.md and session-handover.md say an Execute prompt runs unpaused with no `Done when`; the dispatch bullet and documentation.md count dispatch-and-watch as one command; personal-walk/reference.md gains "Where a run's decisions live" and plugins/personal/README.md says the closing PR carries the history file. No /code-review ([skim], no risk). Spend $2.39. Undo: per item in #207.
- **D73, reversible (root, 17:17 UTC): the root merged PR 10 through the gate.** It cleared with every file carved out as prose (D50, D65); the root read core.md's, plan-tagging.md's and personal-plan's diffs against D57, D61-D63 first. The first root merge under the lighter floor. Undo: revert `f334cef`.
- **D74, reversible (root, 17:18 UTC): the last check-in's main review is r4, incremental over `4c0c1cd..f334cef` (#198-#207).** #206 was `[study]`, so it can't be skipped. A child session on the `[deep]` row (session_01BNKwNbDAmfa6ZZyMZSAnxN, Opus high) writes the register on `review/r4-incremental` and reports. Undo: skip r4 and log the range as owed, like D60.
- **D75, reversible (root, 17:50 UTC): r4's findings sorted (rubric.md).** r4 (register `9809fab` on `review/r4-incremental`, copied to this branch for the closing PR): 0 high, 3 medium, 18 low; 24 of r3's 26 fixed, r3.f5 continued as r4.f7, r3.f26 decided (D60). All 21 sit in code this run wrote, so 20 become m4.s21 in one PR (PR 11, `[study]` `[security]` for f1, f2 and f6, so the Owner merges); f7 is a call between plan-tagging and personal-plan, for the walk (C33). Review spend $36.56 (r4 child session_01BNKwNbDAmfa6ZZyMZSAnxN, archived). Undo: drop m4.s21 and leave the findings open in the register.
- **D76, reversible (root, 17:50 UTC): the title guard's always-on trace comes out in PR 11.** D64 said to drop it once C23's cause was known; D70 closed C23 (the hook fires since the plugin refreshed after #203). Removing it also removes r4.f4's symlink-following trim in shared /tmp. Undo: restore the trace from #203.
- **D77, reversible (Owner, 19:36 UTC): PR 10's four decisions stand (C32, option a).** The first, which plans the tagger sends to Execute, is as C33 settles it. Undo: per item in #207.
- **D78, reversible (Owner, 19:44 UTC): Execute takes any direct-sized or one-PR plan, on its highest tier's model, and decides for itself whether to use a subagent (C33, r4.f7, r3.f5).** The Owner asked which models are required: Orchestrate's root is Opus high, its drivers Sonnet high, its workers their tiers' rows; Execute's one session runs on the plan's highest tier; the planning session isn't pinned. Execute's subagents are neither forbidden nor steered (no more "no subagents"). The Owner asked whether a `personal-plan-baton` skill (a session per tier, handing on) would pay: no, on the root's evaluation (a cold start of about $0.50-$2 per hand-off against at most about $12 saved on a one-PR plan, and it brings back STOP-and-swap's starts). solo.md "Execute or orchestrate", personal-plan step 4 and plan-tagging.md's mapping change in PR 11 (m4.s21, a running-step change). Undo: restore "one tier and one PR" and "no subagents".
- **D79, reversible: PR 11's driver's eight decisions** (in #209, for the Owner with the merge, C34): the title guard's turn marker moves to a per-user 0700 dir, created O_EXCL|O_NOFOLLOW and pruned weekly (beyond D76); the auth floor's new stems are narrower than r4 asked (`access`, `sign`, `acl` as words) so accessibility and signal stay off it; f7 per D78 (Execute rules point at the tagger's rules 1, 3, 4; execute.md says Execute may use a subagent); "The baton pass" stays a cited row name; the runbook page pins a refusal over about 250 KiB and retries other save failures; a `-c`/`-e` code string naming the gate before `--merge` is denied; one linear-time test shrunk to 1000 repeats; f9 also reworded prs.md "The closing PR". Reported: the write-tool list is 25, not r4's 22; f1 took about 700 lines in worker_guard.py; 31 files, +1794 -290. Reviews: /code-review xhigh three times (11, 10, 9 findings, fixed but a few declined) and /security-review (nothing at confidence 8+). Spend $51.16. Undo: per item in #209.
- **D80, reversible (root, 20:16 UTC): PR 11's follow-ups stay open for the next main review, not new steps.** archive_guard.py's shared-tmp state dir, review_facts.py's RISK_WORDS drift, the worker guard's documented gaps (a long tail: each /code-review round found more of the same deny-list class), the remaining SKIP-less skips, and the tagger's per-step subagent lines. A run that adds a fix step per round doesn't end; the worker guard is defense in depth behind the root's own rules. The closing PR lists them in r4's register as open. Undo: add a step and a PR for them.
- **D81, reversible (Owner, 21:17 UTC): merge PR 11 (#209) as it stands; its eight decisions and D80 stand (C34, option a).** The PR was still open, so the root squash-merged it at the reviewed head 9a1a07a, the merge the Owner ordered in the walk (prs.md "Merging"), as `806954d`. Undo: revert `806954d`, or per item in #209.
- **D27, reversible: a `## Shape` section added for m4.** The new skill needs each unit's files to check overlaps; the plan had none. Undo: delete it.

## Deviations

Where `personal-plan-orchestrate` (as it stands) and this spec disagreed,
and what the root did:

1. **Parent model.** Skill: parent on Sonnet high, Opus reviewer subagent
   for escalations (`parent sonnet`). Spec: root on Opus high, no advisor.
   Did: Opus high root, no escalation subagent.
2. **Kickoff question and mode line.** Skill: a kickoff question (gated or
   unattended) and a Kickoff block with a `mode:` line written into the
   plan. Spec: approving the plan approves the run. Did: no kickoff
   question, no Kickoff block; the session prompt's `Done when` and the
   spec's approval are the go.
3. **Run files.** Skill: `specs/handoffs/plan-{topic}-{word}.md` plus a
   handoff file, Review and Token logs, snapshot files. Spec: the spec's own
   Run sections are the one source of truth. Did: the Run sections only, on
   the run branch.
4. **Dispatch unit and branch.** Skill: one `plan-segment` workflow per wave
   in the parent's working directory, all on one task branch, one draft PR
   at completion. Spec: one PR per milestone, each driven by its own child;
   the run branch never opens a PR until the end. Did: a child session per
   milestone PR on its own branch (the runner opens PRs reliably only from
   a session's assigned branch, git.md); no `plan_state.py`, `check_wave.py`
   or `wave_end.py` (they read a Kickoff-shaped plan this spec isn't).
5. **Who opens PRs.** Skill: workers never take an outward action; the
   parent opens one draft PR at completion. Spec: each PR's driver opens and
   ships it. Did: each child opens its draft PR and runs
   `personal-ship-pr` to merge-ready.
6. **Who starts sessions.** Skill and core.md "Queue sessions": ask the
   Owner "Start N sessions now", then a baton pass between sessions. Spec:
   the plan's approval covers it, only the root starts sessions, no baton.
   Did: started children without asking; children are told never to start
   sessions, cards or scheduled tasks, and to report to the root.
7. **Stacking on a `[study]` PR.** git.md "Stacked PRs" condition 2 forbids
   it before a person approves; spec section 5 and conflict 16 allow it in a
   run. Did: stack m2 and m3 on m1 after m1's PR review finishes.
8. **Scope of this run.** Spec, under Steps: "m2 and m3 run under the new
   model once m2 lands". The Owner's prompt for this run covers m1 through
   m3 now. Did: the prompt.
9. **Merges.** Spec: the root merges what the merge-gate script clears.
   Script doesn't exist. Did: every merge is a check-in item.
10. **Self-wake interval.** Spec: one scheduled self-wake about 90 minutes
    out while a child runs. This runner ends a session after 60 minutes
    with no messages. Did: a self-wake every 50 minutes while children run.
11. **Review per unit.** Skill: one read-only `plan-reviewer` per working
    directory per unit, at the tier's reviewer model. Spec: three layers,
    each once (the worker verifies, `/code-review` in the PR's draft round,
    a main review per check-in). Did: the spec's layers; each child also
    reads its subagents' diffs before building on them.
12. **Follow-ups.** core.md and the skill: an out-of-scope follow-up becomes
    a card. Spec: a step in the file, the root decides. Did: m1's follow-ups
    became m2.s6, m3's became m3.s2 (parked), the allowlist became C1.
13. **Children's reports.** Both finished children reported once, at
    merge-ready, as the spec asks. m1's report was also the root's cue to
    stack m2 and m3 (section 2 has a `[study]` PR finish its review first),
    a use the spec's terminal-states list doesn't name.
14. **Where the money went.** PR 2's child cost $54.05: Fable $28.20 for
    the one `[xdeep]` worker, Sonnet $20.48 for the driver and its Sonnet
    workers, Opus $5.38. The root first read the driver as the main cost
    from its running total; the per-model split corrects that: the Fable
    worker was the largest line. The driver still re-read a context that
    grew to 430k through its subagents' runs (97M cached Sonnet tokens), so
    a driver started after the build, or a builder that ends when its units
    return, would still save most of the Sonnet line.
15. **The root's own file edits.** Two of the root's scripted edits to this
    file missed their anchors silently and dropped sections (the Check-in
    queue and deviations 10-14 were missing from 04:20 to 05:15 UTC, and the
    restore duplicated PR 3's row until 06:35 UTC). A
    file this hot wants edits that fail loudly, or a script that owns the
    Run sections; input for m2.s2.
16. **Main review at the check-in.** Spec: `personal-codebase-review`
    incremental on `main` once per check-in. Nothing from this run is on
    `main` yet, so there was nothing to review; it runs after the merges.
17. **Who restacks.** git.md and ship-pr: the upper PR's session restacks
    when the lower merges, watching the PR below. Spec: the root resolves
    mechanical conflicts at restack. In practice the children never woke:
    a merge of the PR below isn't an event on the upper PR's subscription.
    The Owner noticed the conflicts first. Did: the root restacked (D10).
    Input for the redesign: the root, which sees the whole graph, restacks
    on its own wake after any merge; children don't watch other PRs.
18. **Archiving children.** Spec: the root archives a child once its work
    is in the file. The plugin's archive guard (the old rule, removed by
    #197 but still loaded in this session) refuses until the child's title
    starts with 🏁 and its last status line isn't 📌. Did: once each child
    had reported its PR merged and ended with a 🏁 status line, the root
    set the 🏁 title the child never set (19) and archived it (m1, m2).
19. **Children never retitled.** core.md "Say where a session stands" and
    ship-pr "Status" have every session carry its status emoji in its
    title. None of the three children ever renamed itself: m1's child
    confirmed `set_session_title` was loaded, never called, and its status
    lines (🔄 ⏳ ✅ 🏁) went only to chat. A rule buried in a long standard
    is skipped under a long task. Input for a follow-up: the root sets its
    children's titles from their reports (spec conflict 9 already makes the
    root's status what the Owner reads), or a hook enforces it.
20. **A released child can't take a message.** m3's child had ended its
    turn and its runner was released; the root's restack note queued a
    turn that never started (`spawn_state: stuck`). Its work was done, so
    the root archived it. A root message to an idle child isn't free or
    certain: report-driven state in the file, not pings, is what holds.
21. **The guard changed mid-run.** The plugin resynced from `main` after
    #197 merged, so m3's archive met #197's new guard (work in the file),
    not the 🏁-title one m1 and m2 met. A run that changes its own
    tooling sees both halves.
22. **The run moved to the new skill mid-run.** m2 merged the redesigned `personal-plan-orchestrate`, and the plugin resynced into this session. Per D21 the root resumed under it at 07:30 UTC: `start.md`, then this file reshaped to its `file.md` shape (header lines, top-level run sections, `State:` per step, the walk's answers as D13-D23). Deviations 1-21 describe the old skill against the spec; from here the file is the new skill's.
24. **env: the root's clock notes ran fast.** The walk-answer times in D13-D23 and the 07:35 Status were the root's guesses, about 20 minutes ahead of the harness's stamps (the m4 children were created at 07:13 UTC). They order the events correctly; the exact minutes are off.
23. **m3.s2 removed.** D17 removes the `check-oss` recipe it would have tested.
26. **The r4 register rides the closing PR.** checkin.md: a main review's register ships through a driver like any PR. Did: r4's register, like r3's, comes onto the run branch and lands in the closing PR, which adds both log rows to specs/reviews/README.md in order (D60). One PR instead of two for a prose file. Undo: ship it in its own PR.
27. **No fold at the end.** checkin.md folds each finished milestone into `specs/<topic>-history.md` at a check-in's close (D47 B, PR 9). This run finished at that check-in, so a fold would move nearly the whole file into a history file in the same PR that lands both; nothing reads the file again. The closing PR lands it whole, and the first fold is the next run's. Undo: fold m1-m4 in a follow-up PR.
25. **No fallback wake while only the Owner is awaited.** waiting.md keeps one fallback wake while a child runs. Here PR 9's driver is parked on its PR subscription and only C31 is open; three idle wakes (11:29 to 14:57 UTC) each re-read the root's context for nothing. The root's session already came back from an idle end at 12:21 UTC with the run intact, and the driver's report on merge wakes it, so the root stops the wakes until a child is working again. Undo: resume the 50-minute wake.

## Check-in queue

### C31 Merge PR 9 (#206) and confirm its decisions (D65-D67)
Kind: merge
Rec: (a) merge #206 on GitHub as it stands, confirming its eight decisions (b) revisit some first (name them) (c) hold
Outcome: (a), 16:59 UTC: "merged, I archived the child" (D71)
Note: [study] [security]: it changes the merge gate's floor (D50), so the gate refuses it and it's the Owner's. Head 2a4ca35, CI green, full validate test green. Reviews: /code-review xhigh and /security-review, then /code-review high; none on the last two small commits (a revert and two deny-list names). Read first: merge_gate.py's lighter floor and its tests, then file.md's fold. Once it merges the root cuts PR 10 and may merge that itself.

### C32 PR 10's four decisions, merged with it (D72)
Kind: decision
Rec: (a) confirm all four, with the first settled by C33 (b) revisit some (name them)
Outcome: (a), 19:36 UTC (D77)
Note: #207, merged by the root through the gate. Each has its undo in the PR.

### C33 Multi-tier one-PR plans: Execute or Orchestrate (r4.f7, r3.f5)
Kind: finding
Rec: (a) map plan-tagging's rules 3 and 4 to Orchestrate, matching personal-plan and solo.md (b) let personal-plan give them Execute, matching plan-tagging (c) leave the two disagreeing
Outcome: (b) as the Owner put it, 19:44 UTC: "no baton, and with the execute being left to it's own decision if it decides to use a subagent" (D78)
Note: plan-tagging.md:131 sends a multi-tier, not-direct-sized, one-PR plan to Execute; personal-plan/SKILL.md:100 and solo.md:34 give Execute only to direct-sized or one-tier one-PR plans. The reviewer recommends (a). Prose; a running-step change to PR 11 if answered in time.

### C34 Merge PR 11 (#209) and confirm its decisions (D79, D80)
Kind: merge
Rec: (a) merge #209 on GitHub as it stands, confirming its eight decisions and parking the follow-ups (D80) (b) revisit some first (name them) (c) hold
Outcome: (a), 21:17 UTC (D81)
Note: [study] [security], so it's the Owner's. Head 9a1a07a, CI green, full validate test green, 31 files +1794 -290, most of it worker_guard.py (f1) and its tests. Read first: worker_guard.py's command parsing and the 25-tool write block (f6), then the auth stems (f2). Once it merges the root lands the closing PR.

## Steps

### ✅ m1 - Standards (done)

#### ✅ s1 - [deep] Write `standards/solo.md` and the core.md bullets (done)
State: done `a4ff0e3`, PR 1. solo.md and the core.md bullets, by an Opus subagent.
The operating model above; core.md gets "Optimize for the Owner's time",
"Size the ask", the monorepo default, and the rewritten Queue sessions,
approval, walk and merge bullets; Cursor rule regenerated.

#### ✅ s2 - [exec] Apply conflicts 1-23 to the standards files (done)
State: done `632a36b`, PR 1. Conflicts 1-22 across the standards; 23 went to the walk (D13).
Link back to solo.md rather than restating it.

#### ✅ s3 - [fast] Docs map and validation (done)
State: done `4bb8396`, PR 1. The docs map, by a Haiku subagent; review fixes `d77c02c`.
standards/README.md, plugins/README.md examples, README.md, `make -C agents
-j4 -O validate test`.

### ✅ m2 - Orchestrator and walk (done)

#### ✅ s1 - [xdeep] Redesign `personal-plan-orchestrate` around the milestone file (done)
State: done `db01951`, PR 2. The skill rebuilt around this file, by a Fable xhigh subagent.
The worth-orchestrating call, per-wave choice (self, subagent, child session),
worktree per unit, start and crash-resume from the file, the per-PR Sonnet
driver, review layers, check-in walk, child checks at each wake, child
archive, merge-train's rubric folded in.

#### ✅ s2 - [exec] Scripts and tests (done)
State: done `bb0aae8`, PR 2. `merge_gate.py` with 49 tests, `plan_state.py` as the file parser, the gate-era scripts deleted.
Every orchestrate script that encodes today's gates (`plan_state.py`,
`wave_end.py`, `worker_guard`, `reviewer_guard`, `orchestrate_gate`,
`check_wave`, `cost_table`, `token_tally`): keep, change or delete each, with
tests. Add the merge-gate script (path risk floor, GitHub facts, deploy
check) with a test per refusal.

#### ✅ s3 - [exec] `personal-walk` (done)
State: done `fef4d8f`, PR 2. `personal-walk`; the codebase review walks itself, no card.
Rename and generalize review-walk; `personal-codebase-review` calls it.

#### ✅ s4 - [deep] `personal-plan` (done)
State: done `efcddc0`, PR 2. The planning entry skill, by an Opus subagent.
The entry skill: spec with milestones, tier tags through
`personal-plan-tag-tiers`, the Owner's review, the Execute or Orchestrate
call, "Start the orchestrator now?", the fresh session, then 🏁.

#### ✅ s5 - [exec] Retire what's folded in (done)
State: done `459c574`, PR 2. model-tiers, merge-train and plan-markers.md gone; ship-pr's baton stripped.
Delete `personal-plan-model-tiers` and `personal-merge-train` (and
`personal-plan-segment` if unused); strip ship-pr's baton and recheck paths;
`card_guard.py` if it only served session-per-PR; plugin README rows.

#### ✅ s6 - [exec] Align the skills m1's standards contradict (done)
State: done `a1fc94c`, PR 2. tag-tiers, ship-pr and the Copilot template aligned; review fixes `56f5c9e`.
Follow-up from m1 (D5): `personal-plan-tag-tiers`' mode ladder and
ultracode rule, `personal-ship-pr`'s "Pause after each step" citation and
merge text, `personal-repo-baseline`'s Copilot security line (conflict 14).

### ✅ m3 - Repo shape (done)

#### ✅ s1 - [exec] `personal-new-project` scaffolds a monorepo (done)
State: done `2547b50`, PR 3. Repo shape first, a per-language workspace layout, a runbook template.
Workspace layout per language, import-clean `oss/` packages, and a short
runbook for the day CI time hurts (affected-only CI) and the day a package
goes public (subtree split or Copybara).

### ⬜ m4 - Follow-ups from the run

#### ✅ s1 - [exec] Allowlist the root's calls (C1) (done)
State: done `cd02d2c`, PR 5. The MCP half: create_session, archive_session and the wake tools allowlisted; a test pins the raw merge routes off (D29).
`agents/allowlists/`: `create_session`, `archive_session`, scheduled
wakes, and exactly the Bash command `merge_gate.py --merge`; raw merge
tools keep prompting. Tests per the allowlist suite. `[security]`.

#### ✅ s2 - [exec] A hook that keeps a session's title on its status (done)
State: done `f6c4056`, PR 5. The Stop hook that keeps a session's title on its status; review fix `56e3c15`.
Deviation 19, C10. Where a session can be renamed, a Stop hook compares
the emoji of the turn's last status line with the title's, and when they
differ, or the title was never set, it blocks the stop once with the
retitle to make. Covers every session, root or not.

#### ✅ s3 - [exec] Close the worker guard's gaps (C7) (done)
State: done `82c2529`, PR 5. `disallowedTools` on plan-worker (34 names, `891fcb5`) and about 25 Bash bypasses closed; review fixes `ac202f7`, `c351084`, `86312e6`.
`disallowedTools` on `plan-worker` first (`merge_pull_request`,
`push_files`, auto-merge, session and subagent tools), then the Bash
pattern fixes (quoted words, `--git-dir`, registry options), each with a
test. `[security]`.

#### ✅ s7 - [exec] An exact-parse allow hook for the root's merge command (C11) (done)
State: done `466e348`, PR 5. merge_allow.py: the exact-parse allow for the root's merge command (`5056969`).
A plugin PreToolUse hook on Bash allows only `python3 -I <this plugin's merge_gate.py> --repo <owner/repo> --pr <digits> --merge`, parsed by words after refusing shell syntax; anything else gets no output, never a deny. A test per refused form (D30).

#### ✅ s8 - [exec] r3 gate fixes (done)
State: done `595279b`, PR 4. r3.f2, f3, f6, f7, f20, f24 (`5b2084b`, `28b02c0`, `88d7dfc`).
r3.f2, f3, f6, f7, f24 (D31).

#### ✅ s9 - [exec] r3 script and test fixes (done)
State: done `6d66168`, PR 5. r3.f13, f21, f22, f23 (`b3115c4`, `96ce483`, `bfad870`).
r3.f13, f21, f22, f23 (D31).

#### ✅ s10 - [exec] r3 prose, runbook and scaffold fixes (done)
State: done `67f26ca`, PR 6. r3.f4, f10-f12, f14-f19, f25; f20 moved to PR 4. Review fixes `53c6471`, `eea1cda`, `bcd124f`.
r3.f4, f10-f12, f14-f20, f25 (D31).

#### ✅ s11 - [exec] The "handed to" line as a standard (done)
State: done `e084e5c`, PR 6. The "handed to" line in core.md and ship-pr "Status".
core.md "Say where a session stands", ship-pr "Status", session-handover.md; personal-plan cites it (D33).

#### ✅ s12 - [exec] The approved plan merges to main before its run starts (C17) (done)
State: done `f8243c9`, PR 6. The approved plan merges before its run starts: solo.md, personal-plan, start.md, prs.md.
solo.md "The milestone file" and "Execution starts fresh", personal-plan step 6, orchestrate start.md and prs.md, documentation.md (D34).

#### ✅ s13 - [fast] Prose follow-ups from PR 6 (done)
State: done `82a3e94`, PR 7. solo.md "Sizing the ask" waits for the spec PR's merge; "baton" out of solo.md and plan-execution.md; workers no longer fan out to subagents. session-handover.md moved to PR 8 (D49).
solo.md "Sizing the ask" gets the merge wait; "baton" out of session-handover.md, plan-execution.md and solo.md; plan-models.md's Opus row loses "reviews"; `standards/secrets/` links stay inside `standards/`; solo.md, plan-models.md, plan-execution.md and git.md stop saying a worker may fan out to subagents (PR 5 disallowed it, D38).

#### ✅ s16 - [exec] Compact points for long runs (done)
State: done `deee541`, PR 7. The /compact prompt at a check-in walk's close over about 150k; waiting.md "Compaction" says when and who.
solo.md "Sessions and worktrees", orchestrate checkin.md (the walk's close names the /compact prompt over about 150k) and waiting.md "Compaction" (when, and who runs it); session-handover.md cross-reference if needed (D47 A).

#### ✅ s17 - [deep] Fold finished milestones into a history file (done)
State: done `1165b18`, PR 9. The fold's format in file.md and checkin.md "The fold" (`30fc0e7`); plan_state.py and orchestrate_check.py read a folded file (`9db0d47`); README (`1165b18`).
file.md (the format and the fold), checkin.md (when to fold), `specs/<topic>-history.md` beside the spec, ids global; plan_state.py, merge_gate.py, walk_state.py and orchestrate_check.py tolerate a folded milestone and keep a merged PR's row the gate needs; tests with a folded fixture; the file's size bounded by its open milestones (D47 B).

#### ✅ s18 - [deep] A lighter floor for prose in a carve-out repo (done)
State: done `2c4cfb6`, PR 9. Review fixes `1f688d5`, `da07205`, `4d021a8`, `6a6cf46`, `d459f77` (a rename into SKILL.md, symlink and missing-patch refusal restored, plan-models.md and templates back on the floor).
merge_gate.py and its tests, scripts.md's floor table, solo.md "PRs and merges": with `Merge prose rules: yes`, auth-name matching skips Markdown; agent-rule Markdown carves out whole; enforcement code, `SKILL.md` frontmatter (read at the PR head) and AGENTS.md stay on the floor. A test per class (D50).

#### ✅ s19 - [fast] Five more tools off the worker's list (done)
State: done `9ca3b03`, PR 9 (`ecf50ae`, `c38754c`, `9ca3b03`); D66 `7259dca` (runbook clause restored), D67 `2a4ca35`.
plan-worker.md's `disallowedTools` gains `add_repo`, `subscribe_pr_activity`, `watch_url`, `create_environment`, `update_environment`, with its test; agents/tests/test-doctor.sh asserts node is a warning (D52); agents/runbook.md drops "or the title was never set" (D58), reverted by D66; `unsubscribe_pr_activity` and `unwatch_url` too, and the body's tool categories (D67).

#### ✅ s20 - [exec] Prose from the main review's decisions (done)
State: done `3e9bc5a`, PR 10. History file in prs.md and maintaining.md's worker list (`76f09f4`); personal-walk (`31ef789`); Execute runs unpaused (`c807be6`, `3e9bc5a`); briefs.md row and checkin.md cue (`f1be247`); plan-tagging modes (`f2d7cf6`); open questions through the walk (`f9e1275`); runbook threshold (`3bde5e1`); personal-core.mdc (`7eb5d6b`); README (`823d908`).
Also (D68): prs.md says the closing PR carries `<topic>-history.md`; personal-walk SKILL.md and reference.md name the history file; plugins/maintaining.md's worker categories (about lines 64-71) name the environment and PR-watch tools. core.md "Wait for approval" and plan-execution.md: an Execute session runs without pausing (D57, r3.f1); briefs.md "Messages to a child" gains a row for a running-step change; checkin.md's 150k cue says the root reads its context size from `get_session` (D58); plan-tagging.md's mode table maps to Execute or Orchestrate, the three-mode table kept for tag-tiers on its own (D61, r3.f5); personal-plan routes open questions through personal-walk (D62, r3.f8); the runbook rule is three or more commands, a start-and-watch pair counting as one, in core.md, documentation.md and personal-owner-runbook (D63, r3.f9).

#### ✅ s21 - [deep] Fix r4's findings (done)
State: done `9a1a07a`, PR 11. f1 `36639c0`, f2 `2f8a337`, f3 `841fd1c`, f4 `9ce95f4`, f5 `07571a2`, f6 `3955cc2` `3e3b590`, f7 `9d5e41d` (D78), f8-f21 `823066c`..`b4bf44a`; three /code-review rounds' fixes `ecc8f0c`..`9a1a07a`.
Every r4 finding; f7 as D78 settles it (Execute for any direct-sized or one-PR plan, subagents at its own call); from specs/reviews/2026-12-07-r4-incremental-findings.md: the worker guard reads `merge_gate.py --merge` through pathed interpreters, `-m`, launchers and stdin (f1); one write-tool list feeds a PreToolUse hook on every `mcp__*` server and orchestrate_check (f6); the auth floor's missing stems (f2); pnpm `-w` (f3); the title guard's always-on trace comes out, which removes f4's trim (D76); the runbook page's save and tick bugs (f5, f13); the prose drift (f8-f12); the untested paths and silent skips (f14-f21). Each fix with its test (D75).

#### ✅ s14 - [exec] Run-handle session titles (done)
State: done `213254e`, PR 8. Titles by handle, status first, tier last; an optional `Handle:` header line (`7e46617`); the title hook reads titles from get_session results and writes a trace line per run (`337ed98`); D45's two edits (`9cf3e05`); D49's session-handover.md edits (`d427d56`). Review fixes `bac06ed`.
core.md "Say where a session stands" (then the Cursor rule), session-handover.md (tier position), orchestrate briefs.md, start.md, file.md "Header" (a `Handle:` line; plan_state.py parses it), adapters/claude-code.md, title_guard.py (rewrite only the leading emoji), card_guard.py if it checks position; tests: a status change on `⏳ plover: x [deep]` keeps `plover: x [deep]`, card_guard accepts a trailing tier (D41).

#### ✅ s15 - [exec] `personal-plan-change` and the root's intake (done)
State: done `ba9a439`, PR 8. `personal-plan-change` (`d02a129`), orchestrate changes.md (`02e2a05`), a solo.md line (`d230c2b`), the docs map.
The skill (discussion side, as D42 says), personal-plan-orchestrate `changes.md` linked from its SKILL.md, one line in solo.md "When it involves the Owner", the docs map (`## personal-plan-change` in plugins/personal/README.md, its row in plugins/README.md "Skills"); `make -C agents -j4 -O validate test` green (D42).

#### ✅ s4 - [exec] OSS starts in its own repo (C5) (done)
State: done `55974f7`, PR 6. OSS in its own repo: solo.md, core.md, architecture.md, personal-new-project.
solo.md "Repos: monorepo by default" and core.md "One repo per product":
OSS is its own repo from day one, consumed by the commercial repo as a
published package (the nowline pattern); drop "a package that may go
public lives in the monorepo"; a two-line note for an unplanned carve-out
(`git subtree split` into its own repo). `personal-new-project`: remove
`oss/`, `check-oss`, the import-clean table and the runbook's carve-out
half; point new OSS at its own scaffold.

#### ✅ s5 - [exec] Write the `Merge deploys:` line (C9) (done)
State: done `532919c`, PR 6. repo-baseline and new-project ask for the `Merge deploys:` line; the runbook digest mentions gone.
`personal-repo-baseline` and `personal-new-project` ask the Owner for the
value per repo and write it, never guessing (this repo's own line is in
m4.s6, D25). Fold in the cosmetic fix: #196's runbook template and
`specs/owner-runbook.md` stop mentioning the merge-train digest.

#### ✅ s6 - [deep] Root-mergeable prose rules in this repo (C9) (done)
State: done `1c784da`, PR 4. The carve-out (`Merge prose rules: yes`), this repo at `Merge deploys: dev`, docs (`0033122`); four review rounds, last `ce53f16`; gate suite 143 tests.
A per-repo opt-in in `merge_gate.py`: prose rules (standards and skills'
Markdown, core.md) clear at `[skim]`/`[check]` with green CI; the gate
itself, hooks, guards, `agents/allowlists/`, `.claude/` settings, CI and
`AGENTS.md` (it holds the merge setting) stay on the floor. A test per
path class. This repo's `AGENTS.md` gets `Merge deploys: dev` and the
opt-in (D25). `[security]`; changes the gate's "a repo can't lower it"
contract, so `[study]`.

## Open questions

- **Q1. Root merges.** Answered: yes for low-risk milestone PRs.
- **Q2. The infrastructure repo.** Answered: as planned today. The
  infrastructure repo holds the org and the projects; release-relevant
  resources inside a project (tables and the like) live in the product
  monorepo.

## Sources

- Anthropic, Building effective agents: https://www.anthropic.com/engineering/building-effective-agents
- Anthropic, multi-agent research system: https://www.anthropic.com/engineering/multi-agent-research-system
- Anthropic, harness design for long-running apps: https://anthropic.com/engineering/harness-design-long-running-apps
- Anthropic, effective harnesses for long-running agents: https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents
- Claude Code workflows: https://code.claude.com/docs/en/workflows ; agent teams: https://code.claude.com/docs/en/agent-teams
- OpenAI ExecPlans: https://developers.openai.com/cookbook/articles/codex_exec_plans
- Factory Missions: https://factory.com/news/missions-architecture
- Cursor, scaling agents: https://cursor.com/blog/scaling-agents
- Vercel, 58% of PRs merge without human review: https://vercel.com/blog/58-percent-of-prs-in-our-largest-monorepo-merge-without-human-review
- Willison, parallel coding agents: https://simonwillison.net/2025/Oct/5/parallel-coding-agents/
- Hashimoto, my AI adoption journey: https://mitchellh.com/writing/my-ai-adoption-journey
- Every, compound engineering: https://every.to/guides/compound-engineering
- Rootly on small agentic PRs: https://infoq.com/news/2026/08/rootly-small-pr-agentic-ai/
- Monorepo and agents: https://nx.dev/blog/the-effect-of-monorepos-on-the-effectiveness-of-ai-agents ; https://leaddev.com/technical-direction/infinite-agent-code-is-coming-to-break-your-monorepos
- Copybara hub and spoke: https://dagster.io/blog/monorepos-the-hub-and-spoke-model-and-copybara
