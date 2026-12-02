Today, people asking what the plugin does land on `plugins/README.md`, which opens with vendor manifests, hook output caps and loader rules, then a skills table that copies each `SKILL.md` description. The root README is a flat folder list. Nothing in the standards says who a doc is for, how READMEs should layer, or which doc an agent must update when it changes something, so docs drift in every repo the agent works in.

This adds that convention to the standards (`documentation.md`: Doc Audience, README Ladder, Docs Map in `AGENTS.md`), carries it to other repos through `personal-repo-baseline` (an `AGENTS.md` `## Docs` section plus a `lychee --offline` link check), and dogfoods it here: a gist-first root README and plugin pitch, one human README per plugin, landing READMEs, and CI that fails when a skill has no README section or a relative link breaks.

## Before and after

| A reader opens | Before | After |
| --- | --- | --- |
| `README.md` | Numbered list of 10 folders | What the repo is, 3 concrete plugin examples, 1 dotfiles example, then the folder table |
| `plugins/README.md` | Manifests, hook caps, loader rules; 16 long skill rows | What the plugin does, "a day with it" table, 6 standards rules, skills grouped by job with one-line gists, install |
| A skill | Its `SKILL.md` (agent instructions) | `plugins/personal/README.md#<skill>`: you say, you get, an example, then the `SKILL.md` link |
| `dotfiles/`, `setup/`, `bin/` | No README | A landing README each |
| `personal-repo-baseline` in another repo | 5 items | 6: adds the `AGENTS.md` docs map and the link-check workflow |
| CI here | No doc checks | `docs-check.py` in `make -C agents test`; `docs.yml` runs lychee offline |

## Review guide

Review tier: [check]
Blast radius: docs and CI in this repo, plus the guidance every agent session loads (one new `core.md` bullet) and what `personal-repo-baseline` proposes in other repos. Docs only at runtime; revert is clean.
Review time: ~15 min

Reading order:
1. [check] [`documentation.md`](https://github.com/GaryRudolph/public/compare/main...claude/peaceful-ritchie-eca1ra#diff-b7882fb636b4c260c4fcfbe86d9ac43e05c6f0b703e7e1a6cbf4da3356116ed8): the three new sections are rules you want every repo held to.
2. [check] [`core.md`](https://github.com/GaryRudolph/public/compare/main...claude/peaceful-ritchie-eca1ra#diff-c1e2d2bf9b7fab8b83d3edd958794a2bf08b42577e5266e9ccf8a9673588c443): the one new always-on bullet is worth its context cost.
3. [check] [`README.md`](https://github.com/GaryRudolph/public/compare/main...claude/peaceful-ritchie-eca1ra#diff-b335630551682c19a781afebcf4d07bf978fb1f8ac04c6bf87428ed5106870f5) and [`plugins/README.md`](https://github.com/GaryRudolph/public/compare/main...claude/peaceful-ritchie-eca1ra#diff-8b2fec43efe67316d27984b7b6fe79569fa2e61ffdd6ed811aa114e29338b860): the pitch reads in your voice and every example is true.
4. [check] [`personal-repo-baseline/SKILL.md`](https://github.com/GaryRudolph/public/compare/main...claude/peaceful-ritchie-eca1ra#diff-2b563c9d22976a3d8d2917f96bddb3eff2afd3159c6fb60b7345612e205daefc) and [`repo-facts.sh`](https://github.com/GaryRudolph/public/compare/main...claude/peaceful-ritchie-eca1ra#diff-a9efcf1cc213b0b5a815eb241f555b014639310a391a17b57b0be67399ecb214): the script reports facts only, and the agent drafts the docs map.
5. [check] [`AGENTS.md`](https://github.com/GaryRudolph/public/compare/main...claude/peaceful-ritchie-eca1ra#diff-a54ff182c7e8acf56acfd6e4b9c3ff41e2c41a31c9b211b2deb9df75d9a478f9): the trigger table covers the changes this repo actually sees.
6. [check] [`.github/workflows/docs.yml`](https://github.com/GaryRudolph/public/compare/main...claude/peaceful-ritchie-eca1ra#diff-9cf2000c53760d837a449f874e53f792819108d3a4bf346336d0f7d082deae2c) and [`docs-check.py`](https://github.com/GaryRudolph/public/compare/main...claude/peaceful-ritchie-eca1ra#diff-a238bb202b9d98da56218fcfe89de397e6dd5fccab48f8b89ac6b7c3a001cb77): the three lychee exclusions are justified, and the coverage check can't pass with a missing section.

## Validation

- `make -C agents validate test`: passed.
- `docs-check.py` negative test: renaming one `## personal-makefile` heading failed the check with two `FAIL:` lines; restored.
- lychee 0.24.2 locally with the workflow's args: 0 errors, 231 excluded; a planted broken link exits 2.
- `test-session-start`: `core.md` still fits in 5 parts.
- GitHub rendering of the new READMEs on a phone: not run.

## Rollback

Revert the squash commit. Nothing outside this repo changes until someone reruns `personal-repo-baseline` in another repo.

<details open>
<summary>[check] areas</summary>

- **Standards** (`documentation.md`, `core.md`, `codebase-review.md`, `standards/README.md` index line, `personal-standards/SKILL.md`). Doc Audience: each doc is for a person or an agent; a human doc carries no agent instructions. Two named exceptions: the standards (shared reference) and a how-to an agent fetches by URL. README Ladder: the root README is one screen, every directory a reader opens gets a landing README, each rung summarizes and links and never copies the rung below. Docs Map: `AGENTS.md` `## Docs` holds the ladder and a "When you | Update" table. The codebase review's drift pass now flags a doc the map ties to a change but that was left unchanged.
- **Baseline item** (`personal-repo-baseline`): new `== Docs` facts (`AGENTS.md` present, `## Docs` heading present, each top-level directory and whether it has a README, workflows running lychee), a table row, an apply step, `templates/docs.yml` (`lycheeverse/lychee-action@v2`, major-tag pin like this repo's other actions; v2.9.0 is the latest release), tests.
- **Pitch** (`README.md`, `plugins/README.md`): examples are `ship it`, ETag/If-Match and no-op writes, explicit CLI identity, git email by directory; standards rules quoted from `architecture.md` and `security.md`.
- **CI** (`docs.yml`, `docs-check.py`, `agents/Makefile`): lychee excludes the root `standards` symlink and `agents/AGENTS.md` (symlinks resolve `../` from the wrong place; the real paths are checked) and `/templates/` (copied into other repos, so their links follow that repo's layout).
- **`AGENTS.md`**: `## Docs` map for this repo.

</details>

<details>
<summary>[skim] areas</summary>

- New human docs: [`plugins/personal/README.md`](https://github.com/GaryRudolph/public/compare/main...claude/peaceful-ritchie-eca1ra#diff-21377a66ca83881799f2f5ba51b698c8e27bad7da47396c97de2172c10f3b78b) (16 sections), [`plugins/workstation/README.md`](https://github.com/GaryRudolph/public/compare/main...claude/peaceful-ritchie-eca1ra#diff-e6655dc8f42a76509160f1ecc9e50b90f87d29612f68dd7c56d8712986ca455b), [`standards/README.md`](https://github.com/GaryRudolph/public/compare/main...claude/peaceful-ritchie-eca1ra#diff-1dfbb39f9efd417dcb2f858e77ecce42bf1b7b53ce4fb19d4254ed8ec072769d) (each file's standout rules; adds the four `secrets/` files it missed), [`dotfiles/README.md`](https://github.com/GaryRudolph/public/compare/main...claude/peaceful-ritchie-eca1ra#diff-a067542ef3dec33817054ef3e79b91dfc3b3e439202087156d39122617c32c65), [`setup/README.md`](https://github.com/GaryRudolph/public/compare/main...claude/peaceful-ritchie-eca1ra#diff-df84bda362aea828518df16b8dcb81dccf27da8781f47a5aaf958f4050eec41f), [`bin/README.md`](https://github.com/GaryRudolph/public/compare/main...claude/peaceful-ritchie-eca1ra#diff-5d4d2b8f472ae669a5d5e1b3716199031ef1982ce8a083f444f0231dc19e759a).
- [`plugins/maintaining.md`](https://github.com/GaryRudolph/public/compare/main...claude/peaceful-ritchie-eca1ra#diff-aad4bb4da3aef912a137902e78c539278b74c6815002faa0623cfdf56ae9ef88): the maintainer half of the old `plugins/README.md`, moved verbatim, plus "Adding a skill" now names the README section and row. `AGENTS.md` and [`agents/README.md`](https://github.com/GaryRudolph/public/compare/main...claude/peaceful-ritchie-eca1ra#diff-80ec9f41ff856af706ce4d5c9108b82e563d1c76257e4260403dd81ee7b5efc6) point at it.
- Audience and stale fixes: [`dotfiles/opencode/README.md`](https://github.com/GaryRudolph/public/compare/main...claude/peaceful-ritchie-eca1ra#diff-868ad28f19d13dcc40d264d059aa28725762ae2e2850f0df333f53a3e284edb5)'s "for agents" inventory and copy-paste prompt move to [`rollback-inventory.md`](https://github.com/GaryRudolph/public/compare/main...claude/peaceful-ritchie-eca1ra#diff-e651532e1dff98f2c6f0c80abbda0f671c1ec98ed0974d5dae957a1e74c32149); [`macos-launchers/README.md`](https://github.com/GaryRudolph/public/compare/main...claude/peaceful-ritchie-eca1ra#diff-6144954a82962616ab0d02f2d30ea3246c989a6bdb50c0f8e2717e11b003380a) uses the real profiles (`agerpoint`, `nowline` as the add-a-profile example) and drops a citation of a file not in the repo; [`dotfiles/git/README.md`](https://github.com/GaryRudolph/public/compare/main...claude/peaceful-ritchie-eca1ra#diff-9a44c7363a38206a8274806ff28caf1b1b17ce8703d7754e2bda7f644e9bb703)'s `file://` link becomes plain text.
- [`.cursor/skills/optimize-docs/SKILL.md`](https://github.com/GaryRudolph/public/compare/main...claude/peaceful-ritchie-eca1ra#diff-11b06780a84e697dbc2f4c7d2d8007c1cc9747ca884fc2cf2b929f619d7c907a) deleted: Cursor-only, outside `plugins/`, cites the retired `SHARED.md` and a 120-line limit `core.md` already exceeds; the codebase review's docs drift pass replaces it.
- [`test-repo-baseline.sh`](https://github.com/GaryRudolph/public/compare/main...claude/peaceful-ritchie-eca1ra#diff-55b07ff002f368ba9296d8cb242f37c05c806d5991678a4f61cbd6d78f90e200): present and absent cases for each new fact.

</details>

<details>
<summary>[skip] areas</summary>

- [`personal-core.mdc`](https://github.com/GaryRudolph/public/compare/main...claude/peaceful-ritchie-eca1ra#diff-39a8d78a12609c027a769b918fbe42135cdb4da5ab7deaa55bb03bb12d504a79): generated from `core.md` by `make -C agents cursor-core-rule`.

</details>

<details>
<summary>Decisions</summary>

- One human README per plugin, not one per skill: fewer files to drift, and one coverage check.
- The standards stay one shared reference for people and agents; their agent-voice sections are not split out, since `core.md` cites them by section name.
- Link checks use `lychee --offline` (relative links and anchors only), so the check never flakes on someone else's server.
- Follow-ons split out as their own PRs (different concerns): an immutability standard (all-values constructors, copy-with or builders that return a new value) and an idempotency standard (`Idempotency-Key` on `POST`, replay answers `303` to the resource; a stale `If-Match` on a write that would change nothing answers `303` instead of `412`).

</details>

Queue: standards-lantern 1

Claude-Session: https://claude.ai/code/session_01BNKwNYdrz45Ai8bu7sZ6SS

Assisted-by: Claude Code
