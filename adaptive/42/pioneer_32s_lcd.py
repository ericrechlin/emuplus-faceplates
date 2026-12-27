"""Outlines for the independently controlled annunciators of the HP 32S."""

from fontTools.misc.transform import Identity
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.cu2quPen import Cu2QuPen
from fontTools.pens.recordingPen import RecordingPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.svgLib.path import parse_path
from fontTools.ttLib import TTFont

from make_42s import ANN_PATHS
from make_face import FONTS, HERE, coords, font
from make_fonts import outline, set_glyph

TEXT = {
    13: 'BEGIN', 17: 'A..Z', 18: 'PRGM', 26: 'INPUT', 31: '0', 32: '1',
    36: '2', 38: '3', 41: 'G', 42: 'RAD', 48: 'HEX', 52: 'OCT', 58: 'BIN',
}
ARROW = 'M 0 12 H 67 V 0 L 99 15 L 67 30 V 18 H 0 Z'
PATHS = {
    'minus': 'M 0 0 H 40 V 12 H 0 Z',
    'up': 'M 0 40 L 18 0 L 36 40 Z',
    'down': 'M 0 0 H 36 L 18 40 Z',
    'chevron': 'M 0 0 L 19 13 L 38 0 V 24 L 19 69 L 0 24 Z',
    'tail': 'M 0 23 Q 6 11 9 2 Q 14 6 20 0 Q 16 17 0 23 Z',
    'dot': 'M 7.5 0 A 7.5 8.5 0 1 1 7.5 17 A 7.5 8.5 0 1 1 7.5 0 Z',
    'shift': ANN_PATHS[2],
    'battery': ANN_PATHS[5],
    'right': ARROW,
    'left': 'M 99 12 H 32 V 0 L 0 15 L 32 30 V 18 H 99 Z',
    'warning': 'M 0 70 L 40.5 0 L 81 70 Z M 36 17 V 51 H 45 V 17 Z '
               'M 40.5 56 A 5 5 0 1 0 40.5 66 A 5 5 0 1 0 40.5 56 Z',
}
SYMBOLS = {
    1: 'minus', 2: 'down', 6: 'up', 7: 'left', 8: 'shift', 27: 'warning',
    43: 'battery', 53: 'right',
    **dict.fromkeys((3, 11, 23, 37, 47, 57), 'chevron'),
    **dict.fromkeys((4, 9, 14, 19, 24, 29, 34, 39, 44, 49, 54, 59), 'tail'),
    **dict.fromkeys((5, 10, 15, 20, 25, 30, 35, 40, 45, 50, 55, 60), 'dot'),
}
UNUSED = {16, 21, 22, 28, 33, 46, 51, 56}
# Destination boxes use the same uniform anchor for both angular segments.
ANGLE_OFFSET = (670, 12)
ANGLE_WIDTH = 120
# The 32SII has the narrower of the two dual-shift LCD apertures.
DUAL_SHIFT_LCD_WIDTH = 58


def record_text(text):
    tt = font('bold')
    glyphs = tt.getGlyphSet()
    cmap = tt.getBestCmap()
    recording = RecordingPen()
    advance = 0
    for letter in text:
        glyph = glyphs[cmap[ord(letter)]]
        glyph.draw(TransformPen(recording, Identity.translate(advance, 0)))
        advance += glyph.width
    return recording


def draw_annunciators(face, blocks, lx, ly, filename, *, text=TEXT, symbols=SYMBOLS,
                      paths=PATHS, placement=None, angle=(*ANGLE_OFFSET, ANGLE_WIDTH, 6, 25, 37, 73)):
    assert {code for code, _ in blocks} == symbols.keys() | text.keys() | UNUSED
    tt = TTFont(HERE / 'real28s-xl' / FONTS['regular'])
    cap = outline(tt, 'H')[0].yMax
    units = 40
    size = tt['head'].unitsPerEm / units
    for code, block in blocks:
        if code in UNUSED:
            continue
        x, y = coords(block, 'Offset')
        w, h = coords(block, 'Size')
        if code in text:
            label = text[code]
            recording = record_text(label)
            margin = 7 if len(label) > 1 else 3
            width, height = w - 2 * margin, min(h - 3, 34)
            invert = True
        else:
            recording = RecordingPen()
            symbol = symbols[code]
            shape = paths[symbol]
            if isinstance(shape, str):
                parse_path(shape, recording)
            else:
                shape.replay(recording)
            width, height = w - 2, h - 2
            invert = False
        offset = 0
        if code == 32:
            # The narrow 1 sits two pixels left of the center of its KML
            # cell in the scan. Keep the same stem weight as the other flags.
            offset, width = 3, 14
        elif code in (41, 42):
            x, y, w, gx, gw, rx, rw = angle
            offset, width = (gx, gw) if code == 41 else (rx, rw)

        bounds = BoundsPen(None)
        recording.replay(bounds)
        left, bottom, right, top = bounds.bounds
        if symbols.get(code) in ('left_shift', 'right_shift'):
            aspect = (right - left) / (top - bottom)
            width = DUAL_SHIFT_LCD_WIDTH
            height = width / aspect
        elif symbols.get(code) == 'shift':
            width, height = 80, 30  # Single-shift sprite ink in the 22S and 32S scans.
        if invert:
            bottom, top = top, bottom
        fit = (Identity.translate(offset * units, (cap + height * units) / 2)
               .scale(width * units / (right - left), -height * units / (top - bottom))
               .translate(-left, -bottom))
        pen = TTGlyphPen(None)
        recording.replay(Cu2QuPen(TransformPen(pen, fit), 1))
        char = chr(0xe180 + code)
        advance = w if offset else width
        set_glyph(tt, char, pen.glyph(), (round(advance * units), round(offset * units)))
        if placement and code in placement:
            x, y, w, h = placement[code]
        face.add(f'annunciator {code} {lx+x} {ly+y} {w} {h} {size:g} "{char}"')
    tt.recalcTimestamp = False
    tt.save(filename)
