/**
 * @module   ui/tests/brief_headline
 * @layer    ui
 * @stability stable
 *
 * The Appraisal brief headline is counted from the decision state (G2-B2). Data: the Critical and Major observations of
 * the NH753B sample (fixtures/nh753b_brief.json, 3 Critical and 22 Major, all to decide).
 * Run: node --test ui/tests/brief_headline.test.mjs
 */
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import { briefStates, openCriticalMajor } from "../src/features/review/model.js";
import { briefHeadline } from "../src/features/desk/model.js";

const nh = JSON.parse(fs.readFileSync(new URL("./fixtures/nh753b_brief.json", import.meta.url), "utf8"));

test("NH753B as received: 3 Critical and 22 Major are to decide, none accepted", () => {
  const s = briefStates(nh);
  assert.deepEqual([s.to_decide, s.accepted, s.referred, s.total], [{ c: 3, m: 22 }, { c: 0, m: 0 }, { c: 0, m: 0 }, 25]);
  assert.deepEqual(briefHeadline(s), [{ id: "DSK-30t", what: "3 Critical and 22 Major observations" }]);
});

test("accepted, to decide and referred are counted apart; dismissed observations do not stand", () => {
  const obs = nh.map((o, i) => ({ ...o, status: { code: i === 0 ? "accepted" : i === 1 ? "referred" : i === 2 ? "dismissed" : "to_decide" } }));
  const s = briefStates(obs);
  assert.equal(s.total, openCriticalMajor(obs).length);
  assert.equal(s.total, 24);
  const ids = briefHeadline(s).map(c => c.id);
  assert.deepEqual(ids, ["DSK-30t", "DSK-30a", "DSK-30f"]);
  assert.equal(s.accepted.c + s.accepted.m, 1);
});

test("nothing standing, and singular wording", () => {
  assert.deepEqual(briefHeadline(briefStates([])), [{ id: "DSK-30z", what: "" }]);
  const one = briefHeadline(briefStates([{ grade: { gate: "Critical" }, status: { code: "accepted" } }]));
  assert.deepEqual(one, [{ id: "DSK-30a", what: "1 Critical observation" }]);
});
