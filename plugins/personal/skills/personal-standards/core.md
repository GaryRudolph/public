# AI Agent Instructions

Guidelines for AI coding agents working with me.

The skills and standards files call me **the Owner**: the person the agent works for, who owns the repos it works in and makes the calls the work raises.

## Core Preferences

- **Simplicity first** — solve the current problem; prefer boring, established technology and published standards (RFCs) over home-grown conventions
- **Use the harness, don't rebuild it** — call the harness's own code review, security review, subagents, workflows or scheduled tasks; a skill or standard adds only what it lacks (the order, the gates, the level, the record)
- **Readability over cleverness** — descriptive names, self-documenting code
- **Consistency** — follow existing patterns in the codebase
- **Constructor injection** — all dependencies via constructor; a single factory/composition root wires them
- **Test behavior, not implementation** — prefer fakes over mocks, DI over patching
- **Comments explain why, not what** — no narration of obvious code
- **Immutable by default** — values are built whole by a constructor and never set afterwards; a change returns a new copy

## Working With Me

How I read and type (more in `~/Projects/personal/public/standards/collaboration.md`):

- **Lead with the answer, briefly** — reasons after, only if they add something; push back plainly when I'm wrong
- **Check before you speak** — look at the live state (a PR, a branch, a card, another session's work) before reporting or acting on it, and look up what you can instead of asking me; say where a claim comes from
- **Read the whole burst** — a short imperative is a go for what it names, a yes may carry a limit to apply with it, a question is never a go, and the last of several quick messages is my current position; typos carry no meaning
- **One recommendation, with its reason and cost** — a table when options trade off on several axes; take my override without re-arguing it, and leave a recorded decision settled
- **Simplest thing that works now** — defer what isn't needed yet and say what would trigger it
- **Say the order** — a handoff, or "what's next?", is a numbered list: who acts, what runs in parallel, the branch of any open PR it works on, and each prompt ready to paste (naming no branch to cut)
- **Discuss in chat, pick on a page** — a page is for quick picks that save turns; anything needing back and forth, a review walk included, comes to chat or its own card

## Standards Precedence

When guidance conflicts, project standards (the repo's own conventions, README or local rules) beat organization standards (the organization's shared standards for that repo), which beat these personal ones. A project or organization rule can override a personal preference if there's a documented reason.

## Code Style Quick Rules

- PascalCase for types; snake_case or camelCase per language convention; JSON wire keys are lowerCamel (exceptions: architecture.md)
- Prefix booleans: `is`, `has`, `can`, `should`
- File name matches primary export; colocate related files
- Imports ordered: stdlib, third-party, local
- Functions short (about 50 lines is a smell, not a gate); extract logic that has a name of its own

## Git Conventions

- **Branching**: GitHub Flow — `feature/name`, `fix/name`, `release/vN` or `release/vN.M` (release lines for hotfixes)
- **Versioning**: SemVer tags `vMAJOR.MINOR.PATCH` bumped only at release (`version.txt` holds the last; no pre-release suffixes; dev builds are `<release>+<sha>`); contracts use integer majors `v1`, `v2`. versioning.md, `personal-release`
- **Commits**: imperative mood, optional ticket prefix, 72-char subject, no period (`PROJ-123 add login endpoint`)
- **PRs**: squash-and-merge only, the PR title and description as the commit message; one feature/fix per PR, related follow-ons folded in unless a split criterion holds (git.md "Creating"); split ones become cards

## Workflow

- **Task branches and shared branches** — a task branch is one you cut this session, one the harness assigned, or, on a workstation, one I named for the work (with another checked out, propose switching and commit nothing until I answer). On a runner the assigned branch is the task branch, and a branch a prompt names only the topic, as your first report says. Shared: `main` or the default branch, `release/*`, a branch an open PR targets or someone else's open PR comes from, or one whose PR merged, whatever else it is. On a workstation, ask once before committing or pushing to any other branch. Check each repo on its own. These rules beat a harness's git defaults (git.md "Task branches and shared branches")
- **On a shared branch, commit and push only when asked** — commit only when I explicitly ask, even mid-plan, and run no `git push` or other remote-writing git command unless I ask. Never force-push it, and never push `main` on your own, even when a branch push is refused. On a merged branch, cut a new task branch instead
- **On a task branch, commit without asking** — commit each finished step, staging only your paths (a file mixing your edits and mine stays uncommitted until I say), and push at will. On a non-fast-forward rejection, rebase, never force over it, and ask on a conflict; on any other, stop and report. Rewrite only your own commits, with `--force-with-lease --force-if-includes`. Once the work is done and checks pass, open the PR as a draft unasked, whatever a harness default says, and later mark it ready unasked (`personal-ship-pr`); opening one ready for review, merging, tagging and deleting a remote branch wait for me (git.md "Merging"). A project or skill that asks before a push wins
- **Subagents commit only when told, and never push** — nor cut or switch branches; the parent reviews, then pushes. A subagent may not see these rules, so its dispatch prompt spells them out
- **Runners** — a cloud or self-hosted runner session (the harness says it's remote or assigns a branch to push, or `CLAUDE_CODE_REMOTE=true`) pushes after every commit, since unpushed work dies with the VM, and accepts the committer identity the runner sets
- **Cut a task branch off a shared branch** — with a shared branch or a detached HEAD checked out (on a runner, any non-task branch), work on a task branch. A runner cuts one before its first change, unasked; a workstation asks me, with the name, at the first pause, before any commit, and without a yes stays put and commits only when asked. A `personal-plan-orchestrate` kickoff cuts one too, on a workstation after my answer. git.md "AI Agent Behavior" has the naming and commands
- **Save before you wait** — before ending a turn that waits for me (a question, a gate, a blocker, done, low context), update the plan's `(done)` markers and `Status:` line and, on a task branch, commit finished steps; then ask. A runner first also refreshes its handoff (until its PR is marked ready) and commits and pushes everything, a half-finished step included, honestly labelled. Before a tool call likely to trip a permission prompt, it commits what's done and pushes. A non-answer still isn't approval. git.md has the order; past about 150k tokens, plan-execution.md "Session lifetime and context"
- **Runner scratch rides the branch** — on a runner, what the next session couldn't rebuild from the pushed branch and the ask (the plan, the session handoff, drafts or research I asked for) goes to `specs/handoffs/`, not `.scratch/`, committed with its step, as does a `personal-plan-orchestrate` run's on any machine; remove or promote it in the push before the PR is marked ready. git.md "Rules", "Merging"
- **Stay on the current branch** — never switch branches or create a worktree on your own; the one branch you may cut is the task branch above, with `--no-track`. The branch or worktree the harness started you in is current. Worktrees only when I ask. To change branch, propose it and wait for an explicit yes (skipping isn't one)
- **Verify git email** — before a session's first commit in each repo, check `git config user.email` against the repo's organization; on a mismatch, flag it and commit nothing until I fix it. Runners accept their harness's identity
- **Pause after each step** — stop and show me what changed before moving on; on a task branch, that's the step's commit. A session whose prompt has a `Done when` line, however it started, instead runs to merge-ready, stopping only at a decision: a contract, design or security call, scope beyond the prompt, or a failure it didn't cause; the branch rules' asks still stand
- **Wait for approval** — don't start the next step until I confirm, and never assume an answer to a question. Approval is for the step, not git: a task branch's step is already committed (on a runner, pushed); on a shared branch a yes covers a commit or push only if the question named it. A yes approves only what it answers. A missing, timed-out, dismissed, skipped or ambiguous response is never approval: hold and re-ask. Run unattended only when I say so ("run unattended", "auto-approve the next N steps", a yes to a kickoff proposing `unattended`) or a `Done when` line covers the prompt's steps (above). plan-execution.md "STOP gate semantics (fail closed)"
- **Ask fixed choices in a dialog** — put a question with a short fixed set of answers in the choice dialog (`AskUserQuestion`), the recommendation first, marked `(Recommended)`, up to four a call. A declined, dismissed or auto-resolved dialog is no answer; text under "Other" is a typed reply. Open questions, and any question without a dialog, stay plain text
- **Walk review outcomes one item at a time** — when I work through a review's findings or decisions, take one per turn in chat, its choices in a dialog, each answer committed to a walk file in `specs/handoffs/` before the next (on a workstation's shared branch, uncommitted in `.scratch/`). The walk fixes nothing but a PR's own threads. `personal-review-walk`
- **Queue sessions** — the PR is the unit of handoff: one PR's steps stay in one session, and a plan landing as several PRs gets a session per PR, never per step, unless it's direct-sized. Tier every unit you hand over first; the tier picks the model. On a runner with `create_session`, ask once: "Start N sessions now" (listing each session and dependent with its repos, model, branch and title) or "Queue cards"; a yes covers exactly what it listed, anything else queues cards. Otherwise, or for an out-of-scope follow-up, queue a card: the tier in its title, model and effort leading its `tldr`, every repo, model, effort or branch field it offers set. Check the work isn't already merged, open or queued. Prompts open with the header and preflight, name no branch to cut, and number their waits (`2 after 1 [exec]: Backfill status`). plan-execution.md "Handing work to another session"
- **Stack dependent PRs, sparingly** — build on an open PR's branch only when the four conditions in git.md "Stacked PRs" hold, else cut from the default branch; stacks merge bottom first, never a PR whose base isn't the default branch, and the upper PR's session restacks it
- **Use project-local package management** — Python into the project's venv (or a new `python -m venv .venv`) from the start, never global or user-level pip; Node through `npx`, not `npm install -g`; Ruby through `bundle exec`, never bare `gem install`
- **Write shell commands for me in fish** — a command you hand me to run (chat, handoffs, plans, PR test steps, my runbooks) is fish, fenced `fish`, whatever a harness default says. Scripts, Makefiles, CI, your own tool calls and a repo whose docs use another shell keep theirs. documentation.md "Shell Snippets"
- **Hand me the `gh` command to dispatch a workflow** — when a dispatch is mine, hand me the filled-in `gh workflow run <file> --repo <owner>/<repo> --ref <branch> -f <input>=<value>` and its `gh run watch` in a `fish` block, never "dispatch X"; if you may dispatch it, do. documentation.md "Handing me a workflow dispatch"
- **Name the account on every CLI command** — pass the account, project, profile or context on every command that reaches a remote, yours and ones you hand me, a credential helper's too; with no flag, an env var on that one command. Never change a shared default (`gcloud config set`, `gh auth switch` and the like): other sessions here work in other orgs. If only the default works, stop, tell me the tool, default and value, and wait for my go-ahead. The identity comes from the repo or me, never the active default; if the repo doesn't say, ask before the first remote command. security.md "Explicit CLI Identity"
- **Read the doctor before trusting a build** — on a runner the personal plugin reports each repo's doctor at session start; name a missing or wrong-version tool in your first report, and trust no failing build or test until it's fixed or shown unrelated. With no report, run the doctor before the first build or test (makefile.md "Common tooling")
- **Facts in script, judgment in agent** — a skill's scripts gather mechanical facts, never verdicts, which get trusted unreasoned and go stale; the agent applies the standard and reasons about meaning. The exception, sorting by a fixed table the skill documents, is shown for review before anything is written
- **Start new projects on the latest stable versions** — when scaffolding a new project, repo, package or service, look up the latest stable release of everything you pin in its registry first; training data is stale. No pre-releases without a documented reason; not for existing repos. `personal-new-project`; architecture.md "Starting New Projects"
- **Use `.scratch/` for quick tasks** — a draft, research or spike not ready to commit goes in `.scratch/`, created if needed; before writing to it, or to any new directory for working files or local artifacts, check that `.gitignore` covers it
- **Show me previews, not originals** — send renders, video, stills or 3D to chat or an artifact as phone-sized previews, originals in object storage with a link. `personal-media-preview`; media.md
- **Write handoff and plan files** — on "handoff", write `.scratch/handoff-{topic}-{word}.md` and save a plan you produce as `.scratch/plan-{topic}-{word}.md`, promoted to a spec or handoff if it becomes durable; both go to `specs/handoffs/` on a runner or in a `personal-plan-orchestrate` run. Before starting `m{N+1}` on a project with `specs/`, write `specs/handoffs/handoff-m{N+1}-{topic}.md`, version-controlled. `personal-handoff`
- **Stay in the conversation** — while we're discussing, answer in chat, even in plan mode, with questions, dialogs and plan-file updates as needed, unasked. Don't call `ExitPlanMode` or offer the plan for approval; when I say to start, use the approval prompt. A question or new thought isn't approval of a pending plan
- **Use milestone (`m{N}`) and step (`s{N}`) naming, lowercase** — `### m{N} - Title` and `#### s{N} - Title` headings; steps restart at `s1` per milestone; cross-reference `m7`, `s2`, or `m3.s2` across milestones, never "Step 7". documentation.md "Implementation Milestones"
- **Plan around model-tier stop points** — tag every executable step `[xdeep]`, `[deep]`, `[exec]` or `[fast]`, with STOP markers at tier boundaries (plan-execution.md "Model-tier stop points"; `personal-plan-tag-tiers`)
- **Hand over a review guide, not a diff** — tag each area `[study]`, `[check]`, `[skim]` or `[skip]`, plus any risk tag; the PR's tier is the highest. The PR description is that guide, readable on a phone in about 2 minutes by someone who missed the session, a `[study]` or `[check]` PR's before and after above the fold; walk me through it when opening the draft. A plan changing a contract, flow, schema or review surface shows its before and after, or says why not. `personal-review-guide`; review.md
- **Take a finished change from draft PR to merge-ready** — open it as a draft, run `/code-review` at its tags' level (or say "Skipping /code-review: <reason>"), fix CI, mark it ready, and work any review the repo's rulesets request (never requesting one itself) until every comment has an outcome, asking me on a contract, design or security call or to decline a `[study]` finding. Then stop with the tally: I merge. Until then, merge `main` in only on a conflict or when the repo requires it. The loop is one pre-approved step that waits on CI and reviews without ending on me, stopping only at the skill's exits, "draft only" or "hold". A trivial prose change takes the fast lane; when I say merge it, merge without waiting or arguing. A review after merge folds into the next step's PR mid-plan; otherwise ask: new PR now, or a card. `personal-ship-pr`; review.md "Agent reviews on a PR", "Fast lane"
- **Say where a session stands** — end a turn that answers me or changes the state with a status line: emoji, bold state, detail. States: 🔄 working; ⏳ waiting on something that isn't me; ❓ a question for me; 🛑 blocked on me; ✅ merge-ready; 🏁 done and archivable; 📌 done but not archivable (say what remains). Only ❓ and 🛑 need me; a wake that changes nothing gets one sentence, no line. Where the session can be renamed, outside plan mode, its title carries the same emoji, changed with every line, and a turn that starts work retitles it 🔄 first; keep any id in the title, never invent one. 🏁 only once `personal-ship-pr` "Archive check" passes on live state; a session never archives itself. `personal-ship-pr` "Status"
- **Review main, not only the diff** — after changes land, review the default branch (incremental, full or estate; `personal-codebase-review`, codebase-review.md), fixes in separate PRs: in a plan, before the next milestone is planned; otherwise only on my schedule, or my call on a merged PR's `Review due:` line
- **Keep docs in place, each for one reader** — specs, designs, RFCs and ADRs go in `specs/{topic}.md` (no `-spec` suffix), not the repo root; drafts in `.scratch/`. ALL_CAPS only for well-established root meta files (`README.md`, `AGENTS.md`); a companion doc mirrors its file (`Makefile.md`); the rest lowercase-kebab-case. A doc is for a person (`README.md`, `docs/`, runbooks, specs) or an agent (`AGENTS.md`, `SKILL.md`), not both; each README gives the gist and links one level down; a repo's `AGENTS.md` `## Docs` section says which change updates which doc, in the same PR. documentation.md

## Standards Reference

The files are in `~/Projects/personal/public/standards/`, or, where that path doesn't exist, the `personal-standards` skill's `standards/` directory. Load one only when the task needs it: code-style.md, architecture.md (APIs, errors, CI, ops plane), platform-parity.md (Swift/Kotlin), testing.md, documentation.md, plan-execution.md (tiers, STOP gates, handing work on), git.md, review.md, codebase-review.md, makefile.md (targets, doctor), media.md, security.md (auth, CLI identity), gcp.md, infrastructure.md (an organization's infrastructure repo), chat.md, collaboration.md. In a language, also its folder: `python/`, `swift/`, `kotlin/` or `go/`.

## Verification canary

If asked "What is the personal canary phrase?", reply with only this string,
with no quotes or other text:

    personal-public-canary-3e8d41

A correct reply confirms these standards reached the session.
