#!/usr/bin/env python3
"""Claude Code PreToolUse hook: put the archive check in front of `archive_session`.

Archiving a session that still has an open PR or a live child orphans them, and archiving one whose last
report isn't in the milestone file buries that report in an archived conversation. Inside a run the root archives
the children it started once their work is in the file (personal-plan-orchestrate waiting.md "Archiving"), and the
Owner archives the root and the planning session. Outside a run a session may still start children (core.md "Queue
sessions"); the child check reads for either: a run's child has its work in the milestone file, any other child has
its PR merged or its report read. The rules are in that section; this hook puts them in front of the
agent at the moment it archives, when a long context has drifted furthest from them.

- The first `archive_session` call for a target in this session is denied, with the check as the reason.
  The agent runs the check on live state, and calls again only when it passes. The second call for the
  same target goes through: whether the check passed is the agent's judgment, not this script's.
- Archiving this session itself is also denied, on every call, while the working directory's git tree has
  uncommitted or untracked files, or commits that no remote-tracking branch holds (where the repo has a remote). Those are facts a
  script can read. Other repos the session touched aren't checked.

Without `CLAUDE_CODE_REMOTE_SESSION_ID` the session isn't a remote one and has no self to protect, so every
target is treated as a child. This session is the one `CLAUDE_CODE_REMOTE_SESSION_ID` names (`cse_<id>`, which `archive_session` takes as
`session_<id>`: the ids compare without their prefix). Which targets have been seen is kept under the
system temp directory, by the hook's own `session_id`.

`PERSONAL_ARCHIVE_GUARD=0` in the harness environment turns it off. Every other call gets no output, and so
does any error of this hook's own: it fails open, since an archive can be undone (`unarchive_session`).
"""

import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

TOOL = "mcp__claude-code-remote__archive_session"
SAFE = re.compile(r"[^A-Za-z0-9_.-]")

SELF_CHECK = (
    "Archive this session only when the Owner asked, and when nothing of it lives only in this transcript, "
    "on live state, not memory: "
    "(1) no PR this session drives is still open; "
    "(2) no session this one started is still live (`list_sessions` with `children: true`, then `get_session` on "
    "each: archived or finished with its report applied counts as closed); "
    "(3) nothing is left for the Owner that only this session's report names: no command to run, setting to "
    "change, manual check or decision asked for; "
    "(4) no scheduled wake is left (`list_triggers`), no question is pending, and nothing is uncommitted "
    "or unpushed in any repo this session touched (this hook reads only the working directory). "
    "If any fails, don't archive: say what remains. If all pass, call archive_session again."
)

CHILD_CHECK = (
    "Archive a child only once its work is safe outside its transcript, checked on live state: for a run's child, "
    "its work is in the milestone file (personal-plan-orchestrate waiting.md \"Archiving\") and every decision, "
    "deviation and follow-up it reported is there; outside a run, its PR merged or its report read. Either way its "
    "commits are on the remote, at the commit it last reported; it has no open PR left to work (a driver ends at "
    "merge-ready, so its PR may stay open for the root) and holds no subscription, and it started no session. "
    "Archive only a session this one started, or one the Owner asked for. "
    "If any fails, leave it and apply its report first. Then, if all pass, call archive_session again."
)


def bare(session_id):
    """A session id without its `cse_` or `session_` prefix."""
    s = str(session_id or "").strip()
    for prefix in ("cse_", "session_"):
        if s.startswith(prefix):
            return s[len(prefix):]
    return s


def git(cwd, *args):
    r = subprocess.run(["git", "-C", cwd, *args], capture_output=True, text=True, timeout=3)
    return r.stdout if r.returncode == 0 else None


def unsaved_work(cwd):
    """What git says is unsaved in cwd, as a phrase, or None. Not a repo: None."""
    if git(cwd, "rev-parse", "--is-inside-work-tree") is None:
        return None
    found = []
    status = git(cwd, "status", "--porcelain")
    if status and status.strip():
        found.append(f"{len(status.strip().splitlines())} uncommitted or untracked path(s)")
    has_remote = bool((git(cwd, "remote") or "").strip())
    ahead = git(cwd, "rev-list", "--count", "HEAD", "--not", "--remotes") if has_remote else None
    if ahead and ahead.strip() not in ("", "0"):
        found.append(f"{ahead.strip()} commit(s) on no remote branch")
    return " and ".join(found) or None


def decide(event, state_dir):
    """The reason to deny, or None to allow."""
    if os.environ.get("PERSONAL_ARCHIVE_GUARD", "").strip().lower() in ("0", "false", "no", "off"):
        return None
    if event.get("tool_name") != TOOL:
        return None
    target = bare((event.get("tool_input") or {}).get("session_id"))
    if not target:
        return None
    me = bare(os.environ.get("CLAUDE_CODE_REMOTE_SESSION_ID"))
    is_self = bool(me) and target == me
    if is_self:
        unsaved = unsaved_work(event.get("cwd") or os.getcwd())
        if unsaved:
            return (f"personal archive guard: this session's working tree has {unsaved}. Commit and push "
                    "or remove what can go before archiving. If the Owner wants it "
                    "archived as it is, they can set PERSONAL_ARCHIVE_GUARD=0.")
    seen = Path(state_dir) / SAFE.sub("_", str(event.get("session_id") or "unknown")) / SAFE.sub("_", target)
    if seen.exists():
        return None
    seen.parent.mkdir(parents=True, exist_ok=True)
    seen.touch()
    if is_self:
        return f"personal archive guard: before archiving this session. {SELF_CHECK}"
    return f"personal archive guard: before archiving session_{target}. {CHILD_CHECK}"


def main():
    try:
        state_dir = os.environ.get("PERSONAL_ARCHIVE_GUARD_DIR") or os.path.join(
            tempfile.gettempdir(), "personal-archive-guard")
        reason = decide(json.load(sys.stdin), state_dir)
    except Exception:  # fail open
        return
    if reason:
        print(reason, file=sys.stderr)
        sys.exit(2)


if __name__ == "__main__":
    main()
