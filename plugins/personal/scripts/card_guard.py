#!/usr/bin/env python3
"""Claude Code PreToolUse hook: a queued card or started session carries a model tier and a model header.

Denies `spawn_task` (a queued session card) and a remote server's `create_session` (a started session)
when the title has no tier tag, or the prompt has no `Model:` line or no `Preflight:` line
(standards/plan-execution.md "Handing work to another session"). It checks that they are present, nothing
more: which tier is right is the author's call.

A title carries a tier when, after an optional leading status emoji or symbol token, it reads
`[tier] ...`, `N [tier]: ...`, or `N after M, K [tier]: ...`, the tier being xdeep, deep, exec or fast
(core.md "Queue sessions"). A header line starts `Model:` or `Preflight:`, leading whitespace allowed.
`create_session`'s prompt is optional: a session with no prompt has no header to check, but its title still
needs a tier.

A new session starts on the current session's model, whatever the work wants. The tier and the Model line
are what let the new session notice a wrong model and recover before it spends anything.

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
# Optional status token (an emoji or symbol: any run of non-ASCII characters), then `[tier]` or
# `N [tier]:` or `N after M, K [tier]:`.
TITLE = re.compile(
    r"^\s*(?:[^\x00-\x7f]+\s+)?"
    rf"(?:{TIER}|\d+(?:\s+after\s+\d+(?:\s*,\s*\d+)*)?\s+{TIER}:)",
    re.I,
)
MODEL = re.compile(r"^[ \t]*Model:", re.M)
PREFLIGHT = re.compile(r"^[ \t]*Preflight:", re.M)
KICKOFF = re.compile(r"^[ \t]*Run in (?:unattended|gated) mode\.[ \t]*$", re.M)  # orchestrate_gate.py MODE_LINES


def decide(event):
    """What the card is missing, as a phrase, or None."""
    if os.environ.get("PERSONAL_CARD_GUARD", "").strip().lower() in ("0", "false", "no", "off"):
        return None
    tool = event.get("tool_name", "")
    if tool != "mcp__ccd_session__spawn_task" and not tool.endswith("__create_session"):
        return None
    tool_input = event.get("tool_input") or {}
    title = str(tool_input.get("title") or "")
    prompt = tool_input.get("prompt")
    missing = []
    if not TITLE.match(title):
        missing.append("a tier tag in the title (`[fast] ...`, `1 [deep]: ...`, `2 after 1 [exec]: ...`; "
                       "tiers xdeep, deep, exec, fast)")
    if prompt and not KICKOFF.search(str(prompt)):
        for line, rx in (("a `Model:` line", MODEL), ("a `Preflight:` line", PREFLIGHT)):
            if not rx.search(str(prompt)):
                missing.append(f"{line} in the prompt's header")
    return " and ".join(missing) or None


def main():
    try:
        missing = decide(json.load(sys.stdin))
    except Exception:  # fail open
        return
    if missing:
        print(f"personal card guard: this card or session is missing {missing}. Add them per "
              "standards/plan-execution.md \"Handing work to another session\". A new session starts on this "
              "session's current model, whatever the work wants, so the tier and the Model line are what let it "
              "catch a wrong model before it spends anything. A repo or machine that doesn't use them sets "
              "PERSONAL_CARD_GUARD=0 in the harness environment; ask the Owner rather than setting it yourself.",
              file=sys.stderr)
        sys.exit(2)


if __name__ == "__main__":
    main()
