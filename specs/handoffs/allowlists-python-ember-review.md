Today `make install` (and uninstall, status, dry-run) runs the allowlist installer, `agents/lib/allowlists.sh`: 1,964 lines of bash that spawn jq about 27 times per run. `make -C agents test-allowlists` runs it 136 times, 3,604 jq processes, and is the slowest spawn-heavy test left: 27s on Linux, 68s on macOS CI (57s since GaryRudolph/public#161 runs targets in parallel).

This ports it to one Python program, `agents/lib/allowlists.py` (3.9+, stdlib only), with nothing about what it writes changed. `allowlists.sh` becomes a 19-line wrapper, so the Makefile and every test call it unchanged. The rules stay in `allowlist.jq`: one jq run per invocation renders every target from the meta-source.

## Before and after

| `test-allowlists` | Before | After |
| --- | --- | --- |
| Linux (this runner) | 27.3s | 9.7s (7.9s on Python 3.9) |
| macOS CI | 68.2s serial, 57.5s parallel | MACOS_AFTER |
| jq processes, installer | 3,345 | 137 (one per run) |
| jq processes, whole test | 3,604 | 396 |
| Files written, stdout, exit codes | | byte-identical (differential run below) |

## Review guide

Review tier: [study] [security], because this rewrites the code that decides what Cursor and Gemini auto-approve.
Blast radius: the Owner's machines on the next `make install`; every write is backed up to `.history/` first, and output is byte-identical to the bash, so a revert is safe at any time.
Review time: ~45 min. It's one port and doesn't split; the differential evidence below is what lets the flows be checked rather than studied.

1. [study] [`allowlists.py`](LINK_PY), "The meta-source renders": every render comes from `allowlist.jq` through one jq run; a failed stage reruns alone so jq prints its own error
2. [study] same file, "JSON, as jq reads, compares and prints it": `jq_dump`, `unique`, `-`, `+`, `*` match jq (escapes, key order, number literals, type order)
3. [check] same file, `Installer`: each method is the bash function of the same name; errexit paths raise, checked paths catch (module docstring, last paragraph)
4. [check] [`allowlists.sh`](LINK_SH): the wrapper imports the module so Python reuses its bytecode; the lib dir goes last on `sys.path`, under `-I`
5. [skim] [`allowlist.jq`](LINK_JQ), [`Makefile`](LINK_MK), [`README.md`](LINK_RM), [`triage.yaml`](LINK_TR): name allowlists.py; README states the python3 3.9 / jq 1.6 floors

## Validation

- `make -C agents test-allowlists test-claude-dirs test-roundtrip`: pass, unchanged tests, on Python 3.15 and 3.9.25.
- `make -C agents -j4 -O validate test`: pass (43s), after merging main.
- Differential: every installer call in `allowlists-test.sh` (148) and 73 extra edge cases (numbers and unicode in passthrough, a symlinked `~/.cursor`, restore variants, usage, malformed live files and sidecars, missing or empty meta, dual pass, Claude cleanup with a peer) ran the old bash and the new code from the same snapshot. Stdout, exit status, and every file's bytes and mode matched, except: T16 (two concurrent installs; the harness races itself, the plain test passes), the usage line's `$0`, and stderr for a malformed sidecar, where jq said `jq: error (at <file>:1): Cannot index string with string ("allow")` and the port says `jq: error: Cannot index string with "allow"`.
- `ruff check` (E, W, F, UP, B, SIM, I, C4, RUF) and `ruff format` at py39, 88 columns: clean.

## Rollback

Revert the PR. No file format changes, so nothing on disk needs undoing.

<details open><summary>[study] details</summary>

- jq vs Python: I kept `allowlist.jq` as the single source rather than porting its functions with a parity test. The rules are security policy shared with `org/render.sh` and the scout; a second copy drifts in ways a fixture test catches only partly (Oniguruma's `\s` isn't Python's), and one jq run per invocation costs about 2% of the old process count. The combined run wraps each stage in `try ... catch`, so it fails exactly where one of the old per-stage runs would have.
- Output matches `jq -S` and `jq` (insertion order, for `settings.json`) byte for byte: only `"`, `\`, U+0000 to U+001F and U+007F escaped, numbers kept as their literal in decNumber form (`1.50`, `1E+2`), as jq 1.7+ prints them. jq 1.6 reprints numbers as doubles, so a passthrough number like `1.50` could differ from what jq 1.6 wrote.
- `find` on a symlinked start dir lists nothing (find -P); ported as is, see follow-ups.

</details>

<details><summary>[check] details</summary>

- Performance: compiling the 2,500-line module cost ~35ms a run, so the wrapper imports it (cached in the gitignored `lib/__pycache__/`); typing, dataclasses and tempfile aren't imported at runtime. A run is ~50ms.
- Signals: the bash's `trap release_lock EXIT INT TERM` released the lock and then carried on. The port releases it on the way out of Ctrl-C or SIGTERM and stops; the closest Python equivalent, noted in case it matters.
- Gemini rule text is printed by jq (`gemini_allow_regex | tojson`), so the TOML is jq's bytes as before.

</details>

## Follow-ups (bash behavior ported as is, not fixed here)

- `make diff-allowlists` prints `settings.json ~ differs (<org> entries to remove)`, the org where it means the count.
- A symlinked `~/.cursor` (or `.history/`) hides every sidecar and backup from the installer, as `find` doesn't follow a start-point link.
- `make uninstall` with no terminal and `REMOVE_HISTORY` unset exits 1: `/dev/tty` passes the access check but can't be opened.
- The usage text says `WIN_HOME=""` disables the dual pass; under WSL it's detected again.
- GaryRudolph/public#158 (draft, Grok Build) rewrites `allowlists.sh` by +508/-223. Whichever merges second carries the other's change; if this goes first, #158's installer changes need porting to `allowlists.py`.

Assisted-by: Claude Code
