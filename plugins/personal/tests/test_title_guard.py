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
import shutil
import stat
import subprocess
import sys
import tempfile
import time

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


def run(rows, tmp, event=None, env_extra=None, raw=None, write=True, stderr=None):
    """The block's reason, or None when the stop is allowed. Any stderr is a failure unless a list is passed as
    stderr, which then receives it."""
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
    if stderr is not None:
        stderr.append(r.stderr)
    if r.returncode != 0 or (r.stderr and stderr is None):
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
    check("never set: blocks and names the call", got, True, (f"`{SET}`", "isn't in the transcript", "🔄", f"session_{ME}"))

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
    # rows after the status line that must not open a turn: if one did, the turn would hold no assistant message and
    # no status line, and the stop would be allowed
    check("injected reminder row (isMeta, no origin) after the status line doesn't open a turn",
          run(transcript(turn("🔄", "🏁 **done** x"), user("<skill/>", isMeta=True)), tmp, {"session_id": "hook-4"}),
          True)
    check("a tool_result row after the status line doesn't open a turn",
          run(transcript(turn("🔄", "🏁 **done** x"),
                         assistant("m3", {"type": "tool_use", "id": "toolu_9", "name": "Bash", "input": {}}),
                         [user(results=[("toolu_9", False)])]), tmp, {"session_id": "hook-4b"}), True)
    check("subagent rows are ignored",
          run(transcript(turn("🔄", "🔄 **working** s"),
                         [{**r, "isSidechain": True} for r in assistant("sub", text("🏁 **done** sub"))]), tmp),
          False)
    check("last_assistant_message from the input is the one read",
          run(turn("🔄", "🔄 **working** s"), tmp, {"last_assistant_message": "🏁 **done** x", "session_id": "hook-5"}),
          True)
    check("errored rename doesn't count as a title", run(
        transcript([user("go")], assistant("m1", rename("toolu_1", "🏁 old")), [user(results=[("toolu_1", True)])],
                   assistant("m2", text("🏁 **done** x"))), tmp, {"session_id": "hook-6"}), True, ("isn't in the transcript",))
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
              tmp, {"session_id": "h17"}), True, ("isn't in the transcript", f'session_id "session_{ME}"'))
    check("a custom-title row still counts as the own title", run(
        transcript([user("go")], assistant("m1", rename("t2", "🏁 child", "session_CHILD")), [user(results=[("t2", False)])],
                   [{"type": "custom-title", "customTitle": "🔄 by hand", "sessionId": "t"}],
                   assistant("m2", text("🔄 **working** x"))), tmp, {"session_id": "h18"}), False)
    check("no session id in the env: today's behavior, the last call is the title",
          run(retitled("🔄 mine", "🏁 child", "🏁 **done** x"), tmp, {"session_id": "h19"}, local), False)

    # D41: only the leading emoji is rewritten, whatever shape the rest of the title has
    def titled(title, status, sess="t"):
        return transcript([user("go")], assistant("m1", rename("t1", title)), [user(results=[("t1", False)])],
                          assistant("m2", text(status))), {"session_id": sess}

    rows_, ev_ = titled("⏳ plover: m6.2 wave 1 [deep]", "❓ **question** which one?", "d1")
    check("run root title: only the leading emoji changes", run(rows_, tmp, ev_), True,
          ('"❓ plover: m6.2 wave 1 [deep]"', "only the leading emoji changes"))
    rows_, ev_ = titled("🔄 plover/pr8: Run-handle titles [exec]", "✅ **merge-ready** PR 8", "d2")
    check("run child title: handle, id and trailing tier kept", run(rows_, tmp, ev_), True,
          ('"✅ plover/pr8: Run-handle titles [exec]"',))
    rows_, ev_ = titled("⏳ plover: m6.2 wave 1 [deep]", "⏳ **waiting** on CI", "d3")
    check("run root title with the right emoji: allowed", run(rows_, tmp, ev_), False)
    rows_, ev_ = titled("[exec] Drive owner/repo PR 8: Titles", "🔄 **working** x", "d4")
    check("a title with no status emoji gets one in front, the rest as it is", run(rows_, tmp, ev_), True,
          ('"🔄 [exec] Drive owner/repo PR 8: Titles"', "(no status emoji)"))
    rows_, ev_ = titled("🔥 plover: hot fix [fast]", "🔄 **working** x", "d5")
    check("another leading symbol is part of the rest of the title", run(rows_, tmp, ev_), True,
          ('"🔄 🔥 plover: hot fix [fast]"',))
    rows_, ev_ = titled("✅️ plover: x [exec]", "🏁 **done** x", "d6")
    check("a variation selector after the old emoji goes with it", run(rows_, tmp, ev_), True,
          ('"🏁 plover: x [exec]"',))

    # a walk's question (❓ **Waiting on you:**) wears 🚶 in the title; every other line is unchanged
    q = "❓ **Waiting on you:** 3 of 26 · r1.f17 **(a)** fix (recommended) **(b)** accept"
    check("walk question, 🚶 title: allowed", run(turn("🚶", q), tmp, {"session_id": "w1"}), False)
    got = run(turn("❓", q), tmp, {"session_id": "w2"})
    check("walk question, ❓ title: blocks and asks for 🚶", got, True,
          ('"🚶 m4 title hook"', "which a walk's title shows as 🚶", "(❓)"))
    check("walk question, 🔄 title: blocks and asks for 🚶",
          run(turn("🔄", q), tmp, {"session_id": "w3"}), True, ('"🚶 m4 title hook"',))
    check("walk question, no title ever set: blocks and says 🚶",
          run(turn(None, q), tmp, {"session_id": "w4"}), True, ("isn't in the transcript", "🚶"))
    check("walk question labelled without the colon is still a walk question",
          run(turn("🚶", "❓ **Waiting on you** 3 of 26"), tmp, {"session_id": "w5"}), False)
    check("the label without an item's position is a plain question: ❓ title matches",
          run(turn("❓", "❓ **Waiting on you:** make the edit and open a draft PR?"), tmp, {"session_id": "w13"}), False)
    check("the label without an item's position doesn't ask for 🚶",
          run(turn("🔄", "❓ **Waiting on you:** go?"), tmp, {"session_id": "w14"}), True,
          ('"❓ m4 title hook"',), ("walk's title",))
    check("a plain question is no walk: ❓ title matches",
          run(turn("❓", "❓ **Question:** which one?"), tmp, {"session_id": "w6"}), False)
    check("a plain question is no walk: a 🚶 title is a mismatch",
          run(turn("🚶", "❓ **Question:** which one?"), tmp, {"session_id": "w7"}), True,
          ('"❓ m4 title hook"',), ("walk's title",))
    check("a walk question quoted mid-message isn't the last status line",
          run(turn("❓", f"{q}\n❓ **Question:** which one?"), tmp, {"session_id": "w8"}), False)
    got = run(turn("🚶", "🏁 **Done:** walk handed to personal-plan"), tmp, {"session_id": "w9"})
    check("walk ends 🏁: a 🚶 title is rewritten to 🏁 like any other", got, True, ('"🏁 m4 title hook"',))
    got = run(turn("🚶", "🛑 **Blocked:** push failed"), tmp, {"session_id": "w10"})
    check("walk blocked 🛑: a 🚶 title is rewritten to 🛑", got, True, ('"🛑 m4 title hook"',))
    got = run(turn("🚶", "🔄 **Working:** posting the outcomes"), tmp, {"session_id": "w11"})
    check("🔄 mid-walk: a 🚶 title is rewritten to 🔄", got, True, ('"🔄 m4 title hook"',))
    rows_, ev_ = titled("🚶 plover: m6.2 check-in [deep]", "⏳ **Waiting** on CI", "w12")
    check("🚶 is stripped whole from a run title when the state changes", run(rows_, tmp, ev_), True,
          ('"⏳ plover: m6.2 check-in [deep]"',))

    for i, word in enumerate(("0", "false", "no", "off", " OFF ", "False")):
        check(f"off switch {word!r}: allowed", run(turn("🔄", "🏁 **done** x"), tmp, {"session_id": f"h12-{i}"},
                                                  {"PERSONAL_TITLE_GUARD": word}), False)
    for i, word in enumerate(("1", "", "on", "disabled")):
        check(f"{word!r} isn't an off word: blocks", run(turn("🔄", "🏁 **done** x"), tmp, {"session_id": f"h12-on{i}"},
                                                          {"PERSONAL_TITLE_GUARD": word}), True)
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

    # A Stop payload and transcript as a real Claude Code 2.1.337 cloud session writes them: tests/fixtures/
    # stop-real-2.1.337.jsonl holds that session's own rows (a seeded prompt carrying an `origin`, a Bash call, a
    # get_session call whose result is the text block `{"ccr": {"id": "session_...", "title": ...}}`), trimmed. The
    # session was started by its parent with a title no rename call ever set, which is where the hook can only see
    # the title through a get_session result.
    here = os.path.dirname(os.path.abspath(__file__))
    real_me = "cse_01FIXTUREfixtureFIXTUREfi"
    real_env = {"CLAUDE_CODE_REMOTE_SESSION_ID": real_me}

    def real_rows(title=None, session=None, drop_get_session=False):
        rows = [json.loads(line) for line in open(os.path.join(here, "fixtures", "stop-real-2.1.337.jsonl"))]
        getter = next(b["id"] for r in rows if r.get("type") == "assistant" for b in r["message"]["content"]
                      if b.get("name", "").endswith("get_session"))
        out = []
        for r in rows:
            blocks_ = (r.get("message") or {}).get("content")
            blocks_ = blocks_ if isinstance(blocks_, list) else []
            if any(b.get("id") == getter or b.get("tool_use_id") == getter for b in blocks_):
                if drop_get_session:
                    continue
                for b in blocks_:
                    if b.get("tool_use_id") == getter:
                        data = json.loads(b["content"][0]["text"])
                        data["ccr"]["title"] = title if title is not None else data["ccr"]["title"]
                        data["ccr"]["id"] = session or data["ccr"]["id"]
                        b["content"][0]["text"] = json.dumps(data)
            out.append(r)
        return out

    def stop(last, **extra):
        return {"session_id": "00000000-0000-4000-8000-000000000001", "cwd": "/scratch/workspace/GaryRudolph/public",
                "permission_mode": "auto", "hook_event_name": "Stop", "stop_hook_active": False,
                "last_assistant_message": last, "background_tasks": [], "session_crons": [], **extra}

    got = run(real_rows(), tmp, stop("Pushed.\n\n🔄 **Working:** on the hook", session_id="r1"), real_env)
    check("real session, title only in get_session: blocks on it, the rest as it is", got, True,
          ('"🔄 [exec] Drive GaryRudolph/public PR 8: Run-handle titles and personal-plan-change"',
           'session_id "session_01FIXTUREfixtureFIXTUREfi"'))
    rows_ = real_rows("⏳ plover/pr8: Run-handle titles [exec]")
    check("real session, get_session title agrees with the status: allowed",
          run(rows_, tmp, stop("⏳ **Waiting:** on CI", session_id="r2"), real_env), False)
    check("real session, get_session title differs: only the emoji changes",
          run(rows_, tmp, stop("✅ **Merge-ready:** PR 8", session_id="r3"), real_env), True,
          ('"✅ plover/pr8: Run-handle titles [exec]"',))
    got = run(real_rows(drop_get_session=True), tmp, stop("🔄 **Working:** x", session_id="r4"), real_env)
    check("real session, title nowhere in the transcript: says to read it with get_session first", got, True,
          ("`mcp__claude-code-remote__get_session`", "isn't in the transcript", "only its leading status emoji"))
    check("a get_session for another session isn't this session's title",
          run(real_rows(session="session_OTHER"), tmp, stop("🔄 **Working:** x", session_id="r5"), real_env), True,
          ("isn't in the transcript",))
    later = real_rows("🏁 early") + assistant("m9", rename("t9", "🔄 later", f"session_{real_me[4:]}")) + [
        user(results=[("t9", False)])]
    check("a rename after the get_session wins over it",
          run(later, tmp, stop("🔄 **Working:** x", session_id="r6"), real_env), False)
    earlier = transcript([user("go")], assistant("m1", rename("t1", "🏁 old", f"session_{real_me[4:]}")),
                         [user(results=[("t1", False)])], real_rows("🔄 fresh"))
    check("a get_session after the rename wins over it",
          run(earlier, tmp, stop("🔄 **Working:** x", session_id="r7"), real_env), False)
    check("no remote id: a get_session result isn't read (whose title it is can't be told)",
          run(real_rows("🔄 fresh"), tmp, stop("🏁 **Done:** x", session_id="r8"), {"CLAUDE_CODE_REMOTE_SESSION_ID": ""}),
          False)

    # raw UTF-8 on stdin and stdout, whatever the locale (the payload and the block carry emoji)
    def run_utf8(ev, env_extra):
        env = {k: v for k, v in os.environ.items() if k not in ("PERSONAL_TITLE_GUARD", "CLAUDE_CODE_REMOTE_SESSION_ID")}
        env.update({"PERSONAL_TITLE_GUARD_DIR": os.path.join(tmp, "state-utf8")})
        env.update(env_extra)
        r = subprocess.run([sys.executable, "-I", GUARD], input=json.dumps(ev, ensure_ascii=False).encode("utf-8"),
                           capture_output=True, env=env)
        return r.returncode, r.stdout.decode("utf-8"), r.stderr.decode("utf-8", "replace")

    path_ = os.path.join(tmp, "utf8.jsonl")
    with open(path_, "w") as f:
        f.write("\n".join(json.dumps(r, ensure_ascii=False) for r in real_rows("⏳ plover: x [deep]")) + "\n")
    for loc in ({"LC_ALL": "C"}, {"LC_ALL": "POSIX", "LANG": ""}, {"LC_ALL": "", "LANG": ""}):
        code, out, err = run_utf8(stop("❓ **Question:** which?", transcript_path=path_, session_id="u" + str(len(loc))),
                                  {**real_env, **loc})
        ok = code == 0 and not err and '"❓ plover: x [deep]"' in json.loads(out)["reason"]
        check(f"raw UTF-8 in and out under {loc}", None if ok else f"exit {code} {err!r} {out!r}", False)
        shutil.rmtree(os.path.join(tmp, "state-utf8"), ignore_errors=True)

    # the per-turn marker: a per-user 0700 directory, never written through a symlink, old markers pruned (r4.f4)
    blocking = (real_rows("🔄 now"), "🏁 **Done:** x")
    tmpdir = os.path.join(tmp, "tmpdir")
    os.mkdir(tmpdir)
    got = run(blocking[0], tmp, stop(blocking[1], session_id="m1"),
              {**real_env, "PERSONAL_TITLE_GUARD_DIR": "", "TMPDIR": tmpdir})
    sdir = os.path.join(tmpdir, f"personal-title-guard-{os.getuid()}")
    made = sorted(os.listdir(sdir)) if os.path.isdir(sdir) else None
    check("default state dir is per-user under TMPDIR, 0700, holding only the marker",
          None if got and made and len(made) == 1 and "+" in made[0] and stat.S_IMODE(os.lstat(sdir).st_mode) == 0o700
          else f"{got!r} {made!r}", False)
    check("the marker is 0600", None if made and stat.S_IMODE(os.lstat(os.path.join(sdir, made[0])).st_mode) == 0o600
          else made, False)
    check("no trace log is written", None if not any("trace" in n for n in made or []) else made, False)

    elsewhere = os.path.join(tmp, "elsewhere")
    os.mkdir(elsewhere)
    link = os.path.join(tmp, "linked-state")
    os.symlink(elsewhere, link)
    err = []
    check("state dir that is a symlink: allowed, nothing written through it",
          run(blocking[0], tmp, stop(blocking[1], session_id="m2"), {**real_env, "PERSONAL_TITLE_GUARD_DIR": link},
              stderr=err), False)
    check("  ... and one stderr line names it and the check",
          None if err and err[0].count("\n") == 1 and link in err[0] and "symlink" in err[0] else err, False)
    check("  ... and its target stays empty", None if not os.listdir(elsewhere) else os.listdir(elsewhere), False)

    loose = os.path.join(tmp, "loose-state")
    os.mkdir(loose)
    os.chmod(loose, 0o777)
    err = []
    check("state dir writable by others: allowed, no marker made",
          run(blocking[0], tmp, stop(blocking[1], session_id="m3"), {**real_env, "PERSONAL_TITLE_GUARD_DIR": loose},
              stderr=err), False)
    check("  ... and it stays empty", None if not os.listdir(loose) else os.listdir(loose), False)
    check("  ... and one stderr line names it and the check",
          None if err and err[0].count("\n") == 1 and loose in err[0] and "0777" in err[0] else err, False)

    tight_ok = os.path.join(tmp, "ok-state")
    # PR209 round 2: a directory made under umask 002 (0775) turns the guard off, so the hook says so on stderr
    grouped = os.path.join(tmp, "group-state")
    os.mkdir(grouped)
    os.chmod(grouped, 0o775)
    err = []
    check("state dir 0775 (umask 002): allowed",
          run(blocking[0], tmp, stop(blocking[1], session_id="m3g"), {**real_env, "PERSONAL_TITLE_GUARD_DIR": grouped},
              stderr=err), False)
    check("  ... with one stderr line naming the directory and the failed check",
          None if err and err[0].count("\n") == 1 and grouped in err[0]
          and "writable by group or others (mode 0775)" in err[0] else err, False)
    check("  ... and no marker made", None if not os.listdir(grouped) else os.listdir(grouped), False)
    err = []
    run(blocking[0], tmp, stop(blocking[1], session_id="m3h"), {**real_env, "PERSONAL_TITLE_GUARD_DIR": tight_ok},
        stderr=err)
    check("a safe state dir writes nothing to stderr", None if err == [""] else err, False)

    # PR209 round 3: on a platform without os.getuid (Windows reports every directory 0777 and ignores the 0700),
    # the mode check is skipped, so the guard still marks the turn; on POSIX the same 0777 directory is rejected
    import importlib.util

    spec = importlib.util.spec_from_file_location("title_guard_nouid", GUARD)
    guard = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(guard)

    class NoUid:
        def __getattr__(self, name):
            if name == "getuid":
                raise AttributeError(name)
            return getattr(os, name)

    winlike = os.path.join(tmp, "winlike-state")
    os.mkdir(winlike)
    os.chmod(winlike, 0o777)
    check("POSIX: a 0777 state dir is rejected in-process too",
          None if guard.dir_problem(winlike) == "is writable by group or others (mode 0777)"
          else guard.dir_problem(winlike), False)
    guard.os = NoUid()
    try:
        marked = guard.mark(winlike, "w1", "turn-1")
    finally:
        guard.os = os
    check("no os.getuid: a 0777 state dir still takes the marker",
          None if marked and os.listdir(winlike) == ["w1+turn-1"] else f"{marked!r} {os.listdir(winlike)!r}", False)

    tight = os.path.join(tmp, "tight-state")
    os.mkdir(tight, 0o700)
    victim = os.path.join(tmp, "victim.txt")
    with open(victim, "w") as f:
        f.write("keep\n" * 2000)
    turn_uuid = next(r["uuid"] for r in reversed(blocking[0]) if r.get("type") == "user"
                     and not any(b.get("type") == "tool_result" for b in r["message"]["content"]
                                 if isinstance(r["message"]["content"], list) and isinstance(b, dict)))
    os.symlink(victim, os.path.join(tight, "m4+" + turn_uuid))
    check("a marker name planted as a symlink: not followed (the turn reads as blocked)",
          run(blocking[0], tmp, stop(blocking[1], session_id="m4"), {**real_env, "PERSONAL_TITLE_GUARD_DIR": tight}),
          False)
    check("  ... and the symlink's target is untouched",
          None if open(victim).read() == "keep\n" * 2000 else "victim changed", False)

    old = time.time() - 8 * 86400
    # PERSONAL_TITLE_GUARD_DIR can name a directory that holds other files: only an empty regular file named as
    # marker_name names it (SAFE parts joined by `+`) is the guard's own (PR209 round 1)
    stale_target = os.path.join(tmp, "stale-target")
    with open(stale_target, "w"):
        pass
    os.utime(stale_target, (old, old))
    os.symlink(stale_target, os.path.join(tight, "link+turn"))
    others = {"notes.txt": "", "report+final.txt": "the report\n", "a+b": "x", "my report+final.txt": "",
              "draft+v2~": "", "+lead": "", "trail+": ""}
    for name, body in {"stale+turn": "", **others}.items():
        with open(os.path.join(tight, name), "w") as f:
            f.write(body)
        os.utime(os.path.join(tight, name), (old, old))
    got = run(blocking[0], tmp, stop(blocking[1], session_id="m5"), {**real_env, "PERSONAL_TITLE_GUARD_DIR": tight})
    left = sorted(os.listdir(tight))
    check("a new marker prunes markers older than a week",
          None if got and "stale+turn" not in left and any(n.startswith("m5+") for n in left)
          else f"{got!r} {left!r}", False)
    for name in sorted(others) + ["link+turn"]:
        check(f"  ... and leaves a stale {name!r} that the guard didn't write",
              None if name in left else f"{name!r} was pruned: {left!r}", False)
    check("  ... and the symlink's target", None if os.path.exists(stale_target) else "target removed", False)

if failures:
    print(f"{failures} title_guard test(s) failed", file=sys.stderr)
    sys.exit(1)
print("all title_guard tests passed")
