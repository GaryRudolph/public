# PRs, reviews and merges

What the root does once a PR exists: who does what, and in which order,
under [solo.md](../personal-standards/standards/solo.md#prs-and-merges)'s
rules. Stacks also follow
[git.md](../personal-standards/standards/git.md#stacked-prs).

Contents: [Review layers](#review-layers) · [When a driver reports](#when-a-driver-reports) ·
[Merging](#merging) · [Stacks](#stacks) · [Conflicts](#conflicts) ·
[Flakes](#flakes) · [The closing PR](#the-closing-pr)

## Review layers

No author judges their own work, and no change pays for the same review
twice. In a run:

| Layer | Who runs it | At what level |
| --- | --- | --- |
| Verify | Whoever built the unit: a worker before it returns, the root for work it did itself | The repo's checks and the unit's acceptance criteria. No review skill |
| PR review | The PR's driver, in [`personal-ship-it`](../personal-ship-it/SKILL.md) steps 2 and 4 | `/code-review` at the level [review-agent.md](../personal-standards/standards/review-agent.md#agent-reviews-on-a-pr) "Review levels" gives the PR's tier and risk tags, `/security-review` for `[security]`, and any review a ruleset requests |
| Main review | The root, once per check-in ([`checkin.md`](checkin.md)) | [`personal-codebase-review`](../personal-codebase-review/SKILL.md) incremental, at the level the same table gives for `main` |

- **Skipped when.** Verify never is. The PR review is skipped only for a
  `[skim]` or `[skip]` PR with no risk tag, and where it runs, a root merge
  rests on it. [`checkin.md`](checkin.md) "The main review" says when the
  main review is skipped.
- **The reviewers are the harness's own.** This skill ships no reviewer.
  The PR review reads each diff once, and a per-unit reviewer in front of it
  would pay for the same reading twice.
- **The root reviews no lines.** It reads reports and diff stats, and spends
  its judgment on decisions.
- **A `[study]` PR, or one with an `[xdeep]` step, finishes its PR review
  before anything stacks on it.** The root reads "finished" as the driver's
  merge-ready report. Any other PR takes a stack once it is built
  ([Stacks](#stacks)).

## When a driver reports

A report is a claim. Check it on GitHub before it reaches the file: the PR's
state, its head commit, its checks.

| Report | The root |
| --- | --- |
| `merge-ready` | Records it ([`file.md`](file.md)), sorts the decisions and follow-ups it lists ([`rubric.md`](rubric.md)), then goes to [Merging](#merging) |
| `built` | Checks the PR on GitHub: its draft is open and its checks are green on the reported head. Then cuts the next PR's branch from that head and starts its driver ([`waves.md`](waves.md) "Starting a child"). The row stays `draft`; the stacked row's `Base` names the branch |
| `started` (a project only) | Records the row's `Branch` |
| `blocked` | Answers the question or parks the step ([`rubric.md`](rubric.md) "A blocked child") |
| `merged` | For the Owner's merge: records `merged`, restacks what sat on it ([Stacks](#stacks) items 4 and 10), and starts what waited on the merge. For its own merge that is already done. Either way it archives the driver ([`waiting.md`](waiting.md)) |

## Merging

    python3 -I $K/merge_gate.py --repo <owner>/<repo> --pr <number>           check
    python3 -I $K/merge_gate.py --repo <owner>/<repo> --pr <number> --merge   check again, then merge

`$K` is the absolute path of this skill's `scripts/` folder, written out.
Write the merge in exactly that form. Where the plugin's merge-allow hook is
installed, only this exact spelling skips the permission prompt; any other
spelling (extra flags, shell syntax, a relative path, `python3` without
`-I`) prompts. Elsewhere every spelling prompts unless the Owner allowlists
it. The check-only form is the same command without `--merge`.

It prints one JSON object: `clears`, the `head_sha` it looked at, and one
`refusals` entry per reason, each with a `class`. Exit 0 clears, exit 1
refuses, and exit 2 means it couldn't check, which refuses too. The gate
reads GitHub, the diff and the base branch itself, and the root passes it
only the PR, so nothing the root believes or was told can clear one. The
script holds the conditions and [`scripts.md`](scripts.md) lists each
reason. The root may raise a PR's tier, never lower it below the risk floor.

| The gate | The root |
| --- | --- |
| Clears | May merge, and still says no when the driver's report lacks the review tally the PR's tier calls for or a passing `## Done when` result where the plan has a line, when the PR's own code changed beyond resolving a conflict and wasn't reviewed since, when the repo's own rules reserve merges, or when [review.md](../personal-standards/standards/review.md#blast-radius) "Blast radius"'s reversibility test says the PR isn't reversible. Otherwise `python3 -I $K/merge_gate.py --repo <owner>/<repo> --pr <number> --merge`, in exactly that form (above), which checks again and squash-merges that head. Record `merged by root`, with the merge commit and the `carved_out` paths copied from the gate's output ([`file.md`](file.md) "After each event"), restack what sat on it ([Stacks](#stacks) items 4 and 10), and start what waited on the merge |
| Refuses, class `not-ready` (a draft, CI, a pending review, an unanswered thread, a conflict) | The PR isn't merge-ready after all. Send it back to its driver. No queue item |
| Refuses, class `owner` (the risk floor, `[study]`, `[skip]` with carved-out prose, a risk tag, another author, changes requested, no deploy declaration) | The PR waits for the Owner: a `merge` item in the queue, in merge order. Stack what depends on it and go on |
| Refuses, class `one-way` (the merge deploys past dev, or the diff runs a migration) | Stop the line: a `one-way` item, and every step that needs the merge itself is `parked` |
| Exit 2 | Try again at the next wake. A second failure is class `owner`, with the error quoted in the item |

- **A stacked PR always gets `base`** until its base merges and it has
  restacked. Run the gate on it anyway when its driver reports, and read
  the other reasons: an `owner` or `one-way` one is queued now, right after
  its base's item, so one walk covers the whole stack. With `base` alone
  the row says `ready, stacked on PR <m>`, and the root merges it itself
  after the restack (in a native stack, once GitHub's rebase has landed).
- **No other route.** On its own authority the root never calls a merge API
  or `gh pr merge`, never turns on auto-merge and never asks a child to
  merge. Only the Owner answers a refusal.
- **A repo with no `Merge deploys:` line** in its `AGENTS.md` on the default
  branch never clears. The root queues one `decision` item for that repo,
  asking the Owner to declare it ([`scripts.md`](scripts.md) "The merge
  gate").
- **A repo with `Merge prose rules: yes`** beside that line lets its
  agent-rule Markdown (standards, `core.md`, `SKILL.md` bodies, reference
  docs, READMEs, the Cursor rule) clear the floor at `[skim]` or `[check]`
  only (a `[skip]` PR with a carved-out path refuses `tier`), and an
  auth-looking name never holds back Markdown there; enforcement code
  (`.claude/` settings, allowlists, `agents/`, CI, and the scripts, hooks,
  guards and tests under `plugins/` and `skills/`), `templates/` and
  `plan-models.md`, a `SKILL.md` or Cursor rule frontmatter edit (placed
  by reading the file at the PR head) or rename, a Markdown patch that is
  missing or shaped like a symlink, and `AGENTS.md` still refuse
  ([`scripts.md`](scripts.md) "The prose
  carve-out"). A path the floor doesn't list was never on it. The gate
  lists what that cleared in `carved_out`, and a Markdown path it kept,
  with why, in its `risk_floor` entry's `not_carved`.
  The root copies the `carved_out` paths into the PR's row when it merges
  (past 200 the gate lists the first 200 and adds `carved_out_total`: the
  row then ends `and N more`, N being `carved_out_total` minus the 200
  listed; a path whose name can't sit safely in a table cell is never
  carved out),
  and the check-in summary lists them under "Rule changes merged without
  you" ([`checkin.md`](checkin.md) "The summary"), so the Owner sees which
  rule changes went in without them.
- **The Owner's merges** happen on GitHub, or in the walk, where the Owner
  orders one PR's merge and the root carries it out
  ([`checkin.md`](checkin.md) "After the walk"). Either way the file says
  `merged`.

## Stacks

Stack by [git.md](../personal-standards/standards/git.md#stacked-prs),
except the draft-round and approval halves of its condition 2: the rework
risk is the root's, so it may stack on a PR that waits for the Owner.

1. **Cut at built.** Cut the upper PR's branch from the lower PR's once the
   lower PR is built: its draft is open and its checks are green. Don't wait
   for its review round or its merge-ready report, and cut only where the
   upper unit needs its code. A unit that depends on a decision cuts from
   the default branch, and a `[study]` PR or one with an `[xdeep]` step
   still finishes its review first ([Review layers](#review-layers)). The
   lower PR's driver says when it is built: its prompt carries the built
   report ([`briefs.md`](briefs.md) "Driver prompt"), and the root checks
   the report on GitHub ("When a driver reports") before it cuts.
2. **Cut the upper PR's branch from the lower PR's head** (the one its built
   report names; [`waves.md`](waves.md) "Starting a child") and give its
   driver the prompt's `Base branch` part ([`briefs.md`](briefs.md)). In the
   PRs table the lower PR's row comes first and the upper row's `Base`
   names its branch.
3. **Four layers at most.** A unit that would be the fifth stays `todo`
   until the bottom merges.
4. **Sync at merge-ready when the base will wait, and again after it
   merges, never on a review-fix push.** The upper branch takes the lower one
   in at most twice, and the root tells its driver each time
   ([`briefs.md`](briefs.md) "Messages to a child"). When the lower PR's
   driver reports merge-ready and the gate refuses it as class `owner` (it
   will sit for the Owner), each driver stacked directly on it gets the sync
   message: merge the lower branch in (a merge, never a rebase), fix what it
   broke, rerun the checks and report merge-ready, which in turn is the sync
   point for the layer above. When the root is about to merge the lower PR
   itself, it sends no sync: the restack follows within the same wake, and a
   sync first would pay a merge and a round of checks twice. When a base
   merges, by the root or by the Owner, each driver stacked
   directly on it in a plain chain (item 10 for a native stack) gets the
   restack message: retarget the PR, run
   `restack.py` (it merges the default branch in), rerun the checks and
   report merge-ready again, saying whether the restack changed its diff
   (`restack.py` prints `diff_changed`, ignoring context lines) and, when it
   did, the change's tier. In between, the lower PR's review-fix pushes stay
   below: each sync costs a merge and a round of checks on every layer
   above. With no driver alive the root syncs or restacks in a worktree of
   that branch. The sync at merge-ready holds for a native stack too: in the
   squash trial (native stack 228, `specs/unattended-runs.md` Sitting S1),
   #227's driver merged #226's new head in, and the stack still squash-merged
   as two commits, `9a10ae5` and `58a6884`.
5. **A conflict reopens no review.** Merging the lower branch or the default
   branch into a PR and resolving its conflicts reruns the checks only: no
   `/code-review` or `/security-review`, at any tier. The tier, which the
   driver sets as `personal-ship-it` reference.md "Restacking" says, decides
   who resolves: `[skip]` or `[check]` (both sides kept, or a few lines
   written to combine them) the driver, which reports the tier; `[study]`
   goes as "Conflicts" below says, and once the root has decided it the
   driver pushes the resolution without a new review round. A resolution
   edits the conflicted files: `restack.py`'s `outside_conflicts` names the
   files whose own lines changed beyond them (a feature rebuilt on the
   base's new version, say), and any file named there is the PR's own code,
   which reopens its review whatever tier the resolution scored (item 8).
   The driver's merge-ready report carries `outside_conflicts`, the
   conflicted files and the four shas, and the root checks the claim
   before the gate with the interdiff in `personal-ship-it` reference.md
   "Restacking": a hunk in a file the report didn't call conflicted
   reopens the review.
6. **Each layer's review fixes only its own diff.** A finding that sits in
   a lower PR's lines is declined on the layer (`belongs to PR <m>`) and goes
   to the root as a recommendation, which the lower driver takes up in its
   own round; the sync or the restack then carries the fix up. Two drivers
   fixing the same lines would conflict at that sync. Holding a layer's
   review until its base merges would serialize the chain's reviews and
   still pay for a full review after the restack.
7. **Then the gate**, as for any PR. The root merges a low-risk layer
   itself.
8. **When the walk changes a base**, the rework is the root's: a new step
   for the base's driver, then, once that driver reports merge-ready again,
   each layer above gets the sync message (item 4) and fixes what the change
   broke. A layer whose own code the rework changed beyond the merge has its
   review reopened: that is new code, not a conflict resolution.
9. **Native where git.md calls for a stack.** A stack the conditions above
   call for, at most four layers and every merge a squash, is a GitHub
   native stack ([git.md](../personal-standards/standards/git.md#stacked-prs)
   "Stacked PRs"). The root creates it, or extends the one its base is in,
   through the REST endpoints
   ([docs](https://docs.github.com/en/rest/pulls/stacks)):
   `GET /repos/{o}/{r}/stacks?pull_request=N` to find the base's stack,
   `POST /repos/{o}/{r}/stacks` to create one and
   `POST /repos/{o}/{r}/stacks/{n}/add` to extend it. It records the stack in
   the PR rows' notes (`native stack <n>`). When it falls back to a plain
   chain (the repo or host has no native stacks, or the API refuses) it logs
   a Deviation with the reason.
10. **A merged base in a native stack.** The stack is native when the PR rows
    say `native stack <n>` or `GET /repos/{o}/{r}/stacks?pull_request=N` finds
    one for the layer above (the Owner may have made it in the UI, and then no
    row says so: record it). GitHub rebases the layers above, so the root
    sends no restack message. It checks on GitHub that the
    rebase landed (the next layer's base is the default branch, its head
    moved and its checks have run), then runs the gate on that new bottom
    layer ([Merging](#merging)). A rebase GitHub can't finish is a conflict:
    the layer's driver takes it as [Conflicts](#conflicts) says.
    `restack.py` is for plain chains only.
11. **Dissolving a native stack** (the walk changed a base, a layer was
    dropped) goes through `POST /repos/{o}/{r}/stacks/{n}/unstack`. The root
    logs it as a Deviation; what is left is a plain chain, restacked as item
    4 says.

## Conflicts

Parallel units keep to separate files, so a conflict shows up at a restack
or when a PR falls behind its base. The driver holding that PR resolves it
and tiers the resolution as `personal-ship-it` "Keeping up with the base"
says:

- `[skip]` or `[check]` (both sides kept, or a few lines written to combine
  them) is mechanical. The driver resolves it and reports the tier.
- `[study]` (a change dropped, one behavior picked over another, or a
  `[study]` area) is semantic. The driver reports `blocked`, and the
  resolution becomes a step the root decides by [`rubric.md`](rubric.md). It
  is never a child's call.

Neither tier reopens the PR's review: a resolution reruns the checks only
("Stacks" item 5). Code of the PR's own beyond the resolution still does.

## Flakes

A check that fails for no reason the diff explains gets one re-run, by the
PR's driver. If it fails again the driver reports `blocked`, and the root
adds a step that fixes the flake and runs it like any other; the same when
one check flakes in a second PR. Nobody raises a timeout, loosens an
assertion or skips the check to get a PR green, and a flake never goes to
the Owner as a question.

## The closing PR

`main` already holds the approved spec, so the closing PR carries only what
the run changed to it: Status, State lines, PRs, Decision log, Deviations
and the check-in queue
([solo.md](../personal-standards/standards/solo.md#the-milestone-file)),
and, when the run folded a milestone, the fold: finished milestones shrunk
to a line per step, their bodies in `specs/<topic>-history.md`
([`file.md`](file.md) "Folding a finished milestone").
When every step is `done` and every PR is merged, or closed with a
Deviation:

1. Run the last check-in ([`checkin.md`](checkin.md)) and apply its answers.
2. Add the closing PR's own row to the table and write the final header:
   `Status: finished, <time>.` with the spend. Commit and push. The file is
   not written again, and neither is its history.
3. Start one driver on the run branch, with the prompt's "the steps are
   built" line. It opens the PR that brings the spec's changes to the
   default branch and ships it like any other.
4. The gate decides whether the root merges it. When it has merged, archive
   the driver and tell the Owner the run is done, with the PR's link. The
   root and the planning session are the Owner's to archive.
