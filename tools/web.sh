#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Build the studio for browsers: tools/web.sh [OUT]   (default out/web)
# A static folder: any server that sends .wasm as application/wasm will do, e.g. `python3 -m http.server -d out/web`.
set -euo pipefail
. "$(dirname "${BASH_SOURCE[0]}")/env.sh"
out="${1:-$ROOT/out/web}"
if [ -e "$out" ] && [ ! -e "$out/studio.wasm" ]; then echo "web.sh: $out is something else, not replaced" >&2; exit 2; fi
mkdir -p "$(dirname "$out")"
out="$(cd "$(dirname "$out")" && pwd)/$(basename "$out")"
new="$(mktemp -d "$(dirname "$out")/.web.XXXXXX")"
trap 'rm -rf "$new"' EXIT
cd "$ROOT"
blood build web.web_frame --emit cdylib --target wasm32-unknown-unknown -o "$new/studio.wasm"
cp app/web/page/* app/studio/icon.svg "$new/"
mkdir "$new/fonts" "$new/scores"
cp pkg/draw/fonts/*.otf pkg/draw/fonts/*.ttf "$new/fonts/"
cp -R pkg/draw/fonts/licenses "$new/fonts/licenses"
cp -R app/studio/assets "$new/assets"
cp LICENSE NOTICE "$new/"
cp "$REFERENCE/src/demos/goldberg.mscz" "$new/scores/"
# The sound bank in pieces (`PIECE` in app/webparts/player.blood), of which the page gets what it plays.
mkdir "$new/sound"
bank="$REFERENCE/src/share/sound/MS Basic.sf3"
(cd "$new/sound" && split -a 3 -d -b 131072 "$bank" p && printf %s "$(stat -f %z "$bank" 2>/dev/null || stat -c %s "$bank")" > size)
cp "${bank%.sf3}_License.md" "$new/sound/"
# What the app may ask for, by name.
(cd "$new" && find fonts assets -type f | LC_ALL=C sort) > "$new/files.txt"
chmod -R u+w "$new" && chmod 755 "$new"
rm -rf "$out"
mv "$new" "$out"
gzip -9c "$out/studio.wasm" | wc -c | awk '{ printf "studio.wasm: %.1f MB gzipped\n", $1 / 1e6 }'
echo "$out"
