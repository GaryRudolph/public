# Standards

These are the engineering rules my coding agents follow, written down so a person can read them too. A short always-on core loads in every agent session; the files here load when a task needs them (an API change reads `architecture.md`, a commit reads `git.md`). Start with [architecture.md](architecture.md): it holds the most opinionated rules, and the platform and language files build on it.

Each entry gives the file's gist and a rule or two that you might not have guessed.

## Core standards

### [Architecture](architecture.md)

Repo layout, layering, constructor injection, immutable values, and the REST contract: errors, timestamps, health, resource state and history, idempotency.

- Every repo names its components the same way (`api/`, `web/`, `site/`, `apple/`, `android/`, `cli/`), several of a kind nest one level down, and both halves of an open core match ([Repo Layout](architecture.md#repo-layout)).
- Values are built whole and validated in the constructor, with no setters, and a change returns a new copy. A shared value then needs no lock, and the no-op write check is a plain `==` ([Immutable Values](architecture.md#immutable-values)).
- Optimistic concurrency is `ETag` on reads and `If-Match` on writes, with `412` on a stale write. A write that changes nothing creates no revision and keeps the ETag ([Resource History](architecture.md#resource-history)).
- A retried write never replays a stored response, and with a key never does the work twice: a `POST` with a repeated `Idempotency-Key` gets `303 See Other` to the resource, and an update with a stale `If-Match` whose change is already there gets `200` instead of `412` ([Idempotency](architecture.md#idempotency)).
- IDs are random UUIDv4, never time-ordered, so lists sort on `(createdAt, id)`. Timestamps are UTC with `Z`, truncated to microseconds on write so a value reads back as written ([Timestamps](architecture.md#timestamps)).
- Delete is `state: DELETED` and a `404`, with no `isDeleted` or `deletedAt`; `updatedAt` is the delete time ([Resource State](architecture.md#resource-state)).
- Authorization runs before `412`, `409` and validation, so an error never confirms a resource exists ([Hidden Resources](architecture.md#hidden-resources)).
- Unknown request members are a `422`, not silently dropped. In RFC 9457 errors, `type` is the only field clients branch on ([Error Responses](architecture.md#error-responses-rfc-9457)).
- An account is a person and belongs to no organization; a membership joins it to one, with the role. Each account signed in on a device keeps its own device keys, so the server can't link a person's work and personal accounts ([Tenancy](architecture.md#tenancy)).
- `/health` returns `200` whenever the instance works, even with a dependency down, so one database outage can't make a platform restart the whole fleet ([Health](architecture.md#health)).
- The request id is minted by the server and never read from the request ([Custom Headers](architecture.md#custom-headers)). Money is an exact decimal, never a float, and a string on the wire ([API Design](architecture.md#api-design)).

### [Security](security.md)

Authentication, authorization, cookies, input validation, encryption and erasure, and what an agent may do with a CLI.

- Identity is the issuer plus the subject (`iss` + `sub`), never the email, which can be reassigned or shared ([Authorization](security.md#authorization)).
- Every command an agent or script runs names its account, project or context on the command line, and none changes the shared default (no `gcloud config set`, `kubectl config use-context`): several sessions share one home directory ([Explicit CLI Identity](security.md#explicit-cli-identity)).

### [Secrets](secrets/README.md)

Secrets committed as SOPS + age ciphertext, in one of two strategies: a private repo's own `secrets/` folder ([single-repo.md](secrets/single-repo.md)), or a private estate repo shared by several repos ([estate.md](secrets/estate.md)). [makefile.md](secrets/makefile.md) lists the `secrets-*` targets for both.

- A public repo has no `secrets/` folder, even encrypted: its history is permanent and public, and the file names alone reveal what you hold. It uses OIDC, an estate grant, or a plain GitHub secret ([Public repos](secrets/README.md#public-repos)).
- Every value in a secret file is encrypted, with no `encrypted_regex`. A name-based rule commits the first secret whose name doesn't match ([What goes in](secrets/single-repo.md#what-goes-in)).

### [Infrastructure](infrastructure.md)

How an organization's foundation is laid out and changed: one private infrastructure repo, `stacks/<owner>/<provider>/<name>`, short-lived CI identities, and one grant made by hand.

- A product is a folder in the company's one cloud organization, with `dev`, `prod` and `infra` inside, never an organization of its own ([Organization and Hierarchy](infrastructure.md#organization-and-hierarchy)).
- The Owner grants themself one role by hand and Terraform grants the rest; no plan or apply through the repo can remove the Owner's access ([Bootstrap](infrastructure.md#bootstrap-one-grant-by-hand)).
- The standard holds what any organization's repo has; the repo holds its own steps, and a missing how-to is written in the repo in the same PR ([The Standard and the Repo](infrastructure.md#the-standard-and-the-repo)).
- Every drift issue carries its owner's `product:<owner>` label, so a product's drift reaches its own chat channel and the organization's goes to `#infrastructure` ([Chat](infrastructure.md#chat)).

### [Chat](chat.md)

One chat channel per product (`#nowline`) or topic (`#infrastructure`), fed by the chat tool's GitHub app, with an agent in it that people start.

- Everything about a product goes in its one channel, not channels per kind. A repo shared by several products reaches each one's channel by a `product:<name>` label set when the issue is created ([Shared Repos Route by Label](chat.md#shared-repos-route-by-label)).
- A person or a schedule starts the agent, never a bot's post: Claude Tag reads other apps' posts as context and doesn't answer them ([Starting the Agent](chat.md#starting-the-agent)).

### [Testing](testing.md)

Coverage targets, test structure, and mocking rules.

- Prefer fakes over mocks, and keep a fake honest with one conformance suite that runs on the fake in every run and on the real adapter in CI ([Conformance Suites](testing.md#conformance-suites)).
- Coverage is read per package, because the total hides an untested one. It is a review signal, not a CI gate ([Coverage Requirements](testing.md#coverage-requirements)).

### [Git Workflow](git.md)

Branching, worktrees, commit and PR format, and how an agent behaves with git.

- An agent commits and pushes freely on a task branch and only when asked on a shared one (`main`, a release branch, a branch with an open PR) ([Task branches and shared branches](git.md#task-branches-and-shared-branches)).
- A cloud runner pushes after every commit, because unpushed work is lost when the VM is reclaimed ([Rules](git.md#rules)).
- A change that needs another open PR's code stacks on it only when the code truly depends on it, waiting would cost, and the stack stays small. Outside a run the lower PR's shape must also be settled; inside one, the root stacks past a PR the Owner hasn't approved yet ([Stacked PRs](git.md#stacked-prs), [solo.md](solo.md#prs-and-merges)). A needed stack is a GitHub native stack where the repo allows one and a plain chain otherwise, squash-merged either way. Stacks merge bottom first, and merging a layer merges everything below it.

### [Review Guides](review.md)

How an agent hands a change to a human reviewer: a visible TL;DR an engineering manager understands in about two minutes on a phone, with the detail for the engineer reading the code collapsed under it. `review.md` holds the tiers, the description layout and the before and after; companions split off by reader: [agent reviews on a PR](review-agent.md) (labels, levels, triage, the fast lane), [visuals](review-visuals.md) (images, hosting, plan-time preview, review surfaces), and its [cookbook](review-visuals-cookbook.md) (named approaches for where evidence lives, rendering recipes per platform, comparison and proof), with the central review site built on [GCP](review-visuals-site-gcp.md), [Cloudflare](review-visuals-site-cloudflare.md) or [Azure](review-visuals-site-azure.md).

- Each area of a change is tagged `[study]`, `[check]`, `[skim]` or `[skip]`, and the PR's tier is the highest tag. When an area could take either of two tags, it takes the deeper one ([Review tiers](review.md#review-tiers)).
- The TL;DR stays at system level: customer- and product-facing names and the system's shape exactly, no implementation detail, and the before and after drawn where it can be (C4 for components, UML for classes and tables, a URI and payload snippet for an API, one row per case for config and behavior). It says what the change gives up if it's right on a `Trade-off:` line ([Time to understand](review.md#time-to-understand), [Trade-off](review.md#trade-off)).
- An agent's review findings are each tiered the same way before the agent acts on them, and the tier opens its reply ([Agent reviews on a PR](review-agent.md#agent-reviews-on-a-pr)).
- If the visual fits in the description, it goes there: Mermaid for a diagram, side-by-side images for what a person looks at. If it would make the PR excessively long, the key pair stays visible and the rest goes in a closed block or links to where the repo publishes it ([Visual changes](review-visuals.md#visual-changes)).
- Visual evidence is a comparison (before and after) or a proof (after only); the Owner sees it on a session page first, and the PR gets it by the repo's named approach. A private repo never uses a Pages preview site, which is public without Enterprise; its galleries go on the organization's central review site, a URI space per repo that needs no setup to add, filled by a strategy that meets the goals (one build visual by visual, phone and desktop, compare any two builds narrowed to what changed) ([cookbook](review-visuals-cookbook.md#choosing-an-approach)).
- Every review comment starts with a label. `blocking:` must name a trigger that happens in real use today and say what breaks ([Giving feedback](review-agent.md#giving-feedback)).

### [Codebase Review](codebase-review.md)

Reviewing `main` after integration: what drifts across many merged changes and across repos.

- Incremental reviews read every line since the last logged review, with the range recorded as commit SHAs on the default branch, so squash merges can't erase the anchor ([Anchors](codebase-review.md#anchors)).
- A review is due on commits and changed lines, not on the calendar: 20 commits or about 8,000 lines since the last one ([When](codebase-review.md#when)). Inside a run the root runs one before each check-in instead ([solo.md](solo.md#review-in-three-layers-each-once)).

### [Versioning](versioning.md)

Which scheme applies to what you're versioning, and how a build is cut, built once and promoted.

- Contracts (URL paths, wire and file formats) use an integer major (`v1`, `v2`); artifacts use SemVer. They bump independently ([Two regimes](versioning.md#two-regimes)).
- A candidate `vX.Y.Z-rc.N` or the release `vX.Y.Z` is cut, the tag is built once, and those bytes are promoted through up to five stages; only `dev` and `prod` are required ([Stages](versioning.md#stages), [Promote](versioning.md#promote)).
- `version.txt` holds the version `main` is working toward, and a build's label says who built it: `2.4.1-dev+abc1234` from `dev.yml`, no label only on the real release ([Version](versioning.md#version)). Store build numbers are the commit count times 100.
- A hotfix goes on a short-lived release branch, one per component at a time ([Release branches](versioning.md#release-branches)).
- Each thing released on its own has its own version and tags prefixed with its folder: `site/v1.1.0`, `web/ops/v0.5.0` ([Components](versioning.md#components)).

### [Versioning by platform](versioning-platforms.md)

What each platform's version fields carry, app flavors, the version string grammars and model packs.

- Each app flavor's bundle ID is its server environment's domain reversed, so the ID says which servers a build talks to ([App flavors](versioning-platforms.md#app-flavors)).
- Every artifact's `beta` is an opt-in pointer named `beta` where the platform allows a name ([Per-platform surfaces](versioning-platforms.md#per-platform-surfaces)).

### [Versioning worked flows](versioning-flows.md)

Five flows, each a generated picture and a commit-by-commit table: a normal release, a store rejection, a fix from `main`, a hotfix, and releasing what a candidate tested.

### [Makefile](makefile.md)

A shared target vocabulary and self-documenting `make help`, for single repos and multi-repo workspaces.

- Targets that change something remote refuse to run without `CONFIRM_<ACTION>=1`, so a stray `make deploy` from a human or an agent stops ([Danger guards](makefile.md#danger-guards)).
- Bare `make` prints help, and the verb is `format`, never `fmt` ([Universal conventions](makefile.md#universal-conventions)).

### [Documentation](documentation.md)

What to document, and who each doc is for.

- Every doc has one reader, a person or an agent, never both. Human docs carry no agent instructions, and agent docs link the human ones instead of restating them ([Doc Audience](documentation.md#doc-audience)).
- Docs form a ladder: each README gives the gist of its children and links down, and never copies them ([README Ladder](documentation.md#readme-ladder)).
- A repo's `AGENTS.md` maps each kind of change to the docs it updates, and every PR is checked against that map before it's marked ready. Outside a run, a milestone step's PR also marks the step done in its spec, so the spec never says less than `main` has built. Inside a run only the root writes the spec, and it reaches `main` once, in the run's last PR ([Docs Map in AGENTS.md](documentation.md#docs-map-in-agentsmd), [Steps within a milestone](documentation.md#steps-within-a-milestone), [solo.md](solo.md#the-milestone-file)).

### [Plan Execution](plan-execution.md)

How multi-step plans run across models of different cost: tier tags, waves, delegating, cost and tokens. `plan-execution.md` holds the fail-closed rule and the delegating rules and indexes the rest, split by reader so an agent reads only what its step needs: [tagging](plan-tagging.md), [models and prices](plan-models.md), [waves](plan-waves.md), [progress marks](plan-progress.md), [tokens](plan-tokens.md), [expected cost](plan-cost.md), and [handing work to another session](session-handover.md).

Each tier runs one model at one effort, and a step that stalls moves up a tier rather than up in effort ([Model picker](plan-models.md#model-picker)). In Claude Code, measured on CursorBench 4.1 (as of 2026-12-03):

| Tier | For | Model (effort) | Score | $/task | Over the tier below | Over Sonnet high |
|---|---|---|---|---|---|---|
| `[fast]` | Mechanical, fully specified edits | Haiku (medium) | 34.2% | $0.17 | n/a | 22% worse for 12% of the cost |
| `[exec]` | Building to a clear target | Sonnet (high) | 43.8% | $1.41 | 28% better for 8.3× the cost | baseline |
| `[deep]` | Design, ambiguity, hard debugging | Opus (high) | 54.5% | $3.87 | 24% better for 2.7× | 24% better for 2.7× |
| `[xdeep]` | Rare: `[deep]` already failed, or a quiet and costly mistake | Fable (xhigh) | 58.8% | $17.84 | 8% better for 4.6× | 34% better for 12.7× |

No Claude tier runs at `max`: it buys 1 to 3 points for about twice the cost.

- When a step could be `[exec]` or `[deep]`, it is tagged `[exec]`: review catches a miss, and an unneeded `[deep]` tag costs 2.6 times as much on every such step ([Tiers](plan-tagging.md#tiers)).
- A question needs an explicit yes. A timeout, an empty reply or a background-task notification is never approval ([fail-closed rule](plan-execution.md#stop-gate-semantics-fail-closed)).

### [Solo operating model](solo.md)

How one Owner runs many agents: a root session runs an approved plan from its milestone file, and the Owner's attention is the budget.

- Approving the plan approves the run. The root stops only for one-way actions and for what only the Owner can decide, and keeps going on anything reversible, logging it for the walk ([When it involves the Owner](solo.md#when-it-involves-the-owner)).
- Runner pools are capped and shared, so the root starts children one at a time, three live at most, and when a pool leaves one `PENDING` it says so and builds the rest in subagents, which hold no runner ([Sessions and worktrees](solo.md#sessions-and-worktrees)).
- Under `Optimize: unattended` a milestone boundary asks nothing and its items wait for the next planned sitting; `personal-unattended` holds the rules ([Unattended runs](solo.md#unattended-runs)).
- A script decides whether the root may merge; the root can only say no. The gate reads GitHub and the diff, never a label the author wrote ([PRs and merges](solo.md#prs-and-merges)). A PR whose squash revert alone doesn't undo it is never a root merge ([Blast radius](review.md#blast-radius)).

### [Code Style](code-style.md)

Naming, formatting and imports, kept short; the language files carry the detail.

- A function over about 50 lines is a smell test, not a gate. Extraction that threads state through new parameters is worse than the long function ([Anti-Patterns](code-style.md#anti-patterns)).

### [Collaboration](collaboration.md)

How I work with agents, mined from my own sessions: how to read what I type, how to bring me a decision, and what makes me repeat myself.

- A question is never a go, even next to a pending ask, and the last of several quick messages is my current position ([Reading the Owner's Messages](collaboration.md#reading-the-owners-messages)).
- Check the live state before reporting it: whether a PR merged, what's pushed, what another session already did. Acting on stale state draws my sharpest corrections ([Check Before You Speak](collaboration.md#check-before-you-speak)).
- Every handoff says the order: who acts next, what can run in parallel, and each prompt ready to paste ([Order and Handoffs](collaboration.md#order-and-handoffs)).
- An agent reaches me in one of three fixed shapes: an FYI it doesn't wait on, a decision laid out as a walk item, or an action only I can take. On a task branch, reversible work keeps going, with an FYI checkpoint where a shape gets fixed and redirecting is still cheap ([Three Ways to Reach the Owner](collaboration.md#three-ways-to-reach-the-owner)).

### [Session Media](media.md)

Phone-sized previews of renders, flyovers, stills and 3D.

- Never send an original to chat. Send a 720p H.264 clip of 10 seconds or less (8 MB cap) and link the original in object storage ([Previews and originals](media.md#previews-and-originals), [Video](media.md#video)).
- A source longer than the cap gets sped up or cut, not squeezed to a lower resolution.

### [Platform Parity](platform-parity.md)

For products with native iOS and Android apps: the two codebases mirror each other.

- Feature modules, view models, repositories and domain models carry the same names on both platforms, so `LoginViewModel` in Swift is findable as `LoginViewModel` in Kotlin ([Naming Parity](platform-parity.md#naming-parity)). Mechanics stay idiomatic to each platform.

### [UX](ux.md)

Product-level UX calls, the same on every platform and the web.

- Design for one account and one organization first: a choice with one option never appears, but the current account and organization keep their place on screen, so a second one moves nothing ([One Account, One Organization](ux.md#one-account-one-organization)).
- Feedback on one platform's screen applies to every platform's matching screen unless a platform's conventions differ ([Across Platforms](ux.md#across-platforms)); modals, labels and sign-in follow the [House UI Conventions](ux.md#house-ui-conventions).

## Platform-specific standards

### [GCP and Firebase](gcp.md)

How to meet the security, architecture and infrastructure rules on Google Cloud and Firebase.

- Urgent access revocation is an app-side deny list keyed by `sub`. IAP group changes take minutes to hours to propagate, and only the app-side check is immediate ([Revocation](gcp.md#revocation)).
- With the Firebase Auth emulator variable set, the Admin SDK accepts unsigned tokens with any claims, so the single token-verify function rejects everything unless the project id starts with `demo-` ([Firebase Emulator Guard](gcp.md#firebase-emulator-guard)).

## Language-specific standards

Each language folder follows the core file of the same name, plus the language's own tools.

### Python

[Code style](python/code-style.md), [architecture](python/architecture.md), [testing](python/testing.md), [documentation](python/documentation.md), [security](python/security.md). FastAPI and Pydantic v2, Ruff, pytest with Hypothesis, argon2id for passwords. Wire enums spell out their values, so `auto()` is for internal enums only ([Enumerations](python/code-style.md#enumerations)). Pydantic models are frozen and change through a `replace` that revalidates, never `model_copy(update=…)`, which skips validation ([Immutable Values](python/architecture.md#immutable-values)).

### Swift

[Code style](swift/code-style.md), [architecture](swift/architecture.md), [state and observation](swift/state-observation.md), [testing](swift/testing.md), [documentation](swift/documentation.md), [security](swift/security.md). App state lives in `@Observable` stores, and `NotificationCenter` is not used for internal state, only as a transport across a framework boundary ([state and observation](swift/state-observation.md#tldr)). Values are `struct`s with `let` only, changed through `with…` methods that go back through `init` ([Immutable Values](swift/code-style.md#immutable-values)).

### Kotlin

[Code style](kotlin/code-style.md), [architecture](kotlin/architecture.md), [testing](kotlin/testing.md), [documentation](kotlin/documentation.md), [security](kotlin/security.md). MVI with one `StateFlow<UiState>` per ViewModel. Every wire enum has an `UNKNOWN` entry, never sent, so a value the server adds later doesn't break decoding ([JSON](kotlin/code-style.md#json)). Values are `data class`es with `val` only, validated in `init`, so `copy()` can't skip the check ([Immutable Values](kotlin/code-style.md#immutable-values)).

### Go

[Code style](go/code-style.md), [architecture](go/architecture.md), [testing](go/testing.md), [documentation](go/documentation.md), [security](go/security.md). Standard-library `net/http`, manual constructor injection, table-driven tests. Firestore has no unique constraint, so a unique value is claimed with a ledger document created in the same transaction as the resource, and a taken claim is a `409` ([Firestore Modeling](go/architecture.md#firestore-modeling)). A value with an invariant has unexported fields and value-receiver `WithY` methods, which clone a slice before changing it, since a copied struct shares its backing array ([Immutable Values](go/architecture.md#immutable-values)).
