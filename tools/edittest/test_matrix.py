# SPDX-License-Identifier: MIT
import contextlib
import io
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import matrix
from grid import Grid


class Tests(unittest.TestCase):
    def test_corrupt_log_is_not_a_pass(self):
        valid = "BEGIN 0\nSNAP " + "a" * 64 + "\nOK 0\n"
        for log in ("", valid + valid, valid.replace("OK 0", ""), valid.replace("a", "x"),
                    valid.replace("BEGIN 0", "BEGIN 1"), "BEGIN 0\nOK 0"):
            with self.assertRaises(ValueError):
                matrix.parse(log, [["edit"]])
        self.assertEqual(matrix.parse(valid, [["edit"]]), [matrix.Result(("a" * 64,), "")])

    def test_failed_or_different_result_prints_a_runnable_replay(self):
        clean = matrix.Result(("same",), "")
        for result in (matrix.Result(("different",), ""), matrix.Result(("same",), "FAIL lost Note")):
            with tempfile.TemporaryDirectory() as tmp, patch.object(matrix, "OUT", Path(tmp)), \
                    patch.object(matrix, "inputs", return_value=[(Path("one note.mscx"), "")]), \
                    patch.object(matrix, "plans", return_value=["select-all-action voice-2"]), \
                    patch.object(matrix, "batch", side_effect=[[clean], [result]]), \
                    contextlib.redirect_stderr(io.StringIO()) as err, contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(matrix.run("previous", "candidate"), 1)
                self.assertIn("candidate --replay", err.getvalue())
                self.assertIn("'one note.mscx'", err.getvalue())
                self.assertEqual((Path(tmp) / "one note-0.edit").read_text(), "case select-all-action voice-2\n")

    def test_even_identical_contract_failures_block_landing(self):
        failed = matrix.Result(("same",), "FAIL lost Lyrics")
        with tempfile.TemporaryDirectory() as tmp, patch.object(matrix, "OUT", Path(tmp)), \
                patch.object(matrix, "inputs", return_value=[(Path("linked-lyrics.mscx"), "")]), \
                patch.object(matrix, "plans", return_value=["copy-paste 1 1 2"]), \
                patch.object(matrix, "batch", return_value=[failed]), \
                contextlib.redirect_stderr(io.StringIO()), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(matrix.run("previous", "candidate"), 1)

    def test_repeat_selects_both_sources_of_staff_specific_marks(self):
        self.assertIn("range-action 1 1 0 - repeat-sel", list(matrix.plans()))

    def test_fuzz_grid_includes_fixed_actions_without_a_sample(self):
        grid = Grid()
        grid.include_fixed_actions()
        self.assertTrue({"copy-paste", "voice-x34", "voice-1", "pitch-up", "reset-groupings",
                         "action://notation/delete"}.issubset(grid.hits))

    def test_grid_includes_unseen_kinds_and_commands_without_changes(self):
        grid = Grid()
        grid.read("KINDS Lyrics Fingering")
        grid.read("COVER voice-2 1/Lyrics 1/Lyrics 2/Fingering")
        grid.read("COVER pitch-up ")
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()) as stream:
            path = Path(tmp) / "coverage.tsv"
            grid.report(path)
            self.assertIn("Lyrics\tlinked-standard\t0\t1", path.read_text())
            self.assertIn("Fingering\tpart\t0\t0", path.read_text())
            self.assertIn("2/16 changed", stream.getvalue())
            self.assertIn("EMPTY part Fingering,Lyrics all", stream.getvalue())


if __name__ == "__main__":
    unittest.main()
