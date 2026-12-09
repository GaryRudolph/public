# Plan Execution

How multi-step plans run across models of different cost and capability: tagging steps by tier, grouping them into waves, delegating to subagents at tier boundaries, estimating cost and counting tokens, and the fail-closed rule that keeps the Owner in control. The skills implement it in two layers: `personal-plan-tag-tiers` tags steps and records how to run the plan, and `personal-plan-orchestrate` runs an approved plan from its milestone file ([solo.md](solo.md)).

This file holds the rules every reader needs: the fail-closed rule and delegating. The rest is split by reader; read only the file the task needs.

Inside a run, [solo.md](solo.md) wins where it differs. The plan's approval is the run's approval, nothing stops for a model swap, and the milestone file is the one record of steps, PRs, decisions and budget.

| File | Holds | Read when | Size |
| --- | --- | --- | --- |
| [plan-tagging.md](plan-tagging.md) | Tiers and their checklists, tag placement, Shape, driver fit, the execution recommendation | tagging a plan, choosing how to run it | 17 KB |
| [plan-models.md](plan-models.md) | Model picker, model price table (dated) | naming the model and effort for a tier, pricing tokens | 17 KB |
| [plan-waves.md](plan-waves.md) | The no-thrash rule | grouping tagged steps into waves | 2 KB |
| [plan-progress.md](plan-progress.md) | Marking steps done | marking a step done in a plan or spec | 2 KB |
| [plan-tokens.md](plan-tokens.md) | Where a session's token counts come from | counting a session's tokens | 9 KB |
| [plan-cost.md](plan-cost.md) | Expected cost: per-step anchors, size factors, the run budget | estimating a plan's cost | 10 KB |
| [session-handover.md](session-handover.md) | Handing work to another session (header, preflight, tiers), printing a prompt, session lifetime | handing work to another session, queueing cards, a session's context growing large | 17 KB |

## Model tiers

Plans are executed by agents of different cost and capability. To make the most of both, tag every executable step with one of four tiers and run each unit on its tier's model: the root works its own tier itself and hands another tier to a subagent, or an independent unit to a child session ([solo.md](solo.md#how-the-root-runs-a-wave)). The work splits into two responsibilities:

- **Tagging**: assigning each executable step its honest `[xdeep]` / `[deep]` / `[exec]` / `[fast]` tier. This is owned by `personal-plan-tag-tiers`, a small shared skill. Tags reflect true complexity and are **never** rewritten for thrash reasons, so a tagged plan always shows how hard the work actually is. Run it first when you just want to see the complexity of a plan before deciding how to run it.
- **Execution**: grouping the tagged steps into waves (the [no-thrash rule](plan-waves.md#no-thrash-rule)) and running each as the root decides. This is owned by `personal-plan-orchestrate`, which `personal-plan` starts once the Owner approves the plan.

Reviews are not a plan step: the PR review and the main review of [solo.md](solo.md#review-in-three-layers-each-once) replace a gate between milestones. Outside a run, `main` still gets its review when a milestone lands ([codebase-review.md](codebase-review.md)).

## Where each section went

A plan, prompt or older doc that cites `plan-execution.md "<section>"` finds it here:

| Section | Now in |
| --- | --- |
| Tiers, `[xdeep]` and `[fast]` checklists, Tag placement, Shape, Driver fit, Execution recommendation | [plan-tagging.md](plan-tagging.md) |
| No-thrash rule | [plan-waves.md](plan-waves.md#no-thrash-rule) |
| Model picker, Model price table, How the tiers compare | [plan-models.md](plan-models.md) |
| Token accounting: source precedence | [plan-tokens.md](plan-tokens.md#token-accounting--source-precedence) |
| Expected cost | [plan-cost.md](plan-cost.md#expected-cost) |
| Printing a prompt in chat, Handing work to another session, Session lifetime and context | [session-handover.md](session-handover.md) |
| Who updates progress, Marking steps done | [plan-progress.md](plan-progress.md#marking-steps-done) |
| Review gate | [solo.md](solo.md#review-in-three-layers-each-once) in a run; [codebase-review.md](codebase-review.md) outside one |
| STOP marker, Kickoff template, Wave annotation and title, Review beat and log, Consolidation step | Retired: the milestone file ([solo.md](solo.md#the-milestone-file)) holds a run's state, and nothing stops for a model swap |
| Token line format, Token log, Counting header, Cost table, Updating the Status line, Final completion | Retired: one run budget ([solo.md](solo.md#waiting-cheaply)), and the milestone file's Status line |
| Order, The set digest, The baton pass | Retired: a run has no set digest or session-to-session pass ([solo.md](solo.md#sessions-and-worktrees)); [session-handover.md](session-handover.md#handing-work-to-another-session) keeps what a handoff outside a run needs |

## STOP gate semantics (fail closed)

Inside a run, approving the plan approves the run: the root stops only at check-ins and stop-the-line items, and keeps going on anything reversible, logged for the walk ([solo.md](solo.md#when-it-involves-the-owner)). Fail-closed holds everywhere: a question with no answer is no answer.

- **A question blocks on an explicit affirmative answer.** Questions to the Owner exist for human oversight.
- **A non-answer is never approval.** A timeout, empty reply, dismissed prompt, skipped prompt, ambiguous reply, or regaining control via a background-subagent completion notification does NOT permit advancing past a pending question. When in doubt, do not proceed. In a run, none of these is ever an answer to a question: a completion notification, a permission prompt, a hook's continuation prompt (a runner's Stop hook asking to commit and push), a timer, or a message from a child.
- **Approval is per question.** Each question needs its own fresh explicit answer. A one-time "continue" / "proceed" / "use what you have" applies ONLY to the question it answers; it is not a standing waiver for later ones.
- **Reversible work doesn't ask; questions still do.** On a task branch a session keeps going through reversible steps and informs as it goes (core.md "Wait for approval"). That covers steps, never a question: a plan's open questions and every decision below wait for an answer, and in a run the plan's approval covers reversible calls only.
- **A `Done when` line defines done, not permission.** A prompt's `Done when` line, whether it started from a card, `create_session` or a paste, says what merge-ready means for its work. On a task branch the session runs its steps there without pausing between them, as every session there does (core.md "Wait for approval"), and stops only at a decision: a contract, design or security call, a scope change beyond the prompt, or a failure it didn't cause. The branch rules' asks still stand: on a workstation it asks before cutting a task branch, and it commits or pushes to a shared branch only when asked. That stop is a real question, and every rule above holds for it: no answer is no answer. Merging, opening a PR ready for review, tags, remote branch deletes and deploys still wait for the Owner, so the draft PR and its review guide stand before any merge. An `Execute specs/<topic>.md` session runs its approved plan's steps without pausing, as a `Done when` line would: the plan's approval is its go, and it stops only at what [solo.md](solo.md#when-it-involves-the-owner) calls stop the line. Only a session off a task branch pauses after each step.
- **A blocked question is durable.** Ask it once, end the turn and wait, with no polling, no dispatch and no scheduled wake to check for an answer. It stays where it was asked (the status line, the title, a walk file or check-in queue item); a wake the Owner didn't send (a PR event, a child, a timer, a hook) does its own work and doesn't re-post it. Waiting on the Owner costs nothing; every wake resends the whole context, at full price once the cache has expired. In a run the question is a check-in queue item in the milestone file, so a resumed root finds it unanswered and never assumes an answer. On a runner, commit and push first, since the waiting turn may be the container's last (core.md "Save before you wait").

## Delegating execution to subagents

When a `[deep]` agent finishes a deep step and the next step is `[exec]` or `[fast]`, prefer delegating the next group to a subagent on a smaller model rather than burning the deep context on mechanical work.

- Use the harness's subagent/Task tool (Grok Build Desktop `Task` with `subagent_type` and optional `model`; Claude Code `Agent`, called `Task` before 2.1.63 and still accepted under that name; other harnesses use the equivalent).
- Pass the cheapest model that can plausibly complete the step (see the [model picker](plan-models.md#model-picker)). Step up only if the subagent fails or returns low-quality output.
- Give the subagent: the spec section, the exact files to touch, acceptance criteria, and a hard scope limit. Subagents do not see the parent conversation, so be explicit. Give it the whole feature too: the plan read-only (the steps before and after its own, and the [Shape](plan-tagging.md#shape) section) and `git log --stat <plan start>..HEAD`, so it knows what earlier steps built and where. The scope limit reads "do not implement later steps; prefer extending a file an earlier step created over adding a new one", and a new file the Shape section lacks is reported with one line on why.
- Check the branch and the git email first, in each working directory the subagents will touch (git.md "Task branches and shared branches", core.md "Verify git email"), since they commit there. A runner on any branch that isn't a task branch cuts one; a workstation on a shared branch asks whether to cut one before the first dispatch, and without a yes the subagents don't commit.
- Give it the git instruction too. On a task branch: commit each finished step on the current branch (`m{N}.s{K} <imperative subject>`, only the paths it changed), and don't push, branch, or switch. On a shared branch: don't commit. A subagent may not get the always-on rules (Claude Code subagents don't get SessionStart output, which is how runners load core.md), so spell it out. The parent reviews, then pushes: in a run the root pushes each unit's commits as soon as the unit returns ([solo.md](solo.md#sessions-and-worktrees)).
- `personal-plan-orchestrate` gives every worker its own worktree and branch, so the worker itself commits there (a worker starts no subagents) and never on `main`, `master`, `release/*`, the remote's default branch or a detached HEAD (`personal-plan-orchestrate`'s `briefs.md` "Worker brief"). The shared-branch rules above stay for other delegation.
- The delegating session stays responsible for reviewing the subagent's output and deciding what runs next.
- If the harness does not support per-subagent model selection, the workers run on the delegating session's model and the plan or milestone file records it. Nothing stops for a human model swap.
