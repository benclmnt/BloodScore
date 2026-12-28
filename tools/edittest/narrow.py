# SPDX-License-Identifier: MIT
"""Report Studio counts and indices narrowed to 8 or 16 bits."""
from pathlib import Path
import re
import sys


ROOT = Path(__file__).resolve().parents[2] / "app/studio"
# These limits come from the producer, independently of any cast.
BOUNDED = {
    ("playback.blood", "plan.lanes"): "254 music lanes and two clicks",
    ("playback.blood", "b.plan.lanes"): "the same 256 lanes, indexed from zero",
    ("linux/portal.blood", "text"): "fixed D-Bus signatures in WireData.sig",
}
LENGTH = re.compile(r"\b([A-Za-z_]\w*(?:\.\w+)*)\.len\(\)")
CAST = re.compile(r"\.to_u(?:8|16)\(\)")
INDEX = re.compile(r"\bfor (\w+) in \d+\.\.=?(?:[\w.]+)\.len\(\)")
BIND = re.compile(r"\blet (\w+)(?:: \w+)? = (.+)")


def findings(path, source):
    # A guard that returns early at the limit can itself drop a choice.
    # Follow named offsets as well as casts directly on lengths.
    names = {}
    for number, line in enumerate(source.splitlines(), 1):
        code = line.split("//", 1)[0]
        if re.match(r"^(?:(?:pub|priv) )?fn ", code):
            names.clear()
        match = INDEX.search(code) or BIND.search(code)
        if match:
            var = match[1]
            names.pop(var, None)
            expression = match[0] if match.re is INDEX else match[2]
            for collection in LENGTH.findall(expression):
                if not collection.split(".")[-1].isupper():
                    names[var] = collection
        for cast in CAST.finditer(code):
            prefix = code[:cast.start()]
            value = re.search(r"(\w+)$", prefix)
            if value:
                collection = names.get(value[1])
            elif prefix.endswith(")"):
                lengths = LENGTH.findall(prefix)
                if not lengths or re.search(r"std.num.(?:min|clamp)\(", prefix):
                    continue
                collection = lengths[-1]
            else:
                continue
            if not collection or collection.split(".")[-1].isupper() or (path, collection) in BOUNDED:
                continue
            yield f"{path}:{number}: check narrowing of {collection} in {code.strip()}"


def main():
    problems = []
    for file in sorted(ROOT.rglob("*.blood")):
        if file.stem.endswith("_tests"):
            continue
        problems.extend(findings(file.relative_to(ROOT).as_posix(), file.read_text()))
    for problem in problems:
        print(problem)
    return int(bool(problems))


if __name__ == "__main__":
    sys.exit(main())
