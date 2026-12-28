# personal-plan reference

Read the section `SKILL.md` names, when it names it.

## Skeleton

What `specs/<topic>.md` starts as. The sections are the ones solo.md "The
milestone file" lists; the planning session fills Goal, End state, Steps, the
planned PRs, Done when and Open questions, `personal-plan-tag-tiers` writes Shape and
Execution, and the root fills the rest as the run goes. An `Execute` plan
leaves out the run sections (SKILL.md step 4) and keeps `## Done when`.

    # <Title>

    Status: draft, <date>. Next: the Owner's review. Owner: needed, approval.
    Run branch: `<prefix>/<handle>/plan`
    Root: none yet
    Handle: <one short lowercase word>
    Budget: about $<N> for the run (API-equivalent). Spent: none.
    Optimize: unattended

    ## Goal

    <What done looks like and why, in a paragraph. For a set of fixes: the
    source (issue, PR, review record) and a "Not planned" line per declined
    item with its reason.>

    ## End state

    Known: <yes | partial | no>
    Where this goes: <the end state past this plan, in a line or two; for no, what would show it>
    Reuse goals: <what later work should reuse from this plan, or none>
    Built for it now (under ~10% extra): <what this plan builds toward it, or none>
    Deferred, with trigger: <what waits, and what brings it back>

    ## Shape

    <personal-plan-tag-tiers writes this>

    ## Execution

    <personal-plan-tag-tiers writes this; Chosen: goes in on approval>

    ## PRs

    | # | PR | Branch | Base | Steps | Tier, risk | State | Driver |
    |---|---|---|---|---|---|---|---|
    | 1 | - | `feature/m1-<slug>` | `main` | m1.s1-s2 | `[check]` | - | |
    | 2 | - | `feature/m2-<slug>` | `feature/m1-<slug>` | m2.s1 | `[study]` `[security]` | - | |

    Merge forecast (`<owner>/<repo>`: `Merge deploys: <value or none>`, `Merge prose rules: <value or none>`):

    - PR 1: root: <why>. Undo: revert the squash.
    - PR 2: Owner at S<k>: <why>. Undo: <how>.

    ## Done when

    Run on each PR's final head before it is merge-ready; the PR description says what it showed.

    - PR 1: <command or action, and what passes>
    - PR 2: read: <file, and what it has to say>

    ## Decision log

    None yet.

    ## Deviations

    None yet.

    ## Check-in queue

    None yet.

    ## Steps

    Bars: <the bars in order, e.g. dogfoodable after m3, launchable after m7; no line for internal work>

    ### ⬜ m1 - <Title>

    <The deliverable, in a line.>
    <After <bar>: why that bar doesn't need it; only for a milestone past a bar>

    #### ⬜ s1 - [tier] <Title>

    <What changes, in which files, and the checks that prove it done.>

    #### ⬜ s2 - Sitting S<n>: Close
    Trigger: every other step is done.
    Unblocks: nothing; it ends the run.

    Items:

    - the walk

    ## Open questions

    - **Q1. <The question.>** (a) <option> (Recommended): <why>. (b) <option>.

The `Optimize:` line, the `Merge forecast:` list and the sitting steps are
there only under the profile, and their formats are `personal-unattended`'s
[reference.md](../personal-unattended/reference.md) "The header line", "The
merge forecast" and "The sitting step"; a plan without the line has none of
them.

The header and the run sections are the shape
`personal-plan-orchestrate`'s [file.md](../personal-plan-orchestrate/file.md)
checks with `plan_state.py`, so an approved plan needs no edit before its run
starts. A step with no `State:` line is `todo`; the root adds the lines.

The Status line moves from `draft, <date>` to `approved <date>, not started.
Owner: not needed.` at step 6; after that only the run's own session writes
it. An answered question keeps its text and gains `Answered: (a), <date>.`
Branch names in the PRs table are a proposal; the root may change them and
records it.

## Cutting the run branch

The approved spec has merged to the default branch (SKILL.md step 6), so the
run branch needs no commit of its own: it is the default branch's tip, cut
fresh and pushed straight to the remote. The planning session never switches
branches or adds a worktree (core.md "Stay on the current branch").
`<default>` is the default branch.

    git fetch origin <default>
    git ls-remote --exit-code --heads origin <run branch>   # exit 2: absent, go on; a hit: stop (SKILL.md step 6)
    git show origin/<default>:specs/<topic>.md > /dev/null  # fails: the plan has not merged, wait
    git push origin origin/<default>:refs/heads/<run branch>

`<run branch>` is the header's `Run branch:` line.

The run branch then holds exactly what the default branch holds, the approved
spec included, whatever drafts this session's own branch carries. A root that
finds no run branch cuts it the same way ([`start.md`](../personal-plan-orchestrate/start.md)
step 2).

## The prompt

The header and preflight of [Handing work to another session](../personal-standards/standards/session-handover.md#handing-work-to-another-session),
then the one line. For an Orchestrate run:

    Repos: <owner>/<repo> (primary)[, <owner>/<repo>]
    Model: claude-opus-5-6 (/model opus), effort high (/effort high)
    On branch <run branch>.
    Preflight: before anything else, check that `git remote get-url origin` is the primary repo and that you run the model above (on a runner, get_session with no id; elsewhere, your system prompt). If either is wrong, do no work and recover as session-handover.md "Handing work to another session" says. Say in your first line the effort this wants, in case you aren't at it. Then check the run isn't running already: if the spec's Status line on the run branch (its `Run branch:` line) names a root session that get_session shows running, say so in one line and stop.
    Orchestrate specs/<topic>.md

For `Execute`, the `Model:` line is the session-handover.md tier table's
row for the plan's highest tier, the branch is the task branch the spec was
committed on, the done check reads `if the spec's steps are all done, say
so in one line and stop`, and the last line is `Execute specs/<topic>.md`.

No `Done when:`, `Queue:` or `Digest:` line, no `Then start:` block: the
plan's approval is the go, and the file holds the rest (solo.md "Execution
starts fresh").

## Starting the session

A project thread can't start a session. For Orchestrate, tell the Owner to say
`coordinate specs/<topic>.md` in the project chat. For Execute, ask the chat
(`message_coordinator`) for a thread with the printed prompt on its header's
model: the prompt's `On branch` line brings the spec over. Elsewhere, pick the
way by [Handing work to another session](../personal-standards/standards/session-handover.md#handing-work-to-another-session)
"Pick the way", with the spec PR's merge (Execute: the Owner's yes) as the one ask:

- **`create_session`**: `source_url` the primary repo, `source_revision`
  and `outcome_branch` both the branch the prompt names, `model` and
  `effort` from the header, `permission_mode` this session's (`get_session`
  with no id) and never `plan`, `title` `🔄 <handle>: <spec title> [<tier>]`
  (`[deep]` for an Orchestrate root, the plan's highest tier for Execute;
  `<handle>` is the header's `Handle:` line, and a plan whose header has none
  takes `[<tier>] <spec title>`), `prompt`
  the prompt. Then `get_session` the new id and report its link.
- **A card**: the same title and prompt, and a `tldr` that starts with the
  model and effort (`Opus high: run specs/<topic>.md on <run branch>`). The
  card's session takes this session's model until the Owner changes it
  under Options; the preflight catches one started as it came.
- **Neither tool**: the printed prompt is the hand-over.

Print the prompt every time as well ([Printing a prompt in chat](../personal-standards/standards/session-handover.md#printing-a-prompt-in-chat)),
for when a card is dismissed or the session fails to start: the title and
`/model`, `/effort` as prose above a `text` fence holding the whole prompt.

## A set of fixes

A list of items (a codebase review's issue, PR review comments,
`/code-review` output, a pasted list) becomes an ordinary plan, one
milestone per group:

1. **Read each item and the code it names.** Record the source in Goal.
   An item the code doesn't bear out, or that repeats an accepted finding,
   is declined: a "Not planned" line in Goal with the reason, shown in the
   review summary.
2. **One step per item**, or per handful of items that change the same
   lines. The step title carries the item's id (`#### ⬜ s2 - r9.f3 Retry
   the upload once`), so the preflight's done check and the PR find it. An
   item that needs a design before code gets a design step ahead of its
   fix, as `personal-plan-tag-tiers` "Propose splits" shapes it. An item
   that is a decision, not a fix, keeps its options and recommendation in
   its step; the plan doesn't decide it. The root does, at run time, by
   `personal-plan-orchestrate`'s reversible or one-way rule, and logs it.
3. **Group the steps.** Items that touch the same files or share a design
   go together; a group past about 400 changed lines, or one that mixes a
   `[study]` area with low-risk ones, splits (solo.md "PRs and merges").
   Each group is a milestone, and each milestone one PR, with its `Done when`
   line (SKILL.md step 2).
4. **Order the milestones in merge order**: records and rules before the
   code that cites them, shared helpers before their users, then low risk
   before high, with `[study]` and risk-tagged groups last so a slow one
   holds nothing behind it. A group that needs another's code stacks on it
   (solo.md "Stack instead of waiting on the Owner"); every other group's
   base is the default branch.
5. **Tier, review and start** as SKILL.md steps 3 to 6 say.

"Fix them unattended" approves the plan built from the list only when the
plan fixes exactly the listed items, declines none, and has no open
question: then commit, push and open the spec PR without asking, and its
merge starts the run as SKILL.md step 6 says. Anything else goes
through the review as usual.
