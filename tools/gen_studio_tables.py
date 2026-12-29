#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Generate app/studio/tables_gen.blood from the MuseScore source: UI actions, app menu, shortcuts,
toolbars, icon codes and themes.   tools/gen_studio_tables.py [REFERENCE_SRC]"""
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

ACTION_FILES = [
    "notationscene/internal/notationuiactions.cpp",
    "appshell/internal/applicationuiactions.cpp",
    "project/internal/projectuiactions.cpp",
    "playback/internal/playbackuiactions.cpp",
    "palette/internal/paletteuiactions.cpp",
    "instrumentsscene/internal/instrumentsuiactions.cpp",
    "framework/extensions/internal/extensionsuiactions.cpp",
]


def strip_comments(s):
    out = re.sub(r'("(?:\\.|[^"\\])*")|//[^\n]*|/\*.*?\*/', lambda m: m.group(1) or "", s, flags=re.S)
    return re.sub(r"#ifndef Q_OS_MAC\n.*?#endif", "", out, flags=re.S)


def balanced(s, at):
    """Text between the bracket at s[at] and its partner, and the index after the partner."""
    depth, i, start = 0, at, at + 1
    while True:
        c = s[i]
        if c == '"':
            i = re.compile(r'"(?:\\.|[^"\\])*"').match(s, i).end()
            continue
        if c in "({[":
            depth += 1
        elif c in ")}]":
            depth -= 1
            if depth == 0:
                return s[start:i], i + 1
        i += 1


def split_args(s):
    out, depth, cur, i = [], 0, "", 0
    while i < len(s):
        c = s[i]
        if c == '"':
            m = re.compile(r'"(?:\\.|[^"\\])*"').match(s, i)
            cur += m.group(0)
            i = m.end()
            continue
        if c in "({[":
            depth += 1
        elif c in ")}]":
            depth -= 1
        if c == "," and depth == 0:
            out.append(cur.strip())
            cur = ""
        else:
            cur += c
        i += 1
    if cur.strip():
        out.append(cur.strip())
    return out


class Consts:
    """The file-level ActionCode / TranslatableString constants an expression may name."""

    def __init__(self, text):
        self.v = {}
        for m in re.finditer(r'const (?:muse::actions::)?(?:ActionCode|std::string) (\w+)(?:\s*=\s*|\()("[^"]*")', text):
            self.v[m.group(1)] = json.loads(m.group(2))
        for m in re.finditer(r"static const TranslatableString (\w+)\s*=\s*([^;]+);", text):
            self.v[m.group(1)] = self.eval(m.group(2))

    def eval(self, e):
        e = e.strip()
        m = re.match(r"(?:muse::)?TranslatableString(::untranslatable)?\s*\(", e)
        if m:
            inner, end = balanced(e, m.end() - 1)
            args = split_args(inner)
            val, rest = self.eval(args[0] if m.group(1) or len(args) == 1 else args[1]), e[end:]
        elif e.startswith('"'):
            m = re.match(r'(?:"(?:\\.|[^"\\])*"\s*)+', e)
            val = "".join(json.loads(p) for p in re.findall(r'"(?:\\.|[^"\\])*"', m.group(0)))
            rest = e[m.end():]
        elif re.match(r"\d+", e):
            m = re.match(r"\d+", e)
            val, rest = m.group(0), e[m.end():]
        else:
            m = re.match(r"\w+", e)
            val, rest = self.v[m.group(0)], e[m.end():]
        rest = rest.strip()
        while rest.startswith(".arg("):
            inner, end = balanced(rest, 4)
            for k, a in enumerate(split_args(inner)):
                val = val.replace("%" + str(k + 1), self.eval(a))
            rest = rest[end:].strip()
        assert not rest, (e, rest)
        return val


def plain(title):
    """Drop Qt mnemonic markers: `&File` -> `File`, `&&` -> `&`."""
    return re.sub(r"&(.)", r"\1", title)


def read_icons():
    text = strip_comments((SRC / "framework/ui/view/iconcodes.h").read_text())
    return {m.group(1): int(m.group(2), 16) for m in re.finditer(r"(\w+)\s*=\s*(0x[0-9A-Fa-f]+)", text)}


def read_actions(icons):
    seen, alias = {}, {}
    for f in ACTION_FILES:
        text = strip_comments((SRC / f).read_text())
        consts = Consts(text)
        for m in re.finditer(r"\bUiAction\(", text):
            inner, _ = balanced(text, m.end() - 1)
            args = split_args(inner)
            if len(args) < 3 or args[0].startswith("const "):
                continue
            if args[1].startswith("{"):  # a generic action that forwards to the first one enabled
                targets = [consts.eval(x) for x in split_args(args[1].strip("{} "))]
                alias[consts.eval(args[0])] = (targets[0], args[3].split("::")[-1])
                continue
            a = {"code": consts.eval(args[0]), "ui": args[1].split("::")[-1], "ctx": args[2].split("::")[-1],
                 "title": "", "desc": "", "icon": 0, "check": False}
            texts = []
            assert a["ctx"].startswith("CTX_"), args
            for x in args[3:]:
                if x.startswith("IconCode::"):
                    a["icon"] = icons[x.split("::")[-1]] % 0xFFFF  # NONE is 0xFFFF
                elif x.startswith("Checkable::"):
                    a["check"] = x.endswith("Yes")
                else:
                    texts.append(consts.eval(x))
            if texts:
                a["title"] = plain(texts[0])
                a["desc"] = plain(texts[-1])
            seen.setdefault(a["code"], a)
    return list(seen.values()), alias


# QKeySequence::StandardKey numbers the shortcut file uses, as Qt binds them on the Mac.
STANDARD_KEYS = {3: "Ctrl+O", 4: "Ctrl+W", 5: "Ctrl+S", 11: "Ctrl+Z", 12: "Ctrl+Shift+Z", 22: "Ctrl+F"}


def read_shortcuts():
    out = []
    for sc in ET.parse(SRC / "app/configs/data/shortcuts_mac.xml").getroot().iter("SC"):
        for std in sc.findall("std"):
            out.append((sc.find("key").text.strip(), STANDARD_KEYS[int(std.text)]))
        for seq in sc.findall("seq"):
            if seq.text and seq.text.strip():
                out.append((sc.find("key").text.strip(), seq.text.strip()))
    return out


class Menu:
    """Evaluates the MenuItemList builders of appmenumodel.cpp into (depth, kind, code, title) rows."""

    def __init__(self):
        self.text = strip_comments((SRC / "appshell/qml/MuseScore/AppShell/appmenumodel.cpp").read_text())
        self.consts = Consts(self.text)
        self.rows = []

    def body(self, fn):
        m = re.search(r"AppMenuModel::" + fn + r"\([^)]*\)(?: const)?\s*\{", self.text)
        return balanced(self.text, m.end() - 1)[0]

    def call(self, fn, depth):
        b = self.body(fn)
        for m in re.finditer(r"MenuItem\*\s*(\w+)\s*=\s*makeMenuItem\((\w+)\)", b):
            self.consts.v["@" + m.group(1)] = self.consts.v[m.group(2)]
        lists = {m.group(1): balanced(b, m.end() - 1)[0] for m in re.finditer(r"MenuItemList (\w+)\s*\{", b)}
        ret = re.search(r"return makeMenu\(", b)
        main = re.search(r"return (\w+);", b)
        if ret:
            args = split_args(balanced(b, ret.end() - 1)[0])
            self.rows.append((depth, "menu", "", plain(self.consts.eval(args[0]))))
            depth, name = depth + 1, args[1]
        else:
            name = main.group(1)
        if name.startswith("make"):
            self.call(name.rstrip("()"), depth)
            return
        items = split_args(lists[name])
        for m in re.finditer(r"(?:\b" + name + r"|\n)\s*<<\s*(?=make|\w)", b):
            j = m.end()
            k = b.index("(", j)
            items.append(b[j:balanced(b, k)[1]] if b[j:].startswith("make") else re.match(r"\w+", b[j:]).group(0))
        for it in items:
            self.item(it, lists, depth)

    def item(self, it, lists, depth):
        if it.startswith("makeSeparator"):
            self.rows.append((depth, "sep", "", ""))
        elif it.startswith("makeMenuItem("):
            args = split_args(balanced(it, len("makeMenuItem"))[0])
            title = plain(self.consts.eval(args[1])) if len(args) > 1 and "Role" not in args[1] else ""
            self.rows.append((depth, "item", self.consts.eval(args[0]), title))
        elif it.startswith("makeMenu("):
            args = split_args(balanced(it, len("makeMenu"))[0])
            title, sub = plain(self.consts.eval(args[0])), args[1]
            self.rows.append((depth, "menu", "", title))
            if sub in lists:
                for x in split_args(lists[sub]):
                    self.item(x, lists, depth + 1)
            elif sub.startswith("make"):
                self.call(sub.rstrip("()"), depth + 1)
            elif sub == "recentScoresList":
                self.rows.append((depth + 1, "recent", "", ""))
                self.rows.append((depth + 1, "sep", "", ""))
                self.rows.append((depth + 1, "item", "clear-recent", ""))
        elif "@" + it in self.consts.v:
            self.rows.append((depth, "item", self.consts.v["@" + it], ""))

    def build(self):
        for fn in ["makeFileMenu", "makeEditMenu", "makeViewMenu", "makeAddMenu", "makeFormatMenu", "makeToolsMenu"]:
            self.call(fn, 0)
        return self.rows


def read_bar(path, fn):
    text = strip_comments((SRC / path).read_text())
    body = balanced(text, text.index("{", text.index(fn)))[0]
    consts = Consts(text)
    rows = re.findall(r"\{\s*([^{},]+),\s*(true|false)\s*\}", body)
    return [(consts.eval(a), b == "true") for a, b in rows]


def q(s):
    return json.dumps(s, ensure_ascii=False).replace("$", "$$")


def theme(name):
    cfg = json.loads((SRC / f"app/configs/{name}.cfg").read_text())
    fields = []
    for k, v in cfg.items():
        if isinstance(v, str):
            fields.append(f"{k}: 0x{v[1:].upper()}u32")
        elif "opacity" in k or k == "border_width":
            fields.append(f"{k}: {float(v)}")
    return f"pub const {name.upper()}: Colors = Colors {{\n    " + "\n    ".join(fields) + "\n}\n"


# What names MuseScore Studio and isn't about it here.
TITLES = {"about-musescore": "About BloodScore…", "online-handbook": "MuseScore Studio handbook"}
# Ours alone, after all of MuseScore's.
OWN = [{"code": "show-welcome", "title": "Show welcome", "desc": "Show the welcome screen again", "icon": 0, "check": False, "ctx": "CTX_ANY", "ui": "UiCtxAny"}]
OWN += [{"code": f"degree-{n}", "title": f"Degree {n} (numbered)", "desc": f"Enter note: degree {n} of the key", "icon": 0, "check": False,
         "ctx": "CTX_NOTATION_NOTE_INPUT_STAFF_NUMBERED", "ui": "UiCtxProjectOpened"} for n in range(1, 8)]
OWN += [{"code": "check-for-updates", "title": "Check for updates…", "desc": "Check for updates…", "icon": 0, "check": False, "ctx": "CTX_ANY", "ui": "UiCtxAny"}]
OWN_KEYS = [(f"degree-{n}", str(n)) for n in range(1, 8)]
# MuseScore's own online services, which the menu leaves out with the submenu that has nothing else.
ONLINE = {"file-save-to-cloud", "file-publish", "file-share-audio"}


def offline(rows):
    rows = [r for r in rows if r[2] not in ONLINE]
    return [r for i, r in enumerate(rows) if not (r[1] == "menu" and r[3] == "Publish online" and (i + 1 == len(rows) or rows[i + 1][0] <= r[0]))]


def main():
    icons = read_icons()
    actions, alias = read_actions(icons)
    for a in actions:
        if a["code"] in TITLES:
            a["title"] = a["desc"] = TITLES[a["code"]]
    actions += OWN
    codes = {a["code"]: i for i, a in enumerate(actions)}
    for generic, (target, generic_ctx) in alias.items():
        if target in codes:
            codes[generic] = codes[target]
            actions[codes[target]]["ctx"] = generic_ctx
    shortcuts = [(codes[c], s) for c, s in read_shortcuts() + OWN_KEYS if c in codes]
    menu = offline(Menu().build()) + [(0, "menu", "", "Help"), (1, "item", "online-handbook", ""), (1, "item", "show-welcome", ""),
                             (1, "item", "check-for-updates", ""), (1, "sep", "", ""),
                             (1, "item", "about-musescore", ""), (1, "item", "about-musicxml", "")]
    missing = sorted({c for _, k, c, _ in menu if k == "item"} - set(codes))
    if missing:
        print("menu items without an action:", missing, file=sys.stderr)
    note_bar = read_bar("notationscene/internal/notationuiactions.cpp", "NotationUiActions::defaultNoteInputBarConfig()")
    play_bar = read_bar("playback/internal/playbackuiactions.cpp", "PlaybackUiActions::defaultPlaybackToolConfig()")
    ctx = lambda c: "".join(w.capitalize() for w in c.removeprefix("CTX_").split("_"))
    kind = {"menu": "Menu", "item": "Item", "sep": "Separator", "recent": "Recent"}
    ix = lambda c: codes.get(c, 0xFFFF)

    o = ["// SPDX-License-Identifier: GPL-3.0-only", "/// Generated by tools/gen_studio_tables.py from the MuseScore source. Do not edit.", "namespace studio.tables", ""]
    o.append(f"pub const ACTIONS: [ActionDef; {len(actions)}] = [")
    for a in actions:
        o.append(f"    ActionDef {{ code: {q(a['code'])}, title: {q(a['title'])}, desc: {q(a['desc'])}, icon: {a['icon']}u32, "
                 f"checkable: {str(a['check']).lower()}, ctx: .{ctx(a['ctx'])}, opened: {str(a['ui'] != 'UiCtxAny').lower()} }},")
    o.append("]\n")
    o.append("/// Default macOS shortcuts, in file order. `action` indexes `ACTIONS`.")
    o.append(f"pub const SHORTCUTS: [ShortcutDef; {len(shortcuts)}] = [")
    o += [f"    ShortcutDef {{ action: {c}u16, seq: {q(s)} }}," for c, s in shortcuts]
    o.append("]\n")
    o.append("/// The application menu, flattened depth first.")
    o.append(f"pub const MENU: [MenuDef; {len(menu)}] = [")
    o += [f"    MenuDef {{ depth: {d}u8, kind: .{kind[k]}, action: {ix(c) if k == 'item' else 0xFFFF}u16, title: {q(t)} }}," for d, k, c, t in menu]
    o.append("]\n")
    for name, bar in [("NOTE_INPUT_BAR", note_bar), ("PLAYBACK_BAR", play_bar)]:
        o.append(f"pub const {name}: [BarDef; {len(bar)}] = [")
        o += [f"    BarDef {{ action: {ix(c) if c else 0xFFFF}u16, shown: {str(s).lower()} }}," for c, s in bar]
        o.append("]\n")
    # Icons drawn outside of actions.
    for name in ["EYE_OPEN", "EYE_CLOSED", "SMALL_ARROW_RIGHT", "SMALL_ARROW_DOWN", "ARROW_UP", "ARROW_DOWN", "DELETE_TANK", "PLUS",
                 "SEARCH", "SETTINGS_COG", "CLOSE_X_ROUNDED", "MUTE", "SOLO", "TICK_RIGHT_ANGLE"]:
        o.append(f"pub const ICON_{name}: u32 = 0x{icons[name]:X}u32")
    o.append("")
    o += [theme(name) for name in ("light", "dark", "high_contrast_white", "high_contrast_black")]
    (ROOT / "app/studio/tables_gen.blood").write_text("\n".join(o))
    print(f"{len(actions)} actions, {len(shortcuts)} shortcuts, {len(menu)} menu rows, {len(note_bar)}+{len(play_bar)} bar items")


main()
