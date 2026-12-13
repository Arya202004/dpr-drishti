// @module   ui/ssr
// @layer    ui
// @stability stable
// Server-side render of the entry screen for the page the server sends (see src/ssr.jsx). Run by build.sh after the bundle:
//   node ssr.mjs <outdir> <boot.json>
// Writes <outdir>/entry.json = {boot_version, html}; server/shell.py inserts `html` only while boot_version is the current
// fingerprint of the boot data (server/boot.py), so a changed catalogue or summary is never shown stale.
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const esbuild = require("esbuild");
const out = path.resolve(process.argv[2] || "dist");
const bootFile = path.resolve(process.argv[3]);
const tmp = path.join(os.tmpdir(), `drishti-ssr-${process.pid}.cjs`);

const shims = `
const __fs = require("fs");
const __boot = __fs.readFileSync(${JSON.stringify(bootFile)}, "utf8");
const __noop = () => {};
globalThis.window = globalThis;
globalThis.location = { hash: "", pathname: "/", search: "", href: "/", origin: "" };
globalThis.history = { replaceState: __noop, pushState: __noop };
globalThis.localStorage = { getItem: () => null, setItem: __noop, removeItem: __noop };
globalThis.addEventListener = __noop;
globalThis.removeEventListener = __noop;
globalThis.matchMedia = undefined;
globalThis.document = { cookie: "", title: "", documentElement: { lang: "en", style: { setProperty: __noop } }, addEventListener: __noop, removeEventListener: __noop,
  getElementById: id => (id === "boot" ? { textContent: __boot } : null), querySelector: () => null, querySelectorAll: () => [] };
`;

await esbuild.build({
  entryPoints: [path.resolve("src/ssr.jsx")], bundle: true, platform: "node", format: "cjs", outfile: tmp, jsx: "automatic", loader: { ".js": "jsx", ".css": "empty" },
  nodePaths: (process.env.NODE_PATH || "").split(path.delimiter).filter(Boolean), define: { "process.env.NODE_ENV": '"production"' }, banner: { js: shims }, logLevel: "warning", target: "node18",
});
const { render } = require(tmp);
const html = render();
fs.rmSync(tmp, { force: true });
const version = fs.readFileSync(bootFile + ".version", "utf8").trim();
fs.writeFileSync(path.join(out, "entry.json"), JSON.stringify({ boot_version: version, html }));
console.log(`ssr: entry screen ${(html.length / 1024).toFixed(1)} KB, boot ${version}`);
