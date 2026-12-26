#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Changes the content of vtest scores at random, lays them out by both programs and shows which differ.

    tools/mutate.py SEED [COUNT] [KIND ...]      COUNT variants (default 200) of KINDs of changes (default all)

A variant is one vtest score with K changes (K=1), each of a kind below, at a random place. The same seed makes the same
variants. The two programs run side by side, each once over all variants. Those that differ stay in out/mut/SEED/s with
drawdata in r (reference) and c (ours): `tools/drawdiff.py --check R C`. MATCH=regex picks the scores to start from,
REAL=1 leaves out what nobody writes (see `unreal`), BSCORE the program to check, REUSE=1 keeps the reference's output of the last run with this seed.
"""
import collections, copy, glob, importlib.util, io, json, os, random, re, shutil, subprocess, sys, time, zipfile
import xml.etree.ElementTree as ET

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
        with zipfile.ZipFile(path) as z:
            self.files = {n: z.read(n) for n in z.namelist() if not n.startswith("Thumbnails/")}
        self.name = next(n for n in self.files if n.endswith(".mscx") and "/" not in n)
        self.root = ET.fromstring(self.files[self.name])
        self.staves = self.root.find("Score").findall("Staff")
        self.measures = [m for s in self.staves for m in s.findall("Measure")]
        self.chords = [(v, c) for m in self.measures for v in m.findall("voice") for c in v.findall("Chord")
                       if c.find("Note") is not None]

    def chord(self, ok=lambda c: True):
        """A random chord, as (voice, chord)."""
        found = [x for x in self.chords if ok(x[1])]
        if not found: raise LookupError
        return self.r.choice(found)

    def before(self, xml, first=False):
        """Puts an element at the tick of a random chord (of the first voice, where MuseScore has all clefs)."""
        own = {id(c) for m in self.measures if m.find("voice") is not None for c in m.find("voice")} if first else None
        v, c = self.chord(lambda c: full(c) and (own is None or id(c) in own))
        v.insert(list(v).index(c), el(xml))

    def style(self, name, value):
        n = "score_style.mss"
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


def unreal(s):
    """What no user makes and MuseScore lays out by accident: arpeggios on grace chords, two tremolos or two lyrics of one verse on a
    chord, notes without strings on tablature (scores without any strings aside)."""
    for v, c in s.chords:
        if c.find("Arpeggio") is not None and not full(c): return True
        if sum(x.tag.startswith("Tremolo") for x in c) > 1: return True
        verses = [x.findtext("no", "0") for x in c.findall("Lyrics")]
        if len(verses) != len(set(verses)): return True
    for staff in s.staves:
        notes = list(staff.iter("Note")); played = [n for n in notes if n.find("fret") is not None]
        if len(played) * 2 > len(notes) > len(played): return True
    return False


def variants(seed, count, kinds, out):
    r = random.Random(seed)
    names = sorted(os.path.basename(f)[:-5] for f in glob.glob(CORPUS + "/*.mscz") if re.search(os.environ.get("MATCH", ""), os.path.basename(f)))
    k, made = int(os.environ.get("K", "1")), 0
    while made < count:
        s, did = Score(os.path.join(CORPUS, r.choice(names) + ".mscz"), r), []
        try:
            for _ in range(k):
                kind = r.choice(kinds); detail = KINDS[kind](s); did.append(kind + (detail if kind in ("move", "hide") else ""))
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
        variants(seed, count, rest_ or list(KINDS), base + "/s")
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
