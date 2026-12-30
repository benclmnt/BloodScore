# SPDX-License-Identifier: GPL-3.0-only
# /// script
# requires-python = ">=3.11"
# dependencies = ["fonttools==4.69.1", "PySide6-Essentials==6.10.2"]
# ///
"""uv run pkg/draw/generate_smufl.py [reference/src]

Cache EngravingFont's immutable symbol metrics once at build time rather than
loading 8 fonts and building thousands of QPainterPaths on every invocation.
Run on macOS (Qt CoreText, same as the 4.7.8 oracle). No runtime Qt dependency.
"""
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import sys

os.environ['QT_QPA_PLATFORM'] = 'offscreen'
from fontTools.ttLib import TTFont
from PySide6.QtGui import QFont, QFontDatabase, QFontMetricsF, QGuiApplication, QImage, QPainterPath

root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(subprocess.check_output(
    ['git', 'rev-parse', '--path-format=absolute', '--git-common-dir'], text=True).strip()).parent / 'reference/src'
fonts = root / 'fonts'
engraving = root / 'src/engraving'
source = (engraving / 'internal/engravingfont.cpp').read_text()
module = (engraving / 'engravingmodule.cpp').read_text()
faces = re.findall(r'addMusicFont\("([^"]+)", FontDataKey\(u"([^"]+)"\),\s*":/fonts/([^"]+)"', module)
assert len(faces) == 8
alternates = re.findall(r'std::string\("(\w+)"\),\s*std::string\("(\w+)"\),\s*SymId::(\w+)', source)
anchors = re.findall(r'"(\w+)", SmuflAnchorId::', source)
assert len(anchors) == 9 and len(alternates) > 100

def symbol(s):
    return s.replace('fourStringTabClef', '4stringTabClef').replace('sixStringTabClef', '6stringTabClef')

def tag(family):
    return family.replace(' ', '')

def load(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))

def pack(i, count):
    # Contiguous ASCII range ?..~. The runtime decoder needs no lookup table.
    assert 0 <= i < 1 << (6 * count), (i, count)
    return ''.join(chr(63 + ((i >> (6*j)) & 63)) for j in reversed(range(count)))

def signed(value, count, scale):
    return pack(round(value * scale) + (1 << (6 * count - 1)), count)

def table(name, data):
    lines.append(f'priv const {name}: str = r"{data}"')

def codepoints(item):
    for key in ['codepoint', 'alternateCodepoint']:
        if key in item:
            yield int(item[key][2:], 16)

# Music and Unicode fallback codes from SMuFL, and MuseScore stylistic
# alternates (some replace the standard noteheads rather than adding names).
glyphs = load(fonts / 'smufl/glyphnames.json')
compound = {name: re.findall(r'SymId::(\w+)', parts) for name, parts in
            re.findall(r'\{ SymId::(\w+), \{([^{}]+)\}', source)}
assert len(compound) == 7 and max(map(len, compound.values())) <= 5
names = sorted(glyphs.keys() | {symbol(alt) for _, _, alt in alternates} | compound.keys())
sys.dont_write_bytecode = True
import text_tables
lines = [*text_tables.HEADER, f'priv const SYMBOL_COUNT: u64 = {len(names)}']
blob = ''
index = ''
for name in names:
    index += pack(len(blob), 3)
    blob += name
table('SYMBOL_NAMES', blob)
table('SYMBOL_INDEX', index + pack(len(blob), 3))
codes = [next(codepoints(glyphs.get(name, {})), 0) for name in names]
table('SYMBOL_CODES', ''.join(pack(code, 3) for code in codes))
table('CODE_NAMES', ''.join(pack(code, 3) + pack(i, 2) for code, i in sorted(
    (code, i) for i, code in enumerate(codes) if code)))
# Five 12-bit component symbol indices fit in a u64, low index first.
lines += ['', 'priv fn ornament(id: u64) -> u64 {', '    match id {']
for name, parts in compound.items():
    value = sum((names.index(part) + 1) << (12 * i) for i, part in enumerate(parts))
    lines.append(f'        {names.index(name)} => 0x{value:x}, // {name}')
lines += ['        _ => 0', '    }', '}']
lines += ['', '@derive(Copy, Eq)', 'pub enum MusicFont { ' + ', '.join(tag(f) for _, f, _ in faces) + ' }',
          '', 'pub fn MusicFont.from_name(name: str) -> MusicFont {', '    match std.text.ascii_lower_str(name) {']
for label, family, _ in faces:
    for alias in sorted({label, family}):
        lines.append(f'        "{alias.lower()}" => .{tag(family)},')
lines += ['        _ => .Bravura', '    }', '}', '', 'pub fn MusicFont.family(f: MusicFont) -> str {', '    match f {']
for _, family, _ in faces:
    lines.append(f'        .{tag(family)} => "{family}",')
lines += ['    }', '}', '', 'priv fn anchor_index(name: str) -> u64 {', '    match name {']
for i, name in enumerate(anchors):
    lines.append(f'        "{name}" => {i},')
lines += ['        _ => 9', '    }', '}', '']

# QFontProvider::boundingRect(char32_t) uses a 4x path on a 1200 dpi
# paint device. QFontMetricsF::horizontalAdvance uses the unscaled size.
app = QGuiApplication([])
dev = QImage(1, 1, QImage.Format.Format_RGB32)
dev.setDotsPerMeterY(round(1200 / .0254))
defaults = {}
dimensions = {}
record_size = 3 + 4 + 4 * 3 + 3 + 1
lines.append(f'priv const GLYPH_RECORD_SIZE: u64 = {record_size}')
for _, family, path in faces:
    file = fonts / path
    meta, = [p for p in file.parent.glob('*.json') if 'Text' not in p.name]
    data = load(meta)
    defaults[family] = data.get('engravingDefaults', {})
    cmap = TTFont(file).getBestCmap()
    assert QFontDatabase.addApplicationFont(str(file)) >= 0
    f = QFont(family)
    f.setPointSizeF(1.75 * 4 * 72 / 25.4)
    f.setBold(False)
    f.setStyleStrategy(QFont.StyleStrategy.PreferTypoLineMetrics)
    f.setHintingPreference(QFont.HintingPreference.PreferVerticalHinting)
    metrics = QFontMetricsF(f, dev)
    big = QFont(f, dev)
    big.setPointSizeF(f.pointSizeF() * 4)
    entries = glyphs.copy()
    # The anchors of an alternate go to its symbol, whether or not the font lists the alternate.
    anchor_data = {}
    for name, points in sorted(data.get('glyphsWithAnchors', {}).items()):
        if name not in names:
            name = next((symbol(target) for _, alt, target in alternates if alt == name), name)
        anchor_data[name] = anchor_data.get(name, {}) | points
    for base, alt, target in alternates:
        for item in data.get('glyphsWithAlternates', {}).get(base, {}).get('alternates', []):
            if item['name'] == alt:
                entries[symbol(target)] = item
    index, records, points = '', '', ''
    for name in names:
        code = next((c for c in codepoints(entries.get(name, {})) if c in cmap), 0)
        if code:
            shape = QPainterPath()
            shape.addText(0, 0, big, chr(code))
            box = shape.boundingRect()
        if not code or not box.isValid():
            index += pack(0, 2)
            continue
        assert len(records) % record_size == 0
        index += pack(1 + len(records) // record_size, 2)
        records += pack(code, 3) + pack(round(metrics.horizontalAdvance(chr(code)) * 64), 4)
        for x in (box.x(), box.y(), box.width(), box.height()):
            # Preserve Qt's rounded *size* as well as the origin. Fractional
            # curve extrema affect both spring spacing and 26.6 snapping.
            bits, = struct.unpack('>Q', struct.pack('>d', x / 4))
            records += pack(dimensions.setdefault(bits, len(dimensions)), 3)
        start = len(points) // 11
        for i, key in enumerate(anchors):
            if key in anchor_data.get(name, {}):
                x, y = anchor_data[name][key]
                points += pack(i, 1) + signed(x, 5, 10_000_000) + signed(-y, 5, 10_000_000)
        records += pack(start, 3) + pack(len(points) // 11 - start, 1)
    print(f'{family}: {len(records)//record_size} glyphs, {len(points)//11} anchors')
    table(tag(family).upper(), index + records + points)
    lines.append(f'priv const {tag(family).upper()}_ANCHORS: u64 = {len(index)+len(records)}')

table('GLYPH_DIMENSIONS', ''.join(pack(bits, 11) for bits in dimensions))
lines += ['', 'priv fn lookup(f: MusicFont, id: u64) -> Glyph {', '    match f {']
for _, family, _ in faces:
    ident = tag(family).upper()
    lines.append(f'        .{tag(family)} => decode_glyph(f, id, {ident}, {ident}_ANCHORS),')
lines += ['    }', '}', '', 'priv fn font_anchor(f: MusicFont, pos: u64, count: u64, key: u64) -> ms_geom.Point {', '    match f {']
for _, family, _ in faces:
    lines.append(f'        .{tag(family)} => decode_anchor({tag(family).upper()}, pos, count, key),')
lines += ['    }', '}', '', 'pub fn MusicFont.engraving_default(f: MusicFont, key: str) -> Option<f64> {', '    match f {']
for family, props in defaults.items():
    lines.append(f'        .{tag(family)} => match key {{')
    for name, value in sorted(props.items()):
        if isinstance(value, (float, int)):
            lines.append(f'            "{name}" => .Some({float(value)}),')
    lines += ['            _ => .None', '        },']
lines += ['    }', '}', '']
Path(__file__).with_name('smufl_data.blood').write_text('\n'.join(lines))

text_tables.generate(module, fonts, pack, signed, next(codepoints(glyphs['dynamicForte'])))
