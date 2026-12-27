# SPDX-License-Identifier: MIT
"""Exercise the batch runner with a local board and a stand-in driver."""
import contextlib
import io
from pathlib import Path
import os
import sys
import shlex
import tempfile
import time
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
os.environ.setdefault("REFERENCE", ".")
os.environ.setdefault("EDITTEST_DRIVER", "")
import batch
from findings import Finding, Reports, edit_finding


class Tests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name) / "with spaces"
        root.mkdir()
        batch.OUT = root
        self.board = root / "board.md"
        self.board.write_text("## W2 Files\n\n## W8 Editor\n")
        self.case = root / "1-0"
        self.case.mkdir()
        (self.case / "repro.edit").write_text("case undo\n")
        self.score = self.case / "score.mscx"
        self.score.write_text("seed")

    def finding(self, detail, verified=True):
        key = "undo " + " ".join(detail.split()[:3])
        (self.case / "report.txt").write_text(
            f"{key}\n{detail}\nsource input\nverified {str(verified).lower()}\n"
            "blood run edittest.main -- --replay repro.edit score.mscx\n")
        return edit_finding(self.case)

    def test_only_verified_changes_and_report_only_by_default(self):
        self.assertIsNone(self.finding("reopen lost Note", False))
        self.assertIsNone(self.finding("save-load-save bytes <Style>"))
        self.assertIsNone(self.finding("selection refused required save"))
        before = self.board.read_bytes()
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            Reports().add(self.finding("reopen lost Note"))
        self.assertEqual(self.board.read_bytes(), before)
        self.assertIn("DATA LOSS", out.getvalue())

    def test_owner_and_deduplication_across_processes(self):
        for detail in ["reopen lost Note at 1", "reopen lost Note at 2",
                       "reopen lost Tie at 1", "undo bytes"]:
            Reports(self.board).add(self.finding(detail))
        files, editor = self.board.read_text().split("## W8")
        self.assertEqual(files.count("DATA LOSS"), 2)
        self.assertEqual(editor.count("DATA LOSS"), 1)
        self.assertIn("undo bytes", editor)

    def test_layout_is_separate_and_below_open_loss_items(self):
        self.board.write_text("## W5 Elements\n- [ ] (DATA LOSS) keep\n  details\n## W8 Editor\n")
        command = shlex.join(["tools/edittest.sh", "--layout-replay", str(self.score)])
        item = Finding(5, "layout", "notehead noteheadBlack reference", "notehead", command)
        for _ in range(2):
            Reports(self.board).add(item)
        section, other = self.board.read_text().split("## W8")
        self.assertEqual(section.count("(edittest, layout)"), 1)
        self.assertLess(section.index("details"), section.index("(edittest, layout)"))
        self.assertEqual(section.count("DATA LOSS"), 1)
        self.assertNotIn("layout", other)
        copy = Path(shlex.split(section.split("`")[1])[-1])
        self.score.write_text("changed")
        self.assertEqual(copy.read_text(), "seed")

    def test_crash_is_replayed_before_filing_and_shrunk(self):
        driver = batch.OUT / "driver"
        driver.write_text("""#!/bin/sh
while read -r line; do
  echo "STEP $line"
  if [ "$line" = "case bad" ]; then exit 9; fi
done < "$2"
""")
        driver.chmod(0o700)
        batch.DRIVER = str(driver)
        steps = ["case good", "case bad"]
        reports = Reports(self.board)
        for reason in ["exit 10", "exit 9"]:
            batch.crash("1-0", self.score, steps, reason, reports, time.monotonic() + 5, 1)
            if reason == "exit 10":
                self.assertNotIn("CRASH", self.board.read_text())
        self.assertEqual((self.case / "crash.edit").read_text(), "case bad\n")
        self.assertEqual(self.board.read_text().count("(CRASH)"), 1)


if __name__ == "__main__":
    unittest.main()
