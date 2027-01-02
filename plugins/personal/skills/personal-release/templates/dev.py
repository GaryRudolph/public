#!/usr/bin/env python3
"""Which components dev.yml builds, and what dev holds. Copy to scripts/dev.py,
with build_info.py and github.py; dev.yml runs it, and in a repo with several
components ci.yml does too.

    dev.py plan [--base REF]
    dev.py check --component NAME
    dev.py record --component NAME

A repo with one component at its root builds and deploys it on every merge:
plan says so without asking anything, and dev.yml runs neither check nor record.

With several, a component is its folder and each "shared" folder of
.github/release.json that lists it. plan names those that changed since the
commit each last deployed to dev, which record wrote down after that deploy:
not since the push's "before", so a run that failed or never started loses
nothing. A component with no record there, or one that isn't behind this
commit, counts as never deployed. One with no dev stage is built by no merge.
With --base, plan names what the commits after REF touch, for the build on a
pull request.

plan prints "matrix=" (a JSON list, a part a component) and "several=" for
$GITHUB_OUTPUT. check refuses a component whose build in this run didn't pass,
and prints "deploy=false" when dev already holds a newer merge. record marks
dev as holding HEAD: only after the deploy, as the job's last step. What is
said to a person goes to stderr and the run's summary.

Exits 0, 1 when it refuses, 2 on a bad command line. Python 3.9's standard
library, git, and gh.
"""

import argparse
import json
import os
import re
import sys

sys.dont_write_bytecode = True  # a scripts/__pycache__/ would make the tree dirty

from build_info import Refusal, Repo, clean  # noqa: E402
from github import DEV_TASK, Summary, connect, refused  # noqa: E402

SHA = re.compile(r"[0-9a-f]{40}")


class Dev:
    def __init__(self, repo, github, run_id=None, run_url=None):
        self.repo, self.github, self.run_id, self.run_url = repo, github, run_id, run_url

    def several(self):
        """Whether the repo has more than one component at its root."""
        return list(self.repo.config()[0]) != ["."]

    def view(self, name):
        """This repo as a component that a merge can deploy. The name comes from a
        workflow, so release.json's list is what accepts it."""
        view = self.repo.pick(name)
        if "dev" not in view.component().stages:
            raise Refusal(f"{view.name} has no dev stage", "no merge builds or deploys it",
                          next=f"add dev to {view.name}'s stages in .github/release.json")
        return view

    def held(self, environment):
        """The commit of the newest deploy record() wrote for the environment, or
        None. GitHub's own record of a job that names the environment isn't one."""
        for deployment in self.github.deployments(environment, DEV_TASK) or ():
            if SHA.fullmatch(deployment.ref) and self.github.succeeded(deployment.id) is not None:
                return deployment.ref
        return None

    def head(self):
        commit = self.repo.rev("HEAD")
        if not commit:
            raise Refusal("there is no commit yet", "a build is of a commit")
        return commit

    # plan

    def plan(self, base=None):
        """([component's name], {name: why it is or isn't among them}). Reads only."""
        components = self.repo.config()[0]
        if not self.several():
            return ["."], {".": "the repo's one component: every merge builds it"}
        self.repo.require_full_history("which components changed is read from the commits")
        head = self.head()
        if base is not None:
            since = self.repo.rev(base)
            if not since:
                raise Refusal(f"there is no commit {clean(base)}", "--base names where the change started",
                              next="check out with fetch-depth: 0, and give the base commit")
            touched = self.repo.touched(since, head)
            why = {name: f"changed: {', '.join(f'{folder}/' for folder in touched[name])}" if name in touched
                   else "unchanged" for name in components}
            return list(touched), why
        chosen, why, ranges = [], {}, {}
        for name, component in components.items():
            if "dev" not in component.stages:
                why[name] = "no dev stage: no merge builds it"
                continue
            last = self.held(component.environment("dev"))
            if not last:
                why[name] = "never deployed to dev"
            elif not self.repo.rev(last):
                why[name] = f"{last[:7]}, which dev last had, isn't here: counts as never deployed"
            elif not self.repo.is_ancestor(last, head):
                why[name] = f"{last[:7]}, which dev last had, isn't behind this commit: counts as never deployed"
            else:
                if last not in ranges:
                    ranges[last] = self.repo.touched(last, head)
                folders = ranges[last].get(name)
                if not folders:
                    why[name] = f"unchanged since {last[:7]}"
                    continue
                why[name] = f"changed since {last[:7]}: {', '.join(f'{folder}/' for folder in folders)}"
            chosen.append(name)
        return chosen, why

    def matrix(self, names):
        """What dev.yml and ci.yml run a job for, one a component."""
        components = self.repo.config()[0]
        return [{"component": name, "environment": components[name].environment("dev"),
                 "suffix": components[name].artifact_suffix} for name in names]

    # check

    def require_built(self, name):
        """Refuse unless every job of this run's `build <name>` passed: a matrix's
        other components don't speak for it."""
        jobs = self.github.jobs(self.run_id) if self.run_id else None
        if jobs is None:
            return
        latest = {}
        for job, conclusion, attempt in jobs:
            if job.startswith(f"build {name} / ") and attempt >= latest.get(job, (0, None))[0]:
                latest[job] = (attempt, conclusion)
        results = [conclusion for _, conclusion in latest.values()]
        if "success" not in results or any(result not in ("success", "skipped") for result in results):
            raise Refusal(f"{name}'s build didn't pass", "only what was built whole is deployed",
                          next=f"fix what \"build {name}\" says and merge it, or re-run the failed jobs")

    def check(self, name):
        """(the component's view, the newer commit dev holds or None)."""
        view = self.view(name)
        self.require_built(view.name)
        head = self.head()
        last = self.held(view.component().environment("dev"))
        if last and last != head:
            if not view.rev(last):  # deployed after this job's checkout
                if view.result("fetch", "-q", "--no-tags", "origin", "refs/heads/main").returncode != 0:
                    raise Refusal("origin's main couldn't be fetched",
                                  f"dev holds {last[:7]}, which may be newer than this run",
                                  next="re-run the failed jobs")
            if view.rev(last) and view.is_ancestor(head, last):
                return view, last
        return view, None

    # record

    def record(self, name):
        """(the component's view, the commit recorded, or None where origin isn't on GitHub)."""
        view = self.view(name)
        head = self.head()
        if self.github.name is None:
            return view, None
        self.github.record_deployment(head, view.component().environment("dev"), "live", self.run_url,
                                      task=DEV_TASK)
        return view, head


def planned(dev, base):
    names, why = dev.plan(base)
    where = "the pull request" if base is not None else "dev"
    title = f"Nothing to build for {where}" if not names else \
        f"Building {', '.join(names)} for {where}" if dev.several() else f"Building for {where}"
    summary = Summary(title)
    summary.add("Asked", f"base={clean(base)}" if base is not None else f"at={dev.repo.short(dev.head())}")
    summary.add("Components", lines=[f"{name}: {why[name]}" if name != "." else why[name] for name in why])
    summary.add("Next", "nothing: no job follows" if not names else
                "the build" if base is not None else "the build, then each one's deploy")
    summary.show(sys.stderr)
    print(f"matrix={json.dumps(dev.matrix(names))}")
    print(f"several={'true' if dev.several() else 'false'}")


def main(argv):
    parser = argparse.ArgumentParser(prog="dev.py", allow_abbrev=False,
                                     description="Which components dev.yml builds, and what dev holds.")
    commands = parser.add_subparsers(dest="command", required=True)
    plan = commands.add_parser("plan", allow_abbrev=False, help="the components to build")
    plan.add_argument("--base", help="name what the commits after this one touch, for a pull request's build")
    for command, words in (("check", "whether to deploy a component"), ("record", "mark dev as holding HEAD")):
        commands.add_parser(command, allow_abbrev=False, help=words).add_argument("--component", required=True)
    args = parser.parse_args(argv)
    if args.command == "plan" and args.base == "":
        parser.error("--base needs a commit")
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(errors="replace")

    asked = args.command
    if getattr(args, "component", None):
        asked += f" component={clean(args.component)}"
    run_id, run_url = os.environ.get("GITHUB_RUN_ID") or None, None
    if run_id:
        run_url = (f"{os.environ.get('GITHUB_SERVER_URL', 'https://github.com')}/"
                   f"{os.environ.get('GITHUB_REPOSITORY')}/actions/runs/{run_id}")
    try:
        repo = Repo.here()
        dev = Dev(repo, connect(repo), run_id, run_url)
        if args.command == "plan":
            planned(dev, args.base)
        elif args.command == "check":
            view, newer = dev.check(args.component)
            if newer:
                summary = Summary(f"Nothing to deploy: {view.component().environment('dev')} holds a newer merge")
                summary.add("Asked", asked)
                summary.add("Did", "nothing")
                summary.add("Now", f"it holds {newer[:7]}, and this run is of {view.short('HEAD')}")
                summary.add("Next", "nothing")
                summary.show(sys.stderr)
            print(f"deploy={'false' if newer else 'true'}")
        else:
            view, commit = dev.record(args.component)
            environment = view.component().environment("dev")
            summary = Summary(f"Recorded {view.name} in {environment}" if commit else f"Not recorded: {view.name}")
            summary.add("Asked", asked)
            summary.add("Did", f"recorded that {environment} holds {commit[:7]}" if commit
                        else "nothing: origin isn't on GitHub")
            summary.add("Next", "nothing")
            summary.show(sys.stderr)
    except Refusal as refusal:
        refused({"plan": "plan the dev build", "check": "deploy to dev",
                 "record": "record the deploy"}[args.command], refusal, asked).show(sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
