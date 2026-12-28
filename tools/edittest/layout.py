# SPDX-License-Identifier: MIT
"""One draw batch per reduction round, shared by both layout generators."""
import json
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time

import beams
from findings import Finding

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import mutate
import random_scores

dd = random_scores.dd


def difference(directory, name, glyphs):
    files = [directory / side / (name + ".json") for side in "rc"]
    if not all(p.is_file() for p in files):
        raise ValueError(f"incomplete draw batch for {name}")
    a, b = [dd.primitives(json.loads(p.read_bytes())) for p in files]
    for side, left, right in [("reference", a, b), ("current", b, a)]:
        unmatched = dd.unmatched(left, right, .02)
        if not unmatched:
            continue
        p, q = unmatched[0]
        key = p[0]
        element = p[3][1]
        # Page-level DrawData often lacks object labels. Prefer the
        # actual SMuFL symbol over the mutation which triggered the diff.
        primitive = key[1]
        if primitive == "text" and key[2] and ord(key[2][0]) in glyphs:
            primitive = glyphs[ord(key[2][0])]
        elif primitive in ("path", "poly"):
            primitive += "-" + str(len(key[3]) if primitive == "path" else key[3])
        if element.startswith("page_"):
            element = re.split(r"(?=[A-Z0-9-])", primitive, 1)[0] or primitive
        owner = 4 if element.lower() in ("page", "system", "stafflines", "barline", "measure", "poly", "path") else 5
        return owner, f"{element} {primitive} {side}", " ".join(dd.show(p, q).split())[:160]
    return None


def candidates(source, folder, prefix):
    # Try suffix removals across all staves together. Preserve the
    # archive's original style, pictures and other resources.
    if source.suffix == ".mscz":
        s = mutate.Score(str(source), None)
        count = min((len(staff.findall("Measure")) for staff in s.staves), default=0)
        for keep in sorted({count - 1, count // 2, 1}, reverse=True):
            if not 0 < keep < count:
                continue
            for staff in s.staves:
                for bar in staff.findall("Measure")[keep:]:
                    staff.remove(bar)
            name = f"{prefix}-{keep}"
            path = folder / (name + ".mscz")
            s.save(path, name)
            yield path
    else:
        # The generated scores label removable groups in XML comments.
        text = source.read_text()
        keys = list(dict.fromkeys(re.findall(r"<!--(\d+)-->", text)))
        if not keys:
            return
        size = max(1, (len(keys) + 3) // 4)
        for i in range(0, len(keys), size):
            pattern = r"<!--(%s)-->.*?<!--/\1-->" % "|".join(keys[i:i + size])
            path = folder / f"{prefix}-{i}.mscx"
            path.write_text(re.sub(pattern, "", text, flags=re.S))
            yield path


def batch(base, seed, count, replay, reports):
    data = Path(dd.REFERENCE) / "src/fonts/smufl/glyphnames.json"
    glyphs = {int(v["codepoint"][2:], 16): k for k, v in json.loads(data.read_bytes()).items()}
    scores = base / "s"
    scores.mkdir()
    if replay:
        shutil.copyfile(replay, scores / replay.name)
    else:
        mutate.variants(str(seed), count, list(mutate.KINDS), str(scores))
        for i in range(count):
            maker = random_scores.Maker(f"{seed}-{i}", [])
            (scores / f"random-{i}.mscx").write_text(maker.score())
    random_scores.draw(str(base))
    found = {}
    for score in sorted(scores.iterdir()):
        diff = difference(base, score.stem, glyphs)
        if diff:
            owner, key, detail = diff
            found.setdefault(key, (score, owner, detail))
    print(f"LAYOUT {seed} {len(list(scores.iterdir()))} drawn, {len(found)} distinct differences", flush=True)
    if not found:
        return 0
    if replay:
        print(next(iter(found.items())))
        return 1
    # Recheck every original alongside the smaller candidates. Never
    # replace a finding with a different layout error from the reduction.
    check = base / "verify"
    folder = check / "s"
    folder.mkdir(parents=True)
    probes = {}
    for i, (key, (score, _, _)) in enumerate(found.items()):
        original = folder / score.name
        shutil.copyfile(score, original)
        probes[key] = [original, *candidates(score, folder, f"try-{i}")]
    time.sleep(2)
    random_scores.draw(str(check))
    for i, (key, choices) in enumerate(probes.items()):
        for score in sorted(choices, key=lambda p: p.stat().st_size):
            try:
                diff = difference(check, score.stem, glyphs)
            except ValueError:
                continue
            if diff and diff[1] == key:
                owner, _, detail = diff
                case = base.parent / f"layout-{seed}-{i}"
                case.mkdir(exist_ok=True)
                path = case / ("score" + score.suffix)
                shutil.copyfile(score, path)
                reports.add(Finding(owner, "layout", key, f"{key} — {detail}", choices[0].name, path))
                break
        else:
            print(f"UNVERIFIED {key}", flush=True)
    return 1


def run(out, opts, reports):
    def expired(*_):
        raise TimeoutError

    seed = opts.seed if opts.seed is not None else time.time_ns()
    print(f"LAYOUT seed {seed}", flush=True)
    signal.signal(signal.SIGALRM, expired)
    signal.alarm(opts.seconds)
    try:
        with tempfile.TemporaryDirectory(dir=out) as tmp:
            replay = opts.layout_replay
            if replay:
                with replay.open('rb') as f:
                    if beams.MARK.encode() in f.read(128):
                        return beams.batch(Path(tmp), seed, replay, reports)
                return batch(Path(tmp), seed, opts.count, replay, reports)
            status = batch(Path(tmp), seed, opts.count, None, reports)
            time.sleep(2)
            return max(status, beams.batch(Path(tmp), seed, None, reports))
    except TimeoutError:
        print("BUDGET layout batch time elapsed")
        return 124
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        print(error, file=sys.stderr)
        return 2
    finally:
        signal.alarm(0)
