#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Tests of what tools/plain.py takes for converted. Exit 0 if they pass."""
import argparse, base64, io, json, pathlib, sys, tempfile, unittest, unittest.mock, zipfile

import parts, plain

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
        self.assertEqual(late, {("short", "png"): "refused"})
        self.assertEqual(made, {(n, f): 0 if (n, f) == ("short", "png") else 2 for n in ("a", "short", "b", "c") for f in ("svg", "png")})

    def test_neither_when_it_takes_too_long(self):
        run = plain.subprocess.run
        plain.subprocess.run = lambda *a, timeout, **k: run(*a, timeout=2, **k)
        try: late, made = self.convert("time.sleep(60)", ["png"])
        finally: plain.subprocess.run = run
        self.assertEqual(late, {("short", "png"): "late"})
        self.assertEqual([made[n, "png"] for n in ("a", "short", "b", "c")], [2, 0, 2, 2])

    def test_a_killed_or_missing_converter_refuses_nothing(self):
        for how in "import os; os.kill(os.getpid(), 9)", "open(f'{stem}-{page}.{ext}', 'w')", "import os; page == 2 and os.remove(f'{stem}-1.{ext}')":
            late, made = self.convert(how, ["png"])
            self.assertEqual(late, {("short", "png"): "broken"})
            self.assertEqual([made[n, "png"] for n in ("a", "short", "b", "c")], [2, 0, 2, 2])

    def test_only_two_refusals_are_noted(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp, tool, cache = pathlib.Path(tmp), plain.MSCORE, plain.CACHE
            tries = tmp / "tries"
            try:
                plain.MSCORE, plain.CACHE = tmp / "tool", tmp
                for first, second, noted in ("exit 40", "exit 40", True), ("exit 40", "kill -9 $$", False), ("kill -9 $$", "exit 40", False), ("exit 0", "exit 0", False), (None, None, False):
                    if first:
                        plain.MSCORE.write_text(f'#!/bin/bash\nif [ -e "{tries}" ]; then {second}; fi; touch "{tries}"; {first}\n')
                        plain.MSCORE.chmod(0o755)
                    else: plain.MSCORE.unlink()
                    tries.unlink(missing_ok=True)
                    plain.references([(tmp / "a", "a")], ["pdf"])
                    self.assertEqual((tmp / "a.pdf.none").exists(), noted, (first, second))
                    (tmp / "a.pdf.none").unlink(missing_ok=True)
            finally: plain.MSCORE, plain.CACHE = tool, cache

    def test_pages_are_all_there_and_none_is_empty(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = pathlib.Path(tmp)
            (tmp / "n-1.svg").write_text("x")
            self.assertEqual(len(plain.written(tmp, "n", "svg")), 1)
            (tmp / "n-3.svg").write_text("x")
            self.assertEqual(plain.written(tmp, "n", "svg"), [])
            (tmp / "n-2.svg").write_text("")
            self.assertEqual(plain.written(tmp, "n", "svg"), [])
            (tmp / "n-2.svg").write_text("x")
            self.assertEqual([f.name for f in plain.written(tmp, "n", "svg")], ["n-1.svg", "n-2.svg", "n-3.svg"])
            (tmp / "n.pdf").write_text("")
            self.assertEqual(plain.written(tmp, "n", "pdf"), [])

    def test_lines_that_look_like_the_head_of_a_diff_count(self):
        self.assertEqual(plain.delta(["--"], ["++"]), ["---", "+++"])
        self.assertEqual(plain.delta(["++", "a"], ["--", "a"]), ["-++", "+--"])
        self.assertEqual(plain.delta(["a", "@@"], ["a"]), ["-@@"])

    def test_formats_are_known_ones(self):
        self.assertEqual(plain.formats_of("svg,mscx"), ["svg", "mscx"])
        for bad in ("/tmp/x", "../x", "svg,", "", "mscx,.."):
            with self.assertRaises(argparse.ArgumentTypeError): plain.formats_of(bad)


class Parts(unittest.TestCase):
    def make(self, script):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = pathlib.Path(tmp)
            part = io.BytesIO()
            with zipfile.ZipFile(part, "w") as z:
                z.writestr("p.mscx", "x")
                z.writestr("score_style.mss", "x")
            (tmp / "json").write_text(json.dumps({"partsBin": [base64.b64encode(part.getvalue()).decode()]}))
            (tmp / "score").write_text("score")
            if script is not None:
                (tmp / "tool").write_text(f'#!/bin/bash\ncp "{tmp}/json" "$4"\n{script}\n')
                (tmp / "tool").chmod(0o755)
            return parts.make(tmp / "tool", tmp / "score", tmp)

    def test_only_a_process_that_ends_well_makes_parts(self):
        for script, want in ("", 1), ("exit 40", "refused"), ("kill -9 $$", "broken"), ('echo x > "$4"', "broken"), (None, "broken"):
            self.assertEqual(self.make(script), want, script)

    # `--draw` with stand-ins that write this and end so, twice, maybe with this in the cache; then how many references there are.
    def draw(self, theirs, ours, cached=None):
        good = '{"item": {"children": [1]}, "states": {}}'
        with tempfile.TemporaryDirectory() as tmp:
            tmp = pathlib.Path(tmp)
            (tmp / "score.mscx").write_text("score")
            for name, (text, end) in ("mscore", theirs), ("bscore", ours):
                (tmp / name).write_text(f"#!/bin/bash\nfor f in \"$4\"/*; do echo '{good if text is None else text}' > \"$6/$(basename \"$f\" .mscz).json\"; done\n{end}\n")
                (tmp / name).chmod(0o755)
            with unittest.mock.patch.multiple(parts, ROOT=tmp, CACHE=tmp / "cache/parts", MSCORE=tmp / "mscore", BSCORE=tmp / "bscore", reference=lambda s: 1):
                parts.CACHE.mkdir(parents=True)
                name = f"{plain.key(tmp / 'score.mscx')}@0"
                for ext in "mscx", "mss": (parts.CACHE / f"{name}.{ext}").write_text("x")
                if cached is not None:
                    (tmp / "cache/partsdraw").mkdir()
                    (tmp / "cache/partsdraw" / f"{name}.json").write_text(cached)
                how = [parts.draw([tmp / "score.mscx"])[0][1] for _ in range(2)]
            return how, len(list((tmp / "cache/partsdraw").iterdir()))

    def test_only_programs_that_end_well_draw_parts(self):
        well, killed, empty = (None, ""), (None, "kill -9 $$"), ("{}", "")
        self.assertEqual(self.draw(well, well), (["same", "same"], 1))
        self.assertEqual(self.draw(well, killed), (["missing", "missing"], 1))
        self.assertEqual(self.draw(well, empty), (["missing", "missing"], 1))
        for theirs in killed, empty, ("", ""):
            self.assertEqual(self.draw(theirs, theirs), (["no reference", "no reference"], 0))

    def test_a_cached_reference_without_pages_is_none(self):
        well, killed, nothing = (None, ""), (None, "kill -9 $$"), ("", "")
        for cached in "", "\n", "{}", '{"item": {"children": []}}':
            self.assertEqual(self.draw(killed, nothing, cached), (["no reference", "no reference"], 0))
            self.assertEqual(self.draw(well, nothing, cached), (["missing", "missing"], 1))
            self.assertEqual(self.draw(well, well, cached), (["same", "same"], 1))


if __name__ == "__main__":
    unittest.main()
