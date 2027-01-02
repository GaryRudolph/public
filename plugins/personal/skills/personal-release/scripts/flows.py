#!/usr/bin/env python3
"""Draw the worked release flows of the versioning standard.

Reads flows.json from personal-standards' standards/versioning-flows/ and
writes one SVG per flow beside it. Each picture shows a flow's commits on
their branches, the tags on them, what a build of each commit reads, which
workflow ran with what inputs, and the stage the build reached.

    python3 flows.py           # write the SVGs that changed
    python3 flows.py --check   # fail if any is stale

Standard library only. The output is deterministic, so a changed scenario
shows up as a diff in the SVG.
"""

from __future__ import annotations

import argparse
import html
import json
import sys
from pathlib import Path

FLOWS = Path(__file__).resolve().parents[2] / "personal-standards/standards/versioning-flows"

GUTTER = 260  # left column that holds the row labels
COLUMN = 200  # one event
LANE = 60  # one branch
SANS = "-apple-system,Segoe UI,Helvetica,Arial,sans-serif"
MONO = "ui-monospace,SFMono-Regular,Menlo,Consolas,monospace"
LANE_COLOR = {"main": "#0969da"}
BRANCH_COLOR = "#8250df"
INK, MUTED, FAINT, RULE, BAND = "#1f2328", "#57606a", "#6e7781", "#d0d7de", "#f6f8fa"
RED = "#cf222e"

# How a build reached a stage: label, fill, stroke.
ARRIVAL = {
    "merge": ("on merge", "#ddf4ff", "#0969da"),
    "auto": ("automatic", "#dafbe1", "#1a7f37"),
    "promote": ("promoted", "#fff8c5", "#9a6700"),
    "live": ("live", "#eaeef2", "#57606a"),
    "rejected": ("rejected", "#ffebe9", RED),
}


def esc(text: str) -> str:
    return html.escape(text, quote=True)


def text(x, y, body, *, size=13, fill=INK, weight=None, family=None, anchor=None) -> str:
    attrs = [f'x="{x}"', f'y="{y}"', f'font-size="{size}"', f'fill="{fill}"']
    if weight:
        attrs.append(f'font-weight="{weight}"')
    if family:
        attrs.append(f'font-family="{family}"')
    if anchor:
        attrs.append(f'text-anchor="{anchor}"')
    return f"<text {' '.join(attrs)}>{esc(body)}</text>"


def color(lane: str) -> str:
    return LANE_COLOR.get(lane, BRANCH_COLOR)


def draw(flow: dict, stages: list[list[str]]) -> str:
    events, lanes = flow["events"], flow["lanes"]
    width = GUTTER + COLUMN * len(events) + 30

    def cx(i: int) -> int:
        return GUTTER + COLUMN * i + COLUMN // 2

    def index_of(commit: str) -> int:
        return next(i for i, e in enumerate(events) if e.get("commit") == commit)

    # Rows, top to bottom.
    y = 70
    y_tag = y
    y += 34
    lane_y = {}
    for lane in lanes:
        lane_y[lane] = y + LANE // 2
        y += LANE
    y_what = y + 6
    y += 54
    y_reads = y
    y += 58
    y_ran = y
    y += 16 * max(len(e.get("ran", [])) for e in events) + 26
    y_stage = y
    y += 32 * len(stages) + 18
    height = y

    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" font-family="{SANS}" font-size="13">',
        f'<rect width="{width}" height="{height}" fill="#ffffff"/>',
        text(20, 30, f'{flow["number"]}. {flow["title"]}', size=19, weight=600),
        text(20, 52, flow["subtitle"], fill=MUTED),
    ]

    # Bands behind the "what happened" and "what ran" rows.
    for top, bottom in ((y_what - 4, y_reads - 4), (y_ran - 6, y_stage - 8)):
        out.append(f'<rect x="0" y="{top}" width="{width}" height="{bottom - top}" fill="{BAND}"/>')

    # Row labels.
    for lane in lanes:
        out.append(text(20, lane_y[lane] + 5, lane, fill=color(lane), weight=600, family=MONO))
    out.append(text(20, y_what + 18, "What happened", fill=MUTED, weight=600))
    out.append(text(20, y_reads + 18, "A build reads", fill=MUTED, weight=600))
    out.append(text(20, y_ran + 14, "What ran", fill=MUTED, weight=600))

    # Branch lines.
    for lane in lanes:
        commits = [i for i, e in enumerate(events) if e["lane"] == lane and not e.get("close")]
        stroke, ly = color(lane), lane_y[lane]
        if lane == "main":
            out.append(
                f'<line x1="{cx(commits[0])}" y1="{ly}" x2="{cx(commits[-1]) + 70}" y2="{ly}" '
                f'stroke="{stroke}" stroke-width="5" stroke-linecap="round"/>'
            )
            continue
        # Where the branch leaves main.
        start = next(i for i, e in enumerate(events) if e.get("opens_branch") == lane)
        x0, y0 = cx(start), lane_y[events[start]["lane"]]
        out.append(
            f'<path d="M{x0},{y0} C{x0 + 60},{y0} {x0 + 40},{ly} {x0 + 110},{ly} L{cx(commits[-1])},{ly}" '
            f'fill="none" stroke="{stroke}" stroke-width="5" stroke-linecap="round"/>'
        )
        # main merged into the branch.
        for i, e in enumerate(events):
            if e["lane"] == lane and e.get("merges_in_from"):
                xa, ya = cx(index_of(e["merges_in_from"])), lane_y["main"]
                out.append(
                    f'<path d="M{xa},{ya} C{xa + 90},{ya} {cx(i) - 90},{ly} {cx(i)},{ly}" fill="none" '
                    f'stroke="{color("main")}" stroke-width="2.5" stroke-dasharray="5 4"/>'
                )
        # The branch merged back to main.
        for i, e in enumerate(events):
            if e.get("merges_back") == lane:
                xl, xb, yb = cx(commits[-1]), cx(i), lane_y["main"]
                out.append(
                    f'<path d="M{xl},{ly} C{xl + 70},{ly} {xb - 70},{yb} {xb},{yb}" fill="none" '
                    f'stroke="{stroke}" stroke-width="2.5" stroke-dasharray="5 4"/>'
                )
        # The branch deleted.
        for i, e in enumerate(events):
            if e["lane"] == lane and e.get("close"):
                xl, xx = cx(commits[-1]), cx(i)
                out.append(
                    f'<line x1="{xl}" y1="{ly}" x2="{xx - 16}" y2="{ly}" stroke="{stroke}" '
                    f'stroke-width="5" stroke-linecap="round" opacity="0.3"/>'
                )
                out.append(
                    f'<path d="M{xx - 10},{ly - 10} L{xx + 10},{ly + 10} M{xx - 10},{ly + 10} L{xx + 10},{ly - 10}" '
                    f'stroke="{RED}" stroke-width="4.5" stroke-linecap="round"/>'
                )
                out.append(text(xx, ly + 31, "branch deleted", size=12, fill=RED, weight=600, anchor="middle"))

    # A guide down each column.
    for i in range(len(events)):
        out.append(
            f'<line x1="{cx(i)}" y1="{y_tag + 18}" x2="{cx(i)}" y2="{y_stage + 32 * len(stages)}" '
            f'stroke="{RULE}" stroke-dasharray="2 4"/>'
        )

    # Each event.
    for i, e in enumerate(events):
        x, ly = cx(i), lane_y[e["lane"]]
        if not e.get("close"):
            out.append(f'<circle cx="{x}" cy="{ly}" r="10" fill="{color(e["lane"])}" stroke="#fff" stroke-width="2.5"/>')
            out.append(f'<rect x="{x - 34}" y="{ly + 13}" width="68" height="17" rx="3" fill="#fff"/>')
            out.append(text(x, ly + 26, e["commit"], size=12, family=MONO, anchor="middle"))
        if e.get("tag"):
            pill = len(e["tag"]) * 7.6 + 18
            out.append(
                f'<rect x="{x - pill / 2:.1f}" y="{y_tag - 4}" width="{pill:.1f}" height="22" rx="11" '
                f'fill="#fff8c5" stroke="#d4a72c"/>'
            )
            out.append(text(x, y_tag + 11, e["tag"], size=12, fill="#6f4e00", weight=600, family=MONO, anchor="middle"))
            out.append(f'<line x1="{x}" y1="{y_tag + 18}" x2="{x}" y2="{ly - 11}" stroke="#d4a72c" stroke-width="1.5"/>')
        for k, line in enumerate(e.get("what", [])):
            out.append(text(x, y_what + 14 + 15 * k, line, anchor="middle"))
        if e.get("reads"):
            version, build = e["reads"]
            out.append(text(x, y_reads + 16, version, size=13.5, weight=700, family=MONO, anchor="middle"))
            out.append(text(x, y_reads + 34, build, size=11.5, fill=MUTED, family=MONO, anchor="middle"))
        for k, line in enumerate(e.get("no_build", [])):
            out.append(text(x, y_reads + 16 + 15 * k, line, size=12, fill=FAINT, anchor="middle"))
        for k, line in enumerate(e.get("ran", [])):
            out.append(text(x, y_ran + 12 + 16 * k, line, size=11, family=MONO, anchor="middle"))

    # The stage grid.
    for s, (stage, uses) in enumerate(stages):
        yy = y_stage + 32 * s
        out.append(text(20, yy + 16, stage, weight=700))
        out.append(text(62, yy + 16, uses, size=11, fill=MUTED))
        out.append(f'<line x1="{GUTTER - 10}" y1="{yy + 28}" x2="{width - 20}" y2="{yy + 28}" stroke="#eaeef2"/>')
        for i, e in enumerate(events):
            how = e.get("stages", {}).get(stage)
            if how:
                label, fill, stroke = ARRIVAL[how]
                out.append(
                    f'<rect x="{cx(i) - 46}" y="{yy + 2}" width="92" height="22" rx="5" fill="{fill}" stroke="{stroke}"/>'
                )
                out.append(text(cx(i), yy + 17, label, size=12, fill=stroke, weight=600, anchor="middle"))

    out.append("</svg>")
    return "\n".join(out) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument("--check", action="store_true", help="fail if an SVG is stale, writing nothing")
    args = parser.parse_args()

    data = json.loads((FLOWS / "flows.json").read_text(encoding="utf-8"))
    stale = []
    for flow in data["flows"]:
        svg = draw(flow, data["stages"])
        target = FLOWS / flow["file"]
        if target.exists() and target.read_text(encoding="utf-8") == svg:
            continue
        if args.check:
            stale.append(flow["file"])
        else:
            target.write_text(svg, encoding="utf-8")
            print(f"wrote {flow['file']}")
    if stale:
        print("stale: " + ", ".join(stale) + ". Run flows.py and commit the result.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
