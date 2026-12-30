# Numbered notation

A numbered staff shows the pitches and durations already on a pitched staff. For a first example, render the [four-part exercise](../pkg/layout/tests/numbered/hymn.mscx) in notasi angka.

```sh
blood build bscore.main -o app/bscore/bscore
app/bscore/bscore -T 14 -o hymn.png pkg/layout/tests/numbered/hymn.mscx
```

![Four parts with two verses between alto and tenor](../pkg/layout/tests/numbered/hymn.svg)

## Transcribing a hymnal with `.angka`

Start from [Cahaya Pagi](../pkg/angka/tests/pagi.angka), an original melody. Write one bar per line. The file is UTF-8. A key and a meter are required. The number, title, credits, lyrics, refrain label and later verses are optional.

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
Refrein
|: (3 [45)] 6 5~ |
w1: Ki-ta ber-nya-nyi
| 5 4/ 5 1^ :|
w1: de-ngan ri-
| 1^ . 0 |
w1: ang

V 2. Langit mulai terang
V    Burung kecil terbang
```

| Input | Reading |
| --- | --- |
| `do = bes` | B flat. Use lower-case Dutch names from ces through cis in circle-of-fifths order, including es, bes and fis. |
| `4 ketuk` or `3/4` | Four or three quarter notes per bar respectively. Use one melody, key and meter per file. |
| `6/8`, `3/8`, `9/8`, `12/8` | In any /8 meter a plain digit lasts an eighth. Write the fraction even if you count the larger pulses in threes. |
| `\| 1 2 3 4 \|` | An ordinary bar. Leave spaces around each beat. The first and last bars may be shorter, as may [two parts of a bar at a section boundary](#eighth-note-pickups-and-endings). Use `\|:` at a repeat start and `:\|` at its end. |
| `0`, `1` through `7` | A rest or a scale degree. Append `/` to raise or `\` to lower, then `^` for each dot above or `_` for each below. |
| `[12]`, `[1[23]]` | One beat split equally into two slots. Brackets nest. In 4/4 the second example is an eighth and two sixteenths. |
| `[5:]`, `[[56]:]` | End a pickup or closing bar after half a beat. The colon replaces the absent second half. These examples last an eighth in 3/4 and a sixteenth in 3/8. |
| `3 .`, `3 [.2]` | Continue the preceding event for one slot. The first 3 lasts two beats, the second lasts one and a half. Use a tie to split an unspellable value or continue across a bar. |
| `(1 2 3)`, `5~ 5`, `4'` | Slur, tie to the next identical pitch, breath after the note. Write the closing parenthesis before the tie and the breath last on the digit, inside any brackets: `[(12)']`. |
| `5@`, `0@` | Fermata above a note or rest. Write it after the strokes and octave dots and before a closing parenthesis, tie or breath, as in `1^@)~'`. |
| `w1: Pa-gi *` | Align to three pitched attacks. The star skips a note. A slurred group takes one slot. Use `_` for an extra hold outside the slur. Join words on one note with `~`. Skip rests and tied continuations. A final `\|` checks the bar boundary. Use `w2:`, `w3:` and so on for later aligned verses in ascending order. |
| `Refrein`, `V 2. ...` | Put the label before the first refrain bar. Put each unaligned stanza line after the music, with its printed verse number and indentation. |
| `Kredit ...` | One line per credit before the music. The first appears to the right of the opening key and meter, with further lines underneath. A section label such as *Refrein* follows the heading. |
| `Break` | Start a new system after the preceding bar. Write it on a separate line after the lyrics and any closing sign. A break before a later `Refrein` or after `Fine` is automatic. |

### Eighth-note meters

In [Ombak](../pkg/angka/tests/ombak.angka), six plain digits fill the first 6/8 bar. In the second, `[34]` puts one line over two sixteenths. The third has two lines over the thirty-seconds `[43]` inside `[5[43]]`. In the last bar, `1 . .` lasts a dotted quarter and three zeros fill the rest of the bar.

![Ombak in 6/8 with single and double lines](../pkg/angka/tests/ombak.svg)

### Eighth-note pickups and endings

In [Ayun](../pkg/angka/tests/ayun.angka), the low 5 with a short line above it is a single eighth (`[5_:]`). The last bar in 3/4 is `2 1 [.:]`: a quarter followed by a dotted quarter. The short line over the dot adds just an eighth. Count both ends as printed, even if their lengths don't add up to a full bar.

![Ayun with an eighth pickup and a five-eighth ending](../pkg/angka/tests/ayun.svg)

Write `:` only before the outer `]` at the end of the bar. It takes no time and prints nothing. `[5]` is still an error: `[50]` includes a rest, `[5?]` leaves an eighth unreadable, and `[5:]` ends the bar immediately after 5. This doesn't change the unit of the meter.

A verse can end early to leave room for the refrain's pickup. In [Di Danau](../pkg/angka/tests/danau.angka), `4 2' [.:]` takes five eighths and `[5_:]` takes the remaining eighth of the 3/4 measure. Write them as **two bars**, each with its own lyric row, separated by `Refrein`. If the refrain comes first, put `Fine` between its closing bar and the verse pickup instead. The two short bars must add up to one full measure. A plain `Break` doesn't divide a measure. Neither the score nor the separate slides add rests.

![Di Danau with a five-eighth verse ending and an eighth pickup to the refrain](../pkg/angka/tests/danau.svg)

### Printed words and returns

Write the meaning first. To copy different printed words, add a colon and a space followed by the exact text. In [Jalan Pulang](../pkg/angka/tests/pulang.angka), `Fine: Selesai` ends the opening refrain. The last instruction, `D.C. al Fine: Refrain`, prints *Refrain* and sends the singer to the beginning. The same instructions without alternate words print *Fine* and *D.C. al Fine*. A double bar marks Fine in notasi angka unless the score specifies another barline.

| Where to write it | Meaning |
| --- | --- |
| `Segno`, `Coda` before a bar | The return point and the start of the coda. Each defaults to its musical symbol. |
| `Fine`, `To Coda` after the lyric rows | On the return, stop here or go to the coda. |
| `D.C.`, `D.S.` after the last bar | Return to the beginning or the segno and sing to the end. |
| `D.C. al Fine`, `D.S. al Fine` after the last bar | Return to the beginning or the segno and stop at Fine. |
| `D.C. al Coda`, `D.S. al Coda` before the coda | Return to the beginning or the segno. At `To Coda`, continue at the bar marked `Coda` immediately after the jump. |
| `Label A: Bait` before a bar, `Ulang A: Ulang dari A` after the last bar | Return to the named bar and sing through the end. The label defaults to *A*. |

Use one return per hymn. Its destinations must be present. MSCX and MSCZ preserve MuseScore markers, jumps and their display text. MusicXML writes the instructions as words or symbols with playback directions. MuseScore 4.7.8 can read custom words as plain text and lose the jump on MusicXML import. Use MSCZ to keep the playback route.

### Fitting phrases on the page

Use `Break` to keep a printed system boundary or mark the end of a sung phrase. A long passage can still wrap to fit. The writer omits breaks already implied by Fine or a refrain. Blank lines have no effect. Without explicit breaks, the single numbered melody uses digit durations and lyric widths to balance systems between required breaks. Breaths, final rests, punctuation and repeats favour a break. Splitting a word or slur costs more. A final phrase at least as long in musical time as the preceding line fills the width even if its syllables are short. A shorter ending can leave room on the right. The score retains only the requested and automatic section breaks.

### One syllable on several notes

In [Nyanyian pagi](../pkg/angka/tests/melisma.angka), sing **Se** through the low 7, **mes** through the next 3 and **ta** on the last 3. The second verse gives each of the five notes its own syllable.

```text
| [(17_)] [(13)] 3 |
w1: Se-mes-ta
w2: Pa-gi di si-ni
```

![Two verses sharing the same slurs](../pkg/angka/tests/melisma.svg)

Each verse can count one slot per slurred group or one per attack. Use the full count for a verse whose syllables break differently. Under `[(12)] 3 (4 5)`, write `A-_ wan la-lu` to hold just the first pair or `A-wan la-lu _` to hold just the last. The checker reports the count and shows the expanded placement, including `_` on held attacks. A slur can continue into the next bar. Start that row with the first new syllable, or write `w1: |` if every attack continues the group. An omitted verse row leaves that bar silent for the verse. Use `*` to skip a group.

Numbered staves put the syllable under the first digit and center one hyphen in the gap when the word continues. Hyphens repeat only across wide gaps, at a distance of up to 24 staff spaces by default. Whole words need only the arc. In [Pagi di Bukit](../pkg/angka/tests/hyphens.angka) there are no slurs, so write `Pa-_ gi` to sustain **Pa** through the second note. In `A-wan _ pun`, **wan** ends the word. Neither row prints a baseline extender. The score keeps the duration for standard notation.

Use MSCZ or MSCX to keep all holds when opening a hymn in MuseScore Studio 4.7.8. MusicXML export includes `<extend/>` on held syllables. [MuseScore’s MusicXML reader](https://github.com/musescore/MuseScore/blob/v4.7.8/src/importexport/musicxml/internal/import/importmusicxmlpass2.cpp#L8293-L8297) preserves syllable placement but only imports extenders for one-syllable words and final syllables. A final hold in verse 2 can also run through a shared refrain if no rest or new verse 2 syllable stops it. Check `--lyrics` on the reopened file, not just the printed page.

![Two verses with holds inside and between words](../pkg/angka/tests/hyphens.svg)

In aligned lyrics, put a backslash before a symbol that belongs to the printed text. Write `\*`, `\_`, `\-`, `\~`, `\|` or `\\`. For example, `w1: Pa-gi\* * |` places `Pa` and `gi*` on the first two attacks and leaves the third blank. In `w1: la\| |` the first vertical line is printed beside **la** and the second checks the bar boundary. Copy plain `V` stanza lines and credits as printed, without escapes.

```sh
app/bscore/bscore -T 30 -r 200 -o proof.png pkg/angka/tests/pagi.angka
app/bscore/bscore -o proof.pdf pkg/angka/tests/pagi.angka
app/bscore/bscore -o hymn.mscz pkg/angka/tests/pagi.angka
app/bscore/bscore --lyrics-check pkg/angka/tests/pagi.angka
app/bscore/bscore --lyrics pkg/angka/tests/senja.angka --verse 2
app/bscore/bscore -o check.angka pkg/angka/tests/pagi.angka
```

Compare each rendered bar with the paper using the [transcription workflow](../skills/bloodscore-transcribe/angka.md). The importer gives line and column diagnostics. Text export rebuilds the beats from the current score and checks the result on reimport. Keep the native score for material beyond the text format.

## Printing and projecting a hymn

Use an `.angka` transcription as the source. Each layout writes PDF or PNG. For example, show the numbered music for two aligned verses of Senja, then make lyric slides for Cahaya Pagi including its separate second stanza.

```sh
bscore --hymn slides --order '1 2' --font-size 32 --lines 2 -o senja.pdf pkg/angka/tests/senja.angka
bscore --hymn words --order '1 R 2 R' -o pagi.png pkg/angka/tests/pagi.angka
bscore --hymn sheet -o lyrics.pdf pkg/angka/tests/pagi.angka
bscore --hymn hymnal -o book.pdf pkg/angka/tests/senja.angka
bscore --hymn aligned -o choir.pdf pkg/angka/tests/senja.angka
```

| Layout | Result |
| --- | --- |
| `slides` | Numbered 16∶9 slides, one selected lyric row under the melody. Starts at 32 points for the digits. |
| `words` | Lyrics on 16∶9 slides, starting at 40 points. |
| `sheet` | A4 lyrics sheet, starting at 16 points. |
| `hymnal` | Verse 1 under the notes and the remaining verses as numbered stanzas below. |
| `aligned` | Every aligned verse under the notes. |

For slides or a sheet, `--order` takes space-separated verse numbers and `R` for the single shared refrain. The first bar marked `Refrein` through the end of the song forms that refrain. When the refrain is printed first, it runs from the start to `Fine` and the verses follow it, as in [Pujilah Selalu](../pkg/angka/tests/kembali.angka); `--order 'R 1 R 2 R'` sings it as printed. Without an order each section appears once in printed order: the verses, then the refrain, or the refrain first when it ends at `Fine`. Start a plain stanza with a number as in `V 2. Langit mulai terang`. Additional `V` lines continue it. The words and sheet layouts join divided syllables into words. To show a plain stanza with music, first enter its syllables as `wN:` rows in place of its `V` lines. BloodScore refuses to guess their alignment.

On numbered slides, the section order replaces the opening refrain’s `Fine` and final `D.C. al Fine`. Other returns keep their printed instructions. Check both ends of each repeat. A `:|` in the refrain can send the singer back to a `|:` in the verse, or to the beginning if no `|:` was printed. A refrain slide alone would send the singer to the wrong bar. If a repeat or return crosses the split, use `--hymn hymnal` or `--hymn aligned` to keep the music together.

Each new verse or refrain starts a new slide. Set `--lines` to cap the number of text lines or complete music systems per slide (default 4). Longer sections continue on another slide. Use `--font-size` for slides or a sheet. Music scales down further when needed to fit. A slide PNG defaults to 1920 × 1080 pixels. Use `-r` to set the resolution in dpi. A PDF contains the whole sequence. PNG files are numbered from `-1.png` in display order.

Check the last syllable before `Refrein` (or `Fine`) and the first one after it. If the verse ends in `pa-` and the refrain begins with `gi`, splitting the sections would divide the word *pagi*. A leading `_` in the refrain can also depend on the preceding verse. In either case, `slides`, `words` and `sheet` refuse to separate the affected sections. Use `hymnal` or `aligned` to keep the music together. Other independent verses can still be selected by number. Finish any trailing hyphenated word before exporting a hymn.

## Editing one verse

Use the same lyric lines for numbered and staff notation. For example, change the second verse of [Senja](../pkg/angka/tests/senja.angka) and check both verses in the saved score.

```sh
bscore --lyrics --verse 2 pkg/angka/tests/senja.angka > verse.txt
printf 'w2: Bu-mi te-rang | a-wan * pu-tih | Laut _ pun | diam |\n' > verse.txt
bscore --set-lyrics 2 verse.txt -o edited.mscz pkg/angka/tests/senja.angka
bscore --lyrics-check edited.mscz
```

Write one UTF-8 line covering the voice, optionally prefixed with its verse number as above. Put a `|` between bars, including empty ones. The final checkpoint is optional. Without checkpoints only the total count can be checked. A chord counts once if any note starts there. Words and holds can cross barlines, including in `.angka` rows.

For a choir use `--lyric-track N` on all three commands. Count four tracks per staff, starting at 1. The first voices of the first and second staves are 1 and 5. Without a track the editor looks for the voice with that verse, then one with other lyrics, then the only voice with attacks. A tie between candidates requires an explicit choice.

On a numbered staff, `--lyrics-check` shows the printed degree, accidental strokes and octave dots of the first untied note in each chord. For example, A4 through D5 in A minor with movable do on A appear as `1 2 3 4`. With do on C the same notes appear as `6 7 1^ 2^`.

For an `.angka` draft, the checker reports misaligned rows in source order. If several verses disagree with the same bar, check the digits, ties and rests before changing the words. A tie requires the same digit, accidental and octave at both ends. If they differ, the checker shows both marks and defers the lyric count in the bar where the tie ends.

When a lyric row is uncertain, put `?` after its verse number in the draft. For example, `w2?: Pa-gi _` flags verse 2 for review while checking the proposed three slots against the music. The flag blocks export of the entire draft. Check the words, joins and holds against the page before changing the prefix back to `w2:`. A question mark **in the words** is ordinary printed punctuation and can be exported.

For a doubtful number, title, credit or plain stanza line, put the flag on its label (`Nomor?`, `Judul?`, `Kredit?` or `V?`). For example, `V?    Di mana?` keeps a proposed reading of an indented line while you check the rest of the page. After verifying the line, remove only the first question mark. The final question mark prints as written. Each flagged line blocks export.

For an uncertain marker or jump, put `? ` **before** the instruction. For example, `? D.S. al Coda: Kembali` keeps the printed word while you verify whether to return to the sign or to the beginning. `? Segno` flags the following bar. `? To Coda` flags the preceding bar. The checker still checks lyric slots, but you cannot export the draft. Confirm the printed words and the whole return path before removing the prefix. A question mark inside a label or its printed text is literal.

If the key or beat count is unreadable, write `do = ?` or `? ketuk` (or `?/4` or `?/8` when the denominator is visible). The checker can still compare written tie ends and count lyric slots. Without a key it defers pitch resolution. Without a beat count it allows bars of 1 to 32 beats and defers length checks against the meter. Supply both values from the page and run the check again before exporting.

Slurs can cross bars or share a note. In `(1 (2) 3)` the first slur ends on 2 and the next starts there. Overlapping slurs are unsupported. The checker reports unmatched ends, overlapping starts and unfinished slurs alongside lyric errors. A chain of slurs sharing a note can take one syllable. Tied continuations take no slot in either reading.

If the repeat dots are unclear, append `?` to the barline itself: `|:?` for a possible repeat start, `:|?` for a possible end, or `|?` for a proposed plain barline. In `|:? 1 2 |` both beats are known. In `| ? 2 |` the first beat is missing. A doubtful barline blocks export but leaves the beats and lyric slots available for checking.

For a tentative reading of a complete beat, append `?` to the beat. In `| 1 [23^]? 4/ 5 |`, the checker tests the two eighths as written, including their lyric slots, and reports beat 2 for review. It blocks export until you verify the reading and remove the flag. Check the proposed beat first if its ties or slurs cause errors in another bar.

Use `?` for an unreadable slot in a working draft. Keep the duration lines you can see. In `[3[?2~]]` the gap covers the third sixteenth of the beat, and the final 2 still starts a tie. Use a bare `?` for an unreadable beat or `| ? |` for a whole missing bar.

When just the pitch of one note is unreadable, keep any visible slur, tie, fermata or breath on the question mark. For example, `(?` starts a slur, `?)` ends one and `[6?~]` ends with a tied eighth. The checker treats these marks as a complete account of the arcs on that note. In `1~ ?~ 2` both ties are visible, so the two readable digits must agree. If you cannot see which arcs touch the note, leave the question mark bare. Every gap prevents export.

If the digit is hidden but you can see an octave dot or accidental stroke, keep it too. Write `?^` for one high dot, `?_` for one low dot and `?/^` for a rising stroke and one high dot. On a hidden digit, an omitted stroke or octave stays unknown. For example, `?^~ 4/^` is consistent, while `?^~ 4/` disagrees on the octave. Check the full dot count before recording it.

A marked question mark stands for one pitched note. The checker can still count the syllables in that bar. For example, `| 1 [2(?] 3 |` has four attacks and `| 1 [2~?'] 3 |` has three because the unreadable note continues the 2. Use `?@` for a fermata or `?'` for a breath only when you can tell the hidden digit is a note. If it might be a rest, use a bare `?` and record the mark separately.

A bare question mark could hide a rest or several notes. The checker skips that bar's lyric count but still checks ties between visible notes. Even when a gap or a broken tie prevents counting attacks, it checks verse numbers, their order and the syntax of each lyric row. For example, `w1: Pa-gi | Ku` still puts text after a bar checkpoint. In `| 1 ? [23] 4~ |` the next bar must start on a tied 4. In `| 1 2 ? . |` the dot continues a hidden event, so a tie might change the next bar's count. A rest at the start of that bar rules out the tie.

If the next bar is `| 4 5 [6~6] 7 |`, it has three sung notes if the 4 continues a tie and four otherwise. The checker flags any row outside those two counts. It also flags a three-slot verse alongside a four-slot verse because both must follow the same melody.

A final `*` rules out a hold in the next bar, even if either bar contains a gap or a broken tie. For example, after `w1: La *`, the checker flags the `_` in `w1: _ Ti` under `| 3 ? |`. There's no syllable to sustain, whatever the missing beat was. Likewise, `w1: *` under `| (2 3) |` skips the slurred pair or just the 3 if the 2 continues a tie. If the skip itself is uncertain, flag its row with `w1?:`.

If the start of a slur is hidden, copy its visible end even several bars later. For example, in `| 1 2 ? |` followed by `| 4 5 6 |` and `| 5) 4 3 |`, the entire middle bar continues the slur. Its lyric row can be `w1: |` while another verse sings all three digits. A new slur start without a closing mark rules out that reading.

With a slur, different slot counts can agree. In `| 1 (2 3) 4 |` after a gap, `w1: Pa-gi ku` and `w2: Pa-gi da-tang` both fit a fresh 1. Verse 1 sings *gi* across 2 and 3 while verse 2 sings them separately. The three slots alone could also fit a tied 1 and separate syllables on 2, 3 and 4. Fill the gap and check again to verify the first attack and any holds before using the note chart.

The checker reports conflicting syllables, broken hyphens and overlaps with held syllables. In an existing score a missing lyric can be an intentional skip. Review each `*` against the source. Also check hyphens manually in verses with partial lyric lines across repeat jumps. An unchanged line exported for the same verse and voice preserves the original file bytes when saved to the same format.

When correcting an existing verse in a score with repeats or alternate endings, keep the slots, hyphens and holds from `--lyrics`. A hold or word can continue into a different ending on each pass. To move syllables, edit the source `.angka` rows or use the score editor. See [editing lyrics across endings](agents.md) for an example.

## Choosing a style

In an MSCX score, the choice belongs to the staff inside the part. Keep the instrument, notes, staff preset and all other staff properties. For example, the normal five-line pitched staff can use this entry.

```xml
<StaffType group="pitched" bloodscoreNumbered="angka">
  <name>stdNormal</name>
</StaffType>
```

The values are `angka` (Indonesian notasi angka), `jianpu` (Chinese 简谱) and `cheve` (French Galin–Paris–Chevé). Omission keeps ordinary notation. A linked pitched staff can have its own choice. The same setting works on a StaffTypeChange. Use a copy when trying a hand edit. Staff types for drums and tablature are outside this feature.

In the app, 1 to 7 enter degrees of the key while notes are entered on such a staff, each in the octave nearest to the note before it, and 0 enters a rest. Lengths are typed with Shift (Shift+5 is a quarter). A sharp or flat chosen first raises or lowers the degree. An accidental earlier in the measure does not change what a digit means.

In note input by duration, you can also choose the accidental after the digit, before entering the length. In F major, 4 selects B♭. Choosing sharp raises it to B♮. Choosing sharp again returns to B♭ in the same octave.

MuseScore Studio 4.7.8 reads the group and staff properties and displays the standard staff. **Saving again in MuseScore removes the numbered display settings.** BloodScore stores them on its own native saves. See MuseScore's [StaffType reader](https://github.com/musescore/MuseScore/blob/v4.7.8/src/engraving/rw/read460/tread.cpp#L3972) and [writer](https://github.com/musescore/MuseScore/blob/v4.7.8/src/engraving/rw/write/twrite.cpp#L2891). The [integration test](../pkg/layout/tests/numbered/check.sh) compares the reimport of MuseScore saves against separate controls without the attributes.

## Reading a part

The following examples are original exercises. The pictures are the SVG checks for the same files.

| Convention | Example |
| --- | --- |
| **Notasi angka** puts high dots directly above the digits and duration lines above the dots, as in *Kidung Jemaat*, no. 29. One high digit raises the shared line across its beat. Low dots stay below the digits. A dot to the right marks a continuation and a diagonal through the digit alters its pitch. Slurs and ties curve below the digits and low dots, above the words, as in the *Kidung Jemaat* vocal arrangements (nos. 29 and 101). The heading uses the Dutch name of do and the beat count, as in *Kidung Jemaat*, no. 355. See [Seni Musik, Buku Panduan Guru, kelas VI, p. 102 ff.](https://static-sc.cloudapp.web.id/content/pdf/bukuteks/kurikulum21/Seni-Musik-BG-KLS-VI.pdf#page=102) and [Notasi Angka, §2.1.5.1](https://eprints.undip.ac.id/31661/5/631m99_chapter_II.pdf#page=7). | ![Notasi angka](../pkg/layout/tests/numbered/angka.svg) |
| **Jianpu** puts underlines between the digit and its low dots. It uses dashes for whole extra beats, augmentation dots for fractions and prefix accidentals. Ties and slurs curve above the digits. The header gives 1. See [Numbered musical notation, Syntax](https://en.wikipedia.org/wiki/Numbered_musical_notation#Syntax) and [jianpu-ly, input guide](https://github.com/ssb22/jianpu-ly). | ![Jianpu](../pkg/layout/tests/numbered/jianpu.svg) |
| **Galin–Paris–Chevé** groups subdivisions above the digits and uses thick continuation dots. We keep arcs above as an editorial choice. The French heading names the key and adds *mineur* in minor. See [R. B. Litchfield, “Chevé”, Grove](https://en.wikisource.org/wiki/A_Dictionary_of_Music_and_Musicians/Chev%C3%A9) and [Manuel général de l’instruction primaire, 1905, “Partie scolaire”, II–IV](https://education.persee.fr/doc/magen_1257-5593_1905_num_72_41_43383?pageId=T51_258). As in notasi angka, the rising stroke raises and the falling stroke lowers. See the description of Galin’s notation in [Lippincott’s Magazine, August 1878](https://www.cyberlibrary.org/en/books/lippincott-s-magazine-of-popular-literature-and-science-vol-22-a91fe029/chapters/7/). | ![Chevé](../pkg/layout/tests/numbered/cheve.svg) |

### Pitch and meter

The seven digits run from do through si. Higher octaves add dots above and lower ones add dots below. In Chevé we place high dots outside the duration lines. In notasi angka they sit inside. See [Octaves](https://en.wikipedia.org/wiki/Numbered_musical_notation#Octaves) and [Dasar-Dasar Musik, p. 38 ff.](https://repository.lppm.unila.ac.id/39094/1/aproval-DASAR-DASAR%20MUSIK.pdf#page=38). For an absolute octave reference BloodScore puts the undotted 1 on the written tonic letter in octave 4. This agrees with [Solmisasi’s register table in C](https://github.com/seltinusjulio/solmisasi-musescore/) and [Sekitar Musik’s F major example](https://www.sekitarmusik.com/2019/07/merubah-not-angka-ke-not-balok-nada-f.html), where undotted 5 is C5. Applying the same rule to every key is an editorial choice. If the page gives only a relative register, check the resulting vocal range before rehearsal.

![Degrees and register](../pkg/layout/tests/numbered/degrees.svg)

Alterations use the written spelling relative to the scale. In G major, F sharp is simply 7 and F natural is a lowered 7. In F major, B natural raises 4. Each digit carries its own alteration. The rising slash raises a semitone and the falling stroke lowers it ([Seni Musik, kelas VI](https://static-sc.cloudapp.web.id/content/pdf/bukuteks/kurikulum21/Seni-Musik-BG-KLS-VI.pdf#page=102)).

![Alterations in sharp and flat keys](../pkg/layout/tests/numbered/accidentals.svg)

For a quarter meter, notasi angka shows the beat count followed by *ketuk*. Other meters use a fraction. The opening key and meter form one heading above the first system, at its left, as in *Kidung Jemaat*, so the first digit starts the bar. In a score of several numbered staves only the top one prints a heading that the others share. Key and time changes start new readings at their score positions. In minor the default tonic is 6, with 1 on the relative major. See [Seni Budaya XI, Tangga Nada Minor](https://repository.bbg.ac.id/bitstream/1876/1/Senbud_Sm1_Kelas_XI_BS_press.pdf#page=61), [Jianpu key and time signatures](https://en.wikipedia.org/wiki/Numbered_musical_notation#Accidentals_and_key_signature) and the French source above. Jianpu can also name the minor tonic as 6 in the header. Here the default heading keeps the equivalent 1.

![Changes of key and meter](../pkg/layout/tests/numbered/changes.svg)

As an editorial option, add `bloodscoreMinor="do"` to put 1 on the minor tonic. The degrees follow the natural minor scale, with alterations measured against that scale. The score must explicitly mark minor or Aeolian mode. A key signature alone cannot distinguish relative major and minor.

![A minor starting on 1](../pkg/layout/tests/numbered/minor-do.svg)

### Rhythm

A plain digit lasts an eighth in notasi angka with an /8 meter and a quarter otherwise. One line halves it, two quarter it, and successive levels keep halving. Chords and simultaneous parts share the score's onset columns. See [Note length](https://en.wikipedia.org/wiki/Numbered_musical_notation#Note_length) and the Indonesian and French examples above.

![Whole to thirty-second notes](../pkg/layout/tests/numbered/duration.svg)

A continuation dot by itself occupies a full beat in angka and Chevé. A dot inside a subdivided group occupies only its share of the beat. For example, the dotted quarter below has an eighth-length continuation under the same line as the following eighth ([Notasi Angka, §2.1.5.1](https://eprints.undip.ac.id/31661/5/631m99_chapter_II.pdf#page=7)). In jianpu the augmentation dot stays close to the digit.

![Whole and fractional continuations](../pkg/layout/tests/numbered/held.svg)

In the [rhythm exercise](../pkg/angka/tests/ritme.angka), `[12] [.3]` places 2 on the second half of the first beat. It lasts a quarter, so its second half appears as a dot under the next beat’s line. At the next level, `[[12][.3]]` does the same in sixteenths. Each pair of brackets corresponds to one line.

![Off-beat continuations and rest beats](../pkg/angka/tests/ritme.svg)

Zero means silence. We repeat zero for each full digit of rest and shorten it with the same lines as a note. See [Seni Budaya XI, §6 Tanda Diam](https://repository.bbg.ac.id/bitstream/1876/1/Senbud_Sm1_Kelas_XI_BS_press.pdf#page=58) for four zeros in succession, [Jianpu rests](https://en.wikipedia.org/wiki/Numbered_musical_notation#Musical_rest) and the isolated zero in the French description. A single symbol for a measure of silence is another convention.

![Long and short rests](../pkg/layout/tests/numbered/rests.svg)

### Singing together

[Numbered musical notation](https://en.wikipedia.org/wiki/Numbered_musical_notation#Chords) describes stacked pitches, grace notes, endings and expression marks. [Jianpu-ly](https://github.com/ssb22/jianpu-ly) also documents tuplets, ties, slurs, lyrics and repeats. We use these conventions across the three styles where the historical and Indonesian sources give no separate rule.

| Rule | Example |
| --- | --- |
| Stack simultaneous pitches, lowest at the bottom. Each has its own register dots. | ![Chords](../pkg/layout/tests/numbered/chords.svg) |
| A tie joins equal pitches. A slur can group equal or different pitches. Here the arcs sit below the digits in notasi angka. | ![Ties and slurs](../pkg/layout/tests/numbered/arcs.svg) |
| Use the written subdivision with a tuplet count above the group. | ![Triplet](../pkg/layout/tests/numbered/tuplets.svg) |
| Place small raised grace digits beside their main note. | ![Grace notes](../pkg/layout/tests/numbered/grace.svg) |
| Keep bar lines, repeats, voltas, jumps, tempo, dynamics, articulations and fermatas in their usual score positions. | ![Repeat and expression marks](../pkg/layout/tests/numbered/repeats.svg) |
| Center syllables under their notes. In the hymn above, two verses sit below the alto with the verse numbers in the first syllables. That placement is an editorial choice. | ![Syllables](../pkg/layout/tests/numbered/lyrics.svg) |
