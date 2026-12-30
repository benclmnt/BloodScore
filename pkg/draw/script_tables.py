# SPDX-License-Identifier: MIT
# /// script
# requires-python = ">=3.11"
# dependencies = ["fonttools==4.69.1", "PySide6-Essentials==6.10.2"]
# ///
"""uv run pkg/draw/script_tables.py

Metrics of the macOS fonts for scripts that no face in text_data.blood covers
(Thai, Devanagari, Cherokee, Old Hungarian, ...). A script can have both regular
and bold members in the same font collection. SCRIPTS names the faces that
MuseScore 4.7.8 embeds in a PDF of each script's letters set in Edwin.
Run on macOS. Script layout uses font glyph numbers after cmap selection.
"""
import os
from script_layout import SYSTEMS, apple, features, layout_system, positioning, substitutions, STAGES
from io import BytesIO
from itertools import groupby
from pathlib import Path
import unicodedata

os.environ['QT_QPA_PLATFORM'] = 'offscreen'
from fontTools.ttLib import TTCollection, TTFont
from fontTools.unicodedata import block, script, script_horizontal_direction
from PySide6.QtGui import QGuiApplication, QRawFont

FONTS = Path('/System/Library/Fonts')
ASSETS = Path('/System/Library/AssetsV2/com_apple_MobileAsset_Font8')
# The faces of text_data.blood end before FIRST; leave room for FIRST_OUTLINE.
FIRST, LAST = 126, 65535 - 16
BIDI = {'R': 1, 'EN': 2, 'AN': 3, 'AL': 4, 'NSM': 5}  # BIDI_* in text_data.blood

NOTO = {
    'Adlm': 'Adlam', 'Avst': 'Avestan', 'Bamu': 'Bamum', 'Bass': 'BassaVah', 'Batk': 'Batak', 'Bhks': 'Bhaiksuki',
    'Bugi': 'Buginese', 'Buhd': 'Buhid', 'Cari': 'Carian', 'Aghb': 'CaucasianAlbanian', 'Cakm': 'Chakma',
    'Cham': 'Cham', 'Xsux': 'Cuneiform', 'Cprt': 'Cypriot', 'Dupl': 'Duployan', 'Egyp': 'EgyptianHieroglyphs',
    'Elba': 'Elbasan', 'Glag': 'Glagolitic', 'Goth': 'Gothic', 'Rohg': 'HanifiRohingya', 'Hano': 'Hanunoo',
    'Hatr': 'Hatran', 'Armi': 'ImperialAramaic', 'Phli': 'InscriptionalPahlavi', 'Prti': 'InscriptionalParthian',
    'Java': 'Javanese', 'Kthi': 'Kaithi', 'Knda': 'Kannada', 'Kali': 'KayahLi', 'Khar': 'Kharoshthi',
    'Khoj': 'Khojki', 'Sind': 'Khudawadi', 'Lepc': 'Lepcha', 'Limb': 'Limbu', 'Lina': 'LinearA', 'Linb': 'LinearB',
    'Lisu': 'Lisu', 'Lyci': 'Lycian', 'Lydi': 'Lydian', 'Mahj': 'Mahajani', 'Mand': 'Mandaic', 'Mani': 'Manichaean',
    'Marc': 'Marchen', 'Mtei': 'MeeteiMayek', 'Mend': 'MendeKikakui', 'Mero': 'Meroitic', 'Merc': 'Meroitic',
    'Plrd': 'Miao', 'Modi': 'Modi', 'Mong': 'Mongolian', 'Mroo': 'Mro', 'Mult': 'Multani', 'Mymr': 'Myanmar',
    'Nkoo': 'NKo', 'Nbat': 'Nabataean', 'Talu': 'NewTaiLue', 'Newa': 'Newa', 'Olck': 'OlChiki',
    'Hung': 'OldHungarian', 'Ital': 'OldItalic', 'Narb': 'OldNorthArabian', 'Perm': 'OldPermic',
    'Xpeo': 'OldPersian', 'Sarb': 'OldSouthArabian', 'Orkh': 'OldTurkic', 'Osge': 'Osage', 'Osma': 'Osmanya',
    'Hmng': 'PahawhHmong', 'Palm': 'Palmyrene', 'Pauc': 'PauCinHau', 'Phag': 'PhagsPa', 'Phnx': 'Phoenician',
    'Phlp': 'PsalterPahlavi', 'Rjng': 'Rejang', 'Samr': 'Samaritan', 'Saur': 'Saurashtra', 'Shrd': 'Sharada',
    'Sidd': 'Siddham', 'Sora': 'SoraSompeng', 'Sund': 'Sundanese', 'Sylo': 'SylotiNagri', 'Tglg': 'Tagalog',
    'Tagb': 'Tagbanwa', 'Tale': 'TaiLe', 'Tavt': 'TaiViet', 'Takr': 'Takri', 'Thaa': 'Thaana', 'Tfng': 'Tifinagh',
    'Tirh': 'Tirhuta', 'Ugar': 'Ugaritic', 'Vaii': 'Vai', 'Wcho': 'Wancho', 'Wara': 'WarangCiti', 'Yiii': 'Yi',
}
SCRIPTS = {
    **{tag: f'NotoSans{name}-Regular' for tag, name in NOTO.items()},
    'Orya': 'NotoSansOriya', 'Lana': 'NotoSansTaiTham', 'Ahom': 'NotoSerifAhom-Regular', 'Bali': 'NotoSerifBalinese-Regular',
    'Beng': 'KohinoorBangla-Regular', 'Deva': 'KohinoorDevanagari-Regular', 'Gujr': 'KohinoorGujarati-Regular',
    'Telu': 'KohinoorTelugu-Regular', 'Guru': 'MuktaMahee-Regular', 'Khmr': 'KhmerSangamMN', 'Laoo': 'LaoSangamMN',
    'Mlym': 'MalayalamSangamMN', 'Sinh': 'SinhalaSangamMN', 'Taml': 'TamilSangamMN', 'Brah': 'TamilSangamMN',
    'Gran': 'TamilSangamMN', 'Thai': 'Thonburi', 'Tibt': 'Kailasa', 'Cans': 'EuphemiaUCAS', 'Cher': 'Galvji',
    'Runr': 'AppleSymbols', 'Dsrt': 'AppleSymbols', 'Shaw': 'AppleSymbols', 'Bopo': 'PingFangSC-Regular',
}


def pack(i, count):
    # As in generate_smufl.py: big-endian base 64 from '?'.
    assert 0 <= i < 1 << (6 * count), (i, count)
    return ''.join(chr(63 + ((i >> (6 * j)) & 63)) for j in reversed(range(count)))


def signed(value, count):
    return pack(round(value) + (1 << (6 * count - 1)), count)


def installed(wanted):
    found = {}
    pingfang, = ASSETS.glob('*/AssetData/PingFang.ttc')
    for file in [*sorted(FONTS.rglob('*.[ot]t[cf]')), pingfang]:
        fonts = TTCollection(file, lazy=True).fonts if file.suffix == '.ttc' else [TTFont(file, lazy=True)]
        for member, font in enumerate(fonts):
            name = font['name'].getDebugName(6)
            if name in wanted:
                found.setdefault(name, (file, member, font))
    assert not wanted - found.keys(), wanted - found.keys()
    return found


def raw_font(file, font):
    units = font['head'].unitsPerEm
    if file.suffix == '.ttc':
        buf = BytesIO()
        font.save(buf)
        raw = QRawFont(buf.getvalue(), units)
    else:
        raw = QRawFont(str(file), units)
    assert raw.isValid() and raw.pixelSize() == units, file
    return raw


def face_row(font, raw, code, glyph):
    # The GLYPH_BYTES row of text_data.blood, without kerning.
    gid = font.getGlyphID(glyph)
    box = raw.boundingRect(gid)
    width = font['hmtx'][glyph][0]
    classes = font['GDEF'].table.GlyphClassDef if 'GDEF' in font else None
    mark = classes.classDefs.get(glyph) == 3 if classes else unicodedata.category(chr(code)) == 'Mn'
    if mark:
        width = -width - 1
    values = (width, box.x(), -box.bottom(), box.width(), box.height())
    return pack(code, 3) + pack(gid, 3) + ''.join(signed(n, 3) for n in values) + pack(0, 3)


def ranges(keyed):
    """Runs of consecutive codes with the same value: (first, last, value)."""
    items = sorted(keyed.items())
    for _, run in groupby(enumerate(items), lambda x: (x[1][0] - x[0], x[1][1])):
        run = [item for _, item in run]
        yield run[0][0], run[-1][0], run[0][1]


def role(c):
    ch = chr(c)
    tag = script(ch)
    cat = unicodedata.category(ch)
    name = unicodedata.name(ch, '')
    if tag in ('Mong', 'Adlm', 'Nkoo', 'Mand', 'Phag', 'Rohg', 'Mani', 'Phlp'):
        if cat.startswith('L'):
            return 1
        if cat.startswith('M'):
            return 2
    if tag in SYSTEMS or tag in ('Bhks', 'Modi', 'Newa', 'Sidd', 'Tirh'):
        if name.endswith(' VIRAMA'):
            return 5
        if c in (0x93f, 0x9bf, 0x9c7, 0x9c8, 0xa3f, 0xabf, 0xb47, 0xbc6, 0xbc7, 0xbc8, 0x1031):
            return 4
        if c == 0x103c:  # Myanmar medial ra
            return 8
        if name.endswith(' NUKTA') or 'CONSONANT SIGN MEDIAL' in name:
            return 9
        if tag in ('Deva', 'Gujr') and 'VOWEL SIGN' in name:
            return 7
        if cat.startswith('L'):
            return 6 if name.endswith(' LETTER RA') else 3
    return 0


def main():
    app = QGuiApplication([])
    names = sorted(set(SCRIPTS.values()))
    found = installed(set(names))
    regular = {}
    for name in names:
        file, _, _ = found[name]
        if file.suffix != '.ttc':
            continue
        bold = name.removesuffix('-Regular') + '-Bold'
        for member, font in enumerate(TTCollection(file, lazy=True).fonts):
            if font['name'].getDebugName(6) == bold:
                found[bold] = file, member, font
                regular[bold] = name
    names += sorted(regular)
    assert FIRST + len(names) - 1 <= LAST
    owner = {}
    faces = []
    programs = {}
    shapes = []
    metrics_by_id = []
    opentype = {}
    plans = []
    for index, name in enumerate(names, FIRST):
        file, member, font = found[name]
        tags = {tag for tag, face in SCRIPTS.items() if face == regular.get(name, name)}
        # Signs shared by several scripts (the danda, the baht) go with the script of their block.
        cmap = {c: g for c, g in font.getBestCmap().items() if c < 0x40000}
        blocks = {block(chr(c)) for c in cmap if script(chr(c)) in tags}
        cmap = {c: g for c, g in cmap.items() if script(chr(c)) in tags
                or (script(chr(c)) in ('Zyyy', 'Zinh') and block(chr(c)) in blocks)}
        if name in regular:
            assert cmap
        else:
            assert cmap and not any(c in owner for c in cmap), name
            owner.update(dict.fromkeys(cmap, index))
        # Qt requires an engine for the entire writing system here. A
        # space or digit in that item is measured in the same face. These
        # extra cmap rows do not give the script ownership of Latin text.
        if tags & {'Deva', 'Beng', 'Guru', 'Gujr', 'Telu', 'Orya', 'Knda', 'Taml',
                   'Mlym', 'Sinh', 'Khmr', 'Mymr', 'Nkoo'}:
            cmap.update((c, g) for c, g in font.getBestCmap().items()
                        if 32 <= c <= 0x7e and script(chr(c)) == 'Zyyy')
        raw = raw_font(file, font)
        rows = ''.join(face_row(font, raw, c, g) for c, g in sorted(cmap.items()))
        system = layout_system(font, tags)
        shaped = False
        if tags & {'Thai', 'Laoo', 'Khmr', 'Mlym', 'Sinh', 'Tibt'}:
            program = apple(font, pack, signed)
            shapes.append((index, programs.setdefault(program, index)))
            shaped = True
        elif system != 'DFLT' or tags & SYSTEMS.keys() or name.startswith('Noto'):
            anchors = positioning(font, system, pack, signed)
            if anchors or features(font, system, 'GSUB', STAGES):
                pair = (substitutions(font, system, pack), anchors)
                plans.append((index, opentype.setdefault(pair, index)))
                shaped = True
        if shaped:
            assert len(font.getGlyphOrder()) < 4095
            # The cmap prefix is sorted by code. The suffix is addressed by
            # glyph number, including ligatures and positional alternates.
            metrics_by_id.append((index, len(cmap)))
            rows += ''.join(face_row(font, raw, 0x3ffff, g) for g in font.getGlyphOrder())
        os2 = font.get('OS/2')
        heights = (os2.sTypoAscender, -os2.sTypoDescender, os2.sTypoLineGap) if os2 else ()
        if not any(heights[:2]):
            heights = (raw.ascent(), raw.descent(), raw.leading())
        metrics = ', '.join(str(float(n)) for n in (raw.unitsPerEm(), *heights, raw.xHeight(), raw.capHeight()))
        path = '' if file.is_relative_to(ASSETS) else str(file)
        faces.append((index, name, file.name, path, member, len(cmap), rows, metrics,
                      f'({float(raw.underlinePosition())}, {float(raw.lineThickness())})'))
    kinds = {}
    for c in owner:
        kind = BIDI.get(unicodedata.bidirectional(chr(c)))
        # Only right-to-left letters need an entry, and what stands between them.
        if kind and script_horizontal_direction(script(chr(c)), 'LTR') == 'RTL':
            kinds[c] = kind
    lines = ['// SPDX-License-Identifier: MIT', 'namespace ms_draw', '', '// Generated by script_tables.py. Do not edit by hand.',
             f'priv const FIRST_SCRIPT_FACE: u16 = {FIRST}',
             '// Runs of codes: first, last, face - FIRST_SCRIPT_FACE.',
             f'priv const SCRIPT_FACES: str = r"{"".join(pack(a, 3) + pack(b, 3) + pack(i - FIRST, 2) for a, b, i in ranges(owner))}"',
             '// Runs of codes: first, last, BIDI_* class.',
             f'priv const SCRIPT_BIDI: str = r"{"".join(pack(a, 3) + pack(b, 3) + pack(k, 2) for a, b, k in ranges(kinds))}"']
    # More than one script can share a face. Common and inherited
    # characters keep the preceding script's item.
    tags = {tag: i for i, tag in enumerate(sorted(SCRIPTS), 1)}
    items = {c: tags[script(chr(c))] for c in owner if script(chr(c)) in tags}
    lines.append(f'priv const SCRIPT_ITEMS: str = r"{"".join(pack(a, 3) + pack(b, 3) + pack(i, 2) for a, b, i in ranges(items))}"')
    roles = {c: role(c) for c in owner if role(c)}
    lines.append(f'priv const SCRIPT_ROLES: str = r"{"".join(pack(a, 3) + pack(b, 3) + pack(i, 2) for a, b, i in ranges(roles))}"')
    # Split only vowels whose canonical left component moves before
    # the consonant group. Other decompositions stay with their shaper.
    lines += ['priv fn split_vowel(code: u32) -> Option<(u32, u32)> {', '    match code {']
    for c in sorted(owner):
        parts = unicodedata.decomposition(chr(c)).split()
        if len(parts) == 2 and 'VOWEL SIGN' in unicodedata.name(chr(c), ''):
            left, right = (int(v, 16) for v in parts)
            if roles.get(left) == 4:
                lines.append(f'        {hex(c)} => .Some(({hex(left)}, {hex(right)})),')
    lines += ['        _ => .None', '    }', '}']
    lines += [f'priv const FACE_{index}: str = r"{rows}"' for index, *_, rows, _, _ in faces]

    def switch(decl, values, default):
        lines.extend(['', decl + ' {', '    match index {'])
        lines.extend(f'        {i} => {value},' for i, value in values)
        lines.extend([f'        _ => {default}', '    }', '}'])

    for (gsub, gpos), i in opentype.items():
        lines.extend([f'priv const GSUB_{i}: str = r"{gsub}"', f'priv const GPOS_{i}: str = r"{gpos}"'])
    switch('priv fn script_ot(index: u16) -> (str, str)', [(i, f'(GSUB_{key}, GPOS_{key})') for i, key in plans], '("", "")')
    lines.extend(f'priv const MORX_{i}: str = r"{table}"' for table, i in programs.items())
    switch('priv fn script_morx(index: u16) -> str', [(i, f'MORX_{key}') for i, key in shapes], '""')
    switch('priv fn script_glyphs(index: u16) -> u16', metrics_by_id, '0')
    lines.append(f'priv const FIRST_BOLD_SCRIPT: u16 = {FIRST + len(names) - len(regular)}')
    switch('priv fn bold_script(index: u16) -> u16',
           [(FIRST + names.index(base), FIRST + names.index(bold)) for bold, base in regular.items()], 'index')
    switch('priv fn script_data(index: u16) -> str', [(f[0], f'FACE_{f[0]}') for f in faces], '""')
    switch('priv fn script_name(index: u16) -> str', [(f[0], f'"{f[1]}"') for f in faces], '""')
    switch('priv fn script_file(index: u16) -> str', [(f[0], f'"{f[2]}"') for f in faces], '""')
    switch('priv fn script_path(index: u16) -> str', [(f[0], f'"{f[3]}"') for f in faces if f[3]], '""')
    switch('priv fn script_member(index: u16) -> u32', [(f[0], f[4]) for f in faces if f[4]], '0')
    switch('priv fn script_decoration(index: u16) -> (f64, f64)', [(f[0], f[8]) for f in faces], '(0.0, 0.0)')
    *rest, last = faces
    switch('priv fn script_metrics(index: u16, pixels: f64) -> FontMetrics',
           [(f[0], f'scaled_metrics(index, pixels, {f[7]})') for f in rest], f'scaled_metrics(index, pixels, {last[7]})')
    Path(__file__).with_name('script_data.blood').write_text('\n'.join(lines) + '\n')
    print(len(faces), 'faces', len(owner), 'codes')


if __name__ == '__main__':
    main()
