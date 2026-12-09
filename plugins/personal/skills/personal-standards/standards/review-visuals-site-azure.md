# Review site on Azure

The concrete Azure build of the [central review site](review-visuals-cookbook.md#central-review-site): one host, `review.<org dev domain>`, with `/priv/` behind Microsoft Entra sign-in and `/pub/` open, a landing page at `/`, and a URI space per repo under each half. The cookbook says what the site promises and what a repo puts in its space; this file says how an organization stands it up on Azure, once, in its infrastructure repo ([infrastructure.md](infrastructure.md)). [review-visuals-site-gcp.md](review-visuals-site-gcp.md) is the default, and [review-visuals-site-cloudflare.md](review-visuals-site-cloudflare.md) the same site on Cloudflare.

Choose this one for an organization that runs on Azure and signs in with Entra ID.

Contents: [Parts](#parts) · [Resources](#resources) · [Check on first use](#check-on-first-use)

## Parts

| Part | Choice |
| --- | --- |
| Storage | One storage account with two classic Azure Files shares, `review-priv` and `review-pub` (Container Apps can't mount Blob containers or the newer `Microsoft.FileShares` resource). A top-level folder per repo by convention. No lifecycle rule: retention is each repo's cleanup workflow |
| Serving | One Azure Container App on the consumption plan, scaled to zero (a cold start of a few seconds is fine for review), with a custom domain and a free managed certificate. Both shares are mounted read-only and served by a stock static server (Caddy): `/` from the landing page in the image, `/pub/<path>` from the public share, `/priv/<path>` from the private share. A half's root is a phone-friendly listing of its repos. Responses carry the site's CSP ([The site](review-visuals-cookbook.md#the-site)), `X-Content-Type-Options: nosniff` and short cache headers. The app never knows the list of repos |
| Sign-in | The Container App's built-in authentication with Microsoft Entra ID as the provider, set to allow unauthenticated requests, so `/` and `/pub/` stay open. The built-in authentication adds `X-MS-CLIENT-PRINCIPAL-ID` to a signed-in request; Caddy serves `/priv/` only when that header is present and otherwise redirects to `/.auth/login/aad?post_login_redirect_uri=<the path asked for>`. Access is everyone in the tenant, which fits the site's coarse model; narrowing it to one group means requiring assignment on the Entra application and assigning the group, which needs Entra ID P1 or P2 (nested groups don't count). If the Container Apps authentication config accepts App Service's `globalValidation.excludedPaths`, set it to require sign-in and exclude `/` and `/pub/*` instead, and drop the Caddy rule |
| Writers | Two user-assigned managed identities, keyless from GitHub Actions through flexible federated identity credentials (preview). The private identity's credential matches every repo of the organization: `claims['sub'] matches 'repo:<org>/*' and claims['repository_owner_id'] eq '<id>'` (a flexible credential must match `sub` and at least one of `repository_id` and `repository_owner_id`). It holds Storage File Data Privileged Contributor on `review-priv`. Flexible credentials can't match `repository_visibility`, so the public identity gets one credential per public repo that publishes (`claims['repository_id'] eq '<id>'` with its `sub`) and holds the same role on `review-pub` only; the publish step also refuses when `github.event.repository.private` is true. No CLI or Terraform support yet: create the credentials with `az rest` against the managed identity's `federatedIdentityCredentials` |
| Publishing | The repo's own CI signs in with `azure/login` using the identity for its visibility, uploads with `azcopy sync <build>/ "https://<account>.file.core.windows.net/<share>/<repo>/b/<sha>/" --recursive` after `AZCOPY_AUTO_LOGIN_TYPE=AZCLI`, rewrites its index, then posts the `review/<surface>` status linking `https://review.<org dev domain>/<priv or pub>/<repo>/#b=<sha>`. A repo that takes fork PRs keeps nowline's split: render under `pull_request`, publish under `workflow_run` from the default branch |
| Cleanup | A weekly `schedule` workflow in the repo with the same identity: reads its index, deletes `<repo>/b/<sha>/` for builds older than its `MAX_AGE` (default `365d`; `forever` skips the deletes), and rewrites the index without them. It never touches another repo's folder |
| Cost | Azure Files storage, plus Container Apps usage, which the consumption plan's monthly free grant covers at review sizes. Nothing fixed while idle |

## Resources

Everything is made once; adding a private repo touches none of it, and adding a public one adds one federated credential.

| Resource | Count | Notes |
| --- | --- | --- |
| Storage account with file shares | 1 account, 2 shares | `review-priv`, `review-pub`; classic shares (`Microsoft.Storage/storageAccounts/fileServices/shares`) |
| Container Apps environment | 1 | Consumption plan, with both shares registered as environment storage |
| Container App | 1 | Ingress external, min replicas 0, both shares mounted read-only, a custom domain with a managed certificate |
| Container App auth config | 1 | Entra ID provider, unauthenticated requests allowed, token store off |
| Entra app registration | 1 | For the built-in authentication; with assignment required and a group assigned only on P1 or P2 |
| User-assigned managed identity | 2 | Private and public writers |
| Flexible federated identity credential | 1 private, 1 per publishing public repo | Created with `az rest` until the CLI and Terraform support them |
| Role assignment | 2 | Storage File Data Privileged Contributor, each identity on its own share |
| DNS records | 2 | The CNAME and the `asuid` TXT record Container Apps needs to verify the custom domain |

## Check on first use

- The built-in authentication strips an `X-MS-CLIENT-PRINCIPAL-ID` header sent by the client, so a request can't forge its way into `/priv/`. If it doesn't, Caddy must also check the principal against `/.auth/me` before serving `/priv/`.
- `/priv`, `/PRIV/…`, `/pub/../priv/…` and a percent-encoded `/priv` all redirect to sign-in; none returns a private file unsigned.
- `azcopy` signs in to Azure Files with the federated identity and the role above.
- A phone's browser completes the Entra sign-in and returns to the page it asked for.
- Flexible federated identity credentials are still in preview; recheck their launch stage before relying on them.
