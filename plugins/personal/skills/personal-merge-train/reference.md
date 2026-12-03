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

When done: commit with an imperative subject (<= 72 chars), a body saying why, and these trailers:
<the session's attribution trailers>
Then reply with: the commit SHAs, a three-line summary, the files changed, the gate result, and anything you
were unsure of. If an item can't be done as decided, don't improvise: say what blocks it.
```

A fix round (from `/code-review` or Copilot) uses the same brief with the
findings to fix and their thread links in place of the items.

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
    "waiting": "<when not ready: CI, Copilot, restack, your answer>",
    "note": "<optional: CI after restack, held for q-<slug>>"
  },
  "decisions/d-<slug>": {"order": 1, "title": "<the call>", "why": "<why>", "reverse": "<how to undo>"},
  "notes/q-<slug>": {"order": 1, "kind": "question", "title": "<question> (holds car <n>, or the train)", "why": "<the answer, or open: the recommendation and, when it goes against the skill, the rule and the cost>"},
  "notes/n-<slug>": {"order": 1, "kind": "deferred", "text": "<item: why>", "url": "<card or issue URL>", "urlText": "card"},
  "log/l-<n>": {"order": 1, "at": "<YYYY-MM-DD HH:MM UTC>", "text": "car <n> <state change or event>"}
}
```

`state` is one of `pending`, `draft`, `ready`, `merged`, `held`. Write
`merged` when the PR merges, whatever the Owner's tick says. `stack` is
the stack's letter on every car in it, the bottom car included; the page
boxes consecutive cars with the same letter as "Stack A" and so on. A car
moved into a stack mid-run gets its `stack`, `base` and `order` rewritten
together, in one batch.

## Cards

Deferred and held items, queued as core.md "Queue sessions" says. Each
prompt opens with the header from plan-execution.md "Handing work to
another session":

```text
Repos: <owner/repo> (primary)
Model: <model ID> (/model <family>), effort <level> (/effort <level>)
Branch: work on your assigned branch (on a workstation, cut fix/<slug> off the default branch)
Preflight: before anything else, check that `git remote get-url origin` is the primary repo and that you run the model above (on a runner, get_session with no id; elsewhere, your system prompt). If either is wrong, do no work and recover as plan-execution.md "Handing work to another session" says. Say in your first line the effort this wants, in case you aren't at it.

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
