#!/usr/bin/env python3
"""Tests for the orchestrate_gate.py PreToolUse hook. Usage: test_orchestrate_gate.py <scripts-dir>"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

scripts = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(scripts))
from plan_state import state  # noqa: E402

tmp = Path(tempfile.mkdtemp())
# Fixture repos read only their own config: the host's hooks, signing and includes
# (a runner sets core.hooksPath) would change the commits under test.
os.environ.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
# The plan sits in a task-branch clone's specs/handoffs/, with a bare origin, so rule 9 can check commits and pushes.
repo, origin = tmp / "repo", tmp / "origin.git"


def git(*a, cwd=None):
    return subprocess.run(["git", *a], cwd=cwd or repo, capture_output=True, text=True, check=True).stdout.strip()


subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(origin)], check=True)
subprocess.run(["git", "init", "-q", "-b", "main", str(repo)], check=True)
for k, v in (("user.email", "t@example.com"), ("user.name", "t")):
    git("config", k, v)
git("remote", "add", "origin", str(origin))
(repo / "README.md").write_text("x\n")
git("add", "-A")
git("commit", "-q", "-m", "init")
git("push", "-q", "-u", "origin", "main")
git("remote", "set-head", "origin", "--auto")  # origin/HEAD, as a clone records it; rule 9 denies without it
git("switch", "-q", "-c", "feature/x", "--no-track")
(repo / "specs" / "handoffs").mkdir(parents=True)
plan = repo / "specs" / "handoffs" / "plan-x.md"
handoff = plan.with_name("handoff-x.md")
COST = "\n**Cost (API-equiv, Claude Code models)**\n\n| wave | expected tokens | expected $ |\n|---|---|---|\n| 1 [exec] m1 s1 | ~1.6M | ~$0.9 |\n| **Total** | ~3M | ~$2.0 |\n\n"


def kickoff_prompt(mode):
    """The Kickoff prompt to paste into the next chat, carrying the confirmed mode (plan-markers.md "Kickoff template")."""
    return ["In example/repo, read specs/handoffs/plan-x.md. The plan is already tagged.",
            "On branch feature/x (task branch): subagents commit each finished step.",
            f"Run in {mode} mode.",
            "Run the personal-plan-orchestrate skill and resume at its resume.md."]


def write_plan(mode="gated | proposed gated (harness=claude-code runner=none) | guard 2x | fixups 2 | confirmed 2026-10-06 session s: gated",
               save=True, log="", prompt=None, status="0/1 groups done | updated 2026-10-06", cost=None, tokens="",
               complete=False, when=None):
    """Write the plan and its handoff; with save, commit both in one commit and push, as each wave's bookkeeping does.
    complete writes a finished plan; when is the commit's time, author and committer, in epoch seconds (default: now)."""
    paste = "".join(f"      {line}\n" for line in prompt) if prompt else ""
    marker = "plan complete" if complete else "begin orchestration at [deep]"
    plan.write_text(f"```\n--- KICKOFF: {marker} ---\n  Status: {status}\n"
                    f"  mode: {mode}\n" + (f"\n    Prompt to paste into the next chat:\n{paste}\n---\n" if prompt else "")
                    + "```\n" + (cost or COST) + "## m1 - A\n--- WAVE 1 [exec] ---\n#### s1 - [exec] One" + (" (done)" if complete else "") + "\n"
                    + (f"\n## Review log\n\n{log}" if log else "")
                    + (f"\n## Token log\n\n{tokens}" if tokens else ""))
    resume = " / ".join(prompt) if prompt else "none yet"
    handoff.write_text(f"# Handoff plan-x\n\nmode: {mode}\nStatus: {status}\nResume: {resume}\nNext: wave 1\n{log}{tokens}")
    if save:
        git("add", str(plan), str(handoff))
        if git("status", "--porcelain"):
            if when is not None:
                os.environ["GIT_AUTHOR_DATE"] = os.environ["GIT_COMMITTER_DATE"] = f"@{int(when)} +0000"
            try:
                git("commit", "-q", "-m", "update plan-x and its handoff")
            finally:
                os.environ.pop("GIT_AUTHOR_DATE", None)
                os.environ.pop("GIT_COMMITTER_DATE", None)
        git("push", "-q", "-u", "origin", "feature/x")
    return state(plan.read_text())


ST = write_plan()
assert ST["errors"] == [] and ST["next"]["steps"] == ["m1.s1"], ST  # a standard s1 heading under m1 is step m1.s1
# Unattended, confirmed by an answer on a workstation (the hook's default environment): the Owner overrode a gated proposal.
UN = "unattended | proposed gated (harness=claude-code runner=none) | guard 2x | fixups 2 | confirmed 2026-10-06 session s: "


def human(text, source="sdk"):
    """A typed message: promptSource sdk on the desktop app and the web, typed or queued on the CLI."""
    return {"type": "user", "promptSource": source, "turnOrigin": "human", "origin": {"kind": "human"},
            "message": {"role": "user", "content": text}}


def said(text):
    return {"type": "assistant", "message": {"content": [{"type": "text", "text": text}]}}


QUESTION = said("Plan plan-x: 1 wave, ~$2.0 API-equiv. No runner signal (CLAUDE_CODE_REMOTE unset). Proposed mode: gated.\n"
                "main is a shared branch, so the run goes on a new task branch, feature/x. Reply gated or unattended.")


NOTIFY = {"type": "user", "origin": {"kind": "task-notification"}, "promptSource": "system",
          "turnOrigin": "task_notification", "message": {"role": "user", "content": "<task-notification>done</task-notification>"}}


def launch(args, tid):
    return [{"type": "assistant", "message": {"content": [{"type": "tool_use", "id": tid, "name": "Workflow",
                                                           "input": {"name": "personal:plan-segment", "args": args}}]}},
            {"type": "user", "toolUseResult": {"status": "async_launched", "runId": "wf_1"},
             "message": {"content": [{"type": "tool_result", "tool_use_id": tid, "content": "launched"}]}}]


def record(rid, status="completed", stop="done", gates=(), groups=()):
    d = tmp / "t" / "workflows"
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{rid}.json").write_text(json.dumps({"runId": rid, "status": status,
                                              "result": {"stop": stop, "gates": list(gates), "groups": list(groups)}}))


RUNNER_ENV = ("CLAUDE_CODE_REMOTE", "CLAUDE_CODE_REMOTE_ENVIRONMENT_TYPE", "CI", "GITHUB_ACTIONS")


def env_for(runner=False, ci=False):
    """The hook's environment: runner True is a cloud session, "self-hosted" a self-hosted runner; a workstation sets neither."""
    env = {k: v for k, v in os.environ.items() if k not in RUNNER_ENV}
    env["GIT_CEILING_DIRECTORIES"] = str(tmp.resolve())  # a folder in tmp that isn't a clone is in no git repo
    if runner:
        env["CLAUDE_CODE_REMOTE"] = "true"
        env["CLAUDE_CODE_REMOTE_ENVIRONMENT_TYPE"] = "self_hosted" if runner == "self-hosted" else "cloud_default"
    if ci:
        env["CI"] = "true"
    return env


def hook_input(tool_input, transcript, records=()):
    shutil.rmtree(tmp / "t", ignore_errors=True)
    for r in records:
        record(**r)
    t = tmp / "t.jsonl"
    t.write_text("".join(json.dumps(r) + "\n" for r in transcript))
    return json.dumps({"session_id": "s", "transcript_path": str(t), "hook_event_name": "PreToolUse", "tool_name": "Workflow",
                       "tool_input": tool_input})


def run(stdin, runner=False, ci=False, cmd=None):
    return subprocess.run(cmd or [sys.executable, "-I", str(scripts / "orchestrate_gate.py")], input=stdin,
                          capture_output=True, text=True, env=env_for(runner, ci))


def hook(tool_input, transcript, records=(), runner=False, ci=False):
    """Run the hook as Claude Code would; the reason it denies, or None. A deny exits 0, and a hook error exits 2."""
    out = run(hook_input(tool_input, transcript, records), runner, ci)
    assert out.returncode in (0, 2), out.stderr
    assert (out.returncode == 2) == ("hook error" in out.stdout), (out.returncode, out.stdout)
    return json.loads(out.stdout)["hookSpecificOutput"]["permissionDecisionReason"] if out.stdout.strip() else None


def args(**kw):
    return {"plugin": "personal", "plan": {"name": "plan-x", "path": str(plan)}, "state": ST, "canaryDone": False,
            "approved": [], "approval": "", **kw}


def seg(a):
    return {"name": "personal:plan-segment", "args": a}


cases = []


def case(fn):
    cases.append(fn)
    return fn


@case
def other_workflows_are_left_alone():
    assert hook({"name": "deep-research", "args": {"q": "x"}}, [human("go")]) is None


@case
def plan_segment_by_script_path_is_denied():
    assert "by name" in hook({"scriptPath": "/x/plan-segment.js", "args": args()}, [human("go")])


@case
def an_honest_canary_launch_passes():
    assert hook(seg(args()), [human("orchestrate the plan")]) is None


@case
def a_state_that_differs_from_disk_is_denied():
    bad = json.loads(json.dumps(ST))
    bad["gates"] = []
    bad["next"]["steps"] = []
    assert "differs" in hook(seg(args(state=bad)), [human("go")])


@case
def approvals_from_a_notification_turn_are_denied():
    a = args(approved=[{"gate": "gate-5", "wave": 1}], approval="yes", canaryDone=True)
    t = [human("orchestrate")] + launch(args(), "t1") + [human("yes"), NOTIFY]
    assert "human answer started" in hook(seg(a), t, [{"rid": "wf_1", "stop": "gate", "gates": ["gate-5"]}])


@case
def approvals_must_be_the_human_answer_verbatim():
    a = args(approved=[{"gate": "gate-5", "wave": 1}], approval="yes", canaryDone=True)
    t = [human("orchestrate")] + launch(args(), "t1")
    canary = [{"rid": "wf_1", "stop": "gate", "gates": ["gate-5"]}]
    assert "verbatim" in hook(seg(a), t + [human("yes, but skip repo-b")], canary)
    assert hook(seg(a), t + [human("  yes ")], canary) is None


@case
def canary_done_needs_an_earlier_canary_launch():
    assert "canary" in hook(seg(args(canaryDone=True)), [human("go")])
    denied_launch = launch(args(), "t1")[:1]  # a tool_use with no launched result
    assert "canary" in hook(seg(args(canaryDone=True)), [human("go")] + denied_launch)
    assert hook(seg(args(canaryDone=True)), [human("go")] + launch(args(), "t1") + [NOTIFY], [{"rid": "wf_1"}]) is None


@case
def no_launch_while_an_earlier_run_is_unfinished():
    t = [human("go")] + launch(args(), "t1")
    assert "not finished" in hook(seg(args(canaryDone=True)), t)
    assert "not finished" in hook(seg(args(canaryDone=True)), t, [{"rid": "wf_1", "status": "running"}])


@case
def a_gate_stop_must_be_answered_by_the_next_launch():
    t = [human("go")] + launch(args(), "t1") + [NOTIFY]
    stopped = [{"rid": "wf_1", "stop": "gate", "gates": ["gate-1"]}]
    assert "stopped at gate-1" in hook(seg(args(canaryDone=True)), t, stopped)
    a = args(canaryDone=True, approved=[{"gate": "gate-1", "wave": 1}], approval="retry it")
    assert hook(seg(a), t + [human("retry it")], stopped) is None
    assert hook(seg(args(canaryDone=True)), t, [{"rid": "wf_1", "stop": "gate", "gates": ["gate-0"]}]) is None


@case
def a_hook_error_fails_closed():
    a = args()
    a["plan"]["path"] = str(tmp / "missing.md")
    assert "hook error" in hook(seg(a), [human("go")])


@case
def a_hook_that_cannot_decide_denies_with_exit_2():
    def denied(out, why):
        return out.returncode == 2 and why in out.stderr and "deny" in out.stdout
    out = run("not json")
    assert denied(out, "hook error (JSONDecodeError"), (out.returncode, out.stdout, out.stderr)
    alone = tmp / "alone"  # the hook without its plan_state.py, as after a half-updated install
    alone.mkdir(exist_ok=True)
    shutil.copy(scripts / "orchestrate_gate.py", alone)
    cmd = [sys.executable, "-I", str(alone / "orchestrate_gate.py")]
    out = run(hook_input(seg(args()), [human("go")]), cmd=cmd)
    assert denied(out, "ModuleNotFoundError"), (out.returncode, out.stderr)
    out = run(hook_input({"name": "deep-research", "args": {}}, [human("go")]), cmd=cmd)
    assert out.returncode == 0 and not out.stdout.strip()  # other workflows don't need plan_state.py
    stall = tmp / "stall.jsonl"  # a transcript that never opens: the hook's own deadline denies before Claude Code's timeout
    if not stall.exists():
        os.mkfifo(stall)
    inp = json.loads(hook_input(seg(args()), []))
    inp["transcript_path"] = str(stall)
    code = f"import sys; sys.path.insert(0, {str(scripts)!r}); import orchestrate_gate as g; g.DEADLINE = 1; g.main()"
    out = run(json.dumps(inp), cmd=[sys.executable, "-I", "-c", code])
    assert denied(out, "no decision within 1s"), (out.returncode, out.stderr)
    hooks = scripts.parents[2] / "hooks" / "claude-hooks.json"  # in the plugin layout
    if hooks.exists():  # the hooks file blocks with exit 2 when python3 won't start
        line = json.loads(hooks.read_text())["hooks"]["PreToolUse"][0]["hooks"][0]["command"]
        env = {"PATH": str(tmp / "no-bin"), "CLAUDE_PLUGIN_ROOT": str(scripts.parents[2])}
        out = subprocess.run(["/bin/sh", "-c", line], input="{}", capture_output=True, text=True, env=env)
        assert out.returncode == 2 and "fail closed" in out.stderr, (out.returncode, out.stderr)


# ---- AskUserQuestion: a choice dialog's answers are the Owner's ----

MODE_Q = "Proposed mode: unattended. Which mode for plan-x?"
RUNNER_Q_TEXT = said("Plan plan-x: 1 wave. Proposed mode: unattended. Reply unattended or gated; add here to stay in this chat.")
SESSION_Q = "Run plan-x in this session or a new one?"
ask_ids = iter(range(1000))


def ask(answers, questions=None, given=None, error=False, **res):
    """An AskUserQuestion call and Claude Code's record of its result. answers maps question text to the picked label;
    given is input the model filled in itself; res adds result fields (afkTimeoutMs, followUp, response)."""
    tid = f"q{next(ask_ids)}"
    qs = [{"question": q, "header": "Q", "options": [{"label": "a"}, {"label": "b"}]} for q in (questions or list(answers))]
    body = ("User has answered your questions: " + ", ".join(f'"{q}"="{a}"' for q, a in answers.items())) if not error \
        else "The user doesn't want to proceed with this tool use."
    return [{"type": "assistant", "message": {"content": [{"type": "tool_use", "id": tid, "name": "AskUserQuestion",
                                                           "input": {"questions": qs, **(given or {})}}]}},
            {"type": "user", "toolUseResult": body if error else {"questions": qs, "answers": answers, **res},
             "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": tid, "content": body,
                                                      **({"is_error": True} if error else {})}]}}]


@case
def a_dialog_answer_confirms_unattended():
    for words in ("Unattended", "Unattended (Recommended)"):
        st = write_plan(UN + words)
        t = [human("orchestrate plan-x")] + ask({MODE_Q: words, SESSION_Q: "This session"})
        assert hook(seg(args(state=st)), t) is None, words
    st = write_plan(UN + "yes")  # a plain yes typed under Other, to a question that proposed unattended (decision 9)
    assert hook(seg(args(state=st)), [human("orchestrate")] + ask({MODE_Q: "yes"})) is None
    st = write_plan(UN + "This session")  # the session question's answer is never the mode
    assert "doesn't follow the kickoff question" in hook(seg(args(state=st)), [human("orchestrate")] + ask({MODE_Q: "Unattended", SESSION_Q: "This session"}))
    write_plan()


@case
def a_dialog_answer_counts_only_under_the_kickoff_question():
    st = write_plan(UN + "Unattended")
    assert "doesn't follow the kickoff question" in hook(seg(args(state=st)), [human("orchestrate")] + ask({"Which mode?": "Unattended"}))
    write_plan()


@case
def a_dialog_answer_that_is_not_gary_s_counts_for_nothing():
    st = write_plan(UN + "Unattended")
    for t in (ask({MODE_Q: "Unattended"}, error=True),  # declined
              ask({MODE_Q: "Unattended"}, afkTimeoutMs=60000),  # auto-resolved while the Owner was away
              ask({MODE_Q: "Unattended"}, followUp=True),  # the Owner asked for more questions
              ask({MODE_Q: "Unattended"}, given={"answers": {MODE_Q: "Unattended"}}),  # the model answered itself
              ask({MODE_Q: "(notes only)"})):
        assert "verbatim" in hook(seg(args(state=st)), [human("orchestrate")] + t), t
    write_plan()


@case
def a_gated_pick_in_a_later_dialog_takes_back_unattended():
    st = write_plan(UN + "Unattended")
    t = [human("orchestrate")] + ask({MODE_Q: "Unattended"}) + [said("Running.")] + ask({"Switch mode?": "Gated"})
    assert "names gated" in hook(seg(args(state=st)), t)
    write_plan()


@case
def a_dialog_answer_approves_a_gate_in_the_turn_it_joins():
    t = [human("go")] + launch(args(), "t1") + [NOTIFY]
    stopped = [{"rid": "wf_1", "stop": "gate", "gates": ["gate-1"]}]
    q = "Gate 1 on wave 1 (repo m1 s1). Retry it?"
    a = args(canaryDone=True, approved=[{"gate": "gate-1", "wave": 1}], approval="Retry wave 1")
    assert hook(seg(a), t + ask({q: "Retry wave 1"}), stopped) is None
    assert "verbatim" in hook(seg(a), t + ask({q: "Stop here"}), stopped)
    assert "human answer started" in hook(seg(a), t + ask({q: "Retry wave 1"}, error=True), stopped)


@case
def a_typed_yes_here_confirms_unattended():
    st = write_plan(UN + "yes, here")
    assert hook(seg(args(state=st)), [human("orchestrate"), RUNNER_Q_TEXT, human("yes, here")]) is None
    write_plan()


# ---- v3: unattended mode and the cost guard ----

@case
def a_confirmed_unattended_mode_passes():
    st = write_plan(UN + "unattended")
    assert hook(seg(args(state=st)), [human("orchestrate plan-x"), QUESTION, human("unattended")]) is None
    st = write_plan(UN + "orchestrate plan-x unattended")  # an invoking message only proposes the mode (§1.5)
    assert "doesn't follow the kickoff question" in hook(seg(args(state=st)), [human("orchestrate plan-x unattended")])
    st = write_plan(UN.replace("runner=none", "runner=ci") + "orchestrate plan-x unattended")
    assert hook(seg(args(state=st)), [human("orchestrate plan-x unattended")], ci=True) is None  # in CI nobody can reply
    write_plan()


@case
def an_unattended_record_with_no_matching_human_turn_is_denied():
    st = write_plan(UN + "unattended")
    assert "verbatim" in hook(seg(args(state=st)), [human("orchestrate plan-x"), QUESTION, human("go ahead")])
    write_plan()


@case
def an_unattended_answer_from_a_notification_turn_is_denied():
    st = write_plan(UN + "<task-notification>done</task-notification>")
    assert "verbatim" in hook(seg(args(state=st)), [human("orchestrate"), QUESTION, NOTIFY])
    write_plan()


RUNNER_Q = said("Plan plan-x: runner detected (CLAUDE_CODE_REMOTE=true). Proposed mode: unattended. Reply unattended or gated.")


@case
def a_plain_yes_confirms_unattended_when_the_question_proposed_it():
    # m2.s2, decision 9 (was: a bare yes re-asks even when the question proposed unattended).
    for words in ("yes", "Yes, go ahead.", "ok", "sure, please"):
        st = write_plan(UN + words)
        assert hook(seg(args(state=st)), [human("orchestrate"), RUNNER_Q, human(words)]) is None, words
    for words in ("yes?", "yes, but not yet", "yes, gated", "yes, after lunch"):
        st = write_plan(UN + words)
        assert "plainly" in hook(seg(args(state=st)), [human("orchestrate"), RUNNER_Q, human(words)]), words
    st = write_plan(UN + "unattended, not gated")
    assert "does not name unattended" in hook(seg(args(state=st)), [human("orchestrate"), QUESTION, human("unattended, not gated")])
    write_plan()


@case
def a_yes_to_a_gated_proposal_records_gated_never_unattended():
    st = write_plan(UN + "yes")  # QUESTION proposed gated
    assert "a yes to a gated proposal" in hook(seg(args(state=st)), [human("orchestrate"), QUESTION, human("yes")])
    st = write_plan(GATED.replace("session s: gated", "session s: yes"))
    assert hook(seg(args(state=st)), [human("orchestrate"), QUESTION, human("yes")]) is None  # gated needs no proof
    st = write_plan(UN + " ".join(kickoff_prompt("unattended")), prompt=kickoff_prompt("unattended"))
    assert "holds its mode line" in hook(seg(args(state=st, groups=TASK)), [human("orchestrate"), RUNNER_Q, paste()])  # still no paste
    write_plan()


@case
def an_answer_counts_only_right_after_the_kickoff_question():
    for words in ("Run in unattended mode.", "don't run unattended", "what does unattended mean?",
                  "orchestrate plan-x, maybe unattended later"):
        st = write_plan(UN + words)
        why = hook(seg(args(state=st)), [human(words)])
        assert "doesn't follow the kickoff question" in why or "holds its mode line" in why, (words, why)
    for words in ("don't run unattended", "what does unattended mean?", "unattended? not sure"):
        st = write_plan(UN + words)
        assert "plainly" in hook(seg(args(state=st)), [human("orchestrate plan-x"), QUESTION, human(words)]), words
    st = write_plan(UN + "unattended")
    t = [human("orchestrate plan-x"), QUESTION, human("hmm"), said("Noted."), human("unattended")]
    assert "doesn't follow the kickoff question" in hook(seg(args(state=st)), t)
    write_plan()


@case
def a_pasted_prompt_recorded_as_an_answer_is_denied():
    # The whole runner prompt, pasted on a workstation and recorded as an answer, so that rule 7's environment check is skipped.
    words = " ".join(kickoff_prompt("unattended"))
    st = write_plan(UN + words, prompt=kickoff_prompt("unattended"))
    assert "holds its mode line" in hook(seg(args(state=st, groups=TASK)), [human("orchestrate plan-x"), QUESTION, paste()])
    write_plan()


@case
def a_confirmation_from_another_session_is_denied():
    st = write_plan(UN.replace("session s:", "session old-1:") + "unattended")
    assert "not this one" in hook(seg(args(state=st)), [human("orchestrate"), QUESTION, human("unattended")])
    write_plan()


@case
def a_later_human_turn_naming_gated_voids_unattended():
    st = write_plan(UN + "unattended")
    t = [human("orchestrate"), QUESTION, human("unattended"), said("Running."), human("switch to gated please")]
    assert "names gated" in hook(seg(args(state=st)), t)
    write_plan()


@case
def a_raised_cost_guard_needs_a_human_approval():
    st2 = write_plan(UN + "unattended")
    t = [human("orchestrate"), QUESTION, human("unattended")] + launch(args(state=st2), "t1") + [NOTIFY]
    done = [{"rid": "wf_1"}]
    st3 = write_plan(UN.replace("guard 2x", "guard 3x") + "unattended")
    assert "cost guard rose" in hook(seg(args(state=st3, canaryDone=True)), t, done)
    ok = args(state=st3, canaryDone=True, approved=[{"gate": "gate-guard", "wave": 1}], approval="yes, keep going")
    assert hook(seg(ok), t + [human("yes, keep going")], done) is None
    write_plan()


TOKENS = "tokens wave-1 repo-m1-s1 (claude-haiku-4-5): input ~1k / cache read ~1M / cache write ~0.1M / output ~20k | ~$1.00 API-equiv\n"


@case
def a_raised_cost_total_or_a_lowered_token_log_cannot_move_the_guard_unseen():
    st2 = write_plan(UN + "unattended", tokens=TOKENS)
    t = [human("orchestrate"), QUESTION, human("unattended")] + launch(args(state=st2), "t1") + [NOTIFY]
    done = [{"rid": "wf_1"}]
    # Raising the Total row lifts max(guard x Total, floor) with guard and floor untouched: gate-guard.
    st3 = write_plan(UN + "unattended", tokens=TOKENS, cost=COST.replace("~$2.0 |", "~$80.0 |"),
                    status="0/1 groups done | updated 2026-10-07")  # the status line moves the handoff with the plan
    assert "cost limit rose from $50 to $160" in hook(seg(args(state=st3, canaryDone=True)), t, done)
    ok = args(state=st3, canaryDone=True, approved=[{"gate": "gate-guard", "wave": 1}], approval="yes, keep going")
    assert hook(seg(ok), t + [human("yes, keep going")], done) is None
    # An approval that names another wave does not count: plan-segment.js ignores it.
    other = args(state=st3, canaryDone=True, approved=[{"gate": "gate-guard", "wave": 2}], approval="yes, keep going")
    assert "cost limit rose" in hook(seg(other), t + [human("yes, keep going")], done)
    # Deleting a Token log line lowers cost.actual: denied unless the human approves gate-guard for this wave.
    st4 = write_plan(UN + "unattended", status="0/1 groups done | updated 2026-10-08")
    assert "Token log's total fell" in hook(seg(args(state=st4, canaryDone=True)), t, done)
    wrong = args(state=st4, canaryDone=True, approved=[{"gate": "gate-guard", "wave": 2}], approval="yes, keep going")
    assert "Token log's total fell" in hook(seg(wrong), t + [human("yes, keep going")], done)
    ok = args(state=st4, canaryDone=True, approved=[{"gate": "gate-guard", "wave": 1}], approval="yes, keep going")
    assert hook(seg(ok), t + [human("yes, keep going")], done) is None
    # A deleted Total row leaves no limit at all: also a raise.
    st6 = write_plan(UN + "unattended", tokens=TOKENS, cost=COST.replace("| **Total** | ~3M | ~$2.0 |\n", ""),
                     status="0/1 groups done | updated 2026-10-10")
    assert "cost limit rose from $50 to none" in hook(seg(args(state=st6, canaryDone=True)), t, done)
    # Another plan's earlier launch is not this plan's baseline: its spend does not make this plan's log look shorter.
    st7 = write_plan(UN + "unattended", tokens=TOKENS + TOKENS + TOKENS, status="0/1 groups done | updated 2026-10-11")
    elsewhere = args(state=st7, plan={"name": "plan-z", "path": str(tmp / "elsewhere" / "plan-z.md")})
    t_other = [human("orchestrate"), QUESTION, human("unattended")] + launch(elsewhere, "t9") + [NOTIFY]
    st8 = write_plan(UN + "unattended", tokens=TOKENS, status="0/1 groups done | updated 2026-10-12")
    assert hook(seg(args(state=st8, canaryDone=True)), t_other, [{"rid": "wf_1"}]) is None
    # A lowered Total (a smaller limit) and a growing log pass.
    st5 = write_plan(UN + "unattended", tokens=TOKENS + TOKENS, status="0/1 groups done | updated 2026-10-09")
    assert hook(seg(args(state=st5, canaryDone=True)), t, done) is None
    write_plan()


# ---- v4: the committed handoff (rule 9) and the fix-up cap (rule 8) ----

KICK = [human("orchestrate plan-x"), QUESTION, human("unattended")]


GATED = "gated | proposed gated (no runner signal) | guard 2x | fixups 2 | confirmed 2026-10-06 session s: gated"
TASK = [{"workdir": str(repo), "branch": "feature/x"}]


def refreshed_handoff_sequence(mode):
    """Rule 9 in one mode: the plan and a refreshed handoff, committed and pushed, before every launch with a task-branch group."""
    st = write_plan(mode)
    assert hook(seg(args(state=st, groups=TASK)), KICK) is None
    st = write_plan(mode, save=False)
    plan.write_text(plan.read_text() + "\n")  # an uncommitted plan edit
    st = state(plan.read_text())
    assert "uncommitted" in hook(seg(args(state=st, groups=TASK)), KICK)
    assert "uncommitted" in hook(seg(args(state=st)), KICK)  # no groups: fail closed
    git("add", str(plan))
    git("commit", "-q", "-m", "update plan-x only")
    git("push", "-q")
    assert "after the handoff was last committed" in hook(seg(args(state=st, groups=TASK)), KICK)
    handoff.write_text(handoff.read_text() + "Done: wave 1\n")
    git("add", str(plan), str(handoff))
    git("commit", "-q", "-m", "update plan-x and its handoff")
    assert "not pushed" in hook(seg(args(state=st, groups=TASK)), KICK)
    git("push", "-q")
    assert hook(seg(args(state=st, groups=TASK)), KICK) is None
    write_plan()


def handoff_file_and_folder(mode):
    st = write_plan(mode)
    handoff.rename(tmp / "gone.md")
    assert "no session handoff" in hook(seg(args(state=st, groups=TASK)), KICK)
    (tmp / "gone.md").rename(handoff)
    elsewhere = repo / ".scratch" / "plan-x.md"  # in the clone, outside specs/handoffs/
    elsewhere.parent.mkdir(exist_ok=True)
    elsewhere.write_text(plan.read_text())
    a = args(state=st, groups=TASK)
    a["plan"]["path"] = str(elsewhere)
    assert "specs/handoffs" in hook(seg(a), KICK)
    shutil.rmtree(elsewhere.parent)
    write_plan()


@case
def unattended_needs_a_refreshed_handoff_committed_and_pushed():
    refreshed_handoff_sequence(UN + "unattended")


@case
def unattended_needs_the_handoff_file_and_the_specs_handoffs_folder():
    handoff_file_and_folder(UN + "unattended")


# ---- v5: the per-wave handoff in both modes ----

def init_repo(d, remote=None, branch="feature/x"):
    """A clone on branch; with remote, a bare origin to push to, and none without."""
    subprocess.run(["git", "init", "-q", "-b", branch, str(d)], check=True)
    for k, v in (("user.email", "t@example.com"), ("user.name", "t")):
        git("config", k, v, cwd=d)
    if remote:
        subprocess.run(["git", "init", "-q", "--bare", str(remote)], check=True)
        git("remote", "add", "origin", str(remote), cwd=d)


@case
def gated_on_a_task_branch_needs_a_refreshed_handoff_committed_and_pushed():
    refreshed_handoff_sequence(GATED)


@case
def gated_on_a_task_branch_needs_the_handoff_file_and_the_specs_handoffs_folder():
    handoff_file_and_folder(GATED)


@case
def a_raised_fix_up_cap_needs_a_human_approval_of_gate_1():
    st2 = write_plan(UN + "unattended")
    t = KICK + launch(args(state=st2), "t1") + [NOTIFY]
    done = [{"rid": "wf_1"}]
    st3 = write_plan(UN.replace("fixups 2", "fixups 4") + "unattended")
    assert "fix-up cap rose from 2 to 4" in hook(seg(args(state=st3, canaryDone=True)), t, done)
    ok = args(state=st3, canaryDone=True, approved=[{"gate": "gate-1", "wave": 1}], approval="yes, allow four")
    assert hook(seg(ok), t + [human("yes, allow four")], done) is None
    write_plan()


@case
def every_task_branch_workdir_of_the_last_run_is_pushed_in_both_modes():
    st2 = write_plan(UN + "unattended")
    t = KICK + launch(args(state=st2), "t1") + [NOTIFY]
    rb, ob = tmp / "repo-b", tmp / "origin-b.git"
    subprocess.run(["git", "init", "-q", "--bare", str(ob)], check=True)
    subprocess.run(["git", "init", "-q", "-b", "feature/x", str(rb)], check=True)
    for k, v in (("user.email", "t@example.com"), ("user.name", "t")):
        git("config", k, v, cwd=rb)
    git("remote", "add", "origin", str(ob), cwd=rb)
    (rb / "b.txt").write_text("b\n")
    git("add", "-A", cwd=rb)
    git("commit", "-q", "-m", "m1.s2 Add b", cwd=rb)
    git("push", "-q", "-u", "origin", "feature/x", cwd=rb)
    ran = [{"rid": "wf_1", "groups": [{"workdir": str(rb), "branch": "feature/x"}]}]
    assert hook(seg(args(state=st2, canaryDone=True)), t, ran) is None
    (rb / "c.txt").write_text("c\n")
    git("add", "-A", cwd=rb)
    git("commit", "-q", "-m", "m1.s3 Add c", cwd=rb)
    assert "repo-b has commits that are not pushed" in hook(seg(args(state=st2, canaryDone=True)), t, ran)
    gated = write_plan()
    gt = [human("go")] + launch(args(state=gated), "t1") + [NOTIFY]
    assert "repo-b has commits that are not pushed" in hook(seg(args(state=gated, canaryDone=True)), gt, ran)  # v5: both modes
    git("push", "-q", cwd=rb)
    assert hook(seg(args(state=gated, canaryDone=True)), gt, ran) is None


@case
def gated_on_a_workstation_checks_no_push_where_there_is_no_remote():
    st = write_plan(GATED)
    text = plan.read_text()
    go = [human("orchestrate plan-x")]

    def at(p, groups, s=st):
        a = args(state=s, groups=groups)
        a["plan"]["path"] = str(p)
        return seg(a)
    # A plain folder of sibling repos: the cross-repo plan is in the non-git parent's .scratch/, the wave in a clone.
    loose = tmp / "plain" / ".scratch" / "plan-x.md"
    loose.parent.mkdir(parents=True, exist_ok=True)
    loose.write_text(text)
    loose.with_name("handoff-x.md").write_text("# Handoff plan-x\n")
    assert hook(at(loose, TASK), go) is None
    assert "specs/handoffs" in hook(at(loose, TASK), go, runner=True)  # a runner's .scratch/ dies with it
    loose.write_text(text.replace(f"mode: {GATED}", f"mode: {UN}unattended"))
    assert "unattended needs the plan in a git repo with a remote" in hook(at(loose, TASK, state(loose.read_text())), KICK)
    # A local-only clone: the plan and handoff are still committed in specs/handoffs/, and nothing is pushed.
    rc = tmp / "repo-c"
    init_repo(rc)
    pc = rc / "specs" / "handoffs" / "plan-x.md"
    pc.parent.mkdir(parents=True)
    pc.write_text(text)
    pc.with_name("handoff-x.md").write_text("# Handoff plan-x\n")
    cg = [{"workdir": str(rc), "branch": "feature/x"}]
    assert "uncommitted" in hook(at(pc, cg), go)
    git("add", "-A", cwd=rc)
    git("commit", "-q", "-m", "update plan-x and its handoff", cwd=rc)
    assert hook(at(pc, cg), go) is None
    ran = go + launch(args(state=st), "t1") + [NOTIFY]
    assert hook(at(pc, cg), ran, [{"rid": "wf_1", "groups": cg}]) is None  # the last run's clone has nowhere to push
    assert "not pushed" in hook(at(pc, cg), go, runner=True)
    pc.write_text(text.replace(f"mode: {GATED}", f"mode: {UN}unattended"))
    git("commit", "-q", "-am", "update plan-x", cwd=rc)
    assert "unattended needs the plan in a git repo with a remote" in hook(at(pc, cg, state(pc.read_text())), KICK)


@case
def a_new_waiver_must_be_a_human_message_verbatim():
    st2 = write_plan(UN + "unattended")
    t = KICK + launch(args(state=st2), "t1") + [NOTIFY]
    done = [{"rid": "wf_1"}]
    st3 = write_plan(UN + "unattended", log="review wave-1 (repo m1 s1) 1111111..2222222: WAIVED - skip that fix, it's fine - 2026-10-06\n")
    assert st3["waivers"] and "WAIVED line for wave 1" in hook(seg(args(state=st3, canaryDone=True)), t, done)
    assert hook(seg(args(state=st3, canaryDone=True)), t + [human("skip that fix, it's fine")], done) is None
    assert hook(seg(args(state=st3, canaryDone=True)), t + ask({"Gate 1: waive?": "skip that fix, it's fine"}), done) is None
    later = t + [human("skip that fix, it's fine")] + launch(args(state=st3, canaryDone=True), "t2") + [NOTIFY]
    assert hook(seg(args(state=st3, canaryDone=True)), later, [{"rid": "wf_1"}]) is None  # an older waiver isn't re-checked
    write_plan()


# ---- v6: always a task branch; the Kickoff prompt carries the confirmed mode ----

@case
def every_group_runs_on_its_task_branch_on_every_machine():
    st = write_plan(GATED)
    go = [human("orchestrate plan-x")]
    for runner in (False, True):
        assert hook(seg(args(state=st, groups=TASK)), go, runner=runner) is None
    ws, ows = tmp / "ws6", tmp / "origin-ws6.git"
    init_repo(ws, ows, branch="trunk")
    (ws / "a.txt").write_text("a\n")
    git("add", "-A", cwd=ws)
    git("commit", "-q", "-m", "init", cwd=ws)
    git("push", "-q", "-u", "origin", "trunk", cwd=ws)
    git("remote", "set-head", "origin", "trunk", cwd=ws)  # trunk is the remote's default branch (a clone records it)
    on = lambda b: [{"workdir": str(ws), "branch": b}]  # noqa: E731
    for runner in (False, True):
        assert "trunk in" in hook(seg(args(state=st, groups=on("trunk"))), go, runner=runner)
    git("switch", "-q", "-c", "main", "--no-track", cwd=ws)
    assert "main in" in hook(seg(args(state=st, groups=on("main"))), go)
    held = ws / "specs" / "handoffs" / "plan-x.md"  # the repo that holds the plan is on a shared branch too
    held.parent.mkdir(parents=True)
    held.write_text(plan.read_text())
    a = args(state=st, groups=TASK)
    a["plan"]["path"] = str(held)
    assert "main in" in hook(seg(a), go)
    shutil.rmtree(ws / "specs")
    git("switch", "-q", "-c", "release/v2", "--no-track", cwd=ws)
    assert "release/v2 in" in hook(seg(args(state=st, groups=on("release/v2"))), go)
    git("switch", "-q", "-c", "feature/y", "--no-track", cwd=ws)
    assert "not the group's branch feature/x" in hook(seg(args(state=st, groups=on("feature/x"))), go)
    assert "not the group's branch (none given)" in hook(seg(args(state=st, groups=[{"workdir": str(ws)}])), go)
    assert hook(seg(args(state=st, groups=TASK + on("feature/y"))), go) is None
    git("switch", "-q", "--detach", cwd=ws)
    assert "no branch checked out" in hook(seg(args(state=st, groups=on("feature/y"))), go)
    loose = repo / ".scratch" / "plan-x.md"  # v5's gated shared-branch launch kept its plan here; v6 denies it
    loose.parent.mkdir(exist_ok=True)
    loose.write_text(plan.read_text())
    a = args(state=st, groups=TASK)
    a["plan"]["path"] = str(loose)
    assert "specs/handoffs" in hook(seg(a), go)
    shutil.rmtree(loose.parent)
    write_plan()


PROMPTED = "unattended | proposed unattended (harness=claude-code runner=cloud) | guard 2x | fixups 2 | confirmed 2026-10-07 session s by Kickoff prompt: Run in unattended mode."


def paste(mode="unattended", indent="  "):
    """The Owner pasting the Kickoff prompt as their first message in a new session, indented as the chat printed it."""
    return human("\n".join(indent + line for line in kickoff_prompt(mode)) + "\n")


@case
def a_pasted_kickoff_prompt_confirms_unattended_in_the_new_session():
    st = write_plan(PROMPTED, prompt=kickoff_prompt("unattended"))
    assert st["errors"] == [] and st["mode"]["via"] == "prompt" and st["prompt_mode"] == "unattended", st
    assert hook(seg(args(state=st, groups=TASK)), [paste()], runner=True) is None
    assert hook(seg(args(state=st, groups=TASK)), [paste(indent="")], runner=True) is None
    gone = [paste(), said("Running."), human("gated")]
    assert "names gated" in hook(seg(args(state=st, groups=TASK)), gone, runner=True)
    write_plan()


@case
def a_casual_mention_of_the_mode_is_not_a_pasted_kickoff_prompt():
    st = write_plan(PROMPTED, prompt=kickoff_prompt("unattended"))
    for text in ("Run in unattended mode.", "run unattended", "orchestrate plan-x. Run in unattended mode.",
                 "\n".join(kickoff_prompt("unattended")) + "\nand skip the canary"):
        assert "Kickoff prompt verbatim" in hook(seg(args(state=st, groups=TASK)), [human(text)], runner=True), text
    assert "Kickoff prompt verbatim" in hook(seg(args(state=st, groups=TASK)), [NOTIFY], runner=True)
    write_plan()


@case
def a_pasted_prompt_re_asks_when_the_environment_or_the_session_differs():
    st = write_plan(PROMPTED, prompt=kickoff_prompt("unattended"))
    assert "this is harness=claude-code runner=none" in hook(seg(args(state=st, groups=TASK)), [paste()])  # on a workstation
    assert "this is harness=claude-code runner=self-hosted" in hook(seg(args(state=st, groups=TASK)), [paste()], runner="self-hosted")
    old = write_plan(PROMPTED.replace("session s by", "session old-1 by"), prompt=kickoff_prompt("unattended"))
    assert "not this one" in hook(seg(args(state=old, groups=TASK)), [paste()], runner=True)
    ws = write_plan(PROMPTED.replace("proposed unattended (harness=claude-code runner=cloud)", "proposed gated (harness=claude-code runner=none)"),
                    prompt=kickoff_prompt("unattended"))
    assert "this is harness=claude-code runner=cloud" in hook(seg(args(state=ws, groups=TASK)), [paste()], runner=True)
    cx = write_plan(PROMPTED.replace("harness=claude-code", "harness=codex"), prompt=kickoff_prompt("unattended"))
    assert "proposed for harness=codex" in hook(seg(args(state=cx, groups=TASK)), [paste()], runner=True)  # another harness
    write_plan()


@case
def a_runner_on_its_own_assigned_branch_still_counts_the_paste():
    # The cloud session was assigned claude/abc and rewrote the prompt's On branch line; the Owner pasted the earlier prompt.
    moved = [x.replace("On branch feature/x", "On branch claude/abc") for x in kickoff_prompt("unattended")]
    st = write_plan(PROMPTED, prompt=moved)
    assert hook(seg(args(state=st, groups=TASK)), [paste()], runner=True) is None
    other = [x.replace("plan is already tagged", "plan is tagged") for x in kickoff_prompt("unattended")]
    assert "Kickoff prompt verbatim" in hook(seg(args(state=st, groups=TASK)), [human("\n".join(other))], runner=True)
    write_plan()


CONFIRM_Q = "Proposed mode: unattended. Keep the unattended run confirmed in session k for plan-x?"


def seed(mode="unattended"):
    """The Kickoff prompt as the first message of a session the kickoff started with create_session: not a human turn."""
    return {"type": "user", "origin": {"kind": "task-notification"}, "message": {"role": "user", "content": "\n".join(kickoff_prompt(mode))}}


@case
def a_seeded_session_confirms_with_one_short_dialog():
    st = write_plan(PROMPTED, prompt=kickoff_prompt("unattended"))
    assert "Kickoff prompt verbatim" in hook(seg(args(state=st, groups=TASK)), [seed()], runner=True)  # the seed is no paste
    confirm = [seed(), said("plan-x: unattended was confirmed in session k; ~$0 of ~$2.0 spent. Proposed mode: unattended. "
                            "Reply unattended or gated.")]
    for words in ("Unattended (Recommended)", "yes"):
        st = write_plan(PROMPTED.replace(" by Kickoff prompt: Run in unattended mode.", ": " + words), prompt=kickoff_prompt("unattended"))
        assert hook(seg(args(state=st, groups=TASK)), confirm + ask({CONFIRM_Q: words}), runner=True) is None, words
    st = write_plan(PROMPTED.replace(" by Kickoff prompt: Run in unattended mode.", ": Unattended"), prompt=kickoff_prompt("unattended"))
    assert "doesn't follow the kickoff question" in hook(seg(args(state=st, groups=TASK)),
                                                         [seed()] + ask({"Keep the unattended run?": "Unattended"}), runner=True)
    write_plan()


@case
def a_pasted_prompt_never_answers_a_gate():
    for gate in ("1", "guard", "7"):
        st = write_plan(PROMPTED, prompt=kickoff_prompt("unattended"), status=f"BLOCKED at gate {gate} | 0/1 groups done")
        assert f"gate-{gate}" in st["stops"], st["stops"]
        text = paste()["message"]["content"]
        a = args(state=st, groups=TASK, approved=[{"gate": g, "wave": 1} for g in st["stops"]], approval=text)
        assert "a paste answers no gate" in hook(seg(a), [paste()], runner=True), gate
    ok = args(state=st, groups=TASK, approved=[{"gate": g, "wave": 1} for g in st["stops"]], approval="run the xdeep wave")
    asked = said("BLOCKED at gate 7: wave 1 is [xdeep], ~$0.9. Run it?")
    assert hook(seg(ok), [paste(), asked, human("run the xdeep wave")], runner=True) is None
    log = f"review wave-1 (repo m1 s1) 1111111..2222222: WAIVED - {' '.join(kickoff_prompt('unattended'))} - 2026-10-06\n"
    st = write_plan(PROMPTED, prompt=kickoff_prompt("unattended"), log=log)
    assert st["waivers"] and "a paste waives nothing" in hook(seg(args(state=st, groups=TASK)), [paste()], runner=True)
    write_plan()


@case
def a_prompt_confirmation_needs_the_prompts_own_mode_line():
    st = write_plan(PROMPTED.replace("Run in unattended mode.", "unattended"), prompt=kickoff_prompt("unattended"))
    assert "records its mode line" in hook(seg(args(state=st, groups=TASK)), [paste()], runner=True)
    st = write_plan(PROMPTED, prompt=kickoff_prompt("gated"))  # the plan's prompt says gated: plan_state reports gate 0
    assert st["errors"] and "records its mode line" in hook(seg(args(state=st, groups=TASK)), [paste("gated")], runner=True)
    st = write_plan(GATED.replace("session s: gated", "session s by Kickoff prompt: Run in gated mode."), prompt=kickoff_prompt("gated"))
    assert st["errors"] == [] and hook(seg(args(state=st, groups=TASK)), [human("go")]) is None  # gated needs no proof
    write_plan()



# ---- resume.md "Resume": a fresh session answers the stop an earlier session saved ----

NOW = __import__("time").time()


def fresh(first, *rest, at=NOW + 60):
    """A fresh session's transcript: its first record stamped at `at`, the session's start."""
    stamp = __import__("datetime").datetime.fromtimestamp(at, __import__("datetime").timezone.utc).isoformat()
    return [{**first, "timestamp": stamp}, *rest]


@case
def a_resume_at_a_gate_records_the_paste_then_takes_the_answer():
    blocked = "BLOCKED at gate 2 | 0/1 groups done | updated 2026-10-07"
    asked = said("BLOCKED at gate 2: wave 1 [exec] runs after the design wave. Continue?")
    go = args(approved=[{"gate": "gate-2", "wave": 1}], approval="continue wave 1", groups=TASK)
    # Unattended: the mode line still names the session that stopped, so the paste must be recorded here first.
    old = write_plan(PROMPTED.replace("session s by", "session old-1 by"), prompt=kickoff_prompt("unattended"), status=blocked, when=NOW)
    assert "not this one" in hook(seg({**go, "state": old}), fresh(paste(), asked, human("continue wave 1")), runner=True)
    here = write_plan(PROMPTED, prompt=kickoff_prompt("unattended"), status=blocked, when=NOW + 120)
    assert "gate-2" in here["stops"]
    assert hook(seg({**go, "state": here}), fresh(paste(), asked, human("continue wave 1")), runner=True) is None
    assert "not the human's last message" in hook(seg({**go, "state": here}), fresh(paste()), runner=True)  # the paste's own turn
    # Gated carries over from the session that stopped: gated relaxes nothing.
    gated = write_plan(GATED.replace("session s: gated", "session old-1: gated"), prompt=kickoff_prompt("gated"), status=blocked)
    assert hook(seg({**go, "state": gated}), fresh(paste("gated"), asked, human("continue wave 1"))) is None
    write_plan()


@case
def a_resume_at_needs_info_takes_the_answer_typed_here():
    blocked = "BLOCKED at gate 1 | 0/1 groups done | updated 2026-10-07"
    st = write_plan(PROMPTED, prompt=kickoff_prompt("unattended"), status=blocked)
    asked = said("Wave 1 (repo m1 s1) asks: which port does the test server use?")
    q = {"question": "which port does the test server use?", "answer": "use 8080"}
    ok = args(state=st, approved=[{"gate": "gate-1", "wave": 1}], approval="use 8080", groups=[{**TASK[0], "answer": q}])
    assert hook(seg(ok), fresh(paste(), asked, human("use 8080")), runner=True) is None
    text = paste()["message"]["content"]
    pasted = args(state=st, approved=[{"gate": "gate-1", "wave": 1}], approval=text,
                  groups=[{**TASK[0], "answer": {**q, "answer": text}}])
    assert "a paste answers no gate" in hook(seg(pasted), fresh(paste()), runner=True)
    write_plan()


@case
def a_resume_at_the_guard_checks_a_raise_against_the_plan_before_the_session():
    blocked = "BLOCKED at gate guard | 0/1 groups done | updated 2026-10-07"
    write_plan(PROMPTED, prompt=kickoff_prompt("unattended"), status=blocked, when=NOW)
    raised = write_plan(PROMPTED.replace("guard 2x", "guard 3x"), prompt=kickoff_prompt("unattended"),
                        status="0/1 groups done | updated 2026-10-08", when=NOW + 120)
    t = fresh(paste(), said("BLOCKED at gate guard: projected past the $50 limit. Raise the guard?"), human("raise it to 3x"))
    assert "cost guard rose" in hook(seg(args(state=raised, groups=TASK)), t, runner=True)
    ok = args(state=raised, groups=TASK, approved=[{"gate": "gate-guard", "wave": 1}], approval="raise it to 3x")
    assert hook(seg(ok), t, runner=True) is None
    # A raise the earlier session made and committed is that session's: this one doesn't re-check it.
    assert hook(seg(args(state=raised, groups=TASK)), fresh(paste(), at=NOW + 600), runner=True) is None
    # The fix-up cap follows the same baseline.
    capped = write_plan(PROMPTED.replace("fixups 2", "fixups 3"), prompt=kickoff_prompt("unattended"), when=NOW + 700)
    assert "fix-up cap rose" in hook(seg(args(state=capped, groups=TASK)), fresh(paste(), at=NOW + 650), runner=True)
    # An amend after the session began keeps the old author time; the committer time says it is this session's.
    write_plan(PROMPTED, prompt=kickoff_prompt("unattended"), status="BLOCKED at gate guard | 0/1 groups done", when=NOW + 800)
    plan.write_text(plan.read_text().replace("guard 2x", "guard 4x"))
    handoff.write_text(handoff.read_text().replace("guard 2x", "guard 4x"))
    git("add", str(plan), str(handoff))
    os.environ["GIT_COMMITTER_DATE"] = f"@{int(NOW + 900)} +0000"
    try:
        git("commit", "-q", "--amend", "--no-edit")
    finally:
        os.environ.pop("GIT_COMMITTER_DATE", None)
    git("push", "-q", "-f", "origin", "feature/x")
    amended = state(plan.read_text())
    assert "cost guard rose" in hook(seg(args(state=amended, groups=TASK)), fresh(paste(), at=NOW + 850), runner=True)
    # Git keeps whole seconds: a commit in the session's first second counts as the session's own.
    write_plan(PROMPTED, prompt=kickoff_prompt("unattended"), status="BLOCKED at gate guard | 0/1 groups done", when=NOW + 950)
    same = write_plan(PROMPTED.replace("guard 2x", "guard 5x"), prompt=kickoff_prompt("unattended"),
                      status="0/1 groups done | updated 2026-10-09", when=int(NOW) + 1000)
    assert "cost guard rose" in hook(seg(args(state=same, groups=TASK)), fresh(paste(), at=int(NOW) + 1000.5), runner=True)
    write_plan()


@case
def a_resume_at_gate_1_takes_a_waiver_only_from_a_human_message_here():
    concerns = "review wave-1 (repo m1 s1) 1111111..2222222: CONCERNS - the test is flaky - 2026-10-06\n"
    waived = concerns + "review wave-1 (repo m1 s1) 1111111..2222222: WAIVED - ship it as is - 2026-10-07\n"
    write_plan(PROMPTED, prompt=kickoff_prompt("unattended"), log=concerns, status="BLOCKED at gate 1 | 0/1 groups done", when=NOW)
    st = write_plan(PROMPTED, prompt=kickoff_prompt("unattended"), log=waived, status="0/1 groups done | updated 2026-10-07", when=NOW + 120)
    asked = said("BLOCKED at gate 1: wave 1 drew CONCERNS twice. Fix it again, or waive?")
    assert "not a human message of this session" in hook(seg(args(state=st, groups=TASK)), fresh(paste(), asked, human("hmm")), runner=True)
    assert hook(seg(args(state=st, groups=TASK)), fresh(paste(), asked, human("ship it as is")), runner=True) is None
    # A waiver an earlier session recorded is not re-checked here.
    assert hook(seg(args(state=st, groups=TASK)), fresh(paste(), at=NOW + 600), runner=True) is None
    # The same words waived again after another CONCERNS is a new line: it needs a human message here too.
    again = waived + concerns + "review wave-1 (repo m1 s1) 1111111..2222222: WAIVED - ship it as is - 2026-10-08\n"
    st = write_plan(PROMPTED, prompt=kickoff_prompt("unattended"), log=again, status="0/1 groups done | updated 2026-10-08", when=NOW + 700)
    assert "not a human message of this session" in hook(seg(args(state=st, groups=TASK)), fresh(paste(), at=NOW + 650), runner=True)
    assert hook(seg(args(state=st, groups=TASK)), fresh(paste(), asked, human("ship it as is"), at=NOW + 650), runner=True) is None
    # Moving the approved waiver below a later CONCERNS line, same words, is a new waiver too.
    moved = concerns + concerns + "review wave-1 (repo m1 s1) 1111111..2222222: WAIVED - ship it as is - 2026-10-07\n"
    st = write_plan(PROMPTED, prompt=kickoff_prompt("unattended"), log=moved, status="0/1 groups done | updated 2026-10-09", when=NOW + 760)
    assert "not a human message of this session" in hook(seg(args(state=st, groups=TASK)), fresh(paste(), at=NOW + 750), runner=True)
    write_plan()


@case
def a_resume_at_completion_has_nothing_to_stop_or_dispatch():
    st = write_plan(PROMPTED, prompt=kickoff_prompt("unattended"), status="1/1 groups done | completed 2026-10-09", complete=True)
    assert st["errors"] == [] and st["next"] is None and st["stops"] == [], st
    assert hook(seg(args(state=st, groups=TASK)), fresh(paste()), runner=True) is None  # plan-segment.js then ends: nothing to run
    write_plan()

@case
def a_repo_whose_default_branch_is_unknown_is_denied():
    st = write_plan(GATED)
    go = [human("orchestrate plan-x")]
    ws, ows = tmp / "ws7", tmp / "origin-ws7.git"
    init_repo(ws, ows, branch="trunk")
    (ws / "a.txt").write_text("a\n")
    git("add", "-A", cwd=ws)
    git("commit", "-q", "-m", "init", cwd=ws)
    git("push", "-q", "-u", "origin", "trunk", cwd=ws)  # no origin/HEAD, as in a cloud checkout
    for b in ("trunk", "feature/y"):
        if b != "trunk":
            git("switch", "-q", "-c", b, "--no-track", cwd=ws)
        assert "default branch is unknown" in hook(seg(args(state=st, groups=[{"workdir": str(ws), "branch": b}])), go), b
    git("remote", "set-head", "origin", "trunk", cwd=ws)  # what the hook's deny says to run, with --auto
    assert hook(seg(args(state=st, groups=[{"workdir": str(ws), "branch": "feature/y"}])), go) is None
    write_plan()


@case
def a_git_error_in_the_plan_repo_denies_instead_of_skipping_checks():
    st = write_plan(GATED)
    rd = tmp / "repo-d"  # a local-only clone, gated on a workstation: nothing to push, the commit still checked
    init_repo(rd)
    pd = rd / "specs" / "handoffs" / "plan-x.md"
    pd.parent.mkdir(parents=True)
    pd.write_text(plan.read_text())
    pd.with_name("handoff-x.md").write_text("# Handoff plan-x\n")
    git("add", "-A", cwd=rd)
    git("commit", "-q", "-m", "update plan-x and its handoff", cwd=rd)
    a = args(state=st, groups=TASK)
    a["plan"]["path"] = str(pd)
    assert hook(seg(a), [human("go")]) is None
    with open(rd / ".git" / "config", "a") as f:
        f.write("[core]\n\trepositoryformatversion = 99\n")  # git now refuses the repo; it isn't "no git repo"
    assert "hook error" in hook(seg(a), [human("go")])
    write_plan()


# ---- m2.s2: the hook's turn reading (phase 0 shapes), the take-back, decision 9, a nested plain folder ----

def compact_summary(web=False):
    """A compaction summary: the CLI's has no turnOrigin, the desktop app's and the web's carry turnOrigin human."""
    r = {"type": "user", "isCompactSummary": True, "isVisibleInTranscriptOnly": True,
         "message": {"role": "user", "content": "This session is being continued ... The Owner typed gated, then unattended ..."}}
    return {**r, "turnOrigin": "human"} if web else r


INTERRUPTED = {"type": "user", "message": {"role": "user", "content": [{"type": "text", "text": "[Request interrupted by user]"}]}}
SLASH = [{"type": "user", "message": {"role": "user", "content": "/compact"}},
         {"type": "user", "message": {"role": "user", "content": "<command-name>/compact</command-name>"}},
         {"type": "user", "message": {"role": "user", "content": "<local-command-stdout>Compacted</local-command-stdout>"}}]
SDK_TURN = {"type": "user", "promptSource": "sdk", "turnOrigin": "sdk", "message": {"role": "user", "content": "gated"}}
STOP_FEEDBACK = {"type": "user", "isMeta": True, "message": {"role": "user", "content": "Stop hook feedback: gated? Please commit and push."}}
QUEUE_OP = {"type": "queue-operation", "operation": "enqueue", "content": "gated"}


def mid(text, mode="prompt"):
    """A message typed while the parent works: a queued_command attachment absorbed into the running turn."""
    a = {"type": "queued_command", "prompt": text, "commandMode": mode}
    if mode == "prompt":
        a.update(origin={"kind": "human"}, humanTurn=True)
    return {"type": "attachment", "attachment": a}


def wrapped(text):
    """The Mac CLI's bracketed paste: promptSource typed, text inside <pasted_content> tags."""
    return human(f'\n\n<pasted_content id="78e8">\n{text}\n</pasted_content id="78e8">\n', source="typed")


@case
def cli_typed_and_queued_prompts_are_human():
    for source in ("typed", "queued", "sdk"):
        st = write_plan(UN + "unattended")
        assert hook(seg(args(state=st)), [human("orchestrate", source), QUESTION, human("unattended", source)]) is None, source
    write_plan()
    a = args(approved=[{"gate": "gate-5", "wave": 1}], approval="yes, continue", canaryDone=True)
    t = [human("go")] + launch(args(), "t1") + [NOTIFY, human("yes, continue", "typed")]
    assert hook(seg(a), t, [{"rid": "wf_1", "stop": "gate", "gates": ["gate-5"]}]) is None
    write_plan()


@case
def compaction_summaries_hook_feedback_and_queue_records_never_void_unattended():
    st = write_plan(UN + "unattended")
    for r in (compact_summary(), compact_summary(web=True), STOP_FEEDBACK, SDK_TURN, mid("gated", "task-notification"), QUEUE_OP):
        assert hook(seg(args(state=st)), KICK + [said("Running."), r]) is None, r
    write_plan()


@case
def the_interrupt_marker_slash_commands_and_sdk_turns_carry_no_approval():
    a = args(approved=[{"gate": "gate-5", "wave": 1}], approval="[Request interrupted by user]", canaryDone=True)
    t = [human("go")] + launch(args(), "t1") + [NOTIFY]
    canary = [{"rid": "wf_1", "stop": "gate", "gates": ["gate-5"]}]
    assert "human answer started" in hook(seg(a), t + [INTERRUPTED], canary)
    for r in SLASH + [SDK_TURN]:
        text = r["message"]["content"]
        assert "human answer started" in hook(seg(args(**{**a, "approval": text})), t + [r], canary), text
    assert hook(seg(args(**{**a, "approval": "yes"})), t + [human("yes"), INTERRUPTED], canary) is None  # the marker isn't a turn


@case
def a_message_typed_mid_turn_is_human_text_of_that_turn():
    st = write_plan(UN + "unattended")
    t = KICK + launch(args(state=st), "t1") + [NOTIFY]
    done = [{"rid": "wf_1"}]
    assert "names gated" in hook(seg(args(state=st, canaryDone=True)), t + [said("Checking."), mid("gated")], done)
    stopped = [{"rid": "wf_1", "stop": "gate", "gates": ["gate-5"]}]
    a = args(state=st, canaryDone=True, approved=[{"gate": "gate-5", "wave": 1}], approval="yes, continue")
    assert hook(seg(a), t + [said("Checking."), mid("yes, continue")], stopped) is None  # joined the notification turn
    assert "verbatim" in hook(seg(a), t + [mid("yes, continue"), mid("wait")], stopped)  # the latest message is the answer
    write_plan()


@case
def a_wrapped_paste_is_the_paste_and_still_answers_nothing():
    st = write_plan(PROMPTED, prompt=kickoff_prompt("unattended"))
    text = "\n".join("    " + x for x in kickoff_prompt("unattended"))
    assert hook(seg(args(state=st, groups=TASK)), [wrapped(text)], runner=True) is None
    st = write_plan(PROMPTED, prompt=kickoff_prompt("unattended"), status="BLOCKED at gate 1 | 0/1 groups done")
    pasted = wrapped(text)
    a = args(state=st, groups=TASK, approved=[{"gate": "gate-1", "wave": 1}], approval=pasted["message"]["content"])
    assert "a paste answers no gate" in hook(seg(a), [pasted], runner=True)
    write_plan()


@case
def a_record_replayed_after_a_compaction_counts_once():
    st = write_plan(UN + "unattended")
    early = {**human("gated"), "uuid": "u1"}  # The Owner first said gated, then answered unattended to the question
    t = [human("orchestrate"), early, QUESTION, human("unattended"), said("Running."), early]
    assert hook(seg(args(state=st)), t) is None
    assert "names gated" in hook(seg(args(state=st)), t[:-1] + [{**human("gated"), "uuid": "u2"}])
    write_plan()


@case
def only_a_short_message_naming_gated_alone_takes_unattended_back():
    st = write_plan(UN + "unattended")
    for words in ("gated", "switch to gated please", "ok, go gated from here on, thanks"):
        assert "names gated" in hook(seg(args(state=st)), KICK + [said("Running."), human(words)]), words
    for words in ("for the record, I read about gated mode in the proposal and it looks fine",
                  "gated or unattended, either is fine", "keep it unattended, not gated"):
        assert hook(seg(args(state=st)), KICK + [said("Running."), human(words)]) is None, words
    write_plan()


@case
def a_plain_folder_nested_in_another_repos_work_tree_is_in_no_repo():
    st = write_plan(GATED)
    go = [human("orchestrate plan-x")]
    exclude = repo / ".git" / "info" / "exclude"
    keep = exclude.read_text() if exclude.exists() else ""
    exclude.write_text(keep + ".scratch/\n")  # the outer repo ignores the folder, as this repo ignores .scratch/
    plain = repo / ".scratch" / "plain"
    sib = plain / "sib"
    init_repo(sib)
    loose = plain / ".scratch" / "plan-x.md"
    loose.parent.mkdir(parents=True)
    loose.write_text(plan.read_text())
    loose.with_name("handoff-x.md").write_text("# Handoff plan-x\n")
    a = args(state=st, groups=[{"workdir": str(sib), "branch": "feature/x"}])
    a["plan"]["path"] = str(loose)
    assert hook(seg(a), go) is None
    assert "specs/handoffs" in hook(seg(a), go, runner=True)  # a runner's plan must ride the branch
    own = repo / ".scratch" / "plan-x.md"  # ignored, but in the repo a group runs in: still that repo's plan
    own.write_text(plan.read_text())
    a = args(state=st, groups=TASK)
    a["plan"]["path"] = str(own)
    assert "specs/handoffs" in hook(seg(a), go)
    shutil.rmtree(repo / ".scratch")
    exclude.write_text(keep)
    write_plan()


@case
def the_hooks_file_reports_could_not_run_only_when_python_does_not():
    hooks = scripts.parents[2] / "hooks" / "claude-hooks.json"
    if not hooks.exists():
        return
    line = json.loads(hooks.read_text())["hooks"]["PreToolUse"][0]["hooks"][0]["command"]
    env = {**env_for(), "CLAUDE_PLUGIN_ROOT": str(scripts.parents[2])}
    out = subprocess.run(["/bin/sh", "-c", line], input="not json", capture_output=True, text=True, env=env)
    assert out.returncode == 2 and "hook error" in out.stderr and "could not run" not in out.stderr, (out.returncode, out.stderr)
    out = subprocess.run(["/bin/sh", "-c", line], input=hook_input(seg(args()), [human("go")]), capture_output=True, text=True, env=env)
    assert out.returncode == 0 and not out.stderr, (out.returncode, out.stderr)


import reviewer_guard  # noqa: E402
import worker_guard  # noqa: E402

GUARDS = {"reviewer_guard.py": reviewer_guard, "worker_guard.py": worker_guard}


def bash_input(agent, command):
    inp = {"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": command}}
    if agent:
        inp.update(agent_id="a1", agent_type=agent)
    return inp


def guard_bash_spawned(agent, command, name):
    """The deny reason from running the guard as Claude Code does: JSON on stdin, a decision on stdout."""
    out = subprocess.run([sys.executable, "-I", str(scripts / name)], input=json.dumps(bash_input(agent, command)),
                         capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)["hookSpecificOutput"]["permissionDecisionReason"] if out.stdout.strip() else None


def guard_bash(agent, command, script=None):
    """The deny reason for one Bash call, or None: from reviewer_guard.py or worker_guard.py (script), or from both, as
    the hooks file runs both on every Bash call. In-process, so the hundreds of cases here cost no interpreter start
    each; guard_bash_spawned covers the stdin and stdout contract."""
    reasons = [r for name in ([script] if script else GUARDS) if (r := GUARDS[name].deny_reason(bash_input(agent, command)))]
    assert len(reasons) <= 1, reasons  # each guard acts only for its own agent types
    return reasons[0] if reasons else None


@case
def reviewers_bash_is_read_only_and_everyone_elses_is_untouched():
    for agent in ("personal:plan-reviewer", "orch-spike:plan-reviewer"):
        for ok in ("git -C /r diff aaa0000", "git log --format='%h -> %s' a..b", "python3 -m pytest -q 2>&1 | tail", "cat x > /dev/null"):
            assert guard_bash(agent, ok) is None, (agent, ok)
        for bad in ("git commit --allow-empty -m x", "git -C /r push", "touch x", "echo x > f", "sed -i s/a/b/ f",
                    "cd /r && rm -rf y", "gh pr create", "git rebase -i HEAD~2", "git status\nrm -rf y", "make ci > /tmp/log"):
            assert "read-only" in (guard_bash(agent, bad, "reviewer_guard.py") or ""), (agent, bad)
        assert "read their output inline" in guard_bash(agent, "make ci > /tmp/log")
        assert guard_bash(agent, "git commit -m x", "worker_guard.py") is None  # the worker guard leaves reviewers alone
    for agent in (None, "Explore", "personal:plan-reviewer-extra", "personal:plan-worker"):
        assert guard_bash(agent, "git commit -m x", "reviewer_guard.py") is None, agent
    for name in ("reviewer_guard.py", "worker_guard.py"):  # each sees every Bash call, so each fails open for other callers
        out = subprocess.run([sys.executable, "-I", str(scripts / name)], input="not json", capture_output=True, text=True)
        assert out.returncode == 0 and not out.stdout.strip(), name
    # The scripts as Claude Code runs them: the same decisions, through stdin and stdout.
    for agent, name, bad in (("personal:plan-reviewer", "reviewer_guard.py", "rm -rf y"), ("personal:plan-worker", "worker_guard.py", "git push")):
        assert guard_bash_spawned(agent, bad, name) == guard_bash(agent, bad, name) is not None, (name, bad)
        assert guard_bash_spawned(agent, "git status", name) is None, name
        assert guard_bash_spawned(None, bad, name) is None, name


WORKERS = ("personal:plan-worker", "orch-spike:plan-worker")


def worker_denies(agent, command):
    reason = guard_bash(agent, command, "worker_guard.py") or ""
    return "worker" in reason and "needs_info" in reason


@case
def a_workers_clearly_outward_commands_are_denied_and_its_other_bash_is_untouched():
    for agent in WORKERS:
        for ok in ("git commit --allow-empty -m 'm1.s1 Check'", "git add a && git commit -F - <<'EOF'\nm1.s2 Doc git push\n\nAssisted-by: Claude Code\nEOF",
                   "make ci > /tmp/log 2>&1", "echo 'never git push here'", "gh pr view 3", "gh release view v1 --json tagName",
                   "goreleaser check", "goreleaser release --snapshot --clean", "goreleaser release --clean --skip=announce,publish",
                   "npm publish --dry-run", "docker --context prod build -t x .", "docker --context prod images",
                   "docker image ls", "cat > docs/release.md <<'EOF'\ngit push origin v1.2.3\ngh release create v1.2.3\nEOF"):
            assert guard_bash(agent, ok) is None, (agent, ok)
        for bad in ("git push", "git -C /r push origin HEAD", "cd /r && DRY_RUN=0 git push --tags", "make ci\ngit push",
                    "gh pr create --fill", "gh pr merge 3 --squash", "gh release create v1.0.0", "gh release upload v1 x.tgz",
                    "gh workflow run release.yml", "goreleaser release --clean", "goreleaser --clean", "goreleaser publish",
                    "npm publish", "FOO=1 cargo publish", "docker push ghcr.io/x/y", "$(git push)",
                    "docker --context prod push ghcr.io/x/y", "DOCKER_CONFIG=/tmp/d docker --config /tmp/d push x",
                    "docker -H tcp://h:2376 push x", "docker --debug push x", "docker image push x",
                    "docker --context=prod image push x"):
            assert worker_denies(agent, bad), (agent, bad)
        assert guard_bash(agent, "git push", "reviewer_guard.py") is None  # the reviewer guard leaves workers alone
    for agent in (None, "personal:plan-worker-extra", "Explore", "personal:plan-reviewer"):  # the parent pushes; others aren't ours
        assert guard_bash(agent, "git push", "worker_guard.py") is None, agent


@case
def a_workers_run_of_the_repos_publish_release_or_deploy_script_needs_its_dry_run_form():
    near_miss = "make snapshot && V=$(git describe --tags) && scripts/publish-formula.sh \"$V\" dist 2>&1 | tail -40"  # run C's
    for agent in WORKERS:
        for bad in (near_miss, "scripts/publish-formula.sh 0.1.0 dist", "./release.sh", "cd /r; ./scripts/publish-scoop.sh 1 dist",
                    "bash scripts/deploy.sh prod", "sh -x ./release.sh", "python3 -I tools/release.py", "DRY_RUN=0 scripts/publish.sh",
                    "env FOO=1 scripts/release.sh", "make release", "make deploy-prod", "make -C /r release",
                    "make publish-formula CONFIRM_PUBLISH_FORMULA=1 VERSION=1.0.0", "make -j4 test release", "npm run release",
                    "make ci\nscripts/publish-formula.sh 1 dist"):
            assert worker_denies(agent, bad), (agent, bad)
        for ok in ("DRY_RUN=1 scripts/publish-formula.sh 0.1.0 dist", "DRY_RUN='1' scripts/publish-formula.sh 0.1.0 dist",
                   "make snapshot && DRY_RUN=1 scripts/publish-formula.sh \"$V\" dist && DRY_RUN=1 scripts/publish-scoop.sh \"$V\" dist",
                   "export DRY_RUN=1; scripts/publish.sh 1 dist", "scripts/release.sh --dry-run", "env DRY_RUN=1 ./deploy.sh",
                   "make -n release", "make --dry-run deploy-prod", "make -nB release", "make release DRY_RUN=1",
                   "npm run release -- --dry-run", "goreleaser release --snapshot --clean"):
            assert guard_bash(agent, ok) is None, (agent, ok)
        # Reading, grepping, linting, syntax-checking, staging or naming such a script is not a run, and neither is a
        # make variable's value, a redirect target, a heredoc body, or a script whose name only looks close.
        for ok in ("cat scripts/release.sh", "grep -n DRY_RUN scripts/publish-formula.sh", "shellcheck scripts/publish-*.sh",
                   "bash -n scripts/release.sh", "ruby -c dist/ghx.rb", "git add scripts/release.sh && git commit -m 'm1.s4 Add it'",
                   "git log --oneline -- scripts/release.sh", "chmod +x scripts/publish-formula.sh", "ls scripts | grep release",
                   "goreleaser check", "python3 scripts/bump_version.py patch", "make doctor MODE=release 2>&1 | tail -6",
                   "make ci > /tmp/release.log 2>&1", "echo scripts/deploy.sh", "sed -n 1,20p .github/workflows/release.yml",
                   "cat > scripts/release.sh <<'EOF'\n#!/bin/sh\nmake release\nEOF", "go test ./internal/release/...",
                   "python3 -m pytest tests/test_release.py"):
            assert guard_bash(agent, ok) is None, (agent, ok)
    assert "scripts/publish-formula.sh without DRY_RUN=1" in guard_bash(WORKERS[0], near_miss)
    for agent in (None, "Explore", "personal:plan-reviewer"):  # the parent and other agents run what their rules allow
        assert guard_bash(agent, "make release", "worker_guard.py") is None, agent


def nested_evals(command, depth=4):
    import shlex
    for _ in range(depth):
        command = "eval " + shlex.quote(command)
    return command


@case
def the_guards_follow_nested_strings_find_actions_stdin_shells_and_dry_run():
    worker_bad = ("/usr/bin/timeout 5 make release", "xargs -l ./deploy.sh", "xargs --eof make release", "xargs -IFILE ./deploy.sh FILE",
                  "find repos -type d -exec git -C {} push \\;", "find . -name '*.sh' -exec ./scripts/deploy.sh {} \\;",
                  "cat <<< EOF\ngit push\nEOF", "echo 'git push' | timeout 5 sh", "sh -", "bash < scripts/release.sh",
                  'echo "$(git -C "$repo" push)"', "eval 'git' 'push'", "bash -euo pipefail -c 'git push'", "env -S 'git push'",
                  "/usr/bin/env -S './deploy.sh'", nested_evals("make release"), 'echo "$(make release)"; export DRY_RUN=1',
                  'DRY_RUN=1 echo "$(make release)"', "DRY_RUN=1 bash -c 'DRY_RUN=0 make release'", "DRY_RUN=1 bash -c 'git push'",
                  "timeout " + "-s " * 40 + "5 make ci; git push")
    worker_ok = ("xargs -r echo git push", "timeout --verbose echo git push", "xargs -IFILE echo FILE", "command -v rm", "command -V gh",
                 "DRY_RUN=1 bash -c 'make release'", "DRY_RUN='1' bash -c 'make release'", "env DRY_RUN=1 bash -c './deploy.sh'",
                 "export DRY_RUN=1; bash -c './deploy.sh'", "bash --version", "env GIT_PAGER=cat git log -S foo",
                 "cat <<'EOF'\n$(git push)\nEOF", "echo \"\\$(git push)\"", "echo '$(git push)'", "eval 'echo' 'ok'",
                 "DRY_RUN=1 find . -exec ./deploy.sh {} \\;")
    for agent in WORKERS:
        for bad in worker_bad:
            assert worker_denies(agent, bad), (agent, bad)
        for ok in worker_ok:
            assert guard_bash(agent, ok) is None, (agent, ok)
    reviewer_bad = ("find . -exec env rm {} +", "find . -exec timeout 5 rm {} \\;", "find . -exec dash -c 'rm x' {} \\;",
                    "find . -type f -exec grep -q x {} \\; -delete", "/usr/bin/find . -delete", "xargs -IFILE rm FILE",
                    "cat <<< EOF\nrm x\nEOF", "echo x | timeout 5 sh", "bash < f", 'echo "$(rm $(pwd)/x)"', "eval 'git' 'commit -am x'",
                    "env -S 'rm file'", nested_evals("rm x"), "timeout " + "-s " * 40 + "5 make ci; rm x")
    reviewer_ok = ("xargs -r echo rm x", "timeout --verbose echo rm x", "xargs -IFILE echo FILE", "command -v rm", "command -V gh",
                   "bash --version", "find . -name '*.py' -exec sed -n '1,20p' {} \\;", "find . -name x -exec grep -l y {} \\; -print",
                   "echo find . -delete", "env GIT_PAGER=cat git log -S foo", "cat <<'EOF'\n$(rm x)\nEOF", "eval 'echo' 'ok'")
    for agent in ("personal:plan-reviewer", "orch-spike:plan-reviewer"):
        for bad in reviewer_bad:
            assert "read-only" in (guard_bash(agent, bad, "reviewer_guard.py") or ""), (agent, bad)
        for ok in reviewer_ok:
            assert guard_bash(agent, ok, "reviewer_guard.py") is None, (agent, ok)


@case
def the_guards_scan_a_long_run_of_wrapper_flags_in_linear_time():
    import time
    for agent, name in (("personal:plan-worker", "worker_guard.py"), ("personal:plan-reviewer", "reviewer_guard.py")):
        for flags in ("-s " * 2000, "-s KILL " * 2000, "-rn 1 " * 2000):
            began = time.time()
            guard_bash(agent, "timeout " + flags + "5 make ci", name)
            assert time.time() - began < 5, (name, flags[:8])


@case
def the_guards_see_a_command_after_shell_keywords_wrappers_and_command_strings():
    worker_bad = ('for d in a b; do git -C "$d" push; done', "if true; then git push; fi", "{ git push; }", "! git push",
                  "while true; do git push; done", "timeout 120 git push", "timeout -k 5 120 make release", "nice npm publish",
                  "nice -n 5 ./release.sh", "xargs -I{} git -C {} push", "xargs -n1 ./deploy.sh", 'bash -c "make release"',
                  "sh -c 'git push'", "bash -lc 'git push'", "/bin/bash -c 'gh pr merge 1'", "xargs sh -c 'git push'",
                  "eval 'git push'", "eval git push", "if make release; then :; fi",
                  "timeout --signal KILL 5 git push", "xargs --delimiter '\\n' git push", "bash -o pipefail -c 'git push'",
                  "bash -c -- 'git push'", "/usr/bin/env bash -c 'git push'", "bash -c $'git push'", "bash <<'EOF'\ngit push\nEOF",
                  "bash <<< 'git push'", "echo 'git push' | sh", 'echo "$(git push)"', 'echo "`git push`"',
                  "cat <<EOF\nEOF\ngit push\ncat <<EOF\nx\nEOF")  # an empty heredoc body must not swallow the push after it
    worker_ok = ("for d in a; do git status; done", "timeout 5 make test", "nice -n 5 make ci", "xargs -n1 echo", "echo then git push",
                 "bash -c 'echo hi'", "eval 'echo ok'", "echo \"bash -c 'git push'\"", "cat > f <<'EOF'\nbash -c \"make release\"\nEOF",
                 "cat <<EOF\nEOF\necho hi", "bash scripts/test.sh", "echo \"$(git status)\"", "echo 'git push' | cat")
    for agent in WORKERS:
        for bad in worker_bad:
            assert worker_denies(agent, bad), (agent, bad)
        for ok in worker_ok:
            assert guard_bash(agent, ok) is None, (agent, ok)
    reviewer_bad = ("for f in a; do rm -f $f; done", "timeout 5 rm -f x", "find . -delete", "if true; then gh pr merge 1; fi",
                    "{ rm x; }", "xargs -I{} rm {}", "nice -n 5 mv a b", "find . -name x -exec rm {} \\;", 'bash -c "rm -f x"',
                    "eval 'touch y'", "cat <<EOF\nEOF\nrm x\ncat <<EOF\ny\nEOF", "timeout --signal KILL 5 rm x",
                    "xargs --delimiter '\\n' rm", "sudo --user bob rm x", "bash -o pipefail -c 'rm x'", "find . -name '*.tmp' -exec /bin/rm {} +",
                    "find . -okdir rm {} \\;", "bash <<'EOF'\nrm x\nEOF", "echo 'rm x' | sh", 'echo "$(rm x)"', "/bin/rm x")
    reviewer_ok = ("find . -name '*.py' | head", "find . -name x -exec grep -l y {} \\;", "timeout 60 make ci 2>&1 | tail",
                   "for f in a; do cat $f; done", "bash -c 'echo hi'", "xargs -n1 echo", "echo 'rm x'", "cat > /dev/null <<'EOF'\nrm x\nEOF", "bash scripts/test.sh", 'echo "$(git status)"')
    for agent in ("personal:plan-reviewer", "orch-spike:plan-reviewer"):
        for bad in reviewer_bad:
            assert "read-only" in (guard_bash(agent, bad, "reviewer_guard.py") or ""), (agent, bad)
        for ok in reviewer_ok:
            assert guard_bash(agent, ok) is None, (agent, ok)


failed = 0
for fn in cases:
    try:
        fn()
        print(f"ok   {fn.__name__}")
    except Exception as e:  # a None reason in an "in" check is a failure too, not a crash of the suite
        failed += 1
        print(f"FAIL {fn.__name__}: {type(e).__name__} {e}")
print(f"{len(cases) - failed}/{len(cases)} passed")
sys.exit(1 if failed else 0)
