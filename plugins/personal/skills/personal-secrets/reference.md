# personal-secrets reference

Maintainer notes on the kits this skill ships. Not needed to run a
procedure.

## The kits

`templates/single-repo/` implements the single-repo contract: `secrets.mk`
wraps `scripts/secrets.sh`, which runs under macOS's bash 3.2, parses the
kit's `.sops.yaml` layout (anchors named for identities), and checks
recipients from SOPS's plaintext metadata, so `secrets-check` needs no key.
`secrets-sync` targets Google Cloud Secret Manager; for AWS or Azure, adapt
its store calls. `tests/test-single-repo.sh` exercises every single-repo
flow in SKILL.md with stub `gh` and `gcloud`.

`templates/secrets-repo/` implements the estate contract, and
`tests/test-kit.sh` exercises every flow in estate.md in a sandbox. Both
tests need `sops` and `age`, and skip without them. The estate kit meets the
two constraints in the standard's
[estate.md "Reference implementation"](../personal-standards/standards/secrets/estate.md#reference-implementation)
(`build.sh`'s `--config /dev/null` and temp file, and bash 3.2).

The kit also carries `verify` (grants, denials, and freshness, checked with
each consumer key), `retire`, a keyless `check.sh` shared by the hook and
CI, and `dist/` cleanup when a file leaves `access.map`.
