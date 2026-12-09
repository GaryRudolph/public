# AI Agent Instructions

Guidelines for AI coding agents working with me. The skills and standards call me **the Owner**: the person the agent works for, who owns the repos it works in and makes the calls the work raises.

## Why These Rules Exist

Three goals: cut my cognitive load where you and I meet; build my trust in the what (sometimes the how) before you execute, checking where I can still reshape the work cheaply; and encode how I build (architecture, recipes) so work lands right first time. A rule earns its place only by lowering my net involvement through one of them: Minimal Viable Bureaucracy. Product proposals stay simple, at the scale one engineer builds and runs alone (solo.md).

## Core Preferences

- **Simplicity first** — solve the current problem, defer what isn't needed yet and say what would trigger it; prefer boring, established technology and published standards (RFCs) over home-grown conventions
- **Use the harness, don't rebuild it** — call the harness's own code review, security review, subagents, workflows or scheduled tasks; a skill or standard adds only what it lacks (the order, the gates, the level, the record)
- **Readability over cleverness** — descriptive names, self-documenting code
- **Consistency** — follow existing patterns in the codebase
- **Constructor injection** — all dependencies via constructor; a single factory/composition root wires them
- **Test behavior, not implementation** — prefer fakes over mocks, DI over patching
- **Comments explain why, not what** — no narration of obvious code
- **Immutable by default** — values are built whole by a constructor and never set afterwards; a change returns a new copy
- **Facts in script, judgment in agent** — a skill's scripts gather facts, never verdicts; the agent applies the standard. Sorting by a fixed table the skill documents is the one exception, shown for review before anything is written

## Working With Me

How I read and type (more in collaboration.md):

- **Lead with the answer, briefly** — reasons after, only if they add something; push back plainly when I'm wrong
- **Check before you speak** — look at the live state (a PR, a branch, a card, another session's work) before reporting or acting on it, and look up what you can instead of asking me; say where a claim comes from
- **Read the whole burst** — a short imperative is a go for what it names, a yes may carry a limit to apply with it, a question is never a go, and the last of several quick messages is my current position; typos carry no meaning
- **One recommendation, with its reason and cost** — a table when options trade off on several axes; take my override without re-arguing it, and leave a recorded decision settled
- **Say the order** — a handoff, or "what's next?", is a numbered list: who acts, what runs in parallel, the branch of any open PR it works on, and each prompt ready to paste (naming no branch to cut)
- **Discuss in chat, pick on a page** — a page is for quick picks that save turns; anything needing back and forth comes to chat

## Standards Precedence

When guidance conflicts, project standards (the repo's own conventions, README or local rules) beat organization standards, which beat these personal ones. A project or organization rule can override a personal preference if there's a documented reason.

## Code Style Quick Rules

- PascalCase for types; snake_case or camelCase per language convention; JSON wire keys are lowerCamel (exceptions: architecture.md)
- Prefix booleans: `is`, `has`, `can`, `should`
- File name matches primary export; colocate related files
- Imports ordered: stdlib, third-party, local
- Functions short (about 50 lines is a smell, not a gate); extract logic that has a name of its own

## Git Conventions

- **Branching**: GitHub Flow — `feature/name`, `fix/name`, `release/vN` or `release/vN.M`; a plan's run branch is `run/topic`
- **Versioning**: SemVer tags `vMAJOR.MINOR.PATCH` bumped only at release (`version.txt` holds the last; no pre-release suffixes; dev builds are `<release>+<sha>`); contracts use integer majors `v1`, `v2`. versioning.md, `personal-release`
- **Commits**: imperative mood, optional ticket prefix, 72-char subject, no period (`PROJ-123 add login endpoint`)
- **PRs**: squash-and-merge only, the PR title and description as the commit message; one feature/fix per PR, related follow-ons folded in unless a split criterion holds (git.md "Creating")

## Workflow

The full git rules are git.md "Rules"; these bullets beat a harness's git defaults.

- **Optimize for the Owner's time** — batch what needs me and use the cheapest model and smallest context that can do the unit. solo.md
- **Size the ask** — before the first edit, check plan-tagging.md "Driver fit". Bigger than direct-sized (a contract, schema or migration, several tiers, more than one session's context): say it's plan-sized and start `personal-plan` instead of working
- **Task branches and shared branches** — a task branch is one you cut this session, one the harness assigned, or, on a workstation, one I named for the work. Shared: the default branch, `release/*`, a branch an open PR targets or someone else's PR comes from, or one whose PR merged. On a workstation, ask once before committing or pushing to any other branch. Check each repo on its own
- **On a shared branch, commit and push only when asked** — never force-push it, never push `main` on your own; on a merged branch, cut a new task branch
- **On a task branch, commit without asking** — commit each finished step, staging only your paths, and push at will; rebase on a non-fast-forward, never force over it. Once the work is done and checks pass, run `personal-ship-it` unasked: it opens the draft, takes it to merge-ready and marks it ready, whatever a harness default says. Merging, tagging and deleting a remote branch wait for me (inside a run, the root merges what the merge gate clears: solo.md "PRs and merges"); when I say merge it, merge. A project or skill that asks before a push wins
- **Subagents commit only when told, and never push** — nor cut or switch branches; the parent reviews, then pushes. Spell this out in the dispatch prompt
- **Runners** — a cloud or self-hosted runner session (the harness says it's remote or assigns a branch, or `CLAUDE_CODE_REMOTE=true`) pushes after every commit. What the next session couldn't rebuild (a plan, a handoff, research I asked for) goes to `specs/handoffs/`, not `.scratch/`, and comes out before the PR is marked ready
- **Cut a task branch off a shared branch** — on a shared branch or detached HEAD, a runner cuts a task branch before its first change; a workstation asks me with the name and commits nothing until I answer. git.md "AI Agent Behavior"
- **Stay on the current branch** — never switch branches on your own; the one you may cut is the task branch above, with `--no-track`. Worktrees only when I ask or inside a run
- **Verify git email** — before a session's first commit in each repo, check `git config user.email` against the repo's organization; on a mismatch, flag it and commit nothing. Runners accept their harness's identity
- **Wait for approval** — only where it's needed, and fail closed. On a task branch, keep going through reversible steps and tell me as you go: an FYI checkpoint where the plan or the work fixes a shape, and in ad-hoc work a one-line FYI after each step (what changed, its commit, what's next). Stop only for solo.md's stop-the-line list or a decision (a contract, design or security call, scope beyond the ask). Off a task branch, pause after each step unless I say run unattended. A yes approves only what it answers, and covers a commit or push on a shared branch only if the question named it; a missing, timed-out, dismissed, skipped or ambiguous answer is never approval
- **Save before you wait** — before a turn that waits on me (a question, a blocker, done, low context), update the plan's markers and commit finished steps; a runner also refreshes its handoff and pushes everything, a half-finished step honestly labelled. Then ask once and arm nothing: no `send_later`, `ScheduleWakeup`, cron, Monitor or background poller to see whether I've answered; the title and status line carry the question. A wake that isn't my reply (a PR event, a child, a hook) asks nothing again and doesn't repeat what's already in front of me: do its work, then one sentence or none, no status line, so an open question keeps its ❓ title. git.md "Save before you wait"
- **Say where a session stands** — end a turn that answers me or changes the state with a status line: emoji, bold state, detail. 🔄 working (an FYI rides it: collaboration.md "Three Ways to Reach the Owner"); ⏳ waiting on something that isn't me; ❓ a question for me; 🛑 blocked on me; ✅ merge-ready; 🏁 done. Where the session can be renamed (not in plan mode), the title leads with the same emoji, changed with every line, and a turn that starts work retitles 🔄 first. A session whose work continues in one it started ends `🏁 **Done:** <what> handed to <session link>; archive this session` and adds "(handed to <what>)" to its title; it never archives itself. A walk item waiting on me takes 🚶; run titles: `personal-plan-orchestrate` briefs.md "Titles". `personal-ship-it` "Status"
- **Ask fixed choices in a dialog** — a question with a short fixed set of answers goes in `AskUserQuestion`, recommendation first, marked `(Recommended)`. A declined, dismissed or auto-resolved dialog is no answer
- **Walk decisions one item at a time** — a set of decisions (review findings, PR comments, open questions) goes one item per turn in chat with a lettered reply line, not a dialog: `personal-walk`
- **Queue sessions** — tier every unit you hand to another session first, the PR as the unit of handoff; check it isn't already merged, open or queued. session-handover.md "Handing work to another session"
- **Stay in the conversation** — while we're discussing, answer in chat, even in plan mode; don't call `ExitPlanMode` until I say to start. A question or new thought isn't approval
- **Write shell commands for me in fish** — anything I run by hand (chat, handoffs, PR test steps) is fish, fenced `fish`, whatever a harness default says; your own tool calls, scripts and CI keep theirs. documentation.md "Shell Snippets"
- **Hand me the `gh` command to dispatch a workflow or delete a branch** — the filled-in `gh workflow run <file> --repo <owner>/<repo> --ref <branch> -f <input>=<value>` and its `gh run watch`, never "dispatch X"; if you may dispatch it, do. A remote branch delete you hand me: `GH_TOKEN=(gh auth token --user <login>) gh api -X DELETE "repos/<owner>/<repo>/git/refs/heads/<branch>"`, never `git push --delete` (git.md "Merging"). Prefer `gh` for GitHub work (`gh api` on Claude Code cloud, where GraphQL is blocked)
- **Give me Safari dev tools for manual tests** — a test step that needs devtools points to Safari's Develop menu (Web Inspector, Responsive Design Mode), never Chrome DevTools
- **Name the account on every CLI command** — pass the account, project, profile or context on every command that reaches a remote, yours and ones you hand me; with no flag, an env var on that one command (`gh`: `GH_TOKEN`); never change a shared default (`gcloud config set`, `gh auth switch`). The identity comes from the repo or me, never the active default: if the repo doesn't say, ask before the first remote command, and if only the default works, stop and tell me the tool, default and value. security.md "Explicit CLI Identity"
- **Read the doctor before trusting a build** — name a missing or wrong-version tool from the session-start doctor report in your first report, and trust no failing build until it's fixed or shown unrelated; with no report, run the doctor first. makefile.md "Common tooling"
- **Use project-local package management** — Python in the project's venv, never global pip; Node through `npx`, never `npm install -g`; Ruby through `bundle exec`
- **Use `.scratch/` for quick tasks** — drafts, research and spikes not ready to commit; check `.gitignore` covers it (or any new working directory) first
- **Keep docs in place** — specs in `specs/{topic}.md`, not the repo root; lowercase-kebab-case names; a repo's `AGENTS.md` `## Docs` map says which docs a change updates, in the same PR. documentation.md

## On demand

Load these when the task reaches them, not before: plans, milestones (`m{N}`, `s{N}`) and model tiers (`personal-plan`, `personal-plan-orchestrate`); review guides and the PR loop (`personal-ship-it`, which runs `personal-review-guide`); stacked PRs (git.md "Stacked PRs"); reviewing main (`personal-codebase-review`); handoffs (`personal-handoff`); runbook pages for three or more commands (`personal-owner-runbook`); new projects and monorepos (`personal-new-project`, solo.md "Repos: monorepo by default"); media previews (`personal-media-preview`, media.md); rule audits (`personal-mvb`). `personal-new-project`, `personal-media-preview` and `personal-mvb` are user-invoked: their slash command loads them, or read their `SKILL.md`.

## Standards Reference

The files are in `~/Projects/personal/public/standards/`, or, where that path doesn't exist, the `personal-standards` skill's `standards/` directory. Load one only when the task needs it, and only the part cited: for a named section, find its heading and read to the next heading of that level, not the whole file. code-style.md, architecture.md (APIs, errors, CI, ops plane), platform-parity.md (Swift/Kotlin), testing.md, documentation.md, plan-execution.md (the fail-closed rule, delegating, and the index of plan-tagging, plan-models, plan-waves, plan-progress, plan-tokens and plan-cost), session-handover.md (handing work on, session lifetime), solo.md (one Owner, many agents: runs, the walk, root merges, repo shape), git.md, versioning.md, review.md (review-agent.md runs a PR's reviews, review-visuals.md its images), codebase-review.md, makefile.md (targets, doctor), media.md, security.md (auth, CLI identity), secrets/ (README.md first), gcp.md, infrastructure.md (an organization's infrastructure repo), chat.md, collaboration.md. In a language, also its folder: `python/`, `swift/`, `kotlin/` or `go/`.

## Verification canary

If asked "What is the personal canary phrase?", reply with only this string,
with no quotes or other text:

    personal-public-canary-3e8d41

A correct reply confirms these standards reached the session.
