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
import subprocess
import sys
import tempfile
import time
import zipfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from findings import Finding, Reports, checked_regression, edit_finding
from grid import Grid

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


def shard(text):
    """K/N, with K from 1 to N."""
    k, n = map(int, text.split("/"))
    if not 1 <= k <= n:
        raise ValueError(text)
    return k, n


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


def shrink_crash(score, repeats, deadline, timeout):
    """Try the same block cuts as the in-process reducer, in isolation."""
    original = score
    reduced = score.with_name("reduced.mscx")
    index = 0
    with tempfile.TemporaryDirectory(dir=score.parent) as tmp:
        probe = Path(tmp) / reduced.name
        for _ in range(24):
            left = deadline - time.monotonic()
            if left <= 0:
                break
            try:
                result = subprocess.run([DRIVER, "--shrink", score, str(index)], cwd=ROOT,
                                        capture_output=True, timeout=min(left, timeout))
            except subprocess.TimeoutExpired:
                break
            # Failure during generation isn't a replay of the crash.
            if result.returncode or not result.stdout.startswith(b"CUT\n"):
                break
            index += 1
            data = result.stdout[4:]
            if not data:
                continue
            probe.write_bytes(data)
            if repeats(probe):
                score = probe.replace(reduced)
                index = 0
    # The archived path must work too. Keep the verified source when
    # the budget runs out or a crash depends on a relative file path.
    return reduced if score == reduced and repeats(reduced) else original


def crash(case, score, steps, reason, reports, deadline, timeout):
    folder = OUT / case
    folder.mkdir(parents=True, exist_ok=True)
    source = Path(score)
    score = folder / ("crash" + source.suffix)
    if source.resolve() != score.resolve():
        shutil.copyfile(source, score)
    script = folder / "crash.edit"

    def save(lines, verified):
        action = lines[-1].split() if lines else ["case", "open"]
        code = action[-1] if action[1] in ("range-action", "beats-action", "each-note-action", "select-all-action") else action[1]
        script.write_text("".join(x + "\n" for x in lines))
        finding = Finding(8, "CRASH", f"{code} {reason}", f"{code} ({reason})", source.name, score, script)
        command = finding.replay(folder)
        report = f"CRASH {reason}\nverified {verified}\n{command}\n"
        (folder / "crash.txt").write_text(report)
        return finding

    # Keep the full trace if the crash occurred during reduction or
    # doesn't repeat. Never file a timeout just because a batch expired.
    save(steps, False)
    print(f"CRASH {case} {reason}", file=sys.stderr)
    probe = folder / "probe.edit"

    def repeats(lines, path):
        left = deadline - time.monotonic()
        if left <= 0:
            return False
        probe.write_text("".join(x + "\n" for x in lines))
        try:
            result = subprocess.run([DRIVER, "--replay", probe, path], cwd=ROOT,
                                    capture_output=True, timeout=min(left, timeout))
            if reason != f"exit {result.returncode}":
                return False
            output = result.stdout
        except subprocess.TimeoutExpired as exc:
            if reason != "step timeout" or left < timeout:
                return False
            output = exc.stdout or b""
        trace = [x[5:] for x in output.decode(errors="replace").splitlines() if x.startswith("STEP ")]
        return trace == list(lines)

    try:
        if not repeats(steps, score):
            return
        # Generated sequences contain at most five commands. Keep the
        # failing action and don't switch to another crash in setup.
        best = steps
        if 1 < len(steps) <= 5 and reason != "step timeout":
            candidates = (prefix + (steps[-1],) for n in range(len(steps) - 1)
                          for prefix in itertools.combinations(steps[:-1], n))
            best = next((lines for lines in candidates if repeats(lines, score)), steps)
        if best and reason != "step timeout" and source.resolve() != (folder / "reduced.mscx").resolve():
            score = shrink_crash(score, lambda path: repeats(best, path), deadline, timeout)
        reports.add(save(best, True))
    finally:
        probe.unlink(missing_ok=True)


def watch(args, deadline, timeout, reports, case=None, score=None, midi=None):
    steps, pending = [], b""
    env = os.environ.copy()
    env.pop("EDITTEST_MIDI_PREFIX", None)
    grid = Grid()
    if case is None:
        grid.include_fixed_actions()
        env["EDITTEST_COVERAGE"] = "1"
    if midi:
        env["EDITTEST_MIDI_PREFIX"] = str(midi)
    with subprocess.Popen([DRIVER, *args], cwd=ROOT, stdout=subprocess.PIPE, env=env) as child, selectors.DefaultSelector() as sel:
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
                    if grid.read(line):
                        continue
                    print(line, flush=True)
                    if line.startswith("RUN "):
                        _, case, score = line.split(" ", 2)
                        steps = []
                    elif line.startswith("STEP "):
                        steps.append(line[5:])
                    elif case and line == f"REPRO {case}":
                        reports.add(edit_finding(OUT / case, local=reports.regressions is not None))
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
            grid.report(OUT / f"coverage-{args[0]}.tsv")


def compare_midi(root):
    # All edited archives go through one Studio session, including undo
    # and redo. The unrolled note-on times retain every repeat pass.
    from mix import render
    projects = sorted(root.glob("*.mscz"))
    if not projects:
        print("No MIDI edit steps in this batch")
        return 0
    targets = [path.with_suffix(".studio.mid") for path in projects]
    render(os.environ["MSCORE"], zip(projects, targets), root)
    status = 0
    for i in range(0, len(projects), 128):
        pairs = [file for src, dst in zip(projects[i:i+128], targets[i:i+128])
                 for file in (src.with_suffix(".mid"), dst)]
        code = subprocess.run([DRIVER, "--check-midi", *pairs], timeout=120).returncode
        status = max(status, code if code >= 0 else 1)
    return status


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
    parser.add_argument("--shard", type=shard, default=(1, 1), metavar="K/N",
                        help="every Nth case of --regress from the Kth on; run all N for the whole batch")
    parser.add_argument("--midi", action="store_true", help="compare note-on ticks with Studio after relevant edits")
    parser.add_argument("--local-regressions", action="store_true",
                        help="keep verified edit findings locally, or include those cases in --regress")
    parser.add_argument("--file", action="store_true",
                        help="file verified findings as public GitHub issues")
    parser.add_argument("seed", type=int, nargs="?")
    parser.add_argument("count", type=int, nargs="?", default=20)
    parser.add_argument("scores", type=Path, nargs="*")
    opts = parser.parse_intermixed_args()
    if min(opts.seconds, opts.step, opts.count) < 1:
        parser.error("budgets and count must be positive")
    reports = Reports(opts.file, OUT / "regressions" if opts.local_regressions else None)
    if opts.midi and (opts.layout or opts.layout_replay or opts.lyric_corpus):
        parser.error("--midi applies to edit and regression batches")
    if opts.layout or opts.layout_replay:
        import layout
        return layout.run(OUT, opts, reports)
    if opts.seed is None:
        opts.seed = 42
    deadline = time.monotonic() + opts.seconds
    if opts.lyric_corpus:
        return corrections(opts, deadline, reports)
    if opts.midi:
        with tempfile.TemporaryDirectory(prefix="edittest-midi-") as directory:
            root = Path(directory)
            result = edits(opts, deadline, reports, root)
            try:
                return max(result, compare_midi(root))
            except (OSError, subprocess.SubprocessError) as error:
                print(f"FAIL MIDI comparison {error}", file=sys.stderr)
                return max(1, result)
    return edits(opts, deadline, reports)


def edits(opts, deadline, reports, midi=None):
    if opts.regress:
        status = 0
        if reports.regressions:
            for folder in sorted(reports.regressions.glob("edittest-*")):
                item = checked_regression(folder)
                print("REGRESS", folder.name, item.detail, flush=True)
                status = max(status, watch(["--replay", item.script, item.score], deadline, opts.step, reports,
                                           folder.name, item.score, midi / folder.name if midi else None))
                if status == 124:
                    return status
        directory = HERE / "regress"
        seen = 0
        for index, line in enumerate((directory / "cases").read_text().splitlines(), 1):
            if not line or line.startswith("#"):
                continue
            seen += 1
            if seen % opts.shard[1] != opts.shard[0] % opts.shard[1]:
                continue
            name, path = line.split(" ", 1)
            base = directory if path.startswith("./") else ROOT if path.startswith("pkg/") else REF / "src"
            score = base / path
            print("REGRESS", name, path, flush=True)
            status = max(status, watch(["--replay", directory / name, score], deadline, opts.step, reports,
                                       f"regress-{score.stem}", score, midi / f"{index}-{name}" if midi else None))
            if status == 124:
                break
        return status
    paths = [p.resolve() for p in opts.scores] or corpus(opts.seed)
    args = [str(opts.seed), str(opts.count)]
    if opts.about:
        args += ["--about", opts.about]
    if opts.about == "voices" and not opts.scores:
        data = REF / "src/src/importexport/tabledit/tests/data"
        marked = [HERE / "regress/linked-lyrics.mscx", data / "fingerings_1.mscx",
                  data / "chord_C_D.mscx", data / "dynamic.mscx", data / "tie_1.mscx"]
        args += ["--marked", str(len(marked)), *marked]
    return watch([*args, *paths], deadline, opts.step, reports, midi=midi / "seed" if midi else None)


if __name__ == "__main__":
    sys.exit(main())
