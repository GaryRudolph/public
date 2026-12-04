# Claude Code adapter: reference

The parts of [`claude-code.md`](claude-code.md) an orchestrate run reads only on a branch. Same rules, moved so the parent's every-run read stays small.

Contents:

- The pieces
- The hooks
- The Agent path
- Runners, recovery and limits
- Permissions
- Gotchas

## The pieces

| Piece | Job |
|---|---|
| `<P>:plan-segment` workflow (`claude-workflows/plan-segment.js`) | Runs one dispatch unit. It checks its `args` against `plan_state.py`'s unit and refuses a stopping gate not approved for that wave. While `canaryDone` is false it runs only the first group (the canary, gate 5) when the unit has more than one and the canary is due: on a workstation, until a group of the plan has a PASS (`plan_state.py`'s `canary_passed`); on a cloud or self-hosted runner, on every session's first launch. A one-group unit runs whole with no gate 5. It then runs each group's worker and, as soon as that finishes, its reviewer, routed by the unit's tier (`SKILL.md` "Tiers and models"; a check-only fix-up runs on the `[fast]` row with a Sonnet review and `[fast]` labels). Unattended, it retries a broken group once and returns the checkpoints it passed. A worker's disclosed breach stops the run at gate 1, with no retry. A fix-up unit quotes its failed check, concern or disclosure, verbatim, into the worker's and reviewer's prompts. It returns a result object only. |
| Two plugin agents (`claude-agents/`) | `plan-worker` (`model: inherit`) and `plan-reviewer` (Opus, high, as a default; tools Read, Grep, Glob, Bash). Every call sets the tier's model and effort, the reviewer's from the review routing. A Sonnet parent's escalations (`SKILL.md` "The parent") are `Agent` calls to `plan-reviewer` on Opus high, outside any workflow run. |
| `hooks/claude-hooks.json` | A `PreToolUse` hook on `Workflow` (`orchestrate_gate.py`) and two on `Bash`, each its own entry: `reviewer_guard.py` and `worker_guard.py`. The plugin manifest loads it beside `hooks/hooks.json`. |
| `plan_state.py`, `check_wave.py`, `token_tally.py` | `SKILL.md` lists them after "Detection"; below are the Claude Code arguments. |

The tiers table, with each tier's model and effort, is in `SKILL.md`
"Tiers and models". Both paths pass model and effort on every call, and
those override an agent's own frontmatter (the Agent tool's `effort` needs
Claude Code v2.1.292+). `plan-reviewer`
exists for its tool allowlist, and its Opus-high frontmatter is only a
default.

## The hooks

**The gate hook** denies a launch unless:
1. `args.state` equals `plan_state.py` run from disk.
2. Approvals ride only in a turn a human message started or joined (a
   typed message, or an answer picked in an `AskUserQuestion` dialog), and
   `approval` is that message verbatim. An approval, a group's `answer`, a
   waiver or a mode answer that is the Kickoff prompt or holds its mode line
   is denied: a paste answers nothing.
3. `canaryDone` is true only after an earlier canary launch in this session.
4. No earlier run of this session is unfinished.
5. Any gate the last run stopped at is approved. `gate-0` and `gate-mode`
   clear only from the plan.
6. The launch is by name.
7. An unattended mode was confirmed in this session, for this harness and
   runner, and not taken back (`question.md` "Reading the answer", decision 9
   and the mode switch).
8. A raised guard carries an approval of `gate-guard`, and a raised fix-up
   cap one of `gate-1`. Raised since this session's last launch, or, in a
   session with no launch of the plan yet (a fresh session answering a
   stop), since the plan as committed before the session began: the commit
   of it with the latest committer time before the transcript's first
   timestamp (committer time, since an amend made in this session keeps the
   old author time).
9. Every group's directory and the plan's repo are on a task branch with
   `origin/HEAD` known, the branch being the group's; the plan and a
   refreshed handoff are committed and pushed, and so is every working
   directory of the last run.
10. A new `WAIVED` line (new against rule 8's baseline, counted line by
   line, so the same words waived again are new) is the Owner's message
   verbatim, typed in this session.

The numbers are `orchestrate_gate.py`'s.

It never allows a launch outright, so the session's permission rules still
apply. It fails closed: bad input, a missing or older `plan_state.py`, any
exception, or no decision within its own 20 s deadline deny with exit 2,
which blocks even when the JSON is lost, and the hooks file's own fallback
covers a `python3` that won't start. Two limits stay: Claude Code cancels a
hook at its 30 s timeout and then doesn't block, and a hooks file that isn't
loaded checks nothing. Quote the reason, then:

| The deny says | Fix |
|---|---|
| `args.state differs from plan_state.py` | Re-run `plan_state.py` after your last plan edit and pass it verbatim. |
| `task branch: … no branch checked out`, `is on X, not the group's branch`, `shared branch` | Cut or switch to the task branch (`kickoff.md` "Task branches"); the group's `branch` is the directory's. |
| `origin's default branch is unknown` | `git -C <dir> remote set-head origin --auto`. |
| `unattended mode is not confirmed` | Another session, harness or runner confirmed it, or no human turn here is the answer: ask the kickoff question again. |
| `no human turn in this session is the recorded mode answer verbatim`, after a dialog | The dialog was declined, resolved itself while the Owner was away, ended in a follow-up, or its input carried answers: ask it again. |
| `a yes to a gated proposal records gated` | Record gated, or ask again with an unattended proposal. |
| `a later short human message names gated` | Record gated (the take-back), or ask again. |
| `per-wave handoff: … not pushed`, `uncommitted changes`, `no session handoff`, `changed after the handoff` | Refresh the handoff, commit both in one bookkeeping commit, push every working directory. |
| `run <id> has not finished` | Wait for its notification. A run with no record after a crash: start a new session from the Kickoff prompt. |
| `the last run stopped at <gates>` | Approve each in the turn the Owner's answer starts, or relaunch only after they answer. |
| `approvals can ride only on a launch in the turn …`, `args.approval is not the human's last message` | Relaunch with `approved: []`, or with the Owner's message verbatim. |
| `the approval is the pasted Kickoff prompt` | Re-post the `BLOCKED` question and wait. |
| `canaryDone is true, but …` | Pass `canaryDone: false` for this session's first launch. |
| `the cost guard rose`, `the fix-up cap rose` | Approve `gate-guard` or `gate-1` with the Owner's answer, or restore the line. |
| `the WAIVED line … is not a human message of this session` | The waiver must be the Owner's message verbatim, typed in this session. |
| `hook error (…)` | A bug or a missing file; report it, don't retry blind. |

**The two Bash guards** read the hook input's `agent_type`, which a
workflow `agent()` subagent reports as `<P>:plan-…` (seen in phase 1's
dogfood, on the Mac and the web), and each acts only for its own agents:
- `reviewer_guard.py`, for `<P>:plan-reviewer`,
  denies a Bash call that writes: git write subcommands, file writers, `gh`,
  in-place edits, and redirection to a file (so a reviewer reads output
  inline).
- `worker_guard.py`, for `<P>:plan-worker`, denies the
  outward commands: `git push`, `gh pr` and `gh release` subcommands that
  write, `gh workflow run`, a goreleaser release without `--snapshot` or
  `--skip=publish` (and `goreleaser publish`, `announce`, `continue`), the
  package publishers without `--dry-run`, and a run of the repo's own
  script or make target whose name holds `publish`, `release` or `deploy`
  (`scripts/publish-formula.sh`, `./release.sh`, `make release`, `make
  deploy-prod`, `npm run release`) unless a dry-run form is present:
  `DRY_RUN=1`, `--dry-run`, or for make `-n`. Reading, grepping, linting or
  syntax-checking such a script, and a make variable's value (`make doctor
  MODE=release`), pass.

Each sets heredoc bodies and quoted strings aside first, and fails open for
every other caller, since each sees every Bash call of every session. They
are defence in depth: the prompts still forbid all of it. A deny reaches the
agent as `PreToolUse:Bash hook error: personal-plan-orchestrate reviewer: …`
(or `worker: …`).

**What nothing checks:** a worker's outward command the worker guard
doesn't name (a script whose name doesn't say publish, release or deploy;
the prompt forbids it, and the worker reports any it ran or tried under
`breaches`), the Kickoff prompt's `plan` line naming this plan's repo, and
the runner tokens against an assigned branch.

## The Agent path

When `Workflow` is missing. No hook and no script: the parent applies
`plan_state.py`'s stops, the retries, the fix-ups and the per-wave handoff
by hand, as on Grok Build Desktop. Foreground calls keep the turn open, which also
avoids the runner Stop hook.
- Per working directory, all in one message: `Agent(subagent_type:
  "<P>:plan-worker", model: <fable|opus|sonnet|haiku>, effort: <level>,
  description: <wave title>, prompt: <the contract>, run_in_background:
  false)`, with the model and effort from `SKILL.md` "Tiers and models".
  `max` doesn't exist here.
- Then each directory's reviewer the same way (`<P>:plan-reviewer`, with
  its tier's model and effort). `run_in_background: false` is required:
  without it Claude Code backgrounds the call.
- The wave title is `Wave {n} of {t} [{tier}] {group-id}`, with `Review`
  ahead of it for a reviewer (the tally labels rows from it).
- Check with `check_wave.py check --snapshot <s> --plan <plan> --group
  '<json>'`, one `--group` per group (`{"id","workdir","steps","from"}`).
- Tally with `token_tally.py --session-dir $C/projects/<slug>/<S>` and no
  `--run`: it reads the session's `subagents/` transcripts and labels rows
  from each call's `description`, so tally once per wave and append only
  that wave's new lines. This path has no workflow run ids to bound parent
  windows, so the parent writes one line per session: at every save that
  ends a turn to wait or ends the session, `--parent-window start:end
  --parent-row "orchestrator-kickoff <plan name>"` (or
  `orchestrator-resume` in a later session), replacing the line it wrote
  at its previous stop. The guard counts it from then on.
- The unattended mode rests on the parent here, as its gates do.

## Runners, recovery and limits

- **The runner's Stop hook** (`~/.claude/stop-hook-git-check.sh`) is a git
  check: it fires at a turn's end only while the tree is dirty or unpushed,
  as it is while workers run. It is not an instruction (`loop.md` "Each
  unit", step 5): reply in one line, don't commit or push. The web harness
  also blocks `sleep N; cmd` chains: don't wait in the shell. The container
  stays up while a run works.
- **A cloud session** gets its own `claude/…` branch from the default
  branch: `resume.md` "Resume", path (b), fast-forwards it to the prompt's
  branch. One the kickoff starts
  with `create_session` (`claude-code.md` "Asking the Owner", "A new session") is assigned the task
  branch itself.
- **No resume.** Claude Code reruns a failed agent, and every agent that
  started after it, even completed ones. So the parent starts a new run
  from `plan_state.py` instead: the worker prompt says to skip steps that
  already have commits, and the review covers the whole range. A run that
  dies with its session leaves no record, so the hook refuses any further
  launch in that session: start a new session from the pasted Kickoff
  prompt, which confirms the mode there when the environment matches. The
  branch holds the plan and a handoff as of the last reviewed wave, so a
  lost session or container costs at most the wave in flight.
- **A stop with unreviewed worker commits** pushes them, labeled
  `UNREVIEWED` (decision 12, `loop.md` "Questions, and saving before
  them"). The handoff commit sits on top of them in the plan's repo, so
  pushing the handoff pushes them, and hook rule 9 checks every working
  directory.
- **Usage limits.** A run pauses at a limit only in an interactive
  claude.ai session; background and Remote Control runs fail instead, and
  on the web a spend limit didn't pause the run: it completed with agents
  returning null, and the parent's next model call failed. So after a limit
  the worker commits stay unreviewed and unpushed, the pushed handoff is one
  wave behind, and nothing can save first. Start a new run once the limit
  resets, after the next human turn reconciles from git. A scheduled
  relaunch may run checkpoints and never answers a gate. The workflow's
  automatic retry fails at once too (a crash and a limit both return null),
  which costs little.
- **Idle compaction.** Claude Code compacts a conversation over 200K tokens
  left idle about 54 minutes (v2.1.299+), so a parent waiting at a gate can
  come back compacted. Let it: every wait follows a save (`loop.md`
  "Questions, and saving before them"), so the plan and the pushed handoff
  hold what the run needs. A parent that size printed the Kickoff prompt
  at its stop, so the cheaper answer is in a fresh session anyway. A parent that finds its context compacted
  re-reads the plan and the handoff and re-runs `plan_state.py` before it
  acts on an answer.

## Permissions

- Workers use the session's rules: allow `git add`, `git commit` and each
  repo's test commands, and the parent's `git push`
  (`--force-with-lease --force-if-includes` included, for a fix-up that
  rewrote messages). Leave `gh pr`, tag and deploy commands out, so a worker
  that tries one meets a prompt. Reviewers need read-only Bash.
- In `-p` or the SDK, allow `Workflow(<P>:plan-segment)`; without it the
  launch is denied with "Review dynamic workflow before running".
  Interactive sessions get "don't ask again" for a plugin workflow.
- Start the session with `--add-dir <repo>` for each working directory
  outside the current one.
- In auto mode, the prompt the script passes to `agent()` doesn't count as
  a request from the Owner (Claude Code's workflow docs); worker commits pass
  under auto mode with the allow rules above (verified on the Mac and the
  web). `worker_guard.py` denies a publish script run without its dry-run
  flag, including one behind shell keywords, `timeout`, `nice`, `xargs`,
  `sh -c` or `eval`, and denies a shell reading stdin; it is a deny list, so a worker can still reach one
  through an interpreter, a variable or a script it wrote, and the prompt and
  the auto-mode classifier remain the other layers.
- Unattended answers no permission prompt: one mid-run still waits for
  the Owner. A run works best with the allow rules above in place.

## Gotchas

- While an org-synced copy of the plugin under another name (`orch-spike`)
  is installed beside `personal`, two gate hooks run, and a copy that is
  older applies its older rules too.
- The Mac CLI wraps a bracketed paste in `<pasted_content>` tags (the web
  doesn't); the hook unwraps them before it compares anything, so a
  wrapped paste is still a paste.
- `ANTHROPIC_DEFAULT_*_MODEL` doesn't remap the workflow's models; the
  routing check catches any substitution.
- `CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL` (v2.1.296+) does: it runs every
  workflow agent on one model, whatever the workflow passes. Unset it for a
  run; if it slips through, `--check-routing` flags every row whose tier
  expects another model.
