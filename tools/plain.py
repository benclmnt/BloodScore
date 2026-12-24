#!/usr/bin/env python3
"""Compare conversions without `-t`, as people run the program, with MuseScore's.

    tools/plain.py [SCORE|DIR|GLOB ...]      default: vtest, all fixtures and corpus/big, as .mscx and .musicxml

tools/compare.sh passes `-t` to both sides, and some things only happen without it: notes whose pitch and spellings
disagree are mended, credits get a frame that fits, parts name the sounds of their instruments, synthesizer settings are
kept. Both programs convert 50 scores per process (`-j`), two processes at a time, so the default corpus takes ours 15 s.
MuseScore's outputs stay in reference/cache/plain; making all of them takes it about 20 minutes.

Not compared: random ids, dates, and the style, which MuseScore puts in a file beside a loose .mscx and we inside it.
Known differences are counted as such: those in KNOWN, and `<Beam>` without settings in files up to 2.07, which say nothing.
Exit 0 if nothing else differs. MuseScore itself varies in a few scores from run to run: delete the cached file to retry.
"""
import collections, hashlib, json, os, pathlib, re, shutil, subprocess, sys, tempfile
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor

ROOT = pathlib.Path(__file__).resolve().parent.parent
GIT = subprocess.run(["git", "rev-parse", "--path-format=absolute", "--git-common-dir"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
REFERENCE = pathlib.Path(os.environ.get("REFERENCE", pathlib.Path(GIT).parent / "reference"))
MSCORE = os.environ.get("MSCORE", REFERENCE / "MuseScore 4.app/Contents/MacOS/mscore")
CACHE = REFERENCE / "cache" / "plain"
OUT = ROOT / "out" / "plain"
DEFAULT = ["src/vtest/scores/*.msc[xz]", "src/src/**/*.msc[xz]", "src/src/importexport/musicxml/tests/data/*.xml", "src/src/importexport/**/*.mxl", "corpus/big/*.msc[xz]"]
FORMATS = ("mscx", "musicxml")
KNOWN = {
    # MuseScore leaves out the end of a line, and has lost the line when it opens the file again.
    "volta-3.mscx", "testSlurs2.mscx",
    # It mends a pitch to more than 127 and then draws the note 10000 lines from the staff.
    "high-pitch.gp-ref.musicxml", "high-pitch.gpx-ref.musicxml",
    # Its order of two lines at one place changes with `-t`, for no reason in the score.
    "testColorExport_ref.mscx", "testColorExport_ref.musicxml",
    # A bar line is linked to an id that nothing has.
    "testMultiMeasureRest2.mscx", "testMultiMeasureRest2_ref.mscx",
}


def key(score):
    """What files of a score are named by, as `key` in tools/compare.sh."""
    return f"{score.stem}_{score.suffix[1:]}_{hashlib.sha1(score.read_bytes()).hexdigest()[:10]}"


def convert(tool, folder, scores):
    """One process for all. A score that ends it doesn't take those after it along."""
    outputs = lambda name: [folder / f"{name}.{f}" for f in FORMATS]
    while scores:
        jobs = folder / f".{scores[0][1]}.json"
        jobs.write_text(json.dumps([{"in": str(path), "out": [str(o) for o in outputs(name)]} for path, name in scores]))
        try:
            subprocess.run([tool, "-F", "-j", jobs], capture_output=True, timeout=30 + 3 * len(scores))
        except subprocess.TimeoutExpired:
            pass
        jobs.unlink()
        left = [s for s in scores if not outputs(s[1])[-1].exists()]
        # Nothing came of the first one left, so try it alone, then go on without it.
        if len(scores) > 1 and left:
            convert(tool, folder, left[:1])
        scores = left[1:]


def in_batches(tool, folder, scores):
    folder.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(2) as pool:
        list(pool.map(lambda i: convert(tool, folder, scores[i:i + 50]), range(0, len(scores), 50)))


def lines(path):
    text = re.sub(r" *<Style>.*?</Style>\n", "", path.read_text(errors="replace"), flags=re.S)
    text = re.sub(r"<(eid|linkedTo)>.*?</", r"<\1></", text)
    return re.sub(r'(creationDate">|encoding-date>)[\d-]+', r"\1", text).splitlines()


def compare(name):
    """The verdict and what differs, for each format."""
    out = []
    for f in FORMATS:
        ref, ours = CACHE / f"{name}.{f}", OUT / f"{name}.{f}"
        if not ref.exists():
            continue
        if not ours.exists():
            out.append((f"{name}.{f}", "missing", []))
            continue
        a, b = lines(ref), lines(ours)
        if a == b:
            out.append((f"{name}.{f}", "same", []))
            continue
        a, b = collections.Counter(a), collections.Counter(b)
        diff = [f"-{x.strip()}" for x in (a - b)] + [f"+{x.strip()}" for x in (b - a)]
        beams = f == "mscx" and all(d in ("-<Beam>", "-</Beam>", "-<eid></eid>") for d in diff) and "-<Beam>" in diff
        out.append((f"{name}.{f}", "known" if beams or f"{name.rsplit('_', 2)[0]}.{f}" in KNOWN else "differs", diff))
    return out


def main():
    args = sys.argv[1:]
    paths = []
    for a in args or DEFAULT:
        p = pathlib.Path(a).absolute()
        if args and p.is_file(): paths.append(p)
        elif args and p.is_dir(): paths += sorted(x for x in p.iterdir() if x.suffix in (".mscx", ".mscz", ".xml", ".musicxml", ".mxl"))
        else: paths += sorted(REFERENCE.glob(a))
    scores = list({(k := key(p)): (p, k) for p in paths}.values())
    if not scores:
        sys.exit("no scores")
    CACHE.mkdir(parents=True, exist_ok=True)
    missing = [s for s in scores if not (CACHE / f"{s[1]}.none").exists() and not (CACHE / f"{s[1]}.musicxml").exists()]
    if missing:
        # It also writes a style, thumbnails and settings into the folder.
        with tempfile.TemporaryDirectory(dir=CACHE, prefix=".run.") as run:
            in_batches(MSCORE, pathlib.Path(run), missing)
            for _, name in missing:
                made = [pathlib.Path(run) / f"{name}.{f}" for f in FORMATS]
                if all(m.exists() for m in made):
                    for m in made: m.replace(CACHE / m.name)
                else: (CACHE / f"{name}.none").touch()
    shutil.rmtree(OUT, ignore_errors=True)
    scores = [s for s in scores if not (CACHE / f"{s[1]}.none").exists()]    # MuseScore can't open those
    in_batches(ROOT / "app/bscore/bscore", OUT, scores)
    with ProcessPoolExecutor(3) as pool:
        results = [r for rs in pool.map(compare, [s[1] for s in scores], chunksize=20) for r in rs]
    for name, verdict, diff in results:
        if verdict in ("differs", "missing"): print(verdict, name, *diff[:6])
    count = collections.Counter(r[1] for r in results)
    print("plain:", ", ".join(f"{n} {v}" for v, n in sorted(count.items())), f"of {len(results)} outputs from {len(scores)} scores")
    return 1 if count["differs"] or count["missing"] or not results else 0


if __name__ == "__main__":
    sys.exit(main())
