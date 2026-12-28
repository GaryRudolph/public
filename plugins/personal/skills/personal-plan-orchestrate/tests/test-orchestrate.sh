#!/usr/bin/env bash
# make test-orchestrate: the orchestrate kit's offline tests. Usage: test-orchestrate.sh <plugin-root>
# Runs every suite even when one fails, so one failure can't hide the others' results.
# A plugin root that holds this script is this checkout's own, so its kit missing (plan_state.py renamed or gone)
# fails. Any other root with no kit (an org's plugin before the kit is ported) prints "SKIP:" at column 0 and passes,
# so CI's skip guard fails the job.
set -uo pipefail
root=$1; org=$(basename "$root"); kit=$root/skills/$org-plan-orchestrate
here=$(cd "$(dirname "$0")" && pwd -P)
if [ ! -f "$kit/scripts/plan_state.py" ]; then
    own=$(cd "$root" 2>/dev/null && pwd -P) || { echo "test-orchestrate: no plugin root $root" >&2; exit 1; }
    case "$here/" in
        "$own"/*) echo "test-orchestrate: no kit in $kit, though this script lives in that plugin" >&2; exit 1 ;;
    esac
    echo "SKIP: test-orchestrate: no kit in $kit"
    exit 0
fi
failed=()
suite() { local name=$1; shift; "$@" || failed+=("$name"); }
# The kit-missing rule above: this checkout's plugin fails, another prints the skip marker. No line it prints on a
# pass may hold the marker itself, since CI greps the whole log for it.
kit_missing() {
    local tmp out rc ok=0
    tmp=$(mktemp -d) || return 1
    mkdir -p "$tmp/$org/skills/$org-plan-orchestrate/tests" "$tmp/other"
    cp "$here/test-orchestrate.sh" "$tmp/$org/skills/$org-plan-orchestrate/tests/"
    out=$(bash "$tmp/$org/skills/$org-plan-orchestrate/tests/test-orchestrate.sh" "$tmp/$org" 2>&1); rc=$?
    if [ "$rc" = 1 ] && ! grep -q 'SKIP' <<<"$out"; then echo "ok   kit missing in its own plugin: fails"
    else echo "FAIL kit missing in its own plugin: exit $rc, $out"; ok=1; fi
    out=$(bash "$here/test-orchestrate.sh" "$tmp/other" 2>&1); rc=$?
    if [ "$rc" = 0 ] && grep -q '^SKIP: ' <<<"$out"; then echo "ok   no kit in another plugin: the skip marker at column 0, exit 0"
    else echo "FAIL no kit in another plugin: exit $rc, $out"; ok=1; fi
    out=$(bash "$here/test-orchestrate.sh" "$tmp/missing" 2>&1); rc=$?
    if [ "$rc" = 1 ]; then echo "ok   a plugin root that doesn't exist fails"
    else echo "FAIL a plugin root that doesn't exist: exit $rc, $out"; ok=1; fi
    rm -rf "$tmp"
    return "$ok"
}
suite kit_missing kit_missing
suite orchestrate_check.py python3 -I "$kit/tests/orchestrate_check.py" "$root"
suite test_plan_state.py python3 -I "$kit/tests/test_plan_state.py" "$kit/scripts"
suite test_worker_guard.py python3 -I "$kit/tests/test_worker_guard.py" "$kit/scripts"
suite test_restack.py python3 -I "$kit/tests/test_restack.py"
suite test_find_run.py python3 -I "$kit/tests/test_find_run.py"
suite test_token_tally.py python3 -I "$kit/tests/test_token_tally.py" "$kit/scripts" "$root/skills/$org-standards/standards/plan-models.md"
# The merge gate's suite is not optional: a missing file is a failure (python exits 2), never a silent pass.
suite test_merge_gate.py python3 -I "$kit/tests/test_merge_gate.py" "$kit/scripts"
if [ "${#failed[@]}" -gt 0 ]; then
    printf 'test-orchestrate: %d suite(s) failed: %s\n' "${#failed[@]}" "${failed[*]}" >&2
    exit 1
fi
echo "test-orchestrate: all suites passed"
