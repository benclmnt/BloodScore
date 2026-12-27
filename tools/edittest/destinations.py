# SPDX-License-Identifier: MIT
"""Exercise real CLI destinations in disposable copies of scores and projects."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import xml.etree.ElementTree as ET
import zipfile


def tree(root):
    """Compare every entry, including empty folders, dangling links and unexpected backups."""
    result = {}
    for p in root.rglob("*"):
        if p.is_symlink():
            entry = ("link", p.lstat().st_ino, os.readlink(p))
        elif p.is_dir():
            entry = ("dir",)
        else:
            entry = ("file", p.stat().st_ino, p.read_bytes())
        result[p.relative_to(root)] = entry
    return result


# Failure.NotSupported and Failure.OutFileOpen as process exit statuses.
PARTS_REFUSED = 4
OUTPUT_REFUSED = 1330 % 256


def check(binary, cwd, args, expected, protected):
    before = tree(protected)
    result = subprocess.run([binary, *args], cwd=cwd, capture_output=True, timeout=30)
    after = tree(protected)
    changed = [str(k) for k in sorted(before.keys() | after.keys()) if before.get(k) != after.get(k)]
    if changed or result.returncode != expected:
        raise ValueError(f"exit {result.returncode}, expected {expected}, changed {changed}, "
                         + result.stderr.decode(errors="replace")[:250])


REGION = '{"start":{"staff":1,"measure":1},"end":{"staff":1,"measure":1}}'
CUTS = {"page": ["--page", "1"], "region": ["--region", REGION]}


def cut(binary, root, args):
    # First prove that these arguments really select only the first of two pages.
    folder = root / "original"
    folder.mkdir()
    song = folder / "Song.mscx"
    shutil.copyfile(Path(__file__).with_name("regress") / "key-at-meter.mscx", song)
    copy = root / "first.mscx"
    check(binary, root, [*args, "-o", copy, song], 0, folder)
    bars = ET.parse(copy).findall("./Score/Staff/Measure")
    if len(bars) != 1 or bars[0].findtext(".//pitch") != "64":
        raise ValueError("expected just the first bar at the independent destination")
    link = root / "cut.mscx"
    link.symlink_to(song.relative_to(root))
    check(binary, root, [*args, "-o", link, song], OUTPUT_REFUSED, root)


def music(score):
    """Pitches and tie ends on each note, grouped by staff and measure."""
    if score is None or not score.findall("Staff"):
        raise ValueError("missing score or staff")

    def notes(bar):
        return [(n.findtext("pitch"), len(n.findall("Spanner[@type='Tie']"))) for n in bar.findall(".//Note")]

    return [[notes(bar) for bar in staff.findall("Measure")] for staff in score.findall("Staff")]


def inline_parts(binary, source, root, case):
    folder = root / "original"
    folder.mkdir()
    song = folder / source.name
    shutil.copyfile(source, song)
    if case == "archive":
        copy = root / "with-parts.mscz"
        check(binary, root, ["-o", copy, song], 0, folder)
        original, = ET.parse(song).findall("./Score")
        flute, = original.findall("Score")
        with zipfile.ZipFile(copy) as archive:
            master, = [p for p in archive.namelist() if "/" not in p and p.endswith(".mscx")]
            part, = [p for p in archive.namelist() if p.startswith("Excerpts/") and p.endswith(".mscx")]
            for score, name in [(original, master), (flute, part)]:
                saved = ET.fromstring(archive.read(name)).find("Score")
                if music(saved) != music(score):
                    raise ValueError(f"notes or ties changed in {name}")
        return
    flags = ["-t"] if case == "in-place-test" else []
    check(binary, root, [*flags, "-o", song, song], OUTPUT_REFUSED if flags else PARTS_REFUSED, root)


def exercise(binary, fixtures, root, case):
    # No operand or link in the command may refer to the reference tree.
    if case in ("in-place", "in-place-test", "archive"):
        return inline_parts(binary, fixtures / "linked-ties-parts.mscx", root, case)
    name = case.removesuffix("-test")
    if name in CUTS:
        return cut(binary, root, CUTS[name] if name == case else ["-t", *CUTS[name]])
    song = root / "Song.mscz"
    shutil.copyfile(fixtures / "input-from-parts.mscz", song)
    if case == "metadata":
        return check(binary, root, ["--score-meta", "-o", song, song], OUTPUT_REFUSED, root)
    if case == "tracks":
        report = root / "report.json"
        report.symlink_to(song.name)
        return check(binary, root, ["--tracks-diff", report, "-o", "Song.mid", song], OUTPUT_REFUSED, root)

    folder = root / "project"
    with zipfile.ZipFile(song) as archive:
        archive.extractall(folder)
    main, = folder.glob("*.mscx")
    script = root / "add.edit"
    script.write_text("a type-action 0 0 1 1/4 72\n")
    edit = ["--edit-script", script]
    if case == "link":
        link = root / "link.mscx"
        link.symlink_to(main.relative_to(root))
        return check(binary, root, [*edit, "-o", link, link], PARTS_REFUSED, root)
    if case == "destination":
        return check(binary, root, [*edit, "-o", main, song], OUTPUT_REFUSED, root)

    renamed = main.rename(folder / "Étude.mscx")
    if case == "sibling":
        return check(binary, folder, ["-o", "./B.mscx", "./" + renamed.name], OUTPUT_REFUSED, root)
    if case == "accents":
        other = "./E\u0301tude.mscx"
        if not (folder / other).exists() or not renamed.samefile(folder / other):
            return "distinct names on this filesystem"
        return check(binary, folder, [*edit, "-o", other, other], PARTS_REFUSED, root)

    # A refusal must not be the only way to pass. A bare input name
    # with a stale manifest must still repack all four excerpts.
    copy = root / "copy.mscz"
    check(binary, folder, ["-o", copy, renamed.name], 0, folder)
    with zipfile.ZipFile(copy) as archive:
        parts = [p for p in archive.namelist() if p.startswith("Excerpts/") and p.endswith(".mscx")]
        if len(parts) != 4:
            raise ValueError(f"repacked {len(parts)} of 4 excerpts")


def main():
    binary = Path(os.environ["BSCORE"]).resolve()
    fixtures = Path(os.environ["REFERENCE"]) / "src/src/engraving/tests/parts_data"
    status = 0
    cuts = [name + suffix for name in CUTS for suffix in ("", "-test")]
    for case in ("metadata", "tracks", "link", "destination", "sibling", "accents", "repack",
                 "in-place", "in-place-test", "archive", *cuts):
        with TemporaryDirectory(prefix="edittest-") as tmp:
            try:
                skipped = exercise(binary, fixtures, Path(tmp).resolve(), case)
                print(f"SKIP {case} {skipped}" if skipped else f"PASS {case}")
            except (OSError, ValueError, ET.ParseError, zipfile.BadZipFile, subprocess.TimeoutExpired) as error:
                print(f"FAIL {case} {error}")
                status = 1
    return status


if __name__ == "__main__":
    sys.exit(main())
