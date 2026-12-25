#!/usr/bin/env python3
"""Tests of what tools/plain.py takes for converted. Exit 0 if they pass."""
import argparse, json, pathlib, sys, tempfile, unittest

import plain

# Writes two pages of every score and ends well, but of `short` only the first page, `how` it is told.
CONVERTER = """#!/usr/bin/env python3
import json, sys, time
for job in json.load(open(sys.argv[-1])):
    for out in job["out"]:
        stem, ext = out.rsplit(".", 1)
        for page in 1, 2:
            open(f"{stem}-{page}.{ext}", "w").write(str(page))
            if "short" in job["in"] and ext == "png": HOW
"""


class Conversions(unittest.TestCase):
    def convert(self, how, formats):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = pathlib.Path(tmp)
            tool = tmp / "tool"
            tool.write_text(CONVERTER.replace("HOW", how))
            tool.chmod(0o755)
            folder = tmp / "out"
            late = plain.in_batches(tool, folder, [(tmp / n, n) for n in ("a", "short", "b", "c")], formats)
            self.assertEqual([f for f in folder.iterdir() if f.name.startswith(".")], [])
            return late, {(n, f): len(plain.written(folder, n, f)) for n in ("a", "short", "b", "c") for f in formats}

    def test_a_score_whose_pages_break_off_has_none(self):
        late, made = self.convert("sys.exit(1)", ["svg", "png"])
        self.assertEqual(late, set())
        self.assertEqual(made, {(n, f): 0 if (n, f) == ("short", "png") else 2 for n in ("a", "short", "b", "c") for f in ("svg", "png")})

    def test_neither_when_it_takes_too_long(self):
        run = plain.subprocess.run
        plain.subprocess.run = lambda *a, timeout, **k: run(*a, timeout=2, **k)
        try: late, made = self.convert("time.sleep(60)", ["png"])
        finally: plain.subprocess.run = run
        self.assertEqual(late, {("short", "png")})
        self.assertEqual([made[n, "png"] for n in ("a", "short", "b", "c")], [2, 0, 2, 2])

    def test_formats_are_known_ones(self):
        self.assertEqual(plain.formats_of("svg,mscx"), ["svg", "mscx"])
        for bad in ("/tmp/x", "../x", "svg,", "", "mscx,.."):
            with self.assertRaises(argparse.ArgumentTypeError): plain.formats_of(bad)


if __name__ == "__main__":
    unittest.main()
