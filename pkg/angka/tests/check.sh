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
    if test -f "${file%.angka}.svg"; then
        "$bin" -T 30 -r 200 -o "$tmp/$name.svg" "$file"
        cmp "${file%.angka}.svg" "$tmp/$name-1.svg"
    fi
    echo "$name passed"
done
printf 'do = c\n4 ketuk\n| 1 2 3 4 |\nw1: Pa-gi\n' > "$tmp/bad.angka"
status=0
"$bin" --lyrics-check "$tmp/bad.angka" 2>"$tmp/diagnostic" || status=$?
test "$status" -eq 1
grep -q 'bad.angka:4:5:.*bar 1, verse 1.*4 sung notes.*2 slots' "$tmp/diagnostic"

# A single pass identifies all misaligned rows and cannot publish a
# partial score. The third row has a checkpoint inside a word group.
sed -e 's/Se-nja da-tang/Se-nja/' -e 's/Bu-lan ter-bit/Bu-lan ter-bit kini/' \
    -e 's/La-ngit pun/La-ngit | pun/' "$tmp/senja.angka" > "$tmp/multiple.angka"
status=0
"$bin" --lyrics-check "$tmp/multiple.angka" > "$tmp/chart" 2>"$tmp/diagnostic" || status=$?
test "$status" -eq 1
test ! -s "$tmp/chart"
test "$(grep -c 'multiple.angka:' "$tmp/diagnostic")" -eq 3
grep -q 'multiple.angka:6:5:.*bar 1, verse 1.*4 sung notes.*2 slots' "$tmp/diagnostic"
grep -q 'multiple.angka:7:20:.*bar 1, verse 2.*4 sung notes.*5 slots' "$tmp/diagnostic"
grep -q 'multiple.angka:12:5:.*bar 3, verse 1.*3 sung notes.*2 slots' "$tmp/diagnostic"
cp "$tmp/senja.mscz" "$tmp/keep.mscz"
status=0
"$bin" -o "$tmp/keep.mscz" "$tmp/multiple.angka" 2>"$tmp/diagnostic" || status=$?
test "$status" -eq 40
cmp "$tmp/senja.mscz" "$tmp/keep.mscz"

# Unreadable bars cannot erase later diagnostics or turn the readable
# suffix into an export. The hidden beat could tie into bar 2.
sed -e 's/^| 1 \[23\] 4 |/| ? |/' -e 's/^| 2 .*$/| 2 [3] 2 |/' \
    -e 's/^| 1 \. \. |/| 0 1 . |/' -e 's/^w1: diam$/w1: di-am/' "$tmp/senja.angka" > "$tmp/gaps.angka"
status=0
"$bin" --lyrics-check "$tmp/gaps.angka" > "$tmp/chart" 2>"$tmp/diagnostic" || status=$?
test "$status" -eq 1
test ! -s "$tmp/chart"
test "$(grep -c 'gaps.angka:' "$tmp/diagnostic")" -eq 3
grep -Fq 'gaps.angka:5:3: bar 1: expected' "$tmp/diagnostic"
grep -Fq 'gaps.angka:11:7: bar 3: expected' "$tmp/diagnostic"
grep -Fq 'gaps.angka:15:8: bar 4, verse 1: 1 sung notes, 2 slots' "$tmp/diagnostic"
status=0
"$bin" -o "$tmp/keep.mscz" "$tmp/gaps.angka" 2>"$tmp/diagnostic" || status=$?
test "$status" -eq 40
cmp "$tmp/senja.mscz" "$tmp/keep.mscz"

# A visible last note settles the next attack even after a missing beat.
# A partial reading must never become a score or replace a saved file.
printf 'do = c\n4 ketuk\n| 1 ? [23] 4 |\nw1: da\n| 2 3 4 5 |\nw1: da\n| ? 2 3 4~ |\n| 4^ 2 3 4 |\nw1: da\n' > "$tmp/partial.angka"
status=0
"$bin" --lyrics-check "$tmp/partial.angka" > "$tmp/chart" 2>"$tmp/diagnostic" || status=$?
test "$status" -eq 1
test ! -s "$tmp/chart"
test "$(grep -c 'partial.angka:' "$tmp/diagnostic")" -eq 4
grep -Fq 'partial.angka:3:5: bar 1: expected music at beat 2' "$tmp/diagnostic"
grep -Fq 'partial.angka:6:5: bar 2, verse 1: 4 sung notes, 1 slots' "$tmp/diagnostic"
grep -Fq 'partial.angka:7:3: bar 3: expected music at beat 1' "$tmp/diagnostic"
grep -Fq 'partial.angka:8:3: bar 4: tie from 4 in bar 3 to 4^' "$tmp/diagnostic"
status=0
"$bin" -o "$tmp/keep.mscz" "$tmp/partial.angka" 2>"$tmp/diagnostic" || status=$?
test "$status" -eq 40
cmp "$tmp/senja.mscz" "$tmp/keep.mscz"

# A missing sixteenth leaves the other end of the beat legible. The
# visible tie still reaches bar 2. A rest after a gap settles bar 4.
printf 'do = c\n2 ketuk\n| 1 [3[?2~]] |\n| 2^ 3 |\n| 4 [?0] |\n| 6 7 |\nw1: la\n' > "$tmp/slots.angka"
status=0
"$bin" --lyrics-check "$tmp/slots.angka" > "$tmp/chart" 2>"$tmp/diagnostic" || status=$?
test "$status" -eq 1
test ! -s "$tmp/chart"
test "$(grep -c 'slots.angka:' "$tmp/diagnostic")" -eq 4
grep -Fq 'slots.angka:3:8: bar 1: expected music at beat 2, subdivision 3/4' "$tmp/diagnostic"
grep -Fq 'slots.angka:4:3: bar 2: tie from 2 in bar 1 to 2^' "$tmp/diagnostic"
grep -Fq 'slots.angka:5:6: bar 3: expected music at beat 2, subdivision 1/2' "$tmp/diagnostic"
grep -Fq 'slots.angka:7:5: bar 4, verse 1: 2 sung notes, 1 slots' "$tmp/diagnostic"

# An unreadable outgoing tie leaves two possible counts. Neither
# allows two or five slots. All verses share the same first attack.
printf 'do = c\n4 ketuk\n| 1 2 [3?] . |\n| 4 5 [6~6] 7 |\nw1: da ta\nw2: da ta la\nw3: da ta la na\nw4: da ta la na ma\n' > "$tmp/hidden.angka"
status=0
"$bin" --lyrics-check "$tmp/hidden.angka" > "$tmp/chart" 2>"$tmp/diagnostic" || status=$?
test "$status" -eq 1
test ! -s "$tmp/chart"
test "$(grep -c 'hidden.angka:' "$tmp/diagnostic")" -eq 4
grep -Fq 'hidden.angka:5:5: bar 2, verse 1: 3 or 4 sung notes, 2 slots' "$tmp/diagnostic"
grep -Fq 'hidden.angka:7:5: bar 2, verse 3: 4 slots, verse 2 has 3' "$tmp/diagnostic"
grep -Fq 'hidden.angka:8:17: bar 2, verse 4: 3 or 4 sung notes, 5 slots' "$tmp/diagnostic"
sed 's/\[23\]/[?3]/' "$tmp/senja.angka" > "$tmp/slots.angka"
status=0
"$bin" -o "$tmp/keep.mscz" "$tmp/slots.angka" 2>"$tmp/diagnostic" || status=$?
test "$status" -eq 40
cmp "$tmp/senja.mscz" "$tmp/keep.mscz"

# A suspected high dot at the end of a tie takes priority over the
# resulting slot count. The next independent row is still checked.
sed -e 's/^| 5 4\//| 5^ 4\//' -e 's/de-ngan ri-/ki de-ngan ri-/' \
    -e 's/^w1: ang$/w1: a-ng/' "$tmp/pagi.angka" > "$tmp/tie.angka"
status=0
"$bin" --lyrics-check "$tmp/tie.angka" > "$tmp/chart" 2>"$tmp/diagnostic" || status=$?
test "$status" -eq 1
test ! -s "$tmp/chart"
test "$(grep -c 'tie.angka:' "$tmp/diagnostic")" -eq 2
grep -Fq 'tie.angka:16:3: bar 5: tie from 5 in bar 4 to 5^' "$tmp/diagnostic"
grep -Fq 'tie.angka:19:7: bar 6, verse 1: 1 sung notes, 2 slots' "$tmp/diagnostic"
status=0
"$bin" -o "$tmp/keep.mscz" "$tmp/tie.angka" 2>"$tmp/diagnostic" || status=$?
test "$status" -eq 40
cmp "$tmp/senja.mscz" "$tmp/keep.mscz"

# A gap can hide a slur endpoint. It cannot explain a stray end before
# the gap or two visible starts after it. Check the lyric count as well.
printf 'do = c\n3/4\n| 1) 2 3 |\nw1: La la\n| ? 2 (3 |\n| (3 2 1) |\n| 2 3 (4 |\n' > "$tmp/slurs.angka"
status=0
"$bin" --lyrics-check "$tmp/slurs.angka" > "$tmp/chart" 2>"$tmp/diagnostic" || status=$?
test "$status" -eq 1
test ! -s "$tmp/chart"
test "$(grep -c 'slurs.angka:' "$tmp/diagnostic")" -eq 5
grep -Fq 'slurs.angka:3:3: bar 1: slur ending on 1 has no start' "$tmp/diagnostic"
grep -Fq 'slurs.angka:4:5: bar 1, verse 1: 3 sung notes, 2 slots' "$tmp/diagnostic"
grep -Fq 'slurs.angka:5:3: bar 2: expected music at beat 1' "$tmp/diagnostic"
grep -Fq 'slurs.angka:6:3: bar 3: slur starting on 3 overlaps the slur from 3 in bar 2' "$tmp/diagnostic"
grep -Fq 'slurs.angka:7:7: bar 4: unfinished slur from 4' "$tmp/diagnostic"

# A visible slur end can settle an empty lyric row a whole bar back.
# Keep the second verse independent, even across a system break.
printf 'do = c\n3/4\n| 1 2 ? |\nw1: La la la\n| 4 5 6 |\nw1: |\nw2: Pa-gi ku\nBreak\n| 5) 4 3 |\nw1: di du\n' > "$tmp/bridge.angka"
status=0
"$bin" --lyrics-check "$tmp/bridge.angka" > "$tmp/chart" 2>"$tmp/diagnostic" || status=$?
test "$status" -eq 1
test ! -s "$tmp/chart"
test "$(grep -c 'bridge.angka:' "$tmp/diagnostic")" -eq 1
grep -Fq 'bridge.angka:3:7: bar 1: expected music at beat 3' "$tmp/diagnostic"
status=0
"$bin" -o "$tmp/keep.mscz" "$tmp/bridge.angka" 2>"$tmp/diagnostic" || status=$?
test "$status" -eq 40
cmp "$tmp/senja.mscz" "$tmp/keep.mscz"

# Each hidden digit is one note. The tie starts on the fourth attack
# of bar 2 and removes the first attack in bar 3.
printf 'do = c\n3 ketuk\n| 1 [2(?] 3 |\n| 4) 5 [6?~] |\nw1: Pa-gi\n| 2 3 4 |\nw1: Pa-gi ku\n| 1 [2?)] 3~ |\n| 3^ 4 5 |\n' > "$tmp/arcs.angka"
status=0
"$bin" --lyrics-check "$tmp/arcs.angka" > "$tmp/chart" 2>"$tmp/diagnostic" || status=$?
test "$status" -eq 1
test ! -s "$tmp/chart"
test "$(grep -c 'arcs.angka:' "$tmp/diagnostic")" -eq 7
grep -Fq 'arcs.angka:3:8: bar 1: expected music at beat 2, subdivision 2/2' "$tmp/diagnostic"
grep -Fq 'arcs.angka:4:10: bar 2: expected music at beat 3, subdivision 2/2' "$tmp/diagnostic"
grep -Fq 'arcs.angka:5:5: bar 2, verse 1: 4 sung notes, 2 slots' "$tmp/diagnostic"
grep -Fq '3 slots with slurs or 4 for separate attacks' "$tmp/diagnostic"
grep -Fq 'arcs.angka:7:11: bar 3, verse 1: 2 sung notes, 3 slots' "$tmp/diagnostic"
grep -Fq 'arcs.angka:8:7: bar 4: slur ending on ? has no start' "$tmp/diagnostic"
grep -Fq 'arcs.angka:9:3: bar 5: tie from 3 in bar 4 to 3^' "$tmp/diagnostic"
status=0
"$bin" -o "$tmp/keep.mscz" "$tmp/arcs.angka" 2>"$tmp/diagnostic" || status=$?
test "$status" -eq 40
cmp "$tmp/senja.mscz" "$tmp/keep.mscz"

# Glare hid a digit but left its octave dot and tie. Both the missing
# syllable and the inconsistent tie should survive the gap.
printf 'do = f\n2/4\n| 1 [2?^~] |\nw1: la la\n| 2 3 |\nw1: la\n' > "$tmp/dots.angka"
status=0
"$bin" --lyrics-check "$tmp/dots.angka" > "$tmp/chart" 2>"$tmp/diagnostic" || status=$?
test "$status" -eq 1
test ! -s "$tmp/chart"
test "$(grep -c 'dots.angka:' "$tmp/diagnostic")" -eq 3
grep -Fq 'dots.angka:3:7: bar 1: expected music at beat 2, subdivision 2/2' "$tmp/diagnostic"
grep -Fq 'dots.angka:4:5: bar 1, verse 1: 3 sung notes, 2 slots' "$tmp/diagnostic"
grep -Fq 'dots.angka:5:3: bar 2: tie from ?^ in bar 1 to 2' "$tmp/diagnostic"
# Even a matching tie and aligned verse cannot supply the missing digit.
sed -e 's/la la$/la la la/' -e 's/| 2 3 |/| 2^ 3 |/' "$tmp/dots.angka" > "$tmp/gap.angka"
status=0
"$bin" -o "$tmp/keep.mscz" "$tmp/gap.angka" 2>"$tmp/diagnostic" || status=$?
test "$status" -eq 40
test "$(grep -c 'gap.angka:' "$tmp/diagnostic")" -eq 1
cmp "$tmp/senja.mscz" "$tmp/keep.mscz"

# A marking outside the transcription format must survive in the native
# score. Do not overwrite a transcription with a lossy approximation.
"$bin" -o "$tmp/original.mscx" "$root/pkg/angka/tests/pagi.angka"
sed 's|<voice>|<voice><StaffText><text>Dolce</text></StaffText>|' "$tmp/original.mscx" > "$tmp/marked.mscx"
grep -q Dolce "$tmp/marked.mscx"
"$bin" -o "$tmp/marked.mscz" "$tmp/marked.mscx"
cp "$root/pkg/angka/tests/senja.angka" "$tmp/keep.angka"
if "$bin" -o "$tmp/keep.angka" "$tmp/marked.mscz" 2>"$tmp/diagnostic"; then exit 1; fi
cmp "$root/pkg/angka/tests/senja.angka" "$tmp/keep.angka"

# A proof that hasn't been edited is also a byte-exact copy, including
# native archive metadata and MusicXML formatting.
for ext in angka mscz musicxml; do
    src="$tmp/senja.$ext"
    "$bin" --lyrics --verse 2 "$src" > "$tmp/verse"
    "$bin" --set-lyrics 2 "$tmp/verse" -o "$tmp/same.$ext" "$src"
    cmp "$src" "$tmp/same.$ext"
    "$bin" --lyrics --verse 1 "$src" > "$tmp/one"
    printf 'w2: Bu-mi te-rang | a-wan * pu-tih | Laut _ pun | diam |\n' > "$tmp/verse"
    "$bin" --set-lyrics 2 "$tmp/verse" -o "$tmp/edit-$ext.mscz" "$src"
    "$bin" --lyrics --verse 2 "$tmp/edit-$ext.mscz" > "$tmp/new"
    cmp "$tmp/verse" "$tmp/new"
    "$bin" --lyrics --verse 1 "$tmp/edit-$ext.mscz" > "$tmp/other"
    cmp "$tmp/one" "$tmp/other"
    "$bin" --lyrics-check "$tmp/edit-$ext.mscz" > "$tmp/chart"
done
"$bin" --set-lyrics 2 "$tmp/verse" -o "$tmp/edit.angka" "$tmp/senja.angka"
"$bin" --lyrics --verse 2 "$tmp/edit.angka" > "$tmp/new"
cmp "$tmp/verse" "$tmp/new"
printf 'w2: Bu-mi te-rang | a-wan * pu | tih Laut _ pun | diam |\n' > "$tmp/wrong"
cp "$tmp/senja.mscz" "$tmp/keep.mscz"
status=0
"$bin" --set-lyrics 2 "$tmp/wrong" -o "$tmp/keep.mscz" "$tmp/senja.mscz" 2>"$tmp/diagnostic" || status=$?
test "$status" -eq 1
grep -q 'bar 2, verse 2.*5 sung notes.*4 slots' "$tmp/diagnostic"
cmp "$tmp/senja.mscz" "$tmp/keep.mscz"
"$bin" --set-lyrics 2 "$tmp/verse" -o "$tmp/edit.musicxml" "$tmp/senja.musicxml"
"$bin" --lyrics --verse 2 "$tmp/edit.musicxml" > "$tmp/new"
cmp "$tmp/verse" "$tmp/new"
printf 'w1: Pa- | gi te-lah da-tang | _ si-ni | Ki-ta ber-nya-nyi | de-ngan ri- | ang |\n' > "$tmp/hold"
# Remapping an existing verse on a repeated score is ambiguous. Refuse
# without replacing the output, then check the same cross-bar hold on
# the through-composed version.
cp "$tmp/pagi.angka" "$tmp/cross.angka"
if "$bin" --set-lyrics 1 "$tmp/hold" -o "$tmp/cross.angka" "$tmp/pagi.angka" 2>"$tmp/diagnostic"; then exit 1; fi
grep -q 'cannot remap syllables across repeats' "$tmp/diagnostic"
cmp "$tmp/pagi.angka" "$tmp/cross.angka"
sed -e 's/^|:/|/' -e 's/:|$/|/' "$tmp/pagi.angka" > "$tmp/linear.angka"
"$bin" --set-lyrics 1 "$tmp/hold" -o "$tmp/cross.angka" "$tmp/linear.angka"
"$bin" --lyrics "$tmp/cross.angka" > "$tmp/new"
cmp "$tmp/hold" "$tmp/new"

# A readable but wrong dot or word, and even a correct guess, cost a bar.
proof="$root/pkg/angka/tests/proof.sh"
# Check the marks against digit positions, even when a note is silent,
# tied in, or repeated in a different octave. Ignore the lyric holds.
cat > "$tmp/marks.angka" <<'EOF'
do = c
4 ketuk
Nomor 37
| 0 [4/4] 7\_ 1^^~ |
w1: Pa-gi di _ |
| 1^^ . [6[6_(6]] 2^)' |
w1: Da-un bi-ru |
EOF
cat > "$tmp/expected" <<'EOF'
1 04471 2:/ 4:\_ 5:^^
2 16662 1:^^ 3:_ 5:^'
EOF
"$proof" --marks "$tmp/marks.angka" > "$tmp/report"
diff -u "$tmp/expected" "$tmp/report"
sed 's/4\/4/4\/?/' "$tmp/marks.angka" > "$tmp/hidden.angka"
if "$proof" --marks "$tmp/hidden.angka" > "$tmp/report" 2>"$tmp/diagnostic"; then exit 1; fi
test ! -s "$tmp/report"
grep -Fq 'expected music at beat 2' "$tmp/diagnostic"

# Count repeated digits separately, even at a shared endpoint. A tie
# ends on the next digit, skipping all the dots in between.
cat > "$tmp/arcs.angka" <<'EOF'
do = c
4 ketuk
| 0 [(1^1^)] 2~ . |
| 2~ [2(4/] (4/) 0 |
| [4/)0] (5~ 5) 6 |
EOF
cat > "$tmp/expected" <<'EOF'
slur 1:2 1:3
tie 1:4 2:1
tie 2:1 2:2
slur 2:3 2:4
slur 2:4 3:1
tie 3:3 3:4
slur 3:3 3:4
EOF
"$proof" --arcs "$tmp/arcs.angka" > "$tmp/report"
diff -u "$tmp/expected" "$tmp/report"
if "$proof" --arcs "$tmp/hidden.angka" > "$tmp/report" 2>"$tmp/diagnostic"; then exit 1; fi
test ! -s "$tmp/report"

# Review adjacent unisons, including a shared slur endpoint, but not
# a slur over a rest or the doubled arc in bar 3. Check strokes and dots.
cat > "$tmp/unisons" <<'EOF'
slur 1:2 1:3
tie 1:4 2:1
tie 2:1 2:2
slur 2:3 2:4
EOF
"$proof" --unison "$tmp/arcs.angka" > "$tmp/report"
diff -u "$tmp/unisons" "$tmp/report"
cat > "$tmp/repeated.angka" <<'EOF'
do = c
4 ketuk
| (1 1^) (2 2/) |
| (3 0 3) (4/^ |
| 4/^) 5_~ 5_' 0 |
| (6 6~ 6 6) |
EOF
printf 'slur 2:4 3:1\ntie 3:2 3:3\n' > "$tmp/expected"
"$proof" --unison "$tmp/repeated.angka" > "$tmp/report"
diff -u "$tmp/expected" "$tmp/report"
if "$proof" --unison "$tmp/hidden.angka" > "$tmp/report" 2>"$tmp/diagnostic"; then exit 1; fi
test ! -s "$tmp/report"

# The same words in both rows, but the second verse sings through
# the slur and holds the next syllable instead. Count both ends of
# ties and literal punctuation, even after a bar without attacks.
cat > "$tmp/positions.angka" <<'EOF'
do = c
4 ketuk
| 0 (3 3) [33~] |
w1: Pa-gi ku
w2: Pa-gi _ ku
| 3~ . . . |
| 3 [03] [33] 0 |
w2: \* * \_
| 3 3 3 3 |
w1: me-na-_ ri
w2: me-na\- _ ri
| 1 2 3 4 |
w1: Kau~dan a-ku pun
w2: Kau dan~a-ku pun
| 1 2 3 4 |
w1: la\~ la\\~la la~la~la la
w2: ~Ku~~dan kau~ ri~-ang
EOF
cat > "$tmp/expected" <<'EOF'
1 w1:2-4,5 w2:2-3,5
2
3 w2:3,5
4 w1:1-2-4 w2:1-2,4
5 w1:1~1,2-3,4 w2:1,2~2-3,4
6 w1:1,2~2,3~3~3,4 w2:1~1,2,3-4
EOF
# Verse 2 sings through the opening pair, ruling out a tie there.
printf 'tie 1:5 2:1\ntie 2:1 3:1\n' > "$tmp/unisons"
"$proof" --unison "$tmp/positions.angka" > "$tmp/report"
diff -u "$tmp/unisons" "$tmp/report"
"$proof" --positions "$tmp/positions.angka" > "$tmp/report"
diff -u "$tmp/expected" "$tmp/report"
if "$proof" --positions "$tmp/hidden.angka" > "$tmp/report" 2>"$tmp/diagnostic"; then exit 1; fi
test ! -s "$tmp/report"

# Keep the actual syllables in their printed columns when proofing
# a retake, including the difference between a join and a literal -.
cat > "$tmp/expected" <<'EOF'
1 w1: 2:Pa- 4:gi 5:ku w2: 2:Pa- 3:gi 5:ku
2
3 w2: 3:\* 5:\_
4 w1: 1:me- 2:na- 4:ri w2: 1:me- 2:na\- 4:ri
5 w1: 1:Kau~dan 2:a- 3:ku 4:pun w2: 1:Kau 2:dan~a- 3:ku 4:pun
6 w1: 1:la\~ 2:la\\~la 3:la~la~la 4:la w2: 1:~Ku~~dan 2:kau~ 3:ri~- 4:ang
EOF
"$proof" --syllables "$tmp/positions.angka" > "$tmp/report"
diff -u "$tmp/expected" "$tmp/report"
if "$proof" --syllables "$tmp/hidden.angka" > "$tmp/report" 2>"$tmp/diagnostic"; then exit 1; fi
test ! -s "$tmp/report"

# A verse swap changes neither the punctuation nor the word joins.
cat > "$tmp/similar.angka" <<'EOF'
do = f
4 ketuk
| 1 [2^0] 5 7_ |
w1: Di ta-man-ku,
w2: Di ta-nah-ku,
EOF
printf '1 w1: 1:Di 2:ta- 4:man- 5:ku, w2: 1:Di 2:ta- 4:nah- 5:ku,\n' > "$tmp/expected"
"$proof" --syllables "$tmp/similar.angka" > "$tmp/report"
diff -u "$tmp/expected" "$tmp/report"

# Stops belong to written digits, not attack numbers. Ignore a
# breath above the barline and keep quoted punctuation in the lyric.
cat > "$tmp/stops.angka" <<'EOF'
do = c
4 ketuk
| 0 [(34)] 4 5~ |
w1: T'lah ti-ba?
w2: “Di si-ni,” pun!
| 5' . . . |
| 0 2 3 4 |
w1: S’la-lu… _
w2: a\- la~la, \*
| 1 2 3 4 |
w2: 春， 夏？ 秋、 冬。
EOF
cat > "$tmp/expected" <<'EOF'
1 w1: 2:' 5:? w2: 2:“ 4:,” 5:!
2
3 w1: 2:’ 3:… w2: 2:- 3:, 4:*
4 w2: 1:， 2:？ 3:、 4:。
EOF
"$proof" --punctuation "$tmp/stops.angka" > "$tmp/report"
diff -u "$tmp/expected" "$tmp/report"
if "$proof" --punctuation "$tmp/hidden.angka" > "$tmp/report" 2>"$tmp/diagnostic"; then exit 1; fi
test ! -s "$tmp/report"

# Without extenders identical gaps can mean different things in two
# verses. List the proposed readings but not slur continuations, tied
# digits, literal symbols or the missing second verse of the refrain.
cat > "$tmp/expected" <<'EOF'
1 w2:4_
3 w2:4*
4 w1:3_ w2:3_
EOF
"$proof" --blanks "$tmp/positions.angka" > "$tmp/report"
diff -u "$tmp/expected" "$tmp/report"
cat > "$tmp/expected" <<'EOF'
w2 1:4 3 | 1:3 gi | 1:5 ku
w2 3:4 3 | 3:3 \* | 3:5 \_
w1 4:3 3 | 4:2 na- | 4:4 ri
w2 4:3 3 | 4:2 na\- | 4:4 ri
EOF
"$proof" --cues "$tmp/positions.angka" > "$tmp/report"
diff -u "$tmp/expected" "$tmp/report"
cat > "$tmp/blanks.angka" <<'EOF'
do = g
4 ketuk
| 1 2 0 3~ |
w1: Pa-gi ku
w2: Da-un la
| 3 4 (5 (6) |
w1: _ _ _
w2: * * *
Refrein
| 7) 1 2 3 |
w1: _ Sa-tu _
EOF
cat > "$tmp/expected" <<'EOF'
2 w1:2_,3_ w2:2*,3*
3 w1:4_
EOF
"$proof" --blanks "$tmp/blanks.angka" > "$tmp/report"
diff -u "$tmp/expected" "$tmp/report"
if "$proof" --blanks "$tmp/hidden.angka" > "$tmp/report" 2>"$tmp/diagnostic"; then exit 1; fi
test ! -s "$tmp/report"

# Ask about the last printed syllable before the tie in each verse,
# even for two consecutive blanks. Do not give the singer our guess.
cat > "$tmp/expected" <<'EOF'
w1 2:2 4 | 1:4 ku | 3:2 Sa-
w2 2:2 4 | 1:4 la | -
w1 2:3 5 | 1:4 ku | 3:2 Sa-
w2 2:3 5 | 1:4 la | -
w1 3:4 3 | 3:3 tu | -
EOF
"$proof" --cues "$tmp/blanks.angka" > "$tmp/report"
diff -u "$tmp/expected" "$tmp/report"
cat > "$tmp/cues.angka" <<'EOF'
do = g
3 ketuk
| 2^ . 7\~ |
w1: Dan ku
w2: Ke Sa-
| 7\ [6_0] 7 |
w1: * Di
w2: _ tu
EOF
cat > "$tmp/expected" <<'EOF'
w1 2:2 6_ | 1:2 ku | 2:4 Di
w2 2:2 6_ | 1:2 Sa- | 2:4 tu
EOF
"$proof" --cues "$tmp/cues.angka" > "$tmp/report"
diff -u "$tmp/expected" "$tmp/report"
sed 's/\* Di/_ Di/' "$tmp/cues.angka" > "$tmp/held.angka"
"$proof" --cues "$tmp/held.angka" > "$tmp/report"
diff -u "$tmp/expected" "$tmp/report"
if "$proof" --cues "$tmp/hidden.angka" > "$tmp/report" 2>"$tmp/diagnostic"; then exit 1; fi
test ! -s "$tmp/report"

# A written skip before a verse starts still needs checking. The
# chart has no verse columns at first, then only verse 1. Never
# fill in the missing second row, or list the end of a slur.
cat > "$tmp/lead.angka" <<'EOF'
do = c
2 ketuk
| 1 2 |
w1: * *
| 3 4 |
w1: Pa-gi
w3: * *
| (5 6) |
w3: *
| 6 7 |
w3: Da-un
EOF
printf '1 w1:1*,2*\n2 w3:1*,2*\n3 w3:1*\n' > "$tmp/expected"
"$proof" --blanks "$tmp/lead.angka" > "$tmp/report"
diff -u "$tmp/expected" "$tmp/report"
cat > "$tmp/expected" <<'EOF'
w1 1:1 1 | - | 2:1 Pa-
w1 1:2 2 | - | 2:1 Pa-
w3 2:1 3 | - | 4:1 Da-
w3 2:2 4 | - | 4:1 Da-
w3 3:1 5 | - | 4:1 Da-
EOF
"$proof" --cues "$tmp/lead.angka" > "$tmp/report"
diff -u "$tmp/expected" "$tmp/report"

# A matching guess is not a verified reading. Withhold both bars of
# a repeated pitch, but not a pair with a new syllable in verse 2.
cat > "$tmp/photo.angka" <<'EOF'
do = c
2 ketuk
| (1 1) |
w1: Pa
w2: Pa-gi
| 2 3~ |
w1: gi _
| 3 4 |
w1: Da
| (5 5) |
w1: un
| 0 0 |
EOF
"$proof" "$tmp/photo.angka" "$tmp/photo.angka" > "$tmp/report"
grep -Fq 'bars 5/5' "$tmp/report"
if "$proof" --photo "$tmp/photo.angka" "$tmp/photo.angka" > "$tmp/report"; then exit 1; fi
grep -Fxq 'confirm blanks in bar 2 w1:2_' "$tmp/report"
grep -Fxq 'confirm arc tie 2:2 3:1' "$tmp/report"
grep -Fxq 'confirm arc slur 4:1 4:2' "$tmp/report"
grep -Fxq 'by bar ✓???✓' "$tmp/report"
grep -Fq 'syllables by digit match in 4/4 bars with words' "$tmp/report"
# A missed tie gives the next bar a new attack, even though the
# written digits and words there are unchanged. Dropping the arc
# must not score better than seeing it and asking the singer.
if grep -q '^key arc' "$tmp/report"; then exit 1; fi
printf 'do = c\n2 ketuk\n| 1 2~ |\n| 2 3 |\n| 4 5 |\n' > "$tmp/tied.angka"
tr -d '~' < "$tmp/tied.angka" > "$tmp/untied.angka"
if "$proof" --photo "$tmp/tied.angka" "$tmp/untied.angka" > "$tmp/report"; then exit 1; fi
grep -Fxq 'key arc tie 1:2 2:1' "$tmp/report"
grep -Fxq '  beat 2  <2~> vs <2>' "$tmp/report"
grep -Fxq 'by bar ??✓' "$tmp/report"
grep -Fq 'digits and marks 3/3, written rhythm 3/3' "$tmp/report"
# A tie inside a longer slur is not ambiguous. Check the incoming
# attack even if every syllable and both slur endpoints still match.
printf 'do = c\n2 ketuk\n| (1 2~ |\nw1: Pa\n| 2 3) |\nw1: |\n| 4 5 |\nw1: gi ku\n' > "$tmp/bridge.angka"
tr -d '~' < "$tmp/bridge.angka" > "$tmp/extra.angka"
"$proof" --photo "$tmp/bridge.angka" "$tmp/bridge.angka" > "$tmp/report"
grep -Fxq 'by bar ✓✓✓' "$tmp/report"
if "$proof" --photo "$tmp/bridge.angka" "$tmp/extra.angka" > "$tmp/report"; then exit 1; fi
grep -Fxq '  incoming tie  <yes> vs <no>' "$tmp/report"
grep -Fxq 'by bar ××✓' "$tmp/report"
if "$proof" --photo "$tmp/extra.angka" "$tmp/bridge.angka" > "$tmp/report"; then exit 1; fi
grep -Fxq '  incoming tie  <no> vs <yes>' "$tmp/report"
grep -Fxq 'by bar ××✓' "$tmp/report"
# A gap in the header must not turn the hold in bar 2 into silence.
# Its checkpoint is optional, but the verse row itself is not.
for row in 'w1: |' 'w1: ' ''; do
    awk -v row="$row" 'NR == 1 { print "do = ?"; next }
        $0 == "w1: |" { if (row) print row; next } 1' "$tmp/bridge.angka" > "$tmp/masked.angka"
    status=0
    "$proof" --photo "$tmp/bridge.angka" "$tmp/masked.angka" > "$tmp/report" 2> "$tmp/diagnostic" || status=$?
    test "$status" = 40
    if [[ -n $row ]]; then
        grep -Fxq 'by bar ✓✓✓' "$tmp/report"
    else
        grep -Fxq 'by bar ✓×✓' "$tmp/report"
        grep -Fxq '  verse 1  <|> vs <>' "$tmp/report"
    fi
done
# A continuation carries the tie; a later digit in the group ends it.
# A gap elsewhere blocks the draft chart, not the written comparison.
printf "do = c\n2 ketuk\n| [(12~'] . |\n| 2 3) |\n| 4 5 |\n" > "$tmp/bridge.angka"
printf 'do = c\n2 ketuk\n| [(12~] [2.] |\n| 2 3) |\n| ? |\n' > "$tmp/extra.angka"
status=0
"$proof" --photo "$tmp/bridge.angka" "$tmp/extra.angka" > "$tmp/report" 2> "$tmp/diagnostic" || status=$?
test "$status" = 40
grep -Fxq '  incoming tie  <yes> vs <no>' "$tmp/report"
grep -Fxq 'by bar ××?' "$tmp/report"
# Only a bare gap leaves the tie unknown. Never infer a new attack.
for mark in '?' '?@' '?@~'; do
    printf 'do = c\n2 ketuk\n| [(1%s] . |\n| 2 3) |\n| 4 5 |\n' "$mark" > "$tmp/gap.angka"
    status=0
    "$proof" --photo "$tmp/bridge.angka" "$tmp/gap.angka" > "$tmp/report" 2> "$tmp/diagnostic" || status=$?
    test "$status" = 40
    case $mark in
        '?') grep -Fxq 'by bar ??✓' "$tmp/report"; grep -Fxq '  incoming tie unverified' "$tmp/report" ;;
        '?@') grep -Fxq 'by bar ?×✓' "$tmp/report" ;;
        '?@~') grep -Fxq 'by bar ?✓✓' "$tmp/report" ;;
    esac
done
# A slur crossing a whole system prints there, even though neither
# endpoint and no change of syllable placement identifies it locally.
cat > "$tmp/through.angka" <<'EOF'
do = c
2 ketuk
| 1 (2 |
w1: Pa-gi
Break
| 3 4 |
w1: di si-
Break
| 5) 6 |
w1: ni ya.
EOF
tr -d '()' < "$tmp/through.angka" > "$tmp/straight.angka"
if "$proof" --photo "$tmp/through.angka" "$tmp/straight.angka" > "$tmp/report"; then exit 1; fi
grep -Fxq '  slur through bar  <yes> vs <no>' "$tmp/report"
grep -Fxq 'by bar ×××' "$tmp/report"
grep -Fq 'digits and marks 3/3, written rhythm 3/3' "$tmp/report"
grep -Fq 'syllables by digit match in 3/3 bars' "$tmp/report"
if "$proof" --photo "$tmp/straight.angka" "$tmp/through.angka" > "$tmp/report"; then exit 1; fi
grep -Fxq '  slur through bar  <no> vs <yes>' "$tmp/report"
grep -Fxq 'by bar ×××' "$tmp/report"
# Either endpoint suffices, even on an unreadable digit. With neither
# endpoint visible, do not give the middle bar credit for the arc.
for ends in '1 ?|5) 6|?✓✓' '1 (?|? 6|?✓?' '1 ?|? 6|???' '(1 (2)|5) 6|×✓✓'; do
    IFS='|' read -r first last grade <<< "$ends"
    sed -e "s/1 (2 /$first /" -e "s/5) 6 /$last /" "$tmp/through.angka" > "$tmp/partial.angka"
    status=0
    "$proof" --photo "$tmp/through.angka" "$tmp/partial.angka" > "$tmp/report" 2> "$tmp/diagnostic" || status=$?
    grep -Fxq "by bar $grade" "$tmp/report"
    if [[ $grade == *'?'* ]]; then test "$status" = 40; else test "$status" = 1; fi
    if [[ $grade == '???' ]]; then grep -Fxq '  slur through bar unverified' "$tmp/report"; fi
done
# Swapping a single underline for a double changes no pitches or
# words. Losing an octave dot or a breath leaves the rhythm intact.
cat > "$tmp/scans.angka" <<'EOF'
do = f
2/4
| [6_2^] [.7_'] |
w1: Di si-ni
| 1^ 2 |
| 2 3' |
EOF
cat > "$tmp/changed.angka" <<'EOF'
do = f
2/4
| [[6_2^].] 7_' |
w1: Di si-ni
| 1 2 |
| 2 3 |
EOF
if "$proof" --photo "$tmp/scans.angka" "$tmp/changed.angka" > "$tmp/report"; then exit 1; fi
grep -Fq 'digits and marks 1/3, written rhythm 2/3' "$tmp/report"
grep -Fq 'syllables by digit match in 1/1 bars' "$tmp/report"
grep -Fxq 'marks  ✓××' "$tmp/report"
grep -Fxq 'rhythm ×✓✓' "$tmp/report"
grep -Fxq 'words  ✓--' "$tmp/report"
grep -Fxq 'by bar ×××' "$tmp/report"
grep -Fxq "  digit 2 breath  <'> vs <>" "$tmp/report"
# One digit can carry several independent marks. Count from the rest,
# include the tied continuation and distinguish both copies of the 4.
sed -e 's/| 0 /| 0@ /' "$tmp/marks.angka" > "$tmp/marked.angka"
cat > "$tmp/misread.angka" <<'EOF'
do = c
4 ketuk
Nomor 37
| 0 [4\4/] 6/^ 1^~ |
w1: Pa-gi di _ |
| 1^ . [6[6_(6]] 2^)' |
w1: Da-un bi-ru |
EOF
if "$proof" --photo "$tmp/marked.angka" "$tmp/misread.angka" > "$tmp/report"; then exit 1; fi
grep '^  digit ' "$tmp/report" > "$tmp/actual"
cat > "$tmp/expected" <<'EOF'
  digit 1 fermata  <@> vs <>
  digit 2 accidental  </> vs <\>
  digit 3 accidental  <> vs </>
  digit 4 value  <7> vs <6>
  digit 4 accidental  <\> vs </>
  digit 4 octave  <_> vs <^>
  digit 5 octave  <^^> vs <^>
  digit 1 octave  <^^> vs <^>
EOF
diff -u "$tmp/expected" "$tmp/actual"
# A skip looks like a hold. Moving a rest shifts a syllable even
# though the lyric row stays the same. Do not credit the silent bar.
sed 's/gi _/gi */' "$tmp/photo.angka" > "$tmp/skip.angka"
if "$proof" --photo "$tmp/photo.angka" "$tmp/skip.angka" > "$tmp/report"; then exit 1; fi
grep -Fxq 'by bar ✓???✓' "$tmp/report"
grep -Fq 'syllables by digit match in 4/4 bars with words' "$tmp/report"
printf 'do = c\n2 ketuk\n| 0 2 |\nw1: Ku\n| 0 0 |\n' > "$tmp/before.angka"
sed 's/| 0 2 |/| 2 0 |/' "$tmp/before.angka" > "$tmp/after.angka"
if "$proof" --photo "$tmp/before.angka" "$tmp/after.angka" > "$tmp/report"; then exit 1; fi
grep -Fxq 'bar 1 differs in notation lyrics' "$tmp/report"
grep -Fxq '  syllables by digit  <w1: 2:Ku> vs <w1: 1:Ku>' "$tmp/report"
grep -Fq 'syllables by digit match in 0/1 bars with words' "$tmp/report"
grep -Fxq '  w1 lyric cells: 0 of 1 exact, 0 changed, 1 missing, 1 extra' "$tmp/report"
grep -Fxq 'words  ×-' "$tmp/report"
grep -Fxq 'by bar ×✓' "$tmp/report"
# Every verse has its own digit coordinates. A missed join affects
# one cell, not both halves of the word or the row above it. Preserve
# elisions, numeric text, literal controls and nonconsecutive verses.
cat > "$tmp/cells.angka" <<'EOF'
do = c
4 ketuk
| 1 2 3 4 |
w1: Di~sini 01 \* w2:
w2: T'lah ku-li-hat,
w4: Pa-gi ti-ba
EOF
cat > "$tmp/rows.angka" <<'EOF'
do = c
4 ketuk
| 1 2 3 4 |
w1: Di~sini 1 \* w2:
w2: T'lah ku li-hat,
w3: Pa-gi ti-ba
EOF
if "$proof" --photo "$tmp/cells.angka" "$tmp/rows.angka" > "$tmp/report"; then exit 1; fi
grep -Fxq '  w1 lyric cells: 3 of 4 exact, 1 changed, 0 missing, 0 extra' "$tmp/report"
grep -Fxq '  w2 lyric cells: 3 of 4 exact, 1 changed, 0 missing, 0 extra' "$tmp/report"
grep -Fxq '  w3 lyric cells: 0 of 0 exact, 0 changed, 0 missing, 4 extra' "$tmp/report"
grep -Fxq '  w4 lyric cells: 0 of 4 exact, 0 changed, 4 missing, 0 extra' "$tmp/report"
# Keep draft-only blanks too. An extra uncertain bar is counted
# only once, and a failed scan must not produce a score.
grep -v '^w[13]: [*]' "$tmp/lead.angka" > "$tmp/sung.angka"
if "$proof" --photo "$tmp/sung.angka" "$tmp/lead.angka" 3 4 > "$tmp/report"; then exit 1; fi
grep -Fxq 'by bar ????' "$tmp/report"
if "$proof" --photo "$tmp/before.angka" "$tmp/lead.angka" > "$tmp/report"; then exit 1; fi
grep -Fxq '2 extra bars' "$tmp/report"
if grep -Eq 'syllables by digit|digits and marks|lyric cells:' "$tmp/report"; then exit 1; fi
if grep -Eq '^(marks|rhythm|words) ' "$tmp/report"; then exit 1; fi
# Keep gaps in a frozen draft. Even without a chart for the draft,
# an exact guess on a different bar still needs confirmation. A tie
# into the gap costs both bars. Keep showing errors in the clear beats.
sed 's/| 3 4 |/| ? 5 |/' "$tmp/photo.angka" > "$tmp/glare.angka"
status=0
"$proof" --photo "$tmp/photo.angka" "$tmp/glare.angka" > "$tmp/report" 2> "$tmp/diagnostic" || status=$?
test "$status" = 40
grep -Fq 'expected music at beat 1' "$tmp/diagnostic"
grep -Fxq 'key blanks in bar 2 w1:2_' "$tmp/report"
grep -Fxq 'key arc tie 2:2 3:1' "$tmp/report"
grep -Fxq 'key arc slur 4:1 4:2' "$tmp/report"
if grep -q 'syllables by digit' "$tmp/report"; then exit 1; fi
grep -Fq 'digits and marks 4/5, written rhythm 4/5' "$tmp/report"
grep -Fxq '  beat 2  <4> vs <5>' "$tmp/report"
if grep -q '^  digit ' "$tmp/report"; then exit 1; fi
grep -Fxq 'by bar ✓???✓' "$tmp/report"
# Count a tentative beat on both diagnostic scans but never award
# full credit. A gap cannot match just because the remaining digits
# or slots would match after deleting the question mark.
cat > "$tmp/partial.angka" <<'EOF'
do = f
2/4
| [[6_2^].] 7_'? |
w1: Di si-ni
| 1^ ? 2 |
| 2 3'? |
EOF
status=0
"$proof" --photo "$tmp/scans.angka" "$tmp/partial.angka" > "$tmp/report" 2> "$tmp/diagnostic" || status=$?
test "$status" = 40
grep -Fq 'digits and marks 2/3, written rhythm 1/3' "$tmp/report"
grep -Fxq 'marks  ✓?✓' "$tmp/report"
grep -Fxq 'rhythm ×?✓' "$tmp/report"
if grep -q '^words ' "$tmp/report"; then exit 1; fi
grep -Fxq 'by bar ???' "$tmp/report"
if grep -q 'syllables by digit' "$tmp/report"; then exit 1; fi
# A verse flag cannot obscure a written rhythm. Keep a leading zero
# in the digit scan even if the numeric value is unchanged.
printf 'do = g\n2 ketuk\n| 0 1 |\nw1: Ku\n| 2 3 |\n' > "$tmp/zero.angka"
printf 'do = g\n2 ketuk\n| 1 . |\nw1?: Ku\n| 2 3 |\n' > "$tmp/plain.angka"
status=0
"$proof" --photo "$tmp/zero.angka" "$tmp/plain.angka" > "$tmp/report" 2> "$tmp/diagnostic" || status=$?
test "$status" = 40
grep -Fq 'digits and marks 1/2, written rhythm 1/2' "$tmp/report"
grep -Fxq '  digit count  <2> vs <1>' "$tmp/report"
if grep -Eq '^  digit [0-9]' "$tmp/report"; then exit 1; fi
grep -Fxq 'by bar ?✓' "$tmp/report"
# The mask needs a valid original and matching bar inventory.
if "$proof" --photo "$tmp/glare.angka" "$tmp/photo.angka" > "$tmp/report" 2> "$tmp/diagnostic"; then exit 1; fi
test ! -s "$tmp/report"
if "$proof" --photo "$tmp/photo.angka" "$tmp/hidden.angka" > "$tmp/report" 2> "$tmp/diagnostic"; then exit 1; fi
test ! -s "$tmp/report"
grep -Fq 'cannot match bars to the key' "$tmp/diagnostic"
# Dropping every all-skip row gives the same score on readback. It
# cannot settle a blank before the first sung word of either verse.
"$proof" "$tmp/lead.angka" "$tmp/sung.angka" > "$tmp/report"
grep -Fq 'bars 4/4' "$tmp/report"
if "$proof" --photo "$tmp/lead.angka" "$tmp/sung.angka" > "$tmp/report"; then exit 1; fi
grep -Fxq 'key blanks in bar 1 w1:1*,2*' "$tmp/report"
grep -Fxq 'key blanks in bar 2 w3:1*,2*' "$tmp/report"
grep -Fxq 'key blanks in bar 3 w3:1*' "$tmp/report"
grep -Fxq 'by bar ???✓' "$tmp/report"
# A matching blank gets one question, not one per scan.
if "$proof" --photo "$tmp/lead.angka" "$tmp/lead.angka" > "$tmp/report"; then exit 1; fi
test "$(grep -c 'blanks in bar' "$tmp/report")" = 3
grep -Fxq 'by bar ???✓' "$tmp/report"

# Identical digits and syllable counts can hide a shifted attack.
cat > "$tmp/rhythm.angka" <<'EOF'
do = c
4 ketuk
| [17] [.4] 1 [74] |
w1: Sa-tu la Sa-tu la
| [6_[2^5_]] [[6_2^][.5_]] [0(2] 3)' |
| 1 . . . |
| 0 . 1 [.2] |
| [1~1] [2[.3]] [[4[.5]]6] 0 |
| [1.] 2 [.[.3]] 4 |
| [[45].] 3 [4[.5]] 3 |
w1: Sa-tu la Sa-tu la
| [7\[.0]] [06] [7\0] [06] |
w1: Sa-tu Sa-tu
| [[70].] [0[.6]] [7[.0]] [[06].] |
w1: Sa-tu Sa-tu
EOF
cat > "$tmp/angka" <<'EOF'
1 x1 x1 .1 x1 x x1 x1
2 x1 x2 x2 x2 x2 .2 x2 r1 x1 x
3 x . . .
4 r . x .1 x1
5 x1 x1 x1 .2 x2 x2 .3 x3 x1 r
6 x1 .1 x .1 .2 x2 x
7 x2 x2 .1 x x1 .2 x2 x
8 x1 .2 r2 r1 x1 x1 r1 r1 x1
9 x2 r2 .1 r1 .2 x2 x1 .2 r2 r2 x2 .1
EOF
cat > "$tmp/jianpu" <<'EOF'
1 x1 x x1 x x1 x1
2 x1 x2 x2 x2 x1 x2 r1 x1 x
3 x - - -
4 r r x. x1
5 x1 x1 x1. x2 x2. x3 x1 r
6 x x.. x2 x
7 x2 x1. x x1. x2 x
8 x1. r2 r1 x1 x1 r1 r1 x1
9 x2 r1. r1. x2 x1. r2 r2 x1.
EOF
for style in angka jianpu; do
    "$proof" --rhythm "$style" "$tmp/rhythm.angka" > "$tmp/report"
    diff -u "$tmp/$style" "$tmp/report"
    if "$proof" --rhythm "$style" "$tmp/hidden.angka" > "$tmp/report" 2>"$tmp/diagnostic"; then exit 1; fi
    test ! -s "$tmp/report"
    grep -Fq 'expected music at beat 2' "$tmp/diagnostic"
done

"$proof" "$tmp/pagi.angka" "$tmp/pagi-read.angka" | grep -q 'bars 6/6, header exact, stanza lines 2/2'
# Preserve the words on both signs, independently of their playback.
grep -Fq '<sound dacapo="yes"/>' "$tmp/pulang.musicxml"
grep -Fq '<sound fine="yes"/>' "$tmp/pulang.musicxml"
sed 's/: Selesai/: Stop/;s/: Refrain/: Kembali/' "$tmp/pulang.angka" > "$tmp/labels.angka"
status=0
"$proof" "$tmp/pulang.angka" "$tmp/labels.angka" > "$tmp/report" || status=$?
test "$status" -eq 1
grep -Fq 'by bar ✓✓✓✓✓✓✓×✓✓✓✓✓✓✓×' "$tmp/report"
grep -Fq 'sign  <D.C. al Fine: Refrain> vs <D.C. al Fine: Kembali>' "$tmp/report"

# A text change alone leaves the route intact. The same word on a
# different return can send the singer to the pickup instead of the sign.
for name in pulang labels; do
    test "$("$proof" --route "$tmp/$name.angka")" = '1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 1 2 3 4 5 6 7 8'
done
cat > "$tmp/signs.angka" <<'EOF'
do = d
2 ketuk
| 5 |
Segno
| 1 2 |
To Coda: Ke Coda
| 3 4 |
D.S. al Coda: Kembali
Break
Coda
| 1 |
EOF
test "$("$proof" --route "$tmp/signs.angka")" = '1 2 3 2 4'
sed 's/^D\.S\./D.C./' "$tmp/signs.angka" > "$tmp/start.angka"
test "$("$proof" --route "$tmp/start.angka")" = '1 2 3 1 2 4'
# Line endings count written bars once, including the pickup. Check
# explicit breaks, automatic wrapping around Fine and a later refrain.
test "$("$proof" --systems "$tmp/signs.angka")" = '3 4'
sed '/^Break$/d' "$tmp/signs.angka" > "$tmp/joined.angka"
test "$("$proof" --systems "$tmp/joined.angka")" = '4'
# Camera proofs use the layout of the print. The same written bars
# can wrap differently there, but a missing box invalidates the scan.
"$bin" -o "$tmp/print.mpos" "$tmp/signs.angka"
scan_mpos=(awk -v scan=systems -f "$root/pkg/angka/tests/mpos.awk" "$tmp/joined.angka")
test "$("${scan_mpos[@]}" "$tmp/print.mpos")" = '3 4'
sed '/<element id="3"/d' "$tmp/print.mpos" > "$tmp/short.mpos"
if "${scan_mpos[@]}" "$tmp/short.mpos" > "$tmp/report" 2> "$tmp/diagnostic"; then exit 1; fi
test ! -s "$tmp/report"
grep -Fq 'cannot match systems to written bars' "$tmp/diagnostic"
test "$("$proof" --systems "$tmp/pulang.angka")" = '4 8 12 16'
test "$("$proof" --systems "$tmp/pagi.angka")" = '3 6'
# The written inventory survives gaps, but never invents automatic
# wraps, follows a jump or treats a tentative Fine as confirmed.
test "$("$proof" --breaks "$tmp/pulang.angka")" = '8 16'
test "$("$proof" --breaks "$tmp/pagi.angka")" = '3 6'
test "$("$proof" --breaks "$tmp/signs.angka")" = '3 4'
# The observed print wrapped after bar 3. Copying that line ending is
# correct even when the key has no Break. It cannot excuse a wrong jump.
"${scan_mpos[@]}" "$tmp/print.mpos" > "$tmp/page.systems"
grade=("$proof" --photo --print "$tmp/page.systems" "$tmp/joined.angka")
"${grade[@]}" "$tmp/signs.angka" > "$tmp/report"
grep -Fq 'copied line ends 2/2, 0 extra' "$tmp/report"
grep -Fxq 'by bar ✓✓✓✓' "$tmp/report"
if "${grade[@]}" "$tmp/start.angka" > "$tmp/report"; then exit 1; fi
grep -Fq 'sign  <D.S. al Coda: Kembali> vs <D.C. al Coda: Kembali>' "$tmp/report"
awk '/^Segno$/ {print "Break"} {print}' "$tmp/joined.angka" > "$tmp/moved.angka"
if "${grade[@]}" "$tmp/moved.angka" > "$tmp/report"; then exit 1; fi
grep -Fq 'copied line ends 1/2, 1 extra' "$tmp/report"
grep -Fxq 'by bar ×✓×✓' "$tmp/report"
for wrong in '' '4' '3 3 4' '3 5' '3? 4'; do
    echo "$wrong" > "$tmp/wrong.systems"
    status=0
    "$proof" --photo --print "$tmp/wrong.systems" "$tmp/signs.angka" "$tmp/signs.angka" > "$tmp/report" 2> "$tmp/diagnostic" || status=$?
    test "$status" -eq 2
    grep -Fq 'cannot match printed line ends' "$tmp/diagnostic"
done
cat > "$tmp/margins.angka" <<'EOF'
do = ?
?/4
Refrein
| ? |
w1?: Break
|: ? :|
? Fine: Tamat
| ? |
Break
| ? |
D.C. al Fine: Refrain
V 2. Fine
EOF
test "$("$proof" --breaks "$tmp/margins.angka")" = '2? 3 4'
status=0
"${grade[@]}" "$tmp/margins.angka" > "$tmp/report" 2> "$tmp/diagnostic" || status=$?
test "$status" -eq 40
grep -Fq 'copied line ends 2/2, 1 extra' "$tmp/report"
grep -Fq 'line end  <> vs <?>' "$tmp/report"
if "$proof" --breaks /dev/null > "$tmp/report" 2> "$tmp/diagnostic"; then exit 1; fi
test ! -s "$tmp/report"
grep -Fq 'no written bars' "$tmp/diagnostic"
for scan in route systems; do
    if "$proof" --"$scan" "$tmp/hidden.angka" > "$tmp/report" 2>"$tmp/diagnostic"; then exit 1; fi
    test ! -s "$tmp/report"
done

# The text may be legible even though the destination is not. A guess
# never establishes the route, even for two identical readings.
sed -e '/^Segno/s/^/? /' -e '/^D\.S\./s/^/? /' "$tmp/signs.angka" > "$tmp/guess.angka"
for source in signs guess; do
    status=0
    "$proof" --readings "$tmp/$source.angka" "$tmp/guess.angka" > "$tmp/report" 2>"$tmp/diagnostic" || status=$?
    test "$status" -eq 40
    grep -Fxq 'by bar ✓??✓' "$tmp/report"
    grep -Fxq '  opening sign unverified' "$tmp/report"
    grep -Fxq '  closing sign unverified' "$tmp/report"
    if grep -Fq ' vs ' "$tmp/report"; then exit 1; fi
done
status=0
"$proof" "$tmp/start.angka" "$tmp/guess.angka" > "$tmp/report" 2>"$tmp/diagnostic" || status=$?
test "$status" -eq 40
grep -Fq 'sign  <D.C. al Coda: Kembali / Break> vs <D.S. al Coda: Kembali / Break>' "$tmp/report"
if "$proof" --route "$tmp/guess.angka" > "$tmp/report" 2>"$tmp/diagnostic"; then exit 1; fi
test ! -s "$tmp/report"
grep -Fq 'draft.angka:4:1: bar 2: unverified Segno' "$tmp/diagnostic"
grep -Fq 'draft.angka:8:1: bar 3: unverified D.S. al Coda' "$tmp/diagnostic"
status=0
"$bin" -o "$tmp/keep.mscz" "$tmp/guess.angka" 2>"$tmp/diagnostic" || status=$?
test "$status" -eq 40
cmp "$tmp/senja.mscz" "$tmp/keep.mscz"

# Repeat dots belong to the bar they point into. Keep the proposed
# barlines in the comparison, but never play or save a guess.
sed -e 's/^|:/|:?/' -e 's/:|$/|?/' "$tmp/pagi.angka" > "$tmp/dots.angka"
for source in pagi dots; do
    status=0
    "$proof" --readings "$tmp/$source.angka" "$tmp/dots.angka" > "$tmp/report" 2>"$tmp/diagnostic" || status=$?
    test "$status" -eq 40
    grep -Fxq 'by bar ✓✓✓??✓' "$tmp/report"
    grep -Fxq '  opening barline unverified' "$tmp/report"
    grep -Fxq '  closing barline unverified' "$tmp/report"
    if grep -Fq 'start  <' "$tmp/report"; then exit 1; fi
    if [[ $source == pagi ]]; then grep -Fxq '  end  <:|> vs <|>' "$tmp/report"; fi
done
if "$proof" --route "$tmp/dots.angka" > "$tmp/report" 2>"$tmp/diagnostic"; then exit 1; fi
test ! -s "$tmp/report"
grep -Fq 'bar 4: unverified opening barline' "$tmp/diagnostic"
grep -Fq 'bar 5: unverified closing barline' "$tmp/diagnostic"
status=0
"$bin" -o "$tmp/keep.mscz" "$tmp/dots.angka" 2>"$tmp/diagnostic" || status=$?
test "$status" -eq 40
cmp "$tmp/senja.mscz" "$tmp/keep.mscz"

# A missing return invalidates the draft. Keep the other written bars
# gradable and charge each missing sign to the bar before it.
sed '/^Fine$/d; /^D\.C\. al Fine$/d' "$tmp/kembali.angka" > "$tmp/no-signs.angka"
status=0
"$proof" "$tmp/kembali.angka" "$tmp/no-signs.angka" > "$tmp/report" || status=$?
test "$status" -eq 1
grep -Fq 'by bar ✓✓✓✓×✓✓✓×' "$tmp/report"
grep -Fq 'sign  <Fine> vs <>' "$tmp/report"
grep -Fq 'sign  <D.C. al Fine> vs <>' "$tmp/report"
sed '/^D\.C\. al Fine$/d' "$tmp/kembali.angka" > "$tmp/no-return.angka"
status=0
"$proof" "$tmp/kembali.angka" "$tmp/no-return.angka" > "$tmp/report" 2>"$tmp/diagnostic" || status=$?
test "$status" -eq 40
grep -Fq 'by bar ✓✓✓✓✓✓✓✓×' "$tmp/report"
grep -Fq 'sign  <D.C. al Fine> vs <>' "$tmp/report"
sed -e 's/5_/5/' -e 's/gi te-lah/gi te-luh/' -e 's/Burung/Burang/' "$tmp/pagi.angka" > "$tmp/draft.angka"
status=0
"$proof" "$tmp/pagi.angka" "$tmp/draft.angka" 4 > "$tmp/report" || status=$?
test "$status" -eq 1
grep -q 'bar 1 differs in notation' "$tmp/report"
grep -Fq 'beat 1  <5_> vs <5>' "$tmp/report"
grep -q 'bar 2 differs in lyrics' "$tmp/report"
grep -Fq 'verse 1  <gi te-lah da-tang> vs <gi te-luh da-tang>' "$tmp/report"
grep -q 'bar 4 unverified' "$tmp/report"
grep -Fxq 'by bar ××✓?✓✓' "$tmp/report"
grep -q 'bars 3/6, header exact, stanza lines 1/2' "$tmp/report"

# Glare at the start of the first system can hide the key and meter.
# Neither a matching gap nor a correct bar earns credit for the header.
sed -e 's/^do = bes$/do = ?/' -e 's/^4 ketuk$/? ketuk/' "$tmp/pagi.angka" > "$tmp/heading.angka"
for source in pagi heading; do
    status=0
    "$proof" --readings "$tmp/$source.angka" "$tmp/heading.angka" > "$tmp/report" 2>"$tmp/diagnostic" || status=$?
    test "$status" -eq 40
    grep -Fxq 'header line 1 unverified' "$tmp/report"
    grep -Fxq 'header line 2 unverified' "$tmp/report"
    grep -Fxq 'bars 6/6, header unverified, stanza lines 2/2' "$tmp/report"
done
cp "$tmp/pagi.angka" "$tmp/protected.angka"
status=0
"$bin" -o "$tmp/protected.angka" "$tmp/heading.angka" 2>"$tmp/diagnostic" || status=$?
test "$status" -eq 40
cmp "$tmp/pagi.angka" "$tmp/protected.angka"
grep -Fq 'heading.angka:1:6: unverified key' "$tmp/diagnostic"
grep -Fq 'heading.angka:2:1: unverified meter' "$tmp/diagnostic"

# A doubtful credit and stanza ending leave all bars available
# for comparison, including when both readers guessed identically.
sed -e 's/^Kredit /Kredit? /' -e 's/^V    /V?    /' "$tmp/pagi.angka" > "$tmp/text.angka"
status=0
"$proof" "$tmp/pagi.angka" "$tmp/text.angka" > "$tmp/report" 2>"$tmp/diagnostic" || status=$?
test "$status" -eq 40
grep -Fq 'second.angka:5:7: unverified Kredit text' "$tmp/diagnostic"
grep -Fxq 'header line 5 unverified' "$tmp/report"
grep -Fxq 'stanza line 2 unverified' "$tmp/report"
grep -Fxq 'bars 6/6, header unverified, stanza lines 1/2' "$tmp/report"
if grep -Fq ' vs ' "$tmp/report"; then exit 1; fi
sed -e 's/vokal/suara/' -e 's/terbang/terbang!/' "$tmp/text.angka" > "$tmp/other.angka"
status=0
"$proof" --readings "$tmp/text.angka" "$tmp/other.angka" > "$tmp/report" 2>"$tmp/diagnostic" || status=$?
test "$status" -eq 40
grep -Fq 'header line 5  <Kredit Latihan vokal> vs <Kredit Latihan suara>' "$tmp/report"
grep -Fq 'stanza line 2  <V    Burung kecil terbang> vs <V    Burung kecil terbang!>' "$tmp/report"
grep -Fxq 'bars 6/6, header unverified, stanza lines 1/2' "$tmp/report"

# A plausible word or even an exact guess stays unverified. Keep
# checking the number of attacks and don't publish a tentative row.
sed -e 's/w2: Bu-/w2?: Bu-/' -e 's/w1: La-ngit pun/w1?: La-ngit/' \
    "$tmp/senja.angka" > "$tmp/tentative.angka"
status=0
"$bin" --lyrics-check "$tmp/tentative.angka" > "$tmp/chart" 2>"$tmp/diagnostic" || status=$?
test "$status" -eq 1
test ! -s "$tmp/chart"
grep -Fq 'tentative.angka:7:3: bar 1, verse 2: unverified lyrics' "$tmp/diagnostic"
grep -Fq 'tentative.angka:12:6: bar 3, verse 1: 3 sung notes, 2 slots' "$tmp/diagnostic"
status=0
"$proof" "$tmp/senja.angka" "$tmp/tentative.angka" > "$tmp/report" 2>"$tmp/diagnostic" || status=$?
test "$status" -eq 40
grep -Fxq 'by bar ?✓?✓' "$tmp/report"
grep -Fxq '  verse 2 unverified' "$tmp/report"
grep -Fq 'verse 1  <La-ngit pun> vs <La-ngit>' "$tmp/report"
sed 's/w2: Bu-/w2?: Bu-/' "$tmp/senja.angka" > "$tmp/guess.angka"
status=0
"$proof" --readings "$tmp/guess.angka" "$tmp/guess.angka" > "$tmp/report" 2>"$tmp/diagnostic" || status=$?
test "$status" -eq 40
grep -Fxq 'by bar ?✓✓✓' "$tmp/report"
status=0
"$bin" -o "$tmp/keep.mscz" "$tmp/guess.angka" 2>"$tmp/diagnostic" || status=$?
test "$status" -eq 40
cmp "$tmp/senja.mscz" "$tmp/keep.mscz"

# A proposed beat is checked at its written duration. A matching guess
# still costs a bar and the comparison shows the pitch of a wrong one.
sed -e 's/\[23\]/[23]?/' -e 's/\[6\[54\]\]/[6[54^]]?/' \
    "$tmp/senja.angka" > "$tmp/beats.angka"
status=0
"$bin" --lyrics-check "$tmp/beats.angka" > "$tmp/chart" 2>"$tmp/diagnostic" || status=$?
test "$status" -eq 1
test ! -s "$tmp/chart"
test "$(grep -c 'beats.angka:' "$tmp/diagnostic")" -eq 2
grep -Fq 'beats.angka:5:9: bar 1: unverified music at beat 2' "$tmp/diagnostic"
status=0
"$proof" "$tmp/senja.angka" "$tmp/beats.angka" > "$tmp/report" 2>"$tmp/diagnostic" || status=$?
test "$status" -eq 40
grep -Fxq 'by bar ??✓✓' "$tmp/report"
test "$(grep -Fxc '  beat 2 unverified' "$tmp/report")" -eq 2
test "$(grep -c ' vs ' "$tmp/report")" -eq 1
grep -Fq 'beat 2  <[6[54]]> vs <[6[54^]]>' "$tmp/report"
status=0
"$proof" --readings "$tmp/beats.angka" "$tmp/senja.angka" > "$tmp/report" 2>"$tmp/diagnostic" || status=$?
test "$status" -eq 40
grep -Fxq 'by bar ??✓✓' "$tmp/report"
grep -Fq 'beat 2  <[6[54^]]> vs <[6[54]]>' "$tmp/report"
status=0
"$bin" -o "$tmp/keep.mscz" "$tmp/beats.angka" 2>"$tmp/diagnostic" || status=$?
test "$status" -eq 40
cmp "$tmp/senja.mscz" "$tmp/keep.mscz"

# Keep bar positions through a gap. A tie crosses the obscured barline
# here, so filling in a rest would break the next bar's lyric alignment.
sed -e 's/^|: .*$/| ? |/' -e 's/^Refrein$//' -e '/^w1: Ki-ta/d' -e '/^w/s/$/ |/' \
    -e 's/de-ngan/de-ngen/' -e 's/Cahaya/Cahya/' -e 's/Burung/Burang/' \
    "$tmp/pagi.angka" > "$tmp/partial.txt"
status=0
"$proof" "$tmp/pagi.angka" "$tmp/partial.txt" > "$tmp/report" 2>"$tmp/diagnostic" || status=$?
test "$status" -eq 40
grep -Fq 'second.angka:14:3:' "$tmp/diagnostic"
grep -Fq 'draft failed to import' "$tmp/report"
grep -Fq 'bar 4 unverified' "$tmp/report"
grep -Fq 'section  <Refrein> vs <>' "$tmp/report"
grep -Fq 'music  <|: (3 [45)] 6 5~ |> vs <| ? |>' "$tmp/report"
grep -Fq 'verse 1  <Ki-ta ber-nya-nyi> vs <>' "$tmp/report"
grep -Fq 'bar 5 differs in lyrics' "$tmp/report"
grep -Fq 'verse 1  <de-ngan ri-> vs <de-ngen ri->' "$tmp/report"
grep -Fq 'header line 4  <Judul Cahaya Pagi> vs <Judul Cahya Pagi>' "$tmp/report"
grep -Fq 'stanza line 2  <V    Burung kecil terbang> vs <V    Burang kecil terbang>' "$tmp/report"
grep -Fq 'bars 4/6, header differs, stanza lines 1/2' "$tmp/report"

# A missing eighth or a manually flagged bar cannot hide a separate
# misread digit or syllable. Neither bar earns credit.
sed -e 's/1 \[23\] 4/1^ [?3] 4/' -e 's/Se-nja/Se-nya/' -e 's/La-ut/Le-ut/' \
    "$tmp/senja.angka" > "$tmp/partial.txt"
status=0
"$proof" "$tmp/senja.angka" "$tmp/partial.txt" 3 > "$tmp/report" 2>"$tmp/diagnostic" || status=$?
test "$status" -eq 40
grep -Fq 'bar 1 unverified' "$tmp/report"
grep -Fq 'beat 1  <1> vs <1^>' "$tmp/report"
grep -Fq 'beat 2  <[23]> vs <[?3]>' "$tmp/report"
grep -Fq 'verse 1  <Se-nja da-tang> vs <Se-nya da-tang>' "$tmp/report"
grep -Fq 'bar 3 unverified' "$tmp/report"
grep -Fq 'verse 2  <La-ut pun> vs <Le-ut pun>' "$tmp/report"
grep -Fq 'bars 2/4, header exact, stanza lines 0/0' "$tmp/report"
grep -Fxq 'by bar ?✓?✓' "$tmp/report"

# Keep both blind readings independent. Neither the same guess nor
# the same missing beat proves agreement. An answer key must import.
sed -e 's/1 \[23\] 4/1 [?3] 4/' -e 's/5 \[6\[54\]\] 3/?/' \
    -e 's/La-ut/Le-ut/' "$tmp/senja.angka" > "$tmp/left"
sed -e 's/1 \[23\] 4/1 [?3] 4/' -e 's/2 3\\ 2/? 3\\ 2/' \
    "$tmp/senja.angka" > "$tmp/right"
status=0
"$proof" "$tmp/left" "$tmp/right" > "$tmp/report" 2>"$tmp/diagnostic" || status=$?
test "$status" -eq 40
test ! -s "$tmp/report"
status=0
"$proof" --readings "$tmp/left" "$tmp/right" > "$tmp/report" 2>"$tmp/diagnostic" || status=$?
test "$status" -eq 40
grep -Fq 'first.angka:8:3:' "$tmp/diagnostic"
grep -Fq 'second.angka:11:3:' "$tmp/diagnostic"
grep -Fq 'agreement between readings' "$tmp/report"
test "$(grep -c 'unverified' "$tmp/report")" -eq 3
grep -Fq 'music  <| ? |> vs <| 5 [6[54]] 3 |>' "$tmp/report"
grep -Fq 'verse 2  <Le-ut pun> vs <La-ut pun>' "$tmp/report"
grep -Fq 'bars 1/4' "$tmp/report"

# Count all written positions in either order, even if a reader
# missed the final bar and stanza or only the first draft has gaps.
sed -e '/^| 1\^ \. 0 |/,$d' "$tmp/pagi.angka" > "$tmp/short"
for order in short full; do
    left="$tmp/short"
    right="$tmp/pagi.angka"
    if [[ $order == full ]]; then left="$tmp/pagi.angka"; right="$tmp/short"; fi
    status=0
    "$proof" --readings "$left" "$right" > "$tmp/report" || status=$?
    test "$status" -eq 1
    grep -Fq 'bar 6 missing' "$tmp/report"
    grep -Fxq 'by bar ✓✓✓✓✓×' "$tmp/report"
    grep -Fq 'bars 5/6, header exact, stanza lines 0/2' "$tmp/report"
done
status=0
"$proof" --readings "$tmp/left" "$tmp/senja.angka" 4 > "$tmp/report" 2>"$tmp/diagnostic" || status=$?
test "$status" -eq 40
grep -Fq 'bars 0/4' "$tmp/report"

# A short bar and a bad verse number must not suppress or stall a report.
sed -e 's/5 \[6\[54\]\] 3/[56] [[54]3]/' -e 's/w1: La-ngit/w999999999: La-ngit/' \
    "$tmp/senja.angka" > "$tmp/bad.angka"
status=0
"$proof" "$tmp/senja.angka" "$tmp/bad.angka" > "$tmp/report" 2>"$tmp/diagnostic" || status=$?
test "$status" -eq 40
grep -Fq 'short bar inside the music' "$tmp/diagnostic"
grep -Fq 'beat 3  <3> vs <>' "$tmp/report"
grep -Fq 'bar 3 invalid lyric row' "$tmp/report"
grep -Fq 'bars 2/4' "$tmp/report"

# Compare whole beat groups and keep the verse number when a row is missing.
sed -e 's/\[6\[54\]\]/[6[54^]]/' -e '/^w2: ca-ha/d' "$tmp/senja.angka" > "$tmp/draft.angka"
status=0
"$proof" "$tmp/senja.angka" "$tmp/draft.angka" > "$tmp/report" || status=$?
test "$status" -eq 1
grep -Fq 'bar 2 differs in notation lyrics' "$tmp/report"
grep -Fq 'beat 2  <[6[54]]> vs <[6[54^]]>' "$tmp/report"
grep -Fq 'verse 2  <ca-ha-ya be-ning> vs <>' "$tmp/report"
grep -Fq 'bars 3/4' "$tmp/report"

# Equal durations do not imply equal ink. Extra subdivisions and dots
# count even when the checked writer produces the original score.
sed -e 's/| 1 \[23\]/| [1.] [23]/' -e 's/\[6\[54\]\]/[[6.][54]]/' "$tmp/senja.angka" > "$tmp/draft.angka"
status=0
"$proof" "$tmp/senja.angka" "$tmp/draft.angka" > "$tmp/report" || status=$?
test "$status" -eq 1
grep -Fq 'beat 1  <1> vs <[1.]>' "$tmp/report"
grep -Fq 'beat 2  <[6[54]]> vs <[[6.][54]]>' "$tmp/report"
grep -Fq 'bars 2/4' "$tmp/report"
sed -e 's/| 1 /|   1  /' -e '/^w/s/$/ |/' "$tmp/senja.angka" > "$tmp/draft.angka"
"$proof" "$tmp/senja.angka" "$tmp/draft.angka" | grep -q 'bars 4/4'

# A final printed barline is part of the syllable. In a draft with
# gaps it must survive with or without the optional checkpoint, even
# after a printed backslash. An even run of backslashes ends in text.
cat > "$tmp/quoted.angka" <<'EOF'
do = c
2 ketuk

| 1 2 |
w1: Pa-gi\|
w2: La na\\
w3: La na\\\|
| 3 4 |
w1: Si-ang\*
EOF
sed -e '/^w/s/$/|/' -e 's/| 3 4 |/| ? 4 |/' "$tmp/quoted.angka" > "$tmp/incomplete"
status=0
"$proof" "$tmp/quoted.angka" "$tmp/incomplete" > "$tmp/report" 2>"$tmp/diagnostic" || status=$?
test "$status" -eq 40
grep -Fq 'bars 1/2' "$tmp/report"
if grep -Fq 'verse ' "$tmp/report"; then exit 1; fi
sed 's/gi\\||$/gi|/' "$tmp/incomplete" > "$tmp/change"
status=0
"$proof" "$tmp/quoted.angka" "$tmp/change" > "$tmp/report" 2>"$tmp/diagnostic" || status=$?
test "$status" -eq 40
grep -Fq 'verse 1  <Pa-gi\|> vs <Pa-gi>' "$tmp/report"
grep -Fq 'bars 0/2' "$tmp/report"

# A gap in bar two leaves the spelling of bar one unnormalized.
# Allow the same space after a join as the importer, even before
# a hold. A printed hyphen must still preserve the word boundary.
cat > "$tmp/joins.angka" <<'EOF'
do = c
3 ketuk

| 1 2 3 |
w1: Pa- _ gi
w2: Pa\- gi na
w3: Pa\\- _ gi
| 4 5 6 |
EOF
"$bin" -o "$tmp/canonical.angka" "$tmp/joins.angka"
grep -Fxq 'w1: Pa-_ gi' "$tmp/canonical.angka"
sed 's/| 4 5 6 |/| ? |/' "$tmp/joins.angka" > "$tmp/incomplete"
status=0
"$proof" "$tmp/canonical.angka" "$tmp/incomplete" > "$tmp/report" 2>"$tmp/diagnostic" || status=$?
test "$status" -eq 40
grep -Fxq 'by bar ✓?' "$tmp/report"
sed 's/\\- gi/\\-gi/' "$tmp/incomplete" > "$tmp/change"
status=0
"$proof" --readings "$tmp/change" "$tmp/canonical.angka" > "$tmp/report" 2>"$tmp/diagnostic" || status=$?
test "$status" -eq 40
grep -Fq 'verse 2  <Pa\-gi na> vs <Pa\- gi na>' "$tmp/report"
grep -Fxq 'by bar ×?' "$tmp/report"

# Compare bar numbers numerically even when their widths differ.
status=0
"$proof" "$tmp/senja.angka" "$tmp/draft.angka" 10 > "$tmp/report" || status=$?
test "$status" -eq 2
grep -q 'unknown bar 10' "$tmp/report"
{
    head -4 "$tmp/senja.angka"
    for _ in {1..3}; do tail -12 "$tmp/senja.angka"; done
} > "$tmp/long.angka"
status=0
"$proof" "$tmp/long.angka" "$tmp/long.angka" 2 10 > "$tmp/report" || status=$?
test "$status" -eq 1
grep -q 'bars 10/12' "$tmp/report"
grep -Fxq 'by bar ✓?✓✓✓✓✓✓✓?✓✓' "$tmp/report"

# Holds still differ from skips in the file. Neither prints a baseline
# extender on numbered staves, even for a wide syllable on sixteenths.
printf 'do = f\n4 ketuk\n\n| 5 7_ 0 [1[2^4/]] |\nw1: Di te pi pantai _\n| 1 . . 0 |\nw1: biru\n' > "$tmp/hold.angka"
sed 's/pantai _/pantai */' "$tmp/hold.angka" > "$tmp/skip.angka"
for word in hold skip; do
    "$bin" -o "$tmp/$word.mscz" "$tmp/$word.angka"
    for ext in angka mscz; do
        "$bin" -T 20 -r 150 -o "$tmp/$word-$ext.svg" "$tmp/$word.$ext"
    done
done
for ext in angka mscz; do
    if grep -q 'class="LyricsLineSegment"' "$tmp/hold-$ext-1.svg"; then exit 1; fi
    "$bin" --lyrics "$tmp/hold.$ext" | grep -Fq 'pantai _'
    "$bin" --lyrics "$tmp/skip.$ext" | grep -Fq 'pantai *'
    if grep -q 'class="LyricsLineSegment"' "$tmp/skip-$ext-1.svg"; then exit 1; fi
done

# The two opening slurs cover eighths. Both syllables continue a
# word. Keep both holds when exporting standard notation.
"$bin" -o "$tmp/melisma.mscx" "$tmp/melisma.mscz"
test "$(grep -c '<ticks_f>1/8</ticks_f>' "$tmp/melisma.mscx")" -eq 4
test "$(grep -c '<extend/>' "$tmp/melisma.musicxml")" -eq 8
"$bin" --lyrics-check "$tmp/melisma.mscz" > "$tmp/chart"
grep -Fq 'verse 1: 5 attacks, 3 slots with slurs' "$tmp/chart"
grep -Fq 'verse 2: 5 attacks, 5 separate slots' "$tmp/chart"
printf 'w1: Se-mu-a | ber- | nya-nyi ri- | ang |\n' > "$tmp/slurred"
"$bin" --set-lyrics 1 "$tmp/slurred" -o "$tmp/sung.mscz" "$tmp/melisma.mscz"
"$bin" -o "$tmp/sung.angka" "$tmp/sung.mscz"
sed 's/Se-mes-ta/Se-mu-a/' "$tmp/melisma.angka" > "$tmp/expected"
cmp "$tmp/expected" "$tmp/sung.angka"

# A minor with do on A. The syllables must follow the four undotted
# degrees on the page, including the C across the octave boundary.
printf 'w1: Day by day now |\n' > "$tmp/day"
"$bin" --set-lyrics 1 "$tmp/day" -o "$tmp/day.mscz" "$root/pkg/layout/tests/numbered/minor-do.mscx"
"$bin" --lyrics-check "$tmp/day.mscz" > "$tmp/chart"
printf 'bar 1  staff 1  voice 1\n  1\t1  Day\n  2\t1  by\n  3\t1  day\n  4\t1  now\n' > "$tmp/expected"
cmp "$tmp/expected" "$tmp/chart"
