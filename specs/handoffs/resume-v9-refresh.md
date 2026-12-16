# Resume v9 refresh

Working draft for v9 of `resume/Gary-Rudolph-Resume-v8.docx`. Three parts: the
Agerpoint rewrite, a new open source section, and a review of the whole resume
for VP Eng / CTO (startup), VP / Director (big tech) and EM (Anthropic-type)
roles. `[brackets]` are facts only Gary has. Comes out of the repo before the
PR is marked ready.

## 1. Agerpoint

The v8 entry describes the product and the grant, not what Gary changed. It has
no team size, no outcome, and the one engineering bullet is a scope list. For
an AI lab or a CTO search, the story to tell is: he runs an applied-ML org
(3D vision, remote sensing, multimodal field capture), shipped a first-of-kind
product on new hardware, and runs engineering agent-first.

Proposed, in the existing Business / People / Engineering layout:

**Agerpoint, VP Engineering** · Ag Tech · 2026–Present
AI spatial intelligence platform: 3D digital twins of crops, forests and
natural systems from phone, drone, LiDAR and wearable capture

- **Business**
  - Run engineering for a platform that turns field capture into yield
    prediction, disease assessment, carbon and biodiversity measurements for
    [growers, food companies, carbon buyers]
  - Won Meta's AI Glasses Impact Grant (Catalyst tier, one of five) to bring
    the platform to wearables; pilots in California grapes, berries and tree
    fruit
- **People**
  - Lead [N] engineers across [N] teams: web and mobile, ML and computer
    vision, remote sensing and data pipelines, equipment integrations
  - [Made AI coding agents the default workflow: N% of PRs agent-authored,
    standards and review gates encoded once and loaded in every session,
    cycle time from X to Y]
  - [One hire or reorg outcome, e.g. hired a Head of ML, merged two teams]
- **Engineering**
  - [Built / Shipped] Agerpoint Capture for Meta AI Glasses on the Meta
    Wearables Device Access Toolkit, the first agriculture app on AI glasses:
    hands-free video and voice field notes, transcribed and analyzed in
    Agerpoint Cloud
  - [One ML or pipeline number: scan-to-insight time, cost per acre or per
    tree, model accuracy, acres or trees processed]

The agent-workflow bullet is the one that matters most for Anthropic. Only
keep it if it's true at Agerpoint; if the agent work is only in the open source
projects, drop it here and let section 2 carry it.

## 2. Open source: hands-on, agent-forward

Put this on page 1, directly under the summary. A VP resume applying for EM
gets read for "will he still build?", and this answers it before the reader
reaches the 500-person org.

Layout: reuse the Patents section's format (a borderless three-column table,
one line per row), so it costs four lines plus a heading and already matches
the document. Name and link on the left, one clause on the right, no bullets.

**Open Source, agent-forward** · 2026

| | | |
| --- | --- | --- |
| **Agent operating model** | Standards, skills and a plan orchestrator that Claude Code, Codex, Gemini and Cursor load; parallel agent sessions behind a merge gate, 200+ PRs | github.com/GaryRudolph/public |
| **Nowline** | Mermaid for roadmaps: a text DSL rendering to SVG, PDF, PowerPoint and MS Project, driven by agents over MCP | github.com/lolay/nowline |
| **triage** | Go CLI: declarative environment doctor, checks prerequisites before an agent or CI trusts a build | github.com/lolay/triage |
| **ghx** | Go CLI: clones and keeps every repo in a GitHub org current, safe with local work | github.com/lolay/ghx |

If the right column wraps in Word at 10pt, drop the URL column and hyperlink
the names instead; that gets it to exactly four lines. An even tighter
fallback is a single run-in paragraph ("Open source (2026): agent operating
model for Claude Code and Codex; Nowline, Mermaid for roadmaps over MCP;
triage and ghx, Go developer CLIs"), but it loses the scan-ability.

Add one clause to the summary that points here, e.g. "Still hands-on: builds
agent-first developer tooling in open source."

## 3. Review

### The structural call: two variants, not one

Decided: the **default** resume targets VP Eng / CTO (startup) and VP /
Director (big tech). A **second, hands-on** variant targets EM at a company
like Anthropic. One resume can't sell both "VP of 500" and "EM": for EM, a VP
resume reads as over-leveled and hands-off. Keep one source and cut two PDFs:

| | Exec (VP / CTO / Director) | EM (Anthropic-type) |
| --- | --- | --- |
| Lead with | Scale, outcomes, turnarounds | Open source, agents, recent hands-on work |
| Summary | Org size, P&L-adjacent wins | "Engineering leader who still ships", AI depth |
| Granular / Premise | Full | 2–3 lines each, scale as context |
| Skills line | Omit | Keep: Rust, Swift, Go, TypeScript, Python, AWS/GCP |
| Length | 2 pages | 2 pages |

For Anthropic specifically: they hire EMs who can review the code, and they
read for judgment and writing. The open source section and the Muon Rust and
deploy-to-orbit bullets are the evidence. Nothing currently says anything
about safety, reliability or responsible rollout; Muon's ITAR work and
staged orbital deploys are the closest, so frame them that way in the EM cut.

### Fix first (all variants)

1. **Length.** Five pages; cut to two. Collapse everything before 2007 into one
   line ("Earlier: Intuit, eHarmony, Sprint Nextel, Teradyne; Lolay consulting
   2000–2004"). Cut Citysearch and eHarmony to two bullets each. Keep the 2022
   talk and drop the pre-2010 conferences, or keep one Oracle OpenWorld as
   "Selected talks".
2. **Summary.** "Expert transforming culture, scaling engineering excellence"
   could be anyone's. Name the proof: 5 to 500 engineers, two satellites in
   18 months, $1M to $20K/month cloud, 22 teams merged in a year, hands-on
   agent work today. Missing a final period too.
3. **Phone number in a public repo.** The PDF and DOCX in `resume/` are on
   public GitHub with phone and email. Scrapers will find them. Keep the
   public copy to email and LinkedIn; put the phone on the copy you send.
4. **Activities, not outcomes.** Cut or quantify: "Enabled active software
   design review processes", "Rolled out better engineering tooling for SSO,
   IAM and VPN", "AWS, Python, React, Swift, Kotlin technologies", "Leveraged
   the existing Optimal Ticketing infrastructure". Each bullet should end in a
   number or a shipped thing.
5. **Performance-management bullets.** "Respectfully addressed low
   performance" (Muon) and "respectfully addressing staff that didn't align"
   (Premise) read defensive. Keep one, framed as the result: "Reset the bar on
   two teams; [retention or delivery outcome]".
6. **The unattributed quote.** "Gary is known for building trusted..." on page
   4 has no name. Attribute it (name, title, company) or cut it.

### Typos and accuracy

- Muon: "GibHub" → GitHub; "Ready to launch a 3rd mission" is stale by Dec
  2026: did it launch?
- Premise: "performed a rewrite and from Amazon to Google Cloud" (stray
  "and"); "productively" → productivity.
- Citysearch: "Launched a Month 1 application for iPad" is unclear (launch-day
  app?).
- eHarmony: "while waiting the nightly match" → waiting for; the MuleSoft
  bullet claims gains over JBoss and WebLogic right after switching JBoss to
  WebLogic. Reads as a contradiction.
- Granular title: resume says SVP Technology, the long bio says SVP Product
  Development. Pick one; recruiters cross-check LinkedIn.
- Climate: "100 engineers across 5 offices" then "restructured all 250
  engineers". Say which you led and which you influenced.
- Three separate Lolay entries (2000–04, 2010–14, 2023–24). Fine for the
  exec cut once pre-2007 collapses; in the EM cut, Lolay becomes the through
  line that leads into the open source section.

### Format

- Each role is a two-column Word table (9 tables). Most ATS cope; Workday and
  older Taleo sometimes merge the label column into the bullets. Test the PDF
  by pasting it into a plain-text editor; if "Business" lands mid-sentence,
  switch the labels to bold run-in text.
- The Business / People / Engineering labels are a real strength for exec
  readers. Keep them.
- Strongest numbers to keep prominent: $1M → $20K/month (Premise), $3.50 →
  $0.50/acre (Granular), two spacecraft in under 18 months and biweekly
  deploys to orbit (Muon), 3-month → weekly releases (Citysearch), 22 teams
  merged in one year and $150M SaaS folded into a $10B business (Granular),
  6,000 TPS at 60 ms (eHarmony).

## Next

1. Gary runs `specs/handoffs/agerpoint-resume-research.md` in an Agerpoint
   agent session and pastes its report back here.
2. Fill section 1 from the report, choosing only `Public: yes` facts.
3. Build v9: the default (VP Eng / CTO) in the existing DOCX layout and the
   hands-on EM variant as a second file, both exported to PDF. Then update
   `resume/README.md` and `user-manual/README.md` per the AGENTS.md docs
   table.
