# SPDX-License-Identifier: MIT
"""Compare bar positions and check contacts on marked manual-beam fixtures."""
import argparse
from collections import Counter
import os
from pathlib import Path
import shutil
import sys
import tempfile
import xml.etree.ElementTree as ET
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from beams import draw
from ink import Ink, pages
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
