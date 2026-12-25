# SPDX-License-Identifier: MIT
"""tools/pixdiff.py DIR_A DIR_B: count the pixels that differ between same-named grey PGM pages (pdftoppm -gray).
Prints the total; exit 2 if the page lists, sizes or formats differ. Used by compare.sh's `drawdata` leeway."""
import os, sys
import numpy as np

def pgm(path):
    with open(path, 'rb') as f:
        data = f.read()
    parts, pos = [], 0
    while len(parts) < 4:  # magic, width, height, maxval, with comments and whitespace between
        while data[pos:pos + 1].isspace(): pos += 1
        if data[pos:pos + 1] == b'#':
            pos = data.index(b'\n', pos) + 1; continue
        end = pos
        while not data[end:end + 1].isspace(): end += 1
        parts.append(data[pos:end]); pos = end
    if parts[0] != b'P5' or parts[3] != b'255': sys.exit(2)
    w, h = int(parts[1]), int(parts[2])
    return np.frombuffer(data, np.uint8, w * h, pos + 1).reshape(h, w)

a, b = sys.argv[1], sys.argv[2]
pages = sorted(os.listdir(a))
if not pages or pages != sorted(os.listdir(b)): sys.exit(2)
total = 0
for p in pages:
    x, y = pgm(os.path.join(a, p)), pgm(os.path.join(b, p))
    if x.shape != y.shape: sys.exit(2)
    total += int(np.count_nonzero(x != y))
print(total)
