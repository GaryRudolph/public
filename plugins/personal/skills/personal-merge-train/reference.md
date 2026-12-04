# 🚂 personal-merge-train reference

Templates and rare branches for [`SKILL.md`](SKILL.md). Fill the
angle-bracketed parts.

Contents:

- [Train file (fallback)](#train-file-fallback): no Artifact tool.
- [Worker brief](#worker-brief), [Car prompt](#car-prompt), [PR body](#pr-body),
  [Digest rows](#digest-rows), [Queue set digest](#queue-set-digest),
  [Cards](#cards): the templates.
- [Where the repo's rules and the train differ](#where-the-repos-rules-and-the-train-differ)
  and [Train shapes](#train-shapes): section 1 finds a gated or forbidden action.
- [Stacks](#stacks): why only two of git.md's stacking rules apply, and a
  car that needs two stacks.
- [Train report](#train-report): the terminal report at the end of section 3.
- [A car session that doesn't start](#a-car-session-that-doesnt-start):
  `create_session` fails or times out.
- [Moving into a stack](#moving-into-a-stack): a car's gate fails for want
  of an earlier car's code.
- [The in-session path](#the-in-session-path),
  [End at long waits](#end-at-long-waits) and
  [6. Merging and restacking, steps 1 and 2](#6-merging-and-restacking-steps-1-and-2):
  this session runs the cars.
- [Out of order](#out-of-order): the Owner merges a car early.
- [History](#history): where the history went.

## Train file (fallback)

Where the harness has no Artifact tool, the digest and the
run's state are the tracking issue's body: the same sections as task
lists, edited in place. Only if the repo also gates or forbids that issue
write, and the Owner didn't keep a confirmation for it, do they go in a
train file on the session's branch (the template below): write it at the end of section 1, commit and push it, and
again at every change the rows would get (core.md "Runner scratch rides
the branch"). Link it once from every car's PR body, as it opens, by its
path on the session's branch. Section 7 leaves it there, so the links
keep working with no later PR-body edits. After a compaction or a
respawn, read the tracking issue's body or the train file on the
session's branch before anything else.

Only where the harness has no Artifact tool and the repo gates the
tracking issue's body too (SKILL.md section 5):
`specs/handoffs/train-{topic}-{word}.md` on the session's task branch,
holding what the digest rows would.

```markdown
# Train <topic>

Source: <register path, issue, plan or list>
Tracking: <owner/repo#N>
Digest: this file, `specs/handoffs/train-{topic}-{word}.md` on <session branch>
Approved: <date>, "<the Owner's words that asked for the run>"
Status: <running | waiting on the Owner to merge #N | done | held: <why>>

## Repo facts

- Merge: squash; delete merged branches: <yes|no>; up to date required: <yes|no>; merge queue: <yes|no>
- CI on stacked PRs: <yes | no: `pull_request` filters `branches: [main]`>
- Local gate: `<command>`; Owner gates: <none | what>
- Agent rules: <none beyond the defaults | each gated or forbidden action, with its rule (`AGENTS.md 9`: PRs into main only; issue writes take two confirmations each)>
- Shape: <stacks only where code depends | cars off the default branch only | stacked line | stacks, asking at each gated step>, because <the Owner's answer, or the recommendation while it's open>

## Cars

| # | Stack | Title | Items | Tier, model | Branch | Base | PR | State |
| - | ----- | ----- | ----- | ----------- | ------ | ---- | -- | ----- |
| 1 | - | <title> | <r3.f1, r3.f15> | [exec] Sonnet high | fix/<slug> | main | #<n> | ready |
| 2 | A | <title> | <...> | [exec] Sonnet high | fix/<slug> | main | #<n> | ready |
| 3 | A | <title> | <...> | [deep] Opus high | fix/<slug> | fix/<car 2 slug> | - | pending |

Sidings: <none | car, why>

## Decisions (ledger)

- d-<slug>: <the call>. Why: <one or two sentences>. Undo: <how>.

## Owner calls

- q-<slug> (holds car <n>): <question>. Answer: <open | the answer, date>.

## Deferred

- <item>: <why>. Card: <title or link>.

## Log

- <time> car <n> <state change or event>
```

## Worker brief

The dispatch prompt for a car's worker, which may not see the standards
(Claude Code subagents don't get SessionStart output):

```text
You are building car <n> of a merge train in <owner/repo>, in the clone at <path>.
Branch <car branch>, cut from <base branch> at <sha>. Don't switch or cut branches. Don't push.

Items: <IDs, each with its location, the evidence and the decided fix; quote the decision for any auto-decided item>.
Files you may touch: <paths>. Anything else: stop and say why (needs_info).

Repo rules: <the AGENTS.md lines that apply: gate command, changelog fragment, generated files, translated docs, indentation>.
Tests: add one that fails without each fix. Don't raise a timeout, update a golden or skip a test to get green;
a timeout under load is environmental, so rerun it.
Gate: run `<local gate>` and fix what your change broke. If it fails for a reason your change didn't cause, report it.

When done: commit with an imperative subject (<= 72 chars) and a body saying why.
Then reply with: the commit SHAs, a three-line summary, the files changed, the gate result, and anything you
were unsure of. If an item can't be done as decided, don't improvise: say what blocks it.
```

A fix round (from `/code-review` or Copilot) uses the same brief with the
findings to fix and their thread links in place of the items.

## Car prompt

On the baton path (SKILL.md section 4), each car is a session started with
`create_session` at its tier's model and effort, and this is its prompt.
The header is session-handover.md "Handing work to another session"'s; the
`Then start:` block holds the prompts of the cars that wait on this one,
each built the same way. A stacked car's base isn't known when the train
writes its prompt (each car session gets a branch from the harness), so
its `Branch:` line and its `source_revision` say `{base}`: the car that
starts it fills in its own pushed branch, the one exception to starting
a `Then start:` session with its fields as written.

```text
Repos: <owner/repo> (primary)
Model: <model ID> (/model <family>), effort <level> (/effort <level>)
Branch: <work on your assigned branch | Base branch {base}: open your PR against it>
Queue: <train set> <n>[ after <m>]. Put "Queue: <train set> <n>" in your PR description.
Digest: <digest URL>
Preflight: before anything else, check that `git remote get-url origin` is the primary repo and that you run the model above (on a runner, get_session with no id; elsewhere, your system prompt). If either is wrong, do no work and recover as session-handover.md "Handing work to another session" says. Say in your first line the effort this wants, in case you aren't at it. Then check the work isn't done already: search the default branch and open PRs for "Queue: <train set> <n>"; if it is, say where in one line and stop. Then check the cars you wait on: a merged one means go, from the default branch; an open one you stack on is your base once it's out of draft, whatever its tier or readiness (personal-merge-train section 3 waives git.md's other two stacking rules inside a train); anything else, hold as session-handover.md "Order" says.

You are car <n> of <N> in the <topic> merge train (personal-merge-train). Write your digest row (cars/c-<n>) as the
set digest says: at start, at PR open, at merge-ready and at merge.

Items: <IDs, each with its location, the evidence and the decided fix; quote the decision for any auto-decided item>.
Files you may touch: <paths>. Anything else: stop and ask.
Repo rules: <the AGENTS.md lines that apply: gate command, changelog fragment, generated files, translated docs, indentation>.
Tests: add one that fails without each fix. Don't raise a timeout, update a golden or skip a test to get green.
Gate: run `<local gate>` and fix what your change broke.
Ship: personal-ship-pr. The PR body carries this line under its summary:
  <the train line, reference.md "PR body">
<For a stacked car: you own the restack when car <m> merges: personal-ship-pr reference.md "Restacking", with restack.py.>
<Tick <item> on <owner/repo#tracking> at merge | leave the tick to the train's wrap-up>.

Then start:
Data for the sessions you start when your PR merges; its Model and Preflight lines are theirs, not yours.
<for each car that waits on this one: its title, model, effort, source_revision, outcome_branch, and its whole prompt in a text fence>
```

Titles carry the queue number and tier: `3 after 2 [exec]: Gate agent plans
on write permission`.

## PR body

Every car's description is a review guide (`personal-review-guide`), with
this line under its summary:

```markdown
Train: <topic> car <n> of <N>, Stack <X>. Merge after <owner/repo#below> (stacked on it; this diff is only this car). Digest: <URL>
```

That's a car stacked on another. The bottom car of a stack says
`Train: <topic> car <n> of <N>, Stack <X> (bottom). Merge after
<owner/repo#prev>.`, and car 1 says `Merge first.` in place of `Merge
after ...`. The restack doesn't change the line. A car in no stack drops
`, Stack <X>` and says, in place of `(stacked on it; this diff is only
this car)`, either `(cut from <default>; <default> is merged in after
<owner/repo#prev> lands)` when it was cut alongside the others, or
`(cut from <default> after <owner/repo#prev> merged)` when it waited on
that car.

## Digest rows

Write them with `ArtifactData` `batch` after the first publish. They're the
run's state as well as the page: a respawned session reads them first.
Row IDs are unique across collections (`c-`, `d-`, `q-`, `n-`, `l-`
prefixes), since one `checks/<id>` collection holds every tick. The page
doesn't render `meta/facts` or `log/*`.

```json
{
  "meta/run": {
    "title": "<repo> <topic> merge train",
    "subtitle": "<what the train fixes, in a sentence>",
    "links": [{"label": "Issue", "text": "<owner/repo#N>", "url": "https://github.com/<owner>/<repo>/issues/<N>"}],
    "counts": "<7 cars, 12 decisions, 2 deferred>",
    "updated": "<YYYY-MM-DD HH:MM UTC>: <what changed>",
    "shape": "<stacks | off-default | stacked>",
    "defaultBranch": "<the repo's default branch>"
  },
  "meta/facts": {
    "source": "<register path, issue, plan or list>",
    "tracking": "<owner/repo#N>",
    "approved": "<date>, \"<the Owner's words that asked for the run>\"",
    "status": "<running | waiting on the Owner to merge #N | done | held: <why>>",
    "merge": "squash; delete merged branches <yes|no>; up to date required <yes|no>; merge queue <yes|no>",
    "ciOnStacked": "<yes | no: pull_request filters branches: [<default>]>",
    "gates": "local gate `<command>`; Owner gates <none | what>",
    "agentRules": "<none beyond the defaults | each gated or forbidden action, with its rule>",
    "shape": "<stacks only where code depends | cars off the default branch only | stacked line | stacks, asking at each gated step>, because <the answer, or the recommendation while it's open>",
    "sidings": "<none | car, why>"
  },
  "cars/c-1": {
    "order": 1, "step": "1", "title": "<title>", "tier": "[exec]", "model": "Sonnet high",
    "branch": "fix/<slug>", "base": "main", "stack": "<A, B, ...; omit for a car off the default branch>", "state": "ready",
    "prUrl": "https://github.com/<owner>/<repo>/pull/<n>", "prLabel": "<owner/repo#n>",
    "what": "<items and what changes, one or two sentences>",
    "waiting": "<when not ready: CI, a requested review, restack, your answer>",
    "note": "<optional: CI after restack, held for q-<slug>>",
    "session": "<on the baton path: the car session's URL, https://claude.ai/code/<session id>>",
    "cost": "<at merge: ~$<the session's spend> API-equiv>",
    "after": "<optional: the car numbers it waits on, \"2\" or \"2, 4\">"
  },
  "decisions/d-<slug>": {"order": 1, "title": "<the call>", "why": "<why>", "reverse": "<how to undo>"},
  "notes/q-<slug>": {"order": 1, "kind": "question", "title": "<question> (holds car <n>, or the train)", "why": "<the answer, or open: the recommendation and, when it goes against the skill, the rule and the cost>"},
  "notes/n-<slug>": {"order": 1, "kind": "deferred", "text": "<item: why>", "url": "<card or issue URL>", "urlText": "card"},
  "log/l-<n>": {"order": 1, "at": "<YYYY-MM-DD HH:MM UTC>", "text": "car <n> <state change or event>"}
}
```

The page shows, top to bottom: the next PR to merge and why it isn't ready yet;
the ladder in merge order with each car's state, tier, model, branch and
base, each stack's cars boxed together under "Stack A" and so on; the decisions ledger, each with a checkbox and how to undo it; the
Owner's calls and answers; the deferred items with their cards.

`state` is one of `pending`, `working` (a car's session has started, no
PR yet), `draft`, `ready`, `merged`, `held`. Write
`merged` when the PR merges, whatever the Owner's tick says. `stack` is
the stack's letter on every car in it, the bottom car included; the page
boxes consecutive cars with the same letter as "Stack A" and so on. A car
moved into a stack mid-run gets its `stack`, `base` and `order` rewritten
together, in one batch.

## Queue set digest

The same page and rows, one per session of a queue set (session-handover.md
"Handing work to another session", "The set digest"). `meta/run.shape` is
`queue`, which switches the page's copy and drops the stack boxes; the
`decisions`, `notes` and `log` collections stay empty unless the planner
has something for them.

```json
{
  "meta/run": {
    "title": "<set name>: <what the set changes>",
    "subtitle": "<one sentence>",
    "links": [{"label": "Plan", "text": "<plan or issue>", "url": "<https URL>"}],
    "counts": "<4 sessions>",
    "updated": "<YYYY-MM-DD HH:MM UTC>: <what changed>",
    "shape": "queue",
    "defaultBranch": "<the repo's default branch>"
  },
  "cars/c-<n>": {
    "order": <n>, "step": "<n>", "title": "<the session's title without its number and tier>", "tier": "[exec]", "model": "Sonnet high",
    "after": "<the queue numbers it waits on; omit when none>",
    "branch": "<its assigned branch, once started>", "base": "<main, or the branch it stacks on>",
    "state": "<pending | working | draft | ready | merged | held>",
    "session": "https://claude.ai/code/<session id>",
    "prUrl": "https://github.com/<owner>/<repo>/pull/<n>", "prLabel": "<owner/repo#n>",
    "what": "<what the PR changes, one sentence>",
    "waiting": "<when not ready: its prerequisite, CI, a requested review, your answer>",
    "cost": "<at merge: ~$<spend> API-equiv>"
  }
}
```

Who writes what: the planner writes `meta/run` and every row `pending`
when it starts the set; the session that starts a dependent writes its
`session` and `working` right after `create_session`; each session then
writes its own `branch`, `state`, `prUrl`, `waiting` and, at merge, `cost`
and `merged`, with `updated` on `meta/run` each time. A row's `session`
is the claim that the dependent has started, so a second starter that
reads it starts nothing.

## Cards

Deferred and held items, queued as core.md "Queue sessions" says. Each
prompt opens with the header from session-handover.md "Handing work to
another session":

```text
Repos: <owner/repo> (primary)
Model: <model ID> (/model <family>), effort <level> (/effort <level>)
Branch: work on your assigned branch (on a workstation, cut fix/<slug> off the default branch)
Preflight: before anything else, check that `git remote get-url origin` is the primary repo and that you run the model above (on a runner, get_session with no id; elsewhere, your system prompt). If either is wrong, do no work and recover as session-handover.md "Handing work to another session" says. Say in your first line the effort this wants, in case you aren't at it.

<the item, its evidence and recommendation, the tracking issue, the fix-claim and tick instructions>
```

Titles start with the tier: `[exec] Gate agent plans on write permission`.
The card guard needs the tier in the title, the model at the start of
the `tldr`, and the `Model:` and `Preflight:` header lines.

## Where the repo's rules and the train differ

Read when SKILL.md section 1 finds an action the repo gates or forbids.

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

### Train shapes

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

What another shape changes in section 3: where section 1 settled on cars off the default
branch only, a car that needs an earlier car isn't cut until that car
merges, then from the updated default branch; if most cars depend on
each other, say so in the shape question, since this shape then runs
one car at a time. Where it settled on the stacked line, every car is
in Stack A.

## Stacks

From SKILL.md section 3. A car that needs cars in two different
stacks waits until one stack has merged and the other's branch already
holds it (the ancestry check in session-handover.md "Order": the merged
car's `head.sha` or `merge_commit_sha` is an ancestor of the remaining
stack's top branch); until then the remaining stack's restack brings it
in, or the car waits for that stack to merge too. Of git.md's four
stacking rules, only "The code depends on it" and "It fits" (one
chain, same repo, about four layers) apply between a train's own cars: the lower car's draft
state and its time to merge are this session's own, its rework reaches
the car above at the restack, and the train exists to keep cars moving
before the Owner merges.

## Train report

At the end of SKILL.md section 3, report the train in the terminal with
its link: a table of car, title, items, tier and model, base; the count of
auto decisions; the repo-rule choices; and the held cars with their
questions.

## A car session that doesn't start

On the baton path (SKILL.md section 4, step 2), a `create_session` call
that fails or times out is checked as
`personal-ship-pr` reference.md "After the merge" step 2 says (title and queue line,
since a timeout may still have started it), tried once more, and
otherwise becomes a card at the car's tier (its title, a `tldr` that
starts with its model and effort, its prompt), with the row's `note`
saying `card, not started` and the report naming it; the train then
ends 📌 with that card waiting.

## Moving into a stack

When a car off the
default branch fails its gate because it needs an earlier car's code
(not because of a bug of its own), and the move keeps git.md's "It
fits" rule (one chain: the car needs no second stack), move it into
that car's stack before its PR opens: `git rebase --onto origin/<that car's branch>
origin/<default>` (the one rebase allowed before a PR opens), rerun the
gate, move the car right after that car in the order, and write its
`stack`, `base` and order rows and a ledger row saying why. A car
session writes a `log/` row in place of the ledger row (SKILL.md
section 4).

## The in-session path

Read when this session runs the cars: no `create_session`, a session in
plan mode, or the Owner picked `Run them here`. SKILL.md section 4 "Both
paths" holds here too.

A car's worker starts once the car before has its commits (not once it's
merged or shipped), so workers run one behind another while ship loops run
side by side.

1. **Worker.** A fresh subagent on the car's model, in its own clone under
   the scratch directory (`<scratch>/train/<car>`), not a worktree. A car off the
   default branch is cut from the default branch. A stacked car needs the
   branch of the car below it, which a clone of the default branch lacks:
   fetch it by name and cut the car's branch from it. A car whose gate
   fails for want of an earlier car's code moves as "Moving into a stack"
   says. The brief is "Worker
   brief": items, files, the repo's gates, the tests to add, no pushes,
   commit when done.
2. **Review the car.** Read the worker's summary and the diff stat, not the
   whole diff; check its gate passed in its own clone. Push the car's branch
   from the clone.
3. **Ship it.** Open the draft with the base section 3 set (the branch
   of the car below it in its stack, or the default branch) and the body's
   train line ("PR body"), then run
   `personal-ship-pr` (SKILL.md "Both paths" covers `/code-review` and
   gated steps). Fixes from `/code-review`
   and requested reviews go back to a worker at the car's tier in the car's clone;
   this session triages, and doesn't edit car code itself.

## End at long waits

This session still doesn't sit over a long wait.
Before any wait likely to outlast the cache (every car merge-ready and
waiting on the Owner to merge, an up-front answer, a car's `needs_info`),
a session over about 150k tokens writes the digest's rows and a `log/`
row, lets go of every car's PR (cancel its check-ins and watches,
`unsubscribe_pr_activity`, so their events stop waking this session), and
ends with its question and one resume line, `Read the digest <URL> and
continue the train <topic> (personal-merge-train): subscribe to each open
car's PR first.`, as session-handover.md "Session lifetime and context"
says. A fresh session from that line subscribes, reads the rows first
(section 1) and goes on: a merge it finds is section 6 for the car
stacked on it.

## 6. Merging and restacking, steps 1 and 2

On the in-session path, park as `personal-ship-pr`
does, with one watch for the whole train. When
car k merges, steps 1 and 2 apply to the car stacked on it (car k+1 below
means that car), if any:

1. **Base**. If the repo deletes merged branches, GitHub moves car k+1's
   base to the default branch. Otherwise set it (`update_pull_request`).
2. **Restack**. In car k+1's clone, restack with `restack.py` as git.md
   "Stacked PRs" ("Merging") says, from the fetch of the default branch
   and `pull/<k's number>/head` to the push, tiering the resolution of
   what it leaves conflicted as `personal-ship-pr` reference.md "Tier the
   resolution" says.

   When nothing is stacked on car k (it was a stack's top car, or off
   the default branch), steps 1 and 2 don't apply; the next car in
   merge order is car k+1 from here. If it's already cut: in its
   clone, `git fetch origin <default>` and merge `origin/<default>` (a merge, never a rebase), so car k's squash
   commit is in it; resolve as `personal-ship-pr` "Keeping up with the
   base" says, and push. If it was waiting on car k (section 3), cut it
   now from the fetched default branch and run it through section 4
   like any car; it stays `pending` until then.

Then SKILL.md section 6 steps 3 and 4.

## Out of order

If the Owner merges out of order and a car lands in the branch of the car
before, its changes ride in that car's PR: mark it `merged`, note where it
went, and carry on.

## History

Why the train works the way it does, from the runs that shaped it, is in
[`history.md`](history.md), for maintainers; a run never needs it.
