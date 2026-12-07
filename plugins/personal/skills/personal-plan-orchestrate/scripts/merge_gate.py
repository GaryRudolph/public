#!/usr/bin/env python3
"""The merge gate: whether the root may merge one PR. It can only decline.

    merge_gate.py --repo OWNER/REPO --pr N            check
    merge_gate.py --repo OWNER/REPO --pr N --merge    check again, then squash-merge that head if it clears
    merge_gate.py --floor                             print the risk-floor path table

Prints one JSON object (scripts.md "The merge gate"): `clears`, the PR's
`head_sha`, `base`, the run's `identity`, the PR body's `tier` and `risk_tags`,
the `merge_deploys` value, and `refusals`: one entry per reason, each with
a `class` that says what the root does (`not-ready`, `owner`, `one-way`).
Exit 0 clears, 1 refuses, 2 means a read or the merge call failed (`refusals`
then holds one `error` entry). With --merge and a refusal nothing is merged.

Every fact comes from GitHub's REST API through `gh api` (a cloud proxy
refuses GraphQL): the PR, every page of its files, check runs and statuses on
the head, reviews, review comments, the timeline's review requests, the login
`gh api user` returns, the repo's default branch and `AGENTS.md` at that
branch's head (never the PR's own copy). The one text it reads from the PR is
the leading tier and risk tags of its `Review tier:` line, and those can only
refuse. The risk floor is computed from paths alone; a repo can't lower it.

The command line is the only input. The API callable is an argument of
gate() and main() so tests can pass a fake; the CLI entry never does, and
no variable or PR text switches it.

Standard library only; runs on Python 3.9.
"""

import argparse
import base64
import json
import re
import subprocess
import sys

PER_PAGE = 100
MAX_PAGES = 100
FILE_PAGES = 30  # GitHub lists at most 3,000 files of a PR
DETAIL_MAX = 300

TIERS = ("study", "check", "skim", "skip")
PASSED = {"success", "neutral", "skipped"}  # any other conclusion (failure, cancelled, timed_out, ...) fails

# reason -> class, in the order the refusals are listed (scripts.md "Refusals").
REASONS = {
    "not_open": "not-ready", "draft": "not-ready", "base": "not-ready", "conflict": "not-ready",
    "ci": "not-ready", "threads": "not-ready", "review_pending": "not-ready",
    "changes_requested": "owner", "author": "owner", "tier": "owner", "risk_tag": "owner",
    "risk_floor": "owner", "deploys_undeclared": "owner", "deploys": "one-way",
    "files_incomplete": "owner", "error": "owner",
}

# The risk floor. Patterns are globs matched case-insensitively against the whole path and
# anchored at a directory boundary on the left, so `package.json` matches `web/package.json`
# and `infra/**` matches `services/api/infra/x.tf` (over-matching only sends a PR to the Owner).
# `*` stays inside one path segment, `**` crosses them.
FLOOR = [
    ("dependencies", "owner", [
        "package.json", "*.lock", "*-lock.*", "bun.lock*", "pyproject.toml", "requirements*.txt", "go.mod",
        "go.sum", "Cargo.toml", "Gemfile*", "Package.swift", "Package.resolved", "*.gradle*", "gradle/**",
        "pom.xml", ".tool-versions", ".python-version", ".nvmrc", ".terraform-version", "vendor/**",
        ".gitmodules", "setup.py", "setup.cfg", "Pipfile*", "constraints*.txt", "requirements/**", "go.work*",
        "Podfile*", "Cartfile*", "*.gemspec", ".yarnrc*", "pip.conf", "uv.toml"]),
    ("ci", "owner", [".github/**", ".gitlab-ci.yml", ".circleci/**", "CODEOWNERS", ".pre-commit-config.yaml"]),
    ("migrations", "one-way", [
        "**/migrations/**", "**/migrate/**", "**/alembic/**", "prisma/**", "*.sql", "**/schema.*", "*.proto",
        "openapi*", "*.graphql*", "firestore.rules", "firestore.indexes.json", "storage.rules",
        "database.rules.json"]),
    ("auth", "owner", []),  # by word, see AUTH_WORDS
    ("secrets", "owner", [
        "secrets/**", ".sops.yaml", "*.sops.*", "access.map", ".env", ".env.*", "*.age", "*.pem", "*.key",
        "*.p12", "*.keystore", "*secret*", "*.tfstate*", ".npmrc", ".netrc", ".pypirc", "id_rsa*", "id_ed25519*"]),
    ("release", "owner", ["version.txt", "VERSION", "CHANGELOG.md", ".goreleaser.*", "*release-please*"]),
    ("infrastructure", "owner", [
        "*.tf", "*.tfvars", "*.hcl", "terraform/**", "infra/**", "infrastructure/**", "k8s/**", "kubernetes/**",
        "helm/**", "charts/**", "Pulumi.*", "*.bicep"]),
    ("deploy", "owner", [
        "Dockerfile*", "*compose*.y*ml", "deploy/**", "deployment/**", "cloudbuild*", "app.yaml", "firebase.json",
        ".firebaserc", "fly.toml", "vercel.json", "netlify.toml", "wrangler.toml", "Procfile", "skaffold.yaml",
        "fastlane/**"]),
    ("agent-rules", "owner", [
        "AGENTS.md", "CLAUDE.md", "GEMINI.md", "REVIEW.md", ".claude/**", ".cursor/**", ".codex/**", ".agents/**",
        ".grok/**", ".gemini/**", "*-plugin/**", "**/skills/**", "**/rules/*.mdc", "plugins/**", "standards/**",
        ".githooks/**", ".husky/**"]),
]
AUTH_WORDS = ("auth", "authn", "authz", "authentication", "authorization", "authorize", "oauth", "oidc", "saml", "sso", "login", "iam", "rbac", "acl",
              "permission", "permissions", "crypto", "jwt", "password", "credential", "credentials")


class ApiError(Exception):
    """A `gh api` call failed. `status` is the HTTP status when gh printed one."""

    def __init__(self, message, status=None):
        super().__init__(message)
        self.status = status


class ReadError(Exception):
    """GitHub answered with something the gate can't read."""


def gh_api(path, method="GET", fields=None):
    """One `gh api` call, parsed. The only code that talks to GitHub."""
    argv = ["gh", "api", "-X", method, path]
    for key, value in (fields or {}).items():
        argv += ["-f", f"{key}={value}"]
    try:
        r = subprocess.run(argv, capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise ApiError(f"gh: {e}")
    if r.returncode != 0:
        text = (r.stderr or r.stdout).strip()
        m = re.search(r"HTTP (\d{3})", text)
        raise ApiError(f"gh api {method} {path.split('?')[0]}: {text[:200]}", int(m.group(1)) if m else None)
    try:
        return json.loads(r.stdout) if r.stdout.strip() else None
    except ValueError as e:
        raise ApiError(f"gh api {method} {path.split('?')[0]}: not JSON ({e})")


def short(text, limit=DETAIL_MAX):
    """Text from outside (names, paths, logins) made safe to print: no control characters, bounded."""
    text = re.sub(r"[\x00-\x1f\x7f]", " ", str(text))
    return text if len(text) <= limit else text[: limit - 3] + "..."


def pages(api, path, key=None, limit=MAX_PAGES):
    """Every item of a list endpoint, page by page (`key` names the list in an object response).
    A full last page at `limit` is an error unless the caller passed FILE_PAGES, whose cap is GitHub's."""
    sep = "&" if "?" in path else "?"
    out = []
    for n in range(1, limit + 1):
        data = api(f"{path}{sep}per_page={PER_PAGE}&page={n}")
        items = data if key is None else (data.get(key) if isinstance(data, dict) else None)
        if not isinstance(items, list):
            raise ReadError(f"{path.split('?')[0]}: expected a list")
        out.extend(items)
        if len(items) < PER_PAGE:
            return out
    if limit != FILE_PAGES:
        raise ReadError(f"{path.split('?')[0]}: more than {limit} pages")
    return out


# --- the risk floor ----------------------------------------------------------------------------

def glob_regex(pattern):
    pattern = pattern.removeprefix("**/")
    body, i = "", 0
    while i < len(pattern):
        if pattern.startswith("**", i):
            body, i = body + ".*", i + 2
        elif pattern[i] == "*":
            body, i = body + "[^/]*", i + 1
        elif pattern[i] == "?":
            body, i = body + "[^/]", i + 1
        else:
            body, i = body + re.escape(pattern[i]), i + 1
    return re.compile(r"(?:^|/)" + body + r"$", re.IGNORECASE)


FLOOR_RES = [(name, action, [glob_regex(p) for p in patterns]) for name, action, patterns in FLOOR]


def words(path):
    """Lowercase words of a path, split on punctuation, camelCase and letter/digit edges."""
    path = re.sub(r"([a-z])([A-Z])", r"\1 \2", path)
    path = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1 \2", path)
    path = re.sub(r"([A-Za-z])([0-9])|([0-9])([A-Za-z])", lambda m: " ".join(g for g in m.groups() if g), path)
    return [w.lower() for w in re.split(r"[^A-Za-z0-9]+", path) if w]


def floor_classes(path):
    """The floor classes one path falls in, in table order."""
    hits = []
    for name, _, regexes in FLOOR_RES:
        if name == "auth":
            if any(w in AUTH_WORDS for w in words(path)):
                hits.append(name)
        elif any(r.search(path) for r in regexes):
            hits.append(name)
    return hits


def floor_table():
    rows = []
    for name, action, patterns in FLOOR:
        row = {"floor": name, "class": action, "patterns": patterns}
        if name == "auth":
            row["words"] = list(AUTH_WORDS)
        rows.append(row)
    return {"floor": rows}


def floor_refusals(files):
    """One risk_floor entry per class hit, with the paths (a rename's source counts, case-insensitively)."""
    hit = {}
    for f in files:
        for path in (f.get("filename"), f.get("previous_filename")):
            if not path:
                continue
            for name in floor_classes(path):
                hit.setdefault(name, set()).add(path)
    return [{"reason": "risk_floor", "class": action, "floor": name, "paths": sorted(hit[name])[:50]}
            for name, action, _ in FLOOR if name in hit]


# --- text the gate reads ---------------------------------------------------------------------------

def parse_tier(body):
    """(tier, risk_tags, problem) from the `Review tier:` lines of a PR body: the leading run of
    bracketed tags after the colon, nothing else. Several lines are merged: tags unite, and
    two different tiers are a problem."""
    tiers, tags, seen = [], [], 0
    for line in (body or "").splitlines():
        m = re.match(r"\s*Review tier:\s*((?:\[[A-Za-z-]+\][ \t]*)*)", line)
        if not m:
            continue
        seen += 1
        for tag in re.findall(r"\[([A-Za-z-]+)\]", m.group(1)):
            tag = tag.lower()
            if tag in TIERS:
                tiers.append(tag)
            else:
                tags.append(tag)
    tags = list(dict.fromkeys(tags))
    if not seen:
        return None, tags, "the body has no Review tier line"
    if not tiers:
        return None, tags, "the Review tier line names no tier"
    if len(set(tiers)) > 1:
        return None, tags, "the Review tier line names more than one tier"
    return tiers[0], tags, None


def parse_deploys(text):
    """The `Merge deploys:` values in AGENTS.md, ignoring fenced and indented code. Returns
    (values, malformed): the recognized values, and whether a line began that way and said something else."""
    values, malformed, fenced = [], False, False
    for line in text.splitlines():
        if re.match(r"\s{0,3}(```|~~~)", line):
            fenced = not fenced
            continue
        if fenced or re.match(r"\s{4,}|\t", line):
            continue
        m = re.match(r" {0,3}Merge deploys:[ \t]*(\S.*?)?[ \t]*$", line)
        if not m:
            continue
        value = (m.group(1) or "").lower()
        if value in ("nothing", "dev", "prod"):
            values.append(value)
        else:
            malformed = True
    return values, malformed


# --- the checks ----------------------------------------------------------------------------------------

def check_state(repo, head, api):
    """(pending, failed, total): names of checks and statuses on the head, by state."""
    runs = pages(api, f"repos/{repo}/commits/{head}/check-runs", "check_runs")
    statuses = pages(api, f"repos/{repo}/commits/{head}/status", "statuses")
    pending, failed = [], []
    for c in runs:
        if c.get("status") != "completed":
            pending.append(c["name"])
        elif c.get("conclusion") not in PASSED:
            failed.append(c["name"])
    for s in statuses:
        if s["state"] == "pending":
            pending.append(s["context"])
        elif s["state"] != "success":
            failed.append(s["context"])
    return pending, failed, len(runs) + len(statuses)


def reviewer_matches(requested, login):
    """A review by `login` answers a request for `requested`: the same login, or the bot form of it
    (`Copilot` is answered by `copilot-pull-request-reviewer[bot]`)."""
    requested, login = requested.lower(), login.lower()
    return login in (requested, requested + "[bot]") or (login.endswith("[bot]") and login.startswith(requested + "-"))


def pending_reviewers(pr, reviews, timeline, head):
    """Requested reviewers with no submitted review on the head since they were asked."""
    asked = {}  # lowercase login -> (login, requested_at or None)
    for e in timeline:
        who = (e.get("requested_reviewer") or {}).get("login")
        if not who:
            continue
        if e.get("event") == "review_requested":
            asked[who.lower()] = (who, e.get("created_at"))
        elif e.get("event") == "review_request_removed":
            asked.pop(who.lower(), None)
    for u in pr.get("requested_reviewers") or []:
        asked.setdefault(u["login"].lower(), (u["login"], None))
    out = []
    for key, (login, since) in sorted(asked.items()):
        answered = any(r.get("state") not in ("PENDING", "DISMISSED") and r.get("commit_id") == head
                       and reviewer_matches(key, r["user"]["login"])
                       and (since is None or (r.get("submitted_at") or "") > since)
                       for r in reviews)
        if not answered:
            out.append(login)
    out += [f"team {t['slug']}" for t in pr.get("requested_teams") or []]
    return out


def changes_requested(reviews):
    """Logins whose latest APPROVED, CHANGES_REQUESTED or DISMISSED review is CHANGES_REQUESTED."""
    latest = {}
    for r in sorted(reviews, key=lambda r: r["id"]):
        if r.get("state") in ("APPROVED", "CHANGES_REQUESTED", "DISMISSED"):
            latest[r["user"]["login"].lower()] = (r["user"]["login"], r["state"])
    return sorted(login for login, state in latest.values() if state == "CHANGES_REQUESTED")


def open_threads(comments, identity):
    """Review threads whose last comment isn't the identity's (REST can't show resolved, so that decides)."""
    threads = {}
    for c in sorted(comments, key=lambda c: c["id"]):
        root = c.get("in_reply_to_id") or c["id"]
        threads[root] = {"path": c.get("path"), "line": c.get("line") or c.get("original_line"),
                         "last": c["user"]["login"]}
    return [t for t in threads.values() if t["last"].lower() != identity.lower()]


def read_deploys(repo, default, api):
    """AGENTS.md on the default branch's head as text, or None when the file isn't there."""
    try:
        data = api(f"repos/{repo}/contents/AGENTS.md?ref={default}")
    except ApiError as e:
        if e.status == 404:
            return None
        raise
    if not isinstance(data, dict) or data.get("encoding") != "base64":
        raise ReadError("AGENTS.md on the default branch is not readable as base64 content")
    return base64.b64decode(data.get("content") or "").decode("utf-8", "replace")


def refuse(reason, **fields):
    return {"reason": reason, "class": REASONS[reason], **fields}


def gate(repo, number, api):
    """The verdict for one PR as a dict. A failed read gives one `error` refusal and nothing else."""
    return check(repo, number, api)[0]


def check(repo, number, api):
    """(verdict, merge_text): the verdict, and the PR's title and body for the squash message."""
    result = {"clears": False, "repo": repo, "pr": number, "head_sha": None, "base": None, "identity": None,
              "tier": None, "risk_tags": [], "merge_deploys": None, "refusals": []}
    try:
        refusals, text = read_facts(repo, number, api, result)
    except Exception as e:  # noqa: BLE001 - a gate fails closed: anything unreadable refuses
        status = f" (HTTP {e.status})" if isinstance(e, ApiError) and e.status else ""
        result["refusals"] = [refuse("error", detail=short(f"{type(e).__name__}: {e}{status}"))]
        return result, None
    result["refusals"] = refusals
    result["clears"] = not refusals
    return result, text


def read_facts(repo, number, api, result):
    identity = (api("user") or {}).get("login")
    if not identity:
        raise ReadError("gh api user returned no login")
    result["identity"] = identity

    pr = api(f"repos/{repo}/pulls/{number}")
    head = pr["head"]["sha"]
    repo_info = api(f"repos/{repo}")
    default = repo_info["default_branch"]
    changed = pr.get("changed_files")
    if not isinstance(changed, int):
        raise ReadError("the PR reports no changed_files count")
    result.update(head_sha=head, base=pr["base"]["ref"])

    files = pages(api, f"repos/{repo}/pulls/{number}/files", limit=FILE_PAGES)
    pending, failed, total = check_state(repo, head, api)
    reviews = pages(api, f"repos/{repo}/pulls/{number}/reviews")
    comments = pages(api, f"repos/{repo}/pulls/{number}/comments")
    timeline = pages(api, f"repos/{repo}/issues/{number}/timeline")
    agents = read_deploys(repo, default, api)

    tier, tags, tier_problem = parse_tier(pr.get("body"))
    deploys, malformed = parse_deploys(agents) if agents is not None else ([], False)
    result.update(tier=f"[{tier}]" if tier else None, risk_tags=[f"[{t}]" for t in tags],
                  merge_deploys=("prod" if "prod" in deploys else deploys[0]) if deploys else None)

    out = []
    if pr["state"] != "open" or pr.get("merged"):
        out.append(refuse("not_open", detail=f"the PR is {'merged' if pr.get('merged') else pr['state']}"))
    if pr.get("draft"):
        out.append(refuse("draft"))
    if pr["base"]["ref"] != default:
        out.append(refuse("base", detail=short(f"base is {pr['base']['ref']}, the default branch is {default}")))
    state = pr.get("mergeable_state")
    if pr["state"] == "open" and (pr.get("mergeable") is None
                                  or state in (None, "unknown", "dirty", "behind", "blocked")):
        out.append(refuse("conflict", detail=f"mergeable_state is {state or 'not computed'}"))
    if total == 0 or pending or failed:
        notes = ([f"check {n} is pending" for n in pending] + [f"check {n} failed" for n in failed]
                 or ["no check or status ran on the head"])
        out.append(refuse("ci", detail=short("; ".join(notes))))
    threads = open_threads(comments, identity)
    if threads:
        where = ", ".join(f"{t['path']}:{t['line']} (last by {t['last']})" for t in threads[:5])
        out.append(refuse("threads", detail=short(f"{len(threads)} thread(s) await an answer: {where}")))
    waiting = pending_reviewers(pr, reviews, timeline, head)
    if waiting:
        out.append(refuse("review_pending", detail=short("no review on the head from " + ", ".join(waiting))))
    asked = changes_requested(reviews)
    if asked:
        out.append(refuse("changes_requested", detail=short("changes requested by " + ", ".join(asked))))
    if (pr["user"]["login"] or "").lower() != identity.lower():
        out.append(refuse("author", detail=short(f"the PR's author is {pr['user']['login']}, the run is {identity}")))
    if tier_problem:
        out.append(refuse("tier", detail=tier_problem))
    elif tier == "study":
        out.append(refuse("tier", detail="the PR's tier is [study]"))
    if tags:
        out.append(refuse("risk_tag", detail=short("risk tags: " + " ".join(f"[{t}]" for t in tags))))
    out += floor_refusals(files)
    if "prod" in deploys:
        out.append(refuse("deploys", detail=f"AGENTS.md on {default} says Merge deploys: prod"))
    elif malformed or not deploys or len(set(deploys)) > 1:
        # No line, a line that isn't nothing, dev or prod, or two lines that disagree: the Owner decides.
        why = ("a Merge deploys line is not nothing, dev or prod, or two disagree" if deploys or malformed
               else "it has no Merge deploys line")
        out.append(refuse("deploys_undeclared", detail=f"AGENTS.md on {default}: {why}"
                          if agents is not None else f"{default} has no AGENTS.md"))
    if len(files) < changed:
        out.append(refuse("files_incomplete", detail=f"GitHub listed {len(files)} of {changed} changed files"))
    return out, {"title": pr.get("title") or "", "body": pr.get("body") or ""}


def squash_merge(repo, number, verdict, meta, api):
    """PUT the squash merge for the head the verdict saw. Mutates the verdict with the outcome."""
    fields = {"merge_method": "squash", "sha": verdict["head_sha"],
              "commit_title": f"{meta['title']} (#{number})", "commit_message": meta["body"]}
    try:
        data = api(f"repos/{repo}/pulls/{number}/merge", "PUT", fields)
        if not isinstance(data, dict) or data.get("merged") is not True or not data.get("sha"):
            raise ReadError(f"merge response says it did not merge: {short((data or {}).get('message'))}")
    except Exception as e:  # noqa: BLE001 - the merge failed or can't be confirmed: report it, never retry
        status = f" (HTTP {e.status})" if isinstance(e, ApiError) and e.status else ""
        verdict.update(clears=False, merged=False, refusals=[
            refuse("error", detail=short(f"merge not done, the head may have moved: {type(e).__name__}: {e}{status}"))])
        return
    verdict.update(merged=True, merge_commit_sha=data["sha"])


def main(argv, api=None):
    """The CLI. `api` is the tests' seam; the entry point below never passes it."""
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--repo")
    p.add_argument("--pr", type=int)
    p.add_argument("--merge", action="store_true")
    p.add_argument("--floor", action="store_true")
    args = p.parse_args(argv)
    if args.floor:
        if args.repo or args.pr or args.merge:
            p.error("--floor takes no other option")
        print(json.dumps(floor_table(), indent=2))
        return 0
    if not args.repo or not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", args.repo) or not args.pr or args.pr < 1:
        p.error("--repo OWNER/REPO and --pr N are required")
    api = api or gh_api
    verdict, meta = check(args.repo, args.pr, api)
    if args.merge:
        if verdict["clears"]:
            squash_merge(args.repo, args.pr, verdict, meta, api)
        else:
            verdict["merged"] = False
    print(json.dumps(verdict, indent=2))
    if verdict["clears"]:
        return 0
    return 2 if any(r["reason"] == "error" for r in verdict["refusals"]) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
