"""What the release tests share: checks, a fake GitHub and a scratch repo.

Imported by test_flows.py and test_pipeline.py, never run.
"""

import hashlib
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
    for name in ("GITHUB_ACTIONS", "GITHUB_STEP_SUMMARY", "GITHUB_OUTPUT", "GH_HOST", "BUILD_LABEL", "BUILD_TAG"):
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
        self.starters = set()  # ids of assets a failed upload left half-made
        self._ids = 0

    def _id(self):
        self._ids += 1
        return self._ids

    def releases(self):
        found = {}
        for tag, state in self.states.items():
            assets = tuple(github.Asset(number, name, None, "starter") if number in self.starters else
                           github.Asset(number, name, f"sha256:{hashlib.sha256(data).hexdigest()}")
                           for name, (number, data) in self.files.get(tag, {}).items())
            found[tag] = github.Release(state, f"https://github.com/{self.name}/releases/tag/{tag}", tag, assets,
                                        f"upload:{tag}")
        return found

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

    def deployments(self, environment):
        return [github.Deployment(number, ref) for number, ref, where, _ in reversed(self.deployed)
                if where == environment]

    def succeeded(self, deployment_id):
        return next(description for number, _, _, description in self.deployed if number == deployment_id)

    def record_deployment(self, ref, environment, description, url=None):
        self.deployed.append((self._id(), ref, environment, description))

    @property
    def recorded(self):
        """(environment, ref) of every deployment, in the order made."""
        return [(where, ref) for _, ref, where, _ in self.deployed]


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

    def start(self, version, count=1):
        self.fill(count - 1) if count > 1 else None
        self.write(".gitignore", "dist/\nrelease-records.json\n")
        self.write("version.txt", version + "\n")
        self.write("CHANGELOG.md", "# Changelog\n")
        self.write(".changelog/README.md", "fragments\n")

    def fragment(self, name, kind="added"):
        self.write(f".changelog/{name}.txt", f"```release-note:{kind}\nChange {name}\n```\n")

    def tag(self, name, built=True):
        message = ["-m", name] + (["-m", "Build: seeded"] if built else [])
        self.git("tag", "-a", *message, name)
        self.git("push", "-q", "origin", name)

    def cut(self, fake, kind, level="patch"):
        self.tick()
        cutter = cut.Cut(self.repo, fake, "2026-02-01")
        plan = cutter.plan(kind, level)
        return plan, cutter.apply(plan)

    def heads(self, where):
        return self.git_in(where, "for-each-ref", "--format=%(refname) %(objectname)", "refs/heads/main",
                           "refs/tags")
