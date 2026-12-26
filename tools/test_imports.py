#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""tools/imports.py with programs that fail: only what a run that ended well has drawn counts."""
import contextlib, io, os, sys, tempfile, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import imports

# Draws two pages of every file but those named after what goes wrong with them; `sick` ones only do in the program SICK.
PROGRAM = """#!/usr/bin/env python3
import json, os, signal, sys, time
bad = 0
if "--version" in sys.argv: sys.exit(os.environ.get("SICK") == "all")
for job in json.load(open(sys.argv[-1])):
    name = os.path.basename(job["in"]).split("-")[0]
    if name == "sick": name = "exits" if os.environ.get("SICK") in sys.argv[0] else "good"
    if name == "nothing": bad = 23; continue
    if name == "crashes": os.kill(os.getpid(), signal.SIGKILL)
    for page in (1, 2):
        open(job["out"].replace(".svg", f"-{page}.svg"), "w").write(f"<path class=\\"Note\\"/> page {page}")
        if page == 1 and name == "half": bad = 23; break
        if page == 1 and name == "exits": sys.exit(1)
        if page == 1 and name == "dies": os.kill(os.getpid(), signal.SIGKILL)
        if page == 1 and name == "hangs": time.sleep(60)
sys.exit(bad)
"""


class Imports(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory(); self.addCleanup(self.dir.cleanup)
        imports.PATIENCE, imports.CACHE = 1, self.dir.name + "/cache"
        for name in ("theirs", "ours"):
            with open(f"{self.dir.name}/{name}", "w") as f: f.write(PROGRAM)
            os.chmod(f"{self.dir.name}/{name}", 0o755)
        imports.MSCORE, imports.BSCORE = self.dir.name + "/theirs", self.dir.name + "/ours"
        os.environ["SICK"] = "neither"

    def paths(self, *names):
        out = []
        for i, name in enumerate(names):
            out.append(f"{self.dir.name}/{name}-{i}.xml")
            with open(out[-1], "w") as f: f.write(str(i))
        return out

    def drawn(self, *names):
        with tempfile.TemporaryDirectory() as t:
            whole = imports.draw(imports.MSCORE, self.paths(*names), t)
            for n in range(len(names)): self.assertEqual(sum(imports.pages(f"{t}/{n}").values()), 2 if n in whole else 0)
            return whole

    def test_failures(self):
        for bad in ("nothing", "crashes", "half", "exits", "dies", "hangs"):
            for names in ([bad], [bad, "good"], ["good", bad], ["good", "good", bad, "good", bad, bad, "good"]):
                with self.subTest(names): self.assertEqual(self.drawn(*names), {i for i, n in enumerate(names) if n == "good"})

    def test_program_that_never_runs(self):
        os.environ["SICK"] = "all"
        with self.assertRaises(SystemExit): self.drawn("good")

    def run_main(self, paths):
        sys.argv, said = ["imports.py"] + paths, io.StringIO()
        with contextlib.redirect_stdout(said): status = imports.main()
        return status, said.getvalue()

    def test_reference_fails(self):
        os.environ["SICK"] = "theirs"
        paths = self.paths("good", "sick")
        status, said = self.run_main(paths)
        self.assertIn("1 of 1 the same; MuseScore made nothing of 1: sick-1.xml", said)
        self.assertFalse(os.path.exists(imports.kept(paths[1])))
        # Once it works again, its pages are there.
        os.environ["SICK"] = "neither"
        self.assertEqual(self.run_main(paths), (0, "2 of 2 the same; MuseScore made nothing of 0: \n"))

    def test_ours_fails(self):
        os.environ["SICK"] = "ours"
        status, said = self.run_main(self.paths("good", "sick"))
        self.assertEqual((status, said), (1, "sick-1.xml: ours failed\n1 of 2 the same; MuseScore made nothing of 0: \n"))


if __name__ == "__main__": unittest.main()
