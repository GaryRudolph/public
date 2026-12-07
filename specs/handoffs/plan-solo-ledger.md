# Plan: the n=1 operating model

Status: in review with the Owner. Q1 and Q2 answered; STOP-and-swap dropped.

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
- **Main catches up at each check-in.** The root merges the run branch's spec
  changes to the default branch as a docs-only `[skip]` PR it merges itself,
  so main's spec matches reality at every check-in and at the end. Before
  the run's last PR is marked done, the run branch is deleted.

Invoking the orchestrator on the spec starts the run, or resumes it from this
file in a fresh session: the file says where to start and how to keep going.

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
- **Review in four layers, each once.** The author never judges its own work,
  and no change pays for the same review twice:

  | Layer | Who | What | When it's skipped |
  | --- | --- | --- | --- |
  | Verify | The worker itself | Build, tests, lint, doctor, its acceptance criteria; a fix until green. Checks, not judgment: no review skill | Never |
  | Early review | A fresh reviewer at the unit's tier level | A `[study]` or `[xdeep]` unit that later work builds on, before anything stacks on it | Every other unit: its PR's review covers it |
  | PR review | The harness's `/code-review` in the draft round, at the PR's tier and risk level (review-agent.md), plus `/security-review` for `[security]` and any review a ruleset requests | Every finding gets an outcome; this is the review that gates a root merge | `[skim]`/`[skip]` PRs with no risk tag, as today |
  | Main review | `personal-codebase-review` incremental on the default branch | Cross-PR issues no diff shows; findings become steps or walk items | When every PR since the last one was `[skim]`/`[skip]`; it runs once per check-in, not per PR |

  This absorbs the milestone review gate: no separate review card or walk
  card. Full reviews stay on the Owner's schedule.
- **Children don't start children.** Only the root starts sessions, cards or
  scheduled tasks. A child (or worker) may fan out to subagents inside its own
  unit, but never to another session. Anything it finds beyond its unit (a
  follow-up, a flake fix, a split) comes back in its report as a
  recommendation; the root decides: a new step in the file, an item for the
  walk, or dropped with a reason. The root sees the whole graph, the budget
  and what's touching which files; a child doesn't. This is what stops the
  baton chains.
- **Code conflicts between children.** The root runs in parallel only units
  whose files don't overlap (the plan's Shape section lists them; the root
  checks before launching). When two branches still collide, the root
  resolves a mechanical conflict itself at restack or merge; a semantic one
  becomes a step, never a child's call.
- **Children end and get archived.** The root archives every session it
  created once its work is in the file. No 📌 waiting on `recheck`.
- **Context**: the root compacts freely; when it grows large it starts its own
  successor from the milestone file and archives itself once the successor
  confirms.
- **Waiting cheaply.** Every wake re-reads the root's whole context: cheap
  inside the prompt cache (an hour here; Opus cached input is $0.20/M), full
  price after it ($4/M). So:
  - **No turn without work.** At any wait (CI, a child, the Owner) the root
    updates the file and ends the turn. No polling, no standing-by turns.
  - **Wake only on actionable events.** Drop superseded and cancelled CI runs,
    the root's own ready-for-review echo, and bot comments already handled.
    One subscription per PR, held by the root; no separate watcher sessions.
  - **Long wait, large context: restart small.** Before a wait likely to
    outlast the cache (a check-in, a slow CI, a rate limit) with more than
    about 100k tokens in context, the root makes sure the file holds
    everything and the next wake starts a fresh root from it, instead of
    paying full price to re-read a stale context.
  - **Workers end when their unit ends.** A worker hands its PR or commits to
    the root and ends; an `[xdeep]` or `[deep]` worker never stays alive to
    watch CI. Workers return a short summary, not their transcript, and
    validators read the diffs so the root doesn't.
  - **The health check doesn't wake Opus.** An hourly scheduled Haiku session
    reads the file and the children's state, and pings the root only when a
    child has made no progress for over an hour (rate limit, stuck turn).
  - **The check-in walk runs on the file.** If the root is large when the
    Owner arrives, a fresh root runs the walk from the file's queue.
- **Follow-ups stay inside**: a discovered fix or flake becomes a new step in
  the file, run by the root, never a card outside the set.
- **Budget**: a token budget per milestone; crossing it is a check-in item.
  Changes to the orchestrator itself are out of scope for a run.

### 3. When it involves the Owner

Approving the plan approves the run.

- **Reversible or reworkable: continue.** Take the recommendation, log it,
  queue it for the walk.
- **Stop the line** (park that step, keep working on the rest): one-way actions
  (prod apply or deploy, deleting data, sending to people, spending money, a
  public contract already consumed), a security boundary decision, a failure
  it can't attribute.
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
  ask, the agent sizes it: direct-sized work goes ahead; anything bigger (more
  than one PR, a contract, schema or migration, more than one tier, or work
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

- **PRs are the review record.** One per milestone by default; a milestone may
  open more when its steps read better as separate changes. All are listed in
  the file with their tiers.
- **The root merges a low-risk PR itself** when: review tier `[skim]` or
  `[check]`, no risk tag, CI green, the validator and `/code-review` rounds
  closed with every finding given an outcome, no one-way item, and no
  requested review pending. It records `merged by root` in the file.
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
  time, not the Owner's. A step that depends only on a decision, not code,
  still cuts from the default branch.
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
monorepo import-clean, so the split is mechanical. CI runs affected-only from
day one.

### 7. Security in reviews and plans

Product security stays as written. Code-access and build hardening (required
approvals, CODEOWNERS, signed commits, provenance, extra trust pools) isn't a
finding at n=1 unless a change closes off the path to adding it later; such a
finding is declined naming its trigger (a second human with write access, a
customer asking). Plans don't add those controls before their trigger.

## Conflicts with the current rules

| # | Rule | Change |
|---|------|--------|
| 1 | core.md "Queue sessions" (PR as unit of handoff, session per PR, cards for follow-ups) | One root per plan; children only for independent waves; follow-ups become steps |
| 2 | plan-tagging.md "Execution recommendation", five modes incl. `a session per PR` | One driver choosing per wave (section 2); drop the session-per-PR mode |
| 3 | session-handover.md set digest, baton pass, queue lines, "coordinators end after starting what they can" | State in the milestone file; handover kept only for work outside any plan |
| 4 | core.md "Wait for approval", "Pause after each step"; plan-execution.md STOP gates (per-gate approval, unattended only by exact kickoff answer) | Plan go = run approval; stops are check-ins and stop-the-line items |
| 5 | core.md "Take a finished change… I merge"; `personal-ship-pr` "never merges"; git conventions "merging waits for me" | The root merges low-risk PRs (section 5) |
| 6 | core.md "Walk review outcomes one item at a time" (review-only) | Generalized to `personal-walk`, the check-in's mechanism |
| 7 | plan-execution.md "Review gate" (separate review card and walk card between milestones) | Fresh milestone review inside the root before each check-in |
| 8 | `personal-ship-pr` archive check, 📌 until `recheck`, "a session never archives itself" | The root archives its children; the Owner archives only the root |
| 9 | core.md "Say where a session stands" on every session | The root's status and the file's Status line are what the Owner reads |
| 10 | `personal-plan-model-tiers` (STOP-and-swap), `personal-merge-train` as separate skills | model-tiers deleted with STOP-and-swap; merge-train folded into orchestrate and deleted; plan-markers.md's STOP marker and Kickoff templates go with them |
| 11 | GitHub subscription rule "a job gets one re-run at most" and escalation on flakes | One re-run, then a fix step |
| 12 | architecture.md "Starting New Projects", `personal-new-project` (no repo-shape rule) | Monorepo by default, the exceptions, affected-only CI |
| 13 | codebase-review.md "Estates", secrets estate, "one session per repo" | Estates become the exception (open core + its OSS) |
| 14 | review-agent.md every `[security]` finding waits; Copilot template "security issues are always blocking" | Scoped as in section 7 |
| 15 | plan-tokens.md / plan-cost.md (Token log, Cost table, cost-guard stop) | A budget line per milestone, crossing it is a check-in item; trim what nobody reads |
| 16 | git.md "Stacked PRs" condition 2 (no stacking on a `[study]` PR a person hasn't approved) and core.md "Stack dependent PRs, sparingly" | Inside a run, the root may stack on a `[study]` PR waiting for the Owner; the rework risk is the root's |
| 17 | `personal-plan-orchestrate` parent on Sonnet high with an Opus advisor (`parent sonnet` / `parent opus`) | Root on Opus high; no advisor, no mode switch |
| 18 | core.md / documentation.md "a step's PR marks the step done in its spec, with the PR" | Inside a run, only the root writes the spec, on the run branch; main catches up through the root's docs-only PR at each check-in |
| 19 | No planning entry skill; no sizing rule in core.md | `personal-plan` as the entry, calling `personal-plan-tag-tiers` and handing off to orchestrate; "Size the ask" in core.md |

Not changing: tier tags and the model picker, the review tiers and review
guide, explicit CLI identity, task-branch rules, infrastructure repos' own
merge and apply rules.

## Steps

### m1 - Standards

#### s1 - [deep] Write `standards/solo.md` and the core.md bullets
The operating model above; core.md gets "Optimize for the Owner's time",
"Size the ask", the monorepo default, and the rewritten Queue sessions,
approval, walk and merge bullets; Cursor rule regenerated.

#### s2 - [exec] Apply conflicts 1-19 to the standards files
Link back to solo.md rather than restating it.

#### s3 - [fast] Docs map and validation
standards/README.md, plugins/README.md examples, README.md, `make -C agents
-j4 -O validate test`.

### m2 - Orchestrator and walk

#### s1 - [xdeep] Redesign `personal-plan-orchestrate` around the milestone file
The worth-orchestrating call, per-wave choice (self, subagent, child session), start/resume
from the file, validators, check-in, root merges, child archive, health check,
successor on large context, merge-train's rubric folded in.

#### s2 - [exec] Scripts and tests
`plan_state.py`, `wave_end.py` and their tests for the new sections and the
gates that remain.

#### s3 - [exec] `personal-walk`
Rename and generalize review-walk; `personal-codebase-review` calls it.

#### s4 - [deep] `personal-plan`
The entry skill: spec with milestones, tier tags through
`personal-plan-tag-tiers`, the Owner's review, the Execute or Orchestrate
call, "Start the orchestrator now?", the fresh session, then 🏁.

#### s5 - [exec] Retire what's folded in
Delete `personal-plan-model-tiers` and `personal-merge-train` (and
`personal-plan-segment` if unused); strip ship-pr's baton and recheck paths;
`card_guard.py` if it only served session-per-PR; plugin README rows.

### m3 - Repo shape

#### s1 - [exec] `personal-new-project` scaffolds a monorepo
Workspace layout per language, affected-only CI, import-clean `oss/`
packages, carve-out runbook.

Each milestone is one PR. m1 runs here; m2 and m3 run under the new model once
m2 lands, which is also its first test.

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
