#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Opens files of other formats directly in both programs and compares the SVGs they make of them.

    tools/imports.py [FILE|EXTENSION ...]     default: all of MuseScore's test files of the formats below

`compare.sh drawdata` only takes MuseScore's own files, so it never sees what a score lacks between its import and its first save.
A page's lines are compared whatever their order. MuseScore's pages stay in reference/cache/imports. It hangs on some
damaged files. Where it makes nothing of a file the two can't be compared, which is counted apart. BSCORE is the program to check.
"""
import collections, glob, hashlib, json, os, re, shutil, subprocess, sys, tempfile, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import drawdiff as dd

MSCORE = os.environ.get("MSCORE", os.path.join(dd.REFERENCE, "MuseScore 4.app/Contents/MacOS/mscore"))
BSCORE = os.environ.get("BSCORE", os.path.join(ROOT, "app/bscore/bscore"))
CACHE = os.path.join(dd.REFERENCE, "cache/imports")
SOME_FAILED = 23   # exit status after going on with the other files
PATIENCE = 10   # seconds without a new page
FORMATS = "gp gp3 gp4 gp5 gpx ptb tef ove cap capx bww mei mid sgu mgu xml musicxml mxl".split()


def draw(program, paths, root):
    """Draws files into ROOT/<place in the list>, many in one process. Returns the places of those that are drawn whole: only a run that
    ends well vouches for its pages, so after any other its files are drawn again without the one that failed. A failure leaves no pages."""
    if paths and subprocess.run([program, "--version"], capture_output=True).returncode: sys.exit(f"{program} doesn't run here")
    whole, batches = set(), [list(range(at, min(at + 100, len(paths)))) for at in range(0, len(paths), 100)]
    while batches:
        batch = batches.pop(0)
        for n in batch: shutil.rmtree(f"{root}/{n}", ignore_errors=True); os.makedirs(f"{root}/{n}")
        ended = run_jobs(program, [{"in": paths[n], "out": f"{root}/{n}/p.svg"} for n in batch], root)
        drawn = [n for n in batch if pages(f"{root}/{n}")]
        if ended == 0:
            whole.update(drawn)
            continue
        if ended != SOME_FAILED:
            # It hung or died at the last file with pages or at the one after that.
            at = batch.index(drawn[-1]) if drawn else -1
            parts = [batch[:max(at, 0)], batch[max(at, 0):at + 1], batch[at + 1:at + 2], batch[at + 2:]]
        else:
            # What has no pages failed.
            parts = [drawn]
        if parts[0] == batch: parts = [batch[:len(batch) // 2], batch[len(batch) // 2:]]
        if len(batch) == 1: shutil.rmtree(f"{root}/{batch[0]}")
        else: batches[:0] = [p for p in parts if p]
    return whole


def run_jobs(program, jobs, root):
    """The exit status, or nothing if the program hung."""
    with open(root + "/jobs.json", "w") as f: json.dump(jobs, f)
    run = subprocess.Popen([program, "-F", "-t", "-j", root + "/jobs.json"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=dict(os.environ, QT_HASH_SEED="0"))
    count, since = 0, time.monotonic()
    while run.poll() is None:
        time.sleep(0.05)
        now = len(glob.glob(glob.escape(root) + "/*/p-*.svg"))
        if now != count: count, since = now, time.monotonic()
        # A file takes about 30 ms, and MuseScore 2 s to start.
        if time.monotonic() - since > PATIENCE:
            run.kill(); run.wait()
            return None
    return run.returncode


def pages(folder):
    lines = collections.Counter()
    for page in glob.glob(glob.escape(folder) + "/p-*.svg"):
        with open(page) as f: lines += collections.Counter((os.path.basename(page), l) for l in f.read().split("\n"))
    return lines


def kept(path):
    with open(path, "rb") as f: return os.path.join(CACHE, os.path.basename(path) + "_" + hashlib.sha1(f.read()).hexdigest()[:10])


def keep_references(paths):
    new = [p for p in paths if not os.path.isdir(kept(p))]
    os.makedirs(CACHE, exist_ok=True)
    with tempfile.TemporaryDirectory() as t:
        # Nothing is kept of a failure, which may be the machine's.
        for n in draw(MSCORE, new, t): shutil.copytree(f"{t}/{n}", kept(new[n]), dirs_exist_ok=True)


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
    same, missing = 0, []
    paths = [os.path.abspath(p) for p in files(sys.argv[1:] or FORMATS)]
    count = len(paths)
    keep_references(paths)
    with tempfile.TemporaryDirectory() as t:
        whole = draw(BSCORE, paths, t)
        for n, path in enumerate(paths):
            r, c = pages(kept(path)), pages(f"{t}/{n}")
            if not r: missing.append(os.path.basename(path))
            elif n not in whole: print(f"{os.path.basename(path)}: ours failed", flush=True)
            elif r == c: same += 1
            else: print(f"{os.path.basename(path)}: only MuseScore's: {kinds(r - c)}; only ours: {kinds(c - r)}", flush=True)
    compared = count - len(missing)
    print(f"{same} of {compared} the same; MuseScore made nothing of {len(missing)}: {' '.join(missing[:20])}")
    return 0 if same == compared and compared else 1


if __name__ == "__main__": sys.exit(main())
