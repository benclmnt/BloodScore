# Transcribe a notasi angka hymnal

Use this path for a supplied page of movable-do digits. Work in a fresh directory and keep the source intact. For a PDF, render at 300 dpi with `pdftoppm -r 300 -png book.pdf page`. For a photo, inspect the original at full resolution. Check where the requested hymn starts and ends, especially on pages showing two hymn numbers.

## Read the page twice

First inventory the title and number, key, meter, pickup, bars per system, repeat boundaries, refrain, double bar, aligned verses, stanzas, credits and cross-references. Keep an ordered list of bar numbers for each printed system. A system break can occur inside a bar.

Then transcribe one bar at a time into UTF-8 `hymn.angka`. Use the [format guide](../../docs/numbered-notation.md) and the original [example](../../pkg/angka/tests/pagi.angka). Use the Dutch spelling in the heading, e.g. `do = bes`. Preserve punctuation and case. Read pitch first, then duration, then lyrics. Count up to the printed meter after each bar.

- One digit or bracket group fills a quarter. Each pair of brackets splits its slot into two equal parts. `[56]` shares one line, `[[12][34]]` shares two. Copy each rest as `0`.
- Read vertical dots separately from horizontal ones. `1^` has a high octave dot, `1_` a low one. A dot to the right is a continuation. In `5 [.6]`, 5 lasts a beat and a half. A diagonal across a digit belongs to its pitch, e.g. `4/` or `7\`. A comma high beside a digit can be a breath, written `'`.
- For each bar, number the aligned verse rows `w1:`, `w2:` and so on. Hyphenate divided words, use `_` to hold a syllable, `*` to skip a note and `~` between words on a single note. Rests, tied continuations and prolongation dots consume no syllables. Place `Refrein` on a line before its bar. Use `V ` rows at the end for later verses printed as paragraphs, including their numbers.
- Check that a line break hasn't turned a continuation into an attack. A duration over a bar line needs a tie. Do not invent unreadable pitches or missing text. Record the bar, beat and alternatives for each uncertain mark and request a clearer crop when necessary.

## Render and compare

```sh
bscore --lyrics-check hymn.angka
bscore -T 30 -r 200 -o proof.png hymn.angka
bscore -o proof.pdf hymn.angka
bscore -o proof.mscz hymn.angka
bscore -o check.angka hymn.angka
diff -u hymn.angka check.angka
```

Resolve each line and column diagnostic and rerender. Never use force to pass a damaged bar. Inspect every numbered PNG page beside the source. Compare by bar index even when line breaks differ. For each bar independently record the sequence of digits, accidental strokes, register dots, subdivision levels, continuations, phrase marks and syllables. Recheck standalone verses and credits character by character. Correct the text, rerender and repeat until each readable mark agrees.

Report exact bars divided by total bars, before and after correction. An uncertain mark makes its bar unverified. List each remaining discrepancy and whether glare, curvature, small print or something else obscured the evidence. Score headers and stanza lines separately. Deliver the checked text and requested outputs. A round trip checks the encoding. Only comparison with the source checks the transcription.
