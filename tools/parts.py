#!/usr/bin/env python3
"""Compare the parts that `bscore --score-parts` makes with MuseScore's, text and style, as they are in the files.

    tools/parts.py [--draw] [NAME|SCORE|DIR ...]

Default corpus: vtest, corpus/big and the fixtures whose references are cached; a NAME is a vtest score. MuseScore's parts
stay in reference/cache/parts as NAME@<n>.mscx and .mss, ours are in out/parts. Three scores at a time: 11 s for all.

Not compared: ids (they are random) and the date of scores that have none. Known differences, see KNOWN and `known`, are
counted as such. Exit 0 if nothing else differs.

--draw opens MuseScore's own parts as scores in both programs and compares draw data instead (references in
reference/cache/partsdraw, ours in out/partsdraw; 40 s for all): small scores full of multimeasure rests, which vtest has
few of. "order" are parts with the same primitives in another order: MuseScore's own order of lyric lines changes from run
to run.
"""
import base64, collections, concurrent.futures, hashlib, io, json, os, pathlib, re, subprocess, sys, tempfile, zipfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
GIT = subprocess.run(["git", "rev-parse", "--path-format=absolute", "--git-common-dir"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
REFERENCE = pathlib.Path(os.environ.get("REFERENCE", pathlib.Path(GIT).parent / "reference"))
MSCORE = os.environ.get("MSCORE", REFERENCE / "MuseScore 4.app/Contents/MacOS/mscore")
CACHE = REFERENCE / "cache" / "parts"
OUT = ROOT / "out" / "parts"
BSCORE = ROOT / "app/bscore/bscore"
KNOWN = {
    # MuseScore loses lines that start or end in the last measure, and which of two lines at one place has its length.
    "volta-3@0", "lyrics-31@0", "line-1@0", "line-5@0", "pedal-1@0", "pedal-3@0", "text-line-alignment@0", "system-2@1", "masking-1@0",
    # It writes the start of ties to a staff above, but not their end; reading that again drops them.
    "tie-4@0", "tie-18@0",
    # Files with parts of their own: links of parentheses, and bar lines before a start repeat within a system.
    "guitarDive-3@0", "Dun_matin_de_printemps@34",
    # The words of a play count in a multimeasure rest: `<i>` around them or not, they are italic.
    "play-count@0",
}


def key(score):
    """What files of a score are named by, as `key` in tools/compare.sh."""
    return f"{score.stem}_{score.suffix[1:]}_{hashlib.sha1(score.read_bytes()).hexdigest()[:10]}"


def make(tool, score, folder):
    """Writes the parts that a program makes of a score, and returns how many; none if it can't."""
    with tempfile.TemporaryDirectory() as tmp:
        out = pathlib.Path(tmp) / "parts.json"
        try:
            subprocess.run([tool, "-F", "--score-parts", "-o", out, score], capture_output=True, timeout=120)
            parts = json.loads(out.read_text())["partsBin"]
        except (OSError, ValueError, subprocess.TimeoutExpired):
            return None
    for i, data in enumerate(parts):
        z = zipfile.ZipFile(io.BytesIO(base64.b64decode(data)))
        name = next(n for n in z.namelist() if n.endswith(".mscx") and "/" not in n)
        (folder / f"{key(score)}@{i}.mscx").write_bytes(z.read(name))
        (folder / f"{key(score)}@{i}.mss").write_bytes(z.read("score_style.mss"))
    return len(parts)


def lines(path):
    text = re.sub(r"<(eid|linkedTo)>.*?</", r"<\1></", path.read_text(errors="replace"))
    return re.sub(r'(creationDate">)20[\d-]+', r"\1", text).splitlines()


def known(name, diff):
    """Beams without settings of old files say nothing; copies of accidentals and of further segments of lines keep the
    track of the master; segments that the part's first layout had no use for keep their place in the master's staff size."""
    stem, n = name.split("@")
    return f"{stem.rsplit('_', 2)[0]}@{n}" in KNOWN or all(re.fullmatch(r"-(</?Beam>|<eid></eid>|<track>\d+</track>)|[-+]<(off(set|2)|[op][1-4]) .*/>", d) for d in diff)


def compare(score):
    """The verdict on each part of a score, and what differs."""
    name = key(score)
    done = CACHE / f"{name}.done"
    if not done.exists():
        n = make(MSCORE, score, CACHE)
        if n is None: return []
        done.write_text(f"{n}\n")
    want, got = int(done.read_text()), make(BSCORE, score, OUT)
    if want != got:
        return [(name, "missing", [f"{got} parts for {want}"])]
    out = []
    for i in range(want):
        diff = []
        for ext in ("mscx", "mss"):
            a, b = (lines(folder / f"{name}@{i}.{ext}") for folder in (CACHE, OUT))
            if a == b: continue
            x, y = collections.Counter(a), collections.Counter(b)
            diff += [f"-{t.strip()}" for t in x - y] + [f"+{t.strip()}" for t in y - x] or ["order of lines"]
        out.append((f"{name}@{i}", "same" if not diff else "known" if known(f"{name}@{i}", diff) else "differs", diff))
    return out


def draw(names):
    """The verdict on the draw data of each of MuseScore's parts."""
    cache, out = CACHE.parent / "partsdraw", ROOT / "out" / "partsdraw"
    for d in (cache, out / "in", out / "new", out / "our"):
        d.mkdir(parents=True, exist_ok=True)
        if d != cache:
            for f in d.iterdir(): f.unlink()
    for n in names:
        with zipfile.ZipFile(out / "in" / f"{n}.mscz", "w") as z:
            z.writestr("META-INF/container.xml", '<?xml version="1.0"?><container><rootfiles><rootfile full-path="score.mscx"/></rootfiles></container>')
            z.write(CACHE / f"{n}.mscx", "score.mscx")
            z.write(CACHE / f"{n}.mss", "score_style.mss")
        if not (cache / f"{n}.json").exists(): (out / "new" / f"{n}.mscz").symlink_to(out / "in" / f"{n}.mscz")
    def run(tool, scores, to): subprocess.run([tool, "-F", "-t", "--diagnostic-gen-drawdata", scores, "--diagnostic-output", to], capture_output=True)
    if any((out / "new").iterdir()): run(MSCORE, out / "new", cache)
    run(BSCORE, out / "in", out / "our")
    def verdict(n):
        a, b = cache / f"{n}.json", out / "our" / f"{n}.json"
        if not a.exists() or not b.exists(): return (n, "missing", [])
        if a.read_bytes() == b.read_bytes(): return (n, "same", [])
        if subprocess.run([sys.executable, "-I", ROOT / "tools/drawdiff.py", "--check", a, b], capture_output=True).returncode: return (n, "differs", [])
        return (n, "order" if subprocess.run([ROOT / "app/ddcomp/ddcomp", a, b], capture_output=True).returncode else "same", [])
    with concurrent.futures.ThreadPoolExecutor(3) as pool: return list(pool.map(verdict, names))


def main():
    CACHE.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    for f in OUT.iterdir():
        f.unlink()
    drawing = "--draw" in sys.argv[1:]
    args = [a for a in sys.argv[1:] if a != "--draw"]
    vtest = sorted((REFERENCE / "src/vtest/scores").glob("*.msc[xz]"))
    if args:
        scores = [f for f in vtest if f.stem in args]
        for a in map(pathlib.Path, args):
            if a.is_dir(): scores += sorted(a.glob("*.msc[xz]"))
            elif a.is_file(): scores.append(a.absolute())
    else:
        fixtures = [f for f in sorted((REFERENCE / "src/src").glob("**/*.msc[xz]")) if (CACHE / f"{key(f)}.done").exists()]
        scores = vtest + fixtures + sorted((REFERENCE / "corpus/big").glob("*.msc[xz]"))
    scores = list({key(s): s for s in scores}.values())
    if drawing:
        results = draw([f"{key(s)}@{i}" for s in scores if (CACHE / f"{key(s)}.done").exists() for i in range(int((CACHE / f"{key(s)}.done").read_text()))])
    else:
        with concurrent.futures.ThreadPoolExecutor(3) as pool: results = [r for rs in pool.map(compare, scores) for r in rs]
    for name, verdict, diff in results:
        if verdict in ("differs", "missing"): print(verdict, name, *diff[:6])
    count = collections.Counter(r[1] for r in results)
    print("parts:", ", ".join(f"{n} {v}" for v, n in sorted(count.items())), f"of {len(results)} from {len(scores)} scores (diff reference/cache/{'partsdraw out/partsdraw/our' if drawing else 'parts out/parts'})")
    return 1 if count["differs"] or count["missing"] or not results else 0


sys.exit(main())
