# Handoff: the versioning standard in triage and triage-action

Set `versioning-orchid`, 3 of 5: ghx, then the passbroker pair, the triage
pair, the nowline pair and deskhound. This one waits on ghx, the pilot.

**Start when:** PR 9 (`feature/m7-dev-components`) of
[versioning-adoption.md](../versioning-adoption.md) has merged
here and the plugin has synced, ghx's adoption PR has merged, and so has every
fix here that ghx's report back marks as blocking. The prompt checks all three.

**Session:** title
`3 after 1 [deep]: Plan the versioning standard for triage`, Opus
(`/model opus`) at high effort (`/effort high`), repos `lolay/triage`
(primary) and `lolay/triage-action`.

## Prompt

```text
Repos: lolay/triage (primary), lolay/triage-action
Model: claude-opus-5-6 (/model opus), effort high (/effort high)
Branch: work on your assigned branch (on a workstation, cut feature/versioning-standard off the default branch)
Queue: versioning-orchid 3 after 1 (lolay/ghx). Put "Queue: versioning-orchid 3" in your PR description.
Preflight: before anything else, check that `git remote get-url origin` is the primary repo and that you run the model above (on a runner, get_session with no id; elsewhere, your system prompt). If either is wrong, do no work and recover as session-handover.md "Header, preflight and model" says. Say in your first line the effort this wants, in case you aren't at it. Then check the work isn't done already: search the default branch and open PRs for "Queue: versioning-orchid 3"; if it is, say where in one line and stop. Then check the queue prerequisites, session-handover.md "Handing work to another session" "Order".

Plan the move of triage and its action to the current personal versioning standard (standards/versioning.md and the files it splits into): a labelled build string, a cut, a release built once at its tag, and promotion by stage. Two repos and a changed release pipeline make this plan-sized: run personal-plan, topic versioning-adoption, as one run for both repos.

Kit check, before anything is written: find the personal-release skill's folder and confirm it has migrate.md with a "Report back" section, a cut script, a promote script, and workflow templates for cut.yml, release.yml, promote.yml and branch.yml. If any is missing, the kit hasn't reached this session (it lands with GaryRudolph/public's versioning-adoption plan, milestone m7). Say so in one line and stop. Build none of it here. Then read the report back in the description of ghx's merged adoption PR ("Queue: versioning-orchid 1"). If it marks a finding as blocking and the kit you have doesn't carry the fix, name the finding in one line and stop.

Read first: the standard, with its rows and rules for a CLI and for a GitHub Action; migrate.md's section for a repo that derives its version from tags; then run the skill's release_facts.py in each repo. lolay/ghx made the move first: read its merged PR for what the kit needed in a Go CLI.

lolay/triage today (checked 2027-01-02 at a0ed4fc; the repo wins where it differs):
- There is no version.txt. The version is the latest tag (v0.5.0), read with git describe, and a build has no build number.
- release.yml holds the whole flow in one file with two triggers. A dispatch with `level` runs the "bump + tag" job. The tag push runs "goreleaser release", which publishes at once, and "promote floating tags", which moves v0 and v0.5 on this repo.
- Tags are lightweight. CHANGELOG.md has a hand-edited Unreleased section.
- The CLI is in lolay/homebrew-tap (Formula/triage.rb) and lolay/scoop-bucket (bucket/triage.json).

lolay/triage-action today (checked 2027-01-02 at 461b3a6):
- VERSION holds 0.5.0. It is the action's version and also the CLI version install.sh installs when the `version` input is empty, so the two are lock-step.
- release.yml runs after ci on main, on a dispatch and on a tag push. When VERSION has changed it tags vX.Y.Z and moves v0 and v0.5.

Both repos carry the same agent-*, copilot-* and renovate workflows. They are not part of this.

What the standard asks of triage: a version.txt holding the version main is working toward (0.5.1); the labelled build string and the build code in `triage --version`; one trigger per file (ci.yml, build.yml, dev.yml, cut.yml, release.yml, promote.yml, branch.yml); a release built once at its tag onto a draft GitHub Release; promotion to beta (triage-beta in the tap and bucket) and to prod (triage); annotated tags pushed by a GitHub App token; changelog fragments in .changelog/.

What it asks of an action repo: the artifact is the tag. A candidate is an exact tag (vX.Y.Z-rc.N). Its beta is the `beta` tag, moved by a promotion to beta. The release is vX.Y.Z, and the prod promotion is what moves v0 and v0.5, so nobody on @v0 gets it early. A release of an action is always a new version, never a +N re-cut, because the tag was public the moment it was pushed.

Decided already, don't reopen:
- Stages here are dev, beta and prod. No test or staging: triage talks to no servers of ours, so it also gets no non-prod tap.
- The main tap and bucket carry only triage-beta and triage.
- A release tag's GitHub Release is a draft until it is promoted: a pre-release at beta, published at prod.
- The build code is the commit count at the branch point with main times 100, plus the commits on the branch since.

For the Owner, as the plan's open questions (personal-walk, one per turn):
1. This is the open decision on tag-derived repos: a. Move triage to version.txt now, with this work (recommended: it is the "next time it is touched" the tradeoffs doc names). b. Leave the version in the tags and adopt only the workflow split.
2. The action's version. Today VERSION ties it to the CLI. a. Keep them lock-step: triage's prod promotion is what releases the action, by updating the pin, tagging triage-action at the same version and moving its v0 and v0.5 (recommended: it is today's behavior without the hand edit; the cost is that an action-only fix needs a CLI patch release, as it does now). b. Give the action its own version.txt and cut, and keep the CLI pin in a separate file.
3. triage's own rolling tags. The promote job moves v0 and v0.5 on the CLI repo. Find what reads them first (triage-action installs an exact version). a. Keep moving them at the prod promotion (recommended if anything pins them). b. Stop, and say in the changelog that they are frozen.

Rules for this work:
- Every step proves its workflow with a dry run. No step pushes a tag, moves a rolling tag, cuts, promotes or publishes for real: the first real cut is the Owner's.
- No step creates secrets, GitHub Apps or GitHub environments, or pushes to the tap or bucket. The plan lists what the Owner has to create, with exact names.

Report back to GaryRudolph/public:
- Judge the standard, the personal-release skill and the templates as you plan and as the run builds, and end with the report back that migrate.md "Report back" describes: a prompt the Owner starts in GaryRudolph/public to make the changes. Nothing in that repo is changed from here.
- Where the kit is wrong or silent for these repos, the step does the smallest thing that works here, and the finding goes in the report.
- The plan's last step writes the report, after the trial candidates. What planning itself shows goes in it too, and a finding that would hit the next repo is reported at once.

Done when: the plan is approved, its last step is the report back, and its run has started, as personal-plan says.
```
