# SPDX-License-Identifier: MIT
"""Run a deterministic serial sample with an external step timeout.

The child does all score work. A watchdog outside the process can still
report the last command if the editor traps or never returns.
"""
import argparse
import os
from pathlib import Path
import random
import selectors
import shlex
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
REF = Path(os.environ["REFERENCE"])
DRIVER = os.environ["EDITTEST_DRIVER"]
OUT = ROOT / "out/edittest"


def corpus(seed):
    files = []
    for folder, pattern in [(REF / "src/vtest/scores", "*.msc[zx]"),
                            (REF / "src/src", "**/tests/data/**/*.msc[zx]"),
                            (REF / "cache/edits", "*/*.mscx")]:
        pool = sorted(folder.glob(pattern))
        files.extend(random.Random(seed).sample(pool, min(len(pool), 128)))
    return files


def crash(case, score, steps, reason):
    folder = OUT / case
    folder.mkdir(parents=True, exist_ok=True)
    script = folder / "crash.edit"
    script.write_text("".join(x + "\n" for x in steps))
    command = "blood run edittest.main -- --replay " + shlex.join([str(script.relative_to(ROOT)), str(score)])
    report = f"CRASH {reason}\n{command}\n"
    (folder / "crash.txt").write_text(report)
    print(report, file=sys.stderr)


def watch(args, deadline, timeout, case=None, score=None):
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
                        crash(case, score, steps, "step timeout")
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
                    elif line.startswith("DONE "):
                        case = None
            status = child.wait()
            if case and status not in (0, 1, 2):
                crash(case, score, steps, f"exit {status}")
            return status if status in (0, 1, 2) else 1
        finally:
            if child.poll() is None:
                child.kill()
                child.wait()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--regress", action="store_true")
    parser.add_argument("--seconds", type=int, default=120)
    parser.add_argument("--step", type=int, default=30)
    parser.add_argument("--about")
    parser.add_argument("seed", type=int, nargs="?", default=42)
    parser.add_argument("count", type=int, nargs="?", default=20)
    parser.add_argument("scores", type=Path, nargs="*")
    opts = parser.parse_intermixed_args()
    deadline = time.monotonic() + opts.seconds
    if opts.regress:
        status = 0
        directory = HERE / "regress"
        for line in (directory / "cases").read_text().splitlines():
            if not line or line.startswith("#"):
                continue
            name, path = line.split(" ", 1)
            score = directory / path if path.startswith("./") else REF / "src" / path
            print("REGRESS", name, path, flush=True)
            status = max(status, watch(["--replay", directory / name, score], deadline, opts.step,
                                       f"regress-{score.stem}", score))
            if status == 124:
                break
        return status
    paths = [p.resolve() for p in opts.scores] or corpus(opts.seed)
    args = [str(opts.seed), str(opts.count)]
    if opts.about:
        args += ["--about", opts.about]
    return watch([*args, *paths], deadline, opts.step)


if __name__ == "__main__":
    sys.exit(main())
