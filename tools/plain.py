#!/usr/bin/env python3
"""Compare conversions without `-t`, as people run the program, with MuseScore's.

    tools/plain.py [--as FORMAT,...] [--sheet FILE.mss] [SCORE|DIR|GLOB ...]
        default: vtest, all fixtures and corpus/big, as mscx,musicxml; also mscz, mid, svg, pdf and png

tools/compare.sh passes `-t` to both sides, and some things only happen without it: notes whose pitch and spellings
disagree are mended, credits get a frame that fits, parts name the sounds of their instruments, synthesizer settings are
kept. Both programs convert 50 scores per process (`-j`), two processes at a time, so the default corpus takes ours 15 s.
MuseScore's outputs stay in reference/cache/plain; making all of them takes it about 20 minutes.

A project (mscz) is compared file by file: its parts, styles, settings, pictures and the size of the thumbnail (macOS
draws letters that small from bitmaps of its own, we from outlines: no pixel of a thumbnail is compared), but neither the order of the files nor
that of the tracks in the audio settings, which MuseScore takes from a hash table. PDF, PNG and SVG are compared as
tools/compare.sh does.

With --sheet both open the scores with that style (`-S`), as in tools/sheets; it needs scores of our own format.

Not compared: random ids, dates, and the style, which MuseScore puts in a file beside a loose .mscx and we inside it.
Known differences are counted as such: those in KNOWN, and `<Beam>` without settings in files up to 2.07, which say nothing.
Exit 0 if nothing else differs. MuseScore itself varies in a few scores from run to run: delete the cached file to retry.
"""
import argparse, collections, hashlib, json, os, pathlib, re, shutil, subprocess, sys, tempfile, zipfile
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor

ROOT = pathlib.Path(__file__).resolve().parent.parent
GIT = subprocess.run(["git", "rev-parse", "--path-format=absolute", "--git-common-dir"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
REFERENCE = pathlib.Path(os.environ.get("REFERENCE", pathlib.Path(GIT).parent / "reference"))
MSCORE = os.environ.get("MSCORE", REFERENCE / "MuseScore 4.app/Contents/MacOS/mscore")
BSCORE = os.environ.get("BSCORE", ROOT / "app/bscore/bscore")
CACHE = REFERENCE / "cache" / "plain"
OUT = ROOT / "out" / "plain"    # with a folder for each choice of formats, so that several can run at once
SHEET = []    # `-S FILE`
DEFAULT = ["src/vtest/scores/*.msc[xz]", "src/src/**/*.msc[xz]", "src/src/importexport/musicxml/tests/data/*.xml", "src/src/importexport/**/*.mxl", "corpus/big/*.msc[xz]"]
KNOWN = {
    # MuseScore leaves out the end of a line, and has lost the line when it opens the file again.
    "volta-3.mscx", "testSlurs2.mscx", "volta-3.mscz", "part-textlines-parts.mscz",
    # It mends a pitch to more than 127 and then draws the note 10000 lines from the staff.
    "high-pitch.gp-ref.musicxml", "high-pitch.gpx-ref.musicxml",
    # Its order of two lines at one place changes with `-t`, for no reason in the score.
    "testColorExport_ref.mscx", "testColorExport_ref.musicxml",
    # Its chord list holds on to two lines of the list for new scores, which it read before that of the style.
    "textstyles-ref.mscz",
    # A bar line is linked to an id that nothing has.
    "testMultiMeasureRest2.mscx", "testMultiMeasureRest2_ref.mscx",
}


def key(score):
    """What files of a score are named by, as `key` in tools/compare.sh."""
    return f"{score.stem}_{score.suffix[1:]}_{hashlib.sha1(score.read_bytes()).hexdigest()[:10]}"


def written(folder, name, fmt):
    """The files that converting to a format made: a score's pictures are one file per page."""
    if fmt not in ("svg", "png"):
        return [f] if (f := folder / f"{name}.{fmt}").exists() else []
    out = []
    while (f := folder / f"{name}-{len(out) + 1}.{fmt}").exists(): out.append(f)
    return out


def convert(tool, folder, scores, formats):
    """One process for all. A score that ends it doesn't take those after it along."""
    outputs = lambda name: [folder / f"{name}.{f}" for f in formats]
    while scores:
        jobs = folder / f".{scores[0][1]}.json"
        jobs.write_text(json.dumps([{"in": str(path), "out": [str(o) for o in outputs(name)]} for path, name in scores]))
        try:
            subprocess.run([tool, "-F", *SHEET, "-j", jobs], capture_output=True, timeout=30 + 3 * len(scores))
        except subprocess.TimeoutExpired:
            pass
        jobs.unlink()
        left = [s for s in scores if not written(folder, s[1], formats[-1])]
        # Nothing came of the first one left, so try it alone, then go on without it.
        if len(scores) > 1 and left:
            convert(tool, folder, left[:1], formats)
        scores = left[1:]


def in_batches(tool, folder, scores, formats):
    folder.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(2) as pool:
        list(pool.map(lambda i: convert(tool, folder, scores[i:i + 50], formats), range(0, len(scores), 50)))


def lines(text):
    text = re.sub(r"<(eid|linkedTo)>.*?</", r"<\1></", text)
    return re.sub(r'(creationDate">|encoding-date>)[\d-]+', r"\1", text).splitlines()


def loose(path):
    """A score on its own, without the style."""
    return lines(re.sub(r" *<Style>.*?</Style>\n", "", path.read_text(errors="replace"), flags=re.S))


def project(path):
    """The lines of all files of a project, each after the file's name."""
    out = []
    with zipfile.ZipFile(path) as z:
        for name in z.namelist():
            data = z.read(name)
            if name.endswith("audiosettings.json"):
                settings = json.loads(data)
                settings.get("tracks", []).sort(key=lambda t: json.dumps(t, sort_keys=True))
                data = json.dumps(settings, indent=1).encode()
            if name.startswith("Thumbnails/"): own = [f"{int.from_bytes(data[16:20])}x{int.from_bytes(data[20:24])}"]
            elif name.endswith((".png", ".ogg")) or name.startswith("Pictures/"): own = [hashlib.sha1(data).hexdigest()]
            else: own = lines(data.decode(errors="replace"))
            if name == "META-INF/container.xml": own.sort()
            out += [f"{name}: {l}" for l in own]
    return out


def compare(name, formats, folder, cache):
    """The verdict and what differs, for each format."""
    out = []
    for f in formats:
        ref, ours = written(cache, name, f), written(folder, name, f)
        known = f"{name.rsplit('_', 2)[0]}.{f}" in KNOWN
        if not ref:
            out.append((f"{name}.{f}", "no reference", []))
        elif len(ref) != len(ours):
            out.append((f"{name}.{f}", "missing", [f"{len(ref)} files, ours {len(ours)}"]))
        elif f in ("mscx", "musicxml", "mscz"):
            read = project if f == "mscz" else loose
            a, b = read(ref[0]), read(ours[0])
            if f == "mscz": a, b = sorted(a), sorted(b)
            if a == b:
                out.append((f"{name}.{f}", "same", []))
                continue
            a, b = collections.Counter(a), collections.Counter(b)
            diff = [f"-{x.strip()}" for x in (a - b)] + [f"+{x.strip()}" for x in (b - a)]
            beams = f != "musicxml" and "<Beam>" in "".join(diff) and all(d[0] == "-" and d.split(": ")[-1].strip("- ") in ("<Beam>", "</Beam>", "<eid></eid>") for d in diff)
            out.append((f"{name}.{f}", "known" if beams or known else "differs", diff))
        else:
            diff = [r.name for r, c in zip(ref, ours) if r.read_bytes() != c.read_bytes() and subprocess.run(
                ["bash", "-c", '. "$1"; same "$2" "$3"', "same", ROOT / "tools/compare.sh", r, c], capture_output=True).returncode]
            out.append((f"{name}.{f}", "same" if not diff else "known" if known else "differs", diff))
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--as", dest="formats", default="mscx,musicxml", type=lambda s: s.split(","))
    parser.add_argument("--sheet", type=lambda s: pathlib.Path(s).absolute())
    parser.add_argument("scores", nargs="*")
    options = parser.parse_args()
    args, formats = options.scores, options.formats
    global CACHE
    of = "+".join(formats)
    if options.sheet:
        SHEET[:] = ["-S", options.sheet]
        CACHE = CACHE / f"{options.sheet.stem}_{hashlib.sha1(options.sheet.read_bytes()).hexdigest()[:10]}"
        of += f"-{options.sheet.stem}"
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
    missing = [s for s in scores if not (CACHE / f"{s[1]}.none").exists() and not all(written(CACHE, s[1], f) for f in formats)]
    if missing:
        # It also writes a style, thumbnails and settings into the folder.
        with tempfile.TemporaryDirectory(dir=CACHE, prefix=".run.") as run:
            in_batches(MSCORE, pathlib.Path(run), missing, formats)
            for _, name in missing:
                made = [written(pathlib.Path(run), name, f) for f in formats]
                if all(made):
                    for m in sum(made, []): m.replace(CACHE / m.name)
                elif not any(made) and not (CACHE / f"{name}.mscx").exists(): (CACHE / f"{name}.none").touch()
    folder = OUT / of
    shutil.rmtree(folder, ignore_errors=True)
    scores = [s for s in scores if not (CACHE / f"{s[1]}.none").exists()]    # MuseScore can't open those
    in_batches(BSCORE, folder, scores, formats)
    with ProcessPoolExecutor(3) as pool:
        results = [r for rs in pool.map(compare, [s[1] for s in scores], [formats] * len(scores), [folder] * len(scores), [CACHE] * len(scores), chunksize=5) for r in rs]
    for name, verdict, diff in results:
        if verdict in ("differs", "missing", "no reference"): print(verdict, name, *diff[:6])
    count = collections.Counter(r[1] for r in results)
    print("plain:", ", ".join(f"{n} {v}" for v, n in sorted(count.items())), f"of {len(results)} outputs from {len(scores)} scores")
    return 1 if any(count[v] for v in ("differs", "missing", "no reference")) or not results else 0


if __name__ == "__main__":
    sys.exit(main())
