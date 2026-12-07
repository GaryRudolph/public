#!/usr/bin/env python3
"""Tests for scripts/merge_allow.py, run as the hook runs it: JSON on stdin, an allow as JSON on stdout, else silence.

Nothing here runs merge_gate.py: the hook only reads the command text.
"""

import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
HOOK = os.path.join(HERE, "..", "scripts", "merge_allow.py")
ROOT = os.path.realpath(os.path.join(HERE, ".."))
GATE = os.path.join(ROOT, "skills", "personal-plan-orchestrate", "scripts", "merge_gate.py")
failures = 0


def run(event, env_extra=None, raw=None, drop=("PERSONAL_MERGE_ALLOW", "CLAUDE_PLUGIN_ROOT")):
    """(stdout, stderr, exit code)."""
    env = {k: v for k, v in os.environ.items() if k not in drop}
    env.update(env_extra or {})
    r = subprocess.run([sys.executable, "-I", HOOK], input=raw if raw is not None else json.dumps(event),
                       capture_output=True, text=True, env=env)
    return r.stdout, r.stderr, r.returncode


def bash(command, agent_type=None):
    event = {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": "/"}
    if agent_type is not None:
        event.update(agent_id="a1", agent_type=agent_type)
    return event


def merge(path=GATE, repo="owner/repo", pr="12"):
    return f"python3 -I {path} --repo {repo} --pr {pr} --merge"


def check(name, got, want_allow):
    """The hook allowed, or stayed silent; and in no case printed a deny or an ask, or exited non-zero."""
    global failures
    out, err, code = got
    ok = code == 0 and err == ""
    if ok and want_allow:
        parsed = json.loads(out)
        d = parsed["hookSpecificOutput"]
        ok = (len(parsed) == 1 and d["hookEventName"] == "PreToolUse" and d["permissionDecision"] == "allow"
              and bool(d["permissionDecisionReason"]))
    elif ok:
        ok = out == ""
    ok = ok and '"deny"' not in out and '"ask"' not in out
    print(f"  {'ok  ' if ok else 'FAIL'}  {name}" + ("" if ok else f"\n        got: {got!r}"))
    failures += 0 if ok else 1


def allows(name, command, **kw):
    check(name, run(bash(command), **kw), True)


def silent(name, command, **kw):
    check(name, run(bash(command), **kw), False)


with tempfile.TemporaryDirectory() as tmp:
    tmp = os.path.realpath(tmp)
    other_dir = os.path.join(tmp, "elsewhere")
    os.makedirs(other_dir)
    other = os.path.join(other_dir, "merge_gate.py")
    with open(other, "w") as f:
        f.write("print('not the gate')\n")
    decoy = os.path.join(tmp, "decoy.py")
    with open(decoy, "w") as f:
        f.write("print('decoy')\n")
    to_decoy = os.path.join(tmp, "merge_gate_link.py")
    os.symlink(decoy, to_decoy)
    to_gate = os.path.join(tmp, "gate_link.py")
    os.symlink(GATE, to_gate)
    # A second plugin root, with a space in its path, that CLAUDE_PLUGIN_ROOT can name.
    spaced = os.path.join(tmp, "my plugin")
    spaced_scripts = os.path.join(spaced, "skills", "personal-plan-orchestrate", "scripts")
    os.makedirs(spaced_scripts)
    spaced_gate = os.path.join(spaced_scripts, "merge_gate.py")
    with open(spaced_gate, "w") as f:
        f.write("")

    print("the exact form")
    allows("exact form", merge())
    allows("path in double quotes, no $ left", merge(f'"{GATE}"'))
    allows("path in single quotes", merge(f"'{GATE}'"))
    allows("a symlink to the plugin's own gate", merge(to_gate))
    allows("a path with a dot segment that resolves to it",
           merge(os.path.join(ROOT, "scripts", "..", "skills", "personal-plan-orchestrate", "scripts", "merge_gate.py")))
    allows("repo with dots, dashes and underscores", merge(repo="Gary-R.x/pub_lic.y"))
    allows("trailing space", merge() + " ")
    allows("CLAUDE_PLUGIN_ROOT names the plugin", merge(f'"{spaced_gate}"'), env_extra={"CLAUDE_PLUGIN_ROOT": spaced})
    silent("CLAUDE_PLUGIN_ROOT elsewhere: the fallback path no longer matches", merge(),
           env_extra={"CLAUDE_PLUGIN_ROOT": spaced})

    print("paths that aren't the gate")
    silent("a different path to a file named merge_gate.py", merge(other))
    silent("a symlink to another file", merge(to_decoy))
    silent("a relative path", merge(os.path.relpath(GATE, "/")))
    silent("a nonexistent path", merge(os.path.join(tmp, "nope", "merge_gate.py")))
    silent("the gate's directory", merge(os.path.dirname(GATE)))

    print("shape")
    silent("extra word at the end", merge() + " --force")
    silent("extra word before --merge", f"python3 -I {GATE} --repo a/b --pr 1 --x --merge")
    silent("--merge missing", f"python3 -I {GATE} --repo a/b --pr 1")
    silent("a word missing: no --pr", f"python3 -I {GATE} --repo a/b --merge")
    silent("flags reordered", f"python3 -I {GATE} --pr 1 --repo a/b --merge")
    silent("--merge moved first", f"python3 -I {GATE} --merge --repo a/b --pr 1")
    silent("no -I", f"python3 {GATE} --repo a/b --pr 1 --merge")
    silent("not python3", f"python {GATE} -I --repo a/b --pr 1 --merge")
    silent("python3 by path", f"/usr/bin/python3 -I {GATE} --repo a/b --pr 1 --merge")
    silent("an env assignment first", "X=1 " + merge())
    silent("-E instead of -I", f"python3 -E {GATE} --repo a/b --pr 1 --merge")
    silent("--pr 12a", merge(pr="12a"))
    silent("--pr -1", merge(pr="-1"))
    silent("--pr with a superscript digit", merge(pr="²"))
    silent("--pr with a fullwidth digit", merge(pr="１"))
    silent("--repo a/b/c", merge(repo="a/b/c"))
    silent("--repo without owner", merge(repo="repo"))
    silent("--repo with a space inside quotes", merge(repo='"a b/c"'))
    silent("--repo with an empty owner", merge(repo="/b"))
    silent("--repo with an at sign", merge(repo="a@b/c"))

    print("shell syntax, refused anywhere")
    silent("--pr 1; x", merge(pr="1;") + " x")
    silent("semicolon, spaced", merge() + " ; x")
    silent("&&", merge() + " && x")
    silent("single &", merge() + " & x")
    silent("pipe", merge() + " | x")
    silent("or", merge() + " || x")
    silent("redirect out", merge() + " > f")
    silent("redirect in", merge() + " < f")
    silent("herestring", merge() + " <<< x")
    silent('--repo "$(x)"', merge(repo='"$(x)"'))
    silent("--repo $x", merge(repo="$x"))
    silent('--repo "$x"', merge(repo='"$x"'))
    silent("${x} in the pr", merge(pr="${x}"))
    silent("a $ left in the path", merge('"$K/merge_gate.py"'))
    silent("backticks", merge(repo="`x`"))
    silent("backticks in quotes", merge(repo='"`x`"'))
    silent("single-quoted syntax is still refused", merge() + " '; x'")
    silent("a newline", merge() + "\nx")
    silent("a newline before", "x\n" + merge())
    silent("a carriage return", merge() + "\rx")
    silent("a semicolon inside quotes", merge(repo='"a;b/c"'))
    silent("a backslash", merge(repo="a\\b/c"))
    silent("a glob in the path", merge(GATE.replace("merge_gate", "merge_g*")))
    silent("a brace in the repo", merge(repo="{a,b}/c"))
    silent("a tilde path", merge("~/merge_gate.py"))
    silent("a comment", merge() + " #x")
    silent("a NUL byte", merge() + "\x00")

    print("shell syntax only SYNTAX refuses: in an absolute double-quoted path, before /../merge_gate.py")
    # realpath drops `<dir>/..` by text, so the path still resolves to the gate and shlex keeps the quoted word whole:
    # only the SYNTAX check stops these, and bash would run `$(id)` or a backtick. The control shows the dotted form
    # alone is allowed, so each silent case below fails if its class leaves SYNTAX (`${HOME}` also needs the braces
    # gone). A NUL is the one class a later step refuses too: realpath raises on it, and the hook fails to silence.
    scripts = os.path.dirname(GATE)
    via = lambda part: merge(f'"{scripts}/{part}/../merge_gate.py"')
    allows("control: a plain directory before /../merge_gate.py", via("x"))
    for name, part in (("$(id)", "$(id)"), ("${HOME}", "${HOME}"), ("a bare $", "a$b"), ("backticks", "`id`"),
                       ("a semicolon", "a;b"), ("an ampersand", "a&b"), ("a pipe", "a|b"), ("a <", "a<b"),
                       ("a >", "a>b"), ("a backslash", "a\\b"), ("a newline", "a\nb"), ("a carriage return", "a\rb"),
                       ("a *", "a*"), ("a ?", "a?"), ("a [", "a["), ("a ]", "a]"), ("a {", "a{"), ("a }", "a}"),
                       ("a ~", "~a"), ("a #", "a#b"), ("a !", "a!b")):
        silent(f"{name} in the quoted path", via(part))

    print("other input")
    silent("an empty command", "")
    silent("a blank command", "   ")
    check("no command key", run({"tool_name": "Bash", "tool_input": {}}), False)
    check("no tool_input", run({"tool_name": "Bash"}), False)
    check("a null tool_input", run({"tool_name": "Bash", "tool_input": None}), False)
    check("a non-string command", run({"tool_name": "Bash", "tool_input": {"command": ["python3"]}}), False)
    check("a non-Bash tool", run({"tool_name": "Write", "tool_input": {"command": merge()}}), False)
    check("an MCP tool", run({"tool_name": "mcp__x__bash", "tool_input": {"command": merge()}}), False)
    check("no tool_name", run({"tool_input": {"command": merge()}}), False)
    check("invalid JSON", run(None, raw="{not json"), False)
    check("empty stdin", run(None, raw=""), False)
    check("a JSON list", run(None, raw="[1]"), False)
    check("a JSON null", run(None, raw="null"), False)
    check("a bare string", run(None, raw='"x"'), False)

    print("subagents never get the allow")
    for agent in ("personal:plan-worker", "orch-spike:plan-worker", "Explore", "general-purpose", "x"):
        check(f"agent_type {agent!r}", run(bash(merge(), agent)), False)
    check("an empty agent_type is the root", run(bash(merge(), "")), True)
    check("a null agent_type is the root", run({**bash(merge()), "agent_type": None}), True)
    check("no agent_type still allows the exact form", run(bash(merge())), True)

    print("off switch")
    for value in ("0", "false", "off", "no", " 0 "):
        check(f"PERSONAL_MERGE_ALLOW={value!r}", run(bash(merge()), env_extra={"PERSONAL_MERGE_ALLOW": value}), False)
    check("PERSONAL_MERGE_ALLOW=1 leaves it on", run(bash(merge()), env_extra={"PERSONAL_MERGE_ALLOW": "1"}), True)

if failures:
    print(f"{failures} merge_allow test(s) failed", file=sys.stderr)
    sys.exit(1)
print("all merge_allow tests passed")
