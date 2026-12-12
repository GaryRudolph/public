# t1: passbroker product design (trial)

- Session: `session_01BNKwNXJ7ZwTa6ddgsMv6Vp`, "Passbroker product roadmap", 2026-12-09 05:56 to 2026-12-10 22:25 UTC, about $285
- Kind: product spec and design
- Mode: trial, a plain prompt before `personal-session-retro` existed, run blind (the Owner held back their own takeaways to score it against). It read the whole transcript, so it was closer to full than standard
- Cost: about $10 (its session's totals; it estimated $7)
- Retro session: `session_01BNKwNYy9bbP1wj8HQei1g9`; the Owner's answers were taken in `session_01BNKwNbf6jTug17iU5kDkJR`

Evidence read: all 146 transcript pages (about 230 Owner messages, each with the
agent turn before it), the commit history of the four outcome branches, the PR
descriptions of `lolay/passbroker-commercial#1` and `GaryRudolph/notes#47`, the
three published artifacts and their comment threads (none), and the standards PRs
merged in the session's window (#233 to #237). Event ids below are transcript
event uuids, shortened to 8 characters. Being in a public repo, this file names no
private address or private contract, R1's own lesson.

## Shape

The trial had no shape pass, and missed the session's main lesson: the order the Owner led it in, which never needed a correction. The Owner's own account, held back to score the trial:

1. Rough framing: business, product and architecture scope, constraints, platforms.
2. Product specs done with the UI: the icon, colors and layout or chrome first, with alternatives per platform; then screen by screen on the platform with the largest footprint (often web or iOS), sometimes use case by use case; then across the other platforms, with samples only for secondary form factors.
3. APIs, driven by the screens but shaped by the domain, not by screens (a screen may make batching a requirement).
4. A buildability review: every screen connects to an API, and no screen needs too many serial calls (parallel fill-ins, like images or row details, are fine).
5. The design and the domain or data model, finalized.
6. Planning: milestones by the launchable bars, with a punchlist of the backend each screen needs.

It found pieces of it: feedback carried across platforms (R2) and the unwritten screen-to-API map (project item 6). A proposal to make this order a skill was scored in the parent session and waits for the Owner.

## Headline

The Owner already harvested this session's biggest lessons while it ran: launchable
bars (#235), coarse admin controls (#236) and tenancy plus one account, one org
(#237, which also wrote "each platform's own conventions" into `ux.md`) all came
out of it within hours (`effe96dc`: "can you propose a prompt to give to another
agent to update them?"). What's left is smaller. The two strongest items came from
the artifacts and git history, not the transcript: private text leaking into the
public repo, and published copies drifting from the specs.

## MVB

    R1 keep (as a check) · security.md, new "Public repos" section + a pre-push/PR guard · goal 2; prose already failed twice, exposure is permanent
    R2 keep · ux.md, new bullet "Feedback on one platform applies to all" · goal 1; Owner stated the method, then repeated it 3+ times
    R3 change · documentation.md "Docs", fold into the same-PR bullet (line 61) · goal 2; mirrors drifted in under a day; write as a regen check, not prose
    R4 keep · collaboration.md "Chat, Pages and Files", visual decisions · goal 1; three confusion rounds over letters on the canvas
    R5 keep · ux.md, new "House UI conventions" (modal dismissal and scrim, short labels, sign in again in place) · goal 3; each cost the Owner a correction
    R6 test · ux.md, destructive actions confirm per platform · goal 3; no evidence the agent would have skipped it
    R7 change · documentation.md "Product and Technical Specs", living specs; retire "Pause for review after substantive spec edits" · goal 3; Owner asked, agent wrote it into two AGENTS.md files
    R8 keep · versioning.md beside line 226, the five app flavors table · goal 3; four Owner corrections to the agent's flavor scheme
    R9 keep · architecture.md "Tenant Admin and Ops", one clause: overrides live in ops records · goal 3; agent proposed the org document, Owner moved it
    R10 keep (as a template field) · personal-walk "Each item", mark the simplest viable option · goal 1; the existing "is this worth it?" rule was skipped on several items
    R11 change · collaboration.md "Check Before You Speak", read a named reference product before drawing · goal 3; about six corrections on Nowline behaviors
    R12 test · core.md "On a task branch", draft PR early in a long spec session · goal 2; one sample, review cost unclear
    R13 test · documentation.md "Docs Map in AGENTS.md", a primary-use-case line · goal 3; one ask, default unknown
    R14 test · architecture.md, agent-facing CLI refusals get a reason and exit code · goal 3; Owner raised it, default unknown
    R15 test · new, where a native app takes payment, and an App Review demo account per environment · goal 3; agent answered well once asked

| Rule | 1 Goal | 2 Default | 3 Net | 4 Shape | 5 Cost | 6 Simplest | Verdict |
| --- | --- | --- | --- | --- | --- | --- | --- |
| R1 | pass: 2 | pass | pass | pass as a check | pass | pass | keep |
| R2 | pass: 1 | pass | pass | pass | pass | pass | keep |
| R3 | pass: 2 | pass | pass | fail as prose | fail: overlap | fail: merge | change |
| R4 | pass: 1 | pass | pass | pass | pass | pass | keep |
| R5 | pass: 3 | pass | pass | pass | pass | pass | keep |
| R6 | pass: 3 | unknown | pass | pass | pass | pass | test |
| R7 | pass: 3 | pass | pass | pass | fail: conflict | fail: merge | change |
| R8 | pass: 3 | pass | pass | pass | pass | fail: merge | change into existing bullet, see detail |
| R9 | pass: 3 | pass | pass | pass | pass | pass as a clause | keep |
| R10 | pass: 1 | pass | pass | pass | pass | pass | keep |
| R11 | pass: 3 | pass | pass | pass | pass | fail: smaller form | change |
| R12 | pass: 2 | pass | unknown | pass | pass | pass | test |
| R13 | pass: 3 | unknown | unknown | pass | pass | pass | test |
| R14 | pass: 3 | unknown | unknown | pass | pass | pass | test |
| R15 | pass: 3 | unknown | unknown | pass | pass | unknown | test |

R8's one-line entry says keep; its row 6 fails only because it extends an existing
bullet rather than standing alone, so it's a keep written as that extension.

### Detail

**R1, public-repo hygiene, as a check.** [keep] `lolay/passbroker`'s `AGENTS.md` said
"nothing private goes in this repo" from the first day, and the agent still wrote
private notes links, the Owner's work email, another product's private API names
and the hosted broker's private contract names into the public specs. Two
scrub commits followed, and the Owner cleaned the rest up before merging. The default fell short
with the prose rule in place, so the rule is the check: a guard that greps a public
repo's diff for the Owner's email domains, private repo slugs and private notes
URLs before a push or PR, and a line telling a public repo's PR to come from a
clean branch when history holds any. Dedupe: `architecture.md` line 409 covers only
health pages and `review-visuals.md` only images; no text rule exists.

**R2, cross-platform feedback.** [keep] The Owner set the method at `f7a363f7`: review
one platform, "review that feedback, and see how it applies to other platforms, so
it reduces extra feedback." Later: "Not just for Duo, for all native" (`cea02348`),
"This should apply to all platforms" (`801942d7`), "make that a standard card, part
of the design systems" (`09255bdd`). The rule: feedback on one platform's screen
applies to every platform's matching screen unless that platform's conventions
differ, and the reply names which ones changed. `platform-parity.md` covers
architecture and naming, not design feedback.

**R3, mirrors stay current or go.** [change] Change to one clause on
`documentation.md` "Docs" ("The update lands in the same PR as the change"): a
published copy of a spec (mocks, a design-system page, a canvas) changes in the
same step, is regenerated by a script where it's generated (with a diff target that
fails on drift), or is deleted. Evidence: the agent left stale copies three times
with a note ("I left it": `239eb476`'s agent turn, `cfffd6fc`'s, `32eed288`'s), the
Owner said "don't leave them stale" (`5cbf7d75`), the Design System artifact says
it's generated from `design/tokens/` yet its light `meter.used1`/`used2` and badge
token names differ from the repo a day later, and the canvas isn't installed from
the design system at all. A prose "keep it in sync" would fail item 4.

**R4, visual decisions.** [keep] On a large canvas the Owner lost the thread: "where do I
see it, there's a lot, and it's hard to follow" (`edacc66c`). Design directions were
named A, B, C beside reply options a, b, c, which cost two rounds ("I thought we
went with a", `fd88be4b`; "I read your C as direction C, not option (c)",
`221a2bad`'s agent turn). The agent's fix worked: a "Decide now" page holding only
the open items. Rule: a visual decision gets a page with only the open items, each
option tagged with its reply letter, and directions get word names, never letters.
The reply stays in chat, so it doesn't conflict with "a page is for looking."

**R5, house UI conventions.** [keep] Each one the Owner had to state: modals close on ×,
Cancel, Esc and a click outside (`c9b60ba3`, `cfb248b0`), and the scrim covers
everything, the sidebar included (`a362723c`); short action labels ("+ Account",
not "+ Connect another account", `d2d532d7`); a short console sign-in lapses into
an in-place sign-in sheet that keeps the route (`d324e93d`, `5b0e1ad9`). They'd
recur on the next product with a web console. Four bullets in `ux.md`.

**R6, destructive confirm per platform** [test] (`86447869`: web alert, iPad anchored,
iPhone sheet). The Owner said "I think it's obvious, but as a rule", and nothing
shows the agent would have skipped it. Test: the next product's first design pass;
no missing confirms means cut.

**R7, living specs.** [change] The Owner asked for it (`a01f879f`: "the intent is they are
living") and the agent wrote the same paragraph into both repos' `AGENTS.md`; the
next product needs it again. Merge into `documentation.md` "Product and Technical
Specs": specs never freeze, superseded text is replaced, answered questions move to
decisions, Status lines say built versus planned, and spec drift is a review
finding. It conflicts with that file's "Pause for review after substantive spec
edits", which predates core.md's FYI checkpoints (#233); resolve toward #233. That
half touches an existing rule, so it's a decision for the Owner.

**R8, app flavors.** [keep] The Owner's convention, stated over four corrections
(`cd9136ff`, `6de67afc`, `b12b8d34`, `42d6d24f`, `f4a1b1cd`): Debug (Xcode,
simulator), Dev and Test (TestFlight, to their environments), Beta (TestFlight to
prod, side by side with Prod to compare), Prod; each with its own bundle id, URL
scheme and universal-link host on its environment's domain. `versioning.md` line 226
has only the beta bundle id. A table there.

**R10, simplest option as a template field.** [keep] The rule exists twice
(collaboration.md "Ask 'is this worth it?' before the Owner does" and Stop Doing
"Proposing more structure than the problem needs") and was skipped: a billing
grace period with a fallback tier became a shorter one with no fallback and "we don't need logic around
that... Just not worth it" (`a7b6b7d7`, `e0ce9c80`); a count cap on extends was
removed (`935fd37d`); per-case admin actions became two coarse ones (`bcb95ed5`,
now #236); the agent built a `fake-*`/`pass-*` make family on the Owner's musing
and only said "too much" when asked (`3ab82e1c`). The check: a walk item's Options
mark the simplest viable one, and a recommendation that isn't it says what the
extra buys. This is the check for the existing rules, not a new rule.

**R11, read the reference first.** [change] The brief pointed at Nowline Free and the
Nowline Pro prototype (`f7a363f7`), and that repo was attached, yet the
Owner corrected about six Nowline behaviors from memory and screenshots in ten
minutes (`c27994fb`, `566433ff`, `289d72b8`, `d6b7849f`, `57a6c6e2`,
`c9b60ba3`). The agent looked at Nowline after drawing. Smallest form: one
clause in `collaboration.md` "Check Before You Speak", not core.md.

**R12, draft PR early in a long spec session.** [test] The Owner had to ask "a good
stopping point to do a PR?" (`7093a24f`) after about 38 hours. The result was one
162-commit, 5,000-line PR with a 55-minute review guide and a "No split" argument,
plus two others, all still open. core.md runs `personal-ship-it` "once the work is
done," and a design session is never done. Test: in the next spec session, open the
draft at the first push and ship each area once its open questions close; compare
review time and Owner touches.

**R13, R14, R15** [test]: each has one sample and an unknown default. Tests: R13, whether
the next `personal-new-project` session writes a primary-use-case line unprompted
(`97f12c73`); R14, whether the next agent-facing CLI spec gives each refusal a
reason and exit code without being asked (`bcb95ed5`); R15, whether an agent
raises in-app purchase and App Review sign-in on the next app with a subscription
before the Owner does (`63032424`, `022e0d91`, `d84fdf83`). Each passing test means
cut.

## Project items (passbroker)

1. Private text on a public branch: the Owner cleaned it up before merging.
2. The three PRs are still open. At `b7c36b80` the Owner wrote "merged all three"
   (read as "merge"); auto mode's classifier refused the merge and the session
   ended 🛑.
3. Regenerate the Design System artifact from `design/tokens/` (light meter colors,
   `status.badge.*` names) and add the generator `design-system.md` says is missing;
   install it in the canvas, which has no design system attached.
4. The "Passbroker mocks" artifact is still live and stale (blue accent, "Kill"):
   delete it or mark it superseded. Rename the canvas from "Passbroker icon and
   visual directions."
5. Until R1 lands, add a private-reference grep to `lolay/passbroker`'s pre-PR
   checks.
6. m1's screen map with the APIs each screen calls, which the Owner asked for
   (`bc907183`), is still unwritten.
7. `passbroker-commercial#1`'s description repeats the attribution block and footer.

## Dropped

- Auto mode blocking the merge (`b7c36b80`): a harness setting, not a standard.
- Mid-burst commits then reverts (b3a8247 then d4d47fd, `167b0b82`): core.md "Read the whole burst" covers it; the cost was a revert commit.
- "Discuss first, before acting" (`2651ede2`): once; core.md "Stay in the conversation" covers it.
- Export removed, then questioned again (`3732b8bd`, `99e23126`): the Owner then agreed it was Pro's.
- Per-environment demo emails (`315b1e0b`): `architecture.md` "Environment Domains" covers the domains; the addresses are in the specs.
- Notifications without quiet hours or a daily summary (`bc75abdd`, `aa97278c`): product calls.

## Looked at and rejected

- Launchable bars, coarse controls, tenancy, one account and one org, platform conventions: already in the standards via #235, #236, #237, made during the session.
- REST plus OpenAPI over Connect: the standards drove the right call unprompted.
- The open-questions walk: ten items in 30 minutes, mostly "a"; it worked.
- Research on Apple's rules from primary sources (`f758c9a2`, `022e0d91`): the default worked.
- A rule for the session's size and compactions (about 380k tokens per window): nothing an agent could do differently that a rule would fix.

## The method

What earned its keep:

- **Git history of the outcome branches** was the cheapest, highest-yield source: flip-flops (number matching three times in five minutes, make targets four times in six), the scrub commits, "WIP" commits, a 162-commit PR. It found R1 and fed R3 and R10. Start here.
- **The artifacts read against the repo** found the drift behind R3. Without the repo comparison, reading artifacts alone would have yielded little: no comment threads on any of the three.
- **The standards repo's own history over the session's dates** should be step 0. Three of the strongest candidates were already merged (#235 to #237), and I'd have proposed them again without the check.
- **The transcript** gave R2, R4, R5, R8 and R11 and the event ids. Owner messages were the signal, as the brief said.

What cost too much or missed:

- No random access: `list_events` pages by cursor only, so a scout first walked all 146 pages with an empty-result filter (`kinds: ["keep_alive"]`) to map cursors, then 12 Haiku readers took about 12 pages each. Pages ran 0.2 to 1.4 MB (base64 screenshots), so readers had to save and parse them with Python. The skill should ship that extractor as a script, not leave each reader to write its own.
- About 10% of "user" events weren't the Owner: subagent prompts, compaction summaries, skill expansions, `artifact-view-context` blocks. Filter by structure in the script.
- One reader made a stray `list_events` call outside its range. In a blind trial that's a containment risk; the script should pin the session id.
- Reading every Owner message was more than the yield needed. Most of the 230 were product decisions that belong in the specs, and they're already there. A cheaper skill reads git history and artifacts first, then reads the transcript only around corrections, repeats and "as a rule" (`grep` for "again", "as a rule", "I thought", "actually", "don't").
- `lolay/passbroker`'s PR API needs a push attach, which a read-only retro can't take. Git covered it.

Whether the skill earns a place: the Owner already harvests the big lessons live, at
about one prompt each. This retro's marginal yield on a $285 session was one
urgent fix (R1's branch), four rules worth keeping, three changes and five tests,
for about $10. That argues for a cheap, artifacts-first skill run on demand after
long sessions, not a full transcript read by default.

## Decisions

The Owner's answers, 2026-12-11:

- R1: the leak was cleaned up before merging; the guard wasn't taken up.
- R2, R3, R4, R5, R7, R8, R9, R10, R11: as recommended; R9's clause came from a follow-up question to the retro (ops overrides live in their own ops records). Landed in the standards PR from `claude/great-darwin-kcct2w`.
- R6: test, as recommended; in the register.
- R12: changed from a test to a rule on the Owner's question (could a long session judge when it has a PR's worth, and stack): git.md "Creating" now ships a long session's areas once past the split thresholds. Same PR.
- R13, R14, R15: tests; in the register.
- The skill itself: the trial was a partial pass (it found pieces of the Owner's held-back list, not the order, and real keepers for about $10). The Owner asked for it with a standard (artifacts first) and a full mode, as an argument, and a register of signals and open tests: `personal-session-retro` and `specs/retros/`.

## Spend

About $10 API-equivalent by the retro session's own totals, against a $40 budget; the trial estimated $7.
