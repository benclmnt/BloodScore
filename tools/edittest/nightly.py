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
import plain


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
                     "app/edittest/pass_midi.blood", "app/edittest/span_tests.blood", "app/edittest/tie_grips_tests.blood",
                     "app/edittest/chord_tests.blood", "app/edittest/cross_staff.blood", "app/edittest/repeat_tests.blood", "app/edittest/meter_tests.blood", "app/edittest/staff_types.blood"]
    yield "narrow", [sys.executable, "-IB", Path(__file__).with_name("narrow.py")]
    yield "studio", [sys.executable, "-IB", Path(__file__).with_name("studio.py")]
    yield "marks", [ROOT / "tools/edittest.sh", "--marks", "--seed", str(args.seed), "--count", str(args.count)]
    yield "hymns", [ROOT / "tools/edittest.sh", "--check-hymns"]
    yield "regress", [*runner, "--midi", "--regress"]
    yield "edit", [*runner, "--midi", *sample]
    yield "layout", [*runner, "--layout", *sample]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--plain", action="store_true", help="only run verified conversions")
    mode.add_argument("--nightly", action="store_true", help="run every stage in report-only mode")
    parser.add_argument("--seconds", type=int, default=120, help="budget per edit or layout batch")
    parser.add_argument("--seed", type=int, default=time.time_ns())
    parser.add_argument("--count", type=int, default=20)
    parser.add_argument("scores", nargs="*", help="limit the plain stage to these files or directories")
    args = parser.parse_args()
    if min(args.seconds, args.count) < 1 or not 0 <= args.seed < 2**64:
        parser.error("use positive budgets and an unsigned 64-bit seed")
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
