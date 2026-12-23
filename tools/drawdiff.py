#!/usr/bin/env python3
"""Explain how our drawdata differs from the reference, more strictly and more readably than the reference's own comparator.

    tools/drawdiff.py [-v N] [-t TOL] [NAME ...]

Runs bscore once over the vtest corpus (or only the named scores) and compares with reference/cache/drawdata,
which `tools/compare.sh drawdata` fills.
The reference comparator ignores transforms and fonts, so an element in the wrong place still passes it. Here each primitive
is compared with its absolute position, font, pen and brush:
  official  what `tools/compare.sh drawdata` would say
  exact     every primitive has a counterpart within TOL (default 0.02 units; a page is about 3000 wide)
-v N prints the first N unmatched primitives of each score. --dump FILE.json lists what a drawdata file draws, in order.
"""
import argparse, collections, hashlib, json, multiprocessing, os, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
COMMON = subprocess.check_output(["git", "-C", ROOT, "rev-parse", "--path-format=absolute", "--git-common-dir"], text=True).strip()
REFERENCE = os.environ.get("REFERENCE", os.path.join(os.path.dirname(COMMON), "reference"))
BSCORE = os.environ.get("BSCORE", os.path.join(ROOT, "app/bscore/bscore"))
CUR = os.path.join(ROOT, "out/cur/drawdata-all")
REF = os.path.join(REFERENCE, "cache/drawdata")


def key(score):
    """What compare.sh names a score's outputs and cached reference by (its `key`)."""
    name, ext = os.path.splitext(os.path.basename(score))
    return "%s_%s_%s" % (name, ext[1:], hashlib.sha1(open(score, "rb").read()).hexdigest()[:10])


def walk(item, page=""):
    name = item["a_name"]
    page = name if name.startswith("page_") else page
    for data in item.get("datas", []):
        yield page, name, data
    for child in item.get("children", []):
        yield from walk(child, page)


def rounded(value, digits=3):
    if isinstance(value, float):
        return round(value, digits)
    if isinstance(value, list):
        return [rounded(v, digits) for v in value]
    if isinstance(value, dict):
        return {k: rounded(v, digits) for k, v in value.items()}
    return value


def primitives(doc):
    """(key that must be equal, coordinates that must be close, state index) of everything drawn."""
    out = []
    for page, name, data in walk(doc["item"]):
        st = doc["states"][str(data["state"])]
        m = [v / 1000 for v in st["transform"]]
        place = lambda x, y: (m[0] * x + m[3] * y + m[6], m[1] * x + m[4] * y + m[7])
        font = st["font"]
        for t in data.get("texts", []):
            at = t.get("point") or t["rect"]
            ucs = " ".join("%04X" % ord(c) for c in t["text"]) if any(ord(c) >= 0xE000 for c in t["text"]) else t["text"]
            key = (page, "text", ucs, font["family"], font["weight"], font["italic"], st["pen"]["color"])
            local = [v / 1000 for v in at]
            out.append((key, [*place(local[0], local[1]), *local[2:], round(font["pointSize"], 3), m[0], m[1]], data["state"],
                        ("t", name, json.dumps(t, sort_keys=True))))
        for p in data.get("polygons", []):
            pts = [v / 1000 for q in p["polygon"] for v in q]
            pen = st["pen"]
            key = (page, "poly", p["mode"], len(pts) // 2, pen["style"], pen["color"], st["brush"]["color"], st["brush"]["style"])
            xy = [v for i in range(0, len(pts), 2) for v in place(pts[i], pts[i + 1])]
            out.append((key, xy + [pen["width"]], data["state"], ("g", name, json.dumps(p, sort_keys=True))))
        for p in data.get("paths", []):
            els = p["path"]["elements"]
            key = (page, "path", p["mode"], tuple(e[0] for e in els), p["pen"]["style"], p["pen"]["color"], p["brush"]["color"], p["brush"]["style"])
            xy = [v for e in els for v in place(e[1] / 1000, e[2] / 1000)]
            out.append((key, xy + [p["pen"]["width"]], data["state"], ("p", name, json.dumps(p, sort_keys=True))))
        for p in data.get("pixmaps", []):
            out.append(((page, "pixmap"), [], data["state"], ("x", name, json.dumps(p, sort_keys=True)[:200])))
    return out


def unmatched(a, b, tol):
    """The primitives of `a` without a counterpart in `b`, each with its nearest candidate."""
    pool = collections.defaultdict(list)
    for p in b:
        pool[p[0]].append(p)
    left = []
    for p in a:
        best, dist = None, 1e18
        for i, q in enumerate(pool[p[0]]):
            d = max([abs(x - y) for x, y in zip(p[1], q[1])], default=0)
            if d < dist:
                best, dist = i, d
            if d == 0:
                break
        if dist <= tol:
            pool[p[0]].pop(best)
        else:
            left.append((p, pool[p[0]][best] if best is not None else None))
    return left


def show(p, q):
    fmt = lambda c: "[" + " ".join("%.3f" % v for v in c[:8]) + (" ..." if len(c) > 8 else "") + "]"
    head = " ".join(str(k) for k in p[0][:3] if k != "") + (" %s" % (p[0][3],) if p[0][1] == "text" else " %d els" % len(p[0][3]) if p[0][1] == "path" else "")
    return "%s %s%s" % (head, fmt(p[1]), "" if q is None else "  nearest " + fmt(q[1]))


def compare(job):
    name, tol, verbose = job
    try:
        ref = json.load(open(os.path.join(REF, name + ".json")))
        cur = json.load(open(os.path.join(CUR, name + ".json")))
    except (OSError, ValueError) as e:
        return name, False, False, 0.0, ["no output: %s" % e]
    r, c = primitives(ref), primitives(cur)
    official = set((s, o) for _, _, s, o in r) == set((s, o) for _, _, s, o in c)
    missing, extra = unmatched(r, c, tol), unmatched(c, r, tol)
    notes = ["- " + show(*m) for m in missing[:verbose]] + ["+ " + show(*m) for m in extra[:verbose]]
    score = 1 - (len(missing) + len(extra)) / max(1, len(r) + len(c))
    return name, official, not missing and not extra, score, notes


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("names", nargs="*")
    ap.add_argument("-v", type=int, default=0)
    ap.add_argument("-t", type=float, default=0.02)
    ap.add_argument("--dump", metavar="JSON")
    ap.add_argument("--reuse", action="store_true", help="compare the output of the last run")
    args = ap.parse_args()
    if args.dump:
        for p in primitives(json.load(open(args.dump))):
            print("%4d %s" % (p[2], show(p, None)))
        return
    corpus = os.path.join(REFERENCE, "src/vtest/scores")
    scores = {key(os.path.join(corpus, f)): os.path.join(corpus, f) for f in sorted(os.listdir(corpus))
              if f.endswith((".mscx", ".mscz")) and (not args.names or f in args.names or f[:-5] in args.names)}
    names = list(scores)
    if not args.reuse:
        os.makedirs(CUR, exist_ok=True)
        with tempfile.TemporaryDirectory() as stage:
            for n, src in scores.items():
                if os.path.exists(os.path.join(CUR, n + ".json")):
                    os.remove(os.path.join(CUR, n + ".json"))
                os.symlink(src, os.path.join(stage, n + src[-5:]))
            subprocess.run([BSCORE, "-F", "-t", "--diagnostic-gen-drawdata", stage, "--diagnostic-output", CUR],
                           stdout=subprocess.DEVNULL)
    with multiprocessing.Pool() as pool:
        results = pool.map(compare, [(n, args.t, args.v) for n in names], chunksize=4)
    for name, official, exact, score, notes in sorted(results, key=lambda r: r[3]):
        if not args.names and official and exact:
            continue
        print("%-48s %s %s %6.2f%%" % (name, "official" if official else "-       ", "exact" if exact else "-    ", 100 * score))
        for n in notes:
            print("    " + n)
    print("official %d, exact %d, both %d of %d, mean match %.2f%%" % (
        sum(r[1] for r in results), sum(r[2] for r in results), sum(r[1] and r[2] for r in results), len(results),
        100 * sum(r[3] for r in results) / max(1, len(results))))


if __name__ == "__main__":
    main()
