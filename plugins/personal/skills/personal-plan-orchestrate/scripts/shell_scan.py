"""What worker_guard.py needs to read a Bash call: where a command word may start, and which strings a shell would run
that a plain pass over the text masks.

The guard doesn't parse bash. It is a deny list over regular expressions that catch the obvious patterns, not every shell
form (a form nobody writes is left alone: each pattern added is more to get wrong). This module keeps each pattern
unambiguous (two ways to read one flag would make the match time exponential, and a hook that times out lets the call
through), and the guard sets an alarm besides (see deadline()).

- START: a command word's position: the start, after a separator, a subshell or a substitution, past the shell's
  keywords and `{`, wrappers (sudo, env, command, exec, nohup, time, eval, timeout, nice, xargs, setsid, stdbuf, ionice,
  unbuffer, doas) with their flags, and VAR=value assignments.
- unquote_words(): the command with each word the shell would read as one plain word (`'git'`, `"push"`, `pu''sh`,
  `\\git`, a backslash-newline) written as that word, so a quoted word in command or subcommand position is seen. A
  string with a space, `$`, a backtick, a `;` or the like in it stays quoted, so an argument that only mentions a
  command (`echo "git push"`) is never unquoted.
- bare(): the command with heredoc bodies and quoted strings set aside, after unquote_words().
- inner_strings(): the strings a shell would run that bare() sets aside: the quoted argument of `sh|bash|zsh -c`, the
  arguments of an `eval`, each $(...) and backtick body, and a find's -exec actions.
- STDIN_SHELL: a shell that reads its commands from stdin, which nothing here can see.
"""

import re
import signal
from collections import namedtuple
from contextlib import contextmanager

# Words that sit before the command word: wrappers that run what follows, and the shell's keywords and `{` that begin a
# command (`if make release; then ...`, `for d in a; do git push; done`, `{ git push; }`, `! git push`).
PREFIX_WORDS = {"sudo", "env", "command", "exec", "nohup", "time", "eval", "then", "do", "else", "elif", "if", "while",
                "until", "!", "{", "setsid", "unbuffer", "doas"}
# The wrappers with flags of their own: the short flags that take the next word as a value (only when the flag stands
# alone: `-n 5`, `-I X`; `-I{}` is one word), the long ones, and an operand pattern (timeout's duration). A boolean flag
# takes none, so `xargs -r echo git push` prints text.
WRAPPER_FLAGS = {
    "timeout": ("sk", {"signal", "kill-after"}, r"\d+(?:\.\d+)?[smhd]?"),
    "nice": ("n", {"adjustment"}, None),
    "xargs": ("aEIJLnPsdRS", {"arg-file", "delimiter", "max-args", "max-chars", "max-procs", "process-slot-var"}, None),
    "sudo": ("ugCUhpRrT", {"user", "group", "chdir", "host", "prompt", "role", "type", "chroot", "other-user", "close-from"}, None),
    "env": ("uC", {"unset", "chdir"}, None),
    "exec": ("a", set(), None),
    "time": ("fo", {"format", "output"}, None),
    "stdbuf": ("ioe", {"input", "output", "error"}, None),
    "ionice": ("cn", {"class", "classdata"}, None),
    # doas takes -u user and -C config. unbuffer's -p is a boolean flag (a pipeline), and setsid's flags (-c -f -w) are
    # too, so neither takes a value and the command follows them.
    "doas": ("Cu", set(), None),
}
# `command -v rm` looks a name up and runs nothing: these flags end the prefix.
LOOKUP_FLAGS = {"command": "vV"}
# Commands that may be named by path (/usr/bin/timeout); the keywords may not.
COMMAND_WORDS = {"sudo", "env", "command", "exec", "nohup", "time", "timeout", "nice", "xargs", "eval", "setsid", "unbuffer",
                 "doas", "stdbuf", "ionice"}
SHELL_NAMES = r"(?:\S*/)?(?:sh|bash|zsh|dash|ksh)"
# A shell's own flags: a cluster ending in o or O takes an option name (-o pipefail, -euo pipefail), other clusters, and
# long flags (and `--`). The three are disjoint, so a flag has one reading.
SHELL_FLAG = r"(?:-(?!-)[A-Za-z]*[Oo]\s+\S+|-(?!-)(?![A-Za-z]*[Oo](?:\s|$))[A-Za-z]+|--[A-Za-z-]*)"


def _prefix_word(word):
    shorts, longs, operand = WRAPPER_FLAGS.get(word, ("", (), None))
    names = "|".join(sorted(longs))
    lookup = LOOKUP_FLAGS.get(word)
    alts = []
    if shorts:
        alts.append(rf"-[{shorts}]\s+\S+")
    if longs:
        alts.append(rf"--(?:{names})\s+\S+")
    # The boolean flags are what the two forms above are not, so no flag is readable both ways.
    skip_value = rf"(?![{shorts}](?:\s|$))" if shorts else ""
    skip_lookup = rf"(?![{lookup}](?:\s|$))" if lookup else ""
    alts.append(rf"-(?!-){skip_value}{skip_lookup}\S+")
    alts.append(rf"--(?!(?:{names})(?:\s|$))\S*" if longs else r"--\S*")
    if operand:
        alts.append(operand)
    path = r"(?:\S*/)?" if word in COMMAND_WORDS else ""
    return path + re.escape(word) + r"(?:\s+(?:" + "|".join(alts) + r"))*\s+"


# What may sit between a separator and the command word: prefix words with their flags, and VAR=value assignments.
PREFIX = (r"(?:" + "|".join(_prefix_word(w) for w in sorted(PREFIX_WORDS | set(WRAPPER_FLAGS), key=len, reverse=True))
          + r"|[A-Za-z_]\w*=\S*\s+)*")
START = r"(?:^|[;&|(`\n]|\$\()\s*" + PREFIX

ASSIGN = re.compile(r"^([A-Za-z_]\w*)=(.*)$")
SEPARATOR = re.compile(r"\|\||&&|[;|&()`\n]|\$\(")
HEREDOC = re.compile(r"(?<!<)(<<-?[ \t]*(['\"]?)([A-Za-z_]\w*)\2)([^\n]*)\n(?:.*?\n)??[ \t]*\3[ \t]*(?=\n|$)", re.S)
QUOTED = re.compile(r"'[^']*'|\"(?:[^\"\\]|\\.)*\"")

# The quoted argument of `sh -c` (a $'...' string is read as the plain quoted one).
SHELL_C = re.compile(START + SHELL_NAMES + r"(?:\s+" + SHELL_FLAG + r")*?\s+-[A-Za-z]*c[A-Za-z]*(?:\s+--)?\s+\$?(?P<arg>'[^']*'|\"(?:[^\"\\]|\\.)*\")")
# eval joins its arguments and runs them, so every argument counts, quoted or not.
EVAL_ARGS = re.compile(START + r"eval\s+((?:'[^']*'|\"(?:[^\"\\]|\\.)*\"|[^;&|\n'\"])*)")
# A shell that reads its commands from stdin (`... | sh`, `bash <<EOF`, `bash < file`, `sh -`, `bash -s`), --version and
# --help aside.
STDIN_SHELL = re.compile(START + SHELL_NAMES + r"(?!\s+(?:--version|--help|-h)(?:\s|$))(?:\s+" + SHELL_FLAG + r")*?"
                         r"(?:\s+-[A-Za-z]*s[A-Za-z]*(?=\s|$)|\s+-(?=\s|$)|\s*(?:$|[;&|)`\n<]))")
# find's actions run in a shell of their own: its arguments (quote- and escape-aware), at a command position.
FIND_ARGS = re.compile(START + r"(?:\S*/)?find\b((?:'[^']*'|\"(?:[^\"\\]|\\.)*\"|\\[\s\S]|[^;&|\n\\'\"])*)")
FIND_ACTION = re.compile(r"\s-(?:exec|execdir|ok|okdir)\s+([^\n]*?)(?:\s*\\;|\s+\+(?=\s|$))")

Prefix = namedtuple("Prefix", "index env env_split")


# What ends an unquoted word: whitespace, the separators and redirections, and the backtick (`$(` ends one at the `$`).
WORD_END = frozenset(" \t\r\n;&|()<>`")
# A word safe to write without its quotes: nothing a shell treats specially (no space, `$`, glob, `;` or quote).
PLAIN_WORD = re.compile(r"[\w./:@%+,=-]+")


def _closing_quote(text, at):
    """The index of the quote that closes the string opened at text[at], or -1. A backslash escapes the next character
    in a double-quoted or $'...' string, never in a single-quoted one."""
    quote, i, n = text[at], at + 1, len(text)
    escapes = quote == '"' or text[at - 1:at] == "$"
    while i < n:
        if escapes and text[i] == "\\":
            i += 2
        elif text[i] == quote:
            return i
        else:
            i += 1
    return -1


def _word_at(text, start):
    """(end, plain, quoted, plain_only, bare_escape): the unquoted word that starts at text[start], read the way the shell
    does. plain is the word without its quotes, backslashes and joined line breaks; quoted whether it had any; plain_only
    whether nothing in it needs a shell to expand it (no $, backtick or escape inside a string); bare_escape whether a
    backslash outside a string escapes something other than a letter, digit, `_`, `.`, `/`, `-` or a space. end is
    None when a quote never closes."""
    pieces, quoted, plain_only, bare_escape, j, n = [], False, True, False, start, len(text)
    while j < n and text[j] not in WORD_END:
        c = text[j]
        if c in "'\"" or (c == "$" and text[j + 1:j + 2] in ("'", '"')):
            at = j + 1 if c == "$" else j
            end = _closing_quote(text, at)
            if end < 0:
                return None, "", True, False, False
            body = text[at + 1:end]
            plain_only = plain_only and "\\" not in body and not (text[at] == '"' and ("$" in body or "`" in body))
            pieces.append(body)
            quoted, j = True, end + 1
        elif c == "\\" and j + 1 < n:
            nxt = text[j + 1]
            if nxt != "\n":  # a backslash-newline is joined away
                pieces.append(nxt)
                bare_escape = bare_escape or not re.fullmatch(r"[\w./ -]", nxt)
            quoted, j = True, j + 2
        else:
            pieces.append(c)
            j += 1
    return j, "".join(pieces), quoted, plain_only, bare_escape


def unquote_words(text):
    """text with each word the shell would read as one plain word written as that word: `'git'`, `"push"`, `pu''sh`,
    `\\git`, `$'push'`, and a backslash-newline joined away. A word with a space, `$`, a backtick or the like in it stays as
    written (a string that mentions a command is an argument, not a command), except that a word made only of backslash
    escapes and plain characters, a space among them (`git\\ push`), becomes one quoted string, the shape `bash -c` takes.
    A comment is left alone, and so is everything from a quote that never closes."""
    out, i, n = [], 0, len(text)
    while i < n:
        c = text[i]
        if c in WORD_END:
            out.append(c)
            i += 1
        elif c == "#":  # a comment runs to the end of its line
            j = text.find("\n", i)
            j = n if j < 0 else j
            out.append(text[i:j])
            i = j
        else:
            end, word, quoted, plain_only, bare_escape = _word_at(text, i)
            if end is None:
                out.append(text[i:])
                break
            raw = text[i:end]
            if not quoted:
                out.append(raw)
            elif plain_only and PLAIN_WORD.fullmatch(word):
                out.append(word)
            elif not word and not re.search(r"['\"]", raw):  # only line breaks joined away
                out.append("")
            elif plain_only and not bare_escape and not re.search(r"['\"$]", raw) and "'" not in word:
                out.append("'" + word + "'")
            else:
                out.append(raw)
            i = end
    return "".join(out)


# What a quoted string must still say once it is set aside: a git alias that runs a shell (`'!git push'`) or pushes
# (`'push origin'`), alone or as the whole `-c` word (`"alias.p=!git push"`). Any other string becomes `''`.
ALIAS_VALUE = re.compile(r"(?:alias\.[^\s=]+=)?(?:!|push(?=\s|$))")


def _set_aside(match):
    found = ALIAS_VALUE.match(match.group(0)[1:-1].lstrip())
    return "''" if not found else "'" + found.group(0) + "'"


def bare(command):
    """The command with heredoc bodies and quoted strings set aside, after unquote_words(). A string that begins like a
    git alias that pushes or runs a shell keeps that beginning (`'!'`, `'push'`); any other becomes `''`."""
    return QUOTED.sub(_set_aside, unquote_words(HEREDOC.sub(r"\1\4", command)))


def name_of(path):
    return path.rstrip("/").rsplit("/", 1)[-1]


def takes_value(wrapper, word):
    """Whether the flag word, in a wrapper's arguments, takes the next word as its value."""
    shorts, longs, _ = WRAPPER_FLAGS.get(wrapper, ("", (), None))
    if word.startswith("--"):
        return word[2:] in longs
    return len(word) == 2 and word[1] in shorts


def split_prefix(words):
    """A Prefix for a command's words, past the prefix words, their flags and their operands: index (of the command word;
    past the end for a lookup like `command -v x`, which runs nothing), env (the VAR=value assignments before it) and
    env_split (env -S, which runs a string nothing here splits)."""
    env, wrapper, i, split = {}, None, 0, False
    while i < len(words):
        w = words[i]
        m = ASSIGN.match(w)
        base = name_of(w) if name_of(w) in COMMAND_WORDS else w
        if m:
            env[m.group(1)] = m.group(2)
        elif base in PREFIX_WORDS or base in WRAPPER_FLAGS:
            wrapper = base
        elif wrapper in LOOKUP_FLAGS and len(w) == 2 and w[0] == "-" and w[1] in LOOKUP_FLAGS[wrapper]:
            return Prefix(len(words), env, split)
        elif wrapper and w.startswith("-"):
            split = split or (wrapper == "env" and (w == "-S" or w.startswith("--split-string")))
            i += 2 if takes_value(wrapper, w) else 1
            continue
        elif wrapper and WRAPPER_FLAGS.get(wrapper, (0, 0, None))[2] and re.fullmatch(WRAPPER_FLAGS[wrapper][2], w):
            pass
        else:
            break
        i += 1
    return Prefix(i, env, split)


def env_split(command):
    """Whether command runs `env -S`/`--split-string` (within env's own options)."""
    return any(split_prefix(segment.split()).env_split for segment in SEPARATOR.split(bare(command)))


def substitutions(text):
    """The (body, offset) of each $(...) and `...` substitution the shell would run in text: outside single quotes (but
    inside double ones), with escapes honoured and parentheses balanced across nested quotes."""
    out, i, n, dq = [], 0, len(text), False
    while i < n:
        c = text[i]
        if c == "\\":
            i += 2
        elif c == '"':
            dq, i = not dq, i + 1
        elif c == "'" and not dq:
            j = text.find("'", i + 1)
            i = n if j < 0 else j + 1
        elif text.startswith("$(", i) and not text.startswith("$((", i):
            depth, j, quote = 1, i + 2, None
            while j < n and depth:
                d = text[j]
                if d == "\\":
                    j += 1
                elif quote:
                    quote = None if d == quote else quote
                elif d in "'\"":
                    quote = d
                elif d == "(":
                    depth += 1
                elif d == ")":
                    depth -= 1
                j += 1
            out.append((text[i + 2:j - 1] if depth == 0 else text[i + 2:j], i))
            i = j
        elif c == "`":
            j = i + 1
            while j < n and text[j] != "`":
                j += 2 if text[j] == "\\" else 1
            out.append((text[i + 1:j], i))
            i = j + 1
        else:
            i += 1
    return out


def inner_strings(command):
    """(text, kind, before) for each string a shell would run that bare() sets aside. kind is "shell" (the argument of
    `sh -c`: its own command line, so the assignments before it count), "eval", "find" (an action) or "substitution"
    (only an earlier export reaches it). before is the command's text ahead of it."""
    plain = unquote_words(HEREDOC.sub(r"\1\4", command))
    found = []
    for m in SHELL_C.finditer(plain):
        arg = m.group("arg")
        found.append((arg[1:-1].replace('\\"', '"'), "shell", plain[:m.start("arg")]))
    for m in EVAL_ARGS.finditer(plain):
        found.append((m.group(1).replace("\\ ", " ").replace("'", "").replace('"', ""), "eval", plain[:m.start(1)]))
    for m in FIND_ARGS.finditer(plain):
        found += [(a.group(1), "find", plain[:m.start(1)]) for a in FIND_ACTION.finditer(m.group(1))]
    found += [(body, "substitution", plain[:at]) for body, at in substitutions(plain)]
    return found


class Timeout(BaseException):
    """Raised by the alarm: a command the guard could not analyse in time."""


def _alarm(signum, frame):
    raise Timeout()


@contextmanager
def deadline(seconds=5):
    """Arm an alarm for the work inside (where the platform has SIGALRM), so a command that is slow to analyse is
    denied by the guard instead of timing the hook out, which lets the call through. Disarmed on the way out, so a
    caller that goes on running (the tests call the guards in-process) gets no stray alarm."""
    armed = hasattr(signal, "SIGALRM")
    if armed:
        previous = signal.signal(signal.SIGALRM, _alarm)
        signal.alarm(seconds)
    try:
        yield
    finally:
        if armed:
            signal.alarm(0)
            signal.signal(signal.SIGALRM, signal.SIG_DFL if previous is None else previous)  # None: set outside Python
