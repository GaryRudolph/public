# Plan: Unattended run with sittings

Status: running, 2026-12-09 21:40 UTC. PR 1 merged at S1; PR 2 building. Next: S2. Owner: needed, 1 item to walk.
Run branch: `run/sittings`
Root: session_01ABC https://claude.ai/code/session_01ABC
Handle: heron
Budget: about $20 API-equiv. Spent ~$3 as of check-in 1 (root $1, children $2).
Optimize: unattended

## Goal

An untagged step is a sitting: the Owner's, with no tier. A fenced one is ignored:

```
#### s9 - Sitting S9: Not a step
State: done `deadbeef`
```

## Steps

### m1 - First stretch

#### s1 - [exec] Build the script (done)
State: done `a1b2c3d`, PR 1. Landed.

#### s2 - Sitting S1: Merge PR 1 (done)
State: done `b2c3d4e`, merged [#194](https://github.com/o/r/pull/194). Walk done.

Trigger: every other step in m1 is done. Unblocks: m2.

### m2 - Second stretch

#### s1 - [exec] Use the script
State: running subagent, since 22:00 UTC.

#### s2 - Sitting S2: Close
State: running root, since 23:30 UTC. Page: https://claude.ai/artifact/abc. Waits on [#195](https://github.com/o/r/pull/195).

Trigger: every other step in m2 is done. Unblocks: nothing.

## PRs

| # | PR | Branch | Base | Steps | Tier, risk | State | Driver |
|---|---|---|---|---|---|---|---|
| 1 | [#194](https://github.com/o/r/pull/194) | `feature/m1` | `main` | m1.s1 | `[check]` | merged | session_01DEF |
| 2 | [#195](https://github.com/o/r/pull/195) | `feature/m2` | `main` | m2.s1 | `[check]` | draft | session_01GHI |

Merge forecast (this repo: `Merge deploys: dev`):

- PR 1: Owner, at S1. Undo: revert the squash.
- PR 2: root. Undo: revert the squash.

## Decision log

None yet.

## Deviations

None yet.

## Check-in queue

None yet.
