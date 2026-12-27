---
name: bloodscore-transcribe
description: Transcribe sheet music including Indonesian notasi angka hymnals from scans, PDF pages or photos to editable MuseScore projects, then check notes and lyrics against the source.
---
<!-- SPDX-License-Identifier: MIT -->

# Transcribe a page

For Indonesian notasi angka hymnals use the [numbered transcription workflow](angka.md) and .angka files.

For staff notation use the [BloodScore skill](../bloodscore/SKILL.md) for the notation and commands. Render PDF pages with pdftoppm -r 300 -png input.pdf page. Work one system at a time. Record the key, meter, instrument order, clefs, repeat boundaries and pickup before entering notes. Keep page and bar numbers beside your working notes.

Write complete bars in a .bstext draft. Use one part per singer for independent practice parts. Put each verse immediately below its voice.

    meter 3/4
    part Alto
    1.1.1 D4/4 E4/4 F4/4
    w1: Morn-ing light |
    w2: Sing _ on |

Run bscore check draft.bstext after each system. Resolve every mismatch against the image. Count attacks after rests and tied continuations have been excluded. For notation the compact reader cannot represent, use a complete MusicXML source such as the adjacent SATB template and check that file too.

    bscore -o song.mscz draft.bstext
    bscore --text song.mscz --bars 1-1
    bscore --lyrics-check song.mscz
    bscore --render song.mscz --bars 1-1 -o proof.png

For MusicXML or an existing project, write a separate UTF-8 line per voice and verse. Include every bar, for example `w1: Pa-gi | si~kecil _ * |`. Use `-` within a word, `~` between words sharing a note, `_` for another held attack and `*` for a skip. Count a chord once. Select tracks 1, 5, 9 and 13 for the first voices of four staves. Use the latest checked file as the input for each edit.

    bscore --lyrics-check song.musicxml
    bscore --set-lyrics 1 soprano.txt --lyric-track 1 -o sung.mscz song.musicxml
    bscore --lyrics --verse 1 --lyric-track 1 sung.mscz
    bscore --lyrics-check sung.mscz

In a lyric row, `\*` prints an asterisk and `*` skips an attack. Prefix a literal underscore, hyphen, tilde, vertical bar or backslash with a backslash too. Copy the escapes from `--lyrics` when correcting another word.

Inspect the crop beside the original. Repeat for all systems, splitting ranges at page breaks. Check every verse, pitch, accidental, stem direction, chord, rest, tie and repeat. Update the draft, convert to a fresh file and repeat the visual check. Use bscore --diff old.mscz new.mscz to verify the scope of corrections. Flag unclear symbols and missing pages explicitly.
