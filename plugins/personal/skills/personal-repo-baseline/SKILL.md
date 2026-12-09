---
name: personal-repo-baseline
description: >-
  Audits and applies the per-repo agent baseline the plugin can't carry:
  .claude/settings.json, squash-merge settings, the review-guide PR
  template, Copilot instructions, CI on drafts, and the AGENTS.md docs
  map. Use for "repo baseline", "set up this repo for agents", "squash
  merge settings", "CI doesn't run on drafts", "add a docs map".
---

# Repo Baseline Skill

Standards reach every session through the `personal` plugin. A few settings
can't: they live in the repo or on GitHub, so each repo needs them once, and
again whenever the baseline grows. This skill audits them and applies what's
missing, and it's safe to re-run.

Load `../personal-standards/standards/git.md` "Merging" (that section
only) for the rules these settings serve. Why each item is per repo, the
scripts' output, and the GitHub branches are in [reference.md](reference.md).

## The baseline

| Item | Lives in | Target |
|------|----------|--------|
| **Claude settings** | `.claude/settings.json` | [`templates/claude-settings.json`](templates/claude-settings.json): `$schema` |
| **Merge settings** | GitHub repo settings, or the organization's infrastructure repo when it manages them | [`templates/github-merge-settings.json`](templates/github-merge-settings.json): squash only, `PR_TITLE` and `PR_BODY`, head branches deleted |
| **PR template** | `.github/pull_request_template.md` (or another name GitHub reads) | [`templates/pull_request_template.md`](templates/pull_request_template.md): a review guide (`standards/review.md`), with the today and change paragraphs, `## Before and after`, `## Review guide` and a `Review tier:` line |
| **Reviewer instructions** | `.github/copilot-instructions.md` | [`templates/copilot-instructions.md`](templates/copilot-instructions.md): label every comment (`blocking:`, `suggestion:`, `nit:`, `question:`), `blocking:` only with a trigger that happens in real use, product security findings blocking, code-access and build hardening declined naming its trigger (solo.md "Security in reviews and plans", review-agent.md "Giving feedback") |
| **CI on draft PRs** | `.github/workflows/*.yml` | Every workflow a PR runs, runs on a draft: no `if:` that skips drafts (`github.event.pull_request.draft == false`, `!github.event.pull_request.draft`), or, where a skip stays, `ready_for_review` in its `pull_request` `types` (git.md "CI on draft PRs") |
| **Docs map and link check** | `AGENTS.md` `## Docs`, and `.github/workflows/docs.yml` | `AGENTS.md` carries a `## Docs` section per `standards/documentation.md` "Docs Map in AGENTS.md": the repo's ladder, then a "When you \| Update" trigger table; landing READMEs for the top-level directories a reader would open; [`templates/docs.yml`](templates/docs.yml) runs `lychee --offline` over the repo's Markdown |
| **Merge deploys line** | `AGENTS.md`, one line `Merge deploys: <value>` outside any code fence | The Owner's answer, never a guess: `nothing` (merging deploys nothing), `dev` (merging deploys to a dev environment) or `prod` (merging deploys to prod; the merge gate refuses every root merge). No line means every merge waits for the Owner, and root merges stay off for the repo (`personal-plan-orchestrate`, scripts.md "The deploy declaration") |
- **A PR template that exists stays the repo's** — when it has no `## Review
  guide`, propose a hand edit that adds the Before and after, Review guide,
  Validation and Rollback sections after its summary and the per-tier
  `<details>` after those, keeping its own sections. When it has the guide but no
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
- **`.claude/settings.local.json` wins on its machine** — don't edit it (it's
  personal and untracked).

- **An `AGENTS.md` that exists stays the repo's** — when it has no `## Docs`
  heading, propose the section as a hand edit, placed after its other
  sections; never replace the file. A repo with no `AGENTS.md` gets a new one
  holding just that section.
- **An existing `Merge deploys:` line stays**: one valid line is correct
  as it is, whatever its value. A line with a value other than `nothing`,
  `dev` or `prod`, or two lines that disagree, is reported with the
  line numbers, never rewritten on its own: the fix is a hand edit after a yes.
  Never guess the value from the repo's workflows or deploy scripts.

## Workflow

### Step 1 — Gather facts

**Facts in script, judgment in agent.** The script prints what each repo has
today; it doesn't compare anything with the templates. Run it read-only:

```
bash <skill-dir>/scripts/repo-facts.sh [<repo> ...]
```

It prints each item's current state (file contents verbatim, GitHub values
by REST). "not read" = not a GitHub host; `null` = the token
can't administer the repo (see `permissions`). reference.md "What
repo-facts.sh prints" lists every fact.

### Step 2 — Audit (dry-run, always)

Compare each repo's facts with the templates. Report one block per repo, with
a row per baseline item: current value, target, and the change you propose
(add, replace, or none). First confirm GitHub's `full_name` is the
`owner/name` from origin: an ssh alias can point anywhere, and a rename or
transfer redirects. On a mismatch, say so and leave the GitHub item until
the Owner confirms the repo. Call out:

- a `.claude/settings.json` that doesn't parse or has duplicate keys (it needs
  a hand fix first; the merge refuses it)
- a `.claude/settings.json` git doesn't track, that differs from `HEAD`, or
  that isn't the same on origin's default branch: cloud sessions see it once
  it's on the branch they start from, usually after merge
- GitHub values that differ, and whether `permissions.admin` allows the change
- whether an organization infrastructure repo manages this repo's settings
  (reference.md "Managed by an infrastructure repo"; read it when the GitHub
  item differs); then the merge settings item is check-only
- a repo that isn't on GitHub yet: its GitHub item waits
- a PR template that's missing, or lacks `## Review guide`, `Review tier:` or
  `## Before and after`
- Copilot instructions that are missing, or have no "Code review" section
- an `AGENTS.md` that's missing or has no `## Docs` heading, top-level
  directories without a `README.md` (candidates only), and no workflow
  running lychee
- the `Merge deploys:` line: read `AGENTS.md` itself (the facts only say
  whether it exists) and list each line that starts `Merge deploys:`
  after at most three spaces (as the merge gate counts it), skipping fenced
  code and lines indented four spaces or a tab, with its value. Report one of: none
  (root merges stay off), one valid line (correct, leave it), a line with
  an invalid value, or two or more lines that disagree. When `AGENTS.md`
  isn't on the default branch yet, say the line only counts once it is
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

Ask each of these as a choice dialog (core.md "Ask in chat, one decision per turn"), never mixing two repos in one call:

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
- **Merge deploys line**: only for a repo with no line: ask what merging
  to its default branch deploys, as a choice dialog with four options and
  no `(Recommended)` mark on any, and none as the default:
  `nothing` (merging deploys nothing), `dev` (merging deploys to a dev
  environment), `prod` (merging deploys to prod; the gate refuses every
  root merge, so this is the "never" value) and `Not now` (write no line).
  Put each option's meaning in its description. This is the Owner's call
  about their deploys: don't infer it from workflows, don't pick for them,
  and don't ask it as plain text. A missing, dismissed or auto-resolved
  dialog, an answer that isn't exactly one of the three values (text under
  Other included, unless it is exactly one of them), or `Not now` writes no
  line, and the report says root merges stay off for that repo until the
  Owner declares one. An invalid or doubled existing line gets no value question:
  report it, and offer the hand edit per the bullet under the table.
- **GitHub** — a remote, outward-facing change. Ask in this session, naming
  the repo and each value in the question (`Apply` or `Skip`). A yes to the file isn't a yes to GitHub, and a yes
  for one repo isn't a yes for the next. A runner sends nothing, so it
  doesn't ask; Step 4 hands the Owner the command.
- **Fail closed** — anything but an explicit yes is skip: no response, an
  ambiguous reply, or a dialog core.md counts as no answer.

### Step 4 — Apply

Every file change below is an ordinary change: commit it per `core.md`.

**settings.json.** Merge the template in, with one `--take` per replacement
the Owner approved:

```
python3 <skill-dir>/scripts/merge_settings.py <skill-dir>/templates/claude-settings.json <repo>/.claude/settings.json --write [--take <key> ...]
```

It only adds keys or replaces what `--take` names (reference.md "What
merge_settings.py does"). Removing a key is a hand edit after a yes.

**PR template.** No template: copy
`<skill-dir>/templates/pull_request_template.md` to
`<repo>/.github/pull_request_template.md`. A template without a review
guide, or without its before and after: the hand edit from the bullet under
the table, shown as a diff first.

**Reviewer instructions.** No file: copy
`<skill-dir>/templates/copilot-instructions.md` to
`<repo>/.github/copilot-instructions.md`. A file without a "Code review"
section: the hand edit from the bullet under the table, shown as a diff
first.

**CI on draft PRs.** A hand edit, shown as a diff first: remove the draft
skip, or, where the Owner keeps it, add `ready_for_review` to that
workflow's `pull_request` `types` (writing out the defaults, `opened`,
`synchronize` and `reopened`, when the trigger had no `types`).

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

**Merge deploys line.** Only after a value from the dialog. Add exactly
`Merge deploys: <value>` on its own line, flush left and outside any code
fence, once, to the repo's `AGENTS.md`: an existing file gets it as a hand
edit shown as a diff first, after its other sections; no `AGENTS.md` gets a
new one holding the line (the `## Docs` section joins it from the docs map
item). With no value, write nothing.
`AGENTS.md` is on the merge gate's risk floor, so in an existing repo the
line reaches the default branch in a PR the Owner merges; say so. A brand-new
repo has no PR yet: the line goes in its first commit on `main`, when the Owner
asks (core.md), and the gate counts it from there.

**GitHub.** Read reference.md "Managed by an infrastructure repo", "GitHub"
and "On a runner, don't send the PATCH" before sending anything. Send the
PATCH only for a repo no infrastructure repo manages, on a workstation, with
the Owner's yes for this repo. A managed repo gets a proposal at its home,
never a PATCH. On a runner (`CLAUDE_CODE_REMOTE=true`, or after a 403 from
the proxy) never attempt or retry it, with or without a yes: hand the Owner
the command. If `gh` is missing or the call is refused, don't work around
it: give the Owner the values for Settings (reference.md "Settings by
hand").

### Step 5 — Verify

Re-run `repo-facts.sh` on each changed repo and check every applied item now
matches its template. Report anything that didn't take. For the merge
deploys line, grep `AGENTS.md` for `^ \{0,3\}Merge deploys:` and confirm there is
exactly one, with the value the Owner chose, outside any code fence; or, after
`Not now` or no answer, that there is none, and report "root merges stay off
for this repo".

## Called from personal-new-project

A new repo has no `.claude/settings.json`, so the merge writes the template as
is, and it goes into the first commit (on `main`, when the Owner asks). Its
`AGENTS.md` ends up with the Owner's `Merge deploys:` line from Step 3's dialog,
or with no line after a declined or missing answer; `personal-new-project`
doesn't ask or write it separately. The GitHub item waits until the repo exists on GitHub: say so, and offer to run it after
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
   org-managed setting) wins; note it in the report and skip that item.
7. **Managed settings change at their home** — when an infrastructure repo
   manages a repo's GitHub settings, they change there, never by PATCH here.
