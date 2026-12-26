#!/usr/bin/env python3
"""Generate the HP 42S skins from Eric Rechlin's RealCalcs 42 directory."""

import argparse
import re
from dataclasses import dataclass
from enum import Enum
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

import layout
from make_face import (FONTS, GRAIN, HERE, SHEEN, coords,
                       draw_triangle, font, photo_kml_bytes, read_blocks, svg_paths, write_kml)
from make_fonts import EXCHANGE, LCD_PATHS, outline, set_glyph, source
from nameplate import draw_nameplate_text
from pioneer_keys import PioneerFace

PHOTO = 'real42s-xxxl'
NAME = 'real42s-adaptive'
BAND = (836, 125)
KEY_FONTS = ('medium', 'bold')

ROWS = (
    (11, ('Σ+', '1/x', '\ue11b', 'LOG', 'LN', 'XEQ'), ('Σ−', 'y^x', '\ue118^2', '10^x', 'e^x', 'GTO')),
    (21, ('STO', 'RCL', 'R↓', 'SIN', 'COS', 'TAN'), ('COMPLEX', '%', 'π', 'ASIN', 'ACOS', 'ATAN')),
    (31, ('ENTER', EXCHANGE, '+/−', 'E', '←'), ('ALPHA', 'LAST \ue103', 'MODES', 'DISP', 'CLEAR')),
    (41, ('▲', '7', '8', '9', '÷'), ('BST', 'SOLVER', '∫ f(x)', 'MATRIX', 'STAT')),
    (51, ('▼', '4', '5', '6', '×'), ('SST', 'BASE', 'CONVERT', 'FLAGS', 'PROB')),
    (61, ('', '1', '2', '3', '−'), ('', 'ASSIGN', 'CUSTOM', 'PGM.FCN', 'PRINT')),
    (71, ('EXIT', '0', '•', 'R/S', '+'), ('OFF', 'TOP.FCN', 'SHOW', 'PRGM', 'CATALOG')),
)
BACKED = {31, 33, 34, 35, *range(42, 46), *range(52, 56), 63, 64, 65, 72, 75}
MENU = '#504d54'
PIONEER_LCD = '#cfdfd6'
BROWN_CASE = (45, 40, 37)
# Shared New Style green for the 32SII and the later 48GX.
NEW_STYLE_GREEN_CASE = (36, 39, 37)
NEW_STYLE_BLACK_KEYBOARD = '#302f32 #2c2b2e'
BLACK_CASE = (36, 36, 36)
PRIMARY_HEIGHT = 43
SHIFT_CAP_HEIGHT = 26
SHIFT_WIDTH_SCALE = .88
PRIMARY_TEXT = {'LOG', 'LN', 'XEQ', 'STO', 'RCL', 'SIN', 'COS', 'TAN', 'E', 'EXIT', 'R/S'}
# One shared text anchor for the independently controlled angular segments.
ANGLE_BOX = (594, 494, 100, 37)
ANGLE_INK = ((1, 2, 22, 35), (28, 3, 98, 34))
# Photo ink bounds within a cap, in design pixels.
OPERATORS = {'÷': (47, 52), '×': (45, 46), '−': (50, 11), '+': (53, 54)}

# The first, third, and fifth glyphs follow the sprite measurements: two
# triangles, the simplified printer silhouette, and the clamshell battery
# with its interior inset. The arrow and alarm use the clamshell contours.
ANN_PATHS = {
    1: 'M 0 0 H 33 L 16.5 34 Z M 38 35 L 55 1 L 72 35 Z',
    2: LCD_PATHS['\ue111'],
    3: 'M 0 18 C 0 7 6 0 16 0 C 20 0 26 2 31 3 L 87 19 '
       'Q 89 20 89 23 V 29 Q 89 31 86 31 L 29 22 Q 25 22 23 25 '
       'Q 20 31 15 32 C 7 34 0 27 0 18 Z M 28 31 L 34 26 L 60 31 Z',
    4: LCD_PATHS['\ue113'],
    5: LCD_PATHS['\ue114'].split('Z', 1)[0] + 'Z M 50.5 3.7 H 11 V 8.3 H 4 V 11.7 H 11 V 16.3 H 50.5 Z',
}
# Ink bounds relative to the destination rectangles, measured from the sprites.
ANN_INK = ((1, 4, 73, 39), (3, 8, 77, 38), (2, 6, 91, 37),
           (2, 1, 63, 41), (2, 5, 81, 39), *ANGLE_INK)


def add_compact_layout(face):
    # Four design rows remain below the lowest bottom-row ink on every Pioneer.
    face.add('compact 64 379 1224 2012')
    face.add('compact-hide separator')
    face.add('compact-hide nameplate')
    face.add('compact-collapse y %d %d' % BAND)


def write_ann_font(directory, name=NAME):
    # Load a separate copy so the clamshell font and the key legend metrics stay intact.
    tt = TTFont(HERE / 'real28s-xl' / FONTS['regular'])
    bold = font('bold')
    cap = outline(tt, 'H')[0].yMax
    glyphs = bold.getGlyphSet()
    cmap = bold.getBestCmap()
    em = tt['head'].unitsPerEm
    for number, (x0, y0, x1, y1) in enumerate(ANN_INK, 1):
        if number in ANN_PATHS:
            bounds = BoundsPen(None)
            parse_path(ANN_PATHS[number], bounds)
            left, top, right, bottom = bounds.bounds

            def draw(pen):
                parse_path(ANN_PATHS[number], pen)
        else:
            # Keep the two hardware segments and condense the bold Heros ink
            # as a unit per segment to line up with the sprite strip.
            letters = 'G' if number == 6 else 'RAD'
            placements = []
            advance = 0
            bounds = BoundsPen(glyphs)
            for letter in letters:
                glyph = glyphs[cmap[ord(letter)]]
                placements.append((glyph, advance))
                glyph.draw(TransformPen(bounds, Identity.translate(advance, 0)))
                advance += glyph.width
            left, bottom, right, top = bounds.bounds

            def draw(pen):
                for glyph, offset in placements:
                    glyph.draw(TransformPen(pen, Identity.translate(offset, 0)))

        # One em renders as one design pixel per glyph unit divided by 40.
        # The ann renderer centers the advance and the cap height in the box.
        pen = TTGlyphPen(None)
        shared = number in (6, 7)
        offset = x0 * 40 if shared else 0
        advance = (ANGLE_BOX[2] if shared else x1 - x0) * 40
        fit = (Identity.translate(offset, (cap + (y1 - y0) * 40) / 2)
               .scale((x1 - x0) * 40 / (right - left), -(y1 - y0) * 40 / (bottom - top))
               .translate(-left, -top))
        draw(Cu2QuPen(TransformPen(pen, fit), 1))
        set_glyph(tt, chr(0xe120 + number), pen.glyph(), (advance, offset))
    tt.recalcTimestamp = False
    tt.save(directory / f'{name}-annunciators-regular.ttf')
    return em / 40


class ScreenBezel(Enum):
    """A skin variant can select its bezel independently of the model artwork."""

    FLAT = 'flat'
    DEEPER = 'deeper'
    HYBRID = 'hybrid'


DEEPER_SCREEN_TONES = ('#89818d', '#48434a', '#87808a', '#363238', '#827a86')
HYBRID_SCREEN_TONES = ('#666168', '#423e3e', '#79727b', '#393538', '#555056')


class PlateFinish(Enum):
    FLAT = 'flat'
    UPPER = 'upper'
    TOP_ROW = 'top row'
    GOLD_ONLY = 'gold only'


def draw_screen_bezel(f, style, rim, tones, finish):
    if style is ScreenBezel.FLAT:
        f.rect(96, 386, 1160, 438, 'gradient #27252a #514e54 horizontal' + finish, 17)
        f.rect(103, 397, 1143, 419, f'gradient {rim}' + finish, 12)
        f.rect(125, 454, 1103, 314, 'gradient #101013 #a29ca0' + finish, 12)
        return

    # The 32SII photos have a second lip at y≈433/783, between the
    # outer ledge and the LCD. The 21S slopes from the outer edge to
    # the glass in one pass. Keep the same glass and digit coordinates.
    if style is ScreenBezel.DEEPER:
        f.rect(94, 387, 1171, 451, 'gradient #413c425e #e3d9df8c' + finish, 22)
        f.rect(101, 395, 1157, 435, f'gradient {rim}' + finish, 16)
        left, top, right, bottom, radius = 116, 432, 1238, 783, 18
    else:
        left, top, right, bottom, radius = 89, 394, 1265, 813, 30

    edge, upper, west, east, lower = tones
    f.rect(left, top, right - left, bottom - top, f'gradient {edge} {east} horizontal' + finish, radius)
    # The side wall shade falls across the recess. The top and bottom
    # walls cover the ends of that gradient and curve into the corners.
    f.rect(left + 4, top + 6, right - left - 8, bottom - top - 12,
           f'gradient {west} {east} horizontal' + finish, radius - 4)
    left += 6
    right -= 6
    top += 5
    bottom -= 6
    f.path((
        ('M', ((left + radius, top),)),
        ('L', ((right - radius, top),)),
        ('Q', ((right, top), (right, top + radius))),
        ('L', ((1217, 477),)),
        ('L', ((136, 477),)),
        ('L', ((left, top + radius),)),
        ('Q', ((left, top), (left + radius, top))),
    ), upper + finish)
    f.path((
        ('M', ((left, bottom - radius),)),
        ('L', ((136, 750),)),
        ('L', ((1217, 750),)),
        ('L', ((right, bottom - radius),)),
        ('Q', ((right, bottom), (right - radius, bottom))),
        ('L', ((left + radius, bottom),)),
        ('Q', ((left, bottom), (left, bottom - radius))),
    ), lower + finish)
    f.rect(128, 462, 1097, 300, 'fill #242125' + finish, 22 if style is ScreenBezel.HYBRID else 11)


def case_tone(color, shade):
    return '#' + ''.join(f'{max(0, min(255, component + shade)):02x}' for component in color)


def draw_case(f, name=NAME, bezel='#565259 #514e55', rim='#948b91 #8d848a',
              keyboard_trim=None, *, shift_ink='#f48b71', trim_width=5, plate_lift=0,
              top_row=MENU, screen_bezel=ScreenBezel.FLAT, screen_tones=DEEPER_SCREEN_TONES,
              case_color=BROWN_CASE, keyboard_plate='#454348 #414045',
              separator='#514e54 #322f34', upper_plate_backing=None, finish=PlateFinish.TOP_ROW):
    f.add(f'''face 1
size 1352 2510
stretch-rounding exact
aspect free
background #7f7f7f
color white #f4eee5
color orange {shift_ink}
color lcd {PIONEER_LCD}''')
    f.add(f'font regular "{name}-annunciators-regular.ttf"')
    for weight in KEY_FONTS:
        f.add(f'font {weight} "{name}-heros-{weight}.ttf"')
    lip_top, lip_bottom, shell_top, shell_bottom = (
        case_tone(case_color, shade) for shade in (14, -1, 3, 16)
    )
    f.rect(0, 0, 1352, 2510, f'gradient {lip_top} {lip_bottom}' + GRAIN, 69)
    f.rect(9, 6, 1334, 2493, f'gradient {shell_top} {shell_bottom}' + GRAIN, 62)
    side_shadow = case_tone(case_color, -35)
    f.rect(9, 6, 1334, 2493, f'gradient {side_shadow}30 {side_shadow}00 horizontal', 62)
    f.rect(55, 244 - plate_lift, 1247, 2188 + plate_lift, 'gradient #131214 #272629 horizontal', 57)
    backing_left, backing_width = 64, 1227
    f.backing_right = backing_left + backing_width
    f.panel_left, panel_width = (70, 1214) if bezel is not None else (backing_left, backing_width)
    f.panel_right = f.panel_left + panel_width
    f.rect(backing_left, 251 - plate_lift, backing_width, 2171 + plate_lift, f'gradient {upper_plate_backing or keyboard_plate}', 49)
    if keyboard_trim:
        f.rect(64, 910, 1227, 1512, f'gradient {keyboard_trim}', 49)
        f.rect(64 + trim_width, 910, 1227 - 2 * trim_width, 1512 - trim_width,
               f'gradient {keyboard_plate}', 49 - trim_width)
    # With a first-row backing, let the upper plate overlap the backing.
    # An exposed keyboard can end the plate at the Compact collapse boundary.
    plate_end = sum(BAND) if top_row is None else 969
    plate_top = 258 - plate_lift
    upper_finish = '' if finish is PlateFinish.FLAT else SHEEN
    bezel_finish = SHEEN if finish in (PlateFinish.UPPER, PlateFinish.TOP_ROW) else ''
    row_finish = SHEEN if finish is PlateFinish.TOP_ROW else ''
    if bezel is not None:
        f.rect(f.panel_left, plate_top, panel_width, plate_end - plate_top, f'gradient {bezel}' + upper_finish, 42)
    f.add('compact-group separator')
    f.rect(67, 927, 1220, 35, f'gradient {separator}' + bezel_finish, 4)
    f.add('compact-group none')
    if top_row is not None:
        f.rect(70, 962, 1214, 211, 'fill ' + top_row + row_finish)
    draw_screen_bezel(f, screen_bezel, rim, screen_tones, bezel_finish)
    glass_radius = 18 if screen_bezel is ScreenBezel.HYBRID else 8
    f.rect(130, 465, 1093, 296, 'fill lcd', glass_radius)
    f.rect(130, 465, 1093, 37, 'gradient #383936a0 #38393600', glass_radius)


@dataclass(frozen=True)
class EmblemRelief:
    # Depths and reveal are measured in the unscaled 42S artwork.
    well_depth: float = 11
    badge_rise: float = 6.2
    wall_width: float = 5.5
    reveal_width: float = 1.75

    def __post_init__(self):
        if not 0 < self.badge_rise < self.well_depth or self.reveal_width <= 0:
            raise ValueError('The raised badge needs a visible reveal and must sit below the case')

    @property
    def logo_rise(self):
        return self.well_depth - self.badge_rise


def draw_wordmark(f, ink, rise, highlight):
    svg = ElementTree.parse(HERE / 'hp-logo-1979-wordmark.svg').getroot()
    transform = Identity.translate(148, 107).scale(.544, .543)
    paths = list(svg_paths(svg, transform))
    operations = {'moveTo': 'M', 'lineTo': 'L', 'curveTo': 'C'}
    for dx, dy, color in ((highlight, -highlight, '#ffffff46'), (-rise, rise, '#080504'), (0, 0, ink)):
        for path in paths:
            f.path(((operations[op], tuple((x + dx, y + dy) for x, y in points))
                    for op, points in path if op != 'closePath'), color, (344, 145))


def draw_pioneer_emblem(f, ink='#f0eadf', relief=EmblemRelief()):
    # The inner upper wall faces away from the light. Keep the original lip.
    with f.artwork(f.panel_left, 145, 'emblem'):
        f.rect(120, 83, 452, 123, 'gradient #2f2b2f #4d484d', 14)
        lip = 1.5
        f.rect(120 + lip, 83 + lip, 452 - 2 * lip, 122 - 2 * lip,
               'gradient #151316 #312d31', 12)
        wall = relief.wall_width
        x, y = 120 + wall, 83 + wall
        w, h = 452 - 2 * wall, 124 - 2 * wall
        f.rect(x, y, w, h, 'gradient #191619 #282326', 8)
        gap = relief.reveal_width
        bevel = relief.badge_rise * .32
        x, y, w, h = x + gap, y + gap, w - 2 * gap, h - 2 * gap
        # The insert casts onto the floor at lower left. Its upper right bevel
        # catches the same light as the letters. The ribs stop on the flat top.
        f.rect(x - bevel, y + bevel, w, h, 'fill #130f12', 6)
        f.rect(x, y, w, h, 'gradient #746a6c #2b2528', 6)
        f.rect(x + bevel, y + bevel * .6, w - 1.4 * bevel, h - 2 * bevel,
               'gradient #423b3e #494144 horizontal', 4)
        for rib_y in range(102, 192, 5):
            if y + bevel < rib_y < y + h - bevel - 1.35:
                f.rect(x + bevel + 2, rib_y, w - 2 * (bevel + 2), 1.35, 'fill #a698a32c', .6)
        draw_wordmark(f, ink, relief.logo_rise, relief.logo_rise * (2.1 / 4.8))


def draw_nameplate(f):
    f.add('compact-group nameplate')
    draw_pioneer_emblem(f)
    with f.model_number():
        draw_nameplate_text(f, '42S', 151, 334, 151, 36, 'white', style='pioneer')
    with f.description():
        draw_nameplate_text(f, 'RPN', 750, 336, 165, 35, 'white', style='pioneer-rpn')
        draw_nameplate_text(f, 'SCIENTIFIC', 938, 333, 267, 40, 'white', style='pioneer-caption')
    f.add('compact-group none')


def shift_text_scale(tt):
    cap = tt['glyf'][tt.getBestCmap()[ord('H')]].yMax
    return SHIFT_CAP_HEIGHT * SHIFT_WIDTH_SCALE / cap


def shift_text_width(message, weight='medium'):
    tt = font(weight)
    cmap, metrics, glyf = tt.getBestCmap(), tt['hmtx'].metrics, tt['glyf']
    names = [cmap[ord(char)] for char in message]
    advance = sum(metrics[name][0] for name in names[:-1])
    return (advance + glyf[names[-1]].xMax - glyf[names[0]].xMin) * shift_text_scale(tt)


def draw_shift_text(face, message, x, y, weight='medium'):
    tt = font(weight)
    face.text(message, x, y, shift_text_width(message, weight), SHIFT_CAP_HEIGHT, 'orange', weight,
              em=tt['head'].unitsPerEm * shift_text_scale(tt), yscale=1 / SHIFT_WIDTH_SCALE)


def draw_shift_power(face, label, x, y, voyager):
    base, exponent = label.split('^')
    medium = font('medium')
    if base in ('y', 'e'):
        glyph, width = {'y': ('\ue104', 26), 'e': ('\ue117', 23)}[base]
        fit_glyph(face, voyager, glyph, x - 10, y + 3, width, SHIFT_CAP_HEIGHT, 'orange')
    elif base == 'x':
        fit_glyph(face, medium, '\ue118', x - 10, y + 3, 28, SHIFT_CAP_HEIGHT, 'orange')
    else:
        draw_shift_text(face, base, x - 8, y + 3)
    char = '\ue118' if exponent == 'x' else exponent
    glyph = medium['glyf'][medium.getBestCmap()[ord(char)]]
    height = 18
    width = height * SHIFT_WIDTH_SCALE * (glyph.xMax - glyph.xMin) / (glyph.yMax - glyph.yMin)
    fit_glyph(face, medium, char, x + (25 if base == '10' else 14), y - 11,
              width, height, 'orange')


def fit_glyph(f, tt, char, cx, cy, width, height, color, when=''):
    glyphs = tt.getGlyphSet()
    glyph = glyphs[tt.getBestCmap()[ord(char)]]
    bounds = BoundsPen(glyphs)
    glyph.draw(bounds)
    x0, y0, x1, y1 = bounds.bounds
    pen = RecordingPen()
    fit = (Identity.translate(cx - width / 2, cy + height / 2)
           .scale(width / (x1 - x0), -height / (y1 - y0)).translate(-x0, -y0))
    glyph.draw(TransformPen(pen, fit))
    operations = {'moveTo': 'M', 'lineTo': 'L', 'qCurveTo': 'Q'}
    # TrueType permits consecutive off-curve controls, with an implied
    # on-curve midpoint between each pair. The face path has explicit ends.
    def commands():
        for op, points in pen.value:
            if op == 'qCurveTo':
                for segment in decomposeQuadraticSegment(points):
                    yield 'Q', segment
            elif op in operations:
                yield operations[op], points

    f.path(commands(), color, (cx, cy), when)


def draw_keys(f, buttons, voyager):
    legends = {start + i: pair for start, caps, shifts in ROWS
               for i, pair in enumerate(zip(caps, shifts, strict=True))}
    assert set(buttons) == set(legends) | set(range(1, 7))
    for code, (x, y, w, h) in buttons.items():
        if code < 10:
            f.add(f'key {code} {x} {y} {w} {h}')
            continue
        cap, shift = legends[code]
        f.add(f'\n# Button {code}: {cap or "Shift"}')
        f.add(f'key {code} {x} {y} {w} {h} cover {x-18} {y-62} {w+36} {h+125}')
        cx = x + w / 2
        weight = 'bold' if cap in PRIMARY_TEXT else 'medium'
        for when, cy in f.key_states(code, x, y, w, h, shift_ink='#fb7956' if code == 61 else None):
            if code == 61:
                continue
            if cap in ('▲', '▼'):
                draw_triangle(f, cap, cx, cy, 47, 55, 'white', when)
            elif cap == '1/x':
                scale = .93
                for glyph, dx, dy, width, height, weight in (
                    ('1', -23, -11, 32, 39, 'medium'),
                    ('/', 0, 0, 32, 54, 'medium'),
                    ('\ue118', 23, 12, 40, 34, 'regular'),
                ):
                    f.text(glyph, cx + dx, cy + dy * scale, width, height * scale,
                           'white', weight, when, yscale=scale)
            elif cap == 'Σ+':
                fit_glyph(f, font('medium'), 'Σ', cx - 18, cy, 33, 38, 'white', when)
                fit_glyph(f, font('medium'), '+', cx + 20, cy, 33, 35, 'white', when)
            elif cap in OPERATORS:
                fit_glyph(f, font('medium'), cap, cx, cy + 1, *OPERATORS[cap], 'white', when)
            elif cap == '+/−':
                fit_glyph(f, font('medium'), '+', cx - 29, cy - 8, 28, 28, 'white', when)
                fit_glyph(f, voyager, '\ue107', cx - 1, cy, 32, 43, 'white', when)
                fit_glyph(f, font('medium'), '−', cx + 28, cy + 8, 28, 7, 'white', when)
            elif cap == 'R/S':
                # Use the plain legends' weight and leave room for the diagonal slash.
                fit_glyph(f, font(weight), 'R', cx - 28, cy, 25, PRIMARY_HEIGHT, 'white', when)
                fit_glyph(f, voyager, '\ue107', cx, cy, 23, 34, 'white', when)
                fit_glyph(f, font(weight), 'S', cx + 28, cy, 24, PRIMARY_HEIGHT, 'white', when)
            else:
                narrow = (code < 40 and cap.isalpha() and cap != 'ENTER') or cap == 'EXIT'
                yscale = 1.18 if narrow else .92 if code < 30 else 1
                height = 59 if cap.isdecimal() else 43 * yscale / (1.4 if narrow else 1)
                if cap in PRIMARY_TEXT or cap == 'ENTER':
                    # Scale vertically from the approved ink width. A fixed
                    # height keeps all word legends level with ENTER.
                    yscale *= PRIMARY_HEIGHT / height
                    height = PRIMARY_HEIGHT
                f.text(cap, cx, cy, w - 20, height, 'white',
                       'regular' if cap.isdecimal() else weight, when, yscale=yscale)
        if not shift:
            continue
        sx, sy = x + w / 2, y - 38
        with f.artwork(sx, sy):
            if code in BACKED:
                bw, bh = (w + 22) * 1.05, 37 * 1.05
                f.rect(sx - bw / 2, sy + .5 - bh / 2, bw, bh, 'fill ' + MENU, 4)
            if '^' in shift:
                base, power = shift.split('^')
                if base in ('y', 'e'):
                    glyph = '\ue104' if base == 'y' else '\ue117'
                    fit_glyph(f, voyager, glyph, sx - 10, sy + 3, 29 if base == 'y' else 25,
                              30, 'orange')
                else:
                    f.text(base, sx - 8, sy + 3, 53, 29, 'orange', 'medium')
                f.text('\ue118' if power == 'x' else power, sx + (19 if base == '10' else 14),
                       sy - 12, 28, 20, 'orange', 'medium')
            elif code == 11:
                fit_glyph(f, font('medium'), 'Σ', sx - 15, sy, 27, 28, 'orange')
                fit_glyph(f, font('medium'), '−', sx + 16, sy, 27, 5, 'orange')
            elif code == 43:
                f.text('∫', sx - 41, sy, 27, 32, 'orange', 'medium')
                # Parentheses extend beyond cap height. Fit the full ink to
                # the 29-pixel height of the neighboring orange legends.
                f.text('f(x)', sx + 14, sy, 69, 29, 'orange', 'medium', em=37.908, yscale=.81)
            else:
                f.text(shift, sx, sy, w + 58, 29, 'orange', 'medium')
    # Overlay the bold outline with a subpixel offset to thicken the strokes.
    with f.artwork(177.5, 2360):
        for dx, dy in ((-.65, -.5), (.65, .5)):
            f.text('ON', 177.5 + dx, 2360 + dy, 100, 32, 'white', 'bold')


def copy_pioneer_fonts(directory, name):
    source_dir = HERE / 'real28s-xl'
    for weight in KEY_FONTS:
        copyfile(source_dir / FONTS[weight], directory / f'{name}-heros-{weight}.ttf')
    for filename in ('LPPL-1.3c.txt', 'GUST-FONT-LICENSE.txt', 'README-TeX-Gyre-Heros.txt'):
        copyfile(source_dir / filename, directory / filename)


def generate(reference, nonpareil_tools, screen_bezel=ScreenBezel.FLAT):
    recessed = screen_bezel is ScreenBezel.DEEPER
    name = 'real42s-recessed-adaptive' if recessed else NAME
    directory = HERE / ('real42s-recessed-xxxl' if recessed else PHOTO)
    directory.mkdir(exist_ok=True)
    photo_script = (reference / f'{PHOTO}.kml').read_bytes()
    script = photo_script.decode('cp1252').replace('\r\n', '\n')
    lcd = re.search(r'^Lcd\n(.*?)^End', script, re.M | re.S)[1]
    lx, ly = coords(lcd, 'Offset')
    zx, zy = coords(lcd, 'Zoomxy')
    buttons = {code: (*coords(block, 'Offset'), *coords(block, 'Size'))
               for code, block in read_blocks(script, 'Button')}

    size = write_ann_font(directory, name)
    voyager = source(nonpareil_tools, 'voyager', '15c', '-Bold')
    f = PioneerFace()
    draw_case(f, name, screen_bezel=screen_bezel)
    draw_nameplate(f)
    f.add(f'display {lx} {ly} {131 * zx} {16 * zy} lcd #141410')
    f.add('matrix 131 16')
    for (code, block), (x0, y0, x1, y1) in zip(read_blocks(script, 'Annunciator'), ANN_INK, strict=True):
        x, y = coords(block, 'Offset')
        # Center the ink at the same location as the sprite. Give the
        # renderer a box centered there with enough room for antialiasing.
        box = ANGLE_BOX if code in (6, 7) else (x+x0-1, y+y0-1, x1-x0+2, y1-y0+2)
        f.add(f'annunciator {code} {" ".join(map(str, box))} {size:g} "{chr(0xe120 + code)}"')
    draw_keys(f, buttons, voyager)
    add_compact_layout(f)
    (directory / f'{name}.face').write_text('\n'.join(f.lines) + '\n', encoding='utf-8')
    title = '42S Recessed Bezel' if recessed else '42S'
    write_kml(script, directory, name, PHOTO, '42s', 'keyb42s.kmi', lcd, model_title=title)
    if not recessed:
        (directory / f'{PHOTO}.kml').write_bytes(photo_kml_bytes(photo_script, title))
        copyfile(reference / f'{PHOTO}.png', directory / f'{PHOTO}.png')
    for filename in ('42s.ico', 'keyb42s.kmi'):
        copyfile(reference / filename, directory / filename)
    copy_pioneer_fonts(directory, name)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('reference', type=Path)
    parser.add_argument('nonpareil_tools', type=Path)
    args = parser.parse_args()
    generate(args.reference, args.nonpareil_tools)
    generate(args.reference, args.nonpareil_tools, ScreenBezel.DEEPER)
    layout.finish()
