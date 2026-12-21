#!/usr/bin/env python3
"""Claude Code PreToolUse hook: a PR is created with a review guide in its body.

Denies creating a pull request whose body has no `## Review guide` heading
or no `Review tier:` line (standards/review.md "Description layout"), or
whose `Review tier:` line says `[study]` or `[check]` with no
`## Before and after` heading (standards/review.md "Before and after") or
no `Trade-off:` line (standards/review.md "Trade-off"). It
checks that they are present outside HTML comments, nothing more: what they say is the
personal-review-guide skill's job and the author's.

A `[study]` or `[check]` PR whose diff changes a path that usually draws
something a person looks at (review_facts.py's `VISUAL` table) also needs an
image in the body (`<img` or `![`), an `Images: <link>` line, or a
`not rendered: <why>` line (standards/review-visuals.md "Visual changes"): a
table alone doesn't show a screen. The diff is the merge base of the PR's
base (`--base`, `base=`, or origin's default branch) and its head (the
current branch, or `origin/<head>` when another is named), in the hook's
working directory, and only when that checkout's origin is the repo the PR
is for. When any of that can't be worked out (no git, no such ref, a fork
head, another repo), this check passes.

It sees PR creation through:

- `gh pr create`: the body is in the command (`--body`, a heredoc) or in
  the `--body-file`/`-F` file; `--fill` and friends supply none. `--web`
  hands the body to a browser and passes.
- `gh api` to `repos/<owner>/<repo>/pulls` with a write: `-X POST`, or a
  `-f`/`-F`/`--field`/`--raw-field`/`--input` without `-X GET`. The body is
  in the command or in a `-F body=@<file>` or `--input <file>` file.
- A GitHub MCP server's `create_pull_request` tool: the `body` argument.

Editing an existing PR's description isn't checked.

Finding those commands is `plugins/personal/scripts/pr_create.py`'s job, shared with personal-ship-it's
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
import subprocess
import sys
from pathlib import Path

PR_CREATE_PY = Path(__file__).resolve().parents[3] / "scripts" / "pr_create.py"
ORIGIN_PY = Path(__file__).resolve().parents[3] / "scripts" / "origin.py"
REVIEW_FACTS_PY = Path(__file__).resolve().parent / "review_facts.py"
GUIDE = re.compile(r"##\s+Review guide", re.I)
TIER = re.compile(r"Review tier:", re.I)
# Where a line of the body starts: a JSON body's lines start after a literal \n.
LINE_START = r"(?:^|\n|\\n)[ \t]*"
# The tier is the first tag on the first line that starts with `Review tier:`. A later tag on that
# line is a risk tag or part of the reason, and a `Review tier: [check]` quoted inside a sentence,
# before or after the guide's own line, is an example, not the tier.
TAGGED_TIER = re.compile(LINE_START + r"Review tier:[ \t]*\[(study|check|skim|skip)\]", re.I)
# A line of its own, not a mention: `Trade-off:`, `Tradeoff:`, `Trade off:` or a plural, a list item's included.
TRADE_OFF = re.compile(LINE_START + r"(?:[-*][ \t]+)?Trade[- ]?offs?:", re.I)
# A heading, not a mention.
BEFORE_AFTER = re.compile(LINE_START + r"##+[ \t]+Before and after", re.I)
# Evidence for a visual change: an embedded image, a link to the private page that holds them, or why not.
# `not rendered:` and `Images:` start a line (a list item's included), so a body that quotes the rule doesn't count.
# A template's image line still holding its `<owner>`, `<repo>` or `<sha>` placeholder is no image.
RENDERED = re.compile(r"<img\b(?![^\n]*<(?:owner|repo|sha)>)|!\[[^\]]*\]\(|" + LINE_START + r"(?:[-*][ \t]+)?(?:Images:[ \t]*\S|not rendered:)", re.I)
# An HTML comment, which GitHub doesn't render: nothing inside it counts, so a template's example image or
# heading left in a comment doesn't pass. Code comes first in the alternation and is kept, since a `<!--` in
# code is literal text. An unclosed comment hides the rest of the body only when it starts a line (an HTML
# block); in the middle of a line it needs its `-->`.
COMMENT = re.compile(
    r"(```.*?(?:```|\Z)|`[^`\n]*`)"
    r"|(?:(?<![\s\S])|(?<=\n)|(?<=\\n))[ \t]*<!--.*?(?:-->|\Z)"
    r"|<!--.*?-->", re.S)
# Up to six git calls run inside the hook's 10 s limit (hooks/claude-hooks.json).
GIT_TIMEOUT = 1.5


def load(name, path):
    """A sibling script as a module. Raises when it isn't there."""
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def load_pr_create():
    """The plugin's pr_create.py (plugins/personal/scripts). Raises when this copy of the skill has no plugin root above it."""
    return load("pr_create", PR_CREATE_PY)


def git(cwd, *args):
    """git's stdout, stripped, or None on any failure."""
    try:
        r = subprocess.run(["git", "-C", cwd, *args], capture_output=True, text=True, timeout=GIT_TIMEOUT)
    except (OSError, subprocess.SubprocessError):
        return None
    return r.stdout.strip() if r.returncode == 0 else None


def target(pc, kind, argv, tool_input):
    """`(owner/repo or None, base or None, head or None)` the PR names; None where it names none."""
    if kind == "mcp":
        owner, repo = tool_input.get("owner"), tool_input.get("repo")
        named = f"{owner}/{repo}" if owner and repo else None
        return named, tool_input.get("base") or None, tool_input.get("head") or None
    if kind == "pr":
        repos = pc.option_values(argv, ["--repo", "-R"])
        bases = pc.option_values(argv, ["--base", "-B"])
        heads = pc.option_values(argv, ["--head", "-H"])
        return (repos[-1] if repos else None), (bases[-1] if bases else None), (heads[-1] if heads else None)
    path = next(w for w in argv if not w.startswith("-") and pc.PULLS_PATH.search(w.split("?")[0]))
    parts = path.split("?")[0].strip("/").split("/")
    i = parts.index("repos")
    fields = dict(v.split("=", 1) for v in pc.option_values(argv, ["-f", "-F", "--field", "--raw-field"]) if "=" in v)
    return f"{parts[i + 1]}/{parts[i + 2]}", fields.get("base"), fields.get("head")


def visual_changes(pc, kind, argv, tool_input, cwd):
    """The PR's changed paths that usually draw something a person looks at; [] when that can't be worked out."""
    named, base, head = target(pc, kind, argv, tool_input)
    if git(cwd, "rev-parse", "--is-inside-work-tree") != "true":
        return []
    found = load("origin", ORIGIN_PY).read(cwd)
    if not found.is_github:
        return []
    if named and named.lower() != f"{found.owner}/{found.repo}".lower():
        return []
    if base:
        base_ref = f"origin/{base}"
    else:
        origin_head = git(cwd, "symbolic-ref", "--quiet", "refs/remotes/origin/HEAD")
        base_ref = origin_head.removeprefix("refs/remotes/") if origin_head else "origin/main"
    head_ref = "HEAD"
    if head and head != git(cwd, "branch", "--show-current"):
        if ":" in head:
            return []
        head_ref = f"origin/{head}"
    for ref in (base_ref, head_ref):
        if git(cwd, "rev-parse", "--verify", "--quiet", ref + "^{commit}") is None:
            return []
    names = git(cwd, "-c", "core.quotePath=false", "diff", "--name-only", "--diff-filter=d", f"{base_ref}...{head_ref}")
    if not names:
        return []
    return load("review_facts", REVIEW_FACTS_PY).visual_paths(names.splitlines())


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
        bodies.append((str(tool_input.get("body") or ""), "mcp", []))
    elif tool == "Bash":
        command = tool_input.get("command") or ""
        for kind, argv in pc.gh_calls(command):
            body = (gh_pr_create_body if kind == "pr" else gh_api_body)(pc, argv, command, cwd)
            if body is not None:
                bodies.append((body, kind, argv))
    for body, kind, argv in bodies:
        body = COMMENT.sub(lambda m: m.group(1) or "", body)
        missing = [what for what, rx in (("a `## Review guide` heading", GUIDE), ("a `Review tier:` line", TIER))
                   if not rx.search(body)]
        tier = TAGGED_TIER.search(body)
        deep = tier and tier.group(1).lower() in ("study", "check")
        if deep and not BEFORE_AFTER.search(body):
            missing.append("a `## Before and after` section, which a `[study]` or `[check]` PR needs "
                           "(a table, a diagram pair, or `None: <reason>`)")
        if deep and not TRADE_OFF.search(body):
            missing.append("a `Trade-off:` line, which a `[study]` or `[check]` PR needs under the blast radius "
                           "(what the change gives up if it's right, or `none found; <how that was checked>`)")
        if deep and not RENDERED.search(body):
            try:
                shown = visual_changes(pc, kind, argv, tool_input, cwd)
            except Exception:  # noqa: BLE001 - fail open: this check is best effort
                shown = []
            if shown:
                more = f" and {len(shown) - 3} more" if len(shown) > 3 else ""
                missing.append(
                    f"an image of the change, though the diff changes what a person looks at ({', '.join(shown[:3])}"
                    f"{more}): a `[study]` or `[check]` PR shows it as a combined before and after image "
                    "(standards/review-visuals.md \"Visual changes\"), an `Images: <link>` line, or "
                    "`not rendered: <why>` under Validation; a table alone doesn't show a screen")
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
            "standards/review.md \"Description layout\", \"Trade-off\" and \"Before and after\". A repo or machine that doesn't use review guides sets "
            "PERSONAL_REVIEW_GUIDE=0 in the harness environment; ask the Owner rather than setting it yourself."}}))


if __name__ == "__main__":
    main()
