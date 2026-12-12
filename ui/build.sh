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
cd "$(dirname "$0")" || exit 1
NODE_PATH=${NODE_PATH:-/opt/npm-tools/node_modules}
ESBUILD=${ESBUILD:-$NODE_PATH/.bin/esbuild}
export NODE_PATH
rm -rf dist && mkdir -p dist
"$ESBUILD" src/main.jsx --bundle --splitting --format=esm --minify --jsx=automatic --loader:.js=jsx \
  --entry-names=main --chunk-names=chunks/[name]-[hash] --define:process.env.NODE_ENV='"production"' \
  --target=es2020 --outdir=dist --log-level=warning || exit 1
cp src/index.html src/theme-boot.js src/favicon.svg src/favicon-32.png src/icon-192.png src/logo.png dist/
[ -d src/vendor ] && cp -r src/vendor dist/vendor
[ -n "$VENDOR_DIR" ] && [ -d "$VENDOR_DIR" ] && mkdir -p dist/vendor && cp -r "$VENDOR_DIR"/. dist/vendor/
echo "built: $(du -sk dist | cut -f1) KB, $(ls dist/chunks 2>/dev/null | wc -l) chunks"
