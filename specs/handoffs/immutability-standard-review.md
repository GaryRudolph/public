Today the standards say "Immutable by default: prefer value types and immutable data" in one line of `core.md` and one bullet in `architecture.md` "State Management", with nothing about how. Agents read that, then write classes with setters and Pydantic models they assign to after construction. Two Python examples also type money as `float`, which contradicts the money rule (exact decimal, string on the wire).

This adds an **Immutable Values** section to `architecture.md` (why, five rules, a per-language table) and the idiom in each language file, tightens the `core.md` line, and fixes the float money.

## Before and after

| Rule | Before | After |
|---|---|---|
| `core.md` line | "prefer value types and immutable data" | "values are built whole by a constructor and never set afterwards; a change returns a new copy" |
| Construction | not stated | every field set and validated in the constructor; no setters, no partly built object |
| Changing a value | not stated | copy-with or `toBuilder()` that revalidates; the old value is untouched |
| Collections inside | Kotlin/Swift row in platform-parity only | read-only types everywhere, copied on the way in |
| Python | nothing; `ApiModel` mutable, `items: list[...]` | `ApiModel` and `Settings` `frozen=True`; `ApiModel.replace()` revalidates; `tuple[...]` fields; never `model_copy(update=...)` |
| Go | `Update(..., fn func(*Book))` mutates in place | `change func(Book) Book`, then `after == h.Book`; `NewX` + unexported fields + `WithY` that clone slices |
| Python money examples | `-> float`, `tax_rate: float` | `Decimal` |

## Review guide

Review tier: [study]
Blast radius: every repo's agents copy these idioms; a wrong one spreads, but it's text and reverts cleanly.
Review time: about 15 minutes.

Reading order:

1. [`standards/architecture.md`](DIFF:architecture) [study]: the scope (what counts as a value, what doesn't) and that the rules are the ones you want copied everywhere.
2. [`standards/python/architecture.md`](DIFF:python-arch) [study]: `ApiModel.replace` instead of `model_copy(update=...)`, and `frozen=True` on `ApiModel` and `Settings`.
3. [`standards/go/architecture.md`](DIFF:go-arch) [study]: unexported fields only for values with an invariant; wire and storage structs stay exported. The Firestore `Update` signature change.
4. [`standards/kotlin/code-style.md`](DIFF:kotlin) [check]: validate in `init` so `copy()` can't skip it.
5. [`standards/swift/code-style.md`](DIFF:swift) [check]: `let` plus `with…`, and the `Decodable` bypass note.
6. [`core.md`](DIFF:core) [check]: the new line is worth its tokens in every session.

## Validation

- `make -C agents validate test`: passed (lychee anchor check runs in CI).
- The Go example compiled and passed a test (two `WithTag` calls on one value don't share spare capacity; `Equal`; constructor rejects an unknown state) on Go 1.24.
- Pydantic 2.14 / Python 3.13 checked: frozen models raise on assignment; `model_copy(update=...)` and `copy.replace` both skip validation; `replace()` via `model_validate(dict(self) | changes)` validates; `tuple[Item, ...]` decodes a JSON array and its schema is still `array`; `pydantic-settings` honors `frozen=True`. Frozen dataclass `replace`/`copy.replace` run `__post_init__`.
- Kotlin and Swift snippets: not compiled (no toolchain on the runner).

## Rollback

Revert the squash commit. Nothing executes these files; the regenerated Cursor rule reverts with it.

<details open>
<summary>[study] details</summary>

- **Pushback on the brief: `model_copy(update=...)`.** It skips validation (Pydantic documents this, and the check above confirms it), so a "change returns a validated value" rule can't use it. The standard adds a four-line `replace()` to `ApiModel` and bans `model_copy(update=...)` and `copy.replace` on Pydantic models.
- **Pushback on the brief: Go unexported fields everywhere.** `encoding/json` and Firestore only see exported fields, so making every struct unexported would force a DTO for every type. The rule applies to values with an invariant (`time.Time` is the model); request bodies and documents stay exported tagged structs, converted with `NewX` at the boundary, a constructor error on input being a `422`. Many fields go in a params struct, not a builder.
- **Builders.** Kept per the brief (seeded from `toBuilder()`, validated in `build()`), but the section says Kotlin, Swift and Python rarely need one, and names protobuf's Kotlin/Java messages as the case that does.
- **Exceptions are explicit.** ORM entities, stores and view models, caches, pools, builders and local accumulators keep mutation private and hand out values. Without this, an agent would try to freeze a SQLAlchemy row.
- **Go history example.** `Update` now takes `change func(Book) Book`; the no-op check is `after == h.Book`. Same behavior, and it no longer contradicts the new rule.

</details>

<details>
<summary>[check] details</summary>

- Kotlin: `data class` with `val` only, `require()` in `init` (runs on `copy()` and on kotlinx/Moshi-codegen decode), `_state.update { it.copy(...) }` for ViewModels, read-only collection types with `toList()` from callers holding a mutable one.
- Swift: `let` is about forcing changes through `init`, since value semantics already stop a `var` change reaching other copies. A `struct` holding a class shares it. Synthesized `Decodable` skips a custom `init`.
- `core.md` also gains "immutable values" in the `architecture.md` topic list; the Cursor rule is regenerated from it.

</details>

<details>
<summary>[skim] details</summary>

- Python money: `calculate_total_price -> Decimal` with `sum(..., Decimal(0))` so the type is `Decimal`, not `Decimal | int`; the docstring example's `tax_rate` is a `Decimal`.
- Docs ladder: one bullet under Architecture and one sentence per language in `standards/README.md`, a "No setters" bullet in `plugins/README.md`, a link from "State Management", and an "Immutable values" row in `platform-parity.md`.
- [`plugins/personal/cursor/rules/personal-core.mdc`](DIFF:mdc) [skip]: generated by `make -C agents cursor-core-rule`.

</details>

Queue: standards-lantern 2

Assisted-by: Claude Code

https://claude.ai/code/session_01BNKwNbDhX2ajtMYNcqvGjh
