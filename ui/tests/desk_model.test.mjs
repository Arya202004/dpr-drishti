/**
 * @module   ui/tests/desk_model
 * @layer    ui
 * @stability stable
 *
 * Unit tests of features/desk/model.js. Run: node --test ui/tests/desk_model.test.mjs
 */
import test from "node:test";
import assert from "node:assert/strict";
import { cellParts, deskCacheKey, deskRequest, filterRows, insightLink, readDesk, sentBy, statusOf } from "../src/features/desk/model.js";

test("readDesk defaults to the inbox and ignores unknown views", () => {
  assert.deepEqual(readDesk({}), { view: "inbox", tile: null, stage: null, nh: null, q: "" });
  assert.equal(readDesk({ view: "sent" }).view, "sent");
  assert.equal(readDesk({ view: "x" }).view, "inbox");
  assert.equal(readDesk({ tile: "critical", q: " NH " }).q, "NH");
});

test("deskRequest sends only what is set, and the cache key names the acting role", () => {
  assert.equal(deskRequest(readDesk({})), "/api/v2/me/desk?view=inbox");
  assert.equal(deskRequest(readDesk({ view: "all", tile: "due_7", nh: "NH-753B" })), "/api/v2/me/desk?view=all&tile=due_7&nh=NH-753B");
  assert.notEqual(deskCacheKey("evaluator|piu-pd|x", readDesk({})), deskCacheKey("evaluator|ro-ro|x", readDesk({})));
});

test("cellParts reads every cell shape of the desk payload", () => {
  assert.deepEqual(cellParts({ to_decide: 29, total: 41 }), { kind: "ratio", n: 29, of: 41, text: "29 of 41" });
  assert.equal(cellParts({ n: 0, of: 2 }).text, "0 of 2");
  assert.equal(cellParts(3).text, "3");
  assert.equal(cellParts(0).text, "0");
  assert.equal(cellParts({ text: "Not recorded" }).kind, "plain");
  assert.equal(cellParts(null).kind, "none");
  assert.equal(cellParts({}).kind, "none");
});

test("filterRows searches title, number, stage and file number", () => {
  const rows = [{ id: "a", title: "NH-753B Sagbara", nh: "NH-753B", stage_label: "Draft DPR" }, { id: "b", title: "NH-44 Bypass", nh: "NH-44", efile_no: "F/12" }];
  assert.equal(filterRows(rows, "").length, 2);
  assert.deepEqual(filterRows(rows, "sagbara").map(r => r.id), ["a"]);
  assert.deepEqual(filterRows(rows, "f/12").map(r => r.id), ["b"]);
});

test("insights: status letter and link only for a single review", () => {
  assert.equal(statusOf({ source: { status: "interpreted" } }), "i");
  assert.equal(statusOf({ source: { status: "verified" } }), "v");
  assert.equal(statusOf({}), "c");
  const one = { review_ids: ["r1"], link: { screen: "observations", params: { status: "to_decide", grade: "Critical" } } };
  assert.equal(insightLink(one), "/reviews/r1/observations?status=to_decide&grade=Critical");
  assert.equal(insightLink({ review_ids: ["r1"], link: { screen: "decision" } }), "/reviews/r1/decision");
  assert.equal(insightLink({ ...one, review_ids: ["r1", "r2"] }), null);
  assert.equal(insightLink({ review_ids: ["r1"] }), null);
});

test("sentBy turns the sent-by object into text and never into [object Object]", () => {
  assert.equal(sentBy(null), null);
  assert.equal(sentBy("PIU"), "PIU");
  assert.equal(sentBy({ who: { name: "A. Kumar", role_title: "Project Director" }, at: "13 Dec 2026, 10:00 IST" }), "A. Kumar, Project Director - 13 Dec 2026, 10:00 IST");
  assert.equal(sentBy({ who: {}, at: "13 Dec" }), "13 Dec");
  for (const v of [{ who: { name: "x" } }, { who: { a: { b: 1 } }, at: { c: 1 } }, { who: 5, at: 5 }]) assert.ok(!/\[object Object\]/.test(String(sentBy(v))));
});
