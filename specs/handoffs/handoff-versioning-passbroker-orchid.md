# Handoff: the versioning standard in passbroker and passbroker-commercial

Set `versioning-orchid`, 2 of 5: ghx, then the passbroker pair, the triage
pair, the nowline pair and deskhound. This one waits on ghx, the pilot.

**Start when:** PR 9 (`feature/m7-dev-components`) of
[versioning-adoption.md](../versioning-adoption.md) has merged
here and the plugin has synced, ghx's adoption PR has merged, and so has every
fix here that ghx's report back marks as blocking. The prompt checks all three.

**Session:** title
`2 after 1 [deep]: Plan the versioning standard for passbroker`, Opus
(`/model opus`) at high effort (`/effort high`), repos
`lolay/passbroker-commercial` (primary) and `lolay/passbroker`. The commercial
repo is primary so the plan can name what a public repo's plan shouldn't.

## Prompt

```text
Repos: lolay/passbroker-commercial (primary), lolay/passbroker
Model: claude-opus-5-6 (/model opus), effort high (/effort high)
Branch: work on your assigned branch (on a workstation, cut feature/versioning-standard off the default branch)
Queue: versioning-orchid 2 after 1 (lolay/ghx). Put "Queue: versioning-orchid 2" in your PR description.
Preflight: before anything else, check that `git remote get-url origin` is the primary repo and that you run the model above (on a runner, get_session with no id; elsewhere, your system prompt). If either is wrong, do no work and recover as session-handover.md "Header, preflight and model" says. Say in your first line the effort this wants, in case you aren't at it. Then check the work isn't done already: search the default branch and open PRs for "Queue: versioning-orchid 2"; if it is, say where in one line and stop. Then check the queue prerequisites, session-handover.md "Handing work to another session" "Order".

Plan the move of both passbroker repos to the current personal versioning standard (standards/versioning.md and the files it splits into): a labelled build string, a cut, a release built once at its tag, and promotion by stage. This is plan-sized: run personal-plan, topic versioning-adoption, as one run for both repos (an open core and its OSS half). Keep anything about the private repo out of the public repo's PRs and specs.

Kit check, before anything is written: find the personal-release skill's folder and confirm it has migrate.md with a "Report back" section, a cut script, a promote script, and workflow templates for cut.yml, release.yml, promote.yml and branch.yml. If any is missing, the kit hasn't reached this session (it lands with GaryRudolph/public's versioning-adoption plan, milestone m7). Say so in one line and stop. Build none of it here. Then read the report back in the description of ghx's merged adoption PR ("Queue: versioning-orchid 1"). If it marks a finding as blocking and the kit you have doesn't carry the fix, name the finding in one line and stop.

Read first: the standard; migrate.md's sections for a repo on the previous standard (passbroker), for a repo with no releases yet, and for an app that uploads every flavor on every merge (passbroker-commercial); then run the skill's release_facts.py in each repo. lolay/ghx made the same move first: read its merged PR for what the kit needed in a Go CLI.

lolay/passbroker today (checked 2027-01-02 at e703eb9; the repo wins where it differs):
- One version for the repo (the cli/ and api/ folders): version.txt holds 0.2.0, the last release. Changelog fragments are already in .changelog/.
- release.yml is the cut: a dispatch with `level`, pushed with the secret RELEASE_TAG_PAT.
- publish.yml runs on a vX.Y.Z tag: goreleaser publishes the GitHub Release, an "is this the newest version?" step gates the tap and bucket, Formula/passbroker.rb and bucket/passbroker.json are pushed, and brew and scoop install checks run last.

What changes there: the same as ghx. version.txt becomes the working target (0.2.1). release.yml becomes cut.yml. publish.yml splits into release.yml (build once at the tag, a draft GitHub Release) and promote.yml (beta: passbroker-beta; prod: passbroker). build.yml, dev.yml and branch.yml are added. The tag is pushed by a GitHub App token, not a PAT. The newest-version gate goes: promotion only raises. The install checks stay, after each promotion.

lolay/passbroker-commercial today (checked 2027-01-02 at ebd7af0):
- Components with a version.txt and their own .changelog/: api/rest, web/app, site, apple, android. Every version.txt reads 0.0.0 and the repo has no tags: nothing has been cut.
- release.yml is the cut: a dispatch with component, level and dry_run (default true), pushed with a GitHub App token.
- deploy.yml is a reusable deploy. deploy-api-rest.yml, deploy-web-app.yml and deploy-site.yml each run on a push to main (dev) and on their component's tag (prod), and rebuild for prod.
- upload-apple.yml and upload-android.yml run on every merge that touches the app and upload the Dev, Beta and Prod flavors to TestFlight and Play's internal track. A tag triggers nothing. Store submission is by hand. apple.yml and android.yml are the reusable builds.
- Flavors: Debug, Dev, Beta and Prod. Test is held for a .works environment that doesn't exist. The Beta app is its own app and talks to the prod servers.
- Server environments: dev and prod. The build code is the commit count, repo-wide.

Decided already, don't reopen:
- Stages here: dev, beta, prod. beta has no server environment of its own; it uses prod's. test (.works) and staging (.show) join the stage list when their server environments are stood up. Neither is built now.
- The Beta app carries what was promoted to beta, a candidate or a release, never main. dev.yml builds the Dev flavor on every merge. The other flavors are built once, from a release tag, by release.yml. promote.yml delivers them: beta uploads Beta; prod submits the Prod upload for review. No merge uploads Beta or Prod.
- An App Review rejection is a release branch and a cut with level=build (vX.Y.Z+2). That is allowed, never required: the next patch is always valid.
- A flavor's bundle ID is its server environment's domain reversed. architecture.md "Environment Domains" wins over the versioning standard. Check the project against the standard's flavor table and fix a mismatch before a store record depends on it.
- Each component has its own version, changelog and tags, and a tag carries the component's path. A shared-code change needs a fragment in every component that links it, checked by CI. The root CHANGELOG.md is an index.
- A cut can take several components at once: one commit, one tag each.
- The build code is the commit count at the branch point with main times 100, plus commits on the branch since. Check it against the highest build number each store record already holds; if it isn't above, add build-offset.txt.

For the Owner, as the plan's open questions (personal-walk, one per turn):
1. Component folder names. The rule: a kind with one member isn't nested (api/), and a kind with several is, each named for who it serves (api/public/, api/ops/). api/rest and web/app are each the only member of their kind, and tags and release branches will carry the path, so before the first tag is the cheap moment. a. Flatten them to api/ and web/ (recommended unless the roadmap names a second API or web app soon). b. Rename to api/public/ and web/app/ because an ops API or ops web app is coming. c. Leave them. Read specs/roadmap.md before you recommend.
2. The first version. Every version.txt reads 0.0.0. a. Set each to 0.1.0, the version main is working toward (recommended). b. Something else per component.
3. Only if the passbroker CLI has a default server of ours: the standard pencils in a non-prod tap and bucket (passbroker-dev, passbroker-test, passbroker-staging) for a CLI tied to a server environment, and no CLI uses one yet. Say what it would take and ask. Don't plan it in unasked.

Gotchas:
- Workflow renames can break cloud identity conditions and GitHub environment rules that name a workflow file or a tag pattern. Find them under infra/ and change them in the same PR as the rename, applied to dev first.
- Live checks 8 and 9 in migrate.md need a repo with several components, which ghx isn't. They are this run's, unless another repo's report back has answered them.
- If Android ships first here, its first hotfix checks live what Google's docs leave open (versioning-platforms.md, the bullet on an Android hotfix). Put the answer in the report back.
- Nothing has been cut here, so there is no release in flight and no tag history to keep.

Rules for this work:
- Every step proves its workflow with a dry run. No step pushes a tag, cuts, promotes, uploads to a store or publishes for real: the first real cut is the Owner's.
- No step creates secrets, GitHub Apps, GitHub environments or store records. The plan lists what the Owner has to create, with exact names.

Report back to GaryRudolph/public:
- Judge the standard, the personal-release skill and the templates as you plan and as the run builds, and end with the report back that migrate.md "Report back" describes: a prompt the Owner starts in GaryRudolph/public to make the changes. Nothing in that repo is changed from here.
- Where the kit is wrong or silent for these repos, the step does the smallest thing that works here, and the finding goes in the report.
- The plan's last step writes the report, after the trial candidates. What planning itself shows goes in it too, and a finding that would hit the next repo is reported at once.
- GaryRudolph/public is public and so is passbroker: describe the shape of a problem, and leave passbroker-commercial's code, names and data out of the report.

Done when: the plan is approved, its last step is the report back, and its run has started, as personal-plan says.
```
