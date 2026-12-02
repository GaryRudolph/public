# Walk: PR 132 /code-review, Owner calls

Source: /code-review xhigh on GaryRudolph/public#132 at 05b9fdc; small findings fixed in 4a5c4c2
Branch: claude/blissful-euler-10s8av
Order: f1, f2, f8
Status: 3 of 3 recorded; applying
Resume: after the walk, apply the answers, push, then personal-ship-pr step 3 (remove specs/handoffs/, mark ready)

## f1 303 on stale If-Match departs from RFC 9110 §13.1.1
Kind: decision
Evidence: RFC 9110 §13.1.1: when If-Match is false the server MUST NOT perform the method, and MAY answer 412, or a 2xx "if the request is a state-changing operation that appears to have already been applied". architecture.md "Retried conditional update" answers 303 instead.
Recommendation: answer 200 with the current resource (RFC-sanctioned, same as the current-If-Match no-op); Go ErrAlreadyApplied and Python SeeOther in rename_book become a 200.
Alternatives: keep 303 and label it a house departure from §13.1.1.
Outcome: decided: 200 with the current resource; creates keep 303
Note: asked whether generic clients rely on the RFC's 2xx; answered: none special-case it, and most auto-follow a 303 on PATCH into a GET

## f2 Non-idempotent custom methods have no retry protection
Kind: decision
Evidence: architecture.md "Idempotency" intro and the API Design "Retries" row say every write is safe to repeat; Idempotency-Key covers only POST to a collection; `POST /invoices/{id}:send` repeats on retry.
Recommendation: any POST takes Idempotency-Key; the record holds the path a replay redirects to (the resource acted on, or the operation).
Alternatives: narrow the claim to creates and transitions and leave custom effects to their own design.
Outcome: decided: any POST takes Idempotency-Key; replay 303 to the resource acted on or its operation

## f8 Stuck RUNNING operations live forever
Kind: decision
Evidence: architecture.md "Async work": a RUNNING operation is never purged, and nothing moves it out of RUNNING when its worker dies.
Recommendation: each operation has a deadline set at start; past it, the system sets FAILED with a problem, and the 30-day clock starts.
Alternatives: leave it until a stuck operation is seen.
Outcome: decided: deadline set at start; past it the system sets FAILED (operation-deadline-exceeded) and the 30-day clock starts
