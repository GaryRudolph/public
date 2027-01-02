#!/usr/bin/env python3
"""Changelog fragments: one file per change, assembled at release time.
Copy to scripts/changelog.py; cut.py imports it.

A PR that appends to CHANGELOG.md edits the same lines as every other open
PR, so they conflict with each other and a merge queue ejects all but the
first. Instead each change ships its entry as its own file in a .changelog/
directory beside the CHANGELOG.md it feeds, and the release step assembles
the files into a new release section and deletes them. This is the model
HashiCorp's go-changelog uses; this script is a stdlib-only take on it.

A fragment is .changelog/<name>.txt holding one or more fenced blocks:

    ```release-note:fixed
    `--serve` accepts `--theme grayscale`.
    ```

The kind is a Keep a Changelog section: added, changed, deprecated,
removed, fixed, or security. Each block is one entry; the release step
adds the leading "- " and indents continuation lines, and a body that
already starts with "- " is kept as written. Name the file anything
unique: the branch slug (serve-grayscale-theme.txt) or the PR number
(123.txt). Other files in .changelog/ (its README.md) are ignored.

In a repo with several components (.github/release.json, read with
build_info.py beside this file) each component's folder has its own, and the
root CHANGELOG.md is their index. Its "shared" map names the components that
link each shared folder.

Commands:
    changelog.py check [--base REF] [--require]
        Validates every fragment. With --base, also fails if the branch
        adds an entry or heading above the latest release in a CHANGELOG.md
        that has a .changelog/ beside it (fixing a released entry is fine),
        and with --require, if the branch adds or edits no fragment. With
        several components it fails too for each one the branch touches, in
        its folder or a shared one it links, that gets no fragment of its own;
        there a branch that only changes what a cut writes (fragments,
        CHANGELOG.md, a component's version.txt and the version fields that
        follow it) needs no fragment at all.
    changelog.py preview
        Prints the section each CHANGELOG.md would gain at the next release.
    changelog.py release X.Y.Z [--date YYYY-MM-DD | --undated] [--reopen A.B.C] [--dry-run]
        Writes the release section into each CHANGELOG.md and deletes the
        fragments it used. Entries still under "## [Unreleased]" (from
        before the repo adopted fragments) are folded in and the heading
        is dropped. --undated writes a candidate's heading, with no date.
        The newest section becomes this one, keeping its entries, when it is
        a candidate's (no date and no release tag) or --reopen names its
        version (one that was withdrawn, or is being cut again). cut.py does
        this itself, and is the only way with components in folders.
"""

import datetime
import os
import re
import subprocess
import sys
from collections import namedtuple
from pathlib import Path

sys.dont_write_bytecode = True  # a scripts/__pycache__/ would make the tree dirty

KINDS = ("added", "changed", "deprecated", "removed", "fixed", "security")
FRAGMENT_DIR = ".changelog"
BLOCK = re.compile(r"^```release-note:([A-Za-z-]*)[ \t]*\n(.*?)^```[ \t]*$", re.M | re.S)
RELEASE = re.compile(r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)$")
MANIFESTS = ("package.json", "pyproject.toml", "Cargo.toml")  # their version follows version.txt
SKIP_DIRS = {"node_modules", ".git", "vendor", "target", "build", "dist", ".venv", "venv"}
HEADING = re.compile(r"^## \[v?(\d+\.\d+\.\d+)\]([^\n]*)(\n|\Z)", re.M)

# The newest release section: its span, the start of its body, and what its heading says
Section = namedtuple("Section", "start body end version dated")


class Problem(SystemExit):
    """Why release() refuses. Uncaught, it prints its lines and exits 1."""

    def __init__(self, errors):
        super().__init__("\n".join(f"error: {e}" for e in errors))
        self.errors = list(errors)


def fail(message):
    print(f"error: {message}", file=sys.stderr)
    sys.exit(1)


def git(root, *args):
    result = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, errors="surrogateescape")
    return result.stdout if result.returncode == 0 else None


def repo_root():
    out = git(Path.cwd(), "rev-parse", "--show-toplevel")
    return Path(out.strip()) if out else Path.cwd()


def fragment_dirs(root):
    """Every .changelog/ directory in the repo, outside vendored trees and nested checkouts."""
    found = []
    for dirpath, dirnames, _ in os.walk(root):
        # a worktree or submodule inside the repo has its own changelogs, not this repo's
        dirnames[:] = [d for d in dirnames
                       if d not in SKIP_DIRS and not os.path.exists(os.path.join(dirpath, d, ".git"))]
        if FRAGMENT_DIR in dirnames:
            found.append(Path(dirpath) / FRAGMENT_DIR)
            dirnames.remove(FRAGMENT_DIR)
    return sorted(found)


def targets(root):
    """CHANGELOG.md files fed by a .changelog/ beside them."""
    return [d.parent / "CHANGELOG.md" for d in fragment_dirs(root) if (d.parent / "CHANGELOG.md").exists()]


def components(root):
    """(the folders of the components, {shared folder: [components]}) from
    .github/release.json: neither for a repo without one, or with the root alone."""
    path = root / ".github" / "release.json"
    if not path.is_file():
        return [], {}
    try:
        from build_info import Refusal, read_config
    except ImportError:
        fail("copy build_info.py beside changelog.py: .github/release.json is read with it")
    try:
        found, shared = read_config(path.read_text(encoding="utf-8"))
    except Refusal as refusal:
        fail(f"{refusal.what}: {refusal.why}")
    return [name for name in found if name != "."], shared


def all_fragment_dirs(root, folders):
    """fragment_dirs(), and those of each component: a walk from the root skips
    a folder named build, dist or the like, which a component may be."""
    return sorted({d for top in (root, *(root / folder for folder in folders)) for d in fragment_dirs(top)})


def tag_prefix(path, folders):
    """What the tags of the component holding `path` start with, "" for the root."""
    return next((f"{folder}/" for folder in folders if path.startswith(f"{folder}/")), "")


def parse_fragment(path):
    """Return ([(kind, body)], [error]) for one fragment file."""
    text = path.read_text()
    entries, errors = [], []
    for m in BLOCK.finditer(text):
        kind, body = m.group(1), m.group(2).strip("\n").rstrip()
        if kind not in KINDS:
            errors.append(f"unknown kind {kind!r}; use one of {', '.join(KINDS)}")
        elif not body.strip():
            errors.append(f"empty release-note:{kind} block")
        else:
            entries.append((kind, body))
    if BLOCK.sub("", text).strip():
        errors.append("text outside a ```release-note:<kind> block (check the fence spelling)")
    if not entries and not errors:
        errors.append("no ```release-note:<kind> blocks")
    return entries, errors


def fragments(directory):
    return sorted(p for p in directory.glob("*.txt") if p.is_file())


def added_at(root, directory):
    """Commit time each fragment was added, so entries list in merge order."""
    # --relative: the names come back as they are under `root`, which may be a component's folder
    out = git(root, "log", "--first-parent", "--diff-filter=A", "--relative", "--name-only", "--format=@%ct", "--",
              str(directory.relative_to(root))) or ""
    times, stamp = {}, None
    for line in out.splitlines():
        if line.startswith("@"):
            stamp = int(line[1:])
        elif line and stamp is not None:
            times.setdefault(line, stamp)
    return times


def bullet(body):
    if body.startswith(("- ", "* ")):
        return body
    first, *rest = body.splitlines()
    return "\n".join([f"- {first}", *(f"  {line}" if line.strip() else "" for line in rest)])


def unreleased_span(text):
    """(start, body_start, end) of the ## [Unreleased] section, or None."""
    m = re.search(r"^## \[Unreleased\][^\n]*(\n|\Z)", text, re.M)
    if not m:
        return None
    nxt = re.compile(r"^## ", re.M).search(text, m.end())
    return m.start(), m.end(), nxt.start() if nxt else len(text)


def section_entries(body):
    """Split a section's body into {heading-or-None: chunk} in order."""
    chunks, heading, lines = {}, None, []

    def close():
        chunk = "\n".join(lines).strip("\n")
        if chunk.strip():
            chunks[heading] = f"{chunks[heading]}\n{chunk}" if heading in chunks else chunk

    for line in body.splitlines():
        m = re.match(r"^### (.+?)\s*$", line)
        if m:
            close()
            heading, lines = m.group(1), []
        else:
            lines.append(line)
    close()
    return chunks


def legacy_entries(text):
    """section_entries() of the old Unreleased body."""
    span = unreleased_span(text)
    return section_entries(text[span[1]:span[2]]) if span else {}


def sections(text):
    """The release sections in the file, top first."""
    for m in HEADING.finditer(text):
        nxt = re.compile(r"^## ", re.M).search(text, m.end())
        yield Section(m.start(), m.end(), nxt.start() if nxt else len(text), m.group(1), bool(m.group(2).strip()))


def newest_section(text):
    """The first release section in the file, or None."""
    return next(sections(text), None)


def pending_section(text, root, reopen=(), prefix=""):
    """The newest section when the next release takes its place, else None.

    That is one whose version `reopen` names, or a candidate's: no date, and no
    release tag, which in a component's changelog starts with `prefix`, its
    folder. A released version's section stays, dated or not, unless the
    release has a dated section of its own below: then the undated one is main's
    candidate, whose number a hotfix took.
    """
    newest = newest_section(text)
    if not newest:
        return None
    if newest.version in reopen:
        return newest
    version = newest.version
    if not newest.dated and any(s.dated and s.version == version for s in sections(text)):
        return newest
    released = git(root, "tag", "--list", f"{prefix}{version}", f"{prefix}v{version}", f"{prefix}v{version}+*")
    return None if newest.dated or (released or "").strip() else newest


def render(changelog, root, earlier=None):
    """Return (body, used_fragments, errors) for the next release section.

    `earlier` is section_entries() of a section this one replaces: its entries
    come first under each heading.
    """
    directory = changelog.parent / FRAGMENT_DIR
    times = added_at(root, directory)
    by_kind = {k: [] for k in KINDS}
    used, errors = [], []
    ordered = sorted(fragments(directory),
                     key=lambda p: (times.get(p.relative_to(root).as_posix(), float("inf")), p.name))
    for path in ordered:
        entries, problems = parse_fragment(path)
        errors += [f"{path.relative_to(root)}: {e}" for e in problems]
        for kind, body in entries:
            by_kind[kind].append(bullet(body))
        used.append(path)

    groups = [earlier or {}, legacy_entries(changelog.read_text())]
    titles = {k.title(): k for k in KINDS}
    parts = [g[None] for g in groups if None in g]
    for kind in KINDS:
        items = [c for g in groups for h, c in g.items() if h and titles.get(h.strip().title()) == kind]
        items += by_kind[kind]
        if items:
            parts.append(f"### {kind.title()}\n\n" + "\n".join(items))
    others = {}
    for group in groups:
        for heading, chunk in group.items():
            if heading and heading.strip().title() not in titles:
                others.setdefault(heading, []).append(chunk)
    parts += [f"### {heading}\n\n" + "\n".join(chunks) for heading, chunks in others.items()]
    return "\n\n".join(parts), used, errors


def release_label(text, version):
    """## [vX.Y.Z], or ## [X.Y.Z] when the file's past releases drop the v."""
    sample = re.search(r"^## \[(v?)\d+\.\d+\.\d+\]", text, re.M)
    prefix = sample.group(1) if sample else "v"
    return f"## [{prefix}{version}]"


def release(root, version, date, reopen=(), prefix=""):
    """Return (writes {path: text}, deletes [path], notes [str]) for every target
    under `root`: the repo, or one component's folder with `prefix` its tags'.

    date=None writes an undated heading, a candidate's. The newest section
    becomes this one, renamed and redated, when pending_section() says so. Raises Problem, having written nothing.
    """
    if not RELEASE.match(version):
        raise Problem([f"version {version!r} must be MAJOR.MINOR.PATCH"])
    writes, deletes, notes, errors = {}, [], [], []
    for changelog in targets(root):
        text = changelog.read_text(encoding="utf-8")
        label = release_label(text, version)
        earlier = pending_section(text, root, reopen, prefix)
        own = None  # a release cut again keeps its section, and a trial candidate's on top of it joins it
        if earlier and version in reopen:
            own = next((s for s in sections(text)
                        if s.start != earlier.start and text.startswith(label, s.start)), None)
        replaced = [s for s in (own, earlier) if s]
        if any(m.start() not in {s.start for s in replaced}
               for m in re.finditer(rf"^{re.escape(label)}", text, re.M)):
            errors.append(f"{changelog.relative_to(root)} already has {label}")
            continue
        body, used, problems = render(
            changelog, root,
            section_entries("\n".join(text[s.body:s.end] for s in replaced)) if replaced else None)
        errors += problems
        section = label + (f" - {date}" if date else "") + "\n" + (f"\n{body}\n" if body else "")
        if not body:
            notes.append(f"{changelog.relative_to(root)}: no fragments or Unreleased entries; the release heading is empty")
        # The Unreleased heading and a section this one replaces come out; the new one goes where they were
        span = unreleased_span(text)
        spans = sorted(([(span[0], span[2])] if span else []) + [(s.start, s.end) for s in replaced])
        if spans:
            start = spans[0][0]
        else:
            nxt = re.compile(r"^## ", re.M).search(text)
            start = nxt.start() if nxt else len(text)
        before, after, at = text[:start], "", start
        for span_start, span_end in spans:
            after += text[at:span_start]
            at = span_end
        after += text[at:]
        if before and not before.endswith("\n\n"):
            before = before.rstrip("\n") + "\n\n"
        writes[changelog] = before + section + ("\n" + after if after else "")
        deletes += used
    if errors:
        raise Problem(errors + ["fix the changelog problems above, then rerun"])
    return writes, deletes, notes


def unreleased_additions(root, base, path, prefix=""):
    """Entry and heading lines a branch adds to CHANGELOG.md above its latest release.

    That is where the conflicts come from. Fixing a released entry, or the
    preamble's prose, touches lines nobody else is editing, so it passes.
    """
    text = (root / path).read_text().splitlines()
    releases = [i + 1 for i, line in enumerate(text) if re.match(r"^## \[v?\d", line)]
    if releases and pending_section((root / path).read_text(), root, prefix=prefix):
        releases = releases[1:]  # a candidate's section isn't a release yet
    first_release = releases[0] if releases else len(text) + 1
    diff = git(root, "diff", "-U0", f"{base}...HEAD", "--", path) or ""
    added, lineno = [], 0
    for line in diff.splitlines():
        m = re.match(r"^@@ -\S+ \+(\d+)", line)
        if m:
            lineno = int(m.group(1))
        elif line.startswith("+") and not line.startswith("+++"):
            if lineno < first_release and re.match(r"^(#{2,3} |[-*] )", line[1:]):
                added.append(line[1:].strip())
            lineno += 1
    return added


def check(root, base, require):
    folders, shared = components(root)
    dirs = all_fragment_dirs(root, folders)
    if not dirs:
        fail(f"no {FRAGMENT_DIR}/ directory in this repo")
    errors = []
    for d in dirs:
        if not (d.parent / "CHANGELOG.md").exists():
            errors.append(f"{d.relative_to(root)} has no CHANGELOG.md beside it")
        for path in fragments(d):
            errors += [f"{path.relative_to(root)}: {e}" for e in parse_fragment(path)[1]]
    if base:
        # -z: a path is as it is, never quoted, so a shared folder's can't slip past
        diff = git(root, "diff", "--name-status", "--no-renames", "-z", f"{base}...HEAD")
        if diff is None:
            fail(f"can't diff against {base}; fetch it (actions/checkout needs fetch-depth: 0)")
        managed = {(d.parent / "CHANGELOG.md").relative_to(root).as_posix() for d in dirs}
        listed = diff.split("\0")
        changes = list(zip(listed[::2], listed[1::2]))
        touched = []
        for status, path in changes:
            p = Path(path)
            if path in managed:
                for added in unreleased_additions(root, base, path, tag_prefix(path, folders)):
                    errors.append(f"{path} gains {added!r} above the latest release; add a "
                                  f"{p.parent / FRAGMENT_DIR}/<name>.txt fragment instead (only the release step "
                                  "writes new entries; fixing a released entry is fine)")
            elif p.parent.name == FRAGMENT_DIR and p.suffix == ".txt" and status in ("A", "M"):
                if folders and not tag_prefix(path, folders):
                    errors.append(f"{path} is in no component's folder, so no cut reads it; move it into one of "
                                  + ", ".join(f"{folder}/{FRAGMENT_DIR}/" for folder in folders))
                else:
                    touched.append(path)
        for path in touched:
            print(f"fragment: {path}")
        # with components, what needs a fragment; a cut's own writes don't
        changed = [path for _, path in changes if needs_fragment(root, base, path, folders, managed)] \
            if require and folders else []
        if require and not touched and (changed or not folders):
            where = f"<component>/{FRAGMENT_DIR}/<name>.txt" if folders else f"{FRAGMENT_DIR}/<name>.txt"
            errors.append(f"no changelog fragment; add {where}, or label the PR no-changelog "
                          "if nothing user-visible changed")
        if require and folders:
            errors += missing_fragments(folders, shared, changed, touched)
    for e in errors:
        print(f"error: {e}", file=sys.stderr)
    return 1 if errors else 0


def needs_fragment(root, base, path, folders, managed):
    """Whether a changed path is one a fragment has to speak for. The changelog's
    own files aren't, nor is what else a cut writes: a component's version.txt,
    and a manifest in it where only the version moved, and moved with it."""
    if FRAGMENT_DIR in Path(path).parts or path in managed:
        return False
    folder = tag_prefix(path, folders)  # "api/", or "" outside every component
    if not folder:
        return True
    version_file = f"{folder}version.txt"
    return path != version_file and (Path(path).name not in MANIFESTS
                                     or not follows_version(root, base, path, version_file))


def follows_version(root, base, path, version_file):
    """Whether all that `path` changed is its version field, from what
    `version_file` held where the branch started to what it holds now."""
    start = (git(root, "merge-base", base, "HEAD") or "").strip()
    old, new = ((git(root, "show", f"{rev}:{version_file}") or "").strip() for rev in (start, "HEAD"))
    if old == new or not RELEASE.match(old) or not RELEASE.match(new):
        return False
    before, after = (git(root, "show", f"{rev}:{path}") for rev in (start, "HEAD"))
    if before is None or after is None:
        return False
    before, after = before.split("\n"), after.split("\n")
    field = re.compile(rf'(?<![\w-])("?version"?\s*[:=]\s*"){re.escape(old)}(?=")')
    return len(before) == len(after) and all(
        was == now or field.sub(lambda m: m.group(1) + new, was) == now for was, now in zip(before, after))


def missing_fragments(names, shared, changed, touched):
    """A change ships in every component it touches, its own folder's and each
    that links a shared one, so each says so: an error for each component that
    has no fragment among `touched`."""
    from build_info import components_touched  # there: components() read release.json with it

    errors = []
    for name, folders in components_touched(changed, names, shared).items():
        if any(path.startswith(f"{name}/") for path in touched):
            continue
        add = f"add {name}/{FRAGMENT_DIR}/<name>.txt, or label the PR no-changelog if nothing user-visible changed"
        linked = [folder for folder in folders if folder != name]
        errors += [f"{folder}/ changed and {name} links it, with no fragment of its own; {add}" for folder in linked]
        if not linked:
            errors.append(f"{name}/ changed with no fragment of its own; {add}")
    return errors


def main(argv):
    usage = "changelog.py release X.Y.Z [--date YYYY-MM-DD | --undated] [--reopen A.B.C] [--dry-run]"
    if not argv or argv[0] not in ("check", "preview", "release"):
        fail(f"usage: changelog.py check [--base REF] [--require] | preview | {usage[len('changelog.py '):]}")
    command, args = argv[0], argv[1:]

    def option(flag):
        if flag not in args:
            return None
        i = args.index(flag)
        if i + 1 >= len(args) or args[i + 1].startswith("--"):
            fail(f"{flag} needs a value")
        return args.pop(i + 1)

    root = repo_root()
    if command == "check":
        return check(root, option("--base"), "--require" in args)

    folders = components(root)[0]
    if command == "preview":
        for directory in all_fragment_dirs(root, folders):
            changelog = directory.parent / "CHANGELOG.md"
            if not changelog.exists():
                continue
            text = changelog.read_text(encoding="utf-8")
            pending = pending_section(text, root, prefix=tag_prefix(changelog.relative_to(root).as_posix(), folders))
            body, _, errors = render(
                changelog, root, section_entries(text[pending.body:pending.end]) if pending else None)
            for e in errors:
                print(f"error: {e}", file=sys.stderr)
            print(f"== {changelog.relative_to(root)}\n## [Unreleased]\n\n{body or '(no entries)'}\n")
        return 0

    date, reopen = option("--date"), []
    while "--reopen" in args:
        reopen.append(option("--reopen"))
        args.remove("--reopen")
    if "--undated" in args and date:
        fail("--undated and --date can't both be given")
    if "--undated" not in args:
        date = date or datetime.date.today().isoformat()
    positional = [a for a in args if not a.startswith("--")]
    if len(positional) != 1:
        fail(f"usage: {usage}")
    if folders:
        fail("this repo's components each have a version of their own: cut.py writes their changelogs")
    if not targets(root):
        fail(f"no CHANGELOG.md with a {FRAGMENT_DIR}/ beside it")
    dry_run = "--dry-run" in args
    writes, deletes, notes = release(root, positional[0], date, reopen)
    for path in writes:
        print(f"{'would update' if dry_run else 'updated'} {path.relative_to(root)}")
    for path in deletes:
        print(f"{'would remove' if dry_run else 'removed'} {path.relative_to(root)}")
    for note in notes:
        print(f"note: {note}", file=sys.stderr)
    if not dry_run:
        for path, content in writes.items():
            path.write_text(content)
        for path in deletes:
            path.unlink()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
