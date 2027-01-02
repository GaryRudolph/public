# r2 incremental review: findings

- Kind: incremental
- Range: fe5a3fe6ad0598c5d76a0673e49c72ef76099a45..0dcb5e6de6d25652fa59c6d3907d3b46c9e013d8
- Repo: garyrudolph/public
- Follows: r1
- Slices: 1 agents/, plugins/workstation/, dotfiles/, macos-launchers/, setup/, .github/, root files (6,552 lines); 2 personal-secrets, personal-ship-pr, personal-repo-baseline, personal-review-guide, personal-release, plugins/personal/scripts/, hooks/, tests/ (4,342); 3 personal-standards, plan-orchestrate, plan-model-tiers, plan-tag-tiers, codebase-review, review-walk, media-preview, my-voice, handoff, plugins/personal/cursor/, plugins/README.md, specs/ less specs/reviews/, howtos/ (5,267); left out: specs/reviews/ (517, r1's record and fix claims, read by the fix review)
- Reviewers: correctness, one fresh reviewer per slice given `git diff <from>..<to> -- <slice paths>` (the reference's slice fallback, not `/code-review`), level xhigh from `[study]` commits with `[security]` tags; drift, tests and duplication across the whole range; a fix reviewer for r1's 26 open findings; Opus, xhigh; floor low
- Verifier: dropped 5 of 25 after merging duplicates (the PR hooks' narrow command-start regex, `origin.py`'s unused `--repo`/`--json` modes, the untested `by_workflow` wiring, `CI=true` on a workstation, and a `test-extensions` failure that came from concurrent runs); lowered six severities and narrowed two findings
- Accepted, not raised again: r2.f10 (Owner, 2026-11-29). r1.f4's leftover, Cursor IDE `terminalAllowlist` staying prefix, was accepted by the Owner on 2026-11-23 and is recorded in r1.f4's Resolution
- Tests: `make -C agents validate test` passes at 0dcb5e6, run alone; sops (twice) and gltfpack skip locally, and CI installs both

One class recurs four times here: a fix lands in one copy of shared logic and not in its sibling (r2.f12, r2.f13, r2.f18, r2.f19). The summary proposes a rule for it.

## correctness

### r2.f1 - Cursor denylist hook's preToolUse rewrite drops `cd X &&` and env prefixes from every Shell command

- Severity: high
- Dimension: correctness
- Kind: fix
- Location: `agents/cursor/hooks/enforce-denylist.sh:136-185, 229-244` at 0dcb5e6; registered as preToolUse in `agents/lib/hooks.sh:242`
- Evidence: `rewrite_for_allowlist` always runs `strip_leading_env`, then `strip_leading_cd` (`rest="${s#*&& }"`, which cuts everything up to the first `&& `), then `strip_leading_env` again. When none of the venv, python or ruff patterns match it still returns the stripped string (`printf '%s' "$s"` at 185). The Shell branch emits `{updated_input: {command: $new}}` whenever the result differs from the original. So the rewrite reaches every command, not only pytest and ruff: the `cd` that scoped a command and the env it needed are dropped. The code predates the range (#6), but the range rewrote this file for r1.f7 and updated its header. T15 and T16 in `hooks-test.sh` test only the beforeShellExecution path, and `--self-test` checks only two pytest/ruff rewrites.
- Verified: piped Shell preToolUse JSON into the real hook with an empty HOME. `cd build && rm -rf *` returned `{"updated_input":{"command":"rm -rf *"}}`; `NODE_ENV=production npm run build` returned `npm run build`; `cd web; npm ci && npm test` returned `npm test`; `git status` returned `{}`. If Cursor applies `updated_input`, as the hook assumes, `rm -rf *` runs in the workspace root.
- Recommendation: rewrite only when a venv or interpreter pattern matched and `command_is_argv_safe` passes; otherwise return `{}`. Keep the `cd` (rewrite only the interpreter path), or skip the rewrite when a `cd` or env prefix is present. Add preToolUse cases to T16: `cd x && rm -rf *` and `FOO=1 make build` come back unchanged, and the pytest/ruff rewrites still work.
- Status: fixed
- Resolution: #113 (9360c49); the hook returns `{}` for `cd build && rm -rf *` at f7d5e24, `make -C agents test-hooks` passes. Read by r5

### r2.f2 - PR body guard denies commands that only mention `gh pr create` or `gh api …/pulls` inside quotes

- Severity: medium
- Dimension: correctness
- Kind: fix
- Location: `plugins/personal/skills/personal-review-guide/scripts/pr_body_guard.py:37-39, 182-189` at 0dcb5e6
- Evidence: `START` treats any `;`, `&`, `|`, `(`, backtick or newline as a command start, and `decide()` runs `GH_PR_CREATE.finditer` and `GH_API.finditer` over the raw text without tracking quotes. A separator inside a quoted argument therefore starts a "real" `gh pr create`; the body it checks is the whole command, which has no review guide, so the call is denied. #109 made `command_end` quote-aware, but not the search for where a command starts. The behavior predates the range: fe5a3fe and #108 deny the same commands.
- Verified: piped PreToolUse JSON into the real hook; all denied: `grep -rn "gh api\|gh pr create" plugins/`, `rg -n "(gh pr create|gh api)" .`, `git commit -m "Guard PR bodies; gh pr create needs a review guide"`, `echo "a & gh api repos/o/r/pulls -f title=x"`. The guard also denied the verifier's own grep in this session. Agents in this repo grep for and write commit messages about exactly these strings, and the deny sends them off to write a review guide for a PR they aren't opening.
- Recommendation: find command starts with the same quote and `$( )` state machine `command_end` uses, and accept a `gh` match only outside quotes. Add the four cases to `tests/test_pr_body_guard.py` as must-pass.
- Status: fixed
- Resolution: #114 (cebc05c); a grep and a commit message that mention `gh pr create` are allowed at f7d5e24. Read by r5

### r2.f3 - `preview.py stills` overwrites the source image when run in its folder

- Severity: medium
- Dimension: correctness
- Kind: fix
- Location: `plugins/personal/skills/personal-media-preview/scripts/preview.py:62-67, 144-146, 282, 316` at 0dcb5e6
- Evidence: the output path is `out_dir / f"{Path(src).stem}.jpg"` (67), `--dir` defaults to `"."` (316), and `_ffmpeg` always passes `-y` (282). Run in the folder that holds `shot.jpg`, `preview.py stills shot.jpg` writes the preview over the source. SKILL.md:79-81 sends previews to the working directory, and `media.md` says originals are kept. Two sources with the same stem in different folders also collide on one output.
- Verified: a 3000x2000 `shot.jpg` (155 KB) became 2048x1366 and 112 KB after `preview.py stills shot.jpg`; `stills a/0001.png b/0001.png -d out` left only `out/0001.jpg`, and both fact lines named it.
- Recommendation: refuse, or add a suffix (`<stem>-preview.jpg`), when the output resolves to a source file, and refuse duplicate outputs in one run. Add a test that the source is unchanged.
- Status: fixed
- Resolution: #112 (66ded89); `preview.py:251-273` never writes over a source. Read by r5

### r2.f4 - Allowlist scout replaces an unparseable per-repo settings file with only its own allow

- Severity: low
- Dimension: correctness
- Kind: fix
- Location: `plugins/workstation/skills/personal-allowlist-scout/scripts/render.py:54-70, 112, 169, 210` at 0dcb5e6
- Evidence: `_load_json` returns `None` for anything its lenient pass can't parse (it strips only full-line `//` comments, so a trailing `// comment` fails), and each writer does `data = _load_json(path) or {}`, then atomically writes back only `{"permissions":{"allow":[token]}}`. The repo's denies, hooks and other keys are lost, with no backup and exit 0. Pre-range (ae6a0b5); the scout's version of r1.f12.
- Verified: a `.claude/settings.json` with a trailing `// pinned`, hooks and a deny; `render.py --harness claude "make test"` printed ok, exited 0 and left only `{"permissions":{"allow":["Bash(make test)"]}}`. Lowered to low: it needs a file that's already invalid JSON, which Claude Code wouldn't apply either, and git keeps the old text.
- Recommendation: tell missing or empty (start from `{}`) apart from present but unparseable; for the second, skip that harness with an error so the batch exits 1. Add a test.
- Status: open
- Resolution: no claim and no change: `render.py:60-76` still returns `None` for a file it can't parse, and 116 and 155 then start from `{}`. Read by r5

### r2.f5 - `secrets-sync` intermittently rejects a valid environment: `grep -q` under `pipefail`

- Severity: low
- Dimension: correctness
- Kind: fix
- Location: `plugins/personal/skills/personal-secrets/templates/single-repo/scripts/secrets.sh:82-87, 414`; same pattern at 275, at 0dcb5e6
- Evidence: `deploy_scopes | grep -qx "$env" || die "$env/ isn't a deploy environment …"` runs under `set -euo pipefail`. When `$env` isn't the last scope, `grep -q` exits on the match, the next `echo` gets SIGPIPE, `pipefail` fails the pipeline and sync dies with a false message. The CI template's deploy job calls it. Line 275 (`printf '%s\n' "$merged" | grep -q "^$k="`) has the same race on a large dotenv. The estate kit's `check.sh` added `has_line` for this hazard in the range; `secrets.sh` didn't get it.
- Verified: `deploy_scopes | grep -qx dev` with scopes dev, prod, staging failed 1 in 2000 runs for the verifier and 32 in 2000 for the reviewer; line 275 with a 22 KB dotenv failed 3 in 1000.
- Recommendation: capture the list first and match without a pipe (`case`, or `grep -qx <<<"$list"`), at 414 and 275. Add a test with a non-last environment.
- Status: fixed
- Resolution: #120 (f757365); `has_line` and `has_key` in `secrets.sh:42-43`. Read by r5

### r2.f6 - `secrets-sync` stores dotenv-escaped `\n` for plain values but real newlines for `@estate` values

- Severity: low
- Dimension: correctness
- Kind: fix
- Location: `plugins/personal/skills/personal-secrets/templates/single-repo/scripts/secrets.sh:428-444` at 0dcb5e6
- Evidence: plain values come from sops `--output-type dotenv`, which escapes each newline as the two characters `\n` (the kit's comment at 229 relies on this), and are written to `gcloud secrets versions add --data-file=-` byte for byte. `@estate` values come from `sops -d … --extract` (436), which prints real newlines. A multi-line secret such as a PEM key therefore lands in Secret Manager differently depending on where it's defined, and moving a key to `@estate` changes what the service reads.
- Verified: from the code and the kit's own comment; not reproduced, since sops isn't installed here and the download was blocked. The kit expects multi-line values (it has mask tests for them).
- Recommendation: unescape `\n` in plain values before writing (an awk `gsub`, not `printf '%b'`), or read every key with `--extract` like the `@estate` path. Test with a multi-line value.
- Status: fixed
- Resolution: #120 (f757365); `unescape_newlines` in `secrets.sh:51,462`. Read by r5

### r2.f7 - The codebase-review standard says the review PR waits for the Owner "as any PR does"; core.md now opens drafts unasked

- Severity: low
- Dimension: correctness
- Kind: decision
- Location: `plugins/personal/skills/personal-standards/standards/codebase-review.md:152-153`, `plugins/personal/skills/personal-codebase-review/SKILL.md:174-175`; the other side `plugins/personal/skills/personal-standards/core.md:49`, `standards/git.md:141` at 0dcb5e6
- Evidence: codebase-review.md says "Opening it waits for the Owner, as any PR does" and the skill's step 7 asks in a dialog. Since #83, core.md:49 says opening a draft "don't wait for me … open the draft unasked", and git.md:141 says the agent opens the draft without asking and runs `personal-ship-pr`. The reason given is now false, and an agent has two rules that disagree.
- Verified: read the four passages side by side.
- Recommendation: state the review PR as a deliberate exception with its reason (it lands only records, and the Owner reads the summary before it's public), or open it as a draft like any other and drop the ask from the skill. Recommended: the exception, since a review's findings are a sensor the Owner should read first.
- Status: fixed
- Resolution: #118 (0c26df1); the Owner chose drafts without asking, and the standard and skill say so. Read by r5

### r2.f8 - media.md wants PNG for diagrams and text screenshots; the preview skill only makes JPEG

- Severity: low
- Dimension: correctness
- Kind: fix
- Location: `plugins/personal/skills/personal-standards/standards/media.md:58-59`, `plugins/personal/skills/personal-media-preview/SKILL.md:27`, `scripts/preview.py:144-147` at 0dcb5e6
- Evidence: media.md: "PNG only when the image is a diagram or has text that compression would smear." SKILL.md: stills are JPEG, and it triggers on "screenshot". `make_still` always writes `.jpg` at quality 85 with no option.
- Verified: read the three passages; `stills` takes no format option (314-316).
- Recommendation: add a `--png` option and write the standard's exception into SKILL.md.
- Status: open
- Resolution: no claim and no change: `preview.py:271` always writes `.jpg`, and `media.md:58` still asks for PNG for diagrams and text. Read by r5

### r2.f9 - plan-execution.md says `create_session` can't set effort

- Severity: low
- Dimension: correctness
- Kind: fix
- Location: `plugins/personal/skills/personal-standards/standards/plan-execution.md:887-894` at 0dcb5e6
- Evidence: "Neither a card nor `create_session` can set effort, so the header names it and the session asks for it." Claude Code's remote `create_session` tool now takes `effort`, to be set when standing instructions ask for a level, and the tier table at 887-892 is such an instruction. Agents following the doc start sessions at the default effort.
- Verified: compared line 894 with the `create_session` tool schema in the reviewing session. An external fact, current as of 2026-11-28.
- Recommendation: pass `effort` from the tier table when the tool offers it, keeping the header line for cards, in line with core.md's "set every field it offers".
- Status: fixed
- Resolution: #119 (bce3e26); session-handover.md passes the tier's effort to `create_session`. Read by r5

## drift

### r2.f10 - `make install` strips Claude Code rules from config dirs whose accounts get no managed settings

- Severity: medium
- Dimension: drift
- Kind: decision
- Location: `agents/org/settings.json:6-11`, `agents/lib/allowlists.sh:224-226, 1752-1757, 1782`, `dotfiles/fish/conf.d/65-aliases.apps.fish:104-111`, `dotfiles/zshrc:229`, `plugins/workstation/skills/personal-allowlist-scout/scripts/scan.py:1172-1175`, `specs/agent-distribution.md:281-286`, `agents/runbook.md:201-221`, `agents/allowlists/README.md:45-46` at 0dcb5e6
- Evidence: since #100 and #102, Claude Code gets this allowlist only as org managed settings, and `make install` removes what it wrote before so "the managed settings are the one copy". `agents/org/settings.json` lists only Lolay. The exported `CLAUDE_CONFIG_DIRS` is `~/.claude-lolay:~/.claude-agerpoint:~/.claude-ussander`, and fish routes the last two to their own accounts. `cmd_install` runs `clear_claude_dir` over every dir, so the Agerpoint and US Sander dirs lose the denies (`rm -rf /`, `sudo`, `dd`, `mkfs`) and the named MCP allows with nothing in their place; the plugin has no deny hook to stand in. The scout adds the managed rules to every dir's set, so with `CLAUDE_MANAGED_SETTINGS` pointing at the Lolay render it reports commands as covered in sessions that will still prompt. Neither #100's nor #102's review guide mentions accounts outside Lolay.
- Verified: read the registry, the exports, the routing, the install loop and the scout's merge. Not reproduced against live accounts.
- Recommendation: options: (a) add the Agerpoint and US Sander orgs to `agents/org/settings.json` and paste there; (b) keep the local Claude render for config dirs whose account has no org entry; (c) accept it and write the gap into agent-distribution.md, runbook s6 and allowlists/README.md. Recommended: (a) where you administer the org, else (b) for that dir. In every case the scout should attach managed rules to the dirs they reach.
- Status: accepted
- Reason: intended. The Owner decided on 2026-11-29 that `make install` strips this repo's Claude Code rules from every listed config dir: the Agerpoint and US Sander accounts have, or will have, their own plugins and their own process for syncing managed settings into their organizations, so this repo's rules don't belong there. Don't raise it again unless that changes. The note goes into `specs/agent-distribution.md` and `agents/allowlists/README.md` with the r2.f11 fix.
- Resolution: Owner's call on #110, 2026-11-29

### r2.f11 - AGENTS.md says `agents/lib/` is byte for byte with the Agerpoint bok; the range forked it

- Severity: medium
- Dimension: drift
- Kind: decision
- Location: `AGENTS.md:14-16`, `specs/agent-distribution.md:271-272`, `agents/lib/allowlists.sh:9-13` at 0dcb5e6
- Evidence: AGENTS.md: "`agents/lib/` is shared byte for byte with the Agerpoint bok's `agents/lib/`, except `actions-check.py` … Port changes both ways." The range's guides disagree: #98 (e93966d) says "`agents/lib/` now differs from the Agerpoint bok. Not ported, per the walk"; #97 and #99 say to port. The range added `allowlist.jq` and `claude-dirs.sh`, and `allowlists.sh` now points at `agents/org/render.sh`, outside `agents/lib`. #102 removed the Claude Code render for every `ORG`, so a byte-for-byte port would drop Claude rules for `ORG=agerpoint` too, and the bok has no `agents/org/`. The walk that decided "nothing is ported" was removed before merge, so no spec records it.
- Verified: `git log --format=%B -1 e93966d | grep 'Not ported'`; `git log --format=%B -1 a243767 | grep 'same port'`; `git diff --name-status fe5a3fe..0dcb5e6 -- agents/lib | grep ^A`.
- Recommendation: options: (a) the lib has forked as of #98: say so in AGENTS.md and agent-distribution.md, and name what still gets ported; (b) it's still shared: list `allowlist.jq` and `claude-dirs.sh` as pending ports and decide how `ORG=agerpoint` gets Claude rules. Recommended: (a), since #102 already made the two diverge in behavior.
- Status: fixed
- Resolution: #113 (9360c49); no byte-for-byte claim about `agents/lib/` and the bok is left. Read by r5

### r2.f12 - Allowlist scout writes Gemini allows as prefixes; the installer made them exact for r1.f1

- Severity: medium
- Dimension: drift
- Kind: fix
- Location: `plugins/workstation/skills/personal-allowlist-scout/scripts/render.py:17-21, 233-268`, `reference.md:135` at 0dcb5e6; the installer's form is `agents/lib/allowlist.jq:57` (`gemini_allow_regex`), `agents/lib/allowlists.sh:1489-1492`
- Evidence: #103 (e8c8d32) moved the installer's Gemini allows to an exact `commandRegex`, so `git log` doesn't also approve `git log --output=<path>` (`agents/allowlists/README.md:49`), and taught `scan.py` to read that form (`gemini_exact_from_regex`). `render.py`'s Gemini writer wasn't changed: `_add_gemini` still appends `commandPrefix = "<segment>"`, its "already present" check reads only `commandPrefix`, and reference.md documents the prefix. An approved `make test` becomes a Gemini rule that approves `make test --eval=…`, the r1.f6 problem narrowed.
- Verified: `render.py --harness gemini --harness claude "git log"` wrote `Bash(git log)` (exact) and `commandPrefix = "git log"`.
- Recommendation: emit `commandRegex` from the same escaping as `gemini_allow_regex` (JSON-escape, RE2-escape, closing `"`), accept either form as present, update reference.md section 3, and add a render-then-scan test that `make test --eval=x` isn't covered.
- Status: fixed
- Resolution: #113 (9360c49); `render.py:293-364` writes the exact `commandRegex`. Read by r5

### r2.f13 - The Cursor denylist hook's header still says denies are rendered into `~/.claude/settings.json`

- Severity: low
- Dimension: drift
- Kind: fix
- Location: `agents/cursor/hooks/enforce-denylist.sh:16-21` at 0dcb5e6
- Evidence: the header says the denies reach Claude Code as `Bash(<entry>:*)` in `~/.claude/settings.json`. Since #102 the installer writes nothing for Claude Code (`allowlists.sh:9-13`); denies arrive through org managed settings, and only where those are pasted (r2.f10).
- Verified: read both headers.
- Recommendation: say the denies reach Claude Code through org managed settings, per org.
- Status: fixed
- Resolution: #113 (9360c49); the hook's header names the org managed settings. Read by r5

### r2.f14 - plugins/README.md says `make validate` runs before every push

- Severity: info
- Dimension: drift
- Kind: fix
- Location: `plugins/README.md:89` at 0dcb5e6
- Evidence: no pre-push hook or Makefile hook exists; CI (r1.f18) runs on PRs.
- Verified: searched for a pre-push hook and the Makefile wiring.
- Recommendation: say CI runs it on every PR.
- Status: fixed
- Resolution: #119 (bce3e26); no "every push" left in `plugins/README.md`. Read by r5

## tests

### r2.f15 - Cursor CLI allows now grant, and whether `Shell(<base>:<args>)` matches exactly is untested

- Severity: low
- Dimension: tests
- Kind: decision
- Location: `agents/allowlists/README.md:47, 98-100`, `agents/lib/allowlists.sh:29-39` at 0dcb5e6
- Evidence: before r1.f1's fix, the Cursor CLI allows were bare strings that matched nothing; they're now `Shell(git:log)` and so on, which do grant. The README lists "whether `Shell(git:log)` … match `git log` alone" as untested and needing a Mac test. If Cursor reads the args part as a prefix, `git log --output=…` and `git fetch --upload-pack=…` auto-run in Cursor CLI, the exposure r1.f4 closed elsewhere.
- Verified: a security question the repo can't settle; confirmed at its severity for the Owner.
- Recommendation: options: run the README's Mac test and record the result; or render no Cursor CLI allows for entries whose longer forms are dangerous until it's run. Recommended: run the test, about 5 minutes.
- Status: fixed (2026-12-03: the Cursor CLI target was removed when Cursor became Grok Build; `make install` now takes the `Shell()` rules back out of `~/.cursor/cli-config.json`, so the question no longer applies)

### r2.f16 - test-doctor's triage checks skip silently in CI, past CI's `SKIP:` guard

- Severity: low
- Dimension: tests
- Kind: decision
- Location: `agents/tests/test-doctor.sh:45-57`, `.github/workflows/ci.yml:8-10, 96-101` at 0dcb5e6
- Evidence: CI fails on lines matching `^SKIP:`, since a skip "proved nothing". test-doctor prints `  skip  triage not installed`, lowercase and indented, and CI never installs triage, so `make doctor`'s floor checks never run in CI. They do run on the Owner's Mac.
- Verified: read the test and the workflow; the grep doesn't match line 56.
- Recommendation: install triage in CI and print `SKIP:`, or record that the doctor half is workstation-only. Recommended: install it, so the floors are checked on both runners.
- Status: fixed
- Resolution: #118 (0c26df1); CI installs triage and `test-doctor.sh:58` prints `SKIP:`. Read by r5

### r2.f17 - T41's Gemini "no secret-reading allow" check can no longer fail

- Severity: info
- Dimension: tests
- Kind: fix
- Location: `agents/lib/allowlists-test.sh:1129, 1139, 1144` at 0dcb5e6
- Evidence: T41 greps the Gemini policy for `commandPrefix = "op read"`, but since #103 allows render as `commandRegex`, so the line can't fail for an allow. The meta check at 1134 still guards the shipped case.
- Verified: read the renderer (`allowlists.sh:1489-1492`) and the test.
- Recommendation: match the `commandRegex` form, as T23b and T23c do, and fix the comment at 1129.
- Status: fixed
- Resolution: #119 (bce3e26); T41 builds its line with `gemini_allow_regex`. Read by r5

## duplication

### r2.f18 - `ship_pr_hook.py` keeps the quoted-separator bug #109 fixed in the PR body guard

- Severity: low
- Dimension: duplication
- Kind: fix
- Location: `plugins/personal/skills/personal-ship-pr/scripts/ship_pr_hook.py:28-30, 48-57, 79-91` at 0dcb5e6; the fixed copy is `plugins/personal/skills/personal-review-guide/scripts/pr_body_guard.py:54-114`
- Evidence: both hooks share `START`, `strip_heredocs`, `PULLS_PATH`, `MCP_CREATE` and the `gh api` POST test. #109 gave the guard a quote-aware `command_end()`; the ship hook still captures arguments with `([^;&|\n]*)`, which stops at a `;`, `&` or `|` inside quotes. So a `--web` or `--dry-run` after a quoted separator is missed, and so is a `repos/o/r/pulls` path after the fields. Added in the range (#83).
- Verified: `gh pr create --title "a; b" --web` fires the ship context (wrong); `gh api -f title="x; y" -f body=z repos/o/r/pulls` is quiet (a PR was created); `grep -rn "gh api\|gh pr create" plugins/` fires. Lowered to low: the cost is an extra context message, which already tells the agent to check a PR exists, or a missed loop start on the rare `gh api` path.
- Recommendation: move PR-create detection (start scan, heredoc stripping, `command_end`, the `gh api` rules) into one module under `plugins/personal/scripts/` that both hooks load, the way `origin.py` is shared; fix r2.f2 there once. Port #109's cases into `test_ship_pr.py`.
- Status: fixed
- Resolution: #114 (cebc05c); both hooks load `plugins/personal/scripts/pr_create.py`. Read by r5

### r2.f19 - The estate secrets check lists paths without `core.quotePath=false`

- Severity: info
- Dimension: duplication
- Kind: fix
- Location: `plugins/personal/skills/personal-secrets/templates/secrets-repo/scripts/check.sh:78, 124, 132` at 0dcb5e6; the single-repo copy has it at `templates/single-repo/scripts/secrets.sh:300`
- Evidence: with git's default quoting, a non-ASCII name is C-quoted and matches neither `src/*` pattern in `check_pairing`. Pre-range. Secrets file names are repo and context names, ASCII in practice, so it doesn't happen today; kept because the fix is three flags.
- Verified: read both kits.
- Recommendation: add `-c core.quotePath=false` to the three listings.
- Status: fixed
- Resolution: #120 (f757365); `check.sh:68,114,122` pass `core.quotePath=false`. Read by r5

### r2.f20 - `review_log_facts.py` keeps a local `is_shallow` beside the one it now imports

- Severity: info
- Dimension: duplication
- Kind: fix
- Location: `plugins/personal/skills/personal-codebase-review/scripts/review_log_facts.py:112-133, 268, 303, 321-323` at 0dcb5e6; `plugins/personal/skills/personal-review-guide/scripts/review_facts.py:207-219`
- Evidence: the range added calls to `review_facts.is_shallow` at 321 and 323 beside the local copy used at 125, 268 and 303. The two are identical; no behavior differs.
- Verified: compared the functions. The reviewer's default-branch fallback disagreement was dropped: it needs no `origin/HEAD` plus both `origin/master` and a local `main`.
- Recommendation: delete the local copy and use `review_facts.is_shallow`.
- Status: fixed
- Resolution: #119 (bce3e26); the local `is_shallow` is gone. Read by r5
