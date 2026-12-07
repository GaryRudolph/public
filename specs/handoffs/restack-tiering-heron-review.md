Today, when the PR under a stacked PR squash-merges, `restack.py` moves the upper PR onto `main` and prints `diff_changed`. Any real conflict resolved with `--finish` prints `diff_changed=true` unconditionally, and a clean restack prints true whenever another PR edited a line within three lines of this layer's changes (the patch-id included context). git.md, `personal-ship-pr` and the orchestrator all read true as "rerun `/code-review`; the root merges nothing on the earlier review". A plain conflict on an unstacked PR is treated differently: its resolution is tiered with `git show --remerge-diff`, and only a `[study]` resolution reopens anything.

This makes the restack path match. `diff_changed` now compares the layer's changed lines with zero context, `--finish` computes it instead of hardcoding true, and true means "tier what changed", not "re-review". `[skip]` and `[check]` keep the earlier review with no new `/code-review` or `/security-review`; `[study]` goes to the Owner (in a run, the root) and reopens review once decided.

## Before and after

| Restack outcome | Before | After |
| --- | --- | --- |
| Clean, only the base moved | review stands | review stands |
| Clean, another PR edited a nearby line | `/code-review` rerun | review stands |
| Conflict, both sides' entries kept | `/code-review` rerun | review stands (`diff_changed=false`) |
| Conflict, a few combining lines (`[check]`) | `/code-review` rerun | review stands, hunks in the report |
| Conflict that drops or picks a behavior (`[study]`) | `/code-review` rerun | Owner or root decides, then `/code-review` |

## Review guide

Review tier: [check], because it changes when the review loop reruns and what a script's output means.
Blast radius: agent-restacked stacked PRs; a resolution misjudged as `[check]` merges without a fresh agent review. CI still gates every push. Revert is safe.
Review time: ~6 min
Docs: "Change what a skill does" applies; the `plugins/personal/README.md` sections don't describe restack review, so nothing to update.

1. [check] [`restack.py`](https://github.com/GaryRudolph/public/compare/main...claude/tender-heisenberg-16760v#diff-79c259e798b2d37a818eed606ef41fadc45c9529a7fbde4e7bbb6b799620126e): `--unified=0` patch-id; the base saved beside the state file so `--finish` can compare; a restack an older copy started still finishes, reporting true
2. [check] [`test_restack.py`](https://github.com/GaryRudolph/public/compare/main...claude/tender-heisenberg-16760v#diff-7622842990c13eee3353f5d8f5922a3417c22e4b2e38da131a722708823edba0): the context case flips from true to false on purpose; three new conflict cases
3. [check] [`personal-ship-pr/reference.md`](https://github.com/GaryRudolph/public/compare/main...claude/tender-heisenberg-16760v#diff-6c160751bd8762e4926e0deac1eda2b03433cb2b71adc1aad47b15c5301d596d) "Restacking": how a restack is tiered (an interdiff, since a restack merge's remerge-diff also shows the base PR's changes)
4. [check] [`prs.md`](https://github.com/GaryRudolph/public/compare/main...claude/tender-heisenberg-16760v#diff-de0b513e5ab803a4fff797e366382cbd4d155c7438825a14e4c77edb42951cf4) "Stacks" items 4, 5 and 7 and the gate's "Clears" row, [`git.md`](https://github.com/GaryRudolph/public/compare/main...claude/tender-heisenberg-16760v#diff-2d643ebc49654b24a4c49da2465b6df6fe5e15b39be74a3ceb6d131befb175d8) "Stacked PRs", [`solo.md`](https://github.com/GaryRudolph/public/compare/main...claude/tender-heisenberg-16760v#diff-90d94b91fac2eaa17f731546ce27b5e27045eff03db8bd2912b8431870238ab2) "Stack instead of waiting"
5. [skim] [`scripts.md`](https://github.com/GaryRudolph/public/compare/main...claude/tender-heisenberg-16760v#diff-98fe154561ac1ea1fdafd72ca520bd7cc68cad3104cd570cdb659e69b6fd9881) "The restack script"

## Validation

- `make -C agents -j4 -O validate test`: pass
- `test_restack.py`: all 10 cases pass

## Rollback

Revert the squash commit. A restack started under this version and finished under the old one ignores the extra `restack-base` file in `.git`.

<details open>
<summary>[check] Decisions</summary>

- Context lines no longer count. The old test asserted a nearby edit reopens review on purpose, but three lines is an arbitrary line: an edit four lines away never did, and a plain conflict merge never re-reviews for it either. CI catches what breaks.
- Security review isn't rerun for any restack or conflict resolution. A resolution in a `[study]` area (where security areas sit) is already an exit to the Owner.
- A `[study]` change found in a walk rework (prs.md item 7) still reopens review: that's new code, not a resolution.

</details>

Assisted-by: Claude Code

https://claude.ai/code/session_01BNKwNaHukcXGeEVDFUmwAD
