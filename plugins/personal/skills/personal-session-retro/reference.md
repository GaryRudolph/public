# personal-session-retro reference

Contents: [The register](#the-register) · [A run file](#a-run-file) ·
[Saving pages](#saving-pages) · [Signal words](#signal-words) ·
[Where this comes from](#where-this-comes-from)

## The register

`specs/retros/README.md` in the standards repo: the landing page of the
folder and the one place a retro reads first. Three tables, newest rows at
the bottom, each row short enough for a phone.

**Runs**

| Run | Date | Session | Kind | Mode | Cost | Proposals | Record |
| --- | --- | --- | --- | --- | --- | --- | --- |
| t1 | 2026-12-11 | passbroker product design | product spec and design | trial | ~$10 | 15: 6 keep, 3 change, 6 test | [run](2026-12-11-passbroker.md) |

`Run` is `t{N}`, numbered across all retros. `Kind` names the kind of
session, so a later retro of the same kind reads that row's run file
first.

**Signals**: evidence on rules that already exist, newest last.

| Rule | Signal | Evidence | Run |
| --- | --- | --- | --- |
| architecture.md "API Design" | worked: REST plus OpenAPI chosen unprompted | session event `…` | t1 |

A signal is `worked`, `skipped`, `wrong` or `harvested live` (the Owner made
it a standard while the session ran). Two `skipped` on one rule are the
case for a check; two `worked` are the case for `keep` in a later
`personal-mvb` sweep.

**Open tests**: `test` verdicts waiting for a session that exercises them.

| Test | Rule it would add | Look for | Flips to | From |
| --- | --- | --- | --- | --- |
| R6 | ux.md: destructive actions confirm per platform | the next product's first design pass: any destructive action without a confirm | missing confirms: `keep`; none: `cut` | t1 |

A retro that sees the behaviour records it as a signal (`held` or
`flipped`) and, once it settles the test, moves the row to Signals with the
verdict and opens the PR or the cut. Each row says what to `--grep` for
under "Look for" when a word finds it.

## A run file

`specs/retros/YYYY-MM-DD-<topic>.md`, one per run:

1. **Header**: the session (id, title, dates, cost), the mode, this run's
   cost, and the sources read.
2. **Shape**: the outline from step 3, a line per phase.
3. **MVB**: the `personal-mvb` one-line list and table for the proposals,
   then the detail a `change` or `test` needs.
4. **Signals**: one line per signal, with its evidence.
5. **Project**: the target repo's items, one line each.
6. **Dropped**: one line each, with why.
7. **Decisions**: the Owner's answer to each proposal from the walk, and
   the PR that landed it.
8. **Method**: which steps earned their keep and which didn't, so the skill
   improves.

## Saving pages

The script reads files, not tool results. A large `list_events` page comes
back from the harness as a saved file: pass its path. A small one can be
written to the scratchpad as it came. A local session's transcript is
already a file: `~/.claude/projects/<project>/<session>.jsonl`. Pages
overlap and arrive newest first; the script dedupes by event id and sorts
by time.

## Signal words

`--signals` matches an Owner message against this fixed list (the
`SIGNALS` list in the script; change both together):

- Corrections: again, actually, don't, do not, instead, not what, should
  be, should have, why did/is/are, stale, wrong, missed, forgot, I thought,
  too much, not worth
- Rules: as a rule, standard, from now on, every time, always, never,
  applies to all
- Praise: I like, perfect, exactly, keep doing

Words miss a correction phrased any other way; that is what full mode is
for.

## Where this comes from

A blind trial on the passbroker product design session (2026-12-09 to
2026-12-10, about $285), run as a plain prompt before the skill existed
(`specs/retros/2026-12-11-passbroker.md` in the standards
repo). It read the whole transcript, then the artifacts.
What it showed:

- Git history and artifacts gave the strongest findings per dollar: a
  private-text leak, copies drifting from the specs, flip-flops. Hence
  artifacts first.
- Three of the session's biggest lessons were already standards, made
  while it ran. Hence step 1 reads the standards' recent history.
- It missed the session's best lesson, the order of phases the Owner led
  from scoping to planning, because it hunted for friction and that order
  had none. Hence the shape pass.
- Readers each wrote their own parser for 0.2 to 1.4 MB pages full of
  screenshots, and about 10% of "user" events weren't the Owner. Hence the
  script.
- It estimated its cost at $7; its session's own totals said about $10.
  Hence the cost comes from `get_session`.
