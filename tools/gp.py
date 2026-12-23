#!/usr/bin/env python3
"""Compares Guitar Pro imports with the reference's, but for what only a layout adds.

usage: tools/gp.py [-v] [--gp-linked] [--gp-experimental] FILE...    (references: tools/compare.sh mscx FILE...)

With one of the options the references are made here, in reference/cache/gp.
"""
import collections, difflib, glob, hashlib, os, subprocess, sys, tempfile
import xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = "reference/cache/mscx"
MSCORE = "reference/MuseScore 4.app/Contents/MacOS/mscore"
# What the reference's layout puts into the file, and identities.
DROP = {"eid", "velocity", "Beam", "programVersion", "programRevision", "LastEID", "Division", "NoteDot", "Stem", "StemSlash", "Hook", "HammerOnPullOffSegment"}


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
    if el.tag == "Staff":
        # The layout takes away the plain bar lines before repeats, where the two are in one system.
        for m, following in zip(el, list(el)[1:]):
            if following.find("startRepeat") is not None:
                for v in m.findall("voice"):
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


def normal(path):
    out = []
    lines(ET.parse(path).getroot(), 0, out)
    return out


def reference(path, options):
    stem, ext = os.path.splitext(os.path.basename(path))
    if options:
        out = "%s/%s%s%s.mscx" % (os.path.join(os.path.dirname(CACHE), "gp"), stem, ext.replace(".", "_"), "".join(options))
        if not os.path.exists(out):
            os.makedirs(os.path.dirname(out), exist_ok=True)
            subprocess.run([MSCORE, "-F", "-t", *options, "-o", out, path], capture_output=True, timeout=120)
        return out if os.path.exists(out) else None
    found = glob.glob("%s/%s_%s_*.mscx" % (glob.escape(CACHE), glob.escape(stem), ext[1:]))
    return found[0] if found else None


def main():
    verbose = "-v" in sys.argv
    options = [a for a in sys.argv[1:] if a.startswith("--gp-")]
    files = [a for a in sys.argv[1:] if a != "-v" and a not in options]
    same, tags = 0, collections.Counter()
    with tempfile.TemporaryDirectory() as tmp:
        for i, f in enumerate(files):
            ref = reference(f, options)
            out = "%s/%d.mscx" % (tmp, i)
            r = subprocess.run([ROOT + "/app/bscore/bscore", "-F", "-t", *options, "-o", out, f], capture_output=True, text=True, timeout=60)
            if ref is None or not os.path.exists(out):
                ok = ref is None and not os.path.exists(out)
                same += ok
                if not ok:
                    print("%-46s %s" % (os.path.basename(f), "only we read it" if ref is None else "failed: " + r.stderr.strip()[-160:]))
                continue
            d = [x for x in difflib.unified_diff(normal(ref), normal(out), lineterm="", n=2 if verbose else 0) if not x.startswith(("---", "+++", "@@")) or verbose and x.startswith("@@")]
            changes = [x for x in d if x[0] in "+-"]
            if not changes:
                same += 1
                continue
            print("%-46s %d" % (os.path.basename(f), len(changes)))
            if verbose:
                print("\n".join(d[:400]))
            for t in {x[0] + x[1:].strip().split(">")[0].split(" ")[0] + ">" for x in changes}:
                tags[t] += 1
    print("%d of %d the same" % (same, len(files)))
    for t, n in tags.most_common(25):
        print("%5d %s" % (n, t))


main()
