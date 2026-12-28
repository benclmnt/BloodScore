# SPDX-License-Identifier: MIT
"""Small foreign files for element kinds absent from the upstream import fixtures."""
from collections import defaultdict
import io
import json
from pathlib import Path
from struct import pack
import zipfile


# Expected authored kinds, not XML tags. Several are made by shared
# helpers, conditional expressions or the editor rather than create().
# Keep Power Tab and TablEdit separate even though both live in guitarpro.
SUFFIXES = {
    'bb': 'sgu mgu', 'bww': 'bww bmw', 'capella': 'cap capx', 'guitarpro': 'gp gp3 gp4 gp5 gpx gtp',
    'powertab': 'ptb', 'tabledit': 'tef', 'ove': 'ove scw', 'mei': 'mei', 'mnx': 'mnx json',
    'midi': 'mid midi kar', 'musicxml': 'xml musicxml mxl', 'angka': 'angka', 'abc': 'abc', 'bstext': 'bstext',
}
READER = {ext: reader for reader, suffixes in SUFFIXES.items() for ext in suffixes.split()}

# The sets are independent of what the current build happens to import:
# dropping an entire kind in the reader must fail, even if the save agrees.
KINDS = {
    'bb': 'Harmony KeySig LayoutBreak Rest Text Tie VBox',
    'bww': 'Clef KeySig LayoutBreak Tempo Text Tie TimeSig Tuplet VBox Volta',
    'capella': '''Arpeggio Articulation BracketItem Breath Clef Dynamic HairPin Harmony KeySig LayoutBreak Lyrics
        Ornament Rest Slur StaffText Text Tie TimeSig Trill Tuplet VBox Volta''',
    'guitarpro': '''Accidental Arpeggio Articulation BarLine BracketItem Capo ChordLine Clef Dynamic Fermata Fingering
        Glissando GradualTempoChange GuitarBend HairPin HammerOnPullOff HarmonicMark Harmony InstrumentChange Jump
        KeySig LetRing Lyrics Marker MeasureRepeat Ornament Ottava PalmMute PickScrape Rasgueado RehearsalMark Rest
        Slur StaffText Symbol Tapping Tempo Text Tie TimeSig TremoloSingleChord Trill TripletFeel Tuplet VBox Vibrato
        Volta WhammyBar''',
    'powertab': 'Articulation Bend Clef KeySig PalmMute RehearsalMark Rest Slur Tempo Text Tie TimeSig Tuplet VBox',
    'tabledit': 'BarLine Fingering KeySig NoteDot PlayCountText Rest StaffText TBox Tempo Text Tie TimeSig Tuplet VBox Volta',
    'ove': '''Accidental Arpeggio Articulation BarLine BracketItem Breath Clef Dynamic HairPin Harmony Jump KeySig
        Lyrics Marker Ottava Pedal RehearsalMark Rest Slur Tempo Text Tie TimeSig TremoloSingleChord Tuplet VBox Volta''',
    'mei': '''Accidental Arpeggio Articulation BarLine BracketItem Breath ChordLine Clef Dynamic Expression Fermata
        FiguredBass FiguredBassItem Fingering Glissando HairPin Harmony HarpPedalDiagram Jump KeySig LaissezVib Lyrics
        Marker MeasureRepeat Ornament Ottava Pedal PlayTechAnnotation RehearsalMark Rest Slur StaffText SystemText Tempo
        Text TextLine Tie TimeSig TremoloSingleChord TremoloTwoChord Trill Tuplet VBox Volta''',
    'mnx': '''Accidental Articulation BarLine BracketItem Breath Clef Dynamic Jump KeySig LaissezVib Lyrics Marker
        Ottava PartialTie Rest Slur Tempo Tie TimeSig TremoloSingleChord TremoloTwoChord Tuplet Volta''',
    'midi': 'Articulation BracketItem Clef KeySig Lyrics Rest StaffText Tempo Text Tie TimeSig Tuplet VBox',
    'musicxml': '''Accidental Arpeggio Articulation BarLine Beam BracketItem Breath Capo ChordLine Clef Dynamic Expression
        Fermata FiguredBass FiguredBassItem Fingering FretDiagram Glissando GradualTempoChange HBox HairPin HammerOnPullOff
        Harmony HarpPedalDiagram InstrumentChange Jump KeySig LaissezVib LayoutBreak Lyrics Marker MeasureRepeat NoteDot Ornament
        Ottava PartialTie Pedal PlayTechAnnotation RehearsalMark Rest Slur StaffText Stem Sticking Symbol SystemText Tapping Tempo
        Text TextLine Tie TimeSig TremoloSingleChord TremoloTwoChord Trill Tuplet VBox Volta''',
    'angka': 'Breath Fermata Jump KeySig LayoutBreak Lyrics Marker Rest Slur StaffText Text Tie TimeSig VBox',
    'abc': 'Clef KeySig Lyrics Rest Text Tie TimeSig VBox',
    'bstext': '''Arpeggio Articulation Clef Dynamic Glissando HairPin KeySig Lyrics Ornament Ottava Pedal Rest Slur
        Tempo Text Tie TimeSig Trill VBox''',
}
EXPECTED = {reader: set(kinds.split()) | {'Measure', 'Segment', 'Chord', 'Note'} for reader, kinds in KINDS.items()}


class Coverage:
    def __init__(self):
        self.seen = defaultdict(set)
        self.saved = defaultdict(set)

    def record(self, path, kinds, passed):
        suffix = Path(path).suffix[1:].lower()
        reader = READER.get(suffix, suffix)
        self.seen[reader].update(kinds)
        if passed:
            self.saved[reader].update(kinds)

    def report(self, full):
        missing = 0
        for reader in sorted(set(self.seen) | (set(EXPECTED) if full else set())):
            seen, saved = self.seen[reader], self.saved[reader]
            print(f'COVERAGE {reader} {len(saved)}/{len(seen)} verified:', *sorted(saved))
            if seen - saved:
                print('UNVERIFIED', reader, *sorted(seen - saved))
            if not full:
                continue
            absent = EXPECTED[reader] - seen
            if absent:
                print('MISSING', reader, *sorted(absent))
                missing += len(absent)
            if seen - EXPECTED[reader]:
                print('NEW', reader, *sorted(seen - EXPECTED[reader]))
        return missing


def archive(member, xml):
    out = io.BytesIO()
    with zipfile.ZipFile(out, 'w') as z:
        z.writestr(zipfile.ZipInfo(member), xml)
    return out.getvalue()


def guitar_pro():
    return archive('Content/score.gpif', '''<GPIF><GPVersion>7</GPVersion>
<MasterTrack><Automations>
<Automation><Type>Tempo</Type><Linear>true</Linear><Bar>0</Bar><Value>90 2</Value></Automation>
<Automation><Type>Tempo</Type><Bar>1</Bar><Value>100 2</Value></Automation>
</Automations></MasterTrack>
<Tracks><Track id="0"><Name>Test</Name><Staves><Staff><Properties>
<Property name="CapoFret"><Fret>2</Fret></Property></Properties></Staff></Staves></Track></Tracks>
<MasterBars><MasterBar><Time>4/4</Time><TripletFeel>Triplet8th</TripletFeel><Bars>0</Bars></MasterBar>
<MasterBar><Time>4/4</Time><TripletFeel>None</TripletFeel><Bars>0</Bars></MasterBar></MasterBars>
<Bars><Bar id="0"><Clef>G2</Clef><Voices>0 -1 -1 -1</Voices></Bar></Bars>
<Voices><Voice id="0"><Beats>0 1 1 1</Beats></Voice></Voices>
<Beats><Beat id="0"><Rhythm ref="0"/><Lyrics><Line>la</Line></Lyrics><Notes>0</Notes></Beat>
<Beat id="1"><Rhythm ref="0"/><Notes>0</Notes></Beat></Beats>
<Notes><Note id="0"><Properties><Property name="Midi"><Number>60</Number></Property></Properties></Note></Notes>
<Rhythms><Rhythm id="0"><NoteValue>Quarter</NoteValue></Rhythm></Rhythms></GPIF>''')


def capella():
    def chord(*draws):
        items = ''.join(f'<drawObj>{d}</drawObj>' for d in draws)
        return (f'<chord><duration base="1/4"/><drawObjects>{items}</drawObjects>'
                '<heads><head pitch="C5"/><head pitch="E5"/></heads></chord>')

    def sign(letter):
        return f'<text><font face="capella3"/><content>{letter}</content></text>'

    harmony = ('<transposable base="0"><drawObj base="0"><group><drawObj><text><content>C</content></text>'
               '</drawObj></group></drawObj></transposable>')
    notes = (chord(sign('p'), sign('¬'), harmony, '<wedge/><basic noteRange="2"/>') + chord(sign('µ'))
             + chord(sign('f'), '<trill tr="false"/><basic noteRange="1"/>') + chord(sign('k')))
    return archive('score.xml', f'''<score><layout><staves><staffLayout description="a"/></staves></layout>
<pageObjects><drawObj><text align="center"><content>Signs</content></text></drawObj></pageObjects>
<systems><system><staves><staff layout="a" defaultTime="4/4"><voices><voice><noteObjects>{notes}</noteObjects>
</voice></voices></staff></staves></system></systems></score>''')


def mnx():
    start = {'fraction': [0, 1]}
    measures = [{'id': 'm1', 'time': {'count': 4, 'unit': 4}, 'repeatStart': {}, 'segno': {'location': start}},
                {'id': 'm2', 'repeatEnd': {'times': 2}, 'ending': {'duration': 1, 'numbers': [1]}},
                {'id': 'm3', 'jump': {'location': {'fraction': [1, 1]}, 'type': 'segno'}}]
    bars = []
    for i in range(3):
        note = {'id': f'n{i}', 'pitch': {'step': 'C', 'octave': 4}}
        event = {'duration': {'base': 'whole'}, 'notes': [note]}
        bar = {'sequences': [{'content': [event]}]}
        if i == 0:
            bar['dynamics'] = [{'value': 'p', 'glyph': 'dynamicP', 'position': start}]
            event['lyrics'] = {'lines': {'a': {'text': 'la'}}}
            event['markings'] = {'staccato': {}, 'breath': {}, 'tremolo': {'marks': 2}}
        elif i == 1:
            note['ties'] = [{'targetType': 'crossJump', 'target': 'n0'}]
        else:
            note['ties'] = [{'lv': True}]
        bars.append(bar)
    return json.dumps({'mnx': {'version': 4}, 'global': {'measures': measures},
                       'parts': [{'id': 'P1', 'measures': bars}]}).encode()


def melody():
    # Band-in-a-Box: a chord on beat five makes two bars; one note crosses the bar.
    header = b'\x49\x01A' + bytes([0, 0, 1, 8, 120, 0, 1, 0, 254])
    changes = bytes([0, 4, 1, 0, 250]) + bytes([0, 255]) * 3
    song = header + changes * 2 + bytes([1, 1, 2, 1, 0x42, 5]) + b'A.STY'
    return song + pack('<IBBBBIHH', 480 + 120, 0x90, 60, 80, 1, 480, len(song), 1)


def karaoke():
    # MIDI text and lyric meta events share tick zero with the note.
    track = (b'\0\xff\x01\x06@TTest\0\xff\x05\x02la\0\x90\x3c\x50'
             b'\x83\x60\x80\x3c\0\0\xff\x2f\0')
    return b'MThd' + pack('>IHHH', 6, 0, 1, 480) + b'MTrk' + pack('>I', len(track)) + track


def powertab(muted=False):
    # One guitar in 3/4. Keep the mute separate from the named section.
    def items(*rows):
        return pack('<H', len(rows)) + b''.join(b'\0\0' + row for row in rows)

    def beat(value, fret=None, flags=0, marks=0, triplet=False, bend=False):
        data = bytes(4) + bytes([marks, 32 if triplet else 0, value, 0])
        if fret is None:
            return data + items()
        note = pack('<BHB', fret, flags, int(bend))
        return data + items(note + (bytes([0, 0, 16, 101]) if bend else b''))

    guitar = items(b'\x01\x01G\x18' + bytes(9) + bytes([6, 64, 59, 55, 50, 45, 40]))
    tempo = items(bytes(3) + pack('<H', 96) + bytes(3))
    bar = bytes(6) + b'\x12\x04A\x04Solo'
    if muted:
        tempo = items()
        bar = bytes(6) + b'\x12\x04\0\0'
        beats = items(beat(4, 3, marks=32), beat(4, 5, marks=32), beat(4, 7))
    else:
        beats = items(beat(8, 3, flags=8, marks=4, triplet=True), beat(8, 5), beat(8, 5, flags=1),
                      beat(4, 7, bend=True), beat(4))
    section = bytes(21) + bar + bytes(6) + items(bytes(5) + beats + items()) + items()
    return b'ptab\x04\0\x02' + guitar + bytes(6) + tempo + bytes(4) + items(section) + bytes(16)


def overture():
    # Version 4, two grouped staves. The second is silent. Time is in
    # ticks (480 per quarter); line ends use units (256 per quarter).
    def chunk(name, data):
        return pack('>4sI', name, len(data)) + data

    def item(kind, data, tick=0):
        return pack('>HB3xHH2x', 16 + len(data), kind, tick, tick * 256 // 480) + data

    def chord(tick, *marks, tied=False, triplet=False):
        rhythm = bytes([3, 2, 0, 4]) if triplet else bytes([0, 0, 0, 3])
        note = bytes([0, 16 if tied else 0, 0, 0x12, 0, 255, 0, 68, 80]) + bytes(7)
        data = rhythm + bytes([128, 0, 0, 1]) + note
        for mark in marks:
            data += pack('>HB37x', 40, mark)
        return item(0x70, data, tick)

    def cell(*rows):
        return chunk(b'BDAT', pack('>H', len(rows)) + b''.join(rows))

    data = chunk(b'OVSC', b'\x04' + bytes(127))
    data += b'TRKL\x00\x02' + chunk(b'TRAK', b'Keys' + bytes(316)) * 2
    data += b'PAGL\x00\x01' + chunk(b'PAGE', bytes(42))
    data += b'LINL\x00\x01' + chunk(b'LINE', pack('>6xH14x', 2))
    data += chunk(b'STAF', bytes(52) + bytes([1, 1]) + bytes(38)) + chunk(b'STAF', bytes(92))
    data += b'BARL\x00\x02' + chunk(b'MEAS', bytes(9) + b'\x01' + bytes(18)) * 2
    for sign in (7, 6):  # Fine, D.C. al Fine
        data += chunk(b'COND', pack('>HBB34x', 1, 4, 4) + item(0x31, bytes([sign]) + bytes(35)))
    data += cell(chord(0, 0x0f, 0x28, tied=True), chord(480, 0x2a), chord(960, 0x1e), chord(1440, 0x29, 0x1f),
                 item(0x14, bytes([0, 0, 4]) + bytes(5)),  # dynamic
                 item(0x11, pack('>4xHBB8x', 0x489, 1, 0)),  # harmony
                 item(0x18, bytes(20) + b'la'), item(0x1d, pack('>B31xHc6x', 0x22, 1, b'A')),
                 item(0x13, pack('>10xH', 768)), item(0x1b, pack('>B7xH56x', 128, 768)),
                 item(0x19, pack('>B9xH', 12, 1440)))
    data += cell(chord(0), chord(480), chord(960), *(chord(t, triplet=True) for t in (1440, 1600, 1760)))
    return data + cell() * 2 + bytes(4)


def tied_drums():
    # Pedal hi-hat sorts above the other two by pitch, below them on
    # the staff. Alternate the chord containing that untied note.
    kit = {38: ('Acoustic Snare', 'C5'), 41: ('Low Floor Tom', 'F4'), 44: ('Pedal Hi-Hat', 'D4')}
    instruments = ''.join(f'<score-instrument id="P1-I{p}"><instrument-name>{name}</instrument-name>'
                          f'</score-instrument>' for p, (name, _) in kit.items())
    midi = ''.join(f'<midi-instrument id="P1-I{p}"><midi-channel>10</midi-channel>'
                   f'<midi-unpitched>{p + 1}</midi-unpitched></midi-instrument>' for p in kit)
    bars = []
    for bar, extra in enumerate(('start', 'stop'), 1):
        notes = []
        for side in ('start', 'stop'):
            for p, (_, (step, octave)) in kit.items():
                if p == 44 and side != extra:
                    continue
                chord = '' if p == 38 else '<chord/>'
                tie = '' if p == 44 else f'<tie type="{side}"/>'
                mark = '' if p == 44 else f'<notations><tied type="{side}"/></notations>'
                notes.append(f'<note>{chord}<unpitched><display-step>{step}</display-step>'
                             f'<display-octave>{octave}</display-octave></unpitched><duration>2</duration>'
                             f'{tie}<instrument id="P1-I{p}"/><type>half</type>{mark}</note>')
        bars.append(f'<measure number="{bar}"><attributes><divisions>1</divisions>'
                    '<time><beats>4</beats><beat-type>4</beat-type></time>'
                    '<clef><sign>percussion</sign><line>2</line></clef></attributes>' + ''.join(notes) + '</measure>')
    return ('<score-partwise version="4.0"><part-list><score-part id="P1"><part-name>Drums</part-name>'
            + instruments + midi + '</score-part></part-list><part id="P1">' + ''.join(bars) + '</part></score-partwise>').encode()


def repeat_tie():
    # The stop precedes its start in file order. Each half belongs to
    # one end of the jump, on the same fret counted from the capo.
    tuning = ''.join(f'<staff-tuning line="{i}"><tuning-step>{step}</tuning-step>'
                     f'<tuning-octave>{octave}</tuning-octave></staff-tuning>'
                     for i, (step, octave) in enumerate(zip('EADGBE', '223334'), 1))

    def note(side):
        return ('<note><pitch><step>B</step><octave>2</octave></pitch><duration>4</duration><type>whole</type>'
                f'<notations><tied type="{side}"/><technical><string>6</string><fret>3</fret></technical></notations></note>')

    return f'''<score-partwise version="4.0"><part-list><score-part id="P1"><part-name>Guitar</part-name>
</score-part></part-list><part id="P1"><measure number="1"><attributes><divisions>1</divisions>
<time><beats>4</beats><beat-type>4</beat-type></time><clef><sign>TAB</sign></clef>
<staff-details><staff-lines>6</staff-lines>{tuning}<capo>4</capo></staff-details></attributes>
{note('stop')}</measure><measure number="2">{note('start')}<barline location="right"><repeat direction="backward"/>
</barline></measure></part></score-partwise>'''.encode()


EXTRA = {
    'tied-drums.musicxml': tied_drums,
    'repeat-tie.musicxml': repeat_tie,
    'marks.ove': overture,
    'mute.ptb': lambda: powertab(muted=True),
    'signs.capx': capella,
    'swing.gp': guitar_pro,
    'section.ptb': powertab,
    'title.kar': karaoke,
    'melody.sgu': melody,
    'endings.mnx': mnx,
    'line.mei': lambda: b'''<mei xmlns="http://www.music-encoding.org/ns/mei" meiversion="5.1+basic">
<meiHead/><music><body><mdiv><score><scoreDef meter.count="4" meter.unit="4"><staffGrp>
<staffDef n="1" lines="5" clef.shape="G" clef.line="2"/></staffGrp></scoreDef><section>
<measure n="1"><staff n="1"><layer n="1"><note pname="c" oct="4" dur="2"/>
<note pname="d" oct="4" dur="2"/></layer></staff>
<dir extender="true" staff="1" tstamp="1" tstamp2="0m+3">sul G</dir></measure>
</section></score></mdiv></body></music></mei>''',
    'directions.musicxml': lambda: b'''<score-partwise version="4.0"><part-list><score-part id="P1">
<part-name>Music</part-name></score-part></part-list><part id="P1"><measure number="1">
<attributes><divisions>1</divisions><time><beats>4</beats><beat-type>4</beat-type></time></attributes>
<direction><direction-type><segno/></direction-type></direction>
<direction><direction-type><other-direction smufl="miscEyeglasses"/></direction-type></direction>
<direction placement="above"><direction-type><words>rit.</words></direction-type></direction>
<direction><direction-type><words>R</words></direction-type></direction>
<note><pitch><step>C</step><octave>4</octave></pitch><duration>4</duration><type>whole</type></note>
<direction><direction-type><words>D.S.</words></direction-type><sound dalsegno="1"/></direction>
</measure></part></score-partwise>''',
    'two.abc': lambda: b'X:1\nT:Two\nM:4/4\nL:1/4\nK:G\nC-C E z|\nw: la la\n',
    'lines.bstext': lambda: b'''title Lines
key 1
tempo 96
part Piano
1.1.1 !mf C4/4~ C4/4 D4/4@staccato R/4
w1: la la |
2.1.1 C4+E4/2@arp@cresc@pedal E4/2@end-hairpin@end-pedal
3.1.1 C4/4@slur@trill-line D4/4@end-slur@end-trill-line G4/2@8va@end-8va
4.1.1 D4/2@gliss(D4,G4) G4/2@turn
''',
}


def supplements(directory, root):
    for name, make in EXTRA.items():
        path = directory / name
        path.write_bytes(make())
        yield str(path)
    yield from map(str, sorted((Path(__file__).resolve().parents[2] / 'pkg/angka/tests').glob('*.angka')))
    swing = root / 'midi/tests/midiimport_data/swing_clef.mid'
    if swing.is_file():
        yield str(swing)
    # The GP5 header ends with 19 unsigned bar numbers for navigation
    # signs. Turn the first unused coda into a sign on the first bar.
    source = root / 'guitarpro/tests/data/basic-bend.gp5'
    if source.is_file():
        data = source.read_bytes()
        empty = b'\xff' * 38
        if data.count(empty) != 1:
            raise ValueError(f'expected one empty GP5 navigation table in {source}')
        path = directory / 'coda.gp5'
        path.write_bytes(data.replace(empty, b'\x01\x00' + empty[2:]))
        yield str(path)
