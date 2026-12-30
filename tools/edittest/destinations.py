# SPDX-License-Identifier: MIT
"""Exercise real CLI destinations in disposable copies of scores and projects."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import xml.etree.ElementTree as ET
import zipfile


def tree(root):
    """Compare every entry, including empty folders, dangling links and unexpected backups."""
    result = {}
    for p in root.rglob("*"):
        if p.is_symlink():
            entry = ("link", p.lstat().st_ino, os.readlink(p))
        elif p.is_dir():
            entry = ("dir",)
        else:
            entry = ("file", p.stat().st_ino, p.read_bytes())
        result[p.relative_to(root)] = entry
    return result


# Failure.NotSupported, ConvertFailed, InFileLoad, OutFileOpen and format export refusals as process exit statuses.
NOT_SUPPORTED = 4
CONVERT_FAILED = 1303 % 256
EDIT_REFUSED = 1305 % 256
INPUT_REFUSED = 1320 % 256
OUTPUT_REFUSED = 1330 % 256
EXPORT_REFUSED = 1333 % 256


def check(binary, cwd, args, expected, protected, output=None):
    before = tree(protected)
    result = subprocess.run([binary, *args], cwd=cwd, capture_output=True, timeout=30)
    after = tree(protected)
    changed = [str(k) for k in sorted(before.keys() | after.keys()) if before.get(k) != after.get(k)]
    if output is not None and result.returncode == 0:
        if changed != [str(output.relative_to(protected))]:
            raise ValueError(f"expected just {output.name} to change, changed {changed}")
        return result
    if changed or result.returncode != expected:
        raise ValueError(f"exit {result.returncode}, expected {expected}, changed {changed}, "
                         + result.stderr.decode(errors="replace")[:250])
    if output is not None:
        return result


REGION = '{"start":{"staff":1,"measure":1},"end":{"staff":1,"measure":1}}'
CUTS = {"page": ["--page", "1"], "region": ["--region", REGION]}


def cut(binary, root, args):
    # First prove that these arguments really select only the first of two pages.
    folder = root / "original"
    folder.mkdir()
    song = folder / "Song.mscx"
    shutil.copyfile(Path(__file__).with_name("regress") / "key-at-meter.mscx", song)
    copy = root / "first.mscx"
    check(binary, root, [*args, "-o", copy, song], 0, folder)
    bars = ET.parse(copy).findall("./Score/Staff/Measure")
    if len(bars) != 1 or bars[0].findtext(".//pitch") != "64":
        raise ValueError("expected just the first bar at the independent destination")
    link = root / "cut.mscx"
    link.symlink_to(song.relative_to(root))
    check(binary, root, [*args, "-o", link, song], OUTPUT_REFUSED, root)


def music(score):
    """Pitches and tie ends on each note, grouped by staff and measure."""
    if score is None or not score.findall("Staff"):
        raise ValueError("missing score or staff")

    def notes(bar):
        return [(n.findtext("pitch"), len(n.findall("Spanner[@type='Tie']"))) for n in bar.findall(".//Note")]

    return [[notes(bar) for bar in staff.findall("Measure")] for staff in score.findall("Staff")]


def inline_parts(binary, source, root, case):
    folder = root / "original"
    folder.mkdir()
    song = folder / source.name
    shutil.copyfile(source, song)
    if case == "archive":
        copy = root / "with-parts.mscz"
        check(binary, root, ["-o", copy, song], 0, folder)
        original, = ET.parse(song).findall("./Score")
        flute, = original.findall("Score")
        with zipfile.ZipFile(copy) as archive:
            master, = [p for p in archive.namelist() if "/" not in p and p.endswith(".mscx")]
            part, = [p for p in archive.namelist() if p.startswith("Excerpts/") and p.endswith(".mscx")]
            for score, name in [(original, master), (flute, part)]:
                saved = ET.fromstring(archive.read(name)).find("Score")
                if music(saved) != music(score):
                    raise ValueError(f"notes or ties changed in {name}")
        return
    flags = ["-t"] if case == "in-place-test" else []
    check(binary, root, [*flags, "-o", song, song], OUTPUT_REFUSED if flags else NOT_SUPPORTED, root)


# The same written D belongs to timpani or to a named snare in a kit.
# Check assignments at the attack, including a change in the middle of a bar.
def mei_cases():
    pitched = ('<Instrument id="timpani"><trackName>Timpani</trackName>'
               '<instrumentId>percussion.timpani</instrumentId><Channel><program value="47"/></Channel></Instrument>')
    kit = ('<Instrument id="drumset"><useDrumset>1</useDrumset><Drum pitch="38">'
           '<head>0</head><line>3</line><voice>0</voice><name>Concert snare</name><stem>1</stem></Drum></Instrument>')
    change = f'<InstrumentChange>{kit}<init>1</init><text>Kit</text></InstrumentChange>'
    hit = "<Note><pitch>38</pitch><tpc>16</tpc></Note>"
    half = f"<Chord><durationType>half</durationType>{hit}</Chord>"

    def source(voice, instrument=pitched):
        return (f'<museScore version="4.70"><Score><Part><Staff/>{instrument}</Part>'
                f'<Staff><Measure><voice>{voice}</voice></Measure></Staff></Score></museScore>')

    yield "mei-timpani", source(half + half), None
    yield "mei-snare", source(half + half, kit), b"drum assignments"
    yield "mei-kit-change", source(half + change + half), b"drum assignments"
    for head in ("diamond", "cross", "slash"):
        marked = f"<Note><pitch>45</pitch><tpc>17</tpc><head>{head}</head></Note>"
        chord = f"<Chord><durationType>half</durationType>{hit}{marked}</Chord>"
        grace = f"<Chord><acciaccatura/><durationType>eighth</durationType>{marked}</Chord>"
        yield f"mei-chord-{head}", source(half + chord), b"noteheads"
        yield f"mei-grace-{head}", source(half + grace + half), b"noteheads"
    # The head group is ordinary here. The cross, the name or the forced
    # length comes from another setting of the note.
    for name, mark, reason in (("dead", "<dead>1</dead>", b"dead notes"),
                               ("name", "<headScheme>name-pitch</headScheme>", b"noteheads"),
                               ("length", "<headType>whole</headType>", b"noteheads")):
        marked = f"<Note>{mark}<pitch>45</pitch><tpc>17</tpc></Note>"
        yield f"mei-{name}", source(half + f"<Chord><durationType>half</durationType>{marked}</Chord>"), reason


def mei_notes(score):
    """Group the notes of these single-voice probes by attack and active drum map."""
    if score is None:
        raise ValueError("missing percussion score")
    instrument = score.find("./Part/Instrument")
    attacks = []
    for item in score.findall("./Staff/Measure/voice/*"):
        if item.tag == "InstrumentChange":
            instrument = item.find("Instrument")
        if item.tag != "Chord":
            continue
        kit = instrument is not None and instrument.findtext("useDrumset") == "1"
        drums = {d.get("pitch"): d.findtext("name") for d in instrument.findall("Drum")} if kit else {}
        notes = []
        for note in item.findall("Note"):
            pitch = note.findtext("pitch")
            looks = [note.findtext(tag, "") for tag in ("dead", "headScheme", "headType")]
            notes.append((pitch, note.findtext("head", "normal"), looks, kit, drums.get(pitch)))
        attacks.append((item.find("acciaccatura") is not None, sorted(notes)))
    return attacks


def mei_export(binary, root, source, reason):
    song, output = root / "song.mscx", root / "out.mei"
    song.write_text(source)
    output.write_bytes(b"previous edition")
    # An unsupported export must leave the whole directory intact.
    result = check(binary, root, ["-o", output, song], EXPORT_REFUSED if reason else 0, root, output)
    if result.returncode:
        if reason not in result.stderr:
            raise ValueError(f"wrong refusal: {result.stderr[:250]}")
        return
    back = root / "back.mscx"
    check(binary, root, ["-o", back, output], 0, root, back)
    expected = mei_notes(ET.parse(song).find("Score"))
    actual = mei_notes(ET.parse(back).find("Score"))
    if not expected or expected != actual:
        raise ValueError(f"MEI changed percussion or noteheads {expected} -> {actual}")


def mnx_bar(events, **part):
    sequences = [{"content": [event]} for event in events]
    return {"mnx": {"version": 4}, "global": {"measures": [{"time": {"count": 4, "unit": 4}}]},
            "parts": [{"id": "P1", "measures": [{"sequences": sequences}], **part}]}


def mnx_intervals(binary, root):
    # Sound the same seven natural notes in every part, written above
    # or below concert pitch by each simple major or perfect interval.
    song = root / "concert.mnx"
    steps = "CDEFGAB"
    pitches = [60, 62, 64, 65, 67, 69, 71]
    spellings = [14, 16, 18, 13, 15, 17, 19]
    measures = [{"sequences": [{"content": [{"duration": {"base": "whole"},
                 "notes": [{"pitch": {"step": step, "octave": 4}}]}]}]} for step in steps]
    doc = mnx_bar([])
    doc["global"]["measures"].extend({} for _ in steps[1:])
    doc["parts"] = []
    expected = []
    for direction in (-1, 1):
        for distance, half_steps in enumerate((2, 4, 5, 7, 9, 11, 12), 1):
            interval = {"halfSteps": direction * half_steps, "staffDistance": direction * distance}
            doc["parts"].append({"id": f"P{len(expected) + 1}", "transposition": {"interval": interval},
                                 "measures": measures})
            # Move by letter first. Each semitone still needed to reach
            # the requested pitch adds seven steps around the fifths.
            staff = []
            for i, pitch in enumerate(pitches):
                octave, step = divmod(i + direction * distance, len(steps))
                alter = pitch + direction * half_steps - (pitches[step] + 12 * octave)
                staff.append((pitch, spellings[i], spellings[step] + 7 * alter))
            expected.append(staff)
    song.write_text(json.dumps(doc))
    output, back = root / "written.mscx", root / "again.mscx"
    for source, target in [(song, output), (output, back)]:
        check(binary, root, ["-o", target, source], 0, root, target)
        staves = ET.parse(target).findall("./Score/Staff")
        if len(staves) != len(expected):
            raise ValueError(f"{len(staves)} transposed staves")
        for i, (staff, wanted) in enumerate(zip(staves, expected), 1):
            actual = []
            for bar in staff.findall("Measure"):
                note, = bar.findall("voice/Chord/Note")
                tpc = int(note.findtext("tpc"))
                actual.append((int(note.findtext("pitch")), tpc, int(note.findtext("tpc2", str(tpc)))))
            if actual != wanted:
                raise ValueError(f"staff {i} expected {wanted}, got {actual}")


def capella_voices(binary, root, count):
    # The file can describe six voices. Distinct pitches expose a
    # truncated import even when every remaining voice fills the bar.
    source, output = root / "voices.capx", root / "voices.mscx"
    output.write_bytes(b"previous edition")
    voices = [("C6", 72), ("A5", 69), ("F5", 65), ("D5", 62), ("B4", 59), ("G4", 55)][:count]
    for sparse in ([False] if count == 4 else [False, True]):
        rows, expected = [], []
        for i, (name, pitch) in enumerate(voices):
            objects = ""
            if not sparse or not 1 <= i <= count - 4:
                objects = (f'<chord><duration base="1/4"/><heads><head pitch="{name}"/></heads></chord>') * 3
                expected.append([pitch] * 3)
            rows.append(f"<voice><noteObjects>{objects}</noteObjects></voice>")
        xml = ('<score><layout><staves><staffLayout description="a"/></staves></layout>'
               '<systems><system><staves><staff layout="a" defaultTime="3/4"><voices>'
               + "".join(rows) + '</voices></staff></staves></system></systems></score>')
        with zipfile.ZipFile(source, "w") as archive:
            archive.writestr("score.xml", xml)
        args = ["-o", output, source]
        if count > 4 and not sparse:
            check(binary, root, args, INPUT_REFUSED, root)
            continue
        check(binary, root, args, 0, root, output)
        chords = ET.parse(output).findall("./Score/Staff/Measure/voice")
        got = [[int(n.text) for n in v.findall("Chord/Note/pitch")] for v in chords]
        if sorted(got) != sorted(expected):
            raise ValueError(f"expected {expected}, got {got}")


def mnx_overflow(binary, root, silent):
    events = [{"duration": {"base": "whole"}, "notes": [{"pitch": {"step": step, "octave": 4}}]}
              for step in "CDEFG"]
    if silent:
        events[1] = {"type": "space", "duration": [1, 1]}
    song, output = root / "voices.mnx", root / "out.mscx"
    # Protect the four-voice edition against a refused fifth voice.
    song.write_text(json.dumps(mnx_bar(events[:4])))
    check(binary, root, ["-o", output, song], 0, root, output)
    last = ET.parse(output).findall("./Score/Staff/Measure/voice")
    if len(last) != 4 or last[3].findtext("Chord/Note/pitch") != "65":
        raise ValueError("expected F in voice four")
    song.write_text(json.dumps(mnx_bar(events)))
    check(binary, root, ["-o", output, song], INPUT_REFUSED, root)


def mnx_hits(doc, resolve=lambda piece: piece):
    """Resolve each kit hit in its own part, including grace groups and tuplets."""
    def hits(group, kit, part_id):
        for note in group.get("kitNotes", []):
            key = note.get("kitComponent")
            if key not in kit:
                raise ValueError(f"undeclared kitComponent {key!r} in part {part_id}")
            yield resolve(kit[key])
        for child in group.get("content", []):
            yield from hits(child, kit, part_id)

    return [[[hit for seq in bar.get("sequences", [])
              for hit in hits(seq, part.get("kit", {}), part.get("id"))]
             for bar in part["measures"]] for part in doc["parts"]]


def mnx_counts(doc):
    return [[len(bar) for bar in part] for part in mnx_hits(doc)]


def mnx_identity(doc):
    # The test kit has five lines. MNX positions go up from the middle,
    # whereas native lines go down from the top.
    def identity(piece):
        try:
            pitch = doc["global"]["sounds"][piece["sound"]]["midiNumber"]
            return pitch, piece["name"], 4 - piece["staffPosition"]
        except (KeyError, TypeError) as exc:
            raise ValueError(f"incomplete kit entry {piece}") from exc

    return mnx_hits(doc, identity)


def native_hits(path, project):
    score = ET.parse(path).find("Score")
    staff, = score.findall("Staff")
    drums = {d.get("pitch"): d for d in score.findall("Part/Instrument/Drum")}

    def identity(note):
        pitch = note.findtext("pitch")
        fixed = note.findtext("fixed") == "1"
        drum = drums.get(pitch)
        # Fixing a note on the staff never supplies a missing sound.
        if drum is None:
            raise ValueError(f"missing drum {pitch}")
        line = note.findtext("fixedLine") if fixed else drum.findtext("line")
        if line is None:
            raise ValueError(f"missing line for drum {pitch}")
        head = (note if fixed else drum).findtext("head", "normal")
        return project(int(pitch), drum.findtext("name"), int(line), head)

    return [[[identity(n) for n in bar.findall(".//Chord/Note")] for bar in staff.findall("Measure")]]


def native_identity(path):
    return native_hits(path, lambda pitch, name, line, head: (pitch, name, line))


def musicxml_drums(part, kit, hits):
    definitions = "".join(
        f'<score-instrument id="{key}"><instrument-name>{name}</instrument-name></score-instrument>'
        + (f'<midi-instrument id="{key}"><midi-unpitched>{pitch + 1}</midi-unpitched></midi-instrument>'
           if pitch is not None else "")
        for key, name, pitch in kit)
    notes = ""
    for key, step, head in hits:
        octave = 5 if step == "C" else 4
        tag = f'<instrument id="{key}"/>' if key else ""
        shape = f"<notehead>{head}</notehead>" if head else ""
        notes += (f'<note><unpitched><display-step>{step}</display-step><display-octave>{octave}</display-octave>'
                  f'</unpitched><duration>1</duration>{tag}<type>quarter</type>{shape}</note>')
    return (f'<score-partwise><part-list><score-part id="P1"><part-name>{part}</part-name>'
            f'{definitions}</score-part></part-list><part id="P1"><measure number="1">'
            '<attributes><divisions>1</divisions><clef><sign>percussion</sign></clef></attributes>'
            f'{notes}</measure></part></score-partwise>')


HEAD_CASES = {
    # Instrument reference, MIDI number, written steps.
    "tagged-heads": ("a", True, "CFCF"),
    "same-line-heads": ("a", True, "CCCC"),
    "untagged-heads": (None, True, "CFCF"),
    "unassigned-heads": ("a", False, "CFCF"),
    "implicit-heads": (None, False, "CFCF"),
    "inferred-untagged-heads": (None, True, "CFCF", True),
    "inferred-implicit-heads": (None, False, "CFCF", True),
}


def drum_heads(binary, root, key, numbered, steps, infer=False):
    song, first, back = root / "hits.musicxml", root / "first.mscx", root / "back.mscx"
    options = ["--musicxml-infer-text-type"] if infer else []
    hits = [(key, step, head) for step, head in zip(steps, ["x", "normal"] * 2, strict=True)]
    for part, pitch in (("Tambourine", 54), ("Snare", 38)):
        kit = [("a", part, pitch if numbered else None)]
        song.write_text(musicxml_drums(part, kit, hits))
        check(binary, root, [*options, "-o", first, song], 0, root, first)
        check(binary, root, ["-o", back, first], 0, root, back)
        # A pitched substitute can keep the MIDI number and notehead.
        # Check the unpitched spelling on a real export as well.
        exported = root / "back.musicxml"
        check(binary, root, ["-o", exported, back], 0, root, exported)
        xml = ET.parse(exported)
        notes = xml.findall("./part/measure/note")
        spelling = [(step, "5" if step == "C" else "4", head) for _, step, head in hits]
        found = [(n.findtext("unpitched/display-step"), n.findtext("unpitched/display-octave"),
                  n.findtext("notehead", "normal")) for n in notes]
        if found != spelling:
            raise ValueError(f"{part} expected unpitched hits {spelling}, got {found}")
        # MusicXML numbers the unpitched sounds from 1. Resolve each
        # note via its instrument, independently of the displayed line.
        sounds = {i.get("id"): i.findtext("midi-unpitched")
                  for i in xml.findall("./part-list/score-part/midi-instrument")}
        sole = next(iter(sounds.values())) if len(sounds) == 1 else None
        played = [sole if (tag := n.find("instrument")) is None else sounds.get(tag.get("id")) for n in notes]
        if played != [str(pitch + 1)] * len(hits):
            raise ValueError(f"{part} expected midi-unpitched {pitch + 1} on every hit, got {played}")
        expected = [(pitch, 3 if step == "C" else 7, "cross" if head == "x" else head) for _, step, head in hits]
        for path in (first, back):
            ((actual,),) = native_hits(path, lambda number, name, line, head: (number, line, head))
            if actual != expected:
                raise ValueError(f"{part} {path.name} expected {expected}, got {actual}")


def drum_lines(binary, root):
    # MusicXML can write several hits of the same MIDI number on
    # different staff lines. The kit alone cannot describe this.
    song, first, back = root / "kit.musicxml", root / "first.mscx", root / "back.mscx"
    kit = [(key, f"Snare {key}", 38) for key in "AB"]
    for keys in ("AAAA", "ABBA"):
        for steps in ("CFFC", "FCCF"):
            song.write_text(musicxml_drums("Drumset", kit, [(k, s, None) for k, s in zip(keys, steps)]))
            check(binary, root, ["-o", first, song], 0, root, first)
            check(binary, root, ["-o", back, first], 0, root, back)
            expected = [(38, 3 if step == "C" else 7) for step in steps]
            for path in (first, back):
                native = native_identity(path)
                ((hits,),) = native
                actual = [(pitch, line) for pitch, _, line in hits]
                if actual != expected:
                    raise ValueError(f"{path.name} {keys} {steps} expected {expected}, got {actual}")
            # Export the fixed lines from an independent importer. This
            # catches an exporter using only the default line of the kit.
            exported = root / "from-xml.mnx"
            check(binary, root, ["-o", exported, back], 0, root, exported)
            resolved = mnx_identity(json.loads(exported.read_bytes()))
            if resolved != native:
                raise ValueError(f"{keys} {steps} MNX export changed drum hits to {resolved}")


def shared_drums(binary, root):
    song, saved, exported = root / "song.mnx", root / "saved.mscx", root / "back.mnx"
    kit = {"a": {"staffPosition": 1, "name": "Snare A", "sound": "first"},
           "b": {"staffPosition": -3, "name": "Snare B", "sound": "second"}}
    doc = mnx_bar([], kit=kit)
    doc["parts"][0]["measures"][0]["sequences"] = [{"content": [
        {"duration": {"base": "quarter"}, "kitNotes": [{"kitComponent": key}]} for key in "abba"]}]
    sounds = {"first": {"midiNumber": 38}, "second": {"midiNumber": 40}}
    doc["global"]["sounds"] = sounds
    # Component IDs may describe the same drum on different lines.
    # Only different drums sharing a MIDI pitch need a refusal.
    for pitch, name, position in ((40, "Snare B", -3), (38, "Snare A", 1), (38, "Snare A", -3)):
        sounds["second"]["midiNumber"] = pitch
        kit["b"].update(name=name, staffPosition=position)
        song.write_text(json.dumps(doc))
        expected = mnx_identity(doc)
        check(binary, root, ["-o", saved, song], 0, root, saved)
        actual = native_identity(saved)
        check(binary, root, ["-o", exported, saved], 0, root, exported)
        back = mnx_identity(json.loads(exported.read_bytes()))
        reopened = root / "back.mscx"
        check(binary, root, ["-o", reopened, exported], 0, root, reopened)
        final = native_identity(reopened)
        if actual != expected or back != expected or final != expected:
            raise ValueError(f"drums by hit {expected} -> {actual} -> {back} -> {final}")

    for position in (1, -3):
        kit["b"].update(name="Snare B", staffPosition=position)
        song.write_text(json.dumps(doc))
        check(binary, root, ["-o", saved, song], INPUT_REFUSED, root)


def mnx_drums(binary, root, source):
    # The source is a single drum staff. Its older MSCX has no voice wrappers.
    def hits(path):
        return [[len(bar.findall(".//Chord/Note")) for bar in staff.findall("Measure")]
                for staff in ET.parse(path).findall("./Score/Staff")]

    song, output, back = root / "song.mscx", root / "out.mnx", root / "back.mscx"
    # slash-2 uses pitch zero for twelve slashes without declaring it.
    # Give it a drum for the positive control, then try the original
    # over the good export. A refusal alone cannot pass both cases.
    declared = ET.parse(source)
    instrument = declared.find("./Score/Part/Instrument")
    if instrument is None or instrument.find("Drum[@pitch='0']") is not None:
        raise ValueError("expected a kit without pitch zero")
    instrument.append(ET.fromstring('<Drum pitch="0"><head>5</head><line>4</line><name>Slash</name></Drum>'))
    declared.write(song, encoding="utf-8")
    expected = hits(song)
    if not expected or not sum(expected[0]):
        raise ValueError("missing drum staff")
    check(binary, root, ["-o", output, song], 0, root, output)
    exported = mnx_counts(json.loads(output.read_bytes()))
    check(binary, root, ["-o", back, output], 0, root, back)
    actual = hits(back)
    if expected != exported or exported != actual:
        raise ValueError(f"drum hits by bar {expected} -> {exported} -> {actual}")
    shutil.copyfile(source, song)
    check(binary, root, ["-o", output, song], EXPORT_REFUSED, root)


def mnx_missing(binary, root):
    song, output = root / "kit.mnx", root / "out.mscx"
    chord = {"duration": {"base": "whole"}, "kitNotes": [{"kitComponent": "s"}, {"kitComponent": "k"}]}
    doc = mnx_bar([chord], kit={"s": {"staffPosition": 1}, "k": {"staffPosition": -3}})
    song.write_text(json.dumps(doc))
    check(binary, root, ["-o", output, song], 0, root, output)
    if len(ET.parse(output).findall("./Score/Staff/Measure/voice/Chord/Note")) != 2:
        raise ValueError("expected both drum hits in one chord")
    del doc["parts"][0]["kit"]["k"]
    song.write_text(json.dumps(doc))
    check(binary, root, ["-o", output, song], INPUT_REFUSED, root)


def part_files(binary, root, extension):
    # Count actual files. The host volume decides which spellings alias.
    source = root / "source"
    source.mkdir()
    song = source / "duo.mscx"
    staves = "".join(
        f'<Staff id="{i}"><Measure><voice><Chord><durationType>whole</durationType>'
        f'<Note><pitch>{pitch}</pitch><tpc>14</tpc></Note></Chord></voice></Measure></Staff>'
        for i, pitch in enumerate((60, 72), 1))
    for label, names in (("slash", ("Flute/Piccolo", "Flute-Piccolo")), ("accent", ("Flûte", "Flu\u0302te"))):
        parts = "".join(f'<Part><Staff/><trackName>{name}</trackName><Instrument id="flute">'
                        f'<trackName>{name}</trackName></Instrument></Part>' for name in names)
        song.write_text(f'<museScore version="4.70"><Score>{parts}{staves}</Score></museScore>')
        patterns = ["part-*"] if extension == ".pdf" else ["duo", "part-*"]
        automatic = []
        for pattern in patterns:
            folder = root / f"{label}-{pattern.rstrip('-*')}"
            folder.mkdir()
            check(binary, folder, ["-P", "-r", "36", "-o", folder / f"{pattern}{extension}", song], 0, source)
            files = tree(folder)
            # Without a wildcard the full score must be there too.
            count = len(names) + ("*" not in pattern)
            identities = {info[1] for path, info in files.items()
                          if path.suffix == extension and info[0] == "file" and info[2]}
            if len(files) != count or len(identities) != count:
                raise ValueError(f"{label} expected {count} distinct {extension} files, got {list(files)}")
            if pattern == "duo":
                if Path("duo-1.png") not in files:
                    raise ValueError("missing full score")
                automatic = sorted(info[2] for path, info in files.items() if path.name != "duo-1.png")
            elif automatic and sorted(info[2] for info in files.values()) != automatic:
                raise ValueError("automatic and wildcard exports gave different part pages")


def tab_edit(binary, root, tied):
    name = "tablature-3.mscz" if tied else "tablature-7.mscz"
    song, script = root / name, root / "notes.edit"
    output = root / "first.mscx"
    shutil.copyfile(Path(os.environ["REFERENCE"]) / "src/vtest/scores" / name, song)
    args = ["--edit-script", script, "-o", output, song]
    if tied:
        return tied_frets(binary, root, script, output, args)
    # Every request starts on the original score. A refusal must leave the
    # previous successful edition intact, down to the destination inode.
    with zipfile.ZipFile(song) as archive:
        master, = (p for p in archive.namelist() if p.endswith(".mscx") and "/" not in p)
        strings = ET.fromstring(archive.read(master)).find("./Score/Part/Instrument/StringData")
    limit = int(strings.findtext("frets"))
    high = int(strings.findall("string")[-1].text)
    for fret in (5, limit, limit + 1, 99):
        script.write_text(f"case each-note-action 100 fret-{fret}\n")
        if fret > limit:
            check(binary, root, args, EDIT_REFUSED, root)
            continue
        check(binary, root, args, 0, root, output)
        note, = [n for n in ET.parse(output).find("./Score/Staff/Measure/voice/Chord").findall("Note")
                 if n.findtext("string") == "0"]
        got = (int(note.findtext("fret")), int(note.findtext("pitch")))
        if got != (fret, high + fret):
            raise ValueError(f"fret {fret} on open {high} gave {got}")


def tied_frets(binary, root, script, output, args):
    back = root / "back.mscx"
    script.write_text("case each-note-action 2 pitch-up-octave pitch-up-octave\n")
    check(binary, root, args, 0, root, output)
    check(binary, root, ["-o", back, output], 0, root, back)
    # The raised E needs the open E's string. Both ends of all four
    # ties must agree in notation and TAB, including the displaced E.
    expected = [(55, 2, 0), (59, 1, 0), (64, 3, 14), (76, 0, 12)]
    for path in (output, back):
        staves = ET.parse(path).findall("./Score/Staff")
        if len(staves) != 2:
            raise ValueError("expected notation and TAB")
        for staff in staves:
            chords = staff.findall("Measure/voice/Chord")
            if len(chords) != 2:
                raise ValueError("expected two tied chords")
            for chord, end in zip(chords, ("next", "prev"), strict=True):
                notes = chord.findall("Note")
                if any(n.find(f"Spanner[@type='Tie']/{end}") is None for n in notes):
                    raise ValueError(f"{path.name} missing {end} tie")
                found = sorted(tuple(int(n.findtext(t, "-1")) for t in ("pitch", "string", "fret")) for n in notes)
                if found != expected:
                    raise ValueError(f"{path.name} {end} expected {expected}, got {found}")


def voice_bounds(binary, root):
    # An out-of-range voice can still resolve to a real track on the next staff.
    song, script, output = root / "two.mscx", root / "exchange.edit", root / "result.mscx"
    shutil.copyfile(Path(__file__).with_name("regress") / "late-entry.mscx", song)
    args = ["--edit-script", script, "-o", output, song]
    for pair in ("12", "15", "51", "11"):
        script.write_text(f"case range-action 1 1 0 0 voice-x{pair}\n")
        if pair == "12":
            check(binary, root, args, 0, root, output)
            upper, lower = ET.parse(output).findall("./Score/Staff")
            pitches = [v.findtext("Chord/Note/pitch") for v in upper.find("Measure").findall("voice")]
            if pitches != [None, "72"] or lower.findtext("Measure/voice/Chord/Note/pitch") != "48":
                raise ValueError("voice-x12 must exchange the upper voices and leave the bass alone")
        else:
            try:
                check(binary, root, args, CONVERT_FAILED, root)
            except ValueError as error:
                raise ValueError(f"voice-x{pair} {error}") from error


def lower_part(binary, root):
    # A lower-only part plays the second voice (E), never the first (C).
    # Studio can rewrite its voice list on resave without changing the
    # links of the E. Exercise both the original and that conflicting list.
    song, saved = root / "lower.mscx", root / "lower.mscz"
    def chord(pitch, tpc, group, note, tag):
        return (f"<voice><Chord><{tag}>{group}</{tag}><durationType>whole</durationType>"
                f"<Note><{tag}>{note}</{tag}><pitch>{pitch}</pitch><tpc>{tpc}</tpc></Note></Chord></voice>")

    def staff(index, tag):
        c = chord(60, 14, "B_B", "C_C", tag)
        e = chord(64, 18, "D_D", "E_E", tag)
        return f'<Staff id="{index}"><Measure>{c}{e}</Measure></Staff>'

    linked = "<Staff><linkedTo>A_A</linkedTo></Staff>"
    flute = '<Instrument id="flute"><trackName>Flute</trackName></Instrument>'
    master = (f'<Part id="1"><Staff><eid>A_A</eid></Staff>{linked}{flute}</Part>'
              + staff(1, "eid") + staff(2, "linkedTo"))
    e = chord(64, 18, "D_D", "E_E", "linkedTo")
    part = (f'<Score><name>Lower</name><Tracklist sTrack="5" dstTrack="0"/><Part id="1">{linked}{flute}</Part>'
            f'<Staff id="1"><Measure>{e}</Measure></Staff></Score>')
    song.write_text(f'<museScore version="4.70"><Score>{master}{part}</Score></museScore>')
    check(binary, root, ["-o", saved, song], 0, root, saved)

    # Reproduce the list written by Studio 4.7.8, retaining its note and
    # chord links. Keep the last good edit as the protected destination.
    ambiguous = root / "resaved.mscz"
    with zipfile.ZipFile(saved) as source, zipfile.ZipFile(ambiguous, "w") as target:
        lower, = [n for n in source.namelist() if n.startswith("Excerpts/") and n.endswith(".mscx")]
        for name in source.namelist():
            data = source.read(name)
            if name == lower:
                xml = ET.fromstring(data)
                score = xml.find("Score")
                row, = score.findall("Tracklist")
                if row.get("sTrack") != "5" or score.find(".//Note/linkedTo") is None:
                    raise ValueError("missing lower-staff voice or note link")
                at = list(score).index(row)
                score.remove(row)
                for i in range(4):
                    score.insert(at + i, ET.Element("Tracklist", sTrack=str(i), dstTrack=str(i)))
                data = ET.tostring(xml)
            target.writestr(name, data)
    script = root / "hidden.edit"
    for pitch in ("69", "71"):
        script.write_text(f"case type-action 0 0 1 1/1 {pitch}\n")
        output = root / f"edited-{pitch}.mscz"
        edit = ["--edit-script", script, "-o", output]
        check(binary, root, [*edit, saved], 0, root, output)
        with zipfile.ZipFile(output) as archive:
            title, = [n for n in archive.namelist() if "/" not in n and n.endswith(".mscx")]
            pitches = [[p.text for p in ET.fromstring(archive.read(n)).findall("./Score/Staff/Measure/voice/Chord/Note/pitch")]
                       for n in (title, lower)]
            if pitches != [[pitch, "64", pitch, "64"], ["64"]]:
                raise ValueError(f"hidden edit to {pitch} gave {pitches}")
        saved = output
    check(binary, root, [*edit, ambiguous], INPUT_REFUSED, root)


def linked_voices(binary, root, fixture):
    # Derive the expected tracks from the file itself. If the editor
    # and its contract both swap twice, comparing them cannot detect it.
    song = root / "linked.mscz"
    shutil.copyfile(fixture, song)

    def voices(score):
        def pitches(bar):
            return [[n.text for n in voice.findall("Chord/Note/pitch")] for voice in bar.findall("voice")]
        return [[pitches(bar) for bar in staff.findall("Measure")] for staff in score.findall("Staff")]

    with zipfile.ZipFile(song) as archive:
        master, = (p for p in archive.namelist() if p.endswith(".mscx") and "/" not in p)
        expected = voices(ET.fromstring(archive.read(master)).find("Score"))
    if len(expected) != 2 or expected[0] != expected[1] or len(expected[0]) < 2:
        raise ValueError("expected linked notation and TAB with a following bar")
    for staff in expected:
        a, b = staff[0]
        if not a or not b or a == b:
            raise ValueError("expected distinct voices on both staves")
        staff[0] = [b, a]

    for selection in ("upper", "lower", "both"):
        script = root / f"swap-{selection}.edit"
        shutil.copyfile(Path(__file__).with_name("regress") / script.name, script)
        output = script.with_suffix(".mscx")
        check(binary, root, ["--edit-script", script, "-o", output, song], 0, root, output)
        actual = voices(ET.parse(output).find("Score"))
        if actual != expected:
            raise ValueError(f"selection {selection} expected {expected}, got {actual}")


def bass_score(figures):
    return ('<museScore version="4.70"><Score><Part><Staff/><Instrument/></Part>'
            '<Staff id="1"><Measure><voice><FiguredBass><ticks>1/1</ticks>'
            f'{figures}</FiguredBass><Chord><durationType>whole</durationType>'
            '<Note><pitch>60</pitch><tpc>14</tpc></Note></Chord></voice></Measure></Staff></Score></museScore>')


def figure_numbers(binary, root, rest):
    # Build the source independently of both MusicXML writers. A rest
    # before divisions may be supplied only when the bar is filled.
    song, first, back = root / "stack.musicxml", root / "first.mscx", root / "back.mscx"
    divisions = "<attributes><divisions>1</divisions></attributes>"
    body = "<rest/>" if rest else "<pitch><step>C</step><octave>4</octave></pitch>"
    written = "" if rest else "<type>whole</type>"
    cases = [("9", divisions), ("9", "")] if rest else [("9", divisions), ("10", divisions)]
    for top, attributes in cases:
        expected = [top, "8", "5"]
        rows = "".join(f"<figure><figure-number>{n}</figure-number></figure>" for n in expected)
        song.write_text('<score-partwise><part-list><score-part id="p"><part-name>Bass</part-name>'
                        '</score-part></part-list><part id="p"><measure number="1">'
                        f'{attributes}<figured-bass>{rows}</figured-bass><note>{body}<duration>4</duration>'
                        f'{written}</note></measure></part></score-partwise>')
        # If the clock cannot be inferred, refusal must preserve the
        # complete score produced by the explicit-divisions control.
        result = check(binary, root, ["-o", first, song], 0 if attributes else INPUT_REFUSED, root, first)
        if result.returncode:
            continue
        check(binary, root, ["-o", back, first], 0, root, back)
        for path in (first, back):
            bar, = ET.parse(path).findall("./Score/Staff/Measure")
            stacks = [[row.findtext("digit") for row in stack.findall("FiguredBassItem")]
                      for stack in bar.findall("voice/FiguredBass")]
            if stacks != [expected]:
                raise ValueError(f"{path.name} expected one stack {expected}, got {stacks}")
            if rest and bar.find("voice/Rest") is None:
                raise ValueError(f"{path.name} missing rest under the figures")


def figure_refusal(binary, root, extension):
    song = root / "figures.mscx"
    output = song.with_suffix(extension)
    args = ["-o", output, song]
    song.write_text(bass_score("<text>6<br/>5</text>"))
    check(binary, root, args, 0, root, output)
    song.write_text(bass_score("<text>6<br/>?<br/>5</text>"))
    check(binary, root, args, EXPORT_REFUSED, root)


def exercise(binary, fixtures, root, case):
    # No operand or link in the command may refer to the reference tree.
    if case.startswith("parts."):
        return part_files(binary, root, Path(case).suffix)
    if case in HEAD_CASES:
        return drum_heads(binary, root, *HEAD_CASES[case])
    if case in ("figure-numbers", "figure-rest"):
        return figure_numbers(binary, root, case == "figure-rest")
    if case.startswith("figures."):
        return figure_refusal(binary, root, Path(case).suffix)
    if case in ("fret-bounds", "tied-frets"):
        return tab_edit(binary, root, case == "tied-frets")
    if case == "voice-bounds":
        return voice_bounds(binary, root)
    if case == "lower-part":
        return lower_part(binary, root)
    if case == "linked-voices":
        return linked_voices(binary, root, Path(os.environ["REFERENCE"]) / "src/vtest/scores/tablature-2.mscz")
    if case.startswith("capella-"):
        return capella_voices(binary, root, int(case.split("-")[1]))
    if case == "mnx-intervals":
        return mnx_intervals(binary, root)
    if case == "mnx-slash":
        return mnx_drums(binary, root, Path(os.environ["REFERENCE"]) / "src/vtest/scores/slash-2.mscx")
    if case == "drum-lines":
        return drum_lines(binary, root)
    if case == "mnx-shared":
        return shared_drums(binary, root)
    if case == "mnx-kit":
        return mnx_missing(binary, root)
    if case in ("mnx-five", "mnx-silent"):
        return mnx_overflow(binary, root, case == "mnx-silent")
    if case in ("in-place", "in-place-test", "archive"):
        return inline_parts(binary, fixtures / "linked-ties-parts.mscx", root, case)
    name = case.removesuffix("-test")
    if name in CUTS:
        return cut(binary, root, CUTS[name] if name == case else ["-t", *CUTS[name]])
    song = root / "Song.mscz"
    shutil.copyfile(fixtures / "input-from-parts.mscz", song)
    if case == "metadata":
        return check(binary, root, ["--score-meta", "-o", song, song], OUTPUT_REFUSED, root)
    if case == "tracks":
        report = root / "report.json"
        report.symlink_to(song.name)
        return check(binary, root, ["--tracks-diff", report, "-o", "Song.mid", song], OUTPUT_REFUSED, root)

    folder = root / "project"
    with zipfile.ZipFile(song) as archive:
        archive.extractall(folder)
    main, = folder.glob("*.mscx")
    script = root / "add.edit"
    script.write_text("a type-action 0 0 1 1/4 72\n")
    edit = ["--edit-script", script]
    if case == "link":
        link = root / "link.mscx"
        link.symlink_to(main.relative_to(root))
        return check(binary, root, [*edit, "-o", link, link], NOT_SUPPORTED, root)
    if case == "destination":
        return check(binary, root, [*edit, "-o", main, song], OUTPUT_REFUSED, root)

    # Exercise both a listed main file beside an unrelated score and a
    # renamed one with a stale manifest. Use the filesystem's own aliases.
    if case in ("capitals", "accented-capitals"):
        if case == "accented-capitals":
            manifest = folder / "META-INF/container.xml"
            manifest.write_bytes(manifest.read_bytes().replace(main.name.encode(), "Étude.mscx".encode()))
            main = main.rename(folder / "Étude.mscx")
        source = main.with_name(main.stem.swapcase() + main.suffix)
        if not source.exists() or not main.samefile(source):
            return "distinct names on this filesystem"
        shutil.copyfile(fixtures / "linked-ties-parts.mscx", folder / "other.mscx")
    else:
        source = main.rename(folder / "Étude.mscx")
    if case == "sibling":
        return check(binary, folder, ["-o", "./B.mscx", "./" + source.name], OUTPUT_REFUSED, root)
    if case == "accents":
        other = "./E\u0301tude.mscx"
        if not (folder / other).exists() or not source.samefile(folder / other):
            return "distinct names on this filesystem"
        return check(binary, folder, [*edit, "-o", other, other], NOT_SUPPORTED, root)

    # Repacking must keep the music in each excerpt. Give the renamed
    # file by bare name to exercise lookup in the working directory.
    def excerpt(doc):
        return doc.findtext("Score/name", ""), music(doc.find("Score"))

    copy = root / "copy.mscz"
    expected = sorted(excerpt(ET.parse(p)) for p in (folder / "Excerpts").rglob("*.mscx"))
    check(binary, folder, ["-o", copy, source.name if case == "repack" else source], 0, folder)
    with zipfile.ZipFile(copy) as archive:
        parts = [p for p in archive.namelist() if p.startswith("Excerpts/") and p.endswith(".mscx")]
        if len(parts) != len(expected) or not expected:
            raise ValueError(f"repacked {len(parts)} of {len(expected)} excerpts")
        if sorted(excerpt(ET.fromstring(archive.read(p))) for p in parts) != expected:
            raise ValueError("notes or ties changed in repacked excerpts")


def main():
    binary = Path(os.environ["BSCORE"]).resolve()
    fixtures = Path(os.environ["REFERENCE"]) / "src/src/engraving/tests/parts_data"
    status = 0
    cuts = [name + suffix for name in CUTS for suffix in ("", "-test")]
    mei = {name: (source, reason) for name, source, reason in mei_cases()}
    for case in ("metadata", "tracks", "link", "destination", "sibling", "accents", "capitals", "accented-capitals", "repack",
                 "in-place", "in-place-test", "archive", "lower-part", "linked-voices", "voice-bounds", "fret-bounds", "tied-frets",
                 "figures.musicxml", "figures.mxl", "figure-numbers", "figure-rest", "parts.pdf", "parts.png", *cuts, *mei,
                 "mnx-intervals", "mnx-five", "mnx-silent",
                 "capella-4", "capella-5", "capella-6", "mnx-slash", "mnx-kit", "mnx-shared", "drum-lines", *HEAD_CASES):
        with TemporaryDirectory(prefix="edittest-") as tmp:
            try:
                root = Path(tmp).resolve()
                if case in mei:
                    skipped = mei_export(binary, root, *mei[case])
                else:
                    skipped = exercise(binary, fixtures, root, case)
                print(f"SKIP {case} {skipped}" if skipped else f"PASS {case}")
            except (OSError, ValueError, ET.ParseError, zipfile.BadZipFile, subprocess.TimeoutExpired) as error:
                print(f"FAIL {case} {error}")
                status = 1
    return status


if __name__ == "__main__":
    sys.exit(main())
