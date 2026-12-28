#!/usr/bin/env python3
"""Offline tests for scripts/find_run.py against a throwaway remote and clone."""

import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
FIND = os.path.join(HERE, "..", "scripts", "find_run.py")
failures = 0

os.environ.update(GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.com", GIT_COMMITTER_NAME="t",
                  GIT_COMMITTER_EMAIL="t@example.com", GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")


def check(name, ok, detail=""):
    global failures
    print(f"  {'ok  ' if ok else 'FAIL'}  {name}" + ("" if ok else f": {detail}"))
    if not ok:
        failures += 1


def git(repo, *args):
    proc = subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)}: {proc.stderr}")
    return proc.stdout.strip()


def spec(run_branch, status="approved", root="none yet", handle="plover"):
    return (f"# P\n\nStatus: {status}, now. Owner: not needed.\nRun branch: `{run_branch}`\n"
            f"Root: {root}\nHandle: {handle}\nBudget: none set.\n")


def push(work, branch, topic="search", text=None):
    """A branch on the remote, cut from main, with `text` as the topic's spec when given."""
    git(work, "switch", "-q", "-C", "scratch", "main")
    if text is not None:
        os.makedirs(os.path.join(work, "specs"), exist_ok=True)
        with open(os.path.join(work, "specs", f"{topic}.md"), "w") as fh:
            fh.write(text)
        git(work, "add", "-A")
        git(work, "commit", "-q", "--allow-empty", "-m", branch)
    git(work, "push", "-q", "-f", "origin", f"HEAD:refs/heads/{branch}")


def find(clone, *args):
    proc = subprocess.run([sys.executable, "-I", FIND, *args], cwd=clone, capture_output=True, text=True)
    return proc.returncode, json.loads(proc.stdout) if proc.stdout else None, proc.stderr


def branches(out):
    return [r["branch"] for r in out["runs"]]


with tempfile.TemporaryDirectory() as tmp:
    remote, work, clone = (os.path.join(tmp, n) for n in ("remote.git", "work", "clone"))
    git(tmp, "init", "-q", "--bare", "-b", "main", remote)
    git(tmp, "clone", "-q", remote, work)
    os.makedirs(os.path.join(work, "specs"))
    with open(os.path.join(work, "specs", "search.md"), "w") as fh:
        fh.write(spec("claude/plover/plan"))
    git(work, "add", "-A")
    git(work, "commit", "-q", "-m", "the approved plan")
    git(work, "push", "-q", "origin", "HEAD:refs/heads/main")
    git(work, "switch", "-q", "-C", "main")
    # The shape a cloud container has: one branch, one commit.
    git(tmp, "clone", "-q", "--single-branch", "--depth", "1", "file://" + remote, clone)

    code, out, err = find(clone, "search")
    check("no run branch yet: no runs", code == 0 and out["runs"] == [], (code, out, err))

    push(work, "claude/plover/plan")
    code, out, err = find(clone, "search")
    check("a branch just cut from main is the run, since the header already names it",
          code == 0 and branches(out) == ["claude/plover/plan"], (code, out, err))
    check("`Root: none yet` is no root", out["runs"] and out["runs"][0]["root"] is None, out)

    push(work, "claude/plover/plan", text=spec("claude/plover/plan", "running", "session_01A https://x/1"))
    push(work, "claude/plover/pr1", text=spec("claude/plover/plan", "running", "session_01A https://x/1"))
    code, out, err = find(clone, "search")
    check("a single-branch shallow clone reads the run's state",
          out["runs"] == [{"branch": "claude/plover/plan", "status": "running", "root": "session_01A",
                           "handle": "plover"}], (out, err))
    check("a PR branch carrying the spec is not a run", branches(out) == ["claude/plover/plan"], out)

    push(work, "run/solo", topic="solo", text=spec("run/solo", handle="wren"))
    code, out, err = find(clone, "solo")
    check("an older run/<topic> branch is found", branches(out) == ["run/solo"], (out, err))

    push(work, "claude/plover-2/plan")
    push(work, "codex/heron")
    push(work, "feature/heron")
    code, out, err = find(clone, "search", "--handle", "plover")
    check("a handle is taken by everything under <prefix>/<word>, not by a longer word",
          out["handle"] == {"word": "plover", "branches": ["claude/plover/plan", "claude/plover/pr1"]}, out)
    code, out, err = find(clone, "search", "--handle", "heron")
    check("a bare <prefix>/<word> takes it, and a branch outside the prefixes does not",
          out["handle"]["branches"] == ["codex/heron"], out)

    push(work, "claude/wren")
    find(clone, "search")
    git(work, "push", "-q", "origin", ":refs/heads/claude/wren")
    push(work, "claude/wren/plan", topic="nest", text=spec("claude/wren/plan", handle="wren"))
    code, out, err = find(clone, "nest")
    check("a deleted <prefix>/<word> does not block fetching <prefix>/<word>/plan",
          code == 0 and branches(out) == ["claude/wren/plan"], (code, out, err))

    code, out, err = find(clone, "search", "--remote", "nowhere")
    check("a remote git can't list exits 2", code == 2 and out is None, (code, out, err))

    code, out, err = find(clone, "../x")
    check("a topic that is a path is refused", code == 2 and out is None, (code, out, err))

print(f"test_find_run: {'all passed' if not failures else f'{failures} failed'}")
sys.exit(1 if failures else 0)
