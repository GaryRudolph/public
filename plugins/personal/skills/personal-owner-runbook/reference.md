# personal-owner-runbook reference

- [Capabilities](#capabilities): what to publish with.
- [Rows](#rows): what the page reads, and who writes what.
- [Writing Stop if](#writing-stop-if): a good and a bad one.
- [Without an Artifact tool](#without-an-artifact-tool): the markdown fallback.

## Capabilities

```json
{
  "db": {"rules": [
    {"path": "meta", "read": "view", "write": "admin"},
    {"path": "phases", "read": "view", "write": "admin"},
    {"path": "steps", "read": "view", "write": "admin"},
    {"path": "log", "read": "view", "write": "admin"},
    {"path": "checks", "read": "view", "write": "owner"},
    {"path": "pastes", "read": "view", "write": "owner"}
  ]},
  "room": {},
  "assets": {}
}
```

The rows the Owner copies commands from take edit access to change. Ticks
(`checks`) and pastes (`pastes`) take `owner`: the agent trusts a
`by: "you"` tick as the Owner's and reads a paste as the Owner's output, and
the page stores no user id to tell them apart, so on a shared page a
Contributor must not be able to write either. (A Contributor's tick isn't
saved, and the page says so. Their Send to chat still works, carrying
`output` cut to fit, since the paste save fails.) `room` carries Send to
chat; `assets` holds screenshots.

## Rows

Write them with `ArtifactData` `batch` right after the first publish. The
page renders what's there and shows an empty state until then. Phases and
steps sort by `order`.

```json
{
  "meta/run": {
    "title": "<topic>: <what the sequence gets done>",
    "subtitle": "<one sentence: what this moves or changes, and that chat points here by step id>",
    "links": [{"label": "Plan", "text": "<repo path or PR>", "url": "https://..."}],
    "version": 1,
    "updated": "<YYYY-MM-DD HH:MM TZ>: <what changed>"
  },
  "phases/pre": {"order": 1, "title": "Preflight", "who": "gary@example.com"},
  "steps/P1": {
    "order": 1,
    "phase": "pre",
    "title": "<what the step proves or changes, in plain words>",
    "why": "<one line, only when the title doesn't say it>",
    "after": ["<step ids it waits on>"],
    "cmds": ["<a complete fish command; one block per entry>"],
    "pending": "<instead of cmds: when the agent will write them>",
    "note": {"short": "<heads-up, two lines at most>", "more": "<optional>", "code": "<optional command>"},
    "stop": {
      "short": "<the literal text to look for, two lines at most>",
      "items": [{"see": "<literal text>", "means": "<what it means, plain words>", "example": "<optional output sample>"}]
    },
    "expect": {"short": "<the success case, literal>", "more": "<optional>", "ifNot": "<optional: a known harmless failure and what to do>"},
    "checks": {
      "stop": [{"re": "^\\s*blockers:", "unless": "<optional regex>", "label": "a blockers: section"}],
      "expect": [{"re": "nowline-app-dev", "label": "nowline-app-dev analyzed"}]
    },
    "superseded": "<id of the replacing step, for a replaced one>",
    "changedIn": 3
  },
  "log/l-3": {"order": 3, "text": "v3: <what changed and why>"}
}
```

Backticks in `short` and `more` render as code. Every step that has
`cmds` also gets `stop` and `expect`; the page adds `^ERROR:` to every
step's stop checks.

Who writes what:

| Rows | Writer |
| --- | --- |
| `meta/run`, `phases/*`, `steps/*`, `log/*` | the agent |
| `checks/<id>` `{by: "you", v, at}` | the Owner, by ticking (`v` is `meta/run.version` then) |
| `checks/<id>` `{by: "agent", v, at}` | the agent, after reading output |
| `pastes/<id>` `{step, sid, output, images, verdict, at}` | the page, as the Owner pastes |

A tick counts only while its step's `changedIn` is not newer than the
tick's `v`; a tick with no `v` (written before ticks stored one) stands.
Never overwrite or delete a current `by: "you"` tick. A stale one (its `v`
older than the step's `changedIn`) no longer counts, so once you've judged
the changed step's new output you may overwrite it with your own
`{by: "agent", v, at}`; otherwise the step stays not done until the Owner
ticks it again. Images are asset ids in
`pastes/<id>.images`; the payload carries their `/_blob/` URLs.

A paste is saved a moment after the Owner stops typing, under a fresh send
id (`sid`). Send to chat must be called straight from the click, so it can't
wait on that write: the send carries `sid` and `fullOutputDoc` only when the
write for exactly that text landed. Otherwise (the write failed or is still
running, the text changed since, or the doc is over 256 KiB and was refused)
it carries `output` cut to fit with `truncated: true`, and the page tells the
Owner whether the save is still running, failed or was too large. A doc
refused for its size (the store answers `invalid_argument` for a body at or
near 256 KiB, which the page measures) isn't retried until the text or its
images change. Any other failure (a network blip, a refusal by the rules or
a quota) is retried once about 30 seconds later and again on each Send to
chat, never on a re-render, so a Send a moment later can carry the doc.

## Writing Stop if

Bad: `Any line under blockers: 3.2 can't run until it's resolved`. The
Owner is at a terminal and doesn't know what 3.2 is.

Good:

```json
{
  "short": "The output has a `blockers:` section, or gcloud asks any other `(y/N)` question.",
  "items": [
    {"see": "blockers: with anything under it",
     "means": "Google will refuse to move that project. Nothing is broken; the agent sorts out the cause first.",
     "example": "- analysis:\n    blockers:\n    - code: 9\n      message: ..."},
    {"see": "a (y/N) question that isn't the Cloud Asset one",
     "means": "gcloud wants to change something the plan didn't expect. Answer N."}
  ]
}
```

For a loop that changes things one item at a time, say to press Ctrl-C
when the first one fails: fish runs the next iteration anyway.

## Without an Artifact tool

Write `specs/handoffs/runbook-{topic}-{word}.md` on the task branch (on a
workstation's shared branch, `.scratch/`), committed and pushed with each
change. Each step is a checkbox line headed by its id and title, then the
fish block, then `Stop if:` and `Expect:` lines in the same plain terms.
The Owner ticks in the file or says the id in chat; output comes pasted in
chat. Chat still names ids and never repeats a command.
