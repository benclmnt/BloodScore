#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Explain how our drawdata differs from the reference, more strictly and more readably than the reference's own comparator.

    tools/drawdiff.py [-v N] [-t TOL] [NAME ...]

Runs bscore once over the vtest corpus (or only the named scores) and compares with reference/cache/drawdata,
which `tools/compare.sh drawdata` fills.
The reference comparator ignores transforms and fonts, so an element in the wrong place still passes it. Here each primitive
is compared with its absolute position, font, pen and brush:
  official  estimate of Studio's local-coordinate comparison, ignoring state contents
  exact     every primitive has a counterpart within TOL (default 0.02 units; a page is about 3000 wide)
-v N prints the first N unmatched primitives of each score. --dump FILE.json lists what a drawdata file draws, in order.
--check REF.json CUR.json is compare.sh's additional page-coordinate gate (no tolerance).
--within TOL REF.json CUR.json is its last-digit gate: same primitives, coordinates within TOL (the user's choice for the
last digits of trigonometry, where MuseScore takes macOS's sin/cos/atan and we round correctly on every platform).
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


def paint(source):
    # Width is compared with the coordinates; cap, join and dash pattern
    # distinguish strokes even if their centerlines coincide.
    pen, brush = source["pen"], source["brush"]
    return (pen["style"], pen["color"], pen["capStyle"], pen["joinStyle"], tuple(pen["dashPattern"]),
            brush["style"], brush["color"])


def primitives(doc):
    """(key that must be equal, coordinates that must be close, state index) of everything drawn."""
    out = []
    for page, name, data in walk(doc["item"]):
        st = doc["states"][str(data["state"])]
        # DrawDataJSON stores both points and affine matrices in thousandths.
        # Do the multiply-add in integers before converting back to page units.
        m = st["transform"]
        def place(x, y):
            return tuple((m[i] * x + m[i+3] * y + 1000 * m[i+6]) / 1_000_000 for i in (0, 1))

        def box(p):
            x, y, *size = p.get("point") or p["rect"]
            # Text and bitmap ink transform with the axes even when the origin stays fixed.
            return [*place(x, y), *(v / 1000 for v in size), *(m[i] / 1000 for i in (0, 1, 3, 4))]

        font = st["font"]
        for t in data.get("texts", []):
            key = (page, "text", t["text"], font["family"], font["weight"], font["italic"], st["pen"]["color"], "rect" in t, t["flags"])
            out.append((key, [*box(t), font["pointSize"]], data["state"],
                        ("t", name, json.dumps(t, sort_keys=True))))
        for p in data.get("polygons", []):
            pts = p["polygon"]
            key = (page, "poly", p["mode"], len(pts), paint(st))
            xy = [v for pt in pts for v in place(*pt)]
            out.append((key, xy + [st["pen"]["width"]], data["state"], ("g", name, json.dumps(p, sort_keys=True))))
        for p in data.get("paths", []):
            els = p["path"]["elements"]
            key = (page, "path", p["mode"], tuple(e[0] for e in els), paint(p), p["path"]["fillRule"])
            xy = [v for e in els for v in place(e[1], e[2])]
            out.append((key, xy + [p["pen"]["width"]], data["state"], ("p", name, json.dumps(p, sort_keys=True))))
        for p in data.get("pixmaps", []):
            key = (page, "pixmap", tuple(p["pmSize"]), tuple(p.get("offset", ())), "rect" in p)
            out.append((key, box(p), data["state"], ("x", name, json.dumps(p, sort_keys=True))))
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
    fmt = lambda c: "[" + " ".join("%.6f" % v for v in c[:8]) + (" ..." if len(c) > 8 else "") + "]"
    page, kind, label = p[0][:3]
    if kind == "text" and any(ord(c) >= 0xE000 for c in label):
        label = " ".join("%04X" % ord(c) for c in label)
    head = " ".join(str(k) for k in (page, kind, label) if k != "")
    if kind == "text":
        head += " " + p[0][3]
    elif kind == "path":
        head += " %d els" % len(p[0][3])
    if kind in ("path", "poly"):
        style, color, cap, join, dash, fill, brush = p[0][4]
        head += f" pen={color}/{style} cap={cap} join={join} dash={dash} brush={brush}/{fill}"
        if kind == "path":
            head += f" rule={p[0][5]}"
    return "%s %s%s" % (head, fmt(p[1]), "" if q is None else "  nearest " + fmt(q[1]))


def check(ref, cur):
    # As in DrawDataComp, order doesn't matter. Unlike contains(), count duplicates.
    def counts(path):
        with open(path) as f:
            return collections.Counter((key, tuple(xy)) for key, xy, _, _ in primitives(json.load(f)))

    a, b = counts(ref), counts(cur)
    for sign, diff in (("-", a - b), ("+", b - a)):
        for p, n in diff.items():
            print(sign, n, "x", show(p, None))
    return a == b


def within(ref, cur, tol):
    """compare.sh's last-digit gate, for when MuseScore's comparator fails. Positions on the page may differ by up to TOL
    units, compared as whole millionths (DrawData stores thousandths of thousandths), so the bound itself always passes.
    Everything else must be equal: kind, glyph, font, pen, brush, page, and the numbers that aren't positions (glyph and
    pixmap scale, font size, pen width). Primitives are paired by a bipartite matching within the bound, so a shifted run
    of equal primitives pairs up even where an identical pair has to give way."""
    T = round(tol * 1_000_000)

    def groups(path):
        with open(path) as f:
            doc = json.load(f)
        g = collections.defaultdict(list)
        for key, xy, _, _ in primitives(doc):
            n = 2 if key[1] in ("text", "pixmap") else len(xy) - 1   # paths and polygons end with the pen width
            g[key + (tuple(xy[n:]),)].append(tuple(round(v * 1_000_000) for v in xy[:n]))
        return g

    a, b = groups(ref), groups(cur)
    bad = []
    for k in sorted(set(a) | set(b), key=repr):
        A, B = a.get(k, []), b.get(k, [])
        if len(A) != len(B):
            bad.append("%d vs %d of %s" % (len(A), len(B), show((k, ()), None)))
            continue
        if sorted(A) == sorted(B):
            continue
        left = match(A, B, T)
        bad += ["- %s %s" % (show((k, ()), None), [v / 1_000_000 for v in A[i][:8]]) for i in left]
    for line in bad[:20]:
        print(line)
    if not bad:
        print("same primitives; positions within", tol)
    return not bad


def match(A, B, T):
    """Indices of A left unpaired by a maximum matching of A to B, where a pair differs by at most T in every coordinate.
    Kuhn's augmenting paths, started from the identical pairs; B is bucketed by its first coordinate."""
    sys.setrecursionlimit(max(10_000, 4 * len(A)))
    w = max(T, 1)
    buckets = collections.defaultdict(list)
    for j, q in enumerate(B):
        buckets[q[0] // w].append(j) if q else buckets[0].append(j)
    def cands(i):
        p = A[i]
        c = p[0] // w if p else 0
        for cc in (c - 1, c, c + 1):
            for j in buckets.get(cc, ()):
                if all(abs(x - y) <= T for x, y in zip(p, B[j])):
                    yield j
    ma, mb = [-1] * len(A), [-1] * len(B)
    free = collections.defaultdict(list)
    for j, q in enumerate(B):
        free[q].append(j)
    for i, p in enumerate(A):
        if free[p]:
            j = free[p].pop(); ma[i], mb[j] = j, i
    def augment(i, seen):
        for j in cands(i):
            if j in seen:
                continue
            seen.add(j)
            if mb[j] < 0 or augment(mb[j], seen):
                ma[i], mb[j] = j, i
                return True
        return False
    for i in range(len(A)):
        if ma[i] < 0:
            augment(i, set())
    return [i for i in range(len(A)) if ma[i] < 0]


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
    ap.add_argument("--check", nargs=2, metavar=("REF", "CUR"))
    ap.add_argument("--within", nargs=3, metavar=("TOL", "REF", "CUR"))
    ap.add_argument("--reuse", action="store_true", help="compare the output of the last run")
    args = ap.parse_args()
    if args.check:
        sys.exit(0 if check(*args.check) else 1)
    if args.within:
        tol, ref, cur = args.within
        sys.exit(0 if within(ref, cur, float(tol)) else 1)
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
