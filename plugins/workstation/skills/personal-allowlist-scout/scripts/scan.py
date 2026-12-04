#!/usr/bin/env python3
"""Allowlist Scout — core scan engine.

Stdlib-only (Python 3.8+; no venv, no third-party deps). Generic: contains no
personal paths, org names, or repo names — both the agerpoint and personal
copies of this file are byte-identical.

What it does (current workspace only — never scans ~/Projects or any other
workspace):

  1. Enumerate the git repos reachable from the given roots (argv, else CWD),
     descending at most --max-depth levels and skipping build/vendor dirs.
  2. Per repo, detect the stack(s) and extract candidate commands from the
     build tooling (Makefile targets, package.json scripts, pyproject, go.mod,
     Cargo.toml, .csproj/.sln, Package.swift/xcodeproj, gradle, terraform,
     scripts/*).
  3. Classify each command by access/intent:
       Inspect / Build & test          -> proposable (safe to auto-run)
       Remote Write / Sensitive /
       Destructive / Long-running      -> never proposed (omitted, reason kept)
       Unclassified                    -> fail-closed fallback; emitted WITH
                                          its supporting evidence so the agent
                                          can deep-evaluate and reassign it.
  4. Compute per-harness coverage of each proposable command against the
     EXISTING allowlists (the single source of truth) — both the global files
     and the repo's own per-harness files — using true-prefix matching, where
     a broader existing entry suppresses a narrower candidate. Claude Code can
     have several global config dirs; a command counts as covered globally
     only when every one of them allows it (intersection), since a per-repo
     file applies whichever dir a session runs under.
  5. Bucket survivors per repo into Group 1 (missing from every harness) and
     Group 2 (drift: present in some harnesses, missing in others).
  6. Flag global-promotion candidates (proposable commands recurring across
     >= 2 repos and not already covered by every global file).

Output: a tool-agnostic JSON proposal on stdout (consumed by the skill and by
render.py) plus an optional human-readable summary under .scratch/. Neither is
a persisted source of truth — the harness allowlist files are. This engine is
allow-only: it never emits a denylist and never writes anything itself.

Harness allowlist locations (global paths overridable via env vars, which keeps
this testable without touching the real home):

  cursor_ide  global $CURSOR_DATA_HOME/permissions.json  (terminalAllowlist)
              repo   <repo>/.cursor/permissions.json      (terminalAllowlist)
  grok        global $GROK_DATA_HOME/managed_config.toml  ([permission].allow and
                     plus $GROK_DATA_HOME/config.toml     allow rules; both apply,
                                                          so either covers)
              repo   <repo>/.grok/config.toml             (same; needs Python 3.11+
                                                          for tomllib, else nothing
                                                          counts as covered)
  claude      global <dir>/settings.json for each existing (permissions.allow)
                     dir in $CLAUDE_CONFIG_DIRS (colon-
                     separated absolute paths), plus the
                     running session's dir ($CLAUDE_CONFIG_DIR,
                     else ~/.claude); plus managed settings
                     (--managed-settings / $CLAUDE_MANAGED_SETTINGS
                     JSON files, and the OS managed-settings.json
                     and managed-settings.d/*.json, whose directory
                     $CLAUDE_MANAGED_SETTINGS_DIR replaces), whose
                     rules count for every dir
              repo   <repo>/.claude/settings.json         (permissions.allow)
  gemini      global $GEMINI_DATA_HOME/policies/*.toml    (allow rules)
              repo   <repo>/.gemini/policies/*.toml       (allow rules)
"""

from __future__ import annotations

import argparse
import json
import os
import random
import re
import sys
from pathlib import Path

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

# Directories never descended into while enumerating repos or scanning.
SKIP_DIRS = {
    "node_modules", ".build", "build", "checkouts", "vendor", "external",
    "Pods", "DerivedData", "dist", "target", "out", ".git", ".venv", "venv",
    "__pycache__", ".gradle", ".idea", ".tox", "coverage",
}

DEFAULT_MAX_DEPTH = 2

# Access / intent classes (the class name IS the meaning).
INSPECT = "Inspect"
BUILD = "Build & test"
REMOTE = "Remote Write"
SENSITIVE = "Sensitive"
DESTRUCTIVE = "Destructive"
LONG = "Long-running"
UNCLASSIFIED = "Unclassified"

PROPOSE_CLASSES = {INSPECT, BUILD}
NEVER_CLASSES = {REMOTE, SENSITIVE, DESTRUCTIVE, LONG}

HARNESSES = ["cursor_ide", "grok", "claude", "gemini"]

# Words for the transient summary filename (no meaning; just a stable handle).
SUMMARY_WORDS = [
    "amber", "basalt", "cedar", "delta", "ember", "flint", "granite",
    "harbor", "indigo", "juniper", "kelp", "lumen", "marble", "nimbus",
    "onyx", "pewter", "quartz", "russet", "slate", "topaz",
]

# ---------------------------------------------------------------------------
# Classification keyword tables
# ---------------------------------------------------------------------------
# Body-level signals are high-precision regexes (anchored on real command
# tokens) so a stray word in a comment does not misfire. Name-level signals
# are exact token membership after splitting the name on non-alphanumerics.

REMOTE_BODY = [
    r"\bgit\s+push\b", r"\bgit\s+tag\b.*\bpush\b", r"\bscp\b", r"\brsync\b",
    r"\bssh\b\s+\S+", r"\bsftp\b", r"terraform\s+apply", r"terraform\s+destroy",
    r"kubectl\s+apply", r"kubectl\s+delete", r"helm\s+(install|upgrade|uninstall)",
    r"docker\s+push", r"(npm|pnpm|yarn)\s+publish", r"cargo\s+publish",
    r"twine\s+upload", r"firebase\s+deploy", r"\bgh\s+release\s+create",
    r"aws\s+s3\s+(cp|sync|mv|rm)", r"gcloud\s+\S+\s+deploy", r"\baz\s+\S+\s+(create|deploy)",
    r"xcrun\s+altool", r"xcrun\s+notarytool", r"fastlane\s+(pilot|deliver|release|match)",
    r"pod\s+trunk\s+push", r"netlify\s+deploy", r"vercel\s+(deploy|--prod)",
    r"databricks\s+\S+\s+(create|deploy|run|submit)", r"\bcurl\b[^|]*\s-X\s*(POST|PUT|PATCH|DELETE)",
    # Sends data out even as a GET: `curl -G --data-urlencode @~/.ssh/id_ed25519`.
    r"\bcurl\b[^|;&\n]*\s--(get|data[a-z-]*|form[a-z-]*|upload-file|json)(?![\w-])",
    r"\bwget\b[^|;&\n]*\s--(method|post-data|post-file|body-data|body-file)\b",
]
# Matched against the body as written: curl's short options are case-sensitive
# (`-F` sends a form, `-f` fails quietly), and may be attached or combined
# (`-d@file`, `-Gdx`, `-T/etc/x`).
REMOTE_BODY_CASED = [
    r"\bcurl\b[^|;&\n]*\s-[A-Za-z]*[GdFT]",
]
SENSITIVE_BODY = [
    r"decrypt", r"gpg\s+-d\b", r"gpg\s+--decrypt", r"openssl\s+enc[^\n]*-d\b",
    r"openssl\s+rsautl[^\n]*-decrypt", r"sops\s+-d\b", r"sops\s+--decrypt",
    r"ansible-vault\s+(decrypt|view)", r"secrets?[-_ ](decrypt|export|print|show)",
    r"\bkeychain\b", r"security\s+find-", r"\.env\.enc\b", r"\bunseal\b",
    r"vault\s+(read|kv\s+get)", r"print[-_ ]?secret",
    # 1Password: read a secret, or run a command with secrets in its environment.
    r"\bop\s+(read|run|inject)\b",
]
DESTRUCTIVE_BODY = [
    r"\brm\s+-[rf]", r"\bdd\s+if=", r"\bmkfs", r"\bsudo\b", r"\bfdisk\b",
    r"git\s+reset\s+--hard", r"git\s+clean\s+-[a-z]*[fd]", r"\bflash\b",
    r"\berase\b", r"\bdiskutil\b", r"\bchmod\s+-R\b", r">\s*/dev/",
]

# Flags that turn a read-looking command into a write or an exec: `--output`
# and `--output-directory` write any path (git log, git diff, git
# format-patch), `--pre` runs any program over each file (rg), and `--exec` and
# `--upload-pack` run any program on the remote end (git ls-remote, git fetch;
# git also takes `--upload-p`, `--upload-pa` and `--upload-pac`). Whole flags
# only, as `--flag value` or `--flag=value`, so `--output-format`, `--prefix`,
# `--pre-release` and `--exec-path` do not trip it. Checked in the command's
# name and in its own recipe or script body (reference.md section 1).
UNSAFE_FLAG = re.compile(
    r"(?<![\w-])--(output|output-directory|pre|exec|upload-p(?:a(?:c(?:k)?)?)?)(?![\w-])")
# Any `--output` counts, even as a format (`kubectl get --output json`): the
# scout can't tell a format from a path, or a read from a write
# (`aws dynamodb put-item --output json`), so it fails closed.
UNSAFE_FLAG_WHY = {
    "output": "writes any path",
    "output-directory": "writes any path",
    "pre": "runs any program",
    "exec": "runs any program",
}

LONG_BODY = [
    r"--watch\b", r"-w\b\s*$", r"\bnodemon\b", r"\bvite\b(?!\s+build)",
    r"next\s+dev", r"ng\s+serve", r"runserver", r"\bwatchexec\b",
    r"webpack(-dev)?-server", r"webpack\s+serve", r"livereload",
    r"\bhttp-server\b", r"\bserve\b", r"--hot\b", r"\btail\s+-[fF]\b",
    r"\bwatch\b\s", r"jekyll\s+serve", r"hugo\s+server", r"mkdocs\s+serve",
]

REMOTE_NAME = {
    "deploy", "publish", "release", "push", "testflight", "appstore",
    "notarize", "upload", "distribute", "promote", "ship", "sync", "prod",
    "production", "staging", "deliver", "pilot",
}
SENSITIVE_NAME = {
    "decrypt", "secrets", "secret", "keychain", "keystore", "creds",
    "credentials", "unseal", "vault",
}
DESTRUCTIVE_NAME = {
    "clean", "distclean", "mrproper", "nuke", "reset", "wipe", "purge",
    "erase", "init", "setup", "install", "bootstrap", "provision",
    "reinstall", "uninstall", "destroy",
}
LONG_NAME = {
    "dev", "serve", "server", "watch", "start", "run", "daemon", "up",
    "preview", "hot", "live", "watcher", "develop", "devserver",
}
BUILD_NAME = {
    "build", "test", "tests", "lint", "check", "compile", "fmt", "format",
    "typecheck", "tsc", "coverage", "cov", "bench", "ci", "verify",
    "validate", "audit", "analyze", "archive", "sign", "assemble",
    "package", "bundle", "precommit", "unit", "integration", "e2e", "spec",
    "snapshot", "clippy", "vet", "make",
}
INSPECT_NAME = {
    "help", "status", "list", "ls", "show", "info", "version", "env",
    "doctor", "print", "describe", "tree", "outdated", "why", "config",
    "which", "summary", "report", "stats",
}


def _unsafe_flag(text: str):
    """The first UNSAFE_FLAG match in *text*, or None."""
    return UNSAFE_FLAG.search(text)


def _classify_text(name: str, body: str = ""):
    """Return (class, reason). `name` is the human-facing command/target name;
    `body` is the recipe/script value used for high-precision unsafe signals."""
    body_l = (body or "").lower()

    m = _unsafe_flag(name.lower()) or _unsafe_flag(body_l)
    if m:
        flag = m.group(1)
        why = UNSAFE_FLAG_WHY.get(flag, "runs any program")
        return DESTRUCTIVE, "passes --%s (%s)" % (flag, why)

    for pat in SENSITIVE_BODY:
        m = re.search(pat, body_l)
        if m:
            return SENSITIVE, "body matched /%s/" % pat
    for pat in REMOTE_BODY:
        m = re.search(pat, body_l)
        if m:
            return REMOTE, "body matched /%s/" % pat
    for pat in REMOTE_BODY_CASED:
        if re.search(pat, body or ""):
            return REMOTE, "body matched /%s/" % pat
    for pat in DESTRUCTIVE_BODY:
        m = re.search(pat, body_l)
        if m:
            return DESTRUCTIVE, "body matched /%s/" % pat
    for pat in LONG_BODY:
        m = re.search(pat, body_l)
        if m:
            return LONG, "body matched /%s/" % pat

    tokens = [t for t in re.split(r"[^a-z0-9]+", name.lower()) if t]
    tset = set(tokens)
    if tset & REMOTE_NAME:
        return REMOTE, "name token in {%s}" % ",".join(sorted(tset & REMOTE_NAME))
    if tset & SENSITIVE_NAME:
        return SENSITIVE, "name token in {%s}" % ",".join(sorted(tset & SENSITIVE_NAME))
    if tset & DESTRUCTIVE_NAME:
        return DESTRUCTIVE, "name token in {%s}" % ",".join(sorted(tset & DESTRUCTIVE_NAME))
    if tset & LONG_NAME:
        return LONG, "name token in {%s}" % ",".join(sorted(tset & LONG_NAME))
    if tset & BUILD_NAME:
        return BUILD, "name token in {%s}" % ",".join(sorted(tset & BUILD_NAME))
    if tset & INSPECT_NAME:
        return INSPECT, "name token in {%s}" % ",".join(sorted(tset & INSPECT_NAME))
    return UNCLASSIFIED, "no confident signal in name or body"


# ---------------------------------------------------------------------------
# Small IO helpers
# ---------------------------------------------------------------------------

def read_text(path) -> str:
    try:
        return Path(path).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def load_json_lenient(path):
    """json.load with a fallback that strips // and /* */ comments and trailing
    commas (real settings.json files are occasionally JSONC). Returns None on
    a hard failure rather than raising."""
    txt = read_text(path)
    if not txt:
        return None
    try:
        return json.loads(txt)
    except json.JSONDecodeError:
        pass
    no_block = re.sub(r"/\*.*?\*/", "", txt, flags=re.S)
    no_line = re.sub(r"(?m)^\s*//.*$", "", no_block)
    no_trailing = re.sub(r",(\s*[}\]])", r"\1", no_line)
    try:
        return json.loads(no_trailing)
    except json.JSONDecodeError:
        return None


# ---------------------------------------------------------------------------
# Harness allowlist parsing -> plain shell command prefixes (allow only)
# ---------------------------------------------------------------------------

class _Exact(str):
    """An allow entry that covers only this exact command (a Bash(cmd) rule
    or a Gemini commandRegex), never a longer one. covered_by honors it."""


def _unwrap_token(tok: str):
    """Normalize one permissions.allow token to a shell prefix.
    Handles the Bash(...) wrapper Claude Code uses.

    Bash(cmd:*) and Bash(cmd *) are prefixes; Bash(cmd) with no wildcard
    covers only `cmd` (an _Exact entry), as Claude Code reads it, and any
    other Bash glob covers nothing. Returns None for non-shell tokens
    (mcp__..., WebFetch(...)) and for a bare, unwrapped string: Claude Code
    doesn't read one (the installer wrote them before r1.f1), so it covers
    nothing and the scout proposes the wrapped rule."""
    tok = tok.strip()
    if not tok:
        return None
    m = re.match(r"^Bash\((.*)\)$", tok)
    if not m:
        return None
    inner = m.group(1).strip()
    if inner.endswith(":*"):
        inner = inner[:-2].strip()
        return inner or None
    # `Bash(cmd *)` is a prefix like `Bash(cmd:*)`; any other glob covers
    # nothing here; `Bash(cmd)` with none matches only `cmd`.
    if inner.endswith(" *") and "*" not in inner[:-2]:
        return inner[:-2].strip() or None
    if "*" in inner:
        return None
    return _Exact(inner) if inner else None


def cursor_ide_prefixes(path):
    data = load_json_lenient(path)
    if not isinstance(data, dict):
        return []
    arr = data.get("terminalAllowlist") or []
    return [s.strip() for s in arr if isinstance(s, str) and s.strip()]


def permissions_allow_prefixes(path):
    data = load_json_lenient(path)
    if not isinstance(data, dict):
        return []
    perms = data.get("permissions")
    arr = perms.get("allow") if isinstance(perms, dict) else None
    if not isinstance(arr, list):
        return []
    out = []
    for tok in arr:
        if isinstance(tok, str):
            p = _unwrap_token(tok)
            if p:
                out.append(p)
    return out


def load_toml(path):
    """Parse a TOML file with tomllib (Python 3.11+). None when the file is
    missing or unreadable, isn't TOML, or tomllib isn't available."""
    try:
        import tomllib
    except ImportError:
        return None
    try:
        with open(path, "rb") as fh:
            return tomllib.load(fh)
    except (OSError, ValueError):
        return None


def grok_prefixes_from_toml(path):
    """The shell commands a grok config allows: [permission].allow Bash(...)
    tokens, read as Claude Code's (Bash(cmd) exact, Bash(cmd *) a prefix), and
    allow rules with tool bash and a pattern, read as Bash(<pattern>)."""
    data = load_toml(path)
    perm = data.get("permission") if isinstance(data, dict) else None
    if not isinstance(perm, dict):
        return []
    out = []
    tokens = [t for t in perm.get("allow") or [] if isinstance(t, str)]
    for rule in perm.get("rules") or []:
        if (isinstance(rule, dict) and rule.get("action") == "allow"
                and str(rule.get("tool", "")).lower() == "bash"
                and isinstance(rule.get("pattern"), str)):
            tokens.append("Bash(%s)" % rule["pattern"])
    for tok in tokens:
        p = _grok_unwrap(tok)
        if p:
            out.append(p)
    return out


def _grok_unwrap(tok: str):
    """Read one grok Bash() rule as the scout's coverage. grok's patterns are
    globs on `*`, `?` and `[`, and `:` is ordinary text (no Claude-style
    `cmd:*`): a pattern with no glob is that exact command, one ending in
    ` *` with no other glob is a prefix, and anything else covers nothing
    here, so the scout still proposes the exact rule."""
    m = re.match(r"^Bash\((.*)\)$", tok.strip())
    if not m:
        return None
    pattern = m.group(1).strip()
    if not pattern:
        return None
    if not re.search(r"[*?\[]", pattern):
        return _Exact(pattern)
    if pattern.endswith(" *") and not re.search(r"[*?\[]", pattern[:-2]):
        return pattern[:-2].strip() or None
    return None


def grok_home_prefixes(dirpath):
    """Both of grok's user-level layers apply, so either one's allow covers."""
    d = Path(dirpath)
    return (grok_prefixes_from_toml(d / "managed_config.toml")
            + grok_prefixes_from_toml(d / "config.toml"))


def _toml_strings(value: str):
    """Extract the string literal(s) from a TOML value that is either a basic
    string or an inline array of basic strings (single-line)."""
    out = []
    for m in re.finditer(r'"(?:[^"\\]|\\.)*"', value):
        # TOML basic-string escapes are JSON's (plus \e and \U, which no
        # command needs), so json.loads decodes \t, \n and \uXXXX too.
        try:
            s = json.loads(m.group(0))
        except ValueError:
            continue
        if s:
            out.append(s)
    return out


_RE2_META = set("\\.+*?()|[]{}^$")


def gemini_exact_from_regex(rx: str):
    """Read a commandRegex back as the one command it matches, the form the
    agent allowlist installer writes (gemini_allow_regex in allowlist.jq):
    the command JSON-escaped, then RE2-escaped, then a closing `"`. Returns
    an _Exact entry, or None for any other regex (it covers nothing here, so
    the scan keeps proposing the command)."""
    if not rx.endswith('"'):
        return None
    body, lit, i = rx[:-1], [], 0
    while i < len(body):
        c = body[i]
        if c == "\\":
            if i + 1 >= len(body) or body[i + 1] not in _RE2_META:
                return None
            lit.append(body[i + 1])
            i += 2
            continue
        if c in _RE2_META:
            return None
        lit.append(c)
        i += 1
    try:
        cmd = json.loads('"' + "".join(lit) + '"')
    except ValueError:
        return None
    return _Exact(cmd) if cmd else None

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


def gemini_allow_prefixes_from_text(text: str):
    """Parse `decision = "allow"` rules out of a policy .toml. Tolerant of the
    simple [[rule]] shape this project renders and that users typically
    hand-write. A commandPrefix is a prefix; a commandRegex in the installer's
    exact form covers only its command, and any other regex or argsPattern
    covers nothing; deny / ask_user never count, and neither does a rule whose
    toolName isn't run_shell_command."""
    out = []
    blocks = re.split(r"(?m)^\s*\[\[\s*rule\s*\]\]\s*$", text)
    for b in blocks:
        dm = re.search(r'(?m)^\s*decision\s*=\s*"([^"]+)"', b)
        if not dm or dm.group(1) != "allow":
            continue
        # Only a run_shell_command rule allows a shell command.
        tm = re.search(r"(?m)^\s*toolName\s*=\s*(.+?)\s*$", b)
        if not tm:
            continue
        if "run_shell_command" not in _tool_names(tm.group(1)):
            continue
        cpm = re.search(r"(?m)^\s*commandPrefix\s*=\s*(.+?)\s*$", b)
        if cpm:
            out.extend(_toml_strings(cpm.group(1)))
            continue
        crm = re.search(r"(?m)^\s*commandRegex\s*=\s*(.+?)\s*$", b)
        if crm:
            # One string: a basic string (the installer writes it with jq's
            # tojson) or a literal one, with anything after it (a comment)
            # ignored.
            lit = re.match(r"'([^']*)'", crm.group(1))
            rxs = [lit.group(1)] if lit else _toml_strings(crm.group(1))[:1]
            for rx in rxs:
                exact = gemini_exact_from_regex(rx)
                if exact is not None:
                    out.append(exact)
    return out


def gemini_prefixes_from_dir(dirpath):
    out = []
    d = Path(dirpath)
    if not d.is_dir():
        return out
    for f in sorted(d.glob("*.toml")):
        out.extend(gemini_allow_prefixes_from_text(read_text(f)))
    return out


# ---------------------------------------------------------------------------
# Coverage (true-prefix; a broader entry suppresses a narrower candidate)
# ---------------------------------------------------------------------------

def covered_by(segment: str, prefixes):
    """Return (covered, matching_entry, kind) where kind is 'exact' or 'broad'.
    A candidate is covered when an existing entry equals it or is a true token
    prefix of it (entry + ' ' is a prefix of the candidate). Every entry is
    checked: when a broad entry matches, that is the one reported, even if an
    exact entry is also present, so a broad grant is never hidden behind its
    narrower twin."""
    broad = None
    exact = None
    for p in prefixes:
        if not p:
            continue
        if segment == p:
            exact = p
            continue
        if isinstance(p, _Exact):
            continue
        if segment.startswith(p + " "):
            if broad is None or len(p) > len(broad):
                broad = p
    if broad is not None:
        return True, broad, "broad"
    if exact is not None:
        return True, exact, "exact"
    return False, None, None


def covered_by_all(segment: str, prefix_sets):
    """covered_by across several allowlists that must all allow the segment
    (one set per global config dir). Covered only when every set covers it;
    no sets means not covered. Reported as broad only when every set matched
    broadly; otherwise an exact match is reported, so a broad grant in one
    dir never reads as a grant in all of them."""
    found = None
    for prefixes in prefix_sets:
        ok, ent, kind = covered_by(segment, prefixes)
        if not ok:
            return False, None, None
        if found is None or (kind == "exact" and found[2] == "broad"):
            found = (True, ent, kind)
    return found or (False, None, None)


# ---------------------------------------------------------------------------
# Claude Code config dirs
# ---------------------------------------------------------------------------

def claude_config_dirs(environ, home: Path):
    """Return (source, listed, session) for the Claude Code global allowlists.

    listed: CLAUDE_CONFIG_DIRS, colon-separated absolute paths (the installer's
    list), in order, duplicates dropped; relative entries (a literal ~
    included, which the installer also refuses) are skipped with a warning.
    session: the dir the running session reads, CLAUDE_CONFIG_DIR when it is
    an absolute path, else ~/.claude (what Claude Code uses when it is unset).
    The baseline is listed plus session: a session outside the list (such as
    a personal ~/.claude one) still has its own allowlist checked.
    source: "CLAUDE_CONFIG_DIRS" when the list is non-empty, else "session"."""
    listed = []
    for part in environ.get("CLAUDE_CONFIG_DIRS", "").split(":"):
        part = part.strip()
        if not part:
            continue
        d = Path(part)
        if not d.is_absolute():
            sys.stderr.write("warn: CLAUDE_CONFIG_DIRS entry is not absolute, "
                             "skipped: %s\n" % part)
            continue
        if d not in listed:
            listed.append(d)
    session = home / ".claude"
    single = environ.get("CLAUDE_CONFIG_DIR", "").strip()
    if single:
        if Path(single).is_absolute():
            session = Path(single)
        else:
            sys.stderr.write("warn: CLAUDE_CONFIG_DIR is not absolute, using "
                             "%s: %s\n" % (session, single))
    source = "CLAUDE_CONFIG_DIRS" if listed else "session"
    return source, listed, session


def os_managed_settings_dir(platform=None):
    """Where Claude Code looks for file-based managed settings on this OS."""
    platform = platform or sys.platform
    if platform == "darwin":
        return Path("/Library/Application Support/ClaudeCode")
    if platform.startswith("win"):
        return Path("C:/Program Files/ClaudeCode")
    return Path("/etc/claude-code")


def claude_managed_files(environ, flags=(), platform=None, base=None):
    """Managed-settings JSON files whose permissions.allow count as global
    Claude coverage for every config dir: --managed-settings paths, then the
    colon-separated $CLAUDE_MANAGED_SETTINGS, then the OS managed-settings.json
    and managed-settings.d/*.json (sorted). Relative paths are skipped with a
    warning; duplicates dropped. A named file that is absent is kept so the
    report shows it as missing; the OS locations are listed only if present."""
    out = []

    def add(path):
        if path not in out:
            out.append(path)

    named = [(p, True) for p in flags] + [
        (p, False) for p in environ.get("CLAUDE_MANAGED_SETTINGS", "").split(os.pathsep)]
    for part, from_flag in named:
        part = part.strip()
        if not part:
            continue
        f = Path(part)
        if from_flag:
            f = f.resolve()  # a flag's relative path is relative to the CWD
        if not f.is_absolute():
            sys.stderr.write("warn: managed settings path is not absolute, "
                             "skipped: %s\n" % part)
            continue
        add(f)
    base = base or os_managed_settings_dir(platform)
    if (base / "managed-settings.json").is_file():
        add(base / "managed-settings.json")
    drop = base / "managed-settings.d"
    if drop.is_dir():
        for f in sorted(drop.glob("*.json")):
            if not f.name.startswith("."):  # hidden drop-ins aren't loaded
                add(f)
    return out


def claude_baseline_dirs(listed, session):
    """The dirs whose allowlists all have to cover a command: every listed dir
    that exists (one missing on this machine has no sessions to protect; it is
    reported, not counted), plus the session's dir, always."""
    dirs, missing = [], []
    for d in listed:
        if d == session:
            continue
        (dirs if d.is_dir() else missing).append(d)
    return dirs + [session], missing


# ---------------------------------------------------------------------------
# Repo discovery (current workspace only)
# ---------------------------------------------------------------------------

def is_git_repo(d: Path) -> bool:
    return (d / ".git").exists()


def find_repos(root: Path, max_depth: int):
    found = []

    def walk(d: Path, depth: int):
        if d.name in SKIP_DIRS:
            return
        if is_git_repo(d):
            found.append(d)
        if depth >= max_depth:
            return
        try:
            children = sorted(d.iterdir())
        except OSError:
            return
        for child in children:
            if not child.is_dir() or child.is_symlink():
                continue
            if child.name in SKIP_DIRS or child.name.startswith("."):
                continue
            walk(child, depth + 1)

    root = root.resolve()
    if root.is_dir():
        walk(root, 0)
    return found


# ---------------------------------------------------------------------------
# Candidate collection per repo
# ---------------------------------------------------------------------------

class Candidate:
    __slots__ = ("segment", "cls", "reason", "source", "evidence")

    def __init__(self, segment, cls, reason, source, evidence=None):
        self.segment = segment
        self.cls = cls
        self.reason = reason
        self.source = source
        self.evidence = evidence


def _add(cands, segment, cls, reason, source, evidence=None):
    segment = re.sub(r"\s+", " ", segment).strip()
    if not segment:
        return
    if segment in cands:
        return
    cands[segment] = Candidate(segment, cls, reason, source, evidence)


class MakeTarget:
    """One Makefile target: the targets it depends on and its recipe text."""
    __slots__ = ("prereqs", "body", "unresolved")

    def __init__(self, prereqs, body):
        self.prereqs = prereqs
        self.body = body
        self.unresolved = []  # why the Makefile around it can't be read for sure


def parse_makefile(text: str):
    """Return {target: MakeTarget} for plain-word, non-pattern targets. A target
    named by several rules gets all their prerequisites and recipes, as make
    merges them."""
    targets = {}
    lines = re.sub(r"\\\n[ \t]*", " ", text).splitlines()  # backslash-newline joins
    i = 0
    n = len(lines)
    target_re = re.compile(r"^([A-Za-z][A-Za-z0-9_-]*)\s*::?\s*(?:[^=].*)?$")
    prefix, prefix_set = "\t", False  # .RECIPEPREFIX changes it from here on
    unmodeled = []  # why no target of this Makefile can be read for sure
    while i < n:
        line = lines[i]
        pm = re.match(r"^(?:(?:override|export|private)\s+)*\.RECIPEPREFIX\s*(::?=|\?=|\+=|!=|=)\s*(.*)$",
                      line)
        vm = re.match(r"^(?:(?:override|export|private)\s+)*([A-Za-z_][\w.-]*)\s*(?:::?|\?|\+|!)?=\s*(.*)$",
                      line)
        if vm and not pm:
            name, value = vm.groups()
            if name == "MAKE" or _MAKE_TOKEN.search(value) or re.search(r"\$[({]MAKE[)}]", value):
                unmodeled.append("a variable holds a make command (%s)" % name)
            elif name == "MAKEFILES" or (name in ("MAKEFLAGS", "MFLAGS", "GNUMAKEFLAGS")
                                         and any(map(_MAKE_ELSEWHERE.match, value.split()))):
                unmodeled.append("%s points make at another directory or Makefile" % name)
        if pm:
            op, value = pm.groups()
            if op == "!=" or value.startswith(("$", "#")):
                unmodeled.append(".RECIPEPREFIX is set to a value the scout can't read")
            elif op in ("?=", "+=") and prefix_set:
                pass  # ?= keeps a set value; += appends, and the first character is the prefix
            else:
                prefix, prefix_set = value[:1] or "\t", bool(value)
            i += 1
            continue
        m = target_re.match(line)
        # A target line has a colon that is not part of := / ::= assignment.
        if m and ":" in line and not re.search(r":=", line):
            name = m.group(1)
            head, _, inline = line.split(":", 1)[1].lstrip(":").partition(";")
            prereqs = head.split("#", 1)[0].replace("|", " ").split()
            body = [inline.strip()] if inline.strip() else []
            j = i + 1
            while j < n:
                if lines[j].startswith(prefix):
                    body.append(lines[j][len(prefix):].strip())
                    j += 1
                    continue
                # Blank and comment lines don't end a recipe; the next recipe line may follow.
                k = j
                while k < n and (not lines[k].strip() or lines[k].startswith("#")):
                    k += 1
                if k > j and k < n and lines[k].startswith(prefix):
                    j = k
                else:
                    break
            if name in targets:
                targets[name].prereqs += prereqs
                targets[name].body = "\n".join(filter(None, [targets[name].body, *body]))
            else:
                targets[name] = MakeTarget(prereqs, "\n".join(body))
            i = j
            continue
        i += 1
    if unmodeled:
        for t in targets.values():
            t.unresolved.append(unmodeled[0])
    # Drop Make's special/internal pseudo-targets.
    for special in ("PHONY", "DEFAULT_GOAL", "SUFFIXES", "PRECIOUS", "SILENT"):
        targets.pop(special, None)
    return {k: v for k, v in targets.items() if not k.startswith(".")}


# Most dangerous last. A make target takes the highest class it reaches through
# its prerequisites and recursive make calls (reference.md section 1). Unclassified
# sits between Build & test and the never-propose classes: it is withheld, but a
# definite never-propose class tells the reader more.
MAKE_CLASS_ORDER = [INSPECT, BUILD, UNCLASSIFIED, LONG, DESTRUCTIVE, SENSITIVE, REMOTE]
_MAKE_RANK = {c: i for i, c in enumerate(MAKE_CLASS_ORDER)}

_MAKE_WORDS = {"make", "gmake", "__MAKE__"}
_SHELLS = {"sh", "bash", "zsh", "dash", "ksh", "eval"}
# Commands that name make without running it.
_NOT_RUN = {"echo", "printf", "which", "type", "git", "grep", "rg", "test", "[",
            "apt", "apt-get", "brew", "yum", "dnf", "apk", "pacman"}
_MAKE_TOKEN = re.compile(r"(?<![\w.-])(?:g?make|__MAKE__)(?![\w.-])")
# make options that point it at another directory or Makefile, or add rules.
_MAKE_ELSEWHERE = re.compile(
    r"^(?:-[^-=\s]*[CfIE]|--(?:directory|file|makefile|include-dir|eval)(?:=.*)?)")


def _shell_commands(line: str):
    """Split a recipe line into commands, each a list of words with the quotes
    removed. Commands end at ; & | ( ) ` and $( outside single quotes."""
    cmds, words, buf, in_word, quote = [], [], [], False, None
    i = 0
    while i < len(line):
        c = line[i]
        end_word = end_cmd = False
        if quote == "'":
            if c == "'":
                quote = None
            else:
                buf.append(c)
        elif c == "\\" and i + 1 < len(line):
            buf.append(line[i + 1])
            in_word = True
            i += 1
        elif quote == '"' and c == '"':
            quote = None
        elif c == "`" or line.startswith("$(", i):
            end_cmd = True
            i += c == "$"
        elif quote == '"':
            buf.append(c)
        elif c == "#" and not in_word:
            break  # an unquoted # at the start of a word begins a comment
        elif c in "'\"":
            quote, in_word = c, True
        elif c.isspace():
            end_word = True
        elif c in ";&|()":
            end_cmd = True
        else:
            buf.append(c)
            in_word = True
        if (end_word or end_cmd) and in_word:
            words.append("".join(buf))
            buf, in_word = [], False
        if end_cmd and words:
            cmds.append(words)
            words = []
        i += 1
    if in_word:
        words.append("".join(buf))
    if words:
        cmds.append(words)
    return cmds


def _flatten_expansions(text: str):
    """Make expands $(...) and ${...} before the shell runs; a shell substitution is
    written $$(...). Replace each expansion with the word __VAR__, so one glued to a
    target word (`test$(T)`, `test$(call t)`) keeps the word whole, and turn
    $(shell cmd) into a backtick substitution so cmd is still read. Returns
    (text, reasons): reasons names an expansion that holds a make call, which can't
    be followed."""
    out, reasons, i = [], [], 0
    while i < len(text):
        if text.startswith("$$", i):
            out.append("$$")
            i += 2
        elif text[i] == "$" and text[i + 1:i + 2] in ("(", "{"):
            opener = text[i + 1]
            closer = ")" if opener == "(" else "}"
            depth, j = 1, i + 2
            while j < len(text) and depth:
                depth += (text[j] == opener) - (text[j] == closer)
                j += 1
            inner = text[i + 2:j - 1] if depth == 0 else text[i + 2:]
            glued = any(c and (c.isalnum() or c in "-_./") for c in (text[i - 1:i], text[j:j + 1]))
            if inner.startswith("shell ") and not glued:
                flat, why = _flatten_expansions(inner[6:])
                out.append("`" + flat + "`")
                reasons += why
            else:
                if _MAKE_TOKEN.search(inner):
                    reasons.append("make runs inside a make expansion")
                out.append("__VAR__")
            i = j
        else:
            out.append(text[i])
            i += 1
    return "".join(out), reasons


# Words that can stand before the command in a shell command: if cd sub; then make x.
_CONTROL = {"if", "then", "else", "elif", "do", "while", "until", "!", "{", "time"}


def _command_words(words):
    """The command and its arguments, after control words, VAR=value words and
    redirections: `if VAR=1 >log cd sub` is `cd sub`."""
    i = 0
    while i < len(words):
        w = words[i]
        if w in _CONTROL or re.match(r"^[A-Za-z_]\w*=", w):
            i += 1
        elif re.match(r"^\d*[<>]", w):
            i += 2 if re.fullmatch(r"\d*[<>]+", w) else 1  # `>` takes the next word; `>log` doesn't
        else:
            break
    return words[i:]


def _make_option_env(words) -> bool:
    """True if a word sets what make reads from the environment to point it elsewhere:
    MAKEFLAGS=-C sub, MAKEFILES=x, MAKE=x."""
    for w in words:
        m = re.match(r"^(MAKEFLAGS|MFLAGS|GNUMAKEFLAGS|MAKEFILES|MAKE)=(.*)$", w, re.S)
        if m and (m.group(1) in ("MAKEFILES", "MAKE")
                  or any(map(_MAKE_ELSEWHERE.match, m.group(2).split()))):
            return True
    return False


def _base(word: str) -> str:
    """The command name of a word: /usr/bin/make is make."""
    return word.rsplit("/", 1)[-1]


def _make_calls(body: str):
    """The targets a recipe passes to make, and why any call can't be followed:
    (targets, unresolved reasons). A call is followed only when it names targets
    of this Makefile: -C, -f, -I and --eval, or a cd before it, point elsewhere."""
    targets, unresolved = [], []
    moved = env_opts = False
    text = body.replace("$(MAKE)", "__MAKE__").replace("${MAKE}", "__MAKE__")
    text, reasons = _flatten_expansions(text)
    unresolved += reasons
    for line in text.splitlines():
        for words in _shell_commands(line.lstrip("@-+ \t")):
            lead = _command_words(words)
            env_opts = env_opts or _make_option_env(words)
            if not lead:
                continue
            head = lead[0]
            if head in ("cd", "pushd", "popd"):
                moved = True  # also covers .ONESHELL, where the cd outlasts its line
                continue
            if head in _NOT_RUN:
                continue
            # The first make word is the call, whatever wraps it: timeout, nice -n 5,
            # env -u X, a leading redirection, /usr/bin/make.
            at = next((k for k, w in enumerate(words) if _base(w) in _MAKE_WORDS), None)
            before = words if at is None else words[:at]
            if any(_base(w) in _SHELLS for w in before) and any(map(_MAKE_TOKEN.search, words)):
                unresolved.append("make runs inside a shell string")
                continue
            if at is None:
                continue
            args = words[at + 1:]
            found, i = [], 0
            while i < len(args):
                a, i = args[i], i + 1
                if re.match(r"^\d*[<>]", a):
                    break  # a redirection: the rest isn't make's
                if _MAKE_ELSEWHERE.match(a):
                    found = None
                    unresolved.append("recursive make with %s runs in another "
                                      "directory or Makefile" % a.split("=")[0])
                    break
                if a in ("-j", "--jobs", "-l", "--load-average") \
                        and i < len(args) and args[i].isdigit():
                    i += 1
                elif not a.startswith("-") and "=" not in a:
                    found.append(a)
            if env_opts and found is not None:
                unresolved.append("make options are set in the environment (MAKEFLAGS and the like)")
            elif moved and found is not None:
                unresolved.append("make runs after a cd, in another directory")
            elif found:
                targets += found
            elif found is not None:
                unresolved.append("make with no target runs the default goal")
    return targets, unresolved


def classify_make_target(name: str, targets):
    """Return (class, reason, path) for make target *name*: the most dangerous
    class among the target and everything it reaches through prerequisites and
    `make`/`$(MAKE)` calls to targets of this Makefile. A reference that can't be
    resolved (a file or variable prerequisite, a target not defined here, a call
    into another directory) counts as Unclassified. *path* is the chain of targets
    from *name* to where the class came from."""
    best = [None]  # (rank, class, reason, path)

    def consider(cls, reason, path):
        if best[0] is None or _MAKE_RANK[cls] > best[0][0]:
            best[0] = (_MAKE_RANK[cls], cls, reason, path)

    seen = {name}
    queue = [(name, (name,))]
    while queue:
        node, path = queue.pop(0)
        target = targets[node]
        cls, why = _classify_text(node, target.body)
        consider(cls, why if len(path) == 1
                 else "reached via %s: %s" % (" -> ".join(path), why), path)
        calls, unresolved = _make_calls(target.body)
        for why in unresolved + target.unresolved:
            consider(UNCLASSIFIED, "%s (%s)" % (why, " -> ".join(path)), path)
        for ref in target.prereqs + calls:
            if ref not in targets:
                consider(UNCLASSIFIED,
                         "`%s` is not a target of this Makefile (%s)" % (ref, " -> ".join(path)),
                         path)
            elif ref not in seen:  # also what stops a cycle
                seen.add(ref)
                queue.append((ref, path + (ref,)))
    _, cls, reason, path = best[0]
    return cls, reason, path


def collect_makefile(repo: Path, cands, stacks):
    mk = repo / "Makefile"
    if not mk.is_file():
        mk = repo / "makefile"
    if not mk.is_file():
        return
    stacks.add("make")
    targets = parse_makefile(read_text(mk))
    for name in sorted(targets):
        cls, reason, path = classify_make_target(name, targets)
        seg = "make %s" % name
        ev = None
        if cls == UNCLASSIFIED:
            ev = "Makefile target `%s`: %s\nrecipe:\n%s" % (
                name, reason, targets[name].body or "(empty recipe)")
            if targets[name].prereqs:
                ev += "\nprerequisites: %s" % " ".join(targets[name].prereqs)
            if path[-1] != name:
                ev += "\nreached target `%s` recipe:\n%s" % (
                    path[-1], targets[path[-1]].body or "(empty recipe)")
        _add(cands, seg, cls, reason, "Makefile:%s" % name, ev)


def detect_node_pm(repo: Path) -> str:
    if (repo / "pnpm-lock.yaml").is_file():
        return "pnpm"
    if (repo / "yarn.lock").is_file():
        return "yarn"
    if (repo / "package-lock.json").is_file():
        return "npm"
    return "npm"


def collect_package_json(repo: Path, cands, stacks):
    pkg_files = [repo / "package.json"]
    for sub in ("packages", "apps"):
        d = repo / sub
        if d.is_dir():
            for child in sorted(d.iterdir()):
                if child.is_dir() and (child / "package.json").is_file():
                    pkg_files.append(child / "package.json")
    pm = detect_node_pm(repo)
    for pf in pkg_files:
        if not pf.is_file():
            continue
        data = load_json_lenient(pf)
        if not isinstance(data, dict):
            continue
        scripts = data.get("scripts")
        if not isinstance(scripts, dict):
            continue
        stacks.add("node")
        rel = pf.parent.relative_to(repo)
        prefix = "" if str(rel) == "." else "%s: " % rel
        for sname, sval in sorted(scripts.items()):
            sval = sval if isinstance(sval, str) else ""
            cls, reason = _classify_text(sname, sval)
            seg = ("%s test" % pm) if sname == "test" else ("%s run %s" % (pm, sname))
            ev = None
            if cls == UNCLASSIFIED:
                ev = "%spackage.json script `%s` = %s" % (prefix, sname, sval or "(empty)")
            _add(cands, seg, cls, reason, "package.json:%s%s" % (prefix, sname), ev)


def collect_python(repo: Path, cands, stacks):
    pyproject = repo / "pyproject.toml"
    reqs = list(repo.glob("requirements*.txt"))
    has_tests = (repo / "tests").is_dir() or (repo / "test").is_dir()
    if not (pyproject.is_file() or reqs or has_tests or (repo / "setup.cfg").is_file()):
        return
    stacks.add("python")
    text = read_text(pyproject)
    for r in reqs:
        text += "\n" + read_text(r)
    text += "\n" + read_text(repo / "setup.cfg")
    tl = text.lower()
    if "pytest" in tl or has_tests:
        _add(cands, "pytest", BUILD, "python test runner", "python:pytest")
    if "ruff" in tl:
        _add(cands, "ruff check", BUILD, "python linter", "python:ruff")
    if "mypy" in tl:
        _add(cands, "mypy", BUILD, "python type checker", "python:mypy")
    if "pyright" in tl:
        _add(cands, "pyright", BUILD, "python type checker", "python:pyright")
    if "black" in tl:
        _add(cands, "black --check", BUILD, "python formatter (check)", "python:black")
    if "isort" in tl:
        _add(cands, "isort --check", BUILD, "python import sort (check)", "python:isort")
    if "[tool.uv]" in text or (repo / "uv.lock").is_file():
        _add(cands, "uv lock --check", INSPECT, "uv lockfile check", "python:uv")
    # [project.scripts] console entrypoints — arbitrary behavior, deep-eval.
    m = re.search(r"(?ms)^\[project\.scripts\]\s*(.*?)(?:^\[|\Z)", text)
    if m:
        for em in re.finditer(r'(?m)^\s*([A-Za-z0-9_.-]+)\s*=\s*"([^"]+)"', m.group(1)):
            ename, etarget = em.group(1), em.group(2)
            _add(cands, ename, UNCLASSIFIED, "console entrypoint (unknown behavior)",
                 "python:[project.scripts]:%s" % ename,
                 "pyproject [project.scripts]: %s = %s" % (ename, etarget))


def collect_go(repo: Path, cands, stacks):
    if not (repo / "go.mod").is_file():
        return
    stacks.add("go")
    _add(cands, "go build ./...", BUILD, "go build", "go:build")
    _add(cands, "go test ./...", BUILD, "go test", "go:test")
    _add(cands, "go vet ./...", INSPECT, "go vet (static analysis)", "go:vet")


def collect_rust(repo: Path, cands, stacks):
    if not (repo / "Cargo.toml").is_file():
        return
    stacks.add("rust")
    _add(cands, "cargo build", BUILD, "cargo build", "rust:build")
    _add(cands, "cargo test", BUILD, "cargo test", "rust:test")
    _add(cands, "cargo clippy", BUILD, "cargo lint", "rust:clippy")
    _add(cands, "cargo fmt --check", INSPECT, "cargo format (check)", "rust:fmt")


def collect_dotnet(repo: Path, cands, stacks):
    has = list(repo.glob("*.sln")) or list(repo.glob("*.csproj")) \
        or list(repo.glob("**/*.csproj"))
    if not has:
        return
    stacks.add("dotnet")
    _add(cands, "dotnet build", BUILD, "dotnet build", "dotnet:build")
    _add(cands, "dotnet test", BUILD, "dotnet test", "dotnet:test")
    _add(cands, "dotnet format --verify-no-changes", INSPECT,
         "dotnet format (check)", "dotnet:format")


def collect_swift(repo: Path, cands, stacks):
    has_spm = (repo / "Package.swift").is_file()
    xcodeproj = list(repo.glob("*.xcodeproj")) or list(repo.glob("*.xcworkspace"))
    if not (has_spm or xcodeproj):
        return
    stacks.add("swift")
    if has_spm:
        _add(cands, "swift build", BUILD, "swift build", "swift:build")
        _add(cands, "swift test", BUILD, "swift test", "swift:test")
        _add(cands, "swift package describe", INSPECT, "spm describe", "swift:describe")
    if xcodeproj:
        _add(cands, "xcodebuild -list", INSPECT, "list schemes/targets", "swift:xcodebuild-list")
        _add(cands, "xcodebuild build", BUILD, "xcodebuild build", "swift:xcodebuild-build")
        _add(cands, "xcodebuild test", BUILD, "xcodebuild test", "swift:xcodebuild-test")


def collect_gradle(repo: Path, cands, stacks):
    if not (list(repo.glob("build.gradle*")) or list(repo.glob("settings.gradle*"))):
        return
    stacks.add("gradle")
    g = "./gradlew" if (repo / "gradlew").is_file() else "gradle"
    _add(cands, "%s tasks" % g, INSPECT, "list gradle tasks", "gradle:tasks")
    _add(cands, "%s test" % g, BUILD, "gradle test", "gradle:test")
    _add(cands, "%s build" % g, BUILD, "gradle build", "gradle:build")
    _add(cands, "%s check" % g, BUILD, "gradle check", "gradle:check")


def collect_terraform(repo: Path, cands, stacks):
    if not list(repo.glob("*.tf")) and not list(repo.glob("**/*.tf")):
        return
    stacks.add("terraform")
    _add(cands, "terraform validate", BUILD, "terraform validate", "terraform:validate")
    _add(cands, "terraform plan", INSPECT, "terraform plan (read-only diff)", "terraform:plan")
    _add(cands, "terraform fmt -check", INSPECT, "terraform format (check)", "terraform:fmt")


SCRIPT_RUNNERS = {
    ".mjs": "node", ".cjs": "node", ".js": "node", ".ts": "node",
    ".py": "python3", ".sh": "bash", ".bash": "bash", ".rb": "ruby",
}


def collect_scripts(repo: Path, cands, stacks):
    for sub in ("scripts", "bin", "tools"):
        d = repo / sub
        if not d.is_dir():
            continue
        for f in sorted(d.iterdir()):
            if not f.is_file():
                continue
            runner = SCRIPT_RUNNERS.get(f.suffix)
            if not runner:
                continue
            stacks.add("scripts")
            rel = f.relative_to(repo)
            head = "\n".join(read_text(f).splitlines()[:60])
            cls, reason = _classify_text(f.stem, head)
            seg = "%s %s" % (runner, rel)
            ev = None
            if cls == UNCLASSIFIED:
                ev = "script %s (first 60 lines):\n%s" % (rel, head)
            _add(cands, seg, cls, reason, "script:%s" % rel, ev)


COLLECTORS = [
    collect_makefile, collect_package_json, collect_python, collect_go,
    collect_rust, collect_dotnet, collect_swift, collect_gradle,
    collect_terraform, collect_scripts,
]


# ---------------------------------------------------------------------------
# Per-repo analysis
# ---------------------------------------------------------------------------

def repo_per_harness_files(repo: Path):
    return {
        "cursor_ide": repo / ".cursor" / "permissions.json",
        "grok": repo / ".grok" / "config.toml",
        "claude": repo / ".claude" / "settings.json",
        "gemini": repo / ".gemini" / "policies",
    }


def repo_prefixes(repo: Path):
    f = repo_per_harness_files(repo)
    return {
        "cursor_ide": cursor_ide_prefixes(f["cursor_ide"]),
        "grok": grok_prefixes_from_toml(f["grok"]),
        "claude": permissions_allow_prefixes(f["claude"]),
        "gemini": gemini_prefixes_from_dir(f["gemini"]),
    }


def analyze_repo(repo: Path, global_prefixes, repo_root_for_rel):
    cands = {}
    stacks = set()
    for collector in COLLECTORS:
        try:
            collector(repo, cands, stacks)
        except Exception as exc:  # never let one bad repo abort the scan
            sys.stderr.write("warn: %s failed on %s: %s\n"
                             % (collector.__name__, repo, exc))

    rpref = repo_prefixes(repo)
    per_repo_meta = {}
    files = repo_per_harness_files(repo)
    for h in HARNESSES:
        per_repo_meta[h] = {
            "path": str(files[h]),
            "exists": files[h].exists(),
            "count": len(rpref[h]),
        }

    group1, group2, excluded, unclassified = [], [], [], []

    for seg in sorted(cands):
        c = cands[seg]
        if c.cls == UNCLASSIFIED:
            unclassified.append({
                "segment": seg,
                "source": c.source,
                "reason": c.reason,
                "evidence": c.evidence or "",
            })
            continue
        if c.cls in NEVER_CLASSES:
            excluded.append({
                "segment": seg,
                "class": c.cls,
                "source": c.source,
                "reason": "not proposed - class: %s (%s)" % (c.cls, c.reason),
            })
            continue

        # proposable: compute coverage
        cov = {}
        for h in HARNESSES:
            ok, ent, kind = covered_by_all(
                seg, [g + rpref[h] for g in global_prefixes[h]])
            cov[h] = {"covered": ok, "by": ent, "kind": kind}
        present = [h for h in HARNESSES if cov[h]["covered"]]
        missing = [h for h in HARNESSES if not cov[h]["covered"]]

        if not missing:
            continue  # fully covered everywhere

        notes = []
        for h in present:
            if cov[h]["kind"] == "broad":
                notes.append("suppressed in %s by broad prefix '%s'" % (h, cov[h]["by"]))

        entry = {
            "segment": seg,
            "class": c.cls,
            "source": c.source,
            "missing_harnesses": missing,
        }
        if not present:
            group1.append(entry)
        else:
            entry["present_harnesses"] = present
            entry["coverage_notes"] = notes
            group2.append(entry)

    return {
        "path": str(repo),
        "name": repo.name,
        "stacks": sorted(stacks),
        "per_repo_allowlists": per_repo_meta,
        "group1": group1,
        "group2": group2,
        "excluded": excluded,
        "unclassified": unclassified,
    }


# ---------------------------------------------------------------------------
# Global-promotion candidates
# ---------------------------------------------------------------------------

def compute_global_promotions(repos_out, global_prefixes):
    seg_to_repos = {}
    seg_to_class = {}
    for r in repos_out:
        for entry in r["group1"] + r["group2"]:
            seg = entry["segment"]
            seg_to_repos.setdefault(seg, set()).add(r["name"])
            seg_to_class.setdefault(seg, entry["class"])
    promotions = []
    for seg in sorted(seg_to_repos):
        repos = sorted(seg_to_repos[seg])
        if len(repos) < 2:
            continue
        missing_global = []
        for h in HARNESSES:
            ok, _, _ = covered_by_all(seg, global_prefixes[h])
            if not ok:
                missing_global.append(h)
        if not missing_global:
            continue
        promotions.append({
            "segment": seg,
            "class": seg_to_class[seg],
            "repos": repos,
            "missing_global_harnesses": missing_global,
        })
    return promotions


# ---------------------------------------------------------------------------
# Summary rendering
# ---------------------------------------------------------------------------

def render_summary_md(result) -> str:
    lines = []
    lines.append("# Allowlist proposal (%s)" % result["generated"])
    lines.append("")
    lines.append("_Transient report — the harness allowlist files remain the "
                 "source of truth. Allow-only; nothing was written._")
    lines.append("")
    lines.append("Workspace roots: %s" % ", ".join(result["workspace_roots"]))
    lines.append("")
    claude = result["global_allowlists"]["claude"]
    lines.append("Claude config dirs (from %s plus this session's %s; a command "
                 "is global only when every dir allows it): %s" % (
                     claude["source"], claude["session_dir"],
                     ", ".join("%s (%s)" % (d["path"], d["count"] if d["exists"]
                                            else "no settings.json")
                               for d in claude["dirs"])))
    if claude["managed"]:
        lines.append("Claude managed settings (count for every dir): %s" % ", ".join(
            "%s (%s)" % (m["path"], m["count"] if m["exists"] else "missing")
            for m in claude["managed"]))
    else:
        lines.append("Claude managed settings: none found, so org rules are "
                     "not counted (see reference.md section 6)")
    if claude["missing_dirs"]:
        lines.append("Listed but missing on this machine, not counted: %s"
                     % ", ".join(claude["missing_dirs"]))
    lines.append("")
    for r in result["repos"]:
        lines.append("## %s" % r["path"])
        lines.append("")
        lines.append("Stacks: %s" % (", ".join(r["stacks"]) or "(none detected)"))
        lines.append("")
        if r["group1"]:
            lines.append("### Group 1 — missing from every harness (add to all)")
            for e in r["group1"]:
                lines.append("- `%s`  _(%s; %s)_" % (e["segment"], e["class"], e["source"]))
            lines.append("")
        if r["group2"]:
            lines.append("### Group 2 — drift (add only to missing harnesses)")
            for e in r["group2"]:
                lines.append("- `%s`  _(%s)_ — have: %s; add to: %s"
                             % (e["segment"], e["class"],
                                ", ".join(e.get("present_harnesses", [])),
                                ", ".join(e["missing_harnesses"])))
                for note in e.get("coverage_notes", []):
                    lines.append("    - note: %s" % note)
            lines.append("")
        if r["unclassified"]:
            lines.append("### Unclassified — needs agent deep-eval (omitted for now)")
            for e in r["unclassified"]:
                lines.append("- `%s`  _(%s)_" % (e["segment"], e["source"]))
            lines.append("")
        if r["excluded"]:
            lines.append("### Excluded — never proposed")
            for e in r["excluded"]:
                lines.append("- `%s` — %s" % (e["segment"], e["reason"]))
            lines.append("")
    if result["global_promotion_candidates"]:
        lines.append("## Global-promotion candidates (recur across repos)")
        for e in result["global_promotion_candidates"]:
            lines.append("- `%s`  _(%s)_ — repos: %s; missing globally from: %s"
                         % (e["segment"], e["class"], ", ".join(e["repos"]),
                            ", ".join(e["missing_global_harnesses"])))
        lines.append("")
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Scan the current workspace's git repos and propose safe, "
                    "agent-runnable commands missing from the existing allowlists.")
    parser.add_argument("roots", nargs="*", default=["."],
                        help="workspace roots to scan (default: current dir)")
    parser.add_argument("--max-depth", type=int, default=DEFAULT_MAX_DEPTH,
                        help="how many levels below each root to search for "
                             "nested git repos (default: %d)" % DEFAULT_MAX_DEPTH)
    parser.add_argument("--summary-dir", default=".scratch",
                        help="directory for the human-readable summary "
                             "(default: .scratch under CWD)")
    parser.add_argument("--managed-settings", action="append", default=[],
                        metavar="FILE",
                        help="Claude Code managed-settings JSON file whose "
                             "permissions.allow counts as global coverage "
                             "(repeatable; also $CLAUDE_MANAGED_SETTINGS, "
                             "colon-separated)")
    parser.add_argument("--no-summary", action="store_true",
                        help="emit JSON only; do not write a summary file")
    args = parser.parse_args(argv)

    home = Path.home()
    cursor_home = Path(os.environ.get("CURSOR_DATA_HOME", str(home / ".cursor")))
    gemini_home = Path(os.environ.get("GEMINI_DATA_HOME", str(home / ".gemini")))
    grok_home = Path(os.environ.get("GROK_DATA_HOME", str(home / ".grok")))
    try:
        import tomllib  # noqa: F401
    except ImportError:
        if grok_home.is_dir():
            sys.stderr.write("warn: Python %d.%d has no tomllib (3.11+); no "
                             "grok allow counts as covered\n" % sys.version_info[:2])
    claude_source, claude_listed, claude_session = claude_config_dirs(os.environ, home)
    claude_dirs, claude_missing = claude_baseline_dirs(claude_listed, claude_session)
    for d in claude_missing:
        sys.stderr.write("warn: listed Claude config dir does not exist, "
                         "not counted: %s\n" % d)

    managed_files = claude_managed_files(
        os.environ, args.managed_settings,
        base=Path(os.environ["CLAUDE_MANAGED_SETTINGS_DIR"])
        if os.environ.get("CLAUDE_MANAGED_SETTINGS_DIR") else None)
    for f in managed_files:
        if f.is_file() and not isinstance(load_json_lenient(f), dict):
            sys.stderr.write("warn: managed settings file is not a JSON "
                             "object, no rules counted: %s\n" % f)
    managed_prefixes = [permissions_allow_prefixes(f) for f in managed_files]
    managed_flat = [p for ps in managed_prefixes for p in ps]

    # One list of files per harness; a command is covered globally only when
    # every file in its harness's list covers it.
    global_files = {
        "cursor_ide": [cursor_home / "permissions.json"],
        "grok": [grok_home],
        "claude": [d / "settings.json" for d in claude_dirs],
        "gemini": [gemini_home / "policies"],
    }
    readers = {
        "cursor_ide": cursor_ide_prefixes,
        "grok": grok_home_prefixes,
        "claude": permissions_allow_prefixes,
        "gemini": gemini_prefixes_from_dir,
    }
    global_prefixes = {
        h: [readers[h](f) for f in global_files[h]] for h in HARNESSES
    }
    own_counts = [len(ps) for ps in global_prefixes["claude"]]
    # Managed rules apply under every config dir, so they join each dir's set
    # before the every-dir intersection.
    global_prefixes["claude"] = [ps + managed_flat
                                 for ps in global_prefixes["claude"]]

    def file_meta(f, prefixes):
        return {"path": str(f), "exists": f.exists(), "count": len(prefixes)}

    global_meta = {}
    for h in HARNESSES:
        if h == "claude":
            global_meta[h] = {
                "source": claude_source,
                "session_dir": str(claude_session),
                "dirs": [{"path": str(f), "exists": f.exists(), "count": n}
                         for f, n in zip(global_files[h], own_counts)],
                "managed": [file_meta(f, p) for f, p
                            in zip(managed_files, managed_prefixes)],
                "missing_dirs": [str(d) for d in claude_missing],
            }
        else:
            global_meta[h] = file_meta(global_files[h][0], global_prefixes[h][0])

    # Enumerate repos (dedup by resolved path; stable order).
    seen = set()
    repos = []
    for root in args.roots:
        for repo in find_repos(Path(root), args.max_depth):
            rp = repo.resolve()
            if rp in seen:
                continue
            seen.add(rp)
            repos.append(rp)
    repos.sort(key=lambda p: str(p))

    repos_out = [analyze_repo(repo, global_prefixes, repo) for repo in repos]
    promotions = compute_global_promotions(repos_out, global_prefixes)

    result = {
        "version": 2,
        "generated": random.choice(SUMMARY_WORDS),
        "workspace_roots": [str(Path(r).resolve()) for r in args.roots],
        "harnesses": HARNESSES,
        "global_allowlists": global_meta,
        "repos": repos_out,
        "global_promotion_candidates": promotions,
        "summary_path": None,
    }

    if not args.no_summary:
        summary_dir = Path(args.summary_dir)
        try:
            summary_dir.mkdir(parents=True, exist_ok=True)
            spath = summary_dir / ("allowlist-proposal-%s.md" % result["generated"])
            spath.write_text(render_summary_md(result), encoding="utf-8")
            result["summary_path"] = str(spath)
            sys.stderr.write("summary written to %s\n" % spath)
        except OSError as exc:
            sys.stderr.write("warn: could not write summary: %s\n" % exc)

    json.dump(result, sys.stdout, indent=2, sort_keys=False)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
