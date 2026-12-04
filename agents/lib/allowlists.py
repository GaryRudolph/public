#!/usr/bin/env python3
"""Installer for agent allowlists.

Renders one tool-agnostic meta-source JSON into tool-specific config files
for these harnesses:

  ~/.cursor/permissions.json             (Grok Build desktop, formerly Cursor;
                                          it still reads ~/.cursor)
  ~/.grok/managed_config.toml            (Grok Build TUI, `grok`)
  ~/.gemini/policies/<org>-managed.toml  (Gemini CLI Policy Engine)

Claude Code gets the same rules as org managed settings, rendered by
agents/org/render.sh from allowlist.jq's claude_permissions; this installer
no longer writes them. Earlier versions also rendered them into each Claude
config dir's settings.json, and into ~/.cursor/cli-config.json for the
legacy Cursor CLI (`agent`), so install and uninstall take those entries back
out (see "Retired targets: clear what earlier versions wrote" below).

permissions.json is JSON and goes through the sidecar / union / passthrough
machinery below: multiple installers (agerpoint, personal, ...) co-manage one
shared file. Gemini is different. Its Policy Engine natively loads and
combines every *.toml in ~/.gemini/policies/, so each installer simply owns
its own <org>-managed.toml: no sidecars, no user-edit promotion, no
passthrough. Shell allow entries become `decision = "allow"` rules and shell
deny entries become higher-priority `decision = "deny"` rules; any other
*.toml in that directory is never read or touched. Gemini still gets atomic
writes, .history/ rotation, the WSL dual-pass, and full subcommand parity
(mcp / webfetch are out of scope for the Gemini policy in v1).

Shell entries reach each target in the form that target reads (the meta holds
plain command prefixes, `git status`, `rm -rf /`):
  Grok Build desktop  terminalAllowlist / terminalDenylist: the entry as
               written. The desktop matches allows as prefixes and ignores
               terminalDenylist; agents/cursor/hooks/enforce-denylist.sh
               enforces the denies.
  Grok TUI     allow: the exact command, `Bash(<entry>)`. deny: `Bash(<entry>)`
               and `Bash(<entry> *)` (grok_rules in allowlist.jq). grok
               enforces its own denies in every mode, so it needs no hook.
  Gemini       allow: the exact command, a `commandRegex` (see gemini_allow_regex
               in allowlist.jq), so `git log` does not also approve
               `git log --output=<path>`. deny: the prefix, `commandPrefix`.
Allows are exact and denies prefixes wherever the harness can say so, as in
Claude Code's managed settings, the Owner's call of 2026-11-23 (r1.f1).
MCP entries are `server:tool`: the desktop takes them as written, grok as
`MCPTool(server__tool)`; Gemini gets none.

The rules live in allowlist.jq, shared with agents/org/render.sh and the
allowlist scout, and only there: every per-target render of the meta-source
(the desktop form, the grok rules, the Gemini rule text, and the format and
Claude Code checks) comes from one jq run per invocation. Everything else
(unions, sidecars, promotion, backups, the grok TOML) is here, and writes what
`jq -S` would.

When running under WSL, the same files are also rendered into the Windows
host home (%USERPROFILE%) so that the native (non-WSL) desktop app can read
them.
Each Windows-side target gets its own sidecars, .history/ backups, user-edit
promotion, and guardrail, identical to the Unix-side targets and completely
independent.

Coexistence is handled by per-org sidecars (.<stem>.<org>-managed.json):
each installer (agerpoint, personal, ...) writes its own sidecar, the
renderer unions all of them plus the engineer's own auto-promoted entries
(.<stem>.user-managed.json) and passthrough keys (.<stem>.passthrough.json).

Backups live in a hidden .history/ subdirectory next to each live file
(~/.cursor/.history/permissions.json.1, .2, ...; the retired-target cleanup
backs settings.json and cli-config.json up the same way). Numbering is
unbounded and per-file; engineer prunes manually or via
`make clean-allowlists`.

Required env (set by the calling Makefile):
  ORG               installer identity ("agerpoint", "personal", ...)
  ALLOWLISTS_SRC    absolute path to the tool-agnostic meta-source JSON

Optional env (defaults shown):
  CURSOR_DATA_HOME      ~/.cursor
  CLAUDE_CONFIG_DIRS    ~/.claude   (colon-separated absolute paths; the dirs
                        whose settings.json install and uninstall clear of
                        what earlier versions wrote there)
  GEMINI_DATA_HOME      ~/.gemini   (managed file lives in $GEMINI_DATA_HOME/policies)
  GROK_DATA_HOME        ~/.grok     (managed file: $GROK_DATA_HOME/managed_config.toml)
  WIN_HOME              (empty; auto-detected when /proc/version contains
                        "microsoft": the WSL Windows host home directory)
  WIN_CURSOR_DATA_HOME  $WIN_HOME/.cursor   (derived from WIN_HOME)
  WIN_CLAUDE_DATA_HOME  $WIN_HOME/.claude   (derived from WIN_HOME; cleared
                        like CLAUDE_CONFIG_DIRS)
  WIN_GEMINI_DATA_HOME  $WIN_HOME/.gemini   (derived from WIN_HOME)
  WIN_GROK_DATA_HOME    $WIN_HOME/.grok     (derived from WIN_HOME)
  RESTORE_N             (restore subcommand) which .history/<file>.<N> to restore
  RESTORE_FILE          (restore subcommand) restrict to one of:
                        permissions.json | <org>-managed.toml | managed_config.toml
                        (default: restore every target that has a matching .N)
  REMOVE_HISTORY        (uninstall subcommand) skip the interactive prompt:
                        yes/1 -> remove .history/, no/0 -> keep it. Unset ->
                        prompt (default KEEP), or auto-keep on a non-TTY stdin.

Requires: python3 (3.9+, stdlib only) and jq (1.6+), for allowlist.jq.

Subcommands:
  install      Render all targets atomically (Unix + Windows if WSL), and
               clear this $ORG's entries from each retired target.
               Rotates .history/<file>.N only when bytes change.
               Idempotent: a second run is a no-op.
  uninstall    Remove this $ORG's sidecar from each JSON target and re-render
               (which removes our entries while preserving other orgs',
               user-managed entries, and passthrough keys), rotate +
               delete this $ORG's Gemini <org>-managed.toml, and clear
               each retired target as install does. On success,
               offers to remove .history/ (inline prompt on /dev/tty,
               default KEEP). Honors $REMOVE_HISTORY to skip the prompt;
               with no usable terminal the prompt is skipped and .history/
               is kept.
  dry-run      Same as install but no disk writes.
  status       Per-target report; flags foreign files inside .history/.
  diff         Show diff between expected (re-render) and live for each target.
  restore      Copy .history/<file>.<RESTORE_N> back over the live file for
               all targets (Unix + Windows) whose .N exists: the JSON
               file plus the Gemini <org>-managed.toml. RESTORE_FILE
               restricts to one file, keeping both sides consistent.
  clean        Remove .history/ subdirectories entirely (explicit nuke knob),
               the retired targets' dirs included.

This is a port of the bash installer it replaced (agents/lib/allowlists.sh is
now a wrapper that runs it). Where the bash stopped on a failed command
(`set -e`), this raises ScriptExit or lets JqError or OSError reach main();
where the bash checked a command and carried on, the matching call site
catches them. Keep that split when changing a function.
"""

from __future__ import annotations

import contextlib
import functools
import json
import os
import re
import shutil
import signal
import stat
import subprocess
import sys
import time
from collections import namedtuple
from decimal import Decimal
from fnmatch import fnmatchcase

# typing, dataclasses and tempfile cost a few ms each to import, on every run
# of a command the tests run 136 times; the annotations don't need them.
TYPE_CHECKING = False
if TYPE_CHECKING:
    from collections.abc import Iterable
    from typing import Any, Callable, Union

    Json = Any  # a value as json.loads gives it, numbers as Decimal
    Source = Union[str, list]  # a file path, or values already in memory
    Target = tuple[str, str, str]  # (stem, dir, kind)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

LIB_DIR = os.path.dirname(os.path.abspath(__file__))
ALLOWLIST_JQ_PATH = os.path.join(LIB_DIR, "allowlist.jq")

IDE_KEYS = ("terminalAllowlist", "terminalDenylist", "mcpAllowlist", "mcpDenylist")
CURSOR_IDE = "cursor_ide"
# The {"permissions": {"allow", "deny"}} shape of the retired targets.
PERMISSIONS = "permissions"
RETIRED = "retired"
GROK_STEM = "managed_config"
GROK_HEADER = "# Grok Build (grok) rules managed by the agents allowlists installer."

LOCK_TRIES = 600  # ~30 s at 50 ms per spin
LOCK_SPIN_SECONDS = 0.05
PAD = 50

# The per-target renders of the meta-source, as jq programs that run after
# allowlist.jq's definitions. Each is also run on its own, as the bash
# installer ran it, to print jq's own error when a render fails.
IDE_RENDER = r"""{
    terminalAllowlist: ((.shell.allow    // []) | map(shell_norm) | unique),
    terminalDenylist:  ((.shell.deny     // []) | map(shell_norm) | unique),
    mcpAllowlist:      ((.mcp.allow      // []) | unique),
    mcpDenylist:       ((.mcp.deny       // []) | unique)
}"""

# The Gemini rules, one string per rule, each printed with a newline after it
# (jq -r). shell.allow -> exact `commandRegex`, `decision = "allow"` (low
# priority); shell.deny -> `commandPrefix`, higher priority `decision =
# "deny"` so deny wins, mirroring the JSON harnesses. jq's `tojson` gives a
# properly escaped string literal, compatible with TOML basic strings.
GEMINI_ALLOW_RULES = r"""(.shell.allow // []) | map(shell_norm) | unique | .[] |
"\n[[rule]]\ntoolName = \"run_shell_command\"\ncommandRegex = "
+ (gemini_allow_regex | tojson) +
"\ndecision = \"allow\"\npriority = 100"
"""

GEMINI_DENY_RULES = r"""(.shell.deny // []) | map(shell_norm) | unique | .[] |
"\n[[rule]]\ntoolName = \"run_shell_command\"\ncommandPrefix = " + tojson +
"\ndecision = \"deny\"\npriority = 900"
"""


# One render of the meta-source, and the flags of the jq run it had alone.
StageProgram = namedtuple("StageProgram", "name expression flags")


STAGES = (
    StageProgram("check", "meta_check", ()),
    StageProgram(CURSOR_IDE, IDE_RENDER, ("-S",)),
    StageProgram("grok", "grok_rules", ("-S",)),
    StageProgram("claude", "claude_permissions", ()),
    StageProgram("gemini_allow", GEMINI_ALLOW_RULES, ("-r",)),
    StageProgram("gemini_deny", GEMINI_DENY_RULES, ("-r",)),
)
STAGE_BY_NAME = {stage.name: stage for stage in STAGES}


# ---------------------------------------------------------------------------
# Errors
# ---------------------------------------------------------------------------


class ScriptExit(Exception):
    """End the run with this status (the bash `exit N`, or `set -e`)."""

    def __init__(self, status: int):
        super().__init__(status)
        self.status = status


class JqError(Exception):
    """A JSON step failed where jq would have.

    `path` is set when the failure is reading or parsing that file, so the
    report can let jq print its own message for it.
    """

    def __init__(self, message: str, path: str | None = None):
        super().__init__(message)
        self.message = message
        self.path = path

    def report(self) -> int:
        """Print jq's message for this failure to stderr; return jq's status."""
        if self.path is not None:
            _flush_stdout()
            done = subprocess.run(
                [_jq_binary(), "empty", self.path],
                stdout=subprocess.DEVNULL,
                check=False,
            )
            if done.returncode != 0:
                return done.returncode
        _err(f"jq: error: {self.message}\n")
        return 5


# ---------------------------------------------------------------------------
# Output
# ---------------------------------------------------------------------------


def _encode(text: str) -> bytes:
    return text.encode("utf-8", "surrogateescape")


def _say(text: str) -> None:
    """Write to stdout unbuffered, as each bash printf did."""
    sys.stdout.buffer.write(_encode(text))
    sys.stdout.buffer.flush()


def _err(text: str) -> None:
    _flush_stdout()
    sys.stderr.buffer.write(_encode(text))
    sys.stderr.buffer.flush()


def _flush_stdout() -> None:
    sys.stdout.buffer.flush()


def _pad(text: str, width: int = PAD) -> str:
    """printf's %-<width>s, which pads to a width in bytes."""
    short = width - len(_encode(text))
    return text + " " * short if short > 0 else text


def _os_error(error: OSError) -> None:
    where = f": {error.filename}" if error.filename else ""
    _err(f"allowlists: {error.strerror or error}{where}\n")


# ---------------------------------------------------------------------------
# JSON, as jq reads, compares and prints it
# ---------------------------------------------------------------------------

JSON_WHITESPACE = " \t\n\r"


def _nan_is_null(name: str) -> None:
    # jq reads NaN as null. Infinity it turns into a double, which this port
    # doesn't print the way jq does, so a file holding one is refused.
    if name != "NaN":
        raise ValueError(f"{name} is not supported")
    return None


_DECODER = json.JSONDecoder(
    parse_float=Decimal,
    parse_int=Decimal,
    parse_constant=_nan_is_null,
)


def parse_stream(text: str) -> list[Json]:
    """Every JSON value in text, as jq reads a file: values back to back."""
    if text.startswith("\ufeff"):
        text = text[1:]
    values = []
    index = 0
    end = len(text)
    while True:
        while index < end and text[index] in JSON_WHITESPACE:
            index += 1
        if index >= end:
            return values
        value, index = _DECODER.raw_decode(text, index)
        values.append(value)


def read_bytes(path: str) -> bytes | None:
    try:
        with open(path, "rb") as handle:
            return handle.read()
    except OSError:
        return None


def read_values(path: str) -> list[Json]:
    data = read_bytes(path)
    if data is None:
        raise JqError(f"Could not open {path}", path)
    text = data.decode("utf-8", "replace")
    try:
        values = parse_stream(text)
    except (ValueError, RecursionError) as error:
        raise JqError(f"{path}: {error}", path) from error
    # A lone surrogate escape decodes here but not in jq, and can't be
    # written back as UTF-8: refuse the file, as jq did.
    if _SURROGATE_ESCAPE.search(text) and _has_surrogate(values):
        raise JqError(f"{path}: a \\u escape is a lone surrogate", path)
    return values


_SURROGATE_ESCAPE = re.compile(r"\\u[dD][89a-fA-F]")


def _has_surrogate(value: Json) -> bool:
    if isinstance(value, str):
        return any("\ud800" <= char <= "\udfff" for char in value)
    if isinstance(value, dict):
        return any(_has_surrogate(k) or _has_surrogate(v) for k, v in value.items())
    if isinstance(value, list):
        return any(_has_surrogate(item) for item in value)
    return False


def jq_type(value: Json) -> str:
    if value is None:
        return "null"
    if value is True or value is False:
        return "boolean"
    if isinstance(value, (Decimal, int, float)):
        return "number"
    if isinstance(value, str):
        return "string"
    if isinstance(value, list):
        return "array"
    return "object"


_TYPE_RANK = {
    "null": 0,
    "boolean": 1,
    "number": 2,
    "string": 3,
    "array": 4,
    "object": 5,
}


def jq_compare(left: Json, right: Json) -> int:
    """jq's total order: null, false, true, numbers, strings, arrays, objects."""
    left_type, right_type = jq_type(left), jq_type(right)
    if left_type != right_type:
        return _TYPE_RANK[left_type] - _TYPE_RANK[right_type]
    if left_type == "null":
        return 0
    if left_type == "number":
        left, right = Decimal(left), Decimal(right)
    if left_type in ("boolean", "number", "string"):
        return (left > right) - (left < right)
    if left_type == "array":
        for left_item, right_item in zip(left, right):
            order = jq_compare(left_item, right_item)
            if order:
                return order
        return len(left) - len(right)
    left_keys, right_keys = sorted(left), sorted(right)
    order = jq_compare(left_keys, right_keys)
    if order:
        return order
    for key in left_keys:
        order = jq_compare(left[key], right[key])
        if order:
            return order
    return 0


def jq_equal(left: Json, right: Json) -> bool:
    return jq_compare(left, right) == 0


def _equality_key(value: Json) -> tuple | None:
    """A hashable key equal exactly when jq says two scalars are equal."""
    kind = jq_type(value)
    if kind == "string":
        return ("string", value)
    if kind == "number":
        return ("number", Decimal(value))  # Decimal hashes equal values alike
    if kind in ("null", "boolean"):
        return (kind, value)
    return None


def jq_member_test(values: list[Json]) -> Callable[[Json], bool]:
    """A test for "jq-equal to one of values", fast for the scalar lists here."""
    keys = set()
    others = []
    for value in values:
        key = _equality_key(value)
        if key is None:
            others.append(value)
        else:
            keys.add(key)

    def is_member(item: Json) -> bool:
        key = _equality_key(item)
        if key is not None:
            return key in keys
        return any(jq_equal(item, other) for other in others)

    return is_member


def _describe(value: Json) -> str:
    return f"{jq_type(value)} ({jq_dump(value, sort_keys=False, compact=True)})"


def jq_index(value: Json, key: str) -> Json:
    """`.key`: null on null, an error on anything but an object."""
    if value is None:
        return None
    if isinstance(value, dict):
        return value.get(key)
    raise JqError(f'Cannot index {jq_type(value)} with "{key}"')


def jq_try_index(value: Json, key: str) -> list[Json]:
    """`.key?`: no output where `.key` would fail."""
    try:
        return [jq_index(value, key)]
    except JqError:
        return []


def jq_alternative(value: Json, default: Json) -> Json:
    """`value // default`."""
    return default if value is None or value is False else value


def jq_add(left: Json, right: Json) -> Json:
    if left is None:
        return right
    if right is None:
        return left
    kinds = (jq_type(left), jq_type(right))
    if kinds == ("array", "array"):
        return left + right
    if kinds in (("string", "string"), ("number", "number")):
        return left + right
    if kinds == ("object", "object"):
        return {**left, **right}
    raise JqError(f"{_describe(left)} and {_describe(right)} cannot be added")


def jq_subtract(left: Json, right: Json) -> Json:
    if isinstance(left, list) and isinstance(right, list):
        is_member = jq_member_test(right)
        return [item for item in left if not is_member(item)]
    if jq_type(left) == "number" and jq_type(right) == "number":
        return Decimal(left) - Decimal(right)
    raise JqError(f"{_describe(left)} and {_describe(right)} cannot be subtracted")


def jq_unique(value: Json) -> list[Json]:
    if not isinstance(value, list):
        raise JqError(f"{_describe(value)} cannot be sorted, as it is not an array")
    if all(isinstance(item, str) for item in value):
        return sorted(set(value))  # code point order, as jq compares strings
    unique: list[Json] = []
    for item in sorted(value, key=functools.cmp_to_key(jq_compare)):
        if not unique or not jq_equal(unique[-1], item):
            unique.append(item)
    return unique


def jq_length(value: Json) -> Json:
    kind = jq_type(value)
    if kind == "null":
        return 0
    if kind == "boolean":
        raise JqError(f"{_describe(value)} has no length")
    if kind == "number":
        return Decimal(value).copy_abs()  # exact, whatever the exponent
    return len(value)


def jq_merge(left: Json, right: Json) -> Json:
    """`left * right` on objects: a recursive merge, right wins."""
    if not (isinstance(left, dict) and isinstance(right, dict)):
        raise JqError(f"{_describe(left)} and {_describe(right)} cannot be multiplied")
    merged = dict(left)
    for key, value in right.items():
        if isinstance(merged.get(key), dict) and isinstance(value, dict):
            merged[key] = jq_merge(merged[key], value)
        else:
            merged[key] = value
    return merged


def _permission(document: Json, name: str) -> Json:
    """`.permissions.<name>`."""
    return jq_index(jq_index(document, "permissions"), name)


def has_scalars(value: Json) -> bool:
    """`[.. | scalars] | length > 0`."""
    if isinstance(value, dict):
        return any(has_scalars(item) for item in value.values())
    if isinstance(value, list):
        return any(has_scalars(item) for item in value)
    return True


_NAMED_ESCAPES = {"\b": "\\b", "\t": "\\t", "\n": "\\n", "\f": "\\f", "\r": "\\r"}


_NEEDS_ESCAPE = re.compile(r'[\x00-\x1f"\\\x7f]')


def _escape(match: re.Match) -> str:
    char = match.group()
    if char in ('"', "\\"):
        return "\\" + char
    return _NAMED_ESCAPES.get(char, f"\\u{ord(char):04x}")


def _dump_string(text: str) -> str:
    """A JSON string as jq prints it: only quote, backslash and C0/DEL escaped."""
    return '"' + _NEEDS_ESCAPE.sub(_escape, text) + '"'


def _dump_number(value: Json) -> str:
    # A parsed number is a Decimal of its literal, which prints as jq 1.7+
    # prints an unchanged literal (the decNumber form: 1.50, 1E+2, 0.01).
    return str(value)


def jq_dump(value: Json, sort_keys: bool, compact: bool = False) -> str:
    """The text `jq` (`jq -S` with sort_keys) prints for value, newline included."""
    pieces: list[str] = []
    _dump_into(pieces, value, sort_keys, compact, 0)
    return "".join(pieces) + ("" if compact else "\n")


def _dump_into(
    pieces: list[str],
    value: Json,
    sort_keys: bool,
    compact: bool,
    depth: int,
) -> None:
    kind = jq_type(value)
    if kind == "null":
        pieces.append("null")
    elif kind == "boolean":
        pieces.append("true" if value else "false")
    elif kind == "number":
        pieces.append(_dump_number(value))
    elif kind == "string":
        pieces.append(_dump_string(value))
    elif not value:
        pieces.append("[]" if kind == "array" else "{}")
    else:
        opener, closer = ("[", "]") if kind == "array" else ("{", "}")
        inner = "" if compact else "\n" + "  " * (depth + 1)
        if kind == "array":
            items = [(None, item) for item in value]
        else:
            keys = sorted(value) if sort_keys else list(value)
            items = [(key, value[key]) for key in keys]
        pieces.append(opener)
        for position, (key, item) in enumerate(items):
            pieces.append(("," if position else "") + inner)
            if key is not None:
                pieces.append(_dump_string(key) + (":" if compact else ": "))
            _dump_into(pieces, item, sort_keys, compact, depth + 1)
        pieces.append(("" if compact else "\n" + "  " * depth) + closer)


def dump_all(values: Iterable[Json], sort_keys: bool = True) -> bytes:
    return _encode("".join(jq_dump(value, sort_keys) for value in values))


# ---------------------------------------------------------------------------
# Files, as the bash tests and coreutils see them
# ---------------------------------------------------------------------------

_UMASK = os.umask(0)
os.umask(_UMASK)


def is_file(path: str) -> bool:  # [ -f ]
    return os.path.isfile(path)


def is_dir(path: str) -> bool:  # [ -d ]
    return os.path.isdir(path)


def is_link(path: str) -> bool:  # [ -L ]
    return os.path.islink(path)


def exists(path: str) -> bool:  # [ -e ]
    return os.path.exists(path)


def is_nonempty(path: str) -> bool:  # [ -s ]
    try:
        return os.stat(path).st_size > 0
    except OSError:
        return False


def file_size(path: str) -> int:
    return os.stat(path).st_size


def same_bytes(data: bytes, path: str) -> bool:  # cmp -s
    return read_bytes(path) == data


def find_children(start: str) -> list[os.DirEntry]:
    """What `find <start> -maxdepth 1` lists below start, in its order.

    find (-P, the default) doesn't follow a symlink named as the start, so a
    linked directory lists nothing, as it did for the bash installer.
    """
    if is_link(start):
        return []
    try:
        with os.scandir(start) as entries:
            return list(entries)
    except OSError:
        return []


def _child_path(start: str, name: str) -> str:
    return start + name if start.endswith("/") else f"{start}/{name}"


def _is_file_or_link(entry: os.DirEntry) -> bool:  # \( -type f -o -type l \)
    try:
        return entry.is_file(follow_symlinks=False) or entry.is_symlink()
    except OSError:
        return False


def _is_regular(entry: os.DirEntry) -> bool:  # -type f
    try:
        return entry.is_file(follow_symlinks=False)
    except OSError:
        return False


def rm_f(path: str) -> None:
    """rm -f: a missing file is fine, a directory is not."""
    with contextlib.suppress(FileNotFoundError):
        os.unlink(path)


def copy_file(source: str, target: str) -> None:
    """cp: a new target gets the source's mode, less the umask."""
    is_new = not os.path.lexists(target)
    shutil.copyfile(source, target)
    if is_new:
        os.chmod(target, stat.S_IMODE(os.stat(source).st_mode) & ~_UMASK)


def write_new_file(path: str, data: bytes) -> None:
    """Write data where the bash wrote a mktemp file (mode 0600) and copied it."""
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(descriptor, "wb") as handle:
        handle.write(data)


def _dirname(path: str) -> str:
    head = os.path.dirname(path)
    return head or "."


def atomic_write(target: str, data: bytes) -> bool:
    """Write data to target through a temp file beside it; False on failure.

    Renames only a complete copy, and never leaves a partial temp file.
    """
    temp = f"{target}.tmp.{os.getpid()}"
    try:
        os.makedirs(_dirname(target), exist_ok=True)
    except OSError as error:
        _os_error(error)
        return False
    try:
        write_new_file(temp, data)
        if read_bytes(temp) != data:
            raise OSError(f"short write to {temp}")
        os.replace(temp, target)
        return True
    except OSError as error:
        _os_error(error)
        with contextlib.suppress(OSError):
            rm_f(temp)
        return False


def remove_tree(path: str) -> None:
    """rm -rf: a link is removed, not followed; keep going past errors."""
    if is_link(path) or not is_dir(path):
        rm_f(path)
        return
    failures: list[OSError] = []

    def on_error(_function: Callable, _path: str, info: Any) -> None:
        failures.append(info[1])

    if sys.version_info >= (3, 12):
        shutil.rmtree(path, onexc=lambda f, p, error: failures.append(error))
    else:
        shutil.rmtree(path, onerror=on_error)
    if failures:
        raise failures[0]


# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------


class Settings(
    namedtuple(
        "Settings",
        "org src home cursor_data_home claude_config_dirs gemini_data_home "
        "grok_data_home win_home win_cursor_data_home win_claude_data_home "
        "win_gemini_data_home win_grok_data_home "
        "restore_n restore_file remove_history program",
    )
):
    """The run's environment, defaults applied. home is None when HOME is unset."""

    __slots__ = ()

    @property
    def lock_dir(self) -> str:
        return f"{self.cursor_data_home}/.allowlists.lock.d"

    def with_win_home(self, win_home: str) -> Settings:
        """Derive the WIN_* dirs from WIN_HOME, keeping any already set."""
        if not win_home:
            return self
        return self._replace(
            win_home=win_home,
            win_cursor_data_home=self.win_cursor_data_home or f"{win_home}/.cursor",
            win_claude_data_home=self.win_claude_data_home or f"{win_home}/.claude",
            win_gemini_data_home=self.win_gemini_data_home or f"{win_home}/.gemini",
            win_grok_data_home=self.win_grok_data_home or f"{win_home}/.grok",
        )


def _required(environ: dict, name: str, program: str) -> str:
    value = environ.get(name, "")
    if not value:
        _err(f"{program}: {name}: {name} must be set\n")
        raise ScriptExit(1)
    return value


def load_settings(environ: dict, program: str) -> Settings:
    org = _required(environ, "ORG", program)
    src = _required(environ, "ALLOWLISTS_SRC", program)
    home = environ.get("HOME")

    def defaulted(name: str, suffix: str) -> str:
        value = environ.get(name, "")
        if value:
            return value
        if home is None:
            _err(f"{program}: HOME: unbound variable\n")
            raise ScriptExit(1)
        return home + suffix

    return Settings(
        org=org,
        src=src,
        home=home,
        cursor_data_home=defaulted("CURSOR_DATA_HOME", "/.cursor"),
        claude_config_dirs=defaulted("CLAUDE_CONFIG_DIRS", "/.claude"),
        gemini_data_home=defaulted("GEMINI_DATA_HOME", "/.gemini"),
        grok_data_home=defaulted("GROK_DATA_HOME", "/.grok"),
        win_home=environ.get("WIN_HOME", ""),
        win_cursor_data_home=environ.get("WIN_CURSOR_DATA_HOME", ""),
        win_claude_data_home=environ.get("WIN_CLAUDE_DATA_HOME", ""),
        win_gemini_data_home=environ.get("WIN_GEMINI_DATA_HOME", ""),
        win_grok_data_home=environ.get("WIN_GROK_DATA_HOME", ""),
        restore_n=environ.get("RESTORE_N", ""),
        restore_file=environ.get("RESTORE_FILE", ""),
        remove_history=environ.get("REMOVE_HISTORY", ""),
        program=program,
    )


# ---------------------------------------------------------------------------
# WSL / Windows-host detection (mirrors extensions.sh)
# ---------------------------------------------------------------------------


def is_wsl() -> bool:
    data = read_bytes("/proc/version")
    return data is not None and b"microsoft" in data.lower()


def detect_win_home() -> str | None:
    if not is_wsl():
        return None
    if not shutil.which("cmd.exe") or not shutil.which("wslpath"):
        return None
    profile = _capture(["cmd.exe", "/c", "echo %USERPROFILE%"]).replace("\r", "")
    if not profile:
        return None
    wsl_path = _capture(["wslpath", profile])
    if not wsl_path or not is_dir(wsl_path):
        return None
    return wsl_path


def _capture(command: list[str]) -> str:
    """$(command 2>/dev/null): stdout less trailing newlines, '' on failure."""
    try:
        done = subprocess.run(
            command,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            check=False,
        )
    except OSError:
        return ""
    return done.stdout.decode("utf-8", "surrogateescape").rstrip("\n")


def init_win_home(settings: Settings) -> Settings:
    """Fill WIN_HOME under WSL when it isn't set, then derive the WIN_* dirs."""
    if settings.win_home or not is_wsl():
        return settings.with_win_home(settings.win_home)
    detected = detect_win_home()
    if detected is None:
        _err(
            "note: WSL detected but Windows host home could not be resolved\n"
            "      (cmd.exe interop or wslpath unavailable; Windows-native\n"
            "      tools will not see the allowlists until this is fixed)\n"
        )
        return settings
    return settings.with_win_home(detected)


# ---------------------------------------------------------------------------
# The meta-source renders: one jq run, allowlist.jq's rules
# ---------------------------------------------------------------------------


def _jq_binary() -> str:
    return shutil.which("jq") or "jq"


# What one render of the meta-source printed, and whether jq failed.
StageResult = namedtuple("StageResult", "values has_failed")


class MetaRenders:
    """Every render of the meta-source from a single jq run, on first use.

    The bash installer ran jq once per render and target; each stage here
    fails exactly where one of those runs would have.
    """

    def __init__(self, src: str):
        self._src = src
        self._definitions: str | None = None
        self._results: dict[str, StageResult] | None = None

    def stage(self, name: str) -> StageResult:
        if self._results is None:
            self._results = self._render_all()
        return self._results[name]

    def replay(self, name: str) -> int:
        """Run one render alone, as the bash did, so jq prints its error."""
        stage = STAGE_BY_NAME[name]
        program = self._program(stage.expression)
        _flush_stdout()
        done = subprocess.run(
            [_jq_binary(), *stage.flags, program, self._src],
            stdout=subprocess.DEVNULL,
            check=False,
        )
        return done.returncode or 5

    def _program(self, body: str) -> str:
        if self._definitions is None:
            with open(ALLOWLIST_JQ_PATH, encoding="utf-8") as handle:
                self._definitions = handle.read() + "\n"
        return self._definitions + body

    def _render_all(self) -> dict[str, StageResult]:
        fields = ",\n".join(
            f"{stage.name}: (try {{ok: [{stage.expression}]}} catch {{error: .}})"
            for stage in STAGES
        )
        done = subprocess.run(
            [_jq_binary(), "-c", self._program("{\n" + fields + "\n}"), self._src],
            capture_output=True,
            check=False,
        )
        has_jq_failed = done.returncode != 0
        values: dict[str, list[Json]] = {stage.name: [] for stage in STAGES}
        failed = {stage.name: has_jq_failed for stage in STAGES}
        # One value per line. Not splitlines(), which also breaks on U+2028
        # and U+0085, which jq prints raw inside strings.
        for line in done.stdout.decode("utf-8", "replace").split("\n"):
            if not line.strip():
                continue
            record = json.loads(line)
            for stage in STAGES:
                outcome = record[stage.name]
                if "error" in outcome:
                    failed[stage.name] = True
                else:
                    values[stage.name].extend(outcome["ok"])
        return {name: StageResult(tuple(values[name]), failed[name]) for name in values}


# ---------------------------------------------------------------------------
# The installer
# ---------------------------------------------------------------------------

DROPPED = "dropped"


class Installer:
    """One run of one subcommand.

    Holds the run's state, as the bash globals did: DRY_RUN, ABORTED, NOTES,
    CONFLICTS and PT_MODE (the passthrough a dry run previews instead of the one
    on disk).
    """

    def __init__(self, settings: Settings, renders: MetaRenders):
        self.s = settings
        self.renders = renders
        self.is_dry_run = False
        self.is_aborted = False
        self.notes: list[str] = []
        self.conflicts: list[str] = []
        self.pt_mode: Any = None
        self.has_lock = False

    # -- target table -------------------------------------------------------

    def all_targets(self) -> list[Target]:
        s = self.s
        targets = [("permissions", s.cursor_data_home, CURSOR_IDE)]
        if s.win_home:
            targets.append(("permissions", s.win_cursor_data_home, CURSOR_IDE))
        return targets

    def claude_dirs(self) -> list[str]:
        """The Claude config dirs to clear of what earlier versions rendered.

        From the colon-separated list (read as text, so a space or glob
        character in a path is kept literally), plus the Windows one under WSL.
        """
        dirs = [
            part
            for line in self.s.claude_config_dirs.split("\n")
            for part in line.split(":")
            if part
        ]
        if self.s.win_home:
            dirs.append(self.s.win_claude_data_home)
        return dirs

    def retired_targets(self) -> list[tuple[str, str, str]]:
        """Files earlier versions rendered and this one only clears.

        (stem, dir, why), where why says where those rules went: each Claude
        config dir's settings.json is org managed settings now, and
        ~/.cursor/cli-config.json, the legacy Cursor CLI (`agent`) target, was
        removed when Cursor became Grok Build (2026-11-30). Both are
        {"permissions": {"allow": [...], "deny": [...]}} files.
        """
        targets = [
            ("settings", directory, "now in managed settings")
            for directory in self.claude_dirs()
        ]
        why = "legacy Cursor CLI target removed"
        targets.append(("cli-config", self.s.cursor_data_home, why))
        if self.s.win_home:
            targets.append(("cli-config", self.s.win_cursor_data_home, why))
        return targets

    def retired_dirs(self) -> list[str]:
        """The directories retired_targets names, once each."""
        return list(
            dict.fromkeys(directory for _, directory, _ in self.retired_targets())
        )

    def retired_cleanup_targets(self) -> list[Target]:
        """A target for each retired target still holding our sidecar.

        So validate_inputs checks the files the cleanup reads. Not a render
        target: nothing renders these any more.
        """
        return [
            (stem, directory, RETIRED)
            for stem, directory, _ in self.retired_targets()
            if is_file(self.org_sidecar(stem, directory))
        ]

    def stems_in_dir(self, target_dir: str) -> list[str]:
        """The stems whose backups belong in target_dir/.history/.

        A retired target's stem counts too: the cleanup writes its backups
        (settings, cli-config).
        """
        return [
            stem
            for stem, directory, _ in [*self.all_targets(), *self.retired_targets()]
            if directory == target_dir
        ]

    def gemini_dirs(self) -> list[str]:
        """Gemini policy directories, one per side.

        Each installer owns a single <org>-managed.toml in it, and the Gemini
        Policy Engine combines every *.toml it finds there.
        """
        dirs = [f"{self.s.gemini_data_home}/policies"]
        if self.s.win_home:
            dirs.append(f"{self.s.win_gemini_data_home}/policies")
        return dirs

    def grok_dirs(self) -> list[str]:
        dirs = [self.s.grok_data_home]
        if self.s.win_home:
            dirs.append(self.s.win_grok_data_home)
        return dirs

    # -- paths --------------------------------------------------------------

    def pretty_path(self, path: str) -> str:
        """$HOME -> ~, the Windows home -> %USERPROFILE%."""
        home = self.s.home
        if home is None:
            _err(f"{self.s.program}: HOME: unbound variable\n")
            raise ScriptExit(1)
        if path.startswith(home + "/"):
            return "~/" + path[len(home) + 1 :]
        win_home = self.s.win_home
        if win_home:
            if path.startswith(win_home + "/"):
                return "%USERPROFILE%/" + path[len(win_home) + 1 :]
            if path == win_home:
                return "%USERPROFILE%"
        return path

    def side_label(self, directory: str) -> str:
        """' [win]' for a dir under WIN_HOME, to tell the two passes apart."""
        win_home = self.s.win_home
        if win_home and (directory == win_home or directory.startswith(win_home + "/")):
            return " [win]"
        return ""

    @staticmethod
    def target_path(stem: str, directory: str) -> str:
        return f"{directory}/{stem}.json"

    def org_sidecar(self, stem: str, directory: str) -> str:
        return f"{directory}/.{stem}.{self.s.org}-managed.json"

    @staticmethod
    def user_sidecar(stem: str, directory: str) -> str:
        return f"{directory}/.{stem}.user-managed.json"

    @staticmethod
    def passthrough_path(stem: str, directory: str) -> str:
        return f"{directory}/.{stem}.passthrough.json"

    @staticmethod
    def history_dir_of(directory: str) -> str:
        return f"{directory}/.history"

    @staticmethod
    def history_file(stem: str, directory: str, number: str) -> str:
        return f"{directory}/.history/{stem}.json.{number}"

    def gemini_file(self, directory: str) -> str:
        return f"{directory}/{self.s.org}-managed.toml"

    def gemini_history_file(self, directory: str, number: str) -> str:
        return f"{directory}/.history/{self.s.org}-managed.toml.{number}"

    # -- lock (mkdir-based, portable) ---------------------------------------

    def acquire_lock(self) -> None:
        os.makedirs(self.s.cursor_data_home, exist_ok=True)
        tries = 0
        while True:
            try:
                os.mkdir(self.s.lock_dir)
                break
            except OSError:
                tries += 1
                if tries > LOCK_TRIES:
                    _err(
                        f"error: timed out acquiring lock at {self.s.lock_dir}\n"
                        "       remove the lockdir manually if no other run is in "
                        "progress\n"
                    )
                    raise ScriptExit(1) from None
                time.sleep(LOCK_SPIN_SECONDS)
        self.has_lock = True
        # run() releases the lock on the way out, as the bash EXIT trap did;
        # SIGTERM has to unwind to get there (Ctrl-C does already).
        signal.signal(signal.SIGTERM, _exit_on_signal)

    def release_lock(self) -> None:
        if self.has_lock:
            with contextlib.suppress(OSError):
                os.rmdir(self.s.lock_dir)
            self.has_lock = False

    # -- the meta-source ----------------------------------------------------

    def render_target_schema(self, kind: str) -> StageResult:
        return self.renders.stage(kind)

    @staticmethod
    def is_one_object(values: tuple[Json, ...] | list[Json]) -> bool:
        return len(values) == 1 and isinstance(values[0], dict)

    # -- unions and passthrough --------------------------------------------

    @staticmethod
    def _source_values(source: Source) -> list[Json]:
        return read_values(source) if isinstance(source, str) else list(source)

    def union_target_schema(self, kind: str, sources: list[Source]) -> Json:
        """Union target-schema documents; lists concatenated then `unique`d.

        Kind `permissions` is the {"permissions": {"allow", "deny"}} shape of
        the retired targets, which the cleanup unions to see what other
        sidecars still claim.
        """
        documents = [
            value for source in sources for value in self._source_values(source)
        ]
        if kind == CURSOR_IDE:
            merged: dict = {}
            for document in documents:
                for key in IDE_KEYS:
                    merged[key] = jq_unique(
                        jq_add(
                            jq_alternative(jq_index(merged, key), []),
                            jq_alternative(jq_index(document, key), []),
                        )
                    )
            return merged
        allow: list[Json] = []
        deny: list[Json] = []
        for document in documents:
            allow = jq_unique(
                jq_add(allow, jq_alternative(_permission(document, "allow"), []))
            )
            deny = jq_unique(
                jq_add(deny, jq_alternative(_permission(document, "deny"), []))
            )
        return {"permissions": {"allow": allow, "deny": deny}}

    @staticmethod
    def extract_passthrough(live: Json) -> Json:
        """The live file less the permission keys we manage."""
        if not isinstance(live, dict):
            raise JqError(f"Cannot delete fields from {jq_type(live)}")
        return {key: value for key, value in live.items() if key not in IDE_KEYS}

    # -- sidecar discovery --------------------------------------------------

    def _sidecars(self, stem: str, directory: str, skip: tuple[str, ...]) -> list[str]:
        if not is_dir(directory):
            return []
        pattern = f".{stem}.*-managed.json"
        return [
            _child_path(directory, entry.name)
            for entry in find_children(directory)
            if _is_file_or_link(entry)
            and fnmatchcase(entry.name, pattern)
            and entry.name not in skip
        ]

    def list_org_sidecars(self, stem: str, directory: str) -> list[str]:
        """Every org's sidecar, ours included; not the user-managed one.

        Enumerated from disk, so uninstall, which deletes our sidecar before
        re-rendering, drops our entries.
        """
        return self._sidecars(stem, directory, (f".{stem}.user-managed.json",))

    def list_other_org_sidecars(self, stem: str, directory: str) -> list[str]:
        return self._sidecars(
            stem,
            directory,
            (f".{stem}.{self.s.org}-managed.json", f".{stem}.user-managed.json"),
        )

    def list_consumed_sidecars(self, stem: str, directory: str) -> list[str]:
        """The sidecars the renderer reads.

        Every org's and the user-managed one (`.<stem>.*-managed.json`) plus
        the passthrough. Backups or stray files that happen to match
        `.<stem>.*.json` are not ours and explain nothing.
        """
        if not is_dir(directory):
            return []
        managed = f".{stem}.*-managed.json"
        passthrough = f".{stem}.passthrough.json"
        return [
            _child_path(directory, entry.name)
            for entry in find_children(directory)
            if _is_file_or_link(entry)
            and (
                fnmatchcase(entry.name, managed) or fnmatchcase(entry.name, passthrough)
            )
        ]

    def has_any_sidecar(self, stem: str, directory: str) -> bool:
        return bool(self.list_consumed_sidecars(stem, directory))

    # -- render pipeline ----------------------------------------------------

    def render_one_target(
        self,
        stem: str,
        directory: str,
        kind: str,
        extra: Json = None,
        exclude_ours: bool = False,
    ) -> bytes:
        """Sidecars + user-managed + passthrough -> the target file's bytes.

        extra is our meta-derived render, standing in for our sidecar (the
        dry run hasn't written it). install and dry-run pass it; uninstall,
        status and diff render only what's on disk, uninstall without ours.
        """
        sources: list[Source] = []
        if extra is not None:
            sources.append([extra])
        ours = f".{stem}.{self.s.org}-managed.json"
        for sidecar in self.list_org_sidecars(stem, directory):
            # Skip our own sidecar when the extra render supersedes it, or
            # when rendering as if uninstalled.
            if (extra is not None or exclude_ours) and os.path.basename(
                sidecar
            ) == ours:
                continue
            sources.append(sidecar)
        user_file = self.user_sidecar(stem, directory)
        if is_file(user_file):
            sources.append(user_file)

        # No sidecars and no user-managed: render an empty target-schema doc.
        merged = self.union_target_schema(kind, sources) if sources else {}

        # Layer the passthrough on top: merged wins for overlapping keys (the
        # passthrough should only carry non-permission keys).
        passthrough: list[Json] | None = None
        if self.pt_mode == DROPPED:
            passthrough = None
        elif self.pt_mode is not None:
            passthrough = list(self.pt_mode)
        else:
            path = self.passthrough_path(stem, directory)
            if is_file(path):
                passthrough = read_values(path)
        if passthrough is None:
            return dump_all([merged])
        slurped = [*passthrough, merged]
        return dump_all(
            [jq_merge(slurped[0], slurped[1] if len(slurped) > 1 else None)]
        )

    # -- user-managed sidecar promotion ------------------------------------

    def promote_user_edits(self, stem: str, directory: str, kind: str) -> bool:
        """Capture hand edits to the live file in .<stem>.user-managed.json.

        Compares the live file against an "expected without user" render.
        Also refreshes .<stem>.passthrough.json from the non-permission keys
        the live file holds now.
        """
        live = self.target_path(stem, directory)
        self.pt_mode = None
        if not is_file(live):
            return True

        # 1) Refresh the passthrough sidecar from live (idempotent).
        pt = self.passthrough_path(stem, directory)
        try:
            live_values = read_values(live)
            new_pt_values = [self.extract_passthrough(value) for value in live_values]
        except JqError as error:
            error.report()
            new_pt_values = []
        new_pt = dump_all(new_pt_values)
        if not new_pt:
            _err(f"error: could not read {self.pretty_path(live)}; left untouched.\n")
            return False

        is_empty = len(new_pt_values) == 1 and not (
            isinstance(new_pt_values[0], dict) and new_pt_values[0]
        )
        should_write_pt = False
        if is_empty:
            # The live file (already validated) holds nothing unmanaged, so a
            # passthrough from an earlier run is stale: drop it, or a setting
            # the engineer removed (say defaultMode: bypassPermissions) comes
            # back.
            if is_file(pt):
                if self.is_dry_run:
                    self.pt_mode = DROPPED  # preview as if it were gone
                else:
                    try:
                        rm_f(pt)
                    except OSError as error:
                        _os_error(error)
                        return False
        elif not is_file(pt) or not same_bytes(new_pt, pt):
            should_write_pt = True
            if self.is_dry_run:
                self.pt_mode = new_pt_values  # preview what install would write
        if should_write_pt and not self.is_dry_run and not atomic_write(pt, new_pt):
            return False

        # 2) What live would be without user-managed entries. The baseline is
        # what this org rendered last time (its sidecar on disk), so an entry
        # removed from the meta is not mistaken for a user edit. Only on first
        # install, with no sidecar yet, does the meta render stand in.
        our_sidecar = self.org_sidecar(stem, directory)
        baseline: Source
        if is_file(our_sidecar):
            baseline = our_sidecar
        else:
            render = self.render_target_schema(kind)
            if render.has_failed or not self.is_one_object(render.values):
                if render.has_failed:
                    self.renders.replay(kind)
                _err(
                    f"error: rendering {self.pretty_path(self.s.src)} failed; "
                    f"{self.pretty_path(live)} left untouched.\n"
                )
                return False
            baseline = [render.values[0]]
        try:
            expected = self.union_target_schema(
                kind, [baseline, *self.list_other_org_sidecars(stem, directory)]
            )
        except JqError as error:
            error.report()
            _err(
                f"error: could not merge sidecars for {self.pretty_path(live)}; left "
                "untouched.\n"
            )
            return False

        # 3) Diff live against expected; merge new entries into user sidecar.
        user_file = self.user_sidecar(stem, directory)
        try:
            user_in = read_values(user_file) if is_file(user_file) else [{}]
            user_out = self._user_edits([*live_values, expected, *user_in])
        except JqError as error:
            error.report()
            _err(
                f"error: could not compute user edits for {self.pretty_path(live)}; "
                "left untouched.\n"
            )
            return False

        # 4) Persist the user sidecar iff it has any content.
        lists = [user_out.get(key) for key in IDE_KEYS]
        total = sum(jq_length(jq_alternative(entries, [])) for entries in lists)
        if total == 0 or self.is_dry_run:
            return True
        data = dump_all([user_out])
        if is_file(user_file) and same_bytes(data, user_file):
            return True
        if not atomic_write(user_file, data):
            _err(
                f"error: could not write {self.pretty_path(user_file)}; left "
                "untouched.\n"
            )
            return False
        return True

    @staticmethod
    def _user_edits(slurped: list[Json]) -> Json:
        """Entries in live but not expected, added to the user sidecar's."""
        live, expected, user = ([*slurped, None, None, None])[:3]

        def collect(key: str) -> list[Json]:
            added = jq_subtract(
                jq_alternative(jq_index(live, key), []),
                jq_alternative(jq_index(expected, key), []),
            )
            return jq_unique(jq_add(jq_alternative(jq_index(user, key), []), added))

        edits = {key: collect(key) for key in IDE_KEYS}
        return {key: value for key, value in edits.items() if jq_length(value) > 0}

    # -- history rotation (.history/<file>.N, unbounded, per-file) ---------

    def _rotate(self, live: str, directory: str, base: str) -> None:
        """Move each .history/<base>.N up one, then back live up as .1."""
        if not is_file(live):
            return  # nothing to back up (first install)
        hist = self.history_dir_of(directory)
        os.makedirs(hist, exist_ok=True)

        highest = 0
        pattern = f"{base}.[0-9]*"
        for entry in find_children(hist):
            if not (_is_regular(entry) and fnmatchcase(entry.name, pattern)):
                continue
            suffix = entry.name.rsplit(".", 1)[1]
            if suffix and all(char in "0123456789" for char in suffix):
                highest = max(highest, int(suffix))

        for number in range(highest, 0, -1):
            source = f"{hist}/{base}.{number}"
            target = f"{hist}/{base}.{number + 1}"
            # A link at the destination would take the backup into its target.
            if is_file(source):
                if is_link(target):
                    rm_f(target)
                shutil.move(source, target)

        # Every regular .N moved up, so whatever still sits at .1 (a symlink,
        # a dangling link) is not a backup: replace it, not write through it.
        rm_f(f"{hist}/{base}.1")
        copy_file(live, f"{hist}/{base}.1")

    def rotate_history(self, stem: str, directory: str) -> None:
        self._rotate(self.target_path(stem, directory), directory, f"{stem}.json")

    def rotate_gemini_history(self, directory: str) -> None:
        self.rotate_named_history(directory, f"{self.s.org}-managed.toml")

    def rotate_named_history(self, directory: str, base: str) -> None:
        """Rotate .history/<base>.N and back up <dir>/<base> as .1.

        For the TOML files: Gemini's <org>-managed.toml, grok's
        managed_config.toml.
        """
        self._rotate(f"{directory}/{base}", directory, base)

    # -- first-install conflict guardrail ----------------------------------

    def guardrail_first_install(self, stem: str, directory: str) -> bool:
        """Refuse a live file with history that no sidecar explains.

        If .history/<stem>.json.1 exists but no sidecar does, somebody else
        has been managing this file (or the engineer pre-seeded .history/ by
        hand): warn and abort rather than silently overwrite it. History
        alone does not count: uninstall keeps .history/, and orgs share it.
        """
        first = self.history_file(stem, directory, "1")
        live = self.target_path(stem, directory)
        if (
            is_file(first)
            and is_file(live)
            and not self.has_any_sidecar(stem, directory)
        ):
            _err(
                f"error: {self.pretty_path(live)} exists with history "
                f"{self.pretty_path(first)} but no sidecar explains it.\n"
                "       refusing to overwrite a live file we did not install "
                "previously.\n"
                f"       to proceed: remove {self.pretty_path(first)} and re-run, or "
                "restore the previous\n"
                "       file with `make restore-allowlists N=1`.\n"
            )
            self.is_aborted = True
            return False
        return True

    # -- input validation: nothing is written unless everything parses -----

    def validate_meta(self) -> bool:
        """The meta must render for every target before any target is written.

        So a meta one target rejects leaves the others as they were. It must
        also render as Claude Code's managed settings (agents/org/render.sh),
        which stop on a malformed mcp entry the desktop form passes through.
        """
        src = self.pretty_path(self.s.src)
        checks = [
            (
                "check",
                f"error: {src} is not in the allowlist format "
                "(agents/allowlists/README.md); nothing was written.\n",
            ),
            (
                CURSOR_IDE,
                f"error: rendering {src} for {CURSOR_IDE} failed; nothing was "
                "written.\n",
            ),
            (
                "grok",
                f"error: {src} does not render as grok rules; nothing was written.\n",
            ),
            (
                "claude",
                f"error: {src} does not render as the Claude Code managed settings; "
                "nothing was written.\n",
            ),
        ]
        for name, message in checks:
            if self.renders.stage(name).has_failed:
                self.renders.replay(name)
                _err(message)
                self.is_aborted = True
                return False
        return True

    def validate_inputs(self) -> bool:
        bad = False
        for stem, directory, kind in (
            self.all_targets() + self.retired_cleanup_targets()
        ):
            if not is_dir(directory):
                continue
            live = self.target_path(stem, directory)
            files = ([live] if is_file(live) else []) + self.list_consumed_sidecars(
                stem, directory
            )
            for path in files:
                pretty = self.pretty_path(path)
                if not is_nonempty(path):
                    _err(
                        f"error: {pretty} is empty (0 bytes); nothing was written.\n"
                        "       delete it, or restore the last good copy with "
                        "`make restore-allowlists N=1`.\n"
                    )
                    bad = True
                    continue
                try:
                    values = read_values(path)
                except JqError:
                    _err(f"error: {pretty} is not valid JSON; nothing was written.\n")
                    _flush_stdout()
                    subprocess.run(
                        [_jq_binary(), "empty", path],
                        stdout=sys.stderr.buffer,
                        check=False,
                    )
                    bad = True
                    continue
                if not self.is_one_object(values):
                    _err(
                        f"error: {pretty} must hold exactly one JSON object; nothing "
                        "was written.\n"
                    )
                    bad = True
                elif path == live and self._has_bad_shape(kind, values[0]):
                    _err(
                        f"error: {pretty} has a permission list that is not an array; "
                        "nothing was written.\n"
                    )
                    bad = True
        if bad:
            self.is_aborted = True
            return False
        return True

    @staticmethod
    def _has_bad_shape(kind: str, live: dict) -> bool:
        def is_bad_list(value: Json) -> bool:
            return value is not None and not isinstance(value, list)

        if kind == CURSOR_IDE:
            return any(is_bad_list(live.get(key)) for key in IDE_KEYS)
        permissions = live.get("permissions")
        if permissions is not None and not isinstance(permissions, dict):
            return True
        if isinstance(permissions, dict):
            return is_bad_list(permissions.get("allow")) or is_bad_list(
                permissions.get("deny")
            )
        return False

    # -- foreign files in .history/ (read-only; informational) -------------

    def note_foreign_history_files(self, directory: str) -> None:
        hist = self.history_dir_of(directory)
        if not is_dir(hist):
            return
        patterns = [f"{stem}.json.[0-9]*" for stem in self.stems_in_dir(directory)]
        for entry in find_children(hist):
            if not _is_regular(entry):
                continue
            if not any(fnmatchcase(entry.name, pattern) for pattern in patterns):
                self.notes.append(
                    f"foreign file in {self.pretty_path(hist)}: {entry.name}"
                )

    # -- per-target install / uninstall / dry-run --------------------------

    def write_org_sidecar(self, sidecar: str, render: bytes) -> bool:
        if self.is_dry_run:
            return True
        if not is_file(sidecar) or not same_bytes(render, sidecar):
            return atomic_write(sidecar, render)
        return True

    def apply_one_target(self, stem: str, directory: str, kind: str) -> bool:
        live = self.target_path(stem, directory)
        pretty = self.pretty_path(live)
        label = self.side_label(directory)

        if not self.guardrail_first_install(stem, directory):
            return False

        # Render from the meta first: nothing, promotion included, may write
        # before this passes.
        render = self.render_target_schema(kind)
        if render.has_failed or not self.is_one_object(render.values):
            if render.has_failed:
                self.renders.replay(kind)
            _err(
                f"error: rendering {pretty} from {self.pretty_path(self.s.src)} "
                "failed; "
                f"{pretty} left untouched.\n"
            )
            return False
        our_render = render.values[0]
        our_render_bytes = dump_all([our_render])

        # Promote user manual edits before re-rendering.
        if not self.promote_user_edits(stem, directory, kind):
            return False

        sidecar = self.org_sidecar(stem, directory)

        # The full union for the live file; our_render stands in for our
        # sidecar so dry-run sees our contribution before it's on disk.
        try:
            proposed = self.render_one_target(stem, directory, kind, extra=our_render)
        except JqError as error:
            error.report()
            proposed = b""
        self.pt_mode = None
        if not proposed:
            _err(f"error: merging {pretty} failed; left untouched.\n")
            return False

        if is_file(live) and same_bytes(proposed, live):
            if not self.write_org_sidecar(sidecar, our_render_bytes):
                _err(
                    f"error: could not update sidecar {self.pretty_path(sidecar)}; "
                    "rerun install.\n"
                )
                return False
            _say(f"{_pad(pretty)} = no change (idempotent){label}\n")
            return True

        if self.is_dry_run:
            verb = "~ would re-render" if is_file(live) else "+ would create"
            _say(f"{_pad(pretty)} {verb} ({len(proposed)} bytes){label}\n")
            return True

        # A failed backup or write returns before the sidecar moves, so the
        # baseline still describes what the live file holds.
        try:
            if is_file(live):
                self.rotate_history(stem, directory)
            is_written = atomic_write(live, proposed)
        except OSError as error:
            _os_error(error)
            is_written = False
        if not is_written:
            _err(f"error: could not write {pretty}; sidecar not updated.\n")
            return False
        # The sidecar is the next run's baseline for "what we rendered":
        # record it only once the live file it describes is in place.
        if not self.write_org_sidecar(sidecar, our_render_bytes):
            _err(
                f"error: wrote {pretty} but not its sidecar "
                f"{self.pretty_path(sidecar)}; rerun install.\n"
            )
            return False
        if is_file(live):
            _say(f"{_pad(pretty)} + wrote ({file_size(live)} bytes){label}\n")
        return True

    def remove_one_target(self, stem: str, directory: str, kind: str) -> None:
        live = self.target_path(stem, directory)
        pretty = self.pretty_path(live)
        sidecar = self.org_sidecar(stem, directory)
        label = self.side_label(directory)

        if not is_file(sidecar) and not is_file(live):
            _say(f"{_pad(pretty)} = nothing to remove{label}\n")
            return

        # Promote any pending user edits before we drop our sidecar.
        if not self.promote_user_edits(stem, directory, kind):
            raise ScriptExit(1)

        if is_file(sidecar):
            sidecar_pretty = self.pretty_path(sidecar)
            if self.is_dry_run:
                _say(f"{_pad(pretty)} - would remove sidecar {sidecar_pretty}{label}\n")
            else:
                rm_f(sidecar)
                _say(f"{_pad(pretty)} - removed sidecar {sidecar_pretty}{label}\n")

        # Re-render without our sidecar. When nothing else feeds this file and
        # the render has no entries left, the file only ever held our
        # contribution: remove it, so uninstall leaves no empty files behind.
        proposed = self.render_one_target(stem, directory, kind, exclude_ours=True)

        if (
            is_file(live)
            and not self.has_any_sidecar(stem, directory)
            and not any(
                has_scalars(value) for value in parse_stream(proposed.decode("utf-8"))
            )
        ):
            if self.is_dry_run:
                _say(
                    f"{_pad(pretty)} - would remove (only held {self.s.org} "
                    f"entries){label}\n"
                )
                return
            self.rotate_history(stem, directory)
            rm_f(live)
            _say(f"{_pad(pretty)} - removed (only held {self.s.org} entries){label}\n")
            return

        if is_file(live) and same_bytes(proposed, live):
            return

        if self.is_dry_run:
            _say(f"{_pad(pretty)} ~ would re-render without {self.s.org}{label}\n")
            return

        if is_file(live):
            self.rotate_history(stem, directory)
        if not atomic_write(live, proposed):
            raise ScriptExit(1)
        _say(f"{_pad(pretty)} ~ re-rendered without {self.s.org}{label}\n")

    # -- status / diff / restore / clean -----------------------------------

    def status_one_target(self, stem: str, directory: str, kind: str) -> None:
        live = self.target_path(stem, directory)
        pretty = self.pretty_path(live)
        sidecar = self.org_sidecar(stem, directory)
        label = self.side_label(directory)

        if not is_file(live):
            _say(f"{_pad(pretty)} -- not installed{label}\n")
            return

        proposed = self.render_one_target(stem, directory, kind)
        size = file_size(live)
        counts = []
        for value in read_values(live):
            lists = [jq_index(value, key) for key in IDE_KEYS]
            counts.append(str(sum(jq_length(jq_alternative(x, [])) for x in lists)))
        entries = "\n".join(counts)
        marker = "OK current" if same_bytes(proposed, live) else "~ drift"
        sidecar_note = f" ({self.s.org} sidecar present)" if is_file(sidecar) else ""
        _say(
            f"{_pad(pretty)} {marker} ({size} bytes, {entries} "
            f"entries){sidecar_note}{label}\n"
        )

    def diff_one_target(self, stem: str, directory: str, kind: str) -> None:
        live = self.target_path(stem, directory)
        pretty = self.pretty_path(live)
        label = self.side_label(directory)

        proposed = self.render_one_target(stem, directory, kind)
        if not is_file(live):
            _say(f"{_pad(pretty)} + would create ({len(proposed)} bytes){label}\n")
            return
        if same_bytes(proposed, live):
            _say(f"{_pad(pretty)} = match{label}\n")
            return
        _say(f"{pretty} ~ differs:{label}\n")
        diff_u(live, proposed)

    def restore_one_target(self, stem: str, directory: str, number: str) -> None:
        live = self.target_path(stem, directory)
        pretty = self.pretty_path(live)
        source = self.history_file(stem, directory, number)
        label = self.side_label(directory)

        if not is_file(source):
            _say(
                f"{_pad(pretty)} ! .history/{stem}.json.{number} not found; "
                f"skipping{label}\n"
            )
            return
        self._restore(live, source, label, lambda: self.rotate_history(stem, directory))

    def _restore(
        self, live: str, source: str, label: str, rotate: Callable[[], None]
    ) -> None:
        pretty = self.pretty_path(live)
        if self.is_dry_run:
            _say(
                f"{_pad(pretty)} ~ would restore from "
                f"{self.pretty_path(source)}{label}\n"
            )
            return
        # Snapshot the source before rotating: rotation shifts .N to .N+1,
        # which moves other content to the source's path.
        snapshot = read_bytes(source)
        if snapshot is None:
            raise OSError(f"cannot read {source}")
        # Rotate the current live first, so the restore itself is reversible.
        if is_file(live):
            rotate()
        if not atomic_write(live, snapshot):
            raise ScriptExit(1)
        _say(f"{_pad(pretty)} + restored from {self.pretty_path(source)}{label}\n")

    def clean_one_dir(self, directory: str) -> None:
        hist = self.history_dir_of(directory)
        if not is_dir(hist):
            return
        pretty = self.pretty_path(hist)
        if self.is_dry_run:
            _say(f"{_pad(pretty)} - would remove .history/\n")
            return
        remove_tree(hist)
        _say(f"{_pad(pretty)} - removed .history/\n")
        # A dir we created only for rendered files (~/.gemini/policies, a
        # ~/.grok that grok itself never used) goes too, when it is empty.
        if directory.endswith("/policies"):
            for empty_dir in (directory, os.path.dirname(directory) or "."):
                with contextlib.suppress(OSError):
                    os.rmdir(empty_dir)
        elif directory in (self.s.grok_data_home, self.s.win_grok_data_home):
            with contextlib.suppress(OSError):
                os.rmdir(directory)

    def dir_has_other_org_sidecars(self, directory: str) -> bool:
        """True when some other org's sidecar still manages a target here."""
        return any(
            self.list_other_org_sidecars(stem, directory)
            for stem in [*self.stems_in_dir(directory), GROK_STEM]
            if stem
        )

    def maybe_remove_history_on_uninstall(self) -> None:
        """After a successful uninstall, offer to remove .history/ (default keep).

        REMOVE_HISTORY skips the prompt. Unset, the prompt goes to the
        controlling terminal (/dev/tty), not stdout/stderr, so it shows even
        when make buffers or redirects the recipe's streams. With no usable
        terminal the prompt is skipped and .history/ is kept.
        """
        seen: set[str] = set()
        dirs = []
        candidates = [directory for _, directory, _ in self.all_targets()]
        candidates += self.gemini_dirs() + self.grok_dirs() + self.retired_dirs()
        for directory in candidates:
            if directory in seen:
                continue
            seen.add(directory)
            if is_dir(self.history_dir_of(directory)):
                dirs.append(directory)
        if not dirs:
            return

        answer = self.s.remove_history
        if answer in ("1", "y", "Y", "yes", "YES"):
            decision = "remove"
        elif answer in ("0", "n", "N", "no", "NO"):
            decision = "keep"
        elif os.access("/dev/tty", os.R_OK) and os.access("/dev/tty", os.W_OK):
            decision = self._ask_on_tty(dirs)
        else:
            decision = "keep"

        if decision == "remove":
            for directory in dirs:
                self.clean_one_dir(directory)
        else:
            _say(f"{_pad('(uninstall)')} = kept .history/ (backups preserved)\n")

    def _ask_on_tty(self, dirs: list[str]) -> str:
        lines = ["\nUninstall complete. Backup history still exists in:\n"]
        lines += [f"  {self.pretty_path(self.history_dir_of(d))}\n" for d in dirs]
        lines += [
            f"warning: {self.pretty_path(self.history_dir_of(d))} also holds backups "
            "for other installers; removing it discards those too.\n"
            for d in dirs
            if self.dir_has_other_org_sidecars(d)
        ]
        try:
            with open("/dev/tty", "wb") as tty:
                tty.write(_encode("".join(lines)))
        except OSError as error:
            _err(f"{self.s.program}: /dev/tty: {error.strerror}\n")
            raise ScriptExit(1) from error
        reply = ""
        try:
            with open("/dev/tty", "rb+", buffering=0) as tty:
                tty.write(b"Remove backup history (.history/)? [y/N] ")
                line = b""
                while not line.endswith(b"\n"):
                    char = tty.read(1)
                    if not char:
                        line = b""
                        break
                    line += char
                reply = line.decode("utf-8", "replace").strip(" \t\n")
        except OSError:
            reply = ""
        return "remove" if reply in ("y", "Y", "yes", "YES") else "keep"

    # -- Retired targets: clear what earlier versions wrote ----------------
    # Earlier versions rendered the allowlist into files this one no longer
    # writes (retired_targets): each Claude config dir's settings.json, now
    # org managed settings, and ~/.cursor/cli-config.json, the legacy Cursor
    # CLI. Install and uninstall take this $ORG's entries back out of every
    # retired target that still has our .<stem>.<org>-managed.json:
    #   - the sidecar is the baseline: an entry in it leaves the file unless
    #     another org's sidecar or the user-managed one also holds it;
    #   - everything else in the file stays, in its order: the user's own
    #     entries (promoted or not), other orgs' entries, every other key;
    #   - the sidecar goes. Once no other org's sidecar for that file is left,
    #     so do the user-managed and passthrough ones, which only fed the
    #     render, and a permission list (or permissions object) the cleanup
    #     emptied.
    # The file is backed up to .history/ before it changes. With no sidecar
    # of ours a target is left alone, so a second run is a no-op.

    def retired_strip(
        self, stem: str, directory: str, is_alone: bool
    ) -> tuple[int, list[Json]]:
        """<stem>.json without this $ORG's entries, and how many that removes.

        is_alone is true when no other org's sidecar for it is left.
        """
        live = self.target_path(stem, directory)
        ours = self.org_sidecar(stem, directory)
        claimed: list[Source] = list(self.list_other_org_sidecars(stem, directory))
        user_file = self.user_sidecar(stem, directory)
        if is_file(user_file):
            claimed.append(user_file)
        if claimed:
            keep = self.union_target_schema(PERMISSIONS, claimed)
        else:
            keep = {"permissions": {"allow": [], "deny": []}}
        ours_values = read_values(ours)
        live_values = read_values(live)
        ours_first = ours_values[0] if ours_values else None
        stripped = [
            _strip_ours(value, ours_first, keep, is_alone) for value in live_values
        ]

        def count(document: Json, name: str) -> Json:
            found = jq_try_index(jq_index(document, "permissions"), name)
            return sum(jq_length(jq_alternative(value, [])) for value in found)

        before = live_values[0] if live_values else None
        after = stripped[0] if stripped else None
        removed = (count(before, "allow") - count(after, "allow")) + (
            count(before, "deny") - count(after, "deny")
        )
        return int(removed), stripped

    @staticmethod
    def retired_feed_sidecars(stem: str, directory: str) -> list[str]:
        """The user-managed and passthrough sidecars for stem in directory.

        They only fed the render, so they go with ours once no other org's
        sidecar is left.
        """
        paths = [
            Installer.user_sidecar(stem, directory),
            Installer.passthrough_path(stem, directory),
        ]
        return [path for path in paths if exists(path) or is_link(path)]

    def clear_retired(self, stem: str, directory: str, why: str) -> bool:
        live = self.target_path(stem, directory)
        ours = self.org_sidecar(stem, directory)
        pretty = self.pretty_path(live)
        label = self.side_label(directory)
        org = self.s.org
        if not is_file(ours):
            return True
        is_alone = not self.list_other_org_sidecars(stem, directory)
        # With no live file, the user-managed sidecar is the only copy of
        # the user's own entries: keep it, and the passthrough with it.
        should_keep_feed = is_alone and not is_file(live)

        removed = 0
        stripped: list[Json] = []
        should_drop_file = False
        if is_file(live):
            try:
                removed, stripped = self.retired_strip(stem, directory, is_alone)
            except JqError as error:
                error.report()
                _err(
                    f"error: could not compute {pretty} without {org} entries; left "
                    "untouched.\n"
                )
                return False
            should_drop_file = (
                is_alone
                and removed > 0
                and bool(stripped)
                and jq_equal(stripped[-1], {})
            )

        if self.is_dry_run:
            if should_drop_file:
                _say(
                    f"{_pad(pretty)} - would remove (only held {org} entries){label}\n"
                )
            elif removed > 0:
                _say(
                    f"{_pad(pretty)} - would remove {removed} {org} entries "
                    f"({why}){label}\n"
                )
            _say(
                f"{_pad(pretty)} - would remove sidecar "
                f"{self.pretty_path(ours)}{label}\n"
            )
            if is_alone and not should_keep_feed:
                for path in self.retired_feed_sidecars(stem, directory):
                    _say(
                        f"{_pad(pretty)} - would remove sidecar "
                        f"{self.pretty_path(path)}{label}\n"
                    )
            return True

        # The live file changes before the sidecar goes, so a failed write
        # leaves the baseline for the next run.
        if should_drop_file:
            try:
                self.rotate_history(stem, directory)
                rm_f(live)
            except OSError as error:
                _os_error(error)
                _err(
                    f"error: could not remove {pretty}; sidecar kept, rerun install.\n"
                )
                return False
            _say(f"{_pad(pretty)} - removed (only held {org} entries){label}\n")
        elif removed > 0:
            try:
                self.rotate_history(stem, directory)
                is_written = atomic_write(live, dump_all(stripped, sort_keys=False))
            except OSError as error:
                _os_error(error)
                is_written = False
            if not is_written:
                _err(f"error: could not write {pretty}; sidecar kept, rerun install.\n")
                return False
            _say(f"{_pad(pretty)} - removed {removed} {org} entries ({why}){label}\n")

        try:
            rm_f(ours)
        except OSError as error:
            _os_error(error)
            return False
        _say(f"{_pad(pretty)} - removed sidecar {self.pretty_path(ours)}{label}\n")
        if should_keep_feed:
            for path in self.retired_feed_sidecars(stem, directory):
                _say(
                    f"{_pad(pretty)} = kept {self.pretty_path(path)} (no "
                    f"{stem}.json: "
                    f"the only copy of your own entries){label}\n"
                )
        elif is_alone:
            for path in self.retired_feed_sidecars(stem, directory):
                try:
                    rm_f(path)
                except OSError as error:
                    _os_error(error)
                    return False
                _say(
                    f"{_pad(pretty)} - removed sidecar "
                    f"{self.pretty_path(path)}{label}\n"
                )
        return True

    def status_retired(self, stem: str, directory: str) -> None:
        if is_file(self.org_sidecar(stem, directory)):
            live = self.pretty_path(self.target_path(stem, directory))
            _say(
                f"{_pad(live)} ~ still holds {self.s.org} entries; "
                f"make install removes them{self.side_label(directory)}\n"
            )

    def diff_retired(self, stem: str, directory: str) -> None:
        live = self.target_path(stem, directory)
        ours = self.org_sidecar(stem, directory)
        pretty = self.pretty_path(live)
        label = self.side_label(directory)
        org = self.s.org
        if not is_file(ours):
            return
        is_alone = not self.list_other_org_sidecars(stem, directory)
        if not is_file(live):
            _say(f"{pretty} ~ no file; {org} sidecar to remove:{label}\n")
            _say(f"  {self.pretty_path(ours)}\n")
            return
        try:
            removed, stripped = self.retired_strip(stem, directory, is_alone)
        except JqError as error:
            error.report()
            _say(
                f"{pretty} ! cannot compute the {org} cleanup (does it parse?); "
                f"install will stop here{label}\n"
            )
            return
        if removed > 0:
            _say(f"{pretty} ~ differs ({org} entries to remove):{label}\n")
            diff_u(live, dump_all(stripped, sort_keys=False))
        else:
            _say(f"{pretty} ~ no {org} entries left; sidecars to remove:{label}\n")
            _say(f"  {self.pretty_path(ours)}\n")
            if is_alone:
                for path in self.retired_feed_sidecars(stem, directory):
                    _say(f"  {self.pretty_path(path)}\n")

    # -- Gemini Policy Engine (TOML) ---------------------------------------
    # Separate, simpler pipeline from the JSON targets: no sidecars, no union,
    # no user-edit promotion, no passthrough. Each installer owns one
    # <org>-managed.toml; the Policy Engine combines every *.toml in the dir,
    # so coexistence is free.

    def render_gemini_toml(self) -> bytes:
        """The managed .toml; sorted and deduped, so re-renders are identical."""
        header = (
            f"# Gemini CLI Policy Engine rules managed by the {self.s.org} allowlists "
            "installer.\n"
            f"# Generated from {self.pretty_path(self.s.src)}; edits here are "
            "overwritten on re-render.\n"
            "# Regenerate with the agents Makefile: make install-allowlists\n"
            "# Other *.toml files in this directory are never read or modified.\n"
        )
        rules = []
        for name in ("gemini_allow", "gemini_deny"):
            stage = self.renders.stage(name)
            if stage.has_failed:
                raise ScriptExit(self.renders.replay(name))
            rules += [f"{rule}\n" for rule in stage.values]
        return _encode(header + "".join(rules))

    def apply_gemini_target(self, directory: str) -> None:
        live = self.gemini_file(directory)
        pretty = self.pretty_path(live)
        label = self.side_label(directory)

        proposed = self.render_gemini_toml()
        if is_file(live) and same_bytes(proposed, live):
            _say(f"{_pad(pretty)} = no change (idempotent){label}\n")
            return
        if self.is_dry_run:
            verb = "~ would re-render" if is_file(live) else "+ would create"
            _say(f"{_pad(pretty)} {verb} ({len(proposed)} bytes){label}\n")
            return
        if is_file(live):
            self.rotate_gemini_history(directory)
        if not atomic_write(live, proposed):
            raise ScriptExit(1)
        _say(f"{_pad(pretty)} + wrote ({file_size(live)} bytes){label}\n")

    def remove_gemini_target(self, directory: str) -> None:
        """Rotate the managed file into .history/, then remove it.

        Nothing to re-render: other installers' *.toml files are independent.
        """
        live = self.gemini_file(directory)
        pretty = self.pretty_path(live)
        label = self.side_label(directory)
        if not is_file(live):
            _say(f"{_pad(pretty)} = nothing to remove{label}\n")
            return
        if self.is_dry_run:
            _say(f"{_pad(pretty)} - would remove managed policy{label}\n")
            return
        self.rotate_gemini_history(directory)
        rm_f(live)
        with contextlib.suppress(OSError):
            os.rmdir(_dirname(live))
        _say(f"{_pad(pretty)} - removed managed policy{label}\n")

    def status_gemini_target(self, directory: str) -> None:
        live = self.gemini_file(directory)
        pretty = self.pretty_path(live)
        label = self.side_label(directory)
        if not is_file(live):
            _say(f"{_pad(pretty)} -- not installed{label}\n")
            return
        proposed = self.render_gemini_toml()
        data = read_bytes(live) or b""
        rules = sum(1 for line in data.split(b"\n") if line.startswith(b"[[rule]]"))
        marker = "OK current" if data == proposed else "~ drift"
        _say(f"{_pad(pretty)} {marker} ({len(data)} bytes, {rules} rules){label}\n")

    def diff_gemini_target(self, directory: str) -> None:
        live = self.gemini_file(directory)
        pretty = self.pretty_path(live)
        label = self.side_label(directory)
        proposed = self.render_gemini_toml()
        if not is_file(live):
            _say(f"{_pad(pretty)} + would create ({len(proposed)} bytes){label}\n")
            return
        if same_bytes(proposed, live):
            _say(f"{_pad(pretty)} = match{label}\n")
            return
        _say(f"{pretty} ~ differs:{label}\n")
        diff_u(live, proposed)

    def restore_gemini_target(self, directory: str, number: str) -> None:
        live = self.gemini_file(directory)
        pretty = self.pretty_path(live)
        source = self.gemini_history_file(directory, number)
        label = self.side_label(directory)
        if not is_file(source):
            base = f"{self.s.org}-managed.toml"
            _say(
                f"{_pad(pretty)} ! .history/{base}.{number} not found; "
                f"skipping{label}\n"
            )
            return
        self._restore(
            live, source, label, lambda: self.rotate_gemini_history(directory)
        )

    # -- Grok Build TUI (`grok`): ~/.grok/managed_config.toml --------------
    # grok reads ~/.grok/managed_config.toml as the per-user managed layer,
    # below the user's own config.toml, which this installer never touches.
    # The managed file is ours outright (it starts with GROK_HEADER), rendered
    # from every org's sidecar beside it (.managed_config.<org>-managed.json,
    # {allow, deny} lists from grok_rules in allowlist.jq), so two installers
    # share it. There is no user-edit promotion and no passthrough: the user's
    # own rules belong in config.toml. A managed_config.toml without our
    # header (written by hand, or pushed by an admin) is left untouched and
    # reported as a conflict.
    #
    # The same file sets [compat.cursor] hooks = false: grok also scans
    # Cursor's hooks.json, and the desktop deny hook there speaks Cursor's hook
    # format, which grok answers by failing open. grok enforces the deny list
    # itself.

    @staticmethod
    def grok_file(directory: str) -> str:
        return f"{directory}/{GROK_STEM}.toml"

    def grok_is_foreign(self, directory: str) -> bool:
        """True when directory holds a managed_config.toml we didn't write."""
        live = self.grok_file(directory)
        if not is_file(live):
            return False
        data = read_bytes(live)
        first = b"" if data is None else data.split(b"\n", 1)[0]
        return first != _encode(GROK_HEADER)

    def grok_ours(self) -> list[Json]:
        """`jq -S grok_rules` on the meta: the {allow, deny} we contribute."""
        stage = self.renders.stage("grok")
        return [] if stage.has_failed else list(stage.values)

    def grok_inputs(
        self, directory: str, ours: list[Json] | None, without_ours: bool = False
    ) -> list[tuple[str, Source]]:
        """The (org, sidecar) pairs that feed the render of directory.

        Every org's on disk, with ours swapped for the values in ours when
        given (install, dry-run) or left out when without_ours (uninstall).
        """
        inputs: list[tuple[str, Source]] = []
        for path in self.list_org_sidecars(GROK_STEM, directory):
            org = os.path.basename(path)
            org = org.removeprefix(f".{GROK_STEM}.").removesuffix("-managed.json")
            if (ours is not None or without_ours) and org == self.s.org:
                continue
            inputs.append((org, path))
        if ours is not None:
            inputs.append((self.s.org, ours))
        return inputs

    def render_grok_toml(self, orgs: str, sources: list[Source]) -> bytes:
        """The TOML from the {allow, deny} sidecars, in any order."""
        documents = [
            value for source in sources for value in self._source_values(source)
        ]

        def merged(name: str) -> list[Json]:
            found = None
            for document in documents:
                found = jq_add(found, jq_alternative(jq_index(document, name), []))
            return jq_unique(jq_alternative(found, []))

        def array(name: str, items: list[Json]) -> str:
            if not items:
                return f"{name} = []"
            rows = "\n".join(
                "  " + jq_dump(item, sort_keys=False, compact=True) + ","
                for item in items
            )
            return f"{name} = [\n{rows}\n]"

        allow = merged("allow")
        deny = merged("deny")
        text = (
            f"{GROK_HEADER}\n"
            f"# Orgs: {orgs}. Generated from the .{GROK_STEM}.<org>-managed.json "
            "sidecars here;\n"
            "# edits are overwritten. Put your own settings in config.toml, which\n"
            "# grok reads after this file. Regenerate with: make install-allowlists\n"
            "\n[permission]\n"
            + array("allow", allow)
            + "\n"
            + array("deny", deny)
            + "\n"
            + "\n[compat.cursor]\n"
            "# Turns off every Cursor-format hooks.json in grok, user and project\n"
            "# alike: the desktop deny hook in ~/.cursor/hooks.json fails open under\n"
            "# grok, which enforces the deny list above itself. Hooks meant for grok\n"
            "# go in ~/.grok/hooks/ or a repo .grok/hooks/ dir.\n"
            "hooks = false\n"
        )
        return _encode(text)

    def grok_propose(
        self, directory: str, ours: list[Json] | None, without_ours: bool = False
    ) -> tuple[int, bytes]:
        """The proposed managed_config.toml for directory, with a status.

        0 with the bytes; 3 when no sidecar is left (nothing to render); 1 when
        the render itself fails, so a caller never mistakes a failure for
        "remove it".
        """
        inputs = self.grok_inputs(directory, ours, without_ours)
        if not inputs:
            return 3, b""
        # The orgs, sorted and joined as `sort -u | paste -s -d, | sed 's/,/, /g'`.
        orgs = ",".join(sorted({org for org, _ in inputs})).replace(",", ", ")
        try:
            return 0, self.render_grok_toml(orgs, [source for _, source in inputs])
        except JqError as error:
            error.report()
            return 1, b""

    def apply_grok_target(self, directory: str) -> bool:
        live = self.grok_file(directory)
        pretty = self.pretty_path(live)
        label = self.side_label(directory)
        sidecar = self.org_sidecar(GROK_STEM, directory)

        if self.grok_is_foreign(directory):
            self.conflicts.append(
                f"{pretty} was not written by this installer; grok rules not "
                f"installed there{label}"
            )
            return True

        if self.renders.stage("grok").has_failed:
            self.renders.replay("grok")
            _err(f"error: rendering {pretty} failed; left untouched.\n")
            return False
        ours = self.grok_ours()
        ours_bytes = dump_all(ours)
        status, proposed = self.grok_propose(directory, ours)
        if status != 0:
            _err(f"error: rendering {pretty} failed; left untouched.\n")
            return False

        if is_file(live) and same_bytes(proposed, live):
            if not self.write_org_sidecar(sidecar, ours_bytes):
                _err(
                    f"error: could not update sidecar {self.pretty_path(sidecar)}; "
                    "rerun install.\n"
                )
                return False
            _say(f"{_pad(pretty)} = no change (idempotent){label}\n")
            return True

        if self.is_dry_run:
            verb = "~ would re-render" if is_file(live) else "+ would create"
            _say(f"{_pad(pretty)} {verb} ({len(proposed)} bytes){label}\n")
            return True

        # The live file first, then the sidecar that records it (as for the
        # JSON targets), so a failed write leaves the old baseline.
        try:
            self.rotate_named_history(directory, f"{GROK_STEM}.toml")
            is_written = atomic_write(live, proposed)
        except OSError as error:
            _os_error(error)
            is_written = False
        if not is_written:
            _err(f"error: could not write {pretty}; sidecar not updated.\n")
            return False
        if not self.write_org_sidecar(sidecar, ours_bytes):
            _err(
                f"error: wrote {pretty} but not its sidecar "
                f"{self.pretty_path(sidecar)}; rerun install.\n"
            )
            return False
        _say(f"{_pad(pretty)} + wrote ({file_size(live)} bytes){label}\n")
        return True

    def remove_grok_target(self, directory: str) -> bool:
        """Uninstall: drop our sidecar and re-render from the others.

        With none left the file goes (its backup stays in .history/).
        """
        live = self.grok_file(directory)
        pretty = self.pretty_path(live)
        label = self.side_label(directory)
        sidecar = self.org_sidecar(GROK_STEM, directory)
        org = self.s.org

        if not is_file(sidecar):
            _say(f"{_pad(pretty)} = nothing to remove{label}\n")
            return True
        if self.grok_is_foreign(directory):
            self.conflicts.append(
                f"{pretty} was replaced by a file this installer didn't write; "
                f"left it, removed only {self.pretty_path(sidecar)}{label}"
            )
            if not self.is_dry_run:
                rm_f(sidecar)
            return True

        status, proposed = self.grok_propose(directory, None, without_ours=True)
        if status == 1:
            _err(f"error: rendering {pretty} without {org} failed; left untouched.\n")
            return False
        history = f"{GROK_STEM}.toml"
        try:
            if status == 0:
                if self.is_dry_run:
                    _say(f"{_pad(pretty)} ~ would re-render without {org}{label}\n")
                    return True
                self.rotate_named_history(directory, history)
                if not atomic_write(live, proposed):
                    raise OSError(f"could not write {live}")
                rm_f(sidecar)
                _say(f"{_pad(pretty)} ~ re-rendered without {org}{label}\n")
                return True
            if self.is_dry_run:
                _say(f"{_pad(pretty)} - would remove managed config{label}\n")
                return True
            self.rotate_named_history(directory, history)
            rm_f(live)
            rm_f(sidecar)
        except OSError:
            what = "re-render" if status == 0 else "remove"
            _err(f"error: could not {what} {pretty}\n")
            return False
        with contextlib.suppress(OSError):
            os.rmdir(directory)
        _say(f"{_pad(pretty)} - removed managed config{label}\n")
        return True

    def status_grok_target(self, directory: str) -> None:
        live = self.grok_file(directory)
        pretty = self.pretty_path(live)
        label = self.side_label(directory)
        if not is_file(live):
            _say(f"{_pad(pretty)} -- not installed{label}\n")
            return
        if self.grok_is_foreign(directory):
            _say(f"{_pad(pretty)} ! not written by this installer{label}\n")
            return
        status, proposed = self.grok_propose(directory, self.grok_ours())
        marker = (
            "OK current" if status == 0 and same_bytes(proposed, live) else "~ drift"
        )
        data = read_bytes(live) or b""
        rules = sum(1 for line in data.split(b"\n") if line.startswith(b'  "'))
        _say(
            f"{_pad(pretty)} {marker} ({file_size(live)} bytes, {rules} rules){label}\n"
        )

    def diff_grok_target(self, directory: str) -> None:
        live = self.grok_file(directory)
        pretty = self.pretty_path(live)
        label = self.side_label(directory)
        if self.grok_is_foreign(directory):
            _say(
                f"{_pad(pretty)} ! not written by this installer; install leaves it"
                f"{label}\n"
            )
            return
        if self.renders.stage("grok").has_failed:
            raise ScriptExit(self.renders.replay("grok"))
        status, proposed = self.grok_propose(directory, self.grok_ours())
        if status != 0:
            raise ScriptExit(status)
        if not is_file(live):
            _say(f"{_pad(pretty)} + would create ({len(proposed)} bytes){label}\n")
        elif same_bytes(proposed, live):
            _say(f"{_pad(pretty)} = match{label}\n")
        else:
            _say(f"{pretty} ~ differs:{label}\n")
            diff_u(live, proposed)

    def restore_grok_target(self, directory: str, number: str) -> None:
        live = self.grok_file(directory)
        pretty = self.pretty_path(live)
        label = self.side_label(directory)
        source = f"{self.history_dir_of(directory)}/{GROK_STEM}.toml.{number}"
        if self.grok_is_foreign(directory):
            self.conflicts.append(
                f"{pretty} was not written by this installer; not restored over{label}"
            )
            return
        if not is_file(source):
            _say(
                f"{_pad(pretty)} ! .history/{GROK_STEM}.toml.{number} not found; "
                f"skipping{label}\n"
            )
            return
        self._restore(
            live,
            source,
            label,
            lambda: self.rotate_named_history(directory, f"{GROK_STEM}.toml"),
        )

    def validate_grok_inputs(self) -> bool:
        """Every grok sidecar must parse as one object of string lists.

        Or nothing is written (the rule validate_inputs applies to the JSON
        targets).
        """
        bad = False
        for directory in self.grok_dirs():
            for path in self.list_org_sidecars(GROK_STEM, directory):
                try:
                    values = read_values(path)
                except JqError:
                    values = []
                is_valid = self.is_one_object(values) and all(
                    isinstance(rules, list)
                    and all(isinstance(rule, str) for rule in rules)
                    for rules in values[0].values()
                )
                if not is_valid:
                    _err(
                        f"error: {self.pretty_path(path)} is not a grok rules sidecar "
                        '({"allow":[...],"deny":[...]}); nothing was written.\n'
                    )
                    bad = True
        if bad:
            self.is_aborted = True
            return False
        return True

    # -- output helpers -----------------------------------------------------

    def print_header(self, verb: str) -> None:
        _say(f"{verb}: org={self.s.org}, source={self.pretty_path(self.s.src)}\n")
        if self.s.win_home:
            _say(
                "       windows host home detected at "
                f"{self.pretty_path(self.s.win_home)} (dual pass)\n"
            )

    def print_notes(self) -> None:
        if self.notes:
            _say("\nnotes:\n" + "".join(f"  ! {note}\n" for note in self.notes))

    def print_conflicts(self) -> None:
        if self.conflicts:
            _say(
                "\nconflicts (left untouched):\n"
                + "".join(f"  ! {conflict}\n" for conflict in self.conflicts)
            )

    def collect_foreign_notes(self) -> None:
        """Foreign-file notes, once per directory (targets share .history/)."""
        seen: set[str] = set()
        # The retired targets' dirs hold the cleanup's backups.
        for directory in [d for _, d, _ in self.all_targets()] + self.retired_dirs():
            if directory not in seen:
                seen.add(directory)
                self.note_foreign_history_files(directory)

    # -- subcommands --------------------------------------------------------

    def cmd_install(self, is_dry_run: bool = False) -> None:
        self.is_dry_run = is_dry_run
        self.acquire_lock()
        self.print_header("dry-run-allowlists" if is_dry_run else "install-allowlists")
        if (
            not self.validate_inputs()
            or not self.validate_grok_inputs()
            or not self.validate_meta()
        ):
            raise ScriptExit(1)
        for stem, directory, kind in self.all_targets():
            if not self.apply_one_target(stem, directory, kind):
                self.is_aborted = True
            if self.is_aborted:
                break
        if not self.is_aborted:
            for stem, directory, why in self.retired_targets():
                if not self.clear_retired(stem, directory, why):
                    self.is_aborted = True
                    break
        if not self.is_aborted:
            for directory in self.gemini_dirs():
                self.apply_gemini_target(directory)
            for directory in self.grok_dirs():
                if not self.apply_grok_target(directory):
                    self.is_aborted = True
        self.collect_foreign_notes()
        self.print_notes()
        self.print_conflicts()
        if self.is_aborted:
            raise ScriptExit(1)

    def cmd_uninstall(self) -> None:
        self.acquire_lock()
        self.print_header("uninstall-allowlists")
        if not self.validate_inputs() or not self.validate_grok_inputs():
            raise ScriptExit(1)
        for stem, directory, kind in self.all_targets():
            self.remove_one_target(stem, directory, kind)
        for stem, directory, why in self.retired_targets():
            if not self.clear_retired(stem, directory, why):
                self.is_aborted = True
        for directory in self.gemini_dirs():
            self.remove_gemini_target(directory)
        for directory in self.grok_dirs():
            if not self.remove_grok_target(directory):
                self.is_aborted = True
        if self.is_aborted:
            raise ScriptExit(1)
        self.maybe_remove_history_on_uninstall()
        self.print_notes()
        self.print_conflicts()

    def cmd_status(self) -> None:
        self.is_dry_run = True
        self.print_header("status-allowlists")
        for stem, directory, kind in self.all_targets():
            self.status_one_target(stem, directory, kind)
        for stem, directory, _ in self.retired_targets():
            self.status_retired(stem, directory)
        for directory in self.gemini_dirs():
            self.status_gemini_target(directory)
        for directory in self.grok_dirs():
            self.status_grok_target(directory)
        self.collect_foreign_notes()
        self.print_notes()
        self.print_conflicts()

    def cmd_diff(self) -> None:
        self.is_dry_run = True
        self.print_header("diff-allowlists")
        for stem, directory, kind in self.all_targets():
            self.diff_one_target(stem, directory, kind)
        for stem, directory, _ in self.retired_targets():
            self.diff_retired(stem, directory)
        for directory in self.gemini_dirs():
            self.diff_gemini_target(directory)
        for directory in self.grok_dirs():
            self.diff_grok_target(directory)

    def cmd_restore(self) -> None:
        self.acquire_lock()
        self.print_header("restore-allowlists")
        number = self.s.restore_n
        restrict_stem = ""
        do_json = do_gemini = do_grok = True
        restore_file = self.s.restore_file
        if restore_file:
            if restore_file == "permissions.json":
                restrict_stem = restore_file[: -len(".json")]
                do_gemini = do_grok = False
            elif restore_file == f"{self.s.org}-managed.toml":
                do_json = do_grok = False
            elif restore_file == f"{GROK_STEM}.toml":
                do_json = do_gemini = False
            else:
                _err(
                    "error: RESTORE_FILE must be one of permissions.json, "
                    f"{self.s.org}-managed.toml, {GROK_STEM}.toml\n"
                )
                raise ScriptExit(2)
        if do_json:
            for stem, directory, _ in self.all_targets():
                if not restrict_stem or stem == restrict_stem:
                    self.restore_one_target(stem, directory, number)
        if do_gemini:
            for directory in self.gemini_dirs():
                self.restore_gemini_target(directory, number)
        if do_grok:
            for directory in self.grok_dirs():
                self.restore_grok_target(directory, number)
        self.print_conflicts()

    def cmd_clean(self) -> None:
        self.acquire_lock()
        self.print_header("clean-allowlists")
        seen: set[str] = set()
        candidates = (
            [d for _, d, _ in self.all_targets()]
            + self.gemini_dirs()
            + self.grok_dirs()
            + self.retired_dirs()
        )
        for directory in candidates:
            if directory not in seen:
                seen.add(directory)
                self.clean_one_dir(directory)


def _exit_on_signal(number: int, _frame: Any) -> None:
    raise ScriptExit(128 + number)


def _strip_ours(document: Json, ours: Json, keep: Json, is_alone: bool) -> Json:
    """One settings.json value less the entries only our sidecar holds.

    A list loses only those entries; when is_alone, a list or permissions
    object this emptied goes too.
    """

    def strip(value: Json, name: str) -> Json:
        gone = jq_subtract(
            jq_alternative(jq_index(jq_index(ours, "permissions"), name), []),
            jq_alternative(jq_index(jq_index(keep, "permissions"), name), []),
        )
        permissions = jq_index(value, "permissions")
        if not (
            isinstance(permissions, dict) and isinstance(permissions.get(name), list)
        ):
            return value
        was = len(permissions[name])
        is_gone = jq_member_test(gone)
        kept = [item for item in permissions[name] if not is_gone(item)]
        permissions = {**permissions, name: kept}
        if is_alone and was > 0 and not kept:
            del permissions[name]
        return {**value, "permissions": permissions}

    before = document
    value = strip(strip(document, "allow"), "deny")
    permissions = jq_index(value, "permissions")
    if (
        is_alone
        and isinstance(permissions, dict)
        and not permissions
        and jq_length(jq_index(before, "permissions")) > 0
    ):
        value = {key: item for key, item in value.items() if key != "permissions"}
    return value


def diff_u(live: str, proposed: bytes) -> None:
    """`diff -u live <proposed>`, its exit status ignored."""
    import tempfile  # only diff needs it

    with tempfile.NamedTemporaryFile(prefix="tmp.", delete=False) as handle:
        handle.write(proposed)
    try:
        _flush_stdout()
        subprocess.run(["diff", "-u", live, handle.name], check=False)
    finally:
        os.unlink(handle.name)


# ---------------------------------------------------------------------------
# Dispatch
# ---------------------------------------------------------------------------

USAGE = """\
usage: {program} {{install|uninstall|dry-run|status|diff|restore|clean}}

This script is invoked by the agents Makefile with the appropriate environment.
Run `make help` from the Makefile directory for user-facing entry points.

Required env: ORG, ALLOWLISTS_SRC
Optional env: CURSOR_DATA_HOME, CLAUDE_CONFIG_DIRS, GEMINI_DATA_HOME, GROK_DATA_HOME,
              MAKEFILE_LABEL
              WIN_HOME (auto-detected under WSL; set to "" to disable dual pass)
              WIN_CURSOR_DATA_HOME, WIN_CLAUDE_DATA_HOME, WIN_GEMINI_DATA_HOME,
              WIN_GROK_DATA_HOME (derived from WIN_HOME)
              RESTORE_N (for restore), RESTORE_FILE (for restore, optional:
              permissions.json | <org>-managed.toml | managed_config.toml)
              REMOVE_HISTORY (for uninstall: yes/no to skip the prompt)
"""

COMMANDS = ("install", "uninstall", "dry-run", "status", "diff", "restore", "clean")


def check_restore_n(number: str) -> None:
    if not number:
        _err("error: RESTORE_N must be set (e.g. `make restore-allowlists N=2`)\n")
        raise ScriptExit(2)
    if not all(char in "0123456789" for char in number):
        _err("error: RESTORE_N must be a positive integer\n")
        raise ScriptExit(2)
    if int(number) < 1:
        _err("error: RESTORE_N must be >= 1\n")
        raise ScriptExit(2)


def run(argv: list[str], environ: dict) -> int:
    program = environ.get("ALLOWLISTS_PROG") or argv[0]
    settings = load_settings(environ, program)
    if shutil.which("jq") is None:
        _err(
            f"error: jq is required by {os.path.basename(program)} "
            "(install via your package manager)\n"
        )
        return 2

    command = argv[1] if len(argv) > 1 else ""
    if command not in COMMANDS:
        _say(USAGE.format(program=program))
        return 0 if command in ("-h", "--help", "help", "") else 2
    if command == "restore":
        check_restore_n(settings.restore_n)

    settings = init_win_home(settings)
    installer = Installer(settings, MetaRenders(settings.src))
    try:
        if command in ("install", "dry-run"):
            installer.cmd_install(is_dry_run=command == "dry-run")
        elif command == "uninstall":
            installer.cmd_uninstall()
        elif command == "status":
            installer.cmd_status()
        elif command == "diff":
            installer.cmd_diff()
        elif command == "restore":
            installer.cmd_restore()
        else:
            installer.cmd_clean()
    finally:
        installer.release_lock()
    return 0


def main() -> int:
    try:
        return run(sys.argv, dict(os.environ))
    except ScriptExit as stop:
        return stop.status
    except JqError as error:
        return error.report()
    except OSError as error:
        _os_error(error)
        return 1
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    sys.exit(main())
