# SPDX-License-Identifier: MIT
"""Run verified conversions, regression scripts and both random batches serially."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from edittest import foreign
import plain


def archives(scores, seconds, extra=False):
    root = Path(os.environ["REFERENCE"]).resolve() / "src/src/importexport"
    paths = [os.path.abspath(p) for p in scores if Path(p).is_file()]
    extensions = {p.lower() for p in scores if not Path(p).is_file()}
    if not scores and not extra:
        # The MNX fixtures use .mnx. Don't feed unrelated JSON to that reader.
        extensions = set(foreign.READER) - {"json"}
    if extensions:
        paths.extend(sorted(str(p) for p in root.rglob("*.*") if p.suffix[1:].lower() in extensions and p.is_file()))
    coverage = foreign.Coverage()
    passed, refused, failed = archive_batch(paths, seconds, coverage)
    if not scores:
        with tempfile.TemporaryDirectory(prefix="edittest-imports-") as tmp:
            more = list(foreign.supplements(Path(tmp), root))
            good, rejected, bad = archive_batch(more, seconds, coverage, infer=True)
            passed += good
            failed += rejected + bad
            paths.extend(more)
    missing = coverage.report(full=not scores and not extra)
    print(f"IMPORTS {passed} passed, {refused} refused, {failed} failed of {len(paths)}, {missing} missing kinds")
    played = isolated_checks('imports', seconds) if not scores else 0
    return 1 if failed or missing or played else 0 if passed else 2


def isolated_checks(mode, seconds):
    command = [os.environ['EDITTEST_DRIVER'], f'--check-{mode}', '--extra']
    try:
        result = subprocess.run(command, timeout=seconds)
    except subprocess.TimeoutExpired:
        print(f'FAIL isolated {mode} batch timed out', flush=True)
        return 1
    return int(result.returncode != 0)


def properties(scores, seconds, extra=False):
    if extra:
        return isolated_checks('properties', seconds)
    root = Path(os.environ["REFERENCE"]).resolve() / "src"
    paths = [os.path.abspath(p) for p in scores]
    if not paths:
        paths = sorted(str(p) for folder in (root / "vtest/scores", root / "src")
                       for p in folder.rglob("*.msc[xz]") if p.is_file())
    pairs, varied = set(), set()
    passed, refused, failed = archive_batch(paths, seconds, pairs=pairs, varied=varied)
    kinds = {p.split('.')[0] for p in pairs}
    for kind in sorted(kinds):
        print('COVERAGE', kind, *sorted(p.split('.')[-1] for p in pairs if p.startswith(kind + '.')))
    print(f"PROPERTIES {passed} passed, {refused} refused, {failed} failed of {len(paths)}, "
          f"{len(pairs)} kind/property pairs, {len(kinds)} kinds, {len(varied)} probed", flush=True)
    isolated = isolated_checks('properties', seconds) if not scores else 0
    return 1 if failed or isolated else 0 if passed and pairs else 2


def archive_batch(paths, seconds, coverage=None, infer=False, *, pairs=None, varied=None):
    # Resume after the last announced file if a reader or writer traps or times out.
    mode = "properties" if pairs is not None else "imports"
    command = [os.environ["EDITTEST_DRIVER"], f"--check-{mode}"]
    if infer:
        command.append("--infer")
    passed = refused = failed = 0
    start = 0
    while start < len(paths):
        batch = paths[start:start + 64]
        env = os.environ.copy()
        if varied is not None:
            env['EDITTEST_VARIED'] = ' '.join(sorted(varied))
        try:
            result = subprocess.run([*command, *batch],
                                    stdout=subprocess.PIPE, timeout=seconds, env=env)
            output, code = result.stdout, result.returncode
        except subprocess.TimeoutExpired as error:
            output, code = error.stdout or b"", 124
        lines = output.decode(errors="replace").splitlines()
        done = []
        kinds = []
        for line in lines:
            if pairs is not None and line.startswith('PAIRS '):
                pairs.update(line.split()[1:])
                continue
            if varied is not None and line.startswith('VARIED '):
                varied.update(line.split()[1:])
                continue
            print(line, flush=True)
            if line.startswith("KINDS "):
                kinds = line.split()[1:]
            if line.startswith(("PASS ", "REFUSED ", "FAIL ")):
                if coverage is not None and not line.startswith("REFUSED "):
                    coverage.record(batch[len(done)], kinds, line.startswith("PASS "))
                elif infer:
                    print(f"FAIL required import {batch[len(done)]} refused", flush=True)
                done.append(line)
                kinds = []
        passed += sum(line.startswith("PASS ") for line in done)
        refused += sum(line.startswith("REFUSED ") for line in done)
        errors = sum(line.startswith("FAIL ") for line in done)
        failed += errors
        start += len(done)
        if len(done) < len(batch):
            failed += 1
            print(f"FAIL {paths[start]} {mode} batch stopped (exit {code})", flush=True)
            start += 1
        elif code != int(errors > 0):
            failed += 1
            print(f"FAIL unexpected {mode} exit {code}", flush=True)
    return passed, refused, failed


def stages(args):
    # Include the large standalone imports as well as plain's fixtures,
    # vtest and corpus/big. Both native formats must pass verification.
    scores = args.scores or [*plain.DEFAULT, "big/*.musicxml", "big/*.mxl", "big/*.msc[zx]"]
    yield "plain", [sys.executable, "-IB", ROOT / "tools/plain.py", "--as", "mscz,mscx", "--", *scores]
    if args.plain:
        return
    runner = [ROOT / "tools/edittest.sh", "--seconds", str(args.seconds)]
    sample = [str(args.seed), str(args.count)]
    yield "destinations", [sys.executable, "-IB", Path(__file__).with_name("destinations.py")]
    yield "directions", [sys.executable, "-IB", Path(__file__).with_name("directions.py")]
    yield "mix", [sys.executable, "-IB", Path(__file__).with_name("mix.py")]
    # Only Studio applies the element checkboxes. Run its real Save
    # Selection against the fixture scores without launching a window.
    yield "filters", ["blood", "test", "--frozen", "app/studio/save_selection_tests.blood", "app/studio/writing_tests.blood"]
    yield "writes", ["blood", "test", "--frozen", "app/bscore/verify_tests.blood", "app/bscore/place_tests.blood",
                     "app/bscore/folder_tests.blood", "app/edittest/save.blood", "app/studio/keep_tests.blood", "app/studio/state_tests.blood",
                     "app/studio/edittest_tests.blood", "app/studio/edittest_properties_tests.blood",
                     "--timeout", "studio.every offered setting fits the element and saves on single and mixed selections of each kind=300",
                     "pkg/score/pitch.blood", "pkg/edit/voices_tests.blood", "pkg/edit/links_tests.blood",
                     "pkg/edit/timing_tests.blood", "pkg/edit/shown_rests_tests.blood", "app/edittest/rest_marks.blood",
                     "pkg/mscx/links_tests.blood", "pkg/mscx/marks.blood", "pkg/mscx/playback.blood",
                     "pkg/mscx/save_tests.blood", "app/bscore/cut_dynamics_tests.blood",
                     "pkg/edit/inserting_tests.blood", "pkg/musicxml/slurs.blood", "pkg/musicxml/tuplets.blood", "pkg/musicxml/pedals.blood",
                     "pkg/musicxml/glissandi.blood", "pkg/mscx/connector_tests.blood", "pkg/mscx/chords.blood",
                     "app/edittest/barlines.blood", "app/edittest/change.blood", "app/edittest/heading_tests.blood", "app/edittest/labels.blood",
                     "app/edittest/imports.blood", "app/edittest/properties.blood", "app/edittest/isolated.blood", "pkg/mei/import_tests.blood", "pkg/guitarpro/import_tests.blood", "pkg/musicxml/check_tests.blood",
                     "app/edittest/pass_midi.blood", "app/edittest/span_tests.blood", "app/edittest/tie_grips_tests.blood",
                     "app/edittest/chord_tests.blood", "app/edittest/cross_staff.blood", "app/edittest/repeat_tests.blood", "app/edittest/meter_tests.blood", "app/edittest/staff_types.blood"]
    yield "narrow", [sys.executable, "-IB", Path(__file__).with_name("narrow.py")]
    yield "studio", [sys.executable, "-IB", Path(__file__).with_name("studio.py")]
    yield "marks", [ROOT / "tools/edittest.sh", "--marks", "--seed", str(args.seed), "--count", str(args.count)]
    yield "bagpipes", [sys.executable, "-IB", Path(__file__).with_name("bagpipes.py")]
    yield "hymns", [ROOT / "tools/edittest.sh", "--check-hymns"]
    yield "imports", [ROOT / "tools/edittest.sh", "--imports", "--seconds", str(args.seconds)]
    yield "properties", [ROOT / "tools/edittest.sh", "--properties", "--seconds", str(args.seconds)]
    yield "regress", [*runner, "--midi", "--local-regressions", "--regress"]
    yield "edit", [*runner, "--midi", "--local-regressions", *sample]
    yield "layout", [*runner, "--layout", *sample]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--plain", action="store_true", help="only run verified conversions")
    mode.add_argument("--imports", action="store_true", help="verify the first native archive of every imported score")
    mode.add_argument("--properties", action="store_true", help="compare every read setting with the first native reopen")
    mode.add_argument("--nightly", action="store_true", help="run every stage in report-only mode")
    parser.add_argument("--extra", action="store_true", help="only supplemental imports or isolated native property probes")
    parser.add_argument("--seconds", type=int, default=120, help="budget per edit or layout batch")
    parser.add_argument("--seed", type=int, default=time.time_ns())
    parser.add_argument("--count", type=int, default=20)
    parser.add_argument("scores", nargs="*", help="plain files or directories, or import files or extensions")
    args = parser.parse_args()
    if min(args.seconds, args.count) < 1 or not 0 <= args.seed < 2**64:
        parser.error("use positive budgets and an unsigned 64-bit seed")
    if args.extra and (not (args.imports or args.properties) or args.scores):
        parser.error("--extra requires --imports or --properties without scores")
    if args.imports:
        return archives(args.scores, args.seconds, args.extra)
    if args.properties:
        return properties(args.scores, args.seconds, args.extra)
    with tempfile.TemporaryDirectory(prefix="edittest-chords-") as chords:
        return run(args, chords)


def run(args, chords):
    status = 0
    for name, command in stages(args):
        env = os.environ.copy()
        if name in ("writes", "marks"):
            env["EDITTEST_CHORDS"] = chords
        if name == "writes":
            env["BLOOD_NO_VERDICT_CACHE"] = "1"
            engraving = Path(env["REFERENCE"]).resolve() / "src/src/engraving/tests"
            env["EDIT_TEST_DATA"] = env["MSCX_ENGRAVING_TESTS"] = str(engraving)
        if name == "plain":
            # plain.py can retry a failed batch on smaller groups.
            env["EDITTEST_MSCORE"] = env["MSCORE"]
            env["MSCORE"] = str(Path(__file__).with_name("oracle.sh"))
        if name in ("filters", "writes"):
            env["STUDIO_SCORES"] = str(Path(env["REFERENCE"]).resolve() / "src/vtest/scores")
        print(f"BEGIN {name}", flush=True)
        code = subprocess.run(command, env=env, cwd=ROOT if name in ("filters", "writes") else None).returncode
        print(f"END {name} exit {code}", flush=True)
        # A refusal with a reference output is 'missing' in plain.py.
        # Don't let a later clean batch erase this or a budget timeout.
        status = max(status, code if code >= 0 else 1)
    return status


if __name__ == "__main__":
    sys.exit(main())
