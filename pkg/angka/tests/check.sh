#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Exercise the installed CLI path and its output safety checks.
set -euo pipefail
root="$(cd "$(dirname "$0")/../../.." && pwd)"
bin="${BSCORE:-$root/app/bscore/bscore}"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
for file in "$root"/pkg/angka/tests/*.angka; do
    name="$(basename "$file" .angka)"
    "$bin" -o "$tmp/$name.angka" "$file"
    cmp "$file" "$tmp/$name.angka"
    "$bin" --lyrics-check "$file" > "$tmp/before"
    "$bin" -o "$tmp/$name.mscz" "$file"
    "$bin" --lyrics-check "$tmp/$name.mscz" > "$tmp/after"
    cmp "$tmp/before" "$tmp/after"
    "$bin" -o "$tmp/$name-read.angka" "$tmp/$name.mscz"
    cmp "$file" "$tmp/$name-read.angka"
    for ext in pdf png musicxml; do
        "$bin" -T 30 -r 150 -o "$tmp/$name.$ext" "$file"
    done
    for output in "$tmp/$name-1.png" "$tmp/$name.pdf" "$tmp/$name.musicxml"; do test -s "$output"; done
    echo "$name passed"
done
printf 'do = c\n4 ketuk\n| 1 2 3 4 |\nw1: Pa-gi\n' > "$tmp/bad.angka"
status=0
"$bin" --lyrics-check "$tmp/bad.angka" 2>"$tmp/diagnostic" || status=$?
test "$status" -eq 1
grep -q 'bad.angka:4:5:.*bar 1, verse 1.*4 sung notes.*2 slots' "$tmp/diagnostic"

# A marking outside the transcription format must survive in the native
# score. Do not overwrite a transcription with a lossy approximation.
"$bin" -o "$tmp/original.mscx" "$root/pkg/angka/tests/pagi.angka"
sed 's|<voice>|<voice><StaffText><text>Dolce</text></StaffText>|' "$tmp/original.mscx" > "$tmp/marked.mscx"
grep -q Dolce "$tmp/marked.mscx"
"$bin" -o "$tmp/marked.mscz" "$tmp/marked.mscx"
cp "$root/pkg/angka/tests/senja.angka" "$tmp/keep.angka"
if "$bin" -o "$tmp/keep.angka" "$tmp/marked.mscz" 2>"$tmp/diagnostic"; then exit 1; fi
cmp "$root/pkg/angka/tests/senja.angka" "$tmp/keep.angka"
