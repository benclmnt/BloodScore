#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# From the project root after building bscore. One MuseScore process for all cases.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../../../.." && pwd)"
MAIN="$(cd "$(git -C "$ROOT" rev-parse --path-format=absolute --git-common-dir)/.." && pwd)"
MSCORE="${MSCORE:-${REFERENCE:-$MAIN/reference}/MuseScore 4.app/Contents/MacOS/mscore}"
BSCORE="${BSCORE:-$ROOT/app/bscore/bscore}"
export QT_HASH_SEED=0
scores="$ROOT/pkg/layout/tests/numbered"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
cd "$tmp"
printf '[' > jobs.json
sep=""
for score in "$scores"/*.mscx; do
    name="$(basename "$score" .mscx)"
    "$BSCORE" -F -t -o "$name.mscx" "$score"
    grep -q 'bloodscoreNumbered=' "$name.mscx"
    sed -E 's/ bloodscore(Numbered|Minor)="[^"]*"//g' "$name.mscx" > "$name-plain.mscx"
    for base in "$name" "$name-plain"; do
        mkdir "$base-resaved"
        printf '%s{"in":"%s.mscx","out":"%s-resaved/score.mscx"}' "$sep" "$base" "$base" >> jobs.json
        sep=,
    done
done
printf ']\n' >> jobs.json
"$MSCORE" -F -t -j jobs.json
for score in "$scores"/*.mscx; do
    name="$(basename "$score" .mscx)"
    # Read both re-saves with our importer. Compare all staff data and
    # settings, including notes, links, spanners and lyrics.
    for base in "$name" "$name-plain"; do
        "$BSCORE" -F -t -o "$base-read.mscx" "$base-resaved/score.mscx"
    done
    cmp "$name-read.mscx" "$name-plain-read.mscx"
    "$BSCORE" -F -t -T 14 -r 180 -o "$name.svg" "$score"
    cmp "$name-1.svg" "$scores/$name.svg"
    echo "$name passed"
done
