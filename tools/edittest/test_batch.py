# SPDX-License-Identifier: MIT
"""Exercise the batch runner with a local issue recorder and a stand-in driver."""
import contextlib
import io
import json
from pathlib import Path
import os
import re
import sys
import struct
import subprocess
import tempfile
import time
import unittest
import xml.etree.ElementTree as ET
import zipfile
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
os.environ.setdefault("REFERENCE", ".")
os.environ.setdefault("EDITTEST_DRIVER", "")
import batch
import bagpipes
import beams
import brass
import manual_beams
import print_checks as printed
import nightly
import narrow
import destinations
import import_marks
import mix
import studio
import marks as musicxml
from findings import Finding, Reports, edit_finding


class Tests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name) / "with spaces"
        root.mkdir()
        batch.OUT = root
        self.helper = root / "issue.sh"
        self.helper.write_text("""#!/usr/bin/env python3
import json, pathlib, sys
args = dict(zip(sys.argv[1::2], sys.argv[2::2]))
path = pathlib.Path(args["--body-file"])
args["body"] = path.read_text()
with pathlib.Path(__file__).with_suffix(".log").open("a") as log:
    print(json.dumps(args), file=log)
""")
        self.helper.chmod(0o700)
        env = patch.dict(os.environ, EDITTEST_ISSUE=str(self.helper))
        env.start()
        self.addCleanup(env.stop)
        self.case = root / "1-0"
        self.case.mkdir()
        (self.case / "repro.edit").write_text("case undo\n")
        self.score = self.case / "score.mscx"
        self.score.write_text("seed")

    def issues(self):
        log = self.helper.with_suffix(".log")
        return [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []

    def finding(self, detail, verified=True, action="undo"):
        key = action + " " + " ".join(detail.split()[:3])
        (self.case / "report.txt").write_text(
            f"{key}\n{detail}\nsource /private/directory/a song.mscx\nverified {str(verified).lower()}\n"
            "blood run edittest.main -- --replay repro.edit score.mscx\n")
        return edit_finding(self.case)

    def test_every_regression_script_is_in_the_batch(self):
        root = batch.HERE / "regress"
        rows = (root / "cases").read_text().splitlines()
        scripts = {line.split()[0] for line in rows if line.strip() and not line.startswith("#")}
        self.assertEqual(scripts, {path.name for path in root.glob("*.edit")})

    def test_cross_bar_figures_end_at_the_next_attack_in_either_voice(self):
        from xml.etree import ElementTree
        steps = {"whole": 8, "half": 4, "quarter": 2, "eighth": 1}
        moving = set()
        for path in musicxml.sources(batch.OUT, seed=33, count=24):
            if path.parent != batch.OUT or not path.name.startswith("cross-"):
                continue
            figures = []
            for bar, measure in enumerate(ElementTree.parse(path).findall(".//Measure")):
                for voice, row in enumerate(measure.findall("voice"), 1):
                    at = bar * 8
                    for element in row:
                        if element.tag == "Chord" and element.find("acciaccatura") is None:
                            at += steps[element.findtext("durationType")]
                        elif element.tag == "FiguredBass":
                            duration = int(element.findtext("ticks").split("/")[0])
                            figures.append((at, at + duration, voice))
                    self.assertEqual(at, 8 * (bar + 1))
            self.assertEqual(len(figures), 2)
            self.assertLess(figures[0][0], 8)
            self.assertGreater(figures[0][1], 8)
            self.assertEqual(figures[0][1], figures[1][0])
            self.assertEqual(figures[1][1], 16)
            moving.add(figures[1][2])
            if path.stem == "cross-half":
                self.assertEqual(figures, [(6, 12, 1), (12, 16, 2)])
        self.assertEqual(moving, {1, 2})

    def test_musicxml_marks_reopens_all_exports_in_one_studio_batch(self):
        with patch.dict(os.environ, MSCORE="studio", BSCORE="bscore", EDITTEST_DRIVER="driver"), \
                patch.object(import_marks, "compare", return_value=0) as compare, \
                patch.object(musicxml.subprocess, "run") as run, contextlib.redirect_stdout(io.StringIO()):
            run.side_effect = [SimpleNamespace(returncode=n) for n in (0, 0, 1, 0)]
            self.assertEqual(musicxml.run(batch.OUT), 1)
        export, studio, first, second = [call.args[0] for call in run.call_args_list]
        self.assertEqual([export[0], studio[0]], ["bscore", "studio"])
        self.assertIn("-j", studio)
        imports = compare.call_args.args[0]
        self.assertEqual(len(imports), 53)
        jobs = json.loads((batch.OUT / "jobs.json").read_text())
        self.assertEqual(jobs[-53:], [{"in": str(p.source), "out": str(p.studio)} for p in imports])
        self.assertEqual(first[:2], ["driver", "--check-marks"])
        self.assertEqual(first[2::2], second[2::2])
        self.assertEqual(len(first[2::2]), 46)
        for name in ("bold", "lower", "mixed"):
            expected = batch.OUT / f"stack-{name}-rows.mscx"
            i = first.index(expected)
            self.assertEqual(first[i + 1], batch.OUT / f"stack-{name}.musicxml")
            self.assertIn({"in": str(first[i + 1]), "out": str(second[i + 1])}, jobs)
        for version in ("4.50", "4.70"):
            self.assertIn(batch.OUT / f"anchored-{version}.mscx", first[2::2])
        for case in ("single", "start", "stop"):
            self.assertIn(batch.OUT / f"grace-{case}.mscx", first[2::2])
        self.assertIn(musicxml.CASES / "cross-bar-figure.mscx", first[2::2])
        self.assertIn(batch.OUT / "cross-half.mscx", first[2::2])
        self.assertTrue(all(p.suffix == ".musicxml" for p in first[3::2]))
        self.assertTrue(all(p.suffix == ".mscx" for p in second[3::2]))

    def test_import_marks_cover_each_percussion_patch_and_credit_role(self):
        programs, credits = set(), set()
        for probe in import_marks.sources(batch.OUT, 151):
            path = probe.source
            if path.name.startswith('program-'):
                data = path.read_bytes()
                program, ch = path.stem.split('-')[1:3]
                channel = int(ch[2:])
                self.assertNotIn(channel, (1, 10))
                self.assertIn(bytes((0xc0 + channel - 1, int(program) - 1)), data)
                for pitch in (60, 61):
                    self.assertIn(bytes((0x90 + channel - 1, pitch, 80)), data)
                programs.add((int(program), b'\xff\x59' in data))
                self.assertEqual(probe.inferred_keys is None, b'\xff\x59' in data)
            elif path.suffix == '.musicxml':
                xml = ET.parse(path)
                words = xml.find('.//credit-words')
                self.assertGreater(int(words.get('font-size')), 12)
                credits.add((xml.findtext('.//credit-type'), words.text, words.get('font-weight'), words.get('font-style')))
        self.assertEqual(programs, {(n, key) for n in (116, 117, 119, *range(120, 129)) for key in (False, True)})
        self.assertEqual(len(credits), 27)
        self.assertEqual({x[0] for x in credits}, {'composer', 'arranger', None})

    def test_import_marks_detect_the_second_staff_and_inline_formatting(self):
        for ext, template, extra in [
            ('mid', '<Staff/><Staff><Measure><voice>{}</voice></Measure></Staff>', '<KeySig><concertKey>3</concertKey></KeySig>'),
            ('musicxml', '<Staff><VBox><Text><style>composer</style><text>{}Ada Lake</text></Text></VBox></Staff>', '<font size="20"/>')
        ]:
            probe = import_marks.Probe(batch.OUT / f'probe.{ext}')
            for path, change in [(probe.ours, extra), (probe.studio, '')]:
                path.write_text('<museScore><Score>' + template.format(change) + '</Score></museScore>')
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(import_marks.compare([probe]), 1)
                probe.ours.write_bytes(probe.studio.read_bytes())
                self.assertEqual(import_marks.compare([probe]), 0)

    def test_only_the_two_expected_keys_pass_for_program_drums_without_a_key(self):
        probe = next(import_marks.sources(batch.OUT, 151))

        def write(path, *keys):
            staves = ''.join(f'<Staff><Measure><KeySig><concertKey>{key}</concertKey></KeySig></Measure></Staff>'
                             for key in keys)
            path.write_text(f'<museScore><Score>{staves}</Score></museScore>')

        with contextlib.redirect_stdout(io.StringIO()):
            write(probe.studio, -4, -4)
            for pair in [(2, 2), (-4, -4), (2, -4), (-4, 2)]:
                write(probe.ours, *pair)
                self.assertEqual(import_marks.compare([probe]), int(pair != (2, 2)))
            write(probe.ours, 2, 2)
            write(probe.studio, 2, 2)
            self.assertEqual(import_marks.compare([probe]), 1)

    def test_menu_offsets_are_checked_even_when_the_old_limit_drops_rows(self):
        source = """priv fn push_sound() {
    let ix = SOUND_ITEMS + m.voices.len()
    if ix >= studio.tables.NO_ACTION.to_u64() { return }
    push_menu_row(ix.to_u16())
    for i in 0..fonts.len() { pick(i.to_u8()) }
    pick(bank.presets.len().to_u16())
    pick((OFFSET + rows.len()).to_u8())
    pick(studio.tables.ACTIONS.len().to_u16())
    // pick(rows.len().to_u16())
}
fn next() { pick(ix.to_u16()) }
"""
        problems = list(narrow.findings("sounds.blood", source))
        self.assertEqual([line.split(":")[1] for line in problems], ["4", "5", "6", "7"])
        fixed = source.replace("to_u8", "to_u32").replace("to_u16", "to_u32")
        self.assertEqual(list(narrow.findings("sounds.blood", fixed)), [])

    def test_typed_projects_and_exports_join_the_same_reference_batch(self):
        project = batch.OUT / "0-alias.mscz"
        xml = project.with_suffix(".musicxml")
        with patch.dict(os.environ, MSCORE="studio", BSCORE="bscore", EDITTEST_DRIVER="driver",
                        EDITTEST_CHORDS=str(batch.OUT)), patch.object(musicxml, "render") as render, \
                patch.object(import_marks, "compare", return_value=0), \
                patch.object(musicxml.subprocess, "run", return_value=SimpleNamespace(returncode=0)) as run, \
                contextlib.redirect_stdout(io.StringIO()):
            with self.assertRaisesRegex(ValueError, "missing typed chord projects"):
                musicxml.run(batch.OUT, count=0)
            project.touch()
            with self.assertRaisesRegex(ValueError, "missing typed chord export"):
                musicxml.run(batch.OUT, count=0)
            xml.touch()
            render.reset_mock()
            self.assertEqual(musicxml.run(batch.OUT, count=0), 0)
            self.assertEqual(render.call_count, 2)
            jobs = render.call_args.args[1]
            self.assertEqual([src for src, _ in jobs[-2:]], [project, xml])
            self.assertEqual(run.call_args.args[0][-4:], [project, jobs[-2][1], project, jobs[-1][1]])

    def test_midi_random_batch_stages_the_seed_and_reports_playback_failures(self):
        with patch.object(batch, "watch", return_value=0) as watch, \
                patch.object(batch, "compare_midi", return_value=1) as compare, \
                patch.object(sys, "argv", ["batch", "--midi", "81", "1", str(self.score)]):
            self.assertEqual(batch.main(), 1)
        self.assertEqual(watch.call_args.kwargs["midi"], compare.call_args.args[0] / "seed")
        self.assertEqual(watch.call_args.args[0][:2], ["81", "1"])

    def test_midi_comparison_uses_one_session_and_keeps_late_pass_failure(self):
        for i in range(129):
            (self.case.parent / f"step-{i}.mscz").touch()
        with patch.dict(os.environ, MSCORE="reference"), patch.object(mix, "render") as render, \
                patch.object(batch.subprocess, "run") as run:
            run.side_effect = [SimpleNamespace(returncode=0), SimpleNamespace(returncode=1)]
            self.assertEqual(batch.compare_midi(self.case.parent), 1)
        render.assert_called_once()
        self.assertEqual(len(list(render.call_args.args[1])), 129)
        self.assertEqual(run.call_count, 2)
        last = run.call_args_list[-1].args[0]
        self.assertEqual(last[1], "--check-midi")
        self.assertEqual(last[2].with_suffix(".studio.mid"), last[3])

    def test_nightly_keeps_plain_refusals_even_when_later_stages_pass(self):
        with patch.dict(os.environ, MSCORE="reference"), patch.object(sys, "argv", ["nightly", "--nightly", "--seed", "14"]), \
                patch.object(nightly.subprocess, "run") as run, contextlib.redirect_stdout(io.StringIO()):
            run.side_effect = [nightly.subprocess.CompletedProcess([], code) for code in [1] + [0] * 15]
            self.assertEqual(nightly.main(), 1)
        plain, paths, directions, audio, filters, writes, narrowing, desktop, marks, pipes, hymns, archives, properties, regress, edit, layout = [call.args[0] for call in run.call_args_list]
        self.assertIn("mscz,mscx", plain)
        self.assertNotIn("-t", plain)
        self.assertTrue(set(nightly.plain.DEFAULT) <= set(plain))
        self.assertIn("big/*.musicxml", plain)
        self.assertEqual(paths[-1].name, "destinations.py")
        self.assertEqual(directions[-1].name, "directions.py")
        self.assertEqual(audio[-1].name, "mix.py")
        self.assertEqual(filters, ["blood", "test", "--frozen", "app/studio/save_selection_tests.blood", "app/studio/writing_tests.blood"])
        self.assertEqual(Path(run.call_args_list[4].kwargs["env"]["STUDIO_SCORES"]),
                         Path(os.environ["REFERENCE"]).resolve() / "src/vtest/scores")
        self.assertEqual(writes, ["blood", "test", "--frozen", "app/bscore/verify_tests.blood", "app/bscore/place_tests.blood",
                                  "app/bscore/folder_tests.blood", "app/edittest/save.blood", "app/studio/keep_tests.blood", "app/studio/state_tests.blood", "app/studio/edittest_tests.blood",
                                  "app/studio/edittest_properties_tests.blood", "--timeout", "studio.every offered setting fits the element and saves on single and mixed selections of each kind=300",
                                  "pkg/score/pitch.blood", "pkg/edit/voices_tests.blood", "pkg/edit/links_tests.blood",
                                  "pkg/edit/timing_tests.blood", "pkg/edit/shown_rests_tests.blood", "app/edittest/rest_marks.blood",
                                  "pkg/mscx/links_tests.blood", "pkg/mscx/marks.blood", "pkg/mscx/playback.blood",
                                  "pkg/mscx/save_tests.blood", "app/bscore/cut_dynamics_tests.blood",
                                  "pkg/edit/inserting_tests.blood", "pkg/musicxml/slurs.blood", "pkg/musicxml/tuplets.blood", "pkg/musicxml/pedals.blood",
                                  "pkg/musicxml/glissandi.blood", "pkg/mscx/connector_tests.blood", "pkg/mscx/chords.blood",
                                  "app/edittest/barlines.blood", "app/edittest/change.blood", "app/edittest/heading_tests.blood", "app/edittest/labels.blood",
                                  "app/edittest/imports.blood", "app/edittest/properties.blood", "app/edittest/isolated.blood", "pkg/mei/import_tests.blood", "pkg/guitarpro/import_tests.blood", "pkg/musicxml/check_tests.blood",
                                  "app/edittest/pass_midi.blood", "app/edittest/span_tests.blood", "app/edittest/tie_grips_tests.blood",
                                  "app/edittest/chord_tests.blood", "app/edittest/cross_staff.blood", "app/edittest/repeat_tests.blood", "app/edittest/meter_tests.blood", "app/edittest/staff_types.blood"])
        for key in ("EDIT_TEST_DATA", "MSCX_ENGRAVING_TESTS"):
            self.assertEqual(Path(run.call_args_list[5].kwargs["env"][key]),
                             Path(os.environ["REFERENCE"]).resolve() / "src/src/engraving/tests")
        self.assertEqual(run.call_args_list[5].kwargs["env"]["STUDIO_SCORES"],
                         run.call_args_list[4].kwargs["env"]["STUDIO_SCORES"])
        self.assertEqual(run.call_args_list[5].kwargs["env"]["EDITTEST_CHORDS"],
                         run.call_args_list[8].kwargs["env"]["EDITTEST_CHORDS"])
        self.assertEqual(narrowing[-1].name, "narrow.py")
        self.assertEqual(desktop[-1].name, "studio.py")
        self.assertEqual(marks[1:], ["--marks", "--seed", "14", "--count", "20"])
        self.assertEqual(pipes[-1].name, "bagpipes.py")
        self.assertEqual(hymns[1:], ["--check-hymns"])
        self.assertEqual(archives[1:], ["--imports", "--seconds", "120"])
        self.assertEqual(properties[1:], ["--properties", "--seconds", "120"])
        self.assertIn("--regress", regress)
        self.assertIn("--midi", regress)
        self.assertIn("--midi", edit)
        self.assertIn("--local-regressions", regress)
        self.assertIn("--local-regressions", edit)
        self.assertNotIn("--file", edit)
        self.assertNotIn("--midi", layout)
        self.assertIn("--layout", layout)
        self.assertEqual(edit[-2:], layout[-2:])
        self.assertEqual(edit[-2], "14")

    def test_studio_reports_audit_on_stderr_even_when_the_script_succeeds(self):
        result = SimpleNamespace(returncode=0, stderr="audit: save: score 0 changed\n")
        with patch.object(studio.subprocess, "run", return_value=result) as call:
            with self.assertRaisesRegex(ValueError, "score 0 changed"):
                studio.run(self.case, self.case)
        call.assert_called_once()
        args = call.call_args.args[0]
        self.assertIn("--dry", args)
        self.assertEqual(args[args.index("--do") + 1].split(",").count("audit"), 3)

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

    def test_mnx_hits_resolve_inside_their_own_part_even_in_nested_groups(self):
        chord = {"kitNotes": [{"kitComponent": "snare"}, {"kitComponent": "kick"}]}
        grace = {"type": "grace", "content": [chord]}
        score = destinations.mnx_bar([{"type": "tuplet", "content": [grace, chord]}],
                                     kit={"snare": {}, "kick": {}})
        self.assertEqual(destinations.mnx_counts(score), [[4]])
        score["parts"].append({"id": "P2", "kit": {"snare": {}}, "measures": score["parts"][0]["measures"]})
        with self.assertRaisesRegex(ValueError, "kick.*P2"):
            destinations.mnx_counts(score)

    def test_drum_identity_preserves_order_and_resolves_each_hit_independently(self):
        kit = {"a": {"sound": "one", "name": "High", "staffPosition": 1},
               "b": {"sound": "two", "name": "Low", "staffPosition": -3}}
        doc = destinations.mnx_bar([{"kitNotes": [{"kitComponent": key} for key in "aba"]}], kit=kit)
        doc["global"]["sounds"] = {"one": {"midiNumber": 38}, "two": {"midiNumber": 40}}
        high, low = (38, "High", 3), (40, "Low", 7)
        self.assertEqual(destinations.mnx_identity(doc), [[[high, low, high]]])
        kit["a"] = kit["b"]
        self.assertEqual(destinations.mnx_counts(doc), [[3]])
        self.assertEqual(destinations.mnx_identity(doc), [[[low, low, low]]])

    def test_fixed_drum_lines_belong_to_individual_hits(self):
        song = self.case / "drums.mscx"
        drum = '<Drum pitch="38"><name>Snare</name><line>3</line><head>cross</head></Drum>'
        note = '<Chord><Note><pitch>38</pitch><fixedLine>7</fixedLine><fixed>{}</fixed>{}</Note></Chord>'
        # A non-fixed hit takes its head from the kit, even with a
        # stored head. An omitted head on a fixed hit means normal.
        hits = note.format(0, "<head>normal</head>") + note.format(1, "")
        song.write_text(f'<museScore><Score><Part><Instrument>{drum}</Instrument></Part><Staff><Measure><voice>'
                        f'{hits}</voice></Measure></Staff></Score></museScore>')
        self.assertEqual(destinations.native_identity(song), [[[(38, "Snare", 3), (38, "Snare", 7)]]])
        self.assertEqual(destinations.native_hits(song, lambda pitch, name, line, head: head), [[["cross", "normal"]]])

    def test_fixed_line_cannot_supply_a_missing_drum_sound(self):
        song = self.case / "whistle.mscx"
        song.write_text('<museScore><Score><Part><Instrument><Drum pitch="54"><name>Tambourine</name>'
                        '</Drum></Instrument></Part><Staff><Measure><voice><Chord><Note><pitch>72</pitch>'
                        '<fixed>1</fixed><fixedLine>3</fixedLine></Note></Chord></voice></Measure></Staff></Score></museScore>')
        with self.assertRaisesRegex(ValueError, "missing drum 72"):
            destinations.native_identity(song)

    def test_mei_checks_the_active_kit_and_the_head_of_each_chord_and_grace(self):
        cases = {name: source for name, source, _ in destinations.mei_cases()}

        def notes(name):
            return destinations.mei_notes(destinations.ET.fromstring(cases[name]).find("Score"))

        plain = ["", "", ""]
        pitched = (False, [("38", "normal", plain, False, None)])
        hit = (False, [("38", "normal", plain, True, "Concert snare")])
        self.assertEqual(notes("mei-timpani"), [pitched, pitched])
        self.assertEqual(notes("mei-snare"), [hit, hit])
        self.assertEqual(notes("mei-kit-change"), [pitched, hit])
        for shape in ("diamond", "cross", "slash"):
            marked = ("45", shape, plain, False, None)
            self.assertEqual(notes(f"mei-chord-{shape}"), [pitched, (False, [*pitched[1], marked])])
            self.assertEqual(notes(f"mei-grace-{shape}"), [pitched, (True, [marked]), pitched])
        for name, looks in (("dead", ["1", "", ""]), ("name", ["", "name-pitch", ""]),
                            ("length", ["", "", "whole"])):
            marked = ("45", "normal", looks, False, None)
            self.assertEqual(notes(f"mei-{name}"), [pitched, (False, [marked])])

    def test_mei_refusal_cannot_change_the_destination_or_its_neighbours(self):
        out = self.case / "song.mei"
        out.write_bytes(b"previous")
        refused = destinations.EXPORT_REFUSED
        for cmd in ("echo other >song.mei", "rm song.mei", "touch backup"):
            with self.assertRaisesRegex(ValueError, "changed"):
                destinations.check("/bin/sh", self.case, ["-c", cmd + f"; exit {refused}"], refused, self.case, out)
            out.write_bytes(b"previous")
        with self.assertRaisesRegex(ValueError, "expected just"):
            destinations.check("/bin/sh", self.case, ["-c", "exit 0"], refused, self.case, out)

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

    def test_in_place_mix_distinguishes_position_level_and_silence(self):
        left, right, quiet = (0.1, 0.0), (0.0, 0.1), (0.0, 0.0)
        self.assertTrue(mix.same_track("3-left", left, left))
        self.assertTrue(mix.same_track("3-mute", quiet, quiet))
        self.assertFalse(mix.same_track("3-left", left, right))
        self.assertFalse(mix.same_track("3-right", left, left))
        self.assertFalse(mix.same_track("2-play", right, (0.0, 0.08)))
        self.assertFalse(mix.same_track("3-mute", quiet, left))
        self.assertFalse(mix.same_track("3-play", quiet, quiet))

    def test_in_place_refusal_with_changed_bytes_fails(self):
        with patch.object(mix.subprocess, "run", return_value=SimpleNamespace(returncode=4)) as call:
            self.assertEqual(mix.resave("driver", self.score), "refused")
            call.side_effect = lambda *a, **kw: (self.score.write_bytes(b"bad"), call.return_value)[1]
            with self.assertRaisesRegex(ValueError, "changed on refusal"):
                mix.resave("driver", self.score)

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

    def test_archive_sweep_resumes_after_a_crash_and_keeps_the_failure(self):
        scores = self.case.resolve() / "src/src/importexport/fixtures"
        scores.mkdir(parents=True)
        files = [scores / name for name in ("a.SGU", "b.mnx", "c.gpx", "d.mei")]
        for path in [*files, scores / "expected.mscx"]:
            path.touch()
        replies = [SimpleNamespace(returncode=-6, stdout=b"PASS a\nIMPORT b\n"),
                   SimpleNamespace(returncode=0, stdout=b"REFUSED c\nPASS d\n")]
        out = io.StringIO()
        with patch.dict(os.environ, REFERENCE=str(self.case)), contextlib.redirect_stdout(out), \
                patch.object(nightly.subprocess, "run", side_effect=replies) as run:
            self.assertEqual(nightly.archives(['sgu', 'mnx', 'gpx', 'mei'], 10), 1)
        self.assertEqual(run.call_args_list[0].args[0][1:], ["--check-imports", *map(str, files)])
        self.assertEqual(run.call_args_list[1].args[0][2:], list(map(str, files[2:])))
        self.assertIn(f"FAIL {files[1]}", out.getvalue())
        self.assertIn("2 passed, 1 refused, 1 failed of 4", out.getvalue())

    def test_native_properties_union_by_kind_and_resume_without_repeating_probes(self):
        for folder in ('src/vtest/scores', 'src/src/engraving/tests/all_elements_data'):
            root = self.case.resolve() / folder
            root.mkdir(parents=True)
            for name in ('a.mscx', 'b.mscz', 'skip.xml'):
                (root / name).touch()
        replies = [SimpleNamespace(returncode=-6, stdout=b'PASS a\nVARIED Harmony\nPAIRS Harmony.Pid.Color\n'),
                   SimpleNamespace(returncode=1, stdout=b'REFUSED c\nFAIL d\nVARIED Harmony Note\nPAIRS Harmony.Pid.Color Note.Pid.Color\n'),
                   SimpleNamespace(returncode=0)]
        out = io.StringIO()
        with patch.dict(os.environ, REFERENCE=str(self.case)), contextlib.redirect_stdout(out), \
                patch.object(nightly.subprocess, 'run', side_effect=replies) as run:
            self.assertEqual(nightly.properties([], 10), 1)
        self.assertEqual(run.call_args_list[0].args[0][1], '--check-properties')
        self.assertEqual(run.call_args_list[1].kwargs['env']['EDITTEST_VARIED'], 'Harmony')
        self.assertEqual(run.call_args.args[0][1:], ['--check-properties', '--extra'])
        self.assertIn('1 passed, 1 refused, 2 failed of 4, 2 kind/property pairs, 2 kinds, 2 probed', out.getvalue())

    def test_isolated_overrides_are_required_even_when_the_fixture_passes(self):
        root = self.case.resolve() / 'src/vtest/scores'
        root.mkdir(parents=True)
        (root / 'a.mscx').touch()
        replies = [SimpleNamespace(returncode=0, stdout=b'PASS a\nPAIRS Note.Pid.Color\n'),
                   SimpleNamespace(returncode=1), subprocess.TimeoutExpired('edittest', 10)]
        with patch.dict(os.environ, REFERENCE=str(self.case)), contextlib.redirect_stdout(io.StringIO()), \
                patch.object(nightly.subprocess, 'run', side_effect=replies) as run:
            self.assertEqual(nightly.properties([], 10), 1)
            self.assertEqual(nightly.properties([], 10, extra=True), 1)
        self.assertEqual(run.call_args_list[1], run.call_args_list[2])

    def test_no_property_coverage_is_not_a_pass(self):
        reply = SimpleNamespace(returncode=0, stdout=b'PASS score\n')
        with contextlib.redirect_stdout(io.StringIO()), patch.object(nightly.subprocess, 'run', return_value=reply):
            self.assertEqual(nightly.properties([self.score], 10), 2)

    def test_each_direct_import_constructor_is_in_the_element_inventory(self):
        # Catch newly introduced kinds even when no current file exercises them.
        # Shared helpers and data-driven kinds still need explicit coverage.
        foreign = nightly.foreign
        self.assertEqual(set(foreign.READER.values()), set(foreign.EXPECTED))
        pkg = nightly.ROOT / 'pkg'
        enum = (pkg / 'score/gen_enums.blood').read_text().split('pub enum ElementType {')[1].split('}')[0]
        names = {kind: name for name, kind in re.findall(r'@std.Name\(text: "(\w+)"\)\s+(\w+)', enum)}
        self.assertEqual(names['TempoText'], 'Tempo')
        for reader, expected in foreign.EXPECTED.items():
            self.assertFalse(expected - set(names.values()), reader)
            if reader in ('abc', 'bstext', 'powertab', 'tabledit'):
                continue
            for path in (pkg / reader).glob('*.blood'):
                if path.stem.endswith('_tests') or path.stem.startswith(('export', 'gen_')):
                    continue
                owner = path.stem if path.stem in ('powertab', 'tabledit') else reader
                code = re.sub(r'(?ms)^test .*?^}', '', path.read_text())
                for kind in re.findall(r'\.create\(\.(\w+)', code):
                    self.assertIn(names[kind], foreign.EXPECTED[owner], f'{path}: {kind}')

    def test_missing_and_unverified_kinds_remain_distinct_per_reader(self):
        foreign = nightly.foreign
        coverage = foreign.Coverage()
        coverage.record('score.GP', ['Chord', 'Note'], True)
        coverage.record('score.gp5', ['SystemText'], False)
        coverage.record('score.ptb', ['PalmMute'], True)
        wanted = {'guitarpro': {'Chord', 'Note', 'SystemText', 'PalmMute'}, 'powertab': {'PalmMute'}}
        out = io.StringIO()
        with patch.object(foreign, 'EXPECTED', wanted), contextlib.redirect_stdout(out):
            self.assertEqual(coverage.report(full=False), 0)
            self.assertEqual(coverage.report(full=True), 1)
        self.assertIn('UNVERIFIED guitarpro SystemText', out.getvalue())
        self.assertEqual(out.getvalue().count('MISSING guitarpro PalmMute'), 1)

    def test_generated_imports_are_repeatable_and_not_optional(self):
        foreign = nightly.foreign
        for name, make in foreign.EXTRA.items():
            self.assertIn(Path(name).suffix[1:], foreign.READER)
            self.assertEqual(make(), make(), name)
        reply = SimpleNamespace(returncode=0, stdout=b'IMPORT a\nREFUSED a\nIMPORT b\nKINDS Note\nPASS b\n')
        out = io.StringIO()
        with contextlib.redirect_stdout(out), patch.object(foreign, 'supplements', return_value=['a.gp', 'b.mei']), \
                patch.object(nightly.subprocess, 'run', return_value=reply) as run:
            self.assertEqual(nightly.archives([], 10, extra=True), 1)
        self.assertEqual(run.call_args_list[0].args[0][1:], ['--check-imports', '--infer', 'a.gp', 'b.mei'])
        self.assertEqual(run.call_args_list[1].args[0][1:], ['--check-imports', '--extra'])
        self.assertIn('1 passed, 0 refused, 1 failed of 2', out.getvalue())
        self.assertIn('COVERAGE mei 1/1 verified: Note', out.getvalue())

    def test_silent_music_fails_the_sweep_even_after_a_verified_archive(self):
        ok = SimpleNamespace(returncode=0, stdout=b'IMPORT a\nKINDS Note\nPASS a\n')
        with contextlib.redirect_stdout(io.StringIO()), patch.object(nightly.foreign, 'supplements', return_value=['a.xml']), \
                patch.object(nightly.subprocess, 'run', side_effect=[ok, SimpleNamespace(returncode=1)]):
            self.assertEqual(nightly.archives([], 10, extra=True), 1)

    def test_unreadable_inputs_are_not_passing_archives(self):
        reply = SimpleNamespace(returncode=0, stdout=b"REFUSED file\n")
        with contextlib.redirect_stdout(io.StringIO()), patch.object(nightly.subprocess, "run", return_value=reply):
            self.assertEqual(nightly.archives([str(self.score)], 10), 2)

    def test_only_verified_changes_and_report_only_by_default(self):
        self.assertIsNone(self.finding("reopen lost Note", False))
        self.assertIsNone(self.finding("save-load-save bytes <Style>"))
        self.assertIsNone(self.finding("selection refused required save"))
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            Reports().add(self.finding("reopen lost Note"))
        self.assertFalse(self.issues())
        self.assertFalse((batch.OUT / "filed").exists())
        self.assertIn("DATA LOSS", out.getvalue())

    def test_nightly_contract_failure_is_a_replay_before_the_seed_can_be_reused(self):
        script = self.case / "repro.edit"
        script.write_text("case add-linked-staff\n")
        runner = batch.OUT / "driver"
        runner.write_text("#!/bin/sh\necho 'RUN 1-0 source.mscx'\necho 'STEP case add-linked-staff'\n"
                          "echo 'FAIL add-linked-staff lost BracketItem'\necho 'REPRO 1-0'\nexit 1\n")
        runner.chmod(0o700)
        self.finding("add-linked-staff lost BracketItem", action="add-linked-staff")
        root = batch.OUT / "regressions"
        args = ["batch", "--local-regressions", "1", "1", str(self.score)]
        with patch.object(batch, "DRIVER", runner), patch.object(sys, "argv", args):
            self.assertEqual(batch.main(), 1)
            self.assertEqual(batch.main(), 1)
        [folder] = root.iterdir()
        self.assertFalse(self.issues())
        self.score.write_text("different score")
        script.write_text("case undo\n")
        self.assertEqual((folder / "score.mscx").read_text(), "seed")
        self.assertEqual((folder / "repro.edit").read_text(), "case add-linked-staff\n")
        with patch.object(sys, "argv", ["batch", "--local-regressions", "--regress"]), \
                patch.object(batch, "watch", return_value=124) as replay:
            self.assertEqual(batch.main(), 124)
            self.assertEqual(replay.call_args.args[0], ["--replay", folder / "repro.edit", folder / "score.mscx"])
            (folder / "repro.edit").write_text("case undo\n")
            with self.assertRaisesRegex(ValueError, "changed edit regression"):
                batch.main()

    def test_local_contract_checks_do_not_require_an_issue_classifier(self):
        root = batch.OUT / "regressions"
        reports = Reports(file=True, regressions=root)
        for detail in ["reopen Tie pitch 74 -> 76", "save-load-save bytes <size>16</size> ->"]:
            self.assertIsNone(self.finding(detail))
            reports.add(edit_finding(self.case, local=True))
        self.assertEqual(len(list(root.iterdir())), 2)
        self.assertFalse(self.issues())

    def test_local_cases_distinguish_scripts_even_when_issue_keys_match(self):
        root = batch.OUT / "regressions"
        reports = Reports(regressions=root)
        reports.add(self.finding("reopen lost Rest", False))
        self.assertFalse(root.exists())
        reports.add(self.finding("reopen lost Rest"))
        (self.case / "repro.edit").write_text("case add-staff\ncase undo\n")
        reports.add(self.finding("reopen lost Rest"))
        self.assertEqual(len(list(root.iterdir())), 2)
        self.assertEqual(len(reports.seen), 1)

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

    def test_file_flag_selects_the_issue_helper_without_consuming_the_seed(self):
        def watch(args, deadline, timeout, reports, midi):
            self.assertIsNone(midi)
            self.assertEqual(args[:2], ["89", "1"])
            reports.add(self.finding("reopen lost Note"))
            return 1

        with patch.object(batch, "watch", watch):
            for flag in ([], ["--file"]):
                with patch.object(sys, "argv", ["batch", *flag, "89", "1", str(self.score)]):
                    self.assertEqual(batch.main(), 1)
                self.assertEqual(len(self.issues()), len(flag))

    def test_same_check_and_score_share_a_key_across_runs(self):
        reports = Reports(file=True)
        reports.add(self.finding("reopen lost Note at 1"))
        reports.add(self.finding("reopen lost Note at 2"))
        Reports(file=True).add(self.finding("reopen lost Note at 2"))
        reports.add(self.finding("reopen lost Tie at 1"))
        reports.add(self.finding("reopen lost Note at 1", action="type-action"))
        self.score.write_text("another score")
        reports.add(self.finding("reopen lost Note at 1"))
        first, repeat, check, action, score = self.issues()
        self.assertEqual(first["--section"], "W2")
        self.assertEqual(first["--labels"], "edittest,data-loss,P0")
        self.assertRegex(first["--key"], r"^kind:reopen-note-lost/edittest-[a-f0-9]{24}$")
        self.assertEqual(action["--key"].split("/")[0], "kind:reopen-note-lost")
        self.assertEqual(check["--key"].split("/")[0], "kind:reopen-tie-lost")
        self.assertEqual(first["--key"], repeat["--key"])
        self.assertEqual(len({x["--key"] for x in (first, check, action, score)}), 4)
        public = first["--title"] + first["body"]
        for text in ["**Files**", "**Steps**", "**Differences observed**", "a song.mscx",
                     "case undo", "reopen lost Note at 1", "blood run edittest.main -- --replay repro.edit score.mscx"]:
            self.assertIn(text, public)
        self.assertNotIn("/private/", public)
        self.assertNotIn(str(batch.OUT), public)
        archive = Path(first["--body-file"]).parent
        self.assertEqual((archive / "score.mscx").read_text(), "seed")
        self.assertEqual((archive / "repro.edit").read_text(), "case undo\n")

    def test_linked_kind_follows_the_mark_across_actions_and_reopen(self):
        for action, stage in [("voice-1", "linked"), ("repeat-sel", "reopen linked")]:
            item = self.finding(f"{stage} lost GuitarBend in score 1", action=action)
            self.assertEqual(item.kind(), "linked-guitarbend-lost")
            self.assertRegex(item.regression_key(), r"^edittest-[a-f0-9]{24}-[a-f0-9]{16}$")

    def test_a_detached_stem_is_not_excused_by_the_other_end_of_a_sloped_beam(self):
        page = ET.fromstring('''<svg>
          <path class="Beam" d="M0,6 L10,1 L10,3 L0,8 L0,6 "/>
          <polyline class="Stem" stroke="#ff0000" points="1,12 1,6" stroke-width="1"/>
          <polyline class="Stem" stroke="#ff0000" points="9,12 9,6" stroke-width="1"/>
          <polyline class="Stem" stroke="#000000" points="12,12 12,6" stroke-width="1"/>
        </svg>''')
        self.assertEqual(manual_beams.contacts(page, "Stem"), (2, [(8.5, 6)]))

    def test_accidental_ink_excludes_the_hole_and_includes_the_curved_edge(self):
        page = ET.fromstring('''<svg>
          <path class="Accidental" fill="#ff0000" d="M0,0 L8,0 C12,0 12,8 8,8 L0,8 L0,0 M2,2 L2,6 L6,6 L6,2 L2,2"/>
          <path class="Beam" d="M3,3 L5,3 L5,5 L3,5 L3,3"/>
        </svg>''')
        self.assertEqual(manual_beams.contacts(page, "Accidental"), (1, []))
        ET.SubElement(page, "polyline", {"class": "Stem", "points": "10,0 10,8", "stroke-width": "0.5"})
        self.assertEqual(manual_beams.contacts(page, "Accidental"), (1, [(0, 0)]))

    def test_forced_refusal_protects_both_the_score_and_neighbouring_files(self):
        root = self.helper.parent
        song = root / "broken.mscx"
        song.write_text("<baseNote/>")
        saved = root / "saved.mscz"
        saved.write_bytes(b"good")

        def refuse(args):
            self.assertEqual(args[1:], ["-f", "-o", saved, song])
            return destinations.INPUT_REFUSED, "empty base"

        with patch.object(bagpipes, "bounded", refuse):
            bagpipes.save("bscore", song, saved, refuse=True)
        for changed in (saved, root / "unverified.mscz"):
            def write(args):
                changed.write_bytes(b"bad")
                return refuse(args)
            with patch.object(bagpipes, "bounded", write), self.assertRaisesRegex(ValueError, changed.name):
                bagpipes.save("bscore", song, saved, refuse=True)

    def test_print_cases_have_unique_filenames_and_registered_checks(self):
        cases = list(printed.cases())
        self.assertEqual(len({c.name for c in cases}), len(cases))
        self.assertEqual(set(printed.CHECKS), {c.group for c in cases})
        for c in cases:
            self.assertIsNotNone(ET.fromstring(c.xml).find("Score/Staff/Measure"))

    def test_glyph_comparison_ignores_position_but_keeps_counters(self):
        def letter(d):
            return printed.Ink(ET.Element("path", d=d))
        square = letter("M0,0 L4,0 L4,4 L0,4")
        moved = "M8,3 L12,3 L12,7 L8,7"
        self.assertTrue(printed.same_shape(square, letter(moved)))
        self.assertFalse(printed.same_shape(square, letter(moved + " M9,4 L11,4 L11,6 L9,6")))

    def test_hyphen_height_and_crossbar_gaps_use_only_ink_in_the_band(self):
        path = ET.Element("path", d="M0,0 L2,0 L2,5 L6,5 L6,0 L8,0 L8,10 L0,10")
        path.set("class", "Dynamic")
        self.assertEqual(printed.crossbars(path), [(0, 2), (6, 8)])
        wedge = printed.Ink(ET.Element("path", d="M0,0 L0,10 L10,10"))
        self.assertEqual(printed.band(wedge, 2, 4), (0, 4))

    def test_brace_bounds_follow_the_matrix_into_the_page_margin(self):
        brace = ET.Element("path", d="M0,0 L3,0 L3,5 L0,5", transform="matrix(2,0,0,3,-4,8)")
        self.assertEqual(printed.bounds(brace), (-4, 8, 2, 23))

    def test_brass_curve_has_a_width_but_no_closing_stroke_between_its_ends(self):
        page = ET.fromstring('''<svg>
          <path class="Accidental" d="M4,6.6 L6,6.6 L6,7 L4,7 L4,6.6"/>
          <path class="ChordLine" stroke-width="2" d="M0,0 C0,10 10,10 10,0"/>
        </svg>''')
        self.assertTrue(brass.collision(page))
        page[1].set("stroke-width", "0.1")
        self.assertFalse(brass.collision(page))
        page[0].set("d", "M4,-1 L6,-1 L6,1 L4,1 L4,-1")
        self.assertFalse(brass.collision(page))
        page[1].set("d", "M0,-3 L10,3")
        self.assertTrue(brass.collision(page))

    def test_bar_positions_keep_duplicate_lines_but_ignore_drawing_order(self):
        page = ET.fromstring('''<svg>
          <polyline class="BarLine" points="1,1 1,8"/>
          <polyline class="BarLine" points="2,1 2,8"/>
        </svg>''')
        bars = manual_beams.bar_lines(page)
        page[:] = reversed(page[:])
        self.assertEqual(manual_beams.bar_lines(page), bars)
        page.append(page[0])
        self.assertNotEqual(manual_beams.bar_lines(page), bars)

    def test_beam_sample_moves_one_member_of_each_tremolo_pair(self):
        seen = set()
        for _, xml in beams.cases(87):
            chords = ET.fromstring(xml).findall('./Score/Staff/Measure/voice/Chord')
            pair, = [i for i, c in enumerate(chords) if c.find('TremoloTwoChord') is not None]
            moved, = [i for i, c in enumerate(chords) if c.findtext('staffMove') == '1']
            self.assertEqual([c.findtext('BeamMode') for c in chords], ['begin'] + ['mid'] * (len(chords)-2) + ['end'])
            self.assertEqual([i for i, c in enumerate(chords) if c.findtext('durationType') == 'eighth'], [pair, pair+1])
            seen.add((len(chords), chords[pair].findtext('TremoloTwoChord/subtype'), moved-pair))
        self.assertEqual(seen, {(n, stroke, moved) for n in (2, 3, 4) for stroke in ('c8', 'c16', 'c32') for moved in (0, 1)})

    def test_beam_spacing_ignores_only_the_tremolo_paths(self):
        beam = b'<path class="Beam" d="M1,2"/>\n'
        tremolo = b'<path class="TremoloTwoChord" d="M1,2"/>\n'
        staff = b'<polyline class="StaffLines" points="0,3 4,3"/>\n'
        base = beams.spacing(beam + staff)
        self.assertEqual(beams.spacing(beam + tremolo * 3 + staff), base)
        for other in [staff + beam, beam + staff.replace(b'3', b'4'), beam.replace(b'2', b'3') + staff,
                      beam + tremolo.replace(b'path', b'polyline') + staff, beam + tremolo.rstrip() + staff]:
            self.assertNotEqual(beams.spacing(other), base)

    def test_layout_uses_the_same_helper_and_ignores_zip_metadata(self):
        packed = self.case / "score.mscz"
        item = Finding(5, "layout", "notehead noteheadBlack reference", "notehead", "random-4.mscz", packed)
        reports = Reports(file=True)
        for year in (2000, 2020):
            with zipfile.ZipFile(packed, "w") as archive:
                archive.writestr(zipfile.ZipInfo("score.mscx", (year, 1, 1, 0, 0, 0)), "music")
            reports.add(item)
        issue, = self.issues()
        self.assertTrue(issue["--key"].startswith("kind:layout-notehead/"))
        self.assertEqual(issue["--section"], "W5")
        self.assertEqual(issue["--labels"], "edittest,bug")
        for text in ("**Score**", "**Steps to reproduce**", "**Expected vs actual**", "random-4.mscz",
                     "tools/edittest.sh --layout-replay score.mscz", item.key):
            self.assertIn(text, issue["body"])
        self.assertNotIn(".edit", issue["body"])

    def test_failed_submission_keeps_the_body_and_can_retry(self):
        item = self.finding("undo bytes")
        reports = Reports(file=True)
        self.helper.chmod(0o600)
        with self.assertRaises(PermissionError):
            reports.add(item)
        self.assertEqual(len(list((batch.OUT / "filed").glob("*/issue.md"))), 1)
        self.helper.chmod(0o700)
        reports.add(item)
        self.assertEqual(len(self.issues()), 1)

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
        reports = Reports(file=True)
        for reason in ["exit 10", "exit 9"]:
            batch.crash("1-0", self.score, steps, reason, reports, time.monotonic() + 5, 1)
            if reason == "exit 10":
                self.assertFalse(self.issues())
        self.assertEqual((self.case / "crash.edit").read_text(), "case bad\n")
        issue, = self.issues()
        self.assertEqual(issue["--section"], "W8")
        self.assertEqual(issue["--labels"], "edittest,crash,P0")
        self.assertIn("case bad", issue["body"])
        self.assertNotIn("case good", issue["body"])
        self.assertIn("--replay crash.edit crash.mscx", issue["body"])

    def test_crash_reduces_score_only_after_reaching_the_same_step_and_exit(self):
        # Reject a crash on open and a different crash at the right
        # step. Restart at the largest cut after each accepted replay.
        driver = batch.OUT / "driver"
        driver.write_text('''#!/bin/sh
if [ "$1" = --shrink ]; then
  case "$(cat "$2"):$3" in
    seed:0) printf 'CUT\\nopen' ;;
    seed:1) printf 'CUT\\nwrong' ;;
    seed:2) printf 'CUT\\nmid' ;;
    mid:0) printf 'CUT\\nmin' ;;
    min:0) exit 9 ;;
    *) echo DONE ;;
  esac
  exit 0
fi
case "$(cat "$3")" in
  open) exit 9 ;;
  wrong) echo 'STEP case bad'; exit 11 ;;
  *) echo 'STEP case bad'; exit 9 ;;
esac
''')
        driver.chmod(0o700)
        reports = Reports(file=True)
        with patch.object(batch, "DRIVER", str(driver)):
            batch.crash("1-0", self.score, ["case bad"], "exit 9", reports, time.monotonic() + 5, 1)
        self.assertEqual(self.score.read_text(), "seed")
        self.assertEqual((self.case / "crash.mscx").read_text(), "seed")
        self.assertEqual((self.case / "reduced.mscx").read_text(), "min")
        issue, = self.issues()
        self.assertIn("--replay crash.edit reduced.mscx", issue["body"])

    def test_timeout_in_setup_does_not_verify_a_later_step(self):
        error = batch.subprocess.TimeoutExpired("driver", 1, output=b"STEP case first\n")
        found = []
        with patch.object(batch.subprocess, "run", side_effect=error):
            batch.crash("1-0", self.score, ["case first", "case bad"], "step timeout",
                        SimpleNamespace(add=found.append), time.monotonic() + 5, 1)
        self.assertFalse(found)
        self.assertIn("verified False", (self.case / "crash.txt").read_text())


if __name__ == "__main__":
    unittest.main()
