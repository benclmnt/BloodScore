---
name: bloodscore-transcribe
description: Transcribe sheet music from a PDF, scan or photo of paper into a MuseScore file (.mscz) using BloodScore's bscore command, verifying the rendered output visually against the original. Use for Indonesian notasi angka hymnals (.angka), or when converting printed or handwritten music into an editable or playable score, especially choral music for practice tracks.
---
<!-- SPDX-License-Identifier: MIT -->

# Transcribe sheet music into .mscz with BloodScore

For an Indonesian notasi angka hymnal, follow [the numbered transcription workflow](angka.md) and use `.angka`.

For staff notation, read the music visually and write it as MusicXML; `bscore` converts it to `.mscz` and renders it back so you can verify it
against the original. Required tools: `bscore` (and `pdftoppm` for PDFs).

## 1. Prepare page images

- **PDF:** run `pdftoppm -r 300 -png score.pdf page` to produce `page-1.png`, `page-2.png`, and so on. Inspect one page at
  a time.
- **Photo of paper:** use it as supplied. If the photo is skewed, dark or blurred, ask for a flatter, brighter image before
  starting; guessing introduces errors.
- Before writing MusicXML, record the score structure: title, composer, voices or instruments and their clefs, key
  signature, time signature, tempo, number of systems and bars per system, repeats, first and second endings,
  D.C./D.S./Coda markings, lyrics and verses.

## 2. Write MusicXML one system at a time

For choral music, start from `satb.musicxml` beside this file. Follow these rules:

- **One part per voice for choirs:** create separate parts (Soprano, Alto, Tenor, Bass, plus Piano if accompanied), even
  when the original puts two voices on one staff, so each singer can solo their own line. Split divided voices (S1/S2)
  into separate parts as well.
- **Tenor clef:** use treble clef an octave down (`<clef-octave-change>-1</clef-octave-change>`), as in the template.
  Write pitches where they sound (a tenor's middle C is C4).
- **Durations:** `<divisions>` sets ticks per quarter note. Choose a value that divides the shortest note and every tuplet
  (12 covers sixteenths and triplets) and keep it constant throughout the score. Every bar of every part must sum to the
  time signature, except a pickup bar (mark it `implicit="yes"`). Use `<dot/>` for dotted notes and `<time-modification>`
  for tuplets.
- **Accidentals:** `<alter>` encodes the sounding pitch (1 sharp, -1 flat), so a note sharpened by the key signature still
  requires `<alter>1</alter>`. Include `<accidental>` only where the page prints one.
- **Lyrics:** attach lyrics to the note on which they are sung. Use `<syllabic>` with `begin`, `middle` or `end` for split
  words and `single` for whole words; place `<extend/>` on the first note of a word held across multiple notes; use
  `<lyric number="2">` for verse 2. Preserve spelling and punctuation exactly.
- **Ties vs slurs:** a tie connects two notes of the same pitch (`<tie type="start"/>` plus
  `<notations><tied type="start"/>`); a slur connects different pitches (`<slur>`).
- **Markings:** include dynamics (`<direction><direction-type><dynamics>`), tempo, breath marks, fermatas, repeats and
  endings.

## 3. Convert and verify

```sh
bscore -o score.mscz score.musicxml        # fix what it reports and run again
bscore --lyrics-check score.mscz          # review syllables beside pitches, bar by bar
bscore --score-meta score.mscz             # JSON: measures, parts, key, time signatures, lyrics
bscore -o check.pdf score.mscz && pdftoppm -r 150 -png check.pdf check
```

`bscore` reports MusicXML errors and warnings on stderr with line and column numbers:

```
score.musicxml:23:58: closing tag </ste> does not match <step>
score.musicxml:207:5: warning: measure 7 of part P1 has 5 beats in 4/4
```

A line without `warning:` is an error: no file is written (exit status 40). Warnings indicate a score was written with
likely defects: bars whose durations do not match the time signature, durations inconsistent with their note type,
unterminated ties or slurs, misspelled elements, or parts missing from `<part-list>`. Resolve all errors and warnings.
With `--json`, each diagnostic is a record with `file`, `line`, `column`, `severity` and `message`; run `bscore --help`
for all exit statuses.

Compare `check-N.png` against the original **system by system**, not page by page: bar count per system, clefs, key and
time changes, every pitch (count lines and spaces), every rhythm and every lyric syllable. Update the MusicXML and
reconvert until a full pass finds no discrepancies. Line and page breaks may differ from the original; the musical content
must not.

Before delivery, render audio: `bscore -o score.mp3 score.mscz`. If you can listen to the result, wrong notes are easy to
spot; if you cannot, note which bars you were least certain about so a reviewer can check them by ear.

## 4. Practice files

Deliver the `.mscz` file so singers can open it in BloodScore or MuseScore, solo their part in the mixer and play along.
Also export `score.mid` (`bscore -o score.mid score.mscz`) for external practice apps.
