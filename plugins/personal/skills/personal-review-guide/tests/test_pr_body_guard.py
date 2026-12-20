#!/usr/bin/env python3
"""Tests for scripts/pr_body_guard.py, run as the hook runs it: JSON on stdin, a decision on stdout."""

import json
import os
import subprocess
import sys
import tempfile

GUARD = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts", "pr_body_guard.py")
GOOD = ("Today x.\n\nThis y.\n\n## Before and after\n\n| | Before | After |\n\n## Review guide\n\n"
        "Review tier: [check], because x.\nTrade-off: none found; output unchanged.\n")
NO_BA = "Today x.\n\n## Review guide\n\nReview tier: {tier}, because x.\nTrade-off: none found.\n"
failures = 0


def run(event, env_extra=None, raw=None):
    env = {k: v for k, v in os.environ.items() if k != "PERSONAL_REVIEW_GUIDE"}
    env.update(env_extra or {})
    r = subprocess.run([sys.executable, "-I", GUARD], input=raw if raw is not None else json.dumps(event),
                       capture_output=True, text=True, env=env)
    if r.returncode != 0:
        return f"exit {r.returncode}"
    if not r.stdout.strip():
        return None
    return json.loads(r.stdout)["hookSpecificOutput"]["permissionDecisionReason"]


# Not a git checkout, so the visual-change check (which reads the hook's working directory's diff) stays out
# of the tests that don't set one up.
NOWHERE = tempfile.mkdtemp()


def bash(command, cwd=None):
    return {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": cwd or NOWHERE}


def check(name, got, want_deny, contains=None):
    global failures
    ok = (got is not None) == want_deny and not (isinstance(got, str) and got.startswith("exit "))
    if ok and contains and contains not in got:
        ok = False
    print(f"  {'ok  ' if ok else 'FAIL'}  {name}" + ("" if ok else f": got {got!r}"))
    if not ok:
        failures += 1


heredoc_good = f"gh pr create --title 'add x' --body \"$(cat <<'EOF'\n{GOOD}EOF\n)\""
heredoc_bad = "gh pr create --title 'add x' --body \"$(cat <<'EOF'\n## Summary\nstuff\nEOF\n)\""

print("gh pr create")
check("body with guide and tier: allowed", run(bash(heredoc_good)), False)
check("body without them: denied", run(bash(heredoc_bad)), True, "`## Review guide` heading")
check("guide but no tier: denied, names the tier", run(bash("gh pr create -t x -b '## Review guide\nstuff'")), True,
      "`Review tier:` line")
check("--fill: denied", run(bash("gh pr create --fill")), True)
check("--web: allowed", run(bash("gh pr create --web")), False)
with tempfile.TemporaryDirectory() as d:
    open(os.path.join(d, "body.md"), "w").write(GOOD)
    open(os.path.join(d, "bad.md"), "w").write("## Summary\n")
    check("--body-file with guide: allowed", run(bash("gh pr create -t x --body-file body.md", d)), False)
    check("-F file without guide: denied", run(bash("gh pr create -t x -F bad.md", d)), True)
    check("unreadable body file: fails open", run(bash("gh pr create -t x --body-file nope.md", d)), False)
    check("title with a ; before --body-file: file still read",
          run(bash("gh pr create --title 'tests pass; only TestFlight left' --body-file body.md", d)), False)
    check("title with a ; before a bad -F: still denied",
          run(bash("gh pr create --title \"a; b\" -F bad.md", d)), True)
    check("title with | and & before --body-file: file still read",
          run(bash("gh pr create --title 'a | b & c' --body-file body.md", d)), False)
    check("multi-line quoted title before --body-file: file still read",
          run(bash("gh pr create --title 'a\nb' --body-file body.md", d)), False)
    check("backslash-newline continuation before --body-file: file still read",
          run(bash("gh pr create --title x \\\n  --body-file body.md", d)), False)
    check("redirect before --body-file: file still read",
          run(bash("gh pr create -t x 2>&1 --body-file body.md", d)), False)
    check("--body-file in a later command: not this command's",
          run(bash("gh pr create -t x; cat --body-file body.md", d)), True)
    check("comment with an apostrophe: later lines aren't this command's",
          run(bash("gh pr create --fill  # don't wait\ncat --body-file body.md", d)), True)
    check("inside $( ): the ) isn't part of the path",
          run(bash("url=$(gh pr create -t x -F bad.md)", d)), True)
    check("inside $( ) with a good file: allowed",
          run(bash("url=$(gh pr create -t x --body-file body.md); echo $url", d)), False)
    check("inside backticks: the backtick isn't part of the path",
          run(bash("echo `gh pr create -t x -F bad.md`", d)), True)
    check("backtick substitution with a ; before --body-file: file still read",
          run(bash("gh pr create -t `printf a; printf b` --body-file body.md", d)), False)
    check("...and inside $( ): file still read",
          run(bash("url=$(gh pr create -t `printf a; printf b` --body-file body.md)", d)), False)
    check("continuation inside a path: joined, as the shell does",
          run(bash("gh pr create -t x -F bad\\\n.md", d)), True)
    check("arithmetic $(( )) inside $( ): file still read",
          run(bash("url=$(gh pr create -t $((1+2)) --body-file body.md)", d)), False)
    check("comment inside a nested $( ): file still read",
          run(bash("gh pr create -t $(printf x # note\nprintf y) --body-file body.md", d)), False)
    check("gh api, quoted ; before -F body=@file: file still read",
          run(bash("gh api repos/o/r/pulls -f title='a; b' -F body=@body.md", d)), False)
check("after cd &&: still seen", run(bash("cd repo && gh pr create --fill")), True)
check("gh pr list: ignored", run(bash("gh pr list")), False)
check("heredoc that mentions gh pr create: ignored",
      run(bash("cat > notes.md <<'EOF'\ngh pr create --fill\nEOF")), False)

print("mentions of gh pr create / gh api that aren't runs of them")
for name, cmd in [
    ("grep with \\| alternation in quotes", 'grep -rn "gh api\\|gh pr create" plugins/'),
    ("rg with a group in quotes", 'rg -n "(gh pr create|gh api)" .'),
    ("commit message with a ; before the mention", 'git commit -m "Guard PR bodies; gh pr create needs a review guide"'),
    ("commit message line that starts with the command",
     'git commit -m "Guard PR bodies\n\ngh pr create --fill is denied without a review guide\ngh api repos/o/r/pulls -f title=x"'),
    ("commit message heredoc line that starts with the command",
     "git commit -m \"$(cat <<'EOF'\nGuard PR bodies\n\ngh pr create --fill needs a guide\nEOF\n)\""),
    ("echo with a & before the mention", 'echo "a & gh api repos/o/r/pulls -f title=x"'),
    ("single quotes", "echo 'x; gh pr create --fill'"),
    ("escaped separator", "echo a\\; gh pr create --fill"),
    ("in a comment", "ls  # then gh pr create --fill\nls"),
    ("comment with an apostrophe, then the mention in quotes", "ls  # don't\necho \"a; gh pr create --fill\""),
    ("a $( ) that only echoes it", 'echo "$(echo "a; gh pr create --fill")"'),
]:
    check(name + ": allowed", run(bash(cmd)), False)
check("real gh pr create after a quoted mention: still denied",
      run(bash('echo "gh pr create --fill"; gh pr create --fill')), True)
check("real gh pr create in a $( ) inside double quotes: denied",
      run(bash('echo "opened $(gh pr create --fill)"')), True)
check("real gh pr create in backticks inside double quotes: denied",
      run(bash('echo "opened `gh pr create --fill`"')), True)
check("real gh pr create after ; in a $( ): denied",
      run(bash("url=$(cd repo; gh pr create --fill)")), True)
check("real gh api after a quoted ): denied",
      run(bash("echo 'a)' && gh api repos/o/r/pulls -f title=x")), True)
check("env prefix: denied", run(bash("GH_TOKEN=x gh pr create --fill")), True)
check("env prefix with a quoted value holding a space: denied", run(bash('GH_TOKEN="a b" gh pr create --fill')), True)
check("env prefix with a single-quoted value: denied", run(bash("A='x y' B=2 gh pr create --fill")), True)
check("ANSI-C string with an escaped quote, then a real call: denied",
      run(bash("echo $'it\\'s'; gh pr create --fill")), True)
check("ANSI-C string with an escaped quote and a mention: allowed",
      run(bash("echo $'it\\'s; gh pr create --fill'")), False)
check("$' inside double quotes is literal: the mention stays quoted",
      run(bash('echo "$\'; gh pr create --fill"')), False)
check("env prefix with a $( ) value: denied", run(bash("GH_TOKEN=$(gh auth token) gh pr create --fill")), True)
check("env prefix with a backtick value: denied", run(bash("GH_TOKEN=`gh auth token` gh pr create --fill")), True)
check("env prefix with a nested $( ) value, --web: allowed",
      run(bash("X=$(echo $(a b)) gh pr create --web")), False)
check("quoted <<EOF is not a heredoc: the real call after it is seen",
      run(bash("printf '%s\\n' '<<EOF'\ngh pr create --fill")), True)
check("<<EOF in a comment is not a heredoc: the real call after it is seen",
      run(bash("echo hi # <<EOF\ngh pr create --fill")), True)
check("<<EOF in double quotes is not a heredoc",
      run(bash('echo "use <<EOF"\ngh pr create --fill')), True)
check("a real call after a heredoc's terminator: denied",
      run(bash("cat <<'EOF'\nnotes\nEOF\ngh pr create --fill")), True)
check("quoted heredoc delimiter that isn't an identifier: its body isn't a run",
      run(bash("cat <<'EOF-1'\ngh pr create --fill\nEOF-1")), False)
check("...and the real call after it is seen",
      run(bash("cat <<'EOF-1'\nnotes\nEOF-1\ngh pr create --fill")), True)
for name, cmd in [
    ("numeric delimiter", "cat <<1\ngh pr create --fill\n1"),
    ("escaped delimiter", "cat <<\\EOF\ngh pr create --fill\nEOF"),
    ("escaped delimiter with <<-", "cat <<-\\EOF\n\tgh pr create --fill\n\tEOF"),
    ("concatenated quotes in the delimiter", 'cat <<E"O"F\ngh pr create --fill\nEOF'),
    ("double-quoted delimiter with a space", 'cat <<"E F"\ngh pr create --fill\nE F'),
    ("ANSI-C delimiter without escapes", "cat <<$'EOF'\ngh pr create --fill\nEOF"),
]:
    check(name + ": the body isn't a run", run(bash(cmd)), False)
check("ANSI-C delimiter with an escaped quote: the body isn't a run, the call after the terminator is",
      run(bash("cat <<$'E\\'F'\ngh pr create --draft\nE'F")), False)
check("...and a real call after that terminator is seen",
      run(bash("cat <<$'E\\'F'\nnotes\nE'F\ngh pr create --fill")), True)
check("ANSI-C delimiter with \\x41 isn't parsed (fails toward seeing the body)",
      run(bash("cat <<$'\\x41'\ngh pr create --fill\nA")), True)
check("nested subshells ((cd repo; gh pr create) && ...) aren't arithmetic: the call is seen",
      run(bash("((cd repo; gh pr create --fill) && echo ok)")), True)
check("(( )) with a nested paren is still arithmetic",
      run(bash("(( x = (1+2)<<3 ))\ngh pr create --fill")), True)
check("'EOF'-1 is one delimiter, EOF-1: the real call after its terminator is seen",
      run(bash("cat <<'EOF'-1\nnotes\nEOF-1\ngh pr create --fill")), True)
check("'EOF'-1: a line EOF doesn't end it, so the call before EOF-1 is body",
      run(bash("cat <<'EOF'-1\nEOF\ngh pr create --fill\nEOF-1")), False)
check("heredoc delimiter followed by a subshell close: the body isn't a run",
      run(bash("( cat <<EOF)\ngh pr create --fill\nEOF")), False)
check("...and a real call after its terminator is seen",
      run(bash("( cat <<EOF)\nnotes\nEOF\ngh pr create --fill")), True)
check("((1<<2)) with no blanks is arithmetic: the call after it is seen",
      run(bash("((x=1<<2))\ngh pr create --fill")), True)
check("backslash-newline inside a double-quoted delimiter is joined",
      run(bash('cat <<"E\\\nF"\ngh pr create --fill\nEF')), False)
check("(( 1<<2 )) is arithmetic, not a heredoc: the real call after it is seen",
      run(bash("(( x = 1<<2 ))\ngh pr create --fill")), True)
check("$((1<<2)) is arithmetic: the real call after it is seen",
      run(bash("echo $((1<<2))\ngh pr create --fill")), True)
check("<<- ends at a tab-indented terminator",
      run(bash("cat <<-EOF\n\tgh pr create --fill\n\tEOF\ngh pr create --fill")), True)
check("<<- body is not a run", run(bash("cat <<-EOF\n\tgh pr create --fill\n\tEOF")), False)
check("<< does not end at an indented terminator: the rest is the body",
      run(bash("cat <<EOF\nx\n  EOF\ngh pr create --fill\nEOF")), False)
check("CRLF terminator", run(bash("cat <<EOF\r\ngh pr create --fill\r\nEOF\r\n")), False)
check("ANSI-C string with a $ before a quoted separator: --web still this command's",
      run(bash("gh pr create --title $'a$; b' --web")), False)
check("two heredocs on one line, then a real call: denied",
      run(bash("cat <<A <<B\nx\nA\ny\nB\ngh api repos/o/r/pulls -f title=x")), True)
check("$( ) inside an arithmetic expansion runs: denied",
      run(bash("value=$(( $(gh pr create --fill) + 1 ))")), True)
check("a mention inside a quoted string in an arithmetic-free $( ): allowed",
      run(bash("v=$(echo 'x; gh pr create --fill')")), False)
check("here-string before a real call: denied", run(bash('cat <<< "hi"\ngh pr create --fill')), True)
check("here-string with a heredoc after it: the heredoc is still stripped",
      run(bash("cat <<< hi; cat <<'EOF'\ngh pr create --fill\nEOF")), False)
check("CRLF continuation: not a separator, still this command's",
      run(bash("gh pr create -t x \\\r\n --web")), False)

print("a real gh pr create whose body mentions the commands: judged on its own body")
mention = "\nRun `gh pr create` or\ngh pr create --fill\ngh api repos/o/r/pulls -f title=x\nto reproduce.\n"
check("--web with a mention in a quoted body: allowed (the browser has the body)",
      run(bash("gh pr create --web --title x --body 'Notes:" + mention + "'")), False)
check("guide plus mentions of both commands: allowed",
      run(bash("gh pr create --title x --body '" + GOOD + mention + "'")), False)
check("no guide, mentions of both commands: denied",
      run(bash("gh pr create --title x --body 'Summary" + mention + "'")), True, "`## Review guide` heading")
check("gh api with a guide and mentions: allowed",
      run(bash("gh api repos/o/r/pulls -f title=x -f body='" + GOOD + mention + "'")), False)
check("gh api without a guide, mentions: denied",
      run(bash("gh api repos/o/r/pulls -f title=x -f body='Summary" + mention + "'")), True)
check("body mention can't borrow a good body-file check",
      run(bash("gh pr create --title x --body 'Summary" + mention + "'", None)), True)
heredoc_mention = ("gh pr create --title x --body \"$(cat <<'EOF'\n" + GOOD + "gh pr create --fill\n"
                   "gh api repos/o/r/pulls -f title=x\nEOF\n)\"")
check("heredoc body with a guide and mentions: allowed", run(bash(heredoc_mention)), False)

print("a copy of the hook with no plugin root above it fails open")
with tempfile.TemporaryDirectory() as d:
    deep = os.path.join(d, "a", "b", "c")
    os.makedirs(deep)
    lone = os.path.join(deep, "pr_body_guard.py")
    with open(GUARD) as src, open(lone, "w") as dst:
        dst.write(src.read())
    r = subprocess.run([sys.executable, "-I", lone], input=json.dumps(bash("gh pr create --fill")),
                       capture_output=True, text=True)
    check("no pr_create.py: silent, exit 0",
          None if r.returncode == 0 and not r.stdout.strip() else (r.returncode, r.stdout, r.stderr), False)

print("gh api")
check("POST to pulls with guide: allowed",
      run(bash(f"gh api -X POST repos/o/r/pulls -f title=x -f head=b -f base=main -f body='{GOOD}'")), False)
check("fields to pulls without guide: denied",
      run(bash("gh api repos/o/r/pulls -f title=x -f head=b -f base=main -f body='Summary'")), True)
check("GET pulls: ignored", run(bash("gh api 'repos/o/r/pulls?state=open' --jq length")), False)
check("-X GET with fields: ignored", run(bash("gh api -X GET repos/o/r/pulls -f state=open")), False)
check("PATCH a PR: ignored", run(bash("gh api -X PATCH repos/o/r/pulls/12 -f body=x")), False)
check("comment on a PR: ignored", run(bash("gh api repos/o/r/pulls/12/comments -f body=x")), False)
with tempfile.TemporaryDirectory() as d:
    open(os.path.join(d, "pr.json"), "w").write(json.dumps({"title": "x", "body": GOOD}))
    check("--input JSON with guide: allowed", run(bash("gh api repos/o/r/pulls --input pr.json", d)), False)
    open(os.path.join(d, "b.md"), "w").write(GOOD)
    check("-F body=@file with guide: allowed", run(bash("gh api repos/o/r/pulls -f title=x -F body=@b.md", d)), False)

print("MCP")
mcp = {"tool_name": "mcp__github__create_pull_request", "tool_input": {"owner": "o", "repo": "r", "body": GOOD}, "cwd": NOWHERE}
check("create_pull_request with guide: allowed", run(mcp), False)
check("create_pull_request without: denied",
      run({"tool_name": "mcp__github__create_pull_request", "tool_input": {"body": "## Summary"}}), True)
check("plugin-namespaced server: denied too",
      run({"tool_name": "mcp__plugin_engineering_github__create_pull_request", "tool_input": {}}), True)
check("update_pull_request: ignored", run({"tool_name": "mcp__github__update_pull_request", "tool_input": {}}), False)

print("before and after")
def mcp_body(body):
    return {"tool_name": "mcp__github__create_pull_request", "tool_input": {"body": body}, "cwd": NOWHERE}
check("[check] without the section: denied, names it", run(mcp_body(NO_BA.format(tier="[check]"))), True,
      "`## Before and after` section")
check("[study] with a risk tag, without it: denied", run(mcp_body(NO_BA.format(tier="[study] [security]"))), True,
      "`## Before and after` section")
check("[skim] without it: allowed", run(mcp_body(NO_BA.format(tier="[skim]"))), False)
check("[skip] without it: allowed", run(mcp_body(NO_BA.format(tier="[skip]"))), False)
check("[check] with `None: <reason>` under the heading: allowed",
      run(mcp_body(NO_BA.format(tier="[check]") + "\n## Before and after\n\nNone: behavior preserved.\n")), False)
check("a deeper heading level counts", run(mcp_body(NO_BA.format(tier="[check]") + "\n### Before and after\n")), False)
check("the words in prose, no heading: denied",
      run(mcp_body(NO_BA.format(tier="[check]") + "\nBefore and after: see the diff.\n")), True)
check("[check] named only in the reading order of a [skim] PR: allowed",
      run(mcp_body(NO_BA.format(tier="[skim]") + "\n1. [check] `a.go`\n")), False)
check("[skim] whose reason names [check]: allowed",
      run(mcp_body("## Review guide\n\nReview tier: [skim], because the [check] areas moved to another PR.\n")), False)
check("[skim] that quotes `Review tier: [check]` further down: allowed",
      run(mcp_body(NO_BA.format(tier="[skim]") + "\nThe template's line reads `Review tier: [check], because <reason>.`\n")), False)
check("an untagged mention of the tier line before a [check] one: still denied",
      run(mcp_body("The `Review tier:` line is below.\n\n" + NO_BA.format(tier="[check]"))), True,
      "`## Before and after` section")
check("[skim] with `Review tier: [check]` quoted in a sentence above its own line: allowed",
      run(mcp_body("The old template said `Review tier: [check]`.\n\n" + NO_BA.format(tier="[skim]"))), False)
check("[check] with `Review tier: [skim]` quoted in a sentence above its own line: denied",
      run(mcp_body("The old template said `Review tier: [skim]`.\n\n" + NO_BA.format(tier="[check]"))), True,
      "`## Before and after` section")
check("the heading only quoted in a sentence: denied",
      run(mcp_body(NO_BA.format(tier="[check]") + "\nThis skips the `## Before and after` section.\n")), True)
with tempfile.TemporaryDirectory() as d:
    skim = NO_BA.format(tier="[skim]") + "\n1. [skim] `a.md`: the [check] PRs in range are listed\n"
    open(os.path.join(d, "skim.json"), "w").write(json.dumps({"title": "x", "body": skim}))
    check("--input JSON, [skim] naming [check] later: allowed", run(bash("gh api repos/o/r/pulls --input skim.json", d)), False)
    open(os.path.join(d, "deep.json"), "w").write(json.dumps({"title": "x", "body": NO_BA.format(tier="[check]")}))
    check("--input JSON, [check] without it: denied", run(bash("gh api repos/o/r/pulls --input deep.json", d)), True,
          "`## Before and after` section")
    open(os.path.join(d, "good.json"), "w").write(json.dumps({"title": "x", "body": GOOD}))
    check("--input JSON, [check] with the heading: allowed", run(bash("gh api repos/o/r/pulls --input good.json", d)), False)
check("gh api, [study] without it: denied",
      run(bash("gh api repos/o/r/pulls -f title=x -f head=b -f base=main -f body='" + NO_BA.format(tier="[study]") + "'")),
      True, "`## Before and after` section")
got = run(mcp_body("## Summary"))
check("no guide and no tier: denied for those", got, True, "`Review tier:` line")
check("...and the section isn't asked for", None if got and "`## Before and after` section" not in got else got, False)

print("HTML comments")
check("Review guide only inside a comment: denied",
      run(mcp_body("<!--\n## Review guide\nReview tier: [skim]\n-->\nToday x.\n")), True, "`## Review guide`")
check("a comment beside the guide: allowed", run(mcp_body("<!-- guidance -->\n" + GOOD)), False)
check("an unclosed `<!--` in inline code: allowed", run(mcp_body("After an unclosed `<!--`, x.\n\n" + GOOD)), False)
check("an unclosed <!-- in a fence: allowed", run(mcp_body("```\n<!-- x\n```\n" + GOOD)), False)
check("an unclosed <!-- mid-line: allowed", run(mcp_body("Use <!-- to hide notes.\n" + GOOD)), False)
check("an unclosed <!-- starting a line: denied", run(mcp_body("<!-- x\n" + GOOD)), True, "`## Review guide`")

print("trade-off")
NO_TRADE = GOOD.replace("Trade-off: none found; output unchanged.\n", "")
check("[check] without a Trade-off line: denied, names it", run(mcp_body(NO_TRADE)), True, "`Trade-off:` line")
check("[study] without it: denied", run(mcp_body(NO_TRADE.replace("[check]", "[study]"))), True, "`Trade-off:` line")
check("[skim] without it: allowed", run(mcp_body(NO_TRADE.replace("[check]", "[skim]"))), False)
check("`Tradeoff:` spelling: allowed", run(mcp_body(NO_TRADE + "Tradeoff: none found.\n")), False)
check("`Trade-offs:` plural: allowed", run(mcp_body(NO_TRADE + "Trade-offs: none found.\n")), False)
check("as a list item: allowed", run(mcp_body(NO_TRADE + "- Trade-off: memory up 2 MB.\n")), False)
check("the word only in prose: denied",
      run(mcp_body(NO_TRADE + "No trade-off: none that we know of.\n")), True, "`Trade-off:` line")
got = run(mcp_body(NO_BA.format(tier="[check]").replace("Trade-off: none found.\n", "")))
check("missing both: names both", got, True, "`Trade-off:` line")
check("...and the section", got, True, "`## Before and after` section")

print("a [study] or [check] PR that changes what a person looks at")


def sh(cwd, *args):
    subprocess.run(args, cwd=cwd, check=True, capture_output=True,
                   env={**os.environ, "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1",
                        "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.com",
                        "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.com"})


with tempfile.TemporaryDirectory() as d:
    sh(d, "git", "init", "-q", "-b", "main")
    sh(d, "git", "remote", "add", "origin", "https://github.com/o/r.git")
    os.makedirs(os.path.join(d, "app", "UI"))
    os.makedirs(os.path.join(d, "AppTests", "UI"))
    os.makedirs(os.path.join(d, "tools", "templates"))
    open(os.path.join(d, "app", "core.swift"), "w").write("x\n")
    sh(d, "git", "add", "-A")
    sh(d, "git", "commit", "-qm", "base")
    sh(d, "git", "update-ref", "refs/remotes/origin/main", "HEAD")
    sh(d, "git", "switch", "-qc", "feature")
    open(os.path.join(d, "AppTests", "UI", "OnboardingTests.swift"), "w").write("x\n")
    open(os.path.join(d, "app", "core.swift"), "w").write("y\n")
    open(os.path.join(d, "tools", "templates", "release.yml"), "w").write("x\n")
    sh(d, "git", "commit", "-qam", "tests and core")
    sh(d, "git", "add", "-A")
    sh(d, "git", "commit", "-qm", "test file")
    pr = "gh pr create -t x --body '{}'"
    check("no visual path, table only: allowed", run(bash(pr.format(GOOD), d)), False)
    open(os.path.join(d, "app", "UI", "Onboarding.swift"), "w").write("x\n")
    sh(d, "git", "add", "-A")
    sh(d, "git", "commit", "-qm", "screen")
    check("UI path, table only: denied, names the path", run(bash(pr.format(GOOD), d)), True, "app/UI/Onboarding.swift")
    check("UI path with <img>: allowed", run(bash(pr.format(GOOD + '<img src="x.png" alt="Before and after">\n'), d)), False)
    check("UI path with ![](...): allowed", run(bash(pr.format(GOOD + "![Before and after](x.png)\n"), d)), False)
    check("UI path with Images: <link>: allowed", run(bash(pr.format(GOOD + "Images: https://claude.ai/x\n"), d)), False)
    check("UI path with not rendered: allowed", run(bash(pr.format(GOOD + "- not rendered: no Aqua session\n"), d)), False)
    check("UI path, <img> only inside a comment: denied",
          run(bash(pr.format(GOOD + '<!--\n<img src="x.png" alt="Before and after">\n-->\n'), d)), True,
          "app/UI/Onboarding.swift")
    check("UI path, <img> after an unclosed comment: denied",
          run(bash(pr.format(GOOD + '<!-- note\n<img src="x.png">\n'), d)), True, "app/UI/Onboarding.swift")
    check("UI path, the template's placeholder image line only: denied",
          run(bash(pr.format(GOOD + '<a href="x"><img src="https://github.com/<owner>/<repo>/raw/<sha>/a.png"></a>\n'), d)),
          True, "app/UI/Onboarding.swift")
    check("UI path, not rendered only quoted in prose: denied",
          run(bash(pr.format(GOOD + "The standard asks for `not rendered: <why>`.\n"), d)), True, "app/UI/Onboarding.swift")
    check("UI path, [skim]: allowed", run(bash(pr.format(GOOD.replace("[check]", "[skim]")), d)), False)
    check("--base names a ref that isn't there: fails open", run(bash(pr.format(GOOD) + " --base nope", d)), False)
    check("--repo names another repo: fails open", run(bash(pr.format(GOOD) + " --repo x/y", d)), False)
    check("--repo names this one: denied", run(bash(pr.format(GOOD) + " -R O/R", d)), True, "app/UI/Onboarding.swift")
    check("fork head: fails open", run(bash(pr.format(GOOD) + " --head someone:feature", d)), False)
    check("gh api to this repo: denied",
          run(bash("gh api repos/o/r/pulls -f head=feature -f base=main -f body='" + GOOD + "'", d)), True,
          "app/UI/Onboarding.swift")
    mcp = {"tool_name": "mcp__github__create_pull_request", "cwd": d,
           "tool_input": {"owner": "o", "repo": "r", "base": "main", "head": "feature", "body": GOOD}}
    check("MCP to this repo: denied", run(mcp), True, "app/UI/Onboarding.swift")
    check("MCP to another repo: fails open", run({**mcp, "tool_input": {**mcp["tool_input"], "repo": "s"}}), False)
    sh(d, "git", "remote", "set-url", "origin", "https://gitlab.com/o/r.git")
    check("origin isn't GitHub: fails open", run(bash(pr.format(GOOD), d)), False)

print("off switch and failing open")
check("PERSONAL_REVIEW_GUIDE=0: allowed", run(bash("gh pr create --fill"), {"PERSONAL_REVIEW_GUIDE": "0"}), False)
check("other tools: ignored", run({"tool_name": "Read", "tool_input": {"file_path": "x"}}), False)
check("input that isn't JSON: silent", run(None, raw="not json"), False)
check("no command: silent", run({"tool_name": "Bash", "tool_input": {}}), False)

if failures:
    print(f"{failures} pr_body_guard test(s) failed", file=sys.stderr)
    sys.exit(1)
print("all pr_body_guard tests passed")
