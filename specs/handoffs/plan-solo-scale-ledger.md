# Plan: solo-scale guidance for code access and builds

Status: proposed, waiting on the Owner's go and any overrides (C-items below).

## Goal

Lolay runs with one engineer holding sole access to most repos, maybe one or
two trusted engineers later. The standards should favor what one person can
maintain, and keep code-access and build security minimal in reviews and plans,
provided each deferred control has a cheap path to turn on later and no change
closes that path.

## The split that makes this work

- **Product security does not scale with headcount.** Authn, authz, tenant
  isolation, input validation, runtime secrets, encryption, logging hygiene
  (security.md as written). Attackers don't care how big the team is. Stays at
  full strength, `[security]` findings still go to the Owner.
- **Code-access and build security scales with the number of humans who can
  write.** Required approvals, CODEOWNERS, separation of duties, two-custodian
  break-glass, environment reviewers, signed commits, SLSA provenance, action
  allowlists, extra trust pools. With one human these protect against nobody
  (Scorecard calls review "infeasible" for one-participant projects; OSPS puts
  non-author approval at Level 3). They become defaults when a trigger fires.
- **Two threats stay real at n=1, and get day-one controls**: account takeover
  and supply chain / agent misuse (prompt injection, a compromised action).

## Proposed guidance: new `standards/solo-scale.md`, plus one core.md bullet

core.md, Core Preferences:

> **Build for one maintainer, with a path to more** — code-access and build
> controls match the number of people who can write; keep the day-one floor,
> defer the rest to its trigger, and never close the path to it. solo-scale.md

`solo-scale.md` sections:

1. **Day-one floor** (cheap, hard to retrofit):
   - Passkeys or security keys on GitHub, Google and the registrar; recovery
     codes stored offline.
   - No long-lived cloud keys: OIDC/WIF pinned to numeric ids,
     `iam.disableServiceAccountKeyCreation` on.
   - No plaintext secrets in git (SOPS + age); push protection where it's free
     (public repos). Private repos rely on SOPS lint until a second committer
     (Secret Protection is a paid per-committer add-on).
   - Default branch: no delete, no force-push; release tags immutable; PR
     required with **zero** approvals and CI as the required check, admins
     bypass. Protects against agent mistakes, costs nothing.
   - Workflows read-only by default, writes per job; third-party actions pinned
     (Dependabot keeps them current). Watch GitHub's workflow lockfiles
     (reported GA 2026-10-28, CLI pre-1.0) as a replacement for hand SHA pins.
   - Agent workflows never combine untrusted input, secrets and write or
     network reach (Rule of Two / lethal trifecta): no cloud identity in agent
     workflows, deploys in separate workflows, "Actions can approve PRs" off.
   - Prod in its own project; access and config in code (Terraform), so
     tightening later is a PR.
   - Agents propose, the Owner merges and applies (already in place).
2. **Deferred, each with its trigger and tightening path** (table): required
   non-author approval and CODEOWNERS (second human with write access; ruleset
   toggle); separation of duties on IaC grants (same); second break-glass
   custodian (a trusted second person; until then two accounts or two copies
   held by the Owner in separate places); environment required reviewers
   (second human, and Enterprise for private repos); signed commits
   (compliance ask or second committer); SLSA Build L2 attestations (shipping
   binaries or images others install; Enterprise Cloud for private); action
   allowlist policy; separate release trust pool; Secret Protection add-on;
   SOC 2 / MVSP (first customer who asks).
3. **One-way doors to get right early**, the "don't paint into a corner" test:
   secrets in history (rotate, a rewrite doesn't reach forks or caches);
   public vs private; repos in an org, not a personal account; identity domain
   and cloud org from day one; identity keyed on `iss`+`sub`; no shared
   accounts or credentials (each human and each bot its own identity, CI never
   a person's account); immutable resource locations (Firestore, project ids);
   grants made by hand outside IaC; IAM bindings that replace members.
4. **In reviews**: a finding that only asks for a deferred control is declined
   in one line naming its trigger, not escalated as `[security]`. A finding
   that a change breaks the floor or closes a tightening path is `[security]`
   and goes to the Owner as today.
5. **In plans**: no steps that add deferred controls before their trigger. A
   step that touches access, CI identity or release adds one line,
   `Tightening path: <what turns on, where>`, or says none is needed.
6. **Upkeep**: one maintainer pays for every script, guard and workflow
   forever. Prefer a platform setting to a home-grown check; a new guard needs a
   test and a named threat at current scale. Spend novelty sparingly (boring
   tech, managed services).
7. **When a second person joins**: the checklist that flips the deferred table
   (ruleset approvals, CODEOWNERS, SoD, break-glass custodian, Secret
   Protection, rotation on their exit).
8. **Agent review is not a second person**: useful extra check; never let an
   agent's approval satisfy a required approval while the Owner is the only
   human.

## Conflicts found and proposed resolutions

| # | Rule | Conflict | Proposal |
|---|------|----------|----------|
| C1 | review-agent.md (Giving feedback; "Tier each finding", "Fix what's real", "The agent decides"): every security finding is `blocking:` and waits for the Owner | Escalates "add CODEOWNERS / pin this / add reviewers" findings, the noise the Owner wants gone | Scope to product security, the floor, and closed tightening paths; deferred-control findings follow solo-scale.md "In reviews" |
| C2 | personal-repo-baseline `templates/copilot-instructions.md`: "Security issues are always `blocking:`" | Same, for Copilot | Same scoping, one line pointing at the trigger rule |
| C3 | security.md Authorization, "Break-glass lives at the IdP": two admin accounts held by different people | Impossible at n=1 | Two accounts, separate security keys, one held offline, until a trusted second person; then a second custodian |
| C4 | security.md "Separation of duties where staffing allows" | Already scaled; no trigger named | Name the trigger (second human with write access), link solo-scale.md |
| C5 | gcp.md Break-Glass: two or more super admins; SoD on access-group PRs | Same as C3/C4 | Same wording |
| C6 | infrastructure.md GitHub Organization: two org owners including a second person; allowed-actions allowlist; SHA pins on every action | Second person doesn't exist; allowlist is upkeep | Second owner account held by the Owner until a trusted second person; allowlist deferred; SHA pins on third-party actions (GitHub's own may use tags), lockfiles as the watch item |
| C7 | infrastructure.md "Requiring PRs is per repo… a solo repo can still take a direct push" | Research floor says require PR (zero approvals) + CI, admins bypass | Make zero-approval PR + required CI the repo baseline where the plan supports rulesets; admin bypass keeps the escape hatch |
| C8 | infrastructure.md CI Identities: plan, apply and release pools | Release pool is extra setup for a new org | Keep plan/apply split (agent-written PR code must not reach apply: an agent threat, not a team one); separate release pool deferred for new orgs. lolay/infrastructure keeps what it has |
| C9 | secrets/README.md "Break-glass is held offline in two copies, by two people" | n=1 | Two copies in separate places by the Owner until a trusted second person |
| C10 | secrets/README.md rotation every 9 months for keys only the Owner holds | Calendar upkeep with little gain at n=1 | Owner-only keys rotate on event (leak, device loss) and with the 12-month break-glass drill; CI and environment keys keep their schedule |
| C11 | secrets/estate.md setup and personal-secrets estate.md: "Protect `main`; CODEOWNERS on `src/`…" | CODEOWNERS with one owner is a no-op | Ruleset floor now; CODEOWNERS at the second-human trigger |
| C12 | personal-secrets SKILL.md, "required reviewers where the plan allows" on privileged environments | Self-approval only at n=1 | Branch policy now; reviewers at the trigger. Public repos' publish environments keep required reviewers (free there, one click per release) |
| C13 | codebase-review.md severity: `high` includes "a security hole" | A missing deferred control could be registered `high` | A missing deferred control isn't a hole: at most `info` with its trigger, unless the trigger has fired |
| C14 | review-agent.md: an agent approval that counts toward a required approval "satisfies the ruleset" | Fine as a fact, but invites a two-person rule met by an agent | Add: don't configure that while the Owner is the only human |
| C15 | security.md "Regular Security Tasks" generic list | Unbounded at n=1 | Point at the solo-scale calendar: yearly drill and access review, Dependabot weekly |

Not conflicts, kept as is: product security in security.md; "Agents in the
Infrastructure Repo" (agent controls, not team controls); explicit CLI identity;
public-repo fork rules; deletion protection and additive IAM (one-way-door
protection); drift routing (already built at Lolay).

## Steps

#### s1 - [deep] Write solo-scale.md and the core.md bullet
Regenerate the Cursor rule (`make -C agents cursor-core-rule`).

#### s2 - [exec] Apply C1-C15
Edit each file named above; link back to solo-scale.md rather than repeating it.

#### s3 - [exec] Docs map
standards/README.md entry; plugins/README.md "What the standards get right"
line if it fits; core.md Standards Reference list; personal-standards
SKILL.md if it lists files.

#### s4 - [fast] Validate and ship
`make -C agents -j4 -O validate test`, then draft PR via `personal-ship-pr`.

One PR, one session: it's one coherent rule change.

## Sources

- OpenSSF OSPS Baseline: https://baseline.openssf.org/versions/2026-08-28-checklist.md
- OpenSSF Scorecard checks: https://github.com/ossf/scorecard/blob/main/docs/checks.md
- GitHub rulesets: https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/available-rules-for-rulesets
- GitHub environments (reviewers on private repos need Enterprise): https://docs.github.com/en/actions/reference/workflows-and-actions/deployments-and-environments
- GitHub Secret Protection pricing: https://github.blog/changelog/2025-03-04-introducing-github-secret-protection-and-github-code-security/
- Workflow lockfiles: https://github.blog/changelog/2026-10-28-github-actions-workflow-lockfiles-are-generally-available
- tj-actions compromise: https://www.cisa.gov/news-events/alerts/2025/03/18/supply-chain-compromise-third-party-github-action-cve-2025-30066
- CISA phishing-resistant MFA: https://www.cisa.gov/MFA
- GCP secure-by-default orgs: https://cloud.google.com/resource-manager/docs/secure-by-default-organizations
- Latacora SOC 2 Starting Seven: https://www.latacora.com/blog/2020/03/12/soc2-starting-seven/
- SLSA levels: https://slsa.dev/spec/v1.0/levels ; GitHub artifact attestations: https://docs.github.com/en/actions/concepts/security/artifact-attestations
- Choose Boring Technology: https://mcfunley.com/choose-boring-technology ; One person framework: https://world.hey.com/dhh/the-one-person-framework-711e6318
- Agentic CI risk: https://www.microsoft.com/en-us/security/blog/2026/06/05/securing-ci-cd-in-agentic-world-claude-code-github-action-case ; https://simonwillison.net/2025/Jun/16/the-lethal-trifecta/
- Removing sensitive data: https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/removing-sensitive-data-from-a-repository
