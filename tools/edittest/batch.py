# SPDX-License-Identifier: MIT
"""Run a deterministic serial sample with an external step timeout.

The child does all score work. A watchdog outside the process can still
report the last command if the editor traps or never returns.
"""
import argparse
import hashlib
import itertools
import shutil
import os
from pathlib import Path
import random
import selectors
import shlex
import subprocess
import sys
import time
import zipfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from findings import Finding, Reports, edit_finding

ROOT = HERE.parents[1]
REF = Path(os.environ["REFERENCE"])
DRIVER = os.environ.get("EDITTEST_DRIVER")
OUT = ROOT / "out/edittest"


def corpus(seed):
    files = []
    for folder, pattern in [(REF / "src/vtest/scores", "*.msc[zx]"),
                            (REF / "src/src", "**/tests/data/**/*.msc[zx]"),
                            (REF / "cache/edits", "*/*.mscx")]:
        pool = sorted(folder.glob(pattern))
        files.extend(random.Random(seed).sample(pool, min(len(pool), 128)))
    return files


def lyric_scores(paths):
    """Each distinct native score with lyrics, including edited saves."""
    seen = set()
    for path in paths:
        data = path.read_bytes()
        if data.startswith(b"PK"):
            try:
                with zipfile.ZipFile(path) as archive:
                    if not any(b"<Lyrics" in archive.read(name) for name in archive.namelist()
                               if name.endswith(".mscx") and "/" not in name):
                        continue
            except (zipfile.BadZipFile, RuntimeError, OSError):
                # Pass unreadable archives on to the normal open check.
                pass
        elif b"<Lyrics" not in data:
            continue
        key = hashlib.sha256(data).digest()
        if key not in seen:
            seen.add(key)
            yield path


def corrections(opts, deadline, reports):
    paths = [p.resolve() for p in opts.scores] or itertools.chain(
        sorted((REF / "src/vtest/scores").glob("*.msc[zx]")),
        sorted((REF / "src/src").glob("**/tests/**/*.msc[zx]")),
        sorted((REF / "cache/edits").glob("*/*.mscx")),
        sorted((REF / "corpus/big").glob("*.msc[zx]")))
    count, status = 0, 0
    files = lyric_scores(paths)
    while batch := list(itertools.islice(files, 128)):
        seed = (opts.seed + count) % (1 << 64)
        args = [str(seed), str(len(batch)), "--about", "corrections", *batch]
        code = watch(args, deadline, opts.step, reports)
        if code == 124:
            return code
        status = max(code, status)
        count += len(batch)
    print(f"CORPUS {count} distinct scores with lyrics")
    return status if count else 2


def crash(case, score, steps, reason, reports, deadline, timeout):
    folder = OUT / case
    folder.mkdir(parents=True, exist_ok=True)
    source = Path(score)
    score = folder / ("crash" + source.suffix)
    if source.resolve() != score.resolve():
        shutil.copyfile(source, score)
    script = folder / "crash.edit"

    def save(lines, verified):
        script.write_text("".join(x + "\n" for x in lines))
        command = "blood run edittest.main -- --replay " + shlex.join([str(script), str(score)])
        report = f"CRASH {reason}\nverified {verified}\n{command}\n"
        (folder / "crash.txt").write_text(report)
        return command

    # Keep the full trace if the crash occurred during reduction or
    # doesn't repeat. Never file a timeout just because a batch expired.
    save(steps, False)
    print(f"CRASH {case} {reason}", file=sys.stderr)
    probe = folder / "probe.edit"

    def repeats(lines):
        left = deadline - time.monotonic()
        if left <= 0:
            return False
        probe.write_text("".join(x + "\n" for x in lines))
        try:
            result = subprocess.run([DRIVER, "--replay", probe, score], cwd=ROOT,
                                    capture_output=True, timeout=min(left, timeout))
        except subprocess.TimeoutExpired:
            return reason == "step timeout" and left >= timeout
        trace = [x[5:] for x in result.stdout.decode(errors="replace").splitlines() if x.startswith("STEP ")]
        return trace == list(lines) and reason == f"exit {result.returncode}"

    try:
        if not repeats(steps):
            return
        # Generated sequences contain at most five commands. Keep the
        # failing action and don't switch to another crash in setup.
        best = steps
        if 1 < len(steps) <= 5 and reason != "step timeout":
            candidates = (prefix + (steps[-1],) for n in range(len(steps) - 1)
                          for prefix in itertools.combinations(steps[:-1], n))
            best = next((lines for lines in candidates if repeats(lines)), steps)
        command = save(best, True)
        action = best[-1].split() if best else ["case", "open"]
        code = action[-1] if action[1] in ("range-action", "each-note-action", "select-all-action") else action[1]
        reports.add(Finding(8, "CRASH", f"{code} {reason}", f"{code} ({reason})", command))
    finally:
        probe.unlink(missing_ok=True)


def watch(args, deadline, timeout, reports, case=None, score=None):
    steps, pending = [], b""
    with subprocess.Popen([DRIVER, *args], cwd=ROOT, stdout=subprocess.PIPE) as child, selectors.DefaultSelector() as sel:
        sel.register(child.stdout, selectors.EVENT_READ)
        try:
            while True:
                remaining = deadline - time.monotonic()
                if remaining <= 0 or not sel.select(min(remaining, timeout)):
                    if time.monotonic() >= deadline:
                        print("BUDGET batch time elapsed")
                        return 124
                    if case:
                        child.kill()
                        child.wait()
                        crash(case, score, steps, "step timeout", reports, deadline, timeout)
                    return 1
                data = os.read(child.stdout.fileno(), 65536)
                if not data:
                    break
                *lines, pending = (pending + data).split(b"\n")
                for raw in lines:
                    line = raw.decode(errors="replace")
                    print(line, flush=True)
                    if line.startswith("RUN "):
                        _, case, score = line.split(" ", 2)
                        steps = []
                    elif line.startswith("STEP "):
                        steps.append(line[5:])
                    elif case and line == f"REPRO {case}":
                        reports.add(edit_finding(OUT / case))
                    elif line.startswith(("DONE ", "SKIP ")):
                        case = None
            status = child.wait()
            if case and status not in (0, 1, 2):
                crash(case, score, steps, f"exit {status}", reports, deadline, timeout)
            return status if status in (0, 1, 2) else 1
        finally:
            if child.poll() is None:
                child.kill()
                child.wait()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--lyric-corpus", action="store_true")
    mode.add_argument("--regress", action="store_true")
    mode.add_argument("--layout", action="store_true")
    mode.add_argument("--layout-replay", type=Path)
    parser.add_argument("--seconds", type=int, default=120)
    parser.add_argument("--step", type=int, default=30)
    parser.add_argument("--about")
    parser.add_argument("--file", type=Path, metavar="BOARD",
                        help="opt in to writing verified findings to an existing task board")
    parser.add_argument("seed", type=int, nargs="?")
    parser.add_argument("count", type=int, nargs="?", default=20)
    parser.add_argument("scores", type=Path, nargs="*")
    opts = parser.parse_intermixed_args()
    if min(opts.seconds, opts.step, opts.count) < 1:
        parser.error("budgets and count must be positive")
    reports = Reports(opts.file)
    if opts.layout or opts.layout_replay:
        import layout
        return layout.run(OUT, opts, reports)
    if opts.seed is None:
        opts.seed = 42
    deadline = time.monotonic() + opts.seconds
    if opts.lyric_corpus:
        return corrections(opts, deadline, reports)
    if opts.regress:
        status = 0
        directory = HERE / "regress"
        for line in (directory / "cases").read_text().splitlines():
            if not line or line.startswith("#"):
                continue
            name, path = line.split(" ", 1)
            base = directory if path.startswith("./") else ROOT if path.startswith("pkg/") else REF / "src"
            score = base / path
            print("REGRESS", name, path, flush=True)
            status = max(status, watch(["--replay", directory / name, score], deadline, opts.step, reports,
                                       f"regress-{score.stem}", score))
            if status == 124:
                break
        return status
    paths = [p.resolve() for p in opts.scores] or corpus(opts.seed)
    args = [str(opts.seed), str(opts.count)]
    if opts.about:
        args += ["--about", opts.about]
    return watch([*args, *paths], deadline, opts.step, reports)


if __name__ == "__main__":
    sys.exit(main())
