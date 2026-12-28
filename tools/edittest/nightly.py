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
import imports
import plain


def archives(scores, seconds):
    # Use the same foreign fixtures as the SVG comparison. Resume after
    # the last announced file if an importer traps or times out.
    if scores:
        paths = [os.path.abspath(p) for p in imports.files(scores)]
    else:
        # Also cover MNX, alternate suffixes and upper-case fixtures on
        # case-sensitive hosts. Only the format determines the reader.
        extensions = {*imports.FORMATS, "mnx", "gtp", "midi", "kar", "bmw", "scw"}
        root = Path(os.environ["REFERENCE"]).resolve() / "src/src/importexport"
        paths = sorted(str(p) for p in root.rglob("*.*") if p.suffix[1:].lower() in extensions and p.is_file())
    passed = refused = failed = 0
    start = 0
    while start < len(paths):
        batch = paths[start:start + 64]
        try:
            result = subprocess.run([os.environ["EDITTEST_DRIVER"], "--check-imports", *batch],
                                    stdout=subprocess.PIPE, timeout=seconds)
            output, code = result.stdout, result.returncode
        except subprocess.TimeoutExpired as error:
            output, code = error.stdout or b"", 124
        lines = output.decode(errors="replace").splitlines()
        for line in lines:
            print(line, flush=True)
        done = [line for line in lines if line.startswith(("PASS ", "REFUSED ", "FAIL "))]
        passed += sum(line.startswith("PASS ") for line in done)
        refused += sum(line.startswith("REFUSED ") for line in done)
        errors = sum(line.startswith("FAIL ") for line in done)
        failed += errors
        start += len(done)
        if len(done) < len(batch):
            failed += 1
            print(f"FAIL {paths[start]} import batch stopped (exit {code})", flush=True)
            start += 1
        elif code != int(errors > 0):
            failed += 1
            print(f"FAIL unexpected import exit {code}", flush=True)
    print(f"IMPORTS {passed} passed, {refused} refused, {failed} failed of {len(paths)}")
    return 1 if failed else 0 if passed else 2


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
    yield "writes", ["blood", "test", "--frozen", "app/bscore/verify_tests.blood", "app/studio/keep_tests.blood", "app/studio/state_tests.blood",
                     "app/studio/edittest_tests.blood",
                     "pkg/edit/inserting_tests.blood", "pkg/musicxml/slurs.blood", "pkg/musicxml/tuplets.blood", "pkg/musicxml/pedals.blood",
                     "pkg/musicxml/glissandi.blood", "pkg/mscx/connector_tests.blood", "pkg/mscx/chords.blood",
                     "app/edittest/barlines.blood", "app/edittest/change.blood", "app/edittest/heading_tests.blood", "app/edittest/labels.blood",
                     "app/edittest/imports.blood", "pkg/mei/import_tests.blood", "pkg/guitarpro/import_tests.blood", "pkg/musicxml/check_tests.blood",
                     "app/edittest/pass_midi.blood", "app/edittest/span_tests.blood", "app/edittest/tie_grips_tests.blood",
                     "app/edittest/chord_tests.blood", "app/edittest/cross_staff.blood", "app/edittest/repeat_tests.blood", "app/edittest/meter_tests.blood", "app/edittest/staff_types.blood"]
    yield "narrow", [sys.executable, "-IB", Path(__file__).with_name("narrow.py")]
    yield "studio", [sys.executable, "-IB", Path(__file__).with_name("studio.py")]
    yield "marks", [ROOT / "tools/edittest.sh", "--marks", "--seed", str(args.seed), "--count", str(args.count)]
    yield "hymns", [ROOT / "tools/edittest.sh", "--check-hymns"]
    yield "imports", [ROOT / "tools/edittest.sh", "--imports", "--seconds", str(args.seconds)]
    yield "regress", [*runner, "--midi", "--regress"]
    yield "edit", [*runner, "--midi", *sample]
    yield "layout", [*runner, "--layout", *sample]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--plain", action="store_true", help="only run verified conversions")
    mode.add_argument("--imports", action="store_true", help="verify the first native archive of every imported score")
    mode.add_argument("--nightly", action="store_true", help="run every stage in report-only mode")
    parser.add_argument("--seconds", type=int, default=120, help="budget per edit or layout batch")
    parser.add_argument("--seed", type=int, default=time.time_ns())
    parser.add_argument("--count", type=int, default=20)
    parser.add_argument("scores", nargs="*", help="plain files or directories, or import files or extensions")
    args = parser.parse_args()
    if min(args.seconds, args.count) < 1 or not 0 <= args.seed < 2**64:
        parser.error("use positive budgets and an unsigned 64-bit seed")
    if args.imports:
        return archives(args.scores, args.seconds)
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
