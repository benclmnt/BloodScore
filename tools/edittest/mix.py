# SPDX-License-Identifier: MIT
"""Check audible mute and solo on either side of a verified loose MSCX save."""
import array
import json
import math
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import zipfile


def score(version, case):
    # Solo is on the second piano. Its attack is at 1 s. The first
    # piano would already sound at 0.5 s if the solo state were ignored.
    parts, staves = [], []
    for i in range(1, 3 if case == "solo" else 2):
        flag = "<mute>1</mute>" if case == "mute" else "<solo>1</solo>" if i == 2 else ""
        parts.append(f"""<Part id="{i}"><Staff id="{i}"/><trackName>Piano {i}</trackName>
          <Instrument id="piano"><instrumentId>keyboard.piano</instrumentId>
          <Channel><program value="0"/>{flag}</Channel></Instrument></Part>""")
        early = case == "solo" and i == 1
        rests = "<Rest><durationType>quarter</durationType></Rest>" if early else "<Rest><durationType>half</durationType></Rest>"
        staves.append(f"""<Staff id="{i}"><Measure><voice>
          <TimeSig><sigN>4</sigN><sigD>4</sigD></TimeSig>{rests}
          <Chord><durationType>half</durationType><Note><pitch>60</pitch><tpc>14</tpc></Note></Chord>
          {rests if early else ""}</voice></Measure></Staff>""")
    return f'<museScore version="{version}"><Score>{"".join(parts + staves)}</Score></museScore>'


def samples_of(path):
    data = path.read_bytes()
    if data[:4] != b"RIFF" or data[8:12] != b"WAVE":
        raise ValueError(f"{path.name} is not a WAV")
    chunks = {}
    pos = 12
    while pos + 8 <= len(data):
        name, size = struct.unpack_from("<4sI", data, pos)
        pos += 8
        chunks[name] = data[pos:pos + size]
        if len(chunks[name]) != size:
            raise ValueError(f"truncated {path.name}")
        pos += size + size % 2
    if b"fmt " not in chunks or b"data" not in chunks:
        raise ValueError(f"missing WAV chunks in {path.name}")
    codec, channels, rate, _, stride, bits = struct.unpack_from("<HHIIHH", chunks[b"fmt "])
    if (codec, channels, stride, bits) != (3, 2, 8, 32) or not rate:
        raise ValueError(f"expected stereo float WAV in {path.name}")
    samples = array.array("f", chunks[b"data"])
    if sys.byteorder != "little":
        samples.byteswap()
    if len(samples) < 4 * rate or len(samples) % 2 or not all(map(math.isfinite, samples)):
        raise ValueError(f"incomplete or invalid samples in {path.name}")
    return rate, samples


def peaks(path):
    rate, samples = samples_of(path)
    split = 2 * (rate * 9 // 10)
    return max(map(abs, samples[:split])), max(map(abs, samples[split:]))


def render(binary, jobs, root):
    spec = root / "jobs.json"
    spec.write_text(json.dumps([{"in": str(a), "out": str(b)} for a, b in jobs]))
    subprocess.run([binary, "-F", "-j", spec], timeout=120, check=True, stdout=subprocess.DEVNULL)


def matches(name, values):
    # Both engines can agree on an incorrectly saved mix. Require the
    # expected silence or delayed sound independently on every render.
    return all(early <= 1e-5 and (late <= 1e-5 if name.endswith("-mute") else late >= 1e-3)
               for early, late in values)


def legacy_tracks(fixtures):
    # Isolate one track per render. Two parts at opposite pans playing
    # the same notes can sound unchanged when both are reset to centre.
    for name, fixture in (("2", "compat206_data/ambitus.mscx"), ("3", "split_data/split01.mscx")):
        source = (fixtures / fixture).read_text()
        if source.count("<Channel>") != 1 or f'<museScore version="{name}.' not in source:
            raise ValueError(f"unexpected legacy fixture {fixture}")
        # Mute can let an attack through in the first audio buffer.
        # Start every case with the same quarter rest.
        head, first = source.split("<Chord>", 1)
        chord, tail = first.split("</Chord>", 1)
        if "<durationType>quarter</durationType>" not in chord:
            raise ValueError(f"expected a quarter note in {fixture}")
        source = head + "<Rest><durationType>quarter</durationType></Rest>" + tail
        for state, setting in (("left", '<controller ctrl="10" value="0"/>'),
                               ("right", '<controller ctrl="10" value="127"/>'),
                               ("mute", "<mute>1</mute>"), ("play", "")):
            yield f"{name}-{state}", source.replace("<Channel>", "<Channel>" + setting)


def levels(path):
    _, samples = samples_of(path)
    return tuple(max(map(abs, samples[channel::2])) for channel in (0, 1))


def same_track(name, before, after):
    # A silent renderer cannot establish a successful round trip.
    if name.endswith("-mute"):
        return max(before + after) <= 1e-5
    if max(before) < 1e-3:
        return False
    # Reverb can reach the other channel even at the pan limits.
    if (name == "3-left" and before[0] <= before[1]) or (name == "3-right" and before[1] <= before[0]):
        return False
    return all(math.isclose(a, b, rel_tol=1e-5, abs_tol=1e-6) for a, b in zip(before, after))


def resave(binary, path):
    original = path.read_bytes()
    result = subprocess.run([binary, "-o", path, path], capture_output=True, timeout=30)
    if result.returncode == 0:
        return "saved"
    if not path.is_file() or path.read_bytes() != original:
        raise ValueError(f"{path.name} changed on refusal")
    if result.returncode not in (4, 1333 % 256):
        raise ValueError(f"{path.name} exit {result.returncode}: {result.stderr[:200]}")
    return "refused"


def in_place(root):
    binary = os.environ["BSCORE"]
    fixtures = Path(os.environ["REFERENCE"]) / "src/src/engraving/tests"
    cases = []
    for name, xml in legacy_tracks(fixtures):
        for fmt in ("mscx", "mscz"):
            folder = root / f"{name}-{fmt}"
            folder.mkdir()
            path = folder / f"{name}.{fmt}"
            if fmt == "mscx":
                path.write_text(xml)
            else:
                with zipfile.ZipFile(path, "w") as archive:
                    archive.writestr(f"{name}.mscx", xml)
            cases.append((name, path))
    for phase in ("before", "after"):
        jobs = [(p, p.parent / f"{phase}.wav") for _, p in cases]
        render(binary, jobs, root)
        if phase == "before":
            results = [resave(binary, p) for _, p in cases]
    status = 0
    for (name, path), result in zip(cases, results):
        before, after = (levels(path.parent / f"{phase}.wav") for phase in ("before", "after"))
        ok = same_track(name, before, after)
        print("PASS" if ok else "FAIL", "in-place", path.name, result, "L/R", before, after)
        if not ok:
            status = 1
    return status


def run(root):
    cases = {}
    for version in ("3.02", "4.70"):
        for case in ("play", "mute", "solo"):
            name = f"{version}-{case}"
            source, saved = (root / f"{name}.{ext}" for ext in ("mscx", "mscz"))
            source.write_text(score(version, case))
            cases[name] = (source, saved)
    render(os.environ["BSCORE"], cases.values(), root)
    results = {name: {} for name in cases}
    for engine in ("BSCORE", "MSCORE"):
        jobs = []
        for name, pair in cases.items():
            for path in pair:
                wav = root / f"{engine}-{path.name}.wav"
                results[name][engine + path.suffix] = wav
                jobs.append((path, wav))
        render(os.environ[engine], jobs, root)
    status = 0
    for name, files in results.items():
        values = {label: peaks(path) for label, path in files.items()}
        bad = not matches(name, values.values())
        print("FAIL" if bad else "PASS", name, "early/late peaks",
              *(f"{label}={a:.5f}/{b:.5f}" for label, (a, b) in values.items()))
        if bad:
            status = 1
    return max(status, in_place(root))


if __name__ == "__main__":
    os.environ.setdefault("MS_BASIC_SF3", str(Path(os.environ["REFERENCE"]) / "MuseScore 4.app/Contents/Resources/sound/MS Basic.sf3"))
    try:
        with tempfile.TemporaryDirectory(prefix="edittest-mix-") as tmp:
            sys.exit(run(Path(tmp)))
    except (OSError, ValueError, struct.error, subprocess.SubprocessError) as error:
        sys.exit(f"FAIL mix: {error}")
