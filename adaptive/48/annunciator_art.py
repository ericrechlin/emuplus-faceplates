"""Fit the LCD segment ink within the original sprites at all window sizes."""
from copy import deepcopy
from pathlib import Path

import layout

from fontTools.ttLib import TTFont


def size_annunciators(font, *, sx_master=False):
    # Scaling the glyph rather than its em preserves registration and works
    # even when the renderer clamps the em to its minimum readable size.
    shift_font = font if sx_master else TTFont(
        layout.view() / 'real48sx-xxxl/real48sx-adaptive-heros-regular.ttf')
    for code in range(1, 7):
        char = 0xe120 + code
        name = font.getBestCmap()[char]
        target = font['glyf'][name]
        donor = shift_font if code <= 2 else font
        glyph = deepcopy(donor['glyf'][donor.getBestCmap()[char]])
        scale = .75 * min((target.xMax-target.xMin)/(glyph.xMax-glyph.xMin),
                          (target.yMax-target.yMin)/(glyph.yMax-glyph.yMin))
        cx, cy = (target.xMin+target.xMax)/2, (target.yMin+target.yMax)/2
        origin_x, origin_y = (glyph.xMin+glyph.xMax)/2, (glyph.yMin+glyph.yMax)/2
        for i, (x, y) in enumerate(glyph.coordinates):
            glyph.coordinates[i] = round(cx+(x-origin_x)*scale), round(cy+(y-origin_y)*scale)
        glyph.recalcBounds(font['glyf'])
        font['glyf'][name] = glyph
        advance, _ = font['hmtx'][name]
        font['hmtx'][name] = advance, glyph.xMin
    if shift_font is not font:
        shift_font.close()
