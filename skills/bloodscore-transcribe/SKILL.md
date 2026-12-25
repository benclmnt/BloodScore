---
name: bloodscore-transcribe
description: Transcribe sheet music from a PDF, a scan or a photo of paper into a MuseScore file (.mscz) with BloodScore's bscore command, checking the result by eye against the original. Use when someone wants printed or handwritten music turned into an editable or playable score, especially choral music for practice tracks.
---
<!-- SPDX-License-Identifier: MIT -->

# Transcribe sheet music into .mscz with BloodScore

You read the music with your eyes and write it down as MusicXML; `bscore` turns that into a `.mscz` and draws it back so
you can compare with the original. Nothing to install apart from `bscore` (and `pdftoppm` for PDFs).

## 1. Get page images

- **PDF:** `pdftoppm -r 300 -png score.pdf page` gives `page-1.png`, `page-2.png`, ... Read them one page at a time.
- **Photo of paper:** use it as it is. If it is skewed, dark or blurred, ask for a flatter, brighter photo before you start:
  guessing costs more than asking.
- Note what you see before writing anything: title, composer, the voices or instruments and their clefs, key, time signature,
  tempo, number of systems and bars per system, repeats, first and second endings, D.C./D.S./Coda, lyrics and their verses.

## 2. Write MusicXML, a system at a time

Start from `satb.musicxml` beside this file for choral music. Rules that keep the result right:

- **One part per voice for choirs** (Soprano, Alto, Tenor, Bass, plus Piano if there is an accompaniment), even when the
  original puts two voices on one staff. Each singer can then solo their own line. Divided voices (S1/S2) are two parts too.
- **Tenor** uses the treble clef an octave down (`<clef-octave-change>-1</clef-octave-change>`), as in the template. Write its
  pitches where they sound (a tenor's middle C is C4).
- **Durations:** `<divisions>` is ticks per quarter note. Pick one that covers the shortest note and every tuplet (12 handles
  sixteenths and triplets) and never change it. Every bar of every part must add up to the time signature, a pickup bar
  excepted (mark it `implicit="yes"`). Add `<dot/>` for dotted notes, `<time-modification>` for tuplets.
- **Accidentals:** `<alter>` is the sounding pitch (1 sharp, -1 flat), so a note sharpened by the key signature still has
  `<alter>1</alter>`. Write `<accidental>` only where the page shows one.
- **Lyrics:** on the note they are sung on, `<syllabic>` `begin`/`middle`/`end` for words split across notes, `single` for whole
  words; a word held over several notes has `<extend/>` on its first note; verse 2 is `<lyric number="2">`. Copy spelling and
  punctuation exactly.
- **Ties vs slurs:** a tie joins two notes of the same pitch (`<tie type="start"/>` plus `<notations><tied type="start"/>`);
  a slur joins different pitches (`<slur>`).
- Also copy dynamics (`<direction><direction-type><dynamics>`), tempo, breath marks, fermatas, repeats and endings.

## 3. Convert and check

```sh
bscore -o score.mscz score.musicxml        # fix what it reports and run again
bscore --score-meta score.mscz             # JSON: measures, parts, key, time signatures, lyrics
bscore -o check.pdf score.mscz && pdftoppm -r 150 -png check.pdf check
```

`bscore` tells on stderr what is wrong with the MusicXML, by line and column:

```
score.musicxml:23:58: closing tag </ste> does not match <step>
score.musicxml:207:5: warning: measure 7 of part P1 has 5 beats in 4/4
```

A line without `warning:` means that nothing was written (exit status 40). Warnings are for a score that was written, but not as
you meant it: bars that don't add up, durations that don't go with their type, ties and slurs with one end, misspelled elements,
parts that aren't in the `<part-list>`. Work until there are none. With `--json` each is a record with `file`, `line`, `column`,
`severity` and `message`; `bscore --help` lists the exit statuses.

Then compare `check-N.png` with the original **system by system**, not page by page: bar count per system, clefs, key and time
changes, every pitch (count the lines and spaces), every rhythm, every lyric syllable. Fix the MusicXML and convert again until a
whole pass finds nothing. The layout may differ from the original (line and page breaks); the music must not.

Before you hand it over, play it: `bscore -o score.mp3 score.mscz`. If you can listen, wrong notes stand out; if you can't, say
which bars you were least sure of so a person can listen to those.

## 4. For practice

Give the `.mscz` to the singers: in BloodScore or MuseScore they open it, solo their part in the mixer and play along. Also hand
over `score.mid` (`bscore -o score.mid score.mscz`) for any practice app.
