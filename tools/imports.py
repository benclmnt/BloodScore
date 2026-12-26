#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Opens files of other formats directly in both programs and compares the SVGs they make of them.

    tools/imports.py [FILE|EXTENSION ...]     default: all of MuseScore's test files of the formats below

`compare.sh drawdata` only takes MuseScore's own files, so it never sees what a score lacks between its import and its first save.
A page's lines are compared whatever their order. MuseScore's pages stay in reference/cache/imports. It gets 30 s: it hangs on some
damaged files. Where it makes nothing of a file the two can't be compared, which is counted apart. BSCORE is the program to check.
"""
import collections, glob, hashlib, os, re, shutil, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import drawdiff as dd

MSCORE = os.environ.get("MSCORE", os.path.join(dd.REFERENCE, "MuseScore 4.app/Contents/MacOS/mscore"))
BSCORE = os.environ.get("BSCORE", os.path.join(ROOT, "app/bscore/bscore"))
CACHE = os.path.join(dd.REFERENCE, "cache/imports")
FORMATS = "gp gp3 gp4 gp5 gpx ptb tef ove cap capx bww mei mid sgu mgu xml musicxml mxl".split()


def draw(program, path, folder):
    try: subprocess.run([program, "-F", "-t", "-o", folder + "/p.svg", path], capture_output=True, timeout=30, env=dict(os.environ, QT_HASH_SEED="0"))
    except subprocess.TimeoutExpired: pass
    return pages(folder)


def pages(folder):
    lines = collections.Counter()
    for page in glob.glob(glob.escape(folder) + "/p-*.svg"):
        with open(page) as f: lines += collections.Counter((os.path.basename(page), l) for l in f.read().split("\n"))
    return lines


def reference(path):
    with open(path, "rb") as f: folder = os.path.join(CACHE, os.path.basename(path) + "_" + hashlib.sha1(f.read()).hexdigest()[:10])
    if os.path.isdir(folder): return pages(folder)
    os.makedirs(CACHE, exist_ok=True)
    with tempfile.TemporaryDirectory() as t:
        lines = draw(MSCORE, path, t)
        # Nothing is kept of a failure, which may be the machine's.
        if lines: shutil.copytree(t, folder, dirs_exist_ok=True)
    return lines


def kinds(lines):
    found = collections.Counter()
    for (_, l), n in lines.items():
        m = re.search(r'class="(\w+)"', l)
        found[m[1] if m else "other"] += n
    return " ".join(f"{k} {n}" for k, n in sorted(found.items())) or "nothing"


def files(asked):
    for a in asked:
        if os.path.exists(a): yield a
        else: yield from sorted(glob.glob(os.path.join(dd.REFERENCE, f"src/src/importexport/**/*.{a}"), recursive=True))


def main():
    count, same, missing = 0, 0, []
    for path in files(sys.argv[1:] or FORMATS):
        count += 1
        r = reference(path)
        if not r: missing.append(os.path.basename(path)); continue
        with tempfile.TemporaryDirectory() as t: c = draw(BSCORE, path, t)
        if r == c: same += 1
        else: print(f"{os.path.basename(path)}: only MuseScore's: {kinds(r - c)}; only ours: {kinds(c - r)}", flush=True)
    compared = count - len(missing)
    print(f"{same} of {compared} the same; MuseScore made nothing of {len(missing)}: {' '.join(missing[:20])}")
    return 0 if same == compared and compared else 1


sys.exit(main())
