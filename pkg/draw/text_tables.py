# SPDX-License-Identifier: GPL-3.0-only
"""Compile immutable Qt design metrics, kern pairs and standard ligatures.
Called by generate_smufl.py; fonts from EngravingModule, the app and macOS.
"""
from collections import defaultdict
from io import BytesIO
from itertools import groupby
from pathlib import Path
import re
import struct
import subprocess
import unicodedata
from fontTools.unicodedata import Scripts, mirrored, script, script_horizontal_direction
from fontTools.pens.recordingPen import RecordingPen
from fontTools.ttLib import TTCollection, TTFont, newTable
from PySide6.QtCore import QBuffer, QIODevice
from PySide6.QtGui import QFont, QFontDatabase, QImage, QRawFont, QTextLayout
from symbol_cascade import (ARABIC, ARABIC_EXTENDED_A, ARABIC_UI, ASSETS, DENSE_BLOCKS, HEBREW_UI, KOREAN_UI,
                            UI_NAMES, cascade, geeza_chain, is_text_face)


def lookups(font, table, features, scripts=None):
    if table not in font:
        return
    top = font[table].table
    if not top.FeatureList or not top.LookupList:
        return
    indices = set()
    for script in top.ScriptList.ScriptRecord:
        if scripts and script.ScriptTag not in scripts:
            continue
        lang = script.Script.DefaultLangSys
        if not lang:
            continue
        for i in lang.FeatureIndex:
            item = top.FeatureList.FeatureRecord[i]
            if item.FeatureTag in features:
                indices.update(item.Feature.LookupListIndex)
    for i in sorted(indices):
        yield top.LookupList.Lookup[i]


def subtables(font, table, feature):
    for lookup in lookups(font, table, {feature}):
        for sub in lookup.SubTable:
            yield getattr(sub, 'ExtSubTable', sub)


def kern_pairs(font):
    pairs = {}
    consume = set()
    active = list(lookups(font, 'GPOS', {'kern'}))
    for lookup in active:
        consume.update(collect_pairs(lookup.SubTable, pairs))
    # HarfBuzz falls back to horizontal TrueType kerning without a
    # GPOS kern feature. Times New Roman uses it for the upright styles
    # only; the italic faces have both tables and must not kern twice.
    legacy = not pairs and 'kern' in font
    if legacy:
        for table in font['kern'].kernTables:
            # Apple v1 uses a vertical bit, Microsoft v0 a horizontal
            # bit. Neither cross-stream nor variation pairs belong here.
            if table.format == 0 and table.coverage == (0 if table.apple else 1):
                for pair, value in table.kernTable.items():
                    pairs[pair] = pairs.get(pair, 0) + value
    gid = font.getGlyphID
    # In mixed-feature faces (FreeSerif) the Latin lookup treats
    # marks as ordinary inputs; the RTL shapers handle their own pairs.
    skip_marks = legacy or all(lookup.LookupFlag & 8 for lookup in active)
    return sorted((gid(a), gid(b), k) for (a, b), k in pairs.items() if k), consume, skip_marks, legacy


def collect_pairs(tables, pairs):
    # Within one lookup, HarfBuzz stops on the first matching subtable.
    # Format 2 matches *every* right glyph (including class zero), even
    # when the adjustment is zero. FreeSerif Cyrillic has overlapping rows.
    covered = set()
    consume = set()
    for table in tables:
        sub = getattr(table, 'ExtSubTable', table)
        if not hasattr(sub, 'ValueFormat1'):
            continue
        # FreeSerif Arabic adjusts the second advance, not the first.
        second = bool(sub.ValueFormat2 & 4)
        if second:
            assert sub.Format == 2 and not sub.ValueFormat1
        elif not sub.ValueFormat1 & 4:
            continue
        if sub.Format == 1:
            for left, row in zip(sub.Coverage.glyphs, sub.PairSet):
                if left not in covered:
                    for pair in row.PairValueRecord:
                        pairs.setdefault((left, pair.SecondGlyph), pair.Value1.XAdvance)
        elif sub.Format == 2:
            classes = defaultdict(list)
            for right, index in sub.ClassDef2.classDefs.items():
                classes[index].append(right)
            for left in sub.Coverage.glyphs:
                if left in covered:
                    continue
                covered.add(left)
                # ValueFormat2 consumes the second glyph even when its
                # class has zero adjustment (FreeSerif Arabic).
                if second:
                    consume.add(left)
                row = sub.Class1Record[sub.ClassDef1.classDefs.get(left, 0)]
                for i, cell in enumerate(row.Class2Record):
                    value = cell.Value2 if second else cell.Value1
                    if value.XAdvance:
                        for right in classes[i]:
                            pairs.setdefault((left, right), value.XAdvance)
    return consume


def encoded_ligatures(sub, codes):
    for first, options in getattr(sub, 'ligatures', {}).items():
        for lig in options:
            seq = [first, *lig.Component]
            if len(seq) >= 2 and all(name in codes for name in seq):
                yield tuple(codes[name] for name in seq), lig.LigGlyph


def latin_accents(font, cmap):
    # FreeSerif's encoded ccmp pairs still match across default
    # ignorables, even though Unicode recomposition stops at the control.
    # Compile them into the same prefix table as liga, in lookup order.
    codes = {name: code for code, name in cmap.items()}
    pairs = {}
    context = None
    for lookup in lookups(font, 'GSUB', {'ccmp'}, {'latn'}):
        for sub in lookup.SubTable:
            for seq, name in encoded_ligatures(sub, codes):
                if len(seq) == 2 and unicodedata.combining(chr(seq[1])) and name in codes:
                    pairs.setdefault(seq, name)
            if lookup.LookupType != 6 or sub.Format != 3:
                continue
            # Arial, Times New Roman and SFNS remove the dot before
            # upper accents. The first two filter out lower marks by
            # GDEF attachment class; SFNS has no such filter.
            assert context is None and not sub.BacktrackCoverage and not (lookup.LookupFlag & 255)
            inputs, = sub.InputCoverage
            look, = sub.LookAheadCoverage
            action, = sub.SubstLookupRecord
            nested, = font['GSUB'].table.LookupList.Lookup[action.LookupListIndex].SubTable
            assert action.SequenceIndex == 0 and nested.LookupType == 1
            bases = {codes[g]: nested.mapping[g] for g in inputs.glyphs if g in codes}
            marks = {codes[g] for g in look.glyphs if g in codes}
            skip = set()
            if attachment := lookup.LookupFlag >> 8:
                gdef = font['GDEF'].table
                skip = {c for c, g in cmap.items() if gdef.GlyphClassDef.classDefs.get(g) == 3
                        and gdef.MarkAttachClassDef.classDefs.get(g) != attachment}
                assert not skip & marks
            context = bases, marks, skip
    return pairs, context


def latin_ligature_blocks(font, cmap, accents):
    # Each lookup runs over the whole item before the next starts.
    # If an earlier match claims the last input to a later pair or
    # triple, keep just the prefix. Encode this as a longer match
    # rather than making a second pass over all Latin text at runtime.
    active = list(lookups(font, 'GSUB', {'liga'}, {'latn'}))
    if not active or (len(active) < 2 and not accents):
        return
    codes = {name: code for code, name in cmap.items()}
    earlier = defaultdict(list)
    for seq in accents:
        earlier[seq[0]].append(seq)
    for lookup in active:
        seqs = [key for sub in lookup.SubTable for key, _ in encoded_ligatures(getattr(sub, 'ExtSubTable', sub), codes)]
        for seq in seqs:
            for suffix in earlier[seq[-1]]:
                candidate = seq[:-1] + suffix
                # Edwin ffi matches from the start; fffi needs f + ffi.
                if not any(candidate[:len(k)] == k for k in earlier[seq[0]]):
                    assert len(seq) in (2, 3)
                    yield candidate, seq[:-1]
        for seq in seqs:
            earlier[seq[0]].append(seq)


def ligatures(font, cmap, feature='liga'):
    codes = {name: code for code, name in cmap.items()}
    result = {}
    if feature == 'liga' and 'morx' in font:
        # The AAT font can encode ff, ffi, etc. without enabling those
        # substitutions. Ask Qt which compatibility ligatures the default
        # chain actually forms, rather than enabling the whole cmap.
        request = QFont(font['name'].getBestFamilyName())
        request.setBold(bool(font['head'].macStyle & 1))
        request.setItalic(bool(font['head'].macStyle & 2))
        request.setPixelSize(font['head'].unitsPerEm)
        for code, glyph in cmap.items():
            text = chr(code)
            if not unicodedata.name(text, '').startswith('LATIN SMALL LIGATURE '):
                continue
            seq = unicodedata.normalize('NFKD', text)
            if len(seq) < 2:
                continue
            line = QTextLayout(seq, request)
            line.beginLayout()
            line.createLine()
            line.endLayout()
            if [g for run in line.glyphRuns() for g in run.glyphIndexes()] == [font.getGlyphID(glyph)]:
                result[tuple(map(ord, seq))] = glyph
    for sub in subtables(font, 'GSUB', feature):
        for key, glyph in encoded_ligatures(sub, codes):
            result.setdefault(key, glyph)
    return result


def aat_ligature(font, table, parts, actions):
    # Ligature actions pop components in reverse order.
    assert len(parts) == len(actions) and not any(a.Store for a in actions[:-1])
    k = sum(table.LigComponents[font.getGlyphID(part) + action.GlyphIndexDelta]
            for part, action in zip(reversed(parts), actions))
    return table.Ligatures[k]


def arabic_aat(font, cmap, compositions):
    """Specialize Geeza Pro's default morx chain into Arabic joining
    forms and ligatures. Qt walks these tables in logical order. The
    last noncontextual lookup replaces some of the final forms again.
    """
    active, final = geeza_chain(font)
    def alt(g):
        return final.get(g, g)

    forms = defaultdict(dict)
    ligatures = {}
    for sub in active:
        assert sub.ProcessingOrder == 'ReversedLayoutOrder'
        if sub.MorphType == 1:
            table = sub.SubStruct.StateTable
            # A joining pair changes the marked left letter to initial
            # and the current one to final. Another join makes the
            # previously final letter medial.
            dual = table.GlyphClasses[cmap[0x628]]
            start = table.States[0].Transitions[dual]
            pair = table.States[start.NewState].Transitions[dual]
            triple = table.States[pair.NewState].Transitions[dual]
            for join, index in enumerate((pair.CurrentIndex, pair.MarkIndex, triple.MarkIndex), 1):
                mappings = table.PerGlyphLookups[index]
                for g in cmap.values():
                    if g in mappings:
                        forms[alt(g)][join] = alt(mappings[g])
        elif sub.MorphType == 2:
            table = sub.SubStruct.StateTable
            # Only component transitions matter for adjacent glyphs.
            # The first table composes alef + hamza etc. before joining.
            target = ligatures if forms else compositions
            def visit(state, parts):
                for g, cls in table.GlyphClasses.items():
                    t = table.States[state].Transitions[cls]
                    if not t.SetComponent or t.DontAdvance:
                        continue
                    seq = (*parts, g)
                    if t.Actions:
                        result = aat_ligature(font, table, seq, t.Actions)
                        target[tuple(map(alt, seq))] = alt(result)
                    elif len(seq) < 3:
                        visit(t.NewState, seq)
            visit(0, ())
    cmap.update({c: alt(g) for c, g in cmap.items()})
    return forms, {}, ligatures


def aat_kern(font, entries, pack):
    """Compile Apple kern format 1. Reindex classes by metric row and
    resolve byte offsets into state indices and stack actions once.
    """
    result = ''
    for sub in font['kern'].kernTables:
        assert sub.format == 1 and sub.data[4] in (0, 64)
        d = sub.data[8:]
        width, classes, states, transitions, values = struct.unpack_from('>5H', d)
        first, count = struct.unpack_from('>2H', d, classes)
        glyphs = d[classes + 4:classes + 4 + count]
        ids = (font.getGlyphID(g) for _, g in entries)
        rows = ''.join(pack(glyphs[i-first] if first <= i < first+count else 1, 1) for i in ids)
        matrix = ''.join(pack(x, 2) for x in d[states:transitions])
        actions = ''
        for at in range(transitions, values, 4):
            nxt, flags = struct.unpack_from('>2H', d, at)
            assert not flags & 0x4000 and (nxt - states) % width == 0
            offset = flags & 0x3fff
            action = 0 if not offset else (offset - values) // 2 + 1
            actions += pack((nxt - states) // width, 1) + pack(flags >> 15, 1) + pack(action, 1)
        # Signed deltas with bit zero marking the last popped value.
        deltas = ''.join(pack(v + 2048, 2) for v, in struct.iter_unpack('>h', d[values:]))
        header = pack(sub.data[4] >> 6, 1) + pack(width, 1) + pack(len(rows), 2) + pack(len(matrix), 2) + pack(len(actions), 2)
        body = header + rows + matrix + actions + deltas
        result += pack(len(body) + 3, 3) + body
    return result


def hebrew_aat(font, cmap, ligatures):
    # Lucida Grande: active morx chains form e.g. dalet + qamats
    # (unencoded), or substitute just a narrow or wide vowel glyph.
    if 'morx' not in font:
        return {}
    marks = {g for c, g in cmap.items() if 0x591 <= c <= 0x5c7 and unicodedata.combining(chr(c))}
    pairs = {}
    for chain in font['morx'].table.MorphChain:
        for sub in chain.MorphSubtable:
            if sub.MorphType not in (1, 2) or not sub.SubFeatureFlags & chain.DefaultFlags:
                continue
            table = sub.SubStruct.StateTable
            for g, cls in table.GlyphClasses.items():
                if g not in cmap.values():
                    continue
                state = table.States[0].Transitions[cls].NewState
                for mark in marks.intersection(table.GlyphClasses):
                    t = table.States[state].Transitions[table.GlyphClasses[mark]]
                    if sub.MorphType == 2:
                        if not t.Actions:
                            continue
                        ligatures[g, mark] = aat_ligature(font, table, (g, mark), t.Actions)
                    elif t.CurrentIndex != 0xffff:
                        alt = table.PerGlyphLookups[t.CurrentIndex].get(mark)
                        if alt:
                            assert font['hmtx'][alt][0] == 0
                            pairs[g, mark] = alt
    return pairs


def chain_rules(sub):
    """GSUB 6. Backtrack arrays start at the glyph immediately to the left."""
    if sub.Format == 3:
        groups = [[c.glyphs for c in seq] for seq in
                  (sub.BacktrackCoverage, sub.InputCoverage, sub.LookAheadCoverage)]
        yield *groups, sub.SubstLookupRecord
    else:
        assert sub.Format == 1
        for first, group in zip(sub.Coverage.glyphs, sub.ChainSubRuleSet):
            for rule in group.ChainSubRule:
                yield ([[g] for g in rule.Backtrack], [[first]] + [[g] for g in rule.Input],
                       [[g] for g in rule.LookAhead], rule.SubstLookupRecord)


def mark_selector(index):
    # Kinds 0..3 are unconditional (base, mark, filtered mark, ligature).
    return 4 + index


def contextual(font, idx, pack, hebrew=False, arabic=False):
    """Compile chained lookups for Roman numerals, beamed tempo text and RTL faces.

    Keep the original lookup order and subtable priority, including ignore
    rules. Specialize each nested lookup on the first glyph at build time.
    """
    all_lookups = font['GSUB'].table.LookupList.Lookup
    result = ''
    def serialize(rules):
        table, data = '', ''
        # All members of a mark class can share the same context tests.
        offsets = {}
        for first, row in sorted(rules.items()):
            block = ''.join(row)
            if block not in offsets:
                offsets[block] = len(data)
                data += block
            table += pack(first, 2) + pack(offsets[block], 3) + pack(len(row), 1)
        return pack(len(table) + len(data) + 5, 3) + pack(len(rules), 2) + table + data

    def add(first, back, inputs, ahead, count, payload):
        groups = back + inputs[1:] + ahead
        header = ''.join(pack(n, 1) for n in (len(back), len(groups), len(inputs), count))
        coverage = ''.join(pack(len(g), 2) + ''.join(pack(i, 2) for i in sorted(idx[x] for x in g)) for g in groups)
        body = header + coverage + payload
        rules[idx[first]].append(pack(len(body) + 2, 2) + body)

    if hebrew:
        # Times New Roman and Arial: the second ccmp lookup ligates a
        # vowel only before a covered glyph. Expand its nested LigatureSubst
        # into exact inputs, retaining the outer lookahead.
        rules = defaultdict(list)
        for lookup in lookups(font, 'GSUB', {'ccmp'}, {'hebr'}):
            if lookup.LookupType != 6:
                continue
            for sub in lookup.SubTable:
                for back, inputs, ahead, records in chain_rules(sub):
                    record, = records
                    child = all_lookups[record.LookupListIndex]
                    assert child.LookupType == 4 and not back and len(inputs) == 2 and record.SequenceIndex == 0
                    nested, = child.SubTable
                    for first in inputs[0]:
                        for lig in nested.ligatures[first]:
                            second, = lig.Component
                            if second in inputs[1]:
                                add(first, back, [[first], [second]], ahead, 1, pack(idx[lig.LigGlyph], 2))
        # GPOS sees the compacted GSUB buffer. Preserve lookup boundaries:
        # an accent may select alternate base anchors and also be shifted
        # by a later SinglePos. HarfBuzz zeroes GDEF mark advances afterward.
        result = serialize(rules)
        for lookup in lookups(font, 'GPOS', {'mark'}, {'hebr'}):
            if lookup.LookupType != 8:
                continue
            rules = defaultdict(list)
            for sub in lookup.SubTable:
                assert sub.Format == 3
                # Omit unencoded variants not reachable from our GSUB rows.
                back, inputs, ahead = [[[g for g in c.glyphs if g in idx] for c in seq] for seq in
                                       (sub.BacktrackCoverage, sub.InputCoverage, sub.LookAheadCoverage)]
                if not all(back + inputs + ahead):
                    continue
                record, = sub.PosLookupRecord
                assert record.SequenceIndex == 0
                nested, = font['GPOS'].table.LookupList.Lookup[record.LookupListIndex].SubTable
                for first in inputs[0]:
                    assert font['GDEF'].table.GlyphClassDef.classDefs[first] == 3
                    if nested.LookupType == 4:
                        # Share the actual anchor classes with mark_tables.
                        assert len(inputs) == 1
                        add(first, back, inputs, ahead, mark_selector(record.LookupListIndex), '')
                        continue
                    i = nested.Coverage.glyphs.index(first)
                    if nested.LookupType == 1:
                        assert len(inputs) == 1 and nested.Format in (1, 2)
                        value = nested.Value if nested.Format == 1 else nested.Value[i]
                        shifts = [value.XPlacement]
                    else:
                        assert nested.LookupType == 2 and nested.Format == 1 and len(inputs) == 2
                        pair, = nested.PairSet[i].PairValueRecord
                        assert inputs[1] == [pair.SecondGlyph]
                        shifts = [pair.Value1.XPlacement, pair.Value2.XPlacement]
                    add(first, back, inputs, ahead, 0, ''.join(pack(x + 2048, 2) for x in shifts))
            result += serialize(rules)
        return result if len(result) > 5 else ''

    for lookup in lookups(font, 'GSUB', {'rlig', 'rclt'} if arabic else {'liga', 'calt'}):
        if arabic:
            # The IgnoreMarks ligatures run on joined letters first.
            # The remaining required ligatures include up to five inputs.
            rules = defaultdict(list)
            if lookup.LookupType == 4:
                if lookup.LookupFlag & 8:
                    continue
                for sub in lookup.SubTable:
                    for first, ligs in sub.ligatures.items():
                        for lig in ligs:
                            add(first, [], [[g] for g in [first, *lig.Component]], [], 1, pack(idx[lig.LigGlyph], 2))
                result += pack(0, 1) + serialize(rules)
                continue
            if lookup.LookupType == 2:
                # Split the dotless base and its dots in one pass. Later
                # chaining tests see the base but skip the inserted dots.
                sub, = lookup.SubTable
                for first, parts in sub.mapping.items():
                    add(first, [], [[first]], [], len(parts), ''.join(pack(idx[g], 2) for g in parts))
                result += pack(3, 1) + serialize(rules)
                continue
            assert lookup.LookupFlag in (1, 9, 17)
            result += pack(lookup.LookupFlag >> 3, 1)
        elif lookup.LookupType == 4:  # direct ligatures are applied by next_glyph
            assert not result
            continue
        assert lookup.LookupType == 6 and (arabic or lookup.LookupFlag == 0)
        rules = defaultdict(list)
        for sub in lookup.SubTable:
            for back, inputs, ahead, records in chain_rules(sub):
                assert len(records) <= 1
                for first in inputs[0]:
                    replacement = [first]
                    if records:
                        record, = records
                        assert record.SequenceIndex == 0
                        child = all_lookups[record.LookupListIndex]
                        nested, = child.SubTable
                        if child.LookupType == 4:
                            lig, = nested.ligatures[first]
                            assert [[g] for g in lig.Component] == inputs[1:]
                            replacement = [lig.LigGlyph]
                        else:
                            assert child.LookupType in (1, 2) and len(inputs) == 1
                            mapped = nested.mapping.get(first, first)
                            replacement = [mapped] if isinstance(mapped, str) else mapped
                    add(first, back, inputs, ahead, len(replacement), ''.join(pack(idx[x], 2) for x in replacement))
        result += serialize(rules)
    if arabic:
        return result
    # GPOS 1/8: accidentals have extra spacing, and stacked two-digit
    # figures reposition their lower glyphs. Pairs already use kern_pairs.
    for lookup in lookups(font, 'GPOS', {'kern'}):
        if lookup.LookupType == 2:
            continue
        rules = defaultdict(list)
        for sub in lookup.SubTable:
            if lookup.LookupType == 1:
                back, inputs, ahead, nested = [], [sub.Coverage.glyphs], [], sub
            else:
                assert lookup.LookupType == 8 and sub.Format == 3
                back, inputs, ahead = [[c.glyphs for c in seq] for seq in
                                       (sub.BacktrackCoverage, sub.InputCoverage, sub.LookAheadCoverage)]
                record, = sub.PosLookupRecord
                assert record.SequenceIndex == 0
                nested, = font['GPOS'].table.LookupList.Lookup[record.LookupListIndex].SubTable
            assert nested.Format == 1 and len(inputs) == 1 and not nested.ValueFormat & ~5
            for first in inputs[0]:
                if first in nested.Coverage.glyphs:
                    payload = ''.join(pack(getattr(nested.Value, k, 0) + 2048, 2) for k in ('XPlacement', 'XAdvance'))
                    add(first, back, inputs, ahead, 0, payload)
        result += serialize(rules)
    return result


def decompositions(cmap):
    """Canonical Unicode pairs. Font coverage is checked again at shape time."""
    for c in cmap:
        parts = unicodedata.decomposition(chr(c)).split()
        if len(parts) == 1 and unicodedata.combining(chr(c)):
            # U+0340/U+0341 canonically map to grave/acute even if the
            # font also encodes the deprecated tone marks separately.
            a = int(parts[0], 16)
            if a in cmap:
                yield c, a, 0
        if len(parts) != 2 or parts[0].startswith('<'):
            continue
        a, b = (int(x, 16) for x in parts)
        if not unicodedata.combining(chr(b)):
            continue
        # Qt 6.10 qharfbuzzng.cpp::_hb_qt_unicode_decompose. If the
        # starter itself expands to a different, non-recomposing starter,
        # Qt hands HarfBuzz that single scalar, not the recursive pair.
        first = ord(unicodedata.normalize('NFC', chr(a) + chr(b))[0])
        if first not in (a, c):
            a, b = first, 0
        if a not in cmap or (b and b not in cmap):
            continue
        yield c, a, b


BIDI_KINDS = ('L', 'R', 'EN', 'AN', 'AL', 'NSM', 'CS', 'ES', 'ET', 'ON', 'OPEN', 'CLOSE',
              'WS', 'B', 'S', 'BN', 'LRE', 'RLE', 'LRO', 'RLO', 'PDF', 'LRI', 'RLI', 'FSI', 'PDI')


MARK_SCRIPTS = ('DFLT', 'latn', 'cyrl', 'grek', 'hebr', 'arab')


def script_runs(codes, pack):
    # QUnicodeTools::initScripts ignores Common/Inherited and never breaks
    # a base from a combining mark. Reset at unassigned ranges too: a
    # .notdef between Latin letters must not inherit Greek from the cmap
    # entry immediately preceding the hole.
    scripts = {}
    last = 0
    result = []
    known = {script(c) for c in codes} - {'Zyyy', 'Zinh', 'Zzzz'}
    for c in sorted(codes.union(Scripts.RANGES)):
        name = script(c)
        ident = scripts.setdefault(name, len(scripts) + 1) if name in known else 0
        assert ident < 128
        if ident and script_horizontal_direction(name) == 'RTL':
            ident |= 128
        if ident and unicodedata.category(chr(c)).startswith('M'):
            ident |= 256
        if ident != last:
            result.append(pack(c, 3) + pack(ident, 2))
            last = ident
    lines = [f'priv const SCRIPT_RUNS: str = r"{"".join(result)}"',
             'priv const SCRIPT_COMMON: u8 = 0',
             f'priv const SCRIPT_LATIN: u8 = {scripts["Latn"]}',
             f'priv const SCRIPT_GREEK: u8 = {scripts["Grek"]}',
             f'priv const SCRIPT_CYRILLIC: u8 = {scripts["Cyrl"]}',
             f'priv const SCRIPT_HANGUL: u8 = {scripts["Hang"]}',
             f'priv const SCRIPT_HAN: u8 = {scripts["Hani"]}',
             f'priv const SCRIPT_HEBREW: u8 = {scripts["Hebr"] | 128}',
             f'priv const SCRIPT_ARABIC: u8 = {scripts["Arab"] | 128}',
             'priv fn mark_script(script: u8) -> u64 {', '    match script & 127 {']
    for i, tag in enumerate(MARK_SCRIPTS[1:], 1):
        lines.append(f'        {scripts[tag.title()]} => {1 << i},')
    return lines + ['        _ => 1', '    }', '}']


def extended_joining():
    # The system Perl UCD predates several Extended-A letters and marks.
    # Ask Qt's shaper for the two joining edges, using a letter whose
    # initial, final and isolated forms all have distinct glyph IDs.
    font = QFont('Arial')
    font.setPixelSize(200)
    def edges(c):
        layout = QTextLayout('ع' + chr(c) + 'ع', font)
        layout.beginLayout()
        layout.createLine()
        layout.endLayout()
        runs = layout.glyphRuns(0, 3, QTextLayout.GlyphRunRetrievalFlag.RetrieveAll)
        glyphs = {}
        for r in runs:
            for pos, gid in zip(r.stringIndexes(), r.glyphIndexes()):
                glyphs.setdefault(pos, gid)
        return glyphs[0], glyphs[2]

    initial, final = edges(ord('ب'))
    isolated, other = edges(ord('ء'))
    assert isolated == other and len({initial, final, isolated}) == 3
    for c in ARABIC_EXTENDED_A:
        if unicodedata.category(chr(c)) == 'Mn':
            yield c, 4
        elif unicodedata.category(chr(c)) == 'Lo':
            left, right = edges(c)
            yield c, int(left == initial) | (int(right == final) << 1)


def bidi_data(codes, pack):
    # Joining_Type isn't exposed by Python unicodedata. Use the system UCD
    # on the CoreText build host. Only emit entries covered by our fonts.
    ranges = subprocess.check_output(['/usr/bin/perl', '-MUnicode::UCD=prop_invmap', '-e',
        'my ($a,$b) = prop_invmap("Joining_Type"); for my $i (0..$#$a) { print "$$a[$i] $$b[$i]\\n"; }'], text=True)
    jt = {int(c): k for c, k in (r.split() for r in ranges.splitlines())}
    extended = dict(extended_joining())
    kind = 'Non_Joining'
    result = []
    for c in sorted(codes | jt.keys() | {0x200c, 0x200d}):
        kind = jt.get(c, kind)
        if c not in codes and c not in (0x200c, 0x200d):
            continue
        # Joining capabilities: preceding, following, or transparent.
        joining = extended.get(c, {'R': 1, 'L': 2, 'D': 3, 'C': 3, 'T': 4}.get(kind, 0))
        direction = unicodedata.bidirectional(chr(c))
        mirror = mirrored(c) or 0
        # QBidiAlgorithm::resolveN0 pairs mirrored open/close punctuation,
        # not arbitrary mirrored operators such as less-than/greater-than.
        if direction == 'ON' and mirror:
            direction = {'Ps': 'OPEN', 'Pe': 'CLOSE'}.get(unicodedata.category(chr(c)), direction)
        bidi = BIDI_KINDS.index(direction if direction in BIDI_KINDS else 'ON')
        if bidi or joining:
            result.append(pack(c, 3) + pack(bidi, 1) + pack(joining, 1) + pack(mirror, 3))
    return ''.join(result)


def rtl_pairs(font, pack, signed):
    """SF Arabic: keep class pair matrices compact and retain both the
    placement and the advance. Explicit pairs override even at zero."""
    def value(v):
        return signed(getattr(v, 'XPlacement', 0), 2, 1) + signed(v.XAdvance, 2, 1)

    data = ''
    for lookup in lookups(font, 'GPOS', {'kern'}, {'arab'}):
        assert lookup.LookupFlag == 8 and lookup.LookupType == 2
        explicit, classes = lookup.SubTable
        assert explicit.Format == 1 and classes.Format == 2
        assert not explicit.ValueFormat2 and not classes.ValueFormat2
        pairs = sorted((font.getGlyphID(a), font.getGlyphID(p.SecondGlyph), value(p.Value1))
                       for a, row in zip(explicit.Coverage.glyphs, explicit.PairSet) for p in row.PairValueRecord)
        data += pack(len(pairs), 2) + pack(classes.Class1Count, 1) + pack(classes.Class2Count, 1)
        data += ''.join(pack(a, 2) + pack(b, 2) + v for a, b, v in pairs)
        left = set(classes.Coverage.glyphs)
        for g in font.getGlyphOrder():
            data += pack(1 + classes.ClassDef1.classDefs.get(g, 0) if g in left else 0, 1)
            data += pack(classes.ClassDef2.classDefs.get(g, 0), 1)
        data += ''.join(value(c.Value1) for row in classes.Class1Record for c in row.Class2Record)
    return data


def item_features(font, cmap, arabic_ui=False):
    forms = defaultdict(dict)
    split, ligs, skipping = {}, {}, {}
    for i, feature in enumerate(['fina', 'init', 'medi'], 1):
        for lookup in lookups(font, 'GSUB', {feature}, {'arab'}):
            for sub in lookup.SubTable:
                for g, alt in sub.mapping.items():
                    forms[g][i] = alt
    # SFNS has Latin ccmp expansions (IJ, LJ, presentation-form fi,
    # Catalan L with middle dot). Include the unencoded components and
    # the later ccmp ligatures, e.g. the expanded J followed by acute.
    def rules(features, scripts):
        for lookup in lookups(font, 'GSUB', features, scripts):
            for table in lookup.SubTable:
                yield getattr(table, 'ExtSubTable', table), bool(lookup.LookupFlag & 8)

    tables = list(rules({'ccmp', 'rlig', 'liga'}, {'hebr', 'arab'}))
    latin = list(rules({'ccmp'}, {'latn'}))
    has_expansions = any(sub.LookupType == 2 for sub, _ in latin)
    if has_expansions:
        assert not tables and not forms  # the two sets have different direction gates
        tables = latin
    for sub, ignore_marks in tables:
        if arabic_ui and not ignore_marks:  # ccmp in pointed_cluster, rlig in contextual
            continue
        if sub.LookupType == 2:
            for g, pair in sub.mapping.items():
                assert len(pair) == 2
                split[g] = pair
        for g, values in getattr(sub, 'ligatures', {}).items():
            for lig in values:
                assert 1 <= len(lig.Component) <= 3
                # Arabic ccmp combines the vowel marks themselves before
                # rlig/liga scan past those marks to join their bases.
                target = skipping if ignore_marks else ligs
                target[g, *lig.Component] = lig.LigGlyph
    first_split = min(c for c, g in cmap.items() if g in split) if has_expansions else None
    return (forms, split, ligs), first_split, skipping


def item_tables(features, idx, pack):
    forms, split, ligs = features
    def table(rows):
        records = sorted(tuple(idx[g] for g in seq) for seq in rows)
        return pack(len(records), 2) + ''.join(pack(i, 3) for row in records for i in row)
    prefix = ''
    if forms is not None:
        prefix = (table((g, *(alts.get(i, g) for i in (1, 2, 3))) for g, alts in forms.items())
                  + table((g, *pair) for g, pair in split.items()))
    return prefix + ''.join(table((*key, g) for key, g in ligs.items() if len(key) == n) for n in (2, 3, 4))


def mark_tables(font, pack, signed):
    """GPOS mark-to-base, mark-to-ligature and mark-to-mark. Preserve lookup order: FreeSerif's
    Cyrillic mark-to-base can override an earlier mark-to-mark attachment.
    Keep shared anchor classes rather than materializing all pairs.
    """
    def anchor(a):
        # GPOS anchors are signed int16, not necessarily within the em.
        # Times New Roman Bold Italic has x=11003 on U+0226.
        return signed(a.XCoordinate, 3, 1) + signed(a.YCoordinate, 3, 1)

    # A Common-only run uses DFLT, not the script of an adjacent text
    # item. In FreeSerif, DFLT enables musical mkmk but latn does not.
    masks = defaultdict(int)
    for i, tag in enumerate(MARK_SCRIPTS):
        for lookup in lookups(font, 'GPOS', {'mark', 'mkmk'}, {tag}):
            masks[id(lookup)] |= 1 << i
    def ordered():
        for lookup in lookups(font, 'GPOS', {'mark', 'mkmk'}, set(MARK_SCRIPTS)):
            if lookup.LookupType != 8:
                yield lookup, masks[id(lookup)], 0
            elif masks[id(lookup)] & (1 << MARK_SCRIPTS.index('hebr')):
                # One conditional MarkBase table per nested lookup, in
                # place of its parent. The selector is set by hebrew_items.
                for i in dict.fromkeys(r.LookupListIndex for s in lookup.SubTable for r in s.PosLookupRecord):
                    child = font['GPOS'].table.LookupList.Lookup[i]
                    if child.LookupType == 4:
                        yield child, masks[id(lookup)], mark_selector(i)

    tables = []
    for lookup, mask, selector in ordered():
        assert lookup.LookupType in (4, 5, 6) and lookup.LookupFlag & 0xff in (0, 1, 7, 16)
        stacked = lookup.LookupType == 6
        filtered = bool(lookup.LookupFlag & 16)
        ligature = lookup.LookupType == 5
        for sub in lookup.SubTable:
            if stacked:
                children = list(zip(sub.Mark1Coverage.glyphs, sub.Mark1Array.MarkRecord))
                parents = list(zip(sub.Mark2Coverage.glyphs, (r.Mark2Anchor for r in sub.Mark2Array.Mark2Record)))
            else:
                children = list(zip(sub.MarkCoverage.glyphs, sub.MarkArray.MarkRecord))
                if ligature:
                    # The default is the last component, including for
                    # an explicit presentation form without GSUB history.
                    parents = []
                    for g, attach in zip(sub.LigatureCoverage.glyphs, sub.LigatureArray.LigatureAttach):
                        assert 1 <= len(attach.ComponentRecord) <= 4
                        for i, record in enumerate(attach.ComponentRecord, 1):
                            part = 0 if i == len(attach.ComponentRecord) else i
                            parents.append(((font.getGlyphID(g) << 2) | part, record.LigatureAnchor))
                else:
                    parents = list(zip(sub.BaseCoverage.glyphs, (r.BaseAnchor for r in sub.BaseArray.BaseRecord)))
            for cls in range(sub.ClassCount):
                marks = [(g, r.MarkAnchor) for g, r in children if r.Class == cls]
                bases = [(g, anchors[cls]) for g, anchors in parents if anchors[cls]]
                if not marks or not bases:
                    continue
                if filtered:
                    # The only extra entry in SF Arabic's parent filter
                    # is an unencoded mark never produced by its GSUB.
                    coverage = font['GDEF'].table.MarkGlyphSetsDef.Coverage[lookup.MarkFilteringSet]
                    assert stacked and {g for g, _ in bases} == set(coverage.glyphs) - {'grafabovear'}
                # Arial and Times New Roman use MarkAttachmentType
                # instead of a filtering set. Their upper and lower
                # Latin parent coverages are the entire GDEF classes.
                by_class = False
                if stacked and lookup.LookupFlag >> 8:
                    classes = font['GDEF'].table.MarkAttachClassDef.classDefs
                    group = {g for g, value in classes.items() if value == lookup.LookupFlag >> 8}
                    by_class = group == {g for g, _ in bases}
                kind = 3 if ligature else 2 if filtered or by_class else int(stacked)
                tables.append(pack(selector or kind, 1) + pack(mask, 1) + pack(len(marks), 2) + pack(len(bases), 2))
                for group in (marks, bases):
                    items = sorted(group) if ligature and group is bases else sorted((font.getGlyphID(g), a) for g, a in group)
                    tables.append(''.join(pack(g, 3) + anchor(a) for g, a in items))
    return ''.join(tables)


def track_interpolation(track):
    """HarfBuzz AAT tracking, in design units at the opening point size."""
    yield f'if points <= {track[0][0]} {{ return {float(track[0][1])} }}'
    for (a, x), (b, y) in zip(track, track[1:]):
        if x != y:
            yield f'if points <= {b} {{ return {float(x)} + (points - {a}) * ({float(y-x)}) / {b-a} }}'
        elif x != track[-1][1]:
            yield f'if points <= {b} {{ return {float(x)} }}'
    yield f'return {float(track[-1][1])}'


def fallback_metrics(pack, western_faces):
    """CoreText substitutes invisible controls too. Capture only the line
    metrics and bearings needed by QFontEngineMulti, never system outlines.
    Probe Edwin's four real faces; for SHY use MuseJazz Text, which lacks it.
    """
    def metrics(raw, glyph):
        raw.setPixelSize(raw.unitsPerEm())
        box = raw.boundingRect(glyph)
        width = raw.advancesForGlyphIndexes([glyph])[0].x()
        return ''.join(pack(int(n), 2) for n in (raw.unitsPerEm(), raw.ascent(), raw.descent(),
                                                  width, box.x(), box.width()))

    groups = defaultdict(list)
    for c in [0xad, 0x34f, 0x61c, *range(0x200b, 0x2010), *range(0x202a, 0x202f),
              *range(0x2060, 0x2070), *range(0xfe00, 0xfe10), 0xfeff]:
        rows = ''
        for style in range(4):
            f = QFont('MuseJazz Text' if c == 0xad else 'Edwin')
            f.setPixelSize(167)
            f.setBold(bool(style & 1))
            f.setItalic(bool(style & 2))
            f.setStyleStrategy(QFont.StyleStrategy.PreferTypoLineMetrics)
            # Prefix the BOM with a letter so Qt won't strip it at string start.
            layout = QTextLayout(('A' if c == 0xfeff else '') + chr(c), f)
            layout.beginLayout()
            layout.createLine()
            layout.endLayout()
            for run in layout.glyphRuns():
                raw = run.rawFont()
                if raw.familyName() == f.family():
                    continue
                glyph, = run.glyphIndexes()
                rows += metrics(raw, glyph)
        assert len(rows) in (0, 48), (c, rows)
        groups[rows].append(c)
    # 0: not a control; 1: always use the primary engine; 2+: metric rows.
    lines = ['priv fn control_index(code: u32) -> u8 {', '    match code {']
    data = ''
    control_rows = {}
    for row, codes in groups.items():
        key = 2 + len(data) // 48 if row else 1
        if row:
            control_rows[key] = codes
        assert key < 16
        lines.append('        ' + ' | '.join(hex(c) for c in codes) + f' => {key},')
        data += row
    lines += ['        _ => 0', '    }', '}']

    # Studio 4.7.8's PDF subsets identify the actual fallback families.
    # Standalone PySide selects the variable system UI face instead.
    def family(name):
        for style in range(4):
            f = QFont(name)
            f.setBold(bool(style & 1))
            f.setItalic(bool(style & 2))
            f.setStyleStrategy(QFont.StyleStrategy.PreferTypoLineMetrics)
            raw = QRawFont.fromFont(f)
            assert raw.familyName() == name
            yield raw

    def blank(faces, code):
        row = ''
        for raw in faces:
            glyph, = raw.glyphIndexesForString(chr(code))
            assert glyph and raw.boundingRect(glyph).isNull()
            row += metrics(raw, glyph)
        return row

    helvetica = list(family('Helvetica'))
    # Studio's Western fallback can cover the invisible glyph in the
    # same run as both neighbours. CoreText also maps U+FEFF, even
    # though it is missing from the file's Unicode cmap.
    shared = []
    for key, codes in control_rows.items():
        supported, = {raw.supportsCharacter(c) for raw in helvetica for c in codes}
        if supported:
            shared.append(key)
    lines += ['priv fn western_fallback(index: u8) -> bool { index is ' + ' | '.join(map(str, western_faces)) + ' }',
              'priv fn western_control(index: u8, control: u8) -> bool {',
              '    western_fallback(index) && (control is ' + ' | '.join(map(str, shared)) + ')', '}']
    groups = defaultdict(list)
    for code in [*range(0x2000, 0x200b), 0x202f, 0x205f]:
        groups[blank(helvetica, code)].append(code)
    first = 2 + len(data) // 48
    lines += [f'priv const FIRST_SPACE: u8 = {first}',
              'priv fn spacing_index(code: u32, face: FaceIndex) -> u8 {', '    match code {']
    # In Petaluma Script the en and em spaces resolve to Hiragino before
    # Helvetica, while the en/em quads still use Helvetica.
    hiragino = list(family('Hiragino Mincho ProN'))
    extra = ''
    for code in (0x2002, 0x2003):
        index = first + len(groups) + 1 + len(extra) // 48
        assert index < 16
        lines.append(f'        {hex(code)} if face.hiragino => {index},')
        extra += blank(hiragino, code)
    for row, codes in groups.items():
        key = 2 + len(data) // 48
        lines.append('        ' + ' | '.join(hex(c) for c in codes) + f' => {key},')
        data += row

    # Songti SC's cmap also covers parts of the SMuFL
    # block with *empty* full-width glyphs. Never suppress a mapped sign.
    songti = list(family('Songti SC'))
    ideographic = blank(list(family('PingFang SC')), 0x3000)
    assert blank(songti, 0x3000) == ideographic
    assert blank(list(family('Kaiti SC')), 0x3000) == ideographic
    def empty_styles(c):
        return sum(1 << i for i, raw in enumerate(songti)
                   if raw.supportsCharacter(c) and raw.boundingRect(raw.glyphIndexesForString(chr(c))[0]).isNull())
    key = 2 + len(data) // 48
    assert key < 16
    data += ideographic
    lines.append(f'        0x3000 => {key},')
    for mask, codes in groupby(range(0xe000, 0xf900), empty_styles):
        if mask:
            codes = list(codes)
            for i, raw in enumerate(songti):
                if mask & (1 << i):
                    assert all(blank([raw], c) == ideographic[i*12:i*12+12] for c in codes)
            lines.append(f'        c if face.songti & {mask} != 0 && c >= {hex(codes[0])} && c <= {hex(codes[-1])} => {key},')
    # The missing-family UI blank is in PingFang UI, not the public
    # PingFang face. Its advance includes the UI face's AAT track.
    request = QFont('Missing UI Probe')
    request.setPixelSize(200)
    request.setStyleStrategy(QFont.StyleStrategy.PreferTypoLineMetrics)
    layout = QTextLayout('\u3000', request)
    layout.beginLayout()
    layout.createLine()
    layout.endLayout()
    run, = layout.glyphRuns()
    raw = run.rawFont()
    trak = newTable('trak')
    trak.decompile(bytes(raw.fontTable('trak')), TTFont())
    track, = trak.horizData.values()
    ui = blank([raw] * 4, 0x3000)
    # At small engine sizes CoreText also varies the nominal advance.
    # Keep only the nonzero prefix of its difference from the display master.
    glyphs = run.glyphIndexes()
    display = raw.advancesForGlyphIndexes(glyphs)[0].x() / raw.unitsPerEm()
    widths = []
    for ppem in range(1, 257):
        raw.setPixelSize(ppem)
        width = round(raw.advancesForGlyphIndexes(glyphs)[0].x() * 64)
        widths.append(pack(width - int(display * ppem * 64), 1))
    deltas = ''.join(widths).rstrip(pack(0, 1))
    assert len(deltas) < 128
    lines += ['        _ => 0', '    }', '}', f'priv const IDEOGRAPHIC_SPACE: u8 = {key}',
              f'priv const UI_IDEOGRAPHIC_SPACE: u8 = {2 + len(data + extra) // 48}',
              f'priv const UI_BLANK_DELTAS: str = r"{deltas}"',
              f'priv const FALLBACK_METRICS: str = r"{data}{extra}{ui}"',
              'priv fn ui_space_tracking(points: f64) -> f64 {']
    lines.extend('    ' + line for line in track_interpolation(sorted(track.items())))
    return lines + ['}', '']


def contour_winding(font, raw, pack, names):
    """CoreText normalizes winding for some CFF contours. Save just the
    reversal bits, not a second copy of the outlines. Compare whole point
    sequences so an implicit closing line stays implicit after reversal.
    """
    glyphs = font.getGlyphSet()
    rows = []
    for gid in sorted({font.getGlyphID(name) for name in names}):
        name = font.getGlyphName(gid)
        path = raw.pathForGlyph(gid)
        if path.isEmpty():
            continue
        pen = RecordingPen()
        glyphs[name].draw(pen)
        contours, reference = [], []
        for op, pts in pen.value:
            if op == 'moveTo':
                contours.append([])
            contours[-1].extend(pts)
        contours = [pts for pts in contours if len(pts) > 1]
        for i in range(path.elementCount()):
            e = path.elementAt(i)
            if e.isMoveTo():
                reference.append([])
            reference[-1].append((round(e.x, 5), round(-e.y, 5)))
        if len(contours) != len(reference):
            continue  # degenerate contours suppressed by the engine
        mask = 0
        for i, (points, actual) in enumerate(zip(contours, reference)):
            if points[-1] != points[0]:
                actual = actual[:-1]
            if actual != points and actual == points[::-1]:
                mask |= 1 << i
        if mask:
            rows.append(pack(gid, 3) + pack(mask, 3))
    return ''.join(rows)


def conic_winding(font, raw, pack, cmap):
    """For simple glyf contours CoreText preserves the starting vertex
    even when reversing direction. Recover quadratic controls from Qt's
    cubics and compare the complete sequence to the original off-curves.
    """
    rows = []
    for gid in sorted({font.getGlyphID(g) for g in cmap.values()}):
        name = font.getGlyphName(gid)
        g = font['glyf'][name]
        if g.numberOfContours <= 0:
            continue
        path = raw.pathForGlyph(gid)
        controls = []
        for i in range(path.elementCount()):
            e = path.elementAt(i)
            if e.isMoveTo():
                controls.append([])
            elif e.isCurveTo():
                a = path.elementAt(i - 1)
                controls[-1].append((round((3*e.x-a.x)/2), -round((3*e.y-a.y)/2)))
        # A singleton has no direction. Its contour bit instead records
        # a trailing move: CoreText keeps it in Lucida Grande, but not
        # Helvetica. Qt coalesces adjacent moves (e.g. Lucida's ffi).
        mask = 0
        ends = g.endPtsOfContours
        if (len(ends) > 1 and ends[-1] == ends[-2] + 1 and path.elementCount() > 1
                and path.elementAt(path.elementCount() - 1).isMoveTo()):
            mask = 1 << (len(ends) - 1)
        shift = font['hmtx'][name][1] - g.xMin
        first = 0
        for i, end in enumerate(ends if len(controls) == len(ends) else ()):
            original = [(g.coordinates[j][0] + shift, g.coordinates[j][1])
                        for j in range(first, end+1) if not g.flags[j] & 1]
            if original != controls[i] and original[::-1] == controls[i]:
                mask |= 1 << i
            first = end + 1
        if mask:
            rows.append(pack(gid, 3) + pack(mask, 3))
    return ''.join(rows)


def bundled_faces(module, fonts):
    registered = set()
    for name, bold, italic, path in re.findall(r'FontDataKey\(u"([^"]+)"(?:, (true|false), (true|false))?\),\s*":/fonts/([^"]+)"', module):
        file = fonts / path
        if not file.exists():
            file, = file.parent.glob(file.stem + '-*.otf')
        registered.add(file)
        yield name, bold, italic, file
    # CoreText also sees the fonts installed with the macOS application.
    # In particular Petaluma Script has no explicit FontDataKey.
    app = (fonts.parent / 'src/app/CMakeLists.txt').read_text()
    for path in re.findall(r'\$\{PROJECT_SOURCE_DIR\}/fonts/(\S+\.[ot]tf)', app):
        file = fonts / path
        if file not in registered:
            registered.add(file)
            yield TTFont(file)['name'].getBestFamilyName(), '', '', file


def emoji_cells(raw, font):
    # CoreText fits the entire strike into a square. Small pixel sizes
    # have optical tracking and an enlarged cell, shared by all emoji.
    gid = font.getGlyphID(font.getBestCmap()[0x1f3b5])
    units = font['head'].unitsPerEm
    ratio = -raw.boundingRect(gid).y() / units
    rows = []
    for size in range(1, 257):
        raw.setPixelSize(size)
        box = raw.boundingRect(gid)
        advance = raw.advancesForGlyphIndexes([gid])[0].x()
        assert box.width() == box.height()
        if (advance, box.x(), box.y(), box.width()) != (size, 0, -ratio * size, size):
            rows.append((size, advance, box.x(), box.y(), box.width()))
    raw.setPixelSize(units)
    yield 'priv fn emoji_cell(size: f64) -> (f64, ms_geom.Rect) {'
    yield '    match size.to_u64() {'
    for size, advance, x, y, width in rows:
        yield f'        {size} => ({advance}, ms_geom.Rect.new({x}, {y}, {width}, {width})),'
    yield f'        _ => (size, ms_geom.Rect.new(0.0, -{ratio} * size, size, size))'
    yield '    }'
    yield '}'


def alpha_rounding():
    # QImage's SIMD conversion has a few exceptions to rounding ties down.
    # Use the PNG writer itself so the conversion matches embedded images.
    src = QImage(256, 256, QImage.Format_ARGB32_Premultiplied)
    src.fill(0)
    for a in range(1, 256):
        for c in range(a + 1):
            src.setPixel(c, a, (a << 24) | c * 0x10101)
    buffer = QBuffer()
    buffer.open(QIODevice.WriteOnly)
    assert src.save(buffer, 'PNG')
    dst = QImage.fromData(buffer.data())
    yield 'priv fn round_channel_up(a: u32, c: u32) -> bool {'
    yield '    match a {'
    for a in range(1, 256):
        up = []
        for c in range(a + 1):
            value = dst.pixel(c, a) & 255
            if value != (255 * c + (a - 1) // 2) // a:
                assert a % 2 == 0 and value == (255 * c + a // 2) // a
                up.append(f'c == {c}')
        if up:
            yield f'        {a} => ' + ' || '.join(up) + ','
    yield '        _ => false'
    yield '    }'
    yield '}'


def instance_weights(font, coordinates):
    """Compile the active shared peaks, not glyph deltas. The installed
    font still supplies every outline. SFNS uses all-point tuples and
    the non-default axes of these instances have unit peaks.
    """
    loc = font.normalizeLocation(coordinates)
    gvar = font['gvar']
    data = font.getTableData('gvar')
    axes = [a.axisTag for a in font['fvar'].axes]
    peaks = [struct.unpack_from(f'>{len(axes)}h', data, gvar.offsetToSharedTuples + 2 * i * len(axes))
             for i in range(gvar.sharedTupleCount)]
    weights = {}
    for i, peak in enumerate(peaks):
        if any(x and loc[axis] * x <= 0 for axis, x in zip(axes, peak)):
            continue
        axis, = [axis for axis, x in zip(axes, peak) if x]
        assert abs(peak[axes.index(axis)]) == 16384
        # CoreText interpolates at the normalized F2DOT14 location.
        weights[i] = round(abs(loc[axis]) * 16384) / 16384
    assert len(weights) == sum(bool(x) for x in loc.values())
    return weights


def alias_coverage(paths, alias_sources, aliases):
    """A CoreText alias can hide parts of the same physical cmap.
    Probe the raw face, without Qt's fallback or shaping, once at build time.
    """
    lines = ['priv fn cascade_base(index: u8, family: str) -> u8 {']
    masks = ['priv fn excluded(cascade: u8, code: u32) -> bool {']
    for key, alias in zip(alias_sources, aliases, strict=True):
        base = alias_sources[key]
        lines.append(f'    if index == {base} && family == "{alias.lower()}" {{ return {key} }}')
        font = TTFont(paths[base][3])
        raw = QRawFont.fromFont(QFont(alias))
        assert raw.fontTable('glyf').size() == font.reader.tables['glyf'].length
        cmap = font.getBestCmap()
        codes = sorted(c for c in cmap if c <= 0xffff)
        ids = raw.glyphIndexesForString(''.join(map(chr, codes)))
        absent = []
        for c, gid in zip(codes, ids, strict=True):
            if gid == 0:
                absent.append(c)
            else:
                assert gid == font.getGlyphID(cmap[c])
        masks.append(f'    if cascade / 4 == {key} {{')
        for _, seq in groupby(enumerate(absent), lambda p: p[1] - p[0]):
            group = [c for _, c in seq]
            a, b = hex(group[0]), hex(group[-1])
            test = f'code == {a}' if a == b else f'code >= {a} && code <= {b}'
            masks.append(f'        if {test} {{ return true }}')
        masks.append('    }')
    return lines + ['    instance_base(index)', '}'] + masks + ['    false', '}']


def generate(module, fonts, pack, signed):
    faces = []
    fallback_pairs = []
    fallback_marks = {}
    fallback_dotless = {}
    fallback_stacking = []
    western_faces = []
    fallback_kern = {}
    hebrew_context = defaultdict(list)
    arabic_forms = {}
    arabic_kern = {}
    winding = []
    conics = []
    postscript = []
    slanted = []
    size_decorations = {}
    tracks = defaultdict(list)
    dense = defaultdict(list)
    # QRawFont supplies a few aliases even without a cmap entry. Infer
    # their ASCII equivalents, checking consistency across all faces.
    aliases = defaultdict(list)
    decompose = set()
    # Isolates and embeddings affect itemization even without cmap entries.
    bidi_codes = {*range(0x202a, 0x202f), *range(0x2066, 0x206a), 0x2029, 0x061c}
    paths = list(bundled_faces(module, fonts))
    assert len(paths) == 29
    # Optional system fonts used by tablature and legacy text styles.
    # Generate design metrics only; the user supplies the font at export.
    supplemental = Path('/System/Library/Fonts/Supplemental')
    bundled = len(paths)
    files = ['Wingdings', 'Comic Sans MS', 'Comic Sans MS Bold']
    for family in ('Arial', 'Times New Roman'):
        files.extend(family + suffix for suffix in ('', ' Bold', ' Italic', ' Bold Italic'))
    members = {}
    for file in [*(supplemental / (name + '.ttf') for name in files), supplemental.parent / 'Palatino.ttc']:
        collection = file.suffix == '.ttc'
        for member, font in enumerate(TTCollection(file, lazy=True).fonts if collection else [TTFont(file)]):
            if collection:
                members[len(paths)] = (member, None)
            style = font['head'].macStyle
            paths.append((font['name'].getBestFamilyName(), 'true' if style & 1 else '', 'true' if style & 2 else '', file))
    # Missing families (including Plantin MT Std) resolve to the system
    # UI family, not Edwin. At engraving sizes the regular and italic
    # faces use the default optical-size masters of the variable fonts.
    system = '.AppleSystemUIFont'
    for suffix in ('', 'Italic'):
        paths.append((system, '', 'true' if suffix else '', supplemental.parent / f'SFNS{suffix}.ttf'))
    # CoreText cascades observed in Studio PDFs (not the standalone Qt
    # application's cascade). Only retain the selected blocks, not entire
    # fallback families or their unrelated OpenType features.
    fallbacks = {
        supplemental.parent / 'Apple Symbols.ttf': [(0x1680, 0x169f), (0x1d100, 0x1d1ff)],
        supplemental / 'STIXTwoMath.otf': [(0xe000, 0xf8ff)],
    }
    first_fallback = len(paths)
    mscore = fonts.parent.parent / 'MuseScore 4.app/Contents/MacOS/mscore'
    # .Times Fallback shares the regular face's tables even when the
    # requested style is synthetic. Keep its own cascade for those styles.
    regular_aliases = {'Times': 'Times New Roman'}
    families = {name: i for i, (name, *_) in enumerate(paths[:bundled])}
    substitutions = {families[a]: families[b] for a, b in re.findall(
        r'insertSubstitution\(u"([^"\n]+)",\s*u"([^"\n]+)"\)', module) if a in families}
    cascade_lines, outlines, optical, ui_regular, alias_sources = cascade(
        mscore, paths, fallbacks, members, regular_aliases, substitutions, pack)
    outlines = sorted(set(outlines) | set(substitutions.values()))
    cascade_lines += alias_coverage(paths, alias_sources, regular_aliases)
    # Supplementary emoji use the color face independently of the primary
    # style. Retain single-scalar mappings, not ZWJ sequence substitutions.
    emoji = len(paths)
    emoji_file = supplemental.parent / 'Apple Color Emoji.ttc'
    emoji_range = range(0x1f300, 0x1fb00)
    paths.append(('Apple Color Emoji', '', '', emoji_file))
    members[emoji] = (0, emoji_range)
    outlines.append(emoji)
    # Named variations use the corresponding regular file's cascade
    # key for this style (already probed above), but distinct glyph caches.
    instances = {optical: ui_regular}
    for base, (name, _, italic, file) in enumerate(paths[:first_fallback]):
        if name == system:
            instances[len(paths)] = base
            paths.append((name, 'true', italic, file))
    signatures = {}
    weights = {}
    instance_rows = {}
    lines = ['namespace ms_draw', '', '// Generated by generate_smufl.py. Do not edit by hand.',
             f'priv const COLOR_EMOJI: u8 = {emoji}', f'priv const UI_FALLBACK: u8 = {optical}']
    by_family = defaultdict(dict)
    for ident, (name, bold, italic, file) in enumerate(paths):
        if name in ('MuseJazz Text', 'Edwin'):
            assert QFontDatabase.addApplicationFont(str(file)) >= 0
        member, selected = members.get(ident, (0, None))
        fallback = selected is not None
        font = TTFont(file, fontNumber=member)
        ps_name = font['name'].getDebugName(6)
        postscript.append(UI_NAMES.get(ps_name, ps_name))
        korean_ui = postscript[-1] == KOREAN_UI
        arabic_ui = postscript[-1] == ARABIC_UI
        # Apple Chancery has a slant in post but no italic style bit.
        # Qt requests the slanted trait and synthesizes it on this face.
        if fallback and not italic and font['post'].italicAngle:
            slanted.append(ident)
        units = font['head'].unitsPerEm
        if arabic_ui:
            # CoreText selects the display end of the opsz axis by
            # pixel size. At engraving sizes this is the 80 master.
            request = QFont('Missing UI Probe')
            request.setPixelSize(units)
            layout = QTextLayout('م', request)
            layout.beginLayout()
            layout.createLine()
            layout.endLayout()
            run, = layout.glyphRuns()
            raw = run.rawFont()
            assert raw.pixelSize() == units and raw.fontTable('glyf').size() == font.reader.tables['glyf'].length
            weights[ident] = instance_weights(font, {'opsz': 80})
            signatures[ident] = font['head'].checkSumAdjustment, font.reader.tables['gvar'].length
        elif ident in instances:
            request = QFont(name)
            request.setBold(bool(bold))
            request.setItalic(bool(italic))
            request.setPixelSize(units)
            if ident == optical:
                coordinates = {'opsz': 17}
                request.setVariableAxis(QFont.Tag('opsz'), coordinates['opsz'])
                postscript[-1] = '.AppleSystemFallback-Regular'
            raw = QRawFont.fromFont(request)
            assert raw.pixelSize() == units and raw.fontTable('glyf').size() == font.reader.tables['glyf'].length
            if ident != optical:
                names = font['name']
                instance, = [i for i in font['fvar'].instances if names.getDebugName(i.subfamilyNameID) == raw.styleName()]
                postscript[-1] = names.getDebugName(instance.postscriptNameID)
                coordinates = instance.coordinates
            weights[ident] = instance_weights(font, coordinates)
            signatures[ident] = font['head'].checkSumAdjustment, font.reader.tables['gvar'].length
        elif ident == emoji:
            # The installed face has CoreText's bitmap baseline adjustment.
            # Extracting a standalone member loses it and measures the two
            # dummy glyf points instead (and copies 183 MB of strikes).
            request = QFont(name)
            request.setPixelSize(units)
            raw = QRawFont.fromFont(request)
            assert raw.familyName() == name and raw.pixelSize() == units
            lines += emoji_cells(raw, font)
        elif file.suffix == '.ttc':
            # QRawFont has no member selector. Extract just this member
            # for the design-unit metrics, keeping the original glyph ids.
            buf = BytesIO()
            font.save(buf)
            raw = QRawFont(buf.getvalue(), units)
        else:
            raw = QRawFont(str(file), units)
        assert raw.isValid(), file
        cmap = font.getBestCmap()
        if cmap is None:
            # Windows symbol cmap: CoreText accepts both the encoded PUA
            # scalar and its low byte, e.g. Wingdings '1' and U+F031.
            symbol = font['cmap'].getcmap(3, 0).cmap
            cmap = {**symbol, **{c - 0xf000: g for c, g in symbol.items() if 0xf000 <= c <= 0xf0ff}}
        if name == system:
            # Plane 16 contains an Apple-private alias outside our 18-bit cmap.
            cmap = {c: g for c, g in cmap.items() if c < 0x100000}
        if fallback:
            cmap = {c: g for c, g in cmap.items() if c in selected}
            bidi_codes.update(cmap)
        # HarfBuzz composes within an engine run, then applies ccmp. A
        # handakuten can select an unencoded glyph (e.g. nasal ka).
        substitutions_by_code = {}
        if fallback and (0x3099 in cmap or 0x309a in cmap):
            substitutions_by_code = {(a, b): cmap[c] for c, a, b in decompositions(cmap) if b in (0x3099, 0x309a)}
            for seq, glyph in ligatures(font, cmap, 'ccmp').items():
                if len(seq) == 2 and seq[1] in (0x3099, 0x309a):
                    substitutions_by_code.setdefault(seq, glyph)
        # Probe AAT's active Latin substitutions against the original
        # cmap even if a restricted fallback lacks literal ligatures.
        western = file.name == 'Helvetica.ttc'
        if western:
            for seq, glyph in ligatures(font, font.getBestCmap()).items():
                if all(c in cmap for c in seq):
                    assert len(seq) == 2
                    substitutions_by_code[seq] = glyph
        hebrew = ident in outlines and 0x5d0 in cmap
        compositions = {}
        canonical = set()
        arabic = arabic_aat(font, cmap, compositions) if fallback and name == 'Geeza Pro' else None
        if arabic_ui:
            for c, a, b in decompositions(cmap):
                if b and unicodedata.normalize('NFC', chr(a) + chr(b)) == chr(c):
                    canonical.add((cmap[a], cmap[b]))
                    compositions[cmap[a], cmap[b]] = cmap[c]
            for sub in subtables(font, 'GSUB', 'ccmp'):
                for a, ligs in sub.ligatures.items():
                    for lig in ligs:
                        b, = lig.Component
                        compositions[a, b] = lig.LigGlyph
        hebrew_gpos = hebrew and any(lookups(font, 'GPOS', {'mark'}, {'hebr'}))
        if hebrew:
            # hb-ot-shaper-hebrew falls back to the presentation forms
            # when mark positioning isn't available in this script.
            if hebrew_gpos:
                for lookup in lookups(font, 'GSUB', {'ccmp'}, {'hebr'}):
                    for sub in lookup.SubTable:
                        for a, ligs in getattr(sub, 'ligatures', {}).items():
                            for lig in ligs:
                                if len(lig.Component) == 1:
                                    compositions[a, lig.Component[0]] = lig.LigGlyph
            else:
                compositions = {(cmap[a], cmap[b]): cmap[c] for c, a, b in decompositions(cmap)
                                if 0xfb1d <= c <= 0xfb4e and b}
            # Dotted shin with dagesh: HarfBuzz moves the dot before
            # dagesh, opposite to the Unicode decomposition of FB2C/D.
            # Some ccmp tables express the same rule as a triple.
            for combined in (0xfb2c, 0xfb2d):
                if combined in cmap:
                    shin, dagesh, dot = map(ord, unicodedata.normalize('NFD', chr(combined)))
                    dotted = compositions[cmap[shin], cmap[dot]]
                    compositions[dotted, cmap[dagesh]] = cmap[combined]
        if 'CFF ' in font:
            masks = contour_winding(font, raw, pack, [*cmap.values(), *substitutions_by_code.values()] if fallback else font.getGlyphOrder())
            if masks:
                ps_name, = font['CFF '].cff.fontNames
                winding.append((ps_name, font.reader.tables['CFF '].length, masks))
        if 'glyf' in font and ident not in weights:
            masks = conic_winding(font, raw, pack, cmap)
            if masks:
                conics.append((font['head'].checkSumAdjustment, font.reader.tables['glyf'].length, masks))
        # Dense BMP blocks have no pair offsets; all five signed design
        # metrics fit 12 bits. Keep identical tables only once.
        blocks = [block for block in DENSE_BLOCKS.values() if fallback and block.start in cmap]
        if blocks:
            block, = blocks
            codes = [c for c in block if c in cmap]
            assert codes == list(block[:len(codes)]) and len(codes) < 0x8000
            rows = []
            for c in codes:
                g = cmap.pop(c)
                gid = font.getGlyphID(g)
                box = raw.boundingRect(gid)
                metrics = (font['hmtx'][g][0], box.x(), -box.bottom(), box.width(), box.height())
                rows.append(pack(gid, 3) + ''.join(signed(n, 2, 1) for n in metrics))
            dense[''.join(rows)].append(ident)
        if not fallback:
            for c in (0x2060, 0xfeff):
                _, glyph = raw.glyphIndexesForString('A' + chr(c))
                mapped = cmap.get(c) or cmap.get(0xfeff) or cmap.get(0x200b)
                assert glyph == (font.getGlyphID(mapped) if mapped else 0), (ident, c, glyph, mapped)
        for c in (() if fallback else (0xa0, 0x2010, 0x2011, 0xa789)):
            if c not in cmap:
                glyph, = raw.glyphIndexesForString(chr(c))
                aliases[c].append((cmap, font.getGlyphName(glyph) if glyph else None))
        decompose.update(decompositions(cmap))
        classes_for_face = {c: v for c in cmap if (v := unicodedata.combining(chr(c)))}
        if western:
            western_faces.append(ident)
        kern, consume, skip_marks, legacy = (kern_pairs(font) if not fallback or western or korean_ui or postscript[-1] == HEBREW_UI
                                             else ([], set(), False, False))
        liga = {} if fallback else ligatures(font, cmap)
        accents, dotless = ({}, None) if fallback else latin_accents(font, cmap)
        liga.update(accents)
        entries = sorted(cmap.items())
        # Additional glyphs not directly encoded in the font, e.g. Edwin f_f_i.
        # Prefer the ordinary character over its presentation-form alias:
        # in Arial U+0644 and U+FEDD share a glyph. Arabic joining looks
        # up the nominal row before the required ligatures run.
        idx = {}
        for i, (_, g) in enumerate(entries):
            idx.setdefault(g, i)
        # Only Unicode recomposition may cross intervening marks. The
        # subsequent morx and ccmp ligatures require adjacent glyphs.
        if hebrew and not hebrew_gpos:
            canonical.update(compositions)
        alternates = hebrew_aat(font, cmap, compositions) if hebrew else {}
        extra = set(liga.values()) | set(substitutions_by_code.values()) | set(compositions.values()) | set(alternates.values())
        features, first_split, skipping = ((), None, {}) if fallback and not arabic_ui else item_features(font, cmap, arabic_ui)
        if dotless:
            extra.update(dotless[0].values())
        if arabic_ui:
            # Chaining includes unencoded glyph classes, across lookups.
            extra.update(font.getGlyphOrder()[1:])
        # A direction override or RLM can reorder even a purely Latin
        # text face. Campania shapes its figured bass as one contextual run.
        bidi = not fallback and (any(features) or is_text_face(name, cmap) or name.endswith(' Text'))
        if bidi:
            # Invisible fallback runs use this face's space.
            assert raw.boundingRect(font.getGlyphID(cmap[32])).isNull()
            bidi_codes.update(cmap)
        if bidi or arabic:
            forms, split, ligs = arabic or features
            for g, alts in forms.items():
                extra.update([g, *alts.values()])
            for g, pair in split.items():
                extra.update([g, *pair])
            for key, g in (*ligs.items(), *skipping.items()):
                extra.update([*key, g])
        if name == 'Leland Text':
            # Contextual beam starts, continuations and ends are unencoded.
            for lookup in font['GSUB'].table.LookupList.Lookup:
                for sub in lookup.SubTable:
                    extra.update(getattr(sub, 'mapping', {}).values())
        for g in sorted(extra - idx.keys()):
            idx[g] = len(entries)
            entries.append((0, g))
        if arabic:
            arabic_forms[ident] = item_tables(arabic, idx, pack)
            arabic_kern[ident] = aat_kern(font, entries, pack)
        if arabic_ui:
            # Joining is computed on characters, before glyph mapping.
            # Even an unsupported letter can connect its two neighbours.
            bidi_codes.update(c for block in ARABIC for c in block if script(c) == 'Arab')
            arabic_forms[ident] = item_tables((features[0], {}, skipping), idx, pack)
            rules = contextual(font, idx, pack, arabic=True)
            filters = {l.MarkFilteringSet for l in lookups(font, 'GSUB', {'rclt'}, {'arab'}) if l.LookupFlag & 16}
            only, = filters
            visible = set(font['GDEF'].table.MarkGlyphSetsDef.Coverage[only].glyphs)
            flags = ''.join('1' if g in visible else '0' for _, g in entries) + '0'  # .notdef
            lines += [f'priv const ARABIC_CONTEXT: str = r"{rules}"',
                      f'priv const ARABIC_NOTDEF: u16 = {len(entries)}',
                      f'priv const ARABIC_MARK_SET: str = "{flags}"',
                      f'priv const ARABIC_PAIRS: str = r"{rtl_pairs(font, pack, signed)}"',
                      f'priv const ARABIC_GLYPHS: u64 = {len(font.getGlyphOrder())}']
        # Key the substitution by metric rows: a ligature can be the
        # first input of a further lookup, even without a cmap entry.
        pairs = {(idx[cmap[a]], idx[cmap[b]]): idx[glyph] for (a, b), glyph in substitutions_by_code.items()}
        for (a, b), glyph in compositions.items():
            if a in idx and b in idx:
                assert idx[glyph] < 0x4000
                pairs[idx[a], idx[b]] = idx[glyph] | (0x4000 if (a, b) in canonical else 0)
        # The high bit distinguishes a replacement mark from a ligature.
        pairs.update({(idx[a], idx[b]): 0x8000 | idx[glyph] for (a, b), glyph in alternates.items()})
        for (a, b), row in sorted(pairs.items()):
            fallback_pairs.append(pack(ident, 2) + pack(a, 3) + pack(b, 3) + pack(row, 3))
        # Keep glyph 0 outside the cmap. It is used for rendering and
        # advance only after fallback fails, never for inFont queries.
        entries.append((0, font.getGlyphName(0)))
        assert len(entries) < 0x8000  # high bit reserved for dense ideographs
        # Preserve class sharing: FreeSerif has tens of thousands of pairs
        # but very few distinct rows. Skip searching at all for empty rows.
        rows = defaultdict(list)
        for a, b, k in kern:
            rows[a].append(pack(b, 3) + signed(k, 3, 1))
        offsets = {'': 0}
        pairs = pack(0, 2)
        data = []
        classes = font['GDEF'].table.GlyphClassDef if 'GDEF' in font else None
        for code, g in entries:
            gid = font.getGlyphID(g)
            box = raw.boundingRect(gid)
            # Preserve both nominal hmtx (Qt bearings) and GDEF mark status.
            # Even a zero-width glyph may be a base, e.g. Hebrew shin dot.
            width = raw.advancesForGlyphIndexes([gid])[0].x() if arabic_ui else font['hmtx'][g][0]
            if (classes and classes.classDefs.get(g) == 3) or ((not classes or hebrew) and unicodedata.category(chr(code)) == 'Mn'):
                width = -width - 1
            values = (width, box.x(), -box.bottom(), box.width(), box.height())
            row = ''.join(rows[gid])
            if row not in offsets:
                offsets[row] = len(pairs)
                pairs += pack(len(rows[gid]), 2) + row
            # Pair rows are even-sized. Tag their offsets without
            # losing the full range needed by SFNS.
            assert offsets[row] % 2 == 0
            offset = offsets[row] | (g in consume)
            data.append(pack(code, 3) + pack(gid, 3) + ''.join(signed(n, 3, 1) for n in values) + pack(offset, 3))
        groups = defaultdict(list)
        rules = {seq: idx[glyph] for seq, glyph in liga.items()}
        if rules:
            for seq, prefix in latin_ligature_blocks(font, cmap, accents):
                # The glyph count is the no-substitution sentinel. Bit
                # 15 selects a two-input ligature despite longer lookahead
                # (FreeSerif ffi + accent leaves ff before accented i).
                rules[seq] = len(data) if len(prefix) == 1 else 0x8000 | rules[prefix]
        for seq, row in sorted(rules.items(), key=lambda kv: -len(kv[0])):
            groups[seq[:2]].append((seq[2:], row))
        # Binary search two-codepoint prefixes; try longer continuations first.
        prefixes, tails = [], []
        offset = 0
        for (c1, c2), options in sorted(groups.items()):
            prefixes.append(pack(c1, 3) + pack(c2, 3) + pack(offset, 4) + pack(len(options), 2))
            for tail, i in options:
                entry = pack(i, 3) + pack(len(tail), 1) + ''.join(pack(c, 3) for c in tail)
                tails.append(entry)
                offset += len(entry)
        if not fallback and ident != optical:
            by_family[name][(bold == 'true', italic == 'true')] = ident
            if 'trak' in font and font['trak'].horizData:
                tracks[tuple(sorted(font['trak'].horizData[0].items()))].append(ident)
        os2 = font.get('OS/2')  # AppleMyungjo has only hhea metrics.
        heights = (os2.sTypoAscender, -os2.sTypoDescender, os2.sTypoLineGap) if os2 else ()
        if not any(heights[:2]):
            heights = (raw.ascent(), raw.descent(), raw.leading())
        metrics = (*heights, raw.xHeight(), raw.capHeight())
        args = ', '.join(str(float(x)) for x in metrics)
        blob = ''.join(data) + pairs + ''.join(prefixes) + ''.join(tails)
        context = ''
        if bidi:
            context = f', rtl: {len(blob)}'
            if name in ('FreeSerif', 'Petaluma Script'):
                style = (bold == 'true') + 2 * (italic == 'true')
                context += f', songti: {1 << style}'
            if name == 'Petaluma Script':
                context += ', hiragino: true'
            if kern and skip_marks:
                context += ', kern_skip_marks: true'
            if kern and legacy:
                context += ', legacy_kern: true'
            if first_split is not None:
                context += f', first_split: {first_split}'
            blob += item_tables(features, idx, pack)
            if skipping:
                context += f', ignore_marks: {len(blob)}'
                blob += item_tables((None, None, skipping), idx, pack)
        if dotless:
            bases, above, skip = dotless
            if ident in outlines:
                fallback_dotless[ident] = len(blob)
            context += f', dotless: {len(blob)}'
            blob += pack(len(bases), 1) + pack(len(above), 2) + pack(len(skip), 2)
            blob += ''.join(pack(c, 3) + pack(idx[g], 3) for c, g in sorted(bases.items()))
            blob += ''.join(pack(c, 3) for group in (above, skip) for c in sorted(group))
        if bidi and 0x5d0 in cmap and 'GSUB' in font:
            rules = contextual(font, idx, pack, hebrew=True)
            if rules:
                hebrew_context[rules].append(ident)
        marks = mark_tables(font, pack, signed) if not fallback or hebrew_gpos or arabic_ui else ''
        if bidi and not fallback:
            # stack_points uses the mark offset for this test. Don't
            # silently change Hebrew shaping when adding a primary face.
            assert bool(marks) == any(lookups(font, 'GPOS', {'mark'}, {'hebr'})), name
        if marks:
            if hebrew or arabic_ui:
                fallback_marks[ident] = len(blob)
            assert name not in ('Campania', 'Leland Text')
            context += f', marks: {len(blob)}'
            blob += marks
        if not classes and bidi:
            context += ', infer_marks: true'
        if 'GPOS' not in font:
            # The nominal cmap may not contain any points at all. The
            # fallback shaper positions inferred marks on .notdef too.
            if bidi and (classes_for_face or not classes):
                context += ', fallback_positions: true'
                if 'morx' in font:
                    context += ', aat: true'
            if classes_for_face and ident in outlines:
                fallback_stacking.append(ident)
        if classes_for_face:
            assert name not in ('Campania', 'Leland Text')
            context += f', first_mark: {min(classes_for_face)}, last_mark: {max(classes_for_face)}'
        # substitute() walks the contextual lookups to the end of the blob.
        if name in ('Campania', 'Leland Text'):
            offset = len(blob)
            if name == 'Leland Text':
                # All beam rules need at least two symbols. Keep single
                # ScoreText glyph measurement allocation-free.
                offset = f'if text.len() > 3 {{ {offset} }} else {{ 0 }}'
            context += f', context: {offset}'
            blob += contextual(font, idx, pack)
        if ident in alias_sources.values():
            context += ', cascade: fm.cascade'
        decoration = f'({raw.underlinePosition()}, {raw.lineThickness()})'
        # With no post underline metrics CoreText synthesizes them from a
        # pixel-rounded height. Scaling a single design measurement misses
        # steps in both the underline and QPdfEngine's bold overprint.
        if not font['post'].underlineThickness:
            sizes = []
            for pixels in range(1, 4097):
                raw.setPixelSize(pixels)
                sizes.append(signed(raw.underlinePosition(), 3, 64) + pack(round(raw.lineThickness() * 64), 3))
            size_decorations[ident] = ''.join(sizes)
        faces.append((file.name, units, args, len(cmap), len(entries), len(pairs), len(groups), context, decoration))
        # Ordinary pair lookups in an outline engine use its own glyph
        # count to locate the packed rows, including a borrowed text face.
        if korean_ui or western or (ident in substitutions.values() and kern):
            assert not consume
            fallback_kern[ident] = len(entries)
        if postscript[-1] == HEBREW_UI:
            lines.append(f'priv const UI_HEBREW_GLYPHS: u64 = {len(entries)}')
            # SF Hebrew's RTL pairs apply XPlacement = XAdvance;
            # punctuation pairs change the advance alone. One flag per
            # left gid suffices since these cover disjoint nonzero rows.
            placed = {}
            for lookup in lookups(font, 'GPOS', {'kern'}):
                for table in lookup.SubTable:
                    pairs = {}
                    collect_pairs([table], pairs)
                    move = bool(table.ValueFormat1 & 1)
                    if move:
                        assert table.Format == 2 and all(c.Value1.XPlacement == c.Value1.XAdvance
                                                         for row in table.Class1Record for c in row.Class2Record)
                    for (g, _), value in pairs.items():
                        if value:
                            previous = placed.setdefault(font.getGlyphID(g), move)
                            assert previous == move
            flags = ''.join('1' if placed.get(i) else '0' for i in range(font['maxp'].numGlyphs))
            lines.append(f'priv const UI_HEBREW_PLACED: str = "{flags}"')
        if ident in weights:
            # Reuse cmap, glyph classes, GSUB and GPOS of the base face.
            # Only advances (in half units) and boxes change. Index by gid
            # so PDF subsets and the layout shaper read the same metrics.
            if ident in instances:
                assert faces[instances[ident]][3:8] == faces[-1][3:8]
            rows = []
            for gid in range(len(font.getGlyphOrder())):
                width = raw.advancesForGlyphIndexes([gid])[0].x() * 2
                assert width.is_integer()
                box = raw.boundingRect(gid)
                values = (width, box.x(), -box.bottom(), box.width(), box.height())
                rows.append(''.join(signed(n, 3, 1) for n in values))
            instance_rows[ident] = ''.join(rows)
        if ident not in instances:
            lines.append(f'priv const FACE_{ident}: str = r"{blob}"')
    lines += [f'priv const BUNDLED_FACES: u8 = {bundled}',
              'priv const FIRST_OUTLINE: u8 = 16',
              'priv fn system_font_path(index: u8) -> str {', '    match index {']
    for i in range(bundled, len(paths)):
        file = paths[i][3]
        if not file.is_relative_to(ASSETS):
            lines.append(f'        {i} => "{file}",')
    lines += ['        _ => ""', '    }', '}']
    lines.append(f'priv const FONT_ASSETS: str = "{ASSETS}"')
    lines += ['priv fn collection_member(index: u8) -> u32 {', '    match index {']
    for i, (member, _) in members.items():
        if member:
            lines.append(f'        {i} => {member},')
    lines += ['        _ => 0', '    }', '}']
    lines += ['priv fn instance_base(index: u8) -> u8 {', '    match index {']
    for i, base in instances.items():
        lines.append(f'        {i} => {base},')
    lines += ['        _ => index', '    }', '}',
              'priv fn instance_matches(index: u8, checksum: u64, size: u64) -> bool {', '    match index {']
    for i, (checksum, size) in signatures.items():
        lines.append(f'        {i} => checksum == {checksum} && size == {size},')
    lines += ['        _ => false', '    }', '}', 'priv fn tuple_weight(index: u8, peak: u64) -> f64 {']
    for i, peaks in weights.items():
        for peak, weight in peaks.items():
            lines.append(f'    if index == {i} && peak == {peak} {{ return {weight} }}')
    lines += ['    0.0', '}', 'priv fn instance_data(index: u8) -> str {', '    match index {']
    for i, rows in instance_rows.items():
        lines.append(f'        {i} => r"{rows}",')
    lines += ['        _ => ""', '    }', '}']
    lines += cascade_lines
    lines += ['priv fn dense_data(index: u8) -> str {', '    match index {']
    for data, ids in dense.items():
        lines.append('        ' + ' | '.join(map(str, ids)) + f' => r"{data}",')
    lines += ['        _ => ""', '    }', '}']
    lines.append(f'priv const FALLBACK_PAIRS: str = r"{"".join(fallback_pairs)}"')
    for key, table in [('arabic_forms', arabic_forms), ('arabic_kern', arabic_kern)]:
        lines += [f'priv fn {key}(index: u8) -> str {{', '    match index {']
        for ident, data in table.items():
            lines.append(f'        {ident} => r"{data}",')
        lines += ['        _ => ""', '    }', '}']
    lines += ['priv fn hebrew_context(index: u8) -> str {', '    match index {']
    for rules, ids in hebrew_context.items():
        lines.append('        ' + ' | '.join(map(str, ids)) + f' => r"{rules}",')
    lines += ['        _ => ""', '    }', '}']
    for feature, offsets in [('marks', fallback_marks), ('dotless', fallback_dotless), ('kern_glyphs', fallback_kern)]:
        lines += [f'priv fn fallback_{feature}(index: u8) -> u64 {{', '    match index {']
        for ident, value in offsets.items():
            lines.append(f'        {ident} => {value},')
        lines += ['        _ => 0', '    }', '}']
    stack = ' | '.join(map(str, fallback_stacking))
    lines.append(f'priv fn fallback_stacking(index: u8) -> bool {{ index is {stack} }}')
    slant = ' || '.join(f'index == {i}' for i in slanted) or 'false'
    lines.append(f'priv fn slanted_fallback(index: u8) -> bool {{ {slant} }}')
    allowed = ' || '.join(f'index == {i}' for i, f in enumerate(faces) if 'rtl:' in f[7])
    lines += [f'priv fn allows_fallback(index: u8) -> bool {{ {allowed} }}',
              'priv fn outline_fallback(primary: u8, code: u32) -> (u8, u16) {',
              '    if code < 128 { return ascii_fallback(primary, code) }',
              '    if (code >= 0x300 && code < 0x370) || (code >= 0xe000 && code < 0xff00) || (code >= 0x1d100 && code < 0x1d200) {',
              '        let substitute: u8 = match primary / 4 {']
    for i, target in substitutions.items():
        lines.append(f'            {i} => {target},')
    lines += ['            _ => 0', '        }', '        if substitute != 0 {',
              '            let row = outline_row(substitute, code)',
              '            if row.0 != 0 { return row }', '        }', '    }']
    for family, block in DENSE_BLOCKS.items():
        lines.append(f'    if code >= {hex(block.start)} && code < {hex(block.stop)} {{ return dense_row({family}_engine(primary), code - {hex(block.start)}) }}')
    lines.append('    if code >= 0x1100 && code < 0x1200 { return outline_row(hangul_engine(primary), code) }')
    for i, blocks in enumerate(fallbacks.values(), first_fallback):
        condition = ' || '.join(f'(code >= {hex(a)} && code <= {hex(b)})' for a, b in blocks)
        lines.append(f'    if {condition} {{ return fallback_row(code, {i}, FACE_{i}, {faces[i][3]}) }}')
    lines += [f'    if code >= {hex(emoji_range.start)} && code < {hex(emoji_range.stop)} {{ return outline_row(COLOR_EMOJI, code) }}',
              '    let engine = symbol_engine(primary, code)', '    if engine == 0 { return (0, 0) }',
              '    outline_row(engine - 1, code)', '}',
              'priv fn outline_row(index: u8, code: u32) -> (u8, u16) {', '    match index {']
    for i in outlines:
        lines.append(f'        {i} => fallback_row(code, index, FACE_{instances.get(i, i)}, {faces[i][3]}),')
    lines += ['        _ => (0, 0)', '    }', '}', 'priv fn outline_data(index: u8) -> str {', '    match index {']
    for i in outlines:
        lines.append(f'        {i} => FACE_{instances.get(i, i)},')
    lines += ['        _ => ""', '    }', '}']
    lines += ['priv fn winding_table(name: [u8], size: u64) -> u8 {']
    for i, (name, size, _) in enumerate(winding, 1):
        lines.append(f'    if size == {size} && std.bytes.eq(name, "{name}") {{ return {i} }}')
    lines += ['    0', '}', 'priv fn conic_table(checksum: u64, size: u64) -> u8 {']
    for i, (checksum, size, _) in enumerate(conics, len(winding)+1):
        lines.append(f'    if size == {size} && checksum == {checksum} {{ return {i} }}')
    lines += ['    0', '}', 'priv fn winding_mask(table: u8, gid: u64) -> u64 {', '    match table {']
    for i, (_, _, rows) in enumerate(winding + conics, 1):
        lines.append(f'        {i} => contour_mask(r"{rows}", gid),')
    lines += ['        _ => 0', '    }', '}']
    lines += ['priv fn coretext_alias(code: u32) -> u32 {', '    match code {']
    for code, mappings in sorted(aliases.items()):
        target, = [a for a in range(32, 127) if all(cmap.get(a) == g for cmap, g in mappings)]
        lines.append(f'        {hex(code)} => {target},')
    lines += ['        _ => 0', '    }', '}']
    lines += alpha_rounding()
    lines += fallback_metrics(pack, western_faces)
    lines.extend(f'priv const BIDI_{name}: u8 = {i}' for i, name in enumerate(BIDI_KINDS))
    lines.append(f'priv const BIDI_DATA: str = r"{bidi_data(bidi_codes, pack)}"')
    lines += script_runs(bidi_codes, pack)
    # Nonspacing is a general category, not a combining class; some Mn
    # have class zero. Include missing points for ordering and GDEF synthesis.
    combining = {}
    for c in range(0x40000):
        value = unicodedata.combining(chr(c))
        if unicodedata.category(chr(c)) == 'Mn':
            value |= 256
        if value:
            combining[c] = value
    classes = ''.join(pack(c, 3) + pack(v, 2) for c, v in sorted(combining.items()))
    lines.append(f'priv const COMBINING_CLASSES: str = r"{classes}"')
    parts = ''.join(pack(c, 3) + pack(a, 3) + pack(b, 3) for c, a, b in sorted(decompose))
    lines.append(f'priv const DECOMPOSITIONS: str = r"{parts}"')
    compose = [(a, b, c) for c, a, b in decompose if b and unicodedata.normalize('NFC', chr(a) + chr(b)) == chr(c)]
    pairs = ''.join(pack(a, 3) + pack(b, 3) + pack(c, 3) for a, b, c in sorted(compose))
    lines.append(f'priv const COMPOSITIONS: str = r"{pairs}"')
    lines += ['', 'priv fn named_face(font: Font, family: str) -> u8 {', '    match family {']
    for alias, family in regular_aliases.items():
        by_family[alias] = {(False, False): by_family[family][False, False]}
    for name, styles in by_family.items():
        expr = styles[False, False]
        if len(styles) == 4:
            expr = (f'if font.bold {{ if font.italic {{ {styles[True, True]} }} else {{ {styles[True, False]} }} }} '
                    f'else if font.italic {{ {styles[False, True]} }} else {{ {expr} }}')
        elif len(styles) == 2:
            if (True, False) in styles:
                expr = f'if font.bold {{ {styles[True, False]} }} else {{ {expr} }}'
            else:
                expr = f'if font.italic {{ {styles[False, True]} }} else {{ {expr} }}'
        if name == system:
            default = expr
        lines.append(f'        "{name.lower()}" => {expr},')
    lines += ['        _ => std.u8.MAX', '    }', '}', '',
              'priv fn system_face(font: Font) -> u8 { ' + default + ' }', '']
    for column, style in [(1, 'bold'), (2, 'italic')]:
        test = ' || '.join(f'index == {i}' for i, face in enumerate(paths) if face[column] == 'true')
        lines += [f'priv fn {style}_face(index: u8) -> bool {{ {test} }}', '']
    # HarfBuzz AAT tracking: interpolate the normal horizontal track
    # at the requested point size, then scale by the rounded ppem.
    lines += ['priv fn tracking(index: u8, points: f64) -> f64 {']
    for track, ids in tracks.items():
        condition = ' || '.join(f'index == {i}' for i in ids)
        lines.append(f'    if {condition} {{')
        lines.extend('        ' + line for line in track_interpolation(track))
        lines.append('    }')
    lines += ['    0.0', '}', '', 'priv fn decoration(fm: FontMetrics) -> (f64, f64) {']
    for i, data in size_decorations.items():
        lines += [f'    if fm.index == {i} && fm.pixels >= 1.0 && fm.pixels <= {len(data) // 6}.0 {{',
                  f'        let data = r"{data}"', '        let at = (fm.pixels.to_u64() - 1) * 6',
                  '        return ((unpack(data, at, 3).to_f64() - 131072.0) / 64.0, unpack(data, at + 3, 3).to_f64() / 64.0)', '    }']
    lines += ['    let (pos, width) = decoration_units(fm.index)',
              '    (fixed(pos * fm.scale), fixed(width * fm.scale))', '}', '']
    for decl, switch, fmt in [
        ('priv fn face_file(index: u8) -> str', 'index', '"{path}"'),
        ('priv fn postscript_name(index: u8) -> str', 'index', '"{ps_name}"'),
        ('priv fn decoration_units(index: u8) -> (f64, f64)', 'index', '{decoration}'),
        ('priv fn font_metrics(index: u8, pixels: f64) -> FontMetrics', 'index',
         'scaled_metrics(index, pixels, {units}.0, {args})'),
        ('priv fn measure_text(fm: FontMetrics, text: str, code: u32, emit: bool, mut run: Vec<PositionedGlyph>, mut spans: ShapeScratch) -> TextMeasure', 'fm.index',
         'measure_face(fm, text, code, emit, mut run, mut spans, FACE_{base}, FaceIndex {{ chars: {chars}, glyphs: {glyphs}, pairs: {pairs}, prefixes: {prefixes}{context} }})')]:
        lines += [decl + ' {', f'    match {switch} {{']
        for i, (path, units, args, chars, glyphs, pairs, prefixes, context, decoration) in enumerate(faces):
            key = i if i != len(faces) - 1 else '_'
            base = instances.get(i, i)
            ps_name = postscript[i]
            assert re.fullmatch('[a-zA-Z0-9_.-]+', ps_name)
            lines.append(f'        {key} => ' + fmt.format(**locals()) + ',')
        lines += ['    }', '}', '']
    Path(__file__).with_name('text_data.blood').write_text('\n'.join(lines))
