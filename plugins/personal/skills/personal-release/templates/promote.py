#!/usr/bin/env python3
"""Moves what a tag's release built to a stage. Copy to scripts/promote.py,
with build_info.py, github.py and deploy.py; promote.yml runs it.

Implements "Promote" of the versioning standard, a component at a time.

    promote.py --stage STAGE [--tag TAG] [--only STAGE] [--forward-only] [--dry-run | --plan]

--tag is "latest" by default: the newest tag the stage allows. In a repo with
several components the tag names the component, api/v0.2.1 or api/latest, and
its stages, deployments and GitHub environments (<component>-<stage>, each "/"
a "-") are that component's. The earlier
stages the repo has are brought along first, and none of them is lowered.
While a release branch is open only the tags cut on it move, or a release goes
back to a stage it has been in. At
each: deploy.py deploys, a deployment records it, the tag's GitHub Release
follows the furthest stage reached (a draft in test, a pre-release in staging
and beta, published at prod), and deploy.py moves the pointers, forward only.
What is done is skipped, so a promotion that stopped is run again.

It never builds, and what a tag built isn't changed on the way. The one
exception is a static site's health.json, and health.html rendered from it
again, where deploy.py writes the stage's build.environment.

Naming a stage that holds a newer tag rolls it back. With --forward-only, as
the promotion release.yml starts, that stage is left as it is instead.

--dry-run shows what would happen. --plan prints the tag, the stages to go
through and, for a component that isn't the root, what goes before a stage in
its GitHub environment, for promote.yml, which runs one job a stage with --only. Neither
changes anything. Exits 0, 1 when it refuses, 2 on a bad command line.

Python 3.9's standard library, git, and gh.
"""

import argparse
import json
import os
import shlex
import sys
import traceback
from collections import namedtuple

sys.dont_write_bytecode = True  # a scripts/__pycache__/ would make the tree dirty

from build_info import STAGES, Refusal, Repo, Tag, clean  # noqa: E402
from github import (MANIFEST, RANK, Summary, artifact_problem, connect, has_manifest, promote_command,  # noqa: E402
                    promoted, refused)

# action: "deploy", "check" (a store had it: ask again), "done" or "leave" (it holds something newer).
# holds: the tag the stage held. newer: the higher tag that keeps the pointers where they are, or None.
Step = namedtuple("Step", "stage action holds newer")
Plan = namedtuple("Plan", "tag release built steps stage only forward asked")

# The furthest a tag's Release goes from each stage; a store still holding a prod build keeps it a pre-release.
STATES = {"test": "draft", "staging": "prerelease", "beta": "prerelease", "prod": "published"}
RESULTS = ("live", "submitted")  # what deploy.py's deploy() returns
WORDS = {"draft": "a draft", "prerelease": "a pre-release", "published": "published"}


class Built:
    """What a tag's release built, as deploy.py sees it."""

    def __init__(self, tag, manifest, release, github):
        self.tag, self.candidate, self.revision = tag.name, tag.candidate, tag.build  # revision: N of +N, or None
        self.component = tag.component  # "." or the component's folder
        self.version, self.commit, self.build_code = manifest["version"], manifest["commit"], manifest["buildCode"]
        self.artifacts = manifest["artifacts"]
        self.repository = github.name
        self._assets = {asset.name: asset.id for asset in release.assets}
        self._github = github

    def files(self):
        """The artifacts that are assets of the tag's Release."""
        return [a for a in self.artifacts if a["kind"] == "file"]

    def bytes(self, name):
        return self._github.asset(self._assets[name])


class Promote:
    def __init__(self, repo, github, hooks, script="scripts/promote.py", run_url=None):
        """`hooks` is deploy.py's Hooks; `script` shapes the command a laptop's summary prints."""
        self.start = self.repo = repo  # plan() sees the repo as the tag's component
        self.github, self.hooks = github, hooks
        self.script, self.run_url = script, run_url
        self.actions = os.environ.get("GITHUB_ACTIONS") == "true"

    def command(self, tag, stage):
        if self.actions:
            return promote_command(tag, stage)
        return f"python3 {shlex.quote(self.script)} --tag {tag} --stage {stage}"

    def environment(self, stage):
        """The GitHub environment of the component's stage: prod, or api-prod."""
        return self.repo.component().environment(stage)

    # plan: reads only

    def resolve(self, name, stage, releases):
        if name != "latest":
            tag = Tag.parse(name)
            if not tag or tag.component != self.repo.name or not self.repo.rev(f"refs/tags/{name}"):
                raise Refusal(f"there is no release or candidate tag {clean(name)}",
                              "a promotion moves what a tag's release built",
                              next="give a tag such as v0.2.1-rc.1, or latest")
            return tag
        allowed = [tag for tag in self.repo.tags()
                   if not (tag.candidate and stage == "prod")
                   and self.repo.release_state(tag, releases) != "withdrawn"]
        if not allowed:
            raise Refusal(f"nothing can go to {stage} yet", "a promotion moves what a tag's release built",
                          next="cut a release" if stage == "prod" else "cut a candidate or a release")
        return max(allowed)

    def manifest(self, tag, release):
        """The tag's manifest, checked against the tag and against the Release's assets."""
        name = tag.name
        asset = next((a for a in release.assets if a.name == MANIFEST), None)
        if not has_manifest(release.assets):
            raise Refusal(f"{name}'s Release has no manifest",
                          "release.yml attaches it last, so the build isn't finished",
                          next=f"wait for release.yml, or re-run its failed jobs for {name}")

        def bad(why):
            return Refusal(f"{name}'s manifest can't be used", why,
                           next="cut the next version; what a tag built is never replaced")

        try:
            found = json.loads(self.github.asset(asset.id).decode("utf-8"))
            listed = found["artifacts"]
            schema, commit, _ = found["manifest"], found["commit"], int(found["buildCode"])
            problems = [p for p in map(artifact_problem, listed) if p]
        except (ValueError, KeyError, TypeError, UnicodeDecodeError):
            raise bad("it isn't the shape design.md gives")
        if schema != "v1":
            raise bad(f"manifest '{clean(schema)}' isn't one this promote.py knows")
        if problems:
            raise bad("; ".join(problems))
        if (found.get("tag"), found.get("version"), found.get("component", ".")) != (name, tag.semver, tag.component):
            raise bad("it is another tag's")
        if commit != self.repo.rev(f"refs/tags/{name}"):
            raise bad("it names another commit than the tag, and a pushed tag is never moved")
        there = {a.name: a.digest for a in release.assets if a.state == "uploaded"}
        for artifact in listed:
            if artifact["kind"] == "file" and (artifact["name"] not in there
                                               or there[artifact["name"]] not in (None, artifact["digest"])):
                raise bad(f"{clean(artifact['name'])} isn't on the Release with that digest")
        return found

    def holding(self, deployments):
        """(tag name, "live" or "submitted") of a stage's newest successful promotion, or (None, None)."""
        for deployment in deployments:
            status = self.github.succeeded(deployment.id)
            if status is not None:
                return deployment.ref, status
        return None, None

    def newer(self, tag, stage, deployments, releases):
        """The higher tag that keeps the stage's pointers where they are, or None:
        a published release, or before prod one that was ever promoted there."""
        published = [t for t in self.repo.tags()
                     if not t.candidate and tag < t and self.repo.release_state(t, releases) == "published"]
        if published:
            return max(published).name  # a hotfix to an older release gets its own Release and nothing else
        if stage == "prod":
            return None
        higher = sorted(((other, d) for other, d in ((Tag.parse(d.ref), d) for d in deployments)
                         if other and tag < other), key=lambda pair: pair[0].key(), reverse=True)
        return next((other.name for other, d in higher if self.github.succeeded(d.id) is not None), None)

    def plan(self, name, stage, only=None, forward_only=False):
        """Refuse by the first precondition that doesn't hold, else return what apply() would do."""
        self.repo, name = self.start.for_tag(name)
        repo = self.repo
        if name == "latest" and repo.name != ".":
            asked_as = f"{repo.name}/latest"
        else:
            asked_as = name
        config = repo.component()
        having = [s for s in config.stages if s != "dev"]
        if stage not in having:
            why = "dev is what main is, and dev.yml deploys it" if stage == "dev" else \
                f".github/release.json gives this repo {', '.join(config.stages)}"
            raise Refusal(f"{stage} isn't a stage to promote to", why,
                          next=f"promote to one of {', '.join(having) or 'none'}")
        if self.github.name is None:
            raise Refusal("origin isn't on GitHub", "a promotion is recorded there, as a deployment",
                          next="run it in a repo whose origin is on GitHub")
        if repo.try_git("remote", "get-url", "origin") is not None:
            fetched = repo.result("fetch", "--tags", "--force", "origin")
            if fetched.returncode != 0:
                error = fetched.stderr.strip().splitlines()
                raise Refusal("origin can't be fetched", clean(" / ".join(error[-3:])),
                              next="fix the access to origin, then run it again")

        releases = self.github.releases()
        tag = self.resolve(name, stage, releases)
        if tag.candidate and stage == "prod":
            raise Refusal(f"{tag.name} is a candidate", "only a release goes to prod, so nothing there reads -rc",
                          next="cut the release, then promote it")
        release = releases.get(tag.name)
        if not release:
            if repo.cut_here(tag.name):
                raise Refusal(f"{tag.name} was withdrawn", "its GitHub Release is gone",
                              next="promote another tag, or cut the next version")
            raise Refusal(f"{tag.name} has no GitHub Release", "what a promotion moves is attached to one",
                          next="promote a tag that release.yml built")
        built = Built(tag, self.manifest(tag, release), release, self.github)

        steps = []
        for each in having[:having.index(stage) + 1]:
            deployments = self.github.deployments(self.environment(each))
            holds, status = self.holding(deployments)
            other = Tag.parse(holds) if holds else None
            if holds == tag.name:
                action = "check" if status == "submitted" else "done"
            elif other and tag < other and (each != stage or forward_only):
                action = "leave"
            else:
                action = "deploy"
            steps.append(Step(each, action, holds, self.newer(tag, each, deployments, releases)))
        self.require_unlocked(tag, steps, asked_as, stage, releases)
        if only and only not in [s.stage for s in steps]:
            raise Refusal(f"{only} isn't on the way to {stage}", "--only picks one stage of the promotion",
                          next="drop --only")
        asked = f"tag={clean(asked_as)}{f' ({tag.name})' if name == 'latest' else ''} stage={stage}"
        if forward_only:
            asked += " forward only"
        return Plan(tag, release, built, steps, stage, only, forward_only, asked)

    def require_unlocked(self, tag, steps, name, stage, releases):
        """While a release branch is open, only a tag cut on it moves, or a release
        goes back to a stage it has been in."""
        repo = self.repo
        branches = repo.release_branches()
        if not branches:
            return
        cut = set()
        for branch, head in branches.items():
            repo.have(head, f"refs/heads/{branch}")
            cut.update(repo.own_commits(head)[0])
        if repo.rev(f"refs/tags/{tag.name}") in cut:
            return
        fresh = [step.stage for step in steps if step.action == "deploy" and (
            tag.candidate or not promoted(self.github, self.environment(step.stage), tag.name))]
        if not fresh:
            return
        branch = next(iter(branches))
        there = [other.name for commit, tags in repo.tags_by_commit().items() if commit in cut for other in tags
                 if repo.release_state(other, releases) != "withdrawn"]
        which = "" if repo.name == "." else f" -f component={repo.name}" if self.actions else \
            f" --component {repo.name}"
        close = (f"gh workflow run branch.yml -f action=close{which} -f dry_run=false" if self.actions else
                 f"python3 {shlex.quote(os.path.join(os.path.dirname(self.script), 'branch.py'))} --action close{which}")
        theirs = f"One cut on it can go now: {', '.join(sorted(there))}. " if there else ""
        raise Refusal(f"{branch} is open, and {tag.name} wasn't cut on it",
                      "while a release branch is open only its tags move, or a release goes back to a stage it has "
                      "been in", prompt=(
                          f"In {self.github.name}, {branch} is open, so {tag.name} can't go to {', '.join(fresh)}. "
                          f"{theirs}Otherwise bring the branch back to main and close it with\n{close}\nthen run\n"
                          f"{self.command(clean(name), stage)}"))

    # the summaries

    @staticmethod
    def line(step, tag, done=False):
        holds = step.holds or "nothing"
        if step.action == "done":
            return f"{step.stage}: already holds {tag}"
        if step.action == "check":
            return f"{step.stage}: {tag} was submitted to a store; {'asked again' if done else 'would ask again'}"
        if step.action == "leave":
            return f"{step.stage}: keeps {holds}, which is newer"
        back = Tag.parse(step.holds or "")
        note = " (a roll back)" if back and Tag.parse(tag) < back else ""
        return f"{step.stage}: {holds} → {tag}{note}"

    def preview(self, plan):
        """The dry run's summary."""
        tag = plan.tag.name
        steps = [s for s in plan.steps if not plan.only or s.stage == plan.only]
        moving = [s for s in steps if s.action != "leave"]
        after = max([plan.release.state, *(STATES[s.stage] for s in moving)], key=RANK.get)
        summary = Summary(f"Would promote {tag} to {plan.stage}")
        summary.add("Asked", plan.asked)
        summary.add("Would", lines=[self.line(s, tag) for s in steps])
        change = f"stays {WORDS[after]}" if after == plan.release.state else \
            f"{plan.release.state} → {after}"
        in_a_store = any(a["kind"] in ("testflight", "play") for a in plan.built.artifacts)
        if after == "published" and plan.release.state != "published" and in_a_store:
            change += " (a pre-release while a store still has it)"
        summary.add("Release", f"{change} {tag}", links={tag: plan.release.url})
        notes = [f"can move at {', '.join(s.stage for s in moving if not s.newer)}"] if any(
            not s.newer for s in moving) else []
        notes += [f"stay at {s.stage}: {s.newer} is newer" for s in moving if s.newer]
        summary.add("Pointers", "; ".join(notes) or "none")
        summary.add("Now", "nothing has changed")
        summary.add("Next", self.command(tag, plan.stage) + (" --forward-only" if plan.forward and
                                                              not self.actions else ""), code=True)
        return summary

    # apply: does it

    def apply(self, plan):
        tag, state = plan.tag.name, plan.release.state
        if plan.only:
            for step in plan.steps:
                if step.stage == plan.only:
                    break
                if step.action not in ("done", "leave", "check"):  # a store still has it
                    raise Refusal(f"{step.stage} doesn't hold {tag} yet",
                                  f"{plan.only} never holds what an earlier stage doesn't",
                                  next=f"promote without --only: {self.command(tag, plan.stage)}")
        did, pointers, submitted, links = [], [], [], {}
        steps = [s for s in plan.steps if not plan.only or s.stage == plan.only]
        try:
            for step in steps:
                if step.action == "leave":
                    did.append(self.line(step, tag, done=True))
                    continue
                environment, result = self.environment(step.stage), "live"
                if step.action != "done":
                    result = self.hooks.deploy(step.stage, plan.built)
                    if result not in RESULTS:
                        raise Refusal("deploy.py's answer can't be used",
                                      f"deploy() returns live or submitted, not '{clean(result)}'",
                                      next="fix scripts/deploy.py")
                    if step.action == "deploy" or result == "live":
                        self.github.record_deployment(tag, environment, result, self.run_url)
                did.append(self.line(step, tag, done=True) + (", submitted" if result == "submitted" else ""))
                links[environment] = (f"https://{getattr(self.github, 'host', 'github.com')}/"
                                      f"{self.github.name}/deployments/{environment}")
                if result == "submitted":
                    submitted.append(step.stage)
                wanted = STATES[step.stage]
                if result == "submitted" and wanted == "published":
                    wanted = "prerelease"  # nobody has received it until the store releases it
                if RANK[wanted] > RANK[state]:
                    self.github.set_release(plan.release, tag, wanted, latest=not step.newer)
                    state = wanted
                if result == "submitted":
                    pointers.append(f"{step.stage}: wait for the store")
                elif step.newer:
                    pointers.append(f"{step.stage}: none moved, {step.newer} is newer")
                else:
                    pointers += [f"{step.stage}: {moved}" for moved in self.hooks.point(step.stage, plan.built)]
        except Exception as error:
            if not isinstance(error, Refusal):
                traceback.print_exc()
                error = Refusal("a step failed", clean(f"{type(error).__name__}: {error}"))
            so_far = "; ".join(did) if did else "nothing was recorded"
            error.did = f"{so_far}. What is done is skipped, so fix the cause and run the same promotion again"
            error.next = error.next or self.command(tag, plan.stage)
            raise error

        summary = Summary(f"Promoted {tag} to {plan.only or plan.stage}")
        summary.add("Asked", plan.asked)
        summary.add("Did", lines=did)
        if links:
            summary.add("Deployments", ", ".join(links), links=links)
        latest = ""
        if state == "published" and plan.release.state != "published":
            newest = not next(s.newer for s in plan.steps if s.stage == "prod")
            latest = ", marked latest" if newest else ", not marked latest"
        change = f"stays {WORDS[state]}" if state == plan.release.state else f"{plan.release.state} → {state}"
        summary.add("Release", f"{change} {tag}{latest}", links={tag: plan.release.url})
        summary.add("Pointers", lines=pointers or ["none to move"])
        summary.add("Build", f"{plan.built.version}+{plan.built.commit[:7]} ({plan.built.build_code})")
        self.whats_next(plan, summary, submitted)
        return summary

    def whats_next(self, plan, summary, submitted):
        tag = plan.tag.name
        if plan.only and plan.only != plan.stage:
            summary.add("Next", f"this run goes on to {plan.stage}")
            return
        target = plan.steps[-1]
        if target.action == "leave":
            summary.add("Now", f"{plan.stage} keeps {target.holds}, which is newer")
            summary.add("Next", f"to roll {plan.stage} back: {self.command(tag, plan.stage)}", code=True)
            return
        if submitted:
            summary.add("Now", f"a store still has it at {', '.join(submitted)}: once it is released there, "
                               "run the same promotion again")
            summary.add("Next", self.command(tag, plan.stage), code=True)
            return
        summary.add("Now", f"{plan.stage} has {tag}")
        following = self.repo.component().after(plan.stage, plan.tag.candidate)
        if following == "release":
            cut = os.path.join(os.path.dirname(self.script), "cut.py")
            branch = self.repo.branch_of(tag)
            name = self.repo.name
            which = "" if name == "." else f" -f component={name}" if self.actions else f" --component {name}"
            summary.add("Next", f"gh workflow run cut.yml -f type=release -f level=patch{which}"
                        f"{f' -f at={branch}' if branch else ''} -f dry_run=false" if self.actions else
                        f"python3 {shlex.quote(cut)} --type release --level patch{which}"
                        f"{f' --at {branch}' if branch else ''}", code=True)
        elif following:
            summary.add("Next", self.command(tag, following), code=True)
        else:
            summary.add("Next", "nothing")


def main(argv):
    parser = argparse.ArgumentParser(prog="promote.py", allow_abbrev=False,
                                     description="Move what a tag's release built to a stage.")
    parser.add_argument("--tag", default="latest", help="a candidate or release tag, or latest (the default); "
                        "with several components, api/v0.2.1 or api/latest")
    parser.add_argument("--stage", required=True, choices=STAGES, help="the stage to reach")
    parser.add_argument("--only", choices=STAGES, help="do just this stage of the way there")
    parser.add_argument("--forward-only", action="store_true", help="never roll the stage asked for back")
    show = parser.add_mutually_exclusive_group()
    show.add_argument("--dry-run", action="store_true", help="show what would happen, and change nothing")
    show.add_argument("--plan", action="store_true", help="print tag= and stages=, and change nothing")
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(errors="replace")

    name = args.tag or "latest"
    asked = f"tag={clean(name)} stage={args.stage}"
    run_url = None
    if os.environ.get("GITHUB_RUN_ID"):
        run_url = (f"{os.environ.get('GITHUB_SERVER_URL', 'https://github.com')}/"
                   f"{os.environ.get('GITHUB_REPOSITORY')}/actions/runs/{os.environ['GITHUB_RUN_ID']}")
    try:
        repo = Repo.here()
        hooks = None
        if not (args.dry_run or args.plan):
            try:
                import deploy
            except ImportError as error:
                raise Refusal("deploy.py can't be loaded", clean(error),
                              next="copy deploy.py to scripts/ and fill it in")
            hooks = deploy.Hooks(repo)
        promote = Promote(repo, connect(repo), hooks, script=sys.argv[0], run_url=run_url)
        plan = promote.plan(name, args.stage, args.only, args.forward_only)
        if args.plan:
            stages = [s.stage for s in plan.steps if s.action != "leave"]
            print(f"tag={plan.tag.name}")
            print(f"stages={json.dumps(stages)}")
            prefix = promote.repo.component().environment_prefix
            if prefix:  # nothing for the root, whose GitHub environments are the stages' names
                print(f"prefix={prefix}")
            if not stages:  # no job follows to say so, and stdout is the workflow's output
                summary = Summary(f"Nothing to promote: {plan.tag.name} is behind")
                summary.add("Asked", plan.asked)
                summary.add("Did", "nothing")
                summary.add("Now", lines=[promote.line(s, plan.tag.name) for s in plan.steps])
                summary.add("Next", "nothing")
                summary.show(sys.stderr)
            return 0
        asked = plan.asked
        summary = promote.preview(plan) if args.dry_run else promote.apply(plan)
    except Refusal as refusal:
        refused("promote", refusal, asked).show(sys.stderr)
        return 1
    summary.show()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
