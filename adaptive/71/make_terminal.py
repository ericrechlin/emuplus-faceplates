#!/usr/bin/env python3
"""Generate the Large Screen faceplates from the Adaptive HP-71B.

The side keyboard uses the original key art, legends and KML IDs.
"""
import os
import re

import layout

HERE = str(layout.stage() / 'real71b-adaptive')
SOURCE = os.path.join(HERE, 'real71b-adaptive-full.face')


CUT = 447                                   # the original height of the right-hand separator
GLASS_X, GLASS_Y, GLASS_W = 200, 110, 1980
HINT_OFFSET, HINT_HEIGHT = 52, 160
BEZEL_TRIM, BEZEL_RADIUS = 6, 19
# The glass trim extends one unit below the display. The hint panel has
# 51 units of medium brown on each side, inside the six-unit outer trim.
BEZEL_DEPTH = 2 * HINT_OFFSET + HINT_HEIGHT - 1 + BEZEL_TRIM
COMMANDS = {'M': 1, 'L': 1, 'Q': 2, 'C': 3}  # points after each command of a path


def number(token):
    try:
        return float(token)
    except ValueError:
        return None


def put(value):
    text = '%.2f' % value
    text = text.rstrip('0').rstrip('.')
    return '0' if text in ('', '-0') else text


def shift(y):
    return y + DY if y >= CUT else y


# The statements of the display window and of the nameplate, which the glass replaces
REMOVED = (
    'rect 244 116 1353 233 ',                 # the bezel of the LCD window
    'rect 249 118 1344 227 ',
    'rect 302 138 1238 194 ',                 # the panel of the LCD
    'rect 302 138 1238 29 ',
    'rect 1656 116 572 282 ',                 # the nameplate and the card reader
    'rect 1660 120 564 114 ',
    'rect 1665 126 554 102 ',
    'rect 1660 238 564 156 ',
    'rect 1666 244 552 144 ',
)
NAMEPLATE_START = '# HP mark and wordmark'
NAMEPLATE_END = '# The keys.'

def bezel(x, y, w, h, bottom, hints=True):
    glass_end = y + h
    frame_x, frame_y, frame_w = x - 62, y - 20, w + 124
    frame_h = bottom - frame_y
    inset = BEZEL_TRIM
    # Use the same inset around each edge, including the rounded corners.
    out = [
        f'rect {frame_x} {frame_y} {frame_w} {frame_h} radius {BEZEL_RADIUS} fill #aa967c texture brushed 0 6 1 4202 phase item',
        f'rect {frame_x + inset} {frame_y + inset} {frame_w - 2 * inset} {frame_h - 2 * inset} '
        f'radius {BEZEL_RADIUS - inset} fill #61584c',
        f'rect {x - 6} {y - 6} {w + 12} {h + 7} radius 8 fill #231f1a',
    ]
    if hints:
        out.append(f'rect {x} {glass_end + HINT_OFFSET} {w} {HINT_HEIGHT} fill #d9c8b1')
    return out


# Carry the lower (right-hand) separator straight across the keyboard.
# Neighboring spans overlap to cover their antialiased edges.
KEYBOARD_FIELD = (
    'rect 113 447 2165 28 gradient #302e2d #0a0908 vertical',
    'rect 113 470 2165 12 gradient #302b29 #514c4c vertical',
    'rect 120 475 1384 665 gradient #322d2c #3d3a3b horizontal',
    'rect 1500 475 634 665 gradient #3d3a3b #48474a horizontal',
    'rect 2130 475 138 665 gradient #48474a #504e4f horizontal',
    'rect 2256 484 6 655 fill #504e50',
    'rect 2260 484 7 655 fill #6a6c6e',
    'rect 2274 475 7 668 fill #4a4646',
    'path #e9e1db M 115 480 L 2275 480 L 2275 1146 L 115 1146'
    ' M 124 488 L 124 1137 L 2266 1137 L 2266 488',
)

# Body panels whose shared edge could otherwise expose the darker base.
BODY_OVERLAPS = {
    'rect 0 0 5 620 ': 'rect 0 0 6 624 ',
    'rect 5 0 49 550 ': 'rect 5 0 51 554 ',
    'rect 5 550 49 669 ': 'rect 5 550 51 669 ',
    'rect 54 0 26 1219 ': 'rect 54 0 30 1219 ',
    'rect 80 0 10 1219 ': 'rect 80 0 13 1219 ',
    'rect 90 0 6 1219 ': 'rect 90 0 9 1219 ',
    'rect 96 0 12 1219 ': 'rect 96 0 16 1219 ',
    'rect 108 0 6 300 ': 'rect 108 0 8 304 ',
    'rect 113 0 2165 48 ': 'rect 113 0 2165 52 ',
    'rect 113 48 2165 399 ': 'rect 113 48 2165 402 ',
    'rect 90 1154 1210 51 ': 'rect 90 1154 1214 53 ',
    'rect 1300 1154 1076 51 ': 'rect 1300 1154 1076 53 ',
    'rect 0 1205 1500 10 ': 'rect 0 1205 1504 10 ',
}

BODY_EDGE_COLORS = {
    '#332d26 #6c6968': '#332d26 #433932',
    '#858586 #5f5d60': '#514338 #3d332b',
    '#5f5d60 #4f4d4e': '#3d332b #3d352f',
    '#4f4d4e #555757': '#3d352f #4a4037',
}


ANNUNCIATOR_X = {4: 40, 5: 109, 6: 192, 7: 314, 11: 418, 12: 455, 13: 492,
                 20: 1329, 21: 1363, 22: 1394, 23: 1428, 24: 1462, 28: 1506,
                 29: 1572, 30: 1631, 31: 1749, 32: 1859}


def annunciator(line, glass_h, glass_w=GLASS_W, glass_x=GLASS_X, glass_y=GLASS_Y):
    m = re.match(r'annunciator (\d+) (-?[\d.]+) (-?[\d.]+) (\d+) (\d+) (.*)', line)
    n, w, h = int(m.group(1)), int(m.group(4)), int(m.group(5))
    y = glass_y + glass_h + (HINT_OFFSET - h) // 2
    x = glass_x + round(ANNUNCIATOR_X[n] * glass_w / GLASS_W)
    return 'annunciator %d %d %d %d %d %s' % (n, x, y, w, h, m.group(6).replace("yscale 1.2 ", ""))


def split_quoted(line):
    """The statement up to its quoted string, and that string with what follows it"""
    start = line.find('"')
    if start < 0:
        return line, ''
    end = line.find('"', start + 1)
    while end > 0 and line[end - 1] == '\\':
        end = line.find('"', end + 1)
    return line[:start].rstrip(), line[start:]


def move_item(tokens):
    """The numbers of one item, rect, ellipse, line, text, path or path+, with its y shifted"""
    kind = tokens[0]
    if kind in ('rect', 'ellipse'):
        x, y, w, h = (number(t) for t in tokens[1:5])
        if y >= CUT:
            y += DY
        elif y + h >= CUT:
            h += DY                       # it crosses the cut: it grows
        tokens[1:5] = [put(x), put(y), put(w), put(h)]
    elif kind == 'line':
        for i in (2, 4):                  # y1, y2
            tokens[i] = put(shift(number(tokens[i])))
    elif kind == 'text':
        tokens[2] = put(shift(number(tokens[2])))
    if kind in ('text', 'path'):
        if 'uniform' in tokens:           # the anchor of a uniform scale
            i = tokens.index('uniform')
            tokens[i + 2] = put(shift(number(tokens[i + 2])))
    if kind in ('path', 'path+'):
        first = next(i for i, t in enumerate(tokens) if t in COMMANDS)
        i = first
        while i < len(tokens) and tokens[i] in COMMANDS:
            i += 1                      # the command letter, then its points: x and y each
            for _ in range(COMMANDS[tokens[i - 1]]):
                tokens[i + 1] = put(shift(number(tokens[i + 1])))
                i += 2
    return ' '.join(tokens)


def move(line):
    head, tail = split_quoted(line)
    tokens = head.split()
    if not tokens:
        return line
    kind = tokens[0]
    rest = (' ' + tail) if tail else ''
    if kind == 'size':
        tokens[2] = str(int(tokens[2]) + DY)
        return ' '.join(tokens)
    if kind == 'stretch-anchor' and len(tokens) == 3:
        tokens[2] = put(shift(number(tokens[2])))
        return ' '.join(tokens)
    if kind == 'key':
        tokens[3] = put(shift(number(tokens[3])))            # y
        if 'cover' in tokens:
            i = tokens.index('cover')
            tokens[i + 2] = put(shift(number(tokens[i + 2])))
        return ' '.join(tokens)
    if kind == 'when' and tokens[1] == 'key':
        return ' '.join(tokens[:4]) + ' ' + move_item(tokens[4:]) + rest
    if kind in ('rect', 'ellipse', 'line', 'text', 'path', 'path+'):
        return move_item(tokens) + rest
    return line


def write_face(target, glass_h):
    global DY
    bezel_bottom = GLASS_Y + glass_h + BEZEL_DEPTH
    DY = bezel_bottom + 18 - CUT
    lines = open(SOURCE, encoding='utf-8').read().split('\n')
    out = []
    in_nameplate = False
    in_separator = False
    replaced = False
    annunciators_written = False
    for line in lines:
        if line.startswith('rect 113 403 20 46 '):
            out.append('# The straight separator, keyboard field, and silver band.')
            out.extend(map(move, KEYBOARD_FIELD))
            in_separator = True
        if line.startswith('# The bottom edge:'):
            in_separator = False
        if in_separator:
            continue
        for old, new in BODY_OVERLAPS.items():
            if line.startswith(old):
                line = new + line[len(old):]
                break
        for old, new in BODY_EDGE_COLORS.items():
            line = line.replace(old, new)
        if line.startswith(NAMEPLATE_START):
            in_nameplate = True
            continue
        if line.startswith(NAMEPLATE_END):
            in_nameplate = False
            out.append(line)
            continue
        if in_nameplate:
            continue
        if line.startswith('# The display:'):
            out.append('# The terminal glass and the HP-71B indicator strip.')
            continue
        if line.startswith('display '):
            out.append('display %d %d %d %d #9c9b8f #0a0a0a' % (GLASS_X, GLASS_Y, GLASS_W, glass_h))
            continue
        if line.startswith('annunciator '):
            out.append(annunciator(line, glass_h))
            annunciators_written = True
            continue
        if line.startswith(REMOVED):
            if not replaced:
                out.extend(bezel(GLASS_X, GLASS_Y, GLASS_W, glass_h, bezel_bottom))
                replaced = True
            continue
        if line.startswith('# The champagne surround and the glass inside its window'):
            out.append('# The champagne surround, and the screen where the LCD and the nameplate were')
            continue
        if line.startswith('# The rounded nameplate and the empty holder for the card reader'):
            continue
        out.append(move(line))
    assert replaced and annunciators_written
    open(os.path.join(HERE, target), 'w', encoding='utf-8', newline='\n').write('\n'.join(out).rstrip('\n') + '\n')


def translate(line, dx, dy, extra_width=0):
    head, tail = split_quoted(line)
    parts = head.split()
    if not parts or parts[0] == '#' or parts == ['stretch-anchor', 'none']:
        return line

    start = 4 if parts[0] == 'when' else 0
    kind = parts[start]

    def point(i, x_offset=dx):
        parts[i] = put(float(parts[i]) + x_offset)
        parts[i + 1] = put(float(parts[i + 1]) + dy)

    if kind == 'key':
        point(2)
        point(7)
        parts[4] = put(float(parts[4]) + extra_width)
        parts[9] = put(float(parts[9]) + extra_width)
    elif kind == 'rect':
        # Extend the surface and keep its right highlight the original width.
        w = float(parts[start + 3])
        point(start + 1, dx + (extra_width if w <= 3 and 'cap_right' in parts else 0))
        if w > 3:
            parts[start + 3] = put(w + extra_width)
    elif kind in ('text', 'stretch-anchor'):
        point(start + 1, dx + extra_width / 2)
    if 'uniform' in parts:
        point(parts.index('uniform') + 1, dx + extra_width / 2)
    if kind in ('path', 'path+'):
        i = next(i for i, t in enumerate(parts) if t in COMMANDS)
        while i < len(parts) and parts[i] in COMMANDS:
            count = COMMANDS[parts[i]]
            i += 1
            for _ in range(count):
                point(i)
                i += 2
    return ' '.join(parts) + (' ' + tail if tail else '')


def end_line(keys, center, top):
    # The full keyboard's END LINE is tall. Use the same cap shape and
    # highlights as the adjacent =, with the original END LINE legends.
    width = 203
    dx, dy = center - (1440 + (99 + width) / 2), top - 685
    out = []
    for line in keys[210]:
        if line.startswith(('key ', 'rect ')) or line.startswith(('when key 210 0 rect ', 'when key 210 1 rect ')):
            out.append(translate(line.replace('key 210 ', 'key 310 '), dx, dy, width))
    for state in (0, 1):
        out.extend([
            f'when key 310 {state} text {center} {top + 27} 35 white center bold "END LINE"',
            f'when key 310 {state} text {center} {top + 67} 23 blue center bold "CMDS"',
        ])
    return out + [f'text {center} {top - 25} 26 orange center "RES"']


def side_body(width, height):
    return [
        f'rect 0 0 {width} {height} radius 32 fill #282221 texture grain 22 6 5917 adaptive',
        f'rect 40 26 {width - 80} {height - 50} radius 19 fill #d7c3a6 texture brushed 0 6 1 4202 phase item',
    ]


def write_side_face(cols, rows):
    glass_x, glass_y = GLASS_X - 52, GLASS_Y - 35
    glass_w = 1560 if cols == 40 else 2000
    glass_h = glass_w * rows * 2 // cols
    width = glass_x + glass_w + 865
    # The bottom of either bezel and the keyboard share the same inset.
    bottom_gap = 35
    height = glass_y + glass_h + BEZEL_DEPTH + bottom_gap
    # Leave room below the indicators and above the side keyboard.
    compact_height = max(height - HINT_HEIGHT - 40, 1561)
    compact_reader = (cols, rows) == (80, 25)
    reader_height = 128
    if compact_reader:
        compact_height -= reader_height
    field = glass_x + glass_w + 75
    field_top = height - bottom_gap - 1200
    first = field + 107
    pitch = 174
    lines = open(SOURCE, encoding='utf-8').read().splitlines()
    header = lines[:lines.index('# The body, and the bands along its left and right edges')]
    header[3] = f'size {width} {height}'
    out = header + [
        'background clear',
        f'compact 0 0 {width} {compact_height}',
        *side_body(width, compact_height),
        'compact-group hints',
        *side_body(width, height),
        'compact-group none',
        f'display {glass_x} {glass_y} {glass_w} {glass_h} #9c9b8f #0a0a0a',
        'matrix 1 1',
        *bezel(glass_x, glass_y, glass_w, glass_h, compact_height - bottom_gap, hints=False),
        'compact-group hints',
        *bezel(glass_x, glass_y, glass_w, glass_h, height - bottom_gap),
        'compact-group none',
    ]
    out.extend(annunciator(line, glass_h, glass_w, glass_x, glass_y)
               for line in lines if line.startswith('annunciator '))
    plate_x = field + (736 - 572) // 2
    out.append('# The nameplate and card reader stay at the top of the face.')
    if compact_reader:
        # The keyboard covers the short housing until compact mode moves it up.
        out.extend([
            'compact-group nameplate',
            f'rect {plate_x} 455 572 {254 - reader_height} radius 14 fill #211d1b',
            'compact-group hints',
        ])
    out.append(f'rect {plate_x} 55 572 254 radius 14 fill #211d1b')
    if compact_reader:
        out.append('compact-group none')
    out.extend([
        f'rect {plate_x + 4} 59 564 114 radius 11 fill #625a55',
        f'rect {plate_x + 9} 65 554 102 radius 8 gradient #4c4949 #373334 vertical',
    ])
    if compact_reader:
        out.append('compact-group hints')
    out.extend([
        f'rect {plate_x + 4} 177 564 {reader_height} radius 11 fill #645950 texture brushed 0 6 1 4202 phase item',
        f'rect {plate_x + 10} 183 552 116 radius 8 fill #e5d5c2 texture brushed 0 6 1 4202 phase item',
    ])
    if compact_reader:
        out.append('compact-group none')
    nameplate = lines[lines.index(NAMEPLATE_START + " from the 1979 SVG, and the model designation."):
                      lines.index('# The keys. A key is its Button block of the KML; its cover is what a press repaints.')]
    out.extend(translate(line, plate_x - 1656, -61) for line in nameplate)
    out.extend([
        '# The keyboard is anchored to the bottom of both layouts.',
        'compact-group keyboard',
        f'rect {field} {field_top} 736 1200 radius 19 fill #251e1b',
        f'rect {field + 6} {field_top + 6} 724 1188 radius 14 gradient #322d2c #3d3a3b horizontal',
    ])
    keys = {int(block.split(':', 1)[0]): block.splitlines()[1:]
            for block in '\n'.join(lines).split('\n# key ')[1:]}
    keys[401].append(keys[414].pop())
    for row, codes in enumerate([
        (308, 0, 408, 309), (0, 405, 409, 406), (310, 0, 210, 407),
        (111, 112, 113, 114), (211, 212, 213, 214),
        (311, 312, 313, 314), (411, 412, 413, 414), (401, 402, 403, 404),
    ]):
        top = field_top + 61 + row * 143
        for col, code in enumerate(codes):
            if not code:
                continue
            center = first + pitch * col
            if code == 408 or row == 1:
                center -= pitch // 2
            if code == 310:
                out.extend(end_line(keys, center + pitch // 2, top))
                continue
            _, _, x, y, w, _ = keys[code][0].split()[:6]
            out.extend(translate(line, center - float(x) - float(w) / 2, top - float(y))
                       for line in keys[code])
    out.extend([
        'compact-group none',
        'compact-hide hints',
        f'compact-move keyboard 0 {compact_height - height}',
    ])
    if compact_reader:
        out.append('compact-move nameplate 0 -400')
    target = os.path.join(HERE, f'real71b-terminal-side-{cols}x{rows}.face')
    with open(target, 'w', encoding='utf-8', newline='\n') as stream:
        stream.write('\n'.join(out).rstrip('\n') + '\n')


if __name__ == '__main__':
    write_face('real71b-terminal.face', 1280)
    write_face('real71b-terminal-tall.face', 2528)
    for size in ((40, 25), (80, 25), (80, 43), (80, 50), (80, 60)):
        write_side_face(*size)
    layout.finish()
