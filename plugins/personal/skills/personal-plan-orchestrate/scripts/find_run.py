#!/usr/bin/env python3
"""Find a plan's run branch on the remote (start.md in this skill).

    find_run.py <topic> [--handle <word>] [--remote origin]

Run it inside the repo. It fetches every branch under the prefixes a run can
use (a harness's own, `claude/`, `codex/` or `cursor/`, and `run/`) and
prints one JSON object:

    runs    the branches that hold this plan's run: the branch's
            `specs/<topic>.md` has a `Run branch:` line naming that branch.
            Each with its Status state, its Root id (null before a root
            is written) and its Handle.
    handle  with `--handle`, the word and the branches that take it:
            `<prefix>/<word>` and everything under it.

A branch cut from a run branch carries the same spec, but its `Run branch:`
line names the other branch, so it is not listed. Facts only: which run is
live, and whether a branch that takes the handle is this run's own, is the
caller's to judge. Exit 0 with the facts, 2 when git can't list or fetch.
"""

import argparse
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import plan_state  # noqa: E402  (the sibling parser; -I keeps the script's folder off the path)

PREFIXES = ("claude", "codex", "cursor", "run")


def git(*args):
    return subprocess.run(["git", *args], capture_output=True, text=True, errors="replace")


def must(*args):
    done = git(*args)
    if done.returncode:
        sys.stderr.write(f"find_run: git {args[0]} failed: {done.stderr.strip()}\n")
        sys.exit(2)
    return done.stdout


def remote_branches(remote):
    out = must("ls-remote", "--heads", remote, *(f"refs/heads/{p}/*" for p in PREFIXES))
    names = (line.split("\t", 1)[1].removeprefix("refs/heads/") for line in out.splitlines() if "\t" in line)
    # ls-remote matches a pattern against the end of a ref, so check the start here.
    return sorted(n for n in names if n.split("/", 1)[0] in PREFIXES)


def run_on(remote, branch, topic):
    """The header of the run `branch` holds for `topic`, or None."""
    shown = git("show", f"refs/remotes/{remote}/{branch}:specs/{topic}.md")
    if shown.returncode:
        return None
    pre, _ = plan_state.sections(plan_state.read_lines(shown.stdout))
    head = plan_state.header(pre, [])
    if head["run_branch"] != branch:
        return None
    root = head["root"]["id"] if head["root"] else None
    return {"branch": branch,
            "status": head["status"]["state"] if head["status"] else None,
            "root": None if root == "none" else root,  # `Root: none yet`
            "handle": head["handle"]}


def main(argv):
    ap = argparse.ArgumentParser(description="Find a plan's run branch on the remote.")
    ap.add_argument("topic")
    ap.add_argument("--handle")
    ap.add_argument("--remote", default="origin")
    args = ap.parse_args(argv)
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", args.topic):
        ap.error("topic is the spec's file name without .md")
    branches = remote_branches(args.remote)
    if branches:
        must("fetch", "--quiet", "--no-tags", "--prune", args.remote,
             *(f"+refs/heads/{p}/*:refs/remotes/{args.remote}/{p}/*" for p in PREFIXES))
    out = {"topic": args.topic,
           "runs": [r for r in (run_on(args.remote, b, args.topic) for b in branches) if r]}
    if args.handle:
        taken = [b for b in branches if b.split("/")[1] == args.handle]
        out["handle"] = {"word": args.handle, "branches": taken}
    print(json.dumps(out, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
