#!/usr/bin/env python3
"""Compare the parts that `bscore --score-parts` makes with MuseScore's, text and style, as they are in the files.

    tools/parts.py [NAME|SCORE|DIR ...]

Default corpus: vtest, corpus/big and the fixtures whose references are cached; a NAME is a vtest score. MuseScore's parts
stay in reference/cache/parts as NAME@<n>.mscx and .mss, ours are in out/parts. Three scores at a time: 11 s for all.

Not compared: ids (they are random) and the date of scores that have none. Known differences, see KNOWN and `known`, are
counted as such. Exit 0 if nothing else differs.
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


def main():
    CACHE.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    for f in OUT.iterdir():
        f.unlink()
    vtest = sorted((REFERENCE / "src/vtest/scores").glob("*.msc[xz]"))
    if sys.argv[1:]:
        scores = [f for f in vtest if f.stem in sys.argv[1:]]
        for a in map(pathlib.Path, sys.argv[1:]):
            if a.is_dir(): scores += sorted(a.glob("*.msc[xz]"))
            elif a.is_file(): scores.append(a.absolute())
    else:
        fixtures = [f for f in sorted((REFERENCE / "src/src").glob("**/*.msc[xz]")) if (CACHE / f"{key(f)}.done").exists()]
        scores = vtest + fixtures + sorted((REFERENCE / "corpus/big").glob("*.msc[xz]"))
    scores = list({key(s): s for s in scores}.values())
    with concurrent.futures.ThreadPoolExecutor(3) as pool:
        results = [r for rs in pool.map(compare, scores) for r in rs]
    for name, verdict, diff in results:
        if verdict in ("differs", "missing"): print(verdict, name, *diff[:6])
    count = collections.Counter(r[1] for r in results)
    print("parts:", ", ".join(f"{n} {v}" for v, n in sorted(count.items())), f"of {len(results)} from {len(scores)} scores (diff reference/cache/parts out/parts)")
    return 1 if count["differs"] or count["missing"] or not results else 0


sys.exit(main())
