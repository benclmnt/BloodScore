# SPDX-License-Identifier: MIT
"""Read a batch of BloodScore MusicXML exports in both readers."""
import argparse
import os
import random
from pathlib import Path
import subprocess
import sys
import tempfile

import import_marks
from destinations import bass_score
from mix import render

CASES = Path(__file__).with_name("regress")


def figure(digit, eighths):
    return (f"<FiguredBass><ticks>{eighths}/8</ticks><FiguredBassItem>"
            f"<digit>{digit}</digit></FiguredBassItem></FiguredBass>")


def note_xml(step, pitch):
    duration = {1: "eighth", 2: "quarter", 4: "half", 8: "whole"}[step]
    return (f"<Chord><durationType>{duration}</durationType>"
            f"<Note><pitch>{pitch}</pitch><tpc>14</tpc></Note></Chord>")


GRACE = ('<Chord><acciaccatura/><durationType>eighth</durationType>'
         '<Note><pitch>50</pitch><tpc>16</tpc></Note></Chord>')


def crossing(lead, step, stop, moving, digits, rng=None):
    # Durations in eighths. Exactly one voice attacks at the second
    # figure. Its onset is the required end of the first figure.
    def chord(length, pitch):
        grace = GRACE if rng and rng.randrange(3) == 0 else ""
        return grace + note_xml(length, pitch)

    start = note_xml(lead, 60) * (8 // lead - 1) + figure(digits[0], lead + stop) + chord(lead, 60)
    voices = []
    for voice in (1, 2):
        stride = step if voice == moving else 8
        body = ""
        for at in range(0, 8, stride):
            if voice == moving and at == stop:
                body += figure(digits[1], 8 - stop)
            body += chord(stride, 60 if voice == 1 else 48)
        voices.append(f"<voice>{body}</voice>")
    return ('<museScore version="4.70"><Score><Part><Staff/><Instrument/></Part><Staff id="1">'
            f'<Measure><voice>{start}</voice></Measure><Measure>{"".join(voices)}</Measure>'
            '</Staff></Score></museScore>')


def clefs(count, offset):
    def clef(kind, header=False):
        flag = "<isHeader>1</isHeader>" if header else ""
        return (f"<Clef><concertClefType>{kind}</concertClefType>"
                f"<transposingClefType>{kind}</transposingClefType>{flag}</Clef>")

    rest = "<Rest><durationType>measure</durationType><duration>4/4</duration></Rest>"
    staves = []
    for i in range(count):
        header = clef(("C3", "C4", "F")[(i + offset) % 3], True)
        final = clef(("F8va", "G8vb", "C3")[(i + offset) % 3])
        bars = [rest, header + rest, header + rest + final]
        if (i + offset) % 2:
            bars[0], bars[1] = bars[1], bars[0]
        body = "".join(f"<Measure><voice>{bar}</voice></Measure>" for bar in bars)
        staves.append(f'<Staff id="{i + 1}">{body}</Staff>')
    return (f'<museScore version="4.70"><Score><Part>{"<Staff/>" * count}<Instrument/></Part>'
            f'{"".join(staves)}</Score></museScore>')


def styled_figures(root):
    # Read the expected stack from explicit MSCX items. Rich text
    # and its MusicXML translation must not define their own answers.
    six = '<sym>figbass6Raised</sym>'
    five = '<sym>figbass5</sym>'
    lower = five + '<sym>figbassCombiningLowering</sym>'
    raise_five = five + '<sym>figbassCombiningRaising</sym>'
    sharp, backslash, slash = 4, 7, 8  # MSCX FiguredBassModifier values
    cases = [
        ("bold", [six, "<b>5</b>"], [(0, 6, backslash), (0, 5, 0)]),
        ("lower", [six, lower], [(0, 6, backslash), (0, 5, backslash)]),
        ("mixed", [raise_five, "<i>#</i>4", lower], [(0, 5, slash), (sharp, 4, 0), (0, 5, backslash)]),
    ]
    for name, lines, expected in cases:
        source = root / f"stack-{name}.mscx"
        source.write_text(bass_score("<text>" + "<br/>".join(lines) + "</text>"))
        control = root / f"stack-{name}-rows.mscx"
        rows = "".join(f"<FiguredBassItem><prefix>{prefix}</prefix><digit>{digit}</digit>"
                       f"<suffix>{suffix}</suffix></FiguredBassItem>" for prefix, digit, suffix in expected)
        control.write_text(bass_score(rows))
        yield source, control


def sources(root, seed=0, count=20):
    # Exercise every position under a held note that coincides with an
    # attack on the other voice, and offsets with no attack at all.
    held = (CASES / "held-figure.mscx").read_text()
    for eighth in range(1, 7):
        path = root / f"held-{eighth}.mscx"
        path.write_text(held.replace("-1/2", f"-{8 - eighth}/8"))
        yield path
    # The first figure crosses the bar line by one eighth. Vary the
    # silence after its end, keeping the final figure at half a bar.
    late = (CASES / "late-figures.mscx").read_text()
    for eighth in (1, 2, 3):
        path = root / f"late-{eighth}.mscx"
        head, tail = late.split("<location>", 1)
        tail = tail.replace("-7/8", f"-{8 - eighth}/8").replace("3/8", f"{4 - eighth}/8")
        path.write_text(head + "<location>" + tail)
        yield path
    # Before 4.60 the figure and the time anchor live on separate
    # segments. Newer files can put the figure on the anchor itself.
    for version in ("4.50", "4.70"):
        path = root / f"anchored-{version}.mscx"
        path.write_text(late.replace("4.70", version).replace(
            "</location>", "<timeTick>1</timeTick></location>"))
        yield path
    # Only the other voice attacks where the extension should stop.
    yield CASES / "cross-bar-figure.mscx"
    yield CASES / "late-clefs.mscx"
    for count_staves in (2, 3):
        for offset in range(3):
            path = root / f"clefs-{count_staves}-{offset}.mscx"
            path.write_text(clefs(count_staves, offset))
            yield path
    path = root / "cross-half.mscx"
    path.write_text(crossing(2, 4, 4, 2, (6, 5)))
    yield path
    # Check a single group and both pieces of a split line. A grace
    # consumes the pending groups in both readers without advancing time.
    half = note_xml(4, 48)
    for name, length, notes in (("single", 4, GRACE + half + half),
                                ("start", 8, GRACE + half + half),
                                ("stop", 8, half + GRACE + half)):
        path = root / f"grace-{name}.mscx"
        path.write_text('<museScore version="4.70"><Score><Part><Staff/><Instrument/></Part>'
                        f'<Staff id="1"><Measure><voice>{figure(6, length)}{notes}</voice>'
                        '</Measure></Staff></Score></museScore>')
        yield path
    rng = random.Random(seed)
    for i in range(count):
        step = rng.choice((1, 2, 4))
        stop = rng.randrange(step, 8, step)
        path = root / f"cross-{seed}-{i}.mscx"
        path.write_text(crossing(rng.choice((1, 2, 4)), step, stop, rng.choice((1, 2)),
                                 rng.sample(range(2, 10), 2), rng))
        yield path


def run(root, seed=0, count=20):
    inputs = list(sources(root, seed, count))
    stacks = list(styled_figures(root))
    sources_to_export = inputs + [source for source, _ in stacks]
    inputs.extend(control for _, control in stacks)
    exported = [root / f"{p.stem}.musicxml" for p in sources_to_export]
    reopened = [root / f"{p.stem}-studio.mscx" for p in inputs]
    probes = [(p, root / f"{p.stem}-ours.mscx", root / f"{p.stem}-studio.mscx")
              for p in import_marks.sources(root, seed)]
    render(os.environ["BSCORE"], [*zip(sources_to_export, exported), *((p, ours) for p, ours, _ in probes)], root)
    # Studio's typing test checks both outputs against the live score.
    # Reopen both in MuseScore in the same job as the other marks.
    jobs = [*zip(exported, reopened), *((p, studio) for p, _, studio in probes)]
    if os.environ.get("EDITTEST_CHORDS"):
        chords = Path(os.environ["EDITTEST_CHORDS"])
        projects = sorted(chords.glob("*-alias.mscz"))
        if not projects:
            raise ValueError("missing typed chord projects from Studio")
        for project in projects:
            xml = project.with_suffix(".musicxml")
            if not xml.is_file():
                raise ValueError(f"missing typed chord export for {project.name}")
            for path in (project, xml):
                result = root / f"{path.name}-studio.mscz"
                jobs.append((path, result))
                inputs.append(project)
                exported.append(path)
                reopened.append(result)
    render(os.environ["MSCORE"], jobs, root)
    # Compare the same source against both results, even when one fails.
    status = import_marks.compare(probes)
    for name, results in (("BloodScore", exported), ("Studio", reopened)):
        print(f"Reading exports in {name}", flush=True)
        pairs = [path for pair in zip(inputs, results) for path in pair]
        code = subprocess.run([os.environ["EDITTEST_DRIVER"], "--check-marks", *pairs], timeout=120).returncode
        status = max(status, code if code >= 0 else 1)
    return status


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--count", type=int, default=20)
    args = parser.parse_args()
    if args.count < 0 or not 0 <= args.seed < 2**64:
        parser.error("use a nonnegative count and an unsigned 64-bit seed")
    try:
        with tempfile.TemporaryDirectory(prefix="edittest-marks-") as tmp:
            sys.exit(run(Path(tmp), args.seed, args.count))
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        sys.exit(f"FAIL marks: {error}")
