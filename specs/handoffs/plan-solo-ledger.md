# Plan: the n=1 operating model

Status: proposed, waiting on the Owner's go and the open questions at the end.

Supersedes the first draft (security controls scaled to headcount), which
misread the ask. What survives of it is one section, "Security in reviews and
plans", below.

## Goal

One human, many agents. The scarce resource is the Owner's attention, not
tokens. The standards should:

- Hand a reviewed plan to one root orchestrator that runs for hours without
  the Owner, in parallel where it can.
- Batch everything that needs the Owner into check-ins, and keep going on
  anything easy to revert or rework, flagging it for discussion at the next
  check-in.
- Keep the plan's state in one place the Owner can read: the milestone
  markdown in the repo, updated by the orchestrator as it goes.
- Prefer one repo, so the agent has one context, one CI and one AGENTS.md.

## Why today's model costs the Owner time

The m6.2 run on lolay/nowline-commercial (21 PRs) ran as one cloud session per
PR, each `Ship #N` session starting the next on merge. Around 20 sessions,
most ending 📌 because a child was still running, decisions spread across
them ("live check on yjs.nowline.dev is yours", "cold-write timing left for
you", a 🛑 on a flaky test in a side session), and a merge per PR. The
digest lived in the planning session, not at the root of anything the Owner
looks at.

That shape came from `GaryRudolph/public#150` ("Hand work over by PR, start
sessions first"), which made the PR the unit of handoff. It fixed real
problems (cards on the wrong model, sessions idling on large contexts) but
traded them for session sprawl and a merge-per-PR human loop.
[Postmortem numbers to fold in when the run analysis lands.]

## What the field does (research summary, sources at the end)

- **One orchestrator, fresh workers, separate validators.** Anthropic's
  research system (Opus lead, Sonnet workers), Factory Missions (validation
  contract first, fresh worker per feature, fresh validator per milestone,
  human pulled in only when blocked), Cursor (hierarchical planners and
  isolated workers beat flat coordination; a dedicated integrator role was a
  bottleneck). Generator and evaluator must differ: agents approve their own
  work.
- **A living plan file.** OpenAI's ExecPlan: Progress, Surprises &
  Discoveries, Decision Log, Outcomes, each milestone independently
  verifiable; Codex runs 7+ hours from one plan this way.
- **Risk-tiered merging.** Vercel: an LLM labels PRs LOW/HIGH, HIGH (auth,
  payments, infra, security) goes to a human; 58% merge with no human review,
  zero reverts in the silent phase.
- **Review bandwidth is the bottleneck** (Willison). Fewer, larger, plan-backed
  review units beat many small ones; agent-made stacks read worse than one
  coherent change (Rootly).
- **Interrupts are expensive** (Hashimoto: notifications off). Batch.
- **Monorepo for agents**: no repo "context wall", atomic cross-cutting
  changes. Cost is CI volume, solved with affected-only CI (path filters,
  Go/uv workspaces, Turborepo `--affected`). OSS pieces stay import-clean
  packages and publish by `git subtree split` or Copybara.
- **Budget the meta-work.** Gas Town burned down partly because agents kept
  improving the orchestrator instead of shipping.

## The model

### 1. Repos: monorepo by default

A product is one repo: services, apps, web, infra-as-code for its projects,
specs. Exceptions, each a repo of its own:

- The public half of open core.
- A narrowly targeted OSS library (`investigo-swift`).
- The organization's infrastructure repo (privileged CI identities, the
  org foundation): see open question Q2.

A package that may go public later lives in the monorepo as a self-contained
package with no imports into private code, so the split is mechanical.
CI runs affected-only from day one.

### 2. The milestone file is the plan, the digest and the inbox

The spec's milestone markdown (`specs/<topic>.md`, `### m{N}` / `#### s{N}`)
is what the Owner reviews before execution and what they read during it. The
root orchestrator keeps it current, committed and pushed at each step:

- **Status line** at the top: where the run is, what's running, what's next,
  and whether anything needs the Owner.
- **Per step**: its tier tag, state (`todo`, `running`, `parked`, `done`),
  commit or PR, one line on what landed. Done or not done is never a
  question.
- **Merge order**: the open PRs in the order to merge them, each with its
  review tier and whether it's ready, so the Owner merges top to bottom.
- **Decision log**: every call the orchestrator made that the plan didn't,
  marked `reversible` or `one-way`, with how to undo a reversible one.
- **Deviations**: where reality differed from the plan and what changed.
- **Owner queue**: the batched items for the next check-in, lettered, each
  with a recommendation.

This replaces the set digest, the per-session handoffs and the queue lines for
plan work: the single source of truth for the plan's status, live, at the
root, on GitHub, readable from a phone. Child sessions write only through the
root, so it never disagrees with itself. Tiering, review levels, the review
guide and ship-pr's loop apply as the standards already define them; this
changes who runs them and where their results land, not the rules.

### 3. One root orchestrator per plan

`personal-plan-orchestrate`, back to its original shape: it reads the
reviewed plan, sets up the milestones, executes, updates the milestone file as
it goes, and checks in only when it needs the Owner.

- **Workers**: subagents or a workflow per step on the tier's model, fresh
  context each, scope and acceptance criteria from the plan.
- **Validators**: a fresh reviewer per step or wave that didn't write the
  code, and a fresh milestone review before each check-in (this absorbs the
  milestone review gate: no separate review card, no walk card).
- **Sub-orchestrators**: child sessions only for genuinely parallel tracks
  (another working directory, an independent milestone). Each reports into the
  root's milestone file, and the root archives the children it created once
  they're done. No baton chains.
- **Context**: state lives in the milestone file, so the root compacts freely,
  and when it gets large it starts its own successor with a handoff and
  archives itself after the successor confirms. The Owner is never asked to
  shepherd a session.
- **Models**: the root picks per unit from the tier table; the Owner never
  sets a model on a card.
- **Budget**: a token budget per milestone in the plan; crossing it is a
  check-in item, not a stop. Work on the orchestrator itself is out of scope
  for a run.

### 4. When it stops for the Owner

Approving the plan is approving its execution. After that:

- **Reversible or reworkable: continue.** Pick the recommended option, log it
  in the decision log as `reversible`, put it in the Owner queue as a
  discussion item.
- **Stop the line** (park that step, keep working on everything else) for:
  one-way actions (prod apply or deploy, deleting data, sending to people,
  spending money, a public contract other people already consume), a security
  boundary decision, or a failure it can't attribute.
- **Check in** at each milestone boundary, or when every remaining step is
  parked. One message: what landed, deviations, decisions taken, the lettered
  queue with recommendations, cost against budget, the next milestone. The
  Owner answers the batch in one reply.
- Fail-closed still holds for check-in questions: no answer is no answer.

### 5. PRs: one per milestone

- Steps commit to the milestone's branch; each step's validator reviews its
  commits. One PR per milestone, with the review guide and the draft-round
  `/code-review` at the milestone's tier. The Owner merges at the check-in.
- A milestone too big to review as one PR is split into milestones at plan
  time, not stacked at run time. Stacked PRs stay the fallback when a later
  milestone must build on an unmerged one and the Owner is away.
- A milestone that needs a deploy to dev to validate (live checks) ends at
  that point, so the merge and the check land together.
- See Q1 for agent auto-merge of low-risk PRs.

### 6. Security in reviews and plans

Product security stays as written. Code-access and build hardening (required
approvals, CODEOWNERS, signed commits, provenance, extra trust pools) isn't a
finding at n=1 unless a change closes off the path to adding it later: such a
finding is declined in one line naming its trigger (a second human with write
access, a customer asking). Plans don't add those controls before their
trigger.

## Conflicts with the current rules

| # | Rule | Change |
|---|------|--------|
| 1 | core.md "Queue sessions" (the PR is the unit of handoff; a session per PR) | One root orchestrator per plan; child sessions only for parallel tracks; cards for out-of-plan follow-ups only |
| 2 | plan-tagging.md "Execution recommendation", the `a session per PR` mode and ladder | Drop the mode; a multi-PR plan runs under orchestrate |
| 3 | session-handover.md: set digest, baton pass, queue lines, "coordinators end after starting what they can" | Plan state moves to the milestone file; baton pass kept only for one-off follow-ups |
| 4 | core.md "Wait for approval", "Pause after each step"; plan-execution.md "STOP gate semantics" (per-gate approval, unattended only by an exact kickoff answer) | A reviewed plan's go is the run's approval; stops are check-ins and stop-the-line items; reversible work continues and is flagged |
| 5 | core.md "Take a finished change from draft PR to merge-ready" per PR; `personal-ship-pr` per session | Runs once per milestone PR, inside the root |
| 6 | core.md "Walk review outcomes one item at a time" | Findings come batched in the check-in; a walk only when the Owner asks for one |
| 7 | plan-execution.md "Review gate" (a separate review card, then a walk card, between milestones) | The root runs a fresh milestone review before each check-in |
| 8 | `personal-ship-pr` "a session never archives itself"; the Owner archives | The root archives sessions it created; the Owner archives only the root |
| 9 | core.md "Say where a session stands": status in every session's title | Only the root carries the plan's status; its title points at the milestone file |
| 10 | architecture.md "Starting New Projects", `personal-new-project`: no repo-shape rule | Monorepo by default, the exceptions above, affected-only CI, import-clean OSS packages |
| 11 | codebase-review.md "Estates", secrets estate as the shared-value home, session-handover "one session per repo" | Estates become the exception (open core + its OSS); secrets default to the repo's own `secrets/` |
| 12 | `personal-merge-train` digest and cars | Keep for unplanned fix sets, but its digest takes the milestone file's shape |
| 13 | review-agent.md: every `[security]` finding waits for the Owner; Copilot template "security issues are always blocking" | Scope to product security and closed tightening paths (section 6) |
| 14 | plan-tokens.md / plan-cost.md bookkeeping (Token log, Cost table, cost guard stop) | Keep the budget line per milestone; crossing it is a check-in item, not a stop; drop what nobody reads |

Not changing: tier tags and the model picker, explicit CLI identity, task
branch rules, agents never merge to main or apply without the Owner (unless
Q1 says otherwise), the review guide.

## Steps

### m1 - Standards

#### s1 - [deep] Write `standards/solo.md` and the core.md bullets
The model above as standards text; core.md gets "Optimize for the Owner's
time" and the monorepo default; Cursor rule regenerated.

#### s2 - [exec] Apply conflicts 1-14 to the standards files
Link back to solo.md rather than restating it.

#### s3 - [fast] Docs map and validation
standards/README.md, plugins/README.md examples, README.md "A day with it",
`make -C agents -j4 -O validate test`.

### m2 - Orchestrator

#### s1 - [deep] Rework `personal-plan-orchestrate` around the milestone file
Kickoff reads the reviewed spec; status, decision log, deviations and Owner
queue written there; check-in at milestone boundaries; reversible-continue
rule; stop-the-line list; one PR per milestone through ship-pr; child sessions
for parallel tracks; archive children; self-successor on large context.

#### s2 - [exec] Update `plan_state.py` / `wave_end.py` and their tests
Drop the per-gate stops the new model doesn't have; parse the new sections.

#### s3 - [exec] Retire the session-per-PR paths
`personal-ship-pr` baton pass and self-archive, session-handover queue lines
for plan work, `card_guard.py` if it only serves that.

### m3 - Repo shape

#### s1 - [exec] `personal-new-project` scaffolds a monorepo
Workspace layout per language, affected-only CI, an `oss/` convention for
import-clean packages, carve-out runbook (subtree split, Copybara).

Each milestone is one PR, run under the new model from m2 onward.

## Open questions

- **Q1. Agent merges.** Should the root merge a milestone PR itself when its
  tier is `[skim]`/`[check]`, CI is green, the validator passed and it holds no
  stop-the-line item, leaving `[study]` milestones for you? Recommendation:
  not yet. Run m2's model with you merging once per milestone, and turn on
  tiered auto-merge after a few clean runs.
- **Q2. The infrastructure repo.** Keep `lolay/infrastructure` separate
  (privileged CI identities, org-wide blast radius) as a third exception, or
  fold a product's infra into its monorepo? Recommendation: keep the org repo
  separate; product-project Terraform that doesn't touch the org can live in
  the product monorepo.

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
