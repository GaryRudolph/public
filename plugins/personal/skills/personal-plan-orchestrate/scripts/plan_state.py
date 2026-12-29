#!/usr/bin/env python3
"""Parse a run's milestone file and check its shape (file.md in this skill).

    plan_state.py <file>

Prints one JSON object (the header, with `handle` null when there is no optional
`Handle:` line, the steps with their run state, the PRs
table, the Decision log, the Deviations count, the Check-in queue, the
folded milestones and what `<topic>-history.md` beside the file holds) and a
`problems` list of shape faults. Exit 0 when `problems` is empty, 1 when it
is not, 2 when the file can't be read.

It reports shape only and says nothing about what to do next. A step with no
`State:` line is `todo`, a missing run section is empty, and a step in no PR
row is allowed. A folded milestone's one-line steps (`- ✅ s1 - [exec] <title>:
`<sha>`, PR 2 (<link>)`, read only below its `Folded into [...](...-history.md)`
line, so a progress checklist elsewhere stays prose) are `done` steps, so the
PR rows that name them still check (a `- ⬜ ...: dropped, C<n>` line is a `dropped` one); the history file is read only to check
that its ids and the file's never collide and that it holds each folded
milestone and step.
"""

import json
import re
import sys
from pathlib import Path

HEADER_STATES = ("draft", "approved", "running", "check-in", "finished")
STEP_STATES = ("todo", "running", "parked", "done", "dropped")
PR_STATES = ("-", "draft", "ready", "merged by root", "merged")
MERGED_STATES = ("merged by root", "merged")
DECISION_KINDS = ("reversible", "one-way")
QUEUE_KINDS = ("one-way", "merge", "decision", "finding", "fix")
TIERS = ("xdeep", "deep", "exec", "fast")
REVIEW_TIERS = ("[skip]", "[skim]", "[check]", "[study]")
HEADER_LINES = ("Status", "Run branch", "Root", "Budget")
HANDLE = re.compile(r"[a-z][a-z0-9]{0,11}")

HISTORY_SECTIONS = ("Steps", "Decision log", "Deviations", "Check-in items")  # file.md "Folding a finished milestone"

MARK = r"(?:(?:⬜|✅)\s+)?"  # the empty and checked boxes documentation.md puts before an id
MILESTONE = re.compile(r"^(#{2,4})\s+" + MARK + r"(m\d+)\s+-\s")
STEP = re.compile(r"^#{3,6}\s+" + MARK + r"((?:m\d+\.)?s\d+)\s+-\s+(?:\[(\w+)\]\s+)?(.*?)\s*$")
FOLDED_STEP = re.compile(r"^[-*]\s+✅\s+((?:m\d+\.)?s\d+)\s+-\s+(?:\[(\w+)\]\s+)?(.*?)\s*$")  # a folded milestone's step
FOLDED_DROPPED = re.compile(r"^[-*]\s+⬜\s+((?:m\d+\.)?s\d+)\s+-\s+(?:\[(\w+)\]\s+)?(.*:\s*dropped,\s*(C\d+)\b.*?)\s*$")
FOLDED_INTO = re.compile(r"^Folded into \[[^\]]*\]\([^)]*-history\.md\)")  # the line that marks a milestone folded
HEADING = re.compile(r"^(#{1,6})\s")
SECTION = re.compile(r"^##\s+(.*?)\s*$")
FENCE = re.compile(r"^\s*(```|~~~)")
ITEM = re.compile(r"^###\s+C(\d+)\b\s*(.*?)\s*$")
DECISION = re.compile(r"^[-*]\s+\*\*D(\d+)\b,?\s*([A-Za-z-]*)")
DEVIATION = re.compile(r"^(\d+)\.\s")
DONE_WHEN = re.compile(r"^[-*]\s+PR\s+(\d+):\s*\S")
STEP_REF = re.compile(r"((?:m\d+\.)?s\d+)(?:\s*-\s*((?:m\d+\.)?s\d+))?")
COMMIT = re.compile(r"`([0-9a-f]{7,40})`")


def read_lines(text):
    """(number, text, in_fence) for each line, so code fences in the file's examples are skipped."""
    out, fence = [], None
    for n, line in enumerate(text.splitlines(), 1):
        m = FENCE.match(line)
        if m and (fence is None or fence == m.group(1)):
            fence = None if fence else m.group(1)
            out.append((n, line, True))
            continue
        out.append((n, line, fence is not None))
    return out


def sections(lines):
    """The `##` sections outside code fences: name -> [(number, text)], and the preamble before the first one."""
    pre, named, current = [], {}, None
    for n, line, fenced in lines:
        m = None if fenced else SECTION.match(line)
        if m:
            current = named.setdefault(m.group(1), [])
        elif not fenced:
            (pre if current is None else current).append((n, line))
    return pre, named


def header(pre, problems):
    found = {}
    for n, line in pre:
        m = re.match(r"^(Status|Run branch|Root|Budget|Handle):\s*(.*?)\s*$", line)
        if m and m.group(1) not in found:
            found[m.group(1)] = (n, m.group(2))
    for name in HEADER_LINES:
        if name not in found or not found[name][1]:
            problems.append(f"missing header line `{name}:` before the first `##` heading")
    out = {"status": None, "run_branch": None, "root": None, "budget": None, "handle": None}
    if "Handle" in found:  # optional: a run with no `Handle:` line keeps today's titles
        n, text = found["Handle"]
        if HANDLE.fullmatch(text):
            out["handle"] = text
        else:
            problems.append(f"line {n}: Handle `{text}` is not one short lowercase word (letters and digits, "
                            "starting with a letter, 12 characters at most), since titles read `<handle>/plan: ` and `<handle>/<id>: `")
    if "Status" in found:
        n, text = found["Status"]
        word = re.match(r"([A-Za-z-]+)", text)
        state = word.group(1) if word else ""
        if state not in HEADER_STATES:
            problems.append(f"line {n}: Status state `{state}` is not one of {', '.join(HEADER_STATES)}")
        owner = re.search(r"\bOwner:\s*(not needed|needed)\b", text)
        if not owner:
            problems.append(f"line {n}: Status line does not end with `Owner: not needed.` or `Owner: needed, <for what>.`")
        out["status"] = {"state": state, "owner_needed": owner.group(1) == "needed" if owner else None, "text": text}
    if "Run branch" in found:
        out["run_branch"] = found["Run branch"][1].strip("`")
    if "Root" in found:
        text = found["Root"][1]
        url = re.search(r"https?://\S+", text)
        rest = (text.replace(url.group(0), "") if url else text).split()
        out["root"] = {"id": rest[0] if rest else None, "url": url.group(0) if url else None}
    if "Budget" in found:
        out["budget"] = found["Budget"][1]
    return out


def state_line(text):
    """(state word, holder, commit, pr, queue item) from the text after `State:`."""
    word = re.match(r"\s*([A-Za-z-]+)", text)
    state = word.group(1) if word else ""
    rest = text[word.end():] if word else text
    commit = COMMIT.search(rest)
    pr = re.search(r"\bPR\s+(\d+)", rest)
    holder = re.match(r"\s*([^\s,.;]+)", rest) if state == "running" else None
    item = re.search(r"\bC(\d+)\b", rest) if state in ("parked", "dropped") else None
    return (state, holder.group(1) if holder else None, commit.group(1) if commit else None,
            int(pr.group(1)) if pr else None, "C" + item.group(1) if item else None)


def folded_step(sid, m, n):
    """A folded milestone's one-line step: `done`, with the line's last backticked sha and its `PR <row>`, or
    `dropped`, with the queue item that dropped it."""
    if m.re is FOLDED_DROPPED:
        return {"id": sid, "tier": m.group(2) if m.group(2) in TIERS else None, "state": "dropped", "commit": None,
                "pr": None, "holder": None, "item": m.group(4), "line": n, "folded": True, "_heading_done": False,
                "_state_line": n}
    commits = COMMIT.findall(m.group(3))
    pr = re.search(r"\bPR\s+(\d+)", m.group(3))
    return {"id": sid, "tier": m.group(2) if m.group(2) in TIERS else None, "state": "done",
            "commit": commits[-1] if commits else None, "pr": int(pr.group(1)) if pr else None, "holder": None,
            "item": None, "line": n, "folded": True, "_heading_done": True, "_state_line": n}


def steps_of(lines, problems):
    """The steps in file order, each with the run state its `State:` line gives, and the milestones folded."""
    steps, milestone, inside, folded, headed = [], None, None, {}, set()
    for i, (n, line, fenced) in enumerate(lines):
        if fenced:
            continue
        mm = MILESTONE.match(line)
        hm = HEADING.match(line)
        if mm:
            milestone, inside = mm.group(2), [mm.group(2), len(mm.group(1)), False]
        elif hm and inside and len(hm.group(1)) <= inside[1]:
            inside = None  # a heading at the milestone's level or above ends it, so a folded line elsewhere is prose
        elif inside and FOLDED_INTO.match(line):
            inside[2] = True  # only below this line are `- ✅ s<N> - ...` bullets steps, not a progress checklist
        fm = (FOLDED_STEP.match(line) or FOLDED_DROPPED.match(line)) if inside and inside[2] else None
        if fm:
            sid = fm.group(1) if "." in fm.group(1) else f"{inside[0]}.{fm.group(1)}"
            folded.setdefault(inside[0], n)
            steps.append(folded_step(sid, fm, n))
            continue
        if inside and inside[2] and re.match(r"[-*]\s", line):  # a list line that isn't a folded step would drop a step
            problems.append(f"line {n}: folded step line doesn't parse (want `- ✅ s1 - [exec] <title>: `<sha>`, PR 2` or `- ⬜ s1 - [exec] <title>: dropped, C1`)")
            continue
        m = STEP.match(line)
        if not m:
            continue
        sid = m.group(1)
        if "." not in sid and milestone:
            sid = f"{milestone}.{sid}"
        if inside:
            headed.add(inside[0])
        tier = m.group(2) if m.group(2) in TIERS else None
        heading_done = bool(re.search(r"\(done\)\s*$", m.group(3)))
        step = {"id": sid, "tier": tier, "state": "todo", "commit": None, "pr": None, "holder": None, "item": None, "line": n,
                "folded": False, "_heading_done": heading_done, "_state_line": n}
        steps.append(step)
        first = True
        for n2, line2, fenced2 in lines[i + 1:]:
            if HEADING.match(line2) and not fenced2:
                break
            if fenced2 or not line2.strip():
                continue
            m2 = re.match(r"^State:\s*(.*)$", line2)
            if m2 and first:
                state, holder, commit, pr, item = state_line(m2.group(1))
                step.update(state=state, holder=holder, commit=commit, pr=pr, item=item, _state_line=n2)
            elif m2:
                problems.append(f"line {n2}: `State:` must be the first line under the step heading")
            first = False
    for mid in sorted(set(folded) & headed, key=folded.get):
        problems.append(f"line {folded[mid]}: milestone {mid} mixes folded step lines with step headings; "
                        "fold a milestone only when it is finished, all of it at once")
    return steps, list(folded)


def check_steps(steps, queue_ids, problems):
    for s in steps:
        at = f"line {s['_state_line']}"
        if s["folded"]:
            if s["state"] == "done" and not s["commit"]:
                problems.append(f"{at}: folded step {s['id']} has no commit (a backticked sha)")
            continue
        if s["state"] not in STEP_STATES:
            problems.append(f"{at}: State `{s['state']}` is not one of {', '.join(STEP_STATES)}")
            continue
        if s["state"] == "done" and not s["commit"]:
            problems.append(f"{at}: step {s['id']} is done with no commit (a backticked sha)")
        if s["state"] == "running" and not s["holder"]:
            problems.append(f"{at}: step {s['id']} is running with no holder")
        if s["state"] == "parked":
            if not s["item"]:
                problems.append(f"{at}: step {s['id']} is parked and names no queue item (C<n>)")
            elif s["item"] not in queue_ids:
                problems.append(f"{at}: step {s['id']} is parked on {s['item']}, which is not in the Check-in queue")
        if s["state"] == "dropped" and not s["item"]:
            problems.append(f"{at}: step {s['id']} is dropped and names no queue item (C<n>)")
        if s["_heading_done"] != (s["state"] == "done"):
            problems.append(f"line {s['line']}: step {s['id']} heading and State line disagree about done")


def expand(cell, steps, where, problems):
    """The step ids a `Steps` cell names: ids, comma lists and `a-b` ranges in file order."""
    ids = [s["id"] for s in steps]
    out = []
    for m in STEP_REF.finditer(cell):
        first, last = m.group(1), m.group(2)
        if last and "." not in last and "." in first:
            last = first.split(".")[0] + "." + last
        for ref in (first, last):
            if ref and ref not in ids:
                problems.append(f"{where}: step `{ref}` does not exist")
        if first in ids and (last is None or last in ids):
            lo, hi = ids.index(first), ids.index(last or first)
            out += ids[min(lo, hi):max(lo, hi) + 1]
    return out


def table_rows(body):
    """(number, cells) for the rows under the first table whose first cell is `#`."""
    rows, seen = [], False
    for n, line in body:
        if not line.lstrip().startswith("|"):
            if seen:
                break
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if not seen:
            seen = cells and cells[0] == "#"
            continue
        if all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c):
            continue
        rows.append((n, cells))
    return rows


def prs_of(body, steps, problems):
    prs, numbers, claimed = [], set(), {}
    by_id = {s["id"]: s for s in steps}
    for n, cells in table_rows(body):
        cells += [""] * (8 - len(cells))
        num, link, branch, base, step_cell, tier_cell, state_cell, driver = cells[:8]
        where = f"line {n}"
        if not num.isdigit():
            problems.append(f"{where}: PR row number `{num}` is not a number")
            continue
        row = int(num)
        if row in numbers:
            problems.append(f"{where}: PR row {row} appears twice")
        numbers.add(row)
        state = state_cell.split(",", 1)[0].strip()
        if state not in PR_STATES:
            problems.append(f"{where}: PR row {row} State `{state}` is not one of {', '.join(PR_STATES)}")
        ids = expand(step_cell, steps, f"{where}: PR row {row}", problems)
        for sid in ids:
            if sid in claimed and claimed[sid] != row:
                problems.append(f"{where}: step {sid} is in PR rows {claimed[sid]} and {row}")
            claimed.setdefault(sid, row)
            if state in ("ready",) + MERGED_STATES and sid in by_id and by_id[sid]["state"] not in ("done", "dropped"):
                problems.append(f"{where}: PR row {row} is {state} but step {sid} is {by_id[sid]['state']}, not done")
            if state not in MERGED_STATES and sid in by_id and by_id[sid]["folded"]:
                problems.append(f"{where}: PR row {row} is {state}, not merged, but step {sid} is folded: "
                                "a milestone folds only once every PR that holds its steps merged")
        number = re.search(r"/pull/(\d+)|#(\d+)", link)
        tags = re.findall(r"\[[\w-]+\]", tier_cell)
        tier = next((t for t in tags if t in REVIEW_TIERS), None)
        prs.append({"n": row, "number": int((number.group(1) or number.group(2))) if number else None,
                    "branch": branch.strip("`") or None, "base": base.strip("`") or None, "steps": ids,
                    "tier": tier, "risk_tags": [t for t in tags if t != tier], "state": state,
                    "driver": None if driver in ("", "-") else driver.strip("`")})
    return prs


def check_done_when(named, prs, problems):
    """Every PR row with steps has its line, in a plan that has the section (one approved without it has none)."""
    if "Done when" not in named:
        return
    stated = {int(m.group(1)) for _, line in named["Done when"] if (m := DONE_WHEN.match(line))}
    problems += [f"PR row {p['n']} has no `- PR {p['n']}:` line under `## Done when`"
                 for p in prs if p["steps"] and p["n"] not in stated]


def decisions_of(body, problems):
    entries, current = [], None
    for n, line in body:
        m = DECISION.match(line)
        if m:
            current = {"id": f"D{m.group(1)}", "kind": m.group(2), "text": line, "line": n}
            entries.append(current)
        elif re.match(r"^[-*]\s", line) or HEADING.match(line):
            current = None
            if re.match(r"^[-*]\s+\*\*D\d", line):
                problems.append(f"line {n}: malformed Decision log entry")
        elif current is not None:
            current["text"] += "\n" + line
    seen, out = set(), []
    for e in entries:
        if e["id"] in seen:
            problems.append(f"line {e['line']}: decision {e['id']} appears twice")
        seen.add(e["id"])
        if e["kind"] not in DECISION_KINDS:
            problems.append(f"line {e['line']}: decision {e['id']} kind `{e['kind']}` is not one of {', '.join(DECISION_KINDS)}")
        elif e["kind"] == "reversible" and "Undo:" not in e["text"]:
            problems.append(f"line {e['line']}: reversible decision {e['id']} has no `Undo:`")
        out.append({"id": e["id"], "kind": e["kind"]})
    return out


def queue_of(body, problems):
    items, current = [], None
    for n, line in body:
        m = ITEM.match(line)
        if m:
            current = {"id": f"C{m.group(1)}", "title": m.group(2), "line": n, "fields": {}}
            items.append(current)
        elif HEADING.match(line):
            current = None
        elif current is not None:
            f = re.match(r"^(Kind|Rec|Outcome|Note):\s*(.*?)\s*$", line)
            if f and f.group(1) not in current["fields"]:
                current["fields"][f.group(1)] = f.group(2)
    seen, out = set(), []
    for it in items:
        if it["id"] in seen:
            problems.append(f"line {it['line']}: queue item {it['id']} appears twice")
        seen.add(it["id"])
        for name in ("Kind", "Rec", "Outcome"):
            if not it["fields"].get(name):
                problems.append(f"line {it['line']}: queue item {it['id']} has no `{name}:`")
        kind = it["fields"].get("Kind", "")
        if kind and kind not in QUEUE_KINDS:
            problems.append(f"line {it['line']}: queue item {it['id']} Kind `{kind}` is not one of {', '.join(QUEUE_KINDS)}")
        out.append({"id": it["id"], "kind": kind or None, "outcome": it["fields"].get("Outcome") or None, "title": it["title"]})
    return out


def deviation_numbers(body):
    return [int(m.group(1)) for _, line in body if (m := DEVIATION.match(line))]


def history_of(text, problems):
    """What `<topic>-history.md` holds: its folded milestones, Decision log ids, deviation numbers and walked items.

    The section names come from HISTORY_SECTIONS, the tuple orchestrate_check compares with file.md, so a rename in
    one place can't leave the history reading empty."""
    steps_at, decisions_at, deviations_at, items_at = HISTORY_SECTIONS
    lines = read_lines(text)
    _, named = sections(lines)
    milestones, steps = [], []
    for _, line in named.get(steps_at, []):
        m, s = MILESTONE.match(line), STEP.match(line)
        if m and m.group(2) not in milestones:
            milestones.append(m.group(2))
        elif s and milestones:
            steps.append(s.group(1) if "." in s.group(1) else f"{milestones[-1]}.{s.group(1)}")
    return {"milestones": milestones, "steps": steps,
            "decisions": [d["id"] for d in decisions_of(named.get(decisions_at, []), problems)],
            "deviations": deviation_numbers(named.get(deviations_at, [])),
            "items": [q["id"] for q in queue_of(named.get(items_at, []), problems)]}


def check_history(out, folded, deviations, history, problems):
    """Ids stay global across the file and its history, and the history holds every folded milestone."""
    if history is None:
        for mid in folded:
            problems.append(f"milestone {mid} is folded but there is no `<topic>-history.md` beside the file")
        return
    steps_at = HISTORY_SECTIONS[0]
    for mid in folded:
        if mid not in history["milestones"]:
            problems.append(f"milestone {mid} is folded but its history has no {mid} heading under `## {steps_at}`")
    for s in out["steps"]:
        if s["folded"] and s["id"].split(".")[0] in history["milestones"] and s["id"] not in history["steps"]:
            problems.append(f"line {s['line']}: folded step {s['id']} is not under {s['id'].split('.')[0]} "
                            f"in its history's `## {steps_at}`")
    for what, ours, theirs in (("decision", [d["id"] for d in out["decisions"]], history["decisions"]),
                               ("queue item", [q["id"] for q in out["queue"]], history["items"]),
                               ("deviation", deviations, history["deviations"])):
        for dup in sorted(set(ours) & set(theirs), key=str):
            problems.append(f"{what} {dup} is in the file and in its history: ids are never reused")


def parse(text, history=None):
    """The file's shape. `history` is the text of `<topic>-history.md` beside it, or None when there is none."""
    problems, history_problems = [], []
    lines = read_lines(text)
    pre, named = sections(lines)
    out = header(pre, problems)
    queue = queue_of(named.get("Check-in queue", []), problems)
    steps, folded = steps_of(lines, problems)
    check_steps(steps, {q["id"] for q in queue}, problems)
    out["steps"] = [{k: v for k, v in s.items() if not k.startswith("_")} for s in steps]
    out["prs"] = prs_of(named.get("PRs", []), steps, problems)
    check_done_when(named, out["prs"], problems)
    out["decisions"] = decisions_of(named.get("Decision log", []), problems)
    deviations = deviation_numbers(named.get("Deviations", []))
    out["deviations"] = len(deviations)
    out["queue"] = queue
    out["folded"] = folded
    out["history"] = None if history is None else history_of(history, history_problems)
    check_history(out, folded, deviations, out["history"], problems)
    out["problems"] = sorted(problems, key=lambda p: int(m.group(1)) if (m := re.match(r"line (\d+):", p)) else 0)
    out["problems"] += [f"history {p}" for p in history_problems]
    return out


def main(argv):
    if len(argv) != 2 or argv[1] in ("-h", "--help"):
        print(__doc__.strip().split("\n\n")[0], file=sys.stderr)
        return 2
    path = Path(argv[1])
    beside = path.with_name(path.stem + "-history.md")
    try:
        text = path.read_text(encoding="utf-8")
        history = beside.read_text(encoding="utf-8") if beside.is_file() else None
    except (OSError, UnicodeDecodeError) as err:
        print(f"plan_state: can't read {argv[1]} or its history: {err}", file=sys.stderr)
        return 2
    out = parse(text, history)
    print(json.dumps(out, indent=1))
    return 1 if out["problems"] else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
