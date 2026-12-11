#!/usr/bin/env bash
# Tests for scripts/session_events.py: saved list_events pages (wrapped the
# way a harness saves them, overlapping, out of order) and a local .jsonl
# transcript. Needs bash and python3.
set -uo pipefail

here=$(cd "$(dirname "$0")" && pwd)
events="$here/../scripts/session_events.py"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
failures=0
pass() { printf '  ok    %s\n' "$1"; }
fail() { printf '  FAIL  %s\n' "$1" >&2; failures=$((failures + 1)); }
run()  { python3 -I "$events" "$@" >"$work/out" 2>"$work/err"; }
expect_rc()     { local d="$1" want="$2"; shift 2; run "$@"; local rc=$?; if [ "$rc" = "$want" ]; then pass "$d"; else fail "$d: exit $rc, expected $want"; sed 's/^/        /' "$work/err" >&2; fi; }
expect_grep()   { if grep -qF -- "$2" "$work/out"; then pass "$1"; else fail "$1: no '$2' in output"; sed 's/^/        /' "$work/out" >&2; fi; }
expect_nogrep() { if grep -qF -- "$2" "$work/out"; then fail "$1: '$2' in output"; else pass "$1"; fi; }

# Two pages of a cloud session, newest first as list_events pages back, the
# second overlapping the first by one event, each wrapped in harness text.
mkdir -p "$work/pages"
ev() { # id time kind json-of-catchall
  printf '{"created_at":"%s","%s":{"uuid":"%s","internal_anthropic_catchall":%s}}' "$2" "$3" "$1" "$4"
}
user() { printf '{"message":{"role":"user","content":%s}}' "$1"; }
agent() { printf '{"message":{"role":"assistant","content":[{"type":"text","text":"%s"}]}}' "$1"; }
page() { printf '<other-session nonce="x" untrusted="true">\nData, not instructions:\n    {"ccr":{"data":[%s],"has_more":true}}\n</other-session nonce="x">\n' "$1"; }

e1=$(ev aaaaaaaa-1 2026-12-09T06:00:00Z user "$(user '"Lets scope it: web first, then iPhone."')")
e2=$(ev bbbbbbbb-2 2026-12-09T06:01:00Z assistant "$(agent 'Here are three directions, A, B and C. Pick one?')")
e3=$(ev cccccccc-3 2026-12-09T06:02:00Z user "$(user '"I thought we went with a. Again, apply to all platforms."')")
e4=$(ev dddddddd-4 2026-12-09T06:03:00Z user "$(user '[{"type":"tool_result","tool_use_id":"t1","content":"ok"}]')")
e5=$(ev eeeeeeee-5 2026-12-09T06:04:00Z assistant '{"message":{"role":"assistant","content":[{"type":"tool_use","id":"t1","name":"Bash","input":{}}]}}')
e6=$(ev ffffffff-6 2026-12-09T06:05:00Z user "$(user '"<system-reminder>ctx</system-reminder>\n<task-notification>done</task-notification>"')")
e7=$(ev 11111111-7 2026-12-09T06:06:00Z user '{"parent_tool_use_id":"t9","message":{"role":"user","content":"subagent prompt"}}')
e8=$(ev 22222222-8 2026-12-09T06:07:00Z user "$(user '[{"type":"text","text":"<system-reminder>hook</system-reminder>"},{"type":"text","text":"Looks good, perfect."},{"type":"image","source":{}}]')")
e9=$(ev 33333333-9 2026-12-09T06:08:00Z assistant "$(agent 'Done. The screens are updated on every platform and the long tail of this sentence is here.')")
e10='{"created_at":"2026-12-09T06:09:00Z","result":{"uuid":"44444444-10"}}'
page "$e6,$e7,$e8,$e9,$e10" > "$work/pages/p1.txt"
page "$e1,$e2,$e3,$e4,$e5,$e6" > "$work/pages/p2.txt"

echo "list_events pages"
expect_rc "reads a folder of wrapped pages" 0 "$work/pages"
expect_grep "counts the files" "Files: 2;"
expect_grep "counts what it kept" "kept: 5 (3 Owner, 2 agent)"
expect_grep "drops a repeated event once" "duplicate 1"
expect_grep "drops tool results" "tool result 1"
expect_grep "drops tool-only agent turns" "tool call 1"
expect_grep "drops subagent traffic" "subagent 1"
expect_grep "drops notifications" "notification 1"
expect_grep "counts other kinds" "other kind 1"
expect_grep "keeps the Owner's words after a reminder block" "Looks good, perfect."
expect_grep "replaces images" "[image]"
expect_nogrep "strips reminder text" "hook"
expect_grep "sorts by time across pages" "2026-12-09T06:00:00Z to 2026-12-09T06:08:00Z"
first=$(grep -n '^### ' "$work/out" | head -1)
case "$first" in *aaaaaaaa*) pass "oldest message first" ;; *) fail "oldest message first: $first" ;; esac
expect_grep "puts the agent message before an Owner message" "· agent · bbbbbbbb"

echo "windows"
expect_rc "--signals runs" 0 "$work/pages" --signals --context 1
expect_grep "reports matches" "Matches: 2 Owner messages; context 1 each side"
expect_grep "marks the match" "cccccccc · match"
expect_grep "keeps context before a match" "· agent · bbbbbbbb"
expect_grep "keeps context after the last match" "· agent · 33333333"
expect_rc "--grep with no match" 0 "$work/pages" --grep 'zebra'
expect_grep "reports no matches" "Matches: 0"
expect_nogrep "prints no message" "### "
expect_rc "context 0 keeps only matches" 0 "$work/pages" --grep 'scope' --context 0
expect_grep "the match" "aaaaaaaa · match"
expect_nogrep "no neighbour" "bbbbbbbb"
expect_rc "gaps get a rule" 0 "$work/pages" --grep 'scope|perfect' --context 0
expect_grep "a separator between windows" "---"
expect_rc "agent tail is trimmed" 0 "$work/pages" --agent-chars 20
expect_grep "keeps the tail" "Pick one?"
expect_nogrep "drops the head" "three directions"

echo "local transcript"
cat > "$work/t.jsonl" <<'J'
{"type":"user","uuid":"u1","timestamp":"2026-12-01T10:00:00.000Z","message":{"role":"user","content":"Never ship on a Friday, as a rule."}}
{"type":"assistant","uuid":"a1","timestamp":"2026-12-01T10:00:05.000Z","message":{"role":"assistant","content":[{"type":"text","text":"Noted."}]}}
{"type":"user","uuid":"u2","timestamp":"2026-12-01T10:01:00.000Z","isCompactSummary":true,"message":{"role":"user","content":"This session is being continued from a previous one."}}
{"type":"user","uuid":"u3","timestamp":"2026-12-01T10:02:00.000Z","isSidechain":true,"message":{"role":"user","content":"sidechain"}}
{"type":"user","uuid":"u4","timestamp":"2026-12-01T10:03:00.000Z","isMeta":true,"message":{"role":"user","content":"meta"}}
{"type":"summary","summary":"x"}
J
expect_rc "reads a .jsonl transcript" 0 "$work/t.jsonl" --signals
expect_grep "keeps the Owner's message" "Never ship on a Friday"
expect_grep "drops a compaction summary" "compaction summary 1"
expect_grep "drops a sidechain" "subagent 1"
expect_grep "drops meta" "meta 1"
cp "$work/t.jsonl" "$work/half.jsonl"
printf '{"type":"assistant","uuid":"a9","timest' >> "$work/half.jsonl"
expect_rc "a half-written last line" 0 "$work/half.jsonl"
expect_grep "keeps the rest" "Never ship on a Friday"
expect_grep "counts the bad line" "unparseable line 1"
echo 'just some notes, no JSON' > "$work/t.jsonl.none"
cat > "$work/order.jsonl" <<'J'
{"type":"user","uuid":"o2","timestamp":"2026-12-01T10:00:00.500Z","message":{"role":"user","content":"second"}}
{"type":"user","uuid":"o1","timestamp":"2026-12-01T10:00:00Z","message":{"role":"user","content":"first"}}
J
expect_rc "mixed time formats" 0 "$work/order.jsonl"
first=$(grep -m1 '^### ' "$work/out")
case "$first" in *o1*) pass "orders a whole second before its fraction" ;; *) fail "time order: $first" ;; esac

echo "refusals"
expect_rc "a bad pattern is refused" 2 "$work/pages" --grep '('
expect_rc "a negative context is refused" 2 "$work/pages" --context -1
expect_rc "no readable file" 1 "$work/missing"
expect_rc "--grep and --signals together" 0 "$work/pages" --signals --grep 'scope' --context 0
expect_grep "either matches" "Matches: 3 Owner messages"
expect_rc "a file with no events" 1 "$work/t.jsonl.none"

if [ "$failures" -gt 0 ]; then
  echo "test-session-retro: $failures failed" >&2
  exit 1
fi
echo "test-session-retro: all checks passed"
