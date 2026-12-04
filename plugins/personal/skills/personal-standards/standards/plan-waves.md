# Plan waves

How tagged steps become waves: the no-thrash rule, the consolidation step, wave annotations and titles, and the review beat and log between waves. Part of the plan-execution standard; [plan-execution.md](plan-execution.md) is the index and holds the rules every reader needs (review gate, STOP gate semantics, delegating).

Contents:

- [No-thrash rule](#no-thrash-rule)
- [Consolidation step](#consolidation-step)
- [Wave annotation format](#wave-annotation-format)
- [Wave title format](#wave-title-format)
- [Review beat](#review-beat)
- [Review log](#review-log)

## No-thrash rule

The no-thrash rule runs at the **execution-grouping layer**, not the tagging layer. Tagging (owned by `personal-plan-tag-tiers`) records the honest complexity of each step and is **never** rewritten for thrash reasons — a `[fast]` step stays `[fast]` in the plan so the true shape of the work stays visible. The no-thrash rule only decides how the tagged steps are grouped into **execution waves** and which model tier each wave runs on. The driver skills (`personal-plan-model-tiers`, `personal-plan-orchestrate`) apply it; the tagging skill does not.

Walk the tagged steps in order and collect consecutive same-tier steps into candidate waves. (A "wave" is the same unit the Status line and todo list call a *group*; the terms are interchangeable. "Wave" is used here to stress that a wave's execution tier can differ from a folded step's tag.) Then decide wave boundaries:

1. Always split (insert a STOP / dispatch boundary) at any boundary involving `[xdeep]`. `[xdeep]` work stays in its own waves, so its premium is spent only on the steps that earned the tag.
2. Always split at any `[deep]` ↔ `[exec]` boundary.
3. Always split at any `[deep]` ↔ `[fast]` boundary.
4. **Conditionally** split at an `[exec]` ↔ `[fast]` boundary:
   - If the `[fast]` block has **≥ 3 contiguous fast steps**, keep it as its own wave and split.
   - Otherwise, **fold those fast steps into the adjacent `[exec]` wave** (no split): they execute on the `[exec]` model so you don't spend more time swapping models than working — but their `[fast]` tags stay in the plan untouched. Folding is an execution-grouping decision, never a re-tag.
5. After folding, re-merge adjacent waves of the same **execution tier** before placing STOPs / dispatch boundaries.

**Execution tier vs. tag.** A wave's *execution tier* is the model it runs on; a step's *tag* is its honest complexity. They usually match. They differ only when a short `[fast]` run is folded into a neighboring `[exec]` wave: those steps keep their `[fast]` tags but execute at `[exec]`. The Kickoff "first wave tier", STOP markers, and subagent dispatches all key off the **execution tier** — never off a tag that has been folded.

## Consolidation step

Workers that each see one step's excerpt write adjacent code without seeing each other's, so a plan of several waves accretes duplicated helpers, one-use wrappers and near-identical readers that no single worker was positioned to merge. The one step in the process whose job is to make the code smaller is a **consolidation step**, appended by the driver at grouping, after the no-thrash pass and before any marker is written, when at least one of these holds:

- two or more waves change source code (not only tests, docs or config);
- the [Shape](plan-tagging.md#shape) section's Creates lists three or more source files (tests and docs excluded);
- a wave runs in more than one working directory of the same repo (worktrees), so its groups wrote the same codebase blind to each other.

It is skipped when the plan is docs-only, when every code change sits in one wave (that worker already saw the whole change), or when every code step touches disjoint files. The driver says in chat which criterion fired, or why it skipped the step, and the Owner may add or remove it before the kickoff question (orchestrate) or before the first wave runs (the passive driver).

The step is the last step of the last milestone, numbered after its last `s{K}`, tagged `[deep]`, and always in **its own wave** with its own `--- WAVE N [deep] ---` marker, never merged into the previous wave even when that wave is `[deep]`: one worker reads the whole diff. Its text, verbatim apart from the placeholders:

    #### s{K+1} - [deep] Consolidate the plan's code

    Read `git diff <plan start>..HEAD` (the `<from>` of the first Review log line; before any wave, the task branch's first commit) as one change. Merge duplicated helpers, inline one-use wrappers and thin indirections, delete dead code, and tighten names, across every file the plan touched. No behaviour change: the repo's tests are the check, and a test that fails after a merge means the merge was wrong, not the test. Prefer fewer files and fewer public functions; a helper that exists only to keep a function under a length rule is inlined. Commit under this step's ID, one commit per cohesive merge where that reads better than one. Added because: <the criterion that fired>.

Its [Cost table](plan-cost.md#cost-table) row is a medium `[deep]` step plus its review. It is gated like any wave (gate 2 or 3 when it follows an `[exec]` or `[fast]` wave), and its review reads the whole range, so it also serves as the plan's whole-diff review at the end.

## Wave annotation format

After the no-thrash grouping pass, each driver skill writes a **wave marker** into the plan file immediately before the first executable heading of each wave. Wave markers are written by `personal-plan-model-tiers` and `personal-plan-orchestrate`; `personal-plan-tag-tiers` does not write them.

Format (1-based wave counter, execution tier in brackets):

    --- WAVE N [execution-tier] ---

Example after grouping a plan with a folded `[fast]` run and a later `[deep]` wave:

    --- WAVE 1 [exec] ---
    #### s1 - [fast] Rename helper method
    #### s2 - [exec] Wire search results to view model

    --- STOP: tier change [exec] -> [deep] ---
      …
    ---

    --- WAVE 2 [deep] ---
    #### s3 - [deep] Decide cache invalidation strategy

No closing marker is needed — the next `--- WAVE …` marker, `--- STOP: …` marker, or end-of-file delimits the wave.

**The ≤ constraint.** For every executable step inside a wave, the step's tag must be **equal to or lesser than** the wave's execution tier. Tier ordering (most to least capable): `[xdeep]` > `[deep]` > `[exec]` > `[fast]`.

| Wave execution tier | Permitted step tags |
|---|---|
| `[xdeep]` | `[xdeep]` only (rule 1 never folds into or out of it) |
| `[deep]` | `[deep]`, `[exec]`, `[fast]` |
| `[exec]` | `[exec]`, `[fast]` |
| `[fast]` | `[fast]` |

The folded-step case (`[fast]` steps inside an `[exec]` wave) always satisfies the constraint. If a step's tag is *greater* than the wave tier — for example, a `[deep]` step inside an `[exec]` wave — that is a tagging error. The driver must **flag the violation and refuse to write wave markers** until the tagging is corrected. The user must either re-tag the step downward or widen the wave to `[deep]` by re-running the no-thrash pass. A lower-tagged step inside an `[xdeep]` wave is also an error, since rule 1 always splits there: re-run the no-thrash pass.

**Idempotence.** If wave markers are already present in the plan (re-entry into a partially-executed plan), the driver skips the wave-marker-writing pass but still validates the ≤ constraint for any unmarked waves. Do not add duplicate markers.

**Fix-up waves.** A wave added to resolve a `CONCERNS` review of wave N is numbered `N-fix` (`--- WAVE 1-fix [exec] ---`). If that fix-up draws another `CONCERNS` (or a failed check) in a row, the next is `N-fix2`, then `N-fix3` (never `N-fix1`). The label goes wherever a wave number appears: its marker, [wave title](#wave-title-format), [Cost table](plan-cost.md#cost-table) row and [token lines](plan-tokens.md#token-line-format). A retry of a wave is not a new wave and keeps its number.

**Regex to find wave markers:** `^--- WAVE \d+(-fix([2-9]|[1-9]\d+)?)? \[(xdeep|deep|exec|fast)\] ---$`

## Wave title format

Both drivers label each wave with the same human-scannable title so a wave is identifiable wherever it surfaces:

    Wave {n} of {t} [{tier}] {group-id}

For example, `Wave 2 of 3 [exec] repo-A m2 s1-s3`. Fill it in as:

- `{n}` — the 1-based wave number the title refers to, `N-fix`, `N-fix2`, ... for a [fix-up wave](#wave-annotation-format) (the wave a STOP marker is launching is the *next* wave; a Kickoff always refers to wave 1).
- `{t}` — the total wave count after the no-thrash folding pass (the same `N` as the Kickoff `Status:` line).
- `{tier}` — that wave's execution tier (`[xdeep]` / `[deep]` / `[exec]` / `[fast]`).
- `{group-id}` — the group identifier: heading IDs when the plan has them (e.g. `m2 s1-s3`), otherwise exact title text. For a parallel orchestrate wave, prefix each subagent's title with its working directory (repo or worktree name), e.g. `repo-B m2 s4-s6`.

Where the title surfaces:

- `personal-plan-orchestrate` passes it as the subagent's `description` (Grok Build Desktop `Task`, Claude Code's `Agent` path) or label (Claude Code's workflow), so it becomes the subagent's name in the agents list; on Claude Code `token_tally.py` reads it back to label the token lines. It is fixed at spawn — Grok Build Desktop exposes no supported way to update it later.
- `personal-plan-model-tiers` emits it as a `Suggested chat title:` line in every STOP marker and the Kickoff block, so the user can paste it as the new chat's name. There is no API for a foreground chat to set its own title, so this is **advisory** — emit it even though there is no guarantee the harness will use it.

## Review beat

A **review beat** is a dedicated, read-only pass over the work a wave just produced, run **after every wave** before the next one starts. It exists so cheaper-tier output, and even `[deep]` output, is checked against the spec by a model at or above the author's tier before the plan builds further on it. Reviewing `[exec]` or `[deep]` work is `[deep]` work (catching architectural drift, broken contracts, security smells, duplication across the plan's earlier commits), so the beat pins Opus at high for those waves. A `[fast]` wave's beat runs Sonnet at high (`--- REVIEW: wave-N [exec] ---`): the wave is mechanical and specified line by line, and an Opus review would cost several times the wave. A wave that ran at `[xdeep]` gets an `[xdeep]` review (`--- REVIEW: wave-N [xdeep] ---`, Opus 5.5 at xhigh effort without ultracode; see the note after the template): a reviewer below the author's tier caps the review at its own level. The routing is the [Model picker](plan-models.md#model-picker)'s review bullet.

Whatever its tier, a review asks the code-shape questions as well as the spec ones: could an engineer who didn't write it understand it in one reading; does it duplicate something already in the repo or in this plan's earlier commits (name the pair); could it be fewer files or fewer public functions with no loss; does any helper exist only to satisfy a length rule (extraction that threads intermediate state through new parameters is a finding, not a fix). About 50 lines a function is a smell test, not a gate (code-style.md). A `consolidate` finding that names the files to merge is a legitimate `CONCERNS`, and a new file that the plan's [Shape](plan-tagging.md#shape) section lacks and the worker didn't explain is one too.

Cadence is recorded in the Kickoff block as a `review:` line. The default is `review: every-wave` — a beat follows every wave, including same-tier `[exec] -> [exec]` boundaries. (Contrast `personal-plan-orchestrate`, whose review is a read-only subagent per working directory after each wave, at the author's tier (on Grok Build Desktop, until its phase 3, the parent reviews inline), with the parent writing the same verdict to the [Review log](#review-log). It participates **log-only** and adds no human review gate beyond the gates of its recorded mode; see [Who updates progress, and how](plan-progress.md#who-updates-progress-and-how).)

A review beat is **read-only and fail-closed**:

- It **reports**, it does not fix. A concern becomes a follow-up wave (or folds into the next wave's prompt) so the reviewing model and the fixing model stay separate and intentional.
- It does **not** start the next wave.
- It records a verdict line to the [Review log](#review-log).
- On `CONCERNS`, it blocks: set the Kickoff `Status:` line to `BLOCKED at gate review-wave-N`, re-post the concern, and end the turn. This is a fail-closed gate per [STOP gate semantics](plan-execution.md#stop-gate-semantics-fail-closed) — the next wave does not start until a human resolves it.

In the passive flow, the beat is emitted as a marker immediately **after** the just-finished wave's last heading and **before** the next `--- WAVE …` / `--- STOP …` marker. It is cheap to run despite pinning Opus — see the cost note under [Model picker](plan-models.md#model-picker).

Template:

    --- REVIEW: wave-N [deep] ---

      Suggested chat title: Review wave <n> of <t> [deep] <just-finished group>

      Next model
        Grok Build Desktop: claude-opus-5-5[effort=high]
        Claude Code:        /model opus                (/effort high)

      Prompt to paste into the next chat:
        Review wave <n> of <t> [deep] <just-finished group>
        Read <absolute path to the plan file>. Review the work completed in
        wave <n> (<group-id>) against its spec: read `git diff <from>` and
        `git status`, where <from> is the commit after `..` on the last
        Review log line (for the first review, `git merge-base HEAD
        origin/<default branch>`), and check it against the plan steps and
        any acceptance criteria. This is READ-ONLY -- do not fix anything
        yourself and do not start the next wave. Append one line to the
        "## Review log" section of the plan file (create the section if
        absent), with <to> from `git rev-parse --short HEAD`:
          review wave-<n> (<group-id>) <from>..<to>: PASS|CONCERNS - <one-line note> - <YYYY-MM-DD>
        Append one line per model this chat ran to "## Token log",
        counted and priced per its counting header:
          tokens review-wave-<n> <group-id> (<model>): input ~X / cache read ~R / cache write ~W / output ~Y | ~$C API-equiv
        If the verdict is CONCERNS, also set the Kickoff Status line to
        `BLOCKED at gate review-wave-<n>`, re-post the concern, and stop.
        On PASS, update the Status line `last review:` field and report back.
        On branch <name> (task branch): commit the plan update before you
        stop.

    ---

Keep that last line only when the plan file is tracked (the [STOP fill-in rules](plan-markers.md#stop-marker-template)); a plan in `.scratch/` isn't committed. The token-line reminder follows the same fill-in rule as in the STOP prompts.

The last wave's review also does the plan's [final completion](plan-progress.md#final-completion-all-groups-done), since no chat runs after it. Its prompt adds, after the `On PASS` line:

        On PASS, this was the last wave, so also finish the plan: replace
        the Kickoff marker line with `--- KICKOFF: plan complete ---` and
        its Status line with `N/N groups done | completed <YYYY-MM-DD>`,
        add the `actual tokens` and `actual $` columns to the Cost table
        from "## Token log" (your own lines included), and append the
        Completion summary, per plan-progress.md "Final completion".

On a plan that runs `review:` off, the last wave's own prompt carries the same instructions instead. When the last wave's review returns `CONCERNS`, its fix-up wave's review becomes the last review and carries them; when the Owner waives the concern instead, the chat that records the waiver runs final completion.

For a wave that ran at `[xdeep]`, change `[deep]` to `[xdeep]` in the marker, the chat title, and the prompt's first line, and use these rows:

      Next model
        Grok Build Desktop: claude-opus-5-5[effort=xhigh]
        Claude Code:        /model opus                (/effort xhigh)

Leave ultracode off for the review, in Claude Code too: a review is one read-only verdict, and fan-out would multiply its tokens. The reviewer is Opus 5.5 at xhigh after every `[xdeep]` wave, a different model from the Fable that wrote it.

For a wave that ran at `[fast]`, the marker is `--- REVIEW: wave-N [exec] ---`, the chat title and the prompt's first line say `[exec]`, and the rows are:

      Next model
        Grok Build Desktop: claude-sonnet-5-5[effort=high]
        Claude Code:        /model sonnet              (/effort high)

## Review log

The **Review log** is a durable `## Review log` section at the bottom of the plan file (parallel to the [`## Token log`](plan-tokens.md#token-line-format) the drivers maintain). It persists review verdicts across separate chats so a fresh session — or the final wave — can see the full review history. Both drivers write to it: the passive driver from each review beat, `personal-plan-orchestrate` from its parent after each wave.

One line per reviewed wave:

    review wave-<n> (<group-id>) <from>..<to>: PASS|CONCERNS - <one-line note> - <YYYY-MM-DD>

For example:

    review wave-1 (m1-s1-s5) 3f2a9c1..8d0e4b7: PASS - standards wording is internally consistent - 2026-06-07
    review wave-2 (m2-s1-s2) 8d0e4b7..c41f0a2: CONCERNS - s2 skips the orchestrate log-only note - 2026-06-07

- `<from>..<to>` is the commit range the review read (`git diff <from>` also covers uncommitted work). The next review starts from this line's `<to>`. On a shared branch, where waves stay uncommitted, both ends are the same commit.

- `<n>` is the wave's label: `2`, or `2-fix`, `2-fix2` for a [fix-up wave](#wave-annotation-format).
- `PASS` verdicts let the next wave proceed; `CONCERNS` is fail-closed (see [Review beat](#review-beat) above). Under orchestrate, the first `CONCERNS` of a group gets its `N-fix` wave with no gate in either mode, unless it records a worker's disclosed breach (below).
- **A failed check.** Orchestrate checks each group's commits with `check_wave.py` (commit shape, step coverage, scope). A failed check is logged as that group's line with verdict `CONCERNS` and a note that starts `check_wave.py:`, quotes the failing output on one line, and ends `; review PASS` or `; review CONCERNS: <the review's note>`:

      review wave-2 (repo-b m1 s4) 846932b..518e99f: CONCERNS - check_wave.py: repo-b: m1.s4 has no commit; review PASS - 2026-10-06

  The line keeps the grammar above, so the failure makes the group's fix-up like any other `CONCERNS`. A scope breach (an edit in a directory with no group, or a `from` that is no longer an ancestor) gets no such line: it stops at gate 1, since no fix-up can repair it.
- **A worker's disclosed breach.** A rule of its prompt a worker reports breaking or trying to break (an outward command, an edit outside its directory, a push), blocked or ran, is logged as that group's line with verdict `CONCERNS` and a note that starts `worker disclosed: <its words>` and ends with the review's verdict. It stops at gate 1 in both modes, and its fix-up is gate 1 too, never an automatic one.
- **Streaks.** The k-th `CONCERNS` line in a row for a group, a failed check included, makes its next unit the fix-up `N-fix` (k = 1), `N-fix2`, `N-fix3`. A `PASS` or `WAIVED` line ends the streak.
- **A waiver.** At a gate 1 that a streak raised, the Owner may accept the concern instead of approving the next fix-up. The parent logs it as `review wave-<n> (<group-id>) <from>..<to>: WAIVED - <the Owner's answer, whitespace collapsed> - <YYYY-MM-DD>`, which ends the streak as a `PASS` does. The words are the Owner's message verbatim; a pasted Kickoff prompt never waives.
- **An escalation.** A Sonnet orchestrate parent hands its judgment calls (gate 0, a re-plan, a step-up, a second `CONCERNS` on a group, an unclear `needs_info`) to an Opus subagent, and the unit's line ends its note with `; escalated: <reason>` for each, after any `; passed unattended: …`. It changes no verdict; the Completion summary counts them.
- The verdict also surfaces in the Kickoff `Status:` line `last review:` field (see [Updating the Status line](plan-progress.md#updating-the-status-line)) so re-entry sees the latest result without scanning the log.
