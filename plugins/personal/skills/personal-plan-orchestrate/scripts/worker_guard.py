#!/usr/bin/env python3
"""Claude Code PreToolUse hook on Bash: keep personal-plan-orchestrate's workers inside their working directory.

Workers (<plugin>:plan-worker) write and commit in their own worktree, but never
act outside it: the root or a driver pushes and opens the PR, and the Owner
releases and deploys. A worker can run an outward command its brief forbids,
so this hook denies, when the hook input's agent_type names a worker:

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
  python, a shell or a wrapper: only the root merges what the gate clears, and no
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
  `uvx twine upload`. Only a word that stands alone in command or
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
  scripts/release.sh`, `bash -euo pipefail scripts/release.sh`), a make target whose name does (`make release`,
  `make deploy-prod`), and an npm, pnpm, yarn or bun run of such a package
  script (with global options, a workspace or a filter before it; for pnpm,
  yarn and bun the bare `pnpm release` too), unless a dry-run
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
an escape inside `$'...'` (`$'\\x70ush'`), a git alias in a config file, and a
tool's own option the OPTS pattern below reads wrong: one whose value starts
with `-` or `+`. The brief and the agent's `disallowedTools` cover what a
hook can't.
"""

import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # python3 -I leaves the script's folder off the path
from shell_scan import (ASSIGN, HEREDOC, QUOTED, SEPARATOR, START, STDIN_SHELL, Timeout, bare, deadline, env_split,  # noqa: E402
                        inner_strings, name_of, split_prefix, unquote_words)

WORKER = re.compile(r"^[a-z][a-z0-9-]*:plan-worker$")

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
PYTHON = re.compile(r"^python(?:\d+(?:\.\d+)?)?$")
OTHER_INTERPRETERS = {"node", "ruby", "perl", "deno", "bun", "tsx", "ts-node"}
MAKES = {"make", "gmake"}
MAKE_VALUE_OPTS = {"-C", "-f", "-I", "-o", "-W", "--directory", "--file", "--makefile", "--include-dir", "--old-file",
                   "--new-file", "--what-if", "--assume-old", "--assume-new"}
MAKE_DRY = {"-n", "--dry-run", "--just-print", "--recon"}
RUNNERS = {"npm", "pnpm", "yarn", "bun"}
# Options of these tools that take the next word as a value, which sit before the script's name.
RUNNER_VALUE_FLAGS = {"-w", "--workspace", "--prefix", "-C", "--dir", "--filter", "-F", "--cwd", "--registry", "--userconfig",
                      "--workspace-dir", "--filter-prod", "--loglevel"}
RUN_WORDS = {"run", "run-script", "rum", "urn"}

def dry_flag(words):
    return any(w == "--dry-run" or (w.startswith("--dry-run=") and w.split("=", 1)[1].lower() in TRUE) for w in words)


def script_of(word, args):
    """The script (or module) a command runs when it names one by path, or None: the command word itself when it is a
    path or a script file, else the first operand of a shell or interpreter. A syntax check runs nothing."""
    base = name_of(word)
    if "/" in word or SCRIPT_EXT.search(word):
        return None if base == "goreleaser" else word  # goreleaser has its own rule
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
        it = iter(args)
        for a in it:
            if a == "-c":
                return None
            if a == "-m":
                return next(it, None)
            if a in ("-W", "-X"):
                next(it, None)
            elif not a.startswith("-"):
                return a
        return None
    if base in OTHER_INTERPRETERS:
        if {"-e", "-p", "-c", "--check", "--eval", "--print"} & set(args):
            return None
        rest = [a for a in args if not a.startswith("-")]
        if base in ("deno", "bun") and rest[:1] == ["run"]:
            rest = rest[1:]
        return rest[0] if rest else None
    return None


def runner_script(base, args):
    """The package script an npm, pnpm, yarn or bun command runs by name (`npm --prefix d run release`, `yarn workspace p
    release`, `pnpm release`), or None. npm runs a script only through `run`; the others take a bare script name."""
    words, it = [], iter(args)
    for a in it:
        if a == "--":
            break
        if a in RUNNER_VALUE_FLAGS:
            next(it, None)
        elif not a.startswith("-"):
            words.append(a)
            if len(words) == 4:
                break
    if base == "yarn" and words[:1] == ["workspace"]:
        words = words[2:]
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


def merge_problem(command):
    """Why a worker may not run command because it runs merge_gate.py with --merge, by any path, or None. Only the root
    merges what the gate clears, and a dry-run form does not make a merge safe."""
    text = unquote_words(HEREDOC.sub(r"\1\4", command))
    text = QUOTED.sub(lambda m: "merge_gate.py" if GATE_WORD.fullmatch(m.group(0)) else "''", text)
    for segment in SEPARATOR.split(REDIRECTION.sub(" ", text)):
        words = segment.split()
        words = words[split_prefix(words).index:]
        if not words:
            continue
        script = script_of(words[0], words[1:])
        if script and name_of(script) == "merge_gate.py" and any(MERGE_FLAG.fullmatch(a) for a in words[1:]):
            return "merge_gate.py --merge (only the root merges)"
    return None


def named_problem(command, dry=False):
    """Why a worker may not run command because it runs a repo's own publish, release or deploy script or make target
    without a dry-run form, or None. dry is whether DRY_RUN is already on where command starts (a nested string)."""
    exported = dry
    for segment in SEPARATOR.split(REDIRECTION.sub(" ", command)):
        words = segment.split()
        at, env, _ = split_prefix(words)
        words = words[at:]
        if not words:
            continue
        if words[0] == "export":
            exported = exported or bool(DRY_EXPORT.search(segment))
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
        if script and OUTWARD_NAME.search(name_of(script)) and not dry:
            return f"the repo script {script} without DRY_RUN=1 or --dry-run"
    return None


def problem(command, depth=0, dry=False):
    """Why a worker may not run command, or None."""
    nested = inner_strings(command)
    if nested and depth >= 3:
        return "command strings nested more than three levels deep"
    for text, kind, before in nested:
        why = problem(text, depth + 1, inherited_dry(before, kind, dry))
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
