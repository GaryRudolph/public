#!/usr/bin/env bash
# Tests for scripts/merge_allow.py and its registration in hooks/claude-hooks.json. Needs only bash and python3.
set -uo pipefail

here=$(cd "$(dirname "$0")" && pwd)
failures=0
pass() { printf '  ok    %s\n' "$1"; }
fail() { printf '  FAIL  %s\n' "$1" >&2; failures=$((failures + 1)); }

out=$(python3 -I "$here/test_merge_allow.py" 2>&1) && pass "hook tests" || { fail "hook tests"; printf '%s\n' "$out" | sed 's/^/        /' >&2; }

if python3 - "$here/../hooks/claude-hooks.json" <<'PY'
import json, re, sys
entries = json.load(open(sys.argv[1]))["hooks"]["PreToolUse"]
mine = [e for e in entries if any("scripts/merge_allow.py" in h["command"] for h in e["hooks"])]
assert len(mine) == 1 and len(mine[0]["hooks"]) == 1, "one entry, one hook"
m = re.compile(mine[0]["matcher"])
assert m.fullmatch("Bash"), "covers Bash"
assert not m.fullmatch("mcp__claude-code-remote__archive_session") and not m.fullmatch("Write"), "leaves other tools alone"
h = mine[0]["hooks"][0]
assert h["type"] == "command" and h["timeout"] == 10
assert h["command"].startswith("python3 -I "), "isolated interpreter"
assert "${CLAUDE_PLUGIN_ROOT}" in h["command"], "named from the plugin root"
PY
then pass "claude-hooks.json registers the hook"; else fail "claude-hooks.json registration"; fi

if [ "$failures" -gt 0 ]; then
    printf '%s merge-allow test(s) failed\n' "$failures" >&2
    exit 1
fi
printf 'all merge-allow tests passed\n'
