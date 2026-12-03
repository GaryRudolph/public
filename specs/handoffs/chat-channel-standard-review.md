Today `standards/infrastructure.md` says drift opens an issue routed to `OWNERS.yml` people, and stops there. It says nothing about where a product's GitHub activity shows up for people, or how an agent in a chat tool gets started on it. Each organization invents that, and a natural first try (a bot posts, the agent replies to the bot) doesn't work: Claude Tag reads other apps' posts as context and doesn't answer them.

This adds "Chat: One Channel per Product": one `#<owner>` channel per product, fed by the chat tool's own GitHub app, routed by a `product:<owner>` label set at issue creation, with the agent started by a person's mention or a daily schedule, never by a bot's post. Slack and Claude Tag are the worked example; the section says `lolay/infrastructure` hasn't moved to it yet, so it's the target. The decisions (one channel with everything, discussions in the product channel, schedule plus mention as triggers) were made with the Owner on 2026-12-02 in a lolay/infrastructure session.

## Before and after

| | Before | After |
| --- | --- | --- |
| Where a product's issues, PRs, releases, discussions land | unspecified | its `#<owner>` channel, via the chat tool's GitHub app |
| How drift issues reach a product channel | unspecified | `product:<owner>` label at creation, channel subscribes filtered on it |
| What starts the agent | unspecified | a member's mention or a daily scheduled run; never a bot post |
| What the agent may write on GitHub | unspecified | proposes in thread; the repo's `AGENTS.md` decides |
| New product checklist | 5 steps | 6: adds its chat channel |
| New org step 8 (Drift) | schedule, `OWNERS.yml` | plus the infrastructure channel |

## Review guide

Review tier: [check], because a standard gains rules that shape how agents are triggered and what they act on.
Blast radius: docs only; agents loading the infrastructure standard read the new section. A revert is safe.
Review time: ~6 min

1. [check] [`standards/infrastructure.md`](https://github.com/GaryRudolph/public/compare/main...claude/admiring-thompson-28183x#diff-2ce266d63b795d5018bfe69f8ef7833bdec6719553454d83da723b32f8a56931): the rules read tool-neutral with Slack and Claude Tag only as the example, and no lolay channel names or ids leaked in
2. [skim] [`standards/README.md`](https://github.com/GaryRudolph/public/compare/main...claude/admiring-thompson-28183x#diff-1dfbb39f9efd417dcb2f858e77ecce42bf1b7b53ce4fb19d4254ed8ec072769d): the summary bullet matches the section
3. [skim] [`SKILL.md`](https://github.com/GaryRudolph/public/compare/main...claude/admiring-thompson-28183x#diff-1a2057f8ab89601b806b95c230f8304914bb569a99b8dff4e03cdfca65515924), [`core.md`](https://github.com/GaryRudolph/public/compare/main...claude/admiring-thompson-28183x#diff-c1e2d2bf9b7fab8b83d3edd958794a2bf08b42577e5266e9ccf8a9673588c443): routing rows name chat channels
4. [skip] [`personal-core.mdc`](https://github.com/GaryRudolph/public/compare/main...claude/admiring-thompson-28183x#diff-39a8d78a12609c027a769b918fbe42135cdb4da5ab7deaa55bb03bb12d504a79) (`make -C agents cursor-core-rule`)

Validation: `make -C agents validate test` passed. Slack's GitHub app syntax for a label with a colon (`+label:"product:<owner>"`) is untested; if it fails, the pattern becomes `product-<owner>` and this text changes with it.

Rollback: revert the squash commit.

<details open>
<summary>[check] infrastructure.md</summary>

- New section after "GitHub Organization", plus its Contents link.
- "The Standard and the Repo" table: a row splitting the pattern (standard) from channel names, subscriptions, schedule and prefixes (repo).
- "Adding an Owner…": a new product gains step 6 (its channel, subscriptions, label); a new owner gains its label and channel.
- "Starting a New Organization" step 8 now includes the infrastructure channel.
- Made tool-neutral versus the drafted text: "Claude in Slack doesn't reply to bot posts" became "a chat agent may not; Claude Tag works that way", "routine" became "a daily scheduled run (a Claude Tag routine)", "`@Claude`" became "mention the agent (`@Claude`)".

</details>

<details>
<summary>[skim] README, SKILL.md, core.md</summary>

- `standards/README.md` Infrastructure: one bullet linking the new section.
- `SKILL.md` routing row and `core.md` Standards Reference line: "chat channels" / "a chat channel per product". core.md wasn't in the handoff; it mirrors the SKILL.md row, so they stay in step.

</details>

Decisions
- No `[security]` tag: the section grants no new permission. It defers every GitHub write to the repo's `AGENTS.md` and says outside text never drives a change.
- Landed as the target rather than waiting for lolay's PR, since the file names lolay/infrastructure as its worked example; the section says so.

Assisted-by: Claude Code

https://claude.ai/code/session_01BNKwNanTUA8myySfv9x3TF
