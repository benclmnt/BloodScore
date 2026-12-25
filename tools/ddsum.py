#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Every difference between two drawdata files, grouped so it can be triaged: by kind of primitive (SMuFL glyph name,
text, line, path), with counts and the first pages where it differs.

    tools/ddsum.py REF.json CUR.json [-n N]

Pages are compared primitive by primitive in drawing order, each at its absolute position (state transform applied)
with its font, pen and brush (tools/drawdiff.py's primitives), so a change in state alone shows too. A page with a different number of primitives is reported
as such (missing or extra elements); its primitives are not paired up. Exit status 0 when nothing differs.
"""
import collections, json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GLYPHS = {}
names = os.path.join(os.path.dirname(os.popen(f"git -C '{ROOT}' rev-parse --path-format=absolute --git-common-dir").read().strip()),
                     "reference/src/fonts/smufl/glyphnames.json")
if os.path.exists(names):
    GLYPHS = {int(v["codepoint"][2:], 16): k for k, v in json.load(open(names)).items()}


sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from drawdiff import primitives   # W3's: each primitive at its absolute position, with font, pen and brush


def label(p):
    key = p[0]
    kind = key[1]
    if kind == "text":
        s = key[2]
        if s and all(ord(c) >= 0xE000 for c in s):
            return "glyph " + " ".join(GLYPHS.get(ord(c), "U+%04X" % ord(c)) for c in s)
        return "text"
    if kind == "poly":
        return "line" if key[3] == 2 else "polygon %d points" % key[3]
    if kind == "path":
        return "path %d elements" % len(key[3])
    return kind


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("-n")]
    top = int(next((a[2:] for a in sys.argv[1:] if a.startswith("-n")), "25") or 25)
    a, b = (json.load(open(p)) for p in args[:2])
    pa, pb = collections.defaultdict(list), collections.defaultdict(list)
    for p in primitives(a): pa[p[0][0]].append(p)
    for p in primitives(b): pb[p[0][0]].append(p)
    total = sum(len(v) for v in pa.values())
    kinds, pages, counts = collections.Counter(), collections.defaultdict(list), []
    order = lambda p: int(p.split("_")[1]) if p.startswith("page_") else -1
    if len(pa) != len(pb):
        print("pages with ink: %d in the reference, %d here" % (len(pa), len(pb)))
    for page in sorted(set(pa) | set(pb), key=order):
        da, db = pa.get(page, []), pb.get(page, [])
        if len(da) != len(db):
            counts.append((page, len(da), len(db))); continue
        # In drawing order: same kind, font, pen and brush (key) and the same absolute coordinates, exactly.
        for x, y in zip(da, db):
            if x[0] != y[0] or x[1] != y[1]:
                k = label(x); kinds[k] += 1
                if len(pages[k]) < 5 and page not in pages[k]:
                    pages[k].append(page)
    differing = sum(kinds.values())
    for page, n, m in counts:
        print("%s: %d primitives in the reference, %d here (missing or extra elements)" % (page, n, m))
    print("%d of %d primitives differ, on pages with the same primitives; by kind:" % (differing, total))
    for k, n in kinds.most_common(top):
        print("  %7d  %-40s first on %s" % (n, k, ", ".join(p.replace("page_", "p") for p in pages[k])))
    sys.exit(1 if differing or counts or len(pa) != len(pb) else 0)


main()
