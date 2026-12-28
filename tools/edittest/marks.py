# SPDX-License-Identifier: MIT
"""Read a batch of BloodScore MusicXML exports in both readers."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from mix import render

CASES = Path(__file__).with_name("regress")


def sources(root):
    # Exercise every position under a held note that coincides with an
    # attack on the other voice, and offsets with no attack at all.
    held = (CASES / "held-figure.mscx").read_text()
    for eighth in range(1, 7):
        path = root / f"held-{eighth}.mscx"
        path.write_text(held.replace("-1/2", f"-{8 - eighth}/8"))
        yield path
    # The first figure crosses the bar line by one eighth. Vary the
    # silence after its end, keeping the final figure at half a bar.
    late = (CASES / "late-figures.mscx").read_text()
    for eighth in (1, 2, 3):
        path = root / f"late-{eighth}.mscx"
        head, tail = late.split("<location>", 1)
        tail = tail.replace("-7/8", f"-{8 - eighth}/8").replace("3/8", f"{4 - eighth}/8")
        path.write_text(head + "<location>" + tail)
        yield path
    # Only the other voice attacks where the extension should stop.
    yield CASES / "cross-bar-figure.mscx"
    yield CASES / "late-clefs.mscx"


def run(root):
    inputs = list(sources(root))
    exported = [root / f"{p.stem}.musicxml" for p in inputs]
    reopened = [root / f"{p.stem}-studio.mscx" for p in inputs]
    render(os.environ["BSCORE"], zip(inputs, exported), root)
    render(os.environ["MSCORE"], zip(exported, reopened), root)
    # Compare the same source against both results, even when one fails.
    status = 0
    for name, results in (("BloodScore", exported), ("Studio", reopened)):
        print(f"Reading exports in {name}", flush=True)
        pairs = [path for pair in zip(inputs, results) for path in pair]
        code = subprocess.run([os.environ["EDITTEST_DRIVER"], "--check-marks", *pairs], timeout=120).returncode
        status = max(status, code if code >= 0 else 1)
    return status


if __name__ == "__main__":
    try:
        with tempfile.TemporaryDirectory(prefix="edittest-marks-") as tmp:
            sys.exit(run(Path(tmp)))
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        sys.exit(f"FAIL marks: {error}")
