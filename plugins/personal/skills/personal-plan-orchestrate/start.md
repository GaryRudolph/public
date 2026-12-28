# Start and resume

One procedure for a new run, a resumed run and a takeover: the file says
which it is. It asks the Owner nothing, since approving the plan approved
the run
([solo.md](../personal-standards/standards/solo.md#when-it-involves-the-owner)).
The root runs it in its session's first turn, then goes on at `SKILL.md`
"Every wake" step 4.

1. **Preflight.** The header's repo and model, as any handed-over session
   checks them
   ([session-handover.md](../personal-standards/standards/session-handover.md#handing-work-to-another-session)),
   and the git email (core.md "Verify git email").
2. **Find the run branch and the live file.** `git fetch origin` first, then
   `python3 -I $K/find_run.py <topic>`, which lists the remote branches whose
   spec names them as its `Run branch:`.
   - The prompt names a branch (`On branch <run branch>`), or the script lists
     one that isn't `finished`: that branch holds the live file. Of two, it is
     the one whose `root` isn't null. A `finished` one is an earlier run.
   - Otherwise this is a new run: the approved spec is already on the
     default branch (the Owner merged the spec PR before the run started,
     [solo.md](../personal-standards/standards/solo.md#the-milestone-file)),
     so cut the branch its `Run branch:` line names fresh from
     `origin/<default>` and push it (on a runner, the assigned branch is the run
     branch: fast-forward it to `origin/<default>` instead of cutting, as the
     next bullet does; a project thread granted the push is the exception: it
     keeps the named branch,
     [`adapters/claude-project.md`](adapters/claude-project.md)). Check the
     handle before the cut ("The handle" below). If `specs/<topic>.md` is not
     on the default branch, stop and say the plan has not merged.
   - On a runner the root works on its assigned branch. When the live file
     is on another branch, fast-forward the assigned branch to it
     ([git.md](../personal-standards/standards/git.md#task-branches-and-shared-branches),
     `On branch X`). The assigned branch is the run branch from here, and
     step 4 rewrites the `Run branch:` line. A project thread granted the
     push is the exception: it keeps the named branch
     ([`adapters/claude-project.md`](adapters/claude-project.md)).
   - On a workstation with a shared branch checked out and no run branch
     yet, propose the named branch and wait for the yes (core.md "Cut a task
     branch off a shared branch"). A start asks nothing else.

   Read the spec from the run branch, never the default branch, once the
   run branch exists: only the run branch carries the run's changes to it,
   and the default branch's copy stays at the version the Owner approved
   until the closing PR. At a new run's start the two are the same.
3. **Read the file**: `python3 -I $K/plan_state.py specs/<topic>.md`, then
   the file itself. Fix its `problems` first, since the root is its writer
   ([`file.md`](file.md) "Shape"). A plan that lacks what a run needs gets
   it now, each addition logged as a decision:
   - no tier tags or `## Shape` section: read and follow
     [`personal-plan-tag-tiers`](../personal-plan-tag-tiers/SKILL.md)
     (user-invoked only, so not through the Skill tool);
   - no `## PRs` table: group the steps into PRs by risk, so low-risk
     changes land on their own and `[study]` work stays small and separate:
     one PR per milestone only when the milestone is one risk
     ([solo.md](../personal-standards/standards/solo.md#prs-and-merges)).
     Under `Optimize: unattended`, shape them as
     [`personal-unattended`](../personal-unattended/SKILL.md) "Shaping PRs
     for the gate" says;
   - no run sections: add them empty;
   - no budget: write `Budget: none set.` and queue a `decision` item.
4. **Settle who the root is**, from the `Root:` line.

   | The line names | Do |
   | --- | --- |
   | Nobody | A new run. Write this session's id and link, the run branch, and the handle if the file has none (below) |
   | This session | A wake after a compaction or a restart. Go on |
   | Another session that the harness shows failed, disconnected, archived or gone | Take the run over (below) |
   | Another session, and the prompt names the run branch or says to resume or take over | The Owner is moving the run here. Take it over |
   | Another session that looks healthy, and a prompt that does neither | A second start of the same run. Do nothing. Say `Run <topic> has a live root, <id>.` with the resume prompt below, and end |

   A healthy root is idle at every wait, so an idle root alone is no crash.

   **The handle.** A handle is taken when another run's session titles carry it,
   or `find_run.py <topic> --handle <word>` lists a branch that isn't this
   run's. On a new run, a file that already has a `Handle:` line keeps it
   (`personal-plan` writes one with the header) unless it is taken: then pick
   another, rewrite `Handle:` and a `Run branch:` line that carries it, and log
   a Deviation. A run branch already cut is pushed again under the new name
   (`git push origin origin/<old>:refs/heads/<new>`), the old one left for the
   Owner to delete. One without it gets one now: a short lowercase word of the
   root's choosing (a bird or a river: `plover`) that isn't taken,
   written as the header's `Handle:` line ([`file.md`](file.md) "Header") in
   this step's commit and never changed. A resumed or taken-over run whose
   file has no `Handle:` line stays without one: nothing migrates a run
   already going, and its sessions keep the titles without a handle
   ([`briefs.md`](briefs.md) "Titles"). Once the file has a handle, the
   root retitles itself to `<emoji> <handle>: <what it does> [<tier>]` with
   the status emoji it holds.

   **Taking over.** Write this session on the `Root:` line (and the `Run
   branch:` line when step 2 moved it), log a Deviation naming the old root
   and why, commit and push. Then tell every live child the file names the
   new id and the run branch ([`briefs.md`](briefs.md) "Messages to a
   child"): children report to the root's id, and this is the one place it
   changes. Delete the old root's pending wake where the harness lists it.
   If the old root wakes anyway, it finds the lock moved and ends.
5. **Reconcile.** Facts beat the file. For each difference correct the
   file, and log a Deviation only where it changes what happens next.
   - **Steps marked `running`.** A subagent unit dies with its root's
     container, so its step is `todo` again; commits already pushed to its
     PR's branch still count. A child session keeps running without a root:
     ask the harness how it is.
   - **Children.** Every session the file names, plus every child the
     harness lists for this session. One the file lacks is recorded, or
     archived if it holds no unit. One that ended without reporting: read
     its last message and apply it as its report
     ([`waiting.md`](waiting.md) "Checking a child"). In a project, only the
     threads [`adapters/claude-project.md`](adapters/claude-project.md)
     "Children" names.
   - **Branches.** `git ls-remote origin <branch>` for each PR row (a row in
     another repo: that repo's URL in place of `origin`), against the commits
     the file records.
   - **PRs.** Each row's state on GitHub, found by the row's branch while it
     has no number: opened, marked ready, merged by the Owner, closed. A
     merge the root didn't make is `merged`; restack what sat on it
     ([`prs.md`](prs.md) "Stacks").
   - **The fallback wake.** One while a child runs, none otherwise.
6. **On a first start only**, read the repo's `AGENTS.md` and rulesets on
   the default branch for what an agent may do there: merges reserved, PR
   bases restricted, pushes limited to one branch. A forbidden action is
   never taken. One the plan assumed is a Deviation, and one the repo gates
   is a check-in item. Do this for every repo a PR row or a `Spec:` line
   names. Where the run's branches nest (`<prefix>/<handle>/...`), check the
   workflows' branch filters and the ruleset patterns too: `*` stops at `/`, so
   `claude/*` misses them. A miss is a Deviation, and a check-in item when it
   leaves a required check unrun or a protection off. Record whatever the prompt
   said beyond its one line
   (`SKILL.md` "Which role you are").
7. **Write the file**, commit and push. On a first start, tell the Owner in
   one short message: the file's URL on the run branch, the budget, the
   first wave, and that nothing is needed until the first check-in (unless
   step 8 opens S0).
8. **Under `Optimize: unattended`**, when the plan has a `Sitting S0` step
   that isn't `done`, open it now as a sitting
   ([`checkin.md`](checkin.md) "Under the unattended profile", step 1 on:
   its page is `personal-unattended` "Preflight" and "Building a sitting")
   and start nothing it `Unblocks:`. A resumed S0 that is `running` goes on
   from its page's ticks. Everything else starts as usual.

## Resuming by hand

A run whose root died resumes from the file. The Owner starts one session in
the repo on the root's model, with the header and:

    On branch <run branch>. Orchestrate specs/<topic>.md

In a project the Owner says "resume the run" in the project chat. Nothing
else is needed: steps 2 to 5 above find the rest. A root never hands
itself to a successor to shed context; it compacts
([solo.md](../personal-standards/standards/solo.md#sessions-and-worktrees)).
