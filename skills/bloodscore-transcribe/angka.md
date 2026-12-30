# Transcribe a notasi angka hymnal

Use this workflow for a supplied page of movable-do digits. You read the image. `bscore` checks your transcription, not the photo. Work in a fresh directory and keep the source intact. For a PDF, render at 300 dpi with `pdftoppm -r 300 -png book.pdf page`. For a photo, inspect the original at full resolution.

## Read the page twice

1. **Map the whole page.** Locate the requested hymn, especially if two hymn numbers are visible. Record the number, title, key, meter, credits and cross-references. Record the [last bar on each system](angka-proof.md#system-ends), counting a pickup as bar 1. Note repeat boundaries, returns, a final double bar, refrain, aligned verses and plain stanzas. A line break can fall inside a bar.
2. **Write the music.** In UTF-8 `hymn.angka`, enter one printed bar per line, then its lyric rows. Read pitch, duration and lyrics separately. Check each bar against the meter. Count a short pickup and closing bar independently. Never pad them to a full bar.

If two hymns share a page, find the requested number and title **before cropping**. Keep the heading, credits and numbered stanzas together. For the lower hymn, look above its title for the end of the previous hymn's last verse. For the upper one, stop before the next title even if the words repeat. If the number is hidden and both titles fit, ask which hymn to use.

The [text format](../../docs/numbered-notation.md) takes a single melody in a quarter-note or eighth-note meter. For a page with other units such as 2/2, or several independent parts, keep the source meter and voices. Use the [staff transcription workflow](SKILL.md) for an editable score only if the durations are clear. Don't silently change the meter or drop parts.

Here is the opening of [Cahaya Pagi](../../pkg/angka/tests/pagi.angka), an original example:

```text
do = bes
4 ketuk
Nomor 12
Judul Cahaya Pagi
Kredit Latihan vokal

| 5_ |
w1: Pa-
| 1 [23] 4 5 |
w1: gi te-lah da-tang
| 3 [.2] 1 0' |
w1: di si-ni
```

- Copy Dutch note names (`bes` = B♭). Write a separate `Kredit` line for each credit. Keep punctuation, case and indentation. Use `V 2. ...` for a later verse printed as a paragraph and `V    ...` for its continuation. Don't guess its alignment.
- One digit or bracket group fills a quarter in /4 or *ketuk* and an eighth in /8. Copy the denominator. In [6/8](../../docs/numbered-notation.md#eighth-note-meters) count six slots, even when grouped three plus three. One line means sixteenths and two mean thirty-seconds. Copy each rest as `0`. Brackets split the slot in half: `[56]` shares one line, `[[12][34]]` shares two. In `3 [.2]` the dot to the right continues 3 for half a beat. A dot directly above or below changes the octave: `1^` or `1_`. A high dot sits **under** a shared duration line in angka. A diagonal across the digit alters pitch: `4/` or `7\`.
- At `Refrein`, or at `Fine` when the refrain comes first, check the last bar above and the pickup below together. If they divide one measure, copy them as two short bars with their own lyric rows. Don't join them or add rests. If the check says `5 + 2 eighths, expected 6`, look for a missed short line on either side. Never change the pickup just to make the sum work. A line wrap alone doesn't split a bar.
- If a pickup or closing bar ends on half a beat, use `:` for the absent second half. In /4, `[5:]` is a single eighth, `[[05]:]` a sixteenth rest followed by a sixteenth note. `1 [.:]` is a dotted quarter. In /8, `[5:]` is a single sixteenth and `1 [.:]` is a dotted eighth. Check for a rest on **either side** of the barline before choosing. Don't infer a short bar from a hidden digit.
- Write a breath as `'` on its digit or rest, even if printed after a continuation. Put it **inside** duration brackets and after a closing slur: `[(15)']`, not `[(15)]'`. A fermata (arc over a dot) is `@` after strokes and octave dots, as in `1^@)` or `0@`. Scan above every barline for a breath, including at repeats and system ends.
- Trace arcs below the digits in angka. `~` ties the same pitch across two digits. Parentheses mark slurs. `| [(17_)] [(13)] 3 |` takes `w1: Se-mes-ta` without extra holds. A verse singing through both slurs can use `w2: Pa-gi di si-ni`. If it holds just one of the two pairs, [write all five slots](angka-proof.md#syllables-and-word-joins) with `_` on the held attack. Trace every arc across a line break before deciding where the next syllable starts.
- Hyphenate divided words, even across bars. Use `_` for another held attack outside a slur, `*` to skip an attack, and `~` between words on one note. Rests, ties **into** a digit and continuation dots take no lyric slot. Escape literal symbols, e.g. `la\*` for a printed star on *la*.
- Write `|:` to start a repeat and `:|` to end it. Put `Refrein` before its first bar. Copy the printed word and choose the meaning: for a refrain printed first, put `Fine` after its last lyric row. If *Refrain* at the end of the verse means return to the start and stop at Fine, write `D.C. al Fine: Refrain`. Check for a segno, coda or named destination before choosing. Keep MSCZ for playback.
- Copy system breaks between bars with `Break` after lyrics and any closing sign. A break after Fine or before a later Refrein is automatic. Check `pkg/angka/tests/proof.sh --breaks hymn.angka` against your list even if the draft has gaps. For slides or cramped scans mark the sung phrases instead, one line of hymn text per system.

For **jianpu**, write `1 = E♭` as `do = es` followed by the printed fraction. Convert prefix accidentals to strokes. Look for arcs above the digits and lines below. Locate each dash before filling beats: `7 1 –` becomes `7 1 .`. Check the [underline examples](angka-proof.md#duration-lines-and-continuations). The `.angka` proof renders in notasi angka, so compare musical values rather than expecting identical marks.

## Leave doubtful readings flagged

Run `bscore --lyrics-check hymn.angka` even on incomplete drafts. Never guess to make a check pass. Keep readable text, note alternatives by bar and beat, and ask for a clearer crop. These flags block export:

- `do = ?`, `? ketuk`, `?/4` or `?/8` for unreadable heading fields. `Judul?`, `Nomor?`, `Kredit?` and `V?` flag individual text lines.
- `?` for a hidden digit or beat, `[3[?2~]]` if only one sixteenth is hidden, `| ? |` for a whole unreadable bar. Append `?` to a **complete beat** to retain a tentative reading, e.g. `[26_]?`.
- `w2?: Pa-gi _` for a doubtful aligned row. A question mark in the words alone is punctuation.
- `|:?`, `:|?` or `|?` for uncertain repeat dots. Prefix a doubtful sign with `? `, as in `? Segno` or `? D.S. al Coda: Kembali`.

Group diagnostics by bar. If two verses both have an extra syllable, look for a missed attack or a spurious tie before changing any words. Check the expanded holds and slur counts. For obscured notes, see [what the checker can infer](angka-proof.md#unreadable-notes-and-text). If glare hides a passage, ask for [a close-up with some overlap](angka-proof.md#matching-a-close-up). If backwards words show through, ask for an opaque backing sheet and light from the front. [Compare the two shots side by side](angka-proof.md#comparing-small-marks), including the barlines. Even a bar awaiting confirmation of a tie can have a missed breath. Before editing, copy newly visible syllables separately by bar, verse and digit. Check them against `pkg/angka/tests/proof.sh --syllables hymn.angka` once the draft is complete. Clear flags only after checking the source.

For a difficult page or a request for two independent readings, hide the draft and transcribe again from the source alone. Keep the same bar positions, retaining gaps. Check the inventory first: a missing bar shifts all later comparisons. If the user asked for a draft only, compare the readings as text and stop before export. List unresolved marks by bar and beat.

On a complete draft, check two kinds of blank columns before exporting:

- `pkg/angka/tests/proof.sh --unison hymn.angka` lists [repeated pitches joined by an arc](angka-proof.md#ties-and-slurs) with no new syllable. Ask whether the singer holds the pitch or sings it twice. Flag both beats if unclear.
- `pkg/angka/tests/proof.sh --blanks hymn.angka` lists [holds and skips outside slurs](angka-proof.md#blank-lyric-columns). A matching image cannot settle them. Use `proof.sh --cues hymn.angka` to find the words on either side in each verse. If the source gives no clue, flag the row with `w1?:` (or its verse number) and ask the singer.

## Render and compare

```sh
bscore --lyrics-check hymn.angka
bscore -T 30 -r 200 -o proof.png hymn.angka
bscore -o proof.pdf hymn.angka
bscore -o proof.mscz hymn.angka
bscore -o check.angka hymn.angka
diff -u hymn.angka check.angka
```

Compare `pkg/angka/tests/proof.sh --systems hymn.angka` with the line endings recorded from the source. Check for missing `Break` lines. Compare **every bar** on every PNG page beside the source by written bar index, even when systems wrap differently. Hide the draft and independently record [digits and marks](angka-proof.md#digits-and-octave-dots), [line depths and continuations](angka-proof.md#duration-lines-and-continuations), [arc endpoints](angka-proof.md#ties-and-slurs) and [syllable positions](angka-proof.md#syllables-and-word-joins). For a repeat or jump, [trace the playing order](angka-proof.md#repeats-and-returns) separately. Matching words on the page do not guarantee the same return destination.

To compare independent readings from the repository root, run `pkg/angka/tests/proof.sh --readings first.angka second.angka`. It shows disputed beats and rows, with `<>` for an absent row. If a draft fails to import, it compares written rows and returns 40.

Read each verse as whole words across barlines. On a [curved system](angka-proof.md#following-a-curved-system), follow each row through the bend before assigning syllables to verses. Check [punctuation](angka-proof.md#punctuation) separately in each lyric row, especially after a retake. Recheck [credits and stanza endings](angka-proof.md#credits-and-stanza-endings) outside the music crop. Correct, rerender and repeat. Deliver the checked text and requested outputs. List unresolved marks and their locations. Agreement between readings and a successful round trip are not measures of accuracy. Only [grade against a known original](angka-trials.md#grading) when one exists.
