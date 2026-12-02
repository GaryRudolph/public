# Docs ladder: gist first, human vs agent, kept current

Status: m1, m2, m3.s1-s2 done; m3.s3 next (Sonnet high subagent). Task branch `claude/peaceful-ritchie-eca1ra`.

## Context

People ask what the plugin does. Today `plugins/README.md` opens with vendor
manifests and loader rules (a maintainer doc), the root README is a flat
contents list, and nothing in the standards says how docs should be layered,
who each doc is for, or how agents keep docs current. The Owner wants:

- a ladder in this repo: each level gives the gist, then links one deeper;
- the standards pitched with concrete "one-shot" rules (the agent builds it
  my way first time), not only the skills;
- every doc explicitly human-facing or agent-facing;
- the convention written into the standards so it applies in every repo the
  agent works in; this repo dogfoods it.

## Findings that shape the plan

- No docs-ladder, audience or AGENTS.md-docs rule exists. Nearest hooks:
  `documentation.md` (filename case, review checklist, optional
  `specs/README.md` landing page), `review.md` `## Review surfaces` (the only
  structured AGENTS.md section: the model to copy), `codebase-review.md`
  (drift pass lists no docs; recurring findings become an AGENTS.md line or CI
  check).
- `personal-repo-baseline` carries per-repo setup ("Adding an item" recipe;
  facts-only `repo-facts.sh`). `personal-new-project` runs it last.
- `core.md`: 35.9k chars in 5 parts, ~16k headroom, but every line loads into
  every session: one pointer line only. The Cursor rule regenerates from it.
- Pitch material: ETag/If-Match, no-op writes, UUIDv4, soft delete as state +
  404, auth before 412/409, microsecond UTC timestamps, strict decoding 422,
  health 200 on dependency failure, explicit CLI identity.
- Audience audit: SKILL.md, reference files, core.md, copilot-instructions are
  agent. READMEs, runbooks, setup, user-manual, specs are human. Mixed:
  `plugins/README.md` (maintainer rules), `standards/*` (dual by design),
  `dotfiles/opencode/README.md` (agent handoff block),
  `howtos/mac-two-claude-accounts.md` (deliberate, one URL for the agent).
- No landing README in `dotfiles/`, `setup/`, `bin/`. Stale:
  `dotfiles/opencode/README.md:120` (`setup/mac.md`), `macos-launchers/README.md`
  (company1/company2, missing handoff file), `.cursor/skills/optimize-docs`
  (retired `SHARED.md`, 120-line limit core.md already breaks). Root README
  omits `specs/`, `macos-launchers/`, `resume/`.

## Decisions

- One human README per plugin, not per skill.
- Standards stay dual-audience reference; no split of agent-voice sections.
- Link checking in every repo, this one included: `lychee --offline`
  (relative links) via the baseline's CI item. This repo adds
  `agents/lib/docs-check.py` only for its own coverage fact (every skill has
  an L2 section and an L1 row).
- Retire `.cursor/skills/optimize-docs/`; the codebase review's docs drift
  pass replaces it.
- This plan is PR 1. Immutability and idempotency are separate PRs and
  separate plans (see Follow-on PRs).

## Shape

Creates:
- `plugins/maintaining.md`: the maintainer half of `plugins/README.md`, so the README can be the pitch
- `plugins/personal/README.md`: L2 human doc, one section per skill; nothing human-facing exists per skill today
- `plugins/workstation/README.md`: same for the workstation plugin
- `dotfiles/README.md`: landing page; no file covers `dotfiles/` as a whole
- `setup/README.md`: landing page for the three setup guides
- `bin/README.md`: the 14 scripts are described nowhere
- `agents/lib/docs-check.py`: skill-coverage fact for this repo (could fold into `manifests-check.py` if trimmed)
- `plugins/personal/skills/personal-repo-baseline/templates/docs.yml`: the link-check workflow the baseline copies into repos
- `.github/workflows/docs.yml`: that template applied to this repo
- `dotfiles/opencode/rollback-inventory.md`: the agent-facing rollback inventory and prompt, moved out of the human README
Modifies:
- `plugins/personal/skills/personal-standards/standards/documentation.md`
- `plugins/personal/skills/personal-standards/standards/codebase-review.md`
- `plugins/personal/skills/personal-standards/standards/README.md`
- `plugins/personal/skills/personal-standards/core.md`
- `plugins/personal/cursor/rules/personal-core.mdc` (generated)
- `plugins/personal/skills/personal-repo-baseline/SKILL.md`
- `plugins/personal/skills/personal-repo-baseline/scripts/repo-facts.sh`
- `plugins/personal/skills/personal-repo-baseline/tests/test-repo-baseline.sh`
- `plugins/personal/skills/personal-new-project/SKILL.md` (guess)
- `README.md`
- `plugins/README.md`
- `AGENTS.md`
- `agents/README.md`
- `agents/Makefile`
- `dotfiles/opencode/README.md`
- `macos-launchers/README.md`
- `.cursor/skills/optimize-docs/SKILL.md` (deleted)

## Execution

Recommended: this session with subagents, Opus high (m1.s1 and m3.s2 [deep] are the highest tier kept here). One repo, 12 steps in 4 prospective waves, no [xdeep] (rule 5).
- m1.s1, m1.s2, m3.s1, m3.s2, m3.s6, m3.s7 stay here: the convention's wording, the pitch's voice and example choice, and fixes that apply this session's audit findings.
- m2.s1, m2.s2 -> Sonnet high subagent: a baseline item following the skill's own "Adding an item" recipe, against the m1 text already in the repo.
- m3.s3 -> Sonnet high subagent: per-skill sections summarized from each SKILL.md.
- m3.s4 -> Sonnet high subagent: standards L2, briefed with the ranked standout-rule list.
- m3.s5 -> Sonnet high subagent: landing READMEs from the folders' own files.
- m3.s8 -> Sonnet high subagent: `docs-check.py` modeled on `agents/lib/manifests-check.py`.
Runner-up: this session, Opus high, if the subagents' drafts miss the Owner's voice and need rewriting here anyway.
Chosen: this session with subagents, Opus high (2026-12-01). Run unattended from m2 on, then ship (Owner, 2026-12-01).

### m1 - Standards carry the convention (done)

#### s1 - [deep] Write the docs convention in documentation.md (done)

New sections in `standards/documentation.md`:
- **Audience**: every doc is human or agent. Human: `README.md`, `docs/`,
  runbooks, specs. Agent: `AGENTS.md`, `SKILL.md`,
  `.github/copilot-instructions.md`, files a skill reads. A human doc carries
  no agent instructions (move them to `AGENTS.md` or a linked agent file); an
  agent doc links human docs instead of restating them. Exceptions: standards
  (shared reference); a how-to an agent follows from one URL (one marked
  "Instructions for Claude" section).
- **README ladder**: the root README is one screen: what it is, why you'd
  care (2-3 concrete examples), where to go next. Each directory a reader
  would enter gets a landing README. Each level summarizes and links, never
  copies the level below. Agent-facing specs are the bottom rung.
- **AGENTS.md `## Docs`**: the repo's ladder map and its update triggers,
  shaped like `review.md`'s `## Review surfaces`. Fold the existing "update
  docs in the same PR" line into it.

#### s2 - [exec] Point the rest of the standards at it (done)

- `core.md`: one bullet pointing at the s1 sections; run
  `make -C agents cursor-core-rule`.
- `codebase-review.md`: drift pass gains "docs: AGENTS.md `## Docs` triggers
  vs what changed".
- `standards/README.md`: update the documentation.md one-liner.

### m2 - Baseline item for other repos (done)

#### s1 - [exec] Add the docs facts to repo-facts.sh (done)

Per `personal-repo-baseline` "Adding an item": report AGENTS.md present,
`## Docs` heading present, top-level dirs with and without a README,
link-check workflow present. Facts only, no verdicts. Test cases in
`tests/test-repo-baseline.sh`.

#### s2 - [exec] Add the apply step and the link-check template (done)

`SKILL.md` table row and apply step: the agent drafts the `## Docs` section
from the repo's actual docs, proposes a hand edit for an existing AGENTS.md,
and adds `templates/docs.yml` running `lychee --offline` on PRs, drafts
included (look up the action's latest stable release). Check that
`personal-new-project`'s README scaffold matches the ladder's root-README
shape.

### m3 - Dogfood this repo

#### s1 - [exec] Move the maintainer half to plugins/maintaining.md (done)

Move "Why two plugins", "Rules a plugin has to follow", "Surfaces and what
they load", "Adding a skill", "Removing a skill" and the manifests table and
tree verbatim. Repoint `AGENTS.md:11` and `agents/README.md:150`. Leave the
historical `specs/reviews/` citations alone.

#### s2 - [deep] Write the L0 and L1 pitch (done)

- `README.md`: what it is, the plugin hook with 3 examples (one skill, one
  standard, one cross-harness), the dotfiles/setup hook with 1-2, then the
  contents list (add `specs/`, `macos-launchers/`, `resume/`).
- `plugins/README.md`: what it does for me; "a day with it" examples; the
  standards with 4-5 one-shot rules; skills grouped by job with one-line
  gists; install in 3 lines; link to `plugins/maintaining.md`.

#### s3 - [exec] Write the per-plugin READMEs (done)

`plugins/personal/README.md` and `plugins/workstation/README.md`: one section
per skill: what you say, what you get, one example, links to its SKILL.md and
the standard it applies.

#### s4 - [exec] Rewrite standards/README.md as the standards' L2 (done)

Per file: the gist plus its one or two standout rules, linking to the file.

#### s5 - [exec] Add the landing READMEs (done)

`dotfiles/README.md`, `setup/README.md`, `bin/README.md`, each gist first and
linking to what's below.

#### s6 - [exec] Fix audience and stale docs (done)

Move the agent handoff block out of `dotfiles/opencode/README.md` and fix its
`setup/mac.md` link; fix `macos-launchers/README.md`'s placeholder profiles
and missing handoff reference; delete `.cursor/skills/optimize-docs/`.

#### s7 - [exec] Add the Docs section to the root AGENTS.md (done)

This repo's ladder map and triggers per m1.s1: add, rename or remove a skill
-> its L2 section and L1 row; change a skill's description or behavior ->
re-read its L2 section and any L0/L1 example naming it; new top-level dir ->
L0; loader or manifest change -> `plugins/maintaining.md`.

#### s8 - [exec] Wire the checks

`agents/lib/docs-check.py` (pattern of `manifests-check.py`) into
`test-manifests`; `.github/workflows/docs.yml` from the m2 template. Run
`make -C agents validate test`.

## Follow-on PRs (separate plans)

### Immutability standard

Today: one-liners only (core.md, `architecture.md:534`,
`platform-parity.md`). Add "Immutable values" to `architecture.md` (why:
shared values need no locks, retries can't half-apply, the no-op write check
stays a plain `==`) and the idiom per language file: every field set and
validated in the constructor, no setters; a change returns a new value via
copy-with or a builder seeded from the previous value. Python frozen
dataclass + `dataclasses.replace` or Pydantic `frozen=True` + `model_copy`;
Kotlin `data class` with `val` + `copy()`; Swift `struct` with `let`; Go
unexported fields + `NewX(...)` + value-receiver `WithY` returning a copy
with `slices.Clone` / `maps.Clone`. Builders only where a constructor is
unreadable. Then add it to the L1 pitch.

### Idempotency standard

Decided: `POST` takes `Idempotency-Key`; IDs stay server-minted; the server
stores key -> request hash + resource name, caller-scoped, 24h, in the
create's transaction; replay -> `303` to the resource; same key, different
body -> `422`; first call unchanged (`201` + `Location` + body). A retried
conditional update whose `If-Match` is stale but would change nothing gets
`303` to the resource instead of `412`, checked after authorization.
Open: `202` + operation resource for async work; handler dedupe on the
event id; duplicate in flight (`409` + `Retry-After` or a short block).

Also queue as cards: `python/*` float-price examples contradict the money
rule; rules duplicated across standards (timestamps, enum fallback, CLI
identity).

## Verification

- `make -C agents validate test` passes; removing an L2 section makes
  `docs-check.py` fail; a broken relative link fails lychee.
- `test-session-start` passes (core.md part caps); cursor rule `--check` passes.
- `claude plugin validate` passes with README.md inside plugin roots.
- The baseline item's dry-run against this repo reports the facts and
  proposes nothing once m3 lands.
- Read L0 -> L1 -> L2 rendered on GitHub on a phone; each level stands alone.
