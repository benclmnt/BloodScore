# SPDX-License-Identifier: MIT
"""Cross-staff beams with one pair of tremolo chords. SVG names each path."""
import os
import random
import re
import shutil
import time
from itertools import zip_longest

from findings import Finding
from mix import render

MARK = '<!-- cross-staff beam spacing -->'


def cases(seed):
    rng = random.Random(seed)
    for size in (2, 3, 4):
        for strokes in (1, 2, 3):
            for moved in (0, 1):
                pair = rng.randrange(size - 1)
                chords = []
                for i in range(size):
                    mode = 'begin' if i == 0 else 'end' if i == size - 1 else 'mid'
                    down = i == pair + moved
                    pitch, tpc = rng.choice([(53, 13), (55, 15), (57, 17)] if down else [(60, 14), (62, 16), (64, 18)])
                    duration = 'eighth' if i in (pair, pair + 1) else '16th'
                    move = '<staffMove>1</staffMove>' if down else ''
                    tremolo = f'<TremoloTwoChord><subtype>c{4 << strokes}</subtype></TremoloTwoChord>' if i == pair else ''
                    chords.append(f'<Chord>{move}<BeamMode>{mode}</BeamMode><durationType>{duration}</durationType>'
                                  f'<duration>1/16</duration><Note><pitch>{pitch}</pitch><tpc>{tpc}</tpc></Note>{tremolo}</Chord>')
                meter = f'<TimeSig><sigN>{size}</sigN><sigD>16</sigD></TimeSig>'
                yield f'beam-{size}-{strokes}-{moved}', f'''<museScore version="4.70">{MARK}<Score>
<Part><Staff id="1"/><Staff id="2"><defaultClef>F</defaultClef></Staff><Instrument><clef staff="2">F</clef></Instrument></Part>
<Staff id="1"><Measure><voice>{meter}{''.join(chords)}</voice></Measure></Staff>
<Staff id="2"><Measure><voice>{meter}<Rest><durationType>measure</durationType><duration>{size}/16</duration></Rest></voice></Measure></Staff>
</Score></museScore>'''


def draw(base, sources):
    for side, program in [('reference', 'MSCORE'), ('current', 'BSCORE')]:
        folder = base / side
        folder.mkdir()
        render(os.environ[program], [(score, folder / f'{score.stem}.svg') for score in sources], base)


def spacing(svg):
    # Studio may omit these strokes or draw them before the beam moves.
    # Keep every other byte, including the beam itself and drawing order.
    return [line for line in svg.splitlines(keepends=True)
            if not re.fullmatch(rb'<path class="TremoloTwoChord" [^<>]*/>\r?\n?', line)]


def difference(base, score):
    rows = []
    for side in ('reference', 'current'):
        pages = list((base / side).glob(f'{score.stem}-*.svg'))
        if len(pages) != 1:
            raise ValueError(f'{side} {score.name}: expected one SVG page, got {len(pages)}')
        rows.append(spacing(pages[0].read_bytes()))
    if not any(line.startswith(b'<path class="Beam"') for line in rows[0]):
        raise ValueError(f'{score.name}: reference has no beam')
    for i, (a, b) in enumerate(zip_longest(*rows, fillvalue=b''), 1):
        if a != b:
            match = re.match(rb'<(\w+) class="(\w+)"', a or b)
            key = f'{match[2].decode()} {match[1].decode()}' if match else 'page SVG'
            return key, f'{key} differs at SVG line {i} in a cross-staff beam'
    return None


def batch(base, seed, replay, reports):
    sources = []
    if replay:
        sources.append(base / 'replay.mscx')
        shutil.copyfile(replay, sources[0])
    else:
        for name, xml in cases(seed):
            score = base / f'{name}.mscx'
            score.write_text(xml)
            sources.append(score)
    draw(base, sources)
    found = {}
    # The two-chord probes are the minimal versions of the longer beams.
    for score in sources:
        diff = difference(base, score)
        if diff:
            found.setdefault(diff[0], score)
            print(score.name, diff[1], flush=True)
    print(f'BEAMS {seed} {len(sources)} drawn, {len(found)} distinct differences', flush=True)
    if replay or not found:
        return int(bool(found))
    verify = base / 'verify-beams'
    verify.mkdir()
    time.sleep(2)
    draw(verify, found.values())
    for i, (key, score) in enumerate(found.items()):
        diff = difference(verify, score)
        if diff and diff[0] == key:
            case = base.parent / f'beams-{seed}-{i}'
            case.mkdir(exist_ok=True)
            path = case / 'score.mscx'
            shutil.copyfile(score, path)
            reports.add(Finding(4, 'layout', key, diff[1], score.name, path))
        else:
            print(f'UNVERIFIED {key}', flush=True)
    return 1
