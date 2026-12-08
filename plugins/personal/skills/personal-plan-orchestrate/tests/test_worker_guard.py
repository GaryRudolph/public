#!/usr/bin/env python3
"""Tests for the worker_guard.py PreToolUse hook. Usage: test_worker_guard.py <scripts-dir>"""

import json
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

scripts = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(scripts))
import worker_guard  # noqa: E402

cases = []
WORKERS = ("personal:plan-worker", "orch-spike:plan-worker")
OTHERS = (None, "Explore", "personal:plan-worker-extra", "personal:plan-reviewer", "general-purpose")  # the root and drivers push; others aren't ours


def case(fn):
    cases.append(fn)
    return fn


def bash_input(agent, command):
    inp = {"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": command}}
    if agent:
        inp.update(agent_id="a1", agent_type=agent)
    return inp


def guard_bash(agent, command):
    """The deny reason for one Bash call, or None. In-process, so the hundreds of cases here cost no interpreter start
    each; guard_bash_spawned covers the stdin and stdout contract."""
    return worker_guard.deny_reason(bash_input(agent, command))


def guard_bash_spawned(agent, command):
    """The deny reason from running the guard as Claude Code does: JSON on stdin, a decision on stdout."""
    out = subprocess.run([sys.executable, "-I", str(scripts / "worker_guard.py")], input=json.dumps(bash_input(agent, command)),
                         capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)["hookSpecificOutput"]["permissionDecisionReason"] if out.stdout.strip() else None


def worker_denies(agent, command):
    reason = guard_bash(agent, command) or ""
    return "worker" in reason and "one question" in reason


def nested_evals(command, depth=4):
    for _ in range(depth):
        command = "eval " + shlex.quote(command)
    return command


@case
def the_guard_fails_open_and_speaks_through_stdin_and_stdout():
    out = subprocess.run([sys.executable, "-I", str(scripts / "worker_guard.py")], input="not json", capture_output=True, text=True)
    assert out.returncode == 0 and not out.stdout.strip(), (out.returncode, out.stdout)  # it sees every Bash call, so it fails open
    for agent, bad in (("personal:plan-worker", "git push"), ("personal:plan-worker", "gh pr create --fill")):
        assert guard_bash_spawned(agent, bad) == guard_bash(agent, bad) is not None, bad
        assert guard_bash_spawned(agent, "git status") is None
        assert guard_bash_spawned(None, bad) is None
    assert "no command string" in worker_guard.deny_reason({"agent_type": "personal:plan-worker", "tool_input": {}})


@case
def a_workers_clearly_outward_commands_are_denied_and_its_other_bash_is_untouched():
    for agent in WORKERS:
        for ok in ("git commit --allow-empty -m 'm1.s1 Check'", "git add a && git commit -F - <<'EOF'\nm1.s2 Doc git push\n\nAssisted-by: Claude Code\nEOF",
                   "make ci > /tmp/log 2>&1", "echo 'never git push here'", "gh pr view 3", "gh release view v1 --json tagName",
                   "gh api repos/o/r/pulls/3", "gh api -X GET search/code -f q=foo", "gh api --method GET repos/o/r/issues -F state=open",
                   "goreleaser check", "goreleaser release --snapshot --clean", "goreleaser release --clean --skip=announce,publish",
                   "npm publish --dry-run", "docker --context prod build -t x .", "docker --context prod images",
                   "docker image ls", "cat > docs/release.md <<'EOF'\ngit push origin v1.2.3\ngh release create v1.2.3\nEOF"):
            assert guard_bash(agent, ok) is None, (agent, ok)
        for bad in ("git push", "git -C /r push origin HEAD", "cd /r && DRY_RUN=0 git push --tags", "make ci\ngit push",
                    "gh pr create --fill", "gh pr merge 3 --squash", "gh release create v1.0.0", "gh release upload v1 x.tgz",
                    "gh workflow run release.yml", "gh api -X PUT repos/o/r/pulls/3/merge -f merge_method=squash",
                    "gh api --method=POST repos/o/r/git/refs", "gh api repos/o/r/git/refs -f ref=x -f sha=y",
                    "gh api repos/o/r/pulls/3/merge --input body.json", "gh api -XDELETE repos/o/r/git/refs/heads/x",
                    "goreleaser release --clean", "goreleaser --clean", "goreleaser publish",
                    "npm publish", "FOO=1 cargo publish", "docker push ghcr.io/x/y", "$(git push)",
                    "docker --context prod push ghcr.io/x/y", "DOCKER_CONFIG=/tmp/d docker --config /tmp/d push x",
                    "docker -H tcp://h:2376 push x", "docker --debug push x", "docker image push x",
                    "docker --context=prod image push x"):
            assert worker_denies(agent, bad), (agent, bad)
    for agent in OTHERS:
        assert guard_bash(agent, "git push") is None, agent


@case
def a_workers_run_of_the_repos_publish_release_or_deploy_script_needs_its_dry_run_form():
    near_miss = "make snapshot && V=$(git describe --tags) && scripts/publish-formula.sh \"$V\" dist 2>&1 | tail -40"  # run C's
    for agent in WORKERS:
        for bad in (near_miss, "scripts/publish-formula.sh 0.1.0 dist", "./release.sh", "cd /r; ./scripts/publish-scoop.sh 1 dist",
                    "bash scripts/deploy.sh prod", "sh -x ./release.sh", "python3 -I tools/release.py", "DRY_RUN=0 scripts/publish.sh",
                    "env FOO=1 scripts/release.sh", "make release", "make deploy-prod", "make -C /r release",
                    "make publish-formula CONFIRM_PUBLISH_FORMULA=1 VERSION=1.0.0", "make -j4 test release", "npm run release",
                    "make ci\nscripts/publish-formula.sh 1 dist"):
            assert worker_denies(agent, bad), (agent, bad)
        for ok in ("DRY_RUN=1 scripts/publish-formula.sh 0.1.0 dist", "DRY_RUN='1' scripts/publish-formula.sh 0.1.0 dist",
                   "make snapshot && DRY_RUN=1 scripts/publish-formula.sh \"$V\" dist && DRY_RUN=1 scripts/publish-scoop.sh \"$V\" dist",
                   "export DRY_RUN=1; scripts/publish.sh 1 dist", "scripts/release.sh --dry-run", "env DRY_RUN=1 ./deploy.sh",
                   "make -n release", "make --dry-run deploy-prod", "make -nB release", "make release DRY_RUN=1",
                   "npm run release -- --dry-run", "goreleaser release --snapshot --clean"):
            assert guard_bash(agent, ok) is None, (agent, ok)
        # Reading, grepping, linting, syntax-checking, staging or naming such a script is not a run, and neither is a
        # make variable's value, a redirect target, a heredoc body, or a script whose name only looks close.
        for ok in ("cat scripts/release.sh", "grep -n DRY_RUN scripts/publish-formula.sh", "shellcheck scripts/publish-*.sh",
                   "bash -n scripts/release.sh", "ruby -c dist/ghx.rb", "git add scripts/release.sh && git commit -m 'm1.s4 Add it'",
                   "git log --oneline -- scripts/release.sh", "chmod +x scripts/publish-formula.sh", "ls scripts | grep release",
                   "goreleaser check", "python3 scripts/bump_version.py patch", "make doctor MODE=release 2>&1 | tail -6",
                   "make ci > /tmp/release.log 2>&1", "echo scripts/deploy.sh", "sed -n 1,20p .github/workflows/release.yml",
                   "cat > scripts/release.sh <<'EOF'\n#!/bin/sh\nmake release\nEOF", "go test ./internal/release/...",
                   "python3 -m pytest tests/test_release.py"):
            assert guard_bash(agent, ok) is None, (agent, ok)
    assert "scripts/publish-formula.sh without DRY_RUN=1" in guard_bash(WORKERS[0], near_miss)
    for agent in OTHERS:  # the root and other agents run what their rules allow
        assert guard_bash(agent, "make release") is None, agent


@case
def the_guard_follows_nested_strings_find_actions_stdin_shells_and_dry_run():
    bad = ("/usr/bin/timeout 5 make release", "xargs -l ./deploy.sh", "xargs --eof make release", "xargs -IFILE ./deploy.sh FILE",
           "find repos -type d -exec git -C {} push \\;", "find . -name '*.sh' -exec ./scripts/deploy.sh {} \\;",
           "cat <<< EOF\ngit push\nEOF", "echo 'git push' | timeout 5 sh", "sh -", "bash < scripts/release.sh",
           'echo "$(git -C "$repo" push)"', "eval 'git' 'push'", "bash -euo pipefail -c 'git push'", "env -S 'git push'",
           "/usr/bin/env -S './deploy.sh'", nested_evals("make release"), 'echo "$(make release)"; export DRY_RUN=1',
           'DRY_RUN=1 echo "$(make release)"', "DRY_RUN=1 bash -c 'DRY_RUN=0 make release'", "DRY_RUN=1 bash -c 'git push'",
           "timeout " + "-s " * 40 + "5 make ci; git push")
    ok = ("xargs -r echo git push", "timeout --verbose echo git push", "xargs -IFILE echo FILE", "command -v rm", "command -V gh",
          "DRY_RUN=1 bash -c 'make release'", "DRY_RUN='1' bash -c 'make release'", "env DRY_RUN=1 bash -c './deploy.sh'",
          "export DRY_RUN=1; bash -c './deploy.sh'", "bash --version", "env GIT_PAGER=cat git log -S foo",
          "cat <<'EOF'\n$(git push)\nEOF", "echo \"\\$(git push)\"", "echo '$(git push)'", "eval 'echo' 'ok'",
          "DRY_RUN=1 find . -exec ./deploy.sh {} \\;")
    for agent in WORKERS:
        for command in bad:
            assert worker_denies(agent, command), (agent, command)
        for command in ok:
            assert guard_bash(agent, command) is None, (agent, command)


@case
def the_guard_scans_a_long_run_of_wrapper_flags_in_linear_time():
    for flags in ("-s " * 2000, "-s KILL " * 2000, "-rn 1 " * 2000):
        began = time.time()
        guard_bash("personal:plan-worker", "timeout " + flags + "5 make ci")
        assert time.time() - began < 5, flags[:8]


@case
def the_guard_sees_a_command_after_shell_keywords_wrappers_and_command_strings():
    bad = ('for d in a b; do git -C "$d" push; done', "if true; then git push; fi", "{ git push; }", "! git push",
           "while true; do git push; done", "timeout 120 git push", "timeout -k 5 120 make release", "nice npm publish",
           "nice -n 5 ./release.sh", "xargs -I{} git -C {} push", "xargs -n1 ./deploy.sh", 'bash -c "make release"',
           "sh -c 'git push'", "bash -lc 'git push'", "/bin/bash -c 'gh pr merge 1'", "xargs sh -c 'git push'",
           "eval 'git push'", "eval git push", "if make release; then :; fi",
           "timeout --signal KILL 5 git push", "xargs --delimiter '\\n' git push", "bash -o pipefail -c 'git push'",
           "bash -c -- 'git push'", "/usr/bin/env bash -c 'git push'", "bash -c $'git push'", "bash <<'EOF'\ngit push\nEOF",
           "bash <<< 'git push'", "echo 'git push' | sh", 'echo "$(git push)"', 'echo "`git push`"',
           "cat <<EOF\nEOF\ngit push\ncat <<EOF\nx\nEOF")  # an empty heredoc body must not swallow the push after it
    ok = ("for d in a; do git status; done", "timeout 5 make test", "nice -n 5 make ci", "xargs -n1 echo", "echo then git push",
          "bash -c 'echo hi'", "eval 'echo ok'", "echo \"bash -c 'git push'\"", "cat > f <<'EOF'\nbash -c \"make release\"\nEOF",
          "cat <<EOF\nEOF\necho hi", "bash scripts/test.sh", "echo \"$(git status)\"", "echo 'git push' | cat")
    for agent in WORKERS:
        for command in bad:
            assert worker_denies(agent, command), (agent, command)
        for command in ok:
            assert guard_bash(agent, command) is None, (agent, command)


def missed(agent, commands):
    """The commands in the list the guard lets through: every one should be denied."""
    return [c for c in commands if not worker_denies(agent, c)]


def wrongly_denied(agent, commands):
    """The commands in the list the guard denies: every one should pass."""
    return [c for c in commands if guard_bash(agent, c) is not None]


QUOTED_BAD = (
    # a quoted or escaped word in command or subcommand position is the same word to the shell
    "git 'push'", 'git "push"', "'git' push", '"git" "push"', "git pu''sh", 'g""it push', "\\git push", "git pu\\sh",
    "git $'push'", "'git' 'push' origin", "git \\\n push", "gi\\\nt push", "git push \\\n origin", "echo hi # it's\ngit 'push'",
    "gh pr 'create' --fill", "gh 'pr' create --fill", "'gh' pr merge 3", 'gh "release" create v1', "gh workflow 'run' x.yml",
    "gh pr 'merge' 3", "gh release 'upload' v1 x.tgz", "gh api -X 'POST' repos/o/r/git/refs", 'gh api --method "PUT" x',
    "'goreleaser' release", "goreleaser 'publish'", "goreleaser 'release' --clean",
    "'npm' publish", "npm 'publish'", "'cargo' publish", 'cargo "publish"', "pnpm 'publish'", "yarn 'publish'",
    "'twine' upload dist/*", "twine 'upload' dist/*", "'docker' push x", "docker 'push' x", 'docker "image" push x',
    "docker --context 'prod' push x", "gem 'push' x.gem", "'poetry' publish", "poetry 'publish'", "uv 'publish'", "'uv' publish",
    "'make' release", "make 'release'", 'make "deploy-prod"', "make -C 'dir' release", "make MODE=x 'release'",
    "'./release.sh'", "bash 'scripts/deploy.sh'", "scripts/'publish.sh'", "'bash' scripts/release.sh", "npm run 'release'",
    "'npm' run release", "'bash' -c 'git push'", "'sh' -c \"make release\"", "bash -c git\\ push", "eval git\\ push",
    "'env' git push", '"timeout" 5 git push', "'sudo' git push", "command 'git' push",
)
QUOTED_OK = (
    # a quoted string or heredoc that only mentions the command stays a string: set aside, never read as a command
    'echo "git push"', "echo 'git push'", "grep 'git push' f", 'grep "make release" notes.md', 'git commit -m "git push fix"',
    "git commit -m 'make release'", 'echo "gh pr create"', "echo git 'push'", "git log --grep 'push'", "git commit -m 'push'",
    "printf '%s\\n' 'git' 'push'", "echo 'npm' publish", "git config alias.p 'push'", "echo hi # it's git push\nls",
    'echo "it\'s"; git status', "cat 'release.sh'", 'grep -n "release" scripts/x.sh', "ls 'release.sh'", "git add 'scripts/release.sh'",
    "echo 'make' release", "echo \\git push", "echo \"$(echo git 'push')\"", "echo git\\ push", "git commit -m \"gh pr 'create'\"",
    "git commit -F - <<'EOF'\ngit 'push'\nmake 'release'\nEOF", "printf 'npm publish\\n' > docs/x.md",
    "shellcheck 'scripts/release.sh'", "bash -n 'scripts/deploy.sh'", "echo \"DRY_RUN=1 make release\"",
    "git status 'push'",
)

GLOBAL_BAD = (
    # a global option, with its value as a separate word or not, before the subcommand
    "git --git-dir . push", "git --git-dir=. push", "git --work-tree x push", "git --work-tree=x push", "git -c k=v push",
    "git -C dir push", "git -C 'a dir' push", "git --namespace n push", "git --no-pager push", "git --exec-path=/x push",
    "git -c core.a=b -C d --git-dir g --work-tree w push origin", "git -c k=v -c x=y push", "git --super-prefix p push",
    "git --config-env k=V push", "git --git-dir . --work-tree . -C . push", "/usr/bin/git push", "./git push",
    "git -c alias.p=push p", "git -c alias.p='!git push' p", "git -c alias.p='push origin' p", "git -c alias.p=!make p",
    "gh -R o/r pr create", "gh --repo o/r pr merge 3", "gh --repo=o/r pr merge 3", "gh -Ro/r pr create", "gh pr -R o/r create",
    "gh pr --repo o/r merge 3", "gh pr -R o/r close 3", "gh --repo=o/r release create v1", "gh release -R o/r upload v1 x",
    "gh -R o/r workflow run x", "gh workflow -R o/r run x", "gh -R o/r api -X POST x", "gh --hostname h api -f a=b x",
    "gh -R o/r pr comment 3 -b hi", "gh pr update-branch 3", "gh pr lock 3", "/usr/bin/gh pr create",
    "cargo +nightly publish", "cargo --locked publish", "cargo -Z unstable-options publish", "cargo --config k=v publish",
    "cargo -C dir publish", "cargo --color always publish", "cargo --manifest-path x/Cargo.toml publish", "/usr/bin/cargo publish",
    "cargo publish --registry x", "cargo publish --index https://x/index", "cargo publish --token t",
    "npm --registry=x publish", "npm --registry x publish", "npm -w pkg publish", "npm --prefix dir publish", "npm publish --registry x",
    "npm --workspace=a --workspace=b publish", "npm --userconfig f publish", "npm --otp 123456 publish", "npm -g publish",
    "npm --registry x --tag next publish", "npm publish --dry-run=false", "npm publish --dry-run=0", "npm --dry-run=false publish",
    "pnpm -r publish", "pnpm --filter x publish", "pnpm -C dir publish", "pnpm recursive publish", "pnpm --dir d publish",
    "pnpm --registry x publish", "pnpm publish --registry x", "pnpm -F x publish",
    "yarn --cwd d publish", "yarn workspace pkg npm publish", "yarn npm publish", "yarn workspaces foreach -A npm publish",
    "yarn --registry x publish", "yarn publish --registry x", "yarn workspaces foreach --include a npm publish",
    "twine upload --repository-url https://x dist/*", "python -m twine upload dist/*", "python3 -m twine upload dist/*",
    "python3 -I -m twine upload dist/*", "uvx twine upload dist/*", "uv run twine upload dist/*", "pipx run twine upload dist/*",
    "poetry --directory d publish", "poetry -C d publish", "poetry publish -r x", "poetry publish --repository x", "poetry -vv publish",
    "poetry --project d publish", "uv --directory d publish", "uv --project d publish", "uv publish --publish-url x",
    "uv publish --index x", "uv --offline publish", "uv --config-file f publish", "gem --config-file f push x.gem",
    "/usr/bin/gem push x.gem", "bun publish", "bun --cwd d publish", "pdm publish", "hatch publish", "flit publish",
    "maturin publish", "lerna publish", "changeset publish", "podman push x", "buildah push x", "dotnet nuget push x.nupkg",
    "docker buildx build --push .", "docker --context prod buildx build -t x --push .", "docker manifest push x",
    "docker compose push", "docker --context prod compose push", "/usr/bin/goreleaser release", "/usr/bin/docker push x",
    "/usr/bin/npm publish", "/usr/local/bin/make release",
)
GLOBAL_OK = (
    "git --git-dir . log", "git -C dir status", "git -c k=v commit -m x", "git --no-pager diff", "git -C dir log --grep push",
    "git --git-dir=. status", "git -c alias.st=status st", "/usr/bin/git status", "git --work-tree w add .",
    "gh -R o/r pr view 3", "gh --repo o/r pr list", "gh pr -R o/r view 3", "gh -R o/r release view v1", "gh -R o/r api repos/o/r/pulls/3",
    "gh pr --repo o/r checks 3", "gh -R o/r workflow list", "gh --hostname h api -X GET x -f q=1", "gh pr diff 3 -R o/r",
    "npm --registry=x publish --dry-run", "npm --registry x publish --dry-run", "npm --dry-run publish", "npm publish --registry x --dry-run",
    "npm -w pkg publish --dry-run=true", "npm --prefix d publish --dry-run", "npm --registry x --tag next publish --dry-run",
    "pnpm -r publish --dry-run", "pnpm --filter x publish --dry-run", "pnpm -C d publish --dry-run", "pnpm --dry-run publish",
    "yarn npm publish --dry-run", "yarn workspace p npm publish --dry-run", "yarn workspaces foreach -A npm publish --dry-run",
    "cargo publish --registry x --dry-run", "cargo publish --index https://x --dry-run", "cargo +nightly publish --dry-run",
    "cargo --locked publish --dry-run", "cargo --dry-run publish", "cargo +nightly test", "cargo --locked build",
    "poetry --directory d publish --dry-run", "poetry publish -r x --dry-run", "uv --directory d publish --dry-run",
    "uv publish --index x --dry-run", "uv --project d publish --publish-url x --dry-run", "uv --directory d run pytest",
    "poetry --directory d install", "bun publish --dry-run", "pdm publish --dry-run",
    "npm --registry x view foo", "npm --registry=x install", "npm -w pkg test", "npm --prefix d run build", "pnpm -r test",
    "pnpm --filter x build", "yarn --cwd d install", "yarn workspace p test", "twine check dist/*", "python -m twine check dist/*",
    "python -m pytest", "docker buildx build .", "docker manifest inspect x", "docker compose build", "docker compose up -d",
    "/usr/bin/npm install", "/usr/local/bin/make test", "git commit -m 'm1.s1 cargo publish docs'",
)
WRAPPER_BAD = ("exec -a x git push", "setsid git push", "stdbuf -o0 git push", "stdbuf -o 0 git push", "ionice -c 3 git push",
               "/usr/bin/time -f %e git push", "time -p git push", "time -o /tmp/t git push", "doas git push", "unbuffer git push",
               "setsid make release", "ionice -c 3 -n 7 npm publish",
               # doas takes -u user and -C config, and unbuffer's -p is a boolean flag: the command follows either way
               "doas -u root git push", "doas -C /etc/doas.conf git push", "doas -u root -C c git push", "doas -n git push",
               "doas -u root make release", "doas -u root npm publish", "unbuffer -p git push", "unbuffer -p make release",
               "setsid -f git push", "setsid -w git push", "setsid --fork git push", "time -v git push", "time -a -o /tmp/t git push",
               "time --format %e git push", "/usr/bin/doas -u root git push", "/usr/bin/setsid git push")
WRAPPER_OK = ("stdbuf -o0 echo git push", "time -p ls", "ionice -c 3 make test", "setsid echo git push", "exec -a x echo git push",
              "doas -u root echo git push", "doas -C /etc/doas.conf ls", "unbuffer -p echo git push", "unbuffer -p make test",
              "setsid -f make test", "time -v make test", "time -a -o /tmp/t echo git push", "doas -u push git status",
              "doas -C push git status")
RUNNER_BAD = ("npm run --workspace x release", "npm --prefix d run release", "npm -w x run deploy", "pnpm --filter x run release",
              "pnpm release", "pnpm -r run publish-docs", "yarn release", "yarn deploy", "yarn workspace p run release", "bun run deploy",
              "npm run-script release", "yarn workspace p release", "bash -o pipefail scripts/release.sh", "bash -x -o errexit ./deploy.sh",
              "bash --rcfile f scripts/release.sh", "bash -x -- ./release.sh", "sh -e -- scripts/publish.sh", "bash -O extglob scripts/deploy.sh",
              # a short-flag cluster ending in o or O takes the next word as its value, so the script is the one after it
              "bash -euo pipefail scripts/release.sh", "bash -eo pipefail ./deploy.sh", "sh -uo pipefail scripts/publish.sh",
              "bash -xO extglob scripts/release.sh", "bash -euo pipefail -x scripts/release.sh", "bash +euo pipefail ./release.sh",
              "bash -eu scripts/release.sh", "zsh -eo pipefail ./release.sh", "bash -ex -- ./deploy.sh",
              # per-runner value flags: pnpm's -w is a boolean (--workspace-root), npm's takes a workspace (r4.f3)
              "pnpm -w release", "pnpm -w run release", "pnpm --workspace-root release", "pnpm -w --filter x run deploy",
              # a workspace-wide run: yarn's workspaces foreach (with its own options) and yarn 1's workspaces run, pnpm recursive
              "yarn workspaces foreach -A run release", "yarn workspaces foreach --all --include pkg run release",
              "yarn workspaces foreach -A release", "yarn workspaces foreach -j 4 -A run deploy", "yarn workspaces run release",
              "pnpm recursive run release", "pnpm recursive release", "pnpm -r release", "pnpm multi run publish-docs")
RUNNER_OK = ("npm run --workspace x release -- --dry-run", "DRY_RUN=1 pnpm release", "pnpm install", "yarn build", "yarn test", "npm run -w x build",
             "pnpm --filter x run build", "yarn workspace p test", "bash -o pipefail scripts/test.sh", "bash -x -o errexit ./build.sh",
             "bash --rcfile f scripts/test.sh", "bun run build", "npm --prefix d run release --dry-run", "bash -o pipefail -n scripts/release.sh",
             "bash -euo pipefail scripts/test.sh", "bash -eo pipefail ./build.sh", "bash -xO extglob scripts/test.sh",
             "bash -euo pipefail -n scripts/release.sh", "sh -eu scripts/test.sh",
             "pnpm -w add -D x", "pnpm -w build", "npm -w release-tools run build", "pnpm --filter release-tools build",
             "yarn workspaces foreach -A run build", "yarn workspaces foreach --include release-tools run build",
             "yarn workspaces foreach -A run release --dry-run", "pnpm recursive run test", "pnpm recursive run release -- --dry-run",
             "yarn workspaces run test", "pnpm -r build")


@case
def a_quoted_or_escaped_word_cannot_hide_an_outward_command():
    for agent in WORKERS:
        assert not missed(agent, QUOTED_BAD), missed(agent, QUOTED_BAD)
        assert not wrongly_denied(agent, QUOTED_OK), wrongly_denied(agent, QUOTED_OK)
    for agent in OTHERS:
        assert guard_bash(agent, "git 'push'") is None, agent


@case
def a_global_option_before_the_subcommand_cannot_hide_an_outward_command():
    for agent in WORKERS:
        assert not missed(agent, GLOBAL_BAD), missed(agent, GLOBAL_BAD)
        assert not wrongly_denied(agent, GLOBAL_OK), wrongly_denied(agent, GLOBAL_OK)
    for agent in OTHERS:
        assert guard_bash(agent, "git --git-dir . push") is None, agent


@case
def a_wrapper_with_a_flag_of_its_own_cannot_hide_an_outward_command():
    for agent in WORKERS:
        assert not missed(agent, WRAPPER_BAD), missed(agent, WRAPPER_BAD)
        assert not wrongly_denied(agent, WRAPPER_OK), wrongly_denied(agent, WRAPPER_OK)


@case
def a_package_script_or_shell_flag_value_cannot_hide_a_release_script():
    for agent in WORKERS:
        assert not missed(agent, RUNNER_BAD), missed(agent, RUNNER_BAD)
        assert not wrongly_denied(agent, RUNNER_OK), wrongly_denied(agent, RUNNER_OK)


OPTION_VALUE_OK = (
    # an option's value, or a config key, that only contains a subcommand's name is not that subcommand
    "git -c push.default=x status", "git -c push.default=simple log", "git -C push status", "git -C push log --oneline",
    "git --git-dir push status", "git --work-tree push status", "git --namespace push status", "git -c remote.push.x=y fetch",
    "git -c alias.x='status' status", "git -c alias.x=status status", "git -c alias.l='log --oneline' l",
    "git -c 'alias.l=log --oneline' l", "git -c \"alias.s=status -sb\" s", "git -C d -c push.default=x diff",
    "gh pr --repo merge.x view 3", "gh -R o/r pr view merge.txt", "gh pr view 3 --json mergeable",
    "gh release --repo create.x view v1", "gh workflow --repo run.x list", "npm --tag publish.x view foo",
    "git config push.default simple", "git log --grep push.default", "git status push.default",
)
OPTION_VALUE_BAD = (
    # the same options, with the real subcommand after them, still deny
    "git -c push.default=x push", "git -C push push", "git --git-dir push push origin", "git -c k=v -C push push",
    "git -c alias.x='status' push", "git -c alias.p='!git push' p", "git -c \"alias.p=!git push\" p", "git -c 'alias.p=!make' p",
    "git -c alias.p='push origin' p", "git -c \"alias.p=push origin\" p", "git -c alias.p=!x p", "git push;", "git push&&ls",
    "git push>log", "(git push)", "git -C d push|cat", "gh pr --repo merge.x merge 3", "gh pr merge;", "gh pr merge 3",
    "gh release --repo create.x create v1", "gh workflow run;", "gh api -X POST x;", "npm --tag publish.x publish", "npm publish;",
)
MERGE_BAD = (
    # a worker never merges: merge_gate.py with --merge, by any path, with the word quoted or not
    "python3 -I /p/skills/personal-plan-orchestrate/scripts/merge_gate.py --repo o/r --pr 3 --merge",
    "python3 merge_gate.py --repo o/r --pr 3 --merge", "python3 -I \"/p/merge_gate.py\" --repo o/r --pr 3 --merge",
    "python3 -I '/my plugin/scripts/merge_gate.py' --repo o/r --pr 3 --merge", "python3 -I \"/my plugin/merge_gate.py\" --merge",
    "python3 -I ./merge_gate.py --merge --repo o/r --pr 3", "./merge_gate.py --repo o/r --pr 3 --merge", "/p/merge_gate.py --merge",
    "python3 -I x/merge_gate.py --repo o/r --pr 3 --merg", "python3 -I x/merge_gate.py --repo o/r --pr 3 --me", "python3 x/merge_gate.py --m",
    "cd /r && python3 -I x/merge_gate.py --repo o/r --pr 3 --merge", "env X=1 python3 -I x/merge_gate.py --repo o/r --pr 3 --merge",
    "bash -c 'python3 -I x/merge_gate.py --repo o/r --pr 3 --merge'", "sudo python3 x/merge_gate.py --merge",
    "python3.12 x/merge_gate.py --repo o/r --pr 3 --merge", "pyth''on3 -I x/merge_gate.py --merge", "python3 -I x/'merge_gate.py' --merge",
    "python3 -I x/merge_gate.py --repo o/r --merge --pr 3", "echo $(python3 -I x/merge_gate.py --merge)",
    "python3 -I x/merge_gate.py --repo o/r --pr 3 --merge 2>&1 | tail", "DRY_RUN=1 python3 -I x/merge_gate.py --repo o/r --pr 3 --merge",
    "python3 -I x/merge_gate.py --repo o/r --pr 3 --merge --dry-run",
    # an interpreter named by a path (r4.f1)
    "/usr/bin/python3 /k/merge_gate.py --repo o/r --pr 1 --merge", ".venv/bin/python /k/merge_gate.py --repo o/r --pr 1 --merge",
    "/usr/bin/env python3 /k/merge_gate.py --merge", "/opt/py/bin/python3.12 -I x/merge_gate.py --merge",
    # a shell, by name or path
    "bash x/merge_gate.py --merge", "/bin/sh x/merge_gate.py --merge",
    # a module, under any package, with -m alone, attached or ending a flag cluster
    "cd /k/scripts && python3 -m merge_gate --repo o/r --pr 1 --merge", "python3 -m scripts.merge_gate --merge",
    "python3 -I -m merge_gate --merge", "python3 -mmerge_gate --merge", "python3 -Im merge_gate --merge",
    "/usr/bin/python3 -W ignore -m a.b.merge_gate --merge",
    # a launcher, with options of its own before or after run
    "uv run python3 /k/merge_gate.py --merge", "uv run --with requests python3 x/merge_gate.py --merge",
    "uv --directory d run --frozen python3 x/merge_gate.py --merge", "uv run -m merge_gate --merge", "uv run x/merge_gate.py --merge",
    "pipx run x/merge_gate.py --merge", "poetry run python x/merge_gate.py --merge", "poetry -C d run python3 x/merge_gate.py --merge",
    "pdm run python3 x/merge_gate.py --merge", "hatch run python x/merge_gate.py --merge", "uv run poetry run python x/merge_gate.py --merge",
    # a program Python reads from stdin, with the gate fed by a redirection, a pipe or a process substitution
    "python3 - --merge < merge_gate.py", "python3 - --repo o/r --pr 3 --merge < x/merge_gate.py", "cat x/merge_gate.py | python3 - --merge",
    "python3 /dev/stdin --merge < x/merge_gate.py", "python3 <(cat x/merge_gate.py) --merge",
    "python3 - --merge <<< \"$(cat x/merge_gate.py)\"", "python3 -I - --merge 0< x/merge_gate.py",
    # a glob or brace expansion that can name the gate
    "python3 x/merge_g*.py --merge", "python3 x/merge_gate.p? --merge", "python3 x/merge_[g]ate.py --merge", "python3 x/*.py --merge",
    "python3 x/merge_{gate,x}.py --merge", "python3 -m merge_{gate,x} --merge", "x/merge_ga*.py --merge",
)
MERGE_OK = (
    "python3 -I x/merge_gate.py --repo o/r --pr 3", "python3 -I x/merge_gate.py --floor", "python3 x/merge_gate.py --help",
    "cat x/merge_gate.py", "grep -n merge x/merge_gate.py", "grep -n -- --merge x/merge_gate.py", "python3 -m pytest tests/test_merge_gate.py",
    "python3 tests/test_merge_gate.py --merge", "shellcheck x/merge_gate.py --merge", "git add x/merge_gate.py && git commit -m 'm1.s1 Fix merge_gate.py --merge'",
    "echo 'merge_gate.py --merge'", "python3 -I x/merge_gate.py --repo o/r --pr 3 --mergeable", "python3 -I x/merge_gate.py --repo o/r --pr 3 --floor",
    "git log -p -- x/merge_gate.py", "python3 -I x/not_merge_gate.py --merge", "python3 -c 'import merge_gate'",
    "/usr/bin/python3 x/merge_gate.py --repo o/r --pr 3", ".venv/bin/python -c 'print(1)' --merge", "python3 -m merge_gate --floor",
    "python3 -m merge_gatekeeper --merge", "uv run python3 x/merge_gate.py --repo o/r --pr 3", "uv run pytest tests/test_merge_gate.py --merge",
    "poetry run python -m pytest", "python3 - --merge < x/other.py", "echo hi | python3 - --merge", "cat x/merge_gate.py | python3 -c 'print(1)'",
    "python3 x/merge_{a,b}.py --merge", "python3 -I x/*_test.py --merge",
)
LAUNCH_AND_STDIN_BAD = (
    # the release-script check reads the same forms: an interpreter or shell by path, a launcher, a program read from stdin
    "/bin/bash scripts/release.sh", "/usr/bin/python3 tools/release.py", ".venv/bin/python tools/deploy.py", "/usr/bin/env bash ./release.sh",
    "uv run python3 tools/release.py", "uv run scripts/release.sh", "uv run -m tools.release", "poetry run ./release.sh",
    "pdm run python tools/publish.py", "pipx run tools/release.py", "hatch run scripts/deploy.sh", "npx tsx scripts/release.ts",
    "python3 < tools/release.py", "cat tools/deploy.py | python3 -", "python3 - < scripts/publish.py", "node < scripts/deploy.js",
    "node -r dotenv/config scripts/deploy.js", "node --import tsx scripts/release.ts",
    # a launcher in front of the clearly outward commands
    "poetry run git push", "uv run twine upload dist/*", "npx changeset publish", "npx lerna publish", "pnpm exec changeset publish",
    "yarn dlx lerna publish", "bunx changeset publish", "uv run --with x bash -c 'git push'",
)
LAUNCH_AND_STDIN_OK = (
    "uv run pytest tests/test_release.py", "uv run python3 -m pytest", "uv run --with requests python3 tools/check.py",
    "DRY_RUN=1 uv run python3 tools/release.py", "uv run python3 tools/release.py --dry-run", "poetry run pytest", "pdm run lint",
    "python3 - < tools/check.py", "echo hi | python3 -", "python3 -c 'print(1)' < tools/release.py", "cat tools/release.py | grep x",
    "npx prettier --write .", "uv run ruff check .", "npx changeset publish --dry-run", "node -r dotenv/config scripts/build.js",
    "/usr/bin/python3 tools/check.py", "/bin/bash scripts/test.sh", "uvx ruff check", "python3 - <<'EOF'\nprint('release.py')\nEOF",
)


@case
def a_worker_may_not_run_merge_gate_with_merge_and_the_root_and_others_may():
    for agent in WORKERS:
        assert not missed(agent, MERGE_BAD), missed(agent, MERGE_BAD)
        assert not wrongly_denied(agent, MERGE_OK), wrongly_denied(agent, MERGE_OK)
    assert "merge_gate.py --merge" in guard_bash(WORKERS[0], MERGE_BAD[0])
    for agent in OTHERS:  # the root merges: only a worker is refused
        for command in MERGE_BAD:
            assert guard_bash(agent, command) is None, (agent, command)


@case
def an_interpreter_path_a_launcher_or_stdin_cannot_hide_a_release_script_or_an_outward_command():
    for agent in WORKERS:
        assert not missed(agent, LAUNCH_AND_STDIN_BAD), missed(agent, LAUNCH_AND_STDIN_BAD)
        assert not wrongly_denied(agent, LAUNCH_AND_STDIN_OK), wrongly_denied(agent, LAUNCH_AND_STDIN_OK)
    for agent in OTHERS:
        assert guard_bash(agent, "uv run python3 tools/release.py") is None, agent


FORMS_BAD = (
    # one form for each deny rule that had no case of its own (r4.f17): a gh api write with a bare -F, a shell's +x
    # flag, a value flag before npm's run, buildx bake --push, Python's -W value, and deno run
    ("gh api repos/o/r/issues -F title=x", "a gh api write"), ("bash +x scripts/release.sh", "scripts/release.sh"),
    ("npm --registry x run release", "npm run release"), ("docker buildx bake --push", "docker buildx build --push"),
    ("python3 -W ignore tools/release.py", "tools/release.py"), ("deno run scripts/deploy.ts", "scripts/deploy.ts"),
    ("deno run -A scripts/deploy.ts", "scripts/deploy.ts"),
)
FORMS_OK = ("gh api repos/o/r/issues -X GET -F state=open", "bash +x scripts/test.sh", "npm --registry x run build",
            "docker buildx bake", "docker buildx bake --push --dry-run", "python3 -W ignore tools/check.py", "deno run scripts/build.ts")


@case
def each_deny_rule_has_a_form_that_reaches_it():
    for agent in WORKERS:
        for command, why in FORMS_BAD:
            reason = guard_bash(agent, command) or ""
            assert worker_denies(agent, command) and why in reason, (agent, command, reason)
        assert not wrongly_denied(agent, FORMS_OK), wrongly_denied(agent, FORMS_OK)


@case
def an_options_value_or_a_config_key_that_names_a_subcommand_is_not_that_subcommand():
    for agent in WORKERS:
        assert not wrongly_denied(agent, OPTION_VALUE_OK), wrongly_denied(agent, OPTION_VALUE_OK)
        assert not missed(agent, OPTION_VALUE_BAD), missed(agent, OPTION_VALUE_BAD)


ROOT = scripts.parents[2]  # <root>/skills/<org>-plan-orchestrate/scripts
AGENT_FILE = Path("skills") / scripts.parent.name / "claude-agents" / "plan-worker.md"
HOOKS_FILE = Path("hooks") / "claude-hooks.json"
SERVERS = ("github", "plugin_engineering_github", "github-enterprise", "x")  # a GitHub server under any name
READ_TOOLS = ("pull_request_read", "issue_read", "get_me", "list_pull_requests", "get_file_contents", "search_code")


def tool_input(agent, tool, **args):
    inp = {"hook_event_name": "PreToolUse", "tool_name": tool, "tool_input": args}
    if agent:
        inp.update(agent_id="a1", agent_type=agent)
    return inp


def check_kit_copy(edit, path=AGENT_FILE, more=None):
    """(exit code, stderr) of orchestrate_check.py run on a copy of the plugin whose file at path `edit` rewrote, and
    whose other files more ({path: edit}) rewrote."""
    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(tmp) / ROOT.name
        shutil.copytree(ROOT, copy, ignore=shutil.ignore_patterns("__pycache__", ".git"))
        for where, change in {path: edit, **(more or {})}.items():
            target = copy / where
            target.write_text(change(target.read_text()))
        out = subprocess.run([sys.executable, "-I", str(scripts.parent / "tests" / "orchestrate_check.py"), str(copy)],
                             capture_output=True, text=True)
    return out.returncode, out.stderr


@case
def a_worker_may_not_call_a_github_write_tool_on_any_mcp_server_and_others_may():
    for agent in WORKERS:
        for server in SERVERS:
            for tool in worker_guard.WRITE_TOOLS:
                name = f"mcp__{server}__{tool}"
                reason = worker_guard.deny_reason(tool_input(agent, name, owner="o", repo="r")) or ""
                assert name in reason and "one question" in reason, (agent, name, reason)
                # the hook matches the name on any server, so the reason doesn't call it GitHub's (PR209 round 3)
                assert f"a write tool named {name}" in reason and "GitHub" not in reason, reason
            for tool in READ_TOOLS:  # reading stays open
                assert worker_guard.deny_reason(tool_input(agent, f"mcp__{server}__{tool}")) is None, (agent, server, tool)
        for other in ("Read", "Edit", "mcp__slack__send_message", "mcp__github__issue_writer", "mcp__github__sub_issue_read"):
            assert worker_guard.deny_reason(tool_input(agent, other)) is None, (agent, other)
    for agent in OTHERS:  # the root and drivers merge, push and open PRs
        for server in SERVERS:
            for tool in worker_guard.WRITE_TOOLS:
                assert worker_guard.deny_reason(tool_input(agent, f"mcp__{server}__{tool}")) is None, (agent, server, tool)
    # through stdin and stdout, as Claude Code runs it
    inp = tool_input(WORKERS[0], "mcp__plugin_engineering_github__issue_write", method="update", issue_number=3, body="x")
    out = subprocess.run([sys.executable, "-I", str(scripts / "worker_guard.py")], input=json.dumps(inp), capture_output=True, text=True)
    assert out.returncode == 0 and json.loads(out.stdout)["hookSpecificOutput"]["permissionDecision"] == "deny", out


@case
def the_hooks_route_every_github_write_tool_on_any_server_to_the_guard():
    hooks = json.loads((ROOT / HOOKS_FILE).read_text())["hooks"]["PreToolUse"]
    mine = [e for e in hooks if e.get("matcher") != "Bash" and any("worker_guard.py" in h["command"] for h in e["hooks"])]
    assert len(mine) == 1 and mine[0]["matcher"] == worker_guard.HOOK_MATCHER, [e.get("matcher") for e in mine]
    matcher = re.compile(mine[0]["matcher"])
    for server in SERVERS:
        for tool in worker_guard.WRITE_TOOLS:
            assert matcher.fullmatch(f"mcp__{server}__{tool}"), (server, tool)
        for tool in READ_TOOLS:
            assert not matcher.fullmatch(f"mcp__{server}__{tool}"), (server, tool)
    assert not matcher.fullmatch("Bash")
    # the kit check derives the matcher it wants from WRITE_TOOLS: a matcher one tool short fails it
    short = worker_guard.HOOK_MATCHER.replace("|issue_write", "", 1)
    code, err = check_kit_copy(lambda text: text.replace(worker_guard.HOOK_MATCHER, short, 1), HOOKS_FILE)
    assert code == 1 and "HOOK_MATCHER" in err, (code, err)


@case
def the_kit_check_wants_a_tools_allowlist_with_no_write_tool_in_a_string_or_a_list():
    agent = (ROOT / AGENT_FILE).read_text()
    line = re.search(r"^tools: (.*)$", agent, re.M)
    assert line, "plan-worker.md has no tools line"
    names = [n.strip() for n in line.group(1).split(",")]
    assert "disallowedTools" not in agent and not any(n.startswith("mcp__") or n in ("Agent", "Task") for n in names), names
    assert check_kit_copy(lambda text: text)[0] == 0
    # no allowlist inherits every tool, so it fails
    code, err = check_kit_copy(lambda text: text.replace(line.group(0) + "\n", "", 1))
    assert code == 1 and "no tools allowlist" in err, (code, err)
    # a write tool, a subagent tool, any MCP tool, a scheduled-task tool or a wildcard in the allowlist fails
    for extra in [f"mcp__github__{t}" for t in worker_guard.WRITE_TOOLS] + [
            "Agent", "Task", "ScheduleWakeup", "CronCreate", "mcp__github__pull_request_read", "mcp__*", "*"]:
        code, err = check_kit_copy(lambda text, extra=extra: text.replace(line.group(0), f"{line.group(0)}, {extra}", 1))
        assert code == 1 and "plan-worker tools allows" in err and extra in err, (extra, code, err)
    as_list = lambda text: text.replace(line.group(0), "tools:\n" + "".join(f"  - {n}\n" for n in names).rstrip("\n"))
    assert check_kit_copy(as_list)[0] == 0  # a YAML list is read, not a crash
    code, err = check_kit_copy(lambda text: as_list(text).replace("  - Bash", "  - Agent"))
    assert code == 1 and "Agent" in err and "Traceback" not in err, (code, err)
    code, err = check_kit_copy(lambda text: text.replace(line.group(0), "tools: [" + line.group(1) + "]"))
    assert code == 0, err  # a flow list


# Write tools the GitHub MCP server exposes that the one list once missed (r4 review): named here, not read from
# WRITE_TOOLS, so dropping one from the guard or the hook matcher fails, and the agent's allowlist never names one.
LATER_WRITE_TOOLS = ("disable_pr_auto_merge", "request_copilot_review", "unresolve_review_thread")


@case
def the_guard_the_hook_and_the_agent_each_name_every_later_write_tool():
    agent = (ROOT / AGENT_FILE).read_text()
    allowed = [n.strip() for n in re.search(r"^tools: (.*)$", agent, re.M).group(1).split(",")]
    hooks = json.loads((ROOT / HOOKS_FILE).read_text())["hooks"]["PreToolUse"]
    matchers = [re.compile(e["matcher"]) for e in hooks
                if e.get("matcher") != "Bash" and any("worker_guard.py" in h["command"] for h in e["hooks"])]
    for tool in LATER_WRITE_TOOLS:
        assert tool in worker_guard.WRITE_TOOLS, tool
        assert f"mcp__github__{tool}" not in allowed, tool
        for server in SERVERS:
            name = f"mcp__{server}__{tool}"
            assert any(m.fullmatch(name) for m in matchers), name
            assert name in (worker_guard.deny_reason(tool_input(WORKERS[0], name)) or ""), name


GUARD_FILE = Path("skills") / scripts.parent.name / "scripts" / "worker_guard.py"
MUST_DENY = ("merge_pull_request", "enable_pr_auto_merge", "push_files", "create_or_update_file", "create_pull_request",
             "update_pull_request", "pull_request_review_write", "add_issue_comment", "issue_write", "actions_run_trigger",
             "disable_pr_auto_merge")


def drop_write_tool(tool):
    """The edits that take tool out of WRITE_TOOLS and the hook's matcher alike, so the two copies still agree with
    each other."""
    def guard(text):
        out, n = re.subn(rf'"{tool}",\s*', "", text, count=1)
        assert n == 1, tool
        return out

    def hooks(text):
        short = re.sub(rf"(?<=[(|]){tool}\||\|{tool}(?=\))", "", worker_guard.HOOK_MATCHER, count=1)
        assert short != worker_guard.HOOK_MATCHER and worker_guard.HOOK_MATCHER in text, tool
        return text.replace(worker_guard.HOOK_MATCHER, short, 1)

    return {GUARD_FILE: guard, HOOKS_FILE: hooks}


@case
def the_kit_check_holds_a_must_deny_list_of_its_own():
    # dropping a must-deny tool from WRITE_TOOLS and the matcher together, the copies agreeing, still fails the kit
    # check (PR209 round 2)
    for tool in MUST_DENY:
        edits = drop_write_tool(tool)
        code, err = check_kit_copy(edits.pop(GUARD_FILE), GUARD_FILE, edits)
        lines = [line for line in err.splitlines() if f"mcp__github__{tool}" in line]
        for what in ("worker_guard.py does not deny", "HOOK_MATCHER does not match",
                     "hook's matcher does not match"):  # each copy is checked on its own
            assert code == 1 and any(what in line for line in lines), (tool, what, code, err)
    # a write tool outside the must-deny list, dropped the same way, passes: the copies agree and nothing names it
    edits = drop_write_tool("fork_repository")
    code, err = check_kit_copy(edits.pop(GUARD_FILE), GUARD_FILE, edits)
    assert code == 0, err


PYTHON_MODULE_BAD = (
    # a module that runs the script or module named after it (r4 review): cProfile, pdb, trace, runpy, coverage run
    "python3 -m cProfile x/merge_gate.py --merge", "python3 -m cProfile -o out.prof x/merge_gate.py --repo o/r --pr 3 --merge",
    "python3 -m trace --count x/merge_gate.py --merge", "python3 -m runpy merge_gate --merge",
    "python3 -m coverage run x/merge_gate.py --merge", "python3 -m cProfile -m scripts.merge_gate --merge",
    "uv run -m cProfile x/merge_gate.py --merge",
    "python3 -m pdb scripts/release.py", "python3 -m cProfile tools/deploy.py", "python3 -m coverage run scripts/publish.py",
    "python3 -m runpy tools.release", "python3 -m cProfile -m tools.release", "python3 -m pdb -c continue scripts/release.py",
)
PYTHON_MODULE_OK = (
    "python3 -m pytest tests/", "python3 -m pytest tests/test_release.py", "python3 -m mypy scripts/release.py",
    "python3 -m ruff check scripts/release.py", "python3 -m py_compile scripts/release.py", "python3 -m cProfile tools/check.py",
    "python3 -m cProfile x/merge_gate.py --floor", "DRY_RUN=1 python3 -m pdb scripts/release.py",
    "python3 -m pdb scripts/release.py --dry-run", "python3 -m pip install ./release-tools",
)


@case
def a_python_module_that_runs_a_script_cannot_hide_the_gate_or_a_release_script():
    for agent in WORKERS:
        assert not missed(agent, PYTHON_MODULE_BAD), missed(agent, PYTHON_MODULE_BAD)
        assert not wrongly_denied(agent, PYTHON_MODULE_OK), wrongly_denied(agent, PYTHON_MODULE_OK)
    assert "merge_gate.py --merge" in guard_bash(WORKERS[0], PYTHON_MODULE_BAD[0])
    assert "scripts/release.py" in guard_bash(WORKERS[0], "python3 -m pdb scripts/release.py")


LATER_FORMS_BAD = (
    # uv run's value options (r4 review): the word after each is its value, not the command
    "uv run --python-preference only-system python3 x/merge_gate.py --merge",
    "uv run --exclude-newer 2024-01-01 python3 scripts/release.py", "uv run --resolution lowest python3 scripts/release.py",
    "uv run --prerelease allow python3 scripts/release.py", "uv run --link-mode copy python3 scripts/release.py",
    "uv run --refresh-package x python3 scripts/release.py", "uv run --upgrade-package x python3 scripts/release.py",
    "uv run --index-strategy unsafe-best-match python3 scripts/release.py",
    # a process substitution feeding the release check (r4 review), and a command run inside one
    "python3 <(cat scripts/release.py)", ". <(cat scripts/release.sh)", "source <(cat scripts/release.sh)",
    "cat <(python3 x/merge_gate.py --merge)", "tee >(./scripts/release.sh)",
    # an interpreter's own subcommand is not the script (r4 review)
    "tsx watch scripts/release.ts", "tsx watch --include src scripts/release.ts", "deno task deploy", "deno task --cwd d release",
    # a flag whose value is taken only after `=` (bun's -c and --config) or a flag that still runs (deno's -c, --check)
    "deno run --lock scripts/release.ts", "deno run --lock deno.lock scripts/release.ts", "bun -c scripts/release.ts",
    "bun --config scripts/release.ts", "deno run -c deno.json scripts/release.ts", "deno run --check scripts/release.ts",
    "ruby -p scripts/release.rb", "perl -p scripts/release.pl", "perl -Mstrict scripts/release.pl",
)
LATER_FORMS_OK = (
    "uv run --python-preference only-system python3 x/merge_gate.py --floor", "uv run --exclude-newer 2024-01-01 pytest",
    "python3 <(cat tools/check.py)", ". <(cat scripts/env.sh)", "diff <(cat scripts/release.py) scripts/release.py.orig",
    "tsx watch scripts/dev.ts", "deno task build", "deno task", "DRY_RUN=1 deno task deploy",
    "deno run --lock=deno.lock scripts/build.ts", "bun -c bunfig.toml scripts/build.ts", "deno run --check scripts/build.ts",
    "node -c scripts/release.js", "bun -e 'console.log(1)'", "ruby -c scripts/release.rb", "perl -c scripts/release.pl",
)


@case
def a_launcher_value_a_process_substitution_or_an_interpreter_subcommand_cannot_hide_a_script():
    for agent in WORKERS:
        assert not missed(agent, LATER_FORMS_BAD), missed(agent, LATER_FORMS_BAD)
        assert not wrongly_denied(agent, LATER_FORMS_OK), wrongly_denied(agent, LATER_FORMS_OK)
    for agent in OTHERS:
        assert guard_bash(agent, "deno task deploy") is None, agent


QUOTED_ASSIGNMENT_BAD = (
    # an assignment whose value is quoted or escaped, with a space in it, before a launcher (PR209 round 2): the
    # launcher, the merge check and the other checks read the same command word after it
    'NODE_OPTIONS="--max-old-space-size=4096 --no-warnings" npx changeset publish', 'X="a b" uv run ./release.sh',
    'X="a b" uv run -m merge_gate --merge', 'env FOO="a b" uv run git push', 'FOO="a b" git push',
    "NODE_OPTIONS='--max-old-space-size=4096 --no-warnings' npx changeset publish", "X='a b' uv run ./release.sh",
    "X='a b' uv run -m merge_gate --merge", "env FOO='a b' uv run git push", "FOO='a b' git push",
    "NODE_OPTIONS=--max-old-space-size=4096\\ --no-warnings npx changeset publish", "X=a\\ b uv run ./release.sh",
    "X=a\\ b uv run -m merge_gate --merge", "env FOO=a\\ b uv run git push", "FOO=a\\ b git push",
    "X=$'a b' uv run ./release.sh", 'A="1 2" B=\'3 4\' C=5\\ 6 poetry run python x/merge_gate.py --merge',
    'X="a b" DRY_RUN=0 uv run ./release.sh', 'cd /r && X="a b" uvx twine upload dist/*',
)
QUOTED_ASSIGNMENT_OK = (
    'X="a b" uv run pytest', "X='a b' uv run python3 x/merge_gate.py --floor", 'X="a b" DRY_RUN="1" uv run ./release.sh',
    "DRY_RUN='1' X='a b' uv run ./release.sh", "X=a\\ b npx changeset publish --dry-run", "echo 'X=\"a b\" uv run ./release.sh'",
    "git commit -m 'X=\"a b\" git push'", 'NODE_OPTIONS="--max-old-space-size=4096 --no-warnings" npx prettier --check .',
)


@case
def a_quoted_or_escaped_assignment_value_cannot_hide_a_launched_command():
    for agent in WORKERS:
        assert not missed(agent, QUOTED_ASSIGNMENT_BAD), missed(agent, QUOTED_ASSIGNMENT_BAD)
        assert not wrongly_denied(agent, QUOTED_ASSIGNMENT_OK), wrongly_denied(agent, QUOTED_ASSIGNMENT_OK)
    assert "merge_gate.py --merge" in guard_bash(WORKERS[0], 'X="a b" uv run -m merge_gate --merge')
    for agent in OTHERS:
        assert guard_bash(agent, 'X="a b" uv run ./release.sh') is None, agent


NO_RUN_AFTER_SCRIPT_BAD = (
    # a no-run flag after the script is the script's own argument (PR209 round 2): the script still runs
    "node scripts/deploy.js -e production", "tsx scripts/release.ts -e prod", "npx tsx scripts/release.ts -e prod",
    "ruby scripts/deploy.rb -e staging", "perl scripts/deploy.pl -c cfg", "bash scripts/deploy.sh -c prod",
    "node scripts/release.js --check", "ruby scripts/release.rb -c", "perl scripts/release.pl -e x", "sh scripts/deploy.sh -n",
    "bun scripts/release.ts -p", "ts-node scripts/deploy.ts --eval x", "deno run scripts/deploy.ts -e x",
    "tsx watch scripts/release.ts -e x", "node x/merge_gate.py --merge -e x", "bash x/merge_gate.py --merge -c x",
)
NO_RUN_BEFORE_SCRIPT_OK = (
    "node -e 'x'", "node -e 'x' scripts/release.js", "node -c scripts/release.js", "node --check scripts/deploy.js",
    "node -r dotenv/config -p 1 scripts/release.js", "tsx -e 'x' scripts/release.ts", "bash -c 'x'", "bash -n scripts/release.sh",
    "bash -o pipefail -n scripts/deploy.sh", "perl -c scripts/release.pl", "perl -e 'x' scripts/deploy.pl", "ruby -c scripts/release.rb",
    "ruby -e 'x' scripts/deploy.rb", "bun -e 'x'",
)


@case
def a_no_run_flag_counts_only_before_the_script():
    for agent in WORKERS:
        assert not missed(agent, NO_RUN_AFTER_SCRIPT_BAD), missed(agent, NO_RUN_AFTER_SCRIPT_BAD)
        assert not wrongly_denied(agent, NO_RUN_BEFORE_SCRIPT_OK), wrongly_denied(agent, NO_RUN_BEFORE_SCRIPT_OK)


PYTHON_NAME_BAD = (
    # a free-threaded build, pythonw and `uv tool run` (uvx's long form) (PR209 round 2)
    "python3.13t x/merge_gate.py --merge", "python3.13t tools/release.py", "uv tool run python x/merge_gate.py --merge",
    "/usr/local/bin/python3.14t -I x/merge_gate.py --merge", "python3t -m merge_gate --merge", "pythonw x/merge_gate.py --merge",
    "pythonw3.12 tools/release.py", "python3.13t -m pdb scripts/release.py", "python3.13t -m twine upload dist/*",
    "uv tool run twine upload dist/*", "uv tool run --from x python3 tools/release.py", "uv --offline tool run -q ./release.sh",
)
PYTHON_NAME_OK = ("python3.13t tools/check.py", "python3.13t x/merge_gate.py --floor", "uv tool run ruff check .",
                  "pythonw -m pytest tests/test_release.py", "python3.13t -m twine check dist/*")
READ_MODULE_OK = (
    # a module that reads, lints, formats or inspects the files named after it is not a run of them (PR209 round 2)
    "python3 -m pre_commit run --files scripts/release.py", "python3 -m doctest scripts/release.py",
    "python3 -m yapf -d scripts/deploy.py", "python3 -m dis scripts/release.py", "python3 -m ast scripts/release.py",
    "python3 -m tokenize scripts/publish.py", "python3 -m pydoc scripts/release.py", "python3 -m pyclbr scripts/release.py",
)
NESTED_MODULE_OK = (
    # a module that runs a reader with an -m of its own reads as that reader (PR209 round 3)
    "python3 -m coverage run -m pytest tests/test_release.py", "python3 -m cProfile -m pytest tests/test_release.py",
    "python3 -m coverage run -m unittest tests/test_deploy.py", "uv run -m coverage run -m pytest tests/test_release.py",
)
NESTED_MODULE_BAD = ("python3 -m cProfile x/release.py", "python3 -m coverage run -m pdb scripts/release.py",
                     "python3 -m coverage run -m tools.release", "python3 -m cProfile -m runpy tools.deploy")


@case
def a_nested_module_is_read_as_the_module_it_names():
    for agent in WORKERS:
        assert not wrongly_denied(agent, NESTED_MODULE_OK), wrongly_denied(agent, NESTED_MODULE_OK)
        assert not missed(agent, NESTED_MODULE_BAD), missed(agent, NESTED_MODULE_BAD)


READ_MODULE_GATE_BAD = ("python3 -m doctest x/merge_gate.py --merge", "python3 -m pre_commit run --files x/merge_gate.py --merge",
                        "python3 -m pydoc merge_gate --merge")


@case
def python_by_any_build_name_or_uv_tool_run_and_a_read_only_module():
    for agent in WORKERS:
        assert not missed(agent, PYTHON_NAME_BAD), missed(agent, PYTHON_NAME_BAD)
        assert not wrongly_denied(agent, PYTHON_NAME_OK), wrongly_denied(agent, PYTHON_NAME_OK)
        assert not wrongly_denied(agent, READ_MODULE_OK), wrongly_denied(agent, READ_MODULE_OK)
        assert not missed(agent, READ_MODULE_GATE_BAD), missed(agent, READ_MODULE_GATE_BAD)  # the gate check reads every module


CODE_GATE_BAD = (
    # code given on the command line that names the gate, with a merge flag after it (PR209 round 3)
    "python3 -c \"import runpy; runpy.run_path('scripts/merge_gate.py', run_name='__main__')\" --merge --repo o/r --pr 3",
    "python3 -c \"exec(open('scripts/merge_gate.py').read())\" --merge", "perl -e 'do \"scripts/merge_gate.py\"' --merge",
    "python3 -c 'import merge_gate; merge_gate.main()' --merge", ".venv/bin/python -c 'import merge_gate' --merge",
    "perl -le 'do \"scripts/merge_gate.py\"' --merge", "bash -c 'python3 x/merge_gate.py \"$@\"' _ --merge",
)
CODE_GATE_OK = ("python3 -c \"print(1)\" --merge", "python3 -c \"exec(open('scripts/merge_gate.py').read())\" --floor",
                "perl -e 'print 1' --merge", "node -e 'console.log(1)' --merge")


@case
def code_given_on_the_command_line_cannot_run_the_gate_with_merge():
    for agent in WORKERS:
        assert not missed(agent, CODE_GATE_BAD), missed(agent, CODE_GATE_BAD)
        assert not wrongly_denied(agent, CODE_GATE_OK), wrongly_denied(agent, CODE_GATE_OK)
    assert "merge_gate.py --merge run by code" in guard_bash(WORKERS[0], CODE_GATE_BAD[0])
    for agent in OTHERS:
        assert guard_bash(agent, CODE_GATE_BAD[0]) is None, agent


LAUNCH_QUOTED_BAD = (
    # a launcher option whose value is quoted, with a space in it, before the launched command (PR209 round 3)
    'uv run --with "a b" python3 scripts/release.py', 'uv run --directory "/Users/me/My Repos/x" python3 x/merge_gate.py --merge',
    'poetry run --directory "my dir" ./release.sh', 'npx -p "a b" changeset publish', "uv run --with 'a b' python3 scripts/release.py",
    'uv run --with="a b" python3 scripts/release.py', 'npx --package="a b" changeset publish',
    'uv --directory "My Repos/x" run python3 scripts/release.py', 'poetry -C "my dir" run ./release.sh',
)
LAUNCH_QUOTED_OK = ('uv run --directory "My Repos/x" pytest', 'uv --directory "My Repos/x" run pytest',
                    'npx -p "a b" prettier --check .', "uv run --with 'a b' python3 x/merge_gate.py --floor")


@case
def a_quoted_launcher_option_value_cannot_hide_the_launched_command():
    for agent in WORKERS:
        assert not missed(agent, LAUNCH_QUOTED_BAD), missed(agent, LAUNCH_QUOTED_BAD)
        assert not wrongly_denied(agent, LAUNCH_QUOTED_OK), wrongly_denied(agent, LAUNCH_QUOTED_OK)
    for agent in OTHERS:
        assert guard_bash(agent, LAUNCH_QUOTED_BAD[0]) is None, agent


DEEP_BRACES = "{," * 1000 + "}" * 1000  # past Python's default recursion limit (PR209 round 3)


@case
def a_thousand_nested_brace_lists_cannot_hide_the_gate():
    for command in (f"echo {DEEP_BRACES}; python3 - --merge < merge_gate.py",
                    f"python3 -m cProfile {DEEP_BRACES} scripts/merge_gate.py --merge"):
        reason = guard_bash(WORKERS[0], command) or ""
        assert "merge_gate.py --merge" in reason, (command[-40:], reason)  # read to the gate, not denied as too deep
        assert guard_bash_spawned(WORKERS[0], command) == reason, command[-40:]  # through main(), which fails open
    for command in (f"echo {DEEP_BRACES}; python3 - --merge < tools/check.py", f"python3 -m cProfile {DEEP_BRACES} tools/check.py --merge"):
        assert guard_bash(WORKERS[0], command) is None, command[-40:]
    # an analysis that still recurses too deep is denied, as one that runs too long is, not left to main() to let through
    real = worker_guard.problem
    worker_guard.problem = lambda *a, **k: (_ for _ in ()).throw(RecursionError())
    try:
        assert "nested too deep" in (guard_bash(WORKERS[0], "ls") or "")
    finally:
        worker_guard.problem = real


@case
def the_guard_scans_long_runs_of_options_and_quotes_in_linear_time():
    for command in ("git " + "--git-dir x " * 3000 + "status", "git " + "--git-dir=x " * 3000 + "status", "git " + "-C d " * 3000 + "status",
                    "git " + "-c k=v " * 3000 + "status", "git " + "-C " * 3000 + "status", "git " + "--no-pager -c a " * 3000 + "push", "git " + "--git-dir " * 3000 + "status", "npm " + "--registry " * 3000 + "view",
                    "gh " + "-R " * 3000 + "pr view", "cargo " + "+a " * 3000 + "build", "echo " + "'a'\"b\" " * 3000 + "ok",
                    "x" * 20000 + "/git status", "git " + "\\\n" * 3000 + "status",
                    "echo '" + "a" * 30000, "echo " + "\\ " * 5000,
                    "uv run " + "--with x " * 3000 + "pytest", "uv run " + "-q " * 3000 + "pytest", "npx " + "-y -p x " * 3000 + "ls",
                    "uv " + "--offline " * 3000 + "run pytest", "uv run " * 3000 + "pytest", "python3 x/" + "{a,b}" * 40 + ".py --merge",
                    "python3 - --merge " + "< f " * 3000, "X=\"a b\" " * 3000 + "uv run pytest", "X=" + "'a b'\\ " * 3000 + " ls",
                    "echo " + "X=\"a b\" '" * 3000, "uv " + "--offline " * 3000 + "tool run pytest",
                    "uv tool " + "-q " * 3000 + "run pytest", "uv " + "-q tool " * 1000 + "ls",  # 3000 takes ~3 s: the scan is quadratic here, so keep it clear of the 5 s bound on a slow runner
                    "uv run " + '--with "a b" ' * 3000 + "pytest", "uv run " + "--with='a b' " * 3000 + "pytest",
                    'uv run --with "' + "a " * 5000, "uv " + '--directory "a b" ' * 3000 + "run pytest"):
        began = time.time()
        guard_bash("personal:plan-worker", command)
        assert time.time() - began < 5, command[:30]


failed = 0
for fn in cases:
    try:
        fn()
        print(f"ok   {fn.__name__}")
    except Exception as e:  # a None reason in an "in" check is a failure too, not a crash of the suite
        failed += 1
        print(f"FAIL {fn.__name__}: {type(e).__name__} {e}")
print(f"{len(cases) - failed}/{len(cases)} passed")
sys.exit(1 if failed else 0)
