#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Reapply each exported verse and the full set of unchanged lyric lines.
# Never save into the reference corpus.
set -euo pipefail
root="$(cd "$(dirname "$0")/../../.." && pwd)"
main="$(cd "$(git -C "$root" rev-parse --path-format=absolute --git-common-dir)/.." && pwd)"
src="${REFERENCE:-$main/reference}/src"
bin="${BSCORE:-$root/app/bscore/bscore}"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
if [ "$#" = 0 ]; then
    set -- "$src"/vtest/scores/lyrics*.msc[xz] "$src"/src/engraving/tests/lyrics_data/*.mscx \
        "$src"/src/importexport/musicxml/tests/data/*Lyric*.xml
fi
files=0
verses=0
for file; do
    "$bin" --lyrics "$file" > "$tmp/all"
    if ! test -s "$tmp/all"; then continue; fi
    out="$tmp/copy.${file##*.}"
    "$bin" --set-lyrics 1 "$tmp/all" -o "$out" "$file"
    cmp "$file" "$out"
    files=$((files + 1))
    for n in $(sed -n 's/^w\([0-9]*\):.*/\1/p' "$tmp/all" | sort -un); do
        "$bin" --lyrics --verse "$n" "$file" > "$tmp/verse"
        "$bin" --set-lyrics "$n" "$tmp/verse" -o "$out" "$file"
        cmp "$file" "$out"
        verses=$((verses + 1))
    done
done
test "$verses" -gt 0
echo "$verses verses from $files scores round-tripped byte for byte"
