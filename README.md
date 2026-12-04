# Personal Engineering Environment

How I set up my machines and my coding agents, in public so I can point
people at it. Two parts are worth a look.

## The plugin: my standards in every agent session

One plugin that Claude Code, Grok Build Desktop (formerly Cursor), Codex and
Gemini all load, so an agent starts every session already knowing how I build
and ship. What that changes:

- **"Ship it" ends at merge-ready, not at "PR opened".** The agent opens a
  draft PR whose description tells a reviewer what to study and what to skim,
  runs code review at the depth the change's risk calls for, fixes CI, works
  through any review the repo's rulesets request, and stops with a tally. I merge.
- **APIs come out right on the first draft.** Writes send `If-Match` and a
  stale one gets `412`, a write that changes nothing makes no new revision,
  and IDs are random UUIDv4, never time-ordered. Nobody has to remember to
  ask.
- **Parallel sessions don't trip over each other.** No agent runs `gcloud
  config set` or `gh auth switch`. Every command names its account, so
  sessions in five different orgs can share one laptop.

What it does, skill by skill: [plugins/](plugins/README.md).

## Dotfiles and machine setup

Fish, git and Ghostty config, plus checklists for a fresh Mac or iPhone. For
example, git picks the commit email from the directory: anything under
`~/Projects/lolay/` commits as Lolay, everything else as me, with no per-repo
config. See [dotfiles/](dotfiles/README.md) and [setup/](setup/README.md).

## Everything else

| Folder | What's in it |
| --- | --- |
| [plugins](plugins/README.md) | The plugin: what it does, its skills, how to install it |
| [standards](plugins/personal/skills/personal-standards/standards/README.md) | The full standards, one file per topic (the plugin loads them on demand) |
| [agents](agents/README.md) | Installer for tools that read standards from the home directory ([runbook](agents/runbook.md)) |
| [dotfiles](dotfiles/README.md) | Shell, git, terminal and editor config |
| [setup](setup/README.md) | Fresh Mac, new iPhone, Claude cloud environments |
| [bin](bin/README.md) | Small scripts on my `PATH` |
| [macos-launchers](macos-launchers/README.md) | Run Claude or VS Code twice on one Mac, one per account |
| [howtos](howtos/README.md) | Guides for non-engineers, written so Claude Code can follow them |
| [user-manual](user-manual/README.md) | Working with me |
| [specs](specs/README.md) | Why this repo is laid out the way it is, and its codebase reviews |
| [resume](resume/Gary-Rudolph-Resume-v7.pdf) | My resume (PDF; a DOCX copy sits beside it) |
