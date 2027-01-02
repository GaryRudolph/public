# personal

My coding standards and the skills that apply them. A short core loads at the
start of every session; the full standards and the skills load only when the
task needs them. It runs in Claude Code (on my Mac and in the cloud), Cowork,
Claude chat, Grok Build Desktop (formerly Cursor), Codex and Gemini CLI. The
overview and install steps are in [`../README.md`](../README.md).

Sections follow the order of the skill table there: shipping, planning,
reviewing, setting up repos, everything else. You rarely name a skill; the
agent picks one from what you say.

## personal-ship-it

Takes a finished change from draft PR to merge-ready (formerly `personal-ship-pr`). It never merges itself: outside a run I merge, inside a run it reports to the root.

**You say:** "ship it", "open a PR", "get this ready to merge", or "ship it fast" for the shortcut: opened ready, no code review or review round, merge-ready once CI's first run is green.

**You get:** a draft PR whose description is the review guide, a code review at the depth the PR's tier and risk tags call for, CI fixed, the plan's `Done when` line for that PR run and reported, the repo's docs map checked against the diff (a row the change matches gets its docs updated before the PR is marked ready), then the comments from any review the repo's rulesets request (Copilot's, say) worked in rounds until each has an outcome. It never requests a review itself: whether Copilot reviews is the GitHub organization's setting. It waits on CI and reviews itself and stops with a report: for me to merge, or, inside a run, for the root, which merges only what the merge-gate script clears. It then parks on the PR for a conflict until it merges, restacking a stacked PR when the PR below it merges. It starts no session and queues no card: what it finds beyond the PR comes back in its report, and the root decides.

**Example:** each finding is tiered before it's acted on. A reply on its thread opens with the tier (`` `[check]` blocking: fixed in a1b2c3d ``); a finding only in the review's body is counted in the tally instead. The closing tally reads `/code-review: [check] 2 fixed. Copilot: [study] 1 asked (export scope); [check] 2 fixed; [skim] 1 declined (why)`. A small docs PR reads `/code-review: skipped ([skim], no risk tags)`. A typo fix on a PR whose CI already went green takes the fast lane: no new round, its CI runs and any pending Copilot request cancelled by `scripts/fast_lane.py`, which reports what it cancelled or was refused, and the report says `merge or bypass`. At the end, `scripts/pr_state.py` supplies the merge-ready facts (checks, reviews, threads, mergeable state, leftover handoff files) and the agent judges them.

**More:** [`SKILL.md`](skills/personal-ship-it/SKILL.md), [`review.md`](skills/personal-standards/standards/review.md), [`git.md`](skills/personal-standards/standards/git.md).

## personal-review-guide

Writes the PR description in two layers: a visible TL;DR an engineering manager reads in about two minutes on a phone, at system level (contracts, config, tables and components, drawn as C4 or UML where it helps), and the reading order and detail for the engineer reading the code collapsed under it.

**You say:** "walk me through it", "write the PR description", "what should I review".

**You get:** each area of the change tagged `[study]`, `[check]`, `[skim]` or `[skip]`, a tier for the whole PR, the blast radius, a `Trade-off:` line saying what the change gives up if it's right (or how it was checked that nothing is), a `Proof:` line naming the check that fails on base and passes on head, a `Needs your call:` line for anything only you can settle, the review time, a `Docs:` line naming the rows of the repo's docs map the change matches and whether their docs are in the PR, and a before and after drawn from the code at the base commit and at head, from the outside in: what a user, caller or operator sees, one row per case, or a C4, UML or payload-snippet pair where the system's shape changed. A visual that fits is shown in the description (Mermaid for a diagram, before and after images for a screen or render); one that would make it excessively long keeps the key pair visible and collapses or links the rest. A change to a screen's code gets images or a `not rendered:` line saying why, never a table alone, and the PR hook denies a `[study]` or `[check]` PR that has neither, or that has no `Trade-off:` line. Text output such as an infrastructure plan follows the same visibility check: on a public repo only a summary of types and counts goes in the description, and the full output goes on a private page. It works in three modes: a preview at plan time, a walkthrough before the draft PR opens, and the published description.

**Example:** the terminal summary opens with `Review tier: [study], GET /v1/orders/{id} gains a field`, then `Blast radius: every orders client; additive, revert is safe`, `Trade-off: an order read waits up to 2 s more when the carrier is slow` and `Review time: ~12 min`.

**More:** [`SKILL.md`](skills/personal-review-guide/SKILL.md), [`review.md`](skills/personal-standards/standards/review.md).

## personal-release

Cuts a SemVer release or a hotfix and tags it.

**You say:** "cut a release", "bump the version", "ship a hotfix", "what version is this build".

**You get:** a proposed patch, minor or major level with a sentence of evidence from the commits since the last release. I pick the level, and nothing is cut, or promoted past `test`, without my word, which I can give ahead in a plan or in chat by naming the component and the stage. The standard it works to cuts a candidate (`vX.Y.Z-rc.N`) or the release, builds the tag once and promotes it through the repo's stages, with a dry run first. The cut is built (`cut.yml`, or `cut.py` on a laptop): on `main` or a release branch it writes `version.txt` and every package version together, folds the changelog fragments, tags a candidate or the release and pushes, or only raises the working version. So are the build and the promotion (`build.yml`, `dev.yml`, `release.yml` and `promote.yml`): a tag is tested and built once, attached to its GitHub Release, and moved stage by stage by a `deploy.py` the repo fills in, which ships the CLI case (Homebrew tap and Scoop bucket). A hotfix goes on a short-lived `release/vX.Y` branch that `branch.yml` opens at a tag and, once the release is in `prod` and the branch is back in `main`, closes; a cut pointed at a commit `main` has moved past opens one itself. While it is open nothing is cut from `main` and only its tags are promoted, and one release is in flight at a time. In a repo with several components each has its own version, tags (`api/v0.2.1`), release branch and locks, one cut can take several (`--components "api:minor web/app:patch"`), a PR needs a changelog entry in every component it touches (its own folder, or shared code it links), and a merge to `main` builds and deploys to dev only the components changed since each last got there. It also sets up versioning in a repo and decides when an API contract gets a new integer major.

**Example:** `python3 scripts/cut.py --type rc --level patch --dry-run` names the tag, the files it would write and the command to run for real, and `gh workflow run promote.yml -f tag=v0.2.1 -f stage=prod` shows what each stage holds before anything moves. Under the standard a dev build reads `0.2.1-dev+<sha>`, a candidate `0.2.1-rc.1+<sha>`, and only the release `0.2.1+<sha>`.

**More:** [`SKILL.md`](skills/personal-release/SKILL.md), [`migrate.md`](skills/personal-release/migrate.md) (a repo that ships already), [`design.md`](skills/personal-release/design.md), [`versioning.md`](skills/personal-standards/standards/versioning.md).

## personal-plan

Writes the plan for work too big for one go, takes my review, and starts the run in a fresh session.

**You say:** "/personal-plan search-ui", "plan this", "refine the plan", "break this down into milestones". Any session that finds an ask plan-sized starts it too.

**You get:** `specs/<topic>.md` with an End state (where the work goes past this plan, and what it builds for that now or defers with a trigger), milestones in widening order by priority (the narrowest working slice first) with, for a product, a `Bars:` line marking where it becomes launchable and, where used, dogfoodable and friends & family-able, steps tagged by `personal-plan-tag-tiers`, the PRs grouped by risk in merge order, a runnable `Done when` per PR, a budget and the open questions, which it walks one at a time through `personal-walk`, never in a dialog. Once the questions are answered, for an orchestrated run it opens a PR with only the spec, and my merge is the approval: it cuts the run branch (`claude/<handle>/plan` on Claude) from the default branch and starts one session on `Orchestrate specs/<topic>.md` with no further question. For a plan one session can run, my yes in chat starts `Execute specs/<topic>.md`. Saying "merge only" first approves it without starting the run. Then it marks itself 🏁. A question only a later step needs doesn't hold the start: it rides into the run's check-in queue, with that step parked until I answer. A list of findings becomes a plan with one milestone per group. When I ask for the plan to be optimized for unattended, or say yes to its proposal (made only for an orchestrated plan that needs unattended hours), it shapes the PRs by `personal-unattended`, adds the `Optimize:` line, a merge forecast and the sitting steps, and the review shows how many PRs the root is forecast to merge and each sitting in a line.

**Example:** "plan the search UI" ends with a six-step, two-PR plan, a short summary and the file's link; I merge the spec PR, which starts an Opus root on `claude/heron/plan`, and the planning session reports its link and finishes.

**More:** [`SKILL.md`](skills/personal-plan/SKILL.md), [`solo.md`](skills/personal-standards/standards/solo.md).

## personal-plan-tag-tiers

Tags each step of a plan by how hard it is and recommends how to run the plan.

**You say:** `/personal-plan-tag-tiers`. It's user-invoked: its description stays out of every session's context, so a phrase like "tag the tiers" doesn't load it on its own. `personal-plan` and the orchestrator run it for you.

**You get:** every executable step marked `[xdeep]`, `[deep]`, `[exec]` or `[fast]`, a Shape section listing the files the plan will create and modify, and an `## Execution` section recommending one of three ways to run it (this session, this session with subagents, or the orchestrator), with the model and effort; run under `personal-plan`, the first two are its Execute call. A plan that lands as several PRs is one orchestrator run, with the PR split noted in the recommendation. When `personal-plan` or the orchestrator calls it, it returns after the readout; when I call it, it asks which way to run. Under the unattended profile it also proposes the splits and reorders that get PRs past the merge gate, applied on my yes, and the readout adds how many PRs the root is forecast to merge. The tags stay honest: they never change to suit a model swap. It runs no step itself.

**Example:** the readout prints the tier sequence, such as `xdeep, deep, exec, exec, fast, fast, deep`, with a one-line reason for each `[deep]` step.

Which model and effort each tier runs, and what each step up buys, is in the [Plan Execution](skills/personal-standards/standards/README.md#plan-execution) entry of the standards README.

**More:** [`SKILL.md`](skills/personal-plan-tag-tiers/SKILL.md), [`plan-execution.md`](skills/personal-standards/standards/plan-execution.md).

## personal-plan-orchestrate

Runs an approved plan from its milestone file, for hours, without me.

**You say:** "Orchestrate specs/<topic>.md" (the planning session usually starts it for me), "run the plan", "resume the run". In a Claude project, "coordinate this plan" in the project chat.

**You get:** one root session on Opus high that works `specs/<topic>.md` on its own `claude/<handle>/plan` branch, with each PR on `claude/<handle>/pr<n>` (the harness's own prefix, or `run/`). It builds each wave itself, in subagents on each step's model, or in child sessions, each in its own worktree. Every PR gets one Sonnet driver that builds its steps if the root hasn't (its own tier's steps itself or in a subagent, whichever keeps its context leaner; other tiers' in a subagent on their model), opens it, runs code review and CI fixes, and reports back only when it is merge-ready, blocked or merged (and built, when a later PR stacks on it). A PR with a `Done when` line isn't merge-ready until it passes. Runner pools are capped and shared, so the root starts children one at a time, three live at most, and when a child sits `PENDING` for about 20 minutes it treats the pool as constrained, says so in its own chat, and builds the rest in subagents, which hold no runner. Work that needs a simulator, emulator or headed app (macOS, iOS and Android default on, everything else off, `Needs:` in the plan overrides) runs one unit at a time per machine, in a child session when one is free, else as one subagent on the root's runner. The root merges only what the merge-gate script clears (in a repo whose `AGENTS.md` on the default branch says `Merge prose rules: yes`, that includes agent-rule Markdown at `[skim]` or `[check]`: standards, `SKILL.md` bodies, reference docs and READMEs, whatever their names say about auth; never enforcement code (scripts, hooks, guards, tests, templates, allowlists, settings, CI), `plan-models.md`, which a script parses, a `SKILL.md` frontmatter edit, which the gate places by reading the file at the PR head, or a rename, a Markdown patch that is missing or shaped like a symlink, or `AGENTS.md`), stacks on a PR as soon as its draft is open and its checks are green, or while it waits for me, instead of stopping, syncs a stack only at the lower PR's merge-ready (when it waits for me) and merge, never on a review-fix push, and reruns no review for a conflict resolution, and logs every call the plan didn't make with how to undo it. I'm needed at a check-in: one summary, then a walk of the queue, one item per turn. At each check-in's close the root folds every finished milestone: its steps shrink to one line each with their PR links, and its step bodies, settled decisions, deviations and answered items move to `specs/<topic>-history.md` beside the file, ids unchanged, so a week-long run's file stays the size of its open work. The run's sessions are titled by the run's short word (the file's optional `Handle:` line), status first and tier last (`⏳ plover/plan: m6.2 wave 1 [deep]` for the root, `🔄 plover/pr8: <PR title> [exec]` for a driver), and only the leading emoji changes as the status does. A change to a running plan reaches the root as one message from `personal-plan-change`, which it classifies, applies if reversible and queues if not (`changes.md`). If the root dies, a fresh session resumes from the file. `Execute specs/<topic>.md` runs a plan small enough for one session, without pausing between steps, with none of that. The closing PR carries `specs/<topic>-history.md` with the file. A plan marked `Optimize: unattended` replaces the milestone check-in with planned sittings (`personal-unattended`): a boundary asks nothing, and a sitting comes due at its trigger, when nothing can start, or at the run's end.

**Example:** the file opens with `Status: running, 2026-12-07 04:16 UTC. PR 1 merge-ready, waiting for the Owner; PRs 2 and 3 building, stacked on it. Next: the m2 check-in. Owner: not needed.`, and its `## PRs` table lists every PR in merge order with its tier and its state (`draft`, `ready`, `merged by root`, `merged`).

**In a Claude project:** the root is a thread, one per run, and the project chat only routes messages and starts the threads it asks for. Every PR gets a driver thread. The root and drivers push the run's named branches, and the root merges, only where the project instructions grant it, and never in an employer's repo. Ad-hoc threads work beside the run and name any run PR they overlap. Details: [`claude-project.md`](skills/personal-plan-orchestrate/adapters/claude-project.md).

The first time you say "coordinate this plan", the chat adds the run's section to the project's instructions and shows you the lines; it asks before adding a merge grant. If it can't edit them, it gives you the text to paste ([template](skills/personal-plan-orchestrate/adapters/claude-project.md#project-instructions)).

**More:** [`SKILL.md`](skills/personal-plan-orchestrate/SKILL.md), [`solo.md`](skills/personal-standards/standards/solo.md).

## personal-plan-change

Changes a run that is already going, from any session, without touching its file.

**You say:** `/personal-plan-change`. It's user-invoked: its description stays out of every session's context, so a phrase like "change the plan" doesn't load it on its own.

**You get:** a discussion first. The session reads the run's milestone file from its run branch (its header, which steps are running or done, the Decision log), says what the change touches, and recommends one way with what it decided against. It then drafts one message for the run's root in an uncommitted `.scratch/` file I read rendered and can edit, naming the class (a new step, a change to a running step, a Decision log entry, or a re-plan of a milestone not started), my words quoted, the files, the acceptance and any one-way part, and waits. Only my "send it" sends it, with `send_message` to the session the file's `Root:` line names, and the draft is deleted. It commits nothing, writes no card and starts no session. Run in the root itself, it keeps the discussion out of the root's context: a change I've stated in full is applied directly, and anything else goes to a discussion child the root starts and logs, whose message the root trusts as mine. The root checks the claim against the file and git, applies what is reversible and logs it, queues anything one-way, and answers in one line (`personal-plan-orchestrate`'s `changes.md`). Setting or clearing the unattended profile is a change too: the root applies it as reversible, writing the forecast, a closing sitting and S0 (when Preflight finds something) on a set, and deleting the unstarted sittings and sending their items and the queued ones to the next check-in's walk on a clear. A finished run, or a file with no live root, goes to `personal-plan` instead; a root that can't be reached gets one sentence to me and no retry loop.

**Example:** `Change for the run of specs/solo-operating-model.md (plover), from the Owner via session_01ABC. Class: a new step. Owner's words: "..."`, then `Files:`, `Acceptance:`, `Recommendation:`, `Decided against:` and `One-way parts: none`.

**More:** [`SKILL.md`](skills/personal-plan-change/SKILL.md), [`changes.md`](skills/personal-plan-orchestrate/changes.md), [`solo.md`](skills/personal-standards/standards/solo.md).

## personal-unattended

Shapes a run to need me as few times as possible, at moments I can plan for, and builds the sittings where I come in.

**You say:** "optimize for unattended" (or yes when `personal-plan` proposes it), "set up a sitting for my open PRs", "check these cards will run unattended". Not "run unattended", which only means don't pause between steps.

**You get:** under `Optimize: unattended` in a plan's header, PRs shaped for the merge gate: floor paths and `[study]` work in small PRs of their own, Owner-held PRs kept off the bottom of chains a later stretch needs, each PR with a merge forecast (`root` or `Owner: <why>`) and an `Undo:` line. Sittings are untagged steps in the plan (`Sitting S<n>: <name>`, with `Trigger:`, `Items:` and `Unblocks:`), and milestone check-ins ask nothing: their items wait for the next sitting. An S0 Preflight clears what would stall a stretch hours in (the `Merge deploys:` line, the allowlist, credentials, the runner pool, anything with an outside wait). A sitting shows what merged without me, walks the decisions, then hands me one `personal-owner-runbook` page with the merges in stack order, the by-hand steps and the live checks. On its own, with no plan, it orders open PRs into a sitting or preflights sessions I'm about to queue; it writes nothing to a repo and I merge everything.

**Example:** a plan's review reads `3 of 4 PRs forecast to merge by the root` and `S1 Close: merge PR 1, the squash trial`. At S1 the summary opens with what the root merged since the last sitting, each with its undo, and ends with `Overturned: 0 of 6 logged decisions so far` and the age of the oldest waiting item.

**More:** [`SKILL.md`](skills/personal-unattended/SKILL.md), [`reference.md`](skills/personal-unattended/reference.md), [`solo.md`](skills/personal-standards/standards/solo.md).

## personal-handoff

Writes a handoff or plan file with the right name and place, so the next session can pick it up.

**You say:** "write a handoff", "save the plan", "write the plan to a file".

**You get:** a file named `{handoff|plan}-{topic}-{word}.md` in `.scratch/` (untracked), or in `specs/handoffs/` on a cloud runner or for a milestone handoff. A script supplies the repo facts and a random word so names don't collide.

**Example:** `handoff-auth-api-meadow.md`, `plan-pipeline-refactor-harbor.md`, or `specs/handoffs/handoff-m3-search-engine.md` when moving from milestone 2 to 3.

**More:** [`SKILL.md`](skills/personal-handoff/SKILL.md), [`documentation.md`](skills/personal-standards/standards/documentation.md).

## personal-codebase-review

Reviews `main` rather than a diff.

**You say:** "review main", "full review", "review since the last review", "estate review", "is a review due".

**You get:** one of four modes. `status` reports whether a review is due. `incremental` reviews every line since the last logged review. `full` reviews architecture, contracts, boundaries and hotspots at one commit. `estate` looks across repos that coordinate. Each writes a findings register and a PR-shaped summary to `specs/reviews/`, logs the commit range so the next incremental knows where to start, drafts the review PR and a tracking issue, walks me through the findings itself once its PR is merge-ready (unless there are none, or I've asked for the fixes unattended), and ends with the order to take them in. When its fix review finds every item on an earlier review's tracking issue final, the review PR says `Closes #N` for it, so my merge closes the issue and the agent never does. Fixing is a separate job: the walk hands the fixes to `personal-plan`, and when I ask for them unattended, `personal-plan` runs on the register once the record is pushed.

**Example:** a first full review lands as branch `review/r1-full` with a register such as `specs/reviews/2026-11-04-r1-full-findings.md`.

**More:** [`SKILL.md`](skills/personal-codebase-review/SKILL.md), [`codebase-review.md`](skills/personal-standards/standards/codebase-review.md).

## personal-walk

Goes through whatever needs my call with me one item at a time: a run's check-in queue, a review's findings, PR threads, a plan's open questions.

**You say:** "walk me through the findings", "check-in", "triage the review", "let's go through issue #45", "where were we".

**You get:** the session that holds the items runs the walk itself, with no card queued: the orchestrator at a check-in, or the codebase review once its PR is merge-ready. For each item, one message: `3 of 26 · r1.f17 · decision · medium`, the problem, the options and their trade-offs, and a before/after when it helps, then a reply line that repeats the position (`❓ Waiting on you: 3 of 26 · r1.f17`, **(a)** fix (recommended) **(b)** accept **(c)** defer **(d)** later, or something else?) I answer with a letter or my own words, since a dialog can hide the item in the app. I can attach screenshots as I go. Each answer is saved before the next item (in a run, on the item in the milestone file; elsewhere in a walk file, committed), so a new session resumes at the first open item. Each item's question retitles the session 🚶. Each is asked once: if I don't answer for hours, nothing re-posts it. Other wakes (a PR event, a child, a timer) do their own work in a sentence and leave the 🚶 title alone. It ends with a tally and, outside a run, a summary posted on the source and the fixes handed to `personal-plan`. It never fixes anything itself.

**Example:** a walk file entry reads `## r1.f18 No CI runs make test on agent-authored PRs`, `Outcome: decided: required test.yml on Ubuntu with sops and age`.

**More:** [`SKILL.md`](skills/personal-walk/SKILL.md), [`codebase-review.md`](skills/personal-standards/standards/codebase-review.md).

## personal-mvb

Tests a rule or skill against why the standards exist, so what stays earns its place and the rest gets cut: Minimal Viable Bureaucracy.

**You say:** `/personal-mvb` on a rule, a skill, a plan or a PR, "is this rule worth it", "audit this rule", "MVB check". It's user-invoked: its description stays out of every session's context. In this repo it also runs whenever a skill or rule is proposed or changed (`AGENTS.md`), read by path.

**You get:** each rule scored on six items (which of the three goals it serves, whether agents would do it anyway, the Owner touches it adds against those it saves, whether it's a template or check or just a declaration, what it costs to load and keep, and whether a smaller form would do), each with its evidence, and one verdict: keep, change (with the change), cut, or test (with how). One line per rule, then the table. On its own proposal the agent applies the verdict before writing; on an existing rule a change or cut comes to me as a walk item. It audits only what's in front of it, never the whole repo unless I ask.

**Example:** `R2 cut · session-handover.md, baton pass · the run's root covers it with no Owner touch`.

**More:** [`SKILL.md`](skills/personal-mvb/SKILL.md), [`reference.md`](skills/personal-mvb/reference.md) (the rubric).

## personal-session-retro

Looks back at one finished session to improve the standards for the next one like it.

**You say:** `/personal-session-retro <session>`, or `/personal-session-retro <session> full`, in this repo. The session is a cloud session id or link, or a local transcript. It's user-invoked: its description stays out of every session's context.

**You get:** a run file in `specs/retros/` and an updated register there: what the standards got right (so a later audit keeps it), what was skipped or wrong, what's missing, and whether a test an earlier retro left open was exercised. Standard mode reads git history, PRs and published artifacts first, rebuilds the order the session ran in, and reads the transcript only around corrections and "as a rule"; full mode reads every message of mine. Each proposal is scored by `personal-mvb`, then walked with me one per turn, and what I accept ships as one PR. Project-specific lessons go to that project's repo, not here.

**Example:** `python3 scripts/session_events.py pages/ --signals` prints my messages that hold a correction or a rule, five messages either side, with what it dropped (tool calls, subagents, reminders) counted.

**More:** [`SKILL.md`](skills/personal-session-retro/SKILL.md), [`reference.md`](skills/personal-session-retro/reference.md), and `specs/retros/` in this repo.

## personal-new-project

Starts a project on current versions, laid out to my standards.

**You say:** `/personal-new-project`. It's user-invoked: its description stays out of every session's context, so a phrase like "start a new project" doesn't load it on its own.

**You get:** a proposed stack, then every language, runtime, framework and library version looked up from its registry during the session (the agent's training data is months stale), with end-of-life dates checked. I approve the version table, which also names the project's stages (`dev` and `prod` unless I say more) and the artifacts it ships, and it scaffolds the layout, tests, docs, Makefile and git setup, with `version.txt`, changelog fragments, the release workflows and the stage list in place from the first commit (a changelog index for a monorepo of several components). It lists the GitHub environments, release App and rulesets for me to create, then applies `personal-repo-baseline`, which asks me for the repo's `Merge deploys:` value. A product comes out as a monorepo with one root folder per component (`api/`, `web/`, `site/`, `apple/`, `android/`, `cli/`) on the language's own workspace, and `runbooks/monorepo.md` for the day CI time hurts (affected-only CI) and the rare unplanned carve-out (`git subtree split`). New open-source code is not scaffolded inside the product: the public half of open core is a repo of its own with the same folder names, a narrow library is one in the single-package layout, and the product depends on their published packages. A new service of a product that already has a repo is a new unit there, not a new repo. It is not for upgrading an existing repo.

**Example:** `python3 scripts/latest_versions.py eol:python pypi:fastapi pypi:pytest npm:react` prints what each registry says, with the URL it asked.

**More:** [`SKILL.md`](skills/personal-new-project/SKILL.md), [`monorepo.md`](skills/personal-new-project/monorepo.md), [`architecture.md`](skills/personal-standards/standards/architecture.md), [`solo.md`](skills/personal-standards/standards/solo.md).

## personal-repo-baseline

Audits and applies the per-repo settings the plugin can't carry.

**You say:** "repo baseline", "squash merge settings", "CI doesn't run on drafts", "add a docs map".

**You get:** a dry-run report first, then fixes repo by repo with my confirmation. The baseline covers `.claude/settings.json`, GitHub's squash-only merge settings, a PR template laid out as a review guide, Copilot review instructions, CI that runs on draft PRs, the docs map in `AGENTS.md` with a CI link check, and the repo's `Merge deploys: nothing|dev|prod` line in `AGENTS.md`, which it asks me for in a dialog and never guesses (no line, and every merge waits for me). Where an organization's infrastructure repo manages its repos' GitHub settings, the merge settings are checked, not changed: the fix is proposed as a change to that repo's repos map. Re-running brings a repo up to the current baseline.

**Example:** after it runs, PRs squash-merge with the title and description as the commit on `main`, and the PR template opens with the review guide.

**More:** [`SKILL.md`](skills/personal-repo-baseline/SKILL.md), [`git.md`](skills/personal-standards/standards/git.md), [`documentation.md`](skills/personal-standards/standards/documentation.md), [`infrastructure.md`](skills/personal-standards/standards/infrastructure.md).

## personal-makefile

Aligns project Makefiles to one target vocabulary.

**You say:** `/personal-makefile`. It's user-invoked: its description stays out of every session's context, so a phrase like "align makefiles" doesn't load it on its own.

**You get:** a layout check (single repo, workspace with `repos.mk`, submodule estate, or a plain folder of repos), then a dry-run audit of target names, self-documenting `help`, danger guards and `Makefile.md` companions. Changes are proposed as renames, additions and guards, and applied one repo at a time after I confirm. It never creates a missing workspace.

**Example:** the audit report is written to `.scratch/makefile-audit-{estate}-{word}.md`, and a legacy target name becomes the standard verb.

**More:** [`SKILL.md`](skills/personal-makefile/SKILL.md), [`makefile.md`](skills/personal-standards/standards/makefile.md).

## personal-secrets

Runs SOPS and age secrets, in one private repo or across many.

**You say:** "set up secrets for this repo", "add a secret", "encrypt this .env", "rotate the key", "wire secrets into CI".

**You get:** either a `secrets/` folder in a private repo, set up from a tested kit, or an estate secrets repo with per-repo grants. It adds and edits secrets, adds people, mints CI and environment keys, and gives a privileged job such as `terraform apply` its own scope. It never prints a secret value and asks before anything remote or irreversible.

**Example:** `make secrets-decrypt FILE=prod/api.env CONFIRM=1` opens a secret for editing, and `make secrets-encrypt FILE=prod/api.env` seals it again.

**More:** [`SKILL.md`](skills/personal-secrets/SKILL.md), [`secrets/`](skills/personal-standards/standards/secrets/README.md).

## personal-standards

The standards themselves, loaded by topic.

**You say:** nothing, usually. Other skills load it, and the agent reads the standard a task touches. Asking for "the personal canary phrase" checks that it arrived.

**You get:** `core.md` (the working agreements: branching, when to stop and ask, how to report) in every session, and the full files, one per topic, only when the task needs them: code style, architecture, testing, documentation, git, review, versioning, security and the language specifics.

**Example:** "What is the personal canary phrase?" answers `personal-public-canary-3e8d41`, which confirms the standards reached the session.

**More:** [`SKILL.md`](skills/personal-standards/SKILL.md), [`core.md`](skills/personal-standards/core.md), [`standards/`](skills/personal-standards/standards/README.md).

## personal-runners

Says which cloud or self-hosted runner a piece of work belongs on, so I don't paste the list into each project.

**You say:** "which runner for this", "run this on a Mac", or nothing: the work needs a Mac, Android, GIS tools or a GPU. To make a project load it every time, add to its instructions: `Before starting work that may need a different runner (Mac, Android, GPU, GIS), load the personal-runners skill and follow it.`

**You get:** work stays on the runner the project's environment setting names. When it needs another pool, the session names it, says why, and hands me a prompt to start a session there, since a project can't start one itself.

**Example:** a Linux project reaches an Android build and reports `gcp-android`, its pool id, and the prompt to paste.

**More:** [`SKILL.md`](skills/personal-runners/SKILL.md).

## personal-my-voice

Drafts email, Slack and one-pagers the way I write them.

**You say:** "in my voice", "write this as me", "reply as me".

**You get:** a draft in my tone and length: the point first, as few words as carry it. Email outside the company opens with the first name and a comma on its own line (a cold note to a vendor or support desk opens "Hey there,") and runs one to four sentences; a support question leads with the setup and what's been checked. Internally it is a little self-effacing and dry. No em dashes, no "leverage" or "robust", no closing summary. I read and send every draft myself.

**Example:** a quick acknowledgement drops the greeting: "Thanks, I'll take a look." A go-ahead to a colleague can be "Punch it, Chewie."

**More:** [`SKILL.md`](skills/personal-my-voice/SKILL.md), [`documentation.md`](skills/personal-standards/standards/documentation.md).

## personal-media-preview

Makes phone-sized previews of renders, video and 3D before I see them.

**You say:** `/personal-media-preview`. It's user-invoked: its description stays out of every session's context, so a phrase like "make a preview" doesn't load it on its own.

**You get:** a 720p H.264 clip of 10 seconds or less (a labelled flyover up to 60), stills at 2048 px or less, a contact sheet of a video's frames, or a decimated GLB for an interactive 3D artifact. Each stays within the size caps and prints a JSON fact line. A source that is too long is sped up to fit, or cut to the span that matters, and the agent checks the contact sheet before reporting.

**Example:** `python3 scripts/preview.py clip render.mp4 -o render-clip.mp4` writes a clip of 8 MB or less.

**More:** [`SKILL.md`](skills/personal-media-preview/SKILL.md), [`media.md`](skills/personal-standards/standards/media.md).

## personal-icon-badge

Makes badged variants of a logo: a GitHub App or OAuth app icon, a `dev` or `stg` build.

**You say:** `/personal-icon-badge` with the logo and what the badge shows. It's user-invoked: its description stays out of every session's context, so a phrase like "badge this icon" doesn't load it on its own.

**You get:** the logo moved up and left with a circle badge in the lower right (an icon or short text, any colour), a knocked-out ring between them, sized so a circular crop keeps the whole badge. Each variant prints a JSON fact line, and the agent checks a square-and-circle preview before reporting.

**Example:** `python3 scripts/badge.py logo.png --text dev --fill '#2f855a'` writes `logo-dev.png`.

**More:** [`SKILL.md`](skills/personal-icon-badge/SKILL.md).

## personal-owner-runbook

Puts the commands I have to run by hand on one page instead of in chat, so I can see what ran and which version of a command is current.

**You say:** "give me the commands", "what do I run", "instructions I can check off", or nothing: three or more commands that are mine to run, or one whose output decides what's next, land there (a dispatch and its `gh run watch` count as one).

**You get:** a page with one row per step under stable ids (`P1`, `M2`), each with its account, the fish commands and a copy button, then what happens after you run it: a heads-up (amber), a **Stop if** (red) naming the literal text that means run nothing further, and an Expect (green), each two lines with More for the rest. A step waiting on another stays locked, copy buttons included. After running, I press ⌘V anywhere on the page and the output lands in that step's Output box, screenshots too (dropped or pasted, shrunk before upload). The page checks it against the step's patterns on the spot, and Send to chat hands the agent only the verdict and the lines that matter, labelled with the step. The agent ticks what checks out; my own tick is trusted, and only the page's Owner can write ticks and pastes on a shared page. A step edited after its tick shows as not done again. Chat names step ids and never repeats a command; a changed step is marked on the page and in its change log.

**Example:** I paste M1's output; the page shows `Stop: found a blockers: section on line 6`, and my chat gets one attachment, `M1 Analyze the dev projects: output, STOP`, with that line. The agent reads only those lines and the saved output it needs, not the whole paste.

**More:** [`SKILL.md`](skills/personal-owner-runbook/SKILL.md), [`reference.md`](skills/personal-owner-runbook/reference.md).
