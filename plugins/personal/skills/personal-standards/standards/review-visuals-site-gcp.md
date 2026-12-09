# Review site on GCP

The concrete GCP build of the [central review site](review-visuals-cookbook.md#central-review-site): one host, `review.<org dev domain>`, with `/priv/` behind IAP and `/pub/` open, a landing page at `/`, and a URI space per repo under each half. The cookbook says what the site promises and what a repo puts in its space; this file says how an organization stands it up on GCP, once, in its infrastructure repo ([infrastructure.md](infrastructure.md)). [review-visuals-site-cloudflare.md](review-visuals-site-cloudflare.md) and [review-visuals-site-azure.md](review-visuals-site-azure.md) are the same site on Cloudflare and Azure.

Contents: [Parts](#parts) · [Terraform resources](#terraform-resources) · [Check on first use](#check-on-first-use) · [Zero-cost variant](#zero-cost-variant)

## Parts

| Part | Choice |
| --- | --- |
| Storage | Two buckets, `<org>-review-priv` and `<org>-review-pub`: uniform bucket-level access, public access prevention on both (the public half is served by Cloud Run, never by a public bucket), a top-level prefix per repo by convention. No lifecycle rule: retention is each repo's cleanup workflow |
| Front door | One global external Application Load Balancer for `review.<org dev domain>` with a Google-managed certificate and one DNS record to its address, made once. The URL map sends `/priv/*` to the private backend and everything else (`/`, `/pub/*`) to the public one, each a serverless NEG on a Cloud Run service, and redirects `/priv` and `/pub` to their trailing-slash forms. No path rewrite: each service strips its own prefix, so both buckets hold the same `<repo>/…` layout and `/` stays free for the landing page |
| Serving | Two Cloud Run services, one per half, scaled to zero (a cold start of a few seconds is fine for review), ingress set to internal and Cloud Load Balancing so their `run.app` URLs are closed. Each mounts its bucket read-only as a Cloud Storage volume and serves it under its own prefix with a stock static server (Caddy `handle_path /priv/*` or `handle_path /pub/*`); Caddy's `file_server browse` with a phone-friendly template is the repo listing at each half's root. The public service's image also carries the fixed landing page served at `/`. Responses carry the site's CSP ([The site](review-visuals-cookbook.md#the-site)), `X-Content-Type-Options: nosniff` and short cache headers. Neither service knows the list of repos |
| Sign-in | IAP on the private backend service at the load balancer, `roles/iap.httpsResourceAccessor` bound to the review group ([Ops Plane on IAP](gcp.md#ops-plane-on-iap) for the group and audit setup; IAP goes on the backend here, not on the Cloud Run service, since it can't be on both). The service skips the ops plane's IAP JWT check: its ingress admits only the load balancer, it serves files and grants no per-user authority, so IAP admitting the request is the whole decision |
| Writers | One workload identity provider pinned to the organization (`assertion.repository_owner_id == '<id>'`, [CI Identity](gcp.md#ci-identity)), mapping `attribute.repository_visibility`. The `/priv/` bucket grants `roles/storage.objectUser` to the provider's whole pool (`principalSet://…/*`); the `/pub/` bucket grants it only to `principalSet://…/attribute.repository_visibility/public`. Direct federation, no service account, nothing per repo. Not a shared key per site handed to each repo: federation needs no secret to distribute, rotate or leak, and a shared public key given to a private repo by mistake couldn't stop it publishing |
| Publishing | The repo's own CI picks the bucket from `github.event.repository.private`, uploads with `gcloud storage rsync --recursive <build>/ gs://<bucket>/<repo>/b/<sha>/`, rewrites its index, then posts the `review/<surface>` status linking `https://review.<org dev domain>/<priv or pub>/<repo>/#b=<sha>`. A repo that takes fork PRs keeps nowline's split: render under `pull_request`, publish under `workflow_run` from the default branch |
| Cleanup | A weekly `schedule` workflow in the repo with the same identity: reads its index, deletes `gs://<bucket>/<repo>/b/<sha>/` for builds older than its `MAX_AGE` (default `365d`; `forever` skips the deletes), and rewrites the index without them. It never touches another repo's prefix |
| Cost | The load balancer's forwarding rule, a fixed monthly fee (about $18 at list price), plus storage and Cloud Run requests, which are nothing while idle |

## Terraform resources

Everything is made once; adding a repo touches none of it.

| Resource | Count | Notes |
| --- | --- | --- |
| `google_storage_bucket` | 2 | `<org>-review-priv`, `<org>-review-pub`; `uniform_bucket_level_access`, `public_access_prevention = "enforced"` |
| `google_cloud_run_v2_service` | 2 | `ingress = "INGRESS_TRAFFIC_INTERNAL_LOAD_BALANCER"`, `min_instance_count = 0`, a `gcs` volume with `read_only = true` mounted where the static server serves from |
| `google_compute_region_network_endpoint_group` | 2 | `network_endpoint_type = "SERVERLESS"`, one per service |
| `google_compute_backend_service` | 2 | One per NEG; the private one has an `iap` block with `enabled = true` |
| `google_iap_web_backend_service_iam_member` | 1 | `roles/iap.httpsResourceAccessor` for the review group on the private backend |
| `google_compute_url_map` | 1 | Default service: the public backend. A path matcher with a route rule sending prefix `/priv/` to the private backend, and URL redirects from `/priv` to `/priv/` and from `/pub` to `/pub/`. No `url_rewrite` |
| `google_compute_managed_ssl_certificate`, `google_compute_target_https_proxy`, `google_compute_global_address`, `google_compute_global_forwarding_rule` | 1 each | The HTTPS front end on `review.<org dev domain>`; plus an HTTP-to-HTTPS redirect if wanted |
| `google_dns_record_set` | 1 | An `A` record for the host to the global address |
| `google_iam_workload_identity_pool`, `google_iam_workload_identity_pool_provider` | 1 each | GitHub's issuer, `attribute_condition` on `repository_owner_id`, mapping `attribute.repository_visibility` |
| `google_storage_bucket_iam_member` | 2 | `roles/storage.objectUser`: the whole pool on the private bucket, the `public` visibility set on the public one |

## Check on first use

- A request to `/PRIV/…`, `/pub/../priv/…` or a percent-encoded `/priv` never reaches the private backend without signing in. Anything the URL map doesn't send to the private backend lands on the public service, which mounts only the public bucket, so the private bucket is reachable only through the private backend, whatever the path says.
- `/priv` and `/pub` redirect to `/priv/` and `/pub/`, and `/pub/` shows the repo listing, not the landing page.
- Each `run.app` URL refuses a direct request.
- A phone's browser completes the IAP sign-in and returns to the page it asked for.

## Zero-cost variant

To pay nothing while idle, drop the load balancer and IAP: one Cloud Run service on one domain mapping (Preview, which is fine for review), allowing unauthenticated invocation, with two containers. oauth2-proxy in front does Google sign-in restricted to the organization's email domain and skips it for `^/$` and `^/pub/`; Caddy behind it serves both buckets by prefix. The cost moves to upkeep: an OAuth client and a cookie secret in Secret Manager, oauth2-proxy updates, access by domain rather than group (a group check needs Admin SDK delegation), no IAP audit logs, and a wrong skip route exposes `/priv/`. Prefer the load balancer unless idle cost matters more than that upkeep.
