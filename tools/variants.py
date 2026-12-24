#!/usr/bin/env python3
"""The vtest scores laid out by both programs in another layout mode or with other styles.

    tools/variants.py KIND [REGEX]     KIND: page (as they are) | line | system | NAME=VALUE[,NAME=VALUE...] (styles)

Prints the scores that differ (share of primitives in place, number out of place). The reference's drawdata is cached in
out/variants, by the bytes of each variant, so that a second run only lays out ours. Each program runs once per batch.
"""
import glob, hashlib, json, os, re, subprocess, sys, zipfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import drawdiff as dd

BATCH = 60


def variant(src, kind):
    """The bytes of each file of a score, with the layout mode or the styles changed."""
    if src.endswith(".mscx"):
        files = {os.path.basename(src): open(src, "rb").read()}
    else:
        z = zipfile.ZipFile(src)
        files = {n: z.read(n) for n in z.namelist() if not n.endswith(".png")}
    for n in files:
        if kind in ("line", "system") and n.endswith(".mscx") and "/" not in n:
            files[n] = files[n].replace(b"<Score>", b"<Score>\n<layoutMode>%s</layoutMode>" % kind.encode(), 1)
        elif "=" in kind and (n == "score_style.mss" or src.endswith(".mscx")):
            text = files[n].decode()
            for pair in kind.split(","):
                name, value = pair.split("=")
                tag = "<%s>%s</%s>" % (name, value, name)
                text, found = re.subn(r"<%s>.*?</%s>" % (name, name), lambda _: tag, text, count=1)
                if not found:
                    text = text.replace("</Style>", tag + "</Style>", 1)
            files[n] = text.encode()
    return files


def draw(tool, stage, out):
    subprocess.run([tool, "-F", "-t", "--diagnostic-gen-drawdata", stage, "--diagnostic-output", out],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=900)


def main():
    kind, pattern = sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else ""
    work = os.path.join(dd.ROOT, "out/variants", re.sub(r"[^\w=.]", "_", kind))
    for d in ("s", "r", "c", "m"):
        os.makedirs(os.path.join(work, d), exist_ok=True)
    names = []
    for src in sorted(glob.glob(dd.REFERENCE + "/src/vtest/scores/*.msc[xz]")):
        name = os.path.basename(src)[:-5]
        if not re.search(pattern, name):
            continue
        files = variant(src, kind)
        full = "%s_%s" % (name, hashlib.sha1(repr(sorted(files.items())).encode()).hexdigest()[:8])
        full += src[-5:]
        if src.endswith(".mscx"):
            open("%s/s/%s" % (work, full), "wb").write(*files.values())
        else:
            with zipfile.ZipFile("%s/s/%s" % (work, full), "w") as z:
                for n, b in files.items():
                    z.writestr(n, b)
        names.append((name, full))
    for tool, side in ((dd.REFERENCE + "/MuseScore 4.app/Contents/MacOS/mscore", "r"), (dd.BSCORE, "c")):
        todo = [f for _, f in names if side == "c" or not os.path.exists("%s/r/%s.json" % (work, f[:-5]))]
        for i in range(0, len(todo), BATCH):
            stage = "%s/m/%s%d" % (work, side, os.getpid())
            os.mkdir(stage)
            for f in todo[i:i + BATCH]:
                if side == "c" and os.path.exists("%s/c/%s.json" % (work, f[:-5])):
                    os.remove("%s/c/%s.json" % (work, f[:-5]))
                os.symlink("%s/s/%s" % (work, f), "%s/%s" % (stage, f))
            draw(tool, stage, work + "/" + side)
            for f in os.listdir(stage):
                os.remove(stage + "/" + f)
            os.rmdir(stage)
    exact = 0
    for name, f in names:
        sides = ["%s/%s/%s.json" % (work, s, f[:-5]) for s in "rc"]
        gone = [s for s, p in zip(("reference", "ours"), sides) if not os.path.exists(p)]
        if gone:
            print("no output  %s (%s)" % (name, " and ".join(gone)))
            continue
        if open(sides[0], "rb").read() == open(sides[1], "rb").read():
            exact += 1
            continue
        x, y = [dd.primitives(json.load(open(p))) for p in sides]
        out = len(dd.unmatched(x, y, .02)) + len(dd.unmatched(y, x, .02))
        exact += out == 0
        if out:
            print("%7.2f%% %5d  %s" % (100 - 100 * out / max(1, len(x) + len(y)), out, name))
    print("%s: %d exact of %d" % (kind, exact, len(names)))


if __name__ == "__main__":
    main()
