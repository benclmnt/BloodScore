# SPDX-License-Identifier: MIT
"""Sweep straight and curved brass lines past flats on the same beat."""
from itertools import product
import os
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ink import Ink, pages
from mix import render


def scores():
    # Keep the line on C5 and step the accidental out to a clear octave.
    flats = [(61, 9), (63, 11), (64, 6), (66, 8), (68, 10), (70, 12), (71, 7)]
    for direction, straight, owner in product(("plop", "scoop"), range(2), ("same", "first", "second")):
        high = direction == "plop"
        line = f"<ChordLine><subtype>{3 if high else 4}</subtype><straight>{straight}</straight></ChordLine>"
        head = f"<Note><pitch>72</pitch><tpc>14</tpc>{line}</Note>"
        neighbours = [(pitch+12, tpc) for pitch, tpc in flats] if high else [*reversed(flats[:-1]), (59, 7)]
        for steps, (pitch, tpc) in enumerate(neighbours, 1):
            sign = ("<Note><Accidental><role>1</role><subtype>accidentalFlat</subtype></Accidental>"
                    f"<pitch>{pitch}</pitch><tpc>{tpc}</tpc></Note>")
            notes = [head, sign] if owner == "first" else [sign, head]
            if owner == "same":
                notes = [head + sign if high else sign + head]
            voices = "".join(f"<voice><Chord><durationType>whole</durationType>{n}</Chord></voice>" for n in notes)
            source = ("<museScore version='4.70'><Score><Part><Staff/></Part>"
                      f"<Staff><Measure>{voices}</Measure></Staff></Score></museScore>")
            yield f"{direction}-{'straight' if straight else 'curve'}-{owner}-{steps}", source


def collision(page):
    line, = [e for e in page.iter() if e.get("class") == "ChordLine"]
    flat, = [e for e in page.iter() if e.get("class") == "Accidental"]
    if any("transform" in e.attrib for e in (line, flat)):
        raise ValueError("expected page coordinates")
    return Ink(line, stroke=True).meets(Ink(flat))


def sweep(root):
    binary = os.environ["BSCORE"]
    live, back = root / "live", root / "reopen"
    live.mkdir()
    back.mkdir()
    inputs = []
    for name, xml in scores():
        score = root / f"{name}.mscx"
        score.write_text(xml)
        inputs.append(score)
    render(binary, [(p, live / p.with_suffix(".svg").name) for p in inputs] +
           [(p, back / p.with_suffix(".mscz").name) for p in inputs], root)
    render(binary, [(back / p.with_suffix(".mscz").name, back / p.with_suffix(".svg").name) for p in inputs], root)
    failures = 0
    for score in inputs:
        bad = []
        for folder in (live, back):
            try:
                page, = pages(folder, score).values()
                if collision(page):
                    bad.append(folder.name)
            except (ValueError, KeyError) as error:
                bad.append(f"{folder.name} {error}")
        if bad:
            print("FAIL", score.stem, *bad)
            failures += 1
    print(f"Brass lines: {len(inputs)-failures} passed, {failures} failed of {len(inputs)}")
    return int(failures != 0)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="edittest-brass-") as tmp:
        raise SystemExit(sweep(Path(tmp)))
