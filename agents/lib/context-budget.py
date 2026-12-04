#!/usr/bin/env python3
"""Check the plugins' context budget: the text every session pays for, and
the text a skill puts in context when it loads.

- A skill's or plugin agent's `description` loads into every session.
  Claude Code fits all descriptions into a listing budget of about 1% of
  the context window and drops the least-used skills' descriptions first,
  so each one is capped.
- A SKILL.md stays in context for the rest of the session once invoked, and
  after compaction Claude Code keeps only its first 5,000 tokens (about
  20,000 bytes). Past that, the end of the skill is lost.

Ceilings for files still over a limit live in OVER_BUDGET: a file there may
shrink but not grow, and the entry goes once it fits. specs/context-budget.md
has the reasoning.
"""

import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
PLUGINS = REPO / "plugins"

# About 75 tokens: room for what the skill does and the triggers that route
# to it, which is all the listing is for.
DESCRIPTION_MAX = 400
# Every description in one plugin, together: the plugin's share of the listing.
PLUGIN_DESCRIPTIONS_MAX = {"personal": 6000, "workstation": 600}
# What compaction keeps of an invoked skill (5,000 tokens at ~4 bytes each).
SKILL_BYTES_MAX = 20000

# path relative to plugins/ -> ceiling in bytes, until the file is slimmed.
OVER_BUDGET = {
    "personal/skills/personal-ship-pr/SKILL.md": 41970,
    "personal/skills/personal-merge-train/SKILL.md": 30882,
    "personal/skills/personal-plan-model-tiers/SKILL.md": 31292,
    "personal/skills/personal-repo-baseline/SKILL.md": 20626,
}


def description(text):
    """The frontmatter description as the listing shows it: a block scalar
    (`>`, `|`, with any chomping or indent indicator) or a plain value,
    continuation lines joined with spaces."""
    match = re.match(r"---\n(.*?)\n---\n", text, re.S)
    if not match:
        return None
    lines = match.group(1).splitlines()
    for i, line in enumerate(lines):
        if not line.startswith("description:"):
            continue
        value = line[len("description:"):].strip()
        block = re.fullmatch(r"[>|][-+0-9]*", value)
        body = [] if block else [value]
        for more in lines[i + 1:]:
            if more and not more.startswith((" ", "\t")):
                break
            body.append(more.strip())
        joined = " ".join(part for part in body if part)
        if not block and len(joined) > 1 and joined[0] == joined[-1] and joined[0] in "'\"":
            joined = joined[1:-1].replace("''", "'") if joined[0] == "'" else joined[1:-1]
        return joined
    return None


def main():
    errors, totals = [], {}
    # Plugin agents' descriptions load into every Claude Code session's agent list too.
    described = sorted(PLUGINS.glob("*/skills/*/SKILL.md")) + sorted(PLUGINS.glob("*/skills/*/claude-agents/*.md"))
    for skill in described:
        rel = skill.relative_to(PLUGINS).as_posix()
        plugin = rel.split("/", 1)[0]
        text = skill.read_text()
        desc = description(text)
        if desc is None:
            errors.append(f"{rel}: no description in the frontmatter")
            continue
        totals[plugin] = totals.get(plugin, 0) + len(desc)
        if len(desc) > DESCRIPTION_MAX:
            errors.append(f"{rel}: description is {len(desc)} chars, over {DESCRIPTION_MAX}")
        if skill.name != "SKILL.md":
            continue
        size = len(text.encode())
        ceiling = OVER_BUDGET.get(rel)
        if ceiling is None and size > SKILL_BYTES_MAX:
            errors.append(f"{rel}: {size} bytes, over {SKILL_BYTES_MAX}; move cold sections to a reference file")
        elif ceiling is not None and size > ceiling:
            errors.append(f"{rel}: {size} bytes, over its ceiling of {ceiling}; it may only shrink")
        elif ceiling is not None and size <= SKILL_BYTES_MAX:
            errors.append(f"{rel}: fits in {SKILL_BYTES_MAX} bytes now; drop it from OVER_BUDGET")
    for rel in OVER_BUDGET:
        if not (PLUGINS / rel).is_file():
            errors.append(f"OVER_BUDGET names {rel}, which doesn't exist")
    for plugin, total in sorted(totals.items()):
        limit = PLUGIN_DESCRIPTIONS_MAX.get(plugin)
        if limit is None:
            errors.append(f"plugins/{plugin}: no entry in PLUGIN_DESCRIPTIONS_MAX")
        elif total > limit:
            errors.append(f"plugins/{plugin}: descriptions total {total} chars, over {limit}")
    for err in errors:
        print(f"FAIL: {err}", file=sys.stderr)
    if errors:
        return 1
    summary = ", ".join(f"{p} {t}" for p, t in sorted(totals.items()))
    print(f"context-budget: descriptions within budget ({summary} chars); SKILL.md files within ceilings")
    return 0


if __name__ == "__main__":
    sys.exit(main())
