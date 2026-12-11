#!/usr/bin/env python3
"""Facts for the personal-session-retro skill: a session's conversation, cleaned.

Reads saved pages of a cloud session's `list_events` output, or a local
Claude Code transcript (`.jsonl`), and prints the Owner's own messages with
the agent's words around them. Everything else is dropped and counted: tool
calls and results, subagent traffic, compaction summaries, skill expansions,
hook and system reminders, notifications, messages from other sessions.
Images become `[image]`, so a page of screenshots reads as text.

Emits no verdicts: which message is a correction, a lesson or noise is the
agent's call (core.md "Facts in script, judgment in agent"). `--signals`
only selects by the fixed word list in SIGNALS, which reference.md
documents.

Usage: session_events.py [--grep REGEX | --signals] [--context N]
                         [--agent-chars N] PATH...
  PATH            saved list_events pages (one or more JSON documents per
                  file, wrapped or not) or a .jsonl transcript; a folder
                  is read recursively
  --grep REGEX    only windows around Owner messages that match (case-
                  insensitive)
  --signals       the SIGNALS list; with --grep, either one matches
  --context N     messages kept on each side of a match (default 5)
  --agent-chars N the tail of each agent message kept (default 600; 0 keeps
                  all)

Without --grep or --signals: every Owner message, each after the agent
message before it. Every run starts with the coverage facts: files, events,
Owner messages, the time span, and what was dropped and why.
"""

import argparse
import datetime
import json
import os
import re
import sys
from collections import Counter

# Words around a correction, a rule or praise; reference.md "Signal words".
SIGNALS = [
    r"\bagain\b", r"\bas a rule\b", r"\bstandard\b", r"\bfrom now on\b",
    r"\bevery time\b", r"\balways\b", r"\bnever\b", r"\bI thought\b",
    r"\bactually\b", r"\bdon'?t\b", r"\bdo not\b", r"\binstead\b",
    r"\bnot what\b", r"\bshould (?:be|have)\b", r"\bwhy (?:did|is|are)\b",
    r"\bstale\b", r"\bwrong\b", r"\bmissed\b", r"\bforgot\b",
    r"\bapplies? to all\b", r"\bnot worth\b", r"\btoo much\b",
    r"\bI like\b", r"\bperfect\b", r"\bexactly\b", r"\bkeep doing\b",
]

# Text a harness puts in a user turn; the Owner didn't type it.
MARKERS = [
    ("[Request interrupted", "interrupt"),
    ("This session is being continued", "compaction summary"),
    ("Base directory for this skill", "skill expansion"),
    ("<command-name>", "command"),
    ("<command-message>", "command"),
    ("<local-command-stdout>", "command"),
    ("<task-notification>", "notification"),
    ("[SYSTEM NOTIFICATION", "notification"),
    ("<cross-session-message", "other session"),
    ("<webhook-payload", "webhook"),
    ("<artifact-view-context", "artifact context"),
    ("Caveat: The messages below", "meta"),
    ("Stop hook feedback", "hook"),
]
REMINDER = re.compile(r"<system-reminder>.*?</system-reminder>\s*", re.S)


def parse_args(argv):
    p = argparse.ArgumentParser(description="Clean a session's conversation for a retro.")
    p.add_argument("paths", nargs="+")
    p.add_argument("--grep")
    p.add_argument("--signals", action="store_true")
    p.add_argument("--context", type=int, default=5)
    p.add_argument("--agent-chars", type=int, default=600)
    return p.parse_args(argv)


def files(paths):
    for path in paths:
        if os.path.isdir(path):
            for root, _, names in sorted(os.walk(path)):
                for name in sorted(names):
                    yield os.path.join(root, name)
        else:
            yield path


def documents(text):
    """Every JSON value in a file: a .jsonl transcript's lines, or each
    list_events page, found even inside the wrapper a harness adds."""
    lines = [l for l in text.splitlines() if l.strip()]
    parsed, bad = [], 0
    for line in lines:
        try:
            parsed.append(json.loads(line))
        except ValueError:
            bad += 1
    if any(isinstance(d, dict) and "type" in d and "message" in d for d in parsed):
        # a .jsonl transcript; a half-written last line is counted, not fatal
        return parsed + [None] * bad
    if lines and not bad:
        return parsed
    decoder, docs, i = json.JSONDecoder(), [], 0
    while True:
        i = text.find("{", i)
        if i < 0:
            return docs
        try:
            doc, end = decoder.raw_decode(text, i)
        except ValueError:
            i += 1
            continue
        if isinstance(doc, dict) and ("ccr" in doc or "data" in doc):
            docs.append(doc)
        i = end


def raw_events(doc):
    """(kind, time, body) for each event in one document."""
    if "type" in doc and "message" in doc:  # a .jsonl transcript line
        yield doc["type"], doc.get("timestamp", ""), doc
        return
    page = doc.get("ccr", doc)
    for ev in page.get("data") or []:
        for kind in ("user", "assistant"):
            if kind in ev:
                inner = ev[kind]
                body = dict(inner.get("internal_anthropic_catchall") or {})
                body.setdefault("uuid", inner.get("uuid"))
                yield kind, ev.get("created_at", ""), body
                break
        else:
            yield "other", ev.get("created_at", ""), {}


def text_of(content, kind):
    """The words in a message, or (None, reason) when there are none to keep."""
    if isinstance(content, str):
        blocks = [{"type": "text", "text": content}]
    else:
        blocks = content or []
    parts, reason = [], None
    for block in blocks:
        btype = block.get("type")
        if btype == "tool_result":
            return None, "tool result"
        if btype == "image":
            parts.append("[image]")
        elif btype == "text":
            t = REMINDER.sub("", block.get("text", "")).strip()
            hit = next((r for m, r in MARKERS if t.startswith(m)), None)
            if hit:
                reason = hit
            elif t:
                parts.append(t)
    text = "\n".join(parts).strip()
    if not text or text == "[image]" and kind == "assistant":
        return None, reason or ("tool call" if kind == "assistant" else "empty")
    return text, None


def load(paths):
    seen, msgs, dropped = set(), [], Counter()
    nfiles = nevents = 0
    for path in files(paths):
        try:
            with open(path, encoding="utf-8") as fh:
                text = fh.read()
        except (OSError, UnicodeDecodeError):
            dropped["unreadable file"] += 1
            continue
        nfiles += 1
        for doc in documents(text):
            if doc is None:
                dropped["unparseable line"] += 1
                continue
            if not isinstance(doc, dict):
                continue
            for kind, time, body in raw_events(doc):
                nevents += 1
                uid = body.get("uuid")
                if uid and uid in seen:
                    dropped["duplicate"] += 1
                    continue
                if uid:
                    seen.add(uid)
                if kind == "other":
                    dropped["other kind"] += 1
                    continue
                if body.get("parent_tool_use_id") or body.get("isSidechain"):
                    dropped["subagent"] += 1
                    continue
                for flag, reason in (("isCompactSummary", "compaction summary"),
                                     ("isMeta", "meta"), ("isSynthetic", "synthetic")):
                    if body.get(flag):
                        dropped[reason] += 1
                        break
                else:
                    msg = body.get("message") or {}
                    words, reason = text_of(msg.get("content"), kind)
                    if words is None:
                        dropped[reason] += 1
                        continue
                    who = "owner" if kind == "user" else "agent"
                    msgs.append({"id": uid or "", "time": time, "who": who, "text": words})
    msgs.sort(key=lambda m: when(m["time"]))
    return nfiles, nevents, msgs, dropped


def when(stamp):
    """A sortable time: ISO strings with and without fractions compare right."""
    try:
        return datetime.datetime.fromisoformat(stamp.replace("Z", "+00:00")).timestamp(), stamp
    except (ValueError, AttributeError):
        return float("inf"), str(stamp)


def selected(msgs, pattern, context):
    """Indexes to print: windows around matching Owner messages, or every
    Owner message after the agent message before it."""
    if pattern is None:
        keep = set()
        for i, m in enumerate(msgs):
            if m["who"] == "owner":
                keep.add(i)
                j = i - 1
                while j >= 0 and msgs[j]["who"] != "agent":
                    j -= 1
                if j >= 0:
                    keep.add(j)
        return sorted(keep), []
    rx = re.compile(pattern, re.I)
    hits = [i for i, m in enumerate(msgs) if m["who"] == "owner" and rx.search(m["text"])]
    keep = set()
    for i in hits:
        keep.update(range(max(0, i - context), min(len(msgs), i + context + 1)))
    return sorted(keep), hits


def render(msg, agent_chars, hit):
    text = msg["text"]
    if msg["who"] == "agent" and agent_chars and len(text) > agent_chars:
        text = "…" + text[-agent_chars:]
    mark = " · match" if hit else ""
    return f"### {msg['time']} · {msg['who']} · {msg['id'][:8]}{mark}\n\n{text}\n"


def main(argv):
    args = parse_args(argv)
    if args.context < 0 or args.agent_chars < 0:
        print("session_events.py: --context and --agent-chars take 0 or more", file=sys.stderr)
        return 2
    parts = (SIGNALS if args.signals else []) + ([args.grep] if args.grep is not None else [])
    pattern = "|".join(f"(?:{p})" for p in parts) if parts else None
    if pattern is not None:
        try:
            re.compile(pattern)
        except re.error as err:
            print(f"session_events.py: bad --grep: {err}", file=sys.stderr)
            return 2
    nfiles, nevents, msgs, dropped = load(args.paths)
    if not nfiles:
        print("session_events.py: no readable file in the paths given", file=sys.stderr)
        return 1
    if not nevents:
        print("session_events.py: no list_events page or transcript line found in the files given", file=sys.stderr)
        return 1
    owner = sum(1 for m in msgs if m["who"] == "owner")
    span = f"{msgs[0]['time']} to {msgs[-1]['time']}" if msgs else "none"
    print("# Session events\n")
    print(f"- Files: {nfiles}; events: {nevents}; kept: {len(msgs)} ({owner} Owner, {len(msgs) - owner} agent)")
    print(f"- Span: {span}")
    drops = ", ".join(f"{r} {n}" for r, n in sorted(dropped.items())) or "none"
    print(f"- Dropped: {drops}")
    keep, hits = selected(msgs, pattern, args.context)
    if pattern is not None:
        print(f"- Matches: {len(hits)} Owner messages; context {args.context} each side")
    print()
    hitset, prev = set(hits), None
    for i in keep:
        if prev is not None and i != prev + 1:
            print("---\n")
        print(render(msgs[i], args.agent_chars, i in hitset))
        prev = i
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
