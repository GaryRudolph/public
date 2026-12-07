---
name: personal-owner-runbook
description: >-
  Hands the Owner commands to run by hand as a runbook page: steps with copy
  buttons, Stop if and Expect, gates, ticks, and an Output box the agent
  reads. Use for "give me the commands", "what do I run", "instructions I
  can check off", or any sequence that is the Owner's to run.
---

# 📋 personal-owner-runbook

When the Owner has to run commands by hand, they go on one page per
sequence, not in chat. Chat restating a sequence each turn is how the Owner
loses track of what ran and which version of a command is current. The page
holds every command once; chat names step ids.

Use it for three or more commands, or for any command whose output decides
what comes next. A command that starts something and the command that
watches it (a workflow dispatch and `gh run watch`, a deploy and its status,
a job and its log tail) count as one. Fewer than three with nothing to stop
for stay a fish block in chat (core.md "Write shell commands for me in fish").
[`reference.md`](reference.md) has the row schema and the fallback; read it
before the first row write.

## 1. Publish the page

1. Load `artifact-capabilities`, copy
   [`templates/runbook.html`](templates/runbook.html), set its `<title>` to
   `<topic> Runbook` (the tag names the artifact; the page shows
   `meta/run.title`), and publish it as an Artifact with the capabilities in
   reference.md "Capabilities" (the db rules keep the commands writable by
   editors only, and the ticks and pastes by the Owner only). One page per sequence; a new sequence is a new page.
2. Write the rows with `ArtifactData` `batch`: `meta/run`, `phases/*`,
   `steps/*`, `log/*` (reference.md "Rows"). Every later change is a row
   write, never a republish.
3. Link the page in chat and in the plan or handoff the sequence belongs to.

Where the harness has no Artifact tool, read reference.md "Without an
Artifact tool".

## 2. Write each step

- **Ids never change.** `P1`, `M2`, `V3`: a letter for the phase, a number
  in order. A step that's replaced stays, with `superseded` naming its
  replacement. Insert with a suffix (`M1a`), never renumber.
- **Commands are complete.** fish, the account on every command (core.md
  "Name the account on every CLI command"), every value filled in. A
  command you can't write yet (it depends on a merge, an id, an output) is
  `pending` text saying when you'll write it, never a guess.
- **`after`** lists the steps it waits on. The page locks the step, its box
  and its copy buttons until they're ticked.
- **Stop if, on every step that runs a command.** Fail closed: what in the
  output means run nothing further. `short` is two lines at most and names
  the literal text to look for (`blockers:`, `to destroy`, `ERROR:`) and
  nothing else: no plan section numbers, no step references the page doesn't
  show. `items` say what each one means and can carry an example. Name the
  traps the command hides, such as a fish loop running on after its first
  failure.
- **Expect** is the success case in literal terms, two lines at most.
- **Heads-up** (`note`) is what the Owner may meet while it runs: a prompt
  to answer, a slow step.
- **`checks`** are regexes the page runs on a paste, line by line: `stop`
  (with an optional `unless`) and `expect`. They report matches; they
  decide nothing (core.md "Facts in script, judgment in agent"). Keep them
  loose enough not to miss a real failure.

## 3. In chat

- **Never repeat a command that's on the page.** Name the step id and title
  and link the page. A new or changed command goes on the page first: bump
  `meta/run.version`, set the step's `changedIn`, add a `log` row. Then chat
  names the id.
- **Read the ticks first.** At the start of each turn while a runbook is
  open, `ArtifactData` `list` of `checks`: a tick `by: "you"` is the
  Owner's, trusted as is, and you don't ask for its output. Each tick
  stores `v`, the run version when it was made; a tick whose `v` is older
  than its step's `changedIn` doesn't count (the page shows the step as not
  done, with a "changed" badge).
- **Open each reply about output with the step id and title.**

## 4. Reading output

The page's Send to chat stages a payload: `step`, `verdict` (`ok`, `stop`
or `unclear`), `stopHits` (label, line number, text), `expectMissing`,
`lines`, `output`, `images`, and, when the page saved the full text,
`sid` and `fullOutputDoc`. `output` is whole when it's under 1.5 KB and the
text was saved; when the save failed the page sends `output` cut to fit with
`truncated: true`, and no `fullOutputDoc`.

- **`ok` with no stop hits:** judge the payload and, if it holds, write
  `checks/<id>` as `{by: "agent", v: <meta/run.version>, at}`, over a
  stale `by: "you"` tick too (its `v` older than the step's `changedIn`),
  never over a current one. Don't load the full output.
- **`stop` or `unclear`:** `ArtifactData` `get` of `fullOutputDoc` with
  `out_dir`. The doc holds one send's paste, so first check that
  `jq -r .sid <file>` equals the payload's `sid`; if it doesn't, it is
  another send's, so don't read it and ask the Owner to send again. Then
  `jq -r .output <file> | grep -n '<pattern>'` (the saved file is
  pretty-printed JSON whose `output` is one escaped string, so grep on the
  file returns all of it); read only the lines that decide it.
- **`truncated: true`, or no `fullOutputDoc`:** `output` is all there is.
  The page saves as the Owner pastes, so this means a save failed (the page
  told the Owner) or hadn't landed when they sent. If it doesn't
  decide the step, ask the Owner to send again (the page retries a failed
  save on Send, unless it was too large), or for the rest through Copy for
  chat or pasted in chat.
- **Images:** `Artifact` `read` with the asset id as `path`, then
  `convert <file> -resize '1600x1600>' <small>` before you look. The page
  already shrinks what it uploads; this covers anything that didn't come
  through it.
- **Output pasted straight into chat** is already in context: judge it,
  tick it.
- **On a stop:** write no later step's commands. Say what failed, then add
  a recovery step or replace the step, and log it.

## 5. Done

When every step is ticked, write `meta/run.updated` and say so in chat. The
page stays as the record of what ran.
