# SPDX-License-Identifier: MIT
"""Generate grayscale strikes from the bundled fonts on macOS.

    uv run --with PySide6-Essentials==6.10.2 pkg/draw/strikes.py

QCoreTextFontEngine applies stem darkening when filling the glyph cache.
Sample QFontEngine::subPixelPositionFor at every 26.6 fraction. The
resulting CoreText masks have fewer distinct phases than Qt's cache keys.
Store tight 8-bit masks, not pen colors, positions or advances.
"""
from pathlib import Path
import struct
import zlib

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QGlyphRun, QGuiApplication, QImage, QPainter, QRawFont

FONTS = Path(__file__).parent / 'fonts'
FACES = ('Edwin-Roman.otf', 'Edwin-Italic.otf', 'FreeSerif.ttf', 'FreeSerifItalic.ttf')
# Basic Latin, Latin-1 and Latin Extended-A, plus common score symbols.
WESTERN = ''.join(chr(i) for i in range(32, 0x180) if not 127 <= i < 160) + 'ƒ–—‘’“”‚„†‡•…‰‹›€™−♭♮♯ﬀﬁﬂﬃﬄ'
SIZES = range(2, 65)  # At 1 px even the phase count depends on the initial glyph.
INVERT = bytes(reversed(range(256)))


def mask(font, gid, phase=0):
    run = QGlyphRun()
    run.setRawFont(font)
    run.setGlyphIndexes([gid])
    run.setPositions([QPointF(32 + phase, 80)])
    im = QImage(160, 112, QImage.Format_ARGB32_Premultiplied)
    im.fill(Qt.white)
    with QPainter(im) as painter:
        painter.setRenderHint(QPainter.TextAntialiasing)
        painter.drawGlyphRun(QPointF(), run)
    alpha = bytes(im.bits()[::4]).translate(INVERT)
    if not alpha.strip(b'\0'):
        return bytes(4)
    y = (len(alpha) - len(alpha.lstrip(b'\0'))) // im.width()
    end = (len(alpha.rstrip(b'\0')) - 1) // im.width() + 1
    rows = [alpha[i*im.width():(i+1)*im.width()] for i in range(y, end)]
    x = im.width() - max(len(row.lstrip(b'\0')) for row in rows)
    right = max(len(row.rstrip(b'\0')) for row in rows)
    assert x and y and right < im.width() and end < im.height()
    return struct.pack('>bbBB', x - 32, y - 80, right - x, len(rows)) + b''.join(row[x:right] for row in rows)


def strike(font):
    gids = sorted(set(font.glyphIndexesForString(WESTERN)) - {0})
    # A is distinct at each transition, including the extra phase at
    # 63/64. Don't shift phase zero for that one: the glyph cache can
    # clip its rightmost column. Above 33 ppem there's just one mask.
    probe = font.glyphIndexesForString('A')[0]
    phases = []
    directory = bytearray()
    prev = None
    for i in range(64):
        sample = mask(font, probe, i/64)
        if sample != prev:
            phases.append(i/64)
            prev = sample
        directory.append(len(phases) - 1)
    # Sorted (glyph ID, one offset per phase) followed by cropped masks.
    directory.extend(struct.pack('>H', len(gids)))
    base = len(directory) + (2 + 4*len(phases))*len(gids)
    data = bytearray()
    for gid in gids:
        directory.extend(struct.pack('>H', gid))
        for phase in phases:
            directory.extend(struct.pack('>I', base + len(data)))
            data.extend(mask(font, gid, phase))
    return zlib.compress(directory + data, 9)


def generate(name):
    font = QRawFont(str(FONTS / name), 64)
    assert font.isValid()
    header = bytearray(b'MSG2' + bytes(font.fontTable('head'))[8:12])
    data = bytearray()
    base = len(header) + 4*(len(SIZES)+1)
    for size in SIZES:
        font.setPixelSize(size)
        header.extend(struct.pack('>I', base + len(data)))
        data.extend(strike(font))
    header.extend(struct.pack('>I', base + len(data)))
    print(name, len(data))
    (FONTS / (name + '.strikes')).write_bytes(header + data)


if __name__ == '__main__':
    # Like Studio's export, request black-on-white smoothing independently
    # of the desktop appearance (QCoreTextFontEngine::imageForGlyph).
    app = QGuiApplication(['strikes', '-platform', 'offscreen'])
    assert app.styleHints().colorScheme() != Qt.ColorScheme.Dark
    for face in FACES:
        generate(face)
