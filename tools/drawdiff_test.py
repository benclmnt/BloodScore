# SPDX-License-Identifier: MIT
"""Tests for drawdiff.within (compare.sh's last-digit gate). Run: python3 tools/drawdiff_test.py (after changing drawdiff.within)"""
import io, json, os, sys, tempfile, contextlib

sys.path.insert(0, sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.abspath(__file__)))
import drawdiff

FONT = {"family": "Edwin", "weight": 50, "italic": False, "pointSize": 40.32}
PEN = {"style": 1, "color": "#000000", "capStyle": 0, "joinStyle": 0, "dashPattern": [], "width": 2.772}
BRUSH = {"style": 1, "color": "#000000"}


def doc(texts=(), paths=(), scale=1000, size=40.32, width=2.772):
    font = dict(FONT, pointSize=size)
    pen = dict(PEN, width=width)
    state = {"transform": [scale, 0, 0, 0, scale, 0, 0, 0, 1000], "font": font, "pen": pen, "brush": BRUSH}
    datas = [{"state": 1, "texts": [{"flags": 0, "point": [x, y], "text": t} for t, x, y in texts]}]
    for pts in paths:
        els = [[0, pts[0][0], pts[0][1]]] + [[1, x, y] for x, y in pts[1:]]
        datas.append({"state": 1, "paths": [{"mode": 2, "pen": pen, "brush": BRUSH,
                                              "path": {"elements": els, "fillRule": 0}}]})
    return {"item": {"a_name": "target", "children": [{"a_name": "page_0", "datas": datas, "children": []}]},
            "states": {"1": state}}


def run(r, c):
    d = tempfile.mkdtemp()
    pr, pc = os.path.join(d, "r.json"), os.path.join(d, "c.json")
    json.dump(r, open(pr, "w")); json.dump(c, open(pc, "w"))
    with contextlib.redirect_stdout(io.StringIO()):
        return drawdiff.within(pr, pc, 0.001)


cases = [
    ("identical", doc([("A", 100000, 5)]), doc([("A", 100000, 5)]), True),
    ("one stored unit at x=100000 (review)", doc([("A", 100000, 5)]), doc([("A", 100001, 5)]), True),
    ("one stored unit at x=0", doc([("A", 0, 5)]), doc([("A", 1, 5)]), True),
    ("two stored units", doc([("A", 100000, 5)]), doc([("A", 100002, 5)]), False),
    ("shifted pair [0,1] -> [1,2] (review)", doc([("A", 0, 0), ("A", 1, 0)]), doc([("A", 1, 0), ("A", 2, 0)]), True),
    ("shifted run of five", doc([("A", i, 0) for i in range(5)]), doc([("A", i + 1, 0) for i in range(5)]), True),
    ("permuted and duplicated", doc([("A", 3, 0), ("A", 1, 0), ("A", 1, 0)]), doc([("A", 1, 0), ("A", 2, 0), ("A", 4, 0)]), True),
    ("font size 40.32 -> 40.3209 (review)", doc([("A", 0, 0)]), doc([("A", 0, 0)], size=40.3209), False),
    ("glyph scale 1 -> 1.001 (review)", doc([("A", 0, 0)]), doc([("A", 0, 0)], scale=1001), False),
    ("pen width changed", doc(paths=[[(0, 0), (1000, 0)]]), doc(paths=[[(0, 0), (1000, 0)]], width=2.773), False),
    ("path point off by one unit", doc(paths=[[(0, 0), (1000, 0)]]), doc(paths=[[(0, 1), (1000, 0)]]), True),
    ("path point off by two units", doc(paths=[[(0, 0), (1000, 0)]]), doc(paths=[[(0, 2), (1000, 0)]]), False),
    ("one more primitive", doc([("A", 0, 0)]), doc([("A", 0, 0), ("A", 9, 9)]), False),
    ("other glyph", doc([("A", 0, 0)]), doc([("B", 0, 0)]), False),
]
bad = 0
for name, r, c, want in cases:
    got = run(r, c)
    print("ok  " if got == want else "FAIL", name, "->", "pass" if got else "fail")
    bad += got != want
sys.exit(1 if bad else 0)
