# Specs

Home for cross-cutting technical specs, designs, and data-model references in
this repo — documents that describe *what we are building and why*, and that
don't belong to a single skill, tool, or language folder.

Per `standards/documentation.md`: spec filenames are lowercase-kebab with no
`-spec` suffix (the folder already implies it); `README.md` is the one
ALL_CAPS filename allowed here. Throwaway drafts and research go to `.scratch/`
(gitignored), not here.

## Index

| Spec | What it covers |
|---|---|
| [agent-distribution.md](agent-distribution.md) | How the personal standards and skills reach every agent (Claude surfaces, Codex, Grok Build Desktop, Gemini, Muse Code): the plugin layout, the home-directory installer, and the milestones that built them. |
| [changelog-fragments.md](changelog-fragments.md) | Why changelog entries ship as `.changelog/` fragment files instead of `CHANGELOG.md` edits: the departures from HashiCorp's model, the nowline evidence, and nowline's migration checklist. |
| [codebase-review.md](codebase-review.md) | Why `main` gets its own review beside the per-change one: full, incremental and estate (cross-repo) reviews, the `specs/reviews/` log that anchors them, review gates at milestones, and the evidence behind each choice. |
| [context-budget.md](context-budget.md) | What the personal plugin loads beyond `core.md`: skill descriptions in every session, skill bodies that outlast compaction's cut, and standards cited by section but read whole; the budget `make test` enforces, the practices behind it, and the stack of PRs that slims each skill and splits the big standards. |
| [owner-runbook.md](owner-runbook.md) | Why commands the Owner runs by hand go on a runbook page instead of chat: stable step ids, plain-language Stop if, the page's paste check that keeps output out of the agent's context, images, and how the mock was tried. |
| [plan-orchestration.md](plan-orchestration.md) | Superseded by the milestone-file design (solo.md); the history of how `personal-plan-orchestrate` ran a tagged plan on subagents per tier: the harness-neutral core (gates from the plan, the kickoff's gated or unattended mode, fix-ups, the cost guard, task branches and the per-wave handoff), the Claude Code workflow, hooks and agents, Grok Build Desktop, and the later phases. |
| [plan-orchestration-phase-1-report.md](plan-orchestration-phase-1-report.md) | The record of orchestrate's phase 0 spike and phase 1 dogfood on Claude Code (2026-10-06 to 2026-10-11): how it was tested, the exit-criteria and dogfood results, what works, the findings and their fixes, the costs, the defaults open to revisit, the open items, and where the evidence went. |
| [solo-operating-model.md](solo-operating-model.md) | How one Owner runs nearly all work through agents: one Opus root orchestrator per plan, the milestone file as the single live source of truth, check-in walks, script-gated root merges, PRs split by risk, monorepo by default, and the 23 rule changes it needs. Also the live milestone file for building it. |
| [session-floor.md](session-floor.md) | What a fresh Claude Code cloud session holds before its first answer (about 120k tokens, measured from a transcript), ranked by size and need, and a proposal for what to defer: connectors coding never uses, core.md bullets whose rule already lives in a skill or standard, and the expected saving per session. |
| [session-queuing.md](session-queuing.md) | How a session hands work to another: suggested-task cards against `create_session`, with a probe of `outcome_branch`, model and PR behavior on Claude Code's cloud, the approval and ordering choices, how a dependent card holds for its prerequisite, the tier-to-model map, and the rules that came from it. |
| [unattended-runs.md](unattended-runs.md) | The `Optimize: unattended` profile and the `personal-unattended` skill: shaping PRs so the merge gate clears most of them, Owner-held PRs off the bottom of chains, planned sittings as plan steps, S0 Preflight, one runbook page per sitting, and GitHub native stacks. |
| [versioning-adoption.md](versioning-adoption.md) | The plan that puts the proposed versioning standard into force here: the standards rewritten and split, `personal-release` rebuilt around `cut`, `release`, `promote` and `branch`, the flow pictures generated inside the plugin, and the migration guide the per-repo handoffs will cite. Approved 2027-01-02; its run starts when its PR merges. |
| [owner-interface.md](owner-interface.md) | Why the standards exist (three goals, the net-involvement test), the three ways an agent reaches the Owner (FYI, decision, action), reversible work that keeps going outside runs, a plan's End state and widening order, and the `personal-mvb` rubric with its first audit of `core.md`. |
| [versioning-tradeoffs.md](versioning-tradeoffs.md) | Draft. How a version gets its number and how one build moves from `dev` to `prod`, for every artifact type: what the repos do today, what others do, four variants (lazy bump, cut a candidate and promote it, release-candidate tags, version train), one version line per monorepo against one per component, and model assets. Ends in the decisions the Owner has to make. |
| [versioning-standard.md](versioning-standard.md) | Proposed, not in force. The rules that would replace `standards/versioning.md` if the tradeoffs doc's recommendations are taken: version, build and stage; cut, candidate and promote; per-platform surfaces; app flavors; components; release branches; model and data assets; and five worked flows, drawn from `standards/versioning-flows/`. |

Two logs live in their own folders: [reviews/](reviews/README.md) for
reviews of `main`, and [retros/](retros/README.md) for session retros, the
register of what sessions taught the standards.

The MacWhisper database spec lives in the notes repo with the whisper skills
that use it (`specs/macwhisper-database.md` there).
