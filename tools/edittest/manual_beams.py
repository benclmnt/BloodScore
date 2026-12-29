# SPDX-License-Identifier: MIT
"""Compare bar positions and check contacts on marked manual-beam fixtures."""
import argparse
from collections import Counter
from itertools import pairwise
import os
from pathlib import Path
import shutil
import sys
import tempfile
import xml.etree.ElementTree as ET
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from beams import draw
from mix import render


def variants(source, folder):
    # Treat every input as read-only. Preserve the archive's style and
    # page setup, so the same breaks can be compared on later pages.
    with zipfile.ZipFile(source) as archive:
        name, = (n for n in archive.namelist() if n.endswith(".mscx") and "/" not in n)
        original = archive.read(name)
        for setup in ("original", "free", "line", "nobreak"):
            for heights in ("manual", "auto"):
                root = ET.fromstring(original)
                score = root.find("Score")
                locks = score.find("SystemLocks")
                if locks is None or not score.findall(".//Beam/Fragment"):
                    raise ValueError(f"{source.name} needs system locks and manual beam heights")
                if setup != "original":
                    score.remove(locks)
                    if setup != "free":
                        # End the group here or keep the following bar beside it.
                        bars = {m.findtext("eid"): m for m in score.findall("Staff/Measure") if m.find("eid") is not None}
                        for lock in locks.findall("systemLock"):
                            bar = bars[lock.findtext("endMeasure")]
                            for br in bar.findall("LayoutBreak"):
                                if br.findtext("subtype") in ("nobreak", "line"):
                                    bar.remove(br)
                            ET.SubElement(ET.SubElement(bar, "LayoutBreak"), "subtype").text = setup
                if heights == "auto":
                    for beam in score.iter("Beam"):
                        for fragment in beam.findall("Fragment"):
                            beam.remove(fragment)
                path = folder / f"{source.stem}-{setup}-{heights}.mscz"
                if setup == "original" and heights == "manual":
                    shutil.copyfile(source, path)
                    yield path
                    continue
                with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as copy:
                    for entry in archive.namelist():
                        copy.writestr(entry, ET.tostring(root, encoding="utf-8") if entry == name else archive.read(entry))
                yield path


def contours(node):
    # The SVG writer emits absolute points and cubic outlines. Keep the
    # hole in a flat separate from its outside contour.
    if "points" in node.attrib:
        (x, y), (u, v) = (tuple(map(float, p.split(","))) for p in node.attrib["points"].split())
        if u != x:
            raise ValueError("expected a vertical stroke")
        r = float(node.attrib["stroke-width"]) / 2
        return [[(x-r, y), (x+r, y), (x+r, v), (x-r, v), (x-r, y)]]
    paths = []
    tokens = iter(node.attrib["d"].split())
    for token in tokens:
        op = token[0]
        p = tuple(map(float, token[1:].split(",")))
        if op == "M":
            paths.append([p])
        elif op == "L":
            paths[-1].append(p)
        elif op == "C":
            q, end = (tuple(map(float, next(tokens).split(","))) for _ in range(2))
            axes = list(zip(paths[-1][-1], p, q, end))
            for step in range(1, 33):
                t = step / 32
                u = 1 - t
                paths[-1].append(tuple(a*u**3 + 3*b*u*u*t + 3*c*u*t*t + d*t**3 for a, b, c, d in axes))
        else:
            raise ValueError(f"unexpected SVG operation {op}")
    for path in paths:
        if path[-1] != path[0]:
            path.append(path[0])
    return paths


class Ink:
    def __init__(self, node):
        self.paths = contours(node)
        xs, ys = zip(*(p for path in self.paths for p in path))
        self.box = min(xs), min(ys), max(xs), max(ys)

    def contains(self, p):
        x, y = p
        return sum((a > y) != (b > y) and x < u + (y-a)*(v-u)/(b-a)
                   for path in self.paths for (u, a), (v, b) in pairwise(path)) % 2

    def meets(self, other):
        x, y, u, v = self.box
        a, b, c, d = other.box
        if u < a or c < x or v < b or d < y:
            return False
        if self.contains(other.paths[0][0]) or other.contains(self.paths[0][0]):
            return True
        for path in self.paths:
            for p, q in pairwise(path):
                for line in other.paths:
                    for r, s in pairwise(line):
                        if side(p, q, r)*side(p, q, s) < 0 and side(r, s, p)*side(r, s, q) < 0:
                            return True
        return False


def side(p, q, r):
    return (q[0]-p[0])*(r[1]-p[1]) - (q[1]-p[1])*(r[0]-p[0])


def contacts(page, target):
    beams = [Ink(e) for e in page.iter() if e.get("class") == "Beam"]
    marks = [Ink(e) for e in page.iter() if e.get("class") == target and
             "#ff0000" in (e.get("stroke"), e.get("fill"))]
    if marks and not beams:
        raise ValueError("marked page has no beams")
    if target == "Accidental":
        beams.extend(Ink(e) for e in page.iter() if e.get("class") == "Stem")
    bad = [m.box[:2] for m in marks if any(m.meets(b) for b in beams) != (target == "Stem")]
    return len(marks), sorted(bad)


def bar_lines(page):
    bars = Counter(e.attrib["points"] for e in page.iter() if e.get("class") == "BarLine")
    if not bars:
        raise ValueError("missing bar lines")
    return bars


def pages(folder, score):
    files = {}
    for path in folder.glob(f"{score.stem}-*.svg"):
        number = path.stem.rsplit("-", 1)[1]
        if number.isdecimal():
            files[int(number)] = ET.parse(path).getroot()
    if not files or sorted(files) != list(range(1, len(files)+1)):
        raise ValueError(f"incomplete SVG pages for {score.name}")
    return files


def compare(root, score, target):
    ref = pages(root / "reference", score)
    current = pages(root / "current", score)
    back = pages(root / "reopen", score)
    failed = False
    if ref.keys() != current.keys() or current.keys() != back.keys():
        print(score.name, "page counts", len(ref), len(current), len(back))
        failed = True
    counts = []
    for stage, drawings in [("reference", ref), ("live", current), ("reopen", back)]:
        total = hits = 0
        for n, page in sorted(drawings.items()):
            count, bad = contacts(page, target)
            total += count
            hits += len(bad)
            if stage != "reference":
                if bad:
                    print(score.name, stage, "page", n, target, "first fault at", bad[0])
                    failed = True
                if n in ref:
                    a, b = bar_lines(ref[n]), bar_lines(page)
                    if a != b:
                        print(score.name, stage, "page", n, "bar positions", list(a-b)[:2], "vs", list(b-a)[:2])
                        failed = True
        counts.append((hits, total))
    print(score.name, target, "faults/marked reference live reopened", *[f"{n}/{m}" for n, m in counts])
    return failed or counts[0][1] == 0 or len({m for _, m in counts}) != 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stems", type=Path)
    parser.add_argument("flats", type=Path)
    args = parser.parse_args()
    if args.stems.stem == args.flats.stem:
        parser.error("the two inputs need different names")
    with tempfile.TemporaryDirectory(prefix="manual-beams-") as tmp:
        root = Path(tmp)
        scores = {p: target for source, target in [(args.stems, "Stem"), (args.flats, "Accidental")]
                  for p in variants(source, root)}
        draw(root, scores)
        saved = root / "saved"
        saved.mkdir()
        render(os.environ["BSCORE"], [(p, saved / p.name) for p in scores], root)
        reopened = root / "reopen"
        reopened.mkdir()
        render(os.environ["BSCORE"], [(saved / p.name, reopened / f"{p.stem}.svg") for p in scores], root)
        failures = sum(compare(root, p, target) for p, target in scores.items())
        return int(failures != 0)


if __name__ == "__main__":
    raise SystemExit(main())
