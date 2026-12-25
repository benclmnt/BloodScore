# SPDX-License-Identifier: MIT
"""DrawData page-coordinate gate regression tests. Run: uv run tools/test_drawdiff.py"""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


def drawing(dashed=False):
    # As in cross-4, polygons use the state's pen, paths carry their own.
    pen = dict(style=1, color="#000000", width=4, capStyle=0, joinStyle=64, dashPattern=[])
    if dashed:
        pen.update(style=6, dashPattern=[1000, 1000])
    brush = dict(style=0, color="#000000")
    state = dict(pen=pen, brush=brush, font={}, transform=[1000, 0, 0, 0, 1000, 0, 60000, 30000, 1000])
    path = dict(mode=0, pen=pen.copy(), brush=brush, path=dict(elements=[[0, 0, 0], [1, 120000, 0]], fillRule=0))
    poly = dict(mode=3, polygon=[[0, 20000], [120000, 20000]])
    return dict(item=dict(a_name="page_0", datas=[dict(state=1, paths=[path], polygons=[poly])]), states={"1": state})


class DrawDiff(unittest.TestCase):
    def check(self, a, b, expected):
        with tempfile.TemporaryDirectory() as tmp:
            ref, cur = Path(tmp) / "ref.json", Path(tmp) / "cur.json"
            ref.write_text(json.dumps(a))
            cur.write_text(json.dumps(b))
            result = subprocess.run([sys.executable, "-I", Path(__file__).with_name("drawdiff.py"), "--check", ref, cur],
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, int(bool(expected)), result.stderr)
            self.assertFalse(result.stderr)
            self.assertEqual(bool(result.stdout), bool(expected))
            self.assertIn(expected, result.stdout)

    def test_stroke(self):
        self.check(drawing(), drawing(), "")
        for kind in ("poly", "path"):
            for field, value in (("capStyle", 32), ("joinStyle", 128), ("dashPattern", [2000, 1000])):
                with self.subTest(kind=kind, field=field):
                    dashed = field == "dashPattern"
                    a, b = drawing(dashed), drawing(dashed)
                    source = b["states"]["1"] if kind == "poly" else b["item"]["datas"][0]["paths"][0]
                    source["pen"][field] = value
                    self.check(a, b, kind)

    def test_transform_and_multiplicity(self):
        b = drawing()
        b["states"]["1"]["transform"][7] += 1
        self.check(drawing(), b, "30.001000")
        b = drawing()
        b["item"]["datas"] *= 2
        self.check(drawing(), b, "+ 1 x")


if __name__ == "__main__":
    unittest.main()
