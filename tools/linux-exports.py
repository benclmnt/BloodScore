#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Compare the same bscore revision on two hosts without moving all the rendered pages."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile


FORMATS = ("mscx", "mscz", "musicxml", "mxl", "mei", "mid", "svg", "png", "pdf", "meta", "elements")


def digest(path):
    data = path.read_bytes()
    if not data:
        raise SystemExit(f"Empty output: {path}")
    if path.suffix == ".mei":
        # Even in test mode MEI records the wall clock in the publication statement.
        data = re.sub(rb'<date isodate="[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9:]{8}" />',
                      b'<date isodate="" />', data, count=1)
    return hashlib.sha256(data).hexdigest()


def export(cli, scores, fmt, root):
    # A separate directory keeps project sidecars apart and captures every numbered page.
    jobs = []
    for i, score in enumerate(scores):
        folder = root / str(i)
        folder.mkdir()
        if fmt in ("meta", "elements"):
            args = ["-F", "-t"] if fmt == "meta" else ["-F"]
            with (folder / "score.json").open("xb") as out:
                subprocess.run([cli, *args, "--score-" + fmt, score], check=True, stdout=out)
        else:
            jobs.append({"in": str(score), "out": str(folder / ("score." + fmt))})
    if jobs:
        job = root / "jobs.json"
        job.write_text(json.dumps(jobs), encoding="ascii")
        subprocess.run([cli, "-F", "-t", "-j", job], check=True)
    for i, score in enumerate(scores):
        folder = root / str(i)
        files = {p.relative_to(folder).as_posix(): digest(p) for p in folder.rglob("*") if p.is_file()}
        if fmt in ("svg", "png"):
            valid = any(re.fullmatch(r"score-0*1\." + fmt, name) for name in files)
        else:
            valid = "score." + ("json" if fmt in ("meta", "elements") else fmt) in files
        if not valid:
            raise SystemExit(f"No {fmt} for {score}")
        yield score.name, files


def main():
    here = Path(__file__).resolve().parent
    cli = here / "bin/bscore" if (here / "bin").is_dir() else here.parent / "app/bscore/bscore"
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scores", type=Path)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--record", type=Path)
    mode.add_argument("--check", type=Path)
    parser.add_argument("--formats", choices=FORMATS, nargs="+")
    args = parser.parse_args()
    scores = sorted(p for p in args.scores.resolve().iterdir() if p.suffix in (".mscx", ".mscz") and p.is_file())
    if not scores:
        parser.error("no scores found")
    if args.record and args.record.exists():
        parser.error("use a new file to record a baseline")
    baseline = json.loads(args.check.read_bytes()) if args.check else {}
    result = {"inputs": {p.name: digest(p) for p in scores}}
    if args.check and baseline["inputs"] != result["inputs"]:
        parser.error("baseline and current scores differ")
    formats = args.formats or [fmt for fmt in FORMATS if not args.check or fmt in baseline]
    if not formats or args.check and not set(formats).issubset(baseline):
        parser.error("baseline does not cover the requested formats")
    failed = False
    for fmt in formats:
        with tempfile.TemporaryDirectory() as scratch:
            result[fmt] = dict(export(os.environ.get("BSCORE", cli), scores, fmt, Path(scratch)))
        if args.check:
            changed = sorted(k for k in result[fmt].keys() | baseline[fmt].keys()
                             if result[fmt].get(k) != baseline[fmt].get(k))
            for name in changed:
                print(f"FAIL {fmt} {name}")
            failed |= bool(changed)
            print(f"{fmt}: {len(changed)} differences across {len(scores)} scores", flush=True)
        else:
            print(f"{fmt}: recorded {len(scores)} scores", flush=True)
    if args.record:
        with args.record.open("x", encoding="utf-8") as out:
            json.dump(result, out, sort_keys=True, indent=2)
    return int(failed)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, subprocess.CalledProcessError) as error:
        raise SystemExit(str(error))
