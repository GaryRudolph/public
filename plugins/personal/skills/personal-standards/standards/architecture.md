# Architecture Standards

Contents:

- [Core Principles](#core-principles), [Starting New Projects](#starting-new-projects), [Repo Layout](#repo-layout), [Toolchain Floor and Pin](#toolchain-floor-and-pin), [CI Configuration](#ci-configuration)
- [Layered Architecture](#layered-architecture), [Dependency Management](#dependency-management), [Immutable Values](#immutable-values), [Error Handling Layers](#error-handling-layers)
- [API Design](#api-design): the standards table, then house conventions (lowerCamel JSON, strict decoding, custom methods, `/health`, success envelope)
- [Health](#health): one document from every service and static site, up versus operating, cached dependency checks, deploy verification
- [Error Responses (RFC 9457)](#error-responses-rfc-9457), [Hidden Resources](#hidden-resources), [Custom Headers](#custom-headers), [Timestamps](#timestamps)
- [Resource State](#resource-state) (wire enums, soft delete), [Protobuf](#protobuf), [Resource History](#resource-history), [Idempotency](#idempotency) (retried creates and updates, async operations, event handlers), [Activity Log](#activity-log)
- [Environment Domains](#environment-domains), [Tenancy](#tenancy) (accounts, organizations, memberships, roles), [Tenant Admin and Ops](#tenant-admin-and-ops), [State Management](#state-management)

## Core Principles

- **Solve the current problem** — don't build for hypothetical futures; only abstract when it's low effort or you have 3+ concrete examples
- **Prefer boring technology** — established patterns and libraries over novel approaches
- **Prefer published standards** — an RFC first; then a mature IETF draft or widely adopted spec (OpenAPI, JSON Schema, OAuth, SemVer); only then a house convention, labeled as one in the standard
- **Separation of concerns** — business logic separate from presentation; data access separate from business logic; configuration separate from code
- **Keep things consistent** - it's better to be consistent, even if it's less than ideal, than have 5 different variants

## Starting New Projects

When scaffolding a new project, repo, package, or service, start on current versions — not whatever your training data or muscle memory suggests.

- **Check current versions before pinning** — for every language, runtime, framework, SDK, API, build tool, and library, look up the latest stable release. Use WebSearch, official release notes, and registry tools (`npm view <pkg> version`, `pip index versions <pkg>`, `gem outdated`, `cargo search`, GitHub releases, vendor changelogs). Agent training data is routinely 6–24 months stale; verify, don't guess.
- **Pin to the latest stable** — not pre-release, beta, RC, or nightly. Use a pre-release only with a documented reason (e.g., a required feature, framework lifecycle, ecosystem maturity).
- **"Boring" applies to the choice, not the version** — "prefer boring technology" means picking proven *stacks* (React, Django, FastAPI, Spring, Postgres, Rails), not stale *versions*. Pick the boring stack, then start it on its latest stable release.
- **Record the version baseline** — capture the chosen versions in the obvious place (`package.json`, `pyproject.toml`, `Gemfile`, `go.mod`, `.tool-versions`, `Dockerfile` base image, `README` "Requirements" section). Future upgrades need a clear starting point.
- **Re-check on every new repo** — versions move fast. Don't copy a stack snapshot from a six-month-old sibling project; re-verify each time.
- **Check end-of-life dates** — avoid pinning to a runtime or framework version that's within ~6 months of EOL (e.g., Node LTS schedule, Python's status page, framework support matrices).

Does not apply to existing repos — established projects follow their own upgrade cadence and version policy (see [versioning.md](versioning.md)).

**Repo shape: a monorepo by default.** A product is one repo, laid out as [Repo Layout](#repo-layout) says: services, apps, web, specs, and the release-relevant resources inside its projects (tables, indexes, schemas, queues, its own service config). The exceptions are the public half of open core, a narrowly targeted OSS library, and the organization's infrastructure repo ([infrastructure.md](infrastructure.md)). OSS starts as its own repo that the product consumes as a published package, and CI goes affected-only when CI time starts to hurt, not before ([solo.md](solo.md#repos-monorepo-by-default)).

## Repo Layout

A repo's top-level folders are its components, named from this table. A folder appears with its first code. New repos and new folders follow it; an existing repo is renamed only when the Owner asks, since paths reach CI, deploy identities and tags.

| Folder | Holds |
| --- | --- |
| `api/` | The API's services |
| `api/contract/` | The API's definition: OpenAPI, Protobuf or JSON Schema, whatever the format |
| `api/fake/` | A runnable stand-in for the API, so clients build and test without the real one |
| `api/conformance/` | The suite both the fake and the real API pass |
| `web/` | Web apps (never `app/`, `console/`, `frontend/` or `spa/`) |
| `site/` | The marketing and docs site |
| `apple/` | Every Apple platform, even when only one ships (never `ios/` or `mac/`) |
| `android/` | Android apps |
| `cli/` | The command-line tool, in any language |
| `action/` | The source of a GitHub Action |
| `shared/` | Code two or more components use |
| `tests/` | Integration tests and fixtures that span components, nothing else; other tests stay with their code ([testing.md](testing.md)) |
| `infra/`, `design/`, `branding/`, `scripts/`, `specs/`, `runbooks/` | Support, each at the root |

Anything else that ships takes the plain name of what it is (`mcp/`, `vscode/`).

- **One sits in the folder, several nest** — a single web app is `web/`; with several, each is `web/<name>/`, and the same for `api/`, `apple/`, `android/` and `cli/`. No `apps/`, `services/` or `packages/` level in between. When a second is already planned (ops usually is), nest from the start: `web/app/` beside the coming `web/ops/`
- **Ops nests by stack** — the ops plane is `api/ops/` and `web/ops/`, so each half shares code with its own stack. They still serve one origin ([Tenant Admin and Ops](#tenant-admin-and-ops))
- **`shared/` sits in the lowest folder that holds everything using it** — `web/shared/<lib>/` for web apps, the root `shared/<lib>/` across components. In Go it is `internal/`, placed the same way, because the compiler enforces it ([go/architecture.md](go/architecture.md#project-layout)). Not `lib/`, `libs/`, `common/` or `packages/`
- **Open core is two repos with the same folder names** — `<project>` is public, `<project>-commercial` is private. A definition lives once: a public API's `api/contract/`, `api/fake/` and `api/conformance/` are in the public repo, and the private one consumes them from a release. A private API keeps its `api/contract/` in the private repo
- **A marketplace that needs its own repo gets a mirror** — `<project>-action` for the [GitHub Marketplace][gh-marketplace], which wants a public repo with one `action.yml` at its root. The source stays in `action/`; the release pipeline is the mirror's only writer, and it takes no PRs
- **A library with one component skips all this** — a narrow OSS library keeps its code at the root, one manifest, no component folders

Each component's version and tags: [versioning.md](versioning.md#components).

## Toolchain Floor and Pin

A runtime or build tool has two versions that mean different things, so they live in different files:

- **Floor** — the oldest version the code supports; a contract with whoever consumes it. Declare it where the ecosystem enforces it: `engines` in `package.json`, the `go` directive in `go.mod`, `requires-python` in `pyproject.toml`, `rust-version` in `Cargo.toml`, `minSdk`.
- **Pin** — the version you build, test, and release with. Declare it in the version manager's file: `.nvmrc`, `.go-version`, `.python-version`, `rust-toolchain.toml`, `.tool-versions`.

Go, Rust, Python and Android all split it this way; follow the ecosystem rather than collapsing the two.

- **`doctor` errors below the floor and warns below the pin** — in `triage.yaml`, `version:` is the floor and `recommended_from:` reads the pin file. A contributor on a supported but older version gets `[!]`, not `[✗]`; `--strict` makes it an error where a job must run on the pin. Triage releases before `recommended_from` ignore it and check the floor alone.

  ```yaml
  - tool: node
    version: ">=22"            # floor: engines.node
    recommended_from: .nvmrc   # pin: 26.2.0, warn below it
  ```

- **CI builds on the pin and tests the floor** — at least one CI cell runs the tests on the floor version, or the floor is a claim, not a contract. CI's doctor job runs on the pin with `make doctor STRICT=1` (`triage --strict`, or the action's `strict` input) on triage 0.5 or later (`lolay/triage-action@v0.5`), so a CI that drifts off the pin fails instead of warning; an older triage ignores `recommended_from`, which leaves strict nothing to fail. `--strict` fails every warning, so that job's profile lists only what CI needs; floor cells run the tests, not a strict doctor, and local runs stay lenient.
- **Raising the floor is a breaking change; bumping the pin isn't** — raise the floor on purpose, usually at the floor version's end of life, in a minor or major release ([versioning.md](versioning.md)), never as a side effect of a dependency bump. Don't let a dependency bot move it.
- **Each version has one source** — CI and docs read the pin file or point to it rather than restating it. Triage can't read `engines` or `go.mod`, so the floor is a literal in `triage.yaml`; list `triage.yaml` among the files to change when the floor moves.
- **No consumers, no separate floor** — a deployed service or internal tool that nothing else builds against can treat the pin as the floor (`version_from:` alone, error below it).

## CI Configuration

Non-secret values a workflow needs (cloud project ids, workload identity provider paths, deploy service account emails, API origins, public web config such as a Firebase web API key) are committed to the repo, not kept in GitHub Actions variables. Secrets stay secrets ([security.md](security.md#secrets-management)).

- **Why** — an unset or empty `vars.X` expands to an empty string without complaint, and a change to one leaves no review and no history. A committed value can't be silently unset, changes through a PR, and is the value a local `make` run uses too. A value that ships in a browser bundle, or that an identity provider's conditions already scope, gains nothing from being hidden in repo settings
- **One `KEY=value` file per environment** — `deploy/dev.env` and `deploy/prod.env`, or a single `.github/ci.env` when nothing varies by environment (per deployable, in a monorepo whose deployables target different projects). Files are per named environment, not per deploy: a preview deploy derives its values from its environment's file and its own id. The Makefile `include`s it and exports build-time values only to the targets that need them, so a developer's local `.env` overrides still win. CI loads it with `make -s deploy-env ENVIRONMENT=<env> >> "$GITHUB_ENV"` and reads `${{ env.X }}` or the shell variable. Set `ENVIRONMENT` and the job's `environment:` from the same value, so dev secrets never meet prod config
- **Keep the file to what both readers parse the same way** — GitHub's `$GITHUB_ENV` parser and make's `include`. `make lint` checks it, so pre-commit and CI do too: LF line endings and a final newline; no quotes, whitespace, `$`, `#`, `\` or backticks in values; no empty values; no duplicate or reserved keys (`GITHUB_*`, `RUNNER_*` and `NODE_OPTIONS`, which [`$GITHUB_ENV` refuses][gh-env], and names the Makefile uses); the same keys in every environment unless a written exception says otherwise. Add the cross-checks that are cheap: the deploy service account lives in the project, origins end in the environment's domain ([Environment Domains](#environment-domains)). A value that can't fit goes in its own committed file, with its path in the env file
- **Required config still fails loudly where it's read** — the file keeps a value from going missing in settings, but a typo in `${{ env.X }}` is as empty as an unset variable. Shell steps use `${X:?}`, builds and apps reject missing required config at startup as they do secrets, and anything gated on config fails closed without it ([dev-only auth shortcuts](security.md#authorization))
- **The repo holds a copy, not the source** — Terraform outputs, or whatever created the resource, stay the source of truth. Each repo keeps its own copy and syncs it by hand in a PR; no shared action or Terraform-managed variables for values that change about once per project. A stale value fails at deploy; a valid but wrong one is what the cross-checks are for
- **A public repo publishes it** — fine for anything already public, and for infrastructure identifiers only when the control behind them doesn't depend on their staying hidden. GCP specifics: [gcp.md](gcp.md#ci-identity)

A GitHub variable is still the right call for a value that must change without a commit (a kill switch, or one set out of band), one a documented decision keeps out of git, or an org-wide value that sits beside the org secret it pairs with, like the secrets App's client id ([secrets/estate.md](secrets/estate.md#the-consumer-step)). An empty value as an off switch isn't one of them: that's the failure this rule exists to stop, so commit an explicit `true` or `false` key.

## Layered Architecture

```
┌─────────────────────────────────────┐
│     Presentation Layer              │  UI, Controllers, APIs
├─────────────────────────────────────┤
│     Business Logic Layer            │  Services, Domain Logic
├─────────────────────────────────────┤
│     Data Access Layer               │  Repositories, DAOs
├─────────────────────────────────────┤
│     Infrastructure Layer            │  Database, External APIs
└─────────────────────────────────────┘
```

Each layer only depends on layers below it. Never skip layers.

## Dependency Management

### Constructor Injection + Factory Builder

All dependencies via constructor. A single factory builder (composition root) wires everything. Classes never create their own collaborators.

- Classes are **testable** — call the constructor with mocks, no framework needed
- The **factory is the only place** that knows about concrete types
- Swapping an implementation requires changing one line in the factory

### Dependency Direction

High-level modules depend on abstractions (interfaces/protocols), not concrete implementations.

## Immutable Values

A value is data: a domain object, a request or response body, a message, config, a UI state. It's built whole and never changes; a change makes a new value. That's the default for every type whose job is to hold data.

- **A shared value needs no lock** — any number of threads, tasks or coroutines can read it, and none of them sees a half-applied update
- **A retry can't half-apply a change** — the new value is built beside the old one and replaces it in one assignment or one write, so a failure partway leaves the old value whole, and the retry starts from the same input and builds the same result
- **Equality is the change check** — values with the same fields are equal, so the [no-op write](#resource-history) check is a plain `==` between the value before and after ([Go](go/architecture.md#resource-history--firestore) relies on it)

Rules:

- **Whole at construction** — the constructor or factory takes every field, validates them, and returns a valid value or fails. No setters, no empty constructor followed by `setX` calls, and no partly built object handed to anyone. An optional field gets its default in the constructor, not from a later set
- **A change returns a new value** — through a copy-with (`copy()`, `dataclasses.replace`, a `withX` method) that runs the same validation as the constructor, leaving the old value untouched for anyone still holding it
- **Collections inside are read-only too** — a frozen object holding a mutable list isn't frozen. Use the language's read-only or immutable collection type, and copy a caller's collection on the way in (or take a type that can't be mutable) rather than keep their reference
- **Builders only where a constructor would be unreadable** — many fields, several optional. Languages with named arguments and defaults (Kotlin, Swift, Python) rarely get there, and Go passes a params struct to its constructor instead. A builder is seeded from the previous value (`toBuilder()`), validates in `build()`, and is never passed around half-built. Generated protobuf messages in Kotlin and Java already work this way
- **Mutation lives behind an owner** — things with identity and a lifecycle aren't values: an ORM entity, a store or view model holding the current state, a cache, a connection pool, a builder, a local accumulator inside one function. Each keeps its mutation private and hands out values: a view model publishes an immutable state and replaces it whole, and an API response is built as a value from the entity

| Language | Value | Change | Collections |
|---|---|---|---|
| [Python](python/architecture.md#immutable-values) | `@dataclass(frozen=True, slots=True)`, or a Pydantic model with `frozen=True` | `dataclasses.replace`, or the model's `replace` (never `model_copy(update=…)`, which skips validation) | `tuple`, `frozenset`, `Mapping` |
| [Kotlin](kotlin/code-style.md#immutable-values) | `data class` with `val` only, validated in `init` | `copy()` | `ImmutableList`, `ImmutableMap`, `ImmutableSet` (kotlinx.collections.immutable); `List`, `Map`, `Set` in wire DTOs |
| [Swift](swift/code-style.md#immutable-values) | `struct` with `let` | a `with…` method returning a copy | `Array`, `Dictionary`, `Set` (value types) |
| [Go](go/architecture.md#immutable-values) | a value type with unexported fields and a `NewX` constructor | a value-receiver `WithY` method returning a copy | `slices.Clone`, `maps.Clone` on the way in and out |

## Error Handling Layers

1. **Service Layer** — throws domain-specific errors
2. **Controller Layer** — catches and transforms to HTTP problem responses ([Error Responses](#error-responses-rfc-9457)) or UI dialogs
3. **Global Handler** — catches unexpected errors, logs, returns an opaque `500` problem

## API Design

Build on the published HTTP and JSON standards; house conventions only fill the gaps they leave. Google's AIPs aren't authoritative: one is cited only where a rule matches it, and a rule that departs from them is a labeled house convention.

| Concern | Rule | Spec |
|---|---|---|
| Methods and status codes | Use methods as defined (safe, idempotent); return the most specific status code | [RFC 9110] |
| Creates | `201 Created`, a `Location` header naming the new resource, and the resource in the body | [RFC 9110] §9.3.3, §15.3.2 |
| Hidden resources | `404` when the caller may not read the resource; `403` only when it can read it but may not do this — see [Hidden Resources](#hidden-resources) | [RFC 9110] §15.5.4 |
| Optimistic concurrency | `ETag` on reads, `If-Match` on writes, `412` on mismatch; a resource with history uses its `revision` ([Resource History](#resource-history)) | [RFC 9110] §13 |
| Retries | A write is safe to repeat by construction, or with the `Idempotency-Key` clients send on every `POST`, whose replay is `303 See Other` to the resource; a retried update whose change is already there is `200`; async work is `202` and an operation — see [Idempotency](#idempotency) | [draft-ietf-httpapi-idempotency-key-header], [RFC 9110] §13.1.1, §15.3.3, §15.4.4 |
| Errors | `application/problem+json` for every error the app generates, the router's `404` and `405` included — see [Error Responses](#error-responses-rfc-9457) | [RFC 9457] |
| JSON | UTF-8, no duplicate keys; integer fields that can exceed ±2^53 (any int64) and exact decimals (money) are strings, whatever the value | [RFC 8259], [RFC 7493] (I-JSON) |
| Timestamps | UTC with `Z` (`2026-09-30T17:04:00Z`) in JSON bodies and query parameters — see [Timestamps](#timestamps) | [RFC 3339], [RFC 9557] |
| IDs | UUIDv4 (random), never time-ordered | [RFC 9562] |
| Partial updates | `PATCH` with `application/merge-patch+json` | [RFC 7396] |
| Field locations | JSON Pointer (`#/items/0/quantity`) | [RFC 6901] |
| Retiring a contract version | `Deprecation` and `Sunset` headers on every response from the old version | [RFC 9745], [RFC 8594] |
| Custom headers | A standard header if one fits; otherwise `{Product}-Name` (`Example-Request-Id`), never `X-` — see [Custom Headers](#custom-headers) | [RFC 9110] §16.3.2.1, [RFC 6648] §3 |
| Contract description | OpenAPI document for every public API; output-only fields (`id`, `state`, `createdAt`) are `readOnly` | [OpenAPI] 3.1 or later |
| Second payload format | Protobuf, interoperating with JSON through ProtoJSON — see [Protobuf](#protobuf) | [ProtoJSON] |

Two IETF drafts cover common gaps; move to the RFC once each publishes. `Idempotency-Key` for safely retried `POST`s ([draft-ietf-httpapi-idempotency-key-header]) is part of every `POST` ([Idempotency](#idempotency)). Follow the `RateLimit` / `RateLimit-Policy` response headers ([draft-ietf-httpapi-ratelimit-headers]) when you need them.

**House conventions** — no standard covers these; keep them consistent:

- **Plural collections** — `/users`, not `/user`
- **Major version in the URL** — `/api/v1/users` (see [versioning.md](versioning.md))
- **lowerCamel member names** — every JSON key is lowerCamel, acronyms written as words (`photoUrl`, `accountId`; never `photoURL` or `account_id`), whatever the server language. It's ProtoJSON's default too
  - **Snake input** — a server may also accept the snake spelling (`account_id`): ProtoJSON parsers must, and Pydantic's `validate_by_name` does. Neither servers nor clients send it
  - **Only the wire is camel** — Go fields, Python attributes, SQL columns and `.proto` fields keep their own case. Swift, Kotlin and TypeScript need nothing for names without acronyms (Swift's `userID` needs a `CodingKeys` entry, [swift/code-style.md](swift/code-style.md#json-codable)); Go needs a tag per field, as it would for snake; Python needs one shared Pydantic base model (`alias_generator=to_camel`, `serialize_by_alias=True`, `validate_by_name=True`)
  - **Inside strings too** — sort and filter parameters name fields by their wire name, and an unknown name is a `422`
  - **Exceptions** — members another spec defines keep its spelling (OAuth's `access_token`, RFC 9457's members), and map keys that hold user data stay as sent
- **Enum values** — unprefixed `UPPER_SNAKE` strings (`"ACTIVE"`), case-sensitive, never integers ([Resource State](#resource-state))
- **Strict decoding** — an unknown request member, or one that's output-only, is a `422` validation problem with a `pointer` to it, never silently dropped. [AIP-203] differs: it clears output-only input without an error. ProtoJSON parsers reject unknown fields by default
- **Custom methods** — an operation that isn't create, get, list, update or delete is a colon method: `POST /books/{id}:archive`, with a lowerCamel verb, and `GET` for one that only reads ([AIP-136] matches). Go's `ServeMux` wildcards must be whole segments, so `/books/{id}:archive` doesn't parse: route `POST /books/{id}` and split the segment on its last `:`
- **`/me` is a lookup** — `GET /api/v1/me` is read-only and returns the caller's ids for that user context (`{ "data": { "accountId": "…" } }`). Every other read and write goes through `/accounts/{id}`, and nothing nests under `/me`
- **Health** — `/health`, `/health.json` and `/health.html`, outside `/api/vN`, auth and the envelope: `200` whatever the dependencies are doing, `503` only when a self check finds this instance broken, with checks read from a cache ([Health](#health))
- **No fixed path segment ends in `z`** — no `/healthz` or `/readyz`: Cloud Run reserves some paths ending in `z` and recommends avoiding them all ([Cloud Run reserved paths])
- **Success envelope** — every success response except the health paths, with pagination state in `meta`:

```json
{ "data": { }, "meta": { } }
```

The closest published envelope is [JSON:API]. We don't adopt it: it wraps every resource in `type` / `id` / `attributes` / `relationships`, and its `errors` format isn't RFC 9457.

## Error Responses (RFC 9457)

Every error response is a Problem Details object ([RFC 9457]) sent with `Content-Type: application/problem+json`.

| Member | Rule |
|---|---|
| `type` | Absolute URI naming the problem: `https://<api-host>/problems/<kebab-slug>`. The only field clients branch on. Use `about:blank` when the status code says everything (plain `404`, `405`, `500`) |
| `title` | Short summary, identical for every occurrence of a `type`; the status phrase (`Not Found`) for `about:blank` |
| `status` | Must equal the HTTP status code |
| `detail` | Human-readable explanation of this occurrence. Clients never parse it |
| `instance` | The request id as a URN (`urn:uuid:…`): the same id as the `{Product}-Request-Id` header ([Custom Headers](#custom-headers)) and the log |

- **Every error the app generates** — the router's `404` for an unknown path and `405` for a wrong method are problems too, and a `405` keeps its `Allow` header ([RFC 9110] §15.5.6). Framework defaults aren't problems: Go's `ServeMux` writes `text/plain`, and chi writes a `text/plain` `404` and an empty `405`. Wrap the router rather than replace its handlers, which set `Allow` ([go/architecture.md](go/architecture.md#router-errors))
- **Errors from before the app** — a load balancer, CDN or proxy that fails before the app runs can't send a problem. Clients treat an error response whose body isn't `application/problem+json` as `about:blank` with that status
- **No `code` member** — `type` is the identifier; a second one drifts
- **Extension members for machine-readable data** — values a client acts on go in members the problem type defines (names of three or more letters, digits, or `_`), never in `detail`
- **Multiple errors of one type** — validation failures return one problem with an `errors` array. Each item has `detail` plus exactly one locator: `pointer` (JSON Pointer into the request body), `parameter` (query or path parameter name), or `header` (request header name). The locator names match JSON:API's
- **Different types, one problem** — when unrelated problems occur together, return the most relevant or urgent one (RFC 9457 §3). No generic "batch" type
- **`400` vs `422`** — `400` when the body can't be parsed; `422` when it parses but fails validation, including an unknown or output-only member ([strict decoding](#api-design))
- **`5xx` is opaque** — `about:blank` with a generic `detail`; never stack traces, SQL, or upstream messages. Log the full error under the `instance` id
- **Clients** (Swift, Kotlin) map `type` to a domain error and localize from `type`, not `detail`

A single problem, with an extension member:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Example-Request-Id: 180de92f-24c9-4f35-8c8f-372da5353e24

{
  "type": "https://api.example.com/problems/order-not-cancellable",
  "title": "Order can't be cancelled",
  "status": 409,
  "detail": "Order d221cf76-2e34-4dc2-b6b0-99a61522eaef has already shipped",
  "instance": "urn:uuid:180de92f-24c9-4f35-8c8f-372da5353e24",
  "state": "SHIPPED"
}
```

Several validation errors in one response:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Example-Request-Id: df6c8512-3986-4bab-a568-91e65e6c62a4

{
  "type": "https://api.example.com/problems/validation-error",
  "title": "Request validation failed",
  "status": 422,
  "detail": "One or more fields are invalid",
  "instance": "urn:uuid:df6c8512-3986-4bab-a568-91e65e6c62a4",
  "errors": [
    { "detail": "must be at least 1", "pointer": "#/items/0/quantity" },
    { "detail": "must be an ISO 4217 currency code", "pointer": "#/currency" },
    { "detail": "is output-only", "pointer": "#/state" },
    { "detail": "must be true or false", "parameter": "preview" }
  ]
}
```

## Hidden Resources

A caller who may not read a resource gets `404`, the same answer as for one that doesn't exist, so its existence doesn't leak. [RFC 9110] §15.5.4 allows exactly this.

- **`401` first** — a request without valid credentials is `401` with `WWW-Authenticate` ([RFC 9110] §15.5.2), whatever it targets
- **`403` only for visible resources** — the caller can read the resource but may not do this to it
- **Authorization before other checks** — it runs first, in the service layer ([security.md](security.md#authorization)), before preconditions (`412`), conflicts (`409`), replays (`303` or `200`, [Idempotency](#idempotency)) and validation that depends on the stored resource (`422`), whose answers would otherwise confirm the resource exists
- **Not shared-cacheable** — `404` is heuristically cacheable ([RFC 9110] §15.1), so a `404` that depends on the credential keeps the API's `no-store` default, or sends `Vary` on that credential ([security.md](security.md#api-security))

## Custom Headers

Use a standard header when one fits (`Authorization`, `traceparent`, `Idempotency-Key`, `RateLimit`, `Deprecation`). Otherwise [RFC 9110] §16.3.2.1 says to prefix a limited-use field with the application's name ("Foo-Desc") and never with `X-`, and [RFC 6648] §3 suggests the organization's name. Which name is a house convention:

- **Namespace** — the product name users see, shared by every service in the product (`Example-`, not `ExampleApi-`). Use the company name only for a header that spans products
- **Spelling** — letters, digits and hyphens, Title-Case, acronyms as words (`Example-Request-Id`). Read names case-insensitively: HTTP/2 sends them lowercase ([RFC 9113] §8.2)
- **Permanent** — a shipped header name never changes
- **Existing `X-` headers** — registered and platform headers (`X-Content-Type-Options`, `X-Forwarded-For`) are used as they are; the rule covers new names
- **Request id** — `{Product}-Request-Id: <uuid>` on every response the service generates, minted by the service and never read from the request. The problem `instance` is the same id as `urn:uuid:…`, and every log line carries it. A cached response carries the id of the request that filled the cache. Off-the-shelf middleware (chi `RequestID`, Envoy, asgi-correlation-id) uses `X-Request-Id` and trusts the inbound value, so write a small one instead
- **Correlation across services** — `traceparent` ([Trace Context]): accept it, propagate it and log its trace id. Don't echo it in responses, and don't honor a public client's sampled flag (§7.2)
- **CORS** — a browser client can read a custom response header only if `Access-Control-Expose-Headers` lists it, and send a custom request header only if the preflight's `Access-Control-Allow-Headers` lists it ([Fetch])

## Timestamps

The format is [RFC 3339]. No standard names the fields; the names are a house convention, the most common one across public APIs. Google (`createTime`), Kubernetes and Microsoft each go their own way.

- **Names** — `createdAt` and `updatedAt`, and `<verb>At` for every other instant (`expiresAt`, `lastLoginAt`, `archivedAt`)
- **UTC with `Z`** — `2026-09-30T17:04:00Z`, a string, never a local offset or an epoch number. Since [RFC 9557], `Z` means the time in UTC is known and the local offset isn't
- **JSON only** — in bodies and query parameters. Headers keep their own formats: HTTP-date for `Last-Modified`, `Retry-After` and `Sunset` ([RFC 9110] §5.6.7, [RFC 8594]), and `@<epoch seconds>` for `Deprecation` ([RFC 9745])
- **Microseconds** — truncate to microseconds on write, the precision Firestore, PostgreSQL and BigQuery store, so a value reads back as written
- **Server-set** — `createdAt` and `updatedAt` are set by the server and `readOnly`. If offline creation needs the client's time, that's a separate field (`clientCreatedAt`)
- **Sort key** — ids are random, so lists sort on `(createdAt, id)`, which keeps pagination stable when two resources share a `createdAt`
- **No `deletedAt`** — a deleted resource's `updatedAt` is the delete time ([Resource State](#resource-state)). A purge time, if shown, is `expiresAt`
- **Library defaults are wrong** — Pydantic and Go's `encoding/json` keep local offsets, and a naive or zero value slips through. Each language file holds the fix: [Python](python/architecture.md#request--response-schemas--pydantic), [Go](go/code-style.md#json)

## Health

Every surface that runs or is served answers one health document in one shape: an HTTP service from the process, a static site from files written at build time. A person, a platform probe, an external monitor and a deploy job all read the same thing. The vocabulary is the IETF health check draft's ([draft-inadarei-api-health-check]): expired and informational, but the most-cited shape. Where this departs from it, it says so.

### URLs

| Path | Service | Static site |
|---|---|---|
| `/health` | Content negotiation on `Accept`: JSON by default; HTML when `Accept` ranks `text/html` above `application/json` and `application/health+json` | `health.html`, through the host's clean URLs, so a person who types `/health` gets the page |
| `/health.json` | JSON, whatever `Accept` says | The file |
| `/health.html` | HTML, whatever `Accept` says | The file; a host with clean URLs on answers it with a `301` to `/health` |

- **The extension forces the format** — the most common way to force a format in a URL (Rails, Reddit, Discourse), and the only one a static host serves with no routing. A service uses this one scheme, never a path segment (`/health/json`) as well. A static host with clean URLs off serves `/health.html` itself and redirects `/health` to it (a Firebase `redirects` entry, a Netlify `_redirects` line, an S3 routing rule, an nginx `return 301`); either way both URLs end at the same page
- **`GET` and `HEAD` only** — any other method is a `405` with `Allow: GET, HEAD`
- **Outside everything else** — outside `/api/vN`, auth and the [success envelope](#api-design)
- **`/health`, never `/healthz`** — see [No fixed path segment ends in `z`](#api-design)
- **Nothing in a request forces a check** — no `?refresh` or equivalent ([Checks](#checks)): a public URL that triggers dependency calls is a lever for load. The document is at most one interval old; live debugging is the service's logs and metrics

### The document

```json
{
  "status": "warn",
  "service": "example-api",
  "checkedAt": "2026-11-29T19:52:07Z",
  "build": {
    "version": "2.4.1+def5678",
    "buildCode": 147000,
    "commit": "def5678c9d2f41a7b0e3c58d1f6a2b9e7c4d0a13",
    "ref": "v2.4.1",
    "environment": "prod",
    "runId": "46204891541"
  },
  "checks": {
    "billing": { "status": "fail", "componentType": "component", "observedValue": 2000, "observedUnit": "ms", "time": "2026-11-29T19:51:52Z", "output": "timeout" },
    "firestore": { "status": "pass", "componentType": "datastore", "observedValue": 11, "observedUnit": "ms", "time": "2026-11-29T19:51:52Z" }
  }
}
```

| Member | Service | Static | Meaning |
|---|---|---|---|
| `status` | yes | always `pass` | `pass`; `warn` when any dependency check isn't `pass`; `fail` only when a self check fails, meaning this instance is broken ([HTTP status](#http-status-up-not-operating)) |
| `service` | yes | yes | The surface's name, `<product>-<surface>` (`example-api`, `example-site`) |
| `checkedAt` | yes | no | Server time of the response ([Timestamps](#timestamps)). Static files leave it out, so the file depends only on the build's inputs, never the clock |
| `build` | yes | yes | The surface's own build, baked in at build time, except `environment` |
| `checks` | when it has dependencies | no | The last result of each dependency check, keyed by a lowerCamel name |

`build` ([versioning-platforms.md](versioning-platforms.md#backend-service)):

| Member | Meaning |
|---|---|
| `version` | The labelled version and short SHA: `2.4.1+def5678` for a release, `2.4.2-rc.1+…` for a candidate, `2.4.2-dev+…` from `dev.yml`, `-debug` otherwise ([Version](versioning.md#version)) |
| `buildCode` | The commit count at the branch point × 100, plus the first-parent commits since, plus `build-offset.txt`, at build time ([Build](versioning.md#build)) |
| `commit` | The full commit SHA |
| `ref` | The tag or branch built: `v2.4.1`, `main` |
| `environment` | `dev`, `test`, `staging` or `prod` ([Environment Domains](#environment-domains)), read at deploy time and not baked: a service from its configuration, a static site's deploy writing it into `health.json` and re-rendering `health.html` ([Stages](versioning.md#stages)); `local` for a developer build |
| `runId` | The CI run that built it; empty outside CI |
| `<app>Version` | Optional. The release of the product's own open-source engine that the surface bundles, without a leading `v`, named for it (`exampleVersion`): the CLI a service shells out to, the library release an app bundles, the tag a docs site was built from; `dev` when unknown. Left out where there is none |

Each check:

| Member | Meaning |
|---|---|
| `status` | One of three: `pass`; `fail`; or `warn`, only before the check's first round, with `output: "not checked yet"` |
| `componentType` | `datastore` (a database), `component` (another service of ours) or `system` (anything else, a bundled tool included) |
| `observedValue`, `observedUnit` | The check's latency, in `ms` |
| `time` | When the check ran |
| `output` | Why it isn't `pass`, in fixed words only: `timeout`, `error`, `panic`, `circuit open`, `not checked yet` |

Two deliberate departures from the draft: the build is a nested `build` object rather than the draft's `version` and `releaseId`, and each check is one object rather than an array with one entry per node, since each instance answers for itself. Members that carry the same information use the same key on every surface, so one JSONPath works everywhere: `$.status`, `$.build.commit`, `$.checks.firestore.status`.

### HTTP status: up, not operating

The status code means **up**: `200` whenever the instance works, whatever its dependencies are doing. The body's `status` means **operating**: `pass`, or `warn` naming the failed dependency checks.

Platform probes (Cloud Run startup and liveness, Kubernetes, a load balancer's health check) and simple uptime checks see only the code. If a dependency outage turned `/health` into a `503`, every instance's probe would fail at once and the platform would restart or drain the whole fleet over something a restart can't fix. So a failed dependency is never a failed probe, and a monitor that cares about dependencies reads the body. Never return a non-`200` from a health path because a dependency check failed.

`fail` means **this instance is broken**, in a way that replacing it fixes. Only a **self check** can say so: one that tests the instance itself, never anything over the network or in the image (a worker pool that stopped taking work, a wedged event loop, a local resource it can no longer use). When a self check fails, the top-level `status` is `fail` and every health path answers `503` with the same body, so the probe replaces that one instance and its neighbours carry on. Self checks run in the same rounds, but local and cheap, with no breaker. Add one only for a failure you've seen and know a restart cures: a self check that's wrong restarts healthy instances in a loop. A service with none (most of them) answers `200` whenever the process answers.

Anything the instance calls or runs that isn't the instance's own state is a **dependency**, and its failure is `warn` with `200`: a database, another service, a third-party API, and a tool bundled in the image (a CLI it shells out to). A replacement built from the same image has the same broken tool, so a restart can't fix it; the fix is a rollback, which an alert on that check's status prompts.

| Situation | Checks | `status` | Code |
|---|---|---|---|
| Every dependency answers | each `pass` | `pass` | `200` |
| Cold instance; the first round isn't done within the wait budget | `warn`, `not checked yet` | `warn` | `200` |
| The database times out | `fail`, `timeout` | `warn` | `200` |
| The database is down for minutes | `fail`, `circuit open` | `warn` | `200` |
| Another service of ours is down | `fail`, `error` | `warn` | `200` |
| A dependency check's own code panics | `fail`, `panic` | `warn` | `200` |
| A bundled CLI is missing or broken in the image | `fail`, `error` | `warn` | `200` |
| A self check fails (worker pool stopped) | `fail` | `fail` | `503` |
| A self check and a dependency both fail | both `fail` | `fail` | `503` |
| The process is deadlocked or crashed | | | no response: the probe's timeout catches it |
| Config or a secret fails to load at startup | | | none: the process exits, so it never serves and the platform keeps the old revision |
| A static site's file is served | | `pass` | `200` |
| A deploy lost a static site's file | | | `404` from the host: the uptime check alerts that it's down |
| `HEAD` on a health path | | as `GET` | as `GET`, no body |
| `POST` on a health path | | | `405` with `Allow: GET, HEAD` |

Success is exactly `200`, never another `2xx`: not `204` (the body is the point), not `202` or `206`, and not `304` (`no-store` sends no validators). The draft allows any `2xx` for `pass` and `warn`; one code lets a code-only monitor use the same rule everywhere.

### Checks

A service checks each dependency it can't work without, plus any [self checks](#http-status-up-not-operating). Every language follows the same rules:

1. **In the process, cached, never on demand** — a background loop runs every check on an interval (default 30 seconds) and keeps the last result; a request reads the cache. When the cache is older than the interval (the first request to a cold instance, or one after the platform throttled the CPU between requests), the request runs the loop's round early and waits for it, but never longer than a short budget (default 500 ms, under any probe's timeout): past it, the request answers from the cache (`not checked yet` on a cold instance) and the round finishes for the next one. A dependency that hangs then never makes a probe time out. Nothing a caller sends forces a check, so a health path makes at most one round of dependency calls per interval per instance, whatever the traffic
2. **Concurrent** — a round starts every check at once and waits for all of them, so it takes as long as the slowest check, not the sum
3. **Each check isolated** — a per-check timeout (default 2 seconds) that the round enforces itself, so a check that ignores cancellation costs only itself; an exception or panic in one check is caught and recorded as that check's `fail`. The other checks complete and the document still renders
4. **Behind a circuit breaker** — after consecutive failures (default 3) the check is skipped and reported as `circuit open` for a cooldown (default 60 seconds), so a dependency that's down isn't hammered. After the cooldown one call is tried; success closes the breaker, failure reopens it
5. **Coalesced** — one round at a time: the loop and any stale request share one set of calls
6. **Errors stay private** — `output` is one of the fixed words, never an error message: the document is public, and messages name hosts, addresses and internals. The full error goes to the log

A check is the cheapest real round trip: one read of a known document or row, a read of a key that doesn't exist (not-found is healthy), or the other service's `/health.json` (cached on its side). Never a write, and never a check whose cost grows with traffic. A service with nothing to check leaves `checks` out, and its `status` is `pass`. Each language's architecture file has the implementation ([Go](go/architecture.md#health)).

### HTML

The HTML is the JSON for a person, generated from it, so it can't drift:

- **Plain** — no CSS and no script, so it works under any CSP (including an API's `default-src 'none'`), with `<meta name="robots" content="noindex">`
- **One table** — a `Health: <service>` title and heading, then one `<table border="1">` with a `Key`/`Value` header row. Each JSON member is a row in the JSON's order: the key as `<th scope="row">`, the value as escaped text. A nested object is a nested table in the value cell, an array a nested table keyed by index
- **A link to the JSON** — `/health.json`, under the table
- **One output** — when two languages render it (a service, and the build script of a static site), a test on each side pins the same expected page byte for byte

### Static sites

The build writes `health.json` and `health.html` into the output, then fails if the page isn't what the JSON renders to. `status` is always `pass`: a file that's being served is up, and a monitor's rule then reads the same against the CDN as against a service. The host serves `/health`, `/health.json` and `/health.html` with `Cache-Control: no-store`, and a lint step checks those rules are there; on Firebase Hosting, see [gcp.md](gcp.md#health-on-cloud-run-and-firebase-hosting).

### Headers

- **`Cache-Control: no-store`** on every health response, so a deploy check through a CDN or proxy sees the build that's live
- **`Vary: Accept`** on a service's responses
- **`application/json`**, not `application/health+json`, so a browser shows it instead of downloading it; HTML is `text/html; charset=utf-8`

### Security

- **Only its own build** — the document is unauthenticated, so `build` never names a runtime, framework, toolchain or third-party version ([ASVS 5.0] 13.4.6). The surface's own build is the deliberate exception, because deploy verification needs it, and `<app>Version` the only other one, for an engine that's open source and already public in what the surface ships. A private engine's version stays out
- **No links to a private repository** — the commit and run are plain text on the page. A link would publish the repository's owner and name and invite probing, while giving outsiders a 404. The links go in the deploy job's summary, which only people with access can open. A public repository may link them
- **Fixed-word `output`**, never an error message ([Checks](#checks), rule 6)
- **No check that costs per request** ([Checks](#checks), rule 1)

### Deploy verification

Every deploy job proves its build is live before it succeeds, with a `make verify-deploy` target ([makefile.md](makefile.md#standard-target-vocabulary)):

- **Service** — the live `/health.json`'s `build.commit` is the commit the deploy ships (the promoted tag's, or the merge `dev.yml` built), and `/health.html` answers. Ops has two builds, so two documents: the console's at `/health.json` and the API's at `/api/health.json`; the check reads the one it released
- **Static site** — the live `/health.json` and HTML equal the files the deploy shipped; with clean URLs on, the HTML fetch follows the `301` from `/health.html` to `/health`
- **Retry, then fail** — it retries for a few minutes while the rollout or CDN settles, then fails the job (an `::error::` annotation on GitHub Actions) if the build never appears
- **Job summary** — on success it appends the live document to the job summary as a Key/Value table, with `build.commit` linked to the commit and `build.runId` to the run

### Monitoring

- **Down** — an uptime check on `/health` alerts on the status code
- **Not operating** — a dependency alert reads `/health.json` by JSONPath: `$.status` equals `pass`, or `$.checks.firestore.status` equals `pass` for one dependency. The same rule works against every service and static site; point it at `/health.json`, not `/health`, which is HTML on a static site. Alert only after two or more failures in a row: a cold instance whose first round outlasts the wait budget answers `warn` with `not checked yet` once
- **A person** opens `/health` in a browser

## Resource State

A resource with a lifecycle exposes it as one `state` field. [AIP-216] has the same rules for the name, output-only behavior, transition methods, nesting, unprefixed values and the zero value. The spelling of the values follows ProtoJSON, so hand-written JSON and protobuf servers send the same strings.

- **`state`, never `status`** — `status` already means the HTTP status, and it's an RFC 9457 member
- **Always an enum** — a lifecycle is an enum even when it has two values today, never a boolean (`isActive`), so a later state (`SUSPENDED`, `ARCHIVED`) is a new value and not a contract break. A binary attribute that isn't a lifecycle (`isPublic`) stays a boolean
- **Output-only** — `readOnly` in OpenAPI. State changes only through `DELETE`, a transition method (`POST …/books/{id}:archive`), or the system; a `state` in a `PATCH` is a `422` ([strict decoding](#api-design))

These rules cover every enum on the wire, not only `state`:

- **Unprefixed `UPPER_SNAKE` strings** — `"ACTIVE"`, never `"active"`, `"BOOK_STATE_ACTIVE"` or `1`; [AIP-126] sets the case and [AIP-216] drops the prefix. Values are case-sensitive and never integers. No `_<digit>` segment (`TIER1`, not `TIER_1`): protobuf's 2024 naming style rejects it
- **Clients tolerate unknown values** — a value the client doesn't know decodes to a fallback (an `unknown` case), so adding a value doesn't break it. The mechanism is per language: [Swift](swift/code-style.md#json-codable), [Kotlin](kotlin/code-style.md#json), [Python](python/code-style.md#enumerations), [Go](go/code-style.md#json); in TypeScript, `| (string & {})`
- **Servers reject `*_UNSPECIFIED`** — it's never sent, and it's a `422` on input
- **Never renamed** — the value string is the contract
- **In code** — Go and TypeScript use the strings as they are. Swift needs a raw value per case (`case active = "ACTIVE"`), Kotlin names the entries `ACTIVE` or adds `@SerialName`, and Python spells the values out (`ACTIVE = "ACTIVE"`), since `StrEnum` with `auto()` yields lowercase
- **In protobuf** — the enum nests in its message, with `STATE_UNSPECIFIED = 0` as the zero the server never sets (with edition 2024's explicit presence, a zero that's set is still sent). Value names are siblings of the enum type, so they're unique across every enum nested in one message. On edition 2024, `export enum` makes it usable from other files, and buf lint needs `except: [ENUM_VALUE_PREFIX]`

```proto
edition = "2024";

message Book {
  export enum State {
    STATE_UNSPECIFIED = 0;
    ACTIVE = 1;
    ARCHIVED = 2;
    DELETED = 3;
  }

  string id = 1;
  State state = 2;
}
```

**Soft delete**, for a resource that can be restored after `DELETE`:

- **`DELETED` is a state** — `DELETE` sets `state` to `DELETED`. There's one `updatedAt` and no `deletedAt`: while the state is `DELETED`, `updatedAt` is the delete time
- **Hidden unless asked for** — a `DELETED` resource is `404`, and lists leave it out, unless the request sets `showDeleted=true`. Only an undelete method (`POST …/books/{id}:undelete`, back to `ACTIVE`) acts on it without that flag
- **`404`, not `410`** — `410 Gone` is for a condition the server knows is permanent, and while the resource can be restored it isn't ([RFC 9110] §15.5.11)
- **With history** — the delete and the undelete are both revisions ([Resource History](#resource-history))

## Protobuf

Protobuf is a supported second payload format. A resource's JSON and protobuf forms interoperate through [ProtoJSON], protobuf's own JSON mapping, and the JSON rules above match its casing, enum and int64 rules. They differ on empty values: by default ProtoJSON leaves out a field that isn't set and an empty list or map, where a hand-written server sends whatever its encoder emits: `[]`, `{}` or the zero value, unless a field is tagged to omit it (Go `omitempty` / `omitzero`). So a client reading a response treats a missing field as its empty value: `[]`, `{}`, `0` (`"0"` for an int64 or decimal), `false` or `""`. Each representation gets its own ETag ([Resource History](#resource-history)).

- **Field names** — `.proto` fields are `lower_snake_case` (edition 2024 makes anything else an error), and ProtoJSON maps them to lowerCamel, the house wire casing. Never set `json_name` or a keep-proto-names option (Go `UseProtoNames`, Python `preserving_proto_field_name`)
- **Enums** — ProtoJSON writes the value name verbatim, so a nested unprefixed enum gives `"state": "ACTIVE"` ([Resource State](#resource-state)). An encoder on an older schema writes a value it doesn't know as an integer, so the service that renders JSON always runs the newest schema
- **64-bit integers** — ProtoJSON writes `int64` and `uint64` as strings, which is the JSON row's rule already
- **Instants** — `google.protobuf.Timestamp`, which ProtoJSON writes as RFC 3339 with `Z`
- **Dates and durations** — a date is a `string` (`"2026-09-30"`) and a duration is an `int64` named `…Seconds` (`timeoutSeconds`, a string in JSON like every int64), because ProtoJSON writes `google.type.Date` as an object and `google.protobuf.Duration` as `"5400s"`
- **Unknown fields** — Connect and grpc-gateway discard unknown JSON fields by default (`DiscardUnknown`); turn that off, or strict decoding doesn't hold
- **Field names in strings** — resolve sort and filter fields through the descriptor's JSON names (Go `Fields().ByJSONName`), and give CEL filters `cel.JSONFieldNames(true)`. Updates use merge patch, so `FieldMask` paths, snake in binary and camel in JSON, stay off the JSON API

## Resource History

Opt in per resource type; most resources don't keep history. If a resource will need history, write revisions from its first release, because they can't be backfilled.

A resource with history is a **head** record plus append-only, full-snapshot **revisions**, written in the same transaction as the change. It isn't event sourcing: a revision records a state, not an intent. [AIP-162], still a draft, has the same shape (a `snapshot` plus its create time, listed newest first); everything else here is house convention.

- **Named "revisions"** — never "versions", which [versioning.md](versioning.md) uses for contracts and builds; AIP-162 avoids the word for the same reason
- **Head** — the current state, plus `revision`, `state`, `createdAt` and `updatedAt`. `createdAt` stays on the head: with random ids it's the default sort key, and retention may purge revision 1
- **Revision** — keyed `(id, revision)` and insert-only. It holds the full snapshot plus `revision`, `createdAt` (that commit's time), `actor`, `requestId` and `schemaVersion`; never per-field `{from, to}` pairs. `actor` is `{type, sub}`, the same shape as in the [activity log](#activity-log), never an email. Each `type` has one issuer per deployment, so `type` plus `sub` stands for `iss` plus `sub` ([security.md](security.md#authorization)), and a revision ops wrote can't be mistaken for one a tenant user wrote. The current state is a revision too, so `GET …/revisions/{n}` works the same for every `n`
- **Counter** — an integer per resource: 1 on create, plus one per committed change, never reused. It lives on the head, so it survives purges, and it's allocated inside the head's transaction, so it doesn't conflict with random ids. It's 32-bit (`int32` in protobuf and Go, `int` in PostgreSQL), so `revision` is a JSON number, never int64's string form
- **No-op writes** — a write that changes nothing creates no revision and keeps the ETag, and is a `200` even with a stale `If-Match` ([Idempotency](#retried-conditional-update))
- **ETag** — the revision is the ETag (`ETag: "7"`, strong), and `revision` is also a `readOnly` body field. `If-Match` uses strong comparison, so a weak tag (`W/"7"`) never matches, and a mismatch is `412` ([RFC 9110] §8.8.1, §13.1.1). Each representation gets its own tag (`"7"` for JSON, `"7-pb"` for protobuf, likewise for in-app gzip; §8.8.3.3). House leniency over §13.1.1: servers match `If-Match` on the leading integer, so a tag from one representation is accepted for a write through another. Keep anything that weakens ETags, such as CDN dynamic compression, off write paths
- **Delete** — the [soft delete](#resource-state) writes a revision with `state` `DELETED`. Its `createdAt` is the delete time and equals the head's `updatedAt`, so there's no `deletedAt`
- **Undelete and restore** — undelete (`:undelete`) is a new `ACTIVE` revision; restore is a new revision that copies snapshot `n`. History is never rewound or edited
- **Retention** — set per resource type. A purge job deletes revisions past it and never deletes the current revision. Old snapshots keep their `schemaVersion` and are upcast on read; old rows are never rewritten
- **Encryption and erasure** — revisions are encrypted exactly like the head, and unchanged fields carry their ciphertext forward. Erasure is crypto-shredding, and its window is the longest backup retention of any copy ([security.md](security.md#encryption-and-erasure))
- **Large fields** — immutable blob objects, referenced from the revision and carried forward when unchanged
- **Cross-resource history** (as-of queries, everything one actor changed) runs in the warehouse. Change-data-capture and export streams feed analytics only, never the history API: they're asynchronous and carry no actor

The API sits under the resource's own path:

| Request | Result |
|---|---|
| `GET …/books/{id}/revisions` | Revisions, newest first, paginated in `meta` |
| `GET …/books/{id}/revisions/{n}` | `{revision, createdAt, actor, snapshot}` |
| `POST …/books/{id}/revisions/{n}:restore` | Requires `If-Match` on the head; returns the head with its new `ETag` (AIP-162's `:rollback` returns the revision instead) |

- **Deleted parent** — every revisions route is `404` unless `showDeleted=true`
- **Permission** — reading history needs at least read permission on the parent. Consider a separate permission, since history shows values that were later removed
- **No diff endpoint** until a client needs one; clients compare snapshots. If one is added, choose deliberately between [RFC 7396] (the house `PATCH` format, so a diff can be replayed) and [RFC 6902] (precise for arrays and explicit nulls)

Store specifics: [Go and Firestore](go/architecture.md#resource-history--firestore), [Python and PostgreSQL](python/architecture.md#resource-history--postgresql).

## Idempotency

A client that loses a response retries, and a queue redelivers, so a write is built to be safe to repeat: by construction, or with an `Idempotency-Key` that clients send on every `POST`. A `POST` sent without one has no protection. A safe repeat changes nothing and tells the client where the result is. A replayed `POST` answers with a redirect to the resource or to an [operation](#async-work), and a retried update with the resource as it is now; never a stored copy of the first response, so there's no response cache to keep, encrypt or expire. The `Idempotency-Key` header and its `422` follow [draft-ietf-httpapi-idempotency-key-header] (`-09`); the `400` for a malformed key, the `303` answers, the operation resource and the event rules are house conventions. The `200` for an update already applied is [RFC 9110] §13.1.1's own.

### By construction

Most writes need no key. A change builds a new value ([Immutable Values](#immutable-values)), so the no-op check these rules lean on is a plain comparison:

- **Set state, never toggle** — a transition method names its target (`:archive`, `:unarchive`), never `:toggleArchived`, and a `PATCH` sends values, never increments (`"quantity": 3`, not "add one")
- **A transition already made is a no-op `200`** — `:archive` on an archived book, `:undelete` on a live one: the resource as it is, no revision, the same ETag ([Resource History](#resource-history)), whatever `If-Match` says ([below](#retried-conditional-update))
- **A retried `DELETE` is `404`** — the first one set `DELETED`, which hides the resource ([Resource State](#resource-state)), so a client treats `404` on a `DELETE` it retried as done

### Retried POST

Every `POST` takes `Idempotency-Key`: a create, and a custom method whose effect isn't a target state (`POST /invoices/{id}:send`, `:charge`). IDs stay server-minted ([API Design](#api-design)): the key names one logical request across its retries, never the resource.

```http
POST /api/v1/books
Idempotency-Key: "8e03978e-40d5-43e8-bc93-6894a57f9324"
Content-Type: application/json

{ "title": "Dune" }
```

The first call is unchanged: for a create, `201`, `Location` and the resource. A retry of it gets:

```http
HTTP/1.1 303 See Other
Location: /api/v1/books/d221cf76-2e34-4dc2-b6b0-99a61522eaef
Example-Request-Id: 5b0e64a4-6b39-4f5e-9a51-31c5f3a4d0f7
```

- **The key** — a UUIDv4 the client mints per logical request and resends on every retry of it, as a structured-field string (quoted). Clients send it on every `POST`; it's optional on the wire, so a request without one works as before. Servers also accept the bare form many clients send. A key that isn't 1 to 255 visible ASCII characters (no quote or backslash), quoted or bare, is a `400`, problem `type` `…/problems/idempotency-key-malformed`, with a `header` locator. An empty header is malformed, not absent
- **The record** — keyed by the caller (`actor` `{type, sub}`, as in [Resource History](#resource-history)) and the key, holding a request hash and the path a replay redirects to: the created resource, the resource a custom method acted on, or its operation when the work is async. It's written in the request's own transaction, so the record and the effect commit together or not at all. Another caller's identical key is another record: keys never collide across callers and never point at another caller's resource
- **Request hash** — SHA-256 over the method, the path, the query parameters sorted by name, and the decoded body re-encoded, so a client that re-serializes the same request in another order still matches
- **Replay** — same caller, key and hash: `303 See Other` with `Location` of the resource and no body ([RFC 9110] §15.4.4). The client's follow-up `GET` returns the resource as it is now, which may have changed, or be `404` if it was deleted since. Most HTTP clients follow a `303` on their own, so a retry ends in a `200` with the resource; httpx needs `follow_redirects=True`. A client whose HTTP stack doesn't re-send `Authorization` on a redirect turns auto-follow off for creates and sends the `GET` itself. Clients treat a `201` and a followed `303` alike
- **Same key, different request** — `422`, problem `type` `…/problems/idempotency-key-reused`
- **Order** — authorization on the collection or the resource runs first, then the key lookup, so a caller who has lost access gets `404` or `403`, never a replay ([Hidden Resources](#hidden-resources))
- **Failures aren't recorded** — a request that fails rolls back with its record, so a retry runs it again
- **External effects** — the record only protects what commits in its transaction. A method whose effect leaves the store (`:charge` calling a payment provider, `:send` calling a mail API) passes a key derived from the caller and its `Idempotency-Key` to that provider as the provider's own idempotency key, as [event handlers](#event-and-job-handlers) do, so a retry after a crash between the call and the commit doesn't repeat the effect
- **Kept 24 hours** — then purged (a TTL policy, or a purge job). Lookups don't check the age, so a key still present during the purge lag replays
- **A duplicate in flight** — there's no pending marker and no `409`. The record is written in the request's transaction, so the store holds a concurrent duplicate until the first commits: PostgreSQL's unique index makes the second insert wait, and Firestore's transaction makes it wait or retries it. It then reads the record and gets the `303`. The draft's `409` is for servers that mark a key pending before the work; work too long for one transaction is [async](#async-work) instead
- **CORS** — a browser client needs `Idempotency-Key` in `Access-Control-Allow-Headers`, and `Location` in `Access-Control-Expose-Headers` to read it after a `201` ([Custom Headers](#custom-headers))

### Retried conditional update

A `PATCH`, `PUT` or transition method with `If-Match` whose response was lost leaves the client holding a stale ETag: its own write bumped the revision. A retry would get `412` for a write that landed. [RFC 9110] §13.1.1 lets the server answer `2xx` instead when the change is already applied.

- **Stale `If-Match`, nothing to change** — if the request applied to the current revision would change nothing, the answer is `200` with the resource as it is now and its ETag, no revision: what the client asked for is already there. Never a `303`, which §13.1.1 doesn't offer
- **Stale `If-Match`, something to change** — `412`, as before. Nothing is ever applied over a stale ETag, so there's still no lost update
- **Current `If-Match`, nothing to change** — `200`, no revision, the same ETag, as before
- **Order** — authorization ([Hidden Resources](#hidden-resources)), then the load (missing or `DELETED` is `404`), then the no-op compare, then the `If-Match` check, then validation that depends on the stored resource
- **It can't tell whose write it was** — the client's own retry, or someone else who made the same change; either way the resource holds what the client asked for

### Async work

Work that outlasts a request (an import, an export, a call to a slow upstream) answers `202 Accepted` with `Location` of an operation. [AIP-151] has the same idea; the shape here departs from it, as marked.

| Request | Result |
|---|---|
| `POST /api/v1/books:import` | `202`, `Location: /api/v1/operations/{id}`, `Retry-After`, the operation in the body |
| `GET /api/v1/operations/{id}`, `RUNNING` | `200`, the operation, `Retry-After` |
| `GET …`, `SUCCEEDED` with a result resource | `303 See Other`, `Location` from `result` |
| `GET …`, `SUCCEEDED` with no result resource | `200`, the operation |
| `GET …`, `FAILED` | `200`, the operation with `error` |

- **Fields** — `id`, `state`, `createdAt`, `updatedAt`; `result`, the path of the result resource, when `SUCCEEDED` produced one; and `error` when `FAILED`. All are `readOnly`
- **`state` is an enum** — `RUNNING`, `SUCCEEDED` or `FAILED`, by the [Resource State](#resource-state) rules, so a later `CANCELLED` is a new value. AIP-151 uses a `done` boolean
- **`error` is a problem** — an RFC 9457 object ([Error Responses](#error-responses-rfc-9457)), where AIP-151 uses `google.rpc.Status`. An error that stops the work before it starts is an ordinary problem response, not a `202`
- **One flat collection** — `/api/v1/operations/{id}` for every kind of work, visible only to the caller that started it; anyone else gets `404` ([Hidden Resources](#hidden-resources))
- **No copy of the result** — a finished operation points at its result through `result`; it never holds one
- **A deadline** — set server-side when the operation starts, from the kind of work. A `RUNNING` operation past it is set `FAILED` with problem `type` `…/problems/operation-deadline-exceeded`, by the same sweep that purges. A worker ends an operation only with a conditional write from `RUNNING`, so one that finishes after its deadline doesn't overwrite the `FAILED`
- **Kept 30 days after it ends** — AIP-151's suggestion, then purged, so a later `GET` is `404`. A `RUNNING` operation is never purged; the deadline ends it first
- **With a key** — an `Idempotency-Key` on an async request records the operation's path, so a replay is `303` to the operation, running or not, and the client polls it as usual
- **Not yet** — no list, cancel or wait method until a client needs one; then follow `google.longrunning`'s (`GET /operations`, `POST /operations/{id}:cancel`)

### Event and job handlers

Pub/Sub, Eventarc, Cloud Tasks and Cloud Scheduler deliver at least once, so a handler sees some events twice.

- **By construction first** — a handler that sets state needs nothing more
- **Otherwise, a seen record** — keyed by the consumer (the handler's name) and the event id, and created in the same transaction and the same store as the handler's effect: Firestore, DynamoDB or PostgreSQL. A duplicate finds the record and acks without acting. The consumer is in the key so two handlers of one event don't dedupe each other
- **Which event id** — a redelivery keeps the source's id (Pub/Sub's `messageId`, a Cloud Tasks task name), but a publisher's own retry gets a new `messageId`. A publisher that retries puts its event's id in an attribute (the CloudEvents `id`), and handlers key on that
- **Hashed in a document store** — in Firestore and DynamoDB the record's id is a hash of the consumer and the event id, like a [ledger document](go/architecture.md#firestore-modeling): Pub/Sub message ids roughly increase, and sequential ids hotspot
- **Kept for the redelivery window plus a day** — for Pub/Sub, the subscription's message retention (7 days by default, so 8). A TTL policy purges it (Firestore, DynamoDB), or a purge job (PostgreSQL)
- **External effects** — a payment or an email can't share the transaction, so pass a key derived from the event id to that API as its idempotency key, then write the record. A redelivery calls the API again with the same key, and the API dedupes it
- **Not a cache, not exactly-once** — a Redis seen-set isn't atomic with the write, so a crash between the two repeats the effect; Pub/Sub's exactly-once delivery doesn't catch a publisher's retries

Store specifics: [Go and Firestore](go/architecture.md#idempotency--firestore), [Python and PostgreSQL](python/architecture.md#idempotency--postgresql).

## Activity Log

Optional. Add one only when an application needs that kind of logging; most won't at first. Revisions already record who changed what, so an activity log mainly covers reads, exports and actions that create no revision. It's required for the [ops plane](#tenant-admin-and-ops). No standard defines the entry, so its shape is a house convention.

- **Entry** — `occurredAt`; `actor` as `{type, sub}`, where `type` is `USER`, `OPS` or `SERVICE`; `organization`; `method` and `resource` (the operation and its target); `revision` when the write produced one; `requestId`; and `outcome` (`status`, plus the problem `type` on failure)
- **Metadata only** — no field values, request or response bodies, tokens or credentials, so the log needs no field-level encryption. No IP addresses unless there's a concrete use for them
- **Append-only sink** — the app's identity can only emit entries. A log router delivers them to append-only storage that identity can't modify, such as a retention-locked log store or a warehouse dataset it has no role on. The app never writes that storage directly: many stores can't grant insert without also granting delete, and a router keeps the app's identity out of the store entirely. GCP setup: [gcp.md](gcp.md#activity-log)
- **Retention is a policy** — actor ids are pseudonymous personal data ([GDPR] Recital 26), so the log has a written retention period, restricted read access and a stated reason to keep it

## Environment Domains

Every environment (dev, test, staging, prod) is served from the same host names, and only the domain suffix says which environment you're on. `example` stands for the product's name, as `example.com` does elsewhere in these standards. There are two approaches, and a product picks one:

| Env | TLD per environment (preferred) | Subdomain per environment (one `.dev`) |
| --- | --- | --- |
| dev | `cloud.example.dev` | `cloud.dev.example.dev` |
| test | `cloud.example.works` | `cloud.test.example.dev` |
| staging | `cloud.example.show` | `cloud.staging.example.dev` |
| prod | `cloud.example.com` | `cloud.example.com` |

- **TLD per environment (preferred)** — each environment is its own registrable domain, so a cookie, a `Domain=` attribute or an HSTS header from one environment can't reach another ([Shared-Domain Cookies](security.md#shared-domain-cookies)). Each environment also gets its own DNS zone, certificates and registrar access, so a change is promoted by moving the artifact, never by sharing names, and there is no second level of environment labels to manage
- **The TLDs are candidates, chosen to say what the environment is for** — `.dev` is where developers work, `.works` is test, where it's checked that it works, `.show` is show and tell (staging, shown to customers or the rest of the company) and `.com` is prod. Swap one only when the name isn't available, and keep the meaning
- **Subdomain per environment** — the fallback when a TLD isn't obtainable: one non-prod domain (`.dev`) with an environment label between the host and the domain. Dev, test and staging then share a registrable domain, so they're same-site and every [shared-domain cookie rule](security.md#shared-domain-cookies) applies between environments, not only between services
- **Prod is alone in both** — it's the product's own domain with no environment label, and no other environment is ever hosted under it (no `staging.example.com`), so a cookie set for `example.com` can't be sent by or to a non-prod host
- **`staging` is also a release stage**, optional, between `test` and `beta`, with its own server environment (`.show`), which may be used for demos too. `beta` has none of its own: it uses prod's ([versioning.md](versioning.md#stages))
- **A region is a second prod** — a regional need, such as `.sa`, is another prod on its country-code TLD (`cloud.example.sa`), beside the `.com` prod. It has no dev, test or staging of its own
- **Same host labels everywhere** — `cloud`, `api` and `ops` are identical in every environment, and config derives the full host from the environment's domain: `ops.example.com` in prod, `ops.example.dev` in dev
- **Buy every domain when the product is named, stand up two** — register all four (both, for the subdomain approach) at the start, so a name can't be taken or squatted before it's needed. Only dev and prod are stood up initially; test and staging (`.works`, `.show`) follow when the product needs them. If a TLD can't be bought at that point, fall back to the subdomain approach for the product. The cost is one renewal per environment (four rather than two)
- **Non-prod is gated, coarsely** — dev, test and staging sit behind one gate for the whole host, such as IAP on GCP ([gcp.md](gcp.md#ops-plane-on-iap)), a shared login or an allowlist, so casual visitors and bots never reach the product. The gate admits whoever the environment is for: the team for dev, testers for `.works`, the customers or company a demo is for on `.show`. It's in addition to the app's own authorization, never instead of it, and prod isn't behind it
- **Keep non-prod out of search indexes** — the gate is the real control. Send `X-Robots-Tag: noindex` on every non-prod response as a backstop for a host whose gate is open (a `.show` demo), and don't rely on a `robots.txt` `Disallow` alone: it's advisory, and a crawler barred from fetching a page never sees its `noindex`

## Tenancy

A person can hold several accounts (logins) and switch between them, and an account can join several organizations and switch between those. Most people have one of each, so the single case comes first ([ux.md](ux.md#one-account-one-organization)).

- **Account, organization, membership** — an account is a person, with a UUIDv4 id like any resource, found by its unique identity-provider `iss` and `sub`, and belongs to no organization. The organization is the tenant. A membership joins the two and carries the role and its [state](#resource-state) (`ACTIVE`, `SUSPENDED`). What belongs to the person (devices, passkeys, recovery codes, second factors) hangs off the account, not a membership
- **Isolation is a parameter and a test** — org-scoped resources live under `/organizations/{org}/…`, never scoped by a header or a token claim, and the role is read per request ([security.md](security.md#authorization)). Every org-scoped record carries the organization id, every store method on it takes the id as a required parameter, and a store conformance test proves one organization can't read another's records
- **Accounts on a device stay apart** — each signed-in account has its own auth session and its own device keys. A key shared across accounts would let the server link a person's work and personal accounts
- **Roles** — `OWNER` and `ADMIN` always, then `MEMBER` for one non-admin role, or `EDITOR` and `VIEWER` for two. Only an owner manages billing and what reaches it: adding or removing an owner, deleting the organization. An owner can do everything an admin can, admins everything else, and the last owner can't leave or demote themselves

## Tenant Admin and Ops

"Admin" means the customer's admin, as it does at Google Workspace, Slack, Atlassian and Shopify. The vendor's own staff work in a separate **ops** plane. Words that name customer roles elsewhere ("super admin", "staff", "system") are never used to name an ops role, API or UI. The term "ops" is a house convention: vendors call this plane different things, and no standard names it.

- **Tenant admin is a role** — tenant roles ([Tenancy](#tenancy), wire enums like any other: [Resource State](#resource-state)) apply to org-scoped resources in the product API (`/organizations/{org}/…`), and tenant settings live in the product app. There's no separate admin API
- **Ops is its own service** — its own console and API at `ops.<product domain>` (`ops.example.com`, with `ops.example.dev` for dev; the rest follow [Environment Domains](#environment-domains)), behind IAP. The code is `web/ops/` and `api/ops/`, one container each in that service, each with its own version ([versioning.md](versioning.md#components))
- **One origin** — the console at `/`, the API at `/api/v1/…`. IAP authenticates with a session cookie, so a second host would add a second IAP session, CORS preflights that IAP blocks by default, and `fetch` calls that fail on IAP's sign-in redirect. The product splits `api.` from its app hosts only because its bearer tokens cross origins cleanly
- **The host names the plane** — ops paths follow the product's convention without repeating the plane (`/api/v1/organizations/{org}`, not `/api/v1/ops/…`). The ops `v1` versions independently of the product API
- **Roles** — one `OPS` role; split it only when a need appears. An ops role never shares a name with a tenant role
- **Overrides live in ops records** — a per-tenant override ops sets (a raised limit, a flag, a comp) is its own ops record, set only from the ops console, never a field on a tenant resource the product API reads or returns; the product API exposes only the effective value, so an override can't leak to the tenant or be set through their API
- **Audited** — every ops action writes an [activity log](#activity-log) entry with the actor's `sub` and the target organization, and ops reads of tenant data are logged too. Time-limited support sessions are optional
- **Prefer a coarse control** — for an admin, incident or safety control, one coarse action that covers about 80% of cases beats a set of fine-grained ones, even if it's a little aggressive on the other 20%: in a password broker, "Suspend member" and "Pause provider (one or all)", not separate revoke-all-for-member, disconnect-member-connection and revoke-member-devices actions. It keeps the surface small on every platform and the web. Its over-reach must be undoable (suspend, not delete; erasure stays its own action), it takes effect on the next request ([security.md](security.md#authorization)), and it errs toward stopping too much, never too little
- **Same registrable domain** — ops cookies are host-only `__Host-` cookies, and state-changing ops requests must be same-origin, because sibling subdomains are same-site ([security.md](security.md#shared-domain-cookies))

Identity, bootstrap, revocation and break-glass: [security.md](security.md#authorization). IAP, custom-domain and Terraform setup: [gcp.md](gcp.md#ops-plane-on-iap).

## State Management

- Keep state as local as possible
- Immutable data by default ([Immutable Values](#immutable-values))
- Single source of truth
- Predictable state updates

## Language-Specific Guidelines

- **[Python](python/architecture.md)**
- **[Swift](swift/architecture.md)**
- **[Kotlin](kotlin/architecture.md)**
- **[Go](go/architecture.md)**

[RFC 3339]: https://www.rfc-editor.org/rfc/rfc3339
[RFC 6648]: https://www.rfc-editor.org/rfc/rfc6648
[RFC 6901]: https://www.rfc-editor.org/rfc/rfc6901
[RFC 6902]: https://www.rfc-editor.org/rfc/rfc6902
[RFC 7396]: https://www.rfc-editor.org/rfc/rfc7396
[RFC 7493]: https://www.rfc-editor.org/rfc/rfc7493
[RFC 8259]: https://www.rfc-editor.org/rfc/rfc8259
[RFC 8594]: https://www.rfc-editor.org/rfc/rfc8594
[RFC 9110]: https://www.rfc-editor.org/rfc/rfc9110
[RFC 9113]: https://www.rfc-editor.org/rfc/rfc9113
[RFC 9457]: https://www.rfc-editor.org/rfc/rfc9457
[RFC 9557]: https://www.rfc-editor.org/rfc/rfc9557
[RFC 9562]: https://www.rfc-editor.org/rfc/rfc9562
[RFC 9745]: https://www.rfc-editor.org/rfc/rfc9745
[gh-marketplace]: https://docs.github.com/actions/creating-actions/publishing-actions-in-github-marketplace
[OpenAPI]: https://spec.openapis.org/oas/
[ProtoJSON]: https://protobuf.dev/programming-guides/json/
[Trace Context]: https://www.w3.org/TR/trace-context/
[Fetch]: https://fetch.spec.whatwg.org/#http-cors-protocol
[JSON:API]: https://jsonapi.org/format/
[AIP-126]: https://google.aip.dev/126
[AIP-136]: https://google.aip.dev/136
[AIP-151]: https://google.aip.dev/151
[AIP-162]: https://google.aip.dev/162
[AIP-203]: https://google.aip.dev/203
[AIP-216]: https://google.aip.dev/216
[draft-inadarei-api-health-check]: https://datatracker.ietf.org/doc/html/draft-inadarei-api-health-check
[ASVS 5.0]: https://github.com/OWASP/ASVS/blob/master/5.0/en/0x22-V13-Configuration.md
[Cloud Run reserved paths]: https://docs.cloud.google.com/run/docs/known-issues#reserved-url-paths
[GDPR]: https://eur-lex.europa.eu/eli/reg/2016/679/oj
[draft-ietf-httpapi-idempotency-key-header]: https://datatracker.ietf.org/doc/draft-ietf-httpapi-idempotency-key-header/
[draft-ietf-httpapi-ratelimit-headers]: https://datatracker.ietf.org/doc/draft-ietf-httpapi-ratelimit-headers/
[gh-env]: https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-commands#setting-an-environment-variable
