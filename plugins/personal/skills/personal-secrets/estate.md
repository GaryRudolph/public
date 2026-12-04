# personal-secrets: estate procedures

The `<estate>-secrets` repo and its consumers. Read when the facts say
estate or consumer. The ground rules in [SKILL.md](SKILL.md) still apply;
the standard is
[`estate.md`](../personal-standards/standards/secrets/estate.md).

Contents:

- Set up a new secrets repo
- Add or edit a secret
- Grant or revoke access
- Add a consumer (repo, context)
- Wire a consumer repo's CI
- Rotate a consumer key
- Remove a consumer
- Add or remove a maintainer
- A key or value leaked

## Set up a new secrets repo

1. Agree the estate boundary and name (`<org>/<estate>-secrets`) with the Owner.
2. Copy the kit into a new private repo:
   `cp -R <this skill>/templates/secrets-repo/. <new-repo>/`.
3. The Owner generates the break-glass key offline and keeps it offline. Only its
   public key goes into `breakglass.pub` and `.sops.yaml`.
4. Add maintainer public keys to `.sops.yaml`, and set `OWNER` in the
   Makefile.
5. `make init`, then `make doctor`.
6. Walk through the standard's setup runbook for the pieces outside the
   repo: branch protection and CODEOWNERS on `src/`, `access.map`, `keys/`,
   and `.githooks/`; and the read-only Secrets GitHub App with
   `contents: read`.

## Add or edit a secret

`make src-decrypt FILE=<f>`, then the Owner edits the plaintext (or you do,
without echoing values), then `make src-encrypt FILE=<f>`. For a new file,
also add its line to `access.map`. Then `make build`, `make verify`, and
commit. The pre-commit hook refuses the commit if `src/` and `dist/` don't
pair up.

Binary files (`.p8`, `.p12`, certs, provisioning profiles) work the same
way; anything not named `*.env` is treated as binary.

## Grant or revoke access

Edit `access.map`, with groups defined above the lines that use them and no
inheritance. Then `make build`, `make verify`, and commit. `verify` fails if
anyone can decrypt a file they aren't granted.

## Add a consumer (repo, context)

1. `make mint REPO=<repo> CONTEXT=<actions|env-<name>|agents|codespaces|dependabot>`.
   Provision `actions` first; add other contexts only when a workflow there
   needs secrets. `env-<name>` is the GitHub environment `<name>`, for a deploy
   or a privileged job (`env-prod`, `env-terraform-prod`); check that the
   environment has a branch policy before granting it anything. Give `agents`
   less than `actions` where possible.
2. Grant the identity in `access.map`, `make build`, `make verify`, commit.
3. With the Owner's go-ahead: `CONFIRM_SET_KEYS=1 make set-keys REPO=<repo> CONTEXT=<ctx>`.
4. Wire the consumer (below).

## Wire a consumer repo's CI

Start from [`templates/consumer/secrets-steps.yml`](templates/consumer/secrets-steps.yml)
and keep only the narrowest decrypt step that works:

1. One key for one command: `NAME="$(make -s -C _secrets dist-decrypt-env KEY=NAME)"` on its own
   line, then `NAME="$NAME" <cmd>` (a prefix decrypt's failure wouldn't stop the step)
2. One key for one step: decrypt it into a shell variable at the top of the
   `run:` script and `export` it there; a later step decrypts it again
3. Files on disk, only when a tool needs a file: `make -C _secrets dist-decrypt FILE=<f>`

Never `$GITHUB_ENV`, `exec 2>&1` in each step that decrypts, and the
rotation a repo on the old template owes: the standard's
[secrets/README.md "Least-privilege consumption"](../personal-standards/standards/secrets/README.md#least-privilege-consumption).

The repo needs `vars.SECRETS_APP_CLIENT_ID`, `secrets.SECRETS_APP_PRIVATE_KEY`, and
its own `SOPS_AGE_KEY` in each store it uses. A job that reads an
`env-<name>` grant declares `environment: <name>`, which is what hands it that
environment's key.

## Rotate a consumer key

`make rotate REPO= CONTEXT=`, `make build`, `make verify`, commit, then with
the Owner's go-ahead `CONFIRM_SET_KEYS=1 make set-keys REPO= CONTEXT=`. The old
key stops working at HEAD once the rebuilt `dist/` is pushed.

## Remove a consumer

Remove it from `access.map`, `make build`, then `make retire REPO= CONTEXT=`
(it refuses while the identity is still granted), commit, and, with the Owner's
go-ahead, the `gh secret delete` that `retire` prints (`--app <ctx>`, or
`--env <name>` for an `env-<name>` context).

## Add or remove a maintainer

Edit the `age:` list in `.sops.yaml`, then
`sops updatekeys src/**/*.sops keys/repos.env.sops` and commit.

## A key or value leaked

1. **A consumer private key:** rotate it (above). Everything that key could
   decrypt, including in git history, is exposed, so rotate those values at
   their upstream providers too.
2. **A secret value:** revoke and reissue it at the upstream provider
   first, then update `src/`, `make build`, and commit. `git revert` doesn't
   un-leak anything.
3. **A maintainer key:** every consumer private key in `keys/repos.env.sops`
   is exposed. Remove the maintainer, rotate every consumer key, and rotate
   the secret values.
