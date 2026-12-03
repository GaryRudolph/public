CI takes 5 to 8 minutes, set by the macOS leg. Nearly all of it is `make -C agents validate test`, which runs 23 independent test targets one after another. One file, `test_orchestrate_gate.py`, takes about 60s on Linux (103s on macOS) because it starts a fresh Python interpreter for each of 671 guard cases.

This PR runs the targets in parallel in CI and calls the guards in-process in that test. Locally (Linux, 5 cores) the suite went from 198s to 46s.

## Before and after

| | Before | After |
| --- | --- | --- |
| CI test step | `make -C agents validate test`, serial | `make -j<cores>` (`--output-sync=target` where make supports it) |
| `blocks-test.sh` cleanup | `rm -rf agents/build` (every test's sandbox) | `rm -rf agents/build/test` (its own) |
| `test-blocks` prerequisite | `clean-test` (also wipes `agents/build`) | none |
| Guard tests | 671 `python3 -I <guard>.py` spawns | `deny_reason()` in-process, plus 6 spawned runs for the stdin/stdout contract |
| `shell_scan.deadline()` | arms SIGALRM, never disarms (the hook exits) | context manager, disarms on exit |
| Local suite, serial / parallel | 198s / fails | 155s / 46s |

## Review guide

Review tier: [check] [security]
Blast radius: CI and the orchestrate kit's two Bash guards (deny-list hooks for plan workers and reviewers). Deny messages and decisions are unchanged; a revert is clean.
Review time: about 5 minutes.

Reading order:

1. [`worker_guard.py`](https://github.com/GaryRudolph/public/compare/main...claude/charming-wozniak-6pwe47#diff-af17f57c859f67533a569400b84e64283867d3e13adbbb53f2976193add54dde), [`reviewer_guard.py`](https://github.com/GaryRudolph/public/compare/main...claude/charming-wozniak-6pwe47#diff-dfcd569812da7715f2bc11ce3c6de8a387f92e7fbc061f1c3bd867b2a1115528): `deny_reason()` returns the same message `main()` printed before, and a timeout still denies.
2. [`shell_scan.py`](https://github.com/GaryRudolph/public/compare/main...claude/charming-wozniak-6pwe47#diff-8bbb46da613ab55a376f06ce991400678f97f1ad384c1ec96514f6711d15a717): the alarm is armed for exactly the analysis and the old handler restored.
3. [`test_orchestrate_gate.py`](https://github.com/GaryRudolph/public/compare/main...claude/charming-wozniak-6pwe47#diff-312af61b60ef915310247d49c3c4209ee3688011f7e35e678e469baf445ca69e): every case still goes through `guard_bash`, and the spawned runs agree with the in-process ones.
4. [`blocks-test.sh`](https://github.com/GaryRudolph/public/compare/main...claude/charming-wozniak-6pwe47#diff-da8f4745ea7c77f2f4634cd7e269e1e39d307919ed75ef89accb6470606fa1f1), [`agents/Makefile`](https://github.com/GaryRudolph/public/compare/main...claude/charming-wozniak-6pwe47#diff-f636515ed16c6c062d2e31157b8ff5e38dd1fb03ce19f1dcc0cf5c4441b9d4ee): no test target now deletes another's sandbox (each already clears its own `build/<name>`).
5. [`ci.yml`](https://github.com/GaryRudolph/public/compare/main...claude/charming-wozniak-6pwe47#diff-b803fcb7f17ed9235f1e5cb1fcd2f5d3b2838429d4368ae4c57ce4436577f03f): the `--output-sync` probe falls back cleanly on macOS's make 3.81.

## Validation

- `make -C agents validate test` serial: pass, 155s (was 198s).
- `make -C agents -j5 --output-sync=target validate test`: pass three times in a row, 46 to 47s.
- Without the `blocks-test.sh` fix, `-j5` failed every time (extensions, hooks, allowlists lost their sandboxes).
- Mutation check: with `worker_guard.deny_reason` forced to allow, 5 gate test cases fail.
- `test-media-preview` printed SKIP locally (no ffmpeg on the runner); CI installs it.
- macOS with make 3.81: not run locally; CI covers it.

## Rollback

Revert the PR. Nothing persists.

<details>
<summary>[check] Guards, gate test, parallel CI</summary>

The guards' decisions are untouched: the regex and scanning code is the same, only the entry point moved. `worker_guard.main()` still fails open on any exception; `reviewer_guard.main()` still fails open on non-JSON input. The six spawned runs check that a deny, an allow and a non-matching agent behave identically through stdin and stdout.

`deadline()` had one caller per guard and no other users in the repo.

The other spawn-heavy test, `test-allowlists` (3,604 `jq` calls, 71s on macOS), is left alone: with `-j` it isn't the critical path yet.
</details>

Assisted-by: Claude Code

https://claude.ai/code/session_01BNKwNZ14ShSyw6zHxLqh6B
