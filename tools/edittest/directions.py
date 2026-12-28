# SPDX-License-Identifier: MIT
"""Check score text and diff against repeated printed tempo directions."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile


def source(beat, visibility):
    tempo = "<Tempo><tempo>1.5</tempo><text>Andante</text></Tempo>"
    note = "<Chord><durationType>quarter</durationType><Note><pitch>60</pitch><tpc>14</tpc></Note></Chord>"
    repeated = {"printed": tempo, "hidden": tempo.replace("<Tempo>", "<Tempo><visible>0</visible>"),
                "absent": ""}[visibility]
    second = note * (beat - 1) + repeated + note * (5 - beat)
    return f"""<museScore version="4.70"><Score>
      <Part><Staff/><trackName>Flute</trackName><Instrument id="flute"/></Part>
      <Staff id="1"><Measure><voice>{tempo}{note * 4}</voice></Measure>
      <Measure><voice>{second}</voice></Measure></Staff></Score></museScore>"""


def cli(*args, expected=0):
    result = subprocess.run([os.environ["BSCORE"], *args], text=True, capture_output=True, timeout=30)
    if result.returncode != expected:
        raise ValueError(f"{args[0]} exit {result.returncode}, expected {expected}: {result.stderr[:180]}")
    return result.stdout


def tempo_rows(text):
    return [row for row in text.splitlines() if row.startswith("tempo ")]


def check(root, beat, visibility):
    source_path = root / f"{visibility}.mscx"
    absent = root / "absent.mscx"
    for path in (source_path, absent):
        path.write_text(source(beat, path.stem))
    line = "tempo 90" + (" hidden" if visibility == "hidden" else "")
    if beat != 1:
        line += f" beat {beat}"
    text = cli("--text", source_path)
    expected = ["tempo 90", line]
    problems = []
    if tempo_rows(text) != expected:
        problems.append(f"--text expected {expected}, found {tempo_rows(text)}")
    try:
        delta = cli("--diff", source_path, absent, expected=1)
        if delta.splitlines() != [f"- bar 2: {line}"]:
            problems.append(f"wrong deletion: {delta!r}")
    except ValueError as error:
        problems.append(str(error))
    draft = root / "copy.bstext"
    draft.write_text(text)
    saved = root / "copy.mscz"
    cli("-o", saved, draft)
    again = tempo_rows(cli("--text", saved))
    if again != expected:
        problems.append(f"reopened tempo rows {again}")
    if problems:
        raise ValueError(", ".join(problems))


def main():
    status = 0
    for beat in range(1, 5):
        for visibility in ("printed", "hidden"):
            label = f"{visibility} repeated tempo at bar 2 beat {beat}"
            with tempfile.TemporaryDirectory(prefix="edittest-tempo-") as tmp:
                try:
                    check(Path(tmp), beat, visibility)
                    print("PASS", label)
                except (OSError, ValueError, subprocess.TimeoutExpired) as error:
                    print("FAIL", label, error)
                    status = 1
    return status


if __name__ == "__main__":
    sys.exit(main())
