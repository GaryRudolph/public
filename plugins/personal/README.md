# personal

My coding standards and the skills that apply them. A short core loads at the
start of every session; the full standards and the skills load only when the
task needs them. It runs in Claude Code (on my Mac and in the cloud), Cowork,
Claude chat, Grok Build Desktop (formerly Cursor), Codex and Gemini CLI. The
overview and install steps are in [`../README.md`](../README.md).

Sections follow the order of the skill table there: shipping, planning,
reviewing, setting up repos, everything else. You rarely name a skill; the
agent picks one from what you say.

## personal-ship-pr

Takes a finished change from draft PR to merge-ready. It never merges itself: outside a run I merge, inside a run it reports to the root.

**You say:** "ship it", "open a PR", "get this ready to merge", or "ship it fast" for the shortcut: opened ready, no code review or review round, merge-ready once CI's first run is green.

**You get:** a draft PR whose description is the review guide, a code review at the depth the PR's tier and risk tags call for, CI fixed, the repo's docs map checked against the diff (a row the change matches gets its docs updated before the PR is marked ready), then the comments from any review the repo's rulesets request (Copilot's, say) worked in rounds until each has an outcome. It never requests a review itself: whether Copilot reviews is the GitHub organization's setting. It waits on CI and reviews itself and stops with a report: for me to merge, or, inside a run, for the root, which merges only what the merge-gate script clears. A large session hands the waiting to a small one, and after I merge it closes itself out: it starts any sessions waiting on this PR and stays 📌 while one it started is still open, then marks itself 🏁 only once a check on live state finds no child session open, no card waiting to start and no step left for me; until then it names what's left. When its prompt carries a set digest, it keeps its row there current: draft, merge-ready, merged, and what it cost. It never archives itself: a parent session archives its 🏁 children, and one with no parent waits for me.

**Example:** each finding is tiered before it's acted on. A reply on its thread opens with the tier (`` `[check]` blocking: fixed in a1b2c3d ``); a finding only in the review's body is counted in the tally instead. The closing tally reads `/code-review: [check] 2 fixed. Copilot: [study] 1 asked (export scope); [check] 2 fixed; [skim] 1 declined (why)`. A small docs PR reads `/code-review: skipped ([skim], no risk tags)`. A typo fix on a PR whose CI already went green takes the fast lane: no new round, its CI runs and any pending Copilot request cancelled by `scripts/fast_lane.py`, which reports what it cancelled or was refused, and the report says `merge or bypass`. At the end, `scripts/pr_state.py` supplies the merge-ready facts (checks, reviews, threads, mergeable state, leftover handoff files) and the agent judges them.

**More:** [`SKILL.md`](skills/personal-ship-pr/SKILL.md), [`review.md`](skills/personal-standards/standards/review.md), [`git.md`](skills/personal-standards/standards/git.md).

## personal-merge-train

Fixes a set of findings or issues unattended and hands back PRs to merge in order.

**You say:** "fix them unattended", "make everything merge ready and chain the branches", "decide for me and keep a digest".

**You get:** a digest page as soon as the train is planned, then one round of questions up front for the calls that are mine, including any place the repo's own agent rules rule out part of the train (each with options, a recommendation, and why when it goes against the skill), then PRs in merge order, each cut from `main` unless it needs an earlier PR's code, in which case it's stacked on that PR so its diff is only its own change (a train can hold several stacks, and the digest boxes each one as "Stack A", "Stack B"), each built on its tier's model and driven to merge-ready. Where the runner can start sessions and I say yes, each PR is its own session that starts the PRs waiting on it when it merges, and the train's own session ends once the first ones are running, so nothing sits open over the set; otherwise the train runs them itself and ends at each long wait with a line to resume from the digest. The digest shows the PR to merge next, the whole order, and every decision it made for me with how to undo it, each with a checkbox. When I merge one, the next is brought up to date with `main` by a merge commit so it merges cleanly: a restack for a stacked car, a plain merge for one cut from `main`.

**Example:** after I merge car 3, `restack.py` prints `result=restacked` and `files_vs_main=specs/dsl.md,packages/core/src/validator.ts`, and the digest moves "Next to merge" to car 4 once its CI is green.

**More:** [`SKILL.md`](skills/personal-merge-train/SKILL.md), [`reference.md`](skills/personal-merge-train/reference.md).

## personal-review-guide

Writes the PR description so a reviewer understands the change in about two minutes on a phone.

**You say:** "walk me through it", "write the PR description", "what should I review".

**You get:** each area of the change tagged `[study]`, `[check]`, `[skim]` or `[skip]`, a tier for the whole PR, the blast radius and review time, a `Docs:` line naming the rows of the repo's docs map the change matches and whether their docs are in the PR, and a before and after drawn from the code at the base commit and at head. A visual that fits is shown in the description (Mermaid for a diagram, before and after images for a screen or render); one that would make it excessively long keeps the key pair and links the rest. Text output such as an infrastructure plan follows the same visibility check: on a public repo only a summary of types and counts goes in the description, and the full output goes on a private page. It works in three modes: a preview at plan time, a walkthrough before the draft PR opens, and the published description.

**Example:** the terminal summary opens with `Review tier: [study], GET /v1/orders/{id} gains a field`, then `Blast radius: every orders client; additive, revert is safe` and `Review time: ~12 min`.

**More:** [`SKILL.md`](skills/personal-review-guide/SKILL.md), [`review.md`](skills/personal-standards/standards/review.md).

## personal-release

Cuts a SemVer release or a hotfix and tags it.

**You say:** "cut a release", "bump the version", "ship a hotfix", "what version is this build".

**You get:** a proposed patch, minor or major level with a sentence of evidence from the commits since the last tag. I pick the level, and the skill bumps `version.txt` and every package version together, moves the changelog entries, tags `vX.Y.Z` and pushes after I confirm. Hotfixes run from a `release/vX` or `release/vX.Y` line branch. It also sets up versioning in a repo and decides when an API contract gets a new integer major.

**Example:** `python3 scripts/release_facts.py --next minor` previews the next version. A dev build reads `X.Y.Z+<sha>`, never `X.Y.Z-<sha>`.

**More:** [`SKILL.md`](skills/personal-release/SKILL.md), [`versioning.md`](skills/personal-standards/standards/versioning.md).

## personal-plan

Writes the plan for work too big for one go, takes my review, and starts the run in a fresh session.

**You say:** "/personal-plan search-ui", "plan this", "refine the plan", "break this down into milestones". Any session that finds an ask plan-sized starts it too.

**You get:** `specs/<topic>.md` with milestones, steps tagged by `personal-plan-tag-tiers`, the PRs grouped by risk in merge order, a budget and the open questions, which it asks in a dialog or walks one at a time. Once I approve, it commits the spec (as the first commit of `run/<topic>` for an orchestrated run), asks "Start the orchestrator now?" and on yes starts one session on `Orchestrate specs/<topic>.md`, or `Execute specs/<topic>.md` for a plan one session can run, then marks itself 🏁. A list of findings becomes a plan with one milestone per group.

**Example:** "plan the search UI" ends with a six-step, two-PR plan, a short summary and the file's link; "go" starts an Opus root on `run/search-ui` and the planning session reports its link and finishes.

**More:** [`SKILL.md`](skills/personal-plan/SKILL.md), [`solo.md`](skills/personal-standards/standards/solo.md).

## personal-plan-tag-tiers

Tags each step of a plan by how hard it is and recommends how to run the plan.

**You say:** "tag the tiers", "show how complex this plan is", "how should I run this plan".

**You get:** every executable step marked `[xdeep]`, `[deep]`, `[exec]` or `[fast]`, a Shape section listing the files the plan will create and modify, and an `## Execution` section recommending one of three ways to run it (this session, this session with subagents, or the orchestrator), with the model and effort. A plan that lands as several PRs is one orchestrator run, with the PR split noted in the recommendation. When `personal-plan` or the orchestrator calls it, it returns after the readout; when I call it, it asks which way to run. The tags stay honest: they never change to suit a model swap. It runs no step itself.

**Example:** the readout prints the tier sequence, such as `xdeep, deep, exec, exec, fast, fast, deep`, with a one-line reason for each `[deep]` step.

Which model and effort each tier runs, and what each step up buys, is in the [Plan Execution](skills/personal-standards/standards/README.md#plan-execution) entry of the standards README.

**More:** [`SKILL.md`](skills/personal-plan-tag-tiers/SKILL.md), [`plan-execution.md`](skills/personal-standards/standards/plan-execution.md).

## personal-plan-model-tiers

Runs a tagged plan with a stop at every model change, so I swap the model by hand.

**You say:** "split a plan by model tier", "stop when the model should change", "STOP-and-swap".

**You get:** the steps grouped into waves so a short cheap run doesn't force a model swap, a STOP marker at each tier boundary naming the next model, and a copy-pasteable handoff prompt to start the next wave. I use it when the harness can't set a model per subagent. It tags the plan first if nobody has.

**Example:** a plan with a `[deep]` design wave then `[exec]` build waves gets one STOP between them, with the prompt to paste after switching models.

**More:** [`SKILL.md`](skills/personal-plan-model-tiers/SKILL.md), [`plan-execution.md`](skills/personal-standards/standards/plan-execution.md).

## personal-plan-orchestrate

Runs an approved plan from its milestone file, for hours, without me.

**You say:** "Orchestrate specs/<topic>.md" (the planning session usually starts it for me), "run the plan", "resume the run".

**You get:** one root session on Opus high that works `specs/<topic>.md` on its own `run/<topic>` branch. It builds each wave itself, in subagents on each step's model, or in child sessions, each in its own worktree. Every PR gets one Sonnet driver that opens it, runs code review and CI fixes, and reports back only when it is merge-ready, blocked or merged. The root merges only what the merge-gate script clears, stacks on a PR that waits for me instead of stopping, and logs every call the plan didn't make with how to undo it. I'm needed at a check-in: one summary, then a walk of the queue, one item per turn. If the root dies, a fresh session resumes from the file. `Execute specs/<topic>.md` runs a plan small enough for one session, with none of that.

**Example:** the file opens with `Status: running, 2026-12-07 04:16 UTC. PR 1 merge-ready, waiting for the Owner; PRs 2 and 3 building, stacked on it. Next: the m2 check-in. Owner: not needed.`, and its `## PRs` table lists every PR in merge order with its tier and its state (`draft`, `ready`, `merged by root`, `merged`).

**More:** [`SKILL.md`](skills/personal-plan-orchestrate/SKILL.md), [`solo.md`](skills/personal-standards/standards/solo.md).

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

**You get:** the session that holds the items runs the walk itself, with no card queued: the orchestrator at a check-in, or the codebase review once its PR is merge-ready. For each item, one message: `3 of 26 · r1.f17 · decision · medium`, the problem, the options and their trade-offs, and a before/after when it helps, then a reply line (**(a)** fix (recommended) **(b)** accept **(c)** defer **(d)** later, or something else?) I answer with a letter or my own words, since a dialog can hide the item in the app. I can attach screenshots as I go. Each answer is saved before the next item (in a run, on the item in the milestone file; elsewhere in a walk file, committed), so a new session resumes at the first open item. It ends with a tally and, outside a run, a summary posted on the source and the fixes handed to `personal-plan`. It never fixes anything itself.

**Example:** a walk file entry reads `## r1.f18 No CI runs make test on agent-authored PRs`, `Outcome: decided: required test.yml on Ubuntu with sops and age`.

**More:** [`SKILL.md`](skills/personal-walk/SKILL.md), [`codebase-review.md`](skills/personal-standards/standards/codebase-review.md).

## personal-new-project

Starts a project on current versions, laid out to my standards.

**You say:** "start a new project", "scaffold a service", "bootstrap a new repo".

**You get:** a proposed stack, then every language, runtime, framework and library version looked up from its registry during the session (the agent's training data is months stale), with end-of-life dates checked. I approve the version table, and it scaffolds the layout, tests, docs, Makefile and git setup, then applies `personal-repo-baseline`. It is not for upgrading an existing repo.

**Example:** `python3 scripts/latest_versions.py eol:python pypi:fastapi pypi:pytest npm:react` prints what each registry says, with the URL it asked.

**More:** [`SKILL.md`](skills/personal-new-project/SKILL.md), [`architecture.md`](skills/personal-standards/standards/architecture.md).

## personal-repo-baseline

Audits and applies the per-repo settings the plugin can't carry.

**You say:** "repo baseline", "squash merge settings", "CI doesn't run on drafts", "add a docs map".

**You get:** a dry-run report first, then fixes repo by repo with my confirmation. The baseline covers `.claude/settings.json`, GitHub's squash-only merge settings, a PR template laid out as a review guide, Copilot review instructions, CI that runs on draft PRs, and the docs map in `AGENTS.md` with a CI link check. Where an organization's infrastructure repo manages its repos' GitHub settings, the merge settings are checked, not changed: the fix is proposed as a change to that repo's repos map. Re-running brings a repo up to the current baseline.

**Example:** after it runs, PRs squash-merge with the title and description as the commit on `main`, and the PR template opens with the review guide.

**More:** [`SKILL.md`](skills/personal-repo-baseline/SKILL.md), [`git.md`](skills/personal-standards/standards/git.md), [`documentation.md`](skills/personal-standards/standards/documentation.md), [`infrastructure.md`](skills/personal-standards/standards/infrastructure.md).

## personal-makefile

Aligns project Makefiles to one target vocabulary.

**You say:** "align makefiles", "audit make targets", "standardize makefile".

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

## personal-my-voice

Drafts email, Slack and one-pagers the way I write them.

**You say:** "in my voice", "write this as me", "reply as me".

**You get:** a draft in my tone and length: the point first, as few words as carry it. Email outside the company opens with the first name and a comma on its own line (a cold note to a vendor or support desk opens "Hey there,") and runs one to four sentences; a support question leads with the setup and what's been checked. Internally it is a little self-effacing and dry. No em dashes, no "leverage" or "robust", no closing summary. I read and send every draft myself.

**Example:** a quick acknowledgement drops the greeting: "Thanks, I'll take a look." A go-ahead to a colleague can be "Punch it, Chewie."

**More:** [`SKILL.md`](skills/personal-my-voice/SKILL.md), [`documentation.md`](skills/personal-standards/standards/documentation.md).

## personal-media-preview

Makes phone-sized previews of renders, video and 3D before I see them.

**You say:** "make a preview", "make a clip", "contact sheet", "flyover", "show me the result".

**You get:** a 720p H.264 clip of 10 seconds or less (a labelled flyover up to 60), stills at 2048 px or less, a contact sheet of a video's frames, or a decimated GLB for an interactive 3D artifact. Each stays within the size caps and prints a JSON fact line. A source that is too long is sped up to fit, or cut to the span that matters, and the agent checks the contact sheet before reporting.

**Example:** `python3 scripts/preview.py clip render.mp4 -o render-clip.mp4` writes a clip of 8 MB or less.

**More:** [`SKILL.md`](skills/personal-media-preview/SKILL.md), [`media.md`](skills/personal-standards/standards/media.md).
