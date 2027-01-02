# GCP and Firebase Standards

How to meet the generic rules in [security.md](security.md) and [architecture.md](architecture.md) on Google Cloud and Firebase. Quotas, propagation times and launch stages change, so this file links Google's docs for the numbers instead of restating them.

Contents: [Ops Plane on IAP](#ops-plane-on-iap) · [Access Groups in Terraform](#access-groups-in-terraform) · [Revocation](#revocation) · [Break-Glass](#break-glass) · [Identity Platform](#identity-platform) · [Firebase Emulator Guard](#firebase-emulator-guard) · [Organization Foundation](#organization-foundation) · [CI Identity](#ci-identity) · [Runtime Secrets](#runtime-secrets) · [Encryption and Erasure](#encryption-and-erasure) · [Health on Cloud Run and Firebase Hosting](#health-on-cloud-run-and-firebase-hosting) · [Resource History Stores](#resource-history-stores) · [Activity Log](#activity-log)

## Ops Plane on IAP

The ops console and API are one Cloud Run service behind Identity-Aware Proxy, on one origin at `ops.<product domain>` (`ops.example.com`, with `ops.example.dev` for dev; other environments follow [Environment Domains](architecture.md#environment-domains)): the console at `/`, the API at `/api/v1`. The console and the API are one container each in that service. The host, path and role naming, and why it's one origin, are in [architecture.md](architecture.md#tenant-admin-and-ops).

- **Two containers, nginx in front** ([nginx sidecar][run-nginx]): `web/ops` is nginx with the built console and takes the service's traffic. It serves `/` and proxies `/api/` to the `api/ops` container on localhost, passing `Host` and the IAP headers through, with `/api/health*` going to that container's `/health*`. The API container has no port of its own from outside. nginx starts after it, on its startup probe. One service means one IAP sign-in and one `aud`; the two containers restart, scale and roll back together, which an internal console can take
- **IAP on the Cloud Run service**: `iap_enabled = true` on [`google_cloud_run_v2_service`][tf-run]. The IAP service agent (`service-<project-number>@gcp-sa-iap.iam.gserviceaccount.com`) gets `roles/run.invoker`. Access is [`google_iap_web_cloud_run_service_iam_member`][tf-iap-run] with `roles/iap.httpsResourceAccessor`, bound to a group, never to a user ([IAP for Cloud Run][iap-run])
- **Custom domain**: Cloud Run domain mapping in every environment, with IAP on the Cloud Run service. It has no fixed fee. Google keeps it in Preview and doesn't recommend it for production: latency is higher from some regions, it works in ten regions, and it can't turn off TLS 1.0 and 1.1, so ops takes an exception to the [TLS 1.2 minimum](security.md#security-headers) that costs little, since a current browser never negotiates them ([domain mapping][run-domains])
- **Prove IAP on the mapped host at the first deploy**: the docs say IAP covers "all ingress paths" without naming a mapped domain ([IAP for Cloud Run][iap-run]). A signed-out request to the mapped host, and one to the `run.app` URL, must both get IAP's sign-in and never the app
- **The backup is a load balancer**: a global external Application Load Balancer with a serverless NEG, for a monthly fee ([serverless NEG setup][lb-serverless]). Switch when that proof fails, the latency bothers someone, the region has no mapping, a customer or auditor asks for TLS 1.2 only, or Google withdraws the feature. IAP stays on the Cloud Run service; it can't be on both. The host and the code don't change
- **Verify the IAP JWT on every request**: read `x-goog-iap-jwt-assertion` and check the ES256 signature against IAP's public keys, `iss` = `https://cloud.google.com/iap`, `aud` = this service's exact audience (`/projects/<project-number>/locations/<region>/services/<service>`), and the expiry. Then require `hd` to be the org's domain. Ignore the unsigned `x-goog-authenticated-user-*` headers ([signed headers][iap-jwt])
- **Key staff on `sub`** (`accounts.google.com:<id>`), never `email` ([security.md](security.md#authorization)). The JWT has no groups claim: authority is which IAP-protected service admitted the request, which is why `aud` is checked per service. On a `sub`'s first request, create a profile row keyed by it; the row records identity and grants nothing
- **Step-up with IAP reauthentication**: set `access_settings.reauth_settings` to method `SECURE_KEY` with [`google_iap_settings`][tf-iap-settings], and read the exact per-service `name` with `gcloud iap settings get`. Reauth is browser-only and exempts service accounts. Its cookie is IAP's own, set on the top-level private domain and valid for all of it, so a reauth on any IAP-protected host under `example.com`, not only under `ops.`, satisfies the others while it's valid. It sits outside the [`__Host-` rule](security.md#shared-domain-cookies), which covers the app's own cookies. The IAP JWT has no `auth_time` for Google identities, so the app can't check freshness itself ([reauthentication][iap-reauth])
- **CLIs and scripts**: the Google-managed OAuth client is internal-only and browser-only. A CLI or script calling the ops API uses an IAP programmatic OAuth client or a service-account-signed token ([programmatic authentication][iap-programmatic]). As a non-browser client it sends neither `Sec-Fetch-Site` nor `Origin`, so the [same-origin check](security.md#shared-domain-cookies) lets it through; IAP and the deny list still apply
- **Audit**: turn on [IAP audit logs][iap-audit]. The app's own [activity log](architecture.md#activity-log) still records every ops action with the actor's `sub` and the target organization; its sink is in [Activity Log](#activity-log)

## Access Groups in Terraform

- **The first ops member is a reviewed Terraform PR**: add the person's email to the ops access group with [`google_cloud_identity_group_membership`][tf-membership] and `preferred_member_key { id = "<email>" }`. Google resolves the email when the plan applies, so Terraform never needs an account id, and the app learns the `sub` from the IAP JWT. No allowlist, one-time grant or seeded database row
- **Terraform doesn't write app data**: don't look up user ids by email or create profile rows from Terraform. There's no provider data source for Workspace or Identity Platform users, the rows would drift from the app's own writes, and CI would need Workspace admin credentials
- **Group setup**: a Workspace admin creates the access group with the security label (it can't be removed later) and makes the Terraform service account its owner, so that account needs no Groups Admin role. Owners are also members, so deny the CI identity `iap.googleapis.com/webServiceVersions.accessViaIAP` with an [IAM deny policy][iam-deny], or alert on its use
- **Only org identities**: the org policy `iam.allowedPolicyMemberDomains` ([domain-restricted sharing][drs]) keeps anything outside the org from being bound
- **Offboarding**: remove the person's Terraform entry in the same change that offboards them, and never reassign a staff email. A deleted account's bindings become `deleted:user:…` and don't carry over to a new account with the same address
- **Time-boxed elevation, once roles split**: use [Privileged Access Manager][pam] or a `request.time` condition on the IAP binding, not membership expiry in Terraform. Expiry needs a premium Workspace or Cloud Identity edition, and the next apply re-creates an expired membership

## Revocation

- **Know the delays**: a group membership change reaches IAP in minutes to hours, and an IAM deny on `iap.googleapis.com/webServiceVersions.accessViaIAP` takes minutes ([access change propagation][iam-propagation]). Only an app-side check is immediate
- **Urgent revocation is an app-side deny list keyed by `sub`**, checked on every request after the JWT is verified. Follow it with the IAM deny and the Terraform PR that removes the membership

## Break-Glass

- **At the IdP, never in the app** ([security.md](security.md#authorization)): the accounts are Workspace super admins, two or more, used for nothing else ([admin account best practices][ws-admins]). The ops service has no break-glass account or bypass
- **Separation of duties** ([security.md](security.md#authorization)): the author of an access-group PR isn't its approver

## Identity Platform

Tenant users sign in through Identity Platform (Firebase Auth). Ops staff sign in through IAP with Workspace accounts, a separate identity.

- **Turn off client-side account deletion**: set `client.permissions.disabled_user_deletion = true` on [`google_identity_platform_config`][tf-idp] and delete through the server. There's no before-delete blocking function, so a client-side delete would skip the never-zero-owners check
- **Custom claims go stale**: an ID token is short-lived and picks up new claims when it refreshes ([custom claims][fb-claims]), but a [session cookie][fb-cookies] keeps the claims it was minted with for its whole lifetime. So privileged decisions read roles from the database ([security.md](security.md#authorization))
- **Staff who need a product-app role aren't bound by email**: a Firebase ID token has no `hd`, and Workspace custom domains aren't a trusted provider for `email_verified`. Use a one-time claim code issued in the ops console and redeemed in the product app, or read `sub` and `hd` from the Google ID token in a `beforeSignIn` [blocking function][idp-blocking]. Don't pre-create Identity Platform users: an import collision replaces the existing user

## Firebase Emulator Guard

- **The risk**: with `FIREBASE_AUTH_EMULATOR_HOST` set, the Firebase Admin SDKs accept unsigned ID tokens and session cookies with any claims ([Auth emulator][fb-emulator]). The Python Admin SDK also skips the expiry checks and reads the variable on every verify call, so a startup check alone can't catch it being set later
- **Guard in the verify wrapper**: all token verification goes through one function, and when the variable is set, that function rejects every token unless the project id starts with `demo-` and none of `K_SERVICE`, `CLOUD_RUN_JOB` or `CLOUD_RUN_WORKER_POOL` is set ([Cloud Run environment variables][run-env]). Run the same check at startup to fail fast
- **Use `demo-` projects** for every emulator run, as Firebase recommends. Seed scripts refuse any other project and any emulator host that isn't local

## Organization Foundation

The Google Cloud mechanics behind [infrastructure.md](infrastructure.md): how the one grant, the operator's roles, state and CI's federation are built here.

- **The one grant is Organization Administrator** (`roles/resourcemanager.organizationAdmin`) on the organization, given by hand to the Owner's user and never put in Terraform. It holds `setIamPolicy` on the organization, every folder and every project, plus reads, and lacks creating folders or projects, moving projects, setting organization policy, and anything in billing or storage. So it's the smallest role from which Terraform can grant the rest, and it can do little else itself. Its price: it can grant anything to anyone, full control one step removed. A Workspace super admin can always grant it back
- **The operator's roles, on the organization, from root `bootstrap/`**: Project Creator, Folder Creator, Organization Policy Administrator, and Billing Account User when the billing accounts' parent is the organization (a billing role granted on the organization reaches only accounts it owns; otherwise the Owner holds a billing role on each account, outside the one grant). Project Creator makes its caller Owner of each project it creates, which is what lets the first build enable APIs in both, create the bucket in `<org>-state`, and create the service accounts and pools in `<org>-infra` (never in `<org>-state`). Before adding any role, read the permissions it holds today with `gcloud iam roles describe <role> --account=<email>` (Google changes predefined roles), and what the target already grants with that resource's `get-iam-policy`
- **Additive members only**: `google_*_iam_member`, never `google_*_iam_binding` or `google_*_iam_policy`, which replace every member of a role or a whole policy ([authoritative and additive resources][tf-iam]), and no `google_iam_deny_policy`, which can block someone without touching a binding. A create of a member that already exists unconditioned is a no-op, so Terraform adopts a grant made by hand
- **A temporary grant is a member with an expiry condition**: `condition { expression = "request.time < timestamp(\"<RFC 3339>\")" }` ([IAM Conditions][iam-conditions]), validated to at most 30 days past `plantimestamp()`. The expired member stays in the policy, inert, until a later PR removes it. Project Mover is the usual one: with it held, changing a project's `org_id` to `folder_id` in a by-hand root moves the project. A project in a stack CI applies is moved by hand instead, since CI holds no Project Mover and the guard refuses a re-parent
- **The hierarchy is folders and projects**: a `bootstrap` folder with `<org>-infra` and `<org>-state` in it; one folder per owner, a product's with `dev`, `prod` and `infra` inside. Folders carry `deletion_protection` and `prevent_destroy`; projects `deletion_policy = "PREVENT"`, and production projects a [lien][liens] as well. A lien's fields can't change in place: new text plans a replace, so keep its `reason` stable. Workspace's own `sys-*` projects stay in the folder Workspace made for them
- **The state bucket** lives alone in `<org>-state`: versioned, with a lifecycle rule that deletes a noncurrent version once ten newer ones exist (`num_newer_versions = 10`, since versioning alone keeps every one), uniform bucket-level access, public access prevention, `prevent_destroy` ([GCS backend][gcs-backend]). Each CI identity reads and lists all of it; IAM Conditions on the object name fence what it writes: the plan identity creates and deletes lock files (Terraform deletes the lock to release it) and creates a new stack's empty state, but can't overwrite or delete a state. Accepted with it: a prefix condition can't tell whose lock a file is, so a pull request's plan could delete another run's lock or plant one: a race or a blocked release, never a changed state; apply and release write only the prefixes of their stacks
- **One quota project for every stack**: `<org>-infra`, set as each provider's `billing_project` with `user_project_override = true`, so a user's credentials and CI's bill API quota to one place ([security.md](security.md#explicit-cli-identity)). That needs `serviceusage.services.use` there: each CI identity gets Service Usage Consumer on `<org>-infra`, and the operator holds it as the project's Owner. Every API a stack calls is enabled there too
- **One workload identity pool per trust level.** A `principalSet` is scoped to a pool, so a plan pool beside an apply pool keeps a pull request's token from impersonating apply. Release may share the apply pool by binding only the `attribute.environment/release` principal set, which the provider admits only for a release tag; that set carries no repository pin, so such a pool keeps one provider, the infrastructure repo's ([best practices][wif-best]). Pinning and the environment claim: [CI Identity](#ci-identity)
- **The member-domain restriction**: where the organization sets `iam.allowedPolicyMemberDomains` to its own customer id ([domain-restricted sharing][drs]), `<org>-infra` gets a project-level override (`allow_all`) so the federated principals can be bound. Accepted with it: that project could bind any outside principal, so only root `bootstrap/` grants there, and a grant to a person still uses the organization's domain
- **Billing**: CI's apply identity links and budgets projects on the dev billing account only; production projects are linked by hand, and a stack CI applies ignores their billing field

## CI Identity

What makes the committed CI values in [architecture.md](architecture.md#ci-configuration) safe to publish: the controls behind them, not their obscurity.

- **Pin workload identity federation to ids, not names**: the provider's attribute condition and the service account's binding check `assertion.repository_owner_id` and `assertion.repository_id`, which GitHub never reuses. A deleted repo's or org's name can be registered again ([auth security considerations][wif-gh]). Then the provider path, project id and service account email are identifiers, and Google's own examples put them in the workflow
- **Bind deploy access to the GitHub environment too**: the provider condition, or the binding for a prod deploy service account, also checks `assertion.environment == 'prod'`. The OIDC token carries the `environment` claim only for a job that declares one ([OIDC claims][gh-oidc]), so a job outside `prod`, which already can't decrypt `secrets/prod/`, can't reach the prod project either ([secrets/single-repo.md](secrets/single-repo.md#cloud-credentials-dont-come-from-sops))
- **Restrict the Firebase web API key**: it's fine in a checked-in file only while it's limited to the Firebase APIs the app calls, never the Generative Language API, with Security Rules and App Check doing the access control ([Firebase API keys][fb-keys]). Expect a public-key warning from Google or a secret-scanning alert; check the restrictions and close it with that reason

## Runtime Secrets

How a service gets the runtime secrets that [secrets/single-repo.md](secrets/single-repo.md#deployed-services) describes: the deploy job copies values from sops into Secret Manager, and the service never sees sops.

Secret Manager is one flat namespace per project, and IAM is the only thing between one service and another's secrets. What Cloud Run mounts isn't a boundary: code in `api` can take its service account's token from the metadata server and call the Secret Manager API for any secret that account may read, mounted or not.

- **One project per environment**: dev and prod secrets never share a project, so a bad grant in dev can't reach prod. A service gets its own project only when it's a separate trust boundary for more than its secrets (payments, customer keys); its secrets drop the prefix there

- **Terraform creates the secrets and grants, never the values**: one [`google_secret_manager_secret`][tf-sm-secret] per service and key, named `<service>--<KEY>` (`api--RESEND_API_KEY`), in each environment's project. No `google_secret_manager_secret_version`: Terraform state would hold the value in plaintext. Terraform reads the key names from `secrets/<env>/shared.env.sops` and each service's `secrets/<env>/<service>.env.sops`, where SOPS leaves them in plaintext
- **One runtime service account per service, never the default compute account**: the default is shared by every service in the project and often holds broad project roles ([service identity][run-sa])
- **Grants on single secrets, never the project**: each runtime account gets `roles/secretmanager.secretAccessor` on exactly its own secrets, one grant per secret, which Terraform builds from the same key lists ([Secret Manager access control][sm-iam]). `yjs`'s account has no grant on `api`'s. No runtime account holds any Secret Manager role at project level, where one grant reads every secret. A project-level grant with an [IAM condition][iam-conditions] on the name prefix (`resource.name.startsWith("projects/<number>/secrets/api--")`) is equivalent, since service names use single hyphens; per-secret grants are easier to read in a review
- **Only the deploy account can act as a runtime account**: `roles/iam.serviceAccountUser` (`iam.serviceAccounts.actAs`) on each runtime account goes to the deploy account and nobody else. Anyone with it can deploy code that runs as `mcp` and reads `mcp`'s secrets ([service account permissions][sa-actas])
- **Prove it after every apply**: the infrastructure job asks [Policy Troubleshooter][iam-troubleshoot] whether each runtime account has `secretmanager.versions.access` on another service's secret (`gcloud policy-intelligence troubleshoot-policy iam <secret> --principal-email=<account> --permission=secretmanager.versions.access`), and fails unless every answer is no. It also fails if the project's IAM policy gives a runtime account any Secret Manager role. Don't grant the job `roles/iam.serviceAccountTokenCreator` on runtime accounts to test by impersonation: that is the access you're checking for
- **Turn on Data Access audit logs for Secret Manager**: they're off by default, and with `DATA_READ` on, every `AccessSecretVersion` records which account read which version ([Secret Manager audit logging][sm-audit])
- **The deploy service account adds versions**: `roles/secretmanager.secretVersionAdder` and `roles/secretmanager.secretAccessor` on those secrets, never at project level. Reading lets `secrets-sync` skip unchanged values, and costs nothing extra: the job already holds the plaintext through the environment's age key
- **Pin versions at deploy**: `gcloud run deploy api --set-secrets=RESEND_API_KEY=api--RESEND_API_KEY:7,DATABASE_PASSWORD=api--DATABASE_PASSWORD:3`, with the versions `secrets-sync` printed. Cloud Run resolves an environment-variable secret when an instance starts, so with `latest`, instances of one revision can disagree after an update, and rolling back a revision wouldn't roll back its secrets ([Cloud Run secrets][run-secrets]). If Terraform also manages the service, the deploy job owns the secret bindings and Terraform ignores them
- **Disable old versions**: on a schedule, disable versions older than the ones the last few revisions pin. Active versions are billed, and a disabled version can be re-enabled for a rollback. The kit's `secrets-sync` only adds versions
- **Firebase Functions**: `defineSecret('RESEND_API_KEY')` reads the Secret Manager secret of that name and exposes it under the same name ([Functions secrets][fn-secrets]), so a Functions codebase uses bare names: its sync runs with `STORE_PREFIX=` (empty), and it's the only consumer in its project that does. The deploy job adds versions; nobody runs `firebase functions:secrets:set` by hand

## Encryption and Erasure

The generic rules are in [security.md](security.md#encryption-and-erasure).

- **Tink keysets wrapped by Cloud KMS**: per-subject (or per-tenant) [Tink][tink] keysets, each wrapped by the tenant's Cloud KMS key-encryption key ([envelope encryption][kms-envelope]). Store the wrapped keyset; the plaintext keyset exists only in memory
- **KMS key-version destruction is scheduled, not immediate** ([destroy and restore][kms-destroy]). For tenant-wide erasure, that delay counts toward the erasure window
- **Backups count toward the erasure window**: [Firestore backups][fs-backups], point-in-time recovery and Cloud SQL backups keep whatever the database held, wrapped keysets included. Use their longest retention, not the PITR window
- **BigQuery copies count too**: the [Stream Firestore to BigQuery][fs-bq] extension is a best-effort analytics copy that keeps rows the purge job deleted. Purge it separately, and never serve history from it

## Health on Cloud Run and Firebase Hosting

The generic rules are in [architecture.md](architecture.md#health).

- **Probes on `/health`** — a Cloud Run startup or liveness probe can use `/health`, because a dependency outage never fails it (only a failed self check answers `503`, and that replaces just the broken instance), and a request waits on a stale round for at most the [early-round budget](architecture.md#checks) (500 ms, under Cloud Run's 1-second default probe timeout) ([up, not operating](architecture.md#http-status-up-not-operating)). Never `/healthz`: Cloud Run reserves paths ending in `z` ([reserved paths][run-reserved])
- **CPU only during requests** — with request-based billing (`cpu_idle`), the background loop barely runs between requests and a cold instance has no results, which is why a stale request runs the round early ([Checks](architecture.md#checks), rule 1)
- **Build values from Cloud Build** — pass the version, build code, commit, ref and run id as substitutions into the image's build args, and from there into the binary. Give each one a default in the config's `substitutions:` block (`_RUN_ID: ''`, `_REF: ''`): a manual `gcloud builds submit` fails on an undefined substitution unless `options.substitutionOption` is `ALLOW_LOOSE`, which triggers usually set and manual builds don't. `environment` isn't one of them: the service reads it from its deploy-time configuration, so the same image moves between server environments ([versioning.md](versioning.md#stages))
- **Firebase Hosting** — `cleanUrls: true` serves `health.html` at `/health` and answers `/health.html` with a `301` to it; no rewrite is needed. Give `/health`, `/health.json` and `/health.html` each a `Cache-Control: no-store` header rule, after any broader rule that also matches them (a `**/*.@(html|json)` cache rule), and check the live headers with `curl -sI` after the first deploy. A single-page app's `**` rewrite doesn't catch them, because Hosting serves a file that exists before it applies rewrites
- **Uptime checks** — a Cloud Monitoring uptime check on `/health` alerts on the status code; one on `/health.json` with a JSONPath content matcher (`$.status` equals `pass`) alerts on the body (`/health` is HTML on a static site) (`json_path_matcher` on [`google_monitoring_uptime_check_config`][uptime-jsonpath])

## Resource History Stores

The generic rules are in [architecture.md](architecture.md#resource-history).

- **Firestore**: [go/architecture.md](go/architecture.md#resource-history--firestore). Immutability is enforced by code only: IAM is granted per database and server SDKs bypass Security Rules, so turn on [Data Access audit logs][fs-audit] and keep the BigQuery copy as tamper evidence
- **Cloud SQL for PostgreSQL**: [python/architecture.md](python/architecture.md#resource-history--postgresql)

## Activity Log

The generic rules are in [architecture.md](architecture.md#activity-log).

- **The app only emits entries**: it writes them as structured Cloud Logging entries under one log name, with `roles/logging.logWriter`, and never writes the destination itself. BigQuery's permissions can't express insert-only: streaming inserts, the Storage Write API and DML `DELETE` all need `bigquery.tables.updateData` ([BigQuery access control][bq-iam])
- **A sink routes them**: a [`google_logging_project_sink`][tf-log-sink] filtered on that log name, with `unique_writer_identity = true`, and only the sink's `writer_identity` can write to the destination. Exclude the log from the `_Default` sink so there's no second copy with its own retention ([routing][log-routing])
- **Locked log bucket**: [`google_logging_project_bucket_config`][tf-log-bucket] with the policy's `retention_days` and `locked = true`. Locking can't be undone: the retention can't change, and the bucket can't be deleted while it holds entries inside retention ([log buckets][log-buckets]). Choose the retention before locking, because it becomes the log's erasure window, and put a lien on the project
- **Or a BigQuery dataset**: grant the sink's `writer_identity` `roles/bigquery.dataEditor` on that dataset only. The app's identity gets no role on the dataset and no BigQuery data role at project level either: a project-wide `roles/bigquery.dataEditor` would let it delete entries again. Set `bigquery_options.use_partitioned_tables` on the sink. The retention is the dataset's default partition expiration (`default_partition_expiration_ms`), a dataset setting rather than a sink option

[bq-iam]: https://docs.cloud.google.com/bigquery/docs/access-control
[drs]: https://docs.cloud.google.com/resource-manager/docs/organization-policy/restricting-domains
[fb-claims]: https://firebase.google.com/docs/auth/admin/custom-claims
[fb-cookies]: https://firebase.google.com/docs/auth/admin/manage-cookies
[fb-emulator]: https://firebase.google.com/docs/emulator-suite/connect_auth
[fb-keys]: https://firebase.google.com/docs/projects/api-keys
[fs-audit]: https://docs.cloud.google.com/firestore/docs/audit-logging
[fs-backups]: https://docs.cloud.google.com/firestore/docs/backups
[fs-bq]: https://extensions.dev/extensions/firebase/firestore-bigquery-export
[iam-deny]: https://docs.cloud.google.com/iam/docs/deny-overview
[iam-propagation]: https://docs.cloud.google.com/iam/docs/access-change-propagation
[iap-audit]: https://docs.cloud.google.com/iap/docs/audit-log-howto
[iap-jwt]: https://docs.cloud.google.com/iap/docs/signed-headers-howto
[iap-programmatic]: https://docs.cloud.google.com/iap/docs/authentication-howto
[iap-reauth]: https://docs.cloud.google.com/iap/docs/configuring-reauth
[iap-run]: https://docs.cloud.google.com/run/docs/securing/identity-aware-proxy-cloud-run
[idp-blocking]: https://docs.cloud.google.com/identity-platform/docs/blocking-functions
[kms-destroy]: https://docs.cloud.google.com/kms/docs/destroy-restore
[kms-envelope]: https://docs.cloud.google.com/kms/docs/envelope-encryption
[log-buckets]: https://docs.cloud.google.com/logging/docs/buckets
[log-routing]: https://docs.cloud.google.com/logging/docs/routing/overview
[lb-serverless]: https://docs.cloud.google.com/load-balancing/docs/https/setting-up-https-serverless
[pam]: https://docs.cloud.google.com/iam/docs/pam-overview
[run-nginx]: https://docs.cloud.google.com/run/docs/internet-proxy-nginx-sidecar
[run-domains]: https://docs.cloud.google.com/run/docs/mapping-custom-domains
[run-env]: https://docs.cloud.google.com/run/docs/container-contract#env-vars
[tf-iap-run]: https://registry.terraform.io/providers/hashicorp/google/latest/docs/resources/iap_web_cloud_run_service_iam
[tf-iap-settings]: https://registry.terraform.io/providers/hashicorp/google/latest/docs/resources/iap_settings
[tf-idp]: https://registry.terraform.io/providers/hashicorp/google/latest/docs/resources/identity_platform_config
[tf-log-bucket]: https://registry.terraform.io/providers/hashicorp/google/latest/docs/resources/logging_project_bucket_config
[tf-log-sink]: https://registry.terraform.io/providers/hashicorp/google/latest/docs/resources/logging_project_sink
[tf-membership]: https://registry.terraform.io/providers/hashicorp/google/latest/docs/resources/cloud_identity_group_membership
[tf-run]: https://registry.terraform.io/providers/hashicorp/google/latest/docs/resources/cloud_run_v2_service
[tink]: https://developers.google.com/tink
[wif-gh]: https://github.com/google-github-actions/auth/blob/main/docs/SECURITY_CONSIDERATIONS.md
[ws-admins]: https://knowledge.workspace.google.com/admin/users/security-best-practices-for-administrator-accounts
[fn-secrets]: https://firebase.google.com/docs/functions/config-env#secret-manager
[gh-oidc]: https://docs.github.com/en/actions/reference/security/oidc
[run-secrets]: https://docs.cloud.google.com/run/docs/configuring/services/secrets
[sm-iam]: https://docs.cloud.google.com/secret-manager/docs/access-control
[tf-sm-secret]: https://registry.terraform.io/providers/hashicorp/google/latest/docs/resources/secret_manager_secret
[iam-conditions]: https://docs.cloud.google.com/iam/docs/conditions-overview
[iam-troubleshoot]: https://docs.cloud.google.com/policy-intelligence/docs/troubleshoot-access
[run-sa]: https://docs.cloud.google.com/run/docs/securing/service-identity
[sa-actas]: https://docs.cloud.google.com/iam/docs/service-account-permissions
[sm-audit]: https://docs.cloud.google.com/secret-manager/docs/audit-logging
[run-reserved]: https://docs.cloud.google.com/run/docs/known-issues#reserved-url-paths
[uptime-jsonpath]: https://registry.terraform.io/providers/hashicorp/google/latest/docs/resources/monitoring_uptime_check_config
[tf-iam]: https://registry.terraform.io/providers/hashicorp/google/latest/docs/resources/google_project_iam
[liens]: https://docs.cloud.google.com/resource-manager/docs/project-liens
[gcs-backend]: https://developer.hashicorp.com/terraform/language/backend/gcs
[wif-best]: https://docs.cloud.google.com/iam/docs/best-practices-for-using-workload-identity-federation
