# Randomized edit testing

Run from the checkout with the same reference directory as `tools/compare.sh`.
The runner edits in memory, saves selections in temporary directories and
writes reports under `out/edittest`.
It never saves over a seed.

```sh
tools/edittest.sh --regress
tools/edittest.sh --regress --midi
tools/edittest.sh --imports
tools/edittest.sh --imports gp gpx mei
tools/edittest.sh --properties
tools/edittest.sh --properties --extra
tools/edittest.sh --properties path/to/score.mscz
tools/edittest.sh --seconds 120 42 100
tools/edittest.sh --about selection 7 8 path/to/score.mscz
blood run edittest.main -- 42 3 --about trim path/to/score.mscx
blood run edittest.main -- --replay tools/edittest/regress/trim.edit path/to/score.mscx
blood run edittest.main -- --from-part 42 100 path/to/score.mscx
tools/edittest-compare.sh tools/edittest/regress/trim.edit path/to/score.mscx
```

`--from-part SEED COUNT SCORE...` makes the same random edit once in a part of the first instrument and once in the
whole score, and reports where the two don't leave the same music. With a script in place of the seed and count it
replays one edit. A path after the score writes the two complete projects to `PATH-part.mscz` and `PATH-score.mscz`.
Each archive is verified before publication. Exit 2 reports an output error, including either path naming the seed.

The shell runner samples up to 128 files per corpus from vtest, import and
export test data, and the edited MuseScore saves. Pass explicit score paths
in a fixed order to repeat a sample across machines. Use `EDITTEST_DRIVER` to
reuse an existing build. The default timeout is 30 seconds without progress.
Exit 0 means the batch finished without findings, 1 means a finding, 2 means
a bad invocation or no usable inputs, and 124 means the batch ran out of time.
The watchdog is in the shell runner. A direct Blood invocation has no watchdog.

Themes are `trim`, `measures`, `parts`, `paste`, `tuplets`, `grace`, `repeats`,
`selection`, `mmrest`, `voices`, `swaps`, `bends`, `ties`, `delete-notes`, `explode`, `realtime`, `tempo`, `transpose`, `pitch`, `drums`, `save`, `lyrics`, `corrections`, `legacy`, `hairpin`, `onset`, `cross-staff` and `degrees`. The first step and every other
step use the requested theme. Use the report's command to replay a finding.
Prefix it with `EDITTEST_DETAILS=1` to see each new difference at the
failing step, including duplicate counts, link numbers and both ends of lines.
A report says whether a fresh read of the saved reproducer gave the same
failure. Reduction tries shorter subsequences and removes blocks of measures
with a bounded number of probes. On crashes the watchdog keeps the original
as `crash.*`, replays the trace and tries shorter sequences ending with the
same command. It then requests up to 24 block cuts from the same reducer,
one per process. Only a fresh replay reaching the same step and exit code
can replace the reported score with `reduced.mscx`. Timeouts keep the trace
and are replayed only within the remaining batch budget.

`ties` toggles the same note twice. It samples repeat and jump boundaries,
rests long enough for a continuation, and existing ties or matching notes.
It also tries the edit with a part or a linked staff. Each toggle checks
the written connection and the incoming ties at playback destinations.
A continuation into a rest must account for all the remaining silence.
Removing that tie leaves the new note in place.

`delete-notes` visits the first head of every first, second, third, fourth
or fifth chord on track zero. It also tries a linked staff and a part.
The checker follows each selected note by its link and checks the result
before selecting the next head. A surviving unison keeps its own marks.
The last head leaves a rest of the same duration in the same tuplet.

`parts` also links a standard staff, creates its part, gives the pair a bass
clef and switches one staff to tablature across a treble-clef edit. Staff
presets are local even where notes are shared. The driver checks the type
timeline, default clef and both written and concert clefs in the master and
every part, including those hidden while a staff shows frets. A treble or
bass clef can follow the link only onto another standard staff.

On a score with existing parts, `parts` also looks for local notes and
marks such as a player's own fingering or a written rest. It can hide a neighbouring voice
and check the surviving music on its new tracks, or hide and show the
marked voice itself. Each step checks undo, redo and MSCZ reopen.

`case proof-local-voice 0 0 1` targets the second source voice on the
first staff of the first part. A refusal must leave the score, track map
and history intact. If the hide succeeds, showing the voice must restore
the original notes, marks and link groups. Use `case proof-voice 0 0 0`
on a fully shared first voice to require both changes to succeed.
Both probes compare the live reveal with showing the same voice from
a hidden MSCZ after one and two saves. Each reveal has its own undo and
redo checks. In `voice-padding.mscx`, the lower voice starts empty, has
a half-bar gap in bar two and a part-only written rest in bar three.

Use the differential script on a sequence of headless actions with cached
unedited MSCX baselines. It reuses `compare-edits.sh` and its extension and
allows at most one batched MuseScore launch. Undo, redo, clipboard, slur
actions and driver-only commands need the in-process runner.

With `--about bends`, the runner adds bends, dives, dips and scoops to
one head, successive notes or a selected bar, sometimes after creating
a part. The checker follows both ends on linked staves and in parts.
A new grace note or a note in place of a rest must belong to a new line.
Use `case chord-action 4 1/4 pre-bend` to target the top note on track
four a quarter into the score.

With `--about tuplets`, the runner can divide the destination of a tie,
then divide it again across linked staves. The source keeps its outgoing
tie unless the edit divides that chord too. With `--about voices`, the
runner can dot the chord before either end of a slur and check the
remaining attack in the score and its part. For focused runs use
`tools/edittest/regress/anchor-tie.mscx` and `anchor-slur.mscx`.
A `chord-action` step names a track, a whole-note fraction from the
start of the score and an action. Insert `range` before the action to
select the duration of that chord across all staves.

`--about swaps` tries input-mode moves in both directions, sometimes
adding a linked staff or part first. `case chord-action 0 1/4 move-left`
swaps the chord a quarter into the score with its left neighbour, if
allowed. The check projects notes, graces and words onto the other beat,
keeps segment marks in place and follows both ends of ties and lines.
A refused swap must leave the score unchanged. With `each-note-action`,
each key press is checked against the order just before that press.

`--imports` checks the first native save of every foreign fixture under
`src/src/importexport`. Pass extensions or individual paths to narrow the
run. It reports unreadable inputs separately. Each accepted import must
have valid measures, pass the verified MSCZ writer and reopen with the
same bars, tuplets, voices, written durations and sounding beats, down to
the pitches and order of grace notes. The import inventory also keeps
both anchors of each full tie. Every native reopen checks that the two
notes point back to that tie and agree in pitch and drum instrument,
including in closed parts. The supplemental drum score alternates a
pedal hi-hat between chords with a tied snare and floor tom, so pitch
order and staff order disagree on just one side. The staff swing map must also match,
including every change of unit, ratio and return to straight time. Nightly
builds a Guitar Pro archive with all six feels even when none of the input
fixtures uses one. Each rest keeps its printed or hidden state at its
original time and length on the same staff and voice. Only unwritten
gap rests in secondary voices are ignored. Input diagnostics go to stderr. Nightly also checks
that unsupported MEI accidentals which became naturals report the source
position and changed value and cannot enter a silent agent edit.

The MusicXML regression test also runs the CLI's ordinary verified
`.mscx` conversion on all MusicXML inputs in MuseScore's import tests.
Only `testBackupRoundingError.xml` and `testTuplets8_ref.xml` may be
refused at verification for malformed bars. They still have to import.
Without fixtures it runs a two-part control with a rest before the first
divisions. To reproduce the full check:

```sh
EDIT_TEST_DATA="$REFERENCE/src/src/engraving/tests" BLOOD_NO_VERDICT_CACHE=1 \
  blood test --frozen app/edittest/musicxml_tests.blood --show-output
```

The nightly writes tests generate 96 more MIDI inputs: one to twelve
independent lines on one channel, two to nine subdivisions, four meters,
loose timing and a sustained chord entering on another line's tuplet.
A leap must move the clef inside the septuplet at exactly 1/7. Each bar
must fill its meter before and after a verified MSCZ save. Repeat with
`blood test --frozen app/edittest/imports.blood -k 'loose overlapping'`.

The full sweep also runs `tools/edittest.sh --imports --extra`: small
supplemental scores for marks the upstream fixtures don't exercise, plus
numbered, ABC and BloodScore text inputs. These are required reads. This
batch enables MusicXML text inference and MIDI swing recognition. To keep
a generated input, for example the Power Tab palm mute, run
`uv run python -c 'from tools.edittest.foreign import EXTRA, Path; Path("out/mute.ptb").write_bytes(EXTRA["mute.ptb"]())'`.

`PLAYED` checks the timed SoundFont events of ten MusicXML inputs before
and after the first native save. Both slashed and unslashed graces precede
quarters, with late divisions like Logic and tiny durations like Noteflight.
Every pitch must sound once for at least 20 ms. Compare neighbouring
quarters with quarters and graces with graces: velocity gain squared times
duration must agree within a factor of two (about 3 dB), independently of
the installed sound bank.

`ALTERATIONS` compares the signs on 64 engraved noteheads with MuseScore
4.7.8's SVG. Alternate each quarter-tone alteration of C with sharp,
flat, explicit zero or omitted alter. No note specifies an accidental.
Both quarter tones in each bar must show their signs, even when the
intervening ordinary sign exists only in layout.

`NAVIGATION` gives each bar a distinct pitch. Two identical segnos and
two identical codas share the names A and B. Change only the named
destinations, or toggle Da Capo under the same printed words. Compare
the expanded bars and every exported MIDI attack with the intended
route on import and after MSCZ reopen. Test both directions and barline
signs with text inference on and off. For hidden D.C. and D.S. returns,
export MusicXML and reread it with both inference settings. Check that
each return stays hidden and plays the plain repeat, stops at Fine or
continues at the named coda. Repeat the checks after MSCZ reopen.

`PROGRAMS` checks the first program on the channel that plays the note
on import and after native and MusicXML saves. Run the import probes with
`blood run --frozen edittest.main -- --check-imports --extra`.

`KINDS` lists live, non-generated elements before the first save. Normal
bar lines can be implicit. A triplet feel must come back as system text
with the same swing map. `COVERAGE` counts distinct kinds by reader, not
by file extension. `UNVERIFIED` means the only inputs with that kind failed
verification. `MISSING` means no input produced an expected kind; this
fails the full sweep even if every save matched. A focused run only
reports the kinds seen. Add new kinds to `tools/edittest/foreign.py`
with a fixture. The runner tests check direct `.create(.Kind, …)` calls;
for shared constructors and data-driven choices, update the list by hand.

`--properties` reads every native fixture in `src/vtest/scores` and
`src/src`, or just the supplied files. It saves the master as native MSCX,
reopens it and requires a byte-identical second export, including IDs and
item order. It also compares the first read with the first ordinary MSCZ
save and reopen, including closed parts. The
editor save path assigns IDs to older items, so coincident objects can
be reordered without trading settings. The nightly publication tests also
edit the frame of a part with and without a staff. A successful save must
keep its words, attached image and image bytes. A refusal must leave an
existing project untouched and must not create a new destination.

Items without IDs are matched
by parent, kind, track, beat and occurrence. The check visits both the
reader's property lists and the fields the score model stores directly.
`COVERAGE` lists the distinct properties actually checked by kind.

`probe` identifies a separate synthetic input. Once per kind with an
item ID, the runner inserts XML overrides for common appearance settings,
the kind's styles and the vertical alignment switches of chord symbols
and fret diagrams. Only values actually read enter the comparison. Run
the source file alone to probe all its kinds again. A difference reports
the score index, kind, property, track, time and first pair of values.
`styled` marks a stored value supplied by the style. It is counted and
reported separately so a style migration cannot mask a lost override
of the same property. These are leads for review, not automatic bug
reports. No files are written to the source directory.

The full run ends with isolated probes (`--properties --extra` for just
these). Each varies one XML tag against a control, checks that the reader
accepted the intended nondefault value, then compares both that value
and the drawing across the first native save. `editor` checks the editor
archive; `verified` reopens the files actually written to temporary MSCX
and MSCZ destinations, or reports a refusal. All three start from the
original model. For example, the lyric sits
across a bar line joining two staves, the repeat has a visible number,
and the harmonic mark is on TAB. `reverted drawing` means the input drew
differently but the reopened score looks exactly like the original control.
`unchanged drawing` still fails if the stored override disappeared; the
setting may matter in another layout. Dynamics compare the MIDI velocities
of eight successive attacks instead, including attacks during the ramp.
`control drift` means the control itself changed on save, so the probe
cannot attribute the output difference to the override alone.

`HEADS` in `--properties --extra` gives two flute players independent
notehead types on different notes of the same chord. Run an octave shift
and two spelling commands from each part and from the master. Check each
note's pitch, spelling, head type, appearance setting and link to the
master after the edit, undo and redo, both live and after MSCZ reopen.
Random pitch and transpose edits also compare surviving noteheads in
every view by their live item IDs.

`CONFLICTS` puts different pitches on the same explicit link in a closed
part or on a second staff. Try an octave shift and two respellings from
each side. The command must refuse without changing the readings,
selection or history. An edit on the neighbouring note must still work
and remain available to redo after the refusal.

Run `blood test --frozen --dev app/edittest` to include the engraving
checks. They compare painted glissando caps with the staff strokes
and measure every stroke of a tremolo after moving either end. The
credit tests compare last baselines after editing a name, then resize
frames across their natural height. The frame tests compare rectangular
and circular outlines around two and three rows of text or chords.
The verse tests measure both number and word columns in painted text,
including quotes, nonbreaking spaces and hidden verses.

The linked guitar tests in `app/edittest/open_strings_tests.blood`
compare the sounding open strings with standard tuning and playable
range. Raise the B string to C and check both staves against the
requested fret, displayed pitch and playback key, including when
the notation keeps the original pitch. Repeat after MSCZ reopen.
When the part has the only TAB, transpose chords whose notes compete
for one string. Check playable frets through undo and redo, both with
the part open and closed. Reopening must keep the same assignments.

In `app/edittest/fret_rest_tests.blood`, select a rest or a range
while the inactive cursor points elsewhere. Check that a fret
replaces a whole-bar rest with a quarter note and keeps the length
of an ordinary or dotted rest. Check undo, redo and MSCZ reopen.

The grace tests compare simultaneous noteheads after changing a
sharp’s automatic placement and moving one chord. The staff spacing
tests compare eight rows after lowering a note into a gap already at
its maximum, with and without a brace. Check clearance for deeper notes
and repeat the measurements after MSCZ reopen.

With `--about hairpin`, compare both MEI endpoints with the input beats
before and after export. `case proof-hairpin 31` uses a text line with
XML IDs from beat 1.5 of 4/4 to beat 4.5 of 6/8. The low five bits choose
IDs, text or wedge, a meter change, and a half-beat offset at each end.

With `--about onset`, check MusicXML notes after a backup against the
expected pitches, voices and durations on import and after verified MSCX
and MSCZ saves. `case proof-onset 0` adds G4 to the second half note.
Add 1 to 3 to change voice, 4 for the first half note or 8 for an
explicit chord.

Run `tools/edittest.sh --about chord-pair 0 8 tools/edittest/regress/linear.mscx`
to compare an early 4.60 chord with the same symbol in `harmonyInfo`.
Vary the diagram, slash bass and added degree. Check both beats against
the intended chord on import and after MSCX and MSCZ reopen. Compare the
two MusicXML harmony elements at each step.

Run `--about suffix 0 8` on a seed score to compare the start of MI
and MA after a single or double sharp or flat. The gap starts at the
end of the sign's advance. Even cases use Standard, odd cases Jazz.
Check both pairs again after MSCZ reopen.

Run `--about sign-font 0 8` to check the sharp in C#7, both flats in
Ebm7/Bb and the diminished and half-diminished signs in Go7 and C07.
Each pair uses Standard and Jazz with the same musical text setting.
Check the laid-out font against both character codes in the requested
face before and after MSCZ reopen. Jazz specifies MuseJazz Text in its
chord list. Standard uses the score's musical text setting and should
fall back only if neither code has a glyph there.

Run `--about offsets 0 20` to move either a note or its chord
vertically. For each of five accidentals in both directions, check the
sign follows the head and keeps its original horizontal clearance
before and after reopening. Odd cases move the individual note.

Run `--about heads 0 12` to set each pitch-name and solfège scheme
on a staff and then on individual notes in a separate run. Respell
two notes with double signs and inspect the foreground glyph and
white backing on each beat through undo, redo and native reopen.
Cases 0 and 1 use fixed do, which keeps names on the respelled notes.

Run `tools/edittest.sh --about desks 0 6 tools/edittest/regress/linear.mscx`
to change the words, font or both in the first of three parts for the
same instrument. The second has its own marking. Close either the
second or third part and check the score and all three parts before
and after the edit, undo, redo and each MSCZ reopen.

Run `tools/edittest.sh --about strings 0 16 tools/edittest/regress/linear.mscx`
to move a TAB note down a string. Each group of 16 cases covers both
beats, tied and untied, with the destination occupied at either beat,
neither or both. The generated bar is saved with each failure.
`case proof-strings 10` selects the start of a tie blocked at its end.
The check reads the actual pitches, strings, frets and tie after the
move, undo, redo and each MSCZ reopen.

With `--about tab-columns 0 2` the same two quarter notes appear on
standard notation and linked Common TAB. Exchange voices and flip stems
from each staff. Check that both stems and both frets keep a common
horizontal center live and on reopening.

Run `--about sticking 0 6` to compare R and L on ordinary snare,
rim shot and ping shot heads. Each case measures the letter from its
own notehead center before and after flipping stems and reopening.

With `--about cross-staff`, both staves play triplets under one slur.
The low six bits choose staff order, starting staff, bracket, number,
tuplet placement and slur direction. Compare with the explicit MusicXML
attributes on import and after an MSCZ save.

## Interpreting findings

The inventory describes musical content and links. It intentionally ignores
generated layout items and display copies of multimeasure rests. The driver
compares undo and redo with deterministic project snapshots and separately
checks archive readback. It compares linked notes in concert pitch and
checks both anchors of ties, slurs, glissandos, bends and note lines,
including each anchor's grace position and, on reopen, its position
among heads of the same pitch. Drum lines and fixed positions can change
the order of different pitches in a chord. Each TAB head keeps its string
and fret on reopen, even if it has no other TAB copy. A tie with both
notes mapped into a part must connect them in both directions, live and
on reopen. Note lines must also keep their endpoint placement.
Track permissions follow linked staves and the voice mapping of
each part. Voice exchanges must move each master attack to its destination.
Changes to voice assignment keep each dynamic and expression on the
first voice of its staff and preserve both ends of each hairpin. The
checker follows linked marks into parts and checks effective velocities
even when a save makes the default explicit. On archive readback, the
checker compares the extent of implicit secondary-voice gaps. MSCX
omits their link numbers. Links to written rests still count.

Linked note groups can acquire implicit parenthesis sides on reopen. The
checker predicts them only for matching chord and note links. Removing
just the reader-created sides must recover the original XML bytes; the
archive inventory must match the prediction and the next save must be stable.

On the first ordinary MSCZ reopen and after each edit, the driver compares
the effective beginning, continuation and ending text of each line in the
master and its parts, including hidden lines and styled words. It also
compares the start and end offsets on each modified segment of text
lines, trills and vibrato lines. A start pinned to zero must stay distinct
from a start that follows the style. A change fails immediately, even
if diagnostic XML already differs on the seed.

A new XML difference fails the sequence even if every later step passes.
The runner continues after that difference to check for lost content.

The default is report-only. Inspect the original and reduced scripts before
classifying an unexpected change. A legitimate notation rewrite or a
difference already present in an older seed can affect the verdict.

## Grace notes, repeats and breaths

The `grace` theme includes `case proof-merge N`. Cases 0 through 17 combine
two to four voices with one to three grace chords before or after the beat.
The script checks the pitches in playing order on the merged staff after
save and again after undo and redo. The single-staff Implode contract also
checks each note by tick and grace position and compares both ends of ties
and slurs. Two voices can share a lyric only when its text, verse, side,
syllabic state and extension match. The tests in `app/edittest/implode_tests.blood`
try both voice orders and select either half of the bar or the entire bar.
They check the final chord of each extension, ties and effective note lengths
again after MSCZ reopen.

The `proof-attack PITCH COUNT` command counts MIDI attacks of one
pitch after reopening. Use it on an isolated tied pair to catch a second
attack. If one staff repeats a measure where another has notes, Implode
must leave the entire inventory unchanged.

Paste compares the copied slurs whose endpoints lie inside the source.
A breath follows the note to its left. The one at the paste start stays,
and the one at the far edge belongs to the replaced passage.
`case proof-leading TRACK written` and `case proof-leading TRACK gap` check
the first quarter rest and the next attack in `leading-rest.mscx`.

## MusicXML marks and import checks

Run `tools/edittest.sh --marks --seed 33 --count 20` to replay the nightly
MusicXML check. Fixed cases include changes after bar lines, repeated
headers and final clefs on up to three staves. They also cover figures
on time anchors in 4.50 and 4.70 files and a grace before a single
figure or either end of a split line. Three stacks mix styled text,
struck digits and combining strokes. Explicit native rows specify the
expected order, digits and modifiers independently of the rich text.
The destination checks insert an unreadable row between two digits
and require both MusicXML and MXL to refuse without replacing the file.

The seeded cases move either
voice under held notes and add graces at random attacks. The first
figure starts before the bar line and must end exactly where the
next figure begins. The filename
records the seed and index. Use `--count 0` for just the fixed cases.
One Studio batch reads all exports. The driver compares
each native source with both the MusicXML opened in BloodScore and
the MSCX saved by Studio. Every occurrence counts, including duplicate
figures with the same staff, onset, length and text. A complete chain
of start, continuation and stop fragments counts as one figure when
the fragments meet exactly on the same staff. A failure in
either reader fails the stage. To compare an individual pair, use
`blood run edittest.main -- --check-marks SOURCE REOPENED`.

The same batch imports 53 files directly in both programs. MIDI programs
116, 117, 119 and 120–128 on a channel other than 10 alternate semitones
against a piano scale, with and without a key event. Two channel 10 controls
vary the drum track's own key. The check compares written key signatures
on both staves, including absent signs. For percussion programs with
no supplied key, BloodScore must give both staves the piano's D major.
Studio 4.7.8 counts the drum steps and gives both A-flat major.
MusicXML credits vary the role,
size, bold and italic settings for “Music by” and “Arranged by”, with an
initial instead of a first name as a control. Compare the text style and
inline formatting in MSCX. The seed determines channels, keys and sizes.

Nightly runs include the MSCZ and MusicXML files from the Studio
typing test in this batch. The test types every name of each generated
chord list, including collisions, slash chords, polychords and a duplicate
of an imported symbol. It compares both files with the live symbols.
The reference batch reopens each file and saves an MSCZ. The comparison
keeps the staff, onset, root, bass, kind, degrees and voicing of each
layer in order. To replay this part with the other marks, run

```sh
(
    set -e
    EDITTEST_CHORDS="$(mktemp -d)"
    export EDITTEST_CHORDS
    trap 'rm -rf "$EDITTEST_CHORDS"' EXIT
    BLOOD_NO_VERDICT_CACHE=1 blood test --frozen app/studio/edittest_tests.blood -k 'typed aliases'
    tools/edittest.sh --marks --seed 33 --count 20
)
```

## Older scores

The `legacy` theme generates MuseScore 3.02 scores with an ornament written
as an articulation and staff text split across style runs. Each
`case proof-legacy N` checks symbol, visibility, offset, automatic placement
and the exact spaces between words immediately after import and again
after verified MSCX and MSCZ saves. The same theme generates 1.14 signature lists with a change
after one to three bars. `case proof-old-meter N` checks the meter and
duration of every bar with and without a sign on the first staff. It
checks both first saves independently of any existing XML differences.
The report includes the original generated input.

## Multimeasure rests

After each step the driver runs Studio’s multimeasure rest audit on the
editor and the reopened MSCZ, including used parts. It compares each
displayed mark with its linked original and reports new differences
relative to the seed. The `mmrest` theme sometimes expands the rests,
edits a measure and collapses the rests again. Each toggle must actually
change the setting. `case mmrest-text 4` edits a rehearsal mark in bar 4.
Without the bar number, it edits the first mark shown on a multimeasure rest.
`case mmrest-action 0 toggle-visible` selects the displayed copy of the
first written mark with a copy. The theme varies the index, checks the
visibility of both marks and compares the written marks after MSCZ
reopen. The sequence then undoes, redoes and expands the rests.

## Lyric corrections and numbered input

`case proof-word * 1` puts a printed asterisk beside a skipped attack in
verse one, exports that verse and corrects one other word through
`--set-lyrics` in a temporary MSCZ. Only the thumbnail is omitted. The
reopened score must have the new word at the intended beat and preserve
everything else in the original inventory. The generator covers both
verses and printed `*`, `_`, `-`, `~` and `|`.

`case proof-degree -1 major 4 sharp` chooses degree four in F major and
enters a quarter note by duration. The reopened pitch and spelling must
agree for a sharp before or after the digit, and two toggles must restore
the unaltered degree. The generator covers every degree in all major and
minor key signatures with sharps and flats.

Run `tools/edittest.sh --lyric-corpus --seconds 3600 42` to try one
seeded word correction in each distinct native score with lyrics from
vtest, test fixtures, cached edited scores and the large corpus. The
`corrections` theme cycles through explicit inputs in order. The seed
selects a lyric within each score. The driver edits a temporary MSCZ
through the lyric command. After reopening it checks the corrected text,
including linked copies, and compares every other lyric property in the
inventory. This includes joins across alternate endings and extender
lengths even on the corrected note. A safe refusal leaves the original
bytes intact. Add `required` to demand success, as in
`case proof-correction 0 required`.

## Save verification

The `save` theme injects an overfull voice into a single measure.
`case proof-save 0 1` tests a fault in voice 0 against another in voice 1
(voices are zero-based). In MSCX and MSCZ, a new fault must leave a new
path absent and a healthy destination unchanged. A fault in a different
voice in the source or destination must never excuse the new one. A
forced resave that keeps exactly the same fault must succeed. All files
are created under a disposable directory.

## Tempo at a fermata

`case proof-fermata MODE BPM` generates a one-bar MusicXML import inside
the session. The beat before the fermata runs at twice the requested BPM.
The next attack after the hold must resume at the requested BPM. The
temporary playback speed on the held beat is excluded from both checks.

`direct` puts the change at beat three. `duplicate` repeats it in a second
part. Both must open for editing. `offset` places both directions before
the first note and offsets the change to beat three. If import drops this
change, check must warn and edit must refuse. Every accepted edit input
is saved to MSCZ and reopened before comparing tempos. The `tempo` theme
chooses one of these probes and its rate from the seed. The reduced
report includes the generated MusicXML for direct CLI testing.

## Transposing imports

`--about pitch` edits the loaded score. It transposes by one semitone
or one scale step with alterations, in both directions. It selects the
whole score, a staff, a beat range or individual notes, sometimes after
adding a part. The check predicts sounding pitch and both spellings from
the old key, follows note links and both endpoints of lines, and protects
words, timing and explicit cautionary signs. Automatic signs can change
beyond the selection until the barline or the next written key.
A range moves each tie chain once. For `each-note-action` the checker
keeps the original note IDs and checks each shortcut in sequence, so
visiting two notes in one chain moves that chain twice.

A different voice or a cross-staff note can need a new automatic sign
when an edit changes the key or an earlier note. For every action, the
tester records the effective sign on each visible head before the edit.
It checks any unexpected automatic signs against the same heads afterwards.
Both drawings must agree with the stored signs, with one exception.
A linked standard staff can already show a flat its TAB source never
stored. The edit can store that sign once if the same head still shows
it. Losing a stored sign still fails, even when layout supplies it.
Linked, custom and microtonal signs stay protected.

`case proof-transpose FORMAT WIND FIFTHS` builds a one-bar import. Use
`mid` or `musicxml` with `trumpet`, `clarinet`, `horn` or `sax`. The
`transpose` theme weights written C twice as often as either of two
printed signatures. For example, `case proof-transpose mid trumpet 0`
gives the trumpet its own key event and a single sounding A flat. The
player should see B flat. Longer probes include repeated notes and
a cancellation.

The driver saves the import to both loose MSCX and an MSCZ project
through the verified writer, omitting the archive thumbnail. It reopens
each published file and compares the written key, pitch, spelling and
visible accidental at each attack against the original import. The
report includes the generated MIDI or MusicXML for direct CLI testing.

With `mscx` and zero fifths the probe uses MuseScore 2.00 spellings
for a B-flat instrument. Clarinet and trumpet should round-trip. Horn
and alto sax have different transpositions, so the probe expects a
warning before export and checks that the original pitches survive.

`case proof-transpose mscx change VOICE VARIANT` switches a 2.06 score
from clarinet to alto saxophone on beat three. Use voice 0 through 3.
With `note` or `grace`, only that note keeps its clarinet spelling.
The check requires a transposition fault at that beat in that voice.
With `valid`, the driver checks the written pitches, instrument IDs and
transpose intervals in MusicXML and all three sounding attacks in MIDI.
It also reopens MusicXML for voice 0. When that voice rests at the change,
both readers use the rest's empty instrument ID before they reach the
secondary voice. They currently reopen the saxophone seven semitones high.

## Playback across repeat passes

Add `--midi` to an edit or regression batch to compare the live master
with MuseScore 4.7.8 playing its ordinary MSCZ save. Nightly edit and
regression batches include this check. Every history step, including
undo and redo, qualifies if either side has a tie, grace or repeat.
The runner stages temporary files and sends all projects to MuseScore
in one process after the edit loop. The edit budget covers staging.
The reference batch has its own 120 second timeout.

The comparison uses the unrolled tick and pitch of each note-on.
Simultaneous duplicates count separately. Channels and note releases
are ignored. Match the failing filename to the `MIDI` line for the
command and step, then replay the same seed or regression with `--midi`.
Playback differences are reported locally.

## Hymn playback order

`tools/edittest.sh --check-hymns` compares the default `slides`, `words`
and `sheet` presentations with unrolled MIDI. One distinct pitch and lyric
identify each bar. For numbered slides the checker reads the printed
instructions beside those lyrics and plays the route they describe. It
varies the segno, Fine and To Coda positions with both D.C. and D.S.
An explicit refusal is safe. A silent straight-through presentation is
reported even if the default is documented as printed order. This is a
nightly diagnostic, not a release gate. The separate Blood test checks
straight-through controls and the explicit `--order 'R 1 R'` for an
opening refrain.

## Drum fills

`case proof-drums 49 480 81` plays a hi-hat, a tom and a crash on
channel 10. Use 42 instead of 49 to end on the hi-hat again. The other
numbers are the MIDI division (480, 960 or 1440 ticks per quarter) and
first velocity (1 through 114). The `drums` theme varies all three.

The driver imports the generated MIDI and uses the same verified saves
as the transposition check. After reopening each file it exports MIDI
and checks all three attacks against MuseScore's timing of 240, 280 and
320 ticks at 480 ticks per quarter. Pitch, channel and velocity must
also match. A reduced failure retains the original MIDI input.

## Selection scripts

`case selection-save FIRST LAST [STAFF END [VOICE [required [TAB]]]]` selects
whole measures, including a displayed multimeasure rest at either edge.
Measure numbers start at one. Staff and voice numbers start at zero.
Both ends are inclusive. Use `-` for the last measure, the last staff or
all voices. Tab zero is the full score. Higher numbers follow excerpt
order, starting at one. Omit the tab to save from the master. For example, `case selection-save 1 - 1 1 - required` saves
the second staff alone and requires a successful reopen. Use `required`
on cases known to work in MuseScore. Ordinary refusals are logged, and a
refused whole-length staff cut is reported if a separate in-memory write
reopens with matching playback. That finding needs manual confirmation.

Use `case selection-save 1 3 0 - - required 1` for the first three measures
of the first part. Use `-` in place of `required` for a cut that may be
refused. The driver writes an MSCZ through the same verified file operation
as Studio and checks playback from the file reopened at the destination.
A refusal must leave the destination absent.

The selection theme tries measure repeats with and without the original
bars, the final bar of a group and the voice carrying the sign. Even
when all the repeated bars are silent, each saved bar must still belong
to the same group and refer to the same source.

For capos the driver also selects one linked staff at a time, starting
in the bar of a change and in the following bar. It checks the fret,
transposition mode and set of free strings at entry and at every change
in either score, even through rests.

Before reopening a cut, the driver counts forward and backward
connectors for each line type in the score XML. BloodScore can recover
a missing end that makes MuseScore drop the entire line.

The written notes must keep their voice, beat, duration, grace position
and both spellings. A voice swap can leave the playback unchanged.

The comparison follows the playing member of each selected link group.
It compares sustain intervals by part, instrument lane and sound layer.
A held pedal starts again at the left edge of a cut and lifts at the
right edge. Dropping an earlier part can renumber the MIDI channels.

The SoundFont check follows the expression controller (CC11) on each
sounding lane. When several voices set a level on the same tick, the
last value reaches the instrument. A silent voice can therefore change
the volume of every remaining note. The check includes the level at
entry and changes during held notes. Reports name the stream that
changed, SMF for the exported MIDI or SoundFont for the synth.

The exponential hairpin in `exponent.mscx` has an opening attack the
writer cannot reproduce in both streams. Its cut may refuse safely.
In `quiet-entry.mscx` the opening rest leaves the later attacks
representable. Saving that cut must succeed.

The selection theme samples cuts starting on a meter change or just
after a local time signature. On every staff, even in silent bars, it
checks written and concert keys, mode, custom signs, meter, stretch,
beam groups and meter text. The local 3/4 and 3/2 cases require a
successful save with each voice selected alone.

The selection theme also samples both sides of a barline crossed by
a pedal, hairpin or octave line. Other scripts keep a secondary voice
that has notes while omitting the voice that usually carries these marks.


Use `blood run edittest.main -- --check-cut SCORE SAVED FIRST LAST [STAFF END [VOICE]]`
to compare an existing cut from another build with its source. The numbers
and `-` follow the selection script conventions. This reads both files
without editing them or asking the current writer to make another cut.
For example, to check the second voice of the fifth bar on the first staff,
run `blood run edittest.main -- --check-cut full.mscz part.mscz 5 5 0 0 1`.


## Filing verified failures

Runs are report-only by default. Use `--file` only for a corpus cleared for
public issue reporting. The issue helper receives the source score name,
the reduced edit script, the failing check and a replay command. The
runner keeps the score, script and issue body under `out/edittest/filed`
even if the helper refuses a submission. Copy the reduced files into the
checkout root to run the command in the issue.

Set `EDITTEST_ISSUE` to the issue helper executable for a custom installation.
It receives `--section`, `--title`, `--labels`, `--key` and `--body-file`.
Keys such as `kind:linked-lyrics-lost/edittest-…` group related effects
across commands. The suffix identifies the action, check and reduced score
across seeds and runs. Local replay IDs use the same suffix as before.

Unverified failures, plain refusals and XML drift stay in the batch output
for manual review. A crash must repeat on replay with the same exit status
before filing. Test this flow with an isolated local recorder using
`python3 -IB tools/edittest/test_batch.py`.

## Layout batches

`tools/edittest.sh --layout --seconds 120` samples both layout generators
with a fresh seed. The generators require Python 3.12 or later (set `PYTHON` if needed). For a fixed seed and 20 scores per generator use
`tools/edittest.sh --layout 42 20`. The layout mode uses the existing
`BSCORE` binary or builds it if absent. Use a current build for comparisons.

The runner draws both corpora together and compares absolute primitives at
the same tolerance as the generators. A second batch tries smaller scores
and checks that the first difference survives. It groups by the drawing
object and primitive, using the SMuFL glyph when only the page is named.
For unlabeled lines and paths the owner is an estimate. Recheck with
`tools/edittest.sh --layout-replay SCORE`. Layout findings use the same
opt-in issue helper. The key includes the drawing difference and score.

Each layout run also draws 18 one-bar SVGs in a separate batch. A shared
beam covers two to four chords, with one to three tremolo strokes between
two neighbours. Either member can move to the other staff. The seed picks
their pitches and where they sit in the beam. Studio sometimes omits the
strokes or draws them at their previous positions. Only the paths named
`TremoloTwoChord` are excluded. The beam, stems, staff positions and every
other byte must match. `--layout-replay` recognizes these generated scores.

Run `tools/edittest.sh --bagpipes` after `tools/compare.sh mscx` on the
BWW fixtures. It uses Studio's cached conversions of testTieTriplet,
testTriplets and testDuration. Each forced save with empty tuplet bases
must refuse the file and leave a valid MSCZ and all neighbours intact.
The original BWW files and a copy with explicit eighths must save with
a thumbnail and reopen with the same notes and ties. Each process has a
five-second deadline and is stopped if sampled RSS exceeds 192 MiB.
The nightly run includes this check and needs the same cache and POSIX `ps`.

Run `tools/edittest.sh --print-checks` for 138 generated scores. Two
batches render the input and its MSCZ save. This is an opt-in diagnostic
that exits nonzero for any failure, including existing engraving issues.

* Verse colours identify the four baselines independently of paint order.
  Check adjacent verses and the clearance across a bar line. Compare both
  sides of elisions and measure the hyphen gaps through the height of the
  actual stroke. A gap more than twice its neighbour flags uneven spacing.
  The four Han characters need distinct outlines as well as correct text
  on reopening.
* Check that a hidden expression leaves its dynamic at the same height
  as removing it. Scan through the forte crossbar in Bravura and Leland
  to find breaks between letters, including inside a single SVG path.
* Use the printed staff lines to locate measure numbers, multimeasure
  rest counts, instrument names and the ends of transformed braces.
  Change the visible staves within the bar and across system breaks.
  Check every brace against the page even at zero margin.

Run `tools/edittest.sh --brass` to check 84 plops and scoops against
flats on the same beat. The line belongs to C5. The flat moves by
staff steps out to an octave on the same chord or in the other voice.
The checker follows both edges of the straight or curved stroke,
including its square caps, against the flat's SVG outline before and
after MSCZ reopen. It approximates each cubic with 32 straight segments.
The case name gives the direction, shape, voice carrying the line
(`same` for a single chord) and number of steps.

Run `tools/edittest.sh --manual-beams flipped.mscz test.mscz` on the two
marked examples from MuseScore issue 33708. The first marks stems in
red, the second marks the flats that follow rising beams. Supply the
original archives. The runner makes temporary copies with the locks
intact, released, replaced by line breaks or replaced by no-breaks.
For each it also resets beam heights in a control. One reference batch
renders all variants. The checker compares bar lines on every page
both before and after a native save and reopen. It separately checks
that marked stems meet a beam and marked flats clear beams and stems,
even when the reference drawing has the same problem. It approximates
each cubic in a flat with 32 straight segments.

## Targeting a cue note

The grace theme also selects individual trill cues. `case delete-cue 0 required`
targets the first small note on an ornament or trill line. The score must
stay unchanged and the selection must return to the principal note. Omit
`required` to allow a previous step to have removed the target.

## Editing through a part

`case proof-filler N` hides the first voice of a generated flute part.
The low two bits choose a missing beat in voice two, whose promoted
rest starts or ends a slur. Add 4 to move an existing endpoint rather
than drawing a new slur, and 8 to remove the gap from the master first.
The part and master must each contain one linked slur at the requested
anchors, including after undo, redo and MSCZ reopen. The parts theme
samples all 16 combinations.

`case add-excerpt 1` adds a part for the second instrument. The default is
the first. `case part-staccato 4 1` adds staccato in the last excerpt at
the beginning of measure 1, on the voice corresponding to master track 4.
The parts theme looks for chords without an articulation. Each mapped
voice must gain one mark and all copies must share a new link.

The `plain-repeat.edit` case uses `case proof-plain-repeat` to replace
the opening repeat of the second measure with a normal barline. Undo
restores the repeat. After redo and MSCZ reopen the measure must still
end with its original double barline.

`case proof-plain-repeat end-repeat start` generates a system break
with a backward repeat on the first system and a forward repeat on the
second. The last argument selects the opening (`start`) or closing
(`end`) line. The first argument names the closing line in MSCX.
Each phase checks the engraved strokes and repeat flags on both systems
before and after reopening an MSCZ.

## Checking rendered results

These regression instructions use the freshly reopened MSCZ from the archive
check. The expectations live in the script so a mistake during import
cannot also change the expected result.

* `case proof-braille >/l%%#d4` checks that the treble clef, two sharps and
  common meter survive a line break in Braille export.
  The cases in `app/edittest/braille_tests.blood` compare the BRF music
  lines and individual panel cells with the expected signs, live and
  after MSCZ reopen. Vary one finger, picking letter, string number,
  ornament interval, harmonic, syllable or chord symbol. Move the end
  of a trill or pedal into the next bar and read each bar separately.
* `case proof-lyrics Day by day now` sets verse one on a single bar of
  numbered notes. Each word in the lyric chart must match the input and
  its digit, accidental and octave marks must match the engraved note.
* `case proof-dynamics 72 p 49 67 f 96` checks one simultaneous attack
  per voice in a text draft. Each group gives the pitch, voice-specific
  dynamic and expected MIDI velocity. Use distinct pitches so the attacks
  can be identified on a shared MIDI channel.

## Entering a note from a linked part

In `part-slots.mscx` the first triplet chord and its note are linked across
the two scores. Without those links, 4.x treats the matching chord as
independent and refuses to overwrite it. The last triplet member is a
note in the score and a rest in the part. `case triplet-entry 1 0` enters B from the
part at the first slot. `case triplet-entry 0 1` edits the second slot
from the master. After either edit, both reopened scores must contain
the new pitch in a complete triplet and retain the original last member.

## Holding a note through a triplet

`case realtime 1 0 triplet` enters a quarter on the last rest of an
opening eighth-note triplet and holds it for another quarter. The
reopened archive must tie the fragments continuously from 1/6 to 5/8
of a whole note after the bar starts. The attack at 5/8 is protected.
The real-time theme also looks for this position on other staves and bars.

`case realtime 1 0 split-chord 64` starts keys 60 and 64 together on
the first triplet note. Both must continue through the last triplet
eighth and end at 3/8. In `case realtime 1 0 stagger 64`, key 64
joins the held 60 at 1/4 in an ordinary bar. Check that it is absent
before that beat and that both keys end at 1/2. The generator varies
the second key. The checker follows both ends of each tie after reopening.

A numbered pedal step spends each dotted quarter in written time.
The checker uses the tuplet ratio up to the group boundary, then the
new rate. When entry ends inside a chord, it checks the remaining
fragments against the original meter. Entry from a rest across a tuplet
boundary leaves rests in the remaining time of the chord at that boundary.

## Holding drum keys

`case realtime 1 0 kit 38 0 38` advances one beat from a quarter snare
with keys 0 and 38 held. The drum kit in `pedal-drums.mscx` maps only
the second of those keys. Check for a single tied snare in either key
order and a rest with key 0 alone, both in memory and after reopening.
The first number after `kit` names the previous attack. With
`--about realtime`, the runner samples unmapped keys and mapped
first-voice pitches from the active kit. A second mapped pitch must
start on the new beat without borrowing the held note's tie.

## Direct commands and staff order

The contract tests read the command dispatcher and the actions used in
`tools/edits/cases.edit`. An unknown command fails the tests even if no
generated sequence has used it. A script line is one checked step. In a
multi-command `each-note-action`, all commands must be known and the final
command supplies the effect for the line.

The parts theme also inserts, links, moves and removes staves, moves
instruments and removes the last instrument. For example, on a score
with flute above piano, `case move-part 1 0` must carry both the piano
chords and its pedal to the top. The checker plans the new staff numbers
from the original score, including excerpts with a different instrument
order. It checks both ends of cross-staff lines. A transposition from
changing instruments may respell a note but must preserve its pitch.

## Meters, voices and range paste

Deleting bars must carry the last change of meter onto the first surviving
bar if that bar has no sign of its own. This is checked on each staff of
each score. Equal bar lengths can still have different written meters,
and an ordinary 4/4 can end a local 4/4 with a different stretch.
When deleting the opening bars, the new first bar keeps its own key
or inherits the last key in force. An implicit key becomes an explicit
sign, linked across the corresponding staves. Opening title frames stay
with the score.

For a complete typed tuplet such as `case type-action 0 0 1 1/4 t3:2 60 r 67`,
the reopened MSCZ must contain the requested pitches and rests at the
expected times in one tuplet with the requested ratio. The span comes
from the original meter and any enclosing tuplet. On a drum staff,
generated pitches come from the active kit in the requested voice.
When typing over a rest, unmapped keys leave the cursor in place
and unused slots remain rests.

The first slur anchor stays. A later one can disappear only with its
attack, including the end of a slur from the preceding bar. A fall or
scoop on the first note follows that pitch, not its replacement.
If entry cuts into a later chord, each surviving fragment must keep
its pitch, start and duration. A two-chord tremolo loses its partner
when one attack is replaced. The remaining chord must keep sounding
for its original length. A shared arpeggio moves to the next covered
chord when its upper chord is replaced.

`--about explode` selects the whole score, a single staff, several staves
or part of a bar, sometimes after creating a part. The contract expands
the selection to whole measures. It predicts each staff's note from the
original chord order, including grace notes and ties. With multiple
voices it uses the first measure of each voice and the last occupied
measure of each destination track instead. It checks lyrics, shared and
voice-specific dynamics, copied breaths and the surviving owner of a
shared arpeggio. Unrelated voices stay outside the edit.

A split needs room for the widest chord in the active score or part.
An equal pitch on an unselected staff cannot stand in for a missing
chord tone. When the score has dynamics, expressions or hairpins, check
the MIDI and SoundFont attacks on every visit outside the split, including
later notes on automatically reached staves. Inside the split compare
complete voices by tick, pitch and velocity across the affected staves.
A chord split can double notes and a cut incoming tie adds a new attack.
In those two cases use the written note and tie projection inside the split.

The voices theme moves single notes and whole chords, exchanges voices
and raises pitches across ties. A blocked move may keep a note in place.
A moved note must reach the requested voice with the same pitch, spelling,
start and duration. A merge must keep both voices' lyrics and arpeggios.
For intact chords, the checker follows each view's chord and stem
settings and the playback events of each note through the edit and
native reopen. The destination rest can carry its own lyrics.

If a voice has its own dynamic, expression or hairpin, an exchange
must preserve the velocity of each MIDI attack. Compare staff, tick,
pitch and velocity before editing, immediately after and on native
reopen. Simultaneous notes at the same pitch count separately.

For `case copy-paste FIRST LAST TARGET`, the destination spans the copied
duration. The tester compares notes, ties and words with the source
snapshot, including overlapping copies. A voice absent from the source
keeps its notes at the destination. A shorter paste must preserve the
uncovered end of a chord. A hairpin, octave line, trill or vibrato crossing
one edge of the replacement must keep the part outside it. The first
copied event in each voice determines where the replacement starts.

The `paste` and `repeats` themes also repeat a range on one or more
staves. `repeat-sel` pastes immediately after the selection, unless it
already ends at the end of the score. Other staves keep their music and
get measure rests in any new bars. Copied breaths and closing clefs must
link to their new counterparts in the parts, not to the originals.

For note lists, `case chord-action 0 1/2 outer repeat-sel` repeats the
lowest and highest notes together. Use `all` for every note, or omit the
modifier for just the top one. `case chord-action 0,1,4 1/2 all repeat-sel`
selects three simultaneous chords as one list. Each voice repeats at
its own next beat, even if another voice holds a longer note. Select
only one copy of a linked voice. `case each-note-action 2 repeat-sel`
repeats the first note of every other chord, skipping selected notes
already overwritten by an earlier repetition. These steps run outside
input mode. The `repeats` theme checks an inventory of expected
attacks per linked track: pitch, concert spelling, sounding duration,
ties across splits, destination graces and any uncovered chord tail.

When measures are deleted, the tester checks which measure owns a clef
or breath at the barline. A sign at the end of the previous measure
must survive deletion of the following measure.

When a note spans a new bar line, its fragments must sound for the
original duration. Each join requires a tie between consecutive notes
of the same pitch in the same voice. Pasting past the end extends every
part by whole bars in the final meter. The paste theme also tries this
after hiding the first or second voice in a newly created part.

On reopen, secondary voices can divide a gap differently at beats.
The tester compares the start and length of each uninterrupted gap.
Written rests and rests inside tuplets are checked individually. Splitting
an implicit gap can add a positive cursor move just before a secondary
voice closes. The tester accepts that insertion only if nothing else in
the XML changed, the reopened inventory matches and the next save is
byte-identical to the second.

## Nightly checks

Run `tools/edittest.sh --nightly` with Python 3.12 or later. This is a
report-only command for a scheduler. It runs normal verified conversions,
destination, direction and audio checks, Studio selection tests, save
and reopen tests, the Studio save audit, MusicXML marks, foreign import
and native property sweeps, the regression
list, a fresh edit sample and a layout sample in sequence. The save tests
include pedal labels after MusicXML import, native saves and an unrelated
style change. They vary empty and inferred hairpin words and hidden
harmonic marks. They move each end of a trill independently, including
fragments on either side of a system break. They also check all 64
combinations of visible keys and meters across three measures in Angka,
Jianpu and Chevé, both live and after reopening the archive. Shared
arpeggios and brackets must retain the surviving endpoint chords and
the corresponding span in the master and its part after deletion or
a triplet, undo, redo and archive reopen.

Nightly edit batches use `--local-regressions`. As soon as the driver
verifies an edit failure, even one not classified for issue filing, the runner copies its reduced
score, script and report to `out/edittest/regressions/`, independently of
the reusable seed directory. Publication is atomic and the runner checks
the saved case immediately. Identical cases share a directory; different
scripts remain separate even when they would file the same issue. Replay
these cases before the committed ones with `tools/edittest.sh --regress
--local-regressions`, as the next nightly does. A changed or incomplete
case fails the run. These files stay local: review them before moving a
shareable regression into `tools/edittest/regress/`. No issue is filed.

Single-selection bar line tests use palette and paste on each note and
rest of a mixed-duration measure, on one staff and on either of two
independent staves. The drawing must put a double stroke after the
selection or a forward repeat before it. Only edges affect the other
staff. Check the drawing and repeat flags through undo, redo and MSCZ
reopen with `blood test --frozen app/edittest/barlines.blood`.

The meter tests paste two-chord tremolos on every eighth of eight
meters, checking that both attacks keep their full sounding lengths
and that a tremolo stays only if neither chord crosses the bar and both
fit in the same measure. Undo must restore the original inventory.

The tie tests vary the visibility of each half across a system break.
They compare stored segment visibility with the visible arcs on each
system. They also join the systems or hide tied frets on tablature,
reopen the archive, restore the break or style and reopen again. All
four points of each full and partial tie segment must match the source
at both saves, even while the segment is out of layout.

The runner finishes every stage and returns a nonzero exit status if
any failed. Use `--seed 42 --count 20 --seconds 120` to set the random
samples and each batch's time limit. The conversion stage runs to completion.

`tools/edittest.sh --plain` runs just the conversions. Both modes use
`tools/plain.py` without test mode for MSCZ and MSCX across its default
corpora plus the large native and MusicXML scores. A score that MuseScore
writes and BloodScore refuses counts as a missing output and fails the run.
The reference cache can take a long time to populate on the first run.
Pass score paths to restrict the conversion stage. For example, to exercise
page and system breaks with an existing build, run

```sh
BSCORE="$PWD/app/bscore/bscore" tools/edittest.sh --plain 'src/src/importexport/musicxml/tests/data/testBreaks*.xml'
```

Omit `BSCORE` to build the current checkout first.

The Studio stage runs the Save Selection and text entry tests without opening
a window. Space after an underscore must cancel the new lyric extender,
while a line that reaches the next chord must survive.
It sets `STUDIO_SCORES` so the real scores are exercised. The reopened
selection from `dynamics2ndVoice.mscz` must respect both the Voice 2 and
Dynamics checkboxes. The one from `mmrest-10.mscx` must omit chord
symbols even while multimeasure rests are displayed. Run this stage alone
with `STUDIO_SCORES="$REFERENCE/src/vtest/scores" blood test app/studio/save_selection_tests.blood app/studio/writing_tests.blood`.

Run `blood test --frozen --dev app/studio/edittest_tests.blood -k "repeated lyric separators"`
to paste two or three hyphens or underscores into an empty verse or
over selected words. Check the syllable, connection and extension at
each beat, including unchanged words before and after the paste.

The headless Studio checks use real note entry, the page painter and
the display list. To check broken TAB strings alongside the continuous
string control in all three views, run
`blood test --frozen --dev app/studio/edittest_tests.blood -k "tablature strings"`.
A string must be present on both sides of every fret. The line may
cross its center only when continuous strings are selected.

Run `blood test --frozen --dev app/studio/edittest_tests.blood -k "typed chord signs"`
to pair keyboard spellings with Unicode and music-font signs on
consecutive beats. Check the root, slash bass, chord kind and voicing
at the end of typing and after calling the native writer and reader.

The nightly writes stage runs the CLI verification, Studio backup and
document state tests. These interleave tab close and quit with save,
discard, cancel and stale prompt answers across four dirty documents.
The generated sequences check the destination of each write and autosave
deletion against the displayed question. A separate test queues an alias
at startup, reopens it through the OS and checks recovery after a second
edit, autosave and close without saving. The mixer test varies controller
10 and checks project overrides after moving a different fader.
The file tests cover aliases of unpacked projects, a cut over a faulty
destination, links at backup and autosave paths, and changes to a file
during a save. They also overfill a bar in the master or a closed part
and check that the original archive stays intact. In both native formats
a rejected save takes the last free recovery name. Another rejection
must leave the score and all 999 recovery files intact. Run these checks
with `blood test --frozen app/bscore/{verify,place,folder}_tests.blood app/edittest/save.blood app/studio/{keep,state,edittest}_tests.blood`.

The same stage runs the editor tests for empty chords and trill cues,
Unicode chord names, signs on linked staves, joins next to frames and
marks on collapsed rests. The native save and selection tests cover
articulation channels, relative velocity, part voice maps, staff links,
repeat navigation, section frames, system text, swing and the sound
of retained instruments. Both the editor and native reader tests use
the engraving fixtures under `$REFERENCE/src/src/engraving/tests`.

The Properties sweep in this stage takes the smallest vtest score by
item count for each element kind, plus a tremolo bar and a capo with
manual text. It selects each kind alone and with another kind, checks
each offered control against **all** its targets, and starts from the
same untouched selection for every value. It tries every menu choice,
both checkbox states, both steps and bounds of numeric fields, sample
colors, blank and nonblank words and lists, and available resets. Each
trial saves through the editor's native score writer and reads the bytes
back. Every row must cause an edit at least once in both selection modes.
The separate trill/mordent test also runs without a corpus and tries both
selection orders. To run the full sweep:

```sh
STUDIO_SCORES="$REFERENCE/src/vtest/scores" BLOOD_NO_VERDICT_CACHE=1 \
  blood test --frozen app/studio/edittest_properties_tests.blood --timeout 300 --show-output
```

The forward repeat test clicks either staff of a two-staff score with
a generated or stored sign, including a three-measure rest. It checks
the preceding bar line and both edges of every measure in the run after
the click, replacement, undo and redo, live and reopened. The Layout
panel test varies the visibility of an instrument and its two staves
independently. After toggling each eye it compares the effective state
with a system containing music on all three staves, including a separate
instrument that must stay visible.

The popup tests send the last row through the host decoder at sound
IDs 65535 and 65536. They also check a large palette index, the oldest
of twenty recent scores and the last pitch of a full kit. Run
`python3 tools/edittest/narrow.py` for the nightly check of Studio
lengths and indices narrowed to 8 or 16 bits. This source check covers
direct lengths, named offsets and loop indices in a function. It cannot
prove bounds or follow a value through arbitrary expressions or calls.

The nightly destination checks run the CLI against disposable copies.
A loose file with an inline Flute part must survive an in-place export
attempt. Saving a separate MSCZ must preserve both scores, including
the pitches and ties on each staff. A page or region must export to a
new file and leave a link to the original untouched, including with
`-t`. Every refusal checks the exit code, file and link identities,
contents and any extra files left behind.

Wildcard PDF and PNG exports must produce two distinct files on the
destination volume. Exercise a slash that becomes a hyphen and both
Unicode spellings of the circumflex in Flûte.

Import a MusicXML figured-bass stack with 9 or 10 above 8 and 5.
All three numbers must stay in one stack in order on native reopen.
Repeat the single-digit case on a bar of rest with and without an
explicit divisions value. If the importer cannot place the figures
without divisions, it must refuse and preserve the prior output.

For linked notation and TAB, the runner swaps the first two voices of
bar one in `tablature-2`. It selects the upper staff, the lower staff
or both. Each edit must make the same single exchange in both views
and leave the following bar alone. The expected pitches come directly
from the original MSCZ.

On two independent staves, `voice-x12` on the upper one must leave
the bass untouched. The destination check sends invalid pairs directly
to the CLI. A fifth voice in either position and two copies of the same
voice must all leave the valid edition intact.

The MNX transposition probe writes C through B in fourteen parts,
using major and perfect intervals in both directions. It checks all
98 concert pitches and both spellings on import and native reopen.

The MNX probes save four sequences and then try a fifth over that
edition, with and without a silent second voice. They also remove one
of two kit definitions used by a chord. Either invalid import must
leave the valid score untouched. In a copy of `slash-2` with the slash
drum declared, each hit must resolve in its own part's kit. Counts per
bar must match on export and reimport. Exporting the original without
that drum must leave the good export intact.

A second kit plays four hits in a known order. Compare each hit's
MIDI number, drum name and staff position in MNX, native XML and the
re-exported MNX and the following native import. Two component IDs
can refer to the same drum on different lines. Different names on the
same MIDI number must cause a refusal that leaves the previous score
and its neighbours untouched.

On MusicXML import, the same drum may be written on several lines.
Check the sounding pitch and written line of every hit after import
and native reopen, with one instrument ID and with two sharing a pitch.
Export that score as MNX and resolve each hit against its kit again.
For a single snare or tambourine, alternate a cross on C5 with a
normal head on F4. Check both head and line against each written hit.
Repeat on a single line, then vary the lines with the instrument
reference, MIDI number or both omitted. Each note must still sound
the sole drum of the part. Check the pitch against the native kit
and the written line and head against the fixed note. On MusicXML
export, resolve each hit to its MIDI instrument and check its original
unpitched display step, octave and notehead.

For an unpacked four-part project, metadata and track reports must leave
their source untouched, even through a link. A loose XML export cannot
replace the project's main XML or add a sibling. Repacking by a renamed XML file or by a case
alias of the listed file beside an unrelated score must keep the name,
notes and tie ends of all four parts. To run these checks
alone, set `REFERENCE` and `BSCORE` and run `python3 -IB tools/edittest/destinations.py`.

For conversions over 20,000 lines, the plain report shows the first
mismatch and digests of both complete normalized files. A change beyond
that preview still invalidates a known difference.


`tools/edittest.sh --mix` checks the sound of loose MSCX 3.02 and 4.70
scores and their verified MSCZ saves. BloodScore and MuseScore render
both versions of each score. All reference WAVs share one batch.
A muted piano must remain silent. The soloed piano must play at one
second while an earlier attack on the other piano stays silent. An
unmuted control checks that the renderer actually produces sound.
The report gives peak amplitudes before and after 0.9 seconds, with
full scale equal to 1. The silence limit is 0.00001 and a sounding
attack must reach at least 0.001. All files are temporary.

The same stage checks in-place saves of MSCX and MSCZ using copies of
two single-part fixtures from MuseScore 2 and 3. It renders each track
in isolation before and after the save, then compares left and right
peak levels for mute, hard pan and unmodified controls. A refused save
must leave the input bytes intact. Use a release build for WAV batches.

The nightly directions stage places a second tempo of 90 on each beat
of bar two, both printed and hidden. It checks the tempo rows from
`--text`, reimports them as part of the complete draft and checks them
again after an MSCZ save. Removing the reminder must produce exactly
one deletion in `--diff`. Run it alone with
`BSCORE="$PWD/app/bscore/bscore" python3 -IB tools/edittest/directions.py`.

The nightly Studio stage builds the desktop entry point and runs three
save audits in a single dry session. Rehearsal marks, bold sticking and
slur segments on a linked staff must appear in the edited XML. Any
`audit:` line on stderr fails the stage even on a successful exit.
Set `REFERENCE` and run `python3 -IB tools/edittest/studio.py` to repeat it.

### Fixed edit comparisons

Build the edit tester in the base and candidate checkouts with
`blood build --frozen --dev edittest.main -o out/edittest-driver`.
From the candidate, run

```sh
REFERENCE=/path/to/reference python3 -IB tools/edittest/matrix.py /path/to/base/out/edittest-driver out/edittest-driver
```

Each driver reads the same plan and score. Each line starts from a fresh
copy of that score. A vertical bar separates setup steps from the edit
in that line. Each step runs the live, save, reopen and history checks.
A BLAKE3 digest covers the entire saved document, including parts.
The runner compares every step and prints a standalone replay for each
failure. Plans, replay scripts and both logs are in `out/edittest/matrix`.

### Coverage

The fixed set writes `out/edittest/matrix/coverage.tsv`. A seeded run of
`tools/edittest.sh` writes `out/edittest/coverage-SEED.tsv`. Each column
is an action. Fuzz runs include all fixed commands even if the run
never reached them. Each row pairs an element kind with a location. The primary
staff of a linked group counts as a score staff, secondary staves count
as linked standard or linked TAB, and all excerpt staves count as part.
A one means the action changed at least one inventory row at that
location. Zero includes refused or ineffective commands, unchanged
marks checked for preservation, and kinds without their own inventory
row. A run lists its empty cells grouped by location and action set.

Default voice batches reserve every eighth sample for linked lyrics,
fingerings, chord symbols, dynamics or ties, alternating passes with and
without a part. Each sample favours the destination voice with the most
uncovered move and exchange cells among those elements. Ties are broken
by seed. Previous runs do not affect the choice. Passing explicit score
paths keeps the sample confined to those scores.
