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


def peaks(path):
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
    return status


if __name__ == "__main__":
    os.environ.setdefault("MS_BASIC_SF3", str(Path(os.environ["REFERENCE"]) / "MuseScore 4.app/Contents/Resources/sound/MS Basic.sf3"))
    try:
        with tempfile.TemporaryDirectory(prefix="edittest-mix-") as tmp:
            sys.exit(run(Path(tmp)))
    except (OSError, ValueError, struct.error, subprocess.SubprocessError) as error:
        sys.exit(f"FAIL mix: {error}")
