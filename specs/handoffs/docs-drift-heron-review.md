Today a repo's `AGENTS.md` `## Docs` table says which doc each kind of change updates "in the same PR", but nothing checks a PR against it, so docs drift until a codebase review on `main` catches them. lolay/infrastructure's last three reviews found milestone docs drift each time: rows existed and were missed (a Makefile companion doc, a releasing spec), and a spec still read "nothing built" after six steps of its milestone had merged, because a step's PR updates the plan's `(done)` markers, and the plan leaves with the PR.

This adds the check at PR time. `personal-review-guide` matches the diff against the docs map, updates every row that applies, and writes the result as a new `Docs:` line in the review guide; `personal-ship-pr` rechecks it before marking ready and at merge-ready. `review_facts.py` lists each row with the changed files its docs match (symlinks resolved); whether a row applies stays the agent's call. And a milestone step's PR now updates its spec's status for that step: done, its PR, and its apply or release where the repo has one. A separate end-of-milestone docs sweep was rejected: the milestone's codebase review already is one.

## Before and after

| | Before | After |
| --- | --- | --- |
| Docs map at PR time | only "in the same PR", unchecked | each row matched to the diff before ready; `Docs:` line in the guide |
| Docs map facts | none | rows, and the changed files each doc matches |
| A step's spec status | not mentioned; only the plan is marked | marked done with its PR, apply/release, and summary line, in the step's PR |
| Drift that slips past | codebase review only | still there, as the backstop |

## Review guide

Review tier: [check], because the PR loop gains a gate before ready and plan steps gain a spec update.
Blast radius: every PR an agent ships under these standards, in every repo; prose and a facts script, a revert is safe.
Review time: ~10 min
Docs: "Change what a skill does" applies; `plugins/personal/README.md` updated for both skills. "Change a rule a README quotes" applies; `standards/README.md` gains a Documentation bullet. Others don't apply (no skill added, no manifest, installer or top-level change).

1. [check] [`personal-ship-pr/SKILL.md`](https://github.com/GaryRudolph/public/compare/main...claude/dreamy-keller-fektca#diff-b6b86f5e3d025c550dd4a4f335a3b64a40d07953e1392be893da684f44abadfc): the recheck sits before ready, and a row that needs the Owner doesn't block it but is reported
2. [check] [`personal-review-guide/SKILL.md`](https://github.com/GaryRudolph/public/compare/main...claude/dreamy-keller-fektca#diff-0b87e113d584f9689845700823b0bae46fccd153048a18a96a23921bf26e7987): the agent reads "When you" against what the change does, and treats `not changed` as a fact, not a verdict
3. [check] [`review.md`](https://github.com/GaryRudolph/public/compare/main...claude/dreamy-keller-fektca#diff-271b89ce066f0a959ad0b8965d678702a86ace1d5573d06ac646d5ca3f7c540f): the `Docs:` line's rules agree with the two skills above
4. [check] [`documentation.md`](https://github.com/GaryRudolph/public/compare/main...claude/dreamy-keller-fektca#diff-b7882fb636b4c260c4fcfbe86d9ac43e05c6f0b703e7e1a6cbf4da3356116ed8): "The spec moves with the step's PR" covers PR link, apply/release and the summary line, and doesn't duplicate plan-progress
5. [check] [`plan-progress.md`](https://github.com/GaryRudolph/public/compare/main...claude/dreamy-keller-fektca#diff-06714ee49069c0358e41ff0617bee974c8ffba5bdfb9b9edf54f9a14913c1d8a), `plan-execution.md`: whoever marks the plan marks the spec in the same commit
6. [skim] [`review_facts.py`](https://github.com/GaryRudolph/public/compare/main...claude/dreamy-keller-fektca#diff-7a8854cb9e9a46d088a7f6d8dd8e1cf00071267bd6334a2f686ac67d5acc3e61), `test-review-guide.sh`: `<name>` is one path part, a trailing `/` a folder, a command in backticks isn't a path
7. [skim] [`core.md`](https://github.com/GaryRudolph/public/compare/main...claude/dreamy-keller-fektca#diff-c1e2d2bf9b7fab8b83d3edd958794a2bf08b42577e5266e9ccf8a9673588c443): two one-liners kept in step
8. [skim] [`plugins/personal/README.md`](https://github.com/GaryRudolph/public/compare/main...claude/dreamy-keller-fektca#diff-21377a66ca83881799f2f5ba51b698c8e27bad7da47396c97de2172c10f3b78b), `standards/README.md`, `reference.md`, the baseline PR template
9. [skip] `cursor/rules/personal-core.mdc` (`make -C agents cursor-core-rule`)

## Validation

- `make -C agents -j4 -O validate test`: pass (includes the review-guide suite with 9 new docs-map cases)
- `review_facts.py` on this branch: lists all 9 rows; `standards/README.md` matches through the symlink

## Rollback

Revert the squash commit. Nothing persists; PRs opened meanwhile just carry an extra `Docs:` line.

<details>
<summary>Decisions</summary>

- The check lives in the review guide, where the agent already reads the diff area by area; ship-pr only gates on its result. A script lists rows and paths; it never says a row applies.
- `pr_body_guard.py` doesn't require `Docs:`: it's judgment, and a repo with no docs map has nothing to say.
- An apply or release that runs after merge is written `apply: pending` and recorded by the next PR to touch the spec, since a PR can't record what happens after it merges.
- The spec rule lives in documentation.md "Steps within a milestone" (it owns spec conventions), with pointers from plan-execution.md and plan-progress.md where plan drivers read.

</details>
