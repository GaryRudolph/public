# Plan markers

The STOP marker and Kickoff templates a passive driver writes into a plan. Part of the plan-execution standard; [plan-execution.md](plan-execution.md) is the index and holds the rules every reader needs (review gate, STOP gate semantics, delegating).

Inside a run, [solo.md](solo.md) wins where it differs. A run has no STOP marker, Kickoff block or `mode:` line: nothing stops for a model swap, approval is the plan's, and state lives in the milestone file. These templates stay until the orchestrator rework retires the skills that write them.

Contents:

- [STOP marker template](#stop-marker-template)
- [Kickoff template](#kickoff-template)

## STOP marker template

Each STOP marker carries four things, formatted so the user can paste them straight into a new chat: a `Suggested chat title:` line ([Wave title format](plan-waves.md#wave-title-format)), the tier transition direction, the next model + thinking level for **both** Grok Build Desktop and Claude Code, and a copy-pasteable prompt that names the next group, references the plan file by its absolute path, and includes a hard scope limit so the next agent halts at the next STOP.

Template (a `[deep] -> [exec]` transition):

    --- STOP: tier change [deep] -> [exec] ---

      Suggested chat title: Wave <n> of <t> [exec] <next group>

      Next model
        Grok Build Desktop: grok-4-7[effort=high,fast=false]   (or claude-sonnet-5-5[effort=high])
        Claude Code:        /model sonnet              (/effort high)

      Prompt to paste into the next chat:
        Wave <n> of <t> [exec] <next group>
        Read <absolute path to the plan file>. Execute <next group>.
        On branch <name> (task branch): commit each finished step.
        Before you stop, update plan progress: append ` (done)` to the
        headings you finished and flip ⬜ to ✅, update the Kickoff Status line, and flip the
        matching todos. Append one line per model this chat ran to the
        plan's "## Token log", counted and priced per its counting header:
          tokens wave-<n> <group-id> (<model>): input ~X / cache read ~R / cache write ~W / output ~Y | ~$C API-equiv
        Then stop at the next STOP marker and report what you changed and
        any deviations from the plan.

    ---

For an `[exec] -> [fast]` transition, the prompt should also remind the model not to generalize:

    --- STOP: tier change [exec] -> [fast] ---

      Suggested chat title: Wave <n> of <t> [fast] <next group>

      Next model
        Grok Build Desktop: claude-haiku-5-5[effort=medium]
        Claude Code:        /model haiku               (/effort medium)

      Prompt to paste into the next chat:
        Wave <n> of <t> [fast] <next group>
        Read <absolute path to the plan file>. Execute <next group>.
        On branch <name> (task branch): commit each finished step.
        These are mechanical edits -- apply exactly what the plan
        specifies; do not refactor, rename, or generalize. Before you
        stop, update plan progress (mark the headings you finished
        ` (done)` and flip ⬜ to ✅, update the Status line, flip the matching todos). Append
        one line per model this chat ran to the plan's "## Token log",
        counted and priced per its counting header:
          tokens wave-<n> <group-id> (<model>): input ~X / cache read ~R / cache write ~W / output ~Y | ~$C API-equiv
        Then stop at the next STOP marker and report back.

    ---

For an escalation back to `[deep]` (after `[exec]` or `[fast]`):

    --- STOP: tier change [exec] -> [deep] ---

      Suggested chat title: Wave <n> of <t> [deep] <next group>

      Next model
        Grok Build Desktop: claude-opus-5-5[effort=high]
        Claude Code:        /model opus                (/effort high)

      Prompt to paste into the next chat:
        Wave <n> of <t> [deep] <next group>
        Read <absolute path to the plan file>. Design <next group> (do not
        implement). The previous wave is reviewed in its own REVIEW beat
        (see the Review beat section), so do not re-review it here.
        On branch <name> (task branch): commit each finished step.
        Before you stop, update plan progress (mark the headings you finished
        ` (done)` and flip ⬜ to ✅, update the Status line, flip the matching todos). Append
        one line per model this chat ran to the plan's "## Token log",
        counted and priced per its counting header:
          tokens wave-<n> <group-id> (<model>): input ~X / cache read ~R / cache write ~W / output ~Y | ~$C API-equiv
        Stop after the design is written and report back.

    ---

For an escalation to `[xdeep]` (from any tier), use the `[deep]` escalation body above with the `[xdeep]` model row from the [Model picker](plan-models.md#model-picker):

      Next model
        Grok Build Desktop: claude-fable-5-2[effort=xhigh]
        Claude Code:        /model fable               (/effort xhigh)

For an audit-shaped wave ([upgrade checklist](plan-tagging.md#xdeep-upgrade-checklist)), use `/model opus` (`/effort xhigh`) instead and start the prompt with the keyword `ultracode` so that turn runs under ultracode; for one that may take more than one turn, run `/effort ultracode` in that chat instead. Grok Build Desktop has no ultracode, so its audit-shaped wave stays on Fable alone. Add one line naming the [upgrade checklist](plan-tagging.md#xdeep-upgrade-checklist) condition each step met. Never name max ([Model picker](plan-models.md#model-picker)).

Rules for filling in the template:

- `<absolute path to the plan file>` is the **fully-qualified absolute path** to the plan file, resolved when the plan was identified — for example: `/Users/gary/Projects/personal/public/.scratch/plan-topic-word.md`. Never emit a bare filename or a repo-relative path — the next chat may start from a different working directory. The one exception is a plan tracked in `specs/handoffs/` on a runner: give its repo-relative path, because the branch (named on the `On branch` line) is reopened on another machine where the container's absolute path means nothing.
- The `Next model` block names Grok Build Desktop and Claude Code. When the plan runs in Codex, Antigravity CLI, Muse Code, or the `grok` CLI, replace the Grok Build Desktop row with that harness's row from the [Model picker](plan-models.md#model-picker).
- Name the next group using whatever identifiers the plan uses: if headings
  carry IDs, use those (e.g. `m2 s1-s4`); if not, use exact title text
  (e.g. `the "Wire Redis client" through "Write integration tests" steps`).
- Always include the `Suggested chat title:` line in the [Wave title format](plan-waves.md#wave-title-format). `{n}` is the **next** wave (the one this STOP launches), `{t}` the total wave count, and `{group-id}` the same identifier used to name the next group above. It is advisory — a foreground chat cannot set its own title, so emit it for the user to paste even though there is no guarantee the harness will use it.
- Always include the "Stop at the next STOP marker" hard limit so the cascade is preserved.
- `On branch <name> (task branch)` names the task branch the plan runs on. Each wave is a new chat, so a branch cut in an earlier one isn't "cut this session"; on a workstation, the Owner pasting the prompt names the branch for the work (git.md "Task branches and shared branches"), so a chat on `<name>` commits there without asking again. On a runner with an assigned branch, that branch wins even when it isn't `<name>`: the chat brings `<name>` onto it first (`git fetch origin <name>`, then `git merge --ff-only origin/<name>`, else `git merge origin/<name>`), so the plan and the earlier waves' commits come along, says in its first report that it isn't `<name>`, and puts its own branch on the remaining prompts' `On branch` lines (`<name>` stays as is). On a workstation, it proposes switching to `<name>` and waits, committing nothing until the Owner answers. With no task branch yet (a workstation on a shared branch), leave the line out; the chat that cuts one adds it to the remaining prompts with its first commit. The REVIEW prompt carries it only when the plan file is tracked (in `specs/handoffs/` on a runner), as `On branch <name> (task branch): commit the plan update before you stop.`; a plan in gitignored `.scratch/` stays uncommitted (never `git add -f`).
- Always include the **progress-update reminder** spelled out inline in the prompt body (append ` (done)` to finished headings and flip ⬜ to ✅, update the Kickoff Status line, flip the matching todos). The pasted chat usually does **not** re-load the driver skill, so this inline reminder is the only way the [Progress tracking](plan-progress.md#progress-tracking) convention reaches it — never drop it. Do not factor it out into a separate checklist block in the plan; keep it in the prompt.
- Always include the **token-line reminder** the same way, with `<n>` and `<group-id>` (the group identifier with hyphens, `m2-s1-s3`) filled in. It sends the chat to the Token log's [counting header](plan-tokens.md#token-line-format) for how to count and price the line, never to this standard, so a pasted chat reads only the plan. The [Cost table](plan-cost.md#cost-table)'s actual columns are summed from the Token log, and the prompt is the only place a pasted chat learns to write its line.
- Use `->` ASCII arrows rather than Unicode em-dash arrows so the marker is safe in terminals and grep.
- If the next group is a `[deep]` block being delegated to a parent, the prompt should say "design only, do not implement"; if it's `[exec]` or `[fast]`, the prompt should say "implement <next group>, stop at next STOP marker."

## Kickoff template

A Kickoff block tells the next agent how to **start** executing a tagged plan: which model to run on and what prompt to paste. Same shape as a STOP marker, but emitted once at the top of the plan file rather than at each tier transition. Every plan that has been processed by `personal-plan-model-tiers` or `personal-plan-orchestrate` should carry exactly one Kickoff block at the top.

Placement and idempotence:

- The skill writes the Kickoff block at the **top of the plan file**, above the first heading, inside a fenced code block so it pastes cleanly.
- The block is idempotent: if a Kickoff block already exists at the top of the file (matching the marker line `--- KICKOFF: ... ---`), the skill **replaces** it with the appropriate variant rather than appending. A plan never carries more than one Kickoff block.
- The [Cost table](plan-cost.md#cost-table) goes directly below the Kickoff block. Replacing the Kickoff keeps it, under the Cost table's own idempotence rule.
- The kickoff writes the [counting header](plan-tokens.md#token-line-format) at the top of `## Token log`, creating the section at the bottom of the plan. Replacing the Kickoff keeps it, under the header's own idempotence rule.
- Skills must not modify any other content in the plan when writing the Kickoff, apart from that Cost table and counting header. Tagging rules, STOP markers, and existing prose all stay where they are.

Ask-user rule (after writing the Kickoff):

> Continue execution in this chat, or hand off to a new chat for clean context? (default: new chat)

Where the harness has a choice dialog (Claude Code's `AskUserQuestion`), ask it there, with two options: `New session (Recommended)` and `This session`. On a Claude Code cloud runner with `create_session`, the new-session option splits in two: `Start a new session now (Recommended)`, whose description names the repo, the first wave's model and the task branch, and `Queue a card`. Treat any non-affirmative answer (silence, dismissal, a declined dialog, ambiguous reply) as **new chat**, and on such a runner as a card: nothing starts spending without a yes. On new chat, halt and hand the Kickoff prompt over as [Handing work to another session](session-handover.md#handing-work-to-another-session) says: a session started on the task branch (`source_revision` and `outcome_branch` both the task branch, so the run keeps one branch), else a card, and either way print the prompt on its own ([Printing a prompt in chat](session-handover.md#printing-a-prompt-in-chat)). On current chat, continue per the skill's procedure; nothing needs copying.

`personal-plan-orchestrate` folds this question into its **kickoff question**, asked once per plan run after the Kickoff, the Cost table and the counting header are written and saved. That one question proposes a mode (`Proposed mode: gated.` or `unattended.`), names the waves, the expected total, the gates the plan crosses and, on a workstation, the task branch it will cut. A workstation's answer is also the yes to cut the branch. Where the harness has a choice dialog, the question becomes one dialog with a mode question, a session question (this session or a new one) and a parent question (Sonnet high or Opus high); typed, new chat stays a workstation's default (`here` in the answer keeps this chat), and a runner goes on in the same session. The question's answer is read as [STOP gate semantics](plan-execution.md#stop-gate-semantics-fail-closed) describes.

Two variants. The **passive** variant (used by `personal-plan-model-tiers`) picks the model from the first tagged group's tier; the **active** variant (used by `personal-plan-orchestrate`) names the parent's model: the `[exec]` Sonnet row by default, the `[deep]` Opus row under `parent opus`.

Passive variant — `[exec]` first wave (the most common shape):

    --- KICKOFF: begin execution at [exec] ---

      Status: 0/N groups done | last review: — | current: <first group> [exec] | updated YYYY-MM-DD

      review: every-wave

      Suggested chat title: Wave 1 of N [exec] <first group>

      Next model
        Grok Build Desktop: grok-4-7[effort=high,fast=false]   (or claude-sonnet-5-5[effort=high])
        Claude Code:        /model sonnet              (/effort high)

      Prompt to paste into the next chat:
        Read <absolute path to the plan file>. Begin execution at the top
        of the plan.
        On branch <name> (task branch): commit each finished step.
        Before you stop, update plan progress: append ` (done)` to the
        headings you finished and flip ⬜ to ✅, update the Kickoff Status line, and flip the
        matching todos. Append one line per model this chat ran to the
        plan's "## Token log", counted and priced per its counting header:
          tokens wave-1 <group-id> (<model>): input ~X / cache read ~R / cache write ~W / output ~Y | ~$C API-equiv
        Then stop at the next STOP marker and report what you changed and
        any deviations from the plan.

    ---

Passive variant — `[fast]` first wave (prompt body adds the "no refactor" reminder):

    --- KICKOFF: begin execution at [fast] ---

      Status: 0/N groups done | last review: — | current: <first group> [fast] | updated YYYY-MM-DD

      review: every-wave

      Suggested chat title: Wave 1 of N [fast] <first group>

      Next model
        Grok Build Desktop: claude-haiku-5-5[effort=medium]
        Claude Code:        /model haiku               (/effort medium)

      Prompt to paste into the next chat:
        Read <absolute path to the plan file>. Begin execution at the top
        of the plan.
        On branch <name> (task branch): commit each finished step.
        These are mechanical edits -- apply exactly what the
        plan specifies; do not refactor, rename, or generalize. Before you
        stop, update plan progress (mark the headings you finished
        ` (done)` and flip ⬜ to ✅, update the Status line, flip the matching todos). Append
        one line per model this chat ran to the plan's "## Token log",
        counted and priced per its counting header:
          tokens wave-1 <group-id> (<model>): input ~X / cache read ~R / cache write ~W / output ~Y | ~$C API-equiv
        Then stop at the next STOP marker and report back.

    ---

For a `[deep]` or `[xdeep]` first wave, use the same body as the `[exec]` example with that tier's model row from the [Model picker](plan-models.md#model-picker) above. An `[xdeep]` first wave also takes the additions from the [STOP marker](#stop-marker-template) `[xdeep]` note: the `ultracode` opt-in for an audit-shaped wave and the checklist line.

Active variant — orchestrate (a Sonnet parent by default), as written once the kickoff question is answered:

    --- KICKOFF: begin orchestration ---

      Status: 0/N groups done | last review: — | current: <first group> [<tier>] | updated YYYY-MM-DD

      mode: <gated|unattended> | proposed <gated|unattended> (harness=<h> runner=<r>; <short note>) | guard 3x min $50 | fixups 2 | parent sonnet | confirmed YYYY-MM-DD session <id>: <the answer>

      review: every-wave (log-only)

      Next model
        Grok Build Desktop: claude-opus-5-5[effort=high]   (parent opus there until its phase 3)
        Claude Code:        /model sonnet              (/effort high)

      Prompt to paste into the next chat:
        In <owner>/<repo>, read specs/handoffs/plan-<topic>-<word>.md. The plan is already tagged.
        On branch <name> (task branch): subagents commit each finished step.
        Run in <unattended|gated> mode.
        Run the personal-plan-orchestrate skill and resume at its resume.md:
        dispatch subagents per its procedure and pause only where the
        recorded mode stops. Do not execute plan work inline. The mode line
        above is the kickoff answer. If the Status line shows BLOCKED,
        re-post that question and wait; otherwise record the mode, print the
        kickoff summary and begin dispatching.

    ---

Rules for filling in the template:

- `<absolute path to the plan file>` is the **fully-qualified absolute path** to the plan file, resolved when the plan was identified — for example: `/Users/gary/Projects/personal/public/.scratch/plan-topic-word.md`. Never emit a bare filename or a repo-relative path — the next chat may start from a different working directory. The one exception is a plan tracked in `specs/handoffs/` on a runner: give its repo-relative path, because the branch (named on the `On branch` line) is reopened on another machine where the container's absolute path means nothing.
- For the passive variant, the `<tier>` is the **execution tier of the first wave** after the no-thrash folding pass (see [No-thrash rule](plan-waves.md#no-thrash-rule)). This is normally the tag on the first executable heading, walking top-down — higher-level grouping headings (milestones, phases) are untagged and ignored, per [Tag placement](plan-tagging.md#tag-placement). The one exception: when a short leading `[fast]` run (< 3 steps) is folded into the following `[exec]` wave, the first wave executes at `[exec]`, so the Kickoff shows `[exec]` even though those headings keep their honest `[fast]` tags.
- The `On branch <name> (task branch)` line follows the [STOP marker](#stop-marker-template) rule: the task branch when there is one, left out until a task branch exists. In the active variant the line is always present, since orchestrate runs only on a task branch: it names the plan repo's branch, and when a working repo's branch differs it lists each (`On branches public feature/auth-otter, api feature/auth-otter-quill (task branches): subagents commit each finished step.`). The parent passes the branch to every dispatch as the git instruction.
- For the active variant, the model is the parent's, whatever the first wave's tier: `/model sonnet` at `/effort high` under `parent sonnet` (the default), `/model opus` at `/effort high` under `parent opus`; on Grok Build Desktop the kickoff writes `parent opus`, so `claude-opus-5-5[effort=high]`, since its parent reviews inline until its phase 3. A Sonnet parent hands gate 0, re-plans, step-ups, a second CONCERNS on a group and an unclear `needs_info` to an Opus high subagent and logs each as `; escalated: <reason>` on the [Review log](plan-waves.md#review-log) line (the skill's "The parent"). Older plans whose marker reads `begin orchestration at [deep]` keep it: only the `--- KICKOFF:` prefix is read.
- The active variant's **`mode:` line** sits right under `Status:`. Before the kickoff answer it reads `mode: pending | proposed <mode> (harness=<h> runner=<r>; <short note>) | guard 3x min $50 | fixups 2 | parent sonnet`, with Status `BLOCKED at gate mode`; `harness` is `claude-code`, `cursor`, `codex`, `grok`, `gemini` or `muse`, and `runner` is `cloud`, `self-hosted`, `ci` or `none` (a workstation). The answer replaces `pending` with the mode and appends ` | confirmed <date> session <id>: <the answer, whitespace collapsed>`; the Owner's words come last, so they never set `guard` or `fixups`. `guard` is the cost guard's multiple of the Cost table's Total and its dollar floor; `fixups` is the automatic fix-up cap per group; `parent` is `sonnet` or `opus` (absent reads as `sonnet`; any other value is gate 0), set by the kickoff answer or a short message mid-run, never by the words after `confirmed`.
- The active variant's prompt has the **plan line** first, in place of the absolute path above: `In <owner>/<repo>, read <repo-relative path>.`, the repo as `<owner>/<repo>` from its origin URL (its folder name when it has no remote). A plan in no git repo (decision 11) uses `Read <absolute path>.`, which works only on that machine. The **mode line**, `Run in unattended mode.` or `Run in gated mode.` on its own line, is written with the kickoff answer and never before it: until then the prompt has no mode line, so a prompt copied early confirms nothing. Only a mode switch rewrites it afterward, and a cloud session that keeps its own branch rewrites the `On branch` line. The **last sentence** (re-post a `BLOCKED` question, otherwise record the mode and begin) is what makes pasting the prompt continue the run.
- Use `->` ASCII arrows rather than Unicode em-dash arrows so the marker is safe in terminals and grep.
- Fill in the `Status:` line with the total group count (`N`), the first group's identifier, and today's date. Update it as execution progresses (see [Progress tracking](plan-progress.md#progress-tracking) below).
- For the passive variants, include the `Suggested chat title:` line in the [Wave title format](plan-waves.md#wave-title-format) for the first wave (`Wave 1 of N [<tier>] <first group>`). It is advisory — a foreground chat cannot set its own title, so emit it for the user to paste even though the harness may ignore it. The active orchestrate variant has no such line: its per-wave titles are its dispatches' descriptions.
- For the passive variants, always keep the **progress-update reminder** spelled out inline in the prompt body (append ` (done)` to finished headings and flip ⬜ to ✅, update the Status line, flip the matching todos). A fresh chat that pastes this prompt usually does **not** re-load the driver skill, so this line is the only way the [Progress tracking](plan-progress.md#progress-tracking) convention reaches the worker — it is the single most common reason a wave finishes without being marked done, so never drop it. Keep the token-line reminder too, filled in per the [STOP fill-in rules](#stop-marker-template). (The active orchestrate variant re-loads the skill, so its parent applies the updates per the skill procedure instead; see [Who updates progress, and how](plan-progress.md#who-updates-progress-and-how).)
- For both variants, write the Token log's [counting header](plan-tokens.md#token-line-format) for the harness the Cost table names. The passive prompts send every pasted chat to it, and the orchestrate parent on Grok Build Desktop quotes it into each dispatch prompt (Claude Code's workflow path needs no quote: the parent writes the token lines).
