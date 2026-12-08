Today every session starts with all of `core.md` (24.2k characters, injected in three SessionStart hook parts), the descriptions of all 19 personal skills, and plan-worker's 52-name `disallowedTools` string in the agent listing. Much of core.md only matters inside a plan, a run, a review walk, a handoff or a new project, and several skills are only ever started by name.

This moves those rules out of core.md into the skills and standards that already hold them, behind an "On demand" pointer, so core.md is 13.2k characters in two hook parts. Six rarely used skills become user-invoked (slash command only), and plan-worker gets a seven-tool allowlist instead of the deny list.

## Before and after

| Every session pays for | Before | After |
| --- | --- | --- |
| core.md | 24,178 chars, 3 hook parts | 13,174 chars, 2 parts |
| Listed skill descriptions | personal 5,806, workstation 314 | 4,333, 0 |
| plan-worker tools line | 1,775 chars, deny 52 | 50 chars, allow 7 |
| Tools a worker can reach | everything but the 52 | Bash, Read, Edit, Write, Glob, Grep, Skill |

## Review guide

Review tier: [study] [security], because plan-worker's tool boundary flips from a deny list to an allowlist.
Blast radius: orchestrated runs' workers (a needed tool now missing fails a unit loudly) and every session's always-on rules; prose and frontmatter, a revert is safe.
Review time: ~20 min
Docs: "Change what a skill does" applies (both plugin READMEs and plugins/README.md "A day with it" updated); "Change a manifest, hook, marketplace or loader rule" applies (maintaining.md "Writing for context"); "Change a core.md behavior a README shows" doesn't (status line, commits and branches unchanged).

1. [study] [security] [`plugins/personal/skills/personal-plan-orchestrate/claude-agents/plan-worker.md`](https://github.com/GaryRudolph/public/compare/main...claude/funny-newton-mxik3v#diff-31aae1d50858b0f595fef9f7a666d17c8e88ca64ebbdc4c6c4e92ab842c1bc65): the allowlist leaves out every MCP tool, Agent, Task and the scheduled-task tools
2. [check] [`plugins/personal/skills/personal-plan-orchestrate/tests/orchestrate_check.py`](https://github.com/GaryRudolph/public/compare/main...claude/funny-newton-mxik3v#diff-8046015a64927386f63934ea19fe1a2ecdd603b1769809d3ea39a8e8e90508fa): a missing allowlist, any `mcp__` name, a wildcard or a FORBIDDEN name fails the kit check
3. [check] [`plugins/personal/skills/personal-plan-orchestrate/tests/test_worker_guard.py`](https://github.com/GaryRudolph/public/compare/main...claude/funny-newton-mxik3v#diff-493a47c1215898f2c30a6da347aced889c7b412fe3c9de6e8432bf7c98aeb50f): the rewritten case adds each write tool, Agent, Task, a cron tool and wildcards and expects a failure; MUST_DENY still fails on the guard and matcher
4. [check] [`plugins/personal/skills/personal-standards/core.md`](https://github.com/GaryRudolph/public/compare/main...claude/funny-newton-mxik3v#diff-c1e2d2bf9b7fab8b83d3edd958794a2bf08b42577e5266e9ccf8a9673588c443): every removed bullet's rule still lives in its skill or standard; branch safety, approval, status and title, no re-asking on wakes, fish, gh, Safari and CLI identity stay
5. [check] `disable-model-invocation: true` on [`plugins/personal/skills/personal-plan-tag-tiers/SKILL.md`](https://github.com/GaryRudolph/public/compare/main...claude/funny-newton-mxik3v#diff-9f462c48d4bc20b807a52436cea7f1c569be1a98b8f3bc386ba387a023aea768), plan-change, makefile, new-project, media-preview and allowlist-scout; [`plugins/personal/skills/personal-plan/SKILL.md`](https://github.com/GaryRudolph/public/compare/main...claude/funny-newton-mxik3v#diff-27ebc901b143b7c707b6b552382d7a09d918aded1e82b3fb570bcaea8cf5e8a3) and [`plugins/personal/skills/personal-plan-orchestrate/start.md`](https://github.com/GaryRudolph/public/compare/main...claude/funny-newton-mxik3v#diff-5ff7493969440aab1f29042ce478f95b9e844306f0986198d8334d1e1c72bfaa) now read tag-tiers' SKILL.md instead of invoking it
6. [check] [`agents/lib/context-budget.py`](https://github.com/GaryRudolph/public/compare/main...claude/funny-newton-mxik3v#diff-1904337b069f3d70048503ad0072f0d7231663246f21fa7120aed7269332656d): counts only listed descriptions, caps personal at 4,600 and core.md at 14,000
7. [skim] [`plugins/maintaining.md`](https://github.com/GaryRudolph/public/compare/main...claude/funny-newton-mxik3v#diff-aad4bb4da3aef912a137902e78c539278b74c6815002faa0623cfdf56ae9ef88), [`plugins/personal/skills/personal-plan-orchestrate/scripts.md`](https://github.com/GaryRudolph/public/compare/main...claude/funny-newton-mxik3v#diff-98fe154561ac1ea1fdafd72ca520bd7cc68cad3104cd570cdb659e69b6fd9881), [`plugins/personal/skills/personal-plan-orchestrate/scripts/worker_guard.py`](https://github.com/GaryRudolph/public/compare/main...claude/funny-newton-mxik3v#diff-af17f57c859f67533a569400b84e64283867d3e13adbbb53f2976193add54dde) (comments), [`plugins/personal/README.md`](https://github.com/GaryRudolph/public/compare/main...claude/funny-newton-mxik3v#diff-21377a66ca83881799f2f5ba51b698c8e27bad7da47396c97de2172c10f3b78b), [`plugins/workstation/README.md`](https://github.com/GaryRudolph/public/compare/main...claude/funny-newton-mxik3v#diff-e6655dc8f42a76509160f1ecc9e50b90f87d29612f68dd7c56d8712986ca455b), [`plugins/README.md`](https://github.com/GaryRudolph/public/compare/main...claude/funny-newton-mxik3v#diff-8b2fec43efe67316d27984b7b6fe79569fa2e61ffdd6ed811aa114e29338b860), two retargeted citations and a description typo
8. [skip] [`plugins/personal/cursor/rules/personal-core.mdc`](https://github.com/GaryRudolph/public/compare/main...claude/funny-newton-mxik3v#diff-39a8d78a12609c027a769b918fbe42135cdb4da5ab7deaa55bb03bb12d504a79) (`make -C agents cursor-core-rule`)

## Validation

- `make -C agents -j4 -O validate test`: pass, after each commit
- `make -C agents test-orchestrate`: all suites pass, the new allowlist case included
- `context-budget.py`: listed descriptions personal 4,333, workstation 0; core.md 13,174
- session-start hook: 2 parts (9,391 and 4,492 chars), the parts test passes
- A real orchestrated run with the allowlisted worker: not run, needs a plan to execute
- Whether a user-invoked skill's description really leaves a cloud session's listing: not measured here, check `/context` in the next session

## Rollback

Revert the squash commit. Nothing persists outside the repo.

<details open>
<summary>[study] Worker tool boundary</summary>

| Tool group | Before | After |
| --- | --- | --- |
| GitHub write tools | denied by name (25) and by hook | not allowed, and denied by hook |
| Other MCP tools (GitHub reads, Slack, Drive) | allowed | not allowed |
| Session, environment, PR-watch, card tools | denied by name | not allowed |
| Agent, Task, Cron, ScheduleWakeup | denied by name | not allowed |
| A tool the harness adds later | allowed unless named | not allowed |
| WebFetch, WebSearch, ToolSearch | allowed | not allowed |

`worker_guard.py`'s Bash checks (git push, gh pr writes, release scripts) are unchanged.

</details>

<details>
<summary>[check] What left core.md, and where it lives</summary>

| Removed or shortened | Full rule in |
| --- | --- |
| Queue sessions (short form kept) | session-handover.md "Handing work to another session" |
| Take a finished change to merge-ready, review guide | `personal-ship-pr`, which runs `personal-review-guide`; review.md |
| Stack dependent PRs | git.md "Stacked PRs" |
| Walk decisions (short form kept) | `personal-walk`, solo.md "The walk" |
| Review main | codebase-review.md, `personal-codebase-review` |
| Milestone and step naming, model tiers | documentation.md "Implementation Milestones", plan-tagging.md |
| Handoff and plan files, runner scratch (folded into Runners) | `personal-handoff`, git.md "Rules" |
| Runbook page threshold | documentation.md "Runbooks", `personal-owner-runbook` |
| New projects, one repo per product | `personal-new-project`, solo.md "Repos: monorepo by default" |
| Previews | media.md, `personal-media-preview` |
| Long forms of the git, approval, wait and status bullets | git.md "Rules", solo.md "When it involves the Owner", `personal-ship-pr` "Status" |

</details>

<details>
<summary>Decisions</summary>

- Kept `personal-walk`, `personal-handoff`, `personal-owner-runbook`, `personal-review-guide` and `personal-codebase-review` model-invocable: other skills run them through the Skill tool, which can't load a user-invoked skill.
- Left `personal-ship-pr`'s name alone: it still starts on its own when work is done, so a rename to `personal-ship-it` is cosmetic and touches about 48 files. Worth its own PR if wanted.
- Left out WebFetch and WebSearch from the worker allowlist: a unit works from its spec, and the root does research.

</details>

Assisted-by: Claude Code

https://claude.ai/code/session_01BNKwNXJnkVBaqrPQgpP7Lf
