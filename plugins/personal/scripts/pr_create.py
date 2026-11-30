#!/usr/bin/env python3
"""Where a Bash command creates a pull request: `gh pr create` and `gh api` writes to `repos/<owner>/<repo>/pulls`.

The two PR hooks share it: personal-review-guide's `pr_body_guard.py` (PreToolUse) and personal-ship-pr's
`ship_pr_hook.py` (PostToolUse). Each loads it by path, the way `pr_state.py` loads `origin.py`, so the
plugin stays self-contained. It's a library: run directly it prints the PR-creating calls found in a command
read from stdin, one JSON line each, for a quick check.

`gh_calls(command)` returns `(kind, argv)` for each `gh pr create` (kind `pr`) and `gh api` (kind `api`) that
the shell would run: a command start counts only outside quotes, so a `grep "gh pr create"`, a commit message,
or a PR body that mentions the command isn't a run of it. Starts inside `$( )`, `( )` and backticks count,
even inside double quotes, because the shell runs those. `argv` is the call's words after `create` or `api`,
cut at the command's end (`command_end`), not at a `;`, `&` or `|` inside a quoted argument.

It doesn't model shell control flow (`a || gh pr create`, `if`, `{ }`); the hooks say so where it matters.
"""

import json
import re
import shlex
import sys

MCP_CREATE = re.compile(r"^mcp__.+__create_pull_request$")
# An env assignment before the command: its value may hold quotes, a `$( )` (one paren level deep) or backticks.
ASSIGN = (r"""[A-Za-z_]\w*=(?:"(?:[^"\\]|\\.)*"|'[^']*'|\$\((?:[^()]|\([^()]*\))*\)|`[^`]*`|\\.|[^\s"'`\\])*\s+""")
GH = re.compile(r"\s*(?:(?:sudo|env|command|exec|nohup|time)\s+|" + ASSIGN + r")*"
                r"gh\s+(?:(?P<pr>pr\s+create)|(?P<api>api))\b")
PULLS_PATH = re.compile(r"(?:^|/)repos/[^/\s'\"]+/[^/\s'\"]+/pulls/?$")
# A heredoc operator, not a here-string (<<<); its delimiter is the shell word after it (`heredoc_at`).
HEREDOC_OP = re.compile(r"(?<!<)<<(?!<)(-?)[ \t]*")
CONTINUATION = re.compile(r"\\\r?\n")
FIELD_FLAGS = ("-f", "-F", "--field", "--raw-field", "--input")


def command_end(text, start, closer=None):
    """Where the command starting at start ends: its first `;`, `&`, `|`, newline or comment outside quotes
    and `$( )`, or the closer of the substitution it runs in (`)` or a backtick).

    A separator inside a quoted argument, such as a title with a `;`, doesn't end it, and neither does
    a backslash-newline continuation or the `&` of a redirect (`2>&1`, `&>`).
    """
    quote, depth, i = None, 0, start
    while i < len(text):
        c = text[i]
        if c == "\\" and quote != "'":
            i += 3 if text.startswith("\r\n", i + 1) else 2
            continue
        if quote:
            if c == ("'" if quote == "$'" else quote):
                quote = None
        elif text.startswith("$'", i):  # ANSI-C quoting: a backslash escapes a quote inside it
            quote = "$'"
            i += 1
        elif c in "'\"" or (c == "`" and closer != "`"):
            quote = c  # a backtick substitution's separators are its own, like a quoted string's
        elif text.startswith("$((", i):  # arithmetic: both parens close it
            depth += 2
            i += 2
        elif text.startswith("$(", i):
            depth += 1
            i += 1
        elif c == ")" and depth:
            depth -= 1
        elif c == closer and not depth:
            return i
        elif c == "#" and not depth and (i == start or text[i - 1] in " \t"):
            return i
        elif c == "&" and ((i > start and text[i - 1] in "<>") or text[i + 1:i + 2] == ">"):
            pass
        elif c in ";&|\n" and not depth:
            return i
        i += 1
    return len(text)


def command_words(text, start, closer=None):
    """The words of the command whose arguments start at start."""
    segment = CONTINUATION.sub("", text[start:command_end(text, start, closer)])
    try:
        return shlex.split(segment, comments=False, posix=True)
    except ValueError:
        return segment.split()


def read_word(text, i):
    """`(word, end)` for the shell word starting at text[i], with quotes and escapes removed, or None when there
    is no word or a quote in it is never closed. A word ends at whitespace or one of `;&|<>()`."""
    n, start, word = len(text), i, []
    while i < n and text[i] not in " \t\r\n;&|<>()":
        c = text[i]
        if c == "\\":
            if text.startswith("\r\n", i + 1) or text.startswith("\n", i + 1):  # a continuation joins the lines
                i += 3 if text.startswith("\r\n", i + 1) else 2
            elif i + 1 < n:
                word.append(text[i + 1])
                i += 2
            else:
                return None
        elif c == "'" or text.startswith("$'", i):
            ansi = c == "$"  # $'...': a backslash escapes a quote; only \' \\ \" are decoded, any other escape gives up
            k, buf = i + (2 if ansi else 1), []
            while k < n and text[k] != "'":
                if ansi and text[k] == "\\":
                    if text[k + 1:k + 2] not in ("'", "\\", '"'):
                        return None
                    k += 1
                buf.append(text[k])
                k += 1
            if k >= n:
                return None
            word.append("".join(buf))
            i = k + 1
        elif c == '"':
            i += 1
            while i < n and text[i] != '"':
                if text[i] == "\\" and (text.startswith("\n", i + 1) or text.startswith("\r\n", i + 1)):
                    i += 3 if text.startswith("\r\n", i + 1) else 2  # a continuation joins the lines
                    continue
                if text[i] == "\\" and text[i + 1:i + 2] in ('"', "\\", "$", "`"):
                    i += 1
                word.append(text[i])
                i += 1
            if i >= n:
                return None
            i += 1
        else:
            word.append(c)
            i += 1
    return ("".join(word), i) if i > start else None


def closes_arithmetic(text, i):
    """True when the `((` at text[i] closes with `))`, so it's an arithmetic command, not nested subshells
    (`((cd repo; gh pr create) && echo ok)`): the paren that brings the depth back to one is followed by another."""
    depth = 2
    for k in range(i + 2, len(text)):
        if text[k] == "(":
            depth += 1
        elif text[k] == ")":
            depth -= 1
            if depth == 1:
                return text[k + 1:k + 2] == ")"
    return False


def heredoc_at(text, i):
    """`(delimiter, dash, end)` when a heredoc operator and its delimiter word start at text[i], else None."""
    m = HEREDOC_OP.match(text, i)
    word = read_word(text, m.end()) if m else None
    return (word[0], bool(m.group(1)), word[1]) if word else None


def scan(text):
    """`(visible, starts)`: the text without heredoc bodies, and `(offset, closer)` for each place in it where a
    command may start outside quotes, in the order met.

    One pass keeps the state `command_end` keeps, as a stack: a quote or a `$( )`, `( )`, backtick or `$(( ))`
    opens a frame and its closer ends it. A `;`, `&`, `|` or newline in a command context starts the next
    command; in a quote it doesn't. A double quote or an arithmetic expansion can hold a `$( )` or backtick the
    shell runs, so those open a command context there too. closer is the `)` or backtick ending the
    substitution a start is in, else None.

    A `<<WORD` counts as a heredoc only in a command context (not in a quote, an arithmetic expansion or a
    comment). Its delimiter is the shell word `read_word` reads, and the scan drops the lines after the next
    newline there through the one that equals it, so a heredoc that writes about `gh pr create` isn't a run
    of it, and a quoted `<<EOF` doesn't swallow the commands after it.
    """
    out, size = [], 0
    starts = [(0, None)]
    stack = []  # "'", "$" (`$'...'`), '"', ")" (a `$( )` or `( )`), "`", "A" (an arithmetic paren)
    pending = []  # tags of heredocs whose bodies start at the next newline in a command context
    n, i = len(text), 0
    while i < n:
        c, top = text[i], (stack[-1] if stack else None)
        j, opens = i + 1, False  # the step consumes text[i:j]; a command starts at j when opens
        nxt = None
        if c == "\\" and top != "'":
            j = i + (3 if text.startswith("\r\n", i + 1) else 2)
        elif top in ("'", "$"):  # "$" is $'...', where a backslash escapes a quote
            if c == "'":
                stack.pop()
        elif top == "A":
            if text.startswith("$((", i):
                stack += ["A", "A"]
                j = i + 3
            elif text.startswith("$(", i):
                stack.append(")")
                j, opens = i + 2, True
            elif c == "`":
                stack.append("`")
                opens = True
            elif c == "(":
                stack.append("A")
            elif c == ")":
                stack.pop()
        elif top == '"' and c == '"':
            stack.pop()
        elif text.startswith("$((", i):
            stack += ["A", "A"]
            j = i + 3
        elif text.startswith("$(", i):
            stack.append(")")
            j, opens = i + 2, True
        elif top != '"' and text.startswith("$'", i):  # inside double quotes a $' is literal
            stack.append("$")
            j = i + 2
        elif c == "`":
            if top == "`":
                stack.pop()
            else:
                stack.append("`")
                opens = True
        elif top == '"':
            pass
        elif c in "'\"":
            stack.append(c)
        elif text.startswith("((", i) and closes_arithmetic(text, i):  # a `<<` in it is a shift
            stack += ["A", "A"]
            j = i + 2
        elif c == "(":
            stack.append(")")
            opens = True
        elif c == ")":
            if top == ")":
                stack.pop()
        elif c == "#" and (i == 0 or text[i - 1] in " \t\n;&|("):
            j = text.find("\n", i)  # a comment's quotes, separators and `<<` are text
            j = n if j < 0 else j
        elif c == "<" and (heredoc := heredoc_at(text, i)):
            tag, dash, j = heredoc
            pending.append((tag, dash))
        elif c == "\n":
            opens = True
            if pending:  # skip the bodies: each runs through the line that is its tag
                nxt = j
                for tag, dash in pending:  # `<<-` ignores leading tabs on the terminator, `<<` nothing
                    while nxt < n:
                        end = text.find("\n", nxt)
                        end = n if end < 0 else end
                        line, nxt = text[nxt:end].rstrip("\r"), min(end + 1, n)
                        if (line.lstrip("\t") if dash else line) == tag:
                            break
                pending = []
        elif c in ";|" or (c == "&" and not ((i > 0 and text[i - 1] in "<>") or text[i + 1:i + 2] == ">")):
            opens = True
        out.append(text[i:j])
        size += j - i
        if opens:
            starts.append((size, stack[-1] if stack and stack[-1] in ")`" else None))
        i = j if nxt is None else nxt
    return "".join(out), starts


def gh_calls(command):
    """`(kind, argv)` for each `gh pr create` (`pr`) and `gh api` (`api`) the command runs, as the module doc says."""
    visible, starts = scan(command)
    seen, calls = set(), []
    for start, closer in starts:
        m = GH.match(visible, start)
        if m and m.end() not in seen:
            seen.add(m.end())
            calls.append(("pr" if m.group("pr") else "api", command_words(visible, m.end(), closer)))
    return calls


def option_values(argv, names):
    """Values of the options in names, as `--opt value`, `--opt=value` or `-o value`."""
    values = []
    for i, w in enumerate(argv):
        for n in names:
            if w == n and i + 1 < len(argv):
                values.append(argv[i + 1])
            elif n.startswith("--") and w.startswith(n + "="):
                values.append(w[len(n) + 1:])
    return values


def gh_api_creates_pr(argv):
    """True when this `gh api` call writes to `repos/<owner>/<repo>/pulls`: `-X POST`, or fields without `-X GET`."""
    if not any(not w.startswith("-") and PULLS_PATH.search(w.split("?")[0]) for w in argv):
        return False
    methods = [m.upper() for m in option_values(argv, ["-X", "--method"])]
    if methods:
        return methods[-1] == "POST"
    return any(w in FIELD_FLAGS or w.startswith(("--field=", "--raw-field=", "--input=")) for w in argv)


def main():
    for kind, argv in gh_calls(sys.stdin.read()):
        print(json.dumps({"kind": kind, "argv": argv, "creates_pr": kind == "pr" or gh_api_creates_pr(argv)}))


if __name__ == "__main__":
    main()
