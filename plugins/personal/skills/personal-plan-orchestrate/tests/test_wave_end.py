#!/usr/bin/env python3
"""Tests for wave_end.py against throwaway repos with a bare origin.
Usage: test_wave_end.py <scripts-dir> <plan-models.md>"""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

scripts, table = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
sys.path.insert(0, str(scripts))
from orchestrate_gate import handoff_problem  # noqa: E402

tmp = Path(tempfile.mkdtemp()).resolve()  # resolved: macOS temp dirs sit behind a /var symlink, and git reports the real path
# Fixture repos read only their own config: the host's hooks, signing and includes would change the commits under test.
os.environ.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1", WAVE_END_RETRY_DELAY="0")
PY = [sys.executable, "-I"]
GATED_NONE = "  mode: gated | proposed gated (harness=claude-code runner=none) | guard 2x | confirmed 2026-10-06 session s1: gated"
GATED_CLOUD = GATED_NONE.replace("runner=none", "runner=cloud")
TRAILER = "Reviewed-by: Someone"  # a trailer the parent may ask for; the script adds none by itself
SHAPE = "## Shape\n\nCreates:\n- `src/a.py` — no module owns it\nModifies:\n- `src/b.py`\n\n"


def sh(d, *a):
    return subprocess.run(["git", "-C", str(d), *map(str, a)], check=True, capture_output=True, text=True).stdout.strip()


def init(path, name):
    d = path / name
    d.mkdir(parents=True)
    sh(d, "init", "-q", "-b", "main")
    sh(d, "config", "user.email", "t@example.com")
    sh(d, "config", "user.name", "T")
    (d / ".gitignore").write_text(".scratch/\n")
    return d


COST = "**Cost (API-equiv, Claude Code models)**\n\n| wave | expected tokens | expected $ |\n|---|---|---|\n| 1 [exec] m1 s1-s2 | ~1M | ~$0.10 |\n| 2 [exec] m1 s3 | ~1M | ~$0.10 |\n| **Total** | ~2M | ~$0.20 |\n\n"


def plan_text(mode, waves=2, shape=False, tokens="", cost=False):
    steps = "--- WAVE 1 [exec] ---\n#### ⬜ s1 - [exec] One\nDo one thing.\n\n#### ⬜ s2 - [exec] Two\nDo two things.\n"
    if waves == 2:
        steps += "\n--- WAVE 2 [exec] ---\n#### ⬜ s3 - [exec] Three\nDo three things.\n"
    return (f"```\n--- KICKOFF: begin orchestration at [deep] ---\n\n  Status: 0/{waves} groups done | last review: — | current: m1 s1-s2 [exec] | "
            f"updated 2026-12-01\n\n  review: every-wave (log-only)\n{mode}\n```\n\n" + (COST if cost else "") + "# Plan: demo\n\n" + (SHAPE if shape else "")
            + f"## m1 - Files\n\n{steps}\n## Review log\n\n## Token log\n\n{tokens}")


def world(name, mode=GATED_NONE, waves=2, shape=False, remote=True, tokens="", others=(), cost=False):
    root = tmp / name
    work = init(root, "work")
    hd = work / "specs/handoffs"
    hd.mkdir(parents=True)
    plan = hd / "plan-demo-owl.md"
    plan.write_text(plan_text(mode, waves, shape, tokens, cost))
    (hd / "handoff-demo-owl.md").write_text("# Handoff: demo-owl\n\nBranch: feature/x\n\n## Decisions so far\n\n- none yet\n")
    sh(work, "add", "-A")
    sh(work, "commit", "-q", "-m", "init")
    sh(work, "switch", "-q", "-c", "feature/x", "--no-track")
    origin = root / "origin.git"
    if remote:
        sh(root, "init", "-q", "--bare", origin)
        sh(work, "remote", "add", "origin", origin)
        sh(work, "push", "-q", "-u", "origin", "feature/x")
    extra = {n: init(root, n) for n in others}
    for d in extra.values():
        sh(d, "add", "-A")
        sh(d, "commit", "-q", "-m", "init")
    snap = subprocess.run(PY + [str(scripts / "check_wave.py"), "snapshot", str(work), *map(str, extra.values())], capture_output=True, text=True)
    (root / "snap.json").write_text(snap.stdout)
    base = sh(work, "rev-parse", "--short", "HEAD")
    group = {"id": "work m1 s1-s2", "workdir": str(work), "steps": ["m1.s1", "m1.s2"], "from": base, }
    return SimpleNamespace(root=root, work=work, plan=plan, handoff=hd / "handoff-demo-owl.md", origin=origin, snap=root / "snap.json",
                           base=base, group=group, extra=extra)


def commit(d, path, msg):
    (d / path).write_text(path + "\n")
    sh(d, "add", path)
    sh(d, "commit", "-q", "-m", msg)


def step(d, sid, title, path):
    commit(d, path, f"{sid} {title}\n\nBody.")


def wave_end(w, reviews, groups=None, extra=()):
    argv = PY + [str(scripts / "wave_end.py"), "--plan", str(w.plan), "--snapshot", str(w.snap), "--date", "2026-12-03"]
    for g in groups or [w.group]:
        argv += ["--group", json.dumps(g)]
    for r in reviews:
        argv += ["--review", json.dumps(r)]
    r = subprocess.run(argv + list(extra), capture_output=True, text=True)
    return r.returncode, json.loads(r.stdout)


PASS = {"id": "work m1 s1-s2", "verdict": "PASS", "note": "matches the spec"}
cases = []


def good(name, **kw):
    w = world(name, **kw)
    step(w.work, "m1.s1", "One", "one.txt")
    step(w.work, "m1.s2", "Two", "two.txt")
    return w


# 1. A clean unit: every mechanical edit, one bookkeeping commit, pushed, and the gate hook's handoff check passes.
w = good("clean")
to = sh(w.work, "rev-parse", "--short", "HEAD")
code, out = wave_end(w, [PASS])
plan, handoff = w.plan.read_text(), w.handoff.read_text()
files = sorted(sh(w.work, "show", "--name-only", "--format=", "HEAD").split("\n"))
cases.append(("a clean unit exits 0 with no attention", code == 0 and out["ok"] and out["attention"] == []))
cases.append(("steps are marked done and flipped to the check emoji", "#### ✅ s1 - [exec] One (done)" in plan and "#### ✅ s2 - [exec] Two (done)" in plan
              and "#### ⬜ s3 - [exec] Three\n" in plan and out["groups"][0]["marked"] == ["m1.s1", "m1.s2"]))
cases.append(("the Review log line is exact, its range from the checker", f"review wave-1 (work m1 s1-s2) {w.base}..{to}: PASS - matches the spec - 2026-12-03\n" in plan))
cases.append(("the Status line counts waves and names the next unit",
              "  Status: 1/2 groups done | last review: wave-1 PASS | current: m1 s3 [exec] | updated 2026-12-03\n" in plan))
cases.append(("the handoff gets the mechanical block and keeps its prose", "<!-- wave_end:begin" in handoff and "Progress: 1/2 waves done, 2/3 steps." in handoff
              and "Next: m1 s3 [exec]." in handoff and f"{w.base}..{to}: PASS" in handoff and "Branch: work (plan) feature/x." in handoff
              and "## Decisions so far" in handoff and handoff.startswith("# Handoff: demo-owl\n")))
cases.append(("the handoff sends a new session to resume.md, which holds the resume steps",
              "it resumes at the skill's resume.md." in handoff and "loop.md" not in handoff))
cases.append(("one commit holds the plan and the handoff only, with no step ID and no trailer of its own",
              files == sorted(["specs/handoffs/plan-demo-owl.md", "specs/handoffs/handoff-demo-owl.md"])
              and sh(w.work, "log", "-1", "--format=%s") == "plan: wave 1 reviewed (PASS)"
              and "-by:" not in sh(w.work, "log", "-1", "--format=%B")))
cases.append(("it is pushed, and the gate hook finds the handoff fresh",
              out["pushed"][str(w.work)]["ok"] and sh(w.origin, "rev-parse", "feature/x") == sh(w.work, "rev-parse", "HEAD")
              and handoff_problem(str(w.plan)) is None))
cases.append(("it ends with the next action: launch wave 2 with a snapshot path",
              out["next"]["action"]["do"] == "launch" and out["next"]["action"]["unit"]["label"] == "2"
              and out["next"]["action"]["snapshot"]["path"].endswith("orchestrate-plan-demo-owl-2-snapshot.json")))
code2, out2 = wave_end(w, [PASS])
cases.append(("a second run on the same unit is refused and writes nothing", code2 == 2 and "recorded" in out2["refused"]
              and sh(w.work, "rev-parse", "--short", "HEAD") == out["commit"] and sh(w.work, "status", "--porcelain") == ""))

# 2. A failed check is written down as the documented CONCERNS line, the steps are still done, and the fix-up follows from the log.
w = world("failed")
step(w.work, "m1.s1", "One", "one.txt")
code, out = wave_end(w, [PASS])
plan = w.plan.read_text()
cases.append(("a failed check writes a check_wave.py CONCERNS line ending review PASS", code == 0
              and "CONCERNS - check_wave.py: step m1.s2 has no commit; review PASS - 2026-12-03" in plan))
cases.append(("a failed check still marks the group's steps done", "#### ✅ s1 - [exec] One (done)" in plan and "#### ✅ s2 - [exec] Two (done)" in plan))
cases.append(("the failure comes back as a fact, and plan_state asks at gate 1 for a check failure",
              any("check failed" in x for x in out["attention"]) and out["next"]["action"]["do"] == "ask"
              and out["next"]["action"]["ask"]["status"] == "BLOCKED at gate 1" and out["next"]["state"]["next"]["label"] == "1-fix"))

# 3. A CONCERNS verdict passes through; plan_state then offers the fix-up with its baseline and the group's own from.
w = good("concerns", mode=GATED_CLOUD)
to = sh(w.work, "rev-parse", "--short", "HEAD")
code, out = wave_end(w, [{**PASS, "verdict": "CONCERNS", "note": "s2 skips the log-only note"}])
act = out["next"]["action"]
cases.append(("a CONCERNS verdict is logged as given and returned as attention",
              f"{w.base}..{to}: CONCERNS - s2 skips the log-only note - 2026-12-03" in w.plan.read_text()
              and out["attention"] == ["work m1 s1-s2: review CONCERNS: s2 skips the log-only note"]))
cases.append(("the fix-up is the next unit, with its baseline and the wave's from",
              act["do"] == "launch" and act["unit"]["label"] == "1-fix" and act["snapshot"]["baseline"]["path"].endswith("orchestrate-plan-demo-owl-1-snapshot.json")
              and act["launch"]["args"]["groups"][0]["from"] == w.base and act["launch"]["args"]["groups"][0]["id"] == "work m1 s1-s2"))

# 3b. The fix-up unit: its range holds the earlier bookkeeping commit, the check skips it, and a PASS ends the streak.
step(w.work, "m1.s2", "Fix the log-only note", "two-fix.txt")
fix_to = sh(w.work, "rev-parse", "--short", "HEAD")
code, out = wave_end(w, [{**PASS, "note": "the note is there now"}], extra=["--baseline", str(w.snap), "--lease"])
plan = w.plan.read_text()
cases.append(("a fix-up passes its check across the bookkeeping commit and is labeled N-fix",
              code == 0 and out["attention"] == [] and f"review wave-1-fix (work m1 s1-s2) {w.base}..{fix_to}: PASS - the note is there now - 2026-12-03" in plan
              and out["check"]["groups"][0]["bookkeeping"] and sh(w.work, "log", "-1", "--format=%s") == "plan: wave 1-fix reviewed (PASS)"))
cases.append(("a PASS ends the streak: the next unit is wave 2, and the fix-up marked no step twice",
              out["next"]["action"]["unit"]["label"] == "2" and out["groups"][0]["marked"] == [] and plan.count("(done)") == 2
              and "Status: 1/2 groups done | last review: wave-1-fix PASS" in plan))

w = good("trailer")
code, out = wave_end(w, [PASS], extra=["--trailer", TRAILER])
cases.append(("--trailer ends the bookkeeping commit's message", sh(w.work, "log", "-1", "--format=%B").rstrip().endswith(TRAILER)))

# 4. A worker's disclosed breach prefixes the note and is returned as attention.
w = good("disclosed")
code, out = wave_end(w, [{**PASS, "disclosed": "ran git push, blocked", "note": "fine"}], extra=["--passed", "gate 4"])
line = out["groups"][0]["line"]
cases.append(("a disclosed breach is a CONCERNS line that starts worker disclosed, with the checkpoints last",
              "CONCERNS - worker disclosed: ran git push, blocked; review PASS: fine; passed unattended: gate 4 - 2026-12-03" in line
              and any("worker disclosed" in x for x in out["attention"]) and "| passed unattended: gate 4" in w.plan.read_text()))

w = good("escalated")
code, out = wave_end(w, [PASS], extra=["--passed", "gate 4", "--escalated", "step-up to [exec]; Opus agreed", "--escalated", "gate 2 question drafted"])
line = out["groups"][0]["line"]
cases.append(("--escalated is logged after the checkpoints, once per call, and plan_state reads it back",
              line.endswith("; passed unattended: gate 4; escalated: step-up to [exec], Opus agreed; escalated: gate 2 question drafted - 2026-12-03")
              and [e["reason"] for e in out["next"]["state"]["escalations"]] == ["step-up to [exec], Opus agreed", "gate 2 question drafted"]))

# 5. A group with no review keeps its steps open and gets no line (two repos, one group reviewed).
w = world("multi", others=["other"])
step(w.work, "m1.s1", "One", "one.txt")
a = {**w.group, "id": "work m1 s1", "steps": ["m1.s1"]}
b = {"id": "other m1 s2", "workdir": str(w.extra["other"]), "steps": ["m1.s2"], "from": sh(w.extra["other"], "rev-parse", "--short", "HEAD"), }
code, out = wave_end(w, [{**PASS, "id": "work m1 s1"}], groups=[a, b])
plan = w.plan.read_text()
cases.append(("an unreviewed group stays open with no line", code == 0 and out["unreviewed"] == ["other m1 s2"] and "✅ s1" in plan and "⬜ s2" in plan
              and "(other m1 s2)" not in plan and any("no --review" in x for x in out["attention"])))
cases.append(("the next unit is the open rest of the wave", out["next"]["action"]["unit"]["steps"] == ["m1.s2"]))

# 5b. An unreviewed group whose directory moved is flagged UNREVIEWED on Status.
w = world("multi2", others=["other"])
step(w.work, "m1.s1", "One", "one.txt")
step(w.extra["other"], "m1.s2", "Two", "two.txt")
a2 = {**w.group, "id": "work m1 s1", "steps": ["m1.s1"]}
b2 = {"id": "other m1 s2", "workdir": str(w.extra["other"]), "steps": ["m1.s2"], "from": sh(w.extra["other"], "rev-parse", "--short", "HEAD~1"), }
code, out = wave_end(w, [{**PASS, "id": "work m1 s1"}], groups=[a2, b2])
cases.append(("an unreviewed group's moved HEAD is marked UNREVIEWED on Status", f"| UNREVIEWED {sh(w.extra['other'], 'rev-parse', '--short', 'HEAD')}\n" in w.plan.read_text()))

# 5c. Two reviewed groups: an escalation lands once, on the unit's first line.
w = world("multi3", others=["other"])
step(w.work, "m1.s1", "One", "one.txt")
step(w.extra["other"], "m1.s2", "Two", "two.txt")
a3 = {**w.group, "id": "work m1 s1", "steps": ["m1.s1"]}
b3 = {"id": "other m1 s2", "workdir": str(w.extra["other"]), "steps": ["m1.s2"], "from": sh(w.extra["other"], "rev-parse", "--short", "HEAD~1"), }
code, out = wave_end(w, [{**PASS, "id": "work m1 s1"}, {**PASS, "id": "other m1 s2"}], groups=[a3, b3], extra=["--escalated", "step-up to [deep]"])
cases.append(("an escalation in a two-group unit is logged and counted once", code == 0 and w.plan.read_text().count("; escalated: step-up to [deep]") == 1
              and len(out["next"]["state"]["escalations"]) == 1))

# 6. Refusals write nothing: scope breach, workstation uncommitted paths, unknown group, no review, unparsable edit.
w = world("scope", others=["idle"])
step(w.work, "m1.s1", "One", "one.txt")
step(w.work, "m1.s2", "Two", "two.txt")
head, before = sh(w.work, "rev-parse", "HEAD"), w.plan.read_text()
(w.extra["idle"] / "edit.txt").write_text("x")
code, out = wave_end(w, [PASS])
cases.append(("an edit in a directory with no group is refused as a scope breach", code == 2 and out["scope"] and "scope breach" in out["refused"]))
cases.append(("a refusal leaves the plan, HEAD and tree untouched",
              w.plan.read_text() == before and sh(w.work, "rev-parse", "HEAD") == head and sh(w.work, "status", "--porcelain") == ""))
(w.extra["idle"] / "edit.txt").unlink()
w = good("ws-dirty")
(w.work / "stray.txt").write_text("x")
code, out = wave_end(w, [PASS])
cases.append(("uncommitted paths on a workstation are refused like a scope breach", code == 2 and out["uncommitted_on_workstation"]))
w = good("runner-dirty", mode=GATED_CLOUD)
(w.work / "stray.txt").write_text("x")
code, out = wave_end(w, [PASS])
cases.append(("on a runner they are an ordinary failed check", code == 0 and "uncommitted paths left behind" in w.plan.read_text()))
w = good("bad-input")
code, out = wave_end(w, [{**PASS, "id": "nope"}])
cases.append(("a review for an unknown group is refused", code == 2 and "nope" in out["refused"]))
code, out = wave_end(w, [{**PASS, "verdict": "WAIVED"}])
cases.append(("WAIVED is never written by the script", code == 2 and "WAIVED" in out["refused"]))
code, out = wave_end(w, [])
cases.append(("no review at all is refused", code == 2 and "nothing to record" in out["refused"]))
head = sh(w.work, "rev-parse", "HEAD")
bad = {**w.group, "id": "work m1\nx"}
code, out = wave_end(w, [{**PASS, "id": bad["id"]}], groups=[bad])
cases.append(("an edit that would leave the plan unparsable writes nothing", code == 2 and "unparsable" in out["refused"] and sh(w.work, "rev-parse", "HEAD") == head
              and sh(w.work, "status", "--porcelain") == ""))

# 6b. Duplicate ids and a fix-up group whose steps are not the repaired wave's are refused, with nothing written.
w = good("dup")
head = sh(w.work, "rev-parse", "HEAD")
code, out = wave_end(w, [PASS], groups=[w.group, {**w.group, "steps": ["m1.s1"]}])
cases.append(("two groups with one id are refused", code == 2 and "share an id" in out["refused"] and sh(w.work, "rev-parse", "HEAD") == head))
w = good("stray-fix")
code, out = wave_end(w, [{**PASS, "verdict": "CONCERNS", "note": "skips the note"}])
head, before = sh(w.work, "rev-parse", "HEAD"), w.plan.read_text()
step(w.work, "m1.s3", "Not in wave 1", "three.txt")
stale = {**w.group, "steps": ["m1.s1", "m1.s3"]}
code, out = wave_end(w, [PASS], groups=[stale], extra=["--baseline", str(w.snap)])
cases.append(("a fix-up group naming a step outside the repaired wave is refused", code == 2 and "not part of the next unit" in out["refused"] and w.plan.read_text() == before))

# 6c. Round-two refusals: an unreviewed group outside the unit, a fix-up with no baseline or the wrong start, pre-existing plan edits.
w = good("extra-group")
head = sh(w.work, "rev-parse", "HEAD")
code, out = wave_end(w, [PASS], groups=[w.group, {**w.group, "id": "work m1 s3", "steps": ["m1.s3"]}])
cases.append(("an unreviewed group from outside the unit is refused too", code == 2 and "not part of the next unit" in out["refused"] and sh(w.work, "rev-parse", "HEAD") == head))
w = good("fix-rules")
code, out = wave_end(w, [{**PASS, "verdict": "CONCERNS", "note": "skips the note"}])
step(w.work, "m1.s2", "Fix the note", "two-fix.txt")
head = sh(w.work, "rev-parse", "HEAD")
code, out = wave_end(w, [PASS])
cases.append(("a fix-up with no --baseline is refused", code == 2 and "--baseline" in out["refused"] and sh(w.work, "rev-parse", "HEAD") == head))
later = {**w.group, "from": sh(w.work, "rev-parse", "--short", "HEAD~1")}
code, out = wave_end(w, [PASS], groups=[later], extra=["--baseline", str(w.snap)])
cases.append(("a fix-up that starts after its recorded range is refused", code == 2 and "recorded" in out["refused"] and sh(w.work, "rev-parse", "HEAD") == head))
code, out = wave_end(w, [PASS], extra=["--baseline", str(w.snap)])
cases.append(("the same fix-up from its recorded start is accepted", code == 0 and "wave-1-fix" in out["groups"][0]["line"]))
w = good("dirty-plan")
w.handoff.write_text(w.handoff.read_text() + "\nthe Owner's own note\n")
code, out = wave_end(w, [PASS])
cases.append(("pre-existing edits to the plan or handoff are refused, not overwritten or committed",
              code == 2 and "uncommitted" in out["refused"] and "the Owner's own note" in w.handoff.read_text() and "(done)" not in w.plan.read_text()))

# 6d. A plan git ignores, in a repo with no working directory, is a plain folder's: written, never committed.
w = world("plain")
outer = init(w.root, "outer")
(outer / ".gitignore").write_text(".scratch/\n")
sh(outer, "add", "-A")
sh(outer, "commit", "-q", "-m", "init")
(outer / ".scratch").mkdir()
pp = outer / ".scratch" / "plan-demo-owl.md"
pp.write_text(w.plan.read_text())
(outer / ".scratch" / "handoff-demo-owl.md").write_text(w.handoff.read_text())
w.plan = pp
w.handoff = outer / ".scratch" / "handoff-demo-owl.md"
step(w.work, "m1.s1", "One", "one.txt")
step(w.work, "m1.s2", "Two", "two.txt")
code, out = wave_end(w, [PASS])
cases.append(("a plain folder's plan is refreshed and never committed or pushed", code == 0 and out["commit"] is None and "(done)" in pp.read_text()
              and sh(outer, "status", "--porcelain") == "" and any("no git repo" in x for x in out["attention"])
              and out["next"]["action"]["snapshot"]["path"].startswith(str(outer / ".scratch")) and str(outer) not in out["next"]["action"]["snapshot"]["command"].split(" snapshot ")[1].split(" > ")[0]))

# 6e. Two same-named working directories keep both branches in the handoff.
w = world("samename")
other = init(w.root / "sub", "work")
sh(other, "add", "-A")
sh(other, "commit", "-q", "-m", "init")
sh(other, "switch", "-q", "-c", "feature/other", "--no-track")
w.snap.write_text(subprocess.run(PY + [str(scripts / "check_wave.py"), "snapshot", str(w.work), str(other)], capture_output=True, text=True).stdout)
step(w.work, "m1.s1", "One", "one.txt")
step(other, "m1.s2", "Two", "two.txt")
a3 = {**w.group, "id": "a m1 s1", "steps": ["m1.s1"]}
b3 = {"id": "b m1 s2", "workdir": str(other), "steps": ["m1.s2"], "from": sh(other, "rev-parse", "--short", "HEAD~1"), }
code, out = wave_end(w, [{**PASS, "id": "a m1 s1"}, {**PASS, "id": "b m1 s2"}], groups=[a3, b3], extra=["--no-push"])
cases.append(("same-named directories both appear in the handoff's Branch line", code == 0 and "feature/x" in w.handoff.read_text() and f"{other} feature/other" in w.handoff.read_text()))

# 6f. Round three: a canary's record holds one group but `next` still names every launched directory; a partial fix-up is refused.
w = world("canary", others=["second"])
step(w.work, "m1.s1", "One", "one.txt")
ga = {**w.group, "id": "work m1 s1", "steps": ["m1.s1"]}
gb = {"id": "second m1 s2", "workdir": str(w.extra["second"]), "steps": ["m1.s2"], "from": sh(w.extra["second"], "rev-parse", "--short", "HEAD"), }
rec = w.root / "run.json"
rec.write_text(json.dumps({"args": {"groups": [ga, gb]}, "result": {"groups": [ga]}}))
argv = PY + [str(scripts / "wave_end.py"), "--plan", str(w.plan), "--snapshot", str(w.snap), "--date", "2026-12-03", "--run", str(rec),
             "--review", json.dumps({**PASS, "id": "work m1 s1"})]
r = subprocess.run(argv, capture_output=True, text=True)
out = json.loads(r.stdout)
cases.append(("after a canary, next still lists every launched directory", r.returncode == 0 and out["next"]["action"]["unit"]["steps"] == ["m1.s2"]
              and sorted(x["path"] for x in out["next"]["action"]["launch"]["workdirs"]) == sorted([str(w.work), str(w.extra["second"])])
              and "groups" not in out["next"]["action"]["launch"]["args"]))
w = good("partial-fix")
code, out = wave_end(w, [{**PASS, "verdict": "CONCERNS", "note": "skips the note"}])
step(w.work, "m1.s2", "Fix the note", "two-fix.txt")
head = sh(w.work, "rev-parse", "HEAD")
code, out = wave_end(w, [PASS], groups=[{**w.group, "steps": ["m1.s2"]}], extra=["--baseline", str(w.snap)])
cases.append(("a fix-up that omits a step of its one-group wave is refused", code == 2 and "omits m1.s1" in out["refused"] and sh(w.work, "rev-parse", "HEAD") == head))

# 6g. Round four: a canary's omitted repo counts for the plan-repo rule, and a baseline must cover every fix-up directory.
w = world("canary-home", others=["second"])
home = w.extra["second"]  # a canary's record omits this repo, but it was launched, so the plan rule must count it
(home / ".scratch").mkdir()
pp = home / ".scratch" / "plan-demo-owl.md"
pp.write_text("x")
sys.path.insert(0, str(scripts))
import plan_state as ps  # noqa: E402
cases.append(("a plan ignored in an omitted canary repo is that repo's once every launched directory counts",
              ps.plan_repo(pp, [str(w.work)]) is None and ps.plan_repo(pp, [str(w.work), str(home)]) == str(home)))
w = good("baseline-dirs")
code, out = wave_end(w, [{**PASS, "verdict": "CONCERNS", "note": "skips the note"}])
step(w.work, "m1.s2", "Fix the note", "two-fix.txt")
head = sh(w.work, "rev-parse", "HEAD")
other_snap = w.root / "other-snap.json"
other_snap.write_text(json.dumps({"dirs": {str(w.root / "elsewhere"): {"head": "x", "dirty": []}}}))
code, out = wave_end(w, [PASS], extra=["--baseline", str(other_snap)])
cases.append(("a baseline that lacks a fix-up group's directory is refused", code == 2 and "lacks" in out["refused"] and sh(w.work, "rev-parse", "HEAD") == head))
junk = w.root / "junk.json"
junk.write_text("[1]")
code, out = wave_end(w, [PASS], extra=["--baseline", str(junk)])
cases.append(("a baseline that is not a snapshot is refused", code == 2 and "not a check_wave.py snapshot" in out["refused"]))
# 6h. Round five: a snapshot taken with problems, or without a group's directory, is refused before anything is written.
w = good("snap-problems")
head = sh(w.work, "rev-parse", "HEAD")
good_snap = json.loads(w.snap.read_text())
w.snap.write_text(json.dumps({**good_snap, "problems": [f"{w.work}: .scratch/ is not gitignored, so worker artifacts would show as untracked"]}))
code, out = wave_end(w, [PASS])
cases.append(("a snapshot taken with problems is refused", code == 2 and ".scratch/ is not gitignored" in out["refused"] and out["problems"]
              and sh(w.work, "rev-parse", "HEAD") == head and "(done)" not in w.plan.read_text()))
w.snap.write_text(json.dumps({"dirs": {str(w.root / "elsewhere"): {"head": "x", "dirty": []}}, "problems": []}))
code, out = wave_end(w, [PASS])
cases.append(("a snapshot that lacks a group's directory is refused", code == 2 and "lacks" in out["refused"]))
w.snap.write_text("[1]")
code, out = wave_end(w, [PASS])
cases.append(("a snapshot that is not a snapshot is refused", code == 2 and "not a check_wave.py snapshot" in out["refused"]))

# 7. Carry-forward: decisions, environment notes and Shape additions go in as the parent gave them, and the next launch quotes them.
w = good("carry", shape=True)
code, out = wave_end(w, [PASS], extra=["--decision", "use the ledger API", "--env", "node 22 only", "--creates", "`src/c.py` — extra helper"])
plan, handoff = w.plan.read_text(), w.handoff.read_text()
args = out["next"]["action"]["launch"]["args"]
cases.append(("--creates lands after the last Creates entry", "- `src/a.py` — no module owns it\n- `src/c.py` — extra helper\nModifies:" in plan))
cases.append(("--decision replaces the placeholder and --env makes its section", "## Decisions so far\n\n- use the ledger API" in handoff and "none yet" not in handoff
              and "## Environment notes\n\n- node 22 only" in handoff))
cases.append(("the next launch args quote them verbatim", args["decisions"] == "- use the ledger API" and args["environment"] == "- node 22 only"
              and out["next"]["action"]["launch"]["args"]["groups"][0]["spec"].startswith("#### ⬜ s3 - [exec] Three")))
w = good("carry-none")
code, out = wave_end(w, [PASS], extra=["--creates", "x"])
cases.append(("--creates with no Shape section is refused", code == 2 and "Shape" in out["refused"]))

# 8. Tokens: lines are appended, a line for the same row and model replaces the earlier one, the tally reads transcripts, misrouting is a fact.
old = "tokens orchestrator-wave-1 work m1 s1-s2 (claude-opus-5-5): input ~1k / cache read ~1k / cache write ~1k 5m / output ~1k | ~$0.10 API-equiv (output est.) session s1\n"
new = old.replace("~$0.10", "~$0.50").replace(" (output est.) session s1", "")
w = good("tokens", tokens=old)
code, out = wave_end(w, [PASS], extra=["--token-line", new.strip()])
log = w.plan.read_text().split("## Token log")[1]
cases.append(("a token line replaces the earlier line of its row and model", log.count("tokens orchestrator-wave-1") == 1 and "~$0.50" in log
              and "~$0.10" not in log and out["next"]["state"]["cost"]["actual"] == 0.5))
sess = tmp / "sess-1"


def agent(name, label, model):
    d = sess / "subagents" / "workflows" / "wf_1"
    d.mkdir(parents=True, exist_ok=True)
    msg = {"id": name, "model": model, "stop_reason": "end_turn", "usage": {"input_tokens": 10, "cache_read_input_tokens": 1000, "output_tokens": 500,
           "cache_creation": {"ephemeral_5m_input_tokens": 100, "ephemeral_1h_input_tokens": 0}}}
    (d / f"agent-{name}.jsonl").write_text(json.dumps({"type": "assistant", "message": msg}) + "\n")
    (d / f"agent-{name}.meta.json").write_text(json.dumps({"description": label}))


agent("w", "Wave 1 of 2 [exec] work m1 s1-s2", "claude-sonnet-5-5")
agent("r", "Review Wave 1 of 2 [exec] work m1 s1-s2", "claude-opus-5-5")
w = good("tally")
code, out = wave_end(w, [PASS], extra=["--session-dir", str(sess), "--table", str(table)])
log = w.plan.read_text().split("## Token log")[1]
cases.append(("the tally's lines go under the Token log", "tokens wave-1 work-m1-s1-s2 (claude-sonnet-5-5)" in log
              and "tokens review-wave-1 work-m1-s1-s2 (claude-opus-5-5)" in log and len(out["tokens"]) == 2 and out["attention"] == []))
agent("w", "Wave 1 of 2 [exec] work m1 s1-s2", "claude-haiku-5-5")
w = good("misrouted")
code, out = wave_end(w, [PASS], extra=["--session-dir", str(sess), "--table", str(table)])
cases.append(("a misrouted agent comes back as attention, with the lines still written", code == 0 and any(x.startswith("MISROUTED") for x in out["attention"])
              and "tokens wave-1" in w.plan.read_text()))
cases.append(("and next stops at gate 1 instead of offering a launch", out["next"]["action"]["do"] == "ask" and out["next"]["action"]["ask"]["status"] == "BLOCKED at gate 1"
              and "MISROUTED" in out["next"]["action"]["reason"]))

# 8b. Over budget: the Status line keeps saying so. A session dir that is not there is refused, not tallied as empty.
w = good("over", cost=True)
code, out = wave_end(w, [PASS], extra=["--token-line", new.strip()])
cases.append(("Status carries the over-expected note once the Token log passes the Cost total", "| over expected: ~$0.50 of ~$0.2\n" in w.plan.read_text()))
w = good("nosess")
code, out = wave_end(w, [PASS], extra=["--session-dir", str(tmp / "nowhere")])
cases.append(("a --session-dir that is not a directory is refused", code == 2 and "not a directory" in out["refused"]))

# 8c. Round four: the synthesized gate 1 for a misrouted agent leads a stop the plan already has.
w = world("mis-stop", mode=GATED_NONE)
step(w.work, "m1.s1", "One", "one.txt")
step(w.work, "m1.s2", "Two", "two.txt")
w.plan.write_text(w.plan.read_text().replace("--- WAVE 2 [exec] ---", "--- WAVE 2 [deep] ---").replace("#### ⬜ s3 - [exec] Three", "#### ⬜ s3 - [deep] Three"))
sh(w.work, "add", "-A")
sh(w.work, "commit", "-q", "-m", "retag wave 2")
code, out = wave_end(w, [PASS], extra=["--session-dir", str(sess), "--table", str(table)])
act = out["next"]["action"]
cases.append(("gate 1 leads an existing stop and needs its own approval", act["do"] == "ask" and act["ask"]["status"] == "BLOCKED at gate 1"
              and [g["gate"] for g in act["ask"]["gates"]][0] == "gate-1" and len(act["ask"]["gates"]) > 1
              and act["launch"]["approved_if_answered"][0] == {"gate": "gate-1", "wave": 2}
              and {"gate": "gate-2", "wave": 2} in act["launch"]["approved_if_answered"]))

# 8d. Round five: a misrouted final wave stops at gate 1 instead of reporting completion.
w = good("mis-final", waves=1)
code, out = wave_end(w, [PASS], extra=["--session-dir", str(sess), "--table", str(table)])
act = out["next"]["action"]
cases.append(("a misrouted final wave is ask at gate 1, not complete", code == 0 and out["next"]["state"]["next"] is None and act["do"] == "ask"
              and act["ask"]["status"] == "BLOCKED at gate 1" and act["ask"]["recorded_wave"] == "1" and "MISROUTED" in act["reason"]
              and "launch" not in act))

# 9. Completion: no next unit, Status says so, the handoff says so, and next is complete.
w = good("done", waves=1)
code, out = wave_end(w, [PASS])
cases.append(("the last wave leaves current as a dash and next as complete", "| current: — |" in w.plan.read_text() and "Next: none, every step is done." in w.handoff.read_text()
              and out["next"]["action"]["do"] == "complete"))

# 10. Git edges: a repo with no remote skips the push, a failing push keeps the commit and says how to retry.
w = good("noremote", remote=False)
code, out = wave_end(w, [PASS])
cases.append(("a repo with no remote commits and skips the push", code == 0 and out["commit"] and out["pushed"][str(w.work)] == {"ok": True, "skipped": "no remote"}))
w = good("pushfail")
sh(w.work, "remote", "set-url", "origin", w.root / "gone.git")
code, out = wave_end(w, [PASS])
p = out["pushed"][str(w.work)]
cases.append(("a failing push exits 1, keeps the commit and gives the retry command", code == 1 and out["commit"] and not p["ok"] and p["attempts"] == 4
              and p["retry"].startswith("git -C") and any("retry:" in x for x in out["attention"])))
w = good("nopush")
code, out = wave_end(w, [PASS], extra=["--no-push"])
cases.append(("--no-push commits only", code == 0 and out["pushed"] == {} and sh(w.origin, "rev-parse", "feature/x") != sh(w.work, "rev-parse", "HEAD")))

failed = [n for n, ok in cases if not ok]
for n, ok in cases:
    print(("ok   " if ok else "FAIL ") + n)
print(f"{len(cases) - len(failed)}/{len(cases)} passed")
sys.exit(1 if failed else 0)
