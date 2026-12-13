#!/bin/sh
# @module   ui/build
# @layer    ui
# @stability stable
# Bundles the UI into ui/dist with esbuild: ESM + code splitting (each page and heavy feature is its own
# chunk, loaded on demand), minified, CSS extracted. Test harnesses are not part of the tree.
#
# Env: NODE_PATH  node_modules holding react, react-dom, react-icons (default /opt/npm-tools/node_modules)
#      ESBUILD    esbuild binary (default $NODE_PATH/.bin/esbuild)
#      VENDOR_DIR optional dir of pre-built vendor assets (leaflet css/js, textures) copied to dist/vendor
#      OUT_DIR    output folder (default dist), for a build that must not replace the committed one
cd "$(dirname "$0")" || exit 1
NODE_PATH=${NODE_PATH:-/opt/npm-tools/node_modules}
ESBUILD=${ESBUILD:-$NODE_PATH/.bin/esbuild}
export NODE_PATH
OUT=${OUT_DIR:-dist}
rm -rf "$OUT" && mkdir -p "$OUT" && OUT=$(cd "$OUT" && pwd)
"$ESBUILD" src/main.jsx --bundle --splitting --format=esm --minify --jsx=automatic --loader:.js=jsx \
  --entry-names=main-[hash] --chunk-names=chunks/[name]-[hash] --define:process.env.NODE_ENV='"production"' \
  --target=es2020 --outdir="$OUT" --metafile="$OUT/.meta.json" --log-level=warning || exit 1
cp src/index.html src/favicon.svg src/icon.svg src/site.webmanifest "$OUT/"
# brand icons (favicons, apple-touch-icon, app icons, maskable icon, link-preview image): unhashed, served with the daily revalidation rule
cp src/brand/*.png "$OUT/"
[ -d src/vendor ] && cp -r src/vendor "$OUT/vendor"
[ -n "$VENDOR_DIR" ] && [ -d "$VENDOR_DIR" ] && mkdir -p "$OUT/vendor" && cp -r "$VENDOR_DIR"/. "$OUT/vendor/"
# server-rendered entry screen (needs python and the repository's server package; skipped with a warning when absent)
BOOT="$OUT/.boot.json"
if (cd .. && python -m server.boot --out "$BOOT" 2>/dev/null) || (cd .. && python3 -m server.boot --out "$BOOT" 2>/dev/null); then
  node ssr.mjs "$OUT" "$BOOT" || exit 1
else
  echo "warning: server.boot failed; the entry screen will not be server-rendered" >&2
fi
rm -f "$OUT/.boot.json" "$OUT/.boot.json.version"
node postbuild.mjs "$OUT" || exit 1
echo "built: $(du -sk "$OUT" | cut -f1) KB, $(ls "$OUT/chunks" 2>/dev/null | grep -c '\.js$') chunks"
