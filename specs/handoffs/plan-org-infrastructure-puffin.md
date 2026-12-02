# Plan: an organization infrastructure standard

Status: s1, s1b and s2 done 2026-12-02; STOP for the Owner's read, then s3. The lolay/infrastructure card waits on this PR (queue `org-infra-puffin`).

## Context

The Owner is restructuring the lolay organization's infrastructure repo (`lolay/infrastructure`,
private): m11 moves every root module to `stacks/<owner>/<provider>/<name>` and puts each owner's
projects in a folder of its own; m12 cuts the hand-made grants to one (Organization Administrator)
and moves state into a project and folder of its own. Nowline's consolidation (lolay/nowline-commercial
m2) is the first product to fold in: no organization of its own, a `nowline` folder with `dev`,
`prod` and `infra` inside it, and three roots under `stacks/nowline/gcp/`.

The personal standards say almost nothing about any of this. `gcp.md` has WIF pinning, runtime
secrets and access groups; `security.md` has explicit CLI identity and "bootstrap only through
infrastructure" (about app admins); `secrets/` has the SOPS model the repo uses. Nothing says what an
organization's infrastructure repo is, how it's laid out, who may apply what, or how a new company
would stand one up. An agent adding a project or a provider today has to reverse-engineer it from
`specs/github-org.md` (3,400 lines).

Ask: change the standards so they match that repo, so a new organization can be set up the same way
(the major layout and the goals, not every detail), and decide what the standards hold versus what
the repo holds.

## The split: what the standard holds, what the repo holds

The rule: **the standard holds what would be true in any organization's infrastructure repo; the
repo holds what is true only in that one.** Project standards already win over personal ones
(core.md "Standards Precedence"), so the repo's own docs are what an agent follows inside it.

| Standard (`standards/infrastructure.md`, plus mechanics in `gcp.md`) | The repo |
| --- | --- |
| Goals and why | Names, ids, billing accounts, domains |
| The shape: `bootstrap/`, `stacks/<owner>/<provider>/<name>`, prefix = path, a trigger registry | Which stacks exist, their triggers, the guard's tables |
| The trust model: plan, apply, release and by-hand identities; OIDC only; state fences | The concrete identities, pools, fences and roles |
| The hierarchy: org, `bootstrap` folder, one folder per owner, environment folders | Which folders and projects exist |
| The one grant by hand; the operator can't be removed by a plan | The `operator.tf`, the guard's guarded list |
| What a new owner, stack, project or provider must satisfy (a checklist) | The steps: files to touch, scripts, commands, in a how-to |
| That agents propose and never apply; which classes of action need the Owner | `AGENTS.md`'s exact gated list and override protocol |
| That the repo documents how to add an owner, a stack, a project and a provider | That how-to, kept current by its docs map |

When the standard is read:
- **Setting up a new organization**, or a repo that doesn't have the pattern yet: the standard is
  the whole guide.
- **Reviewing a change** in an infrastructure repo (does a new stack or provider fit?): the
  checklist.
- **Working inside an infrastructure repo:** the repo's `AGENTS.md` and how-tos. The standard only
  fills a gap: when the repo has no how-to for what you're adding, write one in the repo, from the
  checklist, in the same PR (the docs map makes that a trigger). So the repo learns each kind of
  change once, and the next agent finds it there.

So "add a new project or provider and it just knows" lives in the repo, as the user suspected: the
how-to and the `AGENTS.md` docs map row that points to it. The standard guarantees the how-to exists
and says what it must cover.

## Findings in lolay/infrastructure (for the card below, not this repo)

- No how-to for adding an owner, a stack, a project or a provider. The nearest is `ops/setup.md`
  line 203, which still names the old `stacks/<provider>/<name>` shape, as does the README layout
  table's last generic row. m11.s11 rewrites prose; the how-to is new.
- `AGENTS.md` has no `## Docs` map (the new documentation standard). Editing `AGENTS.md` there is
  rule 9, bullet 5: a two-confirmation ask.
- Otherwise it already meets what the standard would say. Nothing in the standards contradicts it:
  WIF pinned to ids, committed non-secret CI values, SOPS for the one keyed provider, `CONFIRM_*`
  danger guards, explicit `--account` on every command.

## m1 - The standard

#### s1 - `standards/infrastructure.md` `[deep]` (done)

Provider-neutral, written as rules, one screen of gist first. Sections:

1. **Goals.** One identity domain and one cloud organization per company; products are folders,
   never organizations of their own. One privileged repo per organization holding what changes about
   once (organization, folders, projects, CI identities, IAM, DNS, the GitHub organization and its
   repos); everything inside a project stays in the workload's repo. No stored cloud keys. One grant
   by hand, everything else reviewed Terraform. A bad apply can't lock the Owner out, and can't
   reach another stack's state. Agents propose; only the Owner applies.
2. **Layout.** The repo tree and the cloud hierarchy, as two small diagrams:

   ```text
   infrastructure/
     bootstrap/                          by hand: state, CI identities, operator grants
     stacks/<owner>/<provider>/<name>/   owner = the org's name or a product's; state prefix = path
     stacks.tsv                          which event applies each stack: main, tag, manual
     OWNERS.yml                          who's told about each stack's drift
     secrets/                            SOPS: only keys for providers with no OIDC
     scripts/                            guards and lints, each with tests
   ```

   ```text
   organization
     bootstrap/      <org>-infra (CI identities, federation, quota)  <org>-state (state only)
     <org>/          shared platform projects
     <product>/      dev/  prod/  infra/
   ```

   GitHub stacks always sit under the organization's owner. A provider that isn't a cloud (GitHub,
   DNS at a registrar) is still `stacks/<owner>/<provider>/<name>`.
3. **State.** One backend for every stack, in a project and folder that hold nothing else; one
   prefix per stack; each CI identity can write only the prefixes its trigger applies; plan can't
   overwrite or delete a state. Moves change nothing live and are proven by an empty plan.
4. **CI identities and triggers.** Plan (any PR, read-only), apply (`main`, a protected
   environment), release (a release tag, its own environment), by hand (bootstrap roots, the Owner).
   Separate federation trust per level, pinned to numeric ids. A provider without OIDC gets an App
   or key, SOPS-encrypted per job scope ([secrets/single-repo.md]).
5. **Bootstrap.** The one hand grant; a first build on local state, then migrated; the operator's
   other grants in Terraform, additive only; temporary grants expire by condition, never by a second
   PR; no plan or apply through the repo may remove the operator, enforced by a check on every plan.
   Bootstrap roots stay by hand because they decide what CI may do.
6. **Changes.** Every apply follows a plan read on the PR. Guards allowlist resource types and scope
   per stack and fail closed (link `AGENTS.md` rule 12's idea, stated generically). Deletes are
   explicit and counted. Drift runs on a schedule and opens issues. Secret values never pass through
   Terraform.
7. **Agents.** What an infrastructure repo's `AGENTS.md` must gate (apply, state, import, destroy,
   decrypt, non-read API calls, tags and releases, edits to guards, workflows and agent files) and
   must refuse outright (locking the Owner out, transferring or publishing a private repo, printing
   a secret). The exact list and override protocol are the repo's.
8. **Adding things.** Checklists for a new owner, stack, project and provider (identity, state
   prefix and fence, guard arm, version pin and lock, trigger row, owners row, drift coverage, the
   docs map row), and the rule that the repo carries the how-to.
9. **Starting a new organization.** The order: domain and identity provider; cloud organization;
   the one grant; the GitHub organization and the infrastructure repo; bootstrap's passes; the
   organization's by-hand root (folders, CI's organization roles); the GitHub Apps and their SOPS
   keys; the GitHub organization stacks; the first product's folder and projects. Each step one
   line and a link to the section above.

No ids, billing accounts, domains or people from the private repos: this repo is public, and the
standard is generic. `lolay/infrastructure` is named once, as the worked example.

#### s1b - Folded in after s1, at the Owner's asks (done)

- Every change goes through `make`, the first build included; one root Makefile, `bootstrap` a `STACK`.
- A new-product checklist, ordered, in "Adding".
- "GitHub Organization": the org stack, the repos map and in-repo files, with the org's targets.
  lolay's Actions and security settings are behind them until its m10.
- `personal-repo-baseline`: merge settings are check-only on a repo an infrastructure repo manages;
  the fix goes to that repo's map.

#### s2 - `gcp.md` "Organization Foundation" `[exec]` (done)

The Google Cloud mechanics behind s1, adding only what's Google's: Organization Administrator as the
one grant and why it's the smallest that can grant the rest; the operator roles (project creator,
folder creator, org policy admin, billing user when the billing account is the organization's);
`google_*_iam_member` only, never `_binding` or `_policy`; expiry as `request.time` conditions; the
state bucket's settings; the quota project; a principal set is scoped to a pool, so one pool per
trust level; the member-domain override; Project Mover as an expiring grant. Contents line and the
`gcp.md` entry in `standards/README.md` follow.

STOP: the Owner reads s1 and s2 before the ladder changes.

#### s3 - The ladder `[exec]`

- `standards/README.md`: an "Infrastructure" entry under Core standards, with one or two rules a
  reader wouldn't guess (one grant by hand; products are folders, not organizations).
- `plugins/personal/skills/personal-standards/SKILL.md`: an index row.
- `core.md` "Standards Reference": one line; then `make -C agents cursor-core-rule`.
- `security.md` "Authorization": one link from "Bootstrap only through infrastructure" to the new
  file, for the cloud side.
- `plugins/README.md` "What the standards get right": one bullet if it earns its place, else none.
- `AGENTS.md` docs map: no new row needed; "add a standards file" already covers it.

#### s4 - Verify `[exec]`

`make -C agents validate test`; `lychee --offline` on the changed files if the baseline has it.

## Card for lolay/infrastructure (a separate session there)

`[exec]` **Add the how-to for owners, stacks, projects and providers.** A new `ops/adding-stacks.md`
(or the name the repo prefers): adding an owner (folder, environment folders, guard scope), a stack
(path, prefix, `stacks.tsv`, `OWNERS.yml`, fence in `bootstrap`, guard arm), a project (in a `tag`
stack, billing, quota APIs, the workload repo's deploy pool), and a provider (OIDC trust or SOPS'd
key, state fence, guard allowlist, version pin). Linked from the README; fixes the stale shape in
`ops/setup.md` and the README's generic row. An `AGENTS.md` `## Docs` map with the row "add an
owner, stack, project or provider: `ops/adding-stacks.md`", which is a rule 9, bullet 5 ask with two
confirmations. Sequenced after m11.s2 has merged, so it describes the shape new stacks are born in.

## Open question

Whether the standard also wants a kit (a template infrastructure repo a new organization copies,
like the secrets kit). Recommended: not now. One organization runs the pattern, and m11 and m12 are
still moving it; extract a kit after m12 lands.

## Verification

- `make -C agents validate test` green.
- A cold read: a fresh session given only `standards/infrastructure.md` and asked "set up a new
  organization like this" can name the layout, the trust levels, the one grant and the order of
  steps without opening the private repo.
- In lolay/infrastructure, after the card: a fresh session asked to "add an AWS provider stack for
  product X" finds the how-to from `AGENTS.md`'s docs map without being pointed at it.
