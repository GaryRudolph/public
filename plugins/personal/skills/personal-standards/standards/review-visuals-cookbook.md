# Review: visuals cookbook

How to make and host the pictures a change needs, by named approach, so a repo picks one and says so instead of reinventing it. [review-visuals.md](review-visuals.md) holds the rules (what fits in a description, hosting by visibility, the combined image, the plan-time preview); this file holds the approaches and the recipes that follow them.

Contents:

- [Terms](#terms): visual evidence, after, before, comparison, proof, drift, mockup
- [Two audiences](#two-audiences): the Owner in the session, the reviewer on the PR
- [Choosing an approach](#choosing-an-approach): five questions and the table they lead to
- [Approaches](#approaches): session page, branch pair, review ref, preview site, central review site, proof page, committed snapshots
- [Rendering recipes](#rendering-recipes): web, macOS, iOS, Android, CLI, diagrams, video
- [Composing](#composing): the comparison image and the proof image
- [Practices](#practices): what makes evidence trustworthy
- [Applying one to a repo](#applying-one-to-a-repo): the `Approach` field in `## Review surfaces`

## Terms

**Visual evidence** is the visual kind of a PR's [Evidence](review.md#evidence): pictures of what the change draws, made from the real code. Each item has an **after** and, when the base can draw it, a **before**:

| Term | Has | When |
| --- | --- | --- |
| **Comparison** | before and after, one combined image | The base draws the same thing: a changed screen, diagram or render |
| **Proof** | after only, labelled `After` | Nothing to compare: a new screen, a base that can't render it (the harness isn't there yet), a behaviour shown by a flow |
| **Drift** | before and after, found by a diff nobody asked for | CI compared base and head and a scene changed that the change didn't mean to touch. A finding, not evidence |
| **Mockup** | a drawing of an after, labelled `After (mockup)` | Plan time only ([Plan-time preview](review-visuals.md#plan-time-preview)); never shown as the result |

Write the producing code once: it always makes the after, makes the before when the base can, and emits a comparison or a proof by what it got. A missing before is a proof, not a failure, unless the surface says the base must render.

The names follow prior art: approval testing's *received* and *approved*, visual-regression tools' *baseline* and *change*, and the *proof* of agerpoint's mobile-proof skill. Baseline here is always the PR's base commit, rendered in the same run, never an image stored from an earlier run.

## Two audiences

Evidence has two readers, and the cheap place for one is wrong for the other:

| Audience | When | Where | Why |
| --- | --- | --- | --- |
| The Owner, in the session | While the work is happening: a plan's mockup, a check mid-change, the result before the PR | [Session page](#session-page) | No commit, no CI, no cleanup. Private until shared. Seen in the Claude app at once |
| The reviewer, on the PR | Once the PR opens | The repo's PR approach: [branch pair](#branch-pair), [review ref](#review-ref), [preview site](#preview-site) or [proof page](#proof-page) | Tied to the commit, opens for anyone with repo access, outlives the session |

Show the Owner in the session first; the PR gets the same images copied to its approach, or re-rendered there when CI renders. A session page is never the PR's only evidence: a reviewer outside the Owner's Claude organization can't open it, and it isn't tied to a commit.

## Choosing an approach

Answer these in order:

1. **Who can render it?** The agent's session (web pages, CLI output, diagrams, anything that runs on Linux), or only CI (macOS, iOS, anything needing Xcode or a GUI session the cloud lacks).
2. **Is the repo private?** `gh api repos/<owner>/<repo> --jq .private`. Without GitHub Enterprise Cloud, a Pages site built from a private repo is **public**, so a private repo never uses a preview site; its gallery goes on the organization's [central review site](#central-review-site).
3. **Is anything shown from outside the repo's fixtures?** Customer data, personal photos, production, someone else's app: then no approach applies; re-render from fixtures ([review-visuals.md](review-visuals.md#visual-changes) hosting table).
4. **How many items?** A few pairs fit in the description. A catalog (every screen, every fixture) needs a gallery or a comment listing changed items first.
5. **Look or behaviour?** A look is a still. Behaviour (a flow, an animation, acceptance criteria) is a contact sheet or a short clip ([media.md](media.md)).

| Renders | Repo | Items | PR approach |
| --- | --- | --- | --- |
| Agent | Any | A few | [Branch pair](#branch-pair) |
| CI | Private | Any | [Review ref](#review-ref) |
| CI | Public, fixtures only | A catalog, with history wanted | [Preview site](#preview-site) |
| CI | Private | A catalog, with history wanted | [Central review site](#central-review-site), plus the key pair by review ref |
| CI | Any | Behaviour, not a look | [Proof page](#proof-page), plus one still embedded by branch pair or review ref |
| Tests already snapshot it | Any | Any | [Committed snapshots](#committed-snapshots), plus the key comparison embedded |

The session page comes before any of these, whatever the row.

## Approaches

### Session page

Show the Owner during the session, before anything is committed.

- **One still or clip:** `SendUserFile`, sized per [media.md](media.md) "Stills" and "Video".
- **Several items:** one Artifact page, the combined images as supporting files, comparisons first, each with its alt text as a caption. Private until the Owner shares it.
- **A mockup at plan time:** a design canvas (Claude Design) suits it: it's a drawing, and the canvas makes it easy to adjust. Never use a canvas for evidence, which must be renders of the real code.
- **Then the PR:** copy the same files into the repo's PR approach (branch pair) or let CI re-render them (review ref, preview site). Don't link the session page from the PR as the evidence.
- **Not for:** anything [question 3](#choosing-an-approach) rules out. An Artifact is a host outside GitHub, so where an organization's rules limit what leaves it, those rules apply first.

### Branch pair

The agent renders, commits the images to the PR branch, and embeds them by SHA. The default for anything the agent can render. Full rules: [review-visuals.md](review-visuals.md#images-on-the-branch).

- **Where:** `specs/handoffs/<topic>-<word>-review/<name>.png`, in a commit of its own; embedded as `github.com/<owner>/<repo>/raw/<sha>/<path>` wrapped in a link to `blob/<sha>/<path>` (the GitHub iOS app's tap-through).
- **Cleanup:** the folder comes out before the PR is marked ready; the squash carries none of it, and the links keep working through `refs/pull/<n>/head`.
- **Costs:** nothing to build. Breaks if the image commit is rebased or amended over. Useless where the agent can't render.
- **In use:** nowline's `AGENTS.md` "Visual changes"; deskhound PR 43.

### Review ref

CI renders base and head, commits the comparisons and proofs to a ref of its own, and posts a sticky comment that embeds them by SHA. The approach for a private repo whose surface only CI can render.

- **Where:** a per-PR ref outside `refs/heads/`, such as `refs/review/pr-<n>`. Custom refs aren't fetched by a default clone, so no one's checkout carries every PR's images (the objection to a shared assets branch).
- **Append, never rewrite:** each run commits with the previous tip as parent, so every SHA a comment ever embedded stays reachable. Force-replacing the ref (as a Pages data branch may) lets old SHAs be garbage-collected and breaks the links.
- **The job:** render the base from `git archive <base>` (no branch switch) and the head in the same run on the same runner; diff; compose; commit with a scratch index (`GIT_INDEX_FILE=… git commit-tree`, nowline's `gallery.yml` shows the pattern); push the ref; create or edit one comment marked with an HTML comment (`<!-- review/<surface> -->`); post a `review/<surface>` commit status. Changed items first, unchanged items counted, not shown.
- **Trust:** a `pull_request` job from a fork gets a read-only token; in a private repo forks are rare, but if the job needs write access, split it as nowline does: render under `pull_request`, publish under `workflow_run` from the default branch, never running PR code with the write token.
- **Retention:** keep the ref after the PR closes so the merged PR's comment still renders; prune refs older than a set age only if the repo's size matters, and accept that their images go blank.
- **Check on first use:** that `raw/<sha>/<path>` serves a commit reachable only through a custom ref, and that `GITHUB_TOKEN` may push to `refs/review/*`. Neither is verified yet; the fallback is a `bot/review-pr-<n>` branch, which clones carry.
- **Costs:** a workflow, a compose script, a comment updater. A push with `GITHUB_TOKEN` starts no other workflow, which is what you want here.
- **In use:** none yet; deskhound's m3.s3 is the first candidate.

### Preview site

CI renders, a trusted workflow publishes a whole gallery to GitHub Pages, and a commit status links the PR's page.

- **Where:** a Pages site regenerated each publish from raw renders kept on an orphan data branch.
- **Gives:** every fixture, drift against `main`'s history, a page per PR and per main build.
- **Only for public repos** (question 2), or for an organization on Enterprise Cloud with private Pages.
- **Still embed:** the key comparison goes in the description by branch pair; the site holds the rest ([Visual changes](review-visuals.md#visual-changes)).
- **Costs:** the most to build: a render-collect step in CI, a `workflow_run` publisher that never runs PR code, a publish script that validates the artifact, Pages and a domain.
- **In use:** nowline's `gallery.yml` (`review.nowline.dev`, status `review/renders`).

### Central review site

One site per organization that gives every repo a URI space of its own, `/priv/<repo>/*` or `/pub/<repo>/*` by its visibility, to publish its visual evidence into however suits the repo. The site is the contract; what a repo puts in its space is a [strategy](#strategies-for-a-repos-space) the agent picks against the [goals](#goals-for-a-repos-space). Security is coarse on purpose: everyone who may see the organization's private repos sees every private repo's space, and `/pub/` is open to anyone. In exchange, adding a repo changes no infrastructure: no DNS record, no grant, no config. A public repo can keep its own [preview site](#preview-site) instead.

#### The site

What makes it one, whatever the cloud:

- **One host, two halves.** `review.<org dev domain>`, where `/priv/` is signed in at the edge with the organization's identity and granted to one group, and `/pub/` is open to anyone. A repo's GitHub visibility decides which half it publishes to. A static host with no sign-in (a bucket website, Firebase Hosting and its preview channels) can't be the site: it could only ever hold `/pub/`.
- **Navigable from the root.** `/` is a fixed page with two links, Public and Private, and names no repo, so it reveals nothing about private ones. `/pub/` and `/priv/` each list their repos, each linking to that repo's space, whose own `index.html` is its root. The landing page and the two listings belong to the site, not to any repo, and need no change when a repo starts publishing.
- **A URI space per repo:** `/priv/<repo>/*` or `/pub/<repo>/*`, the repo's to lay out. Everything shares one origin, so one repo's pages can read another's, and a public repo's page opened by a signed-in viewer can read `/priv/`. Only the organization's own same-repo builds publish, so that grants nothing a viewer doesn't already have, and is accepted. The site serves a Content Security Policy that allows only same-origin loads (`default-src 'self' 'unsafe-inline' data: blob:`), so a page can't send what it reads off the site by a request; a navigation could still carry it, which the same reasoning accepts.
- **The org's non-production domain,** never a product's production domain ([Environment Domains](architecture.md#environment-domains)): review pages are built from PR code.
- **Static only.** A repo publishes files: HTML, JS, JSON, images, video. The site serves them and runs nothing from any repo on the server, so a space can be as dynamic as the repo likes as long as it works in the browser and uses relative links, since it lives under `/priv/<repo>/` or `/pub/<repo>/`.
- **Writes by convention, enforced by visibility.** Any repo of the organization may write `/priv/`, from its own CI with a keyless identity pinned to the organization's numeric id; it writes under `<repo>/` by convention, not by a fence, so a repo's CI could overwrite another's space (accepted). Only public repos may write `/pub/`, enforced by the identity's visibility claim, so a private repo can't publish there by mistake. Fork builds get no identity.
- **Retention is the repo's.** Each repo that publishes also has a cleanup workflow in its own `.github/workflows/`: weekly by default, deleting builds older than a year by default, and rewriting the space's index so nothing links to a deleted build. A repo that keeps everything sets the age to `forever` or has no cleanup workflow, and says so in its `Review surfaces` entry.
- **Linked, not embedded.** GitHub's image proxy can't sign in, so nothing under `/priv/` renders in a PR description. The site is where the gallery link and the `review/<surface>` status point; the description's key pair still comes by [review ref](#review-ref) or [branch pair](#branch-pair).
- **Set up once per organization,** in its infrastructure repo ([infrastructure.md](infrastructure.md)). After that, a repo onboards by publishing.

#### Goals for a repo's space

Whatever strategy a repo uses, its space must let a reviewer:

1. **See one build, visual by visual, without running anything.** Open a PR's build and step through every visual (screen, diagram, render, clip) without cloning, building or launching the app. Changed visuals first, then new ones, then a count of the unchanged.
2. **Use it on a phone as well as a desktop browser.** Every page fits a phone's width, images scale down and never sideways-scroll, video plays inline ([media.md](media.md)), and comparisons pick side by side or stacked by the screen's shape.
3. **Compare any two builds and narrow to what changed.** A PR's build against its base, a push against the previous push, any two builds across PRs or commits: the view shows only the visuals that differ, each as a comparison (side by side, blink, slider or a pixel-difference overlay), and says what differs (`≈ 1,240 px changed`, `new`, `removed`).
4. **See what drew it, where that helps.** Beside each visual, the context a reviewer needs to judge it: the source text that drew it (nowline's `.nowline` beside each diagram), the scene and fixture, the device and appearance, the command that rendered it. A repo shows only what its reviewers use.
5. **Link straight to a build and to one visual.** Stable URLs a status, a comment or a chat message can point to: a build, a comparison of two builds, a single visual within one.

#### Strategies for a repo's space

| Strategy | Meets | Fits | Concrete example |
| --- | --- | --- | --- |
| **Build pages** (recommended) | All five | Most repos: a catalog of visuals that changes with the code | Below |
| **Build history with source** | All five, plus drift history per line | A repo whose visuals are drawn from source a reviewer reads (diagrams, documents, generated output) | Nowline's review gallery: lines for main and each PR, a baseline per build, the source beside each render with its own line diff, range compare between any two builds, blink, slider and pixel diff ([`specs/review-gallery.md`](https://github.com/lolay/nowline/blob/main/specs/review-gallery.md)) |
| **Proof pages** | 1, 2, 5; 3 only by opening two pages | Behaviour rather than a look: flows, acceptance criteria, animations | A page per PR push with each step's screenshot, a short clip and a contact sheet, the criteria it checked ticked, as agerpoint's mobile-proof skill produces |
| **Snapshot index** | 1, 2, 5 | A handful of visuals that rarely change, where comparing builds isn't worth a viewer | One `index.html` per build with every image and its alt text, linked from the PR; the comparison stays in the PR description |

An agent picks the lightest strategy that meets the goals its reviewers need, says which in the repo's `Review surfaces` entry, and may combine them (build pages for screens, proof pages for flows).

##### Build pages

Every build is a folder of images and a manifest; one static viewer, shared by every build, reads the manifests and does the rest in the browser.

```text
<repo>/
  index.html            the viewer: builds list, one build, compare any two
  builds.json           every retained build, newest first: id, sha, line (main or pr-<n>), base, date, subject
  b/<sha>/manifest.json the build's visuals
  b/<sha>/<id>.png      one file per visual (or .mp4 and a contact sheet for a clip)
```

- **The manifest** lists each visual: a stable `id` (the scene, fixture or file it comes from), a title, the file, its size, a content hash, and optional context (`source` text, `fixture`, `appearance`, `command`). A build that renders the same visual as another gives it the same `id`.
- **The viewer** opens to the newest build of a line. A PR build compares with the main build at its base sha, or the newest retained ancestor of it; a later push in the same PR also offers "vs previous push". `?from=<sha>&to=<sha>` compares any two retained builds.
- **Narrowing is by hash first:** visuals whose hashes match are unchanged and drop out of the view without loading. Only those that differ load, and the viewer draws both to a canvas to count the changed pixels and offer the overlay. Hashes can differ by rendering noise, so the viewer, not the publisher, applies the surface's tolerance and masks.
- **URLs:** `/<repo>/#b=<sha>` for a build, `#from=<sha>&to=<sha>` for a comparison, `&v=<id>` for one visual. A fragment keeps the viewer one static file.
- **Publishing** uploads `b/<sha>/`, then rewrites `builds.json`, in that order, so the list never names a build that isn't there yet.
- **Mobile:** one column under 768 px wide, comparisons stacked or blinked, every visual a tap away from full size.
- **Concrete:** deskhound's screens. Each `make -C mac screenshots` run becomes `b/<sha>/` with one PNG per scene and appearance and `manifest.json` built from the harness's own (scene id, appearance, scale, fixture); a PR's build opens on the scenes that changed against main at its base.

#### On GCP

| Part | Choice |
| --- | --- |
| Storage | Two buckets, `<org>-review-priv` and `<org>-review-pub`: uniform bucket-level access, public access prevention on both (the public half is served by Cloud Run, never by a public bucket), a top-level prefix per repo by convention. No lifecycle rule: retention is each repo's cleanup workflow |
| Front door | One global external Application Load Balancer for `review.<org dev domain>` with a Google-managed certificate and one DNS record to its address, made once. The URL map sends `/priv/*` to the private backend and `/pub/*` and `/` to the public one, each a serverless NEG on a Cloud Run service, with a path-prefix rewrite that strips `/priv` and `/pub`, so both buckets hold the same `<repo>/…` layout |
| Serving | Two Cloud Run services, one per half, scaled to zero (a cold start of a few seconds is fine for review), ingress set to internal and Cloud Load Balancing so their `run.app` URLs are closed. Each mounts its bucket read-only as a Cloud Storage volume and serves it with a stock static server; Caddy's `file_server browse` with a phone-friendly template is the repo listing at each half's root. The public service's image also carries the fixed landing page served at `/`. Responses carry the CSP above, `X-Content-Type-Options: nosniff` and short cache headers. Neither service knows the list of repos |
| Sign-in | IAP on the private backend service at the load balancer, `roles/iap.httpsResourceAccessor` bound to the review group ([Ops Plane on IAP](gcp.md#ops-plane-on-iap) for the group and audit setup; IAP goes on the backend here, not on the Cloud Run service, since it can't be on both). The service skips the ops plane's IAP JWT check: its ingress admits only the load balancer, it serves files and grants no per-user authority, so IAP admitting the request is the whole decision |
| Writers | One workload identity provider pinned to the organization (`assertion.repository_owner_id == '<id>'`, [CI Identity](gcp.md#ci-identity)), mapping `attribute.repository_visibility`. The `/priv/` bucket grants `roles/storage.objectUser` to the provider's whole pool (`principalSet://…/*`); the `/pub/` bucket grants it only to `principalSet://…/attribute.repository_visibility/public`. Direct federation, no service account, nothing per repo. Not a shared key per site handed to each repo: federation needs no secret to distribute, rotate or leak, and a shared public key given to a private repo by mistake couldn't stop it publishing |
| Publishing | The repo's own CI picks the bucket from `github.event.repository.private`, uploads with `gcloud storage rsync --recursive <build>/ gs://<bucket>/<repo>/b/<sha>/`, rewrites its index, then posts the `review/<surface>` status linking `https://review.<org dev domain>/<priv or pub>/<repo>/#b=<sha>`. A repo that takes fork PRs keeps nowline's split: render under `pull_request`, publish under `workflow_run` from the default branch |
| Cleanup | A weekly `schedule` workflow in the repo with the same identity: reads its index, deletes `gs://<bucket>/<repo>/b/<sha>/` for builds older than its `MAX_AGE` (default `365d`; `forever` skips the deletes), and rewrites the index without them. It never touches another repo's prefix |
| Cost | The load balancer's forwarding rule, a fixed monthly fee (about $18 at list price), plus storage and Cloud Run requests, which are nothing while idle |

**Zero-cost variant.** To pay nothing while idle, drop the load balancer and IAP: one Cloud Run service on one domain mapping (Preview, which is fine for review), allowing unauthenticated invocation, with two containers. oauth2-proxy in front does Google sign-in restricted to the organization's email domain and skips it for `^/$` and `^/pub/`; Caddy behind it serves both buckets by prefix. The cost moves to upkeep: an OAuth client and a cookie secret in Secret Manager, oauth2-proxy updates, access by domain rather than group (a group check needs Admin SDK delegation), no IAP audit logs, and a wrong skip route exposes `/priv/`. Prefer the load balancer unless idle cost matters more than that upkeep.

Nowline's gallery is the prior art for build history with source. It would move here with three changes: its history under `nowline/_data/` instead of the `gallery-data` branch, its site under `/pub/nowline/` with relative links instead of a Pages root, and retention by its own cleanup workflow instead of `publish.mjs` pruning, if it ever moves at all.

### Proof page

CI runs a flow and uploads an evidence page (screenshots per step, a clip, a contact sheet, the criteria it checked) as a workflow artifact; a sticky comment links it.

- **For behaviour:** acceptance criteria replayed in a simulator or emulator, an animation, a multi-step flow.
- **Artifacts can't be embedded** (they need a sign-in GitHub's image proxy doesn't have) and they expire, so embed one proof still or contact sheet by branch pair or review ref, and link the page for the rest.
- **In use:** agerpoint's `agerpoint-mobile-proof` skill (`proof/sc-<id>/`, `make proof`, `proof.yml`).

### Committed snapshots

Snapshot tests keep reference images in the tree; a change updates them and Files changed shows GitHub's image diff (2-up, swipe, onion skin), which works on a private repo.

- **For:** components already under snapshot tests (SVG or PNG snapshots, `toHaveScreenshot`, swift-snapshot-testing).
- **Still embed** the comparison that shows the point, and link that file's diff beside it.
- **Costs:** every image lives in `main` for good, so only fixture-drawn images, and prefer SVG or small PNGs.

## Rendering recipes

Each recipe renders the after at head; run the same command against the base (from `git archive <base> | tar -x -C .scratch/base`, no branch switch) for the before. Render both in one environment: same machine, OS, fonts, scale and theme.

| Surface | Session can run it | Recipe |
| --- | --- | --- |
| Web page | Yes | Playwright: fixed viewport, `deviceScaleFactor: 2`, `reducedMotion: 'reduce'`, fonts awaited (`document.fonts.ready`), then `page.screenshot({ path, fullPage: false })` of the element or region that changed. Light and dark by `colorScheme` |
| CLI or text | Yes | Not an image: the command and its output in a fenced block, before and after, or a `diff` block |
| Diagram from code | Yes | The tool's own renderer to PNG; Mermaid in the description when the diagram is the change ([Diagrams](review.md#diagrams)) |
| macOS app | No: CI on a macOS runner with a GUI session | An XCUITest that launches the app in a fixture mode and calls `XCUIElement.screenshot()` on the window; export the attachments from the result bundle. Captures need no Screen Recording permission |
| iOS app | No: CI or a Mac | Simulator: `xcrun simctl status_bar booted override --time 9:41 --batteryState charged --batteryLevel 100` first, then `xcrun simctl io booted screenshot after.png`; or Maestro `takeScreenshot` steps in a flow |
| Android app | No: CI with an emulator | Animations off (`adb shell settings put global window_animation_scale 0`, same for `transition_animation_scale` and `animator_duration_scale`), SystemUI demo mode for a fixed status bar, then `adb exec-out screencap -p > after.png`; or Maestro |
| A flow or animation | Wherever the app runs | `xcrun simctl io booted recordVideo`, `adb shell screenrecord`, or the harness's own recorder; then a clip and a contact sheet per [media.md](media.md) |

## Composing

A **comparison** is one image, before and after labelled, laid out by the aspect-fit rule in [review-visuals.md](review-visuals.md#visual-changes):

```sh
montage -label Before before.png -label After after.png -tile 2x1 -geometry +12+12 -pointsize 28 -background white comparison.png
```

A **proof** is the after alone, labelled the same way so it reads as one family:

```sh
montage -label After after.png -tile 1x1 -geometry +12+12 -pointsize 28 -background white proof.png
```

Crop to what changed before composing. PNG for UI and text, JPEG or WebP for photographs, 500 KB or less each. Alt text says what to look at and which kind it is: `Proof: the new Export sheet, light`, `Before (left) and after (right): the row is 44 pt, was 36 pt`.

## Practices

- **Deterministic renders.** Fixture data, fixed clock, locale, time zone and status bar, animations and carets off, fixed window size and position. Without these a diff is noise and a reviewer learns to ignore it.
- **One run, one machine, for base and head.** A stored baseline from last week differs by fonts and OS before it differs by your change.
- **Compare with a tolerance, not bytes.** Count pixels that differ beyond a small per-channel threshold, mask what must move (spinners, clocks), and report changed, added (a proof), removed and unchanged.
- **Open every image before showing it.** An agent reads its own render (or a contact sheet of a clip) and checks it shows what the alt text claims: a blank window, a half-loaded screen or a system notification in the corner is a failed render, not evidence.
- **Changed first.** A gallery or comment leads with comparisons, then proofs, then a count of unchanged items.
- **Say the command.** Under the images, the command that made them, so a reviewer can rerun it.
- **Fixtures only.** Never real customer data, personal photos or production, in any approach, the session page included. A committed image can't be fully deleted, even from a private repo.
- **Can't render it:** say `not rendered: <why>` under Validation, keep the table of what differs, and never substitute the mockup ([review-visuals.md](review-visuals.md#visual-changes)).

## Applying one to a repo

A repo names its approach per surface in `AGENTS.md` `## Review surfaces` ([review-visuals.md](review-visuals.md#review-surfaces)), with one more field:

```markdown
### App screens

- Counts: any change under `mac/DeskHound/UI/` or the screenshot harness
- Tag: [check]
- Preview: required
- Approach: central review site, with the changed pairs by review ref (CI renders; private repo)
- Render: `make -C mac screenshots SCENES=<ids>`
- Before: CI renders the base from `git archive` in the same run
- Publish: the gallery at `https://review.<org dev domain>/priv/deskhound/#b=<sha>`, linked by status `review/screens`; a sticky comment `<!-- review/screens -->` embeds the changed pairs from `refs/review/pr-<n>`
```

`Approach` names one of the seven above, or a site plus how the embedded pair travels. When it's missing, the surface uses a branch pair, and the session page is always available before it.
