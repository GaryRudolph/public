# The kickoff question

Part of [`SKILL.md`](SKILL.md): the one question a plan's kickoff asks,
how to read its answer, and the Kickoff prompt that carries the answer to
a new session. Read it at [`kickoff.md`](kickoff.md) step 8, or when
[`resume.md`](resume.md) "Resume" sends you to ask again or read an
answer; a resumed session needs nothing else from `kickoff.md`. Section
names in quotes refer to this file unless they name another.

Contents: [The kickoff question](#the-kickoff-question) · [Reading the answer](#reading-the-answer) · [The Kickoff prompt](#the-kickoff-prompt)

## The kickoff question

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
  decision if the count changes), save, and go on to `kickoff.md` step 10 without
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

## Reading the answer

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
Other), the session question's pick for `kickoff.md` step 10, the parent question's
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
picked the other mode or the other parent, rerun `scripts/cost_table.py`
with its `--waits` or `--parent` before any wave runs, replace the
orchestrator rows and Total, and say so. `<S>` is this session's id (Claude Code:
`$CLAUDE_CODE_SESSION_ID`; without it, the basename of the newest
transcript in this project's `projects/<slug>/`, which is wrong when two
sessions share the folder, so check it is the transcript holding this
conversation). The Claude Code hook compares it with its own session id.

## The Kickoff prompt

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
- **The skill line** sends the new session to `resume.md`, so a resumed
  parent loads the core, `resume.md` and then the loop, never `kickoff.md`,
  this file (unless `resume.md` sends it here) or the whole standard. A
  prompt written before that line existed ("from the top"), or one that
  still names `loop.md`, still works: the core's "Phases" table sends any
  plan with a `mode:` line to `resume.md`.
- **What rewrites it:** after the answer, only a mode switch (its mode
  line) and a cloud session keeping its own branch (its `On branch` line).
  So the handoff's resume step is always "paste the plan's Kickoff prompt".
  The same prompt is what a stop over the context threshold prints beside
  its question (`loop.md` "Stops and the context threshold").
