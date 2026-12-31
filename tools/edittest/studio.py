# SPDX-License-Identifier: MIT
"""Build the desktop entry point and audit three edited scores in one dry session."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
STUDIO = ROOT / "app/studio/studio"
CASES = {
    "hidden-header-2": "cmd-click/544/360,rehearsalmark-text,beam-join,haul/21/88/16",
    "ornament-5": "chord-f,sticking-text,text-b,type/ü",
    "slurs-20": "next-element,voice-3,tempo,haul/10/52/-31,staff/0/0",
}


def run(scores, home):
    steps = []
    for i, actions in enumerate(CASES.values()):
        steps.extend([f"tab/{i}", "audit-start", actions, *(["action://notation/cancel"] * 3),
                      "audit", f"written/{i}.mscx"])
    paths = [scores / f"{name}.mscz" for name in CASES]
    result = subprocess.run([STUDIO, "--dry", "--do", ",".join(steps), *paths],
                            cwd=home, env=dict(os.environ, HOME=str(home)),
                            timeout=120, capture_output=True, text=True)
    if result.returncode:
        raise ValueError(f"exit {result.returncode}: {result.stderr[:500]}")
    faults = [line for line in result.stderr.splitlines() if line.startswith(("audit:", "no such step now:"))]
    if faults:
        raise ValueError("\n".join(faults))
    # Missing tabs or ineffective steps must not count as a clean audit.
    rehearsal, sticking, slurs = [ET.parse(home / f"{i}.mscx") for i in range(len(CASES))]
    if rehearsal.find(".//RehearsalMark") is None:
        raise ValueError("missing rehearsal mark")
    if not any("ü" in "".join(item.itertext()) for item in sticking.findall(".//Sticking")):
        raise ValueError("missing sticking")
    if len(slurs.findall("./Score/Staff")) < 2 or slurs.find(".//SlurSegment") is None:
        raise ValueError("missing linked staff or slur segment")


def main():
    subprocess.run(["blood", "build", "--frozen", "studio.main", "--dev", "-o", STUDIO], cwd=ROOT, check=True)
    with tempfile.TemporaryDirectory(prefix="edittest-studio-") as tmp:
        run(Path(os.environ["REFERENCE"]).resolve() / "src/vtest/scores", Path(tmp))
    print("PASS Studio save audits", *CASES)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, ET.ParseError, subprocess.SubprocessError) as error:
        sys.exit(f"FAIL Studio save audit: {error}")
