# SPDX-License-Identifier: MIT
"""Prints the tables of tools/stacks.sh: PROGRAM and the addresses that tools/stacks.c wrote."""
import collections, os, re, subprocess, sys

program, path = sys.argv[1:]
rows = open(path).read().splitlines()
base, stacks = rows[0], [r.split() for r in rows[1:] if r]
all_addresses = sorted({a for s in stacks for a in s})
asked = "\n".join("0x" + a for a in all_addresses)
named = subprocess.run(["atos", "-i", "-fullPath", "-o", program, "-l", base], input=asked, capture_output=True, text=True).stdout
# With -i each address gives its inlined functions, innermost first, and an empty line.
names = dict(zip(all_addresses, [b.splitlines() for b in named.strip("\n").split("\n\n")]))


def function(line):
    name = re.split(r"  ?\(in ", line)[0]
    # _blood$package_NAME$hash
    m = re.match(r"_?blood\$([^$]+)\$[0-9a-f]{32}$", name)
    return (m[1] if m else name)[:110]


def place(line):
    m = re.search(r"\(([^()]*/)?([^()/]+:\d+)\)$", line)
    return f"{m[2]}  {function(line)}" if m else function(line)


without = os.environ.get("WITHOUT", "")   # but not what this function does, e.g. `par_` for what runs on one thread
own, whole, lines = collections.Counter(), collections.Counter(), collections.Counter()
under, taken = os.environ.get("UNDER", ""), 0   # only what this function (part of its name) does
for s in stacks:
    frames = [f for a in s for f in names.get(a, ["?"])]
    if under:
        at = [i for i, f in enumerate(frames) if under in function(f)]
        if not at: continue
        frames = frames[:at[-1] + 1]
    if without and any(without in function(f) for f in frames): continue
    taken += 1
    own[function(frames[0])] += 1
    whole.update({function(f) for f in frames})
    lines[next((place(f) for f in frames if ".blood:" in f), place(frames[0]))] += 1
callers = os.environ.get("CALLERS", "")   # who calls this function (part of its name), instead: the first caller outside of it
if callers:
    found = collections.Counter()
    for s in stacks:
        frames = [function(f) for a in s for f in names.get(a, ["?"])]
        at = [i for i, f in enumerate(frames) if callers in f]
        if at: found[next((f for f in frames[at[-1]:] if callers not in f), "?")] += 1
    print(sum(found.values()), "of", len(stacks), "samples in", callers)
    for name, n in found.most_common(40): print(f"{100 * n / len(stacks):6.1f}%  {name}")
    sys.exit()
print(len(stacks), "samples", f"{taken} under {under}" if under else "")
for title, table in (("SELF", own), ("INCLUSIVE", whole), ("LINES", lines)):
    print(title)
    for name, n in table.most_common(70): print(f"{100 * n / max(taken, 1):6.1f}%  {name}")
