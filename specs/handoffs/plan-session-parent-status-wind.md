# Parent sessions stay 📌 until their children are done

## Context

A session that spawned child sessions reports 🏁 (archivable) once its own
work is done, but archiving it orphans the children. The Owner holds such
parents until the children finish or are detached. The status should say
that: a parent with open children is 📌, and it flips itself to 🏁 when the
last child clears.

## Rule

Done and archivable gains one condition: every child session this session
started is 🏁 (its title or status line), archived, or detached. Cards not
yet started don't count. Otherwise the line is
`📌 **Done, not archivable:** N child sessions open (<titles>)`.

Re-check triggers:

- A child that reaches 🏁 and has a parent sends the parent one message
  (`send_message`, e.g. `child <id> done`). The parent re-lists its
  children and retitles itself if none are open. A child that was detached
  and pings anyway is harmless: it no longer appears in the parent's list.
- Any other wake of the parent re-runs the same check.
- Detaching the last open child wakes nobody (no event reaches either
  session). The Owner did the detach, so the Owner archives the parent or
  says "recheck". Documented, not automated.

Archive order: children first, then the parent (already the Owner's habit).

No polling, no check-ins: pings and wakes only.

## Resumed work clears the done flag

A session titled 🏁, 📌, ✅, ❓ or 🛑 that starts new work (a follow-up
ask, a PR event that needs a fix, a resumed step) retitles itself 🔄 with
the new work's subject before its first tool call, not at the end of the
turn. The old title text goes too ("m2.s3 and follow-ups merged" is stale
once PR 57 is being driven). A child that leaves 🏁 for 🔄 also pings its
parent (`child <id> resumed`), so a parent already flipped to 🏁 drops back
to 📌.

## Steps

- s1 [deep] Verify mechanics in a scratch cloud session: does a session
  started from a `spawn_task` card show up under `list_sessions
  children: true` / carry `parent_session_id`? Does a detached child drop
  out? Can the child read its own parent id (`get_session`)? Outcome
  decides whether the rule keys on `create_session` children only or on
  cards too.
- s2 [exec] Edit `plugins/personal/skills/personal-standards/core.md`
  ("Say where a session stands") and
  `plugins/personal/skills/personal-ship-pr/SKILL.md` (Status: table row
  for 📌, the done-and-archivable list, a short "Child sessions" para with
  the ping and re-check). Add the child ping to the child side of the same
  section (on reaching 🏁, and on leaving it). Add the "retitle 🔄 before
  the first tool call" rule to both.
- s3 [fast] `make -C agents cursor-core-rule`, then
  `make -C agents validate test`.

## Verification

`make -C agents validate test` green; manual run: parent with two cards,
finish one (parent stays 📌 with 1 open), finish the other (parent wakes on
ping and retitles 🏁), resume a finished child (it retitles 🔄 first, parent
drops to 📌), detach-only case documented.

## Status

s1 in progress. Findings so far (2026-12-01):

- CCR `list_sessions` rows carry no `parent_session_id`, even for the
  card-started Nowline children nested in the sidebar.
- CCR `get_session` (self) returns `lineage: {depth, limit}`; a child
  should show depth 1. Unconfirmed whether it names the parent.
- Desktop `ccd_session_mgmt` tools: `list_sessions` lists sessions this
  session started with `start_session`; `detach_session` moves one to top
  level; `get_session` self shows no parent field.
- Open: do `spawn_task` cards count as started children, and can a child
  find its parent id to ping it. Probe: a throwaway card from this session.
