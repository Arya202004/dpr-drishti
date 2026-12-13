/**
 * @module   ui/tests/entry
 * @layer    ui
 * @stability stable
 *
 * Unit tests of pages/entry.js (the entry screen's address mapping, landing and default name) and of adoptHandoff in
 * app/api.js (the session `GET /evaluate` hands over in the URL fragment). Run: node --test ui/tests/entry.test.mjs
 */
import test from "node:test";
import assert from "node:assert/strict";
import { appPath, defaultName, landing, levelKey, levelOf, sampleName } from "../src/pages/entry.js";

test("an /evaluate address maps to the same path the server redirects to", () => {
  assert.equal(appPath("/evaluate", "abc"), "/reviews/abc/overview");
  assert.equal(appPath("/evaluate/overview", "abc"), "/reviews/abc/overview");
  assert.equal(appPath("/evaluate/observations/F-02?src=r_0011", "abc"), "/reviews/abc/observations/F-02?src=r_0011");
  assert.equal(appPath("/evaluate/observations/F-02", "abc"), "/reviews/abc/observations/F-02");
  assert.equal(appPath("/evaluate/corridor?ch=119700", "abc"), "/reviews/abc/corridor?view=map&ch=119700");
  assert.equal(appPath("/evaluate/corridor?ch=x", "abc"), "/reviews/abc/corridor?view=map");
  for (const tab of ["register", "history", "decision", "documents"]) assert.equal(appPath(`/evaluate/${tab}`, "abc"), `/reviews/abc/${tab}`);
  assert.equal(appPath("/evaluate/unknown-thing", "abc"), "/reviews/abc/overview");
  assert.equal(appPath("/evaluate?as=ro", "abc"), "/reviews/abc/overview");
});

test("a level has one ?as= key and back", () => {
  assert.deepEqual([1, 2, 3, 4, 5].map(levelKey), ["pd", "ro", "hq", "appraisal", null]);
  assert.equal(levelOf("/evaluate?as=hq"), 3);
  assert.equal(levelOf("/evaluate"), null);
  assert.equal(levelOf("/evaluate?as=bad"), null);
});

test("a role sign-in opens the role's own copy, else the home route", () => {
  assert.equal(landing({ sample: { review_id: "r1" } }), "/reviews/r1/overview");
  assert.equal(landing({ sample: { review_id: null } }), "/");
  assert.equal(landing({}), "/");
});

test("the name recorded when none is given, and the short sample name", () => {
  assert.equal(defaultName("Regional Officer"), "Regional Officer (demonstration)");
  assert.equal(sampleName("NH-753B Sagbara-Netrang - Draft DPR R1"), "NH-753B Sagbara-Netrang");
  assert.equal(sampleName(""), "");
});

test("a session handed over in the URL fragment is stored and removed from the address bar", async () => {
  const store = new Map();
  let replaced = null;
  globalThis.localStorage = { getItem: k => store.get(k) ?? null, setItem: (k, v) => store.set(k, v), removeItem: k => store.delete(k) };
  globalThis.document = { cookie: "" };
  globalThis.window = { location: { hash: "", pathname: "/reviews/r1/overview", search: "?view=x" }, history: { replaceState: (...a) => { replaced = a[2]; } } };
  const { adoptHandoff } = await import("../src/app/api.js");
  assert.equal(adoptHandoff(""), false);
  assert.equal(adoptHandoff("#t=tok.en&v=" + "ab".repeat(16)), true);
  assert.equal(store.get("drishti.token"), "tok.en");
  assert.equal(store.get("drishti.visitor"), "ab".repeat(16));
  assert.match(document.cookie, /drishti_visitor=abab/);
  assert.equal(replaced, "/reviews/r1/overview?view=x");
  assert.equal(adoptHandoff("#t=x&v=not-hex"), true);  // a bad visitor id is ignored, the token is kept
  assert.equal(store.get("drishti.visitor"), "ab".repeat(16));
});
