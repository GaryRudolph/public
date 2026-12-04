# Kickoff

Part of [`SKILL.md`](SKILL.md), which says when to read this file: before
a plan's kickoff, until the kickoff answer is recorded. A session that
finds a Kickoff block with a `mode:` line reads [`resume.md`](resume.md)
"Resume" instead, and comes here only where that section sends it (the
kickoff question again, or "Reading the answer"). Section names in quotes
refer to this file unless they name another.

Contents: [Runner signals](#runner-signals) · [Task branches](#task-branches) · [Kickoff (once per plan)](#kickoff-once-per-plan) · [The kickoff question](#the-kickoff-question) · [Reading the answer](#reading-the-answer) · [The Kickoff prompt](#the-kickoff-prompt)

## Runner signals

Read them with one shell call (on Grok Build Desktop, the Cloud MCP check below) and
write them as fixed tokens, so a later session can compare its own
environment with the record:

    env | grep -E '^(CLAUDE_CODE_REMOTE|CLAUDE_CODE_REMOTE_ENVIRONMENT_TYPE|CI|GITHUB_ACTIONS)='

| Signal | Tokens |
|---|---|
| `CLAUDE_CODE_REMOTE=true` | `runner=cloud`, or `runner=self-hosted` with `CLAUDE_CODE_REMOTE_ENVIRONMENT_TYPE=self_hosted` |
| `CI=true` or `GITHUB_ACTIONS=true` | `runner=ci`: nobody can reply, so the invoking words are the answer |
| Grok Build Desktop: the Cloud MCP's `run-info` tool is in your tool list and answers | `harness=cursor runner=cloud` |
| none of these (Remote Control included) | `runner=none`: a workstation |

`harness` is `claude-code`, `cursor` (the Grok Build Desktop), `codex`, `grok`, `gemini` or `muse`.
A runner proposes unattended; a workstation proposes gated. The Owner's answer
decides. `CLAUDE_CODE_SESSION_ATTENDED` is undocumented; ignore it.

**A Grok Build Desktop cloud agent** proposes unattended, and the Owner may
still answer gated. Its docs describe the Cloud MCP, with the `run-info` tool, as
"available during Cloud Agent runs", so the tool answering is the signal
(`adapters/grok-build-desktop.md` "Runner signal"). `CURSOR_AGENT` marks any
desktop agent's terminal, local ones included, and is not a signal. A team admin
can turn the Cloud MCP off; then nothing marks the cloud agent, and it
records `runner=none` and proposes gated.

## Task branches

Orchestrate runs only on a task branch, on every machine, in both modes:
never `main`, `master`, `release/*`, the remote's default branch, a
detached HEAD, or the Owner's own branch. Check each working directory and the
repo that holds the plan, each on its own (git.md "Task branches and shared
branches"), and the git email in each (core.md "Verify git email").

- **Find or cut one per repo.** Where the checked-out branch isn't a task
  branch, cut one per core.md "Cut a task branch": `feature/<topic>-<word>`
  from the plan's name, `git switch -c <branch> --no-track`, then
  `git push -u origin <branch>` at once. Each repo that needs one gets the
  same name unless it is taken there.
- **A runner** (cloud or self-hosted) works on the branch its system prompt
  assigns. It switches to it (`git switch <it>`, or `git switch -c <it>
  --no-track` when it doesn't exist) and pushes it before saving anything,
  without asking, and says which branch it started on and which it works on.
- **A workstation** names the branch in the kickoff question and commits
  nothing before the answer: the answer to the kickoff question is the Owner's
  yes to cut it. Then it cuts and pushes; uncommitted plan and handoff
  edits ride along.
- **A declined cut** (`gated, but stay on main`) dispatches nothing. Re-ask
  once, naming the two ways on: cut the branch, or run
  `personal-plan-model-tiers` on the current branch under core.md's
  shared-branch rules, with the plan back in `.scratch/`.
- In every repo with a remote and no `refs/remotes/origin/HEAD` (a cloud
  checkout has none), run `git remote set-head origin --auto`, so the
  default branch is known. The Claude Code hook denies without it.

## Kickoff (once per plan)

1. **Identify the plan:** a named path, else the most recent `plan-*.md` in
   `specs/handoffs/` or `.scratch/`, else the plan in the conversation. If
   the plan already has a Kickoff block with a `mode:` line (a run under
   way, or a kickoff waiting for its answer), don't run these steps: go to
   `resume.md` "Resume", which covers a pasted Kickoff prompt and a session
   started any other way.
2. **Tag, group and mark waves.** If the plan isn't tagged, run
   `personal-plan-tag-tiers`. Then the no-thrash grouping pass: consecutive
   same-tier steps form a wave, and a short `[fast]` run (fewer than 3
   steps) folds into the adjacent `[exec]` wave **without rewriting any
   tag**. Check the ≤ constraint (every step's tag ≤ its wave's tier, and
   an `[xdeep]` wave holds only `[xdeep]` steps); a violation is gate 0:
   write no markers, ask. Then write `--- WAVE N [tier] ---` before each
   wave's first heading (skip when markers exist). Fix-up waves are never
   planned; they come from the Review log.

   **Consolidation step.** Before writing markers, apply the standard's
   §"Consolidation step" criteria (two or more waves change source code;
   the Shape section's Creates lists three or more source files; a wave
   runs in worktrees of one repo). When one fires, append the step with
   its verbatim text as the last step of the last milestone, tagged
   `[deep]`, in its own wave with its own marker, never merged into the
   previous wave. The kickoff summary and the kickoff question say which
   criterion fired, or why it was skipped (docs-only, all code in one
   wave, disjoint files). The Owner may add or remove it before the kickoff
   question is answered. A plan with no `## Shape` section gets one first
   (run `personal-plan-tag-tiers` step 4).

   **Review gate.** The review of `main` is never dispatched to a worker
   (the standard's §"Review gate"): it runs between milestones, in the
   session that starts the next one. The kickoff summary says whether this
   plan is one milestone of several, and final completion lists the
   post-merge review under Follow-ups and queues its card where it can.

   **Fit check.** Read the plan's `## Execution` section; a tagged plan
   without one gets it first from `personal-plan-tag-tiers` step 5 (the
   standard's §"Execution recommendation"). A `Chosen:` line naming
   orchestrate skips this. A recommendation of it skips the question too:
   the Owner invoking orchestrate is the pick, so append `Chosen:
   personal-plan-orchestrate, Sonnet high parent (<date>)` (`Opus high
   parent` when the Owner named one) and go on.
   Otherwise ask whether to orchestrate
   it at all before going on, as a choice dialog where the harness has
   one, else in text: name the waves, step count and tiers and the rule
   that matched, with the recommended mode first, marked `(Recommended)`,
   then `Orchestrate anyway`, then each other mode that applies, never
   repeating the recommended one (`This session`, `This session with
   subagents`, `personal-plan-model-tiers`; when the plan lands as more
   than one PR, `A session per PR` in place of `This session with
   subagents`, so the dialog keeps to four options),
   each option's description naming its model and effort. For a
   one-session-sized plan (§"Driver fit", "When orchestrate pays off": a
   single-repo feature with a written spec one engineer could do in a
   day), say why: orchestrate would split it into workers that each see
   one step and write more code than one session would. Don't start the
   question with `Proposed mode:`; this isn't the kickoff question, and
   nothing launches before it. Append `Chosen: <mode>, <model> (<date>)`
   to `## Execution` on the answer, with that mode's own model and, for
   subagents picked against the recommendation, its per-step lines.
   - **`This session`** or **`This session with subagents`:** keep the
     tags and markers, write nothing else (no Kickoff block, Cost table or
     handoff), and work the plan in this session under core.md's rules,
     delegating as the `Chosen:` line lists. If this session isn't on the
     model `Chosen:` names, first say which `/model` and `/effort` to
     switch to, in either direction (§"Driver fit"), and wait for the
     Owner's go. This skill ends there.
   - **`personal-plan-model-tiers`:** run that skill on this plan; this
     one ends.
   - **`A session per PR`:** hand the PRs over as
     `personal-plan-tag-tiers` step 7 says for that mode. A PR whose own
     steps earn orchestrate (several waves run unattended, or several
     working directories) runs this skill in its own session, on that
     PR's steps only. This one ends.
   - **`Orchestrate anyway`:** go on to step 3.

   Any other answer, or none, re-asks. Under `runner=ci` nobody can
   answer, so the invoking words stand and the run goes on.
3. **Preflight:** the branch, email and `origin/HEAD` checks in "Task branches", the
   runner signals, and `python3 $K/check_wave.py snapshot <each working
   directory>`, which must pass (it flags a `.scratch/` that isn't
   gitignored).
4. **Write the Kickoff block** at the top of the plan (the standard's
   active variant; replace an existing one, never add a second). Its model
   row is the parent's: Sonnet high, or Opus high under `parent opus`
   (`SKILL.md` "The parent"). Its `Status:` line starts
   `0/N groups done | last review: — | current: <first group> [<tier>] |
   updated <today>`. Add `review: every-wave (log-only)`. Then the mode
   line, right under `Status:`:

       mode: pending | proposed <gated|unattended> (harness=<h> runner=<r>; <short note>) | guard 3x min $50 | fixups 2 | parent sonnet

   and set Status to `BLOCKED at gate mode | updated <today>`. The prompt
   gets no mode line yet (see "The Kickoff prompt"). Write `parent opus`
   instead when the invoking message asked for an Opus parent, and on Grok
   Build desktop (`SKILL.md` "The parent").
5. **Write the Cost table** below the Kickoff block (standard §"Cost
   table"), labeled for the harness. Each wave row includes its review
   subagent: about 0.6× a medium step at Opus high, about 2× that at Opus xhigh
   after an `[xdeep]` wave. The `orchestrator` row counts the parent: the
   kickoff, each wave's checks and bookkeeping (about $0.1 a wave for the
   handoff refresh, commit and push), priced at the parent's model (the
   standard's §"Expected cost" Orchestrator row), and the gate waits the proposed mode
   will have (gated: the canary when the first unit has several groups,
   and every gate 2, 3, 4 and 7 the plan crosses, gates asked together
   counting once; unattended: one, the kickoff answer), plus a new-chat
   start-up on a workstation. Under `parent sonnet`, add an `escalations`
   row above the Total with expected `—`, like a fix-up's: they are
   unplanned work, summed at completion from the `escalate-wave-*` token
   lines. Unattended needs the Total row: the guard reads it.
6. **Write the counting header** at the top of `## Token log` (standard
   §"Token line format"), for the harness the Cost table names.
7. **Save:** move the plan to `specs/handoffs/` (unless decision 11 keeps it
   in a plain folder's `.scratch/`), write the handoff beside it ("The
   handoff and its summary" in `loop.md`), and on a task branch commit both in one
   commit whose subject has no step ID, then push. A workstation still
   waiting to cut commits nothing.
8. **Ask the kickoff question and wait** (below): as a choice dialog where
   the harness has one, which waits inside the turn; else in text, ending
   the turn.
9. **Record the answer** when it comes (below), then save again:
   a workstation cuts its branch first; refresh the handoff with the mode,
   commit the plan and handoff, push.
10. **Halt or dispatch.** When the answer picks this session (the dialog's
    `This session`, `here` in a typed answer, or any typed answer on a
    runner): print the kickoff summary (waves, expected total, gates, the
    Shape summary and the consolidation decision) and go
    to `loop.md` "Each unit"; nothing needs copying. If this session runs
    another model than the recorded `parent`, first say the `/model
    <alias>` and `/effort high` lines to switch to and wait for the
    Owner's go, as `resume.md` "Resume" step 2 does: the `parent` field
    decides what escalates, so a loop on the other model would run
    without its Opus check, or pay Opus for bookkeeping. Otherwise (`New session`, or a
    typed answer on a workstation without `here`): queue the Kickoff prompt
    as a new session where the harness can (the adapter says how), print
    the prompt on its own (standard §"Printing a prompt in chat"), the
    kickoff summary and the short handoff summary, and halt.

Seed the harness todo list (one todo per wave, first `in_progress`) when
you start dispatching, in this session or the new one.

### The kickoff question

One question, once per plan run, after the Kickoff, Cost table and
counting header are written and saved. It names the waves and their tiers,
the Cost table's expected total, the gates the plan crosses (5 at the
canary, when the first unit has more than one group; 2 or 3 before a
`[deep]` or `[xdeep]` wave after an `[exec]` or `[fast]` one; 4 at a new
milestone; 7 before each `[xdeep]` wave, with its cost), what each mode
does, the parent (Sonnet high with Opus escalations, or Opus high), the guard's dollar limit, the handoff path, the plan's Shape section
(its Creates list, for the Owner to trim, and the consolidation decision), and
on a workstation the branch it will cut. It always carries the exact words
`Proposed mode: <mode>.` and, after them, a line that starts `Reply`; the
Claude Code hook looks for both, in that order, before it counts a typed
answer (a dialog's answer counts under a mode question that starts with
those words, below).
The short handoff summary follows the `Reply` line. On a runner:

    Plan plan-auth-otter: 4 waves, expected ~$26 API-equiv (Cost table above).
    Shape: creates src/auth/otp.py (no module owns one-time codes), src/auth/otp_store.py (its storage);
      modifies 5 files. Consolidation step added as m2.s4 (two waves change source code).
      Strike a file from Creates by naming it, and that step extends an existing file instead.
    Gates it crosses: 5 (canary, wave 1's two groups); 4 and 2 (before wave 3); 7 (before wave 4, [xdeep], ~$14).
    Runner detected (CLAUDE_CODE_REMOTE=true). Proposed mode: unattended.
      unattended: gates 2, 4, 5 and 7 are logged, not asked. A failed commit check or a
        CONCERNS gets an automatic fix-up, up to 2 per group. I stop to ask for information,
        at a plan error, a scope breach, a worker's disclosed breach, a failure after one
        retry (at once on the [xdeep] wave), a group's third failed check or review,
        unplanned [xdeep] work, or projected spend past 3x expected or $50,
        whichever is higher (~$78).
      gated: every gate stops, and so does every failed check or repeat CONCERNS.
    Parent: Sonnet high; gate 0, re-plans, step-ups, a second CONCERNS and an unclear
      question go to an Opus subagent. Add "parent opus" to run the parent on Opus.
    Either way, after every wave I commit and push the plan and its handoff
    (specs/handoffs/handoff-auth-otter.md), and every message that stops or asks ends
    with a short handoff summary. At the end I open a draft PR and work its reviews;
    merging, tags, remote branch deletes, deploys and permission prompts wait for you.
    Reply unattended or gated; name any file to strike from Creates.

On a workstation, the signal line says what was checked and names the
branch; the destination question folds in (there is no separate one):

    No runner signal (CLAUDE_CODE_REMOTE unset, no assigned branch). Proposed mode: gated.
    main is a shared branch, so the run goes on a new task branch, feature/auth-otter:
    your answer is the yes to cut it, and I push it at once.
    Reply gated or unattended; add here to orchestrate in this chat (default: new chat).

**As a choice dialog.** Where the harness has one (Claude Code's
`AskUserQuestion`; the adapter has the shape), print the question above as
text, its `Reply` line included as the typed fallback, then ask one dialog
with three or four questions (the dialog's limit is four):
- **Mode:** the question text starts with the exact words
  `Proposed mode: <mode>.`; the options are `Unattended` and `Gated`, the
  proposed one first and marked `(Recommended)`. Labels stay that plain:
  a label that negates or names the other mode reads as a re-ask. On a
  workstation the question names the branch it will cut.
- **Session:** `This session` or `New session`, marking `(Recommended)`
  on `New session` when the kickoff spent a lot of context (tagging, a
  long plan, exploration) or this session runs another model than the
  parent's (a planning session on Opus, a Sonnet parent), and on `This
  session` otherwise. A new session starts with clean context, on the
  parent's model where the harness sets it; there is no "compact first"
  choice.
- **Parent:** `Sonnet high (Recommended)` and `Opus high`, the first's
  description naming the Opus escalations, the second's its cost (the
  Cost table's orchestrator row at Opus). Where the kickoff wrote `parent
  opus` (Grok Build Desktop, or the Owner asked), that one is first and
  recommended.
- **Shape:** when the Shape section's Creates list has any entry, a fourth
  question naming the new files, with `Keep as listed (Recommended)` and
  `Trim first`. On `Trim first`, the mode and session answers still
  stand: after recording the mode, ask in plain text which files to
  strike, apply it to the plan's Shape section (and to the consolidation
  decision if the count changes), save, and go on to step 10 without
  asking the kickoff question again. Typed, a strike names the file
  (`unattended; strike src/auth/otp_store.py`); a negation ("don't create
  x") re-asks by the rules below, so name the file instead.

Propose gated, and say why, where unattended can't run: no remote for the
plan's repo (decision 11), or a workstation on a harness with no hook to
check it. A runner on such a harness (a Grok Build Desktop cloud agent) still proposes
unattended, saying that the mode rests on the parent there.

An invoking message that names a mode ("orchestrate this unattended") only
sets the proposed mode; the question still runs, so the Owner sees the waves,
the total and the gates before opting in. Only under `runner=ci` do the
invoking words count as the answer: record them, print the kickoff summary
and start.

### Reading the answer

The answer is the Owner's next message after the question, whole, and only
that. Read it like this:

- **Unattended** when it names `unattended` and not `gated`, asks nothing
  back (no `?`) and negates nothing (no, not, never, without, `n't`); or
  when it is a plain yes ("yes", "ok", "sure, go ahead") and the question
  carried `Proposed mode: unattended.` (decision 9).
- **Gated** when it names `gated`, or is a yes to a gated proposal. A yes to
  a gated proposal records gated, never unattended.
- **Re-ask** on anything else: a question back, a negation, "hmm", silence,
  a message that is the plan's Kickoff prompt or holds its mode line, or a
  declined branch cut (above).

`here` anywhere in a typed answer means orchestrate in this chat, and
`parent opus` or `parent sonnet` sets the parent (absent, the field stays
as the kickoff wrote it).

**A dialog's answers** are read the same way, question by question: the
mode question's answer by the rules above (a pick, or words typed under
Other), the session question's pick for step 10, the parent question's
pick for the `parent` field. A declined dialog, one
dismissed, one that resolved itself while the Owner was away, or one that
ended in a request for more questions answers nothing: re-ask. Record
only the mode question's answer on the mode line; the session choice goes
in the handoff.

**Record it:** replace `pending` on the mode line with the mode, set
`parent` from the answer (it sits before `confirmed`, like `guard` and
`fixups`, so the Owner's quoted words never set it), and append
` | confirmed <today> session <S>: <the whole answer, whitespace
collapsed>`. The Owner's words come last on the line, so they may hold any
character; `guard` and `fixups` are read only from before `confirmed`, so
their words never set them. In the same edit add `Run in <mode> mode.` as the
Kickoff prompt's mode line and clear `BLOCKED` from Status. Print the
Kickoff prompt only after this edit: a prompt without its mode line makes
the next session ask again. If the answer
picked the other mode or the other parent, recompute the Cost table's
orchestrator row before any wave runs, and say so. `<S>` is this session's id (Claude Code:
`$CLAUDE_CODE_SESSION_ID`; without it, the basename of the newest
transcript in this project's `projects/<slug>/`, which is wrong when two
sessions share the folder, so check it is the transcript holding this
conversation). The Claude Code hook compares it with its own session id.

### The Kickoff prompt

The Kickoff block's `Prompt to paste into the next chat:` is how a new
session continues the run. After the answer it reads:

    In GaryRudolph/public, read specs/handoffs/plan-auth-otter.md. The plan is already tagged.
    On branch feature/auth-otter (task branch): subagents commit each finished step.
    Run in unattended mode.
    Run the personal-plan-orchestrate skill and resume at its resume.md:
    dispatch subagents per its procedure and pause only where the
    recorded mode stops. Do not execute plan work inline. The mode line
    above is the kickoff answer. If the Status line shows BLOCKED,
    re-post that question and wait; otherwise record the mode, print the
    kickoff summary and begin dispatching.

- **The plan line** names the repo as `<owner>/<repo>` from its origin URL
  (its folder name when it has no remote) and the plan's repo-relative
  path. A plan in no git repo uses `Read <absolute path>.`, and its prompt
  works only on that machine. `plan_state.py` reports gate 0 when no line
  names a repo and a plan.
- **The `On branch` line** names the plan repo's branch. When a repo's
  branch differs (the name was taken there), it lists each:
  `On branches public feature/auth-otter, api feature/auth-otter-quill (task branches): subagents commit each finished step.`
- **The mode line** is exactly `Run in unattended mode.` or `Run in gated
  mode.` on its own line, written with the answer and never before it.
  `plan_state.py` reports gate 0 when it doesn't match the confirmed mode.
- **The skill line** sends the new session to `loop.md`, so a resumed
  parent loads the core and the loop, never this file or the whole
  standard. A prompt written before that line existed ("from the top")
  still works: the core's "Phases" table sends any plan with a `mode:`
  line to `loop.md`.
- **What rewrites it:** after the answer, only a mode switch (its mode
  line) and a cloud session keeping its own branch (its `On branch` line).
  So the handoff's resume step is always "paste the plan's Kickoff prompt".
  The same prompt is what a stop over the context threshold prints beside
  its question (`loop.md` "Stops and the context threshold").
