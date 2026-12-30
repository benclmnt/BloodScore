# Proofreading a numbered page

Use these checks with the [transcription workflow](angka.md). Compare an independent scan of the source with a complete draft, not with a re-export. Run `pkg/angka/tests/proof.sh` from the repository root with the built CLI or set `BSCORE` to its absolute path.

## Digits and octave dots

Rerender and inspect every numbered PNG page beside the source. Compare by bar index even when line breaks differ. For each bar independently record the sequence of digits, accidental strokes, register dots, subdivision levels, continuations, phrase marks and syllables. For repeated digits, scan along the lower edge and then the upper edge of the row separately. A lone low dot is easy to miss among identical neighbors. At either end of a slur check for a low dot touching the arc in angka or a high dot in jianpu.

If pale, backwards words show through thin paper, follow the **reversed** line of text to see which dots might be part of a letter on the back. Check for a dark dot centered over or under each digit even where the other side prints a word. For example, the high dot on the first digit of a slurred `1^ 5` can disappear into the upright of a backwards letter. Don't discard all light marks by thresholding the image: a real dot may be just as faint. Ask for a second shot with an opaque sheet behind the page and light from the front.

For small print, hide the draft and record just the digits and their marks in `photo.marks`. Write one line per bar with the bar number, all printed digits together, then each marked position in order. Count from 1 in each bar, including zeros and both ends of ties. Skip continuation dots and dashes. For example, bar 8 with a 2, a lowered 7 and a high 2 gives `8 272 2:\ 3:^`. The final dot belongs to the third digit. Keep a breath with its digit, even if it follows a continuation.

Once the draft is complete, compare the two scans from the repository root.

```sh
pkg/angka/tests/proof.sh --marks hymn.angka > draft.marks
diff -u photo.marks draft.marks
```

Recheck each difference against the source. A matching scan still leaves the duration lines, arcs and words to check in the full proof. Keep any unresolved marks flagged in the draft.

Check the alteration on **each** copy of a digit. In `.angka` a stroke changes only its own digit. For `[1^[4/4]]`, trace the rising stroke below the first 4 and check whether another stroke extends below the second. For `[5\5]`, compare the second 5 with a plain 5 elsewhere on the page before adding any stroke. For a possible low 6, look for white space between the bottom of the loop and a separate dot. [Compare all the 6s](#comparing-small-marks) in reading order, including the first digit after each barline. In `6_ 2^ 5 [60']` it's easy to notice the high 2 and read both 6s alike.

### Comparing small marks

To see several marks from **one photo** at the same scale, choose their centers in pixels from the top left of the full-resolution image. For a phone JPEG, use the page as displayed with its EXIF orientation, not the sideways stored pixels. If you rotate or straighten the page yourself, save that view as a separate PNG and take the coordinates from that file. From the repository root, for example:

```sh
blood build --frozen angkacamera.main -o out/angkacamera
out/angkacamera --compare photo.jpg 891,365 526,481 318,609 315,704 634,700 943,693 > marks.png
```

Replace the coordinates with yours. Each `x,y` gives one 56 × 40 pixel crop, enlarged six times without smoothing, in rows of four from left to right. Supply one to twelve centers. If any crop would run off the edge, move its center inward. Use a fresh output path. The tool reads only the images, not the draft or key. It can't recover detail lost in a photo.

If a digit or duration line is cut off, **zoom out**. Write `x,y,zoom` with a magnification of 1, 2, 3, 4 or 6. The tile stays 336 × 240 pixels. At `320,244,3` it shows 112 × 80 source pixels instead of 56 × 40. Check that the tile includes the space above **and** below the digit before ruling out a dot. Use `1` for a full-resolution crop without enlargement.

For **two photos**, [match the passage](#matching-a-close-up) first. Then give `--pair` the center on the original followed by the center on the retake, once per mark (up to six marks). Each row shows the original on the left and the retake on the right:

```sh
out/angkacamera --pair photo.jpg closer.jpg 596,714 549,932 596,714 549,961 > pairs.png
```

Here both verses fit in the first crop. The retake needs separate centers for verse 1 and verse 2. Check that the bottom of the letter or comma is in the crop before deciding. [Backwards letters](angka-trials.md#print-showing-through-thin-paper) can add an apparent consonant to a syllable or turn a period into an exclamation mark. Compare the letters and the stop separately. A clearer dot won't resolve whether a blank column is a hold or a skip.

To compare a duration line on a retake with digits twice as tall, use half the magnification on the right, e.g. `--pair photo.jpg closer.jpg 300,244,2 600,488,1`. Choose each center independently. Look for the same endpoints and count the lines on each side before checking the octave dots.

In small jianpu print a sharp can blur into a flat. Compare the prefixes **before** checking octave dots. Look for two crossbars on ♯ versus a single stem with a loop at the foot on ♭. A dark patch leaning into the digit is not enough to tell them apart: [even two consecutive sharps](angka-trials.md#repeated-fours) can look different in one photo. If the strokes disappear into the pixels, flag the beat and request a closer photo that includes the barline and words.

When a slur ends at a pair of beamed digits, check the final digit of the pair alongside the next beat. For example, in `(6_ [41^)] 1^ .` both 1s have high dots. In notasi angka both dots sit directly above their digits. The first raises the line over the pair. If only the second dot is clear, render the pair with and without the first dot and compare the space below the line. The arc alone cannot settle the reading.

For small print, compare an enlarged proof and a second proof at the source scale. Match the digit heights in the second proof. When two digits share duration lines, count the dots above the pair and check which digit each dot sits over. For a suspected high dot, follow the top line to the end of the group. Look for a separate mark centered over the digit. In particular, compare a final 2 with other 2s on the page. A thick line ending or a breath just to its right can suggest a high dot. If still unsure, render both readings (`[1[12']]` and `[1[12^']]`, for example) and flag the bar if the source cannot distinguish them.

When two fermatas sit over a pair, check for a second dot directly on top of either digit. In angka `[0@2^@]` has two dots inside the arcs **above** the line and one dot **below** it, above the 2. Compare the spacing with a pair of plain digits. In `[11]` a dark spot where the line ends almost on the second 1 can look like an octave dot. For `[11^]` the whole line would sit higher. Confirm from a clearer pair in the same book before relying on line height.

For a 4, compare its diagonal with other 4s on the page. Check for a second stroke crossing the figure before adding `/`. Then check just above the tip of the stroke for an octave dot. In small angka print a high dot can touch the underside of a duration line. Compare `[[4/^4/]6_]` with `[[4/^4/^]6_]` at the photo's scale. The lines are at the same height in both readings. Enlarge the crops and look directly above the second 4 for a dark spot hanging below the lower line. Flag the beat if the two readings still look alike.

## Duration lines and continuations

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

- In a pickup or ending, check for a short line on a single digit or dot. A jianpu 7 with one underline and a low dot is `[7_:]` if the bar ends there. A 7 with just a dot to its right is `7 [.:]`. In angka that last dot has its own short line. If a reflection hides a barline between the penultimate note and a zero, flag both bars. `0 [2^@:]` and `[2^@:]` take the same word, but the first delays it by a beat.
- For an isolated 1 in angka, [compare crops](#comparing-small-marks) with an unlined high 1 and a pair sharing a line. First look for ink extending to both sides of the dot. Then look for a dark point **between** the line and the digit. Missing the line turns `[1^:]` into `1^`; missing the dot turns it into `[1:]`. In jianpu, compare the foot of a low 1 with a plain 1 in the same type. For `1_` the dot sits just below the foot. For `[1_:]` look for a slightly wider stroke **between** the foot and the dot. If they merge, ask for a closer shot. Check the dot at the far end of a shared line too: in `[1_6_]` the dot below 6 can almost disappear.
- Check the line above a final continuation dot separately. On opposite sides of `Refrein` or `Fine`, count the two short bars in eighths. In 3/4, five plus one, four plus two and three plus three all fit. The words alone cannot settle the split.
- Check the depth of the lines against the meter. Two neighboring groups `[12] [.3]` take two beats. Adding one shared outer line gives `[[12][.3]]`, just one beat. In small print a narrow gap between the lines can disappear. Count the other beats before choosing.
- A dot after the **second** digit can almost touch it. In angka, `[[45].]` has two lines above both digits, then a dot under just one line. The 4 takes a sixteenth, the 5 a dotted eighth. In `[4[.5]]` the dot comes **between** the digits and the second line starts above the dot. In jianpu check which digit has a short second underline. It's the 4 in the first reading and the 5 in the second. The dot sits beside the other digit.
- In small jianpu print, read the **two ends of a pair together**. A dot just to the right of 7 and a second line under the low 6 give `[7[.6_]]` (`x1. x2`). If the second line blurs into the low dot, check for the dot beside 7 before writing `[76_]` (`x1 x1`). Both fit one beat. [Compare low digits with zero, one and two lines](angka-trials.md#low-dots-and-short-underlines) on the same sheet.
- If two lines look like one thick stroke, trace each edge from left to right. In `[6_[2^5_]]` the second line starts over the 2. In `[[6_2^][.5_]]` it starts over the low 6 and there is a continuation dot between 2 and 5. Both readings take one beat and three syllables. Check the line endpoints and the dot separately in the proof.
- In jianpu, check which digits have underlines, especially short lines under a single digit. For three digits spanning two beats, separate underlines on the first and last give `[17] [.4]`. A shared line under the last two gives `1 [74]`. Both take three syllables. In the first reading the 7 starts half a beat earlier and lasts a full beat, so the transcription needs a continuation even though there is no printed dot.
- Check for a short underline **before** a beamed group. In `[7\6_] [.4/] [[4/6][.3]] 1` the first sharp 4 has one short underline and the second has two lines. The low 6 has a dot but no line. Reading `[7\6_] 4/` for the first two beats instead shifts half a beat from 6 to 4. The meter, syllables and pitches all still check out. [Compare the two 4s](#comparing-small-marks) and check whether a line really reaches the 6.
- When the foot of a 4 blurs into a possible underline, look **left** too. In `[47_] 4/ [4/0]` the line from the first 4 reaches the 7. That rules out an isolated underline under the first sharp 4: it would leave half a beat missing. In `[47_] [.4/] [4/0]` the line stops under the first 4, leaving the 7 unlined. [Check both ends on a retake](angka-trials.md#isolated-lines) before choosing. A dot below 7 can occur in either reading.
- Follow the underside of each shared underline from end to end. In `[7_6_]` there is a dot below **each** end. In small print the dot under 6 can look like the tip of the line. Check it against `[7_6]` in a proof at the same scale. Both readings pass the lyric count. If the camera moved, look for a short tail below the line. Compare both ends with other copies of the same digit **on a line**, not just unlined ones. If the tails run into the line, ask for a steady close-up before confirming the octave.

If the back of the page shows through, check that the shorter line actually reaches the digit. In jianpu, `[0[.7]]` has a short second underline **under 7** and a dot after 0. A faint stroke ending in the gap and no dot may just be `[07]` with [ink from the other side](angka-trials.md#print-showing-through-thin-paper). Check both ends on a retake before deciding.

When two zeros stand together, check the line under or over **each zero**. In jianpu, `[7\[.0]] [06]` gives `x1. r2 r1 x1`. The first zero has a short second underline and the lowered 7 has a dot. If the dot fades into the paper, the extra line still distinguishes this from `[7\0] [06]` (`x1 r1 r1 x1`). The words start in the same places in both readings. In angka, look for a continuation dot **before** the first zero. A dot **after** it, as in `[[7\0].]`, prolongs the silence instead.

For a long tie, count the continuation marks on each side of the barline. In `| 1 2 3~ . | 3' . . . |`, the 3 lasts six beats. Write the tie and breath on their digits even when the printed breath comes after the last dot. The second bar takes no lyric row. A bar of four zeros also takes no row. If only the outer zeros are visible, keep the middle beats unknown until you can check them.

## Ties and slurs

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

Run `pkg/angka/tests/proof.sh --unison hymn.angka` even if the scans agree. This shows the subset of arcs to check for **a second attack on the same pitch**. It looks for adjacent digits with matching strokes and dots, no new syllable in any verse on the second digit and no other slur covering the pair. It reports what the draft says, not which reading is right.

For example, `2 [4~4] 6 4` and `2 [(44)] 6 4` both accept `ri ber-nya-nyi`. The first gives `tie 1:2 1:3` in bar 1. The second gives `slur 1:2 1:3` unless another verse sings a new syllable on the second 4. Listen for whether the singer holds the 4 through *ber* or sounds it twice on that syllable. Check a staff version if available. Don't decide from the height of the curve alone. Even a clean photo can leave the two readings almost indistinguishable. If unclear, keep `[4~4]?` or `[(44)]?` and ask. Across a barline, flag the beats in **both** bars.

Trace slurs across barlines and around glare. In `| ? 2 3) 4) |` the gap could hide the start of a slur ending on 3. The checker flags the second ending on 4. Recheck both curves once the hidden note is visible. Two slurs can meet at one digit, as in `(1 (2) 3)`.

- When an arc ends at the right margin, check the first digits of the next line for the rest of that arc. In `| … (7 |` followed by `Break` and `| 1 [2)2] 5 1^ |`, the first syllable on the new line belongs to the **second** 2. A pickup can also put the printed measure numbers one behind the bar numbers in the proof. Keep counting from the pickup.
- Check that a line break hasn't turned a continuation into an attack. A duration over a bar line needs a tie. Do not invent unreadable pitches or missing text. Record the bar, beat and alternatives for each uncertain mark and request a clearer crop when necessary.

## System ends

Before transcribing, read down the right edge of the music. Record the index of the last bar on each line, including the final bar. Start at 1 for a pickup, count each written bar once and keep counting through *Refrein*. If a line wraps inside a bar, note the split separately.

Put one `| ? |` per unreadable bar in the draft. Compare your list with the **written** line ends before filling the gaps, even if the heading is missing:

```sh
pkg/angka/tests/proof.sh --breaks hymn.angka
```

This counts `Break`, a later `Refrein`, `Fine` and the last bar. `2?` means only a tentative `? Fine` puts a break after bar 2. Check the left margin of the next line for a hidden refrain or return sign before adding `Break`. This scan counts rows only. It neither validates the draft nor predicts automatic wrapping.

On a complete draft, compare the same list with the **rendered** line ends:

```sh
pkg/angka/tests/proof.sh --systems hymn.angka
```

For example, `4 8` means two lines ending at bars 4 and 8. If the photo shows `2 4 6 8` with *Refrein* at bar 5, check for `Break` after the last lyric rows of bars 2 and 6. The refrain already forces a new line. Check again after correcting the words. The command counts automatic wraps too, so a match alone doesn't mean a break will survive a font change. It checks the default angka proof, not a restyled print or slide. Never change note lengths to fit a line.

## Repeats and returns

For a return, trace the playing order on the photo before checking the draft. Number the written bars from 1, including the pickup. Follow the jump once and write down each bar you visit, including repeats. Compare this with the player’s order from the repository root:

```sh
pkg/angka/tests/proof.sh --route hymn.angka
```

At a repeat, look for two vertically aligned dots beside the double bar. Dots on the right start the **next** bar with `|:`. Dots on the left end the **preceding** bar with `:|`. If glare obscures them, mark the proposed barline `|:?`, `:|?` or `|?` until you can verify it. Keep the question mark attached. In `|:? 1 2 |` both digits are clear. The flag blocks export and the route check but preserves the lyric check. A breath above the line belongs to the previous note or rest even at a repeat start.

Check where each closing repeat sends the singer. A new system or a *Refrein* label does not start a repeat. In `| 1 2 |`, `|: 3 4 |`, *Refrein*, `| 5 6 :|`, `| 7 1 |` the route is `1 2 3 2 3 4`. Look for the right-hand repeat dots in the preceding system, not just at the start of the refrain. If a repeat crosses this boundary, keep the music together with `--hymn hymnal` rather than moving the repeat dots to fit a slide.

For example, a pickup, a bar starting at the segno and ending at *Ke Coda*, a bar ending at *Kembali*, then a coda can give `1 2 3 2 4`. Write `Segno` before bar 2, `To Coda: Ke Coda` after it, `D.S. al Coda: Kembali` after bar 3 and `Coda` before bar 4. With `D.C. al Coda: Kembali` the same printed word sends the singer back through the pickup: `1 2 3 1 2 4`. An identical picture cannot settle this difference. If the return point is unclear, ask before choosing it.

A named destination uses `Label A` before the target bar and `Ulang A: Ulang dari A` after the return bar. A translated stop can be `Fine: Selesai`. Keep the printed words after the colon.

Keep an uncertain marker or jump in the draft with a leading `? `, as in `? Segno` or `? D.S. al Coda: Kembali`. This blocks export without losing the words or the lyric checks. A visible segno alone does not settle the jump. Check the **end** of the instruction: *dari awal* sends the singer to the beginning, *dari tanda* to the sign. If glare hides the words, leave the proposed meaning flagged without a colon and request the right margin. Verify the words and trace the route before clearing the flags. Check the breath below each instruction too.

Scan above every barline for a breath, including single lines in the middle of a system. Follow the curve of the page. A comma just before a barline can sit much higher than the last digit. At a closing repeat, the two repeat dots sit beside the barline at digit height. In `[61'] :|` write the breath inside the brackets. After a retake, check the unobscured ends of the system again too.

For a separate breath check, hide the draft and list the bars where you see the comma. Check the space just **before** the top of each barline. Ignore a pale, backwards comma beside a mirrored barline. Mark any doubtful locations separately. Compare the list with `pkg/angka/tests/proof.sh --marks hymn.angka | grep "'"` and check any differences against the page. For example, `3 477122 3:_ 4:^ 5:^` has three octave dots but no breath. A breath after the last 2 would add `6:'`.

## Unreadable notes and text

When glare covers the start of the first system, use `do = ?` for a hidden key and `? ketuk`, `?/4` or `?/8` for a hidden beat count. Keep the readable field if only one is missing. Check the lyric slots and written ties now. A run of four-beat bars cannot establish what was printed. Read the heading from a clearer shot and check the draft again for pitch limits and bar lengths. Either gap blocks export and leaves the header unverified in the report.

For an uncertain aligned lyric row, mark the **verse number** in the draft, e.g. `w2?: Pa-gi _`. Keep the readable text and flag each affected row on both sides of a barline. The checker reports the row and still checks its slots wherever the music allows. The flag blocks export. A question mark in the words alone will print as punctuation. Recheck the entire row against a clear shot before removing the flag.

Keep doubtful text outside the music in the draft too. Flag the label of each affected line, for example `Kredit? Lagu dan nada` or `V?    Di mana?`. Use `Nomor?` and `Judul?` for the hymn number and title. Preserve indentation and punctuation. The flags block export while allowing lyric checks. Verify each line separately before removing the flag.

If you can read the beat but doubt a mark, append `?` to the **complete beat**, e.g. `7\?` for a possible flat or `[26_]?` for a possible low dot. This keeps the proposed rhythm, ties and lyric count available for checking and blocks export. If a tie crosses the barline, check both ends before changing any words in the next bar. Clear each flag only after verifying the beat against the page.

If glare hides a digit, keep its position in a working draft with `?`. Preserve the visible duration lines. For example, in `[3[?2~]]` the third sixteenth is hidden and the last 2 starts a tie. If you cannot see the subdivision, mark the entire beat as unreadable, as in `| 1 ? [23] 4 |`. Use `| ? |` for a whole hidden bar.

If you can trace every arc at a single obscured note, copy its visible marks onto the `?`. For example, `[2(?]` starts a slur on the second eighth, and `[6?~]` ties that eighth to the next note. Check that the next note has no new syllable. Write `?)` for a slur ending on the hidden note or `(?)` where two slurs meet. Keep a visible breath with `?'`. If an arc might be hidden too, use a bare `?` and record the possible marks separately.

With the arcs clear, keep any legible accidental stroke and octave dots on the hidden digit. In `[2?^~]` the second eighth has one high dot and a tie. Check for the same dot on the next note. The checker allows a stroke on that note because the stroke on the hidden digit is unknown. If glare hides part of a stack of dots, leave the octave off and record the possible counts separately.

Run `bscore --lyrics-check draft.angka`. Each gap prevents export. If only pitches are hidden and every `?` carries a mark, check the lyric counts in that bar too. Each marked gap counts as one note, so `[2?~]` takes two syllables and `[2~?']` takes one when the 2 is a fresh attack. A fermata on a hidden note (`?@`) also counts as one note. If the fermata or breath might belong to a rest, use a bare `?` and record the mark separately.

A bare `?` defers the syllable count, not the spelling of lyric controls. Keep the visible words on their own verse rows. For example, if the checker flags `w1: Pa-gi | Ku`, check which side of the barline *Ku* belongs on before moving it. Keep every visible note and rest after the gap so the checker can verify ties and lyrics in the next bar. If only continuation dots follow the gap, a hidden tie could still enter a note at the next bar line.

Check the last lyric slot even when glare hides a beat in the same bar. Under `| ? 2 3 |`, `w1: Pa-gi *` ends with a skip. A later row cannot start with `_`, even across a bar of rests. Check whether the singer holds *gi* or waits. If the blank is uncertain, flag `w1?: Pa-gi *` rather than changing the next row to fit. A printed star is `\*`, not a skip.

If an arc disappears into glare, follow its other end even across a whole bar. In `| 1 2 ? |` followed by `| 4 5 6 |` and `| 5) 4 3 |`, a verse with no new syllable in the middle bar can have `w1: |` there. Check the other verses separately. If a retake shows the arc did not cover the whole bar, recheck the slur endpoints and the blank columns before changing the lyrics.

When the checker gives two possible attack counts, the smaller one assumes a tie and the larger one assumes a new attack. Look at the first column in every verse. A blank can mean a skip, a hold or a tied note. Compare the rows vertically. In `| 1 (2 3) 4 |`, three syllables under 1, 2 and 4 fit a fresh 1 and a slur. The same words under 2, 3 and 4 fit a tied 1 and separate attacks. Another verse can sing all four digits in the first reading. Even unanimous counts cannot prove a tie. Verify the arc in a clearer photo and check the entire draft again.

If the only note after glare is `| 2 . |` and verse 2 sings *Ku* on it, that 2 has to start a new note in every verse. Leaving verse 1 out skips the note, so `w1: _ Ti` in the next bar has nothing to hold. Check the blank under 2 with the singer. If verse 1 sustains through it, write `w1: _` there too. If *Ku* itself is uncertain, use `w2?: Ku` until you can check it.

## Matching a close-up

Ask for a new photo from a different angle, not an enlargement of the washed-out area. Name the passage by its visible words. Ask for the digits, the lyrics below them and at least one clear barline and neighboring word already visible in the first shot. For a missing heading include the pickup. For a line ending include the page margin above the last digit.

Match the overlap before filling any gap. Use both a musical landmark and a word, not the location in the frame. For example, two lines can end with the same *ma* under a slurred pair of 3 and 7. Look for the credit above the first line or the double bar below the second. Read the octave dots, punctuation and breath on each line independently. If you can't tell which line the close-up shows, leave the flags in place.

If two close-ups fit, compare **where they differ** against the wide shot. Look on both sides of the nearest barline. For example, two settings can end in *la-ngit!* on `6_ 6` and `6_ 7`. If the reflection covers the last digit, a different octave dot on the preceding *di* might identify the setting. The same words, credit and fermatas in both crops cannot. If neither crop shows a unique match, keep the shared reading and write `6_ ?` for the disputed ending. Ask for one shot showing the hymn number and the ending together, with the light moved off the ending.

Before editing the draft, copy the newly visible syllables into a separate list by bar and verse. For example, if two rows read *A-… la-lu*, look for *ngin* and *wan* in the new photo. In *A-ngin* the g drops below the line. Swapping the two words preserves the syllable counts, joins and punctuation. Don't just fill in the missing digits.

For a direct comparison, record **which written digit** carries each syllable. Count zeros and tied digits but not continuation dots or dashes. Omit columns without a syllable. Keep the lyric line spelling, including trailing `-`, `~` and escaped symbols. For example, a retake showing `1 [2^0] 5 7_` in bar 2 might give:

```text
2 w1: 1:Di 2:ta- 4:man- 5:ku, w2: 1:Di 2:ta- 4:nah- 5:ku,
```

Check the syllables **vertically** under the 5. *man* and *nah* are on written digit 4, not 3, because of the zero. Another bar with the same ending can have them reversed. After filling the gaps, compare this list with `pkg/angka/tests/proof.sh --syllables hymn.angka` on the complete draft. The scan uses the expanded lyric chart, so an automatic slur hold leaves the same gap as an explicit one. A bare bar number means no new syllable in any verse. Check [unmarked holds and skips](#blank-lyric-columns) separately.

If a line starts or ends outside the new photo, go back to the wide shot to finish the beat and word. Check the entire bar again. Don't infer a pickup, a repeat boundary or the end of a slur from the edge of the close-up.

## Syllables and word joins

Check each verse independently. A slurred syllable sits under the first digit. A centered hyphen means the word continues. A long gap may have several. Count the syllables, not the hyphens. A whole word can have a blank space below the rest of the arc. BloodScore prints no baseline extenders on numbered staves. For a source that uses them, follow each line to the last held digit. Without a slur, `Pa-_ gi` holds **Pa** through the next attack and joins it to **gi**. Use the expanded chart to tell holds from skips. Flag a doubtful reading with `w1?:`. Count the pickup as bar 1.

For two rows with similar words, hide the draft and write the **digit positions where syllables start** in `photo.positions`. Count written digits from 1 in each bar, including zeros and tied digits but not dots or dashes. Use `-` between syllables of one word and `,` between words on different digits. When two words share a digit, repeat its position with `~`. Leave a trailing `-` if the word continues into the next bar. Omit rows with no starts. Keep the bar number even for a silent bar.

For example, under `| 0 (3 3) [33] |`, the rows `w1: Pa-gi ku` and `w2: Pa-gi _ ku` both have three syllables. Only the second verse sings on the second 3. The scan for bar 1 is `1 w1:2-4,5 w2:2-3,5`. Compare with the expanded lyric chart of a complete draft:

```sh
pkg/angka/tests/proof.sh --positions hymn.angka > draft.positions
diff -u photo.positions draft.positions
```

Check the **gaps** between printed syllables too. In `Ku-de-ngar pun!` above `T'lah ku-li-hat,`, the first gap has a hyphen only in verse 1, the second in both verses and the last only in verse 2. Scan each gap vertically, then read along each baseline. A missing hyphen in `ku li-hat` leaves all four starts correct but changes `1,2-3-4` to `1,2,3-4`. Don't normalize the spelling from memory. On a shaky photo a hyphen can shrink to a faint dot. [Compare both rows with a steady close-up](angka-trials.md#lyric-hyphens).

When a verse holds only **some** slurred pairs, use one slot per attack. Under `| [(12)] 3 (4 5) |`, `w1: A-_ wan la-lu` holds the first pair (`1-3,4-5`), while `w2: Da-un ja-tuh _` holds the last (`1-2,3-4`). Both have four syllables. Without `_` the row fits neither three groups nor five attacks. Check which **end** of a slur has no new syllable in each row. A hyphen under a digit isn't a new syllable. Don't copy the first verse's hold into the second just because the slurs are the same.

For two words on one note, look for the center of the **whole group** under a digit. Compare `Kau~dan a-ku pun` (`1~1,2-3,4`) with `Kau dan~a-ku pun` (`1,2~2-3,4`). In the first, *Kau dan* sits under digit 1. In the second, *dan a* sits under digit 2. Both readings put the hyphen between digits 2 and 3 and print identical words on a lyrics-only slide. Check the numbered proof instead. A literal `\~` prints a tilde, not a space.

A rest can push the hyphen across a barline. For `| … 3 | 0 3 [.3^] 0' |` with *ber-si-nar!* look under the first zero. A hyphen there belongs to `ber-` in the preceding bar. If glare covers the zero, recheck the preceding lyric row on the retake too.

Check a hyphen over a blank column against the **preceding** syllable. Under four digits, `me-na-_ ri` gives `1-2-4`, while `me-na _ ri` gives `1-2,4`. Both put the syllables in the same places. This scan cannot distinguish a skip from a hold, a slur from a tie, or a wrong letter. Check the arcs, words and breaths separately.

When the first two syllables of a row look shifted after a slur, check the next blank too. Under `| [3)1^] [2^~2^] [54] [2^~2^'] |` the row `kar di ha-la-man.` puts *kar* under the high 1 and *di* under the first high 2. If *kar* is under 3 and *di* under the high 1 instead, the verse sings through the slur and leaves the first high 2 blank. Try `kar di _ ha-la-man.` and ask whether the blank means a hold or a skip. Both versions pass the syllable count.

When only one of two verses sings new syllables for a whole bar, trace its baseline from a nearby column where **both** verses have words. On a tilted page, the lower row on the left can look level with the upper row on the right. For example, in a full bar under a long slur, swapping `w1: |` and `w2: Da-un ma-in` still passes the slot check. Compare the height of *Da* relative to the nearest syllables on both sides in the proof.

### Following a curved system

To follow both verses across a bend, [build `angkacamera`](#comparing-small-marks) and mark the middle height of the **digits** from left to right on the displayed photo. Start just before the first digit, end beyond the last barline and add a point at each bend. Two points suffice for a straight tilt.

```sh
out/angkacamera --system photo.jpg 22,62 275,461 400,465 570,459 790,440 1030,416 > row.png
```

Replace `22,62` with the pixels to keep above and below the digit centers, then give your `x,y` points. The strip shifts whole columns without resizing or smoothing. Check that it includes the breaths above and the last verse below. Use it to follow a row, not to judge the shape of a tiny mark: a one-pixel step can look like a comma tail. Recheck doubtful marks on the original.

On a page with several aligned verses, read the final column of each bar vertically as well. If two rows end in the same syllable, verify that they still match in the proof. Check the first letter against other examples on the page, especially small `la` and `na`. At a system break look for the breath beside the last digit, even when the proof fits another bar on that line.

When two rows end with the same word, cover the first row and read the second from its beginning again. For instance, `Da-un se-juk` and `Pa-gi se-juk` have identical slot counts and endings. Check the letters under the first two attacks separately. A tie from the preceding bar can shift both starts one column to the right.

Follow a divided word across a barline one verse at a time. In `| 1 2 3 4~ | 4 5 6 7 |` the second 4 has no lyric slot. For a syllable `Pa-` on the first 4, check whether `gi` sits under 5 or 6. If the line from `Pa-` reaches 5 and `gi` sits under 6, start the new lyric row with `_ gi`. On pages that omit extenders, a blank under 5 alone cannot distinguish `_ gi` from `* gi`. Flag the row if the phrasing is unclear. Check the pickup too. A word can cross the first barline in only one of the two verses.

### Blank lyric columns

On a complete reading, run `pkg/angka/tests/proof.sh --blanks hymn.angka`. It lists proposed holds (`_`) and skips (`*`) where no slur from a preceding digit explains the blank. The numbers are written digit positions, as in `--positions`. For example, `3 w1:2_,5_ w2:2*` means check the second digit of bar 3 in **both** verses and its fifth digit in verse 1. Check the preceding syllable even when it's in another bar. The report omits missing rows, tied continuations, zeros and digits inside a slur after its start. It includes a written row of skips such as `w2: * *` even before verse 2 starts. Check the arcs and verse inventory separately.

A sharper image cannot settle a distinction the page doesn't print. If the blank follows a tied note, ask about the **last syllable before the tie**. Run `pkg/angka/tests/proof.sh --cues hymn.angka` to locate it without showing the singer your guess. For example, for `| 2^ . 7\~ | 7\ [6_0] 7 |` the report might say:

```text
w1 2:2 6_ | 1:2 ku | 2:4 Di
w2 2:2 6_ | 1:2 Sa- | 2:4 tu
```

Each line gives the verse, blank position (`bar:digit`) and pitch, then the nearest printed syllables before and after it in that verse. A lone `-` means no syllable on that side. These are landmarks in page order, not a claim that the singer holds through a rest or follows a particular repeat. Ask: “In verse 1, do you sing *ku* on the low 6 too, or wait for *Di*? In verse 2, what happens between *Sa* and *tu*?” The zero takes no syllable. The verses can have different answers. Keep the affected rows flagged until confirmed.

Even a rest after the blank doesn't settle it. In `| … 1^~ | 1^ 3 0 2^' |`, both `* Ke` and `_ Ke` put *Ke* under the high 2. Ask whether the singer sounds the 3 on the preceding syllable or waits until *Ke*.

Check the position of short rests inside each beat. In `| 4 [60] [06] |` after a tie into 4, both 6s take syllable slots. The first falls on beat two, the second halfway through beat three. If the singer skips the first 6 and sings only on the last 6, write `* Pun` for the word *Pun*. Neither zero needs a skip.

Read each lyric row as whole words across barlines before grading. If a word looks odd, check the letter shapes against the page. For example, `ber-la-han` and `per-la-han` take the same three slots. Look for the stem above or below the line before choosing. Keep the printed spelling even if it is unfamiliar.

### Punctuation

Check punctuation separately after a retake, even on words you could read in the first shot. With the draft hidden, enlarge the last syllable of each phrase and write down its bar and punctuation. Compare the mark with a comma and a period in the same typeface. Follow the local baseline on a tilted page: the comma’s tail drops below it. For example, *per-la-han.* can look like *per-la-han,* at the edge of glare. A breath over the barline doesn't imply a comma after the word. Keep `w1?:` if the tail is unclear.

For a separate scan, record the punctuation on the photo by bar, verse and written digit (including zeros and tied digits in the count). For example, *A-wan la-lu.* above *T'lah ke-ma-ri,* in bar 2 gives `2 w1: 4:. w2: 1:' 4:,`. Compare your list with `pkg/angka/tests/proof.sh --punctuation hymn.angka` on a complete draft. A bare bar number means no marks found. The scan includes common stops, quotes and escaped lyric symbols, not syllable joins or breaths. Check the words and any unusual symbols directly against the photo.

When the stops look alike, [compare crops](#comparing-small-marks) of the last syllable in several bars. Center between the two verses if both fit. After *rang*, check how far the mark drops toward the bottom of the **g**. A comma can look like a period in both verses on a curved page. On small print, a stray pixel below a period can look like a comma even at high zoom. Ask for a closer shot before clearing the flag. Check the **first** syllables again too: *Bu-mi da-mai,* and *Ka-mi da-mai.* can swap places even when the stops are right.

If all the letters have vertical streaks, check **whether there is ink after the word** before deciding whether it has a tail. Read *lu*, *lu.* and *lu,* separately on each baseline. Compare the smear below the last **u** with the smear below the mark. Enlarging the same shot can make a period look more like a comma. If in doubt, ask for a steady close-up showing both rows and the digit above them. Don't add a stop just because the other verse has one.

A printed asterisk can sit against the preceding syllable or under a digit of its own. Write `la\* *` for a marked syllable followed by a blank attack and `la \*` for a separate printed star on the second attack. Keep escapes even in incomplete drafts. In `w1: La na\| |` only the last vertical line is a checkpoint.

## Credits and stanza endings

Finish with a full-page proof. A crop around the music and stanzas can leave the credits outside the review. Enlarge the credit separately and copy it again with the draft hidden. Compare the two readings, especially similar openings such as *Lagu dan* and *Syair dan*. Recheck standalone verses and credits character by character, including initials, years and cross-references. Follow a wrapped credit to its last line, even if only the reference number appears there. Use one `Kredit` line per credit. Check the top right beside the key and meter, above the refrain label. Check the first and last words of the title and credit again on the exported page. Correct the text, rerender and repeat until each readable mark agrees.

Check the right edge of each stanza again before grading. Hide the draft and read just the final word and punctuation of each line from the full-resolution photo, including the last line at the foot of the page. Compare your list with `awk '/^V / {print $NF}' hymn.angka`. In *ini.* the last vertical stroke belongs to the i. For *ini!* look for another stroke above the final dot. Compare it with one in the same typeface and size. If glare obscures the ending in the retake, use the first shot for that line. Record unresolved punctuation separately from uncertain bars.
