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
  backs this up: a turn is blocked at most once, whatever `stop_hook_active` says. The marker is an empty file named
  for the hook's own `session_id` and the `uuid` of the row that opened the turn, in a per-user state directory:
  `personal-title-guard-<uid>` under the system temp directory (which follows `TMPDIR` and is `/tmp` where that is
  unset), or `PERSONAL_TITLE_GUARD_DIR`. The directory is made 0700 and used only when it is a real directory (not a
  symlink) owned by this user and not writable by group or others, since on a shared host another user can pre-create
  a name in `/tmp`; the marker is created with `O_EXCL` and `O_NOFOLLOW`, and markers older than a week are pruned
  when a new one is made (only names of the marker's own shape on empty regular files, so other files in a
  `PERSONAL_TITLE_GUARD_DIR` stay). A state directory that fails those checks allows the stop, and the hook writes
  one line to stderr naming the directory and the check it failed (once per run), since that turns the guard off.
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
make), so it is derived from the transcript, whichever of these is latest: the `title` of a `set_session_title` call
that didn't come back as an error and names this session (its `session_id`, compared without a `cse_` or `session_`
prefix, matches `CLAUDE_CODE_REMOTE_SESSION_ID`: a root that renamed a child after its own rename must not read the
child's title as its own; with the variable unset every call counts); the `title` in the result of a `get_session`
call for this session (`{"ccr": {"id": "session_...", "title": ...}}`, which a driver's preflight makes, so a title
the session was started with is known; only where `CLAUDE_CODE_REMOTE_SESSION_ID` is set, to know whose it is); or a
`custom-title` row's `customTitle`. An `ai-title` row's `aiTitle` (the harness's own auto-title, which never carries a
status emoji) counts only when none of those exists. A title set from outside the session (by the parent's
`create_session`, or by the Owner) and never read by a `get_session` is not in the transcript at all: the hook then
treats the title as unknown and the block says to read it with `get_session` before changing it. The `title` input of
a `set_session_title` call and the `get_session` result are what this harness really records (a `tool_use` block, one
row per content block, with a matching `tool_result` row; checked against a real 2.1.337 transcript, whose rows hold no
`custom-title` or `ai-title` row at all, only `atis-latch` and `last-prompt` rows); the `custom-title` and `ai-title`
rows are what other Claude Code versions are known to write and weren't seen in this harness's transcripts, so they are
read tolerantly. A `get_session` result is as old as the call: a rename from outside the session after it (the Owner's, or
the parent's) isn't seen until the next `get_session`, so the hook can block on a rename already done or allow a stop
whose title is wrong.

A walk's question. `personal-walk` ends each item's message with a ❓ line labelled `**Waiting on you:**` and then
the item's position. Other sessions borrow the label for plain questions, so only the two together, a last status line
of the form `❓ **Waiting on you:** 3 of 26 ...`, are expected to sit over a 🚶 title,
so the walk shows at a glance. The title must lead with 🚶 then, and the block asks for it; ❓ in the title doesn't
match. The signal is the line itself, so it works however the walk started (a slash command, the `Skill` tool, a
root's inline check-in) and stops with the walk: the next plain ❓ question (`❓ **Question:**`) or any other state
expects its own emoji. 🚶 is a title emoji only, never a status line's, so a 🚶 title under any other line is a
mismatch and is rewritten like any other.

What it rewrites. Only the leading status emoji (🚶 counts as one in a title): a title `⏳ plover/plan: m6.2 wave 1 [deep]` becomes `🔄 plover/plan: m6.2
wave 1 [deep]`, the rest of the title untouched (personal-plan-orchestrate briefs.md "Titles" gives titles their shape: handle,
what it does, tier last). A title with no leading status emoji gets the emoji and a space in front of it, nothing else
changed.

The hook prints nothing on stdout when it allows a stop and writes no log; stderr carries only the one line about a
rejected state directory. It reads stdin and writes stdout as UTF-8 bytes
whatever the locale, since the payload and the block carry emoji.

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
import stat
import sys
import tempfile
import time

STATUS = "🔄⏳❓🛑✅🏁"
WALK = "🚶"  # a title's emoji while personal-walk asks a question; never a status line's
TITLE = STATUS + WALK
STATUS_LINE = re.compile(r"^[ \t]*([" + STATUS + r"])️?[ \t]*\*\*")
# the label and the item's position (`3 of 26`): the label alone is borrowed by plain questions
WALK_LINE = re.compile(r"^[ \t]*❓️?[ \t]*\*\*Waiting on you:?\*\*[ \t]*\d+ of \d+\b")
SAFE_CHARS = "A-Za-z0-9_.-"
SAFE = re.compile(f"[^{SAFE_CHARS}]")
MARKER = re.compile(f"[{SAFE_CHARS}]+\\+[{SAFE_CHARS}]+")  # what marker_name makes: SAFE parts joined by `+`
DEFAULT_TOOL = "mcp__claude-code-remote__set_session_title"
MARKER_DAYS = 7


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
    getters = set()  # ids of get_session calls, whose results may carry this session's title
    for row in rows:
        if row.get("type") == "user":
            for b in blocks(row):
                if b.get("type") == "tool_result" and b.get("is_error"):
                    errored.add(b.get("tool_use_id"))
        elif row.get("type") == "assistant":
            for b in blocks(row):
                if b.get("type") == "tool_use" and (b.get("name") or "").endswith("get_session"):
                    getters.add(b.get("id"))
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
        elif kind == "user" and me:
            for b in blocks(row):
                if b.get("type") == "tool_result" and b.get("tool_use_id") in getters and not b.get("is_error"):
                    got = session_title(b.get("content"), me)
                    if got is not None:
                        custom = got
        elif kind == "custom-title" and isinstance(row.get("customTitle"), str):
            custom = row["customTitle"]
        elif kind == "ai-title" and isinstance(row.get("aiTitle"), str):
            auto = row["aiTitle"]
    return (custom if custom is not None else auto), tool, sid, called


def session_title(content, me):
    """The title in a get_session result (`{"ccr": {"id": ..., "title": ...}}`, as a string or text blocks) when it
    is session `me`'s, else None."""
    if isinstance(content, list):
        content = "".join(b.get("text", "") for b in content if isinstance(b, dict) and isinstance(b.get("text"), str))
    try:
        data = json.loads(content) if isinstance(content, str) else None
    except ValueError:
        return None
    if isinstance(data, dict) and isinstance(data.get("ccr"), dict):
        data = data["ccr"]
    if isinstance(data, dict) and bare(data.get("id")) == me and isinstance(data.get("title"), str):
        return data["title"]
    return None


def walk_question(text):
    """Whether the last status line in text is a personal-walk item's question: `❓ **Waiting on you:** 3 of 26 ...`."""
    last = None
    for line in text.splitlines():
        if STATUS_LINE.match(line):
            last = line
    return bool(last and WALK_LINE.match(last))


def leading_emoji(title):
    """The status emoji (or the walk's 🚶) a title starts with, or None."""
    t = (title or "").lstrip().replace("️", "")
    return t[0] if t and t[0] in TITLE else None


def rest_of_title(title):
    """A title without its leading status emoji (and the variation selector and spaces after it), the rest untouched.
    A title that doesn't start with a status emoji comes back whole."""
    t = (title or "").strip()
    if t and t[0] in TITLE:
        t = t[1:].lstrip("️").strip()
    return t


def reason_for(emoji, title, tool, sid, line=None):
    """The block's text. emoji is the title's wanted emoji; line is the status line's, when it differs (a walk's ❓)."""
    call = f'`{tool}` with session_id "{sid}"'
    shown = f"{line}, which a walk's title shows as {emoji}" if line and line != emoji else emoji
    if title is None or not title.strip():
        get = tool.replace("set_session_title", "get_session")
        return (f"personal title guard: this turn's last status line is {shown}, and this session's title isn't in "
                f"the transcript (it was set when the session started, or never). Before stopping, call `{get}` "
                f"with no id for the current title, then call {call} with that title and only its leading status "
                f'emoji changed to {emoji} ("{emoji} <the title as it is>"; put {emoji} and a space in front when '
                f"it has none). If it has no title at all, use {emoji} and a few words naming the work, keeping "
                "any id. Then finish; this hook blocks a turn once.")
    rest = rest_of_title(title)
    new = f"{emoji} {rest}" if rest else f"{emoji} <subject>"
    have = leading_emoji(title)
    return (f"personal title guard: this turn's last status line is {shown}, but the session title is "
            f'"{title.strip()}"' + (f" ({have})" if have else " (no status emoji)") + f". Before stopping, call {call} "
            f'and title "{new}": only the leading emoji changes. Then finish; this hook blocks a turn once.')


def decide(event, state_dir):
    """The reason to block the stop, or None to allow it."""
    if not isinstance(event, dict) or event.get("stop_hook_active") or event.get("permission_mode") == "plan":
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
    line = emoji
    if emoji == "❓" and walk_question(text):
        emoji = WALK
    if leading_emoji(title) == emoji or not target:
        return None
    turn = rows[start].get("uuid") if start >= 0 else ""
    if not mark(state_dir, str(event.get("session_id") or "unknown"), str(turn or "start")):
        return None
    return reason_for(emoji, title, tool or DEFAULT_TOOL, target, line)


def default_state_dir():
    """`PERSONAL_TITLE_GUARD_DIR`, else `personal-title-guard-<uid>` under the system temp directory."""
    d = os.environ.get("PERSONAL_TITLE_GUARD_DIR")
    if d:
        return d
    who = os.getuid() if hasattr(os, "getuid") else os.environ.get("USERNAME", "user")
    return os.path.join(tempfile.gettempdir(), "personal-title-guard-" + SAFE.sub("_", str(who)))


def dir_problem(d):
    """Why d isn't safe to hold markers, or None when it is. d is made 0700 when missing; it must be a real directory
    (not a symlink) owned by this user and not writable by group or others. Another user on a shared host can
    pre-create any name in /tmp. The owner and mode checks are POSIX only: Windows has no os.getuid, ignores the 0700
    and reports every directory as 0777, so the mode check there would turn the guard off for good."""
    try:
        os.makedirs(d, 0o700, exist_ok=True)
        st = os.lstat(d)
    except OSError as e:
        return f"can't be made or read ({e.strerror or e})"
    if stat.S_ISLNK(st.st_mode):
        return "is a symlink"
    if not stat.S_ISDIR(st.st_mode):
        return "isn't a directory"
    if not hasattr(os, "getuid"):
        return None
    if st.st_uid != os.getuid():
        return f"is owned by uid {st.st_uid}, not this user ({os.getuid()})"
    if st.st_mode & 0o022:
        return f"is writable by group or others (mode {stat.S_IMODE(st.st_mode):04o})"
    return None


_warned = False


def warn_rejected(d, problem):
    """One stderr line per hook run: the state directory was rejected, so this stop (and every stop until it is
    fixed) is allowed. Without it the guard would be off with nothing saying why."""
    global _warned
    if _warned:
        return
    _warned = True
    sys.stderr.write(f"personal title guard: state directory {d} {problem}; allowing the stop. Fix or remove it, or "
                     "set PERSONAL_TITLE_GUARD_DIR to a private directory.\n")
    sys.stderr.flush()


def mark(state_dir, session, turn):
    """Create this turn's marker. True when it is new (block the stop); False when the turn was already blocked or
    the state directory isn't safe to write (allow it, saying why on stderr)."""
    problem = dir_problem(state_dir)
    if problem:
        warn_rejected(state_dir, problem)
        return False
    d = state_dir
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
    try:
        fd = os.open(os.path.join(d, marker_name(session, turn)), flags, 0o600)
    except FileExistsError:
        return False
    os.close(fd)
    prune(d)
    return True


def marker_name(session, turn):
    """The marker's file name: the session and turn ids with every character outside SAFE made `_`, joined by `+`."""
    return SAFE.sub("_", session) + "+" + SAFE.sub("_", turn)


def prune(d):
    """Remove markers older than MARKER_DAYS. Best effort. Only what mark() itself writes counts as a marker: a name
    that is two SAFE parts joined by `+` (MARKER), on an empty regular file, not a symlink. `PERSONAL_TITLE_GUARD_DIR`
    can name a directory that holds other files (`report+final.txt`), and those are never touched."""
    cutoff = time.time() - MARKER_DAYS * 86400
    try:
        entries = list(os.scandir(d))
    except OSError:
        return
    for e in entries:
        try:
            if not MARKER.fullmatch(e.name) or not e.is_file(follow_symlinks=False):
                continue
            st = e.stat(follow_symlinks=False)
            if stat.S_ISREG(st.st_mode) and st.st_size == 0 and st.st_mtime < cutoff:
                os.unlink(e.path)
        except OSError:
            continue


def main():
    try:
        if off():
            return
        event = json.loads(sys.stdin.buffer.read().decode("utf-8", errors="replace"))
        reason = decide(event, default_state_dir())
        if reason:
            out = json.dumps({"decision": "block", "reason": reason}, ensure_ascii=False) + "\n"
            sys.stdout.buffer.write(out.encode("utf-8"))
            sys.stdout.buffer.flush()
    except Exception:  # fail open
        return


if __name__ == "__main__":
    main()
