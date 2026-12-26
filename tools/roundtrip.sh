#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Whether edited scores can be saved, opened again and undone: every case of tools/edits/cases.edit and roundtrip.edit, at
# two places in every score, also with parts and in a part (app/roundtrip says what is checked).
#
#   tools/roundtrip.sh [-n I/N] [-m EVERY] [-c CASE] [SCORE|DIR ...]
#   (default: reference/src/vtest/scores; -n does every Nth score, from the Ith; MuseScore opens every EVERYth result, 0 for none, default 40)
#
# One at a time; the whole corpus takes about an hour, so take slices. The places follow from the names, so runs repeat.
# Report, by kind of edit: reports/roundtrip-YYYYMMDD-HHMM.md. Exit 0 only if all went well.
set -uo pipefail
. "$(dirname "${BASH_SOURCE[0]}")/env.sh"
slice=1/1; every=40; only=""
while getopts n:m:c: a; do case $a in n) slice="$OPTARG" ;; m) every="$OPTARG" ;; c) only="$OPTARG" ;; *) exit 2 ;; esac; done; shift $((OPTIND - 1))
[ $# -gt 0 ] || set -- "$REFERENCE/src/vtest/scores"
cd "$ROOT" && blood build roundtrip.main -o app/roundtrip/roundtrip >/dev/null || exit 2
work="$(mktemp -d)"; trap 'rm -rf "$work"' EXIT
mkdir -p "$work/ms" reports
cat tools/edits/cases.edit tools/edits/roundtrip.edit | awk -v only="$only" 'only == "" || $1 == only' > "$work/spec"
for a in "$@"; do if [ -d "$a" ]; then find "$a" -name '*.msc[xz]'; else echo "$a"; fi; done | sort | awk -v s="$slice" 'BEGIN {split(s, p, "/")} NR % p[2] == p[1] % p[2]' > "$work/scores"
python3 -I - "$work" "$ROOT" "$MSCORE" "$every" "$slice" <<'PY'
import collections, json, os, re, subprocess, sys, time
work, root, mscore, every, slice_ = sys.argv[1:]
scores = open(work + "/scores").read().splitlines()
fails, tally, names = collections.defaultdict(list), collections.Counter(), {}
start = time.time()

def fail(kind, what, run):
    tally["FAIL"] += 1
    fails[run.split(" ")[0]].append((kind, what, run))

for i, score in enumerate(scores):
    out = f"{work}/ms/{i}"; os.makedirs(out)
    skip = 0
    while True:
        cmd = [root + "/app/roundtrip/roundtrip", work + "/spec", root + "/tools/edits/keeps.txt", out, str(skip), every, score]
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, errors="replace", timeout=300)
            code, text, err = r.returncode, r.stdout, r.stderr
        except subprocess.TimeoutExpired as e:
            code, text, err = "timeout", (e.stdout or b"").decode(errors="replace"), ""
        run, ended = "", False
        for line in text.splitlines():
            word, _, rest = line.partition(" ")
            if word == "RUN": n, run = rest.split(" ", 1); skip = int(n); names[f"{i}/{n}"] = (run, score); tally["RUN"] += 1
            elif word == "FAIL": what, _, name = rest.rpartition(": "); fail(what.split(" ")[0], what, name)
            elif word in ("DONE", "SKIP"): ended = True; tally[word] += 1
            else: tally[word] += 1
        if ended: break
        if not run: fail("open", f"unedited, exit {code}: {err.strip()[-200:]}", f"- {os.path.basename(score)}"); break
        fail("hang" if code == "timeout" else "crash", " ".join(err.split())[:300], run)

# MuseScore opens what was picked, in one go; if it dies the first file without a result is to blame.
jobs = [(f"{work}/ms/{k}.mscz", k) for k in names if os.path.exists(f"{work}/ms/{k}.mscz")]
tally["MuseScore"] = len(jobs)
while jobs:
    json.dump([{"in": f, "out": f + ".mscx"} for f, _ in jobs], open(work + "/jobs.json", "w"))
    subprocess.run([mscore, "-F", "-j", work + "/jobs.json"], capture_output=True, timeout=3600)
    left = [j for j in jobs if not os.path.exists(j[0] + ".mscx")]
    if not left: break
    if len(left) == len(jobs):
        alive = subprocess.run([mscore, "-F", "-o", work + "/alive.mscz", scores[0]], capture_output=True).returncode == 0
        if not alive: sys.exit("roundtrip.sh: MuseScore doesn't run, so this is no result")
    f, k = left[0]
    # Alone, so that one before it isn't blamed.
    if subprocess.run([mscore, "-F", "-o", f + ".mscx", f], capture_output=True).returncode != 0 or not os.path.exists(f + ".mscx"):
        fail("musescore", "MuseScore doesn't open it", names[k][0])
    jobs = left[1:]

where = {os.path.basename(s): s for s in scores}
report = f"{root}/reports/roundtrip-{time.strftime('%Y%m%d-%H%M')}.md"
with open(report, "w") as o:
    o.write(f"# Edit, save, open again: slice {slice_} of the scores\n\n{len(scores)} scores, {tally['RUN']} runs in {int(time.time() - start)} s: "
            f"{tally['SAME']} change nothing, {tally['REFUSED']} are refused, {tally['SKIP']} scores are unsound themselves, "
            f"MuseScore opened {tally['MuseScore']} results. **{tally['FAIL']} failures.**\n\n"
            "Repeat one: `tools/roundtrip.sh -c CASE SCORE`.\n")
    for case, list_ in sorted(fails.items(), key=lambda x: -len(x[1])):
        o.write(f"\n## {case} ({len(list_)})\n\n")
        for kind, what, run in list_: o.write(f"- {run.split(' ', 1)[1]}: {what}\n")
print(f"{tally['FAIL']} failures in {tally['RUN']} runs on {len(scores)} scores, {tally['MuseScore']} opened by MuseScore, {int(time.time() - start)} s ({os.path.relpath(report, root)})")
print("  ".join(f"{k} {n}" for k, n in collections.Counter(k for l in fails.values() for k, _, _ in l).most_common()))
sys.exit(1 if tally["FAIL"] or not tally["DONE"] else 0)
PY
