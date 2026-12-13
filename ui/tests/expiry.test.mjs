/**
 * @module   ui/tests/expiry
 * @layer    ui
 * @stability stable
 *
 * Unit tests of app/expiry.js. Run: node --test ui/tests/expiry.test.mjs
 */
import test from "node:test";
import assert from "node:assert/strict";
import { expiryOf, isEnding, minutesLeft } from "../src/app/expiry.js";

const tok = exp => `${Buffer.from(JSON.stringify({ sub: "x", exp })).toString("base64url")}.sig`;

test("reads exp from a token and rejects garbage", () => {
  assert.equal(expiryOf(tok(1800000000)), 1800000000);
  assert.equal(expiryOf("nonsense"), null);
  assert.equal(expiryOf(""), null);
});

test("warns only in the last ten minutes and not after the end", () => {
  const exp = 10000;
  assert.equal(isEnding(exp, (exp - 11 * 60) * 1000), false);
  assert.equal(isEnding(exp, (exp - 9 * 60) * 1000), true);
  assert.equal(isEnding(exp, (exp + 1) * 1000), false);
  assert.equal(isEnding(null, 0), false);
  assert.equal(minutesLeft(exp, (exp - 90) * 1000), 2);
});
