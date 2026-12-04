---
name: personal-secrets
description: >-
  Runs SOPS + age secrets, in a repo's own secrets/ folder or the estate's
  secrets repo: setup, adding secrets or people, key rotation, granting a
  repo access (access.map), CI wiring, Secret Manager sync, and leak
  response. Use for "set up secrets", "add a secret", "encrypt this .env",
  "give a repo access", "rotate the key", "SOPS", "age key",
  "SOPS_AGE_KEY".
---

# personal-secrets

The rules, the threat model, and when to use which strategy are in the
standard,
[`../personal-standards/standards/secrets/`](../personal-standards/standards/secrets/README.md);
read `README.md` there before first use. This skill is the procedure, plus two
tested kits that implement the standard's Makefile contracts:

- [`templates/single-repo/`](templates/single-repo/) for a private repo's own
  `secrets/` folder ([`single-repo.md`](../personal-standards/standards/secrets/single-repo.md)),
  the default.
- [`templates/secrets-repo/`](templates/secrets-repo/) for the estate repo
  ([`estate.md`](../personal-standards/standards/secrets/estate.md)).

A public repo gets neither: it uses OIDC, estate grants, or a plain GitHub
secret (the standard's "Public repos").

## Where each procedure lives

Run the facts script first; it tells you which row you're in.

| When | Read |
|------|------|
| A private repo's own `secrets/` (single repo, the default) | "Single-repo procedures" below |
| The facts say estate (an `<estate>-secrets` repo) or consumer | [estate.md](estate.md) |
| A key is due by its `minted` month in `.sops.yaml`, or the Owner asks for a break-glass drill | [rotation.md](rotation.md) |
| A key or value leaked | Single repo: "A key or value leaked (single repo)" below; estate or consumer: [estate.md](estate.md) "A key or value leaked" |
| Changing the kits themselves | [reference.md](reference.md) "The kits" |

## Ground rules

- **Never show a secret.** Don't print, echo, or paste secret values or
  private keys into the conversation, a commit, a PR, or a log. When you
  need to confirm a value, compare it (`cmp`, a hash) instead of displaying
  it. Refer to secrets by file and key name.
- **Maintainer work stays local.** Anything that reads a whole scope, the
  estate's `src/`, or `keys/repos.env.sops` needs a maintainer age key on the
  Owner's machine. Never suggest putting a maintainer key in CI.
- **Ask before anything remote or irreversible** (`make set-keys`,
  `make secrets-mint`, `make secrets-sync` outside CI, `gh secret set` or
  `gh secret delete`, pushing the secrets repo, deleting keys): a dialog
  naming the exact command, `Run it` / `Not now`, per step; a dismissed or
  declined dialog is a no.
- **Revocation isn't erasure.** Removing access or rotating a key stops
  future reads at HEAD; git history still holds old ciphertext. A value
  that may have leaked must also be rotated at its upstream provider.

## Start with the facts

```bash
bash scripts/secrets-facts.sh
```

Run it in the target repo. It reports whether that's an estate secrets repo,
a single repo with a `secrets/` folder, or a consumer; which tools and key
sources exist (names only); for a single repo, its scopes, key names,
ciphertext, cleartext on disk and deploy environments; for the estate, the
expanded `access.map`, `src/` and `dist/` inventory and registry identity
names; keyless check results; and the workflow wiring, GitHub environments
and secret names. It never prints values. Decide the next step from these
facts.

## Single-repo procedures

Run from the repo root. `FILE=` is a path under `secrets/` without `.sops`.

### Set up `secrets/` in a private repo

1. Confirm the repo is private (`gh repo view --json isPrivate`). If it's
   public, stop: the standard's "Public repos" applies.
2. Copy the kit: `scripts/secrets.sh` to `scripts/`, `secrets.mk` to the root,
   `secrets/.sops.yaml` and `secrets/README.md` to `secrets/`, and append
   `secrets.gitignore` to `.gitignore`. Add `include secrets.mk` to the
   Makefile after `SHELL := bash`, make `doctor` depend on `secrets-doctor`,
   and run `make secrets-check` in the pre-commit hook and in CI (with
   `ONLINE=1` in CI).
3. Agree the scopes with the Owner: `ci/`, one folder per deploy environment
   (each with a `deploy/<env>.env`), and one per privileged job that needs
   permissions other CI jobs mustn't have (below). Give each a creation rule
   in `.sops.yaml`.
4. Fill in public keys: the Owner's (anchor named for their GitHub login), the
   break-glass key the Owner generates offline (`&breakglass`), and the CI
   keys from `make secrets-mint` (next procedure). Fix the README's scope table.
5. `make secrets-doctor`, then `make secrets-check`.

### Add or edit a secret

1. Existing file: `make secrets-decrypt FILE=prod/api.env CONFIRM=1`. New
   file: write `secrets/<scope>/<consumer>.env` (or the binary file) directly.
   Name it for its consumer and its keys by the standard's "Naming". A value
   most consumers in the scope read goes in `<scope>/shared.env`; a consumer
   that needs a different value sets the same key in its own file, which wins.
2. The Owner edits the cleartext, or you do without echoing values. In a
   deploy environment, add a new key to the same file in every environment
   folder, or `secrets-check` fails.
3. `make secrets-encrypt FILE=prod/api.env`, then `make secrets-clean`.
4. Commit only `*.sops`; the gitignore refuses the cleartext.

Encrypting needs only public keys, so anyone can add a value. Decrypting a
file you only need in code is wrong: use `make -s secrets-env FILE= KEY=`.

### Add or remove a person

Add: their public key goes into the rules for the scopes they may open
(developers get `dev/` only), then `make secrets-updatekeys SCOPE=<scope>` for
each, run by a maintainer. Remove: delete the key from those rules, then
`make secrets-updatekeys SCOPE=<scope> ROTATE=1`. If their key may have
leaked, rotate the values it could open at their providers too.

### Mint a CI or environment key

1. With the Owner's go-ahead: `make secrets-mint CONTEXT=<ctx> CONFIRM_MINT=1`,
   where `<ctx>` is `actions` (repo-level, opens `ci/`), `env-<env>` (the
   GitHub environment `<env>`, opens the `<env>/` scope), or `agents`,
   `codespaces`, `dependabot`. The private half goes straight to GitHub;
   nothing is written to disk.
2. Add the printed public key to its scope's rule as `&<ctx>` (dashes become
   underscores), then `make secrets-updatekeys SCOPE=<scope>` and commit.
3. For an `env-<env>` key, make sure the GitHub environment has a deployment
   branch policy before anything sensitive goes into its scope.

Rotating a CI key is the same: mint again (it overwrites the GitHub secret),
swap the public key, and run updatekeys with `ROTATE=1`.

### Give a privileged job its own scope

When one CI job needs permissions the others mustn't have, such as
`terraform apply` against `terraform plan`:

1. Create a GitHub environment for it (`terraform-prod`) with a branch policy
   (`main` only), and required reviewers where the plan allows.
2. Add a scope with the same name to `.sops.yaml` and mint `env-terraform-prod`.
3. Put the job's write credentials in `secrets/terraform-prod/<consumer>.env`;
   the read-only ones the plan job uses stay in `ci/`.
4. The job declares `environment: terraform-prod`. Its cloud access comes
   from OIDC, bound to that environment's claim, not from sops.

### Wire CI

Start from [`templates/single-repo/ci-steps.yml`](templates/single-repo/ci-steps.yml)
and keep the narrowest step that works: one value for one command
(`make -s secrets-env FILE= KEY=`), then one value for one step (decrypt into
a shell variable and `export` it inside that step), then
`make secrets-decrypt FILE=` for a tool that needs a file, with
`make secrets-clean` in an `if: always()` step. `SOPS_AGE_KEY` goes on the
step, never the job.

### Wire a service's deploy

1. Infrastructure code creates one Secret Manager secret per key the service
   reads, named `<service>--<KEY>`, with no value, and grants the service's own
   service account read access to exactly those. The keys are the ones in
   `secrets/<env>/shared.env.sops` plus `secrets/<env>/<service>.env.sops`;
   their names are plaintext.
2. The deploy service account gets `secretVersionAdder` and `secretAccessor`
   on those secrets, and is the only principal with `serviceAccountUser` on
   the service's runtime account. The service never runs as the default
   compute account, and no runtime account holds a Secret Manager role on the
   project. Add the Policy Troubleshooter check from `gcp.md` "Runtime Secrets"
   to the infrastructure job, and turn on Secret Manager's Data Access audit
   logs.
3. The deploy job declares `environment: <env>`, loads `deploy/<env>.env`
   (which sets `GOOGLE_CLOUD_PROJECT`), and runs
   `make -s secrets-sync ENVIRONMENT=<env> SERVICE=<service> CONFIRM_SYNC=1`.
   It prints `KEY=<service>--KEY:<version>,...` for
   `gcloud run deploy --set-secrets`. A Firebase Functions codebase reads
   secrets by bare name: run its sync with `STORE_PREFIX=` set to empty.
4. A value the service shares with another repo is `@estate` in its file or
   in `shared.env`; check out the estate's `dist/` to `_secrets/` before the
   sync.

After changing `shared.env` in a deploy environment, redeploy every service in
that scope: each one picks the new value up only at its own sync.

### Move a value to the estate

When a second repo needs a value: add it to the estate's `src/<scope>/`,
grant both repos in `access.map`, `make build`, and wire both repos' CI to the
estate copy (`@estate` in a service file or `shared.env`). Then delete it from this repo's
`secrets/` in the same change set.

### Before making a private repo public

Move every value in `secrets/` to the estate, rotate each one at its
provider, then delete `secrets/`; why deleting alone isn't enough is the
standard's "Public repos".

### A key or value leaked (single repo)

1. **A CI or environment key:** mint a replacement, remove the old public key,
   updatekeys with `ROTATE=1`, and rotate every value that scope holds at its
   provider, including signing certificates.
2. **A value:** revoke and reissue it at the provider, replace it in every
   file that holds it, encrypt, commit, and redeploy.
3. **A person's key:** remove it (above) and rotate the values its scopes
   held.
