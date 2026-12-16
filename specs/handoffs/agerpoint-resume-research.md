# Handoff: Agerpoint resume research

Paste everything below the line into an agent session that can reach
Agerpoint's email, Slack and the `agerpoint` GitHub org. It returns one
Markdown report; paste that report back into the resume session, which uses it
to write the Agerpoint entry in v9.

---

You're researching my tenure as VP Engineering at Agerpoint so I can write the
Agerpoint entry on my resume. You're gathering facts, not writing the resume.
Read only: send no messages, open no issues, change nothing.

## What the resume needs

Two versions use this entry:

- **Default (VP Eng / CTO):** scope, outcomes, business impact, how the org
  changed under me.
- **Hands-on (Engineering Manager at an AI lab like Anthropic):** what I built
  or reviewed myself, the technical depth of the ML and data work, and how the
  team uses AI coding agents.

Find evidence for each of these. Where it doesn't exist, say so: a "not
found" helps as much as a find.

1. **Scope.** My start date (month and year). The number of engineers and
   other reports now and when I started, how many teams there are and what each
   one owns, and who reports to me directly (titles only). Contractors and
   offshore staff counted separately.
2. **Shipped work.** Products, features and platform changes that reached
   customers since I started, each with its ship date and the team that built
   it. Mark what I drove or decided, as opposed to what was already in flight
   when I arrived.
3. **Agerpoint Capture for Meta AI Glasses.** Shipped, in beta or still in
   development? Pilot status (growers, crops, regions, number of users), any
   usage numbers, and the timeline and status of the Meta AI Glasses Impact
   Grant. Is "first agriculture app to integrate with AI glasses" still
   accurate and safe to say publicly?
4. **ML and data numbers.** Anything measured: processing time from scan to
   insight, cost per acre, per tree or per scan, model accuracy (yield,
   disease, carbon, biodiversity), volumes processed (acres, trees, scans,
   TB), uptime, and before/after values for anything that changed under me.
5. **AI coding agents.** Do engineers use Claude Code, Cursor, Copilot or
   Codex, and since when? Did I introduce or standardize it? Look for agent
   trailers or co-author lines in commits and PRs (`Co-Authored-By: Claude`,
   `Assisted-by:`, bot authors) and give the share of merged PRs that carry one
   per month, by repo, across the org. Note any shared agent rules
   (`AGENTS.md`, `CLAUDE.md`, `.cursor/rules`) and when they appeared.
6. **Delivery metrics.** Deploy frequency, PR cycle time (open to merge),
   lead time and incident counts, ideally a before/after around my start date
   and around the agent rollout. Compute from GitHub where you can, and show
   the method.
7. **Org and process changes I made.** Reorganizations, hires (titles, not
   names), processes added or removed (planning, review, on-call, design
   reviews), infrastructure or vendor changes, and cost savings.
8. **Customers and business impact.** Named customers or segments the
   engineering work enabled, revenue or contract figures tied to it, and
   partnerships (Meta, equipment makers). Mark each as public or confidential.
9. **Anything I'd be proud of that isn't above:** a hard migration, an outage
   handled well, a hire who grew, an award, a press mention or a talk.

## How to report

One Markdown file, `agerpoint-resume-research.md`, in this shape:

```markdown
# Agerpoint resume research (as of YYYY-MM-DD)

## Summary
Five lines: the strongest facts for a resume, each with its number.

## Findings
### 1. Scope
- <fact> — Source: <repo/PR link, Slack channel and date, or email subject and date> — Confidence: high | medium | low — Public: yes | no | ask
...one subsection per item above, 1 to 9...

## Candidate resume bullets
Six to ten draft bullets, each one claim with one number, and the findings it
rests on (by item number). Mark each one Default, Hands-on or Both.

## Gaps
What you couldn't find or couldn't verify, and who or what would know.

## Method
The sources you searched, date ranges, and how you computed each metric.
```

Rules for the report:

- **Every fact has a source and a confidence.** No estimate without the word
  "estimate" and how you got it.
- **Mark anything confidential.** Customer names, revenue, contract values,
  unreleased products and internal metrics are `Public: no` or `ask` unless
  they appear in a press release, on the website or in a public talk. The
  resume is shared outside the company.
- **No personal data about other people.** Use titles, not names, for
  employees, and leave out performance, compensation and HR matters entirely.
- **Quote sparingly.** Paraphrase internal messages; quote only public
  material.
- **Don't round up.** If the numbers are 38 engineers, say 38, not "40+".
