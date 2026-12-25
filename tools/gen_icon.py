#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""The app's icon as SVG, drawn anew: a treble clef on a red sheet with staff lines, for `tools/app.sh`. The clef is the outline of Leland's
(SIL Open Font License) in an SVG that bscore writes:  bscore -o S.svg SCORE; tools/gen_icon.py S-1.svg app/studio/icon.svg
The icon of its documents, a sheet with the app's icon on it:  tools/gen_icon.py --document app/studio/icon.svg app/studio/document.svg"""
import re, sys
if sys.argv[1] == '--document':
    inner = re.search(r'<svg[^>]*>(.*)</svg>', open(sys.argv[2]).read(), re.S)[1]
    open(sys.argv[3], 'w').write(f'''<svg xmlns="http://www.w3.org/2000/svg" width="1024" height="1024" viewBox="0 0 1024 1024"><path fill="#fff" stroke="#b9b4b0" stroke-width="8" stroke-linejoin="round" d="M172 60h470l210 210v694H172z"/><path fill="#e9e5e2" stroke="#b9b4b0" stroke-width="8" stroke-linejoin="round" d="M642 60v210h210z"/><g transform="translate(212 340) scale(.586)">{inner}</g></svg>
''')
    sys.exit()
line = next(l for l in open(sys.argv[1]) if 'class="Clef"' in l)
d = re.search(r' d="([^"]+)"', line)[1]
n = [float(x) for x in re.findall(r'-?\d+(?:\.\d+)?', d)]
xs, ys = n[::2], n[1::2]
S = 690 / (max(ys) - min(ys))
x, y = 512 - S * (min(xs) + max(xs)) / 2, 512 - S * (min(ys) + max(ys)) / 2
lines = ''.join(f'<rect x="100" y="{y0 - 5}" width="824" height="10" fill="#fff" fill-opacity=".35"/>' for y0 in (332, 422, 512, 602, 692))
open(sys.argv[2], 'w').write(f'''<svg xmlns="http://www.w3.org/2000/svg" width="1024" height="1024" viewBox="0 0 1024 1024"><defs><linearGradient id="g" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#c8263c"/><stop offset="1" stop-color="#7d0f22"/></linearGradient><clipPath id="c"><rect x="100" y="100" width="824" height="824" rx="185"/></clipPath></defs><g clip-path="url(#c)"><rect x="100" y="100" width="824" height="824" fill="url(#g)"/>{lines}</g><path fill="#fff" transform="translate({x:.2f} {y:.2f}) scale({S:.4f})" d="{d}"/></svg>
''')
