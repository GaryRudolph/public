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
    {"path": "log", "read": "view", "write": "admin"}
  ]},
  "room": {},
  "assets": {}
}
```

The rows the Owner copies commands from take edit access to change; ticks
(`checks`) and pastes (`pastes`) keep the default, so anyone the page is
shared with at Contributor level can tick and send. `room` carries Send to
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
| `checks/<id>` `{by: "you"}` | the Owner, by ticking |
| `checks/<id>` `{by: "agent", at}` | the agent, after reading output |
| `pastes/<id>` `{step, output, images, verdict, at}` | the page, on Send to chat |

Never overwrite or delete a `by: "you"` tick. Images are asset ids in
`pastes/<id>.images`; the payload carries their `/_blob/` URLs.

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
