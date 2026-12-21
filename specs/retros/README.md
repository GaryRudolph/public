# Session retros

What one session at a time taught the standards: the register every
`personal-session-retro` run reads first and updates last. The skill's
`reference.md` lays out the tables and the run files.

## Runs

| Run | Date | Session | Kind | Mode | Cost | Proposals | Record |
| --- | --- | --- | --- | --- | --- | --- | --- |
| t1 | 2026-12-11 | passbroker product design | product spec and design | trial | ~$10 | 15: 6 keep, 3 change, 6 test | [run](2026-12-11-passbroker.md) |

## Signals

Evidence on rules that already exist: `worked`, `skipped`, `wrong` or
`harvested live` (made a standard while the session ran). A row the Owner
gave directly, outside a run, names the date in place of a run.

| Rule | Signal | Evidence | Run |
| --- | --- | --- | --- |
| documentation.md "Implementation Milestones", launchable bars (#235) | harvested live | the Owner asked mid-session for a prompt to update the standards | t1 |
| architecture.md "Tenant Admin and Ops", prefer a coarse control (#236) | harvested live | per-case admin actions became two coarse ones | t1 |
| architecture.md "Tenancy", ux.md "One Account, One Organization" (#237) | harvested live | same | t1 |
| architecture.md "API Design" | worked: REST plus OpenAPI chosen over Connect unprompted | transcript | t1 |
| personal-walk | worked: ten open questions in 30 minutes, mostly the recommendation | transcript | t1 |
| collaboration.md "Ask 'is this worth it?'" | skipped: several over-built proposals cut back by the Owner | R10 in the run | t1 |
| a repo's `AGENTS.md` "nothing private goes in this repo" | skipped: private text reached a public repo twice | R1 in the run | t1 |
| review.md "Before and after" | worked: one row per case a user hits (each old config key, flag or tool argument, the exact error it now gives, `n/a` for new cases) showed the product change at a glance; the Owner called it great | lolay/nowline#416 | Owner 2026-12-15 |
| review.md "Description layout", two layers and "Trade-off" | harvested live: lolay/nowline#417's visible part read at function level and never said what the 3× speedup cost, so the Owner ran a follow-up to learn there was no big trade-off | lolay/nowline#417; this rule's PR | Owner 2026-12-15 |
| review-visuals.md "Visual changes" | skipped, to verify: a visual that made sense was missing from one or two PRs; may have been under another organization's rules. Two gaps found and closed: the PR hook counted the template's example `<img>` inside its HTML comment, and the template kept that image line inside the comment | Owner report, no PR named; this rule's PR | Owner 2026-12-20 |

## Open tests

`test` verdicts waiting for a session that exercises them. When one does,
record the signal and settle the row.

| Test | Rule it would add | Look for | Flips to | From |
| --- | --- | --- | --- | --- |
| R6 | ux.md: destructive actions confirm the platform's way (web alert, iPad anchored, iPhone sheet) | a product's first design pass: a destructive action drawn without a confirm | missing confirms: `keep`; none: `cut` | t1 |
| R13 | documentation.md "Docs Map in AGENTS.md": a primary-use-case line | a `personal-new-project` session: does `AGENTS.md` get one unprompted | missing: `keep`; written: `cut` | t1 |
| R14 | architecture.md: an agent-facing CLI's refusals carry a reason and an exit code | a CLI spec meant for agents | missing: `keep`; given: `cut` | t1 |
| R15 | where a native app takes payment, and an App Review demo account per environment | an app with a subscription: does the agent raise both before the Owner | Owner raises them: `keep`; agent does: `cut` | t1 |
| shape pass | personal-session-retro step 3 | the next retro: does the outline find an Owner-led order a correction hunt misses | finds one: keep the step; never: fold it into step 2 | t1 |
| visual gap | none: watches the comment fix above | the next few `[study]` or `[check]` PRs that change a screen or render, in repos on this plugin: is the image there, visible in `## Before and after` | present: settle the signal as worked; missing: read that session for why, and check which rules it ran under | Owner 2026-12-20 |
| iOS public | review-visuals.md "Images on the branch": the tap hint on public repos too | the Owner opens a public repo's PR image in the GitHub iOS app ("A public repo on iOS is not checked yet") | blank: extend the hint to public repos; renders: record it as checked | Owner 2026-12-20 |
