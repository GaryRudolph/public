# r3 incremental review: findings

- Kind: incremental
- Range: e2361505c4f40f67961e6d66e9b87cf29fd1ab75..4c0c1cdea7af9ad201def0d6f05048d33494db11
- Repo: garyrudolph/public
- Follows: r2
- Scope: the solo-operating-model run's merges, #196, #194, #197, #195. Not covered: 0dcb5e6..e236150 (80 commits, #111-#193) and the fix review of r1/r2's 18 fix claims (r3.f26)
- Slices: 1 orchestrate, walk and hook scripts; 2 owner-runbook and new-project; 3 standards and skills prose (drift); 4 tests and docs map
- Reviewers: correctness (fresh Opus reviewers per slice, in place of /code-review xhigh), drift, tests and docs map; Opus, high
- Verifier: dropped 2 of 27 (and 3 sub-items of r3.f11)
- Accepted, not raised again: r2.f10

## drift

### r3.f1 - An Execute session is told both to pause after each step and to run without pausing

- Severity: high
- Dimension: drift
- Kind: decision
- Location: `plugins/personal/skills/personal-plan-orchestrate/execute.md:23-28`, `plugins/personal/skills/personal-plan/reference.md:115-117`, `plugins/personal/skills/personal-standards/standards/plan-tagging.md:133`; the other side `plugins/personal/skills/personal-standards/core.md:63`, `standards/plan-execution.md:52,54`, `standards/session-handover.md:65` at 4c0c1cd
- Evidence: execute.md "Don't pause between steps. The plan's approval covers them (core.md 'Wait for approval')"; core.md ties approval-covers-the-run to runs only ("Outside a run, pause after each step ... or a `Done when` line"), and solo.md:5 makes a run a root's execution, so an Execute session prompted without `Done when` pauses per step under core.md
- Verified: read both sides; no carve-out for Execute in core.md or plan-execution.md
- Recommendation: Execute wins: core.md "Wait for approval" and plan-execution.md:54 add "an `Execute specs/<topic>.md` session runs its approved plan's steps without pausing, as a `Done when` line would"
- Status: fixed
- Resolution: #207 (D57): core.md:63, plan-execution.md:54, session-handover.md:65 carve out Execute; residue at plan-tagging.md:121 is r4.f12

### r3.f4 - Run handoff files: personal-handoff and core.md say write them, the run skill says none

- Severity: medium
- Dimension: drift
- Kind: fix
- Location: `plugins/personal/skills/personal-handoff/SKILL.md:27-29`, `plugins/personal/skills/personal-standards/core.md:60,79`; the other side `plugins/personal/skills/personal-plan-orchestrate/checkin.md:96-97`, `standards/solo.md:30` at 4c0c1cd
- Evidence: personal-handoff cites orchestrate's "Files a run keeps", removed in #197 (survives only in superseded `specs/plan-orchestration.md:162`); checkin.md "a run writes no file under `specs/handoffs/`"
- Verified: heading absent from the skill at 4c0c1cd
- Recommendation: personal-handoff: "a run keeps no handoff file; its milestone file is its handoff (orchestrate checkin.md)"; drop the run clauses from core.md:60 and :79 (regenerate the Cursor rule)
- Status: fixed
- Resolution: #198: personal-handoff/SKILL.md:26-27, core.md:60,79

### r3.f5 - The tagger recommends "this session with subagents"; personal-plan can only pick Execute (no subagents) or Orchestrate

- Severity: medium
- Dimension: drift
- Kind: decision
- Location: `plugins/personal/skills/personal-standards/standards/plan-tagging.md:125,129-145`, `plugins/personal/skills/personal-plan-tag-tiers/SKILL.md:30`; the other side `plugins/personal/skills/personal-plan/SKILL.md:94-100`, `standards/solo.md:32`, `plugins/personal/skills/personal-plan-orchestrate/execute.md:103` at 4c0c1cd
- Evidence: rule 3 sends a multi-tier one-PR plan to "this session with subagents"; Execute "starts no subagent"
- Verified: confirmed in part; the tag-tiers:174 same-session path is the direct-invocation flow, not a conflict
- Recommendation: plan-tagging's mode table maps to the two-way call (Execute or Orchestrate); keep the three-mode table only for tag-tiers run outside personal-plan
- Status: fixed
- Resolution: fixed through r4.f7, which continued it: decided by D78 (Execute takes any direct-sized or one-PR plan and may use a subagent at its own call) and fixed in 9d5e41d (#209, 806954d). Before that, #207 (D61) limited the three-mode table to tag-tiers on its own (plan-tagging.md:131), but its mapping of rules 3 and 4 to Execute contradicted personal-plan's Execute test

### r3.f8 - A plan's open questions: choice dialog in personal-plan, one-per-turn walk in core.md

- Severity: low
- Dimension: drift
- Kind: decision
- Location: `plugins/personal/skills/personal-plan/SKILL.md:119-123`; `plugins/personal/skills/personal-standards/core.md:65`, `standards/solo.md:100` at 4c0c1cd
- Evidence: personal-plan "One to four with fixed answers go in the choice dialog"; core.md lists "a plan's open questions" as a walk source, "not a dialog"
- Verified: read both
- Recommendation: personal-plan step 5 routes open questions through personal-walk
- Status: fixed
- Resolution: #207 (D62): personal-plan/SKILL.md:124-128

### r3.f9 - A workflow dispatch is two commands in a fish block, against "two or more commands go on a runbook page"

- Severity: low
- Dimension: drift
- Kind: decision
- Location: `plugins/personal/skills/personal-standards/core.md:70` vs `:71`; `standards/documentation.md:147` vs `:151-158`; `plugins/personal/skills/personal-owner-runbook/SKILL.md:17-19` at 4c0c1cd
- Evidence: #196 added the runbook rule beside the existing dispatch-plus-watch rule; neither carves out the other
- Verified: read both
- Recommendation: core.md:70 adds "except a workflow dispatch and its watch (next rule)", mirrored in documentation.md
- Status: fixed
- Resolution: #207 (D63): core.md:70-71, documentation.md:147,155, owner-runbook SKILL.md:17-21

### r3.f10 - The `[fast]` checklist needs a per-unit review a run no longer has

- Severity: low
- Dimension: drift
- Kind: fix
- Location: `plugins/personal/skills/personal-standards/standards/plan-tagging.md:45-48`, `standards/plan-models.md:80-81`; `plugins/personal/skills/personal-plan-orchestrate/prs.md:23-25`, `standards/solo.md:52-54` at 4c0c1cd
- Evidence: item 6 "The unit's review (Sonnet high after a `[fast]` wave)"; prs.md "This skill ships no reviewer"; a strict tagger answers no and never tags `[fast]`
- Verified: read both
- Recommendation: item 6 becomes "the repo's tests and the PR's draft-round review"; drop the `[fast]` review users from plan-models.md
- Status: fixed
- Resolution: #198: plan-tagging.md:46, plan-models.md:80-81

### r3.f11 - Dangling citations after #197's renames and deletions

- Severity: low
- Dimension: drift
- Kind: fix
- Location: `plugins/personal/skills/personal-ship-pr/SKILL.md:82` (review.md "Review levels", now review-agent.md); `plugins/personal/skills/personal-ship-pr/reference.md:167` ("After the merge", now "When it merges"); `plugins/personal/skills/personal-standards/standards/codebase-review.md:38` ("the plan's Completion summary", completion.md deleted); `standards/plan-tagging.md:125,154` ("fit check"); `plugins/personal/skills/personal-standards/core.md:58` ("A `personal-plan-orchestrate` kickoff cuts one too"; now start.md:24-26) at 4c0c1cd
- Evidence: each cited heading or file is absent at 4c0c1cd
- Verified: confirmed in part; git.md:162 "sets", plan-waves.md:7 and solo.md:64's 📌 dropped as accurate
- Recommendation: retarget each citation; core.md:58 "A run's start cuts one too" (regenerate the Cursor rule)
- Status: fixed
- Resolution: #198: each citation retargeted

### r3.f20 - solo.md says it replaces all of Stacked PRs condition 2; git.md keeps the out-of-draft half

- Severity: info
- Dimension: drift
- Kind: fix
- Location: `plugins/personal/skills/personal-standards/standards/solo.md:117`; `standards/git.md:158` at 4c0c1cd
- Evidence: prs.md:87 gives git.md's result in practice
- Verified: wording only
- Recommendation: solo.md:117 "the approval half of condition 2"
- Status: fixed
- Resolution: #199: solo.md:120; prs.md:113-114's wording is in r4.f11

### r3.f23 - The archive guard's child check only describes run children

- Severity: info
- Dimension: drift
- Kind: fix
- Location: `plugins/personal/scripts/archive_guard.py:50-56`, `plugins/personal/tests/test_archive_guard.py:75,87,114`; `plugins/personal/skills/personal-standards/core.md` "Queue sessions" at 4c0c1cd
- Evidence: every child archive is told to check "its work is in the milestone file"; core.md still lets a session outside a plan start children
- Verified: accurate
- Recommendation: add the non-run wording ("its PR merged or its report read"), or confirm non-run sessions never archive children
- Status: fixed
- Resolution: #200: archive_guard.py:52-58, test_archive_guard.py:76-78

## correctness

### r3.f2 - The merge gate reads only the leading tags of `Review tier:`, so a `[study]` or risk-tagged PR can clear

- Severity: medium
- Dimension: correctness
- Kind: fix
- Location: `plugins/personal/skills/personal-plan-orchestrate/scripts/merge_gate.py:212-235` (regex :217) at 4c0c1cd
- Evidence: `re.match(r"\s*Review tier:\s*((?:\[[A-Za-z-]+\][ \t]*)*)", line)`: case-sensitive key (pr_body_guard.py:43,49 uses `re.I`), no fence skip, tags after the first gap ignored
- Verified: run: "Review tier: [check], because x [security]." gives `('check', [], None)`; "[check] `[security]`" clears; a fenced "Review tier: [skim]" wins over "**Review tier:** [study]"
- Recommendation: count every known risk tag on the line, match the key case-insensitively, skip fenced code as `parse_deploys` does, refuse on two differing tier lines; a test per form
- Status: fixed
- Resolution: #199: `tier_facts`/`parse_tier` (merge_gate.py:418-484) match the key case-insensitively, skip fences, count every risk tag, refuse differing tiers; r3's three repros now refuse or read the risk tag

### r3.f3 - The gate's auth floor matches exact words, so common auth files skip it

- Severity: medium
- Dimension: correctness
- Kind: fix
- Location: `plugins/personal/skills/personal-plan-orchestrate/scripts/merge_gate.py:87-88,179` at 4c0c1cd
- Evidence: `w in AUTH_WORDS`; `src/authenticate.ts`, `app/passwords.py`, `web/signin.tsx`, `api/session.go`, `lib/tokens.py`, `src/encryption.py` all return `[]`
- Verified: run `floor_classes` on each
- Recommendation: match by stem (`auth*`, `login*`, `passw*`, `credential*`, `permission*`, `crypt*`, `session*`, `token*`, `signin`, `mfa`, `totp`, `passkey*`); over-matching only sends a PR to the Owner; scripts.md's table in the same edit
- Status: fixed
- Resolution: #199: AUTH_STEMS, AUTH_CONTAINS and joined-word runs (merge_gate.py:114-123,242-248); r3's six paths hit `auth`; further misses are r4.f2

### r3.f6 - Other floor gaps: directories and lockfiles the table misses

- Severity: low
- Dimension: correctness
- Kind: fix
- Location: `plugins/personal/skills/personal-plan-orchestrate/scripts/merge_gate.py:58-86` at 4c0c1cd
- Evidence: `[]` for `api/openapi/orders.yaml`, `swagger.yaml`, `src/db/migrations.ts`, `npm-shrinkwrap.json`, `pnpm-workspace.yaml`, `requirements.in`, `App.xcodeproj/project.pbxproj`, `apphosting.yaml`, `my-secrets/token.txt`
- Verified: run `floor_classes` on each
- Recommendation: add them; let `openapi*` and `*secret*` match a directory; scripts.md's table in the same edit
- Status: fixed
- Resolution: #199: merge_gate.py:75-98; r3's nine paths each hit a class

### r3.f13 - token_tally prices Haiku 5.5 at one rate, ignoring its over-100k-prompt rate

- Severity: low
- Dimension: correctness
- Kind: fix
- Location: `plugins/personal/skills/personal-plan-orchestrate/scripts/token_tally.py:58-60,110-115`; `plugins/personal/skills/personal-standards/standards/plan-models.md:82` at 4c0c1cd
- Evidence: per-model totals at one rate; a `[fast]` worker past 100k is reported up to 5x low
- Verified: read
- Recommendation: price per call, choosing the long-context rate when the call's prompt is over 100k
- Status: fixed
- Resolution: #200: token_tally.py prices per call at the long-context rate (:40-41, :63-68, :124-131)

### r3.f14 - Owner runbook: the full-output save is fire-and-forget while the send points at it

- Severity: low
- Dimension: correctness
- Kind: fix
- Location: `plugins/personal/skills/personal-owner-runbook/templates/runbook.html:296,378-379`, `SKILL.md:84-85` at 4c0c1cd
- Evidence: `db.doc("pastes/"+s.id).set({...}).catch(() => {})`; docs over 256 KiB are rejected; the send drops `output` over 1500 bytes and always sets `fullOutputDoc`, so the agent can read the previous run's paste
- Verified: ArtifactData limits; needs a write failure or race
- Recommendation: put a send id in payload and doc, await the write, keep `output` (capped, `truncated`) when it fails, and tell the Owner
- Status: fixed
- Resolution: #198: runbook.html send id, awaited save, capped fallback (:300-378); SKILL.md:93-96

### r3.f15 - Owner runbook: "grep the saved file" greps one JSON line

- Severity: low
- Dimension: correctness
- Kind: fix
- Location: `plugins/personal/skills/personal-owner-runbook/SKILL.md:84-85` at 4c0c1cd
- Evidence: `out_dir` saves pretty-printed JSON, the output one escaped string; grep returns all of it
- Verified: ArtifactData schema
- Recommendation: `jq -r .output <file> | grep -n '<pattern>'`
- Status: fixed
- Resolution: #198: SKILL.md:97-99

### r3.f16 - Owner runbook: a ticked step whose command changed shows no badge

- Severity: low
- Dimension: correctness
- Kind: fix
- Location: `plugins/personal/skills/personal-owner-runbook/templates/runbook.html:191,468`; `specs/owner-runbook.md:70-71` at 4c0c1cd
- Evidence: `if (ticks[s.id]) return "done"`; the badge needs `st !== "done"`; ticks store no version
- Verified: mitigated by the skill's replace-with-new-id path; an in-place edit loses the badge
- Recommendation: store the version with the tick and treat `changedIn` newer than the tick as not done
- Status: fixed
- Resolution: #198: `isDone` compares the tick's `v` with `changedIn` (runbook.html:194-198); its interaction with the never-overwrite rule is r4.f13

### r3.f17 - Owner runbook: any Contributor can write the ticks and pastes the agent trusts as the Owner's

- Severity: low
- Dimension: correctness
- Kind: fix
- Location: `plugins/personal/skills/personal-owner-runbook/reference.md:23-26`, `SKILL.md:71-73`, `templates/runbook.html:453` at 4c0c1cd
- Evidence: `checks` and `pastes` at the default write rule; `{by: "you"}` with no user id
- Verified: matters only on a shared page
- Recommendation: write rule `owner` on both collections, or store `user.id()` and compare
- Status: fixed
- Resolution: #198: reference.md:17-18 `"write": "owner"`

### r3.f18 - Owner runbook: the Heads-up command copies on a locked step

- Severity: low
- Dimension: correctness
- Kind: fix
- Location: `plugins/personal/skills/personal-owner-runbook/templates/runbook.html:215` (cmdBlock :238) at 4c0c1cd
- Evidence: `cmdBlock(n.code, false)` ignores state; the spec keeps copy disabled on locked steps
- Verified: read
- Recommendation: pass `stateOf(s) === "blocked"`
- Status: fixed
- Resolution: #198: runbook.html:225

### r3.f19 - Monorepo runbook: the `ci` aggregator passes when `changes` fails

- Severity: low
- Dimension: correctness
- Kind: fix
- Location: `plugins/personal/skills/personal-new-project/templates/monorepo-runbook.md:38-43` at 4c0c1cd
- Evidence: units skip when `changes` fails; skipped counts as fine; this repo's own `ci.yml:183` lists `changes` in `needs`
- Verified: read both
- Recommendation: say `ci` needs `changes` and every unit job
- Status: fixed
- Resolution: #198: monorepo-runbook.md:35-40

### r3.f24 - The gate clears `[skip]`; solo.md says `[skim]` or `[check]`

- Severity: info
- Dimension: correctness
- Kind: fix
- Location: `plugins/personal/skills/personal-plan-orchestrate/scripts/merge_gate.py:420-423`; `plugins/personal/skills/personal-standards/standards/solo.md:109` at 4c0c1cd
- Evidence: only `study` refuses; scripts.md agrees with the code
- Verified: run parse_tier
- Recommendation: solo.md:109 "`[skip]`, `[skim]` or `[check]`"
- Status: fixed
- Resolution: #199: solo.md:112

### r3.f25 - Rust workspace row has no resolver

- Severity: info
- Dimension: correctness
- Kind: fix
- Location: `plugins/personal/skills/personal-new-project/monorepo.md:46` at 4c0c1cd
- Evidence: cargo warns "virtual workspace defaulting to resolver = 1" with edition 2024 members
- Verified: run with cargo
- Recommendation: add `resolver = "3"` to the row
- Status: fixed
- Resolution: #198: monorepo.md:48

## tests

### r3.f7 - The merge gate's suite and drift check run only if their files exist

- Severity: low
- Dimension: tests
- Kind: fix
- Location: `plugins/personal/skills/personal-plan-orchestrate/tests/test-orchestrate.sh:15`, `tests/orchestrate_check.py:113-114`; `scripts.md:235-237` at 4c0c1cd
- Evidence: `if [ -f "$kit/tests/test_merge_gate.py" ]`, `if gate.exists():`, build-time scaffolding; a rename turns the security gate's suite into a silent pass
- Verified: nothing skips today
- Recommendation: run unconditionally; a missing gate is an error
- Status: fixed
- Resolution: #199: test-orchestrate.sh:15-16 unconditional, orchestrate_check.py:193-195 errors on a missing gate; the whole-kit skip at :6 is r4.f21

### r3.f21 - The owner-runbook test's SKIP line misses CI's `SKIP:` guard; node left the doctor

- Severity: info
- Dimension: tests
- Kind: fix
- Location: `plugins/personal/skills/personal-owner-runbook/tests/test-owner-runbook.sh:10`, `triage.yaml`, `agents/tests/test-doctor.sh:34,48`, `agents/Makefile:483` at 4c0c1cd
- Evidence: prints "SKIP personal-owner-runbook: node not found" (no colon); #197 removed node from triage.yaml a day after #196 needed it
- Verified: CI installs node (ci.yml:97), so CI can't miss it today
- Recommendation: print `SKIP:`; node back in triage.yaml as a warning
- Status: fixed
- Resolution: #200: test-owner-runbook.sh:10 `SKIP:`, triage.yaml:49-51, test-doctor.sh:34

### r3.f22 - Stale test-orchestrate comment

- Severity: info
- Dimension: tests
- Kind: fix
- Location: `agents/Makefile:533` at 4c0c1cd
- Evidence: "(scripts, gate hook, workflow, manifests)"; both gone
- Verified: read
- Recommendation: "(scripts, merge gate, worker guard, manifests)"
- Status: fixed
- Resolution: #200: agents/Makefile:533

## docs

### r3.f12 - Nine new links leave standards/, against AGENTS.md

- Severity: low
- Dimension: docs
- Kind: fix
- Location: `plugins/personal/skills/personal-standards/standards/plan-cost.md:5`, `plan-execution.md:66`, `plan-models.md:58`, `plan-progress.md:5`, `plan-tagging.md:22,114`, `plan-tokens.md:5`, `plan-waves.md:3,7`; `standards/versioning.md:495-496`; `AGENTS.md` "Links inside `standards/` stay inside it"; `.github/workflows/docs.yml:34-44` at 4c0c1cd
- Evidence: `](../../personal-plan-orchestrate/...)`; they resolve wrong through the root `standards` symlink, and docs.yml excludes `^standards` so nothing catches them
- Verified: read
- Recommendation: name the skill file in prose; or drop the rule and the exclusion together
- Status: fixed
- Resolution: #198: the nine links stay inside standards/; review-agent.md:52, which r3 didn't list, is r4.f11

## process

### r3.f26 - 0dcb5e6..e236150 is unreviewed and r2's fix claims are unread

- Severity: medium
- Dimension: drift
- Kind: decision
- Location: `specs/reviews/README.md` (r2 ends at 0dcb5e6); `specs/reviews/r1/f14.md`, `specs/reviews/r2/` (17 claims) at 4c0c1cd
- Evidence: this review covers the run's four merges only; logging it with `to=4c0c1cd` moves the facts' anchor past 80 unreviewed commits (#111-#193), and r2's tracking issue #110 can't close until its claims are read
- Verified: `review_log_facts.py` at 4c0c1cd
- Recommendation: before the next check-in, an r4 incremental over 0dcb5e6..e236150 with the fix review, logged ahead of r3's row or with its range named, so the anchor holds
- Status: decided
- Resolution: D60 (specs/solo-operating-model.md): r3's log row records `e236150..4c0c1cd` with the gap named, added in the run's closing PR; `0dcb5e6..e236150` (#111-#193) and r2's fix review are still unreviewed, owed outside the run
