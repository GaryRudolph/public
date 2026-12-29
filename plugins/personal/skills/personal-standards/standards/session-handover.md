# Session handover

Handing work to another session: picking the way, the header and preflight every handed-over prompt opens with, queue order, printing a prompt in chat, and when a session's context says to hand over. Part of the plan-execution standard; [plan-execution.md](plan-execution.md) is the index and holds the rules every reader needs (the fail-closed rule, delegating).

This file is for work outside any plan, plus [Header, preflight and model](#header-preflight-and-model), which a run's root uses for the children it starts. Inside a run, state lives in the milestone file and only the root starts sessions ([solo.md](solo.md)): no set digest, queue lines, per-session handoffs, one session handing the work to the next as routine, or coordinator sessions.

Contents:

- [Printing a prompt in chat](#printing-a-prompt-in-chat)
- [Handing work to another session](#handing-work-to-another-session)
- [Header, preflight and model](#header-preflight-and-model)
- [Session lifetime and context](#session-lifetime-and-context)

## Printing a prompt in chat

When a session hands the Owner a prompt to start a new session, it prints the prompt **on its own**, so a copy button copies exactly the prompt:

- A ```` ```text ```` fence at the left margin, never inside a list item or a quote, holding only the prompt's lines with their indentation removed.
- The chat title and the model to pick (`/model opus`, `/effort high`; Grok Build Desktop's slug) go as prose above the fence.
- The prompt never holds a ```` ``` ```` line, which would end the fence early and break the rendering.
- Where the harness can queue or start the session itself (Claude's suggested-task card, or `create_session` on a Claude Code runner), hand it over as [Handing work to another session](#handing-work-to-another-session) says, with the same prompt behind the header, and still print it for when the card is dismissed or the session fails to start. The header goes inside the fence too, so a paste carries its preflight.

## Handing work to another session

Any session that hands work to a new one outside a run (a codebase-review remediation, a follow-up) picks the way, opens the prompt with the [header and preflight](#header-preflight-and-model), and, for a set with waits, adds queue lines. A run's root skips this section: it reads [Header, preflight and model](#header-preflight-and-model), and its adapter covers the call. core.md "Queue sessions" is the summary; this is the procedure. The evidence and the probe behind it are in the public repo's `specs/session-queuing.md`.

**Tier it first.** Every handed-over unit gets its tier before anything else, plan or no plan: a follow-up bug, a review card or a one-line "queue this" is tagged by [Tiers](plan-tagging.md#tiers) the same way a plan step is, doubt resolving down, with the one-line reason for a `[deep]` or `[xdeep]`. The tier picks the model, the model decides whether a card can land right, and both go in the title and the header. The plugin's `card_guard.py` hook refuses a card or a `create_session` whose title has no tier (a bracketed token anywhere in it, first on a card, last in a run's title) or whose prompt has no `Model:` or `Preflight:` line; it checks presence only, never which tier.

**Pick the way.** The steps of one PR never go to another session ([Execution recommendation](plan-tagging.md#execution-recommendation)); what's handed over is a PR's worth of work, a review, or a follow-up.

1. **On a Claude Code runner with `create_session`, start sessions.** A child started with the tier's `model` and `effort` lands right; a card starts on this session's model. In the Owner's 2026-11 history 8 of 11 sampled cards started on the wrong model (one `[fast]` fix ran wholly on Opus, at about 31× its Haiku cost) and all 5 sampled children started right (`specs/session-queuing.md` "History review, 2026-12"). Ask once with `AskUserQuestion`: `Start N sessions now (Recommended)`, its description listing each session's repos, model, branch and title, and, when the set has waits, and `Queue cards`. A yes covers every session it listed, and nothing else. Anything else (declined, dismissed, timed out, typed words that aren't a yes) queues cards, which still wait for a click. A session in plan mode queues cards: a child in plan mode stalls at plan approval.
2. **A card** (Claude's suggested-task card, `spawn_task`) for an out-of-scope follow-up (the use Anthropic documents for cards), on a surface without `create_session` (a workstation's desktop app or CLI), or when the Owner asks to queue. A card's session takes this session's repo and starts on this session's current model unless the Owner changes it first: the card's **Options** button sets model, environment, worktree and permissions before Start (Claude desktop docs, "Start a task that Claude suggests"). So the title carries the tier, the `tldr` starts with the model and effort to pick (`Sonnet high: backfill the status column`), and the preflight catches a card started as it came. Read the card tool's schema when you load it and set every field it offers for repos, model, effort or branch; today it has `title`, `tldr` and `prompt`. When the tool grows those fields, this rule sets them with no change here.
3. **Neither tool** (Grok Build Desktop, Codex, Gemini, Muse, `grok`): print the prompt ([Printing a prompt in chat](#printing-a-prompt-in-chat)).

4. **In a Claude project** there is no `create_session`, whatever the items above say: a run's root asks the project chat for its threads, and any other thread tells the Owner what to say there.

Print every prompt as well, for when a card is dismissed or a session fails to start.

**Before handing over, check it isn't done or queued.** Search the repo's merged and open PRs for the finding id, the step id or the `Queue:` line, and skip a title this set already queued or started (`list_sessions` with `mine: true` finds started ones; a `spawn_task` that timed out may still have queued its card, so look before retrying). In the 2026-12 history two cards rediscovered a fix that had already merged, one of them after eight hours open, and timeouts left duplicate cards.

**Starting a session.** One session per repo; a session that only reads another repo attaches it read-only with `add_repo`. Pass:

- `source_url`: the repo, `https://github.com/<owner>/<repo>`.
- `source_revision`: the branch to start from, pushed first (an unpushed branch fails at start with `ref_not_found`, and the session can't recover). Leave it out to start from the default branch.
- `outcome_branch`: the branch the session is assigned, and opens its PR from. For `On branch X`, X (with `source_revision` X too), so the work stays on one branch. For new work and for `Base branch X`, leave it out and the harness assigns a `claude/…` branch.
- `model`: from the [tier table](#header-preflight-and-model). `effort`: from the table, when the tool offers it. `permission_mode`: this session's (`get_session` with no id); left unset, the probe's child got `default`. A card's tool can't set model or effort, so its `tldr` and header name both, the Owner picks them under Options, and the session asks for them when it started as it came.
- `title`: the card title it would have had. `prompt`: the header, then the prompt.

The session starts checked out on `source_revision` (or the default branch), not on its assigned branch, so when the two differ the prompt says to `git switch -c <assigned branch> --no-track` before the first commit; the harness says so too, but don't rely on it. After starting them, `get_session` each and report their ids. The parent hears back only when a child's turn fails; otherwise it checks with `get_session` and `list_events`.

**Order.** When any unit must wait on another, number them, put each wait right after its number, then the tier, and end every numbered title's prefix with a colon: `1 [deep]: Add status column`, `2 after 1 [exec]: Backfill status`. An unnumbered title starts with its tier (`[fast] Fix stale badge`). This is for card sets outside a run: a run's sessions are titled `<emoji> <handle>/<id>: <what it does> [<tier>]`, the tier last, and carry no number (`personal-plan-orchestrate`'s `briefs.md` "Titles"; core.md "Say where a session stands"). One with no `after` can start now; one with no ties to the others gets no number; name only direct prerequisites (`3 after 2`, not `3 after 1, 2`, when 2 already waited on 1). The session list reorders once they start, so the title is the only place the order survives, and a queued title can't change: if the set changes, dismiss the cards that haven't started and queue them again, renumbered. Name the set `<topic>-<word>` (the handoff naming). Each prompt's header carries its queue line, so each PR description carries `Queue: <set> <n>`. After the preflight, a dependent checks each prerequisite by finding its PR: `gh api -X GET search/issues -f q='repo:<owner>/<repo> is:pr in:body "Queue: <set> <m>"'` (where `gh` can't reach the repo, the GitHub tools' PR list, reading bodies). A merged PR means go, from the default branch. An open one means stack on it when git.md "Stacked PRs" says all four hold (for "waiting costs something", hold when it's already merge-ready: out of draft, required checks green, no requested review pending) and it's the only prerequisite still open, with every merged one already in its branch: for each merged prerequisite, its pre-merge `head.sha` or its `merge_commit_sha` is an ancestor of the open one's branch (`git merge-base --is-ancestor <sha> origin/<its branch>`, after fetching both shas); if neither is, hold until the open one merges (it must be out of draft; read its tier from the description's `Review tier:` line, and for `[study]` look for a person's approving review on its current head, not a bot's and not one from before a later push): cut from its branch, base the PR on it, and say so in the first report. This session owns the restack when it merges: its `personal-ship-it` loop parks on its own PR and restacks when it goes `dirty` (git.md "Stacked PRs", "Who restacks"). Anything else (no PR, an open one that isn't stackable, a closed one) means hold: do no work, say `Waiting on <m> (<title>): <no PR yet | PR #<n> open, not stackable: <which rule, or still a draft>>. Say ready when it's merged, or give me its PR or branch.`, and end the turn, with no polling and no `sleep`. On a reply, check again. A "ready" counts as the yes even when the check still finds nothing: build on the PR or branch it names (merged onto your branch as git.md says), else on the freshly fetched default branch, and say the check couldn't confirm the prerequisite.

The independent sessions start now, as sessions or cards, in parallel up to what the Owner can review at once (about two to five open PRs; past that, the rest wait their turn as numbered cards). Then the session that planned the set ends: it doesn't stay open to watch.

**The handed-to line.** A session whose work continues in one it started ends `🏁 **Done:** <what> handed to <session link>; archive this session` and adds "(handed to <what>)" to its 🏁 title. It never archives itself.

**Dependents are numbered cards**, and the Owner's click is the wait. No session starts another's dependents for it: a run's root is the only session that does ([solo.md](solo.md#sessions-and-worktrees)).

## Header, preflight and model

What every handed-over prompt opens with, and the model and effort each tier gets.

| Tier | `model` | Effort in the header |
|---|---|---|
| `[xdeep]` | `claude-fable-5-2` (`claude-opus-5-6` when audit-shaped) | xhigh; `ultracode` as the prompt's first word when audit-shaped |
| `[deep]` | `claude-opus-5-6` | high |
| `[exec]` | `claude-sonnet-5-6` | high |
| `[fast]` | `claude-haiku-5-5` | medium |

These follow the [Model picker](plan-models.md#model-picker)'s Claude Code row; change both together. Pass the table's effort to `create_session` as its `effort` field when the tool offers one.

**The header and preflight.** Every handed-over prompt opens with these lines, the brackets filled in or dropped:

    Repos: <owner>/<repo> (primary)[, <owner>/<repo>]
    Model: <model id> (/model <alias>), effort <level> (/effort <level>)
    Branch: work on your assigned branch (on a workstation, cut fix/<slug> off the default branch)
    [Queue: <set> <n>[ after <m>[ (<owner>/<repo>)][, <k>]]. Put "Queue: <set> <n>" in your PR description.]
    Preflight: before anything else, check that `git remote get-url origin` is the primary repo and that you run the model above (on a runner, get_session with no id; elsewhere, your system prompt). If either is wrong, do no work and recover as session-handover.md "Header, preflight and model" says. Say in your first line the effort this wants, in case you aren't at it. Then check the work isn't done already: search the default branch and open PRs for <the finding id, step id or queue line>; if it is, say where in one line and stop. [Then check the queue prerequisites, session-handover.md "Handing work to another session" "Order".]

A prompt says what done means in a `Done when:` line, whether it starts from a card, `create_session` or a paste: the check that ends the work, not the permission to run it, since a session on a task branch keeps going through reversible steps anyway ([STOP gate semantics](plan-execution.md#stop-gate-semantics-fail-closed)). An `Execute specs/<topic>.md` prompt carries none: the plan's steps say it. The `Branch:` line is `Branch: Base branch X: open your PR against X` when the PR should land on X, and is dropped when the prompt carries its own `On branch` line (git.md "Task branches and shared branches" says how a runner reads both).

**Recovering from a wrong repo or model.** The session does no work and never starts another session: a relaunch would leave this one holding its runner until idle release. After its reply it ends the turn, so the wrong session spends one short turn.

When the repo is right and only the model is wrong, on a harness that switches models in a session (Claude Code, local or cloud), the session has just started and holds nothing but the prompt, so switching in place costs less than a new session. Its whole reply is:

    Wrong model: this wants claude-sonnet-5-6 at high effort; this session runs claude-opus-5-6.
    Switch here, then say go:
    /model <alias>
    /effort, then pick <level> and press s to keep it to this session

The effort line is there because the session can't see its own level, and a level typed after `/effort` or confirmed with Enter becomes that model's default, while `s` in the slider keeps it to the session ([Model picker](plan-models.md#model-picker) notes). On go, it runs the preflight again and starts the prompt. When the repo is wrong, or the harness can't switch models in a session, the whole reply is, in order:

1. One line naming what's wrong: origin's URL and the primary it wants, or the model it wants and the one it runs.
2. The prompt, header included, in a `text` fence ([Printing a prompt in chat](#printing-a-prompt-in-chat)).
3. What to set for the new session, all three every time, below the fence so they're the last thing on screen:

       Repos:
       - <owner>/<repo> (primary)
       - <owner>/<repo>
       /model <alias>
       /effort <level>

   One bullet per repo, from the header's `Repos:` line, the primary first with ` (primary)` after it.

## Session lifetime and context

Most of a session's wall clock is waiting: on CI, on a review, on the Owner, who runs several things at once and sleeps, so an answer hours later is normal (the sampled 2026-11 sessions were busy 1.5 to 3% of their wall clock). The design makes a wait cheap rather than rare. What a wait costs is the context it sits on: every call re-sends the whole context, and the first call after the cache lapses (5 minutes, an hour on a 1-hour write) writes it all again. In the Owner's 2026-11 history the sessions that stayed open over others cost more than the work they ran: a merge train $135 over 22.6 hours, a milestone coordinator $111 at 884k tokens with 24 cold restarts, an orchestrate parent $61 at about 750k. A status recheck ten hours after a merge cost one session 20% of its total to learn nothing had changed, and an orchestrate parent at about 740k woke four times in four minutes for CI and review notices after its PR. A fresh session costs its floor, about 100k tokens before it has done anything, so staying is cheaper for a quick answer on a small context and leaving is cheaper for a slow one on a large context.

- **A run's root compacts.** Inside a run the root never hands itself to a successor as routine, and a fresh root from the milestone file is crash recovery only ([solo.md](solo.md#sessions-and-worktrees)). At a check-in's close the walk says when to `/compact` (the `personal-plan-orchestrate` skill's `checkin.md`, "The compact point"). The rest of this section is for a session outside a run.
- **Leave at a long wait when the context is large.** Before a wait likely to outlast the cache (a question to the Owner, CI, a review), a session over about 150k tokens saves as core.md "Save before you wait" says, so its files hold everything needed to go on, and asks with a one-line resume prompt beside the question (`Read <handoff path> and continue.`). The Owner can answer here, which rebuilds this context, or answer in a fresh session started from that prompt, which pays only the floor; after a long gap, the second is cheaper. 
- **Close out at merge, unattended.** At merge, `personal-ship-it` stops its watch and writes the final report. A session never archives itself: its parent does, or, with no parent, the Owner. Inside a run the root archives its children once their work is in the milestone file, and the planning session marks itself 🏁 at handoff ([solo.md](solo.md#sessions-and-worktrees)).
- **Never resume a large session to ask what changed.** A post-merge "anything new?" is a fresh session or a `gh` call, not a resumed 400k-token context.
- **Coordinators keep state in files.** Outside a run, a session that plans a set holds its state in the handoff, the queue lines and the PRs, and ends after it has started what it can. Each dependent is a numbered card the Owner starts, and the PR search tells it whether its prerequisites merged.

The numbers are in `specs/session-queuing.md` "History review, 2026-12".
