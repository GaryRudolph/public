#!/usr/bin/env python3
"""Everything mechanical after one orchestrate dispatch unit returns, in one command.

  wave_end.py --plan P --snapshot S [--baseline B] (--run RECORD | --group JSON)... --review JSON... [options]

It runs check_wave.py check and token_tally.py, then writes the bookkeeping the
parent used to do call by call: marks each reviewed step ` (done)` and flips its
leading checkbox, appends the Review log lines and the token lines, rewrites the
Kickoff Status line, refreshes the mechanical block of the session handoff,
commits the plan and the handoff together and pushes. It decides nothing: a
failed check or a CONCERNS verdict is written down and comes back as a fact in
`attention`; whether it stops, gets a fix-up or goes on is the parent's, from
plan_state.py's gates. It ends by running `plan_state.py next`, so the result
also says what to do next.

Inputs the parent supplies (judgment):
  --review '{"id": <group id>, "verdict": "PASS"|"CONCERNS", "note": <one line>, "disclosed": <words>?}'
        once per group that ran and was reviewed; a group with no --review keeps its
        steps open and gets no line (it failed, crashed or asked). The verdict is the
        reviewer's, never read from the run record. `disclosed` is a worker's own
        report of a rule it broke or tried to break.
  --passed TEXT        checkpoints passed unattended ("gate 4, gate 2"), logged on each line
  --escalated TEXT     a call a Sonnet parent handed to its Opus subagent this unit ("second CONCERNS
                       on repo m1 s4: fix-up with a steer"); repeatable, logged once, on the unit's
                       first line, so plan_state.py's `escalations` counts it once
  --decision TEXT / --env TEXT   carry-forward lines for the handoff (repeatable)
  --creates LINE       a new file the reviewer passed, for the Shape section's Creates list
  --token-line LINE    a token line the tally can't produce (Cursor); repeatable
Mechanical inputs: --run / --group (as check_wave.py takes them), --snapshot,
--baseline, --session-dir with --parent-window and --parent-row and --table (as
token_tally.py takes them; each --run record's name is its run id), --trailer
(a trailer line for the bookkeeping commit; default none, since attribution is
the harness's and a script's commit gets none from it), --lease (push with
--force-with-lease --force-if-includes after a reword fix-up), --date, --no-push.

It refuses, writing and committing nothing, and exits 2, when: the plan has
errors; check_wave.py reports a scope breach (an edit where no group ran, or a
`from` that is no longer an ancestor); a group has uncommitted paths on a
workstation (they may be the Owner's own edits, so gates.md treats them as a scope
breach); a review names no group of the run or repeats one; a supplied group's steps
are not the plan's next unit (it was recorded already), a fix-up has no --baseline or
starts anywhere but its recorded range (or, in a one-group wave, leaves out a step of it), the plan or handoff already has uncommitted
changes, the --snapshot has problems or lacks a group's directory, or the edit would
leave the plan unparsable.
A plan git ignores, in a repo that holds no working directory, is a plain folder's (decision 11):
the files are written and nothing is committed or pushed.
Exit 1: the files are written but the commit or a push failed (the result says
which and the command to retry). Exit 0 otherwise, including after a failed check.

The Status line it writes carries `| over expected: ...` once the Token log passes the
Cost table's Total, and `| UNREVIEWED <sha>` for a group with no review whose directory moved.

Output: one JSON object: ok, written, commit, pushed (per repo), groups (id, the
Review log line, steps marked), unreviewed, check (check_wave.py's result), tokens,
attention (what the parent must read), next (plan_state.py next's result).
"""

import argparse
import json
import os
import re
import subprocess
import sys
import time
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import plan_state as ps  # noqa: E402

BEGIN = "<!-- wave_end:begin: rewritten by wave_end.py after every unit; write outside this block -->"
END = "<!-- wave_end:end -->"
TOKEN_KEY = re.compile(r"^\s*(?:[-*]\s+)?`?(tokens .+? \([^()]+\)): input ")  # a token line's row and model
NOT_NETWORK = re.compile(r"rejected|non-fast-forward|fetch first|denied|forbidden|protected|declined|not permitted", re.I)
PUSH_TRIES = 4


class Refused(Exception):
    def __init__(self, why, **facts):
        super().__init__(why)
        self.why, self.facts = why, facts


def one_line(s):
    return re.sub(r"\s+", " ", s or "").strip()


def run(argv, **kw):
    return subprocess.run(argv, capture_output=True, text=True, **kw)


def load_json(raw, what):
    try:
        return json.loads(raw)
    except ValueError as e:
        raise Refused(f"{what} is not JSON: {e}") from None


def check(a):
    argv = [sys.executable, "-I", str(HERE / "check_wave.py"), "check", "--snapshot", a.snapshot, "--plan", a.plan]
    argv += ["--baseline", a.baseline] if a.baseline else []
    argv += [x for r in a.run for x in ("--run", r)] + [x for g in a.group for x in ("--group", g)]
    r = run(argv)
    try:
        return json.loads(r.stdout)
    except ValueError:
        raise Refused("check_wave.py check did not produce a result", stderr=(r.stderr or r.stdout).strip()[:400]) from None


def tally(a):
    argv = [sys.executable, "-I", str(HERE / "token_tally.py"), "--session-dir", a.session_dir, "--check-routing"]
    argv += [x for r in a.run for x in ("--run", Path(r).stem)]
    argv += ["--parent-window", a.parent_window, "--parent-row", a.parent_row] if a.parent_window else []
    argv += ["--table", a.table] if a.table else []
    r = run(argv)
    if r.returncode not in (0, 2):
        raise Refused("token_tally.py failed", stderr=r.stderr.strip()[:400])
    return ([ln for ln in r.stdout.splitlines() if ln.startswith("tokens ")],
            [ln for ln in r.stderr.splitlines() if ln.startswith("MISROUTED")])


def find_section(lines, title):
    """(heading index, end index) of the '## <title>' section (lowercase title), fences respected, or None."""
    start, fence = None, False
    for i, line in enumerate(lines):
        if line.lstrip().startswith("```"):
            fence = not fence
        if fence or not line.startswith("## "):
            continue
        if start is not None:
            return start, i
        if line.strip().lower() == "## " + title:
            start = i
    return (start, len(lines)) if start is not None else None


def append_lines(lines, title, new, heading):
    sec = find_section(lines, title)
    if not sec:
        lines += ["", heading, ""] + new
        return
    start, end = sec
    last = end
    while last > start + 1 and not lines[last - 1].strip():
        last -= 1
    lines[last:last] = ([""] if last == start + 1 else []) + new


def append_bullets(lines, title, heading, items):
    """Bullets under a section; a body that is only a placeholder ('none yet') is replaced."""
    sec = find_section(lines, title)
    if sec and any(ln.strip() for ln in lines[sec[0] + 1:sec[1]]) and not ps.md_section("\n".join(lines), title):
        del lines[sec[0] + 1:sec[1]]
        lines.insert(sec[0] + 1, "")
    append_lines(lines, title, ["- " + i.strip().replace("\n", "\n  ") for i in items], heading)


def add_token_lines(lines, new):
    keys = {m.group(1) for m in map(TOKEN_KEY.match, new) if m}  # the same row and model replaces its earlier line
    sec = find_section(lines, "token log")
    if sec and keys:
        s, e = sec
        lines[s:e] = [ln for ln in lines[s:e] if not ((m := TOKEN_KEY.match(ln)) and m.group(1) in keys)]
    append_lines(lines, "token log", new, "## Token log")


def add_creates(lines, creates):
    sec = find_section(lines, "shape")
    idx = next((i for i in range(*sec) if lines[i].strip().lower() == "creates:"), None) if sec else None
    if idx is None:
        raise Refused("--creates given, but the plan has no ## Shape section with a Creates: list")
    j = idx + 1
    while j < sec[1] and lines[j].startswith("- "):
        j += 1
    lines[j:j] = [c if c.startswith("- ") else "- " + c for c in creates]


def set_status(lines, status):
    fence = kick = False
    for i, line in enumerate(lines):
        if line.lstrip().startswith("```"):
            fence, kick = not fence, False
        elif fence:
            kick = kick or "--- KICKOFF:" in line
            if kick and line.strip().startswith("Status:"):
                lines[i] = line[:len(line) - len(line.lstrip())] + status
                return
    raise Refused("the plan has no Kickoff Status line to update")


def review_line(label, g, to, rv, problems, passed, today, escalated=()):
    """The documented Review log line: a failed check or a disclosed breach is a CONCERNS line that quotes it."""
    parts = ([f"worker disclosed: {one_line(rv['disclosed'])}"] if rv.get("disclosed") else []) + \
            ([f"check_wave.py: {one_line('; '.join(problems))}"] if problems else [])
    verdict, note = rv["verdict"], one_line(rv["note"])
    if parts:
        tail = f"review {verdict}" + (f": {note}" if verdict == "CONCERNS" or rv.get("disclosed") else "")
        verdict, note = "CONCERNS", "; ".join(parts) + "; " + tail
    note += f"; passed unattended: {passed}" if passed else ""
    note += "".join(f"; escalated: {one_line(e).replace(';', ',')}" for e in escalated)
    return f"review wave-{label} ({g['id']}) {g['from']}..{to}: {verdict} - {note} - {today}"


def top_of(d):
    return ps.git_out(d, "rev-parse", "--show-toplevel")


def handoff_block(after, new_text, label, tier, ids, today, repos):
    parsed = ps.parse(new_text)
    actual, total, steps = parsed[2]["actual"], parsed[2]["total"], parsed[4]
    wd, wt = ps.wave_progress(steps)
    m = after["mode"]
    mode = f"{m['value']}" + (f" (confirmed {m['date']} session {m['session']})" if m and m["date"] else "") + \
        f", parent {after['parent']}" if m else "none recorded"
    spend = f"~${actual:.2f}" + (f" of ~${total:g} expected" if total else "") + (
        f", guard limit ~${after['cost']['limit']:g}" if after["cost"] and after["cost"]["limit"] else "")
    nxt = ps.unit_summary(after, steps)
    nxt_line = "none, every step is done" if not nxt else \
        f"{nxt['name']} [{nxt['tier']}]" + (f". Stops: {', '.join(after['stops'])}" if after["stops"] else "") + \
        (f". Checkpoints: {', '.join(after['checkpoints'])}" if after["checkpoints"] else "")
    lines = new_text.split("\n")
    sec = find_section(lines, "review log")
    log = [ln.strip() for ln in lines[sec[0] + 1:sec[1]] if ln.strip()] if sec else []
    return "\n".join([BEGIN, f"Updated: {today}, after wave {label} [{tier}] ({', '.join(ids)}).",
                      "Branch: " + "; ".join(f"{n} {b}" for n, b in repos.items()) + ".", f"Mode: {mode}.",
                      f"Progress: {wd}/{wt} waves done, {sum(s['done'] for s in steps)}/{len(steps)} steps.", f"Spend: {spend}.",
                      f"Next: {nxt_line}.", "Resume: paste the plan's Kickoff prompt into a new session; it resumes at the skill's resume.md.", "", "Review log, copied from the plan:"]
                     + [f"- {ln}" for ln in log] + [END])


def update_handoff(path, plan, block, decisions, envs):
    text = path.read_text() if path.exists() else f"# Handoff: {plan.stem[len('plan-'):]}\n"
    lines = text.rstrip("\n").split("\n")
    b = next((i for i, ln in enumerate(lines) if ln.startswith("<!-- wave_end:begin")), None)
    e = next((i for i, ln in enumerate(lines) if ln.strip() == END), None)
    if b is not None and e is not None and b < e:
        lines[b:e + 1] = block.split("\n")
    else:
        h = next((i for i, ln in enumerate(lines) if ln.startswith("# ")), -1)
        lines[h + 1:h + 1] = [""] + block.split("\n") + [""]
    if decisions:
        append_bullets(lines, "decisions so far", "## Decisions so far", decisions)
    if envs:
        append_bullets(lines, "environment notes", "## Environment notes", envs)
    return "\n".join(lines) + "\n"


def push(top, lease):
    argv = ["git", "-C", top, "push", "-u", "origin", "HEAD"] + (["--force-with-lease", "--force-if-includes"] if lease else [])
    retry = " ".join(argv)
    if not ps.git_out(top, "remote"):
        return {"ok": True, "skipped": "no remote"}
    delay = float(os.environ.get("WAVE_END_RETRY_DELAY", "2"))
    for n in range(1, PUSH_TRIES + 1):
        r = run(argv)
        if r.returncode == 0:
            return {"ok": True, "attempts": n}
        err = one_line(r.stderr)[:300]
        if NOT_NETWORK.search(err) or n == PUSH_TRIES:
            return {"ok": False, "attempts": n, "error": err, "retry": retry}
        time.sleep(delay * 2 ** (n - 1))


def work(a):
    plan = Path(a.plan).resolve()
    text = plan.read_text()
    if "\r" in text:
        raise Refused("the plan has CR line endings; wave_end edits LF files only")
    before = ps.state(text)
    if before["errors"]:
        raise Refused("the plan has errors (gate 0); fix them first", errors=before["errors"])
    if not before["next"]:
        raise Refused("plan_state.py reports no next unit: there is nothing to record")
    label, tier = before["next"]["label"], before["next"]["tier"]
    parsed = ps.parse(text)
    steps_by_id = {s["id"]: s for s in parsed[4]}
    groups, launched = [], []
    for path in a.run:
        rec = load_json(Path(path).read_text(), path)
        launched += [g["workdir"] for g in rec.get("args", {}).get("groups", []) if g.get("workdir")]  # a canary's result holds only its first group
        groups += rec.get("result", {}).get("groups", [])
    groups += [load_json(g, "--group") for g in a.group]
    workdirs = list(dict.fromkeys(str(Path(g["workdir"]).resolve()) for g in groups))
    every = list(dict.fromkeys(workdirs + [str(Path(d).resolve()) for d in launched]))  # a canary's record holds only its first group
    top = ps.plan_repo(plan, every)
    hpath = ps.handoff_path(plan)
    if hpath is None:
        raise Refused("the plan is not named plan-{topic}-{word}.md, so it has no session handoff")
    if top:  # check_wave.py treats edits already there when the snapshot was taken as unchanged, so look here
        dirty = ps.git_out(top, "status", "--porcelain", "--", str(plan), str(hpath))
        if dirty:
            raise Refused("the plan or its handoff has uncommitted changes (possibly the Owner's own edits); nothing was written. "
                          "Commit or discard them, then run again", dirty=dirty.splitlines())
    ids = [g["id"] for g in groups]
    if len(set(ids)) != len(ids):  # ids are directory-basename based, so two same-named directories collide
        raise Refused("two groups share an id: " + ", ".join(sorted({i for i in ids if ids.count(i) > 1}))
                      + "; give each group a distinct id (for example the directory's parent in its name)")
    by_id = {g["id"]: g for g in groups}
    reviews = {}
    for raw in a.review:
        rv = load_json(raw, "--review")
        if rv.get("id") not in by_id:
            raise Refused(f"--review names {rv.get('id')!r}, which is no group of this run", groups=sorted(by_id))
        if rv["id"] in reviews:
            raise Refused(f"two --review for {rv['id']!r}")
        if rv.get("verdict") not in ("PASS", "CONCERNS"):
            raise Refused(f"--review for {rv['id']!r}: verdict must be PASS or CONCERNS (WAIVED is the Owner's, logged by hand)")
        if not one_line(rv.get("note")):
            raise Refused(f"--review for {rv['id']!r} needs a one-line note")
        reviews[rv["id"]] = rv
    if not reviews:
        raise Refused("no --review: nothing to record")
    nxt = before["next"]
    unit_ids = ps.unit_summary(before, parsed[4])["ids"]  # a wave's open steps, or all of the wave a fix-up repairs
    for g in groups:  # every supplied group, reviewed or not: the unit that returned is the plan's next one, anything else is recorded
        stray = [s for s in g["steps"] if s not in (nxt["steps"] if nxt["kind"] == "wave" else unit_ids)]
        if stray or (nxt["kind"] == "fixup" and g["id"] not in nxt["groups"]):
            raise Refused(f"group {g['id']!r} is not part of the next unit, wave {label} ({', '.join(nxt['steps'] or nxt['groups'])}): "
                          "its steps are done already or the plan's own steps differ, so this unit looks recorded", stray=stray)
    try:
        snap = json.loads(Path(a.snapshot).read_text())
        snap_dirs, snap_problems = snap["dirs"], snap.get("problems", [])
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        raise Refused(f"--snapshot {a.snapshot} is not a check_wave.py snapshot") from None
    if snap_problems:  # check_wave.py snapshot writes the file and exits 1 for these, and `check` reads only `dirs`
        raise Refused("the --snapshot was taken with problems, so this run started from an unsafe setup: " + "; ".join(snap_problems),
                      problems=snap_problems)
    unsnapshotted = [g["workdir"] for g in groups if str(Path(g["workdir"]).resolve()) not in snap_dirs]
    if unsnapshotted:
        raise Refused("the --snapshot lacks " + ", ".join(unsnapshotted) + ": it is not the one taken before this unit launched")
    if nxt["kind"] == "fixup":  # a fix-up repairs a recorded range and what its wave left behind
        if not a.baseline or not Path(a.baseline).is_file():
            raise Refused("a fix-up needs --baseline, the snapshot from before the wave it fixes (kept until the streak ends), "
                          "or a path the wave left behind could pass unchecked")
        wave_groups = {r["group"] for r in parsed[5] if r["wave"] == nxt["wave"]}
        for g in groups:  # one group in the wave: the fix-up must cover all of the wave's steps, not a subset that would pass alone
            if len(wave_groups) == 1 and set(unit_ids) - set(g["steps"]):
                raise Refused(f"fix-up group {g['id']!r} omits {', '.join(sorted(set(unit_ids) - set(g['steps'])))} of the wave it repairs: "
                              "the concern would clear without rechecking them")
        try:
            held = json.loads(Path(a.baseline).read_text())["dirs"]
        except (ValueError, KeyError, TypeError):
            raise Refused(f"--baseline {a.baseline} is not a check_wave.py snapshot") from None
        missing = [g["workdir"] for g in groups if str(Path(g["workdir"]).resolve()) not in held]
        if missing:  # check_wave.py would fall back to the fresh snapshot for these, and a path the wave left behind would pass
            raise Refused("the --baseline snapshot lacks " + ", ".join(missing) + ": it is not from before the wave this fix-up repairs")
        recorded = {c["group"]: c["from"] for c in before["concerns"] if c["wave"] == nxt["wave"]}
        for g in groups:
            start, want = (ps.git_out(g["workdir"], "rev-parse", "--verify", "--quiet", r + "^{commit}") for r in (g["from"], recorded[g["id"]]))
            if not start or start != want:
                raise Refused(f"fix-up group {g['id']!r} starts at {g['from']}, but its Review log line recorded {recorded[g['id']]}: "
                              "a later start would skip the range that failed")

    chk = check(a)
    checked = {g["id"]: g for g in chk.get("groups", [])}
    runner = (before["mode"] or {}).get("runner")
    workstation_edits = [f"{g['id']}: {', '.join(g['uncommitted'][:5])}" for g in checked.values()
                         if g.get("uncommitted") and runner in (None, "none")]
    if chk.get("scope") or workstation_edits:
        raise Refused("scope breach (gates.md): stops at gate 1 in both modes, so nothing was recorded",
                      scope=chk.get("scope", []), uncommitted_on_workstation=workstation_edits, check=chk)
    today = a.date or date.today().isoformat()
    new_lines = {}
    for gid, rv in reviews.items():
        c = checked.get(gid)
        if not c or not c.get("to"):
            raise Refused(f"check_wave.py returned no range for {gid!r}", check=chk)
        new_lines[gid] = review_line(label, by_id[gid], c["to"], rv, c["problems"], a.passed, today,
                                     () if new_lines else a.escalated)  # once per unit, on its first line

    if a.session_dir and not Path(a.session_dir).is_dir():
        raise Refused(f"--session-dir {a.session_dir} is not a directory, so the tally would find no usage; "
                      "Claude Code keeps it at <config dir>/projects/<slug>/<session id>")
    tokens, misrouted = (tally(a) if a.session_dir else ([], []))
    tokens += a.token_line

    lines = text.rstrip("\n").split("\n")
    marked = {}
    for gid in reviews:
        marked[gid] = []
        for sid in by_id[gid]["steps"]:
            s = steps_by_id[sid]
            if not s["done"]:  # a fix-up's steps are done already
                i = s["line"] - 1
                lines[i] = re.sub(r"^(#+\s+)\u2b1c", "\\1\u2705", lines[i]).rstrip() + " (done)"
                marked[gid].append(sid)
    append_lines(lines, "review log", list(new_lines.values()), "## Review log")
    if tokens:
        add_token_lines(lines, tokens)
    if a.creates:
        add_creates(lines, a.creates)
    body = "\n".join(lines) + "\n"
    after = ps.state(body)
    verdict = "CONCERNS" if any(rv["verdict"] == "CONCERNS" or rv.get("disclosed") or checked[g]["problems"] for g, rv in reviews.items()) else "PASS"
    steps_after = ps.parse(body)[4]
    wd, wt = ps.wave_progress(steps_after)
    cur = ps.unit_summary(after, steps_after)
    cost = ps.parse(body)[2]
    heads = {gid: ps.git_out(by_id[gid]["workdir"], "rev-parse", "--short", "HEAD") for gid in by_id if gid not in reviews}
    unreviewed = [h for gid, h in heads.items() if h and h != ps.git_out(by_id[gid]["workdir"], "rev-parse", "--short", by_id[gid]["from"])]
    set_status(lines, f"Status: {wd}/{wt} groups done | last review: wave-{label} {verdict} | current: "
               + (f"{cur['name']} [{cur['tier']}]" if cur else "\u2014") + f" | updated {today}"
               + (f" | passed unattended: {a.passed}" if a.passed else "")
               + (f" | over expected: ~${cost['actual']:.2f} of ~${cost['total']:g}" if cost["total"] and cost["actual"] > cost["total"] else "")
               + (f" | UNREVIEWED {' '.join(unreviewed)}" if unreviewed else ""))
    new_text = "\n".join(lines) + "\n"
    after = ps.state(new_text)
    if after["errors"] or len(ps.parse(new_text)[5]) != len(parsed[5]) + len(new_lines):
        raise Refused("the edit would leave the plan unparsable, so nothing was written", errors=after["errors"])

    repos = {(Path(top).name if top else plan.parent.name) + " (plan)": ps.git_out(plan.parent, "symbolic-ref", "--quiet", "--short", "HEAD") or "none"}
    names = [Path(d).name for d in workdirs]
    for d in workdirs:
        if top_of(d) != top:  # two same-named directories keep their whole path as the label
            repos[Path(d).name if names.count(Path(d).name) == 1 else d] = ps.git_out(d, "symbolic-ref", "--quiet", "--short", "HEAD") or "none"
    block = handoff_block(after, new_text, label, tier, list(reviews), today, repos)
    handoff = update_handoff(hpath, plan, block, a.decision, a.env)

    plan.write_text(new_text)
    try:
        hpath.write_text(handoff)
    except OSError:
        plan.write_text(text)
        raise
    out = {"ok": True, "written": [str(plan), str(hpath)], "commit": None, "pushed": {},
           "groups": [{"id": g, "line": new_lines[g], "marked": marked[g]} for g in reviews],
           "unreviewed": sorted(set(by_id) - set(reviews)), "check": chk, "tokens": tokens, "attention": []}
    att = out["attention"]
    att += [f"{g}: check failed: {one_line('; '.join(checked[g]['problems']))}" for g in reviews if checked[g]["problems"]]
    att += [f"{g}: review CONCERNS: {one_line(rv['note'])}" for g, rv in reviews.items() if rv["verdict"] == "CONCERNS"]
    att += [f"{g}: worker disclosed: {one_line(rv['disclosed'])}" for g, rv in reviews.items() if rv.get("disclosed")]
    att += [f"{g}: no --review, so its steps stay open and it has no Review log line" for g in out["unreviewed"]]
    att += misrouted
    code = 0
    if not top:
        att.append("the plan is in no git repo: written, not committed or pushed (decision 11)")
    else:
        paths = [str(plan), str(hpath)]
        msg = f"plan: wave {label} reviewed ({verdict})\n\n" + "\n".join(new_lines.values()) + ("\n\n" + "\n".join(a.trailer) if a.trailer else "") + "\n"
        add = run(["git", "-C", top, "add", "--"] + paths)
        com = run(["git", "-C", top, "commit", "-q", "-F", "-", "--"] + paths, input=msg) if add.returncode == 0 else add
        if com.returncode:
            code = 1
            att.append(f"the bookkeeping commit failed (files are written): {one_line(com.stderr)[:300]}")
        else:
            out["commit"] = ps.git_out(top, "rev-parse", "--short", "HEAD")
            if not a.no_push:
                for t in dict.fromkeys([top] + [top_of(d) for d in workdirs if top_of(d)]):
                    out["pushed"][t] = push(t, a.lease)
                    if not out["pushed"][t]["ok"]:
                        code = 1
                        att.append(f"push failed in {t}: {out['pushed'][t]['error']}; retry: {out['pushed'][t]['retry']}")
    try:
        out["next"] = ps.next_action(plan, every, canary_done=True)
        if misrouted:  # SKILL.md makes MISROUTED gate 1; it isn't in the plan, so plan_state can't say so
            act = out["next"]["action"]
            act["reason"] = "MISROUTED (gate 1): " + "; ".join(misrouted) + ". " + act["reason"]
            if act["do"] == "complete":  # the last wave: there is no next unit, but completion still waits for gate 1
                act["do"] = "ask"
                act["ask"] = {"status": "BLOCKED at gate 1", "gates": [{"gate": "gate-1", "fires": ps.GATE_FIRES["gate-1"]}],
                              "options": [f"Complete the run after wave {label}", "Stop here"], "recorded_wave": label}
            elif act["do"] in ("ask", "launch"):  # gate 1 leads whatever stop the plan already has, and needs its own approval
                ask = act.setdefault("ask", {"options": [f"Continue {act['unit']['name']}", "Stop here"], "gates": []})
                ask["gates"] = [g for g in ask["gates"] if g["gate"] != "gate-1"]
                ask["gates"].insert(0, {"gate": "gate-1", "fires": ps.GATE_FIRES["gate-1"]})
                ask["status"] = "BLOCKED at gate 1"
                approvals = act["launch"]["approved_if_answered"]
                if not any(x["gate"] == "gate-1" for x in approvals):
                    approvals.insert(0, {"gate": "gate-1", "wave": out["next"]["state"]["next"]["wave"]})
                act["do"] = "ask"
    except Exception as e:  # the bookkeeping has landed: say so rather than lose the result
        out["next"] = None
        att.append(f"plan_state.py next failed after the commit ({type(e).__name__}: {one_line(str(e))[:200]}); run it by hand")
    out["ok"] = code == 0
    return out, code


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--plan", required=True)
    ap.add_argument("--snapshot", required=True)
    ap.add_argument("--baseline")
    ap.add_argument("--run", action="append", default=[])
    ap.add_argument("--group", action="append", default=[])
    ap.add_argument("--review", action="append", default=[])
    ap.add_argument("--session-dir")
    ap.add_argument("--parent-window")
    ap.add_argument("--parent-row", default="orchestrator")
    ap.add_argument("--table")
    ap.add_argument("--token-line", action="append", default=[])
    ap.add_argument("--passed")
    ap.add_argument("--escalated", action="append", default=[])
    ap.add_argument("--decision", action="append", default=[])
    ap.add_argument("--env", action="append", default=[])
    ap.add_argument("--creates", action="append", default=[])
    ap.add_argument("--trailer", action="append", default=[])
    ap.add_argument("--lease", action="store_true")
    ap.add_argument("--date")
    ap.add_argument("--no-push", action="store_true")
    a = ap.parse_args()
    try:
        out, code = work(a)
    except Refused as r:
        out, code = {"ok": False, "refused": r.why, **r.facts}, 2
    print(json.dumps(out, separators=(",", ":")))
    sys.exit(code)


if __name__ == "__main__":
    main()
