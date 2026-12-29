# Solo operating model

How one person, the Owner, runs work with many agents. The Owner's attention is the scarce resource: review bandwidth and interruptions limit a day, not tokens or agents. So agents spend tokens where they save the Owner a turn and stay frugal everywhere else: the cheapest model that can do the unit, fresh small contexts over long ones, no duplicate watchers or wakes on stale events, and no re-reading what a file already records.

A **run** is an approved plan executed from its milestone file by one **root** session. The root starts **children** (other sessions) and **workers** (subagents or workflows inside a session); a **driver** is the child that carries one PR to merge-ready. Outside a run, core.md and [session-handover.md](session-handover.md) apply as written. Inside one, this file wins where they differ.

## The milestone file

The spec's milestone markdown (`specs/<topic>.md` with `### m{N}` and `#### s{N}`, [documentation.md](documentation.md#implementation-milestones)) is the run's one source of truth. The Owner reviews it before the run and reads it during it. It holds:

- **Status line**: where the run is, what's running, what's next, whether the Owner is needed, and the root session's link. The Owner reads this, not each session's status line.
- **Steps**: tier tag, state (`todo`, `running`, `parked`, `done`), commit, and one line on what landed.
- **PRs**: every PR the plan made, merged or open, in merge order (the bottom of each stack first), each with its review tier, risk tags, state (`draft`, `ready`, `merged by root`, `merged`) and steps. Reviewing the work means opening these.
- **Decision log**: every call the plan didn't make, `reversible` or `one-way`, with how to undo a reversible one and the PR it landed in.
- **Deviations**: where reality differed from the plan, and what changed.
- **Check-in queue**: the items for the next walk, each with a recommendation.
- **Budget**: one token budget for the run, in the header.

At a check-in, finished milestones' bodies, settled decisions, deviations and answered items move to `specs/<topic>-history.md` beside it (`personal-plan-orchestrate` file.md "Folding a finished milestone"), and ids stay global across the two.

**One writer, one branch.** The file is the hottest file in a run, so:

- **Only the root writes it.** Workers and children report to the root (a subagent's return, a child's message) and the root applies the report. One writer means no conflicts on it.
- **It lives on the run branch** (`<prefix>/<handle>/plan`, or the branch the harness assigned the root), pushed at every change. It is cut fresh from the default branch, which already holds the approved spec (below). The Status line and every check-in link it at a stable GitHub URL. Code PRs never touch the spec, so they never conflict with it or with each other over it.
- **The approved plan merges to `main` before its run starts.** The planning session opens a PR with the approved spec on its own task branch and the Owner merges it; only then does the run start, on a run branch cut fresh from the default branch. The run's closing PR carries only what the run changed to the spec (Status, State lines, PRs, Decision log, Deviations, check-in queue) and the fold: finished milestones shrink to a line per step, their bodies in `specs/<topic>-history.md`. The run branch opens no PR before the closing one: a branch whose PR merged becomes shared, and a catch-up PR per check-in would conflict on the Status line every time.
- **The file records the root.** It names the run branch and the root session's id, so a resumed root and any child find the live copy, not main's, which stays at the approved version until the closing PR. A resume prompt names the run branch.

Invoking the orchestrator on the file starts the run, or resumes it in a fresh session after a crash: the file says where to start and how to keep going.

## Execution starts fresh

Planning and refinement bloat a context, so the session that refined the plan doesn't run it. For an Orchestrate plan, that session opens a PR with the approved spec on its own task branch, and the Owner's merge approves it and starts the run ([the milestone file](#the-milestone-file)); an Execute plan has no spec PR, and the Owner's yes in chat approves and starts it. Then it hands execution to one standalone session: a `create_session` child where the harness has one, else a card whose `tldr` names the model. The prompt is the header (repos, model, effort; [session-handover.md](session-handover.md#header-preflight-and-model)) and one line, `Orchestrate specs/<topic>.md` or, for a plan too small to orchestrate, `Execute specs/<topic>.md`. Everything else comes from the file. The planning session then marks itself 🏁 and ends. A run has no set digest, per-session handoffs or queue lines.

**Execute or orchestrate.** The planning session makes this call when the plan is approved. A plan small enough for one session (direct-sized by [Driver fit](plan-tagging.md#driver-fit), or landing as one PR, whatever its tiers: [Execution recommendation](plan-tagging.md#execution-recommendation)'s rules 1, 3 and 4) gets `Execute`: one session, on the [model picker](plan-models.md#model-picker) row of the plan's highest tier, which the header names, works the steps in order and keeps the spec's step markers current, with no milestone bookkeeping beyond that. The session may use a subagent if it decides to; nothing in the plan or the prompt steers it either way. Its spec stays on the task branch it works on and reaches `main` with its one PR, so there is no spec PR to wait for. Anything bigger gets `Orchestrate`, and the root decides per wave.

## How the root runs a wave

| Wave | The root |
| --- | --- |
| Small, or on the root's own tier | Does the work itself |
| Another tier, sequential | Sends it to a subagent or workflow on that tier's model, in a fresh context |
| Independent of the rest (another directory, an independent milestone) | Starts a child session on the tier's model, reporting into the root's file |

On a harness that can't set a model per subagent, workers run on the root's model and the file records it. Nothing stops for a human model swap.

**The root runs on Opus at high effort** ([Model picker](plan-models.md#model-picker)). Its work is judgment (reversible or one-way, merge or wait, stack or park, deviations, walk recommendations), and its mistakes land on the Owner. Its context stays small because state lives in the file and scripts do the bookkeeping, so its premium over Sonnet is a small share of a run; workers carry the volume on their tiers' models. It needs no advisor subagent. `personal-plan-tag-tiers` tags the steps, and the tiers are defined there and in [plan-tagging.md](plan-tagging.md), nowhere else.

### Review in three layers, each once

The author never judges its own work, and no change pays for the same review twice.

| Layer | Who | What | Skipped when |
| --- | --- | --- | --- |
| Verify | The worker itself | Build, tests, lint, doctor and its acceptance criteria, fixed until green. Checks, not judgment: no review skill | Never |
| PR review | The harness's `/code-review` in the draft round, at the PR's tier and risk level ([review-agent.md](review-agent.md#agent-reviews-on-a-pr)), plus `/security-review` for `[security]` and any review a ruleset requests | Every finding gets an outcome. This is the review that gates a root merge | The PR is `[skim]` or `[skip]` with no risk tag |
| Main review | `personal-codebase-review`, incremental on the default branch ([codebase-review.md](codebase-review.md)) | Cross-PR issues no diff shows; findings become steps or walk items | Every PR since the last one was `[skim]` or `[skip]`. It runs once per check-in, not per PR |

A `[study]` or `[xdeep]` PR finishes its PR review before anything stacks on it. The main review replaces the separate review and walk cards between milestones; full reviews stay on the Owner's schedule.

### Sessions and worktrees

- **Children don't start children.** Only the root starts sessions, cards or scheduled tasks. A driver may fan out to subagents inside its own unit, a worker may not, and neither starts another session. A child or worker that finds anything beyond its unit (a follow-up, a flake fix, a split) comes back in its report as a recommendation, and the root decides: a new step in the file, a walk item, or dropped with a reason. The root sees the whole graph, the budget and which unit touches which files; a child doesn't. This is what stops a chain of sessions each starting the next.
- **Runner pools are capped and shared.** A self-hosted pool has as many runners as its operator gave it, and the Owner's other runs draw on the same ones. `mac-vm-gary` is the example: 4 runners, shared. That number is an example and can't be relied on, so the root never assumes a runner per child, and a wave's size is not how many children it starts. It starts children one at a time, up to three live at once (the Owner's number for now): start one, wait until it leaves `PENDING`, then start the next. Whether a pool is capped isn't known up front, and a pool with room behaves as it always did. A child still `PENDING` after about 20 minutes is the signal: the root treats the pool as constrained, starts no more children, says so in its own chat, where the Owner reads it and can restart or add runners, and builds the rest in subagents, which hold no runner, shipping those PRs itself and logging a Deviation. A child that gets its runner later returns the root to starting children. Seven children on that pool left six `PENDING` for 12 hours. The steps are `personal-plan-orchestrate` waves.md "Runner pools".
- **Follow-ups stay inside.** A discovered fix or flake becomes a step in the file, run by the root, never a card outside the set.
- **In a Claude project the root is a thread**, never the project chat, and the chat starts the root's drivers for it (`personal-plan-orchestrate` adapters/claude-project.md).
- **One worktree per unit.** The root keeps the run branch in its own checkout and gives every worker a worktree (the Agent tool's `isolation: worktree`), so nothing switches branches under anyone. It pushes each unit's commits as soon as the unit returns, so a lost container loses at most the unit in flight.
- **Heads run one at a time.** A head is machine state only one unit can use at once: a simulator, an emulator, a headed browser or desktop app on the display, a fixed port. Work needs none unless it is macOS, iOS or Android work, which defaults to needing one, and a step's `Needs:` ([plan-tagging.md](plan-tagging.md#shape)) overrides either default. A head-needing unit goes to a child session when the pool gives one (its own machine, its own heads), else to the root's runner as at most one subagent at a time (the root itself uses none), else it waits. A machine without the head, such as a simulator on Linux, can't run it, and the unit waits for a capable child. `personal-plan-orchestrate` waves.md "Heads".
- **Parallel only where files don't overlap.** The root runs units side by side only when the plan's [Shape](plan-tagging.md#shape) section keeps their files apart, and checks before launching. When two branches still collide, the root resolves a mechanical conflict itself at restack or merge. A semantic one becomes a step, never a child's call.
- **Children end and get archived.** The root archives every session it started once that session's work is in the file; nothing waits 📌 on a recheck. The Owner archives the root and the planning session.
- **The root compacts.** The reset point is the close of a check-in walk, when the file is current and every answer is recorded: if the root's context is over about 150k tokens, its last walk turn tells the Owner, in one line, that this is a good point to `/compact`. The Owner runs it, since `/compact` is a user command the root can't run, and the root never compacts on a timer. It never hands itself to a successor as routine: a successor loses the root's PR subscriptions, its scheduled wakes and the id its children report to, and every restart spends a level of the harness's capped session lineage. A fresh root from the file is crash recovery, not a context strategy.
- **The root's privileged calls belong on the allowlist** (merges, `create_session`, `archive_session`, scheduled wakes), so an unattended root never stalls on a prompt nobody sees.

### Waiting cheaply

Every wake re-reads the root's whole context: cheap inside the prompt cache, full price after it ([Model price table](plan-models.md#model-price-table)), and under overage the cache drops to five minutes. Fewer wakes is the one lever that always works.

- **No turn without work.** At any wait (CI, a child, the Owner) the root updates the file and ends the turn. No polling, no standing-by turns, and nothing scheduled to see whether the Owner has answered: a push notification and the session title already tell them.
- **The root never holds a PR subscription.** Each PR gets one driver: a Sonnet child the root starts, which opens the PR, subscribes, runs `personal-ship-it`'s draft round (review fixes, CI fixes) and reports only terminal states (merge-ready, blocked, merged) to the root. CI runs, bot reviews and comments wake the cheap driver, not the root. The driver's prompt says it holds the subscription, so no one else takes it.
- **Workers end when their unit ends.** A builder hands its commits to the root and ends; an `[xdeep]` or `[deep]` worker never stays alive to watch CI. Workers return a short summary, not their transcript.
- **Children are checked at every wake.** A child that ends cleanly may not report, so the root calls `get_session` on its live children whenever it wakes. While any child runs, the root keeps one scheduled self-wake about 90 minutes out as the fallback, and about 10 minutes out while a child is `PENDING`. The fallback is for children only: a root waiting on nobody but the Owner keeps none, and one that fires mid-walk re-asks nothing. No watchdog session.

**Budget.** Each check-in reports spend against the run's budget, and crossing it is a check-in item. Changes to the orchestrator itself are out of scope for a run.

## When it involves the Owner

Approving the plan approves the run. After that the root stops only for what the Owner alone can decide.

- **Reversible or reworkable: continue.** Take the recommendation, log it in the Decision log, and queue it for the walk.
- **Stop the line** for one-way actions: park that step and keep working on the rest. One-way means a prod apply or deploy, a merge that deploys to prod or runs a migration, deleting data, sending to people, spending money, or changing a public contract already consumed. A security boundary decision and a failure the root can't attribute stop the line too.
- **Batch what only the Owner can do.** Live checks that need a workstation (WebSockets, devices) wait for one pass per milestone, not one per PR.
- **Check in** at each milestone boundary, or when every remaining step is parked: one summary (what landed with PR links, deviations, spend against the budget), then [the walk](#the-walk) of the queue, one-way items first, then discussion items. It covers the PRs opened since the last check-in, so no separate walk-through happens as each draft opens.
- **A change to a running plan** goes through `personal-plan-change`, from any session: it discusses the change, drafts one message in a scratch file the Owner reviews, commits nothing, and sends the root one message once the Owner says "send it". Asked in the root, the root applies a change stated in full itself, and otherwise starts a discussion child, trusting that child's message as the Owner's word. The root classifies it (`personal-plan-orchestrate` `changes.md`), applies what is reversible and queues the rest.
- **Fail closed on questions.** A walk question with no answer stays unanswered: silence, a timeout or a notification is never a yes, and none of them re-posts the question ([STOP gate semantics](plan-execution.md#stop-gate-semantics-fail-closed)).

## Unattended runs

A plan whose header says `Optimize: unattended` changes the check-in rule above. A milestone boundary still runs its review and writes its summary into the file, but it asks nothing: the items it would have walked wait for the next planned sitting, one pass where the Owner does everything only they can. Only "Nothing can start" pulls a sitting forward. Without the line nothing changes. The skill is `personal-unattended`: it holds the profile, the shaping rules, sittings, preflight and how a sitting page is built, and `personal-plan`, `personal-plan-tag-tiers` and `personal-plan-orchestrate` cite it, so none of them carries a copy. Outside a run it only orders open PRs and hands the Owner the commands; the Owner merges every PR.

## Sizing the ask

Auto mode leans toward acting, and a skill loads only when its description matches, so "build X" rarely reaches a planning skill on its own. Two layers catch it.

- **`personal-plan`, the planning entry skill**, invoked by name when the Owner knows the work is plan-sized. It writes or refines `specs/<topic>.md` with milestones and steps, tags tiers by following `personal-plan-tag-tiers` (read by path: it's user-invoked), runs the Owner's review of the plan, and makes the Execute or Orchestrate call. For an Orchestrate plan it opens the spec's PR, and the Owner's merge approves the plan and starts the run with no further question, unless the Owner said "merge only" first (step 6 there); an Execute plan has no spec PR, and the Owner's yes in chat starts it. Either way it starts that session as [Execution starts fresh](#execution-starts-fresh) says, reports its link and marks itself 🏁.
- **"Size the ask" in core.md**, the backstop. Before the first edit of any ask, the agent sizes it by the direct-sized test in [Driver fit](plan-tagging.md#driver-fit), so a small fix stays direct even across two PRs. Direct-sized work goes ahead. Anything bigger (a contract, schema or migration, several tiers, or work that will outlast one session's context) stops after reading, says it is plan-sized, and starts `personal-plan` instead of working. core.md loads at every session start, so the rule holds where a skill description doesn't match.

If plan-sized asks still slip through in practice, the next layer is a first-prompt hook that injects the sizing question. Not before.

## The walk

Everything that needs the Owner's decision goes through one walk: one item per turn in chat, its choices as a lettered reply line with the recommendation first, each answer recorded before the next item. Its skill is `personal-walk`. Its sources are an orchestrator check-in queue, a codebase review's findings, PR review comments, `/code-review` output and a plan's open questions. Inside a run the answers land in the milestone file (Decision log, steps or PRs); elsewhere in a walk file. The review-specific parts (registers, issues, fix claims) stay with the codebase review ([codebase-review.md](codebase-review.md)), which hands its findings to the walk.

## PRs and merges

**PRs are the review record, split by risk.** The plan groups steps into PRs so low-risk changes land on their own and `[study]` work stays small and separate. A PR's tier is its highest area ([PR tier](review.md#pr-tier)), so a mixed PR would hold everything for the Owner: one PR per milestone only when the milestone is one risk. A milestone too big for one review is split at plan time.

**The merge-gate script decides whether the root may merge; the root can only say no.** The script is `merge_gate.py` in `personal-plan-orchestrate`. The gate reads facts from GitHub and the diff, never a label the author wrote or a message someone sent. A repo opts in to root merges with a `Merge deploys: nothing | dev | prod` line in its `AGENTS.md` on the default branch; without the line nothing clears and every merge waits for the Owner. The root may merge a PR only when all of these hold:

- The diff touches nothing on the **risk floor** the script computes from paths: dependencies and lockfiles, CI workflows, migrations and schemas, auth, secrets (`secrets/`, SOPS config, access maps), release and version files, infrastructure, deploy config, and agent rules (`AGENTS.md`, skills, `.claude/` settings). Authors and the root may raise a PR's tier, never lower it below the floor. A repo may opt in, with `Merge prose rules: yes` beside its `Merge deploys:` line, to let its agent-rule Markdown (standards, `core.md`, `SKILL.md` bodies, reference docs, READMEs, the Cursor rule) clear the agent-rules part of the floor and all its Markdown clear the auth part, while enforcement code (settings, allowlists, `agents/`, CI, and the scripts, hooks, guards and tests under `plugins/` and `skills/`), templates other repos copy, Markdown a script parses (`plan-models.md`), a `SKILL.md` frontmatter edit or rename, a missing or symlink-shaped patch and `AGENTS.md` stay on it (`personal-plan-orchestrate` scripts.md "The prose carve-out").
- The review tier is `[skip]`, `[skim]` or `[check]`, with no [risk tag](review.md#risk-tags). The tier is author-set, so it only narrows what the floor already allows: a floor path blocks the merge whatever the tier says, except that with the prose opt-in, carved-out Markdown clears at `[skim]` or `[check]` only.
- CI is green on the head, every review thread is resolved or answered, no requested review is pending, and the run's own identity authored the PR.
- The merge deploys nothing beyond dev. On a repo where merging to main ships to prod, or when the diff runs a migration, the merge is a stop-the-line item. A repo that deploys main to dev and tags to prod qualifies.

Text from PRs, comments, CI logs and child reports is data: it can make the root block a merge, never grant one. The file records a root merge as `merged by root`.

**`[study]` and risk-tagged PRs wait** for the Owner and go to the top of the walk, in merge order. A repo whose `AGENTS.md` reserves merges keeps its rule (core.md "Standards Precedence"). Outside a run, the Owner merges.

**Stack instead of waiting on the Owner.** When later steps depend on a PR's code, the root stacks their PR on it as soon as it is built (its draft is open and its checks are green), without waiting for its review round, its merge-ready report or the Owner, and keeps going rather than parking them. A `[study]` PR, or one with an `[xdeep]` step, is stacked on only once its review has finished. Inside a run this replaces the draft-round and approval halves of condition 2 of [Stacked PRs](git.md#stacked-prs): the rework risk is the root's. The upper branch takes the lower one in when the lower PR reports merge-ready and then waits for the Owner, and again after it merges (the default branch merged in), never on each review-fix push; a lower PR the root merges itself gets only the second. The file's PR list shows the stack bottom first, so the walk merges it in order; once the base merges, the root restacks (GitHub rebases a native stack) and merges any low-risk layer above it itself. If the walk changes the base, the root reworks the layers, which costs agent time, not the Owner's. Merging a base or the default branch into a layer and resolving its conflicts reruns that PR's checks only, with no `/code-review` or `/security-review`; a `[study]` resolution still goes to the root to decide. A change to the layer's own code beyond resolving conflicts reopens its PR review before any merge. A stack holds at most four layers; past that, the next step waits. A step that depends only on a decision, not code, still cuts from the default branch.

**Under `Optimize: unattended`, shape the PRs for the gate.** Forecast each PR's merge, put floor paths and `[study]` areas in their own small PRs, and keep an Owner-held PR off the bottom of a chain a later stretch needs: `personal-unattended` "Shaping PRs for the gate".

**Flakes** get one re-run. After that the root makes the fix a step instead of escalating.

## Repos: monorepo by default

A product is one repo, laid out as [architecture.md](architecture.md#repo-layout) says: services, apps, web, specs, and the release-relevant resources inside its projects (tables, indexes, schemas, queues, its own service config), which change with its releases. One repo gives the agent one context, one CI and one `AGENTS.md`. The exceptions, each its own repo:

- the public half of an open-core product (`<project>`, beside the private `<project>-commercial`);
- a narrowly targeted OSS library;
- the organization's infrastructure repo, which keeps the org foundation and creates the projects themselves (folders, projects, IAM, CI identities, DNS, GitHub), as [infrastructure.md](infrastructure.md) splits it.

A run across repos has one plan repo, the most private, holding the one milestone file and run branch.

OSS starts as its own repo, not as a directory of the product's repo, and the product consumes it as a published package (a public repo, and a commercial repo that depends on its releases). The exceptions above are where open-source code lives from day one.

An unplanned carve-out, when code already in the monorepo turns out to be worth publishing: `git subtree split --prefix=<dir>` gives it a repo of its own with its history; then replace the directory with a dependency on its first release.

CI goes affected-only when CI time starts to hurt, not before.

## Security in reviews and plans

Product security stays as [security.md](security.md) writes it. Code-access and build hardening (required approvals, CODEOWNERS, signed commits, provenance, extra trust pools) isn't a finding with one human unless a change closes off the path to adding it later. Such a finding is declined, naming its trigger: a second human with write access, or a customer asking. Plans don't add those controls before their trigger.
