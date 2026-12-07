#!/usr/bin/env python3
"""Claude Code Stop hook: keep a session's title on its status.

core.md "Say where a session stands" has every session whose harness can rename it carry its status emoji in its
title, changed with every status line. The rule is long and gets skipped under a long task (spec deviation 19), so this
hook checks it at the moment the turn would end, for every session, root or not.

What it compares. The turn's last status line: a line in the turn's last assistant message that starts with one of
🔄 ⏳ ❓ 🛑 ✅ 🏁 and then a bold state (`🔄 **working** ...`). Against the session title's leading emoji. When they
differ, or no title was ever set, it blocks the stop once, with the exact `set_session_title` call to make
(`{"decision": "block", "reason": ...}` on stdout, exit 0, which feeds the reason back to the agent as its next
instruction). Otherwise it prints nothing.

Where it does nothing (allows the stop):
- `PERSONAL_TITLE_GUARD=0` (or false, no, off) in the harness environment.
- `stop_hook_active` is true in the input: the stop already follows a hook's block, so never loop. A per-turn marker
  backs this up: a turn is blocked at most once, whatever `stop_hook_active` says. The marker is a file under the
  system temp directory (`PERSONAL_TITLE_GUARD_DIR` moves it), keyed by the hook's own `session_id` and the `uuid` of
  the row that opened the turn.
- `permission_mode` is `plan` in the input: core.md leaves the title alone in plan mode.
- The session can't be renamed (below).
- The turn has no status line: a wake that changed nothing gets one sentence and no line, so there is nothing to match.
- Anything the hook can't read: no or bad JSON on stdin, no readable transcript. It fails open: a stale title is a
  nuisance, a hook that traps a session is worse.

Where the session can be renamed. The Stop input and the transcript don't list the tools a session holds, so the
hook infers it from two things, either of which is enough: `CLAUDE_CODE_REMOTE_SESSION_ID` is set (a Claude Code
cloud session, where the `claude-code-remote` MCP server's `set_session_title` exists), or the transcript holds a
`set_session_title` call (from any MCP server) that didn't error, which is the session showing it has the tool. The
local CLI and desktop, with neither, are left alone: they skip the emoji prefix and let the status line carry the
state, as core.md says. The call named in the block is `mcp__claude-code-remote__set_session_title` (the server of
the last such call, if the transcript has one) with this session's id: `session_<id>` from
`CLAUDE_CODE_REMOTE_SESSION_ID` (`cse_<id>` there, the same id), else the `session_id` of that last call.

The current title. Nothing in the Stop input or the environment gives it (`get_session` is a tool call the hook can't
make), so it is derived from the transcript, newest first: the `title` of the last `set_session_title` call that didn't
come back as an error and names this session (its `session_id`, compared without a `cse_` or `session_` prefix, matches
`CLAUDE_CODE_REMOTE_SESSION_ID`: a root that renamed a child after its own rename must not read the child's title as
its own; with the variable unset every call counts), or a `custom-title` row's `customTitle` if one is later. An
`ai-title` row's `aiTitle` (the harness's own auto-title, which never carries a status emoji) counts only when neither
of those exists. The `title`
input of a `set_session_title` call is what this harness really records (a `tool_use` block, one row per content
block, with a matching `tool_result` row); the `custom-title` and `ai-title` rows are what other Claude Code
versions are known to write and weren't seen in this harness's transcripts, so they are read tolerantly.

What the transcript looks like, since the hook reads it directly: one JSON object per line; each content block of an
assistant message is its own `type: "assistant"` row (rows of one message share `message.id`); a `tool_use` block has
`name` and `input`, and its answer is a later `type: "user"` row whose content is a `tool_result` block with the same
`tool_use_id` (and `is_error`). A turn opens at the last `type: "user"` row that isn't only tool results, and isn't a
`isMeta` row without an `origin` (a skill or reminder injected mid-turn); wakes, peer messages and task notifications
arrive as user rows with an `origin`, and open a turn. Rows with `isSidechain` true (subagents) are ignored. When the
Stop input carries `last_assistant_message`, that is the message the status line is read from, since the transcript
can lag the stop; otherwise it is the text blocks of the transcript's last assistant message.
"""

import json
import os
import re
import sys
import tempfile
import unicodedata
from pathlib import Path

STATUS = "🔄⏳❓🛑✅🏁"
STATUS_LINE = re.compile(r"^[ \t]*([" + STATUS + r"])️?[ \t]*\*\*")
SAFE = re.compile(r"[^A-Za-z0-9_.-]")
DEFAULT_TOOL = "mcp__claude-code-remote__set_session_title"


def off():
    return os.environ.get("PERSONAL_TITLE_GUARD", "").strip().lower() in ("0", "false", "no", "off")


def bare(session_id):
    """A session id without its `cse_` or `session_` prefix."""
    s = str(session_id or "").strip()
    for prefix in ("cse_", "session_"):
        if s.startswith(prefix):
            return s[len(prefix):]
    return s


def read_rows(path):
    """The transcript's rows, main thread only. Lines that aren't JSON objects are skipped. Raises if unreadable."""
    rows = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            try:
                row = json.loads(line)
            except ValueError:
                continue
            if isinstance(row, dict) and not row.get("isSidechain"):
                rows.append(row)
    return rows


def blocks(row):
    """A row's content as a list of block dicts (a bare string is one text block)."""
    content = (row.get("message") or {}).get("content")
    if isinstance(content, str):
        return [{"type": "text", "text": content}]
    return [b for b in content or [] if isinstance(b, dict)]


def opens_turn(row):
    """Whether a user row starts a turn: a prompt, wake or message, not a tool result or an injected reminder."""
    if row.get("type") != "user":
        return False
    kinds = {b.get("type") for b in blocks(row)}
    if not kinds or "tool_result" in kinds:
        return False
    return not row.get("isMeta") or bool(row.get("origin"))


def turn_start(rows):
    """Index of the row that opened the last turn, or -1."""
    for i in range(len(rows) - 1, -1, -1):
        if opens_turn(rows[i]):
            return i
    return -1


def last_assistant_text(rows, start):
    """The text of the turn's last assistant message: its text blocks, in order."""
    last_id = None
    parts = []
    for row in rows[start + 1:]:
        if row.get("type") != "assistant":
            continue
        mid = (row.get("message") or {}).get("id") or row.get("uuid")
        if mid != last_id:
            last_id, parts = mid, []
        parts += [b.get("text", "") for b in blocks(row) if b.get("type") == "text"]
    return "\n".join(p for p in parts if isinstance(p, str))


def status_emoji(text):
    """The emoji of the last status line in text, or None."""
    found = None
    for line in text.splitlines():
        m = STATUS_LINE.match(line)
        if m:
            found = m.group(1)
    return found


def titles(rows, me=""):
    """(title or None, tool name, session id of the last good rename call, whether a good call exists). When me (this
    session's bare id) is set, only a call naming this session counts: a root that retitles a child after its own
    rename would otherwise read the child's title as its own. With me empty, every call counts."""
    errored = set()
    for row in rows:
        if row.get("type") == "user":
            for b in blocks(row):
                if b.get("type") == "tool_result" and b.get("is_error"):
                    errored.add(b.get("tool_use_id"))
    custom = auto = None
    tool = sid = None
    called = False
    for row in rows:
        kind = row.get("type")
        if kind == "assistant":
            for b in blocks(row):
                name = b.get("name") or ""
                if b.get("type") == "tool_use" and name.endswith("set_session_title") and b.get("id") not in errored:
                    inp = b.get("input") if isinstance(b.get("input"), dict) else {}
                    if me and bare(inp.get("session_id")) != me:
                        continue
                    called, tool, sid = True, name, inp.get("session_id") or sid
                    if isinstance(inp.get("title"), str):
                        custom = inp["title"]
        elif kind == "custom-title" and isinstance(row.get("customTitle"), str):
            custom = row["customTitle"]
        elif kind == "ai-title" and isinstance(row.get("aiTitle"), str):
            auto = row["aiTitle"]
    return (custom if custom is not None else auto), tool, sid, called


def leading_emoji(title):
    """The status emoji a title starts with, or None."""
    t = (title or "").lstrip().replace("️", "")
    return t[0] if t and t[0] in STATUS else None


def subject(title):
    """A title without its leading emoji."""
    t = (title or "").strip()
    while t and (unicodedata.category(t[0]) in ("So", "Sk", "Mn", "Cf") or t[0].isspace()):
        t = t[1:]
    return t.strip()


def reason_for(emoji, title, tool, sid):
    call = f'`{tool}` with session_id "{sid}"'
    if title is None or not title.strip():
        return (f"personal title guard: this turn's last status line is {emoji}, and this session has no title set. "
                f"Before stopping, call {call} and a title that starts with {emoji} and names the work in a few "
                f'words (keep any id; "{emoji} <subject>"). Then finish; this hook blocks a turn once.')
    rest = subject(title)
    new = f"{emoji} {rest}" if rest else f"{emoji} <subject>"
    have = leading_emoji(title)
    return (f"personal title guard: this turn's last status line is {emoji}, but the session title is "
            f'"{title.strip()}"' + (f" ({have})" if have else " (no status emoji)") + f". Before stopping, call {call} "
            f'and title "{new}". Then finish; this hook blocks a turn once.')


def decide(event, state_dir):
    """The reason to block the stop, or None to allow it."""
    if off() or not isinstance(event, dict):
        return None
    if event.get("stop_hook_active") or event.get("permission_mode") == "plan":
        return None
    path = event.get("transcript_path")
    if not path:
        return None
    rows = read_rows(path)
    start = turn_start(rows)
    msg = event.get("last_assistant_message")
    text = msg if isinstance(msg, str) and msg.strip() else last_assistant_text(rows, start)
    emoji = status_emoji(text)
    if not emoji:
        return None
    remote = bare(os.environ.get("CLAUDE_CODE_REMOTE_SESSION_ID"))
    title, tool, sid, called = titles(rows, remote)
    if not remote and not called:
        return None
    target = f"session_{remote}" if remote else sid
    if leading_emoji(title) == emoji or not target:
        return None
    turn = rows[start].get("uuid") if start >= 0 else ""
    marker = Path(state_dir) / SAFE.sub("_", str(event.get("session_id") or "unknown")) / SAFE.sub("_", str(turn or "start"))
    if marker.exists():
        return None
    marker.parent.mkdir(parents=True, exist_ok=True)
    marker.touch()
    return reason_for(emoji, title, tool or DEFAULT_TOOL, target)


def main():
    try:
        state_dir = os.environ.get("PERSONAL_TITLE_GUARD_DIR") or os.path.join(
            tempfile.gettempdir(), "personal-title-guard")
        reason = decide(json.load(sys.stdin), state_dir)
        if reason:
            print(json.dumps({"decision": "block", "reason": reason}, ensure_ascii=False))
    except Exception:  # fail open
        return


if __name__ == "__main__":
    main()
