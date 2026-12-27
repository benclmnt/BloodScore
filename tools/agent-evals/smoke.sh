#!/bin/sh
# SPDX-License-Identifier: MIT
set -eu
cd "$(dirname "$0")/../.."
b=${BSCORE:-app/bscore/bscore}
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
sed -n '/^    title Wind$/,/^    2\.2\.1 /s/^    //p' skills/bloodscore/SKILL.md > "$work/in.bstext"
"$b" check "$work/in.bstext" --json
"$b" -o "$work/song.mscz" "$work/in.bstext"
"$b" --text "$work/song.mscz" > "$work/out.bstext"
cat "$work/out.bstext"
"$b" --diff "$work/in.bstext" "$work/song.mscz"
"$b" --diff "$work/in.bstext" "$work/out.bstext"
"$b" --lyrics-check "$work/song.mscz" > "$work/chart"
grep -q 'w2: Soft' "$work/chart"
"$b" --text "$work/song.mscz" --part 2 --bars 2-2 > "$work/subset"
grep -q '^2\.2\.1 ' "$work/subset"
if grep -q '^1\.' "$work/subset"; then exit 1; fi
"$b" --render "$work/song.mscz" --bars 1-1 -o "$work/bars.png"
test -s "$work/bars.png"
cmd='set bar 1 beat 2 part 1 voice 1 to Eb4 quarter'
"$b" edit "$work/song.mscz" --dry-run "$cmd" > "$work/preview"
"$b" edit "$work/song.mscz" -o "$work/fixed.mscz" "$cmd" > "$work/result"
cmp "$work/preview" "$work/result"
code=0
"$b" --diff "$work/song.mscz" "$work/fixed.mscz" > "$work/diff" || code=$?
test "$code" = 1
grep -q 'Eb4/4' "$work/diff"
"$b" check "$work/fixed.mscz"
printf 'part Alto\n1.1.1 A3/4\n' > "$work/broken.bstext"
cp "$work/song.mscz" "$work/protected.mscz"
if "$b" -o "$work/protected.mscz" "$work/broken.bstext" --json 2>"$work/error"; then exit 1; fi
cmp "$work/song.mscz" "$work/protected.mscz"
grep -q '"line":2' "$work/error"
printf 'X:1\nT:Steps\nM:4/4\nL:1/4\nK:C\nCDEF|G2z2|]\nw: On we go now | home\n' > "$work/in.abc"
"$b" --text "$work/in.abc" > "$work/abc"
grep -q '2.1.1 G4/2 R/2' "$work/abc"
HOME="$work" sh skills/install.sh
HOME="$work" sh skills/install.sh
test -f "$work/.claude/skills/bloodscore/SKILL.md"
test -f "$work/.agents/skills/bloodscore-transcribe/SKILL.md"
