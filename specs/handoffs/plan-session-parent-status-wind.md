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

s1 done except the detach check (2026-12-01). Probe: a card started from
this session.

- A card-started child is not a child to any list tool: CCR
  `list_sessions children: true` and desktop `ccd_session_mgmt
  list_sessions` both cover only `create_session` / `start_session`
  children, and neither returned the probe. Its CCR `lineage.depth` is 0.
- The child does know its parent: CCR `get_session` (no id) returns
  `client_metadata.suggestedFromSessionId` = the session that queued the
  card. The parent can read the same field with `get_session <child>`.
- Child-to-parent `send_message` works and wakes the parent (arrived in
  about a second).
- Rows from `list_sessions` carry no `client_metadata`, so a parent can't
  find its children by scanning; it only learns them from pings.

Design change from s1: the child pings at start too (`child <id>
started`), and the parent keeps the list of child ids it has heard from
(in its plan or handoff where it has one, else the conversation). Its
re-check calls `get_session` on each: archived, or title starting 🏁,
counts as clear. Children from `create_session` / `start_session` are also
listed directly.

Detach (UI, tested 2026-12-01): the child's `client_metadata` gains
`detachedFromParentAt` (timestamp) and `displayParentSessionId: ""`;
`suggestedFromSessionId` is unchanged. So a plain `recheck` spots detached
children on its own.

A child's current parent: `displayParentSessionId` when the key is
present (empty means none), else `suggestedFromSessionId`. The child reads
this before each ping; the parent drops any known child whose current
parent isn't itself.

s1 done. s2 and s3 done: core.md, personal-ship-pr Status, Cursor rule regenerated, validate and test green.
