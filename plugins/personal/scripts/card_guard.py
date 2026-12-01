#!/usr/bin/env python3
"""Claude Code PreToolUse hook: a queued card or started session carries a model tier and a model header.

Denies `spawn_task` (a queued session card) and the cloud server's `create_session` (a started session)
when the title has no tier tag, or the prompt has no `Model:` line or no `Preflight:` line
(standards/plan-execution.md "Handing work to another session"). It checks that they are present, nothing
more: which tier is right is the author's call.

A title carries a tier when it holds a bracketed tier token, `[xdeep]`, `[deep]`, `[exec]` or `[fast]`,
anywhere: core.md "Queue sessions" puts it first (`[fast] ...`, `2 after 1 [exec]: ...`), and a driver's wave
title has it mid-title (`Wave 1 of 3 [exec] m1 s1-s3`, plan-execution.md). A header line starts `Model:` or `Preflight:`, leading whitespace allowed.
`create_session`'s prompt is optional: a session with no prompt has no header to check, but its title still
needs a tier. A card's prompt is its whole hand-over, so an empty or missing one fails the header check.

A card's session starts on the current session's model, whatever the work wants; `create_session` takes the
model in its `model` field, which the tier sets. Either way, the tier and the Model line are what let the new
session notice a wrong model and recover before it spends anything.

The header check is skipped for personal-plan-orchestrate's Kickoff prompt, which goes over verbatim with
no header by design (its hook matches a paste against the plan, and its adapter sets the model). It is
recognized the way the orchestrate scripts recognize one: the prompt has a line of its own that is the
mode line, `Run in unattended mode.` or `Run in gated mode.` (orchestrate_gate.py MODE_LINES). The title
check still applies.

`PERSONAL_CARD_GUARD=0` in the harness environment turns it off. Every other call gets no output at once,
and so does any error of this hook's own: it fails open.
"""

import json
import os
import re
import sys

TIER = r"\[(?:xdeep|deep|exec|fast)\]"
TITLE = re.compile(TIER)  # lowercase, as plan_state.py parses tiers
MODEL = re.compile(r"^[ \t]*Model:", re.M)
PREFLIGHT = re.compile(r"^[ \t]*Preflight:", re.M)
KICKOFF = re.compile(r"^[ \t]*Run in (?:unattended|gated) mode\.[ \t]*$", re.M)  # orchestrate_gate.py MODE_LINES


def decide(event):
    """What the card is missing, as a phrase, or None."""
    if os.environ.get("PERSONAL_CARD_GUARD", "").strip().lower() in ("0", "false", "no", "off"):
        return None
    tool = event.get("tool_name", "")
    if tool not in ("mcp__ccd_session__spawn_task", "mcp__claude-code-remote__create_session"):
        return None
    tool_input = event.get("tool_input") or {}
    title = str(tool_input.get("title") or "")
    prompt = tool_input.get("prompt")
    missing = []
    if not TITLE.search(title):
        missing.append("a tier tag in the title (`[fast] ...`, `1 [deep]: ...`, `2 after 1 [exec]: ...`; "
                       "tiers xdeep, deep, exec, fast)")
    # A session started with no prompt (omitted, not empty) has nothing to check; a card's prompt is its whole hand-over.
    has_prompt = tool == "mcp__ccd_session__spawn_task" or prompt is not None
    if has_prompt and not KICKOFF.search(str(prompt or "")):
        for line, rx in (("a `Model:` line", MODEL), ("a `Preflight:` line", PREFLIGHT)):
            if not rx.search(str(prompt or "")):
                missing.append(f"{line} in the prompt's header")
    return " and ".join(missing) or None


def main():
    try:
        missing = decide(json.load(sys.stdin))
    except Exception:  # fail open
        return
    if missing:
        print(f"personal card guard: this card or session is missing {missing}. Add them per "
              "standards/plan-execution.md \"Handing work to another session\". A card starts on this session's "
              "current model, whatever the work wants (create_session takes the tier's model in its `model` "
              "field), so the tier and the Model line are what let the new session catch a wrong model before "
              "it spends anything. A repo or machine that doesn't use them sets "
              "PERSONAL_CARD_GUARD=0 in the harness environment; ask the Owner rather than setting it yourself.",
              file=sys.stderr)
        sys.exit(2)


if __name__ == "__main__":
    main()
