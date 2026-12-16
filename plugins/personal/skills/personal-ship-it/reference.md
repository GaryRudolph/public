# personal-ship-it reference

The branches of the loop that most PRs never reach. `SKILL.md` names
each one at the point it applies; read only that section.

Contents:

- Status lines and titles
- Running the fast lane
- Restacking
- Tier the resolution
- Parking
- When it merges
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
approved). Only a question or a block needs the Owner.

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

A run's session carries the run's shape instead (`🔄 plover/pr8: <what it
does> [exec]`, core.md "Say where a session stands"): keep its handle, id and
tier, and change only the leading emoji with each status line.

A 🏁 handed-to line (session-handover.md "Handing work to another session") gets a short
suffix on the title: `🏁 Soloproneur engineering guidance for Lolay (handed
to orchestrator)`.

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

**A stacked PR's base PR merged** (`pr_state.py`'s `base_pr` says when it
has merged; without `gh`, read the base PR with `pull_request_read` at
every wake), since a retained base branch can leave this PR looking
`clean`. Retarget this PR to the default branch if GitHub didn't
(`update_pull_request` with `base`), then restack as git.md "Stacked PRs"
says. In a GitHub native stack (`gh api
"repos/{owner}/{repo}/stacks?pull_request=<n>"` returns one, or the PR page
shows it; an error or no stack means a plain chain), GitHub rebases it
instead: wait for that rebase to land, `git fetch` and reset the local
branch to it, and don't run `restack.py`, which is for plain chains only. Merging a layer merges everything below it, and a
stacked PR merges through the asynchronous merge API, never the synchronous
one (git.md "Stacked PRs"). Otherwise: fetch the default branch and
`pull/<base PR>/head`, run `personal-plan-orchestrate`'s `scripts/restack.py`
(`../personal-plan-orchestrate/scripts/restack.py`) with `base_pr`'s
`merge_commit_sha` and `head_sha`, and tier only what it leaves
conflicted. Its `diff_changed` line says whether the layer's own changed
lines changed (context lines and line numbers don't count). After a clean
restack, false means the earlier review stands. A resolved conflict is
tiered whatever it prints: a resolution that keeps the layer's lines but
moves them prints false too. Otherwise, on true, tier what changed as
"Tier the resolution" below says,
reading the layer's diff before against after instead of a remerge-diff
(a restack's merge commit has the base PR's changes on one side, so its
remerge-diff shows those too): `diff <(git diff -U0 <base> <head>)
<(git diff -U0 <squash> <new_head>)`, with the shas from `restack.py`'s
facts. The tiers and what each buys are the same as for any conflict:
`[skip]` and `[check]` keep the earlier review and rerun no
`/code-review` or `/security-review`; `[study]` is an exit for the Owner
(in a run, the root) to decide, and once decided it reopens no review
either. Code of the PR's own beyond the resolution still does:
`restack.py`'s `outside_conflicts` names the files whose own lines changed
that weren't conflicted (a feature rebuilt on the base's new version, say),
and a PR with any of them reopens its review whatever tier the resolution
scored (the interdiff settles a file whose lines were already on main). Report it with the conflicted files and the shas. Don't merge the default branch in by hand, which conflicts
wherever this PR edited the base PR's lines again.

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
  stop and report the final status ("Status", "When it merges"), with a
  notification; if
  it's `dirty` or `behind`, or its base PR merged, handle it as above,
  wait for CI, and report and notify again.
- On the web: `subscribe_pr_activity` is the watch, on this PR and, for a
  stacked one, its base PR. Each event wakes the session: read
  `mergeable_state` and do the same. The loop schedules no check-in.

## When it merges

When the PR merges or closes, close the loop out without waiting on the
Owner, in this order:

1. Stop parking: end the background `pr_state.py` and unsubscribe from the
   PR (`unsubscribe_pr_activity`).
2. Write the final report and the 🏁 status line (a driver in a run sends
   `PR <n> merged` to the root as its prompt says). The session starts no
   session and queues no card for what the merge unblocks: the root or the
   Owner does that (except a `personal-plan` spec PR, whose merge returns
   to that skill's step 6 to start the run). It never archives itself.

When the PR merges, the final report also says whether a review of `main`
is due, where the repo keeps a `specs/reviews/` log: run
[`../personal-codebase-review/scripts/review_log_facts.py`](../personal-codebase-review/scripts/review_log_facts.py)
and read its `since_anchor:` line. At 20 or more `commits=`, or more than
about 8,000 `changed_lines=`, add `Review due: <count> commits, <lines>
changed lines on <default> since r<id>` (codebase-review.md "When"). It's
information for the Owner: don't start a review or queue a card for one.

Skip the line when the PR is part of a plan, since the main review at the
run's check-in covers it: the PR's description names a plan
(`Plan: specs/...`) or a milestone (`m{N}`), or this session ran under
`personal-plan-orchestrate`.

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
