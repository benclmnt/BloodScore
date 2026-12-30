# SPDX-License-Identifier: MIT
"""Compare printed marks with the music they belong to before and after native save."""
from dataclasses import dataclass
from itertools import pairwise, product
import math
import os
from pathlib import Path
import sys
import tempfile
import xml.etree.ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ink import Ink, contours, pages
from mix import render


@dataclass(frozen=True)
class Case:
    group: str
    args: tuple
    xml: str

    @property
    def name(self):
        return "-".join(map(str, (self.group, *self.args)))


def tags(**fields):
    return "".join(f"<{k}>{v}</{k}>" for k, v in fields.items())


def note(duration="whole", extra="", pitch=65, tpc=13):
    return f"<Chord><durationType>{duration}</durationType>{extra}<Note>{tags(pitch=pitch, tpc=tpc)}</Note></Chord>"


def score(parts, bars, breaks=(), **style):
    xml = f'<museScore version="4.70"><Score><Style>{tags(**style)}</Style>{parts}'
    for i, staff in enumerate(bars, 1):
        xml += f'<Staff id="{i}">'
        for j, voice in enumerate(staff, 1):
            br = "<LayoutBreak><subtype>line</subtype></LayoutBreak>" if i == 1 and j in breaks else ""
            xml += f"<Measure>{br}<voice>{voice}</voice></Measure>"
        xml += "</Staff>"
    return xml + "</Score></museScore>"


def single(*bars, **style):
    return score("<Part><Staff/></Part>", [bars], **style)


def items(page, kind):
    nodes = [e for e in page.iter() if e.get("class") == kind]
    if kind != "Bracket" and any("transform" in e.attrib for e in nodes):
        raise ValueError(f"expected page coordinates for {kind}")
    return nodes


REDS = (32, 64, 96, 128)
HIDDEN = tags(isStaffVisible=0)
CUT = tags(cutaway=1)
AUTO = tags(hideWhenEmpty="on")
EMPTY = tags(Rest=tags(durationType="measure", duration="4/4"))


def part(*staves, name="", short="", pos=0, brace=False):
    attr = f' pos="{pos}"' if pos else ""
    names = f"<longName{attr}>{name}</longName><shortName{attr}>{short}</shortName>"
    bracket = f'<bracket type="1" span="{len(staves)}" col="0"/>' if brace else ""
    group = "".join(tags(Staff=(bracket if i == 0 else "") + staff) for i, staff in enumerate(staves))
    return tags(Part=group + tags(Instrument=names))


def systems():
    show = [note()] * 3
    quiet = [EMPTY] * 3
    margins = dict(enableIndentationOnFirstSystem=0, hideInstrumentNameIfOneInstrument=0)
    for i, short in enumerate(("Ob.", "Ob. has a really long short name")):
        parts = part("", name="Flute", short="Fl.") + part("", name="Oboe", short=short)
        yield Case("hidden", (i,), score(parts, [show, quiet], (1, 2), hideEmptyStaves=1,
                                   dontHideStavesInFirstSystem=0, **margins))
    for hide, margin in product(range(2), (0, .59)):
        organ = part(HIDDEN*hide, "", "", name="Pipe Organ", short="Org.")
        yield Case("width", (hide, margin), score(organ, [show[:2]]*3, (1,), pageOddLeftMargin=margin, **margins))
    for pos, hide in product((0, 2, 3), range(2)):
        organ = part("", HIDDEN*hide, "", name="Pipe Organ", short="Org.", pos=pos)
        yield Case("organ", (pos, hide), score(part("", "") + organ, [show[:2]]*5, (1,), **margins))
    for align, margin in product(range(2), (0, .03, .59)):
        yield Case("page", (align, margin), score(part("", "", brace=True), [show]*2, (1, 2),
                                              alignSystemToMargin=align, pageOddLeftMargin=margin))
    for i, auto in product(range(3), range(2)):
        staff = [""]*3
        staff[i] = '<StaffType group="pitched"><small>1</small></StaffType>' + CUT + AUTO*auto
        bars = [show*2]*3
        bars[i] = [EMPTY]*2 + [note()]*2 + [EMPTY]*2
        yield Case("brace", (i, auto), score(part(*staff, brace=True), bars, (2, 4), dontHideStavesInFirstSystem=0))
    for side, count, mode in product(("top", "bottom"), range(4), ("system", "all", "alternate")):
        staff = [CUT]*count + [""]*(4-count)
        bars = [quiet]*4
        if mode != "system" and count:
            bars[0] = [EMPTY, note(), EMPTY]
        if side == "bottom":
            staff.reverse()
            bars.reverse()
        parts = part(*staff[:2]) + part(*staff[2:])
        yield Case("number", (side, count, mode), score(parts, bars, (1,), measureNumberPlacementMode=int(side == "bottom"),
            showMeasureNumberOne=int(mode != "system"), measureNumberSystem=int(mode == "system"),
            measureNumberInterval=2 if mode == "alternate" else 1))
    for hide, hand, cello, centre in product(("none", "hidden", "auto", "cut"), range(2), range(2), range(2)):
        if hide == "none" and hand:
            continue
        staff = ["", ""]
        staff[hand] = {"none": "", "hidden": HIDDEN, "auto": AUTO, "cut": CUT}[hide]
        parts = part(*staff) + part("")*cello
        yield Case("rest", (hide, hand, cello, centre), score(parts, [[EMPTY]*4]*(2+cello),
            dontHideStavesInFirstSystem=0, createMultiMeasureRests=1, mmRestBetweenStaves=centre))


def cases():
    yield from systems()
    for side, odd, even in product(("above", "below"), (10, 16), (10, 16)):
        voice = ""
        for word in ("Mi", "re", "foo", "gy"):
            # Identify each verse independently of its vertical order and SVG paint order.
            lines = "".join(tags(Lyrics=tags(no=i) + f'<color r="{r}" g="0" b="0" a="255"/>' +
                                 tags(placement=side, text=word)) for i, r in enumerate(REDS))
            voice += note("quarter", lines)
        yield Case("verses", (side, odd, even), single(voice, lyricsOddFontSize=odd, lyricsEvenFontSize=even))

    for i, face in enumerate(("PingFang SC", "蘋方-簡", "Missing family", "Edwin")):
        voice = "".join(note("quarter", tags(Lyrics=tags(text=c))) for c in "山水日月")
        yield Case("han", (i,), single(voice, lyricsOddFontFace=face))

    rest = tags(Rest=tags(durationType="quarter"))
    for first, second, chord, fill in product(("Longsyllableoverthebar", "Short"), ("word", "longerword"), range(2), range(2)):
        harmony = tags(Harmony=tags(harmonyInfo=tags(root=16))) if chord else ""
        left = rest + note("quarter", tags(Lyrics=tags(text=first))) + harmony + note("quarter") + rest
        right = note("quarter", tags(Lyrics=tags(text=second))) + rest*3
        yield Case("bar", (first, second, chord, fill), single(left, right, lastSystemFillLimit=fill))

    for kind, face, italic in product(("StaffText", "Expression"), ("Edwin", "Leland Text"), range(2)):
        text = "<sym>lyricsElision</sym>".join(["", *"abcd", ""])
        mark = tags(**{kind: tags(family=face, italic=italic, text=text)})
        yield Case("elision", (kind, face.split()[0], italic), single(mark + note()))

    for end in ("cing", "king"):
        voice = ""
        for i, word in enumerate(["Test", "ing", "ly", "ric", "hy", "phen", "spa", end]):
            lyric = tags(Lyrics=tags(syllabic=("begin", "end")[i%2], text=word))
            voice += note("eighth", lyric, 71, 19)
        yield Case("dash", (end,), single(voice, note("whole", tags(Lyrics=tags(text="now.")), 71, 19), lastSystemFillLimit=1))

    for face in ("Leland", "Bravura"):
        for mark in ("f", "ff", "fff", "sf", "sff", "sfff", "sffz", "sfffz"):
            yield Case("crossbar", (face, mark), single(tags(Dynamic=tags(subtype=mark)) + note(),
                                                     dynamicsOverrideFont=1, dynamicsFont=face))

    for slur, state in product(range(2), ("none", "attached", "detached", "visible")):
        expr = "" if state == "none" else tags(Expression=tags(visible=int(state == "visible"),
                                               snapToDynamics=int(state != "detached"), text="expression"))
        start = '<Spanner type="Slur"><Slur/><next><location><fractions>1/2</fractions></location></next></Spanner>'
        end = '<Spanner type="Slur"><prev><location><fractions>-1/2</fractions></location></prev></Spanner>'
        voice = tags(Dynamic=tags(subtype="fff")) + expr + note("half", start*slur) + note("half", end*slur, 53)
        yield Case("height", (slur, state), single(voice, lastSystemFillLimit=1))

    for state, setting in (("alone", None), ("fixed", tags(autoplace=0)),
                           ("automatic", ""), ("manual", tags(autoplace=0)),
                           ("hidden", tags(visible=0)), ("away", tags(autoplace=0) + '<offset x="0" y="12"/>')):
        dynamic = "" if setting is None else tags(Dynamic=tags(subtype="ff") + setting)
        marks = dynamic if state == "fixed" else dynamic + tags(Expression=tags(text="dolce"))
        yield Case("dolce", (state,), single(marks + note(pitch=60, tpc=14)))


def draw(root):
    live, back = root / "live", root / "reopen"
    live.mkdir()
    back.mkdir()
    sources = {}
    for case in cases():
        path = root / f"{case.name}.mscx"
        require(path not in sources, f"duplicate case {path.name}")
        path.write_text(case.xml)
        sources[path] = case
    binary = os.environ["BSCORE"]
    render(binary, [(p, live / p.with_suffix(".svg").name) for p in sources] +
           [(p, back / p.with_suffix(".mscz").name) for p in sources], root)
    jobs = [(back / p.with_suffix(".mscz").name, back / p.with_suffix(".svg").name) for p in sources]
    jobs.extend((back / p.with_suffix(".mscz").name, back / p.name) for p in sources if sources[p].group == "han")
    render(binary, jobs, root)
    return sources


def band(ink, low, high):
    """Project only the part of an outline in the hyphen's vertical band."""
    xs = []
    for path in ink.paths:
        for (x, y), (u, v) in pairwise(path):
            if low <= y <= high:
                xs.append(x)
            for level in (low, high):
                if (y > level) != (v > level):
                    xs.append(x+(level-y)*(u-x)/(v-y))
    return min(xs), max(xs)


def crossbars(page):
    dynamic, = items(page, "Dynamic")
    ink = Ink(dynamic)
    _, top, _, bottom = ink.box
    # Both Bravura and Leland put the horizontal stroke at 32% of
    # the forte height. Scan actual filled intervals through that stroke.
    y = top + .32*(bottom-top)
    xs = sorted(x+(y-a)*(u-x)/(b-a) for path in ink.paths
                for (x, a), (u, b) in pairwise(path) if (a > y) != (b > y))
    require(len(xs) % 2 == 0, "open dynamic contour")
    return list(zip(xs[::2], xs[1::2]))


def same_shape(a, b):
    if list(map(len, a.paths)) != list(map(len, b.paths)):
        return False

    # SVG coordinates have six significant digits. Each endpoint can round
    # by half a step, so translations can span one step from each drawing.
    def step(ink, axis):
        extent = max(abs(ink.box[axis]), abs(ink.box[axis+2]))
        return 10 ** (math.floor(math.log10(extent)) - 5) if extent else 0

    for axis in (0, 1):
        shifts = [u[axis]-v[axis] for p, q in zip(a.paths, b.paths) for u, v in zip(p, q)]
        spread = max(shifts)-min(shifts)
        limit = step(a, axis) + step(b, axis)
        if spread > limit and not math.isclose(spread, limit):
            return False
    return True


def require(condition, message):
    if not condition:
        raise ValueError(message)


def bounds(node):
    """Transform the outline itself, including the scale of a system brace."""
    ink = Ink(node)
    transform = node.get("transform")
    if not transform:
        return ink.box
    require(transform.startswith("matrix(") and transform.endswith(")"), transform)
    a, b, c, d, e, f = map(float, transform[7:-1].split(","))
    xs, ys = zip(*((a*x+c*y+e, b*x+d*y+f) for path in ink.paths for x, y in path))
    return min(xs), min(ys), max(xs), max(ys)


def rows(page):
    # A cutaway may shorten a row to just one bar.
    lines = sorted((y, x, u) for node in items(page, "StaffLines")
                   for (x, y), (u, _) in contours(node, stroke=True))
    require(lines and len(lines) % 5 == 0, f"{len(lines)} staff lines")
    return [(x, y, u, lines[i+4][0]) for i, (y, x, u) in enumerate(lines) if i % 5 == 0]


def centre(box):
    return (box[1]+box[3])/2


def check_verses(case, page, drawings):
    lyrics = items(page, "Lyrics")
    rows_by_verse = []
    for red in REDS:
        words = sorted((Ink(e) for e in lyrics if e.get("fill") == f"#{red:02x}0000"), key=lambda l: l.box[0])
        require(len(words) == 4, f"{len(words)} syllables in verse {len(rows_by_verse)+1}")
        rows_by_verse.append(words)
    staff, = rows(page)
    for words in rows_by_verse:
        require(all((w.box[3] < staff[1] if case.args[0] == "above" else w.box[1] > staff[3]) for w in words),
                f"expected all words {case.args[0]} the staff")
    for i, (upper, lower) in enumerate(pairwise(rows_by_verse), 1):
        # The bottom edge of Mi is a baseline witness without descenders.
        require(upper[0].box[3] < lower[0].box[3], f"verses {i} and {i+1} reversed")
        require(not any(a.meets(b) for a in upper for b in lower), f"verses {i} and {i+1} touch")


def check_han(case, page, drawings):
    lyrics = items(page, "Lyrics")
    glyphs = sorted(map(Ink, lyrics), key=lambda l: l.box[0])
    require(len(glyphs) == 4, f"{len(glyphs)} characters")
    for i, a in enumerate(glyphs):
        for j, b in enumerate(glyphs[:i]):
            require(not same_shape(a, b), f"identical outlines for {'山水日月'[j]} and {'山水日月'[i]}")


def check_bar(case, page, drawings):
    lyrics = items(page, "Lyrics")
    require(len(items(page, "Harmony")) == case.args[2], "wrong harmony count")
    left, right = sorted(map(bounds, lyrics))
    gap = right[0]-left[2]
    require(gap > 0, f"syllable gap {gap:.2f}")


def check_dash(case, page, drawings):
    lyrics = items(page, "Lyrics")
    words = sorted(map(Ink, lyrics), key=lambda l: l.box[0])
    dashes = sorted((Ink(e, stroke=True) for e in items(page, "LyricsLineSegment")), key=lambda l: l.box[0])
    require(len(words) == 9 and len(dashes) == 4, "missing word or hyphen")
    a, b = words[6:8]
    x, y, u, v = dashes[-1].box
    full = x-a.box[2], b.box[0]-u
    left, right = x-band(a, y, v)[1], band(b, y, v)[0]-u
    require(min(left, right) > 0 and max(left, right) <= 2*min(left, right),
            f"stroke gaps {left:.2f}, {right:.2f}, whole gaps {full[0]:.2f}, {full[1]:.2f}")


def check_elision(case, page, drawings):
    runs = sorted(map(Ink, items(page, case.args[0])), key=lambda l: l.box[0])
    require(len(runs) == 9, "expected four letters and five signs")
    contacts = []
    for i, letter in enumerate("abcd"):
        left, word, right = runs[2*i:2*i+3]
        if left.meets(word):
            contacts.append(f"before {letter}")
        if right.meets(word):
            contacts.append(f"after {letter}")
    require(not contacts, "contact " + ", ".join(contacts))


def check_height(case, page, drawings):
    slur, state = case.args
    require(len(items(page, "SlurSegment")) == slur, "wrong slur count")
    require(len(items(page, "Expression")) == int(state == "visible"), "wrong expression visibility")
    dynamic, = items(page, "Dynamic")
    plain, = items(drawings["height", slur, "none"], "Dynamic")
    delta = bounds(dynamic)[1]-bounds(plain)[1]
    require(state == "visible" or abs(delta) < .1, f"dynamic moved {delta:.2f}")


def check_dolce(case, page, drawings):
    state, = case.args
    dynamics = items(page, "Dynamic")
    require(len(dynamics) == int(state not in ("hidden", "alone")), "wrong dynamic visibility")
    if state == "fixed":
        return
    word, = items(page, "Expression")
    if dynamics:
        require(not Ink(dynamics[0]).meets(Ink(word)), "ff touches dolce")
    if state == "manual":
        fixed, = items(drawings["dolce", "fixed"], "Dynamic")
        require(bounds(dynamics[0]) == bounds(fixed), "dolce moved the fixed dynamic")
    if state in ("alone", "automatic"):
        return
    control = "automatic" if state == "manual" else "alone"
    reference, = items(drawings["dolce", control], "Expression")
    require(abs(bounds(word)[0] - bounds(reference)[0]) < .1, f"dolce should start as in {control}")


def check_crossbar(case, page, drawings):
    face, mark = case.args
    # A single f is wider here than any stroke of the s or z.
    (left, right), = crossbars(drawings["crossbar", face, "f"])
    width = right-left
    bars = [(x, u) for x, u in crossbars(page) if u-x >= .88*width]
    gaps = [round(c-b, 2) for (_, b), (c, _) in pairwise(bars)]
    require(len(bars) == 1 and bars[0][1]-bars[0][0] >= .8*width*mark.count("f"),
            f"{len(bars)} forte strokes, gaps {gaps}")


def check_brace(case, page, drawings):
    staff = rows(page)
    braces = sorted(map(bounds, items(page, "Bracket")), key=centre)
    require(len(braces) == 3, f"{len(braces)} braces")
    x, y, w, h = map(float, page.attrib["viewBox"].split())
    require(len(staff) == (6 if case.group == "page" else 7), f"{len(staff)} staves")
    if case.group == "brace":
        small = staff[2+case.args[0]]
        require(small[3]-small[1] < staff[0][3]-staff[0][1], "missing small staff")
    middle = len(staff)-2
    errors = []
    for i, (box, first, last) in enumerate(zip(braces, (0, 2, middle), (1, middle-1, middle+1)), 1):
        left, top, right, bottom = box
        if not (x <= left < right <= x+w and y <= top < bottom <= y+h):
            errors.append(f"system {i} off page at {left:.2f}")
        # Allow the end of the tapered stroke a quarter space at each end.
        tolerance = (staff[first][3]-staff[first][1])/16
        a, b = top-staff[first][1], bottom-staff[last][3]
        if max(abs(a), abs(b)) >= tolerance:
            errors.append(f"system {i} endpoint offsets {a:.2f}, {b:.2f}")
    require(not errors, ", ".join(errors))


def check_number(case, page, drawings):
    staff = rows(page)
    side, count, mode = case.args
    n = 4-count
    extra = int(n < 4 and mode != "system")
    require(len(staff) == 2*n+extra, f"{len(staff)} staves")
    first, second = staff[:n], staff[n:]
    last = [row for row in second if row[2] == max(s[2] for s in second)]
    require(len(last) == n, "wrong number of staves in last bar")
    expected = {"system": [2], "alternate": [1, 3], "all": [1, 2, 3]}[mode]
    # Identify digits by their printed outlines, independent of paint
    # order and of the staff next to which they actually landed.
    control = drawings["number", side, 0, "all"]
    systems = rows(control)
    split = (systems[3][3]+systems[4][1])/2
    digits = sorted(map(Ink, items(control, "MeasureNumber")), key=lambda ink: (ink.box[1] > split, ink.box[0]))
    require(len(digits) == 3, "expected three control digits")
    labels = list(map(Ink, items(page, "MeasureNumber")))
    require(len(labels) == len(expected), f"expected bars {expected}, got {len(labels)} numbers")
    for k in expected:
        matches = [label.box for label in labels if same_shape(digits[k-1], label)]
        require(len(matches) == 1, f"expected one number for bar {k}")
        box, = matches
        drawn = (first, second, last)[k-1]
        gap = drawn[0][1]-box[3] if side == "top" else box[1]-drawn[-1][3]
        height = drawn[0][3]-drawn[0][1]
        require(0 < gap < height, f"bar {k} gap {gap:.2f}")
        dx = box[0]-drawn[0][0]
        require(abs(dx) < height if k < 3 else dx > height, f"number on wrong bar {k}")


def check_rest(case, page, drawings):
    staff = rows(page)
    hide, hand, cello, centre_pair = case.args
    piano = 2 if hide == "none" else 1
    require(len(staff) == piano+cello, f"{len(staff)} staves")
    def counts(drawing):
        return sorted(centre(bounds(e)) for e in items(drawing, "MMRest") if "d" in e.attrib)

    labels = counts(page)
    pair = piano == 2 and centre_pair
    wanted = 1 if pair else piano
    require(len(labels) == wanted+cello, f"expected {wanted+cello} counts, got {len(labels)}")
    if pair:
        require(staff[0][3] < labels[0] < staff[1][1], "count outside the grand staff")
    else:
        for i in range(piano):
            require((staff[i-1][3] if i else 0) < labels[i] < staff[i][1], f"missing count above hand {i}")
    if cello:
        require(staff[-2][3] < labels[-1] < staff[-1][1], "missing cello count")
        alone = drawings["rest", hide, hand, 0, centre_pair]
        original = counts(alone)
        require(len(original) == wanted, "wrong number of piano counts without cello")
        for i, label in enumerate(original):
            delta = (labels[i]-staff[i][1]) - (label-rows(alone)[i][1])
            require(abs(delta) < .1, f"adding a cello moved the piano count by {delta:.2f}")


def check_name(case, page, drawings):
    staff = rows(page)
    labels = sorted(map(bounds, items(page, "InstrumentName")), key=centre)
    if case.group == "hidden":
        require(len(staff) == len(labels) == 3, "expected just the flute on three systems")
        original = rows(drawings["hidden", 0])
        require(staff == original, f"staff starts changed from {[s[0] for s in original]} to {[s[0] for s in staff]}")
        return
    size = (5 if case.group == "organ" else 3) - (case.args[1] if case.group == "organ" else case.args[0])
    require(len(staff) == size*2 and len(labels) == 2, f"{len(staff)} staves, {len(labels)} labels")
    errors = []
    for i, box in enumerate(labels):
        organ = staff[size*i:size*(i+1)][2 if case.group == "organ" else 0:]
        if not 0 <= box[0] < box[2] < organ[0][0]:
            errors.append(f"name starts at {box[0]:.2f}, staff at {organ[0][0]}")
        if not organ[0][1] <= centre(box) <= organ[-1][3]:
            errors.append(f"name outside organ on system {i+1}")
    require(not errors, ", ".join(errors))


CHECKS = {
    "hidden": check_name,
    "width": check_name,
    "organ": check_name,
    "page": check_brace,
    "brace": check_brace,
    "number": check_number,
    "rest": check_rest,
    "verses": check_verses,
    "han": check_han,
    "bar": check_bar,
    "elision": check_elision,
    "dash": check_dash,
    "crossbar": check_crossbar,
    "height": check_height,
    "dolce": check_dolce,
}


def check(root, sources):
    failures = 0
    for folder in (root / "live", root / "reopen"):
        drawings = {}
        for source, case in sources.items():
            page, = pages(folder, source).values()
            drawings[(case.group, *case.args)] = page
        for case in sources.values():
            name = case.name
            try:
                CHECKS[case.group](case, drawings[(case.group, *case.args)], drawings)
            except (KeyError, ValueError) as error:
                print("FAIL", folder.name, name, error)
                failures += 1
            if case.group == "han" and folder.name == "reopen":
                words = [n.text for n in ET.parse(folder / f"{name}.mscx").findall(".//Lyrics/text")]
                if words != list("山水日月"):
                    print("FAIL", folder.name, name, "words", words)
                    failures += 1
    print(f"{len(sources)} scores live and reopened, {failures} failures")
    return int(bool(failures))


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        sys.exit(check(root, draw(root)))
