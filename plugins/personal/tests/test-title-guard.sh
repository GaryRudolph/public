#!/usr/bin/env bash
# Tests for scripts/title_guard.py and its registration in hooks/claude-hooks.json. Needs only bash and python3.
set -uo pipefail

here=$(cd "$(dirname "$0")" && pwd)
failures=0
pass() { printf '  ok    %s\n' "$1"; }
fail() { printf '  FAIL  %s\n' "$1" >&2; failures=$((failures + 1)); }

out=$(python3 -I "$here/test_title_guard.py" 2>&1) && pass "guard tests" || { fail "guard tests"; printf '%s\n' "$out" | sed 's/^/        /' >&2; }

if python3 - "$here/../hooks/claude-hooks.json" <<'PY'
import json, sys
hooks = json.load(open(sys.argv[1]))["hooks"]
entries = hooks["Stop"]
mine = [e for e in entries if any("scripts/title_guard.py" in h["command"] for h in e["hooks"])]
assert len(mine) == 1 and len(mine[0]["hooks"]) == 1, "one entry, one hook"
assert "matcher" not in mine[0], "a Stop hook takes no matcher: every session"
assert mine[0]["hooks"][0]["type"] == "command" and mine[0]["hooks"][0]["timeout"] == 10
assert mine[0]["hooks"][0]["command"].startswith("python3 -I "), "isolated interpreter"
PY
then pass "claude-hooks.json registers the guard under Stop"; else fail "claude-hooks.json registration"; fi

if [ "$failures" -gt 0 ]; then
    printf '%s title-guard test(s) failed\n' "$failures" >&2
    exit 1
fi
printf 'all title-guard tests passed\n'
