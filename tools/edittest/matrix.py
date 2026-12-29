# SPDX-License-Identifier: MIT
"""Compare independent edit scripts on two builds, including live contracts and native reopen."""
from dataclasses import dataclass
from pathlib import Path
import argparse
import os
import re
import shlex
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from grid import Grid, plans

ROOT = HERE.parents[1]
REGRESS = HERE / "regress"
OUT = ROOT / "out/edittest/matrix"


def inputs():
    data = Path(os.environ["REFERENCE"]) / "src/src/importexport/tabledit/tests/data"
    yield data / "fingerings_1.mscx", ""
    yield REGRESS / "linked-lyrics.mscx", "append-measures 1|"
    yield REGRESS / "swap-guitarbend.mscx", "append-measures 1|"
    yield REGRESS / "anchor-tie.mscx", "append-measures 1|"
    yield REGRESS / "anchor-slur.mscx", "append-measures 1|add-excerpt 0|"
    yield REGRESS / "voice-roll.mscx", "append-measures 1|"
    yield REGRESS / "chord-labels.mscx", ""


@dataclass(frozen=True)
class Result:
    digests: tuple
    problem: str


def parse(log, scripts):
    results = []
    digests = None
    for line in log.splitlines():
        if line.startswith("BEGIN "):
            if digests is not None or line != f"BEGIN {len(results)}" or len(results) >= len(scripts):
                raise ValueError("unexpected start of edit")
            digests = []
        elif line.startswith("SNAP "):
            if digests is None or not re.fullmatch(r"SNAP [0-9a-f]{64}", line):
                raise ValueError("invalid score digest")
            digests.append(line[5:])
        elif line.startswith(("OK ", "FAIL ")):
            if digests is None:
                raise ValueError("result outside edit")
            problem = line if line.startswith("FAIL ") else ""
            if not problem and (line != f"OK {len(results)}" or len(digests) != len(scripts[len(results)])):
                raise ValueError("incomplete edit")
            results.append(Result(tuple(digests), problem))
            digests = None
    if len(results) != len(scripts) or digests is not None:
        raise ValueError(f"stopped after {len(results)} of {len(scripts)} edits")
    return results


def replay(driver, score, script):
    return shlex.join([str(driver), "--replay", str(script), str(score)])


def batch(driver, role, score, plan, scripts, grid=None):
    path = plan.with_suffix(f".{role}.log")
    with path.open("w") as output:
        try:
            run = subprocess.run([driver, "--matrix", plan, score], cwd=ROOT, stdout=output,
                                 stderr=subprocess.STDOUT, timeout=120)
        except subprocess.TimeoutExpired:
            run = None
    log = path.read_text(errors="replace")
    try:
        results = parse(log, [script.read_text().splitlines() for script in scripts])
        if grid is not None:
            for line in log.splitlines():
                grid.read(line)
        if run is None or run.returncode != int(any(r.problem for r in results)):
            raise ValueError("driver failed")
        return results
    except ValueError as exc:
        indexes = re.findall(r"^BEGIN (\d+)$", log, re.M)
        index = min(int(indexes[-1]) if indexes else 0, len(scripts) - 1)
        raise ValueError(f"{role} {score.name}: {exc}, see {path}\n{replay(driver, score, scripts[index])}") from exc


def run(old, new):
    OUT.mkdir(parents=True, exist_ok=True)
    grid = Grid()
    failures = count = 0
    for score, setup in inputs():
        plan = OUT / f"{score.stem}.plan"
        lines = [setup + cmd for cmd in plans()]
        plan.write_text("".join(line + "\n" for line in lines))
        scripts = []
        for i, line in enumerate(lines):
            path = OUT / f"{score.stem}-{i}.edit"
            steps = line.split("|")
            path.write_text("".join("case " + step + "\n" for step in steps))
            scripts.append(path)
        before = batch(old, "old", score, plan, scripts)
        after = batch(new, "new", score, plan, scripts, grid)
        for i, (a, b) in enumerate(zip(before, after)):
            count += 1
            if a.problem or b.problem or a.digests != b.digests:
                failures += 1
                print(score.name, lines[i], b.problem or a.problem or "changed saved score", file=sys.stderr)
                print(replay(old, score, scripts[i]), file=sys.stderr)
                print(replay(new, score, scripts[i]), file=sys.stderr)
    grid.report(OUT / "coverage.tsv")
    print(f"Edit checks: {count} pairs, {failures} failures")
    return int(failures != 0 or count == 0)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("old", type=Path)
    parser.add_argument("new", type=Path)
    args = parser.parse_args()
    try:
        sys.exit(run(args.old.resolve(), args.new.resolve()))
    except (OSError, ValueError) as exc:
        sys.exit(str(exc))
