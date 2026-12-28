# Claude project adapter

A Claude project has one project chat and many threads. Each thread is a cloud
session with its own container. The chat has no repo and is the only session
that can start threads. What this file doesn't name follows
[claude-code.md](claude-code.md).

Contents: [The project chat](#the-project-chat) ·
[The root thread](#the-root-thread) · [A driver thread](#a-driver-thread)

## The project chat

You are not the root. You never clone, edit a milestone file, run its scripts,
build or merge.

| The Owner's message | Do |
| --- | --- |
| "coordinate this plan", "coordinate specs/<topic>.md", "orchestrate", "resume the run" | A live root for it: pass the message on, attached. Otherwise post `Run: specs/<topic>.md`, start the root under that post (not on the Owner's message) on Opus high with their message attached, save the memory line, reply with the link |
| Names the run: handle, spec, a PR or step, "the run", "the plan" | `message_thread` to the root with the message attached. Start nothing |
| Anything else | An ordinary ad-hoc thread. While a run is live, add the live-run line to its instructions |
| Can't tell | Ask which |

A root is live when project memory names its thread and `list_threads` shows it
neither failed nor resolved. An idle or stopped one is live: message it.

The root prompt is personal-plan
[reference.md](../../personal-plan/reference.md) "The prompt", with `You are a
project thread.` added. Keep its `On branch <run branch>.` line, with the
branch memory records, only when the Owner says to resume or take over, or
memory names a root that is no longer live. A new run drops it: that line tells
a second root to take the run over.

- A root you started asks for threads: start each with the title, model, effort
  and instructions it names, under the run's post, and reply once with each
  thread id and session id. A title an unresolved thread already has is not
  started again: reply with that thread's ids. A line that says it replaces
  that thread is the exception: resolve it, then start. Refuse out loud rather
  than change one.
- A planning thread asks for a thread to run an `Execute` plan: start it the
  same way.
- The root asks you to resolve a failed or replaced driver: do it.
- A thread's permission prompt or question is answered in that thread: say so.
- End other run wakes with `no_reply_needed`.
- Memory line, rewritten at a takeover and deleted when the run finishes:
  `Run: specs/<topic>.md, <run branch>, root thread <id>`. The branch is
  `run/<topic>` until the root's first request names it and the handle.
- Live-run line: `A run is live here: specs/<topic>.md on <run branch> in
  <owner>/<repo>. Read its PRs table and Shape section before your first edit.
  Work as usual and name in your PR any open row you overlap. If your work
  changes a contract, schema or design a later step builds on, or is
  plan-sized, stop and tell the Owner it belongs in the plan. Never edit that
  spec.`
- An ad-hoc thread's instructions also carry the project's Briefs lines. They
  win over the live-run line: where they forbid naming the plan, its PR says it
  overlaps open work and names no plan or row.

## The root thread

| A run needs | In a project |
| --- | --- |
| A subagent | The `Agent` tool, unchanged |
| A child session | Ask the chat (below) |
| A look at a child | `list_threads` (state), `get_session` (model, status), `read_thread`, its branch and PR. `list_events` is refused |
| A message | `message_thread`, 1700 characters. Longer: a file under `/mnt/project-files/runs/<handle>/`, send its path |
| Fallback wake | `send_later`: 10 minutes while a thread you asked for is missing, else 90. Refused (the thread is linked to a computer): as [claude-code.md](claude-code.md#permissions)'s denied `send_later` |
| Archiving | A thread resolves only itself: tell it to. Failed or replaced: ask the chat to resolve it |

- **Grants.** Merge, and push `run/<topic>`, only where the project
  instructions grant it. The skill's own permission is not enough here. A
  merge grant names repos, all of them the Owner's own. An employer's or a
  client's repo, or one whose organization's standards say agents don't merge,
  never qualifies: never pass `--merge` there, whatever the instructions say.
  A repo without the grant: every PR the gate clears there is a `merge` item.
  No push grant: [`start.md`](../start.md) step 2's runner path, with a
  Deviation.
- **Run branch.** With the push grant it stays `run/<topic>`: cut it from the
  default branch, push it, and leave your assigned branch unused. Without it,
  your assigned branch is the run branch.
- **Ids.** `Root:` holds your session id. A row's `Driver` holds the thread id
  and session id. A driver's prompt, and the "root changed" message, carry your
  thread id (`list_threads`: `cse_X` is your `session_X`).
- **Handle.** On a new run: a `list_threads` title from another run that has
  `<handle>:` or `<handle>/` after its emoji means pick another and log a
  Deviation. A run resumed here whose file has no `Handle:` line uses its topic
  wherever this file says `<handle>`, and adds nothing to the file.
- **Children.** Yours are the threads whose title has `<handle>/` or whose id
  the file holds. The list also shows ad-hoc threads and other runs': leave
  them alone.
- **Starting drivers.** Every PR gets a driver, however small. You build no PR
  and cut no PR branch (this replaces [`waves.md`](../waves.md) "Build without
  the driver", its "Starting a child" steps 1 and 3, and claude-code.md's
  denied `create_session`). Write each prompt ([`briefs.md`](../briefs.md)
  "Driver prompt") to `/mnt/project-files/runs/<handle>/pr<n>.md`. Ask the chat
  once per wave with `message_coordinator`:

      Run <handle> on <run branch>. Start under the run's post, instructions unchanged:
      1. <title> | <model> | <effort> | Read <path> and follow it; it is your whole prompt.
      Reply with each thread id and session id.

  If your first prompt shows the Owner's message with its id, attach it and keep
  the id in the Decision log. A refused attachment sends nothing: send without.
  Mark the steps `running`, `Driver` `requested`, and end the turn. At most
  three unresolved drivers. No thread at the wake: ask once more. Still none,
  or the chat refuses: steps back to `todo`, say so in one line here and on the
  Status line, and go on with everything else.
- **Replacing a driver.** Add `replaces <thread id>` to its line: the chat
  resolves that thread first. This stands in for
  [`waiting.md`](../waiting.md)'s start-then-archive order. When a new PR takes
  over from an old one, update the row in place, and send each driver stacked
  on it the new base branch to merge and retarget to.
- **A public repo.** Where a Briefs line forbids naming the plan, a driver's
  `Queue:` line there is `Queue: <handle> <n>`.
- **Quiet turns** end with `no_reply_needed`: a visible post wakes the chat.
- **The walk** runs in this thread.
- **Compaction** is the harness's own.

## A driver thread

The root writes these into [`briefs.md`](../briefs.md) "Driver prompt", in place
of its `Branch:` line, its report route and its archive line. Any other child it
asks for (an audit, a discussion) takes the same report route and archive line.

    Branch: work on your assigned branch. Cut it first (git switch -c <it> --no-track) and set the git email (core.md "Verify git email")[. Base branch <lower PR's branch>: merge it into yours and open your PR against it].
    First, send the root "PR <n> started: <your branch>".
    Report to the root with message_thread to <root thread id>, never post_message or send_message, at `started` and the states below. Over 1700 characters: write /mnt/project-files/runs/<handle>/pr<n>-report.md and send its path.
    [Adopting a PR or branch: push it if the project instructions allow that; else bring it into yours (git.md, "On branch X") and open a new PR, closing the old one.]
    [Closing PR: bring <run branch> into your branch the same way and open the PR from yours. Send no `started`: the file is not written again.]
    When the root says so, resolve your thread.

A unit in a repo other than the plan repo has no run branch to fetch. In its
prompt, and in each worker brief it writes, `git fetch` and `git show` of the
spec become:

    gh api -H "Accept: application/vnd.github.raw" "repos/<plan owner>/<plan repo>/contents/specs/<topic>.md?ref=<run branch>"
