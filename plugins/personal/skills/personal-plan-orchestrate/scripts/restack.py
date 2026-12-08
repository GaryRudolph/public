#!/usr/bin/env python3
"""Move a stacked branch onto main after the PR under it squash-merged, as a merge commit.

    restack.py --squash S --base-head T [--branch B] [--message M] [--repo DIR]
    restack.py --finish [--repo DIR]

A stacked branch was cut from the branch under it, so it holds that PR's
own commits. When the PR under it squash-merges, main gets one new commit S
with the same changes, and a plain `git merge main` conflicts wherever this
layer edited lines the PR under it also touched. This writes the merge that a
rebase onto S would have produced, without rewriting history (the PR's review
threads and the commit a reviewer reviewed stay valid):

1. base = merge-base(HEAD, T), where T is the merged PR's last head commit
   (fetch `pull/<n>/head` if its branch is gone). The layer's own changes
   are base..HEAD.
2. The new tree is a three-way merge of S and HEAD over base: main as of S
   plus this layer's own changes. `git merge-tree --write-tree --merge-base`
   computes it without touching the checkout.
3. It commits that tree with parents HEAD and S and fast-forwards the branch
   to it. Nothing is pushed.

Where this layer's changes overlap with something else that reached main (not
the PR under it: its changes are already in base), the merge conflicts. Then
the checkout is left detached at S with this layer's changes applied by
`git apply --3way` and the conflict markers in place; resolve them, then run
`--finish`, which stages the tracked changes (`git add -u`; add a new file
yourself), commits the resolved tree with the same two parents and moves
the branch to it.

Prints key=value facts and makes no judgment about the result: whether a
resolution keeps both sides' intent is the agent's call (personal-ship-it,
"Tier the resolution"). `diff_changed=true|false` says whether the layer's own
changed lines after the restack differ from its changed lines before (`git
patch-id --stable` of a zero-context diff, base..HEAD against squash..new
head), after a clean restack or a resolved one; it is false when the squash
was already in the branch, and true after `--finish` of a restack an older
copy of this script started (it saved no base to compare against). Zero context, because a line another PR edited
next to this layer's lines changes the layer's hunks without changing what
the layer does. A caller tiers what changed when it is true (personal-ship-it
reference.md "Restacking"); the tier says who decides, and a resolution reopens no review by itself.
After `--finish` only (a clean restack wrote nothing), `outside_conflicts=<files>|-|unknown`
names the files whose own changed lines differ and that were not conflicted:
a resolution edits the conflicted files, so a file named here was rewritten,
which is the layer's own code and reopens its PR review (a file another PR
changed identically is named too; the caller's interdiff check settles it).
`--finish` also prints `conflicted`, the files it treated as resolved.
`unknown` is a restack an older copy started (no saved base).

Exit 0: restacked, or nothing to do (S already in the branch). Exit 2: a
precondition failed (dirty tree, unknown commit, T not related to HEAD, a
restack already in progress), or `git apply` couldn't apply this layer's
changes at all (the branch is left as it was). Exit 3: conflicts left in the checkout for
`--finish`.
"""

import argparse
import os
import subprocess
import sys

STATE = "restack-state"
# The layer's base, beside STATE rather than in it, so a restack started by an older copy still finishes.
BASE = "restack-base"


def git(repo, *args, check=True, input_text=None):
    proc = subprocess.run(
        ["git", "-C", repo, *args],
        capture_output=True,
        text=True,
        input=input_text,
    )
    if check and proc.returncode != 0:
        raise GitError(f"git {' '.join(args)}: {proc.stderr.strip() or proc.stdout.strip()}")
    return proc


class GitError(Exception):
    pass


def out(repo, *args):
    return git(repo, *args).stdout.strip()


def fact(key, value):
    print(f"{key}={value}")


def stop(code, reason):
    fact("result", reason)
    sys.exit(code)


def state_path(repo):
    return os.path.join(out(repo, "rev-parse", "--absolute-git-dir"), STATE)


def resolve(repo, ref, name):
    proc = git(repo, "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}", check=False)
    if proc.returncode != 0:
        fact("missing", name)
        stop(2, f"unknown-{name}")
    return proc.stdout.strip()


def is_ancestor(repo, a, b):
    return git(repo, "merge-base", "--is-ancestor", a, b, check=False).returncode == 0


def is_clean(repo):
    return out(repo, "status", "--porcelain", "--untracked-files=no") == ""


def changed_files(repo, a, b):
    names = out(repo, "diff", "--name-only", a, b)
    return ",".join(names.splitlines()) if names else "-"


def has_markers(path):
    """The start or end marker `git apply --3way` writes; a lone ======= line can be real content."""
    try:
        with open(path, errors="replace") as fh:
            return any(line.startswith(("<<<<<<< ", ">>>>>>> ")) for line in fh)
    except (FileNotFoundError, IsADirectoryError):
        return False


def patch_id(repo, a, b, path=None):
    """The stable patch id of the zero-context diff a..b (of one path, when given), or "" for an empty diff."""
    cmd = ["diff", "--no-ext-diff", "--no-color", "--no-renames", "--unified=0", a, b]
    diff = git(repo, *cmd, "--", f":(literal){path}").stdout if path else git(repo, *cmd).stdout
    return git(repo, "patch-id", "--stable", input_text=diff).stdout.split(" ", 1)[0] if diff else ""


def outside_conflicts(repo, base, head, squash, new, conflicted):
    """The files whose own changed lines differ after the restack, leaving out the conflicted ones.

    A resolution edits the conflicted files. A layer's lines changed in any other file were rewritten, not merged.
    """
    def names(a, b):
        return [p for p in git(repo, "diff", "--no-renames", "--name-only", "-z", a, b).stdout.split("\0") if p]
    paths = set(names(base, head)) | set(names(squash, new))
    moved = sorted(p for p in paths - set(conflicted) if patch_id(repo, base, head, p) != patch_id(repo, squash, new, p))
    return ",".join(moved) if moved else "-"


def commit_merge(repo, tree, head, squash, message):
    return out(repo, "commit-tree", tree, "-p", head, "-p", squash, "-m", message)


def restack(args):
    repo = args.repo
    if os.path.exists(state_path(repo)):
        stop(2, "restack-in-progress")
    if not is_clean(repo):
        stop(2, "dirty-tree")
    stale_base = os.path.join(os.path.dirname(state_path(repo)), BASE)
    if os.path.exists(stale_base):  # left by a restack abandoned by hand: never let a later --finish read it
        os.remove(stale_base)
    current = git(repo, "symbolic-ref", "--quiet", "--short", "HEAD", check=False).stdout.strip()
    branch = args.branch or current
    if not branch:
        stop(2, "detached-head")
    if current != branch:
        git(repo, "switch", branch)
    head = resolve(repo, "HEAD", "head")
    squash = resolve(repo, args.squash, "squash")
    base_head = resolve(repo, args.base_head, "base-head")
    fact("branch", branch)
    fact("head", head)
    fact("squash", squash)
    if is_ancestor(repo, squash, head):
        fact("diff_changed", "false")
        stop(0, "already-restacked")
    proc = git(repo, "merge-base", head, base_head, check=False)
    if proc.returncode != 0:
        stop(2, "base-head-unrelated")
    base = proc.stdout.strip()
    fact("base", base)
    fact("own_files", changed_files(repo, base, head))
    message = args.message or f"Merge {squash[:7]} from main into {branch}"

    tree = git(repo, "merge-tree", "--write-tree", "--name-only", "--no-messages",
               f"--merge-base={base}", squash, head, check=False)
    if tree.returncode == 0:
        new = commit_merge(repo, tree.stdout.splitlines()[0].strip(), head, squash, message)
        git(repo, "merge", "--ff-only", new)
        fact("new_head", new)
        fact("files_vs_main", changed_files(repo, squash, new))
        fact("diff_changed", str(patch_id(repo, base, head) != patch_id(repo, squash, new)).lower())
        stop(0, "restacked")
    if tree.returncode != 1:
        raise GitError(f"git merge-tree: {tree.stderr.strip()}")

    conflicts = sorted({line for line in tree.stdout.splitlines()[1:] if line.strip()})
    # Unstripped: a patch whose last line is blank context (" ") must keep it.
    patch = git(repo, "diff", "--binary", "--full-index", base, head).stdout
    git(repo, "switch", "--detach", squash)
    applied = git(repo, "apply", "--3way", "--index", check=False, input_text=patch)
    if applied.returncode != 0 and not out(repo, "diff", "--name-only", "--diff-filter=U"):
        # Nothing left to resolve means nothing was applied: never let --finish commit the squash's tree alone.
        git(repo, "reset", "--hard", "--quiet")
        git(repo, "switch", branch)
        print(f"error: git apply --3way: {applied.stderr.strip()}", file=sys.stderr)
        stop(2, "apply-failed")
    with open(state_path(repo), "w") as fh:
        fh.write("\n".join([branch, head, squash, ",".join(conflicts), message]) + "\n")
    with open(os.path.join(os.path.dirname(state_path(repo)), BASE), "w") as fh:
        fh.write(base + "\n")
    fact("conflicts", ",".join(conflicts) or "-")
    stop(3, "conflicts")


def finish(args):
    repo = args.repo
    path = state_path(repo)
    if not os.path.exists(path):
        stop(2, "no-restack-in-progress")
    branch, head, squash, conflicted, message = open(path).read().split("\n", 4)
    message = message.rstrip("\n")
    # `git add -u` marks every unmerged path resolved, so read the index's own list of them first: the files
    # git left conflicted are scanned for markers along with the ones merge-tree named.
    unmerged = out(repo, "diff", "--name-only", "--diff-filter=U").splitlines()
    git(repo, "add", "-u")
    top = out(repo, "rev-parse", "--show-toplevel")
    suspect = sorted({p for p in conflicted.split(",") if p} | set(unmerged))
    marked = [p for p in suspect if has_markers(os.path.join(top, p))]
    if marked:
        fact("markers", ",".join(marked))
        stop(2, "conflict-markers")
    tree = out(repo, "write-tree")
    new = commit_merge(repo, tree, head, squash, message)
    base_file = os.path.join(os.path.dirname(path), BASE)
    base = open(base_file).read().strip() if os.path.exists(base_file) else ""
    # Before the branch moves, so a git failure here leaves the restack in progress and --finish can run again.
    # A restack an older copy started saved no base: nothing to compare against, so say it changed.
    changed = patch_id(repo, base, head) != patch_id(repo, squash, new) if base else True
    outside = outside_conflicts(repo, base, head, squash, new, suspect) if base else "unknown"
    # The checkout already holds the new tree: move the branch to it (only from the head it had), then attach.
    git(repo, "update-ref", f"refs/heads/{branch}", new, head)
    git(repo, "switch", branch)
    os.remove(path)
    if base:
        os.remove(base_file)
    fact("branch", branch)
    fact("head", head)
    if base:
        fact("base", base)
    fact("squash", squash)
    fact("new_head", new)
    fact("files_vs_main", changed_files(repo, squash, new))
    fact("diff_changed", str(changed).lower())
    fact("conflicted", ",".join(suspect) or "-")
    fact("outside_conflicts", outside)
    stop(0, "restacked")


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--repo", default=".", help="the layer's checkout (default: .)")
    parser.add_argument("--branch", help="the layer's branch (default: the checked-out one)")
    parser.add_argument("--squash", help="the squash commit the PR under it landed as on main")
    parser.add_argument("--base-head", help="the layer under's last head commit (its PR's head.sha)")
    parser.add_argument("--message", help="the merge commit's message (default: a one-line summary)")
    parser.add_argument("--finish", action="store_true", help="commit a resolved conflict and move the branch")
    args = parser.parse_args()
    try:
        if args.finish:
            finish(args)
        if not args.squash or not args.base_head:
            parser.error("--squash and --base-head are required unless --finish")
        restack(args)
    except GitError as err:
        print(f"error: {err}", file=sys.stderr)
        stop(2, "git-error")


if __name__ == "__main__":
    main()
