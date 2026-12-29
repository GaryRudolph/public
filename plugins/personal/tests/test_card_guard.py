#!/usr/bin/env python3
"""Tests for scripts/card_guard.py, run as the hook runs it: JSON on stdin, exit 2 and a reason on stderr to deny."""

import json
import os
import subprocess
import sys

GUARD = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts", "card_guard.py")
SPAWN = "mcp__ccd_session__spawn_task"
CREATE = "mcp__claude-code-remote__create_session"
TITLE = "Confirm or retract the weekend wave-boundary divergence"
BODY = "In lolay/nowline, tests/break-stress.nowline (header comment, lines 7 to 9) says: ...\n"
HEADER = ("Repos: lolay/nowline (primary)\nModel: claude-opus-5-6 (/model opus), effort high (/effort high)\n"
          "Branch: work on your assigned branch\nPreflight: before anything else, check the model.\n\n")
failures = 0


def run(event, env_extra=None, raw=None):
    env = {k: v for k, v in os.environ.items() if k != "PERSONAL_CARD_GUARD"}
    env.update(env_extra or {})
    r = subprocess.run([sys.executable, "-I", GUARD], input=raw if raw is not None else json.dumps(event),
                       capture_output=True, text=True, env=env)
    if r.returncode == 0:
        return None
    return r.stderr if r.returncode == 2 else f"exit {r.returncode}"


def card(title, prompt=None, tool=SPAWN, tldr="Opus high: confirm the divergence"):
    tool_input = {"title": title}
    if tool == SPAWN and tldr is not None:
        tool_input["tldr"] = tldr
    if prompt is not None:
        tool_input["prompt"] = prompt
    return {"tool_name": tool, "tool_input": tool_input}


def check(name, got, want_deny, contains=(), absent=()):
    global failures
    ok = (got is not None) == want_deny and not (isinstance(got, str) and got.startswith("exit "))
    if ok and got:
        ok = all(c in got for c in contains) and not any(a in got for a in absent)
    print(f"  {'ok  ' if ok else 'FAIL'}  {name}" + ("" if ok else f": got {got!r}"))
    if not ok:
        failures += 1


print("denied")
check("real failing card: both reasons", run(card(TITLE, BODY)), True,
      ("tier tag", "`Model:` line", "`Preflight:` line", "Header, preflight and model", "Handing work to another session", "current model"))
check("tier in the title, no header: denied for the header only", run(card("[deep] " + TITLE, BODY)), True,
      ("`Model:` line", "`Preflight:` line"), ("tier tag",))
check("header but no tier: denied for the title only", run(card(TITLE, HEADER + BODY)), True,
      ("tier tag",), ("`Model:`", "`Preflight:`"))
check("missing Preflight only", run(card("[deep] " + TITLE, HEADER.replace("Preflight:", "Note:") + BODY)), True,
      ("`Preflight:` line",), ("`Model:`", "tier tag"))
check("missing Model only", run(card("[deep] " + TITLE, HEADER.replace("Model:", "Engine:") + BODY)), True,
      ("`Model:` line",), ("`Preflight:`",))
check("create_session, no tier, no prompt: denied", run(card(TITLE, None, CREATE)), True, ("tier tag",))
check("unknown tier: denied", run(card("[turbo] " + TITLE, HEADER + BODY)), True, ("tier tag",))
check("Model: mid-line is not a header line", run(card("[deep] x", "see Model: foo and Preflight: bar\n")), True)

check("card tldr with no model: denied", run(card("[deep] " + TITLE, HEADER + BODY, tldr="confirm it")), True,
      ("`tldr`", "Options"), ("tier tag", "`Model:`"))
check("card with no tldr: denied", run(card("[deep] " + TITLE, HEADER + BODY, tldr=None)), True, ("`tldr`",))
check("model as part of a word is not a model", run(card("[deep] x", HEADER + BODY, tldr="haikus about opusculum")), True,
      ("`tldr`",))
check("model named only later: denied", run(card("[deep] x", HEADER + BODY, tldr="confirm opus later")), True, ("`tldr`",))
check("model with no effort: denied", run(card("[deep] x", HEADER + BODY, tldr="Opus: confirm it")), True, ("`tldr`",))
check("model glued to a word: denied", run(card("[deep] x", HEADER + BODY, tldr="Opusly high: x")), True, ("`tldr`",))

print("allowed")
check("tldr with a full model id", run(card("[exec] x", HEADER + BODY, tldr="claude-sonnet-5-6 high: x")), False)
check("tldr model in any case", run(card("[fast] x", HEADER + BODY, tldr="HAIKU medium: x")), False)
check("tldr with xhigh", run(card("[xdeep] x", HEADER + BODY, tldr="  Opus xhigh: x")), False)
check("create_session needs no tldr", run(card("[exec] x", HEADER + BODY, CREATE)), False)
check("tier title and header", run(card("[deep] " + TITLE, HEADER + BODY)), False)
check("indented header lines", run(card("[fast] x", "  Model: m\n\tPreflight: p\nrest")), False)
check("numbered title", run(card("2 after 1 [exec]: x", HEADER + BODY)), False)
check("numbered, several deps", run(card("3 after 1, 2 [deep]: x", HEADER + BODY)), False)
check("numbered, no deps", run(card("1 [deep]: Add status column", HEADER + BODY)), False)
check("emoji-prefixed title", run(card("\U0001F504 [deep] " + TITLE, HEADER + BODY)), False)
check("emoji-prefixed numbered title", run(card("✅ 2 after 1 [exec]: x", HEADER + BODY)), False)
check("run root title, trailing tier", run(card("⏳ plover: m6.2 wave 1 [deep]", HEADER + BODY, CREATE)), False)
check("run driver title: emoji, handle/id, trailing tier",
      run(card("\U0001F504 plover/pr8: Run-handle titles and personal-plan-change [exec]", HEADER + BODY, CREATE)), False)
check("run child title with a step id and trailing tier", run(card("🔄 plover/m4.s14: x [xdeep]", HEADER + BODY, CREATE)),
      False)
check("run title with no tier: denied", run(card("🔄 plover/pr8: Run-handle titles", HEADER + BODY, CREATE)), True,
      ("tier tag",), ("`Model:`", "`Preflight:`"))
check("run title with a trailing uppercase tier: denied", run(card("🔄 plover: x [EXEC]", HEADER + BODY, CREATE)), True,
      ("tier tag",))
check("card with an empty prompt", run(card("[exec] " + TITLE, "")), True, ("`Model:`", "`Preflight:`"))
check("card with no prompt", run(card("[exec] " + TITLE, None)), True, ("`Model:`", "`Preflight:`"))
check("create_session with an empty prompt", run(card("[exec] " + TITLE, "", CREATE)), True, ("`Model:`", "`Preflight:`"))
check("uppercase tier is not a tier", run(card("[DEEP] " + TITLE, HEADER + BODY)), True, ("tier tag",))
check("create_session with no prompt, tiered title", run(card("[exec] " + TITLE, None, CREATE)), False)
check("wave title, tier mid-title", run(card("Wave 1 of 3 [exec] m1 s1-s3", HEADER + BODY)), False)
check("orchestrate title", run(card("[deep] Orchestrate plan-x", HEADER + BODY, CREATE)), False)
check("another server's create_session is ignored", run(card(TITLE, None, "mcp__browserbase__create_session")), False)
check("create_session with a header", run(card("[xdeep] " + TITLE, HEADER + BODY, CREATE)), False)
kick = "In lolay/nowline, read specs/handoffs/plan-x.md.\nOn branch x (task branch): commit each step.\nRun in gated mode.\nBegin.\n"
check("a prompt with a mode line gets no header exemption", run(card("1 [deep]: Orchestrate plan x", kick)), True, ("`Model:`", "`Preflight:`"))
check("unrelated tool", run({"tool_name": "Bash", "tool_input": {"command": "ls"}}), False)
check("other session tool", run({"tool_name": "mcp__ccd_session__start_session", "tool_input": {"title": "x"}}), False)

print("off switch and failing open")
check("PERSONAL_CARD_GUARD=0", run(card(TITLE, BODY), {"PERSONAL_CARD_GUARD": "0"}), False)
check("input that isn't JSON", run(None, raw="not json"), False)
check("empty input", run(None, raw=""), False)
check("tool_input not an object", run({"tool_name": SPAWN, "tool_input": "x"}), False)

if failures:
    print(f"{failures} card_guard test(s) failed", file=sys.stderr)
    sys.exit(1)
print("all card_guard tests passed")
