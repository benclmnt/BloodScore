#!/usr/bin/env python3
"""Every difference between two drawdata files, grouped so it can be triaged: by kind of primitive (SMuFL glyph name,
text, line, path), with counts and the first pages where it differs.

    tools/ddsum.py REF.json CUR.json [-n N]

Pages are compared primitive by primitive in drawing order. A page with a different number of primitives is reported
as such (missing or extra elements); its primitives are not paired up. Exit status 0 when nothing differs.
"""
import collections, json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GLYPHS = {}
names = os.path.join(os.path.dirname(os.popen(f"git -C '{ROOT}' rev-parse --path-format=absolute --git-common-dir").read().strip()),
                     "reference/src/fonts/smufl/glyphnames.json")
if os.path.exists(names):
    GLYPHS = {int(v["codepoint"][2:], 16): k for k, v in json.load(open(names)).items()}
INK = ("paths", "polygons", "texts", "pixmaps")


def label(d):
    for t in d.get("texts", []):
        s = t["text"]
        if s and all(ord(c) >= 0xE000 for c in s):
            return "glyph " + " ".join(GLYPHS.get(ord(c), "U+%04X" % ord(c)) for c in s)
        return "text"
    for p in d.get("polygons", []):
        n = len(p["polygon"])
        return "line" if n == 2 else "polygon %d points" % n
    for p in d.get("paths", []):
        return "path %d elements" % len(p["path"]["elements"])
    return "pixmap" if d.get("pixmaps") else "other"


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("-n")]
    top = int(next((a[2:] for a in sys.argv[1:] if a.startswith("-n")), "25") or 25)
    a, b = (json.load(open(p)) for p in args[:2])
    pa = [(c["a_name"], c.get("datas", [])) for c in a["item"]["children"]]
    pb = dict((c["a_name"], c.get("datas", [])) for c in b["item"]["children"])
    total = sum(len(d) for _, d in pa)
    kinds, pages, counts = collections.Counter(), collections.defaultdict(list), []
    if len(pa) != len(pb):
        print("page count: %d in the reference, %d here" % (len(pa), len(pb)))
    for page, da in pa:
        db = pb.get(page)
        if db is None:
            counts.append((page, len(da), 0)); continue
        if len(da) != len(db):
            counts.append((page, len(da), len(db))); continue
        for x, y in zip(da, db):
            if any(x.get(k) != y.get(k) for k in INK):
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
