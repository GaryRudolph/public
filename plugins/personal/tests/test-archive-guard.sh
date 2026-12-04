#!/usr/bin/env bash
# Tests for scripts/archive_guard.py and its registration in hooks/claude-hooks.json. Needs only bash and python3.
set -uo pipefail

here=$(cd "$(dirname "$0")" && pwd)
failures=0
pass() { printf '  ok    %s\n' "$1"; }
fail() { printf '  FAIL  %s\n' "$1" >&2; failures=$((failures + 1)); }

out=$(python3 -I "$here/test_archive_guard.py" 2>&1) && pass "guard tests" || { fail "guard tests"; printf '%s\n' "$out" | sed 's/^/        /' >&2; }

if python3 - "$here/../hooks/claude-hooks.json" <<'PY'
import json, re, sys
entries = json.load(open(sys.argv[1]))["hooks"]["PreToolUse"]
mine = [e for e in entries if any("scripts/archive_guard.py" in h["command"] for h in e["hooks"])]
assert len(mine) == 1 and len(mine[0]["hooks"]) == 1, "one entry, one hook"
m = re.compile(mine[0]["matcher"])
assert m.fullmatch("mcp__claude-code-remote__archive_session"), "covers archive_session"
assert not m.fullmatch("Bash") and not m.fullmatch("mcp__claude-code-remote__unarchive_session"), "leaves other tools alone"
assert mine[0]["hooks"][0]["timeout"] == 20
PY
then pass "claude-hooks.json registers the guard"; else fail "claude-hooks.json registration"; fi

if [ "$failures" -gt 0 ]; then
    printf '%s archive-guard test(s) failed\n' "$failures" >&2
    exit 1
fi
printf 'all archive-guard tests passed\n'
