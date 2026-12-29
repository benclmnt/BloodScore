# SPDX-License-Identifier: MIT
"""Small import probes for the same Studio batch as the exported marks."""
from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
import random
from struct import pack
from xml.etree import ElementTree as ET


def percussion(program, channel, fifths, own=False):
    # Programs and channels here are one-based. The piano alone suggests
    # D major. The second staff's half steps pull the inferred key away.
    def track(events):
        data = events + b'\0\xff\x2f\0'
        return b'MTrk' + pack('>I', len(data)) + data

    def note(status, pitch, length):
        return bytes((0, status, pitch, 80, length, status, pitch, 0))

    piano = b'' if fifths is None else pack('>BBBBbB', 0, 255, 89, 2, fifths, 0)
    kit = b'\0\xff\x59\x02\x02\0' if own else b''
    kit += bytes((0, 0xc0 + channel - 1, program - 1))
    scale = (62, 64, 66, 67, 69, 71, 73, 74)
    for i, pitch in enumerate(scale + scale[::-1]):
        piano += note(0x90, pitch, 96)
        kit += note(0x90 + channel - 1, 60 + i % 2, 96)
    return b'MThd' + pack('>IHHH', 6, 1, 2, 96) + track(piano) + track(kit)


def credit(kind, words, size, bold, italic):
    role = f'<credit-type>{kind}</credit-type>' if kind else ''
    return f'''<score-partwise version="4.0">
      <credit page="1">{role}<credit-words default-x="1100" default-y="1554" justify="right"
        font-size="{size}" font-weight="{'bold' if bold else 'normal'}"
        font-style="{'italic' if italic else 'normal'}">{words}</credit-words></credit>
      <part-list><score-part id="P1"><part-name>Piano</part-name></score-part></part-list>
      <part id="P1"><measure number="1"><attributes><divisions>1</divisions></attributes>
        <note><rest measure="yes"/><duration>4</duration></note></measure></part>
    </score-partwise>'''


@dataclass(frozen=True)
class Probe:
    source: Path
    # With no signature in the file, the piano alone sets the key.
    # Studio counts the drum steps in that case. Check each answer.
    inferred_keys: tuple[int, int] | None = None

    @property
    def ours(self):
        return self.source.with_name(self.source.stem + "-ours.mscx")

    @property
    def studio(self):
        return self.source.with_name(self.source.stem + "-studio.mscx")


def sources(root, seed):
    rng = random.Random(seed)
    for program in (116, 117, 119, *range(120, 129)):
        channel = rng.choice([c for c in range(2, 17) if c != 10])
        for fifths in (None, rng.choice((-3, -1, 1, 3))):
            path = root / f'program-{program}-ch{channel}-{fifths}.mid'
            path.write_bytes(percussion(program, channel, fifths))
            yield Probe(path, (2, -4) if fifths is None else None)
    for own in (False, True):
        path = root / f'channel-10-own-{int(own)}.mid'
        path.write_bytes(percussion(117, 10, 3, own))
        yield Probe(path)
    for name, words in (('music', 'Music by Ada Lake'), ('arranged', 'Arranged by Ada Lake'),
                        ('initial', 'Music by A. Lake')):
        sizes = rng.sample(range(14, 23), 3)
        for i, kind in enumerate(('composer', 'arranger', '')):
            for bold, italic in ((True, False), (False, True), (True, True)):
                path = root / f'credit-{name}-{kind or "untyped"}-{sizes[i]}-{int(bold)}{int(italic)}.musicxml'
                path.write_text(credit(kind, words, sizes[i], bold, italic))
                yield Probe(path)


def marks(path, midi):
    score = ET.parse(path).getroot().find('Score')
    if score is None:
        raise ValueError(f'missing score in {path.name}')
    if midi:
        # Keep a row even for a staff without a written key. A missing
        # sign and an explicit C major sign are different outcomes.
        staves = score.findall('Staff')
        if len(staves) != 2:
            raise ValueError(f'expected two staves in {path.name}, got {len(staves)}')
        return [[(i, tuple((v.tag, v.text) for v in key if v.tag != 'eid'))
                 for i, bar in enumerate(staff.findall('Measure')) for key in bar.findall('.//KeySig')]
                for staff in staves]
    # Size and emphasis may be text properties or inline runs. Compare
    # both, not just the plain words or the credit's nominal role.
    rows = [tuple(ET.tostring(v, encoding='unicode').strip() for v in text
                  if v.tag in ('style', 'fontSize', 'fontStyle', 'bold', 'italic', 'text'))
            for text in score.findall('Staff/VBox/Text') if text.find('text') is not None]
    if not rows:
        raise ValueError(f'missing credit in {path.name}')
    return rows


def opening_key(fifths):
    return [[(0, (('concertKey', str(fifths)),))] for _ in range(2)]


def compare(probes):
    failures = 0
    for probe in probes:
        try:
            ours, studio = (marks(path, probe.source.suffix == '.mid') for path in (probe.ours, probe.studio))
            if probe.inferred_keys:
                expected = tuple(map(opening_key, probe.inferred_keys))
                if (ours, studio) == expected:
                    continue
                print(f'FAIL {probe.source.name}: expected {expected}, got {(ours, studio)}')
            elif ours == studio:
                continue
            else:
                print(f'FAIL {probe.source.name}: {ours} != Studio {studio}')
        except (ET.ParseError, OSError, ValueError) as error:
            print(f'FAIL {probe.source.name}: {error}')
        failures += 1
    print(f'Import marks: {len(probes) - failures}/{len(probes)} passed', flush=True)
    return int(failures != 0)
