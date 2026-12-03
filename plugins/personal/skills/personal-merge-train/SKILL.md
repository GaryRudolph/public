---
name: personal-merge-train
description: >-
  Run a set of fixes unattended as a merge train: decide each item by the
  standards (fix, decide and record, ask the Owner, defer, decline), group
  them into PRs, stack each PR on the one before in merge order (or cut
  each from the default branch where the repo's own agent rules make a
  stack costly; the Owner picks, up front), build each
  in a fresh worker on its tier's model, drive every PR to merge-ready with
  personal-ship-pr, and keep a digest page with the merge order and a
  ledger of the decisions made for the Owner, each with a checkbox. When
  the Owner merges a PR, the next one is brought up to date with the
  default branch by a merge commit (scripts/restack.py for a stacked car,
  a plain merge for one cut from the default branch) so it merges
  cleanly. Asks the Owner only
  once, up front, for the calls that are theirs, besides any confirmation
  the repo's own rules want at the moment of an action. Sources: a
  personal-codebase-review register and tracking issue, a walk's outcomes,
  a plan's PR list, a list of issues. Triggers: "fix them unattended",
  "make everything merge ready", "chain the branches", "keep a digest",
  "merge train", "decide for me and keep a digest", "run the remediation
  unattended".
---

# 🚂 personal-merge-train

Many PRs, one ask. The Owner hands over a set of findings or issues and
comes back to a page that says which PR to merge next and what was decided
for them. By default every PR is stacked on the one before it, in the order to merge,
so each is tested with everything ahead of it and its diff shows only its
own change.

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
  run on a stacked PR (its base is the car before), so that car gets CI
  only after its restack.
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

- **Stacked line** (this skill's default): each car on the one before,
  with whatever the repo asks for a PR whose base isn't the default
  branch.
- **Cars off the default branch**: every car cut from the default
  branch, numbered in merge order; after car k merges, the default
  branch is merged into car k+1. Each PR targets the default branch, so
  it opens without an ask and gets the full checks, but hot files can
  conflict at merge time and a car isn't tested with the cars ahead.
- **Stacked, with the repo's ask at each gated step**: the train stops
  at every one of them, so it isn't unattended. Say how many asks.
- **Change the rule first**: a PR to the repo's rules as its own siding,
  when the rule has no reason to cover the train. The rule binds until
  that PR merges.

For a gated action that doesn't shape the train (opening or ticking the
tracking issue, deleting a branch), the options are: take the repo's ask
when the step comes, leave it to the Owner as a line in the final report,
or change the rule first.

Recommend one, first and marked `(Recommended)`. When the recommendation
goes against this skill (anything but the stacked line, or anything that
stops the train), say why in the question itself: the rule and bullet it
follows, and what following the skill would cost here (`AGENTS.md 9 lets
an agent open PRs into main only, so a stacked line is 6 two-confirmation
asks, and plan.yml plans no PR whose base isn't main`). Build the train on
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
row at every car transition, then the row it changes.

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

**Ask once, up front.** Collect every `ask`, and every choice from
"Where the repo's rules and the train differ", and put them in choice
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
- **Stacking.** Car 1 is cut from the default branch; every later car is
  cut from the tip of the car before, and its PR's base is that car's
  branch. Why a line, not a fan: each car is tested with everything ahead
  of it, hot files (specs, man pages, changelog fragments, lockfiles) can't
  conflict between cars, and the Owner has one order to follow. Where
  section 1 settled on cars off the default branch (the Owner's answer,
  or the recommendation while it's open), every car is cut
  from the default branch and its PR's base is the default branch; the
  order is the same. A car that needs an earlier car to build or pass
  (a shared helper, a rule it cites) isn't cut until that car merges,
  then from the updated default branch; if most cars depend on each
  other, say so in the shape question, since this shape then runs one
  car at a time.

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

A car's worker starts once the car before has its commits (not once it's
merged or shipped), so workers run one behind another while ship loops run
side by side.

1. **Worker.** A fresh subagent on the car's model, in its own clone under
   the scratch directory (`<scratch>/train/<car>`), not a worktree. A car off the
   default branch is cut from the default branch. A stacked car needs the
   car before's branch, which a clone of the default branch lacks: fetch
   it by name and cut the car's branch from it. The brief is reference.md "Worker
   brief": items, files, the repo's gates, the tests to add, no pushes,
   commit when done.
2. **Load.** At most two local gates at once, fewer on a small machine. A
   test that times out under load is environmental: rerun it, never raise a
   timeout or update a golden to get green.
3. **Review the car.** Read the worker's summary and the diff stat, not the
   whole diff; check its gate passed in its own clone. Push the car's branch
   from the clone.
4. **Ship it.** Open the draft with the base section 3 set (the car
   before's branch, or the default branch for cars off it) and the body's
   train line (reference.md "PR body"), then run
   `personal-ship-pr`. Pass `/code-review` the PR number, never a branch:
   a branch review reads this session's checkout. Fixes from `/code-review`
   and Copilot go back to a worker at the car's tier in the car's clone;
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
6. **A fix push to an earlier car** doesn't cascade down the train. The
   restack at merge time takes the car before's final head and absorbs it.
   Only when a later car needs that fix to build or pass does it merge the
   car before's branch in (a merge, never a rebase).

Update the digest's rows at each change of a car's state:
`pending`, `draft`, `ready`, `merged`, `held`.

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
base; the decisions ledger, each with a checkbox and how to undo it; the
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
On a stacked train, GitHub's merge button on a later car would merge it
into the branch of the car before, not the default branch; the digest
says so.

Park as `personal-ship-pr` does, with one watch for the whole train. When
car k merges:

1. **Base** (stacked cars). If the repo deletes merged branches, GitHub moves car k+1's
   base to the default branch. Otherwise set it (`update_pull_request`).
2. **Restack** (stacked cars). In car k+1's clone, fetch the default branch and
   `pull/<k's number>/head`, then run

   ```bash
   python3 -I "${CLAUDE_PLUGIN_ROOT}/skills/personal-merge-train/scripts/restack.py" \
     --squash <k's merge_commit_sha> --base-head <k's head.sha> --message "<subject + trailers>"
   ```

   It writes the merge a rebase onto the squash commit would have produced,
   as a merge commit, so review threads and the reviewed commit survive.
   Exit 0: push. Exit 3: what's left are real conflicts with other PRs on
   the default branch, not with car k; resolve them, tier the resolution
   as `personal-ship-pr` "Tier the resolution" says, run `restack.py
   --finish`, push. Exit 2: read `result=` and fix the precondition.

   Cars off the default branch skip steps 1 and 2. If car k+1 is
   already cut: in its clone, `git fetch origin <default>` and merge
   `origin/<default>` (a merge, never a rebase), so car k's squash
   commit is in it; resolve as `personal-ship-pr` "Keeping up with the
   base" says, and push. If it was waiting on car k (section 3), cut it
   now from the fetched default branch and run it through section 4
   like any car; it stays `pending` until then.
3. **Gate.** Run the local gate, wait for CI. The restack counts as a base
   merge for `personal-ship-pr`: no new `/code-review`, no Copilot round.
4. **Report.** Set car k `merged` and car k+1 `ready` (or why not: a car
   cut only now is `pending` until section 4 ships it) in the
   digest's rows, tick the tracking issue (or, where section 1
   left that to the Owner, list it for the final report), and notify:
   `<repo>#<k+1> next: base updated, CI green`.

If the Owner merges out of order and a car lands in the branch of the car
before, its changes ride in that car's PR: mark it `merged`, note where it
went, and carry on.

## 7. Wrap up

When every car has merged or been held:

- The tracking issue: every item ticked with its PR, or left open with
  why.
- Deferred and held items: cards at their tiers (reference.md "Cards").
  The card guard needs the tier in the title and the `Model:` and
  `Preflight:` header lines.
- The digest's `meta/run.updated`: the final state.
- The final report: the merged PRs in order, the ledger count, the held
  and deferred items with their cards, the spend, and `personal-ship-pr`'s
  "Review due" line where it applies.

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
line.

## Status

The status line and title follow `personal-ship-pr` "Status", with the
train's subject: `🔄 Train <topic>: car 3 of 7`, `⏳ Train <topic>: 4 of 7
merge-ready, waiting on you to merge #321` (waiting on the Owner to merge
is ⏳, not ❓: nothing is asked), `🏁 Train <topic>: 7 of 7 merged`.

## Don't

- Don't rebase or force-push a car that has a PR: restack merges.
- Don't hold every car's diff in this session's context: workers write
  and fix, this session decides, orders and reports.
- Don't decide what the rubric marks the Owner's, and don't skip a repo's
  own Owner gate: hold that car and ask.
- Don't raise a timeout, a budget or a golden to get a car green.
- Don't merge, queue or enable auto-merge, or tick the Owner's boxes.
