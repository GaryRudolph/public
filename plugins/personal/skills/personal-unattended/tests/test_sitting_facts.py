#!/usr/bin/env python3
"""Tests for sitting_facts.py against fixtures, never GitHub. Usage: test_sitting_facts.py [<scripts-dir>]
(the scripts directory defaults to ../scripts next to this file)."""

import contextlib
import copy
import io
import json
import subprocess
import sys
import tempfile
from pathlib import Path

here = Path(__file__).resolve().parent
scripts = Path(sys.argv[1] if len(sys.argv) > 1 else here.parent / "scripts").resolve()
sys.path.insert(0, str(scripts))
import sitting_facts as sf

FIXTURE = here / "fixtures" / "two_stacked.json"
ROUTES = json.loads(FIXTURE.read_text())
REPO = "o/r"
STACKS = "repos/o/r/stacks?pull_request={}"

tests = []


def test(fn):
    tests.append(fn)
    return fn


def routes(**drop):
    """A copy of the two-stacked-PRs fixture."""
    return copy.deepcopy(ROUTES)


class Calls:
    """The fixture api, recording every call."""

    def __init__(self, table):
        self.api = sf.fixture_api(table)
        self.calls = []

    def __call__(self, path, method="GET", fields=None):
        self.calls.append((method, path))
        return self.api(path, method, fields)


def cli(*argv, table=None):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        rc = sf.main([*argv], api=sf.fixture_api(table) if table is not None else None)
    return rc, json.loads(out.getvalue())


def pr_by_number(out, n):
    return next(p for p in out["prs"] if p["number"] == n)


# --- the acceptance: two stacked PRs print one chain ----------------------------------------------------

@test
def two_stacked_prs_print_one_chain():
    r = subprocess.run([sys.executable, "-I", str(scripts / "sitting_facts.py"), "--repo", REPO, "--pr", "12", "--pr", "11",
                        "--fixture", str(FIXTURE)], capture_output=True, text=True)
    assert r.returncode == 0, (r.returncode, r.stderr, r.stdout)
    out = json.loads(r.stdout)
    assert out["repo"] == REPO and out["default_branch"] == "main", out
    assert [p["number"] for p in out["prs"]] == [12, 11], out["prs"]  # the order given
    assert out["chains"] == [{"prs": [11, 12], "edges": [{"pr": 12, "on": 11, "kind": "native"}], "linear": True,
                              "bottom_base": "main", "kind": "native"}], out["chains"]  # bottom first, however they were listed


@test
def a_pr_carries_the_facts_and_no_verdicts():
    out = cli("--repo", REPO, "--pr", "11", "--pr", "12", table=routes())[1]
    a, b = pr_by_number(out, 11), pr_by_number(out, 12)
    assert (a["title"], a["state"], a["draft"], a["author"]) == ("Add the facts script", "open", False, "heron-bot"), a
    assert (a["base"], a["head_ref"], a["head_sha"]) == ("main", "feature/a", "1" * 40), a
    assert a["files"] == ["scripts/sitting_facts.py", "tests/test_sitting_facts.py"] and a["renames"] == [], a
    assert (a["mergeable"], a["mergeable_state"]) == (True, "clean"), a
    assert (b["mergeable"], b["mergeable_state"], b["draft"]) == (None, "unknown", True), b  # null while GitHub computes it
    assert b["files"] == ["docs/new-name.md"] and b["renames"] == [{"path": "docs/new-name.md", "renamed_from": "docs/old-name.md"}], b
    assert (b["base"], b["head_ref"]) == ("feature/a", "feature/b"), b
    # nothing in it judges: no clears, ready, order or recommendation keys
    banned = {"clears", "ready", "verdict", "recommend", "recommendation", "merge_order", "owner", "root"}
    assert not banned & set(a) and not banned & set(out), (set(a), set(out))


@test
def the_review_guide_is_read_from_the_body_outside_code_fences():
    a, b = (pr_by_number(cli("--repo", REPO, "--pr", "11", "--pr", "12", table=routes())[1], n) for n in (11, 12))
    assert a["review_tier"] == "[check]" and a["risk_tags"] == ["[security]"], a  # the fenced `[skip]` line is not the guide
    assert a["tier_line"] == "Review tier: [check] [security], because a script reads GitHub.", a["tier_line"]
    assert a["risk_line"] == "Blast radius: the Owner's sittings only; revert is safe.", a["risk_line"]
    assert (b["review_tier"], b["risk_tags"], b["risk_line"]) == ("[skim]", [], "Blast radius: none."), b
    g = sf.review_guide("no guide here")
    assert g == {"review_tier": None, "risk_tags": [], "tier_line": None, "risk_line": None}, g
    g = sf.review_guide("review TIER: [study] [Hotspot], and [security] too")  # case is not significant; a risk tag anywhere counts
    assert g["review_tier"] == "[study]" and g["risk_tags"] == ["[hotspot]", "[security]"], g
    g = sf.review_guide("Review tier: [skim] [docs], because prose\n")  # a leading tag that is no tier and no risk tag is neither
    assert g["review_tier"] == "[skim]" and g["risk_tags"] == [], g
    g = sf.review_guide("Review tier: because [check] later\n")  # a tier word that isn't in the leading tags is no tier
    assert g["review_tier"] is None, g


@test
def stacked_on_lines_are_listed():
    b = pr_by_number(cli("--repo", REPO, "--pr", "12", table=routes())[1], 12)
    assert b["stacked_on"] == [{"repo": "o/r", "number": 11, "line": "Stacked on o/r#11; merge after it."}], b["stacked_on"]
    assert pr_by_number(cli("--repo", REPO, "--pr", "11", table=routes())[1], 11)["stacked_on"] == []
    body = "Stacked on #4\n```\nStacked on o/r#9\n```\n  stacked on x/y#5; merge after it.\n"
    assert [(s["repo"], s["number"]) for s in sf.stacked_on(body)] == [(None, 4), ("x/y", 5)], sf.stacked_on(body)


@test
def ci_rolls_check_runs_and_statuses_up():
    a, b = (pr_by_number(cli("--repo", REPO, "--pr", "11", "--pr", "12", table=routes())[1], n) for n in (11, 12))
    assert a["ci"]["state"] == "success" and (a["ci"]["check_runs"], a["ci"]["statuses"], a["ci"]["passed"]) == (2, 1, 3), a["ci"]
    assert b["ci"]["state"] == "pending" and b["ci"]["pending_names"] == ["test"] and b["ci"]["failed"] == 0, b["ci"]

    def roll(runs, statuses):
        t = routes()
        t["repos/o/r/commits/" + "1" * 40 + "/check-runs"] = {"check_runs": runs}
        t["repos/o/r/commits/" + "1" * 40 + "/status"] = {"statuses": statuses}
        return sf.ci_state(REPO, "1" * 40, sf.fixture_api(t))
    done = {"status": "completed", "conclusion": "success"}
    assert roll([], [])["state"] == "none"
    assert roll([{"name": "a", **done}, {"name": "b", "status": "completed", "conclusion": "cancelled"}], [])["state"] == "failure"
    assert roll([{"name": "a", **done}], [{"context": "legacy", "state": "error"}])["failed_names"] == ["legacy"]
    assert roll([{"name": "a", "status": "queued"}], [{"context": "x", "state": "failure"}])["state"] == "failure"  # failure outranks pending
    assert roll([], [{"context": "x", "state": "pending"}])["state"] == "pending"
    assert roll([{"name": "n", "status": "completed", "conclusion": "neutral"}], [])["state"] == "success"


# --- chains -----------------------------------------------------------------------------------------------

def mini(number, base, head, stack_no=None, stack_status=None):
    status = stack_status or ("in_stack" if stack_no is not None else "none")
    return {"number": number, "base": base, "head_ref": head, "native_stack": {"status": status, "number": stack_no}}


@test
def chains_order_bottom_first_and_mark_native_or_plain():
    native = sf.chains_of([mini(3, "b", "c", 7), mini(1, "main", "a", 7), mini(2, "a", "b", 7)])
    assert native == [{"prs": [1, 2, 3], "edges": [{"pr": 2, "on": 1, "kind": "native"}, {"pr": 3, "on": 2, "kind": "native"}],
                       "linear": True, "bottom_base": "main", "kind": "native"}], native
    plain = sf.chains_of([mini(2, "a", "b"), mini(1, "main", "a")])
    assert [c["kind"] for c in plain] == ["plain"] and plain[0]["prs"] == [1, 2], plain
    # two different stacks, or one in a stack and one not, is a plain link
    assert sf.chains_of([mini(1, "main", "a", 7), mini(2, "a", "b", 8)])[0]["kind"] == "plain"
    assert sf.chains_of([mini(1, "main", "a", 7), mini(2, "a", "b")])[0]["kind"] == "plain"
    # an unknown stack status is never read as plain
    assert sf.chains_of([mini(1, "main", "a", 7), mini(2, "a", "b", stack_status="unknown")])[0]["kind"] == "unknown"


@test
def a_stack_that_names_no_number_is_unknown_and_a_base_cycle_is_cut_not_crashed():
    nameless = sf.chains_of([mini(1, "main", "a", stack_status="in_stack"), mini(2, "a", "b", stack_status="in_stack")])
    assert nameless[0]["kind"] == "unknown", nameless  # in a stack, which one unsaid: never plain
    loop = sf.chains_of([mini(1, "y", "x"), mini(2, "x", "y")])  # each names the other's branch as its base
    assert isinstance(loop, list), loop


@test
def lone_prs_and_prs_on_the_default_branch_are_no_chain():
    assert sf.chains_of([mini(1, "main", "a"), mini(2, "main", "b")]) == []
    assert sf.chains_of([mini(1, "main", "a")]) == []
    assert sf.chains_of([]) == []
    assert sf.chains_of([mini(2, "a", "b")]) == []  # stacked on a PR that isn't listed: nothing to chain


@test
def a_tree_is_one_chain_marked_not_linear_with_each_edges_kind():
    # PR 1 on main; PRs 2 and 3 stacked on it, 4 natively; 5 on 4; 6 unrelated
    got = sf.chains_of([mini(1, "main", "p1", 9), mini(2, "p1", "p2"), mini(3, "p1", "p3", 9), mini(4, "p3", "p4", 9),
                        mini(5, "main", "p5"), mini(6, "p5", "p6")])
    assert [c["prs"] for c in got] == [[1, 2, 3, 4], [5, 6]], got
    tree = got[0]
    assert tree["linear"] is False and tree["kind"] == "mixed" and tree["bottom_base"] == "main", tree
    assert {(e["pr"], e["on"]): e["kind"] for e in tree["edges"]} == {(2, 1): "plain", (3, 1): "native", (4, 3): "native"}, tree["edges"]
    assert got[1]["linear"] is True and got[1]["kind"] == "plain"


# --- native stacks ----------------------------------------------------------------------------------------

@test
def native_stack_membership_comes_from_the_stacks_endpoint():
    out = cli("--repo", REPO, "--pr", "11", "--pr", "12", table=routes())[1]
    assert pr_by_number(out, 11)["native_stack"] == {"status": "in_stack", "number": 7, "size": 2, "position": 1,
                                                     "pull_requests": [11, 12], "source": "stacks"}, out["prs"][0]
    assert pr_by_number(out, 12)["native_stack"]["position"] == 2
    fake = Calls(routes())
    sf.facts(REPO, [11], fake)
    assert (("GET", STACKS.format(11))) in fake.calls and all(m == "GET" for m, _ in fake.calls), fake.calls  # reads only
    assert sf.STACKS_PATH == "repos/{repo}/stacks?pull_request={number}"


@test
def a_pr_in_no_stack_is_none_and_an_unreadable_endpoint_is_unknown_never_none():
    t = routes()
    t[STACKS.format(11)] = []
    t[STACKS.format(12)] = [{"number": 8, "open": False, "pull_requests": [{"number": 12}]}]  # a closed stack isn't membership
    out = cli("--repo", REPO, "--pr", "11", "--pr", "12", table=t)[1]
    assert pr_by_number(out, 11)["native_stack"] == {"status": "none"} and pr_by_number(out, 12)["native_stack"] == {"status": "none"}
    assert out["chains"][0]["kind"] == "plain"
    for status in (404, 422, 500):
        t = routes()
        t[STACKS.format(11)] = {"_status": status}
        t[STACKS.format(12)] = {"_status": status}
        rc, out = cli("--repo", REPO, "--pr", "11", "--pr", "12", table=t)
        ns = pr_by_number(out, 11)["native_stack"]
        assert rc == 0 and ns["status"] == "unknown" and str(status) in ns["reason"], (rc, ns)
        assert out["chains"][0]["kind"] == "unknown", out["chains"]
    t = routes()
    del t[STACKS.format(11)]  # a route the fixture lacks is a 404 too
    assert pr_by_number(cli("--repo", REPO, "--pr", "11", table=t)[1], 11)["native_stack"]["status"] == "unknown"


@test
def the_prs_own_stack_object_stands_in_when_the_lookup_fails():
    t = routes()
    t[STACKS.format(11)] = {"_status": 404}
    t["repos/o/r/pulls/11"]["stack"] = {"base": {"ref": "main", "sha": "c" * 40}, "size": 2, "position": 1, "number": 7}
    ns = pr_by_number(cli("--repo", REPO, "--pr", "11", table=t)[1], 11)["native_stack"]
    assert ns == {"status": "in_stack", "number": 7, "size": 2, "position": 1, "pull_requests": None, "source": "pull_request.stack"}, ns


# --- the other inputs ---------------------------------------------------------------------------------------

@test
def author_mode_lists_that_authors_open_prs_case_insensitively():
    rc, out = cli("--repo", REPO, "--author", "HERON-bot", table=routes())
    assert rc == 0 and [p["number"] for p in out["prs"]] == [11, 12] and out["author"] == "HERON-bot", out["prs"]
    assert len(out["chains"]) == 1
    rc, out = cli("--repo", REPO, "--author", "nobody", table=routes())
    assert rc == 0 and out["prs"] == [] and out["chains"] == [], out


@test
def a_pr_that_cannot_be_read_is_listed_with_an_error_and_the_exit_is_2():
    t = routes()
    t["repos/o/r/pulls/12/files"] = {"_status": 500}
    rc, out = cli("--repo", REPO, "--pr", "11", "--pr", "12", "--pr", "99", table=t)
    assert rc == 2 and [p["number"] for p in out["prs"]] == [11, 12, 99], (rc, out)
    assert "error" not in pr_by_number(out, 11) and "500" in pr_by_number(out, 12)["error"] and "404" in pr_by_number(out, 99)["error"], out
    assert out["chains"] == [], out["chains"]  # a PR that didn't read can't be placed in one
    rc, out = cli("--repo", REPO, "--pr", "11", table={})  # the repo itself unreadable
    assert rc == 2 and "error" in out and "prs" not in out, (rc, out)


@test
def paging_reads_every_page_of_files_and_checks():
    t = routes()
    t["repos/o/r/pulls/11/files"] = [{"filename": f"f{i}"} for i in range(250)]
    t["repos/o/r/commits/" + "1" * 40 + "/check-runs"] = {"check_runs": [{"name": f"c{i}", "status": "completed", "conclusion": "success"} for i in range(130)]}
    fake = Calls(t)
    a = pr_by_number(sf.facts(REPO, [11], fake), 11)
    assert len(a["files"]) == 250 and a["ci"]["check_runs"] == 130, (len(a["files"]), a["ci"])
    assert sum("/pulls/11/files?" in p for _, p in fake.calls) == 3, fake.calls  # 100 + 100 + 50


@test
def bad_arguments_exit_2_and_nothing_calls_github():
    for argv in (["--repo", REPO], ["--repo", REPO, "--pr", "1", "--author", "x"], ["--repo", "nope", "--pr", "1"],
                 ["--repo", REPO, "--pr", "0"], ["--repo", REPO, "--author", "a b"], ["--pr", "1"]):
        r = subprocess.run([sys.executable, "-I", str(scripts / "sitting_facts.py"), *argv, "--fixture", str(FIXTURE)],
                           capture_output=True, text=True)
        assert r.returncode == 2 and r.stdout == "", (argv, r.returncode, r.stdout)  # argparse's usage exit
    with tempfile.TemporaryDirectory() as d:
        bad = Path(d) / "bad.json"
        bad.write_text("{not json")
        r = subprocess.run([sys.executable, "-I", str(scripts / "sitting_facts.py"), "--repo", REPO, "--pr", "1", "--fixture", str(bad)],
                           capture_output=True, text=True)
        assert r.returncode == 2 and "fixture" in json.loads(r.stdout)["error"], (r.returncode, r.stdout)


@test
def the_script_has_no_write_calls_graphql_or_gh_pr():
    src = (scripts / "sitting_facts.py").read_text()
    assert 'argv = ["gh", "api", "-X", method, path]' in src and src.count('"gh"') == 1, "gh is called one way only"
    assert 'api("graphql' not in src and "/graphql" not in src, "a GraphQL call"
    assert '"POST"' not in src and '"PUT"' not in src and '"PATCH"' not in src and '"DELETE"' not in src, "a write call"
    assert 'method="GET"' in src and "gh_api(" not in src.replace("def gh_api(", "").replace("or gh_api", ""), "only the seam calls gh_api"


failed = 0
for fn in tests:
    try:
        fn()
        print(f"ok   {fn.__name__}")
    except AssertionError as e:
        failed += 1
        print(f"FAIL {fn.__name__}: {e}")
    except Exception as e:  # noqa: BLE001 - a crash in a test is a failure of that test
        failed += 1
        print(f"FAIL {fn.__name__}: {type(e).__name__}: {e}")
print(f"{len(tests) - failed}/{len(tests)} passed")
sys.exit(1 if failed else 0)
