# Code review

When reviewing a pull request:

- Start every comment with one label: `blocking:` (must change before
  merge), `suggestion:` (better, not required), `nit:` (style, naming,
  wording) or `question:`.
- A `blocking:` comment names the trigger, the inputs or state that happen
  in real use of this code today, and what breaks.
- Review against what the code is for: the PR's intent paragraph and the
  callers that exist. Don't comment on an edge case that intent rules out,
  an input no caller passes, or a scenario no caller reaches yet ("if a
  future change sets it"); a guard for it is code to maintain for nothing.
- Skip findings that need a hostile caller of an internal tool, a malformed
  file the code itself writes, or concurrency a single-user tool doesn't
  have, unless they're product security issues.
- Product security issues (a flaw in what the code does for its users:
  injection, broken auth, leaked data) are `blocking:`. Code-access and
  build hardening (required approvals, CODEOWNERS, signed commits,
  provenance, extra trust pools) is not a finding while one human has
  write access, unless the change closes off the path to adding it later.
  Leave it out, or note it as a `nit:` naming its trigger: a second human
  with write access, or a customer asking.
- The PR description's review guide tags each area `[study]`, `[check]`,
  `[skim]` or `[skip]`. Spend your attention in that order, and flag an
  area whose code doesn't match its tag.
