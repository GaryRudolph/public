#!/usr/bin/env python3
"""Tests for cost_table.py. Usage: test_cost_table.py <scripts-dir> <plan-cost.md>"""

import json
import subprocess
import sys
import tempfile
from pathlib import Path

scripts, table = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
sys.path.insert(0, str(scripts))
import cost_table  # noqa: E402

tmp = Path(tempfile.mkdtemp())
failed = 0


def check(name, ok, detail=""):
    global failed
    print(f"{'ok  ' if ok else 'FAIL'} {name}" + ("" if ok else f": {detail}"))
    failed += not ok


def plan(*waves):
    """A marked plan: each wave is (label, tier, milestone, [(step tag), ...])."""
    out = ["# P", ""]
    for label, tier, ms, tags in waves:
        out += [f"--- WAVE {label} [{tier}] ---", f"## {ms} - M"]
        out += [f"#### s{k} - [{t}] step" for k, t in enumerate(tags, 1)]
        out.append("")
    p = tmp / f"plan{len(list(tmp.iterdir()))}.md"
    p.write_text("\n".join(out))
    return p


def run(p, *args, table_path=table):
    r = subprocess.run([sys.executable, "-I", str(scripts / "cost_table.py"), str(p), "--table", str(table_path), *args],
                       capture_output=True, text=True)
    return r.returncode, r.stdout, r.stderr


def rows(p, *args):
    rc, out, err = run(p, "--json", *args)
    return {r["row"]: r for r in json.loads(out)} if rc == 0 else (rc, err)


# The standard's own example (plan-cost.md "Expected cost", "Example"), which its Cost table section prints.
EXAMPLE = plan(("1", "exec", "m1", ["exec"] * 3), ("2", "deep", "m2", ["deep"]), ("3", "fast", "m3", ["fast"] * 4))
rc, out, err = run(EXAMPLE, "--driver", "model-tiers", "--size", "m2.s1=large",
                   *[a for k in range(1, 5) for a in ("--size", f"m3.s{k}=small")])
check("reproduces plan-cost.md's example Cost table", rc == 0 and out.strip() == """**Cost (API-equiv, Claude Code models)**

| wave | expected tokens | expected $ |
|---|---|---|
| 1 [exec] m1 s1-s3 | ~4.0M | ~$1.6 |
| 2 [deep] m2 s1 | ~6.1M | ~$3.2 |
| 3 [fast] m3 s1-s4 | ~3.7M | ~$0.27 |
| kickoff | ~1.5M | ~$1.0 |
| **Total** | ~15M | ~$6.1 |

Expected values are estimates, good to about 2-3× per wave.""", (rc, out, err))

data = cost_table.load(table)
named = {n for h in cost_table.HARNESS_ROWS.values() for n in h.values()}
named |= set(cost_table.CLAUDE_REVIEW.values()) | {cost_table.AUDIT_ROW}
check("every row the harness map names is an anchor row in plan-cost.md", named <= set(data["anchors"]),
      sorted(named - set(data["anchors"])))
check("sizes and review factor read from the standard",
      data["sizes"] == {"small": 0.3, "medium": 1.0, "large": 3.0} and data["review"] == 0.6, data)

p = plan(("1", "exec", "m1", ["exec"]), ("2", "deep", "m2", ["deep"]))
s, o = rows(p, "--driver", "orchestrate"), rows(p, "--driver", "orchestrate", "--parent", "opus")
check("orchestrator row: kickoff plus a growing share per wave, at the parent's column",
      abs(s["orchestrator"]["tokens"] - (1.5 + 1.1 + 1.26)) < 1e-9 and abs(s["orchestrator"]["dollars"] - (0.50 + 0.48 + 0.54)) < 1e-9
      and abs(o["orchestrator"]["dollars"] - (1.0 + 0.95 + 1.06)) < 1e-9, (s, o))
check("a Sonnet parent adds an escalations row with expected —; Opus doesn't",
      s["escalations"]["tokens"] is None and "escalations" not in o, (s, o))
w = rows(p, "--driver", "orchestrate", "--waits", "2", "--workstation")
check("--workstation adds the start-up, --waits each gate wait",
      abs(w["orchestrator"]["dollars"] - s["orchestrator"]["dollars"] - 0.38 - 2 * 0.40) < 1e-9, (w, s))
r = rows(p, "--driver", "orchestrate", "--reviews", "1=3")
check("--reviews prices one review per working directory",
      abs(r["1 [exec] m1 s1"]["dollars"] - (0.35 + 3 * 0.54)) < 1e-9, r)
g = rows(p, "--driver", "orchestrate", "--harness", "grok-build-desktop")
gx = rows(plan(("1", "xdeep", "m1", ["xdeep"])), "--driver", "orchestrate", "--harness", "grok-build-desktop")
check("orchestrate on Grok Build Desktop reviews inline: the wave row has no review, but an [xdeep] one does",
      abs(g["1 [exec] m1 s1"]["dollars"] - 1.7) < 1e-9 and abs(gx["1 [xdeep] m1 s1"]["dollars"] - (5 + 0.6 * 1.9)) < 1e-9,
      (g, gx))
x = rows(plan(("1", "xdeep", "m1", ["xdeep", "xdeep"])), "--driver", "model-tiers", "--audit", "m1.s1")
check("an audit-shaped [xdeep] step takes the ultracode row, the rest Fable; the review is Opus xhigh",
      abs(x["1 [xdeep] m1 s1-s2"]["dollars"] - (42 + 5 + 0.6 * 1.9)) < 1e-9, x)
f = rows(plan(("1", "exec", "m1", ["exec"]), ("1-fix", "exec", "m1", ["exec"])), "--driver", "model-tiers")
check("a fix-up wave's row is —, and the Total sums only priced rows",
      f["1-fix [exec] m1 s1"]["dollars"] is None and abs(f["**Total**"]["dollars"] - (0.35 + 0.54 + 1.0)) < 1e-9, f)
c = rows(plan(("1", "fast", "m1", ["fast"]), ("2", "exec", "m2", ["exec"])), "--driver", "model-tiers", "--harness", "codex")
check("another harness reviews on its own rows: [exec] after [fast], [deep] after [exec]",
      abs(c["1 [fast] m1 s1"]["dollars"] - (0.018 + 0.6 * 0.33)) < 1e-9
      and abs(c["2 [exec] m2 s1"]["dollars"] - (0.33 + 0.6 * 0.53)) < 1e-9, c)
rc, out, err = run(plan(("1", "xdeep", "m1", ["xdeep"])), "--driver", "model-tiers", "--harness", "codex")
check("a harness with no row for a tier exits 1 and says switch harness", rc == 1 and "switch harness" in err, (rc, err))
rc, out, err = run(EXAMPLE, "--driver", "model-tiers", "--size", "m1.s1=huge")
check("an unknown size exits 1 naming the sizes", rc == 1 and "small, medium, large" in err, (rc, err))
rc, out, err = run(EXAMPLE, "--driver", "model-tiers", "--size", "s1=large")
check("an id that names no step exits 1 and lists the plan's ids", rc == 1 and "no step or wave s1" in err
      and "m1.s1" in err, (rc, err))
unmarked = tmp / "unmarked.md"
unmarked.write_text("# P\n\n## m1 - A\n#### s1 - [exec] a\n")
rc, out, err = run(unmarked, "--driver", "model-tiers")
check("a plan without wave markers exits 1 and says to write them", rc == 1 and "waves --write" in err, (rc, err))
bad = tmp / "bad.md"
bad.write_text("# no tables\n")
rc, out, err = run(EXAMPLE, "--driver", "model-tiers", table_path=bad)
check("a standard without the tables exits 1", rc == 1 and "cost_table:" in err, (rc, err))

print(f"{'all' if not failed else failed} cost_table test(s) {'passed' if not failed else 'failed'}")
sys.exit(1 if failed else 0)
