#!/usr/bin/env python3
"""Tests for the worker_guard.py PreToolUse hook. Usage: test_worker_guard.py <scripts-dir>"""

import json
import shlex
import subprocess
import sys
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
               "setsid make release", "ionice -c 3 -n 7 npm publish")
WRAPPER_OK = ("stdbuf -o0 echo git push", "time -p ls", "ionice -c 3 make test", "setsid echo git push", "exec -a x echo git push")
RUNNER_BAD = ("npm run --workspace x release", "npm --prefix d run release", "npm -w x run deploy", "pnpm --filter x run release",
              "pnpm release", "pnpm -r run publish-docs", "yarn release", "yarn deploy", "yarn workspace p run release", "bun run deploy",
              "npm run-script release", "yarn workspace p release", "bash -o pipefail scripts/release.sh", "bash -x -o errexit ./deploy.sh",
              "bash --rcfile f scripts/release.sh", "bash -x -- ./release.sh", "sh -e -- scripts/publish.sh", "bash -O extglob scripts/deploy.sh")
RUNNER_OK = ("npm run --workspace x release -- --dry-run", "DRY_RUN=1 pnpm release", "pnpm install", "yarn build", "yarn test", "npm run -w x build",
             "pnpm --filter x run build", "yarn workspace p test", "bash -o pipefail scripts/test.sh", "bash -x -o errexit ./build.sh",
             "bash --rcfile f scripts/test.sh", "bun run build", "npm --prefix d run release --dry-run", "bash -o pipefail -n scripts/release.sh")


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


@case
def the_guard_scans_long_runs_of_options_and_quotes_in_linear_time():
    for command in ("git " + "--git-dir x " * 3000 + "status", "git " + "--git-dir " * 3000 + "status", "npm " + "--registry " * 3000 + "view",
                    "gh " + "-R " * 3000 + "pr view", "cargo " + "+a " * 3000 + "build", "echo " + "'a'\"b\" " * 3000 + "ok",
                    "x" * 20000 + "/git status", "git " + "\\\n" * 3000 + "status",
                    "echo '" + "a" * 30000, "echo " + "\\ " * 5000):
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
