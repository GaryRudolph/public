#!/usr/bin/env python3
"""The cut against the versioning standard's worked flows, and github.py against a stand-in.

Each flow of flows.json is built in a scratch repo whose origin is a local bare
repo, cut by templates/cut.py and branch.py with a fake GitHub, and compared
commit by commit: the tag, what version.txt holds, the build code, the build string and
the changelog section. design.md "test_flows.py" says what each `test` field
means. test-release.sh runs this; needs only git and python3.
"""

import contextlib
import io
import json
import os
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True

HERE = Path(__file__).resolve().parent
FLOWS = HERE.parents[1] / "personal-standards" / "standards" / "versioning-flows" / "flows.json"
sys.path.insert(0, str(HERE))

import fakes  # noqa: E402  (puts templates/ on the path)
from fakes import FakeGitHub, FakeHooks, World, check, refusal  # noqa: E402

import branch  # noqa: E402
import build_info  # noqa: E402
import changelog  # noqa: E402
import cut  # noqa: E402
import github  # noqa: E402
import promote  # noqa: E402
import release  # noqa: E402

STAGES = ("test", "staging", "beta", "prod")


def release_state(stages):
    """A tag's GitHub Release follows the furthest stage the tag has reached."""
    if stages.get("prod") not in (None, "rejected"):
        return "published"
    return "prerelease" if {"prod", "beta", "staging"} & set(stages) else "draft"


def reached(stages):
    return [stage for stage in STAGES if stage in stages]


def ship(world, fake, tag, stages):
    """What happens to a cut tag: release.py attaches its build, then promote.py
    takes it to the furthest stage the flow says it reached."""
    world.git("switch", "-q", "--detach", tag)
    world.write(f"dist/foo-{tag[1:].split('+')[0]}-linux-amd64.tar.gz", tag)
    release.Attach(world.repo, fake).apply(tag)
    world.git("switch", "-q", "main")
    (world.root / "dist" / f"foo-{tag[1:].split('+')[0]}-linux-amd64.tar.gz").unlink()
    hooks = FakeHooks(fake)
    hooks.answers["prod"] = "submitted" if stages.get("prod") == "rejected" else "live"
    promoter = promote.Promote(world.repo, fake, hooks)
    promoter.apply(promoter.plan(tag, reached(stages)[-1]))


def seeded(fake, tag, stages):
    """A tag the flow starts with, in the state its stages leave it."""
    fake.states[tag] = release_state(stages)
    for stage in reached(stages):
        fake.record_deployment(tag, stage, "submitted" if stages[stage] == "rejected" else "live")


def branching(world, fake, action, tag="latest"):
    brancher = branch.Branch(world.repo, fake)
    return brancher.apply(brancher.plan(action, tag))


def run_flow(base, flow):
    number, events = flow["number"], flow["events"]
    world, fake = World(base, f"flow{number}"), FakeGitHub()
    world.start(events[0]["test"]["version"], events[0]["test"]["build_code"] // 100)
    if "before" in flow:  # an older published release, on the commit before the flow's first
        world.tag(flow["before"], built=False)
        fake.states[flow["before"]] = "published"
    world.write(".github/release.json", json.dumps({"components": {".": {"stages": ["dev", "test", "beta", "prod"],
                                                                        "auto": "test"}}}))
    world.write(".github/workflows/promote.yml", "name: Promote\n")
    shas, built = {}, []

    for event in events:
        test, name = event["test"], event.get("commit")
        label = f"flow {number} {name or event['lane']}"
        how, lane = test["do"], event.get("lane", "main")
        if how == "close":
            branching(world, fake, "close")
            check(f"{label}: close deletes the branch", world.branches(), {})
            continue
        if how == "seed":
            world.write("version.txt", test["version"] + "\n")
            section = test.get("section")
            if section:
                date = " - 2026-01-01" if section["dated"] else ""
                entries = "".join(f"- Change {entry}\n" for entry in section["entries"])
                world.write("CHANGELOG.md", f"# Changelog\n\n## [{section['version']}]{date}\n\n{entries}")
            world.commit(event["what"][0])
        elif how == "merge" and lane == "main":
            world.fragment(name, test["fragment"])
            world.commit(event["what"][0])
        elif how == "merge":
            if "open" in test:
                branching(world, fake, "open", test["open"])
                check(f"{label}: {lane} opens at {test['open']}", world.branches().get(lane),
                      world.git("rev-parse", f"{test['open']}^{{commit}}"))
            world.fix(lane, name, test["fragment"])
        elif how == "cut":
            plan, _ = world.cut(fake, test["cut"]["type"], test["cut"]["level"], test["cut"]["at"])
            check(f"{label}: cut {event['tag']}", plan.tag, event["tag"])
            check(f"{label}: ...on {lane}", plan.branch, lane)
        elif how == "tail":
            check(f"{label}: the cut before it made this commit",
                  world.git("log", "-1", "--format=%s"), f"bump to v{test['version']}")
        elif how == "merge_main":
            world.merge_main(lane, test["version"])
        elif how == "merge_back":
            world.merge_back(fake, event["merges_back"])
        else:
            check(f"{label}: a `do` this runner knows", how, "seed, merge, cut, tail, merge_main, merge_back or close")
            return

        tag = event.get("tag")
        if tag and how == "cut":
            at_commit = f"{tag}^{{commit}}"
        else:
            at_commit = "HEAD" if lane == "main" else f"refs/remotes/origin/{lane}"
        commit = world.git("rev-parse", at_commit)
        if tag and how == "seed":
            world.tag(tag)
        shas[name] = commit[:7]
        built.append((label, commit, test["build_code"]))
        check(f"{label}: version.txt", world.git("show", f"{commit}:version.txt"), test["version"])
        check(f"{label}: build code", world.repo.build_code(commit), test["build_code"])

        if "reads" in event:
            world.git("switch", "-q", "--detach", commit)
            stamp = (world.repo.stamp_tag(tag) if test["built_by"] == "tag"
                     else world.repo.stamp(label=test["built_by"]))
            world.git("switch", "-q", "main")
            want = [event["reads"][0], event["reads"][1].replace(name, shas[name])]
            check(f"{label}: reads", [stamp["VERSION"], f"+{stamp['SHA']} ({stamp['BUILD_CODE']})"], want)

        if "section" in test:
            text = world.git("show", f"{commit}:CHANGELOG.md") + "\n"
            newest = changelog.newest_section(text)
            # a seeded commit is named in the file, a later one by its made-up SHA too
            entries = [line[len("- Change "):] for line in text[newest.body:newest.end].splitlines()
                       if line.startswith("- ")]
            check(f"{label}: changelog section",
                  {"version": "v" + newest.version, "dated": newest.dated, "entries": entries}, test["section"])

        if tag and how == "cut":
            stages = event["stages"]
            ship(world, fake, tag, stages)
            check(f"{label}: the Release follows the furthest stage", fake.states[tag], release_state(stages))
            check(f"{label}: a deployment in each stage it reached",
                  [where for where, ref in fake.recorded if ref == tag], reached(stages))
        elif tag:
            seeded(fake, tag, event.get("stages", {}))

        if "refuses" in test:
            wanted = test["refuses"]
            cutter = cut.Cut(world.repo, fake, "2026-02-01")
            raised = refusal(wanted["because"], lambda: cutter.plan(wanted["type"], wanted["level"], wanted["at"]))
            check(f"{label}: ...with a prompt to hand an agent", bool(raised.prompt))

    for label, commit, code in built:
        if world.repo.build_code(commit) != code:
            check(f"{label}: build code at the flow's end", world.repo.build_code(commit), code)
    check(f"flow {number}: every build code holds at the end", True)
    check(f"flow {number}: origin has main and every tag", world.heads(world.origin), world.heads(world.root))
    check(f"flow {number}: nothing left uncommitted", world.repo.changes(), [])
    check(f"flow {number}: no release branch is left", world.branches(), {})


# Several components (m5): each on its own, or several in one cut.

PAIRS = [("api", "minor"), ("web/app", "patch")]


def two_components(base, name, **kwargs):
    """api last published 0.2.0 and web/app 1.4.0, each with a fix waiting."""
    world, fake = World(base, name), FakeGitHub()
    world.start_empty()
    world.several(fake, {"api": "0.2.0", "web/app": "1.4.0"}, **kwargs)
    return world, fake


def state(world, fake):
    """Everything a cut may change: the checkout, origin and GitHub's Releases."""
    return checkout_of(world), on_origin(world), dict(fake.states), world.repo.changes()


def component_cut(world, fake):
    return lambda name, kind="rc", level="patch", at=None: cut.Cut(
        world.repo.pick(name), fake, "2026-02-01").plan(kind, level, at)


def components(base):
    print("\ncut.py, a component at a time")
    world, fake = two_components(base, "components")
    plan_of = component_cut(world, fake)
    plan = plan_of("web/app")
    check("the tag carries the component's path", (plan.tag, plan.branch), ("web/app/v1.4.1-rc.1", "main"))
    check("  ...and only its own files are written", sorted([*plan.writes, *plan.deletes]),
          ["web/app/.changelog/web-app-fix.txt", "web/app/CHANGELOG.md"])
    check("  ...with its own commands", plan.command,
          "python3 scripts/cut.py --type rc --level patch --component web/app")
    check("  ...a level from its own last release", plan_of("api", level="minor").tag, "api/v0.3.0-rc.1")
    check("  ...and what was asked names it", "type=rc level=patch component=web/app at=main" in plan.asked)

    for args, why in (((), "the component isn't named"), (("--component", "nope"), "there is no component nope"),
                      (("--component", "../.."), "there is no component ../.."),
                      (("--component", "."), "there is no component .")):
        before = state(world, fake)
        code, text = command_line(world, fake, "--type", "rc", *args)
        check(f"refuses {' '.join(args) or 'no --component'}",
              (code, why in text, state(world, fake) == before), (1, True, True))

    # Every lock is per component: a branch open in api holds nothing back in web/app
    world.git("push", "-q", "origin", "api/v0.2.0^{commit}:refs/heads/release/api/v0.2")
    check("a component's release branch carries its path", list(world.branches("api")), ["release/api/v0.2"])
    check("  ...and isn't another component's, or the root's", (world.branches("web/app"), world.branches()),
          ({}, {}))
    refusal("release/api/v0.2 is open", lambda: plan_of("api"))
    check("  ...while web/app cuts", plan_of("web/app").tag, "web/app/v1.4.1-rc.1")
    refusal("release/api/v0.2 is api's release branch", lambda: plan_of("web/app", at="release/api/v0.2"))
    check("  ...and api cuts on it", plan_of("api", at="release/api/v0.2").tag, "api/v0.2.1-rc.1")
    world.git_in(world.origin, "update-ref", "-d", "refs/heads/release/api/v0.2")

    # ...and so does a release in flight
    _, summary = world.cut(fake, "release", component="api")
    check("a release commits the component's next patch", world.git("log", "-1", "--format=%s"),
          "bump to api/v0.2.2")
    check("  ...in its own version.txt and fields", (world.git("show", "HEAD:api/version.txt"),
                                                     '"0.2.2"' in world.git("show", "HEAD:api/package.json"),
                                                     world.git("show", "HEAD:web/app/version.txt")),
          ("0.2.2", True, "1.4.1"))
    raised = refusal("api/v0.2.1 isn't in prod yet", lambda: plan_of("api"))
    check("  ...with commands for that component", "--tag api/v0.2.1 --stage prod" in raised.prompt
          and "--component api" in raised.prompt)
    check("  ...while web/app cuts", plan_of("web/app").tag, "web/app/v1.4.1-rc.1")
    fake.record_deployment("api/v0.2.1", "web-app-prod", "live")
    refusal("api/v0.2.1 isn't in prod yet", lambda: plan_of("api"))  # another component's environment
    fake.record_deployment("api/v0.2.1", "api-prod", "live")
    check("  ...until it is in api's own prod environment", plan_of("api").tag, "api/v0.2.2-rc.1")

    # a cut at a commit main has moved past opens the component's branch
    fake.states["api/v0.2.1"] = "published"
    world.fragment("more", folder="api")
    world.commit("more")
    plan, _ = world.cut(fake, "rc", component="api")
    world.fragment("later", folder="api")
    world.commit("later")
    old = plan.tag
    plan, summary = world.cut(fake, "release", at=old, component="api")
    check("a candidate main has moved past is released on release/<component>/vX.Y",
          (plan.tag, plan.branch, sorted(world.branches("api"))), ("api/v0.2.2", "release/api/v0.2",
                                                                  ["release/api/v0.2"]))
    check("  ...with the build code counted as the root's is", plan.code,
          world.repo.build_code(world.git("rev-parse", f"{old}^{{commit}}")) + 1)
    check("  ...and the close command names the component",
          "branch.py --action close --component api" in summary.text())


def together(base):
    print("\ncut.py --components")
    world, fake = two_components(base, "together")
    head = world.git("rev-parse", "HEAD")
    before = state(world, fake)
    flags = ("--type", "rc", "--components", "api:minor web/app:patch")
    code, text = command_line(world, fake, *flags, "--dry-run")
    check("a dry run names every tag, changing nothing",
          (code, "Would cut api/v0.3.0-rc.1, web/app/v1.4.1-rc.1" in text, state(world, fake) == before),
          (0, True, True))
    check("  ...and ends with the command", "Next: python3" in text
          and "--type rc --components 'api:minor web/app:patch'" in text)

    # all or nothing: web/app is refused, so api isn't cut either
    for setup, why in (("branch", "web/app: release/web/app/v1.4 is open"),
                       ("flight", "web/app: web/app/v1.4.5 isn't in prod yet")):
        if setup == "branch":
            world.git("push", "-q", "origin", "web/app/v1.4.0^{commit}:refs/heads/release/web/app/v1.4")
        else:
            world.tag("web/app/v1.4.5")
            fake.states["web/app/v1.4.5"] = "draft"
        before = state(world, fake)
        code, text = command_line(world, fake, *flags)
        check(f"one component refused ({setup}): nothing is cut, pushed, drafted or written",
              (code, why in text, state(world, fake) == before), (1, True, True))
        if setup == "branch":
            world.git_in(world.origin, "update-ref", "-d", "refs/heads/release/web/app/v1.4")
        else:
            world.git("push", "-q", "origin", ":refs/tags/web/app/v1.4.5")
            world.git("tag", "-d", "web/app/v1.4.5")
            del fake.states["web/app/v1.4.5"]

    # at= names main's head, where web/app has a branch open: no plan may land on it
    world.git("push", "-q", "origin", "HEAD:refs/heads/release/web/app/v1.4")
    for pairs in ("api:minor web/app:patch", "web/app:patch api:minor"):
        before = state(world, fake)
        code, text = command_line(world, fake, "--type", "rc", "--components", pairs, "--at", head)
        check(f"a branch open at main's head refuses the cut, at= its commit ({pairs})",
              (code, "web/app: release/web/app/v1.4 is open" in text, state(world, fake) == before), (1, True, True))
    world.git_in(world.origin, "update-ref", "-d", "refs/heads/release/web/app/v1.4")

    for args, code, why in (
            (("--components", "api:minor nope:patch"), 1, "there is no component nope"),
            (("--components", "api:minor web/app:build"), 1, "web/app: level=build"),
            (("--components", "api:minor web/app:patch", "--at", "HEAD~1"), 1, "HEAD~1 isn't main"),
            (("--components", "api:minor api:patch"), 2, "names each component once"),
            (("--components", "api"), 2, "component:level pairs"),
            (("--components", "api:huge"), 2, "component:level pairs"),
            (("--components", "api:minor", "--level", "minor"), 2, "takes the place of"),
            (("--components", "api:minor", "--component", "api"), 2, "takes the place of")):
        before = state(world, fake)
        try:
            got, text = command_line(world, fake, "--type", "rc", *args)
        except SystemExit as stop:
            got, text = stop.code, why  # argparse's own message went to the captured stream
        check(f"refuses {' '.join(args)}", (got, why in text, state(world, fake) == before), (code, True, True))

    # a push origin turns down takes every draft, tag and file back
    refuse_pushes(world)
    before = state(world, fake)
    code, text = command_line(world, fake, *flags)
    check("a failed push undoes the whole cut", (code, "no pushes today" in text, state(world, fake) == before),
          (1, True, True))
    check("  ...both drafts deleted", fake.deleted, ["api/v0.3.0-rc.1", "web/app/v1.4.1-rc.1"])
    (world.origin / "hooks" / "pre-receive").unlink()

    code, text = command_line(world, fake, *flags)
    tags = ["api/v0.3.0-rc.1", "web/app/v1.4.1-rc.1"]
    check("the cut goes through", (code, f"Cut {', '.join(tags)}" in text), (0, True))
    check("  ...as one commit", world.git("rev-parse", "HEAD~1"), head)
    check("  ...one annotated tag each on it", world.git("tag", "--points-at", "HEAD").split(), tags)
    check("  ...all on origin", world.heads(world.origin), world.heads(world.root))
    check("  ...each with its draft and section", [fake.states[tag] for tag in tags] + [fake.notes[tags[0]]],
          ["draft", "draft", "### Fixed\n\n- Change api-fix"])
    codes = {line.split()[-1] for tag in tags for line in world.repo.tag_message(tag).splitlines()
             if line.startswith("Build: ")}
    check("  ...the same build code", len(codes), 1)
    check("  ...each at its own level", (world.git("show", "HEAD:api/version.txt"),
                                         world.git("show", "HEAD:web/app/version.txt")), ("0.3.0", "1.4.1"))

    world, fake = two_components(base, "together-release")
    cutter = cut.Cut(world.repo, fake, "2026-02-01")
    plans = cutter.plan_together("release", PAIRS)
    summary = cutter.apply(*plans)
    check("a release of several commits one bump", world.git("log", "-2", "--format=%s").split("\n"),
          ["bump to api/v0.3.1, web/app/v1.4.2", "release api/v0.3.0, web/app/v1.4.1"])
    check("  ...and says what is next for each", "--tag api/v0.3.0 --stage prod" in summary.text()
          and "--tag web/app/v1.4.1 --stage prod" in summary.text())

    world, fake = two_components(base, "together-bump")
    cutter = cut.Cut(world.repo, fake, "2026-02-01")
    summary = cutter.apply(*cutter.plan_together("bump", [("api", "minor"), ("web/app", "major")]))
    check("a bump of several", (world.git("log", "-1", "--format=%s"), "Bumped to api/v0.3.0, web/app/v2.0.0"
                                in summary.text()), ("bump to api/v0.3.0, web/app/v2.0.0", True))


def batches(base):
    print("\ncut.py --components, more than three tags")
    names = {name: "1.0.0" for name in ("a", "b", "c", "d", "e")}
    pairs = " ".join(f"{name}:patch" for name in names)
    world, fake = World(base, "batches"), FakeGitHub()
    world.start_empty()
    world.several(fake, names)
    hook, log = world.origin / "hooks" / "pre-receive", base / "pushes.log"
    # each push's refs, a line a push; a push of fewer than three refs is refused while `refuse` is there
    hook.write_text(f'#!/bin/sh\nrefs=$(cut -d" " -f3 | tr "\\n" " ")\necho "$refs" >> "{log}"\n'
                    f'case "$refs" in *main*) exit 0;; esac\n'
                    f'test ! -e "{base / "refuse"}" || {{ echo no more today >&2; exit 1; }}\n')
    hook.chmod(0o755)
    (base / "refuse").write_text("")

    code, text = command_line(world, fake, "--type", "rc", "--components", pairs)
    pushes = [line.split() for line in log.read_text().splitlines()]
    tags = [f"refs/tags/{name}/v1.0.1-rc.1" for name in names]
    check("main goes first, atomically, with three tags", sorted(pushes[0]), sorted(["refs/heads/main", *tags[:3]]))
    check("  ...then the rest, three at a time", pushes[1:], [tags[3:]])
    check("a batch that fails is said, with what is out", (code, "not every tag was pushed" in text,
          "no more today" in text, "pushed main and a/v1.0.1-rc.1, b/v1.0.1-rc.1, c/v1.0.1-rc.1" in text),
          (1, True, True, True))
    check("  ...and nothing is undone: the drafts and the commit stay",
          (len([t for t in fake.states if t.endswith("-rc.1")]), world.repo.changes(),
           world.git_in(world.origin, "rev-parse", "main").strip()), (5, [], world.git("rev-parse", "HEAD")))
    commands = [line.strip() for line in text.splitlines() if line.strip().startswith("git ")]
    check("  ...with a push for each tag left", [c for c in commands if c.startswith("git push")],
          ["git push origin refs/tags/d/v1.0.1-rc.1", "git push origin refs/tags/e/v1.0.1-rc.1"])
    (base / "refuse").unlink()
    world.git("tag", "-d", "d/v1.0.1-rc.1", "e/v1.0.1-rc.1")  # as on another clone
    for command in commands:
        world.git(*shlex.split(command)[1:])
    check("  ...which finish it", world.heads(world.origin), world.heads(world.root))
    check("  ...each tag with its build line", world.repo.pick("e").cut_here("e/v1.0.1-rc.1"))

    log.write_text("")
    for name in names:
        fake.states[f"{name}/v1.0.1-rc.1"] = "draft"
        world.fragment(f"{name}-again", folder=name)
    world.commit("again")
    log.write_text("")
    code, text = command_line(world, fake, "--type", "rc", "--components", pairs)
    check("with nothing in the way, five tags take two pushes",
          (code, [len(line.split()) for line in log.read_text().splitlines()]), (0, [4, 2]))
    check("  ...all of them out", world.heads(world.origin), world.heads(world.root))


def names_in_release_json(base):
    print("\nrelease.json's component names")
    def config(components, **extra):
        return json.dumps({"components": {n: {"stages": ["dev", "prod"], "auto": None} for n in components},
                           **extra})

    for name in ("../x", "a/../b", "..", "-x", "a/-x", "/x", "x/", "a//b", ".x", "a.lock", "a b", "a;b", "a$(x)",
                 "a*", "a:b", "a@{1}", "a..b", "a.", "a\n", ""):
        raised = refusal(".github/release.json can't be used", lambda: build_info.read_config(config([name])))
        check(f"  ...{name!r} isn't a plain folder path", "plain folder path" in raised.why)
    for names, why in ((["web/app", "web-app"], "would share the GitHub environments web-app-<stage>"),
                       (["API", "api"], "would share the GitHub environments"),
                       (["web", "web/app"], "web/app is inside web"),
                       ([".", "api"], "only a repo's one component")):
        raised = refusal(".github/release.json can't be used", lambda: build_info.read_config(config(names)))
        check(f"  ...{', '.join(names)}: {why}", why in raised.why)
    for shared, why in (({"../x": ["api"]}, "isn't a plain folder path"), ({"/x": ["api"]}, "isn't a plain"),
                        ({"shared": ["web"]}, "lists the components that link it"),
                        ({"shared": []}, "lists the components that link it")):
        raised = refusal(".github/release.json can't be used",
                         lambda: build_info.read_config(config(["api"], shared=shared)))
        check(f"  ...shared {shared}: {why}", why in raised.why)
    locks = build_info.read_config(config(["api"], shared={"uv.lock": ["api"]}))[1]
    check("a shared path may be a lockfile", build_info.components_touched(["uv.lock"], ["api"], locks),
          {"api": ["uv.lock"]})
    found, shared = build_info.read_config(config(["api", "web/app"], shared={"internal/go": ["api"]}))
    check("a good one reads", ([c.environment("prod") for c in found.values()], shared),
          (["api-prod", "web-app-prod"], {"internal/go": ["api"]}))

    world, fake = two_components(base, "names")
    for text, why in (("../v1.0.0", "no release or candidate tag"), ("nope/v1.0.0", "there is no component nope"),
                      ("-x/latest", "there is no component -x"), ("v1.0.0", "names no component"), ("latest", "doesn't say which component")):
        raised = refusal(why, lambda: world.repo.for_tag(text))
    check("a tag names its component", world.repo.for_tag("web/app/v1.4.0")[0].name, "web/app")
    refusal("is web/app's, not api's", lambda: world.repo.pick("api").for_tag("web/app/v1.4.0"))


# The cut with a GitHub that answers: what a run on git alone can't reach.

def released(world, fake):
    """v0.2.0 published, main working toward 0.2.1 with one fragment."""
    world.start("0.2.0")
    world.commit("release v0.2.0")
    world.tag("v0.2.0")
    fake.states["v0.2.0"] = "published"
    world.write("version.txt", "0.2.1\n")
    world.commit("bump to v0.2.1")
    world.fragment("fix", "fixed")
    world.commit("fix")


def cut_against_github(base):
    print("\ncut.py with a GitHub")
    world, fake = World(base, "github"), FakeGitHub()
    released(world, fake)
    cutter = cut.Cut(world.repo, fake, "2026-02-01")
    head = world.git("rev-parse", "HEAD")

    for state in ("failed", "running", "missing"):
        fake.checks[head] = state
        raised = refusal("ci.yml", lambda: cutter.plan("rc", "patch"))
        check(f"  ...{state}: an agent's prompt, unless only waiting helps",
              bool(raised.prompt) != bool(raised.next) and bool(raised.next) == (state == "running"))
    del fake.checks[head]

    fake.states["v0.2.1-rc.1"] = "draft"
    refusal("already has a Release for v0.2.1-rc.1", lambda: cutter.plan("rc", "patch"))
    del fake.states["v0.2.1-rc.1"]

    # origin turns the push down: the draft, the tag and the commits go
    hook = world.origin / "hooks" / "pre-receive"
    hook.write_text("#!/bin/sh\necho no pushes today >&2\nexit 1\n")
    hook.chmod(0o755)
    for kind in ("rc", "release", "bump"):
        level = "minor" if kind == "bump" else "patch"
        before = world.heads(world.root)
        plan = cutter.plan(kind, level)
        raised = refusal("the push failed", lambda: cutter.apply(plan))
        check(f"  ...{kind}: says what origin said", "no pushes today" in raised.why)
        check(f"  ...{kind}: main and the tags are as they were", world.heads(world.root), before)
        check(f"  ...{kind}: the tree is clean", world.repo.changes(), [])
        check(f"  ...{kind}: no draft is left", sorted(fake.states), ["v0.2.0"])
    check("  ...the two tagged kinds deleted their drafts", fake.deleted, ["v0.2.1-rc.1", "v0.2.1"])
    hook.unlink()

    # the draft can't be made: nothing is pushed
    def no_draft(tag, notes):
        raise build_info.Refusal("the draft Release couldn't be made", "gh said no")

    fake.create_draft, remote = no_draft, world.heads(world.origin)
    plan = cutter.plan("rc", "patch")
    refusal("the draft Release couldn't be made", lambda: cutter.apply(plan))
    check("  ...nothing pushed, nothing left", (world.heads(world.origin), world.heads(world.root)),
          (remote, remote))
    del fake.create_draft

    plan, summary = world.cut(fake, "release")
    check("the draft carries the changelog section", fake.notes["v0.2.1"], "### Fixed\n\n- Change fix")
    check("  ...and the summary links the tag to it",
          "[v0.2.1](https://github.com/example/flows/releases/tag/v0.2.1)" in summary.markdown())

    # A release that is only a draft hasn't been received: the level still counts from 0.2.0
    world.fragment("more")
    world.commit("more")
    raised = refusal("v0.2.1 isn't in prod yet", lambda: cutter.plan("rc", "minor"))
    check("  ...a release in flight, with a prompt", "--tag v0.2.1 --stage prod" in raised.prompt)
    refusal("v0.2.1 isn't in prod yet", lambda: cutter.plan("release", "patch"))
    refusal("v0.2.1 isn't in prod yet", lambda: cutter.plan("bump", "major"))
    fake.record_deployment("v0.2.1", "prod", "submitted")  # a store has it, its Release still a draft
    check("a draft release isn't the last published", cutter.plan("rc", "minor").tag, "v0.3.0-rc.1")
    check("  ...version.txt, higher, wins over a patch", cutter.plan("rc", "patch").tag, "v0.2.2-rc.1")

    # Withdrawn (its Release deleted): the version is left unused and its section is renamed
    del fake.states["v0.2.1"]
    plan, _ = world.cut(fake, "rc")
    text = (world.root / "CHANGELOG.md").read_text()
    check("a withdrawn release's section becomes the next one's", plan.tag, "v0.2.2-rc.1")
    check("  ...renamed, undated, with both entries",
          "## [v0.2.2]\n" in text and "[v0.2.1]" not in text and "Change fix" in text and "Change more" in text)

    # A pre-release isn't published either; a published one moves the line on
    fake.states.update({"v0.2.2-rc.1": "prerelease", "v0.2.0": "published"})
    plan, _ = world.cut(fake, "release")
    fake.states[plan.tag] = "published"
    check("after it is published, patch counts from it", cutter.plan("rc", "patch").tag, "v0.2.3-rc.1")

    # Release tags with no Release and no Build line are from before cut.py: published
    old = World(base, "adopting")
    old.start("1.4.0")
    old.commit("1.4.0")
    old.tag("v1.4.0", built=False)
    old.commit("next")
    check("a tag from before cut.py counts as published",
          cut.Cut(old.repo, FakeGitHub(), "2026-02-01").plan("rc", "patch").tag, "v1.4.1-rc.1")

    # A CHANGELOG that never dated a released version isn't taken for a candidate's
    old.write("CHANGELOG.md", "# Changelog\n\n## [1.4.0]\n\n- Shipped\n")
    old.commit("undated")
    old.fragment("later")
    old.commit("later")
    old.cut(FakeGitHub(), "rc")
    text = (old.root / "CHANGELOG.md").read_text()
    check("a released section with no date is kept", "## [1.4.1]" in text and "## [1.4.0]\n\n- Shipped" in text)

    # Cut off mid-push: what landed is left alone, what didn't is undone
    for landed in (True, False):
        world, fake = World(base, f"cut-off-{landed}"), FakeGitHub()
        released(world, fake)
        cutter = cut.Cut(world.repo, fake, "2026-02-01")
        plan, before = cutter.plan("release", "patch"), world.heads(world.root)
        push = cutter.push

        def interrupted(*args, push=push, landed=landed):
            if landed:
                push(*args)
            raise KeyboardInterrupt

        cutter.push = interrupted
        try:
            cutter.apply(plan)
            check("an interrupted cut re-raises", False)
        except KeyboardInterrupt:
            pass
        if landed:
            check("interrupted after the push landed: the draft stays", fake.states.get("v0.2.1"), "draft")
            check("  ...and so does the tag", world.git("tag", "--list", "v0.2.1"), "v0.2.1")
        else:
            check("interrupted before it landed: undone", world.heads(world.root), before)
            check("  ...the draft too", "v0.2.1" not in fake.states)


def checkout_of(world):
    """What a cut must leave alone in the caller's checkout."""
    return (world.git("rev-parse", "HEAD"), world.git("symbolic-ref", "HEAD"), world.git("status", "--porcelain"),
            world.git("worktree", "list", "--porcelain").count("worktree "),
            world.git("for-each-ref", "--format=%(refname) %(objectname)", "refs/heads", "refs/tags"))


def on_origin(world):
    return world.git_in(world.origin, "for-each-ref", "--format=%(refname) %(objectname)", "refs/heads",
                        "refs/tags")


def moved_past(base, name):
    """v0.2.1-rc.1 in test, then more work on main."""
    world, fake = World(base, name), FakeGitHub()
    released(world, fake)
    world.cut(fake, "rc")
    world.fragment("later")
    world.commit("later")
    return world, fake


def refuse_pushes(world, said="no pushes today"):
    hook = world.origin / "hooks" / "pre-receive"
    hook.write_text(f"#!/bin/sh\necho {said} >&2\nexit 1\n")
    hook.chmod(0o755)
    return hook


def cut_at(base):
    print("\ncut.py --at")
    world, fake = moved_past(base, "at")
    cutter = cut.Cut(world.repo, fake, "2026-02-01")
    rc = world.git("rev-parse", "v0.2.1-rc.1^{commit}")

    before, there = checkout_of(world), on_origin(world)
    plan = cutter.plan("release", "patch", "v0.2.1-rc.1")
    text = cutter.preview(plan).text()
    check("a tag main has moved past: the cut would open the branch",
          (plan.branch, plan.opens, plan.tag, plan.head), ("release/v0.2", True, "v0.2.1", rc))
    check("  ...and says so", f"Would: open release/v0.2 at {rc[:7]}, fold" in text and
          "On: release/v0.2, which this cut would open" in text and "--at v0.2.1-rc.1" in text)
    check("  ...with no bump commit", "bump to" not in text and "push both" in text)
    check("  ...changing nothing", (checkout_of(world), on_origin(world)), (before, there))

    hook = refuse_pushes(world)
    raised = refusal("the push failed", lambda: cutter.apply(plan))
    check("a failed cut --at says what origin said", "no pushes today" in raised.why)
    check("  ...leaves origin as it was, with no branch", on_origin(world), there)
    check("  ...and the caller's checkout, with no tag or worktree", checkout_of(world), before)
    check("  ...and no draft", "v0.2.1" not in fake.states)
    hook.unlink()

    summary = cutter.apply(cutter.plan("release", "patch", "v0.2.1-rc.1"))
    head = world.branches()["release/v0.2"]
    check("the cut opens the branch and tags it, in one push",
          (world.git("rev-parse", "v0.2.1^{commit}"), world.git("rev-parse", f"{head}~1")), (head, rc))
    check("  ...leaving the caller on main, with no local branch",
          (world.git("symbolic-ref", "--short", "HEAD"), world.git("branch", "--list", "release/*")), ("main", ""))
    check("  ...version.txt on the branch is the candidate's",
          world.git("show", f"{head}:version.txt"), "0.2.1")
    check("  ...the summary says what it opened", f"opened release/v0.2 at {rc[:7]}" in summary.text()
          and "Then: once it is in prod, merge main into release/v0.2" in summary.text())

    # the branch moves, or goes, between the plan and the push
    world.fix("release/v0.2", "hotfix")
    fake.states["v0.2.1"] = "published"
    fake.record_deployment("v0.2.1", "prod", "live")
    plan = cutter.plan("release", "patch", "release/v0.2")
    world.fix("release/v0.2", "meanwhile")
    there = on_origin(world)
    raised = refusal("the push failed", lambda: cutter.apply(plan))
    check("a moved release branch isn't pushed over", (on_origin(world), "moved, made or deleted" in raised.why),
          (there, True))
    plan = cutter.plan("release", "patch", "release/v0.2")
    world.git_in(world.origin, "update-ref", "-d", "refs/heads/release/v0.2")
    refusal("the push failed", lambda: cutter.apply(plan))
    check("a deleted release branch isn't made again", world.branches(), {})
    check("  ...and the tag isn't left behind", world.git("tag", "--list", "v0.2.2"), "")

    world, fake = moved_past(base, "raced")
    cutter = cut.Cut(world.repo, fake, "2026-02-01")
    plan = cutter.plan("release", "patch", "v0.2.1-rc.1")
    world.git_in(world.origin, "update-ref", "refs/heads/release/v0.2", "refs/heads/main")
    there = on_origin(world)
    refusal("the push failed", lambda: cutter.apply(plan))
    check("a branch opened meanwhile isn't pushed over", on_origin(world), there)

    # what at= refuses
    world, fake = moved_past(base, "bad-at")
    cutter = cut.Cut(world.repo, fake, "2026-02-01")
    refusal("there is no branch, tag or commit nonsense", lambda: cutter.plan("rc", "patch", "nonsense"))
    refusal("there is no branch, tag or commit --help", lambda: cutter.plan("rc", "patch", "--help"))
    refusal("there is no branch release/v0.9 on origin", lambda: cutter.plan("rc", "patch", "release/v0.9"))
    world.git("switch", "-q", "-c", "topic")
    world.commit("topic", push=False)
    world.git("push", "-q", "origin", "topic")
    refusal("topic isn't a commit of main or of a version tag", lambda: cutter.plan("rc", "patch", "topic"))
    refusal("HEAD is on topic, not main", lambda: cutter.plan("rc", "patch"))
    check("at= reaches main from any checkout", cutter.plan("rc", "patch", "main").branch, "main")
    world.git("switch", "-q", "main")
    check("at= a commit that is main's head cuts on main", cutter.plan("rc", "patch", "HEAD").branch, "main")
    refusal("level=build repeats a release on its release branch",
            lambda: cutter.plan("release", "build"))
    refusal("level=build cuts a release again", lambda: cutter.plan("rc", "build"))


def cut_on_branch(base):
    print("\ncut.py on a release branch")
    world, fake = moved_past(base, "branch")
    world.cut(fake, "release")
    cutter = cut.Cut(world.repo, fake, "2026-02-01")
    world.git("push", "-q", "origin", "v0.2.1^{commit}:refs/heads/release/v0.2")
    refusal("level=minor isn't cut on a release branch",
            lambda: cutter.plan("release", "minor", "release/v0.2"))
    refusal("a bump is made on main", lambda: cutter.plan("bump", "minor", "release/v0.2"))

    # D15: the same version again, until its GitHub Release is published
    plan = cutter.plan("release", "build", "release/v0.2")
    check("level=build on an unpublished release is +2", plan.tag, "v0.2.1+2")
    fake.states["v0.2.1"] = "prerelease"
    check("  ...a pre-release isn't used up", cutter.plan("release", "build", "release/v0.2").tag, "v0.2.1+2")
    fake.states["v0.2.1"] = "published"
    raised = refusal("v0.2.1 can't be cut again", lambda: cutter.plan("release", "build", "release/v0.2"))
    check("  ...because it is published", "v0.2.1's GitHub Release is published" in raised.why and bool(raised.prompt))
    check("  ...and the command it hands back takes the next patch",
          "--level patch --at release/v0.2" in raised.prompt and "--level build" not in raised.prompt)
    fake.states["v0.2.1"] = "draft"
    world.on_branch("release/v0.2")
    world.write(".github/release.json", json.dumps({"components": {".": {"stages": ["dev", "prod"],
                                                                        "tag_publishes": True}}}))
    world.commit("a library", push=False)
    world.push_branch("release/v0.2")
    raised = refusal("v0.2.1 can't be cut again", lambda: cutter.plan("release", "build", "release/v0.2"))
    check("  ...and never where the tag is the publication", "tag is its publication" in raised.why)

    # cut from a checkout of the branch: in place
    world.on_branch("release/v0.2")
    world.git("reset", "-q", "--hard", "HEAD~1")
    world.git("push", "-q", "--force", "origin", "release/v0.2")
    world.fix("release/v0.2", "hotfix")
    world.on_branch("release/v0.2")
    plan, summary = world.cut(fake, "release")
    check("on a checkout of the branch, no at= is needed",
          (plan.branch, plan.tag, plan.opens), ("release/v0.2", "v0.2.2", False))
    check("  ...the local branch moves with origin's",
          world.git("rev-parse", "HEAD"), world.branches()["release/v0.2"])
    world.commit("not pushed", push=False)
    refusal("release/v0.2 isn't origin/release/v0.2", lambda: cutter.plan("rc", "patch"))
    world.git("reset", "-q", "--hard", "origin/release/v0.2")
    world.git("switch", "-q", "main")
    fake.record_deployment("v0.2.2", "prod", "live")
    refusal("v0.2.2 is already tagged",
            lambda: (world.git("push", "-q", "--force", "origin", "v0.2.1^{commit}:refs/heads/release/v0.2"),
                     cutter.plan("release", "patch", "release/v0.2")))
    world.git("push", "-q", "--force", "origin", "v0.2.2^{commit}:refs/heads/release/v0.2")

    # a squash-merged fix has no run of its own: its pull request's is read
    world.fix("release/v0.2", "squashed")
    head = world.branches()["release/v0.2"]
    fake.checks[head] = "missing"
    raised = refusal("ci.yml hasn't run", lambda: cutter.plan("rc", "patch", "release/v0.2"))
    check("  ...says how a branch's commit is read", "pull request that merged it into release/v0.2" in raised.prompt)
    number = fakes.open_pull(fake, world, "release/v0.2", base="release/v0.2")
    tested = world.git("rev-parse", "HEAD")
    fake.prs[number].update(state="closed", merged=True, head=tested, merge_sha=head)
    check("with it, the pull request's run counts", cutter.plan("rc", "patch", "release/v0.2").tag, "v0.2.3-rc.1")
    fake.checks[tested] = "failed"
    refusal("ci.yml failed", lambda: cutter.plan("rc", "patch", "release/v0.2"))
    del fake.checks[head]

    # main goes into the branch last
    world.fragment("on-main")
    world.commit("on main")
    world.merge_main("release/v0.2", "0.2.3")
    raised = refusal("main was merged into release/v0.2", lambda: cutter.plan("rc", "patch", "release/v0.2"))
    check("  ...with a prompt", bool(raised.prompt))

    # the build code has room for 99 commits on a branch
    world, fake = moved_past(base, "full")
    world.git("push", "-q", "origin", "v0.2.1-rc.1^{commit}:refs/heads/release/v0.2")
    world.on_branch("release/v0.2")
    for number in range(99):
        world.git("commit", "-q", "--allow-empty", "-m", f"fix {number}")
    world.push_branch("release/v0.2")
    refusal("release/v0.2 has no room", lambda: cut.Cut(world.repo, fake, "2026-02-01").plan("rc", "patch",
                                                                                            "release/v0.2"))


def trial_then_repeat(base):
    print("\na candidate tries the fix, then the release is cut again")
    world, fake = World(base, "trial"), FakeGitHub()
    released(world, fake)
    world.cut(fake, "release")
    world.git("push", "-q", "origin", "v0.2.1^{commit}:refs/heads/release/v0.2")
    world.fix("release/v0.2", "rejected")
    trial, _ = world.cut(fake, "rc", "patch", "release/v0.2")
    again, _ = world.cut(fake, "release", "build", "release/v0.2")
    check("level=build passes over the branch's own candidate", (trial.tag, again.tag), ("v0.2.2-rc.1", "v0.2.1+2"))
    log = world.git("show", "v0.2.1+2:CHANGELOG.md")
    check("  ...whose notes join the repeated release's section",
          (log.count("## [v0.2.1]"), "v0.2.2" in log, "Change rejected" in log, "Change fix" in log),
          (1, False, True, True))
    fake.record_deployment("v0.2.1+2", "prod", "live")
    fake.states["v0.2.1+2"] = "published"
    world.merge_main("release/v0.2", "0.2.2")
    world.merge_back(fake, "release/v0.2")
    branching(world, fake, "close")
    check("  ...and the branch closes, the candidate left behind", world.branches(), {})


def older_line(base):
    print("\na hotfix behind what shipped")
    world, fake = World(base, "older"), FakeGitHub()
    released(world, fake)
    world.cut(fake, "release")
    fake.states.pop("v0.2.1")  # withdrawn: the tag stays
    world.git("push", "-q", "origin", "v0.2.0^{commit}:refs/heads/release/v0.2")
    world.fix("release/v0.2", "urgent")
    cutter = cut.Cut(world.repo, fake, "2026-02-01")
    check("a withdrawn release's number is passed by", cutter.plan("release", "patch", "release/v0.2").tag, "v0.2.2")

    world.on_branch("release/v0.2")
    fake.checks[world.git("rev-parse", "HEAD")] = "running"
    os.environ["GITHUB_ACTIONS"] = "true"
    raised = refusal("ci.yml is still running", lambda: cut.Cut(world.repo, fake, "2026-02-01").plan("release", "patch"))
    del os.environ["GITHUB_ACTIONS"]
    check("a retry dispatched on a branch with no at= still names it", "-f at=release/v0.2" in raised.next)
    fake.checks.clear()
    world.git("switch", "-q", "main")

    world.git_in(world.origin, "update-ref", "-d", "refs/heads/release/v0.2")
    world.fragment("feature")
    world.commit("feature")
    world.cut(fake, "release", "minor")
    fake.states["v0.3.0"] = "published"
    world.git("push", "-q", "origin", "v0.2.0^{commit}:refs/heads/release/v0.2")
    world.fix("release/v0.2", "backport")
    _, summary = world.cut(fake, "release", "patch", "release/v0.2")
    check("a hotfix behind a published release is never offered as latest", "--latest=false" in summary.text())


def command_line(world, fake, *args):
    """cut.py as it is run, in the world, with the fake for GitHub: (exit code, output)."""
    real, here = cut.connect, Path.cwd()
    cut.connect = lambda repo: fake
    try:
        os.chdir(world.root)
        out = io.TextIOWrapper(io.BytesIO(), encoding="utf-8", write_through=True)
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = cut.main(list(args))
        return code, out.buffer.getvalue().decode()
    finally:
        cut.connect = real
        os.chdir(here)


def locks(base):
    print("\ncut.py's locks")
    world, fake = World(base, "locked"), FakeGitHub()
    released(world, fake)
    world.git("push", "-q", "origin", "v0.2.0^{commit}:refs/heads/release/v0.2")
    before = (checkout_of(world), on_origin(world))
    for kind, level in (("rc", "patch"), ("release", "patch"), ("bump", "minor")):
        code, text = command_line(world, fake, "--type", kind, "--level", level)
        check(f"a {kind} on main while a release branch is open exits non-zero", code, 1)
        check("  ...the summary names the branch and prints an agent prompt",
              "Refused to cut: release/v0.2 is open" in text and "\nPrompt:\n" in text
              and "bring release/v0.2 back to main" in text and "--action close" in text)
    check("  ...changing nothing", (checkout_of(world), on_origin(world)), before)
    os.environ["GITHUB_ACTIONS"] = "true"
    text = command_line(world, fake, "--type", "rc", "--dry-run")[1]
    del os.environ["GITHUB_ACTIONS"]
    check("  ...a dry run too, with the workflows to run in Actions",
          "gh workflow run branch.yml -f action=close -f dry_run=false" in text
          and "gh workflow run cut.yml -f type=rc -f level=patch -f dry_run=false" in text)
    check("the branch itself cuts", cut.Cut(world.repo, fake, "2026-02-01").plan("rc", "patch",
                                                                                "release/v0.2").tag, "v0.2.1-rc.1")

    # opened between a cut's plan and its push
    world.git_in(world.origin, "update-ref", "-d", "refs/heads/release/v0.2")
    cutter = cut.Cut(world.repo, fake, "2026-02-01")
    plan, before = cutter.plan("release", "patch"), (checkout_of(world), on_origin(world))
    world.git("push", "-q", "origin", "v0.2.0^{commit}:refs/heads/release/v0.2")
    opened = on_origin(world)
    raised = refusal("the push failed", lambda: cutter.apply(plan))
    check("a branch opened while a cut on main was being made stops it",
          ("release/v0.2 is open" in raised.why, checkout_of(world), on_origin(world)), (True, before[0], opened))
    check("  ...and takes its draft back", "v0.2.1" not in fake.states)
    world.git_in(world.origin, "update-ref", "-d", "refs/heads/release/v0.2")

    # a release in flight: only its own branch cuts
    _, summary = world.cut(fake, "release")
    refusal("v0.2.1 isn't in prod yet", lambda: cutter.plan("rc", "patch"))
    world.git("push", "-q", "origin", "v0.2.0^{commit}:refs/heads/release/v0.2")
    raised = refusal("v0.2.1 isn't in prod yet", lambda: cutter.plan("rc", "patch", "release/v0.2"))
    check("  ...a branch that doesn't hold it can't cut either", bool(raised.prompt))
    world.git("push", "-q", "--force", "origin", "v0.2.1^{commit}:refs/heads/release/v0.2")
    world.fix("release/v0.2", "build-fix")
    check("its own branch can, as the same version", cutter.plan("release", "build", "release/v0.2").tag, "v0.2.1+2")
    plan, _ = world.cut(fake, "release", "patch", "release/v0.2")
    check("  ...or the next patch", plan.tag, "v0.2.2")

    # a higher release that holds it ends its turn in flight
    world.git_in(world.origin, "update-ref", "-d", "refs/heads/release/v0.2")
    refusal("v0.2.2 isn't in prod yet", lambda: cutter.plan("rc", "minor"))
    fake.record_deployment("v0.2.2", "prod", "live")
    check("v0.2.1, never in prod, no longer counts once v0.2.2 is there, which holds it",
          github.in_flight(world.repo, fake, fake.releases()), [])
    del fake.deployed[:]
    fake.record_deployment("v0.2.1", "prod", "live")
    check("  ...and one in prod doesn't stand in for a higher one",
          [tag.name for tag in github.in_flight(world.repo, fake, fake.releases())], ["v0.2.2"])
    del fake.states["v0.2.2"]
    check("a withdrawn release isn't in flight", github.in_flight(world.repo, fake, fake.releases()), [])


class Answers:
    """Stands in for subprocess.run: saved `gh api` output by a part of the path."""

    def __init__(self, answers, code=0, error=""):
        self.answers, self.code, self.error, self.calls = answers, code, error, []

    def __call__(self, command, **kwargs):
        self.calls.append((command, kwargs.get("input")))
        out = next((text for part, text in self.answers if any(part in word for word in command)), "[]")
        return subprocess.CompletedProcess(command, self.code, out, self.error)


def item(tag, draft=False, prerelease=False, number=1):
    return {"id": number, "tag_name": tag, "draft": draft, "prerelease": prerelease,
            "html_url": f"https://github.com/o/r/releases/{number}"}


def workflow(path, status="completed", conclusion="success", number=1, sha="a" * 40):
    return {"id": number, "path": f".github/workflows/{path}", "status": status, "conclusion": conclusion,
            "head_sha": sha, "html_url": f"https://github.com/o/r/actions/runs/{number}"}


def github_py():
    print("\ngithub.py")

    def public(kind):
        return sorted(name for name in dir(kind) if not name.startswith("_") and callable(getattr(kind, name)))

    check("the fake has GitHub's public methods", public(FakeGitHub), public(github.GitHub))
    check("  ...and so has NoGitHub", public(github.NoGitHub), public(github.GitHub))

    pages = json.dumps([item("v1.0.0", draft=True), item("v1.1.0", prerelease=True, number=2)]) + "\n" + json.dumps(
        [item("v1.0.0", number=3), item("v1.2.0", draft=True, number=4)])
    answers = Answers([("releases?", pages)])
    found = github.GitHub("o/r", answers).releases()
    check("releases() reads every page, the furthest state winning",
          {tag: release.state for tag, release in found.items()},
          {"v1.0.0": "published", "v1.1.0": "prerelease", "v1.2.0": "draft"})
    check("  ...through gh api, paginated, on the host",
          answers.calls[0][0], ["gh", "api", "--hostname", "github.com", "--method", "GET", "--paginate",
                                "repos/o/r/releases?per_page=100"])

    def ci(*runs, jobs=()):
        answers = Answers([("runs?head_sha", json.dumps({"workflow_runs": list(runs)})),
                           ("/jobs?", json.dumps({"jobs": [{"name": n, "conclusion": c} for n, c in jobs]}))])
        return github.GitHub("o/r", answers).ci("a" * 40)[0]

    check("ci: a green ci.yml passed", ci(workflow("ci.yml")), "passed")
    check("ci: none for the commit", ci(), "missing")
    check("ci: another commit's doesn't count", ci(workflow("ci.yml", sha="b" * 40)), "missing")
    check("ci: nor another workflow's", ci(workflow("lint.yml")), "missing")
    check("ci: still running", ci(workflow("ci.yml", status="in_progress", conclusion=None)), "running")
    check("ci: failed", ci(workflow("ci.yml", conclusion="failure")), "failed")
    check("ci: one green run is enough",
          ci(workflow("ci.yml", conclusion="failure"), workflow("ci.yml", number=2)), "passed")
    check("ci: dev.yml with green ci jobs, its deploy failed",
          ci(workflow("dev.yml", conclusion="failure"),
             jobs=[("ci / test", "success"), ("ci / build", "skipped"), ("deploy", "failure")]), "passed")
    check("ci: dev.yml with no component to build or deploy",
          ci(workflow("dev.yml"), jobs=[("ci / test", "success"), ("ci / changed", "skipped"),
                                        ("ci / build", "skipped"), ("plan", "success"), ("build", "skipped"),
                                        ("deploy", "skipped")]), "passed")
    check("ci: dev.yml with one component's build and deploy failed",
          ci(workflow("dev.yml", conclusion="failure"),
             jobs=[("ci / test", "success"), ("build api / build", "failure"), ("deploy api", "failure"),
                   ("deploy web/app", "success")]), "passed")
    check("ci: release.yml with a red ci job",
          ci(workflow("release.yml", conclusion="failure"), jobs=[("ci / test", "failure")]), "failed")
    check("ci: a skipped ci job proves nothing",
          ci(workflow("dev.yml"), jobs=[("ci", "skipped")]), "failed")
    check("ci: dev.yml with no ci job doesn't count", ci(workflow("dev.yml"), jobs=[("deploy", "success")]),
          "missing")

    answers = Answers([("repos/o/r/releases", json.dumps(item("v1.0.0", draft=True)))])
    github.GitHub("o/r", answers).create_draft("v1.0.0", "notes @someone")
    check("create_draft posts a draft as JSON on stdin", json.loads(answers.calls[0][1]),
          {"tag_name": "v1.0.0", "name": "v1.0.0", "body": "notes @someone", "draft": True})
    answers = Answers([("repos/o/r/releases", json.dumps(item("v1.0.0", draft=True, number=7)))])
    client = github.GitHub("o/r", answers)
    client.delete_draft("v1.0.0")
    check("delete_draft deletes nothing this run didn't make", answers.calls, [])
    client.create_draft("v1.0.0", "")
    client.delete_draft("v1.0.0")
    check("  ...and only the draft it did, by id",
          [command[-1] for command, _ in answers.calls if "DELETE" in command], ["repos/o/r/releases/7"])

    def pr(number, repo, ref="release/v0.2", base="main", merged=True):
        return {"number": number, "html_url": f"https://github.com/o/r/pull/{number}", "state": "closed",
                "merged_at": "2026-01-02T00:00:00Z" if merged else None, "draft": False, "merge_commit_sha": "m" * 40,
                "head": {"sha": "h" * 40, "ref": ref, "repo": None if repo is None else {"full_name": repo}},
                "base": {"ref": base}}

    listed = json.dumps([pr(1, "O/R"), pr(2, "someone/r"), pr(3, None), pr(4, "o/r", ref="other"),
                         pr(5, "o/r", base="release/v0.2")])
    answers = Answers([("pulls?", listed)])
    client = github.GitHub("o/r", answers)
    found = client.pulls(base="main", head="release/v0.2")
    check("pulls() with head: this repo's branch only, never a fork's", [p.number for p in found], [1])
    check("  ...asked for by owner and branch", answers.calls[-1][0][-1],
          "repos/o/r/pulls?state=all&base=main&per_page=100&head=o:release%2Fv0.2")
    check("  ...with merged, head and merge commit", (found[0].merged, found[0].head, found[0].merge_sha),
          (True, "h" * 40, "m" * 40))
    check("pulls() into a branch keeps a fork's, whose run is this repo's",
          [p.number for p in client.pulls(base="release/v0.2")], [5])
    check("  ...fork or not", [p.number for p in github.GitHub("o/r", Answers([("pulls?", json.dumps(
        [pr(6, "someone/r", base="release/v0.2")]))])).pulls(base="release/v0.2")], [6])
    answers = Answers([("pulls/7", json.dumps(dict(pr(7, "o/r"), mergeable=True, mergeable_state="clean")))])
    one = github.GitHub("o/r", answers).pull(7)
    check("pull() says whether it can merge", (one.number, one.mergeable, one.merge_state), (7, True, "clean"))
    del answers.calls[:]
    github.GitHub("o/r", answers).merge_pull(7, "h" * 40)
    check("merge_pull() squash-merges only the head it is given",
          (answers.calls[0][0][-3], json.loads(answers.calls[0][1])),
          ("repos/o/r/pulls/7/merge", {"sha": "h" * 40, "merge_method": "squash"}))

    def missing(*args, **kwargs):
        raise FileNotFoundError("gh")

    refusal("GitHub can't be read", github.GitHub("o/r", missing).releases)
    raised = refusal("GitHub can't be read",
                     github.GitHub("o/r", Answers([], code=1, error="error\nnot logged in\n")).releases)
    check("  ...with what gh said", "not logged in" in raised.why)

    summary = github.Summary("Would cut v1")
    summary.add("Commits", "1 since v0", ["abc ``` <img src=x> ##[add-mask] end"])
    summary.add("Why", "a `tick` <b> [x](http://e) | #1")
    text = summary.markdown()
    check("the Markdown summary escapes a value", r"a \`tick\` &lt;b&gt; \[x\]\(http://e\) \| \#1" in text)
    check("  ...and fences lines in more ticks than they hold", "````text\n" in text)
    check("clean() breaks runner commands and hides URL credentials",
          build_info.clean("::error::x\n##[warning] https://u:secret@h/r\x1b[31m"),
          ": error::x ## [warning] https://***@h/r[31m")
    check("  ...indented ones too", build_info.clean("  ::add-mask::x"), "  : add-mask::x")


def connecting(base):
    print("\nconnect()")
    os.environ.pop("GH_HOST", None)

    def connect(*url, push=None):
        world = World(base, f"connect{len(list(base.iterdir()))}")
        world.git("remote", "remove", "origin")
        if url:
            world.git("remote", "add", "origin", url[0])
        if push:
            world.git("remote", "set-url", "--push", "origin", push)
        found = github.connect(world.repo)
        return None if isinstance(found, github.NoGitHub) else (found.host, found.name)

    check("no origin is a scratch repo", connect(), None)
    for url in ("/srv/x.git", "../x.git", "file:///srv/x.git", "./a:b/x"):
        check(f"{url} is on disk", connect(url), None)
    for url, want in (("https://github.com/o/r.git", ("github.com", "o/r")),
                      ("https://token:x@github.com/o/r", ("github.com", "o/r")),
                      ("git@github.com:o/r.git", ("github.com", "o/r")),
                      ("ssh://git@ssh.github.com:443/o/r.git", ("github.com", "o/r")),
                      ("https://git.example.com/o/r.git", ("git.example.com", "o/r"))):
        check(f"{url} is a remote", connect(url), want)
    check("a push URL that isn't on disk isn't a scratch repo",
          connect("/srv/x.git", push="git@github.com:o/r.git"), ("github.com", "o/r"))
    refusal("GitHub can't be read", lambda: connect("git@host:onlyone"))
    os.environ["GH_HOST"] = "github.com"
    check("GH_HOST names the host behind an ssh alias", connect("git@alias:o/r"), ("github.com", "o/r"))
    del os.environ["GH_HOST"]


def main():
    fakes.isolate()
    flows = json.loads(FLOWS.read_text(encoding="utf-8"))["flows"]
    with tempfile.TemporaryDirectory() as scratch:
        base = Path(scratch).resolve()  # macOS: /var is a link to /private/var
        print("test_flows.py")
        ran = []
        for flow in flows:
            before = fakes.failures
            with contextlib.redirect_stdout(io.StringIO()) as quiet:  # the failures go to stderr
                run_flow(base, flow)
            ran.append(flow["number"])
            result = "ok  " if fakes.failures == before else "FAIL"
            print(f"  {result}  flow {flow['number']} ({flow['title']}): "
                  f"{len(quiet.getvalue().splitlines())} checks passed")
        check("every flow ran", ran, [1, 2, 3, 4, 5])
        cut_against_github(base)
        cut_at(base)
        cut_on_branch(base)
        locks(base)
        trial_then_repeat(base)
        older_line(base)
        names_in_release_json(base)
        components(base)
        together(base)
        batches(base)
        github_py()
        connecting(base)
    if fakes.failures:
        print(f"test_flows: {fakes.failures} failure(s)", file=sys.stderr)
        return 1
    print("test_flows: all passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
