# Reviews

Reviews of the default branch, oldest first. What each kind covers and how
the log works: the `codebase-review.md` standard. Remediation is tracked
in each review's issue; `r{N}/` holds fix claims the next review hasn't
read yet.

| Review | Date | Kind | Range | Findings | Issue | Outcome | Record |
| --- | --- | --- | --- | --- | --- | --- | --- |
| r1 | 2026-11-04 | full | ..fe5a3fe | 7 high, 19 medium | [#45](https://github.com/GaryRudolph/public/issues/45) | 25 fixed, 1 open | [summary](2026-11-04-r1-full.md) |
| r2 | 2026-11-28 | incremental | fe5a3fe..0dcb5e6 | 1 high, 5 medium, 10 low, 4 info | [#110](https://github.com/GaryRudolph/public/issues/110) | 17 fixed, 1 accepted, 2 open | [summary](2026-11-28-r2-incremental.md) |
| r3 | 2026-12-07 | incremental | e236150..4c0c1cd | 1 high, 5 medium, 14 low, 6 info | - | 25 fixed, 1 decided | [register](2026-12-07-r3-incremental-findings.md) |
| r4 | 2026-12-07 | incremental | 4c0c1cd..f334cef | 0 high, 3 medium, 18 low, 0 info | - | 21 fixed | [register](2026-12-07-r4-incremental-findings.md) |

`0dcb5e6..e236150` (#111-#193) is still owed a review (r5 did r2's fix review): r3's range starts at `e236150`, so the log's anchor moved past 80 unreviewed commits (D60 in `specs/solo-operating-model.md`).
