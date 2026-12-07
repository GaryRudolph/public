#!/usr/bin/env python3
"""Claude Code PreToolUse hook on Bash and the GitHub write tools: keep personal-plan-orchestrate's workers inside their
working directory.

Workers (<plugin>:plan-worker) write and commit in their own worktree, but never
act outside it: the root or a driver pushes and opens the PR, and the Owner
releases and deploys. A worker can run an outward command its brief forbids,
so this hook denies, when the hook input's agent_type names a worker:

- a call to one of WRITE_TOOLS on any MCP server (`mcp__<server>__<tool>`):
  hooks/claude-hooks.json routes them here with HOOK_MATCHER, beside the
  agent's own `disallowedTools`, which names only the `github` server. Any
  other tool that reaches the hook passes;

- the clearly outward commands: git push, gh pr and gh release subcommands
  that write (a pr's create, merge, close, reopen, ready, review, comment,
  edit, update-branch, lock and unlock), gh workflow run, a gh api write,
  goreleaser release (or bare goreleaser) without --snapshot or
  --skip=publish, goreleaser publish, announce and continue, and the
  package publishers (npm, pnpm and yarn publish, cargo publish, twine
  upload, docker push, docker image push, docker buildx build --push and
  docker manifest or compose push, podman and buildah push, gem push, poetry,
  uv, bun, pdm, hatch, flit, lerna and changeset publish, maturin publish
  and upload, dotnet nuget push) unless a --dry-run (or --dry-run=true) is
  anywhere in the call, before or after the subcommand;
- a run of merge_gate.py with --merge (or a prefix argparse reads as it, like
  --merg), by any path and with the path quoted or not, run directly or through
  python, a shell or a wrapper, with the interpreter named bare or by a path
  (`/usr/bin/python3`, `.venv/bin/python`, `/bin/bash`), as a module (`-m
  merge_gate`, `-m scripts.merge_gate`, `-Im merge_gate`), behind a launcher
  (`uv run`, `pipx run`, `poetry run`, `pdm run` and the others LAUNCHER
  lists), as a program Python reads from stdin (`python3 - --merge <
  merge_gate.py`, `cat merge_gate.py | python3 - --merge`, a process
  substitution) when the command names the gate anywhere, or with a glob or
  brace expansion in the gate's word that can name it (`merge_g*.py`,
  `merge_{gate,x}.py`): only the root merges what the gate clears, and no
  dry-run form lets a worker merge;
- every one of those however the command is spelled: with global options
  before the subcommand (`git --git-dir . push`, `git -C d -c k=v push`,
  `gh -R o/r pr create`, `gh pr --repo o/r merge`, `npm --registry x publish`,
  `cargo +nightly publish`, `pnpm -r publish`, `yarn workspace p npm
  publish`, `uv --directory d publish`, `docker --context prod push`; an
  option's value as its own word or after `=`); with any word quoted or
  escaped (`git 'push'`, `"git" push`, `gh pr 'create'`, `pu''sh`,
  `\\git push`, a backslash-newline); named by a path (`/usr/bin/git push`);
  run through a wrapper with flags of its own (`exec -a x`, `stdbuf -o0`,
  `ionice -c 3`, `time -f %e`, `setsid`, `doas`); a git alias set with `-c`
  that pushes or runs a shell; or run as `python -m twine upload` or
  `uvx twine upload`; or behind a launcher (`poetry run git push`, `npx
  changeset publish`), which is taken out and the command behind it checked
  as its own. Only a word that stands alone in command or
  subcommand position is unquoted (shell_scan.unquote_words), so an argument
  that merely mentions a command (`echo "git push"`, `grep 'make release' f`,
  `git commit -m "git push fix"`) is a string and passes. A subcommand ends at
  whitespace, a separator or the end of the text, and git's own options know
  their values, so `git -c push.default=x status`, `git -C push status` and
  `gh pr --repo merge.x view` are not a push or a merge, and a quoted `-c
  alias.x='log --oneline'` is not a shell alias (only a value that began with
  `!`, or is a push, is);
- the repo's own publish, release and deploy scripts: a script run whose
  basename contains publish, release or deploy (`scripts/publish-formula.sh`,
  `./release.sh`, `bash scripts/deploy.sh`, `python3 tools/release.py`, a
  shell script run past the shell's own options: `bash -o pipefail
  scripts/release.sh`, `bash -euo pipefail scripts/release.sh`; through an
  interpreter or shell named by a path, `/bin/bash scripts/release.sh`; behind
  a launcher, `uv run python3 tools/release.py`; or fed to an interpreter on
  stdin by a redirection or a pipe, `python3 < tools/release.py`), a make target whose name does (`make release`,
  `make deploy-prod`), and an npm, pnpm, yarn or bun run of such a package
  script (with global options, a workspace or a filter before it, each
  runner's own options read with their own values, so pnpm's boolean `-w` is
  not npm's `-w <workspace>`; across every workspace, `pnpm recursive run`,
  `yarn workspaces foreach -A run` and yarn 1's `yarn workspaces run`; for
  pnpm, yarn and bun the bare `pnpm release` too), unless a dry-run
  form is present: a DRY_RUN=1 prefix (or an `export DRY_RUN=1` earlier in
  the command, or DRY_RUN=1 as a make variable), --dry-run, and for make -n
  (--just-print, --recon). Reading, grepping, linting or syntax-checking
  such a script (cat, grep, shellcheck, bash -n) is not a run, a make
  variable's value (`make doctor MODE=release`) is not a target, and a path
  named only as an argument or a redirect target is not a script run.

A deny list, so this is defence in depth: the prompt still forbids every
outward action, and the worker reports any it ran or tried in its return.
Every other caller (the root, a driver, any other agent) gets no output and
exit 0 at once. So does input that isn't JSON, and so does any error of this
hook's own: it sees every Bash call of every session, so it fails open (the
hooks file has no exit-2 fallback for it). A worker's Bash
call with no command string is denied. Heredoc bodies and quoted strings
are set aside before the checks, so a heredoc that writes "git push" or
"make release" into a doc passes.

What it can't read, because it doesn't run a shell: a command built from a
variable (`g=git; $g push`), a command substitution's output used as a word,
an escape inside `$'...'` (`$'\\x70ush'`), a git alias in a config file, a
tool's own option the OPTS pattern below reads wrong: one whose value starts
with `-` or `+`, a launcher or interpreter option outside LAUNCH_VALUE_FLAGS or
INTERPRETER_VALUE_FLAGS whose value is its own word, a shell string a launcher
takes as an option (`npx -c 'cmd'`), and a glob in a release script's name
(`bash scripts/rel*.sh`: what it expands to is on disk). The brief and the
agent's `disallowedTools` cover what a hook can't.
"""

import fnmatch
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # python3 -I leaves the script's folder off the path
from shell_scan import (ASSIGN, HEREDOC, QUOTED, SEPARATOR, START, STDIN_SHELL, Timeout, bare, deadline, env_split,  # noqa: E402
                        inner_strings, name_of, split_prefix, unquote_words)

WORKER = re.compile(r"^[a-z][a-z0-9-]*:plan-worker$")

# The GitHub write tools a worker may not call: merge, push, open or edit a PR or an issue (issue_write's update rewrites
# a PR's body, the Review tier line the merge gate reads), comment, review, hand work to Copilot, trigger a workflow or
# create a repository. The one list: plan-worker.md's disallowedTools names each as mcp__github__<tool>, and the
# PreToolUse entry in hooks/claude-hooks.json matches it on any MCP server's name (HOOK_MATCHER), so a GitHub server
# under another name (mcp__plugin_engineering_github__...) is denied too. tests/orchestrate_check.py checks both against it.
WRITE_TOOLS = (
    "merge_pull_request", "enable_pr_auto_merge", "push_files", "create_or_update_file", "delete_file", "create_branch",
    "update_pull_request_branch", "create_pull_request", "create_pull_request_with_copilot", "update_pull_request",
    "pull_request_review_write", "add_comment_to_pending_review", "add_issue_comment", "update_issue_comment", "issue_write",
    "sub_issue_write", "assign_copilot_to_issue", "add_reply_to_pull_request_comment", "resolve_review_thread",
    "actions_run_trigger", "create_repository", "fork_repository",
)
HOOK_MATCHER = "mcp__.+__(" + "|".join(WRITE_TOOLS) + ")"
WRITE_TOOL = re.compile(r"mcp__.+__(?:" + "|".join(WRITE_TOOLS) + r")")

# A command word may be spelled with a path (`/usr/bin/git`, `./git`).
PATH = r"(?:[^\s;&|()`<>]*/)?"
# The options a tool takes before its subcommand (git -C dir, --git-dir . and --git-dir=. alike; gh -R o/r; docker
# --context prod; npm --registry x; cargo --locked): an option word, with a value in the next word or after `=`. The
# value is read as optional, so an option whose value is the subcommand's name still reads the other way and the
# subcommand is seen; an option is never also its own value (a value does not start with `-` or `+`), so each word has
# one reading and a long run of options is scanned in linear time.
OPTS = r"(?:\s+-{1,2}\w[\w./:@%+,-]*(?:=\S+|\s+(?![-+])[^\s;&|]+)?)*"
CARGO_OPTS = r"(?:\s+\+[\w.-]+|\s+-{1,2}\w[\w./:@%+,-]*(?:=\S+|\s+(?![-+])[^\s;&|]+)?)*"
# Git's own global options know their values, so `git -C push status` and `git -c push.default=x status` do not read
# `push` as the subcommand. The four forms are disjoint (a flag has one reading): -C and -c with their value as the
# next word, the long options that take one (as the next word, or after `=`), and any other option.
GIT_VALUE_OPTS = r"git-dir|work-tree|namespace|super-prefix|config-env|attr-source"
GIT_OPTS = (r"(?:\s+(?:-[Cc]\s+[^\s;&|]+|--(?:" + GIT_VALUE_OPTS + r")(?:=\S+|\s+[^\s;&|]+)"
            r"|-(?!-|[Cc](?:\s|$))\S+|--(?!(?:" + GIT_VALUE_OPTS + r")(?:\s|$|=))\S*))*")
# A subcommand ends at whitespace, a separator, a redirection or the end of the text. `\b` would end it inside
# `push.default` or `merge.txt` as well.
SUB_END = r"(?=[\s;&|()`<>=]|$)"
GIT = START + PATH + r"git" + GIT_OPTS
GH = START + PATH + r"gh" + OPTS


def writes(subcommand, words):
    return re.compile(GH + r"\s+" + subcommand + OPTS + r"\s+(?:" + words + r")" + SUB_END)


OUTWARD = [
    (re.compile(GIT + r"\s+push" + SUB_END), "git push"),
    # an alias set on the command line can be a push or any shell command: `!...` (bare() keeps a quoted one as `'!'`, and
    # a quoted `-c` word as `'alias.x=!'`) or a value that is, or ends in, push
    (re.compile(GIT + r"\s+-c\s+'?alias\.[^\s=]+=(?:!|'!'|\S*push)"), "a git alias that pushes or runs a shell"),
    (writes("pr", "create|merge|close|reopen|ready|review|comment|edit|update-branch|lock|unlock"), "a gh pr command that writes"),
    (writes("release", "create|upload|edit|delete|delete-asset"), "a gh release command that writes"),
    (writes("workflow", "run"), "gh workflow run"),
    # `gh api` writes (a merge, a ref, file contents) would get around merge_gate.py: an explicit method other than
    # GET, or request fields with no explicit GET (fields make it a POST).
    (re.compile(GH + r"\s+api" + SUB_END + r"[^;&|\n]*\s(?:-X|--method)[=\s]*(?![Gg][Ee][Tt]\b)\S"), "a gh api write"),
    (re.compile(GH + r"\s+api" + SUB_END + r"(?![^;&|\n]*\s(?:-X|--method)[=\s]*[Gg][Ee][Tt]\b)"
                r"[^;&|\n]*\s(?:-f|-F|--field|--raw-field|--input)\b"), "a gh api write"),
]
TWINE = (r"(?:" + PATH + r"python[\d.]*" + OPTS + r"\s+-m\s+twine|(?:uvx|pipx\s+run|uv\s+(?:tool\s+)?run|poetry\s+run|pdm\s+run|hatch\s+run)"
         + OPTS + r"\s+twine|" + PATH + r"twine)")
# (what it is, the regex from the tool's name to the subcommand): `call` starts at the tool, and a --dry-run anywhere in
# the call, before or after the subcommand, makes it a dry run.
PUBLISHERS = [(what, re.compile(START + PATH + r"(?P<call>" + body + r")" + (r"\b" if body.endswith("--push") else SUB_END) + r"[^;&|\n]*"))
              for what, body in [
    ("npm publish", r"npm" + OPTS + r"\s+publish"),
    ("pnpm publish", r"pnpm" + OPTS + r"(?:\s+(?:recursive|multi|m))?\s+publish"),
    ("yarn publish", r"yarn" + OPTS + r"(?:\s+workspace\s+\S+" + OPTS + r"|\s+workspaces\s+foreach" + OPTS + r")?(?:\s+npm)?\s+publish"),
    ("cargo publish", r"cargo" + CARGO_OPTS + r"\s+publish"),
    ("twine upload", TWINE + OPTS + r"\s+upload"),
    ("docker push", r"docker" + OPTS + r"\s+(?:image\s+)?push"),
    ("docker buildx build --push", r"docker" + OPTS + r"\s+(?:buildx" + OPTS + r"\s+)?(?:build|bake)\b[^;&|\n]*\s--push"),
    ("docker manifest push", r"docker" + OPTS + r"\s+(?:manifest|compose)\s+push"),
    ("podman push", r"(?:podman|buildah)" + OPTS + r"\s+(?:image\s+)?push"),
    ("gem push", r"gem" + OPTS + r"\s+push"),
    ("poetry publish", r"poetry" + OPTS + r"\s+publish"),
    ("uv publish", r"uv" + OPTS + r"\s+publish"),
    ("a publish", r"(?:bun|pdm|hatch|flit|lerna|changeset)" + OPTS + r"\s+publish"),
    ("maturin publish", r"maturin" + OPTS + r"\s+(?:publish|upload)"),
    ("dotnet nuget push", r"dotnet" + OPTS + r"\s+nuget" + OPTS + r"\s+push"),
]]
GORELEASER = re.compile(START + PATH + r"goreleaser\b([^;&|\n]*)")
GORELEASER_SAFE = re.compile(r"--snapshot\b|--skip[= ]\S*\bpublish\b")
GORELEASER_OTHER = {"build", "check", "healthcheck", "init", "jsonschema", "completion", "help", "man", "verify-license"}
GORELEASER_SENDS = {"publish", "announce", "continue"}

# The repo's own scripts and make targets, by name.
OUTWARD_NAME = re.compile(r"publish|release|deploy", re.I)
# Redirections, removed before a command is split into words: their targets are files, not scripts or targets.
REDIRECTION = re.compile(r"(?:\d+|&)?(?:>>?|<)(?:&\d+|&-|\s*[^\s;&|()<>`]+)")
TRUE = {"1", "true", "yes"}
DRY_EXPORT = re.compile(r"\bexport\s+(?:[A-Za-z_]\w*=\S*\s+)*DRY_RUN=(?:1|true|yes)\b")
QUOTED_DRY = re.compile(r"\bDRY_RUN=(['\"])(1|true|yes)\1")
SCRIPT_EXT = re.compile(r"\.(?:sh|bash|zsh|py|rb|pl|js|mjs|cjs|ts)$")
SHELLS = {"sh", "bash", "zsh", "dash", "ksh", "source", "."}
# A shell flag that takes the next word as its value: --rcfile and --init-file, and a short-flag cluster ending in o or O
# (`-o`, `+o`, `-O`, `-euo`, `-eO`).
SHELL_VALUE_FLAG = re.compile(r"--rcfile|--init-file|[-+](?!-)[A-Za-z]*[Oo]")
PYTHON = re.compile(r"^(?:python|pypy)(?:\d+(?:\.\d+)?)?$")
# Python's short options that take a value, attached or as the next word: -c and -m end the options (code, a module).
PYTHON_VALUE_SHORTS = "cmWX"
OTHER_INTERPRETERS = {"node", "ruby", "perl", "deno", "bun", "tsx", "ts-node"}
# Their options that take the next word as a value, which sit before the script.
INTERPRETER_VALUE_FLAGS = {
    "node": {"-r", "--require", "--import", "--loader", "--experimental-loader", "-C", "--conditions", "--env-file"},
    "tsx": {"-r", "--require", "--import", "--tsconfig", "--env-file"},
    "ts-node": {"-r", "--require", "-P", "--project", "-C", "--compiler", "-O", "--compiler-options"},
    "deno": {"--config", "--import-map", "--lock", "--cert", "--location", "--seed"},
    "bun": {"--cwd", "--config", "--env-file", "--preload", "-r"},
    "ruby": {"-I", "-r", "-C", "-E"},
    "perl": {"-I", "-M", "-m"},
}
# The interpreters that read their program from stdin when given none (`python3 < x.py`, `cat x.js | node`).
STDIN_INTERPRETERS = {"node", "ruby", "perl"}
# A script operand that is stdin, or a pipe the shell made (`-`, /dev/stdin, a process substitution's /dev/fd/63).
STDIN_SCRIPT = re.compile(r"-|/dev/stdin|/dev/fd/\d+|/proc/self/fd/\d+")
# A process substitution, `<(...)` or `>(...)`, one level of parentheses deep: the shell passes it as a /dev/fd path.
PROC_SUB = re.compile(r"[<>]\((?:[^()]|\([^()]*\))*\)")
# A `<` redirection's target: the file a command reads on stdin (not a heredoc, a here-string or a descriptor copy).
INPUT_REDIRECT = re.compile(r"0?<(?![<&(])\s*([^\s;&|()<>`]+)")
INPUT_MARK = "\0"
# Launchers that run the command after them in a project's environment: `uv run`, `pipx run`, `poetry run`, `pdm run`,
# `hatch run`, `pipenv run`, `rye run`, `npm exec`, `pnpm exec|dlx`, `yarn exec|dlx`, `bun x`, `npx`, `bunx`, `pnpx` and
# `uvx`, with their own options. The run options that take the next word as a value are named, so the command after
# them is the right word; `-m`/`--module` (uv run's) runs a module, as `python -m` does.
LAUNCH_VALUE_FLAGS = ("--with|--with-editable|--with-requirements|-w|--env-file|--extra|--package|--group|--no-group|"
                      "--only-group|--index|--default-index|--index-url|-i|--extra-index-url|--find-links|-f|--python|-p|"
                      "--directory|--project|-P|--config-file|--cache-dir|--color|--spec|--pip-args|--from|--backend|"
                      "--call|-c|-e|--env|--workspace|--filter|-F|--dir|-C|--cwd")
# Each option word has one reading: a named value flag with its value, the module flag, or any other flag (alone, or
# with its value after `=`), so a long run of them is scanned in linear time.
LAUNCH_OPTS = (r"(?:\s+(?:" + LAUNCH_VALUE_FLAGS + r")\s+[^\s;&|]+|\s+(?P<module>-m|--module)(?=\s)"
               r"|\s+(?!(?:" + LAUNCH_VALUE_FLAGS + r"|-m|--module|--)(?:\s|$))-[^\s;&|]*)*")
# A run of launchers (`uv run poetry run ...`) is one match, so one pass takes the whole run out.
LAUNCHER = re.compile(r"(" + START + r")(?:" + PATH
                      + r"(?:(?:uv|poetry|pdm|hatch|pipx|pipenv|rye)" + OPTS + r"\s+run|(?:pnpm|yarn)" + OPTS
                      + r"\s+(?:exec|dlx)|npm" + OPTS + r"\s+(?:exec|x)|bun" + OPTS + r"\s+x|npx|bunx|pnpx|uvx)"
                      + SUB_END + LAUNCH_OPTS + r"(?:\s+--)?\s+)+(?=[^\s;&|])")
MAKES = {"make", "gmake"}
MAKE_VALUE_OPTS = {"-C", "-f", "-I", "-o", "-W", "--directory", "--file", "--makefile", "--include-dir", "--old-file",
                   "--new-file", "--what-if", "--assume-old", "--assume-new"}
MAKE_DRY = {"-n", "--dry-run", "--just-print", "--recon"}
RUNNERS = {"npm", "pnpm", "yarn", "bun"}
# Each runner's options that take the next word as a value, which sit before the script's name. Per runner, because a
# flag means different things: npm's -w is --workspace (a value), pnpm's is --workspace-root (a boolean).
RUNNER_VALUE_FLAGS = {
    "npm": {"-w", "--workspace", "--prefix", "-C", "--registry", "--userconfig", "--globalconfig", "--loglevel", "--cache",
            "--tag", "--otp", "--scope", "--script-shell"},
    "pnpm": {"-C", "--dir", "--filter", "-F", "--filter-prod", "--registry", "--loglevel", "--reporter", "--test-pattern",
             "--changed-files-ignore-pattern", "--workspace-concurrency", "--config"},
    "yarn": {"--cwd", "--registry", "--mutex", "--modules-folder", "--cache-folder", "--network-timeout"},
    "bun": {"--cwd", "--filter", "-F", "--config", "-c", "--env-file"},
}
# The options of yarn's `workspaces foreach` that take a value, before the command it runs in each workspace.
FOREACH_VALUE_FLAGS = {"--include", "--exclude", "-j", "--jobs", "--from"}
RUN_WORDS = {"run", "run-script", "rum", "urn"}

def dry_flag(words):
    return any(w == "--dry-run" or (w.startswith("--dry-run=") and w.split("=", 1)[1].lower() in TRUE) for w in words)


def python_target(args):
    """What a Python command line runs: its script, a module (-m, attached or not, alone or ending a flag cluster like
    `-Im`), "-" for stdin (`-`, or no script at all), or None for code given with -c."""
    it = iter(args)
    for a in it:
        if a == "-":
            return a
        if a == "--":
            return next(it, "-")
        if a.startswith("--"):
            if a == "--check-hash-based-pycs":
                next(it, None)
            continue
        if a.startswith("-"):
            for i, ch in enumerate(a[1:], 2):
                if ch in PYTHON_VALUE_SHORTS:  # the rest of the word, or the next word, is its value
                    value = a[i:] or next(it, None)
                    if ch == "c":
                        return None
                    if ch == "m":
                        return value
                    break
            continue
        return a
    return "-"


def script_of(word, args):
    """The script (or module) a command runs when it names one, or None: the first operand of a shell or interpreter
    (named bare or by any path: `/usr/bin/python3`, `.venv/bin/python`, `/bin/bash`), else the command word itself when it
    is a path or a script file. "-" or a /dev/fd path is a program read from stdin. A syntax check runs nothing."""
    base = name_of(word)
    if base in SHELLS:
        if "-n" in args or "-c" in args:
            return None
        it = iter(args)
        for a in it:
            if a == "--":
                return next(it, None)
            if SHELL_VALUE_FLAG.fullmatch(a):  # `-o pipefail`, `-euo pipefail`: an option and its value, not a script
                next(it, None)
            elif not a.startswith(("-", "+")):
                return a
        return None
    if PYTHON.match(base):
        return python_target(args)
    if base in OTHER_INTERPRETERS:
        if {"-e", "-p", "-c", "--check", "--eval", "--print"} & set(args):
            return None
        rest, it, values = [], iter(args), INTERPRETER_VALUE_FLAGS.get(base, set())
        for a in it:
            if a in values:
                next(it, None)
            elif a == "-" or not a.startswith("-"):
                rest.append(a)
        if base in ("deno", "bun") and rest[:1] == ["run"]:
            rest = rest[1:]
        return rest[0] if rest else ("-" if base in STDIN_INTERPRETERS else None)
    if "/" in word or SCRIPT_EXT.search(word):
        return None if base == "goreleaser" else word  # goreleaser has its own rule
    return None


def stdin_sources(text):
    """For each simple command in text: (its words, redirections removed; the files it reads on stdin: a `<` target, or
    the words of the command piped into it)."""
    def mark(m):  # a `<file` redirection stays as a marked word; any other goes
        found = INPUT_REDIRECT.fullmatch(m.group(0))
        return f" {INPUT_MARK}{found.group(1)} " if found and text[m.start() - 1:m.start()] != "<" else " "

    parts = re.split("(" + SEPARATOR.pattern + ")", REDIRECTION.sub(mark, text))
    out, prev = [], []
    for i in range(0, len(parts), 2):
        words = parts[i].split()
        inputs = [w[1:] for w in words if w[0] == INPUT_MARK] + (prev if i and parts[i - 1] == "|" else [])
        words = [w for w in words if w[0] != INPUT_MARK]
        out.append((words, inputs))
        prev = words
    return out


def expansions(word, limit=64):
    """The words a shell's brace expansion makes of word (`merge_{gate,x}.py` is two), at most limit of them."""
    m = re.search(r"\{([^{}]*,[^{}]*)\}", word)
    if not m:
        return [word]
    out = []
    for alt in m.group(1).split(","):
        out += expansions(word[:m.start()] + alt + word[m.end():], limit)
        if len(out) >= limit:
            break
    return out[:limit]


def could_be_gate(target):
    """Whether a script or module operand may run merge_gate.py: its path (or a glob or brace expansion of it) ends in
    merge_gate.py, or it is the module merge_gate under any package (`merge_gate`, `scripts.merge_gate`)."""
    for e in expansions(target):
        if fnmatch.fnmatchcase("merge_gate.py", name_of(e)) or re.fullmatch(r"(?:[\w.]*\.)?merge_gate", e):
            return True
    return False


def runner_script(base, args):
    """The package script an npm, pnpm, yarn or bun command runs by name (`npm --prefix d run release`, `yarn workspace p
    release`, `pnpm -w release`, `pnpm recursive run release`, `yarn workspaces foreach -A run release`, yarn 1's `yarn
    workspaces run release`), or None. npm runs a script only through `run`; the others take a bare script name."""
    words, it, values = [], iter(args), RUNNER_VALUE_FLAGS[base]
    for a in it:
        if a == "--":
            break
        if a in values:
            next(it, None)
        elif not a.startswith("-"):
            words.append(a)
            if base == "yarn" and words == ["workspaces", "foreach"]:
                values = values | FOREACH_VALUE_FLAGS
            if len(words) == 6:
                break
    if base == "yarn" and words[:1] == ["workspace"]:
        words = words[2:]
    elif base == "yarn" and words[:2] == ["workspaces", "foreach"]:
        words = words[2:]  # the command each workspace runs: `run <script>` or a bare script name
    elif base == "yarn" and words[:2] == ["workspaces", "run"]:
        words = words[1:]
    if base == "pnpm" and words[:1] and words[0] in ("recursive", "multi", "m"):
        words = words[1:]  # pnpm recursive (-r) runs the command in every workspace package
    if words[:1] and words[0] in RUN_WORDS:
        return words[1] if len(words) > 1 else None
    if base == "npm" or not words or (base == "pnpm" and words[0] == "deploy"):
        return None  # npm runs a script only through run; pnpm deploy copies a workspace package and deploys nothing
    return words[0]


def make_targets(args):
    """The targets, the variables and whether a dry-run flag is set, from a make command's arguments."""
    targets, variables, dry, skip = [], {}, False, False
    for a in args:
        if skip:
            skip = False
            continue
        if a in MAKE_VALUE_OPTS:
            skip = True
        elif a.startswith("-"):
            dry = dry or a in MAKE_DRY or (re.fullmatch(r"-[A-Za-z]+", a) is not None and "n" in a[1:])
        elif ASSIGN.match(a):
            k, v = ASSIGN.match(a).groups()
            variables[k] = v
        else:
            targets.append(a)
    return targets, variables, dry


def inherited_dry(before, kind, state):
    """Whether DRY_RUN is on where a nested string starts: an `export DRY_RUN=1` ahead of it or, for a nested shell, eval
    or find action (which run with their command line's environment), a DRY_RUN=1 prefix on that line. A substitution
    is expanded first, so only the export reaches it."""
    before = QUOTED_DRY.sub(r"DRY_RUN=\2", before)
    if DRY_EXPORT.search(before):
        state = True
    if kind != "substitution":
        local = split_prefix(SEPARATOR.split(before)[-1].split()).env.get("DRY_RUN")
        state = state if local is None else local.lower() in TRUE
    return state


# merge_gate.py's flag, as argparse reads it: `--merge` or any unique prefix of it (--m, --me, --mer, --merg).
MERGE_FLAG = re.compile(r"--m(?:e(?:r(?:g(?:e)?)?)?)?")
# A quoted word that is a path to merge_gate.py, which bare() would set aside (`"/my plugin/scripts/merge_gate.py"`).
GATE_WORD = re.compile(r"(['\"])(?:[^'\"]*/)?merge_gate\.py\1")


# The words of a command, for a look at each that may name the gate: its path, its module, or a glob or brace form.
TOKEN = re.compile(r"[^\s;&|()<>`'\"=]+")
MAY_NAME_GATE = re.compile(r"merge_|[*?\[{]")


def merge_problem(command):
    """Why a worker may not run command because it runs merge_gate.py with --merge, or None: by any path, quoted or not,
    named by a glob or brace expansion, as a module (`-m merge_gate`, `-m scripts.merge_gate`), or as a program read from
    stdin (`python3 - --merge < merge_gate.py`, `cat merge_gate.py | python3 - --merge`) when the command names the gate
    anywhere. A launcher (`uv run`) is read by problem(). Only the root merges what the gate clears, and a dry-run form
    does not make a merge safe."""
    text = unquote_words(HEREDOC.sub(r"\1\4", command))
    text = QUOTED.sub(lambda m: "merge_gate.py" if GATE_WORD.fullmatch(m.group(0)) else "''", text)
    text = PROC_SUB.sub(" /dev/fd/63 ", text)
    for segment in SEPARATOR.split(REDIRECTION.sub(" ", text)):
        words = segment.split()
        words = words[split_prefix(words).index:]
        if not words or not any(MERGE_FLAG.fullmatch(a) for a in words[1:]):
            continue
        script = script_of(words[0], words[1:])
        if not script:
            continue
        if STDIN_SCRIPT.fullmatch(script):  # a program read from stdin: the gate named anywhere feeds it
            if any(MAY_NAME_GATE.search(t) and could_be_gate(t) for t in TOKEN.findall(unquote_words(command))):
                return "merge_gate.py --merge read from stdin (only the root merges)"
        elif could_be_gate(script):
            return "merge_gate.py --merge (only the root merges)"
    return None


def named_problem(command, dry=False):
    """Why a worker may not run command because it runs a repo's own publish, release or deploy script or make target
    without a dry-run form, or None. dry is whether DRY_RUN is already on where command starts (a nested string)."""
    exported = dry
    for words, inputs in stdin_sources(command):
        at, env, _ = split_prefix(words)
        words = words[at:]
        if not words:
            continue
        if words[0] == "export":
            exported = exported or bool(DRY_EXPORT.search(" ".join(words)))
            continue
        word, args = words[0], words[1:]
        local = env.get("DRY_RUN")  # a prefix assignment overrides an export or the enclosing command's
        dry = (exported if local is None else local.lower() in TRUE) or dry_flag(args)
        base = name_of(word)
        if base in MAKES:
            targets, variables, make_dry = make_targets(args)
            hits = [t for t in targets if OUTWARD_NAME.search(t)]
            if hits and not (dry or make_dry or variables.get("DRY_RUN", "").lower() in TRUE):
                return f"make {hits[0]} without -n or DRY_RUN=1"
            continue
        name = runner_script(base, args) if base in RUNNERS else None
        if name and OUTWARD_NAME.search(name):
            if not dry:
                return f"{base} run {name} without --dry-run or DRY_RUN=1"
            continue
        script = script_of(word, args)
        if script and STDIN_SCRIPT.fullmatch(script):  # a program read from stdin: the script fed to it, if one is named
            script = next((s for s in inputs if SCRIPT_EXT.search(s) and OUTWARD_NAME.search(name_of(s))), None)
        if script and OUTWARD_NAME.search(name_of(script)) and not dry:
            return f"the repo script {script} without DRY_RUN=1 or --dry-run"
    return None


def launched_problem(command, depth, dry):
    """Why a worker may not run what a launcher in command runs (`uv run python3 x/merge_gate.py --merge`, `poetry run
    ./release.sh`, `npx changeset publish`), or None: command with each launcher and its options taken out, so the
    launched command stands in command position, checked as a command of its own. `uv run -m mod` reads as `python -m
    mod`. A launcher behind a wrapper behind a launcher (`uv run env X=1 poetry run ...`) takes another pass, up to
    eight."""
    plain = unquote_words(command)
    launched = plain
    for _ in range(8):
        taken = LAUNCHER.sub(lambda m: m.group(1) + ("python -m " if m.group("module") else ""), launched)
        if taken == launched:
            break
        launched = taken
    return problem(launched, depth, dry, launchers=False) if launched != plain else None


def problem(command, depth=0, dry=False, launchers=True):
    """Why a worker may not run command, or None. launchers is False for a command whose launchers are already out."""
    nested = inner_strings(command)
    if nested and depth >= 3:
        return "command strings nested more than three levels deep"
    for text, kind, before in nested:
        why = problem(text, depth + 1, inherited_dry(before, kind, dry))
        if why:
            return why
    why = launched_problem(command, depth, dry) if launchers else None
    if why:
        return why
    why = merge_problem(command)
    if why:
        return why
    command = bare(QUOTED_DRY.sub(r"DRY_RUN=\2", command))  # a quoted DRY_RUN='1' stays DRY_RUN=1
    if STDIN_SHELL.search(command):
        return "a shell that reads its commands from stdin"
    if env_split(command):
        return "env -S, which runs a string this guard can't split"
    for rx, what in OUTWARD:
        if rx.search(command):
            return what
    for what, rx in PUBLISHERS:
        for m in rx.finditer(command):
            if not dry_flag(command[m.start("call"):m.end()].split()):
                return f"{what} without --dry-run"
    for m in GORELEASER.finditer(command):
        words = m.group(1).split()
        subs = {w for w in words if not w.startswith("-")}
        if "release" not in subs:  # bare goreleaser is a release; a flag's value may sit where a subcommand would
            sends = sorted(subs & GORELEASER_SENDS)
            if sends:
                return f"goreleaser {sends[0]}"
            if subs & GORELEASER_OTHER or set(words) & {"--version", "-v", "--help", "-h"}:
                continue
        if not GORELEASER_SAFE.search(m.group(1)):
            return "a goreleaser release that isn't --snapshot or --skip=publish"
    return named_problem(command, dry)


def decide(inp):
    if not isinstance(inp, dict) or not WORKER.match(str(inp.get("agent_type") or "")):
        return None
    tool = inp.get("tool_name")
    if isinstance(tool, str) and tool not in ("", "Bash"):
        return f"the GitHub write tool {tool}" if WRITE_TOOL.fullmatch(tool) else None
    command = (inp.get("tool_input") or {}).get("command")
    if not isinstance(command, str):
        return "a Bash call with no command string"
    try:
        with deadline():  # a command too slow to analyse is denied, not left to time the hook out
            return problem(command)
    except Timeout:
        return "a command too tangled to analyse in time"


def deny_reason(inp):
    """The permissionDecisionReason for one hook input, or None to let the call through."""
    why = decide(inp)
    return (f"personal-plan-orchestrate worker: {why} acts outside your working directory, and only the root, a driver "
            "or the Owner does that. If the step needs it, stop and return the one question naming it; if the spec names a dry-run form, run "
            "that.") if why else None


def main():
    try:
        reason = deny_reason(json.load(sys.stdin))
    except Exception:  # fail open: this hook sees every Bash call of every session
        return
    if reason:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                                 "permissionDecisionReason": reason}}))


if __name__ == "__main__":
    main()
