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

    # a walk's ❓ turn wears 🚶 in the title; every other state is unchanged
    def skill_call(call_id, name="personal:personal-walk"):
        return {"type": "tool_use", "id": call_id, "name": "Skill", "input": {"skill": name}}

    def walk(title_emoji, status_line, *, name="personal:personal-walk", errored=False, after=()):
        rows = [user("walk me through the findings")] + noise() + assistant("w1", skill_call("sk1", name))
        rows += [user(results=[("sk1", errored)])]
        if title_emoji:
            rows += assistant("w2", rename("toolu_1", f"{title_emoji} m4 title hook"))
            rows += [user(results=[("toolu_1", False)])]
        for i, line in enumerate(after):
            rows += assistant(f"wa{i}", text(line))
        return rows + assistant("w9", text(f"Item.\n\n{status_line}"))

    q = "❓ **Waiting on you:** 1 of 3 · f1 (a) fix"
    check("walk, ❓ line, 🚶 title: allowed", run(walk("🚶", q), tmp, {"session_id": "w1"}), False)
    got = run(walk("❓", q), tmp, {"session_id": "w2"})
    check("walk, ❓ line, ❓ title: blocks and asks for 🚶", got, True,
          ('"🚶 m4 title hook"', "which a walk's title shows as 🚶"))
    check("walk, ❓ line, 🔄 title: blocks and asks for 🚶",
          run(walk("🔄", q), tmp, {"session_id": "w3"}), True, ('"🚶 m4 title hook"',))
    check("walk, ❓ line, no title ever set: blocks and says 🚶",
          run(walk(None, q), tmp, {"session_id": "w4"}), True, ("isn't in the transcript", "🚶"))
    check("walk skill named without a plugin prefix: still a walk",
          run(walk("🚶", q, name="personal-walk"), tmp, {"session_id": "w5"}), False)
    check("another skill is no walk: ❓ title matches a ❓ line",
          run(walk("❓", q, name="personal:personal-plan"), tmp, {"session_id": "w6"}), False)
    check("another skill is no walk: a 🚶 title is a mismatch",
          run(walk("🚶", q, name="personal:personal-plan"), tmp, {"session_id": "w7"}), True,
          ('"❓ m4 title hook"',), ("walk's title",))
    check("an errored walk skill call is no walk",
          run(walk("❓", q, errored=True), tmp, {"session_id": "w8"}), False)
    got = run(walk("🚶", "🏁 **Done:** walk handed to personal-plan"), tmp, {"session_id": "w9"})
    check("walk ends 🏁: a 🚶 title is rewritten to 🏁 like any other", got, True, ('"🏁 m4 title hook"',))
    got = run(walk("🚶", "🛑 **Blocked:** push failed"), tmp, {"session_id": "w10"})
    check("walk blocked 🛑: a 🚶 title is rewritten to 🛑", got, True, ('"🛑 m4 title hook"',))
    check("after the walk's 🏁, a later ❓ is an ordinary question: ❓ title matches",
          run(walk("❓", q, after=("🏁 **Done:** walk done",)), tmp, {"session_id": "w11"}), False)
    check("a walk run again after its 🏁 is a walk again",
          run(transcript(walk("🚶", q, after=("🏁 **Done:** walk done",)), user("another walk"),
                         assistant("w20", skill_call("sk2")), [user(results=[("sk2", False)])],
                         assistant("w21", text(q))), tmp, {"session_id": "w12"}), False)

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

    # the trace: one line per run, so a silent stop can be told from a hook that never ran
    tdir = os.path.join(tmp, "trace-state")
    for sid_, why_rows, last in (("tr1", real_rows("🔄 now"), "🔄 **Working:** x"),
                                 ("tr2", real_rows("🔄 now"), "🏁 **Done:** x"),
                                 ("tr3", real_rows("🔄 now"), "No status line here."),
                                 ("tr4", real_rows("🔄 now"), "🏁 **Done:** x")):
        run(why_rows, tmp, stop(last, session_id=sid_), {**real_env, "PERSONAL_TITLE_GUARD_DIR": tdir})
    run(real_rows("🔄 now"), tmp, stop("🏁 **Done:** x", session_id="tr5", stop_hook_active=True),
        {**real_env, "PERSONAL_TITLE_GUARD_DIR": tdir})
    run(real_rows("🔄 now"), tmp, stop("🏁 **Done:** x", session_id="tr6", permission_mode="plan"),
        {**real_env, "PERSONAL_TITLE_GUARD_DIR": tdir})
    run(None, tmp, {"session_id": "tr7", "transcript_path": ""}, {**real_env, "PERSONAL_TITLE_GUARD_DIR": tdir})
    run(None, tmp, raw="{not json", env_extra={**real_env, "PERSONAL_TITLE_GUARD_DIR": tdir})
    run(None, tmp, {"session_id": "tr8", "transcript_path": os.path.join(tmp, "none.jsonl")},
        {**real_env, "PERSONAL_TITLE_GUARD_DIR": tdir}, write=False)
    run(real_rows("🔄 now"), tmp, stop("🏁 **Done:** x", session_id="tr9"),
        {**real_env, "PERSONAL_TITLE_GUARD_DIR": tdir, "PERSONAL_TITLE_GUARD": "0"})
    lines = open(os.path.join(tdir, "trace.log"), encoding="utf-8").read().splitlines()
    whys = [ln.split(" ", 1)[1] for ln in lines]
    want = ["session=tr1 allow:title-matches", "session=tr2 block:🏁", "session=tr3 allow:no-status-line",
            "session=tr4 block:🏁", "session=tr5 allow:stop-hook-active", "session=tr6 allow:plan-mode",
            "session=tr7 allow:no-transcript", "session=unknown error:JSONDecodeError",
            "session=tr8 error:FileNotFoundError"]
    check("trace.log has one line per run, with why", None if whys == want else f"{whys!r}", False)
    check("a trace line starts with a UTC time", None if all(len(ln.split(" ", 1)[0]) == 20 for ln in lines) else lines,
          False)
    big = os.path.join(tdir, "trace.log")
    with open(big, "w") as f:
        f.write(("x" * 99 + "\n") * 700)
    run(real_rows("🔄 now"), tmp, stop("🔄 **Working:** x", session_id="tr10"), {**real_env, "PERSONAL_TITLE_GUARD_DIR": tdir})
    trimmed = open(big, encoding="utf-8").read().splitlines()
    check("a trace past 64 KiB is trimmed to its last lines", None if 90 < len(trimmed) < 110 else len(trimmed), False)
    check("the off switch leaves no trace line", None if not any("session=tr9" in ln for ln in lines) else lines, False)

if failures:
    print(f"{failures} title_guard test(s) failed", file=sys.stderr)
    sys.exit(1)
print("all title_guard tests passed")
