# Git Workflow Standards

Contents:

- [Branch Strategy](#branch-strategy) and [Worktrees](#worktrees): branch and worktree naming
- [Versioning](#versioning): headlines; the full standard is versioning.md
- [AI Agent Behavior](#ai-agent-behavior): task vs shared branches, when to commit and push, runners, AI attribution trailers, the footer on agent comments
- [Commit Messages](#commit-messages): subject format; trailers as the last paragraph
- [Pull Requests](#pull-requests): hot files, PR body (a review guide per review.md; session link above the `Assisted-by:` trailer paragraph; description set with the GitHub MCP tool, since the proxy moves the harness footer below it), CI on draft PRs, squash and API merges, `specs/handoffs/` cleanup
- [.gitignore Essentials](#gitignore-essentials)

## Branch Strategy

We follow **GitHub Flow** — short-lived feature branches merged frequently to `main` via pull requests. For apps with scheduled release trains a stabilization branch is acceptable.

- **`main`** — production-ready, always deployable
- **Feature**: `feature/feature-name` or `feature/TICKET-123-feature-name`
- **Bugfix**: `fix/issue-description` or `fix/TICKET-123-description`
- **Release**: `release/v2` (a major line: `2.*` patches and minors) or `release/v2.4` (a minor line: `2.4.*` patches only). For hotfixes to a released line; ideally not needed. See [versioning.md](versioning.md#hotfix-flow)

These naming conventions apply when a branch is intentionally created (by me or on request) — they are not license for an agent to auto-branch. The one exception is a task branch cut off a shared branch, a detached HEAD, or (on a runner) any branch that isn't a task branch (see [AI Agent Behavior](#ai-agent-behavior)).

## Worktrees

Worktrees live as **siblings** of the main checkout, not nested inside it. The main checkout keeps the bare repo name (e.g. `public/`).

- **Naming**: `<repo>-<branch-slug>`
- **`<branch-slug>`**: the branch name with any leading type prefix stripped (`feature/`, `feat/`, `fix/`, `bugfix/`, `release/`, `hotfix/`, `chore/`). If no recognized prefix, use the branch name verbatim with `/` replaced by `-`.
- One worktree per branch — reuse rather than re-create.

Example: in `public/` on `main`, branch `feat/all-your-base` lives at `../public-all-your-base`.

```bash
# Create
git worktree add ../public-all-your-base -b feat/all-your-base

# Remove when done
git worktree remove ../public-all-your-base
git branch -d feat/all-your-base
```

## Versioning

See **[versioning.md](versioning.md)** for the full standard, including BNF grammars and per-platform surface tables. Headlines:

- **Contracts** (URL paths, RPC/wire formats, file/serialization formats) → integer-major (`v1`, `v2`, `v3`; `vN.x` only for hotfixes).
- **Artifacts** (service binaries, published packages, libraries, distributed apps) → SemVer 2.0 (`MAJOR.MINOR.PATCH`).
- **Source of truth holds the *last released* version**, not the next planned one. The release pipeline is the only thing that bumps it, at tag time, with the bump level (`patch` / `minor` / `major`) chosen then.
- **No pre-release suffixes.** We do not ship `-rc.N`/`-beta.N`/`-alpha.N`; every tag is stable. Dev builds iterate as `<release>+<sha>` (e.g. `2.4.0+abc1234`) until the release pipeline cuts a stable tag. Build metadata (`+`) is correct here because dev builds are *post*-release; the pre-release form `<release>-<sha>` would sort *before* the released version per SemVer §11, which is reversed.
- **Store-bound `versionCode` / `CFBundleVersion`** = `git rev-list --count HEAD` — total commit count reachable from the build's `HEAD`. Content-addressed, monotonic per branch, and uncapped in practice (Play's 2.1B ceiling translates to 2.1B commits). Requires `fetch-depth: 0` in CI. Hotfix uploads to Play override `BUILD_CODE` to clear the current production `versionCode` (see [Android Play caveat](versioning.md#android-play-caveat-for-hotfixes)).

## AI Agent Behavior

These rules beat a harness's built-in git defaults, such as Claude Code's "Commit or push only when the user asks. If on the default branch, branch first."

### Task branches and shared branches

An agent commits and pushes freely on a task branch, and only when asked on a shared branch. A **task branch** is one of three, and nothing else:

- a branch the agent cut this session
- a branch the harness assigned: a Claude Code cloud session's `claude/…`, another cloud agent's own branch, a `claude --worktree` session's `worktree-<name>`
- on a workstation, a branch I named for the work, including in a prompt I paste (a STOP or Kickoff prompt's `On branch <name> (task branch)` line). On a runner with an assigned branch, a named branch is never the task branch (below)

A branch is **shared** if any row below is true, even when it's also on that list. A ruleset that only restricts who may push `claude/**` doesn't make a branch shared.

| Shared if | Check |
|---|---|
| It's `main` or the remote's default branch | `git ls-remote --symref origin HEAD` |
| It's a release line | the name matches `release/*` |
| An open PR targets it | `gh api "repos/{owner}/{repo}/pulls?base={branch}&state=open" --jq length` isn't `0` |
| Someone else's open PR comes from it | an author in `gh api "repos/{owner}/{repo}/pulls?head={owner}:{branch}&state=open" --jq '.[].user.login'` isn't `gh api user --jq .login` |
| Its PR has merged | `gh api "repos/{owner}/{repo}/pulls?head={owner}:{branch}&state=closed" --jq 'any(.[]; .merged_at != null)'` is `true` |

On a workstation, any other branch, such as my own existing feature branch, gets a one-time ask before the agent commits or pushes there; a yes makes it a branch I named. On a runner, any branch that isn't a task branch gets a task branch cut from it, as off a shared branch: a runner can't wait for an answer with its work uncommitted. A detached HEAD is neither: cut a task branch. A pasted `On branch <name>` names a branch; it doesn't move you there. On a workstation with another branch checked out, propose switching to `<name>` and wait, committing nothing until I answer. Use `gh api` (REST): `gh pr view` and `gh pr list` go through GraphQL, which Claude Code's cloud proxy refuses. If the GitHub rows can't be answered, go by the list and the name rows. For multi-repo work, check each repo or working directory on its own, and the git identity in each too.

**On a runner, the assigned branch is the task branch, full stop.** A branch a prompt names, as `On branch X`, "new branch X", "develop on X" or `Base branch X`, is the topic name only: the runner works on its assigned branch, may use the named slug in the PR title or description, and says in its first report that it ignored the named branch and why. Then, by how the prompt names X:

- **"New branch X" or "develop on X"**, with nothing on X yet: nothing to bring over; X is just the slug.
- **`On branch X`, continue the work on X**: `git fetch origin X`, then `git merge --ff-only origin/X`, or `git merge origin/X` when the assigned branch has moved past the point X started from (cherry-pick X's commits instead if a merge would drag in unrelated history). Push, and open the PR from the assigned branch. Open it from X only if X is the assigned branch, as when the parent started this session with `create_session` and `outcome_branch` X. X itself stays as it is.
- **`Base branch X`, land the PR on X** (a stacked PR onto an integration branch): bring X over the same way and open the PR with the assigned branch as head and X as base. Once a PR targets X, X is shared. When X is another open PR's branch, that's a stack: [Stacked PRs](#stacked-prs) says when it's worth it and how it merges.

On a workstation, "new branch X" is a branch to cut, `On branch X` is the branch to work on, and `Base branch X` means cut `fix/<slug>` (or `feature/<slug>`) off X and open the PR against X.

Why: on a Claude Code cloud runner (lolay/nowline, 2026-11-05), pushing a new branch other than the assigned one succeeded, but creating a PR from it through the GitHub MCP tool returned HTTP 500 three times while GitHub's status was green; the same commit pushed to the assigned branch opened as a PR on the first try. The stray branch then couldn't be deleted from the runner (see [Merging](#merging)).

**Writing a prompt for another session** (a suggested-task card, a Kickoff, STOP or REVIEW prompt, a handoff, a codebase-review remediation offer): name no branch to cut. Write "work on your assigned branch (on a workstation, cut `fix/<slug>` off the default branch)". Use `On branch X` only when the next session must continue existing work on X, and `Base branch X` only when its PR should land on X rather than the default branch; the rules above say how a runner reads each.

### Rules

- **Shared branch: commit and push only when asked** — commit only when explicitly asked, during multi-step plans too; push only when asked. Never force-push a shared branch. Never push `main` on your own, not even when a branch push is refused. On a merged branch, cut a new task branch instead of pushing to it
- **Task branch: commit without asking** — commit each finished step. Stage the paths you changed, not `git add -A`: on a workstation the tree may hold someone else's edits, and a file that mixes theirs and yours stays uncommitted until they say. A runner pushes after every commit, except that a subagent's commits are pushed by the parent after its review; a workstation pushes at will. A push rejected as non-fast-forward means the remote moved: rebase onto it (`git pull --rebase`), never force over it, and stop and ask on a conflict. Any other rejection (a ruleset, a permission, GitHub's email privacy check) means stop and report. Rewrite only your own commits, and only with `git push --force-with-lease --force-if-includes`: a bare `--force-with-lease` is defeated by background fetches, which editors run. Opening a PR as a draft and marking it ready need no ask (the `personal-ship-pr` skill); opening one ready for review, merging, pushing a tag, and deleting a remote branch still do, and a project or skill rule that asks before a push wins
- **Subagents commit only when told, and never push** — a subagent commits only when its dispatch prompt says to, never pushes, and never creates or switches branches. The parent reviews and pushes. Claude Code subagents load CLAUDE.md files but not SessionStart hook output, so on a runner a subagent never sees these rules; the dispatch prompt spells out the git instructions
- **Runners** — a session on a cloud runner (Claude Code on the web, or another vendor's cloud agents) or a self-hosted runner. Signs: the harness says the session is remote or assigns a branch to push, or `CLAUDE_CODE_REMOTE=true`. Unpushed work is gone if the VM is reclaimed, so a runner pushes after every commit (a subagent's, once the parent has reviewed it), and the pushed branch is the deliverable. The runner sets its own committer identity; accept it
- **Cut a task branch off a shared branch** — when `main`, another shared branch, or a detached HEAD is checked out (on a runner, any branch that isn't a task branch), the work belongs on a task branch. A runner always works on a task branch: it cuts one before its first change, without asking; an assigned branch already is one. A workstation asks whether to cut one, with the name, at its first pause (end of the first step), before anything is committed; `git switch -c` carries uncommitted edits along, so waiting loses nothing. Without a yes, stay put and commit only when asked (the shared-branch rule). If the harness assigned a branch, that's the branch and nothing is a guess. Otherwise guess: `fix/<slug>` for a bug, else `feature/<slug>` (`feature/m{N}-<slug>` for milestone work), where `<slug>` is the kebab-case topic the handoff would use, two to four words naming the object of the work, not the verb; if `git ls-remote --heads origin <branch>` shows it taken, append the handoff `{word}`. Cut it with no start point, `git switch -c <branch> --no-track`, so uncommitted edits and the checked-out commit come along, off `main`, another shared branch, or a detached HEAD alike. Only off a merged branch, cut from `origin/<default branch>` after a fetch (`git switch -c <branch> origin/<default branch> --no-track`), so its squashed commits don't come back. Its first push is `git push -u origin <branch>`, right away on a runner. A runner says in its first report and in the handoff that the name was a guess. This is the one carve-out from "Do not auto-branch" and "Propose branch changes, then wait"
- **Save before you wait** — before ending any turn that waits for a human (a question, a STOP gate, a blocker, done, running low on context), update the plan's `(done)` markers and `Status:` line and, on a task branch, commit the finished steps; only then ask. A runner, in this order: updates the plan; writes or refreshes the handoff with the pending question verbatim, the branch, and how to resume (not once its PR is marked ready: see "Runner scratch rides the branch"); commits everything in the tree, a half-finished step included, with an honest subject (`m2.s3 wire results view (partial, see handoff)`); pushes; only then asks. The asking turn may be the container's last. Gate semantics don't change; the push makes the stall harmless. A permission prompt waits for a human too, mid-turn: on a runner, before a tool call likely to trip one, commit what's done and push first
- **Runner scratch rides the branch** — `.scratch/` dies with the container, so on a runner ask of each file in it: could the next session rebuild this from the pushed branch plus the original ask? Script output can; judgment can't. The plan, the session handoff, and any draft or research that was asked for can't, so they go to `specs/handoffs/` under their usual names (`plan-{topic}-{word}.md`, `handoff-{topic}-{word}.md`, a draft under its own kebab-case name; create the folder if needed), committed with the step that changed them, as ordinary tracked files: no `git add -f`, no second scratch directory. Orchestrate outputs, spikes, and anything a command regenerates may die; a conclusion the tree lacks goes into the handoff as prose. Remove or promote them in the push before the PR is marked ready (see [Merging](#merging) under Pull Requests); that turn and every later turn on the PR skip the handoff step in "Save before you wait", since the PR's description and threads hold the state, and the report and the PR say what's pending
- **Cut feature branches with `--no-track`** so they don't track `main` and a bare `git push` can't land there: a task branch as above, or `git switch -c feature/<name> origin/main --no-track` for a clean start I asked for; first push with `git push -u origin <branch>`
- **AI attribution** — the person directing the agent is the author of what lands on `main` and answers for it. Disclose the agent with an `Assisted-by: Claude Code` trailer, naming the tool, not the model (another harness names itself); never add `Co-authored-by` or `Signed-off-by` for an agent. Branch commits may carry a runner's identity. The squash makes the PR opener the author on `main`, but GitHub also appends a `Co-authored-by:` line for each other branch commit author, as its own paragraph after the description, so a runner's identity (`Claude <noreply@anthropic.com>`) lands on `main` that way, and git then reads that line, not `Assisted-by:`, as the trailer. Accept it: GitHub adds it, not the agent, and a merge queue gives no chance to edit it. Find assisted commits on `main` with `git log --grep='^Assisted-by:'`, not parsed trailers. A repo that wants the line gone sets `GIT_AUTHOR_NAME` and `GIT_AUTHOR_EMAIL` in the runner's environment, so I author the branch commits and the runner only commits them. Keep `Claude-Session:` and other provenance trailers on branch commits. The squash message on `main` is the PR's title and description instead, where a session link is plain text above the trailer paragraph (see [PR Body](#pr-body)), so `Assisted-by:` stays the last trailer. Claude Code's `attribution` setting is what makes the harness emit `Assisted-by` (`attribution.commit`, `attribution.pr`), and cloud sessions read it only from the repo's `.claude/settings.json`; the `personal-repo-baseline` skill sets that file and the GitHub squash settings
- **Attribution on GitHub posts** — a comment, review body, inline review comment, review reply, or issue body an agent writes goes out under my account, so it ends with this footer as its last lines, whatever posts it (the GitHub MCP tools, `gh`, or a skill such as `/code-review --comment`): a `---` line, then `_Generated by [Claude Code](https://claude.ai/code)_` (another harness names itself and links its own site, such as `_Generated by [Cursor](https://cursor.com)_`). Not `Assisted-by:`: that's a git trailer, read only where git reads it, and in a comment it parses as nothing and understates a comment the agent wrote outright. Claude Code's cloud harness asks for this same footer and strips a duplicate, so a cloud post ends with one. Commits and PR descriptions keep the trailer paragraph instead, since they reach `main` (see [PR Body](#pr-body)). Editing its own comment, the agent keeps one footer; it never adds one to a comment I wrote. Posts to other trackers under my account (Linear, Jira) end with the same footer. The footer is disclosure, not identity: the post still shows as mine, and posting as a bot takes a GitHub App or a machine user
- **Do not auto-branch** — never create or switch branches on your own. Default to the branch already checked out. Multi-agent work on one repo especially must not silently move branches. The one exception is a task branch cut off a shared branch, a detached HEAD, or (on a runner) any branch that isn't a task branch (above): a runner cuts it, a workstation asks first. A branch or worktree the harness started the session in is the branch already checked out.
- **Worktrees only when asked** — create a worktree only on explicit request (see [Worktrees](#worktrees) for layout/naming). Do not spin one up proactively. A session the harness started in a worktree (`claude --worktree`, a Cursor or Codex worktree agent) was asked for.
- **Propose branch changes, then wait** — if you believe a new branch, branch switch, or worktree is warranted, propose it and wait for explicit confirmation before acting. Silence, a dismissed/skipped prompt, or an ambiguous reply is not confirmation (fail closed). The only branch you may cut without asking is a runner's task branch, cut off a shared branch, a detached HEAD, or any branch that isn't a task branch (above).

## Commit Messages

```
[optional ticket] <imperative description>

[optional body]

[optional footer]
```

### Rules

1. **Subject**: imperative mood ("add" not "added"), no capital after ticket, no period, max 72 chars
2. **Ticket**: bare at start — `PROJ-123 add feature`; omit when there isn't one
3. **Body**: separate with blank line, wrap at 72 chars, explain *what* and *why*
4. **Footer**: `Fixes #123`, `BREAKING CHANGE: description`, then trailers as one final paragraph (git reads trailers only from the last one): `Co-authored-by: Name <email>` for people, `Assisted-by: Claude Code` for agents

```bash
# Good
add login endpoint
PROJ-123 add login endpoint
fix null values in user response

# Bad
update stuff        # too vague
Fixed bug          # wrong tense
```

### Atomic Commits

Each commit = one logical change. Makes reverting and reviewing straightforward.

## Pull Requests

### Creating

- Rebase on latest `main` before opening. Once the PR is open, bring `main` in with a merge, not a rebase, and only when GitHub reports a conflict (or the repo requires the branch to be up to date): a rebase orphans review threads and the reviewed commit, and a branch GitHub can merge cleanly needs nothing
- **Open the draft when it's ready.** When the work on a task branch is done and its checks pass locally, the agent opens the draft PR without asking and runs the `personal-ship-pr` loop; this beats a harness default that waits for the user to ask for a PR. A PR the Owner said to hold, or one the agent isn't confident is done, waits, and the report says why
- One feature or fix per PR; keep PRs < 400 lines changed
- **Related work rides along.** A follow-on related to the PR's problem (a bug found on the way, a cleanup in code it touches, a fix next to a review finding) goes in this PR rather than a new one: a second PR costs the Owner more than a slightly bigger first one. There's no size rule; it's a judgment, and it's split out when any of these holds: it's unrelated to the PR's problem; it would raise the PR's tier or add a risk tag; it needs a decision from the Owner the PR doesn't; it would push the PR past about 400 changed lines or 30 minutes of review; or it could hold up the merge (a migration, another team's code, an unanswered question). A folded-in change is its own area in the review guide, marked `(tagalong: <why>)`. Split-out work becomes a card, listed in the final report as follow-on work with the criterion that split it; a queued card doesn't keep the session from being done
- PR titles follow commit message format: `PROJ-123 add user authentication`

### Hot files

Don't make every PR edit one shared file. A file most PRs touch (`CHANGELOG.md`, a hand-kept index or registry, a shared list of routes or flags) turns every merge into a conflict for the PRs behind it, whether approvals land back to back or through a merge queue, which ejects the conflicting PR. Give each change its own file and let a script or the release step build the aggregate: changelog fragments in `.changelog/` ([documentation.md](documentation.md#changelog)), one file per migration or registry entry. Generated files (lockfiles, golden hashes, snapshots) still conflict; regenerate them with the repo's tooling, never merge them by hand.

Merge queues need GitHub Enterprise Cloud for private org repos, and a small repo doesn't need one. Nothing here depends on a queue. A required check's workflow should still list `merge_group:` among its triggers (inert until a queue is enabled), so turning one on later can't stall on a check that never reports.

### Stacked PRs

A stacked PR is cut from another open PR's branch and targets it, so it can be built and reviewed before the one below merges. Each PR in the stack shows only its own diff. A stack is for real dependencies, not a default: every extra layer adds a restack per merge, holds the PRs above it hostage to a slow review below, and can run without CI.

**Stack only when all four hold:**

1. **The code depends on it.** The change won't build, pass, or make sense without the lower PR's code, and you found that out by building it, not by guessing. An order you'd prefer, a shared topic, or a dependency on a decision or an answer (rather than code) isn't one: cut those from the default branch.
2. **The lower PR's shape is settled.** It's out of draft (its draft round of review and CI fixes is done), and its tier is `[skim]` or `[check]`, or it's `[study]` and a person (not a bot) approved its current head: an approval from before a later push doesn't count. A `[study]` PR still under review (a contract, a schema, a design call) can be reworked, and every layer above it reworks too: wait for it.
3. **Waiting costs something.** The lower PR won't merge soon (it's waiting on the Owner's review, not seconds from merge-ready). If it's already merge-ready, wait for the merge and cut from the default branch.
4. **It fits.** One chain: a change that needs two open PRs that aren't stacked on each other holds until one merges. Same repo (cross-repo and cross-fork can't stack), at most about four layers (past that, wait for the bottom to merge), and nothing in the repo's own rules restricts PRs to the default branch (the repo wins, as core.md "Standards Precedence" says).

Inside one `personal-merge-train`, only rules 1 and 4 apply between its own cars (that skill says why). Two cases are where the four usually hold, though each still checks them: a change past the ~400-line limit split by layer (schema, then backend, then UI), each layer one reviewable PR, and the next card or milestone in a set whose prerequisite PR is open (core.md "Queue sessions"). `personal-merge-train` follows this rule too: its cars start from the default branch and stack only where one needs another's code, and its digest groups each stack under its name.

**Building one:**

- **Start from the default branch, and decide at PR time.** Whether a change needs another PR's code usually shows up only once it's written, so cut it from the default branch as usual. Before opening the PR, check it against the default branch alone (the repo's gate). If it passes, open it against the default branch: no stack. If it needs the other PR's code, move your commits onto that branch while nothing is reviewed yet (`git fetch origin <lower>`, then `git rebase --onto origin/<lower> origin/<default>`; this is the one rebase before opening that the rules allow), rerun the gate, and open the PR with `<lower>` as base. The lower branch is now shared.
- When you know from the start that you'll build on it (you call a helper it adds, or a queued card says `after <n>` and needs its code), cut from it instead: `git switch -c <branch> origin/<lower> --no-track` (on a runner, merge `origin/<lower>` into the assigned branch as [Task branches and shared branches](#task-branches-and-shared-branches) says).
- If the need turns up after the PR is open, don't rebase it: merge `origin/<lower>` in and change the PR's base to `<lower>`. The diff can show default-branch commits the lower branch lacks until the lower PR merges and this one restacks; say so in the description.
- The description says `Stacked on <owner>/<repo>#<n>; merge after it.` above the trailer paragraph, and its review guide covers only its own diff.
- Check that CI runs on a PR whose base isn't the default branch: `on: pull_request` with a `branches: [main]` filter skips it. Where CI doesn't run, the local gate stands in until the PR retargets, and the report says so. Changing the workflow is the Owner's call.
- A fix pushed to a lower PR doesn't cascade up. Merge the lower branch into an upper one (a merge, never a rebase) only when the upper needs the fix to build or pass; otherwise the restack at merge time absorbs it.

**Merging:** bottom first, the PR nearest the default branch, then up. In a plain chain, the merge button on an upper PR merges it into the branch below, not `main`: never merge a PR whose base isn't the default branch. After the bottom PR squash-merges, the next one retargets to the default branch (automatic when merged branches are deleted; otherwise `update_pull_request`, or `gh api -X PATCH "repos/{owner}/{repo}/pulls/{n}" -f base=<default>`), then gets the default branch merged in. The squash rewrote the commits it was built on, so a plain merge can conflict with its own history: `personal-merge-train`'s `restack.py` writes the merge a rebase onto the squash would have produced, as a merge commit, so review threads survive. In the upper PR's checkout, with `<k>` the lower PR that merged:

```bash
git fetch origin <default> "pull/<k>/head"
python3 -I "${CLAUDE_PLUGIN_ROOT}/skills/personal-merge-train/scripts/restack.py" \
  --squash <k's merge_commit_sha> --base-head <k's head.sha> --message "<subject + trailers>"
```

Both shas come from `gh api "repos/{owner}/{repo}/pulls/<k>" --jq '.merge_commit_sha, .head.sha'`. Exit 0: push. Exit 3: what's left are real conflicts with other PRs on the default branch; resolve them, tier the resolution (`personal-ship-pr` "Tier the resolution"), run `restack.py --finish`, push. Exit 2: read `result=` and fix the precondition. Expect that conflict right after every bottom merge: it isn't a real one, and merging the default branch in by hand is what produces it.

**Who restacks:** the session that opened the upper PR. Its `personal-ship-pr` loop parks on its own PR and also watches the PR below, since a retained base branch can leave the upper PR looking clean: when the lower PR merges, it retargets its own PR if GitHub didn't, then restacks with the commands above (that skill's "Keeping up with the base"). A `personal-merge-train` run restacks its own cars. If no session is left, the Owner says "fix the conflict on <owner>/<repo>#<n>" in any session.

GitHub's native stacks (in preview; the "Create stack" button on a stackable PR, or the `gh stack` extension) are optional: a plain base-branch chain follows the same rules. Once the Owner turns a chain into one, GitHub merges any PR together with everything below it, and after each merge it rebases the PRs above server-side ("Rebase stack"), keeping approvals when a diff didn't change. Use that rebase instead of `restack.py`, and fetch before pushing to any branch in the stack. Native stacks need every branch in one repo. Auto-merge on a stacked PR covers it and every PR below it, and merge queues take a stack in order. See GitHub's [About stacked PRs](https://docs.github.com/en/pull-requests/get-started/about-stacked-prs) and [Merging stacked pull requests](https://docs.github.com/en/pull-requests/how-tos/merge-and-close-pull-requests/merging-stacked-pull-requests).

### PR Body

The description is a review guide: what a reviewer needs to understand the change in about 2 minutes on a phone, with the rest collapsed by review tier. It's written for a reader who has seen neither the session nor the plan: what's true today, what changes, and on a `[study]` or `[check]` PR the before and after. [review.md](review.md) "Description layout" has the full example and the rules for tiers, the before and after, evidence and diagrams; the skeleton is:

```markdown
Today <what's true now, and what goes wrong or is missing>.

This <what changes>. Closes #123.

## Before and after

| <what> | Before | After |
| --- | --- | --- |
| <actor, field or case> | <from the base commit> | <from head> |

## Review guide

Review tier: [check], because <reason>.
Blast radius: <who or what breaks if it's wrong; how reversible>.
Review time: ~N min

1. [check] `path/one`: <what to confirm there>
2. [skim] `path/two`

## Validation

- `make test`: pass
- `make e2e`: not run, <reason>

## Rollback

<how to undo it>

<details>
<summary>[check] Control flow and error handling</summary>

<further before/after, for this tier's areas>

</details>

Assisted-by: Claude Code
```

The title and description become the squash commit on `main`, so end the description with the trailers as one final paragraph: `Assisted-by: Claude Code` when an agent helped, and `Co-authored-by: Name <email>` for each human pair. A session link (Claude Code adds one in cloud sessions) goes above that paragraph, never after it: git reads trailers only from the last paragraph, so a link there would hide `Assisted-by:`. This beats the harness's own placement. Co-author lines in branch commit messages don't survive the squash.

Claude Code's cloud harness ends what it posts to GitHub with a `---` rule and a `_Generated by [Claude Code](…)_` footer. Through its session proxy, creating a PR (with `gh`, `gh api`, or the GitHub MCP tool `create_pull_request`) and editing its description with `gh` or `gh api` both append that footer below everything, moving one already in the body down there too. That hides `Assisted-by:` the same way. The GitHub MCP tool `update_pull_request` stores the description as sent, minus that footer, which it drops. A session with several repositories ignores each repo's `attribution` setting, so the harness also puts its default `🤖 Generated with [Claude Code](…)` line in the body. So right after opening the PR, in the same turn and without asking, set the description with the GitHub MCP tool, never `gh api -X PATCH` or `gh pr edit`, leaving out that line if the harness added it, then read it back and check that `Assisted-by:` is the last line (the `personal-review-guide` skill's `pr` mode already edits it then, to repoint the diff links). If the MCP tools aren't available or the read-back still ends with the footer, say so once in the report, so I can fix it in GitHub's UI or the squash dialog. If the PR has merged or entered a merge queue first, leave it, as with GitHub's `Co-authored-by` line, and don't raise it: never ask me to turn auto-merge off or hold a merge over trailer order.

### CI on draft PRs

CI runs on draft PRs. The fixes go in while the PR is a draft ([review.md](review.md#agent-reviews-on-a-pr)), so a workflow a PR needs doesn't skip drafts. `pull_request:` with its default types (`opened`, `synchronize`, `reopened`) already does; marking the PR ready isn't one of them, so CI doesn't run again on the same commit, and the checks from the draft stand. A workflow that must skip drafts (a costly preview deploy) adds `ready_for_review` to its `types`, or it never runs on that commit. The `personal-repo-baseline` skill checks this.

### Merging

- Before marking the PR ready, remove the files a runner or a `personal-plan-orchestrate` run kept in `specs/handoffs/` (`plan-*.md` and its `plan-*-review.md`, the session `handoff-{topic}-{word}.md`, a `{topic}-{word}-review.md` and its `{topic}-{word}-review/` folder of before/after images, drafts), and on any machine a `personal-review-walk` file (`walk-*.md`) and any `{topic}-{word}-review/` image folder, in one commit, promoting anything durable to `specs/` or a milestone handoff first. A runner's review draft should already be gone, removed in the push that opened the PR ([review.md](review.md) "The draft"); if it isn't, it goes now with the rest. Milestone handoffs (`handoff-m{N}-…`) stay. Doing it before ready means Copilot reviews the change that merges, and no cleanup push makes its review stale. A forgotten removal lands plain markdown on `main`; one `git rm` fixes it
- **Wait for requested reviews.** Don't call a PR ready to merge while a review the repo requested (Copilot's, Claude Code Review's) is pending or its comments untriaged ([review.md](review.md#agent-reviews-on-a-pr)). A review requested only by a push whose change since the last review is a base merge, or a conflict resolution with no lines of its own beyond combining both sides (`personal-ship-pr` "Tier the resolution": `[skip]` or `[check]`), doesn't hold it: the head counts as reviewed, and findings it posts before the merge are triaged as one more round. A fast-lane change ([review.md](review.md#fast-lane): a small `[skim]` or `[skip]` prose change after CI has gone green on the PR) waits for nothing: the agent cancels what its push started and I merge or bypass
- **Squash and merge only**, with the PR title and description as the commit message: one commit on `main`, authored by the PR opener. Merge commits and rebase merges stay off; a rebase merge would put the agent on `main` as author. The `personal-repo-baseline` skill sets this per repo
- When merging with the button, check the description ends with the trailer paragraph; the agent `Co-authored-by` line GitHub adds below it (one per branch commit author who isn't the PR opener) may stay (see AI attribution under [AI Agent Behavior](#ai-agent-behavior))
- When asked to merge through the API (`merge_pull_request`, `gh pr merge`), pass the squash title and message explicitly instead of trusting GitHub's default: `commit_title` and `commit_message` (`--subject` and `--body` for `gh pr merge`), set to the PR title plus ` (#<number>)`, as the button writes it, and the PR description, with no agent co-author line. `gh pr merge` goes through GraphQL, so on Claude Code's cloud proxy use REST: `gh api -X PUT "repos/{owner}/{repo}/pulls/{number}/merge" -f merge_method=squash -f commit_title=… -f commit_message=…`
- Delete feature branches after merging. A runner asked to delete a remote branch tries the REST call first, `gh api -X DELETE "repos/{owner}/{repo}/git/refs/heads/{branch}"`, then `git push origin --delete`. On a Claude Code cloud runner both were refused (2026-11-05): the REST call got 403 "Write access to this GitHub API path is not permitted through this proxy", and the push got "remote end hung up". If both are refused, it hands me that same `gh api` command with the owner, repo, and branch filled in, not a git one. It names the repo, so it runs from any directory without a clone or the right remote, and it can't push anything else by mistake

## .gitignore Essentials

```bash
.env
*.log
.DS_Store
__pycache__/
.venv/
dist/
build/
.idea/
.vscode/
.scratch/
.triage/
*.key
*.pem
```

`.triage/` holds triage's `--command-log` output. Ignore the directory by
that exact name, never `.triage*`: `.triage.yaml` and `.triage.yml` are
config files triage reads, and they stay tracked.
