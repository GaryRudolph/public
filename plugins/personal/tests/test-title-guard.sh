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

# The chain Claude Code follows (its debug log on a 2.1.337 cloud session shows "Read manifest hooks for plugin
# personal: ./hooks/claude-hooks.json"): plugin.json's `hooks` names the file that holds the Stop entry, and the
# default hooks/hooks.json (SessionStart only) doesn't also carry one.
if python3 - "$here/../.claude-plugin/plugin.json" "$here/../hooks/hooks.json" <<'PY'
import json, os, sys
manifest, default = sys.argv[1], sys.argv[2]
named = os.path.normpath(os.path.join(os.path.dirname(os.path.dirname(manifest)), json.load(open(manifest))["hooks"]))
assert os.path.basename(named) == "claude-hooks.json" and os.path.exists(named), "plugin.json hooks must name claude-hooks.json"
assert "Stop" in json.load(open(named))["hooks"], "the named file holds the Stop entry"
assert "Stop" not in json.load(open(default))["hooks"], "hooks.json must not carry a second Stop entry"
PY
then pass "plugin.json points at the file that holds the Stop entry"; else fail "plugin.json hooks chain"; fi

if [ "$failures" -gt 0 ]; then
    printf '%s title-guard test(s) failed\n' "$failures" >&2
    exit 1
fi
printf 'all title-guard tests passed\n'
