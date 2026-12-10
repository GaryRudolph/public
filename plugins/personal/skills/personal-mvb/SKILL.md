---
name: personal-mvb
description: >-
  Audits a rule, skill, proposed change or diff against why the standards
  exist, and gives each rule one verdict: keep, change, cut or test. Use
  for "is this rule worth it", "audit this rule", "MVB check",
  "/personal-mvb".
disable-model-invocation: true
---

# personal-mvb

Minimal Viable Bureaucracy (core.md "Why These Rules Exist"). A rule earns
its place only by lowering the Owner's net involvement through one of three
goals: less cognitive load where agent and Owner meet, trust in the what
before execution, or encoding how the Owner builds so work lands right the
first time. Anything else is bureaucracy, however sensible it sounds.

Invoked as `/personal-mvb <target>`, or read by path where a rule requires
it (this repo's `AGENTS.md`: every proposed or changed skill or rule). The
rubric, the verdict table and worked examples are in
[reference.md](reference.md); read it before the first score.

## Scope

The proposal or diff in front of it: a rule or skill proposed in chat, the
steps of a plan that add or change one, or a PR's diff. Never the whole
repo. A sweep (all of `core.md`, a standards file) runs only when the
Owner asks for one.

A **rule** is one directive: a bullet, a table row, a skill step, or a
sentence that tells an agent to do something. A bullet that bundles
several directives is several rules. A rewording that changes no behavior
is not a new rule. Split wherever two parts would need different
evidence.

## 1. List the rules

Give each an id (`R1`, `R2`, ...), its place (file and section), and the
directive in a few words. For a diff, each added or changed directive under
`plugins/`, `AGENTS.md` or the repo's standards; for a proposal, each thing
it would make an agent do.

## 2. Score each

Run the six rubric items (reference.md "Rubric") on every rule. Each item
gets `pass`, `fail` or `unknown`, and its evidence: a file and line, a
commit or PR, a spec's history, a session. Look before scoring
(reference.md "Finding evidence"); never score from memory. `unknown` is an
honest score: say what would settle it.

## 3. Give the verdict

Take it from the scores by reference.md "Verdicts", the first row that
matches. A fail on item 1 or 3 is never `keep`. A `change` names the
change; a `test` names how to test it and what result flips it.

## 4. Report

Phone-sized: one line per rule, then the table, then the detail only
`change` and `test` need.

    R1 keep · core.md "Say where a session stands", status emoji · goal 1; saves opening a session to read its state
    R2 cut · session-handover.md, baton pass · the run's root covers it with no Owner touch

| Rule | 1 Goal | 2 Default | 3 Net | 4 Shape | 5 Cost | 6 Simplest | Verdict |
| --- | --- | --- | --- | --- | --- | --- | --- |
| R1 | pass: 1 | pass | pass | pass | pass | pass | keep |

Where it goes: in a PR, the review guide's `MVB` section, as the one-line
list; in a plan, the step that adds the rule; in chat, the reply.

## 5. Act on it

- **The agent's own proposal** (a rule it is about to write): apply the
  verdict before writing. A `cut` isn't written, a `change` is written
  changed, and a `test` is tried first (a mock, a fixture, one session)
  rather than written as a rule.
- **An existing rule**: the verdict is a recommendation. A `change` or
  `cut` is a decision for the Owner, laid out as a walk item
  (`personal-walk` "Each item"), several through the walk, one per turn;
  apply it on the answer. A `test` keeps the rule until the test runs, and
  the test is recorded where the verdict went.
- **A rubric that gets it wrong**: when a verdict looks wrong, or the rubric
  has nothing to say about a rule, fix [reference.md](reference.md) (an
  item, the table, a worked example), not the verdict, and re-score the
  rules the fix touches.
