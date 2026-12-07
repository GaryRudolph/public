#!/usr/bin/env python3
"""Tests for token_tally.py. Usage: test_token_tally.py <scripts-dir> <plan-models.md>"""

import json
import subprocess
import sys
import tempfile
from pathlib import Path

scripts, real_table = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
tmp = Path(tempfile.mkdtemp())
S, O, H = "claude-sonnet-5-5", "claude-opus-5-5", "claude-haiku-4-5-20251001"

# Round rates of the tests' own, in the table's shape: input, cached input, output per million tokens.
table = tmp / "plan-models.md"
table.write_text("""# Models

## Model price table

| Model | Used by | Input | Cached input | Output |
|---|---|---|---|---|
| `claude-opus-5-5` | deep | $10.00 | $1.00 | $50.00 |
| `claude-sonnet-5-5` | exec | $2.00 | $0.20 | $10.00 |
| `claude-haiku-4-5` | old | $1.00 | $0.10 | $5.00 |

## Next section

| `claude-other` | x | $99.00 | $99.00 | $99.00 |
""")


def call(mid, model, out, stop, inp=1000, read=0, write=0, write_1h=0):
    msg = {"id": mid, "model": model, "usage": {"input_tokens": inp, "cache_read_input_tokens": read,
           "cache_creation": {"ephemeral_5m_input_tokens": write, "ephemeral_1h_input_tokens": write_1h}, "output_tokens": out}}
    if stop:
        msg["stop_reason"] = "end_turn"
    return {"type": "assistant", "message": msg}


def put(path, lines):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(x) + "\n" for x in lines))


def agent(session, name, label, lines):
    d = session / "subagents"
    put(d / f"agent-{name}.jsonl", lines)
    (d / f"agent-{name}.meta.json").write_text(json.dumps({"description": label}))


def tally(session, tbl=table):
    out = subprocess.run([sys.executable, "-I", str(scripts / "token_tally.py"), "--session-dir", str(session), "--table", str(tbl)],
                         capture_output=True, text=True)
    return out.returncode, out.stdout, out.stderr


def result(session, tbl=table):
    rc, out, err = tally(session, tbl)
    assert rc == 0, (rc, err)
    return json.loads(out)


tests = []


def test(fn):
    tests.append(fn)
    return fn


@test
def one_session_totals_its_own_calls_and_every_subagents_by_model():
    s = tmp / "sess-1"
    put(s.with_suffix(".jsonl"), [call("p1", O, 100, True, inp=2000, read=10_000), {**call("sc", O, 9, True), "isSidechain": True}])
    agent(s, "w", "m2.s2 worker", [call("a", S, 500, True, inp=1_000_000, read=2_000_000, write=100_000, write_1h=50_000)])
    agent(s, "r", "m2.s3 worker", [call("b", H, 1000, True, inp=1_000_000)])
    out = result(s)
    assert out["session"] == "sess-1" and out["output_estimated"] is False and out["unpriced"] == [], out
    sonnet = out["models"][S]
    assert sonnet == {"input": 1_000_000, "cache_read": 2_000_000, "cache_write": 150_000, "output": 500, "usd": 2.0 + 0.4 + 0.25 + 0.2 + 0.005}, sonnet
    assert out["models"][O]["input"] == 2000 and out["models"][O]["output"] == 100, out["models"][O]  # the sidechain copy isn't counted twice
    assert out["models"][O]["usd"] == round((2000 * 10 + 10_000 * 1 + 100 * 50) / 1e6, 4)
    assert out["models"][H]["usd"] == round(1.0 + 1000 * 5 / 1e6, 4)  # a dated id prices by its family
    assert out["usd"] == round(sum(m["usd"] for m in out["models"].values()), 4), out


@test
def one_row_per_subagent_names_the_model_it_ran_on():
    s = tmp / "sess-2"
    agent(s, "w", "m2.s2 worker", [call("a", S, 100, True)])
    agent(s, "x", "m2.s2 worker", [call("b", O, 100, True)])  # a retry that reused the label and ran on another model
    rows = result(s)["agents"]
    assert sorted((r["label"], r["model"]) for r in rows) == [("m2.s2 worker", O), ("m2.s2 worker", S)], rows
    assert all(r["usd"] > 0 for r in rows)
    out = result(s)
    assert "rows" not in out and out["models"].keys() == {S, O}


@test
def a_nested_subagent_folder_and_a_missing_label_still_count():
    s = tmp / "sess-3"
    put(s / "subagents" / "workflows" / "wf_1" / "agent-deep.jsonl", [call("a", S, 10, True)])
    out = result(s)
    assert out["models"][S]["output"] == 10 and out["agents"][0]["label"] == "deep", out


@test
def a_call_without_a_stop_reason_line_is_estimated_at_1000_output_tokens():
    s = tmp / "sess-4"
    agent(s, "w", "m2.s2 worker", [call("a", O, 3, False), call("a", O, 5, False), call("b", O, 700, False), call("b", O, 700, True)])
    out = result(s)
    assert out["output_estimated"] is True and out["models"][O]["output"] == 1000 + 700, out
    assert out["models"][O]["input"] == 2000  # one call per message id: two ids, 1000 input each


@test
def a_model_with_no_rate_is_listed_and_left_out_of_the_total():
    s = tmp / "sess-5"
    agent(s, "w", "m2.s2 worker", [call("a", "claude-mystery-1", 100, True), call("b", S, 100, True, inp=1_000_000)])
    out = result(s)
    assert out["unpriced"] == ["claude-mystery-1"] and out["models"]["claude-mystery-1"]["usd"] is None, out
    assert out["usd"] == out["models"][S]["usd"] and any(r["usd"] is None for r in out["agents"]), out


@test
def an_empty_or_missing_session_totals_nothing():
    out = result(tmp / "sess-6")
    assert out["usd"] == 0 and out["models"] == {} and out["agents"] == [] and out["output_estimated"] is False, out


@test
def the_script_prints_only_json_and_writes_nothing():
    s = tmp / "sess-7"
    agent(s, "w", "m2.s2 worker", [call("a", S, 10, True)])
    before = sorted(p.name for p in tmp.rglob("*"))
    rc, out, err = tally(s)
    assert rc == 0 and not err and out.lstrip().startswith("{"), (rc, out, err)
    assert sorted(p.name for p in tmp.rglob("*")) == before


@test
def the_real_price_table_loads_and_prices_the_pickers_models():
    s = tmp / "sess-8"
    agent(s, "w", "m2.s2 worker", [call("a", "claude-opus-5-5", 10, True), call("b", "claude-haiku-5-5", 10, True), call("c", "claude-sonnet-5-5", 10, True)])
    out = result(s, real_table)
    assert out["unpriced"] == [] and out["usd"] > 0, out


@test
def a_table_with_no_price_section_fails():
    bad = tmp / "empty.md"
    bad.write_text("# nothing\n")
    rc, _, err = tally(tmp / "sess-1", bad)
    assert rc != 0 and "Model price table" in err, (rc, err)


failed = 0
for fn in tests:
    try:
        fn()
        print(f"ok   {fn.__name__}")
    except AssertionError as e:
        failed += 1
        print(f"FAIL {fn.__name__}: {e}")
print(f"{len(tests) - failed}/{len(tests)} passed")
sys.exit(1 if failed else 0)
