# Final completion

Part of [`SKILL.md`](SKILL.md): read it when `plan_state.py` has no `next`
and the last review passed. The parent closes the plan, opens the draft PR,
hands the PR's watch to a small session, and ends. The rules it cites from
the plan standard are in `plan-progress.md` "Final completion (all groups
done)"; read that section alone.

When `plan_state.py` has no `next` and the last review passed:
1. Mark every step done and flip the todos; replace the Kickoff marker with
   `--- KICKOFF: plan complete ---` and Status with `<n>/<n> groups done |
   completed <date>`.
2. Replace the `(output est.)` lines of sessions that have ended with their
   `cost-state` totals (plan-progress.md "Final completion"), then add the Cost
   table's actual columns. A `cost-state` that covers several rows (the
   parent's own session, with every wave it launched) never replaces their
   lines; when one is found, at completion or by any later turn while the
   plan still exists, add one line under the Cost table, `Exact
   (cost-state, session <id>): ~$<costUSD>, covering <rows>.`, and leave
   the lines and the actual columns as they are.
3. Append the Completion summary (plan-progress.md "Final completion"), with every
   checkpoint, retry and fix-up under **Deviations from plan**, and its
   `Parent:` line: the parent's model, the escalations (`plan_state.py`'s
   `escalations`, plus the bullets under the handoff's **Escalations**
   heading: a count and each reason), the fix-ups (count and labels), and the spend against expected
   with the `escalations` row's share.
4. Write the final handoff, with the parent's last stretch in the Token
   log (`loop.md` "Token tally"); commit; push.
5. Print the completed Cost table and the Completion summary, then run
   `personal-ship-pr` step 1 here: the review-guide walkthrough and the
   draft PR. This session knows the change best, so the description is
   written here. A plan whose commits span repos opens one draft PR per
   repo, and each is handed on as below.
6. **Hand the PR's watch on and end**, as `personal-ship-pr` reference.md "Handing the watch on" says
   for a session over the threshold, whatever this session's size: by now
   the parent carries the whole run, and everything left is waiting on CI
   and reviews, each wake of which would re-send that context. On a runner
   with `create_session`, start a session with `source_url` the PR's repo,
   `source_revision` and `outcome_branch` the task branch, `model`
   `claude-sonnet-5-5`, `effort` `high`, `permission_mode` this session's
   (`get_session` with no id), title `[exec] Ship <owner>/<repo>#<n>`, and
   a prompt that opens with the header and preflight (session-handover.md
   "Handing work to another session") and says to subscribe to the PR,
   then run `personal-ship-pr` on it from step 2: `/code-review` at the
   PR's tier, CI, removing the plan and the handoff (or promoting what's
   durable to `specs/`) before marking it ready, rounds on any requested review, and
   merge-ready for the Owner. Carry any `Then start:` block over verbatim,
   and the header's `Digest:` line with `Digest row: c-<n>` in the body,
   never its `Queue:` line (`personal-ship-pr` reference.md "Handing the watch on" says why).
   Once the call succeeds, let go of the PR here (cancel any check-in,
   `unsubscribe_pr_activity`), report the new session's id, retitle 📌
   with it as the open child, and end. If the call fails, or the harness
   has no `create_session` (a workstation, Grok Build Desktop), keep the loop here, as
   `personal-ship-pr` says. Keep it here too when this session's mode
   isn't one a session can run the loop in unattended (`auto`,
   `acceptEdits` or `bypassPermissions`): a child in `default` waits on a
   permission prompt at its first tool call, and one in `plan` at plan
   approval, so nothing would watch the PR.

Until the ship session removes them, the plan and the handoff stay on the
branch: a pasted Kickoff prompt then finds `plan complete` and dispatches
nothing (`resume.md` "Resume").
