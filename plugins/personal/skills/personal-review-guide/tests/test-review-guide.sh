#!/usr/bin/env bash
# Tests for scripts/review_facts.py against a fixture repo with a base and a
# head. Needs only bash, git, and python3.
set -uo pipefail

here=$(cd "$(dirname "$0")" && pwd)
facts="$here/../scripts/review_facts.py"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
failures=0
pass() { printf '  ok    %s\n' "$1"; }
fail() { printf '  FAIL  %s\n' "$1" >&2; failures=$((failures + 1)); }
run()  { python3 -I "$facts" "$@" >"$work/out" 2>"$work/err"; }
expect_ok()     { local d="$1"; shift; if run "$@"; then pass "$d"; else fail "$d (exit $?)"; sed 's/^/        /' "$work/err" >&2; fi; }
expect_rc()     { local d="$1" want="$2"; shift 2; run "$@"; local rc=$?; if [ "$rc" = "$want" ]; then pass "$d"; else fail "$d: exit $rc, expected $want"; fi; }
expect_grep()   { if grep -qF -- "$2" "$work/out"; then pass "$1"; else fail "$1: no '$2' in output"; sed 's/^/        /' "$work/out" >&2; fi; }
expect_nogrep() { if grep -qF -- "$2" "$work/out"; then fail "$1: '$2' in output"; else pass "$1"; fi; }

export GIT_AUTHOR_NAME=t GIT_AUTHOR_EMAIL=t@example.com GIT_COMMITTER_NAME=t GIT_COMMITTER_EMAIL=t@example.com
export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1
repo="$work/repo"
mkdir -p "$repo" && cd "$repo" || exit 1
git init -q -b main
mkdir -p api orders tests docs .github
printf 'syntax = "proto3";\nmessage Order { string id = 1; }\n' > api/orders.proto
printf 'package orders\nfunc Create() {}\n' > orders/service.go
printf 'package orders\nfunc Put() {}\n' > orders/store.go
printf 'def test_a():\n    assert 1\n\ndef test_b():\n    assert 2\n' > tests/test_orders.py
printf 'old name\n' > docs/old.md
printf 'secret handling\n' > orders/auth_token.go
printf 'func Refund() {}\n' > orders/billing.go
git add -A && git commit -qm base
printf 'package orders\nfunc Put() {}\nfunc Get() {}\n' > orders/store.go
git commit -qam 'orders: add Get'

git switch -qc feature
printf 'syntax = "proto3";\nmessage Order { string id = 1; string status = 2; }\n' > api/orders.proto
mkdir -p migrations && printf 'ALTER TABLE orders ADD status text;\n' > migrations/002_status.sql
printf 'def test_a():\n    assert 1\n' > tests/test_orders.py
git mv docs/old.md docs/new.md
printf 'h1:abc\n' > go.sum
printf 'secret handling, rotated\n' > orders/auth_token.go
printf 'func Refund() {}\nfunc Void() {}\n' > orders/billing.go
printf 'func Run() {}\n' > orders/worker_pool.go
printf 'x\n' > orders/blockFactory.go
printf 'x\n' > orders/OrderWorker.kt
printf 'x\n' > orders/APIKey.kt
mkdir -p app/UI tests/UI && printf 'x\n' > app/UI/Onboarding.swift && printf 'x\n' > tests/UI/OnboardingTests.swift
printf 'package orders\nfunc Put() {}\nfunc Get() {}\nfunc List() {}\n' > orders/store.go
cat > AGENTS.md <<'EOF'
# Agents

## Review surfaces

### Rendered diagrams

- Counts: any change under `examples/`
- Tag: [check]
- Preview: required

## Visual changes

Show before and after renders.

## Docs

Ladder: `README.md` -> `docs/<area>.md`.

| When you | Update |
| --- | --- |
| Add or change an endpoint | `docs/<area>.md`, and `README.md` "Usage" |
| Add a migration | `specs/schema/` and the `make migrate` notes |
| Change billing | `docs/billing.md` |

## Other
EOF
printf '## Summary\n\n## Review guide\n' > .github/pull_request_template.md
mkdir -p specs/handoffs && printf 'plan\n' > specs/handoffs/plan-orders-otter.md
printf 'review\n' > specs/handoffs/plan-orders-otter-review.md
git add -A && git commit -qm 'add order status'

printf 'committed diff against main\n'
expect_ok "runs with --base main --committed"            --base main --committed
expect_grep "  ...names the base"                         "base_ref: main (--base)"
expect_grep "  ...lists the commit"                       "add order status"
expect_grep "  ...proto is api"                           "M +1 -1 api api/orders.proto"
expect_grep "  ...migration is schema"                    "A +1 -0 schema migrations/002_status.sql"
expect_grep "  ...go.sum is generated"                    "generated go.sum"
expect_grep "  ...rename keeps the old path"              "docs/new.md (from docs/old.md)"
expect_grep "  ...test lines removed"                     "M -3 tests/test_orders.py"
expect_grep "  ...security path"                         "security auth: orders/auth_token.go"
expect_grep "  ...financial path"                        "financial billing: orders/billing.go"
expect_grep "  ...concurrency path"                      "concurrency worker: orders/worker_pool.go"
expect_grep "  ...camelCase hump starts a word"          "concurrency worker: orders/OrderWorker.kt"
expect_grep "  ...acronym then word splits"              "security key: orders/APIKey.kt"
expect_nogrep "  ...no match inside a word"              ": orders/blockFactory.go"
visual=$(awk '/^== paths a person may look at/{on=1; next} /^==/{on=0} on' "$work/out")
if [ "$visual" = "  app/UI/Onboarding.swift" ]; then pass "  ...a screen path a person may look at, and not a test under UI/"
else fail "  ...visual paths section: got '$visual'"; fi
expect_grep "  ...hotspot changed, ranked first"         "1 6=2*3 orders/store.go"
expect_grep "  ...review surfaces section, verbatim"      "### Rendered diagrams"
expect_grep "  ...surface field kept"                     "- Preview: required"
expect_nogrep "  ...stops at the next ## heading"         "Show before and after renders."
expect_grep "  ...other before/after heading"             "mentions before/after, renders or snapshots: ## Visual changes"
expect_nogrep "  ...not a heading inside the section"      "snapshots: ### Rendered diagrams"
expect_grep "  ...docs map rows counted"                 "from AGENTS.md: 3 rows"
expect_grep "  ...docs map row's trigger"                "1. when: Add or change an endpoint"
expect_grep "  ...<name> matches one path part"          "docs/<area>.md: docs/new.md"
expect_grep "  ...untouched doc said so"                 "README.md: not changed"
expect_grep "  ...trailing / covers the folder"          "specs/schema/: not changed"
expect_nogrep "  ...a command is not a path"             "make migrate:"
expect_grep "  ...third row"                             "docs/billing.md: not changed"
mkdir -p real/guide && printf 'x\n' > real/guide/billing.md && ln -s real/guide guide && git add -A && git commit -qm 'symlinked docs'
awk '{ print } /^\| Change billing \|/ { print "| Touch billing docs | `guide/billing.md` |" }' AGENTS.md > AGENTS.tmp && mv AGENTS.tmp AGENTS.md
expect_ok "symlinked doc"                                 --base main
expect_grep "  ...matched under its real path"           "guide/billing.md: real/guide/billing.md"
git checkout -q -- AGENTS.md && git reset -q --hard HEAD~1
expect_grep "  ...PR template with a review guide"        ".github/pull_request_template.md (has ## Review guide: yes)"
expect_grep "  ...review draft listed"                    "specs/handoffs/plan-orders-otter-review.md"
expect_grep "  ...totals by bucket"                       "schema: 1 +1 -0"
anchor=$(printf '%s' api/orders.proto | sha256sum | cut -d' ' -f1)
expect_grep "  ...diff anchor is sha256 of the path"      "api/orders.proto #diff-$anchor"
expect_grep "  ...no GitHub origin"                       "github_repo: none (from origin)"
git remote add origin git@github.com:acme/orders.git
expect_ok "github origin"                                --base main --committed
expect_grep "  ...owner/repo from an ssh remote"          "github_repo: acme/orders (from origin)"
git remote set-url origin https://github.com/acme/orders
expect_ok "github https origin"                          --base main --committed
expect_grep "  ...owner/repo from an https remote"        "github_repo: acme/orders (from origin)"
git remote set-url origin git@github.com-work:acme/orders.git
expect_ok "ssh host alias origin"                        --base main --committed
expect_grep "  ...owner/repo from an alias"               "github_repo: acme/orders (from origin)"
git remote set-url origin ssh://git@ssh.github.com:443/acme/orders.git
expect_ok "ssh over 443 origin"                          --base main --committed
expect_grep "  ...owner/repo from ssh.github.com"         "github_repo: acme/orders (from origin)"
git remote set-url origin http://local_proxy@127.0.0.1:41923/git/acme/orders
expect_ok "cloud git proxy origin"                       --base main --committed
expect_grep "  ...owner/repo from the proxy"              "github_repo: acme/orders (from origin)"
git remote set-url origin https://gitlab.com/acme/orders.git
expect_ok "gitlab origin"                                --base main --committed
expect_grep "  ...is not a GitHub repo"                   "github_repo: none (from origin)"
git remote set-url origin https://attacker.example/acme/orders.git
expect_ok "attacker host origin"                         --base main --committed
expect_grep "  ...is not a GitHub repo either"            "github_repo: none (from origin)"
git remote set-url origin git@github.com:acme/orders.git
# A copy of the script with no plugin root above it can't load origin.py: it says so and carries on.
mkdir -p "$work/lone/scripts"; cp "$facts" "$work/lone/scripts/review_facts.py"
python3 -I "$work/lone/scripts/review_facts.py" --base main --committed >"$work/out" 2>"$work/err" \
    && pass "no origin.py: still runs" || fail "no origin.py: exit $?"
expect_grep "  ...says where it looked"                   "github_repo: unknown (origin.py unavailable at "
git remote remove origin

printf 'working tree\n'
printf 'package orders\nfunc Create() { retry() }\n' > orders/service.go
printf 'new\n' > orders/new.go
expect_ok "runs on the working tree by default"          --base main
expect_grep "  ...uncommitted change counts"              "source orders/service.go"
expect_grep "  ...untracked file listed apart"            "source orders/new.go"
printf 'x\n' > docs/billing.md
expect_ok "untracked doc"                                --base main
expect_grep "  ...counts for the docs map"                "docs/billing.md: docs/billing.md"
rm -f docs/billing.md
expect_ok "--committed leaves it out"                    --base main --committed
expect_nogrep "  ...no uncommitted file"                  "orders/service.go"
git checkout -q -- orders/service.go && rm orders/new.go

printf 'base discovery\n'
expect_ok "no remote: falls back to main"                --committed
expect_grep "  ...says how it found it"                   "base_ref: main (first that exists"
git switch -q main && git clone -q "$repo" "$work/clone" && git switch -q feature && git -C "$work/clone" switch -qc topic
expect_ok "clone: uses origin/HEAD"                      --committed "$work/clone"
expect_grep "  ...origin/main"                            "base_ref: origin/main (origin/HEAD)"

printf 'edges\n'
mkdir -p "$work/plain"
expect_rc "not a git repo: exit 1"                       1 "$work/plain"
git init -q -b trunk "$work/lonely" && git -C "$work/lonely" commit -q --allow-empty -m one
expect_ok "no base found: still prints"                  "$work/lonely"
expect_grep "  ...says none"                              "base_ref: none (none found)"
expect_grep "  ...no surfaces"                            "none"
if grep -A1 -F "== docs map" "$work/out" | grep -qx "  none"; then pass "  ...no docs map"; else fail "  ...no docs map"; fi

printf 'hotspots: rename and shallow clone\n'
hot="$work/hot"
git init -q -b main "$hot"
(cd "$hot" && mkdir src && printf 'a\nb\n' > src/motor.go && git add -A && git commit -qm one \
    && git mv src/motor.go src/engine.go && printf 'a\nb\nc\n' > src/engine.go && git commit -qam two \
    && printf 'a\nb\nc\nd\n' > src/engine.go && printf 'x\n' > src/café.go && mkdir src/motor.go \
    && printf 'x\n' > src/motor.go/keep.go && printf 'x\n' > 'src/old part.go' && git add -A && git commit -qm three \
    && git rm -q 'src/old part.go' && git commit -qm four \
    && git switch -qc feat && git mv src/engine.go src/core.go && printf 'x\ny\n' > src/café.go \
    && git add -A && git commit -qm move)
expect_ok "renamed hotspot"                              --base main --committed "$hot"
expect_grep "  ...history follows the earlier rename"    "1 12=3*4 src/core.go (from src/engine.go)"
expect_grep "  ...non-ASCII path, unquoted"              "1*1 src/café.go"
git clone -q --depth 1 --no-local "file://$hot" "$work/shallow" 2>/dev/null
expect_ok "shallow clone"                                "$work/shallow"
expect_grep "  ...hotspots unavailable"                  "unavailable: shallow clone"

printf 'pr_body_guard.py\n'
if python3 -I "$here/test_pr_body_guard.py" >"$work/guard" 2>&1; then pass "guard tests"; else fail "guard tests"; sed 's/^/        /' "$work/guard" >&2; fi
hooks="$here/../../../hooks/claude-hooks.json"
if python3 - "$hooks" <<'PY'
import json, re, sys
entries = json.load(open(sys.argv[1]))["hooks"]["PreToolUse"]
mine = [e for e in entries if any("personal-review-guide/scripts/pr_body_guard.py" in h["command"] for h in e["hooks"])]
assert len(mine) == 1 and len(mine[0]["hooks"]) == 1, "one entry, one hook"
m = re.compile(mine[0]["matcher"])
assert m.fullmatch("Bash") and m.fullmatch("mcp__github__create_pull_request"), "matcher covers Bash and MCP create"
assert not m.fullmatch("Read"), "matcher leaves other tools alone"
assert "exit 2" not in mine[0]["hooks"][0]["command"], "fails open"
PY
then pass "claude-hooks.json registers the guard, failing open"; else fail "claude-hooks.json registration"; fi

if [ "$failures" -gt 0 ]; then
    printf '%s review-guide test(s) failed\n' "$failures" >&2
    exit 1
fi
printf 'all review-guide tests passed\n'
