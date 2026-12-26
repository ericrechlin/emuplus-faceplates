#!/usr/bin/env python3
"""Generate the 14B, 17B and 17BII Pioneer faces from RealCalcs."""

import argparse
import re
from pathlib import Path
from shutil import copyfile

from fontTools.misc.transform import Identity
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.cu2quPen import Cu2QuPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.svgLib.path import parse_path
from fontTools.ttLib import TTFont
from PIL import Image

from anniversary_emblem import draw_anniversary_edition
from make_42s import (ANGLE_BOX, ANN_INK, BLACK_CASE, OPERATORS,
                      DEEPER_SCREEN_TONES, MENU, NEW_STYLE_BLACK_KEYBOARD, PRIMARY_HEIGHT, SHIFT_CAP_HEIGHT,
                      PlateFinish, ScreenBezel, add_compact_layout, case_tone, copy_pioneer_fonts, draw_case,
                      draw_pioneer_emblem, draw_shift_power, draw_shift_text, fit_glyph,
                      shift_text_width)
import layout
from make_face import (FONTS, HERE, coords, draw_triangle, font,
                       nameplate_roman_two, photo_kml_bytes, read_blocks, write_kml)
from make_fonts import EXCHANGE, LCD_PATHS, outline, set_glyph, source
from nameplate import draw_nameplate_text
from pioneer_keys import PioneerFace

NUMBER_ROWS = (('7', '8', '9', '÷'), ('4', '5', '6', '×'),
               ('1', '2', '3', '−'), ('0', '•', '=', '+'))
NUMBER_WIDTHS = (42, 19, 38, 39, 46, 39, 39, 38, 40, 39)
NUMBER_SHIFTS = ('1/x', 'y^x', '√x', 'x^2')
MATH_GLYPHS = {'√x': '\ue11b', 'x': '\ue118'}
SHIFT_KEY_INK = '#f6ce8a'
GOLD_EMBLEM = '#fbebae'
SACA_DISPLAY = (130, 469, 1080, 287)

# Dimensions of the printed text in the Photo key caps, in design pixels.
PRIMARY_SIZES = {
    '14b': {
        'N': (29, 39), 'PV': (59, 39), 'PMT': (94, 40), 'FV': (61, 40),
        'STO': (86, 40), 'RCL': (86, 40), 'CST': (91, 40), 'PRC': (88, 40),
        'MAR': (98, 40), 'STAT': (98, 39),
    },
    '17b': {'STO': (88, 40), 'RCL': (87, 40), 'DSP': (89, 40),
            'PRT': (84, 39), 'CLR': (87, 39)},
    '17bii': {'STO': (87, 40), 'RCL': (84, 40), 'DSP': (86, 39),
              'PRT': (84, 39), 'CLR': (88, 39)},
}


def design(model):
    if model == '14b':
        return (
            (('N', 'I/YR', 'PV', 'PMT', 'FV', 'Σ+'), ('× P/YR', '', 'RND', 'P/YR', 'AMORT', 'Σ−')),
            (('STO', 'RCL', 'CST', 'PRC', 'MAR', 'STAT'), ('NPV', 'IRR %', 'OLD', 'NEW', '%CHG', 'FRCST')),
            (('INPUT', '+/−', '(', ')', '←'), ('COMPUTE', 'E', 'SWAP', 'DISP', 'CLEAR')),
            (('%', *NUMBER_ROWS[0]), ('MATH', 'NOM %', 'EFF %', 'P', NUMBER_SHIFTS[0])),
            (('▼', *NUMBER_ROWS[1]), ('▲', 'TOTAL', 'PART', '% TOTAL', NUMBER_SHIFTS[1])),
            (('', *NUMBER_ROWS[2]), ('', 'ROI %', 'B.EVEN', 'INVEN', NUMBER_SHIFTS[2])),
            (('C', *NUMBER_ROWS[3]), ('OFF', 'BEG/END', 'SHOW', 'LAST', NUMBER_SHIFTS[3])),
        )
    second = model == '17bii'
    return (
        (('⌃',) * 6, ('',) * 6),
        (('STO', 'RCL', '%', 'DSP', 'PRT', 'EXIT'), ('', 'RND' if second else '', 'MATH', 'MODES', 'PRINTER', 'MAIN')),
        (('INPUT', '+/−', '(', ')', '←'), ('CLEAR DATA', 'E', 'R↓' if second else '', EXCHANGE if second else '', '')),
        (('▲', *NUMBER_ROWS[0]), ('', '', '', '', NUMBER_SHIFTS[0])),
        (('▼', *NUMBER_ROWS[1]), ('', '', '', '', NUMBER_SHIFTS[1])),
        (('', *NUMBER_ROWS[2]), ('', '', '', '', NUMBER_SHIFTS[2])),
        (('CLR', *NUMBER_ROWS[3]), ('OFF', 'MEM', 'SHOW', 'LAST', NUMBER_SHIFTS[3])),
    )


def draw_business_case(f, model, name, new_style):
    bezel, rim = {
        '14b': ('#625559 #5d5155', '#46434a #46434a'),
        '17b': ('#70685f #615952', '#debf76 #f6e8b7'),
        '17bii': ('#f4dfa2 #e3c885', '#a99b92 #a29791'),
    }[model]
    trim = '#8a7559 #d3ba89' if model == '17bii' else None
    shift_ink = '#fbc18b' if model == '14b' else SHIFT_KEY_INK
    # Match the upper faceplate behind the first row on the 14B and 17B.
    top_row = {'14b': '#5e5256', '17b': '#6e665d', '17bii': MENU}[model]
    screen_bezel = ScreenBezel.DEEPER if model == '17bii' else ScreenBezel.FLAT
    screen_tones = (('#c0afa7', '#746860', '#b0a198', '#51483f', '#8e8279')
                    if model == '17bii' else DEEPER_SCREEN_TONES)
    case = {}
    if new_style:
        rim = '#262626 #303030'
        top_row = NEW_STYLE_BLACK_KEYBOARD.split()[0]
        screen_tones = tuple(case_tone(BLACK_CASE, shade) for shade in (4, -15, 9, -11, 9))
        case = dict(case_color=BLACK_CASE, keyboard_plate=NEW_STYLE_BLACK_KEYBOARD,
                    upper_plate_backing='#191919 #191919',
                    separator='#303030 #181818')
    draw_case(f, name, bezel, rim, trim, shift_ink=shift_ink, trim_width=7, top_row=top_row,
              screen_bezel=screen_bezel, screen_tones=screen_tones, finish=PlateFinish.GOLD_ONLY if new_style else PlateFinish.TOP_ROW, **case)
    f.add('compact-group nameplate')
    if model == '14b':
        draw_pioneer_emblem(f)
    else:
        draw_pioneer_emblem(f, GOLD_EMBLEM)
    ink = {'14b': 'white', '17b': GOLD_EMBLEM, '17bii': '#201a15'}[model]
    left, top, width, spacing = {
        '14b': (146, 337, 144, (-128, 128)),
        '17b': (155, 330, 142, (-106, 106)),
        '17bii': (147, 329, 135, (-115, 115)),
    }[model]
    with f.model_number():
        draw_nameplate_text(f, model[:3].upper(), left, top, width, 36, ink,
                            style='pioneer', spacing=spacing)
        if model == '17bii':
            nameplate_roman_two(f, 293, 329, ink, scale=36 / 20.3)
    with f.description():
        draw_nameplate_text(f, 'BUSINESS', 937, 328, 267, 38, ink, style='pioneer-caption')
    f.add('compact-group none')


def draw_reciprocal(f, x, y):
    for char, dx, dy, w, h in (('1', -16, -7, 15, 25), ('/', 0, 0, 20, 34),
                               (MATH_GLYPHS['x'], 16, 7, 25, 21)):
        fit_glyph(f, font('medium'), char, x + dx, y + dy, w, h, 'orange')


def spaced_lettering(legend, weight, width, height, gaps):
    """Return per-letter ink bounds with the requested clear space between them."""
    tt = font(weight)
    cmap, glyf = tt.getBestCmap(), tt['glyf']
    glyphs = [glyf[cmap[ord(char)]] for char in legend]
    top = max(glyph.yMax for glyph in glyphs)
    bottom = min(glyph.yMin for glyph in glyphs)
    yscale = height / (top - bottom)
    widths = [glyph.xMax - glyph.xMin for glyph in glyphs]
    xscale = (width - sum(gaps)) / sum(widths)
    left = -width / 2
    letters = []
    for char, glyph, units, gap in zip(legend, glyphs, widths, (*gaps, 0), strict=True):
        w = units * xscale
        h = (glyph.yMax - glyph.yMin) * yscale
        center_y = ((top + bottom) / 2 - glyph.yMax) * yscale + h / 2
        letters.append((char, left + w / 2, center_y, w, h))
        left += w + gap
    return letters


def draw_lettering(f, letters, x, y, color, weight, when=''):
    for char, dx, dy, width, height in letters:
        fit_glyph(f, font(weight), char, x + dx, y + dy, width, height, color, when)


def draw_shift(f, legend, x, y, voyager):
    if legend == '1/x':
        draw_reciprocal(f, x, y)
    elif legend in ('y^x', 'x^2'):
        draw_shift_power(f, legend, x, y, voyager)
    elif legend in MATH_GLYPHS:
        fit_glyph(f, font('medium'), MATH_GLYPHS[legend], x, y, 48, 31, 'orange')
    elif legend == 'Σ−':
        fit_glyph(f, font('medium'), 'Σ', x - 15, y, 25, SHIFT_CAP_HEIGHT, 'orange')
        fit_glyph(f, font('medium'), '−', x + 16, y, 27, 5, 'orange')
    elif legend == '▲':
        draw_triangle(f, legend, x, y, 29, 32, 'orange')
    elif legend in ('P/YR', '× P/YR'):
        parts = ('×', 'P', '/', 'YR') if legend.startswith('×') else ('P', '/', 'YR')
        gaps = (5, 7, 7, 0) if legend.startswith('×') else (7, 7, 0)
        widths = [21 if part == '×' else shift_text_width(part) for part in parts]
        left = x - (sum(widths) + sum(gaps)) / 2
        for part, width, gap in zip(parts, widths, gaps, strict=True):
            if part == '×':
                fit_glyph(f, font('medium'), part, left + width / 2, y, 21, 21, 'orange')
            else:
                draw_shift_text(f, part, left + width / 2, y)
            left += width + gap
    elif legend == EXCHANGE:
        # The x occupies 577 of the 842 glyph units in the composed outline.
        # Match its ink height to the R in the adjacent label.
        height = SHIFT_CAP_HEIGHT * 842 / 577
        fit_glyph(f, font('medium'), legend, x, y, height * 1781 / 842, height, 'orange')
    else:
        draw_shift_text(f, legend, x, y)


def draw_primary(f, model, cap, x, y, w, voyager, when):
    if cap == '⌃':
        f.path((('M' if i == 0 else 'L', ((x + dx, y + dy),))
                for i, (dx, dy) in enumerate(((-41, 9), (-4, -22), (4, -22), (41, 9),
                                              (36, 16), (0, -14), (-36, 16)))),
               'white', (x, y), when)
    elif cap in ('▲', '▼'):
        draw_triangle(f, cap, x, y, 47, 55, 'white', when)
    elif cap in OPERATORS or cap == '=':
        width, height = (51, 33) if cap == '=' else OPERATORS[cap]
        fit_glyph(f, font('medium'), cap, x, y + 1, width, height, 'white', when)
    elif cap == '+/−':
        fit_glyph(f, font('medium'), '+', x - 29, y - 8, 28, 28, 'white', when)
        fit_glyph(f, voyager, '\ue107', x - 1, y, 32, 43, 'white', when)
        fit_glyph(f, font('medium'), '−', x + 28, y + 8, 28, 7, 'white', when)
    elif cap == 'Σ+':
        fit_glyph(f, font('medium'), 'Σ', x - 18, y, 33, 38, 'white', when)
        fit_glyph(f, font('medium'), '+', x + 20, y, 33, 35, 'white', when)
    elif cap.isdecimal():
        fit_glyph(f, font('medium'), cap, x, y, NUMBER_WIDTHS[int(cap)], 55, 'white', when)
    elif cap in ('(', ')'):
        fit_glyph(f, font('bold'), cap, x, y, 14, 50, 'white', when)
    elif cap == 'INPUT':
        letters = spaced_lettering(cap, 'medium', 194, 45, (11, 10, 11, 10))
        draw_lettering(f, letters, x, y, 'white', 'medium', when)
    elif cap == 'I/YR':
        letters = spaced_lettering(cap, 'medium', 93, 41, (8, 8, 6))
        draw_lettering(f, letters, x, y, 'white', 'medium', when)
    elif cap == '%' and model != '14b':
        fit_glyph(f, font('medium'), cap, x, y, 52, 50, 'white', when)
    elif cap in PRIMARY_SIZES[model]:
        width, height = PRIMARY_SIZES[model][cap]
        f.text(cap, x, y, width, height, 'white', 'medium', when, fit_height=True)
    else:
        f.text(cap, x, y, w - 22, PRIMARY_HEIGHT, 'white', 'bold', when, fit_height=True)


def draw_keys(f, model, buttons, voyager):
    legends = {start + i: pair for start, (caps, shifts) in
               zip(range(11, 72, 10), design(model), strict=True)
               for i, pair in enumerate(zip(caps, shifts, strict=True))}
    assert set(buttons) == set(legends) | (set() if model == '14b' else set(range(1, 7)))
    for code, (x, y, w, h) in buttons.items():
        if code <= 6:
            f.add(f'key {code} {x} {y} {w} {h}')
            continue
        cap, shift = legends[code]
        f.add(f'\n# Button {code}: {cap or "Shift"}')
        f.add(f'key {code} {x} {y} {w} {h} cover {x-18} {y-62} {w+36} {h+125}')
        cx = x + w / 2
        for when, cy in f.key_states(code, x, y, w, h, shift_ink=None if cap else 'orange'):
            if cap:
                draw_primary(f, model, cap, cx, cy, w, voyager, when)
        if shift:
            with f.artwork(cx, y - 35):
                draw_shift(f, shift, cx, y - 35, voyager)
    x, y, w, h = buttons[71]
    on_offset = 34
    f.text('ON', x + w / 2, y + h + on_offset, 100, 32, 'white', 'bold')
    if model == '17bii':
        x, y, w, h = buttons[74]
        f.text('ENTER', x + w / 2, y + h + 34, 146, 29, 'white', 'bold')
    if model == '14b':
        # Lines identify the TVM keys and the grouped financial functions.
        for first, last, y, inset in ((11, 15, 1089, 6), (23, 25, 1205, 62), (23, 25, 1288, 5)):
            for code in range(first, last):
                x, _, w, _ = buttons[code]
                nx, _, nw, _ = buttons[code + 1]
                start = x + w + inset if inset < 10 else x + w / 2 + inset
                end = nx - inset if inset < 10 else nx + nw / 2 - inset
                if y == 1205:
                    labels = ('OLD', 'NEW', '%CHG')
                    start = x + w / 2 + shift_text_width(labels[code - 23]) / 2 + 7
                    end = nx + nw / 2 - shift_text_width(labels[code - 22]) / 2 - 7
                f.rect(start, y, end - start, 2.6, 'fill orange', 1)
        for start, end, y in ((501, 599, 1606), (737, 890, 1606),
                              (490, 602, 1804), (723, 815, 1804)):
            f.rect(start, y, end - start, 2.6, 'fill orange', 1)


SACA_PATHS = {
    'minus': 'M 0 0 H 40 V 12 H 0 Z',
    # The Photo KML has the directions reversed in its comments.
    'up arrow': 'M 0 0 H 36 L 18 40 Z',
    'down arrow': 'M 0 40 L 18 0 L 36 40 Z',
    'left shift': LCD_PATHS['\ue111'],
    'left arrow': 'M 0 15 L 33 0 V 11 H 99 V 19 H 33 V 30 Z',
    'right arrow': 'M 0 11 H 66 V 0 L 99 15 L 66 30 V 19 H 0 Z',
    'chevron': 'M 0 0 L 19 12 L 38 0 V 23 L 19 69 L 0 23 Z',
    'dot': 'M 7.5 0 C 17.5 0 17.5 17 7.5 17 C -2.5 17 -2.5 0 7.5 0 Z',
    'tail': 'M 6 0 Q 12 6 20 1 Q 17 13 0 23 Z',
    'battery': LCD_PATHS['\ue114'],
    'warning': 'M 0 70 L 40 0 L 80 70 Z M 36 16 V 52 H 44 V 16 Z '
               'M 35 62 C 35 69 45 69 45 62 C 45 55 35 55 35 62 Z',
}


def saca_glyph(label, pen):
    if label.startswith('softkey'):
        label = 'chevron'
    elif label.startswith('digit '):
        label = label.split()[-1]
    if label in SACA_PATHS:
        parse_path(SACA_PATHS[label], pen)
        return
    bold = font('bold')
    glyphs, cmap = bold.getGlyphSet(), bold.getBestCmap()
    x = 0
    for letter in 'INPUT' if label == 'EQN' else label:
        glyph = glyphs[cmap[ord(letter)]]
        glyph.draw(TransformPen(pen, Identity.translate(x, 0).scale(1, -1)))
        x += glyph.width


def draw_saca_annunciators(f, directory, name, script, photo, origin):
    tt = TTFont(HERE / 'real28s-xl' / FONTS['regular'])
    cap = outline(tt, 'H')[0].yMax
    for code, block in read_blocks(script, 'Annunciator'):
        label = re.search(r'Down[^\n]+#\s*(.*)', block)[1].strip()
        if label.startswith('not used'):
            continue
        x, y = coords(block, 'Offset')
        w, h = coords(block, 'Size')
        px, py = coords(block, 'Down')
        sprite = photo.crop((px, py, px + w, py + h))
        left, top, right, bottom = sprite.point(lambda p: 255 if p < 128 else 0).getbbox()
        w, h = right - left, bottom - top
        bounds = BoundsPen(None)
        saca_glyph(label, bounds)
        x0, y0, x1, y1 = bounds.bounds
        pen = TTGlyphPen(None)
        fit = (Identity.translate(0, (cap + h * 40) / 2)
               .scale(w * 40 / (x1 - x0), -h * 40 / (y1 - y0)).translate(-x0, -y0))
        saca_glyph(label, Cu2QuPen(TransformPen(pen, fit), 1))
        char = chr(0xe120 + code)
        set_glyph(tt, char, pen.glyph(), (w * 40, 0))
        size = tt['head'].unitsPerEm / 40
        ax, ay = origin[0] + x + left - 1, origin[1] + y + top - 1
        f.add(f'annunciator {code} {ax} {ay} {w+2} {h+2} {size:g} "{char}"')
    tt.recalcTimestamp = False
    tt.save(directory / f'{name}-annunciators-regular.ttf')


def generate(reference, model, voyager):
    name = f'real{model}-adaptive'
    directory = HERE / f'real{model}-xxxl'
    new_style = model == '17bii-new'
    anniversary = model == '14b-50th'
    photo = 'real17bii-xxxl' if new_style else directory.name
    if new_style:
        model = '17bii'
    if anniversary:
        model = '14b'
    model_title = model.upper()
    if anniversary:
        model_title += ' 50th Anniversary'
    if new_style:
        model_title += ' New Style'
    directory.mkdir(exist_ok=True)
    source_photo = 'real14b50th-xxxl' if anniversary else photo
    photo_script = (reference / f'{source_photo}.kml').read_bytes().replace(
        f'"{source_photo}.png"'.encode(), f'"{photo}.png"'.encode())
    if model == '14b' and not re.search(rb'^[ \t]*Icon\s', photo_script, re.M | re.I):
        photo_script = re.sub(rb'(?m)^([ \t]*)Bitmap[^\r\n]*(\r?\n)',
                              rb'\g<0>\1Icon     "14b.ico"\2', photo_script, count=1)
    script = photo_script.decode('cp1252').replace('\r\n', '\n')
    lcd = re.search(r'^Lcd\n(.*?)^End', script, re.M | re.S)[1]
    keyboard = re.search(r'^Include "([^"]+)"', script, re.M)[1]
    buttons = {code: (*coords(block, 'Offset'), *coords(block, 'Size'))
               for code, block in read_blocks(script, 'Button')}
    f = PioneerFace()
    draw_business_case(f, model, name, new_style)
    if model == '14b':
        # The twelve five-column digits are spaced by the KML Digit block.
        f.add(('display %d %d %d %d lcd #141410' % SACA_DISPLAY) + '\nmatrix 60 7')
        origin = coords(lcd, 'Offset')
        with Image.open(reference / f'{source_photo}.png') as image:
            draw_saca_annunciators(f, directory, name, script, image.convert('L'), origin)
        digit = re.search(r'^Digit\n(.*?)^End', script, re.M | re.S)[1]
        x, y = coords(digit, 'Offset')
        x += origin[0] - SACA_DISPLAY[0]
        y += origin[1] - SACA_DISPLAY[1]
        digit = re.sub(r'^[ \t]*Offset[^\n]*', f'\tOffset {x} {y}', digit, flags=re.M)
        # The 14B ROM powers on at Sacajawea contrast 6.
        levels = (117, 105, 92, 72, 43, 20, *([0] * 10))
        lcd = ''.join(f'\tColor {i} {g} {g} {g}\n' for i, g in enumerate(levels))
    else:
        assert coords(lcd, 'Offset') == (151, 550) and coords(lcd, 'Zoomxy') == (8, 12)
        f.add('display 151 550 1048 192 lcd #141410\nmatrix 131 16')
        copyfile(HERE / 'real42s-xxxl/real42s-adaptive-annunciators-regular.ttf',
                 directory / f'{name}-annunciators-regular.ttf')
        for (code, block), (x0, y0, x1, y1) in zip(read_blocks(script, 'Annunciator'), ANN_INK, strict=True):
            x, y = coords(block, 'Offset')
            box = ANGLE_BOX if code in (6, 7) else (x+x0-1, y+y0-1, x1-x0+2, y1-y0+2)
            f.add(f'annunciator {code} {" ".join(map(str, box))} 25 "{chr(0xe120 + code)}"')
    draw_keys(f, model, buttons, voyager)
    if anniversary:
        draw_anniversary_edition(f)
    add_compact_layout(f)
    (directory / f'{name}.face').write_text('\n'.join(f.lines) + '\n', encoding='utf-8')
    write_kml(script, directory, name, photo, model, keyboard, lcd,
              compact=not anniversary, model_title=model_title)
    if model == '14b':
        body = directory / f'{name}-body.kmi'
        body.write_text(f'Digit\n{digit}End\n\n' + body.read_text(encoding='cp1252'), encoding='cp1252')
    if not new_style:
        (directory / f'{photo}.kml').write_bytes(photo_kml_bytes(photo_script, model_title))
        copyfile(reference / f'{source_photo}.png', directory / f'{photo}.png')
    for filename in (f'{model}.ico', keyboard):
        copyfile(reference / filename, directory / filename)
    copy_pioneer_fonts(directory, name)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('reference', type=Path)
    parser.add_argument('nonpareil_tools', type=Path)
    args = parser.parse_args()
    voyager = source(args.nonpareil_tools, 'voyager', '15c', '-Bold')
    for model in ('14b', '14b-50th', '17b', '17bii', '17bii-new'):
        generate(args.reference, model, voyager)
    layout.finish()
