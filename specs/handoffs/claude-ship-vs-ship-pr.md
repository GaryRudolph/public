# Claude Ship vs. the ship-it skill I already had

Anthropic launched Claude Ship on November 23. I've been running my own version of the same idea as a Claude Code skill, [`personal-ship-pr`](https://github.com/GaryRudolph/public/blob/main/plugins/personal/skills/personal-ship-pr/SKILL.md), so I read their docs against my skill line by line.

Short version: they landed on the same loop and the same stopping point, they built one piece better than a skill can, and I'm keeping the skill. One caveat up front. This is a read of the documentation, checked against my own files. I haven't put a real PR through it yet, and the test plan is at the bottom.

## What shipped

Two different things share the name.

The hosted agents run against your GitHub org, bill the org by tokens outside the plan's included usage, and need a Team or Enterprise plan:

- Code Review (generally available) reads a PR with several agents, verifies the findings, and posts them inline as Important, Nit or Pre-existing. It never pushes.
- PR Steward (beta) pushes fixes for failing checks, merge conflicts and review comments, from people and from other review bots. It is designed not to approve or merge.
- Claude Approvals (beta) is a check driven by `.claude/approvals.yml`. The file says how many people a path needs and where Claude may post an approving review.

The local commands run in your own terminal, as you, on your own usage. `/ship` opens the PR, runs `/code-review`, then starts a "watch" that fixes failing checks, merges the base branch in on a conflict, and answers reviewers. `/steward` is the watch without the review. Neither exists in a cloud session, which rules out the phone, and both start only from a line you type yourself. The announcement says `/ship` is also rolling out in the desktop app, while the command's own page still says a terminal, so I'm counting the Mac app as unconfirmed until I've typed it there.

## What I had

My skill takes a finished change from draft PR to merge-ready and then stops:

1. Open a draft, with the description written as a review guide (each area tagged `[study]`, `[check]`, `[skim]` or `[skip]`).
2. Run the harness's own `/code-review` at a level set by the PR's tier, and fix CI, while it's still a draft.
3. Mark it ready.
4. Work Copilot's review in rounds until every comment has an outcome: fixed, declined with the reason, or deferred. Three fix rounds at most.
5. Report a tally, park, and watch for conflicts until I merge.

It triggers on "ship it", "make it so" and "punch it, Chewie". Anthropic went with `/ship`, which will be easier to explain to an auditor.

## Side by side

| | My skill | `/ship` and `/steward` | Hosted agents |
| --- | --- | --- | --- |
| Opens the PR | As a draft, with my template and review guide | Ready for review, no template | No |
| Claude's review | `/code-review` in the draft, level from the tier, skipped for a `[skim]` PR | `/code-review`, `high` unless you pass a level | Code Review at Quick, Standard or Deep. Skips drafts unless asked |
| Fixes CI and conflicts | Yes, only what the change broke | Yes | PR Steward |
| Works other bots' comments | Copilot, every finding gets an outcome | Only bots you name (`/steward +botname`) | Bugs and lint findings from other bots |
| Stopping rule | Three fix rounds | Seven days, or you stop it | Spend caps |
| Asks me | Contract, design and security calls | Picks an approach itself | Picks an approach itself |
| Approves | Never | Blocked by the harness | Claude Approvals, where the policy says so |
| Merges | Never | Blocked while Claude acts unprompted | Left to branch rules |
| Runs where | Terminal and cloud sessions | Terminal; desktop app per the announcement | Anthropic's cloud |
| The record | A tally, a status line, one notification | Session output | Progress comments on the PR |

## Where it agrees with me

The human merges. `/ship`'s last step is "merge it yourself", and Steward is "designed not to approve or merge". That was the line I drew, and it's the one I was least sure a vendor would keep.

Use the review the harness already has. `/ship` calls `/code-review` instead of inventing a reviewer, and takes an effort level. My skill does the same and picks the level from the tier.

Merge the base in once the PR is open. Both of us avoid a rebase after review has started, for the same reason: it orphans the threads.

Optional findings don't earn a push. Steward replies to Code Review's optional findings and resolves them without pushing. My rule reads "a nit never starts a push on its own". Same for design-level feedback: reply, don't commit.

Repo instructions live in a file in the repo. Theirs is `.claude/skills/steward/SKILL.md`, read by the hosted agent and the local watch alike.

Start by observing. Approvals has an observe mode that reports what the policy would have decided. Every tool I've written that changes a repo has a dry run first, for the same reason.

## Where it disagrees with me

Draft first. `/ship` opens the PR ready for review and skips the repo's template; the docs say to open the PR yourself if you want either. I open drafts on purpose. Claude's review and the CI fixes happen before Copilot is ever requested, so Copilot reviews the finished change once instead of my rough draft plus three fix pushes. I'm keeping mine.

Asking. Steward's default is to pick an approach and not ask which to take. My skill exits to me on anything that changes a contract or a design, and on every security finding. Keeping mine.

A stopping rule. A review bot finds something new on every push, forever. I cap the loop at three fix rounds and report what's still open. Their caps are dollars and days. Dollars are the right cap for an org and the wrong one for knowing when a PR has stopped converging.

A bot that approves. I wrote "an agent's review is a sensor, not a verdict" in my standards, and then let Copilot's approval satisfy the one required approval on my repos so a solo author can merge. Claude Approvals is the more honest form of what I did: per path, in a reviewed file, with an observe mode. Mine is one switch for every path. On this one they're right and I was cutting a corner.

The record. My loop ends with a tally (`Copilot: 3 fixed, 1 declined (why), 1 deferred`) and a status line, because I'm usually driving several PRs. Steward leaves progress comments per push. I'd miss the tally.

## What they built that a skill can't

Enforcement. During a watch, while Claude acts without a message from me, Claude Code itself blocks the commands that merge, approve, turn on auto-merge or force-push, limits `gh` and `git` to a short list, and refuses web fetches and connectors. My skill says "never merges" in prose, and prose is a request. The docs are candid that the fence has gaps (anything my branch rules let me merge alone, the watch could too), which is the right framing: branch rules are the gate, the fence is a seatbelt.

No session to keep alive. Hosted Steward keeps a PR green while nothing of mine is running. My skill parks a session with a check-in every two hours for up to a day to catch a conflict from someone else's merge. That's the part I rebuilt because the harness lacked it, and now it doesn't.

## What I'm changing

I have a standing rule: use the harness, don't rebuild it. A skill adds only the order, the gates, the level and the record. Held to that rule, the skill gets smaller and stays.

- On a workstation, the wait-and-fix loop after "ready" goes to `/steward <pr> +<copilot's bot login>`. I have to type it, since a skill can't start it. My polling script stays for the sessions where a watch won't start: bypass-permissions mode, background sessions, Remote Control, and every cloud session.
- In cloud sessions, which is where most of my PRs come from, nothing changes. `/ship` isn't there.
- One driver per PR. Steward and a session's own loop both want the PR's events, and only one gets them. The skill will check for the `claude-pr-steward-watching` label before it subscribes, and put `<!-- claude-pr-steward-disable -->` in the description when the session is driving.
- My triage rules move into each repo's `.claude/skills/steward/SKILL.md`: fix what happens in real use, decline hypotheticals in one line, one push per round, reply on every thread, never touch the files the repo protects. That one file then steers the hosted agent, the local watch, and my skill.
- I won't run a bare `/ship` in my own repos. It skips the draft, the template and the review guide, and it runs its own commit and PR commands outside my hooks.

What stays mine: draft first, the review guide and tiers, the level picked from the tier, the round cap, the exits that ask me, the tally.

## Copilot stays

Copilot at its lighter setting still catches things after Claude's review has run, and I think the reason is simple: it's a different model reading with different instructions. A fresh Claude context reviewing Claude's code shares Claude's blind spots. So the split holds. Claude's review goes deep, once, in the draft. Copilot reads the finished change on every push, and its approval is what satisfies my one required approval.

Claude Ship adds a fixer to that loop, and two things need care. Steward works another bot's bugs and lint findings by its own judgment, so my comment labels (`blocking:`, `suggestion:`, `nit:`) mean nothing to it until the steward file explains them. And the local watch ignores Copilot entirely unless I name its bot.

What I won't do is swap Copilot for hosted Code Review. Then Claude writes the change, reviews it, fixes it and, with Approvals, approves it. If I turn hosted Code Review on at all, it's once per PR at Quick, as the input Approvals reads, with Copilot still requested on every push.

## Repos with rules for agents

One of my repos is infrastructure, and its `AGENTS.md` lists what an agent may never do without my explicit yes in that session: apply, merge, approve, add labels, mark a PR ready, edit the workflows, the guards or the agent rules themselves.

Hosted agents change the question, because there is no session for me to say yes in. Steward starts in auto mode and a permission request is simply denied. So every "ask me first" rule becomes "never" for it, and the repo's steward file has to say so in those words. Three other things I had to think through:

- Steward's fix for a red check can be to edit the check. In an infrastructure repo the checks are the guards. Protected paths need a rule that asks for a person, in a rule that reads no classifier.
- Neither Code Review nor an Approvals condition can read CI output. A Terraform plan is CI output. Claude can approve a diff there; it cannot approve what the diff will do. Where merge means apply, Claude comments and a person approves.
- Approvals counts the PR's author toward a seat. My agents open PRs as me, so `seats: 1` is met before anyone has looked. The docs' fix is a seat that excludes authors, which needs a second person I don't have.

The order I'd turn things on in that repo: Code Review first (read-only, it can't push), Approvals in observe mode with Claude commenting everywhere, Steward last and on Manual, if at all.

## How I'm going to test it

Local, ten minutes, no admin. Check versions first: Claude Code 2.1.331 or later, `gh` 2.63, git 2.38.

```fish
claude --version; gh --version; git --version
```

Then, in a second clone of a private scratch repo, in auto mode, make a small change and type `/ship low`. While it runs: `/ship terms` prints what the watch may do, `/tasks` shows the watch as a scheduled task, `/ship stop` ends it. Then open a draft the way my skill does and type `/steward <number> +<copilot's bot login>` to see whether it honors a draft, my template and Copilot's labels. What I'm watching for: whether my plugin's hooks stop a watch from starting, and whether its commits carry my attribution trailer.

Hosted, as an org Owner, at Organization settings > Claude Ship, one repo, one agent at a time, in the order the docs give:

1. Code Review, Manual, Quick, with a monthly spend limit set first. Comment `@claude review` on one PR.
2. PR Steward on Manual, limited to my own login, with a monthly limit and a per-PR cap. It has no limit until you set one. GitHub should dismiss stale approvals on push before this goes on. Comment `@claude steward` on a PR with a deliberately failing test.
3. Approvals in observe mode: merge a `.claude/approvals.yml` with `mode: observe`, open a second PR, and read what the check says it would have decided. Observe mode is billed.

Turn them off in the reverse order, Approvals first, because a policy can start billed reviews with Code Review off.

## Sources

- [Introducing Claude Ship](https://claude.com/resources/articles/introducing-claude-ship)
- [Claude Ship](https://code.claude.com/docs/en/claude-ship)
- [`/ship` and `/steward`](https://code.claude.com/docs/en/ship-command) and their [troubleshooting page](https://code.claude.com/docs/en/ship-command-troubleshooting)
- [Code Review](https://code.claude.com/docs/en/code-review), [customizing it](https://code.claude.com/docs/en/code-review-customize), [costs](https://code.claude.com/docs/en/code-review-costs)
- [PR Steward](https://code.claude.com/docs/en/pr-steward), [working with it on a PR](https://code.claude.com/docs/en/pr-steward-pull-requests), [setup](https://code.claude.com/docs/en/pr-steward-setup), [what it can access](https://code.claude.com/docs/en/pr-steward-security)
- [Claude Approvals](https://code.claude.com/docs/en/approvals), [setup](https://code.claude.com/docs/en/approvals-setup), [policy file](https://code.claude.com/docs/en/approvals-policy), [classifiers](https://code.claude.com/docs/en/approvals-classifiers), [GitHub rules](https://code.claude.com/docs/en/approvals-github-rules)
- [Help Net Security's coverage](https://www.helpnetsecurity.com/2026/11/24/anthropic-claude-ship-beta/)
- My skill: [`personal-ship-pr`](https://github.com/GaryRudolph/public/blob/main/plugins/personal/skills/personal-ship-pr/SKILL.md)
