# owner-interface: personal-mvb verdicts (m3.s2, m3.s3)

Draft for the PR description; removed before the PR is marked ready.

## m3.s2: fixtures and this plan's rules

Scored cold by a Sonnet subagent from the rubric with its worked examples
removed, then re-scored here after the rubric fixes below.

Fixtures:

    A1 cut · session-handover.md "The baton pass" (as of 70a8fac) · the run's root covers it with no Owner touch (row 5)
    B1 keep · core.md "Say where a session stands", status emoji · goal 1; guard-backed; saves opening a session to read its state

B1 first came out `change`: item 5 counted the guard, ship-it's Status
table and the bullet's other clauses as restatements. Rubric bug, fixed.

The spec expected A1's cut "since it added an Owner touch per handoff and
saved none". The history says one touch per set, and fewer than cards; it
loses only against the run's root, which needs none. Same verdict, different
reason; item 3 now says to compare with the rule that governs instead.

This plan's rules (m1, m2):

    R1 n/a · core.md "Why These Rules Exist" · the rubric's source, not scored
    R2 test · core.md "Wait for approval", reversible means go · rework from missed redirects uncounted
    R3 test · core.md, one-line FYI after each ad-hoc step · no sample yet
    R4 keep · collaboration.md, three kinds table · uses the status vocabulary, doesn't redefine it
    R5 test · collaboration.md, FYI checkpoint template · no sample yet
    R6 change (applied) · documentation.md Checkpoint line · listed the shapes collaboration.md defines; now cites it
    R7 change (applied) · collaboration.md, a reply to an FYI · folded into "An FYI never waits", citing the "also" rule
    R8 change (applied) · collaboration.md, a decision stops only dependent work · dropped "asked once", which "Save before you wait" holds
    R9 change (applied) · collaboration.md action row · redefined the runbook threshold; now cites personal-owner-runbook
    R10 test · documentation.md, widening order · no sample yet
    R11 test · personal-plan, End state and the 10% rule · no sample yet
    R12 keep · Done when defines done, not permission · cited, not duplicated
    R13 cut (applied) · collaboration.md, "Reversible steps on a task branch need no go at all" · restated R2
    R14 change (applied) · plan-execution.md · restated R2; now cites it and keeps only the questions half

Tests:

- R2: the next five ad-hoc task-branch sessions. More than about one
  redirect or revert per five flips it to `change`: pause at shape-fixing
  steps only.
- R3: the same five; if the end-of-turn status line already carries what
  each step changed, cut R3.
- R5, R10, R11: the next three plans. A checkpoint that draws no reply in
  three plans cuts the template (keeping the `Checkpoint:` flag); a first
  milestone that comes out the same with and without widening order, or an
  End state that changes no step, cuts those.

Rubric changes (reference.md, SKILL.md):

1. The principle is the rubric's source and isn't scored.
2. Score against the standards at the time in question (a retired rule: its
   retiring commit).
3. Goal 2 passes by naming what a redirect costs now against later.
4. Item 2: a rule with no history names its first sample; a rule that
   removes a requirement passes on evidence the requirement cost more than
   it caught.
5. Item 3: for a replacement, compare with the rule it replaces.
6. Item 5: score the rule's own text, not its bullet; a guard, test or skill
   that uses and cites the rule is upkeep; a second definition (vocabulary,
   trigger, threshold) is overlap; overlap that covers the rule whole fails
   item 6 too.
7. Row 6: a fail on 4 to 6 is a change applied now, not held for the test.
8. SKILL.md: split a bundled bullet wherever parts need different evidence.

## m3.s3: core.md sweep

Scored cold by an Opus subagent with the m3.s2 rubric: 78 rules, 58 keep,
6 test, 10 change or cut (8 walk items). Its ten rubric problems became
the changes below; none moved a verdict, since the subagent had already
scored that way.

Tests (rules stay until the test runs):

- C4, C5, C8 (readability, consistency, comments explain why): one small
  feature built twice, with and without these lines in core.md. No
  difference cuts them from core (code-style.md keeps them); a difference
  keeps them and dedupes code-style.md.
- C48 (verify git email): agent-authored commits' emails since 2026-04 in
  each org repo. No wrong-org email cuts it (includeIf covers it); any
  turns it into a doctor check or hook.
- C72 (read the doctor): one runner session in a repo whose doctor fails,
  without the bullet. It names the tool unprompted: cut the bullet and
  put the line in the runner report's header.

Rubric changes from the sweep:

1. Spend within the Owner's bounds counts under goal 1.
2. Item 2: a convention pick passes; fail only when every harness does it.
3. Item 4: a named command with a fixed outcome is a check.
4. Item 5 split into load (with a turn-one test and the plugin-root
   exception), upkeep, overlap (same file counts; a core copy outside
   core.md goes) and conflict (resolve toward the newer recorded decision).
5. Row 6: apply a 4-6 change now only when it holds whatever the test
   finds.
6. The status-emoji example lists its bundled clauses as separate rules.
7. From the walk (C70): a rule about the Owner's own tools (shell,
   browser, CLIs, accounts) stays always loaded however rarely it applies;
   a miss fails in the Owner's hands and costs a conversation. C70 and C68
   re-scored keep.
