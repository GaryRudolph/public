# Walk: idempotency standard, open design questions

Source: queue card "3 after 1 [deep]: Add idempotency standard" (Queue: standards-lantern 3), items 3 to 5 of its "Still open" list
Branch: claude/blissful-euler-10s8av
Order: q3, q4, q5; no section of architecture.md "Idempotency" is written until all three are recorded
Status: 3 of 3 recorded; writing the standard

Decided before the walk (from the card): retried create uses `Idempotency-Key`, key -> request hash + resource name, caller-scoped, 24h, same transaction, replay `303` to the resource, different body `422`; a stale `If-Match` whose request is a no-op against the current revision answers `303`, otherwise `412`, compare after authorization and before the precondition.

Research at the start of the walk: draft-ietf-httpapi-idempotency-key-header-09 (2026-11-21, active) says missing key `400`, reused key with another payload `422`, a duplicate while the first is still processing `409`, and a replay "consistent with the request being completed" with no status set. AIP-151 shapes an operation as `name`, `done` (bool), `metadata`, `response` or `error`, retained about 30 days after completion; no cancel or list in the AIP itself.

## q3 Async work: the operation resource
Kind: decision
Recommendation: `202 Accepted` + `Location: /api/v1/operations/{id}`; operation `{id, state, createdAt, updatedAt, error}` with `state` `RUNNING | SUCCEEDED | FAILED` (house Resource State rules, departing from AIP-151's `done` bool); `GET` while running is `200` + `Retry-After`; `SUCCEEDED` with a result resource is `303` to it, `FAILED` is `200` with `error` an RFC 9457 problem; visible only to its caller (404 otherwise); kept 30 days after it ends; no list or cancel until a client needs one. An `Idempotency-Key` on an async create maps to the operation.
Alternatives: AIP-151 verbatim (`done` + `response`/`error`, always `200`); no operation resource, `202` + `Location` of the resource itself in a `CREATING` state (creates only).
Outcome: decided: state enum RUNNING/SUCCEEDED/FAILED, 303 to the result, caller-only, 30 days, no list or cancel yet

## q4 Event and job handlers: where the seen-set lives
Kind: decision
Recommendation: idempotent by construction first; where the effect isn't, a seen record keyed `(consumer, eventId)` in the handler's own store, created in the same transaction as the effect (Firestore document / PostgreSQL primary key), a duplicate acks without acting; kept for the source's redelivery window (subscription message retention, 7 days by default on Pub/Sub) plus a day; an external side effect that can't share the transaction passes the event id downstream as its idempotency key.
Alternatives: a cache (Redis or Memorystore) with TTL, not atomic with the write; broker exactly-once (Pub/Sub exactly-once delivery), which doesn't cover publisher duplicates or cross-region.
Outcome: decided: own store, same transaction, hashed (consumer, eventId) id, source redelivery window plus a day
Note: asked about cache vs own-store performance and whether Firestore or DynamoDB suffice; answered: a few ms and one write plus one TTL delete per event, both suffice, hash the id because Pub/Sub message ids roughly increase

## q5 A duplicate while the first is in flight
Kind: decision
Recommendation: let the store serialize and keep no pending marker. The key is written in the create's own transaction, so the duplicate waits on it (PostgreSQL's unique index blocks the second insert until the first commits; Firestore aborts and retries the younger transaction) and then gets the replay `303`. Work too long for one transaction is async (q3), so its key maps to an operation and a duplicate gets `303` to it while it runs. `409` never arises.
Alternatives: the draft's `409` + `Retry-After` with a pending marker written before the work (two writes, a lease for crashes); block in the app polling for a few seconds, then `409`.
Outcome: decided: the store serializes, no pending marker, no 409
