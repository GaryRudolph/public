# Walk: PR #152 security threads

Source: GaryRudolph/public#152 (head b98d03a), the four unresolved `[security]` Copilot threads
Order: the declined one first (highest severity), then the three fixed ones in thread order
Status: 4 of 4 recorded; end in progress
End: Owner chose: reply on all four threads and resolve t2-t4; make the t1 fix in #152 now with the walk file removed in the same push, then resolve t1

## t1 Object-storage fallback never requires access control
Kind: decision
Thread: https://github.com/GaryRudolph/public/pull/152#discussion_r4792669632 (blocking, high)
Location: plugins/personal/skills/personal-standards/standards/review.md:338 ("Images on a private page")
Claimed in the PR: declined, already how images reach a reviewer before this PR
Outcome: fix: add one clause to review.md "Images on a private page": the no-Artifact link must need a sign-in the reviewers have, never a public bucket or an unsigned URL
Note: lands in #152 after the walk

## t2 Text-only plan needs a private destination
Kind: confirm fix
Thread: https://github.com/GaryRudolph/public/pull/152#discussion_r4792591436 (blocking, medium)
Location: review.md:282 and :338
Fixed in 2b25ff2, widened to all text output in b98d03a
Outcome: decided: fixed at head; resolve the thread

## t3 Public summary must not carry identifiers
Kind: confirm fix
Thread: https://github.com/GaryRudolph/public/pull/152#discussion_r4792591493 (blocking, medium)
Location: review.md:282
Fixed in 2b25ff2: types and counts only on a public repo
Outcome: decided: fixed at head; resolve the thread

## t4 Private repos still never get customer data, secrets or personal data
Kind: confirm fix
Thread: https://github.com/GaryRudolph/public/pull/152#discussion_r4792591536 (blocking, medium)
Location: review.md:282
Fixed in 2b25ff2: never customer data, secrets or personal data, even in a private repo
Outcome: decided: fixed at head; resolve the thread
