#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Generate app/studio/styles_gen.blood, the settings of the Style dialog, from its Qt form (editstyle.ui,
editstyle.cpp) and its QML pages.   tools/gen_studio_styles.py [REFERENCE_SRC]"""
import json
import pathlib
import re
import subprocess
import sys
import xml.etree.ElementTree as ET

ROOT = pathlib.Path(__file__).resolve().parent.parent
if len(sys.argv) > 1:
    SRC = pathlib.Path(sys.argv[1])
else:
    common = subprocess.check_output(["git", "rev-parse", "--path-format=absolute", "--git-common-dir"], cwd=ROOT, text=True)
    SRC = pathlib.Path(common.strip()).parent / "reference/src/src"
SCENE = SRC / "notationscene"
QML = SCENE / "qml/MuseScore/NotationScene/styledialog"
CPP = (SCENE / "widgets/editstyle.cpp").read_text()
STR = r'"((?:[^"\\]|\\.)*)"'
TR = r"(?:muse::)?(?:qtrc|qsTrc|TranslatableString)\(\s*" + STR + r"\s*,\s*" + STR

ENUMS = {}
for path in sorted([*(SRC / "engraving/types").glob("*.h"), *(SRC / "engraving/dom").glob("*.h")]):
    text = re.sub(r"//[^\n]*|/\*.*?\*/", "", path.read_text(), flags=re.S)
    for m in re.finditer(r"enum (?:class )?(\w+)[^{;]*\{(.*?)\}", text, re.S):
        n, values = 0, {}
        for item in filter(None, (x.strip() for x in m.group(2).split(","))):
            k, _, v = (x.strip() for x in item.partition("="))
            if v:
                n = int(v, 0) if re.fullmatch(r"-?(0x)?[0-9a-fA-F]+", v) else values.get(v, n)
            values[k] = n
            n += 1
        ENUMS.setdefault(m.group(1), values)

STYLE_BLOOD = (ROOT / "pkg/score/gen_style.blood").read_text()
STYLE_TYPES = dict(re.findall(r'name: "([^"]*)", ty: \.(\w+)', STYLE_BLOOD))
SID_ENUM = re.findall(r"^    (\w+)$", re.search(r"pub enum Sid \{(.*?)\n\}", STYLE_BLOOD, re.S).group(1), re.M)
SIDS = {name[0].lower() + name[1:]: name for name in SID_ENUM}


def number(expr):
    """The integer a C++ or QML constant stands for."""
    expr = re.sub(r"^(?:static_cast<int>|int)\((.*)\)$", r"\1", expr.strip()).strip()
    if expr in ("true", "false"):
        return int(expr == "true")
    if re.fullmatch(r"-?\d+", expr):
        return int(expr)
    enum, value = expr.split("::")[-2:]
    return ENUMS[enum][value]


def clean(s):
    return json.loads('"' + s + '"').strip().removesuffix(":")


# Options shown as icons only.
ICONS = {
    "ALIGN_LEFT": "Left", "ALIGN_HORIZONTAL_CENTER": "Center", "ALIGN_RIGHT": "Right", "ALIGN_TOP": "Top", "ALIGN_VERTICAL_CENTER": "Center",
    "NOTE_ALIGN_LEFT": "Left", "NOTE_ALIGN_CENTER": "Center", "NOTE_ALIGN_RIGHT": "Right",
    "TIMESIG_STANDARD": "Standard", "TIMESIG_NARROW": "Narrow", "TIMESIG_SANSSERIF": "Sans serif",
    "GUITAR_BEND_STYLE_1": "1", "GUITAR_BEND_STYLE_FULL": "full", "CHORD_BASS_ALIGN": "Level", "CHORD_BASS_OFFSET": "Staggered",
    "TAPPING_ENCIRCLED_T": "Encircled T", "TAPPING_DOT": "Dot", "TAPPING_PLUS": "+", "TAPPING_T": "T",
}
# Settings whose name stands in a picture or a header of a grid.
TITLES = {
    "useStraightNoteFlags": "Flag style", "multiVoiceRestTwoSpaceOffset": "Offset between voices", "mmRestReferenceWidth": "Duration to take the width of",
    "lyricsMaxDashCount": "Most dashes", "measureNumberInterval": "Measures between numbers", "mrNumberEveryXMeasures": "Measures between numbers",
    "lyricsDashPosAtStartOfSystem": "At the start of a system", "fretCustomSuffix": "Custom suffix", "timeSigCenterAcrossStaveGroup": "Alignment across staves",
    # The form ties the labels of these to other boxes.
    "ottavaLineStyle": "Line style", "pedalLineStyle": "Line style", "textLineLineStyle": "Line style", "systemTextLineLineStyle": "Line style",
}
for page in ("Header", "Footer"):
    for side, name in (("L", "left"), ("C", "middle"), ("R", "right")):
        TITLES[f"odd{page}{side}"], TITLES[f"even{page}{side}"] = f"Odd pages, {name}", f"Even pages, {name}"

# Ticked when the style is off (`EditStyle::getValue`).
INVERTED = {"lyricsDashForce", "lyricsMelismaForce"}

rows = []  # (page, section, title, sid, kind, {settings}, options, when)
seen = set()
problems = []


def add(page, section, title, sid, kind, options=(), when=None, axis=0, **settings):
    if (sid, axis, when) in seen:
        return
    seen.add((sid, axis, when))
    ty = STYLE_TYPES.get(sid)
    title = TITLES.get(sid) or title
    if not title or sid not in SIDS or ty is None:
        problems.append(f"{sid} (page {page}, {section}): title {title!r}, type {ty}")
        return
    if kind == "Number" and ty in ("Point", "Size", "Scale", "PairReal") and not axis:
        axis = 2
    rows.append((page, section, title, sid, kind, dict(settings, axis=axis), tuple(options), when))


# ---------------------------------------------------------------- the QML pages

class Node:
    def __init__(self, name, up):
        self.name, self.up, self.props, self.kids = name, up, {}, []

    def walk(self):
        yield self
        for k in self.kids:
            yield from k.walk()


def close(s, at):
    """Index after the partner of the bracket at s[at]."""
    depth, i = 0, at
    while True:
        c = s[i]
        if c in "\"'":
            i = s.index(c, i + 1)
        elif c in "({[":
            depth += 1
        elif c in ")}]":
            depth -= 1
            if depth == 0:
                return i + 1
        i += 1


SPACE = re.compile(r"\s+|;")
SKIPPED = re.compile(r"(?:function|component)\b[^{]*\{")
OBJECT = re.compile(r"([A-Z][\w.]*)\s*\{")
PROPERTY = re.compile(r"(?:(?:(?:readonly|required|default) )*property (?:alias |[\w.]+ ))?([\w.]+)\s*:\s*")
GOES_ON = re.compile(r"\s*(?:[?:]|\|\||&&)")


def parse_body(node, s):
    i = 0

    def child(m):
        end = close(s, m.end() - 1)
        kid = Node(m.group(1), node)
        parse_body(kid, s[m.end():end - 1])
        node.kids.append(kid)
        return kid, end

    while i < len(s):
        if m := SPACE.match(s, i):
            i = m.end()
        elif m := SKIPPED.match(s, i):
            i = close(s, m.end() - 1)
        elif m := OBJECT.match(s, i):
            _, i = child(m)
        elif m := PROPERTY.match(s, i):
            if inner := OBJECT.match(s, m.end()):
                node.props[m.group(1)], i = child(inner)
                continue
            k = m.end()
            while k < len(s) and (s[k] != "\n" or GOES_ON.match(s, k)):
                k = close(s, k) if s[k] in "({[" else s.index(s[k], k + 1) + 1 if s[k] in "\"'" else k + 1
            node.props[m.group(1)] = s[m.end():k].strip()
            i = k
        else:
            i = s.find("\n", i) + 1 or len(s)


def load(name):
    text = re.sub(r"/\*.*?\*/", "", (QML / f"{name}.qml").read_text(), flags=re.S)
    text = re.sub(r"(?m)^\s*//[^\n]*|^(?:import|pragma)[^\n]*", "", text)
    top = Node("", None)
    parse_body(top, text)
    return top.kids[0]


# Properties of the pages' models to styles.
MODEL = {}
for f in QML.glob("*.cpp"):
    for name, sid in re.findall(r"::(\w+)\(\)\s+const\s*\{\s*return styleItem\((?:StyleId|Sid)::(\w+)\);", f.read_text()):
        assert MODEL.setdefault(name, sid) == sid, name
# Which of two text styles these belong to can be chosen; shown are those of the usual one.
MODEL["measureNumberPosAbove"], MODEL["measureNumberPosBelow"] = "measureNumberPosAbove", "measureNumberPosBelow"


def text_of(v):
    m = re.search(TR, v) if isinstance(v, str) else None
    return clean(m.group(2)) if m else ""


def entries(v):
    """The options of a `model` list, or of the C++ function that makes it."""
    if not isinstance(v, str):
        return []
    if fn := re.search(r"(\w+)\(\)$", v):
        for f in QML.glob("*.cpp"):
            if m := re.search(r"QVariantList \w+::" + fn.group(1) + r"\(\) const\s*\{(.*?)\n\}", f.read_text(), re.S):
                found = re.findall(r'"text", ' + TR + r'\) \},\s*\{ "value", (.*?) \} \}', m.group(1))
                return [(clean(name), number(value)) for _, name, value in found]
    out = []
    for item in re.findall(r"\{([^{}]*)\}", v.split("] :")[0]):
        value, icon = re.search(r"\bvalue: ([\w-]+)", item), re.search(r"IconCode\.(\w+)", item)
        if value:
            out.append((text_of(item) or (ICONS.get(icon.group(1), "") if icon else ""), number(value.group(1))))
    if any(not name for name, _ in out):
        problems.append(f"options without a name: {v[:200]}")
    return out


CHECKS = {"CheckBox", "ToggleButton", "StyleToggle", "StyleToggleWithImage"}
PICKS = {"RadioButtonSelectorWithReset", "IconAndTextButtonSelector", "ComboBoxDropdown"}
OWN = CHECKS | PICKS | {"StyleSpinboxWithReset", "TextFieldWithReset", "StyledXYControllerWithReset", "StyledImage", "StyleDialogPage",
                        "StyleControlRowWithReset", "StyleResetButton"}


class Page:
    def __init__(self, page, name, section):
        self.page = page
        self.start(name, {}, section, None)

    def start(self, name, bound, section, when):
        """Visits the page or part in a file, given what its caller set."""
        root = load(name)
        before = self.__dict__.get("bound"), self.__dict__.get("by_place")
        self.bound = bound
        self.by_place = {k: v for k, v in root.props.items() if isinstance(v, str) and "pageModel." in v and "?" in v}
        self.visit(root, section, when)
        self.bound, self.by_place = before

    def sids(self, expr):
        """The styles an expression names, with when they matter: one, or some by where time signatures go."""
        if not isinstance(expr, str):
            return []
        root = re.search(r"\broot\.(\w+)", expr)
        name = root.group(1) if root else ""
        if name in self.by_place:
            found = [MODEL[x] for x in re.findall(r"[?:]\s*pageModel\.(\w+)(?!\.value)\b", self.by_place[name]) if x in MODEL]
            if name == "timeSigVsMargin":
                return [(found[0], ("timeSigCenterOnBarline", 1, False)), (found[1], ("timeSigCenterOnBarline", 0, False))]
            first = 1 if name == "timeSigAlignment" else 0
            return [(sid, ("timeSigPlacement", first + i, False)) for i, sid in enumerate(found)]
        if name in self.bound and name != "pageModel":
            return self.sids(self.bound[name])
        if "?" in expr:
            return [(MODEL[x], None) for x in re.findall(r"[?:]\s*\w+\.(\w+)", expr)]
        for item in re.findall(r"\.(\w+)", expr):
            if item in MODEL:
                return [(MODEL[item], None)]
        return []

    def condition(self, node, when):
        for key in ("enabled", "visible"):
            v = node.props.get(key)
            m = re.fullmatch(r"\w+\.(\w+)\.value (===|!==) (\w+)", v) if isinstance(v, str) else None
            if m and m.group(1) in MODEL:
                return (MODEL[m.group(1)], number(m.group(3)), m.group(2) == "!==")
        return when

    def label(self, node, own=True):
        """What a control is called: its own words, those of the row it is in, or those just before it."""
        if own and (name := text_of(node.props.get("label")) or text_of(node.props.get("text"))):
            return name
        while node.up:
            up = node.up
            if up.name in ("StyleControlRowWithReset", "ItemWithTitle"):
                return text_of(up.props.get("label")) or text_of(up.props.get("title"))
            for k in reversed(up.kids[:up.kids.index(node)]):
                if k.name == "StyledTextLabel" and text_of(k.props.get("text")):
                    return text_of(k.props.get("text"))
            if up.name == "StyledGroupBox":
                return text_of(up.props.get("title"))
            node = up
        return ""

    def visit(self, node, section, when):
        p, name = node.props, node.name
        when = self.condition(node, when)
        if name == "StyledGroupBox" and text_of(p.get("title")):
            section = text_of(p["title"])

        def put(sids, title, kind, **settings):
            if not sids:
                problems.append(f"page {self.page}, {section}: a {name} called {title!r} without a style")
            for sid, own in sids:
                add(self.page, section, title, sid, kind, when=own or when, **settings)

        checked = p.get("checked")
        if name in ("StyleSpinboxWithReset", "IncrementalPropertyControl"):
            self.number(node, put)
        elif name in CHECKS:
            put(self.sids(p.get("styleItem") or checked), self.label(node), "Check")
        elif name in PICKS:
            if "textStyles" in p.get("model", ""):
                put(self.sids(p.get("styleItem")), self.label(node), "TextStyle")
            else:
                put(self.sids(p.get("styleItem")), self.label(node), "Choice", options=entries(p.get("model")))
        elif name in ("TextFieldWithReset", "TextInputField"):
            # Which file has the chords' names is not typed.
            if "chordDescriptionFile" not in p.get("currentText", ""):
                put(self.sids(p.get("styleItem") or p.get("currentText")), self.label(node) or "Text", "Words")
        elif name == "StyledXYControllerWithReset":
            for sid in self.sids(p.get("styleItem")):
                side = "" if "?" not in p["styleItem"] else " above" if sid[0].endswith("Above") else " below"
                for axis, way in ((1, "horizontal"), (2, "vertical")):
                    put([sid], f"{self.label(node)}{side}, {way}", "Number", axis=axis, unit="sp", scale=1.0, min=-999.0, max=999.0, step=0.5)
        elif name in ("RadioButtonGroup", "Repeater"):
            for x in node.walk():
                if x is not node and isinstance(x.props.get("checked"), str) and self.sids(x.props["checked"]):
                    put(self.sids(x.props["checked"]), self.label(node), "Choice", options=entries(p.get("model")))
            return
        elif name == "RoundedRadioButton" and isinstance(checked, str):
            self.radios(node, put)
        elif name == "FlatButton" and "LOCK_CLOSED" in str(p.get("icon")):
            put(self.sids(p["icon"].split("?")[0]), "Scale both ways alike", "Check")
        elif name == "CourtesyShowAndParenToggle":
            shown = self.sids(p["showStyleItem"])
            put(shown, text_of(p["text"]), "Check")
            put([(sid, (shown[0][0], 1, False)) for sid, _ in self.sids(p["parensStyleItem"])], text_of(p["text"]) + ", in parentheses", "Check")
        elif name not in OWN and (QML / f"{name}.qml").exists():
            self.start(name, {k: v for k, v in p.items() if isinstance(v, str)}, section, when)
        for k in node.kids:
            self.visit(k, section, when)

    def number(self, node, put):
        p = node.props
        expr = p.get("styleItem") or p.get("currentValue", "")
        percent = p.get("inPercentage") == "true" or "* 100" in expr
        axis = 2 if re.search(r"\.value\.(y|height)", expr) else 1 if ".value.width" in expr else 0
        # The bounds of IncrementalPropertyControl.qml and StyleSpinboxWithReset.qml.
        lone = node.name == "IncrementalPropertyControl"

        def real(a, b, default):
            v = p.get(a) or p.get(b)
            return float(v) if v and re.fullmatch(r"-?[\d.]+", v) else float(default)

        unit = p.get("measureUnitsSymbol") or p.get("suffix") or ""
        title = self.label(node)
        if re.search(r"\.value\.(width|height)", expr):
            title += ", horizontal" if axis == 1 else ", vertical"
        put(self.sids(expr), title, "Number", axis=axis, unit="%" if percent else text_of(unit) or unit.strip("'"), scale=100.0 if percent else 1.0,
            min=real("minValue", "min", -999 if lone else 0), max=real("maxValue", "max", 999 if percent or lone else 99),
            step=real("step", "step", 1 if percent else 0.5 if lone else 0.01))

    def radios(self, node, put):
        """Buttons written out one by one make one choice."""
        of = self.sids(node.props["checked"])
        up = node.up
        while True:
            same = [x for x in up.walk() if x.name == "RoundedRadioButton" and isinstance(x.props.get("checked"), str) and self.sids(x.props["checked"]) == of]
            if len(same) > 1 or not up.up:
                break
            up = up.up
        put(of, self.label(same[0], own=False), "Choice", options=[(text_of(x.props["text"]), number(x.props["checked"].split("===")[1])) for x in same])


# ---------------------------------------------------------------- the Qt form

def attr(w, name):
    for p in w.findall("property"):
        if p.get("name") == name:
            return "".join(p.itertext()).strip()
    return ""


def words(w, name):
    return re.sub(r"\s+", " ", attr(w, name)).replace("&&", "&").removesuffix(":")


ui = ET.parse(SCENE / "widgets/editstyle.ui").getroot().find("widget")
parents = {c: p for p in ui.iter() for c in p}
widgets = {w.get("name"): w for w in ui.iter("widget")}
buddies = {attr(w, "buddy"): words(w, "text") for w in ui.iter("widget") if attr(w, "buddy") and attr(w, "text")}

styled = {"comboFBFont": [("figuredBassFontFamily", False)]}
table = re.search(r"styleWidgets = \{(.*?)\n    \};", CPP, re.S).group(1)
for sid, percent, widget in re.findall(r"^\s*\{ StyleId::(\w+),\s*(true|false),\s*(\w+),", table, re.M):
    styled.setdefault(widget, []).append((sid, percent == "true"))
groups = {}
for group, button, value in re.findall(r"(\w+)->addButton\((\w+),\s*(.*?)\);", CPP):
    if button in widgets and group in styled:
        groups.setdefault(group, []).append((button, number(value)))
of_button = {button: group for group, buttons in groups.items() for button, _ in buttons}
choices = {}
for box, _, name, value in re.findall(r"(\w+)->addItem\(" + TR + r"[^)]*\),\s*(int\([\w:]+\))\)", CPP):
    choices.setdefault(box, []).append((clean(name), number(value)))
MODULE = (SRC / "engraving/engravingmodule.cpp").read_text()
FONTS = re.findall(r'addMusicFont\("([^"]*)", FontDataKey\(u"([^"]*)"\),\s*":/(fonts/\w+)/', MODULE)  # name, family, directory
SYMBOL_FONTS = [(name, name) for name, _, _ in FONTS]
TEXT_FONTS = [(f"{name} Text", f"{family} Text") for name, family, _ in FONTS]
FB_FONTS = re.findall(r"<family>([^<]*)</family>\s*<displayName>([^<]*)</displayName>", (SRC.parent / "fonts/fonts_figuredbass.xml").read_text())
DIVIDERS = [("Normal", "systemDivider"), ("Long", "systemDividerLong"), ("Extra long", "systemDividerExtraLong")]
NAMED = {
    "musicalSymbolFont": SYMBOL_FONTS, "dynamicsFont": SYMBOL_FONTS, "musicalTextFont": TEXT_FONTS,
    "dividerLeftSym": DIVIDERS, "dividerRightSym": DIVIDERS, "figuredBassFontFamily": [(name, family) for family, name in FB_FONTS],
}
# `lineStyles`, `verticalPlacementComboBoxes`, `fillDirectionComboBox` and `fillDynamicHairpinComboBox`.
LINES = [("Continuous", 0), ("Dashed", 1), ("Dotted", 2)]
SIDES = [("Above", 0), ("Below", 1)]
UP_DOWN = [("Auto", 0), ("Up", 1), ("Down", 2)]
VOICED = [("Based on voice", 0), ("Above", 1), ("Below", 2)]


def section_of(w):
    while w in parents:
        w = parents[w]
        if w.get("class", "").endswith("GroupBox") and attr(w, "title") and attr(w, "checkable") != "true":
            return words(w, "title")
    return ""


def condition_of(w):
    """The box to tick that a setting stands in."""
    while w in parents:
        w = parents[w]
        if attr(w, "checkable") == "true":
            if w.get("name") == "disableVerticalSpread":
                return ("enableVerticalSpread", 0, False)
            if w.get("name") in styled:
                return (styled[w.get("name")][0][0], 1, False)
    return None


def beside(w):
    """The label to the left in the same grid, or before it in the same row."""
    item = parents[w]
    if item.tag != "item":
        return ""
    layout = parents[item]
    if item.get("row") is None:
        before = list(layout)[:list(layout).index(item)]
    else:
        before = [x for x in layout.findall("item") if x.get("row") == item.get("row") and int(x.get("column")) < int(item.get("column"))]
        before.sort(key=lambda x: int(x.get("column")))
    for x in reversed(before):
        label = x.find("widget")
        if label is not None and label.get("class") == "QLabel" and attr(label, "text"):
            return words(label, "text")
    return beside(layout)


QML_IN = dict(re.findall(r"createQmlWidget\(\s*(\w+),\s*QUrl\(QString::fromUtf8\(\"[^\"]*/(\w+)\.qml\"", CPP))


def in_grid(w):
    """What a box in a table of them is about: the end of its row, and the head of its column."""
    item = parents[w]
    cells = {(x.get("row"), x.get("column")): words(x.find("widget"), "text") for x in parents[item].findall("item") if x.find("widget") is not None}
    ends = [cells[k] for k in sorted(cells, key=lambda k: -int(k[1])) if k[0] == item.get("row")]
    return f"{ends[0]}, {cells[('1', item.get('column'))].lower()}"


def in_order(w):
    """The widgets of the form as they are read: by rows of their grids."""
    if w.tag == "layout":
        items = w.findall("item")
        if w.get("class") == "QGridLayout":
            items.sort(key=lambda i: (int(i.get("row", 0)), int(i.get("column", 0))))
        for i in items:
            for x in i:
                yield from in_order(x)
        return
    if w.tag == "widget":
        yield w
    for c in w:
        if c.tag in ("widget", "layout"):
            yield from in_order(c)


def form_setting(page, w, sid, percent):
    name, cls, ty = w.get("name"), w.get("class"), STYLE_TYPES.get(sid)
    section, when = section_of(w) or pages[page], condition_of(w)
    if attr(w, "checkable") == "true" and cls != "QToolButton":
        return add(page, section, words(w, "title"), sid, "Check", when=when)
    if cls == "QCheckBox":
        # That number's name is set in editstyle.cpp.
        title = "Show number ‘1’" if name == "singleMMRestShowNumber" else words(w, "text") or in_grid(w)
        return add(page, section, title, sid, "Unchecked" if sid in INVERTED else "Check", when=when)
    title = buddies.get(name) or beside(w)
    if cls in ("QDoubleSpinBox", "QSpinBox"):
        real = lambda key, default: float(attr(w, key) or default)
        add(page, section, title, sid, "Number", when=when, unit=attr(w, "suffix") or ("%" if percent else ""), scale=100.0 if percent else 1.0,
            min=real("minimum", 0), max=real("maximum", 99 if cls == "QSpinBox" else 99.99), step=real("singleStep", 1))
    elif sid in NAMED:
        add(page, section, title, sid, "Named", options=NAMED[sid], when=when)
    elif cls == "QComboBox":
        options = choices.get(name) or (LINES if name.endswith("LineStyle") else SIDES if ty != "DirectionV" else VOICED if "VoiceBased" in sid else UP_DOWN)
        add(page, section, title or section, sid, "Choice", options=options, when=when)
    elif cls == "QTextEdit":
        add(page, section, title, sid, "Words", when=when)
    elif cls.endswith("OffsetSelect"):
        for axis, way in ((1, "horizontal"), (2, "vertical")):
            add(page, section, f"{title}, {way}" if title else "", sid, "Number", axis=axis, unit="sp", scale=1.0, min=-999.0, max=999.0, step=0.5, when=when)
    else:
        problems.append(f"{sid}: a {cls}")


def form_page(page, top):
    done, parts = set(), []
    for w in in_order(top):
        name = w.get("name")
        group = of_button.get(name)
        if group and group not in done:
            done.add(group)
            add(page, section_of(w), beside(w) or section_of(w), styled[group][0][0], "Choice", when=condition_of(w),
                options=[(words(widgets[b], "text"), v) for b, v in groups[group]])
        for sid, percent in styled.get(name, []):
            form_setting(page, w, sid, percent)
        if name == "swingOff":  # `EditStyle::setSwingParams`
            add(page, section_of(w), "Swing", "swingUnit", "Named", options=[("Off", ""), ("Eighth", "eighth"), ("Sixteenth", "16th")])
        if name in QML_IN:
            parts.append((QML_IN[name], words(w, "title") or section_of(w)))
    for part, section in parts:
        Page(page, part, section)


pages = [attr(i, "text") for i in widgets["pageList"].findall("item")]
stack = widgets["pageStack"].findall("widget")
assert len(pages) == len(stack), (len(pages), len(stack))
for i, top in enumerate(stack[:-1]):  # The last one, of text styles, is made from the text styles.
    form_page(i, top)

form_setting(pages.index("Tuplets"), widgets["tupletUseSymbols"], "tupletUseSymbols", False)
rows.sort(key=lambda r: r[0])

have = {r[3] for r in rows}
offered = {sid for w in styled.values() for sid, _ in w} | set(MODEL.values())
if offered - have:
    print("not in the table:", sorted(offered - have), file=sys.stderr)
for p in problems:
    print("problem:", p, file=sys.stderr)
if problems:
    sys.exit(1)


FONT_CPP = (SRC / "engraving/internal/engravingfont.cpp").read_text()
FONT_STYLES = {key: (re.findall(r"Sid::(\w+)", sids), re.findall(r'"(\w+)"', kids))
               for key, sids, kids in re.findall(r'\{ "(\w+)",\s*\{ \{ ([^}]*) \}(?:, \{ ([^}]*) \})?', FONT_CPP)}


def font_styles(directory):
    """The styles a music font asks for (`EngravingFont::loadEngravingDefaults`)."""
    folder = SRC.parent / directory
    alias = re.search(r'<file alias="' + directory + r'/metadata\.json">.*?([^/]*)</file>', "".join(f.read_text() for f in (SRC / "engraving/data/fonts").glob("*.qrc")))
    given = json.loads((folder / alias.group(1)).read_text())["engravingDefaults"]
    out = {}

    def put(key, value):
        sids, kids = FONT_STYLES.get(key, ((), ()))
        for sid in sids:
            out.setdefault(sid, value)
        for kid in kids:
            if kid not in given:
                put(kid, value)

    for key in sorted(given):
        if key == "beamSpacing":
            out["useWideBeams"] = float(given[key] > 0.75)
        elif key in FONT_STYLES:
            put(key, float(given[key]))
    return sorted(out.items())


def q(s):
    return json.dumps(s, ensure_ascii=False).replace("$", "$$")


options, at = [], {}
for r in rows:
    if r[6] and r[6] not in at:
        at[r[6]] = len(options)
        options += r[6]
o = ["// SPDX-License-Identifier: GPL-3.0-only", "/// Generated by tools/gen_studio_styles.py from the MuseScore source. Do not edit.", "namespace studio.styles", ""]
o.append("/// The pages of the Style dialog; the last one is of text styles.")
o.append(f"pub const PAGES: [str; {len(pages)}] = [\n" + "".join(f"    {q(p)},\n" for p in pages) + "]\n")
o.append("/// The options of the settings, one after another: a name with a number or a word.")
o.append(f"pub const OPTIONS: [OptionDef; {len(options)}] = [")
o += [f"    OptionDef {{ name: {q(n)}, value: {0 if isinstance(v, str) else v}, word: {q(v if isinstance(v, str) else '')} }}," for n, v in options]
o.append("]\n")
o.append(f"pub const SETTINGS: [StyleRow; {len(rows)}] = [")
for page, section, title, sid, kind, st, opts, when in rows:
    line = f"    StyleRow {{ page: {page}u8, section: {q(section)}, title: {q(title)}, sid: .{SIDS[sid]}, kind: .{kind}"
    if kind == "Number":
        line += f", min: {st['min']}, max: {st['max']}, step: {st['step']}, scale: {st['scale']}, unit: {q(st['unit'])}, axis: {st['axis']}u8"
    if opts:
        line += f", from: {at[opts]}u16, to: {at[opts] + len(opts)}u16"
    if when:
        line += f", when: .Some(Condition {{ sid: .{SIDS[when[0]]}, value: {when[1]}, differs: {str(when[2]).lower()} }})"
    o.append(line + " },")
o.append("]")
fonts, values = [], []
for name, family, directory in FONTS:
    mine = font_styles(directory)
    fonts.append((name, f"{family} Text", len(values), len(values) + len(mine)))
    values += mine
o += ["", "/// The music fonts, with the font for symbols in texts that goes with each.", f"pub const FONTS: [FontDef; {len(fonts)}] = ["]
o += [f"    FontDef {{ name: {q(n)}, text: {q(t)}, from: {a}u16, to: {b}u16 }}," for n, t, a, b in fonts]
o += ["]", "", "/// The settings that suit the fonts, one font after another; 1 and 0 for on and off.", f"pub const FONT_STYLES: [(ms_score.Sid, f64); {len(values)}] = ["]
o += [f"    (.{SIDS[sid]}, {v})," for sid, v in values]
o.append("]")
(ROOT / "app/studio/styles_gen.blood").write_text("\n".join(o) + "\n")
print(f"{len(pages)} pages, {len(rows)} settings, {len(options)} options")
