/**
 * @module   ui/tests/keymap
 * @layer    ui
 * @stability stable
 *
 * Unit tests of app/keymap.js (chord resolver and scopes). Run: node --test ui/tests/keymap.test.mjs
 */
import test from "node:test";
import assert from "node:assert/strict";
import { SHORTCUTS, resolveKey, scopeOf, shortcutsFor, isTypingTarget } from "../src/app/keymap.js";

const idle = { pending: null, at: 0 };
const on = { single: true, scope: "reviews" };

test("g then r goes to Reviews, g then s to Standards, g then h to Help", () => {
  for (const [k, path] of [["r", "/reviews"], ["s", "/standards"], ["h", "/help"]]) {
    const a = resolveKey(idle, { key: "g" }, { ...on, now: 100 });
    assert.equal(a.action, null);
    assert.equal(a.state.pending, "g");
    assert.equal(resolveKey(a.state, { key: k }, { ...on, now: 400 }).action, `go:${path}`);
  }
});

test("the chord expires and a wrong second key resets", () => {
  const a = resolveKey(idle, { key: "g" }, { ...on, now: 0 });
  assert.equal(resolveKey(a.state, { key: "r" }, { ...on, now: 5000 }).action, null);
  assert.equal(resolveKey(a.state, { key: "x" }, { ...on, now: 100 }).state.pending, null);
});

test("turning single-key shortcuts off keeps only Ctrl and Alt chords", () => {
  const off = { single: false, scope: "reviews" };
  assert.equal(resolveKey(idle, { key: "?" }, off).action, null);
  assert.equal(resolveKey(idle, { key: "j" }, off).action, null);
  assert.equal(resolveKey(idle, { key: "k", ctrlKey: true }, off).action, "search");
  assert.equal(resolveKey(idle, { key: "L", altKey: true, shiftKey: true }, off).action, "language");
});

test("slash searches everywhere except the Corridor, where it is the chainage field", () => {
  assert.equal(resolveKey(idle, { key: "/" }, { single: true, scope: "review" }).action, "search");
  assert.equal(resolveKey(idle, { key: "/" }, { single: true, scope: "corridor" }).action, null);
});

test("J and K move the list only on the reviews desk; digits switch review tabs", () => {
  assert.equal(resolveKey(idle, { key: "j" }, on).action, "next-row");
  assert.equal(resolveKey(idle, { key: "k" }, on).action, "prev-row");
  assert.equal(resolveKey(idle, { key: "j" }, { single: true, scope: "global" }).action, null);
  assert.equal(resolveKey(idle, { key: "3" }, { single: true, scope: "review" }).action, "tab:3");
  assert.equal(resolveKey(idle, { key: "3" }, { single: true, scope: "reviews" }).action, null);
});

test("scopeOf maps routes and shortcutsFor adds the global ones", () => {
  assert.equal(scopeOf({ name: "reviews", params: {} }), "reviews");
  assert.equal(scopeOf({ name: "review", params: { tab: "corridor" } }), "corridor");
  assert.equal(scopeOf({ name: "review", params: { tab: "decision" } }), "decision");
  assert.equal(scopeOf({ name: "help", params: {} }), "global");
  const ids = shortcutsFor("corridor").map(s => s.id);
  assert.ok(ids.includes("KEY-01") && ids.includes("KEY-20") && !ids.includes("KEY-16"));
  assert.equal(new Set(SHORTCUTS.map(s => s.id)).size, SHORTCUTS.length);
});

test("typing targets", () => {
  assert.equal(isTypingTarget({ tagName: "INPUT" }), true);
  assert.equal(isTypingTarget({ tagName: "DIV", isContentEditable: true }), true);
  assert.equal(isTypingTarget({ tagName: "BUTTON" }), false);
  assert.equal(isTypingTarget(null), false);
});
