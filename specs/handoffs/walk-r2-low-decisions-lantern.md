# Walk: r2 low decisions

Source: #110, register specs/reviews/2026-11-28-r2-incremental-findings.md at 9360c49
Order: the summary's order (r2.f15, r2.f16, r2.f7); all three are low decisions with no order between them
Status: 3 of 3 recorded; end

## r2.f15 Cursor CLI allows now grant, and whether `Shell(<base>:<args>)` matches exactly is untested
Kind: decision
Outcome: accepted: keep the `Shell(<base>:<args>)` allows as rendered, without the Mac test; fix if Cursor CLI turns out to read args as a prefix
Note: "I don't have cursor right now, so we'll skip the test, and blindly make the change and address issues later when they come up."

## r2.f16 test-doctor's triage checks skip silently in CI, past CI's `SKIP:` guard
Kind: decision
Outcome: decided: install triage on both GitHub-hosted runners in `.github/workflows/ci.yml`, and have test-doctor print `SKIP:` when triage is missing
Note: the gap is GitHub Actions only; the Owner's cloud and GCP runners already have triage

## r2.f7 The codebase-review standard says the review PR waits for the Owner "as any PR does"; core.md opens drafts unasked
Kind: decision
Outcome: decided: review PRs open as drafts unasked, like any other PR, once the review is written and local checks pass; drop the ask from `personal-codebase-review` step 7 and the "waits for the Owner" line in `codebase-review.md` "Outputs"; the tracking issue opens with it
Note: Owner confirmed it opens only after the local review and checks, then CI runs on the draft before ready. On a runner the review branch is pushed before any ask, so the ask never kept findings private
