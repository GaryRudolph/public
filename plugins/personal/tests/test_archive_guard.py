#!/usr/bin/env python3
"""Tests for scripts/archive_guard.py, run as the hook runs it: JSON on stdin, exit 2 and a reason on stderr to deny."""

import json
import os
import subprocess
import sys
import tempfile

GUARD = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts", "archive_guard.py")
TOOL = "mcp__claude-code-remote__archive_session"
ME = "01SELFxxxxxxxxxxxxxxxxxx"
CHILD = "01CHILDxxxxxxxxxxxxxxxxx"
failures = 0


def git(cwd, *args):
    subprocess.run(["git", "-C", cwd, *args], check=True, capture_output=True,
                   env={**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.com",
                        "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.com",
                        "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"})


def repo(root):
    """A clone whose HEAD is pushed, and its origin."""
    origin = os.path.join(root, "origin.git")
    work = os.path.join(root, "work")
    subprocess.run(["git", "init", "-q", "--bare", origin], check=True)
    subprocess.run(["git", "clone", "-q", origin, work], check=True, capture_output=True)
    with open(os.path.join(work, "a.txt"), "w") as f:
        f.write("a\n")
    git(work, "add", "a.txt")
    git(work, "commit", "-q", "-m", "a")
    git(work, "push", "-q", "origin", "HEAD")
    return work


def run(event, state, env_extra=None, raw=None):
    env = {k: v for k, v in os.environ.items() if k not in ("PERSONAL_ARCHIVE_GUARD", "CLAUDE_CODE_REMOTE_SESSION_ID")}
    env.update({"PERSONAL_ARCHIVE_GUARD_DIR": state, "CLAUDE_CODE_REMOTE_SESSION_ID": f"cse_{ME}",
                "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"})
    env.update(env_extra or {})
    r = subprocess.run([sys.executable, "-I", GUARD], input=raw if raw is not None else json.dumps(event),
                       capture_output=True, text=True, env=env)
    if r.returncode == 0:
        return None
    return r.stderr if r.returncode == 2 else f"exit {r.returncode}"


def archive(target, cwd, hook_session="hook-1", tool=TOOL):
    return {"tool_name": tool, "tool_input": {"session_id": target}, "cwd": cwd, "session_id": hook_session}


def check(name, got, want_deny, contains=()):
    global failures
    ok = (got is not None) == want_deny and not (isinstance(got, str) and got.startswith("exit "))
    ok = ok and all(c in (got or "") for c in contains)
    print(f"  {'ok  ' if ok else 'FAIL'}  {name}" + ("" if ok else f"\n        got: {got!r}"))
    failures += 0 if ok else 1


with tempfile.TemporaryDirectory() as root:
    work = repo(root)
    plain = os.path.join(root, "plain")
    os.mkdir(plain)

    state = os.path.join(root, "state1")
    check("self, first call: denied with the check", run(archive(f"session_{ME}", work), state), True,
          ("children: true", "list_triggers", "Owner asked", "any repo"))
    check("self, second call: allowed", run(archive(f"session_{ME}", work), state), False)
    check("self by cse_ id counts as self", run(archive(f"cse_{ME}", work, "hook-2"), state), True, ("this session",))

    state = os.path.join(root, "state2")
    check("child, first call: denied with the child check", run(archive(f"session_{CHILD}", work), state), True,
          (f"session_{CHILD}", "waiting.md", "milestone file", "on the remote", "open PR"))
    check("child check also reads for a session outside a run",
          run(archive("session_01NONRUN", work, "hook-7"), os.path.join(root, "state2b")), True,
          ("outside a run, its PR merged or its report read", "for a run's child, its work is in the milestone file"))
    check("child, second call: allowed", run(archive(f"session_{CHILD}", work), state), False)
    check("another target is checked on its own", run(archive("session_01OTHER", work), state), True)
    check("another hook session starts over", run(archive(f"session_{CHILD}", work, "hook-9"), state), True)

    state = os.path.join(root, "state3")
    with open(os.path.join(work, "b.txt"), "w") as f:
        f.write("b\n")
    check("self, untracked file: denied", run(archive(f"session_{ME}", work), state), True, ("uncommitted",))
    check("self, untracked file: still denied on retry", run(archive(f"session_{ME}", work), state), True,
          ("uncommitted",))
    check("child, dirty tree here: only the child check", run(archive(f"session_{CHILD}", work), state), True,
          ("milestone file",))
    git(work, "add", "b.txt")
    git(work, "commit", "-q", "-m", "b")
    check("self, unpushed commit: denied", run(archive(f"session_{ME}", work, "hook-4"), state), True,
          ("on no remote branch",))
    git(work, "push", "-q", "origin", "HEAD")
    check("self, clean and pushed: the check, then allowed", run(archive(f"session_{ME}", work, "hook-4"), state),
          True, ("Owner asked",))
    check("self, clean and pushed, retry: allowed", run(archive(f"session_{ME}", work, "hook-4"), state), False)

    state = os.path.join(root, "state4")
    check("not a git repo: the check only", run(archive(f"session_{ME}", plain), state), True, ("Owner asked",))
    local = os.path.join(root, "local")
    subprocess.run(["git", "init", "-q", local], check=True)
    with open(os.path.join(local, "a.txt"), "w") as f:
        f.write("a\n")
    git(local, "add", "a.txt")
    git(local, "commit", "-q", "-m", "a")
    check("no remote: commits aren't unpushed", run(archive(f"session_{ME}", local, "hook-6"), state), True,
          ("Owner asked",))
    check("other tool: allowed", run(archive(f"session_{ME}", work, tool="mcp__claude-code-remote__get_session"),
                                     state), False)
    check("no target: allowed", run({"tool_name": TOOL, "tool_input": {}}, state), False)
    check("off switch: allowed", run(archive(f"session_{CHILD}", work), state, {"PERSONAL_ARCHIVE_GUARD": "0"}),
          False)
    check("bad JSON: fails open", run(None, state, raw="{not json"), False)
    check("no remote id: every target gets the child check",
          run(archive(f"session_{ME}", work, "hook-5"), state, {"CLAUDE_CODE_REMOTE_SESSION_ID": ""}), True, ("milestone file",))

if failures:
    print(f"{failures} archive_guard test(s) failed", file=sys.stderr)
    sys.exit(1)
print("all archive_guard tests passed")
