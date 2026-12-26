#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Changes the content of vtest scores at random, lays them out by both programs and shows which differ.

    tools/mutate.py SEED [COUNT] [KIND ...]      COUNT variants (default 200) of KINDs of changes (default all but `more`, `extra` and `setup`)

A variant is one vtest score with K changes (K=1), each of a kind below, at a random place. The same seed makes the same
variants. The two programs run side by side, each once over all variants. Those that differ stay in out/mut/SEED/s with
drawdata in r (reference) and c (ours): `tools/drawdiff.py --check R C`. MATCH=regex picks the scores to start from,
FROM=dir takes those of MuseScore's tests in that directory of its source (`src`: all) instead, VERSION=3 those of version 3.x,
REAL=1 leaves out what nobody writes (see `unreal`), BSCORE the program to check, REUSE=1 keeps the reference's output of the last run with this seed.
"""
import collections, copy, glob, importlib.util, io, json, os, random, re, shutil, subprocess, sys, time, zipfile
import xml.etree.ElementTree as ET
from fractions import Fraction as F

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
spec = importlib.util.spec_from_file_location("dd", os.path.join(ROOT, "tools/drawdiff.py"))
dd = importlib.util.module_from_spec(spec); spec.loader.exec_module(dd)
MSCORE = os.environ.get("MSCORE", os.path.join(dd.REFERENCE, "MuseScore 4.app/Contents/MacOS/mscore"))
CORPUS = os.path.join(dd.REFERENCE, "src/vtest/scores")


def el(xml): return ET.fromstring(xml)


class Score:
    """A score file with what the changes look for: `chords` as (voice, index, chord)."""
    def __init__(self, path, r):
        self.r = r
        if path.endswith(".mscx"):
            inner = '<?xml version="1.0"?><container><rootfiles><rootfile full-path="x.mscx"/></rootfiles></container>'
            self.files = {os.path.basename(path): open(path, "rb").read(), "META-INF/container.xml": inner.encode()}
        else:
            with zipfile.ZipFile(path) as z: self.files = {n: z.read(n) for n in z.namelist() if not n.startswith("Thumbnails/")}
        self.name = next(n for n in self.files if n.endswith(".mscx") and "/" not in n)
        self.root = ET.fromstring(self.files[self.name])
        self.staves = self.root.find("Score").findall("Staff")
        self.measures = [m for s in self.staves for m in s.findall("Measure")]
        # Before 3.0 a measure has no voices of its own.
        self.chords = [(v, c) for m in self.measures for v in m.findall("voice") or [m] for c in v.findall("Chord")
                       if c.find("Note") is not None]

    def chord(self, ok=lambda c: True):
        """A random chord, as (voice, chord)."""
        found = [x for x in self.chords if ok(x[1])]
        if not found: raise LookupError
        return self.r.choice(found)

    def before(self, xml, first=False):
        """Puts an element at the tick of a random chord (for clefs of the first voice, where MuseScore has them all, and not on tablature)."""
        own = {id(c) for x in self.staves if x.find(".//fret") is None for m in x.findall("Measure") if m.find("voice") is not None for c in m.find("voice")} if first else None
        v, c = self.chord(lambda c: full(c) and (own is None or id(c) in own))
        v.insert(list(v).index(c), el(xml))

    def style(self, name, value):
        n = "score_style.mss"
        if n not in self.files:
            score = self.root.find("Score"); own = score.find("Style")
            if own is None: own = ET.Element("Style"); score.insert(0, own)
            for x in own.findall(name): own.remove(x)
            own.append(el("<%s>%s</%s>" % (name, value, name))); return
        text = self.files[n].decode()
        tag = "<%s>%s</%s>" % (name, value, name)
        text, k = re.subn("<%s>.*?</%s>" % (name, name), tag, text, count=1)
        self.files[n] = (text if k else text.replace("</Style>", tag + "</Style>", 1)).encode()

    def save(self, path, name):
        with zipfile.ZipFile(path, "w") as z:
            for n, data in self.files.items():
                if n == self.name: n, data = name + ".mscx", ET.tostring(self.root, encoding="utf-8", xml_declaration=True)
                if n == "META-INF/container.xml":
                    data = re.sub(rb'full-path="[^"/]*\.mscx"', b'full-path="%s.mscx"' % name.encode(), data)
                z.writestr(n, data)


GRACES = ("acciaccatura", "appoggiatura", "grace4", "grace16", "grace32", "grace8after", "grace16after", "grace32after")
def plain(c): return c.find("Spanner") is None and all(n.find("Spanner") is None for n in c.findall("Note"))
def full(c): return not any(c.find(g) is not None for g in GRACES)

def shift(c, r, moves=((7, 1), (-7, -1), (5, -1), (-5, 1), (12, 0), (-12, 0))):
    dp, dt = r.choice(moves)
    notes = c.findall("Note")
    if any(not 24 <= int(n.findtext("pitch")) + dp <= 108 or not 0 <= int(n.findtext("tpc", "14")) + dt <= 32 for n in notes): raise LookupError
    for n in notes:
        n.find("pitch").text = str(int(n.findtext("pitch")) + dp)
        for t in ("tpc", "tpc2"):
            if n.find(t) is not None: n.find(t).text = str(int(n.findtext(t)) + dt)
        for t in ("Accidental", "fret", "string", "head"):
            for x in n.findall(t): n.remove(x)


def pitch(s):
    shift(s.chord(plain)[1], s.r)
def rest(s):
    v, c = s.chord(lambda c: plain(c) and full(c))
    new = ET.Element("Rest")
    for t in ("BeamMode", "dots", "durationType", "duration"):
        if c.find(t) is not None: new.append(c.find(t))
    v[list(v).index(c)] = new
def articulation(s):
    k = s.r.choice("articStaccatoAbove articTenutoAbove articAccentAbove articMarcatoAbove articStaccatissimoAbove articAccentStaccatoBelow stringsUpBow stringsDownBow brassMuteClosed articSoftAccentAbove articStaccatoBelow articTenutoStaccatoAbove".split())
    s.chord()[1].append(el("<Articulation><subtype>%s</subtype></Articulation>" % k))
def ornament(s):
    k = s.r.choice("ornamentTrill ornamentTurn ornamentMordent ornamentShortTrill ornamentPrallMordent ornamentTurnInverted".split())
    s.chord(full)[1].append(el("<Ornament><subtype>%s</subtype></Ornament>" % k))
def fermata(s): s.before("<Fermata><subtype>%s</subtype></Fermata>" % s.r.choice(["fermataAbove", "fermataBelow", "fermataShortAbove"]))
def stem(s):
    c = s.chord()[1]
    for x in c.findall("StemDirection"): c.remove(x)
    c.insert(0, el("<StemDirection>%s</StemDirection>" % s.r.choice(["up", "down"])))
def accidental(s):
    n = s.r.choice(s.chord()[1].findall("Note"))
    for x in n.findall("Accidental"): n.remove(x)
    n.insert(0, el("<Accidental><role>1</role><subtype>%s</subtype>%s</Accidental>" % (s.r.choice(["accidentalSharp", "accidentalFlat", "accidentalNatural", "accidentalDoubleSharp", "accidentalDoubleFlat"]), s.r.choice(["", "<bracket>1</bracket>"]))))
def note(s):
    c = s.chord()[1]; n = c.findall("Note")[-1]
    dp, dt = s.r.choice([(2, 2), (1, -5), (4, 4), (7, 1), (-2, -2), (12, 0), (3, -3)])
    p, t = int(n.findtext("pitch")) + dp, int(n.findtext("tpc", "14")) + dt
    if n.find("fret") is not None or not 24 <= p <= 108 or not 0 <= t <= 32 or any(int(m.findtext("pitch")) == p for m in c.findall("Note")): raise LookupError
    new = el("<Note><pitch>%d</pitch><tpc>%d</tpc></Note>" % (p, t))
    c.insert(list(c).index(n) + (1 if dp > 0 else 0), new)
    notes = sorted(c.findall("Note"), key=lambda m: int(m.findtext("pitch"))); at = list(c).index(c.find("Note"))
    for m in notes: c.remove(m)
    for i, m in enumerate(notes): c.insert(at + i, m)
def dynamic(s): s.before("<Dynamic><subtype>%s</subtype>%s</Dynamic>" % (s.r.choice("p f mf ppp sfz fp".split()), s.r.choice(["", "", "<placement>above</placement>"])))
def text(s): s.before(s.r.choice(["<StaffText><text>dolce</text></StaffText>", "<SystemText><text>Solo ad lib.</text></SystemText>", "<Expression><text>cantabile</text></Expression>",
                                  "<Tempo><tempo>2</tempo><text><sym>metNoteQuarterUp</sym> = 120</text></Tempo>", "<RehearsalMark><text>B</text></RehearsalMark>", "<Sticking><text>R</text></Sticking>",
                                  "<StaffText><placement>below</placement><text>pizz.</text></StaffText>"]))
def harmony(s):
    x = "".join("<%s>%s</%s>" % (k, v, k) for k, v in s.r.choice([(("name", "m7"), ("root", 14)), (("name", "maj7"), ("root", 9)), (("root", 16), ("base", 20))]))
    s.before("<Harmony>%s</Harmony>" % ("<harmonyInfo>%s</harmonyInfo>" % x if float(s.root.get("version")) >= 4.6 else x))
def fingering(s): s.r.choice(s.chord()[1].findall("Note")).append(el("<Fingering><text>%d</text></Fingering>" % s.r.randint(1, 5)))
def lyrics(s): s.chord(full)[1].insert(0, el("<Lyrics>%s<text>%s</text></Lyrics>" % (s.r.choice(["", "<syllabic>begin</syllabic>", "<no>1</no>"]), s.r.choice(["la", "through", "A"]))))
def breath(s): 
    v, c = s.chord(full)
    v.insert(list(v).index(c) + 1, el("<Breath><symbol>%s</symbol></Breath>" % s.r.choice(["breathMarkComma", "caesura"])))
def clef(s):
    k = s.r.choice(["F", "C3", "G", "C4", "G8vb"])
    s.before("<Clef><concertClefType>%s</concertClefType><transposingClefType>%s</transposingClefType></Clef>" % (k, k), True)
def grace(s):
    v, c = s.chord(full); g = copy.deepcopy(c)
    for t in list(g):
        if t.tag not in ("Note", "durationType"): g.remove(t)
    for n in g.findall("Note"):
        for t in list(n):
            if t.tag not in ("pitch", "tpc", "tpc2", "fret", "string"): n.remove(t)
    g.find("durationType").text = "eighth"
    try: shift(g, s.r)
    except LookupError: pass
    g.insert(0, ET.Element(s.r.choice(["acciaccatura", "appoggiatura", "grace16"])))
    v.insert(list(v).index(c), g)
def beam(s):
    c = s.chord()[1]
    for x in c.findall("BeamMode"): c.remove(x)
    c.insert(0, el("<BeamMode>%s</BeamMode>" % s.r.choice(["begin", "mid", "no", "begin16", "begin32"])))
def small(s): s.chord()[1].insert(0, el("<small>1</small>"))
def tremolo(s): s.chord(full)[1].append(el("<TremoloSingleChord><subtype>%s</subtype></TremoloSingleChord>" % s.r.choice(["r8", "r16", "r32", "buzzroll"])))
def arpeggio(s): s.chord(lambda c: c.find("Arpeggio") is None)[1].append(el("<Arpeggio><subtype>%d</subtype></Arpeggio>" % s.r.randint(0, 5)))
def slur(s):
    # Between neighbours of one length, so that the distance is known.
    v, c = s.chord(full); L = list(v); i = L.index(c)
    d = {"whole": "1/1", "half": "1/2", "quarter": "1/4", "eighth": "1/8", "16th": "1/16", "32nd": "1/32"}.get(c.findtext("durationType"))
    if d is None or c.find("dots") is not None or v.find("Tuplet") is not None or i + 1 >= len(L) or L[i+1].tag != "Chord" or not full(L[i+1]): raise LookupError
    c.append(el('<Spanner type="Slur"><Slur></Slur><next><location><fractions>%s</fractions></location></next></Spanner>' % d))
    L[i+1].append(el('<Spanner type="Slur"><prev><location><fractions>-%s</fractions></location></prev></Spanner>' % d))
def hidden(s):
    found = [x for m in s.measures for v in m.findall("voice") for x in v if x.tag in ("Rest", "Clef", "KeySig", "TimeSig", "Dynamic", "StaffText", "Harmony", "Fermata")] + [n for _, c in s.chords for n in c.findall("Note")]
    if not found: raise LookupError
    s.r.choice(found).insert(0, el("<visible>0</visible>"))
def hidden_chord(s): s.chord()[1].insert(0, el("<visible>0</visible>"))
def offset(s):
    found = [x for m in s.measures for v in m.findall("voice") for x in v if x.tag in ("Rest", "Chord", "Dynamic", "StaffText", "Harmony", "Tempo", "Fermata") and x.find("offset") is None]
    if not found: raise LookupError
    s.r.choice(found).insert(0, el('<offset x="%g" y="%g"/>' % (s.r.randint(-4, 4) / 2, s.r.randint(-6, 6) / 2)))
def voice2(s):
    m = s.r.choice([m for m in s.measures if len(m.findall("voice")) == 1] or [None])
    if m is None or m.find("voice").find("Tuplet") is not None: raise LookupError
    old = m.find("voice"); new = ET.SubElement(m, "voice"); dp = s.r.choice([-12, -7, 7])
    for x in old:
        if x.tag not in ("Chord", "Rest") or x.tag == "Chord" and not full(x): continue
        y = copy.deepcopy(x)
        for t in list(y):
            if t.tag not in ("Note", "durationType", "dots", "duration"): y.remove(t)
        for n in y.findall("Note"):
            for t in list(n):
                if t.tag not in ("pitch", "tpc"): n.remove(t)
            if n.find("tpc") is None: raise LookupError
        if y.tag == "Chord": shift(y, s.r, ((dp, 0 if dp == -12 else dp // 7),))
        new.append(y)
def linebreak(s): s.r.choice(s.staves[0].findall("Measure")).insert(0, el("<LayoutBreak><subtype>%s</subtype></LayoutBreak>" % s.r.choice(["line", "line", "page", "section"])))
def spacer(s): s.r.choice(s.measures).insert(0, el("<vspacer%s>%d</vspacer%s>" % ((lambda k: (k, s.r.randint(2, 15), k))(s.r.choice(["Down", "Up", "Fixed"])))))
def stretch(s): s.r.choice(s.staves[0].findall("Measure")).insert(0, el("<stretch>%g</stretch>" % s.r.choice([.6, .8, 1.3, 2])))
def width(s): s.style("pagePrintableWidth", s.r.choice(["3.5", "5", "6.3", "9"]))
def barline(s):
    m = s.r.choice(s.staves[0].findall("Measure"))
    at = list(s.staves[0].findall("Measure")).index(m); k = s.r.choice(["double", "dashed", "dotted", "end", "heavy"])
    for st in s.staves:
        ms = st.findall("Measure")[at]; ms.find("voice").append(el("<BarLine><subtype>%s</subtype></BarLine>" % k))

CURVES = ("Slur", "Tie", "LaissezVib", "PartialTie", "HammerOnPullOff")
LINES = ("HairPin", "Ottava", "Pedal", "Trill", "Volta", "TextLine", "Vibrato", "GradualTempoChange", "LetRing", "PalmMute", "Glissando")
def any_of(s, tags):
    found = [x for m in s.measures for x in m.iter() if x.tag in tags]
    if not found: raise LookupError
    return s.r.choice(found)
def point(s, tag, x=4, y=6): return '<%s x="%g" y="%g"/>' % (tag, s.r.randint(-x, x) / 2, s.r.randint(-y, y) / 2)
def segment(s):
    """What dragging a part of a line, or its switches in the inspector, writes."""
    line = any_of(s, CURVES + LINES); curve = line.tag in CURVES
    tag = "HammerOnPullOffSegment" if line.tag == "HammerOnPullOff" else "SlurSegment" if curve else "Segment"
    part = line.find(tag)
    if part is None: part = el('<%s no="0"/>' % tag); line.insert(0, part)
    part.insert(0, el(s.r.choice(["<autoplace>0</autoplace>", point(s, "offset"), "<visible>0</visible>", "<minDistance>%g</minDistance>" % s.r.choice([0, 1, 3])]
                                 + ([point(s, "o%d" % s.r.randint(1, 4), 2, 4)] * 3 if curve else [point(s, "off2", 4, 2)]))))
def line_look(s):
    line = any_of(s, CURVES + LINES)
    line.insert(0, el(s.r.choice(["<up>up</up>", "<up>down</up>", "<lineType>%d</lineType>" % s.r.randint(1, 3)] if line.tag in CURVES else
                                 ["<placement>above</placement>", "<placement>below</placement>", "<diagonal>1</diagonal>", "<lineWidth>0.4</lineWidth>", "<lineStyle>dashed</lineStyle>",
                                  "<beginText>x</beginText>", "<endText>end</endText>", "<endHookType>1</endHookType>", "<beginHookType>1</beginHookType>"])))
def put_first(x, e):
    """The number of a verse sets the text style, so it is written before all that differs from that."""
    x.insert(1 if len(x) and x[0].tag == "no" else 0, e)
def manual(s):
    x = any_of(s, ("Articulation", "Dynamic", "StaffText", "SystemText", "Expression", "Harmony", "Tempo", "Fermata", "Fingering", "Lyrics", "Tuplet", "RehearsalMark", "Breath", "Accidental", "Ornament"))
    put_first(x, el("<autoplace>0</autoplace>"))
    if s.r.random() < .5 and x.find("offset") is None: put_first(x, el(point(s, "offset")))
MOVED = set("""Accidental Fingering Symbol NoteDot Bend Parenthesis Articulation Ornament Tapping Arpeggio Stem Hook StemSlash TremoloSingleChord TremoloTwoChord Tremolo
    Lyrics ChordLine ChordBracket Clef KeySig TimeSig BarLine Breath FiguredBass Harmony FretDiagram RehearsalMark Tempo Dynamic Sticking HarpPedalDiagram PlayTechAnnotation Capo StringTunings
    InstrumentChange Image FSymbol Ambitus Tuplet Number MeasureRepeat Marker Jump MeasureNumber Rest Chord Note Text StaffText SystemText Expression Fermata Beam
    Slur Tie PartialTie LaissezVib HammerOnPullOff GuitarBend HairPin Ottava Pedal Trill Volta TextLine Vibrato GradualTempoChange LetRing PalmMute Glissando WhammyBar Rasgueado HarmonicMark
    PickScrape""".split())
def move(s):
    """The user drags a third of the elements of one kind, whichever the score has."""
    tag = s.r.choice(sorted({x.tag for m in s.measures for x in m.iter()} & MOVED))
    found = [x for m in s.measures for x in m.iter(tag) if len(x) or tag in CURVES]
    for x in s.r.sample(found, (len(found) + 2) // 3):
        to = el(point(s, "offset"))
        if tag in CURVES + LINES + ("GuitarBend", "WhammyBar", "Rasgueado", "HarmonicMark", "PickScrape"):
            own = tag + "Segment" if tag in CURVES + ("GuitarBend",) else "Segment"
            part = x.find(own)
            if part is None: part = el('<%s no="0"/>' % own if own != "Segment" else "<Segment><subtype>0</subtype></Segment>"); x.append(part)
            x = part
        for old in x.findall("offset"): x.remove(old)
        x.insert(max([i + 1 for i, y in enumerate(x) if y.tag in ("eid", "linkedTo", "no", "style", "subtype")] or [0]), to)
    return "-" + tag
def hide(s):
    """What the user hides by V: an element of any kind the score has, a line as a whole."""
    x = any_of(s, (s.r.choice(sorted({x.tag for m in s.measures for x in m.iter()} & (MOVED - {"Chord", "Number"}) | {"Stem", "Hook"})),))\
        if s.r.random() < .8 else None
    if x is None:
        c = s.chord(lambda c: c.findtext("durationType") in ("eighth", "16th", "32nd"))[1]; x = el(s.r.choice(["<Stem></Stem>", "<Hook></Hook>"]))
        if c.find(x.tag) is None: c.insert(0, x)
        x = c.find(x.tag)
    if x.find("visible") is not None: raise LookupError
    x.insert(max([i + 1 for i, y in enumerate(x) if y.tag in ("eid", "linkedTo", "no", "style", "subtype")] or [0]), el("<visible>0</visible>"))
    return "-" + x.tag
def note_look(s):
    n = s.r.choice(s.chord()[1].findall("Note"))
    n.append(el(s.r.choice(["<head>cross</head>", "<head>slash</head>", "<head>diamond</head>", "<mirror>left</mirror>", "<mirror>right</mirror>", "<headType>half</headType>", "<small>1</small>",
                            "<dotPosition>up</dotPosition>", "<dotPosition>down</dotPosition>", point(s, "offset", 2, 2), "<Accidental><subtype>accidentalNatural</subtype>%s</Accidental>" % point(s, "offset", 2, 2)])))
def stem_look(s):
    c = s.chord(lambda c: c.find("Stem") is None and c.findtext("durationType") != "whole")[1]
    c.insert(0, el("<Stem>%s</Stem>" % s.r.choice(["<userLen>%g</userLen>" % (s.r.randint(-4, 8) / 4), point(s, "offset", 1, 1), "<visible>0</visible>"])))
def beam_look(s):
    v, c = s.chord(lambda c: full(c) and c.findtext("durationType") in ("eighth", "16th", "32nd"))
    y = s.r.randint(-8, 8) / 2
    v.insert(list(v).index(c), el("<Beam>%s</Beam>" % s.r.choice(["<StemDirection>up</StemDirection>", "<StemDirection>down</StemDirection>", "<noSlope>1</noSlope>", "<growLeft>2</growLeft>",
        "<growRight>0.5</growRight>", "<Fragment><y1>%g</y1><y2>%g</y2></Fragment>" % (y, y + s.r.randint(-3, 3) / 2)])))
def text_look(s):
    x = any_of(s, ("Dynamic", "StaffText", "SystemText", "Expression", "Tempo", "Fingering", "Lyrics", "RehearsalMark", "Harmony"))
    put_first(x, el(s.r.choice(["<size>%d</size>" % s.r.choice([6, 14, 20]), "<align>right,baseline</align>", "<align>center,top</align>", "<frameType>1</frameType>", "<frameType>2</frameType>",
                               "<placement>above</placement>", "<placement>below</placement>", "<minDistance>2</minDistance>", "<color r=\"200\" g=\"0\" b=\"0\" a=\"255\"/>"])))

KINDS = {f.__name__: f for f in (pitch, rest, articulation, ornament, fermata, stem, accidental, note, dynamic, text, harmony, fingering, lyrics, breath, clef, grace, beam,
                                 small, tremolo, arpeggio, slur, hidden, hidden_chord, offset, voice2, linebreak, spacer, stretch, width, barline,
                                 segment, line_look, manual, note_look, stem_look, beam_look, text_look, move, hide)}


LENGTH = {"whole": F(1), "half": F(1, 2), "quarter": F(1, 4), "eighth": F(1, 8), "16th": F(1, 16), "32nd": F(1, 32), "64th": F(1, 64)}
def at_ticks(m, v):
    """The chords and rests of a voice with where they start in the measure, and where the voice ends."""
    out, t = [], F(0)
    if v.find("Tuplet") is not None or v.find("location") is not None: raise LookupError
    for x in v:
        if x.tag not in ("Chord", "Rest") or x.tag == "Chord" and not full(x): continue
        d = LENGTH.get(x.findtext("durationType"))
        if d is None or x.find("duration") is not None: raise LookupError
        out.append((t, x)); t += d * (2 - F(1, 2 ** int(x.findtext("dots", "0"))))
    return out, t
def flip(s):
    """The key X on a mark, or the inspector's position."""
    x = any_of(s, ("Articulation", "Ornament", "Fermata"))
    if x.find("anchor") is not None or x.find("placement") is not None or x.find("subtype") is None: raise LookupError
    at = list(x).index(x.find("subtype")) + 1
    if x.tag != "Fermata": x.insert(at, el("<anchor>%d</anchor>" % s.r.randint(0, 1))); return
    up = x.findtext("subtype").endswith("Below"); x[at - 1].text = x.findtext("subtype").replace("Below" if up else "Above", "Above" if up else "Below")
    x.insert(at, el("<placement>%s</placement>" % ("above" if up else "below")))
def line(s):
    """A hairpin, ottava, pedal, trill or text line within a measure or up to the next."""
    m = s.r.choice(s.measures); v = m.find("voice"); at, end = at_ticks(m, v)
    if not at: raise LookupError
    i = s.r.randrange(len(at)); j = s.r.randint(i + 1, len(at))
    xml = s.r.choice(["<HairPin><subtype>0</subtype></HairPin>", "<HairPin><subtype>1</subtype></HairPin>", "<HairPin><subtype>2</subtype></HairPin>", "<HairPin><subtype>0</subtype><placement>above</placement></HairPin>",
        "<Ottava><subtype>8va</subtype></Ottava>", "<Ottava><subtype>8vb</subtype></Ottava>", "<Pedal><endHookType>1</endHookType></Pedal>",
        "<Pedal><beginText>&lt;sym&gt;keyboardPedalPed&lt;/sym&gt;</beginText><endText>&lt;sym&gt;keyboardPedalUp&lt;/sym&gt;</endText><lineVisible>0</lineVisible></Pedal>",
        "<Trill><subtype>trill</subtype><Ornament><subtype>ornamentTrill</subtype></Ornament></Trill>", "<TextLine><beginText>rit.</beginText><endHookType>1</endHookType></TextLine>", "<PalmMute></PalmMute>"])
    kind = xml[1:].split(">")[0]; d = (at[j][0] if j < len(at) else end) - at[i][0]
    v.insert(list(v).index(at[i][1]), el('<Spanner type="%s">%s<next><location><fractions>%s</fractions></location></next></Spanner>' % (kind, xml, d)))
    stop = el('<Spanner type="%s"><prev><location><fractions>-%s</fractions></location></prev></Spanner>' % (kind, d))
    v.insert(list(v).index(at[j][1]), stop) if j < len(at) else v.append(stop)
    return "-" + kind
def cross(s):
    """Chords of a piano staff that go to the other one, by Ctrl+Shift+Up or Down."""
    pairs, n = [], 0
    for p in s.root.find("Score").findall("Part"):
        k = len(p.findall("Staff")); pairs += [(n + i, d) for i in range(k) for d in (-1, 1) if 0 <= i + d < k]; n += k
    if not pairs or any(x.find("StaffType") is not None and x.find("StaffType").get("group") == "tablature" for x in s.root.iter("Staff")): raise LookupError
    i, d = s.r.choice(pairs); v = s.r.choice([v for m in s.staves[i].findall("Measure") for v in m.findall("voice")])
    found = [c for c in v.findall("Chord") if full(c) and c.find("staffMove") is None]
    if not found: raise LookupError
    a = s.r.randrange(len(found))
    for c in found[a:a + s.r.randint(1, 4)]: c.insert(0, el("<staffMove>%d</staffMove>" % d))
def repeat(s):
    """A repeat over one to four measures, half of them with endings."""
    row = s.staves[0].findall("Measure"); n = len(row)
    if n < 3: raise LookupError
    i = s.r.randrange(n - 2); j = s.r.randint(i + 1, min(n - 2, i + 3))
    if any(m.find(t) is not None or m.find("voice") is None for m in row[i:j + 2] for t in ("startRepeat", "endRepeat", "multiMeasureRest")): raise LookupError
    row[i].insert(0, el("<startRepeat/>")); row[j].insert(0, el("<endRepeat>2</endRepeat>"))
    if s.r.random() < .5: return
    for k, name in ((j, "1."), (j + 1, "2.")):
        hook = "<endHookType>1</endHookType>" if k == j else ""
        volta = el('<Spanner type="Volta"><Volta>%s<beginText>%s</beginText><endings>%s</endings></Volta><next><location><measures>1</measures></location></next></Spanner>' % (hook, name, name[0]))
        row[k].find("voice").insert(0, volta)
        if k + 1 < n: row[k + 1].find("voice").insert(0, el('<Spanner type="Volta"><prev><location><measures>-1</measures></location></prev></Spanner>'))
        else: volta.find("next/location").remove(volta.find("next/location/measures")); raise LookupError
def jump(s):
    row = s.staves[0].findall("Measure")
    s.r.choice(row).insert(0, el(s.r.choice(["<Jump><style>repeat_right</style><text>D.C. al Fine</text><jumpTo>start</jumpTo><playUntil>fine</playUntil><continueAt></continueAt></Jump>",
        "<Jump><style>repeat_right</style><text>D.S. al Coda</text><jumpTo>segno</jumpTo><playUntil>coda</playUntil><continueAt>codab</continueAt></Jump>",
        "<Marker><style>repeat_right</style><text>Fine</text><label>fine</label></Marker>", "<Marker><style>repeat_right</style><text>To Coda</text><label>coda</label></Marker>",
        "<Marker><text><sym>segno</sym></text><label>segno</label></Marker>", "<Marker><text><sym>coda</sym></text><label>codab</label></Marker>"])))
def key(s):
    """A change of key in all staves."""
    if s.root.find(".//Instrument/transposeChromatic") is not None or s.root.find(".//drumset") is not None: raise LookupError
    rows = [x.findall("Measure") for x in s.staves]; i = s.r.randrange(len(rows[0])); k = s.r.choice([-6, -4, -3, -1, 0, 2, 3, 5, 7])
    voices = [r[i].find("voice") for r in rows]
    if any(v is None or v.find("KeySig") is not None or v.find("Clef") is not None for v in voices): raise LookupError
    for v in voices: v.insert(0, el("<KeySig><concertKey>%d</concertKey></KeySig>" % k))
def staff_size(s):
    x = s.r.choice([t for p in s.root.find("Score").findall("Part") for t in p.iter("StaffType")])
    if x.find("mag") is not None or x.find("small") is not None: raise LookupError
    x.append(el(s.r.choice(["<small>1</small>", "<mag>0.75</mag>", "<mag>1.25</mag>"])))
def tuplet_look(s):
    x = any_of(s, ("Tuplet",))
    x.insert(0, el(s.r.choice(["<direction>up</direction>", "<direction>down</direction>", "<bracketType>1</bracketType>", "<bracketType>2</bracketType>", "<numberType>1</numberType>", "<numberType>2</numberType>"])))
def measures(s):
    """What Format > Style says about measures and staves without music."""
    s.style(*s.r.choice([("createMultiMeasureRests", 1), ("hideEmptyStaves", 1), ("concertPitch", 1), ("showMeasureNumberOne", 1), ("measureNumberInterval", 1), ("lastSystemFillLimit", 0), ("enableVerticalSpread", 1)]))

# Only by name, or all of them as `more` (and those below as `extra` and `setup`), so that seeds without them go on making the same scores.
MORE = {f.__name__: f for f in (flip, line, cross, repeat, jump, key, staff_size, tuplet_look, measures)}

def next_chord(s, ok=lambda a, b: True):
    """Two chords right after each other in a voice."""
    found = []
    for v in (v for m in s.measures for v in m.findall("voice") if v.find("Tuplet") is None):
        row = [x for x in v if x.tag in ("Chord", "Rest")]
        found += [(v, a, b) for a, b in zip(row, row[1:]) if all(c.tag == "Chord" and full(c) and plain(c) and c.find("Note") is not None for c in (a, b)) and ok(a, b)]
    if not found: raise LookupError
    return s.r.choice(found)
def join(a, b, kind, xml, d):
    """A spanner from one note to another that starts `d` later."""
    a.insert(0, el('<Spanner type="%s">%s<next><location><fractions>%s</fractions></location></next></Spanner>' % (kind, xml, d)))
    b.insert(0, el('<Spanner type="%s"><prev><location><fractions>-%s</fractions></location></prev></Spanner>' % (kind, d)))
def length(c):
    d = LENGTH.get(c.findtext("durationType"))
    if d is None or c.find("duration") is not None: raise LookupError
    return d * (2 - F(1, 2 ** int(c.findtext("dots", "0"))))
def tie(s):
    v, a, b = next_chord(s, lambda a, b: a.find("Note/fret") is None and b.find("Note/fret") is None)
    d, n = length(a), s.r.choice(a.findall("Note"))
    to = next((x for x in b.findall("Note") if x.findtext("pitch") == n.findtext("pitch")), None)
    if to is None:
        to = b.findall("Note")[0]
        for x in b.findall("Note")[1:]: b.remove(x)
        for x in list(to):
            if x.tag != "eid": to.remove(x)
        to.extend(copy.deepcopy(n.find(t)) for t in ("pitch", "tpc", "tpc2") if n.find(t) is not None)
    join(n, to, "Tie", "<Tie/>", d)
def glissando(s):
    v, a, b = next_chord(s)
    look = s.r.choice(["", "<subtype>1</subtype>", "<text>gliss.</text>"])
    join(a.findall("Note")[-1], b.findall("Note")[-1], "Glissando", "<Glissando>%s<diagonal>1</diagonal><anchor>3</anchor></Glissando>" % look, length(a))
def chordline(s): s.r.choice(s.chord(full)[1].findall("Note")).append(el("<ChordLine><subtype>%d</subtype></ChordLine>" % s.r.randint(1, 4)))
def tuplet(s):
    """A chord becomes a triplet or quintuplet of itself, half of them with a rest."""
    v, c = s.chord(lambda c: plain(c) and full(c) and c.find("dots") is None and c.find("duration") is None and c.findtext("durationType") in ("half", "quarter", "eighth"))
    if v.find("Tuplet") is not None: raise LookupError
    names = list(LENGTH); actual, normal = s.r.choice([(3, 2), (5, 4)]); base = names[names.index(c.findtext("durationType")) + normal // 2]
    at = list(v).index(c); v.remove(c); c.find("durationType").text = base; quiet = s.r.randrange(2 * actual)
    parts = [el("<Tuplet><normalNotes>%d</normalNotes><actualNotes>%d</actualNotes><baseNote>%s</baseNote><Number><style>tuplet</style><text>%d</text></Number></Tuplet>" % (normal, actual, base, actual))]
    for i in range(actual):
        x = copy.deepcopy(c) if i != quiet else el("<Rest><durationType>%s</durationType></Rest>" % base)
        for t in ("Lyrics", "Articulation", "Arpeggio", "Ornament") if i else ():
            for y in x.findall(t): x.remove(y)
        for y in list(x.iter()):
            for z in y.findall("eid"): y.remove(z)
        parts.append(x)
    for i, x in enumerate(parts + [el("<endTuplet/>")]): v.insert(at + i, x)
def tremolo2(s):
    """A tremolo between two chords."""
    v, a, b = next_chord(s, lambda a, b: a.findtext("durationType") == b.findtext("durationType") in ("half", "quarter", "eighth") and a.find("dots") is None and b.find("dots") is None)
    d = length(a); names = list(LENGTH)
    for c in (a, b):
        t = c.find("durationType"); t.text = names[names.index(t.text) - 1]; c.insert(list(c).index(t) + 1, el("<duration>%s</duration>" % d))
    a.append(el("<TremoloTwoChord><subtype>%s</subtype></TremoloTwoChord>" % s.r.choice(["c8", "c16", "c32"])))
def fret_diagram(s):
    root = "<harmonyInfo><root>19</root></harmonyInfo>" if float(s.root.get("version")) >= 4.6 else "<root>19</root>"
    dots = lambda *x: "".join('<string no="%d">%s</string>' % (i, '<dot fret="%d">normal</dot>' % f if f else "<marker>circle</marker>") for i, f in x)
    s.before(s.r.choice(["<FretDiagram><Harmony>" + root + "</Harmony><fretDiagram>%s<barre start=\"1\" end=\"5\">2</barre></fretDiagram></FretDiagram>" % dots((2, 4), (3, 4), (4, 4)),
                         "<FretDiagram><fretOffset>2</fretOffset><fretDiagram>%s</fretDiagram></FretDiagram>" % dots((0, 3), (1, 2), (2, 0))]))
def figures(s):
    v, c = s.chord(full); rows = s.r.choice([["<digit>6</digit>"], ["<digit>6</digit>", "<digit>4</digit>"], ["<prefix>2</prefix><digit>7</digit>", "<digit>5</digit>"], ["<digit>4</digit><suffix>3</suffix>", "<digit>3</digit>"]])
    v.insert(list(v).index(c), el("<FiguredBass><ticks>%s</ticks>%s</FiguredBass>" % (length(c), "".join('<FiguredBassItem><brackets b0="0" b1="0" b2="0" b3="0" b4="0"/>%s</FiguredBassItem>' % x for x in rows))))
def frame(s):
    x = s.staves[0]; at = s.r.choice([0] + [list(x).index(m) for m in x.findall("Measure")])
    x.insert(at, el(s.r.choice(["<VBox><height>10</height><Text><style>title</style><text>Title</text></Text><Text><style>composer</style><text>Composer</text></Text></VBox>",
        "<VBox><height>5</height></VBox>", "<HBox><width>8</width></HBox>", "<TBox><height>1</height><Text><style>frame</style><text>A few words about the next piece.</text></Text></TBox>"])))
def section(s): s.r.choice(s.staves[0].findall("Measure")).insert(0, el("<LayoutBreak><subtype>section</subtype></LayoutBreak>"))
def heads(s):
    """Not on scores with tablature or linked notes, which have their heads in common."""
    if s.root.find(".//fret") is not None or s.root.find(".//Note/linkedTo") is not None: raise LookupError
    look = s.r.choice(["slash", "cross", "diamond", "triangle-up"])
    for n in s.chord()[1].findall("Note"):
        if n.find("head") is None: n.append(el("<head>%s</head>" % look))
def music_font(s):
    name = s.r.choice(["Bravura", "Emmentaler", "Gonville", "MuseJazz", "Petaluma", "Finale Maestro", "Finale Broadway"])
    s.style("musicalSymbolFont", name); s.style("musicalTextFont", name + " Text"); return "-" + name.replace(" ", "")
def look(s):
    """What else people change in Format > Style."""
    k, x = s.r.choice([("spatium", 1.5), ("spatium", 2.2), ("useStraightNoteFlags", 1), ("frenchStyleBeams", 1), ("beamNoSlope", 1), ("lyricsPlacement", 0), ("harmonyPlacement", 1), ("dividerLeft", 1), ("genClef", 0), ("genKeysig", 0),
        ("genTimesig", 0), ("useGermanNoteNames", 1), ("minSystemDistance", 14), ("staffDistance", 10), ("minNoteDistance", 1), ("measureSpacing", 1.2), ("slurMidWidth", .3), ("startBarlineSingle", 1),
        ("graceNoteMag", .6), ("smallNoteMag", .6), ("tupletVHeadDistance", 1), ("tupletOutOfStaff", 0), ("articulationAnchorDefault", 2), ("articulationKeepTogether", 0), ("harmonyFretDist", 2), ("dynamicsPlacement", 0), ("hairpinPlacement", 0)])
    s.style(k, x); return "-%s=%s" % (k, x)

EXTRA = {f.__name__: f for f in (tie, glissando, chordline, tuplet, tremolo2, fret_diagram, figures, frame, section, heads, music_font, look)}

TYPE = ["<lines>1</lines>", "<lines>3</lines>", "<lineDistance>1.5</lineDistance>", "<yoffset>2</yoffset>", "<yoffset>-2</yoffset>", "<small>1</small>", "<mag>0.7</mag>", "<mag>1.3</mag>", "<stemless>1</stemless>", "<clef>0</clef>",
    "<barlines>0</barlines>", "<timesig>0</timesig>", "<ledgerlines>0</ledgerlines>", "<invisible>1</invisible>", "<keysig>0</keysig>"]
def types(s): return [x.find("StaffType") for p in s.root.find("Score").findall("Part") for x in p.findall("Staff")]
def put(x, xml):
    new = el(xml)
    if x.find(new.tag) is not None: raise LookupError
    x.append(new); return "-" + new.tag + (new.text or "")
def staff_type(s):
    """What Staff/Part properties say about a staff."""
    return put(s.r.choice([t for t in types(s) if t is not None and t.get("group") == "pitched"]), s.r.choice(TYPE))
def staff_change(s):
    """The same from some measure on (the palette's Staff type change)."""
    i = s.r.randrange(len(s.staves)); own = types(s)[i]; m = s.r.choice(s.staves[i].findall("Measure"))
    if own is None or own.get("group") != "pitched" or m.find("StaffTypeChange") is not None: raise LookupError
    x = copy.deepcopy(own); did = put(x, s.r.choice(TYPE)); change = ET.Element("StaffTypeChange"); change.append(x); m.insert(0, change); return did
def staff_props(s):
    x = s.r.choice([x for p in s.root.find("Score").findall("Part") for x in p.findall("Staff")])
    return put(x, s.r.choice(["<cutaway>1</cutaway>", "<hideWhenEmpty>1</hideWhenEmpty>", "<hideSystemBarLine>1</hideSystemBarLine>", "<showIfEmpty>1</showIfEmpty>", '<color r="200" g="0" b="0" a="255"/>', "<barLineSpanFrom>2</barLineSpanFrom>",
        "<distOffset>3</distOffset>", "<userDist>4</userDist>", "<visible>0</visible>"]))
def spacer(s): return put(s.r.choice(s.measures), s.r.choice(["<vspacerDown>10</vspacerDown>", "<vspacerUp>10</vspacerUp>", "<vspacerFixed>8</vspacerFixed>"]))
def measure_props(s): return put(s.r.choice(s.measures), s.r.choice(["<stemless>1</stemless>", "<visible>0</visible>", "<stretch>1.5</stretch>", "<stretch>0.7</stretch>", "<breakMultiMeasureRest>1</breakMultiMeasureRest>", "<irregular>1</irregular>",
    "<noOffset>5</noOffset>", "<measureNumberMode>1</measureNumberMode>", "<measureNumberMode>2</measureNumberMode>"]))
def bar_line(s):
    row = [x.findall("Measure") for x in s.staves]; i = s.r.randrange(len(row[0])); k = s.r.choice(["double", "dashed", "dotted", "end", "heavy", "double-heavy", "reverse-end"]); vs = [r[i].find("voice") for r in row]
    if any(v is None or v.find("BarLine") is not None for v in vs): raise LookupError
    for v in vs: v.append(el("<BarLine><subtype>%s</subtype></BarLine>" % k))
    return "-" + k
def meter(s):
    """A sign for the meter that changes nothing in the bars after it."""
    row = [x.findall("Measure") for x in s.staves]; i = s.r.randrange(1, len(row[0])); vs = [r[i].find("voice") for r in row]
    if any(v is None or v.find("TimeSig") is not None or v.find("KeySig") is not None or v.find("Clef") is not None for v in vs): raise LookupError
    old = s.staves[0].findall(".//TimeSig")
    if len(old) != 1: raise LookupError
    for v in vs: v.insert(0, el("<TimeSig>%s<sigN>%s</sigN><sigD>%s</sigD></TimeSig>" % (s.r.choice(["", "<visible>0</visible>"]), old[0].findtext("sigN"), old[0].findtext("sigD"))))
def instrument(s):
    s.before("<InstrumentChange><Instrument id=\"%s\"><longName>Alto Saxophone</longName><shortName>A. Sax.</shortName><trackName>Alto Saxophone</trackName>"
             "<instrumentId>wind.reed.saxophone.alto</instrumentId></Instrument><init>1</init><text>To Alto Sax.</text></InstrumentChange>" % "alto-saxophone")

SETUP = {f.__name__: f for f in (staff_type, staff_change, staff_props, spacer, measure_props, bar_line, meter, instrument)}
GROUPS = {"more": MORE, "extra": EXTRA, "setup": SETUP}
ALL = {**KINDS, **MORE, **EXTRA, **SETUP}

def unreal(s):
    """What no user makes and MuseScore lays out by accident: arpeggios on grace chords, two tremolos (also one beside its half
    of a two-chord tremolo) or two lyrics of one verse on a chord, two fermatas on one (a file keeps the last, see TASKS), notes without strings on tablature (scores without any strings aside)."""
    for v in s.root.iter("voice"):
        on = 0
        for x in v:
            on = on + 1 if x.tag == "Fermata" else on if x.tag in ("Tempo", "StaffText", "Dynamic", "Harmony") else 0
            if on > 1: return True
        two = False
        for x in v:
            if x.tag != "Chord" or not full(x): continue
            if two and x.find("TremoloSingleChord") is not None: return True
            two = x.find("TremoloTwoChord") is not None or x.findtext("Tremolo/subtype", "").startswith("c")
    for v, c in s.chords:
        if c.find("Arpeggio") is not None and not full(c): return True
        if sum(x.tag.startswith("Tremolo") for x in c) > 1: return True
        verses = [x.findtext("no", "0") for x in c.findall("Lyrics")]
        if len(verses) != len(set(verses)): return True
    for staff in s.staves:
        notes = list(staff.iter("Note")); played = [n for n in notes if n.find("fret") is not None]
        if len(played) * 2 > len(notes) > len(played): return True
    return False


def starts():
    """The scores to start from."""
    found = glob.glob(CORPUS + "/*.mscz")
    if "FROM" in os.environ:
        found = []
        for f in glob.glob(os.path.join(dd.REFERENCE, "src", os.environ["FROM"], "**/*.msc[xz]"), recursive=True):
            try: s = Score(f, None)
            except (ET.ParseError, zipfile.BadZipFile, StopIteration, AttributeError): continue
            if s.chords and s.root.get("version", "").startswith(os.environ.get("VERSION", "")): found.append(f)
    return sorted(f for f in found if re.search(os.environ.get("MATCH", ""), os.path.basename(f)))


def variants(seed, count, kinds, out):
    r = random.Random(seed)
    paths = starts()
    k, made = int(os.environ.get("K", "1")), 0
    while made < count:
        s, did = Score(r.choice(paths), r), []
        try:
            for _ in range(k):
                kind = r.choice(kinds); detail = ALL[kind](s); did.append(kind + (detail or ""))
        except (LookupError, AttributeError, ValueError, KeyError): continue
        if os.environ.get("REAL") == "1" and unreal(s): continue
        name = "%04d~%s~%s" % (made, "+".join(did), s.name[:-5])
        s.save(os.path.join(out, name + ".mscz"), name); made += 1


def draw(program, scores, out):
    return subprocess.Popen([program, "-F", "-t", "--diagnostic-gen-drawdata", scores, "--diagnostic-output", out], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def resume(base):
    """Some changes crash the reference. Goes on after the score that did, the first in the directory's order without any drawing.
    Each launch of MuseScore connects to the window server, so they are at least 2 s apart (AGENTS.md), and ten in a row
    that draw nothing mean that it doesn't run here at all (no GUI session), not that ten scores crash it."""
    rest = base + "/rest"; os.makedirs(rest)
    for e in os.scandir(base + "/s"):
        if not os.path.exists("%s/r/%s.json" % (base, e.name[:-5])): os.link(e.path, rest + "/" + e.name)
    drawn, idle = len(os.listdir(base + "/r")), 0
    while True:
        left = []
        for e in os.scandir(rest):
            if os.path.exists("%s/r/%s.json" % (base, e.name[:-5])): os.remove(e.path)
            else: left.append(e)
        if not left: break
        now = len(os.listdir(base + "/r")); idle = 0 if now > drawn else idle + 1; drawn = now
        if idle == 10: sys.exit("mutate.py: MuseScore draws nothing (does it run in this session? try mscore --version); nothing compared")
        print("the reference crashes on " + left[0].name); os.remove(left[0].path)
        if len(left) > 1: time.sleep(2); draw(MSCORE, rest, base + "/r").wait()
    os.rmdir(rest)


def main():
    seed, rest_ = sys.argv[1], sys.argv[2:]
    count = int(rest_.pop(0)) if rest_ and rest_[0].isdigit() else 200
    base = os.path.join(ROOT, "out/mut", seed); reuse = os.environ.get("REUSE") == "1"
    if not reuse:
        shutil.rmtree(base, True)
        for d in "src": os.makedirs(os.path.join(base, d))
        variants(seed, count, [k for x in rest_ for k in GROUPS.get(x, [x])] or list(KINDS), base + "/s")
    ps = [draw(p, base + "/s", base + "/" + o) for p, o in (((MSCORE, "r"),) if not reuse else ()) + ((dd.BSCORE, "c"),)]
    for p in ps: p.wait()
    if not reuse: resume(base)
    total, bad = collections.Counter(), []
    for f in sorted(os.listdir(base + "/s")):
        n = f[:-5]; kind = n.split("~")[1]
        if not os.path.exists("%s/r/%s.json" % (base, n)): total["none"] += 1; continue
        total[kind] += 1
        try: x, y = [dd.primitives(json.load(open("%s/%s/%s.json" % (base, q, n)))) for q in "rc"]
        except (OSError, ValueError) as e: bad.append((kind, n, "no output", "")); continue
        a, b = dd.unmatched(x, y, .02), dd.unmatched(y, x, .02)
        if a or b: bad.append((kind, n, len(a) + len(b), dd.show(*a[0]) if a else "+ " + dd.show(*b[0])))
        elif not reuse and os.environ.get("KEEP") != "1":
            for q in ("r/%s.json", "c/%s.json", "s/%s.mscz"): os.remove(base + "/" + q % n)
    for kind, n, m, first in bad: print("%6s %-50s %s" % (m, n, first[:170]))
    fails = collections.Counter(b[0] for b in bad)
    print("%d of %d differ (%d without a reference): %s" % (len(bad), sum(total.values()) - total["none"], total["none"], " ".join("%s %d/%d" % (k, fails[k], total[k]) for k in sorted(fails))))


if __name__ == "__main__":
    main()
