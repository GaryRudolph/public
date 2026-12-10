# Code Style Standards

## General Principles

- **Readability over cleverness** — write code that is easy to understand
- **Consistency** — follow existing patterns in the codebase
- **Simplicity** — avoid unnecessary complexity
- **Self-documenting** — use clear names and structure

## Naming Conventions

core.md "Code Style Quick Rules" sets case, boolean prefixes, file names and colocation. Beyond those:

- Use **descriptive, pronounceable names**; avoid abbreviations unless widely understood
- Make a boolean's positive case clear
- **Singular names** for single-entity files; **plural names** for collections: `utils/`, `helpers/`
- Prefer separate projects for clean separation between services and UI

## Formatting

- Use the language community's standard indentation (typically 4 spaces); no tabs
- Line length: 80-120 characters; see language-specific guides (Python: 88, Swift: 120, Kotlin: 100)
- Comments explain **why**, not what; keep comments up-to-date

## File Headers

For open-source packages: consistent copyright and license header at top of every source file, before imports. For private projects: shorter header or none — be consistent within a repo.

## Imports

Order as core.md "Code Style Quick Rules" says. Keep module dependencies unidirectional; extract shared code to separate modules.

## Anti-Patterns

- **Large functions**: about 50 lines is a smell test, not a gate. Split where the pieces have names of their own; extraction that threads intermediate state through new parameters is worse than the long function
- **Magic numbers**: use named constants
- **Deep nesting**: use early returns/guards

## Language-Specific Guidelines

- **[Python](python/code-style.md)**
- **[Swift](swift/code-style.md)**
- **[Kotlin](kotlin/code-style.md)**
- **[Go](go/code-style.md)**
