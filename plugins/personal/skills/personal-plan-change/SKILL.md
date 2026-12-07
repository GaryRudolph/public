---
name: personal-plan-change
description: >-
  Discusses a change to a running plan with the Owner, then sends the run's
  root one message; writes nothing. Use for "change the plan", "add a step
  to the run", "tell the orchestrator", "update the running plan", "send
  this to the root".
---

# personal-plan-change

How the Owner changes a run that is already going, from any session. This
session discusses the change, drafts one message, and sends it to the run's
root once the Owner says so. The root decides where it lands
([`changes.md`](../personal-plan-orchestrate/changes.md) in
`personal-plan-orchestrate`). The model is
[solo.md](../personal-standards/standards/solo.md#when-it-involves-the-owner).

This skill **writes nothing**: no file, no commit, no card, no scheduled
task, no session. The milestone file has one writer, the root, so a change
reaches it only as that one message.

## Find the run

1. **Which run.** The topic the Owner names, else the one `specs/*.md` or
   `git branch -r --list 'origin/run/*'` points at; ask only when two fit.
2. **Read its state first**, from the run branch, since this session may not
   have it checked out: `git fetch origin run/<topic>`, then
   `git show origin/run/<topic>:specs/<topic>.md`. Read the header (`Status:`,
   `Root:`, `Handle:` when there is one), which steps are `running`,
   `parked` or `done`, the PRs table, the Decision log and the Deviations.
   Don't parse it with the orchestrator's scripts; reading is enough.
3. **Route.**

| What the file shows | Do |
| --- | --- |
| No file, or no `Root:` line, or `Root: none yet` | No run to change. Say so and start `personal-plan` on the work |
| `Status:` is `finished`, or `run/<topic>` has merged | The run is over. Start `personal-plan` on the change instead |
| `Status:` is `draft` or `approved` | No root yet: the change is an edit to the plan, so `personal-plan` refines it |
| A live `Root:` session | Go on |

## Discuss

Core.md "Stay in the conversation": answer in chat, lead with the answer,
ask one question at most, and keep going until the Owner is satisfied.

- Say what the change touches in the run's own terms: the steps, PRs and
  files it would alter, whether any of those is running now, and whether a
  decision already logged covers it.
- Give a recommendation, and the alternatives you'd decide against with a
  reason each. A call that is one-way, a contract or security change, or a
  wider scope than the plan's goes in the message as one-way, so the root
  parks it instead of applying it.
- Don't change anything else meanwhile: not the code, not the file.

## Draft the message

Show the draft in a fenced block and ask "Send it?". Word it so the root can
classify it without a second round trip: one change per message, the four
classes below named, and every fact the root would otherwise ask for.

```text
Change for the run of specs/<topic>.md (<handle, if the file has one>), from the Owner via <this session's id>.
Class: <a new step | a change to running step <id> | a Decision log entry | a re-plan of <m{N}>, not started>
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
as approved. Then report in one line what you sent and to which session, and
end with the status line (core.md "Say where a session stands"): `⏳`
waiting for the root's reply, which arrives as a peer message.

- **The send fails** (the root is archived or unreachable): tell the Owner
  in one sentence and stop. Don't retry in a loop, don't write the change
  into a file or a card, and don't send it to another session. The Owner
  decides: wait, or resume the run through `personal-plan-orchestrate`
  (`start.md` takeover), which reads the file and not this message.
- **The root replies** (classified as X, written as Y, or parked in
  `C<n>`): relay it to the Owner as it came, and end. A parked item is for
  the next walk.
- A second change is a second message, drafted and approved on its own.

## Don't

- Don't send before "send it", and don't send twice for one approval.
- Don't edit the milestone file, open a PR or start a session, even if the
  Owner asks to "just add the step". Say the root is the file's only
  writer, and offer the message.
- Don't send a change to a child or a driver. The root hands it down.
