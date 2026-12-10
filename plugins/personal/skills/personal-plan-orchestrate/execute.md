# Execute

For a session whose prompt is `Execute specs/<topic>.md`: a plan small
enough for one session
([solo.md](../personal-standards/standards/solo.md#execution-starts-fresh)).
One session, on the model and effort its header names (the model picker
row of the plan's highest tier), works the steps in order. It starts no
session or card, and keeps no run bookkeeping beyond the spec's step
markers. It may use a subagent if it decides to; nothing in the plan or the
prompt steers it either way, the per-step lines of a `this session with
subagents` recommendation included. A subagent it starts gets its brief and
git instruction as
[Delegating execution to subagents](../personal-standards/standards/plan-execution.md#delegating-execution-to-subagents)
says.

1. **Preflight** as the header says
   ([session-handover.md](../personal-standards/standards/session-handover.md#handing-work-to-another-session)):
   the repo, then the model. Then size the plan by `SKILL.md` "Which role
   you are": a plan that needs a root isn't run here.
2. **Branch.** Work on the branch the session started on, which holds the
   approved spec (on a runner, the assigned branch:
   [git.md](../personal-standards/standards/git.md#task-branches-and-shared-branches)).
   Check the git email first (core.md "Verify git email").
3. **Each step, in order.** Do it, run the repo's checks until they pass,
   and commit it (`m1.s2 <imperative subject>`, your paths only), pushing on
   a runner. In the same commit mark the step done in the spec
   ([documentation.md](../personal-standards/standards/documentation.md#steps-within-a-milestone),
   "Marking complete") and keep the spec's `Status:` line current.
4. **Don't pause between steps.** The plan's approval covers them (core.md
   "Wait for approval"). Where a step carries a `Checkpoint:` line, post an
   FYI checkpoint when it finishes and keep going
   ([collaboration.md](../personal-standards/standards/collaboration.md#three-ways-to-reach-the-owner)).
   Take a reversible call the plan left open, and list
   it under "Decisions to confirm" in the PR description with how to undo
   it. Stop and ask only for what
   [solo.md](../personal-standards/standards/solo.md#when-it-involves-the-owner)
   calls stop the line. A question with no answer stays unanswered.
5. **Beyond the plan.** A follow-up found on the way rides along when
   [git.md](../personal-standards/standards/git.md#creating) "Related work
   rides along" lets it. Otherwise add it to the spec as a new step, left
   open, and name it in the final report. No card.
6. **Ship.** Run
   [`personal-ship-it`](../personal-ship-it/SKILL.md) from its step 1. The
   PR carries the spec with its markers, so `main` gets the spec in the
   plan's one PR. An Execute session runs no merge gate and merges nothing:
   its PR stops at merge-ready for the Owner.
