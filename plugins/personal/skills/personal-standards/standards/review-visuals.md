# Review: visuals

How a PR shows a change a person looks at: the images, where they may be hosted, the plan-time preview, and a repo's own review surfaces. Part of the review standard; [review.md](review.md) is the index and holds the tiers, the description layout and the before and after.

Contents:

- [Visual changes](#visual-changes): if the visual fits in the description, show it there (Mermaid for a diagram, images for what a person looks at); if it makes the PR excessively long, keep the key pair visible and collapse or link the rest; hosting by the repo's visibility
- [Images on the branch](#images-on-the-branch) and [on a private page](#images-on-a-private-page)
- [Plan-time preview](#plan-time-preview): when cheap, else at completion
- [Review surfaces](#review-surfaces): a repo's own before/after renderers, in `AGENTS.md`

The named approaches (session page, branch pair, review ref, preview site, central review site, proof page, committed snapshots), the rendering recipes per platform and the comparison and proof images are in [review-visuals-cookbook.md](review-visuals-cookbook.md).

## Visual changes

The rule: if the visual fits in the description, put it there. A reviewer should see the difference without leaving the PR. Pick the form by what explains the change best:

- **A diagram explains it** (a flow, a structure, relations, a lifecycle): draw Mermaid ([Diagrams](review.md#diagrams)), before and after, rather than a screenshot of a diagram.
- **A person looks at it** (a screen, a rendered diagram, a generated image, PDF or chart, an email, a [review surface's](#review-surfaces) render): the before and after as one combined image.
- **It would make the description excessively long** (a dozen fixtures, full-page screenshots): keep the one pair that shows the point inline and visible, and put the rest in a closed `<details>` block (a tier block) or link them where the repo publishes them (a review gallery, a CI artifact, or Files changed for images the diff itself commits). Collapsing is only for length: the pair in `## Before and after` is never collapsed. Trim to the pairs that fit rather than going without images.

A gallery link alone isn't enough when the pair would have fit: it costs the reviewer a click, and may be closed to them. Keep the table beneath the images, since it says what to look for (`56 px` before, `72 px` after). The same applies at plan time: the preview a plan shows before implementing ([Plan-time preview](#plan-time-preview)) uses the same forms, and the completion pair is made from the real implementation.

Making the images:

- **Render both sides the same way.** Before from the base commit, after from head, same fixture, size, theme and fonts, so the change is the only difference. Use the surface's `Render` and `Before` commands, or a headless browser for a screen. When a small source draws it (a DSL snippet, markup, a command), quote those lines in a fenced block above the pair, with the file's path.
- **One combined image per pair.** Put before and after in a single PNG with `Before` and `After` labels, so the description carries one `<img>` in one link, not a two-column table of images. Crop to what changed first. PNG for text and line art, JPEG or WebP for photographs; 500 KB or less. Give an SVG render an opaque background: a transparent one disappears in GitHub's dark theme.
- **Pick the layout by aspect fit, on the Owner's iPhone Duo.** Before and after are compared, so both should show at once. The numbers are measured, not from a spec sheet: screenshots of a PR description in the GitHub app on the unfolded inner display, calibrated on an `<img width="760">` that drew 2058 px wide (2.708 screenshot px per CSS px, so the screen is 669 by 951 CSS px). Portrait gives a content column 630 CSS px wide with 20 px of padding each side, and 786 tall between the bars. Landscape gives 827 wide and about 650 tall, because the bars become an 84 px rail down the right side. The app rotates, so score each layout against both. Make both layouts and score the files you got. With the recipe below, a w by h pair comes out about `2w + 48` by `h + 64` side by side and `w + 24` by `2h + 128` stacked (a 600 by 200 pair measured 1248 by 264 and 624 by 528). The image is shown at its pixel size, shrunk to fit and never enlarged, so its scale in one orientation is `min(1, viewport width / image width, viewport height / image height)`, and its score is the lower of its two scales. Use the layout with the higher score, side by side on a tie. A wide, short panel (a 600 by 200 chart, a roadmap, a page crop) stacks; a tall, narrow one (a phone screen) goes side by side; small panels tie. If the winning score is under about 0.5 the text won't read: crop tighter first. The combined image is at most 1600 px wide side by side and 1200 px wide stacked; crop or scale the panels down to fit. The caps are an upper bound, not a pass: the score rule above still applies. The folded cover display is not measured; it is narrower, so stacking only helps more. Measure again the same way, with a known-width image in a test PR, when the device or the app changes.
- **The recipe:** `montage -label Before before.png -label After after.png -tile 2x1 -geometry +12+12 -pointsize 28 -background white combined.png`, and `-tile 1x2` to stack. Install ImageMagick if it's missing; if you can't, link the gallery instead. Any tool that produces the same image is fine.
- **One pair above the fold,** the one that shows the point; more in the tier block while they fit. A full-page screenshot with the change buried in it isn't a pair.
- **Alt text says what to look at** (`Before (left) and after (right): both bars 72 px, tops aligned`), which also shows when an image doesn't load.
- **Can't render the after** (no browser, needs credentials, the capture tool isn't on the branch yet): say `not rendered: <why>` under Validation and keep the table of what differs. Moving a screen check to a runbook still takes that line. A change to a screen's code that draws nothing different says `not rendered: no visible change` and why. Never show a plan's mockup, or a link to the approved design, as the result.

Hosting the images. They go only where the people who may see the change can already see them, never wider. Decide that first:

- **The repo's visibility is a fact:** `gh api repos/<owner>/<repo> --jq .private`. If the call is refused or prints nothing, treat the repo as public.
- **What the pictures show is a judgment.** Rendered from the repo's own fixtures, tests or code, they're as public as the repo. Anything from outside it (production, a customer's data, an internal tool, someone else's app) is proprietary, and so is anything you're unsure of: default up.

| Repo | The images | Where they go |
| --- | --- | --- |
| Private | Not from customer data or secrets | The branch, linked by SHA ([below](#images-on-the-branch)): only people with access to the repo can open them. Desktop web and mobile Safari render them; the GitHub iOS app's in-app view doesn't, so the image is also a link |
| Public | From the repo's own fixtures | The branch, linked by SHA |
| Public | Proprietary or unsure | **Never the repo.** A commit on a public repo is public, and stays reachable through the PR after the files are deleted. The description keeps its table, Mermaid or fenced text, and the images go on a private page ([below](#images-on-a-private-page)), linked from it |
| Any | Real customer data, secrets, personal data | Not at all. Re-render from seeded or fixture data. A committed image can't be fully deleted, even from a private repo |

Don't use a third-party image host, a signed URL or a link to a CI artifact for an embedded image. GitHub fetches external images through its own proxy, which can cache them past a signed URL's expiry and can't sign in to anything.

Where the repo already serves the images (a gallery with stable image URLs that only the right people can open), embed from there.

### Images on the branch

GitHub has no API for the drag-and-drop upload in its comment box, so commit the images to `specs/handoffs/<topic>-<word>-review/` in a commit of their own, push, and link them by that commit's SHA. Use the `github.com/<owner>/<repo>/raw/<sha>/<path>` form: it redirects to the raw file on a public repo, and on a private one GitHub resolves it against the viewer's sign-in on desktop web only. Checked on a public repo, where raw-by-SHA serves the file. Checked on a private repo (2026-12-03): desktop Safari, signed in, renders this form and the `blob/<sha>/<path>?raw=true` form, as `<img>` and as markdown `![](...)`, and the Owner reports mobile Safari renders them too. The GitHub iOS app's in-app view renders none of them (its embedded web view most likely doesn't carry the sign-in), and `raw.githubusercontent.com` fails everywhere. No link form forces Safari from inside the app: a `www.github.com` link bounces back to the app, a `/login?return_to=` link is intercepted, and `blob` links stay in the app. So make the image a link to its `blob/<sha>/<path>` page, which the app opens in its own viewer, and say so under the images on a private repo: `_Images blank in the GitHub app? Tap the image to open it._` A public repo on iOS is not checked yet.

```markdown
<a href="https://github.com/<owner>/<repo>/blob/<sha>/specs/handoffs/<topic>-<word>-review/<name>.png"><img src="https://github.com/<owner>/<repo>/raw/<sha>/specs/handoffs/<topic>-<word>-review/<name>.png" alt="Before and after: ..."></a>
```

The links keep working after the files are removed and after the branch is deleted (auto-delete on merge included), because GitHub keeps the PR's head commit reachable through `refs/pull/<n>/head`; checked on a public repo, where raw-by-SHA returned 200 for eight merged PRs whose branches were gone. A dedicated assets branch was considered and not chosen: every clone would carry every PR's images, and the runner would need push rights to a second branch. The folder comes out in the push before the PR is marked ready, with the other handoff files ([git.md](git.md) "Merging"), so the squash carries none of it. Write the links after the image commit's final push, and don't rebase or amend over it: a new SHA breaks them. Merge the base in instead. A diff that already commits the images (snapshot SVGs or PNGs) also gets GitHub's rendered view in Files changed, with 2-up, swipe and onion-skin, which works the same on a private repo: link that file's diff beside the pair, and still embed the pair.

### Images on a private page

Where the harness has Artifact pages, publish the pairs on one, or for text output (a plan, CLI output) the full text (private until shared; share it with the reviewers), and link it under the table: `Images: <link>`, or `Output: <link>` for text. Without Artifacts, put them in the object storage the Owner's runner writes to ([media.md](media.md) "Where each one goes") and link that. The link must need a sign-in the reviewers have, never a public bucket or an unsigned URL. The description has to make sense without the click, so the table says what the pictures show. Say in the report that the images or the text output were kept off the repo and why.

## Plan-time preview

When a plan changes a contract, a flow, a schema, or a review surface, it shows the shape of the change before any code is written, if that's cheap:

- **Cheap**, a few minutes: Mermaid drawn from the base commit's code next to the proposed shape; a contract before/after table; existing fixtures rendered at base next to a mockup, as one combined, labelled image per fixture in the layout the aspect fit picks ([Visual changes](#visual-changes)). A mockup is labelled as one: `After (mockup)`. Show it with the plan; it rides the plan's existing approval, not a new stop.
- **Not cheap**, needs the real implementation to show anything honest: write `Preview skipped: <reason>; before/after at completion` in the plan and go on.

The before/after at completion is always made, in the walkthrough and the PR. A review surface can override the default with `preview: required` (stop for agreement before implementing, however it has to be mocked) or `preview: report-only` (never preview).

## Review surfaces

A repo whose changes have their own before/after (rendered diagrams, UI screens, CLI output, generated docs, API snapshots) names them in a `## Review surfaces` section of its `AGENTS.md`, one `###` per surface:

```markdown
## Review surfaces

### Rendered diagrams

- Counts: any change to the rendered SVG of a file under `examples/` or `tests/`
- Tag: [check]
- Preview: required
- Render: `node packages/cli/dist/index.js <file> -o .scratch/<name>-<before|after>.svg`
- Before: build and render at the base commit, extracted with `git archive <base> | tar -x -C .scratch/base`
- Publish: CI posts the `review/renders` status with a link to the gallery; link it in the PR beside the embedded pair
```

| Field | Meaning |
| --- | --- |
| Counts | What makes a change touch this surface |
| Tag | The least tag an area touching it gets; the checklists can raise it |
| Preview | `if-cheap` (the default when omitted), `required`, or `report-only` |
| Render | The command that produces the output |
| Before | How to produce the base version without switching branches or adding a worktree |
| Approach | Which approach in [review-visuals-cookbook.md](review-visuals-cookbook.md#approaches) the surface uses for the PR; a branch pair when omitted |
| Publish | Where the outputs go besides the description (a gallery, a CI artifact), if anywhere; where the pair fits, the description embeds it too, and where it doesn't, the key pair stays and the rest links here ([Visual changes](#visual-changes)) |

A repo's existing rule in other words (nowline's "Visual changes") counts as a surface; renaming it is tidy but not required.
