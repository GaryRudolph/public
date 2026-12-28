#!/usr/bin/env bash
# Offline tests for personal-owner-runbook's page: the template's script parses, and
# its paste check (check()) finds stop and expect patterns line by line, a clipped
# callout gets a More button,
# payload() stays inside Send to chat's bounds, a save refused for its size isn't
# retried, any other failed save is retried after 30 s and on Send but never on a
# render, its note goes when the draft is emptied or sent, and a send during a save
# reads as still saving. Needs node;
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
// fitMore(): a callout with nothing extra shows More only when its text is cut off.
const fake = (scrollHeight, clientHeight) => {
  const btn = { hidden: true };
  return { btn, querySelector: (q) => (q === ".short" ? { scrollHeight, clientHeight } : btn) };
};
const boxes = [fake(63, 42), fake(42, 42), fake(43, 42)];
var document = { querySelectorAll: () => boxes };
eval(grab("fitMore"));
fitMore();
expectEq("More shows on clipped text only", boxes.map((b) => !b.btn.hidden), [true, false, false]);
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
// The agent may overwrite A's stale Owner tick (reference.md "Rows"): its own tick at the
// current version marks the changed step done.
ticks.A = "agent"; tickVer.A = 3;
expectEq("an agent tick over a stale Owner tick counts", isDone("A"), true);
// Saving: a size refusal isn't uploaded again on every render, only once the text changes;
// any other failure is retried once about 30 s later and on each Send, never on a render;
// Send during a pending save reads as still saving. A fake db (rejecting with the store's
// {code, message}) and hand-run timers.
eval(src.match(/const imgKey = .*;/)[0].replace("const", "var"));
eval(src.match(/const DOC_CAP = .*;/)[0].replace("const", "var"));
eval(src.match(/const RETRY_MS = .*;/)[0].replace("const", "var"));
for (const name of ["wantsSave", "saveState", "tooBig", "savePaste", "saveNow", "scheduleSave", "resumeSave", "saveOnSend", "sendSave"]) eval(grab(name));
var drafts = {}, saves = {}, saveTimers = {}, retryTimers = {}, notes = [], timers = [], sets = [], refuse = null;
var setTimeout = (fn, ms) => { timers.push({ fn, ms }); return timers.length; };
var clearTimeout = (id) => { if (id) timers[id - 1] = null; };
// A failed save's note says when the page tries again: "shortly and on Send" after the first
// failure (the 30 s retry is still to come), "on Send" after that.
var showNote = (msg, kind) => notes.push(kind + (/too large/.test(msg) ? ":too-big"
  : /tries again shortly and on Send to chat/.test(msg) ? ":retry-soon" : /tries again on Send to chat/.test(msg) ? ":retry-send" : ":other"));
var clearNote = (kind) => notes.push("clear " + kind);
var db = { doc: () => ({ set: (v) => { sets.push(v.output.length > 99 ? "big" : v.output); return refuse ? Promise.reject({ code: refuse, message: "refused" }) : Promise.resolve(); } }) };
const settle = () => new Promise((r) => setImmediate(r));
// Runs the debounce timers (700 ms), or with `all` the 30 s retry ones too.
const runTimers = async (all) => {
  const due = [], keep = [];
  timers.forEach((t, i) => { if (t) (all || t.ms <= 700 ? due : keep).push(t); });
  timers = keep; due.forEach((t) => t.fn()); await settle();
};
const pending = () => timers.filter(Boolean).map((t) => t.ms);
(async () => {
  const S = { id: "M1", title: "Analyze" };
  const huge = "x".repeat(300 * 1024);
  // A paste over 256 KiB: refused once, reported, and never tried again for the same text.
  drafts.M1 = huge; refuse = "invalid_argument";
  resumeSave(S); await runTimers();
  for (let i = 0; i < 3; i++) { resumeSave(S); await runTimers(true); }
  expectEq("a size refusal is tried once however often the page re-renders, and is reported",
    [sets, notes, saves.M1.tooBig, pending()], [["big"], ["save:M1:too-big"], true, []]);
  scheduleSave(S); await runTimers(true);
  expectEq("the same text typed again isn't re-uploaded", sets.length, 1);
  expectEq("Send after a size refusal says too big and doesn't retry", [saveOnSend(S, huge), sets.length], ["too-big", 1]);
  // Changed text: saved again.
  drafts.M1 = "shorter paste"; refuse = null; notes = [];
  resumeSave(S); await runTimers();
  expectEq("changed text is saved again", [sets.slice(1), saves.M1.ok, notes], [["shorter paste"], true, ["clear save:M1"]]);
  // A success isn't re-uploaded: not on a render, not on typing the same text, not on Send.
  for (let i = 0; i < 3; i++) { resumeSave(S); await runTimers(true); }
  scheduleSave(S); await runTimers(true);
  expectEq("a same-text success isn't re-uploaded", [sets.length, saveOnSend(S, "shorter paste"), sets.length], [2, "saved", 2]);
  // A network blip (unavailable) or a small write refused by the rules (invalid_argument on a
  // body under the cap): not on a render, once after 30 s, then on each Send.
  for (const code of ["unavailable", "invalid_argument"]) {
    sets = []; notes = []; saves = {}; timers = [];
    drafts.M1 = "paste " + code; refuse = code;
    resumeSave(S); await runTimers();
    for (let i = 0; i < 3; i++) { resumeSave(S); await runTimers(); }
    expectEq(code + ": a render doesn't retry, one retry waits about 30 s", [sets.length, saves.M1.tooBig, notes, pending()], [1, false, ["save:M1:retry-soon"], [RETRY_MS]]);
    await runTimers(true);
    expectEq(code + ": the 30 s retry runs once and doesn't loop", [sets.length, pending()], [2, []]);
    expectEq(code + ": after the 30 s retry fails, the note promises only Send", notes, ["save:M1:retry-soon", "save:M1:retry-send"]);
    expectEq(code + ": Send retries it", [saveOnSend(S, drafts.M1), sets.length], ["retrying", 3]);
    await settle();
    expectEq(code + ": a failed Send retry's note promises only Send", notes.slice(-1), ["save:M1:retry-send"]);
    refuse = null;
    expectEq(code + ": Send retries again", [saveOnSend(S, drafts.M1), sets.length], ["retrying", 4]);
    await settle();
    expectEq(code + ": once it lands, Send doesn't upload it again", [saveOnSend(S, drafts.M1), sets.length, notes.slice(-1)], ["saved", 4, ["clear save:M1"]]);
  }
  // A failed save's note goes when its step's draft is emptied (nothing is saved) or sent.
  sets = []; notes = []; saves = {}; timers = [];
  drafts.M1 = "paste to empty"; refuse = "unavailable";
  scheduleSave(S); await runTimers();
  drafts.M1 = "  "; scheduleSave(S); await runTimers(true);
  expectEq("an emptied draft clears its step's save note and saves nothing", [notes, sets.length], [["save:M1:retry-soon", "clear save:M1"], 1]);
  sets = []; notes = []; saves = {}; timers = [];
  drafts.M1 = "short paste"; refuse = "unavailable";
  scheduleSave(S); await runTimers();
  expectEq("a sent short output clears its step's save note", [sendSave(S, "short paste", false), notes, sets.length], ["saved", ["save:M1:retry-soon", "clear save:M1"], 1]);
  notes = [];
  expectEq("a sent truncated output clears the note, retries, and a failed retry shows it again",
    [sendSave(S, "short paste", true), notes[0], sets.length], ["retrying", "clear save:M1", 2]);
  await settle();
  expectEq("  ... with the Send-only wording", notes, ["clear save:M1", "save:M1:retry-send"]);
  // PR209 round 3: an older save's result is judged by its own record, not by a newer save
  // still in flight: a size refusal reads as too large and schedules no 30 s retry.
  sets = []; notes = []; saves = {}; timers = [];
  const held = [], realDb = db;
  db = { doc: () => ({ set: (v) => { sets.push(v.output.length > 99 ? "big" : v.output); return new Promise((ok, no) => held.push({ ok, no })); } }) };
  drafts.M1 = huge; saveNow(S, false);
  drafts.M1 = "newer paste"; saveNow(S, false);
  held[0].no({ code: "invalid_argument", message: "refused" }); await settle();
  expectEq("an older save refused as too large while a newer one is in flight: too-large note, no retry",
    [sets, notes, pending()], [["big", "newer paste"], ["save:M1:too-big"], []]);
  held[1].ok(); await settle();
  expectEq("  ... and the newer save landing clears it", [notes, saves.M1.ok], [["save:M1:too-big", "clear save:M1"], true]);
  db = realDb;
  const failedRec = { text: "t", imgs: "", ok: false, done: true };
  expectEq("wantsSave: a retry asks again for a failure, never for a size refusal, a landed or a running save", [
    wantsSave(failedRec, "t", "", true), wantsSave(failedRec, "t", "", false), wantsSave({ ...failedRec, tooBig: true }, "t", "", true),
    wantsSave({ ...failedRec, ok: true }, "t", "", true), wantsSave({ ...failedRec, done: false }, "t", "", true), wantsSave(failedRec, "u", "", false)],
    [true, false, false, false, false, true]);
  expectEq("saveState: saving, failed, too-big and saved", [
    saveState(undefined, "t", true), saveState({ text: "t", ok: false, done: false }, "t", false), saveState({ text: "old", ok: true, done: true }, "t", true),
    saveState({ text: "t", ok: false, done: true }, "t", false), saveState({ text: "t", ok: false, done: true, tooBig: true }, "t", false),
    saveState(undefined, "t", false), saveState({ text: "t", ok: true, done: true }, "t", false)],
    ["saving", "saving", "saving", "failed", "too-big", "failed", "saved"]);
  expectEq("tooBig: only an argument refusal of a body near the cap", [
    tooBig({ code: "invalid_argument" }, { output: huge }), tooBig({ code: "transform_error" }, { output: huge }),
    tooBig({ code: "unavailable" }, { output: huge }), tooBig({ code: "invalid_argument" }, { output: "small" }), tooBig(undefined, { output: huge })],
    [true, true, false, false, false]);
  process.exit(failed ? 1 : 0);
})();
NODE
