---
name: personal-merge-train
description: >-
  Runs a set of fixes unattended as a merge train: decides each item by
  the standards, groups them into stacked PRs, drives each to merge-ready,
  and keeps a digest of order and decisions. Use for "merge train", "fix
  them unattended", "decide for me and keep a digest", "make everything
  merge ready", "chain the branches".
---

# 🚂 personal-merge-train

Many PRs, one ask. The Owner hands over a set of findings or issues and
comes back to a page that says which PR to merge next and what was decided
for them. Cars start from the default branch and stack only where code
depends (section 3).

This skill adds the order, the decisions ledger, the digest and the restack.
Everything else is other skills, run as they are:
[`personal-plan-tag-tiers`](../personal-plan-tag-tiers/SKILL.md) tags each
car, [`personal-ship-pr`](../personal-ship-pr/SKILL.md) drives each PR,
[`personal-codebase-review`](../personal-codebase-review/SKILL.md) records
fix claims and statuses. [`reference.md`](reference.md) has the templates
and the rare branches each section names.

## What the ask approves

Asking for this run (any trigger above, or "decide based on my standards
and fix them") is the Owner's approval, recorded in the digest's `meta/facts` row, for:

- **Fixes in this session**, the exception the Owner asked for to
  `personal-codebase-review` keeping remediation out of the reviewing
  session. Fresh workers still write the code, never the reviewer's
  context.
- **Deciding what the rubric below allows.** `personal-codebase-review`
  says don't decide a `decision` finding; the Owner delegated the ones the
  rubric marks auto, each a ledger row with how to undo it.
- **Pushing one branch per car.** On a runner whose harness assigns one
  branch, the ask is the permission to push the car branches beside it
  (`fix/<slug>`, one per car). The assigned branch gets no train state:
  the run commits nothing of its own to the repo.
- **Not stopping between cars.** core.md's "Pause after each step" doesn't
  apply inside the train. It stops only at "Exits".

Starting car sessions is asked separately, in the up-front round
(section 2), as session-handover.md "Handing work to another session" asks
any set: `Start the cars as sessions (Recommended)` or `Run them here`.
That yes is the standing yes the cars' baton runs on.

It doesn't approve merging, queueing, enabling auto-merge, a step a
ruleset reserves, or anything the rubric marks the Owner's. Nor does it
lift a repo's own rules on what an agent may do (core.md "Standards
Precedence": project first): where they gate or forbid a step above,
section 1 finds it and the Owner picks the train's shape before any
branch is cut.

## 1. Facts and the digest

Before deciding anything, read:

- **The items.** Each finding, issue or step, and the code at its location
  on the latest default branch. Drop what the code no longer bears out
  (decline, with the reason).
- **The repo's merge facts.** Squash merging, `delete_branch_on_merge`, a
  merge queue, whether PRs must be up to date, and whether CI runs on a
  stacked PR (a `pull_request` trigger filtering `branches: [main]`
  doesn't; see "No CI on a stacked PR").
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

Read reference.md "Where the repo's rules and the train differ" whenever
section 1 finds a gated or forbidden action. A forbidden action is never
offered, whatever the Owner says. A gated one becomes one up-front
question (section 2), options from reference.md "Train shapes"; build on
the recommended one until answered. An answer never stands in for a
confirmation the repo wants at the moment of the action.

Then publish the digest (section 5) with `meta/run` and `meta/facts` and
no cars yet. Its database is the run's state, and nothing else is: after
a compaction or a respawn, find it (Artifact `list`, by its title) and
read its rows with `ArtifactData` before anything else. Write a `log/`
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
dialogs (core.md "Ask fixed choices in a dialog") once the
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
  A train can hold several stacks. Between a train's own cars only
  git.md's "The code depends on it" and "It fits" apply (reference.md
  "Stacks" says why, and what a car that needs two stacks does). Items
  that touch the same
  hot file (a spec, a man page, a lockfile) ride in one car where they
  can; otherwise the car behind gets the default branch merged in after
  the first merges. Under another shape, reference.md "Train shapes"
  says what changes here.
- **Sidings.** A car with no ties to the others that might be held or
  slow (an open question, a deep rework) is cut from the default branch
  instead and listed after the train: it merges any time and holds
  nothing.
- **Tiers.** Tag each car's steps (`personal-plan-tag-tiers`); the highest
  tag picks its worker's model and effort.

Section 3 only plans: nothing is cut or pushed until the repo-rule
choices in the up-front round are answered, since they set every base;
section 4 cuts them. An open item `ask`
holds only its car, which is planned last and cut after its answer.

Then fill the digest (section 5) with every car `pending`, the ledger
so far and the open questions, and report the train in the terminal with
its link (reference.md "Train report"). Then ask the up-front round (section 2). Unattended, the report
is not a stop; the questions hold only the cars they name, or the whole
train for a repo-rule choice.

## 4. Run each car

Two paths. **The baton path**, on a runner with `create_session` and the
Owner's yes to start the cars as sessions: each car is a session and the
train session ends. **The in-session path** otherwise (no
`create_session`, a session in plan mode, the Owner picked `Run them
here`): this session runs the cars, as below the baton path.

### The baton path

1. **Prompts.** Write each car's prompt from reference.md "Car prompt"
   (session-handover.md "Handing work to another session", "The baton
   pass"), the set named `train-<topic>`, with a `Then start:` block
   holding every car that waits on it. A stacked car's prompt says `{base}` for its base branch
   and `source_revision` (reference.md "Car prompt"). A car stacked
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
   row right after its call. A call that fails or times out is checked, tried once more, and
   otherwise becomes a card, and the train ends 📌 with it waiting:
   read reference.md "A car session that doesn't start" first. A car stacked
   on another starts once that one is out of draft and stackable (the
   early start in "The baton pass"), from its branch, as `source_revision`.
3. **End.** Write `meta/run.updated`, report the train with the digest
   link, retitle 📌 with the started cars as children ("Status"), and end
   the turn. Nothing here waits on a car: the cars' baton starts the rest,
   and the last car to reach 🏁 pings this session (`personal-ship-pr` reference.md "Child sessions"), which wakes it for section 7.

Each car session builds and ships its own PR under `personal-ship-pr`,
writes its own digest rows, restacks itself when the car below merges
(section 6), and starts its waiting cars at merge. "Both paths" below
holds in it too. A car off the default branch whose gate fails for want
of an earlier car's code moves into that car's stack before its PR opens
(the one `--onto` rebase allowed then) as reference.md "Moving into a
stack" says, rewrites its own `stack`, `base` and `order` rows, and logs
why in a `log/` row, which the wrap-up copies to the ledger. A question it raises
is its own to ask; the decisions ledger stays this session's, and a car
that must change the ledger asks the Owner instead of writing to it.

### Both paths

- **Load.** At most two local gates at once, fewer on a small machine. A
  test that times out under load is environmental: rerun it, never raise a
  timeout, a budget or a golden to get a car green.
- **Review the PR, not a branch.** Pass `/code-review` the PR number, never a branch:
  a branch review reads this session's checkout.
- **A gated step.** Where the Owner kept a repo's confirmation at a
  gated step (pushing the branch, opening a PR on a non-default base, a
  `gh` write), take it before that step, as the repo's rule says, and
  before handing the car to `personal-ship-pr`, whose standing approval
  covers its own loop only.
- **No CI on a stacked PR.** Where the repo's CI skips PRs that don't
  target the default branch, a stacked car's local gate stands in until
  its restack (git.md "Stacked PRs"; `personal-ship-pr` step 3 marks it
  ready on it). Its digest row says `CI after restack`; a workflow change
  is the Owner's call, suggested in the ledger, never made.
- **A fix push to a car in a stack** doesn't cascade up the stack
  (git.md "Stacked PRs"): the restack at merge time absorbs it.

Update the digest's rows at each change of a car's state or stack:
`pending`, `draft`, `ready`, `merged`, `held`.

### The in-session path

Read reference.md "The in-session path" before the first worker starts.

**End at long waits.** Before a wait likely to outlast the cache, a
session over about 150k tokens ends as reference.md "End at long waits"
says, with its question and one resume line: `Read the digest <URL> and
continue the train <topic> (personal-merge-train): subscribe to each open
car's PR first.`

## 5. The digest

Publish [`templates/digest.html`](templates/digest.html) as an Artifact
with the `db` capability (load `artifact-capabilities` first), then write
its rows with `ArtifactData` in batches: `meta/run`, `meta/facts`,
`cars/*`, `decisions/*`, `notes/*`, `log/*` (reference.md "Digest rows").
Later changes are row writes, not republishes. Ticks (`checks/*`) are the
Owner's; never write them. The page's merge instructions follow
`meta/run`'s `shape` and `defaultBranch`, so rewrite them when an answer
changes the shape.

Link it from the tracking issue (or the source issue) and from every car's
PR body. Where the harness has no Artifact tool, the run's state is the
tracking issue's body or a train file: read reference.md "Train file
(fallback)" before section 1 publishes, and on a respawn read the state
from where it says.

## 6. Merging and restacking

The Owner merges in order: the car the digest marks next, one at a
time, bottom first in a stack (git.md "Stacked PRs", "Merging"; the
digest warns beside each stack).

On the baton path, the car stacked on car k restacks itself in its own
session when its `personal-ship-pr` loop sees car k merge (its
reference.md "Restacking"), then
runs steps 3 and 4, and car k starts any off-default car that waited on
it. On the in-session path, steps 1 and 2 (the base and the restack, or
the merge into the next car off the default branch) are in reference.md
"6. Merging and restacking, steps 1 and 2"; then:

3. **Gate.** Run the local gate, wait for CI. The restack counts as a base
   merge for `personal-ship-pr`: no new `/code-review`, no review round.
4. **Report.** Set car k `merged` and car k+1 `ready` (or why not: a car
   cut only now is `pending` until section 4 ships it) in the
   digest's rows, tick the tracking issue (or, where section 1
   left that to the Owner, list it for the final report), and notify:
   `<repo>#<k+1> next: base updated, CI green`.

If the Owner merges out of order, read reference.md "Out of order".

## 7. Wrap up

When every car has merged or been held (on the baton path, when the last
car's ping wakes this session: read the digest's rows and each car's PR
first, since the ping is only the wake-up):

- The tracking issue: every item ticked with its PR, or left open with
  why.
- Deferred and held items: cards at their tiers (reference.md "Cards").
- The digest's `meta/run.updated`: the final state.
- The final report: the merged PRs in order, the ledger count, the held
  and deferred items with their cards, the spend, and `personal-ship-pr`'s
  "Review due" line where it applies.
- The close-out: `personal-ship-pr` reference.md "Archive check", once every car has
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
- A `personal-ship-pr` exit on a car (its "Exits").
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
