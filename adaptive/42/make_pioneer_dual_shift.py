#!/usr/bin/env python3
"""Generate the dual-shift Pioneer faces and their matching Photo skins."""

import argparse
import re
import sys
from math import ceil, floor
from pathlib import Path
from shutil import copyfile
from xml.etree import ElementTree

from fontTools.misc.transform import Identity
from fontTools.pens.basePen import decomposeQuadraticSegment
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.cu2quPen import Cu2QuPen
from fontTools.pens.recordingPen import RecordingPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.svgLib.path import parse_path
from fontTools.ttLib import TTFont

from make_42s import (DEEPER_SCREEN_TONES, NEW_STYLE_GREEN_CASE,
                      HYBRID_SCREEN_TONES,
                      PlateFinish, ScreenBezel, add_compact_layout, copy_pioneer_fonts, draw_case, draw_pioneer_emblem, fit_glyph)
import layout
from make_face import (FONTS, HERE, coords, draw_triangle, font,
                       nameplate_roman_two, photo_kml_bytes, read_blocks, svg_paths, write_kml)
from make_fonts import EXCHANGE, outline, set_glyph, source
from make_pioneer_scientific import SACA_CONTRAST_LEVELS, math_legend, primary_text
from nameplate import draw_nameplate_text
from pioneer_keys import PioneerFace, side_label_left
from pioneer_32s_lcd import DUAL_SHIFT_LCD_WIDTH, PATHS, SYMBOLS, TEXT, draw_annunciators, record_text

# The 32SII case, keyboard and lettering are generated once. Every replacement
# in the second palette is a color token, including gradient endpoints.
PALETTES = {
    '32sii': ('#81767c', '#695f67', '#f4eee5', '#f4eee5', '#ff9d7b', '#b8e5ff', '#121a20'),
    '32sii-new': ('#e4dce0', '#d8d0d4', '#191719', '#a9def5', '#78c4ba', '#cfc3eb', '#4d5358'),
    '21s': ('#646168', '#5b5960', '#f4eee5', '#f4eee5', '#86d3ff', '#ffcb89', '#121a20'),
}
COLOR_NAMES = ('plate_top', 'plate_bottom', 'plate_ink', 'index', 'left_shift', 'right_shift', 'menu')

ROWS_32SII = (
    ('√x|x²|PARTS', 'e^x|10ˣ|PROB', 'LN|LOG|L.R.', 'y^x|ˣ√|x̄,ȳ', '1/x|x!|S,σ', 'Σ+|Σ−|SUMS'),
    ('STO|CMPLX|EQN', 'RCL|RND|SCRL', 'R↓|HYP|R↑', 'SIN|ASIN|π', 'COS|ACOS|%', 'TAN|ATAN|%CHG'),
    ('ENTER|LAST x|SHOW', f'{EXCHANGE}|MEM|x⋚', '+/−|MODES|(', 'E|DISP|)', '←|CLEAR|='),
    ('XEQ|GTO|FN=', '7|▼|SOLVE', '8|▲|∫', '9|ISG|DSE', '÷|x?y|x?0'),
    ('||', '4|→θ,r|→y,x', '5|→HR|→HMS', '6|→DEG|→RAD', '×|BASE|FLAGS'),
    ('||', '1|→kg|→lb', '2|→°C|→°F', '3|→cm|→in', '−|→l|→gal'),
    ('C||OFF', '0|INPUT|VIEW', '•|FDISP|/c', 'R/S|PRGM|PSE', '+|LBL|RTN'),
)
ROWS_21S = (
    ('√x|x²|x̄w', 'e^x|10ˣ|x̄,ȳ', 'LN|LOG|Sₓ,Sᵧ', 'y^x|m,b|σₓ,σᵧ', '1/x|x̂,r|ŷ,r', 'Σ+|Σ−|'),
    ('STO|→P|→R', 'RCL|π|', 'SIN|ASIN|DEG', 'COS|ACOS|RAD', 'TAN|ATAN|GRD', 'R/S|PRGM|RTN'),
    ('INPUT|SWAP|CLPRGM', '+/−|E|', '(|FIX|SCI', ')|ENG|ALL', '←|LOAD|'),
    ('XEQ|GTO|LBL', '7|▼|x≤y?', '8|▲|x=0?', '9|ABS|RND', '÷|IP|FRAC'),
    ('||', '4|RAN #|SEED', '5|%|%CHG', '6|→HR|→HMS', '×|→DEG|→RAD'),
    ('||', '1|Q\u2009(\u2009z\u2009)|zₚ', '2|Q\u2009(\u2009t\u2009)|tₚ', '3|Q\u2009(\u2009F\u2009)|Fₚ', '−|Q\u2009(\u2009χ²\u2009)|χ²ₚ'),
    ('C||OFF', '0|./,|Cn,r', '•|SHOW|Pn,r', '=|LAST|n!', '+|CLRG|CLΣ'),
)
STATS_21S = {
    42: 'Σx²', 43: 'Σy²', 44: 'Σxy', 52: 'n', 53: 'Σx', 54: 'Σy', 62: 'df1', 63: 'df2',
}
# The photo encloses just one of the paired legends on rows 1 and 3.
BACKINGS = {
    **{i: 'right' for i in range(11, 17)},
    **{i: 'left' for i in range(32, 36)},
    45: 'both', 55: 'both',
}
# Button positions, measured in ink widths of the standard shift capital M.
LEFT_SHIFT_M = {31: 1.5, 12: .5, 13: .5, 53: .5, 14: 1, 23: 1, 24: 1, 25: 1, 45: 1,
                52: 1, 62: 1, 63: 1, 64: 1, 73: 1,
                35: .5, 44: 1, 65: .5, 74: .5, 75: .5}
RIGHT_SHIFT_M = {42: 1, 45: 1, 44: .5, 74: .5, 73: .5, 31: 1, 32: 1, 34: 1, 52: 1, 53: 1, 65: 1,
                 23: .5, 24: .5, 33: .5, 35: .5,
                 62: .5, 63: .5, 64: .5, 75: .5}
ALPHA_32SII = dict(zip(
    (*range(11, 17), *range(21, 27), *range(31, 35),
     42, 43, 44, 52, 53, 54, 62, 63, 64, 72, 73, 74),
    (*'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'i', '(i)'), strict=True,
))

# LCD boxes relative to the 32SII Photo LCD origin. At 1x the minimum
# annunciator font size widens both arrows. Use the glass beside the two
# triangles to reserve an independent rectangle around each traced glyph.
SHIFT_BOXES_32SII = {
    2: (-23, 14, 36, 40), 6: (20, 14, 36, 40),
    8: (65, 7, 72, 53), 12: (141, 7, 72, 53),
}

# Measured from the 24× master, before the box or arrow has been scaled.
# A single contour draws the rounded box and the arrow-shaped cutout.
SINGLE_SHIFT = (
    'M 200 0 H 1456 C 1566.46 0 1656 89.54 1656 200 V 1024 '
    'C 1656 1134.46 1566.46 1224 1456 1224 H 1368 V 539 '
    'C 1368 480 1320 432 1261 432 H 539 L 653 318 '
    'C 690 281 690 221 653 185 C 616 148 558 148 520 185 '
    'L 165.5 538.5 L 520 892 C 558 930 616 930 653 892 '
    'C 690 856 690 796 653 759 L 539 645 H 1155 V 1224 H 200 '
    'C 89.54 1224 0 1134.46 0 1024 V 200 C 0 89.54 89.54 0 200 0 Z'
)
# shiftkey-legend.png, in the coordinates of the 729 x 502 drawing.
# The two rounded ends and the diagonal edges meet at the original point.
HOOK = ('M 570 463 V 278 C 570 246 544 220 512 220 H 251.5 L 315 156.5 '
        'C 328.3 143.2 328.3 121.2 315 107.9 C 301.7 94.6 280.65 94.6 267.35 107.9 '
        'L 118.75 256.5 L 266 404 C 279.3 417.3 300.8 417.3 314.1 404 '
        'C 327.4 390.7 327.4 369.2 314.1 355.9 L 250.5 292 H 461 '
        'C 481.4 292 498 308.6 498 329 V 463 Z')
FRAME = ('M 146 46 H 596 C 643 46 681 84 681 131 V 378 C 681 425 643 463 596 463 '
         'H 146 C 99 463 61 425 61 378 V 131 C 61 84 99 46 146 46 Z')


def shift_pair(outline, mirror_x):
    right = RecordingPen()
    parse_path(outline, TransformPen(right, (-1, 0, 0, 1, mirror_x, 0)))
    return outline, right


# The opposite windings leave the traced hook open in both the key and the LCD glyph.
SHIFT_ICONS = shift_pair(FRAME + ' ' + HOOK, 742)
SINGLE_ICONS = shift_pair(SINGLE_SHIFT, 1656)


def draw_shift_icon(face, code, cx, cy, ink, when):
    # The paired legends average 101 pixels across in the XXXL scans. The
    # frame and cutout share the key legend anchor and the original aspect.
    transform = Identity.translate(cx, cy).scale(101 / 620).translate(-371, -254.5)
    draw_path(face, SHIFT_ICONS[code == 61], transform, ink, None, when)

# Bounds of the photo's printed outlines, in design coordinates. The 32SII
# positions average the two scans to within one pixel for model lettering.
MODEL_32SII = ((152.5, 330.5, 47.5, 38.5), (202, 330.5, 48.5, 38.5), (253, 331, 50, 39))
MODEL_21S = ((152, 333, 48, 36), (209, 333, 28, 36), (250, 333, 48, 37))
RPN = ((744.5, 328, 53.5, 38), (802, 328, 53.5, 38), (853.5, 328, 59, 38))
STAT_MATH = (
    (727, 330, 35, 40), (766, 330, 31, 40), (789, 330, 36, 40), (830, 330, 31, 39),
    (851, 324, 39, 49), (884, 330, 49, 40), (930, 331, 36, 39),
    (972, 330, 31, 40), (998, 330, 40, 40),
)
GRAPH_21S = (
    'M 1040 363 H 1053 C 1073 363 1083 348 1096 330 '
    'C 1108 314 1116 308 1121 308 C 1147 308 1155 363 1191 363 '
    'H 1198 Q 1201 363 1201 367 Q 1201 370 1198 370 H 1040 Z '
    'M 1073 363 H 1140 V 330 C 1132 320 1127 315 1121 315 '
    'C 1107 315 1098 347 1073 363 Z'
)
# 21S Bert marks other than the seven Voyager digit segments.
BERT_PATHS = {
    8: PATHS['dot'],
    9: PATHS['tail'],
    10: PATHS['minus'],
    11: 'M 0 24 H 48 Q 54 24 54 18 V 13 H 41 L 57 0 L 70 13 H 60 V 19 Q 60 30 50 30 H 0 Z',
    14: 'M 0 0 H 14 V 13 H 0 Z M 0 28 H 14 V 41 H 0 Z',
    17: PATHS['battery'],
}
BERT_TEXT = {15: 'PEND', 16: 'BEGIN', 18: 'G', 19: 'RAD', 20: 'HEX', 21: 'OCT', 22: 'BIN', 23: 'PRGM'}


def draw_path(face, drawing, transform, ink, anchor, when=''):
    path = RecordingPen()
    pen = TransformPen(path, transform)
    if isinstance(drawing, str):
        parse_path(drawing, pen)
    else:
        drawing.replay(pen)
    ops = {'moveTo': 'M', 'lineTo': 'L', 'qCurveTo': 'Q', 'curveTo': 'C'}
    def commands():
        for op, points in path.value:
            if op == 'qCurveTo':
                yield from (('Q', segment) for segment in decomposeQuadraticSegment(points))
            elif op in ops:
                yield ops[op], points

    face.path(commands(), ink, anchor, when)


def case_geometry(face, name, is_21s, green=False):
    screen_bezel = ScreenBezel.HYBRID if is_21s else ScreenBezel.DEEPER
    screen_tones = HYBRID_SCREEN_TONES if is_21s else DEEPER_SCREEN_TONES
    green_case = dict(case_color=NEW_STYLE_GREEN_CASE) if green else {}
    draw_case(face, name, bezel='plate_top plate_bottom', rim='#575157 #625b65',
              plate_lift=136 if is_21s else 0, top_row=None, screen_bezel=screen_bezel,
              screen_tones=screen_tones, finish=PlateFinish.UPPER, **green_case)
    face.add('compact-group nameplate')
    if is_21s:
        svg = ElementTree.parse(HERE / 'hp-logo-1979-wordmark.svg').getroot()
        transform = Identity.translate(149, 169).scale(.54, .55)
        with face.artwork(face.panel_left, 210, 'emblem'):
            for commands in svg_paths(svg, transform):
                path = RecordingPen()
                path.value = list(commands)
                draw_path(face, path, Identity, 'plate_ink', (345, 210))
        with face.model_number():
            for label, bounds in zip('21S', MODEL_21S, strict=True):
                draw_nameplate_text(face, label, *bounds, 'plate_ink', style='pioneer')
        with face.description():
            for label, bounds in zip('STAT/MATH', STAT_MATH, strict=True):
                draw_nameplate_text(face, label, *bounds, 'plate_ink', style='pioneer-subtitle')
            draw_path(face, GRAPH_21S, Identity, 'plate_ink', (1121, 342))
    else:
        draw_pioneer_emblem(face)
        with face.model_number():
            for label, bounds in zip('32S', MODEL_32SII, strict=True):
                draw_nameplate_text(face, label, *bounds, 'plate_ink', style='pioneer')
            nameplate_roman_two(face, 312.5, 331, 'plate_ink', scale=1.86)
        with face.description():
            for label, bounds in zip('RPN', RPN, strict=True):
                draw_nameplate_text(face, label, *bounds, 'plate_ink', style='pioneer-rpn')
            draw_nameplate_text(face, 'SCIENTIFIC', 933.5, 327, 270, 40, 'plate_ink', style='pioneer-caption')
    face.add('compact-group none')


# All shift lettering uses one cap height, width ratio and weight. Individual
# math symbols use fixed boxes to keep their original proportions and alignment.
SHIFT_HEIGHT = 26
SHIFT_SCALE = SHIFT_HEIGHT / 31
SHIFT_X_SCALE = SHIFT_SCALE * .9
SHIFT_GAP = 14
SHIFT_SPACES = {' ': 10, '\u2009': 5}
SHIFT_SYMBOLS = {
    'x': (26, 25, 23, 2), 'y': (26, 25, 26, 3), 'σ': (28, 27, 26, 2),
    'θ': (31, 29, 36, 0), 'χ': (22, 21, 26, 2), 'Σ': (27, 26, 29, 0),
    '→': (31, 29, 17, 0), '−': (26, 25, 6, 0), '=': (27, 26, 18, 0),
    '≤': (25, 24, 25, 0), '+': (26, 25, 25, 0), '°': (15, 14, 14, -9),
    '²': (15, 14, 19, -12), 'ˣ': (18, 17, 16, -14), '√': (45, 44, 33, -3),
    'ₓ': (18, 17, 18, 8), 'ᵧ': (18, 17, 19, 9), 'ₚ': (16, 15, 19, 10),
    'w': (23, 22, 15, 12), '↓': (24, 22, 27, 0), '↑': (24, 22, 27, 0),
    'π': (33, 31, 28, 0), '⋚': (21, 20, 27, -3),
}


# The two comparisons share the same printed proportions on the 20S and 21S.
# In the shift font's 31-unit cap grid: advance, ink width, height, centre offset.
COMPARISONS = ('x≤y?', 'x=0?')
TEST_GLYPHS = {
    'x': (43, 36, 28, 5), '≤': (40, 33, 35, 0), 'y': (43, 35, 35, 8),
    '=': (39, 32, 21, 2), '0': (32, 26, 34, 1), '?': (33, 27, 41, -2),
}


def legend_parts(label, glyph_scales=None):
    """Measure the glyphs together, including the spaces between ink boxes."""
    parts = []
    shift_font = font('bold')
    cap = outline(shift_font, 'H')[0].yMax
    for char in label:
        if char in '̄̂':
            parts.append((char, 0, parts[-1][2], 5 if char == '̄' else 12, -18 if char == '̄' else -27))
        elif char in SHIFT_SPACES:
            parts.append((char, SHIFT_SPACES[char], 0, 0, 0))
        else:
            metrics = (TEST_GLYPHS if label in COMPARISONS else SHIFT_SYMBOLS).get(char)
            if metrics is None:
                glyph, (advance, _) = outline(shift_font, char)
                ink_w = (glyph.xMax - glyph.xMin) * 31 / cap
                metrics = (max(ink_w + 1.5, advance * 31 / cap), ink_w,
                           (glyph.yMax - glyph.yMin) * 31 / cap,
                           15.5 - (glyph.yMax + glyph.yMin) / 2 * 31 / cap)
            if char == 'x' and label == 'LAST x':
                metrics = (35, 34, 29, 0)
            if label == 'CLΣ' and char == 'Σ':
                metrics = tuple(value * 1.2 for value in metrics)
            if label == 'χ²ₚ' and char == '²':
                metrics = (0, *metrics[1:])
            if glyph_scales and char in glyph_scales:
                factor = glyph_scales[char]
                advance, width, height, dy = metrics
                metrics = (advance * factor, width * factor, height * factor,
                           0 if char == '×' else dy * factor)
            parts.append((char, *metrics))
    return parts


def legend_width(label):
    if label in ('▲', '▼', '∫', './,'):
        return {'∫': 22, './,': 45}.get(label, 30)
    return sum(advance for _, advance, _, _, _ in legend_parts(label)) * SHIFT_X_SCALE


def shift_legend(face, label, x, y, ink, voyager, bold_voyager, greek, exchange, root_y,
                 scale=1, *, standard_font=None, glyph_scales=None):
    if label in ('▲', '▼'):
        draw_triangle(face, label, x, y, 30, 33, ink)
        return
    if label == '∫':
        draw_path(face, 'M -9 8 C -12 19 0 20 3 9 L 7 -8 Q 10 -17 13 -8 H 17 '
                  'C 18 -20 5 -20 2 -9 L -2 8 Q -7 17 -5 8 Z',
                  Identity.translate(x - 2.5, y).scale(.7, .82), ink, (x, y))
        return
    if label == './,':
        fit_glyph(face, font('bold'), '.', x - 19, y + 4, 9, 9, ink)
        fit_glyph(face, voyager, '\ue107', x - 2, y, 19, 26, ink)
        fit_glyph(face, font('bold'), ',', x + 17, y + 7, 12, 15, ink)
        return

    # Both photos leave an extra eleven units of clearance after the triangle.
    if label in COMPARISONS:
        x += 11
    horizontal, vertical = SHIFT_X_SCALE * scale, SHIFT_SCALE * scale
    parts = legend_parts(label, glyph_scales)
    offset = x - sum(part[1] for part in parts) * horizontal / 2
    for char, advance, width, height, dy in parts:
        px = offset + advance * horizontal / 2
        offset += advance * horizontal
        w, h, py = width * horizontal, height * vertical, y + dy * vertical
        if char in SHIFT_SPACES:
            continue
        if label == 'χ²ₚ' and char == '²':
            px += SHIFT_SYMBOLS['ₚ'][0] * horizontal / 2
        if char == '̄':
            face.rect(previous - w / 2, py, w, h * .8, 'fill ' + ink)
            continue
        if char == '̂':
            face.polygon(ink, (previous-w/2, py+7), (previous, py),
                         (previous+w/2, py+7), (previous+w/2-2, py+h),
                         (previous, py+4), (previous-w/2+2, py+h))
            continue
        if char == '√':
            draw_path(face, root_y, Identity.translate(px - w / 2, py - h / 2).scale(w, h),
                      ink, (px, py))
        elif char == 'χ':
            draw_path(face, 'M 0 0 H 5 L 11 10 L 17 0 H 22 L 14 14 L 21 26 H 16 L 11 18 L 6 26 H 1 L 8 14 Z',
                      Identity.translate(px - w/2, py - h/2).scale(w/22, h/26), ink, (px, py))
        else:
            if char in 'σθ':
                tt, glyph = greek, char
            elif char in 'xyˣₓᵧ':
                bold = label == 'ˣ√' or char in 'ₓᵧ' or label == 'LAST x'
                tt, glyph = bold_voyager if bold else voyager, '\ue104' if char in 'yᵧ' else '\ue103'
            elif standard_font is not None and char == '≤' and label == 'x≤y?':
                tt, glyph = standard_font, char
            elif char == '⋚':
                tt, glyph = exchange, '\ue102'
            else:
                tt, glyph = font('bold'), {'²': '2', 'ₚ': 'p'}.get(char, char)
            fit_glyph(face, tt, glyph, px, py, w, h, ink)
        previous = px


def voyager_root_y(voyager):
    """Keep the original radical, and put the original y outline in the x contour's box."""
    glyphs = voyager.getGlyphSet()
    cmap = voyager.getBestCmap()
    source = RecordingPen()
    glyphs[cmap[0xe105]].draw(source)
    split = next(i for i, (op, _) in enumerate(source.value[1:], 1) if op == 'moveTo')
    radical, x_glyph = RecordingPen(), RecordingPen()
    radical.value, x_glyph.value = source.value[:split], source.value[split:]
    radical_box, x_box, y_box = (BoundsPen(glyphs) for _ in range(3))
    y_glyph = glyphs[cmap[0xe104]]
    source.replay(radical_box)
    x_glyph.replay(x_box)
    y_glyph.draw(y_box)
    x0, y0, x1, y1 = radical_box.bounds
    vx0, vy0, vx1, vy1 = x_box.bounds
    left, bottom, right, top = y_box.bounds
    replace = (Identity.translate(vx0, vy0).scale((vx1 - vx0) / (right - left),
                                                  (vy1 - vy0) / (top - bottom))
               .translate(-left, -bottom))
    y_glyph.draw(TransformPen(radical, replace))
    fit = Identity.scale(1 / (x1 - x0), -1 / (y1 - y0)).translate(-x0, -y1)
    result = RecordingPen()
    radical.replay(TransformPen(result, fit))
    return result


def draw_keys(face, buttons, is_21s, voyager, bold_voyager, greek, exchange, standard_font):
    rows = ROWS_21S if is_21s else ROWS_32SII
    legends = {row * 10 + column: label.split('|') for row, labels in enumerate(rows, 1)
               for column, label in enumerate(labels, 1)}
    assert buttons.keys() == legends.keys()
    root_y = voyager_root_y(voyager if is_21s else bold_voyager)
    m_width = legend_parts('M')[0][2] * SHIFT_X_SCALE
    indices = (dict(zip(range(11, 17), 'ABCDEF', strict=True)) | STATS_21S
               if is_21s else ALPHA_32SII)
    for code, (x, y, w, h) in buttons.items():
        primary, left, right = legends[code]
        cx = x + w / 2
        face.add(f'\n# Button {code}: {primary or "Shift"}')
        face.add(f'key {code} {x} {y} {w} {h} cover {x-18} {y-62} {w+36} {h+125}')
        shift_ink = {51: 'left_shift', 61: 'right_shift'}.get(code)
        for when, cy in face.key_states(code, x, y, w, h):
            if shift_ink:
                draw_shift_icon(face, code, cx, cy, shift_ink, when)
            elif primary == EXCHANGE:
                for tt, char, dx, dy, gw, gh in (
                    (bold_voyager, '\ue103', -34, -1, 34, 37),
                    (exchange, '\ue102', 0, -1, 26, 40),
                    (bold_voyager, '\ue104', 34, 4, 34, 45),
                ):
                    fit_glyph(face, tt, char, cx + dx, cy + dy, gw, gh, 'white', when)
            elif primary.isalpha():
                width = 0.62 * w if code == 31 else w - 24
                width_scale = .92 if is_21s and 21 <= code <= 25 else 1
                cap_height = 44 if code == 31 else 53 if code == 71 else 39
                primary_text(face, primary, cx, cy, width, when, height=cap_height, width_scale=width_scale,
                             weight='medium' if is_21s else 'bold', tracking=60 if code == 31 else 0)
            else:
                math_legend(face, primary, cx, cy, 'white', bold_voyager, voyager, when)
        if left or right:
            left_scale = right_scale = 1
            if is_21s:
                if 11 <= code <= 16:
                    left_scale = right_scale = 1.18
                if code == 22:
                    left_scale = 1.23
                if 62 <= code <= 65:
                    right_scale = 1.18
            else:
                if code in (11, 12, 14, 15, 16, 45):
                    left_scale = 1.2
                if code in (32, 33, 34, 45):
                    right_scale = 1.22
            if left == 'ˣ√':
                left_scale = 1.42
            left_w = legend_width(left) * left_scale
            right_w = legend_width(right) * right_scale
            gap = SHIFT_GAP if left and right else 0
            if not is_21s and code in (32, 33, 34):
                gap += 12
            left_x = cx - (right_w + gap) / 2
            right_x = cx + (left_w + gap) / 2
            if not is_21s and code == 15:
                left_x -= 28
            if not is_21s and code == 43:
                # Match the triangle's displacement above 7. Keep the ink
                # extents of the triangle and integral centered as a group.
                left_x = cx - (legend_width(legends[42][2]) + SHIFT_GAP) / 2
                right_x = 2 * cx - left_x + (left_w - right_w) / 2
            if is_21s:
                if code == 31:
                    right_x += 18
                if 62 <= code <= 65:
                    # Grow the right legend outwards while keeping the left
                    # legend's center and the spacing between the two.
                    half_growth = (right_w - legend_width(right)) / 2
                    left_x += half_growth
                    right_x += half_growth
            else:
                left_x -= LEFT_SHIFT_M.get(code, 0) * m_width
                right_x += RIGHT_SHIFT_M.get(code, 0) * m_width
            backing = None if is_21s else BACKINGS.get(code)
            sy = y - 34
            with face.artwork(cx, sy):
                if backing:
                    if backing == 'left':
                        bw = max(108, left_w + 16)
                        bx = left_x - bw / 2
                    elif backing == 'right':
                        bw = max(91, right_w + 16)
                        bx = right_x - bw / 2
                    else:
                        bx = left_x - left_w / 2 - 8
                        bw = right_x + right_w / 2 + 8 - bx
                    bh = 46 if code == 45 else 40
                    face.rect(bx, sy - bh / 2, bw, bh, 'fill menu', 6)
                if left:
                    shift_legend(face, left, left_x, sy, 'left_shift', voyager, bold_voyager, greek, exchange,
                                 root_y, left_scale, standard_font=standard_font)
                if right:
                    shift_legend(face, right, right_x, sy, 'right_shift', voyager, bold_voyager, greek, exchange,
                                 root_y, right_scale, standard_font=standard_font,
                                 glyph_scales=dict.fromkeys('y,x', 1.22) if right == '→y,x' else None)
        if code in indices:
            label = indices[code]
            px = x + w + (25 if is_21s and code > 16 else 22)
            if is_21s and code <= 16:
                px = side_label_left(x, w)
            py = y + h + (22 if is_21s and code > 16 else -8)
            with face.artwork(px, py):
                if is_21s and code > 16:
                    shift_legend(face, label, px + 12, py, 'index', voyager, bold_voyager, greek, exchange, root_y,
                                 standard_font=standard_font)
                elif label == '(i)':
                    face.text('(', px - 10, py, 12, 35, 'index', yscale=1.27)
                    face.text('i', px, py, 40, 30, 'index', yscale=1.27)
                    face.text(')', px + 10, py, 12, 35, 'index', yscale=1.27)
                else:
                    face.text(label, px, py, 40, 30, 'index', yscale=1.27, left_edge=is_21s)
        if not is_21s and code == 73:
            baseline = y + h + 39
            with face.artwork(cx, baseline):
                for char, dx, dy in (('a', -41, 4), ('b', -7, -8), ('/', 9, 0), ('c', 26, 10)):
                    if char == '/':
                        fit_glyph(face, voyager, '\ue107', cx + dx, baseline, 22, 35, 'index')
                    else:
                        face.text(char, cx + dx, baseline + dy, 30, 30, 'index')
        below = ({71: 'ON'} if is_21s else {71: 'ON', 74: 'SPACE'}).get(code)
        if below:
            face.text(below, cx, y + h + (34 if is_21s else 39), 105, 36 if below == 'SPACE' else 30,
                      'index', 'bold', yscale=1.30 if below == 'SPACE' else 1)


def voyager_segments(nonpareil):
    reference = nonpareil.parent / 'nui/voyager/15c/adaptive/15c.face'
    lines = reference.read_text(encoding='utf-8').splitlines()
    segments = {}
    for line in lines:
        match = re.fullmatch(r'segment ([a-g]) (.+)', line)
        if not match:
            continue
        values = map(float, match[2].split())
        segments[ord(match[1]) - ord('a') + 1] = list(zip(values, values, strict=True))
    assert segments.keys() == set(range(1, 8))
    xs, ys = zip(*(point for points in segments.values() for point in points))
    # Apply one transform to the assembled digit so the original segment
    # clearances and slant carry through to the Bert sprite tiles.
    fit = Identity.translate(66, 1).scale(56 / (max(xs) - min(xs)), 114 / (max(ys) - min(ys)))
    fit = fit.translate(-min(xs), -min(ys))
    return {code: list(map(fit.transformPoint, points)) for code, points in segments.items()}


def bert_annunciators(face, blocks, filename, segments, *, single_shift=False):
    tt = TTFont(HERE / 'real28s-xl' / FONTS['regular'])
    cap = outline(tt, 'H')[0].yMax
    units = 40
    size = tt['head'].unitsPerEm / units
    for code, block in blocks:
        x, y = coords(block, 'Offset')
        w, h = coords(block, 'Size')
        if code == 18:
            x -= 6  # Leave a visible letter space between G and RAD.
        if code in segments:
            points = segments[code]
            xs, ys = zip(*points)
            x, y = floor(min(xs)) - 1, floor(min(ys)) - 1
            w, h = ceil(max(xs)) - x + 1, ceil(max(ys)) - y + 1
            recording = RecordingPen()
            recording.moveTo(points[0])
            for point in points[1:]:
                recording.lineTo(point)
            recording.closePath()
            width, height = max(xs) - min(xs), max(ys) - min(ys)
        elif code in BERT_TEXT:
            recording = record_text(BERT_TEXT[code])
            width, height = w - 2, h - 2
        else:
            recording = RecordingPen()
            if code in (12, 13):
                drawing = (SINGLE_ICONS if single_shift else SHIFT_ICONS)[code - 12]
            else:
                drawing = BERT_PATHS[code]
            if isinstance(drawing, str):
                parse_path(drawing, recording)
            else:
                drawing.replay(recording)
            width, height = w - 2, h - 2
            if code == 11:
                width, height = 69, 29  # Ink bounds of the single-shift sprite.
        bounds = BoundsPen(None)
        recording.replay(bounds)
        x0, y0, x1, y1 = bounds.bounds
        if code in (12, 13):
            aspect = (x1 - x0) / (y1 - y0)
            width = (h - 1) * aspect if single_shift else DUAL_SHIFT_LCD_WIDTH
            height = width / aspect
        if code in BERT_TEXT:
            y0, y1 = y1, y0
        fit = (Identity.translate(0, (cap + height * units) / 2)
               .scale(width * units / (x1 - x0), -height * units / (y1 - y0))
               .translate(-x0, -y0))
        pen = TTGlyphPen(None)
        recording.replay(Cu2QuPen(TransformPen(pen, fit), 1))
        char = chr(0xe180 + code)
        set_glyph(tt, char, pen.glyph(), (round(width * units), 0))
        if code == 9:
            # One extra row below the artwork shifts its center down half a
            # design pixel without scaling the tail, including in Compact.
            h += 1
        face.add(f'annunciator {code-1} {142+x} {526+y} {w} {h} {size:g} "{char}"')
    tt.recalcTimestamp = False
    tt.save(filename)


def script_at(reference, model):
    script = (reference / f'real{model}-xxxl.kml').read_bytes()
    if model in ('10b', '20s', '21s'):
        # Move the tail electrode on the glass. Its source sprite stays put.
        script, count = re.subn(rb'(Annunciator 9\b[^\n]*\n[^\n]*\n\s*Offset 119 )111\b',
                                rb'\g<1>114', script)
        assert count == 1
    return script


def lcd_block(script, kind):
    return re.search(rf'^{kind}\n(.*?)^End', script, re.M | re.S)[1]


def button_boxes(script):
    return {code: (*coords(block, 'Offset'), *coords(block, 'Size'))
            for code, block in read_blocks(script, 'Button')}


def paint_palette(lines, palette):
    colors = dict(zip(COLOR_NAMES, palette, strict=True))
    pattern = re.compile(r'(?<!\S)(' + '|'.join(colors) + r')(?!\S)')
    return '\n'.join(pattern.sub(lambda match: colors[match[0]], line) for line in lines) + '\n'


def standard_shift_font(nonpareil):
    sys.path.insert(0, str(nonpareil.resolve()))
    from face_fonts import truetype

    # The Clamshell subset substitutes a Voyager outline for U+2264.
    return truetype(True)


def generate(reference, nonpareil, destination):
    standard_font = standard_shift_font(nonpareil)
    exchange = source(nonpareil, 'voyager', '12c')
    voyager = source(nonpareil, 'voyager', '15c')
    bold_voyager = source(nonpareil, 'voyager', '15c', '-Bold')
    greek = source(nonpareil, 'nut', '41c', '-Bold')

    for geometry, variants in (('32sii', ('32sii', '32sii-new')), ('21s', ('21s',))):
        # Both 32SII variants use these same objects, including key locations,
        # compact directives, and the same byte stream for the annunciator font.
        is_21s = geometry == '21s'
        stock_script = script_at(reference, geometry).decode('cp1252').replace('\r\n', '\n')
        face = PioneerFace()
        asset_name = f'real{geometry}-adaptive'
        keyboard = 'keyb10b.kmi' if is_21s else 'keyb32sii.kmi'
        annex = destination / f'real{geometry}-xxxl' / f'{asset_name}-annunciators-regular.ttf'
        annex.parent.mkdir(parents=True, exist_ok=True)
        blocks = read_blocks(stock_script, 'Annunciator')
        stock_lcd = lcd_block(stock_script, 'Lcd')
        digit = ''
        if is_21s:
            face.add('display 142 526 1063 193 lcd #141410')
            face.add('digits 12 142 526 84 137')
            bert_annunciators(face, blocks, annex, voyager_segments(nonpareil))
            # The 21S ROM powers on at Bert contrast 4.
            colors = ('#a3b5ad', '#879a90', '#6d7e73', '#506157', *(['#000000'] * 4))
            lcd = ''.join(f'\tColor {i} ' + ' '.join(str(int(rgb[j:j+2], 16)) for j in (1, 3, 5))
                          + '\n' for i, rgb in enumerate(colors))
        else:
            face.add('display 130 469 1080 287 lcd #141410')
            face.add('matrix 60 7')
            draw_annunciators(face, blocks, *coords(stock_lcd, 'Offset'), annex,
                              text={**TEXT, 26: 'EQN'},
                              symbols={**SYMBOLS, 8: 'left_shift', 12: 'right_shift'}, placement=SHIFT_BOXES_32SII,
                              paths={**PATHS, 'left_shift': SHIFT_ICONS[0], 'right_shift': SHIFT_ICONS[1]})
            parent = (HERE / 'real42s-xxxl' / 'real42s-adaptive-body.kmi').read_text(encoding='cp1252')
            colors = dict(re.findall(r'^\s*Color\s+(\d+)\s+(\d+\s+\d+\s+\d+)', parent, re.M))
            lcd = ''.join(f'\tColor {i} {colors[str(level)]}\n'
                          for i, level in enumerate(SACA_CONTRAST_LEVELS))
            digit = re.sub(r'(^[ \t]*Offset[ \t]+)55[ \t]+70', r'\g<1>85 72',
                           lcd_block(stock_script, 'Digit'), flags=re.M)
        draw_keys(face, button_boxes(stock_script), is_21s, voyager, bold_voyager, greek, exchange,
                  standard_font)
        add_compact_layout(face)
        for model in variants:
            photo = f'real{model}-xxxl'
            name = f'real{model}-adaptive'
            directory = destination / photo
            directory.mkdir(parents=True, exist_ok=True)
            source_model = '32siinew' if model == '32sii-new' else model
            source_photo = f'real{source_model}-xxxl.png'
            bitmap_script = script_at(reference, source_model).replace(
                f'"{source_photo}"'.encode(), f'"{photo}.png"'.encode())
            script = bitmap_script.decode('cp1252').replace('\r\n', '\n')
            # The generated key geometry is identical for the variants.
            assert button_boxes(script) == button_boxes(stock_script)
            assert read_blocks(script, 'Annunciator') == blocks
            case = PioneerFace()
            case_geometry(case, name, is_21s, green=model == '32sii-new')
            (directory / f'{name}.face').write_text(
                paint_palette(case.lines + face.lines, PALETTES[model]), encoding='utf-8')
            title = '32SII New Style' if model == '32sii-new' else model.upper()
            write_kml(script, directory, name, photo, title, keyboard, lcd, model_title=title)
            if digit:
                body = directory / f'{name}-body.kmi'
                body.write_text(f'Digit\n{digit}End\n\n' + body.read_text(encoding='cp1252'),
                                encoding='cp1252')
            (directory / f'{photo}.kml').write_bytes(photo_kml_bytes(bitmap_script, title))
            copyfile(reference / source_photo, directory / f'{photo}.png')
            copyfile(reference / f'{geometry}.ico', directory / f'{geometry}.ico')
            if is_21s:  # Shares the maintained 20S keyboard.
                if destination != HERE:
                    copyfile(HERE / directory.name / keyboard, directory / keyboard)
            else:
                copyfile(reference / keyboard, directory / keyboard)
            if model != geometry:
                copyfile(annex, directory / f'{name}-annunciators-regular.ttf')
            copy_pioneer_fonts(directory, name)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('reference', type=Path)
    parser.add_argument('nonpareil_tools', type=Path)
    parser.add_argument('--destination', type=Path, default=HERE)
    args = parser.parse_args()
    generate(args.reference, args.nonpareil_tools, args.destination)
    layout.finish()
