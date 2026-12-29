---
name: personal-plan-change
description: >-
  Discusses a change to a running plan with the Owner, then sends the run's
  root one message, drafted in a scratch file the Owner reviews; commits
  nothing. Use for "change the plan", "add a step
  to the run", "tell the orchestrator", "update the running plan", "send
  this to the root".
disable-model-invocation: true
---

# personal-plan-change

How the Owner changes a run that is already going, from any session. This
session discusses the change, drafts one message in a scratch file the Owner
reviews, and sends it to the run's root once the Owner says so. The root decides where it lands
([`changes.md`](../personal-plan-orchestrate/changes.md) in
`personal-plan-orchestrate`). The model is
[solo.md](../personal-standards/standards/solo.md#when-it-involves-the-owner).

This skill **writes nothing but its own draft**: one uncommitted file in
`.scratch/`, deleted once sent. No commit, no card, no scheduled task, no
session. The milestone file has one writer, the root, so a change reaches it
only as that one message.

## In the root

When this session is the run's root (the file's `Root:` line names it), it
doesn't hold the discussion: that would spend the root's context, the run's
dearest.

- **The Owner's message already states the change in full**: there is
  nothing to discuss. Apply it as `personal-plan-orchestrate` SKILL.md "Which
  role you are" says, a Deviation logged, and skip the rest of this skill.
- **Otherwise** start a discussion child with `create_session`: the run's
  repo, the root's model and effort, titled as
  [`briefs.md`](../personal-plan-orchestrate/briefs.md) "Titles" says, and
  the prompt `/personal:personal-plan-change for the run of specs/<topic>.md. You are
  a discussion child; the root is <root session id>. If the command didn't
  load the skill, read personal-plan-change's SKILL.md and follow it.`, then the
  `Repos:`, `Model:`, `Preflight:` (without its done check) and `Done when:`
  lines of [session-handover.md](../personal-standards/standards/session-handover.md#header-preflight-and-model)
  (the card guard refuses a start without them), then the Owner's words so far,
  quoted. Log it as a Decision log entry (`D<n>,
  reversible: a discussion child for an Owner change, <session id>. Undo:
  none needed.`), give the Owner its link in one line, and go on with the
  run. Its message arrives as [`changes.md`](../personal-plan-orchestrate/changes.md)
  says.

## Find the run

1. **Which run.** The topic the Owner names, else the one with a live run:
   try `find_run.py` (below) for each `specs/*.md` not `finished`. Ask only
   when two fit.
2. **Read its state first**, from the run branch, since this session may not
   have it checked out. `python3 -I <this skill>/../personal-plan-orchestrate/scripts/find_run.py <topic>`
   names it and fetches it (skip a `finished` one; of two, take the one whose
   `root` isn't null); then `git show origin/<run branch>:specs/<topic>.md`. Read the header (`Status:`,
   `Root:`, `Handle:` when there is one), which steps are `running`,
   `parked` or `done`, the PRs table, the Decision log and the Deviations.
   Don't parse it with the orchestrator's scripts; reading is enough.
3. **Route.**

| What the file shows | Do |
| --- | --- |
| No file, or no `Root:` line, or `Root: none yet` | No run to change. Say so and start `personal-plan` on the work |
| `Status:` is `finished`, or the run branch has merged | The run is over. Start `personal-plan` on the change instead |
| `Status:` is `draft` or `approved` | No root yet: the change is an edit to the plan, so `personal-plan` refines it |
| A live `Root:` session | Go on |

## Discuss

Core.md "Stay in the conversation": answer in chat, lead with the answer,
ask one question at most, and keep going until the Owner is satisfied.

- Say what the change touches in the run's own terms: the steps, PRs and
  files it would alter, whether any of those is running now, and whether a
  decision already logged covers it.
- **The unattended profile** is a change like any other: setting or
  clearing `Optimize: unattended` on a live run. Say what it would add or
  drop, as
  [`run.md`](../personal-unattended/run.md#setting-or-clearing-it) "Setting
  or clearing it" has it, and what
  [`personal-unattended`](../personal-unattended/SKILL.md#preflight)
  "Preflight" would put in S0, if you can tell from the file.
- Give a recommendation, and the alternatives you'd decide against with a
  reason each. A call that is one-way, a contract or security change, or a
  wider scope than the plan's goes in the message as one-way, so the root
  parks it instead of applying it.
- Don't change anything else meanwhile: not the code, not the file.

## Draft the message

Read [`changes.md`](../personal-plan-orchestrate/changes.md) first: it is
how the root will read the message, so the draft names the class it will
land in and flags what the root would park. Word it so the root can classify
it without a second round trip: one change per message, one of the four
classes below named (or the profile, set or cleared), and every fact the
root would otherwise ask for.

Write the draft to `.scratch/plan-change-<topic>-<word>.md` (`<word>` a short
random word), after checking that `.gitignore` covers `.scratch/`; if it
doesn't, show the draft in a fenced block instead and say why. Hand the
Owner the file to read rendered (on a runner, send it with `SendUserFile`,
`display: render`; on a workstation, its path), and ask "Send it?" in one
line. Reviewing a page is faster than reading a block in chat. The Owner may
edit the file in place: read it again before sending.

```text
Change for the run of specs/<topic>.md (<handle, if the file has one>), from the Owner via <this session's id>.
Class: <a new step | a change to running step <id> | a Decision log entry | a re-plan of <m{N}>, not started | the unattended profile (set | cleared)>
Owner's words: "<verbatim>"
Files: <paths the change touches or adds>
Acceptance: <how the root and the driver know it is done>
Recommendation: <what to do, its tier and PR if a step>
Decided against: <each alternative, with why>
One-way parts: <none, or which part>
```

- The Owner's words are quoted, not paraphrased: they are the only part of
  the message that carries the Owner's authority, and the root can't verify
  even those.
- Name steps and milestones by their ids (`m4.s15`), never by position.
- State the class you think it is. The root may reclassify it.

## Wait for "send it"

Core.md "Wait for approval": only the Owner's "send it" (or plainly the same
words) approves sending. A question, "sounds good", a thumbs-up or silence is
not "send it"; answer it, revise the draft if asked, and ask again. Fail
closed.

## Send

Once, with `send_message` to the session id on the `Root:` line, the draft
file's contents as they stand, then delete the file. Then report in one line what you sent and to which session, and
end with the status line (core.md "Say where a session stands"): `⏳`
waiting for the root's reply, which arrives as a peer message.

- **The send fails** (the root is archived or unreachable): tell the Owner
  in one sentence, naming the draft's path, and stop. Leave the draft
  uncommitted where it is; on a runner, whose container is reclaimed, also
  paste it in a fenced block so it outlives the session. Don't retry in a loop, don't commit it or put it
  in a card, and don't send it to another session. The Owner
  decides: wait, or resume the run through `personal-plan-orchestrate`
  (`start.md` takeover), which reads the file and not this message.
- **The root replies** (classified as X, written as Y, or parked in
  `C<n>`): relay it to the Owner as it came, and end. A parked item is for
  the next walk.
- A second change is a second message, drafted and approved on its own.

## Don't

- Don't send before "send it", and don't send twice for one approval.
- Don't edit the milestone file, open a PR or start a session ("In the
  root" aside), even if the Owner asks to "just
  add the step". Say the root is the file's only
  writer, and offer the message.
- Don't send a change to a child or a driver. The root hands it down.
