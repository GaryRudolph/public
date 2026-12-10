# Walk: core.md personal-mvb sweep

Source: m3.s3 of specs/owner-interface.md; verdicts and evidence in specs/handoffs/owner-interface-mvb.md
Order: the contradiction first, then cuts and moves in core.md file order, then the code-style.md dedupe
Status: 8 of 8 recorded; at End

Answers are applied in this PR (the spec's m3.s3 says so, overriding
personal-walk's no-fix rule). core.md cap: 14,500 characters; now 14,477.

## C59 Fixed choices go in a dialog, against "a decision ends on a reply line"
Kind: decision
Location: core.md "Ask fixed choices in a dialog" (with C60, its "a declined, dismissed or auto-resolved dialog is no answer")
Evidence: contradicts collaboration.md "Three Ways to Reach the Owner" (decision row: the walk item layout for any decision, added by m1.s2 as the spec asked) and solo.md "The walk". 4ae8985 (#191): the AskUserQuestion dialog hid a walk item's Problem and Options. Skills that name a dialog for a short pick: personal-makefile, personal-new-project, personal-repo-baseline, personal-plan (start question), personal-release, personal-plan-tag-tiers. C60 is covered by "Wait for approval" ("dismissed ... never approval").
Rec: (a) replace both core bullets with "**Ask in chat, one decision per turn** — a decision ends the turn on a lettered reply line, recommendation first and marked; a set goes one per turn: `personal-walk`. A skill that names a dialog for its pick keeps it", and repoint the skills' citations to "Wait for approval"; saves about 180 characters
Outcome: decided: (a) one rule, a reply line; skills that name a dialog keep it
Applied: core.md "Ask in chat, one decision per turn"; citations repointed in collaboration.md, personal-plan and five skills

## C64 "A question or new thought isn't approval" in Stay in the conversation
Kind: decision
Location: core.md "Stay in the conversation", last sentence
Evidence: "Read the whole burst" already says "a question is never a go"; "Wait for approval" says what approves. A second statement in the same file.
Rec: (a) cut the sentence; 42 characters
Outcome: decided: (a) cut
Applied: core.md "Stay in the conversation"

## C58 🚶 walk title and the run-titles pointer
Kind: decision
Location: core.md "Say where a session stands": "A walk item waiting on me takes 🚶; run titles: `personal-plan-orchestrate` briefs.md "Titles"."
Evidence: personal-walk SKILL.md "Session title" defines 🚶 and title_guard.py enforces it; a walk only runs inside personal-walk. Run sessions get briefs.md "Titles" through their brief.
Rec: (a) cut both clauses; about 95 characters
Outcome: decided: (a) cut both
Applied: core.md "Say where a session stands"

## C57 The "handed to" line in every session
Kind: decision
Location: core.md "Say where a session stands": "A session whose work continues in one it started ends `🏁 **Done:** ...` ... it never archives itself."
Evidence: D33 made it a standard; personal-ship-it SKILL.md "Status" holds the line's template; session-handover.md "Session lifetime" already says a session never archives itself. Happens only when a session hands its work on.
Rec: (a) move the sentence to session-handover.md "Handing work to another session" (which "Queue sessions" already cites); about 190 characters out of core
Outcome: decided: (a) move to session-handover.md
Applied: session-handover.md "The handed-to line"; personal-plan and ship-it reference.md repointed

## C29 Versioning detail in core
Kind: decision
Location: core.md "Git Conventions" "Versioning"
Evidence: `version.txt`, "no pre-release suffixes" and "dev builds are `<release>+<sha>`" are in versioning.md and git.md and matter only at release, under personal-release.
Rec: (a) "**Versioning**: SemVer tags `vMAJOR.MINOR.PATCH`, bumped only at release; contracts use integer majors `v1`, `v2`. versioning.md, `personal-release`"; about 90 characters
Outcome: decided: (a) trim
Applied: core.md "Git Conventions"

## C70 Safari dev tools in every session
Kind: decision
Location: core.md "Give me Safari dev tools for manual tests"
Evidence: 209a427 (#218) shows the need, but a devtools test step comes up only when writing manual test steps.
Rec: (a) move it to documentation.md "Shell Snippets" (as a manual test steps line beside the fish rule) and personal-review-guide's validation guidance; about 175 characters out of core
Outcome: decided: keep in core.md
Note: "for efficiency, it's worth to use Safari, Fish and prefer GH, uses --account or similar when CLI supports it, etc. as always loaded. These payoff and worth the context, to not try something, see it doesn't work as it's a bash command instead of fish, uses git where I have to navigate to the repo directory, or gives something for chrome and I have to login, etc. All that causes load on me and slows things down. In addition, it bloats context further as I have to have a conversation with the agent about it."
Applied: rubric item 5 (load): a rule about the Owner's own tools stays always loaded; C68 (prefer gh) re-scored keep

## C76 Docs map clause in "Keep docs in place"
Kind: decision
Location: core.md "Keep docs in place": "a repo's `AGENTS.md` `## Docs` map says which docs a change updates, in the same PR"
Evidence: every repo with a map carries it in its own AGENTS.md, which loads there every session; personal-review-guide's facts script matches every PR's changed files against the map.
Rec: (a) cut the clause, keep specs and file naming; about 85 characters
Outcome: decided: (a) cut the clause
Applied: core.md "Keep docs in place"

## C23 code-style.md copies core's quick rules
Kind: decision
Location: code-style.md "Naming Conventions" (PascalCase, boolean prefixes, file name matches export, colocate) and "Imports" (order); covers C23 to C26
Evidence: word-for-word copies of core.md "Code Style Quick Rules" (plugins/maintaining.md "Say it once"). No core.md change.
Rec: (a) replace the copies with one line citing core.md "Code Style Quick Rules", keeping what core lacks (descriptive names, positive-case booleans, singular and plural file names, separate projects, one-way dependencies)
Outcome: decided: (a) dedupe
Applied: code-style.md "Naming Conventions" and "Imports" cite core.md
