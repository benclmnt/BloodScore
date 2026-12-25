#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Judge the pairs of tools/compare-edits.sh: run each case on each score with bscore, and compare what it saves with
MuseScore's file, byte for byte. One process for all pairs: a shell for each cost far more than bscore itself.

    pairs.py SPECS CACHE PLAIN CUR DIFF JOBS    (BSCORE: the binary)

SPECS has CASE.edit, CASE.id and `scores`, whose lines are NAME<tab>PATH; CACHE/ID/NAME.mscx is what MuseScore saves
after the edit (NAME.fails: it crashes), PLAIN/NAME.mscx what it saves without one. Prints a line for each pair."""
import filecmp, os, re, shutil, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor

REFUSED = 25  # Failure.EditRefused: the score doesn't allow the edit, and nothing is saved


def save(out, args):
    """Write `out` only if bscore succeeds, from a folder of its own (exports write files next to theirs)."""
    tmp = tempfile.mkdtemp(prefix=".run.", dir=os.path.dirname(out))
    try:
        made = f"{tmp}/x.mscx"
        try:
            rc = subprocess.run([os.environ["BSCORE"], "-F", "-t", *args, "-o", made], stdin=subprocess.DEVNULL,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=120).returncode
        except subprocess.TimeoutExpired:
            rc = 124
        if rc < 0:
            rc = 128 - rc  # killed by a signal, as a shell counts it
        if rc == 0:
            if os.path.exists(made) and os.path.getsize(made) > 0:
                os.replace(made, out)
            else:
                rc = 1
        return rc
    finally:
        shutil.rmtree(tmp)


def same(a, b):
    return os.path.exists(a) and os.path.exists(b) and filecmp.cmp(a, b, shallow=False)


def judge(pair):
    case, name, score = pair
    ref, cur = f"{CACHE}/{ids[case]}/{name}.mscx", f"{CUR}/{case}/{name}.mscx"
    if os.path.exists(f"{CACHE}/{ids[case]}/{name}.fails"):
        return f"SKIP {case} {name} (MuseScore fails)"
    if not os.path.exists(ref) or os.path.getsize(ref) == 0:
        return f"FAIL {case} {name} (no reference)"
    with open(ref, "rb") as f:
        error = re.search(rb"BENCH_ERROR[^<\n]*", f.read())
    if error:
        return f"FAIL {case} {name} (error in runner.js: {error[0].decode(errors='replace')})"
    rc = save(cur, ["--edit-script", f"{SPECS}/{case}.edit", score])
    if same(ref, f"{PLAIN}/{name}.mscx"):
        if rc == REFUSED:
            return f"NOOP {case} {name} (bscore refuses)"
        if rc == 0 and same(ref, cur):
            return f"NOOP {case} {name} (nothing changes)"
    if rc != 0:
        return f"FAIL {case} {name} (bscore exit {rc})"
    if same(ref, cur):
        return f"PASS {case} {name}"
    diff = f"{DIFF}/{case}/{name}.diff"
    with open(diff, "wb") as f:
        subprocess.run(["diff", ref, cur], stdout=f)
    with open(diff, "rb") as f:
        lines = sum(line[:1] in (b"<", b">") for line in f)
    return f"FAIL {case} {name} ({lines} lines)"


SPECS, CACHE, PLAIN, CUR, DIFF, jobs = sys.argv[1:]
cases = sorted(f[:-5] for f in os.listdir(SPECS) if f.endswith(".edit"))
ids = {c: open(f"{SPECS}/{c}.id").read().strip() for c in cases}
scores = [line.rstrip("\n").split("\t") for line in open(f"{SPECS}/scores")]
with ThreadPoolExecutor(int(jobs)) as pool:
    for line in pool.map(judge, [(c, n, s) for c in cases for n, s in scores]):
        print(line, flush=True)
