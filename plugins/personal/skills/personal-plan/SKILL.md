---
name: personal-plan
description: >-
  Plans work into specs/<topic>.md and starts its run. Use for "plan this",
  "write the plan for", "/personal-plan", "refine the plan", "break this
  down into milestones".
---

# personal-plan

The planning entry skill of [solo.md](../personal-standards/standards/solo.md#sizing-the-ask):
it turns an ask into a milestone file, takes the Owner's review, hands the
approved run to one fresh session, and ends. It follows solo.md and the
plan standards it links and restates none of them; read solo.md "The
milestone file", "Execution starts fresh" and "PRs and merges" before the
first write. [reference.md](reference.md) holds the file's skeleton, the
handover prompt and how a set of fixes becomes a plan.

Invoked as `/personal-plan <topic>`, or by "plan this", "write the plan
for", "refine the plan", or core.md "Size the ask" when an ask is
plan-sized. It runs no step of the plan it writes.

## 1. Size it

Before writing anything, read what the ask touches and size it by the
direct-sized test in [Driver fit](../personal-standards/standards/plan-tagging.md#driver-fit).

- **Direct-sized**: say `Direct-sized: <why, in a line>; doing it here`
  and do it under core.md's rules, with no spec. When another skill or
  session sent the ask, hand it back with that line instead. The Owner's
  "plan it anyway" plans it, and step 4 will give it `Execute`.
- **In a Claude project**: take the plan repo and federation from the project
  instructions. A federated milestone is written in the other repo's `specs/`,
  merged there first, and pointed at from the plan (`personal-plan-orchestrate`
  file.md "Steps").
- **More than one run**: an ask that spans several products (a product is
  one repo, solo.md "Repos: monorepo by default") is one spec and one run
  per product. Say so, list the runs, ask in the choice dialog which to
  plan first, and plan only that one. Several repos of one product (an
  open core and its OSS half) stay one run.
- **A set of fixes** (a list of findings, review items, "fix them
  unattended"): build the plan as reference.md "A set of fixes" says, then
  continue at step 3.
- **Unattended**: the Owner's "optimize for unattended" sets the profile
  (`Optimize: unattended`) from step 2 on. Otherwise, once step 3 shows
  Orchestrate by rule 2's "needs unattended hours", and only if
  [`personal-unattended`](../personal-unattended/SKILL.md#the-profile) "The
  profile" says it fits, propose it in step 5's review. Never set it
  without the Owner's yes; a yes sends the plan back to step 2 to shape.
- Otherwise plan it.

## 2. Write or refine the file

The file is `specs/<topic>.md`, `<topic>` in kebab case with no `-spec`
suffix. Plan from the code, not from memory: read the files the work
touches, the repo's `AGENTS.md` and the specs it links before writing a
step. Write it from reference.md "Skeleton". In it:

- **Milestones and steps** follow [Implementation Milestones](../personal-standards/standards/documentation.md#implementation-milestones):
  `### ⬜ m{N} - Title`, each a deliverable someone could use, and
  `#### ⬜ s{N} - Title` under it, each naming the files it changes and
  the checks that prove it done (the worker's Verify layer, solo.md
  "Review in three layers, each once"). Milestones go in [widening order](../personal-standards/standards/documentation.md#implementation-milestones)
  by priority (a set of fixes keeps its merge order), with the `Bars:`
  line and each later milestone's why as
  [Launchable bars](../personal-standards/standards/documentation.md#launchable-bars)
  says, and a step that fixes a shape later steps build on carries a
  `Checkpoint:` line.
- **End state**: where the work goes past this plan, in the skeleton's
  form. With `Known: yes` or `partial`, each step that could serve a reuse
  goal says whether serving it costs under about 10% more, then builds it
  or defers it with its trigger. With `Known: no`, the plan builds in
  widening order and nothing ahead of need.
- **PRs** group the steps by risk as solo.md "PRs and merges" says, split
  where [Execution recommendation](../personal-standards/standards/plan-tagging.md#execution-recommendation)
  rule 2 splits them. Each row names its expected [PR tier](../personal-standards/standards/review.md#pr-tier)
  and [risk tags](../personal-standards/standards/review.md#risk-tags),
  its steps, and its base (the default branch, or the PR it stacks on). A
  milestone too big for one review splits now.
- **Done when**: under `## Done when`, one line per PR (an `Execute` plan has
  one, `PR 1`): a command or action and the result that passes, showing this
  PR's change. The repo's test suite runs anyway, so alone it isn't one. It
  runs on the unmerged head and changes nothing outside the session.
  Where behavior is visible, run it (a request, a command, a screen). Where
  nothing runs (prose, a design): `read: <file>` and what it has to say.
- **Budget**: one figure for the run in the header, from the steps' tiers
  and the root by [Expected cost](../personal-standards/standards/plan-cost.md#expected-cost), rounded up.
- **Handle**: the run's short word in the header, one lowercase word (a bird
  or a river: `plover`) that no other plan's header in the repo already has and
  no branch takes (orchestrate `find_run.py <topic> --handle <word>`); the run's
  session titles carry it (orchestrate `briefs.md` "Titles"), an
  `Execute` plan's one session too, and its branches: `Run branch:` is
  `<prefix>/<handle>/plan` (orchestrate `file.md` "Header"). The root's start writes one when an
  older plan has none.
- **Open questions**: only what the Owner must answer before the run can
  start, each with its options and a recommendation: a one-way call, scope,
  a security boundary. A reversible call the root can take goes in its
  step's text with the recommendation, for the root to log (solo.md "When
  it involves the Owner"). A question only a later step needs doesn't hold
  the start: in an Orchestrate plan it goes into `## Check-in queue` as a
  `decision` item, its options as `Rec:`, and that step's `State:` line
  reads `parked C<n>: <the question in a few words>`, so the root walks it
  before that step (`personal-plan-orchestrate` file.md "Check-in queue").
- **Under the profile**, shape the PRs by
  [`personal-unattended`](../personal-unattended/SKILL.md#shaping-prs-for-the-gate)
  "Shaping PRs for the gate", and add the `Optimize:` line, the `Merge
  forecast:` list and the sitting steps ("Stretches and sittings", "Sitting
  steps", "Preflight") in the formats of its reference.md "The header line",
  "The merge forecast" and "The sitting step". It holds those rules once;
  this skill copies none.
- A plan that changes a contract, a flow, a schema or a repo's review
  surface also gets its "Shape of the change" from `personal-review-guide`
  in `plan` mode.

**Refining** an existing file: read it whole, keep the Owner's edits and
every answered question, and change only what the ask changes. A file whose
Status line names a root is a live run, and only its root writes it
(solo.md "One writer, one branch"): say so, hand the change over as a
message for the root or a walk item, and stop.

On a runner, commit and push the draft to this session's own branch before
every turn that waits on the Owner (core.md "Runner scratch rides the
branch"), so a dead container loses nothing. Those drafts stay on this
branch: step 6's spec PR carries only the spec file. In plan mode, draft in the plan file the harness allows and
write `specs/<topic>.md` once the approval prompt passes (core.md "Stay in
the conversation").

## 3. Tier it

Read [`personal-plan-tag-tiers`](../personal-plan-tag-tiers/SKILL.md) and
follow it on the file, as a driver (it's user-invoked only, so the Skill
tool won't load it): it tags every step, writes `## Shape` and `## Execution`, and returns. This skill never
carries a copy of the tiers. Its proposed splits (under the profile,
its shaping splits and reorders too) go to the Owner in step 5; re-run it
whenever the steps change.

## 4. Execute or Orchestrate

Make the call by solo.md [Execute or orchestrate](../personal-standards/standards/solo.md#execution-starts-fresh):

- **Execute** when the plan is direct-sized, or lands as one PR, whatever
  its tiers: the tagger's rules 1, 3 and 4, `this session` or `this session
  with subagents`. One session runs it on the [model picker](../personal-standards/standards/plan-models.md#model-picker)
  row of its highest tier, on the task branch this session works on (the
  harness's assigned branch on a runner). The session may use a subagent if
  it decides to; nothing in the plan or the prompt steers it either way.
- **Orchestrate** otherwise, the tagger's rule 2: the root runs on Opus at
  high effort, on `<prefix>/<handle>/plan` ([Branch Strategy](../personal-standards/standards/git.md#branch-strategy)).

An `Execute` plan drops the skeleton's run sections (PRs, Decision log,
Deviations, Check-in queue): its one PR and its step markers are all its
bookkeeping. The call goes in the step 5 summary,
and into `## Execution` on approval as `Chosen: this session (Execute),
<model> (<date>)`, with no per-step lines, or `Chosen:
personal-plan-orchestrate, Opus high (<date>)`, so it names the mode the
tagger recommended unless the Owner picks the other ([Execution recommendation](../personal-standards/standards/plan-tagging.md#execution-recommendation)).

## 5. The Owner's review

Show the plan in chat, short enough to read on a phone:

- The goal in a line; the milestones with each one's tier sequence, and the
  `Bars:` line, if any; the PRs
  in merge order with tier, risk and `Done when`; Execute or Orchestrate with its model
  and effort; the budget; `N new files, M modified` from Shape, naming the
  new ones; tag-tiers' proposed splits.
  Under the profile also `N of M PRs forecast to merge by the root`
  (reference.md "The merge forecast" of `personal-unattended`) and the
  sittings, one line each: `S<n> <name>: <trigger>`, with S0's items.
  Without the line, the proposal to set it, with why it fits.
- The file's link: on a runner, the pushed draft's GitHub URL; elsewhere
  its path.
- The open questions. All of them go through `personal-walk` on the file's
  Open questions, one per turn in chat with the choices as a lettered reply
  line, never the choice dialog (core.md "Ask in chat, one decision per turn"). Each answer is written into the file (the question marked
  `Answered:`, the steps it changes) before the next.

Then say what approves it and what that covers: approving the plan
approves the run and its start, and the run stops only at check-ins and
stop-the-line items (solo.md "When it involves the Owner").

- **Orchestrate**: merging the spec PR (step 6) is the approval and the
  start. After the walk's last answer, go to step 6 with no question:
  opening the spec PR is reversible, and the Owner gives no separate yes in
  chat (a "go" or "approve" there does nothing more).
- **Execute**: ask once, ending the turn on the reply line `a. Start the
  Execute session (recommended)  b. Change something`. The Owner's `a`, or a
  plain yes, starts it.

Fail closed (core.md "Wait for approval"): while an open question is
unanswered the spec PR stays a draft and no yes counts; a dismissed dialog
or a reply that changes the plan is no start. One
that comes after the spec PR is ready sends it back to draft (`gh api -X POST
repos/<owner>/<repo>/pulls/<n>/ccr/convert_to_draft` on Claude Code cloud,
else `gh pr ready --undo`) until it is settled, and on the merge wake check
that the file's Open questions are all answered before cutting anything:
if one isn't, start nothing and walk it. A change goes into
the file, then back to step 3 or this step, as it needs.

## 6. Commit, push, merge the plan, start the run

With every open question answered, set the Status line to `approved
<date>, not started. Owner: not needed.` with the branch (for Orchestrate,
`<date>` is the day the spec PR opens: its merge is the approval), add the
`Chosen:` line, and commit the spec on the task branch this session works
on, then push:

- **Orchestrate**: the approved plan merges to the default branch before its
  run starts (solo.md "The milestone file"). First check that no run of this
  topic is on the remote (orchestrate `find_run.py <topic>`): if one is listed
  and isn't `finished`, stop, because it is another run. Ask whether to resume
  it (its own `Orchestrate` prompt) or pick another topic. Then open a PR whose only change is the spec file, as
  `personal-ship-it` says, its description carrying, above the attribution footer, the line
  `Merging this approves the plan and starts the run: personal-plan-orchestrate,
  <model> <effort>, on <run branch>. Say "merge only" to merge without starting.`,
  and wait for the Owner to merge it. On a runner
  the task branch also holds the drafts under `specs/handoffs/`: the push
  before ready removes them (git.md "Merging"), so the merged PR carries
  only the spec. Nothing skips the wait. It
  is not a question and the Owner's merge is the PR's own step, so the
  status line is the merge-ready one (Status below).
- **Execute**: no spec PR. The spec rides the task branch this session
  works on, and the Execute session carries on there.

**In a Claude project** a thread cuts no run branch and starts no root. The
spec PR's line reads `Merging this approves the plan. Start it by saying
"coordinate specs/<topic>.md" in the project chat.`, and after the merge tell
the Owner that. An `Execute` plan starts as reference.md "Starting the session"
says.

Then, with no further question:

- **Start**: once the spec PR merges (Orchestrate) or on the Owner's yes
  (Execute), unless "merge only" stands. For Orchestrate, first cut the run
  branch fresh from the default branch, which now holds the approved
  spec (reference.md "Cutting the run branch"). Then start the session as
  reference.md "Starting the session" says (a `create_session` child where
  the harness has it, else a card whose `tldr` names the model), confirm
  it with `get_session`, report its link, and end 🏁. From here the session's root,
  or the Execute session, owns the file: this session doesn't touch it
  again.
- **Merge only** (Orchestrate): the Owner said "merge only" (in chat or on
  the spec PR) before it merged. It is not ship-it's "hold": the PR's loop
  keeps going to merge-ready. Record each such word as a comment on the
  spec PR, which no review round rewrites: one said in chat at once, or
  right after the PR opens if it came first, as `Merge only: merging this
  approves the plan and starts nothing.`, and a later "start it" or "go"
  as `Start on merge: merging this starts the run.` On the merge wake,
  before cutting anything, read the PR's comments from the Owner and this
  session: the latest of the two words wins. Under "merge only" the plan
  stays merged, no run branch is cut, and the run doesn't start. Print the prompt (reference.md "The prompt") with how
  to start it later: a new session on the header's model with that prompt,
  or "start it" here.
- **No merge** (the PR closed unmerged, or still open): nothing starts.

No set digest, per-session handoffs, queue lines, Kickoff block or STOP
markers: the file carries everything (solo.md "Execution starts fresh").

## Status

Status lines and titles follow core.md "Say where a session stands" and
`personal-ship-it` "Status"; the title's phrase is the spec's title.

| Line | When |
| --- | --- |
| 🔄 **Working:** \<reading, drafting, tiering, starting\> | Any turn that works |
| ❓ **Question:** \<the question\> | The review, an open question, or an Execute plan's approval |
| ✅ **Merge-ready:** the spec PR; the run starts once you merge it | The spec PR is ready and the session waits for its merge (`personal-ship-it` "Status") |
| 🛑 **Blocked:** \<what's needed\> | Something only the Owner can fix: a refused push, a branch rule |
| The handed-to line (session-handover.md "Handing work to another session") | The session started (solo.md "Execution starts fresh") |
| 🏁 **Done:** approved, merge only; the prompt above starts it | "Merge only" |

The Owner archives this session; it never archives itself.
