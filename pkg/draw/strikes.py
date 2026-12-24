"""Generate single-phase grayscale strikes from the bundled fonts on macOS.

    uv run --with PySide6-Essentials==6.10.2 pkg/draw/strikes.py

QCoreTextFontEngine applies stem darkening when filling the glyph cache.
Above 33 ppem the cache has one horizontal phase, through Qt's 64 px
cutoff. Store tight 8-bit masks, not pen colors, positions or advances.
"""
from pathlib import Path
import struct
import zlib

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QGlyphRun, QGuiApplication, QImage, QPainter, QRawFont

FONTS = Path(__file__).parent / 'fonts'
FACES = ('Edwin-Roman.otf', 'Edwin-Italic.otf', 'FreeSerif.ttf', 'FreeSerifItalic.ttf')
WESTERN = ''.join(chr(i) for i in range(32, 256) if not 127 <= i < 160) + 'ŒœŠšŽžŸƒ–—‘’“”‚„†‡•…‰‹›€™−♭♮♯ﬀﬁﬂﬃﬄ'
SIZES = range(34, 65)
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
    # Sorted (glyph ID, byte offset) directory followed by cropped masks.
    directory = bytearray(struct.pack('>H', len(gids)))
    data = bytearray()
    for gid in gids:
        directory.extend(struct.pack('>HI', gid, 2 + 6*len(gids) + len(data)))
        data.extend(mask(font, gid))
    assert mask(font, gids[10]) == mask(font, gids[10], 0.75)
    return zlib.compress(directory + data, 9)


def generate(name):
    font = QRawFont(str(FONTS / name), 64)
    assert font.isValid()
    header = bytearray(b'MSG1' + bytes(font.fontTable('head'))[8:12])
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
