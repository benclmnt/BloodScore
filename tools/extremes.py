#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Sets each kind of number in the corpora's scores to values that no score has, and lists what makes bscore stop or hang.

    tools/extremes.py [FORMATS] [VALUES]     e.g. svg,mid,musicxml 2147483647,-1000,1/100000

Each number (a tag in its parent, or an attribute) is changed in the smallest score that has it: 1600 numbers, 8 values and 2
formats take 15 minutes. BSCORE picks the program. Files are in out/extremes.
"""
import collections, glob, os, re, subprocess, sys, zipfile

import drawdiff

VALUES = "2147483647,-2147483648,0,-1,1e308,99999999999,1/0,2147483647/2147483647"
OUT = os.path.join(drawdiff.ROOT, "out/extremes")
BSCORE = os.environ.get("BSCORE", os.path.join(drawdiff.ROOT, "app/bscore/bscore"))
NUMBER = re.compile(r"-?\d+(\.\d+)?$|-?\d+/\d+$")
TAG = re.compile(r"<(/?)([\w-]+)((?:\s[^<>]*?)?)(/?)>([^<]*)")
ATTR = re.compile(r'(\w+)="(-?[\d.]+)"')
TIMEOUT = 20


def text(path):
    if not path.endswith(".mscz"):
        with open(path, encoding="utf8", errors="replace") as f: return f.read()
    with zipfile.ZipFile(path) as z:
        return next((z.read(n).decode() for n in z.namelist() if n.endswith(".mscx") and "/" not in n), "")


def numbers():
    """Where each kind of number is in the smallest score that has it: path, size, start and end."""
    found = {}
    def add(key, *place):
        if key not in found or found[key][1] > place[1]: found[key] = place
    for folder in ("src/vtest/scores", "corpus/fixtures"):
        for path in sorted(glob.glob(os.path.join(drawdiff.REFERENCE, folder, "**/*.msc[xz]"), recursive=True)):
            try: t = text(path)
            except (zipfile.BadZipFile, UnicodeDecodeError): continue
            if len(t) > 400_000: continue
            parents = []
            for m in TAG.finditer(t):
                if m[1]:
                    if parents: parents.pop()
                    continue
                key = (parents[-1] if parents else "") + "/" + m[2]
                if NUMBER.match(m[5].strip()): add(key, path, len(t), m.start(5), m.end(5))
                for a in ATTR.finditer(m[3]):
                    add(key + "@" + a[1], path, len(t), m.start(3) + a.start(2), m.start(3) + a.end(2))
                if not m[4]: parents.append(m[2])
    return found


def main():
    formats = (sys.argv[1] if len(sys.argv) > 1 else "svg,mid").split(",")
    values = (sys.argv[2] if len(sys.argv) > 2 else VALUES).split(",")
    os.makedirs(OUT, exist_ok=True)
    score = os.path.join(OUT, "x.mscx")
    traps = collections.Counter()
    for key, (path, _, a, b) in sorted(numbers().items()):
        t = text(path)
        for v in values:
            if ("/" in v) != ("/" in t[a:b]): continue
            with open(score, "w") as f: f.write(t[:a] + v + t[b:])
            for form in formats:
                try:
                    run = subprocess.run([BSCORE, "-f", "-o", os.path.join(OUT, "y." + form), score], capture_output=True, timeout=TIMEOUT)
                    end = "" if 0 <= run.returncode < 100 else run.stderr.decode(errors="replace").split("\n")[0] or str(run.returncode)
                except subprocess.TimeoutExpired:
                    end = "hangs"
                for y in glob.glob(os.path.join(OUT, "y*")): os.remove(y)
                if end:
                    traps[end] += 1
                    if traps[end] <= 2 or end == "hangs": print(key, v, form, os.path.basename(path), end, flush=True)
    print(f"{sum(traps.values())} runs stopped or hung")


if __name__ == "__main__": main()
