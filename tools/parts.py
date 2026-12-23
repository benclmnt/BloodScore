#!/usr/bin/env python3
"""Compare the part scores we make from a master score with MuseScore's.

    tools/parts.py [NAME ...]

Default corpus: all vtest scores. MuseScore reads the score itself (from its own plain 4.7 files it takes wrong
style defaults) and writes the parts with `--score-parts`, cached in reference/cache/parts as NAME@<n>.mscx. We
read what MuseScore saves for the score, from reference/cache/mscx (`tools/compare.sh mscx` makes those). Both sides are read and written
by our own reader and writer, so this tests `ms_score.Doc.add_excerpt` for everything those two support.
"""
import base64, concurrent.futures, io, json, os, pathlib, re, subprocess, sys, tempfile, zipfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
GIT = subprocess.run(["git", "rev-parse", "--path-format=absolute", "--git-common-dir"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
REFERENCE = pathlib.Path(os.environ.get("REFERENCE", pathlib.Path(GIT).parent / "reference"))
MSCORE = os.environ.get("MSCORE", REFERENCE / "MuseScore 4.app/Contents/MacOS/mscore")
CACHE = REFERENCE / "cache" / "parts"
OUT = ROOT / "out" / "parts"


def reference_parts(score):
    done = CACHE / (score.stem + ".done")
    if done.exists():
        return
    with tempfile.TemporaryDirectory() as tmp:
        out = pathlib.Path(tmp) / "parts.json"
        try:
            subprocess.run([MSCORE, "-F", "--score-parts", "-o", out, score], capture_output=True, timeout=120)
            parts = json.loads(out.read_text())["partsBin"]
        except (OSError, ValueError, subprocess.TimeoutExpired):
            return
    for i, data in enumerate(parts):
        z = zipfile.ZipFile(io.BytesIO(base64.b64decode(data)))
        name = next(n for n in z.namelist() if n.endswith(".mscx") and "/" not in n)
        (CACHE / f"{score.stem}@{i}.mscx").write_bytes(z.read(name))
        (CACHE / f"{score.stem}@{i}.mss").write_bytes(z.read("score_style.mss"))
    done.write_text(f"{len(parts)}\n")


def readable(text):
    """A saved score without the measures layout made for multimeasure rests."""
    return re.sub(rb" *<Measure[^>]*>\s*(?:(?!</Measure>).)*?<multiMeasureRest>.*?</Measure>\n", b"", text, flags=re.S)


def told(text):
    """What to compare: neither ids, nor the paper of this computer, nor MIDI ports, which only masters save,
    nor what the reader for old files sets outside test mode,
    nor the fallback font copied texts name after a symbol."""
    text = re.sub(r"<eid>.*?</eid>", "<eid/>", text)
    text = text.replace('<font face="FreeSerif"/>', "")
    return re.sub(r" *<(page(?!TwoSided)\w+|midiPort|midiChannel|tiePlacementChord)>.*\n", "", text)


def main():
    CACHE.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    for f in OUT.iterdir():
        f.unlink()
    saved = REFERENCE / "cache" / "mscx"
    # Two files of one name would share a saved score.
    names = [f.stem for f in (REFERENCE / "src/vtest/scores").iterdir()]
    scores = [f for f in sorted((REFERENCE / "src/vtest/scores").glob("*.msc[xz]"))
              if names.count(f.stem) == 1 and (saved / f"{f.stem}.mscx").exists() and (len(sys.argv) == 1 or f.stem in sys.argv[1:])]
    with concurrent.futures.ThreadPoolExecutor(8) as pool:
        list(pool.map(reference_parts, scores))
    rows = []
    for s in scores:
        done = CACHE / (s.stem + ".done")
        if done.exists():
            rows.append(f"{s.stem}\t{done.read_text().strip()}")
    (OUT / "list.txt").write_text("\n".join(rows))
    for s in scores:
        (OUT / f"{s.stem}.mscx").write_bytes(readable((saved / f"{s.stem}.mscx").read_bytes()))
        for f in CACHE.glob(f"{s.stem}@*.mscx"):
            (OUT / f.name).write_bytes(readable(f.read_bytes()))
    env = dict(os.environ, MSCX_PARTS=str(OUT))
    run = subprocess.run(["blood", "test", "pkg/mscx", "-k", "part scores", "--show-output", "--timeout", "600"], cwd=ROOT, env=env, capture_output=True, text=True)
    same, differ = 0, []
    for ref in sorted(OUT.glob("*.ref")):
        ours = ref.with_suffix(".ours")
        if ours.exists() and told(ours.read_text()) == told(ref.read_text()):
            same += 1
        else:
            differ.append(ref.stem)
    if same + len(differ) == 0:
        print(run.stdout[-3000:], run.stderr[-3000:])
    for name in differ:
        print("DIFF", name)
    print(f"parts: {same} same, {len(differ)} differ, from {len(rows)} of {len(scores)} scores (diff out/parts/NAME.{{ref,ours}})")
    return 1 if differ or same == 0 else 0


sys.exit(main())
