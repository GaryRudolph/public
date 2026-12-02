#!/usr/bin/env python3
"""Check the docs ladder: every skill folder has a `## <name>` section in its
plugin's README.md and a row linking to it in plugins/README.md, and neither
file names a skill that no longer exists.
"""

import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
PLUGINS = REPO / "plugins"


def skills_of(plugin):
    return {p.parent.name for p in (plugin / "skills").glob("*/SKILL.md")}


def main():
    errors = []
    index_path = PLUGINS / "README.md"
    index = index_path.read_text()
    for plugin in sorted(p for p in PLUGINS.iterdir() if (p / "skills").is_dir()):
        rel = f"plugins/{plugin.name}/README.md"
        skills = skills_of(plugin)
        readme_path = plugin / "README.md"
        if not readme_path.is_file():
            errors.append(f"{rel}: missing")
            continue
        headings = re.findall(r"^## (\S+)\s*$", readme_path.read_text(), re.M)
        for name in sorted(skills):
            count = headings.count(name)
            if count != 1:
                errors.append(f"{rel}: skill {name} has {count} '## {name}' sections, expected 1")
            if f"{plugin.name}/README.md#{name})" not in index:
                errors.append(f"plugins/README.md: no row linking {plugin.name}/README.md#{name}")
        for name in headings:
            if name.startswith("personal-") and name not in skills:
                errors.append(f"{rel}: '## {name}' has no skills/{name}/ folder")
        for anchor in re.findall(rf"\]\({re.escape(plugin.name)}/README\.md#([^)\s]+)\)", index):
            if anchor not in skills:
                errors.append(f"plugins/README.md: link to {plugin.name}/README.md#{anchor} has no skills/{anchor}/ folder")
    for err in errors:
        print(f"FAIL: {err}", file=sys.stderr)
    if errors:
        return 1
    print("docs-check: every skill has a README section and a plugins/README.md row")
    return 0


if __name__ == "__main__":
    sys.exit(main())
