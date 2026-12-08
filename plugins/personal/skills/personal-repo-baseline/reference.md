# personal-repo-baseline reference

The parts of the baseline a run rarely needs. `SKILL.md` names each one at
the point it applies; read only that section.

Contents:

- Why it's per repo
- What repo-facts.sh prints
- What merge_settings.py does
- Managed by an infrastructure repo
- GitHub
- On a runner, don't send the PATCH
- Settings by hand
- Files in this skill

## Why it's per repo

| Item | Why it's per repo |
|------|-------------------|
| **Claude settings** | A plugin's settings carry only `agent` and `subagentStatusLine`, and cloud sessions read the repo's `.claude/settings.json`, never `~/.claude/settings.json` |
| **Merge settings** | Squash makes the PR opener the author on `main` and the description the commit message. GitHub's defaults (`COMMIT_OR_PR_TITLE` and `COMMIT_MESSAGES`, merge commits and rebase on) copy every branch commit message onto `main`, and a rebase merge puts the agent there as author |
| **PR template** | Agents get the layout from the plugin and the `personal-review-guide` skill; people opening a PR on GitHub, and tools the plugin doesn't reach, get it only from the repo |
| **Reviewer instructions** | Copilot's code review reads the repo's instructions, never the plugin; without them it rates every finding by its own scale and flags scenarios nobody runs |
| **CI on draft PRs** | `personal-ship-it` fixes CI while the PR is a draft; a workflow that skips drafts reports nothing then, and without `ready_for_review` it doesn't run on that commit when the PR goes ready either, so a required check waits for the next push |
| **Docs map and link check** | The docs map is the repo's own ladder: only the agent that reads the repo's docs can draft it, and the plugin carries the rule, not the repo's file names. The plugin can't run CI in a repo, so the link check has to live in one |
| **Merge deploys line** | Only the Owner knows what merging to this repo's default branch deploys, and the root's merge gate reads the answer from the repo's own `AGENTS.md` on the default branch (`personal-plan-orchestrate`, scripts.md "The deploy declaration"). A repo without the line never clears the gate, so a root never merges there until the Owner declares it |

## What repo-facts.sh prints

Per repo (default: the current directory) it prints:

- the root, `origin` (credentials masked), its host, the `owner/name`
  parsed from it, the branch, and the commit count
- for `.claude/settings.json`: whether it exists (and where a symlink
  points), whether git tracks it, whether it differs from `HEAD`, origin's
  default branch and whether the file matches it there (local refs, as of
  the last fetch), whether it parses, any duplicate keys, and its contents
  verbatim
- for `.claude/settings.local.json`: key names only
- for the PR template: each file GitHub reads (any case of
  `pull_request_template.md` at the root, in `.github/` or in `docs/`, and a
  `.github/PULL_REQUEST_TEMPLATE/` folder), whether it has `## Review
  guide`, a `Review tier:` line and `## Before and after`, and its contents
  verbatim
- for `.github/copilot-instructions.md`: whether it exists, whether it has
  a "Code review" heading and the `blocking:` label, and its contents
  verbatim
- for the docs map: whether `AGENTS.md` and `CLAUDE.md` exist at the root,
  whether `AGENTS.md` has a `## Docs` heading, each top-level directory
  (hidden ones, `node_modules`, `vendor`, `dist`, `build`, `target`, `venv`,
  `__pycache__`, `coverage` and `out` left out) with whether it has a
  `README.md`, and which workflows run lychee (a comment doesn't count)
- for each workflow in `.github/workflows/`: whether it mentions
  `pull_request`, and the lines naming `pull_request`, `types`, `draft` or
  `ready_for_review`, with line numbers (comments left out)
- nothing about the `Merge deploys:` line: the script doesn't parse it. The
  audit reads `AGENTS.md` itself, skipping fenced and indented code as the
  merge gate does
- GitHub's value for every key in `templates/github-merge-settings.json`,
  plus `full_name`, `default_branch`, and `permissions`, from
  `gh api repos/<owner>/<name>` (REST; Claude Code's cloud proxy refuses
  GraphQL)

It needs bash, git, and python3. Without `gh`, or without access, the GitHub
section says why. It reads GitHub only when origin's host is github.com,
Claude Code's cloud git proxy, or an ssh alias for github.com, such as
`github.com-lolay` (resolved with `ssh -G`; without ssh, a host with no dot
or a `github.com-*` alias is read unresolved). Any other host (GitLab, an IP
address, a local path) gets a "not read" line, since the same `owner/name`
on GitHub would be another repo. A `null` GitHub value means GitHub didn't
return it, usually because the token can't administer the repo;
`permissions` shows what it can do.

## What merge_settings.py does

It adds missing keys, merges objects key by key, and leaves every other
existing value alone unless `--take <dotted.path>` names it. It never removes a
key, puts `$schema` first, writes 2-space JSON, and refuses a file that isn't
a JSON object or has duplicate keys. A file that already matches, whatever
its formatting, is left as it is, and a symlinked file is written through
the link. Removing a key is a hand edit after a yes.

## Managed by an infrastructure repo

When the organization keeps its repos'
settings in Terraform (`../personal-standards/standards/infrastructure.md`
"GitHub Organization", that section only), the repo's entry in that repos map is the merge
settings' home, and a PATCH here is drift the next release reverts, and an
ungated write in that repo's terms. Signs: the Owner says so, the organization
has an infrastructure repo whose repos map lists this repo, or this repo's or
the organization's docs say its settings are managed. When you can't tell, ask
before offering the PATCH. For a managed repo, never send it: report the
difference, and propose the change to the repo's map entry, as a PR in the
infrastructure repo under that repo's own rules (its `AGENTS.md`), or as a card
for a session there.

## GitHub

For a repo no infrastructure repo manages, on a workstation, with
the Owner's yes for this repo (a runner can't send it; see below):

```
gh api -X PATCH repos/<owner>/<name> --input <skill-dir>/templates/github-merge-settings.json --silent
```

If the Owner approved only some values, send just those (`-F key=true` for booleans,
`-f key=VALUE` for strings) instead of `--input`, within two limits, since
GitHub can refuse the PATCH with a 422: the two `squash_merge_*` values go
together, as one of the pairs Settings offers (the baseline's `PR_TITLE`
with `PR_BODY`; `COMMIT_OR_PR_TITLE` only with `COMMIT_MESSAGES`), and at
least one merge method stays on. If their subset breaks either, say which and
ask again. It needs admin on the repo.

## On a runner, don't send the PATCH

Claude Code's cloud GitHub proxy
refuses repository settings writes (HTTP 403 "Repository settings writes
are not permitted through this proxy."); reads go through. So when
`CLAUDE_CODE_REMOTE=true`, or a PATCH already got that 403, don't attempt or
retry it, with or without a yes. Give the Owner the command to run on a
workstation:

```
gh api -X PATCH repos/<owner>/<name> -F allow_squash_merge=true -F allow_merge_commit=false -F allow_rebase_merge=false -f squash_merge_commit_title=PR_TITLE -f squash_merge_commit_message=PR_BODY -F delete_branch_on_merge=true
```

plus the Settings path below (a subset the Owner wants follows the limits above),
and once they say it's done, re-run the audit (Step 5).

## Settings by hand

If `gh` is missing or the call is refused, don't work around it: give the Owner the
values to set by hand in Settings → General → Pull Requests:

- **Allow merge commits**: off
- **Allow squash merging**: on, with the default message **Pull request title
  and description**
- **Allow rebase merging**: off
- **Automatically delete head branches**: on

## Files in this skill

| File | Purpose |
|------|---------|
| `SKILL.md` | The baseline, workflow, and invariants |
| `reference.md` | The rationale, the scripts' output and behaviour, and the GitHub branches |
| `templates/claude-settings.json` | The baseline keys for a repo's `.claude/settings.json` |
| `templates/github-merge-settings.json` | Target GitHub merge settings; also the PATCH body |
| `templates/pull_request_template.md` | The review-guide PR template for a repo without one |
| `templates/copilot-instructions.md` | Copilot code review instructions: feedback labels and the real-use bar |
| `templates/docs.yml` | The link-check workflow: `lychee --offline` over the repo's Markdown |
| `scripts/repo-facts.sh` | Read-only facts per repo (facts only, no verdicts) |
| `scripts/merge_settings.py` | Mechanical, key-preserving merge of a template into a JSON file |
| `tests/test-repo-baseline.sh` | Fixture tests for both scripts, with a stub `gh`; `make -C agents test` runs it |
