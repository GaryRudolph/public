#!/usr/bin/env bash
# Offline tests for personal-owner-runbook's page: the template's script parses, and
# its paste check (check()) finds stop and expect patterns line by line, and
# payload() stays inside Send to chat's bounds. Needs node;
# prints "SKIP:" at column 0 and passes without it, so CI's skip guard fails the job.
set -uo pipefail
here=$(cd "$(dirname "$0")" && pwd)
template="$here/../templates/runbook.html"
if ! command -v node >/dev/null 2>&1; then
  echo "SKIP: personal-owner-runbook tests: node not found (brew install node)"
  exit 0
fi
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
sed -n '/<script>/,/<\/script>/p' "$template" | sed '1d;$d' > "$tmp/page.js"
if ! node --check "$tmp/page.js"; then
  echo "FAIL personal-owner-runbook: the template's script doesn't parse"
  exit 1
fi
node - "$tmp/page.js" <<'NODE'
const src = require("fs").readFileSync(process.argv[2], "utf8");
const grab = (name) => {
  const m = src.match(new RegExp("function " + name + "\\([^)]*\\) \\{[\\s\\S]*?\\n\\}"));
  if (!m) throw new Error("no function " + name + " in the template");
  return m[0];
};
eval(grab("regex"));
const list = (v) => (Array.isArray(v) ? v : []);
eval(grab("check"));
const step = { checks: {
  stop: [{ re: "^\\s*blockers:", label: "blockers" }, { re: "\\(y/N\\)", unless: "cloudasset", label: "prompt" }, { re: "(", label: "bad regex is skipped" }],
  expect: [{ re: "app-dev", label: "app" }, { re: "site-dev", label: "site" }] } };
let failed = 0;
const expectEq = (name, got, want) => {
  const g = JSON.stringify(got), w = JSON.stringify(want);
  if (g !== w) { console.log("FAIL " + name + ": got " + g + ", want " + w); failed++; } else console.log("ok   " + name);
};
expectEq("clean output matches", check(step, "displayName: projects/app-dev\nwarnings:\ndisplayName: projects/site-dev").verdict, "ok");
const blocked = check(step, "displayName: projects/app-dev\n  blockers:\n  - code: 9\ndisplayName: projects/site-dev");
expectEq("blockers stop", [blocked.verdict, blocked.hits[0].label, blocked.hits[0].line], ["stop", "blockers", 2]);
expectEq("unless skips the allowed prompt", check(step, "enable cloudasset.googleapis.com (y/N)?\napp-dev site-dev").verdict, "ok");
expectEq("another prompt stops", check(step, "Do you want to continue (y/N)?\napp-dev site-dev").verdict, "stop");
expectEq("ERROR: always stops", check({}, "ERROR: (gcloud) denied").hits[0].label, "an ERROR: line");
const partial = check(step, "displayName: projects/app-dev");
expectEq("missing expect is unclear", [partial.verdict, partial.missing], ["unclear", ["site"]]);
expectEq("no checks is unclear", check({}, "anything").verdict, "unclear");
// payload(): what Send to chat hands over stays inside the platform's bounds.
eval(src.match(/const VERDICT_WORD = .*;/)[0].replace("const", "var"));
eval(src.match(/const clean = .*;/)[0].replace("const", "var"));
var images = {};
eval(grab("payload"));
const enc = new TextEncoder();
const box = payload({ id: "M1", title: "Analyze" }, "\u2502".repeat(1450));
expectEq("long non-ASCII output is dropped, not sent over 4 KiB", [enc.encode(JSON.stringify(box)).length <= 3800, "output" in box], [true, false]);
const ansi = payload({ id: "M1", title: "Analyze" }, "\u001b[31mERROR:\u001b[0m denied\u200b\u0007");
expectEq("ANSI codes and control and format characters are stripped", [ansi.output, ansi.verdict], ["ERROR: denied", "stop"]);
process.exit(failed ? 1 : 0);
NODE
