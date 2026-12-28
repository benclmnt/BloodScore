#!/bin/sh
# SPDX-License-Identifier: MIT
set -eu
cd "$(dirname "$0")/../.."
b=${BSCORE:-app/bscore/bscore}
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
sh skills/commands.sh "$work/commands.md"
cmp skills/bloodscore/commands.md "$work/commands.md"
sed -n '/^    title Wind$/,/^    2\.2\.1 /s/^    //p' skills/bloodscore/SKILL.md > "$work/in.bstext"
"$b" check "$work/in.bstext" --json
"$b" -o "$work/song.mscz" "$work/in.bstext"
"$b" --text "$work/song.mscz" > "$work/out.bstext"
cat "$work/out.bstext"
"$b" --diff "$work/in.bstext" "$work/song.mscz"
"$b" --diff "$work/in.bstext" "$work/out.bstext"
"$b" --lyrics-check "$work/song.mscz" > "$work/chart"
grep -q '2  Soft' "$work/chart"
"$b" --text "$work/song.mscz" --part 2 --bars 2-2 > "$work/subset"
grep -q '^2\.2\.1 ' "$work/subset"
if grep -q '^1\.' "$work/subset"; then exit 1; fi
"$b" --render "$work/song.mscz" --bars 1-1 -o "$work/bars.png"
test -s "$work/bars.png"
# Without --bars the crop covers the whole score. A wrong output type says so.
"$b" --render "$work/song.mscz" -o "$work/whole.png"
test -s "$work/whole.png"
if "$b" --render "$work/song.mscz" --json -o "$work/whole.pdf" 2>"$work/type"; then exit 1; fi
grep -q 'ending in .png' "$work/type"
test ! -e "$work/whole.pdf"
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
# No partial write or partial diff when a later command hits a rest.
code=0
"$b" edit "$work/in.bstext" -o "$work/protected.mscz" --json "$cmd" \
    'set bar 2 beat 4 voice 1 to A4 quarter' >"$work/partial" 2>"$work/refusal" || code=$?
test "$code" = 25
test ! -s "$work/partial"
test "$(wc -l < "$work/refusal")" -eq 1
grep -q 'in.bstext","line":11,"column":18.*bar 2, beat 4, voice 1: found R/4 (a rest)' "$work/refusal"
cmp "$work/song.mscz" "$work/protected.mscz"
code=0
"$b" edit "$work/song.mscz" --dry-run 'set bar 1 beat 4 voice 1 to A4 half' 2>"$work/refusal" || code=$?
test "$code" = 25
test "$(wc -l < "$work/refusal")" -eq 1
grep -q 'song.mscz.*beat 4, voice 1: found E4/2 starting on beat 3' "$work/refusal"
if "$b" -o "$work/protected.mscz" "$work/broken.bstext" --json 2>"$work/error"; then exit 1; fi
cmp "$work/song.mscz" "$work/protected.mscz"
test "$(wc -l < "$work/error")" -eq 1
grep -q '"line":2' "$work/error"
# A fatal source diagnostic replaces the generic load error. Reads
# without a source diagnostic must still fail with a JSON error.
printf 'tempo 120.00001\npart Alto\n1.1.1 C4/1\n' > "$work/precision.bstext"
printf 'M:6/8\nL:1/4\nK:F\nA/ B !\n' > "$work/token.abc"
printf '<score-partwise>\n  <part-list></part>\n</score-partwise>\n' > "$work/tag.musicxml"
printf 'broken' > "$work/unreadable.mscz"
for input in precision.bstext token.abc tag.musicxml absent.abc unreadable.mscz; do
    code=0
    "$b" check "$work/$input" --json 2>"$work/$input.err" || code=$?
    test "$code" = 40
    test "$(wc -l < "$work/$input.err")" -eq 1
    grep -q '"severity":"error"' "$work/$input.err"
done
grep -q 'precision.bstext","line":1,"column":1.*bar 1, beat 1.*Use tempo 120 ' "$work/precision.bstext.err"
grep -q 'token.abc","line":4,"column":6.*beat 4.*expected ABC pitch' "$work/token.abc.err"
grep -q 'tag.musicxml","line":2,.*part-list' "$work/tag.musicxml.err"
grep -q 'absent.abc".*no such file' "$work/absent.abc.err"
grep -q 'the score could not be read' "$work/unreadable.mscz.err"
sed 's/120.00001/120/' "$work/precision.bstext" > "$work/rounded.bstext"
"$b" check "$work/rounded.bstext" --json
printf 'X:1\nT:Steps\nM:4/4\nL:1/4\nK:C\nCDEF|G2z2|]\nw: On we go now | home\n' > "$work/in.abc"
"$b" --text "$work/in.abc" > "$work/abc"
grep -q '2.1.1 G4/2 R/2' "$work/abc"
HOME="$work" sh skills/install.sh
HOME="$work" sh skills/install.sh
test -f "$work/.claude/skills/bloodscore/SKILL.md"
test -f "$work/.agents/skills/bloodscore-transcribe/SKILL.md"
printf 'part Alto\n   1.1.1 C4/2 A6/2\n  w1: grüß why??? |\n' > "$work/warnings.bstext"
code=0
"$b" check "$work/warnings.bstext" --json 2>"$work/warnings" || code=$?
test "$code" = 1
grep -q '"line":2,"column":15.*bar 1, beat 3' "$work/warnings"
grep -q '"line":3,"column":12.*verse 1' "$work/warnings"
printf 'L:1/4\nK:G\nF =F F/ F/ G | F2 G2 |]\nw: Up and on we go | back home\n' > "$work/key.abc"
"$b" --text "$work/key.abc" > "$work/key"
grep -q 'F#4/4 F4/4 F4/8 F4/8 G4/4' "$work/key"
grep -q '2.1.1 F#4/2 G4/2' "$work/key"
printf 'part SA\n1.1.1 C4/1\nw1: Win- |\nw2: Blue |\nmeter 3/4\n2.1.1 D4/2 E4/4\nw1: ter rain |\nw2: _ sky |\n' > "$work/words.bstext"
"$b" -o "$work/words.mscz" "$work/words.bstext"
"$b" --diff "$work/words.bstext" "$work/words.mscz"
"$b" --text "$work/words.mscz" --bars 2-2 > "$work/clip"
grep -q 'meter 3/4' "$work/clip"
grep -q 'w2: _ sky |' "$work/clip"
printf 'part SA\npart TB\n1.1.1 C4/1\n  2.1.1 D4/1\n2.2.1 D3/1\n' > "$work/missing.bstext"
if "$b" check "$work/missing.bstext" --json 2>"$work/missing"; then exit 1; fi
grep -q '"line":4,"column":3.*missing row 1.2.1' "$work/missing"
sed '3a\
1.2.1 C3/1
' "$work/missing.bstext" > "$work/complete.bstext"
"$b" check "$work/complete.bstext" --json
printf 'key -1\npart Piano\n1.1.1 A4/4 B#4/4 C5/2\n' > "$work/odd.bstext"
code=0
"$b" check "$work/odd.bstext" --json 2>"$work/odd" || code=$?
test "$code" = 1
grep -q '"line":3,"column":12,"severity":"warning".*beat 2.*accidental' "$work/odd"
sed 's/B#4/Bb4/' "$work/odd.bstext" > "$work/scale.bstext"
"$b" check "$work/scale.bstext" --json
# Compare to the original rows. Both inputs to --diff pass through import.
printf 'part SA\n1.1.1 !p C5/1\n1.1.2 !f G4/1\n' > "$work/voices.bstext"
"$b" check "$work/voices.bstext" --json
"$b" -o "$work/voices.mscz" "$work/voices.bstext"
"$b" --text "$work/voices.mscz" > "$work/voices.txt"
sed -n '/^part /,$p' "$work/voices.txt" > "$work/rows"
cmp "$work/voices.bstext" "$work/rows"
# A shared mark and a separate level on the same beat overlap. Retry
# with one shared mark and verify the later voice-specific change.
printf 'part SA\n1.1.1 !p@instrument C5/2 !f D5/2\n1.1.2 !f E4/2 F4/2\n' > "$work/conflict.bstext"
if "$b" -o "$work/protected.mscz" "$work/conflict.bstext" --json 2>"$work/conflict"; then exit 1; fi
grep -q '"line":3,"column":7.*bar 1, voice 2, beat 1.*keep only the shared mark' "$work/conflict"
cmp "$work/song.mscz" "$work/protected.mscz"
sed '3s/!f //' "$work/conflict.bstext" > "$work/shared.bstext"
"$b" check "$work/shared.bstext" --json
"$b" -o "$work/shared.mscz" "$work/shared.bstext"
"$b" --text "$work/shared.mscz" | sed -n '/^part /,$p' > "$work/shared.txt"
cmp "$work/shared.bstext" "$work/shared.txt"
# Check the original MusicXML before import supplies invisible rests.
attrs='<attributes><divisions>1</divisions><time><beats>4</beats><beat-type>4</beat-type></time></attributes>'
half='<note><pitch><step>D</step><octave>4</octave></pitch><duration>2</duration><type>half</type></note>'
cat > "$work/short.musicxml" <<EOF
<score-partwise><part-list><score-part id="A"/><score-part id="B"/></part-list>
<part id="A"><measure number="1">$attrs
  $half
</measure></part>
<part id="B"><measure number="1">$attrs$half$half</measure></part></score-partwise>
EOF
code=0
"$b" check "$work/short.musicxml" --json 2>"$work/short" || code=$?
test "$code" = 1
grep -q '"line":3,"column":3.*part A, staff 1, bar 1, beat 3.0, voice 1' "$work/short"
sed "3s|$|$half|" "$work/short.musicxml" > "$work/filled.musicxml"
"$b" check "$work/filled.musicxml" --json
# A rest already occupies beat 3. Replace it with a two-note chord.
rest='<note><rest/><duration>2</duration><type>half</type></note>'
cat > "$work/collision.musicxml" <<EOF
<score-partwise><part-list><score-part id="A"/></part-list>
<part id="A"><measure number="1">$attrs$half$rest
<backup><duration>2</duration></backup>
  <note><pitch><step>F</step><octave>4</octave></pitch><duration>2</duration><type>half</type></note>
</measure></part></score-partwise>
EOF
code=0
"$b" check "$work/collision.musicxml" --json 2>"$work/collision" || code=$?
test "$code" = 1
grep -q '"line":4,"column":3.*part A, staff 1, bar 1, beat 3.0, voice 1.*<chord/>' "$work/collision"
# A verified output could still be missing a note dropped at import.
# Refuse before either kind of edit can touch an existing project.
if "$b" edit "$work/collision.musicxml" --dry-run 'transpose bars 1-1 +2' 2>"$work/preview-error"; then exit 1; fi
grep -q 'skipped this note' "$work/preview-error"
if "$b" edit "$work/collision.musicxml" -o "$work/protected.mscz" 'transpose bars 1-1 +2' 2>"$work/edit-error"; then exit 1; fi
grep -q 'skipped this note' "$work/edit-error"
cmp "$work/song.mscz" "$work/protected.mscz"
printf 'w1: Rain |\n' > "$work/line"
if "$b" --set-lyrics 1 "$work/line" --lyric-track 1 -o "$work/protected.mscz" "$work/collision.musicxml" 2>"$work/verse-error"; then exit 1; fi
grep -q 'skipped this note' "$work/verse-error"
cmp "$work/song.mscz" "$work/protected.mscz"
sed "2s|$rest|$half|;3d;4s|<note>|<note><chord/>|" "$work/collision.musicxml" > "$work/chord.musicxml"
"$b" check "$work/chord.musicxml" --json
"$b" -o "$work/chord.mscz" "$work/chord.musicxml"
"$b" --text "$work/chord.mscz" > "$work/chord"
grep -Fxq '1.1.1 D4/2 D4+F4/2' "$work/chord"
# One diagnostic for a gap even when the missing part spans several bars.
cell="<part id=\"A\">$attrs$half$half</part>"
both="<measure number=\"1\">$cell<part id=\"B\">$attrs$half$half</part></measure>"
cat > "$work/gap.musicxml" <<EOF2
<score-timewise><part-list><score-part id="A"/><score-part id="B"/></part-list>$both
  <measure number="2">$cell</measure>
  <measure number="3">$cell</measure>
$both</score-timewise>
EOF2
code=0
"$b" check "$work/gap.musicxml" --json 2>"$work/gap" || code=$?
test "$code" = 1
test "$(wc -l < "$work/gap")" -eq 1
grep -q '"line":2,"column":3,"severity":"error".*part B, bar 2, beat 1.*Restore 2 measures' "$work/gap"
sed "2,3c\\
$both$both
" "$work/gap.musicxml" > "$work/restored.musicxml"
"$b" check "$work/restored.musicxml" --json
# Imports can suppress a second tempo at the same source cursor even
# when the two directions have different offsets.
cat > "$work/tempos.musicxml" <<EOF
<score-partwise><part-list><score-part id="A"/></part-list>
<part id="A"><measure number="1">$attrs
<direction><direction-type><words>Slow</words></direction-type><offset sound="yes">1</offset><sound tempo="90"/></direction>
  <direction><direction-type><words>Slower</words></direction-type><offset sound="yes">2</offset><sound tempo="80.25"/></direction>
$half$half</measure></part></score-partwise>
EOF
code=0
"$b" check "$work/tempos.musicxml" --json 2>"$work/tempo-error" || code=$?
test "$code" = 1
test "$(wc -l < "$work/tempo-error")" -eq 1
grep -q '"line":4,"column":3.*part A, staff 1, bar 1, beat 3.0.*skipped tempo 80.25.*plays 90 BPM.*<forward>' "$work/tempo-error"
if "$b" edit "$work/tempos.musicxml" -o "$work/protected.mscz" 'transpose bars 1-1 +2' 2>"$work/edit-error"; then exit 1; fi
grep -q 'skipped tempo' "$work/edit-error"
cmp "$work/song.mscz" "$work/protected.mscz"
sed "4s|^|$half|;4s|<offset.*</offset>||;5s|$half||" "$work/tempos.musicxml" > "$work/placed.musicxml"
"$b" check "$work/placed.musicxml" --json
"$b" -o "$work/placed.mscz" "$work/placed.musicxml"
"$b" --text "$work/placed.mscz" > "$work/rates"
grep -Fxq 'tempo 90 beat 2' "$work/rates"
grep -Fxq 'tempo 80.25 beat 3' "$work/rates"
# A fermata halves 180 to 90 temporarily. Losing the requested 90 on
# beat 3 would make beat 4 twice as fast, even though beat 3 plays at 90.
fast='<direction><direction-type><words>Fast</words></direction-type><sound tempo="180"/></direction>'
slow='<direction><direction-type><words>Slow</words></direction-type><sound tempo="90"/></direction>'
quarter='<note><pitch><step>D</step><octave>4</octave></pitch><duration>1</duration><type>quarter</type></note>'
held="${quarter%</note>}<notations><fermata/></notations></note>"
cat > "$work/lost.musicxml" <<EOF
<score-partwise><part-list><score-part id="A"/></part-list>
<part id="A"><measure number="1">$attrs$fast
  <direction><direction-type><words>Slow</words></direction-type><offset sound="yes">2</offset><sound tempo="90"/></direction>
$half$held$quarter</measure></part></score-partwise>
EOF
code=0
"$b" check "$work/lost.musicxml" --json 2>"$work/tempo-error" || code=$?
test "$code" = 1
test "$(wc -l < "$work/tempo-error")" -eq 1
grep -q '"line":3,"column":3.*beat 3.0.*skipped tempo 90.*180 BPM.*fermata' "$work/tempo-error"
code=0
"$b" edit "$work/lost.musicxml" -o "$work/protected.mscz" 'transpose bars 1-1 +2' 2>"$work/edit-error" || code=$?
test "$code" = 25
grep -q 'skipped tempo 90.*180 BPM' "$work/edit-error"
cmp "$work/song.mscz" "$work/protected.mscz"
# Place the mark between the notes and repeat it on a second staff.
bar="<measure number=\"1\">$attrs$fast$half$slow$held$quarter</measure>"
cat > "$work/shared.musicxml" <<EOF
<score-partwise><part-list><score-part id="A"/><score-part id="B"/></part-list>
<part id="A">$bar</part><part id="B">$bar</part></score-partwise>
EOF
"$b" check "$work/shared.musicxml" --json
"$b" edit "$work/shared.musicxml" -o "$work/shared.mscz" 'transpose bars 1-1 +2' > "$work/edit"
"$b" --text "$work/shared.mscz" > "$work/rates"
grep -Fxq 'tempo 90 held 45 beat 3' "$work/rates"
grep '^tempo ' "$work/rates" | tail -1 | grep -q '^tempo 90 hidden beat 3\.99'
# No new note starts at either tempo mark. Verify both beats in the
# reopened native file against the original draft.
cat > "$work/held.bstext" <<'EOF'
meter 4/4
key 0
tempo 96
tempo 80 beat 2
tempo 90 beat 3.5
part Violin
1.1.1 C4/1
2.1.1 D4/1
EOF
"$b" -o "$work/held.mscz" "$work/held.bstext"
"$b" --text "$work/held.mscz" > "$work/held.txt"
cmp "$work/held.bstext" "$work/held.txt"
sed '/tempo 80/d;s/beat 3.5/beat 2/' "$work/held.bstext" > "$work/moved.bstext"
code=0
"$b" --diff "$work/held.mscz" "$work/moved.bstext" > "$work/moved" || code=$?
test "$code" = 1
grep -Fxq -- '- bar 1: tempo 90 beat 3.5' "$work/moved"
grep -Fxq -- '+ bar 1: tempo 90 beat 2' "$work/moved"
# A page break needs two separate proofs. A failed request leaves an
# existing proof untouched and returns ranges that each render directly.
cat > "$work/pages.musicxml" <<EOF
<score-partwise><part-list><score-part id="A"/></part-list><part id="A">
<measure number="1">$attrs$half$half</measure>
<measure number="2"><print new-page="yes"/>$half$half</measure></part></score-partwise>
EOF
cp "$work/bars.png" "$work/keep.png"
if "$b" --render "$work/pages.musicxml" --bars 1-2 --json -o "$work/keep.png" 2>"$work/pages"; then exit 1; fi
cmp "$work/bars.png" "$work/keep.png"
test "$(wc -l < "$work/pages")" -eq 1
grep -q '"severity":"error".*page break.*--bars 1-1, --bars 2-2' "$work/pages"
if "$b" --render "$work/pages.musicxml" --json -o "$work/keep.png" 2>"$work/pages"; then exit 1; fi
cmp "$work/bars.png" "$work/keep.png"
grep -q '"severity":"error".*page break.*--bars 1-1, --bars 2-2' "$work/pages"
for range in 1-1 2-2; do
    "$b" --render "$work/pages.musicxml" --bars "$range" -o "$work/$range.png"
    test -s "$work/$range.png"
done
# Select a whole indented example by its notation. Several examples
# can have the same part name.
draft_example() {
    awk -v token="$1" 'BEGIN { RS = "" }
        /^    part / && index($0, token) { print }' docs/agents.md | sed 's/^    //'
}
draft_example '@small(R)' > "$work/cues.bstext"
"$b" check "$work/cues.bstext" --json
"$b" -o "$work/cues.mscz" "$work/cues.bstext"
"$b" --text "$work/cues.mscz" | sed -n '/^part /,$p' > "$work/cues.txt"
cmp "$work/cues.bstext" "$work/cues.txt"
sed 's/@cue(E4)/@cue(G4)/' "$work/cues.bstext" > "$work/bad-cue.bstext"
code=0
"$b" check "$work/bad-cue.bstext" --json 2>"$work/cue-error" || code=$?
test "$code" = 40
grep -q '"line":2,"column":7.*beat 1.*@cue(G4).*@cue(E4)' "$work/cue-error"
draft_example '@velocity(E4,27)' > "$work/velocity.bstext"
"$b" check "$work/velocity.bstext" --json
"$b" -o "$work/velocity.mscz" "$work/velocity.bstext"
"$b" --text "$work/velocity.mscz" | sed -n '/^part /,$p' > "$work/velocity.txt"
cmp "$work/velocity.bstext" "$work/velocity.txt"
sed 's/@velocity(E4,27)/@velocity(E4,0)/' "$work/velocity.bstext" > "$work/bad-velocity.bstext"
code=0
"$b" check "$work/bad-velocity.bstext" --json 2>"$work/velocity-error" || code=$?
test "$code" = 40
grep -q '"line":2,"column":10.*beat 1.*@velocity(E4,0).*1 to 127' "$work/velocity-error"
draft_example '@end-8va' > "$work/octaves.bstext"
"$b" check "$work/octaves.bstext" --json
"$b" -o "$work/octaves.mscz" "$work/octaves.bstext"
"$b" --diff "$work/octaves.bstext" "$work/octaves.mscz"
"$b" --text "$work/octaves.mscz" --bars 1-1 | grep -q 'ottava @8va staff 1 voice 1 from bar 1 beat 3 until bar 2 beat 2'
# The chord on beat 2 only sustains. A fresh E4 on beat 3 takes
# the second syllable and carries it through beat 4.
draft_example 'w1: Hold on |' > "$work/ties.bstext"
"$b" check "$work/ties.bstext" --json
"$b" -o "$work/ties.mscz" "$work/ties.bstext"
"$b" --diff "$work/ties.bstext" "$work/ties.mscz"
sed 's/~(E4) E4/~(E4) F4/' "$work/ties.bstext" > "$work/mismatch.bstext"
code=0
"$b" -o "$work/protected.mscz" "$work/mismatch.bstext" --json 2>"$work/refusal" || code=$?
test "$code" = 40
test "$(wc -l < "$work/refusal")" -eq 1
grep -q 'mismatch.bstext","line":2,.*part 1, bar 1, voice 1, beat 4.*needs E4.*found F4' "$work/refusal"
cmp "$work/song.mscz" "$work/protected.mscz"
# A correction on a repeat has to keep the same printed slots.
printf 'part Voice\n1.1.1 |: C4/4 D4/4 E4/2 :|\nw1: Sun-set now |\n' > "$work/repeat.bstext"
"$b" -o "$work/repeat.mscz" "$work/repeat.bstext"
cp "$work/repeat.mscz" "$work/original.mscz"
printf 'w1: Sun-set * |\n' > "$work/repeat-line"
code=0
"$b" --set-lyrics 1 "$work/repeat-line" --json -o "$work/repeat.mscz" "$work/repeat.mscz" 2>"$work/repeat-error" || code=$?
test "$code" = 1
grep -q 'bar 1, beat 3.*verse 1.*repeats or endings' "$work/repeat-error"
cmp "$work/original.mscz" "$work/repeat.mscz"
"$b" --lyrics --verse 1 "$work/repeat.mscz" | sed 's/now/day/' > "$work/repeat-line"
"$b" --set-lyrics 1 "$work/repeat-line" -o "$work/repeat.mscz" "$work/repeat.mscz"
"$b" --lyrics --verse 1 "$work/repeat.mscz" > "$work/reopened-line"
cmp "$work/repeat-line" "$work/reopened-line"
# Optional clean corpus, one score at a time.
for score do
    "$b" check "$score" --json
done
