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
