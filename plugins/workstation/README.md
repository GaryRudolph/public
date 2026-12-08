# workstation

The one skill that needs my Mac's files: it reads and writes the per-repo
allowlists of my coding harnesses. The overview and install steps are in
[`../README.md`](../README.md); the rest of my skills are in
[`../personal/README.md`](../personal/README.md).

## personal-allowlist-scout

Finds the build and inspect commands that are safe to auto-run, so the agent stops asking permission for them.

**You say:** `/personal-allowlist-scout`. It's user-invoked: its description stays out of every session's context, so a phrase like "propose agent allowlist" doesn't load it on its own.

**You get:** a scan of every git repo in the open workspace, with each command sorted by what it touches. Only inspect and build-and-test commands are proposed, and only where a harness's allowlist lacks them. I confirm repo by repo, and it writes just the files missing each approved command. It never writes a denylist and never edits the global allowlist; commands that recur across repos come back as a list to promote.

**Example:** the end of a run prints bullets to paste into a later session: `## Commands to promote to the personal global allowlist`, then `- pytest`.

**More:** [`SKILL.md`](skills/personal-allowlist-scout/SKILL.md), [`reference.md`](skills/personal-allowlist-scout/reference.md).
