# SPDX-License-Identifier: MIT
"""Compare the ink of outlines in score SVGs, including glyphs with counters."""
from itertools import pairwise
import math
import xml.etree.ElementTree as ET


def pages(folder, score):
    files = {}
    for path in folder.glob(f"{score.stem}-*.svg"):
        number = path.stem.rsplit("-", 1)[1]
        if number.isdecimal():
            files[int(number)] = ET.parse(path).getroot()
    if not files or sorted(files) != list(range(1, len(files)+1)):
        raise ValueError(f"incomplete SVG pages for {score.name}")
    return files


def contours(node, stroke=False):
    # The SVG writer emits absolute points and cubic outlines. Keep the
    # hole in a flat separate from its outside contour.
    if "points" in node.attrib:
        (x, y), (u, v) = (tuple(map(float, p.split(","))) for p in node.attrib["points"].split())
        if stroke:
            return [[(x, y), (u, v)]]
        if u != x:
            raise ValueError("expected a vertical stroke")
        r = float(node.attrib["stroke-width"]) / 2
        return [[(x-r, y), (x+r, y), (x+r, v), (x-r, v), (x-r, y)]]
    paths = []
    tokens = iter(node.attrib["d"].split())
    for token in tokens:
        op = token[0]
        p = tuple(map(float, token[1:].split(",")))
        if op == "M":
            paths.append([p])
        elif op == "L":
            paths[-1].append(p)
        elif op == "C":
            q, end = (tuple(map(float, next(tokens).split(","))) for _ in range(2))
            axes = list(zip(paths[-1][-1], p, q, end))
            for step in range(1, 33):
                t = step / 32
                u = 1 - t
                paths[-1].append(tuple(a*u**3 + 3*b*u*u*t + 3*c*u*t*t + d*t**3 for a, b, c, d in axes))
        else:
            raise ValueError(f"unexpected SVG operation {op}")
    if stroke:
        return paths
    for path in paths:
        if path[-1] != path[0]:
            path.append(path[0])
    return paths


def stroke_outline(node):
    """Follow a smooth open path on both sides, including its square end caps."""
    path, = contours(node, stroke=True)
    radius = float(node.attrib["stroke-width"]) / 2
    left, right = [], []
    for i, (x, y) in enumerate(path):
        a, b = path[max(i-1, 0)]
        c, d = path[min(i+1, len(path)-1)]
        scale = radius / math.hypot(c-a, d-b)
        dx, dy = (c-a)*scale, (d-b)*scale
        if node.get("stroke-linecap") == "square":
            if i == 0:
                x, y = x-dx, y-dy
            if i == len(path)-1:
                x, y = x+dx, y+dy
        left.append((x-dy, y+dx))
        right.append((x+dy, y-dx))
    return left + right[::-1] + [left[0]]


class Ink:
    def __init__(self, node, *, stroke=False):
        self.paths = [stroke_outline(node)] if stroke else contours(node)
        xs, ys = zip(*(p for path in self.paths for p in path))
        self.box = min(xs), min(ys), max(xs), max(ys)

    def contains(self, p):
        x, y = p
        return sum((a > y) != (b > y) and x < u + (y-a)*(v-u)/(b-a)
                   for path in self.paths for (u, a), (v, b) in pairwise(path)) % 2

    def meets(self, other):
        x, y, u, v = self.box
        a, b, c, d = other.box
        if u < a or c < x or v < b or d < y:
            return False
        if self.contains(other.paths[0][0]) or other.contains(self.paths[0][0]):
            return True
        for path in self.paths:
            for p, q in pairwise(path):
                for line in other.paths:
                    for r, s in pairwise(line):
                        if side(p, q, r)*side(p, q, s) < 0 and side(r, s, p)*side(r, s, q) < 0:
                            return True
        return False


def side(p, q, r):
    return (q[0]-p[0])*(r[1]-p[1]) - (q[1]-p[1])*(r[0]-p[0])
