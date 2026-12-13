/**
 * @module   ui/tests/no_legacy_routes
 * @layer    ui
 * @stability stable
 *
 * Guard: no UI code calls the legacy unauthenticated page route (POST /api/page); page images come from
 * app/pageImage (GET /api/v2/reviews/<rid>/pages/...). The one remaining legacy route, /api/page/view (cells, slides,
 * KMZ placemarks; no v2 equivalent yet), is allowed in app/components/SourceRef.jsx only.
 * Run: node --test ui/tests/no_legacy_routes.test.mjs
 */
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";

const root = new URL("../src/", import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, "$1");
const files = d => fs.readdirSync(d, { withFileTypes: true }).flatMap(e => (e.isDirectory() ? (e.name === "vendor" ? [] : files(path.join(d, e.name))) : /\.(jsx?|mjs)$/.test(e.name) ? [path.join(d, e.name)] : []));

test("no source file calls POST /api/page", () => {
  const bad = files(root).filter(f => /["'`]\/api\/page["'`]/.test(fs.readFileSync(f, "utf8")));
  assert.deepEqual(bad, []);
});

test("/api/page/view is used by SourceRef only", () => {
  const users = files(root).filter(f => fs.readFileSync(f, "utf8").includes("/api/page/view")).map(f => path.basename(f));
  assert.deepEqual(users, ["SourceRef.jsx"]);
});
