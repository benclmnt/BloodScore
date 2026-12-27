# SPDX-License-Identifier: MIT
"""Exercise real CLI destinations in disposable copies of a project with four parts."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import zipfile


def tree(root):
    """Compare every entry, including empty folders, dangling links and unexpected backups."""
    result = {}
    for p in root.rglob("*"):
        if p.is_symlink():
            entry = ("link", os.readlink(p))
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


def exercise(binary, source, root, case):
    # No operand or link in the command may refer to the reference tree.
    song = root / "Song.mscz"
    shutil.copyfile(source, song)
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
    source = Path(os.environ["REFERENCE"]) / "src/src/engraving/tests/parts_data/input-from-parts.mscz"
    status = 0
    for case in ("metadata", "tracks", "link", "destination", "sibling", "accents", "repack"):
        with TemporaryDirectory(prefix="edittest-") as tmp:
            try:
                skipped = exercise(binary, source, Path(tmp).resolve(), case)
                print(f"SKIP {case} {skipped}" if skipped else f"PASS {case}")
            except (OSError, ValueError, zipfile.BadZipFile, subprocess.TimeoutExpired) as error:
                print(f"FAIL {case} {error}")
                status = 1
    return status


if __name__ == "__main__":
    sys.exit(main())
