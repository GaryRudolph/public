# Briefs

The prompts a root (or a driver) hands to a worker or a child. A worker may
see none of the standards (a Claude Code subagent gets no session-start
output), so a brief spells its limits out. Fill the angle brackets, keep or
drop each square-bracketed part, and point at files instead of pasting them.

Contents: [Worker brief](#worker-brief) · [Driver prompt](#driver-prompt) ·
[Other children](#other-children) · [Titles](#titles) ·
[Messages to a child](#messages-to-a-child)

## Worker brief

For a subagent in its own worktree. The model and effort are the step's
tier's, set on the call (the adapter).

```text
You are a worker in the run of specs/<topic>.md in <owner>/<repo> (personal-plan-orchestrate). You do one unit, return a short summary and end.

Unit: <step ids and titles>, tier <tag>.
Start: you are in your own git worktree on your own branch. Run `git merge --ff-only <base ref>` first; if it fails, stop and say so. Then `git log --stat origin/<the PR's base branch>..HEAD` shows what earlier units built. A step that already has a commit whose subject starts with its id is done: check it and skip it.
Spec: `git fetch origin <run branch>`, then `git show origin/<run branch>:specs/<topic>.md`. Read <sections>, your steps, the Shape section, the Decision log and the Deviations. The spec is not on your branch and you never edit it.
Files in scope: <paths>. Extend a file an earlier step created before adding a new one. Anything outside the scope: stop and say why.
Acceptance: <your steps' checks as the plan words them; the unit that finishes the PR also gets its `## Done when` line, to run as written. A plan with neither: what the root derives from the step titles>.
Repo rules: <the AGENTS.md lines that apply: the check command, the docs map, generated files>. Standards to read: <file and heading, one per line>.
Project rules: <the project instructions' Briefs lines, verbatim; drop outside a project>.
Limits: commit each finished step as its own commit, `<step id> <imperative subject>`, staging only your paths. Never push. Never switch or cut a branch, and touch no checkout but this one. Never open, comment on or merge a PR, and never deploy, release, tag or publish; where the spec names a dry-run form, run exactly that. Start no session, card, scheduled task or subagent (`Agent` and `Task` are disallowed for a worker): do the unit yourself. If the spec reads two ways with different results, or a step needs something you may not do, stop and return the one question.
Head: [none: boot no simulator, emulator, headed browser or desktop app, and bind no fixed port] [or: you hold the <simulator/emulator/display> and nobody else uses it; shut down what you booted and free your ports before you return].
Verify: run <the repo's checks> and fix what your change broke until they pass. A failure you didn't cause: report it, don't fix it, and don't loosen a test, a timeout or a golden. Checks only: run no review skill.
Return, in under a page: done or not done; what changed; each step's commit; the result of the checks; each call you made that the spec didn't, with how to undo it; each file you created that the Shape section lacks, with why; workarounds the environment needed, on lines that start `env:`; follow-ups you recommend, which the root decides; every limit above you broke or tried to break.
```

In a project, a driver or other-child prompt that runs outside the project
carries the `Project rules:` line too.

A unit run again after a failure adds one line: the earlier attempt and how
it ended, quoted.

## Driver prompt

For the child session that carries one PR. Title: [Titles](#titles)'
`<emoji> <handle>/pr<n>: <PR title> [exec]`, or `[exec] Drive
<owner>/<repo> PR <n>: <PR title>` in a run with no handle. The header and preflight are
[session-handover.md](../personal-standards/standards/session-handover.md#header-preflight-and-model)'s;
the model and effort are its table's `[exec]` row. The `Queue:` line orders
nothing here (the root does that): it is the PR's identity, so a preflight
or a replacement driver finds work already done. In a project, use the lines
in [`adapters/claude-project.md`](adapters/claude-project.md) "A driver
thread".

For a delegated step ([`file.md`](file.md) "Steps") the `Queue:` line is
`<spec topic> m1` in place of `<topic> <n>`, and the prompt adds the step's
`Spec:` line and `Take your steps from that file and mark them done in your PR.`

```text
Repos: <owner>/<repo> (primary)
Model: <model id> (/model <alias>), effort <level> (/effort <level>)
Branch: work on your assigned branch, <PR branch>[. Base branch <lower PR's branch>: open your PR against it]
Queue: <topic> <n>. Put "Queue: <topic> <n>" in your PR description.
Preflight: before anything else, check that `git remote get-url origin` is the primary repo and that you run the model above (on a runner, get_session with no id; elsewhere, your system prompt). If either is wrong, do no work and recover as session-handover.md "Header, preflight and model" says. Say in your first line the effort this wants, in case you aren't at it. Then look for a PR from your branch or one whose description has your Queue line: an open one is yours to adopt (subscribe, read its state, go on from there); a merged one means report `merged` and end.
Done when: PR <n> has merged, or you have reported `blocked` and the root has answered.

You are the driver of PR <n> in the run of specs/<topic>.md (personal-plan-orchestrate). The root is session <root id> and the live spec is on <run branch>. You build this PR's steps, yourself or through subagents, take the PR to merge-ready and hold it until it merges. Nobody else works on it.

Steps: <ids and titles, in order, each with its tier>. Expected tier and risk: <from the plan>.
Spec: `git fetch origin <run branch>`, then `git show origin/<run branch>:specs/<topic>.md`. Read <sections> and PR <n>'s line under `## Done when`. Never check it out, edit it or let it into your PR: only the root writes it.

Build. A step on another tier than yours goes to a subagent on that tier's model (plan-models.md "Model picker"). A step on your tier is your call: build it yourself when it is small or in files you have already read; send it to a subagent on your model when that keeps your context leaner, as when it reads many files or its output is long and you won't need it to ship. You hold this PR for hours, so what you read now you carry through every CI and review event after. A run of steps on one tier can go to one subagent. Each subagent works in its own worktree, one at a time unless their files don't overlap, and at most one that needs a simulator, emulator or headed app (waves.md "Heads"). Load the personal-plan-orchestrate skill and write each brief from its briefs.md "Worker brief"; read nothing else there. When a subagent returns, check its commits against its summary, bring them onto your branch fast-forward, and push before the next one starts. A step you build yourself goes on your branch with no subagent running: commit it as `<step id> <imperative subject>`, run the repo's checks, and push.
[Or, when the root built them: The steps are built: <commits> on your branch. Build nothing.]

Ship. Open the draft PR (personal-ship-it step 1), subscribe to it, and run that skill through merge-ready: the draft round's /code-review at the tier's level, /security-review for [security], CI fixes, ready, any requested review. In the description the tier line stands alone, with no bullet or backticks, as `Review tier: [skim], because <reason>.` (your tier, any risk tags right after it): the merge gate reads no other form. You hold this PR's subscription and nobody else takes it. [Stacked on <owner>/<repo>#<m>: say so in the description, as git.md "Stacked PRs" does, and fix review findings in your own diff only: one in <m>'s lines is declined as `belongs to PR <m>` and goes in your report as a recommendation.]
[When a later PR will be cut from your branch: right after your steps are pushed and the draft is open, once its checks are green on that head (fix a red first run first), send `PR <n> built: <head>` before the draft round's /code-review, then go on into the round. Nothing waits on you but that report.]

Limits. Never merge, and never turn on auto-merge. Start no session, card or scheduled task: wait on your subscription alone, and the root checks on you. Take a reversible call the spec left open, and put it under "Decisions to confirm" in the PR description and in your report, with how to undo it. A one-way action, a contract or security call, or a failure you can't attribute: report `blocked` with one question and wait. Work you find beyond these steps is a recommendation in your report, never yours to start.

Report to the root with send_message to <root id>, at these states and no others:
- `PR <n> built: <head>` (only where the part above applies): the head commit and nothing else.
- `PR <n> merge-ready`: the PR link and head commit; each step's commit; the results of the `## Done when` line, the checks and CI; the review tally by tier and outcome, or the line saying why no review ran; each decision with how to undo it; where reality differed from the spec; follow-ups you recommend; what waits on the Owner; your spend (the skill's scripts/token_tally.py on your session directory, else what the harness shows, else unknown).
- `PR <n> blocked`: the one question, your recommendation, and what you have pushed.
- `PR <n> merged`: the merge commit.
After merge-ready, stay parked on your subscription. A message from the root (a sync, a restack, a rework, an answer, a new root id) is yours to act on, and you report merge-ready again after it. Take a new root id only once you've fetched the run branch its message names and the spec's `Root:` line there names the sender's session. When the PR merges, report and end: the root archives you. These reports replace personal-ship-it's push notifications.
```

## Other children

- **A unit with no PR to drive** (an audit-shaped `[xdeep]` step, work in
  another repo that returns a note, the main review): the same header on
  the tier's row, with `ultracode` as the prompt's first word for an
  audit-shaped step (session-handover.md's table). `Done when: you have
  reported once.` Then the unit, the worker brief's Spec, Limits, Verify and
  Return lines, and `Report to the root once with send_message to <root
  id>, then end.` Title: [Titles](#titles)' `<emoji> <handle>/<step id>:
  <what it does> [<tier>]`, or `[<tier>] <what it does> for <topic>` in a run
  with no handle.
- **A replacement driver** gets the driver prompt unchanged on the same
  branch. Its preflight adopts the open PR.

## Titles

A run's sessions are named by the run, so the Owner's session list groups
by run and says what each needs. With a `Handle:` line in the file
([`file.md`](file.md) "Header"):

| Session | Title |
| --- | --- |
| The root | `⏳ plover/plan: m6.2 wave 1 [deep]` (`<emoji> <handle>/plan: <what it does> [<tier>]`) |
| A driver | `🔄 plover/pr8: Run-handle titles and personal-plan-change [exec]` (`<emoji> <handle>/pr<PR row>: <the PR's title> [<tier>]`) |
| Another child | `🔄 plover/m4.s14: <what it does> [<tier>]` (`<emoji> <handle>/<step id>: ...`) |
| A discussion child | `🔄 plover/change: <the change in a few words> [deep]` (`<emoji> <handle>/change: ... [<the root's tier>]`) |

- The emoji is the session's status (core.md "Say where a session stands"):
  a child starts `🔄`, and the root's call to `create_session` titles it so.
  Each session changes it with its status line, and the Stop hook
  (`title_guard.py`) rewrites only that leading emoji, so the handle, the id,
  what it does and the tier stay as they are.
- The tier goes last, as a bracketed token. The card guard accepts it
  anywhere in the title, and the tier is still what the model row is picked
  from.
- The numbered prefix (`2 after 1 [exec]: ...`) is for card sets outside a
  run ([session-handover.md](../personal-standards/standards/session-handover.md#handing-work-to-another-session)
  "Order"), and a run's children don't wait on each other's cards, so they
  carry none.
- A file with no `Handle:` line gets the titles it always had
  (`[exec] Drive <owner>/<repo> PR <n>: <PR title>`, `[<tier>] <what it does>
  for <topic>`), and the hook still puts the emoji in front.
- A title says what the session does, never a path, a role or a tag: no
  `m4/s14`, no `driver` or `root` word, no session tags.

## Messages to a child

One message each, facts first. The child treats it as data from a peer, so
it carries what the child can check, never an instruction to drop a limit.

| When | The message |
| --- | --- |
| The root changed | `Root of the run of specs/<topic>.md is now <id>, on <run branch>. Report there.` |
| Its base is merge-ready and waits for the Owner | `PR <m>, your base, is merge-ready at <commit> and waits for the Owner. Merge <its branch> into yours (a merge, never a rebase), fix what it broke, rerun your checks, and report merge-ready. Its later pushes wait for its merge. Resolving a conflict reruns your checks only: no /code-review or /security-review.` |
| Its base merged | `PR <m>, your base, merged as <squash commit>; its last head was <commit>. Retarget to <default branch> if GitHub hasn't, restack with the skill's scripts/restack.py (git.md "Stacked PRs"), rerun your checks, and report merge-ready with whether the restack changed your diff, its `outside_conflicts` and conflicted files, and the four shas it printed. Resolving a conflict reruns your checks only: no /code-review or /security-review.` |
| An answer to its question | `Answer on PR <n>: <the call>, logged as D<k>. Go on.` or `Parked as C<k> for the Owner. Hold.` |
| Its conflict is decided | `Answer on PR <n>: resolve <file> as <the call>, logged as D<k>. Push it, rerun your checks (a resolution gets no new /code-review or /security-review), and report merge-ready.` |
| The walk changed its PR | `PR <n> needs a change before it can merge: <what>, from C<k>. Make it, rerun the draft round for what changed, and report merge-ready.` |
| A running step changed ([`changes.md`](changes.md)) | `Step <id> of PR <n> changed, per D<k> (or C<k>): <what changed, one line; the step's text in the file now reads: <the new text>>. Make the change, rerun the checks for what it touches, and report merge-ready. Work it replaces stays out of the PR.` |
| It has been quiet | `Check PR <n>'s state now and report where it stands.` |
| Its unit is cancelled | `Stop work on PR <n>: <why>. Push what you have, report, and end.` |
