#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Serial, opt-in trials. Keep answers, transcripts and metrics outside the checkout."""
import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
from fractions import Fraction
from pathlib import Path

# Original two-bar exercises. One quarter per column.
S = ("Soprano", "E4 G4 F4 E4 D4 E4 D4 C4")
A = ("Alto", "C4 E4 C4 C4 B3 C4 B3 G3")
T = ("Tenor", "G3 C4 A3 G3 G3 G3 G3 E3")
B = ("Bass", "C3 C3 F3 C3 G2 C3 G2 C3")
CHOIR = (S, A, T, B)
ALTO_RANGE = "G3 E4"
WORDS = ["Blue birds glide home past our old mill", "White clouds drift low by the green hill",
         "Rain falls soft now on the grey stone", "We sing one song then walk back home"]
PIANO = (("Piano", "E4+C5 G4 F4+A4 E4 D4+B4 E4 D4 C4+E4"),)
BAD = (("Soprano", S[1].replace("G4", "A4")),)
UP = (("Soprano", "F#4 A4 G4 F#4 E4 F#4 E4 D4"),)

def score(parts, verses=(), fifths=0):
    names, body = "", ""
    for i, (name, notes) in enumerate(parts, 1):
        names += f'<score-part id="P{i}"><part-name>{name}</part-name></score-part>'
        body += f'<part id="P{i}">'
        for bar in range(2):
            body += f'<measure number="{bar+1}">'
            if not bar:
                clef = ("F", 4) if name in ("Bass", "Tenor") else ("G", 2)
                body += (f'<attributes><divisions>1</divisions><key><fifths>{fifths}</fifths></key>'
                         f'<time><beats>4</beats><beat-type>4</beat-type></time>'
                         f'<clef><sign>{clef[0]}</sign><line>{clef[1]}</line></clef></attributes>')
            for k in range(4*bar, 4*bar+4):
                for j, pitch in enumerate(notes.split()[k].split("+")):
                    body += "<note>" + ("<chord/>" if j else "")
                    body += (f"<pitch><step>{pitch[0]}</step><alter>{int('#' in pitch)}</alter>"
                             f"<octave>{pitch[-1]}</octave></pitch><duration>1</duration><type>quarter</type>")
                    if i == 1 and not j:
                        for v, line in enumerate(verses, 1):
                            body += f'<lyric number="{v}"><syllabic>single</syllabic><text>{line.split()[k]}</text></lyric>'
                    body += "</note>"
            body += "</measure>"
        body += "</part>"
    return f'<score-partwise version="4.0"><part-list>{names}</part-list>{body}</score-partwise>'

# Harder exercises. Bars split by |, each note PITCH/LENGTH in sixteenths
# (r for a rest, + joins chord pitches, a trailing ~ ties into the next note).
# Lyric lines give one slot per attack: a trailing - continues the word,
# a trailing _ holds it over the following notes, and * leaves a slot empty.
LENGTHS = {1: ("16th", 0), 2: ("eighth", 0), 3: ("eighth", 1), 4: ("quarter", 0), 6: ("quarter", 1),
           8: ("half", 0), 12: ("half", 1), 16: ("whole", 0)}
HYMN34 = dict(
    meter=(3, 4), fifths=2, tempo=96, dynamic="mf", pickup=True,
    parts=(("Soprano", "A4/4 | D5/6 C#5/2 B4/4 | A4/8 F#4/4 | G4/4 B4/4 A4/2 G4/2 | D4/8"),
           ("Alto", "F#4/4 | F#4/8 F#4/4 | E4/8 D4/4 | D4/4 D4/4 C#4/4 | D4/8"),
           ("Tenor", "D4/4 | A3/8 B3/4 | C#4/8 A3/4 | B3/4 G3/4 A3/4~ | A3/8"),
           ("Bass", "D3/4 | D3/8 B2/4 | A2/8 D3/4 | G2/4 G3/4 A2/4 | D3/8")),
    verses=("The | morn- ing light | comes o- | ver the hills_ * | bright",
            "And | eve- ning falls | so qui- | et on the_ * | land"))
RHYTHM = dict(
    meter=(4, 4), fifths=-1, tempo=None, dynamic=None, pickup=False,
    parts=(("Voice", "F4/4 A4/2 C5/2 D5/6 C5/2 | Bb4/3 A4/1 G4/4 r/4 C5/4 | A4/2 G4/2 F4/2 E4/2 F4/8"),),
    verses=("Sing a mer- ry song | while the sun is | high a- bove the town",))
STUDY = dict(
    meter=(4, 4), fifths=1, tempo=108, dynamic="mp", pickup=False, verses=(),
    parts=(("Piano", "G4+B4/4 D5/2 B4/2 G4+C5/6 E5/2 | F#4+A4/4 B4/2 C5/2 D4+F#4+A4/8 | "
                     "E4+G4/4 r/4 G4+B4/4 A4+C5/4~ | A4+C5/4 B4/2 A4/2 D4+F#4/4 r/4 | "
                     "G4+B4/4 D5/2 B4/2 G4+C5/6 D5/2 | E4+G4/4 F#4/2 G4/2 C4+E4+A4/8 | "
                     "D4+F#4/4 A4/2 C5/2 B4/4 A4/2 F#4/2 | G4+B4/8 D4+G4+B4/8"),))


# MuseScore's default velocity for each dynamic mark.
MARK_VELOCITY = dict(ppp=16, pp=33, p=49, mp=64, mf=80, f=96, ff=112, fff=126)


def rich_score(meter, fifths, tempo, dynamic, pickup, parts, verses):
    names, body = "", ""
    for i, (name, line) in enumerate(parts, 1):
        names += f'<score-part id="P{i}"><part-name>{name}</part-name></score-part>'
        body += f'<part id="P{i}">'
        syllables = [v.replace("|", " ").split() for v in verses] if i == 1 else []
        attack, tied = 0, False
        for bar, notes in enumerate(line.split("|")):
            number = bar if pickup else bar + 1
            body += f'<measure number="{number}"' + (' implicit="yes">' if pickup and not bar else ">")
            if not bar:
                clef = ("F", 4) if name == "Bass" else ("G", 2)
                octave = "<clef-octave-change>-1</clef-octave-change>" if name == "Tenor" else ""
                body += (f'<attributes><divisions>4</divisions><key><fifths>{fifths}</fifths></key>'
                         f'<time><beats>{meter[0]}</beats><beat-type>{meter[1]}</beat-type></time>'
                         f'<clef><sign>{clef[0]}</sign><line>{clef[1]}</line>{octave}</clef></attributes>')
                if tempo and i == 1:
                    body += (f'<direction placement="above"><direction-type><metronome><beat-unit>quarter</beat-unit>'
                             f'<per-minute>{tempo}</per-minute></metronome></direction-type><sound tempo="{tempo}"/></direction>')
                if dynamic:
                    body += (f'<direction placement="below"><direction-type><dynamics><{dynamic}/></dynamics>'
                             f'</direction-type></direction>')
            for token in notes.split():
                pitches, length = token.rstrip("~").split("/")
                kind, dots = LENGTHS[int(length)]
                held, tied = tied, token.endswith("~")
                for j, pitch in enumerate(pitches.split("+")):
                    body += "<note>" + ("<chord/>" if j else "")
                    if pitch == "r":
                        body += "<rest/>"
                    else:
                        alter = pitch.count("#") - pitch[1:].count("b")
                        body += (f"<pitch><step>{pitch[0]}</step>" + (f"<alter>{alter}</alter>" if alter else "")
                                 + f"<octave>{pitch[-1]}</octave></pitch>")
                    body += f"<duration>{length}</duration>"
                    body += ('<tie type="stop"/>' if held else "") + ('<tie type="start"/>' if tied else "")
                    body += f"<voice>1</voice><type>{kind}</type>" + "<dot/>" * dots
                    ties = ('<tied type="stop"/>' if held else "") + ('<tied type="start"/>' if tied else "")
                    if ties:
                        body += f"<notations>{ties}</notations>"
                    if pitch != "r" and not held and not j:
                        for v, words in enumerate(syllables, 1):
                            word = words[attack]
                            if word == "*":
                                continue
                            text = word.rstrip("-_")
                            starts = attack == 0 or not words[attack-1].endswith("-")
                            ends = not word.endswith("-")
                            syllabic = ("single" if ends else "begin") if starts else ("end" if ends else "middle")
                            body += (f'<lyric number="{v}"><syllabic>{syllabic}</syllabic><text>{text}</text>'
                                     + ("<extend/>" if word.endswith("_") else "") + "</lyric>")
                    body += "</note>"
                if pitches != "r" and not held:
                    attack += 1
            body += "</measure>"
        body += "</part>"
    return f'<score-partwise version="4.0"><part-list>{names}</part-list>{body}</score-partwise>'


def ink(element, fallback="#000000"):
    color = element.get("color", fallback).upper() if element is not None else fallback
    # MusicXML's optional first byte is opacity.
    return "#" + color[3:] if len(color) == 9 and color.startswith("#FF") else color


def lyric_signature(lyric, visible):
    above = lyric.get("placement") == "above"
    if "placement" not in lyric.attrib:
        above = Fraction(lyric.get("default-y", "0")) + Fraction(lyric.get("relative-y", "0")) > 0
    runs = []
    for text in lyric:
        if text.tag == "elision":
            runs.append((("elision", text.get("smufl", "")), text.text or ""))
            continue
        if text.tag != "text":
            continue
        style = (text.get("font-weight", "normal"), text.get("font-style", "normal"),
                 int(text.get("underline", "0")), int(text.get("line-through", "0")))
        if runs and runs[-1][0] == style:
            runs[-1] = (style, runs[-1][1] + (text.text or ""))
        else:
            runs.append((style, text.text or ""))
    return (lyric.get("number", "1"), lyric.get("print-object", visible), lyric.findtext("syllabic", "single"),
            above, ink(lyric), tuple(runs),
            tuple(e.get("type") or "start" for e in lyric.findall("extend")))


def head_signature(note):
    head = note.find("notehead")
    attrs = head.attrib if head is not None else {}
    # An explicit filled normal head is the same as the default quarter.
    hollow = note.findtext("type") in ("half", "whole", "breve", "long", "maxima")
    text = tuple((child.tag, child.text) for child in note.findall("notehead-text/*"))
    return (note.findtext("notehead", "normal"), attrs.get("smufl"), text,
            attrs.get("filled", "no" if hollow else "yes"), attrs.get("parentheses", "no"),
            ink(head, ink(note)))


def note_velocity(note):
    # A percentage of forte, rounded half up. Zero follows dynamics.
    percent = Fraction(note.get("dynamics", "0"))
    if percent < 0:
        raise ValueError("expected a nonnegative note dynamics percentage")
    return (percent * 9 + 5) // 10


def ornament_signature(group):
    # The mark belongs to the entire chord. Keep signs after their
    # ornament and ignore the exporter's page coordinates.
    for mark in group.findall("ornaments/*"):
        yield (mark.tag, group.get("print-object", "yes"), ink(mark), (mark.text or "").strip(),
               mark.get("long", "no"), mark.get("slash", "no"), mark.get("approach"),
               mark.get("departure"), mark.get("smufl"), mark.get("type"), mark.get("placement"))


def pair_span(rows, spans, part, arc, kind, point, style):
    # MusicXML numbers pair endpoints locally. A stop can precede
    # its start in file order when the two are in different voices.
    if kind == "continue":
        return
    if kind not in ("start", "stop"):
        raise ValueError(f"expected a {arc.tag} start or stop")
    key = arc.tag, int(arc.get("number", "1"))
    if key not in spans:
        spans[key] = kind, point, style
        return
    prev, other, first_style = spans.pop(key)
    if prev == kind:
        raise ValueError(f"duplicate {arc.tag} endpoint")
    if kind == "start":
        point, other, first_style = other, point, style
    rows.append((arc.tag, part, other, point, first_style))


def signature(xml):
    root = ET.fromstring(xml)
    ids = [p.get("id") for p in root.findall("part-list/score-part")]
    parts = root.findall("part")
    by_id = {p.get("id"): p for p in parts}
    if (root.tag != "score-partwise" or not all(ids) or not ids or len(set(ids)) != len(ids)
            or len(parts) != len(ids) or set(ids) != by_id.keys()):
        raise ValueError("expected one part body per declared part")
    rows = []
    tempos = {}
    # The part list sets staff order even when the bodies are serialized differently.
    for p, part_id in enumerate(ids):
        part = by_id[part_id]
        div = 1
        measures = part.findall("measure")
        keys = {}
        voices = {}
        spans = {}
        beats, unit, transpose = None, None, 0
        rows.append((p, len(measures)))
        for m, measure in enumerate(measures):
            at = 0
            attacks = []
            start = None
            for n in measure:
                if n.tag == "barline":
                    for repeat in n.findall("repeat"):
                        rows.append(("repeat", p, m, n.get("location", "right"), repeat.get("direction"),
                                     int(repeat.get("times", "2"))))
                if n.tag in ("direction", "sound"):
                    # Studio anchors printed marks at tick + offset. A sound
                    # child may have a separate offset of its own.
                    anchor = at + Fraction(n.findtext("offset", "0")) / div
                    for mark in n.findall("direction-type/metronome"):
                        rows.append(("metronome", p, m, anchor, mark.get("parentheses", "no"),
                                     tuple((x.tag, (x.text or "").strip()) for x in mark)))
                    for dynamics in n.findall("direction-type/dynamics"):
                        rows.append(("dynamics", p, m, anchor, dynamics.get("print-object", "yes"),
                                     tuple((mark.tag, mark.text) for mark in dynamics)))
                    for shift in n.findall("direction-type/octave-shift"):
                        # MusicXML keeps the sounding octave in the pitch.
                        # Both the octave line and its interval matter.
                        direction = shift.get("type")
                        kind = "start" if direction in ("up", "down") else direction
                        style = direction, int(shift.get("size", "8")), ink(shift)
                        point = m, anchor, int(n.findtext("staff", "1"))
                        pair_span(rows, spans, p, shift, kind, point, style)
                    for pedal in n.findall("direction-type/pedal"):
                        kind = pedal.get("type")
                        line = pedal.get("line", "no")
                        sign = pedal.get("sign", "yes" if line == "no" or kind == "start" else "no")
                        rows.append(("pedal", p, m, anchor, int(n.findtext("staff", "1")),
                                     kind, line, sign, ink(pedal), pedal.get("print-object", "yes")))
                    for wedge in n.findall("direction-type/wedge"):
                        direction = wedge.get("type")
                        kind = "start" if direction in ("crescendo", "diminuendo") else direction
                        point = m, anchor, int(n.findtext("staff", "1"))
                        style = direction, n.get("placement"), wedge.get("line-type", "solid"), ink(wedge)
                        pair_span(rows, spans, p, wedge, kind, point, style)
                        if wedge.get("niente") == "yes":
                            rows.append(("niente", p, point))
                    for sound in n.iter("sound"):
                        offset = sound.findtext("offset", n.findtext("offset", "0"))
                        when = m, at + Fraction(offset) / div
                        # A level equal to its mark's default velocity adds nothing:
                        # exporters write it, hand-written files usually omit it.
                        marks = [x.tag for d in n.findall("direction-type/dynamics") for x in d]
                        level = Fraction(sound.get("dynamics", "-1"))
                        implied = len(marks) == 1 and (level * 9 + 5) // 10 == MARK_VELOCITY.get(marks[0])
                        if "dynamics" in sound.attrib and not implied:
                            rows.append(("velocity", p, when, level))
                        if "tempo" not in sound.attrib:
                            continue
                        bpm = Fraction(sound.get("tempo"))
                        if tempos.setdefault(when, bpm) != bpm:
                            raise ValueError("conflicting playback tempos")
                if n.tag == "attributes":
                    div = int(n.findtext("divisions", div))
                    if int(n.findtext("staves", "1")) != 1:
                        rows.append(("staves", p, m, at, n.findtext("staves")))
                    for key in n.findall("key"):
                        fifths = int(key.findtext("fifths"))
                        if keys.setdefault((m, at), fifths) != fifths:
                            raise ValueError("conflicting keys on a single staff")
                    beats = n.findtext("time/beats", beats)
                    unit = n.findtext("time/beat-type", unit)
                    if n.find("transpose") is not None:
                        transpose = int(n.findtext("transpose/chromatic", "0")) + 12 * int(n.findtext("transpose/octave-change", "0"))
                if n.tag in ("backup", "forward"):
                    at += Fraction(int(n.findtext("duration")), div) * (-1 if n.tag == "backup" else 1)
                    start = None
                if n.tag != "note":
                    continue
                length = Fraction(int(n.findtext("duration")), div)
                if n.find("chord") is None:
                    start = at
                    attacks.append(dict(start=start, notes=[], ornaments=[], color=ink(n.find("stem"), ink(n))))
                    at += length
                elif start is None:
                    raise ValueError("chord member before its first note")
                # Studio takes stem color from the first written member
                # and suppression from the last, before sorting by pitch.
                attack = attacks[-1]
                attack["stemless"] = n.findtext("stem") == "none"
                lyric_default = n.get("print-lyric", n.get("print-object", "yes"))
                words = sorted(lyric_signature(x, lyric_default) for x in n.findall("lyric"))
                sound_ties = sorted(t.get("type") for t in n.findall("tie"))
                written_ties = sorted((t.get("type"), group.get("print-object", "yes"))
                                      for group in n.findall("notations") for t in group.findall("tied"))
                ties = sound_ties, written_ties
                # Voice labels are arbitrary. A switch to another voice, even
                # with the right sounding pitch and onset, splits the line.
                voice = voices.setdefault(n.findtext("voice", "1"), len(voices))
                for group in n.findall("notations"):
                    attack["ornaments"].extend(ornament_signature(group))
                    for arc in group.findall("slide") + group.findall("glissando"):
                        pitch = n.findtext("pitch/step"), Fraction(n.findtext("pitch/alter", "0")), n.findtext("pitch/octave")
                        point = (m, start, int(n.findtext("staff", "1")), voice, pitch)
                        default = "wavy" if arc.tag == "glissando" else "solid"
                        style = (arc.get("line-type", default), ink(arc), arc.text or "")
                        pair_span(rows, spans, p, arc, arc.get("type"), point, style)
                    for arc in group.findall("slur") + group.findall("ornaments/wavy-line"):
                        point = (m, start, int(n.findtext("staff", "1")), voice)
                        style = (group.get("print-object", "yes"), arc.get("line-type", "solid"), ink(arc))
                        pair_span(rows, spans, p, arc, arc.get("type"), point, style)
                visible = n.get("print-object", "yes") == "yes" and n.findtext("notehead") != "none"
                cue = n.find("cue") is not None and n.find("rest") is None
                small = cue or n.find("type[@size='cue']") is not None or n.find("type[@size='grace-cue']") is not None
                # Without a written rhythm, infer the glyph and dots from
                # duration. Explicit contradictory notation must still fail.
                kind, dots = n.findtext("type"), len(n.findall("dot"))
                if kind is None:
                    kind, inferred = LENGTHS.get(length * 4, (None, 0))
                    dots = dots or inferred
                written = (kind, dots,
                           int(n.findtext("staff", "1")), voice, visible, small, cue, head_signature(n))
                marks = sorted(x.tag for x in n.findall("notations/articulations/*") + n.findall("notations/dynamics/*"))
                # Repeated arpeggiate tags describe a single chord mark.
                # Use the attack as the key so a different numbering or
                # another ordering of its notes cannot change the grade.
                for arc in n.findall("notations/arpeggiate") + n.findall("notations/non-arpeggiate"):
                    roll = (arc.tag, arc.get("direction"), ink(arc))
                    if attack.setdefault("roll", roll) != roll:
                        raise ValueError("conflicting arpeggios on one chord")
                attack["notes"].append((length, n.findtext("pitch/step"), Fraction(n.findtext("pitch/alter", "0")),
                                        n.findtext("pitch/octave"), words, ties, beats, unit, transpose, written, marks,
                                        note_velocity(n)))
            # Simultaneous notes in separate voices do not form a written chord.
            for attack in attacks:
                rows.append((p, m, attack["start"], attack["stemless"], attack["color"],
                             attack["ornaments"], attack.get("roll"), sorted(attack["notes"], key=str)))
        if spans:
            raise ValueError(f"unpaired {next(iter(spans))[0]} endpoint")
        # A key can change under a sustained note. Measure the actual
        # time, even if no attack falls between two different signatures.
        previous = 0
        for when, fifths in sorted(keys.items()):
            if fifths != previous:
                rows.append(("key", p, when, fifths))
                previous = fifths
    # A printed default changes the page but leaves playback alone.
    # Multiple staves can supply the same playback direction.
    previous = 120
    for when, bpm in sorted(tempos.items()):
        if bpm != previous:
            rows.append(("tempo", when, bpm))
            previous = bpm
    return sorted(rows, key=str)

def tasks():
    hymn = score(CHOIR, WORDS[:1])
    melody = score((S,), WORDS[:1])
    for name, xml in (("melody", melody), ("satb", hymn), ("piano", score(PIANO))):
        yield name, "Transcribe page.png in staff order including words and chords.", xml, [xml], True
    for name, spec in (("hymn34", HYMN34), ("rhythm", RHYTHM), ("study", STUDY)):
        xml = rich_score(**spec)
        yield name, ("Transcribe page.png in staff order, one part per staff. Include every chord, rest, tie, "
                     "verse, tempo and dynamic."), xml, [xml], True
    yield "verses", "Add verses 2-4 to the soprano. " + " / ".join(WORDS[1:]), hymn, [score(CHOIR, WORDS)], False
    yield "transpose", "Transpose everything up a major second, including key.", melody, [score(UP, WORDS[:1], 2)], False
    yield "repair", "Fix bar 1 beat 2 to G4 and put 'glide home' in that order on beats 3 and 4.", score(BAD, [WORDS[0].replace("glide home","home glide")]), [melody], False
    yield "extract", "Extract just Alto.", hymn, [score((A,))], False
    yield "practice", "Make separate practice scores, one isolated part each in SATB order. Keep the soprano's words on the soprano only.", hymn, [melody] + [score((v,)) for v in CHOIR[1:]], False
    yield "arrange", ("Make four separate SATB parts with this melody and its words on top, the words on the soprano only. "
                      "Follow this voicing plan in quarter notes. "
                      + " ".join(f"{n} {s}." for n,s in CHOIR[1:])), melody, [hymn], False
    yield "range", "Give Alto's sounding range as two space-separated pitch names, low then high.", hymn, [ALTO_RANGE], False

def submission(base, answer, prefix, skill):
    if answer == ALTO_RANGE:
        return base.with_suffix(".txt")
    # A failed import is itself a first attempt. Never substitute a
    # later successful conversion for the original handwritten rows.
    if skill and prefix == "first" and base.with_suffix(".bstext").is_file():
        return base.with_suffix(".bstext")
    if skill and base.with_suffix(".mscz").is_file():
        return base.with_suffix(".mscz")
    return base.with_suffix(".musicxml")


def check(paths, answers, binary):
    if len(paths) != len(answers):
        return False
    for path, answer in zip(paths, answers):
        if answer == ALTO_RANGE:
            if path.read_text().strip() != answer:
                return False
            continue
        if path.suffix == ".musicxml":
            xml = path.read_bytes()
        else:
            with tempfile.TemporaryDirectory() as tmp:
                export = Path(tmp) / "score.musicxml"
                subprocess.run([binary, "-o", export, path], check=True)
                # Export can lose marks or lengthen a hold to the next
                # syllable. Require every musical row to survive, even
                # when the exported XML alone matches the answer.
                diff = subprocess.run([binary, "--diff", path, export], capture_output=True, text=True)
                if diff.returncode not in (0, 1) or re.search(r"^[+-] (?:bar |ottava |hairpin |pedal |w\d+:|\d+\.\d+\.\d+ )", diff.stdout, re.M):
                    return False
                xml = export.read_bytes()
        if signature(xml) != signature(answer):
            return False
    return True


def round_trip(binary, base):
    """Exercise the checked draft and saved project paths with no model involved."""
    xml = base.with_suffix(".musicxml")
    text = base.with_suffix(".bstext")
    saved = base.with_suffix(".mscz")
    text.write_bytes(subprocess.check_output([binary, "--text", xml]))
    subprocess.run([binary, "check", text, "--json"], check=True)
    subprocess.run([binary, "-o", saved, text], check=True)
    subprocess.run([binary, "check", saved, "--json"], check=True)
    subprocess.run([binary, "--diff", text, saved], check=True)


def check_visibility(args, folder, answers):
    """Check hidden notes and words and changes to the staff or voice."""
    source = answers[0]
    override = source.replace("<note>", '<note print-lyric="no">', 1).replace(
        "<lyric ", '<lyric print-object="yes" ', 1)
    assert signature(override) == signature(source)
    for tag, replacement, expected in [
        ("<note>", '<note print-object="no">', ("@hidden(E4)", "@hidden(w1)")),
        ("<note>", '<direction><direction-type><dynamics print-object="no"><p/></dynamics>'
                   '</direction-type></direction><note>', ("!p@instrument@hidden",)),
        ("<lyric ", '<lyric print-object="no" ', ("@hidden(w1)",)),
        ("<note>", '<note print-lyric="no">', ("@hidden(w1)",)),
        ("</type>", "</type><notehead>none</notehead>", ("@hidden(E4)",)),
        ("</time>", "</time><staves>2</staves>", ("+ 1.2.1 R/1",)),
        ("</type>", "</type><staff>2</staff>", ("@staff(2)",)),
        ("<type>", "<voice>2</voice><type>", ("+ 1.1.2 E4/4",)),
    ]:
        variant = source.replace(tag, replacement, 1)
        assert signature(variant) != signature(source)
        if not args.skill:
            continue
        with tempfile.TemporaryDirectory() as tmp:
            xml = Path(tmp) / "variant.musicxml"
            saved = xml.with_suffix(".mscz")
            xml.write_text(variant)
            subprocess.run([args.binary, "-o", saved, xml], check=True)
            subprocess.run([args.binary, "--diff", xml, saved], check=True)
            delta = subprocess.run([args.binary, "--diff", folder / "out1.mscz", saved],
                                   capture_output=True, text=True)
            assert delta.returncode == 1 and all(mark in delta.stdout for mark in expected), delta
            assert not check([saved], answers, args.binary), replacement


def check_crops(args, folder, styled):
    """Only the proof containing a recolored note or syllable should change."""
    def proof(source, bar, dpi=180):
        path = folder / f"{source.stem}-{bar}-{dpi}.png"
        subprocess.run([args.binary, "--render", source, "--bars", f"{bar}-{bar}",
                        "-r", str(dpi), "-o", path], check=True)
        data = path.read_bytes()
        assert data.startswith(b"\x89PNG\r\n\x1a\n")
        return data

    saved = folder / "styled.mscz"
    left, right = proof(saved, 1), proof(saved, 2)
    small = proof(saved, 1, 90)
    for offset in (16, 20):
        full_size = int.from_bytes(left[offset:offset+4], "big")
        half_size = int.from_bytes(small[offset:offset+4], "big")
        assert abs(full_size - 2 * half_size) <= 1
    for tag in ("note", "lyric", "notehead", "stem"):
        root = ET.fromstring(styled)
        note = root.find(".//measure[@number='2']/note")
        if tag in ("notehead", "stem"):
            node = ET.Element(tag)
            node.text = "normal" if tag == "notehead" else "up"
            note.insert(list(note).index(note.find("lyric")), node)
        else:
            node = note if tag == "note" else note.find(tag)
        node.set("color", "#0000FF")
        src = folder / f"blue-{tag}.musicxml"
        src.write_bytes(ET.tostring(root))
        project = src.with_suffix(".mscz")
        subprocess.run([args.binary, "-o", project, src], check=True)
        changed = src.read_text()
        assert signature(changed) != signature(styled)
        assert check([project], [changed], args.binary) and not check([project], [styled], args.binary)
        diff = subprocess.run([args.binary, "--diff", saved, project], capture_output=True, text=True)
        assert diff.returncode == 1 and "+ 2.1.1 D4/4" in diff.stdout, diff
        assert ("@color(D4,#0000FF)" in diff.stdout) == (tag in ("note", "notehead")), diff
        assert ("@color(stem,#0000FF)" in diff.stdout) == (tag in ("note", "stem")), diff
        assert ("@color(w1,#0000FF)" in diff.stdout) == (tag == "lyric"), diff
        assert proof(project, 1) == left, tag
        assert proof(project, 2) != right, tag


def check_lyric_styles(args, folder, plain):
    """Changing a word must keep its emphasis and the other words' formatting."""
    styled = plain.replace("<lyric ", '<lyric placement="above" color="#CC0000" ', 1).replace(
        "<text>Blue", '<text font-weight="bold" font-style="italic">Blue').replace(
        "<text>birds", '<text font-style="italic">bi</text><text>rds')
    for attr in (' placement="above"', ' color="#CC0000"', ' font-weight="bold"', ' font-style="italic"'):
        assert signature(styled.replace(attr, "", 1)) != signature(styled)
    assert signature(styled.replace("bi</text><text>rds", "bir</text><text>ds")) != signature(styled)
    assert signature(plain.replace("<text>Blue", "<text>Bl</text><elision/><text>ue")) != signature(plain)
    assert signature(plain.replace("<text>Blue", '<text font-weight="normal">Bl</text><text>ue')) == signature(plain)
    black = plain.replace("<note>", '<note color="#112233">', 1).replace(
        "</type>", '</type><stem color="#FF000000">up</stem><notehead color="#000000">normal</notehead>', 1)
    assert signature(black) == signature(plain)
    if not args.skill:
        return
    src = folder / "styled.musicxml"
    src.write_text(styled)
    saved = src.with_suffix(".mscz")
    subprocess.run([args.binary, "-o", saved, src], check=True)
    subprocess.run([args.binary, "--diff", src, saved], check=True)
    assert check([saved], [styled], args.binary) and not check([saved], [plain], args.binary)
    check_crops(args, folder, styled)
    diff = subprocess.run([args.binary, "--diff", folder / "out1.mscz", saved], capture_output=True, text=True)
    assert diff.returncode == 1 and "@above(w1)@color(w1,#CC0000)@style(w1,bold+italic)" in diff.stdout, diff
    assert "@style(w1,2:italic,3:plain)" in diff.stdout, diff
    words = subprocess.check_output([args.binary, "--lyrics", saved], text=True)
    line = folder / "edit.txt"
    updated = folder / "styled-edit.mscz"
    edit = [args.binary, "--set-lyrics", "1", line, "--json", "-o", updated, saved]
    for old, new in [("glide", "sing"), ("Blue", "Green")]:
        line.write_text(words.replace(old, new))
        subprocess.run(edit, check=True)
        assert check([updated], [styled.replace(old, new)], args.binary)
    protected = updated.read_bytes()
    line.write_text(words.replace("birds", "leaves"))
    refused = subprocess.run(edit, capture_output=True)
    assert refused.returncode == 1 and updated.read_bytes() == protected, refused
    issue = json.loads(refused.stderr)["message"]
    assert "bar 1, beat 2.0, voice 1, verse 1" in issue and "mixed formatting" in issue, issue


def check_printed_lyrics(args, folder):
    """Check every beat against the XML even if the proof and diff agree."""
    root = ET.fromstring(score((S,), WORDS[:1]))
    notes = root.findall(".//note")
    for note, word in zip(notes, ("*", None, "_", "-", "|", "~", "\\", "mill")):
        if word is None:
            note.remove(note.find("lyric"))
        else:
            note.find("lyric/text").text = word
    xml = ET.tostring(root)
    notes[0].remove(notes[0].find("lyric"))
    missing = ET.tostring(root)
    assert signature(xml) != signature(missing)
    if not args.skill:
        return
    path = folder / "printed.musicxml"
    path.write_bytes(xml)
    round_trip(args.binary, path.with_suffix(""))
    saved = path.with_suffix(".mscz")
    words = subprocess.check_output([args.binary, "--lyrics", "--verse", "1", saved], text=True)
    assert words.strip() == r"w1: \* * \_ \- | \| \~ \\ mill |", words
    line = folder / "printed.txt"
    edit = [args.binary, "--set-lyrics", "1", line, "--json", "-o", saved, saved]
    previous = saved.read_bytes()
    line.write_text(words.replace("mill", "hill\\"))
    refused = subprocess.run(edit, capture_output=True)
    assert refused.returncode == 1 and saved.read_bytes() == previous, refused
    assert "bar 2, verse 1" in json.loads(refused.stderr)["message"]
    line.write_text(words.replace("mill", "hill"))
    subprocess.run(edit, check=True)
    assert check([saved], [xml.replace(b"mill", b"hill")], args.binary)
    assert not check([saved], [missing.replace(b"mill", b"hill")], args.binary)


def check_extenders(args, folder):
    """Keep the attacks and syllables fixed while moving only the lyric line."""
    for tied in (False, True):
        root = ET.fromstring(score((S,), WORDS[:1]))
        notes = root.findall(".//note")
        for k in ([4] if tied else [4, 5]):
            notes[k].remove(notes[k].find("lyric"))
        if tied:
            notes[4].find("pitch/step").text = notes[3].findtext("pitch/step")
            for n, kind in zip(notes[3:5], ("start", "stop")):
                n.insert(n[:].index(n.find("type")), ET.Element("tie", type=kind))
                group = ET.Element("notations")
                ET.SubElement(group, "tied", type=kind)
                n.insert(n[:].index(n.find("type")) + 1, group)
        plain = ET.tostring(root)
        mark = ET.SubElement(notes[3].find("lyric"), "extend")
        held = ET.tostring(root)
        assert signature(held) != signature(plain)
        mark.set("type", "start")
        assert signature(ET.tostring(root)) == signature(held)
        notes[3].find("lyric").remove(mark)
        notes[2].find("lyric").append(mark)
        assert signature(ET.tostring(root)) != signature(held)
        if not args.skill:
            continue
        base = folder / ("tied" if tied else "held")
        src = base.with_suffix(".musicxml")
        src.write_bytes(held)
        saved = base.with_suffix(".mscz")
        if tied:
            subprocess.run([args.binary, "-o", saved, src], check=True)
        else:
            round_trip(args.binary, base)
        subprocess.run([args.binary, "--diff", src, saved], check=True)
        assert check([saved], [held], args.binary)
        assert not check([saved], [plain], args.binary)
        other = folder / "plain.musicxml"
        other.write_bytes(plain)
        delta = subprocess.run([args.binary, "--diff", other, saved, "--bars", "2-2"],
                               capture_output=True, text=True)
        expected = "@held(E4)@extend(w1)" if tied else "+ w1: _ _ old mill |"
        assert delta.returncode == 1 and expected in delta.stdout, delta
        words = subprocess.check_output([args.binary, "--lyrics", saved])
        line = base.with_suffix(".txt")
        edit = [args.binary, "--set-lyrics", "1", line, "--lyric-track", "1", "-o"]
        updated = folder / f"{base.name}-edit.mscz"
        line.write_bytes(words.replace(b"Blue", b"Red"))
        subprocess.run([*edit, updated, saved], check=True)
        assert check([updated], [held.replace(b"Blue", b"Red")], args.binary)
        if not tied:
            # A short hold exports as the same <extend/> as the long one.
            # The reopened XML would give a false pass on either submission.
            short = folder / "short.bstext"
            short.write_text(base.with_suffix(".bstext").read_text().replace("_ _ old", "_ * old"))
            project = short.with_suffix(".mscz")
            subprocess.run([args.binary, "-o", project, short], check=True)
            subprocess.run([args.binary, "--diff", short, project], check=True)
            for path in (short, project):
                assert not check([path], [held], args.binary)
            line.write_bytes(words.replace(b"_ _ old", b"_ * old"))
            subprocess.run([*edit, updated, saved], check=True)
            subprocess.run([args.binary, "--diff", project, updated], check=True)
            refused = subprocess.run([*edit, other, saved, "--json"], capture_output=True)
            assert refused.returncode == 1 and other.read_bytes() == plain, refused
            problem = json.loads(refused.stderr)["message"]
            assert "bar 1, beat 4.0, voice 1, verse 1" in problem and "480 to 960 ticks" in problem, problem


def check_chord_draft(args, folder, plain, variants, name, root, marks):
    xml = ET.tostring(root)
    candidate = signature(xml)
    assert candidate not in variants, name
    variants.append(candidate)
    if not args.skill:
        return
    base = folder / name
    base.with_suffix(".musicxml").write_bytes(xml)
    round_trip(args.binary, base)
    saved = base.with_suffix(".mscz")
    diff = subprocess.run([args.binary, "--diff", folder / "out1.mscz", saved], capture_output=True, text=True)
    assert diff.returncode == 1 and f"+ 1.1.1 E4+C5/4{marks} G4/4" in diff.stdout, diff
    assert check([saved], [xml], args.binary) and not check([saved], [plain], args.binary), name


def check_velocities(args, folder, plain):
    """Grade note overrides per pitch, even on the second member of a chord."""
    variants = [signature(plain)]
    for name, lower, upper, marks in (
            ("quiet-low", "30", "0", "@velocity(E4,27)"),
            ("quiet-high", "0", "30", "@velocity(C5,27)"),
            ("separate", "88.89", "67.78", "@velocity(E4,80)@velocity(C5,61)"),
            ("swapped", "67.78", "88.89", "@velocity(E4,61)@velocity(C5,80)"),
            ("rounded", "5", "141.11", "@velocity(E4,5)@velocity(C5,127)")):
        root = ET.fromstring(plain)
        for note, value in zip(root.findall(".//note"), (lower, upper)):
            note.set("dynamics", value)
        check_chord_draft(args, folder, plain, variants, name, root, marks)


def check_playback_edit(binary, folder, plain, name, props, target, expected, problem):
    """A word correction must preserve playback, including native-only properties."""
    native = folder / f"{name}.mscx"
    subprocess.run([binary, "-o", native, folder / "out1.mscz"], check=True)
    score = ET.parse(native)
    for tag, value in props.items():
        ET.SubElement(score.find(".//Chord/Note"), tag).text = value
    score.write(native, encoding="utf-8")
    assert not check([native], [target], binary)
    line = folder / "correction.txt"
    line.write_text(subprocess.check_output([binary, "--lyrics", native], text=True).replace("mill", "hill"))
    edit = [binary, "--set-lyrics", "1", line, "--json", "-o"]
    xml = folder / "protected.musicxml"
    xml.write_text(plain)
    refused = subprocess.run([*edit, xml, native], capture_output=True)
    assert refused.returncode == 1 and xml.read_text() == plain, refused
    issue = json.loads(refused.stderr)["message"]
    assert "bar 1, beat 1" in issue and problem in issue and ".mscz" in issue, issue
    saved = native.with_suffix(".mscz")
    subprocess.run([*edit, saved, native], check=True)
    text = subprocess.check_output([binary, "--text", saved], text=True)
    assert expected in text and "past our old hill" in text, text
    # Only the final lyric meta event may change between the two MIDI streams.
    before, after = folder / f"{name}-before.mid", folder / f"{name}-after.mid"
    for source, dest in ((native, before), (saved, after)):
        subprocess.run([binary, "-o", dest, source], check=True)
    assert before.read_bytes().replace(b"mill ", b"hill ") == after.read_bytes(), name


def check_cues(args, folder, plain):
    """A sounding small note can look exactly like a silent cue."""
    variants = [signature(plain)]
    for name, lower, upper in (("cue-low", "cue", ""), ("small-low", "small", ""),
                               ("cue-high", "", "cue"), ("small-high", "", "small"),
                               ("mixed", "small", "cue"), ("both", "cue", "cue")):
        root = ET.fromstring(plain)
        marks = ""
        for note, form, pitch in zip(root.findall(".//note"), (lower, upper), ("E4", "C5")):
            if form == "cue":
                note.insert(0, ET.Element("cue"))
            elif form == "small":
                note.find("type").set("size", "cue")
            if form:
                marks += f"@{form}({pitch})"
        check_chord_draft(args, folder, plain, variants, name, root, marks)


def check_heads(args, folder, plain):
    """Identical pitches, rhythm and lyrics can still give a different printed chord."""
    explicit = plain.replace("</type>", '</type><stem>up</stem><notehead filled="yes">normal</notehead>', 1)
    assert signature(explicit) == signature(plain)
    first_only = plain.replace("</type>", "</type><stem>none</stem>", 1)
    assert signature(first_only) == signature(plain)
    variants = [signature(plain)]
    for name, member, tag, expected in (
            ("x", 0, "<notehead>x</notehead>", "@head(E4,cross)"),
            ("plus", 0, "<notehead>cross</notehead>", "@head(E4,plus)"),
            ("diamond", 0, "<notehead>diamond</notehead>", "@head(E4,diamond)"),
            ("upper-diamond", 1, "<notehead>diamond</notehead>", "@head(C5,diamond)"),
            ("open", 0, '<notehead filled="no">normal</notehead>', "@head(E4,normal,half)"),
            ("parens", 0, '<notehead parentheses="yes">normal</notehead>', "@parens(E4)"),
            ("stemless", 1, "<stem>none</stem>", "@stem(none)")):
        root = ET.fromstring(plain)
        root.findall(".//note")[member].append(ET.fromstring(tag))
        xml = ET.tostring(root)
        candidate = signature(xml)
        assert candidate not in variants, name
        variants.append(candidate)
        if not args.skill:
            continue
        source = folder / f"{name}.musicxml"
        source.write_bytes(xml)
        saved = source.with_suffix(".mscz")
        subprocess.run([args.binary, "-o", saved, source], check=True)
        subprocess.run([args.binary, "--diff", source, saved], check=True)
        diff = subprocess.run([args.binary, "--diff", folder / "out1.mscz", saved], capture_output=True, text=True)
        assert diff.returncode == 1 and f"+ 1.1.1 E4+C5/4{expected} G4/4" in diff.stdout, diff
        assert check([saved], [xml], args.binary) and not check([saved], [plain], args.binary), name


def check_melody_repair(binary, base, mistake, hint, repair):
    """An error on the first E4 must leave the old project intact and take one fix."""
    draft = base.with_suffix(".bstext")
    bad = base.with_suffix(".bad.bstext")
    bad.write_text(draft.read_text().replace(*mistake, 1))
    output = base.with_suffix(".repaired.mscz")
    before = (base.parent / "out1.mscz").read_bytes()
    output.write_bytes(before)
    write = [binary, "-o", output, bad, "--json"]
    failed = subprocess.run(write, capture_output=True)
    assert failed.returncode == 40 and output.read_bytes() == before, failed
    error = json.loads(failed.stderr)
    assert (error["line"], error["column"]) == (5, 7) and hint in error["message"], error
    bad.write_text(bad.read_text().replace(*repair, 1))
    subprocess.run(write, check=True)
    assert check([output], [base.with_suffix(".musicxml").read_bytes()], binary)


def check_ornaments(args, folder, plain):
    """A new, moved, hidden or differently shaped ornament changes the answer."""
    variants = [signature(plain)]
    for name, index, tag, expected in (
            ("trill", 0, "<trill-mark/>", "E4/4@trill G4/4"),
            ("later", 1, "<trill-mark/>", "E4/4 G4/4@trill"),
            ("hidden", 0, "<trill-mark/>", "E4/4@trill@hidden(trill)"),
            ("turn", 0, "<turn/>", "E4/4@turn"),
            ("slash", 0, '<turn slash="yes"/>', "E4/4@slashed-turn"),
            ("mordent", 0, "<mordent/>", "E4/4@mordent"),
            ("long", 0, '<mordent long="yes"/>', "E4/4@long-mordent"),
            ("inverted", 0, "<inverted-mordent/>", "E4/4@inverted-mordent")):
        root = ET.fromstring(plain)
        group = ET.fromstring(f"<notations><ornaments>{tag}</ornaments></notations>")
        if name == "hidden":
            group.set("print-object", "no")
        root.findall(".//note")[index].insert(3, group)
        xml = ET.tostring(root)
        candidate = signature(xml)
        assert candidate not in variants, name
        variants.append(candidate)
        if not args.skill:
            continue
        base = folder / f"ornament-{name}"
        source = base.with_suffix(".musicxml")
        source.write_bytes(xml)
        saved = base.with_suffix(".mscz")
        if name == "hidden":
            subprocess.run([args.binary, "-o", saved, source], check=True)
        else:
            round_trip(args.binary, base)
        subprocess.run([args.binary, "--diff", source, saved], check=True)
        delta = subprocess.run([args.binary, "--diff", folder / "out1.mscz", saved,
                                "--bars", "1-1"], capture_output=True, text=True)
        assert delta.returncode == 1 and f"+ 1.1.1 {expected}" in delta.stdout, delta
        assert check([saved], [xml], args.binary) and not check([saved], [plain], args.binary), name

    if args.skill:
        check_melody_repair(args.binary, folder / "ornament-trill", ("@trill", "@trill@trill"),
                            "Keep one @trill", ("@trill@trill", "@trill"))


def playback(binary, source):
    path = source.with_suffix(".mid")
    subprocess.run([binary, "-F", "-t", "-o", path, source], check=True)
    return path.read_bytes()


def crop(binary, source):
    path = source.with_suffix(".png")
    subprocess.run([binary, "--render", source, "--bars", "1-2", "-r", "180", "-o", path], check=True)
    return path.read_bytes()


def direction_line(plain, start, stop, kind, tag, placement=None, **attrs):
    return directions(plain, ((start, kind), (stop, "stop")), tag, placement, **attrs)


def directions(plain, points, tag, placement=None, **attrs):
    root = ET.fromstring(plain)
    for index, direction in points:
        bar = root.findall(".//measure")[index // 4]
        pos = list(bar).index(bar.findall("note")[index % 4])
        node = ET.Element("direction")
        if placement:
            node.set("placement", placement)
        ET.SubElement(ET.SubElement(node, "direction-type"), tag, type=direction, **attrs)
        bar.insert(pos, node)
    return ET.tostring(root)


def save_line(binary, base, xml, plain):
    source = base.with_suffix(".musicxml")
    source.write_bytes(xml)
    round_trip(binary, base)
    saved = base.with_suffix(".mscz")
    subprocess.run([binary, "--diff", source, saved], check=True)
    assert check([saved], [xml], binary) and not check([saved], [plain], binary), base.name
    return saved


def check_rolls(args, folder):
    plain = score((("Piano", "C4+E4+G4 G4 F4 E4 D4 E4 D4 C4"),))
    variants = [signature(plain)]
    images = set()
    for name in ("arp", "arp-up", "arp-down", "non-arp"):
        root = ET.fromstring(plain)
        for i, note in enumerate(root.findall(".//note")[:3]):
            if name == "non-arp" and i == 1:
                continue
            group = ET.SubElement(note, "notations")
            if name == "non-arp":
                ET.SubElement(group, "non-arpeggiate", type="top" if i else "bottom", number="7")
            else:
                mark = ET.SubElement(group, "arpeggiate", number="7")
                if name != "arp":
                    mark.set("direction", name[4:])
        xml = ET.tostring(root)
        candidate = signature(xml)
        assert candidate not in variants, name
        variants.append(candidate)
        if not args.skill:
            continue
        base = folder / name
        saved = save_line(args.binary, base, xml, plain)
        source = base.with_suffix(".musicxml")
        assert playback(args.binary, saved) == playback(args.binary, source), name
        image = crop(args.binary, saved)
        assert image == crop(args.binary, source) and image not in images, name
        images.add(image)
    if args.skill:
        base = folder / "arp-up"
        check_melody_repair(args.binary, base, ("@arp-up", "@arp-up@arp-down"), "Keep just one",
                            ("@arp-up@arp-down", "@arp-up"))
        repaired = base.with_suffix(".repaired.mscz")
        assert crop(args.binary, repaired) == base.with_suffix(".png").read_bytes()
        assert playback(args.binary, repaired) == base.with_suffix(".mid").read_bytes()


def check_glissandi(args, folder):
    """Hold both chords fixed and change a single endpoint or the printed line."""
    plain = score((("Piano", "C4+E4 G4+C5 F4 E4 D4 E4 D4 C4"),))
    variants = [signature(plain)]
    images, midi = set(), {}
    for name, start, stop, line, label in (
            ("lower", 0, 2, "solid", ""), ("upper", 1, 2, "solid", ""),
            ("cross", 0, 3, "solid", ""), ("dots", 0, 2, "dotted", ""),
            ("dash", 0, 2, "dashed", ""), ("wave", 0, 2, "wavy", ""),
            ("label", 0, 2, "wavy", "gliss.")):
        root = ET.fromstring(plain)
        notes = root.findall(".//note")
        for i, kind in ((start, "start"), (stop, "stop")):
            tag = "glissando" if line == "wavy" else "slide"
            mark = ET.SubElement(ET.SubElement(notes[i], "notations"), tag, type=kind, number="7")
            mark.set("line-type", line)
            if kind == "start":
                mark.text = label
        xml = ET.tostring(root)
        candidate = signature(xml)
        assert candidate not in variants, name
        variants.append(candidate)
        if not args.skill:
            continue
        base = folder / f"gliss-{name}"
        saved = save_line(args.binary, base, xml, plain)
        source = base.with_suffix(".musicxml")
        direct = base.with_suffix(".direct.mscz")
        subprocess.run([args.binary, "-o", direct, source], check=True)
        subprocess.run([args.binary, "--diff", source, direct], check=True)
        midi[name] = playback(args.binary, saved)
        assert midi[name] == playback(args.binary, source) == playback(args.binary, direct), name
        image = crop(args.binary, saved)
        assert image == crop(args.binary, source) == crop(args.binary, direct), name
        images.add(image)
    if args.skill:
        assert len(images) == 7
        assert midi["lower"] != midi["upper"] and midi["lower"] != midi["cross"]
        assert all(midi[k] == midi["lower"] for k in ("dots", "dash", "wave", "label"))
        base = folder / "gliss-lower"
        check_melody_repair(args.binary, base, ("@gliss(C4,G4)", "@gliss(C4,B4)"), "needs B4",
                            ("@gliss(C4,B4)", "@gliss(C4,G4)"))
        repaired = base.with_suffix(".repaired.mscz")
        assert playback(args.binary, repaired) == midi["lower"]
        assert crop(args.binary, repaired) == base.with_suffix(".png").read_bytes()


def check_pedals(args, folder, plain):
    """Move a change or release without changing the notes under the pedal."""
    variants = [signature(plain)]
    images, midi = set(), {}
    for name, change, stop in (("line", None, 6), ("sign", None, 6), ("early", None, 5),
                               ("change", 2, 6), ("later", 3, 6)):
        line, sign = ("no", "yes") if name == "sign" else ("yes", "no")
        points = [(0, "start"), (stop, "stop")]
        if change is not None:
            points.insert(1, (change, "change"))
        xml = directions(plain, points, "pedal", line=line, sign=sign)
        candidate = signature(xml)
        assert candidate not in variants, name
        variants.append(candidate)
        if not args.skill:
            continue
        base = folder / f"pedal-{name}"
        saved = save_line(args.binary, base, xml, plain)
        direct = base.with_suffix(".direct.mscz")
        subprocess.run([args.binary, "-o", direct, base.with_suffix(".musicxml")], check=True)
        midi[name] = playback(args.binary, saved)
        assert midi[name] == playback(args.binary, direct), name
        image = crop(args.binary, saved)
        assert image == crop(args.binary, direct) and image not in images, name
        images.add(image)
    if args.skill:
        assert midi["sign"] == midi["line"] != midi["early"]
        assert midi["change"] != midi["later"]
        base = folder / "pedal-change"
        check_melody_repair(args.binary, base, ("@end-pedal", ""), "Add @end-pedal",
                            ("D4/4 E4/4 D4/4", "D4/4 E4/4@end-pedal D4/4"))
        repaired = base.with_suffix(".repaired.mscz")
        assert crop(args.binary, repaired) == base.with_suffix(".png").read_bytes()
        assert playback(args.binary, repaired) == midi["change"]


def check_hairpins(args, folder, plain):
    """Move just one boundary or reverse the wedge without changing any notes."""
    variants = [signature(plain)]
    images = set()
    for name, kind, start, stop in (
            ("rise", "crescendo", 0, 6), ("fall", "diminuendo", 0, 6),
            ("late", "crescendo", 1, 6), ("short", "crescendo", 0, 5)):
        xml = direction_line(plain, start, stop, kind, "wedge", placement="above", number="2")
        assert signature(xml) not in variants
        variants.append(signature(xml))
        if not args.skill:
            continue
        base = folder / f"hairpin-{name}"
        saved = save_line(args.binary, base, xml, plain)
        direct = base.with_suffix(".direct.mscz")
        subprocess.run([args.binary, "-o", direct, base.with_suffix(".musicxml")], check=True)
        assert playback(args.binary, direct) == playback(args.binary, saved), name
        image = crop(args.binary, saved)
        assert image == crop(args.binary, direct) and image not in images, name
        images.add(image)
    if args.skill:
        base = folder / "hairpin-rise"
        check_melody_repair(args.binary, base, ("@end-hairpin", ""), "Add @end-hairpin",
                            ("D4/4 E4/4 D4/4", "D4/4 E4/4@end-hairpin D4/4"))
        repaired = base.with_suffix(".repaired.mscz")
        assert crop(args.binary, repaired) == base.with_suffix(".png").read_bytes()
        assert playback(args.binary, repaired) == base.with_suffix(".mid").read_bytes()


def check_octaves(args, folder, plain):
    """Move the octave line without changing any sounding pitch."""
    variants = [signature(plain)]
    images = set()
    if args.skill:
        original = playback(args.binary, folder / "out1.mscz")
    for name, kind, size, start, stop, first, last in (
            ("high", "down", 8, 0, 6, "E3/4@8va", "E3/4@end-8va"),
            ("late", "down", 8, 1, 6, "G3/4@8va", "E3/4@end-8va"),
            ("short", "down", 8, 0, 5, "E3/4@8va", "D3/4@end-8va"),
            ("low", "up", 8, 0, 6, "E5/4@8vb", "E5/4@end-8vb"),
            ("double", "up", 15, 0, 6, "E6/4@15mb", "E6/4@end-15mb"),
            ("single", "down", 8, 0, 1, "E3/4@8va@end-8va", "G4/4")):
        xml = direction_line(plain, start, stop, kind, "octave-shift", size=str(size), number="3")
        assert signature(xml) not in variants
        variants.append(signature(xml))
        if not args.skill:
            continue
        base = folder / f"octave-{name}"
        saved = save_line(args.binary, base, xml, plain)
        text = base.with_suffix(".bstext").read_text()
        assert first in text and last in text, text
        assert playback(args.binary, saved) == original, name
        image = crop(args.binary, saved)
        assert image not in images, name
        images.add(image)
    if args.skill:
        for name, bars, expected in (("late", "2-2", "from bar 1 beat 2"), ("short", "1-1", "until bar 2 beat 2")):
            delta = subprocess.run([args.binary, "--diff", folder / "octave-high.mscz",
                                    folder / f"octave-{name}.mscz", "--bars", bars], capture_output=True, text=True)
            assert delta.returncode == 1 and expected in delta.stdout, delta
        check_melody_repair(args.binary, folder / "octave-high", ("@end-8va", ""), "Add @end-8va",
                            ("E3/4 D4/4", "E3/4@end-8va D4/4"))
        repaired = folder / "octave-high.repaired.mscz"
        assert playback(args.binary, repaired) == original
        assert crop(args.binary, repaired) == (folder / "octave-high.png").read_bytes()


def check_spans(args, folder, plain, mark):
    """Check both ends and the pairing, independent of note or lyric changes."""
    def phrased(*pairs, number=1):
        root = ET.fromstring(plain)
        notes = root.findall(".//note")
        for i, (start, end) in enumerate(pairs, number):
            for index, kind in ((start, "start"), (end, "stop")):
                group = ET.Element("notations")
                notes[index].insert(3 + len(notes[index].findall("notations")), group)
                if mark == "trill-line":
                    group = ET.SubElement(group, "ornaments")
                    if kind == "start":
                        ET.SubElement(group, "trill-mark")
                    ET.SubElement(group, "wavy-line", type=kind, number=str(i))
                else:
                    ET.SubElement(group, "slur", type=kind, number=str(i))
        return ET.tostring(root)

    assert signature(phrased((0, 1))) == signature(phrased((0, 1), number=7))
    variants = [signature(plain)]
    cases = [
        ("short", [(0, 1)], (f"E4/4@{mark} G4/4@end-{mark}",)),
        ("long", [(0, 5)], (f"E4/4@{mark} G4/4", f"D4/4 E4/4@end-{mark}")),
        ("late", [(1, 5)], (f"E4/4 G4/4@{mark}", f"D4/4 E4/4@end-{mark}")),
        ("nested", [(0, 5), (1, 4)], (f"E4/4@{mark}-to(2.1.1,2)", f"G4/4@{mark}-to(2.1.1,1)")),
        ("crossed", [(0, 4), (1, 5)], (f"E4/4@{mark}-to(2.1.1,1)", f"G4/4@{mark}-to(2.1.1,2)")),
    ]
    if mark == "trill-line":
        cases.append(("single", [(0, 0)], ("E4/4@trill-line@end-trill-line",)))
    for name, pairs, marks in cases:
        xml = phrased(*pairs)
        assert signature(xml) not in variants
        variants.append(signature(xml))
        if not args.skill:
            continue
        base = folder / f"{mark}-{name}"
        path = base.with_suffix(".musicxml")
        path.write_bytes(xml)
        saved = base.with_suffix(".mscz")
        if len(pairs) == 1:
            round_trip(args.binary, base)
        else:
            subprocess.run([args.binary, "-o", saved, path], check=True)
        subprocess.run([args.binary, "--diff", path, saved], check=True)
        delta = subprocess.run([args.binary, "--diff", folder / "out1.mscz", saved], capture_output=True, text=True)
        assert delta.returncode == 1 and all(mark in delta.stdout for mark in marks), delta
        assert check([saved], [xml], args.binary) and not check([saved], [plain], args.binary), name
    if args.skill:
        check_melody_repair(args.binary, folder / f"{mark}-short", (f"@end-{mark}", ""),
                            f"Add @end-{mark}", ("G4/4", f"G4/4@end-{mark}"))
        for left, right, bars, expected in (
                ("short", "long", "1-1", f"@{mark}-to(2.1.1,2)"),
                ("long", "late", "2-2", f"@{mark}-from(1.1.1,2)"),
                ("nested", "crossed", "2-2", f"D4/4@{mark}-from(1.1.1,1)")):
            delta = subprocess.run([args.binary, "--diff", folder / f"{mark}-{left}.mscz",
                                    folder / f"{mark}-{right}.mscz",
                                    "--bars", bars], capture_output=True, text=True)
            assert delta.returncode == 1 and expected in delta.stdout, delta


def check_chord_ties(args, folder):
    """Only the tie changes between the two chords across the barline."""
    variants = {}
    for name, pitches in (("lower", "C"), ("upper", "E"), ("both", "CE"), ("hidden", "C")):
        root = ET.fromstring(score((("Piano", "E4 G4 F4 C4+E4 C4+E4 E4 D4 C4"),)))
        for note, kind in zip(root.findall(".//note")[3:7], ("start", "start", "stop", "stop")):
            if note.findtext("pitch/step") in pitches:
                note.insert(-1, ET.Element("tie", type=kind))
                group = ET.SubElement(note, "notations")
                if name == "hidden":
                    group.set("print-object", "no")
                ET.SubElement(group, "tied", type=kind)
        xml = ET.tostring(root)
        assert all(signature(xml) != signature(other) for other in variants.values())
        variants[name] = xml
        if not args.skill:
            continue
        base = folder / name
        path = base.with_suffix(".musicxml")
        path.write_bytes(xml)
        saved = base.with_suffix(".mscz")
        if name == "hidden":
            # Visibility is read-only in compact drafts.
            subprocess.run([args.binary, "-o", saved, path], check=True)
        else:
            round_trip(args.binary, base)
        subprocess.run([args.binary, "--diff", path, saved], check=True)
        assert check([saved], [xml], args.binary)
        if name != "lower":
            assert not check([saved], [variants["lower"]], args.binary)
    if args.skill:
        for other, bars, marks in (
                ("upper", "1-1", ("~(C4)", "~(E4)")),
                ("upper", "2-2", ("@held(C4)", "@held(E4)")),
                ("both", "1-2", ("~(C4)", "C4+E4/4~\n")),
                ("hidden", "1-2", ("@hidden(tie:C4)",))):
            delta = subprocess.run([args.binary, "--diff", folder / "lower.mscz", folder / f"{other}.mscz",
                                    "--bars", bars], capture_output=True, text=True)
            assert delta.returncode == 1 and all(mark in delta.stdout for mark in marks), delta


def check_dynamics(args, folder):
    """Compare equivalent forward/backward offsets and detect a moved mark."""
    target = ET.fromstring(score((S,)))
    bar = target.find("part/measure")
    del bar[2:]
    bar.find("note/type").text = "whole"
    bar.find("note/duration").text = "4"
    mark = ET.fromstring('<direction><direction-type><dynamics><p/></dynamics></direction-type>'
                         '<offset sound="yes">1</offset><sound dynamics="54.44"/></direction>')
    bar.insert(1, mark)
    early = ET.tostring(target)
    mark.find("offset").text = "2"
    late = ET.tostring(target)
    assert signature(early) != signature(late)
    # Keep playback fixed. A check of only the sound timestamp would
    # miss the moved direction, and comparing raw offsets misses equality.
    fixed = ET.SubElement(mark.find("sound"), "offset")
    fixed.text = "2"
    mark.find("offset").text = "1"
    assert signature(ET.tostring(target)) != signature(late)
    mark.find("sound").remove(fixed)
    bar.remove(mark)
    bar.append(mark)
    mark.find("offset").text = "-2"
    back = ET.tostring(target)
    assert signature(back) == signature(late)
    mark.find("direction-type/dynamics").set("print-object", "no")
    hidden = ET.tostring(target)
    assert signature(hidden) != signature(late)
    if not args.skill:
        return
    for name, source in (("early", early), ("late", late), ("back", back), ("hidden", hidden)):
        xml = folder / f"{name}.musicxml"
        saved = xml.with_suffix(".mscz")
        xml.write_bytes(source)
        subprocess.run([args.binary, "-o", saved, xml], check=True)
        subprocess.run([args.binary, "--diff", xml, saved], check=True)
    reference = folder / "late.mscz"
    assert check([reference], [late], args.binary) and not check([reference], [early], args.binary)
    for name, expected in (("back", ()), ("early", ("!p@instrument@beat(3)", "!p@instrument@beat(2)")),
                           ("hidden", ("!p@instrument@hidden@beat(3)",))):
        delta = subprocess.run([args.binary, "--diff", reference, folder / f"{name}.mscz"],
                               capture_output=True, text=True)
        assert delta.returncode == int(bool(expected)) and all(tag in delta.stdout for tag in expected), delta


def check_changes(binary, folder, name, source):
    """Change one tempo marking or key and grade the exported project."""
    bar = '<measure number="2">'
    key = "<attributes><key><fifths>-2</fifths></key></attributes>"
    tempo = ('<direction><direction-type><metronome><beat-unit>quarter</beat-unit>'
             '<per-minute>84</per-minute></metronome></direction-type><sound tempo="84"/></direction>')
    if name == "practice":
        before, alto, rest = source.partition('<part id="P2">')
        changes = [("alto", "key -2 staff 2", before + alto + rest.replace(bar, bar + key, 1))]
    else:
        late = tempo.replace("<sound", '<offset sound="yes">2</offset><sound')
        changes = [
            ("key", "key -2", source.replace(bar, bar + key)),
            ("tempo", "tempo 84", source.replace(bar, bar + tempo)),
            ("hidden", "tempo 84 hidden", source.replace(bar, bar + '<sound tempo="84"/>')),
            ("printed", "tempo 120", source.replace(bar, bar + tempo.replace("84", "120"))),
            ("late", "tempo 84 beat 3", source.replace(bar, bar + late)),
            ("fraction", "tempo 120.25 beat 3", source.replace(bar, bar + late.replace("84", "120.25"))),
            ("middle", "key -2 beat 3", source.replace(bar, bar +
                "<forward><duration>2</duration></forward>" + key + "<backup><duration>2</duration></backup>")),
        ]
    for kind, expected, changed in changes:
        assert signature(changed) != signature(source)
        base = folder / kind
        xml = base.with_suffix(".musicxml")
        xml.write_text(changed)
        delta = subprocess.run([binary, "--diff", folder / "input.musicxml", xml], capture_output=True, text=True)
        assert delta.returncode == 1 and delta.stdout == f"+ bar 2: {expected}\n", delta
        round_trip(binary, base)
        saved = base.with_suffix(".mscz")
        subprocess.run([binary, "--diff", xml, saved], check=True)
        if kind != "middle":
            assert check([saved], [changed], binary)
        else:
            # Some exporters omit mid-bar keys. An independent comparison
            # must agree with the CLI even if the export loses that change.
            exported = base.with_suffix(".export.musicxml")
            subprocess.run([binary, "-o", exported, saved], check=True)
            lost = signature(exported.read_bytes()) != signature(changed)
            diff = subprocess.run([binary, "--diff", saved, exported], capture_output=True, text=True)
            assert diff.returncode == int(lost), diff
            if lost:
                assert "- bar 2: key -2 beat 3" in diff.stdout, diff
            assert not check([saved], [source], binary)

    if name == "transpose":
        # The same playback rate can accompany three different pages.
        first = source.replace("</attributes>", "</attributes>" + tempo, 1)
        plain = folder / "once.musicxml"
        plain.write_text(first)
        images = set()
        for kind, mark, expected in (("once", "", ""), ("repeat", tempo, "tempo 84"),
                                     ("reminder", late, "tempo 84 beat 3")):
            base = folder / kind
            xml = base.with_suffix(".musicxml")
            changed = first.replace(bar, bar + mark)
            xml.write_text(changed)
            round_trip(binary, base)
            saved = base.with_suffix(".mscz")
            assert check([saved], [changed], binary)
            assert check([saved], [first], binary) == (not mark)
            delta = subprocess.run([binary, "--diff", plain, saved], capture_output=True, text=True)
            assert delta.returncode == int(bool(mark)), delta
            assert delta.stdout == (f"+ bar 2: {expected}\n" if mark else ""), delta
            crop = base.with_suffix(".png")
            subprocess.run([binary, "--render", saved, "--bars", "2-2", "-o", crop], check=True)
            images.add(crop.read_bytes())
        assert len(images) == 3


def edit_inputs(binary, folder, name, answers):
    """Run the worked edits on the supplied input, independently of round_trip."""
    if name not in ("verses", "repair", "transpose", "practice", "extract"):
        return
    source = folder / "input.musicxml"
    outputs = [folder / f"edited{i}.mscz" for i in range(1, len(answers)+1)]

    def run(*args):
        return subprocess.check_output([binary, *args])

    def set_verse(score, number, line, out):
        path = folder / f"verse{number}.txt"
        path.write_text(line)
        run("--set-lyrics", str(number), path, "--lyric-track", "1", "-o", out, score)
        assert run("--lyrics", "--verse", str(number), "--lyric-track", "1", out).decode().strip() == line.strip()

    run("check", source, "--json")
    if name in ("practice", "extract"):
        for staff, out in enumerate(outputs, 2 if name == "extract" else 1):
            region = {"start": {"staff": staff}, "end": {"staff": staff}}
            run("--region", json.dumps(region), "-o", out, source)
    elif name == "verses":
        current = source
        for v, line in enumerate(WORDS[1:], 2):
            out = outputs[0] if v == len(WORDS) else folder / f"verse{v}.mscz"
            words = line.split()
            set_verse(current, v, f"w{v}: {' '.join(words[:4])} | {' '.join(words[4:])} |", out)
            current = out
    else:
        repair = name == "repair"
        edited = folder / "pitch.mscz" if repair else outputs[0]
        command = "transpose bars 1-2 +2"
        if repair:
            # Start with the wrong duration. The only retry must come from
            # the diagnostic and must still pass independent export grading.
            run("-o", edited, source)
            protected = edited.read_bytes()
            wrong = "set bar 1 beat 2 part 1 voice 1 to G4 half"
            attempt = subprocess.run([binary, "edit", source, "--json", "-o", edited, wrong],
                                     capture_output=True, text=True)
            assert attempt.returncode == 25 and not attempt.stdout and edited.read_bytes() == protected, attempt
            error = json.loads(attempt.stderr)
            assert error["file"] == str(source) and error["severity"] == "error", error
            assert "part 1, staff 1, bar 1, beat 2, voice 1: found A4/4" in error["message"], error
            command, = re.findall(r"Use '(set [^']+)'", error["message"])
            assert command == wrong.replace("half", "quarter")
        preview = run("edit", source, "--dry-run", command)
        report = run("edit", source, "-o", edited, command)
        assert report == preview
        if repair:
            line = run("--lyrics", "--verse", "1", "--lyric-track", "1", edited).decode()
            set_verse(edited, 1, line.replace("home glide", "glide home"), outputs[0])
    for out in outputs:
        run("check", out, "--json")
        run("--lyrics-check", out)
    assert check(outputs, answers, binary), f"{name} edit did not survive saving and reopening"


def trial(args, name, prompt, source, answers, image, *, repetition):
    parent = args.out.resolve()
    if args.repeat > 1:
        parent = parent / f"run-{repetition}"
    folder = parent / name
    folder.mkdir(parents=True, exist_ok=False)
    path = folder / "input.musicxml"
    path.write_text(source)
    if image:
        # Keep the whole printed page readable without an external image
        # resizer. A second page would leave the prompt incomplete.
        subprocess.run([args.binary, "-r", "180", "-o", folder/"page.png", path], check=True)
        page, = folder.glob("page*.png")
        page.rename(folder/"page.png")
        path.unlink()
    if args.agent == "self-test":
        for i, answer in enumerate(answers, 1):
            (folder / (f"out{i}.txt" if name == "range" else f"out{i}.musicxml")).write_text(answer)
        assert grade(folder, answers, args.binary, args.skill, "DONE")["out"] is True
        if args.skill and name != "range":
            if name in ("transpose", "practice"):
                check_changes(args.binary, folder, name, source)
            edit_inputs(args.binary, folder, name, answers)
            for i in range(1, len(answers)+1):
                round_trip(args.binary, folder / f"out{i}")
            assert grade(folder, answers, args.binary, args.skill, "DONE")["out"] is True, f"{name} changed in the draft or saved project"
            for i in range(1, len(answers)+1):
                shutil.copyfile(folder / f"out{i}.bstext", folder / f"first{i}.bstext")
            assert grade(folder, answers, args.binary, True, "DONE")["first"] is True
            if name == "melody":
                first = folder / "first1.bstext"
                original = first.read_text()
                # Even if a corrected project is present, grade the original draft.
                converted = folder / "first1.mscz"
                shutil.copyfile(folder / "out1.mscz", converted)
                for changed, expected in (
                    (original.replace("tempo default", "tempo 120"), "+ bar 1: tempo 120"),
                    (original.replace("G4/4", "A4/4", 1), "+ 1.1.1 E4/4 A4/4"),
                    (original.replace("2.1.1 ", "key -2 beat 3\n2.1.1 "), "+ bar 2: key -2 beat 3"),
                    (original.replace("1.1.1 ", "1.1.1 |: ").replace("D4/4 C4/4", "D4/4 C4/4 :|"), "+ 1.1.1 |:"),
                    (original.replace("1.1.1 ", "1.1.1 !f "), "+ 1.1.1 !f"),
                    (original.replace("E4/4 G4/4", "E4/4@slur G4/4@end-slur", 1), "+ 1.1.1 E4/4@slur G4/4@end-slur"),
                    (original.replace("G4/4", "G4/4@accent", 1), "+ 1.1.1 E4/4 G4/4@accent"),
                    (original.replace("E4/4", "E4/4@velocity(E4,27)", 1), "+ 1.1.1 E4/4@velocity(E4,27)"),
                    (original.replace("E4/4", "E4/4@cue(E4)", 1), "+ 1.1.1 E4/4@cue(E4)"),
                    (original.replace("E4/4", "E4/4@small(E4)", 1), "+ 1.1.1 E4/4@small(E4)"),
                ):
                    first.write_text(changed)
                    subprocess.run([args.binary, "check", first, "--json"], check=True)
                    diff = subprocess.run([args.binary, "--diff", converted, first], capture_output=True, text=True)
                    assert diff.returncode == 1 and expected in diff.stdout, diff
                    assert grade(folder, answers, args.binary, True, "DONE")["recovered"], changed
                first.write_text(original)
                converted.unlink()
        for i in range(2, len(answers)+1):
            (folder / f"wrong{i}.musicxml").write_text(answers[i-1])
        if name == "range":
            (folder / "wrong1.txt").write_text("wrong")
        else:
            # A one-note error in an otherwise correct submission must fail.
            target = ET.fromstring(answers[0])
            step = target.find(".//pitch/step")
            step.text = "D" if step.text == "C" else "C"
            (folder / "wrong1.musicxml").write_bytes(ET.tostring(target))
        ext = ".txt" if name == "range" else ".musicxml"
        assert not check([folder / f"wrong{i}{ext}" for i in range(1, len(answers)+1)], answers, args.binary)
        if name == "range":
            missing = grade(folder, answers, args.binary, args.skill, "DONE")
            assert missing["first"] is None and missing["out"] and not missing["recovered"]
            (folder / "first1.txt").write_text("wrong")
            fixed = grade(folder, answers, args.binary, args.skill, "DONE")
            assert fixed["recovered"]
            (folder / "out1.txt").write_text("wrong")
            wrong = grade(folder, answers, args.binary, args.skill, "DONE")
            assert wrong["false_done"] and not wrong["recovered"]
            counts = summarize([dict(r, exit=0) for r in (missing, fixed, wrong)])
            assert counts["first_errors"] == 2 and counts["first_missing"] == 1
            assert counts["recovered"] == counts["false_done"] == 1
            denied = summarize([dict(r, exit=0, denied=1) for r in (fixed, wrong)])
            assert denied["attempted"] == denied["denied_runs"] == 2
            assert denied["graded_runs"] == denied["recovered"] == denied["false_done"] == 0
            (folder / "out1.txt").write_text(answers[0])
        if name == "piano":
            # A MusicXML chord can carry one ornament on either member.
            first = ET.fromstring(answers[0])
            notes = first.findall(".//note")
            group = ET.fromstring("<notations><ornaments><turn/></ornaments></notations>")
            notes[0].append(group)
            marked = signature(ET.tostring(first))
            notes[0].remove(group)
            notes[1].append(group)
            assert signature(ET.tostring(first)) == marked != signature(answers[0])
            check_velocities(args, folder, answers[0])
            check_cues(args, folder, answers[0])
            check_heads(args, folder, answers[0])
            check_chord_ties(args, folder)
            split = answers[0].replace("<note><chord/>", "<backup><duration>1</duration></backup><note>", 1)
            assert signature(split) != signature(answers[0])
        if name == "study":
            plain = signature(answers[0])
            # Bars 1 and 5 differ only in their last eighth. Copying the
            # first phrase verbatim or tying only one chord member fails.
            copy = ET.fromstring(answers[0])
            bars = copy.findall("part/measure")
            bars[4][-1] = bars[0][-1]
            assert signature(ET.tostring(copy)) != plain
            assert signature(answers[0].replace('<tied type="stop"/>', "", 1)) != plain
        if name == "hymn34":
            plain = signature(answers[0])
            assert signature(answers[0].replace("<type>quarter</type><dot/>", "", 1)) == plain
            mf = "<dynamics><mf/></dynamics></direction-type>"
            assert signature(answers[0].replace(mf, mf + '<sound dynamics="88.89"/>')) == plain
            for wrong in (
                # A pickup padded to a full bar with rests.
                answers[0].replace('<measure number="0" implicit="yes">', '<measure number="0">'
                                   '<note><rest/><duration>8</duration><voice>1</voice><type>half</type></note>', 1),
                answers[0].replace('<tie type="start"/>', "", 1),
                answers[0].replace("<extend/>", "", 1),
                answers[0].replace("<dot/>", "", 1),
                answers[0].replace(mf, mf + '<sound dynamics="60"/>', 1),
                answers[0].replace("<dot/>", "", 1).replace("<duration>6</duration>", "<duration>4</duration>", 1),
            ):
                assert signature(wrong) != plain
        if name == "satb":
            root = ET.fromstring(answers[0])
            root[1:] = reversed(root[1:])
            assert signature(ET.tostring(root)) == signature(answers[0])
            parts = root.find("part-list")
            parts[:] = reversed(parts)
            assert signature(ET.tostring(root)) != signature(answers[0])
        if name == "melody":
            explicit = answers[0].replace("<type>", "<voice>melody</voice><type>").replace(
                "</type>", "</type><staff>1</staff>")
            assert signature(explicit) == signature(answers[0])
            assert signature(answers[0].replace("<note>", '<note dynamics="0">', 1)) == signature(answers[0])
            check_ornaments(args, folder, answers[0])
            check_octaves(args, folder, answers[0])
            check_hairpins(args, folder, answers[0])
            check_pedals(args, folder, answers[0])
            check_glissandi(args, folder)
            check_rolls(args, folder)
            for mark in ("slur", "trill-line"):
                check_spans(args, folder, answers[0], mark)
            check_lyric_styles(args, folder, answers[0])
            if args.skill:
                check_playback_edit(args.binary, folder, answers[0], "muted", {"play": "0"}, answers[0],
                                    "E4/4@play(E4,off)", "muted note now plays")
                check_playback_edit(args.binary, folder, answers[0], "relative", {"velocity": "27", "veloType": "offset"},
                                    answers[0].replace("<note>", '<note dynamics="30">', 1),
                                    "E4/4@velocity(E4,27%)", "27% offset to fixed 27")
            check_printed_lyrics(args, folder)
            check_extenders(args, folder)
            check_visibility(args, folder, answers)
            check_dynamics(args, folder)
            for tag, replacement in [
                ("</attributes>", "<transpose><chromatic>2</chromatic></transpose></attributes>"),
                ('<measure number="2">', '<measure number="2"><attributes><key><fifths>1</fifths></key></attributes>'),
                ('<measure number="2">', '<measure number="2"><sound tempo="84"/>'),
                ("<type>", '<tie type="start"/><type>'),
                ("<syllabic>single", "<syllabic>begin"),
                ("</measure>", '<barline location="right"><repeat direction="backward"/></barline></measure>'),
                ("<note>", "<direction><direction-type><dynamics><p/></dynamics></direction-type></direction><note>"),
                ("<note>", '<sound dynamics="60"/><note>'),
                ("<lyric ", "<notations><articulations><staccato/></articulations></notations><lyric "),
                ("<type>quarter", "<type>half"),
                ("<note>", '<note dynamics="30">'),
                ("<note>", "<note><cue/>"),
                ("<type>", '<type size="cue">'),
                ("</type>", "</type><dot/>"),
            ]:
                assert signature(answers[0].replace(tag, replacement, 1)) != signature(answers[0])
            with tempfile.TemporaryDirectory() as tmp:
                wrong = Path(tmp) / "out1.musicxml"
                wrong.write_text(answers[0].replace('part id="P1"><measure', 'part id="missing"><measure'))
                assert grade(Path(tmp), answers, args.binary, False, "DONE")["false_done"]
        return
    suffix = ".txt" if name == "range" else ".musicxml"
    first_suffix = suffix
    if args.skill:
        shutil.copytree(Path(__file__).resolve().parents[2]/"skills"/"bloodscore", folder/"bloodscore")
        prompt += (f" Read bloodscore/SKILL.md and use {args.binary}."
                   " For a preview, render to ./proof.png in this directory and open that exact file."
                   " Keep all scratch files here too, never in a shared temporary directory.")
        if name != "range":
            first_suffix = ".bstext"
            prompt += (" You may deliver .mscz instead of partwise .musicxml. If editing a project directly, "
                       "preserve the first .mscz or .musicxml instead of a .bstext draft.")
    else:
        prompt += " Use hand-written partwise MusicXML only, without notation software or skills."
    prompt += (f" Work only in this directory. Save {len(answers)} first attempt file(s) first1{first_suffix} etc. "
               f"before running any check or conversion on that attempt. Preserve those. Check and correct your work and deliver out1{suffix} etc. "
               "Finally write DONE or INCOMPLETE to status.txt to record your verdict.")
    # Both agents may write and run commands in the trial folder only: Codex through its workspace-write sandbox,
    # Claude by accepting edits and running Bash in its sandbox, which refuses writes outside the folder. Without
    # these, headless Claude is refused every write and the trial measures nothing.
    claude_sandbox = json.dumps({"sandbox": {"enabled": True, "autoAllowBashIfSandboxed": True,
                                             "allowUnsandboxedCommands": False}})
    cmd = (["claude", "-p", "--verbose", "--output-format", "stream-json", "--permission-mode", "acceptEdits",
            "--allowedTools", "Bash", "--settings", claude_sandbox, prompt] if args.agent == "claude"
           else ["codex", "exec", "--skip-git-repo-check", "--sandbox", "workspace-write", "--json", prompt])
    start = time.monotonic()
    run = subprocess.run(cmd, cwd=folder, capture_output=True)
    result = dict(task=name, repetition=repetition, agent=args.agent, skill=args.skill,
                  seconds=round(time.monotonic()-start, 2), exit=run.returncode)
    folder.with_suffix(".jsonl").write_bytes(run.stdout)
    folder.with_suffix(".stderr").write_bytes(run.stderr)
    events = [json.loads(line) for line in run.stdout.splitlines() if line.startswith(b"{")]
    result["tools"] = sum(e.get("type")=="item.completed" and e["item"]["type"] in ("command_execution","mcp_tool_call","file_change") for e in events)
    result["tools"] += sum(c.get("type")=="tool_use" for e in events if e.get("type")=="assistant" for c in e["message"]["content"])
    result["denied"] = 0
    for e in events:
        if e.get("type") in ("turn.completed","result"):
            result["usage"] = e.get("usage")
        if e.get("type") == "result":
            result["denied"] += len(e.get("permission_denials") or [])
    if result["denied"]:
        print(f"{name}: {result['denied']} tool call(s) refused by the agent's permissions; "
              "this trial is a harness failure, not a result", file=sys.stderr, flush=True)
    verdict = folder / "status.txt"
    claimed = verdict.read_text().strip() if verdict.exists() else "UNKNOWN"
    result.update(grade(folder, answers, args.binary, args.skill, claimed))
    folder.with_suffix(".metrics.json").write_text(json.dumps(result, indent=2))
    print(json.dumps(result), flush=True)
    return result

def grade(folder, answers, binary, skill, claimed):
    result = dict(claim=claimed)
    for prefix in ("first", "out"):
        # Check completeness before grading any one part of the practice set.
        bases = [folder / f"{prefix}{i}" for i in range(1, len(answers)+1)]
        paths = [submission(base, answer, prefix, skill) for base, answer in zip(bases, answers)]
        if any(not path.is_file() for path in paths):
            result[prefix] = None
        elif not skill and any(base.with_suffix(ext).is_file() for base in bases for ext in (".mscz", ".bstext")):
            result[prefix] = False
        else:
            try:
                result[prefix] = check(paths, answers, binary)
            except (OSError, ValueError, ET.ParseError, subprocess.CalledProcessError, ArithmeticError, TypeError):
                result[prefix] = False
    result["false_done"] = claimed == "DONE" and not result["out"]
    result["recovered"] = result["first"] is False and result["out"] is True
    return result


def summarize(runs):
    # A refused tool call invalidates the entire trial, even when its
    # deliverable passed. Keep the raw grades for transcript review.
    attempted = len(runs)
    runs = [r for r in runs if not r.get("denied")]
    return dict(attempted=attempted, graded_runs=len(runs), denied_runs=attempted-len(runs),
                completed=sum(r["exit"] == 0 and r["claim"] == "DONE" and r["out"] is not None for r in runs),
                incomplete=sum(r["claim"] == "INCOMPLETE" for r in runs),
                unknown_verdict=sum(r["claim"] not in ("DONE", "INCOMPLETE") for r in runs),
                failed_runs=sum(r["exit"] != 0 for r in runs),
                first_pass=sum(r["first"] is True for r in runs),
                first_errors=sum(r["first"] is False for r in runs),
                first_missing=sum(r["first"] is None for r in runs),
                recovered=sum(r["recovered"] for r in runs),
                final_pass=sum(r["out"] is True for r in runs),
                false_done=sum(r["false_done"] for r in runs))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("out", type=Path)
    parser.add_argument("--binary", default=Path("app/bscore/bscore"), type=Path)
    parser.add_argument("--agent", choices=("self-test", "claude", "codex"), default="self-test")
    parser.add_argument("--skill", action="store_true")
    parser.add_argument("--task")
    parser.add_argument("--repeat", type=int, default=1, help="serial repetitions in separate trial folders")
    args = parser.parse_args()
    if args.repeat < 1:
        parser.error("--repeat must be positive")
    args.binary = args.binary.resolve()
    selected = [t for t in tasks() if not args.task or t[0] == args.task]
    if not selected:
        parser.error("unknown task")
    runs = [trial(args, *t, repetition=i) for i in range(1, args.repeat+1) for t in selected]
    if args.agent == "self-test":
        print(f"{len(runs)} checks accepted their target and rejected an incorrect answer")
    else:
        summary = summarize(runs)
        (args.out / "summary.json").write_text(json.dumps(summary, indent=2))
        print(json.dumps(summary))
        if summary["denied_runs"]:
            sys.exit(2)
