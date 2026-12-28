# SPDX-License-Identifier: MIT
"""Exercise the batch runner with a local board and a stand-in driver."""
import contextlib
import io
from pathlib import Path
import os
import sys
import shlex
import struct
import tempfile
import time
import unittest
import zipfile
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
os.environ.setdefault("REFERENCE", ".")
os.environ.setdefault("EDITTEST_DRIVER", "")
import batch
import nightly
import destinations
import mix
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

    def finding(self, detail, verified=True, action="undo"):
        key = action + " " + " ".join(detail.split()[:3])
        (self.case / "report.txt").write_text(
            f"{key}\n{detail}\nsource input\nverified {str(verified).lower()}\n"
            "blood run edittest.main -- --replay repro.edit score.mscx\n")
        return edit_finding(self.case)

    def test_nightly_keeps_plain_refusals_even_when_later_stages_pass(self):
        with patch.dict(os.environ, MSCORE="reference"), patch.object(sys, "argv", ["nightly", "--nightly", "--seed", "14"]), \
                patch.object(nightly.subprocess, "run") as run, contextlib.redirect_stdout(io.StringIO()):
            run.side_effect = [nightly.subprocess.CompletedProcess([], code) for code in (1, 0, 0, 0, 0, 0, 0, 0)]
            self.assertEqual(nightly.main(), 1)
        plain, paths, audio, filters, writes, regress, edit, layout = [call.args[0] for call in run.call_args_list]
        self.assertIn("mscz,mscx", plain)
        self.assertNotIn("-t", plain)
        self.assertTrue(set(nightly.plain.DEFAULT) <= set(plain))
        self.assertIn("big/*.musicxml", plain)
        self.assertEqual(paths[-1].name, "destinations.py")
        self.assertEqual(audio[-1].name, "mix.py")
        self.assertEqual(filters, ["blood", "test", "app/studio/save_selection_tests.blood", "app/studio/writing_tests.blood"])
        self.assertEqual(Path(run.call_args_list[3].kwargs["env"]["STUDIO_SCORES"]),
                         Path(os.environ["REFERENCE"]).resolve() / "src/vtest/scores")
        self.assertEqual(writes, ["blood", "test", "app/bscore/verify_tests.blood", "app/studio/keep_tests.blood",
                                  "pkg/edit/inserting_tests.blood", "pkg/musicxml/slurs.blood", "pkg/musicxml/tuplets.blood", "pkg/mscx/chords.blood"])
        self.assertIn("--regress", regress)
        self.assertIn("--layout", layout)
        self.assertEqual(edit[-2:], layout[-2:])
        self.assertEqual(edit[-2], "14")

    def test_archived_music_tracks_ties_on_individual_notes(self):
        first = "<Note><pitch>60</pitch><Spanner type='Tie'/></Note>"
        second = "<Note><pitch>62</pitch></Note>"

        def music(notes):
            return destinations.music(destinations.ET.fromstring(
                f"<Score><Staff><Measure><voice><Chord>{notes}</Chord></voice></Measure></Staff></Score>"))

        expected = music(first + second)
        self.assertNotEqual(expected, music(first.replace("60", "61") + second))
        self.assertNotEqual(expected, music(first.replace("Tie", "Slur") + second))
        self.assertNotEqual(expected, music(second + first))

    def test_refusal_must_preserve_project_contents_and_links(self):
        link = self.case / "link.mscx"
        link.symlink_to(self.score.name)
        for cmd in ("echo other >link.mscx", "rm link.mscx", "touch sibling.mscx",
                    "cp score.mscx copy && mv copy score.mscx", "ln -s score.mscx copy && mv copy link.mscx"):
            link.unlink(missing_ok=True)
            link.symlink_to(self.score.name)
            with self.assertRaisesRegex(ValueError, "changed"):
                destinations.check("/bin/sh", self.case, ["-c", cmd + "; exit 4"], 4, self.case)
        destinations.check("/bin/sh", self.case, ["-c", "exit 4"], 4, self.case)
        with self.assertRaisesRegex(ValueError, "exit 0"):
            destinations.check("/bin/sh", self.case, ["-c", "exit 0"], 4, self.case)

    def test_mix_needs_the_expected_sound_even_if_both_renderers_agree(self):
        quiet, delayed, both = (0, 0), (0, 0.07), (0.07, 0.08)
        self.assertTrue(mix.matches("4.70-mute", [quiet] * 4))
        self.assertFalse(mix.matches("4.70-mute", [quiet, delayed] * 2))
        self.assertFalse(mix.matches("3.02-play", [quiet] * 4))
        self.assertTrue(mix.matches("3.02-solo", [delayed] * 4))
        self.assertFalse(mix.matches("3.02-solo", [delayed, both] * 2))

    def test_delayed_mix_reads_both_channels_and_rejects_truncation(self):
        path = self.case / "piano.wav"
        fmt = struct.pack("<HHIIHHH", 3, 2, 10, 80, 8, 32, 0)
        samples = struct.pack("<40f", *([0.0] * 17 + [-0.5, 0.25] + [0.0] * 21))
        data = b"WAVEfmt " + struct.pack("<I", len(fmt)) + fmt + b"data" + struct.pack("<I", len(samples)) + samples
        path.write_bytes(b"RIFF" + struct.pack("<I", len(data)) + data)
        self.assertEqual(mix.peaks(path), (0.5, 0.25))
        path.write_bytes(path.read_bytes()[:-1])
        with self.assertRaises(ValueError):
            mix.peaks(path)

    def test_large_plain_diff_includes_changes_beyond_the_preview(self):
        a = ["<Note>"] * 100000
        b = a.copy()
        b[100] = "<Rest>"
        with patch.object(nightly.plain.difflib, "unified_diff", side_effect=AssertionError):
            self.assertEqual(nightly.plain.conversion_delta(a, a.copy()), [])
            diff = nightly.plain.conversion_delta(a, b)
            self.assertIn("line 101", diff)
            self.assertIn("+<Rest>", diff)
            with patch.object(nightly.plain, "KNOWN", {("score", nightly.plain.verdict("score", diff)[2][0])}):
                self.assertEqual(nightly.plain.verdict("score", diff)[1], "known")
                b[-1] = "<Chord>"
                self.assertEqual(nightly.plain.verdict("score", nightly.plain.conversion_delta(a, b))[1], "differs")
            self.assertIn("+<EOF>", nightly.plain.conversion_delta(a, a[:-1]))

    def test_plain_slice_is_a_verified_conversion_only(self):
        args = SimpleNamespace(scores=[str(self.score)], plain=True)
        [(name, command)] = nightly.stages(args)
        self.assertEqual(name, "plain")
        self.assertEqual(command[-2:], ["--", str(self.score)])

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

    def test_stale_rest_distinguishes_editor_from_save(self):
        for phase, owner in (("edit", 8), ("reopen", 2)):
            item = self.finding(f"{phase} rest score 0 Rehearsal mark: text differs", action="toggle-mmrest")
            self.assertEqual(item.owner, owner)

    def test_lyric_corpus_visits_each_distinct_score_once(self):
        root = self.case
        song = root / "verse.mscx"
        song.write_bytes(b"<Lyrics><text>Day</text></Lyrics>")
        copy = root / "same.mscx"
        copy.write_bytes(song.read_bytes())
        packed = root / "packed.mscz"
        with zipfile.ZipFile(packed, "w") as archive:
            archive.writestr("score.mscx", song.read_bytes())
        empty = root / "instrumental.mscx"
        empty.write_bytes(b"<Rest/>")
        self.assertEqual(list(batch.lyric_scores([song, empty, packed, copy])), [song, packed])

    def test_lyric_correction_and_selection_have_different_owners(self):
        self.assertEqual(self.finding("set-lyrics lost Lyrics", action="proof-word").owner, 13)
        self.assertEqual(self.finding("set-lyrics lost Lyrics", action="proof-correction").owner, 13)
        self.assertEqual(self.finding("selection lost Lyrics", action="selection-save").owner, 2)
        self.assertIsNone(self.finding("word correction refused", action="proof-word"))

    def test_drum_loss_distinguishes_import_from_save(self):
        for phase, owner in (("import", 7), ("reopen mscz", 2)):
            item = self.finding(f"{phase} changed score drum count 3 -> 2", action="proof-drums")
            self.assertEqual(item.owner, owner)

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
