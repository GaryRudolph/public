# Handoff: the versioning standard in ghx

Set `versioning-orchid`, 1 of 5: ghx, then the passbroker pair, the triage
pair, the nowline pair and deskhound. ghx goes first as the pilot: it is the
smallest repo and already on the old standard, so a fault in the kit is found
once, before four more repos copy it. The other four wait on it, and on the
fixes its report back calls blocking.

**Start when:** PR 9 (`feature/m7-dev-components`) of
[versioning-adoption.md](../versioning-adoption.md) has merged here and the
plugin has synced. The prompt checks for the kit and stops without it.

**After it:** the session ends with a report back, a prompt for a session on this
repo that makes the changes ghx showed it needs.

**Session:** title `1 [exec]: Move ghx to the versioning standard`, Sonnet
(`/model sonnet`) at high effort (`/effort high`), repo `lolay/ghx`.

## Prompt

```text
Repos: lolay/ghx (primary)
Model: claude-sonnet-5-6 (/model sonnet), effort high (/effort high)
Branch: work on your assigned branch (on a workstation, cut feature/versioning-standard off the default branch)
Queue: versioning-orchid 1. Put "Queue: versioning-orchid 1" in the description of the PR that finishes this work, and of no earlier one: four other repos wait on it.
Preflight: before anything else, check that `git remote get-url origin` is the primary repo and that you run the model above (on a runner, get_session with no id; elsewhere, your system prompt). If either is wrong, do no work and recover as session-handover.md "Header, preflight and model" says. Say in your first line the effort this wants, in case you aren't at it. Then check the work isn't done already: search the default branch and open PRs for "Queue: versioning-orchid 1"; if it is, say where in one line and stop.

Move this repo's versioning and release flow to the current personal standard (standards/versioning.md and the files it splits into): a labelled build string, a cut, a release built once at its tag, and promotion by stage.

Kit check, before any edit: find the personal-release skill's folder and confirm it has migrate.md with a "Report back" section, a cut script, a promote script, and workflow templates for cut.yml, release.yml, promote.yml and branch.yml. If any is missing, the kit hasn't reached this session (it lands with GaryRudolph/public's versioning-adoption plan, milestone m7). Say so in one line and stop. Build none of it here.

Read first: the standard; migrate.md's section for a repo on the previous standard; then run the skill's release_facts.py here.

Size it (plan-tagging.md "Driver fit"). I expect one PR, or two if the changelog move is split off. If it comes out bigger, say so and run personal-plan.

Where this repo is today (checked 2027-01-02 at d3d8bf6; the repo wins where it differs):
- version.txt holds 0.4.3, the last release (tag v0.4.3, annotated). `make build` stamps `0.4.3+<sha> (<commit count>)` into internal/buildinfo. Two binaries, ghx and ghb, share the one version.
- release.yml is the cut: a dispatch with `level` runs scripts/bump_version.py (the old template, copied unchanged), commits, tags and pushes with the secret RELEASE_TAG_PAT. `make bump` runs the same script.
- publish.yml runs on a vX.Y.Z tag: goreleaser builds and publishes the GitHub Release, then Formula/ghx.rb goes to lolay/homebrew-tap and bucket/ghx.json to lolay/scoop-bucket, all in one run.
- ci.yml runs on push and pull_request: `make ci` on Linux and macOS, build, vet and test on Windows, and a goreleaser check.
- CHANGELOG.md has a hand-edited Unreleased section. There is no .changelog/ folder.
- specs/releasing.md "Hotfixes" says a hotfix published from an older line moves the tap and the bucket back to it.

What changes:
1. version.txt becomes the version main is working toward: 0.4.4, set once by hand as migrate.md says. `ghx --version` and `ghb --version` carry the label (-debug, -dev, -rc.N, none for a release) and the new build code.
2. release.yml becomes cut.yml, from the kit's template. scripts/bump_version.py and `make bump` go, or `make bump` calls the kit's cut script.
3. publish.yml splits in two. release.yml runs on the tag: it runs the checks, builds once with goreleaser, and attaches the archives, checksums and manifest to a draft GitHub Release. promote.yml never builds: `beta` makes the Release a pre-release and points the ghx-beta formula and manifest at it; `prod` publishes it and points ghx at it. The formula and manifest steps keep reading checksums from the Release, as publish.yml's do now.
4. build.yml holds the build, called by ci.yml, dev.yml and release.yml. dev.yml runs on a merge to main: checks and a -dev build. There is nothing to deploy and no dev formula.
5. branch.yml opens and closes release branches. Rewrite specs/releasing.md for the new flow, its Hotfixes section included: a promotion only raises, so a hotfix on an older line never moves ghx or ghx-beta back.
6. The changelog moves to fragments in .changelog/. Today's Unreleased entries stay where they are: the first cut folds them in (setup.md "Adopt it in an existing repo").
7. The tag is pushed by a GitHub App token held in the `release` GitHub environment. RELEASE_TAG_PAT goes.
8. Update AGENTS.md (its rows for version.txt and bump_version.py), Makefile.md, the release section of CONTRIBUTING.md, and the README's install section (it gains ghx-beta).

Decided already, don't reopen:
- Stages here are dev, beta and prod at most. No test or staging: nothing of ours is deployed for ghx to talk to. For the same reason it gets no non-prod tap.
- The main tap and bucket carry only ghx-beta and ghx.
- A release tag's GitHub Release is a draft until it is promoted: a pre-release at beta, published at prod.
- The build code is the commit count at the branch point with main times 100, plus the commits on the branch since.

Ask the Owner, in chat, before building the promote step:
- Does ghx get a beta stage? a. Yes: ghx-beta in the tap and bucket (recommended: it is the only place a candidate can be tried before `brew upgrade` hands it to everyone). b. No: dev, then prod.

Live checks (migrate.md "The first repo"): this is the first repo, so they are yours, in the order that section gives. Write each answer in the PR.
- Before you copy anything: 1 and 6 yourself (1 makes a draft Release and deletes it, and pushes no tag). 7 needs a read-only token, so hand the Owner its commands.
- 2 to 5 need the templates on main and a trial candidate. Once the PR has merged, hand the Owner the commands in order, and read the results.
- 8 to 10 need several components, so a later repo makes them.

Rules for this work:
- Prove each workflow with its dry run. Don't push a tag, cut, promote or publish for real: the first real cut is the Owner's.
- Don't create secrets, GitHub Apps or GitHub environments, and don't push to the tap or the bucket. List what the Owner has to create, with exact names, in the PR description.

Report back to GaryRudolph/public:
- You are the first repo to use the kit, which has only ever run against fakes. Judge the standard, the personal-release skill and the templates as you go, and end with the report back that migrate.md "Report back" describes: a prompt the Owner starts in GaryRudolph/public to make the changes. Change nothing in that repo from here.
- Where migrate.md or a template is wrong or silent for a plain Go CLI, do the smallest thing that works here, and put it in the report.
- Mark what blocks the next repo: four others read this report before they start. Put it in the PR's description when the PR is merge-ready, and finish it once the trial candidate has run.

Done when: on the PR's head, actionlint passes on every workflow; `make build` then `bin/ghx --version` prints `0.4.4-debug+<sha> (<build code>)`; the cut script with type rc, level patch and a dry run prints the tag v0.4.4-rc.1 and the files it would write. You pushed no tag. The report back is in the PR's description. After the merge and the Owner's first candidate: the promote script's dry run on that candidate lists the stages in order and the formula and manifest it would write (it can't run sooner, since no older tag has a manifest), checks 1 to 7 have answers, and the finished report back is in the PR and in chat.
```
