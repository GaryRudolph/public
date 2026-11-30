#!/usr/bin/env python3
"""Claude Code PreToolUse hook: a PR is created with a review guide in its body.

Denies creating a pull request whose body has no `## Review guide` heading
or no `Review tier:` line (standards/review.md "Description layout"), or
whose `Review tier:` line says `[study]` or `[check]` with no
`## Before and after` heading (standards/review.md "Before and after"). It
checks that they are present, nothing more: what they say is the
personal-review-guide skill's job and the author's.

It sees PR creation through:

- `gh pr create`: the body is in the command (`--body`, a heredoc) or in
  the `--body-file`/`-F` file; `--fill` and friends supply none. `--web`
  hands the body to a browser and passes.
- `gh api` to `repos/<owner>/<repo>/pulls` with a write: `-X POST`, or a
  `-f`/`-F`/`--field`/`--raw-field`/`--input` without `-X GET`. The body is
  in the command or in a `-F body=@<file>` or `--input <file>` file.
- A GitHub MCP server's `create_pull_request` tool: the `body` argument.

Editing an existing PR's description isn't checked.

Finding those commands is `plugins/personal/scripts/pr_create.py`'s job, shared with personal-ship-pr's
hook: a command start counts only outside quotes, so a command that merely mentions `gh pr create` in a
grep pattern, a commit message or a PR body isn't one, and a real one is judged on its own body.

`PERSONAL_REVIEW_GUIDE=0` in the harness environment turns it off, for a
repo or machine that doesn't use review guides. Every other call gets no
output at once, and so does any error of this hook's own: it sees every
Bash call of every session, so it fails open (the hooks file has no exit-2
fallback for it).
"""

import importlib.util
import json
import os
import re
import sys
from pathlib import Path

PR_CREATE_PY = Path(__file__).resolve().parents[3] / "scripts" / "pr_create.py"
GUIDE = re.compile(r"##\s+Review guide", re.I)
TIER = re.compile(r"Review tier:", re.I)
# Where a line of the body starts: a JSON body's lines start after a literal \n.
LINE_START = r"(?:^|\n|\\n)[ \t]*"
# The tier is the first tag on the first line that starts with `Review tier:`. A later tag on that
# line is a risk tag or part of the reason, and a `Review tier: [check]` quoted inside a sentence,
# before or after the guide's own line, is an example, not the tier.
TAGGED_TIER = re.compile(LINE_START + r"Review tier:[ \t]*\[(study|check|skim|skip)\]", re.I)
# A heading, not a mention.
BEFORE_AFTER = re.compile(LINE_START + r"##+[ \t]+Before and after", re.I)


def load_pr_create():
    """The plugin's pr_create.py (plugins/personal/scripts). Raises when this copy of the skill has no plugin root above it."""
    spec = importlib.util.spec_from_file_location("pr_create", PR_CREATE_PY)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def read(path, cwd):
    if not path or path == "-":
        return ""
    full = os.path.join(cwd, os.path.expanduser(path))
    with open(full, encoding="utf-8", errors="replace") as f:
        return f.read()


def gh_pr_create_body(pc, argv, command, cwd):
    """Text that would be the body, or None when the body isn't the agent's (--web)."""
    if "--web" in argv or "-w" in argv:
        return None
    text = command
    for path in pc.option_values(argv, ["--body-file", "-F"]):
        text += "\n" + read(path, cwd)
    return text


def gh_api_body(pc, argv, command, cwd):
    """Text that would be the body when this gh api call creates a PR, else None."""
    if not pc.gh_api_creates_pr(argv):
        return None
    text = command
    for value in pc.option_values(argv, ["-F", "--field"]):
        if value.startswith("body=@"):
            text += "\n" + read(value[len("body=@"):], cwd)
    for path in pc.option_values(argv, ["--input"]):
        text += "\n" + read(path, cwd)
    return text


def decide(event):
    """The deny reason, or None."""
    if os.environ.get("PERSONAL_REVIEW_GUIDE", "").strip().lower() in ("0", "false", "no", "off"):
        return None
    tool = event.get("tool_name", "")
    tool_input = event.get("tool_input") or {}
    cwd = event.get("cwd") or os.getcwd()
    bodies = []
    pc = load_pr_create()
    if pc.MCP_CREATE.match(tool):
        bodies.append(str(tool_input.get("body") or ""))
    elif tool == "Bash":
        command = tool_input.get("command") or ""
        for kind, argv in pc.gh_calls(command):
            body = (gh_pr_create_body if kind == "pr" else gh_api_body)(pc, argv, command, cwd)
            if body is not None:
                bodies.append(body)
    for body in bodies:
        missing = [what for what, rx in (("a `## Review guide` heading", GUIDE), ("a `Review tier:` line", TIER))
                   if not rx.search(body)]
        tier = TAGGED_TIER.search(body)
        if tier and tier.group(1).lower() in ("study", "check") and not BEFORE_AFTER.search(body):
            missing.append("a `## Before and after` section, which a `[study]` or `[check]` PR needs "
                           "(a table, a diagram pair, or `None: <reason>`)")
        if missing:
            return " and ".join(missing)
    return None


def main():
    try:
        missing = decide(json.load(sys.stdin))
    except Exception:  # fail open: this hook sees every Bash call
        return
    if missing:
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PreToolUse", "permissionDecision": "deny",
            "permissionDecisionReason": f"personal-review-guide: this PR's body has no {missing}. Write the review "
            "guide with the personal-review-guide skill (pr mode) and use its draft as the body, per "
            "standards/review.md \"Description layout\" and \"Before and after\". A repo or machine that doesn't use review guides sets "
            "PERSONAL_REVIEW_GUIDE=0 in the harness environment; ask the Owner rather than setting it yourself."}}))


if __name__ == "__main__":
    main()
