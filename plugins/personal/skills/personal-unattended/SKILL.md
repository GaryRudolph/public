---
name: personal-unattended
description: >-
  Shapes a run to need the Owner rarely: PRs the merge gate clears, planned
  sittings, preflight. Use for "optimize for unattended", "set up a
  sitting", "organize my open PRs for merging", "check these will run
  unattended". Not core.md's "run unattended".
---

# personal-unattended

A run already goes on without the Owner between check-ins, and the merge
gate already lets the root merge low-risk PRs
([solo.md](../personal-standards/standards/solo.md#when-it-involves-the-owner)).
This skill shapes a plan so that most PRs clear the gate, front-loads what
would stall a run hours in, and gathers everything only the Owner can do into
a few **sittings** at points the plan names. It holds those rules once:
`personal-plan`, `personal-plan-tag-tiers` and `personal-plan-orchestrate`
cite its sections and carry no copy.

It doesn't fire on core.md's "run unattended" ("Wait for approval"), which
only stops per-step pauses off a task branch and changes nothing here.

[`reference.md`](reference.md) has the formats and worked examples: the
header line, the merge forecast, the sitting step, the sitting page's rows
and the summary. Read it before writing any of them.

## The profile

- **The line.** `Optimize: unattended` in the plan's header, after
  `Budget:` (reference.md "The header line"). It's opt-in per plan; without
  it nothing in this skill applies and the run goes as it always has.
- **Who sets it.** The Owner's words, or `personal-plan` proposes it in the
  Owner's review and the Owner's yes sets it. Propose it only for an
  Orchestrate plan whose
  [Execution recommendation](../personal-standards/standards/plan-tagging.md#execution-recommendation)
  rule 2 matched on "needs unattended hours". Never set it without a yes.
- **What it changes in a run.** A milestone boundary runs its main review,
  writes its summary into the file and asks nothing. Its items, live checks
  included, wait for the next planned sitting. Only "Nothing can start"
  pulls a sitting forward. A stop-the-line action still parks its step
  (solo.md "When it involves the Owner"), and its item waits the same way.
- **An unforeseen need** (a one-way action the plan didn't see, an
  Owner-held base a later step needs) is a Deviation. The steps that need it
  wait for the next sitting; if nothing else can start, that pulls the
  sitting forward.

## Shaping PRs for the gate

At plan time, under the profile. The gate's conditions are
[solo.md](../personal-standards/standards/solo.md#prs-and-merges) "PRs and
merges" and [scripts.md](../personal-plan-orchestrate/scripts.md#the-merge-gate)
"The merge gate"; read them there.

1. **Forecast each PR's merge** from the gate's own conditions: the floor
   paths it touches (and the repo's prose carve-out), its tier, its risk
   tags, and the repo's `Merge deploys:` line. Each PR gets `root` or
   `Owner` with why, and an `Undo:` line (reference.md "The merge forecast").
   A repo with no `Merge deploys:` line forecasts every PR `Owner` until S0
   adds it.
2. **Reversible means a squash revert.** A PR is reversible when reverting
   its squash commit restores the prior behavior with nothing else to do. It
   isn't when it writes data in a shape old code can't read, a consumer
   outside the repo starts depending on it, a later merged PR builds on it,
   or undoing it needs a coordinated change elsewhere
   ([review.md](../personal-standards/standards/review.md#blast-radius)
   "Blast radius"). A PR whose undo isn't a squash revert forecasts
   `Owner`, whatever the gate would say.
3. **Split by the floor.** Floor paths, `[study]` areas and risk-tagged
   areas go in their own small PRs, so the low-risk rest clears.
4. **Land floor-path PRs early.** One that later work needs is built in the
   first stretch and merges at the first sitting.
5. **Keep Owner-held PRs off the bottom of a chain a later stretch needs.**
   An Owner-held base costs something only when a later stretch needs its
   merged code: a dev deploy for a live check, another repo, a dependent
   run. When one does, in this order:
   - cut the dependency: an additive interface, a flag that's off, expand
     before contract;
   - else move the Owner-held PR to the top of its chain;
   - else stack on it, as a last resort, and plan the sitting that merges it
     before the stretch that needs it.

   When nothing later needs its merged code before the next sitting, an
   Owner-held base costs no stretch; the forecast says so in one line.
6. **The forecast is the plan's; the gate decides.** At run time the root
   runs the gate as always. A PR the gate decides differently is a
   Deviation, not a change to these rules.

Stacks follow [git.md](../personal-standards/standards/git.md#stacked-prs)
"Stacked PRs", native wherever that says so, at most four layers.

## Stretches and sittings

A **stretch** is unattended work between two sittings. A **sitting** is one
pass where the Owner does everything only they can, always in this order:

0. **Merged without you:** each PR the root merged since the last sitting,
   with its `carved_out` paths and its undo.
1. **Walk the decisions,** one-way first
   ([`personal-walk`](../personal-walk/SKILL.md)).
2. **Merge the Owner-held PRs** in merge order.
3. **By-hand steps** from the page.
4. **Releases, applies and dispatches.**
5. **Live checks** on real devices or with real credentials.
6. **Start the next stretch.**

A phase with nothing in it is left out. Which sittings a plan has:

- **A closing sitting, always.** It's the last step of the last milestone.
- **S0 Preflight,** only when planning finds something outstanding
  ([Preflight](#preflight)). It's the first step of the first milestone.
- **A middle sitting** only where later work can't go on without the Owner:
  a one-way action it needs, or a stack already at four layers on an
  Owner-held base. Start lead-time items (OAuth verification, store review,
  provider apps) at the earliest sitting, S0 when there is one.

**When one comes due:** at its `Trigger:`, at "Nothing can start", or at the
run's end. A sitting holds back only what its `Unblocks:` names; everything
else keeps running.

## Sitting steps

There's no `## Sittings` section: the steps are the one record.

- **An untagged step,** titled `Sitting S<n>: <name>`: an Owner step is a
  gate, not work, so it gets no tier
  ([plan-tagging.md](../personal-standards/standards/plan-tagging.md#tiers)
  "Split decide from build"). S0 is `Sitting S0: Preflight`; the closing
  one is `Sitting S<n>: Close`.
- **Where:** at the end of the milestone whose work it collects. The
  closing sitting is the last step of the last milestone; S0 the first of
  the first.
- **Its body:** `Trigger:` (when it comes due), `Items:` (what's planned for
  it) and `Unblocks:` (the steps or milestones that wait on it). Everything
  it doesn't list keeps running. reference.md "The sitting step" has the
  format.
- **Never dispatched.** The root runs it with the Owner; no unit holds it.
- **Its state** ([file.md](../personal-plan-orchestrate/file.md#steps)
  "Steps"): `todo`; `running root` while its page is open, with the page's
  link; `done` with the run-branch commit that recorded its outcome, the
  heading marked `✅ ... (done)` in the same edit.
- **`#<n>`, never `PR <n>`, on its State line.** Name PRs as `#<n>` links:
  `plan_state.py` reads `PR <n>` on a `done` line as the step's PR row. The
  body's `Items:` may name planned PRs by row (`PR 2`).

## Preflight

S0 clears what would stall a stretch hours in. At plan time check each item
below; only what's still outstanding becomes S0's `Items:`. With nothing
outstanding there's no S0 step.

1. **`Merge deploys:`** in the repo's `AGENTS.md` on the default branch
   (and `Merge prose rules:` when the plan's prose should clear). The Owner
   adds it: an agent may not grant itself merges.
2. **The allowlist:** every privileged call the root makes (solo.md
   "Sessions and worktrees": merges, `create_session`, `archive_session`,
   scheduled wakes), the merge-gate command in its exact form included,
   plus the build and test commands the steps run.
3. **Credentials and network hosts** each step needs: keys, the hosts in
   lockfiles and build files, anything a live check reaches.
4. **The runner pool:** where children run on a self-hosted pool, that it's
   up and has room for the plan's widest wave (solo.md "Sessions and
   worktrees").
5. **Anything with an outside wait,** started now: OAuth verification, store
   review, provider apps, quota or domain requests.

Each item is a fact to check, not a guess: one you can't check from this
session is outstanding.

## Building a sitting

The same build in a run and on its own; what differs is where the items
come from and who records the outcome ([In a run](#in-a-run),
[On its own](#on-its-own)).

**Items:**

- the Check-in queue;
- the PRs waiting on the Owner;
- parked steps;
- the sitting's planned `Items:`;
- the root merges since the last sitting, each with its `carved_out` paths
  (phase 0).

**Facts:** the file's PRs table, or this skill's
`python3 -I <skill>/scripts/sitting_facts.py --repo <owner>/<repo>` with
`--pr` numbers or `--author <login>`, the path written out (its `--help`
has the exact form). It prints facts only: per PR its base, head, changed files, CI state, `mergeable`,
the review guide's tier and risk line, its `Stacked on` lines, and the
native stack it belongs to; then the formal chains, each marked native,
plain, `mixed` or `unknown`. It gives no order and no verdict. A PR or chain
whose stack is `unknown` (GitHub couldn't say) is treated as plain: one
merge step per PR, bottom first, which is safe either way. Never read
`unknown` as no stack when ordering a root merge.

**Order** (the agent's call, from those facts):

1. Formal stacks, bottom first.
2. Informal order: `Stacked on` lines, PRs whose changed files overlap (the
   one the other assumes first, else the older), and decision dependencies
   (a PR whose merge waits on a walk answer comes after that item).
3. `[study]` first among PRs with no order between them.

**The page:** one [`personal-owner-runbook`](../personal-owner-runbook/SKILL.md)
page per sitting, its phases in the sitting order (reference.md "The
sitting page"). Its rules hold: commands complete and in fish, the account
on every one, `pending` where a command can't be written yet.

- **A merge step per Owner-held PR:** its link, tier, why the gate held it,
  the fish `gh pr merge --squash` with `GH_TOKEN` for the account, and
  `after` its review step and its base's merge step. Stop if CI is red or
  `mergeable` is false.
- **A native stack** gets one merge step per run of layers the Owner merges
  together. Merging a layer merges everything below it, so the step names
  every PR it includes, and its `after` covers each one's review.
- **A plain chain:** a layer above a just-merged PR stays `pending` until
  its restack lands. A native stack rebases on GitHub, so there's nothing to
  wait for.
- **The walk isn't on the page.** It runs in chat; the page has one step
  for it that the agent ticks when the walk ends. A `merge` item isn't asked
  in the walk: its merge step is the question, and the Owner's tick,
  checked on GitHub, is the answer.

**The summary** is what the run's check-in summary has
([checkin.md](../personal-plan-orchestrate/checkin.md#the-summary) "The
summary"), plus two lines (reference.md "The summary"):

- how many logged decisions the Owner has overturned so far in the run;
- the age of the oldest waiting item.

A run whose sittings overturn nothing is a sign of rubber-stamping: from
the second sitting on, a count still at zero says so in the summary.

## In a run

At plan time `personal-plan` and `personal-plan-tag-tiers` apply
[The profile](#the-profile), [Shaping PRs for the gate](#shaping-prs-for-the-gate),
[Stretches and sittings](#stretches-and-sittings),
[Sitting steps](#sitting-steps) and [Preflight](#preflight). At run time the
root builds each sitting when it comes due; [`run.md`](run.md) has its
steps.

- **This skill gives the rows and the page;** the walk runs in the root,
  and only the root writes the milestone file
  ([solo.md](../personal-standards/standards/solo.md#the-milestone-file)
  "One writer, one branch").
- **The root records the sitting:** the page link on the step's State line
  and in the Status line, each walk answer, each merge's row, and finally
  the step `done`.
- **After each Owner merge** the root restacks what sits above it in a
  plain chain, merges any layer the gate then clears itself, and writes the
  next merge step's commands once its base is in
  ([prs.md](../personal-plan-orchestrate/prs.md#stacks) "Stacks").
- **Silence answers nothing.** A sitting whose page isn't done stays
  `running`, the Status line says `Owner: needed`, and the root sets no wake
  for it (solo.md "Waiting cheaply").
- **Ending early.** When the Owner stops before the page is done, what's
  left becomes the next sitting's `Items:`, the steps it blocks keep
  waiting, and the step is `done` with what it did. The closing sitting
  instead stays `running`: a run doesn't end with Owner items open.

## On its own

Without a plan, for two asks:

- **A sitting over open PRs** no plan made ("set up a sitting for my open
  PRs", "organize my open PRs for merging"): the PRs by repo, author or a
  list. Build it as above, with no phase 0 or 6. Every PR is the Owner's
  to merge: the gate's authority comes from an approved plan. A
  plain-chain layer waiting on a restack stays `pending` until the Owner
  says "fix the conflict on <owner>/<repo>#<n>" in any session (git.md
  "Stacked PRs").
- **Preflight for sessions about to be queued** ("check these will run
  unattended"): [Preflight](#preflight)'s items for each card's repo and
  commands. `Merge deploys:` matters only for a card that will run a root.
  What's outstanding becomes by-hand steps on a page, or a one-line "nothing
  outstanding" in chat.

**It writes nothing to any repo**: no commit, push, PR comment or label.
The page is the record. A walk's place goes in an uncommitted `.scratch/`
walk file (`personal-walk` "Anywhere else"); without an Artifact tool the
runbook's fallback file goes in `.scratch/` too, never committed. It merges
nothing and shapes no PRs: shaping and root merges stay inside a run.
