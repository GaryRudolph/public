# Release tooling design

How the release scripts read state, and the contracts between them. Read it
before you build or change one. The rules they implement are
[versioning.md](../personal-standards/standards/versioning.md); this note
holds only what that file leaves open. Step ids (`m2.s3`) are the versioning
adoption plan's.

Contents: [Choices](#choices) · [State](#state) · [Release branches and the build code](#release-branches-and-the-build-code) · [release.json](#releasejson) · [Components](#components) · [The manifest](#the-manifest) · [What GitHub does](#what-github-does) · [Modules](#modules) · [build_info.py](#build_infopy) · [cut.py](#cutpy) · [changelog.py](#changelogpy) · [cut.yml](#cutyml) · [build.yml](#buildyml) · [dev.yml](#devyml-and-the-ciyml-contract) · [dev.py](#devpy) · [release.yml](#releaseyml-and-releasepy) · [branch.py](#branchpy) · [branch.yml](#branchyml) · [promote.py](#promotepy) · [deploy.py](#deploypy) · [promote.yml](#promoteyml) · [Summaries](#summaries) · [test_flows.py](#test_flowspy) · [Readings of the standard](#readings-of-the-standard)

**Built when.** `m2`: `build_info.py`, `cut.py` and `cut.yml` on `main`, and
the part of `github.py` they need (flows 1 and 3 pass). `m3`: `promote.py`,
the build and release workflows, the manifest, `release.py` and `deploy.py`.
`m4`: `branch.py`, the cut's
`at`, the locks (flows 2, 4 and 5). `m5`: [components](#components). `m7`:
[`dev.py`](#devpy), and `dev.yml` and `build.yml` a component at a time.

## Choices

| Question | Choice | Turned down |
| --- | --- | --- |
| Was a release published? | Its GitHub Release is neither a draft nor a pre-release | The tag alone: it exists before anyone has the build. A file in the repo: every promotion would be a commit |
| Was it promoted to a stage? | `promote.py` records a deployment whose ref is the tag | The Release's state: a store release is submitted days before it is published |
| Was it withdrawn? | The cut makes an empty draft Release **before** it pushes the tag, so a cut tag with no Release was withdrawn | `release.yml` makes it after the build: until then, and after a failed build, "not built" and "withdrawn" look the same |
| Where did a commit's branch leave `main`? | The first commit of its first-parent history that is on `main`'s first-parent history | `git merge-base`: it moves when `main` is merged into the branch. A note in the tag: a second record of what git knows |
| Is a release branch open? | The branch exists on `origin` | A pull request or a label: the cut and the close both act on the branch |
| How do scripts reach GitHub? | `gh api`, in `github.py` only | `urllib`: auth, paging and hosts to write again |
| Where is the stage list? | `.github/release.json` | `release.yml`'s `env`: no script can read it. GitHub's environment list: no order, and it can't say which stage is automatic |
| How do tests avoid GitHub? | Each script's class takes its `Repo` and `GitHub` as constructor arguments | Patching modules, or a fake `gh` on `PATH`: both test the plumbing |

## State

"Newest" always means highest by version: `-rc.N` below its release, `+N`
above it. Never by date, and never by what `main` can reach. Every fact below
is one component's ([Components](#components)).

| Fact | Read from |
| --- | --- |
| Releases and candidates cut | Tags, after `git fetch --tags --force origin` |
| A tag's Release: draft, pre-release, published | `GET /repos/{r}/releases`, all pages. `/releases/tags/{tag}` never returns a draft |
| Promoted to a stage | `GET /repos/{r}/deployments?environment={e}&task=promote&ref={tag}`: one that has ever had a `success` status |
| What a stage holds | The newest `task=promote` deployment in its GitHub environment with a `success` status. For `dev`, which nothing is promoted to, the newest of any task |
| What a component's `dev` last deployed, with several | The newest `task=dev` deployment in `<component>-dev` with a `success` status, which [`dev.py record`](#devpy) writes after the deploy |
| A release branch brought back to `main` | Its tip is on `origin/main`, or in the head of a merged pull request from the branch into `main`: `GET /repos/{r}/pulls?state=all&base=main&head={owner}:{branch}` |

- **`task=promote` is the filter.** An Actions job that names an
  `environment:` records a deployment of its own, for the branch it ran on
- **A store submission is a `success`**, described as `submitted`. The
  Release is published by a later dispatch of the same promotion, once the
  store has released the build
- **`{e}`** is the stage, or `<component>-<stage>` with each `/` in the
  component a `-`: `prod`, `api-prod`, `web-app-prod`

The state of a release tag, first row that matches:

| Its GitHub Release | Deployed to `prod` | `Build:` line in the tag's message | State |
| --- | --- | --- | --- |
| Published | | | Published |
| A draft or a pre-release | Yes | | Submitted: promoted, and nobody has received it |
| A draft or a pre-release | No | | In flight |
| None | | Yes | Withdrawn |
| None | | No | Published: a tag from before the repo adopted `cut.py` |

- **The last published release** is the newest tag in state Published, and
  `0.0.0` when there is none
- **A release is in flight** when its tag is in state In flight and no higher
  release that descends from it is Published or Submitted. So a build that
  broke and went out as the next patch stops counting, and a hotfix behind a
  higher release from `main` still counts

**When GitHub can't be read.** `origin` decides which case it is. Every URL it
has, fetch and push, must be on disk for the first row:

| `origin` | The scripts |
| --- | --- |
| None, or a path on disk or `file://` (a scratch repo, a test) | Run on git alone. Every release tag counts as published, CI isn't checked, no draft is made, and the summary's `Not checked` line says so. With no `origin` nothing is pushed |
| Anything else | Refuse when `gh` is missing, signed out or fails, a dry run too. An unknown host is never taken for a scratch repo: `gh` is asked about that host, and `GH_HOST` overrides it (an ssh alias) |

A token without write access doesn't see drafts, so a withdrawn and an
in-flight release look alike to it. A real cut can't get past that: it makes
the draft first, which needs the same access. `branch.py` makes nothing there,
so a laptop whose `gh` only reads, while its git can push, would take a draft
for a withdrawal, and open a branch past a release in flight or delete one that
holds it: it [refuses that token](#branchpy).

## Release branches and the build code

- **Open** means `git ls-remote --heads origin` lists `release/vX.Y`, or
  `release/<component>/vX.Y`. A failed `ls-remote` is a refusal
- **`main`'s line** is the first-parent history of `refs/heads/main` and
  `refs/remotes/origin/main` together, so an unpushed cut is on it
- **The branch point** is the first commit of `git rev-list --first-parent
  <rev>` that is on `main`'s line. On `main` that is the commit itself
- **The build code** is `git rev-list --count <branch point>` x 100, plus
  the number of first-parent commits above it, plus `build-offset.txt`

It works from the commit alone, so a tag gives the same code after its branch
is squashed back and deleted, and after `main` is merged into the branch.
A second hotfix, on a branch opened at the first one's tag, goes on counting
from the same branch point.

- **99 commits is the room on a branch.** `cut.py`, and `build_info.py
  --tag`, refuse past it. A `-debug` build doesn't: a long feature branch has
  to build, and no store sees it
- **Where `at` lands**, first match: `main`; an open release branch, by name
  or as its head; `main`'s head. Anything else, a version tag's commit or an
  older commit of `main`, opens `release/vX.Y` for the version cut there. A
  commit that is neither is refused. Without `at` it is the branch `HEAD` is
  on
- **What a branch's cut makes** comes from the first candidate or release tag
  on the branch's first-parent history, a withdrawn candidate passed over. A
  candidate: its version. A release: the next patch, or the same version with
  `level=build`, as `+N` with the next `N`. With neither, `version.txt`. A
  next patch whose release was withdrawn keeps its tag, so the cut goes past
  it; any other target that already has a release tag is refused.
  `level=build` also passes over a candidate cut on the branch, a trial of the
  fix, and that candidate's changelog section joins the repeated release's
- **A hotfix can take the number `main` has a candidate out for.** After the
  merge back, `main`'s undated section sits above the hotfix's dated one of the
  same number; `changelog.py` counts the undated one as pending
- **`level=build` is refused once the version is used up**: a release tag of
  it has a published GitHub Release, and always with `tag_publishes`
- **Nothing is cut after `main` went into the branch**: refused when a commit
  of `main`'s line above the branch point is in the branch's history
- **A release's own branch** is one whose first-parent history has the
  release's tag on it. It covers both the branch it was cut on and one opened
  at its tag
- **One at a time.** Opening a second, by `branch.py` or by a cut, is refused
- **While one is open** nothing is cut on `main`, and only the tags cut on it
  move: the ones on its own commits. Any other tag moves only when it already
  holds the stage, or is a release going back to a stage it has been in
- **One release in flight.** While one is, nothing is cut, except on a branch
  whose first-parent history holds it. A branch that wouldn't hold it isn't
  opened: it couldn't cut, and while open it would stop that release's
  promotion

## release.json

`.github/release.json`, one per repo, holds no version. `personal-new-project`
writes it (`m6.s1`).

```json
{
  "components": {
    "api": {"stages": ["dev", "test", "beta", "prod"], "auto": "test"},
    "web/app": {"stages": ["dev", "prod"], "auto": null}
  }
}
```

A repo with one component at its root names it `"."`.

| Key | Means |
| --- | --- |
| `.`, `api`, `web/app` | The component's folder; `.` is the root |
| `stages` | What the component has, in the standard's order |
| `auto` | The stage a tag reaches by itself, or `null`: `test` where `stages` has it, and otherwise `null`, or `prod` when `stages` is just `dev` and `prod`. Anything else is an error |
| `tag_publishes` | `true` for a Go module, a Swift package or an action. Left out, `false` |

With no file, the repo is one root component with `dev` and `prod` and
`auto: null`.

A repo whose components share code adds the map of which links what, beside
`components`:

```json
"shared": {"shared": ["api", "web/app"], "internal/auth": ["api"]}
```

Each key is a plain folder path, or one file's such as a root `uv.lock` (a
leading `.` is allowed, as for
`.github/actions`), and each name in its list is a component. A key may be
inside a component, as `api/contract` is, listing the clients that use it.

**What a component is made of** is its own folder and each `shared` key that
lists it. `build_info.components_touched` is the one reader of that: given
changed paths, it names the components and the folders of each that changed.
[dev.py](#devpy) (`dev.yml`, and `ci.yml`'s build of a pull request) and
[changelog.py](#changelogpy) both ask it.

A name goes into paths, refs and commands, so `build_info.read_config` refuses
the whole file for one that isn't plain:

| A component's name | Because |
| --- | --- |
| Is `.`, or folders of letters, digits, `_`, `-` and single dots, joined by `/`: none starts with `-` or `.`, ends with `.` or `.lock` | No `..`, no leading `/` or `-`, nothing a ref or a shell reads as more than a name |
| Is `.` only when it is the only one | With several, the root `CHANGELOG.md` is their index |
| Isn't inside another's folder | One file would belong to both |
| Gives GitHub environments of its own, without regard to case | `web/app` and `web-app` would both be `web-app-prod` |

## Components

A `Repo` is one component's view of the checkout: `repo.version()`, `tags()`,
`release_branches()` and `component()` are that component's, while `main`, the
build code and `build-offset.txt` are the repo's. `Cut`, `Promote`, `Attach`
and `Branch` take the view and need nothing else, so every lock is per
component.

| What | For the root | For `web/app` |
| --- | --- | --- |
| Its files | `version.txt`, `CHANGELOG.md`, `.changelog/`, and every field that follows | The same under `web/app/` |
| A tag | `v0.2.1-rc.1` | `web/app/v0.2.1-rc.1` |
| A release branch | `release/v0.2` | `release/web/app/v0.2` |
| A GitHub environment | `prod` | `web-app-prod` |
| A command | As printed here | With `--component web/app`, or `-f component=web/app` |

| Method | Gives |
| --- | --- |
| `pick(name)` | The view of a component release.json lists, refusing any other name. With no name, the only component there is |
| `for_tag(text)` | The view and the tag's name for a tag input: `web/app/v0.2.1`, `web/app/latest`, and `latest` where only one component can be meant |

Who says which component: `--component` (`cut.yml`, `branch.yml`, `dev.py`,
`build_info.py` and `deploy.py`, which also read `BUILD_COMPONENT`), the
matrix of `dev.yml` and `ci.yml` (`build.yml`'s `component` input), or the
tag's prefix (`release.yml`, `promote.yml`, `branch.yml`'s open,
`build_info.py --tag`).

## The manifest

`manifest.json`, an asset of the tag's GitHub Release. `release.py` attaches
it last, so a Release that has one is complete, and `promote.py` refuses a tag
without it.

```json
{
  "manifest": "v1",
  "tag": "v0.2.1-rc.2",
  "component": ".",
  "version": "0.2.1-rc.2",
  "commit": "5c6d7e8f9a0b1c2d3e4f5a6b7c8d9e0f1a2b3c4d",
  "buildCode": 146500,
  "run": "https://github.com/lolay/foo/actions/runs/46204891541",
  "artifacts": [
    {"kind": "file", "name": "foo-0.2.1-rc.2-darwin-arm64.tar.gz", "digest": "sha256:9f2c..."},
    {"kind": "image", "name": "us-docker.pkg.dev/foo/api/foo-api", "digest": "sha256:41ab..."},
    {"kind": "testflight", "name": "com.foo.app.beta", "build": "146500"},
    {"kind": "play", "name": "com.foo.app.beta", "build": "146500"}
  ]
}
```

Every artifact has `kind` and `name`, and `digest` or `build`. A `file` is an
asset of the same Release. `promote.py` refuses a `manifest` or a `kind` it
doesn't know.

- **`file` entries are what is in `dist/`**; the others come from a JSON list
  the workflow's own steps write (`--records`)
- **A name has letters, digits, `.`, `_`, `+` and `-` only.** GitHub renames
  an asset with anything else, and the manifest would name a file that isn't
  there
- **Nothing to list is refused**, except in a component with `tag_publishes`

## What GitHub does

Facts the design rests on, each with where it comes from.

| Fact | From |
| --- | --- |
| A draft can name a tag that doesn't exist yet: the API takes a `target_commitish` to create the tag from, "unused if the Git tag already exists", and the web form saves a draft on a new tag | [REST releases](https://docs.github.com/en/rest/releases/releases), [Managing releases](https://docs.github.com/en/repositories/releasing-projects-on-github/managing-releases-in-a-repository) |
| An immutable release locks its assets and its tag. Whether it is a pre-release or the latest can still be changed, so a pre-release can be published | [Immutable releases](https://docs.github.com/en/code-security/concepts/supply-chain-security/immutable-releases) |
| A draft or a pre-release is never the latest release | [REST releases](https://docs.github.com/en/rest/releases/releases) |
| A release download URL works for a tag with `+` in it, written as `+` or as `%2B` | Tried 2027-01-02 on a public release, `k3s-io/k3s` `v1.30.0+k3s1` |
| A job that names an `environment:` creates a deployment object of its own, unless the environment says `deployment: false` | [Control deployments](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/control-deployments) |
| Jobs in a concurrency group start in the order they began waiting on it, not the order their runs were started, and ordering isn't guaranteed. With `queue: max` up to 100 wait | [Concurrency](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax#concurrency) |
| Editing a Release whose target commit differs from the default branch under `.github/workflows/` needs the `workflows` permission, which `GITHUB_TOKEN` can't have. A draft made with no `target_commitish` targets the default branch, so `promote.py` can edit it | [REST releases](https://docs.github.com/en/rest/releases/releases#update-a-release) |

**To check live.** What the docs above don't settle, and what only ran against a
stand-in, is listed once, in
[migrate.md](migrate.md#the-first-repo-check-these-live), which the first repo
to adopt this works through.

## Modules

They land in the adopting repo's `scripts/`, beside `changelog.py`, and import
each other as siblings. Python 3.9 (macOS's own) and its standard library,
`git`, and `gh` for a repo on GitHub.

| File | Holds | Imports |
| --- | --- | --- |
| `build_info.py` | What git and the repo's files say: `Repo`, `Tag` and its order, `Refusal`, `release.json`, `components_touched` | Nothing |
| `github.py` | What GitHub says: `GitHub`, `NoGitHub`, `connect(repo)`, `promoted()`, `in_flight()`, and `Summary` | `build_info` |
| `cut.py` | `Cut` | `build_info`, `github`, `changelog` |
| `dev.py` | `Dev`: what `dev.yml` builds, and what `dev` holds | `build_info`, `github` |
| `release.py` | `Attach` | `build_info`, `github` |
| `promote.py` | `Promote` | `build_info`, `github`, `deploy` |
| `deploy.py` | `Hooks`, the repo's own | `build_info`, `github` |
| `branch.py` | `Branch` | `build_info`, `github` |

One script stays in the plugin, `scripts/release_facts.py`: the agent's facts
before a cut, read through `build_info`, `github` and `Promote.holding`. It
writes and fetches nothing and says what it couldn't read instead of guessing.
For `dev` it reads `dev.py`'s record first where there are several
components, and otherwise the newest deployment of any task.

```python
class Repo:
    def __init__(self, root, run=subprocess.run, name="."): ...   # name: the component
class GitHub:                     # NoGitHub and the tests' fake have the same methods
    def __init__(self, name, run=subprocess.run, host="github.com"): ...   # name: owner/repo from origin
class Cut:                        # Promote and Branch have the same shape
    def __init__(self, repo, github, today, script="scripts/cut.py", dated=False): ...
    def plan(self, kind, level): ...   # reads only; returns a Plan or raises Refusal
    def preview(self, plan): ...       # the dry run's Summary
    def apply(self, plan): ...         # does it, and returns the run's Summary
```

- **A dry run is `plan` without `apply`**, so it can't say one thing and the
  real run do another
- **Set `sys.dont_write_bytecode = True` before a sibling import.** A
  `scripts/__pycache__/` makes the tree dirty, which the build would print
- **`github.py` by milestone.** `m2.s3`: `releases()` (tag to state and URL),
  `ci(sha)` (`passed`, `failed`, `running` or `missing`, and a URL),
  `create_draft(tag, notes)`, `delete_draft(tag)` (only the draft that run
  made). `m3`: `upload_asset`, `delete_asset`, `asset` (its bytes),
  `dispatch`, deployments and a Release's state. `m4`: `pulls(base, head)`,
  `pull(number)` and `merge_pull(number, sha)`. `m5`: `require_drafts(tag)`
  ([branch.py](#branchpy)). `m7`: `jobs(run_id)`, and `deployments` and
  `record_deployment` with `task=dev` ([dev.py](#devpy))
- **`NoGitHub` answers `None`**, which a script reads as "not checked". A
  `GitHub` that can't answer raises `Refusal`

**`ci(sha)`** reads `GET /repos/{r}/actions/runs?head_sha={sha}`. It is
`passed` when one completed run is a green `ci.yml`, or a `dev.yml` or
`release.yml` whose `ci` jobs are all green. A squash merge into a release
branch has no run of its own, so for a release branch's commit with none the
cut reads the head of the merged pull request whose merge commit it is. So those two name the job that
calls `ci.yml` `ci`, which GitHub lists as `ci / <job>`. A failed deploy in
the same run doesn't count against it, and a skipped `ci` job is neither
green nor red, so one of them has to succeed.

## build_info.py

```text
build_info.py [--component NAME] [--label debug|dev | --tag TAG] [--env | --field NAME]
```

| Who builds | Passes |
| --- | --- |
| A laptop, an IDE, a pull request | Nothing: `debug` is the default |
| `dev.yml` | `--label dev` |
| `release.yml` | `--tag` with the tag it runs for: `rc.N` or no label |

- **`BUILD_LABEL` and `BUILD_TAG` are the same two in the environment**, so
  `build.yml` sets one and a Makefile passes nothing along. A flag wins over
  both, and an empty value counts as unset
- **It never guesses.** On a tagged commit, with no flag, it prints `-debug`:
  a laptop's build of `v0.2.1` must not read `0.2.1`
- **`--tag` refuses** a tag that doesn't exist, isn't at `HEAD`, or whose
  `X.Y.Z` isn't what its component's `version.txt` holds
- **With several components** it refuses unless `--component`,
  `BUILD_COMPONENT` or the tag says which. `--env` then ends with
  `BUILD_SUFFIX=` (`@web-app`, what ends the component's artifact names) and
  `BUILD_COMPONENT=`, so a build step and a Makefile's own call see them
- **Always refused**: a shallow clone (the error names `git fetch --unshallow`
  and `fetch-depth: 0`), no `main` to count from, a `version.txt` that isn't
  `X.Y.Z`, a `build-offset.txt` that isn't a whole number

On the commit `v0.2.1-rc.1` was cut at, each command and all it prints:

```text
$ python3 scripts/build_info.py --tag v0.2.1-rc.1
0.2.1-rc.1+def5678 (146300)
$ python3 scripts/build_info.py
0.2.1-debug+def5678 (146300)
$ python3 scripts/build_info.py --tag v0.2.1-rc.1 --field BUILD_CODE
146300
$ python3 scripts/build_info.py --tag v0.2.1-rc.1 --env
VERSION=0.2.1-rc.1
SHA=def5678
BUILD_CODE=146300
BUILD_VERSION=0.2.1-rc.1+def5678
RELEASE=0.2.1
COMMIT=def5678a0b1c2d3e4f5a6b7c8d9e0f1a2b3c4d5e
DIRTY=false
```

`SHA` is `git rev-parse --short=7`, with `.dirty` on the end when the tree is.
`--env` appends to `$GITHUB_ENV` or `$GITHUB_OUTPUT` as it is. `--label` with
`--tag`, both variables set with no flag, and a `BUILD_LABEL` that isn't
`debug` or `dev` are bad command lines.

It imports nothing, so it has no `Summary`: a refusal is the same lines as
plain text on stderr, titled `Refused to stamp the build: …`.

Text a script didn't write (commit subjects, paths, `git` and `gh` errors) is
printed through `clean`: one line, no control characters, no credentials in a
URL, and nothing the Actions runner reads as a command.

Exit codes, for every script: `0` done, or a dry run that resolved; `1`
refused, with nothing changed (but for a later batch of tags that a cut of
several couldn't push, which says what is out); `2` a bad command line.

## cut.py

```text
cut.py --type rc|release|bump [--component NAME] [--level patch|minor|major|build] [--at REF] [--date YYYY-MM-DD] [--dry-run]
cut.py --type rc|release|bump --components "api:minor web/app:patch" [--at main] [--date YYYY-MM-DD] [--dry-run]
```

`--level` is `patch` by default, which `bump` refuses. `--date` is today. `--at`
is a branch, a tag or a commit, the branch `HEAD` is on by default
([Release branches](#release-branches-and-the-build-code)).

**Several at once** (`--components`, in place of `--component` and `--level`):

- **Only on `main`.** A release branch is one component's
- **All or nothing.** Every component is planned first, which only reads, and
  the first refusal ends the run, named for its component. A failure before
  the first push lands undoes every file, tag and draft
- **One commit** (`cut api/v0.3.0-rc.1, web/app/v1.4.1-rc.1`), one tag each
  with the same SHA and build code, and for a release one bump commit
- **Pushed in threes**, since GitHub starts no workflow for tags when more
  than three arrive in one push: `main` and the first three tags atomically,
  then the rest, each batch atomic. `main` is out by then, and a pushed tag is
  never taken back, so a later batch that fails stops the run with the
  `git tag` and `git push` commands for each tag left; their drafts stay

**Where it works.** In the checkout when `HEAD` is on the branch being cut, and
otherwise in a temporary `git worktree` of that commit, so the caller's branch
and files are never touched. The plan reads the target's files there, and
`apply` makes its own.

`plan`, in order:

1. `git fetch --tags --force origin`: a rolling tag such as `v1` moves.
2. Refuse, by the first row of the table below that holds.
3. The target. On `main`: the last published release bumped by the level, or
   `version.txt` if that is higher. `bump` never takes `version.txt`: it
   refuses a target that isn't above it. A patch bump is refused outright. On
   a release branch: [what the nearest tag says](#release-branches-and-the-build-code).
4. The tag: `vX.Y.Z-rc.N`, with `N` one above the highest there is for
   `X.Y.Z`; or `vX.Y.Z`, or `vX.Y.Z+N` with `level=build`; or none for `bump`.
5. The files: `version.txt`, the fields that follow it (`package.json`,
   `pyproject.toml`, `Cargo.toml`, every tracked one outside vendored and
   built folders), and the changelog's. `bump` leaves the changelog alone, and doesn't
   need one. A file that wouldn't change isn't listed.

| Refuses when | Built in |
| --- | --- |
| `git status --porcelain` isn't empty, or the clone is shallow | `m2.s3` |
| `at` isn't somewhere to cut, or without it `HEAD` is neither `main` nor a release branch | `m4.s1` |
| `HEAD` is on the branch being cut and isn't where `origin` has it | `m2.s3` |
| `level=build` on `main` or for a candidate; `bump`, `minor` or `major` on a release branch | `m4.s1` |
| `main` was merged into the release branch | `m4.s1` |
| A second release branch would be opened | `m4.s1` |
| GitHub can't be read | `m2.s3` |
| `ci(sha)` isn't `passed`, a release branch's commit read through its pull request | `m2.s3`, `m4.s1` |
| `version.txt` isn't `X.Y.Z`, or a field that follows it differs | `m2.s3` |
| There is no `CHANGELOG.md` with a `.changelog/` beside it, or a fragment is malformed | `m2.s3` |
| On `main`, the target isn't above every release tag | `m2.s3` |
| On a release branch, the target is already tagged, `level=build` repeats nothing or a used-up version, or the branch has 99 commits | `m4.s1` |
| A release branch is open, other than the one the cut lands on. Looked at again just before the push | `m4.s2` |
| A release is in flight, unless the cut lands on that release's own branch | `m4.s2` |
| GitHub already has a Release for the tag, which doesn't exist: the cut makes that Release, and deletes it if the push fails | `m2.s3` |
| A file the cut would write isn't tracked: a failed cut couldn't put it back | `m2.s3` |
| The component isn't named where there are several, or release.json doesn't list it, or `at` is another component's release branch | `m5.s1` |
| `--components` anywhere but `main` | `m5.s1` |

`apply`, in order:

1. Write the files. Commit them by name: `cut vX.Y.Z-rc.N`, `release vX.Y.Z`
   or `bump to vX.Y.Z`. The commit is made even when nothing changed, as for a
   second candidate with no new fragment: each candidate has its own commit and
   build code.
2. Tag it, annotated. The message is the tag, a blank line, and
   `Build: 0.2.1-rc.1+def5678 (146300)`.
3. For a release on `main`, commit `bump to vX.Y.(Z+1)`.
4. Make the draft Release, named for the tag, with the changelog section as
   its notes.
5. `git push --atomic origin <commit>:<branch> <tag>`, with `--no-follow-tags`
   so no other local tag goes along. A release branch is pushed with
   `--force-with-lease` on the head the plan read, or on "no such branch" for
   one this cut opens: a branch deleted or moved meanwhile is neither made
   again nor pushed over, and a failed cut leaves no branch it opened.

If any step fails, it deletes the draft it made (by id, so never another
cut's) and the tag, and resets the branch to where
it started. That is safe because the tree was clean. It then exits 1. A push
that reports failure is checked with `git ls-remote` first: if origin has the
tag (for a bump, the commit), it landed. If origin can't be asked, the local
work is undone and the draft stays, since a pushed tag without one reads as
withdrawn. A cut interrupted mid-push asks the same way, and takes nothing
back when it landed.

## changelog.py

`release(root, version, date, reopen=(), prefix="")` changes in two ways, and
keeps its return value. `root` is the repo,
or one component's folder with `prefix` its tags' (`api/`).

- **`date=None` writes an undated heading**, `## [v0.2.1]`: a candidate's
- **The newest section becomes this one** when it is a candidate's (no date
  and no release tag), or its version is in `reopen`. `preview` and `check`
  treat a candidate's section the same way. It takes the new number and date. Its entries come first
  under each heading, then any left under `## [Unreleased]`, then the
  fragments. Any other existing section for the version is still an error

`cut.py` passes in `reopen` the versions that were withdrawn and, for
`level=build`, the version being cut again. On the command line they are
`--undated` and `--reopen X.Y.Z`.

A `.changelog/` inside a nested checkout (a worktree or submodule) isn't this
repo's, and is skipped.

It raises `changelog.Problem`, a `SystemExit` that prints its lines, so
`cut.py` can turn it into a refusal.

**With components** it reads release.json through `build_info.read_config`, and
imports it only where there is a release.json:

- **A changelog is its component's**: whether an undated section is a
  candidate's is asked of that component's tags
- **`check --require` fails a change that lacks a fragment in any component it
  touches**: its own folder's, and each that links a changed `shared` folder
  ([what a component is made of](#releasejson)). A change is a path changed,
  added or removed; a component's fragment is one added or edited anywhere
  under its folder
- **What a cut writes needs none**: a `.changelog/` file, a `CHANGELOG.md`, a
  component's `version.txt`, and a `package.json`, `pyproject.toml` or
  `Cargo.toml` in it where the version alone moved, with `version.txt`. A
  branch that changes nothing else needs no fragment at all
- Without `--require`, as on a PR labelled `no-changelog`, neither this nor
  the plain requirement applies
- **`release` refuses** where components are in folders: one version for all
  of their changelogs is never right, and `cut.py` writes each

## cut.yml

- **Inputs**: `type`, `level`, `component`, `components`, `at` (empty for the
  branch it was dispatched on) and `dry_run` (a boolean, `true`)
- **One job**, in the `release` GitHub environment. Concurrency group `cut`,
  shared with `branch.yml` and never cancelled, so no branch is opened or
  closed under a cut; a dry run has a group of its own, since GitHub keeps one
  run waiting in a group. It checks out the dispatched branch with
  `fetch-depth: 0` and the App's token, and gives `cut.py` the same token as
  `GH_TOKEN`
- **The App** is `vars.RELEASE_APP_CLIENT_ID` and
  `secrets.RELEASE_APP_PRIVATE_KEY`. It needs Contents write, and Actions,
  Deployments and Pull requests read
- **The `release` environment allows `main` and `release/**`**, since a
  dispatch from a release branch runs that branch's copy of the workflow with
  the App's key. Both are protected branches the App may push to, and only the
  App and the Owner may create a `release/**` one
- **Inputs reach the script through `env:`**, never inside `run:`
- **Dispatched anywhere else, it refuses**
- **It commits as the App's bot user**, whose id it reads from `gh api`

A step is named for what it does, never for the script it runs. So the dry run
and the real one are two steps, and one is always skipped: "Show what the cut
would do, and change nothing" and "Fold the changelog, commit, tag and push".

## build.yml

- **Only ever called**, with `ref` (a commit, or a release tag), `label`
  (`dev`, `debug`, or empty) and `component`. With a label, `ref` is built as
  that; with none, `ref` is the tag and the label comes from it
- **`component` is for a repo with several**, on a build that isn't a tag's,
  and reaches `build_info.py` as `BUILD_COMPONENT`, which refuses a name
  release.json doesn't list. Empty, the tag's prefix says which
- **It works out the build string once** and puts every part in `$GITHUB_ENV`,
  with `BUILD_LABEL` or `BUILD_TAG`, so a Makefile's own `build_info.py` call
  says the same
- **It uploads nothing outside its run.** Nothing is stored until the tests
  have passed too, so an image or an app build is saved as a file here and
  pushed or uploaded by the caller
- **What the callers get**: run artifacts named `dist-<something>`, downloaded
  into `dist/`, a folder each, so one name in two of them is refused.
  Everything in them is attached to the Release, so what is only to be pushed
  or uploaded goes in `store-<something>`, but for an Android hotfix's bundle when Play's internal track holds a higher code: it waits on the tag's GitHub Release (versioning-platforms.md)
- **A component's artifacts end in `@<component>`**, each `/` a `-`
  (`dist-build@web-app`, `BUILD_SUFFIX`): several components build in one run,
  and `dev.yml` fetches `dist-*@web-app` for that one alone. No component's
  name holds `@`. `release.yml`'s `dist-*` takes them as they are
- **No secrets by default.** A build that signs declares each one under
  `workflow_call.secrets`, and the callers pass it by name: `secrets: inherit`
  would hand a build every secret the repo has

## dev.yml and the ci.yml contract

`dev.yml` runs on a merge to `main`: `ci` beside `plan`, which asks
[`dev.py`](#devpy) for the components to build; then a `build` job for each,
and a `deploy` job for each, in that component's `dev` GitHub environment
(`dev`, or `<component>-dev`), only when `ci` and its build passed. A repo with
one component at its root gets one of each, every merge.

- **A run that has nothing to build passes**: `ci` runs on every merge, which
  is what [`ci(sha)`](#modules) reads, and `build` and `deploy` are skipped
- **One component's failure is its own.** Neither matrix fails fast. With
  several, a `deploy` job runs although another's build failed, and asks
  `dev.py check` about its own: `needs` can't tell a matrix's jobs apart. It
  finds them by name, so the caller job is named `build <component>`
- **Concurrency.** The top-level group `deploy-dev`, never cancelled, is one
  run at a time: a repo with one component keeps it. With several it is
  deleted ([setup.md](setup.md#several-components)), so no component waits for
  another run's deploy (within a run, each waits for every build), and each
  `deploy` job's own group,
  `deploy-to-<environment>`, takes over. That group has `queue: max`, so no
  waiting deploy is cancelled by one that got there later. Jobs reach a group
  in no promised order, which is why `check` won't deploy over a newer merge
- **`record` is the last step**, so a failed or cancelled deploy writes
  nothing. The job's `environment:` still makes GitHub record a deployment of
  its own, task `deploy`, which nothing here reads as deployed

`ci.yml` is the repo's own, so the templates state what they need of it:

| `ci.yml` | Because |
| --- | --- |
| Has `workflow_call:`, with no required input or secret | `dev.yml` and `release.yml` call it as their `ci` job |
| Has no `push` trigger on `main` | `dev.yml` already runs it there |
| Runs on pull requests into `release/**` too, with no `branches:` filter to `main` | A release branch's commit is tested through the pull request that made it |
| Needs no more than `contents: read` | A called workflow can't ask for more than its caller grants |
| Cancels a run in progress only for a pull request | Cancelled `ci` jobs on `main` or a tag read as a failed commit |
| Calls `build.yml` only on a pull request or the merge queue, with `label: debug` | It proves the code builds there; elsewhere the caller builds beside it |
| With several components, calls it once for each that `dev.py plan --base` names, with `component` | The same, and only for what the pull request touches. The three jobs are at the head of `dev.yml` |

The job that calls it is named `ci`, which is what `ci(sha)` looks for.

**Linting.** `test-release.sh` runs `actionlint` over every template, laid out
as an adopting repo has them. actionlint 1.7.12 doesn't know `client-id` on
`create-github-app-token@v3` and reports it, and `app-id` as missing; the
action's `action.yml` has `client-id` and marks `app-id` deprecated. Nor does it
know concurrency's `queue` key, in `dev.yml` and `promote.yml`. A repo that
lints its workflows ignores those two messages for the files that mint an App
token, and the third for those two, in `.github/actionlint.yaml`.

## dev.py

```text
dev.py plan [--base REF]
dev.py check --component NAME
dev.py record --component NAME
```

`plan` prints `matrix=`, a JSON list with each component's `component`,
`environment` and artifact `suffix`, and `several=`. With one component at its
root it is that one, and nothing is read from GitHub.

With several, without `--base`, a component with a `dev` stage is in the list
when its record ([State](#state)) is:

| The recorded commit | The component |
| --- | --- |
| None, or it can't be read here | Never deployed: built |
| Not an ancestor of `HEAD` | The same |
| An ancestor | Built when a commit after it, along `main`'s first parents, changed a path of the component |

- **Commit by commit, not the two ends compared**: a deploy that failed half
  way may have left `dev` changed, and a later revert would otherwise hide it
- **Not from the push's `before`**: a run that failed, or was replaced while it
  waited, has no record, so the next merge builds it
- **No `dev` stage**: built by no merge
- **`--base REF`** lists every component the commits after `REF` touch, stage
  or no stage, for the build on a pull request

`check` runs in the component's `deploy` job before anything else. It refuses
unless every `build <component> / …` job of the run passed, and prints
`deploy=false` when `dev`'s record is a descendant of `HEAD`: an older run that
got there late. `record` writes the deployment and its `success` for `HEAD`.
Both refuse a name release.json doesn't list, and a component with no `dev`
stage.

- **Nothing re-deploys a recorded commit by itself.** "Re-run all jobs" of a
  run that finished finds nothing changed; "re-run failed jobs" keeps the plan
- **A path in no component builds nothing**: a root document, and a root
  lockfile or workflow too

## release.yml and release.py

```text
release.py --tag TAG [--dist DIR] [--records FILE]
```

`release.yml` runs on a pushed tag matching `v*.*.*` or `**/v*.*.*` (`*` stops
at `/`): `ci` and `build` side by side, then `release`, which runs `release.py`
on a checkout of the tag. The tag's prefix is the component. The
build job is where a tag that disagrees with `version.txt` is refused. One run
per tag, never cancelled, in a group a `ci.yml` grouped by
`${{ github.workflow }}` can't collide with. It needs no App: `GITHUB_TOKEN` with `contents:
write` fills the draft, and with `actions: write` starts `promote.yml`, since a
dispatch is the one event that token may raise.

`apply`, in order:

1. `git fetch --tags --force origin`: a checkout of a tag can leave it without
   its message.
2. The tag is at `HEAD` and matches `version.txt`.
3. Its Release. With none: refuse when the tag has a `Build:` line (it was
   withdrawn), else make the draft, for a tag pushed by hand.
4. With `manifest.json` there, attach nothing. Otherwise refuse unless it is a
   draft, upload each file that isn't there with that digest, then the
   manifest. An asset a failed upload left half-made (state `starter`) counts
   as not there, and is deleted first.
5. Dispatch `promote.yml` on `main` with the tag, `auto` and `forward_only`,
   unless there is no `auto`, no `promote.yml`, or it is a candidate and `auto`
   is `prod`. `forward_only` is what keeps a run that finishes late, or is run
   again, from rolling the stage back.

It has no dry run: a pushed tag starts it, and there is nothing to confirm.

## branch.py

```text
branch.py --action open|close [--component NAME] [--tag TAG] [--dry-run]
```

With several components, `open` takes the component from `--component` or from
the tag (`api/v0.2.1`, `api/latest`), and `close` from `--component`.

**open** refuses while a release branch is open, then **a token that may not see
draft Releases** (below), and then while a release is in flight that the tag's
history doesn't hold. It makes `release/vX.Y` on `origin`
at the tag's commit. `--tag` is
`latest` by default, the newest release tag whose GitHub Release is published;
a candidate's tag works too. The push carries an empty lease, so it only ever
creates. `Next` is the cut on the branch, with `level=build` when the tag's
version isn't used up.

**close** takes the component's one open release branch. Like `open`, it refuses
**a token that may not see draft Releases**, to which a draft reads as
withdrawn, before it reads any Release:
`require_drafts` asks for a release's generated notes, which GitHub lists under
Contents write and which saves nothing. The repo endpoint's `permissions` field
isn't reliable for an App's token. A failure for any reason refuses. Then it
refuses by the first of these:

| Refuses when | So that |
| --- | --- |
| The branch's tip isn't back in `main`, no pull request from it is open, and the head of one that merged is below the tip | A commit pushed after the merge is never deleted unseen |
| The last tag cut on the branch, by commit and not by number, is a candidate, not withdrawn | Its release is promoted first, or it is withdrawn |
| The newest release cut on it isn't in `prod` | Published, or a promotion to `prod` recorded, a store submission included |
| That release isn't back in `main`, and the branch's pull request isn't open, up to date and green | Nothing shipped is lost |
| Nothing was cut, or all of it withdrawn, and the branch's pull request is open | Deleting the branch would close it: merge it or close it first |

- **Nothing cut, or all of it withdrawn, closes with no merge.** The dry run
  and the close list the commits `main` doesn't have
- **"Cut on it"** is every tag on the branch's own commits, less what an earlier
  branch shipped: in `prod`, and in the head of a merged pull request that the
  tip doesn't hold. That is how a branch opened at an earlier one's `+2` closes
  with nothing new done, while a fresh `+2` on its own branch doesn't
- **Up to date** is `origin/main` in the branch. **Green** is `ci.yml` passed on
  its head, and GitHub not calling the pull request blocked, conflicted, draft
  or still being worked out
- **It merges with the head it checked**, squashed, and GitHub refuses a moved
  one. **It deletes with a lease on the same commit**, so a push that lands
  meanwhile keeps the branch. A branch the merge already deleted is fine
- **Every close prints the deleted head** and the command that brings it back:
  `gh api` makes the ref again without a local copy of the commit

It resolves nothing: a refusal carries the prompt for an agent. A branch opened
where an earlier one merged with no merge of `main` can read as "commits past
what merged" when its fix was never cut: the way out is in the prompt.

## branch.yml

- **Inputs**: `action` (`open` or `close`), `component`, `tag` (`latest`, for
  open) and `dry_run` (`true`)
- **One job**, in `cut.yml`'s `release` environment and concurrency group, from
  `main` or a release branch
- **The App's token does the push and the merge**: a `GITHUB_TOKEN`'s starts no
  workflow, and `main`'s new commit has to reach `dev.yml`. It needs Contents
  and Pull requests write, and Actions and Deployments read

## promote.py

```text
promote.py --stage STAGE [--tag TAG] [--only STAGE] [--dry-run | --plan]
```

`--tag` is `latest` by default: the newest tag the stage allows that isn't
withdrawn. With several components it names one, `api/v0.2.1` or `api/latest`,
and the stages, deployments and environments are that component's. It refuses when that one isn't built, rather than take an older one,
and `latest` doesn't pass over a tag an open release branch holds back.

`plan`, which reads only, refuses in this order: a stage the repo doesn't have
(or `dev`), no GitHub, no such tag, a candidate for `prod`, no Release, and a
manifest that is missing, unknown, another tag's or commit's, or that lists a
file the Release doesn't hold. Then, for each stage from the first after `dev`
to the one asked for, it picks one action:

| The stage holds | Action |
| --- | --- |
| This tag | `done`, or `check` when a store still had it |
| A higher tag, and isn't the stage asked for, or `--forward-only` | `leave` |
| Anything else, or a higher tag on the stage asked for (a roll back) | `deploy` |

Last, **the release-branch lock**: with a branch open on `origin`, a tag that
isn't on its own commits is refused when a step would `deploy` it to a stage it
has never been in, or at all for a candidate. `release.yml`'s own promotion of a
branch's tag passes. A candidate tagged on `main` just before a branch opened is
refused there until the branch closes. `promote.yml` checks out `main` with
every branch, and the branch's head is fetched when it is newer than that.

`apply`, stage by stage, skipping `leave`:

1. `deploy.py`'s `deploy(stage, built)`, unless `done`: everything that can
   refuse. It returns `live` or `submitted`.
2. Record the deployment. A `check` that is still `submitted` records nothing.
3. Move the Release forward to the stage's state: a pre-release at `staging`,
   `beta` and a `prod` a store still has, published at `prod`, marked latest
   when nothing higher is published.
4. `point(stage, built)`, unless the store has it or a higher tag holds the
   pointers.

**Who holds the pointers.** A higher published release, at every stage, so a
hotfix to an older release moves nothing. Before `prod`, also a higher tag ever
promoted to that stage, so a roll back moves nothing back.

A step that fails stops the run with a refusal whose `Did:` says what was done.
Every step skips what is done, so the same promotion is run again.

`--only` does one stage's part, and refuses while an earlier one it would bring
along isn't done: `promote.yml` runs a job a stage. `--plan` prints `tag=` and
`stages=` (a JSON list) for that workflow's matrix, and for a component that
isn't the root `prefix=`, what goes before a stage in its GitHub environment.

## deploy.py

The one file a repo edits. `Hooks` has `deploy(stage, built)`,
`point(stage, built)` and `dev(dist)`; `built` is `promote.py`'s `Built` (tag,
component, version, candidate, revision, commit, build code, artifacts, `files()`,
`bytes(name)`). Every method skips what is done.

On npm, PyPI and VS Code only `prod` publishes `X.Y.Z`: at `beta`, `deploy()`
publishes a candidate and does nothing for a release. At `prod`, npm's
`point()` also moves the `beta` dist-tag up to the release, never down.

A promotion ships what the tag built, unchanged, with one exception a static
site's `deploy(stage, built)` makes: it writes `build.environment` into
`health.json` and renders `health.html` from that again, the only two files a
promotion may rewrite.

`deploy.py dev` sees the repo as the component `--component` or
`BUILD_COMPONENT` names, which `dev.yml` sets with several, so `dev()` reads
`self.repo.name`.

The template is the CLI case, and refuses until its `CLI` is set, since a
deployment records that a stage has the tag. It writes Homebrew formulae and
Scoop manifests and pushes them with git (`TAP_TOKEN`, a GitHub App's token):

- `foo-beta` and `foo` in the main tap and bucket, downloading the Release's
  own assets
- `foo-dev`, `foo-test` and `foo-staging` in the non-prod tap, downloading
  copies under `files/<formula>/<version>/`, since a draft's assets can't be
  downloaded. Only the newest copy stays in the tree. Cutting the tap's
  history back is the adopting repo's, and isn't built
- Archives are named `<name>-<version>-<system>-<arch>.tar.gz` or `.zip`, with
  `darwin`, `linux` or `windows`, and `amd64` or `arm64`
- A `+N` keeps the version and raises the formula's `revision`. A Scoop
  manifest has no revision, so it offers no upgrade from the earlier build
- The non-prod side is the tap alone: Windows gets no `foo-test` until a CLI
  needs a non-prod bucket (`scoop-bucket-nonprod`)
- `deploy()` moves nothing here, but refuses on archive names `point()` can't
  use, a missing token or a tap it can't reach, before anything is published
- It writes `github.com` URLs: the CLI case isn't for GitHub Enterprise

## promote.yml

Inputs `tag` (default `latest`), `stage`, `dry_run` (default `true`) and
`forward_only` (default `false`). Dispatched on `main`, never cancelled. GitHub
keeps one waiting run in a group, so a third cancels the one waiting; a dry run
has a group of its own. The workflow's group is `promote` for a root tag. A
component's tag, which has a `/`, gets a group per tag, so the promotions that
a cut of several starts never cancel each other; each `promote` job then waits
in `promote-of-<component>-`, one stage of a component at a time. That group has
`queue: max`: with GitHub's default of one waiting job, one promotion's next
stage would cancel another's. Two promotions of one component can then take
turns by stage.

- **`plan`** runs the dry run, or `--plan`. It needs `contents: write`: only
  someone who can write is listed a draft
- **`promote`** is one job a stage, `max-parallel: 1`, each in the stage's
  GitHub environment, which holds that stage's secrets. It needs `contents:
  write` and `deployments: write`, and runs `--only` its stage

An `environment:` on a job records a deployment of its own, task `deploy`,
which the `task=promote` filter passes over.

## Summaries

`Summary` is an ordered list of labels and values. It prints as plain text,
and where `GITHUB_STEP_SUMMARY` is set it writes the same as Markdown, with
links. A refusal prints on stderr, the rest on stdout. The commands it prints
are `gh workflow run` under Actions and `python3 <path>` elsewhere, the path
being the one the script was run as (`scripts/cut.py` in a repo), with
`--date` when it was given. In Markdown, values are escaped, and lines under a
label and commands to copy are fenced.

A dry run, of every script: the title starts `Would`, `Would:` replaces
`Did:`, and `Next:` is the command that does it.

```text
Would cut v0.2.1-rc.1
Asked: type=rc level=patch at=main (0a1b2c3)
Would: fold 2 fragments into [v0.2.1], commit "cut v0.2.1-rc.1", tag v0.2.1-rc.1, push both
Files: version.txt, CHANGELOG.md, .changelog/a.txt (removed), .changelog/b.txt (removed)
Commits: 2 since v0.2.0
  0a1b2c3 Fix the import
  abc1234 Add the export
Build: 0.2.1-rc.1+(the new commit) (146300)
Not checked: ci.yml, or whether v0.2.0 was published. origin isn't on GitHub
Now: nothing has changed
Next: python3 scripts/cut.py --type rc --level patch
```

- **`Commits`** counts from the last published release. For a release it is
  `Untested`, and counts from the newest candidate for that version, where
  there is one: what would ship with no candidate
- **`Would` for a release** is `fold 0 fragments into [v0.2.1], commit "release
  v0.2.1", tag v0.2.1, commit "bump to v0.2.2", push all`; for a bump, `commit
  "bump to v0.3.0", push it`. With no `origin` it ends `push nothing`
- **`Not checked`** is there only when something wasn't. With nothing ever
  published it reads `ci.yml. …`
- **`Commits`** shows 20 lines, then how many more

The real run:

```text
Cut v0.2.1-rc.1
Asked: type=rc level=patch at=main (0a1b2c3)
Did: folded 2 fragments into [v0.2.1], committed def5678, tagged v0.2.1-rc.1, pushed both
Build: 0.2.1-rc.1+def5678 (146300)
Now: release.yml is building it, then it goes to test by itself
Next: gh workflow run promote.yml -f tag=v0.2.1-rc.1 -f stage=beta -f dry_run=false
```

- **`Now`** takes the stage from `auto`. With `null` it ends at "is building
  it", as for a candidate where `auto` is `prod`. With no `origin` it reads
  "nothing was pushed, so nothing is building it", and with one on disk
  "origin isn't on GitHub, so nothing is building it". A bump's says
  `release.yml` doesn't run
- **`Next`** promotes a candidate to the first stage it can reach past `auto`,
  or cuts the release when there is none, and promotes a release to `prod`,
  which brings the stages before it along
- **Without `.github/workflows/promote.yml`** (until `m3`, or a repo that
  hasn't copied it) nothing here builds or promotes. `Now` says the tag push
  starts the repo's own jobs, and `Next` cuts the release for a candidate, or
  publishes a release's draft (`gh release edit`)
- **A bump** is titled `Bumped to v0.3.0`, and its `Build` is what `dev.yml`
  makes of the commit: `0.3.0-dev+abc1234 (146300)`. Its `Next` is a candidate
  at `level=patch`

A refusal says which precondition, why it exists, and what ends it. `Prompt`
is there when an agent can do that, and `Next` when it is the Owner's call or
there is only a wait. A prompt that has an agent cut or promote past `test`
says it takes the Owner's word. Its prose is wrapped, and a command to copy is
kept whole.

```text
Refused to cut: release/v0.2 is open
Asked: type=rc level=patch at=main (11aa22b)
Why: a candidate from main wouldn't have the fix on release/v0.2
Did: nothing
Prompt:
  In lolay/foo, bring release/v0.2 back to main: merge main into it, resolve the
  conflicts, keep main's version.txt above the release, open its pull request
  labelled no-changelog and merge it once green. Then run
  gh workflow run branch.yml -f action=close -f dry_run=false
  and run the cut again:
  gh workflow run cut.yml -f type=rc -f level=patch -f dry_run=false
```

## test_flows.py

It builds each flow of
[flows.json](../personal-standards/standards/versioning-flows/flows.json) in a
scratch repo whose `origin` is a local bare repo, drives the scripts' classes
with a fake `GitHub`, and compares every commit with the flow. The picture
generator ignores the fields it adds: `before` on a flow (an older published
tag), and `test` on an event.

| In `test` | Means |
| --- | --- |
| `do` | How the commit is made: `seed` (written by hand, the flow's starting point), `merge`, `cut`, `tail` (the cut before it made this commit too), `merge_main` (`main` into the branch), `merge_back` (the squash to `main`), `close` |
| `cut` | The cut's `type`, `level` and `at` |
| `open` | The tag to open the lane's branch at, before the commit |
| `fragment` | The kind of changelog fragment the merge adds |
| `version`, `build_code`, `built_by` | After the commit: what `version.txt` holds, the build code, and who builds it (`dev`, `tag` or `debug`) |
| `section` | After a seed or a cut: the newest changelog section, whether it is dated, and the commits whose entries it has |
| `refuses` | A cut that must be refused at this point, and what its title must name |

1. **Fill** `main` with empty commits, through one `git fast-import`, until the
   first event's `build_code` comes out with no offset. The 1,465 it takes at
   most are well under a second.
2. **Make each commit** by its `do`. The SHAs in the file are made up: keep a
   map from each to the real one, and swap it into `reads` before comparing.
3. **Check** the event's `tag`, `reads`, `version`, `build_code` and `section`.
   The expected tag and string are the picture's own, so the two can't drift.
4. **Reach the event's `stages`.** A cut's tag goes through `release.py` and
   `promote.py` to the furthest one, and the Release's state and the
   deployments are checked. `rejected` is a `prod` that `deploy()` answers
   `submitted`, so the Release stays a pre-release. A seeded tag's state and
   deployments are set straight from its `stages`.
5. **At the end**, check every commit's build code again, with the branch gone,
   and that no release branch is left.

All five flows run. The fake's pull requests squash-merge in the bare repo, as
GitHub would. The fake is checked for the same public methods as `GitHub`, and `GitHub` is
tested with a stand-in for `run` that returns saved `gh api` output. The same
file tests what only a GitHub-side answer reaches: CI not green, a withdrawn
release, a push that fails after the draft is made.

## Readings of the standard

Where versioning.md is silent or reads two ways. Each can be changed here
without touching a tag already made.

| Where | Reading |
| --- | --- |
| "Pointers only move forward", and a hotfix to an older release gets "its own release and nothing else" | A higher published release holds every stage's pointers, `foo-test` included |
| A store can hold a build before `prod` too, as TestFlight's external review does | It is recorded `submitted` there, and the stage's pointers wait |
| "On any other" branch the next patch, where `version.txt` is higher at the commit it was opened at | The next patch: the branch is a line of the release behind it |
| A branch "with a published or submitted release still needs its merge back", and one with only a candidate | It closes once that candidate is released and in `prod`, or withdrawn |
| "One release in flight": which release, when an older one never reached `prod` | Any, until a higher release that holds it is in `prod` |
| `promote.yml` "moves only tags cut on the branch" | Tags on the branch's own commits. "Going back" is a stage the release has a recorded promotion to |
| Nothing says a branch can't open while a release is in flight elsewhere | It isn't opened: neither could move |
| Whether a repo with several components has one at its root too | It doesn't: the root `CHANGELOG.md` is the index |
| A shared change needs a fragment in every component that links it, and a PR with no user-visible change needs none | A change in a component's own folder needs one there too. The `no-changelog` label skips both |
| A promotion marks the newest release latest, and a repo has one "latest" | Newest among its own: the last component published holds GitHub's marker |
