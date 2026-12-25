#!/usr/bin/env -S uv run --script
# SPDX-License-Identifier: MIT
# /// script
# dependencies = ["pillow>=11"]
# ///
"""Verify --png-encoder fast against zlib on whole scores, including hidden RGB.

Run with a built bscore, e.g. tools/png-fast.py reference/corpus/big.
The timings include writing every page, not decoding or verification.
"""

import argparse
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from time import monotonic

from PIL import Image


# The exporter accepts at most this many pixels. Do not disable Pillow's
# oversized-input check altogether for the 140 Mpx orchestral pages.
Image.MAX_IMAGE_PIXELS = 536870911


def verify(a, b):
    with Image.open(a) as ref, Image.open(b) as cur:
        if ref.size != cur.size or ref.mode != "RGBA" or cur.mode != "RGBA":
            raise ValueError(f"{b}: expected RGBA {ref.size}, got {cur.mode} {cur.size}")
        if ref.info.get("dpi") != cur.info.get("dpi"):
            raise ValueError(f"{b}: resolution differs")
        # No premultiplication or tolerance. Avoid making a third full page.
        for y in range(0, ref.height, 128):
            box = (0, y, ref.width, min(y + 128, ref.height))
            if ref.crop(box).tobytes() != cur.crop(box).tobytes():
                raise ValueError(f"{b}: RGBA mismatch at rows {y}..{box[3]}")


def export(exe, score, folder, mode):
    folder.mkdir()
    before = monotonic()
    job = subprocess.Popen([exe, "-F", "-t", "--png-encoder", mode, "-o", folder / "p.png", score])
    _, status, usage = os.wait4(job.pid, 0)
    job.returncode = os.waitstatus_to_exitcode(status)
    elapsed = monotonic() - before
    if job.returncode:
        raise subprocess.CalledProcessError(job.returncode, job.args)
    pages = {p.name: p for p in folder.glob("p-*.png")}
    if not pages:
        raise ValueError(f"{score}: no pages for {mode}")
    size = sum(p.stat().st_size for p in pages.values())
    return pages, (elapsed, usage.ru_utime + usage.ru_stime, usage.ru_maxrss, size)


def check(exe, score):
    with TemporaryDirectory() as tmp:
        ref, baseline = export(exe, score, Path(tmp) / "zlib", "zlib")
        cur, fast = export(exe, score, Path(tmp) / "fast", "fast")
        if ref.keys() != cur.keys():
            raise ValueError(f"{score}: page sets differ")
        for name in sorted(ref):
            verify(ref[name], cur[name])
        return len(ref), baseline, fast


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bscore", type=Path, default=Path(__file__).resolve().parents[1] / "app/bscore/bscore")
    parser.add_argument("scores", nargs="+", type=Path)
    args = parser.parse_args()
    count = pages = 0
    print("score\tpages\tzlib_s\tcpu_s\tmaxrss\tbytes\tfast_s\tcpu_s\tmaxrss\tbytes")
    for src in args.scores:
        scores = sorted(p for p in src.iterdir() if p.suffix in {".mscx", ".mscz"}) if src.is_dir() else [src]
        for score in scores:
            try:
                n, baseline, fast = check(args.bscore, score)
            except Exception as error:
                raise SystemExit(f"FAIL {score}: {error}") from error
            print(score, n, *baseline, *fast, sep="\t", flush=True)
            count += 1
            pages += n
    if not count:
        raise SystemExit("no scores")
    print(f"PASS {count} scores, {pages} pages, identical RGBA")


if __name__ == "__main__":
    main()
