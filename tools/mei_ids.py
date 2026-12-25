#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Prints an MEI file with its elements numbered in place of their ids, and without its date, for tools/compare.sh:
MuseScore makes ids up anew each time it writes a file."""
import re, sys

text = open(sys.argv[1], encoding="utf-8").read()
ids = {}
for name in re.findall(r'xml:id="([^"]*)"', text):
    ids.setdefault(name, f"i{len(ids)}")
text = re.sub(r'xml:id="([^"]*)"', lambda m: f'xml:id="{ids[m[1]]}"', text)
text = re.sub(r'(startid|endid|plist)="#([^"]*)"', lambda m: f'{m[1]}="{ids.get(m[2], "?")}"', text)
sys.stdout.write(re.sub(r'isodate="[^"]*"', 'isodate=""', text))
