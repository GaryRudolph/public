# personal-mvb reference

The rubric `personal-mvb` scores a rule against, the table that turns the
scores into a verdict, and worked examples. Another repo's standards may
cite this file as their test for a process change.

Contents: [Rubric](#rubric) · [Counting touches](#counting-touches) ·
[Verdicts](#verdicts) · [Finding evidence](#finding-evidence) ·
[Worked examples](#worked-examples)

## Rubric

Score every item `pass`, `fail` or `unknown`, each with its evidence. Score a rule against the standards as they stood at the time in question: today's for a live rule or a proposal, the retiring commit's for a retired one. The principle itself (core.md "Why These Rules Exist") is the rubric's source and isn't scored.

1. **Goal.** Which of the three goals it serves: (1) less cognitive load
   where agent and Owner meet, (2) trust in the what, sometimes the how,
   before execution, checked where the Owner can still reshape the work
   cheaply, (3) how the Owner builds (architecture, recipes, and product
   proposals simple at the scale one engineer runs alone), so work lands
   right the first time. Pass names the goal and how it serves it
   (`pass: 1`); for goal 2, what a redirect costs at that point against
   later. Spend within the bounds the Owner sets counts under goal 1: an
   overrun is a touch. Fail: it serves none, as with tidiness for its own sake or
   a guard against a case that doesn't happen in real use.
2. **Default.** Whether agents would do it anyway without the rule. Pass:
   evidence the default fell short (a session, a PR, a review finding, a
   correction in collaboration.md "Stop Doing", a guard that exists because
   the rule was skipped). Fail: evidence agents or the harness already do
   it unprompted (core.md "Use the harness, don't rebuild it"). Unknown: no
   evidence either way; for a rule too new to have any, name the first
   sample that will exist. A rule that removes a requirement (a pause, an
   ask) passes on evidence that the requirement cost more than it caught.
   A goal-3 rule that picks one of several common conventions passes,
   since no default lands on the pick. Fail only when every harness the
   rule loads in already does it; name the others as the test.
3. **Net involvement.** The Owner touches it adds per unit of work, against
   the touches and rework it saves, both compared with what applies without
   it: the default, or the rule that would govern instead (for a
   replacement, the rule it replaces), never nothing.
   Name the unit (a turn, a step, a session, a PR, a handoff, a set). Pass:
   it saves more than it adds. Fail: it adds as many or more. Unknown:
   either side can't be counted yet.
4. **Shape.** A template, a check or a script, or a broad declaration.
   Pass: a fixed shape (a template, a table, a status vocabulary), a check
   (a test, a hook, a guard, a script's facts, a named command with a fixed
   outcome), or a judgment no structure can hold. Fail: a declaration that could be a template or a check ("be
   careful with", "remember to", "make sure").
5. **Cost.** Where it loads, what it takes to keep, and what it overlaps.
   Score the rule's own text, not the bullet it sits in. Fail on any one
   of these, named:
   - **Load.** core.md and skill descriptions hold only what must hold from
     turn one: a typical session in the rule's scope acts on it before any
     skill or standard loads (`plugins/maintaining.md` "Writing for
     context"). A rule the plugin's own files cite may stay in core.md
     when its only on-demand home sits outside the plugin. A rule about the
     Owner's own tools (their shell, browser, CLIs, accounts) stays always
     loaded however rarely it applies: an agent can't tell ahead of time
     when it will hand the Owner a command or a test step, and a miss fails
     in the Owner's hands, then costs a conversation to fix, which is more
     context than the rule.
   - **Upkeep.** Tests, README rows, citations and generated copies in
     proportion. A guard, test or skill that enforces, uses or details the
     rule and cites it is upkeep, not overlap.
   - **Overlap.** A second definition of the same thing (its vocabulary,
     its trigger, its threshold), in another file or the same one. A
     standard that expands a core.md rule is detail; a copy that adds
     nothing is overlap, and the copy outside core.md goes. When an
     existing rule covers this one whole, item 6 fails too.
   - **Conflict.** A contradiction names both rules and the decision
     behind each; the change resolves toward the newer recorded decision.
6. **Simplest form.** Whether it could be smaller, merged into an existing
   rule, or moved on demand. Pass: none of those. Fail: name the smaller
   form, the rule it merges into, or where it moves; say so when an
   existing rule already covers it whole.

## Counting touches

A touch is anything the Owner has to read, decide, run, relay or check: a
question or dialog, a page to open, a prompt to paste, a status to look
up, a command to run, a correction round, rework after a wrong guess. An
FYI the Owner may skip costs a read, not a reply. Count what a typical unit
costs with the rule and without it, from evidence where there is some; say
when a count is an estimate.

## Verdicts

The first row that matches gives the verdict. A fail on item 1 or 3 is
never `keep`.

| # | Scores | Verdict |
| --- | --- | --- |
| 1 | 1 fail | `cut` |
| 2 | 2 fail: agents or the harness already do it | `cut` |
| 3 | 3 fail, and no smaller form saves more than it adds | `cut` |
| 4 | 3 fail, and a smaller form does | `change`: to that form |
| 5 | 6 fail because an existing rule covers it whole | `cut`, citing that rule |
| 6 | 1, 2 or 3 unknown | `test`: how, and the result that flips it. A fail on 4 to 6 is a change applied now when it holds whatever the test finds (a contradiction); one that assumes the rule survives (a dedupe) waits for the test |
| 7 | 4, 5 or 6 fail | `change`: the structure, the move or the smaller form |
| 8 | Everything else | `keep`, noting any unknown on 4 to 6 |

A `test` names something cheap that settles the unknown item: a search of
recent PRs or sessions for the failure the rule prevents, one session run
with and one without it, or a mock the Owner tries (collaboration.md "Mock
a new way of working before committing to it"). A measured eval per rule
waits until a `test` verdict lands on a rule that costs the Owner touches.

## Finding evidence

Look before scoring. Cheapest first:

- **The rule's history.** `git log -S '<a phrase from the rule>' --oneline`
  finds the commit that added or changed it; its PR description usually
  says why (`gh api repos/<owner>/<repo>/pulls/<n>`, or `git show`).
- **The specs.** A spec's Deviations and Decision log, the review
  registers in `specs/reviews/`, and a spec's own "Where this comes from".
  A deviation where agents skipped the rule is item 2 evidence.
- **Guards.** A hook or script that enforces the rule (`title_guard.py`,
  `card_guard.py`, a `make test` check) exists because prose wasn't
  enough: item 2 pass, item 4 pass.
- **The Owner's corrections.** collaboration.md "Stop Doing" and "Where
  This Comes From" list what the Owner had to correct more than once.
- **Overlap.** `grep -rn '<key phrase>'` across the standards and skills:
  a second statement is an item 5 fail unless it only cites the first.
- **Sessions**, where the harness can read them (`list_sessions`,
  `list_events`): a sample of sessions of the kind the rule covers.

## Worked examples

**The status emoji: `keep`.** core.md "Say where a session stands": end
every turn with an emoji status line and lead the title with the same
emoji.

| Item | Score | Evidence |
| --- | --- | --- |
| 1 Goal | pass: 1 | the Owner runs many sessions from a phone (collaboration.md "In One Paragraph") and reads their state from titles |
| 2 Default | pass | `title_guard.py` exists because the rule "gets skipped under a long task" (its docstring; `specs/solo-operating-model.md` deviation 19) |
| 3 Net | pass | adds no touch; saves opening a session to learn its state, per session, every time the Owner scans the list |
| 4 Shape | pass | six fixed emoji and a Stop hook that checks the title against the last line |
| 5 Cost | pass | always loaded, and must be: every turn ends with it. `personal-ship-it` "Status" and `title_guard.py` use and enforce it, citing it: upkeep, not overlap |
| 6 Simplest | pass | for the emoji itself |

The bullet around it bundles other rules, each scored on its own: the
handed-to line (a rare event, so item 5's turn-one test fails it), the 🚶
walk title (`personal-walk` defines it and `title_guard.py` enforces it,
so item 6 fails it as covered).

**The baton pass: `cut`** (retired in 70a8fac, #194). session-handover.md
"The baton pass" before that commit: once the Owner's "Start N sessions
now" listed the dependents, each prerequisite session started its own
dependents at merge, from a `Then start:` block in its prompt.

| Item | Score | Evidence |
| --- | --- | --- |
| 1 Goal | pass: 1 | no coordinator for the Owner to watch over a set |
| 2 Default | pass | without it a parent polled (`send_later` every 55 minutes, $0.03 to $0.75 a wake) or cards waited for a click |
| 3 Net | fail | compared with the rule that governs instead once runs existed: the run's root starts every session under the plan's approval, so the start dialog was a touch per set that saved none (`specs/solo-operating-model.md` deviation 6). Against cards alone it would pass, which is why item 3 compares with what applies, never with nothing |
| 4 Shape | pass | a template, the `Then start:` block |
| 5 Cost | fail | about 2,600 characters, plus a set digest, queue lines and a card guard to keep, and it contradicted "only the root starts sessions" |
| 6 Simplest | fail | the root covers it whole |

Row 3: no smaller form saves a touch the root doesn't already save.

**A proposed rule, "run the linter before every commit": `test`.** Item 1
passes (goal 3), item 3 passes (no touch; saves a CI round), and item 2 is
unknown: nobody has looked at whether agents already lint. Row 6. The test:
the last ten PRs' first CI runs; no lint failure means `cut` (the default
holds), some mean `change` it into a check (a `make` target or a hook)
rather than prose (item 4).
