# The root under the unattended profile

What a run's root (`personal-plan-orchestrate`) does when the plan's header
says `Optimize: unattended`. Read [SKILL.md](SKILL.md) "The profile" and
"Stretches and sittings" with it: they are the rules, and the sittings are
the plan's untagged steps. A plan without the line needs none of this, except a change that sets
it.

Contents: [At the start](#at-the-start) ·
[A milestone boundary](#a-milestone-boundary) · [A sitting](#a-sitting) ·
[What the file records](#what-the-file-records) ·
[Setting or clearing it](#setting-or-clearing-it)

## At the start

When the plan has a `Sitting S0` step that isn't `done`, open it now as a
sitting ([A sitting](#a-sitting), step 1 on: its page is
[SKILL.md](SKILL.md) "Preflight" and "Building a sitting") and start nothing
it `Unblocks:`. A resumed S0 that is `running` goes on from its page's ticks.
Everything else starts as usual.

## A milestone boundary

A boundary asks nothing. It runs
[the main review](../personal-plan-orchestrate/checkin.md#the-main-review),
writes the summary's items into the file where each already lives (the PR
rows, the queue, the Deviations, the `Budget:` line's spend), sends no message
and starts no walk. The queue keeps its items for the next planned sitting,
live checks included: queue those as
[`checkin.md`](../personal-plan-orchestrate/checkin.md#when) "When" says.
Status:
`Owner: not needed, next sitting S<n> (<trigger>)`, naming the next sitting
step that isn't `done` and its `Trigger:`.

## A sitting

A sitting comes due at its `Trigger:`, at "Nothing can start" (the next
sitting that isn't `done`, pulled forward), or at the run's end (the closing
sitting, before the closing PR). Then the root:

1. builds it with [SKILL.md](SKILL.md) "Building a sitting": the main review
   first when
   [that rule](../personal-plan-orchestrate/checkin.md#the-main-review) calls
   for one, then the items, the order and the page;
2. writes the page's link into the sitting's State line and the Status line:
   `Owner: needed, sitting S<n>: <d> decisions, <m> merges`;
3. sends the summary ([reference.md](reference.md#the-summary) "The summary")
   and runs [the walk](../personal-plan-orchestrate/checkin.md#the-walk) in
   the same turn. A `merge` item isn't a walk question there: its merge step
   on the page is;
4. reads the page's ticks at each wake, and restacks after each Owner merge
   ([`prs.md`](../personal-plan-orchestrate/prs.md#stacks) "Stacks"), as
   [SKILL.md](SKILL.md) "In a run" says. The walk's answers apply as
   [After the walk](../personal-plan-orchestrate/checkin.md#after-the-walk)
   says; the sitting ends as "Sitting steps" says.

A sitting holds back only what its `Unblocks:` names. Everything else keeps
running
([`waves.md`](../personal-plan-orchestrate/waves.md#what-can-start) "What can
start").

## What the file records

As [file.md](../personal-plan-orchestrate/file.md#after-each-event) "After
each event", for the events only the profile has:

| Event | The root writes |
| --- | --- |
| The gate decides a PR differently from its forecast | A Deviation naming the PR, the forecast and the gate's answer. The forecast stays |
| A milestone boundary under the profile | The summary's items in place, the `Budget:` line's spend, and `Owner: not needed, next sitting S<n> (<trigger>)` in `Status:`; no `Status: check-in`, no queue item moved ([A milestone boundary](#a-milestone-boundary)) |
| A sitting comes due | Its step `running root, since <time>` with the page's link, and `Owner: needed, sitting S<n>: <d> decisions, <m> merges` in `Status:` |
| The Owner ticks the page or answers the walk | Each answer as in [After the walk](../personal-plan-orchestrate/checkin.md#after-the-walk), and each Owner merge as the PR's row says `merged` |
| A sitting ends | Its step `done` with the run-branch commit and a line on what it did, the heading marked in the same edit; what was left goes to the next sitting's `Items:`. The closing sitting stays `running` while Owner items are open |

## Setting or clearing it

Setting or clearing `Optimize: unattended` is a change beside
[changes.md](../personal-plan-orchestrate/changes.md)'s four classes, handled
here rather than as a fifth class. It is reversible, so the root applies it
and never parks it, with a Decision log entry (`Undo: clear it`, or
`set it again`) and a Deviation. A `personal-plan-change` message names it in
its `Class:` slot (`the unattended profile (set)`), and
[the reply](../personal-plan-orchestrate/changes.md#the-reply) reads
`Classified as the unattended profile, set, written as <D<n>>.` The rules are
[SKILL.md](SKILL.md)'s; this section has only what the root writes.

- **Setting** writes the line after `Budget:`
  ([reference.md](reference.md#the-header-line) "The header line"), the
  `Merge forecast:` list for the PRs not yet merged
  ([reference.md](reference.md#the-merge-forecast) "The merge forecast"), a
  closing sitting as the last step of the last milestone, and S0 only when
  "Preflight" finds something outstanding, in the milestone running now with
  `Trigger:` the next wake ("Sitting steps"). It re-splits no PR already
  built. S0's items are for the Owner; the root runs none of them.
- **Clearing** deletes the line, the `Merge forecast:` list and every sitting
  step not started (the closing sitting included), so no step is left whose
  `Trigger:` can't fire. The Check-in queue's items and the `Items:` of the
  deleted sitting steps go to the next check-in's walk. A sitting whose page
  is open finishes first, then is deleted when done.
