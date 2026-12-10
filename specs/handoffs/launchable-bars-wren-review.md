Today a plan's milestones go in widening order (the narrowest working slice first, then wider), but nothing says where the product becomes usable by whom. Plans drift into "MVP", "phase 1" or "launch scope" lists, and the argument becomes what's in launch rather than what comes first.

This adds launchable bars to the milestone standard. A plan orders its milestones by priority and marks, on one `Bars:` line, the milestone after which the product is dogfoodable (the team uses it daily), friends & family-able (invited outsiders) and launchable (anyone it's for). Each milestone after a bar says why it waits. Building never pauses at a bar: whoever gets the product, on purpose or not, gets whatever is done. `personal-plan` writes the line and shows it in the plan review.

## Before and after

| In a plan | Before | After |
| --- | --- | --- |
| Milestone order | widening order | widening order, higher priority first |
| Who can use it when | unstated | `Bars: dogfoodable after m3, friends & family-able after m5, launchable after m7` |
| Milestone past a bar | nothing | `After launchable: <why it waits>` |
| A launch or freeze step | allowed | none: a bar is a readiness, not a gate |
| An app's own bar | n/a | allowed; never holds the product's bar |

## Review guide

Review tier: [study], because it changes the shape of every product plan `personal-plan` writes.
Blast radius: plans written after the plugin reloads; existing specs read as before (no `Bars:` line just means unmarked). Revert is safe.
Proof: none, a prose rule a reader judges.
Needs your call: `launchable` is defined as "anyone the product is for", not your "people outside the team", since friends & family-able now covers invited outsiders. Confirm, or say where the line sits.
Review time: ~6 min

1. [study] [`documentation.md`](LINK_DOC) "Launchable bars": the bar table, the one `Bars:` line, the why-it-waits line, no launch or freeze step, and platform bars that never hold the product's
2. [check] [`personal-plan/SKILL.md`](LINK_SKILL) step 2 and step 5: the plan writes the line by the standard and the Owner's review shows it, with no copy of the rule
3. [skim] [`personal-plan/reference.md`](LINK_REF) skeleton line, [`plugins/personal/README.md`](LINK_README)

## Validation

- `make -C agents -j4 -O validate test`: pass
- Docs: "Change what a skill does" applies (personal-plan now writes a `Bars:` line); `plugins/personal/README.md` updated, and no `README.md` or `plugins/README.md` example names widening order. "Change a rule a README quotes": no README quotes these lines.

<details>
<summary>MVB</summary>

Scored by `personal-mvb` on the proposal before writing.

- R1 keep · documentation.md "Launchable bars", priority order and one `Bars:` line · goal 3; a fixed one-line shape, loaded on demand
- R2 keep · each milestone past a bar says why it waits · goal 2; the order is what gets argued at plan review, so its reason sits where the Owner reads it
- R3 change (applied) · building never pauses · written as "no milestone or step is a launch, freeze or release gate", so a plan review can check it
- R4 keep · platform bars never hold the product's · goal 3
- R5 change (applied) · scope · internal plans (refactors, fix sets, the team's tooling) name no bar, so they carry no empty line
- R6 keep · `personal-plan` cites it in step 2, the review summary and the skeleton · upkeep, not overlap

</details>

<details>
<summary>Decisions</summary>

- Put it in documentation.md "Implementation Milestones", not solo.md or plan-waves.md: those cover how a run executes and how tiers group, and neither discusses milestone order. Widening order already lives here.
- Priority sits inside widening order, not over it: a milestone is still a vertical slice, and priority picks which widening comes next.
- `Bars:` sits at the top of `## Steps`, one line, so the bars are marked once and the milestones stay untouched by them.

</details>
