/**
 * @module   ui/tests/review_model
 * @layer    ui
 * @stability stable
 *
 * Unit tests of features/review/model.js (pure helpers). Run: node --test ui/tests/review_model.test.mjs
 */
import test from "node:test";
import assert from "node:assert/strict";
import {
  distinctRefs, evidenceParts, filterLabel, filterObservations, filterQuery, firstSentence, gradeStatusTable, historyRows,
  noteTemplate, readFilter, refsByPage, revisionFromName, sortObservations, statusKeys,
} from "../src/features/review/model.js";

const obs = (id, grade, code = "to_decide", extra = {}) => ({
  id, title: `${id} title: detail`, category: "Consistency", chainage: null, volumes: [], refs: [{ doc_id: "d_dpr", page: 3, label: "DPR - page 3" }],
  grade: { display: grade, gate: grade, system: grade, officer: null }, status: { code }, ...extra,
});

test("readFilter applies the lens default only when the URL names no filter", () => {
  assert.deepEqual(readFilter({}, { status: "to_decide" }).status, ["to_decide"]);
  assert.deepEqual(readFilter({ all: "1" }, { status: "to_decide" }).status, []);
  assert.deepEqual(readFilter({ g: "Critical,Major" }, { status: "to_decide" }), { grade: ["Critical", "Major"], status: [], category: [], doc: [], origin: [], volume: "" });
  assert.equal(readFilter({}, { volume: "environment" }).volume, "environment");
});

test("filterQuery round-trips and marks an empty filter with all=1", () => {
  const f = { grade: ["Minor"], status: [], category: [], doc: ["d_boq"], origin: [], volume: "" };
  const q = filterQuery(f);
  assert.equal(q.g, "Minor");
  assert.equal(q.all, null);
  assert.deepEqual(readFilter(Object.fromEntries(Object.entries(q).filter(([, v]) => v != null))), f);
  assert.equal(filterQuery({ grade: [], status: [], category: [], doc: [], origin: [], volume: "" }).all, "1");
});

test("filters combine fields with AND and values with OR; proposed and regraded are extra keys", () => {
  const list = [
    obs("F-01", "Critical"),
    obs("F-02", "Major", "accepted", { grade: { display: "Minor", gate: "Major", system: "Major", officer: { grade: "Minor" } } }),
    obs("F-03", "Minor", "to_decide", { status: { code: "to_decide", proposal: { label: "Proposed" } }, volumes: ["environment"] }),
  ];
  assert.deepEqual(statusKeys(list[1]), ["accepted", "regraded"]);
  const f = { grade: [], status: ["proposed", "regraded"], category: [], doc: [], origin: [], volume: "" };
  assert.deepEqual(filterObservations(list, f).map(o => o.id), ["F-02", "F-03"]);
  assert.deepEqual(filterObservations(list, { ...f, status: [], volume: "environment" }).map(o => o.id), ["F-03"]);
  assert.deepEqual(filterObservations(list, { ...f, status: [], doc: ["d_boq"] }), []);
  assert.equal(filterLabel({ grade: ["Critical"], status: ["to_decide"], category: [], doc: ["d_dpr"], origin: [], volume: "" }, [{ id: "d_dpr", label: "DPR" }]), "Critical; To decide; DPR");
});

test("sort: grade, then located before unlocated, then number", () => {
  const list = [obs("F-10", "Minor"), obs("F-2", "Critical"), obs("F-9", "Minor", "to_decide", { chainage: { design_m: 120000, to_m: null, label: "Km 120+000", ref: "r_1", basis: "Stated in Sch B - page 1" } }), obs("OF-1", "Critical")];
  assert.deepEqual(sortObservations(list).map(o => o.id), ["OF-1", "F-2", "F-9", "F-10"]);
});

test("gradeStatusTable counts rows the server sent", () => {
  const { rows, total } = gradeStatusTable([obs("F-1", "Critical"), obs("F-2", "Critical", "accepted"), obs("F-3", "Advisory", "dismissed")]);
  assert.equal(rows.Critical.to_decide, 1);
  assert.equal(rows.Critical.accepted, 1);
  assert.equal(rows.Advisory.dismissed, 1);
  assert.deepEqual([total.total, total.to_decide, rows.Major.total], [3, 1, 0]);
});

test("text helpers", () => {
  assert.deepEqual(evidenceParts("Rs 52.69 crore on 68,222 ha").filter(p => p.num).map(p => p.text), ["52.69", "68,222"]);
  assert.equal(firstSentence("About Rs 8 crore. The rest follows."), "About Rs 8 crore.");
  assert.equal(firstSentence("One sentence only"), "One sentence only");
  assert.equal(revisionFromName("Cost Estimate - Road works (R4) (15.09.2026).xlsx"), "R4, 15.09.2026");
  assert.equal(revisionFromName("NH 753B Draft DPR (Main Report)-R1.pdf"), "R1");
  assert.equal(revisionFromName("Schedule A (NH-753B).pdf"), "");
  assert.equal(refsByPage([obs("F-1", "Major"), obs("F-2", "Minor")]).get("d_dpr|3").length, 2);
});

test("historyRows groups by level and collapses a batch", () => {
  const ev = (seq, what, id, t, level = 1, why = null) => ({
    seq, what, at_utc: `2026-12-13T05:${t}:00Z`, who: { login: "k", role_id: "piu-pd", level }, why,
    on: id ? { object_type: "observation", object_id: id } : null,
  });
  const groups = historyRows([
    ev(1, "receipt_recorded", null, "00", null),
    ev(2, "accept", "F-64", "10"), ev(3, "accept", "F-82", "10"), ev(4, "dismiss", "F-16", "11", 1, { reason_text: "rounding" }),
    ev(5, "forward", null, "20"), ev(6, "accept", "F-01", "30", 2),
  ]);
  assert.equal(groups.length, 3);
  assert.deepEqual(groups[1].rows.map(r => r.ids), [["F-64", "F-82"], ["F-16"], null]);
  assert.equal(groups[2].level, 2);
});

test("noteTemplate fills counts from the bundle", () => {
  const review = {
    title: "NH-753B Test - Draft DPR R1", stage_label: "Draft DPR", counts: { documents: 15 },
    extent: { value: "Km 116+670 to Km 172+900", refs: [{ label: "Sch B - page 3" }] },
    position: { received: "13 Dec 2026", window_basis: "RFP 2017, page 125", window_days: 30, certificates: {} },
    observations: [obs("F-01", "Critical", "accepted"), obs("F-02", "Minor")],
  };
  const text = noteTemplate({ review, decision: { label: "Forward to Regional Office" }, me: { name: "K. Patel", role: { title: "Project Director", designation: "Project Director, PIU" } }, now: "13 Dec 2026, 14:00 IST" });
  assert.match(text, /To: {3}Regional Office/);
  assert.match(text, /accepted 1 \(Critical 1, Major 0\)/);
  assert.match(text, /\(a\) F-01 \(Critical\): F-01 title \(DPR - page 3\)\./);
  assert.match(text, /Purpose: Forwarded for necessary action/);
});

test("an Overview row shows the first two references to different pages", () => {
  const refs = [
    { doc_label: "DPR", page: 27, label: "DPR - page 27" }, { doc_label: "DPR", page: 27, label: "DPR - page 27" },
    { doc_label: "DPR", page: 46, label: "DPR - page 46" }, { doc_label: "PPT", page: null, label: "PPT - slide 12" },
  ];
  assert.deepEqual(distinctRefs(refs).map(r => r.label), ["DPR - page 27", "DPR - page 46"]);
  assert.deepEqual(distinctRefs(refs, 3).map(r => r.label), ["DPR - page 27", "DPR - page 46", "PPT - slide 12"]);
  assert.deepEqual(distinctRefs(null), []);
});

test("blockerText reads as one sentence and reasonLabel never returns a code", async () => {
  const { blockerText, reasonLabel } = await import("../src/features/review/model.js");
  assert.equal(blockerText({ label: "5% test-check certificate recorded", reason: "Not recorded." }), "5% test-check certificate not recorded");
  assert.equal(blockerText({ label: "Every Critical observation decided", reason: "3 Critical observations have no decision", observations: ["F-01"] }), "3 Critical observations have no decision");
  assert.ok(!/Not recorded: Not recorded/i.test(blockerText({ label: "x recorded", reason: "Not recorded" })));
  const roles = { reasons: { dismiss: [{ code: "DIS-03", label: "Addressed elsewhere in the submission" }], accept: [{ code: "ACC-01", label: "Agreed with the observation" }] } };
  assert.equal(reasonLabel(roles, "DIS-03"), "Addressed elsewhere in the submission");
  assert.equal(reasonLabel(roles, "ACC-01"), "Agreed with the observation");
  assert.equal(reasonLabel(roles, "ZZZ-99"), "");
});

test("the note template never leaves a placeholder or a raw token", async () => {
  const { noteTemplate } = await import("../src/features/review/model.js");
  const review = { counts: { observations: 3, decided: 1, by_grade: {}, critical_to_decide: 0, to_decide: 2 }, observations: [], position: { level: 1 }, record_check: { checked_at: "x" }, title: "T", id: "r" };
  const text = noteTemplate({ review, decision: { label: "Forward" }, me: { name: "K", role: { title: "Project Director", designation: "PD" }, evaluator: true }, now: "now" });
  assert.ok(!/[{}]/.test(text), text);
  assert.ok(!/\bnot entered\b.*\{/.test(text));
});

test("readiness is one function: a role that cannot take the act through the Decision page is never ready", async () => {
  const { readiness } = await import("../src/features/review/model.js");
  const open = { id: "critical_decided", blocking: true, done: false, reason: "3 Critical" };
  assert.equal(readiness({ permissions: { actions: ["forward"] } }, { action: "forward", checklist: [] }).ready, true);
  assert.equal(readiness({ permissions: { actions: ["forward"] } }, { action: "forward", checklist: [open] }).blocker, open);
  const cons = readiness({ permissions: { actions: ["record_certificate"], reason: "Record the certificate first." } }, { action: "record_certificate", checklist: [] });
  assert.equal(cons.ready, false);
  assert.match(cons.blocker.reason, /certificate/);
  assert.equal(readiness({ permissions: { actions: [] } }, { action: "forward", checklist: [] }).ready, false);
});

test("origin filter: reference, machine and needs-check observations are told apart and round-trip through the URL", async () => {
  const { originKeys, ORIGIN_IDS } = await import("../src/features/review/model.js");
  const obs = [
    { id: "F-01", grade: { display: "Minor" }, status: { code: "to_decide" }, category: "c", refs: [], provenance: { kind: "reference" } },
    { id: "F0002", grade: { display: "Minor" }, status: { code: "to_decide" }, category: "c", refs: [], provenance: { kind: "machine", needs_check: true, reason: "r" } },
    { id: "F0003", grade: { display: "Minor" }, status: { code: "to_decide" }, category: "c", refs: [], provenance: { kind: "machine" } },
  ];
  assert.deepEqual(originKeys(obs[1]), ["machine", "check"]);
  const base = { grade: [], status: [], category: [], doc: [], volume: "" };
  assert.deepEqual(filterObservations(obs, { ...base, origin: ["check"] }).map(o => o.id), ["F0002"]);
  assert.deepEqual(filterObservations(obs, { ...base, origin: ["machine"] }).map(o => o.id), ["F0002", "F0003"]);
  assert.equal(filterObservations(obs, base).length, 3);
  const q = filterQuery({ ...base, origin: ["machine", "check"] });
  assert.equal(q.src, "machine,check");
  assert.deepEqual(readFilter({ src: "check" }).origin, ["check"]);
  assert.deepEqual(Object.values(ORIGIN_IDS).sort(), ["PRV-03", "PRV-07", "PRV-08", "PRV-09"]);
  assert.equal(filterLabel({ ...base, origin: ["check"] }, [], k => ({ check: "Needs officer check" }[k])), "Needs officer check");
});
