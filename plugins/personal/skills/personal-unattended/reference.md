# personal-unattended reference

The formats [SKILL.md](SKILL.md) names, and worked examples. The examples
share one made-up plan: `acme/shop` adds order exports in five PRs, with
`Merge deploys: dev` and no `Merge prose rules:` line.

- [The header line](#the-header-line)
- [The merge forecast](#the-merge-forecast): format, count, worked example.
- [The sitting step](#the-sitting-step): format, State lines, worked
  examples of S0, a middle sitting and the close.
- [The sitting page](#the-sitting-page): phases, steps per kind, merge
  steps for a plain chain and a native stack.
- [The summary](#the-summary): the two lines a sitting adds.

## The header line

One line in the plan's header, after `Budget:`:

    Status: draft, 2026-12-10. Next: the Owner's review. Owner: needed, approval.
    Run branch: `run/order-exports`
    Root: none yet
    Handle: wren
    Budget: about $40 for the run (API-equivalent). Spent: none.
    Optimize: unattended

Only `unattended` is a value. Clearing the profile deletes the line.

## The merge forecast

A list right below the `## PRs` table, never a column in it (the table's
columns are positional). It opens with the repo's two gate lines as they
are on the default branch, then one entry per PR in the table's order:

    Merge forecast (`<owner>/<repo>`: `Merge deploys: <value or none>`, `Merge prose rules: <value or none>`):

    - PR <n>: root[, once <condition>]: <why it clears, from the gate's conditions>. Undo: <how>.
    - PR <n>: Owner at S<k>: <the gate condition that holds it>. Undo: <how>.

- **`root` or `Owner`, then why.** Name the condition: the floor class and a
  path, the tier, a risk tag, `Merge deploys:`, or the reversibility test.
  `root, once ...` names what must happen first (its base merging and the
  restack).
- **`Undo:`** is how to take it back after it merges. `revert the squash`
  when that alone restores the prior behavior; otherwise what else it needs,
  which makes the entry `Owner`.
- **PRs with the same forecast** may share an entry (`PRs 2, 3: root, ...`),
  as long as every PR still has its why and its undo.
- **An Owner-held base** gets one more bullet, bold-led: why it costs no
  stretch, or what the plan did about it (SKILL.md "Shaping PRs for the
  gate" rule 5).
- **The count** for the Owner's review and the tagging readout:
  `<N> of <M> PRs forecast to merge by the root`, N the `root` entries.

Worked example. The plan's PRs:

| # | Branch | Base | Steps | Tier, risk |
|---|---|---|---|---|
| 1 | `feature/m1-exports-table` | `main` | m1.s2 | `[study]` |
| 2 | `feature/m1-exporter` | `main` | m1.s3 | `[check]` |
| 3 | `feature/m2-export-pg-store` | `feature/m1-exports-table` | m2.s1 | `[check]` |
| 4 | `feature/m2-export-nightly` | `main` | m2.s2 | `[skim]` |
| 5 | `feature/m3-export-ui` | `main` | m3.s1-s2 | `[check]` |

    Merge forecast (`acme/shop`: `Merge deploys: dev`, `Merge prose rules: none`):

    - PR 1: Owner at S1: `migrations` floor (`db/migrations/0042_exports.sql`),
      `[study]`, and merging it runs the migration on dev (one-way). Undo:
      revert the squash, then run `0042_exports.down.sql` on dev.
    - PR 2: root: `[check]`, no floor path. The exporter takes an
      `ExportStore` interface with an in-memory store, so it cuts from `main`
      instead of stacking on PR 1. Undo: revert the squash.
    - PR 3: root, once PR 1 has merged and PR 3 has restacked: `[check]`, no
      floor path. A plain chain on PR 1: the Postgres store needs the table.
      Undo: revert the squash.
    - PR 4: Owner at S2: `ci` floor (`.github/workflows/export-nightly.yml`).
      Nothing later needs it, so it waits for the close. Undo: revert the
      squash.
    - PR 5: root: `[check]`, no floor path. Undo: revert the squash.
    - **Why PR 3 sits on an Owner-held base.** m3.s2's end-to-end test runs
      against dev and needs the table and the store merged, and the store
      can't be cut from the table. S1 merges PR 1 at the end of m2, so the
      root merges PR 3 before m3.s2 starts; m3.s1 runs meanwhile.

    3 of 5 PRs forecast to merge by the root.

## The sitting step

An untagged step heading, then the body:

    #### ⬜ s<k> - Sitting S<n>: <name>
    Trigger: <when it comes due, in terms the root can check>.
    Unblocks: <the steps or milestones that wait on it>, or nothing; it ends the run.

    Items:

    - <each thing planned for it, in sitting order>

- No `State:` line until the run starts it; a step without one is `todo`.
- `Trigger:` is something the file or GitHub shows: steps `done`, a PR
  `ready`, a stack at four layers, "every other step is done".
- `Unblocks:` names step ids (`m3.s2`) or milestones (`m3`). Nothing else
  waits on the sitting.
- `Items:` may name planned PRs by their row (`PR 1`), since no PR number
  exists yet. The sitting adds its own items when it's built (SKILL.md
  "Building a sitting").

State lines through its life:

    State: running root, since 2026-12-12 09:05 UTC. Page: https://claude.ai/artifact/<id>

    #### ✅ s3 - Sitting S1: Schema on dev (done)
    State: done `9f8e7d6`. Merged [#41](https://github.com/acme/shop/pull/41); 4 decisions walked, 1 overturned (D6); page https://claude.ai/artifact/<id>.

`running` is followed by `root`, the holder `plan_state.py` reads. The
`done` line's first backticked sha is the run-branch commit that recorded
the outcome. PRs are `[#<n>](<link>)`, never `PR <n>`.

Worked examples, from the plan above:

    #### ⬜ s1 - Sitting S0: Preflight
    Trigger: the run's start.
    Unblocks: m3.s2; everything else starts at once.

    Items:

    - save a dev API token for `api.dev.shop.example` on the run's
      environment (m3.s2's end-to-end test);
    - ask the export provider for the higher rate limit now: about three
      days' wait, and S2's live check needs it.

`Merge deploys: dev` is already on `main` and the root's calls are on the
allowlist, so neither is an item.

    #### ⬜ s3 - Sitting S1: Schema on dev
    Trigger: PR 1 `ready` and PR 3 built.
    Unblocks: m3.s2, which runs against dev and needs the `exports` table there.

    Items:

    - the walk of the decisions logged so far;
    - merge PR 1, which runs `0042_exports.sql` on dev (one-way);
    - the root then restacks PR 3 and merges it.

    #### ⬜ s4 - Sitting S2: Close
    Trigger: every other step is done.
    Unblocks: nothing; it ends the run.

    Items:

    - the walk;
    - merge PR 4;
    - live check: export a real order from dev with the provider's sandbox
      account and open the file.

## The sitting page

One [`personal-owner-runbook`](../personal-owner-runbook/SKILL.md) page per
sitting, written with that skill's rows (its reference.md "Rows"). Title
`<topic>: Sitting S<n>, <name>`; on its own, `<repo or author>: open PRs,
<date>`. Phases in the sitting order, a phase with no steps left out:

| `order` | Phase key | Step ids | Title | Steps |
|---|---|---|---|---|
| 0 | `merged` | `U1`... | Merged without you | One per root merge since the last sitting: its link, tier, `carved_out` paths and `Undo:` line. No command; the Owner ticks it as seen, and says in chat to undo one |
| 1 | `walk` | `W1` | Walk the decisions | One step, "Answer the walk in chat (<n> items)". No command; the agent ticks it when the walk ends |
| 2 | `merge` | `M1`... | Merge | A review step and a merge step per Owner-held PR, in merge order (below) |
| 3 | `hand` | `H1`... | By hand | Each by-hand step, with its commands |
| 4 | `release` | `R1`... | Releases, applies and dispatches | A dispatch and its `gh run watch` count as one step |
| 5 | `live` | `V1`... | Live checks | What to do on the device or with the credential, and what to see |
| 6 | `next` | `N1` | Next stretch | In a run, what starts once the page is done; the agent ticks it when it has. Left out on its own |

**A review step** comes before each merge step: the PR's link, its tier,
why the gate held it, and a note to read the review guide and say in chat
what to change. No command; the Owner ticks it when it's ready to merge. A
root-mergeable layer a native merge takes in gets a review step too, which
the agent ticks once its driver reports merge-ready.

**A merge step, plain chain** (or a PR on its own). `after` is its review
step and its base's merge step:

```json
{
  "order": 2, "phase": "merge",
  "title": "Merge #41, the exports table (squash)",
  "why": "Held by the gate: migrations floor and [study]. Merging runs 0042_exports.sql on dev.",
  "after": ["M1"],
  "cmds": [
    "GH_TOKEN=(gh auth token --user <login>) gh pr checks 41 --repo acme/shop | cat; GH_TOKEN=(gh auth token --user <login>) gh pr view 41 --repo acme/shop --json mergeable,headRefOid --jq '\"mergeable: \\(.mergeable) head: \\(.headRefOid)\"'",
    "GH_TOKEN=(gh auth token --user <login>) gh pr merge 41 --repo acme/shop --squash --match-head-commit <head sha> --subject 'Add the exports table (#41)' --body (GH_TOKEN=(gh auth token --user <login>) gh pr view 41 --repo acme/shop --json body --jq .body | string collect)"
  ],
  "stop": {
    "short": "A check says `fail` or `pending`, `mergeable:` isn't `MERGEABLE`, or `head:` isn't the sha in the merge command.",
    "items": [
      {"see": "fail or pending in the checks", "means": "CI isn't green on this head. Don't merge; say so in chat."},
      {"see": "mergeable: CONFLICTING or UNKNOWN", "means": "GitHub can't merge it yet. The agent restacks or waits, then rewrites this step."},
      {"see": "a different head sha", "means": "Someone pushed since the page was written. The agent rewrites this step."}
    ]
  },
  "expect": {"short": "Every check `pass`, `mergeable: MERGEABLE`, then `Squashed and merged pull request acme/shop#41`."},
  "checks": {
    "stop": [{"re": "\\t(fail|pending)\\t", "label": "a check not green"},
             {"re": "^mergeable: (?!MERGEABLE)", "label": "not mergeable"}],
    "expect": [{"re": "Squashed and merged", "label": "merged"}]
  }
}
```

The `--subject` is the PR title plus ` (#<n>)` and the body is the PR's
description ([git.md](../personal-standards/standards/git.md#merging)
"Merging"). `--match-head-commit` makes a moved head fail rather than
merge unseen code. `| cat` keeps `gh pr checks` to its plain
`<name>\t<state>` lines, which the stop check reads.

The next two shapes come from other plans, not the example's.

**A layer waiting on a restack** (plain chain) is written `pending`:

```json
{"order": 6, "phase": "merge", "title": "Merge #46, the export audit log (squash)", "after": ["M5", "M2"],
 "pending": "Once #41 merges, #46 restacks onto main. The agent writes this command when that lands and its checks are green."}
```

When it lands, the agent writes `cmds`, `stop` and `expect`, bumps
`meta/run.version`, sets the step's `changedIn` and adds a `log` row. In a
run a layer the gate clears never gets a step: the root merges it.

**A merge step, native stack.** One per run of layers the Owner merges
together; merging the top one merges every layer below it. The step names
every PR it includes, its `after` holds each one's review step, and its
check command covers each PR:

```json
{
  "order": 5, "phase": "merge",
  "title": "Merge #44 and #43 below it (native stack, squash)",
  "why": "Merging #44 merges #43 with it. Each lands as its own squash commit.",
  "after": ["M3", "M4"],
  "cmds": ["<checks and mergeable for #43 and #44, as above>", "<the merge of #44>"],
  "expect": {"short": "`main` shows two squash commits, #43's then #44's, each with its PR's title."}
}
```

Write the merge command for a stack layer from what GitHub documents at
build time ([git.md](../personal-standards/standards/git.md#stacked-prs)
"Stacked PRs"). When the docs don't say how a command-line merge treats a
stack layer, the step has no `cmds`: it links the top PR and says to merge
it with squash on GitHub, with the same Stop if and Expect as text.

**By-hand, release and live-check steps** follow `personal-owner-runbook`
as written. A step only the Owner can verify (a device, a real credential)
says what to look at and what counts as passing in `expect`.

## The summary

In a run, the check-in summary's items
([checkin.md](../personal-plan-orchestrate/checkin.md#the-summary) "The
summary") with the page link in place of the walk's count, then:

    Page: https://claude.ai/artifact/<id> (4 decisions to walk, 1 merge, 1 live check)
    Overturned: 1 of 9 logged decisions so far (D6, at S1).
    Oldest waiting: C4, 3 days (queued 2026-12-09).

- **Overturned** counts the Decision log's `reversible` entries, the file
  and its history together, whose walk answer wasn't the root's call. From
  the second sitting on, a count still at zero adds: `None overturned yet:
  check the walk isn't a rubber stamp.`
- **Oldest waiting** is the item or PR that has waited longest: an item
  from the run-branch commit that first added it
  (`git log --reverse --format=%cI -S '### C<n> ' <run branch> -- specs/<topic>.md`),
  a PR from when it went `ready`.

On its own there's no file: the summary is the page link, the PRs in merge
order with one line each on why each waits where it does, and the oldest
PR's age since it was marked ready. No overturned line.
