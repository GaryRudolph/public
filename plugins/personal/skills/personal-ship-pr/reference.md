# personal-ship-pr reference

The branches of the loop that most PRs never reach. `SKILL.md` names
each one at the point it applies; read only that section.

Contents:

- Status lines and titles
- The set digest
- Starting a dependent at step 5
- Running the fast lane
- Restacking
- Tier the resolution
- Parking
- After the merge
- Archive check
- Child sessions
- Handing the watch on
- The hook

## Status lines and titles

The Owner may be running several of these, so a report ends with a
status line on its own line, after a blank line: the state's emoji, the
state in bold, then the detail. Where the harness can rename the session
(Claude Code's `set_session_title` on its own session, from
`get_session`), the title starts with the same emoji, updated whenever the
state changes, so the line and the session list match. A session with no
rename tool (the local CLI and desktop) skips the prefix and lets the
status line carry the state. In plan mode,
leave the title as it is: plan mode prompts before any tool that isn't
read-only, whatever the allowlist says. Retitle on the first turn after
plan mode ends (the plan-mode reminder is gone, or `ExitPlanMode` was
approved). A session still titled 🏁 that finds work left while plan
mode blocks the retitle says so in its line (`📌 **Done, not
archivable:** ...; title still 🏁, plan mode blocks the retitle`), so the
Owner doesn't archive from the sidebar. Only a question or a block needs
the Owner.

Write the line when the state changes, and at the end of a turn that
answers the Owner. A wake that changes nothing (an event for an older
commit, your own reply echoing back) gets one short sentence and no
status line, so the line keeps standing out.

Where the session can be renamed, outside plan mode, the title and the
line change together: every status line comes with a retitle to the same emoji in the
same turn, never the line alone (a session that writes ⏳ while its title
still says ❓ tells the Owner it needs them when it doesn't).

A turn that starts work (the Owner's answer to a ❓ or 🛑, a follow-up
ask, a PR event that needs a fix, a resumed step) in a session titled
anything but 🔄 retitles it 🔄 first (outside plan mode), before any other work (the
`get_session` that finds its own id may come first), and
replaces the old subject with the new work's: a title that says "merged"
while the session drives the next PR misleads the Owner until the turn
ends.

A title is `<emoji> [<id>] <verb phrase>` (`🔄 m13 Add status column to
results view`). When the current title or the work's own name carries an
id (`m13`, `r9.f1`, a queue number and tier prefix), keep it and never
drop it; when neither does, leave the id out and never invent one. The
phrase says what is being changed, taken from the PR,
branch or card title, never a plan section, doc heading or process word
("plan", "tiers", "execution"): the Owner should know the work from the
title alone.

## The set digest

When this session's prompt header carries a
`Digest: <URL>` line, its row there is this session's to keep
(session-handover.md "Handing work to another session", "The set digest"):
`draft` and the PR's link when the draft opens, `ready` at step 5, and
`merged` with this session's cost at "After the merge". Each is one
`ArtifactData` `update` on `cars/c-<n>` (`n` from the header's `Queue:`
line, or the prompt's `Digest row:` line in a session handed a PR's watch)
plus `meta/run.updated`; a write that fails is retried once, then
named in the report, and never holds the loop.

## Starting a dependent at step 5

If this session's prompt carries a `Then start:` block, a dependent whose
only prerequisite is this PR and that will stack on it can start now, out
of draft and stackable as it is (git.md "Stacked PRs"), with
`create_session` and the fields as written, unless it has started already
(the check in "After the merge" step 2), then writes its digest row
(`session`, `working`), with the same failure handling as there. The rest
wait for the merge.

## Running the fast lane

- **New PR in the fast lane.** Steps 1 and 2 as usual (no `/code-review`
  at this tier); on a runner, step 3's handoff removal goes in a push
  before the wait, so the run you wait on covers the head. Wait for CI's
  first run. Green: mark it ready, remove Copilot's request at once, and
  go to step 5 without waiting for a review. Red: it leaves the fast lane
  until a fix goes green, as step 2 says.
- **Push in the fast lane.** Don't wait for its CI or request a review.
  Go to step 5.
- **"Ship it fast".** The shortcut to get a PR out: open it ready for
  review rather than as a draft (the phrase is the Owner's ask for
  that), with the review guide as usual, skip `/code-review` whatever
  the tier, wait for CI's first run, remove Copilot's request, and go to
  step 5. A red first run gets fixed, then step 5 on green. The one-line
  flag above still applies to a `[check]` or deeper change.

Either way, before the report:

- Run `python3 -I <skill>/scripts/fast_lane.py --pr <n>` (add
  `--no-cancel-runs` for a new PR's first run) and read its JSON: it
  removes Copilot's pending review request and cancels the push's `queued`
  or `in_progress` first-attempt CI runs (a re-run someone started by hand,
  or a run held at an approval gate, is left alone), and lists what it removed, cancelled, left alone and was
  refused. If Copilot already started, there's nothing to stop: just don't
  wait for it. Without `gh` (the web), cancel the same runs with the
  GitHub MCP `actions_run_trigger` `cancel_workflow_run`; remove the
  Copilot request only if a tool you have can, and either way don't wait
  for it.
- If a call was refused (a proxy, a permission), it's in `refusals`: don't
  retry, say so in the report and don't wait anyway.

Report merge-ready with what was cancelled, so the Owner knows the merge
needs a bypass: `Fast lane: [skim] 2 lines. Cancelled 2 CI runs on
a1b2c3d (green on 9f8e7d6) and the Copilot request; merge or bypass.` A
review that posts anyway isn't waited for; act only on a real `blocking:`
finding (review-agent.md "Fast lane"). When the Owner says "merge it", merge
through the API as git.md "Merging" says, without waiting or arguing; if
GitHub refuses on a pending or cancelled check, say so in one line and
leave the bypass to them.

## Restacking

**A stacked PR's base PR merged** (any stacked PR, a
  [`personal-merge-train`](../personal-merge-train/SKILL.md) car or not):
  `pr_state.py`'s `base_pr` says when it has merged (without `gh`, read
  the base PR with `pull_request_read` at every wake), since a retained
  base branch can leave this PR looking `clean`. Retarget this PR to the
  default branch if GitHub didn't (`update_pull_request` with `base`),
  then restack as git.md "Stacked PRs" says. In a GitHub
  native stack (the PR page shows the stack, or the Owner said they made
  one), GitHub rebases it instead: wait for that rebase to land, `git
  fetch` and reset the local branch to it, and don't run `restack.py`.
  Otherwise: fetch the
  default branch and `pull/<base PR>/head`, run `restack.py` with
  `base_pr`'s `merge_commit_sha` and `head_sha`, and tier only what it
  leaves conflicted. Don't merge the default branch in by hand, which
  conflicts wherever this PR edited the base PR's lines again.

## Tier the resolution

Most conflicts are a hot file both sides touched
(a pointer, a registry, a list), and the resolution is the only new thing
to review. Read just that, before committing anything on top of the
merge: `git show --remerge-diff <merge commit>` (git 2.36 or later) shows
what the resolution changed against git's own conflicted merge, without
the base's changes. Tag it with review.md's tiers, taking `[study]` areas
from the PR's guide; a PR with no guide treats every source file as at
least `[check]`:

- `[skip]`: every conflicted hunk keeps both sides' intent without new
  lines: both sides' lines kept (entries both added to a list, a
  translation file, a registry), one side's lines where they already
  contain the other's change (an import both added, a value both set
  alike), or a generated file regenerated with the repo's tooling (git.md:
  never merged by hand) where the result holds only both sides' entries.
  A regeneration that moves anything else (a lockfile resolving a newer
  transitive version) is `[check]`.
- `[check]`: the resolution writes lines of its own to combine both sides
  (two edits to the same call, a rename the other PR did applied to this
  PR's new code), outside any `[study]` area in the PR's guide.
- `[study]`: it drops a change one side made, picks one behavior over the
  other, or lands in a `[study]` area. That's an exit: say which files and
  what each side wanted.

A `[skip]` or `[check]` resolution buys no review round and no new
`/code-review`, and doesn't count against the round cap: don't request a
review for it, and if one arrives anyway, don't hold the report for it.
Pushed with a round's fixes, the round happens for the fixes, as usual.
Required checks still gate the merge, so wait for CI and fix what the
merge broke (a clean textual merge can still break the build).

Then report, unless the loop is mid-round and carries on: the files, how
each was resolved, the tier, and a recommendation. `[skip]`: merge once
the required checks are green, with no review round; offer GitHub's
auto-merge so it lands on green without the Owner coming back (turning it
on is the Owner's "merge it"). `[check]`: the same, with the remerge-diff
hunks pasted in a fenced block so the Owner can read them on a phone. For
example: `Fixed the conflict in i18n/en.json: kept both sides' new keys.
Resolution [skip]. Merge once CI is green; no review round needed.`

## Parking

- With `gh`: `pr_state.py --pr <n> --wait-until conflict --interval 900
  --timeout 6600` in a background Bash with `timeout` 7200000, so the
  script's own deadline comes first. It costs no context until it exits.
  Exit 3 (nothing yet): re-arm it. Exit 0: if the PR merged or closed,
  stop and report the final status ("Status", "After the merge"), with a
  notification; if
  it's `dirty` or `behind`, or its base PR merged, handle it as above,
  wait for CI, and report and notify again.
- On the web: a `send_later` check-in every two hours that reads
  `mergeable_state` and does the same, for 24 hours at most. Then stop
  parking and say so in the status line; the Owner can say "keep
  watching".

## After the merge

When the PR merges, close the session out without waiting on the Owner
(session-handover.md "Session lifetime and context"), in this order:

1. Stop parking: cancel any check-in (`delete_trigger`) and unsubscribe
   from the PR (`unsubscribe_pr_activity`). Set this session's digest row
   `merged` with its cost ("The set digest" above).
2. **Pass the baton.** If this session's prompt carries a `Then start:`
   block, start each dependent listed there for which this PR is the last
   of its prerequisites to merge (latest `merged_at`, a tie to the lowest
   queue number) and that hasn't started yet, with `create_session` and
   the fields as written (session-handover.md "Handing work to another
   session", "The baton pass"). Started means the set digest's row for it
   names a session, or `list_sessions` (`mine: true`) shows a session with
   its title whose first prompt (`list_events`, `kinds: ["user"]`, the
   oldest page) carries its own `Queue: <set> <n>` line; a same-titled
   session without that line is another set's and doesn't count, and so
   does a claimed session that `get_session` shows failed, archived or
   detached with no PR carrying its queue line: it died before its work,
   so start the dependent again. When that PR exists, don't restart (the
   new session would find the PR, call the work done and stop): if the PR
   is open, hand it to a ship session as "Handing the watch on" (below) describes
   (`create_session` on the PR's branch, Sonnet high, a prompt that runs
   `personal-ship-pr` on that PR from the step it reached, carrying the
   dead session's `Then start:` block, the set digest's `Digest:` line
   and `Digest row: c-<n>`, never the `Queue:` line), and write the
   digest row's `session` to the new session; a merged or closed PR means
   nothing starts. Right
   after the call, write the dependent's digest row (`session`,
   `working`). The row is the Owner's view, not a lock: exactly one
   session is ever eligible to start a dependent (the last of its
   prerequisites to merge, or its single stack prerequisite, whose own
   turns run one at a time), so two starters never race for it. A dependent with
   other prerequisites still open is theirs to start. A dependent that
   stacks on this PR alone may already have started at step 5. If
   `create_session` fails or times out, check for it the same way (title
   and queue line; for a ship session, its `[exec] Ship` title and
   `Digest row: c-<n>` line, since it has no queue line) before anything
   else, since a timeout may still have started it;
   only when no such session exists, try once more, check again the same
   way, and if it still isn't there, queue the dependent as a card instead (its title, a `tldr` that starts with its
   model and effort, its prompt) and name it in the final report. The card
   lives in this session, so it stays 📌 until the card starts ("Archive
   check").
3. Run the "Archive check" (below) and write the final report with its
   line. When it passes, retitle 🏁, ping the parent if this is the last
   of its siblings ("Child sessions"), and stop there: a session never
   archives itself. Otherwise (a dependent this session started is still
   open, a card not yet started, a step left for the Owner, say) stay 📌
   naming what remains, and ping no one until its children's ping, the
   Owner's `recheck` or the Owner saying the step is done finds nothing
   left, running the check again then.
4. **Don't archive yourself.** A session with a parent is archived by
   that parent; one with no parent stays at 🏁 for the Owner. An idle 🏁
   session costs nothing until something wakes it, and by the check
   nothing will.

A parent treats a child as closed from live state, as the "Archive check"
reads it: archived, detached, or `get_session` shows its title starting
with 🏁; a 📌 child stays open. A child that can't be renamed has no
title to read, so its last status line (`list_events`) starting with 🏁
stands for the title, read live each time so a resumed child shows
open. The last-sibling ping is only the wake-up.
On it, a parent archives each 🏁 child that `archive_session` can reach,
children before their parents: it reruns the child-side items of the
check from live state first (its title still 🏁, its last status line
not a 📌 one (`list_events` with `kinds: ["assistant"]`, since plan mode can leave a 🏁 title on a
session that found work left), its PR merged or closed, no unarchived
session with it as current parent). The plugin's archive guard denies the first
`archive_session` for each target with those items as its reason, and a
session's own archive while its tree has unsaved work. The parent itself
then waits for its own parent, or the Owner.

When the PR merges, the final report also says whether a review of `main`
is due, where the repo keeps a `specs/reviews/` log: run
[`../personal-codebase-review/scripts/review_log_facts.py`](../personal-codebase-review/scripts/review_log_facts.py)
and read its `since_anchor:` line. At 20 or more `commits=`, or more than
about 8,000 `changed_lines=`, add `Review due: <count> commits, <lines>
changed lines on <default> since r<id>` (codebase-review.md "When"). It's
information for the Owner: don't start a review, queue a card for one, or
count it against "done, archivable".

Skip the line when the PR is part of a plan, since the milestone gate
covers it: the PR's description names a plan (`Plan: specs/...`) or a
milestone (`m{N}`), or this session ran it under
`personal-plan-orchestrate`.

## Archive check

Run it right before 🏁 on live state: tool results from this turn, never a list held in context
that a compaction may have cut. Each item fails the check:

1. **A PR this session drives is still open**, a car of a train included.
2. **A child is open.** `list_sessions` with `children: true`, then plain
   `list_sessions` (`mine: true`, paged back to this session's
   `created_at`) and `get_session` on each unarchived session created
   after this one, keeping those whose current parent ("Child sessions")
   is this session. One is closed only when it's archived, detached, or
   titled 🏁 (a child that can't be renamed has no title: its last
   status line starts with 🏁) with a last status line (`list_events`
   with `kinds: ["assistant"]`) that isn't a 📌 one: plan mode can leave a 🏁
   title on a session that found work left.
3. **A card this session queued hasn't started.** It sits in this
   session, and archiving buries it. A `list_sessions` row with its
   title closes it as a card (it's a child
   from then on), and so does the Owner saying they dismissed it.
4. **A step is left for the Owner.** Read the final report as the Owner
   would: a command to run, a workflow to dispatch, a branch or tag to
   delete, a setting or limit to change, an apply by hand, a manual check,
   a decision asked for. `Review due` is information, not a step. A step
   the Owner can't miss elsewhere (a tracking issue's open box, an
   issue filed for it) passes; one that lives only in this report fails.
5. **A follow-up has no home.** Every deferred finding, leftover or
   "needs a card" is on a card (item 3 then applies), in the PR's
   threads, or on an issue; none is only in this session.
6. **Something is still running or unsaved.** A check-in or watch for
   this session (`list_triggers`, `CronList`, a background `pr_state.py`),
   a question to the Owner, or anything uncommitted or unpushed in any
   repo this session touched.

The final report carries one line with the result: `Archive check:
passed (0 children, 0 cards waiting, no steps for you, tree clean, no
check-ins)`, or the items that failed, which the 📌 line then names
(`📌 **Done, not archivable:** run the gcloud binding removal above;
card "[exec] Fix audit" not started`).

## Child sessions

A child is a session started with `create_session` or `start_session`
from this one, or from a card this one queued. Every wake of the parent
re-sends its whole context (a parent at 500k tokens pays dollars a
wake), so children wake it once, when the last of them is done, and the
parent finds them from live state rather than from pings it kept.
`personal-plan-orchestrate`'s workers are subagents, not sessions, and
ping no one.

- **Child: find the parent.** `get_session` with no id returns
  `client_metadata`. The current parent is `displayParentSessionId` when
  that key is present (empty means detached: no parent), else
  `suggestedFromSessionId`, else the `parent_session_id` that
  `list_sessions` shows for this session; with none, there's no parent.
  A detached child pings no one, and neither does one whose parent
  `get_session` shows archived.
- **Child: ping once, last.** On reaching 🏁 (after the retitle, so a
  sibling finishing at the same moment sees it), find the siblings: plain
  `list_sessions` (`mine: true`, paged back to the parent's
  `created_at`), then `get_session` on each unarchived session created
  after the parent, keeping those whose current parent is the same. If
  none is open (open means not archived, not titled 🏁, not detached),
  `send_message` the parent one line: `children of <parent id> done (last:
  <id>)`. Otherwise send nothing: the last sibling will. Two siblings
  finishing together can't both miss: each retitles before it scans, so
  whichever scans later sees the other's 🏁 (both may ping, which is
  harmless: the parent's check is the same either way). A child that
  can't be renamed has no 🏁 title for a sibling to see, so it sends
  `child <id> done` itself as the wake-up; the parent still reads whether
  it's closed from its last status line, never from the ping. No ping
  on starting, and none on leaving 🏁: a resumed child is unarchived and
  names its parent, so the parent's own archive check, and the check
  before its parent archives it, find the child open from live state, and
  it pings again when it's the last back at 🏁.
- **Parent: wake, check, archive.** On that ping, or when the Owner says
  `recheck`, run the "Archive check". Archive each child it finds at 🏁
  (a child that can't be renamed counts at 🏁 by its last status line),
  children before their parents, then set this session's own state: 🏁
  if the check passes, else 📌 naming what's left. A ping that lands while
  this session is still working changes nothing until its own work ends,
  when it runs the check anyway.
- **Parent: no list to keep.** The check rebuilds the children from live
  state, so a compaction loses nothing. The 📌 line names the open
  children and unstarted cards (`; children open: <title>; cards not
  started: <title>`) for the Owner, not as the record.

The child names and the tails belong to the status line in chat, never
the title: the title takes only the state's emoji in front of the
session's own subject (`📌 Ship #122: ...`), so the sidebar still says
what the session is about.

Never poll for this: no check-in or watch exists only to re-check
children. A detach, a dismissed card, or a child that stays 📌 wakes no
one, so the parent stays 📌 until the Owner says `recheck`.

## Handing the watch on

Every wake
re-reads this session's whole context, so a session over about 150k
tokens (`get_session` with no id shows `context_usage`) hands the loop to
a small one before its first wait (session-handover.md "Session lifetime and
context"): on a runner with `create_session`, start a session with
`source_revision` and `outcome_branch` the PR's branch, `model` `claude-sonnet-5-5`, `effort`
`high`, `permission_mode` this session's (`get_session` with no id), title
`[exec] Ship <owner>/<repo>#<n>`,
and a prompt with the header and preflight that says to run
`personal-ship-pr` on that PR from the step this one reached, carrying any
`Then start:` block over verbatim and, when this session's header has a `Digest:` line, that line and `Digest row: c-<n>` in the body (not its `Queue:` line, whose done check would find this PR and stop the child), and first subscribing to the PR (a PR's
events go to one session at a time: if another session still holds it,
wait a minute and subscribe again). Only once that call succeeds, let go
of the PR here (cancel any check-in, `unsubscribe_pr_activity`), say so,
and end, 📌 with that session as its open child until its ping
("Child sessions"). If it fails, keep the loop here. Keep it here too when
this session's mode isn't one the child can run the loop in unattended
(`auto`, `acceptEdits` or `bypassPermissions`), or when `create_session`
refuses that mode: a child in `default` stops at a permission prompt on
its first tool call, and one in `plan` at plan approval. Elsewhere, keep the loop.

## The hook

On Claude Code the plugin's `PostToolUse` hook
([`scripts/ship_pr_hook.py`](scripts/ship_pr_hook.py)) fires after any call
that may have opened a PR (`create_pull_request` on a GitHub MCP server,
`gh pr create`, a `gh api` POST to `pulls`; a command that only mentions them
in quotes doesn't count, and the PR body guard finds them the same way
through `../../scripts/pr_create.py`) and tells the agent to carry
this loop on from step 2. It can't tell whether a conditional command
(`a || gh pr create`) actually ran, so first confirm a new PR exists from
that call; an existing PR doesn't count. It doesn't check whether the
skill is already running: if it is, carry on. `PERSONAL_SHIP_PR=0` in the harness environment turns it
off; ask the Owner rather than setting it yourself.
