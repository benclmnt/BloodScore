#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Writes random but well-formed scores, lays them out by both programs and shows which differ.

    tools/random_scores.py SEED [COUNT] [FEATURE ...]     COUNT scores (default 300), each with these or a few random FEATURES
    tools/random_scores.py SEED shrink ID ...             takes all away from scores of that run that isn't needed to differ

The same seed makes the same scores. They stay in out/rnd/SEED/s with drawdata in r (reference) and c (ours), those that
were shrunk in out/rnd/SEED/small. REUSE=1 keeps the reference's output of the last run with this seed, BSCORE is the
program to check.
"""
import collections, glob, importlib.util, json, os, random, re, shutil, subprocess, sys
from fractions import Fraction as F

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
spec = importlib.util.spec_from_file_location("dd", os.path.join(ROOT, "tools/drawdiff.py"))
dd = importlib.util.module_from_spec(spec); spec.loader.exec_module(dd)
MSCORE = os.environ.get("MSCORE", os.path.join(dd.REFERENCE, "MuseScore 4.app/Contents/MacOS/mscore"))
BSCORE = os.environ.get("BSCORE", os.path.join(ROOT, "app/bscore/bscore"))

FEATURES = """accid arpeggio artic breath chords cross dots dyn fermata fingering grace hairpin harmony keys lyrics ornament
    ottava pedal repeat rests slurs staves stems tempo text ties tremolo tuplets voices""".split()
# Tremolos of two chords, those of eighths within beams as well, and small staves, chords and notes. Only by name, so that seeds
# without them go on making the same scores. `tab` is a guitar's tablature, `linked` below its notes; `bends` and `guitar` lines go
# with those. `drums` is a drum set.
# `barlines` go with `voltas` and line breaks, `moved` are elements that the user dragged, hid or let collide.
NAMED = ["pairs", "beamed-pairs", "small", "tab", "linked", "bends", "guitar", "drums", "clefs", "voltas", "trills", "gliss", "figures", "marks", "jumps", "frets", "barlines"
    , "moved", "textlines", "techniques"]
NATURAL = {0: 14, 2: 16, 4: 18, 5: 13, 7: 15, 9: 17, 11: 19}
ALTERED = {1: (21, 9), 3: (23, 11), 6: (20, 8), 8: (22, 10), 10: (24, 12)}
LENGTHS = {F(1, 2): "half", F(1, 4): "quarter", F(1, 8): "eighth", F(1, 16): "16th"}
STRINGS = [64, 59, 55, 50, 45, 40]
# Pitch, head, line, voice, stem and name.
DRUMS = [(36, "normal", 7, 1, 2, "Bass Drum"), (38, "normal", 3, 0, 1, "Snare"), (42, "cross", -1, 0, 1, "Hi-Hat"), (46, "xcircle", -1, 0, 1, "Open Hi-Hat")
         , (49, "cross", -2, 0, 1, "Crash"), (41, "normal", 5, 0, 1, "Floor Tom"), (48, "normal", 1, 0, 1, "High Tom"), (44, "cross", 9, 1, 2, "Pedal Hi-Hat")]
TABS = {"tab6StrSimple": (1, 0, 0, 0, 1), "tab6StrCommon": (0, 0, 0, 0, 1), "tab6StrFull": (0, 0, 1, 1, 0)}
BAR_REST = "<Rest><durationType>measure</durationType><duration>4/4</duration></Rest>"


class Event:
    """A chord or rest: `before` it in its voice, `inside` it, its notes and what is on each."""
    def __init__(self, at, value, dots=0, tuplet=None):
        self.at, self.value, self.dots, self.tuplet = at, value, dots, tuplet
        self.length = value * F(2, 3) if tuplet is not None else value * F(3, 2) if dots else value
        self.before, self.inside, self.lyrics, self.notes, self.on_notes = "", "", "", [], []
        # Which chord of a tremolo it is, 1 or 2.
        self.pair = 0


def place(a, b):
    """From event `a` to `b`, in bars of 4/4 as `Location` counts them."""
    bars, rest = b.at // 1 - a.at // 1, b.at % 1 - a.at % 1
    return (f"<measures>{bars}</measures>" if bars else "") + (f"<fractions>{rest}</fractions>" if rest else "")


class Maker:
    def __init__(self, seed, features):
        self.r = random.Random(seed)
        self.on = set(features or self.r.sample(FEATURES, self.r.randint(3, 7)))
        self.pieces = 0

    def some(self, feature, chance): return feature in self.on and self.r.random() < chance

    def piece(self, *parts):
        """Marks parts of the score that can only go together."""
        self.pieces += 1
        return [f"<!--{self.pieces}-->{x}<!--/{self.pieces}-->" for x in parts]

    def one(self, x): return self.piece(x)[0]

    def note(self, low, high, used):
        while True:
            pitch = self.r.randint(low, high)
            if pitch in used: continue
            if pitch % 12 in NATURAL: return pitch, NATURAL[pitch % 12]
            if self.some("accid", .5): return pitch, self.r.choice(ALTERED[pitch % 12])

    def plucked(self, count, voice=0):
        """Notes on strings beside each other, with what the file says of each."""
        # Two voices have strings of their own.
        low, high = (0, 6) if "voices" not in self.on else (3, 6) if voice else (0, 3)
        first, hand = self.r.randrange(low, high), self.r.choice([0, 0, 2, 5, 7, 9])
        out = []
        for s in range(first, min(high, first + count)):
            fret = self.r.randint(hand, hand + 4)
            out.append(self.fretted(s, fret))
        return out

    def fretted(self, s, fret):
        pitch = STRINGS[s] + fret
        return pitch, NATURAL.get(pitch % 12) or ALTERED[pitch % 12][0], f"<fret>{fret}</fret><string>{s}</string>"

    def hit(self, count, voice):
        mine = [d for d in DRUMS if d[3] == voice]
        return [(d[0], NATURAL.get(d[0] % 12) or ALTERED[d[0] % 12][0], f"<head>{d[1]}</head>") for d in self.r.sample(mine, min(count, len(mine)))]

    def bend(self, chords):
        """Bends between notes that follow each other, and slight ones."""
        def line(kind, a, b):
            return self.piece(f'<Spanner type="GuitarBend"><GuitarBend><guitarBendType>{kind}</guitarBendType></GuitarBend><next><location>{place(a, b)}</location></next></Spanner>'
                              , f'<Spanner type="GuitarBend"><prev><location>{place(b, a)}</location></prev></Spanner>')
        up = {}
        for k, a in enumerate(chords):
            if len(a.notes) > 1 and self.r.random() < .7: continue
            n = self.r.randrange(len(a.notes))
            if self.some("bends", .1) and not a.on_notes[n]:
                x, y = line(3, a, a); a.on_notes[n] += x + y
            elif k + 1 < len(chords) and self.some("bends", .4):
                b = chords[k + 1]
                if b.at != a.at + a.length or len(b.notes) > 1 or b.on_notes[0] or "Tie" in a.on_notes[n]: continue
                by = self.r.choice([1, 2, 2, 3] if not up.get(k) else [-up[k], -up[k], 1])
                pitch = a.notes[n][0] + by
                b.notes = [(pitch, NATURAL.get(pitch % 12) or ALTERED[pitch % 12][0]) + a.notes[n][2:3]]
                x, y = line(0, a, b); a.on_notes[n] += x; b.on_notes[0] += y
                up[k + 1] = up.get(k, 0) + by

    def bar(self, at):
        end = at + 1
        while at < end:
            fits = [d for d in LENGTHS for _ in range({F(1, 2): 1, F(1, 4): 3, F(1, 8): 4, F(1, 16): 2}[d])
                    if at + d <= end and at % d == 0]
            d = self.r.choice(fits)
            if d >= F(1, 8) and at + d * F(3, 2) <= end and self.some("dots", .25): new = [Event(at, d, dots=1)]
            elif d >= F(1, 4) and self.some("tuplets", .2): new = [Event(at + k * d / 3, d / 2, tuplet=k) for k in range(3)]
            else: new = [Event(at, d)]
            yield from new
            at = new[-1].at + new[-1].length

    def lines(self, events, feature, chance, reach, kind, inner="", inside=False):
        k = 0
        while k < len(events) - 1:
            if self.some(feature, chance):
                end = min(len(events) - 1, k + self.r.randint(1, reach))
                a, b = events[k], events[end]
                x, y = self.piece(f'<Spanner type="{kind}"><{kind}>{inner and inner()}</{kind}><next><location>{place(a, b)}</location></next></Spanner>'
                                  , f'<Spanner type="{kind}"><prev><location>{place(b, a)}</location></prev></Spanner>')
                if inside: a.inside += x; b.inside = y + b.inside
                else: a.before += x; b.before = y + b.before
                k = end
            k += 1

    def voice(self, bars, staff, voice, low, high):
        """The XML of each bar of a voice."""
        r, pick, first = self.r, self.r.choice, voice == 0
        whole = [voice and r.random() < .4 or self.some("rests", .1) for _ in range(bars)]
        events = [e for b in range(bars) if not whole[b] for e in self.bar(F(b))]
        for e in events:
            if self.some("rests", .15): continue
            if self.on & {"tab", "linked", "drums"}:
                count = pick([1, 1, 2, 3, 4]) if "chords" in self.on else 1
                e.notes = sorted(self.hit(count, voice) if "drums" in self.on else self.plucked(count, voice))
                continue
            middle = r.randint(low, high)
            for _ in range(pick([1, 1, 2, 3, 4]) if "chords" in self.on else 1):
                e.notes.append(self.note(max(low, middle - 8), min(high + 1, middle + 8), [n[0] for n in e.notes]))
            e.notes.sort()
        chords = [e for e in events if e.notes]
        for e in chords: e.on_notes = [""] * len(e.notes)
        for a, b in zip(chords, chords[1:]):
            if b.at != a.at + a.length or not self.some("ties", .25): continue
            b.notes, b.on_notes = list(a.notes), [""] * len(a.notes)
            for k in range(len(a.notes)):
                x, y = self.piece(f'<Spanner type="Tie"><Tie/><next><location>{place(a, b)}</location></next></Spanner>'
                                  , f'<Spanner type="Tie"><prev><location>{place(b, a)}</location></prev></Spanner>')
                a.on_notes[k] += x; b.on_notes[k] += y
        if "bends" in self.on: self.bend(chords)
        k = 0
        while k + 1 < len(events):
            a, b = events[k], events[k + 1]
            k += 1
            if not (a.notes and b.notes and a.value == b.value <= F(1, 4) and (a.value >= F(1, 8) or "beamed-pairs" in self.on) and a.at // 1 == b.at // 1 and not a.dots | b.dots
                    and a.tuplet is None and b.tuplet is None and self.some("pairs", .6)): continue
            a.pair, b.pair = 1, 2
            k += 1
        self.lines(chords, "slurs", .25, 6, "Slur", inside=True)
        if "guitar" in self.on:
            self.lines(chords, "guitar", .15, 3, "HammerOnPullOff", inside=True)
            if first:
                for kind in ["LetRing", "PalmMute"]: self.lines(events, "guitar", .06, 5, kind)
                self.lines(events, "guitar", .06, 3, "Vibrato", lambda: f'<subtype>{pick(["guitarVibrato", "guitarVibratoWide", "vibratoSawtooth"])}</subtype>')
        if first:
            self.lines(events, "hairpin", .15, 5, "HairPin", lambda: f"<subtype>{r.randrange(4)}</subtype>")
            self.lines(events, "ottava", .06, 8, "Ottava", lambda: f'<subtype>{pick(["8va", "8vb", "15ma"])}</subtype>')
            self.lines(events, "pedal", .08, 8, "Pedal", lambda: "<endHookType>1</endHookType><beginText>&lt;sym&gt;keyboardPedalPed&lt;/sym&gt;</beginText>")
            self.lines(events, "trills", .1, 4, "Trill", lambda: f'<subtype>{pick(["trill", "upprall", "downprall", "prallprall"])}</subtype><Ornament><subtype>ornamentTrill</subtype></Ornament>')
            self.lines(events, "textlines", .07, 6, "TextLine", lambda: f'{pick(["", "<placement>below</placement>"])}<endHookType>{r.randrange(3)}</endHookType><beginText>{pick(["VII", "sul G", ""])}</beginText>')
            if staff == 0: self.lines(events, "textlines", .07, 8, "GradualTempoChange", lambda: pick(["<tempoChangeType>ritardando</tempoChangeType><beginText>rit.</beginText>", "<tempoChangeType>accelerando</tempoChangeType><beginText>accel.</beginText>"]))
        for a, b in zip(chords, chords[1:]):
            if b.at == a.at + a.length and not (a.on_notes[-1] or b.on_notes[-1]) and self.some("gliss", .25):
                x, y = self.piece(f'<Spanner type="Glissando"><Glissando><subtype>{r.randrange(2)}</subtype><text>gliss.</text></Glissando><next><location>{place(a, b)}</location></next></Spanner>'
                                  , f'<Spanner type="Glissando"><prev><location>{place(b, a)}</location></prev></Spanner>')
                a.on_notes[-1] += x; b.on_notes[-1] += y
        for e in events: self.decorate(e, staff, first)
        if first:
            goes_on = False
            for e in chords:
                if not self.some("lyrics", .8): continue
                was, goes_on = goes_on, r.random() < .35
                part = {(0, 1): "begin", (1, 1): "middle", (1, 0): "end"}.get((was, goes_on), "single")
                e.lyrics = self.one(f'<Lyrics><syllabic>{part}</syllabic><text>{pick("a o la glo sing through strength".split())}</text></Lyrics>')
        out = ["" if not w else BAR_REST for w in whole]
        for e in events: out[int(e.at // 1)] += self.xml(e, staff, voice)
        return out

    def decorate(self, e, staff, first):
        pick, one = self.r.choice, self.one
        def before(feature, chance, xml):
            if self.some(feature, chance): e.before += one(xml())
        if first:
            before("dyn", .12, lambda: f'<Dynamic><subtype>{pick(["pp", "p", "mf", "ff", "sfz"])}</subtype></Dynamic>')
            before("harmony", .15, lambda: f'<Harmony><harmonyInfo><name>{pick(["", "m7", "maj7", "7", "sus4"])}</name><root>{self.r.randint(9, 20)}</root></harmonyInfo></Harmony>')
            if staff == 0: before("tempo", .05, lambda: f'<Tempo><tempo>2</tempo><text>{pick(["Allegro", "a tempo", "Presto"])}</text></Tempo>')
        before("text", .08, lambda: f'<StaffText>{pick(["", "<placement>below</placement>"])}<text>{pick(["pizz.", "arco", "dolce cantabile"])}</text></StaffText>')
        if first:
            # At the start of a measure the program puts a clef before the bar line.
            if e.at % 1: before("clefs", .08, lambda: (lambda c: f"<Clef><concertClefType>{c}</concertClefType><transposingClefType>{c}</transposingClefType></Clef>")(pick(["F", "G", "C3", "C4", "G8vb"])))
            before("figures", .25, lambda: f"<FiguredBass><ticks>{e.length}</ticks><text>{pick(['6', '6 4', '#', '7 b5', '4 3'])}</text></FiguredBass>".replace(" 4", "\n4").replace(" 3", "\n3").replace(" b", "\nb"))
            before("frets", .15, lambda: "<FretDiagram>" + pick(["", "<Harmony><harmonyInfo><root>14</root></harmonyInfo></Harmony>"]) + "<fretDiagram>"
                   + "".join(f'<string no="{k}">{pick(["<marker>cross</marker>", "<marker>circle</marker>", f"""<dot fret="{self.r.randint(1, 4)}">normal</dot>"""])}</string>' for k in range(6)) + "</fretDiagram></FretDiagram>")
            before("techniques", .1, lambda: pick(["<PlayTechAnnotation><text>pizz.</text></PlayTechAnnotation>", "<Expression><text><i>sub.</i></text></Expression>", "<Expression><text>espressivo</text></Expression>"
                                                   , "<Sticking><text>R</text></Sticking>", "<Sticking><text>L</text></Sticking>"]))
            if staff == 0:
                before("marks", .06, lambda: f"<RehearsalMark><text>{pick('ABCDE')}</text></RehearsalMark>")
                before("marks", .05, lambda: f"<SystemText><text>{pick(['Solo', 'with feeling'])}</text></SystemText>")
        before("fermata", .06, lambda: "<Fermata><subtype>fermataAbove</subtype></Fermata>")
        if not e.notes: return
        if self.some("artic", .3):
            sign = pick("articStaccato articAccent articTenuto articMarcato articStaccatissimo articTenutoStaccato".split()) + "Above"
            e.inside += one(f'<Articulation><subtype>{pick([sign] * 6 + ["stringsUpBow"])}</subtype></Articulation>')
        if self.some("techniques", .06): e.inside += one(f"<ChordLine><subtype>{self.r.randint(1, 4)}</subtype>{pick(['', '<straight>1</straight>', '<straight>1</straight><wavy>1</wavy>'])}</ChordLine>")
        if self.some("stems", .1): e.inside += one(f'<StemDirection>{pick(["up", "down"])}</StemDirection>')

    def xml(self, e, staff, voice):
        pick, one = self.r.choice, self.one
        x = e.before
        if e.tuplet == 0:
            x += f"<Tuplet><normalNotes>2</normalNotes><actualNotes>3</actualNotes><baseNote>{LENGTHS[e.value]}</baseNote><Number><style>tuplet</style><text>3</text></Number></Tuplet>"
        value = f'{"<dots>1</dots>" if e.dots else ""}<durationType>{LENGTHS[e.value * (2 if e.pair else 1)]}</durationType>'
        if e.pair: value += f"<duration>{e.value}</duration>"
        if e.notes:
            top = e.notes[-1][0]
            if self.some("grace", .12):
                kind, ty = pick([("acciaccatura", "eighth"), ("appoggiatura", "16th")])
                graces = [self.plucked(1, voice)[0] if self.on & {"tab", "linked"} else self.hit(1, voice)[0] if "drums" in self.on else self.note(top - 5, top + 5, []) for _ in range(pick([1, 1, 2, 3]))]
                x += "".join(one(f"<Chord><durationType>{ty}</durationType><{kind}/><Note><pitch>{p}</pitch><tpc>{t}</tpc>{"".join(more)}</Note></Chord>") for p, t, *more in graces)
            move = one("<staffMove>-1</staffMove>") if staff and not voice and (e.value < F(1, 4) or e.pair) and self.some("cross", .3) else ""
            small = one("<small>1</small>") if self.some("small", .15) else ""
            x += f"<Chord>{small}{move}{value}{e.lyrics}{e.inside}"
            for (pitch, tpc, *more), on in zip(e.notes, e.on_notes):
                if self.some("fingering", .15): on += one(f"<Fingering><text>{self.r.randint(1, 5)}</text></Fingering>")
                if self.some("small", .08): on += one("<small>1</small>")
                x += f"<Note>{on}<pitch>{pitch}</pitch><tpc>{tpc}</tpc>{''.join(more)}</Note>"
            if self.some("ornament", .1): x += one(f'<Ornament><subtype>ornament{pick(["Trill", "Turn", "Mordent"])}</subtype><intervalAbove>second,{pick(["minor", "major"])}</intervalAbove></Ornament>')
            if self.some("arpeggio", .12): x += one(f"<Arpeggio><subtype>{self.r.randrange(6)}</subtype></Arpeggio>")
            if e.pair == 1: x += f'<TremoloTwoChord><subtype>{pick(["c8", "c16", "c32"])}</subtype></TremoloTwoChord>'
            elif self.some("tremolo", .1) and not e.pair: x += one(f'<TremoloSingleChord><subtype>{pick(["r8", "r16", "r32"])}</subtype></TremoloSingleChord>')
            x += "</Chord>"
        else: x += f"<Rest>{value}</Rest>"
        if e.tuplet == 2: x += "<endTuplet/>"
        if self.some("breath", .05): x += one("<Breath><symbol>breathMarkComma</symbol></Breath>")
        return x

    def score(self):
        r = self.r
        bars, staves = r.choice([3, 4, 6, 8]), 2 if self.on & {"staves", "cross"} else 1
        repeat = r.randrange(bars) if "repeat" in self.on else -1
        keys = {b: self.piece(*[f"<KeySig><concertKey>{r.randint(-5, 5)}</concertKey></KeySig>"])[0] for b in range(1, bars) if self.some("keys", .25)}
        signs, lines, voltas = {}, {}, []
        for b in range(bars):
            if self.some("jumps", .3): signs[b] = self.one(r.choice(["<Marker><style>repeat_left</style><text><sym>segno</sym></text><label>segno</label><markerType>segno</markerType></Marker>"
                , "<Marker><style>repeat_left</style><text><sym>coda</sym></text><label>codab</label><markerType>codab</markerType></Marker>", "<Marker><style>repeat_right</style><text>Fine</text><label>fine</label><markerType>fine</markerType></Marker>"
                , "<Jump><style>repeat_right</style><text>D.C. al Fine</text><jumpTo>start</jumpTo><playUntil>fine</playUntil><continueAt></continueAt></Jump>"
                , "<Jump><style>repeat_right</style><text>D.S. al Coda</text><jumpTo>segno</jumpTo><playUntil>coda</playUntil><continueAt>codab</continueAt></Jump>"]))
            if self.some("barlines", .2): signs[b] = signs.get(b, "") + self.one(f"<LayoutBreak><subtype>{r.choice(['line', 'line', 'page', 'section'])}</subtype></LayoutBreak>")
            if b + 1 < bars and self.some("barlines", .3): lines[b] = self.one(f"<BarLine><subtype>{r.choice(['double', 'dashed', 'dotted', 'heavy', 'end', 'start-repeat', 'end-repeat'][:5])}</subtype></BarLine>")
        if "voltas" in self.on and bars > 3:
            b = r.randrange(1, bars - 2)
            signs[b] = signs.get(b, "") + "<endRepeat>2</endRepeat>"
            for k in range(2):
                voltas.append((b + k, f'<Spanner type="Volta"><Volta><endHookType>{1 - k}</endHookType><beginText>{k + 1}.</beginText><endings>{k + 1}</endings></Volta><next><location><measures>1</measures></location></next></Spanner>'))
        parts, music = "", ""
        if self.on & {"tab", "linked", "drums"}: staves = 1
        for staff in range(staves):
            low, high = (38, 64) if staff else (57, 84)
            ranges = [(low + 8, high), (low, high - 10)] if "voices" in self.on else [(low, high)]
            voices = [self.voice(bars, staff, v, *ranges[v]) for v in range(len(ranges))]
            parts += (f'<Staff id="{staff + 1}"><StaffType group="pitched"><name>stdNormal</name>{self.one("<small>1</small>") if self.some("small", .4) else ""}</StaffType>'
                      + ('<bracket type="1" span="2" col="0" visible="1"/><barLineSpan>1</barLineSpan>' if staves == 2 and not staff else "")
                      + ("<defaultClef>F</defaultClef>" if staff else "") + "</Staff>")
            music += f'<Staff id="{staff + 1}">'
            for b in range(bars):
                head = keys.get(b, "") + ("<TimeSig><sigN>4</sigN><sigD>4</sigD></TimeSig>" if b == 0 else "")
                music += "<Measure>" + ("<startRepeat/><endRepeat>2</endRepeat>" if b == repeat else "") + (signs.get(b, "") if staff == 0 else "")
                if staff == 0: head += "".join(f'<Spanner type="Volta"><prev><location><measures>-1</measures></location></prev></Spanner>' for a, _ in voltas if a + 1 == b) + "".join(x for a, x in voltas if a == b)
                line = lines.get(b, "")
                music += "".join(f'<voice>{"" if v else head}{x[b]}{"" if v else line}</voice>' for v, x in enumerate(voices)) + "</Measure>"
            music += "</Staff>"
        if "moved" in self.on: music = self.moved(music)
        if "drums" in self.on: return self.drums(music)
        if self.on & {"tab", "linked"}: return self.guitar(music)
        clef = '<clef staff="2">F</clef>' if staves == 2 else ""
        return ('<?xml version="1.0"?><museScore version="4.70"><Score><Division>480</Division>'
                f'<Part id="1">{parts}<trackName>Piano</trackName><Instrument id="piano"><trackName>Piano</trackName>{clef}</Instrument></Part>{music}</Score></museScore>')


    def moved(self, music):
        """Some elements where the user dragged them, hidden, or where they are without automatic placement."""
        def change(m):
            if not self.some("moved", .3): return m[0]
            how = [f'<offset x="{self.r.randint(-20, 20) / 10}" y="{self.r.randint(-40, 40) / 10}"/>', "<visible>0</visible>", "<autoplace>0</autoplace>"]
            return m[0] + self.r.choice(how[:1] * 3 + how[1:])
        kinds = "Dynamic|StaffText|Tempo|Fermata|Articulation|Fingering|Harmony|Lyrics|RehearsalMark|SystemText|FiguredBass|Expression|Rest|Ornament|FretDiagram|Sticking"
        return re.sub(rf"<({kinds})>", change, music)

    def drums(self, music):
        kit = "".join(f'<Drum pitch="{p}"><head>{h}</head><line>{l}</line><voice>{v}</voice><name>{n}</name><stem>{s}</stem></Drum>' for p, h, l, v, s, n in DRUMS)
        return self.whole(f'<Staff id="1"><StaffType group="percussion"><name>perc5Line</name><keysig>0</keysig></StaffType><defaultClef>PERC</defaultClef></Staff><trackName>Drumset</trackName>'
                          f'<Instrument id="drumset"><trackName>Drumset</trackName><useDrumset>1</useDrumset>{kit}<clef>PERC</clef></Instrument>', music)

    def guitar(self, music):
        name = self.r.choice(sorted(TABS))
        stemless, durations, through, rests, above = TABS[name]
        tab = (f'<StaffType group="tablature"><name>{name}</name><lines>6</lines><lineDistance>1.5</lineDistance><stemless>{stemless}</stemless><timesig>{1 - stemless}</timesig><durations>{durations}</durations>'
               f'<fretUseTextStyle>0</fretUseTextStyle><fretPresetIdx>0</fretPresetIdx><fretFontSize>9</fretFontSize><linesThrough>0</linesThrough><minimStyle>{1 - stemless}</minimStyle><onLines>1</onLines>'
               f'<showRests>{rests}</showRests><stemsDown>{above}</stemsDown><stemsThrough>{through}</stemsThrough><upsideDown>0</upsideDown><useNumbers>1</useNumbers></StaffType>')
        staves = f'<Staff id="1">{tab}</Staff>'
        if "linked" in self.on:
            ids = iter(range(1, 100000))
            def named(m):
                k = next(ids)
                return f"{m[0]}<eid>{self.eid(k)}</eid>"
            top = re.sub(r"<(Chord|Note|Rest|Tie|Slur|GuitarBend|Articulation|StaffText|Tuplet)>", named, music.replace("<Tie/>", "<Tie></Tie>"))
            low = re.sub(r"<eid>([^<]*)</eid>", r"<linkedTo>\1</linkedTo>", top).replace('<Staff id="1">', '<Staff id="2">')
            music = top + low
            staves = (f'<Staff id="1"><eid>{self.eid(100001)}</eid><StaffType group="pitched"><name>stdNormal</name></StaffType><defaultClef>G8vb</defaultClef></Staff>'
                      f'<Staff id="2"><linkedTo>{self.eid(100001)}</linkedTo>{tab}<defaultClef>G8vb</defaultClef></Staff>')
        strings = "".join(f"<string>{p}</string>" for p in reversed(STRINGS))
        return self.whole(f'{staves}<trackName>Guitar</trackName><Instrument id="guitar-nylon"><trackName>Guitar</trackName><clef>G8vb</clef><StringData><frets>19</frets>{strings}</StringData></Instrument>', music)

    def eid(self, k):
        digits = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"
        x = ""
        while k: x, k = x + digits[k % 64], k // 64
        return f"{x}_{x}"

    def whole(self, part, music):
        return f'<?xml version="1.0"?><museScore version="4.70"><Score><Division>480</Division><Part id="1">{part}</Part>{music}</Score></museScore>'


def draw(folder, reuse=False):
    for program, out in ((MSCORE, "r"), (BSCORE, "c")):
        if out == "r" and reuse: continue
        shutil.rmtree(f"{folder}/{out}", ignore_errors=True)
        subprocess.run([program, "-F", "-t", "--diagnostic-gen-drawdata", folder + "/s", "--diagnostic-output", f"{folder}/{out}"], capture_output=True)


def differences(folder, name):
    """None without the reference's output, else what only one of the programs draws; without any, whether the order differs."""
    r, c = f"{folder}/r/{name}.json", f"{folder}/c/{name}.json"
    if not os.path.exists(r): return None
    if not os.path.exists(c): return ["no output"], False
    a, b = open(r).read(), open(c).read()
    if a == b: return [], False
    x, y = dd.primitives(json.loads(a)), dd.primitives(json.loads(b))
    lines = [sign + " " + re.sub(r"pen=.*?brush=\S+ (rule=0 )?", "", dd.show(*p)) for sign, s, t in (("-", x, y), ("+", y, x)) for p in dd.unmatched(s, t, .02)]
    return lines, not lines


def shrink(text, folder):
    """Takes pieces, then bars at the end, away as long as the programs differ."""
    def still(texts):
        shutil.rmtree(folder, ignore_errors=True); os.makedirs(folder + "/s")
        for k, t in enumerate(texts): open(f"{folder}/s/{k:03}.mscx", "w").write(t)
        draw(folder)
        return next((t for k, t in enumerate(texts) if (differences(folder, f"{k:03}") or [0])[0]), None)
    def without(keys):
        return re.sub(r"<!--(%s)-->.*?<!--/\1-->" % "|".join(keys), "", text, flags=re.S)
    size = 1 << 30
    while size:
        keys = re.findall(r"<!--(\d+)-->", text); keys = list(dict.fromkeys(keys))
        size = min(size, max(1, len(keys) // 2))
        found = still([without(keys[k:k + size]) for k in range(0, len(keys), size)]) if keys else None
        if found: text = found
        elif not keys or size == 1: break
        else: size //= 2
    while True:
        shorter = re.sub(r"<Measure>(?:(?!<Measure>).)*</Measure></Staff>", "</Staff>", text)
        if shorter.count("<Measure>") and "Spanner" not in "".join(re.findall(r"<Measure>(?:(?!<Measure>).)*</Measure></Staff>", text)) and still([shorter]): text = shorter
        else: break
    while True:
        if "<linkedTo>" in text: return text
        # Then whole bars of a voice.
        spots = [m.span(1) for m in re.compile(r"<voice>(?:<TimeSig>.*?</TimeSig>)?((?:(?!</?voice>).)*)</voice>").finditer(text, text.index("<Measure>")) if m[1] != BAR_REST and "Spanner" not in m[1]]
        found = still([text[:a] + BAR_REST + text[b:] for a, b in spots]) if spots else None
        if not found: return text
        text = found


def brief(text):
    """A score as short as can be read: a line for each voice of each bar."""
    out = []
    short = {"half": "h", "quarter": "q", "eighth": "e", "16th": "s", "measure": "bar"}
    for staff in re.findall(r"<Staff id=\"\d\">(?!<StaffType)(.*?)</Staff>", re.sub(r"<!--/?\d+-->", "", text), flags=re.S):
        for b, bar in enumerate(re.findall(r"<Measure>(.*?)</Measure>", staff)):
            for v in re.findall(r"<voice>(.*?)</voice>", bar):
                v = re.sub(r"<TimeSig>.*?</TimeSig>|<tpc>\d+</tpc>|<duration>4/4</duration>|<Number>.*?</Number>", "", v)
                v = re.sub(r"<durationType>(\w+)</durationType>", lambda m: short[m[1]], v)
                v = re.sub(r'<Spanner type="(\w+)"><prev>.*?</prev></Spanner>', r"\1) ", v)
                v = re.sub(r'<Spanner type="(\w+)"><\1>(.*?)</\1><next><location>(.*?)</location></next></Spanner>', r"\1(\2 \3 ", v)
                v = re.sub(r"<Note>(.*?)<pitch>(\d+)</pitch></Note>", r" \1\2", v)
                v = re.sub(r"</?(subtype|text|syllabic|location|harmonyInfo|concertKey)>", " ", v)
                v = re.sub(r"<Chord>(.*?)</Chord>", r"[\1]", v).replace("<Rest>", "r").replace("</Rest>", " ")
                out.append(f"{b}: " + re.sub(r" +", " ", re.sub(r"</\w+>", "", v)))
        out.append("--")
    return "\n".join(out[:-1])


def main():
    if len(sys.argv) < 2: sys.exit(__doc__)
    seed, rest = sys.argv[1], sys.argv[2:]
    folder = os.path.join(ROOT, "out/rnd", seed)
    if rest and rest[0] == "shrink":
        os.makedirs(folder + "/small", exist_ok=True)
        for i in rest[1:]:
            path = glob.glob(f"{folder}/s/{i}~*")[0]
            text = shrink(open(path).read(), f"{folder}/try-{i}")
            open(f"{folder}/small/{i}.mscx", "w").write(re.sub(r"<!--/?\d+-->", "", text))
            print("##", os.path.basename(path))
            print(brief(text), flush=True)
        return
    count = int(rest.pop(0)) if rest and rest[0].isdigit() else 300
    if not os.environ.get("REUSE"):
        shutil.rmtree(folder, ignore_errors=True); os.makedirs(folder + "/s")
        for i in range(count):
            m = Maker(f"{seed}-{i}", rest)
            text = m.score()
            open(f'{folder}/s/{i:04}~{"+".join(sorted(m.on))}.mscx', "w").write(text)
    draw(folder, bool(os.environ.get("REUSE")))
    total, bad, order, missing = collections.Counter(), collections.Counter(), 0, 0
    names = sorted(os.path.basename(f)[:-5] for f in glob.glob(folder + "/s/*.mscx"))
    for name in names:
        found = differences(folder, name)
        if found is None: missing += 1; continue
        features = name.split("~")[1].split("+"); total.update(features)
        order += found[1]
        if found[0]:
            bad.update(features + ["all"])
            print(f"{len(found[0]):6} {name}\n         {found[0][0][:170]}")
    print(f'{bad["all"]} of {len(names)} differ, {order} more only in their order ({missing} without a reference): '
          + " ".join(f"{k} {bad[k]}/{total[k]}" for k in sorted(total, key=lambda k: -bad[k] / total[k]) if bad[k]))


if __name__ == "__main__": main()
