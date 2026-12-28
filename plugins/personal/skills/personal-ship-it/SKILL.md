---
name: personal-ship-it
description: >-
  Takes a finished change from draft PR to merge-ready (review guide,
  /code-review, CI, requested reviews), then stops: the Owner or the root merges.
  Use for "open a PR", "PR this", "ship it", "ship it fast", "punch it
  chewie", "make it so" (as the whole message), "get this ready to merge",
  when task-branch work is done or a PR just opened, and for "fix the
  conflict" on an open PR.
---

# personal-ship-it

The loop around a PR, from draft to merge-ready. This file adds the
order, the waits and the exits to [`review-agent.md`](../personal-standards/standards/review-agent.md)
"Agent reviews on a PR" (the triage) and [`git.md`](../personal-standards/standards/git.md)
"Pull Requests" (the description, tagalongs); read those sections only.

The loop has standing approval however it started: the Owner's "ship it",
"punch it chewie" or "make it so", the work being done, the plugin's hook
after a PR opened, or a driver prompt from a run's root. The go-ahead phrases
count only as the whole message or a closer after a finished change ("make
it so the retry backs off" is a feature request). It's one step for
core.md's "Wait for approval": don't stop between its steps to ask or show
progress. It stops only at an exit, or when the Owner said "draft only" or
"hold" for this PR. It never merges: the Owner does, or, in a run, the root
(solo.md "PRs and merges").

**In a run** the driver prompt wins where it differs: the loop reports to the
root at its three states (merge-ready, blocked, merged) and, when the
prompt says a later PR is cut from this branch, once at built (draft open,
checks green, before step 2's review), sends no push
notification, and starts no session, card or scheduled task (solo.md
"Sessions and worktrees"). Whatever lies beyond the PR's steps is a
recommendation in the report.

Before each wait, check the fast lane (below): a trivial change skips
the waits it lists.

When the Owner asks to fix a conflict on an open PR ("fix the conflict",
"resolve conflicts"), whether this session drove it or not, go straight to
"Keeping up with the base": merge, tier the resolution, push, report. Don't
restart at step 1 or rerun steps 2 to 4 for it. If the loop was mid-round,
pick it up where it was.

## Exits

The loop ends only at step 5, or at one of these: a `## Done when` line that
is wrong or can't run here, a CI failure the change
didn't cause, a finding that needs the Owner's call, a conflict that needs
one, a ruleset
that reserves a step for the Owner, a draft the repo refuses, or the round
cap. At every exit and at step 5, report as step 5 says and send one push
notification where the harness has one (Claude Code's `PushNotification`),
outside a run only: the PR, then the state or what's needed, in a line
(`acme/orders#124 merge-ready: 3 fixed, 1 declined`, `acme/orders#124
blocked, needs you: CI red on main`). At an exit, end any background watch
you started for this PR; at step 5, parking takes over.

## 1. Open the draft

Open it as soon as the work on the task branch is done and its checks pass
locally, or, in a long session that never reaches done, once an area is
past the split thresholds; don't ask first (git.md "Creating"). If you aren't confident it's
done, say what's missing instead of opening it. Fetch and rebase onto the
latest base branch first, and rerun the checks if that brought anything
in: this is the last time the branch is rebased (see "Keeping up with
the base").

Fold related follow-ons in as tagalongs, before the draft or later, unless a git.md split criterion holds ("Related work rides along");
split-out work goes in the report as a recommendation, or outside a run
queues as core.md "Queue sessions" says.

Run `personal-review-guide` in `walkthrough` mode, then `pr` mode, with the
PR opened as a draft. The walkthrough is shown, not a stop: carry on to
step 2 in the same turn. It also sets the PR tier, which decides step 2,
and updates any doc the repo's docs map calls for (its `Docs:` line). If
the repo can't take a draft (the API refuses one), ask before opening it
ready for review: that's an exit.

## 2. Draft round: `/code-review` and CI

A fresh-context review before the PR is ready, and the only review this
loop starts (step 4).

- **The review:** the harness's own, at the level review-agent.md "Review
  levels" sets from the PR's tier and risk tags: on Claude Code
  `/code-review <level> --max-findings all <number>`, without `--comment`
  or `--fix`; elsewhere the harness's range review on merge-base`..HEAD`
  (`personal-codebase-review`'s reference.md "Harnesses").
- **When it isn't warranted** (a `[skim]` or `[skip]` PR with no risk tag),
  don't run it. Say one line and move on: `Skipping /code-review: tier
  [skim], no risk tags.` The tally repeats it.
- **`[security]`:** also the harness's security review where it has one
  (Claude Code's `/security-review`).
- Tier each finding, then triage it, as review-agent.md says ("Tier each
  finding first", "Fix what's real"): fix what happens in real use of
  this code, and decline the rest in one line naming the missing trigger
  (a security finding still goes to the Owner). These findings have no threads: each is counted in the
  tally by tier and outcome, with the why for a decline.
- **CI:** wait for the checks on the head commit (see "Waiting") and fix
  what this change broke. A failure the change didn't cause isn't fixed
  here: that's an exit. A job failing with no link to the change gets one
  re-run, then the report names it (red on the base too, or which service)
  as a fix step for the root (solo.md "Flakes").

Batch the fixes into one push. Run the review once; run it again only when
the fixes rewrote a `[study]` area, or a finding's tier raised the PR's
review level or added a risk tag (then at the new level, plus
`/security-review` for a new `[security]`).

## 3. Mark it ready

On a runner, the push before ready removes the `specs/handoffs/` files, the
`*-review/` image folders included (git.md "Merging"; the description's
image links are pinned to a commit, so they keep working), so a review
the ready triggers sees the change that will merge. On any
machine, it also removes a `personal-walk` file
(`specs/handoffs/walk-*.md`) whose walk has ended, and any
`specs/handoffs/*-review/` image folder. From here
the PR's description and threads hold the state; later turns skip the
handoff step in "Save before you wait".

Before the ready, recheck the docs map against the whole diff: the
`Docs:` line leaves no row that applies with its docs untouched, except
one that needs the Owner, which the report names.

When CI is green on that commit, mark the PR ready (`update_pull_request`
with `draft: false`). If a ruleset reserves that for the Owner, that's an
exit. A stacked PR whose repo runs no CI on PRs that don't target the
default branch has no checks to wait for: its local gate stands in, and
CI runs once it's restacked onto the default branch
(reference.md "Restacking").

## 4. Requested reviews

Which agent reviews a ready PR is the GitHub organization's call, set in
its rulesets, not this skill's: never request a review (no
`request_copilot_review`, no reviewer added). Work only the reviews the
repo asks for.

1. About two minutes after the ready or a push (`pr_state.py --pr <n>
   --wait-until change --timeout 120`; on the web, at the next event),
   read the PR (`pr_state.py`, or `pull_request_read`): its
   `requested_reviewers`, the reviews on the head, and `pr_state.py`'s
   `review_requests` with no `answered_at` (the timeline; a later
   `review_request_removed` cancels one), since Copilot leaves
   `requested_reviewers` minutes before its review posts. A reviewer in
   any of them, added by a ruleset or the Owner, is a requested review:
   wait for it on the head commit. When none is there, this step
   has nothing to do: go to step 5. A review whose findings are only in
   its body may send no event, so check the PR's reviews rather than
   trusting an event to come. If a requested review doesn't post within
   about 30 minutes (on the web, by the time the next event arrives), go to step 5, where the missing review is reported
   as waiting on the Owner.
2. Collect every finding from each of them: the inline threads and the
   review body, where a reviewer like Copilot lists findings it has no
   thread for (such as "previously missed" ones). Tier each one before deciding anything
   (review-agent.md "Tier each finding first"): the area's tag from the PR's
   guide, raised or lowered by what the finding and its fix touch. The
   tier sets how hard you verify it and whether it's yours to decide or
   the Owner's.
3. Triage each (review-agent.md), "Fix what's real" first: a finding that
   needs an input, caller or state the code's intent rules out is
   declined, however small its fix (a security finding still goes to the
   Owner). A finding that repeats one already declined
   gets no change, and a reply linking the earlier one (a body-only one,
   a tally line saying so). A fix the size of
   a tagalong is made here, not deferred. Re-tag the guide in this round as
   review-agent.md "Tier each finding first" says, editing the description
   whether or not the round pushes. If a raise lifts the PR's review level
   or adds a risk tag, rerun step 2's review at the new level with this
   round's fixes (and `/security-review` for a new `[security]`).
4. Reply on every thread, fixed or not. If anything was fixed, make one
   push first, so the replies can name its commit, and start the next
   round; otherwise the loop is done. Every reply opens
   with the tier, the label and the outcome (`` `[check]` blocking: fixed
   in a1b2c3d. <why> ``). A body-only finding has no thread to reply on:
   it's counted in the tally by tier and outcome, with the why for a
   decline.

A round whose push is fast lane (a typo or wording fix for a `nit:`, say)
ends the loop: no new round, its runs cancelled, step 5.

Cap: three rounds that each needed a fix. Once the requested review covers
the third fix push, go to step 5 and report what's open (an agent reviewer
finds something on every push).

Done means every finding has an outcome (fixed, declined, deferred) and a
reply or tally line. A finding that needs the Owner (a contract, design or
security call) doesn't hold the rest: finish the others, put it on the
description's `Needs your call:` line, then exit with it open.

## 5. Merge-ready, then stop

`scripts/pr_state.py` prints the facts for this checklist (checks on the
head, reviews on the head, threads and their replies, `mergeable_state`,
the commits since each requested review in `since_review` with merges
flagged, and leftover handoff files in `branch_files`, which is only a
clean answer while `branch_files_complete` is true); you judge each bullet.
Without `gh`, read the same from the GitHub MCP's `pull_request_read`.

Check:

- The required checks are green on the head commit, or the PR is in the
  fast lane and they were green on an earlier commit (a new fast-lane PR:
  on its first run).
- Each requested review's latest covers the head commit, or none was
  requested (step 4), or the PR is in the fast lane, or the head's only
  change since it is a base merge or a conflict resolution,
  or the report says why not (it never posted, or the round cap was hit),
  and no other requested review is pending (one requested only by a base
  merge or a conflict resolution push doesn't count: triage
  it if it posts before the merge).
- Every thread has a reply, and every body-only finding a tally line.
- The plan's `## Done when` line for this PR, where it has one (in a run, the
  run branch's copy), passes on this head, run again after any later push, and
  the description says what it showed. Never edit the line to pass.
- The `Docs:` line holds for the head; nothing waits on the Owner, or the
  report and the description's `Needs your call:` line name what does.
- No `specs/handoffs/` plan, session handoff, walk file, review draft or
  review image folder is on the branch. Milestone handoffs are allowed.
- GitHub reports the PR as mergeable.

If the branch is behind and the repo requires it to be up to date, update
it (`update_pull_request_branch`) as the last push, then `git pull
--ff-only` so the checkout has GitHub's merge commit before any later
commit. Wait for CI, and don't request a review for it. In
the fast lane, skip this update and leave a behind branch to the Owner's
bypass or GitHub's update button. A conflict goes through "Keeping up with the base".

Then report: the PR link, the tier, CI status, the tally grouped by
finding tier, deepest first (`/code-review: [check] 2 fixed. Copilot:
[study] 1 asked (export scope); [check] 2 fixed; [skim] 1 declined (why),
1 deferred (recommended)`, or `/code-review: skipped ([skim], no risk tags)`;
a reviewer's part only when the repo requested it),
any tagalongs, follow-on work with the criterion that split each out, whether
an approval stands, and what waits on the Owner. Don't merge: the Owner
merges, or says "merge it" (git.md "Merging"); in a run, the root does.
A driver in a run sends this report to the root as its prompt says.

Then park: watch for a conflict until the PR merges or closes ("Keeping up
with the base").

## Fast lane

review-agent.md "Fast lane" says when a change qualifies: `[skim]` or `[skip]`,
no risk tag, prose that changes what nothing does, about 10 changed
lines, and CI already green on the PR. Check it for the whole PR at step
1, and at each later push (a round's fixes, an ask from the Owner, a
tagalong) for `pr_state.py`'s `since_green` diff, not the push alone.

The Owner can also call it ("fast lane", "just merge it", "skip
Copilot", or "ship it fast" when the work is done) on a PR that doesn't
qualify. That's a bypass, not a claim that the change is trivial: on a
change tiered `[check]` or deeper, or with a risk tag, say so once in a
line, then do it. "Full loop" turns it off for the PR.

When it applies, run it as reference.md "Running the fast lane" says
(new PR, push, "ship it fast", `fast_lane.py`, the report).

## Keeping up with the base

Other sessions' PRs land while this one waits. Check `mergeable_state`
(`pr_state.py`, or `pull_request_read`) on every wake and before every
push; never poll for it.

- **A stacked PR's base PR merged** (`pr_state.py`'s `base_pr`, or a
  `base_ref` that is now the default branch): restack as reference.md
  "Restacking" says; never merge the default branch in by hand.
- `dirty` (it conflicts) otherwise: `git fetch origin <base>`, then `git merge
  origin/<base>`, not a rebase, now that the PR is open: a rebase would
  orphan the review threads and the commit a reviewer reviewed. Resolve, tier
  the resolution (below), rerun the repo's checks, and push it with this
  round's fixes, or alone.
- `behind` (GitHub reports it only where the repo requires an
  up-to-date branch): during the loop, leave it for step 5, which updates
  it once. While parked, update it (`update_pull_request_branch`), then
  `git pull --ff-only` so the checkout has GitHub's merge commit, wait
  for CI, rerun step 5's checks, and park again.
- Anything else (`clean`, `unstable`, `blocked`): GitHub can merge it, so
  leave it alone.

**Tier the resolution** before committing anything on top of the merge:
reference.md "Tier the resolution". `[skip]` and `[check]` buy no
review round; `[study]` is an exit, and once decided it buys none either.

**Parked.** After step 5, watch until the PR merges or closes, so a
conflict from a later merge gets fixed before anyone finds it. For a
stacked PR the same watch ends when its base PR merges (on the web,
`subscribe_pr_activity` on the base PR too), so that merge starts the
restack. In a run the root also sends the sync message, when the PR below
reports merge-ready and waits for the Owner, and the restack message
(personal-plan-orchestrate `briefs.md` "Messages to a child"); between
them the PR below's review-fix pushes aren't merged in.

Run the watch as reference.md "Parking" says. Stop parking when the PR
merges or closes, or the Owner says stop.

## When it merges

Stop parking, unsubscribe from the PR, and write the final report: reference.md
"When it merges". The session then ends. Its parent or the Owner archives
it; it never archives itself, starts a session or queues a card for the
merge. The one exception is a `personal-plan` spec PR: its merge returns
to that skill's step 6, which starts the run.

## Status

End a report with a status line on its own line, after a blank line:
the state's emoji, the state in bold, the detail (core.md "Say where a
session stands"). Write it when the state changes and at the end of a turn
that answers the Owner; a wake that changes nothing gets one sentence and
no line. Where the session can be renamed, outside plan mode, every line
comes with a retitle to the same emoji in the same turn, and a turn that
starts work retitles 🔄 first. A handed-to 🏁 title adds a short "(handed
to \<what\>)" suffix. Titles, plan mode and sessions that can't
be renamed: reference.md "Status lines and titles".

| Emoji | Line | When |
| --- | --- | --- |
| 🔄 | 🔄 **Working:** \<what\> | Mid-loop: reviewing, fixing, pushing |
| ⏳ | ⏳ **Waiting:** \<on CI, a requested review\>; nothing needed from you | The loop is waiting on something other than the Owner |
| ❓ | ❓ **Question:** \<the question\> | An exit that needs the Owner's answer: a contract, design or security call, a conflict that picks a behavior, findings past the round cap |
| 🛑 | 🛑 **Blocked:** \<what's wrong and what's needed from you\> | An exit that needs the Owner to act: CI red on the base too, a refused draft, a ruleset step |
| ✅ | ✅ **Merge-ready:** parked for conflicts until you merge | Step 5, parked |
| ✅ | ✅ **Merge-ready:** fast lane; CI and Copilot request cancelled, merge or bypass | Step 5 in the fast lane, parked |
| 🏁 | 🏁 **Done:** merged | The PR merged or closed |
| 🏁 | 🏁 **Done:** \<what\> handed to \<session link\>; archive this session | Remaining work continues in a session this one started; the link is confirmed with `get_session` |

## Waiting

Waiting on CI or a review never ends the loop on the Owner. Pick the first
way the harness offers:

- **Claude Code with `gh`** (a workstation, a self-hosted runner): run
  [`scripts/pr_state.py`](scripts/pr_state.py) in a background Bash
  (`run_in_background`, `timeout` up to 7200000), which wakes the session
  when it exits:
  `python3 -I <skill>/scripts/pr_state.py --pr <n> --wait-until checks-done`,
  or `--wait-until review-on-head --timeout 1800` for a requested Copilot
  review (step 4's 30 minutes; `--reviewer any` for another reviewer; several `--reviewer`
  flags end on the first of them, so wait once per reviewer to wait for
  all), `--wait-until conflict` while parked, or `--wait-until change`
  for anything. Exit 0 means
  the condition holds; exit 3 means `--timeout` (default an hour) passed.
  Then read its JSON and decide. It prints facts only (step 5 lists them);
  what failed and why is your call. Without `--wait-until` it prints the
  state once.
- **Claude Code on the web** (no `gh`): `subscribe_pr_activity` delivers
  CI and review events, and a PR's events go to one session at a time. A
  body-only review can arrive with no event, so on every wake read the PR's
  reviews with the GitHub MCP tools rather than trusting an event to come.
  The loop schedules no wake of its own.
- **Any other harness** with no way to wake itself: say what you're
  waiting for (CI, a requested review) and end the turn. Pick the loop up at
  that step when the Owner says it has landed.

## The hook

The plugin's `PostToolUse` hook starts this loop after a call that may
have opened a PR: confirm a new PR exists first (reference.md "The hook").
