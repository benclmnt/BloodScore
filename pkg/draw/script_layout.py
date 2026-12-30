# SPDX-License-Identifier: MIT
"""Compile the layout tables used by script_tables.py, in font lookup order."""


def apple(font, pack, signed):
    """Each machine starts with its size and type. The state cells refer to
    shared actions, not copies of all the substitution and ligature arrays.
    """
    def word(n):
        return pack(n, 2)

    def gid(name):
        return 4095 if name in ('.deleted', 'glyph65535') else font.getGlyphID(name)

    def mapping(table):
        rows = sorted((gid(a), gid(b)) for a, b in table.items() if a != b)
        return word(len(rows)) + ''.join(word(a) + word(b) for a, b in rows)

    def machine(sub):
        if sub.MorphType == 4:
            return mapping(sub.SubStruct.Substitution)
        t = sub.SubStruct.StateTable
        aux = ''
        if sub.MorphType == 2:
            aux = pack(len(t.LigComponents), 3) + ''.join(pack(n, 3) for n in t.LigComponents)
            aux += pack(len(t.Ligatures), 3) + ''.join(word(gid(n)) for n in t.Ligatures)
        if sub.MorphType == 1:
            offsets = {65535: 0}
            for i, table in enumerate(t.PerGlyphLookups):
                offsets[i] = len(aux) + 1
                aux += mapping(table)

        def transition(x):
            flags = int(x.DontAdvance)
            action = ''
            if sub.MorphType == 2:
                flags |= int(x.SetComponent) << 1
                action = word(len(x.Actions))
                for item in x.Actions:
                    action += signed(item.GlyphIndexDelta, 3) + pack(int(item.Store), 1)
            elif sub.MorphType == 1:
                flags |= int(x.SetMark) << 1
                action = pack(offsets[x.MarkIndex], 3) + pack(offsets[x.CurrentIndex], 3)
            elif sub.MorphType == 0:
                assert x.Verb in (0, 2)
                flags |= int(x.MarkFirst) << 1 | int(x.MarkLast) << 2 | int(x.Verb == 2) << 3
            else:
                assert sub.MorphType == 5 and not x.MarkedInsertionAction
                assert not x.CurrentInsertBefore
                action = word(len(x.CurrentInsertionAction)) + ''.join(word(gid(g)) for g in x.CurrentInsertionAction)
            return word(x.NewState) + pack(flags, 1) + action

        classes = sorted((gid(g), c) for g, c in t.GlyphClasses.items())
        data = word(len(classes)) + ''.join(word(g) + word(c) for g, c in classes)
        actions = {}
        cells = []
        size = 0
        for state in t.States:
            for i in range(t.GlyphClassCount):
                action = transition(state.Transitions[i])
                if action not in actions:
                    actions[action] = size
                    size += len(action)
                cells.append(pack(actions[action], 3))
        return data + word(t.GlyphClassCount) + pack(len(cells) * 3, 4) + pack(size, 3) + ''.join(cells) + ''.join(actions) + aux

    result = []
    for chain in font['morx'].table.MorphChain:
        for sub in chain.MorphSubtable:
            if chain.DefaultFlags & sub.SubFeatureFlags:
                assert sub.ProcessingOrder == 'LayoutOrder'
                data = machine(sub)
                result.append(pack(len(data) + 5, 4) + pack(sub.MorphType, 1) + data)
    return ''.join(result)


# OpenType script tags in order of preference. A font may expose a legacy
# script system as well as one with the newer syllable order.
SYSTEMS = {
    'Deva': 'dev2', 'Beng': 'bng2', 'Guru': 'gur2', 'Gujr': 'gjr2',
    'Telu': 'tel2', 'Orya': 'ory2', 'Knda': 'knd2', 'Taml': 'tml2',
    'Mymr': 'mym2', 'Nkoo': 'nko ', 'Mong': 'mong', 'Adlm': 'adlm',
}
JOINING = ('isol', 'init', 'medi', 'fina')
STAGES = ('ccmp', 'nukt', 'akhn', 'rphf', 'pref', 'blwf', 'rkrf', 'half', 'pstf', 'vatu',
          'cjct', *JOINING, 'rlig', 'pres', 'abvs', 'blws', 'psts', 'haln', 'calt', 'rclt', 'liga', 'clig')


def features(font, system, kind, order):
    if kind not in font:
        return []
    table = font[kind].table
    systems = {s.ScriptTag: s.Script.DefaultLangSys for s in table.ScriptList.ScriptRecord}
    lang = systems.get(system) or systems.get('DFLT')
    if not lang:
        return []
    active = [table.FeatureList.FeatureRecord[i] for i in lang.FeatureIndex]
    return list(dict.fromkeys((i, tag if tag in JOINING or tag in ('half', 'rphf') else '')
                              for tag in order for f in active if f.FeatureTag == tag
                              for i in f.Feature.LookupListIndex))


def contexts(s, chained, all_glyphs):
    """Turn every contextual format into lists of glyph sets in text order."""
    if s.Format == 3:
        yield ([c.glyphs for c in getattr(s, 'BacktrackCoverage', [])],
               [c.glyphs for c in s.InputCoverage] if chained else [c.glyphs for c in s.Coverage],
               [c.glyphs for c in getattr(s, 'LookAheadCoverage', [])], s.SubstLookupRecord)
        return
    prefix = 'Chain' if chained else ''
    family = prefix + ('SubRule' if s.Format == 1 else 'SubClass')
    def groups(name):
        if s.Format == 1:
            return lambda g: [g]
        defs = getattr(getattr(s, name + 'ClassDef'), 'classDefs', {})
        rows = {}
        for g in all_glyphs:
            rows.setdefault(defs.get(g, 0), []).append(g)
        return lambda k: rows.get(k, [])
    inputs = groups('Input' if chained else '')
    if chained:
        back, ahead = groups('Backtrack'), groups('LookAhead')
    for i, group in enumerate(getattr(s, family + 'Set')):
        if group is None:
            continue
        first = [s.Coverage.glyphs[i]] if s.Format == 1 else set(inputs(i)).intersection(s.Coverage.glyphs)
        for r in getattr(group, family + ('Rule' if s.Format == 2 else '')):
            yield ([back(g) for g in getattr(r, 'Backtrack', [])],
                   [first] + [inputs(g) for g in (r.Input if chained or s.Format == 1 else r.Class)],
                   [ahead(g) for g in getattr(r, 'LookAhead', [])], r.SubstLookupRecord)


def layout_system(font, tags):
    # A face with a single script system needs no entry in SYSTEMS.
    # Prefer the exact script tag, then the default script.
    active = {s.ScriptTag for kind in ('GSUB', 'GPOS') if kind in font
              for s in font[kind].table.ScriptList.ScriptRecord if s.Script.DefaultLangSys}
    for tag in sorted(tags, key=lambda t: (t not in SYSTEMS, t)):
        key = SYSTEMS.get(tag, tag.lower())
        if key in active:
            return key
    others = active - {'DFLT', 'latn'}
    if len(others) == 1:
        return next(iter(others))
    return 'DFLT'


def substitutions(font, system, pack):
    """Compile the reachable GSUB graph. A coverage is either one id or
    a reference to a shared sorted set. All references are table-relative.
    """
    gid = font.getGlyphID
    def word(n):
        return pack(n, 2)
    def ptr(n):
        return pack(n, 4)
    def byte(n):
        return pack(n, 1)
    def seq(names):
        return byte(len(names)) + ''.join(word(gid(g)) for g in names)

    entries = features(font, system, 'GSUB', STAGES)
    lookups = font['GSUB'].table.LookupList.Lookup if entries else []
    pool = []
    size = 0
    offsets = {}
    def intern(s):
        nonlocal size
        if s not in offsets:
            offsets[s] = size
            pool.append(s)
            size += len(s)
        return offsets[s]

    def cover(names):
        ids = sorted(map(gid, names))
        if len(ids) == 1:
            return ptr(ids[0])
        return ptr(4096 + intern(word(len(ids)) + ''.join(map(word, ids))))

    def rules(kind, s):
        if kind in (1, 2):
            for a, b in s.mapping.items():
                yield [[], [[a]], [], seq([b] if kind == 1 else b)]
        elif kind == 3:
            for a, alternates in s.alternates.items():
                yield [[], [[a]], [], seq(alternates[:1])]
        elif kind == 4:
            for a, ligatures in s.ligatures.items():
                for lig in ligatures:
                    yield [[], [[a]] + [[c] for c in lig.Component], [], seq([lig.LigGlyph])]
        elif kind in (5, 6):
            for back, inputs, ahead, records in contexts(s, kind == 6, font.getGlyphOrder()):
                yield [back, inputs, ahead, byte(len(records)) + ''.join(byte(r.SequenceIndex) + lookup(r.LookupListIndex) for r in records)]
        elif kind == 8:
            for a, b in zip(s.Coverage.glyphs, s.Substitute, strict=True):
                yield [[c.glyphs for c in s.BacktrackCoverage], [[a]], [c.glyphs for c in s.LookAheadCoverage], seq([b])]
        else:
            raise ValueError(kind)

    compiled = {}
    def lookup(i):
        if i in compiled:
            return compiled[i]
        item = lookups[i]
        kind = item.LookupType
        data = []
        for sub in item.SubTable:
            for back, inputs, ahead, replacement in rules(kind, sub):
                row = byte(len(back)) + byte(len(inputs)) + byte(len(ahead))
                row += ''.join(map(cover, back + inputs + ahead)) + replacement
                data.append(word(len(row) + 2) + row)
        compiled[i] = ptr(intern(byte(kind) + pack(item.LookupFlag, 3) + word(len(data)) + ''.join(data)))
        return compiled[i]
    tags = ('', *JOINING, 'half', 'rphf')
    plan = ''.join(byte(tags.index(tag)) + lookup(i) for i, tag in entries)
    gdef = font.get('GDEF')
    classes = gdef.table.GlyphClassDef.classDefs if gdef and gdef.table.GlyphClassDef else {}
    marks = gdef.table.MarkAttachClassDef.classDefs if gdef and gdef.table.MarkAttachClassDef else {}
    props = ''.join(byte(classes.get(g, 0)) + byte(marks.get(g, 0)) for g in font.getGlyphOrder())
    return word(len(entries)) + plan + word(len(props)) + props + ''.join(pool)


def positioning(font, system, pack, signed):
    """Keep the two ends of each mark attachment separate. The anchor
    difference is rounded at engraving size, not at generation time.
    """
    gid = font.getGlyphID
    def word(n):
        return pack(n, 2)
    def anchor(a):
        return signed(a.XCoordinate, 3) + signed(a.YCoordinate, 3)
    def records(rows):
        return word(len(rows)) + ''.join(word(key) + data for key, data in sorted(rows))

    blocks = []
    for i, _ in features(font, system, 'GPOS', ('dist', 'kern', 'abvm', 'blwm', 'mark', 'mkmk')):
        lookup = font['GPOS'].table.LookupList.Lookup[i]
        k = lookup.LookupType
        for s in lookup.SubTable:
            if k in (4, 6):
                if k == 4:
                    marks, sources = s.MarkArray.MarkRecord, s.MarkCoverage.glyphs
                    bases, targets = s.BaseArray.BaseRecord, s.BaseCoverage.glyphs
                else:
                    marks, sources = s.Mark1Array.MarkRecord, s.Mark1Coverage.glyphs
                    bases, targets = s.Mark2Array.Mark2Record, s.Mark2Coverage.glyphs
                for cls in range(s.ClassCount):
                    m = [(gid(g), anchor(v.MarkAnchor)) for g, v in zip(sources, marks) if v.Class == cls]
                    b = []
                    for g, v in zip(targets, bases):
                        a = (v.BaseAnchor if k == 4 else v.Mark2Anchor)[cls]
                        if a:
                            b.append((gid(g), anchor(a)))
                    if m and b:
                        blocks.append((k, records(m) + records(b)))
            elif k == 2:
                pairs = {}
                if s.Format == 1:
                    for g, group in zip(s.Coverage.glyphs, s.PairSet):
                        for pair in group.PairValueRecord:
                            advance = getattr(pair.Value1, 'XAdvance', 0)
                            if advance:
                                pairs[gid(g), gid(pair.SecondGlyph)] = advance
                else:
                    right = {}
                    for g in font.getGlyphOrder():
                        right.setdefault(s.ClassDef2.classDefs.get(g, 0), []).append(gid(g))
                    for g in s.Coverage.glyphs:
                        row = s.Class1Record[s.ClassDef1.classDefs.get(g, 0)]
                        for j, pair in enumerate(row.Class2Record):
                            advance = getattr(pair.Value1, 'XAdvance', 0)
                            if advance:
                                for b in right.get(j, []):
                                    pairs[gid(g), b] = advance
                if pairs:
                    data = ''.join(word(a) + word(b) + signed(v, 3) for (a, b), v in sorted(pairs.items()))
                    blocks.append((k, pack(len(pairs), 3) + data))
    return ''.join(pack(len(data) + 5, 4) + pack(k, 1) + data for k, data in blocks)
