# SPDX-License-Identifier: MIT
"""Bring every map of the sample library to the loudness of MS Basic.

  tools/sfz_levels.py LIBRARY [MAP.sfz ...]

Plays the same unmarked notes on each instrument through MS Basic and
through its map, with the mixer and the reverb of an export, and compares
the loudest 200 ms of each note. The median over the keys goes into
pkg/synth/library_levels.blood. Run it again after changing the envelopes
or the maps: what is in the table counts, so a second run moves nothing by more than a decibel.
"""
import array
import math
import os
from pathlib import Path
import re
import statistics
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent.parent
REFERENCE = Path(os.environ.get('REFERENCE', ROOT / 'reference'))
BSCORE = os.environ.get('BSCORE', str(ROOT / 'app/bscore/bscore'))
TABLE = Path(os.environ.get('LEVELS', ROOT / 'pkg/synth/library_levels.blood'))
KEYS = 6
BAR = 4.0  # A bar of 4/4 at a quarter a second: a note in the first half, its tail in the second.
MARKS = {
    'Ordinary': '', 'Mute': '',
    'Staccato': '<Articulation><subtype>articStaccatoAbove</subtype></Articulation>',
    'Pizzicato': '', 'Tremolo': '<Tremolo><subtype>r32</subtype></Tremolo>',
}
TECHNIQUES = {'Pizzicato': 'pizzicato', 'Mute': 'mute'}
# These recordings are balanced against each other. The rest is not, by 10 dB and more between keys and layers.
BALANCED = {'SalamanderGrandPianoV3.sfz'}
TPC = [14, 21, 16, 23, 18, 13, 20, 15, 22, 17, 24, 19]


def tables():
    text = (ROOT / 'pkg/synth/library_gen.blood').read_text()
    maps, variants = text.split('const VARIATIONS')
    return (re.findall(r'\("([^"]+)", "([^"]+)"\)', maps),
            re.findall(r'\("([^"]+)", \.(\w+), "([^"]+)"\)', variants))


def instrument_for(file, ids):
    """A section map stands for the section, any other for the plainest instrument that plays it."""
    ids = sorted((i for i, f in ids if f == file), key=lambda i: (len(i), i))
    sections = [i for i in ids if i.endswith('s') and i[:-1] in ids]
    return sections[0] if 'Ens' in file and sections else ids[0]


def reach(path):
    text = re.sub(r'//.*', '', path.read_text(errors='replace'))
    return (min(map(int, re.findall(r'\b(?:lo)?key=(\d+)', text))), max(map(int, re.findall(r'\b(?:hi)?key=(\d+)', text))))


def score(inst, styles, ranges):
    name = inst.get('id')
    part = ET.Element('Instrument', id=name)
    for tag in ('trackName', 'longName', 'shortName'):
        ET.SubElement(part, tag).text = name
    ET.SubElement(part, 'instrumentId').text = inst.findtext('musicXMLid')
    for tag in ('transposeDiatonic', 'transposeChromatic', 'singleNoteDynamics', 'Channel', 'Articulation'):
        part.extend(inst.findall(tag))
    ranges = [tuple(map(int, (inst.findtext('aPitchRange') or '0-127').split('-'))), *ranges]
    low, high = max(r[0] for r in ranges), min(r[1] for r in ranges)
    keys = [low + (high - low) * i // (KEYS - 1) for i in range(KEYS)]
    bars = []
    rests = ''.join(f'<Rest><durationType>{d}</durationType></Rest>' for d in ('eighth', 'quarter'))
    for style in styles:
        short = style == 'Staccato'  # short recordings stand for short notes, not for half of a long one
        for i, key in enumerate(keys):
            mark = '<Tempo><tempo>1</tempo><text>x</text></Tempo>' if not bars else ''
            if i == 0 and style in TECHNIQUES:
                mark += f'<PlayTechAnnotation><playTechType>{TECHNIQUES[style]}</playTechType><text>x</text></PlayTechAnnotation>'
            bars.append(f'<Measure><voice>{mark}<Chord><durationType>{"eighth" if short else "half"}</durationType>{MARKS[style]}'
                        f'<Note><pitch>{key}</pitch><tpc>{TPC[key % 12]}</tpc></Note></Chord>'
                        f'{rests if short else ""}<Rest><durationType>half</durationType></Rest></voice></Measure>')
    return ('<museScore version="4.70"><Score><Division>480</Division><Part><Staff/><trackName/>'
            + ET.tostring(part).decode() + '</Part><Staff id="1">' + ''.join(bars) + '</Staff></Score></museScore>')


def energies(path, bars):
    """The energy of the loudest 200 ms of each bar: how loud a note is, however long it rings."""
    data = path.read_bytes()
    assert data[20:22] == b'\3\0' and data[24:28] == (44100).to_bytes(4, 'little'), 'float WAV at 44.1 kHz expected'
    x = array.array('f', data[46:])
    chunk, per_bar = 441 * 4 * 2, int(BAR * 25)
    chunks = [sum(v * v for v in x[i * chunk:(i + 1) * chunk]) for i in range(bars * per_bar)]
    return [max(sum(chunks[i * per_bar + k:i * per_bar + k + 5]) for k in range(per_bar - 4)) for i in range(bars)]


def main():
    library, only = sys.argv[1], set(sys.argv[2:])
    ids, variants = tables()
    templates = {i.get('id'): i for i in ET.parse(REFERENCE / 'src/share/instruments/instruments.xml').iter('Instrument') if i.get('id') and i.find('Channel') is not None}
    levels = {f: float(v) for f, v in re.findall(r'\("([^"]+)", \.\w+, (-?[\d.]+)\)', TABLE.read_text())} if TABLE.exists() else {}
    for file in sorted({f for _, f in ids}):
        if only and file not in only:
            continue
        maps = [('Ordinary', file)] + [(s, f) for base, s, f in variants if base == file]
        name = instrument_for(file, ids)
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / 'x.mscx'
            source.write_text(score(templates[name], [s for s, _ in maps], [reach(p) for _, f in maps for p in Path(library).rglob(f)]))
            runs = []
            for extra in ([], ['--sfz', library]):
                out = Path(tmp) / f'{len(runs)}.wav'
                done = subprocess.run([BSCORE, source, '-o', out, *extra], capture_output=True, text=True)
                if done.returncode or 'MS Basic' in done.stderr:
                    sys.exit(f'{name}: {done.stderr}')
                runs.append(energies(out, KEYS * len(maps)))
        for i, (style, path) in enumerate(maps):
            gaps = [10 * math.log10(b / c) for b, c in list(zip(*runs))[i * KEYS:(i + 1) * KEYS] if b > 0 and c > 0]
            levels[path] = round(levels.get(path, 0.0) + statistics.median(gaps), 1)
            print(f'{name:16} {style:10} {path:28} {levels[path]:+6.1f} dB, off by', ' '.join(f'{g:+.1f}' for g in gaps), flush=True)
    rows = ''.join(f'    ("{f}", .{"Mapped" if f in BALANCED else "Even"}, {v}),\n' for f, v in sorted(levels.items()))
    TABLE.write_text('// SPDX-License-Identifier: MIT\n// Generated by tools/sfz_levels.py: what brings each map to the loudness of MS Basic, in decibels.\n'
                     f'namespace ms_synth\n\nconst LEVELS: [(str, Balance, f64); {len(levels)}] = [\n{rows}]\n')


main()
