# SPDX-License-Identifier: MIT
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
from xml.sax.saxutils import escape
from fontTools.unicodedata import script as unicode_script

ASCII = range(0x21, 0x7f)
# Include IPA Extensions and Spacing Modifier Letters: phonetic
# transcriptions in lyrics and vocal notes use both (e.g. ˈmjuːzɪk).
LATIN = range(0xa1, 0x2b0)
MODIFIERS = (range(LATIN.stop, 0x300),)
# Phonetic Extensions and Supplement also supply octave suffixes
# (8ᵛᵃ), ordinals and small capitals. Latin Extended-C and -D supply
# more phonetic letters, including small capital F and S in -D.
LATIN_EXTENDED_D = range(0xa720, 0xa800)
PHONETIC = (range(0x1d00, 0x1dc0), range(0x2c60, 0x2c80), range(0xa700, LATIN_EXTENDED_D.start), LATIN_EXTENDED_D)
SYMBOLS = (range(LATIN.start, 0x100), range(0x2100, 0x2800))
LETTERLIKE = range(0x2100, 0x2150)
ARROWS = range(0x2190, 0x2200)
# Braille Patterns, arrows and operators, and Supplemental Punctuation.
# Probe separately from the block above: the first engine Qt opens
# for a sign can change its choice for the following ones.
MORE_SIGNS = (range(0x2800, 0x2c00), range(0x2e00, 0x2e80))
# Enclosed Alphanumerics, dingbat digits and the two continuations of
# ①–⑳ in Enclosed CJK Letters and Months. Digits are No, not So. In
# a Hangul item, ㉑ can stay in the Korean face just like ①.
ENCLOSED = (range(0x2460, 0x2500), range(0x2776, 0x2794), range(0x3251, 0x3260), range(0x32b1, 0x32c0))
# Enclosed Alphanumeric Supplement: Apple Symbols covers squared,
# negative circled and negative squared letters but not parenthesized
# ones or DIGIT ZERO FULL STOP. Hiragino covers both groups.
PUNCTUATED = (range(0x1f110, 0x1f12a), range(0x1f100, 0x1f101))
BOXED = tuple(range(first, first + 26) for first in (0x1f130, 0x1f150, 0x1f170))
MUSIC_SIGNS = range(0x2669, 0x2670)
WEATHER_SIGNS = range(0x2600, 0x260e)
SPACE_WIDTHS = range(0x2000, 0x200b)
SPACES = (*SPACE_WIDTHS, 0x202f, 0x205f, 0x3000)
ALPHABETS = (LATIN, range(0x370, 0x530), range(0x1e00, 0x2000))
DIACRITICS = (range(0x300, 0x370),)
# Supplementary accents with system coverage, including IPA contour
# tones, plus the two pairs of combining halves for ties and tildes.
PHONETIC_MARKS = (range(0x1dc0, 0x1dcb), range(0x1dfe, 0x1e00), range(0xfe20, 0xfe24))
# Combining Diacritical Marks for Symbols. Keep the keycap U+20E3
# with the emoji presentation probe; U+20E2 has no system fallback.
SYMBOL_MARKS = (range(0x20d0, 0x20e2), range(0x20e4, 0x20f1))
DIGITS = range(0x30, 0x3a)
ASCII_SIGNS = (range(0x21, 0x30), range(0x3a, 0x41), range(0x5b, 0x61), range(0x7b, 0x7f))
ARABIC_VOWELS = range(0x64b, 0x660)
HEBREW_POINTS = range(0x591, 0x5c8)
# Keep the probe in the number's script. Even the Latin ordinal
# indicators in the Latin-1 block would reset it before × and ÷.
NUMBER_SIGNS = (range(0xa1, 0xc0), range(0xd7, 0xd8), range(0xf7, 0xf8),
                range(0x2010, 0x2028), range(0x2030, 0x205f), range(0x2212, 0x2217),
                range(0x221e, 0x221f), range(0x2248, 0x2249), range(0x2260, 0x2266),
                range(0x22c5, 0x22c6), range(0x29f5, 0x29f6))
# CJK Compatibility: keep the square katakana separate from the Common
# signs. The units (including ㎐, ㎑ and ㏈) can also take the surrounding
# script's engine, e.g. Korean rather than Japanese for 가㏈.
SQUARE_UNITS = range(0x3380, 0x33de)
CJK_COMPAT = (range(0x3300, 0x3358), range(0x3358, 0x3400))
PUNCTUATION = (SYMBOLS[0], range(0x2010, 0x2100))
# Halfwidth Hangul follows halfwidth kana in the same Unicode block.
# Imported titles can contain both (e.g. U+FFB4 in Guitar Pro 3).
KANA = range(0x3001, 0x3100)
HANGUL_TONES = range(0x302e, 0x3030)
CONJOINING_JAMO = range(0x1100, 0x1200)
COMPAT_JAMO = range(0x3131, 0x318f)
# Leave ㊗ and ㊙ to the existing emoji text-presentation probe. It
# registers the downloaded Kaiti face that headless Studio may miss.
ENCLOSED_CJK = (range(0x3200, 0x3297), range(0x3298, 0x3299), range(0x329a, 0x3300))
# Only Common labels inherit the surrounding script. Keep the circled
# numbers in ENCLOSED: their probe must also cover the earlier ①–⑳.
CJK_LABELS = {script: [c for block in ENCLOSED_CJK for c in block
                       if unicode_script(c) == script and not any(c in r for r in ENCLOSED)]
              for script in ('Zyyy', 'Hang', 'Kana')}


def contiguous(codes):
    start = prev = codes[0]
    for code in codes[1:]:
        if code != prev + 1:
            yield range(start, prev + 1)
            start = code
        prev = code
    yield range(start, prev + 1)


ITEM_GROUPS = (MUSIC_SIGNS, SPACES, *DIACRITICS, DIGITS, ARABIC_VOWELS, *ASCII_SIGNS,
               HEBREW_POINTS, *NUMBER_SIGNS, WEATHER_SIGNS, *ENCLOSED, LETTERLIKE, ARROWS, *BOXED, SQUARE_UNITS,
               *contiguous(CJK_LABELS['Zyyy']))
ITEM_SYMBOLS = tuple(c for group in ITEM_GROUPS for c in group)
WIDTH_FORMS = range(0xff01, 0xfff0)
DENSE_BLOCKS = {'han': range(0x4e00, 0xa000), 'hangul': range(0xac00, 0xd7a4)}
# Kangxi radicals, compatibility ideographs and the supplementary Han planes.
SPARSE_HAN = (range(0x2f00, 0x2fd6), range(0xf900, 0xfb00), range(0x20000, 0x40000))
HEBREW_UI = '.SFHebrew-Regular'
ARABIC_UI = '.SFArabic-Regular'
KOREAN_UI = '.AppleKoreanFont-Regular'
KOREAN_MEMBER = '.AppleSDGothicNeoI-Regular'
UI_NAMES = {KOREAN_MEMBER: KOREAN_UI, '.HiraKakuInterface-W4': '.AppleJapaneseFont-Regular'}
ARMENIAN_UI = '.SFArmenian-Regular'
ARMENIAN = (range(0x530, 0x590), range(0xfb13, 0xfb18))
GEORGIAN_UI = '.SFGeorgian-Regular'
MTAVRULI = range(0x1c90, 0x1cc0)
GEORGIAN = (range(0x10a0, 0x1100), MTAVRULI)
# Include the Ethiopic Supplement (tonal marks U+1390–1399),
# Extended and Extended-A along with the main syllabary.
ETHIOPIC = (range(0x1200, 0x13a0), range(0x2d80, 0x2de0), range(0xab00, 0xab30))
HEBREW = (range(0x591, 0x600),)
LATIN_FORMS = (range(0xfb00, 0xfb07),)
HEBREW_FORMS = (range(0xfb1d, 0xfb50),)
ARABIC_EXTENDED_A = range(0x8a0, 0x900)
ARABIC = (range(0x600, 0x700), range(0x750, 0x780), ARABIC_EXTENDED_A)
ARABIC_FORMS = (range(0xfb50, 0xfe00), range(0xfe70, 0xfefd))
BLOCKS = sorted((*ALPHABETS, *MODIFIERS, *PHONETIC, *DIACRITICS, *PHONETIC_MARKS, *ARMENIAN, *GEORGIAN, *ETHIOPIC, *HEBREW, *ARABIC, SPACE_WIDTHS, PUNCTUATION[1], SYMBOLS[1], *MORE_SIGNS,
                 range(0x3000, KANA.stop), CONJOINING_JAMO, COMPAT_JAMO, *ENCLOSED_CJK, *CJK_COMPAT, *LATIN_FORMS, *HEBREW_FORMS, *ARABIC_FORMS, WIDTH_FORMS), key=lambda r: r.start)
LETTERS = ('Lu', 'Ll', 'Lt')
SIGNS = ('Pd', 'Pc', 'Ps', 'Pe', 'Pi', 'Pf', 'Po', 'Sc', 'Sk', 'No', 'Lm', 'Sm', 'So')
# Cascades of the music fonts themselves (Leland, not Leland Text), after
# all those probed. In 4.7.8's PDFs their letters, digits and signs are all
# from a single face in every style: Helvetica for Leland, else SFNS Regular.
ENGRAVED_UI, ENGRAVED_SANS = 60, 61
ASSETS = Path('/System/Library/AssetsV2/com_apple_MobileAsset_Font8')
# The Chinese face of the system font keeps its outlines in Apple's hvgl table.
# The public face has the same design, 2.7% larger. Studio uses the regular
# weight for bold text too.
READABLE_HAN = {'.AppleSimplifiedChineseFont-Regular': 'PingFangSC-Regular'}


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
                yield c, name


def probe(mscore, primary, blocks, categories, script_anchor=''):
    symbols = ''.join(chr(c) for block in blocks for c in block
                      if unicodedata.category(chr(c)) in categories)
    # Joined forms are mostly unencoded. Probe isolated Arabic letters
    # so the PDF's ToUnicode table contains the nominal cmap glyphs.
    # Likewise separate FB1D from combining varika: otherwise HarfBuzz
    # decomposes yod with hiriq, losing the presentation-form destination.
    # Adjacent Chao tone letters U+02E5–02E9 form unencoded contours
    # in the Times fallback. Probe the nominal glyphs separately.
    # SF Armenian can substitute an unencoded short form of լ.
    text_input = ' '.join(symbols) if blocks in (ARABIC, ARMENIAN, HEBREW_FORMS, MODIFIERS) else symbols
    # Separate points with a Common symbol (SMuFL note8thUp), never
    # a letter: Z + dot below composes to U+1E92, losing the dot's
    # ToUnicode destination. A trailing letter sets the item's script
    # without opening a fallback engine before the points are resolved.
    if blocks in (DIACRITICS, PHONETIC_MARKS, SYMBOL_MARKS):
        text_input = '\ue1d7' + '\ue1d7'.join(symbols) + script_anchor
    if blocks in ((ARABIC_VOWELS,), (HEBREW_POINTS,)):
        # Set the script *before* a point with its own script property.
        text_input = script_anchor + '\ue1d7' + '\ue1d7'.join(symbols)
    # Probe fi/fl before ff: opening Lucida Grande first would also
    # resolve fi/fl there instead of Studio's Helvetica.
    if blocks == LATIN_FORMS:
        text_input = symbols[1:3] + symbols[0] + symbols[3:]
    # Arabic Extended-A and Latin Extended-D have little or no
    # coverage in several cascades. Check the dense blocks.
    # Helvetica Oblique and Menlo map Mtavruli capitals to the same
    # glyphs as Mkhedruli. recover_aliases restores these destinations.
    sparse = next((part for group, part in ((ARABIC, ARABIC_EXTENDED_A), (PHONETIC, LATIN_EXTENDED_D),
                                            (GEORGIAN, MTAVRULI)) if blocks == group), ())
    expected = sum(ord(c) not in sparse for c in symbols)
    supplementary = [ord(c) for c in symbols if ord(c) > 0xffff]
    with tempfile.TemporaryDirectory() as tmp:
        jobs = []
        for i, (family, bold, italic, _) in primary.items():
            text = escape(text_input)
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
            # Two fonts can emit the same ToUnicode destination for different
            # inputs. Keep both until we recover their aliases from the cmap.
            choices = defaultdict(set)
            engines = set()
            for code, name in font_codes(Path(job['out']).read_bytes()):
                if code:
                    choices[code].add(name)
                elif supplementary:
                    engines.add(name)
            # Qt emits only the glyph-zero destination for an engine
            # drawing a supplementary scalar. Isolate one such sign per
            # probe; any script anchor must be in a separate engine.
            if supplementary:
                code, = supplementary
                name, = engines.difference(*choices.values())
                choices[code].add(name)
            covered = len(choices) if not sparse else sum(c not in sparse for c in choices)
            assert covered > min(1000, expected * 3 // 4), (i, covered)
            yield i, choices


def system_faces(root):
    for filename in ('Menlo.ttc', 'LucidaGrande.ttc', 'ヒラギノ角ゴシック W3.ttc',
                     'ヒラギノ角ゴシック W6.ttc', 'ヒラギノ明朝 ProN.ttc', 'Supplemental/Apple Chancery.ttf',
                     'Supplemental/Arial Unicode.ttf', 'AppleSDGothicNeo.ttc', 'MuktaMahee.ttc',
                     'Supplemental/AppleMyungjo.ttf', 'Supplemental/SnellRoundhand.ttc',
                     'Supplemental/Songti.ttc', 'NotoNastaliq.ttc', 'SFHebrew.ttf', 'GeezaPro.ttc',
                     'HelveticaNeue.ttc', 'ヒラギノ角ゴシック W4.ttc', 'Supplemental/Thonburi.ttc', 'SFArabic.ttf',
                     'Supplemental/EuphemiaCAS.ttc', 'Hiragino Sans GB.ttc',
                     'NotoSansArmenian.ttc', 'SFArmenian.ttf', 'SFGeorgian.ttf', 'Supplemental/KefaIII.ttf',
                     'Supplemental/Tamil Sangam MN.ttc'):
        path = root / filename
        faces = TTCollection(path, lazy=True).fonts if path.suffix == '.ttc' else [TTFont(path, lazy=True)]
        for member, font in enumerate(faces):
            yield path, member, font
    for filename in ['Kaiti.ttc', 'PingFang.ttc']:
        path, = ASSETS.glob('*/AssetData/' + filename)
        for member, font in enumerate(TTCollection(path, lazy=True).fonts):
            yield path, member, font


def text_cmap(font):
    cmap = font.getBestCmap()
    if cmap is not None:
        return cmap
    # CoreText exposes both Windows symbol codes and their low bytes
    # (Wingdings U+F031 and '1'). Use the same coverage to decide
    # which faces need fallback probes and to build the primary rows.
    symbol = font['cmap'].getcmap(3, 0).cmap
    return {**symbol, **{c - 0xf000: g for c, g in symbol.items() if 0xf000 <= c <= 0xf0ff}}


def is_text_face(cmap):
    return all(c in cmap for c in range(65, 91))


def is_music_face(name, cmap):
    # A font of music signs, or its variant for text (LelandText has no clefs).
    return name.endswith(' Text') or (0xe050 in cmap and not is_text_face(cmap))


def geeza_chain(font):
    chain, = font['morx'].table.MorphChain
    active = [s for s in chain.MorphSubtable if s.SubFeatureFlags & chain.DefaultFlags]
    final, = (s.SubStruct.Substitution for s in active if s.MorphType == 4)
    return active, final


def recover_aliases(choices, font, name, selected, blocks=BLOCKS):
    # Qt maps a glyph to just one scalar: Kaiti's U+22EF becomes U+2026,
    # Lucida Grande's circled P becomes U+2117. In the latter case the real
    # U+2117 can be from another face (Helvetica for MuseJazz Text).
    cmap = font.getBestCmap()
    symbols = [(c, cmap[c]) for block in blocks for c in block if c in cmap]
    for row in choices.values():
        codes = {cmap[c]: c for c, names in row.items() if name in names and c in cmap}
        for c, glyph in symbols:
            if c not in row and glyph in codes:
                row[c].add(name)
                selected.add(c)
                original = row[codes[glyph]]
                if len(original) > 1:
                    original.remove(name)


def cascade(mscore, paths, fallbacks, members, regular_aliases, substitutions, pack):
    # The style may pick a different member of a shared collection.
    def source(i):
        return TTFont(paths[i][3], fontNumber=members.get(i, (0, None))[0])

    def register(target, i, style, family, cascade_index=None):
        key = 4 * (i if cascade_index is None else cascade_index) + style
        assert key not in target
        target[key] = (family, 'true' if style & 1 else '', 'true' if style & 2 else '', paths[i][3])

    primary = {}
    music = {}
    # Synthetic styles still affect the cascade. For example, bold Petaluma
    # Script has no separate face but requests W6 rather than W3 for Ⓟ.
    styles = {(name, b == 'true', i == 'true') for name, b, i, _ in paths}
    for i, face in enumerate(paths):
        name, bold, italic, _ = face
        text = is_text_face(text_cmap(source(i)))
        if text or name.endswith(' Text'):
            for style in range(4):
                b, it = bool(style & 1), bool(style & 2)
                if (name, b, it) not in styles:
                    if (name, b, False) in styles:
                        it = False
                    else:
                        b = False
                        it = it and (name, False, True) in styles
                if (b, it) == (bold == 'true', italic == 'true'):
                    register(primary if text else music, i, style, name)
    # Music text without a Latin alphabet needs the same script probes
    # as ordinary text, plus the separate ASCII probe below.
    primary.update(music)
    # The outline file is shared, but even the regular alias has its
    # own coverage (e.g. .Times Fallback excludes Arabic) and cascade.
    alias_sources = {}
    for key, (alias, family) in enumerate(regular_aliases.items(), len(paths)):
        i, = (i for i, (name, b, it, _) in enumerate(paths) if name == family and not b and not it)
        alias_sources[key] = i
        for style in range(4):
            register(primary, i, style, alias, key)
    # Songti's full-width blanks and legacy CJK outlines both overlap
    # the SMuFL range. U+E818 finds Arial Unicode MS, but is present
    # in Bravura Text itself. U+E826 finds its fallback Hiragino Sans
    # GB, where ToUnicode maps it to U+9FB5.
    songti = {}
    legacy = defaultdict(list)
    for i, row in probe(mscore, primary, ([ord('A'), 0xe260, 0xe818, 0xe826, ord('B')],), ('Lu', 'Co')):
        engine, = row.get(0xe826) or row.get(0x9fb5) or row[0xe818]
        legacy[engine].append(i)
        face = alias_sources.get(i // 4, i // 4)
        blank = any(name.startswith('STSongti-SC-') for name in row.get(0xe260, ()))
        # Synthetic styles and aliases share one FaceIndex.
        assert face not in songti or songti[face] == blank, primary[i]
        songti[face] = blank
    # Qt can reuse a previously opened engine. Probe letters separately
    # so Latin, Greek and Cyrillic runs don't affect symbol selection.
    # Likewise, probing compatibility jamo before fullwidth punctuation
    # would make Apple SD Gothic Neo displace PingFang for e.g. U+FF08.
    choices = dict(probe(mscore, primary, SYMBOLS, ('So', 'Sm', 'Ps', 'Pe')))
    # Songti and Kaiti encode the midline ellipsis as U+2026 in PDF.
    # Only U+22EF was in this probe. Leave U+2026 for PUNCTUATION:
    # Campania borrows its baseline ellipsis from Times, not Songti.
    for row in choices.values():
        if 0x2026 in row:
            assert 0x22ef not in row
            row[0x22ef] = row.pop(0x2026)
    # A broad symbol probe can reuse STIX for a circled letter instead
    # of opening Hiragino. Leave out-of-block ToUnicode destinations
    # (e.g. U+2117 for Lucida Grande's circled P) to recover_aliases.
    def enclosed(letter=None):
        blocks = ENCLOSED if letter is None else [[letter], *ENCLOSED]
        categories = ('No', 'So', 'Lo')
        if letter and unicodedata.category(chr(letter)) in LETTERS:
            categories += ('Lu', 'Ll')
        for i, row in probe(mscore, primary, blocks, categories):
            yield i, {c: names for c, names in row.items() if any(c in block for block in ENCLOSED)}
    for i, row in enclosed():
        choices[i].update(row)

    def rehearsal(requests, groups, anchor=None):
        sample = groups[0].start
        blocks = [[anchor], [sample]] if anchor else [[sample]]
        for i, row in probe(mscore, requests, blocks, ('Lo', 'So')):
            yield i, {c: row[sample] for group in groups for c in group}

    for groups in (PUNCTUATED, BOXED):
        for i, row in rehearsal(primary, groups):
            choices[i].update(row)
    # Script capitals, double-struck letters, etc. are letters, not
    # symbols. Keep their PDF mappings separate from ordinary K, Å and
    # Ω, which are also the destinations of Kelvin, angstrom and ohm.
    letter_types = (*LETTERS, 'Lo')
    common_letters = [c for c in LETTERLIKE if unicode_script(c) == 'Zyyy' and unicodedata.category(chr(c)) in letter_types]
    for i, row in probe(mscore, primary, (LETTERLIKE,), letter_types):
        choices[i].update((c, names) for c, names in row.items() if c in LETTERLIKE)
    # Keep this probe's aliases separate. FreeSerif has U+27A1 but
    # borrows U+2B95 from Hiragino, whose ToUnicode also says U+27A1.
    extra = dict(probe(mscore, primary, MORE_SIGNS, SIGNS))
    # Keep Hangul and katakana out of the Common probe: otherwise the
    # marks between them inherit a different script's fallback list.
    for group in CJK_LABELS.values():
        for i, row in probe(mscore, primary, [group], ('No', 'So')):
            choices[i].update((c, names) for c, names in row.items() if c in group)
    for block in CJK_COMPAT:
        for i, row in probe(mscore, primary, (block,), ('So',)):
            choices[i].update((c, names) for c, names in row.items() if c in block)
    # Glottal stop U+0294 and the click letters are uncased (Lo).
    for blocks, categories in [(ALPHABETS, (*LETTERS, 'Lo')), (MODIFIERS, ('Lm', 'Sk')),
                               (PHONETIC, (*LETTERS, 'Lo', 'Lm', 'Sk')),
                               (PUNCTUATION, SIGNS), (DIACRITICS, ('Mn',)), (PHONETIC_MARKS, ('Mn',)),
                               (SYMBOL_MARKS, ('Mn', 'Me')),
                               # Number Forms: most are neither symbols nor letters.
                               ((range(0x2150, 0x2190),), ('No', 'Nl', 'Lu', 'Ll')),
                               (ARMENIAN, (*SIGNS, *LETTERS)), (GEORGIAN, (*SIGNS, *LETTERS)),
                               (ETHIOPIC, (*SIGNS, 'Lo', 'Mn')), (HEBREW, (*SIGNS, 'Lo', 'Mn')),
                               (LATIN_FORMS, LETTERS), (HEBREW_FORMS, (*SIGNS, 'Lo', 'Mn')),
                               (ARABIC, (*SIGNS, 'Lo', 'Mn', 'Nd')), (ARABIC_FORMS, (*SIGNS, 'Lo')),
                               ((KANA, WIDTH_FORMS), (*LETTERS, *SIGNS, 'Lo', 'Nd', 'Mn')), ((COMPAT_JAMO,), ('Lo',))]:
        requests = primary
        if blocks in (LATIN_FORMS, HEBREW_FORMS, ARABIC_FORMS):
            # Bravura Text maps the entire presentation-form blocks to
            # blank glyphs, so there is no PDF ink to probe. It is also
            # Leland Text's direct substitution (EngravingModule).
            blank = {a for a, b in substitutions.items() if paths[b][0] == 'Bravura Text'}
            requests = {i: v for i, v in primary.items() if v[0] != 'Bravura Text' and i // 4 not in blank}
        for i, row in probe(mscore, requests, blocks, categories):
            # Keep destinations outside the input block for recover_aliases:
            # Hiragino's figure dash, for example, comes back as ASCII '-'.
            for code, names in row.items():
                choices[i].setdefault(code, names)
    # A face covering all modern syllables may lack archaic jamo.
    # In code order the last L and V aren't modern, so the probe
    # cannot accidentally compose a syllable across the boundaries.
    for i, row in probe(mscore, primary, (CONJOINING_JAMO,), ('Lo',)):
        choices[i].update((c, names) for c, names in row.items() if c in CONJOINING_JAMO)
    # Hangul tone marks are spacing marks (Mc). In a Hangul item the
    # shaper also inserts a dotted circle in the same engine. Its PDF
    # destination must not replace the cascade for an explicit U+25CC.
    for i, row in probe(mscore, primary, (HANGUL_TONES,), ('Mc',)):
        choices[i].update((c, names) for c, names in row.items() if c in HANGUL_TONES)
    # Georgian paragraph separator is Common. On its own Times uses
    # regular Helvetica, but inside Georgian text it uses the item face.
    for i, row in probe(mscore, primary, [[0x10fb]], ('Po',)):
        choices[i].update(row)
    # Palatino supplies the fraction slash but borrows the division
    # slash from Times. ToUnicode calls both U+2044, so probing both
    # blocks together (or keeping the first destination) loses U+2215.
    for i, row in probe(mscore, primary, [[0x2215]], ('Sm',)):
        if 0x2215 not in row and 0x2044 in row:
            choices[i][0x2215] = row[0x2044]
    # Qt asks for the fallback list of the resolved script, not that
    # of the Common scalar. Probe music signs and spaces separately so
    # opening the first fallback engine can't bias the other group.
    script_items = {}
    for script, letter in [('ARABIC', 0x628), ('HEBREW', 0x5d0), ('HANGUL', 0xac00), ('HAN', 0x4e2d),
                           ('LATIN', ord('A')), ('COMMON', ord('1')), ('CYRILLIC', ord('Ж')), ('GREEK', ord('π')),
                           ('ARMENIAN', 0x531), ('GEORGIAN', 0x10d0), ('ETHIOPIC', 0x1200)]:
        rows = defaultdict(dict)
        # Western music signs agree with Common, but even the thin spaces
        # can share an engine with adjacent Greek and Cyrillic letters.
        # Keep U+3000 on the metric-only path for these scripts: no need
        # to open a CJK collection just to draw an empty glyph.
        western = script in ('LATIN', 'COMMON', 'CYRILLIC', 'GREEK')
        for group in ((SPACES[:-1],) if western else (MUSIC_SIGNS, SPACES)):
            for i, row in probe(mscore, primary, [[letter], group], (*SIGNS, unicodedata.category(chr(letter)), 'Zs')):
                rows[i].update((c, names) for c, names in row.items() if c in group)
        if script in ('ARABIC', 'HEBREW', 'HANGUL', 'GREEK', 'CYRILLIC', 'ARMENIAN', 'GEORGIAN', 'ETHIOPIC'):
            # A Common circled string number can use STIX or the
            # Korean engine instead, depending on the item's script.
            for i, row in enclosed(letter):
                rows[i].update(row)
            # ㈠ in a Korean heading uses Arial Unicode MS, while ㈱
            # can stay in Gothic Neo. Neither uses the isolated Han face.
            labels = CJK_LABELS['Zyyy']
            for i, row in probe(mscore, primary, [[letter], labels], (unicodedata.category(chr(letter)), 'No', 'So')):
                rows[i].update((c, names) for c, names in row.items() if c in labels)
            for i, row in probe(mscore, primary, [[letter], SQUARE_UNITS], (unicodedata.category(chr(letter)), 'So')):
                rows[i].update((c, names) for c, names in row.items() if c in SQUARE_UNITS)
        if script in ('GEORGIAN', 'ETHIOPIC'):
            # Arrows can stay in the item's fallback engine instead
            # of using the standalone sign (e.g. ሀ↗ in Bravura Text).
            for group in (ARROWS, LETTERLIKE):
                for i, row in probe(mscore, primary, [[letter], group], (unicodedata.category(chr(letter)), *SIGNS)):
                    rows[i].update((c, names) for c, names in row.items() if c in group)
        if script in ('ARMENIAN', 'GEORGIAN', 'ETHIOPIC'):
            for i, row in probe(mscore, primary, [[letter], *NUMBER_SIGNS], (unicodedata.category(chr(letter)), *SIGNS)):
                # Palatino and its borrowed Times division slash both
                # emit U+2044. Keep the independent choice above.
                rows[i].update((c, names) for c, names in row.items() if len(names) == 1 and any(c in block for block in NUMBER_SIGNS))
        if script in ('ARABIC', 'HEBREW', 'HANGUL', 'ARMENIAN', 'GEORGIAN', 'ETHIOPIC'):
            for i, row in probe(mscore, primary, [[letter], common_letters], letter_types):
                rows[i].update((c, names) for c, names in row.items() if c in common_letters)
            # Resolve a number's punctuation in the same script cascade
            # as its digits. Open the digit engine first: it can also
            # provide the slash, decimal separator and time delimiter.
            for i, row in probe(mscore, music, [[letter], DIGITS, *ASCII_SIGNS], (unicodedata.category(chr(letter)), 'Nd', *SIGNS)):
                rows[i].update((c, names) for c, names in row.items() if c in ASCII)
        if script in ('ARABIC', 'HEBREW', 'GREEK', 'CYRILLIC', 'ARMENIAN', 'GEORGIAN', 'ETHIOPIC'):
            # A combining acute in Petaluma Script resolves to Apple
            # Chancery in Latin but to Snell Roundhand after Ω or И.
            for i, row in probe(mscore, primary, DIACRITICS, ('Mn',), chr(letter)):
                rows[i].update((c, names) for c, names in row.items() if c in DIACRITICS[0])
        if script in ('ARABIC', 'HEBREW'):
            for i, row in rehearsal(primary, BOXED, letter):
                rows[i].update(row)
            # The RTL cascade uses Menlo/Lucida in place of Hiragino
            # for text symbols such as a sun or snowman.
            for i, row in probe(mscore, primary, [[letter], WEATHER_SIGNS], ('Lo', 'So')):
                rows[i].update((c, names) for c, names in row.items() if c in WEATHER_SIGNS)
            # Keep U+2215 separate from U+2044: some fonts share one
            # fraction glyph. An RTL division slash can come back as
            # its mirror U+29F5 in fonts that supply the reverse solidus.
            signs = [c for group in NUMBER_SIGNS for c in group if unicode_script(c) == 'Zyyy' and c not in (0x2215, 0x29f5)]
            for i, row in probe(mscore, primary, [[letter], DIGITS, signs], ('Lo', 'Nd', *SIGNS)):
                rows[i].update((c, names) for c, names in row.items() if c in signs)
            for i, row in probe(mscore, primary, [[letter], DIGITS, [0x2215]], ('Lo', 'Nd', 'Sm')):
                for c in (0x2215, 0x29f5, 0x2044):
                    if c in row:
                        rows[i][0x2215] = rows[i][0x29f5] = row[c]
                        break
        if script in ('ARABIC', 'HEBREW', 'GREEK', 'CYRILLIC', 'HANGUL', 'HAN'):
            # A second digit doesn't reset the script. E.g. in 1ࣥ2֑
            # the Hebrew point still uses the Arabic fallback list.
            group = HEBREW_POINTS if script == 'ARABIC' else ARABIC_VOWELS
            for i, row in probe(mscore, primary, (group,), ('Mn',), chr(letter)):
                rows[i].update((c, names) for c, names in row.items() if c in group)
        script_items[script] = rows
    # A bundled face can itself be a fallback (Finale Broadway Text uses
    # MuseJazz Text for ♩). Reuse that face's existing cmap and paths.
    known = {source(key // 4)['name'].getDebugName(6): key // 4 for key in primary if key // 4 not in alias_sources}
    borrowed = set()
    selected = defaultdict(set)
    for group in (choices, extra, *script_items.values()):
        for i, row in group.items():
            for code, names in row.items():
                # Palatino borrows the regular Times alias for missing
                # letters and signs even in synthesized styles.
                if '.TimesFB' in names:
                    names.remove('.TimesFB')
                    names.add('TimesNewRomanPSMT')
                for name in names:
                    if name in known and known[name] != alias_sources.get(i // 4, i // 4) and any(code in block for block in BLOCKS):
                        borrowed.add(name)
                    selected[name].add(code)
                    if code in HANGUL_TONES:
                        selected[name].add(0x25cc)
    # Each dense block chooses a single fallback per primary/style. Probe
    # across the block; Songti and Kaiti only cover the original U+4E00–9FA5.
    dense = {}
    for script, block in DENSE_BLOCKS.items():
        samples = range(block.start, 0x9fa6 if script == 'han' else block.stop, 83)
        dense[script] = defaultdict(list)
        for i, row in probe(mscore, primary, [samples], ('Lo',)):
            name, = {n for c, names in row.items() if c in samples for n in names}
            name = READABLE_HAN.get(name, name)
            dense[script][name].append(i)
            selected[name].update(block)
    # Unlike the main unified block, supplementary Han is sparse. Probe
    # one supplementary scalar per PDF: 𠀾 finds the first face, 𠀡 the
    # Hong Kong fallback where PingFang SC has a hole, and 𠔿 the
    # Japanese fallback. Songti covers the first two but not 𠮷.
    han_chains = defaultdict(list)
    for code in (0x2003e, 0x20021, 0x2053f):
        for i, row in probe(mscore, primary, ([code],), ('Lo',)):
            name, = row[code]
            name = READABLE_HAN.get(name, name)
            if name not in han_chains[i]:
                han_chains[i].append(name)
    supplementary = {name for chain in han_chains.values() for name in chain}
    # The same cascade covers compatibility ideographs. In serif text
    # Songti has 﨑 and Mincho has 神, but neither has the Korean 羅.
    # Probe that last engine separately: PingFang already covers it,
    # and the music text faces can map the whole block to blank glyphs.
    serif = {i: primary[i] for i, chain in han_chains.items() if chain[0].startswith('STSongti-')}
    for i, row in probe(mscore, serif, ([0xf90f],), ('Lo',)):
        name, = row[0xf90f]
        han_chains[i].append(name)
    # A script face can use Kaiti instead of Songti in the BMP only.
    for name, keys in dense['han'].items():
        for i in keys:
            if name != han_chains[i][0]:
                han_chains[i].insert(0, name)
    han_coverage = {name: set() for chain in han_chains.values() for name in chain}
    # A missing family uses the script UI face and its own cascade for
    # Common characters. Start each probe with a strong letter; requesting
    # .AppleSystemUIFont by name instead keeps punctuation on SFNS.
    # Keep four contiguous style keys per script cascade. Non-text
    # engraving faces never enter this table, so their slots are free.
    occupied = {key // 4 for key in primary}
    engraving = {i for i, (name, *_) in enumerate(paths) if (name + ' Text', False, False) in styles}
    script_bases = (i * 4 for i in range(64) if i not in occupied and (i in engraving or i >= len(paths)))
    script_faces = set()
    script_keys = defaultdict(lambda: defaultdict(list))
    common = [c for block in BLOCKS if block not in MORE_SIGNS for c in block
              if unicode_script(c) == 'Zyyy' and unicodedata.category(chr(c)) in (*SIGNS, 'Zs')]
    # Many assigned operators have no coverage on this system. Limit
    # the UI probe to signs with a destination in the primary cascades.
    available = set().union(*extra.values())
    additional = [c for block in MORE_SIGNS for c in block if c in available and unicode_script(c) == 'Zyyy']
    ascii_choices = {}
    # The Times alias also resolves a new primary for CJK, Armenian and Georgian
    # items: even ASCII and signs in .TimesFB use the script cascade.
    for script, letter, ui in [('HANGUL', 0xac00, KOREAN_UI), ('HEBREW', 0x5d0, HEBREW_UI),
                               ('HANGUL', 0xac00, None), ('HAN', 0x4e2d, None), ('ARABIC', 0x628, ARABIC_UI),
                               ('ARMENIAN', 0x531, ARMENIAN_UI), ('ARMENIAN', 0x531, None),
                               ('GEORGIAN', 0x10d0, GEORGIAN_UI), ('GEORGIAN', 0x10d0, None)]:
        if ui:
            keys = dense['hangul'][ui] if ui == KOREAN_UI else [i for i in primary if ui in choices[i][letter]]
            requests = {i: ('Missing UI Probe', *primary[i][1:]) for i in keys}
        else:
            requests = {i: v for i, v in primary.items() if i // 4 in alias_sources}
        base = next(script_bases, None)
        assert base is not None, 'out of u8 script cascade keys'
        anchor_type = unicodedata.category(chr(letter))
        sign_types = (*SIGNS, anchor_type, 'Zs')
        for group, signs, categories in ((choices, common, sign_types), (extra, additional, sign_types),
                                         (choices, common_letters, letter_types)):
            requested = set(signs)
            for i, row in probe(mscore, requests, [[letter], signs], categories):
                key = base + i % 4
                engine, = row[letter]
                assert not ui or engine == ui
                if signs is common:
                    assert key not in group
                    script_faces.add(engine)
                    script_keys[script][engine, base].append(i)
                mapped = {c: names for c, names in row.items() if c in requested and engine not in names}
                group.setdefault(key, defaultdict(set)).update(mapped)
                for code, names in mapped.items():
                    for name in names:
                        selected[name].add(code)
        if ui in (HEBREW_UI, ARABIC_UI, KOREAN_UI):
            for groups in (PUNCTUATED, BOXED):
                for i, row in rehearsal(requests, groups, letter):
                    choices[base + i % 4].update(row)
                    for c, names in row.items():
                        for name in names:
                            selected[name].add(c)
        if ui in (HEBREW_UI, ARABIC_UI) or script in ('ARMENIAN', 'GEORGIAN'):
            # Inherited accents aren't in the Common probe. An explicit
            # SFNS request covers them, but a missing family starts in
            # the script UI font and falls back to Menlo or Lucida.
            for i, row in probe(mscore, requests, DIACRITICS, ('Mn',), chr(letter)):
                key = base + i % 4
                for c, names in row.items():
                    if c in DIACRITICS[0]:
                        if ui not in names:
                            choices[key][c] = names
                        for name in names:
                            selected[name].add(c)
            # Unlike Gothic Neo, these faces need a second engine for
            # digits and some ASCII punctuation (e.g. comma).
            for i, row in probe(mscore, requests, [[letter], ASCII], (*SIGNS, anchor_type, 'Nd')):
                key = base + i % 4
                ascii_choices[key] = {}
                for c, names in row.items():
                    if c in ASCII and ui not in names:
                        name, = names
                        ascii_choices[key][c] = name
                        selected[name].add(c)
        if ui == ARABIC_UI:
            # An explicit SFNS request and a missing family both start
            # with SF Arabic, but only the latter falls back to Geeza Pro
            # for gaps in that cmap. Probe the resolved UI item directly.
            for blocks in (ARABIC, ARABIC_FORMS):
                for i, row in probe(mscore, requests, blocks, (*SIGNS, 'Lo', 'Mn', 'Nd')):
                    for c, names in row.items():
                        if any(c in block for block in blocks) and ui not in names:
                            choices[base + i % 4][c] = names
                            for name in names:
                                selected[name].add(c)
    # MusicSymbolText families without a Latin alphabet still get ASCII
    # in old ScoreText labels. Probe separately: e.g. the '-' destination
    # from a figure dash above must not affect the literal ASCII hyphen.
    for i, row in probe(mscore, music, [ASCII], (*LETTERS, *SIGNS, 'Nd')):
        cmap = text_cmap(source(i // 4))
        ascii_choices[i] = {}
        for code in ASCII:
            if code in cmap or code not in row:
                continue
            name, = row[code]
            ascii_choices[i][code] = name
            selected[name].add(code)
            if name in known:
                borrowed.add(name)

    def aliases(font, name):
        recover_aliases(choices, font, name, selected[name])
        recover_aliases(extra, font, name, selected[name], MORE_SIGNS)

    index = {name: known[name] for name in sorted(borrowed)}
    for name, i in index.items():
        if paths[i][3].name == 'Helvetica.ttc':
            aliases(source(i), name)
    for file, blocks in fallbacks.items():
        font = TTFont(file)
        name = font['name'].getDebugName(6)
        aliases(font, name)
        index[name] = len(paths)
        members[len(paths)] = (0, selected[name] | {c for a, b in blocks for c in range(a, b + 1)})
        paths.append((font['name'].getBestFamilyName(), '', '', file))
    instances = {}
    songti_ink = {}
    han_only = han_coverage.keys() - selected.keys()
    for file, member, font in system_faces(Path('/System/Library/Fonts')):
        name = font['name'].getDebugName(6)
        # CoreText names the internal UI faces after the script. Their
        # CFF and units-per-em differ from the public collection members.
        name = UI_NAMES.get(name, name)
        if name in han_coverage:
            blocks = SPARSE_HAN if name in supplementary else SPARSE_HAN[:-1]
            han_coverage[name].update(c for c in font.getBestCmap() if any(c in block for block in blocks))
        if name in legacy and name.startswith('STSongti-SC-'):
            # Only the bold member draws U+E72D–E733. Leave empty
            # glyphs to spacing_index and exclude the Fxxx ligatures.
            songti_ink[name] = {c for c, g in font.getBestCmap().items()
                                if 0xe000 <= c < 0xf000 and font['glyf'][g].numberOfContours}
        if name in script_faces:
            # The script font also shapes Common characters in its
            # item, including spaces, digits and music symbols.
            selected[name].update(c for c in font.getBestCmap() if unicode_script(c) == 'Zyyy'
                                  and unicodedata.category(chr(c)) not in ('Cc', 'Cf'))
        if name not in selected and name not in han_only:
            continue
        if file.name == 'HelveticaNeue.ttc':
            # HarfBuzz substitutes the space glyph for covered controls
            # within a run of fallback accents, in every style.
            selected[name].add(32)
        if name in (HEBREW_UI, ARABIC_UI) or font['name'].getBestFamilyName() in ('Lucida Grande', 'Geeza Pro'):
            # Retain actual control coverage for the RTL cascade, and
            # the space HarfBuzz substitutes after joining and kerning.
            selected[name].update((32, 0x34f, 0x200b, 0x200c, 0x200d, 0x2060, 0xfeff))
        if name == ARABIC_UI:
            # Many isolated and presentation forms substitute unencoded
            # alternates. In an Arabic item the UI cmap has first choice,
            # including when GSUB leaves no nominal ToUnicode destination.
            codes = {c for c in font.getBestCmap() if unicode_script(c) == 'Arab' or c in ARABIC[0]}
            selected[name].update(codes)
            for (engine, _), keys in script_keys['ARABIC'].items():
                if engine == name:
                    for key in keys:
                        for c in codes:
                            choices[key][c] = {name}
        if font['name'].getBestFamilyName() == 'Geeza Pro':
            # Even in isolation, bold jeem, hah and qaf use unencoded
            # variants. Their neighbours identify the script engine.
            _, final = geeza_chain(font)
            for c, g in font.getBestCmap().items():
                if any(c in r for r in ARABIC) and final.get(g, g) != g:
                    for row in choices.values():
                        if c not in row and name in row.get(0x628, ()):
                            row[c].add(name)
                            selected[name].add(c)
        if 0x5d0 in selected[name]:
            # Hebrew presentation forms used by ccmp and the legacy
            # Unicode composition fallback in fonts without Hebrew GPOS.
            selected[name].update(range(0xfb1d, 0xfb50))
        aliases(font, name)
        index[name] = len(paths)
        members[len(paths)] = (member, selected[name])
        # STKaiti's bold member advertises macStyle=0 and weight 400;
        # CoreText still recognizes the named style as a real bold face.
        bold = (font['head'].macStyle & 1 or ('OS/2' in font and font['OS/2'].usWeightClass >= 600)
                or font['name'].getBestSubFamilyName() in ('Bold', 'Bold Italic'))
        italic = font['head'].macStyle & 2
        paths.append((font['name'].getBestFamilyName(), 'true' if bold else '', 'true' if italic else '', file))
        # Kefa III's bold face is a named instance, not another file.
        # Register only instances actually selected by the cascade.
        if file.name == 'KefaIII.ttf':
            for instance in font['fvar'].instances:
                ps = font['name'].getDebugName(instance.postscriptNameID)
                if ps and ps in selected and ps not in index:
                    assert font['name'].getDebugName(instance.subfamilyNameID) == 'Bold', ps
                    index[ps] = len(paths)
                    instances[len(paths)] = index[name]
                    selected[name].update(selected[ps])
                    members[len(paths)] = members[index[name]]
                    paths.append((font['name'].getBestFamilyName(), 'true', '', file))
    # Only keep rows reachable through a supported chain. In particular
    # most of PingFang HK duplicates the preceding SC coverage.
    han_rows = defaultdict(list)
    for i, chain in han_chains.items():
        if all(name in index for name in chain):
            han_rows[tuple(chain)].append(i)
    for chain in han_rows:
        covered = set()
        for name in chain:
            selected[name].update(han_coverage[name] - covered)
            covered.update(han_coverage[name])
    # Intersect these codes with each engine's actual cmap in text_tables.
    # Hiragino's aliases need not have their own PDF destinations.
    legacy_codes = set.union(*songti_ink.values())
    for name in legacy:
        selected[name].update(songti_ink.get(name, legacy_codes))
    # Italic UI text uses SFNS Regular's text optical master for missing
    # signs, even in bold italic. Keep it distinct from the display master.
    optical = len(paths)
    base = known['.SFNS-Regular']
    assert '.AppleSystemFallback-Regular' in selected
    index['.AppleSystemFallback-Regular'] = optical
    paths.append(paths[base])
    # Only a subset of outline faces participate in the cascade. Give
    # them dense, printable ASCII slots independent of the face ids.
    bias = ord('#')
    slots = {name: chr(bias + i) for i, name in enumerate(sorted(index.keys() - han_only), 1)}
    assert max(slots.values()) <= '~'
    engines = ''.join(pack(i, 2) for i in [0, *(index[name] + 1 for name in slots)])
    symbol_blocks = (*BLOCKS, *PUNCTUATED, *BOXED)
    rows = defaultdict(list)
    for i, options in choices.items():
        options.update((c, names) for c, names in extra[i].items() if any(c in block for block in MORE_SIGNS))
        # A fallback alias can have the same PDF destination as a
        # primary glyph (SFNS Italic U+2219). The primary cmap wins
        # before fallback lookup, so there is no engine to select there.
        ambiguous = [c for c, names in options.items() if len(names) > 1]
        if ambiguous:
            cmap = text_cmap(source(alias_sources.get(i // 4, i // 4)))
            for c in ambiguous:
                assert c in cmap, (i, c, options[c])
                del options[c]
        choices_for_face = {c: name for c, (name,) in options.items()}
        # Printable ASCII: one byte per symbol. A zero means primary
        # coverage or an engine whose outlines we don't support yet.
        row = ''.join(slots.get(choices_for_face.get(c), chr(bias)) for block in symbol_blocks for c in block)
        rows[row].append(i)
    lines = [f'priv const UI_KOREAN: u16 = {index[KOREAN_UI]}',
             f'priv const UI_HEBREW: u16 = {index[HEBREW_UI]}',
             f'priv const UI_ARABIC: u16 = {index[ARABIC_UI]}',
             f'priv const UI_ARMENIAN: u16 = {index[ARMENIAN_UI]}',
             'priv fn script_face(script: u8, primary: u8) -> (u16, u8) {', '    match script {']
    for script, groups in script_keys.items():
        lines.append(f'        SCRIPT_{script} => match primary {{')
        for (name, start), keys in groups.items():
            lines.append('            ' + ' | '.join(map(str, keys)) + f' => ({index[name]}, {start} + (primary & 3)),')
        lines += ['            _ => (0, 0)', '        },']
    lines += ['        _ => (0, 0)', '    }', '}',
             f'priv const FIRST_SYMBOL: u32 = {hex(BLOCKS[0].start)}',
             'priv fn cascade_engine(slot: u8) -> u16 {',
             f'    unpack(r"{engines}", (slot - {bias}).to_u64() * 2, 2).to_u16()', '}',
             'priv fn symbol_engine(primary: u8, code: u32) -> u16 {']
    offset = 0
    for block in symbol_blocks:
        prefix = 'let pos = ' if offset == 0 else 'else '
        lines.append(f'    {prefix}if code >= {hex(block.start)} && code < {hex(block.stop)} {{ code - {hex(block.start-offset)} }}')
        offset += len(block)
    lines += ['    else { return 0 }', '    let row = match primary {']
    for row, keys in rows.items():
        lines.append('        ' + ' | '.join(map(str, keys)) + f' => r"{row}",')
    lines += ['        _ => return 0', '    }', '    cascade_engine(row.byte(pos.to_u64()))', '}']
    accents = ' || '.join(f'(code >= {hex(r.start)} && code < {hex(r.stop)})' for r in (*DIACRITICS, *PHONETIC_MARKS))
    lines += ['priv fn western_accent(code: u32) -> bool {', f'    {accents}', '}']
    lines.append('priv fn item_symbol(code: u32) -> u64 {')
    # Resolve explicit script overrides first, then CoreText's ASCII
    # aliases (e.g. MODIFIER LETTER COLON). Keep the original bidi class.
    for scalar in ('code', 'ascii'):
        if scalar == 'ascii':
            lines.append('    let ascii = if code < 128 { code } else { coretext_alias(code) }')
        for group in ITEM_GROUPS:
            if group == SPACES:
                group = SPACE_WIDTHS
            if (group in ASCII_SIGNS) != (scalar == 'ascii'):
                continue
            lo = hex(group.start)
            lines.append(f'    if {scalar} >= {lo} && {scalar} < {hex(group.stop)} {{ return ({scalar} - {lo}).to_u64() + {ITEM_SYMBOLS.index(group.start)} }}')
    lines.append('    match code {')
    for c in SPACES[len(SPACE_WIDTHS):]:
        lines.append(f'        {hex(c)} => {ITEM_SYMBOLS.index(c)},')
    lines += ['        _ => std.u64.MAX', '    }', '}',
              'priv fn item_engine(script: u8, primary: u8, slot: u64) -> u16 {',
              '    let row = match script {']
    cascades = defaultdict(list)
    for script, items in script_items.items():
        rows = defaultdict(list)
        for i, item in items.items():
            overrides = {c: slots[name] for c, (name,) in item.items()
                         if name in slots and (c in SPACES or name not in choices[i].get(c, ()))}
            if overrides:
                rows[''.join(overrides.get(c, chr(bias)) for c in ITEM_SYMBOLS)].append(i)
        cascades[tuple((row, tuple(keys)) for row, keys in rows.items())].append('SCRIPT_' + script)
    for table, scripts in cascades.items():
        lines.append('        ' + ' | '.join(scripts) + ' => match primary {')
        for row, keys in table:
            lines.append('            ' + ' | '.join(map(str, keys)) + f' => r"{row}",')
        lines += ['            _ => return 0', '        },']
    lines += ['        _ => return 0', '    }', '    cascade_engine(row.byte(slot))', '}']
    ascii_rows = defaultdict(list)
    for i, options in ascii_choices.items():
        row = ''.join(slots.get(options.get(c), chr(bias)) for c in ASCII)
        ascii_rows[row].append(i)
    keys = ' | '.join(str(key) for key in sorted({i // 4 for i in music}))
    keys += f' | {ENGRAVED_UI} | {ENGRAVED_SANS}'
    assert max(i // 4 for i in {*choices, *ascii_choices}) < ENGRAVED_UI
    lines += [f'priv fn music_ascii(index: u8) -> bool {{ match index {{ {keys} => true, _ => false }} }}',
              'priv fn ascii_fallback(primary: u8, code: u32) -> (u16, u16) {',
              f'    if code < {ASCII.start} || code >= {ASCII.stop} {{ return (0, 0) }}',
              '    let row = match primary {']
    for row, keys in ascii_rows.items():
        lines.append('        ' + ' | '.join(map(str, keys)) + f' => r"{row}",')
    lines += ['        _ => return (0, 0)', '    }',
              f'    let engine = cascade_engine(row.byte((code - {ASCII.start}).to_u64()))',
              '    if engine == 0 { return (0, 0) }', '    outline_row(engine - 1, code)', '}']
    for script, families in {**dense, 'legacy_cjk': legacy}.items():
        lines += [f'priv fn {script}_engine(primary: u8) -> u16 {{', '    match primary {']
        for name, keys in families.items():
            if name in index:
                lines.append('        ' + ' | '.join(map(str, keys)) + f' => {index[name]},')
        lines += ['        _ => 0', '    }', '}']
    sparse = ' || '.join(f'(code >= {hex(r.start)} && code < {hex(r.stop)})' for r in SPARSE_HAN)
    lines += [f'priv fn sparse_han(code: u32) -> bool {{ {sparse} }}',
              'priv fn han_fallback(primary: u8, code: u32) -> (u16, u16) {', '    match primary {']
    for chain, keys in han_rows.items():
        lines.append('        ' + ' | '.join(map(str, keys)) + ' => {')
        for name in chain[:-1]:
            lines += [f'            let row = outline_row({index[name]}, code)', '            if row.0 != 0 { return row }']
        lines += [f'            outline_row({index[chain[-1]]}, code)', '        },']
    lines += ['        _ => (0, 0)', '    }', '}']
    lines += [f'priv const FIRST_LEGACY_CJK: u32 = {hex(min(legacy_codes))}',
              f'priv const LAST_LEGACY_CJK: u32 = {hex(max(legacy_codes))}']
    # Application fonts registered directly in PySide use its private
    # UI cascade rather than Studio's. For the text-presentation probes
    # use a system family from the same Studio CJK cascade instead.
    presentations = {}
    for han, keys in dense['han'].items():
        installed = [i for i in keys if primary[i][3].is_relative_to('/System')]
        # Wingdings has its own VS15 choices, but a Windows symbol cmap
        # cannot stand in for a bundled Unicode face in the same cascade.
        representatives = [i for i in installed if source(alias_sources.get(i // 4, i // 4)).getBestCmap()]
        for i in keys:
            source_key = i if i in installed else next((k for k in representatives if k % 4 == i % 4), representatives[0])
            _, bold, italic, _ = primary[i]
            presentations[i] = primary[source_key][0], bool(bold), bool(italic), index.get(han)
    instances[optical] = base
    primaries = sorted(index[name] for name in script_faces)
    return lines, sorted(index.values()), optical, instances, alias_sources, presentations, songti, primaries
