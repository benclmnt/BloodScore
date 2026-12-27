<!-- SPDX-License-Identifier: MIT -->
# Scores with Claude Code or Codex

Put bscore on PATH. Run sh skills/install.sh from the checkout to link the two skills for both clients. See the [worked example and format](../skills/bloodscore/SKILL.md) and [transcription workflow](../skills/bloodscore-transcribe/SKILL.md).

## Check a correction

    bscore --text song.mscz --part 1 --bars 3-4
    bscore edit song.mscz --dry-run 'set bar 3 beat 2 part 1 voice 1 to E4 quarter'
    bscore edit song.mscz -o fixed.mscz 'set bar 3 beat 2 part 1 voice 1 to E4 quarter'
    bscore --diff song.mscz fixed.mscz
    bscore check fixed.mscz --json
    bscore --lyrics-check fixed.mscz
    bscore --render fixed.mscz --bars 3-4 -o proof.png

Expect just one changed voice. Diff exits 1 when it shows changes. Compare proof.png with the source before reporting success. A crop covers a rectangle on one page, so it may include neighboring music. Use smaller ranges for page breaks.

## Input limits

The compact format handles regular bars, one staff per declared part and up to four voices. Put changes to meter, key or tempo before the first voice of a bar. They apply to every staff until changed again. This example slows down and moves to two flats in bar 2.

    part Alto
    1.1.1 C4/1
    key -2
    tempo 84
    2.1.1 Bb3/1

`--diff` labels these changes with the bar number even if all notes stay the same. The text view samples the first selected staff’s concert key and the playback tempo at each bar start. It rounds the tempo to whole quarter notes per minute. Check the original for independent key signatures, gradual tempo changes and markings within a bar.

A word or hold can continue on a later bar in the same voice and verse. The text view is a summary. Multi-staff parts appear as separate staff rows. Do not use it to reconstruct arbitrary projects. The ABC reader accepts one melody in a major key, explicit L:1/4 or L:1/8, whole bars per line, rests, ties and optional w: lyrics with bar checkpoints. Use ^ for sharp, _ for flat and = for natural. Accidentals apply to the letter through the bar. Fractional lengths must produce a supported plain or dotted note value. For example, save these lines as steps.abc and run `bscore --text steps.abc` to check the F sharps.

    X:1
    T:Steps
    M:4/4
    L:1/4
    K:G
    F =F F/ F/ G | F2 G2 |]
    w: Up and on we go | back home

## Interpret check results

`bscore check FILE --json` writes one diagnostic per line to stderr. A clean score exits 0. Findings exit 1. An unreadable draft can fail during import, so inspect stderr on every nonzero exit. Line and column count characters from 1 in a draft. For imported scores, use the part, staff, bar, beat and voice when line and column are zero.

For a missing row, insert the address the message names before the reported line. For a short bar, check for a missed note before filling the gap with rests. Check compares a pickup with a shortened final bar in the same meter. A complete final bar is allowed.

Run check on the original MusicXML or MXL before saving a project. Import may fill a short part with invisible rests. The warning points at the event that reached furthest in the bar and gives the first uncovered beat. Compare the parts before adding a note or rest. Matching pickups and shortened final bars are allowed. A missing run of measures gives one error with the first missing bar and the number to restore. In timewise files it points to the first shared measure where the part is absent. For a partwise file, look at the last measure before the gap, the empty part body or the part declaration if the body is missing. An explicit empty measure counts as a bar. Bar numbers count physical measures, including pickups and measures with repeated labels.

Addressed edits, dry runs and `--set-lyrics` refuse MusicXML source findings before editing. If check reports a skipped note or rest, fix the MusicXML before conversion. A later check of the saved project cannot see the omitted event. For two pitches of one chord, write the second note immediately after the first with `<chord/>` before its pitch and no intervening `<backup>`. For independent lines, move the cursor back by the intended duration and set different voice numbers. Up to four independent voices fit on a staff. A fifth line may need a separate staff.

Warnings are prompts to compare with the source. The accidental check looks for a written pitch at least two semitones from the key in an otherwise diatonic voice across the bar and its neighbors. Voice ranges come from the score or the corresponding MuseScore vocal template. For SA and TB the first two voices are checked separately. A semitone beyond the range and small excursions in a phrase are allowed. Verify chromatic passages, octave choices and intentional lyric skips against the page even with a clean result.
