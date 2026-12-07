# Plan Execution

How multi-step plans run across models of different cost and capability: tagging steps by tier, grouping them into waves, stopping (or delegating to a subagent) at tier boundaries, tracking progress across handoffs, budgeting and tallying tokens, and the STOP-gate semantics that keep the Owner in control. The skills implement it in two layers: `personal-plan-tag-tiers` tags steps and records how to run the plan, and the drivers (`personal-plan-model-tiers`, `personal-plan-orchestrate`) group the tagged steps into waves and either emit STOP markers or dispatch subagents.

This file holds the rules every reader needs: the review gate, STOP gate semantics and delegating. The rest is split by reader; read only the file the task needs.

Inside a run, [solo.md](solo.md) wins where it differs. The plan's approval is the run's approval, nothing stops for a model swap, the milestone file replaces the Kickoff block, its logs and the per-wave handoffs, and one run budget replaces the Token log and Cost table. The STOP, Kickoff, token and cost mechanics below stay documented until the orchestrator rework retires the skills that use them.

| File | Holds | Read when | Size |
| --- | --- | --- | --- |
| [plan-tagging.md](plan-tagging.md) | Tiers and their checklists, tag placement, Shape, driver fit, the execution recommendation | tagging a plan, choosing how to run it | 20 KB |
| [plan-models.md](plan-models.md) | Model picker, model price table (dated) | naming the model and effort for a tier, pricing tokens | 18 KB |
| [plan-waves.md](plan-waves.md) | No-thrash, consolidation step, wave annotation and title, review beat, review log | grouping waves, the review between waves | 20 KB |
| [plan-markers.md](plan-markers.md) | STOP marker and Kickoff templates | writing STOP markers or a Kickoff block (passive driver) | 24 KB |
| [plan-progress.md](plan-progress.md) | Who updates progress, marking steps done, the Status line, final completion | updating a plan's progress, finishing a plan | 11 KB |
| [plan-tokens.md](plan-tokens.md) | Token accounting sources, token line format, Token log | writing a token line or the counting header | 17 KB |
| [plan-cost.md](plan-cost.md) | Expected cost, Cost table | estimating a plan's cost, filling actuals | 17 KB |
| [session-handover.md](session-handover.md) | Handing work to another session (header, preflight, order, set digest, baton pass), printing a prompt, session lifetime | handing work to another session, queueing cards, a session's context growing large | 23 KB |

## Model-tier stop points

Plans are executed by agents of different cost and capability. To make the most of both, tag every executable step with one of four tiers, group consecutive same-tier steps into execution waves, and emit a STOP marker at every tier boundary so the model can be swapped (or the wave delegated to a subagent) before continuing.

This standard is the canonical reference for the convention. The work splits into two responsibilities:

- **Tagging** — assigning each executable step its honest `[xdeep]` / `[deep]` / `[exec]` / `[fast]` tier. This is owned by `personal-plan-tag-tiers`, a small shared skill. Tags reflect true complexity and are **never** rewritten for thrash reasons, so a tagged plan always shows how hard the work actually is. Run it first when you just want to see the complexity of a plan before deciding how to execute it.
- **Execution** — grouping the tagged steps into waves (the no-thrash rule), then either emitting STOP markers for a human-driven model swap or dispatching subagents. This is owned by the two driver skills, which call `personal-plan-tag-tiers` automatically when a plan is not tagged yet.

`personal-plan-model-tiers` is the passive driver (any harness that supports skills — Grok Build Desktop, Claude Code — stopping at each tier boundary for a human model swap); `personal-plan-orchestrate` is the active counterpart: its parent (in a run, the root on Opus high with no advisor and no mode switch, [solo.md](solo.md#how-the-root-runs-a-wave); otherwise Sonnet high by default, with Opus escalations, or Opus high under `parent opus`) delegates each wave to subagents on the tier's model (a plugin workflow on Claude Code, `Task(model=...)` on Grok Build Desktop) and stops only where the mode recorded at its kickoff says to.

### Review gate

Inside a run there is no separate review card or walk card: the root runs the main review (incremental, once per check-in) before each check-in, and its findings become steps or walk items ([solo.md](solo.md#review-in-three-layers-each-once)). What follows is for a plan outside a run.

The per-wave reviews and the consolidation step read the plan's own diff on its task branch. Once a milestone lands on the default branch, `main` gets its own review ([codebase-review.md](codebase-review.md)): incremental from the repo's last logged anchor (full when the repo has no `specs/reviews/` log), so it also sees what other work merged meanwhile.

It's a gate between milestones, not a plan step. The review dispatches its own fresh reviewers, records itself on its own branch and PR, and can change the next milestone's plan; a plan worker may do none of those, and a plan's files leave the branch before its PR merges ([git.md](git.md) "Merging"). So it sits where milestones already hand over:

- **Milestones that land as separate PRs run as separate plans.** The durable milestone list is the spec (`### m{N}` headings); each milestone's plan lives on its own task branch and leaves with its PR, so each step's PR updates the spec's status for that step as it lands (documentation.md "Steps within a milestone"); the [milestone handoff](documentation.md#handoffs-between-milestones) carries what's next.
- **The session that finishes `m{N}`** writes the `m{N+1}` handoff with `Review: pending, after m{N}'s PR merges`. Where the harness can start or queue sessions, it hands over `1 [deep]: Review m{N} on main` and `2 after 1 [deep]: Start m{N+1}` as [Handing work to another session](session-handover.md#handing-work-to-another-session) says (core.md "Queue sessions"); otherwise the handoff tells the next session to run the review first.
- **The session that starts `m{N+1}`** checks the handoff. If the review is pending and `m{N}` has merged, it runs `personal-codebase-review` in its own context before planning, and folds the summary's decisions and high findings into `m{N+1}`'s plan: a high finding in code the previous milestone wrote is a step, not a follow-up. If `m{N}` hasn't merged, it stops and says so.
- **A plan that ships as one PR**, however many milestones it has, gets the review after that PR merges: its [Completion summary](plan-progress.md#final-completion-all-groups-done) lists it under Follow-ups, and the session queues the review card if it can. Inside one PR `main` doesn't change, so there's nothing to review between its milestones.

The drivers don't dispatch the review: `personal-plan-orchestrate` never sends it to a worker, and neither driver writes it as a step. Both name the gate at grouping when the plan is one milestone of several.

## Where each section went

A plan, prompt or older doc that cites `plan-execution.md "<section>"` finds it here:

| Section | Now in |
| --- | --- |
| Tiers | [plan-tagging.md](plan-tagging.md#tiers) |
| `[xdeep]` upgrade checklist | [plan-tagging.md](plan-tagging.md#xdeep-upgrade-checklist) |
| `[fast]` downgrade checklist | [plan-tagging.md](plan-tagging.md#fast-downgrade-checklist) |
| Tag placement | [plan-tagging.md](plan-tagging.md#tag-placement) |
| Shape | [plan-tagging.md](plan-tagging.md#shape) |
| No-thrash rule | [plan-waves.md](plan-waves.md#no-thrash-rule) |
| Consolidation step | [plan-waves.md](plan-waves.md#consolidation-step) |
| Driver fit | [plan-tagging.md](plan-tagging.md#driver-fit) |
| Execution recommendation | [plan-tagging.md](plan-tagging.md#execution-recommendation) |
| Wave annotation format | [plan-waves.md](plan-waves.md#wave-annotation-format) |
| Model picker | [plan-models.md](plan-models.md#model-picker) |
| Model price table | [plan-models.md](plan-models.md#model-price-table) |
| Token accounting — source precedence | [plan-tokens.md](plan-tokens.md#token-accounting--source-precedence) |
| Token line format | [plan-tokens.md](plan-tokens.md#token-line-format) |
| Expected cost | [plan-cost.md](plan-cost.md#expected-cost) |
| Wave title format | [plan-waves.md](plan-waves.md#wave-title-format) |
| STOP marker template | [plan-markers.md](plan-markers.md#stop-marker-template) |
| Review beat | [plan-waves.md](plan-waves.md#review-beat) |
| Review log | [plan-waves.md](plan-waves.md#review-log) |
| Kickoff template | [plan-markers.md](plan-markers.md#kickoff-template) |
| Printing a prompt in chat | [session-handover.md](session-handover.md#printing-a-prompt-in-chat) |
| Handing work to another session | [session-handover.md](session-handover.md#handing-work-to-another-session) |
| Session lifetime and context | [session-handover.md](session-handover.md#session-lifetime-and-context) |
| Token log, Counting header | [plan-tokens.md](plan-tokens.md#token-line-format) |
| Fix-up waves | [plan-waves.md](plan-waves.md#wave-annotation-format) |
| How the tiers compare | [plan-models.md](plan-models.md#how-the-tiers-compare) |
| Order, The set digest, The baton pass | [session-handover.md](session-handover.md#handing-work-to-another-session) |
| Cost table | [plan-cost.md](plan-cost.md#cost-table) |
| Who updates progress, and how | [plan-progress.md](plan-progress.md#who-updates-progress-and-how) |
| Progress tracking | [plan-progress.md](plan-progress.md#progress-tracking) |
| Two surfaces | [plan-progress.md](plan-progress.md#two-surfaces) |
| Marking steps done | [plan-progress.md](plan-progress.md#marking-steps-done) |
| Updating the Status line | [plan-progress.md](plan-progress.md#updating-the-status-line) |
| Final completion (all groups done) | [plan-progress.md](plan-progress.md#final-completion-all-groups-done) |

## STOP gate semantics (fail closed)

Inside a run, approving the plan approves the run: the root stops only at check-ins and stop-the-line items, and keeps going on anything reversible, logged for the walk ([solo.md](solo.md#when-it-involves-the-owner)). The per-gate and opt-in rules below apply outside a run. Fail-closed holds everywhere: a walk question with no answer is no answer.

- **Gates block on an explicit affirmative answer.** Mandatory gates exist for human oversight.
- **A non-answer is never approval.** A timeout, empty reply, dismissed prompt, skipped prompt, ambiguous reply, or regaining control via a background-subagent completion notification does NOT permit advancing past a pending gate. When in doubt, do not proceed. Under orchestrate, none of these is ever an answer to a gate or a question: a completion notification, a workflow approval prompt, a hook's continuation prompt (a runner's Stop hook asking to commit and push), a timer, or a pasted Kickoff prompt.
- **Approval is per-gate.** Each mandatory gate needs its own fresh explicit answer. A one-time "continue" / "proceed" / "use what you have" applies ONLY to the gate it answers; it is not a standing waiver for future gates. (This is the orchestration-specific application of the general "Wait for approval" workflow rule in AGENTS.md.)
- **Unattended is opt-in only.** A prompt's `Done when` line (below) covers the prompt's own steps, never a plan's gates. The sole way to disable gate blocking is an explicit user instruction such as "run unattended", "auto-approve all gates", or "auto-approve the next N gates". Absent that, every mandatory gate blocks. `personal-plan-orchestrate` takes the instruction only from its kickoff question, which proposes a mode in the words `Proposed mode: <mode>.` and, after them, has a line that starts `Reply` (the short handoff summary follows it). The Owner's whole next message is the answer:
  - it opts in to unattended when it names `unattended` and not `gated`, asks nothing back and negates nothing; or when it is a plain yes ("yes", "ok", "sure, go ahead") and the question right before it said `Proposed mode: unattended.` (a yes to a gated proposal records gated, never unattended);
  - the pasted Kickoff prompt is the same opt-in in the session it is pasted into, when the paste is the plan's whole prompt with its `Run in unattended mode.` line and the harness and runner match the record;
  - anything else (a question back, a negation, silence, a prompt copied before the answer) re-asks, and a mode named only by the message that invoked the skill sets the proposal, not the answer. A short message (10 words or fewer) that names `gated` and not `unattended` takes unattended back;
  - the answer is recorded on the Kickoff's `mode:` line, with the Owner's words.
- **A `Done when` line is the session's approval.** A session whose prompt has a `Done when` line, whether it started from a card, `create_session` or a paste, runs the prompt's steps through to merge-ready without pausing between them (core.md "Wait for approval"), and stops only at a decision: a contract, design or security call, a scope change beyond the prompt, or a failure it didn't cause. The branch rules' asks still stand: on a workstation it asks before cutting a task branch, and it commits or pushes to a shared branch only when asked. That stop is a real question, and every rule above holds for it: no answer is no answer. A plan driver run inside the session keeps the mode its kickoff records. Merging, opening a PR ready for review, tags, remote branch deletes and deploys still wait for the Owner, so the draft PR and its review guide stand before any merge. A session whose prompt has no `Done when` line keeps pausing after each step.
- **Gates come from the plan.** Under orchestrate, `plan_state.py` derives every gate from the plan in every mode, and the mode only decides which ones stop, so a gate can't be skipped by forgetting it. Gated, every gate stops. Unattended, these are logged as checkpoints and not asked: gates 2, 3 and 4, the canary (5) once its first group passes its check and review (the canary fires on a workstation only until any group of the plan has a `PASS` in the Review log, and on a cloud or self-hosted session's first launch, since that session is a new container; a unit with one group never canaries), an in-run step-up into `[exec]` or `[deep]` (6), a planned `[xdeep]` wave's gate 7, and gate 1 on an automatic fix-up inside the `fixups` cap (the first `CONCERNS` gets its fix-up in both modes). Unattended still stops for a worker's `needs_info`, a plan or launch error (gate 0), a failure after one automatic retry, a group's failure past the fix-up cap, a scope breach, a worker's disclosed breach (blocked or ran, and its fix-up), unplanned `[xdeep]` or Fable work (fix-ups, re-plans, step-ups, drafts and `max`), and the cost guard: projected spend past the `guard` multiple of the Cost table's Total or its dollar floor, whichever is higher. Merging a PR, opening one ready for review, tags, remote branch deletes, deploys and permission prompts wait in both modes; completion opens its PR as a draft and runs `personal-ship-pr`. The per-gate table is in `personal-plan-orchestrate`'s `SKILL.md`.
- **On a blocked gate, do both:**
  1. Re-post the exact gate question, end the turn, and wait. Do not poll, do not dispatch.
  2. Record durable pending state in the Kickoff `Status:` line, e.g.

         Status: 2/5 groups done | BLOCKED at gate 2 ([exec]->[deep] review) | updated 2026-05-28

     or, when a [review beat](plan-waves.md#review-beat) returns `CONCERNS`:

         Status: 2/5 groups done | last review: wave-2 CONCERNS | BLOCKED at gate review-wave-2 | updated 2026-05-28

     On re-entry, an agent that sees a `BLOCKED at gate` status re-posts that exact question and waits — it never assumes the gate was approved. A `BLOCKED at gate review-wave-N` means the wave-N review found a concern that a human must resolve (re-tag, add a fix-up wave, or waive) before the next wave starts.
- **The gate asks about the plan, not git.** On a task branch the finished wave is already committed (on a runner, pushed) when the gate asks, so the question is only the plan decision, and it names the commit range for review (`m2 s1-s3 is in 8d0e4b7..c41f0a2. Start wave 3 [deep] m3 s1?`). Never ask "approve, commit, push?" there. Every message that stops or asks ends with a short handoff summary (about six lines: the branch and the handoff path, the waves and fix-ups done with their commit ranges, spend against expected, and the next unit or the question). On a shared branch the wave stays uncommitted unless the question offers the commit as its own choice (`Commit wave 2 to main and start wave 3? yes / commit only / start only / neither`); any other reply is ambiguous: re-ask.
- **On a task branch, commit before you wait.** Update the `Status:` line and commit, then re-post the question. A runner also writes the handoff and pushes first, since the blocked-gate turn may be the container's last (core.md "Save before you wait"). An orchestrate run does this on any machine, in both modes: it updates the plan (`BLOCKED at gate N`, the logs), refreshes the handoff with the question verbatim, commits both, and pushes every working directory, worker commits not yet reviewed included and labeled `UNREVIEWED` (decision 12), before it asks.
- Cross-references: [Progress tracking](plan-progress.md#progress-tracking) (the Status line) and the AGENTS.md "Wait for approval" workflow rule.

## Delegating execution to subagents

When a `[deep]` agent finishes a deep step and the next step is `[exec]` or `[fast]`, prefer delegating the next group to a subagent on a smaller model rather than burning the deep context on mechanical work.

- Use the harness's subagent/Task tool (Grok Build Desktop `Task` with `subagent_type` and optional `model`; Claude Code `Agent`, called `Task` before 2.1.63 and still accepted under that name; other harnesses use the equivalent). `personal-plan-orchestrate` on Claude Code launches its plugin workflow instead, one unit per launch.
- Pass the cheapest model that can plausibly complete the step (see the model picker in "Model-tier stop points" above). Step up only if the subagent fails or returns low-quality output.
- Give the subagent: the spec section, the exact files to touch, acceptance criteria, and a hard scope limit. Subagents do not see the parent conversation, so be explicit. Give it the whole feature too: the plan read-only (the steps before and after its own, and the [Shape](plan-tagging.md#shape) section) and `git log --stat <plan start>..HEAD`, so it knows what earlier steps built and where. The scope limit reads "do not implement later steps; prefer extending a file an earlier step created over adding a new one", and a new file the Shape section lacks is reported with one line on why.
- Check the branch and the git email first, in each working directory the subagents will touch (git.md "Task branches and shared branches", core.md "Verify git email"), since they commit there. A runner on any branch that isn't a task branch cuts one; a workstation on a shared branch asks whether to cut one before the first dispatch, and without a yes the subagents don't commit.
- Give it the git instruction too. On a task branch: commit each finished step on the current branch (`m{N}.s{K} <imperative subject>`, only the paths it changed), and don't push, branch, or switch. On a shared branch: don't commit. A subagent may not get the always-on rules (Claude Code subagents don't get SessionStart output, which is how runners load core.md), so spell it out. The parent reviews, then pushes: the one exception to a runner pushing after every commit. A stop with worker commits not yet reviewed is the exception to that: an orchestrate parent pushes them too, labeled `UNREVIEWED` in the Status line, the handoff and the question, so a lost container costs no commits (decision 12).
- `personal-plan-orchestrate` runs only on a task branch, on any machine and in both modes, so its subagents always commit. Its kickoff finds a task branch in each repo or cuts one off any branch that isn't one (on a workstation after the Owner's answer to the kickoff question, which names it; a runner switches to the branch it was assigned), never on `main`, `master`, `release/*`, the remote's default branch or a detached HEAD. The shared-branch rules above stay for other delegation and for the passive driver.
- The deep parent stays responsible for reviewing the subagent's output and deciding the next stop point.
- If the harness does not support per-subagent model selection, stop at the boundary instead and let the user start a fresh session on a cheaper model using the STOP marker's handoff prompt.
