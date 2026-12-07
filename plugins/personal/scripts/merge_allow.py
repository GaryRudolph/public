#!/usr/bin/env python3
"""Claude Code PreToolUse hook on Bash: let the root's one merge command through without a prompt.

The root merges what `merge_gate.py` clears, and the Owner allowed that one command (D13, D30). An allowlist
entry can't say it, since the plugin path, `--repo` and `--pr` change per call. This hook says it by parsing.

It prints an `allow` decision, with a reason, only when the command is exactly these 8 words:

    python3 -I <path> --repo <owner/repo> --pr <digits> --merge

- `<path>` is absolute and its `os.path.realpath` equals the realpath of this plugin's own
  `skills/personal-plan-orchestrate/scripts/merge_gate.py` (the plugin root is `CLAUDE_PLUGIN_ROOT`, else this
  script's own place). A different file named merge_gate.py, or a symlink to one, doesn't match.
- `<owner/repo>` matches `[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+` and `<digits>` is ASCII digits only.
- The command is parsed in two steps. First any shell syntax is refused, anywhere, quoted or not: `;` `&` `|`
  `<` `>` a backtick, `$` (so `$(` and every expansion: `shlex` can't expand), a newline or carriage return,
  and also a backslash, a glob or brace character (`*?[]{}`), `~`, `#` and `!`, which a shell reads differently
  from `shlex`. Then the rest is split with `shlex` into words. The path word may be in quotes
  (`"/p/merge_gate.py"`).

A call made by a subagent (the hook input has a non-empty `agent_type`, plan-worker or any other) gets no output
too, whatever the command: only the root merges, and a worker that tries it gets the normal prompt.

Anything else gets no output and exit 0, so the normal prompt or the auto-mode check decides. It never prints
`deny` or `ask`: it can only add the one allow. Any error, non-JSON input or a tool other than Bash is silent too.
`PERSONAL_MERGE_ALLOW=0` in the harness environment turns it off.

Claude Code's hooks docs: a PreToolUse `allow` skips the permission prompt in default and acceptEdits modes, for
plugin hooks too; deny and ask rules still win; plan mode ignores it; whether it skips the auto-mode classifier
is undocumented, which is safe either way since only the one exact form is ever allowed.
"""

import json
import os
import re
import shlex
import sys

GATE = os.path.join("skills", "personal-plan-orchestrate", "scripts", "merge_gate.py")
SYNTAX = re.compile(r"[;&|<>`$\\\r\n\x00*?\[\]{}~#!]")
REPO = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+")
PR = re.compile(r"[0-9]+")
OFF = ("0", "false", "no", "off")


def plugin_root():
    root = os.environ.get("CLAUDE_PLUGIN_ROOT", "").strip()
    return root or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def matches(command):
    """True when the command is exactly the merge form."""
    if not isinstance(command, str) or SYNTAX.search(command):
        return False
    words = shlex.split(command)
    if len(words) != 8:
        return False
    py, iso, path, repo_flag, repo, pr_flag, pr, merge = words
    if (py, iso, repo_flag, pr_flag, merge) != ("python3", "-I", "--repo", "--pr", "--merge"):
        return False
    if not (REPO.fullmatch(repo) and PR.fullmatch(pr) and os.path.isabs(path)):
        return False
    return os.path.realpath(path) == os.path.realpath(os.path.join(plugin_root(), GATE))


def main():
    try:
        if os.environ.get("PERSONAL_MERGE_ALLOW", "").strip().lower() in OFF:
            return
        event = json.load(sys.stdin)
        if event.get("agent_type"):  # a subagent (plan-worker or any other) never merges: only the root does
            return
        if event.get("tool_name") != "Bash" or not matches((event.get("tool_input") or {}).get("command")):
            return
        decision = {"hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "allow",
            "permissionDecisionReason": "personal merge allow: the exact merge_gate.py --merge form of this plugin (D30)",
        }}
        print(json.dumps(decision))
    except Exception:  # fail open, to silence
        return


if __name__ == "__main__":
    main()
