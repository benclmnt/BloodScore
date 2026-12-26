#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Whether edited scores can be saved, opened again and undone: every case of tools/edits/cases.edit and roundtrip.edit, at
# two places in every score, also with parts and in a part (app/roundtrip says what is checked).
#
#   tools/roundtrip.sh [-b] [-n I/N] [-m EVERY] [-c CASE] [-k I/N] [SCORE|DIR ...]
#   (default: reference/src/vtest/scores; -n does every Nth score, from the Ith; MuseScore opens every EVERYth result, 0 for none: MuseScore isn't run at all, default 40;
#   -b uses app/roundtrip/roundtrip as it was built last: build once, then run a few slices side by side;
#   -k does every Nth case, from the Ith: for big scores)
#
# The whole corpus takes about an hour, so take slices. The places follow from the names, so runs repeat.
# Report, by kind of edit: $REPORTS/roundtrip-YYYYMMDD-HHMM.md, with the slice, or the score if it is one, before the .md (so slices can run side by side). Exit 0 only if all went well.
set -uo pipefail
. "$(dirname "${BASH_SOURCE[0]}")/env.sh"
slice=1/1; every=40; only=""; build=1; cases=1/1
while getopts bn:m:c:k: a; do case $a in b) build="" ;; n) slice="$OPTARG" ;; m) every="$OPTARG" ;; c) only="$OPTARG" ;; k) cases="$OPTARG" ;; *) exit 2 ;; esac; done; shift $((OPTIND - 1))
[ $# -gt 0 ] || set -- "$REFERENCE/src/vtest/scores"
cd "$ROOT" || exit 2
[ -z "$build" ] || blood build roundtrip.main -o app/roundtrip/roundtrip >/dev/null || exit 2
work="$(mktemp -d)"; trap 'rm -rf "$work"' EXIT
mkdir -p "$work/ms" "$REPORTS"
cat tools/edits/cases.edit tools/edits/roundtrip.edit | awk -v only="$only" -v s="$cases" 'BEGIN {split(s, p, "/")} /^#/ || !NF {next}
  !($1 in at) {at[$1] = ++n} (only == "" || $1 == only) && at[$1] % p[2] == p[1] % p[2]' > "$work/spec"
for a in "$@"; do if [ -d "$a" ]; then find "$a" -name '*.msc[xz]'; else echo "$a"; fi; done | sort | awk -v s="$slice" 'BEGIN {split(s, p, "/")} NR % p[2] == p[1] % p[2]' > "$work/scores"
python3 -I - "$work" "$ROOT" "$MSCORE" "$every" "$slice" "$cases" "$REPORTS" <<'PY'
import collections, json, os, subprocess, sys, threading, time, zipfile
work, root, mscore, every, slice_, cases, reports = sys.argv[1:]
scores = open(work + "/scores").read().splitlines()
fails, tally, names = collections.defaultdict(list), collections.Counter(), {}
start, took = time.time(), []

def fail(kind, what, run, key=None):
    tally["FAIL"] += 1
    fails[run.split(" ")[0]].append((kind, what, run, key))

def lines(path):
    """The lines of the scores in a project, but for ids; what starts at one place may come in any order."""
    with zipfile.ZipFile(path) as z:
        return [sorted(l.strip() for l in z.read(n).splitlines() if b"eid>" not in l and b"linkedTo>" not in l and b"<ticks>" not in l)
                for n in sorted((n for n in z.namelist() if n.endswith(".mscx")), key=lambda n: n if "/" in n else "")]

for i, score in enumerate(scores):
    out = f"{work}/ms/{i}"; os.makedirs(out)
    skip = 0
    while True:
        cmd = [root + "/app/roundtrip/roundtrip", work + "/spec", root + "/tools/edits/keeps.txt", out, str(skip), every, score]
        # It hangs if it says nothing for five minutes; all edits of a long score together may take longer.
        with open(work + "/err", "w+", errors="replace") as said:
            p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=said, text=True, errors="replace")
            text, at, hung = "", [], threading.Event()
            def stop(): hung.set(); p.kill()
            while True:
                timer = threading.Timer(300, stop); timer.start()
                line = p.stdout.readline(); timer.cancel()
                if not line: break
                text += line
                if line.startswith("RUN "): at.append(time.time())
            code = "timeout" if p.wait() < 0 and hung.is_set() else p.returncode
            said.seek(0); err = said.read()
        run, ended = "", False
        took += zip([b - a for a, b in zip(at, at[1:] + [time.time()])], [l[4:] for l in text.splitlines() if l.startswith("RUN ")])
        for line in text.splitlines():
            word, _, rest = line.partition(" ")
            if word == "RUN": n, run = rest.split(" ", 1); skip = int(n); names[f"{i}/{n}"] = (run, score); tally["RUN"] += 1
            elif word == "FAIL": what, _, name = rest.rpartition(": "); fail(what.split(" ")[0], what, name, f"{i}/{n}")
            elif word in ("DONE", "SKIP"): ended = True; tally[word] += 1
            else: tally[word] += 1
        if ended: break
        if not run: fail("open", f"unedited, exit {code}: {err.strip()[-200:]}", f"- {os.path.basename(score)}"); break
        fail("hang" if code == "timeout" else "crash", " ".join(err.split())[:300], run)

# MuseScore opens what was picked, in one go; if it dies the first file without a result is to blame.
jobs = [(f"{work}/ms/{k}.mscz", k) for k in names if os.path.exists(f"{work}/ms/{k}.mscz")] if every != "0" else []
tally["MuseScore"] = len(jobs)
while jobs:
    json.dump([{"in": f, "out": f + ".ms.mscz"} for f, _ in jobs], open(work + "/jobs.json", "w"))
    subprocess.run([mscore, "-F", "-j", work + "/jobs.json"], capture_output=True, timeout=3600)
    left = [j for j in jobs if not os.path.exists(j[0] + ".ms.mscz")]
    if not left: break
    if len(left) == len(jobs):
        alive = subprocess.run([mscore, "-F", "-o", work + "/alive.mscz", scores[0]], capture_output=True).returncode == 0
        if not alive: sys.exit("roundtrip.sh: MuseScore doesn't run, so this is no result")
    f, k = left[0]
    # Alone, so that one before it isn't blamed.
    if subprocess.run([mscore, "-F", "-o", f + ".ms.mscz", f], capture_output=True).returncode != 0 or not os.path.exists(f + ".ms.mscz"):
        fail("musescore", "MuseScore doesn't open it", names[k][0])
    jobs = left[1:]

# What MuseScore makes of a file when it saves it again, too, is no fault of ours, unless something is lost.
for case in list(fails):
    for x in list(fails[case]):
        kind, _, _, key = x
        both = [f"{work}/ms/{key}{e}" for e in (".again.mscz", ".mscz.ms.mscz")]
        if kind == "again" and all(map(os.path.exists, both)) and lines(both[0]) == lines(both[1]):
            fails[case].remove(x); tally["FAIL"] -= 1; tally["as MuseScore"] += 1

where = {os.path.basename(s): s for s in scores}
part = "" if slice_ == "1/1" else "-" + slice_.replace("/", "of")
if cases != "1/1": part += "-cases" + cases.replace("/", "of")
if len(scores) == 1: part += "-" + os.path.splitext(os.path.basename(scores[0]))[0]
report = base = f"{reports}/roundtrip-{time.strftime('%Y%m%d-%H%M')}{part}"
# Runs that end in the same minute don't write over each other's reports.
for n in range(1, 1000):
    report = base + (f"-{n}" if n > 1 else "") + ".md"
    try: open(report, "x").close(); break
    except FileExistsError: pass
with open(report, "w") as o:
    o.write(f"# Edit, save, open again: slice {slice_} of the scores, {cases} of the cases\n\n{len(scores)} scores, {tally['RUN']} runs in {int(time.time() - start)} s: "
            f"{tally['SAME']} change nothing, {tally['REFUSED']} are refused, {tally['SKIP']} scores are unsound themselves, "
            f"MuseScore opened {tally['MuseScore']} results, {tally['as MuseScore']} change when saved again as in MuseScore. **{tally['FAIL']} failures.**\n\n"
            + ("MuseScore wasn't run: nothing here says that it opens the results, and it may change some of `again` too.\n\n" if every == "0" else "") +
            "Repeat one: `tools/roundtrip.sh -c CASE SCORE`.\n")
    for case, list_ in sorted(((c, l) for c, l in fails.items() if l), key=lambda x: -len(x[1])):
        o.write(f"\n## {case} ({len(list_)})\n\n")
        for _, what, run, _ in list_: o.write(f"- {run.split(' ', 1)[1]}: {what}\n")
print(f"{tally['FAIL']} failures in {tally['RUN']} runs on {len(scores)} scores, {tally['MuseScore']} opened by MuseScore, {int(time.time() - start)} s ({os.path.relpath(report, root)})")
print("  ".join(f"{k} {n}" for k, n in collections.Counter(k for l in fails.values() for k, *_ in l).most_common()))
print("slowest: " + ", ".join(f"{t:.1f} s {r}" for t, r in sorted(took, reverse=True)[:3]))
sys.exit(1 if tally["FAIL"] or not tally["DONE"] else 0)
PY
