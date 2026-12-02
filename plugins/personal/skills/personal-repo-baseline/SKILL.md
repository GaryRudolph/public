---
name: personal-repo-baseline
description: >
  Audit and apply the per-repo agent baseline: the settings the personal
  plugin can't carry. Today that's the repo's .claude/settings.json ($schema,
  and attribution set to "Assisted-by: Claude Code" for commits and PRs),
  GitHub's merge settings (squash only, PR title and description as the
  commit message, head branches deleted on merge), a PR template laid
  out as a review guide, Copilot review instructions that label feedback
  and skip findings that don't happen in real use, CI that runs on
  draft PRs, and the docs map in AGENTS.md with a CI link check. Dry-run first;
  apply repo by repo with confirmation; re-run any time to bring a repo up to the
  current baseline. personal-new-project runs it last. Triggers: "repo
  baseline", "set up this repo for agents", "add .claude/settings.json",
  "fix commit attribution", "Claude shows up as co-author", "squash merge
  settings", "CI doesn't run on drafts", "add a docs map", "check doc links in CI",
  "update this repo to the baseline", "personal-repo-baseline".
---

# Repo Baseline Skill

Standards reach every session through the `personal` plugin. A few settings
can't: they live in the repo or on GitHub, so each repo needs them once, and
again whenever the baseline grows. This skill audits them and applies what's
missing, and it's safe to re-run.

Load `../personal-standards/standards/git.md` ("AI attribution" under AI Agent
Behavior, and Merging) for the rules these settings serve.

## The baseline

| Item | Lives in | Target | Why it's per repo |
|------|----------|--------|-------------------|
| **Agent attribution** | `.claude/settings.json` | [`templates/claude-settings.json`](templates/claude-settings.json): `$schema`, and `attribution.commit` and `attribution.pr` set to `Assisted-by: Claude Code` | Unset, Claude Code adds `Co-authored-by: Claude`. A plugin's settings carry only `agent` and `subagentStatusLine`, and cloud sessions read the repo's `.claude/settings.json`, never `~/.claude/settings.json` |
| **Merge settings** | GitHub repo settings, or the organization's infrastructure repo when it manages them | [`templates/github-merge-settings.json`](templates/github-merge-settings.json): squash only, `PR_TITLE` and `PR_BODY`, head branches deleted | Squash makes the PR opener the author on `main` and the description, with its `Assisted-by` trailer, the commit message. GitHub still appends a `Co-authored-by` for a runner's branch commits, which git.md accepts. GitHub's defaults (`COMMIT_OR_PR_TITLE` and `COMMIT_MESSAGES`, merge commits and rebase on) copy every branch trailer onto `main`, and a rebase merge puts the agent there as author |
| **PR template** | `.github/pull_request_template.md` (or another name GitHub reads) | [`templates/pull_request_template.md`](templates/pull_request_template.md): a review guide (`standards/review.md`), with the today and change paragraphs, `## Before and after`, `## Review guide` and a `Review tier:` line | Agents get the layout from the plugin and the `personal-review-guide` skill; people opening a PR on GitHub, and tools the plugin doesn't reach, get it only from the repo |
| **Reviewer instructions** | `.github/copilot-instructions.md` | [`templates/copilot-instructions.md`](templates/copilot-instructions.md): label every comment (`blocking:`, `suggestion:`, `nit:`, `question:`), `blocking:` only with a trigger that happens in real use, security always blocking (review.md "Giving feedback") | Copilot's code review reads the repo's instructions, never the plugin; without them it rates every finding by its own scale and flags scenarios nobody runs |
| **CI on draft PRs** | `.github/workflows/*.yml` | Every workflow a PR runs, runs on a draft: no `if:` that skips drafts (`github.event.pull_request.draft == false`, `!github.event.pull_request.draft`), or, where a skip stays, `ready_for_review` in its `pull_request` `types` (git.md "CI on draft PRs") | `personal-ship-pr` fixes CI while the PR is a draft; a workflow that skips drafts reports nothing then, and without `ready_for_review` it doesn't run on that commit when the PR goes ready either, so a required check waits for the next push |
| **Docs map and link check** | `AGENTS.md` `## Docs`, and `.github/workflows/docs.yml` | `AGENTS.md` carries a `## Docs` section per `standards/documentation.md` "Docs Map in AGENTS.md": the repo's ladder, then a "When you \| Update" trigger table; landing READMEs for the top-level directories a reader would open; [`templates/docs.yml`](templates/docs.yml) runs `lychee --offline` over the repo's Markdown | The docs map is the repo's own ladder: only the agent that reads the repo's docs can draft it, and the plugin carries the rule, not the repo's file names. The plugin can't run CI in a repo, so the link check has to live in one |
- **Leave `attribution.sessionUrl` unset** (default `true`) so branch
  commits keep `Claude-Session:`, as git.md wants; `false` drops the link. In
  a PR description the link goes above the trailer paragraph (git.md, PR
  Body), whatever the harness's placement.
- **`includeCoAuthoredBy` is deprecated** — `attribution` replaces it. Propose
  removing a leftover one.
- **Multi-repo cloud sessions don't apply it** — a session with several
  repositories reads only `enabledPlugins` and `extraKnownMarketplaces` from
  each repo's file (Claude Code settings docs, "Settings in cloud sessions"),
  and the plugins those name don't load in the cloud either. `core.md`'s
  attribution rule still holds there: the harness writes its default
  `Generated with Claude Code` line into a new PR's description, and the
  description edit right after opening removes it (git.md, PR Body).
- **A PR template that exists stays the repo's** — when it has no `## Review
  guide`, propose a hand edit that adds the Before and after, Review guide,
  Validation and Rollback sections after its summary and the per-tier
  `<details>` after those, keeping its own sections and leaving any AI
  assistance or trailer section last. When it has the guide but no
  `## Before and after`, propose adding that section before the guide, and
  a prompt for what's true today if its summary has none; a repo's own
  before/after section (screenshots, renders) is renamed, not doubled. Never replace it wholesale. A repo with a template folder
  (`.github/PULL_REQUEST_TEMPLATE/`) gets the same proposal per file.
- **A repo that uses Claude Code Review** — if it has a `REVIEW.md`, propose
  one line asking the reviewer to check the diff against the PR's stated
  intent and to flag an area whose code doesn't match its review tag, and
  the labels from `templates/copilot-instructions.md`. Don't create a
  `REVIEW.md` for it.
- **Copilot instructions that exist stay the repo's** — when
  `.github/copilot-instructions.md` has no "Code review" section, propose
  adding the template's as a hand edit. Never replace the file: it also
  steers Copilot's chat and coding agent.
- **`.claude/settings.local.json` wins on its machine** — report a local
  `attribution` that differs; don't edit it (it's personal and untracked).

- **An `AGENTS.md` that exists stays the repo's** — when it has no `## Docs`
  heading, propose the section as a hand edit, placed after its other
  sections; never replace the file. A repo with no `AGENTS.md` gets a new one
  holding just that section.

### Adding an item

Keep the baseline to what the plugin can't carry. A new item gets a row in the
table above, a template or target values in `templates/`, its facts in
`scripts/repo-facts.sh` (facts only), an apply step under Step 4, and cases in
`tests/test-repo-baseline.sh`. Re-running the skill then brings existing repos
up to date.

## Workflow

### Step 1 — Gather facts

**Facts in script, judgment in agent.** The script prints what each repo has
today; it doesn't compare anything with the templates. Run it read-only:

```
bash <skill-dir>/scripts/repo-facts.sh [<repo> ...]
```

Per repo (default: the current directory) it prints:

- the root, `origin` (credentials masked), its host, the `owner/name`
  parsed from it, the branch, and the commit count
- for `.claude/settings.json`: whether it exists (and where a symlink
  points), whether git tracks it, whether it differs from `HEAD`, origin's
  default branch and whether the file matches it there (local refs, as of
  the last fetch), whether it parses, any duplicate keys, and its contents
  verbatim
- for `.claude/settings.local.json`: key names and its `attribution` value
  only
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

### Step 2 — Audit (dry-run, always)

Compare each repo's facts with the templates. Report one block per repo, with
a row per baseline item: current value, target, and the change you propose
(add, replace, or none). First confirm GitHub's `full_name` is the
`owner/name` from origin: an ssh alias can point anywhere, and a rename or
transfer redirects. On a mismatch, say so and leave the GitHub item until
the Owner confirms the repo. Call out:

- a `.claude/settings.json` that doesn't parse or has duplicate keys (it needs
  a hand fix first; the merge refuses it)
- an existing `attribution` value that differs from the template,
  `sessionUrl: false`, or a leftover `includeCoAuthoredBy`
- a `.claude/settings.json` git doesn't track, that differs from `HEAD`, or
  that isn't the same on origin's default branch: cloud sessions see it once
  it's on the branch they start from, usually after merge
- a local `attribution` override
- GitHub values that differ, and whether `permissions.admin` allows the change
- whether an organization infrastructure repo manages this repo's settings
  (below, "Managed by an infrastructure repo"); then the merge settings item
  is check-only
- a repo that isn't on GitHub yet: its GitHub item waits
- a PR template that's missing, or lacks `## Review guide`, `Review tier:` or
  `## Before and after`
- Copilot instructions that are missing, or have no "Code review" section
- an `AGENTS.md` that's missing or has no `## Docs` heading, top-level
  directories without a `README.md` (candidates only), and no workflow
  running lychee
- a workflow that skips draft PRs. Read the file where the lines alone
  don't settle it, such as a `types:` line when the workflow has more than
  one trigger. Only the workflows behind the default branch's required
  checks need to run on drafts. Read both places GitHub keeps them,
  read-only: rulesets (`gh api repos/<owner>/<name>/rules/branches/<default>`,
  the `required_status_checks` rules) and classic branch protection (`gh
  api repos/<owner>/<name>/branches/<default>/protection/required_status_checks`).
  A refused or unreadable call means unknown, not none: then treat every
  `pull_request` workflow as required, or ask the Owner. A draft skip on
  another job, such as a preview deploy, can stay, with `ready_for_review`
  in its types

Preview the exact settings.json change with:

```
python3 <skill-dir>/scripts/merge_settings.py <skill-dir>/templates/claude-settings.json <repo>/.claude/settings.json --diff
```

**In plan mode, on dry-run-only requests, or when the Owner hasn't approved apply:
stop here.** Present the report; write nothing.

### Step 3 — Confirm, repo by repo and item by item

Ask each of these as a choice dialog where the harness has one (Claude
Code's `AskUserQuestion`, up to four questions per call, never mixing two
repos in one call):

- **settings.json** — show the diff, then ask `Apply` or `Skip` for the file,
  and separately about each existing value the template would replace
  (`Keep current` or `Take template`); the merge keeps them unless told.
- **PR template** — show the new file or the diff, then `Apply` or `Skip`.
- **Reviewer instructions** — show the new file or the diff, then `Apply`
  or `Skip`.
- **CI on draft PRs** — show the diff per workflow, then `Apply` or `Skip`.
- **Docs map and link check** — show the drafted `## Docs` section (or the
  diff), each proposed landing README, and `docs.yml`, then `Apply` or
  `Skip` for each.
- **GitHub** — a remote, outward-facing change. Ask in this session, naming
  the repo and each value in the question (`Apply` or `Skip`). A yes to the file isn't a yes to GitHub, and a yes
  for one repo isn't a yes for the next. A runner sends nothing, so it
  doesn't ask; Step 4 hands the Owner the command.
- **Fail closed** — no response, a dismissed or declined dialog, or an
  ambiguous reply means skip.

### Step 4 — Apply

**settings.json.** Merge the template in, with one `--take` per replacement
the Owner approved:

```
python3 <skill-dir>/scripts/merge_settings.py <skill-dir>/templates/claude-settings.json <repo>/.claude/settings.json --write [--take attribution.commit ...]
```

It adds missing keys, merges objects key by key, and leaves every other
existing value alone unless `--take <dotted.path>` names it. It never removes a
key, puts `$schema` first, writes 2-space JSON, and refuses a file that isn't
a JSON object or has duplicate keys. A file that already matches, whatever
its formatting, is left as it is, and a symlinked file is written through
the link. Removing a key, such as
`includeCoAuthoredBy`, is a hand edit after a yes. The file is an ordinary
change: commit it per `core.md`.

**PR template.** No template: copy
`<skill-dir>/templates/pull_request_template.md` to
`<repo>/.github/pull_request_template.md`. A template without a review
guide, or without its before and after: the hand edit from the bullet under
the table, shown as a diff first.
Either is an ordinary change: commit it per `core.md`.

**Reviewer instructions.** No file: copy
`<skill-dir>/templates/copilot-instructions.md` to
`<repo>/.github/copilot-instructions.md`. A file without a "Code review"
section: the hand edit from the bullet under the table, shown as a diff
first. Either is an ordinary change: commit it per `core.md`.

**CI on draft PRs.** A hand edit, shown as a diff first: remove the draft
skip, or, where the Owner keeps it, add `ready_for_review` to that
workflow's `pull_request` `types` (writing out the defaults, `opened`,
`synchronize` and `reopened`, when the trigger had no `types`). An
ordinary change: commit it per `core.md`.

**Docs map and link check.** Judgment is the agent's; the script only
listed what exists. Read the repo's actual docs (the root `README.md`, any
`docs/`, `runbooks/` and `specs/`, `CONTRIBUTING.md`) and draft the `## Docs`
section from them, per `standards/documentation.md` "Docs Map in AGENTS.md":
one ladder line naming the rungs that exist, then a "When you | Update" table
whose rows each name a change and the files it touches, taken from what this
repo documents (not copied from the standard's example). Then:

- An existing `AGENTS.md`: propose the section as a hand edit, shown as a
  diff first. No `AGENTS.md`: propose creating one holding just that section.
- Landing READMEs: the facts list candidates (top-level directories with
  `README.md: no`). Propose one only for a directory a reader would open;
  skip a folder with one file, or one only tools read. Draft each per the
  README Ladder: what's in it, a one-line gist of each part, links.
- No workflow runs lychee: copy `<skill-dir>/templates/docs.yml` to
  `<repo>/.github/workflows/docs.yml`. A workflow already runs lychee: leave
  it, and say whether it runs offline. Pin the action as the repo's other
  workflows pin theirs; the template uses the major tag, as this repo's own
  workflows do.
- The first run of the link check may fail on links that were already
  broken. Report them; fixing them is a separate, confirmed change.

Each is an ordinary change: commit it per `core.md`.

**Managed by an infrastructure repo.** When the organization keeps its repos'
settings in Terraform (`../personal-standards/standards/infrastructure.md`
"GitHub Organization"), the repo's entry in that repos map is the merge
settings' home, and a PATCH here is drift the next release reverts, and an
ungated write in that repo's terms. Signs: the Owner says so, the organization
has an infrastructure repo whose repos map lists this repo, or this repo's or
the organization's docs say its settings are managed. When you can't tell, ask
before offering the PATCH. For a managed repo, never send it: report the
difference, and propose the change to the repo's map entry, as a PR in the
infrastructure repo under that repo's own rules (its `AGENTS.md`), or as a card
for a session there.

**GitHub.** For a repo no infrastructure repo manages, on a workstation, with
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

**On a runner, don't send the PATCH.** Claude Code's cloud GitHub proxy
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

If `gh` is missing or the call is refused, don't work around it: give the Owner the
values to set by hand in Settings → General → Pull Requests:

- **Allow merge commits**: off
- **Allow squash merging**: on, with the default message **Pull request title
  and description**
- **Allow rebase merging**: off
- **Automatically delete head branches**: on

### Step 5 — Verify

Re-run `repo-facts.sh` on each changed repo and check every applied item now
matches its template. Report anything that didn't take.

## Called from personal-new-project

A new repo has no `.claude/settings.json`, so the merge writes the template as
is, and it goes into the first commit (on `main`, when the Owner asks). The GitHub
item waits until the repo exists on GitHub: say so, and offer to run it after
the first push. On a runner, hand the Owner the command instead (Step 4).

## Safety invariants (always enforce)

1. **Audit-first** — Step 2 runs before any write; dry-run is the default.
2. **Fail closed** — without an explicit yes, write nothing, locally or on
   GitHub.
3. **Never drop a key** — the merge only adds, or replaces with `--take`;
   anything else is a hand edit after a yes.
4. **Remote changes ask in-session** — GitHub settings change only after the Owner
   confirms in this session, repo by repo.
5. **Only what the plugin can't carry** — the standards reach sessions through
   the plugin; don't copy them into repos.
6. **Standards precedence** — a project or org rule (another merge policy, an
   org-managed `attribution`) wins; note it in the report and skip that item.
7. **Managed settings change at their home** — when an infrastructure repo
   manages a repo's GitHub settings, they change there, never by PATCH here.

## Files in this skill

| File | Purpose |
|------|---------|
| `SKILL.md` | This file — baseline, workflow, and invariants |
| `templates/claude-settings.json` | The baseline keys for a repo's `.claude/settings.json` |
| `templates/github-merge-settings.json` | Target GitHub merge settings; also the PATCH body |
| `templates/pull_request_template.md` | The review-guide PR template for a repo without one |
| `templates/copilot-instructions.md` | Copilot code review instructions: feedback labels and the real-use bar |
| `templates/docs.yml` | The link-check workflow: `lychee --offline` over the repo's Markdown |
| `scripts/repo-facts.sh` | Read-only facts per repo (facts only, no verdicts) |
| `scripts/merge_settings.py` | Mechanical, key-preserving merge of a template into a JSON file |
| `tests/test-repo-baseline.sh` | Fixture tests for both scripts, with a stub `gh`; `make -C agents test` runs it |
