# Working in this repo

The personal standards load separately: from the `personal` plugin in
Claude surfaces, or from the home-directory blocks `agents/Makefile`
installs. This file only covers the layout of this repo.

- `plugins/` is the source of truth for standards and skills. The repo-root
  `standards` and `agents/AGENTS.md` paths are symlinks into
  `plugins/personal/skills/personal-standards/`. Edit the real files.
- Keep every plugin self-contained: no paths above the plugin root, no
  top-level `bin/`. See `plugins/maintaining.md` for the rules.
- Whenever a new skill or rule is proposed, or one under `plugins/` is
  changed (in chat, a plan or a PR), run `personal-mvb` on that proposal
  before it is written: it's user-invoked, so read
  `plugins/personal/skills/personal-mvb/SKILL.md` and follow it. Its
  verdicts go in the PR's review guide. It audits the proposal, never the
  whole repo.
- `plugins/personal/cursor/rules/personal-core.mdc` is generated from
  `core.md`; after editing `core.md`, run `make -C agents cursor-core-rule`.
- The `agents/lib/` scripts take their identity from `ORG`.
- After changing anything under `plugins/` or `agents/`, run
  `make -C agents -j4 -O validate test` before you push (the targets run
  side by side; drop `-O` on macOS's make 3.81). While fixing, rerun only
  the targets that cover what you touched (`make -C agents
  test-orchestrate`; `make -C agents help` lists them), then the full run
  once before the push.
- `specs/agent-distribution.md` explains why the repo is laid out this way;
  `agents/runbook.md` has the setup steps.
- Audience: `plugins/` is written for agents. `user-manual/` and
  `resume/` are written for people, in the Owner's own style: keep their
  form (the manual is a man page: NAME, SYNOPSIS, OPTIONS, SEE ALSO), don't
  hold them to the drafting rules in `personal-my-voice`, and don't read
  them as agent instructions (how agents work with the Owner is
  `standards/collaboration.md`). `howtos/` serves both: people read them,
  and Claude Code can follow them.

## Merging

Inside a run the root merges what the merge gate clears
(`plugins/personal/skills/personal-plan-orchestrate/scripts.md` "The merge
gate"). Merging to `main` deploys only the Owner's dev environment. An
auth-looking name holds back no Markdown path anywhere in the repo, and
agent-rule Markdown outside the enforcement folders (standards, `core.md`,
`SKILL.md` bodies, reference docs, READMEs, the Cursor rule) may merge by
the root at `[skim]` or `[check]`; this repo's enforcement, which the gate's
floor lists, stays with the Owner: the gate and the other scripts, hooks,
guards, tests and templates under `plugins/`, `plan-models.md` (a script
parses it), everything under `agents/`, `bin/`, `dotfiles/`,
`macos-launchers/` and `setup/`, `.claude/` settings, CI, a `SKILL.md`
frontmatter edit or rename (the gate reads the file at the PR head to place
it), a Markdown patch that is missing or shaped like a symlink, and this
file. The gate reads the two lines below from `main`, so each stays at the
start of its own line.

Merge deploys: dev

Merge prose rules: yes

## Docs

Ladder: `README.md` -> `plugins/README.md` -> `plugins/<plugin>/README.md`
-> `SKILL.md`; and `plugins/README.md` -> `standards/README.md` ->
`standards/<file>.md`. Maintainers: `plugins/maintaining.md`,
`agents/README.md`. Each folder a reader opens has a landing `README.md`.

| When you | Update |
| --- | --- |
| Add, rename or remove a skill | its `## <skill>` section in `plugins/<plugin>/README.md` and its row in `plugins/README.md` "Skills" (`make -C agents test` fails until both exist) |
| Change what a skill does or its `description` | its section in `plugins/<plugin>/README.md`, and any example in `README.md` or `plugins/README.md` "A day with it" that names it |
| Add, rename or remove a standards file, or change a rule a README quotes | its entry in `standards/README.md`, and `plugins/README.md` "What the standards get right" or the root `README.md` example that quotes it |
| Change a `core.md` behavior a README shows (status line, commits, branches) | the `README.md` or `plugins/README.md` example that shows it |
| Change a manifest, hook, marketplace or loader rule | `plugins/maintaining.md` |
| Add or remove a top-level directory | the root `README.md` "Everything else" table, and a landing `README.md` in it |
| Add, remove or repurpose a file in `dotfiles/`, `setup/` or `bin/` | that folder's `README.md` |
| Add, rename or remove a `personal-release` template | `personal-release`'s `setup.md` copy steps, `migrate.md` "Every repo" and `design.md` "Modules" |
| Change what the `agents/` installer writes | `agents/README.md` and `agents/runbook.md` |
| Change the merge gate's floor, its prose carve-out, or this file's `## Merging` lines | `personal-plan-orchestrate/scripts.md` "The merge gate" and `prs.md` "Merging", solo.md "PRs and merges", and the `personal-plan-orchestrate` section of `plugins/personal/README.md` |
| Add, rename or replace a file in `resume/` (a new resume version, a bio, the photo) | the table in `resume/README.md`, and the resume PDF link in `user-manual/README.md` |

Links inside `standards/` stay inside it: the folder is also reached through
the repo-root `standards` symlink, where `../` resolves somewhere else.
