# Review site on Cloudflare

The concrete Cloudflare build of the [central review site](review-visuals-cookbook.md#central-review-site): one host, `review.<org dev domain>`, with `/priv/` behind Cloudflare Access and `/pub/` open, a landing page at `/`, and a URI space per repo under each half. The cookbook says what the site promises and what a repo puts in its space; this file says how an organization stands it up on Cloudflare, once, in its infrastructure repo ([infrastructure.md](infrastructure.md)). [review-visuals-site-gcp.md](review-visuals-site-gcp.md) is the same site on GCP, and the default; [review-visuals-site-azure.md](review-visuals-site-azure.md) on Azure.

Choose this one when the organization dev domain's DNS can live on Cloudflare, or when "may see private" should mean "is a member of the GitHub organization" rather than a Workspace group.

Contents: [Requires](#requires) · [Parts](#parts) · [Resources](#resources) · [Check on first use](#check-on-first-use)

## Requires

- **The org dev domain as a zone on the Cloudflare account.** Access protects a path only on a hostname in one of the account's zones. On Cloudflare's own hostnames (`<project>.pages.dev`, `<name>.<subdomain>.workers.dev`) it covers a whole hostname, never a path, so there the site splits into two hosts (`<org>-review-priv` and `<org>-review-pub`) and loses the one-host shape; Cloudflare also lists Access on a production `pages.dev` hostname as a known-issue workaround, keeps Browser Integrity Check on (scripted fetches with a default user agent get error 1010), and calls `workers.dev` a home for hobby projects. Moving the zone is the price of this host. A CNAME-only setup, which leaves DNS elsewhere, needs a Business plan.
- **Cloudflare Zero Trust,** free for up to 50 users. More than 50 people who may see `/priv/` is a paid plan.

## Parts

| Part | Choice |
| --- | --- |
| Storage | Two R2 buckets, `<org>-review-priv` and `<org>-review-pub`, with no public `r2.dev` URL and no custom domain on either: only the Worker reads them. A top-level prefix per repo by convention. No lifecycle rule: retention is each repo's cleanup workflow |
| Serving | One Worker on a custom domain, `review.<org dev domain>`, with both buckets bound (`PRIV`, `PUB`) and the landing page as a static asset. It normalizes the path (decoding, collapsing `.` and `..`, rejecting anything left over), then serves `/` from its assets, `/pub/<key>` from `PUB` and `/priv/<key>` from `PRIV`, with `<key>` the path after the half. A path ending in `/` serves that prefix's `index.html`, or, at a half's root, a phone-friendly listing of its repos from an R2 list with delimiter `/`. Video answers range requests. Responses carry the site's CSP ([The site](review-visuals-cookbook.md#the-site)), `X-Content-Type-Options: nosniff` and short cache headers. The Worker never knows the list of repos. `workers_dev = false` and no preview URLs, so the Worker has no hostname Access doesn't front |
| Sign-in | A self-hosted Access application on `review.<org dev domain>/priv`, with a policy for one group: either the GitHub identity provider with a rule on organization membership, or the organization's Google Workspace as the identity provider with a rule on a Workspace group. The Worker also checks the `Cf-Access-Jwt-Assertion` header before every read from `PRIV` (the signature against the team's certificates, `aud` as the application's tag, the expiry), and answers 403 without it. Access matches paths and the Worker reads buckets, so the check ties the private bucket to a signed-in request whatever the path looked like |
| Writers | Two R2 API tokens, one per bucket, each Object Read & Write on its bucket only. R2 has no keyless sign-in for GitHub Actions, so these are shared secrets. The `/priv/` token is a GitHub organization secret available to every private repo (check the organization's GitHub plan lets organization secrets reach private repos; where it doesn't, set the secret per repo). The `/pub/` token is an organization secret limited to selected repositories, so only public repos that publish get it, and the publish step refuses when `github.event.repository.private` is true. Rotate both on a schedule and whenever someone with access to them leaves |
| Publishing | The repo's own CI picks the bucket and token from `github.event.repository.private`, uploads with `aws s3 sync <build>/ s3://<bucket>/<repo>/b/<sha>/ --endpoint-url https://<account id>.r2.cloudflarestorage.com` (the AWS CLI is on GitHub's hosted runners; R2 speaks the S3 API), rewrites its index, then posts the `review/<surface>` status linking `https://review.<org dev domain>/<priv or pub>/<repo>/#b=<sha>`. A repo that takes fork PRs keeps nowline's split: render under `pull_request`, publish under `workflow_run` from the default branch, since fork builds get no secrets |
| Cleanup | A weekly `schedule` workflow in the repo with the same token: reads its index, deletes `<repo>/b/<sha>/` for builds older than its `MAX_AGE` (default `365d`; `forever` skips the deletes), and rewrites the index without them. It never touches another repo's prefix |
| Cost | Nothing at review sizes: R2's free tier covers 10 GB stored with no egress fee, Workers' free plan covers 100,000 requests a day, and Zero Trust is free to 50 users. Nothing is billed while idle |

## Resources

Everything is made once, with the Cloudflare Terraform provider or by hand and recorded; adding a repo touches none of it, except giving a public repo the `/pub/` token.

| Resource | Count | Notes |
| --- | --- | --- |
| Zone | 1 | The org dev domain, on the account |
| R2 bucket | 2 | `<org>-review-priv`, `<org>-review-pub` |
| Worker | 1 | Bindings `PRIV` and `PUB`, the landing page as an asset, a custom domain on `review.<org dev domain>`, `workers_dev = false` |
| Access identity provider | 1 | GitHub (an OAuth app owned by the GitHub organization) or Google Workspace |
| Access application | 1 | Self-hosted, destination `review.<org dev domain>/priv`, with one allow policy for the group |
| R2 API token | 2 | One per bucket, Object Read & Write, stored as GitHub organization secrets as above |

## Check on first use

- `/priv`, `/priv/`, `/PRIV/…`, `/pub/../priv/…` and a percent-encoded `/priv` all either sign in first or get a 403 from the Worker; none returns a private object without the Access token.
- The Access application covers every path under `/priv`, not only `/priv` itself.
- A phone's browser completes the Access sign-in and returns to the page it asked for.
- The Worker answers nothing on any `workers.dev` hostname.
