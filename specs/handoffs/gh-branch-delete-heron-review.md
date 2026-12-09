Today the rule that a remote branch is deleted with `gh api`, not `git push --delete`, lives only in `git.md` "Merging". Core.md, the only standard every session gets from turn one, had pointed there from its task-branch bullet until #221's slim dropped the pointer. Since then a runner asked to delete a branch has had nothing in its loaded context telling it to use `gh`, and one handed the Owner a `git push --delete` command to paste.

This widens core.md's "Hand me the `gh` command" bullet to cover a branch delete: the filled-in `gh api -X DELETE "repos/<owner>/<repo>/git/refs/heads/<branch>"`, never `git push --delete`, citing git.md "Merging". The Cursor rule is regenerated from it. No hook: the failure was a command handed over in chat, which no PreToolUse hook sees.

## Before and after

| Runner deletes or hands over a branch delete | Before | After |
| --- | --- | --- |
| Rule in turn-one context (core.md) | none; git.md "Merging" only, no pointer | `gh api -X DELETE .../git/refs/heads/<branch>`, cited to git.md "Merging" |
| Command handed to the Owner | whatever the model defaults to (`git push origin --delete`) | the filled-in `gh api` command |

## Review guide

Review tier: [check], because it rewords a rule agents read.
Blast radius: every session loading the personal standards; prose only, a revert is safe.
Review time: ~2 min
Docs: no row applies (no README quotes the branch-delete rule)

1. [check] [`plugins/personal/skills/personal-standards/core.md`](https://github.com/GaryRudolph/public/compare/main...claude/magical-allen-90gzh0#diff-c1e2d2bf9b7fab8b83d3edd958794a2bf08b42577e5266e9ccf8a9673588c443): the bullet's title and new sentence agree with git.md "Merging"
2. [skip] [`plugins/personal/cursor/rules/personal-core.mdc`](https://github.com/GaryRudolph/public/compare/main...claude/magical-allen-90gzh0#diff-39a8d78a12609c027a769b918fbe42135cdb4da5ab7deaa55bb03bb12d504a79) (`make -C agents cursor-core-rule`)

## Validation

- `make -C agents -j4 -O validate test`: pass (core.md 14,196 of 14,500 characters)

## Rollback

Revert the squash commit.

<details>
<summary>[check] Standards</summary>

`collaboration.md` cites this bullet by its old title, which is still a prefix of the new one, so the citation still lands.

</details>

Assisted-by: Claude Code

https://claude.ai/code/session_01U87if6NtSJwnJsjxvZMAiL
