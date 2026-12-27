# SPDX-License-Identifier: MIT
"""Classify only verified reproducers. The default destination is stdout."""
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import os
import re
import shlex
import shutil
import tempfile


@dataclass(frozen=True)
class Finding:
    owner: int
    category: str
    key: str
    detail: str
    command: str

    def marker(self):
        identity = f"{self.category}\n{self.key}".encode()
        return f"<!-- edittest-{sha256(identity).hexdigest()[:20]} -->"

    def line(self):
        if self.category == "layout":
            return f"- [ ] (edittest, layout) {self.detail}. `{self.command}` {self.marker()}"
        return f"- [ ] (edittest) ({self.category}) {self.detail}. `{self.command}` {self.marker()}"

    def archive(self):
        # Reusing a seed with another corpus can overwrite the numbered
        # case directory. A filed command must still use the old pair.
        args = shlex.split(self.command)
        n = 1 if self.category == "layout" else 2
        files = [Path(p) for p in args[-n:]]
        script = files[0]
        folder = script.parent.parent / "filed"
        folder.mkdir(exist_ok=True)
        case = Path(tempfile.mkdtemp(prefix=script.parent.name + "-", dir=folder))
        for source in files:
            shutil.copyfile(source, case / source.name)
        command = shlex.join([*args[:-n], *(str(case / p.name) for p in files)])
        return Finding(self.owner, self.category, self.key, self.detail, command)


def edit_finding(folder):
    lines = (folder / "report.txt").read_text().splitlines()
    key, detail = lines[:2]
    if lines[-2] != "verified true":
        return None
    # Byte differences can be layout, and a declined edit may be correct.
    # Leave both in the batch report for inspection.
    if detail.startswith(("save-load-save", "selection refused", "missing contract", "source MIDI")):
        return None
    if not re.search(r"\b(lost|added|invalid measure|bytes|changed score|display-only)\b|^(edit|reopen) rest score |^selection (MIDI|key|meter|duration|bar|staff count)", detail):
        return None
    action = key.split()[0]
    owner = 2 if detail.startswith(("reopen ", "selection ")) else 8
    if action in ("proof-word", "proof-correction"):
        owner = 13
    if action == "proof-drums" and detail.startswith("import "):
        owner = 7
    # Reports use checkout-relative paths. Other checkouts need to be
    # able to replay the exact reduced pair from the producing tree.
    score = folder / Path(shlex.split(lines[-1])[-1]).name
    script = folder / "repro.edit"
    if not score.is_file() or not script.is_file():
        return None
    command = "blood run edittest.main -- --replay " + shlex.join([str(script), str(score)])
    return Finding(owner, "DATA LOSS", key, f"{action} — {detail}" if not detail.startswith(action + " ") else detail, command)


class Reports:
    def __init__(self, path=None):
        self.path = path
        self.seen = set()

    def add(self, finding):
        if not finding or finding.marker() in self.seen:
            return
        self.seen.add(finding.marker())
        if self.path is None:
            print(f"REPORT W{finding.owner} {finding.line()}", flush=True)
            return
        path = self.path.resolve(strict=True)
        with path.open("rb") as f:
            original = f.read()
        text = original.decode()
        if finding.marker() in text:
            return
        matches = list(re.finditer(rf"^## W{finding.owner} .*\n", text, re.M))
        if len(matches) != 1:
            raise ValueError(f"expected one section for W{finding.owner}")
        i = matches[0].end()
        if finding.category == "layout":
            # Leave higher-priority issues and their continuation lines together.
            end = re.search(r"^## ", text[i:], re.M)
            i = i + end.start() if end else len(text)
        new = text[:i] + "\n" + finding.archive().line() + "\n" + text[i:]
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
            tmp = Path(f.name)
            f.write(new.encode())
        try:
            tmp.chmod(path.stat().st_mode)
            if path.read_bytes() != original:
                raise RuntimeError(f"{path} changed while preparing a finding")
            os.replace(tmp, path)
        finally:
            tmp.unlink(missing_ok=True)
        print(f"FILED W{finding.owner} {finding.key}", flush=True)
