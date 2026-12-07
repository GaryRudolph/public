# Context budget

What the personal plugin puts in an agent's context beyond `core.md`, what each skill makes the agent read, and the changes that cut it without dropping a rule. [session-floor.md](session-floor.md) covers the floor a session starts with; this covers what loads after: skill descriptions, skill bodies, and the standards they point at. Measured on 2026-12-04 at the head of the core.md slim (#174, #175).

## Summary

Three costs, in order of how often they're paid:

1. **Descriptions, every session.** The 17 `personal` skill descriptions ran 10,152 characters. Claude Code fits all skills' descriptions into a listing of about 1% of the context window and drops the least-used ones' descriptions when it overflows, so on a smaller context window the rarely used skills lose theirs first. About half of each was behaviour rules ("never merges", "dry-run first") that the body already holds. They're now about 5,700, routing only (about 6,000 with the plugin agents' descriptions, which `make test` counts toward the cap), and `make test` holds them there. The cap rose to 6,300 to fit `personal-owner-runbook` ([owner-runbook.md](owner-runbook.md)).
2. **Skill bodies, every turn after invocation.** A skill stays in context for the rest of the session, and after compaction Claude Code keeps only its first 5,000 tokens (about 20,000 bytes). Four skills are past that: `personal-ship-pr` (42 KB), `personal-plan-model-tiers` (31 KB), `personal-merge-train` (31 KB) and `personal-repo-baseline` (21 KB). In two of them that is a correctness bug, not only cost: model-tiers' fail-closed review gate starts at byte 23,632, and ship-pr's Exits and Waiting sections sit past byte 38,000. A long session loses them.
3. **Standards cited by section, read whole.** Agents read files whole. `plan-execution.md` is 161 KB (about 40k tokens), and one H2 ("Model-tier stop points") spans 145 KB of it, so citing that heading cites the file. Core.md and six skills cite it for one paragraph ("Handing work to another session", 17 KB). A normal PR session reads ship-pr, review-guide, `review.md` (46 KB) and `git.md` (32 KB): about 137 KB, of which it needs under half.

The fix for each: descriptions say what and when, nothing else; a skill's hot path stays inside the first 20 KB with cold branches in a `reference.md` it names with a "read when"; and big standards split by reader, so a citation lands on a file sized to the need.

## What loads when

| Layer | When it loads | Today | After the stack |
| --- | --- | --- | --- |
| `core.md` (hook) | every session | 19.4 KB | unchanged here ([session-floor.md](session-floor.md)) |
| Skill and agent descriptions | every session | 11.3 KB, both plugins | 6.2 KB |
| `SKILL.md` body | from invocation to the session's end; first ~20 KB after compaction | up to 42 KB | under 20 KB each |
| `reference.md`, standards | when the agent reads one, whole | up to 161 KB per read | 25 KB or less per cited section |

Typical loads, measured by the evaluators:

| Session | Reads today | After |
| --- | --- | --- |
| Shipping a PR | ship-pr 42 + review-guide 12 + review.md 46 + git.md 32 + reference 5 ≈ 137 KB | ≈ 60 KB |
| Orchestrate parent, resumed | SKILL 20 + loop 28 + Claude Code adapter 31 ≈ 79 KB | ≈ 45 KB |
| Orchestrate kickoff | ≈ 123 KB, up to 190 KB untagged | ≈ 80 KB |
| Anything citing "Handing work to another session" | 161 KB | ≈ 12 KB |
| Tagging a plan | tag-tiers 11 + plan-execution 145 ≈ 156 KB | ≈ 23 KB |

## Practices applied

What Anthropic and OpenAI publish for skills and agent instructions, and where each lands here:

- **Descriptions route; bodies instruct.** A description says what the skill does and when to use it, in the third person, key use case first ([Anthropic skill best practices](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices); [Claude Code skills](https://code.claude.com/docs/en/skills), "Skill descriptions are cut short"). Rules in a description cost every session and don't help routing. `context-budget.py` caps each at 400 characters and each plugin's total.
- **Hot first, under 500 lines and 5,000 tokens.** Keep `SKILL.md` short, put the instructions that must hold near the top, and move detail to files read on demand, one level deep from `SKILL.md` (same sources; Claude Code keeps the first 5,000 tokens of each skill after compaction, 25,000 across all of them). `context-budget.py` holds every SKILL.md at 20,000 bytes, with a shrink-only ceiling for the four still over.
- **A rule that must hold every time is a hook, not prose.** Claude Code's guidance for a skill Claude stops following. This repo already does it for the Workflow gate, PR body, card and archive guards; the passive model-tiers gates have no hook, which is why they move to the top instead.
- **Point at the smallest file that holds the rule.** Progressive disclosure only works if the target is sized to the need. Long reference files get a contents list at the top so a partial read still sees the whole scope (Anthropic, "Structure longer reference files with a table of contents").
- **Say it once.** Each rule has one home; others cite it. Duplicates cost twice and drift into contradictions, which reasoning models spend effort reconciling ([OpenAI GPT-5 prompting guide](https://developers.openai.com/cookbook/examples/gpt-5/gpt-5_prompting_guide)).
- **Directive, one clause of why.** Assume a capable reader: an imperative, plus the reason only when it changes how the rule is applied. Narration of history and evidence goes to `specs/`.
- **Scripts for facts.** Already core.md "Facts in script, judgment in agent"; the prose that re-describes a script's output goes.
- **Time-sensitive data in one place.** Model names, prices and benchmark scores change monthly; they go in one file with an as-of date, and templates point at it.
- **Codex reads at most 32 KiB of AGENTS.md** by default (`project_doc_max_bytes`, [Codex AGENTS.md guide](https://developers.openai.com/codex/guides/agents-md)) and truncates quietly. core.md at 19.4 KB fits in home mode, with room for a repo's own AGENTS.md; anything that grows core.md eats into it.

## Findings by skill

Sizes in KB. "Target" is the SKILL.md after the move; cold text goes to `reference.md` or a named file.

| Skill | Now | Target | What moves or goes |
| --- | --- | --- | --- |
| personal-ship-pr | 42 | ≈ 18 | Cold (≈ 20 KB) to `reference.md` with the headings unchanged: set digest, `Then start:`, stacked restack, "Tier the resolution", After the merge, Archive check, Child sessions, handing the watch on. Dedupe what review.md "Fast lane", "Fix what's real", "Tier each finding first", git.md "Stacked PRs" and core.md "Status" already say. Exits and Waiting move up into the first 20 KB. |
| personal-plan-model-tiers | 31 | ≈ 13 | Fail-closed gates hoisted to the top. Token tally, delegating, on-a-runner and re-entry details to `reference.md`. "Read that section" (145 KB) becomes a list of named sections. |
| personal-merge-train | 31 | ≈ 17 | In-session path, the repo-rule option catalog, restack steps to `reference.md`; "Why it works this way" out of `reference.md` to a history file nothing links at runtime. The car prompt stops sending stacked cars to this skill's section 6. |
| personal-repo-baseline | 21 | ≈ 12 | Step 1's restatement of `repo-facts.sh`, the "Why" column, GitHub PATCH details to `reference.md`; maintainer-only "Adding an item" to maintaining.md. |
| personal-plan-orchestrate | 20 + 136 in kit files | 13 + ≈ 90 | Claude Code adapter split hot (≈ 9 KB) and reference; loop.md "Resume" and switches to `resume.md`; the kickoff question to `question.md`, so a resumed or `create_session` child skips the kickoff steps. Grok history and detection bullets to the adapters. |
| personal-review-walk | 16 | ≈ 11 | "Where this sits", End's remediation options to `reference.md`; core.md's dialog rules cited, not restated. Paid on every turn of a walk. |
| personal-secrets | 19 | ≈ 9 | Split by strategy (single repo, estate) and rotation; a routing table at the top. |
| personal-codebase-review | 13 | ≈ 9 | Estate-only branches to `reference.md`; the remediation paragraph (in four places) once; review levels inlined (one bullet) instead of a pointer into review.md. |
| personal-review-guide | 12 | ≈ 8 | The restated visual-change recipe and draft flow cite review.md. |
| personal-plan-tag-tiers | 11 | ≈ 7 | The mode-dialog rules (also in both drivers) go to plan-execution's "Execution recommendation" once; rationale and See also go. |
| personal-my-voice | 10 | ≈ 9 | Light dedupe only: the examples are the payload. |
| personal-release | 10 | ≈ 5 | The essentials block (core.md's Versioning bullet) goes; setup and fragments to `setup.md`. |
| personal-new-project, personal-makefile, personal-handoff, personal-media-preview | 5 to 7 each | 3 to 6 | Restatements of core.md, architecture.md, media.md and their own scripts. makefile reads `reference.md` per step, not up front. |
| personal-standards | 4 | ≈ 1.3 | Its index table duplicates core.md "Standards Reference"; delete it and add the two files core.md's list lacks (versioning, secrets). |
| personal-allowlist-scout | 7 + 23 mandatory | 6 + 9 on need | Reads `reference.md` §1 only when the scan leaves commands unclassified. |

Rules that look droppable and aren't, kept through every move: "make it so" counts only as the whole message; `--no-cancel-runs` on a new PR's first run; the fast lane checks the whole diff since the last green commit; a stacked PR never merges the default branch by hand; the archive check runs on live state; model-tiers' review gate and "BLOCKED at gate"; orchestrate's `Proposed mode:` and `Reply` lines (the gate hook parses them); a dismissed dialog is never an answer.

## Cross-referencing

**Split `plan-execution.md` by reader.** Done in the second PR of the stack:

| New file | Takes | KB | Read by |
| --- | --- | --- | --- |
| `plan-tagging.md` | Tiers, checklists, Tag placement, Shape, Driver fit, Execution recommendation | 20 | tag-tiers, core.md, both drivers' fit check |
| `plan-models.md` | Model picker, price table (the one time-sensitive file, dated) | 18 | tagger, drivers, `token_tally.py` |
| `plan-waves.md` | No-thrash, Consolidation, wave annotation and title, Review beat, Review log | 20 | both drivers |
| `plan-markers.md` | STOP marker and Kickoff templates | 24 | model-tiers, `orchestrate_check.py` |
| `plan-progress.md` | Who updates progress, marking steps done, Status line, Final completion | 11 | both drivers, orchestrate completion |
| `plan-tokens.md` | Token accounting, Token line format, Token log, counting header | 17 | drivers, `token_tally.py` docs |
| `plan-cost.md` | Expected cost, Cost table | 17 | drivers at kickoff and completion |
| `session-handover.md` | Handing work to another session (with Order, the set digest, the baton pass), Printing a prompt in chat, Session lifetime and context | 23 | core.md, ship-pr, merge-train, codebase-review, orchestrate, `card_guard.py` |

The index keeps the Model-tier stop points intro, the review gate, STOP gate semantics and delegating (19 KB), and a "Where each section went" table, so a citation of the old file and section still resolves in one hop. The split moves text verbatim; trimming what's cold inside the new files (history, benchmarks, orchestrate-only rules that belong in the kit) is later work.

Code that reads the file or a heading moves with it: `token_tally.py` (`DEFAULT_TABLE`, the `### Model price table` heading, the first `| Claude Code |` row), `tests/orchestrate_check.py`, `tests/test-orchestrate.sh`, and `test_card_guard.py`'s "Handing work to another session" substring. lychee checks anchors in CI; quoted section names need a grep pass.

**Split `review.md` by reader:** `review.md` (tiers, layout, evidence, before and after, diagrams, the draft, ≈ 20 KB), `review-agent.md` (Giving feedback, Agent reviews on a PR, Fast lane, ≈ 12 KB) and `review-visuals.md` (visual changes, hosting, the private page, plan preview, review surfaces, ≈ 13 KB). A non-visual PR then reads about 32 KB less.

**Read a range, not the file.** Orchestrate already says "grep the heading, read to the next heading". That rule moves to core.md's Standards Reference line, so every cited section of `git.md`, `architecture.md`, `versioning.md` and the rest is read as a range, and each file over 100 lines gets a contents list of section, when to read it, and size.

**One index.** Three indexes route to the standards: core.md "Standards Reference", the `personal-standards` SKILL.md table, and `standards/README.md` (for people). The SKILL.md table goes; core.md's list is the agent's index.

## The stack

Each PR targets the one below it; the first targets `claude/wonderful-edison-qv5542` (#175).

1. **Budget and descriptions** (this spec): descriptions trimmed to routing, `context-budget.py` in `make test`, maintaining.md "Writing for context".
2. **Split plan-execution.md**, retarget every citation, move the range-read rule into core.md, drop the duplicate standards index.
3. **ship-pr under the cut**: hot path first, cold to `reference.md`, `review.md` split, review-guide and review-walk deduped.
4. **Plan skills**: model-tiers gates hoisted and cold moved; tag-tiers trimmed; orchestrate's adapter, resume and question splits.
5. **The rest**: merge-train, repo-baseline, secrets, codebase-review, release, makefile, allowlist-scout, handoff, media-preview, new-project, my-voice.

Each one lowers `context-budget.py`'s ceilings as its files shrink.

**Not in the stack**, as cards once it lands, since each changes a script and its tests: `pr_state.py` facts for a stacked PR's base, the last green commit and a merge-only head; `plan_state.py waves --write` and a shared `cost_table.py`, which retire the no-thrash and expected-cost prose from both drivers; `walk_state.py` for walk progress; `review_facts.py` printing whether the repo is private; and an eval suite (`claude plugin eval`) for description routing, so a trimmed description is tested, not judged.

## Re-measuring

`python3 agents/lib/context-budget.py` prints the description totals and fails on anything over budget. For a session's real load, use [session-floor.md](session-floor.md) "Appendix: re-measuring" and add the skill and standards reads from the transcript's tool results.
