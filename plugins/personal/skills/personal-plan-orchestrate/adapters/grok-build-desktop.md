# Grok Build Desktop adapter

What a run's calls are on Grok Build Desktop (formerly Cursor), where the
subagent tool is `Task` and nothing starts another session. The phase files
say when each call happens; this file says what stands in for it here. Any
other harness with a subagent tool and no child sessions follows the same
rules.

## What this harness has

| A run needs | Here |
| --- | --- |
| A subagent | `Task` with `subagent_type: "generalPurpose"`, a `description` (the step ids, the tier tag, a few words) and the worker brief as `prompt`. Never dispatch the plugin's own agents here: the desktop lists them without their guard |
| The tier's model | Where `Task` has a `model` parameter, the slug the Grok Build Desktop row of [plan-models.md](../../personal-standards/standards/plan-models.md#model-picker) gives the tier. Trust the schema, and don't test whether the slug took effect. Where it has none, or the slug is refused, the worker runs on the root's model. Nothing stops for a model swap |
| A worktree per unit | `Task` has no isolation, so the root adds each worktree itself beside the checkout ([git.md](../../personal-standards/standards/git.md#worktrees)), on a branch cut from the unit's base. The brief names that directory as the worker's only checkout. On return the root pushes the unit's branch to the PR's branch and removes the worktree |
| A child session | None. If the tool list ever shows a tool that starts a session, treat it as the Claude Code adapter's `create_session` and say so in a Deviation |
| A PR's driver | The root. With no child to hold it, the root builds each PR through `Task` workers and ships it itself with [`personal-ship-pr`](../../personal-ship-pr/SKILL.md), waiting as that skill's "Waiting" says for a harness that can't wake itself |
| The fallback wake, archiving | Neither exists, and with no children neither is needed |
| The scripts | The same ones, where `python3` and `gh` exist. Without `gh` the merge gate can't check, so nothing clears and every merge is the Owner's |
| Spend | The root can't read its own usage here. The `Budget:` line says `spent unknown` until the Owner pastes a figure |

## What that does to a run

- **Parallel work is `Task` calls in one message**, one per unit whose
  files don't overlap, each in its own worktree. Across PRs the root builds
  all it can, opens every draft, and then waits once, not once per PR.
- **A wait ends the turn on the Owner.** The desktop can't wake itself, so
  the root writes the file, says what it waits for (CI, a requested
  review) and ends the turn. The run goes on when the Owner says it has
  landed. A cloud agent on the desktop is the same.
- **Everything else holds as written**: the file and its one writer, the
  rubric, the merge gate, stacks, the check-in and the walk.

Record the harness once, as a Deviation: `Harness: Grok Build Desktop. No
child sessions, so the root ships every PR. Workers ran on <the tiers'
slugs, or the root's model>.`
