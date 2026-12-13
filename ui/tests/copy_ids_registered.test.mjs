/**
 * @module   ui/tests/copy_ids_registered
 * @layer    ui
 * @stability stable
 *
 * Guard against raw copy-deck ids on screen (G2-B1): every `t("XXX-nn")` in a source file must be defined by a strings
 * table that the file itself imports (directly or through the modules it imports) or by app/i18n. A screen that uses
 * ids whose table is only loaded by another page prints "OVR-72" instead of words. The browser checks repeat this on
 * the rendered text of every screen (no visible text matches /\b[A-Z]{3}-\d/).
 * Run: node --test ui/tests/copy_ids_registered.test.mjs
 */
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";

const root = new URL("../src/", import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, "$1");
const files = d => fs.readdirSync(d, { withFileTypes: true }).flatMap(e => (e.isDirectory() ? (e.name === "vendor" ? [] : files(path.join(d, e.name))) : /\.(jsx?|mjs)$/.test(e.name) ? [path.join(d, e.name)] : []));
const all = files(root);
const text = new Map(all.map(f => [f, fs.readFileSync(f, "utf8")]));
const ID = /["'`]([A-Z]{2,4}-[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*)["'`]\s*:/g;
const defined = f => new Set([...text.get(f).matchAll(ID)].map(m => m[1]));
const used = f => new Set([...text.get(f).matchAll(/\bt\(\s*["']([A-Z]{2,4}-[A-Za-z0-9-]+)["']/g)].map(m => m[1]));

/** Relative imports of a file that resolve to a source file (`lazy` adds `import("...")` chunks). */
function imports(f, lazy) {
  const out = [];
  const re = lazy ? /(?:from\s+|import\s*\(?\s*)["'](\.[^"']*)["']/g : /(?:from\s+|import\s+)["'](\.[^"']*)["']/g;
  for (const m of text.get(f).matchAll(re)) {
    const base = path.resolve(path.dirname(f), m[1]);
    const hit = [base, `${base}.js`, `${base}.jsx`, path.join(base, "index.js"), path.join(base, "index.jsx")].find(p => text.has(p));
    if (hit) out.push(hit);
  }
  return out;
}

/** Files reachable from `f` by imports. */
function reach(f, lazy, seen = new Set()) {
  if (!seen.has(f)) {
    seen.add(f);
    imports(f, lazy).forEach(g => reach(g, lazy, seen));
  }
  return seen;
}

test("every copy id a screen uses is registered by the shell or by a module that screen loads", () => {
  const shell = reach(path.join(root, "main.jsx"), false);
  const bad = [];
  for (const page of all.filter(f => path.relative(root, f).startsWith("pages" + path.sep))) {
    const set = new Set([...shell, ...reach(page, true)]);
    const have = new Set([...set].flatMap(f => [...defined(f)]));
    for (const f of set) {
      const missing = [...used(f)].filter(i => !have.has(i));
      if (missing.length) bad.push(`${path.basename(page)} -> ${path.relative(root, f)}: ${missing.join(", ")}`);
    }
  }
  assert.deepEqual(bad, []);
});
