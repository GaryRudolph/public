Today the standards never say why they exist, so nothing tests whether a rule earns its place, and they only grow. Outside a run, a session pauses after every step for a go, even on work that is easy to revert. An agent can reach the Owner in many shapes, and core.md carried copies of rules that live elsewhere.

This PR writes the purpose into core.md: three goals (less load on the Owner, trust in the what before execution, how the Owner builds), and the test that a rule earns its place only by lowering the Owner's net involvement through one of them. Agents reach the Owner in three fixed shapes (FYI, decision, action). On a task branch, reversible work keeps going, with FYI checkpoints instead of pauses. Plans gain an End state section and widening order. A new user-invoked skill, `personal-mvb`, audits rules against a six-item rubric. Its first sweep of core.md went through a walk with the Owner, and the answers are applied here. Plan: `specs/owner-interface.md`.

## Before and after

| Situation | Before | After |
| --- | --- | --- |
| Reversible step done, task branch, no plan | pause for a go | one-line FYI, keep going |
| Step fixes a shape later work builds on | pause, or nothing in a run | FYI checkpoint: what it locks in, what a redirect costs now and later |
| A decision for the Owner | a dialog, or the walk layout | walk layout, lettered reply line; a skill that names a dialog keeps it |
| A `Done when` line | permission to run | what done means |
| core.md | 14,477 characters (cap 14,500) | 13,781 |

## Review guide

Review tier: [study], because "Wait for approval" changes when every session stops to ask the Owner.
Blast radius: every agent session that loads the plugin; prose only, and a revert restores the old rules.
Review time: ~12 min
Docs: "Add a skill" applies, with the personal README section and the plugins README row added; "Change what a skill does" applies, with the personal-plan section updated; "Change a rule a README quotes" applies, with the standards README Collaboration entry updated; `specs/README.md` lists the spec.

1. [study] [`core.md`](https://github.com/GaryRudolph/public/compare/main...claude/great-ride-somi4j#diff-c1e2d2bf9b7fab8b83d3edd958794a2bf08b42577e5266e9ccf8a9673588c443): "Wait for approval" stops only for stop-the-line items and decisions, off a task branch it still pauses, and every fail-closed clause is unchanged
2. [study] [`collaboration.md`](https://github.com/GaryRudolph/public/compare/main...claude/great-ride-somi4j#diff-46e2351327766960eebb4b5e2a423ddf5770eb04a6454083dac6bb357b18b56c): "Three Ways to Reach the Owner" gives each kind one shape, and an FYI never waits
3. [check] [`plan-execution.md`](https://github.com/GaryRudolph/public/compare/main...claude/great-ride-somi4j#diff-e60c1d503447fa58c5d17cc350a5335d5c12bf1a5be635b6c17c97c284cf7b4e), [`session-handover.md`](https://github.com/GaryRudolph/public/compare/main...claude/great-ride-somi4j#diff-8ac0c14f5b05ec3289f01f23098584faf84364cbc482f6fd53c448a185d4ebb2), [`plan-tagging.md`](https://github.com/GaryRudolph/public/compare/main...claude/great-ride-somi4j#diff-8c8e34e48d11b407b58bce56a9dcb9a1bb4e6ee2747e2eaaa629c49a7d9ace05): no standard still says a session pauses after each reversible step
4. [check] [`personal-mvb/reference.md`](https://github.com/GaryRudolph/public/compare/main...claude/great-ride-somi4j#diff-87f425738e03d8d7ae78c5cb7894347ed414921a90bf96384276d5556ac4ae0b) and [`SKILL.md`](https://github.com/GaryRudolph/public/compare/main...claude/great-ride-somi4j#diff-49591af9e18205385b10a162dd238e2dd6ba461f433919bde672aa1f84a871c3): a fail on goal or net involvement can never give keep
5. [check] [`AGENTS.md`](https://github.com/GaryRudolph/public/compare/main...claude/great-ride-somi4j#diff-a54ff182c7e8acf56acfd6e4b9c3ff41e2c41a31c9b211b2deb9df75d9a478f9): `personal-mvb` runs on every proposed or changed rule here, scoped to the proposal
6. [skim] [`personal-plan`](https://github.com/GaryRudolph/public/compare/main...claude/great-ride-somi4j#diff-6f6de0703c09067f09319d701dfe5c8900e046dfa5c92b38b642e46694799b7a), [`documentation.md`](https://github.com/GaryRudolph/public/compare/main...claude/great-ride-somi4j#diff-b7882fb636b4c260c4fcfbe86d9ac43e05c6f0b703e7e1a6cbf4da3356116ed8), [`execute.md`](https://github.com/GaryRudolph/public/compare/main...claude/great-ride-somi4j#diff-c68013f6c471d02d05d9af03be8cadc8b3178f7cff8145ccd5cda581330d099f): End state, widening order, the `Checkpoint:` line
7. [skim] [`code-style.md`](https://github.com/GaryRudolph/public/compare/main...claude/great-ride-somi4j#diff-916815fa2f08b444e6b8d8b88e9ae28106b6538f1dc6154ed6192e022ddf9a79), [`personal-walk`](https://github.com/GaryRudolph/public/compare/main...claude/great-ride-somi4j#diff-4076d19072ebd3918b34ade59b119ed78ed680223650a9d57a2ddcff4444e1fa), five skills' citations, READMEs, the spec
8. [skip] [`personal-core.mdc`](https://github.com/GaryRudolph/public/compare/main...claude/great-ride-somi4j#diff-39a8d78a12609c027a769b918fbe42135cdb4da5ab7deaa55bb03bb12d504a79) (`make -C agents cursor-core-rule`)

## Validation

- `make -C agents -j4 -O validate test`: pass after every step and after merging `main` (context budget: core.md 13,781 characters, listed descriptions 4,585 of 4,600)
- The rubric's fixtures, scored cold by a subagent with the worked examples removed: baton pass `cut`, status emoji `keep` (after one rubric fix)

## Rollback

Revert the squash commit. Nothing outside this repo reads these files, and the plugin reloads at the next session start.

<details open>
<summary>[study] What the rubric and the walk decided</summary>

**personal-mvb on this PR's own rules** (m3.s2): keep 2 (the three kinds table, `Done when` defines done); change, applied 5 (the Checkpoint line, the FYI reply, "a decision stops only dependent work", the action row, plan-execution's restatement); cut, applied 1 (a third "no go needed" line); test 5, each to be settled by the next five sessions or three plans: reversible-means-go, the per-step FYI, the FYI template, widening order, and End state.

**core.md sweep** (m3.s3): 78 rules: 60 keep, 5 test, and the other 13 in 8 walk items. Outcomes:

| Item | Outcome |
| --- | --- |
| C59 dialog vs reply line | one rule: a decision ends on a reply line; skills that name a dialog keep it |
| C64 third "a question isn't a go" | cut |
| C58 🚶 and run-title clauses | cut (personal-walk, title_guard.py and briefs hold them) |
| C57 handed-to line | moved to session-handover.md |
| C29 versioning detail | trimmed to SemVer, release-only bumps, contract majors |
| C70 Safari dev tools | kept, and the rubric changed: a rule about the Owner's own tools stays always loaded |
| C76 docs-map clause | cut (each repo's AGENTS.md and the review guide's facts carry it) |
| C23 code-style.md copies | deduped against core.md |

Tests still open: C4, C5, C8 (readability, consistency, comments: build one feature with and without them), C48 (git email: check agent commits' emails), C72 (read the doctor: one runner session in a repo whose doctor fails).

</details>

<details>
<summary>Decisions</summary>

- The spec expected the baton pass to come out `cut` because it "added an Owner touch per handoff". The history shows one touch per set, fewer than the cards it replaced; it loses only against the run's root, which needs none. The verdict holds, and the rubric now compares each rule with the rule that would govern without it, never with nothing.
- Both scoring passes went to fresh subagents. The worked examples are the fixtures, so scoring them in this session would have proven nothing.
- Walk answers were applied in this session, as the spec's m3.s3 asks, though `personal-walk` normally hands fixes to a new plan.
- `main` was merged in, not rebased, because the branch was already pushed. The merge was clean, and nothing from `main` cites a renamed rule.
- Spend: about $16 of the $11 budget. The walk resent a large context each turn, and two cold-scoring subagents added to it.

</details>
