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


own, whole, lines = collections.Counter(), collections.Counter(), collections.Counter()
under, taken = os.environ.get("UNDER", ""), 0   # only what this function (part of its name) does
for s in stacks:
    frames = [f for a in s for f in names.get(a, ["?"])]
    if under:
        at = [i for i, f in enumerate(frames) if under in function(f)]
        if not at: continue
        frames = frames[:at[-1] + 1]
    taken += 1
    own[function(frames[0])] += 1
    whole.update({function(f) for f in frames})
    lines[next((place(f) for f in frames if ".blood:" in f), place(frames[0]))] += 1
print(len(stacks), "samples", f"{taken} under {under}" if under else "")
for title, table in (("SELF", own), ("INCLUSIVE", whole), ("LINES", lines)):
    print(title)
    for name, n in table.most_common(70): print(f"{100 * n / max(taken, 1):6.1f}%  {name}")
