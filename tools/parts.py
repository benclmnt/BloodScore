#!/usr/bin/env python3
"""Compare the part scores we make from a master score with MuseScore's.

    tools/parts.py [NAME|SCORE|DIR ...]

Default corpus: all vtest scores; a NAME is one of them. MuseScore reads the score itself (from its own plain 4.7 files it takes wrong
style defaults) and writes the parts with `--score-parts`, cached in reference/cache/parts as NAME@<n>.mscx. We
read what MuseScore saves for the score, cached in reference/cache/mscx like the references of `tools/compare.sh
mscx`. Both sides are read and written by our own reader and writer, so this tests `ms_score.Doc.add_excerpt` for
everything those two support.
"""
import base64, concurrent.futures, hashlib, io, json, os, pathlib, re, shutil, subprocess, sys, tempfile, zipfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
GIT = subprocess.run(["git", "rev-parse", "--path-format=absolute", "--git-common-dir"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
REFERENCE = pathlib.Path(os.environ.get("REFERENCE", pathlib.Path(GIT).parent / "reference"))
MSCORE = os.environ.get("MSCORE", REFERENCE / "MuseScore 4.app/Contents/MacOS/mscore")
CACHE = REFERENCE / "cache" / "parts"
SAVED = REFERENCE / "cache" / "mscx"
OUT = ROOT / "out" / "parts"


def key(score):
    """What files of a score are named by, as `key` in tools/compare.sh."""
    return f"{score.stem}_{score.suffix[1:]}_{hashlib.sha1(score.read_bytes()).hexdigest()[:10]}"


def reference(score):
    """Has MuseScore save the score and its parts, unless they are cached."""
    saved = SAVED / (key(score) + ".mscx")
    if not saved.exists():
        with tempfile.TemporaryDirectory(dir=SAVED, prefix=".run.") as tmp:
            out = pathlib.Path(tmp) / saved.name
            try:
                run = subprocess.run([MSCORE, "-F", "-t", "-o", out, score], capture_output=True, timeout=300)
            except subprocess.TimeoutExpired:
                return
            if run.returncode != 0 or not out.exists():
                return
            shutil.move(out, saved)
    done = CACHE / (key(score) + ".done")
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
        (CACHE / f"{key(score)}@{i}.mscx").write_bytes(z.read(name))
        (CACHE / f"{key(score)}@{i}.mss").write_bytes(z.read("score_style.mss"))
    done.write_text(f"{len(parts)}\n")


def readable(text):
    """A saved score without the measures layout made for multimeasure rests."""
    return re.sub(rb" *<Measure[^>]*>\s*(?:(?!</Measure>).)*?<multiMeasureRest>.*?</Measure>\n", b"", text, flags=re.S)


def told(text):
    """What to compare: neither ids (a part names elements of the master, which isn't read along with it), nor the paper of this computer, nor MIDI ports, which only masters save,
    nor what the reader for old files sets outside test mode,
    nor the fallback font copied texts name after a symbol."""
    text = re.sub(r"<eid>.*?</eid>", "<eid/>", text)
    text = text.replace('<font face="FreeSerif"/>', "")
    text = re.sub(r" *<family>FreeSerif</family>\n(?= *<text>.*<sym>)", "", text)
    return re.sub(r" *<(page(?!TwoSided)\w+|midiPort|midiChannel|tiePlacementChord|linkedTo)>.*\n", "", text)


def main():
    CACHE.mkdir(parents=True, exist_ok=True)
    SAVED.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    for f in OUT.iterdir():
        f.unlink()
    args = sys.argv[1:]
    scores = [f for f in sorted((REFERENCE / "src/vtest/scores").glob("*.msc[xz]")) if not args or f.stem in args]
    for a in map(pathlib.Path, args):
        if a.is_dir(): scores += sorted(a.glob("*.msc[xz]"))
        elif a.is_file(): scores.append(a)
    with concurrent.futures.ThreadPoolExecutor(3) as pool:
        list(pool.map(reference, scores))
    rows = []
    for name in map(key, scores):
        done = CACHE / (name + ".done")
        if not done.exists():
            continue
        rows.append(f"{name}\t{done.read_text().strip()}")
        (OUT / f"{name}.mscx").write_bytes(readable((SAVED / f"{name}.mscx").read_bytes()))
        for f in CACHE.glob(f"{name}@*.mscx"):
            (OUT / f.name).write_bytes(readable(f.read_bytes()))
    (OUT / "list.txt").write_text("\n".join(rows))
    env = dict(os.environ, MSCX_PARTS=str(OUT))
    run = subprocess.run(["blood", "test", "pkg/mscx", "-k", "part scores", "--release", "--show-output", "--timeout", "600"], cwd=ROOT, env=env, capture_output=True, text=True)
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
