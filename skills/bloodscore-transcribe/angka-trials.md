# Camera trials for numbered notation

For a supplied photo, use the [transcription workflow](angka.md). Use this protocol only for measuring accuracy with a known answer.

## Simulated photos

For a repeatable **simulated** trial, build the CLI and generate eight original pages from a fresh seed. Use a new output directory for each run.

```sh
blood build --frozen bscore.main -o app/bscore/bscore
pkg/angka/tests/camera.sh out/trial 82487
```

Read only `out/trial/photos/`. Each notation has a different exercise for each condition. The JPEGs simulate a tilted camera, tinted paper, uneven light and blur. The harder shots add glare, page curl or smaller type. The generator varies the pickup length, ties across barlines, lyric font, size and number of sung notes per bar. It splits words across barlines and varies holds and skips after ties. It writes the key in the exporter's compact spelling, checks it byte for byte through MSCZ and compares the original lyric chart with the print input. For example, seed `8327145` in 4/4 generates `Bu-mi _` under `7 . (6 6)` on the curved jianpu sheet. The key says `Bu-mi` because the slur already carries the second syllable across both 6s. Keep `print/` (including the PDFs and PNGs) and `keys/` hidden until grading.

For a blind set, run `pkg/angka/tests/camera.sh --pdf-sheet out/blind 8642197 varied` with a fresh seed. This deals eight different exercises without replacement from the original 23 exercises below. Identify the meter, section order, verse count and return signs from each photo independently. Don't assume the second verse holds the same syllables as the first. Keep `print/` hidden even if you only want to check the exercise types. To replay the original twelve-exercise selection use `9375116 mixed`. To practice one difficulty on all eight pages, choose a specific exercise instead.

To practice [system ends](angka-proof.md#system-ends) alone, try `9832517 varied`. On the curved angka sheet the repeat continues onto the next line. Count the pickup and record the last bar on each line **before** following the repeat. Compare `proof.sh --systems` and `proof.sh --route` on your draft. Omitting the break after bar 4 leaves the route unchanged but puts all eight bars on one line. Use a fresh seed for grading. Count exact line endings separately from whole bars.

For a clean control, photograph **all eight** prints in the same light at full size. Here the filenames refer to the original typefaces and print settings, not the camera conditions:

```sh
pkg/angka/tests/camera.sh --pdf-sheet out/control 4387159 varied
mkdir out/control/clear
for page in out/control/print/*-1.png; do
    name=$(basename "$page" -1.png)
    out/control/angkacamera --sheet clean "$page" > "out/control/clear/$name.jpg"
done
```

Read only `clear/`. Make a [margin inventory](angka-proof.md#system-ends) with `| ? |` for each bar. Record the breaths at the right edge, including any just below a credit. On the jianpu curved print, compare the two sharps in bar 4: count the lines under **each** 4, even if the bar already adds up. Use fresh seeds for grading.

### Targeted exercises

The default meter is 4/4. For a separate trial in 3/4, run `pkg/angka/tests/camera.sh out/triple 491385 3` with a fresh seed. This adds eighth rests on either side of sung notes. Count the last bar after the repeat carefully. With a two-beat pickup it can consist of just one note and an eighth rest sharing one line.

For repeats across a line break in 2/4, run `pkg/angka/tests/camera.sh --pdf-sheet out/repeats 4198537 2`. Include the pickup when tracing the route. Check the first digit on the second system separately from the repeated key heading. A jianpu `1` can have both a high dot and an augmentation dot, as in `1^ [.7_]`. Look directly above the 1 before looking to its right.

For a separate exercise with half beats, run `pkg/angka/tests/camera.sh --pdf-sheet out/eighth 6491327 pickup`. Count the first and last bars independently in eighths. On the jianpu glare sheet check which side of the last single barline the zero belongs to. If the line disappears into the reflection, keep both bars flagged until the retake. Compare your repeat route with `proof.sh --route` and your line count with `proof.sh --rhythm jianpu`. This exercise is separate from the `varied` deck so older deals still replay.

For a pickup at the start of the second section, use `pkg/angka/tests/camera.sh --pdf-sheet out/split 8531614 split` with a fresh seed. Check the last note before `Refrein` or `Fine` and the first after it. Write the two lengths independently before checking that they add up to six eighths. Check the outer bars too: their lengths are independent. On the small angka sheet for this seed, compare the isolated high 1 at the start with both high 1s in bar 3. Count the short line separately from the dot.

To isolate a [short line and a high dot](angka-proof.md#duration-lines-and-continuations), use `high-one`. The full bars contain a high 1 with a shared line and another without a line. Read the pickups and endings against those examples. The trial checks every note length against MusicXML, including the final note. For a half-size control, prepare this shot before reading any pages:

```sh
pkg/angka/tests/camera.sh --pdf-sheet out/ones 4218691 high-one
out/ones/angkacamera --sheet small out/ones/print/angka-curved-1.png > out/tiny.jpg
out/ones/angkacamera --compare out/tiny.jpg 402,692 511,635 825,630 822,683 > out/ones.png
```

Read the last digit in bars 1, 4, 5 and 8 from `tiny.jpg` first. Then compare the crops: an unlined high 1, a high 1 starting a pair, a plain 1 ending a pair and the isolated 1 at the end. Record octave and line separately. Use fresh seeds and coordinates for grading. Report this as four marks per sheet, not four complete bars.

For low dots under jianpu lines, try `low-one`. Photograph each print twice at half size, first as a full sheet and then at close range:

```sh
pkg/angka/tests/camera.sh --pdf-sheet out/low 8536291 low-one
mkdir out/low/wide out/low/close
for page in out/low/print/*-1.png; do
    name=$(basename "$page" -1.png)
    out/low/angkacamera --sheet small "$page" > "out/low/wide/$name.jpg"
    out/low/angkacamera --detail small "$page" > "out/low/close/$name.jpg"
done
```

Use only `wide/` until both readings are frozen. Here the filenames identify the print, **not** different lighting. Compare the two low 1s on *Pun* and *Dan* in `jianpu-clean.jpg`. Check both dots in bar 6 of `jianpu-small.jpg` again on the close-up. Record the combined reading separately. Use a fresh seed for grading.

To compare low dots at **both ends of a shared line**, repeat the half-size trial above with `7139681 low-pairs`. Each bar has one pair of eighths and two unlined digits. The same digit can change octave within a bar. The trial checks spelled notes, durations and syllables through MusicXML. On `jianpu-clean.jpg`, compare the four pairs in the first two systems:

```sh
out/low/angkacamera --compare out/low/wide/jianpu-clean.jpg 450,643 727,639 512,694 727,690 > out/low/pairs.png
```

For a harder control, use a fresh seed and replace `small` with `shake` in both camera commands. This keeps the same print size and simulates a short downward movement during the wide exposure. The close-up is steady. Record the two digits sharing each line and whether the left, right, both or neither have a low dot. Freeze this scan before enlarging, and the enlarged scan before the close-up. If checking just the pairs, report exact pairs, not whole bars. With seed `5128739`, compare the 6s in bars 5 and 7 of `jianpu-clean.jpg`.

To practice deciding whether the refrain can stand alone, run `pkg/angka/tests/camera.sh --pdf-sheet out/cuts 9362517 refrain` with a fresh seed. Write down the route and which bars you would show on a refrain slide before exporting. Compare with `proof.sh --route` on each complete reading. If the closing repeat sends the singer back into the verse, `--hymn slides --order R` must refuse the cut. Verify both repeat signs in `--hymn hymnal` instead. On the remaining pages check the dots and first sung syllable of the repeat on the slide itself.

For rhythms that all pass the same lyric check, run `pkg/angka/tests/camera.sh --pdf-sheet out/offbeat 5281731 syncopation` with a fresh seed. Each bar has four attacks. Hide the words and [trace the lines and dots](angka-proof.md#duration-lines-and-continuations). In particular, distinguish `[[45].] 3` from `[4[.5]] 3` and `[45] [.3]`. Check the two ends of the line even when glare leaves both digits readable. For both this exercise and `short-rests`, the trial checks every onset in the print score and every note or rest in MusicXML (duration, written type and dot) against `proof.sh --rhythm jianpu`. Use the style on the photo for your own scan.

For silence within a beat, run `pkg/angka/tests/camera.sh --pdf-sheet out/rests 6285137 short-rests` with a fresh seed. Each bar has four sung notes and two short rests. Write down which beats contain zeros, then check whether each rest lasts one, two or three sixteenths. [Check adjacent zeros](angka-proof.md#duration-lines-and-continuations) separately.

Use `pkg/angka/tests/camera.sh out/long 827306 sustain` to practice long notes in 4/4. Each page includes a tie through an entire bar, a different tie ending partway through a bar and four beats of silence.

Use `pkg/angka/tests/camera.sh out/book 913457 hymnal` for a single aligned verse, a refrain and three numbered stanzas. Record both lines of each later verse as printed, including the indentation on the second line. Similar endings can appear under different verse numbers. Check each opening against its number, then check the final punctuation separately.

For the same page format with varying rhythms and extended syllables, run `pkg/angka/tests/camera.sh out/singing 596237 melisma`. Trace each arc independently. In `| … (5 | 6) 7 … |`, write `pa-` at the end of the first row and `gi` under 7 at the start of the next. If the entire bar continues the slur, write `w1: |`.

For two aligned verses, run `pkg/angka/tests/camera.sh out/paired 379821 parallel`. The verses hold syllables across different barlines. Read the second row independently of the first. One verse can start a new syllable under the end of a slur while the other holds. Check the first syllable after each barline against the digit above it in both rows.

For two slurs with four syllables on five attacks, run `pkg/angka/tests/camera.sh --pdf-sheet out/pairs 7915623 two-slurs` with a fresh seed. Mark the digit where each arc ends and check which of those two columns has no new syllable, separately for each verse and the refrain. Compare [the positions](angka-proof.md#syllables-and-word-joins) with `proof.sh --positions`. Switching the hold to the other arc keeps the syllable count and words unchanged. The trial checks syllable placement through MusicXML, not hold lengths on reimport. Use MSCZ to preserve those.

To practice reading two words on one note, run `pkg/angka/tests/camera.sh --pdf-sheet out/paired-words 5138249 elisions` with a fresh seed. Each row fits five syllables into four attacks. Record [where the words share a digit](angka-proof.md#syllables-and-word-joins) separately in each verse. Compare with `proof.sh --positions` before grading. The trial checks that `--lyrics` returns the same alignment after a MusicXML round trip.

For a [punctuation check](angka-proof.md#punctuation), run `pkg/angka/tests/camera.sh --pdf-sheet out/stops 9352721 punctuation` with a fresh seed. Each page has twelve lyric rows. Record apostrophes and final stops independently of breaths. Check the two aligned verses separately, even where both end in the same syllable. Compare the scan with `proof.sh --punctuation` after completing the draft. On a glare retake reread the entire word as well as the stop. For a punctuation-only control, freeze the scan before looking at the keys and report exact rows out of twelve, not whole bars.

For two verses differing by just one syllable, run `pkg/angka/tests/camera.sh --pdf-sheet out/echoes 7832145 echoes` with a fresh seed. Count the short rest when numbering columns. On each retake, [record the syllables by digit](angka-proof.md#matching-a-close-up) before changing the draft. After filling the gaps compare with `proof.sh --syllables`. Swapping the verses in any of the first four bars still passes the lyric count, position and punctuation checks. In the refrain read each ending on its own. For a lyrics-only trial, freeze the scans before opening the keys and count exact rows out of twelve per page, including the printed stops and digit numbers.

To isolate commas and periods, use `pkg/angka/tests/camera.sh --pdf-sheet out/ends 9162438 endings`. Each verse gets its own stop even when the final syllables are identical. For this seed, [compare the endings](angka-proof.md#comparing-small-marks) of all eight bars on the half-size angka page:

```sh
out/ends/angkacamera --compare out/ends/photos/angka-small.jpg \
    585,650 789,645 574,702 788,698 555,757 802,752 571,808 782,805 > out/ends/stops.png
```

Check the four copies of *rang* in bars 3 and 4 separately. For grading, use a fresh seed and choose new centers from the photo. Keep the enlarged reading separate from the [closer shot](#close-up-retakes). Count exact bars and exact stops out of twelve per sheet. Compare octave dots on 6 and 7 independently of the words.

To check for **missing or invented stops**, repeat the `low-one` half-size trial above with `9327154 sparse-stops` and `shake` instead of `small` in both camera commands. Each lyric row can end in a comma, a period or neither. Compare *lu* in bars 1, 2 and 4 of `wide/jianpu-small.jpg`. Record all twelve decisions before enlarging the original, then freeze the review before opening `close/`. With `proof.sh --punctuation`, a missing verse on a bar means no punctuation in that row, not necessarily no words. Count false tails and missed tails separately from missing or extra marks. Use a fresh seed for grading.

Use `pkg/angka/tests/camera.sh --pdf-sheet out/arcs 638251 arcs` to practice distinguishing slurs from ties on identical digits. The first verse holds through a slur. Check the second verse independently, then flag any ambiguous arcs in the single-row refrain.

To isolate the tie versus slur decision, run `pkg/angka/tests/camera.sh --pdf-sheet out/unison 3196184 unison` with a fresh seed. Each bar has one pair of identical eighths under one syllable. Either arc fits the rhythm and lyrics. Record the arc type as a **tentative** reading. Run `proof.sh --unison` on each complete draft and compare the endpoints with your independent scan. Grade tentative matches separately from verified bars. If the curve is your only clue, keep the beat flagged for confirmation. After grading, compare `--marks`, `--rhythm` and `--positions` against the key to see which errors remain even when all three checks agree.

For octave dots on repeated digits, run `pkg/angka/tests/camera.sh --pdf-sheet out/dots 563298 octaves`. Scan the dots with `--marks` and the lines with `--rhythm` separately. Check for a breath at **every** barline, even after a zero or a group ending in a pair of sixteenths.

For fermatas, run `pkg/angka/tests/camera.sh --pdf-sheet out/holds 9365183 fermatas` with a fresh seed. Check the arc and its dot separately from any octave dot, duration line and breath. Record the digit under each arc, including zeros. Each bar has four sung notes regardless of where the fermatas fall. The trial also hides the pitch of every note with a fermata, keeping the marked rests visible, and checks that `--lyrics-check` still catches a missing syllable in each bar.

For repeated accidentals, run `pkg/angka/tests/camera.sh --pdf-sheet out/strokes 6843219 strokes` with a fresh seed. Each bar has two copies of one degree in the same octave. Read their alterations independently. Compare [digits and marks](angka-proof.md#digits-and-octave-dots) before checking the lyrics. On both small-print pages, compare enlarging the first photo with taking a [closer shot](#close-up-retakes).

For a refrain printed first, run `pkg/angka/tests/camera.sh --pdf-sheet out/return 976241 fine`. Check the dot inside each fermata separately from any octave dots. Follow each long slur across the barline to its last digit. In `| … (3 | [45)] 6 … |`, the syllable under 3 carries through both 4 and 5. Start the next lyric row under 6. Check the double bar at Fine in angka and the return at the end. Export with `--hymn words --order 'R 1 R 2 R 3 R 4 R'` and check the pickup and final word on all five refrain slides.

To practice copying a printed return, run `pkg/angka/tests/camera.sh --pdf-sheet out/phrases 482357 phrases`. Record both credit lines independently, including initials and year. Read the words at the ends of the refrain and verse before choosing the return instructions. Copy the system boundaries with `Break` except for the automatic break after Fine. If an arc runs off the right edge, follow it onto the next line before counting the first syllable there.

For a return to a sign rather than the beginning, run `pkg/angka/tests/camera.sh --pdf-sheet out/route 836421 coda` with a fresh seed. Read both left margins for the segno and coda. Check the words above the rightmost barlines separately from the breaths just below them. Record the playing order independently and compare with `proof.sh --route`. Score each written bar once, even if sung twice.

To cover the return instructions with glare, run `out/route/angkacamera --sheet return out/route/print/angka-glare-1.png > out/return.jpg` before looking at the page. Use only this shot until both readings are frozen. Then combine it with `out/route/retakes/angka-glare.jpg`. Reread the entire affected bars, even the beats outside the reflection. For example, in `[1^(2^] 5)` look for the two dots under the shared line before following the slur from 2 to 5.

### Lyric hyphens

Repeat the `low-one` half-size procedure with `6485132 joins` and `shake` instead of `small` for both shots. Every lyric row has the same four syllables. Record the [word joins](angka-proof.md#syllables-and-word-joins) in each of the three gaps separately. Don't count a jianpu dash on the digit row as a lyric hyphen.

For this seed, compare all three gaps in bar 1, centering each crop between verses:

```sh
out/low/angkacamera --pair out/low/wide/angka-clean.jpg out/low/close/angka-clean.jpg \
    451,653 183,758 518,652 358,766 575,651 509,774 > out/gaps.png
```

The first gap has a hyphen in the lower row only, the second in the upper row only and the third in both. That gives `1 w1:1,2-3-4 w2:1-2,3-4`. The lower hyphen in the last gap is easy to miss even though it's darker than the upper one. For grading, use a fresh seed. Freeze the wide, enlarged and close-up scans separately before comparing with `proof.sh --positions` on the keys. Report exact rows out of 96 and gaps out of 288, not whole bars. The trial checks that the position scan recovers the original joins and that the lyric lines survive MusicXML export and import.

For a [curved system](angka-proof.md#following-a-curved-system), use `out/low/photos/angka-curved.jpg` from the same `6485132 joins` run. The first verse rises about two lyric rows across the page. With the example coordinates, check bar 2: the first gap has a hyphen only in verse 2 and the last gap has one in both verses.

### Isolated lines

To distinguish a single short line from the foot of a 4 just before a beamed pair, repeat the `low-one` half-size procedure above with `3951784 short-lines` and `shake` instead of `small` in both shots. Each bar trades an eighth between the second and third digits without changing the pitches, meter or lyric slots. The trial checks onsets, spelling, durations and syllables through the same exports as `syncopation`.

Compare the third digit in bars 2, 3 and 4 of the jianpu curved print:

```sh
out/low/angkacamera --pair out/low/wide/jianpu-curved.jpg out/low/close/jianpu-curved.jpg \
    565,643 483,750 675,638 751,763 787,637 1023,783 > out/lines.png
```

The right column shows a sharp 4 with an underline, a sharp 4 without one and a low 4 with both an underline and a dot. On the left, check whether a [line reaches the preceding 7](angka-proof.md#duration-lines-and-continuations). The low dot alone doesn't tell you the length. With a fresh seed, record the third digit's length in every bar before enlarging, then freeze the review before opening `close/`. Compare with `proof.sh --rhythm jianpu` on the key. In angka look for a continuation dot sharing the overline with that 4. Grade the 64 rhythm decisions separately from complete bars.

### Low dots and short underlines

Repeat the `low-one` half-size procedure with `6492785 syncopation`. Compare the low 7 in each of bars 5 through 8 of the jianpu glare print. Here *glare* names the print, not the lighting.

```sh
out/low/angkacamera --pair out/low/wide/jianpu-glare.jpg out/low/close/jianpu-glare.jpg \
    446,694 165,863 576,692 514,881 701,688 819,898 788,688 1028,904 > out/sevens.png
```

The four 7s have **zero, one, two and zero** underlines. In bar 5 look for two isolated underlines, one under the high 1 and one under 2. In bar 7 check the dot to the right of the sharp 4 as well as the short second line under 7. With a fresh seed, record all four jianpu sheets before enlarging, then freeze the second scan before checking the close-ups. Grade the 32 bar rhythms against `proof.sh --rhythm jianpu` separately from whole bars.

### Repeated fours

To test both the diagonal on 4 and the dot over it, repeat the `low-one` half-size procedure with `5594816 high-fours` and `shake` instead of `small` in both shots. Each bar has four 4s. The stroke and octave vary independently, including at either end of the shared line. Record both for each digit, then check the line endpoints. Compare with `proof.sh --marks` and `proof.sh --rhythm` on your draft. The trial also checks the spelled pitches, durations and syllables through MusicXML.

For a prefix-only check, compare the four digits in the first bar of this seed’s jianpu clean print:

```sh
out/low/angkacamera --compare out/low/wide/jianpu-clean.jpg \
    426,642 489,641 531,640 573,639 > out/low/fours.png
```

The first prefix is a flat, the second digit has no prefix, and the last two are **both sharps**. The last looks more like the first in the wide shot. Check `close/jianpu-clean.jpg` to see the crossbars. For grading use a fresh seed, freeze the enlarged reading before opening the close-up and count exact prefix decisions out of 32 per page separately from complete bars.

## Simulating print and glare

To simulate the full A4 print trial, use `pkg/angka/tests/camera.sh --sheet out/sheets 264873 parallel`. This keeps all four edges in view. The small-print page uses the clean shot's camera settings and type size with the page content centered at half scale. Inspect the whole sheet first, including the credits beside the key. Then zoom in on the notation. Check the dots under the ends of beams and the spacing of hyphens at full resolution.

To read from a simulated photograph of the **PDF** sent to the printer, run `pkg/angka/tests/camera.sh --pdf-sheet out/paper 701346 parallel`. This uses `pdftoppm` at 300 dpi. Review with `--sheet` so the proof uses the independent PNG renderer. Expect small differences in the edges of letters and lines. Compare the positions and shapes of marks by eye. After grading, check reproduction with `pkg/angka/tests/camera.sh --pdf-sheet out/replay --readings out/corrected`. For byte comparisons, use the same CLI build and check both trials’ `versions.txt` files. Changes in JPEG rounding can affect the photos even when the print inputs match.

For a page with four verses followed by a shared refrain, export the reading with `bscore --hymn words --order '1 R 2 R 3 R 4 R' -o verses.pdf hymn.angka`. Read each aligned verse and the refrain as whole words. Check the joins across barlines, especially the pickup and the last syllable before a breath. Compare the two lines of each plain stanza with its odd-numbered slide (verse 3 on page 5, for example). Score those lines separately from the music.

### Two hymns on one page

Use `--stack` to test choosing a hymn by number. Give the reader only the number and the combined JPEG. For example, ask for **43** on this page:

```sh
pkg/angka/tests/camera.sh --pdf-sheet out/first 4851322 fermatas
pkg/angka/tests/camera.sh --pdf-sheet out/second 6789261 fermatas
name=jianpu-clean
out/first/angkacamera --stack clean "out/first/print/$name-1.png" \
    "out/second/print/$name-1.png" > out/pair.jpg
```

The tool keeps the top print in place and puts the second title below the last stanza, at the original type size. It refuses empty prints, unequal sheet dimensions and pairs that won't fit. Use the same renderer and resolution for both prints. For glare over the requested hymn put it first, then make the second shot with `--stack retake` in the same order.

Use fresh seeds for grading. Check that the hymn numbers differ, vary which hymn is requested and keep the individual shots hidden. Grade only against the requested key (`out/second/keys/jianpu-clean.angka` above). Check the title, credit and all stanza lines separately from bars. Recheck [punctuation](angka-proof.md#punctuation) at the ends of phrases even if the syllable positions agree.

### Print showing through thin paper

Use two different full-page prints of the same dimensions. `--duplex` mirrors the back about the binding and lets its darkest ink block 45% of the light before applying the camera angle, curl and blur. This is a simulated challenge, not a measured paper opacity.

```sh
pkg/angka/tests/camera.sh --pdf-sheet out/front 3725614 octaves
pkg/angka/tests/camera.sh --pdf-sheet out/back 5281731 syncopation
name=jianpu-curved
out/front/angkacamera --duplex curved "out/front/print/$name-1.png" \
    "out/back/print/$name-1.png" > out/thin.jpg
```

Read only `out/thin.jpg` until the first and reviewed drafts are frozen. Check the [octave dots](angka-proof.md#digits-and-octave-dots) and [breaths](angka-proof.md#repeats-and-returns) separately. Review with a proof **without** the reverse print. Use `out/front/photos/jianpu-curved.jpg` for a second shot with no show-through. For glare, use `out/front/retakes/jianpu-glare.jpg` instead so the light moves too. Grade against the front only. For a fresh trial change both seeds and keep the print dimensions the same.

To practice [short rests](angka-proof.md#duration-lines-and-continuations), repeat the example above with `9486217 short-rests` in front and `5317894 syncopation` on the reverse. Compare the zeros in bars 4 and 7:

```sh
out/front/angkacamera --pair out/thin.jpg out/front/photos/jianpu-curved.jpg \
    945,456 945,456 675,562 675,562 > out/zeros.png
```

In the first pair the faint second line under 2 disappears on the retake. The zero has no dot on its right: `[02]`, not `[0[.2]]`. In the second pair (bar 7), the dot **above** the zero disappears, but the dot to its **right** remains. Trace the second underline back to the low 7. Neither correction changes the words.

To isolate the last syllable and its stop, compare half-size print with a closer shot taken with an opaque sheet behind the page:

```sh
pkg/angka/tests/camera.sh --pdf-sheet out/words 8316492 echoes
pkg/angka/tests/camera.sh --pdf-sheet out/reverse 2619738 endings
page=jianpu-curved-1.png
out/words/angkacamera --duplex small "out/words/print/$page" "out/reverse/print/$page" > out/thin.jpg
out/words/angkacamera --detail small "out/words/print/$page" > out/closer.jpg
out/words/angkacamera --pair out/thin.jpg out/closer.jpg \
    596,714 549,932 596,714 549,961 807,710 1072,948 807,710 1072,977 > out/pairs.png
```

Here *curved* identifies the print, not the camera angle. On the left, a backwards letter after *ku* in bar 3 looks like an exclamation mark. Compare the right column, one crop per verse. Both *ku* and *mai* in the next bar end in periods in both verses. For grading, use fresh seeds and choose new centers. Freeze the distinguishing syllable in each row separately from its final stop before opening the retake. Report both counts out of twelve rows, not whole bars.

## Review and retakes

To review complete drafts at the same scale and lighting, put them in a separate directory with the same basenames as the shots, for example `out/drafts/angka-clean.angka` and `out/drafts/jianpu-small.angka`. Leave incomplete drafts out. Run this from the repository root.

```sh
pkg/angka/tests/camera.sh out/proofs --readings out/drafts
```

Compare `out/proofs/photos/` with the original shots. This uses only the drafts and the filenames. Matching pictures can still hide different readings under glare. Freeze the reviews and list uncertain bars before grading.

Check the line endings you recorded from the photo against `out/proofs/print/NAME.systems` from **your draft**. This counts the bars on the actual restyled print. For example, with `9486217 short-rests` the jianpu glare sheet ends its lines at `4 8`, while `proof.sh --systems` on the same text in default angka layout gives `2 4 6 8`. Check the left margin for the first bar number of the next line before adding a `Break`. Copy the meter as printed: `4/4` on a jianpu page, not `4 ketuk`. The two headers can replay to identical photos. Keep the original `print/` closed until grading.

To test for differences even a perfect picture cannot resolve, run `pkg/angka/tests/proof.sh --blanks out/drafts/angka-clean.angka` on each complete reading. Record the [blank columns](angka-proof.md#blank-lyric-columns) before opening the keys. Count disputed bars as unverified, even if the proposed choices turn out to be right. For a separate diagnostic, compare the proposed choices to `--blanks` on the key after grading. Never count a matching photo as confirmation of a hold or a skip.

To practice asking the singer, run `pkg/angka/tests/camera.sh --pdf-sheet out/cues 8147936 3`. On the clean angka sheet, locate the low 6 after the tie and write down the surrounding syllables in each verse. Check against `proof.sh --cues` on your draft. After grading, compare cues with the key separately from the proposed holds and skips. Switching a hold to a skip leaves the cue unchanged. Use fresh seeds for blind trials.

For a full-sheet trial use `pkg/angka/tests/camera.sh --sheet out/proofs --readings out/drafts` to keep the same framing.

Check the [credits and stanza endings](angka-proof.md#credits-and-stanza-endings) separately. For jianpu, [normalize the printed signs](angka.md#read-the-page-twice) and score the resulting text by the same procedure as for angka.

For the glare pages, freeze both readings from the original shots before opening `retakes/`. These show the same pages with the light moved to the other side. Make a third copy of the reviewed draft. Match each obscured region by system, bar and verse, then fill it from the second shot. Keep the first shot for any regions the new reflection covers. Run `--lyrics-check` again and report the retake score separately.

To test a reflection over the heading, prepare both exposures before looking at any pages. The filename identifies the print, not the lighting:

```sh
pkg/angka/tests/camera.sh --pdf-sheet out/headings 7259684 varied
page=out/headings/print/angka-curved-1.png
out/headings/angkacamera --sheet heading "$page" > out/heading.jpg
out/headings/angkacamera --sheet glare "$page" > out/moved.jpg
```

Read only `out/heading.jpg` until both drafts are frozen. Record the [system ends](angka-proof.md#system-ends) even if the key and meter are lost. Then use `out/moved.jpg` to check the heading, pickup, section labels and first word of each stanza. The two views share the same tilt. Here the first two lines have two bars each and the last has four. Copying `Break` after bar 2 preserves the printed line even though it wrapped automatically in the original. Grade **visible line ends** against `print/angka-curved.systems` separately from exact written bars. Use a fresh seed for grading.

### Close-up retakes

To practice [matching a partial view](angka-proof.md#matching-a-close-up), use the same full-size print for both shots. For example, after a `--pdf-sheet` trial in `out/paper`, use the following pair **instead of** the usual glare shot and retake:

```sh
page=out/paper/print/angka-glare-1.png
out/paper/angkacamera --sheet return "$page" > out/wide.jpg
out/paper/angkacamera --detail return "$page" > out/close.jpg
```

Use the same profile twice: `heading` for the key, `glare` for the middle of a line or `return` for the right margin. The second exposure zooms in on the reflection from the opposite angle with the light moved away. Freeze both wide-shot readings before opening the close-up. Score the combined reading separately. Even if the combined draft reproduces both JPEGs, count a wrong hold or skip as a difference from the key.

For half-size print, first read `out/strokes/photos/angka-small.jpg`, then review an enlarged crop of that JPEG. Freeze both readings. To simulate moving the camera closer to the **same** half-size print, run:

```sh
out/strokes/angkacamera --detail small out/strokes/print/angka-small-1.png > out/close.jpg
```

Use the original print PNG, not a reduced copy. The tool halves the print dimensions in both shots. Compare the close-up with the original by bar, especially the two ends of each duration line. Repeat for `jianpu-small` and grade the combined readings separately.

### Two possible close-ups

To test matching when two settings have the same words and rhythm, use fresh seeds for the pages and the deal:

```sh
pkg/angka/tests/retakes.sh out/match 7153492 4319378
```

1. Read only `wide/`. All eight shots have glare on the right. The filenames identify the original print profiles, not the lighting. Freeze the first and reviewed drafts before opening `pairs/`.
2. For each page, compare its two numbered close-ups. One belongs to this print. [Find a difference visible in the overlap](angka-proof.md#matching-a-close-up) and record the syllable and mark that settle the choice. If you can't, record `?` and leave disputed notes flagged. Freeze these drafts separately.
3. Open `wider/` to check the ending on the same sheet as the title. Scan [punctuation](angka-proof.md#punctuation) again at every phrase end. Freeze the final drafts.
4. Check `answers.txt` and grade each pass against `keys/` with `proof.sh --photo`. A `?` in the answer means **both settings gave byte-identical wide shots**. Withholding the disputed note is correct even though the bar remains unverified. A number gives the matching crop, not a guarantee the difference is legible. Count supported choices, unresolved pairs and wrong choices separately.

## Physical photos

Use an original exercise such as `ritme.angka` in [the fixture directory](../../pkg/angka/tests/). Render the PDF, print it and take a straight, well-lit photo and separate shots with glare, page curvature and small print. Use a different unfamiliar page for each condition so a clean reading cannot supply missing marks in the hard photos. Keep the same camera distance for the small-print test and print that page at half size. Include all four page edges and leave the original photo untouched.

Before printing, export the exercise back to `.angka` and compare its beats with the source. Use the exported spelling for the key because the renderer groups slots by duration. For example, it prints `[1.]` as `1`. For whole beats of silence write a separate zero for each beat, as printed.

Give the reader only the photo. Keep each first reading and the corrected reading in separate files. Freeze both before revealing the original. Record unresolved bar numbers for each reading, counting a pickup as bar 1.

## Grading

Score each frozen draft against the original **after** the review and any retakes. For a draft based on the photo alone, run from the repository root:

```sh
pkg/angka/tests/proof.sh --photo key.angka corrected.angka
```

For a complete reading, the script runs `--blanks` and `--unison` on both the draft and the key. It withholds each affected bar once, even for an exact guess. Append any other uncertain bar numbers.

An ambiguous arc across a barline withholds both bars. For example, `confirm arc tie 2:5 3:1` asks about the fifth digit of bar 2 and the first of bar 3. A `key arc` marks a pair missing from the draft scan. If you miss the tie in `| 1 2~ |` followed by `| 2 3 |`, the second bar starts with a new attack. Its digits match but it earns no credit.

Check `key blanks` for blank positions missing from the draft scan. For example, omitting `w2: * *` before the first words of verse 2 gives the same printed page as copying the skips. Neither reading confirms what to sing. The bar stays unverified in both cases.

An `incoming tie` difference changes the first attack of the bar, even inside a longer slur. For example, dropping the tie in `| (1 2~ |` followed by `| 2 3) |` costs both bars. The digits, rhythm and syllable positions can still match. If a gap hides the start of that tie, the second bar stays unverified until you can see the arc.

A `slur through bar` difference means the arc crosses the entire bar. In `| 1 (2 | 3 4 | 5) 6 |`, dropping both parentheses costs all three bars, even if a verse sings every digit separately. Trace the arc across system breaks. If glare hides both endpoints, the middle bar stays unverified. A visible ending on 5 can confirm the arc across `3 4` even when its start is hidden.

To grade the **visible line ends** instead of the key's literal `Break` instructions, supply the `.systems` file from the original print, not a replay:

```sh
pkg/angka/tests/proof.sh --photo --print out/control/print/angka-curved.systems \
    out/control/keys/angka-curved.angka corrected.angka
```

This compares the [ends copied into the draft](angka-proof.md#system-ends) with the actual print, including its automatic wraps and last bar. A missing or extra line end counts against the preceding bar. Return signs, labels and words are still checked separately. For example, on the angka curved page of `7259684 varied`, the print wraps after bar 2 without a `Break` in the key. Copying that wrap is correct. Don't use the default `--systems` layout as a substitute: changing the lyric font can move the wrap. Report the line-end count separately from exact written bars, even when grading an inventory with unreadable notes.

For readings with the same bar count, `--photo` also counts exact bars on two separate scans. [Digits and marks](angka-proof.md#digits-and-octave-dots) includes zeros, octave dots, accidentals, fermatas and breaths. [Written rhythm](angka-proof.md#duration-lines-and-continuations) compares rests, bracket depths and continuation dots in the text, even for a jianpu source. Neither scan checks arcs or words. Both include unverified bars. For example, in `7138246 varied` the jianpu clean print has separate underlines on the low 6 and low 7 in bar 4. Copying `[[6_2^].] 7_'` instead of `[6_2^] [.7_']` matches the marks but misses the rhythm.

For a marks mismatch, count from the first digit **in that bar**, including zeros and tied continuations. Skip continuation dots. For example, reading `0 [4/4] 7\_ 1` as `0 [4/4] 7\ 1` gives `digit 4 octave  <_> vs <>`. The low dot is missing from the 7. The key is on the left and the draft on the right. Check the digit value, accidental, octave, fermata and breath independently. If the digit counts differ, start at the first changed beat. The report gives the two counts and leaves the alignment open.

These two scans work even if glare blocks import. A gap (`?` or `[1?]`) counts against both scans for that bar only. The report still compares readable beats but withholds individual digit positions in that bar. A complete proposal (`[17]?`) is compared as written but the bar stays unverified. For example, on the jianpu glare page of `9624173 syncopation`, reading `2^ [71] 5^? .` in bar 3 matches the written rhythm but not the last pitch. The retake shows `2^ [71] 2^ .`. Don't count an exact proposal as a verified bar before checking it.

For complete readings, the [syllables by written digit](angka-proof.md#matching-a-close-up) check compares the lyric text at each position. This counts bars with at least one new syllable in either reading. For example, moving the zero in `0 2` to make `2 0` shifts *Ku* from digit 2 to digit 1 despite an identical lyric row. Conversely, a hold and a skip can put all the words in the same places. Report this count separately. It includes unverified bars and doesn't settle the music or blanks.

Read down each column for one written bar, starting with the pickup. For example, a changed rhythm in bar 1, a missed octave dot in bar 2 and a missed breath in bar 3 give

```text
marks  ✓××
rhythm ×✓✓
words  ✓--
by bar ×××
```

`✓` means a match and `×` means a difference. In the first two rows, `?` marks a gap and counts against both totals. In `words`, `-` means neither reading has a new syllable there, so the bar stays out of the word count. The row appears only when both charts exist and at least one bar has words. Only `by bar` awards full credit. A `?` there withholds credit even when every visible mark matches.

Read the `lyric cells` counts separately for each aligned verse. A cell is everything sung at one written digit, including any joined words (`Di~sini`), punctuation and trailing hyphen. For example, copying `ku-li-hat,` as `ku li-hat,` changes only the cell on *ku*. A cell moved to an empty position counts as missing at the old digit and extra at the new one. The denominator counts the key's occupied cells, not blanks or extra words. Report how many sheets had complete charts before comparing passes.

Keep flags and gaps in incomplete drafts. They have no lyric chart, so `--photo` scans the **key** instead to exclude ambiguous bars. `key arc` and `key blanks` describe the original, not a reconstruction of your reading. For instance, a hidden first digit in bar 3 can leave an unconfirmed tie at the end of bar 2 even when you copied bar 2 exactly. The report compares written rows, retains exit status 40 and refuses to grade if the bar counts differ. Keep one music row per bar, using `| ? |` for a completely obscured bar. Never fill a gap from the key.

For a separate count of **tentative** matches, omit `--photo`. For example, if bar 2 was unclear on the first pass, run

```sh
pkg/angka/tests/proof.sh pkg/angka/tests/ritme.angka first.angka 2
pkg/angka/tests/proof.sh pkg/angka/tests/ritme.angka corrected.angka
```

The script compares the written beats, refrain label and every aligned verse by printed bar position. It ignores extra spaces between beats and optional lyric checkpoints. An extra line and dot in `[1.]` count as a difference from `1` even though they have the same duration. Score the frozen readings directly so conversion cannot erase these differences.

Keep the visible lyrics in a draft with gaps. Use one row per known bar and stop counting where the number of missing bars becomes uncertain. Never put a placeholder in a score for export.

```sh
pkg/angka/tests/proof.sh pkg/angka/tests/ritme.angka draft.angka
```

Leave off `--readings` when grading against a key. The first file must be valid. If the second fails to import, the script keeps the diagnostic and exit status 40 and compares the written rows directly. It marks bars containing a question mark in the music as unverified. For existing drafts without verse flags, list the uncertain bar numbers on the command line. Report written matches and the failed import separately. Recover the missing marks from a clearer source before rendering.

Preserve the header order and lyric spelling in this mode. Keep `w1: |` if verse 1 holds through the entire bar under a slur. Omitting the row leaves that verse silent, even though neither reading prints a new syllable. Spaces after a word join are optional, so `Pa- _ gi` matches `Pa-_ gi`. A printed hyphen in `Pa\- gi` keeps the following word boundary.

Read the differences under each `unverified` bar too. For example, glare over one eighth may leave a wrong octave dot on another beat and a misspelled syllable plainly visible. Record those mistakes separately from the gap. A whole-bar `| ? |` gets a single music comparison because the beat positions are unknown. Count each unverified bar once, even if it contains several errors or the guess matched exactly.

The `by bar` line gives one mark per bar in order, starting with the pickup if present. A ✓ means a match, × a difference or missing bar, and ? an unverified bar. A flagged beat such as `[26_]?` or a flagged verse such as `w2?:` automatically marks its bar unverified, even if the reading matches. With `--readings`, ✓ only means the drafts agree. When grading, the line follows the answer key and the report lists extra bars separately.

The report counts the header and unaligned stanza lines separately. A flag on a heading leaves the header unverified. A flag on a stanza line withholds credit for just that line. The report still shows differences between proposed readings. Any difference, extra material or uncertainty fails the check. Report exact bars divided by total bars for the first, reviewed and combined readings. List what went wrong by bar and condition. Keep digital renders, simulated shots and physical photos separate.
