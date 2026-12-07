# Plan waves

How tagged steps become waves: the no-thrash rule. Part of the plan-execution standard; [plan-execution.md](plan-execution.md) is the index and holds the rules every reader needs (the fail-closed rule, delegating). A run has no wave markers, wave titles or per-wave review: the milestone file records steps and PRs ([`file.md`](../../personal-plan-orchestrate/file.md)), and the reviews are [solo.md](solo.md#review-in-three-layers-each-once)'s.

## No-thrash rule

The no-thrash rule runs at the **execution-grouping layer**, not the tagging layer. Tagging (owned by `personal-plan-tag-tiers`) records the honest complexity of each step and is **never** rewritten for thrash reasons, so a `[fast]` step stays `[fast]` in the plan so the true shape of the work stays visible. The no-thrash rule only decides how the tagged steps are grouped into **execution waves** and which model tier each wave runs on. The root applies it when it chooses how each wave runs (`personal-plan-orchestrate`, [`waves.md`](../../personal-plan-orchestrate/waves.md)); the tagging skill counts prospective waves with it only to pick a mode.

Walk the tagged steps in order and collect consecutive same-tier steps into candidate waves. Then decide wave boundaries:

1. Always split (start a new unit) at any boundary involving `[xdeep]`. `[xdeep]` work stays in its own waves, so its premium is spent only on the steps that earned the tag.
2. Always split at any `[deep]` ↔ `[exec]` boundary.
3. Always split at any `[deep]` ↔ `[fast]` boundary.
4. **Conditionally** split at an `[exec]` ↔ `[fast]` boundary:
   - If the `[fast]` block has **≥ 3 contiguous fast steps**, keep it as its own wave and split.
   - Otherwise, **fold those fast steps into the adjacent `[exec]` wave** (no split): they execute on the `[exec]` model so a short run doesn't pay for its own unit, but their `[fast]` tags stay in the plan untouched. Folding is an execution-grouping decision, never a re-tag.
5. After folding, re-merge adjacent waves of the same **execution tier** before starting units.

**Execution tier vs. tag.** A wave's *execution tier* is the model it runs on; a step's *tag* is its honest complexity. They usually match. They differ only when a short `[fast]` run is folded into a neighboring `[exec]` wave: those steps keep their `[fast]` tags but execute at `[exec]`. Which model a unit runs on keys off the **execution tier**, never off a tag that has been folded.
