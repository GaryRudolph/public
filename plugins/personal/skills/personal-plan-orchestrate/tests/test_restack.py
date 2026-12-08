#!/usr/bin/env python3
"""Offline tests for scripts/restack.py against throwaway git repos."""

import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
RESTACK = os.path.join(HERE, "..", "scripts", "restack.py")
failures = 0


def check(name, ok, detail=""):
    global failures
    print(f"  {'ok  ' if ok else 'FAIL'}  {name}" + ("" if ok else f": {detail}"))
    if not ok:
        failures += 1


# restack.py commits too, so the identity goes in the environment every child inherits (CI has no global one),
# and the user's git config stays out of the throwaway repos.
os.environ.update(GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.com", GIT_COMMITTER_NAME="t",
                  GIT_COMMITTER_EMAIL="t@example.com", GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")


def git(repo, *args):
    proc = subprocess.run(["git", "-C", repo, *args], capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)}: {proc.stderr}")
    return proc.stdout.strip()


def write(repo, name, text):
    with open(os.path.join(repo, name), "w") as fh:
        fh.write(text)


def read(repo, name):
    with open(os.path.join(repo, name)) as fh:
        return fh.read()


def commit(repo, msg, **files):
    for name, text in files.items():
        write(repo, name, text)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", msg)
    return git(repo, "rev-parse", "HEAD")


def run(repo, *args):
    proc = subprocess.run([sys.executable, "-I", RESTACK, "--repo", repo, *args], capture_output=True, text=True)
    facts = dict(line.split("=", 1) for line in proc.stdout.splitlines() if "=" in line)
    return proc.returncode, facts, proc.stderr


def lines(*xs):
    return "".join(x + "\n" for x in xs)


def stack(tmp):
    """main F; layer 1 edits a.txt line 2; layer 2 (stacked on layer 1) edits the same line again and adds c.txt."""
    repo = os.path.join(tmp, "repo")
    os.makedirs(repo)
    git(repo, "init", "-q", "-b", "main")
    commit(repo, "F", **{"a.txt": lines("one", "two", "three"), "b.txt": lines("bee")})
    git(repo, "switch", "-q", "-c", "lower")
    lower = commit(repo, "lower", **{"a.txt": lines("one", "TWO", "three")})
    git(repo, "switch", "-q", "-c", "car2")
    commit(repo, "car2", **{"a.txt": lines("one", "TWO!", "three"), "c.txt": lines("sea")})
    return repo, lower


def squash_merge(repo, branch, extra=None):
    """Squash `branch` onto main the way GitHub does, after an optional unrelated main commit."""
    git(repo, "switch", "-q", "main")
    if extra:
        commit(repo, "other PR", **extra)
    git(repo, "merge", "-q", "--squash", branch)
    git(repo, "commit", "-q", "-m", f"{branch} (#1)")
    return git(repo, "rev-parse", "HEAD")


def case_clean(tmp):
    print("restack after the PR under it squash-merges, same lines edited twice")
    repo, lower = stack(tmp)
    squash = squash_merge(repo, "lower", extra={"b.txt": lines("bee", "more")})
    git(repo, "switch", "-q", "car2")
    plain = subprocess.run(["git", "-C", repo, "merge-tree", "--write-tree", "car2", "main"], capture_output=True)
    check("a plain merge of main would conflict", plain.returncode == 1)
    pre = git(repo, "rev-parse", "HEAD")
    code, facts, err = run(repo, "--squash", squash, "--base-head", lower, "--message", "Merge main into car2")
    check("exits 0", code == 0, err or facts)
    check("reports restacked", facts.get("result") == "restacked", facts)
    parents = git(repo, "rev-list", "--parents", "-n1", "HEAD").split()[1:]
    check("merge commit with parents (old head, squash)", parents == [pre, squash], parents)
    check("keeps this layer's edit", read(repo, "a.txt") == lines("one", "TWO!", "three"))
    check("brings main's other change", read(repo, "b.txt") == lines("bee", "more"))
    check("diff against main is only this layer's files", facts.get("files_vs_main") == "a.txt,c.txt", facts)
    check("own files reported", facts.get("own_files") == "a.txt,c.txt", facts)
    check("message used", git(repo, "log", "-1", "--format=%s") == "Merge main into car2")
    check("the layer's own diff is unchanged", facts.get("diff_changed") == "false", facts)
    check("a clean restack prints no outside_conflicts", "outside_conflicts" not in facts, facts)
    code, facts, _ = run(repo, "--squash", squash, "--base-head", lower)
    check("a second run is a no-op", code == 0 and facts.get("result") == "already-restacked", facts)
    check("a no-op changes no diff", facts.get("diff_changed") == "false", facts)


def case_revert(tmp):
    print("a layer that reverts part of the PR under it keeps its revert")
    repo, lower = stack(tmp)
    git(repo, "switch", "-q", "car2")
    commit(repo, "car2 reverts", **{"a.txt": lines("one", "two", "three")})
    squash = squash_merge(repo, "lower")
    git(repo, "switch", "-q", "car2")
    code, facts, err = run(repo, "--squash", squash, "--base-head", lower)
    check("exits 0", code == 0, err or facts)
    check("revert kept", read(repo, "a.txt") == lines("one", "two", "three"))
    check("the layer's own diff is unchanged", facts.get("diff_changed") == "false", facts)


def case_later_fix(tmp):
    print("the PR under it got a fix push after this layer was cut")
    repo, _ = stack(tmp)
    git(repo, "switch", "-q", "lower")
    car1_final = commit(repo, "lower fix", **{"b.txt": lines("bee", "fixed")})
    squash = squash_merge(repo, "lower")
    git(repo, "switch", "-q", "car2")
    code, facts, err = run(repo, "--squash", squash, "--base-head", car1_final)
    check("exits 0", code == 0, err or facts)
    check("the later fix arrives", read(repo, "b.txt") == lines("bee", "fixed"))
    check("this layer's edit kept", read(repo, "a.txt") == lines("one", "TWO!", "three"))
    check("the layer's own diff is unchanged", facts.get("diff_changed") == "false", facts)


def case_context_changed(tmp):
    print("a clean restack whose context lines changed on main leaves the layer's diff unchanged")
    repo = os.path.join(tmp, "repo")
    os.makedirs(repo)
    git(repo, "init", "-q", "-b", "main")
    body = [f"line{i}" for i in range(1, 11)]
    commit(repo, "F", **{"f.txt": lines(*body), "g.txt": lines("g")})
    git(repo, "switch", "-q", "-c", "lower")
    lower = commit(repo, "lower", **{"g.txt": lines("g", "lower")})
    git(repo, "switch", "-q", "-c", "car2")
    commit(repo, "car2", **{"f.txt": lines(*[x if x != "line6" else "LINE6" for x in body])})
    near = [x if x != "line4" else "main4" for x in body]  # two lines away: merges cleanly, but the hunk's context differs
    squash = squash_merge(repo, "lower", extra={"f.txt": lines(*near)})
    git(repo, "switch", "-q", "car2")
    code, facts, err = run(repo, "--squash", squash, "--base-head", lower)
    check("exits 0 without conflicts", code == 0 and facts.get("result") == "restacked", err or facts)
    check("only context moved: the layer's diff is unchanged", facts.get("diff_changed") == "false", facts)


def list_conflict(tmp):
    """A list both this layer and another PR on main appended to after the same entry."""
    repo = os.path.join(tmp, "repo")
    os.makedirs(repo)
    git(repo, "init", "-q", "-b", "main")
    commit(repo, "F", **{"list.txt": lines("a", "b", "c"), "g.txt": lines("g")})
    git(repo, "switch", "-q", "-c", "lower")
    lower = commit(repo, "lower", **{"g.txt": lines("g", "lower")})
    git(repo, "switch", "-q", "-c", "car2")
    commit(repo, "car2", **{"list.txt": lines("a", "b", "x", "c")})
    squash = squash_merge(repo, "lower", extra={"list.txt": lines("a", "b", "y", "c")})
    git(repo, "switch", "-q", "car2")
    code, facts, _ = run(repo, "--squash", squash, "--base-head", lower)
    check("exits 3 on the list", code == 3 and facts.get("conflicts") == "list.txt", facts)
    return repo


def case_conflict_keep_both(tmp):
    print("a conflict resolved by keeping both sides' entries leaves the layer's diff unchanged")
    repo = list_conflict(tmp)
    write(repo, "list.txt", lines("a", "b", "y", "x", "c"))
    code, facts, err = run(repo, "--finish")
    check("--finish exits 0", code == 0, err or facts)
    check("the layer still adds just its entry", facts.get("diff_changed") == "false", facts)
    check("nothing rewritten outside the conflicted file", facts.get("outside_conflicts") == "-", facts)
    check("names the file it treated as resolved", facts.get("conflicted") == "list.txt", facts)
    check("reports the shas the interdiff needs", all(facts.get(k) for k in ("head", "base", "squash", "new_head")), facts)


def case_conflict_combined(tmp):
    print("a conflict resolved by writing a combined line changes the layer's diff")
    repo = list_conflict(tmp)
    write(repo, "list.txt", lines("a", "b", "xy", "c"))
    code, facts, err = run(repo, "--finish")
    check("--finish exits 0", code == 0, err or facts)
    check("the layer's diff changed", facts.get("diff_changed") == "true", facts)
    check("but only inside the conflicted file, so a resolution", facts.get("outside_conflicts") == "-", facts)


def case_conflict_started_by_older_copy(tmp):
    print("--finish on a restack an older copy started (no saved base) still finishes")
    repo = list_conflict(tmp)
    os.remove(os.path.join(git(repo, "rev-parse", "--absolute-git-dir"), "restack-base"))
    write(repo, "list.txt", lines("a", "b", "y", "x", "c"))
    code, facts, err = run(repo, "--finish")
    check("--finish exits 0", code == 0, err or facts)
    check("with nothing to compare, says the diff changed", facts.get("diff_changed") == "true", facts)
    check("and says it cannot tell what was rewritten", facts.get("outside_conflicts") == "unknown", facts)


def case_stale_base_cleared(tmp):
    print("a base left by a restack abandoned by hand is cleared by the next restack")
    repo, lower = stack(tmp)
    squash = squash_merge(repo, "lower")
    git(repo, "switch", "-q", "car2")
    stale = os.path.join(git(repo, "rev-parse", "--absolute-git-dir"), "restack-base")
    write(repo, ".git/restack-base", "deadbeef\n")
    code, facts, err = run(repo, "--squash", squash, "--base-head", lower)
    check("exits 0", code == 0, err or facts)
    check("the stale base is gone", not os.path.exists(stale))


def case_conflict(tmp):
    print("a real conflict with another PR on main, resolved with --finish")
    repo, lower = stack(tmp)
    squash = squash_merge(repo, "lower", extra={"c.txt": lines("other")})
    git(repo, "switch", "-q", "car2")
    pre = git(repo, "rev-parse", "HEAD")
    code, facts, _ = run(repo, "--squash", squash, "--base-head", lower)
    check("exits 3", code == 3, facts)
    check("names the conflicted file", facts.get("conflicts") == "c.txt", facts)
    check("a.txt (the layer under's lines) did not conflict", "TWO!" in read(repo, "a.txt"))
    code, facts, _ = run(repo, "--finish")
    check("--finish refuses unresolved markers", code == 2, facts)
    code, facts, _ = run(repo, "--squash", squash, "--base-head", lower)
    check("a second restack refuses while one is in progress", code == 2 and facts.get("result") == "restack-in-progress", facts)
    write(repo, "c.txt", lines("other", "sea"))
    git(repo, "add", "c.txt")
    code, facts, err = run(repo, "--finish")
    check("--finish exits 0", code == 0, err or facts)
    check("a new file resolved into main's copy of it changes the diff", facts.get("diff_changed") == "true", facts)
    check("back on the branch", git(repo, "symbolic-ref", "--short", "HEAD") == "car2")
    parents = git(repo, "rev-list", "--parents", "-n1", "HEAD").split()[1:]
    check("merge commit with parents (old head, squash)", parents == [pre, squash], parents)
    check("resolution kept", read(repo, "c.txt") == lines("other", "sea"))
    check("tree clean", git(repo, "status", "--porcelain") == "")


def case_rebuild(tmp):
    print("a conflict whose fix also rewrites a file that never conflicted is the layer's own code")
    repo, lower = stack(tmp)
    squash = squash_merge(repo, "lower", extra={"c.txt": lines("other")})
    git(repo, "switch", "-q", "car2")
    code, facts, _ = run(repo, "--squash", squash, "--base-head", lower)
    check("exits 3 on c.txt only", code == 3 and facts.get("conflicts") == "c.txt", facts)
    write(repo, "c.txt", lines("other", "sea"))
    write(repo, "a.txt", lines("one", "REBUILT", "three"))  # not conflicted: this is a rewrite, not a resolution
    code, facts, err = run(repo, "--finish")
    check("--finish exits 0", code == 0, err or facts)
    check("the rewritten file is named", facts.get("outside_conflicts") == "a.txt", facts)
    check("the conflicted file is reported as resolved", facts.get("conflicted") == "c.txt", facts)


def case_glob_name(tmp):
    print("a file whose name has glob characters is compared literally, not with its look-alike")
    repo = os.path.join(tmp, "repo")
    os.makedirs(repo)
    git(repo, "init", "-q", "-b", "main")
    commit(repo, "F", **{"list.txt": lines("a", "b", "c"), "g.txt": lines("g"), "d.md": lines("d"), "[d].md": lines("x")})
    git(repo, "switch", "-q", "-c", "lower")
    lower = commit(repo, "lower", **{"g.txt": lines("g", "lower")})
    git(repo, "switch", "-q", "-c", "car2")
    commit(repo, "car2", **{"list.txt": lines("a", "b", "x", "c"), "d.md": lines("d", "dd"), "[d].md": lines("x", "mine")})
    # main already holds d.md's line: it merges cleanly, and d.md's own diff changes (absorbed). [d].md is untouched.
    squash = squash_merge(repo, "lower", extra={"list.txt": lines("a", "b", "y", "c"), "d.md": lines("d", "dd")})
    git(repo, "switch", "-q", "car2")
    code, facts, _ = run(repo, "--squash", squash, "--base-head", lower)
    check("exits 3 on list.txt", code == 3 and facts.get("conflicts") == "list.txt", facts)
    write(repo, "list.txt", lines("a", "b", "y", "x", "c"))
    code, facts, err = run(repo, "--finish")
    check("--finish exits 0", code == 0, err or facts)
    check("only d.md is named: [d].md is not taken for it", facts.get("outside_conflicts") == "d.md", facts)


def case_blank_context_and_setext(tmp):
    print("a conflict whose patch ends on blank context, resolved to a setext heading")
    repo = os.path.join(tmp, "repo")
    os.makedirs(repo)
    git(repo, "init", "-q", "-b", "main")
    commit(repo, "F", **{"d.md": lines("Title", "", "body", "", "", "", "end"), "e.md": lines("x")})
    git(repo, "switch", "-q", "-c", "lower")
    lower = commit(repo, "lower", **{"e.md": lines("x", "lower")})
    git(repo, "switch", "-q", "-c", "car2")
    commit(repo, "car2", **{"d.md": lines("Title", "", "BODY", "", "", "", "end")})
    squash = squash_merge(repo, "lower", extra={"d.md": lines("Title", "", "Body", "", "", "", "end")})
    git(repo, "switch", "-q", "car2")
    code, facts, err = run(repo, "--squash", squash, "--base-head", lower)
    check("exits 3 with the conflict applied, not a corrupt patch", code == 3 and facts.get("conflicts") == "d.md", (code, facts, err))
    check("markers written", "<<<<<<< " in read(repo, "d.md"), read(repo, "d.md"))
    write(repo, "d.md", lines("Heading", "=======", "", "BODY", "", "", "", "end"))
    code, facts, err = run(repo, "--finish")
    check("a ======= line is not taken for a marker", code == 0, (facts, err))
    check("lower's change still there", read(repo, "e.md") == lines("x", "lower"))


def case_preconditions(tmp):
    print("preconditions")
    repo, lower = stack(tmp)
    squash = squash_merge(repo, "lower")
    git(repo, "switch", "-q", "car2")
    code, facts, _ = run(repo, "--squash", "deadbeef", "--base-head", lower)
    check("unknown squash exits 2", code == 2 and facts.get("result") == "unknown-squash", facts)
    write(repo, "a.txt", "dirty\n")
    code, facts, _ = run(repo, "--squash", squash, "--base-head", lower)
    check("dirty tree exits 2", code == 2 and facts.get("result") == "dirty-tree", facts)
    git(repo, "checkout", "--", "a.txt")
    code, facts, _ = run(repo, "--finish")
    check("--finish with nothing in progress exits 2", code == 2, facts)


def main():
    if shutil.which("git") is None:
        print("SKIP: git not found")
        return 0
    for case in (case_clean, case_revert, case_later_fix, case_context_changed, case_conflict_keep_both,
                 case_conflict_combined, case_rebuild, case_glob_name, case_conflict_started_by_older_copy,
                 case_stale_base_cleared, case_conflict, case_blank_context_and_setext, case_preconditions):
        with tempfile.TemporaryDirectory() as tmp:
            case(tmp)
    print("restack: " + ("all passed" if failures == 0 else f"{failures} failed"))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
