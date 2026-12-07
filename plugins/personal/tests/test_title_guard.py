#!/usr/bin/env python3
"""Tests for scripts/title_guard.py, run as the hook runs it: Stop JSON on stdin, a block as JSON on stdout.

The transcripts are written in the shape the harness records (checked against a real Claude Code 2.1 transcript):
one JSON row per line, each assistant content block its own `assistant` row with rows of one message sharing
`message.id`, tool results as `user` rows holding `tool_result` blocks, wakes and peer messages as `user` rows with
an `origin`, and `tools-used`, `attachment` and `system` rows around them.
"""

import itertools
import json
import os
import subprocess
import sys
import tempfile

GUARD = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts", "title_guard.py")
SET = "mcp__claude-code-remote__set_session_title"
ME = "01SELFxxxxxxxxxxxxxxxxxx"
failures = 0
_ids = itertools.count(1)


def uid(prefix):
    return f"{prefix}-{next(_ids):04d}"


def user(text=None, results=(), **extra):
    content = text if text is not None else [
        {"tool_use_id": t, "type": "tool_result", "content": "ok", "is_error": err} for t, err in results]
    return {"parentUuid": None, "isSidechain": False, "type": "user", "message": {"role": "user", "content": content},
            "uuid": uid("u"), "sessionId": "t", **extra}


def assistant(msg, *blocks_):
    """One row per content block, as the harness writes them."""
    return [{"parentUuid": None, "isSidechain": False, "type": "assistant", "uuid": uid("a"), "sessionId": "t",
             "message": {"model": "m", "id": msg, "type": "message", "role": "assistant", "content": [b]}}
            for b in blocks_]


def text(t):
    return {"type": "text", "text": t}


def rename(call_id, title, session=f"session_{ME}", tool=SET):
    return {"type": "tool_use", "id": call_id, "name": tool, "input": {"session_id": session, "title": title},
            "caller": {"type": "direct"}}


def noise():
    return [{"type": "tools-used", "tools": ["Bash"], "sessionId": "t"},
            {"type": "attachment", "attachment": {"type": "hook_success"}, "uuid": uid("x"), "isSidechain": False},
            {"type": "system", "subtype": "stop_hook_summary", "uuid": uid("s"), "isSidechain": False}]


def transcript(*parts):
    rows = []
    for p in parts:
        rows += p if isinstance(p, list) else [p]
    return rows


def run(rows, tmp, event=None, env_extra=None, raw=None, write=True):
    path = os.path.join(tmp, f"t{next(_ids)}.jsonl")
    if write and rows is not None:
        with open(path, "w") as f:
            f.write("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n")
    ev = {"session_id": "hook-1", "transcript_path": path, "cwd": tmp, "permission_mode": "default",
          "hook_event_name": "Stop", "stop_hook_active": False}
    ev.update(event or {})
    env = {k: v for k, v in os.environ.items() if k not in ("PERSONAL_TITLE_GUARD", "CLAUDE_CODE_REMOTE_SESSION_ID")}
    env.update({"PERSONAL_TITLE_GUARD_DIR": os.path.join(tmp, "state"), "CLAUDE_CODE_REMOTE_SESSION_ID": f"cse_{ME}"})
    env.update(env_extra or {})
    r = subprocess.run([sys.executable, "-I", GUARD], input=raw if raw is not None else json.dumps(ev),
                       capture_output=True, text=True, env=env)
    if r.returncode != 0 or r.stderr:
        return f"exit {r.returncode}: {r.stderr}"
    if not r.stdout.strip():
        return None
    out = json.loads(r.stdout)
    return out["reason"] if out.get("decision") == "block" else f"unexpected output {r.stdout!r}"


def check(name, got, want_block, contains=(), absent=()):
    global failures
    ok = (got is not None) == want_block and not (isinstance(got, str) and got.startswith(("exit ", "unexpected")))
    ok = ok and all(c in (got or "") for c in contains) and not any(a in (got or "") for a in absent)
    print(f"  {'ok  ' if ok else 'FAIL'}  {name}" + ("" if ok else f"\n        got: {got!r}"))
    failures += 0 if ok else 1


def turn(title_emoji, status_line, title="m4 title hook"):
    """A turn: a prompt, a retitle to title_emoji (none: no call), and a closing message with status_line."""
    rows = [user("do the work")] + noise()
    if title_emoji:
        rows += assistant("m1", rename("toolu_1", f"{title_emoji} {title}"))
        rows += [user(results=[("toolu_1", False)])]
    rows += assistant("m2", text("Done what I could."))
    rows += assistant("m3", text(f"Notes.\n\n{status_line}"))
    return rows


with tempfile.TemporaryDirectory() as tmp:
    check("match: title and status line agree -> allowed", run(turn("🔄", "🔄 **working** on s2"), tmp), False)
    check("match survives a variation selector in the title",
          run(turn("✅️", "✅ **merge-ready** PR 5"), tmp), False)

    got = run(turn("🔄", "🏁 **done** PR 5 merged"), tmp)
    check("mismatch: blocks, names the call, session and new title", got, True,
          (f"`{SET}`", f'session_id "session_{ME}"', '"🏁 m4 title hook"', "🏁", "🔄 m4 title hook"))

    got = run(turn(None, "🔄 **working** on s2"), tmp)
    check("never set: blocks and names the call", got, True, (f"`{SET}`", "no title set", "🔄", f"session_{ME}"))

    rows = transcript(turn("🔄", "🏁 **done** x"))
    first = run(rows, tmp, {"session_id": "hook-2"})
    check("same turn, first stop: blocks", first, True)
    check("same turn, second stop (marker): allowed", run(rows, tmp, {"session_id": "hook-2"}), False)
    check("second stop with stop_hook_active: allowed",
          run(turn("🔄", "🏁 **done** x"), tmp, {"session_id": "hook-3", "stop_hook_active": True}), False)
    later = transcript(rows, user("next ask"), assistant("m9", text("🏁 **done** again")))
    check("a new turn is checked again", run(later, tmp, {"session_id": "hook-2"}), True)

    check("no status line in the turn: allowed", run(turn("🔄", "Nothing changed, so one sentence."), tmp), False)
    check("status line without a bold state is no line: allowed", run(turn("🔄", "🏁 done, not bold"), tmp), False)
    wake = transcript(turn("🔄", "🔄 **working** on s2"), user("<task-notification>x</task-notification>",
                                                              origin={"kind": "task-notification"}),
                      assistant("m8", text("Noted; nothing changed.")))
    check("a wake that changed nothing (older turn's line, new turn has none): allowed", run(wake, tmp), False)
    check("status line in an earlier message of the turn only: allowed",
          run(transcript(turn("🔄", "🏁 **done** x"), assistant("m7", text("One more thing."))), tmp), False)
    check("last status line wins", run(turn("🔄", "🏁 **done** x\n🔄 **working** y"), tmp), False)
    check("injected reminder row (isMeta, no origin) doesn't open a turn",
          run(transcript(turn("🔄", "🏁 **done** x")[:-2], user("<skill/>", isMeta=True),
                         assistant("m6", text("🏁 **done** x"))), tmp, {"session_id": "hook-4"}), True)
    check("subagent rows are ignored",
          run(transcript(turn("🔄", "🔄 **working** s"),
                         [{**r, "isSidechain": True} for r in assistant("sub", text("🏁 **done** sub"))]), tmp),
          False)
    check("last_assistant_message from the input is the one read",
          run(turn("🔄", "🔄 **working** s"), tmp, {"last_assistant_message": "🏁 **done** x", "session_id": "hook-5"}),
          True)
    check("errored rename doesn't count as a title", run(
        transcript([user("go")], assistant("m1", rename("toolu_1", "🏁 old")), [user(results=[("toolu_1", True)])],
                   assistant("m2", text("🏁 **done** x"))), tmp, {"session_id": "hook-6"}), True, ("no title set",))
    check("latest rename wins", run(
        transcript([user("go")], assistant("m1", rename("t1", "🏁 old")), [user(results=[("t1", False)])],
                   assistant("m1b", rename("t2", "🔄 new")), [user(results=[("t2", False)])],
                   assistant("m2", text("🔄 **working** x"))), tmp), False)
    check("a later custom-title row wins over the call", run(
        transcript([user("go")], assistant("m1", rename("t1", "🔄 old")), [user(results=[("t1", False)])],
                   [{"type": "custom-title", "customTitle": "🏁 renamed by hand", "sessionId": "t"}],
                   assistant("m2", text("🏁 **done** x"))), tmp), False)
    check("an ai-title is a title with no status emoji", run(
        transcript([user("go")], [{"type": "ai-title", "aiTitle": "Fix the hook", "sessionId": "t"}],
                   assistant("m2", text("🏁 **done** x"))), tmp, {"session_id": "hook-7"}), True,
          ("Fix the hook", "no status emoji", '"🏁 Fix the hook"'))

    check("plan mode: allowed", run(turn("🔄", "🏁 **done** x"), tmp, {"permission_mode": "plan", "session_id": "h8"}),
          False)

    # not renamable: no remote id and no rename call in the transcript
    local = {"CLAUDE_CODE_REMOTE_SESSION_ID": ""}
    check("not renamable (no remote id, no rename call): allowed",
          run(turn(None, "🏁 **done** x"), tmp, {"session_id": "h9"}, local), False)
    check("renamable by the transcript's own rename call, no remote id: blocks with that call's session",
          run(turn("🔄", "🏁 **done** x"), tmp, {"session_id": "h10"}, local), True,
          (f'session_id "session_{ME}"', f"`{SET}`"))
    other = transcript([user("go")], assistant("m1", rename("t1", "🔄 x", "session_OTHER", "mcp__alt__set_session_title")),
                       [user(results=[("t1", False)])], assistant("m2", text("🏁 **done** x")))
    check("tool name follows the transcript's server", run(other, tmp, {"session_id": "h11"}, local), True,
          ("`mcp__alt__set_session_title`", 'session_id "session_OTHER"'))

    # a root that retitles a child after its own rename: only the calls naming THIS session are its title
    def retitled(own, child, status, own_id=f"session_{ME}"):
        return transcript([user("go")], assistant("m1", rename("t1", own, own_id)), [user(results=[("t1", False)])],
                          assistant("m1b", rename("t2", child, "session_CHILD")), [user(results=[("t2", False)])],
                          assistant("m2", text(status)))
    check("own rename, then a child's: the own title is the one compared (agrees: allowed)",
          run(retitled("🔄 mine", "🏁 child", "🔄 **working** x"), tmp, {"session_id": "h13"}), False)
    check("own rename, then a child's: the own title is the one compared (differs: blocks on it)",
          run(retitled("🏁 mine", "🔄 child", "🔄 **working** x"), tmp, {"session_id": "h14"}), True,
          ('"🏁 mine"', f'session_id "session_{ME}"'), ("child",))
    check("the own call may name the session bare or with cse_",
          run(retitled("🔄 mine", "🏁 child", "🔄 **working** x", ME), tmp, {"session_id": "h15"}), False)
    check("the own call may name the session as cse_",
          run(retitled("🔄 mine", "🏁 child", "🔄 **working** x", f"cse_{ME}"), tmp, {"session_id": "h16"}), False)
    check("only a child's rename: this session has no title",
          run(transcript([user("go")], assistant("m1", rename("t2", "🔄 child", "session_CHILD")),
                         [user(results=[("t2", False)])], assistant("m2", text("🔄 **working** x"))),
              tmp, {"session_id": "h17"}), True, ("no title set", f'session_id "session_{ME}"'))
    check("a custom-title row still counts as the own title", run(
        transcript([user("go")], assistant("m1", rename("t2", "🏁 child", "session_CHILD")), [user(results=[("t2", False)])],
                   [{"type": "custom-title", "customTitle": "🔄 by hand", "sessionId": "t"}],
                   assistant("m2", text("🔄 **working** x"))), tmp, {"session_id": "h18"}), False)
    check("no session id in the env: today's behavior, the last call is the title",
          run(retitled("🔄 mine", "🏁 child", "🏁 **done** x"), tmp, {"session_id": "h19"}, local), False)

    check("off switch: allowed", run(turn("🔄", "🏁 **done** x"), tmp, {"session_id": "h12"},
                                     {"PERSONAL_TITLE_GUARD": "0"}), False)
    check("bad JSON on stdin: fails open", run(None, tmp, raw="{not json"), False)
    check("empty stdin: fails open", run(None, tmp, raw=""), False)
    check("no transcript path: fails open", run(None, tmp, {"transcript_path": ""}), False)
    check("missing transcript file: fails open", run(None, tmp, write=False), False)
    check("transcript of garbage lines: fails open", run(None, tmp, {"transcript_path": __file__ + ".none"}), False)
    garbage = os.path.join(tmp, "garbage.jsonl")
    with open(garbage, "w") as f:
        f.write("not json\n[1,2]\n{\n")
    check("transcript that isn't JSON rows: allowed", run(None, tmp, {"transcript_path": garbage}, write=False), False)
    check("input that isn't an object: fails open", run(None, tmp, raw="[1]"), False)

if failures:
    print(f"{failures} title_guard test(s) failed", file=sys.stderr)
    sys.exit(1)
print("all title_guard tests passed")
