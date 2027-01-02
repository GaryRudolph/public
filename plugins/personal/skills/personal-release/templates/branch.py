#!/usr/bin/env python3
"""Opens and closes a release branch. Copy to scripts/branch.py, with
build_info.py and github.py; branch.yml runs it.

Implements "Release branches" of the versioning standard, a component at a time.

    branch.py --action open|close [--component NAME] [--tag TAG] [--dry-run]

A repo with several components has a branch apiece, release/api/vX.Y:
--component names it, and open can take it from --tag instead (api/v0.2.1,
api/latest). What is open or in flight in one component holds nothing back in
another.

open makes release/vX.Y on origin at a tag, latest by default: the newest
published release. A second one is refused, and so is one that couldn't cut
because another release is cut and not yet in prod. Like close, it refuses a
token that may not see draft Releases: a release in flight would read as
withdrawn.

close deletes the branch once it is done with: its newest release is in prod
and the branch is back in main, or nothing was cut on it, or everything cut on
it was withdrawn. It merges the branch's pull request itself only when that is
open, up to date and green, and it resolves nothing. It deletes the head it
checked and no other, and prints that commit so the branch can be restored. It
refuses a token that may not see draft Releases: one reads as withdrawn.

--dry-run shows what would happen and changes nothing. Exits 0, 1 when it
refuses, 2 on a bad command line.

Python 3.9's standard library, git, and gh for a repo on GitHub.
"""

import argparse
import os
import shlex
import sys

sys.dont_write_bytecode = True  # a scripts/__pycache__/ would make the tree dirty

from build_info import Refusal, Repo, Tag, clean, release_branch_name  # noqa: E402
from github import Summary, connect, in_flight, promoted, refused  # noqa: E402

SHOWN_COMMITS = 20
VERBS = {"open": "open a release branch", "close": "close the release branch"}
CI_SAYS = {"failed": "ci.yml failed on it", "running": "ci.yml is still running on it",
           "missing": "ci.yml hasn't run on it"}
WORKING_OUT = "GitHub is still working out whether it can merge"


class Plan:
    """Everything an open or a close would do, worked out before it does any of it."""

    def __init__(self, **values):
        self.__dict__.update(values)


class Branch:
    def __init__(self, repo, github, script="scripts/branch.py"):
        """`script` shapes the commands a laptop's summary prints."""
        self.start = self.repo = repo  # an open may take the component from its tag
        self.github, self.script = github, script
        self.actions = os.environ.get("GITHUB_ACTIONS") == "true"

    # the commands a summary hands back

    def sibling(self, name):
        return shlex.quote(os.path.join(os.path.dirname(self.script), name))

    def which(self):
        """How a command names the component: not at all for the root."""
        if self.repo.name == ".":
            return ""
        return f" -f component={self.repo.name}" if self.actions else f" --component {self.repo.name}"

    def command(self, action, tag=None):
        if self.actions:
            at = f" -f tag={tag}" if tag else ""
            return f"gh workflow run branch.yml -f action={action}{self.which()}{at} -f dry_run=false"
        at = f" --tag {tag}" if tag else ""
        return f"python3 {shlex.quote(self.script)} --action {action}{self.which()}{at}"

    def cut_command(self, kind, level, at=None):
        if self.actions:
            ref = f" -f at={at}" if at else ""
            return f"gh workflow run cut.yml -f type={kind} -f level={level}{self.which()}{ref} -f dry_run=false"
        ref = f" --at {at}" if at else ""
        return f"python3 {self.sibling('cut.py')} --type {kind} --level {level}{self.which()}{ref}"

    def promote_command(self, tag, stage):
        if self.actions:
            return f"gh workflow run promote.yml -f tag={tag} -f stage={stage} -f dry_run=false"
        return f"python3 {self.sibling('promote.py')} --tag {tag} --stage {stage}"

    def restore_command(self, branch, commit):
        if self.github.name is None:
            return f"git push origin {commit}:refs/heads/{branch}"
        host = getattr(self.github, "host", "github.com")
        at = "" if host == "github.com" else f" --hostname {shlex.quote(host)}"
        return f"gh api{at} repos/{self.github.name}/git/refs -f ref=refs/heads/{branch} -f sha={commit}"

    def where(self):
        return self.github.name or self.repo.root.name

    # plan: reads only

    def plan(self, action, tag="latest"):
        """Refuse by the first precondition that doesn't hold, else return what apply() would do."""
        if action == "open":
            self.repo, tag = self.start.for_tag(tag)
        else:
            self.repo = self.start.pick(None if self.start.name == "." else self.start.name)
        repo = self.repo
        # a dispatch input, printed on a line of its own
        again = self.command(action, None if action == "close" or tag == "latest" else shlex.quote(clean(tag)))
        if not repo.has_origin():
            raise Refusal("there is no origin", "a release branch lives there", next="add the origin")
        fetched = repo.result("fetch", "--tags", "--force", "origin")
        if fetched.returncode != 0:
            error = fetched.stderr.strip().splitlines()
            raise Refusal("origin can't be fetched", clean(" / ".join(error[-3:])),
                          next=f"fix the access to origin, then {again}")
        repo.require_full_history("what was cut on a branch is read from its whole history")
        releases = self.github.releases()
        open_branches = repo.release_branches()
        if action == "open":
            return self.plan_open(tag, releases, open_branches, again)
        return self.plan_close(releases, open_branches, again)

    def plan_open(self, name, releases, open_branches, again):
        repo, where = self.repo, self.where()
        if open_branches:
            first = next(iter(open_branches))
            raise Refusal(f"{first} is already open", "one release branch is open at a time", prompt=(
                f"In {where}, {first} is open. Cut the fix on it with\n"
                f"{self.cut_command('release', 'patch', first)}\n"
                f"or bring it back to main and close it with\n{self.command('close')}\nthen run\n{again}"))
        # before anything reads a missing Release as a withdrawal: a release in flight would go unseen
        self.github.require_drafts(f"{repo.prefix}v0.0.0")
        config = repo.component()
        release_tags = [tag for tag in repo.tags() if not tag.candidate]
        states = {tag.name: repo.release_state(tag, releases) for tag in release_tags}
        if name == "latest":
            published = [tag for tag in release_tags if states[tag.name] == "published"]
            if not published:
                raise Refusal("there is no published release to open at",
                              "tag=latest is the newest release people can download", prompt=(
                                  f"In {where}, no release is published yet. Open the branch at the tag to fix "
                                  f"with\n{self.command('open', repo.prefix + 'vX.Y.Z')}"))
            tag = max(published)
        else:
            tag = Tag.parse(name)
            if not tag or tag.component != repo.name or not repo.rev(f"refs/tags/{name}"):
                raise Refusal(f"there is no release or candidate tag {clean(name)}",
                              "a release branch is opened at a tag", prompt=(
                                  f"In {where}, find the tag to fix with git tag --list '{repo.prefix}v*', then run\n"
                                  f"{self.command('open', repo.prefix + 'vX.Y.Z')}"))
        commit = repo.rev(f"refs/tags/{tag.name}")
        history = set(repo.first_parents(commit))
        waiting = [other for other in in_flight(repo, self.github, releases)
                   if repo.rev(f"refs/tags/{other.name}") not in history]
        if waiting:
            other = waiting[0].name
            raise Refusal(f"{other} isn't in prod yet",
                          "a branch without it couldn't cut, and while one is open it couldn't be promoted", prompt=(
                              f"In {where}, {other} is cut and not in prod. With the Owner's word, promote it with\n"
                              f"{self.promote_command(other, 'prod')}\nor the Owner withdraws it, by deleting its "
                              f"GitHub Release. Then run\n{again}\nOr, to fix {other} itself, open the branch at "
                              f"it:\n{self.command('open', other)}"))
        used = config.tag_publishes or any(
            states[other.name] == "published" for other in release_tags if other.version == tag.version)
        level = "patch" if tag.candidate or used else "build"
        shown = f"{repo.prefix}latest" if name == "latest" else name
        asked = f"action=open tag={clean(shown)}{f' ({tag.name})' if name == 'latest' else ''}"
        return Plan(action="open", tag=tag, commit=commit, branch=release_branch_name(tag.version, repo.prefix),
                    level=level, asked=asked, checked=releases is not None)

    def plan_close(self, releases, open_branches, again):
        repo, where = self.repo, self.where()
        if not open_branches:
            raise Refusal("no release branch is open", "there is nothing to close",
                          next="nothing; main can cut")
        if len(open_branches) > 1:
            names = ", ".join(open_branches)
            raise Refusal("more than one release branch is open", f"close takes the one there is, and there are {names}",
                          prompt=f"In {where}, {names} are all open, and only one may be. For each but one: bring "
                                 "what it holds back to main through a pull request, then ask the Owner to delete "
                                 f"it. Then run\n{again}")
        (branch, tip), = open_branches.items()
        repo.have(tip, f"refs/heads/{branch}")
        main = repo.rev("refs/remotes/origin/main")
        if not main:
            raise Refusal("origin has no main", "a release branch is brought back there", next="push main")
        # before anything reads a missing Release as a withdrawal
        self.github.require_drafts(f"{repo.prefix}v0.0.0")
        pulls = self.github.pulls(base="main", head=branch)
        merged = [pull for pull in pulls or () if pull.merged]
        for pull in merged:  # a squash merge leaves its commits in no branch: GitHub keeps them under the PR
            repo.have(pull.head, f"refs/pull/{pull.number}/head")

        def back(commit):
            return repo.is_ancestor(commit, main) or any(repo.is_ancestor(commit, pull.head) for pull in merged)

        tip_is_back = back(tip)
        open_pull = next((pull for pull in pulls or () if pull.state == "open"), None)
        if not tip_is_back and not open_pull:  # an open one would bring them back
            past = next((pull for pull in merged if pull.head != tip and repo.is_ancestor(pull.head, tip)), None)
            if past:
                count = repo.count(f"{past.head}..{tip}")
                raise Refusal(f"{branch} has commits past what #{past.number} merged",
                              f"{count} of them would be deleted, and main has none of them", prompt=(
                                  f"In {where}, {branch} has {count} commits after the head that pull request "
                                  f"#{past.number} merged. Open another pull request from {branch} to main for them "
                                  f"and merge it once green. Then run\n{again}\n"
                                  "If they aren't wanted, deleting the branch is the Owner's call:\n"
                                  f"git push --force-with-lease=refs/heads/{branch}:{tip} origin :refs/heads/{branch}"))

        own, _ = repo.own_commits(tip, set(repo.first_parents(main)))  # origin's main, never a local one
        tagged = repo.tags_by_commit()
        commits = {tag.name: commit for commit in own for tag in tagged.get(commit, ())}
        found = [tag for commit in own for tag in tagged.get(commit, ())]
        cut = [tag for tag in found if repo.release_state(tag, releases) != "withdrawn"]
        released = [tag for tag in cut if not tag.candidate]
        prod = repo.component().environment("prod")
        in_prod = {tag.name for tag in released if repo.release_state(tag, releases) == "published"
                   or promoted(self.github, prod, tag.name)}

        def shipped(tag):  # it, or a higher release on the branch
            return any(other.name in in_prod and not other < tag for other in released)

        # Cut on an earlier branch, shipped and brought back before this one was opened at its tag. A merged
        # head that this branch's tip doesn't hold was never this branch's own.
        inherited = [tag for tag in cut if shipped(tag) and any(
            repo.is_ancestor(commits[tag.name], pull.head) and not repo.is_ancestor(pull.head, tip) for pull in merged)]
        cut = [tag for tag in cut if tag not in inherited]
        # the newest by commit, not by number: a +N cut after a trial candidate ends it
        merge, top = None, cut[0] if cut else None
        if not top:
            if open_pull and not tip_is_back:
                raise Refusal(f"pull request #{open_pull.number} is still open",
                              f"deleting {branch} would close it with its commits on no branch", prompt=(
                                  f"In {where}, pull request #{open_pull.number} from {branch} is open. Merge it if "
                                  f"its commits are wanted, or close it if not. Then run\n{again}"))
            if inherited:
                why = "nothing was cut on it since the tag it was opened at, which is already back in main"
            else:
                why = "everything cut on it was withdrawn" if found else "nothing was cut on it"
        else:
            if top.candidate:
                raise Refusal(f"{top.name} was cut and never released",
                              "a branch with a candidate out closes once its release is in prod, or it is withdrawn",
                              prompt=(
                                  f"In {where}, {top.name} was cut on {branch}. With the Owner's word, release it "
                                  f"with\n{self.cut_command('release', 'patch', branch)}\npromote that to prod, bring "
                                  f"the branch back to main and run\n{again}\nOr the Owner withdraws it, by deleting "
                                  f"{top.name}'s GitHub Release, and then the same command closes the branch."))
            if top.name not in in_prod:
                raise Refusal(f"{top.name} isn't in prod", "a branch closes once its release is there", prompt=(
                    f"In {where}, {top.name} was cut on {branch} and isn't in prod. With the Owner's word, promote "
                    f"it with\n{self.promote_command(top.name, 'prod')}\nor the Owner withdraws it, by deleting its "
                    f"GitHub Release. Then run\n{again}"))
            why = f"{top.name} is in prod, and the branch is back in main"
            if not tip_is_back:
                if not open_pull:
                    raise self.not_back(branch, again)
                merge = self.ready(open_pull, branch, tip, main, again)
                why = f"{top.name} is in prod, and #{merge.number} brings the branch back to main"

        log = repo.git("log", "--first-parent", f"-n{SHOWN_COMMITS}", "--abbrev=7", "--format=%h %s", f"{main}..{tip}")
        missing = [clean(line) for line in log.split("\n") if line]
        total = repo.count(f"{main}..{tip}") if len(missing) == SHOWN_COMMITS else len(missing)
        if total > len(missing):
            missing.append("and more")
        # a submitted store release: a rejection opens the next branch at it
        waiting = top.name if top and repo.release_state(top, releases) != "published" else None
        which = "" if repo.name == "." else f" component={repo.name}"
        return Plan(action="close", branch=branch, tip=tip, merge=merge, why=why, missing=missing, waiting=waiting,
                    back=tip_is_back or merge is not None,
                    asked=f"action=close{which}", checked=releases is not None)

    def not_back(self, branch, again):
        where = self.where()
        next_step = None if self.github.name else f"merge {branch} into main, push it, then {again}"
        prefix = self.repo.prefix
        prompt = (f"In {where}, bring {branch} back to main: merge main into it, resolve the conflicts, keep main's "
                  f"{prefix}version.txt above the release and an undated section at the top of {prefix}CHANGELOG.md, "
                  f"open its pull request into main labelled no-changelog and merge it once green. Then run\n{again}")
        return Refusal(f"{branch} isn't back in main", "its release's fix and changelog would be lost with the branch",
                       prompt=prompt, next=next_step)

    def ready(self, found, branch, tip, main, again):
        """The open pull request, refused unless it can be merged as it stands."""
        pull = self.github.pull(found.number)
        wrong = []
        if pull.head != tip:
            wrong.append("GitHub hasn't caught up with the branch's head")
        if pull.draft:
            wrong.append("it is a draft")
        if not self.repo.is_ancestor(main, tip):
            wrong.append("it is behind main")
        state = self.github.ci(tip)[0]
        if state != "passed":
            wrong.append(CI_SAYS[state])
        if pull.mergeable is False or pull.merge_state == "dirty":
            wrong.append("it conflicts with main")
        elif pull.merge_state == "blocked":
            wrong.append("a required check or review hasn't passed")
        elif pull.mergeable is None:
            wrong.append(WORKING_OUT)
        if wrong == [WORKING_OUT]:
            raise Refusal(f"pull request #{pull.number} isn't ready to merge", WORKING_OUT,
                          next=f"wait a minute, then {again}")
        if wrong:
            listed = ", ".join(wrong)
            raise Refusal(f"pull request #{pull.number} isn't ready to merge",
                          f"close merges it only when it is up to date and green, and {listed}", prompt=(
                              f"In {self.where()}, pull request #{pull.number} from {branch} to main isn't ready: "
                              f"{listed}. Merge main into {branch}, resolve any conflicts, and get the pull request "
                              f"green, or merged. Then run\n{again}"))
        return pull

    # the summaries

    def not_checked(self, plan, summary):
        if not plan.checked:
            summary.add("Not checked", "releases, deployments and pull requests. origin isn't on GitHub")

    def preview(self, plan):
        """The dry run's summary."""
        if plan.action == "open":
            summary = Summary(f"Would open {plan.branch} at {plan.tag.name}")
            summary.add("Asked", plan.asked)
            summary.add("Would", f"make {plan.branch} on origin at {plan.tag.name} ({self.repo.short(plan.commit)})")
        else:
            steps = [f"squash-merge #{plan.merge.number} into main"] if plan.merge else []
            summary = Summary(f"Would close {plan.branch}")
            summary.add("Asked", plan.asked)
            summary.add("Would", ", ".join([*steps, f"delete {plan.branch} at {self.repo.short(plan.tip)}"]))
            summary.add("Why", plan.why)
            summary.add("Not on main", "" if plan.missing else "no commit", plan.missing)
        self.not_checked(plan, summary)
        summary.add("Now", "nothing has changed")
        tag = plan.tag.name if plan.action == "open" else None
        summary.add("Next", self.command(plan.action, tag), code=True)
        return summary

    # apply: does it

    def apply(self, plan):
        return self.open(plan) if plan.action == "open" else self.close(plan)

    def push(self, what, lease, refspec):
        result = self.repo.result("push", "--no-follow-tags", lease, "origin", refspec)
        if result.returncode != 0:
            lines = [line.strip() for line in result.stderr.splitlines()]
            told = [line for line in lines if line.startswith(("remote:", "!", "error:", "fatal:"))]
            raise Refusal(what, clean(" / ".join((told or lines)[-4:])), next="fix that, then run it again")

    def open(self, plan):
        taken = next(iter(self.repo.release_branches()), None)  # opened since the plan, by a cut or by hand
        if taken:
            raise Refusal(f"{taken} is already open", "one release branch is open at a time", prompt=(
                f"In {self.where()}, {taken} was opened while this run was looking. Find out who opened it and "
                f"why. Once it is brought back to main, close it with\n{self.command('close')}"))
        ref = f"refs/heads/{plan.branch}"
        # the empty lease: only where there is no such branch yet
        self.push(f"{plan.branch} couldn't be made", f"--force-with-lease={ref}:", f"{plan.commit}:{ref}")
        short = self.repo.short(plan.commit)
        summary = Summary(f"Opened {plan.branch} at {plan.tag.name}")
        summary.add("Asked", plan.asked)
        summary.add("Did", f"made {plan.branch} on origin at {short}")
        self.not_checked(plan, summary)
        summary.add("Now", f"PR the fix into {plan.branch}; once it has merged and ci.yml has passed, cut it")
        summary.add("Next", self.cut_command("release", plan.level, plan.branch), code=True)
        return summary

    def close(self, plan):
        branch, tip, did = plan.branch, plan.tip, []
        if plan.merge:
            self.github.merge_pull(plan.merge.number, tip)  # refused by GitHub if the head has moved
            did.append(f"squash-merged #{plan.merge.number} into main")
        so_far = ", ".join(did) or "nothing"
        try:
            now = self.repo.release_branches().get(branch)
            if now is None:
                did.append(f"found {branch} already deleted")
            elif now != tip:
                raise Refusal(f"{branch} moved while closing", "only the head that was checked is deleted", prompt=(
                    f"In {self.where()}, something was pushed to {branch} while it was being closed. See what, bring "
                    f"it to main through a pull request if it is wanted, then run\n{self.command('close')}"))
            else:
                ref = f"refs/heads/{branch}"
                self.push(f"{branch} couldn't be deleted", f"--force-with-lease={ref}:{tip}", f":{ref}")
                did.append(f"deleted {branch}")
        except Refusal as refusal:
            refusal.did = so_far  # a merge made above stands
            raise
        summary = Summary(f"Closed {branch}")
        summary.add("Asked", plan.asked)
        summary.add("Did", ", ".join(did))
        summary.add("Why", plan.why)
        summary.add("Deleted", f"{branch} at {tip}")
        summary.add("Restore", self.restore_command(branch, tip), code=True)
        if plan.missing and not plan.back:  # a squash-merged commit is on main in all but hash
            summary.add("Not on main", lines=plan.missing)
        self.not_checked(plan, summary)
        again = f"; if the store rejects {plan.waiting}, open a branch at it" if plan.waiting else ""
        summary.add("Now", f"main can cut again{again}")
        summary.add("Next", self.cut_command("rc", "patch"), code=True)
        return summary


def main(argv):
    parser = argparse.ArgumentParser(prog="branch.py", allow_abbrev=False,
                                     description="Open or close a release branch.")
    parser.add_argument("--action", required=True, choices=tuple(VERBS))
    parser.add_argument("--component", help="the component whose branch it is, in a repo with several")
    parser.add_argument("--tag", help="open: the tag to open at, or latest (the default); api/latest names api")
    parser.add_argument("--dry-run", action="store_true", help="show what would happen, and change nothing")
    args = parser.parse_args(argv)
    if args.action == "close" and args.tag:
        parser.error("--tag is for --action open")
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(errors="replace")

    tag = args.tag or "latest"
    component = args.component or None
    asked = f"action={args.action}" + (f" component={clean(component)}" if component else "") \
        + (f" tag={clean(tag)}" if args.action == "open" else "")
    try:
        repo = Repo.here()
        if component:
            repo = repo.pick(component)
        branch = Branch(repo, connect(repo), script=sys.argv[0])
        plan = branch.plan(args.action, tag)
        asked = plan.asked
        summary = branch.preview(plan) if args.dry_run else branch.apply(plan)
    except Refusal as refusal:
        refused(VERBS[args.action], refusal, asked).show(sys.stderr)
        return 1
    summary.show()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
