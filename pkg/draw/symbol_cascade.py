"""Recover Studio's macOS symbol cascade for text_tables.py.

QRawFont knows the glyph geometry, but not which family Studio selected.
Standalone Qt has a different application cascade. Probe the actual PDF
writer's Type0 fonts and ToUnicode ranges, never the contours or layout.
"""
from collections import defaultdict
from pathlib import Path
import json
import os
import re
import subprocess
import tempfile
import unicodedata
from fontTools.ttLib import TTCollection, TTFont

BLOCKS = (range(0xa1, 0x100), range(0x2100, 0x2800))
ASSETS = Path('/System/Library/AssetsV2/com_apple_MobileAsset_Font8')


def font_codes(pdf):
    # Qt emits either contiguous ranges or a list of singleton destinations.
    objects = dict(re.findall(rb'(?m)^(\d+) 0 obj\n(.*?)\nendobj', pdf, re.S))
    for obj in objects.values():
        ref = re.search(rb'/ToUnicode (\d+) 0 R', obj)
        if not ref:
            continue
        name = re.search(rb'/BaseFont /(\S+)', obj)[1].decode('ascii')
        for a, b, values in re.findall(rb'<(\w+)> <(\w+)> ([^\n]+)', objects[ref[1]]):
            codes = [int(v, 16) for v in re.findall(rb'<(\w+)>', values)]
            n = int(b, 16) - int(a, 16) + 1
            if not values.startswith(b'['):
                codes = range(codes[0], codes[0] + n)
            assert len(codes) == n
            for c in codes:
                if any(c in block for block in BLOCKS):
                    yield c, name


def probe(mscore, primary):
    symbols = ''.join(chr(c) for block in BLOCKS for c in block
                      if unicodedata.category(chr(c)) in ('So', 'Sm', 'Ps', 'Pe'))
    with tempfile.TemporaryDirectory() as tmp:
        jobs = []
        for i, (family, bold, italic, _) in primary.items():
            text = symbols
            if bold == 'true':
                text = f'<b>{text}</b>'
            if italic == 'true':
                text = f'<i>{text}</i>'
            score = Path(tmp) / f'{i}.mscx'
            score.write_text(f'''<museScore version="4.60"><Score>
<Style><pageWidth>40</pageWidth><pageHeight>5</pageHeight><staffTextFontFace>{family}</staffTextFontFace></Style>
<Part><Staff id="1"><StaffType group="pitched"/></Staff><Instrument id="piano"/></Part>
<Staff id="1"><Measure><voice><StaffText><text><font face="{family}"/><font size="1"/>{text}</text></StaffText>
<Rest><durationType>measure</durationType><duration>4/4</duration></Rest></voice></Measure></Staff></Score></museScore>''')
            jobs.append({'in': str(score), 'out': str(score.with_suffix('.pdf'))})
        batch = Path(tmp) / 'batch.json'
        batch.write_text(json.dumps(jobs))
        # The app ships its own Qt plugins. Don't inherit PySide's offscreen platform.
        env = {k: v for k, v in os.environ.items() if not k.startswith(('QT_', 'QML', 'DYLD_'))}
        env['QT_HASH_SEED'] = '0'
        subprocess.run([mscore, '-F', '-t', '-j', batch], env=env, check=True)
        for i, job in zip(primary, jobs):
            choices = dict(font_codes(Path(job['out']).read_bytes()))
            assert len(choices) > 1000, (i, len(choices))
            yield i, choices


def system_faces(root):
    for filename in ('Menlo.ttc', 'LucidaGrande.ttc', 'Helvetica.ttc', 'ヒラギノ角ゴシック W3.ttc',
                     'ヒラギノ角ゴシック W6.ttc', 'ヒラギノ明朝 ProN.ttc', 'Supplemental/Apple Chancery.ttf'):
        path = root / filename
        faces = TTCollection(path, lazy=True).fonts if path.suffix == '.ttc' else [TTFont(path, lazy=True)]
        for member, font in enumerate(faces):
            yield path, member, font
    for filename in ['Kaiti.ttc', 'PingFang.ttc']:
        path, = ASSETS.glob('*/AssetData/' + filename)
        for member, font in enumerate(TTCollection(path, lazy=True).fonts):
            yield path, member, font


def is_text_face(name, cmap):
    return name != 'Campania' and all(c in cmap for c in range(65, 91))


def cascade(mscore, paths, fallbacks):
    primary = {}
    for i, face in enumerate(paths):
        name, _, _, path = face
        cmap = TTFont(path).getBestCmap()
        if cmap and is_text_face(name, cmap):
            primary[i] = face
    choices = dict(probe(mscore, primary))
    selected = defaultdict(set)
    for row in choices.values():
        for code, name in row.items():
            selected[name].add(code)
    members = {}
    index = {}
    for file, blocks in fallbacks.items():
        font = TTFont(file)
        name = font['name'].getDebugName(6)
        index[name] = len(paths)
        members[len(paths)] = (0, selected[name] | {c for a, b in blocks for c in range(a, b + 1)})
        paths.append((font['name'].getBestFamilyName(), '', '', file))
    for file, member, font in system_faces(Path('/System/Library/Fonts')):
        name = font['name'].getDebugName(6)
        if name not in selected:
            continue
        index[name] = len(paths)
        members[len(paths)] = (member, selected[name])
        bold = font['head'].macStyle & 1 or font['OS/2'].usWeightClass >= 600
        italic = font['head'].macStyle & 2
        paths.append((font['name'].getBestFamilyName(), 'true' if bold else '', 'true' if italic else '', file))
    rows = defaultdict(list)
    for i, choices_for_face in choices.items():
        # Printable ASCII: one byte per BMP symbol. A zero means primary
        # coverage or an engine whose outlines we don't support yet.
        row = ''.join(chr(63 + index.get(choices_for_face.get(c), 0)) for block in BLOCKS for c in block)
        assert row.isascii() and max(row) <= '~'
        rows[row].append(i)
    lines = [f'priv const FIRST_SYMBOL: u32 = {hex(BLOCKS[0].start)}',
             'priv fn symbol_engine(primary: u8, code: u32) -> u8 {']
    offset = 0
    for block in BLOCKS:
        prefix = 'let pos = ' if offset == 0 else 'else '
        lines.append(f'    {prefix}if code >= {hex(block.start)} && code < {hex(block.stop)} {{ code - {hex(block.start-offset)} }}')
        offset += len(block)
    lines += ['    else { return 0 }', '    let row = match primary {']
    for row, keys in rows.items():
        lines.append('        ' + ' | '.join(map(str, keys)) + f' => r"{row}",')
    lines += ['        _ => return 0', '    }', '    row.byte(pos.to_u64()) - 63', '}']
    return members, lines
