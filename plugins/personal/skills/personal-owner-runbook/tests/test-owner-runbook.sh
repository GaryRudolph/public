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
const longText = "\u2502".repeat(1450);
const rec = { ok: true, sid: "abc123", text: longText };
const box = payload({ id: "M1", title: "Analyze" }, longText, rec);
expectEq("saved long non-ASCII output is dropped, not sent over 4 KiB", [enc.encode(JSON.stringify(box)).length <= 3800, "output" in box, box.sid, box.fullOutputDoc], [true, false, "abc123", "pastes/M1"]);
const ansi = payload({ id: "M1", title: "Analyze" }, "\u001b[31mERROR:\u001b[0m denied\u200b\u0007", { ok: true, sid: "s1", text: "\u001b[31mERROR:\u001b[0m denied\u200b\u0007" });
expectEq("ANSI codes and control and format characters are stripped", [ansi.output, ansi.verdict], ["ERROR: denied", "stop"]);
// A failed, pending or stale save: no pointer, the output rides along cut to fit, flagged.
for (const [name, r] of [["a failed save", { ok: false, sid: "x", text: longText }], ["no save", undefined], ["a save of other text", { ok: true, sid: "x", text: "older" }]]) {
  const u = payload({ id: "M1", title: "Analyze" }, longText, r);
  expectEq(name + " keeps a capped output with truncated and no pointer", [enc.encode(JSON.stringify(u)).length <= 3800, typeof u.output, u.truncated, "fullOutputDoc" in u, "sid" in u], [true, "string", true, false, false]);
}
const short = payload({ id: "M1", title: "Analyze" }, "ok done", undefined);
expectEq("a short unsaved output is whole and not truncated", [short.output, "truncated" in short], ["ok done", false]);
// isDone(): a tick counts unless the step changed after it.
var ticks = { A: "you", B: "you", C: "agent", D: "you" }, tickVer = { A: 2, B: 2, C: 1 };
const data = { steps: [{ id: "A", changedIn: 3 }, { id: "B", changedIn: 2 }, { id: "C" }, { id: "D", changedIn: 9 }] };
eval(grab("isDone"));
expectEq("a tick older than changedIn is not done", [isDone("A"), isDone("B"), isDone("C"), isDone("D"), isDone("Z")], [false, true, true, true, false]);
process.exit(failed ? 1 : 0);
NODE
