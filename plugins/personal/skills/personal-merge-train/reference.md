# 🚂 personal-merge-train reference

Templates for [`SKILL.md`](SKILL.md). Fill the angle-bracketed parts.

## Train file (fallback)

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
<For a stacked car: you own the restack when car <m> merges: personal-merge-train section 6 steps 1-3, with restack.py.>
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

## Why it works this way

From the first run (lolay/nowline r3, December 2026: 11 PRs, 22 ledger
rows, every PR merged the same day):

- **A full line, not a partial stack.** That run stacked three PRs and
  branched the rest off main. Four of the eleven still conflicted at merge
  time: the stacked ones because the squash commit re-applied lines they
  had edited again, the others on shared spec files. A line in merge order
  removes the second kind; `restack.py` removes the first.
- **Questions up front.** Decisions surfaced one by one mid-run held the
  cars behind them for the Owner's next reply. Asking every Owner call in
  one round before the first worker starts lets everything else run.
- **State outside the context.** The run's state lived in the session's
  context and the digest's source. The context filled and compacted. The
  next version kept a train file on the branch; the r8 run showed that
  was markdown in the repo for no reader, so the state is now the
  digest's own rows, which a respawn reads back the same way.
- **Rows, not republishes.** The first digest was regenerated by hand at
  every change, and its order drifted from the merge order as cars were
  added. Rows in the page's database, sorted by `order`, keep one source.
- **Clones need the base branch.** A clone of main can't cut a car from
  the car before until that branch is fetched by name.
- **Review the PR, not a branch.** A branch-targeted review read the
  session's own checkout, not the worker's clone.
- **Read the repo's agent rules first.** From lolay/infrastructure r8
  (December 2026): its `AGENTS.md` 9 lets an agent open PRs into `main`
  only, makes every other `gh` write (the tracking issue and its ticks
  included) two confirmations each, and its plan workflow plans only PRs
  into `main`. The skill assumed a stacked line was free; the session
  found the conflict mid-plan, and the Owner chose a shape without the
  cost in front of them. Section 1 now lists the options with their cost
  in that repo and says why when it recommends against the skill.
- **Digest before the questions.** The digest went up only once workers
  ran, so the Owner had no page to check while the review and the
  up-front round ran. It now goes up when the train is built.
- **The coordinator doesn't stay.** In the Owner's 2026-11 history a
  merge train that stayed open over its cars for 22.6 hours cost $135,
  most of it its own context re-sent at every wake (session-handover.md
  "Session lifetime and context"). With `create_session`, each car is now
  its own session that starts its successors when it merges, and the
  train session ends once the first cars are started; without it, the
  train still ends at long waits and resumes from the digest.
- **Two gates at a time.** Parallel `make pre-commit` runs on a 5-CPU
  runner timed out tests that pass alone.
- **Stacks only where code depends.** In the lolay/infrastructure r8
  train (December 2026), a stacked line of 8 cars cost a restack and a
  conflict after every merge, though car 2 touched none of car 1's files:
  a fix pushed to car 1 after car 2 was cut left car 2 with stale copies
  of car 1's files, and car 3's real conflicts with another session's
  PR showed up only at its restack. The default is now cars off the
  default branch, with stacks only where a car needs another's code, so
  independent cars merge in any order and only real dependencies pay
  the restack. It brings back the hot-file conflicts the full line
  avoided (the first bullet), which is why items touching one hot file
  ride in one car where they can.
