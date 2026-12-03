#!/usr/bin/env python3
"""Allowlist Scout — apply layer.

Stdlib-only (Python 3.8+; no venv, no third-party deps). Generic: contains no
personal paths, org names, or repo names — both the agerpoint and personal
copies of this file are byte-identical.

Takes a list of (segment, harnesses-missing) pairs for one repo and writes only
the harness files that are missing the entry.  Never removes anything, never
writes a deny rule, never touches a harness that already covers the command.

Supported targets
-----------------
  cursor_ide  <repo>/.cursor/permissions.json  ->  terminalAllowlist  (raw prefix strings;
                                                  the Grok Build desktop app, formerly Cursor)
  grok        <repo>/.grok/config.toml         ->  additive [[permission.rules]] tables
                  action = "allow"
                  tool = "bash"
                  pattern = "<the exact command>"     (Grok Build TUI; none for a glob)
  claude      <repo>/.claude/settings.json     ->  permissions.allow  (exact Bash(<cmd>) tokens)
  gemini      <repo>/.gemini/policies/<name>.toml  additive [[rule]] blocks
                  toolName = "run_shell_command"
                  commandRegex = "<exact regex for the segment>"
                  decision = "allow"
                  priority = 100

CLI interface
-------------
  python3 render.py --repo <path> --harness <h1> [--harness <h2> ...] <segment>

  Or (preferred, batch): supply a JSON document on stdin:
    {
      "repo": "/path/to/repo",
      "commands": [
        {"segment": "make test", "harnesses": ["cursor_ide", "claude"]},
        {"segment": "swift build", "harnesses": ["claude", "gemini"]}
      ],
      "gemini_policy_name": "project"   // optional; default "project"
    }
  and call with --stdin.

Exit codes: 0 = success (or dry-run); 1 = any harness write failed.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import tempfile
from pathlib import Path
from typing import Any

# ---------------------------------------------------------------------------
# JSON helpers (lenient reader; strict writer)
# ---------------------------------------------------------------------------

def _load_json(path: Path) -> Any:
    """Load JSON from path with basic JSONC tolerance. Returns None on error."""
    txt = _read_text(path)
    if not txt:
        return None
    try:
        return json.loads(txt)
    except json.JSONDecodeError:
        pass
    no_block = re.sub(r"/\*.*?\*/", "", txt, flags=re.S)
    no_line  = re.sub(r"(?m)^\s*//.*$", "", no_block)
    no_trail = re.sub(r",(\s*[}\]])", r"\1", no_line)
    try:
        return json.loads(no_trail)
    except json.JSONDecodeError:
        return None


def _write_json(path: Path, obj: Any, dry_run: bool = False) -> None:
    text = json.dumps(obj, indent=2, sort_keys=False) + "\n"
    if dry_run:
        sys.stderr.write("[dry-run] would write %s\n" % path)
        return
    _atomic_write(path, text)


def _read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def _atomic_write(path: Path, text: str) -> None:
    """Write *text* to *path* atomically (tmp sibling -> rename)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".render-tmp-")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


# ---------------------------------------------------------------------------
# Per-harness union-only writers
# ---------------------------------------------------------------------------

def _add_cursor_ide(path: Path, segment: str, dry_run: bool) -> bool:
    """Add *segment* to terminalAllowlist if not already present. Returns True
    on success or when already covered."""
    data = _load_json(path) or {}
    arr = data.get("terminalAllowlist")
    if not isinstance(arr, list):
        arr = []
        data["terminalAllowlist"] = arr
    if segment in arr:
        return True
    arr.append(segment)
    try:
        _write_json(path, data, dry_run)
        return True
    except OSError as exc:
        sys.stderr.write("error: cursor_ide %s: %s\n" % (path, exc))
        return False


def _bash_token(segment: str):
    """Return the Claude Code token that allows exactly *segment*,
    Bash(<segment>), or None when it holds a `*`, which Claude Code reads as
    a wildcard. Never the prefix Bash(<segment>:*): `git log:*` would also
    allow `git log --output=<path>` (r1.f1)."""
    segment = segment.strip()
    if not segment or "*" in segment:
        return None
    return "Bash(%s)" % segment


def _add_claude(path: Path, segment: str, dry_run: bool) -> bool:
    """Add the exact Bash(...) token to .claude/settings.json
    permissions.allow. Returns True on success or when already present,
    False on a write error, and None when the segment has no exact form. A
    bare `segment` string already in the list doesn't count: Claude Code
    doesn't read one."""
    token = _bash_token(segment)
    if token is None:
        sys.stderr.write(
            "skip:   claude has no exact form for %r (glob character); "
            "not written\n" % segment)
        return None
    data = _load_json(path) or {}
    perms = data.setdefault("permissions", {})
    arr   = perms.setdefault("allow", [])
    if not isinstance(arr, list):
        arr = []
        perms["allow"] = arr

    if token in arr:
        return True
    arr.append(token)
    try:
        _write_json(path, data, dry_run)
        return True
    except OSError as exc:
        sys.stderr.write("error: claude %s: %s\n" % (path, exc))
        return False


_GROK_GLOBS = set("*?[")


def _grok_rule_block(segment: str) -> str:
    """The [[permission.rules]] table that allows exactly *segment* in grok:
    tool bash, the command itself as the pattern (no glob)."""
    return ('\n[[permission.rules]]\naction = "allow"\ntool = "bash"\n'
            'pattern = %s\n' % json.dumps(segment))


def _grok_parse(text: str):
    """Parse TOML with tomllib (Python 3.11+). Returns the dict, None when
    tomllib isn't available, or raises ValueError when the text isn't TOML."""
    try:
        import tomllib
    except ImportError:
        return None
    return tomllib.loads(text)


def _grok_allows(data) -> set:
    """The exact bash allows in a parsed grok config: [permission].allow
    Bash(<cmd>) entries and allow rules with tool bash and a pattern."""
    out = set()
    perm = data.get("permission") if isinstance(data, dict) else None
    if not isinstance(perm, dict):
        return out
    for tok in perm.get("allow") or []:
        if isinstance(tok, str):
            m = re.match(r"^Bash\((.*)\)$", tok.strip())
            if m:
                out.add(m.group(1).strip())
    for rule in perm.get("rules") or []:
        if (isinstance(rule, dict) and rule.get("action") == "allow"
                and str(rule.get("tool", "")).lower() == "bash"
                and isinstance(rule.get("pattern"), str)):
            out.add(rule["pattern"].strip())
    return out


def _grok_inline_rules(text: str, data) -> bool:
    """True when [permission].rules can't take a [[permission.rules]] table.
    With tomllib, it's an inline array of tables in the parsed file, as opposed
    to one built from [[permission.rules]] headers. Without it, any `rules =`
    under a [permission] header, or a `permission =` inline table, counts, so an
    unparsed file is never appended to blind."""
    if data is not None:
        perm = data.get("permission")
        if not isinstance(perm, dict) or "rules" not in perm:
            return False
        return not re.search(r"(?m)^\s*\[\[\s*permission\s*\.\s*rules\s*\]\]", text)
    if re.search(r"(?m)^\s*permission\s*=", text):
        return True
    section = None
    for line in text.splitlines():
        header = re.match(r"^\s*\[+\s*([^\]]+?)\s*\]+", line)
        if header:
            section = header.group(1)
            continue
        if section == "permission" and re.match(r"^\s*rules\s*=", line):
            return True
    return False


def _add_grok(path: Path, segment: str, dry_run: bool) -> bool:
    """Append an allow rule for *segment* to <repo>/.grok/config.toml as a
    [[permission.rules]] table (additive, like the Gemini [[rule]] blocks;
    nothing else in the file is touched). Returns True on success or when
    already allowed, False on an error, None when the segment holds a glob
    character and so has no exact form. A file whose [permission] holds an
    inline `rules = [...]` can't take a [[permission.rules]] table; it is left
    alone with an error."""
    segment = segment.strip()
    if not segment or any(c in _GROK_GLOBS for c in segment):
        sys.stderr.write(
            "skip:   grok has no exact form for %r (glob character); "
            "not written\n" % segment)
        return None
    text = _read_text(path)
    try:
        data = _grok_parse(text)
    except ValueError as exc:
        sys.stderr.write("error: grok %s is not valid TOML: %s\n" % (path, exc))
        return False
    if _grok_inline_rules(text, data):
        sys.stderr.write(
            "error: grok %s has an inline `rules = [...]`; add Bash(%s) to "
            "[permission].allow by hand\n" % (path, segment))
        return False
    block = _grok_rule_block(segment)
    if data is not None:
        if segment in _grok_allows(data):
            return True
    elif block.strip() in text:
        return True
    new_text = (text.rstrip("\n") + "\n" if text.strip() else "") + block
    if data is not None:
        try:
            _grok_parse(new_text)
        except ValueError as exc:
            sys.stderr.write("error: grok %s would not parse after the "
                             "append: %s\n" % (path, exc))
            return False
    if dry_run:
        sys.stderr.write("[dry-run] would write %s\n" % path)
        return True
    try:
        _atomic_write(path, new_text)
        return True
    except OSError as exc:
        sys.stderr.write("error: grok %s: %s\n" % (path, exc))
        return False


def _toml_string(s: str) -> str:
    """Return a TOML basic string literal for *s* (double-quoted, minimal escaping)."""
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


_GEMINI_ALLOW_BLOCK = """\
[[rule]]
toolName = "run_shell_command"
commandRegex = {regex}
decision = "allow"
priority = 100
"""

_RE2_META = re.compile(r"[\\.+*?()|\[\]{}^$]")


def _gemini_allow_regex(segment: str) -> str:
    """Return the commandRegex that matches only *segment*: the form
    gemini_allow_regex writes in agents/lib/allowlist.jq. Gemini searches
    `\\x00"command":"(?:<regex>)` in the JSON of the tool's arguments, so the
    command is JSON-escaped (as it appears there), then RE2-escaped, then
    closed with a bare `"`. Every `"` inside the value is escaped as `\\"`, so
    the bare one can only be the closing quote. A commandPrefix would also
    approve `make test --eval=...` (r2.f12)."""
    # jq's tojson writes DEL as \u007f and json.dumps leaves it raw; follow jq.
    body = json.dumps(segment.strip(), ensure_ascii=False)[1:-1].replace("\x7f", "\\u007f")
    return _RE2_META.sub(lambda m: "\\" + m.group(0), body) + '"'


def _toml_values(raw: str):
    """The string literal(s) in a TOML value: a basic string, a literal
    string, or a single-line array of basic strings."""
    lit = re.match(r"'([^']*)'", raw)
    if lit:
        return [lit.group(1)]
    out = []
    for m in re.finditer(r'"(?:[^"\\]|\\.)*"', raw):
        try:
            out.append(json.loads(m.group(0)))
        except ValueError:
            continue
    return out

_TOML_STR = r"""(?:"(?:[^"\\]|\\.)*"|'[^']*')"""
_TOOL_VALUE = re.compile(r"\s*(%s|\[(?:\s*%s\s*,?)*\s*\])" % (_TOML_STR, _TOML_STR))


def _tool_names(raw: str):
    """The toolName strings in the value at the start of *raw*: a basic or
    literal string, or a single-line array of them. Anything after the value
    (a `# comment`) is ignored, so quoted text in a comment is not a tool."""
    m = _TOOL_VALUE.match(raw)
    if not m:
        return []
    out = []
    for s in re.finditer(_TOML_STR, m.group(1)):
        tok = s.group(0)
        if tok[0] == "'":
            out.append(tok[1:-1])
        else:
            try:
                out.append(json.loads(tok))
            except ValueError:
                continue
    return out


def _add_gemini(policies_dir: Path, segment: str, policy_name: str,
                dry_run: bool) -> bool:
    """Append an allow [[rule]] block with the exact commandRegex to
    <policies_dir>/<policy_name>.toml unless one already covers the segment:
    the same exact commandRegex, or a commandPrefix equal to it, on an allow
    rule whose toolName is run_shell_command."""
    toml_path = policies_dir / ("%s.toml" % policy_name)
    existing  = _read_text(toml_path)
    regex     = _gemini_allow_regex(segment)

    for block in re.split(r"(?m)^\s*\[\[\s*rule\s*\]\]\s*$", existing):
        dm = re.search(r'(?m)^\s*decision\s*=\s*"([^"]+)"', block)
        if not dm or dm.group(1) != "allow":
            continue
        # commandRegex / commandPrefix only mean a shell command on a
        # run_shell_command rule; the same text on another tool's rule allows
        # nothing here.
        tm = re.search(r"(?m)^\s*toolName\s*=\s*(.+?)\s*$", block)
        if not tm or "run_shell_command" not in _tool_names(tm.group(1)):
            continue
        cpm = re.search(r"(?m)^\s*commandPrefix\s*=\s*(.+?)\s*$", block)
        if cpm and segment.strip() in _toml_values(cpm.group(1)):
            return True
        crm = re.search(r"(?m)^\s*commandRegex\s*=\s*(.+?)\s*$", block)
        if crm and regex in _toml_values(crm.group(1)):
            return True

    # Append the new block.
    block_text = _GEMINI_ALLOW_BLOCK.format(regex=_toml_string(regex))
    new_text   = (existing.rstrip() + "\n\n" + block_text) if existing.strip() else block_text

    if dry_run:
        sys.stderr.write("[dry-run] would append to %s\n" % toml_path)
        return True
    try:
        _atomic_write(toml_path, new_text)
        return True
    except OSError as exc:
        sys.stderr.write("error: gemini %s: %s\n" % (toml_path, exc))
        return False


# ---------------------------------------------------------------------------
# Dispatch
# ---------------------------------------------------------------------------

HARNESS_WRITERS = {
    "cursor_ide", "grok", "claude", "gemini",
}


def write_entry(repo: Path, segment: str, harness: str,
                gemini_policy_name: str = "project",
                dry_run: bool = False) -> bool:
    """Write *segment* into the per-repo allowlist file for *harness*.
    Returns True on success (or when already covered / dry-run)."""
    if harness not in HARNESS_WRITERS:
        sys.stderr.write("warn: unknown harness %r — skipped\n" % harness)
        return True

    if harness == "cursor_ide":
        path = repo / ".cursor" / "permissions.json"
        return _add_cursor_ide(path, segment, dry_run)

    if harness == "grok":
        return _add_grok(repo / ".grok" / "config.toml", segment, dry_run)

    if harness == "claude":
        path = repo / ".claude" / "settings.json"
        return _add_claude(path, segment, dry_run)

    if harness == "gemini":
        policies_dir = repo / ".gemini" / "policies"
        return _add_gemini(policies_dir, segment, gemini_policy_name, dry_run)

    return True  # unreachable


# ---------------------------------------------------------------------------
# Main (CLI + stdin batch)
# ---------------------------------------------------------------------------

def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Write confirmed allowlist commands into per-repo harness files.")
    parser.add_argument("--repo", help="path to the git repo (required unless --stdin)")
    parser.add_argument("--harness", action="append", dest="harnesses",
                        choices=sorted(HARNESS_WRITERS),
                        help="harness to write (may repeat; required unless --stdin)")
    parser.add_argument("--gemini-policy-name", default="project",
                        help="TOML filename stem under .gemini/policies/ (default: project)")
    parser.add_argument("--dry-run", action="store_true",
                        help="print what would be written; do not modify any file")
    parser.add_argument("--stdin", action="store_true",
                        help="read a batch JSON document from stdin instead of CLI args")
    parser.add_argument("segment", nargs="?",
                        help="the shell command segment to allow (CLI mode only)")
    args = parser.parse_args(argv)

    if args.stdin:
        try:
            payload = json.load(sys.stdin)
        except (json.JSONDecodeError, OSError) as exc:
            sys.stderr.write("error: could not parse stdin JSON: %s\n" % exc)
            return 1
        repo = Path(payload["repo"])
        policy_name = payload.get("gemini_policy_name", "project")
        commands = payload.get("commands", [])
        ok = True
        for cmd in commands:
            seg = cmd["segment"]
            for h in cmd.get("harnesses", []):
                res = write_entry(repo, seg, h, policy_name, args.dry_run)
                if res is None:
                    sys.stderr.write("skipped: %s -> %s\n" % (seg, h))
                elif not res:
                    ok = False
                    sys.stderr.write("FAILED: %s -> %s\n" % (seg, h))
                else:
                    sys.stderr.write("ok:     %s -> %s\n" % (seg, h))
        return 0 if ok else 1

    # CLI mode.
    if not args.repo or not args.segment or not args.harnesses:
        parser.print_help(sys.stderr)
        return 1

    repo = Path(args.repo)
    ok   = True
    for h in args.harnesses:
        res = write_entry(repo, args.segment, h,
                          args.gemini_policy_name, args.dry_run)
        if res is None:
            sys.stderr.write("skipped: %s -> %s\n" % (args.segment, h))
        elif not res:
            ok = False
            sys.stderr.write("FAILED: %s -> %s\n" % (args.segment, h))
        else:
            sys.stderr.write("ok:     %s -> %s\n" % (args.segment, h))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
