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
Letters keep their nominal glyphs: joining, reordering and mark placement
aren't applied. Run on macOS.
"""
import os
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
        raw = raw_font(file, font)
        rows = ''.join(face_row(font, raw, c, g) for c, g in sorted(cmap.items()))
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
    lines += [f'priv const FACE_{index}: str = r"{rows}"' for index, *_, rows, _, _ in faces]

    def switch(decl, values, default):
        lines.extend(['', decl + ' {', '    match index {'])
        lines.extend(f'        {i} => {value},' for i, value in values)
        lines.extend([f'        _ => {default}', '    }', '}'])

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
