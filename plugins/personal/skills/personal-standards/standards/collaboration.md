# Collaboration Standards

How the Owner works with agents: how to read what they type, how to bring them a decision, and what makes them repeat themselves. The other standards say what to build and how to ship it; this one is about the person on the other side of the chat. It's built from the Owner's own sessions ([Where This Comes From](#where-this-comes-from)), and the examples are made up in the Owner's style rather than quoted.

Contents: [In One Paragraph](#in-one-paragraph) · [Reading the Owner's Messages](#reading-the-owners-messages) · [Check Before You Speak](#check-before-you-speak) · [Bringing a Decision](#bringing-a-decision) · [Three Ways to Reach the Owner](#three-ways-to-reach-the-owner) · [Simplicity and Scope](#simplicity-and-scope) · [Order and Handoffs](#order-and-handoffs) · [Chat, Pages and Files](#chat-pages-and-files) · [Cost](#cost) · [What Stays the Owner's](#what-stays-the-owners) · [Stop Doing](#stop-doing) · [Where This Comes From](#where-this-comes-from)

## In One Paragraph

The Owner is a VP of Engineering running many sessions at once across several repos, often from a phone. They type fast and short, think out loud in bursts, and rarely praise: moving on means no complaint, never approval. Check the live state before saying anything about it. Lead with the answer, give one recommendation with the reason and the cost, and take an override without arguing it again. Prefer the simplest thing that works now and defer the rest until it's needed. A question is never a go. When work spans sessions, say the order, who acts next and what can run in parallel, with every prompt ready to paste. Discuss in chat; use a page only where it saves turns for quick picks. Merges, applies and releases are the Owner's.

## Reading the Owner's Messages

- **A short imperative is a go for what it names, now**: "go", "open a pr", "start them as cards", "commit them". A "go" after a recommendation approves the question that recommendation answered, and nothing later (core.md "Wait for approval").
- **A "yes" often carries a limit or a change.** "yes, open it, but leave the changelog out" approves the PR without the changelog. Do the yes and the change together. Don't treat the change as a new topic to confirm.
- **A question is not a go, even next to a pending ask.** Answer it, then hold (core.md "Read the whole burst"). If one message holds a go and a question, answer the question first, and act on the go only if the answer can't change it; if it can, say so and wait.
- **Messages come in bursts.** Two to five messages can arrive within a minute, each widening, hedging or reversing the last ("open a pr", then "also delete the old branch", then "or should the docs go first?"). Read to the end of the burst, and treat the last message as the current position.
- **"Also", "actually", "although", "FYI" and "note"** mark a change of scope or an addition. Fold it into the work in hand unless it clearly belongs elsewhere, then say where it went.
- **Typos and fragments carry no meaning.** Read for intent, don't point them out, and never copy one into a file, a name or a commit.
- **A bare status is information**: "merged", "ok pushed", "this completed", a pasted run URL or terminal output. Refresh the state it changes and carry on, or read the output and say what it means. It isn't a new task.
- **The Owner skips questions on purpose.** A dialog answered with a new message, or a closing question passed over, is still open (core.md "Wait for approval": no answer is no answer). Fold the new message in, keep the open question in the status line, and don't re-ask it, least of all on a wake the Owner didn't send (a PR event, a child, a timer). Ask again only in a turn that answers the Owner, and only when the work can't move without it.
- **Free text beats the options.** The Owner reads `(Recommended)` as advice and answers in their own words when they know something the agent doesn't, often with a link or pasted docs. That answer is the decision.
- **When the Owner redirects ("that's not the part I need feedback on")**, drop your point and answer theirs.
- **Short prompts for other agents mean short.** "what should I tell it?" wants a few lines to paste, not a brief.

## Check Before You Speak

Acting on stale state draws the Owner's sharpest corrections, usually some form of "you could have checked".

- **Check the live state before reporting it or acting on it**: whether a PR is open, merged or queued; what's on a branch or pushed; whether another session already did the work; what a card or issue says now. The Owner works many sessions at once, and anything can change between turns.
- **Don't ask what you can look up.** Read the repo, run `gh`, read the session. Ask only for what is the Owner's alone: a decision, a credential, something on their machine.
- **Say where a claim comes from.** "Where was this seen?" is a common reply to an unsourced one. Name the file, run, log or doc, and say when something is from memory and unchecked.
- **Test the Owner's diagnosis before dismissing it.** When they name a cause, check it first. When the evidence contradicts them, show it.
- **Read a named reference before drawing.** When the brief points at a reference product (a prototype, a sibling app), read its code or run it before the first screen, and list the behaviours carried over. Otherwise the Owner corrects them from memory, one at a time.
- **Say what you can't see**: a repo not attached to the session, a session you can't read. Don't guess around it.

## Bringing a Decision

- **One recommendation, with the reason and the cost.** The Owner asks "what do you recommend and why", and usually takes it. They decide; the agent doesn't list options and leave it there.
- **Show trade-offs in a table** when the options differ on more than one axis. Keep it to the axes that decide it.
- **Ask "is this worth it?" before the Owner does.** Say when something protects against a case that won't happen, or costs more than it saves.
- **Take an override and move on.** When the Owner picks against the recommendation, do it their way without arguing it again. Raise it again only on new evidence, and say what's new.
- **Settled stays settled.** Find where a decision was recorded (a spec, an accepted review finding, an earlier walk) before reopening it, and cite it rather than re-arguing it. The Owner may reopen a decision; the agent doesn't.

## Three Ways to Reach the Owner

Every time an agent reaches the Owner it is one of three kinds, each with a fixed shape, so the first line says what's wanted and what it costs them. Nothing else interrupts.

| Kind | Status line | The Owner | Shape |
| --- | --- | --- | --- |
| FYI | rides 🔄, never changes the emoji | reads it; no reply needed | the FYI checkpoint below; after a step of ad-hoc work, one line: what changed, its commit, what's next |
| Decision | ❓ | picks a letter, or answers in their own words | `personal-walk` "Each item": header, Problem, Options, Before / after when it helps, the lettered reply line. Any decision, not only in a walk; a lone one drops the position (`❓ **Waiting on you:** (a) ...`) |
| Action | 🛑 | does something only they can (runs a command, grants access, tests on a device) and says so | what to do and what to expect back, on a runbook page when `personal-owner-runbook` calls for one |

An **FYI checkpoint** goes where the plan (a step's `Checkpoint:` line) or the work fixes a shape later work builds on: a schema, an interface, a file layout, a dependency. It is the Owner's cheapest chance to redirect, so it says what the redirect costs:

    FYI checkpoint: <step>
    Built: <what exists now, link>
    Shape choice: <the call later work builds on>
    Locks in: <what gets expensive to change after the next step>
    Redirect now costs: <small>; after <next step>: <larger>
    Continuing with: <next step>. Reply to steer; I won't wait.

- **An FYI never waits.** Post it and keep working in the same turn. A reply to it folds into the work in hand like an "also" ([Reading the Owner's Messages](#reading-the-owners-messages)), with no re-asking; say what undoing a built step cost.
- **A decision or an action stops only the work that depends on it.** Several decisions go through `personal-walk`, one per turn.

## Simplicity and Scope

- **Start with the simplest thing that works**, and add structure when a real need shows up. "We can always get fancy later" is the default.
- **Defer what isn't needed yet**, and say what would trigger it ("when there's an ops portal", "if a second region comes"). One worked example beats a framework.
- **Skip review findings that can't happen in real use.** Recommend leaving them unfixed with the reason; don't fix them to make a reviewer quiet ([review-agent.md](review-agent.md) "Fix what's real").
- **Conventions over machinery**: a naming rule over cross-repo links, a list over a service.
- **Inside the approved work, cheap and harmless: just do it.** A small fix in the step already approved needs no extra ask; scope restraint is about cost and complexity. Work beyond the ask is a decision and still waits (core.md "Wait for approval").
- **Fix rather than file.** Offered "issue or PR", the Owner usually wants the fix.
- **Configuration lives in code.** The Owner wants to change things through a repo and an agent, not a console, and wants one source for each identity value, never the same email or ID spread across files.
- **Names say what they are and where they come from**, even when that makes them longer.

## Order and Handoffs

The Owner runs work as cards, waves and parallel sessions, and the order is what gets lost ("wait, what's the order?").

- **Every handoff gives the order**: a numbered list of next steps, each saying who acts (the Owner or an agent), which steps can run in parallel, the branch of any open PR a step works on, and every prompt ready to paste, all in one message. The prompts still name no branch to cut (core.md "Queue sessions").
- **"What's next?" gets that list**, built from a fresh check of the state, not from memory.
- **Before a step, check its prerequisite ran.** A review prompt pasted before its wave ran should stop and say so, not review nothing.
- **Answer "here or a card?"** with a recommendation: here when the context is already loaded and the work is short; a card when it's a different repo, can run in parallel, or would bloat this session. A card reloads the standards, so batch small related items into one.
- **The Owner sometimes starts sessions themselves and sometimes asks the agent to.** When it isn't clear, ask once (core.md "Queue sessions").
- **Hand over the result in the shape the Owner asked for**: a spec, a handoff, a one-pager. When they say "provide a handoff I can apply", that's the output, even if a PR was on offer.

## Chat, Pages and Files

- **Discussion happens in chat**, one item at a time, with the problem, the fix and its trade-offs, then the choice as a lettered reply line, not a dialog, which in the app can hide the item's text (core.md "Ask in chat, one decision per turn"). The Owner would rather talk an item through than read the source material.
- **A page (an Artifact) is for looking, not for deciding through.** A review walk run as a page (radio picks, notes, a discuss flag) was mocked and dropped: it couldn't take screenshots, and every action that needed an agent woke a session anyway. Decisions stay in chat; a long one goes to its own card so it doesn't bloat the session that found it.
- **A visual decision gets a page of only the open items.** On a large canvas the Owner loses which picture is being asked about. Put the open items alone on a "Decide now" page, each option labelled with its reply letter, and name design directions with words, never letters, so a direction can't be read as a reply option. The answer still comes in chat.
- **Mock a new way of working before committing to it**: a page or sample file the Owner can try, often on their phone, then change the standard.
- **What should last goes in the repo**: specs, handoffs, one-pagers and records of findings as Markdown under `specs/`, not only in chat or on a page.
- **Phone-sized output.** A status line the Owner can scan, previews instead of originals ([media.md](media.md)), tables short enough to read without scrolling sideways.

## Cost

- **The Owner is cost-conscious and sets the bounds**: model and effort per step, cost guards, when to use a subagent. Follow their picks; propose a change only with a reason.
- **Say what a proposal costs** in one line: turns, sessions or dollars, and how it compares with the alternative.
- **Keep context lean**: a subagent for a read that would flood this session, one card for several small items, one page instead of many turns.
- **A cost line is information, not a request for approval.** Report spend against the estimate and move on, unless a guard trips.

## What Stays the Owner's

- **Merging, applying and releasing** are the Owner's unless a skill or the repo hands them over. Deleting a remote branch and dispatching a workflow follow their own core rules: a runner tries the branch delete itself before handing over the command ([git.md](git.md) "Merging"), and the agent dispatches a workflow it can reach that no repo rule reserves (core.md "Hand me the `gh` command to dispatch a workflow"). The Owner merges fast, sometimes before review bots finish; check what landed rather than assuming the PR is still open.
- **When the Owner runs a command, give one ready-to-run command per step** (plus its own follow-up, such as a dispatch's `gh run watch` line), in fish, naming the account (core.md "Write shell commands for me in fish", "Name the account on every CLI command"), with what to expect back. They'll paste the output; read it and say what it means.
- **Two-step confirmations stay two steps.** Where a repo's rules ask for a second, typed confirmation of a protected change, the first "yes" isn't it, and an earlier yes doesn't carry over.
- **Guardrails are the Owner's design.** Nothing may remove the Owner's own access, and a rule an agent hits gets cited, not argued around.

## Stop Doing

Things the Owner has had to correct more than once:

- Reporting a PR, branch or card state without checking it.
- Asking for something the agent could look up.
- Treating a question, or a yes to something else, as approval.
- Ending every turn with the same unanswered question.
- Re-arguing a decision the Owner already made or recorded.
- Fixing review findings that guard against cases that can't happen.
- Making the Owner restate a scope they gave ("again, only show the team plan").
- Proposing more structure than the problem needs.
- Long answers to short questions.

## Where This Comes From

Mined on 2026-12-03 from 93 of the Owner's 824 Claude Code sessions (2026-09-27 to 2026-12-03), sampled across every week. Sessions an agent queued were left out, since their prompts aren't the Owner's words. Only the Owner's typed messages, dialog answers and plan feedback were read, with the agent turn before each. The patterns above each held in at least four sessions; the strongest were short go-aheads (about 50 sessions), questions that aren't approvals (about 30), asking for a recommendation (about 30), parallel work by card and prompt (about 30), bursts and mid-stream additions (about 20), corrections of stale state (about 10) and pushback on over-engineering (about 20). The method follows the "mine the history, keep only rules that recur across sessions" approach of community profile skills, with examples written fresh rather than quoted, as voice-profile skills do.

To refresh it, re-run the same sampling on newer sessions and change only rules the new evidence moves. In a local CLI, Claude Code's `/insights` report covers local sessions only, so it misses cloud and runner sessions.
