#!/usr/bin/env python3
"""Where a review walk stands, read from its walk file, as JSON.

    walk_state.py <walk-file.md> [--write-status]
    walk_state.py <milestone-file.md> --section "Check-in queue"

Each `## <id> <title>` section is one item (every `## ` heading is), in walk order, with its `Kind:`,
`Outcome:` and `Note:` lines. With `--section <heading>` the file is a run's milestone file: the items are
the headings one level below that section's heading (`### C1 <title>` under `## Check-in queue`),
the rest of the file is ignored, and `--write-status` is refused (the Status line is the root's).
It prints:

- `total` and `counts`: items by outcome, each outcome keyed by its first
  word (`decided`, `fix`, `accepted`, `deferred`, `pending`, `skipped`,
  `skipped twice`; `unknown` for none or one outside the table), and
  `recorded`: every item with a final outcome from the table.
- `phase`: `first pass` while any item is `pending`, then `second pass`
  while any is `skipped` (each is walked once more; a second skip records
  `skipped twice`, never asked again), then `end`.
- `next`: the item to ask now, the first `pending` one (or with no
  outcome the table knows), else the first
  `skipped` one, with its `position` (n of `total`, counting every item, so
  a resumed walk shows its real place), `id`, `title`, `kind` and line;
  null at `end`.
- `fix_groups`: the `fix` items, with `fix: with <id>` folded into the
  group of the item it names.
- `status`: the Status line the file should carry
  (`Status: 3 of 26 recorded; next r1.f17`, with `(second pass)` after the
  id in the second pass, `; at End` once nothing is left to ask), and
  `status_current`: whether the file's Status line already says it.
- `end`: the file's `End:` line, or null.
- `problems`: lines the walk's grammar doesn't allow: an outcome outside
  the table, `accepted` or `deferred` without its reason, `deferred` without
  `revisit when`, `fix: with` naming no item, an item with no `Outcome:`,
  two items with one id.

--write-status rewrites the Status line to `status` (adding one under the
header when there is none) and changes nothing else. It reports facts; which
option to recommend, and whether an answer is clear, stay the agent's.
Exit 1 when the file can't be read or holds no items.
"""

import json
import re
import sys
from pathlib import Path

ITEM_RE = re.compile(r"^## (\S+)\s*(.*?)\s*$")
FIELD_RE = re.compile(r"^(Kind|Outcome|Note):\s*(.*?)\s*$")
OUTCOMES = ("decided", "fix", "accepted", "deferred", "pending", "skipped twice", "skipped")
FINAL_EXCLUDED = ("pending", "skipped")


def outcome_kind(text):
    """The outcome's table row, or None when the text matches none."""
    for kind in OUTCOMES:
        if text == kind or text.startswith(kind + ":"):
            return kind
    return None


HEADING_RE = re.compile(r"^(#+)\s+(.*?)\s*$")


def section_range(text, name):
    """(level, first line, last line) of the section headed `name`, 1-based, or None when absent."""
    start, level, fence = None, 0, False
    lines = text.splitlines()
    for no, line in enumerate(lines, 1):
        if line.lstrip().startswith("```"):
            fence = not fence
            continue
        m = None if fence else HEADING_RE.match(line)
        if not m:
            continue
        if start is None:
            if m.group(2).lower() == name.lower():
                start, level = no, len(m.group(1))
        elif len(m.group(1)) <= level:
            return level, start, no - 1
    return None if start is None else (level, start, len(lines))


def parse(text, section=None):
    items, header, fence = [], {}, False
    item_re, first, last = ITEM_RE, 1, None
    if section is not None:
        found = section_range(text, section)
        if found is None:
            raise ValueError(f"no section headed {section!r}")
        level, first, last = found
        item_re = re.compile(r"^#{%d} (\S+)\s*(.*?)\s*$" % (level + 1))
    for no, line in enumerate(text.splitlines(), 1):
        if no < first or (last is not None and no > last):
            continue
        if line.lstrip().startswith("```"):
            fence = not fence
            continue
        if fence:
            continue
        m = item_re.match(line)
        if m:
            items.append({"id": m.group(1), "title": m.group(2), "line": no, "kind": None, "outcome": None, "note": None})
            continue
        f = FIELD_RE.match(line)
        if f and items:
            items[-1][f.group(1).lower()] = f.group(2)
            continue
        for key in ("Source", "Order", "Status", "End"):
            if section is None and not items and line.startswith(key + ":"):
                header[key.lower()] = {"text": line.strip(), "line": no}
    return items, header


def problems_of(items):
    out, ids = [], [i["id"] for i in items]
    for dup in sorted({i for i in ids if ids.count(i) > 1}):
        out.append(f"{dup}: two items with this id")
    for i in items:
        o = i["outcome"]
        if o is None:
            out.append(f"{i['id']} (line {i['line']}): no Outcome: line")
            continue
        kind = outcome_kind(o)
        if kind is None:
            out.append(f"{i['id']}: outcome {o!r} is not in the table")
        elif kind in ("decided", "accepted", "deferred"):
            said = o.split(":", 1)[1].strip() if ":" in o else ""
            if not said:
                out.append(f"{i['id']}: {kind} needs its {'choice' if kind == 'decided' else 'reason'}")
            elif kind == "deferred" and "revisit when" not in said:
                out.append(f"{i['id']}: deferred needs '; revisit when <trigger>'")
        elif kind == "fix" and o != "fix":
            w = re.fullmatch(r"fix: with (\S+)", o)
            if not w:
                out.append(f"{i['id']}: fix takes no text but 'with <id>'")
            elif w.group(1) not in ids:
                out.append(f"{i['id']}: fix with {w.group(1)}, which is not an item")
    return out


def fix_groups(items):
    """Each `fix` item's group: an item with `fix: with <id>` joins that id's group (followed to its root)."""
    fixes = {i["id"]: i["outcome"] for i in items if i["outcome"] and outcome_kind(i["outcome"]) == "fix"}

    def root(sid, seen=()):
        m = re.fullmatch(r"fix: with (\S+)", fixes.get(sid, ""))
        return root(m.group(1), seen + (sid,)) if m and m.group(1) in fixes and m.group(1) not in seen else sid

    groups = {}
    for sid in fixes:
        groups.setdefault(root(sid), []).append(sid)
    return list(groups.values())


def state(text, section=None):
    items, header = parse(text, section)
    if not items:
        raise ValueError("no items (## <id> <title> sections)" if section is None
                         else f"no items under {section!r} (### <id> <title> headings)")
    kinds = [outcome_kind(i["outcome"] or "") for i in items]
    counts = {}
    for k in kinds:
        counts[k or "unknown"] = counts.get(k or "unknown", 0) + 1
    recorded = sum(1 for k in kinds if k is not None and k not in FINAL_EXCLUDED)
    pending = [n for n, k in enumerate(kinds) if k in ("pending", None)]  # no outcome, or one outside the table: ask it
    skipped = [n for n, k in enumerate(kinds) if k == "skipped"]
    phase = "first pass" if pending else "second pass" if skipped else "end"
    at = (pending or skipped or [None])[0]
    nxt = None if at is None else {"position": at + 1, "id": items[at]["id"], "title": items[at]["title"],
                                   "kind": items[at]["kind"], "line": items[at]["line"]}
    status = f"Status: {recorded} of {len(items)} recorded; " + (
        "at End" if nxt is None else f"next {nxt['id']}" + (" (second pass)" if phase == "second pass" else ""))
    current = header.get("status")
    return {"total": len(items), "recorded": recorded, "counts": counts, "phase": phase, "next": nxt,
            "fix_groups": fix_groups(items), "status": status,
            "status_current": bool(current) and current["text"] == status,
            "end": header["end"]["text"] if "end" in header else None, "problems": problems_of(items)}


def write_status(text, status):
    lines = text.split("\n")
    _, header = parse(text)
    if "status" in header:
        lines[header["status"]["line"] - 1] = status
    else:
        after = max((h["line"] for h in header.values()), default=1)
        lines[after:after] = [status]
    return "\n".join(lines)


def main():
    args = sys.argv[1:]
    section = None
    if "--section" in args:
        at = args.index("--section")
        if at + 1 >= len(args):
            sys.exit("walk_state: --section needs a heading")
        section = args[at + 1]
        del args[at:at + 2]
    write = "--write-status" in args
    paths = [a for a in args if a != "--write-status"]
    if len(paths) != 1 or paths[0].startswith("--"):
        sys.exit('Usage: walk_state.py <walk-file.md> [--write-status] | <milestone-file.md> --section "Check-in queue"')
    if write and section is not None:
        sys.exit("walk_state: --write-status is for walk files; in a run the Status line is the root's")
    path = Path(paths[0])
    try:
        text = path.read_text()
        out = state(text, section)
    except (OSError, ValueError) as e:
        print(f"walk_state: {e}", file=sys.stderr)
        return 1
    if write and not out["status_current"]:
        path.write_text(write_status(text, out["status"]))
        out["status_current"] = True
    print(json.dumps(out, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
