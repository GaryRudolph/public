#!/usr/bin/env python3
"""Tally one Claude Code session's real token usage and API-equivalent spend.

    token_tally.py --session-dir <dir> [--table <plan-models.md>]

Reads the transcripts Claude Code writes under a session directory
(~/.claude/projects/<project-slug>/<session-id>/ and its sibling
<session-id>.jsonl): the session's own calls and every subagent's. Prints one
JSON object: the session id, the total in dollars, the tokens and dollars per
model, and one row per subagent with the model it ran on, so a dispatcher can
see a unit that ran on another model than the one it asked for. Rates come
from the Model price table in plan-models.md at run time, so the table stays
the single source. A model with no rate is listed under `unpriced` and left
out of the total. It prints nothing else and writes nothing.

Counting follows plan-tokens.md "Token accounting - source precedence": one
call per message.id, from its line with stop_reason, which carries the final
counts. A call with no such line (almost every Opus call in a subagent file)
logs a streaming placeholder (1-24) as output_tokens: its input-side counts
are kept, its output is estimated at 1,000 tokens, and `output_estimated` is
true.
"""

import argparse
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

_SKILL = Path(__file__).resolve().parents[1]
ORG = _SKILL.name.removesuffix("-plan-orchestrate")
DEFAULT_TABLE = _SKILL.parent / f"{ORG}-standards/standards/plan-models.md"
ROW_RE = re.compile(r"^\|\s*`([^`]+)`(?:\s*/\s*`[^`]+`)?(?:\s*\(([^)]*)\))?\s*\|[^|]*\|\s*\$([\d.]+)\s*\|\s*\$([\d.]+)\s*\|\s*\$([\d.]+)\s*\|")
OUTPUT_EST = 1_000  # tokens per call without a stop_reason line (plan-tokens.md)


def load_rates(table_path):
    rates = {}
    in_table = False
    # The table's section runs to the next heading at its own level or above, whatever level it sits at.
    level = None
    for line in Path(table_path).read_text().splitlines():
        heading = re.match(r"(#+) ", line)
        if heading and line[heading.end():].startswith("Model price table"):
            in_table, level = True, len(heading.group(1))
        elif in_table and heading and len(heading.group(1)) <= level:
            break
        elif in_table:
            m = ROW_RE.match(line)
            if m and (m.group(2) in (None, "standard")):
                rates[m.group(1)] = tuple(float(m.group(i)) for i in (3, 4, 5))
    if not rates:
        sys.exit(f"no Model price table rows found in {table_path}")
    return rates


def rate_for(model, rates):
    keys = [k for k in rates if model.startswith(k)]
    return rates[max(keys, key=len)] if keys else None


def records_of(path):
    for n, line in enumerate(path.read_text().splitlines()):
        try:
            yield n, json.loads(line)
        except ValueError:
            continue


def calls_of(records):
    """Yield (model, usage, estimated) once per assistant message.

    A message is written once per content block, and every copy carries the
    same input and cache counts. The copy with stop_reason carries the final
    output; without one, output is a streaming placeholder, so estimate it.
    """
    final, last = {}, {}
    for n, rec in records:
        msg = rec.get("message")
        if rec.get("type") != "assistant" or not isinstance(msg, dict) or not msg.get("usage"):
            continue
        key = msg.get("id") or n
        last[key] = (msg.get("model", "unknown"), msg["usage"])
        if msg.get("stop_reason"):
            final[key] = last[key]
    for key, (model, usage) in last.items():
        if key in final:
            yield (*final[key], False)
        else:
            yield model, {**usage, "output_tokens": OUTPUT_EST}, True


def blank():
    return {"input": 0, "cache_read": 0, "write_5m": 0, "write_1h": 0, "output": 0}


def add(acc, usage):
    split = usage.get("cache_creation") or {}
    w5 = split.get("ephemeral_5m_input_tokens")
    if w5 is None:
        w5 = usage.get("cache_creation_input_tokens", 0)
    acc["input"] += usage.get("input_tokens", 0)
    acc["cache_read"] += usage.get("cache_read_input_tokens", 0)
    acc["write_5m"] += w5
    acc["write_1h"] += split.get("ephemeral_1h_input_tokens", 0)
    acc["output"] += usage.get("output_tokens", 0)


def cost(acc, rate):
    if rate is None:
        return None
    in_rate, cached_rate, out_rate = rate
    return (acc["input"] * in_rate + acc["cache_read"] * cached_rate + acc["write_5m"] * in_rate * 1.25
            + acc["write_1h"] * in_rate * 2.0 + acc["output"] * out_rate) / 1_000_000


def label_of(path):
    meta = path.with_name(path.name.replace(".jsonl", ".meta.json"))
    try:
        return json.loads(meta.read_text()).get("description")
    except (OSError, ValueError):
        return None


def session_calls(session_dir):
    """(agent, model, usage, estimated) over every transcript of the session; agent is None for the session itself and
    otherwise (file id, label), so a retry that reuses a label stays its own row."""
    main = session_dir.with_suffix(".jsonl")
    if main.exists():  # sidechain records here repeat what the subagent files hold
        yield from ((None, *c) for c in calls_of((n, r) for n, r in records_of(main) if not r.get("isSidechain")))
    for path in sorted((session_dir / "subagents").rglob("agent-*.jsonl")):
        who = (path.stem.removeprefix("agent-"), label_of(path) or path.stem.removeprefix("agent-"))
        yield from ((who, *c) for c in calls_of(records_of(path)))


def tally(session_dir, rates):
    models, agents = defaultdict(blank), defaultdict(blank)
    estimated = False
    for who, model, usage, est in session_calls(session_dir):
        estimated = estimated or est
        add(models[model], usage)
        if who is not None:
            add(agents[(who, model)], usage)
    out_models, total, unpriced = {}, 0.0, []
    for model, acc in sorted(models.items()):
        usd = cost(acc, rate_for(model, rates))
        if usd is None:
            unpriced.append(model)
        total += usd or 0.0
        out_models[model] = {"input": acc["input"], "cache_read": acc["cache_read"], "cache_write": acc["write_5m"] + acc["write_1h"],
                             "output": acc["output"], "usd": None if usd is None else round(usd, 4)}
    rows = []
    for ((_, label), model), acc in sorted(agents.items()):
        usd = cost(acc, rate_for(model, rates))
        rows.append({"label": label, "model": model, "usd": None if usd is None else round(usd, 4)})
    return {"session": session_dir.name, "usd": round(total, 4), "output_estimated": estimated, "unpriced": unpriced,
            "models": out_models, "agents": rows}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--session-dir", required=True, type=Path, help="~/.claude/projects/<slug>/<session-id>")
    ap.add_argument("--table", type=Path, default=DEFAULT_TABLE, help="plan-models.md, with the Model price table")
    a = ap.parse_args()
    print(json.dumps(tally(a.session_dir, load_rates(a.table)), indent=1))


if __name__ == "__main__":
    main()
