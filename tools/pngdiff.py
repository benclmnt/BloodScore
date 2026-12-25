#!/usr/bin/env -S uv run --script
# SPDX-License-Identifier: MIT
# /// script
# dependencies = ["pillow>=11"]
# ///
"""Compare page PNGs by visible channel and alpha error, not PNG encoding."""

import argparse
from pathlib import Path

from PIL import Image, ImageChops


def compare(ref, cur, tolerance, allowed, diff):
    if ref.size != cur.size:
        print(f"size mismatch: reference {ref.size}, current {cur.size}")
        return False
    w, h = ref.size
    count = peak = 0
    mask = Image.new("L", (w, h)) if diff else None
    # No full-page intermediate copies: at 1200 dpi a single A4 RGBA
    # page is over 500 MB. Ignore hidden RGB at zero alpha on both sides.
    for y in range(0, h, 128):
        box = (0, y, w, min(y + 128, h))
        a = ref.crop(box).convert("RGBA").convert("RGBa")
        b = cur.crop(box).convert("RGBA").convert("RGBa")
        r, g, b, alpha = ImageChops.difference(a, b).split()
        err = ImageChops.lighter(ImageChops.lighter(r, g), ImageChops.lighter(b, alpha))
        peak = max(peak, err.getextrema()[1])
        count += sum(err.histogram()[tolerance + 1 :])
        if mask is not None:
            mask.paste(err, (0, y))
    if mask is not None:
        mask.save(diff)
    print(f"{count}/{w*h} pixels over {tolerance}, max error {peak}, allowed {allowed}")
    return count <= allowed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path)
    parser.add_argument("current", type=Path)
    parser.add_argument("--tolerance", type=int, default=2, help="max channel error (0..255)")
    parser.add_argument("--allow", type=int, default=0, help="number of outlier pixels allowed")
    parser.add_argument("--diff", type=Path, help="write per-pixel maximum error as grayscale PNG")
    args = parser.parse_args()
    if not 0 <= args.tolerance <= 255 or args.allow < 0:
        parser.error("expected --tolerance 0..255 and --allow >= 0")
    with Image.open(args.reference) as ref, Image.open(args.current) as cur:
        return not compare(ref, cur, args.tolerance, args.allow, args.diff)


if __name__ == "__main__":
    raise SystemExit(main())
