#!/usr/bin/env python3
"""Offline tests for scripts/walk_state.py."""

import json
import os
import subprocess
import sys
import tempfile

SCRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts", "walk_state.py")
failures = 0


def check(name, ok, detail=""):
    global failures
    print(f"  {'ok  ' if ok else 'FAIL'}  {name}" + ("" if ok else f": {detail}"))
    failures += not ok


def walk(*items, status="Status: 0 of 0 recorded; next x", end=None):
    head = ["# Walk: r1 full review", "", "Source: #45", "Order: decisions first"] + ([status] if status else [])
    head += [end] if end else []
    body = []
    for sid, outcome, *note in items:
        body += ["", f"## {sid} Title of {sid}", "Kind: fix"] + ([f"Outcome: {outcome}"] if outcome else [])
        body += [f"Note: {note[0]}"] if note else []
    return "\n".join(head + body) + "\n"


def run(text, *args):
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "walk-r1-full-fern.md")
        open(p, "w").write(text)
        r = subprocess.run([sys.executable, "-I", SCRIPT, p, *args], capture_output=True, text=True)
        after = open(p).read()
    return r.returncode, json.loads(r.stdout) if r.stdout.strip() else None, r.stderr, after


print("walk_state.py")
rc, s, err, _ = run(walk(("r1.f18", "decided: required test.yml"), ("r1.f17", "pending"), ("r1.f3", "skipped"),
                         ("r1.f4", "pending")))
check("first pass: next is the first pending item, at its place in the whole walk",
      rc == 0 and s["phase"] == "first pass" and s["next"]["id"] == "r1.f17" and s["next"]["position"] == 2
      and s["total"] == 4, (rc, s, err))
check("recorded excludes pending and skipped; counts by outcome",
      s["recorded"] == 1 and s["counts"] == {"decided": 1, "pending": 2, "skipped": 1}, s)
check("the Status line it should carry, and that the file's is stale",
      s["status"] == "Status: 1 of 4 recorded; next r1.f17" and s["status_current"] is False, s)

rc, s, err, _ = run(walk(("a", "fix"), ("b", "skipped"), ("c", "skipped twice"), ("d", "skipped")))
check("second pass: the first skipped item, flagged in the Status line; skipped twice is final",
      s["phase"] == "second pass" and s["next"]["id"] == "b" and s["recorded"] == 2
      and s["status"] == "Status: 2 of 4 recorded; next b (second pass)", s)

rc, s, err, _ = run(walk(("a", "fix"), ("b", "fix: with a"), ("c", "fix: with b"), ("d", "fix"),
                         ("e", "accepted: not a defect, callers never pass it"), end="End: posted #45 comment"))
check("end: no next, at End, the End line read", s["phase"] == "end" and s["next"] is None
      and s["status"] == "Status: 5 of 5 recorded; at End" and s["end"] == "End: posted #45 comment", s)
check("fix groups follow 'with' to the item it names", sorted(map(sorted, s["fix_groups"])) == [["a", "b", "c"], ["d"]],
      s["fix_groups"])
check("a clean walk has no problems", s["problems"] == [], s["problems"])

rc, s, err, _ = run(walk(("a", "accepted"), ("b", "deferred: later"), ("c", "fix: with z"), ("d", None),
                         ("e", "maybe"), ("a", "decided:"), ("f", "fix: soon")))
check("problems: missing reason, no revisit trigger, unknown group, no outcome, outside the table, a duplicate id",
      len(s["problems"]) == 8 and any("a: two items" in p for p in s["problems"])
      and any("revisit when" in p for p in s["problems"]) and any("z, which is not an item" in p for p in s["problems"])
      and any("no Outcome" in p for p in s["problems"]) and any("'maybe' is not in the table" in p for p in s["problems"])
      and any("decided needs its choice" in p for p in s["problems"])
      and any("fix takes no text" in p for p in s["problems"]), s["problems"])

rc, s, err, _ = run(walk(("a", "fix"), ("b", "pendng"), ("c", None)))
check("a misspelled or missing outcome isn't recorded: it's next, so it gets asked",
      s["recorded"] == 1 and s["next"]["id"] == "b" and s["phase"] == "first pass" and s["counts"]["unknown"] == 2, s)

text = walk(("a", "fix"), ("b", "pending"))
rc, s, err, after = run(text, "--write-status")
check("--write-status rewrites only the Status line",
      rc == 0 and after == text.replace("Status: 0 of 0 recorded; next x", "Status: 1 of 2 recorded; next b")
      and s["status_current"] is True, (after, s))
text = walk(("a", "pending"), status=None)
rc, s, err, after = run(text, "--write-status")
check("--write-status adds a Status line under the header when there is none",
      "Order: decisions first\nStatus: 0 of 1 recorded; next a\n" in after, after)
rc, s, err, after = run(walk(("a", "pending"), status="Status: 0 of 1 recorded; next a"), "--write-status")
check("a current Status line is left alone", s["status_current"] is True, s)

rc, s, err, _ = run("# Walk\n\nSource: #1\n\n```\n## x inside a fence\n```\n")
check("no items: exit 1, says why", rc == 1 and "no items" in err, (rc, err))

# A run's milestone file: the items are the ### headings under "## Check-in queue", the rest is ignored.
spec = """# Spec

Status: running, root session_x

## Steps

### m1 - Standards
#### s1 - [deep] Thing
Outcome: not a walk item

## Check-in queue

### C1 Merge #195 (touches AGENTS.md)
Kind: merge
Rec: (a) merge as is
Outcome: decided: merge now
Note: ok

### C2 Which CI image
Kind: decision
Outcome: pending

```
### C9 inside a fence
```

## Decision log

### D1 not an item
Outcome: decided: nope
"""
with tempfile.TemporaryDirectory() as d:
    p = os.path.join(d, "spec.md")
    open(p, "w").write(spec)
    r = subprocess.run([sys.executable, "-I", SCRIPT, p, "--section", "Check-in queue"], capture_output=True, text=True)
    s = json.loads(r.stdout) if r.stdout.strip() else None
    check("--section: items are the ### headings under the section, nothing outside it or inside a fence",
          r.returncode == 0 and s["total"] == 2 and s["recorded"] == 1 and s["next"]["id"] == "C2"
          and s["problems"] == [] and s["end"] is None, (r.returncode, s, r.stderr))
    r = subprocess.run([sys.executable, "-I", SCRIPT, p, "--section", "Check-in queue", "--write-status"],
                       capture_output=True, text=True)
    check("--section refuses --write-status and leaves the file alone",
          r.returncode != 0 and "Status line is the root's" in r.stderr and open(p).read() == spec, (r.returncode, r.stderr))
    r = subprocess.run([sys.executable, "-I", SCRIPT, p, "--section", "Nope"], capture_output=True, text=True)
    check("--section with no such heading: exit 1, says why", r.returncode == 1 and "no section headed" in r.stderr,
          (r.returncode, r.stderr))
    open(p, "w").write("# Spec\n\n## Check-in queue\n\nNothing yet.\n")
    r = subprocess.run([sys.executable, "-I", SCRIPT, p, "--section", "Check-in queue"], capture_output=True, text=True)
    check("--section with an empty queue: exit 1, no items", r.returncode == 1 and "no items under" in r.stderr, r.stderr)

# The run's own milestone file before and after a fold (the orchestrate kit's fixture, when this plugin has the kit):
# folding m1-m3 moves the walked items to the history's `## Check-in items` and leaves the queue's open ones.
skill = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
org = os.path.basename(skill)[:-len("-walk")]
fold = os.path.join(os.path.dirname(skill), f"{org}-plan-orchestrate", "tests", "fixtures", "fold")
if not os.path.isdir(fold):
    # Column 0 and "SKIP:", so CI's skip guard fails the job: a skip here means the fold cases proved nothing.
    print(f"SKIP: personal-walk: the fold fixture: no {org}-plan-orchestrate kit")
else:
    def section_state(path, name):
        r = subprocess.run([sys.executable, "-I", SCRIPT, path, "--section", name], capture_output=True, text=True)
        return r.returncode, json.loads(r.stdout) if r.stdout.strip() else None, r.stderr

    rc, s, err = section_state(os.path.join(fold, "unfolded", "solo-operating-model.md"), "Check-in queue")
    check("the run's own file, unfolded: five walked items and three open, the first open one next",
          rc == 0 and s["total"] == 8 and s["recorded"] == 5 and s["next"]["id"] == "C30" and s["problems"] == [],
          (rc, s, err))
    rc, s, err = section_state(os.path.join(fold, "folded", "solo-operating-model.md"), "Check-in queue")
    check("folded: the queue holds the three open items, the walk resumes at the same one",
          rc == 0 and s["total"] == 3 and s["recorded"] == 0 and s["next"]["id"] == "C30" and s["problems"] == [],
          (rc, s, err))
    rc, s, err = section_state(os.path.join(fold, "folded", "solo-operating-model-history.md"), "Check-in items")
    check("its history's walked items keep their ids and answers, nothing left to ask",
          rc == 0 and s["total"] == 5 and s["recorded"] == 5 and s["phase"] == "end" and s["problems"] == [],
          (rc, s, err))

print("all walk_state tests passed" if not failures else f"{failures} walk_state test(s) failed")
sys.exit(1 if failures else 0)
