"""What the release tests share: checks, a fake GitHub and a scratch repo.

Imported by test_flows.py and test_pipeline.py, never run.
"""

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True

HERE = Path(__file__).resolve().parent
TEMPLATES = HERE.parent / "templates"
sys.path.insert(0, str(TEMPLATES))

import build_info  # noqa: E402
import cut  # noqa: E402
import github  # noqa: E402

START = 1767225600  # 2026-01-01

failures = 0


def check(what, got, want=True):
    global failures
    if got == want:
        print(f"  ok    {what}")
    else:
        failures += 1
        print(f"  FAIL  {what}: expected {want!r}, got {got!r}", file=sys.stderr)


def refusal(what, call):
    """The Refusal `call` raises, checked to be titled with `what`."""
    try:
        call()
    except build_info.Refusal as raised:
        check(f"refuses: {what}", what in raised.what or raised.what)
        return raised
    check(f"refuses: {what}", "nothing was refused")
    return build_info.Refusal("", "")


def isolate():
    """The host's label, summary, gh settings and git config are not the tests'."""
    for name in ("GITHUB_ACTIONS", "GITHUB_STEP_SUMMARY", "GITHUB_OUTPUT", "GH_HOST", "BUILD_LABEL", "BUILD_TAG",
                 "BUILD_COMPONENT"):
        os.environ.pop(name, None)
    for name in ("GIT_CONFIG_COUNT", "GIT_CONFIG_PARAMETERS"):  # a runner's URL rewrites
        os.environ.pop(name, None)
    os.environ.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1", GIT_ALLOW_PROTOCOL="file")


class FakeGitHub:
    """GitHub's public methods, over dicts."""

    name = "example/flows"

    def __init__(self):
        self.states, self.notes, self.checks, self.deleted = {}, {}, {}, []
        self.drafted = set()
        self.files, self.uploads, self.dispatched = {}, [], []  # files: {tag: {name: (id, bytes)}}
        self.deployed, self.latest = [], None  # deployed: every deployment recorded, oldest first
        self.tasks, self.run_jobs = {}, {}  # {deployment id: task, if not a promotion's}, {run id: jobs}
        self.starters = set()  # ids of assets a failed upload left half-made
        self.prs = {}  # {number: dict}, made by open_pull(); a merge writes to its bare origin
        self.reads_only = False  # a token that can't write isn't listed drafts
        self._ids = 0

    def _id(self):
        self._ids += 1
        return self._ids

    def releases(self):
        found = {}
        for tag, state in self.states.items():
            if self.reads_only and state == "draft":
                continue
            assets = tuple(github.Asset(number, name, None, "starter") if number in self.starters else
                           github.Asset(number, name, f"sha256:{hashlib.sha256(data).hexdigest()}")
                           for name, (number, data) in self.files.get(tag, {}).items())
            found[tag] = github.Release(state, f"https://github.com/{self.name}/releases/tag/{tag}", tag, assets,
                                        f"upload:{tag}")
        return found

    def require_drafts(self, tag):
        if self.reads_only:
            raise build_info.Refusal("this token may not see draft Releases", "gh said 'HTTP 403'")

    def ci(self, sha):
        return self.checks.get(sha, "passed"), None

    def create_draft(self, tag, notes):
        self.states[tag], self.notes[tag] = "draft", notes
        self.drafted.add(tag)
        return self.releases()[tag].url

    def delete_draft(self, tag):
        if tag in self.drafted and self.states.get(tag) == "draft":
            self.drafted.discard(tag)
            del self.states[tag]
            self.deleted.append(tag)

    def upload_asset(self, release, path, name):
        there = self.files.setdefault(release.upload.split(":", 1)[1], {})
        if name in there:
            raise build_info.Refusal(f"{name} couldn't be uploaded", "already_exists")
        number = self._id()
        there[name] = (number, Path(path).read_bytes())
        self.uploads.append(name)
        return github.Asset(number, name)

    def delete_asset(self, asset_id):
        for there in self.files.values():
            for name, (number, _) in list(there.items()):
                if number == asset_id:
                    del there[name]

    def asset(self, asset_id):
        return next(data for there in self.files.values() for number, data in there.values() if number == asset_id)

    def dispatch(self, workflow, ref, inputs):
        self.dispatched.append((workflow, ref, inputs))

    def set_release(self, release, tag, state, latest):
        self.states[tag] = state
        if latest and state == "published":
            self.latest = tag

    def jobs(self, run_id):
        return self.run_jobs.get(str(run_id), [])

    def deployments(self, environment, task=github.TASK):
        return [github.Deployment(number, ref) for number, ref, where, _ in reversed(self.deployed)
                if where == environment and self.tasks.get(number, github.TASK) == task]

    def succeeded(self, deployment_id):
        return next(description for number, _, _, description in self.deployed if number == deployment_id)

    def record_deployment(self, ref, environment, description, url=None, task=github.TASK):
        number = self._id()
        self.deployed.append((number, ref, environment, description))
        self.tasks[number] = task

    def pulls(self, base, head=None):
        return [self.pull(number) for number, found in self.prs.items()
                if found["base"] == base and head in (None, found["head_ref"])]

    def pull(self, number):
        found = self.prs[number]
        head = found["head"]
        if found["state"] == "open":  # a push to the branch moves the pull request's head
            head = World.git_in(found["origin"], "rev-parse", f"refs/heads/{found['head_ref']}").strip()
        return github.Pull(number, f"https://github.com/{self.name}/pull/{number}", found["state"], found["merged"],
                           head, found["merge_sha"], found["draft"], found["mergeable"], found["merge_state"])

    def merge_pull(self, number, sha):
        """A squash merge in the bare origin, refused as GitHub refuses a moved head."""
        found, head = self.prs[number], self.pull(number).head
        if head != sha or found["state"] != "open":
            raise build_info.Refusal(f"pull request #{number} couldn't be merged", "Head branch was modified")
        origin, base = found["origin"], f"refs/heads/{found['base']}"
        World.git_in(origin, "merge-base", "--is-ancestor", base, head)  # the tests merge only what is up to date
        commit = World.git_in(origin, "-c", "user.name=GitHub", "-c", "user.email=noreply@example.com",
                              "commit-tree", f"{head}^{{tree}}", "-p", base, "-m",
                              f"{found['head_ref']} (#{number})").strip()
        World.git_in(origin, "update-ref", base, commit)
        World.git_in(origin, "update-ref", f"refs/pull/{number}/head", head)
        found.update(state="closed", merged=True, head=head, merge_sha=commit)

    @property
    def recorded(self):
        """(environment, ref) of every deployment, in the order made."""
        return [(where, ref) for _, ref, where, _ in self.deployed]


def open_pull(fake, world, branch, base="main", **fields):
    """A pull request from a branch on the world's origin. Returns its number."""
    number = len(fake.prs) + 1
    head = world.git_in(world.origin, "rev-parse", f"refs/heads/{branch}").strip()
    world.git_in(world.origin, "update-ref", f"refs/pull/{number}/head", head)
    fake.prs[number] = dict(head_ref=branch, base=base, head=head, origin=world.origin, state="open", merged=False,
                            merge_sha=None, draft=False, mergeable=True, merge_state="clean")
    fake.prs[number].update(fields)
    return number


class FakeHooks:
    """deploy.py's Hooks: says what it was asked, and the Release's state when it was."""

    def __init__(self, github):
        self.github, self.calls, self.answers, self.fails = github, [], {}, set()

    def deploy(self, stage, built):
        if stage in self.fails:
            raise build_info.Refusal(f"{stage} couldn't be deployed", "the verify failed")
        self.calls.append(("deploy", stage, built.tag))
        return self.answers.get(stage, "live")

    def point(self, stage, built):
        self.calls.append(("point", stage, built.tag, self.github.states[built.tag]))
        return [f"foo-{stage} moved"]


class World:
    """A scratch repo on main, its bare origin, and the commits made in it."""

    def __init__(self, base, name):
        self.root, self.origin = base / name, base / f"{name}.git"
        self.clock = START
        self.git_in(base, "init", "-q", "--bare", str(self.origin))
        self.git_in(base, "init", "-q", str(self.root))
        self.git("symbolic-ref", "HEAD", "refs/heads/main")
        self.git("config", "user.name", "Flow")
        self.git("config", "user.email", "flow@example.com")
        self.git("remote", "add", "origin", str(self.origin))
        self.repo = build_info.Repo(self.root)

    @staticmethod
    def git_in(where, *args, data=None):
        return subprocess.run(["git", *args], cwd=str(where), check=True, capture_output=True,
                              encoding="utf-8", input=data).stdout

    def git(self, *args, data=None):
        return self.git_in(self.root, *args, data=data).strip()

    def tick(self):
        """Later than every commit before it, so fragments keep their merge order."""
        self.clock += 100
        os.environ["GIT_AUTHOR_DATE"] = os.environ["GIT_COMMITTER_DATE"] = f"@{self.clock} +0000"

    def fill(self, count):
        """`count` empty commits on main, in one fast-import."""
        commit = ("commit refs/heads/main\n"
                  f"committer Flow <flow@example.com> {START} +0000\n"
                  "data 4\nfill\n")
        self.git("fast-import", "--quiet", data=commit * count)
        self.git("reset", "-q", "--hard")

    def write(self, path, text):
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")

    def commit(self, message, push=True):
        self.tick()
        self.git("add", "-A")
        self.git("commit", "-q", "--allow-empty", "-m", message)
        if push:
            self.git("push", "-q", "origin", "main")

    def start_empty(self):
        """A first commit, for a repo whose components bring their own files."""
        self.write("README.md", "scratch\n")
        self.commit("start")

    def start(self, version, count=1):
        self.fill(count - 1) if count > 1 else None
        self.write(".gitignore", "dist/\nrelease-records.json\n")
        self.write("version.txt", version + "\n")
        self.write("CHANGELOG.md", "# Changelog\n")
        self.write(".changelog/README.md", "fragments\n")

    def fragment(self, name, kind="added", folder="."):
        self.write(f"{folder}/.changelog/{name}.txt", f"```release-note:{kind}\nChange {name}\n```\n")

    def several(self, fake, components, stages=("dev", "test", "beta", "prod"), auto="test", shared=None):
        """A repo with several components, {folder: the version it last published},
        each working toward the next patch with one fragment waiting."""
        entries = {name: {"stages": list(stages), "auto": auto} for name in components}
        config = {"components": entries, **({"shared": shared} if shared else {})}
        self.write(".github/release.json", json.dumps(config))
        self.write(".github/workflows/promote.yml", "name: Promote\n")
        self.write(".gitignore", "dist/\nrelease-records.json\n")
        self.write("CHANGELOG.md", "# Changelog\n")
        for name, version in components.items():
            self.write(f"{name}/version.txt", version + "\n")
            self.write(f"{name}/package.json", f'{{ "name": "x", "version": "{version}" }}\n')
            self.write(f"{name}/CHANGELOG.md", "# Changelog\n")
            self.write(f"{name}/.changelog/README.md", "fragments\n")
        self.commit("the releases")
        for name, version in components.items():
            self.tag(f"{name}/v{version}", built=False)
            fake.states[f"{name}/v{version}"] = "published"
        for name, version in components.items():
            major, minor, patch = version.split(".")
            following = f"{major}.{minor}.{int(patch) + 1}"
            self.write(f"{name}/version.txt", following + "\n")
            self.write(f"{name}/package.json", f'{{ "name": "x", "version": "{following}" }}\n')
            self.fragment(f"{name.replace('/', '-')}-fix", "fixed", name)
        self.commit("bumps and fixes")

    def tag(self, name, built=True):
        message = ["-m", name] + (["-m", "Build: seeded"] if built else [])
        self.git("tag", "-a", *message, name)
        self.git("push", "-q", "origin", name)

    def cut(self, fake, kind, level="patch", at=None, component=None):
        self.tick()
        cutter = cut.Cut(self.repo.pick(component), fake, "2026-02-01")
        plan = cutter.plan(kind, level, at)
        return plan, cutter.apply(plan)

    def branches(self, component="."):
        """{name: head} of origin's release branches of a component."""
        return build_info.Repo(self.root, name=component).release_branches()

    def on_branch(self, branch):
        """Check out a release branch as origin has it."""
        self.git("fetch", "-q", "origin")
        self.git("switch", "-q", "-C", branch, f"origin/{branch}")

    def push_branch(self, branch):
        self.git("push", "-q", "origin", branch)
        self.git("switch", "-q", "main")

    def fix(self, branch, name, kind="fixed"):
        """A fix PR, squash-merged into a release branch."""
        self.on_branch(branch)
        self.fragment(name, kind)
        self.commit(name, push=False)
        self.push_branch(branch)

    def merge_main(self, branch, version):
        """main into the branch, with version.txt left above the release. A
        conflict is settled for the branch, as whoever merges it would."""
        self.on_branch(branch)
        self.tick()
        self.git("merge", "-q", "--no-ff", "--no-commit", "-X", "ours", "origin/main")
        self.write("version.txt", version + "\n")
        self.git("add", "-A")
        self.git("commit", "-q", "--allow-empty", "-m", f"merge main into {branch}")
        self.push_branch(branch)

    def merge_back(self, fake, branch):
        """The branch's PR to main, squash-merged. Returns its number."""
        number = open_pull(fake, self, branch)
        self.tick()
        fake.merge_pull(number, fake.pull(number).head)
        self.git("fetch", "-q", "origin")
        self.git("merge", "-q", "--ff-only", "origin/main")
        return number

    def heads(self, where):
        return self.git_in(where, "for-each-ref", "--format=%(refname) %(objectname)", "refs/heads/main",
                           "refs/tags")
