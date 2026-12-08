#!/usr/bin/env python3
"""Claude Code PostToolUse hook: a PR that just opened starts the personal-ship-it loop.

After a call that creates a pull request, it adds context telling the agent
to run personal-ship-it from step 2 in the same turn, so a draft PR isn't
where the session stops. It sees PR creation through a GitHub MCP server's
`create_pull_request` tool, `gh pr create` (not `--web`, which only opens a
browser, `--dry-run` or `--help`) and `gh api` POSTs to
`repos/<owner>/<repo>/pulls` (not `--help`), reading backslash-continued
lines as one command. A command only counts outside quotes, so a grep for the
string, a commit message or a PR body that mentions it doesn't (the detection is
`plugins/personal/scripts/pr_create.py`, shared with the PR body guard). When
the tool's response shows it failed (an error flag, or Bash output with no PR
URL and an error on stderr), it stays quiet; output with no URL and no error
(`--jq`, `--silent`, a redirect) still counts. It doesn't model shell control
flow (`a || gh pr create`), so its message asks the agent to confirm a new PR
exists before starting.

`PERSONAL_SHIP_PR=0` in the harness environment turns it off. Every other
call gets no output, and so does any error of this hook's own: it sees
every Bash call, so it fails open.
"""

import importlib.util
import json
import os
import re
import sys
from pathlib import Path

PR_CREATE_PY = Path(__file__).resolve().parents[3] / "scripts" / "pr_create.py"
PR_URL = re.compile(r"/pulls?/\d+")
GH_ERROR = re.compile(r"(?i)\b(error|failed|could not|not found|HTTP [45]\d\d)\b")
HELP = {"--help", "-h"}

CONTEXT = (
    "personal-ship-it: this call may have opened a pull request. First confirm it did: a new PR exists from this "
    "call (a conditional, a failed or a help-only command may not have opened one, and an existing PR doesn't "
    "count). If it did, and unless the Owner said \"draft only\" or \"hold\" for it, load the personal-ship-it skill (if it isn't already running) and carry its loop on from step 2 now, in this "
    "turn: /code-review at the level the tier sets, or say \"Skipping /code-review: <reason>\"; fix CI; mark the "
    "PR ready; work the rounds on any review the repo requested (never request one yourself). The loop has standing approval, so don't stop between its steps to ask; "
    "wait on CI and reviews as the skill's \"Waiting\" section says. Never merge."
)


def load_pr_create():
    """The plugin's pr_create.py (plugins/personal/scripts). Raises when this copy of the skill has no plugin root above it."""
    spec = importlib.util.spec_from_file_location("pr_create", PR_CREATE_PY)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def creates_pr(event):
    pc = load_pr_create()
    tool = event.get("tool_name", "")
    if pc.MCP_CREATE.match(tool):
        return True
    if tool != "Bash":
        return False
    for kind, argv in pc.gh_calls((event.get("tool_input") or {}).get("command") or ""):
        if kind == "pr":
            if not ({"--web", "-w", "--dry-run"} | HELP) & set(argv):
                return True
        elif not HELP & set(argv) and pc.gh_api_creates_pr(argv):
            return True
    return False


def failed(response):
    """True when the tool's response shows the call didn't open a PR."""
    if not isinstance(response, dict):
        return False
    if response.get("is_error") or response.get("isError") or response.get("interrupted"):
        return True
    # Output alone can't prove success: --jq, --silent and redirects all hide the URL. So only output with no PR URL
    # whose stderr reads like an error counts as a failure.
    if "stdout" in response and not PR_URL.search(str(response.get("stdout") or "")):
        return bool(GH_ERROR.search(str(response.get("stderr") or "")))
    return False


def main():
    try:
        if os.environ.get("PERSONAL_SHIP_PR", "").strip().lower() in ("0", "false", "no", "off"):
            return
        event = json.load(sys.stdin)
        if creates_pr(event) and not failed(event.get("tool_response")):
            print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": CONTEXT}}))
    except Exception:  # fail open: this hook sees every Bash call
        return


if __name__ == "__main__":
    main()
