#!/usr/bin/env python3
"""Generate the HP 10B and 20S Pioneer faces from RealCalcs photos."""

import argparse
from pathlib import Path
from shutil import copyfile
from xml.etree import ElementTree

from fontTools.misc.transform import Identity

from make_42s import (BLACK_CASE, HYBRID_SCREEN_TONES, NEW_STYLE_BLACK_KEYBOARD,
                      PlateFinish, ScreenBezel, add_compact_layout, copy_pioneer_fonts, draw_case, fit_glyph)
import layout
from make_face import HERE, font, photo_kml_bytes, read_blocks, svg_paths, write_kml
from make_fonts import source
from make_pioneer_dual_shift import (SHIFT_X_SCALE, bert_annunciators, button_boxes,
                                     draw_path, draw_shift_icon, legend_parts, legend_width, script_at, shift_legend, standard_shift_font,
                                     voyager_root_y, voyager_segments)
from make_pioneer_scientific import SHIFT_INK, math_legend, primary_text
from nameplate import draw_nameplate_text
from pioneer_keys import PioneerFace, side_label_left

ROWS_10B = (
    ('N|× P/YR', 'I/YR|NOM %', 'PV|EFF %', 'PMT|P/YR', 'FV|AMORT', 'Σ+|Σ−'),
    ('%|%CHG', 'RCL|STO', 'CFj|N j', 'CST|IRR /YR', 'PRC|NPV', 'MAR|MU'),
    ('INPUT|CLEAR ALL', '→M|CL Σ', 'RM|(', 'M+|)', '←|RND'),
    ('+/−|E', '7|x̄,ȳ', '8|Sₓ,Sᵧ', '9|σₓ,σᵧ', '÷|1/x'),
    ('K|SWAP', '4|x̂,r', '5|ŷ,m', '6|x̄w', '×|y^x'),
    ('|', '1|e^x', '2|LN', '3|n!', '−|√x'),
    ('C|OFF', '0|BEG/END', '•|./,', '=|DISP', '+|x²'),
)
ROWS_20S = (
    ('√x|x²|x̄w', 'e^x|10ˣ|x̄,ȳ', 'LN|LOG|Sₓ,Sᵧ', 'y^x|%|x̂,r', '1/x|% CHG|ŷ,r', 'Σ+|Σ−|m,b'),
    ('STO|→P|→R', 'RCL|HYP|π', 'SIN|ASIN|DEG', 'COS|ACOS|RAD', 'TAN|ATAN|GRD', 'R/S|PRGM|RTN'),
    ('INPUT|SWAP|CLPRGM', '+/−|E|', '(|FIX|SCI', ')|ENG|ALL', '←|LOAD|'),
    ('XEQ|GTO|LBL', '7|▼|x≤y?', '8|▲|x=0?', '9|ABS|RND', '÷|IP|FP'),
    ('||', '4|HEX|OCT', '5|DEC|BIN', '6|→HR|→HMS', '×|→DEG|→RAD'),
    ('||', '1|→kg|→lb', '2|→°C|→°F', '3|→cm|→in', '−|→l|→gal'),
    ('C||OFF', '0|./,|Cn,r', '•|SHOW|Pn,r', '=|LAST|n!', '+|CLRG|CLΣ'),
)
STAT_LABELS = {42: 'Σx²', 43: 'Σy²', 44: 'Σxy', 52: 'n', 53: 'Σx', 54: 'Σy'}
STAT_INK = '#a6b6a6'
VIOLET_STAT_INK = '#bea2d7'
MODEL_BOUNDS = {
    '10b': ((151.5, 340, 31, 38), (189.5, 340, 49, 38), (249.5, 340, 53, 38)),
    '20s': ((150.5, 340, 46, 38), (201.5, 340, 46, 38), (261.5, 340, 48, 38)),
}


def draw_nameplate(face, model):
    face.add('compact-group nameplate')
    logo = ElementTree.parse(HERE / 'hp-logo-1979-wordmark.svg').getroot()
    operations = {'moveTo': 'M', 'lineTo': 'L', 'curveTo': 'C'}
    with face.artwork(face.panel_left, 213, 'emblem'):
        for commands in svg_paths(logo, Identity.translate(149, 173).scale(.54, .55)):
            face.path(((operations[op], points) for op, points in commands if op in operations),
                      'white', (345, 213))
    with face.model_number():
        for char, bounds in zip(model.upper(), MODEL_BOUNDS[model], strict=True):
            draw_nameplate_text(face, char, *bounds, 'white', style='pioneer')
    with face.description():
        if model == '10b':
            draw_nameplate_text(face, 'BUSINESS', 947, 338, 267, 40, 'white', style='pioneer-caption')
        else:
            draw_nameplate_text(face, 'SCIENTIFIC', 928, 338, 268, 40, 'white', style='pioneer-caption')
    face.add('compact-group none')


def cash_flow_index(face, x, y, scale, ink, when=''):
    # The printed j has a square dot and a broad hook returning to the left.
    transform = Identity.translate(x, y).scale(scale)
    draw_path(face, 'M 9 0 H 16 V 6 H 9 Z M 9 10 H 16 V 28 '
              'Q 16 39 5 39 H -2 V 33 H 3 Q 9 33 9 27 Z',
              transform, ink, (x, y), when)


def draw_keys(face, buttons, model, new_style, voyager, bold_voyager, greek, exchange, standard_font):
    is_10b = model == '10b'
    left_ink = SHIFT_INK['27s'] if new_style else '#ffd393' if is_10b else '#86d3ff'
    right_ink = '#ffcb89'
    stats_ink = VIOLET_STAT_INK if new_style else STAT_INK
    rows = ROWS_10B if is_10b else ROWS_20S
    legends = {row * 10 + column: label.split('|')
               for row, labels in enumerate(rows, 1) for column, label in enumerate(labels, 1)}
    assert buttons.keys() == legends.keys()
    root_y = voyager_root_y(voyager)
    if is_10b:
        # Hairlines connect the related financial keys and legends.
        for first, last, y in ((11, 15, 1099), (24, 26, 1297)):
            for code in range(first, last):
                x, _, width, _ = buttons[code]
                start = x + width + 8
                face.rect(start, y, buttons[code + 1][0] - 8 - start, 4, 'fill ' + left_ink)
        for start, end in ((454, 510), (644, 726)):
            face.rect(start, 1013, end - start, 4, 'fill ' + left_ink)
    stat_letters = dict(zip(range(11, 17), 'ABCDEF', strict=True))
    for code, (x, y, width, height) in buttons.items():
        primary, left, *right_legends = legends[code]
        right = right_legends[0] if right_legends else ''
        cx = x + width / 2
        face.add(f'\n# Button {code}: {primary or "Shift"}')
        face.add(f'key {code} {x} {y} {width} {height} cover {x-18} {y-62} {width+36} {height+125}')
        solid = left_ink if is_10b and not primary else None
        for when, cy in face.key_states(code, x, y, width, height, shift_ink=solid):
            if not primary:
                if not is_10b:
                    draw_shift_icon(face, code, cx, cy, left_ink if code == 51 else right_ink, when)
            elif primary == 'Σ+':
                sigma_width, plus_width, plus_height = (34, 32, 35) if is_10b else (31, 31, 33)
                fit_glyph(face, font('medium'), 'Σ', cx - 20, cy, sigma_width, 39, 'white', when)
                fit_glyph(face, font('medium'), '+', cx + 20, cy, plus_width, plus_height, 'white', when)
            elif primary == 'CFj':
                primary_text(face, 'CF', cx - 9, cy, 65, when, height=39)
                cash_flow_index(face, cx + 23, cy - 8, 1, 'white', when)
            elif primary == 'M+':
                fit_glyph(face, font('bold'), 'M', cx - 19, cy, 33, 39, 'white', when)
                fit_glyph(face, font('bold'), '+', cx + 20, cy, 30, 31, 'white', when)
            elif primary[0].isupper() and primary != 'R/S':
                width_scale = .92 if not is_10b and 21 <= code <= 25 else 1
                primary_text(face, primary, cx, cy, width - 24, when, width_scale=width_scale,
                             height=44 if code == 31 else 51 if code == 71 else 39,
                             weight='bold' if is_10b else 'medium', tracking=60 if code == 31 else 0)
            else:
                math_legend(face, primary, cx, cy, 'white', bold_voyager, voyager, when)
        gap = (40 if code == 31 else 14) if left and right else 0
        if not is_10b and code == 45:
            gap += legend_parts('M')[0][2] * SHIFT_X_SCALE
        sy = y - 34
        left_scale = right_scale = 1
        if not is_10b:
            if 11 <= code <= 15:
                left_scale = right_scale = 1.18
            if right == 'π':
                right_scale = 1.23
        with face.artwork(cx, sy):
            if left in ('e^x', 'y^x', '√x', '1/x'):
                base = {'e^x': '\ue117', 'y^x': '\ue104'}.get(left)
                if base:
                    scale = 1.3 if is_10b and left == 'y^x' else 1
                    fit_glyph(face, voyager, base, cx - 8 * scale, sy + 3 * scale, 23 * scale, 24 * scale, left_ink)
                    fit_glyph(face, voyager, '\ue103', cx + 12 * scale, sy - 9 * scale, 15 * scale, 15 * scale, left_ink)
                else:
                    math_legend(face, left, cx, sy, left_ink, bold_voyager, voyager)
            elif left == 'N j':
                fit_glyph(face, font('bold'), 'N', cx - 9, sy, 24, 30, left_ink)
                cash_flow_index(face, cx + 7, sy - 8, .78, left_ink)
            elif left:
                if is_10b and code in (42, 43, 44, 52, 53, 54, 64, 75):
                    left_scale = 1.3
                glyph_scales = {'×': 1.6, 'Σ': 1.3} if is_10b else None
                shift_legend(face, left, cx - (legend_width(right) * right_scale + gap) / 2, sy, left_ink,
                             voyager, bold_voyager, greek, exchange, root_y, left_scale, glyph_scales=glyph_scales)
            if right:
                shift_legend(face, right, cx + (legend_width(left) * left_scale + gap) / 2, sy, right_ink,
                             voyager, bold_voyager, greek, exchange, root_y, right_scale, standard_font=standard_font)
        if not is_10b and code in stat_letters:
            left = side_label_left(x, width)
            # Keep the glyph on the native pixel grid with a half-pixel inset.
            px, py = ((left + 3) // 4) * 4 + 15, y + height - 21
            with face.artwork(px, py):
                face.rect(left, py - 32, px + 13 - left, 53, 'fill #353438', 3)
                face.text(stat_letters[code], px, py, 40, 30, 'white', yscale=1.27)
        if code in STAT_LABELS:
            with face.artwork(x + width + 34, y + height + 31):
                shift_legend(face, STAT_LABELS[code], x + width + 34, y + height + 31,
                             stats_ink, voyager, bold_voyager, greek, exchange, root_y)
        if code == 71:
            face.text('ON', cx, y + height + 34, 105, 30, 'white')


def generate(reference, nonpareil, destination):
    voyager = source(nonpareil, 'voyager', '15c')
    bold_voyager = source(nonpareil, 'voyager', '15c', '-Bold')
    greek = source(nonpareil, 'nut', '41c', '-Bold')
    exchange = source(nonpareil, 'voyager', '12c')
    standard_font = standard_shift_font(nonpareil)
    segments = voyager_segments(nonpareil)
    for model in ('10b', '20s'):
        photo = f'real{model}-xxxl'
        bitmap_script = script_at(reference, model)
        script = bitmap_script.decode('cp1252').replace('\r\n', '\n')
        buttons = button_boxes(script)
        blocks = read_blocks(script, 'Annunciator')
        for new_style in ((False, True) if model == '10b' else (False,)):
            variant = f'real{model}-new' if new_style else f'real{model}'
            directory = destination / f'{variant}-xxxl'
            directory.mkdir(parents=True, exist_ok=True)
            name = f'{variant}-adaptive'
            face = PioneerFace()
            case = dict(case_color=BLACK_CASE, keyboard_plate=NEW_STYLE_BLACK_KEYBOARD) if new_style else {}
            bezel = None if model == '10b' else '#615e65 #555359'
            draw_case(face, name, bezel=bezel, rim='#575157 #625b65', plate_lift=136,
                      top_row=None, screen_bezel=ScreenBezel.HYBRID, screen_tones=HYBRID_SCREEN_TONES,
                      finish=PlateFinish.FLAT, **case)
            draw_nameplate(face, model)
            face.add('display 142 526 1063 193 lcd #141410')
            face.add('digits 12 142 526 84 137')
            bert_annunciators(face, blocks, directory / f'{name}-annunciators-regular.ttf', segments,
                              single_shift=model == '10b')
            draw_keys(face, buttons, model, new_style, voyager, bold_voyager, greek, exchange, standard_font)
            add_compact_layout(face)
            (directory / f'{name}.face').write_text('\n'.join(face.lines) + '\n', encoding='utf-8')
            colors = ('#a3b5ad', '#879a90', '#6d7e73', '#506157', *(['#000000'] * 4))
            lcd = ''.join(f'\tColor {i} ' + ' '.join(str(int(rgb[j:j+2], 16)) for j in (1, 3, 5))
                          + '\n' for i, rgb in enumerate(colors))
            title = model.upper() + (' New Style' if new_style else '')
            keyboard = 'keyb10b-single-shift.kmi' if model == '10b' else 'keyb10b.kmi'
            write_kml(script, directory, name, photo, model, keyboard, lcd, model_title=title)
            copy_pioneer_fonts(directory, name)
            # The original maps predate the separate single- and dual-shift scripts.
            if destination != HERE:
                copyfile(HERE / directory.name / keyboard, directory / keyboard)
            copyfile(reference / f'{model}.ico', directory / f'{model}.ico')
            if not new_style:
                photo_script = photo_kml_bytes(bitmap_script, title)
                photo_script = photo_script.replace(b'"keyb10b.kmi"', f'"{keyboard}"'.encode())
                (directory / f'{photo}.kml').write_bytes(photo_script)
                copyfile(reference / f'{photo}.png', directory / f'{photo}.png')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('reference', type=Path)
    parser.add_argument('nonpareil_tools', type=Path)
    parser.add_argument('--destination', type=Path, default=HERE)
    args = parser.parse_args()
    generate(args.reference, args.nonpareil_tools, args.destination)
    layout.finish()
