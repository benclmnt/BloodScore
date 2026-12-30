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
# Include the transcription exercises in the same MuseScore batch.
exercises="$ROOT/pkg/angka/tests"
for name in melisma pulang ayun danau ombak; do
    for ext in mscx musicxml; do
        "$BSCORE" -F -t -o "$name.$ext" "$exercises/$name.angka"
        mkdir "$name-$ext"
        printf ',{"in":"%s.%s","out":"%s-%s/score.mscx"}' "$name" "$ext" "$name" "$ext" >> jobs.json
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

# MuseScore keeps every hold in MSCX. Its MusicXML reader only starts
# an extender at a single or final syllable. Compare every attack in
# both verses, including blanks and the hold at the end of "hati".
"$BSCORE" --lyrics "$exercises/melisma.angka" > expected
"$BSCORE" --lyrics melisma-mscx/score.mscx > actual
cmp expected actual
sed 's/_/*/g;s/ti \*/ti _/' expected > expected-xml
"$BSCORE" --lyrics melisma-musicxml/score.mscx > actual-xml
cmp expected-xml actual-xml
echo "melisma passed"

# The 1/8 pickup and 5/8 ending are at the outer edges in Ayun,
# adjacent across the refrain in Danau. Check the position of every
# bar as well as the words, so a padding rest cannot go unnoticed.
timing() {
    "$BSCORE" -o times.mpos "$1"
    awk -F'"' '/<event elid=/ { print $4; n++ } END { exit !n }' times.mpos
}
for name in ayun danau; do
    "$BSCORE" --lyrics "$exercises/$name.angka" > expected
    timing "$exercises/$name.angka" > expected-times
    for src in "$name-mscx/score.mscx" "$name-musicxml/score.mscx"; do
        grep -Fq '<Measure len="1/8"' "$src"
        grep -Fq '<Measure len="5/8"' "$src"
        "$BSCORE" --lyrics "$src" > actual
        cmp expected actual
        timing "$src" > actual-times
        cmp expected-times actual-times
    done
    echo "$name pickup passed"
done

# Keep 6/8 distinct from 3/4 even though the two bars last equally long.
"$BSCORE" --lyrics "$exercises/ombak.angka" > expected
timing "$exercises/ombak.angka" > expected-times
for src in ombak-{mscx,musicxml}/score.mscx; do
    grep -Fq '<sigN>6</sigN>' "$src"
    grep -Fq '<sigD>8</sigD>' "$src"
    "$BSCORE" --lyrics "$src" > actual
    cmp expected actual
    timing "$src" > actual-times
    cmp expected-times actual-times
done
echo "ombak 6/8 passed"

# The native return retains its playback route. The MusicXML reader
# may import translated words as plain text. Check both printed signs.
for src in pulang-{mscx,musicxml}/score.mscx; do
    grep -Fq '<text>Selesai</text>' "$src"
    grep -Fq '<text>Refrain</text>' "$src"
done
grep -Fq '<label>fine</label>' pulang-mscx/score.mscx
grep -Fq '<jumpTo>start</jumpTo>' pulang-mscx/score.mscx
grep -Fq '<playUntil>fine</playUntil>' pulang-mscx/score.mscx
echo "printed returns passed"

# changes has two later keys and two later meters. A combined heading
# adds two paths on the key, a lone sign adds one on its own element.
for signs in both key meter neither; do
    case "$signs" in
        both)    keys=4; meters=2 ;;
        key)     keys=3; meters=2 ;;
        meter)   keys=2; meters=3 ;;
        neither) keys=2; meters=2 ;;
    esac
    awk -v signs="$signs" '
        !seen && /<KeySig>/ {
            if (signs=="meter" || signs=="neither") sub(/<KeySig>/,"<KeySig><visible>0</visible>")
            if (signs=="key" || signs=="neither") sub(/<TimeSig>/,"<TimeSig><visible>0</visible>")
            seen=1
        }
        { print }
    ' "$scores/changes.mscx" > "$signs.mscx"
    "$BSCORE" -F -t -T 14 -r 180 -o "$signs.svg" "$signs.mscx"
    test "$(grep -c 'class="KeySig"' "$signs-1.svg")" -eq "$keys"
    test "$(grep -c 'class="TimeSig"' "$signs-1.svg")" -eq "$meters"
done
echo "heading visibility passed"
