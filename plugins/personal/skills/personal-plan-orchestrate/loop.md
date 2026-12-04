# The loop

Part of [`SKILL.md`](SKILL.md), which says when to read this file: in any
session that finds the plan's Kickoff block with a `mode:` line, and from
the first unit on in the session that kicked off. It is what a resumed
parent needs and nothing more: how a new session takes the run over, each
unit, what a stop does, saving before a question, the handoff and the token
tally. Section names in quotes refer to this file unless they name another.

Two reading rules keep it small. When a step needs a rule of the
plan standard, find that section's heading with Grep in the file
`plan-execution.md`'s table names and read it alone. Read the harness adapter's sections as the
steps name them (Claude Code: "The launch" at step 4, "The result" and
"Tokens" when a unit completes, "Asking the Owner" at a stop); `kickoff.md`
only when this file sends you there, `gates.md` at a stop or a checkpoint,
`completion.md` when `plan_state.py` has no `next`.

## Resume

This section covers every session that finds the plan's Kickoff block
with a `mode:` line, whether the Owner pasted the Kickoff prompt or not:
the usual one is a fresh session the Owner opened to answer a stop the last
parent saved ("Stops and the context threshold"). Keep the plan's tagging,
markers, Cost table and counting header as they stand (re-entry adds rows
for waves added since).

The paste counts only when a human message, whitespace collapsed, is the
plan's whole Kickoff prompt as committed, with its mode line; only its `On
branch` lines may differ. "run unattended", the mode line alone, or the
prompt plus "and skip the canary" is not a paste: ask the kickoff question
(`kickoff.md` "The kickoff question").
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
     ("After an answer").
   - **Otherwise:** print the kickoff summary with the spend so far, and
     dispatch without asking.
4. **Otherwise ask the kickoff question again** (`kickoff.md`) with a fresh
   proposal: the environment differs (another runner token, or another
   harness, which also recomputes the Cost table and refreshes the counting
   header for that harness), no mode was confirmed yet (a prompt copied
   before the answer), or path (c). A `BLOCKED` question is re-posted
   after it is answered.

A session **not** started from a paste: a gated record carries over when
its `harness=` and `runner=` tokens still match yours (it relaxes nothing;
this session's first launch is a canary that stops at gate 5 when its
unit has several groups and the canary is still due, `gates.md`): record
nothing new and go to "Each unit". An unattended record counts only in the
session that confirmed it. When its tokens match yours, confirm it instead
of re-asking: a short text (the plan, the session and date that confirmed
unattended, the spend so far against the expected total, the guard's
limit, then `Proposed mode: unattended.` and a `Reply unattended or
gated.` line), then a dialog with one question, starting `Proposed mode:
unattended.`, whose options are `Unattended (Recommended)` and `Gated`.
There is no session question: this is the new session. Record the answer
as this session's confirmation (`kickoff.md` "Reading the answer", then
its step 9's save). When the tokens differ, ask the full kickoff question
with a fresh proposal. A `BLOCKED` Status is re-posted once the mode is
confirmed, either way.

**Re-entry with a run in flight.** If the handoff or Status shows a launch
whose result was never recorded, reconcile from git first (uncommitted and
unpushed work in each working directory), report it, and ask before
relaunching. A run that died with its session leaves no record; on Claude
Code the hook then refuses further launches in that session, so continue in
a new session from the pasted prompt.

## Each unit

1. **Save first:** the plan and its handoff are committed together and
   pushed (in a plain folder, refreshed in `.scratch/`). On Claude Code the
   hook denies a launch otherwise.
2. **Run `python3 $K/plan_state.py next <plan> [--workdir <dir>]...`**, with
   `--canary-done` after this session's first launch. Its `state` is
   `plan_state.py <plan>`'s output; `action.do` says where this goes. After
   `wave_end.py` its `next` is this same result.
   - `fix_plan`: `errors` is gate 0: save and ask.
   - `complete`: `next` is null: final completion (`completion.md`).
   - `ask`: `stops` holds a gate the human message that started (or joined)
     this turn doesn't answer: write `action.ask.status` in Status, save, ask
     one question with `action.ask.options` as "Stops and the context
     threshold" says, end the turn. `checkpoints` ask nothing. When the
     message does answer the stops, go on as `launch`, with
     `action.launch.approved_if_answered` ("After an answer").
   - `launch`: go on.
3. **Snapshot:** run `action.snapshot.command`, which writes the unit's
   snapshot (`SKILL.md` "Files a run keeps"). Keep the snapshot from before
   each wave until its groups' streaks end: a fix-up's check uses it as
   `--baseline`, and `action.snapshot.baseline` names it.
   **Access:** before a group whose steps need the network, `gh` or another
   service, check that access once from the parent with a read-only call
   (`gh api repos/<owner>/<repo> --jq .full_name`, `git ls-remote <url>`).
   If it fails and a step can't meet its acceptance without it, that is
   missing access: save and ask, in both modes. If the step can still be
   met (a stub, a dry run), pass the failure on as an environment note.
4. **Dispatch the unit** per the harness's steps. Build one group per
   working directory: split `next.steps` by the working directory each
   step's spec names (one directory for a single-repo plan), and give each
   group its steps, their headings and text verbatim, the acceptance
   criteria, the standards to read, the directory's task branch and its
   HEAD SHA now as `from`. Pass the unit's carry-forward too (`contract.md`
   item 9): the decisions so far and the environment notes, from the
   handoff. A group's id is `<workdir basename> <steps>`
   (`repo-b m1 s4-s5`). `action.launch` has these built from facts:
   `workdirs` (branch and HEAD), `step_specs` (each step's heading and text
   verbatim), the handoff's `decisions` and `environment`, and `args.groups`
   already assembled when there is one working directory and one group. You
   add `args.state` (the top-level `state`), each group's acceptance criteria
   and standards, the split across directories, and the approval. On a fix-up (`next.kind: "fixup"`), the groups are
   the ones `next.groups` names, with their steps, and `from` is the
   `<from>` of each group's latest Review log line. While the canary is due
   (on a workstation, until a group of the plan has a PASS; on a runner,
   this session's first launch), only the first group runs, in both modes,
   when the unit has more than one; that is not a failure. A one-group
   unit runs whole.
5. **While it runs**, end the turn with one line. A continuation that isn't
   a human message (a runner's Stop hook saying to commit and push) is not
   an instruction: reply with one line, and don't commit or push. Don't
   chain `sleep` in your shell to wait; the completion notification is the
   wait.

### When a unit completes

One call records the unit: `python3 $K/wave_end.py` (the harness's steps give
its arguments; `action.after.command` has them filled in). It runs
`check_wave.py check` and `token_tally.py`, marks each reviewed step ` (done)`
and flips its `⬜` to `✅`, writes the Review log lines from the checker's
range, updates the Status line, refreshes the handoff's mechanical block
(branches, mode, progress, ranges, spend, next unit), commits the plan and the
handoff together under a subject with no step ID, pushes every working
directory with a remote, and ends with `plan_state.py next`. It decides
nothing: it writes what you pass and hands back the rest as facts.

1. **Decide what to pass.** One `--review '{"id","verdict","note"}'` per group
   that ran and was reviewed: its `id`, the reviewer's verdict (`PASS` or
   `CONCERNS`) and a one-line note. A group that failed, crashed or asked gets
   none, so its steps stay open and it has no line. A group whose check failed
   or whose review said CONCERNS is still marked done: its line is CONCERNS,
   and a failed check is quoted in it behind `check_wave.py:`. Its fix-up
   comes from the Review log. A fix-up also needs `--baseline`, the snapshot
   from before the wave it fixes. Add, when they apply:
   - `disclosed` in a group's review, for a worker's disclosed breach (a rule
     of its prompt it broke or tried to break: an outward command, an edit
     outside its directory, a push; on Claude Code the result's `breaches`,
     elsewhere its summary). It makes the line CONCERNS whatever the review
     said and starts the note `worker disclosed:`.
   - `--passed "<gates>"`, the checkpoints this unit passed unattended.
   - `--escalated "<reason>"`, once per call a Sonnet parent handed to its
     Opus subagent for this unit (`SKILL.md` "The parent"): `action.escalate`
     from `plan_state.py next`, and any re-plan, step-up or unclear
     `needs_info` the unit raised. It lands once, on the unit's first line.
     When no group of the unit was reviewed (a lone `needs_info`, a
     failure), `wave_end.py` has no line to put it on and isn't run: add it
     as a bullet under the handoff's **Escalations** heading in the save
     before the question instead.
   - `--decision` for a decision a passed group made that changes a later
     step's text (quoted from its Review log line or the worker's `decided`),
     `--env` for each `env:` line in a worker's surprises, and `--creates` for
     a file in the worker's `newFiles` that the reviewer passed and the Shape
     section's Creates list lacks.
   - `--lease`, after a fix-up that reworded pushed commits.
2. **Run it and read the result.** `attention` lists what to look at: a
   failed check, a CONCERNS, a MISROUTED line (gate 1: `next` is then `ask`
   at gate 1), an unreviewed group, a push failure. `next` is step 2 of "Each
   unit", already run on the saved plan.
   - **A worker's disclosed breach**, blocked or ran, is gate 1 in both modes
     with no automatic retry or fix-up: on Claude Code the run stops there,
     and `plan_state.py` makes the group's `N-fix` gate 1, never a
     checkpoint. Write `BLOCKED at gate 1`, save, and ask, saying whether it
     ran and what, if anything, left the machine or the directory. The Owner
     answers with the fix-up, a waiver, or a re-plan.
   - **Exit 2** means it refused and wrote nothing, and `refused` says why. A
     scope breach (`gates.md`) stops at gate 1 in both modes: no Review log
     line, the group's steps left open, `BLOCKED at gate 1`, save, ask. A plan
     error is gate 0. A bad argument is yours to fix before you run it again.
   - **Exit 1** means the files are written and committed but a push failed:
     run the retry command it gives.
3. **At a stop**, the Status line the script wrote (`<done>/<total> groups
   done | last review: wave-<label> PASS|CONCERNS | current: <next unit> |
   updated <today>`) gets `BLOCKED at gate <N>` and, when worker commits
   weren't reviewed, `UNREVIEWED <sha>...`; then save per "Questions, and
   saving before them". Update the todo list.
4. **Go on:**
   - The unit passed, or failed in a way that isn't a stop for this mode:
     back to step 1 of "Each unit" in this same turn, with no approvals.
     Unattended, a failed check that isn't a scope breach doesn't stop:
     `plan_state.py` makes the fix-up the next unit, a checkpoint until the
     cap is spent.
   - The unit stopped at a gate, or a check or scope breach stops here:
     save with `BLOCKED at gate <N>` and any worker questions, then ask one
     question that names each repo's commit range and the next unit, with the
     short handoff summary, and wait, as "Stops and the context threshold"
     says: under the threshold a choice dialog where the harness has one (its
     options name the next unit, `Stop here`, and any step-up or waiver the
     gate allows), else text; over it, text and the Kickoff prompt, ending the
     turn.
   - `plan_state.py` has no `next`: final completion (`completion.md`).

### After an answer

In the turn the Owner's answer starts (a typed reply) or joins (a dialog's
answer), first check that no other session took it. Where the plan's
repo has a remote, `git fetch origin <task branch>`: if `origin/<task
branch>` moved past this session's last push (the save at its stop, or in
a resumed session its confirmation commit), another session took the run
over. With no remote (a gated plan on a workstation, `SKILL.md` "Files a
run keeps"), compare the branch's `HEAD` with this session's last commit
instead, since a session on the same machine commits to the same
checkout; a plan in no git repo has nothing to compare, so skip the
check. Say so in one line, naming it
where `list_sessions` shows it (`<branch> moved on to <sha> in <session>;
answer there, this one stops here`), and end, writing nothing. Otherwise clear `BLOCKED`, then go through "Each unit" from step 1 (refresh
the handoff, commit, push, `plan_state.py`, a fresh snapshot) and launch the
unit with their message, or the label they picked, as the approval, verbatim, and each gate approved for the launched unit's wave: every gate
the last run stopped at (gate 5 after a gated canary, though Status no
longer shows it) and every gate in `plan_state.py`'s `stops`. Never approve
`gate-0` or `gate-mode`: they clear only from the plan (fix the plan, or
record the kickoff answer), and nothing accepts an approval for them. A
`needs_info` group also carries `answer: {question, answer}`, the answer
being the same words. A gate answer counts only in the turn the Owner's message
starts or joins; never reuse it in a later turn. Gated, an answer at gate 1
may also be a step-up (gate 6, plus gate 7 into `[xdeep]`), a
re-plan (new waves take the next unused numbers, with their markers after
the last marker in the file, since gate 0 checks the numbering in file
order, and get Cost table rows with expected `—`), or a waiver.

## Stops and the context threshold

A stop is any turn that ends mid-run to wait for the Owner: a gate in
`stops`, a worker's `needs_info`, the guard, gate 0, a scope or disclosed
breach, missing access. The kickoff question has its own session question
(`kickoff.md`), and completion waits on no one (`completion.md`). The
Owner often answers hours later, and the first call after the cache lapses
writes the whole context again, so the parent's size decides where the
answer is cheapest. After the save ("Questions, and saving before them",
steps 1-4), measure it:
- **Claude Code:** `python3 $K/token_tally.py --session-dir
  $C/projects/<slug>/<S> --context` (the adapter's "Runner signal and
  setup" defines `C`, the slug and `S`): the last call's input, cache read
  and cache write, from this session's transcript.
- **Grok Build Desktop:** no count the parent can read: treat every stop as over.

**Under about 150k tokens**, ask as step 5 of "Questions, and saving
before them" says: a dialog where the answers are a fixed set.

**Over it**, end the parent, so the Owner can answer in a fresh session
that pays only its ~100k start:
1. Ask in text, never a dialog, so the turn ends and nothing stays pending
   here, with the short handoff summary. A fixed-choice stop (a gate, the
   guard) names the replies the dialog's options would have been (`Reply
   "continue wave 3 [deep] m3 s1", "stop here", or "waive: <the
   concern>"`); an open question (a worker's `needs_info`, missing access,
   a re-plan) is asked as it stands, verbatim, for the Owner's own answer,
   which the launch then carries as the group's `answer`.
2. Under the question, one line, `Answer here, or paste this into a new
   session (/model <parent alias>, /effort high) and answer there: cheaper
   after a long gap. Not both.`, with `sonnet` or `opus` from the mode
   line's `parent`, then the plan's Kickoff prompt on its own
   (session-handover.md "Printing a prompt in chat").
3. End the turn. Don't start the fresh session yourself: it would pay its
   start now and again when the cache lapses before the answer.

In the fresh session, "Resume" records the paste, re-posts the question
from the handoff, and the answer goes through "After an answer" there. An
answer given here goes through "After an answer" here, whose first check
catches one already taken elsewhere. Either way the hook checks the same
things: in a session with no launch yet, its baseline for a raised guard,
a raised fix-up cap and a new waiver is the plan as committed before the
session began (`adapters/claude-code-ref.md` "The hooks"). One cost stays: on a runner a
fresh session's first launch canaries again when its unit has several
groups (`gates.md`), so gated it adds a gate-5 stop.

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
model. Before any wave has run, also recompute the Cost table's
orchestrator row and Total at the new parent's rates, as the kickoff
does; after that the expected values stay as they are (the standard's
"Cost table", Idempotence), and the guard follows the Token log's
actuals, which already price each line at its own model. Write it, refresh
the handoff, commit and push, and say the switch takes hold when the
session runs that model: here after the Owner types `/model <alias>` and
`/effort high`, or in the next session started from the Kickoff prompt.
If a run is in flight, reply with one line and record it first thing in
the turn its completion starts. A paste switches nothing.

## Questions, and saving before them

Before drafting any of the questions below, a Sonnet parent escalates the
call (`SKILL.md` "The parent"): the Opus subagent drafts the question and
its recommended option, and the stop happens as the mode says. A call is
escalated once: in the turn the Owner's answer starts or joins ("After an
answer"), `action.escalate` still lists the streak it answered, and the
launch goes ahead on the answer without escalating it again.

Unattended, the parent asks only for what is the Owner's:
- an ambiguous spec (a worker's `needs_info`, or a choice the plan leaves
  open); missing access or credentials (a `needs_info`, a push refused by a
  ruleset, a git email mismatch);
- a choice with materially different outcomes: a re-plan, dropping a wave,
  a step-up past the automatic one, the guard;
- a third failure on a group, a scope breach, a worker's disclosed breach,
  gate 0, and gate 1 after the automatic retry or at once;
- outward actions. The PR at completion is not one: it opens as a draft
  and its watch goes to a Sonnet session (`completion.md`).

Gated mode asks all of these, plus every gate, every failed check and every
repeat CONCERNS.

**Save, then ask** (core.md "Save before you wait"), in this order:
1. Update the plan: `(done)` markers, the Review log, the Token log
   (including the parent's own open stretch, "Token tally"), and Status's
   `BLOCKED at gate N`. This holds for every save that ends a turn to wait
   or ends the session: a gate, a question, the kickoff question, the halt
   for a new chat, and final completion.
2. Refresh the handoff with the question verbatim.
3. Commit the plan and the handoff. On a runner, commit everything in the
   tree, a partial step under an honest subject; a workstation stages only
   its own paths.
4. Push every working directory that has a remote, in both modes. Worker
   commits not yet reviewed are pushed too, labeled `UNREVIEWED` in Status,
   the handoff and the question (decision 12).
5. Ask one question, with the short handoff summary, as "Stops and the
   context threshold" says: under the threshold, a choice dialog where the
   harness has one and the answers are a fixed set, else plain text; over
   it, plain text with the Kickoff prompt under it. Either ends the turn.

A usage limit is the one stop where this can't run: the run fails, its
commits stay unreviewed and unpushed, and the pushed handoff is one wave
behind. The next human turn reconciles from git before relaunching. A
scheduled relaunch after the limit resets may run checkpoints, but never
answers a gate.

## The handoff and its summary

**The handoff** (`handoff-{topic}-{word}.md` beside the plan) is refreshed
before every commit of the plan, in both modes. `wave_end.py` rewrites its
mechanical fields (branches, mode, progress, ranges and verdicts, spend, the
next unit, the resume line) between `<!-- wave_end:begin -->` and
`<!-- wave_end:end -->`, and appends the decisions and environment notes you
pass it; the prose around the block is yours. It holds: the branch (every
repo's, when they differ), the mode, what's done with each group's commit
range, the Review log verdicts, the fix-ups, retries and checkpoints with
their reasons, the Token log total against the Cost table's expected total,
the next unit, how to resume ("paste the plan's Kickoff prompt into a new
session; it resumes at the skill's `loop.md`"), and any pending question
verbatim, which a fresh session re-posts word for word. Two carry-forward sections ride along, quoted
into each later launch (`contract.md` item 9): **Decisions so far** (decisions a
passed unit made that change later steps' text) and **Environment notes**
(workarounds the run's agents found, such as a tool version or a missing
binary). At a stop and at completion it is final: the
same fields plus the question or the PR ask, and at completion the
Completion summary.

**The short handoff summary**, about six lines, ends every message that
stops, asks, or ends the run, in both modes: the branch and the handoff
path; the waves and fix-ups done with their ranges; spend against expected;
the next unit or the question. It goes in the chat, and the handoff on the
branch; posting either anywhere else is an outward action.

## Token tally

Every token figure is a token line (plan-tokens.md "Token line
format"; `token_tally.py` prints them ready to append),
appended to `## Token log` below its counting header as soon as it exists:
- **Workers and reviewers:** `wave-<label> <group-id>` and
  `review-wave-<label> <group-id>`, per model; a fix-up's lines use its
  label (`wave-2-fix2`); a retry keeps its wave's.
- **The parent:** `orchestrator-kickoff <plan name>` for the session that
  kicked off, up to its first launch; `orchestrator-resume <plan name>` for
  any later session (a pasted Kickoff prompt, a re-entry, a fresh session
  answering a stop), up to its first launch; then `orchestrator-wave-<N> <group-id>` for each stretch after a
  launch, where wave N is the unit that launch carried. Windows don't
  overlap, so the guard never counts the parent twice.
- **The open stretch.** Every save that ends a turn to wait or ends the
  session ("Questions, and saving before them") first appends the parent's
  stretch since its last line, up to now, under that stretch's row. If the
  same session goes on (the Owner answers here), the next line for the same row
  covers the longer span and replaces the one written at the stop (the
  standard's replace rule). So a session that ends at a gate, at the
  kickoff's halt for a new chat, or at completion leaves no parent spend
  unlogged.

Price each line at its own model's list rates (API-equivalent, whatever the
harness bills), never a blended rate. At a stop, print the lines so far and
their total. At completion, `completion.md` adds the Cost table's actual
columns from the Token log.
