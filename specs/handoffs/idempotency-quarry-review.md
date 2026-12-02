Today `architecture.md` covers optimistic concurrency (`ETag`, `If-Match`, `412`, no-op writes keep the ETag) but gives idempotency one sentence pointing at the `Idempotency-Key` IETF draft. Nothing says what a retried create returns, so a client that loses a `201` and retries makes a second resource. A `PATCH` retried after a lost response gets `412` for its own write. Long-running work and at-least-once event handlers have no shape at all.

This adds an "Idempotency" section to `architecture.md`, with Firestore (Go) and PostgreSQL (Python) implementations. A replay always answers with a redirect to the resource or an operation, never a stored copy of the first response, so there's no response cache.

## Before and after

| Case | Before | After |
|---|---|---|
| `POST` retried after a lost `201` | a second resource | `303 See Other` to the first, when the client sent `Idempotency-Key` |
| Same key, different body | — | `422` (`idempotency-key-reused`) |
| Duplicate while the first is in flight | a second resource | the store makes it wait for the first commit, then `303`; never `409` |
| `PATCH` retried, stale `If-Match`, change already there | `412` | `303` to the resource |
| `PATCH` retried, stale `If-Match`, real change | `412` | `412` (no lost update) |
| Work that outlasts a request | undefined | `202` + `/api/v1/operations/{id}`; `303` to the result once `SUCCEEDED` |
| Event redelivered | undefined | a `(consumer, eventId)` record in the effect's own transaction; the duplicate acks |

## Review guide

Review tier: [study] [concurrency]
Blast radius: every service that copies these standards from now on; nothing deployed changes, and a revert is one squash
Review time: ~15 min

1. [study] [architecture.md](https://github.com/GaryRudolph/public/compare/main...claude/blissful-euler-10s8av#diff-af2762e20b17e1fc99f90722cde4af4c14aa6fa3ea1820d754103d0f411e84ff): the "Idempotency" rules match the decisions below, and the details I added (listed under Decisions) are ones you want
2. [check] [go/architecture.md](https://github.com/GaryRudolph/public/compare/main...claude/blissful-euler-10s8av#diff-e8b8da341a3082b94f5ceaf2de655beed710007c288f20758f92cec3baad95ec): the key document is read and created in the create's `RunTransaction`, and `Update` compares for a no-op before the `If-Match` check
3. [check] [python/architecture.md](https://github.com/GaryRudolph/public/compare/main...claude/blissful-euler-10s8av#diff-0d22c920443c79af67298645a80504bc05d0670e66537a4416ff1724ef50d62b): `ON CONFLICT DO NOTHING` on the primary key, then the replay or the `422`; `rename_book` does the same no-op compare
4. [skim] [standards/README.md](https://github.com/GaryRudolph/public/compare/main...claude/blissful-euler-10s8av#diff-1dfbb39f9efd417dcb2f858e77ecce42bf1b7b53ce4fb19d4254ed8ec072769d), [plugins/README.md](https://github.com/GaryRudolph/public/compare/main...claude/blissful-euler-10s8av#diff-8b2fec43efe67316d27984b7b6fe79569fa2e61ffdd6ed811aa114e29338b860): one docs-ladder line each

Validation: `make -C agents validate test` passed (exit 0), run twice, the second time on the final text. The Go and Python snippets weren't compiled; the repo has no harness for standards code.

Rollback: revert the squash commit. Nothing reads these files at runtime except agents loading the standards.

Queue: standards-lantern 3. Queue item 2, GaryRudolph/public#130 (the immutability standard), is open and touches the same five files. It hadn't merged, so this PR doesn't link to it. Whichever merges second resolves the overlap and adds the link from "By construction".

<details open>
<summary>[study] architecture.md</summary>

- **Section placement**: between Resource History and Activity Log, since it builds on revisions and ETags. There's also a new "Retries" row in the API Design table. The draft sentence now says `Idempotency-Key` is part of every create. Hidden Resources lists replays (`303`) among the answers that come after authorization.
- **By construction**: set state and never toggle. A transition already made is a no-op `200` (with a stale `If-Match`, it's a `303`). A retried `DELETE` returns `404`, and clients treat that as done.
- **Retried create**: the key is a quoted structured-field string, and the bare form is accepted too. It's keyed by caller `{type, sub}` plus key and kept 24 hours. The request hash is SHA-256 over the method, the path and the decoded body re-encoded. Authorization runs before the lookup. Failed creates aren't recorded.
- **Async**: the operation has fields `id, state, createdAt, updatedAt, error`, with `state` `RUNNING | SUCCEEDED | FAILED`. `error` is an RFC 9457 problem. Operations are visible only to their caller and kept 30 days after they end. No list or cancel yet.
- **Events**: handlers are idempotent by construction first. Otherwise a seen record lives in the same store and transaction as the effect. It's hashed in Firestore and DynamoDB, and kept for the redelivery window plus a day (8 days on Pub/Sub's default).
</details>

<details>
<summary>[check] go/architecture.md, python/architecture.md</summary>

- Go: `IdempotencyKey`, `RequestHash`, `keyDocID` and `Create`. `Create` runs once more on `AlreadyExists`. A TTL policy on `expiresAt` comes with its index exemption. `ErrAlreadyApplied` (303) is new in `Update`.
- Python: the `idempotency_keys` and `processed_events` tables and their grants, and the purge. Also `SeeOther` and its handler, the `idempotency_key` header dependency, `claim_key` and `create_book`. A worker shows the `processed_events` insert. `rename_book` gains the no-op compare.
</details>

<details>
<summary>Decisions</summary>

Decided with the Owner before this session: `POST` takes `Idempotency-Key`, and IDs stay server-minted UUIDv4. The key record is caller-scoped, kept 24 hours, and written in the create's transaction. A replay is `303` and a different body is `422`. A stale `If-Match` whose request would change nothing is `303`, otherwise `412`, with the compare after authorization and before the precondition.

Decided in this session, one at a time:
- **Async work**: a state enum plus `303` to the result. This departs from AIP-151's `done` boolean, because the house Resource State rule says a lifecycle is an enum.
- **Event dedupe**: the handler's own store, in the same transaction. A Redis cache with a TTL was rejected because it isn't atomic with the write. Broker exactly-once was rejected because it misses publisher retries. The cost is a few ms and one write plus one TTL delete per event; Firestore and DynamoDB are both enough.
- **In-flight duplicate**: the store serializes it, with no pending marker and no `409`. The draft's `409` assumes a pending marker this design doesn't need.

Added by me, worth a look: the key is optional on the wire and clients always send one. A key that isn't 1 to 255 visible ASCII characters is `400`. The bare (unquoted) form is accepted. The retried-`DELETE` client rule. CORS for `Idempotency-Key` and `Location`. A publisher that retries puts its own event id in an attribute, since a Pub/Sub `messageId` changes on a publisher retry. External effects get a key derived from the event id.
</details>

https://claude.ai/code/session_01BNKwNaZJTnYjcmpmUzDtx3

Assisted-by: Claude Code
