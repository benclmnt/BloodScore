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
    bscore --render fixed.mscz --bars 3-4 -r 180 -o proof.png

Expect just one changed voice. Diff exits 1 when it shows changes. Compare proof.png with the source before reporting success. Use `-r 180` for a screen-sized preview or omit it for full resolution. The crop keeps the selected bars in their page positions, including lyrics that extend past the barline. Include both bars to check a tie, slur or lyric line that crosses the boundary. If the range crosses pages, run each suggested `--bars` range with a different output path.

The duration in `set` checks that you found the intended note. For example, if you asked for `G4 half` and the diagnostic shows `A4/4`, check the address against the source. To change just that pitch, retry with `G4 quarter`. If a note spans the requested beat, the message gives its starting beat. Check the voice before moving the edit there. A failed command leaves the output untouched, even if earlier commands in the same invocation succeeded.

## Input limits

The compact format handles one staff per declared part and up to four voices. A bar whose actual length differs from its meter, such as a pickup or a short last bar, takes a `length` line: `length 1/4` before a one-beat pickup in 3/4. Its rows fill only that length. A pickup without one gets a check error that suggests the line. Put changes to meter, key or tempo before the first voice of a bar. This example moves the second staff to two flats in bar 2 and slows both parts on beat 3.

    part Soprano
    part Alto
    1.1.1 C4/1
    1.2.1 A3/1
    key -2 staff 2
    tempo 84 beat 3
    2.1.1 D4/2 F4/2
    2.2.1 Bb3/1

`--diff` labels these changes with the bar number even if all notes stay the same. A common `key -2` resets every staff. Put any staff overrides after it. Each key lasts until that staff or the common key changes. The text view uses concert keys. A key can change within a bar. For example, `key -2 staff 2 beat 3` delays the alto change above until beat 3. List keys in beat order. At each beat put the common key before staff overrides.

When the page has no opening tempo mark, omit the tempo line or write `tempo default`. Playback starts at 120 BPM. Use `tempo 120` only when the page actually shows that mark. To print it first on beat 3, use `tempo 120 beat 3`. Repeat the line wherever the page repeats the mark, even at the same speed. For playback without a printed mark, use `tempo 84 hidden` or `tempo 84 hidden beat 3`.

In a bar selection, `tempo 84 inherited` means an earlier rate continues here. A mark on a fermata can read `tempo 90 held 45 beat 3`. The mark sets 90 BPM and the hold temporarily plays at 45. Both descriptions are read-only. Edit the original project to keep the surrounding music and holds.

Tempo applies to all staves. Give one tempo per line in increasing beat order. Beat 1 is the default. Count beats in units of the meter denominator, so beat 2.5 in 6/8 is three sixteenths into the bar. Use 5 to 999 quarter notes per minute with up to four decimal places, for example `tempo 84.25 beat 2.5`. Keep a fifth decimal if it appears in `--text`. It distinguishes playback rates that round to the same four decimals. If a draft asks for more precision than a project can store, check suggests a tempo that will survive saving. A gradual change or a hold can appear as several tempo steps. Check the original for the printed markings.

Keep the MSCZ for mid-bar key changes and tempo changes during sustained notes. MusicXML export can omit the key, move a tempo mark or merge two changes at one beat. For example, a change on beat 3.5 over a whole note in 4/4 can reopen on beat 2. Run `bscore --diff song.mscz song.musicxml` before delivering the export.

Check the MusicXML source as well. Two tempo directions written together with different offsets can lose the second tempo on import. If check reports a skipped tempo, move that direction to the intended beat and remove its offset. For example, place a beat 3 direction between two half notes in 4/4. During a sustained note, use `<forward>` and a matching `<backup>` to move to that beat and back. Check the corrected source and inspect the reopened project with `--text`.

In `--text` and `--diff`, read `C4+E4/4@hidden(E4)@hidden(w2)` as a quarter-note chord with a hidden E4 and a hidden syllable in verse 2. The lyric line retains the words. Read `@color(E4,#9437FF)@color(stem,#2468AC)` as a purple E4 notehead and a blue stem shared by the chord. A colored rest uses `@color(R,#FF0000)`. An optional last number gives opacity from 0 to 255. `@staff(2)` means the event belongs to the row’s voice but is written on staff 2. After a gap, `@beat(3)` locates the next event on beat 3. These annotations describe the score and are read-only. Edit the original project and render the bar to check the page. Layout can hide a staff or cover a word even when the score marks each item as visible.

Use `@cue(E4)` for a small silent E4 and `@small(E4)` for a small E4 that plays. Name each affected pitch once. In this example the first chord sounds only C5, the second sounds both notes and the third sounds only E4. A small rest still takes its full duration.

    part Violin
    1.1.1 E4+C5/4@cue(E4) E4+C5/4@small(E4) E4+C5/4@small(E4)@cue(C5) R/4@small(R)

Check the saved score with `--diff`. The page alone cannot show whether a cue plays. MusicXML uses `<cue/>` for a silent cue and `<type size="cue">quarter</type>` for a small sounding quarter. A full-size note with playback off appears as `@play(E4,off)`. This annotation is read-only. Keep the MSCZ for such notes because MusicXML export can switch playback back on.

To set the MIDI velocity of one pitch, use an integer from 1 to 127. In this bar, only the first E4 plays at 27. C5 and the remaining notes follow the printed forte.

    part Harp
    1.1.1 !f E4+C5/4@velocity(E4,27) G4/4 E4/2

MusicXML gives note dynamics as a percentage of forte, so `<note dynamics="30">` becomes `@velocity(E4,27)` on E4. Omit the override to follow dynamics. In a native project, `@velocity(E4,27%)` means MIDI export increases the current level by 27%. This relative form is read-only. Edit the original project and keep the result as MSCZ. A MusicXML export can turn the offset into a fixed strike.

In `E4+C5/4@head(C5,diamond)@stem(none)`, only C5 has a diamond head and the chord has no stem. Head names follow the native project. `cross` is an X (MusicXML `x`) and `plus` is a + (MusicXML `cross`). In `E4/4@head(E4,normal,half)@parens(E4)`, the quarter note has a hollow head in parentheses. Its duration stays one beat in 4/4. `@scheme(E4,name-pitch)` requests a pitch name in the head. Keep these read-only annotations out of drafts. When writing MusicXML, repeat `<stem>none</stem>` on every member of a stemless chord. Studio uses the last written member to decide whether to draw the stem and the first to set its color.

For an octave line, enter pitches at the octave shown by the noteheads. Put the start and end on voice 1. Every voice on that staff shifts through the **whole last event**. Here the printed E4 and F4 sound E5 and F5. The G4 after the line sounds G4.

    part Piano
    1.1.1 C4/2 E4/2@8va
    2.1.1 F4/4@end-8va G4/4 C4/2

Use `@8va`, `@15ma` or `@22ma` to sound one, two or three octaves higher. Use `@8vb`, `@15mb` or `@22mb` to sound lower. Match the end to the start, as in `B6/1@15mb@end-15mb` for a single printed B6 that sounds B4. MusicXML stores the sounding octave and uses `type="down"` for 8va.

With just bar 1 in view, `ottava @8va staff 1 voice 1 from bar 1 beat 3 until bar 2 beat 2` gives the exact boundaries. The first unshifted beat is bar 2 beat 2. Include both bars to see the editable pair. Overlaps, lines anchored in another voice and lines stopping inside a note also use this read-only form. Keep those in the original project.

Put a standalone ornament on the chord at the beat where it should print. The following bar has a trill on beat 1 and a turn on beat 3. Each chord takes one lyric slot.

    part Soprano
    1.1.1 E4/4@trill G4/4 F4/4@turn E4/4
    w1: Blue birds glide home |

For turns, use `@turn`, `@inverted-turn` or `@slashed-turn`. For mordents, use `@mordent`, `@inverted-mordent`, `@long-mordent` or `@long-inverted-mordent`. You can combine a mark with an articulation, as in `C4+E4/2@staccato@trill`.

For a trill with a wavy line, put `@trill-line` on the first chord and `@end-trill-line` on the **last event covered** in that voice. The symbol is included. For one note, use `E4/2@trill-line@end-trill-line`. Here the line runs through the first quarter note of bar 2.

    1.1.1 C4/2 E4/2@trill-line
    2.1.1 F4/4@end-trill-line G4/4 C4/2

With `--bars 1-1`, E4 shows `@trill-line-to(2.1.1,1)`. With `--bars 2-2`, F4 shows `@trill-line-from(1.1.1,3)`. Include both bars to check the span. Explicit addresses, overlapping lines, custom shapes and lines ending partway through a note are read-only. Edit those in the original project.

A hidden trill appears as `@trill@hidden(trill)`. A silent one has `@play(trill,off)`. Keep these read-only annotations, `@interval(...)`, `@style(trill,baroque)` and unfamiliar symbols shown as `@ornament(...)` in the native project.

Put `@slur` on the first note of a phrase and `@end-slur` on the last. Use one open slur per voice. A slur can cross a barline, and the last note can start another slur. Each fresh attack still takes a lyric slot.

    part Soprano
    1.1.1 E4/4@slur G4/4@end-slur@slur F4/4 E4/4
    w1: Blue birds glide home |
    2.1.1 D4/4@end-slur E4/4 D4/4 C4/4
    w1: past our old mill |

With `--bars 1-1`, the G4 shows `@slur-to(2.1.1,1)`. Its other end is in bar 2, staff 1, voice 1, beat 1. Selecting only bar 2 shows `@slur-from(1.1.1,2)` on D4. These addresses also distinguish overlapping slurs and slurs between voices. Keep explicit addresses, `@hidden(slur)` and line styles such as `@line(slur,dashed)` in the original project. They are read-only.

A trailing `~` ties every pitch to the next event in that voice. To tie only some pitches, put their names in parentheses after `~`. Each named pitch must occur with the same spelling on both sides of the tie.

    part Piano
    1.1.1 C4+E4+G4/4~(C4+G4) C4+G4/4~ C4+E4+G4/4~(E4) E4/4
    w1: Hold on |

Only beats 1 and 3 have lyric slots. Beat 2 continues both notes, beat 3 adds a fresh E4, and beat 4 holds that E4. Compare `--text` before and after saving. In a range starting after the tie began, `@held(C4+G4)` identifies the pitches carried into view. A hidden tie appears as `@hidden(tie:C4)` on the starting note. Both annotations are read-only. For ties that skip notes or change voices, keep the original project.

For example, `E4/4@above(w1)@color(w1,#CC0000)@style(w1,bold+italic)` places the first verse’s red, bold italic syllable above the staff. These read-only marks stay on the note. Copy only the verse line from `--lyrics` into the file for `--set-lyrics`. A replacement inherits the formatting of the syllable at that beat. In `@style(w1,2:italic,3:plain)`, the first two characters are italic and the next three are plain. Leave that syllable unchanged in the line and use the score editor to change it. Check the result with `--diff` and render the bar to inspect the spacing.

In lyric lines, prefix a printed control character with a backslash. For example, `w1: \* * \_ \- | \| \~ \\ End |` prints an asterisk on beat 1, skips beat 2, then prints an underscore and a hyphen. The next bar starts with a printed bar, tilde and backslash. A plain `_` extends the previous syllable, `-` divides a word and `~` joins words on one note. For a correction, get a fresh line with `--lyrics --verse 1` and keep the backslashes on unchanged words.

In `w1: Sun- | set | * * * rise | now |`, the first ending sings “Sun-set” and the second sings “Sun-rise”. To correct the last word, change only `now` to `day` in the line from `--lyrics`. The editor keeps each incoming hyphen and the exact length of every unchanged hold. For existing verses in scores with repeats or alternate endings, keep the slot pattern, hyphens and holds intact. Use the score editor to move syllables between endings.

In `--text` or `--diff`, `@syllabic(w1,end)` on “rise” means it ends a word even though the preceding printed syllable has no trailing hyphen. This read-only mark shows where the stored syllable differs from reading the verse in file order. Leave it out of the verse file.

Read `@extend(w1)` as the end of a verse 1 lyric extender. The marker is read-only and appears when the line ends on the syllable’s own chord or on a tied continuation. Neither takes a separate `_` slot. For example, `E4/4@held(E4)@extend(w1)` ends a line under a note tied from an earlier bar. Use `--set-lyrics` on the original project to change the words. It keeps that endpoint when the same attacks are held.

Compare the reopened export with the project. MusicXML can lengthen `w1: sky _ * blue |` to `w1: sky _ _ blue |` because the next syllable determines the end of the line. If `--set-lyrics` reports a changed extender, retry with an MSCZ output. The reported beat locates the syllable where the line starts.

Write a dynamic before a note or rest. In this example, both singers start at piano. Only the soprano changes to forte on beat 3.

    part SA
    1.1.1 !p@instrument C5/2 !f D5/2
    1.1.2 E4/2 F4/2

Use `@instrument` once on voice 1 for a shared mark. For separate levels at that beat, remove `@instrument` and write a dynamic on each row. Compare the reopened project with the MusicXML export. A voice-specific level can become shared and a hidden mark can disappear.

For a hairpin, put `@cresc` or `@dim` on the first event and `@end-hairpin` on the **last event covered**. Mark voice 1 once for the instrument. Here the crescendo runs through D5. The forte falls on the next beat.

    part Piano
    1.1.1 !p@instrument E4/4 F4/4@cresc G4/4 A4/4
    2.1.1 B4/4 C5/4 D5/4@end-hairpin !f@instrument E5/4

Use `@cresc-above` or `@dim-above` for a wedge above the staff. For a single event, use `G4/2@dim@end-hairpin`. A clipped view reports both endpoints, for example `hairpin @cresc staff 1 voice 1 from bar 1 beat 2 until bar 2 beat 4`. The last address is where the wedge stops. Include both bars for the editable pair. Keep overlapping lines, custom labels and lines that end inside a note in the original project.

Mark a rolled chord once, as in `C4+E4+G4/2@arp`. Add an arrow with `@arp-up` or `@arp-down`. Use `@non-arp` for the bracket. Native projects can also show straight arrows with `@arp-up-straight` or `@arp-down-straight`. A mark that spans voices has a read-only `@span` annotation. Keep it in the original project.

For a glissando, name the starting pitch and its destination in the **next event of the same voice**. In the first bar the line connects only the bottom two notes. In the second a wavy line carries the label “gliss.”.

    part Piano
    1.1.1 C4+E4/2@gliss(C4,G4) G4+C5/2
    2.1.1 E4/2@gliss(E4,C5,wavy,gliss.) C5/2

The third field is `solid` (default), `dashed`, `dotted` or `wavy`. After the stroke you can specify playback (`chromatic`, `whitekeys`, `blackkeys`, `diatonic` or `portamento`). Add `gliss.` last for a printed label, as in `@gliss(G4,D5,wavy,portamento,gliss.)`. Use at most one line per starting pitch. A bar line can separate the two events. If you see `@from` and `@to`, expand the range to include both endpoints. Keep longer lines, grace notes, custom labels and easing overrides in the original score. Check a native conversion with `--diff` before relying on its line styles.

For sustain pedal, put `@pedal` on the first event in voice 1. Put `@change-pedal` on the attack where the player lifts and immediately presses the pedal again. Put `@end-pedal` on the **last event covered**. Here the change falls on A5 at beat 3 and the release follows E5 in the next bar.

    part Piano
    1.1.1 A5/4@pedal B5/4 A5/4@change-pedal G5/4
    2.1.1 F5/4 E5/4@end-pedal D5/4 C5/4

Use `@pedal-sign` in place of `@pedal` for a printed “Ped.” and release sign without a line. Changes require a line. A rest can carry either endpoint. For a clipped line or a change inside a held note, a separate `pedal` row gives the exact beats. Keep those rows, sostenuto and custom hook or text annotations in the original score. Compare the saved project with the source using `--diff` and inspect the crop for missing signs.

In `--text`, a dynamic with its own beat can fall during a sustained note. For example, `C4/1 !p@instrument@beat(2.5)` places the mark halfway between beats 2 and 3. It consumes no time or lyric slot. On a dynamic, `@staff` shares the mark across one staff, `@hidden` hides the mark on the page, `@play(off)` disables audition and `@velocity(57)` sets a custom velocity. These annotations are read-only. Check print and playback separately. MIDI export still uses hidden marks and can use marks with Play off.

A word or hold can continue on a later bar in the same voice and verse. The text view summarizes the music. Multi-staff parts appear as separate staff rows. An empty `--diff` can still hide differences in instrument settings, note lengths in playback, credits and layout. Edit existing projects in place by address or save an edited copy. The ABC reader accepts one melody in a major key, explicit L:1/4 or L:1/8, whole bars per line, rests, ties and optional w: lyrics with bar checkpoints. Use ^ for sharp, _ for flat and = for natural. Accidentals apply to the letter through the bar. Fractional lengths must produce a supported plain or dotted note value. For example, save these lines as steps.abc and run `bscore --text steps.abc` to check the F sharps.

    X:1
    T:Steps
    M:4/4
    L:1/4
    K:G
    F =F F/ F/ G | F2 G2 |]
    w: Up and on we go | back home

## Interpret check results

`bscore check FILE --json` writes one diagnostic per line to stderr. A clean score exits 0. Findings exit 1. A read failure exits 40. Inspect stderr on every nonzero exit. A fatal JSON diagnostic can be the only record. For example, if the header asks for `tempo 120.00001`, use the suggested `tempo 120` and check the corrected draft again. Line and column count characters from 1 in a draft. For imported scores, use the part, staff, bar, beat and voice when line and column are zero.

For a missing row, insert the address the message names before the reported line. For a short bar, check for a missed note before filling the gap with rests. Check compares a pickup with a shortened final bar in the same meter. A complete final bar is allowed.

Run check on the original MusicXML or MXL before saving a project. Import may fill a short part with invisible rests. The warning points at the event that reached furthest in the bar and gives the first uncovered beat. Compare the parts before adding a note or rest. Matching pickups and shortened final bars are allowed. A missing run of measures gives one error with the first missing bar and the number to restore. In timewise files it points to the first shared measure where the part is absent. For a partwise file, look at the last measure before the gap, the empty part body or the part declaration if the body is missing. An explicit empty measure counts as a bar. Bar numbers count physical measures, including pickups and measures with repeated labels.

Addressed edits, dry runs and `--set-lyrics` refuse MusicXML source findings before editing. If check reports a skipped note or rest, fix the MusicXML before conversion. A later check of the saved project cannot see the omitted event. For two pitches of one chord, write the second note immediately after the first with `<chord/>` before its pitch and no intervening `<backup>`. For independent lines, move the cursor back by the intended duration and set different voice numbers. Up to four independent voices fit on a staff. A fifth line may need a separate staff.

Warnings are prompts to compare with the source. The accidental check looks for a written pitch at least two semitones from the key in an otherwise diatonic voice across the bar and its neighbors. Voice ranges come from the score or the corresponding MuseScore vocal template. For SA and TB the first two voices are checked separately. A semitone beyond the range and small excursions in a phrase are allowed. Verify chromatic passages, octave choices and intentional lyric skips against the page even with a clean result.
