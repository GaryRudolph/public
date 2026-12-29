#!/usr/bin/env python3
"""The merge gate: whether the root may merge one PR. It can only decline.

    merge_gate.py --repo OWNER/REPO --pr N            check
    merge_gate.py --repo OWNER/REPO --pr N --merge    check again, then squash-merge that head if it clears
    merge_gate.py --floor                             print the risk-floor path table and the prose carve-out

Prints one JSON object (scripts.md "The merge gate"): `clears`, the PR's
`head_sha`, `base`, the run's `identity`, the PR body's `tier` and `risk_tags`,
the `merge_deploys` and `merge_prose` values, the `carved_out` paths (and a
`carved_out_total` when that list is cut short), and
`refusals`: one entry per reason, each with a `class` that says what the root
does (`not-ready`, `owner`, `one-way`). Exit 0 clears, 1 refuses, 2 means a
read or the merge call failed (`refusals` then holds one `error` entry). With
--merge and a refusal nothing is merged. A PR in a GitHub native stack (the PR carries a `stack` object, or
`GET repos/{repo}/stacks?pull_request=N` lists an open stack with it) merges through the asynchronous merge
endpoint, `PUT repos/{repo}/pulls/{n}/merge-async`, which GitHub's docs say is the only API that merges a stacked
PR (docs.github.com/en/pull-requests/reference/stacked-pull-requests-apis-and-webhooks): still squash only, at the
checked head, with `merge_action: direct_merge` (never a merge queue) and no `bypass_rules`, then one read of
`merge-async/{uuid}` at a time until it says `merged`. The `base` refusal keeps this to the bottom layer: a layer
above one has a base that isn't the default branch, and merging a layer merges every layer below it.

Every fact comes from GitHub's REST API through `gh api` (a cloud proxy
refuses GraphQL): the PR, every page of its files with their patches, check
runs and statuses on the head, reviews, review comments, the timeline's review
requests, the login `gh api user` returns, the repo's default branch and
`AGENTS.md` at that branch's head (never the PR's own copy). From the PR it
reads two texts: its `Review tier:` line (outside code fences), the leading
tier and the risk tags anywhere on it, which can only refuse; and, with the
carve-out on, each changed SKILL.md or Cursor rule at the PR head, whose
content only decides where its frontmatter ends, so a read can keep a path on
the floor but never clear one the rest refuses. The risk floor is computed from
paths and patches. A repo can lower it in one place only: `Merge prose rules:
yes` in that `AGENTS.md` lifts the `auth` class from Markdown and the
`agent-rules` class from agent-rule Markdown outside the enforcement folders,
when the patch is readable and not a symlink's shape, a SKILL.md or Cursor rule
is not renamed, and its edit is below its frontmatter (the carve-out below);
every other class and path stays.

The command line is the only input. The API callable is an argument of
gate() and main() so tests can pass a fake; the CLI entry never does, and
no variable or PR text switches it.

Standard library only; runs on Python 3.9.
"""

import argparse
import base64
import json
import re
import subprocess
import sys
import time
import urllib.parse

PER_PAGE = 100
MAX_PAGES = 100
FILE_PAGES = 30  # GitHub lists at most 3,000 files of a PR
DETAIL_MAX = 300
LIST_MAX = 50  # paths per risk_floor entry and its not_carved; a longer list adds paths_total / not_carved_total
CARVED_MAX = 200  # carved_out paths; a longer list adds carved_out_total
POLL_TRIES = 30  # reads of an asynchronous merge's result, POLL_SECONDS apart, before the merge counts as unconfirmed
POLL_SECONDS = 2

TIERS = ("study", "check", "skim", "skip")
CARVED_TIERS = ("skim", "check")  # the only tiers at which a PR with carved-out prose clears: a person reads a rule edit
RISK_TAGS = ("security", "financial", "pii", "concurrency", "hotspot")  # review.md "Risk tags"; orchestrate_check.py keeps them equal
TAG = r"\[[ \t]*([A-Za-z-]+)[ \t]*\]"  # one bracketed tag; its name is the group
PASSED = {"success", "neutral", "skipped"}  # any other conclusion (failure, cancelled, timed_out, ...) fails

# reason -> class, in the order the refusals are listed (scripts.md "Refusals").
REASONS = {
    "not_open": "not-ready", "draft": "not-ready", "base": "not-ready", "conflict": "not-ready",
    "ci": "not-ready", "threads": "not-ready", "review_pending": "not-ready",
    "changes_requested": "owner", "author": "owner", "tier": "owner", "risk_tag": "owner",
    "risk_floor": "owner", "deploys_undeclared": "owner", "deploys": "one-way",
    "files_incomplete": "owner", "error": "owner",
}

# The risk floor. Patterns are globs matched case-insensitively against the whole path and
# anchored at a directory boundary on the left, so `package.json` matches `web/package.json`
# and `infra/**` matches `services/api/infra/x.tf` (over-matching only sends a PR to the Owner).
# `*` stays inside one path segment, `**` crosses them.
FLOOR = [
    ("dependencies", "owner", [
        "package.json", "*.lock", "*-lock.*", "bun.lock*", "pyproject.toml", "requirements*.txt", "go.mod",
        "go.sum", "Cargo.toml", "Gemfile*", "Package.swift", "Package.resolved", "*.gradle*", "gradle/**",
        "pom.xml", ".tool-versions", ".python-version", ".nvmrc", ".terraform-version", "vendor/**",
        ".gitmodules", "setup.py", "setup.cfg", "Pipfile*", "constraints*.txt", "requirements/**", "go.work*",
        "Podfile*", "Cartfile*", "*.gemspec", ".yarnrc*", "pip.conf", "uv.toml", "npm-shrinkwrap.json", "pnpm-workspace.yaml",
        "requirements.in", "*.pbxproj"]),
    ("ci", "owner", [".github/**", ".gitlab-ci.yml", ".circleci/**", "CODEOWNERS", ".pre-commit-config.yaml"]),
    ("migrations", "one-way", [
        "**/migrations/**", "**/migrate/**", "**/alembic/**", "prisma/**", "*.sql", "**/schema.*", "*.proto",
        "openapi*", "openapi*/**", "api/contract/**", "swagger.*", "migrations.*", "*.graphql*", "firestore.rules",
        "firestore.indexes.json", "storage.rules", "database.rules.json"]),
    ("auth", "owner", []),  # by word, see AUTH_WORDS
    ("secrets", "owner", [
        "secrets/**", ".sops.yaml", "*.sops.*", "access.map", ".env", ".env.*", "*.age", "*.pem", "*.key",
        "*.p12", "*.keystore", "*secret*", "*secret*/**", "*.tfstate*", ".npmrc", ".netrc", ".pypirc", "id_rsa*", "id_ed25519*"]),
    ("release", "owner", ["version.txt", "VERSION", "CHANGELOG.md", ".goreleaser.*", "*release-please*"]),
    ("infrastructure", "owner", [
        "*.tf", "*.tfvars", "*.hcl", "terraform/**", "infra/**", "infrastructure/**", "k8s/**", "kubernetes/**",
        "helm/**", "charts/**", "Pulumi.*", "*.bicep"]),
    ("deploy", "owner", [
        "Dockerfile*", "*compose*.y*ml", "deploy/**", "deployment/**", "cloudbuild*", "app.yaml", "firebase.json",
        ".firebaserc", "fly.toml", "vercel.json", "netlify.toml", "wrangler.toml", "Procfile", "skaffold.yaml",
        "fastlane/**", "apphosting.yaml"]),
    ("agent-rules", "owner", [
        "AGENTS.md", "CLAUDE.md", "GEMINI.md", "REVIEW.md", ".claude/**", ".cursor/**", ".codex/**", ".agents/**",
        ".grok/**", ".gemini/**", "*-plugin/**", "**/skills/**", "**/rules/*.mdc", "plugins/**", "standards/**",
        ".githooks/**", ".husky/**", "allowlists/**",
        # This repo's enforcement outside plugins/ (the installer, its hooks, libs, tests and org settings) lives
        # under agents/: lean wide, a hit only sends the PR to the Owner.
        "agents/**",
        # This repo's executables and config that run on the Owner's machines: scripts on PATH, shell and git
        # dotfiles, the macOS launchers, and the machine setup steps. Lean wide too.
        "bin/**", "dotfiles/**", "macos-launchers/**", "setup/**",
        # A bare name is the folder itself as a file: the repo-root `standards` symlink, retargeted, swaps every rule.
        "standards", "plugins", "skills"]),
]
# The auth class matches the words of a path (see words()): an exact word in AUTH_WORDS, a word that starts
# with a stem in AUTH_STEMS (`authenticate`, `passwords`, `tokens`, `sessionStore`), or one that has an
# AUTH_CONTAINS stem anywhere in it (`encryption`, `decrypt`, `bcrypt`, `scrypt`). Two and three consecutive words
# are also tried joined, so `sign-in`, `signIn`, `log_in`, `api_key` and `2fa` read as `signin`, `login`, `apikey`
# and `2fa`. A path under a directory named in AUTH_DIRS (`src/keys/rotate.go`) counts whatever its words.
# Over-matching only sends a PR to the Owner, but a stem that ordinary code names often stays a word: `access` and
# `sign` are exact (not `accessibility`, `accessor`, `signal`), with `signat`, `signing` and `signer` as stems.
AUTH_WORDS = ("auth", "authn", "authz", "authentication", "authorization", "authorize", "oauth", "oidc", "saml", "sso", "login", "iam", "rbac", "acl",
              "permission", "permissions", "crypto", "jwt", "password", "credential", "credentials", "signin", "mfa", "totp",
              "otp", "2fa", "acls", "access", "sign", "signed", "hmac", "kms", "tls", "mtls", "logon")
AUTH_STEMS = ("auth", "login", "passw", "credential", "permission", "session", "token", "passkey",
              "apikey", "logout", "signup", "openid", "csrf", "cookie", "ldap", "bearer", "vault",
              "role", "signat", "signing", "signer", "polic", "argon", "cert")
AUTH_CONTAINS = ("crypt",)
AUTH_DIRS = ("keys",)

# The prose carve-out, on only where AGENTS.md on the default branch says `Merge prose rules: yes`. A Markdown path
# (`.md`, or `.mdc` for a Cursor rule; case-sensitive) leaves the auth class wherever it is, and leaves agent-rules when:
#   - no directory on it is in NEVER_PROSE (where enforcement lives: scripts, hooks, guards, tests and their fixtures,
#     allowlists, agent definitions, CI, and templates copied into other repos) or starts with a dot (`.claude/`,
#     `.github/`), and its file name isn't in NEVER_PROSE_FILES;
#   - every agent-rules pattern it matches is in LIFTED (so AGENTS.md, CLAUDE.md, `*-plugin/**`, `agents/**`,
#     `bin/**` and the rest keep it on the floor);
#   - every character of the path is in RECORDABLE (the root copies carved_out into a table cell);
#   - either way, its patch is readable and not a symlink's shape (markdown_patch);
#   - for a STRICT_FRONTMATTER file, it isn't renamed, and every line its patch changes is below the frontmatter of
#     the file at the PR head (frontmatter_touch, one read per file).
# A rename counts by both names, so a rename from an enforcement path into a prose path stays.
MARKDOWN = (".md", ".mdc")
NEVER_PROSE = ("scripts", "hooks", "tests", "test", "testdata", "fixtures", "allowlists", "claude-agents", "agents",
               "templates", "commands", "workflows", "bin")
# Markdown a script parses at run time: token_tally.py reads plan-models.md's price table. By file name, any case.
NEVER_PROSE_FILES = ("plan-models.md",)
# A carved-out path is copied into a `## PRs` table cell, which plan_state.py splits on `|`. Only these characters
# can be recorded safely: no `|`, backtick, control character, or non-ASCII letter that could pass for another name.
RECORDABLE = re.compile(r"[A-Za-z0-9._/ @+()~,=-]+")
UNRECORDABLE = "its name has characters that can't be recorded safely"
LIFTED = ("**/skills/**", "**/rules/*.mdc", "plugins/**", "standards/**")
# Files whose frontmatter a harness reads: a SKILL.md's allowed-tools, hooks and model; a Cursor rule's
# alwaysApply and globs.
STRICT_FRONTMATTER = ("SKILL.md", "*.mdc")


class ApiError(Exception):
    """A `gh api` call failed. `status` is the HTTP status when gh printed one."""

    def __init__(self, message, status=None):
        super().__init__(message)
        self.status = status


class ReadError(Exception):
    """GitHub answered with something the gate can't read."""


class NotSent(ReadError):
    """The stack lookup failed before any merge call went out."""


class Unconfirmed(ReadError):
    """The asynchronous merge was sent and hadn't finished when the reads ran out: it may still land."""


def gh_api(path, method="GET", fields=None):
    """One `gh api` call, parsed. The only code that talks to GitHub."""
    argv = ["gh", "api", "-X", method, path]
    for key, value in (fields or {}).items():
        argv += ["-f", f"{key}={value}"]
    try:
        r = subprocess.run(argv, capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise ApiError(f"gh: {e}")
    if r.returncode != 0:
        text = (r.stderr or r.stdout).strip()
        m = re.search(r"HTTP (\d{3})", text)
        raise ApiError(f"gh api {method} {path.split('?')[0]}: {text[:200]}", int(m.group(1)) if m else None)
    try:
        return json.loads(r.stdout) if r.stdout.strip() else None
    except ValueError as e:
        raise ApiError(f"gh api {method} {path.split('?')[0]}: not JSON ({e})")


def short(text, limit=DETAIL_MAX):
    """Text from outside (names, paths, logins) made safe to print: no control characters, bounded."""
    text = re.sub(r"[\x00-\x1f\x7f]", " ", str(text))
    return text if len(text) <= limit else text[: limit - 3] + "..."


def pages(api, path, key=None, limit=MAX_PAGES):
    """Every item of a list endpoint, page by page (`key` names the list in an object response).
    A full last page at `limit` is an error unless the caller passed FILE_PAGES, whose cap is GitHub's."""
    sep = "&" if "?" in path else "?"
    out = []
    for n in range(1, limit + 1):
        data = api(f"{path}{sep}per_page={PER_PAGE}&page={n}")
        items = data if key is None else (data.get(key) if isinstance(data, dict) else None)
        if not isinstance(items, list):
            raise ReadError(f"{path.split('?')[0]}: expected a list")
        out.extend(items)
        if len(items) < PER_PAGE:
            return out
    if limit != FILE_PAGES:
        raise ReadError(f"{path.split('?')[0]}: more than {limit} pages")
    return out


# --- the risk floor ----------------------------------------------------------------------------

def glob_regex(pattern):
    pattern = pattern.removeprefix("**/")
    body, i = "", 0
    while i < len(pattern):
        if pattern.startswith("**", i):
            body, i = body + ".*", i + 2
        elif pattern[i] == "*":
            body, i = body + "[^/]*", i + 1
        elif pattern[i] == "?":
            body, i = body + "[^/]", i + 1
        else:
            body, i = body + re.escape(pattern[i]), i + 1
    # DOTALL and \Z: git allows a newline in a file name, and `.` without DOTALL, or `$` before a newline, would let
    # `agents/a<newline>b.sh` slip past `agents/**`.
    return re.compile(r"(?:^|/)" + body + r"\Z", re.IGNORECASE | re.DOTALL)


FLOOR_RES = [(name, action, [glob_regex(p) for p in patterns]) for name, action, patterns in FLOOR]
AGENT_RULES = dict((name, patterns) for name, _, patterns in FLOOR)["agent-rules"]
if not set(LIFTED) <= set(AGENT_RULES):  # not an assert: `python -O` would drop it
    raise RuntimeError("LIFTED names a pattern that isn't in the agent-rules class")
KEPT_RES = [glob_regex(p) for p in AGENT_RULES if p not in LIFTED]
STRICT_RES = [glob_regex(p) for p in STRICT_FRONTMATTER]


def words(path):
    """Lowercase words of a path, split on punctuation, camelCase and letter/digit edges."""
    path = re.sub(r"([a-z])([A-Z])", r"\1 \2", path)
    path = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1 \2", path)
    path = re.sub(r"([A-Za-z])([0-9])|([0-9])([A-Za-z])", lambda m: " ".join(g for g in m.groups() if g), path)
    return [w.lower() for w in re.split(r"[^A-Za-z0-9]+", path) if w]


def auth_path(path):
    """Whether a word of the path, or two or three consecutive words joined, is an auth word or has an auth stem,
    or a directory on it is in AUTH_DIRS (any case)."""
    if any(d.lower() in AUTH_DIRS for d in path.split("/")[:-1]):
        return True
    ws = words(path)
    for w in ws + [a + b for a, b in zip(ws, ws[1:])] + [a + b + c for a, b, c in zip(ws, ws[1:], ws[2:])]:
        if w in AUTH_WORDS or w.startswith(AUTH_STEMS) or any(c in w for c in AUTH_CONTAINS):
            return True
    return False


def floor_classes(path):
    """The floor classes one path falls in, in table order."""
    hits = []
    for name, _, regexes in FLOOR_RES:
        if name == "auth":
            if auth_path(path):
                hits.append(name)
        elif any(r.search(path) for r in regexes):
            hits.append(name)
    return hits


def floor_table():
    rows = []
    for name, action, patterns in FLOOR:
        row = {"floor": name, "class": action, "patterns": patterns}
        if name == "auth":
            row["words"] = list(AUTH_WORDS)
            row["stems"] = list(AUTH_STEMS)
            row["contains"] = list(AUTH_CONTAINS)
            row["dirs"] = list(AUTH_DIRS)
        rows.append(row)
    carve = {"opt_in": "Merge prose rules: yes", "lifts": ["agent-rules", "auth"], "markdown": list(MARKDOWN),
             "lifted_patterns": list(LIFTED), "never_under": list(NEVER_PROSE) + [".*"],
             "never_files": list(NEVER_PROSE_FILES), "recordable": RECORDABLE.pattern, "strict_frontmatter": list(STRICT_FRONTMATTER)}
    return {"floor": rows, "prose_carve_out": carve}


def prose_path(path):
    """Whether the carve-out may lift this path's agent-rules hit (a strict file's patch is frontmatter_touch's)."""
    *dirs, name = path.split("/")
    return (path.endswith(MARKDOWN) and not any(d.startswith(".") or d.lower() in NEVER_PROSE for d in dirs)
            and name.lower() not in NEVER_PROSE_FILES and not any(r.search(path) for r in KEPT_RES))


def strict_frontmatter(path):
    """Whether a harness reads this file's frontmatter for what an agent may do (STRICT_FRONTMATTER)."""
    return any(r.search(path) for r in STRICT_RES)


def changed_lines(patch):
    """The head-side line numbers a unified diff changes (a deletion counts at the line after it), or None when
    there is no patch, it isn't one, or a hunk's lines disagree with its header (a cut-off patch)."""
    if not isinstance(patch, str) or not patch.strip():
        return None
    out, hunks, old, new, n = [], 0, 0, 0, 0  # old, new: lines the open hunk still owes; n: the next head line
    for line in patch.split("\n"):
        m = re.match(r"@@ -\d+(?:,(\d+))? \+(\d+)(?:,(\d+))? @@", line)
        if m:
            if old or new:
                return None
            old, new, hunks = int(m.group(1) or 1), int(m.group(3) or 1), hunks + 1
            n = int(m.group(2)) + (new == 0)  # an empty side names the line before it
        elif line.startswith("\\") or (line == "" and not (old or new)):
            continue  # "\ No newline at end of file", or the patch's own trailing newline
        elif not (old or new) or line[:1] not in ("", " ", "+", "-"):
            return None
        elif line[:1] == "+":
            out.append(n)
            n, new = n + 1, new - 1
        elif line[:1] == "-":
            out.append(n)
            old -= 1
        else:
            n, old, new = n + 1, old - 1, new - 1
        if old < 0 or new < 0:
            return None
    return out if hunks and not (old or new) else None


def markdown_patch(patch):
    """None when a lifted Markdown path's patch is readable and not a symlink's shape, else why it stays. The files API
    gives no mode, so a symlink's side is its one-line target: one hunk, each side from line 1 (or empty, for a file
    added or deleted), one side exactly one line, and a change (a retarget, a link made, removed, or made a file)."""
    lines = changed_lines(patch)
    if lines is None:
        return "its patch is missing, unreadable or cut off"
    hunks = re.findall(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@", patch, re.M)
    old_start, old_n, new_start, new_n = hunks[0] if len(hunks) == 1 else ("", "", "", "")
    if lines and {old_start, new_start} <= {"0", "1"} and "1" in (old_n or "1", new_n or "1"):
        return "its patch has a symlink's shape: one side is a single line from line 1"
    return None


def frontmatter_touch(patch, text):
    """None when every line the patch changes is below the frontmatter of `text`, the file at the PR head, else why
    the path stays on the floor. The frontmatter opens at line 1 (three or more dashes, past a BOM, then only
    whitespace) and ends at the first later line that is exactly `---`, so it is never shorter than a loader's.
    A head with no such block, or one that isn't there or has a character that can hide a line (HIDING), is all
    frontmatter."""
    lines = changed_lines(patch)
    if lines is None:
        return "its patch is missing, unreadable or cut off"
    head = newline_lines(text) if text is not None and not hides_text(text) else [""]
    opens = re.fullmatch(r"\ufeff?-{3,}[\s\ufeff]*", head[0])  # either loader's whitespace: Python's \s, and U+FEFF
    end = next((i + 1 for i in range(1, len(head)) if opens and head[i] == "---"), None)
    if end is None:
        return "the file at the PR head has no frontmatter closed by a `---` line, so all of it counts as frontmatter"
    if any(n <= end for n in lines):
        return f"it changes the frontmatter (lines 1-{end} at the PR head)"
    return None


def floor_refusals(files, prose=False, read=None):
    """(refusals, carved_out): one risk_floor entry per class hit, with the paths (a rename's source counts,
    case-insensitively), and the paths the prose carve-out lifted when `prose` is on. `read(path)` is a strict
    file's text at the PR head, or None when it isn't there (an absent `read` reads as not there: the file stays)."""
    hit, kept, carved = {}, {}, set()
    for f in files:
        names = [p for p in (f.get("filename"), f.get("previous_filename")) if p]
        classes = [(p, name) for p in names for name in floor_classes(p)]
        # the carve-out lifts a (path, class) hit: agent-rules on a prose path, auth on any Markdown
        lifts = [(p, name) for p, name in classes if prose and (prose_path(p) if name == "agent-rules" else name == "auth" and p.endswith(MARKDOWN))]
        strict = bool(lifts) and any(strict_frontmatter(p) for p in names)  # whatever class lifts it, a strict file is checked
        why = markdown_patch(f.get("patch")) if prose and any(p.endswith(MARKDOWN) for p in names) else None
        if strict and why is None:  # a rename into or out of a strict name makes or drops a live frontmatter unchecked
            why = ("a strict file renamed: its frontmatter starts or stops applying at a new name"
                   if len(names) > 1 or f.get("status") == "renamed" else frontmatter_touch(f.get("patch"), read and read(f["filename"])))
        for path, name in classes:
            if (path, name) in lifts:
                keep = why if RECORDABLE.fullmatch(path) else UNRECORDABLE
                if keep is None:
                    carved.add(path)
                    continue
                kept[path] = keep
            hit.setdefault(name, set()).add(path)
    out = []
    for name, action, _ in FLOOR:
        if name not in hit:
            continue
        entry = {"reason": "risk_floor", "class": action, "floor": name, "paths": sorted(hit[name])[:LIST_MAX]}
        if len(hit[name]) > LIST_MAX:
            entry["paths_total"] = len(hit[name])
        not_carved = sorted(p for p in kept if p in hit[name])
        if not_carved:
            entry["not_carved"] = [{"path": p, "why": kept[p]} for p in not_carved[:LIST_MAX]]
            if len(not_carved) > LIST_MAX:
                entry["not_carved_total"] = len(not_carved)
        out.append(entry)
    # Only paths the carve-out cleared outright: a lifted path that hits another class is still refused there.
    # Every one is returned: the caller reports at most CARVED_MAX with the total.
    carved = {p for p in carved if not any(p in paths for paths in hit.values())}
    return out, sorted(carved)


# --- text the gate reads ---------------------------------------------------------------------------

# GitHub renders a lone CR, VT, FF, FS/GS/RS, NEL, U+2028 and U+2029 inside one line, but str.splitlines()
# breaks on them, so a gate that used it would see an opt-in at the start of a line the Owner reads as
# part of a sentence. AGENTS.md is split on "\n" only (one trailing "\r" stripped), and a file holding any of
# these characters, or any other control or bidi character, is malformed: nothing in it turns anything on.
HIDING = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f\u2028\u2029\u200e\u200f\u202a-\u202e\u2066-\u2069]"
                    r"|\r(?!\n)")
# A PR body keeps emoji and joiners, so only the separators count there: the body is read split on each of
# them and split on "\n" alone, and a Review tier reading that differs between the two is refused.
SEPARATORS = re.compile(r"\r\n|[\n\r\x0b\x0c\x1c-\x1e\x85\u2028\u2029]")


def hides_text(text):
    """Whether text holds a control, separator or bidi character that can hide a line from a reader."""
    return bool(HIDING.search(text or ""))


def newline_lines(text):
    """text split on "\\n" only, one trailing "\\r" per line stripped (CRLF files)."""
    return [line[:-1] if line.endswith("\r") else line for line in (text or "").split("\n")]


def unfenced_lines(text, split=newline_lines):
    """(lines outside fenced code blocks, whether a fence was left open). A fence opens with three or more
    backticks or tildes (up to three spaces in) and closes on the same character, at least as long, with
    nothing after it. A fence still open at the end hides the rest of the text, so the caller refuses.
    `split` turns the text into lines: newline_lines, or SEPARATORS.split for the PR body's second reading."""
    out, fence = [], None
    for line in split(text or ""):
        m = re.match(r" {0,3}(`{3,}|~{3,})(.*)$", line)
        if fence is None:
            if m and not (m.group(1)[0] == "`" and "`" in m.group(2)):
                fence = m.group(1)
            else:
                out.append(line)
        elif m and m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence) and not m.group(2).strip():
            fence = None
    return out, fence is not None


def tier_facts(lines):
    """(tiers, risk tags, Review tier lines seen) from lines already outside fenced code."""
    tiers, tags, seen = [], [], 0
    for line in lines:
        m = re.match(r"\s*Review tier[ \t]*:(.*)$", line, re.IGNORECASE)
        if not m:
            continue
        seen += 1
        rest = m.group(1)
        lead = re.match(r"\s*((?:" + TAG + r"[ \t]*)*)", rest).group(1)
        for tag in re.findall(TAG, lead):
            tag = tag.lower()
            if tag in TIERS:
                tiers.append(tag)
            else:
                tags.append(tag)
        tags += [t for t in (t.lower() for t in re.findall(TAG, rest)) if t in RISK_TAGS]
    return tiers, list(dict.fromkeys(tags)), seen


def parse_tier(body):
    """(tier, risk_tags, problem) from the `Review tier:` lines of a PR body, outside fenced code.

    The key is matched without regard to case. The tier is a tier tag in the leading run of bracketed tags
    after the colon, and a tier word anywhere else on the line never becomes the tier. Risk tags are every
    bracketed tag in that leading run that isn't a tier, plus every known risk tag (RISK_TAGS) anywhere on
    the line, so `[check], because x [security]` carries `[security]`. Several lines are merged: tags unite,
    and two different tiers are a problem, as is a code fence left open (it could hide a line).

    GitHub shows a lone CR, VT, FF, FS/GS/RS, NEL, U+2028 or U+2029 inside one line, so the body is read twice:
    split on each of those and on "\\n", and on "\\n" alone. A reading that differs between the two means
    the body has a separator that hides text, and the tier is refused."""
    lines, open_fence = unfenced_lines(body, SEPARATORS.split)
    lines_nl, open_nl = unfenced_lines(body)
    tiers, tags, seen = tier_facts(lines)
    tiers_nl, tags_nl, seen_nl = tier_facts(lines_nl)
    differs = (set(tiers), set(tags), bool(seen), open_fence) != (set(tiers_nl), set(tags_nl), bool(seen_nl), open_nl)
    tags = list(dict.fromkeys(tags + tags_nl))
    if differs:
        return None, tags, "the body has control or separator characters that hide text from the Review tier line"
    if open_fence:
        return None, tags, "the body has a code fence that never closes, which could hide a Review tier line"
    if not seen:
        return None, tags, "the body has no Review tier line"
    if not tiers:
        return None, tags, "the Review tier line names no tier"
    if len(set(tiers)) > 1:
        return None, tags, "the Review tier line names more than one tier"
    return tiers[0], tags, None


def parse_setting(text, key, allowed, fold_case):
    """The `<key>:` values in AGENTS.md, ignoring fenced and indented code. Returns (values, malformed):
    the recognized values, and whether a line began that way and said something else. Fences are read by
    unfenced_lines, the PR body's rule; a fence that never closes makes the setting malformed, so a line it
    may hide (or a line read before it) never turns anything on. Lines end on "\n" alone (a CRLF file works);
    a file with any other control, separator or bidi character (see HIDING) is malformed with no values,
    since a reader may see as one line what a line-splitting gate would see as two."""
    if hides_text(text):
        return [], True
    values, (lines, open_fence) = [], unfenced_lines(text)
    malformed = open_fence
    for line in lines:
        if re.match(r"\s{4,}|\t", line):
            continue
        m = re.match(r" {0,3}" + re.escape(key) + r":[ \t]*(\S.*?)?[ \t]*$", line)
        if not m:
            continue
        value = m.group(1) or ""
        value = value.lower() if fold_case else value
        if value in allowed:
            values.append(value)
        else:
            malformed = True
    return values, malformed


def parse_deploys(text):
    """The `Merge deploys:` values: (values, malformed), see parse_setting."""
    return parse_setting(text, "Merge deploys", ("nothing", "dev", "prod"), True)


def parse_prose(text):
    """The `Merge prose rules:` opt-in: `yes` or `no` when every such line says the same, exactly and in
    lowercase; None when there is none, any is something else, or two disagree. Only `yes` lifts anything."""
    values, malformed = parse_setting(text, "Merge prose rules", ("yes", "no"), False)
    return values[0] if values and not malformed and len(set(values)) == 1 else None


# --- the checks ----------------------------------------------------------------------------------------

def check_state(repo, head, api):
    """(pending, failed, total): names of checks and statuses on the head, by state."""
    runs = pages(api, f"repos/{repo}/commits/{head}/check-runs", "check_runs")
    statuses = pages(api, f"repos/{repo}/commits/{head}/status", "statuses")
    pending, failed = [], []
    for c in runs:
        if c.get("status") != "completed":
            pending.append(c["name"])
        elif c.get("conclusion") not in PASSED:
            failed.append(c["name"])
    for s in statuses:
        if s["state"] == "pending":
            pending.append(s["context"])
        elif s["state"] != "success":
            failed.append(s["context"])
    return pending, failed, len(runs) + len(statuses)


def reviewer_matches(requested, login):
    """A review by `login` answers a request for `requested`: the same login, or the bot form of it
    (`Copilot` is answered by `copilot-pull-request-reviewer[bot]`)."""
    requested, login = requested.lower(), login.lower()
    return login in (requested, requested + "[bot]") or (login.endswith("[bot]") and login.startswith(requested + "-"))


def pending_reviewers(pr, reviews, timeline, head):
    """Requested reviewers with no submitted review on the head since they were asked."""
    asked = {}  # lowercase login -> (login, requested_at or None)
    for e in timeline:
        who = (e.get("requested_reviewer") or {}).get("login")
        if not who:
            continue
        if e.get("event") == "review_requested":
            asked[who.lower()] = (who, e.get("created_at"))
        elif e.get("event") == "review_request_removed":
            asked.pop(who.lower(), None)
    for u in pr.get("requested_reviewers") or []:
        asked.setdefault(u["login"].lower(), (u["login"], None))
    out = []
    for key, (login, since) in sorted(asked.items()):
        answered = any(r.get("state") not in ("PENDING", "DISMISSED") and r.get("commit_id") == head
                       and reviewer_matches(key, r["user"]["login"])
                       and (since is None or (r.get("submitted_at") or "") > since)
                       for r in reviews)
        if not answered:
            out.append(login)
    out += [f"team {t['slug']}" for t in pr.get("requested_teams") or []]
    return out


def changes_requested(reviews):
    """Logins whose latest APPROVED, CHANGES_REQUESTED or DISMISSED review is CHANGES_REQUESTED."""
    latest = {}
    for r in sorted(reviews, key=lambda r: r["id"]):
        if r.get("state") in ("APPROVED", "CHANGES_REQUESTED", "DISMISSED"):
            latest[r["user"]["login"].lower()] = (r["user"]["login"], r["state"])
    return sorted(login for login, state in latest.values() if state == "CHANGES_REQUESTED")


def open_threads(comments, identity):
    """Review threads whose last comment isn't the identity's (REST can't show resolved, so that decides)."""
    threads = {}
    for c in sorted(comments, key=lambda c: c["id"]):
        root = c.get("in_reply_to_id") or c["id"]
        threads[root] = {"path": c.get("path"), "line": c.get("line") or c.get("original_line"),
                         "last": c["user"]["login"]}
    return [t for t in threads.values() if t["last"].lower() != identity.lower()]


def read_file(repo, path, ref, api):
    """One file at `ref` as text (AGENTS.md on the default branch, a strict file at the PR head), or None when it
    isn't there. Anything else unreadable raises, so the gate fails closed."""
    try:
        data = api(f"repos/{repo}/contents/{urllib.parse.quote(path)}?ref={ref}")
    except ApiError as e:
        if e.status == 404:
            return None
        raise
    if not isinstance(data, dict) or data.get("encoding") != "base64":
        raise ReadError(f"{short(path)} at {ref} is not readable as base64 content")
    return base64.b64decode(data.get("content") or "").decode("utf-8", "replace")


def refuse(reason, **fields):
    return {"reason": reason, "class": REASONS[reason], **fields}


def gate(repo, number, api):
    """The verdict for one PR as a dict. A failed read gives one `error` refusal and nothing else."""
    return check(repo, number, api)[0]


def check(repo, number, api):
    """(verdict, merge_text): the verdict, and the PR's title and body for the squash message."""
    result = {"clears": False, "repo": repo, "pr": number, "head_sha": None, "base": None, "identity": None,
              "tier": None, "risk_tags": [], "merge_deploys": None, "merge_prose": None, "carved_out": [],
              "refusals": []}
    try:
        refusals, text = read_facts(repo, number, api, result)
    except Exception as e:  # noqa: BLE001 - a gate fails closed: anything unreadable refuses
        status = f" (HTTP {e.status})" if isinstance(e, ApiError) and e.status else ""
        result["refusals"] = [refuse("error", detail=short(f"{type(e).__name__}: {e}{status}"))]
        return result, None
    result["refusals"] = refusals
    result["clears"] = not refusals
    return result, text


def read_facts(repo, number, api, result):
    identity = (api("user") or {}).get("login")
    if not identity:
        raise ReadError("gh api user returned no login")
    result["identity"] = identity

    pr = api(f"repos/{repo}/pulls/{number}")
    head = pr["head"]["sha"]
    repo_info = api(f"repos/{repo}")
    default = repo_info["default_branch"]
    changed = pr.get("changed_files")
    if not isinstance(changed, int):
        raise ReadError("the PR reports no changed_files count")
    result.update(head_sha=head, base=pr["base"]["ref"])

    files = pages(api, f"repos/{repo}/pulls/{number}/files", limit=FILE_PAGES)
    pending, failed, total = check_state(repo, head, api)
    reviews = pages(api, f"repos/{repo}/pulls/{number}/reviews")
    comments = pages(api, f"repos/{repo}/pulls/{number}/comments")
    timeline = pages(api, f"repos/{repo}/issues/{number}/timeline")
    agents = read_file(repo, "AGENTS.md", default, api)

    tier, tags, tier_problem = parse_tier(pr.get("body"))
    deploys, malformed = parse_deploys(agents) if agents is not None else ([], False)
    prose = parse_prose(agents) if agents is not None else None
    floor, carved = floor_refusals(files, prose == "yes", lambda path: read_file(repo, path, head, api))
    result.update(tier=f"[{tier}]" if tier else None, risk_tags=[f"[{t}]" for t in tags],
                  merge_deploys=("prod" if "prod" in deploys else deploys[0]) if deploys else None,
                  merge_prose=prose, carved_out=carved[:CARVED_MAX])
    if len(carved) > CARVED_MAX:
        result["carved_out_total"] = len(carved)

    out = []
    if pr["state"] != "open" or pr.get("merged"):
        out.append(refuse("not_open", detail=f"the PR is {'merged' if pr.get('merged') else pr['state']}"))
    if pr.get("draft"):
        out.append(refuse("draft"))
    if pr["base"]["ref"] != default:
        out.append(refuse("base", detail=short(f"base is {pr['base']['ref']}, the default branch is {default}")))
    state = pr.get("mergeable_state")
    if pr["state"] == "open" and (pr.get("mergeable") is None
                                  or state in (None, "unknown", "dirty", "behind", "blocked")):
        out.append(refuse("conflict", detail=f"mergeable_state is {state or 'not computed'}"))
    if total == 0 or pending or failed:
        notes = ([f"check {n} is pending" for n in pending] + [f"check {n} failed" for n in failed]
                 or ["no check or status ran on the head"])
        out.append(refuse("ci", detail=short("; ".join(notes))))
    threads = open_threads(comments, identity)
    if threads:
        where = ", ".join(f"{t['path']}:{t['line']} (last by {t['last']})" for t in threads[:5])
        out.append(refuse("threads", detail=short(f"{len(threads)} thread(s) await an answer: {where}")))
    waiting = pending_reviewers(pr, reviews, timeline, head)
    if waiting:
        out.append(refuse("review_pending", detail=short("no review on the head from " + ", ".join(waiting))))
    asked = changes_requested(reviews)
    if asked:
        out.append(refuse("changes_requested", detail=short("changes requested by " + ", ".join(asked))))
    if (pr["user"]["login"] or "").lower() != identity.lower():
        out.append(refuse("author", detail=short(f"the PR's author is {pr['user']['login']}, the run is {identity}")))
    if tier_problem:
        out.append(refuse("tier", detail=tier_problem))
    elif tier == "study":
        out.append(refuse("tier", detail="the PR's tier is [study]"))
    elif carved and tier not in CARVED_TIERS:
        # Carved-out prose clears at [skim] or [check] only. [skip] is for generated changes that trust the
        # tooling, and a hand-written rule edit isn't one; for these paths the author-set tier is the only gate left.
        out.append(refuse("tier", detail=f"the PR's tier is [{tier}], and its carved-out prose rule paths clear at "
                                         "[skim] or [check] only: a hand-written rule edit isn't a generated change"))
    if tags:
        out.append(refuse("risk_tag", detail=short("risk tags: " + " ".join(f"[{t}]" for t in tags))))
    out += floor
    if "prod" in deploys:
        out.append(refuse("deploys", detail=f"AGENTS.md on {default} says Merge deploys: prod"))
    elif malformed or not deploys or len(set(deploys)) > 1:
        # No line, a line that isn't nothing, dev or prod, or two lines that disagree: the Owner decides.
        why = ("a Merge deploys line is not nothing, dev or prod, two disagree, a code fence never closes, "
               "or the file has control or separator characters that hide text"
               if deploys or malformed else "it has no Merge deploys line")
        out.append(refuse("deploys_undeclared", detail=f"AGENTS.md on {default}: {why}"
                          if agents is not None else f"{default} has no AGENTS.md"))
    if len(files) < changed:
        out.append(refuse("files_incomplete", detail=f"GitHub listed {len(files)} of {changed} changed files"))
    return out, {"title": pr.get("title") or "", "body": pr.get("body") or "", "stacked": bool(pr.get("stack"))}


def stack_of(repo, number, api):
    """The open native stack that holds PR `number`, or None. The one place the stacks endpoint is read
    (docs.github.com/en/rest/pulls/stacks: GET /repos/{owner}/{repo}/stacks?pull_request=N lists the stacks
    holding that PR). A 404 means the repo has no stacks to read; any other failure raises."""
    try:
        stacks = api(f"repos/{repo}/stacks?pull_request={number}")
    except ApiError as e:
        if e.status == 404:
            return None
        raise
    if not isinstance(stacks, list):
        raise ReadError("the stacks endpoint returned something that isn't a list")
    for stack in stacks:
        if stack.get("open") is not False and any(p.get("number") == number for p in stack.get("pull_requests") or []):
            return stack
    return None


def merge_async(repo, number, fields, api):
    """Squash-merge a PR in a native stack through `PUT .../merge-async`, then read `merge-async/{uuid}` until
    it says merged. Returns {"merged": True, "sha": <merge commit>}; anything else raises, and nothing is retried."""
    sent = {k: fields[k] for k in ("merge_method", "sha", "commit_title", "commit_message")}
    sent["merge_action"] = "direct_merge"  # never `default`, which may queue the PR instead of merging it
    data = api(f"repos/{repo}/pulls/{number}/merge-async", "PUT", sent)
    for attempt in range(POLL_TRIES + 1):
        status = data.get("status") if isinstance(data, dict) else None
        details = data.get("details") if isinstance(data, dict) else None
        details = details if isinstance(details, dict) else {}
        if status == "merged":
            if not details.get("sha"):
                raise ReadError("the asynchronous merge says merged and names no commit")
            return {"merged": True, "sha": details["sha"]}
        if status != "pending":
            raise ReadError(f"asynchronous merge ended as {short(status)}: {short(details.get('message'))}")
        uuid = details.get("uuid")
        if not isinstance(uuid, str) or not re.fullmatch(r"[A-Za-z0-9-]{8,64}", uuid):
            raise ReadError("the asynchronous merge is pending and names no request id to poll")
        if attempt == POLL_TRIES:
            break
        time.sleep(POLL_SECONDS)
        data = api(f"repos/{repo}/pulls/{number}/merge-async/{uuid}")
    raise Unconfirmed(f"asynchronous merge {uuid} still pending after {POLL_TRIES} reads; it may still land, so check the PR before doing anything else")


def squash_merge(repo, number, verdict, meta, api):
    """Squash-merge the head the verdict saw: through the asynchronous endpoint for a PR in a native stack,
    else the plain PUT. Mutates the verdict with the outcome."""
    fields = {"merge_method": "squash", "sha": verdict["head_sha"],
              "commit_title": f"{meta['title']} (#{number})", "commit_message": meta["body"]}
    try:
        try:
            stacked = meta.get("stacked") or stack_of(repo, number, api)
        except Exception as e:  # noqa: BLE001 - nothing was sent yet
            raise NotSent(f"stack lookup failed: {e}") from e
        if stacked:
            data = merge_async(repo, number, fields, api)
        else:
            data = api(f"repos/{repo}/pulls/{number}/merge", "PUT", fields)
        if not isinstance(data, dict) or data.get("merged") is not True or not data.get("sha"):
            raise ReadError(f"merge response says it did not merge: {short((data or {}).get('message'))}")
    except Exception as e:  # noqa: BLE001 - the merge failed or can't be confirmed: report it, never retry
        status = f" (HTTP {e.status})" if isinstance(e, ApiError) and e.status else ""
        lead = ("merge not sent, nothing changed" if isinstance(e, NotSent)
                else "merge not confirmed, it may still land" if isinstance(e, Unconfirmed)
                else "merge not done, the head may have moved")
        verdict.update(clears=False, merged=False, refusals=[
            refuse("error", detail=short(f"{lead}: {type(e).__name__}: {e}{status}"))])
        return
    verdict.update(merged=True, merge_commit_sha=data["sha"])


def main(argv, api=None):
    """The CLI. `api` is the tests' seam; the entry point below never passes it."""
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--repo")
    p.add_argument("--pr", type=int)
    p.add_argument("--merge", action="store_true")
    p.add_argument("--floor", action="store_true")
    args = p.parse_args(argv)
    if args.floor:
        if args.repo or args.pr or args.merge:
            p.error("--floor takes no other option")
        print(json.dumps(floor_table(), indent=2))
        return 0
    if not args.repo or not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", args.repo) or not args.pr or args.pr < 1:
        p.error("--repo OWNER/REPO and --pr N are required")
    api = api or gh_api
    verdict, meta = check(args.repo, args.pr, api)
    if args.merge:
        if verdict["clears"]:
            squash_merge(args.repo, args.pr, verdict, meta, api)
        else:
            verdict["merged"] = False
    print(json.dumps(verdict, indent=2))
    if verdict["clears"]:
        return 0
    return 2 if any(r["reason"] == "error" for r in verdict["refusals"]) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
