# Handoff: the versioning standard in nowline and nowline-commercial

Set `versioning-orchid`, 4 of 5: ghx, then the passbroker pair, the triage
pair, the nowline pair and deskhound. This one waits on ghx, the pilot.

**Start when:** PR 9 (`feature/m7-dev-components`) of
[versioning-adoption.md](../versioning-adoption.md) has merged
here and the plugin has synced, ghx's adoption PR has merged, and so has every
fix here that ghx's report back marks as blocking. The prompt checks all three.

**Session:** title
`4 after 1 [deep]: Plan the versioning standard for nowline`, Opus
(`/model opus`) at high effort (`/effort high`), repos
`lolay/nowline-commercial` (primary), `lolay/nowline` and
`lolay/nowline-action`. The commercial repo is primary so the plan can name
what a public repo's plan shouldn't.

The two go together because the commercial dev sites install the open source
packages from the dist-tag the standard renames.

## Prompt

```text
Repos: lolay/nowline-commercial (primary), lolay/nowline, lolay/nowline-action
Model: claude-opus-5-6 (/model opus), effort high (/effort high)
Branch: work on your assigned branch (on a workstation, cut feature/versioning-standard off the default branch)
Queue: versioning-orchid 4 after 1 (lolay/ghx). Put "Queue: versioning-orchid 4" in your PR description.
Preflight: before anything else, check that `git remote get-url origin` is the primary repo and that you run the model above (on a runner, get_session with no id; elsewhere, your system prompt). If either is wrong, do no work and recover as session-handover.md "Header, preflight and model" says. Say in your first line the effort this wants, in case you aren't at it. Then check the work isn't done already: search the default branch and open PRs for "Queue: versioning-orchid 4"; if it is, say where in one line and stop. Then check the queue prerequisites, session-handover.md "Handing work to another session" "Order".

Plan the move of nowline (open source) and nowline-commercial to the current personal versioning standard (standards/versioning.md and the files it splits into): a labelled build string, a cut, a release built once at its tag, and promotion by stage. This is plan-sized: run personal-plan, topic versioning-adoption, as one run for the repos (an open core and its commercial half). Keep anything about the private repo out of the public repos' PRs and specs.

Kit check, before anything is written: find the personal-release skill's folder and confirm it has migrate.md with a "Report back" section, a cut script, a promote script, and workflow templates for cut.yml, release.yml, promote.yml and branch.yml. If any is missing, the kit hasn't reached this session (it lands with GaryRudolph/public's versioning-adoption plan, milestone m7). Say so in one line and stop. Build none of it here. Then read the report back in the description of ghx's merged adoption PR ("Queue: versioning-orchid 1"). If it marks a finding as blocking and the kit you have doesn't carry the fix, name the finding in one line and stop.

Read first: the standard, with its rows for an npm package, a VS Code extension, a CLI, a GitHub Action, a service, a web app and a Terraform root, and its Components section; migrate.md's sections for a repo on the previous standard and for one that derives a version from tags; then run the skill's release_facts.py in each repo. lolay/ghx made the move first: read its merged PR for what the kit needed.

lolay/nowline today (checked 2027-01-02 at f9010d5; the repo wins where it differs):
- One version for the whole repo, 0.17.3, written lock-step into every package.json under packages/ (the npm packages, cli, mcp, vscode-extension, nowline-action). There is no version.txt and no build number. A build reads `0.17.3+<sha>`.
- release.yml holds the whole flow in one file with two triggers. A dispatch with `level` cuts, with a GitHub App token. The v* tag push rebuilds and publishes everything at once: npm, the VS Code Marketplace and Open VSX, the MCP registry (publish-mcp.yml), the CLI binaries and Formula/nowline.rb in lolay/homebrew-tap (there is no Scoop manifest), and the action mirror.
- canary.yml publishes every push to main to npm as `0.0.0-dev.<time>.g<sha>` on the dist-tag `next`.
- build.yml is already a reusable build. Changelog fragments are in .changelog/ at the root and in packages/vscode-extension/.

lolay/nowline-action today (checked 2027-01-02 at 0663a07): a mirror. It holds action.yml and dist/, gets a "release vX.Y.Z" commit and tag from nowline's release, and moves v0 only. There is no v0.17.

lolay/nowline-commercial today (checked 2027-01-02 at 70ecda7):
- Components with a version.txt: api (0.8.1), web/free and web/pro (0.11.0 each), site (0.4.2). infra has none: its version is the latest infra/v* tag. Tags are api/v*, site/v*, infra/v* and app/v*, the last from before web split into free and pro. No web/free/ or web/pro/ tag exists yet.
- release.yml is the cut: a dispatch with component, level and dry_run (default true), a GitHub App token, one component per run.
- Each component has <component>-deploy-dev.yml (a push to main), <component>-deploy-prod.yml (its tag, rebuilding in the prod project) and a shared <component>-deploy.yml. infra has plan, apply-dev, apply-prod and drift. changelog.yml asks for one fragment for a web/shared change.
- The dev sites float to the open source `next` dist-tag: a nightly run of web-free-deploy-dev.yml and web-pro-deploy-dev.yml calls `make init-dev`, and scripts/nowline-next.mjs moves every @nowline/* dependency to @next. The embed snippet uses jsDelivr's @next for a prerelease engine. web/specs/environments.md and web/specs/embed.md describe both.
- site-oss-released.yml runs nightly and on a repository_dispatch of type oss-released.
- Stages: dev and prod. Nothing checks that the dev deploy of a commit was green before a cut. The build code is the commit count, repo-wide, shown in /health.

Decided already, don't reopen:
- nowline stays one component: one version for the repo, everything built together. version.txt at the root holds the version main is working toward (0.17.4), and the cut writes the package.json files from it as the kit says.
- Nothing moves in nowline-commercial: the folders, a version per component and tags that carry the component's path all stay. New web tags are web/free/vX.Y.Z and web/pro/vX.Y.Z. app/v* stays as history.
- A cut can take several components at once (one commit, one tag each), so an engine bump across api, web/free and web/pro is one dispatch, not three.
- A shared-code change needs a changelog fragment in every component that links it, checked by CI: a web/shared change needs one in web/free and one in web/pro. The root CHANGELOG.md is an index.
- nowline's stages are dev, beta and prod. Its beta is an opt-in pointer per artifact: the `beta` dist-tag on npm, the pre-release channel of the VS Code listing (a candidate is published there as X.Y.<build code>, since the Marketplace takes no suffix), the nowline-beta formula, and the `beta` tag on the action. A dev build goes to the dist-tag `dev`. A pre-release never goes to `latest`. On npm and VS Code only the prod promotion publishes X.Y.Z: a release promoted to beta publishes nothing there, and prod moves the `beta` dist-tag up to it.
- The mirror gets its tags from nowline's promotion: the exact tag, and at prod both v0 and v0.17.
- nowline-commercial's stages are dev and prod for now. test (.works) and staging (.show) join when their server environments are stood up.
- A release is built once at its tag and promoted. For a service that is the image digest, from a registry every server environment can read. A static bundle is promotable only if it learns its servers at runtime; otherwise it is built once per server environment, from the tag, in the tag's run. Find which the web apps and the site are.
- A Terraform root is applied from main to dev and from the tag to every later stage.
- The build code is the commit count at the branch point with main times 100, plus commits on the branch since.

For the Owner, as the plan's open questions (personal-walk, one per turn):
1. The dev dist-tag. The standard says `dev`; nowline publishes `next`, and the commercial dev sites and the embed read it. a. Rename to `dev`: publish it, move nowline-next.mjs, `make init-dev`, the embed's tag and the two specs, then stop publishing `next` (recommended). b. Keep `next` as this product's name for it, and record the exception.
2. infra's version, the open decision on tag-derived repos. a. Give infra a version.txt with this work (recommended). b. Leave it in the tags and adopt only the workflow names.

Gotchas:
- The VS Code numbering in the standard was written from memory, not checked against the Marketplace's pre-release rules. Check the Marketplace and Open VSX docs before planning that step and bring a mismatch to the Owner.
- npm takes a version once. Pack the tarballs at the tag, keep them on the draft GitHub Release, and have the promotion publish those files. A candidate on the `beta` dist-tag is public and its version is used up.
- The oss-released dispatch to the commercial repo moves from the tag push to nowline's prod promotion.
- Workflow renames can break cloud identity conditions and GitHub environment rules that name a workflow file or a tag pattern. Find them under infra/ and change them in the same PR as the rename, applied to dev first.
- The MCP registry is published at the prod promotion only.
- Live checks 8 and 9 in migrate.md need a repo with several components, which ghx isn't. They are this run's, unless another repo's report back has answered them.

Rules for this work:
- Every step proves its workflow with a dry run. No step pushes a tag, cuts, promotes, deploys to prod or publishes to npm, the Marketplace, Open VSX or the MCP registry for real: the first real cut is the Owner's.
- No step creates secrets, GitHub Apps, GitHub environments or registry tokens. The plan lists what the Owner has to create, with exact names.

Report back to GaryRudolph/public:
- Judge the standard, the personal-release skill and the templates as you plan and as the run builds, and end with the report back that migrate.md "Report back" describes: a prompt the Owner starts in GaryRudolph/public to make the changes. Nothing in that repo is changed from here.
- Where the kit is wrong or silent for these repos, the step does the smallest thing that works here, and the finding goes in the report.
- The plan's last step writes the report, after the trial candidates. What planning itself shows goes in it too, and a finding that would hit the next repo is reported at once.
- GaryRudolph/public is public: describe the shape of a problem, and leave nowline-commercial's code, names and data out of the report.

Done when: the plan is approved, its last step is the report back, and its run has started, as personal-plan says.
```
