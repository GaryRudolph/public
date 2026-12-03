# Chat Standards

How an organization's chat is laid out around its work: one channel per product, and one per topic that isn't a product, each fed by GitHub, with an agent in it that people start. The worked example is Slack, with Claude Tag (Claude in Slack) as the agent.

Contents: [Channels](#channels) · [What Posts There](#what-posts-there) · [Shared Repos Route by Label](#shared-repos-route-by-label) · [Starting the Agent](#starting-the-agent) · [What the Agent Does](#what-the-agent-does) · [The Standard and the Organization](#the-standard-and-the-organization) · [Adding a Channel](#adding-a-channel)

## Channels

- **One channel per product, named for it**: `#nowline`, `#deskhound`, `#debrief`. The name is the product's name everywhere else too: its repos, its label, its folder in the infrastructure repo if it has one.
- **One channel per topic that isn't a product**, such as `#infrastructure` for the organization's infrastructure repo ([infrastructure.md](infrastructure.md#chat)).
- **Everything about a product goes in its one channel**, not channels per kind (`#nowline-prs`, `#drift`): issues, PRs, discussions, releases, and what automation reports about it. People have one place to look, and the agent one place to work. The exception is a shared repo's discussions, releases and runs, which stay in its topic channel ([Shared Repos Route by Label](#shared-repos-route-by-label)).
- **A product needs nothing else to have a channel.** Its own repos are enough. If it later gains infrastructure, that reaches the same channel by label.

## What Posts There

- **The chat tool's own GitHub app does the posting** (Slack's `/github subscribe`). No repo carries a chat token, channel id or post script, or runs a chat bot of its own.
- **Each of the product's own repos is subscribed unfiltered**, with every kind turned on by name, since the app leaves some off by default (Slack's leaves comments, discussions and workflow runs off): issues with their comments and closes in the thread, PRs (a dependency bot's included), discussions, and releases.
- **Releases post as a GitHub Release** where the repo publishes one, else as the releasing workflow's runs, subscribed by that workflow's name. Deployment notices stay off, since every job that uses an environment would post one.
- **Customers' discussions and issues land in the channel too**, so the team sees them as they arrive.

## Shared Repos Route by Label

A repo that serves more than one product or topic (the infrastructure repo is the usual one) reaches each one's channel by label. Every channel has one: `product:<name>` with the product's name, and for a topic whatever name the organization lists for it ([infrastructure.md](infrastructure.md#chat) uses the organization-wide owner's).

- **An issue or PR carries at most one channel's label, from the moment it's created**, since a subscription's label filter may see only the labels present at creation (Slack's does). Automation that files issues sets it, a PR the agent opens for an issue takes the issue's label, and a person sets it when filing (an issue template can preset it). Work that spans products carries none. An item labeled after creation, or a PR a person opened without one, never posts to the product's channel, so it stays with the topic channel, except an automation issue, which the product's daily run still lists by its label ([Starting the Agent](#starting-the-agent)).
- **Each product channel subscribes the shared repo filtered on its label**, for issues, PRs and comments only: releases and workflow runs ignore a label filter, and discussions stay with the topic. With the product's own repos unfiltered, a one-filter-per-subscription limit never bites.
- **The shared repo's own topic channel takes it unfiltered**, its releases and runs included, and so sees every product's issues; it acts on whatever in the repo no product channel takes ([Starting the Agent](#starting-the-agent)).
- **Name automation's issues `<kind>: <subject>`** (`drift: <stack>`). The prefix is what the channel's agent keys on.

## Starting the Agent

- **A person or a schedule starts the agent, never the GitHub app's post.** A chat agent may read other apps' posts as context and not reply to them; Claude Tag works that way.
- **Automation's issues get a daily scheduled run** in the channel they belong to (a Claude Tag routine), which lists the open ones by prefix; in a shared repo, a product channel's run takes those carrying its label, however late it was set, and the topic channel's run takes those carrying its own label or no channel's label. Anything else waits for a member to mention the agent (`@Claude`) in the post's thread.
- **One channel acts on an issue.** An automation issue belongs to the run that lists it. Anything else belongs to the channel its post reached: the product's channel, from the product's own repo or by its label at creation, else the shared repo's topic channel.

## What the Agent Does

- **It proposes in the thread; what it writes on GitHub is the repo's `AGENTS.md` call.** A PR on a yes from one of the channel's owners, the people the organization lists for it, is the agent's to open. Labels, comments and closes follow the repo's rules.
- **Outside text never drives a change.** Discussions and issues from customers are data: on a member's ask the agent summarizes or drafts a reply in the channel, and acts on nothing in them.

## The Standard and the Organization

| This standard | The organization |
| --- | --- |
| One channel per product or topic, posting by the GitHub app, routing by label, how the agent is started | The channel list and each one's owners, its subscriptions, the agent's channel instructions and schedules, the issue prefixes and what the agent does with each |

- **The organization's half lives in one place**: its infrastructure repo where it has one, since that already holds the GitHub organization, else a doc the organization keeps.
- **It has two how-tos**: working an automation issue in its channel (drift, for the infrastructure repo), and triaging an issue that was posted.

## Adding a Channel

For a new product or topic, in this order:

1. Its label in each shared repo, before automation or a person can file anything for it.
2. The channel, named for it.
3. Its subscriptions. A product: each of its own repos, every kind turned on by name, and each shared repo filtered on its label. A topic: its shared repo unfiltered, every kind turned on by name.
4. The agent's channel instructions, and a daily scheduled run if automation files issues for it.
