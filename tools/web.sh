#!/usr/bin/env bash
# Build the studio for browsers: tools/web.sh [OUT]   (default out/web)
# A static folder: any server that sends .wasm as application/wasm will do, e.g. `python3 -m http.server -d out/web`.
# Needs Blood 0.0.23 or later (`BLOOD=...` names one): 0.0.19 has no tasks on wasm (anomalyco/blood#1018).
set -euo pipefail
. "$(dirname "${BASH_SOURCE[0]}")/env.sh"
BLOOD="${BLOOD:-blood}"
out="${1:-$ROOT/out/web}"
if [ -e "$out" ] && [ ! -e "$out/studio.wasm" ]; then echo "web.sh: $out is something else, not replaced" >&2; exit 2; fi
mkdir -p "$(dirname "$out")"
out="$(cd "$(dirname "$out")" && pwd)/$(basename "$out")"
new="$(mktemp -d "$(dirname "$out")/.web.XXXXXX")"
trap 'rm -rf "$new"' EXIT
cd "$ROOT"
"$BLOOD" build web.web_frame --emit cdylib --target wasm32-unknown-unknown -o "$new/studio.wasm"
cp app/web/page/* app/studio/icon.svg "$new/"
mkdir "$new/fonts" "$new/scores"
cp pkg/draw/fonts/*.otf pkg/draw/fonts/*.ttf "$new/fonts/"
cp -R pkg/draw/fonts/licenses "$new/fonts/licenses"
cp -R app/studio/assets "$new/assets"
cp LICENSE NOTICE "$new/"
cp "$REFERENCE/src/demos/goldberg.mscz" "$new/scores/"
# What the app may ask for, by name.
(cd "$new" && find fonts assets -type f | LC_ALL=C sort) > "$new/files.txt"
chmod -R u+w "$new" && chmod 755 "$new"
rm -rf "$out"
mv "$new" "$out"
gzip -9c "$out/studio.wasm" | wc -c | awk '{ printf "studio.wasm: %.1f MB gzipped\n", $1 / 1e6 }'
echo "$out"
