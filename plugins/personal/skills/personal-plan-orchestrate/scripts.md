# Scripts, hooks and agents

What this skill's code is for and the interface each piece has. A run is a
markdown file and a root with judgment, so the code is small: it gathers
facts (core.md "Facts in script, judgment in agent"). The one verdict is the
merge gate's, and it can only be declined.

`K` in the skill's commands is the absolute path of `scripts/`. Every script
runs as `python3 -I "$K/<name>"` (the merge gate's merge in the exact form
[The merge gate](#the-merge-gate) gives) and needs Python 3.9 or later. The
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
| `scripts/worker_guard.py`, `scripts/shell_scan.py`, the `Bash` and GitHub write-tool entries in `hooks/claude-hooks.json` | Workers never push, publish or deploy, and a rule that must hold every time is a hook. [The worker guard](#the-worker-guard) |
| `claude-agents/plan-worker.md` | The agent type a unit's subagent runs as. It carries the unit limits into every dispatch, follows [`briefs.md`](briefs.md) "Worker brief", and is what the guard keys on. Its model is `inherit`: the caller sets it |
| `tests/orchestrate_check.py` and the suites beside it | [The consistency check and tests](#the-consistency-check-and-tests) |

## The merge gate

    python3 -I $K/merge_gate.py --repo <owner>/<repo> --pr <number>           check
    python3 -I $K/merge_gate.py --repo <owner>/<repo> --pr <number> --merge   check again, then squash-merge that head if it clears
    python3 -I $K/merge_gate.py --floor                                       print the path table and the prose carve-out

`$K` is the absolute path of this skill's `scripts/` folder, written out.
The root writes the merge in exactly the second form. Where the plugin's
merge-allow hook is installed, only this exact spelling skips the permission
prompt; any other spelling (extra flags, shell syntax, a relative path,
`python3` without `-I`) prompts. Elsewhere every spelling prompts unless the
Owner allowlists it. The check-only form is the same command without
`--merge`.

**Inputs.** The command line names the PR and nothing else. Everything the
verdict rests on the script reads itself, through `gh api` (REST only: a
cloud proxy refuses GraphQL), independently of `personal-ship-it`'s
`pr_state.py`:

- the PR: state, draft, author, base, head commit, mergeable state, body;
- its changed files, every page, with rename sources and patches;
- check runs and statuses on the head; reviews; review threads; review
  requests;
- the run's identity: the login `gh api user` returns;
- the repo's default branch, and `AGENTS.md` at its head;
- with the prose carve-out on, each changed `SKILL.md` and Cursor rule at the
  PR head, to place its frontmatter. Its content only decides where the
  frontmatter ends, so a read can keep a path on the floor but never clear
  one the rest refuses.

From the PR's text it reads only the `Review tier:` line, which can only
refuse.

It never reads a label, a comment's text, the PR head's own `AGENTS.md`, the
milestone file or anything the root could pass it. No flag skips a check
and none adds a clearance.

**Output.** One JSON object on stdout:

    {"clears": false, "repo": "o/r", "pr": 12, "head_sha": "<sha>", "base": "main",
     "identity": "login", "tier": "[check]", "risk_tags": [], "merge_deploys": "dev",
     "merge_prose": "yes", "carved_out": ["plugins/p/skills/s/SKILL.md"],
     "refusals": [{"reason": "risk_floor", "class": "owner", "floor": "agent-rules", "paths": ["AGENTS.md", "plugins/p/skills/t/SKILL.md"],
                   "not_carved": [{"path": "plugins/p/skills/t/SKILL.md", "why": "it changes the frontmatter (lines 1-4 at the PR head)"}]},
                  {"reason": "ci", "class": "not-ready", "detail": "check test is pending"}]}

`clears` is true only when `refusals` is empty. `merge_prose` is the
prose opt-in's value (`yes`, `no`, or null when the
line is absent, malformed or disagrees), `carved_out` the paths it cleared,
and a `risk_floor` entry's `not_carved` the Markdown paths it kept, each with
why. No list is cut short silently: `carved_out` lists at most 200 paths and
adds `carved_out_total` when there are more (the PR's row then ends
`and N more`, N being `carved_out_total` minus the 200 listed), and a
`risk_floor` entry's `paths` and `not_carved` list at most 50 each and add
`paths_total` and `not_carved_total`. A merge call that fails or isn't confirmed (a moved head answers 409) is an `error` refusal with `"merged": false`, never retried. `--floor` prints `{"floor": [{"floor", "class", "patterns"[, "words", "stems", "contains", "dirs"]}], "prose_carve_out": {...}}`. Exit 0 clears, 1 refuses, 2
means a read failed (`refusals` then holds one `error` entry). With
`--merge` and a clearance it merges with `merge_method=squash`, `sha` set to
`head_sha` so a moved head fails, and the title and message
[git.md](../personal-standards/standards/git.md#merging) gives, then adds
`"merged": true` and `"merge_commit_sha"`. A PR in a GitHub native stack (its
`stack` object, or `GET repos/<repo>/stacks?pull_request=<n>`) merges through
`PUT .../merge-async` instead, which GitHub's docs say is the only API that
merges a stacked PR: squash only, `merge_action=direct_merge`, the same `sha`,
then reads of `merge-async/<uuid>` until it says `merged`; anything else is the
same `error` refusal. `base` keeps that to the bottom layer. With `--merge` and
a refusal it merges nothing and exits 1.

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
| `tier` | The body has no `Review tier:` line outside fenced code, a code fence never closes, the line's leading tags name no tier or two different ones (across lines too), the body reads differently with and without its line separators (see below), the tier is `[study]`, or it is `[skip]` and the prose carve-out cleared a path (`carved_out` isn't empty) | `owner` |
| `risk_tag` | A `Review tier:` line carries a risk tag: any leading tag that isn't a tier, or any of `[security]`, `[financial]`, `[pii]`, `[concurrency]`, `[hotspot]` anywhere on the line. Tags unite across lines | `owner` |
| `risk_floor` | A changed path is on the floor, after "The prose carve-out" below where the repo opts in. One entry per floor class, with its paths | `owner`; `one-way` for the `migrations` class |
| `deploys_undeclared` | `AGENTS.md` on the default branch has no `Merge deploys:` line, one that isn't `nothing`, `dev` or `prod`, two that disagree, a code fence that never closes, or a control or separator character anywhere in the file | `owner` |
| `deploys` | That line says `prod` | `one-way` |
| `files_incomplete` | GitHub listed fewer files than the PR changed | `owner` |
| `error` | Any read failed | `owner` |

The `Review tier:` key and the tags are read without regard to case, and
a line inside a fenced code block is skipped. The tier is the tier tag
(`[study]`, `[check]`, `[skim]`, `[skip]`) in the leading run of tags after the
colon; a tier word later on the line is prose and never becomes the tier. The
risk tags are the known ones in `review.md` "Risk tags", counted wherever they
sit on the line, so `Review tier: [check], because x [security]` refuses.
GitHub shows a lone `\r`, `\x0b`, `\x0c`, `\x1c`-`\x1e`, `\x85`, U+2028 or
U+2029 inside one line, so the body is read twice, split on each of those and
on `\n` alone, and a body whose tiers, tags or tier lines differ between the
two (`Review tier: [check]` U+2028 `[security]`) refuses `tier`. Emoji and
joiners are no separator. A PR with any `carved_out` path clears at `[skim]`
or `[check]` only: at `[skip]` it refuses `tier`, since the author-set tier
is the only gate on carved-out prose and `[skip]` is for generated changes
that trust the tooling, which a hand-written rule edit isn't.

**The deploy declaration.** A repo opts into root merges with one line in
its `AGENTS.md` on the default branch:

    Merge deploys: nothing | dev | prod

`nothing` and `dev` pass. `prod` refuses every merge. A repo without the
line never clears, so root merges are off until the Owner turns them on in a
PR the Owner merges (`AGENTS.md` is on the floor). A repo that deploys
`main` to dev and tags to prod says `dev`. A second line beside it opts
into "The prose carve-out" below:

    Merge prose rules: yes | no

Only an exact lowercase `yes` turns it on. Both lines are read the same way:
from `AGENTS.md` on the default branch's head, never the PR's copy; at the
start of a line (up to three spaces), outside fenced and indented code. A
missing line, any other value (`Yes`, `true`, `yes | no`), or two lines that
disagree turn the carve-out off, and `merge_prose` reports null. Fences are
read by the `Review tier:` rule: one closes only on the same character, at
least as long. A fence in `AGENTS.md` that never closes makes both lines
malformed, since it could hide either: the carve-out is off and
`deploys_undeclared` refuses.

`AGENTS.md` is read fail closed against text a reviewer sees differently from
the gate. Lines end on `\n` alone, and a `\r` just before it is dropped, so
a CRLF file reads the same. A file with any other control character (C0 and
C1, DEL; tab is fine), a `\r` not before a `\n`, U+2028, U+2029 or a bidi
control (U+200E, U+200F, U+202A-U+202E, U+2066-U+2069) is malformed whole:
`merge_prose` is null and `deploys_undeclared` refuses. So
`Prose rule edits always go to the Owner.` U+2028 `Merge prose rules: yes`,
one sentence on GitHub, never opts in. HTML comments are not handled.

**The risk floor.** A fixed table in the script, matched case-insensitively
against every path the PR touches. `--floor` prints it, so the tests and
this file read one copy. A repo can lower it in one place only, the
prose carve-out below, and only by its own opt-in. The table is one generic
list for every repo and each name matches at any depth, so a repo with
application code under a folder such as `agents/`, `bin/` or `setup/` sees
Owner refusals there. A newline in a path doesn't stop a match.

| Class | Paths |
| --- | --- |
| `dependencies` | Manifests and lockfiles of every ecosystem (`package.json`, `*.lock`, `*-lock.*`, `bun.lock*`, `pyproject.toml`, `requirements*.txt`, `go.mod`, `go.sum`, `Cargo.toml`, `Gemfile*`, `Package.swift`, `Package.resolved`, `*.gradle*`, `gradle/**`, `pom.xml`), tool version pins (`.tool-versions`, `.python-version`, `.nvmrc`, `.terraform-version`), `vendor/**`, `.gitmodules`, `setup.py`, `setup.cfg`, `Pipfile*`, `constraints*.txt`, `requirements/**`, `go.work*`, `Podfile*`, `Cartfile*`, `*.gemspec`, `.yarnrc*`, `pip.conf`, `uv.toml`, `npm-shrinkwrap.json`, `pnpm-workspace.yaml`, `requirements.in`, `*.pbxproj` |
| `ci` | `.github/**`, `.gitlab-ci.yml`, `.circleci/**`, `CODEOWNERS`, `.pre-commit-config.yaml` |
| `migrations` | `**/migrations/**`, `**/migrate/**`, `**/alembic/**`, `prisma/**`, `*.sql`, `**/schema.*`, `*.proto`, `openapi*`, `openapi*/**` (a directory), `api/contract/**` (architecture.md "Repo Layout"), `swagger.*`, `migrations.*` (a file, beside the `**/migrations/**` directory), `*.graphql*`, `firestore.rules`, `firestore.indexes.json`, `storage.rules`, `database.rules.json` |
| `auth` | A path with a word (split on punctuation, camelCase and letter/digit edges, so `src/Auth.swift` and `app/passwords.py` count) that is `auth`, `authn`, `authz`, `authentication`, `authorization`, `authorize`, `oauth`, `oidc`, `saml`, `sso`, `login`, `signin`, `mfa`, `totp`, `iam`, `rbac`, `acl`, `permission(s)`, `crypto`, `jwt`, `password`, `credential(s)`, `otp`, `2fa`, `acls`, `access`, `sign`, `signed`, `hmac`, `kms`, `tls`, `mtls`, `logon`; or that starts with `auth`, `login`, `passw`, `credential`, `permission`, `session`, `token`, `passkey`, `apikey`, `logout`, `signup`, `openid`, `csrf`, `cookie`, `ldap`, `bearer`, `vault`, `role`, `signat`, `signing`, `signer`, `polic`, `argon` or `cert` (`authenticate`, `passwd`, `sessions`, `tokens`, `passkeys`, `cookies`, `vaults`, `roles`, `signature`, `policy`, `argon2`, `certs`); or that has `crypt` anywhere (`encryption`, `decrypt`, `bcrypt`, `scrypt`); or a path under a folder named `keys` in any case (`src/keys/rotate.go`). `access` and `sign` are whole words only, so `accessibility`, `accessor` and `signal` stay off. Two or three neighbouring words joined also count, so `sign-in` reads as `signin`, `api_key` and `ApiKeys` as `apikey`, `log_on` as `logon`, and `2fa` (split at the digit) as `2fa`. It goes wide on purpose: `AUTHORS`, `src/rolesorted.py` and `src/session.py` hit it, and a hit only sends the PR to the Owner. A repo that opts into the prose carve-out lifts it from Markdown |
| `secrets` | `secrets/**`, `.sops.yaml`, `*.sops.*`, `access.map`, `.env`, `.env.*`, `*.age`, `*.pem`, `*.key`, `*.p12`, `*.keystore`, `*secret*`, `*secret*/**` (a directory), `*.tfstate*`, `.npmrc`, `.netrc`, `.pypirc`, `id_rsa*`, `id_ed25519*` |
| `release` | `version.txt`, `VERSION`, `CHANGELOG.md`, `.goreleaser.*`, `*release-please*`. Not `.changelog/` fragments, which every PR adds |
| `infrastructure` | `*.tf`, `*.tfvars`, `*.hcl`, `terraform/**`, `infra/**`, `infrastructure/**`, `k8s/**`, `kubernetes/**`, `helm/**`, `charts/**`, `Pulumi.*`, `*.bicep` |
| `deploy` | `Dockerfile*`, `*compose*.y*ml`, `deploy/**`, `deployment/**`, `cloudbuild*`, `app.yaml`, `firebase.json`, `.firebaserc`, `fly.toml`, `vercel.json`, `netlify.toml`, `wrangler.toml`, `Procfile`, `skaffold.yaml`, `fastlane/**`, `apphosting.yaml` |
| `agent-rules` | `AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, `REVIEW.md` at any depth; `.claude/**`, `.cursor/**`, `.codex/**`, `.agents/**`, `.grok/**`, `.gemini/**`, any `*-plugin/**`; `**/skills/**`, `**/rules/*.mdc`, `plugins/**`, `standards/**`, `.githooks/**`, `.husky/**`, `allowlists/**`, `agents/**` (this repo's installer, hooks, libs, tests and org settings); `bin/**` (scripts on the Owner's `PATH`), `dotfiles/**` (shell, git, terminal and editor config symlinked into the Owner's home), `macos-launchers/**` (the `.app` wrappers that launch the Owner's apps under a second account) and `setup/**` (the checklists and runbooks that set up the Owner's machines and agent hosts); and a file named bare `standards`, `plugins` or `skills`, such as this repo's root `standards` symlink |

**The prose carve-out.** With `Merge prose
rules: yes`, agent-rule Markdown (standards, `core.md`, `SKILL.md` bodies,
reference docs, READMEs, the generated Cursor rule) clears at `[skim]` or
`[check]` with green CI (at `[skip]` it refuses `tier`), and the code that
enforces the rules stays with the Owner. Markdown is a path ending `.md`, or
`.mdc` for a Cursor rule; the suffix is case-sensitive. The carve-out lifts
two classes and no other:

| Class | Lifted from |
| --- | --- |
| `auth` | Every Markdown path. The class reads names, never text, so a standard about sessions or tokens clears like any other |
| `agent-rules` | A Markdown path with no folder named `scripts`, `hooks`, `tests`, `test`, `testdata`, `fixtures`, `allowlists`, `claude-agents`, `agents`, `templates` (copied into other repos), `commands`, `workflows` or `bin`, or starting with a dot, not named `plan-models.md` in any case (`token_tally.py` parses its price table), whose every `agent-rules` pattern is `**/skills/**`, `**/rules/*.mdc`, `plugins/**` or `standards/**`. So `AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, `REVIEW.md` (and `standards/review.md`), `*-plugin/**`, `allowlists/**`, `agents/**`, `bin/**` and the other machine folders keep it |

Four tests apply to both:

| Test | The path |
| --- | --- |
| A recordable name | Every character is an ASCII letter or digit, a space, or one of `. _ / @ + ( ) ~ , = -`, since the root copies `carved_out` into a `## PRs` table cell. A path with a pipe, a backtick, a control character or a non-ASCII letter stays, with the why "its name has characters that can't be recorded safely" |
| Both names | A rename is checked by its old and its new name, each on its own: a rename out of an enforcement path keeps the old name on the floor |
| A readable patch | A patch GitHub left out (a pure rename among them) or cut off stays, and so does one with a symlink's shape, since the files API gives no mode: one hunk, each side from line 1 (or empty, for a file added or deleted), one side exactly one line. A Markdown file added or deleted whole with more than one line clears |
| Frontmatter | Only for a `SKILL.md`, whose frontmatter grants `allowed-tools`, `hooks` and `model`, and a Cursor rule (`*.mdc`), whose frontmatter sets `alwaysApply` and `globs`, whichever class lifts it (an auth-named path included). A rename into or out of such a name stays, whatever the patch, since it makes a frontmatter live or drops one unchecked. Otherwise the gate reads the file at the PR head, one call per file, and places its frontmatter: line 1 opens it (three or more dashes, past a BOM, then only whitespace) and the first later line that is exactly `---` closes it. A patch that changes a line at or above the closer stays, and so does every edit when the head has no such block, isn't there (a deleted file), or has a character that can hide a line (as for `AGENTS.md` below). A read that fails is an `error`. Other Markdown needs only the tests above |

Any other class the path hits still refuses: `standards/secrets/` stays on
`secrets`, a skill's `CHANGELOG.md` on `release`. What stays with the Owner,
opted in or not: `AGENTS.md`, which holds both lines; `.claude/` and the
other harness folders; `allowlists/`, `agents/` and the machine folders;
under `plugins/` and `skills/` the scripts (`merge_gate.py` among them),
hooks, guards, tests and their fixtures, `claude-agents/`, `commands/`,
`templates/`, `plan-models.md` and manifests; a `SKILL.md` or Cursor rule
frontmatter, or its rename; a symlink-shaped or missing patch; and every other class,
CI workflows among them. A path the floor doesn't list, such as a `tests/`
folder or a `Makefile` elsewhere in a repo, was never on it. `--floor`
prints the carve-out as `prose_carve_out`.

Tests: one per `reason`, one per tier-line form (a risk tag at each position and
in each case, the key's case, a tier word in prose, fenced and unclosed code),
one per floor class, one per auth stem, one per later-added floor pattern; for
the carve-out one per class of path (agent-rule Markdown clears, auth-named
Markdown clears, enforcement code, `templates/` and `plan-models.md` stay, a
`SKILL.md` frontmatter edit or rename stays while a body edit clears, a
symlink-shaped or missing patch stays, `AGENTS.md` stays, and without the
opt-in nothing is carved), names a table cell can't hold, a newline in a path, the opt-in's
forms, renames, a seeded property test (random Markdown files and edits, long
frontmatters among them, Unicode whitespace after the dashes with U+FEFF and
NEL among it, diffs at contexts 0 to 3, placed against the new file as the
head: every edit that moves the real frontmatter in either reading of a loader,
by an oracle written apart from the gate, stays, and an edit shown below a
plain closer clears), carved-out prose at each tier, 250 carved-out paths
reporting their total, a clearing PR, `--merge` on a refusal merging nothing,
and a head that moved between check and merge.

## The file parser

    plan_state.py <file>     one JSON object; exit 1 when `problems` is non-empty, 2 when the file can't be read

It parses the shape [`file.md`](file.md) defines, and `<topic>-history.md`
beside the file when it exists, and prints what it found:

    {"status": {"state": "running", "owner_needed": false, "text": "<the line>"},
     "run_branch": "claude/plover/plan", "root": {"id": "<session id>", "url": "<link>"}, "budget": "<the line>",
     "steps": [{"id": "m2.s1", "tier": "xdeep", "state": "done", "commit": "a1b2c3d", "pr": 2, "holder": null, "item": null, "line": 120, "folded": false}],
     "prs": [{"n": 2, "number": 201, "branch": "<branch>", "base": "<branch>", "steps": ["m2.s1"], "tier": "[study]", "risk_tags": [], "state": "ready", "driver": "<session id>"}],
     "decisions": [{"id": "D4", "kind": "reversible"}],
     "deviations": 9,
     "queue": [{"id": "C1", "kind": "decision", "outcome": "pending", "title": "<title>"}],
     "folded": ["m1"],
     "history": {"milestones": ["m1"], "steps": ["m1.s1"], "decisions": ["D3"], "deviations": [1, 2], "items": ["C2"]},
     "problems": ["line 131: State `finished` is not one of todo, running, parked, done, dropped"]}

A step's `id` is its milestone's and its own (`m2.s1`), and its `line` is its
heading's. `holder` is the first word after `running` (`root`, `subagent` or a
session id), `item` is the `C<n>` a parked or dropped step names, and `pr` is the number
after `PR` on a `done` line. A PR row's `steps` is its Steps cell with ranges
(`m1.s1-s3`) expanded in file order; `tier` is the row's review tier and
`risk_tags` the other bracketed tags; `driver` is null for `-`. Text inside a
code fence is ignored, so an example in the plan is never a step. A folded
milestone's one-line steps (`- ✅ s1 - [exec] <title>: `<sha>`, PR 2 (<link>)`,
inside the milestone) are `done` steps with `folded` true
(a `- ⬜ ...: dropped, C<n>` line is a `dropped` one), their commit the
line's last backticked sha; `folded` lists those milestones. `history` is null
when there is no history file, else its folded milestones, their step ids,
Decision log ids, deviation numbers and `## Check-in items` ids.

`problems` are shape faults only, each with its line where it has one:

- a missing header line, a `Status:` whose state isn't `draft`,
  `approved`, `running`, `check-in` or `finished`, or one that doesn't end with an `Owner:` clause;
- a step whose `State:` word isn't in the vocabulary, or isn't the first line
  under the heading; a `done` step with no commit, or whose heading and line
  disagree about done; a `running` step with no holder; a `parked` step that
  names no queue item, or one that isn't in the queue; a `dropped` step that
  names no queue item (an answered one has left the queue);
- a PR row with an unknown state, a step id that doesn't exist, or a step
  listed in two rows; a row that is `ready` or merged with a step that
  isn't `done`;
- in a file with a `## Done when` section, a PR row with steps and no
  `- PR <n>:` line there;
- a duplicate `D`, `C` or row number; a Decision log entry with no `D<n>,
  <kind>` opening or a kind outside `reversible` and `one-way`; a
  `reversible` decision with no `Undo:`; a queue item missing `Kind:`,
  `Rec:` or `Outcome:`, or with a kind outside the five;
- a folded step with no commit, or a list line below a `Folded into` line that
  isn't a folded step (no check mark, a bad id); a milestone that mixes folded lines with
  step headings; a row that isn't merged naming a folded step; a folded
  milestone with no history beside the file, or one its history's
  `## Steps` lacks; a `D`, `C` or deviation number in both the file and its
  history; and the history's own Decision log and item faults, prefixed
  `history`.

It says nothing about what to do next. A step with no `State:` line is
`todo`, a missing run section is empty, and a step in no PR row is allowed
(a decision or a note has no PR). A step heading may carry its milestone
(`m2.s1`) or leave it to the milestone heading above it.

## The run lookup

`find_run.py <topic> [--handle <word>] [--remote origin]`, run inside the repo.
It fetches the branches under `claude/`, `codex/`, `cursor/` and `run/` (a cloud
clone often holds only one) and prints:

    {"topic": "search",
     "runs": [{"branch": "claude/plover/plan", "status": "running",
               "root": "<session id>", "handle": "plover"}],
     "handle": {"word": "plover", "branches": ["claude/plover/plan", "claude/plover/pr1"]}}

A branch is listed in `runs` when its own `specs/<topic>.md` names it on the
`Run branch:` line, so a PR branch that carries the spec is not. `root` is null
before a root is written. `handle` comes only with `--handle`. Exit 0 with the facts, 2 when git can't list or fetch.

## The restack script

    restack.py --squash S --base-head T [--branch B] [--message M] [--repo DIR]
    restack.py --finish [--repo DIR]

What it does, and its exit codes, are in its docstring and in
[git.md](../personal-standards/standards/git.md#stacked-prs) "Merging". It
prints `key=value` facts and makes no judgment about the result. One of them
is

    diff_changed=true|false

True when the layer's own changed lines after the restack differ from
its changed lines before (`git patch-id --stable` of a zero-context diff,
base..HEAD against squash..new head), after a clean restack or `--finish`.
Context lines don't count: a line another PR edited next to this layer's
changes the hunk, not what the layer does. False when the squash was
already in the branch. The driver tiers a resolved conflict whatever this
prints (a moved line prints false), and a clean restack on true. The tier
says who decides; none reopens the layer's PR review ([`prs.md`](prs.md)
"Stacks").
`--finish` also prints `head`, `base`, `squash` and `new_head`, the shas
the interdiff in `personal-ship-it` reference.md "Restacking" needs, and
`conflicted`, the files it treated as resolved.

    outside_conflicts=<files>|-|unknown

Printed by `--finish` only: a clean restack wrote nothing. The files whose
own changed lines differ after the restack (a zero-context patch id per
file) and that were not conflicted. A resolution edits the
conflicted files, so a file named here was rewritten: it is the layer's own
code and reopens its PR review ([`prs.md`](prs.md) "Stacks" item 5), unless
the interdiff shows the lines were already on main (a file another PR changed
identically is named too). `-`
when there is none, `unknown` after `--finish` of a restack an older copy
started.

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
`PreToolUse` `Bash`, as its own entry with no exit-2 fallback, and on the
GitHub write tools (below). It acts only
when the hook input's `agent_type` is this plugin's own `<plugin>:plan-worker`
(named by the skill folder, so a copy in another plugin answers to that one),
which roots and drivers both dispatch. Another plugin's `plan-worker` has its
own guard. It denies the clearly outward commands
(`git push`, the `gh pr`, `gh release` and `gh workflow` commands that write, a `gh api` call that isn't a GET,
a goreleaser release, package publishers, and `merge_gate.py` with `--merge`: only the root merges) and a run of the repo's own
publish, release or deploy script or make target without its dry-run form.
Every other caller gets no output and exit 0, and so does any error of the
hook's own: it sees every `Bash` call of every session, so it fails open.

`worker_guard.py`'s `WRITE_TOOLS` is the one list of GitHub write tools a
worker may not call: the tools that merge, push, open or edit a PR or an
issue, or change what the merge gate reads (`merge_pull_request`,
`enable_pr_auto_merge`, `disable_pr_auto_merge`, `push_files`, `create_or_update_file`, `delete_file`,
`create_branch`, `update_pull_request_branch`, `create_pull_request`,
`create_pull_request_with_copilot`, `update_pull_request`,
`pull_request_review_write`, `add_comment_to_pending_review`,
`add_issue_comment`, `update_issue_comment`, `issue_write` (its update
rewrites a PR's body and the `Review tier:` line the gate reads),
`sub_issue_write`, `assign_copilot_to_issue`, `request_copilot_review`,
`add_reply_to_pull_request_comment`, `resolve_review_thread`,
`unresolve_review_thread`, `actions_run_trigger`, `create_repository`, `fork_repository`). A second
`PreToolUse` entry in `hooks/claude-hooks.json` routes them to the guard on
any MCP server's name (`mcp__.+__(...)`, the guard's `HOOK_MATCHER`), so a
GitHub server under another name (`mcp__plugin_engineering_github__...`) is
denied too; any other tool that reaches it passes, and a non-worker always
passes.

`plan-worker.md`'s frontmatter closes the rest with a `tools` allowlist
(Claude Code's own field): Bash, Read, Edit, Write, Glob, Grep and Skill. Every
MCP tool is left out (the GitHub writes, the session, environment, PR-watch,
card and scheduled-task tools), and so are `Agent` and `Task`, so a worker's
nested subagent can't run outside the guard and a worker does its unit itself,
and `CronCreate`, `CronDelete` and `ScheduleWakeup`. An allowlist denies a tool
the harness adds later by default; the deny list it replaced had to name each
one, and it sat in every session's agent listing. `tests/orchestrate_check.py`
fails when the allowlist is missing or names anything outside its `PERMITTED`
set (an MCP tool, a wildcard, `Workflow`, or any of `FORBIDDEN`: `WRITE_TOOLS`
on the `github` server and the tools above), and
derives the hook's matcher from `WRITE_TOOLS`. Its own literal
`MUST_DENY` list (`merge_pull_request`, `enable_pr_auto_merge`,
`disable_pr_auto_merge`, `push_files`, `create_or_update_file`,
`create_pull_request`, `update_pull_request`, `pull_request_review_write`,
`add_issue_comment`, `issue_write`, `actions_run_trigger`) is checked
against the guard and the matcher each, so a tool dropped
from `WRITE_TOOLS` and its copies together still fails.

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
`pnpm --filter p run`, `yarn workspace p`, a bare `pnpm release` or
`pnpm -w release` (each runner's flags take their own values: pnpm's `-w` is a
boolean, npm's takes a workspace), and a workspace-wide run
(`pnpm recursive run`, `yarn workspaces foreach -A run`), and a
script behind `bash -o pipefail` or `bash -euo pipefail` (a short-flag cluster
ending in `o` or `O` takes the next word). A subcommand ends at whitespace or a
separator, and git's own options (`-C`, `-c`, `--git-dir`) take their values, so
`git -c push.default=x status` and `git -C push status` pass, as does a quoted
`-c alias.l='log --oneline'`; only an alias value that began with `!` or is a
push is read as one. A worker's `merge_gate.py --merge` is denied by any path,
however the word is quoted, with the interpreter named by a path
(`/usr/bin/python3`, `.venv/bin/python`) or as a free-threaded build or
`pythonw` (`python3.13t`), as a module (`-m merge_gate`,
`-m scripts.merge_gate`), under a module that runs it (`-m cProfile`,
`-m pdb`, `-m trace`, `-m runpy`, `-m coverage run`; the gate check reads
every module's operands, a reader's such as `-m doctest` too), behind a launcher
(`uv run`, `uv tool run`, `pipx run`, `poetry run`, `pdm run`, past their value options
such as `--python-preference` and a quoted value with a space in it,
`--directory "My Repos/x"`), as a program Python reads from stdin or as
code given with `-c` or `-e` (`python3 -c "exec(open('x/merge_gate.py').read())"
--merge`) when the command names the gate, and with a glob or a brace expansion's comma list
that can name it (up to 64 alternatives; a `{a..z}` sequence is not
expanded);
`merge_allow.py` stays silent for every subagent. The release-script check
reads the same forms (`/bin/bash scripts/release.sh`, `uv run python3
tools/release.py`, `python3 -m pdb scripts/release.py`, but not a module
that only reads the file: `-m pytest`, `-m pre_commit`, `-m doctest` and the
others `READ_MODULES` lists, also when another module runs it,
`-m coverage run -m pytest`,
`python3 < tools/release.py`, `python3 <(cat scripts/release.py)`), past an
interpreter's own subcommand (`tsx watch`, `deno run`, `deno task`, whose
task name is read as a script's, so `deno task deploy` is denied), and a
launcher in front of any outward command is taken out and the command checked as its own
(`poetry run git push`, `npx changeset publish`), also past an assignment
whose value is quoted or escaped (`X="a b" uv run ./release.sh`,
`FOO=a\ b git push`), which every check reads as one word. An interpreter's
or shell's no-run flag (`-e`, `-c`, `-n`, `--check`) counts only before the
script, so `node -e 'x'` and `bash -n scripts/release.sh` pass but
`node scripts/deploy.js -e production` and `bash scripts/deploy.sh -c prod`
are runs.

The guard doesn't run a shell, so a command built from a variable
(`g=git; $g push`), a command substitution's output, an escape inside
`$'...'`, a git alias in a config file, a brace sequence (`{a..z}`) in the
gate's word and a launcher it doesn't list
(`corepack`, `mise exec`, `asdf exec`, `conda run`) get past it. It is a deny list over
`shell_scan.py`'s reading of the command, so the worker brief
([`briefs.md`](briefs.md)) still forbids every outward action and a worker
reports any limit it broke. The denial tells the worker to stop and return
the one question.

## The consistency check and tests

`tests/orchestrate_check.py` keeps the copies that still exist in step:

- the manifest lists exactly the agent files present (`plan-worker` alone),
  has no `workflows` field, and its hooks register `worker_guard.py` on
  `Bash` as its own fail-open entry and once with `HOOK_MATCHER`, with no
  entry for a script that is gone;
- `plan-worker` keeps `model: inherit` and disallows each of `WRITE_TOOLS`
  as `mcp__github__<tool>`, with the subagent, session, card and
  scheduled-task tools;
- each tool in its literal `MUST_DENY` list is denied by the guard, matched
  by `HOOK_MATCHER` and the registered hook, and disallowed by `plan-worker`;
- every link in `SKILL.md` resolves;
- the state, PR-state, header-state, decision-kind and queue-kind
  vocabularies in [`file.md`](file.md) equal `plan_state.py`'s, its fold
  example's step lines parse as folded steps, and its history's sections
  are the ones `plan_state.py` reads;
- the refusal reasons and risk-floor classes above appear in
  `merge_gate.py` and its `--floor` output, its risk tags equal
  [review.md](../personal-standards/standards/review.md#risk-tags)'s table,
  and a missing `merge_gate.py`, one that doesn't import, or a missing
  `review.md` is a failure, with the other checks still run;
- no file of the skill outside `tests/` carries a model id or a
  tier-to-model table row: the picker is the one copy.

`tests/test-orchestrate.sh` runs it with `test_plan_state.py`,
`test_worker_guard.py`, `test_restack.py`, `test_token_tally.py` and
`test_merge_gate.py`. The merge gate is not optional: with the kit present, a
missing `merge_gate.py` fails the check and a missing `test_merge_gate.py`
fails the run. That suite pins that each separator and hiding character in
`AGENTS.md` hides no opt-in and refuses `deploys_undeclared`, that a CRLF
file still opts in, and that a body whose two readings differ refuses `tier`.
`tests/fixtures/fold/` holds a real run's milestone file at a check-in,
unfolded and folded with its history: `test_plan_state.py` checks both parse,
that the fold keeps every PR row and leaves no finished milestone's body, and
that every id resolves in the file or its history; personal-walk's suite walks
both queues and the history's items.
