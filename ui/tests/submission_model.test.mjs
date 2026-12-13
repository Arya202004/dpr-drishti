/**
 * @module   ui/tests/submission_model
 * @layer    ui
 * @stability stable
 *
 * Unit tests of features/submission/model.js. Run: node --test ui/tests/submission_model.test.mjs
 */
import test from "node:test";
import assert from "node:assert/strict";
import { canRecord, checkFile, mainReportId, progressView, sizeText, suggestRole } from "../src/features/submission/model.js";

const roles = [
  { id: "dpr", label: "DPR main report" }, { id: "sa", label: "Schedule A" }, { id: "sb", label: "Schedule B" }, { id: "cost", label: "Cost estimate" },
  { id: "dwg", label: "Drawings" }, { id: "kmz", label: "Alignment (KMZ)" }, { id: "ppt", label: "Presentation" }, { id: "other", label: "Other" },
];

test("roles are suggested from file names", () => {
  assert.equal(suggestRole("Schedule B.xlsx", roles), "sb");
  assert.equal(suggestRole("BOQ_R4.xlsx", roles), "cost");
  assert.equal(suggestRole("alignment.kmz", roles), "kmz");
  assert.equal(suggestRole("DPR Vol 1.pdf", roles), "dpr");
  assert.equal(suggestRole("notes.docx", roles), "other");
});

test("files are checked for duplicates, type and size", () => {
  const taken = [{ name: "a.pdf" }];
  assert.deepEqual(checkFile({ name: "a.pdf", size: 1 }, taken, 100), { code: "duplicate" });
  assert.deepEqual(checkFile({ name: "a.exe", size: 1 }, taken, 100), { code: "type" });
  assert.deepEqual(checkFile({ name: "b.pdf", size: 200 * 1048576 }, taken, 100), { code: "size" });
  assert.equal(checkFile({ name: "b.PDF", size: 5 }, taken, 100), null);
});

test("receipt needs a DPR main report as PDF or DOCX", () => {
  assert.equal(mainReportId(roles), "dpr");
  assert.equal(canRecord([{ name: "x.xlsx", role: "dpr" }], roles).ok, false);
  assert.equal(canRecord([{ name: "x.pdf", role: "sa" }], roles).reason, "UPL-14r");
  assert.equal(canRecord([{ name: "x.docx", role: "dpr" }], roles).ok, true);
});

test("progress keeps documents that were not checked apart from the stages", () => {
  const v = progressView({ state: "running", pct: 0.624, stages: [{ n: 1, state: "done" }, { n: 2, state: "current" }], partial: [{ name: "RECAP", reason: "#REF!" }] });
  assert.equal(v.pct, 62);
  assert.equal(v.current.n, 2);
  assert.equal(v.notChecked.length, 1);
  assert.equal(v.done, false);
  assert.equal(progressView({ state: "done" }).done, true);
  assert.equal(progressView({ state: "queued" }).queued, true);
  assert.equal(sizeText(2097152), "2.0 MB");
  assert.equal(sizeText(100), "1 KB");
});
