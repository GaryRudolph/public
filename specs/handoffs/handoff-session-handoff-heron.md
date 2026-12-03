# Handoff: session per PR, cards, session lifetime (heron)

Branch: `claude/friendly-mendel-2y7e87` (assigned by the runner).

## Done (PR A)

- plan-execution.md: fifth mode `a session per PR` (ladder rule 2, rules renumbered 3-7), "Pick the way" rewritten (sessions first on a runner, card `tldr` + Options, done-or-queued check, baton pass), new "Session lifetime and context", Driver fit parent figures.
- core.md "Queue sessions", "Save before you wait", "Say where a session stands" (merge = acknowledgement for archiving); cursor rule regenerated.
- personal-plan-tag-tiers, personal-plan-model-tiers, personal-plan-orchestrate (kickoff fit check, Claude Code adapter card tldr), personal-ship-pr (watch handoff, step 5 early baton, merge close-out and archive), personal-review-walk, personal-merge-train, codebase-review.md wording.
- card_guard.py: a card's `tldr` must name its model; tests added.
- specs/session-queuing.md: "History review, 2026-12".

## Pending

- PR B (stateless orchestrate parent, phase-split skill), PR C (`plan_state.py next`, `wave_end.py`), PR D (Sonnet parent with `parent` escape hatch, set digest artifact, merge-train coordinator): start B and C as `create_session` children after this PR merges, D after C, on the Owner's yes. Details in `plan-session-handoff-heron.md`.
- Follow-up card: measure and cut the ~100k new-session floor.
- Draft reply to Karl, in the Owner's voice, in chat.

## Decisions

- Owner, 2026-12-03: children first; Sonnet parent after C with an escape hatch; long waits are normal; unattended start and end; bookkeeping may live in an artifact.

## Gotchas

- A dependent's prompt rides in its prerequisites' `Then start:` blocks; two prerequisites finishing together check `list_sessions` for the title first.
