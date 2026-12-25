#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Compare drawings of the edited scores that MuseScore saved for tools/compare-edits.sh (reference/cache/edits): 34,000 scores
that no other check draws, in an order by content, so that any stretch of them is a fair sample.

    tools/saves.py FROM COUNT      draw these with both programs (300 take 15 s) and list those that differ
    tools/saves.py --again         draw those that differed again, with bscore alone, and drop the ones that match now
    tools/saves.py --show NAME     the primitives that differ in the first score whose name starts so

What differs only in the order of drawing is counted apart. MuseScore's drawings stay in out/saves.
"""
import collections, hashlib, json, os, shutil, subprocess, sys

import drawdiff

OUT = os.path.join(drawdiff.ROOT, "out/saves")
EDITS = os.path.join(drawdiff.REFERENCE, "cache/edits")
MSCORE = os.environ.get("MSCORE", os.path.join(drawdiff.REFERENCE, "MuseScore 4.app/Contents/MacOS/mscore"))
BATCH = 300


def saves():
    """Each distinct save once: its name with a hash of its bytes, and where it is, sorted by the hash. Kept in OUT."""
    index = os.path.join(OUT, "index")
    if not os.path.exists(index):
        seen = {}
        for case in sorted(os.listdir(EDITS)):
            folder = os.path.join(EDITS, case)
            for f in sorted(os.listdir(folder)) if os.path.isdir(folder) else []:
                path = os.path.join(folder, f)
                if f.endswith(".mscx") and 0 < os.path.getsize(path) <= 400_000:
                    with open(path, "rb") as score:
                        seen.setdefault(hashlib.sha1(score.read()).hexdigest()[:12], (f.split("_msc")[0], path))
        os.makedirs(OUT, exist_ok=True)
        with open(index, "w") as out:
            out.writelines(f"{name}~{h}\t{path}\n" for h, (name, path) in sorted(seen.items()))
    return listed("index")


def listed(name):
    with open(os.path.join(OUT, name)) as f:
        return [line.rstrip("\n").split("\t") for line in f]


def failed():
    return listed("failed") if os.path.exists(os.path.join(OUT, "failed")) else []


def path_of(folder, name):
    return os.path.join(OUT, folder, name + ".json")


def draw(tool, scores, dest):
    """Draws the scores into a folder, as compare.sh drawdata does. A crash loses what comes after it in its batch."""
    dest = os.path.join(OUT, dest)
    os.makedirs(dest, exist_ok=True)
    stage = os.path.join(OUT, ".stage")
    for i in range(0, len(scores), BATCH):
        shutil.rmtree(stage, ignore_errors=True)
        os.makedirs(stage)
        for name, path in scores[i:i + BATCH]:
            os.symlink(path, os.path.join(stage, name + ".mscx"))
        run = subprocess.run([tool, "-F", "-t", "--diagnostic-gen-drawdata", stage, "--diagnostic-output", dest],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env={**os.environ, "QT_HASH_SEED": "0"}, timeout=600)
        if run.returncode:
            print(f"{os.path.basename(tool)} failed with {run.returncode} on the batch from {scores[i][0]}")
    shutil.rmtree(stage, ignore_errors=True)


def differs(name):
    """None if both are the same, else how many primitives are missing and extra."""
    if not os.path.exists(path_of("cur", name)):
        return "nothing drawn"
    with open(path_of("ref", name), "rb") as a, open(path_of("cur", name), "rb") as b:
        a, b = a.read(), b.read()
    if a == b:
        return None
    a, b = (collections.Counter((key, tuple(xy)) for key, xy, _, _ in drawdiff.primitives(json.loads(x))) for x in (a, b))
    missing, extra = sum((a - b).values()), sum((b - a).values())
    return f"-{missing} +{extra} of {sum(a.values())}" if missing or extra else "order"


def report(scores):
    bad, order, unread = [], 0, 0
    for name, path in scores:
        if not os.path.exists(path_of("ref", name)):
            unread += 1
            continue
        d = differs(name)
        if d == "order":
            order += 1
        elif d:
            bad.append((name, path))
            print(f"{name:45} {d:22} {os.path.basename(os.path.dirname(path))}")
    with open(os.path.join(OUT, "failed"), "w") as f:
        f.writelines(f"{n}\t{p}\n" for n, p in bad)
    drawn = len(scores) - unread
    print(f"{drawn - len(bad)} of {drawn} match, {order} of them in another order; MuseScore drew nothing for {unread}")
    return bool(bad)


def main():
    args = sys.argv[1:]
    if len(args) == 2 and args[0] == "--show":
        name, path = next(s for s in failed() + saves() if s[0].startswith(args[1]) and os.path.exists(path_of("ref", s[0])))
        print(path)
        return not drawdiff.check(path_of("ref", name), path_of("cur", name))
    if args == ["--again"]:
        scores = failed()
    elif len(args) == 2:
        start, count = map(int, args)
        scores = saves()[start:start + count]
        draw(MSCORE, [s for s in scores if not os.path.exists(path_of("ref", s[0]))], "ref")
    else:
        sys.exit(__doc__)
    for name, _ in scores:
        if os.path.exists(path_of("cur", name)):
            os.remove(path_of("cur", name))
    draw(drawdiff.BSCORE, scores, "cur")
    return report(scores)


if __name__ == "__main__":
    sys.exit(main())
