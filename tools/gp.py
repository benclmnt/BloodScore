#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Compares imports (Guitar Pro, Capella, Overture, bagpipe music) with the reference's, but for what only a layout adds.

usage: tools/gp.py [-v] [-f] [--gp-linked] [--gp-experimental] FILE...

Runs tools/compare.sh, which makes and names the references and our outputs, and compares again what isn't the same there.
"""
import collections, difflib, os, subprocess, sys
import xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.join(os.environ.get("REFERENCE") or os.path.join(os.path.dirname(subprocess.run(["git", "-C", ROOT, "rev-parse", "--path-format=absolute", "--git-common-dir"], capture_output=True, text=True, check=True).stdout.strip()), "reference"), "cache")
# Identities, versions, and what only the reference's layout makes: beams of notes that say nothing about them, and the
# words over hammer-ons.
DROP = {"eid", "programVersion", "programRevision", "LastEID", "Beam", "HammerOnPullOffSegment"}


def lines(el, depth, out):
    if el.tag in DROP or el.tag == "metaTag" and el.get("name") in ("creationDate", "platform"):
        return
    if el.tag == "Accidental" and el.find("role") is None:
        return
    if el.tag == "linkedTo":
        # The identity it names is one of those left out.
        out.append("  " * depth + "<linkedTo>")
        return
    if el.tag == "text":
        s = ET.tostring(el, encoding="unicode").strip()
        out.append("  " * depth + s.replace('<font face="Edwin" />', "").replace('<font face="FreeSerif" />', ""))
        return
    if el.tag == "subtype" and (el.text or "").startswith("artic") and el.text.endswith("Below"):
        out.append("  " * depth + "<subtype>" + el.text[:-5] + "Above")
        return
    attrs = "".join(' %s="%s"' % kv for kv in el.attrib.items())
    if len(el) == 0:
        out.append("  " * depth + "<%s%s>%s" % (el.tag, attrs, (el.text or "").strip()))
        return
    out.append("  " * depth + "<%s%s>" % (el.tag, attrs))
    last = None
    if el.tag == "Score":
        # The layout takes away the plain bar lines before repeats, where the two are in one system. The first staff says
        # where those are.
        staves = [[m for m in staff if m.tag == "Measure"] for staff in el.findall("Staff")]
        for i, following in enumerate(staves[0][1:] if staves else []):
            if following.find("startRepeat") is not None:
                for v in (v for staff in staves for v in staff[i].findall("voice")):
                    for b in v.findall("BarLine"):
                        if b.find("subtype") is None:
                            v.remove(b)
    for c in el:
        # The reference writes the end of a line twice where the layout made another segment at the last tick.
        text = ET.tostring(c).strip()
        if c.tag == "Spanner" and len(c) == 1 and c[0].tag == "prev" and text == last:
            continue
        last = text
        lines(c, depth + 1, out)


def mend_bww(root):
    """What the reference's import of .bww files leaves broken: notes without a spelling at concert pitch, and tuplets
    without a note value that are written a second time, outside of the voice."""
    for m in root.iter("Measure"):
        for t in m.findall("Tuplet"):
            m.remove(t)
    for t in root.iter("Tuplet"):
        for tag in ("baseNote", "baseDots"):
            for b in t.findall(tag):
                t.remove(b)
    for n in root.iter("Note"):
        tpc, tpc2 = n.find("tpc"), n.find("tpc2")
        if tpc is not None and tpc.text == "-9" and tpc2 is not None:
            tpc.text = tpc2.text
            n.remove(tpc2)


def normal(path):
    root = ET.parse(path).getroot()
    if any(t.get("name") == "originalFormat" and t.text == "bww" for t in root.iter("metaTag")):
        mend_bww(root)
    out = []
    lines(root, 0, out)
    return out


def main():
    verbose = "-v" in sys.argv
    options = [a for a in sys.argv[1:] if a.startswith("--gp-") or a == "-f"]
    files = [a for a in sys.argv[1:] if a != "-v" and a not in options]
    subprocess.run([ROOT + "/tools/compare.sh", "mscx", *files], env=dict(os.environ, FLAGS=" ".join(options)), stdout=subprocess.DEVNULL)
    kind = "mscx" + "".join(options)
    counts, tags = collections.Counter(), collections.Counter()
    for line in open("%s/out/report-%s.txt" % (ROOT, kind)):
        verdict, name = line.split(maxsplit=1)
        name, _, why = name.strip().partition(" (")
        if why:
            # Nothing to compare: never a match, even where both refuse the file.
            counts[why.rstrip(")")] += 1
            print("%-46s %s" % (name, why.rstrip(")")))
            continue
        ref, out = ("%s/%s/%s.mscx" % (d, kind, name) for d in (CACHE, ROOT + "/out/cur"))
        d = [] if verdict == "PASS" else [x for x in difflib.unified_diff(normal(ref), normal(out), lineterm="", n=2 if verbose else 0) if not x.startswith(("---", "+++", "@@")) or verbose and x.startswith("@@")]
        changes = [x for x in d if x[0] in "+-"]
        counts["the same" if not changes else "different"] += 1
        if not changes:
            continue
        print("%-46s %d" % (name, len(changes)))
        if verbose:
            print("\n".join(d[:400]))
        for t in {x[0] + x[1:].strip().split(">")[0].split(" ")[0] + ">" for x in changes}:
            tags[t] += 1
    print("of %d: %s" % (len(files), ", ".join("%d %s" % (n, k) for k, n in counts.most_common())))
    for t, n in tags.most_common(25):
        print("%5d %s" % (n, t))


main()
