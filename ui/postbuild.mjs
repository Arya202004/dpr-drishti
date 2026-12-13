// @module   ui/postbuild
// @layer    ui
// @stability stable
// Runs after esbuild (see build.sh). Reads the esbuild metafile and writes, in the output folder:
//   index.html     the template with the content-hashed names of main.js / main.css
//   manifest.json  {main_js, main_css, routes: {"": [...], reviews: [...]}, prefetch: {...}} - the files each first-request route
//                  needs, as URL paths, computed from the real import graph (the server turns them into <link rel="modulepreload">)
//   *.br *.zst *.gz  pre-compressed copies of every text file (brotli 11, zstd 19, gzip 9), served by server/staticfiles.py and Caddy
// Usage: node postbuild.mjs <outdir>
import fs from "node:fs";
import path from "node:path";
import zlib from "node:zlib";

const out = path.resolve(process.argv[2] || "dist");
const meta = JSON.parse(fs.readFileSync(path.join(out, ".meta.json"), "utf8"));
const rel = p => path.relative(out, path.resolve(p)).split(path.sep).join("/");
const outputs = Object.fromEntries(Object.entries(meta.outputs).map(([k, v]) => [rel(k), v]));

const entry = Object.entries(outputs).find(([, v]) => v.entryPoint && v.entryPoint.endsWith("src/main.jsx"));
if (!entry) throw new Error("main entry not found in the metafile");
const [mainJs, mainMeta] = entry;
const mainCss = rel(mainMeta.cssBundle);

/** Files a chunk needs before it can run: itself and everything it imports statically, in dependency order. */
function closure(file, seen = new Set()) {
  if (seen.has(file)) return seen;
  seen.add(file);
  for (const i of (outputs[file] || {}).imports || []) if (i.kind === "import-statement" && !i.external) closure(rel(i.path), seen);
  return seen;
}
const byEntry = suffix => Object.entries(outputs).filter(([, v]) => v.entryPoint && v.entryPoint.endsWith(suffix)).map(([k]) => k);
const url = f => "/" + f;
const set = (...suffixes) => {
  const all = new Set();
  for (const s of suffixes) for (const f of byEntry(s)) closure(f, all);
  for (const f of closure(mainJs)) all.delete(f);
  return [...all].map(url);
};

const manifest = {
  main_js: url(mainJs),
  main_css: url(mainCss),
  main_imports: [...closure(mainJs)].filter(f => f !== mainJs).map(url),
  // chunks each first-request route needs to be usable (the page, plus the tab it opens on)
  routes: {
    "": set("src/pages/SignIn.jsx"),
    reviews: set("src/pages/Review.jsx", "src/features/review/Overview.jsx", "src/features/evaluator/EvaluatorBar.jsx"),
  },
  // chunks worth fetching at low priority once the entry screen is up: what the one primary click opens
  prefetch: { "": set("src/pages/Review.jsx", "src/features/review/Overview.jsx", "src/features/evaluator/EvaluatorBar.jsx") },
};
fs.writeFileSync(path.join(out, "manifest.json"), JSON.stringify(manifest));

let html = fs.readFileSync(path.join(out, "index.html"), "utf8");
html = html.replace('href="/main.css"', `href="${manifest.main_css}"`).replace('src="/main.js"', `src="${manifest.main_js}"`);
if (html.includes('"/main.')) throw new Error("index.html still names an unhashed main file");
fs.writeFileSync(path.join(out, "index.html"), html);
fs.rmSync(path.join(out, ".meta.json"));

// pre-compressed copies of every text file
const TEXT = new Set([".js", ".css", ".svg", ".html", ".json", ".webmanifest"]);
let n = 0, raw = 0, br = 0;
(function walk(d) {
  for (const e of fs.readdirSync(d, { withFileTypes: true })) {
    const p = path.join(d, e.name);
    if (e.isDirectory()) { walk(p); continue; }
    if (!TEXT.has(path.extname(e.name)) || /\.(br|gz|zst)$/.test(e.name)) continue;
    const buf = fs.readFileSync(p);
    if (buf.length < 1024) continue;
    const b = zlib.brotliCompressSync(buf, { params: { [zlib.constants.BROTLI_PARAM_QUALITY]: 11, [zlib.constants.BROTLI_PARAM_SIZE_HINT]: buf.length } });
    fs.writeFileSync(p + ".br", b);
    fs.writeFileSync(p + ".gz", zlib.gzipSync(buf, { level: 9 }));
    if (zlib.zstdCompressSync) fs.writeFileSync(p + ".zst", zlib.zstdCompressSync(buf, { params: { [zlib.constants.ZSTD_c_compressionLevel]: 19 } }));
    n++; raw += buf.length; br += b.length;
  }
})(out);
console.log(`postbuild: ${n} files compressed, ${(raw / 1024).toFixed(0)} KB -> ${(br / 1024).toFixed(0)} KB brotli; main ${mainJs}`);
