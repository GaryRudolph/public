# r4 incremental review: findings

- Kind: incremental
- Range: 4c0c1cdea7af9ad201def0d6f05048d33494db11..f334cefab6cb58170b9e316da2c1e3ea73743fc2
- Repo: garyrudolph/public
- Follows: r3
- Scope: #198, #200, #199, #202, #203, #204, #205, #206, #207 (the solo-operating-model run's m4 PRs, plus #204 and #205). Fix review covers r3's findings only; r1/r2's fix claims and 0dcb5e6..e236150 stay with r3.f26
- Reviewers: correctness (/code-review xhigh --max-findings all; #206 is `[study]` `[security]`), drift, tests (with mutation runs), duplication; Opus, high. Verifier Opus, xhigh
- Verifier: dropped 13 of 35 (one more merged into r4.f21)
- Accepted, not raised again: r2.f10
- Tests: `make -C agents -j4 -O validate test` passes at f334cef; media-preview skips (no ffmpeg on the runner)

The r3 fixes landed at every line r3 listed, and four of them missed a sibling line r3 didn't list (r4.f2, r4.f11, r4.f12, r4.f21). r2 found the same class four times and proposed a rule; it recurs because a finding's Location is read as the whole fix. The summary should propose: a fix PR greps for the defect's pattern across the repo, not only the listed lines.

## Fix review of r3

The range fixed 24 of r3's 26 findings. r3's register is on the run branch, so these statuses are for the run's closing PR to write back there.

| Finding | Status at f334cef | Resolution |
| --- | --- | --- |
| r3.f1 | fixed | #207 (D57): core.md:63, plan-execution.md:54, session-handover.md:65 carve out Execute; residue at plan-tagging.md:121 is r4.f12 |
| r3.f2 | fixed | #199: `tier_facts`/`parse_tier` (merge_gate.py:418-484) match the key case-insensitively, skip fences, count every risk tag, refuse differing tiers; r3's three repros now refuse or read the risk tag |
| r3.f3 | fixed | #199: AUTH_STEMS, AUTH_CONTAINS and joined-word runs (merge_gate.py:114-123,242-248); r3's six paths hit `auth`; further misses are r4.f2 |
| r3.f4 | fixed | #198: personal-handoff/SKILL.md:26-27, core.md:60,79 |
| r3.f5 | open | #207 (D61) limited the three-mode table to tag-tiers on its own (plan-tagging.md:131), but its mapping of rules 3 and 4 to Execute contradicts personal-plan's Execute test; continued as r4.f7, which supersedes it |
| r3.f6 | fixed | #199: merge_gate.py:75-98; r3's nine paths each hit a class |
| r3.f7 | fixed | #199: test-orchestrate.sh:15-16 unconditional, orchestrate_check.py:193-195 errors on a missing gate; the whole-kit skip at :6 is r4.f21 |
| r3.f8 | fixed | #207 (D62): personal-plan/SKILL.md:124-128 |
| r3.f9 | fixed | #207 (D63): core.md:70-71, documentation.md:147,155, owner-runbook SKILL.md:17-21 |
| r3.f10 | fixed | #198: plan-tagging.md:46, plan-models.md:80-81 |
| r3.f11 | fixed | #198: each citation retargeted |
| r3.f12 | fixed | #198: the nine links stay inside standards/; review-agent.md:52, which r3 didn't list, is r4.f11 |
| r3.f13 | fixed | #200: token_tally.py prices per call at the long-context rate (:40-41, :63-68, :124-131) |
| r3.f14 | fixed | #198: runbook.html send id, awaited save, capped fallback (:300-378); SKILL.md:93-96 |
| r3.f15 | fixed | #198: SKILL.md:97-99 |
| r3.f16 | fixed | #198: `isDone` compares the tick's `v` with `changedIn` (runbook.html:194-198); its interaction with the never-overwrite rule is r4.f13 |
| r3.f17 | fixed | #198: reference.md:17-18 `"write": "owner"` |
| r3.f18 | fixed | #198: runbook.html:225 |
| r3.f19 | fixed | #198: monorepo-runbook.md:35-40 |
| r3.f20 | fixed | #199: solo.md:120; prs.md:113-114's wording is in r4.f11 |
| r3.f21 | fixed | #200: test-owner-runbook.sh:10 `SKIP:`, triage.yaml:49-51, test-doctor.sh:34 |
| r3.f22 | fixed | #200: agents/Makefile:533 |
| r3.f23 | fixed | #200: archive_guard.py:52-58, test_archive_guard.py:76-78 |
| r3.f24 | fixed | #199: solo.md:112 |
| r3.f25 | fixed | #198: monorepo.md:48 |
| r3.f26 | decided | D60: r3's row logs `e236150..4c0c1cd` with the gap named; not yet in specs/reviews/README.md (still ends at r2), and 0dcb5e6..e236150 is still unreviewed |

## correctness

### r4.f1 - The worker guard misses `merge_gate.py --merge` run through a pathed interpreter, a module, a launcher or stdin

- Severity: medium
- Dimension: correctness
- Kind: fix
- Location: `plugins/personal/skills/personal-plan-orchestrate/scripts/worker_guard.py:187,201-207,283-296`; `tests/test_worker_guard.py:343-361` at f334cef
- Evidence: `script_of` returns any command word containing `/` as the script itself, so in `/usr/bin/python3 /k/merge_gate.py ... --merge` the script is `python3`; `-m` returns the module name, which never equals `merge_gate.py`; `python3 -` finds no script. The docstring (:20-21) and scripts.md:394 say a run is caught "by any path", and merge_allow stays silent for a worker, so in auto or bypass mode nothing else stops it
- Verified: `decide()` with a plan-worker event returns None for `/usr/bin/python3 /k/merge_gate.py --repo o/r --pr 1 --merge`, `.venv/bin/python ...`, `cd /k/scripts && python3 -m merge_gate ... --merge`, `uv run python3 ... --merge`, `python3 - --merge < merge_gate.py`; `/bin/bash scripts/release.sh` also passes `named_problem` (same at 4c0c1cd). The gate's floor and tier checks still apply, so the breach is who merges: a worker merges against solo.md's "only the root merges"
- Recommendation: when the command word's basename is a shell, Python or a known launcher (`uv run`, `pipx run`, `poetry run`, `pdm run`), read its operand as for the bare name; treat `-m merge_gate` (any dotted suffix) and a Python stdin run whose redirect or pipe names merge_gate.py as a merge; deny a glob in the gate word; a MERGE_BAD case per form
- Status: fixed
- Resolution: #209 (806954d)

### r4.f2 - The auth floor still misses roles, signatures, HMAC, KMS, policy and password-hash files

- Severity: low
- Dimension: correctness
- Kind: fix
- Location: `plugins/personal/skills/personal-plan-orchestrate/scripts/merge_gate.py:114-123,242-248`; `scripts.md:176` at f334cef
- Evidence: r3.f3's stems landed; `floor_classes` returns `[]` for `src/roles.py`, `src/signature.py`, `src/signing.py`, `src/hmac.go`, `src/keys/kms.go`, `src/policy.rego`, `src/argon2.py`, `src/logon.ts`, `src/access_control.py`, `certs/tls.go`
- Verified: ran `floor_classes` on each; a security backstop the verifier couldn't disprove
- Recommendation: add stems `role*`, `sign*` (signature, signing), `hmac`, `kms`, `polic*`, `argon*`, `bcrypt`, `scrypt`, `logon`, `access*`, `acl`, `rbac`, `cert*`, `tls`, `key*` under a `keys/` dir; scripts.md's table in the same edit
- Status: fixed
- Resolution: #209 (806954d)

### r4.f3 - `runner_script` misses pnpm's boolean `-w` and workspace-wide release runs

- Severity: low
- Dimension: correctness
- Kind: fix
- Location: `plugins/personal/skills/personal-plan-orchestrate/scripts/worker_guard.py:175-176` at f334cef
- Evidence: RUNNER_VALUE_FLAGS treats `-w` as taking a value for every runner (npm's meaning); pnpm's `-w` is `--workspace-root`, a boolean, so `pnpm -w release` loses the script name. `yarn workspaces foreach ... run release` and `pnpm recursive run release` aren't parsed
- Verified: `decide()` returns None for all three (also at 4c0c1cd), so the repo's release script runs without a dry-run
- Recommendation: value flags per runner; skip `workspaces foreach` and `recursive`/`-r` before reading `run <script>`; a deny test each
- Status: fixed
- Resolution: #209 (806954d)

### r4.f4 - The title guard's trace trim follows a symlink in a fixed shared `/tmp` directory

- Severity: low
- Dimension: correctness
- Kind: fix
- Location: `plugins/personal/scripts/title_guard.py:314` (state dir), `trace()` at f334cef
- Evidence: the state dir defaults to `<tmp>/personal-title-guard`; `trace()` rewrites `trace.log` past 64 KiB with `read_text`/`write_text`, which follow symlinks; markers are never pruned
- Verified: made `trace.log` a symlink to a 2000-line file, ran the hook once: the target was cut to 101 lines. With TMPDIR unset (a shared Linux host) another user can pre-create the directory. macOS TMPDIR is per-user
- Recommendation: a per-user 0700 directory with an owner check (or `~/.cache`), open the log with `O_NOFOLLOW`, prune old markers
- Status: fixed
- Resolution: #209 (806954d)

### r4.f5 - Owner runbook: a failed save retries on every render, and a send during a pending save says it failed

- Severity: low
- Dimension: correctness
- Kind: fix
- Location: `plugins/personal/skills/personal-owner-runbook/templates/runbook.html:410` (`outputBox`), the send status at :376-378 at f334cef
- Evidence: `if (drafts[s.id] && !(saves[s.id] && saves[s.id].ok)) scheduleSave(s)` runs on every render and every `onSnapshot` renders, so after a refused save (a paste over 256 KiB) each agent write re-uploads it and shows the note again; a send within the 700 ms debounce is told the output "couldn't be saved"
- Verified: read the render and save paths; the fallback payload matches reference.md:93-99, only the retries and the message are wrong
- Recommendation: remember the failed text and don't reschedule until it changes; word the send status as "still saving" while a save is pending
- Status: fixed
- Resolution: #209 (806954d)

## drift

### r4.f6 - A worker's GitHub tool block names one server and misses the tools that edit a PR's body

- Severity: medium
- Dimension: drift
- Kind: fix
- Location: `plugins/personal/skills/personal-plan-orchestrate/claude-agents/plan-worker.md:6,15`; `tests/orchestrate_check.py:69-91`; `scripts.md:349-366`; `plugins/maintaining.md:64-75`; the hooks' own matcher `plugins/personal/hooks/claude-hooks.json:17,44` at f334cef
- Evidence: plan-worker.md:15 says the frontmatter disallows "the GitHub tools that merge, push, open or edit a PR, comment, trigger a workflow or create a repository", and scripts.md:349 that it "closes the rest" the Bash guard can't. `disallowedTools` and REQUIRED_DISALLOWED list 16 exact `mcp__github__*` names. They leave out `issue_write` (method `update` with `issue_number` and `body` rewrites a PR's body, the `Review tier:` line the gate reads), `update_issue_comment`, `add_comment_to_pending_review`, `create_pull_request_with_copilot`, `assign_copilot_to_issue`, `sub_issue_write`. A GitHub server under another name (this environment has `plugin:engineering:github`, tools `mcp__plugin_engineering_github__*`) gets no block, while the plugin's hooks already match `mcp__.+__create_pull_request`
- Verified: compared the list with the GitHub MCP tools exposed in this session and `issue_write`'s schema; worker_guard reads Bash only
- Recommendation: a PreToolUse entry matching `mcp__.+__(merge_pull_request|enable_pr_auto_merge|push_files|create_or_update_file|delete_file|create_branch|update_pull_request_branch|create_pull_request|create_pull_request_with_copilot|update_pull_request|pull_request_review_write|add_comment_to_pending_review|add_issue_comment|update_issue_comment|issue_write|sub_issue_write|assign_copilot_to_issue|add_reply_to_pull_request_comment|resolve_review_thread|actions_run_trigger|create_repository|fork_repository)` routed to worker_guard.py, which denies for a plan-worker; orchestrate_check derives the matcher and REQUIRED_DISALLOWED from one list
- Status: fixed
- Resolution: #209 (806954d)

### r4.f7 - The tagger maps multi-tier one-PR plans to Execute; personal-plan sends them to Orchestrate

- Severity: medium
- Dimension: drift
- Kind: decision
- Location: `plugins/personal/skills/personal-standards/standards/plan-tagging.md:131,142`; the other side `plugins/personal/skills/personal-plan/SKILL.md:100`, `standards/solo.md:34` at f334cef
- Evidence: continues r3.f5 after #207 (D61). Rules 3 and 4 fire only on a plan that isn't direct-sized and lands as one PR; rule 3's plan has a step below its top tier, so at least two tiers. :131 maps both to Execute, but personal-plan and solo.md give Execute only to "direct-sized, or one tier and one PR", so the tagger's `Recommended:` and personal-plan's `Chosen:` disagree on exactly those plans. D72 (the mapping) is pending in the last walk
- Verified: read all three; traced the rule conditions
- Recommendation: map rules 3 and 4 to Orchestrate in :131, keeping Execute for direct-sized or one-tier one-PR plans; or widen Execute's test in personal-plan and solo.md to "one PR" (the Owner's call, with D72)
- Status: fixed
- Resolution: decided by D78 (Execute takes any direct-sized or one-PR plan, subagents at its own call), fixed in 9d5e41d (#209, 806954d)

### r4.f8 - changes.md sends a running-step change with the walk's message, not the new "A running step changed" row

- Severity: low
- Dimension: drift
- Kind: fix
- Location: `plugins/personal/skills/personal-plan-orchestrate/changes.md:52`; `briefs.md:125-126` at f334cef
- Evidence: changes.md:52 uses briefs.md "Messages to a child"'s "The walk changed its PR" wording "with `D<k>` for `C<k>`"; #207 added the dedicated row "A running step changed" (step id, the new text, "Work it replaces stays out of the PR"), which links back to changes.md
- Verified: read both; only #207 touched the briefs.md row
- Recommendation: point changes.md:52 at "A running step changed"
- Status: fixed
- Resolution: #209 (806954d)

### r4.f9 - solo.md says the closing PR carries only status fields; since the fold it also moves step bodies to a history file

- Severity: low
- Dimension: drift
- Kind: fix
- Location: `plugins/personal/skills/personal-standards/standards/solo.md:25`, `standards/documentation.md:186`; the other side `plugins/personal/skills/personal-plan-orchestrate/prs.md:169-175`, `file.md:184-212`, `plugins/personal/README.md:81` at f334cef
- Evidence: solo.md:25 "carries only what the run changed to the spec (Status, State lines, PRs, Decision log, Deviations, check-in queue)"; #206's fold shrinks finished milestones to one line per step and adds `specs/<topic>-history.md`, which prs.md says the closing PR carries
- Verified: read all
- Recommendation: solo.md:25 and documentation.md:186 add "and the fold: finished milestones shrink to a line per step, their bodies in `specs/<topic>-history.md`"
- Status: fixed
- Resolution: #209 (806954d)

### r4.f10 - plan-execution.md's lookup table lost the retired heading it exists to find

- Severity: low
- Dimension: drift
- Kind: decision
- Location: `plugins/personal/skills/personal-standards/standards/plan-execution.md:30,44` at f334cef
- Evidence: :30 "A plan, prompt or older doc that cites `plan-execution.md "<section>"` finds it here"; #202 renamed row :44's "The baton pass" to "The session-to-session pass", so a citation of the old heading no longer matches; `specs/session-queuing.md:5,114,165` still cite "The baton pass"
- Verified: `git diff 4c0c1cd f334cef` on the file; grepped the citations
- Recommendation: keep "The baton pass" as the row's cited name (the retirement note can keep the new wording)
- Status: fixed
- Resolution: #209 (806954d)

### r4.f11 - Two r3 wording fixes missed a sibling line

- Severity: low
- Dimension: drift
- Kind: fix
- Location: `plugins/personal/skills/personal-standards/standards/review-agent.md:52`; `plugins/personal/skills/personal-plan-orchestrate/prs.md:113-114` at f334cef
- Evidence: r3.f12's class: review-agent.md:52 `[core.md](../core.md)` leaves `standards/` and resolves to a missing `<root>/core.md` through the root symlink (docs.yml's `^standards` exclusion hides it); it's the only link left that does. r3.f20's class: prs.md still says "solo.md's replacement for its condition 2", where solo.md:120 now says "the approval half"
- Verified: resolved every relative link under standards/ with realpath; grepped "condition 2". Both lines predate the range
- Recommendation: review-agent.md:52 names core.md "Queue sessions" in prose; prs.md:114 "replacement for the approval half of its condition 2"
- Status: fixed
- Resolution: #209 (806954d)

### r4.f12 - plan-tagging's Driver fit still runs a direct-sized plan with pause-after-each-step

- Severity: low
- Dimension: drift
- Kind: fix
- Location: `plugins/personal/skills/personal-standards/standards/plan-tagging.md:121` at f334cef
- Evidence: r3.f1's residue: "with the usual pause-after-each-step", unqualified; :133, core.md:63 and plan-execution.md:54 (#207, D57) now run an approved Execute plan without pausing, and personal-plan gives a direct-sized plan Execute
- Verified: read
- Recommendation: :121 "pausing after each step unless it runs as an approved `Execute` plan (core.md 'Wait for approval')"
- Status: fixed
- Resolution: #209 (806954d)

### r4.f13 - Owner runbook: a stale Owner tick blocks the agent's tick, so a changed step can't be marked done

- Severity: low
- Dimension: drift
- Kind: fix
- Location: `plugins/personal/skills/personal-owner-runbook/reference.md:88`; `SKILL.md:89-93`; `templates/runbook.html:194-198` at f334cef
- Evidence: reference.md:88 "Never overwrite or delete a `by: \"you\"` tick"; `checks/<id>` is one document per step, and since #198 a tick whose `v` is older than `changedIn` no longer counts. The agent can't replace that stale tick with its own `{by: "agent", v}` after judging the new output, so the step stays not done until the Owner ticks again
- Verified: read the doc model and both rules
- Recommendation: allow the overwrite when the `by: "you"` tick's `v` is older than the step's `changedIn`
- Status: fixed
- Resolution: #209 (806954d)

## duplication

### r4.f14 - `HISTORY_SECTIONS` is what the kit check compares, but `history_of` reads its own literals

- Severity: low
- Dimension: duplication
- Kind: fix
- Location: `plugins/personal/skills/personal-plan-orchestrate/scripts/plan_state.py:39,355-364`; `tests/orchestrate_check.py:188-190` at f334cef
- Evidence: `HISTORY_SECTIONS = ("Steps", "Decision log", "Deviations", "Check-in items")` is read only by orchestrate_check (against file.md); `history_of` uses `named.get("Steps", [])` and the like, so renaming a section in file.md and the constant passes the check while every folded milestone reads an empty history
- Verified: grep; the constant has no reader in plan_state.py
- Recommendation: drive `history_of` from `HISTORY_SECTIONS`
- Status: fixed
- Resolution: #209 (806954d)

## tests

### r4.f15 - merge_allow's shell-syntax check has no test that reaches it

- Severity: low
- Dimension: tests
- Kind: fix
- Location: `plugins/personal/scripts/merge_allow.py:40,53,61,63`; `plugins/personal/tests/test_merge_allow.py:143,145` at f334cef
- Evidence: SYNTAX is the only check that stops `$` or backticks inside the double-quoted path; the "$" case uses a relative path (refused by `isabs` first) and the backtick case puts it in `--repo` (refused by REPO first)
- Verified: removing `$` from SYNTAX leaves the suite green, and the mutant prints `allow` for `python3 -I "<plugin>/skills/personal-plan-orchestrate/scripts/$(id)/../merge_gate.py" --repo o/r --pr 5 --merge` (realpath collapses `x/..` textually), which bash runs with `id`. Same for `;`, newline, `*?[]{}`, `!`, `#`, `~`. The hook is correct today
- Recommendation: allow-tests only SYNTAX can refuse: an absolute double-quoted path holding `$(id)`, `${HOME}` or backticks before `/../merge_gate.py`, one per SYNTAX class no later check also refuses
- Status: fixed
- Resolution: #209 (806954d)

### r4.f16 - Two fence rules that pick the gate's input lines have no test

- Severity: low
- Dimension: tests
- Kind: fix
- Location: `plugins/personal/skills/personal-plan-orchestrate/scripts/merge_gate.py:427,431`; `tests/test_merge_gate.py:393-420` at f334cef
- Evidence: `unfenced_lines` (feeding `parse_tier`, `parse_deploys`, `parse_prose`) has a backtick-info-string rule and a closer-with-trailing-text rule
- Verified: dropping either survives test_merge_gate.py 126/126; under the second, a closing fence with text after it ends the fence, so a fenced `Merge prose rules: yes` in AGENTS.md reads as yes
- Recommendation: a case for each, on AGENTS.md (deploys and prose) and a PR body's `Review tier:`
- Status: fixed
- Resolution: #209 (806954d)

### r4.f17 - Worker-guard deny forms with no test

- Severity: low
- Dimension: tests
- Kind: fix
- Location: `plugins/personal/skills/personal-plan-orchestrate/scripts/worker_guard.py:126,140,175-176,198,208,217`; `tests/test_worker_guard.py` at f334cef
- Evidence: no deny case for a `gh api` write with bare `-F`, `bash +x scripts/release.sh`, `npm --registry x run release`, `docker buildx bake --push`, `python3 -W ignore tools/release.py`, `deno run`
- Verified: removing `-F`, `bake`, the `-W`/`-X` skip and `--registry` together leaves the suite green and allows each form
- Recommendation: one deny case per form
- Status: fixed
- Resolution: #209 (806954d)

### r4.f18 - The title guard's isMeta turn-boundary test passes either way

- Severity: low
- Dimension: tests
- Kind: fix
- Location: `plugins/personal/scripts/title_guard.py:127-134`; `plugins/personal/tests/test_title_guard.py:135-137` at f334cef
- Evidence: the isMeta row sits before the status line, so the test blocks whether or not the row opens a turn; tool_result rows and off words other than "0" are untested. If tool results ever open a turn, the once-per-turn marker moves with each tool call
- Verified: read (the mutation run was refused by the permission system); the local-CLI case is covered at :164-173,198-199
- Recommendation: put the isMeta row after the status line; add a tool_result-after-status case and each off word
- Status: fixed
- Resolution: #209 (806954d)

### r4.f19 - The folded-milestone scope end has no test

- Severity: low
- Dimension: tests
- Kind: fix
- Location: `plugins/personal/skills/personal-plan-orchestrate/scripts/plan_state.py:137-138,152-153`; the fold fixture at f334cef
- Evidence: `elif hm and inside and len(hm.group(1)) <= inside[1]: inside = None` keeps a later section's bullets from reading as folded steps; the fixture's `## Steps` is last, so nothing but a milestone heading ends a folded scope
- Verified: `<=` to `<` passes test_plan_state.py 48/48
- Recommendation: a file with a folded milestone then a same-level heading holding bullets and a `- ✅ s1 - ...` line; a folded line with two SHAs
- Status: fixed
- Resolution: #209 (806954d)

### r4.f20 - `changed_lines`' mid-patch integrity checks are untested

- Severity: low
- Dimension: tests
- Kind: fix
- Location: `plugins/personal/skills/personal-plan-orchestrate/scripts/merge_gate.py:299-300,315-316` at f334cef
- Evidence: they reject a hunk that ends short before the next header and one longer than its header; they feed `frontmatter_touch` and `markdown_patch`, which decide whether carved-out prose clears
- Verified: removing either passes test_merge_gate.py 126/126
- Recommendation: cases for a short middle hunk and an over-long hunk, expecting None
- Status: fixed
- Resolution: #209 (806954d)

### r4.f21 - Two kit-missing skips print no `SKIP:`, so CI can't see them

- Severity: low
- Dimension: tests
- Kind: fix
- Location: `plugins/personal/skills/personal-plan-orchestrate/tests/test-orchestrate.sh:6`; `plugins/personal/skills/personal-walk/tests/test_walk_state.py:148`; `.github/workflows/ci.yml:175` at f334cef
- Evidence: r3.f7's sibling: test-orchestrate.sh:6 `[ -f "$kit/scripts/plan_state.py" ] || { echo "...skipping"; exit 0; }` skips every suite, the gate's included; #206's `  skip  the fold fixture` in test_walk_state.py is indented and lowercase. CI fails only on `SKIP:`
- Verified: read; the Makefile always passes plugins/personal, so only a rename triggers either
- Recommendation: in this repo, a missing kit fails; elsewhere print `SKIP:` at column 0
- Status: fixed
- Resolution: #209 (806954d)

## Open after #209

D80 parks these for the next main review instead of adding run steps (a run that adds a fix step per round doesn't end). None is a finding yet; the next review reads each against the code at its `to`.

- `archive_guard.py`'s shared-tmp state directory (D79 moved only the title guard's marker to a per-user 0700 directory).
- `review_facts.py`'s `RISK_WORDS` drift.
- The worker guard's documented gaps: a long tail, since each `/code-review` round on #209 found more of the same deny-list class. The guard is defense in depth behind the root's own rules.
- The remaining skips that print no `SKIP:` (r4.f21 fixed two).
- The tagger's per-step subagent lines.
- r4.f2's new auth stems are narrower than the finding asked: `access`, `sign` and `acl` match as words, so accessibility and signal stay off the floor (D79).
