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

One site per organization where any repo's CI publishes its galleries, each repo under a path of its own that it fills however it likes. Security is coarse on purpose: everyone who may see the organization's private repos sees every private repo's space, and the public site is open to anyone. In exchange, adding a repo changes no infrastructure: no DNS record, no grant, no config. The private-repo counterpart of the [preview site](#preview-site); a public repo can keep its own site instead.

What makes it one, whatever the cloud:

- **Two sites, one shape.** `review.<org dev domain>` for private repos, signed in at the edge with the organization's identity and granted to one group; `public.review.<org dev domain>` for public repos, open to anyone. A repo's visibility decides which it publishes to. A static host with no sign-in (a bucket website, Firebase Hosting and its preview channels) can only be the public one.
- **A path per repo:** `review.<org dev domain>/<repo>/`. Repos share an origin, so one repo's pages can read another's; that grants nothing a viewer doesn't already have, and is accepted. What isn't accepted is sending it elsewhere: the site serves a Content Security Policy that allows only same-origin loads (`default-src 'self' 'unsafe-inline' data: blob:`), so a page can read the site but not post it anywhere.
- **The org's non-production domain,** never a product's production domain ([Environment Domains](architecture.md#environment-domains)): review pages are built from PR code.
- **Static only.** A repo publishes files: HTML, JS, JSON, images, video. The site serves them and runs nothing from any repo on the server, so a gallery can be as dynamic as nowline's (compare any two builds, blink, slider, pixel diff) as long as it works in the browser and uses relative links, since it lives under `/<repo>/`.
- **Writes by convention, enforced by visibility.** Any repo of the organization may write the private site, from its own CI with a keyless identity pinned to the organization's numeric id; it writes under `<repo>/` by convention, not by a fence, so a repo's CI could overwrite another's space (accepted). Only public repos may write the public site, enforced by the identity's visibility claim, so a private repo can't publish there by mistake. Fork builds get no identity.
- **A shape inside each space,** so links and retention work without setup: `<repo>/pr/<n>/<sha>/` for a PR build, `<repo>/main/<sha>/` for a main build, `<repo>/index.html` at the top. A repo that keeps history (a builds list, raw renders for later compares) keeps it in its own space, such as `<repo>/_data/`, instead of an orphan branch. The site's root lists the repos.
- **PR builds expire, main builds stay,** marked by the publisher rather than configured per repo.
- **Linked, not embedded.** GitHub's image proxy can't sign in, so nothing on the private site renders in a PR description. The site is where the gallery link and the `review/<surface>` status point; the description's key pair still comes by [review ref](#review-ref) or [branch pair](#branch-pair).
- **Set up once per organization,** in its infrastructure repo ([infrastructure.md](infrastructure.md)). After that, a repo onboards by publishing.

#### On GCP

| Part | Choice |
| --- | --- |
| Storage | Two buckets, `<org>-review` and `<org>-review-public`: uniform bucket-level access, public access prevention on the private one, top-level prefix per repo by convention. A lifecycle rule on each, `days_since_custom_time = 30`, deletes only objects carrying a custom time, which the publisher sets on PR builds and never on main builds |
| Serving | One Cloud Run service per site, scaled to zero, that mounts its bucket read-only as a Cloud Storage volume and serves it with a stock static server (Caddy's `file_server browse` gives the root listing for free). Responses carry the CSP above, `X-Content-Type-Options: nosniff` and short cache headers. Neither service knows the list of repos |
| Sign-in | IAP on the private service, `roles/iap.httpsResourceAccessor` bound to the review group ([Ops Plane on IAP](gcp.md#ops-plane-on-iap) for the Terraform). IAP sits on the service itself, so its `run.app` URL is gated too. The service skips the ops plane's IAP JWT check: it serves files and grants no per-user authority, so IAP admitting the request is the whole decision. The public service allows unauthenticated invocation |
| Domains | Two Cloud Run domain mappings, made once, each with a CNAME to `ghs.googlehosted.com`. Domain mapping is Preview, which is fine for a review site. Check on first use that IAP's sign-in completes through the mapped host |
| Writers | One workload identity provider pinned to the organization (`assertion.repository_owner_id == '<id>'`, [CI Identity](gcp.md#ci-identity)), mapping `attribute.repository_visibility`. The private bucket grants `roles/storage.objectUser` to the provider's whole pool (`principalSet://…/*`); the public bucket grants it only to `principalSet://…/attribute.repository_visibility/public`. Direct federation, no service account, nothing per repo. Not a shared key per site handed to each repo: federation needs no secret to distribute, rotate or leak, and a shared public key given to a private repo by mistake couldn't stop it publishing |
| Publishing | The repo's own CI picks the bucket from `github.event.repository.private`, then `gcloud storage rsync --recursive --delete-unmatched-destination-objects --custom-time=<now> <site>/ gs://<bucket>/<repo>/pr/<n>/<sha>/` (no `--custom-time` for main), then the `review/<surface>` status linking `https://review.<org dev domain>/<repo>/pr/<n>/<sha>/`. A repo that takes fork PRs keeps nowline's split: render under `pull_request`, publish under `workflow_run` from the default branch |
| Cost | Storage, plus Cloud Run requests at scale to zero; no load balancer |

Nowline's gallery ([`specs/review-gallery.md`](https://github.com/lolay/nowline/blob/main/specs/review-gallery.md) and `gallery.yml`) is the prior art for what a repo puts in its space: lines per PR and main, a baseline per build, compare and range-compare pages, retention by count. It would move here with three changes: its history under `nowline/_data/` instead of the `gallery-data` branch, its site under `nowline/` with relative links instead of a Pages root, and the public site instead of its own domain, if it ever wants one.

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
- Publish: the gallery at `https://review.<org dev domain>/deskhound/pr/<n>/<sha>/`, linked by status `review/screens`; a sticky comment `<!-- review/screens -->` embeds the changed pairs from `refs/review/pr-<n>`
```

`Approach` names one of the seven above, or a site plus how the embedded pair travels. When it's missing, the surface uses a branch pair, and the session page is always available before it.
