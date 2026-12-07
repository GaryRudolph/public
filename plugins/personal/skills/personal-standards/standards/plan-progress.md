# Plan progress

Who marks a plan's progress and how. Part of the plan-execution standard; [plan-execution.md](plan-execution.md) is the index and holds the rules every reader needs (the fail-closed rule, delegating).

Inside a run, [solo.md](solo.md#the-milestone-file) wins: only the root writes the milestone file, whose `State:` lines, Status line and PR list are the progress record (`personal-plan-orchestrate`'s `file.md`), and a worker or child reports to the root instead of marking anything. The heading marks below apply in both: the root writes them in a run, and outside one the session that runs the step (an `Execute` session or a plan run directly) marks its own. A todo list in the harness is the session's own aid and needs no convention.

## Marking steps done

A new plan's executable headings start with an empty checkbox emoji, `⬜`, right after the heading marker. When a step finishes, switch it to `✅` and append ` (done)` to the end of the step's heading:

    #### ⬜ s1 - [exec] Wire search results to view model
    #### ✅ s1 - [exec] Wire search results to view model (done)

No strikethrough anywhere (`~~…~~` hides the heading from the parsers, which read it as an unfinished step with the ID `~~s1`). A plan without the leading emoji stays valid, and a tagged heading is done only by ` (done)`; the emoji is for the eye.

Rules:
- The emoji is a marker for people. ` (done)` is authoritative: where the two disagree (`✅` without ` (done)`, or `⬜` with it), the heading is done only if it ends in ` (done)`.
- The marker goes at the **end of the heading line**, after all other content, so it never collides with the tier-tag regex `^#+\s+.*\[(xdeep|deep|exec|fast)\]`.
- Done-step regex: `\(done\)\s*$`
- Incomplete steps: any tagged heading that does **not** match the done-step regex.
- ` (done)` and the leading `⬜` to `✅` switch are the sanctioned heading mutations besides the tier tag itself, and the fold below is the one other. The "do not rename/renumber" rule has an explicit carve-out for appending ` (done)` and flipping the emoji.
- The fold: at a check-in a finished milestone's step headings become one-line bullets in the file, and their bodies move to `specs/<topic>-history.md` (`file.md` in the `personal-plan-orchestrate` skill, "Folding a finished milestone"). Steps keep their ids.

The plan leaves with its PR. When its milestones come from a spec (`### m{N}` headings in `specs/`), the session that runs the step marks it in the spec in the same commit, and the PR adds its own link once it's open ([documentation.md](documentation.md#steps-within-a-milestone)).
