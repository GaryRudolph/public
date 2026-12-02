# Code Style — Kotlin

Follows [code-style.md](../code-style.md) and [Kotlin Official Coding Conventions](https://kotlinlang.org/docs/coding-conventions.html).

Contents: [Naming](#naming) · [Formatting](#formatting) · [File Headers](#file-headers) · [Module Structure](#module-structure) · [Key Idioms](#key-idioms) · [Type System](#type-system) · [JSON](#json) · [Collections](#collections) · [Coroutines](#coroutines) · [Error Handling](#error-handling) · [Complexity Thresholds (detekt)](#complexity-thresholds-detekt) · [Tools](#tools)

## Naming

- **camelCase** for functions, properties, locals: `userName`, `calculateTotal()`
- **PascalCase** for classes, interfaces, objects, enum entries: `UserRepository`, `sealed class UiState`. Wire enums are the exception ([JSON](#json))
- **SCREAMING_SNAKE_CASE** for `const val` and top-level constants: `const val MAX_RETRY_ATTEMPTS = 3`
- **PascalCase** for file names matching top-level class: `UserService.kt`
- Backing properties: `private val _state` / `val state`
- Test functions may use backtick names: `` fun `should return user when ID exists`() ``

## Formatting

- **4-space indentation**, no tabs; **100-char** line limit
- K&R braces; single blank line between top-level declarations; no semicolons

## File Headers

Open-source: copyright + license before package declaration. Private: shorter or none — be consistent.

## Module Structure

```kotlin
package com.example.user

import kotlinx.coroutines.flow.StateFlow
import com.example.data.UserRepository

const val DEFAULT_TIMEOUT = 5000L

data class User(val id: String, val name: String)

class UserService { }

fun User.displayName(): String = "$name ($id)"
```

No wildcard imports.

## Key Idioms

- Prefer `val` over `var`; expression bodies for single-expression functions
- `when` over cascading `if-else`
- `require()` / `check()` for preconditions
- Scope functions: `let` for nullable transforms, `apply` for configuration, `also` for side effects
- Destructuring where it improves clarity: `val (name, email) = user`

## Type System

- `data class` for DTOs and value objects
- `sealed interface` / `sealed class` for finite state sets
- `enum class` only for simple singleton variants
- `object` for singletons and namespaces

```kotlin
sealed interface UiState {
    data object Loading : UiState
    data class Success(val data: ImmutableList<Item>) : UiState
    data class Error(val message: String) : UiState
}
```

## Immutable Values

How Kotlin meets [Immutable Values](../architecture.md#immutable-values):

- **`data class` with `val` only** — no `var`, no `lateinit`, and no mutable property behind a getter. Validate in `init` with `require()`: `copy()` calls the primary constructor, so a change is validated too, and kotlinx.serialization and Moshi's codegen run `init` when they decode
- **A change is `copy()`** — `order.copy(state = OrderState.SHIPPED)` leaves `order` untouched. A ViewModel replaces its state with `_state.update { … }`, which retries on contention and never publishes a half-built state: `it.copy(isLoading = false)` for a data-class state, a new subtype for a sealed one
- **Immutable collection types** — `List` is a read-only view, not a copy: a `MutableList` passed as `List` still changes under the value. A value's collection properties are `ImmutableList`, `ImmutableMap` and `ImmutableSet` from kotlinx.collections.immutable, so the type itself forces the snapshot: callers pass `toImmutableList()`, `toImmutableMap()` or `toImmutableSet()`, which return one that's already immutable as is. UI state is a value too. A `@Serializable` DTO stays at the wire boundary and keeps `List`, `Map` and `Set`: kotlinx.serialization has no serializer for the immutable types, and a DTO that uses one compiles, then throws on the first encode. It's converted to a value before anything else holds it
- **Named arguments instead of builders** — a constructor with defaults and named arguments reads like a builder. Generated protobuf messages are the exception and keep their `toBuilder()`

```kotlin
data class Money(val amount: BigDecimal, val currency: String) {
    init {
        require(currency.length == 3 && currency.all { it.isUpperCase() }) {
            "currency $currency is not ISO 4217"
        }
    }
}

data class Order(
    val id: String,
    val state: OrderState,
    val total: Money,
    val items: ImmutableList<OrderItem> = persistentListOf(),
)

val shipped = order.copy(state = OrderState.SHIPPED) // order is unchanged
```

## JSON

- **No naming strategy** — properties are already lowerCamel, the wire casing ([API Design](../architecture.md#api-design)), so kotlinx, Moshi, Jackson and Gson need none. Write acronyms as words in the property too: `photoUrl`, not `photoURL`
- **Wire enums use the wire spelling** — values are unprefixed `UPPER_SNAKE` strings ([Resource State](../architecture.md#resource-state)). Name the entries `ACTIVE`, which Kotlin's conventions allow, or keep PascalCase entries with `@SerialName("ACTIVE")` (Moshi: `@Json(name = "ACTIVE")`) on every one
- **Unknown values fall back** — the server can add a value at any time, so every wire enum has an `UNKNOWN` entry, which is never sent
  - **kotlinx** — `coerceInputValues = true` plus a default on the property. It doesn't reach list elements; an enum that appears in a list gets a serializer with the fallback (`@Serializable(with = …)`)
  - **Moshi** — `EnumJsonAdapter.create(State::class.java).withUnknownFallback(State.UNKNOWN)` from `moshi-adapters`
- **Unknown members are ignored** — `ignoreUnknownKeys = true` in kotlinx, since a new response member isn't a breaking change. Moshi and Gson ignore them already

```kotlin
@Serializable
enum class OrderState { PENDING, SHIPPED, CANCELLED, UNKNOWN }

@Serializable
data class Order(
    val id: String,
    val photoUrl: String? = null,
    val state: OrderState = OrderState.UNKNOWN,
)

val wireJson = Json {
    coerceInputValues = true // "RETURNED" decodes to the default, UNKNOWN
    ignoreUnknownKeys = true
}
```

## Collections

```kotlin
val items = buildList {
    add("always")
    if (condition) add("sometimes")
}

val activeUsers = users.filter { it.isActive }.map { it.name }
```

## Coroutines

- Structured concurrency — never `GlobalScope`
- Expose reactive data as `Flow` / `StateFlow`

```kotlin
class UserViewModel : ViewModel() {
    private val _state = MutableStateFlow<UiState>(UiState.Loading)
    val state: StateFlow<UiState> = _state.asStateFlow()
}
```

## Error Handling

```kotlin
sealed interface Result<out T> {
    data class Success<T>(val data: T) : Result<T>
    data class Failure(val error: AppError) : Result<Nothing>
}
```

Catch specific exceptions; avoid catching generic `Exception` unless at a top-level boundary.

## Complexity Thresholds (detekt)

| Metric | Warning |
|---|---|
| Cyclomatic complexity | 15 |
| Cognitive complexity | 15 |
| Long method | 60 lines |
| Large class | 600 lines |
| Complex condition | 3 conditions |

## Tools

- **ktlint** — formatting; **detekt** — static analysis
- Run both in CI and as pre-commit hooks

```kotlin
plugins { id("io.gitlab.arturbosch.detekt") version "1.23+" }
detekt {
    config.setFrom("$rootDir/config/detekt.yml")
    buildUponDefaultConfig = true
}
```
