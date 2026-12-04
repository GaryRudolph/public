#!/usr/bin/env python3
"""Tests for check_wave.py against throwaway git repos. Usage: test_check_wave.py <scripts-dir>"""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

tool = Path(sys.argv[1]).resolve() / "check_wave.py"
tmp = Path(tempfile.mkdtemp())
# Fixture repos read only their own config: the host's hooks, signing and includes
# (a runner sets core.hooksPath) would change the commits under test.
os.environ.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")


def sh(d, *a):
    return subprocess.run(["git", "-C", str(d), *a], check=True, capture_output=True, text=True).stdout.strip()


def repo(name):
    d = tmp / name
    d.mkdir()
    sh(d, "init", "-q", "-b", "main")
    sh(d, "config", "user.email", "t@example.com")
    sh(d, "config", "user.name", "T")
    (d / ".gitignore").write_text(".scratch/\n")
    sh(d, "add", "-A")
    sh(d, "commit", "-q", "-m", "init")
    return d


def commit(d, path, msg):
    (d / path).write_text(path + "\n")
    sh(d, "add", path)
    sh(d, "commit", "-q", "-m", msg)


def run(*a):
    r = subprocess.run([sys.executable, "-I", str(tool), *map(str, a)], capture_output=True, text=True)
    return r.returncode, json.loads(r.stdout)


def group(d, steps, frm):
    return json.dumps({"id": f"{d.name} x", "workdir": str(d), "steps": steps, "from": frm})


GOOD = "m1.s1 Add one\n\nBody.\n\nAssisted-by: Claude Code\nClaude-Session: https://example.com/s"
a, b, idle = repo("a"), repo("b"), repo("idle")
code, snap = run("snapshot", a, b, idle)
assert code == 0, snap
(tmp / "snap.json").write_text(json.dumps(snap))
base_a, base_b = sh(a, "rev-parse", "HEAD"), sh(b, "rev-parse", "HEAD")
commit(a, "one.txt", GOOD)
commit(b, "two.txt", "m1.s2 Add two\nBody with no blank line")
cases = []

code, out = run("check", "--snapshot", tmp / "snap.json", "--group", group(a, ["m1.s1"], base_a), "--group", group(b, ["m1.s2"], base_b))
ga, gb = out["groups"]
cases.append(("a good commit passes and reports its HEAD", not ga["problems"] and ga["to"] == sh(a, "rev-parse", "--short", "HEAD") and not out["others"]))
p = " ".join(gb["problems"])
cases.append(("a body with no blank line after the subject fails", code == 1 and "no blank line" in p))
code, out = run("check", "--snapshot", tmp / "snap.json", "--group", group(a, ["m1.s1", "m1.s3"], base_a), "--group", group(b, ["m1.s2"], base_b))
cases.append(("a step with no commit fails", code == 1 and "m1.s3 has no commit" in " ".join(out["groups"][0]["problems"])))
code, out = run("check", "--snapshot", tmp / "snap.json", "--group", group(a, ["m1.s9"], base_a), "--group", group(b, ["m1.s2"], base_b))
cases.append(("a commit for another step fails (a stale from)", code == 1 and "does not start with one of m1.s9" in " ".join(out["groups"][0]["problems"])))
(a / "stray.txt").write_text("x")
code, out = run("check", "--snapshot", tmp / "snap.json", "--group", group(a, ["m1.s1"], base_a), "--group", group(b, ["m1.s2"], base_b))
cases.append(("a new uncommitted path fails", code == 1 and "stray.txt" in " ".join(out["groups"][0]["problems"])))
(a / "stray.txt").unlink()
(idle / "edit.txt").write_text("x")
code, out = run("check", "--snapshot", tmp / "snap.json", "--group", group(a, ["m1.s1"], base_a), "--group", group(b, ["m1.s2"], base_b))
cases.append(("an edit in a directory with no group fails", code == 1 and out["others"]))
nog = repo("noignore")
(nog / ".gitignore").write_text("")
code, out = run("snapshot", nog)
cases.append(("snapshot flags a .scratch/ that is not ignored", code == 1 and out["problems"]))
cases.append(("v6: a snapshot records HEAD and dirty paths only, no tree object", all(set(v) == {"head", "dirty"} for v in snap["dirs"].values())))

# ---- m2.s9: a step's ID is plan_state.py's m{N}.s{K}, never the heading's bare s{K} ----
bare = repo("bare")
(tmp / "sb.json").write_text(json.dumps(run("snapshot", bare)[1]))
bare_from = sh(bare, "rev-parse", "HEAD")
commit(bare, "b.txt", "s2 Add b\n\nAssisted-by: Claude Code")
code, out = run("check", "--snapshot", tmp / "sb.json", "--group", group(bare, ["m1.s2"], bare_from))
p = " ".join(out["groups"][0]["problems"])
cases.append(("a commit under the heading's bare s2 for step m1.s2 fails", code == 1 and "does not start with one of m1.s2" in p and "m1.s2 has no commit" in p))
code, out = run("check", "--snapshot", tmp / "sb.json", "--group", group(bare, ["s2"], bare_from))
cases.append(("a bare s2 is the ID in a plan with no milestones", code == 0 and not out["groups"][0]["problems"]))

# ---- attribution is the harness's business: trailers are neither required nor banned ----
tr = repo("trailers")
(tmp / "st.json").write_text(json.dumps(run("snapshot", tr)[1]))
tr_from = sh(tr, "rev-parse", "HEAD")
commit(tr, "t1.txt", "m1.s1 Add t1\n\nBody.")
commit(tr, "t2.txt", "m1.s2 Add t2\n\nBody.\n\nCo-authored-by: Someone <someone@example.com>")
code, out = run("check", "--snapshot", tmp / "st.json", "--group", group(tr, ["m1.s1", "m1.s2"], tr_from))
cases.append(("commits with no trailers, or a Co-authored-by trailer, pass", code == 0 and not out["groups"][0]["problems"]))

# ---- v4: fix-ups in the repo that holds a tracked plan, and a leftover path checked again ----

T = "\n\nAssisted-by: Claude Code"
pr = repo("planrepo")
(pr / "specs" / "handoffs").mkdir(parents=True)
plan_p, hand_p = pr / "specs/handoffs/plan-x.md", pr / "specs/handoffs/handoff-x.md"
plan_p.write_text("plan\n")
hand_p.write_text("handoff\n")
sh(pr, "add", "-A")
sh(pr, "commit", "-q", "-m", "start plan-x")
frm = sh(pr, "rev-parse", "--short", "HEAD")
commit(pr, "a.txt", "m1.s4 Add a" + T)                       # wave 2 leaves m1.s5 without a commit
plan_p.write_text("plan\nreview wave-2 ...: CONCERNS - check_wave.py: step m1.s5 has no commit\n")
hand_p.write_text("handoff\nnext: 2-fix\n")
sh(pr, "add", "specs")
sh(pr, "commit", "-q", "-m", "update plan-x and its handoff after wave 2" + T)
book = sh(pr, "rev-parse", "--short=7", "HEAD")
code, snap3 = run("snapshot", pr)
(tmp / "snap3.json").write_text(json.dumps(snap3))
commit(pr, "b.txt", "m1.s5 Add b" + T)                       # the fix-up, exactly as told
fix = json.dumps({"id": "planrepo m1 s4-s5", "workdir": str(pr), "steps": ["m1.s4", "m1.s5"], "from": frm})
rec = tmp / "run-fix.json"
rec.write_text(json.dumps({"args": {"plan": {"name": "plan-x", "path": str(plan_p)}},
                           "result": {"groups": [json.loads(fix)]}}))
code, out = run("check", "--snapshot", tmp / "snap3.json", "--run", rec)
g = out["groups"][0]
cases.append(("a fix-up range that spans the parent's plan and handoff commit passes", code == 0 and g["bookkeeping"] == [book] and not g["problems"]))
code, out = run("check", "--snapshot", tmp / "snap3.json", "--group", fix)
cases.append(("without the plan path, that commit fails the subject check", code == 1 and book in " ".join(out["groups"][0]["problems"])))
plan_p.write_text("plan, edited by a worker\n")
commit(pr, "c.txt", "m1.s5 Add c")
sh(pr, "add", "specs")
sh(pr, "commit", "-q", "--amend", "-m", "m1.s5 Add c" + T)    # a step commit that also edits the plan
code, out = run("check", "--snapshot", tmp / "snap3.json", "--run", rec)
cases.append(("a step commit that also edits the plan fails", code == 1 and "touches the plan" in " ".join(out["groups"][0]["problems"])))
sh(pr, "reset", "-q", "--hard", "HEAD~2")
sh(pr, "commit", "-q", "--amend", "-m", "m1.s4 Add a" + T)    # a message fix-up that amended the bookkeeping commit
code, out = run("check", "--snapshot", tmp / "snap3.json", "--run", rec)
cases.append(("a step subject on a plan-only commit fails", code == 1 and "touches the plan" in " ".join(out["groups"][0]["problems"])))

lo = repo("leftover")
code, s0 = run("snapshot", lo)                                # before wave 2
(tmp / "s0.json").write_text(json.dumps(s0))
lo_from = sh(lo, "rev-parse", "--short", "HEAD")
commit(lo, "a.txt", "m1.s4 Add a" + T)
(lo / "out.log").write_text("junk\n")                        # wave 2 leaves a build output behind
lg = json.dumps({"id": "leftover m1 s4", "workdir": str(lo), "steps": ["m1.s4"], "from": lo_from})
code, s1 = run("snapshot", lo)                                # the fresh snapshot before the fix-up
(tmp / "s1.json").write_text(json.dumps(s1))
code, out = run("check", "--snapshot", tmp / "s1.json", "--group", lg)
cases.append(("without a baseline, a fix-up that did nothing hides the leftover path", code == 0))
code, out = run("check", "--snapshot", tmp / "s1.json", "--baseline", tmp / "s0.json", "--group", lg)
cases.append(("with the fixed wave's snapshot as baseline, the leftover path still fails", code == 1 and "out.log" in " ".join(out["groups"][0]["problems"])))
(lo / "out.log").unlink()
code, out = run("check", "--snapshot", tmp / "s1.json", "--baseline", tmp / "s0.json", "--group", lg)
cases.append(("once the fix-up removes it, the check passes", code == 0))

# ---- m2.s2: the plan's repo with no group, and the scope breaches that stop ----

hold = repo("holder")                                       # the plan's repo; this wave runs only in another directory
(hold / "specs" / "handoffs").mkdir(parents=True)
hp, hh = hold / "specs/handoffs/plan-y.md", hold / "specs/handoffs/handoff-y.md"
hp.write_text("plan\n")
hh.write_text("handoff\n")
sh(hold, "add", "-A")
sh(hold, "commit", "-q", "-m", "start plan-y")
work = repo("work")
code, s4 = run("snapshot", hold, work)
(tmp / "s4.json").write_text(json.dumps(s4))
wfrom = sh(work, "rev-parse", "--short", "HEAD")
commit(work, "w.txt", "m1.s1 Add w" + T)
hp.write_text("plan\nm1.s1 (done)\n")
hh.write_text("handoff\nwave 1 done\n")
sh(hold, "add", "specs")
sh(hold, "commit", "-q", "-m", "update plan-y and its handoff after wave 1" + T)   # the parent's bookkeeping, then a second check
wg = json.dumps({"id": "work m1 s1", "workdir": str(work), "steps": ["m1.s1"], "from": wfrom})
code, out = run("check", "--snapshot", tmp / "s4.json", "--plan", hp, "--group", wg)
cases.append(("the parent's bookkeeping commit in the plan's repo with no group passes", code == 0 and not out["others"]
              and list(out["bookkeeping"].values()) == [[sh(hold, "rev-parse", "--short=7", "HEAD")]]))
code, out = run("check", "--snapshot", tmp / "s4.json", "--group", wg)
cases.append(("without the plan path it is a change in a directory with no group", code == 1 and out["others"] and out["scope"]))
commit(hold, "x.txt", "m1.s1 Add x" + T)
code, out = run("check", "--snapshot", tmp / "s4.json", "--plan", hp, "--group", wg)
cases.append(("a step commit in the plan's repo with no group is still a scope breach", code == 1 and out["others"] and out["scope"]))
sh(hold, "reset", "-q", "--hard", "HEAD~1")
code, out = run("check", "--snapshot", tmp / "s4.json", "--plan", hp, "--group", wg.replace(wfrom, "1234567"))
cases.append(("a from that is not an ancestor is listed under scope", code == 1 and out["groups"][0]["scope"]
              and any("not an ancestor" in x for x in out["scope"])))
(work / "left.txt").write_text("x")
code, out = run("check", "--snapshot", tmp / "s4.json", "--plan", hp, "--group", wg)
cases.append(("a new uncommitted path is listed under uncommitted, not scope", code == 1 and out["groups"][0]["uncommitted"] == ["left.txt"]
              and not out["scope"]))

failed = [n for n, ok in cases if not ok]
for n, ok in cases:
    print(("ok   " if ok else "FAIL ") + n)
print(f"{len(cases) - len(failed)}/{len(cases)} passed")
sys.exit(1 if failed else 0)
