# Claude Code adapter

How `personal-plan-orchestrate` runs on Claude Code. [`SKILL.md`](../SKILL.md)
is the core, and [`loop.md`](../loop.md) the loop. This file is only what
is different here, in the order the loop reaches it: the dispatch call and
its arguments, the hooks that check it, the run's result, what a runner and
a limit do to it, and the tally. `loop.md` "Each unit" and "When a unit
completes" say when each step below happens; read a section of this file
when the loop names it.

`<P>` is the plugin's name, read as in `SKILL.md` "Detection" (a renamed
copy of the plugin has its own). `K` is this skill's `scripts/` folder.

Contents: [Runner signal and setup](#runner-signal-and-setup) · [Asking the Owner](#asking-the-owner) · [The launch](#the-launch) · [The result](#the-result) · [Tokens](#tokens) · [Reference](#reference) (the pieces, the hooks, the Agent path, runners and recovery, permissions, gotchas: [`claude-code-ref.md`](claude-code-ref.md))

## Runner signal and setup

The runner signal is `CLAUDE_CODE_REMOTE=true`, plus the branch the cloud
session was assigned (`kickoff.md` "Runner signals" has the tokens to write
down: `harness=claude-code`, and `runner=cloud`, `self-hosted`, `ci` or
`none`). The gate hook reads the same environment, so the tokens you record
are the ones it compares.

Once per session:
- `C` is `${CLAUDE_CONFIG_DIR:-$HOME/.claude}`. The session's transcript is
  `$C/projects/<slug>/<S>.jsonl`, where `<slug>` is the working directory
  with every character but a letter or digit turned into `-` and `<S>` is
  `$CLAUDE_CODE_SESSION_ID`. A workflow run's record is
  `$C/projects/<slug>/<S>/workflows/<runId>.json`, written when the run
  ends.
- If `K` isn't known from the skill's base directory:
  `find "$C" /root/.claude -path "*<P>-plan-orchestrate/scripts/plan_state.py" 2>/dev/null | head -1`.

## Asking the Owner

Every fixed-choice question is an `AskUserQuestion` call; open questions
(a worker's `needs_info`, a re-plan) stay text. The dialog waits inside the
turn, so save first ("Questions, and saving before them" in `loop.md`).
A parent over the context threshold asks a stop's question in text instead,
with the Kickoff prompt under it (`loop.md` "Stops and the context
threshold"): a fixed-choice question's options below become the replies
the text names, and an open question is asked as it stands.
- **The kickoff question:** the text block first (it keeps its `Reply`
  line, the fallback if the Owner declines the dialog and types), then one call
  with three questions (four with Shape, `question.md`):

  ```json
  { "questions": [
      { "header": "Mode", "question": "Proposed mode: unattended. Which mode for plan-auth-otter?",
        "options": [ { "label": "Unattended (Recommended)", "description": "Gates 2, 4, 5 and 7 are logged; stops only for questions, failures, premium work and the guard (~$78)." },
                     { "label": "Gated", "description": "Every gate, failed check and repeat CONCERNS stops." } ],
        "multiSelect": false },
      { "header": "Session", "question": "Run plan-auth-otter in this session or a new one?",
        "options": [ { "label": "New session (Recommended)", "description": "Queue the Kickoff prompt as a new session with clean context." },
                     { "label": "This session", "description": "Dispatch wave 1 now." } ],
        "multiSelect": false },
      { "header": "Parent", "question": "Which model runs the parent for plan-auth-otter?",
        "options": [ { "label": "Sonnet high (Recommended)", "description": "Bookkeeping on Sonnet; gate 0, re-plans, step-ups and a second CONCERNS go to an Opus subagent." },
                     { "label": "Opus high", "description": "The parent decides those itself; orchestrator row ~$9 instead of ~$4." } ],
        "multiSelect": false } ] }
  ```

  Never fill in `answers`, `annotations` or `response` yourself: the hook
  then counts none of the dialog.
- **The confirmation** in a session that wasn't started from a paste,
  under a matching unattended record: the short text, then one question
  and no session question:

  ```json
  { "questions": [
      { "header": "Mode", "question": "Proposed mode: unattended. Keep the unattended run confirmed in session aeb2cfec for plan-auth-otter?",
        "options": [ { "label": "Unattended (Recommended)", "description": "Dispatch wave 1 now; ~$2.46 of ~$26 spent, guard ~$78." },
                     { "label": "Gated", "description": "Every gate, failed check and repeat CONCERNS stops." } ],
        "multiSelect": false } ] }
  ```
- **A gate or a stop:** one question, its text naming each repo's commit
  range, with options such as `Continue wave 3 [deep] m3 s1`, `Stop here`,
  and the step-up or waiver the gate allows (`Waive: <the concern>`). The
  approval you launch with is the picked label, verbatim, or the words the Owner
  typed under Other.

**How the hook reads them.** An answer picked in a dialog is a human
message of the turn it joins, after its question's text: a gate answered
in the turn a completion notification started launches in that same turn.
It counts for nothing when the call's input carried answers, when the
dialog was declined, when it resolved itself while the Owner was away
(`afkTimeoutMs`), or when they asked for more questions (`followUp`); re-ask
then. A `Gated` pick in a later dialog is a take-back, like a short typed
message naming gated.

**A new session.** When the session answer is `New session`, after the
save, start or queue it (load a deferred tool with ToolSearch):
- **On a cloud runner** (`runner=cloud`) with
  `mcp__claude-code-remote__create_session`: start it on the task branch.
  `source_url` is the plan's repo (`https://github.com/<owner>/<repo>`),
  `source_revision` and `outcome_branch` are both the task branch, `title`
  is `[exec] Orchestrate <plan name>` (`[deep]` under `parent opus`), and `prompt` is the Kickoff prompt
  verbatim. `outcome_branch` makes the harness assign the task branch
  instead of a fresh `claude/…` one, so the run stays on one branch and
  path (b) has nothing to move. Push the task branch first: a
  `source_revision` that isn't on the remote fails at start
  (`ref_not_found`). Pass `model` and `effort` from `plan_state.py next`'s `action.parent` (`claude-sonnet-5-5` or, under `parent opus`, `claude-opus-5-5`; `high`), and `permission_mode`
  this session's (`get_session` with no id): left unset, a probe's child
  got `default`. If this session's mode is `plan`, use the card below
  instead: a child in plan mode stalls at plan approval. A plan spanning repos passes only the plan's repo; the new
  session attaches the rest with `add_repo` and switches each to its task
  branch. The prompt arrives as `inbound_origin: mcp_create_session`, not
  a human message, so it is no paste: the new session asks the Owner to confirm
  unattended with one click ("A session **not** started from a paste" in
  `resume.md` "Resume", and "The confirmation" above). Say so, with the new
  session's id. If the call fails, fall back to the card.
- **Elsewhere**, queue it with `mcp__ccd_session__spawn_task`: `title`
  `[exec] Orchestrate <plan name>` (`[deep]` under `parent opus`), `tldr` one line starting `Sonnet high:` (`Opus high:`)
  and naming the waves and the mode (the card starts on this session's
  model unless the Owner sets it under Options), and `prompt` the Kickoff prompt verbatim, so the new session's
  first message is a paste the hook accepts. The tool's own description
  says not to use it for parts of your own task; the Owner asked for this one.
  On a runner, the card's session gets its own `claude/…` branch, which
  path (b) fast-forwards.

Then print the prompt on its own (standard §"Printing a prompt in chat")
for when neither tool exists or the card is dismissed. For a card or a
paste, say once that the new session picks its own model: `/model sonnet`
(`/model opus` under `parent opus`), `/effort high`.

## The launch

Call the Workflow tool with `name: "<P>:plan-segment"` (never `script` or
`scriptPath`) and `args` as a JSON object, never a string. Each launch is
one dispatch unit, at the end of `loop.md` "Each unit" step 4.

```json
{ "plugin": "<P>",
  "plan": { "name": "plan-auth-otter", "path": "/abs/path/specs/handoffs/plan-auth-otter.md" },
  "state": { "...": "plan_state.py's output, verbatim; re-run it after your last plan edit" },
  "canaryDone": true,
  "approved": [{ "gate": "gate-5", "wave": 1 }],
  "approval": "yes, continue wave 1",
  "groups": [{ "workdir": "/abs/path/repo-b", "branch": "feature/auth-otter",
               "steps": ["m1.s2"], "spec": "#### s2 - [exec] Add beta.txt\n…",
               "acceptance": "…", "standards": [], "from": "a08d5d2" }],
  "decisions": "review wave-1 (repo-b m1 s1) …: PASS - … (verbatim, from the handoff)",
  "environment": "golangci-lint 2.5.0 fails on this module: use 2.6.0" }
```

- `canaryDone` is false on this session's first launch and true after,
  whether that launch split off a canary, ran whole with one group, or ran
  whole because the plan's canary had already passed (a workstation after
  the first PASS). The script decides whether to split; the hook only
  checks that the flag is honest.
- `state` carries the plan's `shape`, `plan_start` and `canary_passed`,
  so the launch needs no field for them: the script quotes the Shape
  section into every worker and reviewer prompt from `state`.
- `steps` are the IDs `plan_state.py` reports, which commit subjects carry:
  a heading `#### s2` under `## m1` is `m1.s2`.
- `approved` is `[]` except in the turn the Owner's answer started (or joined):
  then one `{gate, wave}` per gate they answered, `wave` being the launched
  unit's wave number ("After an answer" in `loop.md` says which gates).
  `approval` is a top-level string beside `approved`, never inside its
  items, holding their message verbatim.
- A `needs_info` group adds `"answer": {"question": "…", "answer": "<the same words as approval>"}`.
- A fix-up unit's groups are the ones `plan_state.py`'s `next.groups` names.
- `decisions` and `environment` are optional strings, the handoff's
  "Decisions so far" and "Environment notes" verbatim (`contract.md` item 9);
  every worker and reviewer of the unit gets them.
- Optional, each needing the Owner's approval: `stepUp` (`"exec"`,
  `"deep"` or `"xdeep"`, above the unit's tier: gate 6, plus gate 7 into
  `[xdeep]`) and `xdeepDrafts: 2-4` (an `[xdeep]` unit only; gate 7 in
  every mode). There is no `max`: a launch that sets it is gate 0.

**The launch result.** `async_launched` with a `runId`: end the turn with
one line. `error` set: the script failed its own check, gate 0.
`remote_launched`: the run went to a cloud session whose commits land
elsewhere, gate 0; use the Agent path. Show any `warning` to the Owner. A hook
deny reads `PreToolUse:Workflow hook error: personal-plan-orchestrate gate:
…` even when the hook exited 0: it is a deny. Quote it, fix what it names
(table below), and never work around it.

## The result

The completion notification starts the turn. Then, for "When a unit
completes" in `loop.md`:
- **record:** `python3 $K/wave_end.py --plan <plan> --snapshot <snapshot>
  --run $C/projects/<slug>/<S>/workflows/<runId>.json --review '<json>'...
  --session-dir $C/projects/<slug>/<S> --parent-window <prevRunId>:<runId>
  --parent-row "orchestrator-wave-<N> <group-id>"` (add `--baseline` for a
  fix-up). `plan_state.py next` prints it with the paths filled in as
  `action.after.command`. It runs `check_wave.py check` (the record supplies
  the group list and the plan path) and the tally ("Tokens" below), then does
  the bookkeeping of "When a unit completes" in `loop.md`; each `--review` is
  `{"id","verdict","note"}`.
- **The record's `result`:** `stop` (`done`, `gate`, `end`), `gates`,
  `checkpoints` (log them), `retries` (log them), `questions` (a
  `needs_info` group's question, asked verbatim), `breaches` (`{id,
  breach}` for every rule a worker disclosed breaking: the run stopped at
  gate 1 for them, and `loop.md` "When a unit completes" makes each group
  CONCERNS), and per group `work` (with `breaches`, `newFiles`, each file
  the worker created with its reason when the Shape section lacks it, and
  `surprises`, whose `env:` lines go to the handoff's Environment notes),
  `review` (verdict, note, findings), `from`, `branch`, `tier` (`fast` for
  a check-only fix-up, whatever its wave's tier).
- A `stop` of `gate` or a failed check goes to the branch step in `loop.md`
  (a fix-up is the next unit, or the stop is asked); `done` goes back to
  "Each unit"; `end` is final completion (`completion.md`).

## Tokens

`token_tally.py` reads `subagents/workflows/<runId>/agent-*.jsonl` and the
`.meta.json` labels. It follows the standard's source precedence: one call
per `message.id`, with its usage from the line that carries `stop_reason`; a
call with no such line keeps its input-side counts and gets 1,000 output
tokens, and its line ends `(output est.) session <id>` (almost every Opus
subagent call). A fix-up's rows are `wave-N-fix`, then `wave-N-fix2`, with
`review-wave-…` beside them. An automatic retry keeps its wave's row and is
routed by its own tier. `<model>` drops a trailing `-YYYYMMDD`; pricing and
the routing check use the raw id. Workflow workers get no token
instruction: the parent writes every token line from this tally.

A Sonnet parent's escalation is an `Agent` call labeled `Escalate Wave
<n> of <t> [<tier>] <group-id>`, written beside the runs in `subagents/`:
with `--run`, the tally finds those too and prices each on row
`escalate-wave-<n> <group-id> <agent id>`, expected on Opus
(`--check-routing` flags one on another model). Each escalation has its own
row and is whole each time, so a later tally's line replaces only its own
earlier line, never another session's escalation of the same wave.

`wave_end.py` runs this itself from its `--session-dir`, `--parent-window` and
`--parent-row`, and appends the lines. To tally by hand after a launch
completes:

    python3 $K/token_tally.py --session-dir $C/projects/<slug>/<S> --run <runId> \
      --check-routing --parent-window <prevRunId>:<runId> \
      --parent-row "orchestrator-wave-<N> <group-id>"

Wave N is the unit the previous run carried. For a session's first run,
the window is `start:<runId>` and the row `orchestrator-kickoff <plan
name>` in the session that kicked off, `orchestrator-resume <plan name>` in
any later one. At a save that ends a turn to wait or ends the session
(`loop.md` "Token tally", the open stretch), tally `--parent-window
<lastRunId>:end` (or `start:end` before any launch) under the same row,
and let the later line of that row replace it if the session goes on.
Windows don't overlap, so the guard never counts the parent twice. Parent
lines are exact; the turn being written isn't flushed yet, a small tail
the standard says to ignore. Subagent lines in a live session stay `(output
est.)` at completion: their session's `cost-state` record also covers the
parent and every other wave, so keep the lines rather than merging them.
At a stop, `token_tally.py --session-dir $C/projects/<slug>/<S> --context`
prints the parent's context at its last call (input, cache read and cache
write), which `loop.md` "Stops and the context threshold" compares with
~150k. It reads the transcript, so it works on a workstation as on a
runner.

`--check-routing` exits 2 when an agent ran on another model than its
tier's (an `availableModels` substitution, or a wrong alias): that is gate 1
(`loop.md` "When a unit completes", step 2).

## Reference

[`claude-code-ref.md`](claude-code-ref.md) holds the rest; read a section only when it applies:

- "The pieces": for the parts and how they fit (maintenance, or a part seems missing).
- "The hooks": when a hook denies a call, or to check what a hook enforces.
- "The Agent path": when the `Workflow` tool is missing or the Owner opted into the Agent path.
- "Runners, recovery and limits": on a runner restart, a failed launch, or a limit.
- "Permissions": at setup, or on a permission prompt.
- "Gotchas": when something behaves oddly.
