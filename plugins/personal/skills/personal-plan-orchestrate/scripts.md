# Scripts, hooks and agents

What this skill's code is for under the milestone-file design, and the
interface each surviving piece must have. A run is a markdown file and a
root with judgment, so the code is small: it gathers facts (core.md "Facts
in script, judgment in agent"). The one verdict is the merge gate's, and it
can only be declined.

This file is the decision record for the scripts rework. Once the rework
lands it becomes the scripts' README: drop the Call column, keep the
interfaces.

Contents: [The pieces](#the-pieces) · [The merge gate](#the-merge-gate) ·
[The file parser](#the-file-parser) · [The restack script](#the-restack-script) ·
[The spend tally](#the-spend-tally) · [The consistency check and tests](#the-consistency-check-and-tests)

## The pieces

| Piece | Call | Why |
| --- | --- | --- |
| `scripts/merge_gate.py` | NEW | The only way the root merges. [The merge gate](#the-merge-gate) |
| `scripts/plan_state.py` | CHANGE: rewrite as the file's parser and shape check | The file has one writer over many hours and three readers (a resumed root, `personal-walk`, the Owner), so its shape is worth checking at every write. Waves, gates, modes, the next action, the cost guard and the Kickoff prompt all go. [The file parser](#the-file-parser) |
| `scripts/restack.py` | MOVE here from `personal-merge-train`, with `test_restack.py`; CHANGE: one more fact | A run stacks whenever a PR waits for the Owner, and the merge a restack needs can't be written safely by hand. [The restack script](#the-restack-script) |
| `scripts/token_tally.py` | CHANGE: one session's spend, nothing else | A check-in reports spend against the budget, and the number must be measured. The Token log rows, parent windows, escalation rows, routing check and context probe go. [The spend tally](#the-spend-tally) |
| `scripts/worker_guard.py`, its `Bash` hook entry | KEEP | Workers still never push, publish or deploy, and a rule that must hold every time is a hook. It keys on the `plan-worker` agent type, which roots and drivers both dispatch |
| `scripts/shell_scan.py` | KEEP | `worker_guard.py` needs it. Drop what only the reviewer guard used |
| `claude-agents/plan-worker.md` | CHANGE: prose only | It carries the unit limits into every dispatch and is what the guard keys on. Rewrite it to [`briefs.md`](briefs.md) "Worker brief": its own worktree, the fast-forward to the named base, the return list. Drop the artifact file, `newFiles`, the result statuses and "do not spawn subagents" (a worker may, inside its unit) |
| `scripts/wave_end.py` | DELETE | It wrote the Review log, Token log, Kickoff Status and handoff. The root writes the file itself, and `plan_state.py` checks it |
| `scripts/check_wave.py` | DELETE | Snapshots and step-shaped commit checks guarded one shared checkout. Each unit now has its own worktree, and the dispatcher reads `git log --stat` |
| `scripts/orchestrate_gate.py`, its `Workflow` hook entry | DELETE | It checked a workflow launch against gates, modes and approvals. None of them exist |
| `claude-workflows/plan-segment.js`, `tests/plan-segment-test.mjs`, the manifest's `workflows` field | DELETE | The unit runner for the gate design. A unit is now one subagent call or one child session |
| `claude-agents/plan-reviewer.md`, `scripts/reviewer_guard.py`, its `Bash` hook entry | DELETE | The per-unit reviewer is gone ([`prs.md`](prs.md) "Review layers"), and no narrower job is left for it |
| `scripts/cost_table.py` | DELETE | No Cost table, wave rows or guard. The one budget is the planner's estimate, written in the header |
| `question.md` and the other gate-design phase files | DELETED | The kickoff question, its answer rules and the Kickoff prompt are gone with the modes |
| `tests/orchestrate_check.py` | CHANGE | [The consistency check and tests](#the-consistency-check-and-tests) |

Outside this skill, for whoever reworks them: `scripts/card_guard.py`'s
exemption for the Kickoff prompt is dead (a driver prompt carries the tier,
`Model:` and `Preflight:` it asks for). `scripts/archive_guard.py` stays
as it is. `plugins/maintaining.md` and `agents/runbook.md` still describe
the workflow, the two guards and `claude-code-ref.md`.

## The merge gate

    merge_gate.py --repo <owner>/<repo> --pr <number>           check
    merge_gate.py --repo <owner>/<repo> --pr <number> --merge   check again, then squash-merge that head if it clears
    merge_gate.py --floor                                       print the path table

**Inputs.** The command line names the PR and nothing else. Everything the
verdict rests on the script reads itself, through `gh api` (REST only: a
cloud proxy refuses GraphQL), reusing `personal-ship-pr`'s `pr_state.py`
snapshot where it already has the fact:

- the PR: state, draft, author, base, head commit, mergeable state, body;
- its changed files, every page, with rename sources;
- check runs and statuses on the head; reviews; review threads; review
  requests;
- the run's identity: the login `gh api user` returns;
- the repo's default branch, and `AGENTS.md` at its head.

It never reads a label, a comment's text, the PR head's own `AGENTS.md`, the
milestone file or anything the root could pass it. No flag skips a check
and none adds a clearance.

**Output.** One JSON object on stdout:

    {"clears": false, "repo": "o/r", "pr": 12, "head_sha": "<sha>", "base": "main",
     "identity": "login", "tier": "[check]", "risk_tags": [], "merge_deploys": "dev",
     "refusals": [{"reason": "risk_floor", "class": "owner", "floor": "agent-rules", "paths": ["AGENTS.md"]},
                  {"reason": "ci", "class": "not-ready", "detail": "check test is pending"}]}

`clears` is true only when `refusals` is empty. Exit 0 clears, 1 refuses, 2
means a read failed (`refusals` then holds one `error` entry). With
`--merge` and a clearance it merges with `merge_method=squash`, `sha` set to
`head_sha` so a moved head fails, and the title and message
[git.md](../personal-standards/standards/git.md#merging) gives, then adds
`"merged": true` and `"merge_commit_sha"`. With `--merge` and a refusal it
merges nothing and exits 1.

**Refusals.** One per condition of
[solo.md](../personal-standards/standards/solo.md#prs-and-merges), plus what
GitHub itself would refuse. The `class` says what the root does
([`prs.md`](prs.md) "Merging").

| `reason` | Refuses when | `class` |
| --- | --- | --- |
| `not_open` | The PR is closed or merged | `not-ready` |
| `draft` | It is a draft | `not-ready` |
| `base` | Its base isn't the default branch | `not-ready` |
| `conflict` | GitHub can't merge it: dirty, behind, or not yet computed | `not-ready` |
| `ci` | A check or status on the head is pending, failed or cancelled, or none ran | `not-ready` |
| `threads` | A review thread isn't resolved and its last comment isn't the identity's. Where REST can't show resolved, the last comment alone decides | `not-ready` |
| `review_pending` | A requested review has no review on the head | `not-ready` |
| `changes_requested` | A reviewer's latest review asks for changes | `owner` |
| `author` | The PR's author isn't the identity | `owner` |
| `tier` | The body has no `Review tier:` line, or it says `[study]` | `owner` |
| `risk_tag` | The tier line carries a risk tag | `owner` |
| `risk_floor` | A changed path is on the floor. One entry per floor class, with its paths | `owner`; `one-way` for the `migrations` class |
| `deploys_undeclared` | `AGENTS.md` on the default branch has no `Merge deploys:` line | `owner` |
| `deploys` | That line says `prod` | `one-way` |
| `files_incomplete` | GitHub listed fewer files than the PR changed | `owner` |
| `error` | Any read failed | `owner` |

**The deploy declaration.** A repo opts into root merges with one line in
its `AGENTS.md` on the default branch:

    Merge deploys: nothing | dev | prod

`nothing` and `dev` pass. `prod` refuses every merge. A repo without the
line never clears, so root merges are off until the Owner turns them on in a
PR the Owner merges (`AGENTS.md` is on the floor). A repo that deploys
`main` to dev and tags to prod says `dev`.

**The risk floor.** A fixed table in the script, matched case-insensitively
against every path the PR touches. `--floor` prints it, so the tests and
this file read one copy. A repo can't lower it.

| Class | Paths |
| --- | --- |
| `dependencies` | Manifests and lockfiles of every ecosystem (`package.json`, `*.lock`, `*-lock.*`, `bun.lock*`, `pyproject.toml`, `requirements*.txt`, `go.mod`, `go.sum`, `Cargo.toml`, `Gemfile*`, `Package.swift`, `Package.resolved`, `*.gradle*`, `gradle/**`, `pom.xml`), tool version pins (`.tool-versions`, `.python-version`, `.nvmrc`, `.terraform-version`), `vendor/**` |
| `ci` | `.github/**`, `.gitlab-ci.yml`, `.circleci/**`, `CODEOWNERS`, `.pre-commit-config.yaml` |
| `migrations` | `**/migrations/**`, `**/migrate/**`, `**/alembic/**`, `prisma/**`, `*.sql`, `**/schema.*`, `*.proto`, `openapi*`, `*.graphql*`, `firestore.rules`, `firestore.indexes.json`, `storage.rules`, `database.rules.json` |
| `auth` | A path with a word (split on punctuation and camelCase) among `auth`, `authn`, `authz`, `oauth`, `oidc`, `saml`, `sso`, `login`, `iam`, `rbac`, `acl`, `permission(s)`, `crypto`, `jwt`, `password`, `credential(s)` |
| `secrets` | `secrets/**`, `.sops.yaml`, `*.sops.*`, `access.map`, `.env`, `.env.*`, `*.age`, `*.pem`, `*.key`, `*.p12`, `*.keystore` |
| `release` | `version.txt`, `VERSION`, `CHANGELOG.md`, `.goreleaser.*`, `*release-please*`. Not `.changelog/` fragments, which every PR adds |
| `infrastructure` | `*.tf`, `*.tfvars`, `*.hcl`, `terraform/**`, `infra/**`, `infrastructure/**`, `k8s/**`, `kubernetes/**`, `helm/**`, `charts/**`, `Pulumi.*`, `*.bicep` |
| `deploy` | `Dockerfile*`, `*compose*.y*ml`, `deploy/**`, `deployment/**`, `cloudbuild*`, `app.yaml`, `firebase.json`, `.firebaserc`, `fly.toml`, `vercel.json`, `netlify.toml`, `wrangler.toml`, `Procfile`, `skaffold.yaml`, `fastlane/**` |
| `agent-rules` | `AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, `REVIEW.md` at any depth; `.claude/**`, `.cursor/**`, `.codex/**`, `.agents/**`, `.grok/**`, `.gemini/**`, any `*-plugin/**`; `**/skills/**`, `**/rules/*.mdc`, `plugins/**`, `standards/**`, `.githooks/**`, `.husky/**` |

Tests: one per `reason`, one per floor class, a clearing PR, `--merge` on a
refusal merging nothing, and a head that moved between check and merge.

## The file parser

    plan_state.py <file>     one JSON object; exit 1 when `problems` is non-empty, 2 when the file can't be read

It parses the shape [`file.md`](file.md) defines and prints what it found:

    {"status": {"state": "running", "owner_needed": false, "text": "<the line>"},
     "run_branch": "run/topic", "root": {"id": "<session id>", "url": "<link>"}, "budget": "<the line>",
     "steps": [{"id": "m2.s1", "tier": "xdeep", "state": "done", "commit": "a1b2c3d", "pr": 2, "holder": null, "item": null, "line": 120}],
     "prs": [{"n": 2, "number": 201, "branch": "<branch>", "base": "<branch>", "steps": ["m2.s1"], "tier": "[study]", "risk_tags": [], "state": "ready", "driver": "<session id>"}],
     "decisions": [{"id": "D4", "kind": "reversible"}],
     "deviations": 9,
     "queue": [{"id": "C1", "kind": "decision", "outcome": "pending", "title": "<title>"}],
     "problems": ["line 131: State `finished` is not one of todo, running, parked, done"]}

`problems` are shape faults only:

- a missing header line, or a `Status:` whose state isn't `running`,
  `check-in` or `finished`;
- a step whose `State:` word isn't in the vocabulary; a `done` step with no
  commit, or whose heading and line disagree about done; a `running` step
  with no holder; a `parked` step that names no queue item, or one that
  isn't in the queue;
- a PR row with an unknown state, a step id that doesn't exist, or a step
  listed in two rows; a row that is `ready` or merged with a step that
  isn't `done`;
- a duplicate `D`, `C` or row number; a `reversible` decision with no
  `Undo:`; a queue item missing `Kind:`, `Rec:` or `Outcome:`, or with a
  kind outside the five.

It says nothing about what to do next. A step with no `State:` line is
`todo`, a missing run section is empty, and a step in no PR row is allowed
(a decision or a note has no PR).

## The restack script

`restack.py` is unchanged in what it does (its docstring, and
[git.md](../personal-standards/standards/git.md#stacked-prs) "Merging"). One
fact is added to its output:

    diff_changed=true|false

True when the layer's own diff after the restack differs from its diff
before (`git patch-id --stable` over base..HEAD against squash..result), and
always true after `--finish`. [`prs.md`](prs.md) "Stacks" reopens the
layer's PR review on it. The paths that cite the script (git.md "Stacked
PRs", `personal-ship-pr`'s `reference.md` "Restacking") move with it.

## The spend tally

    token_tally.py --session-dir <dir> [--table <plan-models.md>]

One JSON object: the session's tokens and API-equivalent dollars per model,
one row per subagent with the model it ran on, and the total, priced from
the price table in
[plan-models.md](../personal-standards/standards/plan-models.md#model-price-table)
at run time:

    {"session": "<session id>", "usd": 9.4, "output_estimated": true,
     "models": {"<model id>": {"input": 0, "cache_read": 0, "cache_write": 0, "output": 0, "usd": 0.0}},
     "agents": [{"label": "m2.s2 worker", "model": "<model id>", "usd": 1.2}]}

The `agents` rows let a dispatcher see a unit that ran on another model
than the one it asked for. It prints no token lines and writes nothing.

## The consistency check and tests

`tests/orchestrate_check.py` keeps the copies that still exist in step:

- the manifest lists exactly the agent files present (`plan-worker` alone),
  has no `workflows` field, and its hooks register `worker_guard.py` on
  `Bash` as its own fail-open entry, with no entry for a deleted script;
- `plan-worker` keeps `model: inherit`;
- every phase file `SKILL.md` names exists;
- the state, PR-state and queue-kind vocabularies in [`file.md`](file.md)
  equal `plan_state.py`'s, and the reasons and floor classes above equal
  `merge_gate.py`'s;
- no file of the skill carries a model id or a tier-to-model table: the
  picker is the one copy.

`tests/test-orchestrate.sh` runs it with `test_plan_state.py` (rewritten),
`test_merge_gate.py` (new), `test_restack.py` (moved) and
`test_token_tally.py` (trimmed). `test_check_wave.py`,
`test_orchestrate_gate.py`, `test_cost_table.py`, `test_wave_end.py` and
`plan-segment-test.mjs` go with their scripts.
