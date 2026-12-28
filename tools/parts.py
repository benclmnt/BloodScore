#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Compare the parts that `bscore --score-parts` makes with MuseScore's, text and style, as they are in the files.

    tools/parts.py [--draw] [NAME|SCORE|DIR ...]

Default corpus: vtest, corpus/big and the fixtures whose references are cached; a NAME is a vtest score. MuseScore's parts
stay in reference/cache/parts as NAME@<n>.mscx and .mss, ours are in out/parts. One score at a time: about 30 s for all.

Not compared: ids (they are random) and the date of scores that have none. Known differences are counted as such, each by
its digest in tools/known.txt. Scores that MuseScore refuses, twice and in time, are noted as NAME.none and only counted;
one that it takes too long for or crashes on fails the run. Exit 0 if nothing else differs.

--draw opens MuseScore's own parts as scores in both programs and compares draw data instead (references in
reference/cache/partsdraw, ours in out/partsdraw; 40 s for all): small scores full of multimeasure rests, which vtest has
few of. "order" are parts with the same primitives in another order: MuseScore's own order of lyric lines changes from run
to run.
"""
import base64, collections, io, json, os, pathlib, re, subprocess, sys, tempfile, zipfile

from plain import BSCORE, MSCORE, REFERENCE, ROOT, delta, idle_beams, key, lines, verdict, without_beams

CACHE = REFERENCE / "cache" / "parts"
OUT = ROOT / "out" / "parts"
TOL = os.environ.get("TOL", "0.001")    # as in tools/compare.sh


def make(tool, score, folder):
    """Writes the parts that a program makes of a score, and returns how many; if it makes none "refused",
    "late", or "broken" if it was killed, isn't there or wrote something else."""
    with tempfile.TemporaryDirectory() as tmp:
        out = pathlib.Path(tmp) / "parts.json"
        try:
            code = subprocess.run([tool, "-F", "--score-parts", "-o", out, score], capture_output=True, timeout=120).returncode
            if code: return "refused" if code > 0 else "broken"
            parts = json.loads(out.read_text())["partsBin"]
        except subprocess.TimeoutExpired:
            return "late"
        except (OSError, ValueError, KeyError):
            return "broken"
    for i, data in enumerate(parts):
        z = zipfile.ZipFile(io.BytesIO(base64.b64decode(data)))
        name = next(n for n in z.namelist() if n.endswith(".mscx") and "/" not in n)
        (folder / f"{key(score)}@{i}.mscx").write_bytes(z.read(name))
        (folder / f"{key(score)}@{i}.mss").write_bytes(z.read("score_style.mss"))
    return len(parts)


def reference(score):
    """How many parts MuseScore makes of a score, all in the cache then, or how it failed (`make`)."""
    name = key(score)
    done, none = CACHE / f"{name}.done", CACHE / f"{name}.none"
    if done.exists(): return int(done.read_text())
    if none.exists(): return "refused"
    first = make(MSCORE, score, CACHE)
    n = make(MSCORE, score, CACHE) if isinstance(first, str) else first
    if isinstance(n, int): done.write_text(f"{n}\n")
    elif first == n == "refused": none.touch()
    return n if isinstance(n, int) or first == n else "broken"


def part_lines(path):
    """The lines of a file of a part. We write numbers with all their digits, MuseScore with six, and the usual pause
    after a section, which MuseScore leaves out."""
    return [re.sub(r"(?<=[>\"])-?\d+\.\d+(?=[<\"])", lambda m: f"{float(m[0]):g}", l) for l in lines(path.read_text(errors="replace"))
            if l.strip() != "<sectionPause>3</sectionPause>"]


def compare(score):
    """The verdict on each part of a score, and what differs."""
    name, want = key(score), reference(score)
    if want == "refused": return [(name, "refused", [])]
    if isinstance(want, str): return [(name, "no reference", [want])]
    got = make(BSCORE, score, OUT)
    if want != got:
        return [(name, "missing", [f"{got} parts for {want}"])]
    out = []
    for i in range(want):
        diff = []
        for ext in ("mscx", "mss"):
            a, b = (part_lines(folder / f"{name}@{i}.{ext}") for folder in (CACHE, OUT))
            if a != b and idle_beams(score): a, b = without_beams(a), without_beams(b)
            diff += delta(a, b)
        out.append(verdict(f"{name}@{i}", diff))
    return out


def export(tool, scores, to):
    """Writes the draw data of all scores in a folder; whether the program ended well."""
    try: return subprocess.run([tool, "-F", "-t", "--diagnostic-gen-drawdata", scores, "--diagnostic-output", to], capture_output=True).returncode == 0
    except OSError: return False


def has_pages(path):
    """Whether a file is draw data with something in it."""
    try: return bool(json.loads(path.read_bytes())["item"]["children"])
    except (OSError, ValueError, KeyError, TypeError): return False


def draw(scores):
    """The verdict on the draw data of each of MuseScore's parts."""
    made = {key(s): reference(s) for s in scores}
    lost = [(n, "refused" if c == "refused" else "no reference", [c]) for n, c in made.items() if isinstance(c, str)]
    names = [f"{n}@{i}" for n, c in made.items() if not isinstance(c, str) for i in range(c)]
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
        if not has_pages(cache / f"{n}.json"):
            (cache / f"{n}.json").unlink(missing_ok=True)
            (out / "new" / f"{n}.mscz").symlink_to(out / "in" / f"{n}.mscz")
    if any((out / "new").iterdir()):
        # References of a run that failed are none, whatever it wrote.
        with tempfile.TemporaryDirectory(dir=out) as tmp:
            if export(MSCORE, out / "new", tmp):
                for f in sorted(pathlib.Path(tmp).glob("*.json")):
                    if has_pages(f): os.replace(f, cache / f.name)
    ours = export(BSCORE, out / "in", out / "our")
    def drawn(n):
        a, b = cache / f"{n}.json", out / "our" / f"{n}.json"
        if not a.exists(): return (n, "no reference", [])
        if not ours or not b.exists(): return (n, "missing", [])
        # A reference in the cache has pages, so what equals it has too.
        if a.read_bytes() == b.read_bytes(): return (n, "same", [])
        if not has_pages(b): return (n, "missing", [])
        if subprocess.run([sys.executable, "-I", ROOT / "tools/drawdiff.py", "--check", a, b], capture_output=True).returncode:
            # Last digits only, as in tools/compare.sh.
            near = subprocess.run([sys.executable, "-I", ROOT / "tools/drawdiff.py", "--within", TOL, a, b], capture_output=True).returncode == 0
            return (n, "within " + TOL if near else "differs", [])
        return (n, "order" if subprocess.run([ROOT / "app/ddcomp/ddcomp", a, b], capture_output=True).returncode else "same", [])
    return lost + [drawn(n) for n in names]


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
        # Only those with references: most of the others are files of other tests.
        fixtures = [f for f in sorted((REFERENCE / "src/src").glob("**/*.msc[xz]")) if (CACHE / f"{key(f)}.done").exists()]
        scores = vtest + fixtures + sorted((REFERENCE / "corpus/big").glob("*.msc[xz]"))
    scores = list({key(s): s for s in scores}.values())
    results = draw(scores) if drawing else [r for s in scores for r in compare(s)]
    for name, how, diff in results:
        if how in ("differs", "missing", "no reference"): print(how, name, *diff[:7])
    count = collections.Counter(r[1] for r in results)
    print("parts:", ", ".join(f"{n} {v}" for v, n in sorted(count.items())), f"of {len(results)} from {len(scores)} scores (diff reference/cache/{'partsdraw out/partsdraw/our' if drawing else 'parts out/parts'})")
    return 1 if any(count[v] for v in ("differs", "missing", "no reference")) or not results else 0


if __name__ == "__main__":
    sys.exit(main())
