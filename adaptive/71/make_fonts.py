#!/usr/bin/env python3
"""Build the Real HP 71B fonts using Nonpareil's tools and freetype-py.

    python3 make_fonts.py /path/to/nonpareil/tools
"""
import sys
from copy import deepcopy
from ctypes import byref, c_short, c_ubyte
from pathlib import Path
from tempfile import TemporaryDirectory

from fontTools.misc.roundTools import otRound
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont
from freetype import FT_Outline, FT_Outline_EmboldenXY, FT_Vector

import layout
from make_face import FONT_FILES, HERE, MEDIUM_LETTERS, lettering


def widen(font, factor, *, keycap_colon=True):
    cmap, glyf, hmtx = font.getBestCmap(), font['glyf'], font['hmtx']
    narrow_marks = set(".,:;'^=") | {'″', '\ue114', '\ue100', '\ue101', '\ue122', '\ue123'}
    if not keycap_colon:
        narrow_marks.remove(':')
    marks = {cmap[ord(ch)] for ch in narrow_marks if ord(ch) in cmap}
    caret = cmap[ord('^')]
    keycaps = {name for cp, name in cmap.items() if 0xE000 <= cp <= 0xF8FF}
    for name in set(cmap.values()):
        glyph = glyf[name]
        magnify = 1
        if name in marks:
            # Keep tiny punctuation's em box near its cap, even when fitting
            # by ink. The uniform enlargement cancels when it is laid out.
            magnify = max(1, font['head'].unitsPerEm * .64 / (glyph.yMax - glyph.yMin))
        xscale = magnify * (1 if name in keycaps else factor)
        if name == caret:
            xscale *= 1.35
        if glyph.numberOfContours:
            # Nonpareil's OTF conversion flattens contours into simple TT glyphs.
            assert not glyph.isComposite(), name
            glyph.coordinates.scale((xscale, magnify))
            if name in marks:
                # Centre the mark at half cap height, since ink fitting chooses
                # its actual position on the key.
                cap = glyf[cmap[ord('H')]].yMax
                glyph.coordinates.translate((0, (cap - magnify * (glyph.yMin + glyph.yMax)) / 2))
            glyph.coordinates.toInt()
        advance, bearing = hmtx[name]
        hmtx[name] = otRound(advance * xscale), otRound(bearing * xscale)


def adapt_punctuation(font):
    """Draw the 71B's round punctuation and straight single/double quotes."""
    cmap = font.getBestCmap()
    glyf, hmtx = font['glyf'], font['hmtx']
    point, bullet = cmap[ord('.')], cmap[ord('•')]
    glyf[point], hmtx[point] = deepcopy(glyf[bullet]), hmtx[bullet]
    comma = cmap[ord(',')]
    # A rounded head flows into a tapered tail. Use the original head width
    # and keep the original advance and descender.
    old = glyf[comma]
    x, width = old.xMin, old.xMax - old.xMin
    bottom = old.yMin
    pen = TTGlyphPen(None)
    pen.moveTo((x + width, width / 2))
    pen.qCurveTo((x + width, bottom / 2), (x, bottom))
    pen.lineTo((x, bottom + width / 2))
    pen.qCurveTo((x + width * .55, bottom * .40), (x + width * .60, 10))
    pen.qCurveTo((x + width * .56, 0), (x, 0), (x, width / 2))
    pen.qCurveTo((x, width), (x + width / 2, width))
    pen.qCurveTo((x + width, width), (x + width, width / 2))
    pen.closePath()
    glyf[comma] = pen.glyph()
    glyf[comma].recalcBounds(glyf)
    for ch, stems, stroke in (("'", (80,), 310), ('″', (80, 540), 205)):
        name = cmap[ord(ch)]
        pen = TTGlyphPen(None)
        for x in stems:
            pen.moveTo((x, 0))
            pen.lineTo((x + stroke, 0))
            pen.lineTo((x + stroke, 1000))
            pen.lineTo((x, 1000))
            pen.closePath()
        glyf[name] = pen.glyph()
        glyf[name].recalcBounds(glyf)
        hmtx[name] = stems[-1] + stroke + 80, stems[0]

    thin_space, space = cmap[0x2009], cmap[ord(' ')]
    hmtx[thin_space] = otRound(hmtx[space][0] / 2), 0


def thicken_comparisons(font):
    """Thicken the bold angle marks within their existing ink bounds."""
    cmap, glyf = font.getBestCmap(), font['glyf']
    for ch in '<>':
        name = cmap[ord(ch)]
        glyph = glyf[name]
        tip, ends = (glyph.xMin, glyph.xMax) if ch == '<' else (glyph.xMax, glyph.xMin)
        center = (glyph.yMin + glyph.yMax) / 2
        points = [(ends, glyph.yMin), (tip, center - 53), (tip, center + 53),
                  (ends, glyph.yMax), (ends, glyph.yMax - 175),
                  (tip + (ends - tip) * .40, center), (ends, glyph.yMin + 175)]
        if ch == '>':
            points.reverse()
        pen = TTGlyphPen(None)
        pen.moveTo(points[0])
        for point in points[1:]:
            pen.lineTo(point)
        pen.closePath()
        glyf[name] = pen.glyph()
        glyf[name].recalcBounds(glyf)


def mirror_annunciator_arrows(font):
    """Keep the left arrow's length and breadth and give both arrows the same outline."""
    cmap, glyf, hmtx = font.getBestCmap(), font['glyf'], font['hmtx']
    left, right = (cmap[ord(ch)] for ch in '\ue10b\ue108')
    outline = glyf[left]
    low, high = outline.xMin, outline.xMax
    bottom, top = outline.yMin, outline.yMax
    center = otRound((top + bottom) / 2)
    half_tail = otRound((top - bottom) / 6)
    shoulder = otRound((low + high) / 2)
    points = [(low, center), (shoulder, top), (shoulder, center + half_tail),
              (high, center + half_tail), (high, center - half_tail),
              (shoulder, center - half_tail), (shoulder, bottom)]
    reflection = [(low + high - x, y) for x, y in reversed(points)]
    for name, vertices in ((left, points), (right, reflection)):
        pen = TTGlyphPen(None)
        pen.moveTo(vertices[0])
        for point in vertices[1:]:
            pen.lineTo(point)
        pen.closePath()
        glyf[name] = pen.glyph()
        glyf[name].recalcBounds(glyf)
        hmtx[name] = hmtx[left]


def medium_weight(font):
    """Thicken selected regular outlines while preserving their advances."""
    cmap, glyf, hmtx = font.getBestCmap(), font['glyf'], font['hmtx']
    for ch in MEDIUM_LETTERS:
        name = cmap[ord(ch)]
        glyph = glyf[name]
        coords = glyph.coordinates
        points = (FT_Vector * len(coords))(*(FT_Vector(x, y) for x, y in coords))
        tags = (c_ubyte * len(coords))(*(flag & 1 for flag in glyph.flags))
        ends = (c_short * glyph.numberOfContours)(*glyph.endPtsOfContours)
        outline = FT_Outline(len(ends), len(points), points, tags, ends, 0)
        strength = 30
        if FT_Outline_EmboldenXY(byref(outline), strength, strength):
            raise ValueError(f'cannot embolden {name}')
        before = glyph.xMin
        for i, point in enumerate(points):
            coords[i] = point.x - strength // 2, point.y - strength // 2
        glyph.recalcBounds(glyf)
        advance, bearing = hmtx[name]
        hmtx[name] = advance, bearing + glyph.xMin - before


def save(font, weight):
    style = weight.title()
    values = {
        1: 'Nonpareil Heros 71B Medium' if weight == 'medium' else 'Nonpareil Heros 71B',
        2: 'Bold' if weight == 'bold' else 'Regular',
        3: f'Nonpareil Heros 71B {style} subset',
        4: f'Nonpareil Heros 71B {style}',
        6: f'NonpareilHeros71B-{style}',
        10: 'TeX Gyre Heros 2.004 subset with widened lettering, rounded punctuation '
            'and Eric Rechlin keycap symbols.',
        16: 'Nonpareil Heros 71B',
        17: style,
    }
    for record in font['name'].names:
        if record.nameID in values:
            record.string = values[record.nameID]
    font.save(Path(HERE) / FONT_FILES[weight])


# These legends are drawn by FACE.C and are outside the .face inventory.
NAVIGATION_HINTS = 'Esc: ATTN Ctrl-Del: -LINE Ctrl-Enter: CMDS Home: End: PgUp: PgDn: |'


def main(tools):
    sys.path.insert(0, str(tools))
    import face_fonts
    import subset_face_fonts

    truetype = face_fonts.truetype

    def with_double_quote(bold):
        tt = truetype(bold)
        quote = tt.getBestCmap()[ord('"')]
        for table in tt['cmap'].tables:
            if table.isUnicode():
                table.cmap[ord('″')] = quote
        return tt

    face_fonts.truetype = with_double_quote
    # The subsetter reads the font names and used characters from .face
    # statements. Build that inventory directly, before the fitted face.
    with TemporaryDirectory() as tmp:
        inventory = Path(tmp) / 'inventory.face'
        text = [
            f'font {weight} "{FONT_FILES[weight]}"' for weight in ('regular', 'bold')
        ]
        text += [f'text 0 0 20 white center "{ch}"' for ch in sorted(lettering())]
        inventory.write_text('\n'.join(text) + '\n', encoding='utf-8')
        sys.argv = [sys.argv[0], str(inventory)]
        subset_face_fonts.main()
        for weight, widen_by in (('regular', 1.10), ('bold', 1.14)):
            tt = TTFont(Path(tmp) / FONT_FILES[weight], recalcTimestamp=False)
            adapt_punctuation(tt)
            if weight == 'bold':
                thicken_comparisons(tt)
                mirror_annunciator_arrows(tt)
            widen(tt, widen_by)
            if weight == 'bold':
                save(tt, weight)
            else:
                medium_weight(tt)
                tt['OS/2'].usWeightClass = 500
                save(tt, 'medium')

        inventory.write_text(text[0] + '\n' + '\n'.join(text[2:]) +
                             f'\ntext 0 0 20 white center "{NAVIGATION_HINTS}"\n', encoding='utf-8')
        subset_face_fonts.main()
        tt = TTFont(Path(tmp) / FONT_FILES['regular'], recalcTimestamp=False)
        adapt_punctuation(tt)
        # Navigation labels use the normal Heros colon at the label size.
        widen(tt, 1.10, keycap_colon=False)
        save(tt, 'regular')


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(Path(sys.argv[1]).resolve())
    layout.finish()
