# SPDX-License-Identifier: MIT
"""Exercise forced native saves of Studio's bagpipe conversions under a memory limit."""
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from destinations import INPUT_REFUSED, music, tree


def bounded(args):
    # On macOS RLIMIT_AS does not bound resident memory. Watch the child
    # directly, with ample headroom below 1 GiB even on a fast allocator.
    with tempfile.TemporaryFile() as log:
        with subprocess.Popen(args, stdout=log, stderr=log) as proc:
            deadline = time.monotonic() + 5
            try:
                while proc.poll() is None:
                    rss = subprocess.run(["ps", "-o", "rss=", "-p", str(proc.pid)],
                                         capture_output=True, timeout=0.25).stdout.strip()
                    if proc.poll() is not None:
                        break
                    if not rss or int(rss) > 192 * 1024:
                        raise ValueError(f"stopped at RSS {rss.decode()} KiB")
                    if time.monotonic() >= deadline:
                        raise ValueError("took over five seconds")
                    time.sleep(.005)
            finally:
                if proc.poll() is None:
                    proc.kill()
        log.seek(0)
        return proc.returncode, log.read(300).decode(errors="replace")


def save(binary, source, output, refuse=False):
    before = tree(source.parent) if refuse else {}
    force = [] if source.suffix == ".mscz" else ["-f"]
    code = "interrupted"
    try:
        code, message = bounded([binary, *force, "-o", output, source])
    finally:
        if refuse:
            after = tree(source.parent)
            changed = [str(k) for k in sorted(before.keys() | after.keys()) if before.get(k) != after.get(k)]
            if changed:
                raise ValueError(f"exit {code}, unexpected writes {changed}")
    if code != (INPUT_REFUSED if refuse else 0):
        raise ValueError(f"exit {code} {message}")
    if not refuse:
        with zipfile.ZipFile(output) as archive:
            if not archive.read("Thumbnails/thumbnail.png").startswith(b"\x89PNG\r\n\x1a\n"):
                raise ValueError("missing thumbnail")
            member, = (n for n in archive.namelist() if "/" not in n and n.endswith(".mscx"))
            return music(ET.fromstring(archive.read(member)).find("Score"))


def check(binary, root, ref, name, variant):
    song = root / f"{name}.bww"
    shutil.copyfile(ref / "src/src/importexport/bww/tests/data" / song.name, song)
    output = root / "current.mscz"
    if variant == "original":
        source = song
    else:
        digest = hashlib.sha1(song.read_bytes()).hexdigest()[:10]
        cached = ref / "cache/mscx" / f"{name}_bww_{digest}.mscx"
        doc = ET.parse(cached)
        empty = [n for n in doc.iter("baseNote") if not n.text]
        if not empty:
            raise ValueError("expected empty triplet bases in the Studio conversion")
        if variant == "corrected":
            for node in empty:
                node.text = "eighth"
        if variant == "meter":
            # Change from 4/4 to 2/2 a full bar before the faulty triplets.
            bars = doc.findall("./Score/Staff/Measure")
            bars[-2].find("voice").insert(0, ET.fromstring("<TimeSig><sigN>2</sigN><sigD>2</sigD></TimeSig>"))
        source = root / "studio.mscx"
        if variant == "studio":
            shutil.copyfile(cached, source)
        else:
            doc.write(source, encoding="utf-8")
        if variant != "corrected":
            save(binary, song, output)
            save(binary, source, output, refuse=True)
            return
    expected = save(binary, source, output)
    if not any(bar for staff in expected for bar in staff) or save(binary, output, root / "again.mscz") != expected:
        raise ValueError("notes or ties missing on reopen")


def main():
    failed = False
    for name in ("testTieTriplet", "testTriplets", "testDuration"):
        variants = ["original", "studio"]
        if name == "testTieTriplet":
            variants.extend(["corrected", "meter"])
        for variant in variants:
            with tempfile.TemporaryDirectory() as tmp:
                try:
                    check(os.environ["BSCORE"], Path(tmp), Path(os.environ["REFERENCE"]), name, variant)
                    print("PASS", name, variant)
                except (OSError, ValueError, KeyError, subprocess.TimeoutExpired, zipfile.BadZipFile, ET.ParseError) as e:
                    print("FAIL", name, variant, e)
                    failed = True
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
