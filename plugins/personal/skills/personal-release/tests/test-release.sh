#!/usr/bin/env bash
# Tests for templates/build_info.py, templates/cut.py, templates/changelog.py
# and scripts/release_facts.py against fixture repos (its tags and releases in
# test_facts.py), the cut against the
# versioning standard's flows (test_flows.py), what happens to a tag after its cut
# and the release branches (test_pipeline.py), the workflow templates (actionlint, where installed), and
# that the flow pictures match flows.json (scripts/flows.py).
# Needs only git and python3: no test reaches GitHub.
set -uo pipefail

here=$(cd "$(dirname "$0")" && pwd)
facts="$here/../scripts/release_facts.py"
changelog="$here/../templates/changelog.py"
flows="$here/../scripts/flows.py"
build="$here/../templates/build_info.py"
cut="$here/../templates/cut.py"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
# Fixture repos read only their own config: the host's hooks, signing and
# includes (a runner sets core.hooksPath) would change the commits under test.
export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1
# Nor config passed in the environment (a runner rewrites URLs that way). No
# test may reach the network, so git gets the local and stand-in transports only.
unset GIT_CONFIG_COUNT GIT_CONFIG_PARAMETERS
export GIT_ALLOW_PROTOCOL=file:ssh
# The host's build label, CI summary and gh settings are not the tests'.
unset BUILD_LABEL BUILD_TAG BUILD_COMPONENT GITHUB_ACTIONS GITHUB_STEP_SUMMARY GH_HOST
failures=0
pass() { printf '  ok    %s\n' "$1"; }
fail() { printf '  FAIL  %s\n' "$1" >&2; failures=$((failures + 1)); }
expect_ok()   { local d="$1"; shift; if "$@" >"$work/out" 2>&1; then pass "$d"; else fail "$d"; sed 's/^/        /' "$work/out" >&2; fi; }
expect_fail() { local d="$1"; shift; if "$@" >"$work/out" 2>&1; then fail "$d (should have failed)"; else pass "$d"; fi; }
expect_eq()   { if [ "$2" = "$3" ]; then pass "$1"; else fail "$1: expected '$3', got '$2'"; fi; }
expect_grep() { if grep -qF -- "$2" "$work/out"; then pass "$1"; else fail "$1: no '$2' in output"; sed 's/^/        /' "$work/out" >&2; fi; }

fixture() {
    local repo="$work/$1"
    rm -rf "$repo"
    mkdir -p "$repo/packages/a" "$repo/node_modules/dep"
    cd "$repo" || exit 1
    git init -q && git config user.email t@example.com && git config user.name test
    printf '2.4.0\n' > version.txt
    cat > package.json <<'EOF'
{
  "name": "root",
  "private": true,
  "config": { "version": "9.9.9" },
  "version": "2.4.0",
  "dependencies": { "left-pad": "1.3.0" }
}
EOF
    printf '{\n  "name": "@example/a",\n  "version": "2.4.0"\n}\n' > packages/a/package.json
    printf '{ "name": "dep", "version": "0.1.0" }\n' > node_modules/dep/package.json
    cat > pyproject.toml <<'EOF'
[tool.other]
version = "7"

[project]
name = "example"
version = "2.4.0"
EOF
    cat > Cargo.toml <<'EOF'
[package]
name = "example"
version = "2.4.0"

[dependencies]
serde = { version = "1.0.200" }
EOF
    cat > CHANGELOG.md <<'EOF'
# Changelog

## [Unreleased]

- Add the thing
- Fix the other thing

## [v2.4.0] - 2026-01-01

- Earlier work
EOF
    git add -A && git add -f node_modules && git commit -qm init && git tag v2.4.0
    printf 'x\n' > work.txt && git add work.txt && git commit -qm "feat: more work"
}

printf 'flows.py\n'
expect_ok   "flow pictures match flows.json"         python3 "$flows" --check
printf '\n'
python3 "$here/test_flows.py" || fail "test_flows.py"
printf '\n'
python3 "$here/test_pipeline.py" || fail "test_pipeline.py"
printf '\n'
python3 "$here/test_facts.py" || fail "test_facts.py"

printf '\ncut.py\n'
cut_fixture() {  # cut_fixture <name>: fixture on main, on changelog fragments
    fixture "$1"
    git branch -M main
    mkdir .changelog && printf 'fragments\n' > .changelog/README.md
    printf '```release-note:added\nFrom a fragment\n```\n' > .changelog/one.txt
    git add -A && git commit -qm "a fragment"
}
unchanged() { printf '%s|%s|%s' "$(git rev-parse HEAD)" "$(git tag | tr '\n' ' ')" "$(git status --porcelain; git diff)"; }
at() { git show "$1:$2"; }
json_version() { python3 -c 'import json,sys;print(json.load(sys.stdin)["version"])'; }
cut_fixture c
snapshot=$(unchanged)
expect_ok   "dry run succeeds"                       python3 "$cut" --type release --dry-run
expect_grep "  ...names the tag"                     "Would cut v2.4.1"
expect_grep "  ...with no origin, pushes nothing"    'commit "bump to v2.4.2", push nothing'
expect_grep "  ...and says what it didn't check"     "Not checked: ci.yml, or whether v2.4.0 was published. there is no origin"
expect_eq   "  ...changes nothing"                   "$(unchanged)" "$snapshot"
expect_ok   "minor"                                  python3 "$cut" --type rc --level minor --dry-run
expect_grep "  ...v2.5.0-rc.1"                       "Would cut v2.5.0-rc.1"
expect_ok   "major"                                  python3 "$cut" --type rc --level major --dry-run
expect_grep "  ...v3.0.0-rc.1"                       "Would cut v3.0.0-rc.1"
expect_ok   "a release"                              python3 "$cut" --type release --date 2026-09-27
expect_grep "  ...says nothing was pushed"           "nothing was pushed, so nothing is building it"
expect_eq   "  ...an annotated tag with its build"   "$(git cat-file tag v2.4.1 | tail -1)" \
    "Build: 2.4.1+$(git rev-parse --short=7 'v2.4.1^{commit}') (400)"
expect_eq   "  ...committed by name"                 "$(git log -1 --format=%s 'v2.4.1^{commit}')" "release v2.4.1"
expect_eq   "  ...then the next patch"               "$(git log -1 --format=%s)" "bump to v2.4.2"
expect_eq   "  ...a clean tree"                      "$(git status --porcelain)" ""
expect_eq   "version.txt at the tag"                 "$(at v2.4.1 version.txt)" "2.4.1"
expect_eq   "  ...and after it"                      "$(cat version.txt)" "2.4.2"
expect_eq   "root package.json top-level version"    "$(at v2.4.1 package.json | json_version)" "2.4.1"
expect_eq   "  ...nested config.version untouched"   "$(python3 -c 'import json;print(json.load(open("package.json"))["config"]["version"])')" "9.9.9"
expect_eq   "workspace package.json"                 "$(at v2.4.1 packages/a/package.json | json_version)" "2.4.1"
expect_eq   "  ...and after it"                      "$(json_version < packages/a/package.json)" "2.4.2"
expect_eq   "node_modules untouched"                 "$(json_version < node_modules/dep/package.json)" "0.1.0"
expect_eq   "pyproject [project] version"            "$(grep -A3 '^\[project\]' pyproject.toml | sed -n 's/^version = "\(.*\)"/\1/p')" "2.4.2"
expect_eq   "  ...[tool.other] untouched"            "$(sed -n '2p' pyproject.toml)" 'version = "7"'
expect_eq   "Cargo [package] version"                "$(sed -n '3p' Cargo.toml)" 'version = "2.4.2"'
expect_eq   "  ...dependency version untouched"      "$(grep serde Cargo.toml)" 'serde = { version = "1.0.200" }'
expect_eq   "only version lines changed"             "$(git diff --numstat v2.4.0 v2.4.1 -- package.json packages pyproject.toml Cargo.toml version.txt | awk '{a+=$1; d+=$2} END {print a"/"d}')" "5/5"
expect_eq   "changelog: dated section, Unreleased folded in" "$(sed -n '3,9p' CHANGELOG.md | tr '\n' '|')" \
    "## [v2.4.1] - 2026-09-27||- Add the thing|- Fix the other thing||### Added||"
expect_grep_file() { if grep -qF -- "$3" "$2"; then pass "$1"; else fail "$1: no '$3' in $2"; fi; }
expect_grep_file "  ...the fragment's entry"         CHANGELOG.md "- From a fragment"
expect_grep_file "  ...older release intact"         CHANGELOG.md "## [v2.4.0] - 2026-01-01"
expect_eq   "  ...and the fragment deleted"          "$(ls -A .changelog)" "README.md"

printf '{\n  "name": "@example/a",\n  "version": "2.4.9"\n}\n' > packages/a/package.json
git commit -qam "out of step"
snapshot=$(unchanged)
expect_fail "refuses out-of-step fields"             python3 "$cut" --type rc
expect_grep "  ...names the file"                    "packages/a/package.json version is 2.4.9"
expect_grep "  ...as a refusal with a prompt"        "Prompt:"
expect_eq   "  ...and changes nothing"               "$(unchanged)" "$snapshot"
git reset -q --hard HEAD~1
for bad in v2.5.0 2.5.0-rc.1 2.5; do
    printf '%s\n' "$bad" > version.txt && git commit -qam bad
    expect_fail "refuses version.txt '$bad'"          python3 "$cut" --type rc
    git reset -q --hard HEAD~1
done
python3 "$cut" --type rc --level hotfix >/dev/null 2>&1
expect_eq   "an unknown level is a bad command line" "$?" "2"
expect_fail "level=build is not for a candidate"     python3 "$cut" --type rc --level build
expect_grep "  ...says what it cuts"                 "Refused to cut: level=build cuts a release again"
expect_fail "  ...nor for main"                      python3 "$cut" --type release --level build
expect_grep "  ...says where it is"                  "level=build repeats a release on its release branch"
expect_ok   "--at main is the default"               python3 "$cut" --type rc --at main --dry-run
expect_fail "a release branch needs an origin"       python3 "$cut" --type rc --at HEAD~1
expect_grep "  ...says so"                           "Refused to cut: there is no origin"
python3 "$cut" --type release --date 2026-13-01 >/dev/null 2>&1
expect_eq   "  ...and a date that isn't one"         "$?" "2"
expect_fail "a bump refuses patch"                   python3 "$cut" --type bump
expect_grep "  ...says what it takes"                "a bump takes minor or major"
expect_ok   "a bump"                                 python3 "$cut" --type bump --level minor
expect_eq   "  ...raises version.txt and the fields" "$(cat version.txt) $(json_version < package.json)" "2.5.0 2.5.0"
expect_eq   "  ...with no tag"                       "$(git tag --points-at HEAD)" ""
expect_grep "  ...titled for it"                     "Bumped to v2.5.0"
expect_fail "a bump only raises"                     python3 "$cut" --type bump --level minor
expect_grep "  ...says so"                           "version.txt already holds 2.5.0"

printf '\ncut.py refusals\n'
cut_fixture nested
printf 'inner/\n' > .gitignore && git add .gitignore && git commit -qm ignore
git worktree add -q --detach inner HEAD
expect_ok   "a checkout inside the repo isn't a changelog of it" python3 "$cut" --type rc --dry-run
expect_grep "  ...only the repo's own files"         "Files: version.txt, package.json, packages/a/package.json, pyproject.toml, Cargo.toml, CHANGELOG.md, .changelog/one.txt (removed)"
cut_fixture r
printf 'stray\n' > stray.txt
snapshot=$(unchanged)
expect_fail "refuses a dirty tree"                   python3 "$cut" --type rc
expect_grep "  ...naming what is in it"              "commit or remove stray.txt"
expect_fail "  ...a dry run too"                     python3 "$cut" --type rc --dry-run
expect_eq   "  ...and changes nothing"               "$(unchanged)" "$snapshot"
rm stray.txt
git switch -q -c topic
expect_fail "refuses off main"                       python3 "$cut" --type rc
expect_grep "  ...naming the branch"                 "Refused to cut: HEAD is on topic, not main"
git switch -q main
git clone -q --depth 1 "file://$work/r" "$work/r-shallow" && cd "$work/r-shallow" || exit 1
expect_fail "refuses a shallow clone"                python3 "$cut" --type rc
expect_grep "  ...says so"                           "Refused to cut: the clone is shallow"
cd "$work/r" || exit 1
printf '```release-note:bugfix\nWrong kind\n```\n' > .changelog/bad.txt
git add -A && git commit -qm bad
snapshot=$(unchanged)
expect_fail "refuses a malformed fragment"           python3 "$cut" --type rc
expect_grep "  ...naming it"                         ".changelog/bad.txt: unknown kind 'bugfix'"
expect_eq   "  ...and changes nothing"               "$(unchanged)" "$snapshot"
git rm -q .changelog/bad.txt && git commit -qm good
git rm -qr .changelog && git commit -qm "no fragments"
expect_fail "refuses with no .changelog/"            python3 "$cut" --type rc
expect_grep "  ...says what is missing"              "no CHANGELOG.md with a .changelog/ beside it"
git reset -q --hard HEAD~1

git init -q --bare "$work/r.git" && git remote add origin "$work/r.git" && git push -q origin main v2.4.0
git commit -qm "not pushed" --allow-empty
expect_fail "refuses when main isn't origin/main"    python3 "$cut" --type rc
expect_grep "  ...says so"                           "Refused to cut: main isn't origin/main"
git push -q origin main
printf '#!/bin/sh\necho no pushes today >&2\nexit 1\n' > "$work/r.git/hooks/pre-receive"
chmod +x "$work/r.git/hooks/pre-receive"
for kind in rc release; do
    snapshot=$(unchanged)
    expect_fail "a failed push refuses ($kind)"      python3 "$cut" --type "$kind"
    expect_grep "  ...says why"                      "no pushes today"
    expect_grep "  ...and that it was undone"        "what the cut made here was undone"
    expect_eq   "  ...main, the tags and the tree as before" "$(unchanged)" "$snapshot"
done
rm "$work/r.git/hooks/pre-receive"

# An origin that isn't on disk, reached through a stand-in ssh, and a stand-in gh
mkdir -p "$work/bin"
cat > "$work/bin/fake-ssh" <<'EOF'
#!/usr/bin/env bash
for command; do :; done
verb=${command%% *}
exec git "${verb#git-}" "$FAKE_ORIGIN"
EOF
cat > "$work/bin/gh" <<'EOF'
#!/usr/bin/env python3
import os, re, sys
if os.environ.get("FAKE_GH") != "up":
    sys.exit("gh: To get started with GitHub CLI, please run: gh auth login")
path = next(word for word in sys.argv if word.startswith("repos/"))
with open(os.environ["FAKE_GH_LOG"], "a") as log:
    log.write(" ".join(sys.argv[1:]) + "\n")
    if "--input" in sys.argv:
        log.write(sys.stdin.read() + "\n")
sha = re.search(r"head_sha=([0-9a-f]+)", path)
if sha:
    print('{"workflow_runs": [{"id": 1, "path": ".github/workflows/ci.yml", "status": "completed", '
          '"conclusion": "success", "head_sha": "%s", "html_url": "https://github.com/o/r/actions/runs/1"}]}'
          % sha.group(1))
elif "POST" in sys.argv:
    print('{"id": 1, "html_url": "https://github.com/o/r/releases/tag/untagged-1"}')
else:
    print("[]")
EOF
chmod +x "$work/bin/fake-ssh" "$work/bin/gh"
on_github() { PATH="$work/bin:$PATH" GIT_SSH_COMMAND="$work/bin/fake-ssh" GIT_SSH_VARIANT=simple \
    FAKE_ORIGIN="$work/r.git" FAKE_GH_LOG="$work/gh.log" "$@"; }
git remote set-url origin git@github.com:owner/repo.git
snapshot=$(unchanged)
expect_fail "an unreadable GitHub origin refuses"    on_github python3 "$cut" --type rc
expect_grep "  ...says so"                           "Refused to cut: GitHub can't be read"
expect_grep "  ...with the fix"                      "gh auth login"
expect_fail "  ...a dry run too"                     on_github python3 "$cut" --type rc --dry-run
expect_eq   "  ...and changes nothing"               "$(unchanged)" "$snapshot"
expect_ok   "  ...while the facts still run, signed out" on_github python3 "$facts"
expect_grep "  ...saying what wasn't checked"        "last published release: not checked: GitHub can't be read"
expect_grep "  ...with origin's branches still read" "open release branch: none"
git remote set-url origin git@git.example.com:owner/repo.git
expect_fail "  ...and an unknown host isn't a scratch repo" on_github python3 "$cut" --type rc --dry-run
git remote set-url origin git@github.com:owner/repo.git
export FAKE_GH=up
: > "$work/summary.md"
expect_ok   "a cut in a workflow, on GitHub"         on_github env GITHUB_ACTIONS=true \
    GITHUB_STEP_SUMMARY="$work/summary.md" python3 "$cut" --type rc
expect_grep "  ...hands back a workflow command"     "Next: gh workflow run cut.yml -f type=release -f level=patch -f dry_run=false"
expect_grep "  ...says what builds it"               "Now: the tag push starts the repo's own build and publish jobs"
expect_grep_file "  ...writes the run summary"       "$work/summary.md" "### Cut v2.4.1-rc.1"
expect_grep_file "  ...made a draft first"           "$work/gh.log" '"tag_name": "v2.4.1-rc.1"'
expect_eq   "  ...and pushed the tag"                "$(git -C "$work/r.git" tag --list 'v2.4.1*')" "v2.4.1-rc.1"
mkdir -p .github/workflows && : > .github/workflows/promote.yml
git add -A && git commit -qm "the pipeline" && git -C "$work/r.git" fetch -q "$PWD" main:main
git fetch -q "$work/r.git" main && git update-ref refs/remotes/origin/main FETCH_HEAD
expect_ok   "with promote.yml, a release dry run"    on_github env GITHUB_ACTIONS=true python3 "$cut" --type rc --dry-run
expect_ok   "  ...and the cut"                       on_github env GITHUB_ACTIONS=true python3 "$cut" --type rc
expect_grep "  ...says release.yml builds it"        "Now: release.yml is building it"
unset FAKE_GH

# PR 3's "Done when" line, as written
printf '\ncut.py, candidates and a bump from a v0.2.0 repo\n'
rm -rf "$work/when" "$work/when.git" "$work/copy" "$work/copy.git"
git init -q --bare "$work/when.git" && git init -q "$work/when" && cd "$work/when" || exit 1
git symbolic-ref HEAD refs/heads/main
git config user.email t@example.com && git config user.name test
cp "$here/../templates/cut.py" "$here/../templates/build_info.py" "$here/../templates/github.py" "$changelog" .
printf '0.2.0\n' > version.txt
printf '# Changelog\n\n## [v0.2.0] - 2026-01-01\n\n- Earlier work\n' > CHANGELOG.md
mkdir .changelog && printf 'fragments\n' > .changelog/README.md
git add -A && git commit -qm "release v0.2.0" && git tag -a v0.2.0 -m v0.2.0
for name in one two; do
    printf '```release-note:added\nThe %s thing\n```\n' "$name" > ".changelog/$name.txt"
    git add -A && git commit -qm "$name"
done
git remote add origin "$work/when.git" && git push -q origin main v0.2.0
cp -R "$work/when" "$work/copy"
git init -q --bare "$work/copy.git"
git -C "$work/copy" remote set-url origin "$work/copy.git" && git -C "$work/copy" push -q origin main v0.2.0
snapshot=$(unchanged)
expect_ok   "rc dry run"                             python3 cut.py --type rc --level patch --dry-run
expect_grep "  ...prints tag v0.2.1-rc.1"            "Would cut v0.2.1-rc.1"
expect_grep "  ...the files it would write"          "Files: version.txt, CHANGELOG.md, .changelog/one.txt (removed), .changelog/two.txt (removed)"
expect_grep "  ...and the command for real"          "Next: python3 cut.py --type rc --level patch"
expect_eq   "  ...changes nothing"                   "$(unchanged)" "$snapshot"
expect_eq   "  ...and leaves no bytecode behind"     "$(ls -d __pycache__ 2>/dev/null)" ""
expect_ok   "rc"                                     python3 cut.py --type rc --level patch
expect_eq   "  ...a commit"                          "$(git log -1 --format=%s)" "cut v0.2.1-rc.1"
expect_eq   "  ...and the tag, on origin too"        "$(git tag --points-at HEAD) $(git -C "$work/when.git" tag --list '*rc*')" "v0.2.1-rc.1 v0.2.1-rc.1"
short=$(git rev-parse --short=7 HEAD)
count=$(git rev-list --count HEAD)
expect_eq   "build_info.py on that commit"           "$(python3 build_info.py --tag v0.2.1-rc.1)" "0.2.1-rc.1+$short (${count}00)"
expect_ok   "a second run"                           python3 cut.py --type rc --level patch
expect_eq   "  ...makes rc.2"                        "$(git tag --points-at HEAD)" "v0.2.1-rc.2"
expect_eq   "  ...into the same section"             "$(grep -c '^## \[v0.2.1\]$' CHANGELOG.md)" "1"
expect_eq   "  ...which keeps its entries"           "$(grep -c '^- The .* thing$' CHANGELOG.md)" "2"
cd "$work/copy" || exit 1
expect_ok   "in a fresh copy, bump minor"            python3 cut.py --type bump --level minor
expect_eq   "  ...commits version.txt at 0.3.0"      "$(git show HEAD:version.txt)" "0.3.0"
expect_eq   "  ...with no tag"                       "$(git tag --points-at HEAD)" ""
expect_ok   "  ...and the next rc patch"             python3 cut.py --type rc --level patch
expect_eq   "  ...is v0.3.0-rc.1"                    "$(git tag --points-at HEAD)" "v0.3.0-rc.1"
git -C "$work/copy.git" tag v0 main~1
git fetch -q --tags origin
git -C "$work/copy.git" tag -f v0 main >/dev/null
expect_ok   "a rolling tag that moved doesn't block" python3 cut.py --type release --level patch --dry-run
expect_grep "  ...lists what the bump commit writes" "version.txt (bump commit)"

# PR 6's "Done when" line, the cut's half, with the scripts as a repo copies them
printf '\ncut.py --components, in a repo with api/ and web/app/\n'
rm -rf "$work/parts" "$work/parts.git"
git init -q --bare "$work/parts.git" && git init -q "$work/parts" && cd "$work/parts" || exit 1
git symbolic-ref HEAD refs/heads/main
git config user.email t@example.com && git config user.name test
mkdir -p scripts .github
cp "$cut" "$build" "$changelog" "$here/../templates/github.py" scripts/
cat > .github/release.json <<'EOF'
{"components": {"api": {"stages": ["dev", "test", "prod"], "auto": "test"},
                "web/app": {"stages": ["dev", "prod"], "auto": null}},
 "shared": {"shared": ["api", "web/app"]}}
EOF
for part in api:0.2.0 web/app:1.4.0; do
    dir=${part%:*}
    mkdir -p "$dir/.changelog" && printf 'fragments\n' > "$dir/.changelog/README.md"
    printf '%s\n' "${part#*:}" > "$dir/version.txt"
    printf '# Changelog\n' > "$dir/CHANGELOG.md"
done
git add -A && git commit -qm "the releases"
git tag -a api/v0.2.0 -m api/v0.2.0 && git tag -a web/app/v1.4.0 -m web/app/v1.4.0
printf '0.2.1\n' > api/version.txt && printf '1.4.1\n' > web/app/version.txt
printf '```release-note:added\nAn endpoint\n```\n' > api/.changelog/endpoint.txt
printf '```release-note:fixed\nA page\n```\n' > web/app/.changelog/page.txt
git add -A && git commit -qm "bumps and fixes"
git remote add origin "$work/parts.git" && git push -q origin main api/v0.2.0 web/app/v1.4.0
before=$(git rev-parse HEAD)
snapshot=$(unchanged)
both='api:minor web/app:patch'
expect_ok   "dry run"                                python3 scripts/cut.py --type rc --components "$both" --dry-run
expect_grep "  ...names both tags"                   "Would cut api/v0.3.0-rc.1, web/app/v1.4.1-rc.1"
expect_eq   "  ...changes nothing"                   "$(unchanged)" "$snapshot"
expect_ok   "the cut"                                python3 scripts/cut.py --type rc --components "$both"
expect_eq   "  ...one commit"                        "$(git rev-parse HEAD~1)" "$before"
tags='api/v0.3.0-rc.1 web/app/v1.4.1-rc.1 '
expect_eq   "  ...both tags on it"                   "$(git tag --points-at HEAD | tr '\n' ' ')" "$tags"
expect_eq   "  ...and on origin"                     "$(git -C "$work/parts.git" tag --list '*-rc.1' | tr '\n' ' ')" "$tags"
expect_eq   "  ...each component's changelog"        "$(grep -c '^## \[v0.3.0\]$' api/CHANGELOG.md) $(grep -c '^## \[v1.4.1\]$' web/app/CHANGELOG.md)" "1 1"

short=$(git rev-parse --short=7 HEAD)
code=$(( $(git rev-list --count HEAD) * 100 ))
expect_eq   "build_info.py --tag names the component" "$(python3 scripts/build_info.py --tag api/v0.3.0-rc.1)" "0.3.0-rc.1+$short ($code)"
expect_eq   "  ...--component too"                   "$(python3 scripts/build_info.py --component web/app)" "1.4.1-debug+$short ($code)"
expect_eq   "  ...or BUILD_COMPONENT"                "$(BUILD_COMPONENT=api python3 scripts/build_info.py --label dev)" "0.3.0-dev+$short ($code)"
expect_eq   "--env passes the component on"          "$(python3 scripts/build_info.py --tag web/app/v1.4.1-rc.1 --env | tail -1)" "BUILD_COMPONENT=web/app"
expect_eq   "  ...and what ends its artifacts' names" "$(python3 scripts/build_info.py --tag web/app/v1.4.1-rc.1 --env | tail -2 | head -1)" "BUILD_SUFFIX=@web-app"
expect_eq   "  ...and --field reads its version"     "$(python3 scripts/build_info.py --tag web/app/v1.4.1-rc.1 --field RELEASE)" "1.4.1"
expect_fail "with no component named, refuses"       python3 scripts/build_info.py
expect_grep "  ...listing them"                      "name one of api, web/app"
expect_fail "  ...and an unlisted one"               python3 scripts/build_info.py --component ../api
expect_grep "  ...by name"                           "there is no component ../api"
expect_fail "a tag of another component than asked"  python3 scripts/build_info.py --component api --tag web/app/v1.4.1-rc.1
expect_grep "  ...says whose it is"                  "web/app/v1.4.1-rc.1 is web/app's, not api's"
expect_fail "--components with --level"              python3 scripts/cut.py --type rc --components api:minor --level minor
python3 scripts/cut.py --type rc --components api >/dev/null 2>&1
expect_eq   "  ...and a pair with no level is a bad command line" "$?" "2"

# ...and the changelog check's half
printf '\nchangelog.py check, in that repo, whose shared/ both components link\n'
# a release's own commits, made in a copy so this repo stays at its candidates
cp -R "$work/parts" "$work/released" && git init -q --bare "$work/released.git" && cd "$work/released" || exit 1
git remote set-url origin "$work/released.git"
manifest() {  # manifest <version> [<more JSON>]: api's, on one line
    printf '{ "name": "x", "version": "%s"%s }\n' "$1" "${2:-}" > api/package.json
}
before=$(cat api/version.txt)
schema=", \"schema_version\": \"$before\""  # the version's own text, under a key that only ends in it
manifest "$before" "$schema" && git add -A && git commit -qm "a manifest" && git push -q origin main --tags
cut_from=$(git rev-parse HEAD)
expect_ok   "a release of both"                      python3 scripts/cut.py --type release --components "api:minor web/app:patch"
expect_ok   "  ...whose commits need no fragment"    python3 scripts/changelog.py check --base "$cut_from" --require
expect_eq   "  ...though they moved a manifest"      "$(git diff --name-only "$cut_from" -- api/package.json)" "api/package.json"
after=$(cat api/version.txt)
manifest "$after" ", \"schema_version\": \"$after\"" && git commit -qam "a schema version by hand"
expect_fail "a key that only ends in version isn't it" python3 scripts/changelog.py check --base "$cut_from" --require
git reset -q --hard HEAD~1
manifest "$after" "$schema"', "dependencies": { "left-pad": "1.3.0" }' && git commit -qam "a dependency"
expect_fail "a manifest changed past its version"    python3 scripts/changelog.py check --base "$cut_from" --require
expect_grep "  ...needs a fragment"                  "api/ changed with no fragment of its own"
manifest 9.0.0 && git commit -qam "a version by hand"
expect_fail "  ...as does a version version.txt didn't move with" python3 scripts/changelog.py check --base HEAD~1 --require
cd "$work/parts" || exit 1
note() {  # note <component> <words>
    printf '```release-note:changed\n%s\n```\n' "$2" > "$1/.changelog/$2.txt"
}
pr() {  # pr <branch>: a change under shared/, whose name git would quote
    git switch -q main && git switch -q -c "$1" && mkdir -p shared && printf 'x\n' > "shared/café.txt"
}
checked() { git add -A && git commit -qm change && python3 scripts/changelog.py check --base main --require; }
pr one-of-two && note api only-api
expect_fail "a shared change with a fragment in only one component" checked
expect_grep "  ...names the other"                   "shared/ changed and web/app links it"
expect_grep "  ...and where its fragment goes"       "add web/app/.changelog/<name>.txt"
if grep -qF "api links it" "$work/out"; then fail "api was named too"; else pass "  ...and only that one"; fi
expect_ok   "  ...which no-changelog skips"          python3 scripts/changelog.py check --base main
note web/app and-web
expect_ok   "with one in each, it passes"            checked
pr none-of-two && mkdir -p api && printf 'y\n' > api/code.txt
expect_fail "with none at all"                       checked
expect_grep "  ...both are named"                    "shared/ changed and api links it"
expect_grep "  ...both"                              "shared/ changed and web/app links it"
git switch -q main && git switch -q -c stray && printf 'y\n' > api/code.txt && mkdir -p .changelog && note . stray
expect_fail "a fragment in no component's folder"    checked
expect_grep "  ...is said to be read by no cut"      ".changelog/stray.txt is in no component's folder"
expect_grep "  ...and counts for none"               "add <component>/.changelog/<name>.txt"
git switch -q main && git switch -q -c own && printf 'y\n' > api/code.txt && note api own-change
expect_ok   "a component's own change needs only its own" checked
# PR 9's "Done when" line, the check's half
git switch -q main && git switch -q -c wrong-one && mkdir -p api && printf 'y\n' > api/code.txt && note web/app elsewhere
expect_fail "a change in api/ whose only fragment is in web/app/" checked
expect_grep "  ...names api"                         "api/ changed with no fragment of its own; add api/.changelog/<name>.txt"
if grep -qF "web/app links" "$work/out"; then fail "web/app was named too"; else pass "  ...and only api"; fi
expect_ok   "  ...which no-changelog skips"          python3 scripts/changelog.py check --base main
note api here
expect_ok   "  ...and with one in api/, it passes"   checked
git switch -q main && git switch -q -c notes-only && printf 'more\n' >> api/.changelog/README.md
printf '# Changelog\n\nBy release.\n' > web/app/CHANGELOG.md.new && tail -n +2 web/app/CHANGELOG.md >> web/app/CHANGELOG.md.new && mv web/app/CHANGELOG.md.new web/app/CHANGELOG.md
expect_ok   "only changelog files changed: none needed" checked
# a section nobody dated is a candidate's until the component's own tag names it
by_hand() {
    printf '# Changelog\n\n## [v0.3.0]\n\n### Added\n\n- An endpoint\n- By hand\n' > api/CHANGELOG.md
    git commit -qam by-hand && python3 scripts/changelog.py check --base main
}
git switch -q main && git switch -q -c by-hand
expect_fail "a hand-written entry in a component's candidate section" by_hand
expect_grep "  ...is turned down"                    "api/CHANGELOG.md gains '- By hand'"
git tag -a api/v0.3.0 -m api/v0.3.0 main
expect_ok   "  ...and once api/v0.3.0 is released, is a fix to it" python3 scripts/changelog.py check --base main
git switch -q main && git tag -d api/v0.3.0 >/dev/null
expect_ok   "preview covers each component"          python3 scripts/changelog.py preview
expect_grep "  ...api"                               "== api/CHANGELOG.md"
expect_grep "  ...web/app"                           "== web/app/CHANGELOG.md"
expect_fail "release leaves components to cut.py"    python3 scripts/changelog.py release 9.9.9
expect_grep "  ...says so"                           "cut.py writes their changelogs"
cp "$here/../templates/changelog-index.md" CHANGELOG.md
git add CHANGELOG.md && git commit -qm "the index"
expect_ok   "the index template is not a changelog to the check" python3 scripts/changelog.py check --base HEAD~1

printf '\nworkflow templates\n'
if python3 - "$here"/../templates/*.yml <<'EOF'
import re, sys
found = []
for path in sys.argv[1:]:
    text = open(path).read()
    blocks = re.findall(r"^( +)(?:- )?run: (\|\n(?:\1 .*\n|\n)+|.*\n)", text, re.M)
    found += [f"{path}: an expression inside run:" for _, body in blocks if "${{" in body]
    found += [f"{path}: a step named for a script: {name}" for name in re.findall(r"^\s+(?:- )?name: (.*)$", text, re.M)
              if re.search(r"\.(py|sh)\b", name)]
print("\n".join(found))
sys.exit(1 if found else 0)
EOF
then pass "no template interpolates into a run: script, or names a step for a script"
else fail "a template puts an expression inside run:, or names a step for a script"; fi

printf '\nworkflow templates, actionlint\n'
# Linted where an adopting repo has them: .github/workflows/, beside a ci.yml
# that keeps the contract dev.yml states, which the callers' inputs are checked
# against.
if command -v actionlint >/dev/null 2>&1; then
    lint="$work/lint"
    mkdir -p "$lint/.github/workflows" && cd "$lint" || exit 1
    git init -q
    cp "$here"/../templates/*.yml .github/workflows/
    cat > .github/workflows/ci.yml <<'EOF'
name: CI
on:
  pull_request:
  merge_group:
  workflow_call:
permissions:
  contents: read
concurrency:
  group: ci-${{ github.ref }}
  cancel-in-progress: ${{ github.event_name == 'pull_request' }}
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7
      - run: make test
  build:
    if: github.event_name == 'pull_request' || github.event_name == 'merge_group'
    uses: ./.github/workflows/build.yml
    with:
      ref: ${{ github.sha }}
      label: debug
EOF
    # actionlint 1.7.12, the newest release, carries an action.yml of
    # create-github-app-token@v3 from before its client-id input: it reports
    # client-id as unknown and the deprecated app-id as missing. The action has
    # client-id. Ignored in the files that mint an App token and no others; drop
    # this when a release knows the input.
    {
        echo 'paths:'
        for name in branch cut dev promote; do
            printf '  .github/workflows/%s.yml:\n    ignore:\n' "$name"
            echo "      - 'input \"client-id\" is not defined in action \"actions/create-github-app-token@v3\"'"
            echo "      - 'missing input \"app-id\" which is required by action \"actions/create-github-app-token@v3\"'"
            # actionlint 1.7.12 doesn't know concurrency's queue key yet either
            case "$name" in dev|promote) echo "      - 'unexpected key \"queue\" for \"concurrency\" section'" ;; esac
        done
    } > .github/actionlint.yaml
    expect_ok "every template passes" actionlint
    # Several components: ci.yml's jobs exactly as dev.yml's note gives them, and dev.yml
    # without its top-level group, which setup.md has such a repo delete
    cp .github/workflows/ci.yml "$work/ci.yml" && cp .github/workflows/dev.yml "$work/dev.yml"
    sed '/^  build:$/,$d' "$work/ci.yml" > .github/workflows/ci.yml
    sed -n '/^#     With several components it builds/,/^name:/p' "$work/dev.yml" | sed -n 's/^#       //p' >> .github/workflows/ci.yml
    sed '/^concurrency:$/,/^  cancel-in-progress: false$/d' "$work/dev.yml" > .github/workflows/dev.yml
    expect_eq "  ...dev.yml loses one block" "$(grep -c '^concurrency:' .github/workflows/dev.yml)" "0"
    expect_eq "  ...and ci.yml's note is three jobs" "$(grep -cE '^  (changed|build|builds):$' .github/workflows/ci.yml)" "3"
    expect_ok "every template passes, with several components" actionlint
    cp "$work/ci.yml" .github/workflows/ci.yml && cp "$work/dev.yml" .github/workflows/dev.yml
    # a job can't wait for a group its own run holds
    expect_fail "  ...and no job of dev.yml's asks for the run's own group" grep -q '^      group: deploy-dev\b' .github/workflows/dev.yml
    # a component's stages share a group: the default queue of one would cancel a waiting promotion
    expect_ok "  ...and a waiting promotion isn't cancelled" grep -q '^      queue: max ' .github/workflows/promote.yml
    sed 's/^      label: dev$/      flavor: dev/' .github/workflows/dev.yml > "$work/dev.yml"
    cp "$work/dev.yml" .github/workflows/dev.yml
    expect_fail "  ...and a caller's input that build.yml lacks is caught" actionlint
    expect_grep "  ...by name"                       "flavor"
    cd "$work" || exit 1
else
    echo "  SKIP: actionlint isn't installed; the workflow templates are not linted"
fi

printf '\nrelease_facts.py release lines\n'
fixture lines
git switch -q -c release/v2
expect_ok   "facts on a major line"                  python3 "$facts"
expect_grep "  ...names it"                          "release line: v2 (major line: patches and minors)"
git switch -q -c release/v2.4
expect_ok   "facts on a minor line"                  python3 "$facts"
expect_grep "  ...names it"                          "release line: v2.4 (minor line: patches only)"

printf '\nrelease_facts.py\n'
fixture b
git branch -M main
printf '{\n  "name": "@example/a",\n  "version": "2.4.1-rc.1"\n}\n' > packages/a/package.json
git commit -qam "bump a"
expect_ok   "facts run"                              python3 "$facts" --next minor
sha=$(git rev-parse --short=7 HEAD)
count=$(git rev-list --count HEAD)
expect_grep "newest release tag"                     "newest release tag: v2.4.0"
expect_grep "  ...not taken as published"            "last published release: not checked: there is no origin"
expect_grep "commits since the tag"                  "commits since v2.4.0 (the newest release tag here; whether it is published wasn't checked): 2"
expect_grep "  ...listed"                            "feat: more work"
expect_grep "build-version string"                   "build-version for HEAD: 2.4.0+$sha ($count)"
expect_grep "flags a pre-release suffix"             "has a pre-release/dev suffix"
expect_grep "flags a field that differs"             "differs from version.txt (2.4.0)"
expect_grep "private package noted"                  "package.json: version = 2.4.0  [private]"
if grep -q 'node_modules' "$work/out"; then fail "node_modules showed up in facts"; else pass "tracked node_modules skipped"; fi
expect_grep "changelog entries counted"              "## [Unreleased]: 2 entries"
expect_grep "surfaces: npm"                          "npm package (packages/a/package.json)"
expect_grep "surfaces: python"                       "Python package"
expect_grep "--next"                                 "minor: 2.4.0 -> 2.5.0"
expect_grep "labelled build string"                  "build string (a local build of this checkout): 2.4.0-debug+$sha"
# From a subdirectory, the version files are still found (ls-files runs from the root).
(cd packages/a && python3 "$facts") >"$work/out" 2>"$work/err" && pass "facts run from a subdirectory" || fail "facts from a subdirectory: exit $?"
expect_grep "  ...finds the root's pyproject"      "Python package"
expect_grep "  ...and the surfaces"                 "npm package (packages/a/package.json)"
# A tracked name that isn't UTF-8 (where the filesystem allows one; APFS doesn't).
if touch "$(printf 'caf\351.txt')" 2>/dev/null && [ -e "$(printf 'caf\351.txt')" ]; then
    git add "$(printf 'caf\351.txt')" && git commit -qm "chore: latin-1 name"
    expect_ok "facts with a non-UTF-8 file name"     python3 "$facts"
    sha=$(git rev-parse --short HEAD); count=$(git rev-list --count HEAD)
else
    pass "non-UTF-8 file name: the filesystem refuses one, nothing to check"
fi
printf 'y\n' >> work.txt
expect_ok   "facts on a dirty tree"                  python3 "$facts"
expect_grep "  ...dirty build-version"               "2.4.0+$sha.dirty ($count)"
if grep -qiE 'recommend|should (bump|release)' "$work/out"; then fail "facts made a recommendation"; else pass "facts make no recommendation"; fi

printf '\nbuild_info.py\n'
fresh() {  # fresh <name> <version>: a repo on main with two commits and version.txt
    local repo="$work/$1"
    rm -rf "$repo"
    mkdir -p "$repo"
    cd "$repo" || exit 1
    git init -q && git symbolic-ref HEAD refs/heads/main
    git config user.email t@example.com && git config user.name test
    printf '%s\n' "$2" > version.txt
    git add version.txt && git commit -qm "start" && git commit -qm "second" --allow-empty
}
fresh build 0.2.1
s=$(git rev-parse --short=7 HEAD)
expect_ok   "no flag is a debug build"               python3 "$build"
expect_eq   "  ...count x 100"                       "$(cat "$work/out")" "0.2.1-debug+$s (200)"
expect_eq   "--label dev"                            "$(python3 "$build" --label dev)" "0.2.1-dev+$s (200)"
expect_eq   "BUILD_LABEL does the same"              "$(BUILD_LABEL=dev python3 "$build")" "0.2.1-dev+$s (200)"
expect_eq   "  ...a flag wins"                       "$(BUILD_LABEL=dev python3 "$build" --label debug)" "0.2.1-debug+$s (200)"
expect_eq   "  ...empty counts as unset"             "$(BUILD_LABEL='' BUILD_TAG='' python3 "$build")" "0.2.1-debug+$s (200)"
full=$(git rev-parse HEAD)
expect_eq   "--env prints every part"                "$(python3 "$build" --env | tr '\n' '|')" \
    "VERSION=0.2.1-debug|SHA=$s|BUILD_CODE=200|BUILD_VERSION=0.2.1-debug+$s|RELEASE=0.2.1|COMMIT=$full|DIRTY=false|"
expect_eq   "--field prints one"                     "$(python3 "$build" --field BUILD_CODE)" "200"
git tag -a v0.2.1-rc.1 -m v0.2.1-rc.1
expect_eq   "a tagged commit with no flag is debug"  "$(python3 "$build")" "0.2.1-debug+$s (200)"
expect_eq   "--tag of a candidate"                   "$(python3 "$build" --tag v0.2.1-rc.1)" "0.2.1-rc.1+$s (200)"
expect_eq   "BUILD_TAG does the same"                "$(BUILD_TAG=v0.2.1-rc.1 python3 "$build")" "0.2.1-rc.1+$s (200)"
git tag v0.2.1 && git tag v0.2.1+2
expect_fail "an empty --tag isn't a debug build"     python3 "$build" --tag ""
expect_eq   "--tag of a release has no label"        "$(python3 "$build" --tag v0.2.1)" "0.2.1+$s (200)"
expect_eq   "  ...nor does a +N"                     "$(python3 "$build" --tag v0.2.1+2)" "0.2.1+$s (200)"
expect_fail "--tag refuses a tag that isn't there"   python3 "$build" --tag v0.2.1-rc.9
expect_grep "  ...says so"                           "Refused to stamp the build: there is no tag v0.2.1-rc.9"
expect_grep "  ...and that nothing happened"         "Did: nothing"
expect_fail "--tag refuses what isn't a tag name"    python3 "$build" --tag=--help
git tag v0.3.0
expect_fail "--tag refuses another version's tag"    python3 "$build" --tag v0.3.0
expect_grep "  ...naming version.txt"                "version.txt holds 0.2.1"
printf 'x\n' > untracked.txt
expect_eq   "a dirty tree says so"                   "$(python3 "$build")" "0.2.1-debug+$s.dirty (200)"
expect_eq   "  ...in DIRTY too"                      "$(python3 "$build" --field DIRTY)" "true"
rm untracked.txt
git commit -qm third --allow-empty
expect_fail "--tag refuses a tag that isn't at HEAD" python3 "$build" --tag v0.2.1
expect_grep "  ...says so"                           "v0.2.1 isn't at HEAD"
printf '1000\n' > build-offset.txt && git add build-offset.txt && git commit -qm offset
expect_eq   "build-offset.txt is added"              "$(python3 "$build" --field BUILD_CODE)" "1400"
printf '1e3\n' > build-offset.txt
expect_fail "refuses a build-offset.txt that isn't a number" python3 "$build"
git checkout -q -- build-offset.txt
git rm -q build-offset.txt && git commit -qm "drop the offset"      # 5 commits on main
printf 'v0.2.1\n' > version.txt
expect_fail "refuses a version.txt that isn't X.Y.Z" python3 "$build"
git checkout -q -- version.txt

git switch -q -c topic && git commit -qm one --allow-empty && git commit -qm two --allow-empty
expect_eq   "a branch counts from where it left main" "$(python3 "$build" --field BUILD_CODE)" "502"
git switch -q main && git commit -qm later --allow-empty && git switch -q topic
expect_eq   "  ...not from where main is now"        "$(python3 "$build" --field BUILD_CODE)" "502"
git merge -q --no-ff --no-edit main
expect_eq   "  ...and merging main in counts once"   "$(python3 "$build" --field BUILD_CODE)" "503"
git tag v0.2.1+3
git switch -q main && git branch -qD topic && git switch -q --detach v0.2.1+3
expect_eq   "  ...the tag keeps it, branch gone"     "$(python3 "$build" --tag v0.2.1+3 --field BUILD_CODE)" "503"
git switch -q main && git switch -q -c long
n=0; while [ "$n" -lt 100 ]; do git commit -qm c --allow-empty; n=$((n + 1)); done
git tag v0.2.1+4
expect_eq   "a debug build goes past 99 commits"     "$(python3 "$build" --field BUILD_CODE)" "700"
expect_fail "a tag's build refuses past 99"          python3 "$build" --tag v0.2.1+4
expect_grep "  ...says to bring it back"             "bring the branch back to main and cut from main"

git clone -q --depth 1 "file://$work/build" "$work/shallow" && cd "$work/shallow" || exit 1
expect_fail "refuses a shallow clone"                python3 "$build"
expect_grep "  ...naming the fixes"                  "git fetch --unshallow (in a workflow, checkout with fetch-depth: 0)"
fresh nomain 0.1.0
git branch -m trunk
expect_fail "refuses with no main to count from"     python3 "$build"
expect_grep "  ...says so"                           "there is no main to count from"
expect_fail "--label with --tag is a bad command line" python3 "$build" --label dev --tag v0.1.0
python3 "$build" --label beta >/dev/null 2>&1
expect_eq   "  ...exit 2, as for an unknown label"   "$?" "2"

printf '\nchangelog.py\n'
fragment() {  # fragment <path> <kind> <body>
    mkdir -p "$(dirname "$1")"
    printf '```release-note:%s\n%s\n```\n' "$2" "$3" > "$1"
}
commit_at() {  # commit_at <epoch> <message>: fixed times make merge order testable
    GIT_AUTHOR_DATE="@$1 +0000" GIT_COMMITTER_DATE="@$1 +0000" git commit -qm "$2"
}
fixture frag
git branch -M main
mkdir .changelog && printf 'keeps the directory\n' > .changelog/README.md
cat > CHANGELOG.md <<'EOF'
# Changelog

## [Unreleased]

### Added

- Legacy entry from before fragments

## [v2.4.0] - 2026-01-01

- Earlier work
EOF
git add -A && commit_at 1700000000 "adopt fragments"
adopted=$(git rev-parse HEAD)
# Written in one order, merged in the other, and named against both: the
# release must follow merge order, not authoring time or file name.
git switch -q -c one
fragment .changelog/zeta-feature.txt added 'Zeta feature, merged first'
git add -A && commit_at 1700000200 "add zeta"
git switch -q main && git switch -q -c two
fragment .changelog/alpha-fix.txt fixed $'Alpha fix with a long body\nthat wraps onto a second line'
printf '```release-note:added\nAlpha feature, merged second\n```\n' >> .changelog/alpha-fix.txt
git add -A && commit_at 1700000100 "add alpha"
git switch -q main
merge_at() { GIT_AUTHOR_DATE="@$1 +0000" GIT_COMMITTER_DATE="@$1 +0000" git merge -q --no-ff --no-edit "$2"; }
expect_ok   "branches with fragments merge cleanly"  merge_at 1700000300 one
expect_ok   "  ...in either order"                   merge_at 1700000400 two
expect_ok   "check passes on valid fragments"        python3 "$changelog" check
expect_ok   "preview"                                python3 "$changelog" preview
expect_grep "  ...shows a fragment entry"            "- Zeta feature, merged first"

# The same two changes as CHANGELOG.md appends conflict: the problem fragments solve.
git switch -q -c append-one "$adopted" && printf -- '- One\n' >> CHANGELOG.md && git commit -qam one
git switch -q -c append-two "$adopted" && printf -- '- Two\n' >> CHANGELOG.md && git commit -qam two
expect_fail "  ...while two CHANGELOG.md appends conflict" git merge -q --no-edit append-one
git merge --abort 2>/dev/null
git switch -q main

expect_ok   "release assembles the fragments"        python3 "$changelog" release 2.4.1 --date 2026-10-08
expect_grep "  ...reports removed fragments"         "removed .changelog/alpha-fix.txt"
cat > "$work/want" <<'EOF'
# Changelog

## [v2.4.1] - 2026-10-08

### Added

- Legacy entry from before fragments
- Zeta feature, merged first
- Alpha feature, merged second

### Fixed

- Alpha fix with a long body
  that wraps onto a second line

## [v2.4.0] - 2026-01-01

- Earlier work
EOF
if diff -u "$work/want" CHANGELOG.md >"$work/out" 2>&1; then pass "  ...release section in merge order"; else fail "  ...release section"; sed 's/^/        /' "$work/out" >&2; fi
expect_eq   "  ...fragments deleted, README kept"    "$(ls -A .changelog)" "README.md"
git add -A && git commit -qm "release v2.4.1"
expect_ok   "an empty release still works"           python3 "$changelog" release 2.4.2 --date 2026-10-09 --dry-run
expect_grep "  ...and says it's empty"               "the release heading is empty"
expect_fail "refuses a version already released"     python3 "$changelog" release 2.4.1 --dry-run
expect_grep "  ...naming the heading"                "already has ## [v2.4.1]"

fragment .changelog/first.txt added 'First candidate entry'
git add -A && git commit -qm first
expect_ok   "undated: a candidate's heading"         python3 "$changelog" release 2.4.2 --undated
expect_eq   "  ...has no date"                       "$(grep -c '^## \[v2.4.2\]$' CHANGELOG.md)" "1"
git add -A && git commit -qm "first candidate"
fragment .changelog/second.txt added 'Second candidate entry'
printf '```release-note:security\nA security entry\n```\n' > .changelog/third.txt
git add -A && git commit -qm more
expect_ok   "the undated section becomes the next"   python3 "$changelog" release 2.5.0 --undated
expect_eq   "  ...renamed"                           "$(grep -c '2\.4\.2' CHANGELOG.md)" "0"
expect_eq   "  ...its entries kept"                  "$(sed -n '3,8p' CHANGELOG.md | tr '\n' '|')" "## [v2.5.0]||### Added||- First candidate entry|- Second candidate entry|"
git add -A && git commit -qm candidate
expect_ok   "then the release dates it"              python3 "$changelog" release 2.5.0 --date 2026-10-11
expect_eq   "  ...once"                              "$(grep -c '^## \[v2.5.0\]' CHANGELOG.md) $(grep -c '^## \[v2.5.0\] - 2026-10-11$' CHANGELOG.md)" "1 1"
git add -A && git commit -qm released
fragment .changelog/fix.txt fixed 'The fix'
expect_fail "a dated section isn't merged"           python3 "$changelog" release 2.5.0
expect_ok   "  ...unless it is reopened"             python3 "$changelog" release 2.5.1 --reopen 2.5.0 --date 2026-10-12
expect_eq   "  ...renamed and redated"               "$(grep '^## ' CHANGELOG.md | head -2 | tr '\n' '|')" "## [v2.5.1] - 2026-10-12|## [v2.4.1] - 2026-10-08|"
expect_eq   "  ...old and new entries together"      "$(grep -c -e '- First candidate entry' -e '- Second candidate entry' -e '- The fix' -e '- A security entry' CHANGELOG.md)" "4"
expect_fail "--undated with --date"                  python3 "$changelog" release 2.6.0 --undated --date 2026-10-12
git checkout -q -- . && git clean -qfd
git add -A && git commit -qm clean --allow-empty
before=$(git rev-parse HEAD)
sed -i.bak 's/^## \[v2\.5\.0\] - 2026-10-11$/## [v2.5.0]/' CHANGELOG.md && rm CHANGELOG.md.bak
git commit -qam "a release nobody dated" && git tag v2.5.0
fragment .changelog/fix.txt fixed 'A later fix'
expect_ok   "an undated section with a release tag"  python3 "$changelog" release 2.5.1 --date 2026-10-13
expect_eq   "  ...is kept, not renamed"              "$(grep -c -e '^## \[v2.5.0\]$' -e '^## \[v2.5.1\] - 2026-10-13$' CHANGELOG.md)" "2"
git checkout -q -- . && git clean -qfd
git tag -d v2.5.0 >/dev/null
fragment .changelog/later.txt added 'Later entry'
expect_ok   "preview over a candidate's section"     python3 "$changelog" preview
expect_grep "  ...shows its entries"                 "Second candidate entry"
expect_grep "  ...and the new fragment"              "Later entry"
rm .changelog/later.txt
git switch -q -c pr-candidate-edit
awk '{print} /^## \[v2\.5\.0\]$/ {print ""; print "- Hand written"}' CHANGELOG.md > CHANGELOG.new && mv CHANGELOG.new CHANGELOG.md
git commit -qam edit
expect_fail "PR adding to a candidate's section"     python3 "$changelog" check --base main
expect_grep "  ...is told to add a fragment"         "gains '- Hand written' above the latest release"
git switch -q main && git branch -qD pr-candidate-edit
git reset -q --hard "$before"

printf '\nchangelog.py check\n'
git switch -q -c pr-good
fragment .changelog/good.txt changed 'Something changed'
git add -A && git commit -qm good
expect_ok   "PR with a fragment passes --require"   python3 "$changelog" check --base main --require
expect_grep "  ...lists it"                          "fragment: .changelog/good.txt"
git switch -q main && git switch -q -c pr-none
printf 'code\n' > code.txt && git add -A && git commit -qm none
expect_fail "PR without a fragment fails --require" python3 "$changelog" check --base main --require
expect_grep "  ...points at the label"               "no-changelog"
expect_ok   "  ...passes without --require"          python3 "$changelog" check --base main
git switch -q main && git switch -q -c pr-edit
sed -i.bak 's/^# Changelog$/# Changelog\n\n## [Unreleased]\n\n- Sneaky/' CHANGELOG.md && rm CHANGELOG.md.bak && git commit -qam edit
expect_fail "PR adding an entry to CHANGELOG.md fails" python3 "$changelog" check --base main
expect_grep "  ...says to add a fragment"            "gains '- Sneaky' above the latest release"
expect_grep "  ...and the heading"                   "gains '## [Unreleased]'"
git switch -q main && git switch -q -c pr-fix-released
sed -i.bak 's/^- Earlier work$/- Earlier work, typo fixed/; s/^# Changelog$/# Changelog\n\nNotable changes, by release./' CHANGELOG.md && rm CHANGELOG.md.bak
git commit -qam fix
expect_ok   "PR fixing a released entry passes"      python3 "$changelog" check --base main
git switch -q main
fragment .changelog/bad-kind.txt bugfix 'Wrong kind'
expect_fail "unknown kind fails"                     python3 "$changelog" check
expect_grep "  ...lists the kinds"                   "unknown kind 'bugfix'"
printf '```release-notes:fixed\nTypo in the fence\n```\n' > .changelog/bad-kind.txt
expect_fail "misspelled fence fails"                 python3 "$changelog" check
printf '```release-note:fixed\n\n```\n' > .changelog/bad-kind.txt
expect_fail "empty block fails"                      python3 "$changelog" check
expect_fail "release refuses bad fragments"          python3 "$changelog" release 2.4.2 --dry-run
rm .changelog/bad-kind.txt

printf '\nchangelog.py, a number main and a hotfix both used\n'
fixture hotfix_notes
printf '# Changelog\n\n## [v2.4.1]\n\n### Added\n\n- On main\n\n## [v2.4.1] - 2026-10-02\n\n### Fixed\n\n- The hotfix\n' > CHANGELOG.md
git add -A && git commit -qm merged-back && git tag v2.4.1
fragment .changelog/next.txt fixed 'Next'
expect_ok   "main's undated section is still pending"  python3 "$changelog" release 2.4.2 --date 2026-10-12
expect_eq   "  ...renamed, the hotfix's kept"          "$(grep '^## ' CHANGELOG.md | tr '\n' '|')" "## [v2.4.2] - 2026-10-12|## [v2.4.1] - 2026-10-02|"
expect_eq   "  ...with main's entry"                   "$(sed -n '/2\.4\.2/,/2\.4\.1/p' CHANGELOG.md | grep -c -e '- On main')" "1"

printf '\nchangelog.py, several changelogs\n'
fixture multi
rm CHANGELOG.md
printf '# Changelog\n\n## [0.8.6] - 2026-10-01\n\n### Fixed\n\n- Old fix\n' > CHANGELOG.md
mkdir -p .changelog packages/a/.changelog
printf 'x\n' > .changelog/README.md && printf 'x\n' > packages/a/.changelog/README.md
printf '# Changelog\n\n## [Unreleased]\n\n## [0.3.0] - 2026-01-01\n\n- First\n' > packages/a/CHANGELOG.md
fragment .changelog/root.txt added 'Root entry'
fragment packages/a/.changelog/ext.txt fixed '- Already a bullet'
git add -A && git commit -qm multi
expect_ok   "release covers every CHANGELOG.md"     python3 "$changelog" release 0.8.7 --date 2026-10-10
expect_eq   "  ...keeps the file's no-v headings"   "$(grep -m1 '^## \[' CHANGELOG.md)" "## [0.8.7] - 2026-10-10"
expect_eq   "  ...inserts above the last release"   "$(sed -n '3,8p' CHANGELOG.md | tr '\n' '|')" "## [0.8.7] - 2026-10-10||### Added||- Root entry||"
expect_eq   "  ...nested changelog, bullet kept"    "$(sed -n '3,8p' packages/a/CHANGELOG.md | tr '\n' '|')" "## [0.8.7] - 2026-10-10||### Fixed||- Already a bullet||"
expect_eq   "  ...empty Unreleased heading dropped" "$(grep -c 'Unreleased' packages/a/CHANGELOG.md)" "0"
git add -A && git commit -qm "release" && fragment .changelog/next.txt security 'A fix'
git add -A && git commit -qm next
expect_ok   "facts report fragments"                 python3 "$facts"
expect_grep "  ...per directory"                     ".changelog/: 1 fragment file(s); release-note blocks: security 1"
expect_grep "  ...and the tooling"                   "  .changelog"

printf '\n'
if [ "$failures" -gt 0 ]; then
    printf 'test-release: %d failure(s)\n' "$failures" >&2
    exit 1
fi
printf 'test-release: all passed\n'
