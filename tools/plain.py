#!/usr/bin/env python3
"""Compare conversions without `-t`, as people run the program, with MuseScore's.

    tools/plain.py [--as FORMAT,...] [--sheet FILE.mss] [SCORE|DIR|GLOB ...]
        default: vtest, all fixtures and corpus/big, as mscx,musicxml; also mscz, mid, svg, pdf and png

tools/compare.sh passes `-t` to both sides, and some things only happen without it: notes whose pitch and spellings
disagree are mended, credits get a frame that fits, parts name the sounds of their instruments, synthesizer settings are
kept. Both programs convert 50 scores per process (`-j`), one process at a time. MuseScore's outputs stay in
reference/cache/plain; making all of them takes it about 40 minutes. What it refuses, twice and in time, is noted there
as NAME.FORMAT.none and only counted; an output that is missing for another reason fails the run.

A project (mscz) is compared file by file: its parts, styles, settings, pictures and the size of the thumbnail (macOS
draws letters that small from bitmaps of its own, we from outlines: no pixel of a thumbnail is compared), but neither the order of the files nor
that of the tracks in the audio settings, which MuseScore takes from a hash table. PDF, PNG and SVG are compared as
tools/compare.sh does.

With --sheet both open the scores with that style (`-S`), as in tools/sheets; it needs scores of our own format.

Not compared: random ids, dates, and the style, which MuseScore puts in a file beside a loose .mscx and we inside it.
Known differences are counted as such: tools/known.txt has a digest of each, so that anything else that changes in the
same score still counts. `<Beam>` without settings in files up to 2.07, which say nothing, are left out before.
Exit 0 if nothing else differs. MuseScore itself varies in a few scores from run to run: delete the cached file to retry.
"""
import argparse, collections, difflib, hashlib, json, os, pathlib, re, shutil, subprocess, sys, tempfile, zipfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
GIT = subprocess.run(["git", "rev-parse", "--path-format=absolute", "--git-common-dir"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
REFERENCE = pathlib.Path(os.environ.get("REFERENCE", pathlib.Path(GIT).parent / "reference"))
MSCORE = os.environ.get("MSCORE", REFERENCE / "MuseScore 4.app/Contents/MacOS/mscore")
BSCORE = os.environ.get("BSCORE", ROOT / "app/bscore/bscore")
CACHE = REFERENCE / "cache" / "plain"
OUT = ROOT / "out" / "plain"    # with a folder for each choice of formats, so that several can run at once
FORMATS = ("mscx", "musicxml", "mscz", "mid", "svg", "pdf", "png")
SHEET = []    # `-S FILE`
DEFAULT = ["src/vtest/scores/*.msc[xz]", "src/src/**/*.msc[xz]", "src/src/importexport/musicxml/tests/data/*.xml", "src/src/importexport/**/*.mxl", "corpus/big/*.msc[xz]"]
KNOWN = {tuple(l.split()[:2]) for l in (ROOT / "tools/known.txt").read_text().splitlines() if l and l[0] != "#"}


def delta(a, b):
    """What differs between two lists of lines, in order, without where."""
    if a == b: return []
    return [l[0] + l[1:].strip() for l in difflib.unified_diff(a, b, n=0, lineterm="") if l[:2] != "@@" and l[:3] not in ("---", "+++")]


def verdict(name, diff):
    """Whether a difference is the one tools/known.txt has for this input. The digest comes first in what is printed."""
    if not diff: return (name, "same", [])
    digest = hashlib.sha1("\n".join(diff).encode()).hexdigest()[:12]
    return (name, "known" if (name, digest) in KNOWN else "differs", [digest, *diff])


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
    """Has a program convert scores and moves what comes of it to `folder`. Only what a process made that ended well counts:
    after another end there may be some pages of a score only, so its scores go to processes of their own, by halves,
    and in the end each format of a score by itself. Returns what took too long, as pairs of name and format."""
    with tempfile.TemporaryDirectory(dir=folder, prefix=".run.") as run:
        run = pathlib.Path(run)
        jobs = run / "jobs.json"
        jobs.write_text(json.dumps([{"in": str(path), "out": [str(run / f"{name}.{f}") for f in formats]} for path, name in scores]))
        late = False
        try:
            done = subprocess.run([tool, "-F", *SHEET, "-j", jobs], capture_output=True, timeout=30 + 3 * len(scores)).returncode == 0
        except subprocess.TimeoutExpired:
            done, late = False, True
        if done:
            for _, name in scores:
                for f in formats:
                    # The first page last: without it there are none, should this be interrupted.
                    for made in reversed(written(run, name, f)): made.replace(folder / made.name)
            return set()
    if len(scores) > 1:
        half = len(scores) // 2
        return convert(tool, folder, scores[:half], formats) | convert(tool, folder, scores[half:], formats)
    if len(formats) > 1:
        return set().union(*(convert(tool, folder, scores, [f]) for f in formats))
    return {(scores[0][1], formats[0])} if late else set()


def in_batches(tool, folder, scores, formats):
    folder.mkdir(parents=True, exist_ok=True)
    return set().union(*(convert(tool, folder, scores[i:i + 50], formats) for i in range(0, len(scores), 50)))


def references(scores, formats):
    """Has MuseScore make what the cache doesn't have, each format for itself."""
    for f in formats:
        missing = [s for s in scores if not (CACHE / f"{s[1]}.{f}.none").exists() and not written(CACHE, s[1], f)]
        if not missing: continue
        in_batches(MSCORE, CACHE, missing, [f])
        for score in missing:
            if written(CACHE, score[1], f): continue
            late = convert(MSCORE, CACHE, [score], [f])
            if not written(CACHE, score[1], f) and not late: (CACHE / f"{score[1]}.{f}.none").touch()


def lines(text):
    text = re.sub(r"<(eid|linkedTo)>.*?</", r"<\1></", text)
    return re.sub(r'(creationDate">|encoding-date>)[\d-]+', r"\1", text).splitlines()


def loose(path):
    """A score on its own, without the style."""
    return lines(re.sub(r" *<Style>.*?</Style>\n", "", path.read_text(errors="replace"), flags=re.S))


def project(path):
    """The lines of all files of a project, each after the file's name, by name."""
    out = []
    with zipfile.ZipFile(path) as z:
        for name in sorted(z.namelist()):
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


def without_beams(rows):
    """Without the beams that have no settings."""
    out = []
    for l in rows:
        if l.endswith("</Beam>"):
            k = next((k for k in range(len(out) - 1, -1, -1) if not out[k].endswith("<eid></eid>")), -1)
            if k >= 0 and out[k].endswith("<Beam>"):
                del out[k:]
                continue
        out.append(l)
    return out


def idle_beams(path):
    """Whether MuseScore writes beams of this file that have no settings."""
    data = path.read_bytes()
    if data[:2] == b"PK":
        with zipfile.ZipFile(path) as z: data = next((z.read(n) for n in z.namelist() if n.endswith(".mscx") and "/" not in n), b"")
    v = re.search(rb'<museScore version="([\d.]+)"', data[:2000])
    return v is not None and float(v[1]) <= 2.07


def compare(score, formats, folder):
    """The verdict and what differs, for each format."""
    out = []
    path, name = score
    for f in formats:
        ref, ours = written(CACHE, name, f), written(folder, name, f)
        if not ref:
            out.append((f"{name}.{f}", "refused" if (CACHE / f"{name}.{f}.none").exists() else "no reference", []))
        elif len(ref) != len(ours):
            out.append((f"{name}.{f}", "missing", [f"{len(ref)} files, ours {len(ours)}"]))
        elif f in ("mscx", "musicxml", "mscz"):
            read = project if f == "mscz" else loose
            a, b = read(ref[0]), read(ours[0])
            if a != b and f != "musicxml" and idle_beams(path): a, b = without_beams(a), without_beams(b)
            out.append(verdict(f"{name}.{f}", delta(a, b)))
        else:
            out.append(verdict(f"{name}.{f}", [r.name for r, c in zip(ref, ours) if r.read_bytes() != c.read_bytes() and subprocess.run(
                ["bash", "-c", '. "$1"; same "$2" "$3"', "same", ROOT / "tools/compare.sh", r, c], capture_output=True).returncode]))
    return out


def formats_of(text):
    """The formats of `--as`, which also name a folder that is emptied."""
    out = list(dict.fromkeys(text.split(",")))
    for f in out:
        if f not in FORMATS: raise argparse.ArgumentTypeError(f"{f!r} is none of {', '.join(FORMATS)}")
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--as", dest="formats", default="mscx,musicxml", type=formats_of)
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
    references(scores, formats)
    folder = OUT / of
    assert folder.parent == OUT
    shutil.rmtree(folder, ignore_errors=True)
    in_batches(BSCORE, folder, [s for s in scores if any(written(CACHE, s[1], f) for f in formats)], formats)
    results = [r for s in scores for r in compare(s, formats, folder)]
    for name, how, diff in results:
        if how in ("differs", "missing", "no reference"): print(how, name, *diff[:7])
    count = collections.Counter(r[1] for r in results)
    print("plain:", ", ".join(f"{n} {v}" for v, n in sorted(count.items())), f"of {len(results)} outputs from {len(scores)} scores")
    return 1 if any(count[v] for v in ("differs", "missing", "no reference")) or not results else 0


if __name__ == "__main__":
    sys.exit(main())
