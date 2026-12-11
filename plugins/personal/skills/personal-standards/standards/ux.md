# UX Standards

Product-level calls on how a product presents itself, the same on every platform and the web. Each platform's own conventions still apply, and native apps mirror each other ([platform-parity.md](platform-parity.md)).

## One Account, One Organization

About 80% of people have one account and one organization, so design for that case first. Several of each stay fully supported, never at the single case's expense. The model behind them is [architecture.md](architecture.md#tenancy).

- **Never ask what the system can work out** — any choice, not only accounts and organizations: a picker, prompt or approval step with one option doesn't appear, and the choice is made. Every spec, screen or flag that adds a choice says how it collapses with one option
- **Keep the place, change what it opens** — the current account and organization show in their usual place on every screen, one or several, so a second one moves nothing. With one, tapping it opens its settings or "Add another"; with several, the switcher
- **Output leaves out the only one** — what a person reads (CLI output, messages) omits an account or organization that is the only one; logs and the [activity log](architecture.md#activity-log) always carry both ids. A CLI keeps the flags that pick one, optional: the flag, then the repo's config, then the last one used
- **Every signed-in account stays signed in** — like Mail: switching is instant, notifications arrive for every account, and "Add account" sits in Settings

## Across Platforms

- **Feedback on one platform applies to all** — a correction to one platform's screen applies to the matching screen on every platform and the web, unless a platform's own conventions differ there. The reply names the platforms it changed and any it left alone, and why

## House UI Conventions

- **Every way out of a modal works** — ×, Cancel, Esc and a click outside each close it
- **The scrim covers the whole window** — sidebar and chrome included, so nothing behind a modal looks live
- **Short action labels** — the noun, with the verb implied: "+ Account", not "+ Connect another account"
- **A lapsed sign-in resumes in place** — when a short console session expires, a sign-in sheet opens over the current screen and keeps the route; it never bounces to a sign-in page
