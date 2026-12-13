/**
 * @module   ui/tests/evaluator_model
 * @layer    ui
 * @stability stable
 *
 * Unit tests of features/evaluator/model.js. Run: node --test ui/tests/evaluator_model.test.mjs
 */
import test from "node:test";
import assert from "node:assert/strict";
import { levelName, moveGuide, readGuide, roleForLevel, startGuide, stepTarget, stepperItems, writeGuide } from "../src/features/evaluator/model.js";

test("stepper marks the level being viewed apart from the level the file is at", () => {
  const flow = [{ level: 1, label: "PIU scrutiny", state: "done" }, { level: 2, label: "RO vetting", state: "current" }, { level: 3, label: "HQ", state: "next" }];
  const items = stepperItems(flow, 3);
  assert.deepEqual(items.map(i => i.viewing), [false, false, true]);
  assert.equal(items[1].state, "current");
  assert.deepEqual(stepperItems(null, 1), []);
});

test("a level step switches to the first working role of the level", () => {
  const roles = [{ id: "piu-pd", level: 1, kind: "officer" }, { id: "piu-to", level: 1, kind: "officer" }, { id: "ro-ro", level: 2, kind: "officer" }, { id: "chairman", level: null, kind: "reserved" }];
  assert.equal(roleForLevel(roles, 1), "piu-pd");
  assert.equal(roleForLevel(roles, 2), "ro-ro");
  assert.equal(roleForLevel(roles, 4), null);
});

test("guided steps open the desk, a review tab or the decision page", () => {
  assert.deepEqual(stepTarget({ role_id: "piu-pd", screen: "desk" }, "s1"), { role: "piu-pd", path: "/reviews" });
  assert.deepEqual(stepTarget({ role_id: "ro-ro", screen: "review", tab: "observations" }, "s1"), { role: "ro-ro", path: "/reviews/s1/observations" });
  assert.deepEqual(stepTarget({ role_id: "l4-member", screen: "decision" }, "s1"), { role: "l4-member", path: "/reviews/s1/decision" });
});

test("guide state survives storage, garbage reads as off, and steps stay inside 1..N", () => {
  assert.deepEqual(readGuide(writeGuide({ on: true, i: 4 })), { on: true, i: 4 });
  assert.deepEqual(readGuide("nonsense"), { on: false, i: 1 });
  assert.deepEqual(readGuide(null), { on: false, i: 1 });
  assert.equal(moveGuide({ on: true, i: 1 }, -1, 6).i, 1);
  assert.equal(moveGuide({ on: true, i: 6 }, 1, 6).i, 6);
  assert.equal(moveGuide({ on: true, i: 2 }, 1, 6).i, 3);
  assert.deepEqual(startGuide({ current_step: 3 }), { on: true, i: 3 });
  assert.deepEqual(startGuide(null), { on: true, i: 1 });
});

test("the stepper names a level without its number prefix (the marker shows the number)", () => {
  assert.equal(levelName("Level 2 - RO vetting"), "RO vetting");
  assert.equal(levelName("Level 4 - Appraisal desk"), "Appraisal desk");
  assert.equal(levelName("Appraisal desk"), "Appraisal desk");
  assert.equal(levelName(undefined), "");
});
