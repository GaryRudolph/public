# Owner runbook pages

Why `personal-owner-runbook` exists and how its page came to look the way it
does. The skill holds the rules; this is the reasoning and the record.

## Problem

When a session hands the Owner commands to run (m2 step 3 in
session_01BNKwNZNMsFa8baTDBXfv9s is the example), they live only in chat.
Each reply restates the sequence with small changes, the Owner loses track of
what ran, and nothing says which version of a command is current.

## Decisions

Commands for the Owner go on one runbook page per sequence, an Artifact. Chat
refers to steps by id and links the page; it never repeats a command that's on
the page.

- **Steps** have stable ids (`P1`, `M2`, `V3`) that never renumber. A
  replaced step stays, struck through, pointing at its replacement.
- **Each step** carries: the account it runs as, a one-line why, fish blocks
  with a copy button, `Expect`, optional `If not`, the steps it waits on.
  A step whose commands depend on something not yet known says so instead of
  guessing them; the agent fills them when the gate clears.
- **Layout, in run order**: before the commands, the why, the gate and
  anything not yet known; then the commands; then, after them, what you may
  see while it runs (amber), Stop if (red), Expect (green), and the paste box.
- **Callouts** (heads-up, Stop if, Expect) show two lines at most; More opens
  the detail. Each is self-contained: it says what to look for in the output
  (the literal text) and what it means, never "3.2" or another plan reference.
- **Done steps** collapse to their title, with a Show/Hide toggle to reread them.
- **Locked steps**: until every step it waits on is ticked, a step's box and
  copy buttons are disabled and it names what it waits on. (Owner: keep this.)
- **Stop if (fail closed)**: every step that runs a command lists, in a red
  callout, the output that means run nothing further, paste and wait. It
  shows on the step and in the Next box. Covers traps the Owner can't see
  from the command, like a fish loop continuing after its first failure.
- **Output box** (not "paste": it holds images too). Cmd-V anywhere on the
  page, outside a text box, lands in the step whose command was copied last,
  else the first runnable step. A paste button can't work: the artifact
  sandbox blocks clipboard reads.
- **Results**: the Owner pastes the whole output by default, in chat or in
  the step's Output box. Send to chat stages it in the chat beside the page
  (`room.sendToClaudeSession`, 4 KiB cap, step id attached). The page saves
  the full text to db `pastes/<step>` as the Owner pastes, under a send id the
  send carries; Copy for chat is the fallback. Both name
  the step: the send's `label` (the one line the platform shows on the
  attachment) reads `M2 Analyze the prod projects: output, unclear`, and the
  copy opens `Output of M2 Analyze the prod projects (page check: ...)`.
  The page can't write the chat message itself, so the agent's reply opens
  with the step id and title too. the agent
  checks it against `Expect` and ticks the step as `agent`. The Owner may tick
  a step himself when it plainly matches; that tick is trusted and the agent
  doesn't ask for the output.
- **Checking a paste cheaply**: each step carries `checks` (stop and expect
  regexes, line by line, with an `unless`). The page runs them on the paste
  and shows a verdict on the spot. Send to chat carries only the verdict, the
  matching lines and line numbers, plus the whole output when it's under
  1.5 KB. The agent ticks an `ok` verdict without reading more; on `stop` or
  `unclear` it saves `pastes/<step>` with `ArtifactData` `out_dir`, checks the
  doc's send id against the payload's, and greps the `output` field
  (`jq -r .output | grep -n`) instead of loading it. The send can't wait on
  the save (the platform wants it called straight from the click), so it points
  at the doc only for text whose save is known to have landed; otherwise it
  keeps `output`, cut to fit with `truncated`, and the page tells the Owner. Output pasted straight into chat is
  already in context, so the page path is the one that saves it.
- **Images**: a paste can carry screenshots (pasted, dropped or picked),
  shrunk to 1600px wide in the page with no step for the Owner, then uploaded to the
  page's asset store; the send lists their URLs, the agent fetches them with
  `Artifact` read `path`, and caps it again before looking
  (`convert in.png -resize '1600x1600>' out.png`), since not every image comes
  through the page. Owner chose to keep both resizes.
- **Ticks** live in the page's db (`checks/<id>`, with who ticked and the run
  version at the time), so the agent reads them with `ArtifactData` at the
  start of a turn instead of asking. Ticks and pastes are writable by the Owner
  only (db rule `owner`), since the agent trusts them as the Owner's and a
  shared page's Contributors must not write them.
- **Change log** at the bottom; a step whose `changedIn` is newer than the
  version stored with its tick counts as not done and shows a `changed in vN`
  badge, so an in-place edit to a ticked step is seen.

## How it was built

Mocked first as a published page of m2 step 3's real commands, then
reworked over ten versions from the Owner's reads: copy buttons locked on a
waiting step, Stop if in plain words with the literal text to look for, two
lines per callout, the run order after the commands, a collapsible done
step, an Output box with a page-side check, drag and drop and ⌘V anywhere,
step-named sends. The mock's Send to chat, image upload and drag and drop
were tried by the Owner on the published page (2026-12-07); the paste check
has offline tests in the skill.

Adding the skill took the plugin's descriptions past the 6,000-character
cap ([context-budget.md](context-budget.md)), so the cap is 6,300.
