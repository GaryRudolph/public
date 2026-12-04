# Queue: session-handoff-heron 3 — Sonnet orchestrate parent, set digest, merge-train baton

Branch: `claude/epic-einstein-rjcd35` (assigned; at `main` = ce8ff41, which holds heron 2, GaryRudolph/public#160). One PR, `[study]`, shipped with `personal-ship-pr`. Runs in this session, no subagents for the edits (prose-heavy, cross-file consistency matters more than parallelism).

## Context

Heron 2 scripted the orchestrate bookkeeping (`plan_state.py next`, `wave_end.py`), so what's left for the parent's own judgment is gate calls and re-plans, and the per-wave reviewers already run on Opus. The Owner approved a Sonnet-high parent with an escape hatch. Separately, the costliest sessions in the 2026-11 history were coordinators left open (merge train $135, milestone coordinator $111): the queue set needs a state surface that isn't a live session, and the merge train needs to stop being one long session.

## What changes (before → after)

| Thing | Before | After |
|---|---|---|
| Orchestrate parent | Opus high, always | Sonnet high by default; `parent opus` on the mode line restores Opus. Judgment calls go to an Opus high subagent |
| Mode line | `mode: … \| guard 3x min $50 \| fixups 2 \| confirmed …` | `… \| fixups 2 \| parent sonnet \| confirmed …` (`parent` read only before `confirmed`, default `sonnet`, bad value = gate 0) |
| Review log note | `PASS - <note>; passed unattended: gate 4` | may add `; escalated: <reason>` |
| Queue set state | queue lines + PR search; nothing to look at | one digest artifact per set (row per session: tier, model, branch, PR, state, cost, session); queue lines + PR search stay the fallback |
| Baton "already started" | `list_sessions` title match | digest row has a session, or a title match whose first prompt carries the dependent's `Queue: <set> <n>` line |
| Merge train | one session builds, ships, parks and restacks every car | train session plans, decides, publishes the digest, asks the up-front round, starts the first cars as sessions and ends; each car session ships its PR and starts its successor at merge (baton); the train wakes on the last car's ping for wrap-up. Without `create_session`, today's in-session flow, but it ends at long waits with a digest-based resume prompt |

## m1 - Sonnet parent with an escape hatch

### s1 - [deep] Kit prose: the parent, its escalations, the setting
- `personal-plan-orchestrate/SKILL.md`: frontmatter description ("a Sonnet parent…"); rewrite "The parent": Sonnet high (`/model sonnet`, `/effort high`) by default, `parent opus` on the mode line for Opus high. Escalation rule: on a Sonnet parent, any call past bookkeeping goes to `<P>:plan-reviewer` (read-only) on Opus high via the Agent tool, description `Escalate wave <label>: <reason>`, with the facts (`plan_state.py next` JSON, `wave_end.py` attention, the review notes, the worker's question, the plan section): **gate 0** (diagnose, propose the plan fix), **a re-plan** (draft the new waves and tags), **a step-up** (whether, and to which tier), **a second CONCERNS on a group** (`fixup` with a one-line steer passed as `--decision`, or `ask` now), **an ambiguous `needs_info`** (draft the Owner question with options and a recommendation). An escalation advises and drafts; it never answers or approves a gate, and may only make the run stop earlier. The parent logs it with `wave_end.py --escalated "<reason>"`. On a `parent opus` run the parent decides inline. Grok Build desktop: kickoff writes `parent opus` there until its phase 3, since its parent reviews inline.
- `kickoff.md`: step 2's `Chosen:` line names the parent; step 4's mode line gains `| parent <sonnet|opus>`; step 5's orchestrator row prices the parent's model; the kickoff question adds the parent (typed: `parent opus` in the answer; dialog: a 4th question `Parent`, `Sonnet high (Recommended)` / `Opus high`); the Session question recommends `New session` when this session's model isn't the parent's (planning on Opus, loop on Sonnet); "Reading the answer" records `parent` in the head (never from the words after `confirmed`).
- `loop.md`: "Resume" adds a model check (this session's model vs `parent`; wrong → the plan-execution.md wrong-model reply, switch in place); "Stops and the context threshold" line uses the parent's `/model`; new "Parent switch" beside "Mode switch" (a short message naming `parent opus|sonnet` rewrites the field, commits, pushes; a live session tells the Owner the `/model` + `/effort` lines to switch in place); "When a unit completes" step 1 lists `--escalated`; "Questions" notes that a Sonnet parent escalates before drafting those questions.
- `gates.md`: one paragraph: which gates escalate on a Sonnet parent and that the gate table itself is unchanged.
- `completion.md`: step 3's Completion summary gets a `Parent:` line: model, escalations (count and reasons, from `plan_state.py`'s `escalations`), fix-ups, spend against expected.
- `adapters/claude-code.md`: new-session start passes `model` from `parent` (`claude-sonnet-5-5` / `claude-opus-5-5`), title tier `[exec]`/`[deep]` to match, card `tldr` `Sonnet high:`/`Opus high:`; "The pieces" notes `plan-reviewer` also serves escalations; "Tokens" covers escalation lines.
- `adapters/grok-build-desktop.md`: the parent row names `parent opus` as the default there and why.

### s2 - [exec] Scripts and tests
- `scripts/plan_state.py`: `PARENT_RE` (`\|\s*parent (\w+)`) read from the mode line's head; `mode.parent` (default `sonnet`); a value other than `sonnet`/`opus` is a gate 0 error. `state` gains `escalations`: `[{wave, group, reason}]` parsed from `; escalated: <reason>` in Review log notes. `next_action` puts `parent: {model, effort}` in `action` (for the new-session start and the resume check). Docstring updated.
- `scripts/wave_end.py`: repeatable `--escalated "<reason>"`, appended as `; escalated: <reason>` to the unit's Review log line(s) (after any `passed unattended:` part), and listed in the handoff block's progress.
- `scripts/token_tally.py`: `LABEL_RE` accepts an `Escalate` prefix; such agents (top-level `subagents/agent-*.jsonl`, not under `workflows/`) price into row `escalate-wave-<label> <group-id>`; `wave_end.py` passes them through with the unit's lines (scan the top-level dir for `Escalate` labels in the parent window, not by `--run`).
- `tests/orchestrate_check.py`: the parent copies agree: SKILL.md "The parent" default equals the picker's `[exec]` row, its escalation model the `[deep]` row, and plan-execution.md's active Kickoff variant names the same default.
- Tests: `test_plan_state.py` (default, `parent opus`, bad value → error, `parent` after `confirmed` ignored, escalations parsed), `test_wave_end.py` (`--escalated` line shape), `test_token_tally.py` (Escalate label → row). Run `make -C agents test-orchestrate` while fixing.

### s3 - [deep] Standard and specs
- `plan-execution.md`: "Driver fit" (per-wave parent cost at Sonnet), "Execution recommendation" (`an Opus parent` → Sonnet parent with Opus escalations), "Expected cost" (move "orchestrate parent" from the Opus row to the Sonnet row, "escalations" on the Opus row; Orchestrator row table re-derived at Sonnet high, est., ~0.39× dollars / ~0.6× tokens of today's Opus figures; an `escalations` Cost table row with expected `—` like a fix-up), "Kickoff template" active variant (marker `--- KICKOFF: begin orchestration ---`, `Next model` per `parent`, mode line with `parent`, fill-in rules), "Cost table" rows, "Final completion" (the `Parent:` line for orchestrate).
- `specs/plan-orchestration.md`: lines 31, 246, 317 and a new decision: Sonnet parent by default, Opus escalations and `parent opus`; **after five Sonnet-parent runs, compare escalations, fix-ups and spend against expected with the Opus-parent runs and decide whether the default stays**. `specs/session-queuing.md` "What's next": mark this step done (heron 3).

## m2 - Set digest, baton check, merge-train baton

### s1 - [deep] The digest template, generalized
- `personal-merge-train/templates/digest.html`: one template for a train and a queue set. `meta/run.shape: "queue"` switches the copy (title fallback, how-to: rows are sessions in queue order, a dependent waits for its prerequisites; no stack box). Rows stay in `cars/*`; new optional fields rendered when present: `session` (URL), `cost`, `after` (prerequisite numbers). New state `working` ("in progress": session started, no PR yet). Keep the tick behavior. Check light/dark and phone width by reading, and with `artifact-emulator` only if it's available.
- `reference.md` "Digest rows": a queue-set example (`meta/run` with `shape: "queue"`, a `cars/c-<n>` row with `step` = queue number, `tier`, `model`, `branch`, `base`, `prUrl`, `state`, `session`, `cost`, `after`), who writes which field when.

### s2 - [deep] plan-execution.md: the set digest and the baton check
- "Handing work to another session": new **The set digest** paragraph. Where the Artifact tools exist, the session that starts a set publishes one digest per set from `personal-merge-train`'s `templates/digest.html` with the `db` capability, writes `meta/run` and a `pending` row per session, and adds `Digest: <url>` to each prompt's header (header template updated). Each session writes its own row at start (`working`, session id, model, branch), at PR open (`draft`, PR), at merge-ready (`ready`) and at merge (`merged`, cost from `token_tally.py` over its own session, else `—`). Where artifacts aren't available (or the header has no `Digest:`), queue lines and the PR search are the state, as today.
- "Order": the prerequisite check reads the digest's row first, the PR search stays authoritative for merged/open.
- "The baton pass": "already started" = the digest row for `<set> <n>` names a session, or `list_sessions` shows the title and that session's first prompt (`list_events` kinds `user`, oldest) carries `Queue: <set> <n>`; a same-titled session from another set doesn't count. The starter writes the dependent's row (`working`, its id) right after `create_session`.
- "Session lifetime and context": "Coordinators keep state in files" names the digest; the merge-train coordinator ends after starting cars.

### s3 - [exec] personal-ship-pr and READMEs
- `personal-ship-pr/SKILL.md`: step 1 and "After the merge" write the digest row when the prompt carries `Digest:`; "After the merge" step 2 uses the queue-line match (finding deferred from GaryRudolph/public#150); "Waiting" hand-off carries the `Digest:` line over.
- `plugins/personal/README.md` ship-pr: it stays 📌 while a dependent it started is open (the other #150 finding); orchestrate and merge-train sections per the docs map; `plugins/README.md` "Skills" rows and "A day with it", root `README.md` example, `standards/README.md` entry: update any that name the Opus parent or the train's single session (grep first).

### s4 - [deep] personal-merge-train: digest state, end at waits, baton per car
- `SKILL.md`: section 4 "Run each car" splits by harness. **With `create_session` and the Owner's yes** (asked once in the up-front round, as plan-execution.md "Pick the way" says): each car is a session at its tier, started from the train's digest; its prompt (reference.md "Car prompt", new) carries the header with `Queue: <train set> <n>[ after <m>]`, `Digest:`, the car brief (today's worker brief, now addressed to the session), the PR body train line, and a `Then start:` block for the cars that wait on it. The train starts the independent cars (up to two to five open), then ends 📌 with them as children. A stacked car starts once the car below is out of draft (baton early start) and owns its own restack (git.md "Who restacks", `restack.py`); an off-default car waiting on car k is started by car k at merge. Each car updates its own digest rows and ticks its tracking-issue item where the repo allows. The train wakes on the last car's ping (ship-pr "Child sessions") and runs section 7. **Without `create_session`**: today's in-session workers and ship loops, but at any long wait (every car merge-ready on the Owner, a question) over ~150k it saves the digest rows and ends with `Read the digest <url> and continue the train <topic>.` as the resume prompt.
- Section 6 "Merging and restacking": moves to the car sessions on the baton path; kept for the in-session path. Section 7, "Exits", "Status" and "Don't" adjusted. reference.md "Why it works this way" gets a bullet citing the $135 train.

### s5 - [exec] Verify and ship
- `make -C agents cursor-core-rule` only if `core.md` changed (not planned). `make -C agents -j4 -O validate test`; fix and rerun the touched targets, then the full run.
- `personal-ship-pr`: review guide `[study]` (contract: mode line, header `Digest:` line, digest rows; flow: merge-train lifetime), PR description carries `Queue: session-handoff-heron 3`, `/code-review` at the tier's level, CI, Copilot rounds, merge-ready.

## Critical files
- `plugins/personal/skills/personal-plan-orchestrate/{SKILL,kickoff,loop,gates,completion}.md`, `adapters/claude-code.md`, `adapters/grok-build-desktop.md`
- `…/personal-plan-orchestrate/scripts/{plan_state,wave_end,token_tally}.py`, `tests/{orchestrate_check,test_plan_state,test_wave_end,test_token_tally}.py`
- `plugins/personal/skills/personal-standards/standards/plan-execution.md`
- `plugins/personal/skills/personal-merge-train/{SKILL,reference}.md`, `templates/digest.html`
- `plugins/personal/skills/personal-ship-pr/SKILL.md`, `plugins/personal/README.md`, `plugins/README.md`, `README.md`, `specs/plan-orchestration.md`, `specs/session-queuing.md`

## Reused
`mode_of`/`GUARD_RE` pattern in `plan_state.py` for `parent`; `wave_end.py`'s `--passed` note handling for `--escalated`; `token_tally.py`'s `Review|Draft|Judge` label prefix for `Escalate`; the existing `plan-reviewer` agent for escalations (no new agent, so `orchestrate_check.py`'s agent list holds); `digest.html`'s db rows and render loop; plan-execution.md's baton, header and wrong-model recovery.

## Verification
- `make -C agents test-orchestrate` and the merge-train tests during s2/m2; then `make -C agents -j4 -O validate test` before the push (`validate` covers links and the docs map).
- Read the edited digest.html once in both shapes (train and queue) for render paths; no live publish needed.
- Grep for leftovers: `Opus parent`, `orchestrator-parent always`, `always runs at \`[deep]\``, `list_sessions.*title` in the baton text.

## Not doing
`orchestrate_gate.py` doesn't enforce that the session's model matches `parent` (the resume check is prose; a hook check can follow if runs show drift). No core.md change.
