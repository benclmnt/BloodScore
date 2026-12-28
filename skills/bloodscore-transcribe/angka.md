# Transcribe a notasi angka hymnal

Use this path for a supplied page of movable-do digits. Work in a fresh directory and keep the source intact. For a PDF, render at 300 dpi with `pdftoppm -r 300 -png book.pdf page`. For a photo, inspect the original at full resolution. Check where the requested hymn starts and ends, especially on pages showing two hymn numbers.

## Read the page twice

First inventory the title and number, key, meter, pickup, bars per system, repeat boundaries, refrain, double bar, aligned verses, stanzas, credits and cross-references. Keep an ordered list of bar numbers for each printed system. A system break can occur inside a bar.

Then transcribe one bar at a time into UTF-8 `hymn.angka`. Use the [format guide](../../docs/numbered-notation.md) and the original [example](../../pkg/angka/tests/pagi.angka). Use the Dutch spelling in the heading, e.g. `do = bes`. Preserve punctuation and case. Read pitch first, then duration, then lyrics. Count up to the printed meter after each bar.

- One digit or bracket group fills a quarter. Each pair of brackets splits its slot into two equal parts. `[56]` shares one line, `[[12][34]]` shares two. Copy each rest as `0`.
- Check the depth of the lines against the meter. Two neighboring groups `[12] [.3]` take two beats. Adding one shared outer line gives `[[12][.3]]`, just one beat. In small print a narrow gap between the lines can disappear. Count the other beats before choosing.
- If two lines look like one thick stroke, trace each edge from left to right. In `[6_[2^5_]]` the second line starts over the 2. In `[[6_2^][.5_]]` it starts over the low 6 and there is a continuation dot between 2 and 5. Both readings take one beat and three syllables. Check the line endpoints and the dot separately in the proof.
- Read vertical dots separately from horizontal ones. `1^` has a high octave dot, `1_` a low one. A dot to the right is a continuation. In `5 [.6]`, 5 lasts a beat and a half. A diagonal across a digit belongs to its pitch, e.g. `4/` or `7\`. A comma high beside a digit can be a breath, written `'`. A fermata (an arc over a dot) above a digit or a zero is `@` right after its strokes and octave dots, as in `5@`, `1^@)` or `0@`.
- In jianpu, check which digits have underlines, especially short lines under a single digit. For three digits spanning two beats, separate underlines on the first and last give `[17] [.4]`. A shared line under the last two gives `1 [74]`. Both take three syllables. In the first reading the 7 starts half a beat earlier and lasts a full beat, so the transcription needs a continuation even though there is no printed dot.
- Follow the underside of each shared underline from end to end. In `[7_6_]` there is a dot below **each** end. In small print the dot under 6 can look like the tip of the line. Check it against `[7_6]` in a proof at the same scale. Both readings pass the lyric count.
- In small print, compare adjacent copies of a digit independently. For `[1^[4/4]]`, trace the rising stroke below the first 4 and check whether another stroke extends below the second. For a possible low 6, look for white space between the bottom of the loop and a separate dot. Compare with a clear 6 elsewhere on the page.
- Trace the ties and slurs below the digits in notasi angka, above in jianpu. For `| [(17_)] [(13)] 3 |` write `w1: Se-mes-ta`. Each slur takes one syllable. The underscore after 7 is a low dot. If another verse articulates all five notes, give it all five slots, as in `w2: Pa-gi di si-ni`. Check both counts and the expanded holds in `--lyrics-check`.
- For each bar, number the aligned verse rows `w1:`, `w2:` and so on. Hyphenate divided words. Use `_` for holds outside slurs, `*` for skips and `~` between words on a single note. Rests, tied continuations and prolongation dots consume no syllables. Place `Refrein` on a line before its bar. Use `V ` rows at the end for later verses printed as paragraphs, including their numbers.
- Copy the printed word and choose the meaning. For a refrain printed first, put `Fine` after its last lyric row. If the verse ends with the word *Refrain* meaning return to the start and stop at Fine, write `D.C. al Fine: Refrain`. Copy a translated stop as `Fine: Selesai`. Check for a segno, a coda or a named destination such as `Label A` before choosing the return. For example, `Ulang A: Ulang dari A` returns to that label. Keep MSCZ for playback.
- Copy system breaks between bars with a separate `Break` line after the lyrics and any closing sign. Fine and a later Refrein already start a new line after and before them respectively. On slides or cramped scans, mark the sung phrases instead, one line of hymn text per system. Follow the words through the barlines. Avoid splitting a word or slur just because the source ran out of room.
- When an arc ends at the right margin, check the first digits of the next line for the rest of that arc. In `| … (7 |` followed by `Break` and `| 1 [2)2] 5 1^ |`, the first syllable on the new line belongs to the **second** 2. A pickup can also put the printed measure numbers one behind the bar numbers in the proof. Keep counting from the pickup.
- Check that a line break hasn't turned a continuation into an attack. A duration over a bar line needs a tie. Do not invent unreadable pitches or missing text. Record the bar, beat and alternatives for each uncertain mark and request a clearer crop when necessary.
- Count the pickup and the closing bar independently. A short pickup may be balanced by a short ending after a repeat. In four beats, a one-beat pickup and a three-beat ending can both be complete as printed. Check the barlines before adding any rest or continuation.

## Render and compare

```sh
bscore --lyrics-check hymn.angka
bscore -T 30 -r 200 -o proof.png hymn.angka
bscore -o proof.pdf hymn.angka
bscore -o proof.mscz hymn.angka
bscore -o check.angka hymn.angka
diff -u hymn.angka check.angka
```

Group the `--lyrics-check` diagnostics by bar. If both verses have one more syllable than sung notes, first look for a missed attack or a spurious tie in that bar. Compare each row with the source before inserting a skip or hold. Rerun the check after fixing the rows, including any holds crossing into the next bar. Never use force to pass a damaged bar.

When glare covers the start of the first system, use `do = ?` for a hidden key and `? ketuk` or `?/4` for a hidden beat count. Keep the readable field if only one is missing. Check the lyric slots and written ties now. A run of four-beat bars cannot establish what was printed. Read the heading from a clearer shot and check the draft again for pitch limits and bar lengths. Either gap blocks export and leaves the header unverified in the report.

For an uncertain aligned lyric row, mark the **verse number** in the draft, e.g. `w2?: Pa-gi _`. Keep the readable text and flag each affected row on both sides of a barline. The checker reports the row and still checks its slots wherever the music allows. The flag blocks export. A question mark in the words alone will print as punctuation. Recheck the entire row against a clear shot before removing the flag.

For a tie mismatch, compare both printed digits, their octave dots and their accidental strokes. Check whether the arc is a slur. For example, `2~` followed by `2^` could indicate a missed dot, an extra dot or a misread arc. The checker defers the lyrics in the bar where the tie ends. Resolve the arc from the page before editing any syllables.

Even a matching pair can be an octave off. Inspect both ends of every tie at full size, especially across a line break. In angka, look for a low dot between each digit and the arc below it. In jianpu, look for a high dot between each digit and the arc above it. Compare with an untied copy of the same digit. Flag both bars when a tie across a barline leaves the register uncertain.

On two tied eighths in small angka print, the tips of the arc can look like low dots. Render `[2~2]` and `[2_~2_]` at the same size. Look for two separate round marks centered under the digits. Check for high dots between each digit and the duration line separately.

An arc joining identical digits can also be a slur. Look under the second digit for a fresh syllable in **any** aligned verse. For example, two syllables under a pair of 3s support `(3 3)`. The reading `3~ 3` has only one attack. If the second column is blank, check for a hold or skip before deciding.

For a page with repeated notes, trace the arcs on the photo with the draft hidden. Write one line per arc in `photo.arcs`, in the order the arcs **end**. Use `bar:digit` for each endpoint. Start both counts at 1, count the pickup as bar 1, include zeros and tied digits, and skip continuation dots and dashes. For `| 0 [3~3] 4 (5 | 5) 6 7 1^ |` the scan is

```text
tie 1:2 1:3
slur 1:5 2:1
```

When two arcs end together, list the tie first. Compare with the complete reading from the repository root.

```sh
pkg/angka/tests/proof.sh --arcs hymn.angka > draft.arcs
diff -u photo.arcs draft.arcs
```

If the endpoints match but the arc type differs, check the other verse before changing the words. For example, `2 [4~4] 6 4` and `2 [(44)] 6 4` both accept `ri ber-nya-nyi`. A fresh syllable on the second 4 in another row supports the slur. If both readings remain possible, keep the affected beats flagged.

For a return, trace the playing order on the photo before checking the draft. Number the written bars from 1, including the pickup. Follow the jump once and write down each bar you visit, including repeats. Compare this with the player’s order from the repository root:

```sh
pkg/angka/tests/proof.sh --route hymn.angka
```

At a repeat, look for two vertically aligned dots beside the double bar. Dots on the right start the **next** bar with `|:`. Dots on the left end the **preceding** bar with `:|`. If glare obscures them, mark the proposed barline `|:?`, `:|?` or `|?` until you can verify it. Keep the question mark attached. In `|:? 1 2 |` both digits are clear. The flag blocks export and the route check but preserves the lyric check. A breath above the line belongs to the previous note or rest even at a repeat start.

For example, a pickup, a bar starting at the segno and ending at *Ke Coda*, a bar ending at *Kembali*, then a coda can give `1 2 3 2 4`. Write `Segno` before bar 2, `To Coda: Ke Coda` after it, `D.S. al Coda: Kembali` after bar 3 and `Coda` before bar 4. With `D.C. al Coda: Kembali` the same printed word sends the singer back through the pickup: `1 2 3 1 2 4`. An identical picture cannot settle this difference. If the return point is unclear, ask before choosing it.

Keep an uncertain marker or jump in the draft with a leading `? `, as in `? Segno` or `? D.S. al Coda: Kembali`. This blocks export without losing the words or the lyric checks. A visible segno alone does not settle the jump. Check the **end** of the instruction: *dari awal* sends the singer to the beginning, *dari tanda* to the sign. If glare hides the words, leave the proposed meaning flagged without a colon and request the right margin. Verify the words and trace the route before clearing the flags. Check the breath below each instruction too.

If you can read the beat but doubt a mark, append `?` to the **complete beat**, e.g. `7\?` for a possible flat or `[26_]?` for a possible low dot. This keeps the proposed rhythm, ties and lyric count available for checking and blocks export. If a tie crosses the barline, check both ends before changing any words in the next bar. Clear each flag only after verifying the beat against the page.

If glare hides a digit, keep its position in a working draft with `?`. Preserve the visible duration lines. For example, in `[3[?2~]]` the third sixteenth is hidden and the last 2 starts a tie. If you cannot see the subdivision, mark the entire beat as unreadable, as in `| 1 ? [23] 4 |`. Use `| ? |` for a whole hidden bar.

If you can trace every arc at a single obscured note, copy its visible marks onto the `?`. For example, `[2(?]` starts a slur on the second eighth, and `[6?~]` ties that eighth to the next note. Check that the next note has no new syllable. Write `?)` for a slur ending on the hidden note or `(?)` where two slurs meet. Keep a visible breath with `?'`. If an arc might be hidden too, use a bare `?` and record the possible marks separately.

With the arcs clear, keep any legible accidental stroke and octave dots on the hidden digit. In `[2?^~]` the second eighth has one high dot and a tie. Check for the same dot on the next note. The checker allows a stroke on that note because the stroke on the hidden digit is unknown. If glare hides part of a stack of dots, leave the octave off and record the possible counts separately.

Run `bscore --lyrics-check draft.angka`. Each gap prevents export. If only pitches are hidden and every `?` carries a mark, check the lyric counts in that bar too. Each marked gap counts as one note, so `[2?~]` takes two syllables and `[2~?']` takes one when the 2 is a fresh attack. If a breath might follow a rest, use a bare `?` and record the breath separately.

A bare `?` defers that bar's lyrics. Keep every visible note and rest after the gap so the checker can verify ties and lyrics in the next bar. If only continuation dots follow the gap, a hidden tie could still enter a note at the next bar line.

When the checker gives two possible counts, the smaller one assumes a tie and the larger one assumes a new attack. Look at the first column in every verse. A blank can mean a skip, a hold or a tied note. If the verse counts disagree, compare the printed rows vertically and check where each syllable begins. Even unanimous counts cannot prove a tie. Verify the arc in a clearer photo and check the entire draft again.

Rerender and inspect every numbered PNG page beside the source. Compare by bar index even when line breaks differ. For each bar independently record the sequence of digits, accidental strokes, register dots, subdivision levels, continuations, phrase marks and syllables. For repeated digits, scan along the lower edge and then the upper edge of the row separately. A lone low dot is easy to miss among identical neighbors. At either end of a slur check for a low dot touching the arc in angka or a high dot in jianpu.

For small print, hide the draft and record just the digits and their marks in `photo.marks`. Write one line per bar with the bar number, all printed digits together, then each marked position in order. Count from 1 in each bar, including zeros and both ends of ties. Skip continuation dots and dashes. For example, bar 8 with a 2, a lowered 7 and a high 2 gives `8 272 2:\ 3:^`. The final dot belongs to the third digit. Keep a breath with its digit, even if it follows a continuation.

Once the draft is complete, compare the two scans from the repository root.

```sh
pkg/angka/tests/proof.sh --marks hymn.angka > draft.marks
diff -u photo.marks draft.marks
```

Recheck each difference against the source. A matching scan still leaves the duration lines, arcs and words to check in the full proof. Keep any unresolved marks flagged in the draft.

For a rhythm check, hide both readings and trace the duration lines alone. Write one line per bar in `photo.rhythm`, starting with its bar number. Use `x` for each pitched digit and `r` for each zero. Include both ends of a tie. Append the number of lines crossing each digit, omitting zero. Count the lines at the center of the digit, even if a stroke continues to its neighbor.

- In angka, give each horizontal continuation dot its own space and count the lines over it too. The first bar `[17] [.4]` gives `1 x1 x1 .1 x1`.
- In jianpu, count underlines. The same bar gives `1 x1 x x1`. The middle digit lasts a full beat. For `1 [74]` the scan gives `1 x x1 x1`. A dash gets its own space, as in `2 x - x x`. Attach augmentation dots to their digits, as in `3 x. x1` for `5 [.6]`.

Choose the style on the photo and run the check on a complete `.angka` draft.

```sh
pkg/angka/tests/proof.sh --rhythm angka hymn.angka > draft.rhythm
diff -u photo.rhythm draft.rhythm
```

For a jianpu source use `--rhythm jianpu`. Compare the first difference with the source before changing any bracket. In angka this checks the draft as written, so `[1.]` retains its line and dot even if the exported page simplifies it to `1`. Check the beam endpoints, barlines and arcs in the rendered proof.

For example, in small jianpu print the last two digits of `[1[54]]` share a second underline. If the ink runs together under 5, check the underside of 1 too. One line under 1 and two under both 5 and 4 give `x1 x2 x2`. Two short second lines at opposite ends give `x2 x1 x2`, written `[[15][.4]]`. The pitches and three lyric slots agree in both readings.

Trace slurs across barlines and around glare. In `| ? 2 3) 4) |` the gap could hide the start of a slur ending on 3. The checker flags the second ending on 4. Recheck both curves once the hidden note is visible. Two slurs can meet at one digit, as in `(1 (2) 3)`.

When a slur ends at a pair of beamed digits, check the final digit of the pair alongside the next beat. For example, in `(6_ [41^)] 1^ .` both 1s have high dots. In notasi angka both dots sit directly above their digits. The first raises the line over the pair. If only the second dot is clear, render the pair with and without the first dot and compare the space below the line. The arc alone cannot settle the reading.

For small print, compare an enlarged proof and a second proof at the source scale. Match the digit heights in the second proof. When two digits share duration lines, count the dots above the pair and check which digit each dot sits over. For a suspected high dot, follow the top line to the end of the group. Look for a separate mark centered over the digit. In particular, compare a final 2 with other 2s on the page. A thick line ending or a breath just to its right can suggest a high dot. If still unsure, render both readings (`[1[12']]` and `[1[12^']]`, for example) and flag the bar if the source cannot distinguish them.

For a 4, compare its diagonal with other 4s on the page. Check for a second stroke crossing the figure before adding `/`. Then check just above the tip of the stroke for an octave dot. In small angka print a high dot can touch the underside of a duration line. Compare `[[4/^4/]6_]` with `[[4/^4/^]6_]` at the photo's scale. The lines are at the same height in both readings. Enlarge the crops and look directly above the second 4 for a dark spot hanging below the lower line. Flag the beat if the two readings still look alike.

Check each verse independently. A slurred syllable sits under the first digit. A centered hyphen means the word continues. A long gap may have several. Count the syllables, not the hyphens. A whole word can have a blank space below the rest of the arc. BloodScore prints no baseline extenders on numbered staves. For a source that uses them, follow each line to the last held digit. Without a slur, `Pa-_ gi` holds **Pa** through the next attack and joins it to **gi**. Use the expanded chart to tell holds from skips. Flag a doubtful reading with `w1?:`. Count the pickup as bar 1.

For two rows with similar words, hide the draft and write the **digit positions where syllables start** in `photo.positions`. Count written digits from 1 in each bar, including zeros and tied digits but not dots or dashes. Use `-` between syllables of one word and `,` between words. Leave a trailing `-` if the word continues into the next bar. Omit rows with no starts. Keep the bar number even for a silent bar.

For example, under `| 0 (3 3) [33] |`, the rows `w1: Pa-gi ku` and `w2: Pa-gi _ ku` both have three syllables. Only the second verse sings on the second 3. The scan for bar 1 is `1 w1:2-4,5 w2:2-3,5`. Compare with the expanded lyric chart of a complete draft:

```sh
pkg/angka/tests/proof.sh --positions hymn.angka > draft.positions
diff -u photo.positions draft.positions
```

Check a hyphen over a blank column against the **preceding** syllable. Under four digits, `me-na-_ ri` gives `1-2-4`, while `me-na _ ri` gives `1-2,4`. Both put the syllables in the same places. This scan cannot distinguish a skip from a hold, a slur from a tie, or a wrong letter. Check the arcs, words and breaths separately.

On a page with several aligned verses, read the final column of each bar vertically as well. If two rows end in the same syllable, verify that they still match in the proof. Check the first letter against other examples on the page, especially small `la` and `na`. At a system break look for the breath beside the last digit, even when the proof fits another bar on that line.

When two rows end with the same word, cover the first row and read the second from its beginning again. For instance, `Da-un se-juk` and `Pa-gi se-juk` have identical slot counts and endings. Check the letters under the first two attacks separately. A tie from the preceding bar can shift both starts one column to the right.

Follow a divided word across a barline one verse at a time. In `| 1 2 3 4~ | 4 5 6 7 |` the second 4 has no lyric slot. For a syllable `Pa-` on the first 4, check whether `gi` sits under 5 or 6. If the line from `Pa-` reaches 5 and `gi` sits under 6, start the new lyric row with `_ gi`. On pages that omit extenders, a blank under 5 alone cannot distinguish `_ gi` from `* gi`. Flag the row if the phrasing is unclear. Check the pickup too. A word can cross the first barline in only one of the two verses.

Check the position of short rests inside each beat. In `| 4 [60] [06] |` after a tie into 4, both 6s take syllable slots. The first falls on beat two, the second halfway through beat three. If the singer skips the first 6 and sings only on the last 6, write `* Pun` for the word *Pun*. Neither zero needs a skip.

For a long tie, count the continuation marks on each side of the barline. In `| 1 2 3~ . | 3' . . . |`, the 3 lasts six beats. Write the tie and breath on their digits even when the printed breath comes after the last dot. The second bar takes no lyric row. A bar of four zeros also takes no row. If only the outer zeros are visible, keep the middle beats unknown until you can check them.

Scan above every barline for a breath, including single lines in the middle of a system. Follow the curve of the page. A comma just before a barline can sit much higher than the last digit. At a closing repeat, the two repeat dots sit beside the barline at digit height. In `[61'] :|` write the breath inside the brackets. After a retake, check the unobscured ends of the system again too.

Read each lyric row as whole words across barlines before grading. If a word looks odd, check the letter shapes against the page. For example, `ber-la-han` and `per-la-han` take the same three slots. Look for the stem above or below the line before choosing. Keep the printed spelling even if it is unfamiliar.

Check punctuation separately on each row. For a small comma, look for the tail below the baseline and compare with a period elsewhere on the page. A printed asterisk can sit against the preceding syllable or under a digit of its own. Write `la\* *` for a marked syllable followed by a blank attack and `la \*` for a separate printed star on the second attack. Keep escapes even in incomplete drafts. In `w1: La na\| |` only the last vertical line is a checkpoint.

For a difficult page, hide the draft and make a second reading from the source alone. Keep the same bar positions in both drafts, using `| ? |` for a wholly unreadable bar. Compare them from the repository root.

```sh
pkg/angka/tests/proof.sh --readings first.angka second.angka
```

Each difference shows the two readings in order. A beat includes its whole subdivision group. Each verse keeps its printed row number, with `<>` for an absent row. Recheck the disputed beat or row in the photo before changing either reading. The bar count here measures agreement between readings. Reserve accuracy claims for comparisons against a known original.

If either draft fails to import, `--readings` compares the written rows and returns 40. A gap on either side leaves the bar unverified, even if both readers missed the same mark. List uncertain guesses from both readings after the filenames. Check the bar inventory before interpreting the counts. A missing row of music shifts every later comparison.

Finish with a full-page proof. A crop around the music and stanzas can leave the credits outside the review. Enlarge the credit separately and copy it again with the draft hidden. Compare the two readings, especially similar openings such as *Lagu dan* and *Syair dan*. Recheck standalone verses and credits character by character, including initials, years and cross-references. Follow a wrapped credit to its last line, even if only the reference number appears there. Use one `Kredit` line per credit. Check the top right beside the key and meter, above the refrain label. Check the first and last words of the title and credit again on the exported page. Correct the text, rerender and repeat until each readable mark agrees.

Keep doubtful text outside the music in the draft too. Flag the label of each affected line, for example `Kredit? Lagu dan nada` or `V?    Di mana?`. Use `Nomor?` and `Judul?` for the hymn number and title. Preserve indentation and punctuation. The flags block export while allowing lyric checks. Verify each line separately before removing the flag.

Report exact bars divided by total bars, before and after correction. An uncertain mark makes its bar unverified. List each remaining discrepancy and whether glare, curvature, small print or something else obscured the evidence. Score headers and stanza lines separately. Deliver the checked text and requested outputs. A round trip checks the encoding. Only comparison with the source checks the transcription.

## Measuring a trial with an answer key

For a repeatable **simulated** trial, build the CLI and generate eight original pages from a fresh seed. Use a new output directory for each run.

```sh
blood build --frozen bscore.main -o app/bscore/bscore
pkg/angka/tests/camera.sh out/trial 82487
```

Read only `out/trial/photos/`. Each notation has a different exercise for each condition. The JPEGs simulate a tilted camera, tinted paper, uneven light and blur. The harder shots add glare, page curl or smaller type. The generator varies the pickup length, ties across barlines, lyric font, size and number of sung notes per bar. It splits words across barlines and varies holds and skips after ties. It checks every answer through MSCZ and compares the lyric chart with the print input. Keep `print/` (including the PDFs and PNGs) and `keys/` hidden until grading.

The default meter is 4/4. For a separate trial in 3/4, run `pkg/angka/tests/camera.sh out/triple 491385 3` with a fresh seed. This adds eighth rests on either side of sung notes. Count the last bar after the repeat carefully. With a two-beat pickup it can consist of just one note and an eighth rest sharing one line.

For repeats across a line break in 2/4, run `pkg/angka/tests/camera.sh --pdf-sheet out/repeats 4198537 2`. Include the pickup when tracing the route. Check the first digit on the second system separately from the repeated key heading. A jianpu `1` can have both a high dot and an augmentation dot, as in `1^ [.7_]`. Look directly above the 1 before looking to its right.

Use `pkg/angka/tests/camera.sh out/long 827306 sustain` to practice long notes in 4/4. Each page includes a tie through an entire bar, a different tie ending partway through a bar and four beats of silence.

Use `pkg/angka/tests/camera.sh out/book 913457 hymnal` for a single aligned verse, a refrain and three numbered stanzas. Record both lines of each later verse as printed, including the indentation on the second line. Similar endings can appear under different verse numbers. Check each opening against its number, then check the final punctuation separately.

For the same page format with varying rhythms and extended syllables, run `pkg/angka/tests/camera.sh out/singing 596237 melisma`. Trace each arc independently. In `| … (5 | 6) 7 … |`, write `pa-` at the end of the first row and `gi` under 7 at the start of the next. If the entire bar continues the slur, write `w1: |`.

For two aligned verses, run `pkg/angka/tests/camera.sh out/paired 379821 parallel`. The verses hold syllables across different barlines. Read the second row independently of the first. One verse can start a new syllable under the end of a slur while the other holds. Check the first syllable after each barline against the digit above it in both rows.

Use `pkg/angka/tests/camera.sh --pdf-sheet out/arcs 638251 arcs` to practice distinguishing slurs from ties on identical digits. The first verse holds through a slur. Check the second verse independently, then flag any ambiguous arcs in the single-row refrain.

For octave dots on repeated digits, run `pkg/angka/tests/camera.sh --pdf-sheet out/dots 563298 octaves`. Scan the dots with `--marks` and the lines with `--rhythm` separately. Check for a breath at **every** barline, even after a zero or a group ending in a pair of sixteenths.

For a refrain printed first, run `pkg/angka/tests/camera.sh --pdf-sheet out/return 976241 fine`. Check the dot inside each fermata separately from any octave dots. Follow each long slur across the barline to its last digit. In `| … (3 | [45)] 6 … |`, the syllable under 3 carries through both 4 and 5. Start the next lyric row under 6. Check the double bar at Fine in angka and the return at the end. Export with `--hymn words --order 'R 1 R 2 R 3 R 4 R'` and check the pickup and final word on all five refrain slides.

To practice copying a printed return, run `pkg/angka/tests/camera.sh --pdf-sheet out/phrases 482357 phrases`. Record both credit lines independently, including initials and year. Read the words at the ends of the refrain and verse before choosing the return instructions. Copy the system boundaries with `Break` except for the automatic break after Fine. If an arc runs off the right edge, follow it onto the next line before counting the first syllable there.

For a return to a sign rather than the beginning, run `pkg/angka/tests/camera.sh --pdf-sheet out/route 836421 coda` with a fresh seed. Read both left margins for the segno and coda. Check the words above the rightmost barlines separately from the breaths just below them. Record the playing order independently and compare with `proof.sh --route`. Score each written bar once, even if sung twice.

To cover the return instructions with glare, run `out/route/angkacamera --sheet return out/route/print/angka-glare-1.png > out/return.jpg` before looking at the page. Use only this shot until both readings are frozen. Then combine it with `out/route/retakes/angka-glare.jpg`. Reread the entire affected bars, even the beats outside the reflection. For example, in `[1^(2^] 5)` look for the two dots under the shared line before following the slur from 2 to 5.

To simulate the full A4 print trial, use `pkg/angka/tests/camera.sh --sheet out/sheets 264873 parallel`. This keeps all four edges in view. The small-print page uses the clean shot's camera settings and type size with the page content centered at half scale. Inspect the whole sheet first, including the credits beside the key. Then zoom in on the notation. Check the dots under the ends of beams and the spacing of hyphens at full resolution.

To read from a simulated photograph of the **PDF** sent to the printer, run `pkg/angka/tests/camera.sh --pdf-sheet out/paper 701346 parallel`. This uses `pdftoppm` at 300 dpi. Review with `--sheet` so the proof uses the independent PNG renderer. Expect small differences in the edges of letters and lines. Compare the positions and shapes of marks by eye. After grading, check reproduction with `pkg/angka/tests/camera.sh --pdf-sheet out/replay --readings out/corrected`. For byte comparisons, use the same CLI build and check both trials’ `versions.txt` files. Changes in JPEG rounding can affect the photos even when the print inputs match.

After reviewing the music, export the reading with `bscore --hymn words --order '1 R 2 R 3 R 4 R' -o verses.pdf hymn.angka`. Read each aligned verse and the refrain as whole words. Check the joins across barlines, especially the pickup and the last syllable before a breath. Compare the two lines of each plain stanza with its odd-numbered slide (verse 3 on page 5, for example). Score those lines separately from the music.

To review complete drafts at the same scale and lighting, put them in a separate directory with the same basenames as the shots, for example `out/drafts/angka-clean.angka` and `out/drafts/jianpu-small.angka`. Leave incomplete drafts out. Run this from the repository root.

```sh
pkg/angka/tests/camera.sh out/proofs --readings out/drafts
```

Compare `out/proofs/photos/` with the original shots. This uses only the drafts and the filenames. Matching pictures can still hide different readings under glare. Freeze the reviews and list uncertain bars before grading.

For a full-sheet trial use `pkg/angka/tests/camera.sh --sheet out/proofs --readings out/drafts` to keep the same framing.

Check the right edge of each stanza again before grading. Hide the draft and read just the final word and punctuation of each line from the full-resolution photo, including the last line at the foot of the page. Compare your list with `awk '/^V / {print $NF}' hymn.angka`. In *ini.* the last vertical stroke belongs to the i. For *ini!* look for another stroke above the final dot. Compare it with one in the same typeface and size. If glare obscures the ending in the retake, use the first shot for that line. Record unresolved punctuation separately from uncertain bars.

For the glare pages, freeze both readings from the original shots before opening `retakes/`. These show the same pages with the light moved to the other side. Make a third copy of the reviewed draft. Match each obscured region by system, bar and verse, then fill it from the second shot. Keep the first shot for any regions the new reflection covers. Run `--lyrics-check` again and report the retake score separately.

To test a reflection over the heading, use a fresh full-sheet trial and prepare the first exposure before looking at any pages. For example, run `out/paper/angkacamera --sheet heading out/paper/print/angka-glare-1.png > out/heading.jpg`. Read only `out/heading.jpg` until both drafts are frozen. Then use `out/paper/photos/angka-glare.jpg` as the second exposure. The two views share the same tilt. Check both the pickup and the first word of each stanza when the light moves.

For jianpu, write the heading as Dutch `do =` and a fraction, e.g. `1 = E♭` becomes `do = es` with the printed meter on the next line. Convert prefix accidentals to strokes and underline groups to subdivisions. Locate each dash before filling beats. For example, `7 1 –` gives `7 1 .`, while `7 – 1` gives `7 . 1`. Score the normalized text with the same procedure as for angka. Report simulations separately from physical photos.

Use an original exercise such as `ritme.angka` in [the fixture directory](../../pkg/angka/tests/). Render the PDF, print it and take a straight, well-lit photo and separate shots with glare, page curvature and small print. Use a different unfamiliar page for each condition so a clean reading cannot supply missing marks in the hard photos. Keep the same camera distance for the small-print test and print that page at half size. Include all four page edges and leave the original photo untouched.

Before printing, export the exercise back to `.angka` and compare its beats with the source. Use the exported spelling for the key because the renderer groups slots by duration. For example, it prints `[1.]` as `1`. For whole beats of silence write a separate zero for each beat, as printed.

Give the reader only the photo. Keep each first reading and the corrected reading in separate files. Freeze both before revealing the original. Record unresolved bar numbers for each reading, counting a pickup as bar 1.

From the repository root, score each frozen draft against the original. For example, if bar 2 was unclear on the first pass, run

```sh
pkg/angka/tests/proof.sh pkg/angka/tests/ritme.angka first.angka 2
pkg/angka/tests/proof.sh pkg/angka/tests/ritme.angka corrected.angka
```

The script compares the written beats, refrain label and every aligned verse by printed bar position. It ignores extra spaces between beats and optional lyric checkpoints. An extra line and dot in `[1.]` count as a difference from `1` even though they have the same duration. Score the frozen readings directly so conversion cannot erase these differences.

Keep the visible lyrics in a draft with gaps. Use one row per known bar and stop counting where the number of missing bars becomes uncertain. Never put a placeholder in a score for export.

```sh
pkg/angka/tests/proof.sh pkg/angka/tests/ritme.angka draft.angka
```

Leave off `--readings` when grading against a key. The first file must be valid. If the second fails to import, the script keeps the diagnostic and exit status 40 and compares the written rows directly. It marks bars containing a question mark in the music as unverified. For existing drafts without verse flags, list the uncertain bar numbers on the command line. Keep the original header order and lyric spelling in this mode. Spaces after a word join are optional, so `Pa- _ gi` matches `Pa-_ gi`. A printed hyphen in `Pa\- gi` keeps the following word boundary. Report written matches and the failed import separately. Recover the missing marks from a clearer source before rendering.

Read the differences under each `unverified` bar too. For example, glare over one eighth may leave a wrong octave dot on another beat and a misspelled syllable plainly visible. Record those mistakes separately from the gap. A whole-bar `| ? |` gets a single music comparison because the beat positions are unknown. Count each unverified bar once, even if it contains several errors or the guess matched exactly.

The `by bar` line gives one mark per bar in order, starting with the pickup if present. A ✓ means a match, × a difference or missing bar, and ? an unverified bar. A flagged beat such as `[26_]?` or a flagged verse such as `w2?:` automatically marks its bar unverified, even if the reading matches. With `--readings`, ✓ only means the drafts agree. When grading, the line follows the answer key and the report lists extra bars separately.

The report counts the header and unaligned stanza lines separately. A flag on a heading leaves the header unverified. A flag on a stanza line withholds credit for just that line. The report still shows differences between proposed readings. Any difference, extra material or uncertainty fails the check. Keep digital render checks separate from camera trials.
