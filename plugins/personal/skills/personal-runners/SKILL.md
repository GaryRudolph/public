---
name: personal-runners
description: >-
  Picks the runner for a task: the project's environment setting, unless the
  work needs a special pool. Use for "which runner", "run this on a Mac",
  and before Mac, Android, GIS, GPU, Apple Intelligence or Docker-on-Mac
  work.
---

# personal-runners

## Default

The default, and the fallback when in doubt, is the runner the project's
environment setting names (outside a project, the one the session is on).
That setting also settles `claude-linux` against `gcp-linux` wherever either
would do. Leave it only for a need in the table that it can't meet.

## Runners

| Runner | Pool id | Use it for |
| --- | --- | --- |
| `claude-linux` | none, Anthropic's cloud | Anthropic's default cloud environment |
| `gcp-linux` | `ccpool_019hWqruGbnPd7oDkJPgzyzV` | generic Linux with the latest toolchains |
| `gcp-linux-gpu` | `ccpool_0118xyNMspf6ztMCeChHoyML` | machine learning that needs a full Blackwell GPU |
| `gcp-3d-gpu` | `ccpool_016YUXb1gBFKw3edZTm6RcPv` | 3D work that needs a full Blackwell GPU |
| `gcp-android` | `ccpool_01UvfbUx31L94r2a2q69p6Wk` | Android development |
| `gcp-gis` | `ccpool_01NLe3Z71nW8mdZ2V8wP2yFJ` | GIS tools, no GPU (to be deprecated) |
| `mac-vm-gary` | `ccpool_01RyCrdg15DhJ1noNduJUkzo` | Mac development; the default Mac |
| `mac-host-gary` | `ccpool_01KZj1rEJxGp6o9ifkkdbHYt` | Mac work that needs the host: Apple Intelligence or Docker |

The `-gary` pools are for GitHub user `GaryRudolph`'s own work only: never
name one for anyone else.

## When the work needs another runner

1. Do the parts this runner can do, then commit and push them.
2. Tell the Owner which runner, its pool id, and the need this one can't
   meet.
3. Hand over the rest as
   [session-handover.md](../personal-standards/standards/session-handover.md)
   "Handing work to another session" says (tier, header, printed prompt),
   naming the runner and the pushed branch in the prompt.

Start that session yourself only where the harness can put it on that pool.
A project can't start work on a self-hosted pool other than its own, so
there, print the prompt for the Owner.
