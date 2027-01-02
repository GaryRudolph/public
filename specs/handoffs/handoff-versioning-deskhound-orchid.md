# Handoff: the versioning standard in deskhound

Set `versioning-orchid`, 5 of 5: ghx, then the passbroker pair, the triage
pair, the nowline pair and deskhound. This one waits on ghx, the pilot.

**Start when:** all three hold. PR 9 (`feature/m7-dev-components`) of
[versioning-adoption.md](../versioning-adoption.md) has merged here and the
plugin has synced. ghx's adoption PR has merged, and so has every fix here that
its report back marks as blocking. And you want deskhound off
its run-number train: the tradeoffs doc's open decision h recommends doing
that at 1.0, with "keep the train until after launch" as the alternative.
Starting this session is that decision.

**Session:** title
`5 after 1 [deep]: Plan the versioning standard for deskhound`, Opus
(`/model opus`) at high effort (`/effort high`), repo `lolay/deskhound`.

## Prompt

```text
Repos: lolay/deskhound (primary)
Model: claude-opus-5-6 (/model opus), effort high (/effort high)
Branch: work on your assigned branch (on a workstation, cut feature/versioning-standard off the default branch)
Queue: versioning-orchid 5 after 1 (lolay/ghx). Put "Queue: versioning-orchid 5" in your PR description.
Preflight: before anything else, check that `git remote get-url origin` is the primary repo and that you run the model above (on a runner, get_session with no id; elsewhere, your system prompt). If either is wrong, do no work and recover as session-handover.md "Header, preflight and model" says. Say in your first line the effort this wants, in case you aren't at it. Then check the work isn't done already: search the default branch and open PRs for "Queue: versioning-orchid 5"; if it is, say where in one line and stop. Then check the queue prerequisites, session-handover.md "Handing work to another session" "Order".

Plan the move of this repo to the current personal versioning standard (standards/versioning.md and the files it splits into): a labelled build string, a cut, a release built once at its tag, and promotion by stage, for the app, the site and the model packs. This is plan-sized: run personal-plan, topic versioning-adoption. The Owner starting this session is the decision to adopt now, not after launch.

Kit check, before anything is written: find the personal-release skill's folder and confirm it has migrate.md with a "Report back" section, a cut script, a promote script, and workflow templates for cut.yml, release.yml, promote.yml and branch.yml. If any is missing, the kit hasn't reached this session (it lands with GaryRudolph/public's versioning-adoption plan, milestone m7). Say so in one line and stop. Build none of it here. Then read the report back in the description of ghx's merged adoption PR ("Queue: versioning-orchid 1"). If it marks a finding as blocking and the kit you have doesn't carry the fix, name the finding in one line and stop.

Read first: the standard, with its rows for an iOS and macOS app, a web app and a model pack, and its App flavors, Components and Model and data assets sections; migrate.md's sections for a repo whose build number is a CI run number and for an app that uploads on every merge; then run the skill's release_facts.py here.

Where this repo is today (checked 2027-01-02 at 114a9f1; the repo wins where it differs):
- The app's version is MAJOR.MINOR in apple/project.yml (MARKETING_VERSION "0.1", CURRENT_PROJECT_VERSION "100000"). CI overrides both: the patch is the run number and the build is 100000 plus the run number, so a build reads `0.1.96 (100096)`. No commit is embedded and the app shows no version in its UI.
- build.yml builds pull requests and is reusable. deploy.yml runs on every merge that touches apple/ and uploads the prod bundle to TestFlight. The App Store step is by hand. bump.yml (a dispatch with major or minor) has never run and makes no tag.
- There are no tags, no changelog and no release record.
- site/ has a static version 0.1.0 in package.json and reports version and commit in /health.json. site.yml checks pull requests. Confirm how it deploys today.
- The three Core ML embedding packs have no version. Each is identified by a hand-written signature string that the app checks by prefix. Apple assigns an integer per upload and per app record. A ledger in git records uploads. A pack is uploaded by hand, the same file to both records, because a conversion isn't byte-identical between runs. The sources are unpinned: models load with no revision, one download comes from a `main` branch with no checksum, and the Python dependencies are ranges.
- The repo calls .works a test environment, which matches the standard's `test` stage.
- screens.yml, screens-prune.yml, site-screens.yml and appstore-video.yml are not part of this.

Decided already, don't reopen:
- The app, the site and each model pack are components: each has its own version.txt, changelog and tags, and a tag carries the component's path.
- The app: dev.yml builds the Dev flavor on every merge and uploads it to the Dev record. Nothing for the Prod record is uploaded on a merge. A cut makes each Prod candidate, release.yml builds it once from its tag, and promote.yml delivers it: beta uploads the Beta flavor, prod submits the Prod upload. An App Review rejection is a release branch and a cut with level=build (vX.Y.Z+2), allowed and never required.
- The build code is the commit count at the branch point with main times 100, plus commits on the branch since, plus build-offset.txt. Set the offset so the first new build is above the highest build number the store records already hold (100000 plus the last run number).
- The full build string (version, label, commit, build code) is shown in the app's About and in the site's /health.json.
- A flavor's bundle ID is its server environment's domain reversed. architecture.md "Environment Domains" wins over the versioning standard. Check the project against the standard's flavor table.
- A model pack is cut as a release, with no candidates, and tagged models/<pack>/vX.Y.Z. Its major is the contract: the integer suffix of the hosted pack id, which changes when data built with the pack stops being valid. A breaking model ships as a new pack id beside the old one, so an installed app never downloads a model it wasn't built for. Minor is a compatible change in behavior; patch is a repackaging of the same weights.
- A pack's archive and a manifest (sha256, size, and provenance: upstream repo, pinned revision, upstream checksum, converter commit, tool lock) go on the tag's GitHub Release. That is the only copy, since the tag can't reproduce the file. Promotion uploads that exact file to the Dev record, then to the Prod record.
- Pin the sources: a revision for every model, a checksum for every download, a lock for the Python tools.
- CI fixture files replaced in place under a fixed tag get a committed manifest with a sha256 per file.

For the Owner, as the plan's open questions (personal-walk, one per turn):
1. The stage list. Only dev and prod are required. Propose one from what the repo has (a .works environment makes `test`; a Beta flavor on the prod servers makes `beta`) and ask.
2. The first version. The train is at 0.1.<run>. a. Set the app's version.txt to the version it is working toward, 1.0.0 if this lands at launch (recommended). b. Continue from 0.2.0.
3. The first version of each model pack and the pack ids. The recommended start is v1.0.0 with ids ending -v1, one contract per signature a pack has now. Say what an installed app does when the ids change, and ask.

Gotchas:
- The signature is checked by prefix and Apple serves one live version of a pack to every installed app. Until pack ids carry the contract, a new model uploaded to the Prod record reaches every installed version and each rebuilds its index. Order the steps so ids change before any new model is uploaded.
- The standard has a pack that fails in test cut again from main as +2. cut.py refuses that today, because release.json can't say that a component is a pack. This is the first repo with one: report it as soon as the plan reaches it, and plan the packs' second cut on the fix.
- Live checks 8 and 9 in migrate.md need a repo with several components, which ghx isn't. They are this run's, unless another repo's report back has answered them.
- A TestFlight build expires after 90 days; a tag older than that is cut again.
- This clone may be shallow, which makes the commit count wrong: fetch full history before computing a build code or the offset.

Rules for this work:
- Every step proves its workflow with a dry run. No step pushes a tag, cuts, promotes, uploads to TestFlight or App Store Connect, or uploads a pack for real: the first real cut is the Owner's.
- No step creates secrets, GitHub Apps, GitHub environments, app records or pack ids. The plan lists what the Owner has to create, with exact names.

Report back to GaryRudolph/public:
- Judge the standard, the personal-release skill and the templates as you plan and as the run builds, and end with the report back that migrate.md "Report back" describes: a prompt the Owner starts in GaryRudolph/public to make the changes. Nothing in that repo is changed from here.
- Where the kit is wrong or silent for this repo, the step does the smallest thing that works here, and the finding goes in the report.
- The plan's last step writes the report, after the trial candidates. What planning itself shows goes in it too, and a finding that would hit the next repo is reported at once.
- GaryRudolph/public is public: describe the shape of a problem, and leave this repo's code, names and data out of the report.

Done when: the plan is approved, its last step is the report back, and its run has started, as personal-plan says.
```
