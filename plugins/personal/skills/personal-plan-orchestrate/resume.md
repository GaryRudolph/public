# Resuming an orchestrate run

Read by a session that picks up a run another session started (a pasted
prompt, a `create_session` child, a resume after a restart), and by any
session when the Owner switches the mode or the parent mid-run. The loop
itself is in [`loop.md`](loop.md).

## Resume

This section covers every session that finds the plan's Kickoff block
with a `mode:` line, whether the Owner pasted the Kickoff prompt or not:
the usual one is a fresh session the Owner opened to answer a stop the last
parent saved (`loop.md` "Stops and the context threshold"). Keep the plan's tagging,
markers, Cost table and counting header as they stand (re-entry adds rows
for waves added since).

The paste counts only when a human message, whitespace collapsed, is the
plan's whole Kickoff prompt as committed, with its mode line; only its `On
branch` lines may differ. "run unattended", the mode line alone, or the
prompt plus "and skip the canary" is not a paste: ask the kickoff question
(`question.md` "The kickoff question").
A paste never answers a gate, a `needs_info` question, a waiver or the
kickoff question.

Three ways in:
- **(a) A new local session on the same machine**, usually right after the
  kickoff halted for a new chat. The clone is on the task branch already.
- **(b) A cloud session.** Claude Code on the web gives each session its own
  `claude/…` branch, cut from the default branch, unless the kickoff
  started this session on the task branch (the Claude Code adapter's
  "A new session"): then the branch is the prompt's, and there is nothing
  to move. If that branch has no
  commits of its own, fast-forward it to the prompt's branch
  (`git fetch origin && git merge --ff-only origin/<prompt branch>`), push
  it, and work there; in the confirmation commit rewrite the prompt's `On
  branch` line and the handoff's branch to yours. If it has commits of its
  own and doesn't hold the plan, stop at gate 0 and say to start a session
  from the prompt's branch.
- **(c) Another machine** (usually a workstation clone on `main`, where the
  plan doesn't exist): `git fetch origin`, read the plan with
  `git show origin/<b>:<path>` without switching, and ask the kickoff
  question with the switch folded in ("I'll switch to `<b>`; your answer is
  the yes to both"). After the answer, `git switch <b>` (a local branch
  tracking `origin/<b>`), then record the answer there.

Then, in this order:
1. **The run is over:** the Kickoff marker reads `plan complete`, or the
   plan is gone from the branch because its PR removed it before going
   ready. Dispatch nothing: name the PR (find it by the branch) and the
   session watching it, if `list_sessions` shows one, and stop.
2. **The parent's model**, here and in a session not started from a paste
   (below). Compare this session's model (on a runner, `get_session` with
   no id; elsewhere, your system prompt) with the mode line's `parent`
   (`plan_state.py next`'s `action.parent`). On another model, dispatch
   nothing and reply as session-handover.md "Handing work to another
   session" says for a wrong model with the right repo: switch in place
   with `/model <alias>` and `/effort high`, then go. A planning session
   on Opus that pasted the prompt for a Sonnet parent is the usual case.
3. **The prompt has a mode line, the plan's mode line is confirmed, and its
   `harness=` and `runner=` tokens equal yours:** replace the mode line's
   ` | confirmed ...` part with ` | confirmed <today> session <S> by Kickoff
   prompt: Run in <mode> mode.`, refresh the handoff, commit and push both
   (with the path (b) rewrite). Do this first even when Status shows
   `BLOCKED`: the Claude Code hook takes an unattended mode only from a
   confirmation that names this session, so without it the Owner's answer
   here can't launch. Then:
   - **Status shows `BLOCKED at gate N`:** re-post that question verbatim,
     from the handoff, as a dialog where it was one and its answers are a
     fixed set (this session is small), with the short handoff summary,
     and wait. The paste answers nothing; the next human message does
     (`loop.md` "After an answer").
   - **Otherwise:** print the kickoff summary with the spend so far, and
     dispatch without asking.
4. **Otherwise ask the kickoff question again** (`question.md`) with a fresh
   proposal: the environment differs (another runner token, or another
   harness, which also recomputes the Cost table and refreshes the counting
   header for that harness), no mode was confirmed yet (a prompt copied
   before the answer), or path (c). A `BLOCKED` question is re-posted
   after it is answered.

A session **not** started from a paste: a gated record carries over when
its `harness=` and `runner=` tokens still match yours (it relaxes nothing;
this session's first launch is a canary that stops at gate 5 when its
unit has several groups and the canary is still due, `gates.md`): record
nothing new and go to `loop.md` "Each unit". An unattended record counts only in the
session that confirmed it. When its tokens match yours, confirm it instead
of re-asking: a short text (the plan, the session and date that confirmed
unattended, the spend so far against the expected total, the guard's
limit, then `Proposed mode: unattended.` and a `Reply unattended or
gated.` line), then a dialog with one question, starting `Proposed mode:
unattended.`, whose options are `Unattended (Recommended)` and `Gated`.
There is no session question: this is the new session. Record the answer
as this session's confirmation (`question.md` "Reading the answer", then
its step 9's save). When the tokens differ, ask the full kickoff question
with a fresh proposal. A `BLOCKED` Status is re-posted once the mode is
confirmed, either way.

**Re-entry with a run in flight.** If the handoff or Status shows a launch
whose result was never recorded, reconcile from git first (uncommitted and
unpushed work in each working directory), report it, and ask before
relaunching. A run that died with its session leaves no record; on Claude
Code the hook then refuses further launches in that session, so continue in
a new session from the pasted prompt.

## Mode switch

A short human message (10 words or fewer) that names `gated` and not
`unattended` switches to gated. Rewrite the mode line's ` | confirmed ...`
part with today, this session and the Owner's words, and the prompt's mode line to
`Run in gated mode.`; commit and push. A switch to unattended takes the Owner's
explicit words naming it, recorded the same way; it also answers a pending
gate that unattended would pass as a checkpoint (relaunch with those words as
the approval), never one that stops in both modes. A message that holds a prompt mode line is a paste and switches
nothing. If a run is in flight, reply with one line and record the switch
first thing in the turn its completion starts; the run finishes as
launched, and from then on the new mode applies. Nothing moves: the plan
and handoff stay in `specs/handoffs/` in both modes.

## Parent switch

A short human message (10 words or fewer) that names `parent opus` or
`parent sonnet` sets the mode line's `parent` field (before `confirmed`):
no gate is answered and the mode stays. In the same edit, rewrite the
Kickoff block's `Next model` rows to the new parent's (the standard's
"Kickoff template"), so a session started from the plan picks the right
model. Before any wave has run, also rerun `scripts/cost_table.py` with
the new `--parent` and replace the table's orchestrator, escalations and
Total rows; after that the expected values stay as they are (the standard's
"Cost table", Idempotence), and the guard follows the Token log's
actuals, which already price each line at its own model. Write it, refresh
the handoff, commit and push, and say the switch takes hold when the
session runs that model: here after the Owner types `/model <alias>` and
`/effort high`, or in the next session started from the Kickoff prompt.
If a run is in flight, reply with one line and record it first thing in
the turn its completion starts. A paste switches nothing.
