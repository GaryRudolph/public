---
name: personal-merge-train
description: >-
  Run a set of fixes unattended as a merge train: decide each item by the
  standards, group them into PRs, drive each to merge-ready with
  personal-ship-pr, and keep a digest page of the merge order and the
  decisions made for the Owner. Asks the Owner once, up front, besides any
  confirmation the repo's own rules want at the moment of an action.
  Sources: a personal-codebase-review register, a walk's outcomes, a plan's
  PR list, a list of issues. Triggers: "fix them unattended", "make
  everything merge ready", "chain the branches", "keep a digest", "merge
  train", "decide for me and keep a digest", "run the remediation
  unattended".
---

# 🚂 personal-merge-train

Many PRs, one ask. The Owner hands over a set of findings or issues and
comes back to a page that says which PR to merge next and what was decided
for them. Every car starts from the default branch. A car that needs an
earlier car's code is stacked on it, and cars stacked together are a
**stack**, named Stack A, Stack B and so on, merged bottom first. A train
can hold several stacks beside cars off the default branch; the digest
groups each stack under its name.

The train session doesn't stay open over the cars. Where the harness can
start sessions, each car is its own session that ships its PR and starts
the cars waiting on it when it merges (the baton pass), and the train
session ends once the first cars are started; elsewhere it runs the cars
itself but still ends at every long wait. Either way the digest's rows are
the run's state, so whoever picks the train up reads them first.

This skill adds the order, the decisions ledger, the digest and the restack.
Everything else is other skills, run as they are:
[`personal-plan-tag-tiers`](../personal-plan-tag-tiers/SKILL.md) tags each
car, [`personal-ship-pr`](../personal-ship-pr/SKILL.md) drives each PR,
[`personal-codebase-review`](../personal-codebase-review/SKILL.md) records
fix claims and statuses. [`reference.md`](reference.md) has the templates:
the digest rows (which are the run's state), the worker brief, the PR body
line, the cards.

## What the ask approves

Asking for this run (any trigger above, or "decide based on my standards
and fix them") is the Owner's approval, recorded in the digest's `meta/facts` row, for:

- **Fixes in this session.** `personal-codebase-review` keeps remediation
  out of the reviewing session; this run is the exception the Owner asked
  for. The code is still written by fresh workers, never in the reviewer's
  context.
- **Deciding what the rubric below allows.** `personal-codebase-review`
  says don't decide a `decision` finding; here the Owner delegated the ones
  the rubric marks auto, and each lands in the ledger with how to undo it.
- **Pushing one branch per car.** On a runner whose harness assigns one
  branch, the ask is the permission to push the car branches beside it
  (`fix/<slug>`, one per car). The assigned branch gets no train state:
  the run commits nothing of its own to the repo.
- **Not stopping between cars.** core.md's "Pause after each step" doesn't
  apply inside the train. It stops only at "Exits".

Starting car sessions is asked separately, in the up-front round
(section 2), as plan-execution.md "Handing work to another session" asks
any set: `Start the cars as sessions (Recommended)` or `Run them here`.
That yes is the standing yes the cars' baton runs on.

It doesn't approve merging, enabling auto-merge, a step a ruleset reserves,
or anything the rubric marks the Owner's. Nor does it lift a repo's own
rules on what an agent may do (core.md "Standards Precedence": project
first): where they gate or forbid a step above, section 1 finds it and the
Owner picks the train's shape before any branch is cut.

## 1. Facts and the digest

Before deciding anything, read:

- **The items.** Each finding, issue or step, and the code at its location
  on the latest default branch. Drop what the code no longer bears out
  (decline, with the reason).
- **The repo's merge facts.** Squash merging, `delete_branch_on_merge`, a
  merge queue, whether PRs must be up to date, and the CI triggers: a
  workflow whose `pull_request` trigger filters `branches: [main]` won't
  run on a stacked PR (its base is the car below it in its stack), so that
  car gets CI only after its restack.
- **The repo's gates.** The local gate (`make pre-commit`, or what
  `AGENTS.md` names), changelog rules, generated files, goldens, and any
  step the repo reserves to the Owner before implementing (a visual
  sign-off, a contract review).
- **The repo's rules on agent actions.** Read the default branch's
  `AGENTS.md` (and `CLAUDE.md`, `CONTRIBUTING.md`, the rulesets), not the
  task branch's copy. For each action the train takes, note whether the
  repo lets an agent do it unasked, gates it (a one-time ask, or a
  confirmation each time), or forbids it: pushing car branches beside the
  assigned one; opening a PR whose base isn't the default branch; changing
  a PR's base; opening the tracking issue, editing it and ticking its
  boxes; commenting and labelling; deleting a branch; running from car to
  car without stopping. Note too which checks a PR into a non-default
  branch misses (a plan, a guard, a required review).
- **The machine.** CPU count and, where the harness gives one, the
  session's end time. Say whether the run fits and, where the session
  shows its cost, what it has cost so far.

### Where the repo's rules and the train differ

An action the repo forbids is never an option, whatever the Owner
says: offer only the shapes that avoid it (cars off the default branch
avoid a non-default PR base). Where only some cars need it (a file
agents may not edit, a step the repo keeps for a person), those cars
leave the train: each becomes a card or a line for the Owner in the
train report, with the rule that stops it, and the rest run as a train.
Only when every car needs a forbidden action (the repo forbids pushing
anything but the assigned branch, or an agent opening PRs at all) is
there no train: say which rule stops it in the train report, offer the
route without a train (codebase-review's remediation cards), and exit
before any worker starts.

Each action the repo gates is a choice for the Owner, asked
in the up-front round (section 2) as one question. Give it two to four
options, each with what it costs in this repo: confirmations per car,
checks a car runs without, conflicts it moves to merge time, whether the
run stays unattended. Usual options for the train's shape:

- **Stacks only where code depends** (this skill's default): every car
  cut from the default branch, and a car that needs an earlier car's
  code stacked on it (section 3). Only stacked cars take whatever the
  repo asks for a PR whose base isn't the default branch; say how many
  are expected.
- **Cars off the default branch only**: no stacks. A car that needs an
  earlier car waits for it to merge and is cut then, so dependent cars
  run one at a time.
- **Stacked line**: every car on the one before, all one stack. Each car
  is tested with everything ahead and hot files can't conflict between
  cars, at the cost of a restack after every merge and a slow car
  holding every car above it.
- **Stacks, with the repo's ask at each gated step**: the train stops
  at every one of them, so it isn't unattended. Say how many asks.
- **Change the rule first**: a PR to the repo's rules as its own siding,
  when the rule has no reason to cover the train. The rule binds until
  that PR merges.

For a gated action that doesn't shape the train (opening or ticking the
tracking issue, deleting a branch), the options are: take the repo's ask
when the step comes, leave it to the Owner as a line in the final report,
or change the rule first.

Recommend one, first and marked `(Recommended)`. When the recommendation
goes against this skill (anything but stacks only where code depends,
or anything that stops the train), say why in the question itself: the rule and bullet it
follows, and what following the skill would cost here (`AGENTS.md 9 lets
an agent open PRs into main only, so each of the 2 expected stacked cars
is a two-confirmation ask, and plan.yml plans no PR whose base isn't
main`). Build the train on
the recommended options until the Owner answers. Whatever the answer, take
no action the repo forbids, and an answer here never stands in for a
confirmation the repo wants at the moment of the action. Record the
answer and its reason in `meta/facts` and as a ledger row.

Then publish the digest (section 5) with `meta/run` and `meta/facts` and
no cars yet. Its database is the run's state, and nothing else is: after
a compaction or a respawn, find it (Artifact `list`, by its title) and
read its rows with `ArtifactData` before anything else. Where section 5's
fallback holds the state instead, read the tracking issue's body or the
train file on the session's branch. Write a `log/`
row at every car transition, then the row it changes. On the baton path
the car sessions write their own rows (reference.md "Car prompt").

## 2. Decide each item

| Outcome | When |
| --- | --- |
| **fix** | Kind `fix`, or a `decision` decided below, and S or M sized |
| **decide (auto)** | A `decision` whose recommended option passes every rubric line below. Take the recommended option |
| **ask** | A `decision` that fails any rubric line, or a fix whose only good form does |
| **defer** | L sized, needs design before code, or would hold the train for little gain. A card at its tier |
| **decline** | The code doesn't bear it out, or it repeats an accepted finding |

The rubric. An auto decision must be all of:

1. **Reversible in one PR**: undoing it later is a revert or a small edit,
   with no migration, data change or published release in between.
2. **Inside the repo's own rules**: its specs, `AGENTS.md` and the
   standards already point this way; the decision only picks among options
   they allow.
3. **No contract break**: a published contract (CLI flags, exit codes, file
   formats, API shapes, tool schemas) keeps its existing behavior, unless
   the change makes the code match a spec that already says otherwise.
4. **No security, cost or budget call**: nothing that weakens a check,
   widens access, moves a size or spend budget, or adds a credential.
5. **No Owner gate**: nothing the repo reserves to the Owner before
   implementing.

Each auto decision is a ledger row: the call, why, and how to undo it.
Also ledger rows: every judgment the run made that the Owner might not
expect (scope folded into a car, a recommendation not taken, a limit kept
or bent, the run being unattended at all).

**Ask once, up front.** Collect every `ask`, every choice from
"Where the repo's rules and the train differ", and, on a runner with
`create_session`, the sessions question ("What the ask approves": its
description lists each car's title, model, branch and what it waits on),
and put them in choice
dialogs (four questions each, the recommended option first) once the
digest has the cars (end of section 3) and before any worker starts, so the
Owner answers with the whole train in front of them; several dialogs back
to back is fine, the repo-rule choices first. Each question names the car
it holds, or the whole train. An answer that changes the train's shape or
a car rewrites the digest rows before any branch is cut. While a question is open, its car is held at the back of
the train and the rest run; an answer that adds a rule (a severity
guideline, a naming rule) becomes its own car, ahead of the cars that
apply it. Questions found mid-run (a worker's `needs_info`) are asked the
same way, without stopping the other cars.

## 3. Build the train

- **Cars.** One logical change per PR (git.md). Items that touch the same
  files ride together; a car that would be L sized splits.
- **Order.** Records first (a review's own PR), then what later cars need:
  rules and specs before the code that cites them, shared helpers before
  their users. Then low risk before high: `[study]` cars and held cars go
  last, so a slow or rejected one holds nothing behind it. The order is
  the merge order; number the cars 1 to N.
- **Stacks.** Every car starts from the default branch, and its PR's
  base is the default branch. A car is stacked on an earlier car only
  when it needs that car's code (git.md "Stacked PRs"): known when
  planning (it calls a helper the other adds, or cites a rule it
  writes), or found when its gate fails on the default branch alone
  (section 4). A car stacked on another is cut from that car's tip and
  its PR's base is that car's branch. Cars stacked together are a
  **stack**: name stacks A, B, C in the order their first car merges,
  keep a stack's cars consecutive in the merge order, bottom first, and
  write the name into each car's `stack` row so the digest groups them.
  A train can hold several stacks. A car that needs cars in two different
  stacks waits until one stack has merged and the other's branch already
  holds it (the ancestry check in plan-execution.md "Order": the merged
  car's `head.sha` or `merge_commit_sha` is an ancestor of the remaining
  stack's top branch); until then the remaining stack's restack brings it
  in, or the car waits for that stack to merge too. Of git.md's four
  stacking rules, only "The code depends on it" and "It fits" (one
  chain, same repo, about four layers) apply between a train's own cars: the lower car's draft
  state and its time to merge are this session's own, its rework reaches
  the car above at the restack, and the train exists to keep cars moving
  before the Owner merges. Items that touch the same
  hot file (a spec, a man page, a lockfile) ride in one car where they
  can; otherwise the car behind gets the default branch merged in after
  the first merges. Where section 1 settled on cars off the default
  branch only, a car that needs an earlier car isn't cut until that car
  merges, then from the updated default branch; if most cars depend on
  each other, say so in the shape question, since this shape then runs
  one car at a time. Where it settled on the stacked line, every car is
  in Stack A.

Section 3 only plans: nothing is cut or pushed until the repo-rule
choices in the up-front round are answered, since they set every base.
Branches are cut in section 4, from those bases. An open item `ask`
holds only its car, which is planned last and cut after its answer.
- **Sidings.** A car with no ties to the others that might be held or
  slow (an open question, a deep rework) is cut from the default branch
  instead and listed after the train: it merges any time and holds
  nothing.
- **Tiers.** Tag each car's steps (`personal-plan-tag-tiers`); the highest
  tag picks its worker's model and effort.

Then fill the digest (section 5) with every car `pending`, the ledger
so far and the open questions, and report the train in the terminal with
its link: a table of car, title, items, tier and model, base; the count of
auto decisions; the repo-rule choices; and the held cars with their
questions. Then ask the up-front round (section 2). Unattended, the report
is not a stop; the questions hold only the cars they name, or the whole
train for a repo-rule choice.

## 4. Run each car

Two paths. **The baton path**, on a runner with `create_session` and the
Owner's yes to start the cars as sessions: each car is a session and the
train session ends. **The in-session path** otherwise (no
`create_session`, a session in plan mode, the Owner picked `Run them
here`): this session runs the cars, as below the baton path.

### The baton path

1. **Prompts.** Write each car's prompt from reference.md "Car prompt":
   the header with its queue line (`Queue: <train set> <n>[ after <m>]`,
   the set named `train-<topic>`) and `Digest:`, the car brief, the PR
   body's train line, and a `Then start:` block holding every car that
   waits on it (plan-execution.md "Handing work to another session", "The
   baton pass"). A stacked car's prompt says `{base}` for its base branch
   and `source_revision`, which the car that starts it fills in with its
   own branch (reference.md "Car prompt"), and its preflight checks the
   car below by this train's stacking rules (section 3), not all four of
   git.md's, so a merge-ready car below is still its base. A car stacked
   on car m waits on m; a car off the default
   branch that needs car m's code waits on m too and is cut after it
   merges. Cars with no wait start now, up to two to five open at once;
   past that, each further car with no wait gets one, written into its
   queue line (`after <m>`) and its row's `after`: m is a car started now,
   spread across them, and the car sits in m's `Then start:` block, so m
   starts it when m merges.
2. **Start.** Start the cars with no wait (`create_session`, the car's
   model and effort, `permission_mode` this session's, title `<n>
   [<tier>]: <title>`). Write each started car's `session` and `working`
   row right after its call. A call that fails or times out is checked as
   `personal-ship-pr` "After the merge" step 2 says (title and queue line,
   since a timeout may still have started it), tried once more, and
   otherwise becomes a card at the car's tier (its title, a `tldr` that
   starts with its model and effort, its prompt), with the row's `note`
   saying `card, not started` and the report naming it; the train then
   ends 📌 with that card waiting. A car stacked
   on another starts once that one is out of draft and stackable (the
   early start in "The baton pass"), from its branch, as `source_revision`.
3. **End.** Write `meta/run.updated`, report the train with the digest
   link, retitle 📌 with the started cars as children ("Status"), and end
   the turn. Nothing here waits on a car: the cars' baton starts the rest,
   and the last car to reach 🏁 pings this session (`personal-ship-pr`
   "Child sessions"), which wakes it for section 7.

Each car session builds and ships its own PR under `personal-ship-pr`,
writes its own digest rows, restacks itself when the car below merges
(section 6), and starts its waiting cars at merge. Items 2, 5 and 6 of the
in-session path hold in it too. A car off the default branch whose gate
fails for want of an earlier car's code moves into that car's stack as
item 1 says, rewrites its own `stack`, `base` and `order` rows, and logs
why in a `log/` row, which the wrap-up copies to the ledger. A question it raises
is its own to ask; the decisions ledger stays this session's, and a car
that must change the ledger asks the Owner instead of writing to it.

### The in-session path

A car's worker starts once the car before has its commits (not once it's
merged or shipped), so workers run one behind another while ship loops run
side by side.

1. **Worker.** A fresh subagent on the car's model, in its own clone under
   the scratch directory (`<scratch>/train/<car>`), not a worktree. A car off the
   default branch is cut from the default branch. A stacked car needs the
   branch of the car below it, which a clone of the default branch lacks:
   fetch it by name and cut the car's branch from it. When a car off the
   default branch fails its gate because it needs an earlier car's code
   (not because of a bug of its own), and the move keeps git.md's "It
   fits" rule (one chain: the car needs no second stack), move it into
   that car's stack before its PR opens: `git rebase --onto origin/<that car's branch>
   origin/<default>` (the one rebase allowed before a PR opens), rerun the
   gate, move the car right after that car in the order, and write its
   `stack`, `base` and order rows and a ledger row saying why. The brief is reference.md "Worker
   brief": items, files, the repo's gates, the tests to add, no pushes,
   commit when done.
2. **Load.** At most two local gates at once, fewer on a small machine. A
   test that times out under load is environmental: rerun it, never raise a
   timeout or update a golden to get green.
3. **Review the car.** Read the worker's summary and the diff stat, not the
   whole diff; check its gate passed in its own clone. Push the car's branch
   from the clone.
4. **Ship it.** Open the draft with the base section 3 set (the branch
   of the car below it in its stack, or the default branch) and the body's
   train line (reference.md "PR body"), then run
   `personal-ship-pr`. Pass `/code-review` the PR number, never a branch:
   a branch review reads this session's checkout. Fixes from `/code-review`
   and requested reviews go back to a worker at the car's tier in the car's clone;
   this session triages, and doesn't edit car code itself. Where the
   Owner kept a repo's confirmation at a gated step (pushing the branch,
   opening a PR on a non-default base, a `gh` write), take it before that
   step, as the repo's rule says, and before handing the car to
   `personal-ship-pr`: its standing approval covers its own loop, not a
   step the repo gates.
5. **No CI on a stacked PR.** Stacked cars only. Where the repo's CI skips PRs that don't
   target the default branch, the car's local gate stands in until its
   restack. Its digest row says `CI after restack`, and `personal-ship-pr`
   marks it ready on the local gate alone (its step 3 says so). Changing the workflow is the
   Owner's call: suggest it in the ledger, don't do it.
6. **A fix push to a car in a stack** doesn't cascade up the stack. The
   restack at merge time takes the final head of the car below and
   absorbs it. Only when a car above needs that fix to build or pass does
   it merge the branch below in (a merge, never a rebase).

Update the digest's rows at each change of a car's state or stack:
`pending`, `draft`, `ready`, `merged`, `held`.

**End at long waits.** This session still doesn't sit over a long wait.
Before any wait likely to outlast the cache (every car merge-ready and
waiting on the Owner to merge, an up-front answer, a car's `needs_info`),
a session over about 150k tokens writes the digest's rows and a `log/`
row, lets go of every car's PR (cancel its check-ins and watches,
`unsubscribe_pr_activity`, so their events stop waking this session), and
ends with its question and one resume line, `Read the digest <URL> and
continue the train <topic> (personal-merge-train): subscribe to each open
car's PR first.`, as plan-execution.md "Session lifetime and context"
says. A fresh session from that line subscribes, reads the rows first
(section 1) and goes on: a merge it finds is section 6 for the car
stacked on it.

## 5. The digest

Published at the end of section 1, and filled with every car `pending`
at the end of section 3, before the first question and the first worker,
so the Owner has the whole train to look at and check from the start.
Publish [`templates/digest.html`](templates/digest.html) as an Artifact
with the `db` capability (load `artifact-capabilities` first), then write
its rows with `ArtifactData` in batches: `meta/run`, `meta/facts`,
`cars/*`, `decisions/*`, `notes/*`, `log/*` (reference.md "Digest rows").
Later changes are row writes, not republishes. Ticks (`checks/*`) are the
Owner's; never write them. The page shows all but `meta/facts` and
`log/*`, which are the run's own state; its merge instructions follow
`meta/run`'s `shape` and `defaultBranch`, so rewrite them when an answer
changes the shape.

It shows, top to bottom: the next PR to merge and why it isn't ready yet;
the ladder in merge order with each car's state, tier, model, branch and
base, each stack's cars boxed together under "Stack A" and so on; the decisions ledger, each with a checkbox and how to undo it; the
Owner's calls and answers; the deferred items with their cards.

Link it from the tracking issue (or the source issue) and from every car's
PR body. Where the harness has no Artifact tool, the digest and the
run's state are the tracking issue's body: the same sections as task
lists, edited in place. Only if the repo also gates or forbids that issue
write, and the Owner didn't keep a confirmation for it, do they go in a
train file on the session's branch (reference.md "Train file
(fallback)"): write it at the end of section 1, commit and push it, and
again at every change the rows would get (core.md "Runner scratch rides
the branch"). Link it once from every car's PR body, as it opens, by its
path on the session's branch. Section 7 leaves it there, so the links
keep working with no later PR-body edits.

## 6. Merging and restacking

The Owner merges in order: the car the digest marks next, one at a time.
In a stack, GitHub's merge button on a car above the bottom would merge
it into the branch of the car below, not the default branch; the digest
says so beside each stack.

On the baton path, the car stacked on car k runs steps 1 to 4 for itself,
in its own session, when its `personal-ship-pr` loop sees car k merge
(git.md "Stacked PRs", "Who restacks"), and car k starts any off-default
car that waited on it. On the in-session path, park as `personal-ship-pr`
does, with one watch for the whole train. When
car k merges, steps 1 and 2 apply to the car stacked on it (car k+1 below
means that car), if any:

1. **Base**. If the repo deletes merged branches, GitHub moves car k+1's
   base to the default branch. Otherwise set it (`update_pull_request`).
2. **Restack**. In car k+1's clone, fetch the default branch and
   `pull/<k's number>/head`, then run

   ```bash
   python3 -I "${CLAUDE_PLUGIN_ROOT}/skills/personal-merge-train/scripts/restack.py" \
     --squash <k's merge_commit_sha> --base-head <k's head.sha> --message "<subject and body>"
   ```

   It writes the merge a rebase onto the squash commit would have produced,
   as a merge commit, so review threads and the reviewed commit survive.
   Exit 0: push. Exit 3: what's left are real conflicts with other PRs on
   the default branch, not with car k; resolve them, tier the resolution
   as `personal-ship-pr` "Tier the resolution" says, run `restack.py
   --finish`, push. Exit 2: read `result=` and fix the precondition.

   When nothing is stacked on car k (it was a stack's top car, or off
   the default branch), steps 1 and 2 don't apply; the next car in
   merge order is car k+1 from here. If it's already cut: in its
   clone, `git fetch origin <default>` and merge `origin/<default>` (a merge, never a rebase), so car k's squash
   commit is in it; resolve as `personal-ship-pr` "Keeping up with the
   base" says, and push. If it was waiting on car k (section 3), cut it
   now from the fetched default branch and run it through section 4
   like any car; it stays `pending` until then.
3. **Gate.** Run the local gate, wait for CI. The restack counts as a base
   merge for `personal-ship-pr`: no new `/code-review`, no review round.
4. **Report.** Set car k `merged` and car k+1 `ready` (or why not: a car
   cut only now is `pending` until section 4 ships it) in the
   digest's rows, tick the tracking issue (or, where section 1
   left that to the Owner, list it for the final report), and notify:
   `<repo>#<k+1> next: base updated, CI green`.

If the Owner merges out of order and a car lands in the branch of the car
before, its changes ride in that car's PR: mark it `merged`, note where it
went, and carry on.

## 7. Wrap up

When every car has merged or been held (on the baton path, when the last
car's ping wakes this session: read the digest's rows and each car's PR
first, since the ping is only the wake-up):

- The tracking issue: every item ticked with its PR, or left open with
  why.
- Deferred and held items: cards at their tiers (reference.md "Cards").
  The card guard needs the tier in the title, the model at the start of
  the `tldr`, and the `Model:` and `Preflight:` header lines.
- The digest's `meta/run.updated`: the final state.
- The final report: the merged PRs in order, the ledger count, the held
  and deferred items with their cards, the spend, and `personal-ship-pr`'s
  "Review due" line where it applies.
- The close-out: `personal-ship-pr` "Archive check", once every car has
  merged or been held. On the baton path it archives the cars' 🏁
  sessions as "Child sessions" says. A held car is a PR or card still open, a deferred
  item's card that hasn't started is a card waiting, and an apply or box
  left to the Owner that only the report names is a step left: each keeps the train 📌, naming it.
  A passed check is 🏁; the train never archives itself (its parent, or
  the Owner, does).

## Exits

The train stops only for the car in trouble and the cars behind it; cars
ahead keep shipping, and the Owner can merge them.

- An `ask` with no answer: hold its car (it's at the back already). A
  repo-rule choice with no answer holds the whole train.
- A repo rule that forbids an action every car needs: no train (section
  1, "Where the repo's rules and the train differ"). A car that alone
  needs one leaves the train; the rest run.
- A confirmation the repo wants at a gated step the Owner chose to keep
  (an ask per stacked PR): that car waits for it.
- A worker's `needs_info`, or a third failure on a car.
- A `personal-ship-pr` exit on a car: CI red on the default branch too, a
  call that's the Owner's, a `[study]` conflict, the round cap.
- A restack with a `[study]` resolution.

At an exit, save first (core.md "Save before you wait"): the digest's
rows, with a `log/` row saying why it stopped. Then one question or one report, with the status
line, and the resume line when the session is over the threshold
(section 4, "End at long waits"). On the baton path an exit is the car
session's own; it holds only that car and the cars waiting on it.

## Status

The status line and title follow `personal-ship-pr` "Status", with the
train's subject: `🔄 Train <topic>: car 3 of 7`, `⏳ Train <topic>: 4 of 7
merge-ready, waiting on you to merge #321` (waiting on the Owner to merge
is ⏳, not ❓: nothing is asked), `📌 Train <topic>: 3 cars started,
digest <URL>` on the baton path once it has started the cars and ended, `🏁 Train <topic>: 7 of 7 merged`, or
`📌 Train <topic>: 7 of 7 merged` while the archive check still finds a
card waiting or a step left for the Owner.

## Don't

- Don't rebase or force-push a car that has a PR: restack merges.
- Don't hold every car's diff in this session's context: workers (or the
  car sessions) write and fix, this session decides, orders and reports.
- Don't stay open over the cars: start them and end, or end at each long
  wait with the resume line.
- Don't decide what the rubric marks the Owner's, and don't skip a repo's
  own Owner gate: hold that car and ask.
- Don't raise a timeout, a budget or a golden to get a car green.
- Don't merge, queue or enable auto-merge, or tick the Owner's boxes.
