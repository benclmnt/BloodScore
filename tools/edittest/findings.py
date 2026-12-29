# SPDX-License-Identifier: MIT
"""Classify only verified reproducers. The default destination is stdout."""
from __future__ import annotations
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import os
import re
import shlex
import shutil
import subprocess
import tempfile
import zipfile


@dataclass(frozen=True)
class Finding:
    owner: int
    category: str
    key: str
    detail: str
    source: str
    score: Path
    script: Path | None = None

    def fingerprint(self):
        # The driver key contains the failing action and check, without
        # incidental bar numbers. Hash the reduced score, never its seed
        # directory. Repacking an MSCZ can change its ZIP timestamps.
        digest = sha256(f"{self.category}\n{self.key}\n".encode())
        if self.score.suffix == ".mscz" and zipfile.is_zipfile(self.score):
            with zipfile.ZipFile(self.score) as archive:
                for info in sorted(archive.infolist(), key=lambda i: i.filename):
                    digest.update(info.filename.encode() + b"\0")
                    digest.update(info.file_size.to_bytes(8, "big"))
                    with archive.open(info) as stream:
                        for block in iter(lambda: stream.read(65536), b""):
                            digest.update(block)
        else:
            with self.score.open("rb") as stream:
                for block in iter(lambda: stream.read(65536), b""):
                    digest.update(block)
        return "edittest-" + digest.hexdigest()[:24]

    def kind(self):
        # Describe the effect independently of the triggering command.
        # Only the fingerprint belongs in archive paths and replay IDs.
        if self.category == "layout":
            kind = "layout-" + self.key.split()[0]
        elif self.category == "CRASH":
            kind = "edit-timeout" if "timeout" in self.key else "edit-crash"
        else:
            check = self.detail.removeprefix(self.key.split()[0] + " ").removeprefix("— ")
            stage = next((s for s in ("linked", "reopen", "selection", "import")
                          if s in check.split()[:2]), "edit")
            effect = re.search(r"\b(lost|added|changed score) ([A-Za-z][A-Za-z-]*)", check)
            if effect:
                kind = f"{stage}-{effect[2]}-{effect[1].split()[0]}"
            else:
                kind = stage + "-" + check.removeprefix(stage + " ").split()[0]
        slug = re.sub(r"[^a-z0-9]+", "-", kind.lower())[:60].rstrip("-")
        return slug

    def replay(self, folder):
        score = str(folder / self.score.name)
        if self.script is None:
            return shlex.join(["tools/edittest.sh", "--layout-replay", score])
        return shlex.join(["blood", "run", "edittest.main", "--", "--replay",
                           str(folder / self.script.name), score])

    def archive(self, key):
        # Numbered case directories get reused. Keep the exact reduced
        # artifacts, even when the issue helper declines a submission.
        folder = self.score.parent.parent / "filed"
        folder.mkdir(exist_ok=True)
        case = Path(tempfile.mkdtemp(prefix=key + "-", dir=folder))
        shutil.copyfile(self.score, case / self.score.name)
        if self.script is not None:
            shutil.copyfile(self.script, case / self.script.name)
        return case

    def regression_key(self):
        # Different scripts can trigger the same check on the same score.
        script = sha256(self.script.read_bytes()).hexdigest()[:16]
        return f"{self.fingerprint()}-{script}"

    def keep(self, root):
        root.mkdir(parents=True, exist_ok=True)
        target = root / self.regression_key()
        if not target.exists():
            # A stopped run must never leave a half-written regression.
            with tempfile.TemporaryDirectory(dir=root) as scratch:
                case = Path(scratch) / "case"
                case.mkdir()
                shutil.copyfile(self.score, case / self.score.name)
                shutil.copyfile(self.script, case / self.script.name)
                report = (self.score.parent / "report.txt").read_text().splitlines()
                report[-1] = self.replay(target)
                (case / "report.txt").write_text("\n".join(report) + "\n")
                case.rename(target)
        checked_regression(target)
        print(f"REGRESSION {target.name} {self.replay(target)}", flush=True)

    def issue(self, case):
        data_loss = self.category == "DATA LOSS"
        labels, expected = {
            "DATA LOSS": ("edittest,data-loss,P0", "The edit and save should preserve all unaffected score content."),
            "CRASH": ("edittest,crash,P0", "The edit should finish or be refused without crashing or hanging."),
            "layout": ("edittest,bug", "The drawing should match MuseScore Studio 4.7.8."),
        }[self.category]
        title = f"{self.detail} on {self.source}"[:180]
        files, steps, result = (("Files", "Steps", "Differences observed") if data_loss else
                                ("Score", "Steps to reproduce", "Expected vs actual"))
        body = [f"**{files}**", f"Source score `{self.source}`. Use the reduced file `{self.score.name}`.",
                f"**{steps}**"]
        if self.script is not None:
            script = (case / self.script.name).read_text().removesuffix("\n")
            body.append(f"Save the following as `{self.script.name}`.\n\n```text\n{script}\n```")
        body.extend(["Run from the checkout root with the reduced files in that directory.",
                     f"```sh\n{self.replay(Path('.'))}\n```", f"**{result}**",
                     expected, f"The failing check was `{self.key}`.\n\n{self.detail}"])
        return title, labels, "\n\n".join(body) + "\n"


def edit_finding(folder, *, local=False):
    lines = (folder / "report.txt").read_text().splitlines()
    key, detail = lines[:2]
    if lines[-2] != "verified true":
        return None
    # Byte differences can be layout, and a declined edit may be correct.
    # Keep verified replays locally even when a check (such as a tie
    # pitch mismatch) isn't classified for public issue filing.
    category = "DATA LOSS"
    if detail.startswith(("save-load-save", "selection refused", "missing contract", "source MIDI")) or not re.search(
            r"\b(lost|added|invalid measure|bytes|changed score|display-only)\b|^(edit|reopen) rest score |^selection (MIDI|key|meter|duration|bar|staff count)", detail):
        if not local:
            return None
        category = "REPLAY"
    action = key.split()[0]
    owner = 2 if detail.startswith(("reopen ", "selection ")) else 8
    if action in ("proof-word", "proof-correction"):
        owner = 13
    if action == "proof-drums" and detail.startswith("import "):
        owner = 7
    source = Path(lines[2].removeprefix("source ")).name
    score = folder / Path(shlex.split(lines[-1])[-1]).name
    script = folder / "repro.edit"
    if not score.is_file() or not script.is_file():
        return None
    message = detail if detail.startswith(action + " ") else f"{action} — {detail}"
    return Finding(owner, category, key, message, source, score, script)


def checked_regression(folder):
    item = edit_finding(folder, local=True)
    if not item or item.regression_key() != folder.name:
        raise ValueError(f"Incomplete or changed edit regression: {folder}")
    return item


class Reports:
    def __init__(self, file=False, regressions=None):
        self.file = file
        self.regressions = regressions
        self.seen = set()

    def add(self, finding):
        if not finding:
            return
        if self.regressions and finding.category in ("DATA LOSS", "REPLAY"):
            finding.keep(self.regressions)
        if finding.category == "REPLAY":
            return
        fingerprint = finding.fingerprint()
        key = f"kind:{finding.kind()}/{fingerprint}"
        if key in self.seen:
            return
        print(f"REPORT {finding.category} {key} {finding.detail} {finding.replay(finding.score.parent)}", flush=True)
        if self.file:
            case = finding.archive(fingerprint)
            title, labels, body = finding.issue(case)
            path = case / "issue.md"
            path.write_text(body)
            print(f"ARCHIVE {case}", flush=True)
            subprocess.run([os.environ.get("EDITTEST_ISSUE", "issue.sh"),
                            "--section", f"W{finding.owner}", "--title", title, "--labels", labels,
                            "--key", key, "--body-file", str(path)], check=True)
        self.seen.add(key)
