#!/usr/bin/env bash
# Tests for scripts/merge_settings.py and scripts/repo-facts.sh against
# fixture repos, with a stub gh. Needs only bash, git, and python3.
set -uo pipefail

here=$(cd "$(dirname "$0")" && pwd)
merge="$here/../scripts/merge_settings.py"
facts="$here/../scripts/repo-facts.sh"
tmpl="$here/../templates/claude-settings.json"
gh_tmpl="$here/../templates/github-merge-settings.json"
bash_bin=$(command -v bash)
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
# Fixture repos read only their own config: the host's hooks, signing and
# includes (a runner sets core.hooksPath) would change the commits under test.
export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1
failures=0
pass() { printf '  ok    %s\n' "$1"; }
fail() { printf '  FAIL  %s\n' "$1" >&2; failures=$((failures + 1)); }
run()  { "$@" >"$work/out" 2>"$work/err"; }
expect_ok()   { local d="$1"; shift; if run "$@"; then pass "$d"; else fail "$d (exit $?)"; sed 's/^/        /' "$work/err" >&2; fi; }
expect_rc()   { local d="$1" want="$2"; shift 2; run "$@"; local rc=$?; if [ "$rc" = "$want" ]; then pass "$d"; else fail "$d: exit $rc, expected $want"; fi; }
expect_eq()   { if [ "$2" = "$3" ]; then pass "$1"; else fail "$1: expected '$3', got '$2'"; fi; }
expect_grep() { if grep -qF -- "$3" "$work/$2"; then pass "$1"; else fail "$1: no '$3' in $2"; sed 's/^/        /' "$work/$2" >&2; fi; }
expect_nogrep() { if grep -qF -- "$3" "$work/$2"; then fail "$1: '$3' in $2"; else pass "$1"; fi; }
jget() { python3 -c 'import json,sys; d=json.load(open(sys.argv[1]))
for k in sys.argv[2].split("."): d=d[k]
print(json.dumps(d))' "$1" "$2"; }
first_key() { python3 -c 'import json,sys; print(next(iter(json.load(open(sys.argv[1])))))' "$1"; }

printf 'templates\n'
expect_ok "claude-settings.json parses"          python3 -m json.tool "$tmpl"
expect_ok "github-merge-settings.json parses"    python3 -m json.tool "$gh_tmpl"
expect_eq "\$schema comes first"                 "$(first_key "$tmpl")" '$schema'
pr_tmpl="$here/../templates/pull_request_template.md"
if grep -qE '^## Review guide$' "$pr_tmpl" && grep -q '^Review tier: ' "$pr_tmpl"; then pass "PR template has the review guide and tier"; else fail "PR template lacks ## Review guide or Review tier:"; fi
if grep -qE '^## Before and after$' "$pr_tmpl"; then pass "PR template has the before and after"; else fail "PR template lacks ## Before and after"; fi
if grep -q '<img src=' "$pr_tmpl" && grep -q 'Visual changes' "$pr_tmpl"; then pass "PR template shows how to embed before/after images"; else fail "PR template lacks the embedded before/after image snippet"; fi
if grep -q '<a href=".*/blob/<sha>/' "$pr_tmpl"; then pass "PR template wraps the image in a blob link (the iOS app fallback)"; else fail "PR template's image snippet lacks the blob/<sha>/ link wrapper"; fi
if grep -q 'never go in any repo, private included' "$pr_tmpl"; then pass "PR template bars customer data, secrets and personal data from any repo"; else fail "PR template lacks the customer-data and secrets gate"; fi
# cwd is the temp dir: from this repo the hook reads the branch's own diff and, when that
# draws something, asks the bare template for an image.
if PERSONAL_REVIEW_GUIDE= python3 -I "$here/../../personal-review-guide/scripts/pr_body_guard.py" <<<"$(python3 -c 'import json,sys; print(json.dumps({"tool_name": "mcp__github__create_pull_request", "cwd": sys.argv[2], "tool_input": {"body": open(sys.argv[1]).read()}}))' "$pr_tmpl" "$work")" | grep -q deny; then
    fail "PR template trips the review-guide hook"
else
    pass "PR template passes the review-guide hook"
fi
copilot_tmpl="$here/../templates/copilot-instructions.md"
if grep -q '^# Code review$' "$copilot_tmpl" && grep -q 'blocking:' "$copilot_tmpl" && grep -q 'nit:' "$copilot_tmpl"; then pass "Copilot instructions have the heading and labels"; else fail "Copilot instructions lack # Code review or the labels"; fi

printf 'merge_settings.py\n'
# A fixture template with a nested object, so the merge's per-key rules have
# something to work on; the real template is only $schema.
mtmpl="$work/template.json"
cat > "$mtmpl" <<'EOF'
{
  "$schema": "https://json.schemastore.org/claude-code-settings.json",
  "outer": {
    "a": "on",
    "b": "on"
  }
}
EOF
t="$work/new/.claude/settings.json"
expect_ok "missing target: dry run succeeds"     python3 "$merge" "$mtmpl" "$t"
expect_eq "  ...writes nothing"                  "$(test -e "$t" && echo exists || echo absent)" absent
expect_ok "missing target: write"                python3 "$merge" "$mtmpl" "$t" --write
if cmp -s "$mtmpl" "$t"; then pass "  ...file equals the template"; else fail "  ...file differs from the template"; fi

t="$work/existing.json"
cat > "$t" <<'EOF'
{
    "permissions": {"allow": ["Bash(make test)"], "deny": ["Read(./.env)"]},
    "env": {"NOTE": "café"}
}
EOF
snap=$(cat "$t")
expect_ok "existing file: dry run"               python3 "$merge" "$mtmpl" "$t"
expect_eq "  ...changes nothing"                 "$(cat "$t")" "$snap"
expect_ok "existing file: --diff"                python3 "$merge" "$mtmpl" "$t" --diff
expect_grep "  ...diff adds outer"         out '+  "outer": {'
expect_eq "  ...still changes nothing"           "$(cat "$t")" "$snap"
expect_ok "existing file: write"                 python3 "$merge" "$mtmpl" "$t" --write
expect_eq "  ...permissions kept"                "$(jget "$t" permissions)" '{"allow": ["Bash(make test)"], "deny": ["Read(./.env)"]}'
expect_eq "  ...env kept, non-ASCII intact"      "$(grep -c 'café' "$t")" 1
expect_eq "  ...outer.a added"        "$(jget "$t" outer.a)" '"on"'
expect_eq "  ...\$schema first"                  "$(first_key "$t")" '$schema'
expect_eq "  ...2-space indent"                  "$(sed -n 2p "$t")" '  "$schema": "https://json.schemastore.org/claude-code-settings.json",'
snap=$(cat "$t")
expect_ok "second write"                         python3 "$merge" "$mtmpl" "$t" --write
expect_grep "  ...reports unchanged"             err "unchanged: $t"
expect_eq "  ...file identical"                  "$(cat "$t")" "$snap"

t="$work/conflict.json"
printf '{\n  "outer": {"a": null, "extra": true}\n}\n' > "$t"
chmod 600 "$t"
expect_ok "conflict: write without --take"       python3 "$merge" "$mtmpl" "$t" --write
expect_grep "  ...lists the kept value"          err 'kept: outer.a: null (template: "on")'
expect_eq "  ...kept value untouched"            "$(jget "$t" outer.a)" null
expect_eq "  ...missing sibling added"           "$(jget "$t" outer.b)" '"on"'
expect_eq "  ...extra key kept"                  "$(jget "$t" outer.extra)" true
expect_eq "  ...file mode kept"                  "$(python3 -c 'import os,sys; print(oct(os.stat(sys.argv[1]).st_mode & 0o777))' "$t")" 0o600
expect_ok "conflict: --take outer.a"  python3 "$merge" "$mtmpl" "$t" --write --take outer.a
expect_eq "  ...template value taken"            "$(jget "$t" outer.a)" '"on"'
snap=$(cat "$t")
expect_rc "--take with nothing to take fails"    2 python3 "$merge" "$mtmpl" "$t" --write --take outer.nope
expect_eq "  ...file untouched"                  "$(cat "$t")" "$snap"

t="$work/compliant.json"
cat > "$t" <<'EOF2'
{
    "$schema": "https://json.schemastore.org/claude-code-settings.json",
    "permissions": {"allow": ["Bash(make test)"]},
    "outer": {
        "b": "on",
        "a": "on"
    }
}
EOF2
cp "$t" "$work/compliant.orig"
expect_ok "reformat only: --diff"                python3 "$merge" "$mtmpl" "$t" --diff
expect_grep "  ...reports unchanged"             err "unchanged: $t"
expect_eq "  ...prints no diff"                  "$(cat "$work/out")" ""
expect_ok "reformat only: write"                 python3 "$merge" "$mtmpl" "$t" --write
expect_grep "  ...reports unchanged"             err "unchanged: $t"
if cmp -s "$t" "$work/compliant.orig"; then pass "  ...file byte for byte"; else fail "  ...file was rewritten"; fi

t="$work/schema-second.json"
printf '{"outer": {"a": "on", "b": "on"}, "$schema": "https://json.schemastore.org/claude-code-settings.json"}\n' > "$t"
expect_ok "key order only: --diff"               python3 "$merge" "$mtmpl" "$t" --diff
expect_grep "  ...\$schema move is a change"     err "would change: $t"

mkdir -p "$work/real" "$work/link/.claude"
printf '{"env": {"A": "1"}}\n' > "$work/real/settings.json"
ln -s "$work/real/settings.json" "$work/link/.claude/settings.json"
t="$work/link/.claude/settings.json"
expect_ok "symlinked target: write"              python3 "$merge" "$mtmpl" "$t" --write
expect_eq "  ...link kept"                       "$(test -L "$t" && echo link || echo file)" link
expect_eq "  ...real file updated"               "$(jget "$work/real/settings.json" outer.b)" '"on"'
expect_eq "  ...real file keeps its keys"        "$(jget "$work/real/settings.json" env.A)" '"1"'
expect_eq "  ...no temp file left"               "$(find "$work/link/.claude" "$work/real" -name '.merge_settings.*')" ""

for case in 'trailing-comma:{"a": 1,}' 'duplicate-keys:{"a": 1, "a": 2}' 'array:[1, 2]'; do
    name=${case%%:*}
    t="$work/bad-$name.json"
    printf '%s\n' "${case#*:}" > "$t"
    snap=$(cat "$t")
    expect_rc "bad input ($name) fails"          1 python3 "$merge" "$mtmpl" "$t" --write
    expect_eq "  ...file untouched"              "$(cat "$t")" "$snap"
done

printf 'repo-facts.sh\n'
stub="$work/stub"
mkdir -p "$stub"
cat > "$stub/gh" <<'EOF'
#!/usr/bin/env bash
case "$1" in
    --version) echo "gh version 0.0.0-stub"; exit 0 ;;
    api)
        printf '%s\n' "$@" > "$GH_ARGS_FILE"
        if [ -n "${GH_STUB_FAIL:-}" ]; then
            echo "gh: Must have admin rights to Repository. (HTTP 403)" >&2
            exit 1
        fi
        echo '{"allow_merge_commit":true,"allow_squash_merge":true,"default_branch":"main","full_name":"acme/widget","permissions":{"admin":false}}'
        ;;
esac
EOF
# ssh -G -- <host> prints what ~/.ssh/config would resolve it to.
cat > "$stub/ssh" <<'EOF'
#!/usr/bin/env bash
[ "$1" = -G ] || exit 255
shift
[ "$1" = -- ] && shift
printf '%s\n' "$1" >> "$SSH_ARGS_FILE"
case "$1" in
    github.com-lolay|github.com-agerpoint|gh-work) h=github.com ;;
    gl-work) h=gitlab.example.com ;;
    broken) exit 255 ;;
    *) h=$1 ;;
esac
printf 'user git\nhostname %s\nport 22\n' "$h"
EOF
chmod +x "$stub/gh" "$stub/ssh"
export GH_ARGS_FILE="$work/gh-args" SSH_ARGS_FILE="$work/ssh-args"

printf 'Python 3.9 floor\n'
# Every python3 block embedded in repo-facts.sh must compile on 3.9, where an f-string expression can't hold a
# backslash. Checked by walking each f-string's expressions (a newer python accepts the backslash, so compiling
# alone proves nothing), and by compiling with python3.9 through python3.11 when one is installed.
if python3 - "$facts" <<'PY'
import ast, re, sys
text = open(sys.argv[1]).read()
blocks = re.findall(r"python3 (?:-I )?(?:-c '(.*?)'|- [^\n]*<<'PY'\n(.*?)\nPY)", text, re.S)
bad = []
for one_liner, heredoc in blocks:
    src = one_liner or heredoc
    for node in ast.walk(ast.parse(src)):
        if isinstance(node, ast.FormattedValue) and "\\" in (ast.get_source_segment(src, node.value) or ""):
            bad.append(ast.get_source_segment(src, node.value))
if not blocks or bad:
    sys.exit(f"{len(blocks)} blocks; backslash inside f-string expressions: {bad}")
PY
then pass "no backslash inside an f-string expression"; else fail "repo-facts.sh embeds an f-string expression with a backslash (a SyntaxError before Python 3.12)"; fi
for old_python in python3.9 python3.10 python3.11; do
    command -v "$old_python" >/dev/null 2>&1 || continue
    if "$old_python" - "$facts" <<'PY'
import re, sys
text = open(sys.argv[1]).read()
for one_liner, heredoc in re.findall(r"python3 (?:-I )?(?:-c '(.*?)'|- [^\n]*<<'PY'\n(.*?)\nPY)", text, re.S):
    compile(one_liner or heredoc, "repo-facts.sh", "exec")
PY
    then pass "  ...every embedded script compiles on $old_python"; else fail "embedded script does not compile on $old_python"; fi
done

repo="$work/widget"
mkdir -p "$repo/.claude"
git -C "$repo" init -q
git -C "$repo" config user.email t@example.com
git -C "$repo" config user.name test
git -C "$repo" remote add origin https://github.com/acme/widget.git
printf '{\n  "permissions": {"allow": []}\n}\n' > "$repo/.claude/settings.json"
printf '{"model": "opus", "env": {"TOKEN": "s3cr3t-value"}}\n' > "$repo/.claude/settings.local.json"
printf '.claude/settings.local.json\n' > "$repo/.gitignore"
git -C "$repo" add -A && git -C "$repo" commit -qm init
snap=$(git -C "$repo" status --porcelain)

expect_ok "facts on a fixture repo"              env PATH="$stub:$PATH" "$bash_bin" "$facts" "$repo"
expect_grep "  ...owner/name from https origin"  out 'owner/name from origin: acme/widget'
expect_grep "  ...origin host"                   out 'origin host: github.com'
expect_grep "  ...settings.json tracked"         out 'tracked by git: yes'
expect_grep "  ...same as HEAD"                  out 'differs from HEAD: no'
expect_grep "  ...default branch from GitHub"    out 'origin default branch: origin/main (GitHub default_branch)'
expect_grep "  ...origin/main not fetched"       out 'same as origin/main: unknown (no local origin/main; fetch first)'
expect_grep "  ...settings.json contents"        out '    |   "permissions": {"allow": []}'
expect_grep "  ...local key names"               out 'top-level keys: model, env'
expect_grep "  ...local file ignored by git"     out 'ignored by git: yes'
expect_nogrep "  ...local values otherwise hidden" out 's3cr3t-value'
expect_grep "  ...no PR template"                 out '  present: no'
expect_grep "  ...no workflows"                  out '  workflows: none'
expect_grep "  ...GitHub values printed"         out '"allow_merge_commit": true'
expect_grep "  ...request names the repo"        gh-args 'repos/acme/widget'
for key in full_name default_branch $(python3 -c 'import json,sys; print(" ".join(json.load(open(sys.argv[1]))))' "$gh_tmpl"); do
    expect_grep "  ...filter reads $key"         gh-args "$key"
done
expect_eq "  ...read-only"                       "$(git -C "$repo" status --porcelain)" "$snap"

git -C "$repo" update-ref refs/remotes/origin/main HEAD
git -C "$repo" symbolic-ref refs/remotes/origin/HEAD refs/remotes/origin/main
expect_ok "local origin/HEAD"                    env PATH="$stub:$PATH" "$bash_bin" "$facts" "$repo"
expect_grep "  ...default branch from origin/HEAD" out 'origin default branch: origin/main (local origin/HEAD)'
expect_grep "  ...same as origin/main"           out 'same as origin/main (as of the last fetch): yes'
printf '{\n  "permissions": {"allow": ["Bash(ls)"]}\n}\n' > "$repo/.claude/settings.json"
expect_ok "settings.json edited, not committed"  env PATH="$stub:$PATH" "$bash_bin" "$facts" "$repo"
expect_grep "  ...differs from HEAD"             out 'differs from HEAD: yes'
expect_grep "  ...differs from origin/main"      out 'same as origin/main (as of the last fetch): no'
git -C "$repo" checkout -q -- .claude/settings.json
git -C "$repo" rm -q --cached .claude/settings.json
expect_ok "settings.json removed from the index" env PATH="$stub:$PATH" "$bash_bin" "$facts" "$repo"
expect_grep "  ...untracked"                     out 'tracked by git: no'
expect_grep "  ...still same as HEAD"            out 'differs from HEAD: no'
expect_grep "  ...still same as origin/main"     out 'same as origin/main (as of the last fetch): yes'
git -C "$repo" reset -q -- .claude/settings.json

mkdir -p "$repo/.github" && printf '## Summary\n\n## AI assistance\n' > "$repo/.github/PULL_REQUEST_TEMPLATE.md"
expect_ok "PR template without a review guide"   env PATH="$stub:$PATH" "$bash_bin" "$facts" "$repo"
expect_grep "  ...path in its own case"          out 'path: .github/PULL_REQUEST_TEMPLATE.md'
expect_grep "  ...no review guide"               out 'has ## Review guide: no'
expect_grep "  ...no before and after"           out 'has ## Before and after: no'
expect_grep "  ...contents verbatim"             out '    | ## AI assistance'
cp "$here/../templates/pull_request_template.md" "$repo/.github/PULL_REQUEST_TEMPLATE.md"
expect_ok "PR template from the baseline"        env PATH="$stub:$PATH" "$bash_bin" "$facts" "$repo"
expect_grep "  ...review guide"                  out 'has ## Review guide: yes'
expect_grep "  ...tier line"                     out 'has Review tier: line: yes'
expect_grep "  ...before and after"              out 'has ## Before and after: yes'
rm -r "$repo/.github"

mkdir -p "$repo/.github" && printf '# Style\n\nUse tabs.\n' > "$repo/.github/copilot-instructions.md"
expect_ok "Copilot instructions without review"  env PATH="$stub:$PATH" "$bash_bin" "$facts" "$repo"
expect_grep "  ...path"                          out 'path: .github/copilot-instructions.md'
expect_grep "  ...no Code review heading"        out 'has Code review heading: no'
expect_grep "  ...no blocking label"             out 'has blocking: label: no'
expect_grep "  ...contents verbatim"             out '    | Use tabs.'
cp "$here/../templates/copilot-instructions.md" "$repo/.github/copilot-instructions.md"
expect_ok "Copilot instructions from the baseline" env PATH="$stub:$PATH" "$bash_bin" "$facts" "$repo"
expect_grep "  ...Code review heading"           out 'has Code review heading: yes'
expect_grep "  ...blocking label"                out 'has blocking: label: yes'
rm -r "$repo/.github"

mkdir -p "$repo/.github/workflows"
cat > "$repo/.github/workflows/ci.yml" <<'EOF2'
on:
  pull_request:
    types: [opened, synchronize]
  # a draft skip, commented out
jobs:
  test:
    if: github.event.pull_request.draft == false
EOF2
printf 'on: push\n' > "$repo/.github/workflows/release.yaml"
mkdir "$repo/.github/workflows/old.yml"
expect_ok "workflows that skip drafts"           env PATH="$stub:$PATH" "$bash_bin" "$facts" "$repo"
expect_grep "  ...workflow path"                 out 'path: .github/workflows/ci.yml'
expect_grep "  ...pull_request trigger"          out 'mentions pull_request: yes'
expect_grep "  ...types line"                    out '    3: types: [opened, synchronize]'
expect_grep "  ...draft test"                    out '    7: if: github.event.pull_request.draft == false'
expect_nogrep "  ...comments left out"           out 'commented out'
expect_grep "  ...yaml extension read"           out 'path: .github/workflows/release.yaml'
expect_grep "  ...push-only workflow"            out 'mentions pull_request: no'
expect_nogrep "  ...a folder named *.yml skipped" out 'workflows/old.yml'
rm -r "$repo/.github"

# Docs facts: absent first (the fixture has only .claude and .gitignore), then present.
expect_ok "docs facts, nothing present"          env PATH="$stub:$PATH" "$bash_bin" "$facts" "$repo"
expect_grep "  ...no AGENTS.md"                  out 'AGENTS.md at the root: no'
expect_grep "  ...no CLAUDE.md"                  out 'CLAUDE.md at the root: no'
expect_nogrep "  ...no ## Docs line without AGENTS.md" out 'AGENTS.md has ## Docs heading'
expect_grep "  ...no top-level directories"      out 'top-level directories: none'
expect_grep "  ...no workflow runs lychee"       out 'workflows that run lychee: none'
printf '# Agents\n\n## Review surfaces\n' > "$repo/AGENTS.md"
printf '@AGENTS.md\n' > "$repo/CLAUDE.md"
mkdir -p "$repo/docs" "$repo/src" "$repo/.hidden" "$repo/node_modules/pkg" "$repo/build" "$repo/.github/workflows"
printf '# Docs\n' > "$repo/docs/README.md"
printf 'x\n' > "$repo/src/a.txt"
printf '# Pkg\n' > "$repo/node_modules/pkg/README.md"
printf 'on: push\n' > "$repo/.github/workflows/ci.yml"
expect_ok "docs facts, AGENTS.md without ## Docs" env PATH="$stub:$PATH" "$bash_bin" "$facts" "$repo"
expect_grep "  ...AGENTS.md present"             out 'AGENTS.md at the root: yes'
expect_grep "  ...CLAUDE.md present"             out 'CLAUDE.md at the root: yes'
expect_grep "  ...no ## Docs heading"            out 'AGENTS.md has ## Docs heading: no'
expect_grep "  ...directory with a README"       out 'top-level directory: docs/ README.md: yes'
expect_grep "  ...directory without one"         out 'top-level directory: src/ README.md: no'
expect_nogrep "  ...hidden directory skipped"    out 'top-level directory: .hidden'
expect_nogrep "  ...node_modules skipped"        out 'top-level directory: node_modules'
expect_nogrep "  ...build skipped"               out 'top-level directory: build'
expect_grep "  ...workflow without lychee"       out 'workflows that run lychee: none'
printf '# Agents\n\n## Docs\n\nLadder: x\n' > "$repo/AGENTS.md"
printf '# lychee --offline in a comment only\non: push\n' > "$repo/.github/workflows/ci.yml"
printf 'on: pull_request\njobs:\n  links:\n    steps:\n      - uses: lycheeverse/lychee-action@v2\n' > "$repo/.github/workflows/docs.yml"
expect_ok "docs facts, ## Docs and lychee"       env PATH="$stub:$PATH" "$bash_bin" "$facts" "$repo"
expect_grep "  ...## Docs heading"               out 'AGENTS.md has ## Docs heading: yes'
expect_grep "  ...lychee workflow named"         out 'workflows that run lychee: .github/workflows/docs.yml'
expect_nogrep "  ...comment mention ignored"     out 'ci.yml, '
rm -r "$repo/AGENTS.md" "$repo/CLAUDE.md" "$repo/docs" "$repo/src" "$repo/.hidden" "$repo/node_modules" "$repo/build" "$repo/.github"

expect_ok "gh refused"                           env PATH="$stub:$PATH" GH_STUB_FAIL=1 "$bash_bin" "$facts" "$repo"
expect_grep "  ...error reported"                out 'failed (exit 1): gh: Must have admin rights to Repository. (HTTP 403)'

nogh="$work/nogh"
mkdir -p "$nogh"
for t in git python3 sed head tr mktemp rm dirname; do ln -s "$(command -v "$t")" "$nogh/$t"; done
expect_ok "gh missing"                           env PATH="$nogh" "$bash_bin" "$facts" "$repo"
expect_grep "  ...says so"                       out 'gh: missing'

# PATH without ssh, for the unresolved-alias fallback.
nossh="$work/nossh"
mkdir -p "$nossh"
for t in bash git python3 sed head tr mktemp rm dirname awk readlink; do ln -s "$(command -v "$t")" "$nossh/$t"; done
ln -s "$stub/gh" "$nossh/gh"

# Each case: <ssh on PATH>|<url>|<origin host line>
for case in "yes|git@github.com:acme/widget.git|github.com" \
            "yes|ssh://git@github.com/acme/widget|github.com" \
            "yes|http://local_proxy@127.0.0.1:1234/git/acme/widget|127.0.0.1 (Claude Code cloud git proxy)" \
            "yes|git@github.com-lolay:acme/widget.git|github.com-lolay (ssh alias for github.com)" \
            "yes|ssh://git@github.com-agerpoint:22/acme/widget.git|github.com-agerpoint (ssh alias for github.com)" \
            "yes|ssh://git@ssh.github.com:443/acme/widget.git|ssh.github.com" \
            "yes|git@gh-work:acme/widget.git|gh-work (ssh alias for github.com)" \
            "yes|git@broken:acme/widget.git|broken (ssh alias, not resolved: ssh -G gave no hostname)" \
            "no|git@github.com-agerpoint:acme/widget.git|github.com-agerpoint (ssh alias, not resolved: no ssh)" \
            "no|git@gh-work:acme/widget.git|gh-work (ssh alias, not resolved: no ssh)" \
            "yes|git@github.com-nope:acme/widget.git|github.com-nope (ssh alias, not resolved: no Host entry)"; do
    has_ssh=${case%%|*} rest=${case#*|}
    url=${rest%%|*} want=${rest#*|}
    if [ "$has_ssh" = yes ]; then path="$stub:$PATH"; else path="$nossh"; fi
    git -C "$repo" remote set-url origin "$url"
    rm -f "$GH_ARGS_FILE"
    expect_ok "origin $url (ssh: $has_ssh)"      env PATH="$path" "$bash_bin" "$facts" "$repo"
    expect_grep "  ...owner/name parsed"         out 'owner/name from origin: acme/widget'
    expect_grep "  ...host"                      out "origin host: $want"
    expect_grep "  ...GitHub read"               gh-args 'repos/acme/widget'
done

for case in "yes|git@gitlab.com:acme/widget.git|gitlab.com" \
            "yes|https://attacker.example/lolay/widget.git|attacker.example" \
            "yes|https://gitlab.com/acme/widget.git|gitlab.com" \
            "yes|git@gl-work:acme/widget.git|gl-work (ssh -G hostname gitlab.example.com)" \
            "yes|git@github.com-mirror.example.net:acme/widget.git|github.com-mirror.example.net" \
            "no|git@github.com-mirror.example.net:acme/widget.git|github.com-mirror.example.net" \
            "yes|ssh://git@[::1]/acme/widget|[::1]" \
            "yes|git@[::1]:acme/widget.git|[::1]" \
            "yes|git@10.0.0.5:acme/widget.git|10.0.0.5" \
            "yes|ssh://git@192.168.1.255/acme/widget|192.168.1.255" \
            "no|git@gl.example.com:acme/widget.git|gl.example.com"; do
    has_ssh=${case%%|*} rest=${case#*|}
    url=${rest%%|*} want=${rest#*|}
    if [ "$has_ssh" = yes ]; then path="$stub:$PATH"; else path="$nossh"; fi
    git -C "$repo" remote set-url origin "$url"
    rm -f "$GH_ARGS_FILE" "$SSH_ARGS_FILE"
    expect_ok "origin $url (ssh: $has_ssh)"      env PATH="$path" "$bash_bin" "$facts" "$repo"
    expect_grep "  ...host"                      out "origin host: $want"
    expect_grep "  ...GitHub not read"           out "not read: origin host ${want%% (*} isn't github.com, the cloud git proxy, or an ssh alias for github.com"
    expect_eq "  ...gh not called"               "$(test -e "$GH_ARGS_FILE" && echo called || echo not)" not
    case "$want" in
        \[*|[0-9]*.[0-9]*.[0-9]*.[0-9]*) expect_eq "  ...ssh -G not run for an IP" "$(test -e "$SSH_ARGS_FILE" && echo called || echo not)" not ;;
    esac
done

for url in "$work/elsewhere/acme/widget.git" 'C:/repos/acme/widget.git' 'file:///srv/git/acme/widget.git'; do
    git -C "$repo" remote set-url origin "$url"
    rm -f "$GH_ARGS_FILE"
    expect_ok "origin $url"                      env PATH="$stub:$PATH" "$bash_bin" "$facts" "$repo"
    expect_grep "  ...host"                      out 'origin host: none (local path)'
    expect_grep "  ...GitHub not read"           out 'not read: origin is a local path, not GitHub'
    expect_eq "  ...gh not called"               "$(test -e "$GH_ARGS_FILE" && echo called || echo not)" not
done

# Each case: <url>|<origin line>
for case in 'https://gary:ghp_s3cr3t@github.com/acme/widget.git|https://***@github.com/acme/widget.git' \
            'https://ghp_s3cr3t@github.com/acme/widget.git|https://***@github.com/acme/widget.git' \
            'ssh://git:ghp_s3cr3t@github.com/acme/widget|ssh://git:***@github.com/acme/widget'; do
    url=${case%%|*}
    git -C "$repo" remote set-url origin "$url"
    expect_ok "credentials in origin"            env PATH="$stub:$PATH" "$bash_bin" "$facts" "$repo"
    expect_grep "  ...masked"                    out "origin: ${case#*|}"
    expect_nogrep "  ...secret not printed"      out 'ghp_s3cr3t'
    expect_grep "  ...owner/name parsed"         out 'owner/name from origin: acme/widget'
done

# A copy of the plugin without scripts/origin.py: the origin is not shown (never raw), GitHub is not read.
cp -R "$here/../../.." "$work/plugin-copy" && rm "$work/plugin-copy/scripts/origin.py"
git -C "$repo" remote set-url origin 'https://ghp_s3cr3t@github.com/acme/widget.git'
rm -f "$GH_ARGS_FILE"
expect_ok "origin.py missing"                    env PATH="$stub:$PATH" "$bash_bin" "$work/plugin-copy/skills/personal-repo-baseline/scripts/repo-facts.sh" "$repo"
expect_grep "  ...origin not shown"              out 'origin: not shown (origin.py unavailable at '
expect_nogrep "  ...secret not printed"          out 'ghp_s3cr3t'
expect_grep "  ...GitHub not read"               out 'not read: origin.py unavailable'
expect_grep "  ...owner/name unknown"            out 'owner/name from origin: unknown'
expect_eq "  ...gh not called"                   "$(test -e "$GH_ARGS_FILE" && echo called || echo not)" not

git -C "$repo" remote remove origin
printf '{"a": 1,}\n' > "$repo/.claude/settings.json"
expect_ok "no origin, broken settings.json"      env PATH="$stub:$PATH" "$bash_bin" "$facts" "$repo"
expect_grep "  ...GitHub not read"               out 'not read: no origin remote to name the repo'
expect_grep "  ...parse failure reported"        out 'parses: no:'

empty="$work/empty"
git init -q "$empty"
expect_ok "empty repo, no settings"              env PATH="$stub:$PATH" "$bash_bin" "$facts" "$empty"
expect_grep "  ...no commits"                    out 'commits on HEAD: 0'
expect_grep "  ...settings.json absent"          out 'present: no'
mkdir -p "$empty/.claude"
printf '{}\n' > "$empty/.claude/settings.json"
expect_ok "empty repo, new settings.json"        env PATH="$stub:$PATH" "$bash_bin" "$facts" "$empty"
expect_grep "  ...untracked"                     out 'tracked by git: no'
expect_grep "  ...HEAD unknown"                  out 'differs from HEAD: unknown (no commits)'

loose="$work/loose"
git init -q "$loose"
git -C "$loose" config user.email t@example.com
git -C "$loose" config user.name test
printf 'x\n' > "$loose/README.md"
git -C "$loose" add README.md && git -C "$loose" commit -qm init
mkdir -p "$loose/.claude"
printf '{}\n' > "$loose/.claude/settings.json"
expect_ok "untracked settings.json"              env PATH="$stub:$PATH" "$bash_bin" "$facts" "$loose"
expect_grep "  ...untracked"                     out 'tracked by git: no'
expect_grep "  ...not in HEAD"                   out 'differs from HEAD: yes (not in HEAD)'
expect_grep "  ...no default branch"             out "origin default branch: unknown (no local origin/HEAD, and GitHub didn't say)"

linked="$work/linked"
git init -q "$linked"
git -C "$linked" config user.email t@example.com
git -C "$linked" config user.name test
mkdir -p "$linked/.claude" "$linked/shared"
printf '{}\n' > "$linked/shared/settings.json"
ln -s ../shared/settings.json "$linked/.claude/settings.json"
git -C "$linked" add -A && git -C "$linked" commit -qm init
expect_ok "tracked symlinked settings.json"      env PATH="$stub:$PATH" "$bash_bin" "$facts" "$linked"
expect_grep "  ...symlink reported"              out 'symlink to: ../shared/settings.json'
expect_grep "  ...same as HEAD"                  out 'differs from HEAD: no'
ln -sf ../shared/other.json "$linked/.claude/settings.json"
cp "$linked/shared/settings.json" "$linked/shared/other.json"
expect_ok "symlink retargeted"                   env PATH="$stub:$PATH" "$bash_bin" "$facts" "$linked"
expect_grep "  ...differs from HEAD"             out 'differs from HEAD: yes'

if [ "$failures" -gt 0 ]; then
    printf 'test-repo-baseline: %d failed\n' "$failures" >&2
    exit 1
fi
printf 'test-repo-baseline: all passed\n'
