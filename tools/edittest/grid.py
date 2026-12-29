# SPDX-License-Identifier: MIT
"""Record actual inventory changes by command, element kind and staff relationship."""
from collections import defaultdict
from pathlib import Path
import itertools

PLACES = ("score", "linked-standard", "linked-tab", "part")


def plans():
    for voice in range(2, 5):
        yield f"each-note-action 1 voice-{voice}"
    for scope in ("instrument", "staff"):
        yield f"select-all-action voice-assignment-all-in-{scope}"
    for voice in range(1, 5):
        # First put a note into voice 2 so moving to voice 1 does real work.
        setup = "range-action 1 1 0 0 voice-x12|" if voice == 1 else ""
        yield setup + f"range-action 1 1 0 0 voice-{voice}"
    for a, b in itertools.combinations(range(1, 5), 2):
        setup = f"range-action 1 1 0 0 voice-x1{a}|" if a != 1 else ""
        yield setup + f"range-action 1 1 0 0 voice-x{a}{b}"
    for direction in ("up", "down"):
        for suffix in ("", "-octave", "-diatonic", "-diatonic-alterations"):
            yield f"range-action 1 1 0 0 pitch-{direction}{suffix}"
        yield f"range-action 1 1 0 0 transpose-{direction}"
    for action in ("pitch-spell", "pitch-spell-sharps", "pitch-spell-flats", "enh-current", "enh-both",
                   "string-above", "string-below", "reset-groupings", "action://notation/delete", "time-delete"):
        yield "range-action 1 1 0 0 " + action
    yield "each-note-action 1 action://notation/delete"
    yield "delete-measures-last 1"
    yield "select-all-action del-empty-measures"
    yield "copy-paste 1 1 2"
    # As with copy-paste, select every source staff. A staff-local
    # mark on an unselected linked staff is outside the clipboard.
    yield "range-action 1 1 0 - repeat-sel"


class Grid:
    def __init__(self):
        self.kinds = set()
        self.hits = defaultdict(set)

    def include_fixed_actions(self):
        # Keep commands with zero attempts visible in a short fuzz run.
        for script in plans():
            for step in script.split("|"):
                words = step.split()
                self.hits[words[-1] if words[0].endswith("-action") else words[0]]

    def read(self, line):
        if line.startswith("KINDS "):
            self.kinds.update(line.split()[1:])
        elif line.startswith("COVER "):
            _, command, *places = line.split()
            cells = self.hits[command]
            for place in places:
                index, kind = place.split("/", 1)
                cells.add((kind, PLACES[int(index)]))
                self.kinds.add(kind)
        else:
            return False
        return True

    def report(self, path):
        if not self.kinds or not self.hits:
            return
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        total = len(self.kinds) * len(PLACES) * len(self.hits)
        covered = sum(map(len, self.hits.values()))
        actions = sorted(self.hits)
        with path.open("w") as f:
            print("kind", "location", *actions, sep="\t", file=f)
            for kind in sorted(self.kinds):
                for place in PLACES:
                    print(kind, place, *(int((kind, place) in self.hits[a]) for a in actions), sep="\t", file=f)
        print(f"COVERAGE {covered}/{total} changed, {total - covered} empty, {path}")
        # Factor the complement: most kinds are entirely absent on a
        # given staff. Print their names only once per location.
        for place in PLACES:
            missing = defaultdict(list)
            for kind in sorted(self.kinds):
                empty = tuple(a for a in actions if (kind, place) not in self.hits[a])
                if empty:
                    missing[empty].append(kind)
            for commands, kinds in missing.items():
                label = "all" if len(commands) == len(actions) else ",".join(commands)
                print("EMPTY", place, ",".join(kinds), label)
