# Scripts, hooks and agents

What this skill's code is for and the interface each piece has. A run is a
markdown file and a root with judgment, so the code is small: it gathers
facts (core.md "Facts in script, judgment in agent"). The one verdict is the
merge gate's, and it can only be declined.

`K` in the skill's commands is the absolute path of `scripts/`. Every script
runs as `python3 -I "$K/<name>"` and needs Python 3.9 or later. The
offline tests are `make -C agents test-orchestrate`.

Contents: [The pieces](#the-pieces) · [The merge gate](#the-merge-gate) ·
[The file parser](#the-file-parser) · [The restack script](#the-restack-script) ·
[The spend tally](#the-spend-tally) · [The worker guard](#the-worker-guard) ·
[The consistency check and tests](#the-consistency-check-and-tests)

## The pieces

| Piece | What it is |
| --- | --- |
| `scripts/merge_gate.py` | The only way the root merges. [The merge gate](#the-merge-gate) |
| `scripts/plan_state.py` | The milestone file's parser and shape check. The file has one writer over many hours and three readers (a resumed root, `personal-walk`, the Owner), so its shape is checked at every write. [The file parser](#the-file-parser) |
| `scripts/restack.py` | Moves a stacked branch onto the default branch after its base squash-merged. A run stacks whenever a PR waits for the Owner, and the merge a restack needs can't be written safely by hand. [The restack script](#the-restack-script) |
| `scripts/token_tally.py` | One session's spend, which a check-in reports against the budget. [The spend tally](#the-spend-tally) |
| `scripts/worker_guard.py`, `scripts/shell_scan.py`, the `Bash` entry in `hooks/claude-hooks.json` | Workers never push, publish or deploy, and a rule that must hold every time is a hook. [The worker guard](#the-worker-guard) |
| `claude-agents/plan-worker.md` | The agent type a unit's subagent runs as. It carries the unit limits into every dispatch, follows [`briefs.md`](briefs.md) "Worker brief", and is what the guard keys on. Its model is `inherit`: the caller sets it |
| `tests/orchestrate_check.py` and the suites beside it | [The consistency check and tests](#the-consistency-check-and-tests) |

## The merge gate

    merge_gate.py --repo <owner>/<repo> --pr <number>           check
    merge_gate.py --repo <owner>/<repo> --pr <number> --merge   check again, then squash-merge that head if it clears
    merge_gate.py --floor                                       print the path table

**Inputs.** The command line names the PR and nothing else. Everything the
verdict rests on the script reads itself, through `gh api` (REST only: a
cloud proxy refuses GraphQL), independently of `personal-ship-pr`'s
`pr_state.py`:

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

`clears` is true only when `refusals` is empty. A merge call that fails or isn't confirmed (a moved head answers 409) is an `error` refusal with `"merged": false`, never retried. `--floor` prints `{"floor": [{"floor", "class", "patterns"[, "words"]}]}`. Exit 0 clears, 1 refuses, 2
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
| `conflict` | GitHub can't merge it: dirty, behind, blocked, or not yet computed | `not-ready` |
| `ci` | A check or status on the head is pending, failed or cancelled, or none ran | `not-ready` |
| `threads` | A review thread isn't resolved and its last comment isn't the identity's. Where REST can't show resolved, the last comment alone decides | `not-ready` |
| `review_pending` | A requested review has no review on the head | `not-ready` |
| `changes_requested` | A reviewer's latest review asks for changes | `owner` |
| `author` | The PR's author isn't the identity | `owner` |
| `tier` | The body has no `Review tier:` line, or it says `[study]` | `owner` |
| `risk_tag` | The tier line carries a risk tag | `owner` |
| `risk_floor` | A changed path is on the floor. One entry per floor class, with its paths | `owner`; `one-way` for the `migrations` class |
| `deploys_undeclared` | `AGENTS.md` on the default branch has no `Merge deploys:` line, one that isn't `nothing`, `dev` or `prod`, or two that disagree | `owner` |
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
| `dependencies` | Manifests and lockfiles of every ecosystem (`package.json`, `*.lock`, `*-lock.*`, `bun.lock*`, `pyproject.toml`, `requirements*.txt`, `go.mod`, `go.sum`, `Cargo.toml`, `Gemfile*`, `Package.swift`, `Package.resolved`, `*.gradle*`, `gradle/**`, `pom.xml`), tool version pins (`.tool-versions`, `.python-version`, `.nvmrc`, `.terraform-version`), `vendor/**`, `.gitmodules`, `setup.py`, `setup.cfg`, `Pipfile*`, `constraints*.txt`, `requirements/**`, `go.work*`, `Podfile*`, `Cartfile*`, `*.gemspec`, `.yarnrc*`, `pip.conf`, `uv.toml` |
| `ci` | `.github/**`, `.gitlab-ci.yml`, `.circleci/**`, `CODEOWNERS`, `.pre-commit-config.yaml` |
| `migrations` | `**/migrations/**`, `**/migrate/**`, `**/alembic/**`, `prisma/**`, `*.sql`, `**/schema.*`, `*.proto`, `openapi*`, `*.graphql*`, `firestore.rules`, `firestore.indexes.json`, `storage.rules`, `database.rules.json` |
| `auth` | A path with a word (split on punctuation and camelCase) among `auth`, `authn`, `authz`, `authentication`, `authorization`, `authorize`, `oauth`, `oidc`, `saml`, `sso`, `login`, `iam`, `rbac`, `acl`, `permission(s)`, `crypto`, `jwt`, `password`, `credential(s)` |
| `secrets` | `secrets/**`, `.sops.yaml`, `*.sops.*`, `access.map`, `.env`, `.env.*`, `*.age`, `*.pem`, `*.key`, `*.p12`, `*.keystore`, `*secret*`, `*.tfstate*`, `.npmrc`, `.netrc`, `.pypirc`, `id_rsa*`, `id_ed25519*` |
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

A step's `id` is its milestone's and its own (`m2.s1`), and its `line` is its
heading's. `holder` is the first word after `running` (`root`, `subagent` or a
session id), `item` is the `C<n>` a parked step names, and `pr` is the number
after `PR` on a `done` line. A PR row's `steps` is its Steps cell with ranges
(`m1.s1-s3`) expanded in file order; `tier` is the row's review tier and
`risk_tags` the other bracketed tags; `driver` is null for `-`. Text inside a
code fence is ignored, so an example in the plan is never a step.

`problems` are shape faults only, each with its line where it has one:

- a missing header line, a `Status:` whose state isn't `draft`,
  `approved`, `running`, `check-in` or `finished`, or one that doesn't end with an `Owner:` clause;
- a step whose `State:` word isn't in the vocabulary, or isn't the first line
  under the heading; a `done` step with no commit, or whose heading and line
  disagree about done; a `running` step with no holder; a `parked` step that
  names no queue item, or one that isn't in the queue;
- a PR row with an unknown state, a step id that doesn't exist, or a step
  listed in two rows; a row that is `ready` or merged with a step that
  isn't `done`;
- a duplicate `D`, `C` or row number; a Decision log entry with no `D<n>,
  <kind>` opening or a kind outside `reversible` and `one-way`; a
  `reversible` decision with no `Undo:`; a queue item missing `Kind:`,
  `Rec:` or `Outcome:`, or with a kind outside the five.

It says nothing about what to do next. A step with no `State:` line is
`todo`, a missing run section is empty, and a step in no PR row is allowed
(a decision or a note has no PR). A step heading may carry its milestone
(`m2.s1`) or leave it to the milestone heading above it.

## The restack script

    restack.py --squash S --base-head T [--branch B] [--message M] [--repo DIR]
    restack.py --finish [--repo DIR]

What it does, and its exit codes, are in its docstring and in
[git.md](../personal-standards/standards/git.md#stacked-prs) "Merging". It
prints `key=value` facts and makes no judgment about the result. One of them
is

    diff_changed=true|false

True when the layer's own diff after the restack differs from its diff
before (`git patch-id --stable` over base..HEAD against squash..new head),
and always true after `--finish`. False when the squash was already in the
branch. [`prs.md`](prs.md) "Stacks" reopens the layer's PR review on it.

## The spend tally

    token_tally.py --session-dir <dir> [--table <plan-models.md>]

One JSON object: the session's tokens and API-equivalent dollars per model,
one row per subagent with the model it ran on, and the total, priced from
the price table in
[plan-models.md](../personal-standards/standards/plan-models.md#model-price-table)
at run time:

    {"session": "<session id>", "usd": 9.4, "output_estimated": true, "unpriced": [],
     "models": {"<model id>": {"input": 0, "cache_read": 0, "cache_write": 0, "output": 0, "usd": 0.0}},
     "agents": [{"label": "m2.s2 worker", "model": "<model id>", "usd": 1.2}]}

`<dir>` is the session's directory under `~/.claude/projects/<slug>/`; the
script reads its sibling `<session id>.jsonl` and every `agent-*.jsonl` under
`subagents/`. A call counts once, from its line with `stop_reason`; a call
with none has its output estimated at 1,000 tokens and sets
`output_estimated`. A model with no row in the table is listed under
`unpriced` and left out of `usd`. Pricing is per call: a row whose "Used by"
cell reads "prompts of 100k tokens or less; $a / $b / $c above" (Haiku 5.5's)
prices a call at the long-context rate when its prompt, input plus cache reads
and writes, is over the limit, and at the standard rate otherwise; keep that
wording when you edit the row. The `agents` rows let a dispatcher see a
unit that ran on another model than the one it asked for. It prints nothing
else and writes nothing.

## The worker guard

`hooks/claude-hooks.json` registers `scripts/worker_guard.py` on
`PreToolUse` `Bash`, as its own entry with no exit-2 fallback. It acts only
when the hook input's `agent_type` is `<plugin>:plan-worker`, which roots and
drivers both dispatch, and it denies the clearly outward commands
(`git push`, the `gh pr`, `gh release` and `gh workflow` commands that write, a `gh api` call that isn't a GET,
a goreleaser release, package publishers, and `merge_gate.py` with `--merge`: only the root merges) and a run of the repo's own
publish, release or deploy script or make target without its dry-run form.
Every other caller gets no output and exit 0, and so does any error of the
hook's own: it sees every `Bash` call of every session, so it fails open.

The guard reads Bash only, so `plan-worker.md`'s frontmatter closes the
rest with `disallowedTools` (a comma-separated string, Claude Code's own
field): the GitHub `merge_pull_request`, `push_files` and
`enable_pr_auto_merge` tools and the GitHub write tools that push, open or edit
a PR, or change what the merge gate reads (`create_or_update_file`,
`delete_file`, `create_branch`, `update_pull_request_branch`,
`create_pull_request`, `update_pull_request`, `pull_request_review_write`,
`add_issue_comment`, `add_reply_to_pull_request_comment`,
`resolve_review_thread`, `actions_run_trigger`, `create_repository`,
`fork_repository`); `Agent` and `Task`, so a worker's nested
subagent can't run outside the guard and a worker does its unit itself; the
session tools (`create_session`, `archive_session`, `unarchive_session`,
`interrupt_session`, `send_message`, `switch_environment`,
`request_computer_folder`), the card tool (`spawn_task`) and the
scheduled-task tools (`send_later`, `create_trigger`, `update_trigger`,
`delete_trigger`, `fire_trigger`, `CronCreate`, `CronDelete`,
`ScheduleWakeup`). `tests/orchestrate_check.py` fails when one is missing.

The guard sees an outward command however it is spelled. It reads a quoted
or escaped word as the plain word (`git 'push'`, `"git" push`,
`gh pr 'create'`, `pu''sh`, `\git push`, a backslash-newline), but only a
word that stands alone: a quoted string with a space or a `$` in it stays a
string, so `echo "git push"`, `grep 'make release' f` and
`git commit -m "git push fix"` pass. It skips the global options before the
subcommand, with the value as its own word or after `=` (`git --git-dir . push`,
`git -C d -c k=v push`, `gh -R o/r pr create`, `gh pr --repo o/r merge`,
`npm --registry x publish`, `cargo +nightly publish`, `pnpm -r publish`,
`yarn workspace p npm publish`, `uv --directory d publish`), accepts the
tool named by a path (`/usr/bin/git`) or run through a wrapper with flags of
its own (`exec -a x`, `stdbuf -o0`, `ionice -c 3`, `time -f %e`), reads a git
alias set with `-c` that pushes or runs a shell, and finds a package
publisher in `python -m twine`, `uvx twine`, `docker buildx build --push`
and the other tools its docstring lists. A publish passes only with a
`--dry-run` (or `--dry-run=true`) anywhere in the call, before or after the
subcommand, so `npm --registry x publish --dry-run` passes and
`npm publish --dry-run=false` doesn't. A package script named
`release`, `publish` or `deploy` is caught behind `npm --prefix d run`,
`pnpm --filter p run`, `yarn workspace p` and a bare `pnpm release`, and a
script behind `bash -o pipefail` or `bash -euo pipefail` (a short-flag cluster
ending in `o` or `O` takes the next word). A subcommand ends at whitespace or a
separator, and git's own options (`-C`, `-c`, `--git-dir`) take their values, so
`git -c push.default=x status` and `git -C push status` pass, as does a quoted
`-c alias.l='log --oneline'`; only an alias value that began with `!` or is a
push is read as one. A worker's `merge_gate.py --merge` is denied by any path,
however the word is quoted; `merge_allow.py` stays silent for every subagent.

The guard doesn't run a shell, so a command built from a variable
(`g=git; $g push`), a command substitution's output, an escape inside
`$'...'` and a git alias in a config file get past it. It is a deny list over
`shell_scan.py`'s reading of the command, so the worker brief
([`briefs.md`](briefs.md)) still forbids every outward action and a worker
reports any limit it broke. The denial tells the worker to stop and return
the one question.

## The consistency check and tests

`tests/orchestrate_check.py` keeps the copies that still exist in step:

- the manifest lists exactly the agent files present (`plan-worker` alone),
  has no `workflows` field, and its hooks register `worker_guard.py` on
  `Bash` as its own fail-open entry, with no entry for a script that is gone;
- `plan-worker` keeps `model: inherit`;
- every link in `SKILL.md` resolves;
- the state, PR-state, header-state, decision-kind and queue-kind
  vocabularies in [`file.md`](file.md) equal `plan_state.py`'s;
- the refusal reasons and risk-floor classes above appear in
  `merge_gate.py` and its `--floor` output;
- no file of the skill outside `tests/` carries a model id or a
  tier-to-model table row: the picker is the one copy.

`tests/test-orchestrate.sh` runs it with `test_plan_state.py`,
`test_worker_guard.py`, `test_restack.py`, `test_token_tally.py` and
`test_merge_gate.py`.
