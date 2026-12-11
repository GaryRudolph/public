---
name: personal-session-retro
description: >-
  Reviews one finished session for what the personal standards got right,
  got wrong or lack, checks open tests from past retros, scores proposals
  with personal-mvb, and keeps the register in specs/retros/. Standard
  (artifacts first) by default, or full. Use for "/personal-session-retro",
  "session retro", "what should we standardize from that session".
disable-model-invocation: true
---

# personal-session-retro

Looks back at one session to improve the standards for the next one like
it. It records what worked as well as what didn't, so a later audit
doesn't cut a rule that's doing its job, and it checks whether the open
tests earlier retros left were exercised. The run file's layout, the
register's tables, the signal words and the trial it came from are in
[reference.md](reference.md).

Invoked as `/personal-session-retro <session> [full]`. `<session>` is a
cloud session id or link (`session_…`), or a local transcript's `.jsonl`
path. **Standard** (the default) reads the register, git history and
artifacts, rebuilds the session's shape, and reads the transcript only in
windows around signal words. **Full** also reads every Owner message with
the agent's message before it. Don't ask which: the argument decides, and
a standard run says at the end when a full one looks worth it.

## Limits

- **Runs in the standards repo**: the one with
  `plugins/personal/skills/personal-standards/`. Anywhere else, stop and say
  so; the register and the standards live there.
- **Read-only toward the target**: never `send_message` to it, never
  comment on, review, merge or close its PRs, and attach its repos with
  `add_repo` at `read` access only.
- **Read no other session.** A subagent reads only the pages it's given.
- **Proposals stay proposals** until step 7: nothing under `plugins/` or
  `AGENTS.md` changes before the Owner's answers.

## 1. Register and recent standards

Read `specs/retros/README.md`: its open tests are things to look for in
this session, and its signals say which rules already have evidence. Then
read what changed in the standards while the session ran and after it:
`git log --since=<session start> --oneline -- plugins/` on the default
branch, with each PR's description. A lesson the Owner already turned into
a standard is a signal (`harvested live`), never a proposal.

## 2. Artifacts first

`get_session` on the target gives its repos, outcome branches, published
artifacts, timestamps and cost. For each outcome branch read the commit
history: back-and-forth on one file, reverts and scrubs, WIP commits, and
PR size. Read each PR's description and the Owner's review comments where
the API allows. Read each published artifact against the repo it came
from: a copy that has drifted is evidence. Where a first draft and what
merged differ, that gap is evidence too.

## 3. The shape

Rebuild the session's outline: the phases in order (from commit order, the
order spec files appeared, and the Owner's messages), who drove each, and
about how long each took. An order the Owner led and never had to correct
leaves no friction to find, so this is the only step that sees it. Ask of
each phase: would the Owner run it this way again on the next session of
this kind? A yes is a candidate, with the outline as its evidence.

## 4. The transcript

Page the target with `list_events` (`kinds: ["user", "assistant"]`,
`limit: 100`, paging back with `before_id`); a local session is its
`.jsonl`. Run [`scripts/session_events.py`](scripts/session_events.py) on
the saved pages or the file: it keeps the Owner's own messages and the
agent's words, drops everything else and counts what it dropped.

- **Standard**: `--signals` (windows of five messages each side of a
  signal word) with `--grep` for what each open test looks for, in one
  run: a message matching either is kept.
- **Full**: no filter. A long session goes to subagents on the cheapest
  tier that reads well, each given a range of pages, each returning
  candidates with event ids, never raw text.

Owner corrections, repeats and "as a rule" are the strongest evidence; an
agent's own pattern counts only when an artifact the Owner approved backs
it.

## 5. Sort each candidate

One line each: what to do differently next time (or keep doing), the
evidence (event ids, commits, PRs, files), and whether it shows in the
transcript, the artifacts or both. Then one of:

- **Proposal**: a new or changed rule for the personal standards or skills.
  Name the file and section, and grep the standards and skills first: a
  rule that already covers it makes it a signal instead.
- **Signal**: evidence on an existing rule: `worked` (followed and it
  helped), `skipped` (it existed and wasn't followed: evidence for a check,
  not a new rule) or `wrong` (followed and it hurt). An open test exercised
  in this session is a signal on it, `held` or `flipped`.
- **Project**: belongs in the target's own repo (`AGENTS.md`, specs):
  project standards beat personal ones.
- **Drop**: a one-off, with a line of why.

## 6. Score and record

Run [`personal-mvb`](../personal-mvb/SKILL.md) on every proposal, as for an
agent's own proposal. Write the run file and update the register as
reference.md lays out, and take this run's cost from `get_session` with no
id. Commit and push on the task branch.

## 7. Report and decide

A phone-sized report in chat: the MVB one-line list, the signals that
changed, open tests that held or flipped, the project items, and, after a
standard run, whether a full run looks worth it and why. Then walk the
Owner through the proposals one per turn
([`personal-walk`](../personal-walk/SKILL.md)) and record each answer in
the run file. Accepted proposals ship as one PR with the MVB list in its
review guide (`personal-ship-it`); a `test` verdict goes to the register's
open tests, not into the standards.
