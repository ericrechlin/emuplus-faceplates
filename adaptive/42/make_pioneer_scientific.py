#!/usr/bin/env python3
"""Generate Pioneer scientific artwork from the RealCalcs 22S, 27S and 32S references."""

import argparse
import re
import sys
from pathlib import Path
from shutil import copyfile

from fontTools.misc.transform import Identity
from fontTools.pens.basePen import decomposeQuadraticSegment
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.recordingPen import RecordingPen
from fontTools.pens.transformPen import TransformPen

from anniversary_emblem import draw_anniversary_edition
from make_42s import (ANGLE_BOX, ANN_INK,
                      OPERATORS, PRIMARY_HEIGHT, SHIFT_CAP_HEIGHT, ScreenBezel, add_compact_layout, copy_pioneer_fonts, draw_case,
                      draw_pioneer_emblem, draw_shift_power, draw_shift_text, fit_glyph,
                      shift_text_width, write_ann_font)
import layout
from make_face import (HERE, coords, draw_triangle,
                       font, photo_kml_bytes, read_blocks, write_kml)
from make_fonts import EXCHANGE, source
from nameplate import draw_nameplate_text
from pioneer_keys import PioneerFace, side_label_left
from pioneer_32s_lcd import draw_annunciators

HEAVY_22S_LEGENDS = ('EQUATIONS', 'SOLVE', 'LIBRARY')

ROWS = {
    '22s': (
        (11, ('√x', 'e^x', 'LN', 'y^x', '1/x', 'Σ+'), ('x^2', '10^x', 'LOG', '%', '%CHG', 'Σ−')),
        (21, ('STO', 'RCL', 'SIN', 'COS', 'TAN', 'STAT'), ('π', 'HYP', 'ASIN', 'ACOS', 'ATAN', 'PROB')),
        (31, ('INPUT', '+/−', '(', ')', '←'), ('EQUATIONS', 'E', 'SWAP', 'DISP', 'CLEAR')),
        (41, ('EVAL', '7', '8', '9', '÷'), ('SOLVE', 'LIBRARY', 'EDIT', 'MODES', 'PARTS')),
        (51, ('▼', '4', '5', '6', '×'), ('▲', 'UNITS', 'H↔HMS', 'D↔RAD', 'BASE')),
        (61, ('', '1', '2', '3', '−'), ('', 'xCOORD', 'yCOORD', 'RADIUS', 'ANGLE')),
        (71, ('C', '0', '•', '=', '+'), ('OFF', 'MEM', 'SHOW', 'LAST', '(:)')),
    ),
    '27s': (
        (11, ('⌃', '⌃', '⌃', '⌃', '⌃', '⌃'), ('√x', 'x^2', 'e^x', 'LN', 'y^x', '1/x')),
        (21, ('STO', 'RCL', 'SIN', 'COS', 'TAN', 'EXIT'), ('10^x', 'LOG', 'ASIN', 'ACOS', 'ATAN', 'MAIN')),
        (31, ('INPUT', '+/−', '(', ')', '←'), ('CLEAR DATA', 'E', '%', 'π', '')),
        (41, ('▲', '7', '8', '9', '÷'), ('', 'SOLVE', 'STAT', 'TVM', 'TIME')),
        (51, ('▼', '4', '5', '6', '×'), ('', 'BASE', 'PROB', 'HYP', 'CONVERT')),
        (61, ('', '1', '2', '3', '−'), ('', '%CHG', 'PARTS', 'MODES', 'PRINTER')),
        (71, ('CLR', '0', '•', '=', '+'), ('OFF', 'MEM', 'SHOW', 'LAST', 'PRT')),
    ),
    '32s': (
        (11, ('√x', 'e^x', 'LN', 'y^x', '1/x', 'Σ+'), ('x^2', '10^x', 'LOG', '%', '%CHG', 'Σ−')),
        (21, ('STO', 'RCL', 'R↓', 'SIN', 'COS', 'TAN'), ('CMPLX', 'π', 'HYP', 'ASIN', 'ACOS', 'ATAN')),
        (31, ('ENTER', EXCHANGE, '+/−', 'E', '←'), ('LAST x', 'PARTS', 'MODES', 'DISP', 'CLEAR')),
        (41, ('XEQ', '7', '8', '9', '÷'), ('GTO', 'P↔RECT', 'H↔HMS', 'D↔RAD', 'BASE')),
        (51, ('▼', '4', '5', '6', '×'), ('▲', 'LBL/RTN', 'LOOP', 'FLAGS', 'TESTS')),
        (61, ('', '1', '2', '3', '−'), ('', 'SOLVE / ∫', 'STAT', 'PROB', 'MEM')),
        (71, ('C', '0', '•', 'R/S', '+'), ('OFF', 'INPUT', 'SHOW', 'PRGM', 'VIEW')),
    ),
}
LIGHT_FACEPLATE = '#666168'
LIGHT_BEZEL = '#6a646b #656067'
MENUS = {
    '22s': {26, 34, 35, 44, 45, *range(52, 56)},
    '27s': {*range(42, 46), *range(52, 56), *range(62, 66)},
    '32s': {*range(32, 36), *range(42, 46), *range(52, 56), *range(62, 66)},
}
# The 32S has 16 contrast settings. Select levels from the approved
# 42S ink ramp at the corresponding 32S contrast steps.
SACA_CONTRAST_LEVELS = (0, 4, 8, 12, 16, 20, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31)
SACA_DISPLAY = (130, 469, 1080, 287)

SHIFT_INK = {'22s': '#8ccffa', '27s': '#84cbf1', '32s': '#fb7956'}
# Ink widths measured against the RealCalcs photos, in face coordinates.
UPPER_WIDTHS = {'STO': 89, 'RCL': 85, 'SIN': 76, 'COS': 89, 'TAN': 86}
ALPHA_KEYS = (*range(11, 17), *range(21, 27), *range(31, 35),
              42, 43, 44, 52, 53, 54, 62, 63, 64, 72)
ALPHA = {
    '22s': dict(zip(ALPHA_KEYS, 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', strict=True)),
    '32s': dict(zip((*ALPHA_KEYS, 73, 74),
                    (*'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'i', '(i)'), strict=True)),
}


def primary_text(face, label, x, y, width, when, *, height=PRIMARY_HEIGHT,
                 weight='bold', tracking=0, width_scale=1, typeface=None, ink='white'):
    """Fit width independently of ink height, including rounded capitals and Q."""
    tt = typeface if typeface is not None else font(weight)
    glyphs = tt.getGlyphSet()
    cmap = tt.getBestCmap()
    run = RecordingPen()
    bounds = BoundsPen(glyphs)
    advance = 0
    for letter in label:
        glyph = glyphs[cmap[ord(letter)]]
        transform = Identity.translate(advance, 0)
        glyph.draw(TransformPen(run, transform))
        glyph.draw(TransformPen(bounds, transform))
        advance += glyph.width + tracking
    x0, y0, x1, y1 = bounds.bounds
    width = width_scale * min(width, height * (x1 - x0) / (y1 - y0))
    fit = (Identity.translate(x - width / 2, y + height / 2)
           .scale(width / (x1 - x0), -height / (y1 - y0))
           .translate(-x0, -y0))

    def commands():
        for op, points in run.value:
            points = tuple(map(fit.transformPoint, points))
            if op == 'qCurveTo':
                yield from (('Q', segment) for segment in decomposeQuadraticSegment(points))
            elif op in ('moveTo', 'lineTo'):
                yield {'moveTo': 'M', 'lineTo': 'L'}[op], points

    face.path(commands(), ink, (x, y), when)


def power(face, label, x, y, ink, lighter_voyager, when=''):
    base, exponent = label.split('^')
    size = 1.35
    if base in ('y', 'e'):
        glyph, width = {'y': ('\ue104', 29), 'e': ('\ue117', 25)}[base]
        fit_glyph(face, lighter_voyager, glyph, x - 10 * size, y + 3 * size,
                  width * size, 30 * size, ink, when)
    else:
        text = {'x': '\ue118', '10': '10'}[base]
        face.text(text, x - 8 * size, y + 3 * size, 53 * size, 29 * size,
                  ink, 'medium', when)
    face.text('\ue118' if exponent == 'x' else exponent,
              x + (25 if base == '10' else 14) * size, y - 12 * size,
              28 * size, 20 * size, ink, 'medium', when)


def math_legend(face, label, x, y, ink, voyager, lighter_voyager, when=''):
    size = 1 if ink == 'white' else .74
    medium = font('medium')

    def glyph(tt, char, dx, dy, width, height):
        fit_glyph(face, tt, char, x + dx * size, y + dy * size,
                  width * size, height * size, ink, when)

    if '^' in label:
        power(face, label, x, y, ink, lighter_voyager, when)
    elif label == '√x':
        glyph(medium, '\ue11b', 0, -1, 66, 42)
    elif label == '1/x':
        glyph(medium, '1', -31, -10, 21, 37)
        glyph(voyager, '\ue107', -3, 0, 32, 48)
        if ink == 'white':
            glyph(lighter_voyager, '\ue103', 23, 10, 32, 30)
        else:
            glyph(medium, '\ue118', 23, 10, 32, 30)
    elif label in ('Σ+', 'Σ−'):
        glyph(medium, 'Σ', -18, 0, 33, 38)
        glyph(medium, label[-1], 20, 0, 33, 35 if label[-1] == '+' else 7)
    elif label == '+/−':
        glyph(medium, '+', -29, -8, 28, 28)
        glyph(voyager, '\ue107', -1, 0, 32, 43)
        glyph(medium, '−', 28, 8, 28, 7)
    elif label == 'R/S':
        primary_text(face, 'R', x - 35, y, 25, when)
        glyph(voyager, '\ue107', 1, 0, 34, 45)
        primary_text(face, 'S', x + 38, y, 25, when)
    elif label == 'R↓':
        primary_text(face, 'R', x - 17, y, 25, when)
        glyph(medium, '↓', 17, 0, 28, 41)
    elif label in OPERATORS:
        glyph(medium, label, 0, 1, *OPERATORS[label])
    elif label in ('(', ')'):
        glyph(font('bold'), label, 0, 0, 15, 49)
    elif label == '=':
        glyph(medium, label, 0, 1, 49, 35)
    elif label in ('▲', '▼'):
        draw_triangle(face, label, x, y, 47 * size, 55 * size, ink, when)
    elif label == '⌃':
        points = ((-40, 15), (-4, -19), (4, -19), (40, 15), (36, 20), (0, -13), (-36, 20))
        face.path((('M' if i == 0 else 'L', ((x + dx, y + dy),))
                   for i, (dx, dy) in enumerate(points)), ink, (x, y), when)
    else:
        face.text(label, x, y, 100, 59 if label.isdecimal() else 43,
                  ink, 'medium', when)


def draw_integral(face, x, y):
    # The stroke turns back at both ends, as on the printed 32S legend.
    commands = (
        ('M', ((-9, 8),)),
        ('C', ((-12, 19), (0, 20), (3, 9))),
        ('L', ((7, -8),)),
        ('C', ((8, -13), (12, -14), (12, -7))),
        ('L', ((17, -7),)),
        ('C', ((18, -20), (5, -20), (2, -9))),
        ('L', ((-2, 8),)),
        ('C', ((-3, 13), (-6, 14), (-5, 8))),
    )
    face.path(((op, tuple((x + dx, y + dy) for dx, dy in points))
               for op, points in commands), 'orange', (x, y))


def shift_legend(face, shift, x, y, voyager, lighter_voyager):
    if '^' in shift:
        draw_shift_power(face, shift, x, y, voyager)
    elif shift in ('√x', '1/x', 'Σ−'):
        math_legend(face, shift, x, y, 'orange', voyager, lighter_voyager)
    elif shift == '▲':
        draw_triangle(face, shift, x, y, 29, 32, 'orange')
    elif '↔' in shift:
        left, right = shift.split('↔')
        left_width, right_width = shift_text_width(left), shift_text_width(right)
        arrow_x = x + (left_width - right_width) / 2
        draw_shift_text(face, left, arrow_x - 26 - left_width / 2, y)
        draw_shift_text(face, right, arrow_x + 26 + right_width / 2, y)
        points = ((-20, 0), (-9, -8), (-9, -3), (9, -3), (9, -8),
                  (20, 0), (9, 8), (9, 3), (-9, 3), (-9, 8))
        face.polygon('orange', *((arrow_x + dx, y + dy) for dx, dy in points))
    elif shift == 'SOLVE / ∫':
        draw_shift_text(face, 'SOLVE /', x - 18, y)
        draw_integral(face, x + shift_text_width('SOLVE /') / 2 + 4, y)
    elif shift in ('xCOORD', 'yCOORD'):
        letter = {'x': '\ue118', 'y': '\ue104'}[shift[0]]
        coord_width = shift_text_width('COORD')
        fit_glyph(face, voyager if shift[0] == 'y' else font('medium'), letter,
                  x - (coord_width + 6) / 2, y, 28, SHIFT_CAP_HEIGHT, 'orange')
        draw_shift_text(face, 'COORD', x + 17, y)
    elif shift == '(:)':
        face.text(shift, x, y, 38, 29, 'orange', 'medium', fit_height=True)
    elif shift == 'LAST x':
        # The previous 6.27-pixel ink gap plus half a Heros space (5.27).
        gap, x_width = 11.54, 29
        draw_shift_text(face, 'LAST', x - (x_width + gap) / 2, y)
        fit_glyph(face, font('medium'), '\ue118', x + (shift_text_width('LAST') + gap) / 2,
                  y, x_width, SHIFT_CAP_HEIGHT, 'orange')
    else:
        draw_shift_text(face, shift, x, y)


def draw_primary(face, label, x, y, width, when):
    if label in UPPER_WIDTHS or label == 'CLR':
        primary_text(face, label, x, y, UPPER_WIDTHS.get(label, 87), when,
                     height=38, weight='medium')
    elif label in ('INPUT', 'ENTER'):
        primary_text(face, label, x, y, width, when, weight='medium',
                     tracking=102 if label == 'INPUT' else 55)
    elif label in ('LN', 'XEQ', 'E'):
        primary_text(face, label, x, y, {'LN': 65, 'XEQ': 95, 'E': 25}[label], when,
                     height=38, weight='medium')
    else:
        primary_text(face, label, x, y, width, when)


def heavy_22s_font(nonpareil_tools):
    sys.path.insert(0, str(nonpareil_tools.resolve()))
    from face_fonts import embolden, truetype

    heavy = truetype(True)
    letters = set(''.join(HEAVY_22S_LEGENDS))
    # The photographed I stem is about eight units across at a cap height of 26.
    embolden(heavy, 76, [heavy.getBestCmap()[ord(c)] for c in sorted(letters)])
    return heavy


def draw_keys(face, buttons, model, voyager, lighter_voyager, heavy):
    legends = {start + i: pair for start, caps, shifts in ROWS[model]
               for i, pair in enumerate(zip(caps, shifts, strict=True))}
    soft_keys = set(range(1, 7)) if model == '27s' else set()
    assert set(buttons) == set(legends) | soft_keys
    coordinate_keys = []
    alpha = ALPHA.get(model, {})
    for code, (x, y, w, h) in buttons.items():
        if code in soft_keys:
            face.add(f'key {code} {x} {y} {w} {h}')
            continue
        primary, shift = legends[code]
        face.add(f'\n# Button {code}: {primary or "Shift"}')
        face.add(f'key {code} {x} {y} {w} {h} cover {x-18} {y-62} {w+36} {h+125}')
        cx = x + w / 2
        for when, cy in face.key_states(code, x, y, w, h, shift_ink='orange' if code == 61 else None):
            if code == 61:
                continue
            if model == '22s' and primary in ('STAT', 'EVAL'):
                primary_text(face, primary, cx, cy, 103, when, height=39, weight='medium')
            elif primary.isalpha() and primary != '⌃':
                draw_primary(face, primary, cx, cy, w - 25, when)
            else:
                math_legend(face, primary, cx, cy, 'white', voyager, lighter_voyager, when)
        if shift:
            sy = y - 38
            with face.artwork(cx, sy):
                if code in MENUS[model]:
                    bw, bh = (w + 22) * 1.05, 37 * 1.05
                    backing = '#57545b' if model == '32s' else LIGHT_FACEPLATE
                    face.rect(cx - bw / 2, sy + .5 - bh / 2, bw, bh, 'fill ' + backing, 4)
                if model == '32s' and shift == 'π':
                    fit_glyph(face, font('medium'), 'π', cx, sy, 37, 31, 'orange')
                elif model == '27s' and shift == 'π':
                    fit_glyph(face, font('medium'), 'π', cx, sy, 33, 28, 'orange')
                elif model == '22s' and shift in HEAVY_22S_LEGENDS:
                    primary_text(face, shift, cx, sy, w + 20, '', height=SHIFT_CAP_HEIGHT,
                                 typeface=heavy, ink='orange', tracking=45, width_scale=1.04)
                else:
                    shift_legend(face, shift, cx, sy, voyager, lighter_voyager)
        if model == '22s' and 62 <= code <= 65:
            ink_width = 34 + shift_text_width('COORD') if code in (62, 63) else shift_text_width(shift)
            coordinate_keys.append((cx - ink_width / 2, cx + ink_width / 2, sy))
        if code in alpha:
            label = alpha[code]
            backing_left = side_label_left(x, w)
            glyph_box = ((backing_left + 3) // 4) * 4
            # F and L fill the narrow margin up to the top-row plate edge.
            backing_width = 30 if label == '(i)' else 24
            if code in (16, 26):
                backing_width = face.panel_right - 4 - glyph_box
            alpha_x = glyph_box + backing_width / 2
            alpha_y, letter_height = y + h / 2 + 16, 26
            with face.artwork(alpha_x, alpha_y):
                face.rect(backing_left, alpha_y - letter_height,
                          glyph_box + backing_width - backing_left, 2 * letter_height,
                          'fill #37353a', 3)
                face.text(label, alpha_x, alpha_y, 26, letter_height, 'white', 'bold',
                          yscale=1.4 if label.isupper() else 1)
    for (_, left, y), (right, _, _) in zip(coordinate_keys, coordinate_keys[1:]):
        face.rect(left + 7, y - 1.5, right - left - 14, 3, 'fill orange', 1.5)
    x, y, w, h = buttons[71]
    on_offset = 34
    with face.artwork(x + w / 2, y + h + on_offset):
        for dx, dy in ((-.65, -.5), (.65, .5)):
            face.text('ON', x + w / 2 + dx, y + h + on_offset + dy, 100, 32, 'white', 'bold')


def draw_scientific_nameplate(face, model):
    face.add('compact-group nameplate')
    draw_pioneer_emblem(face)
    left, top, width, spacing, subtitle = {
        '22s': (154, 341, 154, (65, 50), (940, 339, 270, 39)),
        '27s': (144, 332, 157, (75, 55), (923, 332, 267, 40)),
        '32s': (155, 335, 150, (55, 40), (938, 333, 267, 40)),
    }[model]
    with face.model_number():
        draw_nameplate_text(face, model.upper(), left, top, width, 36, 'white',
                            style='pioneer', spacing=spacing)
    with face.description():
        if model == '32s':
            draw_nameplate_text(face, 'RPN', 750, 336, 165, 35, 'white', style='pioneer-rpn')
        draw_nameplate_text(face, 'SCIENTIFIC', *subtitle, 'white', style='pioneer-caption')
    face.add('compact-group none')


def generate(model, reference, nonpareil_tools, destination, variant=''):
    photo = f'real{model}-xxxl'
    stem = f'real{model}{variant}'
    name = f'{stem}-adaptive'
    directory = destination / f'{stem}-xxxl'
    anniversary = variant == '-50th'
    recessed = variant == '-recessed'
    directory.mkdir(parents=True, exist_ok=True)
    photo_script = (reference / f'{photo}.kml').read_bytes()
    if model == '27s':
        # The bitmap is 1348 pixels wide. Its bottom 42 rows hold the annunciators.
        photo_script = photo_script.replace(b'1352 2510', b'1348 2510', 1)
    icon = f'{model}.ico'
    if model in ALPHA and not re.search(rb'^\s*Icon\s', photo_script, re.M | re.I):
        photo_script = re.sub(rb'(?m)^([ \t]*)Bitmap[^\r\n]*(\r?\n)',
                              lambda m: m[0] + m[1] + f'Icon     "{icon}"'.encode() + m[2],
                              photo_script, count=1)
    script = photo_script.decode('cp1252').replace('\r\n', '\n')
    lcd = re.search(r'^Lcd\n(.*?)^End', script, re.M | re.S)[1]
    lx, ly = coords(lcd, 'Offset')
    buttons = {code: (*coords(block, 'Offset'), *coords(block, 'Size'))
               for code, block in read_blocks(script, 'Button')}
    is_27s = model == '27s'
    face = PioneerFace()
    case = {
        '22s': {'rim': '#454046 #514c52', 'bezel': LIGHT_BEZEL, 'top_row': LIGHT_FACEPLATE},
        '27s': {'rim': '#e7e0e6 #d9d3da', 'bezel': LIGHT_BEZEL, 'top_row': LIGHT_FACEPLATE},
        '32s': {},
    }[model]
    screen_bezel = ScreenBezel.DEEPER if recessed else ScreenBezel.FLAT
    draw_case(face, name, shift_ink=SHIFT_INK[model], screen_bezel=screen_bezel, **case)
    draw_scientific_nameplate(face, model)
    if is_27s:
        zx, zy = coords(lcd, 'Zoomxy')
        face.add(f'display {lx} {ly} {131 * zx} {16 * zy} lcd #141410')
        face.add('matrix 131 16')
        size = write_ann_font(directory, name)
        for (code, block), (x0, y0, x1, y1) in zip(
                read_blocks(script, 'Annunciator'), ANN_INK, strict=True):
            x, y = coords(block, 'Offset')
            box = (ANGLE_BOX[0], ANGLE_BOX[1] + 4, *ANGLE_BOX[2:]) if code in (6, 7) else (
                x+x0-1, y+y0-1, x1-x0+2, y1-y0+2)
            face.add(f'annunciator {code} {" ".join(map(str, box))} {size:g} "{chr(0xe120 + code)}"')
    else:
        face.add('display %d %d %d %d lcd #141410' % SACA_DISPLAY)
        face.add('matrix 60 7')
        draw_annunciators(face, read_blocks(script, 'Annunciator'), lx, ly,
                          directory / f'{name}-annunciators-regular.ttf')
    voyager = source(nonpareil_tools, 'voyager', '15c', '-Bold')
    lighter_voyager = source(nonpareil_tools, 'voyager', '15c')
    draw_keys(face, buttons, model, voyager, lighter_voyager,
              heavy_22s_font(nonpareil_tools) if model == '22s' else None)
    if anniversary:
        draw_anniversary_edition(face)
    add_compact_layout(face)
    (directory / f'{name}.face').write_text('\n'.join(face.lines) + '\n', encoding='utf-8')

    keyboard = re.search(r'^Include "([^"]+)"', script, re.M)[1]
    if not is_27s:
        parent_lcd = (HERE / 'real42s-xxxl' / 'real42s-adaptive-body.kmi').read_text(encoding='cp1252')
        colors = dict(re.findall(r'^\s*Color\s+(\d+)\s+(\d+\s+\d+\s+\d+)', parent_lcd, re.M))
        lcd = ''.join(f'\tColor {level} {colors[str(color)]}\n'
                      for level, color in enumerate(SACA_CONTRAST_LEVELS))
    suffix = {'': '', '-50th': ' 50th Anniversary', '-recessed': ' Recessed Bezel'}[variant]
    write_kml(script, directory, name, photo, model, keyboard, lcd,
              compact=not anniversary, model_title=model.upper() + suffix)
    copyfile(reference / icon, directory / icon)
    if not is_27s:
        digit = re.search(r'^Digit\n(.*?)^End', script, re.M | re.S)[1]
        x, y = coords(digit, 'Offset')
        digit = re.sub(r'^([ \t]*Offset[ \t]+)\d+[ \t]+\d+',
                       lambda m: f'{m[1]}{x + lx - SACA_DISPLAY[0]} {y + ly - SACA_DISPLAY[1]}',
                       digit, flags=re.M)
        body = directory / f'{name}-body.kmi'
        body.write_text(f'Digit\n{digit}End\n\n' + body.read_text(encoding='cp1252'),
                        encoding='cp1252')
    if not variant:
        (directory / f'{photo}.kml').write_bytes(photo_kml_bytes(photo_script, model.upper()))
        copyfile(reference / f'{photo}.png', directory / f'{photo}.png')
    copyfile(reference / keyboard.lower(), directory / keyboard)
    copy_pioneer_fonts(directory, name)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('model', choices=ROWS)
    parser.add_argument('reference', type=Path)
    parser.add_argument('nonpareil_tools', type=Path)
    parser.add_argument('--destination', type=Path, default=HERE)
    args = parser.parse_args()
    generate(args.model, args.reference, args.nonpareil_tools, args.destination)
    generate(args.model, args.reference, args.nonpareil_tools, args.destination, '-recessed')
    if args.model == '32s':
        generate(args.model, args.reference, args.nonpareil_tools, args.destination, '-50th')
    layout.finish()
