---
name: bloodscore
description: Read, draft, edit and verify sheet music with bscore. Use for MuseScore projects, MusicXML, simple ABC melodies, lyrics, score questions, and visual checks against sheet music.
---
<!-- SPDX-License-Identifier: MIT -->

# Working with BloodScore

Use the installed bscore or app/bscore/bscore in a checkout. See [the CLI reference](commands.md). Keep the source intact. Give each output a fresh path.

## Read before editing

Run bscore --text song.mscz to learn the parts, or narrow it with --part 2 --bars 1-4. Addresses count physical bars, staves and voices from 1. Pitches sound at concert pitch. The text view omits layout, instrument settings and advanced notation. For existing scores, edit the original project by address. Rebuilding it from a summary can discard music.

## Draft a score

Save the following example as wind.bstext. Number rows `bar.part.voice`. Finish every part of bar 1 before starting bar 2. For example, `1.2.1` is the second part in bar 1. Omit the title line for an untitled score.

    title Wind
    meter 4/4
    key 0
    tempo 96
    part Soprano
    part Alto
    1.1.1 !mp C4/4 D4/4 E4/2
    w1: Win-ter wind |
    w2: Soft _ rain |
    1.2.1 G3/2 A3/2
    2.1.1 F4/2~ F4/4 R/4
    w1: blows |
    2.2.1 A3/2 G3/2

Give the meter, key signature in fifths (negative for flats), and quarter notes per minute. Each part line starts one staff. For two-staff SATB use SA and TB with rows 1.1.1, 1.1.2, 1.2.1 and 1.2.2 in that order. Repeat for each bar. Each present voice fills its bar, including rests.

When the page has no opening tempo mark, omit the tempo line or write `tempo default`. Playback starts at 120 BPM. Use `tempo 120` only when the page actually shows that mark. To print it first on beat 3, use `tempo 120 beat 3`. Repeat the line wherever the page repeats the mark, even at the same speed. For playback without a printed mark, use `tempo 84 hidden` or `tempo 84 hidden beat 3`.

In a bar selection, `tempo 84 inherited` means an earlier rate continues here. A mark on a fermata can read `tempo 90 held 45 beat 3`. The mark sets 90 BPM and the hold temporarily plays at 45. Both descriptions are read-only. Edit the original project to keep the surrounding music and holds.

Put changes before the first row of the affected bar, one per line. For a pickup or a short last bar, put its actual length, e.g. `length 1/4` for a one-beat pickup in 3/4, before its first row; that bar's rows fill only that length and bar numbers still count it as bar 1. `meter 3/4`, `key -2` and `tempo 84` apply to all staves from beat 1. A common key resets all staff keys. Put overrides like `key 1 staff 2` after it. Use `key 1 staff 2 beat 3` for a mid-bar change on one staff or `tempo 84.5 beat 3` for a tempo change on all staves. Count beats in units of the meter denominator. List keys in increasing beat order, then tempos in increasing beat order. Use 5 to 999 BPM with up to four decimal places. Keep any fifth decimal shown by `--text`. Diff labels changes by bar. Gradual changes can appear as steps.

- Write explicit accidentals even in key. F#4/8. is a dotted eighth, Bb3/2 a half. Use C4+E4/4 for a chord. Append @accent, @staccato, @tenuto or @staccatissimo. Repeat |: and :| on all rows of the repeated boundary bars.
- In `E4+C5/4@cue(E4)` only C5 sounds. Use `@small(E4)` for a small E4 that plays, including across a playback tie. Mark each affected pitch once. A small rest is `R/4@small(R)`. Count a fresh cue chord as one lyric slot, using * if it has no word.
- Copy the printed octave under an octave line. In `C4/4@8va E4/4@end-8va G4/2` the notes sound C5, E5 and G4. Mark voice 1 once for the whole staff. Match the end to the start, including on one chord, as in `B6/1@15mb@end-15mb`. Use `8va`, `15ma`, `22ma` for higher playback and `8vb`, `15mb`, `22mb` for lower. If you see a read-only `ottava` row, expand the crop to both ends.
- Put an ornament once on the note or chord, as in `E4/4@trill` or `C4+E4/2@staccato@turn`. It takes no extra lyric slot. Drafts also accept `@inverted-turn`, `@slashed-turn`, `@mordent`, `@inverted-mordent`, `@long-mordent` and `@long-inverted-mordent`. Keep read-only `@ornament(...)` and custom playback settings in the original project.
- For a trill with a wavy line, use `E4/4@trill-line G4/4@end-trill-line`. The line covers G4 too. For one chord use `E4/2@trill-line@end-trill-line`. The trill symbol is included. If `--text` shows `@trill-line-to(2.1.1,3)`, include bar 2 to see the last note on beat 3.
- Use `E4/4@slur G4/4@end-slur` for a slur. Both notes take lyric slots. Close it in the same voice, even across bars. Use `@end-slur@slur` to share a note between phrases. A read-only `@slur-to(2.1.1,3)` points to bar 2, staff 1, voice 1, beat 3. Include both bars to see the whole phrase.
- A trailing `~` ties every pitch to the next event in that voice. Use `C4+E4/2~(C4) C4+E4/2` to hold C4 while playing E4 again. Both chords take lyric slots. For several held pitches use `~(C4+G4)`. Spell them identically at both ends.
- Put dynamics before the note or rest where they start. For example, `1.1.1 !p C5/1` and `1.1.2 !f G4/1` give the upper and lower voices different levels. For one mark shared by all voices of the part, put `!mf@instrument` on voice 1. Leave the other rows unmarked at that beat.
- Put `@cresc` or `@dim` on the first event in voice 1 and `@end-hairpin` on the last event covered. In `C4/4@cresc D4/4 E4/4@end-hairpin !f@instrument F4/4` the wedge stops at the forte. Use `@cresc-above` or `@dim-above` above the staff. Expand a clipped `hairpin` row to both bars.
- Mark a rolled chord once with `C4+E4+G4/2@arp`. Use `@arp-up` or `@arp-down` for arrows and `@non-arp` for a bracket.
- Connect one chord member to the next event in that voice with `C4+E4/2@gliss(C4,G4) G4+C5/2`. Add a stroke and optional label as in `@gliss(C4,G4,wavy,gliss.)`. Strokes are solid, dashed, dotted or wavy. Check the reopened project with `--diff`.
- In voice 1, `C4/4@pedal D4/4 E4/4@change-pedal F4/4@end-pedal` changes the pedal on E and releases after F. Use `@pedal-sign` for signs alone without changes. Check separate `pedal` rows for beats inside a held note and keep those in the original score.
- In `!f E4+C5/4@velocity(E4,27)` only E4 has a fixed MIDI velocity. Use 1 to 127 or omit the override to follow dynamics. A trailing percent sign as in `@velocity(E4,27%)` means a relative MIDI offset. This is read-only. Edit the original MSCZ to preserve it.
- Put one w1: line per bar under its voice. Use w2: for verse two. Give one slot per sung chord, skipping rests and tied continuations. A hyphen splits syllables, _ holds one more attack, * leaves one blank and ~ joins words on one attack. End with |. For a word across two bars, end the first line with `Win- |` and start the next with `w1: ter`. A leading _ continues the previous sung syllable in that voice and verse.
- Use a richer input format when the page needs tuplets, overlapping slurs or overlapping trill lines. Preserve uncertain readings as questions for the user.

To print punctuation in a lyric, write `\*`, `\_`, `\-`, `\~`, `\|` or `\\`. For example, `w1: \* * Sing _ |` prints an asterisk, skips a note and holds “Sing” for two notes. Preserve the escapes when editing a line from `--lyrics`.

For a single melody in a major key, simple ABC also works. Give L:1/4 or L:1/8 and K:G or another major key, write complete bars on each line, and separate lyric groups with | on a w: line.

## Verify and fix

    bscore check wind.bstext --json
    bscore -o wind.mscz wind.bstext
    bscore --lyrics-check wind.mscz
    bscore --render wind.mscz --bars 1-2 -r 180 -o proof.png
    bscore --diff wind.bstext wind.mscz

Open the exact output path (`proof.png` above) in the working directory. Without `--bars` the crop covers the whole score. Use `-r 180` for a preview. Omit it to inspect fine details. Include both bars when checking a tie or lyric line across a barline. If the crop crosses pages, repeat the render command for each suggested `--bars` range with a fresh PNG path.

In a diff, `E4/4@hidden(E4)` means the notehead is hidden. `@hidden(w1)` marks a hidden verse 1 syllable on this note. In `@color(E4,#FF0000)` only the E4 notehead is red. A shared stem uses `@color(stem,#FF0000)`. `@staff(2)` means the event appears on staff 2. After a gap, `@beat(3)` locates the next event on beat 3. `@held(C4)` continues a tie from before the selected bars. `@hidden(tie:C4)` hides the tie starting on C4. These are read-only annotations. Check the source and render that bar before delivering.

Read `E4+C5/4@head(C5,diamond)@stem(none)` as a stemless quarter chord with a diamond on C5. `cross` means X and `plus` means +. `@head(E4,normal,half)` changes the head to a hollow one while the duration stays the same. `@parens(E4)` puts E4 in parentheses. Keep these marks out of drafts.

Check cues with `--diff`. A silent cue and a small sounding note can look identical. The read-only mark `@play(E4,off)` means a full-size muted E4. Keep the original MSCZ because MusicXML export can turn that note back on.

Read `C4/1 !p@instrument@beat(3)` as a shared piano mark on beat 3 during the whole note. On dynamics, `@staff` applies to all voices of that staff, `@hidden` hides the print, `@play(off)` disables audition and `@velocity(57)` overrides the usual velocity. These details are read-only. MIDI export can still use hidden marks and marks with Play off.

Keep the MSCZ and compare it with any MusicXML export using `--diff`. Check mid-bar keys and the beats of tempo changes during sustained notes. Export can omit a key or a hidden dynamic, shift a tempo or turn a voice-specific dynamic into a shared one. If check reports a skipped tempo, place the direction at its beat between notes and remove the offset. Check the corrected source again.

Read stderr even on success. JSON diagnostics have file, line, column, severity and message. Zero location means a score-level finding. Follow the part, bar, beat and voice in the message. A missing row names the address to insert before the reported line. For a short verse, count attacks again before adding a skip. Check isolated accidentals and vocal range warnings against the page before changing a pitch. In SA and TB, voice 1 is the higher singer and voice 2 the lower. Check returns 1 for findings. An import failure has its own nonzero status. Diff returns 1 for changed rows. Inspect the PNG and compare with the source, including rhythms, octave, lyric placement, ties and repeat signs. Silence from check cannot verify intent.

Check MusicXML before conversion. Addressed edits and verse changes stop on source findings. Import can fill a short part with invisible rests. For a run of missing measures, restore the reported count starting at the named bar. An empty part needs measures even if the whole part is silent. If a part ends early, inspect the event at the reported line and compare the next beat with the other parts. Restore any omitted note or rest, then check the original draft again. A skipped note will be absent from the project. Check the cursor after `<backup>` and give independent lines different voice numbers. For a chord, put `<chord/>` before the next pitch in an adjacent note and remove the backup between the notes.

    bscore edit wind.mscz --dry-run 'set bar 1 beat 2 part 1 voice 1 to Eb4 quarter'
    bscore edit wind.mscz -o lower.mscz 'transpose bars 1-2 -2'
    bscore --diff wind.mscz lower.mscz
    bscore check lower.mscz

Use `set` on a single untied note starting on a whole-number beat on the first staff of the chosen part. Count beats in units of the meter denominator. Give the existing length as whole, half, quarter, eighth or 16th. If the message shows `D4/4`, confirm that D4 is the intended note before retrying with the suggested quarter command. A refusal leaves the output untouched. Retry the full command list.

Transpose takes signed semitones up to an octave and an optional trailing part number written as part 2. Only a whole-score transpose with no part filter also moves the key signature. Inspect every changed row. Report the output path, checks run and remaining uncertainty.

## Edit verses and make practice files

Use the original score and a complete verse line. Track numbers are four times the zero-based staff index plus the voice number. The first voices on four staves use 1, 5, 9 and 13. Read a verse before replacing it. For Wind, save `w2: Soft _ rain | falls |` in verse.txt to add a word to the second bar.

    bscore --lyrics --verse 2 --lyric-track 1 wind.mscz
    bscore --set-lyrics 2 verse.txt --lyric-track 1 -o sung.mscz wind.mscz
    bscore --lyrics-check sung.mscz --lyric-track 1
    bscore --diff wind.mscz sung.mscz

Keep `@above(w1)`, `@color(w1,#CC0000)` and `@style(w1,italic)` out of the verse file. They describe the syllable at that beat. A replacement keeps its style. If one syllable contains several styles or a music symbol, leave it unchanged and edit it separately in the score editor.

For a correction, change just the wrong words in the line from `--lyrics`. On repeats and alternate endings keep the same syllable slots, hyphens and holds. An incoming dash from a different ending can appear as `@syllabic(w1,end)` in the diff. Keep this read-only annotation out of the verse file.

In a diff, `@extend(w1)` marks a verse 1 extender ending on its own chord or a tied continuation. Keep it in the original project. It takes no extra lyric slot. MusicXML can turn `_ *` into `_ _`. If an extender changes on readback, use MSCZ and check the line at the reported beat.

For each additional verse, change both the number in the file and the command. Start from the latest verified output.

To extract the alto from Wind, first confirm the staff number in the middle of each address. A filtered text view keeps the original staff numbers. Give both endpoints the same staff to save the whole staff across all measures.

    bscore --text wind.mscz --part 2
    bscore --region '{"start":{"staff":2},"end":{"staff":2}}' -o alto.mscz wind.mscz
    bscore check alto.mscz
    bscore --text alto.mscz

Compare the notes and words with staff 2 of the original. The extracted staff is now staff 1. For practice scores with one staff per singer, repeat from the original for each singer.
