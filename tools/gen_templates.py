#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Packs MuseScore's score templates for the studio: app/studio/assets/templates/{index.json,*/*.mscz}.

    tools/gen_templates.py REFERENCE/src/share/templates

`index.json` has the categories of `categories.json` in order, with the title each template shows itself with, so that
listing them opens none. The same input gives the same bytes.
"""
import json, pathlib, re, shutil, sys, zipfile
from xml.sax.saxutils import unescape

src = pathlib.Path(sys.argv[1])
out = pathlib.Path(__file__).resolve().parent.parent / "app/studio/assets/templates"
shutil.rmtree(out, ignore_errors=True)
index = []
for category in json.loads((src / "categories.json").read_text()):
    files = []
    for name in category["files"]:
        main = src / name
        text = main.read_text()
        title = unescape(re.search(r"<style>title</style>\s*<text>(.*?)</text>", text).group(1))
        path = f"{main.parent.parent.name}/{main.stem}.mscz"
        parts = [main, main.parent / "score_style.mss", main.parent / "audiosettings.json", main.parent / "viewsettings.json"]
        parts = [p for p in parts if p.exists()]
        roots = "".join(f'<rootfile full-path="{p.name}"/>' for p in parts).replace("&", "&amp;")
        (out / path).parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(out / path, "w") as z:
            def add(name, data):
                z.writestr(zipfile.ZipInfo(name), data, zipfile.ZIP_DEFLATED, 9)
            for p in parts:
                add(p.name, p.read_bytes())
            add("META-INF/container.xml", f'<?xml version="1.0" encoding="UTF-8"?><container><rootfiles>{roots}</rootfiles></container>')
        files.append({"title": title, "file": path})
    index.append({"title": category["title"], "files": files})
(out / "index.json").write_text(json.dumps(index, indent=1, ensure_ascii=False) + "\n")
print(sum(len(c["files"]) for c in index), "templates")
