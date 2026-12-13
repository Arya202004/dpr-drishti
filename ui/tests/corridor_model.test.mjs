/**
 * @module   ui/tests/corridor_model.test
 * @layer    ui
 * @stability stable
 *
 * Unit tests of the pure Corridor / Register helpers (ui/src/features/corridor/model.js). Run with
 * `node --test ui/tests/corridor_model.test.mjs`. Data are small hand-made payload fragments in the shape served by
 * GET /api/v2/reviews/<rid>/corridor and the review bundle's observations (`chainage` set by the server).
 */
import test from "node:test";
import assert from "node:assert/strict";
import {
  bandAt, clampWindow, index, inWindow, interp, kind, obsHere, placedSpan, sheetsAt, sourceCell, step, toDesign, toExisting, worst,
} from "../src/features/corridor/model.js";

const S = (id, m, extra = {}) => ({ id, m, st: "ALL_AGREE", src: [], silent: [], obs: [], ...extra });
const placed = [S("a", 100), S("b", 200), S("c", 300, { st: "CH_DIFFERS" })];

test("kind and worst classify agreement states", () => {
  assert.equal(kind("ALL_AGREE"), "ok");
  assert.equal(kind("CH_DIFFERS"), "diff");
  assert.equal(kind("EXISTING_ONLY"), "na");
  assert.equal(worst([S("x", 1), S("y", 2, { st: "NOT_COMPARABLE" })]), "na");
  assert.equal(worst(placed), "diff");
  assert.equal(worst([S("x", 1)]), "ok");
});

test("index sorts placed structures and keys observations", () => {
  const ix = index({ structures: [S("b", 200), S("n", null), S("a", 100)], refs: { r: 1 } }, [{ id: "F-1" }]);
  assert.deepEqual(ix.placed.map(s => s.id), ["a", "b"]);
  assert.equal(ix.byId.get("n").m, null);
  assert.equal(ix.obs.get("F-1").id, "F-1");
  assert.deepEqual(ix.refs, { r: 1 });
});

test("inWindow and step walk the placed structures", () => {
  assert.deepEqual(inWindow(placed, 150, 300).map(s => s.id), ["b", "c"]);
  assert.equal(step(placed, 100, 1).id, "b");
  assert.equal(step(placed, 300, -1).id, "b");
  assert.equal(step(placed, 300, 1), null);
  assert.equal(step(placed, 0, 1, s => kind(s.st) === "diff").id, "c");
});

test("interp and the crosswalk are piecewise linear and null outside the knots", () => {
  const knots = [[1000, 900], [2000, 1900], [3000, 3100]];
  assert.equal(interp(knots, 1500, 0, 1), 1400);
  assert.equal(toDesign(knots, 2500), 2500);
  assert.equal(toExisting(knots, 1400), 1500);
  assert.equal(toDesign(knots, 500), null);
  assert.equal(interp([[1, 1]], 1, 0, 1), null);
});

test("clampWindow keeps a window inside the extent and at least 200 m wide", () => {
  const ext = { from_m: 1000, to_m: 5000 };
  assert.deepEqual(clampWindow(900, 1000, ext), [1000, 1200]);
  assert.deepEqual(clampWindow(4900, 6000, ext), [3900, 5000]);
  assert.deepEqual(clampWindow(0, 99999, ext), [1000, 5000]);
});

test("bandAt and sheetsAt find what covers a chainage", () => {
  const bands = [{ from_m: 0, to_m: 100, tcs: "A" }, { from_m: 100, to_m: 200, tcs: "B" }];
  assert.equal(bandAt(bands, 100).tcs, "B");
  assert.equal(bandAt(bands, 200).tcs, "B");
  assert.equal(bandAt(bands, 250), null);
  assert.equal(sheetsAt([{ from_m: 0, to_m: 50 }, { from_m: 40, to_m: 90 }], 45).length, 2);
});

test("sourceCell compares each document with the design chainage", () => {
  const s = S("x", 1000, { src: [{ doc: "BOQ", facet: "proposed", m: 1070 }, { doc: "Sch B", facet: "proposed", m: 1001 }], silent: ["PnP"] });
  assert.equal(sourceCell(s, "BOQ").kind, "differs");
  assert.equal(sourceCell(s, "BOQ").delta, 70);
  assert.equal(sourceCell(s, "Sch B").kind, "same");
  assert.equal(sourceCell(s, "PnP").kind, "silent");
  assert.equal(sourceCell(s, "DPR").kind, "not_expected");
});

test("placedSpan and obsHere read only the server's placement, never the words", () => {
  const point = { id: "F-1", title: "FOB at 119+700", refs: [], chainage: { design_m: 119700, to_m: null, label: "Km 119+700", ref: "r_1", basis: "Stated in Sch B - page 44" } };
  const range = { id: "F-2", title: "Row 1", refs: [], chainage: { design_m: 119200, to_m: 119570, label: "Km 119+200 to Km 119+570", ref: "r_2", basis: "x" } };
  const words = { id: "F-3", title: "Bridge at 120+000", refs: [], chainage: null };
  assert.deepEqual(placedSpan(point), [119700, 119700]);
  assert.deepEqual(placedSpan(range), [119200, 119570]);
  assert.equal(placedSpan(words), null);
  const data = { structures: [S("s", 121000, { obs: ["F-3"] })], sections: {}, refs: {} };
  assert.deepEqual(obsHere([point, range, words], data, 119500, 119800).map(o => o.id), ["F-1", "F-2"]);
  assert.deepEqual(obsHere([point, range, words], data, 120900, 121100).map(o => o.id), ["F-3"]); // linked to a structure
  const sec = { structures: [], sections: { "TCS-1": { ref: "c1" } }, refs: { c1: { doc_id: "d", page: 2 } } };
  const onSheet = { id: "F-4", refs: [{ doc_id: "d", page: 2 }], chainage: null };
  assert.deepEqual(obsHere([onSheet], sec, 0, 1, ["TCS-1"]).map(o => o.id), ["F-4"]);
});
