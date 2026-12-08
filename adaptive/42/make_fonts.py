#!/usr/bin/env python3
"""Build the Heros subsets with the HP 28C's legends and LCD segments."""

from copy import deepcopy
from functools import lru_cache
from math import cos, radians, sin
import sys

from fontTools import subset
from fontTools.pens.cu2quPen import Cu2QuPen
from fontTools.pens.reverseContourPen import ReverseContourPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.svgLib.path import parse_path
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables._g_l_y_f import GlyphCoordinates


# Outlines in LCD design pixels based on the sprite strip and the close-up photos.
# Holes wind against the outside contours.
LCD_PATHS = {
    '\ue110': 'M 10 0 A 10 10 0 1 1 10 20 A 10 10 0 1 1 10 0 Z '
              'M 10 2.4 A 7.6 7.6 0 1 0 10 17.6 A 7.6 7.6 0 1 0 10 2.4 Z',
    '\ue111': 'M 0 15 H 34 Q 36 15 36 13 V 8 H 30 L 38 0 L 46 8 H 40 V 13 '
              'Q 40 19 34 19 H 0 Z',
    # The two outer contours and the two inner contours mirror about x=17.
    '\ue113': 'M 6 0 Q 7 -.5 8 1 Q 3 6 3.4 11 Q 3 16 8 21 Q 7 22.5 6 22 '
              'Q .8 17 .8 11 Q .8 5 6 0 Z '
              'M 11 3 Q 12 2.5 13 4 Q 9.4 7.5 9.4 11 Q 9.4 14.5 13 18 Q 12 19.5 11 19 '
              'Q 6.8 15.5 6.8 11 Q 6.8 6.5 11 3 Z '
              'M 17 8 Q 20 8 20 11 Q 20 14 17 14 Q 14 14 14 11 Q 14 8 17 8 Z '
              'M 28 0 Q 33.2 5 33.2 11 Q 33.2 17 28 22 Q 27 22.5 26 21 '
              'Q 31 16 30.6 11 Q 31 6 26 1 Q 27 -.5 28 0 Z '
              'M 23 3 Q 27.2 6.5 27.2 11 Q 27.2 15.5 23 19 Q 22 19.5 21 18 '
              'Q 24.6 14.5 24.6 11 Q 24.6 7.5 21 4 Q 22 2.5 23 3 Z',
    '\ue114': 'M 7 0 H 54 Q 55 0 55 1 V 19 Q 55 20 54 20 H 7 V 15 H 3 '
              'Q 0 15 0 12 V 8 Q 0 5 3 5 H 7 Z '
              'M 51 3 H 10 V 8 H 3.5 Q 3 8 3 9 V 11 Q 3 12 3.5 12 H 10 '
              'V 17 H 51 Z',
    '\ue116': 'M 9 0 Q 12 0 26 4 Q 33 6 29 16 Q 26 25 15 22 Q 9 20 1 17 '
              'Q -1 16 1 15 L 5 14 Q 4 8 7 3 Q 8 1 9 0 Z '
              'M 11 4 Q 8 5 8 11 Q 8 13 11 13 L 20 15 Q 23 15 23 11 '
              'Q 25 7 22 6 Z M 8 16 Q 10 19 17 20 Q 21 20 16 18 Z',
}

LEGEND_PATHS = {
    '∫': 'M 1 2 C 3 -0.5 8 -0.5 10 3 C 12 6 10 14 12 17 '
         'C 13.5 19 16 19 17.5 17 L 19 18.5 C 16 22 11 22 9 18 '
         'C 7 14.5 9 6.5 7 4 C 6 2 3.5 2 2 3.5 Z',
    '≪': 'M 11 0 L 0 7 L 11 14 L 11 11.3 L 4.3 7 L 11 2.7 Z '
         'M 22 0 L 11 7 L 22 14 L 22 11.3 L 15.3 7 L 22 2.7 Z',
    '″': 'M 0.7 0 H 2.9 V 8 H 0.7 Z M 7.1 0 H 9.3 V 8 H 7.1 Z',
}


def set_glyph(font, char, glyph, metrics=None):
    cmap = font.getBestCmap()
    name = cmap.get(ord(char), f'uni{ord(char):04X}')
    if name not in font.getGlyphOrder():
        font.setGlyphOrder(font.getGlyphOrder() + [name])
    glyf = font['glyf']
    glyf[name] = glyph
    glyph.recalcBounds(glyf)
    font['hmtx'].metrics[name] = metrics or (glyph.xMax + glyph.xMin, glyph.xMin)
    for table in font['cmap'].tables:
        if table.isUnicode():
            table.cmap[ord(char)] = name


def outline(font, char):
    name = font.getBestCmap()[ord(char)]
    return font['glyf'][name], font['hmtx'][name]


def add_path(font, char, path, scale=40, mirror=False, center_y=None):
    pen = TTGlyphPen(None)
    transform = TransformPen(pen, (-scale if mirror else scale, 0, 0, -scale, 0, 0))
    parse_path(path, Cu2QuPen(transform, 1))
    glyph = pen.glyph()
    glyph.recalcBounds(font['glyf'])
    dx = -glyph.xMin
    dy = -glyph.yMin if center_y is None else round(center_y - (glyph.yMin + glyph.yMax) / 2)
    glyph.coordinates.translate((dx, dy))
    set_glyph(font, char, glyph)


@lru_cache
def source(tools, family, model, weight=''):
    name = f'NonpareilHeros{weight}-{model}.ttf'
    return TTFont(tools.parent / 'nui' / family / model / 'adaptive' / name)


def transformed(glyph, table, transform):
    pen = TTGlyphPen(None)
    glyph.draw(TransformPen(pen, transform), table)
    return pen.glyph()


SHIFT_EM = 19.608
PRIMARY_ALPHA = '\ue11a'
MIRRORED_BACKSPACE = '\ue11c'
EXCHANGE = '\ue11d'
BUSINESS_RECIPROCAL = '\ue11e'


def add_nonpareil(font, tools):
    hp65 = source(tools, 'classic', '65')
    hp19c = source(tools, 'sting', '19c')
    hp15c = source(tools, 'voyager', '15c', '-Bold')
    hp25 = source(tools, 'woodstock', '25')
    for dest, original, tt in (
        ('→', '\ue108', hp65), ('Σ', '\ue106', hp19c), ('\ue103', '\ue103', hp15c),
        ('≤', '\ue116', source(tools, 'voyager', '15c')), ('≥', '\ue11a', hp25),
    ):
        glyph, metrics = outline(tt, original)
        set_glyph(font, dest, deepcopy(glyph), metrics)

    arrow, _ = outline(hp65, '\ue108')
    cap_height = outline(font, 'H')[0].yMax
    scale = .8 * cap_height / (arrow.xMax - arrow.xMin)
    for char, direction in (('↑', 1), ('↓', -1)):
        rotated = transformed(arrow, hp65['glyf'], (0, direction * scale, -direction * scale, 0, 0, 0))
        rotated.recalcBounds(font['glyf'])
        rotated.coordinates.translate((55 - rotated.xMin, round((cap_height - rotated.yMin - rotated.yMax) / 2)))
        rotated.recalcBounds(font['glyf'])
        set_glyph(font, char, rotated, (rotated.xMax + 55, 55))

    backspace, _ = outline(hp15c, '\ue10b')
    squeezed = transformed(backspace, hp15c['glyf'], (.8, 0, 0, 1, 0, 0))
    set_glyph(font, '←', squeezed)
    left, (advance, _) = outline(font, '←')
    right = transformed(left, font['glyf'], (-1, 0, 0, 1, left.xMin + left.xMax, 0))
    set_glyph(font, MIRRORED_BACKSPACE, right, (advance, left.xMin))

    # Compose the 12C's unemboldened x, stacked chevrons and y as one legend.
    hp12c = source(tools, 'voyager', '12c')
    pen = TTGlyphPen(None)
    advance = 0
    for char in '\ue103\ue102\ue104':
        glyph, (step, _) = outline(hp12c, char)
        glyph.draw(TransformPen(pen, (1, 0, 0, 1, advance, 0)), hp12c['glyf'])
        advance += step
    set_glyph(font, EXCHANGE, pen.glyph(), (advance, 70))

    x, _ = outline(hp15c, '\ue103')
    x_height = x.yMax - x.yMin
    scale = (outline(font, 'x')[0].yMax - outline(font, 'x')[0].yMin) / x_height
    set_glyph(font, '\ue118', transformed(x, hp15c['glyf'], (scale, 0, 0, scale, 0, -scale * x.yMin)))

    # Keep the 55's radical contour, remove the separate x contour, and
    # lengthen the overbar to the proportions of the 28C's shifted minus.
    radical, _ = outline(source(tools, 'classic', '55', '-Bold'), '\ue105')
    set_glyph(font, '\ue11b', deepcopy(radical), (radical.xMax + 70, radical.xMin))
    radical = deepcopy(radical)
    split = radical.endPtsOfContours[0] + 1
    radical.coordinates = GlyphCoordinates(radical.coordinates[:split])
    radical.flags = radical.flags[:split]
    radical.endPtsOfContours = radical.endPtsOfContours[:1]
    radical.numberOfContours = 1
    for i, (px, y) in enumerate(radical.coordinates):
        if px > 1000:
            radical.coordinates[i] = px + 245, y
    radical.recalcBounds(font['glyf'])
    set_glyph(font, '√', radical, (radical.xMax + 70, 70))

    # Heros 1 at the shifted legends' em, with the RealCalcs x at the same ink height.
    # Preserve the 15C slash angle and shorten its earlier ink by five percent.
    one, _ = outline(font, '1')
    slash, _ = outline(hp15c, '\ue107')
    x_scale = (one.yMax - one.yMin) / x_height
    slash_scale = .95 * (1.625 * x_height) * 15.991 / (SHIFT_EM * (slash.yMax - slash.yMin))
    pen = TTGlyphPen(None)
    one.draw(TransformPen(pen, (1, 0, 0, 1, 0, 0)), font['glyf'])
    slash_left = one.xMax + 105
    slash_right = slash_left + (slash.xMax - slash.xMin) * slash_scale
    slash.draw(TransformPen(pen, (slash_scale, 0, 0, slash_scale,
                                  slash_left - slash.xMin * slash_scale, -slash.yMin * slash_scale)), hp15c['glyf'])
    x.draw(TransformPen(pen, (x_scale, 0, 0, x_scale,
                              slash_right - 70 - x.xMin * x_scale, one.yMin - x.yMin * x_scale)), hp15c['glyf'])
    reciprocal = pen.glyph()
    set_glyph(font, '\ue117', reciprocal)
    business = deepcopy(reciprocal)
    for i in range(one.endPtsOfContours[-1] + 1):
        x, y = business.coordinates[i]
        business.coordinates[i] = (x, round(one.yMin + .88 * (y - one.yMin) + 80))
    set_glyph(font, BUSINESS_RECIPROCAL, business)


def open_delimiters(font, weight):
    for ch in '[]':
        old, (advance, bearing) = outline(font, ch)
        glyph = deepcopy(old)
        # An earlier revision doubled the bar lengths. Keep three quarters of that length.
        base, edge = (old.xMin, old.xMax) if ch == '[' else (old.xMax, old.xMin)
        for i, (x, y) in enumerate(glyph.coordinates):
            if x == edge:
                glyph.coordinates[i] = x + round((edge - base) / 2), y
        set_glyph(font, ch, glyph, (advance + round(abs(edge - base) / 2), bearing))

    # Each brace has two bowed arms with curled terminals. The arms meet
    # at a sharp nib, and the inside of the nib has a distinct notch.
    stroke = {'regular': 72, 'medium': 91, 'bold': 108}[weight]
    width = 420
    height = 930
    outline_path = (
        'M 420 7 Q 385 0 350 0 '
        'C 186 0 65 104 101 265 C 130 388 117 437 0 465 '
        'C 117 493 130 542 101 665 C 65 826 186 930 350 930 '
        'Q 385 930 420 923 '
        f'L 403 {923 - stroke} Q 378 {930 - stroke} 355 {930 - stroke} '
        f'C {181 + stroke} {930 - stroke} {77 + stroke} 798 {101 + stroke} 670 '
        f'C {124 + stroke} 566 {130 + stroke} 497 {61 + stroke} 465 '
        f'C {130 + stroke} 433 {124 + stroke} 364 {101 + stroke} 260 '
        f'C {77 + stroke} 132 {181 + stroke} {stroke} 355 {stroke} '
        f'Q 378 {stroke} 403 {7 + stroke} Z'
    )
    for ch, direction in (('{', 1), ('}', -1)):
        old, (advance, bearing) = outline(font, ch)
        pen = TTGlyphPen(None)
        # Retain Heros's baseline, height, and side bearings in each weight.
        offset = bearing if direction == 1 else bearing + width
        vertical_scale = (old.yMax - old.yMin) / height
        winding = pen if direction == 1 else ReverseContourPen(pen)
        transform = TransformPen(winding, (direction, 0, 0, -vertical_scale, offset, old.yMax))
        parse_path(outline_path, Cu2QuPen(transform, 1))
        growth = width - (old.xMax - old.xMin)
        set_glyph(font, ch, pen.glyph(), (advance + growth, bearing))


def add_asterisk(font):
    # Same unit outline as Emu71's key, rotated 90 degrees.
    pen = TTGlyphPen(None)
    points = []
    for angle in range(0, 360, 60):
        for delta, radius in ((-12, 1), (12, 1), (30, 0.30)):
            direction = radians(angle + delta + 90)
            points.append((round(320 + 300 * radius * cos(direction)),
                           round(365 + 300 * radius * sin(direction))))
    pen.moveTo(points[0])
    for p in points[1:]:
        pen.lineTo(p)
    pen.closePath()
    set_glyph(font, '*', pen.glyph(), (640, min(x for x, _ in points)))


def add_alpha_segment(font, heros_medium):
    # Extend the three points of the lower-right terminal of the key's alpha.
    original, _ = outline(heros_medium, 'α')
    glyph = deepcopy(original)
    for i, (dx, dy) in {0: (110, -72), 1: (135, -27),
                        2: (43, -27), 33: (29, -72)}.items():
        x, y = glyph.coordinates[i]
        glyph.coordinates[i] = x + dx, y + dy
    glyph.recalcBounds(font['glyf'])
    center_y = (glyph.yMin + glyph.yMax) / 2
    scale = 740 / (glyph.yMax - glyph.yMin)
    pen = TTGlyphPen(None)
    glyph.draw(TransformPen(pen, (scale, 0, 0, scale,
                                 -glyph.xMin * scale, 364.5 - center_y * scale)), font['glyf'])
    glyph = pen.glyph()
    # In the earlier revision these four points form the tapered right tail. Lift and
    # extend the terminal and give it a blunt tip, preserving the loop.
    for i, point in {0: (1008, 129), 1: (994, 14), 2: (775, 7), 33: (842, 118)}.items():
        glyph.coordinates[i] = point
    set_glyph(font, '\ue112', glyph)


def make_fonts(tools, comma_font, directory, filenames, characters):
    tools = tools.resolve()
    sys.path.insert(0, str(tools))
    import face_fonts
    import subset_face_fonts

    face_fonts.FAMILY = 'Nonpareil Heros Clamshell'
    subset_face_fonts.DESCRIPTION = (
        'TeX Gyre Heros 2.004 (GUST Font License), subset with HP 28S and 19BII legends '
        'and LCD segments and custom glyphs from Nonpareil.'
    )
    comma, comma_metrics = outline(TTFont(comma_font), ',')
    for weight, filename in filenames.items():
        style = {'regular': False, 'bold': True, 'medium': 'medium'}[weight]
        font = face_fonts.medium() if style == 'medium' else face_fonts.truetype(style)
        open_delimiters(font, weight)
        add_nonpareil(font, tools)
        set_glyph(font, '\ue119', deepcopy(comma), comma_metrics)
        for char, path in LEGEND_PATHS.items():
            scale = 51 if char == '″' else 46
            add_path(font, char, path, scale=scale, mirror=char == '∫',
                     center_y=480 if char == '″' else 364.5)
        add_path(font, '≫', LEGEND_PATHS['≪'], scale=46, mirror=True, center_y=364.5)
        add_asterisk(font)
        for char, path in {
            '∠': 'M 1 10 L 12 0 L 12 2 L 4 9 H 13 V 11 H 1 Z M 6 6 H 8 L 10 10 H 8 Z',
            '⇥': 'M 11 0 H 13 V 10 H 11 Z M 1 4 H 7 L 5 2 H 8 L 11 5 L 8 8 H 5 L 7 6 H 1 Z',
            '⇤': 'M 1 0 H 3 V 10 H 1 Z M 13 4 H 7 L 9 2 H 6 L 3 5 L 6 8 H 9 L 7 6 H 13 Z',
        }.items():
            add_path(font, char, path, scale=60, center_y=365)
        for char, path in LCD_PATHS.items():
            add_path(font, char, path, center_y=364.5)
        add_alpha_segment(font, face_fonts.medium())

        # Only the medium primary key legend uses the narrower outline.
        used = characters
        if weight == 'medium':
            alpha, (advance, bearing) = outline(font, '\ue112')
            narrow = transformed(alpha, font['glyf'], (.75, 0, 0, 1, 0, 0))
            set_glyph(font, PRIMARY_ALPHA, narrow, (round(.75 * advance), round(.75 * bearing)))
        else:
            used = characters - {PRIMARY_ALPHA}

        missing = sorted({ord(c) for c in used} - font.getBestCmap().keys())
        if missing:
            raise ValueError('Missing glyphs: ' + ', '.join(f'U+{cp:04X}' for cp in missing))
        options = subset.Options()
        options.layout_features = []
        options.hinting = False
        options.name_IDs = ['*']
        sub = subset.Subsetter(options)
        sub.populate(unicodes=sorted(map(ord, used)))
        sub.subset(font)
        subset_face_fonts.rename(font, style)
        font.recalcTimestamp = False
        font.save(directory / filename)
