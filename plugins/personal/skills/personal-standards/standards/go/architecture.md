# Architecture — Go

Follows [architecture.md](../architecture.md).

Target the latest stable Go for new projects (**Go 1.27** as of 2026-10-06); look it up per [Starting New Projects](../architecture.md#starting-new-projects) rather than trusting this line.

Contents: [Technology Stack](#technology-stack) · [Project Layout](#project-layout) · [Configuration](#configuration) · [HTTP Routing](#http-routing) · [Manual Constructor Injection](#manual-constructor-injection) · [Repository Pattern](#repository-pattern) · [Firestore Modeling](#firestore-modeling) · [Resource History — Firestore](#resource-history--firestore) · [Error Catalog](#error-catalog) · [Health](#health) · [Graceful Shutdown](#graceful-shutdown) · [Constructor Injection + Factory Builder](#constructor-injection--factory-builder)

## Technology Stack

| Concern | Library |
|---|---|
| HTTP routing | `net/http` (Go 1.22+ `ServeMux`); `go-chi/chi` when route groups/middleware are needed |
| ORM — PostgreSQL | GORM (`gorm.io/gorm`) with `gorm.io/driver/postgres` (pgx driver) |
| Document store — Firestore | `cloud.google.com/go/firestore` |
| Data warehouse — BigQuery | `cloud.google.com/go/bigquery` |
| IDs | `uuid` (standard library, Go 1.27): `uuid.NewV4()` |
| Validation | `github.com/go-playground/validator/v10` |
| Configuration | `github.com/caarlos0/env/v11` |
| Structured logging | `log/slog` |
| Coalescing concurrent calls | `golang.org/x/sync/singleflight` |
| JWT | `github.com/golang-jwt/jwt/v5` |

## Project Layout

Start flat. Add structure when pain appears — not before.

```
myapp/
├── go.mod
├── main.go                 # composition root (wiring + server start)
├── internal/
│   ├── config/
│   │   └── config.go       # env-based Config struct
│   ├── user/
│   │   ├── handler.go      # HTTP handlers
│   │   ├── service.go      # business logic
│   │   ├── store.go        # Store interface
│   │   └── postgres.go     # GORM implementation
│   └── order/
│       ├── handler.go
│       ├── service.go
│       ├── store.go
│       └── firestore.go    # Firestore implementation
└── docker/
    ├── Dockerfile
    └── docker-compose.yml
```

**Rules:**

- **`internal/`** — compiler-enforced privacy; all implementation packages live here
- **`cmd/`** — only when the repo has **multiple binaries**; otherwise `main.go` at root
- **In a repo of components** ([architecture.md](../architecture.md#repo-layout)): one `go.mod` per top-level component (`api/go.mod`), with each service in `api/<name>/` and what they share in `api/internal/`. One `go.mod` at the repo's root instead when two top-level components share Go code, through the root `internal/`, or when a public repo releases as one: separate modules can't reach a root `internal/`. A CLI's `main.go` goes in `cli/cmd/<name>/`, since `go install` names the binary after its folder
- **No `pkg/`** — the Go team does not recommend it; import paths stay short
- Domain packages group by feature (`user/`, `order/`), not by layer (`handlers/`, `services/`)

## Configuration

App configuration lives in `internal/config/config.go`. All env vars are declared here and parsed at startup:

```go
// internal/config/config.go
package config

import "github.com/caarlos0/env/v11"

type Config struct {
    Port        int    `env:"PORT" envDefault:"8080"`
    DatabaseURL string `env:"DATABASE_URL,required"`
    GCPProject  string `env:"GCP_PROJECT,required"`
    JWTSecret   string `env:"JWT_SECRET,required"`
    Environment string `env:"ENVIRONMENT" envDefault:"development"`
}

func Load() (Config, error) {
    var cfg Config
    return cfg, env.Parse(&cfg)
}
```

Missing `required` fields fail at startup. Secrets come from env vars or GCP Secret Manager — never from source code.

## HTTP Routing

Prefer stdlib `net/http` with Go 1.22+ method and path patterns:

```go
mux := http.NewServeMux()
mux.HandleFunc("GET /api/v1/users/{id}", userHandler.Get)
mux.HandleFunc("POST /api/v1/users", userHandler.Create)
```

Reach for **chi** when you need route groups, middleware stacks, or URL parameters with less boilerplate — chi stays 100% compatible with `net/http` handler types:

```go
r := chi.NewRouter()
r.Route("/api/v1", func(r chi.Router) {
    r.Use(authMiddleware)
    r.Get("/users/{id}", userHandler.Get)
    r.Post("/users", userHandler.Create)
})
```

### Router Errors

`ServeMux` and chi answer an unknown path or a wrong method themselves: `ServeMux` with `text/plain` from `http.Error`, chi with `http.NotFound` and an empty `405`. Neither is a problem ([Error Responses](../architecture.md#error-responses-rfc-9457)). Both set `Allow` on the `405`, and a custom chi `MethodNotAllowed` handler replaces the one that sets it, so wrap the router instead of replacing its handlers:

```go
srv := &http.Server{Handler: requestID(routerProblems(mux))}

r := chi.NewRouter()
r.Use(requestID, routerProblems) // chi: ahead of every other middleware and route
```

```go
// routerProblems turns an error status sent with no Content-Type or as
// text/plain (ServeMux's and chi's 404 and 405, httprate's default 429) into
// an about:blank problem. Any other type passes through, and headers already
// set, such as the 405's Allow, are kept.
func routerProblems(next http.Handler) http.Handler {
    return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
        next.ServeHTTP(&problemWriter{ResponseWriter: w, r: r}, r)
    })
}

type problemWriter struct {
    http.ResponseWriter
    r                 *http.Request
    started, replaced bool
}

func (pw *problemWriter) WriteHeader(status int) {
    ct := pw.Header().Get("Content-Type")
    if pw.started || status < 400 || (ct != "" && !strings.HasPrefix(ct, "text/plain")) {
        pw.started = true
        pw.ResponseWriter.WriteHeader(status)
        return
    }
    pw.started, pw.replaced = true, true
    writeProblem(pw.ResponseWriter, pw.r, StatusProblem(status))
}

func (pw *problemWriter) Write(b []byte) (int, error) {
    if pw.replaced {
        return len(b), nil // drop the router's text body
    }
    pw.started = true
    return pw.ResponseWriter.Write(b)
}

// Unwrap lets http.ResponseController reach Flush and the deadlines.
func (pw *problemWriter) Unwrap() http.ResponseWriter { return pw.ResponseWriter }
```

The replaced text is dropped from the log too: router and handler text can quote user input ([logging](../security.md#logging)), so a handler logs its own error, with the request id, before it writes a 5xx. A handler's own problem passes through untouched, since `writeProblem` sets `application/problem+json` before the status, and so does an error body another spec defines, such as an OAuth token endpoint's `application/json` error ([RFC 6749 §5.2](https://www.rfc-editor.org/rfc/rfc6749#section-5.2)). `requestID` is in [security.md](security.md#request-id), and `writeProblem` in its [Error Boundaries](security.md#error-boundaries).

### Custom Methods

A [custom method](../architecture.md#api-design) shares its path segment with the id (`POST /books/{id}:archive`). `ServeMux` wildcards must be whole segments, so registering that pattern panics. Route `POST /books/{name}` and split the segment on its last `:` with `strings.CutLast` (Go 1.27):

```go
mux.HandleFunc("POST /api/v1/books/{name}", h.Method) // name is {id}:{verb}

func (h *Handler) Method(w http.ResponseWriter, r *http.Request) {
    id, verb, ok := strings.CutLast(r.PathValue("name"), ":")
    if !ok { // POST on the item itself
        w.Header().Set("Allow", "GET, HEAD, PATCH, DELETE") // the item's routes
        writeProblem(w, r, StatusProblem(http.StatusMethodNotAllowed))
        return
    }
    switch verb {
    case "archive":
        h.archive(w, r, id)
    case "undelete":
        h.undelete(w, r, id)
    default:
        writeProblem(w, r, NotFound("method "+verb))
    }
}
```

- **Read-only methods** — a `GET` custom method makes the item's `GET` handler split its segment the same way
- **`Allow`** — `ServeMux` can't tell the item from its methods, so its own `405` on the item lists `POST` too
- **chi** matches a literal after a parameter: `r.Post("/books/{id}:archive", h.Archive)` routes directly

## Manual Constructor Injection

All dependencies via constructor. A single **composition root** (`main.go`) wires everything. Packages never create their own collaborators.

```go
// internal/user/service.go
type Store interface {
    FindByID(ctx context.Context, id string) (*User, error)
    Save(ctx context.Context, user *User) error
}

type Service struct {
    store Store
}

func NewService(store Store) *Service {
    return &Service{store: store}
}
```

```go
// main.go — composition root
func main() {
    cfg, err := config.Load()
    if err != nil { log.Fatal(err) }

    db, err := gorm.Open(postgres.Open(cfg.DatabaseURL), &gorm.Config{})
    if err != nil { log.Fatal(err) }

    userStore := user.NewPostgresStore(db)
    userService := user.NewService(userStore)
    userHandler := user.NewHandler(userService)

    mux := http.NewServeMux()
    mux.HandleFunc("GET /api/v1/users/{id}", userHandler.Get)

    srv := &http.Server{Addr: fmt.Sprintf(":%d", cfg.Port), Handler: requestID(routerProblems(mux))}
    // graceful shutdown (see below)
}
```

**When to graduate to `google/wire`:** manual wiring exceeds ~30 lines and the dependency graph is static. Avoid runtime DI frameworks (`uber/fx`) unless you need plugin-style lifecycle management.

## Immutable Values

How Go meets [Immutable Values](../architecture.md#immutable-values). `time.Time` is the model: unexported fields, a constructor, and methods like `Add` that return a new value.

- **A value with an invariant has unexported fields** — a `NewX(...) (X, error)` constructor validates every field, and accessors read them. No setters, and no exported fields that let a caller skip the constructor
- **A change is a value-receiver `WithY` method** — the receiver is already a copy, so set the field on it and return it; a `WithY` that can break an invariant returns `(X, error)`
- **A copied struct shares its slices and maps** — clone them on the way in (`slices.Clone`, `maps.Clone` in the constructor), on the way out (an accessor returns a clone), and before changing one in a `WithY`. Never `append` to the receiver's slice: two `WithY` calls on the same value can write into the same spare capacity
- **Equality** — a struct of comparable fields compares with `==`, unexported fields included. One holding a slice or map isn't comparable, so give it an `Equal` method (`slices.Equal`, `maps.Equal`)
- **Never hand out a pointer to a value something keeps** — a value held in a field, cache or map is returned by value (cloning its slices and maps), so a caller can't change it under its owner. A store returning `*User` from a fresh load is fine: that copy belongs to the caller
- **Wire and storage structs stay exported** — `encoding/json` and Firestore only see exported fields, so a request body or a document is a plain tagged struct ([JSON](code-style.md#json)). The handler or repository converts it with `NewX`, and a constructor error on input is a `422`. Many fields go in a params struct (`NewOrder(OrderParams{…})`) rather than a builder

```go
// internal/order/order.go

// Order is a value: build it with NewOrder, change it with its With methods.
type Order struct {
    id    string
    state State
    tags  []string
}

func NewOrder(id string, state State, tags []string) (Order, error) {
    if id == "" {
        return Order{}, errors.New("order id is empty")
    }
    if !state.Valid() {
        return Order{}, fmt.Errorf("order state %q is unknown", state)
    }
    return Order{id: id, state: state, tags: slices.Clone(tags)}, nil
}

func (o Order) ID() string     { return o.id }
func (o Order) State() State   { return o.state }
func (o Order) Tags() []string { return slices.Clone(o.tags) }

// WithTag returns a copy with tag added; o is unchanged.
func (o Order) WithTag(tag string) Order {
    o.tags = append(slices.Clone(o.tags), tag)
    return o
}

func (o Order) Equal(other Order) bool {
    return o.id == other.id && o.state == other.state && slices.Equal(o.tags, other.tags)
}
```

## Repository Pattern

Define the **interface near the consumer** (service), not the implementation. Each datastore gets its own implementation file.

### PostgreSQL — GORM

```go
// internal/user/postgres.go
type PostgresStore struct {
    db *gorm.DB
}

func NewPostgresStore(db *gorm.DB) *PostgresStore {
    return &PostgresStore{db: db}
}

type User struct {
    ID    uuid.UUID `gorm:"type:uuid;primaryKey"`
    Email string    `gorm:"uniqueIndex;not null"`
    Name  string
}

func (s *PostgresStore) FindByID(ctx context.Context, id string) (*User, error) {
    var u User
    if err := s.db.WithContext(ctx).First(&u, "id = ?", id).Error; err != nil {
        if errors.Is(err, gorm.ErrRecordNotFound) {
            return nil, ErrNotFound
        }
        return nil, fmt.Errorf("find user: %w", err)
    }
    return &u, nil
}
```

### Firestore

```go
// internal/order/firestore.go
type FirestoreStore struct {
    client *firestore.Client
}

type Order struct {
    ID       string     `firestore:"id"`
    State    OrderState `firestore:"state"`    // wire enum (code-style.md)
    Total    int64      `firestore:"total"`    // minor units of Currency
    Currency string     `firestore:"currency"` // ISO 4217
    Items    []Item     `firestore:"items"`
}

func (s *FirestoreStore) FindByID(ctx context.Context, id string) (*Order, error) {
    doc, err := s.client.Collection("orders").Doc(id).Get(ctx)
    if err != nil {
        if status.Code(err) == codes.NotFound {
            return nil, ErrNotFound
        }
        return nil, fmt.Errorf("get order: %w", err)
    }
    var o Order
    if err := doc.DataTo(&o); err != nil {
        return nil, fmt.Errorf("decode order: %w", err)
    }
    return &o, nil
}
```

### BigQuery

Use the official client for analytics/warehouse queries. Keep domain types free of BigQuery-specific types — map in the repository layer.

```go
type Event struct {
    Name string    `bigquery:"name"`
    At   time.Time `bigquery:"event_time"`
}

func (s *BigQueryStore) QueryEvents(ctx context.Context, since time.Time) ([]Event, error) {
    q := s.client.Query("SELECT name, event_time FROM events WHERE event_time > @since")
    q.Parameters = []bigquery.QueryParameter{{Name: "since", Value: since}}
    it, err := q.Read(ctx)
    // iterate rows into []Event
}
```

**Rules:**

- `context.Context` as the **first parameter** on every store/service method
- Domain structs stay storage-agnostic — map Firestore/BigQuery types in the repository
- GORM handles migrations via `AutoMigrate` in dev; use `golang-migrate` or goose for production

## Firestore Modeling

Google's [best practices][fs-best] and [quotas and limits][fs-quotas] pages hold the numbers: document and id sizes, indexed-value limits, write rates. Link them; don't copy the numbers, which change.

- **Random ids** — a document's id is its resource's UUIDv4, `uuid.NewV4().String()`. Call `NewV4`, not `New`, whose algorithm may change. `NewDoc` auto-ids are random too and suit documents the API never names. Never a time-ordered id (UUIDv7, ULID, a timestamp prefix) or a counter: sequential ids hotspot, and an indexed field that only grows, such as `createdAt`, caps a collection's write rate the same way ([best practices][fs-best])
- **Opaque ids** — an id is never a business key (email, slug, SKU, name). A document can't be renamed, so changing that key would mean copying the document, its subcollections and every reference to it. Business keys are fields
- **Uniqueness is a ledger document** — Firestore has no unique constraint. Claim a unique value with a document whose id is the value, normalized and then hashed or encoded to meet the [id rules][fs-quotas], read and created in the same transaction as the resource; a taken claim is a `409`. Changing the value deletes the old claim and creates the new one in one transaction; purging the resource deletes its claims
- **Subcollections don't cascade** — deleting a document leaves its subcollections, still readable by path ([delete data][fs-delete]). Purge is recursive: every subcollection's documents, then the document. Go has no recursive delete; see [Purge](#resource-history--firestore)
- **Indexes live in the repo** — composite indexes and field overrides are defined in `firestore.indexes.json`, or Terraform's `google_firestore_index` and `google_firestore_field`, and deploy from there ([manage indexes][fs-indexes]). The console link in a missing-index error is a hint: add the index to the file instead
- **Denormalize when a read needs it** — copying fields into the documents that are read together is normal Firestore modeling. Each value still has one owning document; update the copies in the same transaction, or from a job that can re-run

```go
// internal/account/firestore.go
var ErrConflict = errors.New("conflict") // 409

type Account struct {
    ID        string    `firestore:"id"`
    Email     string    `firestore:"email"`
    CreatedAt time.Time `firestore:"createdAt"`
}

// Create stores a new account and claims its email in one transaction.
func (s *FirestoreStore) Create(ctx context.Context, email string) (*Account, error) {
    a := &Account{
        ID:        uuid.NewV4().String(),
        Email:     email,
        CreatedAt: time.Now().UTC().Truncate(time.Microsecond),
    }
    accountRef := s.client.Collection("accounts").Doc(a.ID)
    claimRef := s.client.Collection("accountEmails").Doc(ledgerID(email))
    err := s.client.RunTransaction(ctx, func(ctx context.Context, tx *firestore.Transaction) error {
        if _, err := tx.Get(claimRef); err == nil {
            return ErrConflict
        } else if status.Code(err) != codes.NotFound {
            return err
        }
        if err := tx.Create(claimRef, map[string]any{"accountId": a.ID}); err != nil {
            return err
        }
        return tx.Create(accountRef, a)
    })
    if err != nil {
        return nil, err
    }
    return a, nil
}

// ledgerID turns a unique value into a valid document id: normalized, so
// case variants collide, then hashed, so any value meets the id rules.
func ledgerID(email string) string {
    sum := sha256.Sum256([]byte(strings.ToLower(strings.TrimSpace(email))))
    return hex.EncodeToString(sum[:])
}
```

## Resource History — Firestore

How a Firestore resource type that opts in implements [Resource History](../architecture.md#resource-history):

```
books/{id}                 head: fields, revision, state, createdAt, updatedAt
books/{id}/revisions/{n}   revision, createdAt, actor{type, sub}, requestId, schemaVersion, snapshot{…}
```

- **One `RunTransaction` per write** — `tx.Get` the head: missing or `DELETED` is `ErrNotFound` (404). The change function returns a new `Book`, and `Book` is comparable, so `after == h.Book` is the no-op check; a struct with slices or maps uses its `Equal` method ([Immutable Values](#immutable-values)). Nothing changed means no writes and the current revision, whatever `If-Match` says ([Idempotency](../architecture.md#retried-conditional-update)). Otherwise a `revision` that doesn't match `If-Match` is `ErrPreconditionFailed` (412). Then `tx.Set` the head and `tx.Create` the revision. `Create` fails if the document exists, so a revision is never overwritten
- **Commit time** — a zero `serverTimestamp` field resolves to the commit time, the same in both documents, so the head's `updatedAt` equals the revision's `createdAt`
- **Order by the `revision` field**, never the document id, since string ids sort `"10"` before `"9"`: `OrderBy("revision", firestore.Desc)`
- **Exempt `snapshot` from indexing** — a `fieldOverrides` entry in `firestore.indexes.json` with `"collectionGroup": "revisions"`, `"fieldPath": "snapshot"`, `"indexes": []`; a map's subfields inherit the exemption. Cross-resource history runs in BigQuery
- **Immutability is enforced by code only** — IAM applies per database and server SDKs bypass Security Rules, so any identity that can write the database can rewrite history. The repository is the only writer and only ever calls `Create` on revisions
- **Retention is a purge job, not TTL** — a revision's TTL field is fixed when it's written, so TTL would also expire the current revision's copy. The job deletes revisions past the type's cutoff and skips the head's current `revision`
- **Purge** — deleting a document doesn't delete its subcollections, and Go has no recursive delete. Delete the revisions first with `BulkWriter`, check every job's result, list again until none are left, and only then delete the head. `BulkWriter` applies writes neither atomically nor in order, so an unchecked failure leaves orphaned revisions that still hold data

Audit logs: [gcp.md](../gcp.md#resource-history-stores). The BigQuery export and backups: [gcp.md](../gcp.md#encryption-and-erasure).

```go
// internal/book/firestore.go
var ErrPreconditionFailed = errors.New("precondition failed") // 412

// BookState is a wire enum: ACTIVE, ARCHIVED or DELETED.
type BookState string

const BookDeleted BookState = "DELETED"

// Book holds the resource fields; a revision's snapshot is exactly this.
type Book struct {
    Title string    `firestore:"title"`
    State BookState `firestore:"state"`
}

type head struct {
    Book                // embedded: its fields sit at the top level
    Revision  int32     `firestore:"revision"` // a JSON number on the wire
    CreatedAt time.Time `firestore:"createdAt"`
    UpdatedAt time.Time `firestore:"updatedAt,serverTimestamp"` // zero = commit time
}

// Actor is who made the change; Type is USER, OPS or SERVICE.
type Actor struct {
    Type string `firestore:"type"`
    Sub  string `firestore:"sub"`
}

type revision struct {
    Revision      int32     `firestore:"revision"`
    CreatedAt     time.Time `firestore:"createdAt,serverTimestamp"`
    Actor         Actor     `firestore:"actor"`
    RequestID     string    `firestore:"requestId"`
    SchemaVersion int       `firestore:"schemaVersion"`
    Snapshot      Book      `firestore:"snapshot"`
}

// Update applies change to the book. change only returns the new book: it
// runs before the If-Match check, so a stale no-op can be told from a stale change.
func (s *FirestoreStore) Update(ctx context.Context, id string, ifMatch int32,
    actor Actor, requestID string, change func(Book) Book) (int32, error) {
    ref := s.client.Collection("books").Doc(id)
    var rev int32
    err := s.client.RunTransaction(ctx, func(ctx context.Context, tx *firestore.Transaction) error {
        snap, err := tx.Get(ref)
        if status.Code(err) == codes.NotFound {
            return ErrNotFound
        } else if err != nil {
            return err
        }
        var h head
        if err := snap.DataTo(&h); err != nil {
            return err
        }
        if h.State == BookDeleted {
            return ErrNotFound
        }
        after := change(h.Book)
        if after == h.Book { // no-op: no revision, same ETag, even if ifMatch is stale
            rev = h.Revision
            return nil
        }
        if h.Revision != ifMatch {
            return ErrPreconditionFailed
        }
        h.Book = after
        h.Revision++
        h.UpdatedAt = time.Time{}
        rev = h.Revision
        if err := tx.Set(ref, h); err != nil {
            return err
        }
        return tx.Create(ref.Collection("revisions").Doc(strconv.Itoa(int(rev))), revision{
            Revision: rev, Actor: actor, RequestID: requestID, SchemaVersion: 1, Snapshot: h.Book,
        })
    })
    return rev, err
}

// Purge hard-deletes a book: every revision first, then the head.
func (s *FirestoreStore) Purge(ctx context.Context, id string) error {
    ref := s.client.Collection("books").Doc(id)
    for {
        refs, err := ref.Collection("revisions").DocumentRefs(ctx).GetAll()
        if err != nil {
            return err
        }
        if len(refs) == 0 {
            break
        }
        bw := s.client.BulkWriter(ctx) // writes each document at most once
        jobs := make([]*firestore.BulkWriterJob, 0, len(refs))
        for _, r := range refs {
            j, err := bw.Delete(r)
            if err != nil {
                return err
            }
            jobs = append(jobs, j)
        }
        bw.End()
        for _, j := range jobs {
            if _, err := j.Results(); err != nil {
                return fmt.Errorf("purge revision: %w", err)
            }
        }
    }
    _, err := ref.Delete(ctx)
    return err
}
```

## Idempotency — Firestore

How a Firestore service implements [Idempotency](../architecture.md#idempotency):

```
idempotencyKeys/{sha256(type, sub, key)}   requestHash, resource, expiresAt
processedEvents/{sha256(consumer, eventId)}   expiresAt
```

- **The key document goes in the request's `RunTransaction`** — `tx.Get` it first: present with the same `requestHash` is a replay and writes nothing, present with another is `ErrKeyReused` (422). Missing means `tx.Create` it beside the effect. A custom method does the same in its own transaction, recording the path of the resource it acted on. The transaction locks the key document it read, so a concurrent duplicate waits or is retried by `RunTransaction`, then reads the record; if its commit fails with `AlreadyExists` instead, `Create` runs once more and replays
- **Hashed ids** — the caller and the key, or the consumer and the event id, hashed like a [ledger document](#firestore-modeling), so any key meets the [id rules][fs-quotas] and increasing event ids don't hotspot
- **`RunTransaction` may run the function more than once** — reset anything it sets outside itself (`replayOf`) at the top
- **TTL policy on `expiresAt`** for both collections, set in Terraform with `google_firestore_field` (`ttl_config {}`), and the field exempted from indexing (`index_config {}`), since an index on an increasing timestamp caps the write rate ([best practices][fs-best]). TTL deletes a document some time after it expires, and lookups don't check `expiresAt`
- **The handler answers a replay with `http.Redirect(w, r, replayOf, http.StatusSeeOther)`**, which writes no body for a `POST`. A stale-`If-Match` no-op needs nothing here: `Update` returns the current revision ([Resource History](#resource-history--firestore)), and the handler answers `200`
- **An event handler** creates its `processedEvents` document in the transaction that makes its effect. A concurrent duplicate's commit fails with `AlreadyExists` or retries; return the error, the delivery is nacked, and the redelivery finds the record and acks

```go
// internal/book/idempotency.go
var ErrKeyReused = errors.New("idempotency key reused") // 422

const keyTTL = 24 * time.Hour

type idemKey struct {
    RequestHash string    `firestore:"requestHash"`
    Resource    string    `firestore:"resource"`  // the path a replay redirects to
    ExpiresAt   time.Time `firestore:"expiresAt"` // TTL policy field
}

// IdempotencyKey reads the header: a structured-field string, or the bare
// form many clients send. Absent is "", true; anything malformed, an empty
// value included, is a 400.
func IdempotencyKey(r *http.Request) (key string, ok bool) {
    vs := r.Header.Values("Idempotency-Key")
    if len(vs) == 0 {
        return "", true
    }
    v := vs[0]
    if len(v) >= 2 && v[0] == '"' && v[len(v)-1] == '"' {
        v = v[1 : len(v)-1]
    }
    if len(v) == 0 || len(v) > 255 {
        return "", false
    }
    for i := 0; i < len(v); i++ {
        if v[i] < 0x21 || v[i] > 0x7e || v[i] == '"' || v[i] == '\\' {
            return "", false
        }
    }
    return v, true
}

// RequestHash covers the method, the path, the query and the decoded body
// re-encoded. Query().Encode() sorts by name and struct fields marshal in a
// fixed order, so the client's ordering doesn't matter.
func RequestHash(r *http.Request, body any) (string, error) {
    b, err := json.Marshal(body)
    if err != nil {
        return "", err
    }
    target := r.URL.Path + "?" + r.URL.Query().Encode()
    sum := sha256.Sum256(append([]byte(r.Method+" "+target+"\x00"), b...))
    return hex.EncodeToString(sum[:]), nil
}

// keyDocID scopes a key to its caller: one key from two callers is two documents.
func keyDocID(actor Actor, key string) string {
    sum := sha256.Sum256([]byte(actor.Type + "\x00" + actor.Sub + "\x00" + key))
    return hex.EncodeToString(sum[:])
}

// Create stores a new book. When this caller already sent this key with this
// request, it writes nothing and returns the first book's path as replayOf.
func (s *FirestoreStore) Create(ctx context.Context, actor Actor, requestID, key, reqHash string,
    b Book) (id, replayOf string, err error) {
    for attempt := 0; attempt < 2; attempt++ {
        id, replayOf, err = s.create(ctx, actor, requestID, key, reqHash, b)
        if status.Code(err) != codes.AlreadyExists { // a duplicate committed first
            break
        }
    }
    return id, replayOf, err
}

func (s *FirestoreStore) create(ctx context.Context, actor Actor, requestID, key, reqHash string,
    b Book) (id, replayOf string, err error) {
    id = uuid.NewV4().String()
    ref := s.client.Collection("books").Doc(id)
    err = s.client.RunTransaction(ctx, func(ctx context.Context, tx *firestore.Transaction) error {
        replayOf = ""
        if key != "" {
            keyRef := s.client.Collection("idempotencyKeys").Doc(keyDocID(actor, key))
            snap, err := tx.Get(keyRef)
            if err == nil {
                var k idemKey
                if err := snap.DataTo(&k); err != nil {
                    return err
                }
                if k.RequestHash != reqHash {
                    return ErrKeyReused
                }
                replayOf = k.Resource
                return nil
            } else if status.Code(err) != codes.NotFound {
                return err
            }
            if err := tx.Create(keyRef, idemKey{
                RequestHash: reqHash,
                Resource:    "/api/v1/books/" + id,
                ExpiresAt:   time.Now().UTC().Add(keyTTL),
            }); err != nil {
                return err
            }
        }
        // The head and revision 1, as Update writes them (Resource History)
        return createHead(tx, ref, b, actor, requestID)
    })
    if replayOf != "" {
        id = ""
    }
    return id, replayOf, err
}
```

## Error Catalog

Centralize domain errors. Handlers map them to RFC 9457 problem responses (see [Error Responses](../architecture.md#error-responses-rfc-9457)):

```go
var (
    ErrNotFound     = errors.New("not found")
    ErrUnauthorized = errors.New("unauthorized")
)

const problemBase = "https://api.example.com/problems/"

// Problem is an RFC 9457 problem details object.
type Problem struct {
    Type     string       `json:"type"`
    Title    string       `json:"title"`
    Status   int          `json:"status"`
    Detail   string       `json:"detail,omitempty"`
    Instance string       `json:"instance,omitempty"`
    Errors   []FieldError `json:"errors,omitempty"`
}

// FieldError is one item of the "errors" extension. Set exactly one locator.
type FieldError struct {
    Detail    string `json:"detail"`
    Pointer   string `json:"pointer,omitempty"`
    Parameter string `json:"parameter,omitempty"`
    Header    string `json:"header,omitempty"`
}

func (p *Problem) Error() string { return p.Title + ": " + p.Detail }

// StatusProblem is the about:blank problem for a status code alone.
func StatusProblem(status int) *Problem {
    return &Problem{Type: "about:blank", Title: http.StatusText(status), Status: status}
}

func NotFound(resource string) *Problem {
    p := StatusProblem(http.StatusNotFound)
    p.Detail = resource + " not found"
    return p
}

func Validation(errs ...FieldError) *Problem {
    return &Problem{
        Type:   problemBase + "validation-error",
        Title:  "Request validation failed",
        Status: http.StatusUnprocessableEntity,
        Detail: "One or more fields are invalid",
        Errors: errs,
    }
}
```

Constructors leave `Instance` empty: `writeProblem` fills it with the request id as a URN (`urn:uuid:…`), the same id as the `{Product}-Request-Id` header ([security.md](security.md#request-id)).

**Layers:**

1. **Service** — returns domain errors (`ErrNotFound`, `*Problem`)
2. **Handler** — maps errors to a `*Problem` and writes it with `writeProblem(w, r, p)`, which sends `application/problem+json` with the request id as `instance` (see [security.md](security.md#error-boundaries))
3. **Middleware** — catches unexpected panics/errors, logs, returns an `about:blank` 500 problem

## Health

The rules are in [architecture.md](../architecture.md#health). One `internal/health` package serves every service in a repo: a `Monitor` that keeps the check results, and a `Handler` that serves the three paths from them.

| Rule | Go |
|---|---|
| Cached, refreshed in the background | `Monitor.Run(ctx)`: a round at once, then a `time.Ticker` every interval, started with `go monitor.Run(ctx)` from `main` |
| Early round when stale | `Monitor.Fresh(ctx)`, called by the handler before it reads the cache: runs a round only when the last one finished more than an interval ago, and waits for it under `context.WithTimeout(r.Context(), 500*time.Millisecond)`, so a hung dependency can't outlast a probe's timeout |
| Concurrent | `sync.WaitGroup.Go` per probe, results written to a slice by index |
| Coalesced | `golang.org/x/sync/singleflight`: `DoChan("round", ...)`, so the ticker and every stale request share one round. The function re-checks the last round's time under the mutex first and returns if one just finished, since `singleflight` forgets the key the moment a round ends. The round runs on `context.WithoutCancel(ctx)`, so a request that gives up doesn't cancel it for the others |
| Per-check timeout the round enforces | `context.WithTimeout`, plus a `select` on the probe's result channel (buffered, `make(chan error, 1)`, so a late probe's send never blocks) and `ctx.Done()`, so a probe that ignores its context costs only its own goroutine |
| Panic isolated | A deferred `recover()` in the goroutine that calls the probe, mapped to `output: "panic"` |
| Breaker | A `failures` count and an `openUntil` time per probe, under the monitor's mutex; none for a `Self` probe |
| Self checks | `Probe.Self`: the handler sets `status: fail` and writes `503` when any `Self` probe's last result is `fail`, and `200` otherwise |
| Errors private | `output` from a `switch` on `errors.Is(err, context.DeadlineExceeded)` and the panic sentinel; the error itself goes to `slog` |

```go
type Probe struct {
	Check func(ctx context.Context) error // nil when the dependency answers
	Name  string                          // the key under checks: firestore, billing
	Type  ComponentType                   // Datastore, Component or System
	Self  bool                            // tests this instance only: a fail makes the document fail and the paths 503
}

func (m *Monitor) round(ctx context.Context) {
	ch := m.rounds.DoChan("round", func() (any, error) {
		m.runProbes(context.WithoutCancel(ctx))
		return nil, nil
	})
	select {
	case <-ch:
	case <-ctx.Done():
	}
}

func (m *Monitor) runProbes(ctx context.Context) {
	results := make([]Check, len(m.probes))
	var wg sync.WaitGroup
	for i, p := range m.probes {
		wg.Go(func() { results[i] = m.checkOne(ctx, p) }) // breaker, timeout, recover
	}
	wg.Wait()
	m.mu.Lock()
	defer m.mu.Unlock()
	for i, p := range m.probes {
		m.results[p.Name] = results[i]
	}
	m.lastRun = m.clock.Now()
}
```

The handler registers the paths on the service's mux. A `GET` pattern also answers `HEAD`. Each path also gets a method-less pattern that answers `405` with `Allow: GET, HEAD`: `ServeMux` would send its own `405` only when no other pattern matches, so a catch-all (`/`, `/{path...}`) would otherwise take `POST /health`. The exact path is more specific than the catch-all, and the `GET` pattern more specific than the exact path, so each request lands on the right one. Write the `405` as a problem response ([Router Errors](#router-errors)):

```go
func (h *Handler) Register(mux *http.ServeMux) {
	mux.HandleFunc("GET /health", func(w http.ResponseWriter, r *http.Request) {
		h.serve(w, r, wantsHTML(r.Header.Get("Accept")))
	})
	mux.HandleFunc("GET /health.json", func(w http.ResponseWriter, r *http.Request) { h.serve(w, r, false) })
	mux.HandleFunc("GET /health.html", func(w http.ResponseWriter, r *http.Request) { h.serve(w, r, true) })
	for _, path := range []string{"/health", "/health.json", "/health.html"} {
		mux.HandleFunc(path, methodNotAllowed("GET, HEAD")) // sets Allow, writes a 405 problem
	}
}
```

- **The build** — `-ldflags "-X"` values ([versioning-platforms.md](../versioning-platforms.md#baked-in-values)) into package variables, gathered into one `Build` struct with `json:",omitempty"` on `<app>Version`; `environment` is the exception, read from configuration
- **Test it with a fake clock** — the interval, breaker cooldown and `checkedAt` all read an injected `Clock`, so a test drives them without sleeping; a probe whose `Check` blocks on a channel proves the round runs probes concurrently and doesn't wait past the timeout
- **`wantsHTML`** — the most specific matching `Accept` range sets each type's quality; `text/html` must beat both JSON types strictly, so `*/*`, an empty header and a tie stay JSON

## Graceful Shutdown

```go
ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
defer stop()

go func() {
    if err := srv.ListenAndServe(); err != nil && !errors.Is(err, http.ErrServerClosed) {
        slog.Error("server error", "err", err)
    }
}()

<-ctx.Done()
shutdownCtx, cancel := context.WithTimeout(context.Background(), 10*time.Second)
defer cancel()
if err := srv.Shutdown(shutdownCtx); err != nil {
    slog.Error("shutdown error", "err", err)
}
```

## Constructor Injection + Factory Builder

For larger apps, extract wiring into a factory function — still manual, still explicit:

```go
type App struct {
    UserHandler *user.Handler
    Server      *http.Server
}

func NewApp(cfg config.Config) (*App, error) {
    db, err := gorm.Open(postgres.Open(cfg.DatabaseURL), &gorm.Config{})
    if err != nil { return nil, err }

    userStore := user.NewPostgresStore(db)
    userService := user.NewService(userStore)
    userHandler := user.NewHandler(userService)

    mux := http.NewServeMux()
    mux.HandleFunc("GET /api/v1/users/{id}", userHandler.Get)

    return &App{
        UserHandler: userHandler,
        Server:      &http.Server{Addr: fmt.Sprintf(":%d", cfg.Port), Handler: requestID(routerProblems(mux))},
    }, nil
}
```

[fs-best]: https://docs.cloud.google.com/firestore/native/docs/best-practices
[fs-delete]: https://docs.cloud.google.com/firestore/native/docs/manage-data/delete-data
[fs-indexes]: https://firebase.google.com/docs/firestore/query-data/indexing
[fs-quotas]: https://docs.cloud.google.com/firestore/quotas
