Incremental review of `main` from fe5a3fe to 0dcb5e6 (65 commits, 16,678 changed lines, in three path slices), following r1. Register: `2026-11-28-r2-incremental-findings.md`.

## Review guide

Review tier: [skim], records only; the decisions below are the reading.
Verdict: 1 high, 5 medium, 10 low, 4 info; 5 decisions for you. r1's fixes held: 18 fixed, 6 decided, 2 still open.
Review time: ~6 min

## Decisions for you

Owner's calls on 2026-11-29 (#110): r2.f10 accepted, the strip is intended, since those accounts sync their own managed settings through their own plugins; r2.f11 decided, drop the byte-for-byte claim; r2.f1, r2.f2 and r2.f3 go to remediation; r2.f12 decided on 2026-11-30: Gemini allows stay exact, and the scout is fixed to match.

1. **r2.f10 Claude rules outside Lolay.** Now: `make install` strips this repo's Claude Code rules from `~/.claude-agerpoint` and `~/.claude-ussander`, whose accounts get no managed settings, so those sessions have no `rm -rf /` or `sudo` deny. Proposed: managed settings reach every routed account. Options: paste into those orgs (recommended where you admin them), keep a local render for unmanaged dirs, or accept and document.
2. **r2.f11 `agents/lib/` and the bok.** Now: AGENTS.md says byte for byte, port both ways; #98 says not ported, and #102 made the two behave differently. Options: declare the fork and name what's still ported (recommended), or list the pending ports.
3. **r2.f15 Cursor CLI exact match.** Now: `Shell(git:log)` grants, and nobody has checked it's exact. Options: run the README's Mac test (recommended, about 5 minutes), or withhold risky Cursor CLI allows until then.
4. **r2.f16 Doctor in CI.** Now: triage isn't installed in CI and the skip dodges the `SKIP:` guard. Options: install it (recommended), or call it workstation-only.
5. **r2.f7 Review PR opening.** Now: codebase-review.md says the review PR waits "as any PR does"; core.md opens drafts unasked. Options: name it an exception with its reason (recommended), or open it as a draft.

## Fix now

- r2.f1 high: Cursor hook's preToolUse rewrite turns `cd build && rm -rf *` into `rm -rf *`, for every command
- r2.f2 medium: PR body guard denies a `grep` or commit message that mentions `gh pr create`
- r2.f3 medium: `preview.py stills` overwrites the source image in its own folder
- r2.f12 medium: allowlist scout writes Gemini allows as prefixes; the installer made them exact

## Since last review

Claude Code's allowlist moved from the local installer to org managed settings (#100, #102), and the installer now loops over `CLAUDE_CONFIG_DIRS`. CI landed on Ubuntu and macOS, required by a ruleset. New skills: `personal-ship-pr`, `personal-review-walk`, `personal-media-preview`, `personal-my-voice`. `origin.py` and `shell_scan.py` became shared helpers inside `personal`.

Before, at fe5a3fe:

```mermaid
flowchart LR
  meta["agents/allowlists<br/>personal.json"] --> inst["make install"]
  inst --> claude["~/.claude only"]
  inst --> cursor["Cursor CLI, IDE"]
  inst --> gemini["Gemini"]
```

After, at 0dcb5e6:

```mermaid
flowchart LR
  meta["agents/allowlists<br/>personal.json"] --> inst["make install"]
  meta --> org["agents/org render<br/>issue + paste"]
  org --> lolay["Lolay org managed settings"]
  lolay --> cl["~/.claude-lolay"]
  inst -. "strips old rules" .-> dirs["every CLAUDE_CONFIG_DIRS dir<br/>agerpoint, ussander: nothing (r2.f10)"]
  inst --> cursor["Cursor CLI exact, IDE prefix"]
  inst --> gemini["Gemini exact"]
```

## Rules changed

- Proposed, `AGENTS.md`: "A fix to logic with a sibling copy lands in every copy in the same PR, or the review guide says why not: the allowlist render in `agents/lib/` and the scout's `render.py`, PR-command detection in `pr_body_guard.py` and `ship_pr_hook.py`, the two secrets kits." Four findings in this review (r2.f12, r2.f13, r2.f18, r2.f19).
- Proposed, design: hooks that parse shell commands share one tested scanner. Command-parsing gaps in hooks are now in both reviews (r1.f7, r1.f8, r2.f1, r2.f2, r2.f18).

<details>
<summary>Fix review</summary>

| Finding | Was | Now | By |
| --- | --- | --- | --- |
| r1.f1 | open | fixed | #98, #100, #102, #103 |
| r1.f2 | open | fixed | #90 |
| r1.f3 | open | fixed | #95 |
| r1.f4 | open | fixed | #98, #103; Cursor IDE prefix accepted 2026-11-23 |
| r1.f5 | open | fixed | #94 |
| r1.f6 | open | fixed | #89 |
| r1.f7 | open | fixed | #92 |
| r1.f8 | open | fixed | #93, #96 |
| r1.f9 | open | decided | #98, named tools |
| r1.f10 | open | decided | #95, doctor on runners only |
| r1.f11 | open | fixed | #90 |
| r1.f12 | open | fixed | #90 |
| r1.f13 | open | fixed | #90 |
| r1.f14 | open | open | no claim; reproduced at 0dcb5e6 |
| r1.f15 | open | fixed | #95 |
| r1.f16 | open | decided | #93, gate on the limit |
| r1.f17 | open | decided | #97, `CLAUDE_CONFIG_DIRS` |
| r1.f18 | open | decided | #52, #54, CI required |
| r1.f19 | open | open | no claim; CI covers it, local runs still skip |
| r1.f20 | open | fixed | #95 |
| r1.f21 | open | fixed | #53, #54 |
| r1.f22 | open | decided | #95, `triage.yaml` and `doctor` |
| r1.f23 | open | fixed | #95 |
| r1.f24 | open | fixed | #95 |
| r1.f25 | open | fixed | #91 |
| r1.f26 | open | fixed | #48 |

All 24 fix claims were read and removed.

</details>

<details>
<summary>Details by dimension</summary>

**Correctness**, one reviewer per slice at xhigh, given each slice's diff: r2.f1 to r2.f9. Low: r2.f4 scout replaces an unparseable settings file with its own allow; r2.f5 `secrets-sync` false "not a deploy environment" from SIGPIPE under `pipefail`; r2.f6 `secrets-sync` stores `\n` differently for plain and `@estate` values; r2.f8 media.md asks for PNG on diagrams, the skill only makes JPEG; r2.f9 plan-execution.md says `create_session` can't set effort.

**Drift**, whole range: r2.f10 to r2.f14. Low: r2.f13 the Cursor hook's header still describes a Claude Code render. Info: r2.f14 plugins/README.md says `make validate` runs before every push.

**Tests**, whole range: r2.f15 to r2.f17. `make -C agents validate test` passes at 0dcb5e6; all 31 test files are wired in. Info: r2.f17 T41's Gemini check can't fail since #103.

**Duplication**, whole range: r2.f18 to r2.f20. Low: r2.f18 `ship_pr_hook.py` kept #109's bug. Info: r2.f19 estate `check.sh` lacks `core.quotePath=false`; r2.f20 a duplicate `is_shallow`.

**Verifier** dropped 5 of 25: the PR hooks' narrow command-start regex (a quality guard; agents don't wrap `gh pr create`), `origin.py`'s unused CLI modes, the untested `by_workflow` wiring (wired correctly), `CI=true` on a workstation (still needs a trusted GitHub origin), and a `test-extensions` failure from concurrent runs.

</details>

Previously accepted: none by ID before this review; r2.f10 accepted during it. r1.f4's leftover, the Cursor IDE `terminalAllowlist` prefix, is accepted per `agents/allowlists/README.md:51-56`.

Assisted-by: Claude Code
