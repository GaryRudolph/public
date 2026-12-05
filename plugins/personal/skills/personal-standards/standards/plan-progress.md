# Plan progress

Who marks a plan's progress and how: the two surfaces, marking steps done, the Status line, and final completion. Part of the plan-execution standard; [plan-execution.md](plan-execution.md) is the index and holds the rules every reader needs (review gate, STOP gate semantics, delegating).

Contents:

- [Who updates progress, and how](#who-updates-progress-and-how)
- [Progress tracking](#progress-tracking)
  - [Two surfaces](#two-surfaces)
  - [Marking steps done](#marking-steps-done)
  - [Updating the Status line](#updating-the-status-line)
  - [Final completion (all groups done)](#final-completion-all-groups-done)

## Who updates progress, and how

The two tracking surfaces — the in-harness todo list and the durable plan markdown file (both defined under [Progress tracking](#progress-tracking) below) — are kept in sync differently by each driver, because only one flow has a coordinator:

- `personal-plan-orchestrate` **has an orchestrator-parent** (Sonnet high by default, with Opus escalations). After each unit's subagents return and their commits are checked, the parent applies the [Progress tracking](#progress-tracking) updates itself (mark ` (done)`, update the `Status:` line, flip todos), writes the Review log line, then refreshes the session handoff and commits and pushes the plan and the handoff in one commit, before it launches or asks anything. A unit is one wave, the part of a wave inside one milestone, or one fix-up, and each dispatch carries exactly one. Subagents do mechanical work in their own working directory and never touch the plan file. This is handled by the skill procedure, so it does not need to ride in any prompt. The git instruction does ride in every dispatch prompt (see [Delegating execution to subagents](plan-execution.md#delegating-execution-to-subagents)): subagents commit each finished step on the task branch, and only the parent pushes, after its review, except that at a stop the parent also pushes worker commits not yet reviewed, labeled `UNREVIEWED` in the Status line, the handoff and the question (decision 12). The token-reporting instruction rides in the prompt too, quoted from the Token log's [counting header](plan-tokens.md#token-line-format), since subagents never read the plan, except on Claude Code's workflow path: there the workers get no token instruction, and the parent writes every token line from the session's transcripts with `token_tally.py`. The review is a read-only subagent per working directory, at the author's tier (on Grok Build Desktop, until its phase 3, the parent's inline review); the parent writes its verdict to the [Review log](plan-waves.md#review-log) (`review wave-N (<group-id>) <from>..<to>: PASS|CONCERNS - … - <date>`). This is the orchestrate **log-only** participation in the [review beat](plan-waves.md#review-beat) convention. It adds **no human review gate** beyond the gates its recorded mode stops at ([STOP gate semantics](plan-execution.md#stop-gate-semantics-fail-closed)), and the every-wave review beat that the passive driver runs as a separate human-driven chat is, in orchestrate, that review subagent plus the log write.
- `personal-plan-model-tiers` **has no orchestrator**. Each wave runs in its own pasted chat, and that chat usually does **not** re-load the driver skill — it just reads the plan, executes, and stops. So the progress-update instruction is **baked inline into every Kickoff/STOP prompt body** (see the templates above), and so is the token-line reminder, which the REVIEW prompts carry too. The reminder sends the chat to the [counting header](plan-tokens.md#token-line-format) the kickoff wrote at the top of the plan's `## Token log`, which holds the line format, usage source, rates and formula for this plan, so a pasted chat reads the plan, not this standard. The pasted prompt is the only place the convention can reach a fresh chat, which is why the reminder is spelled out in full there rather than referenced. Do **not** add a separate checklist block to the plan file to carry this — it is noise for the human and burns context; the inline prompt reminder is the mechanism, and the counting header only holds the data it points to.

## Progress tracking

Plans span multiple chat sessions, which means native harness todos (Grok Build Desktop Plan-mode checkboxes, `TodoWrite`) disappear on each handoff. The `.scratch/plan-*.md` file is the durable source of truth. The convention below keeps both surfaces in sync throughout execution. Who applies it differs by driver — see [Who updates progress, and how](#who-updates-progress-and-how) above.

### Two surfaces

- **Harness todo list** (live, in-session): one todo per *execution wave* (consecutive same-tier block after the no-thrash folding pass; a short folded `[fast]` run rides inside its neighbor's wave). The current wave is `in_progress`; it flips to `completed` the moment the wave finishes. Seeded by the driver skill that writes the Kickoff block.
- **Plan markdown file** (durable, cross-session): updated at every STOP boundary and at plan completion. Survives chat handoffs because the `.scratch/` file is on disk. A passive run on a runner keeps the plan in `specs/handoffs/` instead, committed and pushed at every STOP boundary, since the container's disk doesn't survive (core.md "Runner scratch rides the branch"). A `personal-plan-orchestrate` run does the same on any machine, in both modes, since it always runs on a task branch: the plan and a session handoff (`handoff-{topic}-{word}.md` beside it) live in `specs/handoffs/`, committed and pushed at kickoff, and the handoff is refreshed, committed and pushed after every wave. Where nothing can be pushed (decision 11, a workstation run in gated mode only), the plan stays with its handoff in `.scratch/`, refreshed after every wave and never committed, when it is in no git repo, such as a cross-repo plan in a plain folder of sibling repos; a plan in a repo with no remote is committed in `specs/handoffs/` and not pushed.

### Marking steps done

A new plan's executable headings start with an empty checkbox emoji, `⬜`, right after the heading marker. When a group finishes, switch it to `✅` and append ` (done)` to the end of every executable heading in that group:

    #### ⬜ s1 - [exec] Wire search results to view model
    #### ✅ s1 - [exec] Wire search results to view model (done)

No strikethrough anywhere (`~~…~~` hides the heading from the parsers, which read it as an unfinished step with the ID `~~s1`). A plan without the leading emoji stays valid, and a tagged heading is done only by ` (done)`; the emoji is for the eye.

Rules:
- The emoji is a marker for people. ` (done)` is authoritative: where the two disagree (`✅` without ` (done)`, or `⬜` with it), the heading is done only if it ends in ` (done)`. `plan_state.py` skips a leading `⬜` or `✅` when it reads the step ID and title.
- The marker goes at the **end of the heading line**, after all other content, so it never collides with the tier-tag regex `^#+\s+.*\[(xdeep|deep|exec|fast)\]`.
- Done-step regex: `\(done\)\s*$`
- Incomplete steps: any tagged heading that does **not** match the done-step regex.
- This and the leading `⬜` to `✅` switch are the **only** sanctioned heading mutations besides the tier tag itself. The "do not rename/renumber" rule has an explicit carve-out for appending ` (done)` and flipping the emoji.

The plan leaves with its PR. When its milestones come from a spec (`### m{N}` headings in `specs/`), whoever marks a step done in the plan (the orchestrate parent, or the wave's own chat) marks it in the spec in the same commit, and the PR adds its own link once it's open ([documentation.md](documentation.md#steps-within-a-milestone)).

### Updating the Status line

After each group finishes, update the `Status:` line inside the Kickoff block:

    Status: 2/5 groups done | last review: wave-2 PASS | current: m2 s1-s4 [exec] | updated 2026-05-28

- `2/5` — groups completed so far out of the total group count.
- `last review:` — the most recent [review beat](plan-waves.md#review-beat) verdict as `wave-N PASS` or `wave-N CONCERNS`, or `—` when no wave has been reviewed yet. Omit the field entirely only on plans that run `review:` off. A `CONCERNS` value pairs with a `BLOCKED at gate review-wave-N` state (see [STOP gate semantics](plan-execution.md#stop-gate-semantics-fail-closed)).
- `current:` — the identifier of the **next** group yet to start (or the just-finished group if this is the last one).
- `updated` — date of the update (ISO date, no time).

When re-entering a plan in a fresh chat, re-derive the native todo list from this Status line plus the ` (done)` markers on headings. Do not assume native todos exist.

### Final completion (all groups done)

Final completion runs once the last group finishes and its review passes: in the passive flow, in the last wave's [review beat](plan-waves.md#review-beat) on `PASS` (in the last wave's own chat when `review:` is off), and in orchestrate, in the parent after the last wave's review (it ends the run, so it also writes the final handoff, below). It does:

1. Flip all remaining native todos to `completed`.
2. Ensure every executable heading carries ` (done)` and, where it has a leading `⬜`, that it reads `✅`.
3. Replace the Kickoff marker line with the terminal form:

       --- KICKOFF: plan complete ---

   and update the Status line to:

       Status: N/N groups done | completed YYYY-MM-DD

4. Replace each `(output est.)` line in the `## Token log` whose session has ended with that session's `cost-state` totals ([source precedence](plan-tokens.md#token-accounting--source-precedence)), per model from `modelUsage.<model>`, taking the line's dollars from its `costUSD` since the record doesn't split 5-minute from 1-hour writes; a session that is still live, or whose record also covers other rows, keeps its lines (orchestrate notes such a record's exact total in one line under the Cost table instead). Then add the actual columns to the [Cost table](plan-cost.md#cost-table) from the Token log, and print the completed table in chat with the Completion summary.

5. Append a **Completion summary** at the bottom of the plan file (below all existing content):

       ## Completion summary

       **Completed**: YYYY-MM-DD
       **What shipped**: <one-paragraph summary>
       **Deviations from plan**: <list, or "none">
       **Follow-ups**: <list, or "none">

   Follow-ups always include "codebase review of `main` after merge" ([review gate](plan-execution.md#review-gate)), unless the next milestone's handoff already carries it.

   This summary dovetails with the handoff convention — promote it to a `.scratch/handoff-*.md` or `handoffs/` file if the work needs to be picked up by another engineer or session.

Under orchestrate, final completion also lists every unattended checkpoint, automatic retry and fix-up with its reason under **Deviations from plan**, adds a `**Parent**:` line to the summary (the parent's model; the escalations, counted with their reasons; the fix-ups; the spend against expected, with the `escalations` row's share), which the five-run comparison of the Sonnet parent reads (`specs/plan-orchestration.md` in the public repo), writes the final handoff beside the plan (the same fields, plus the Completion summary), commits and pushes both, and then runs `personal-ship-pr`, which opens the PR as a draft and removes the plan and the handoff (or promotes what is durable to `specs/`) before marking it ready. Merging waits for the Owner.
