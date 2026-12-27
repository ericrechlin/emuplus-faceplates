"""Lay out the checked-in 37-key Pioneer Adaptive artwork in landscape."""
from pathlib import Path
import re

import layout

SKINS = layout.stage()
LEFT_KEYS = (0, -284)
RIGHT_KEYS = (1228, -1074)
LCD = (0, -282)


def translate(line, dx, dy):
    """Move origins and Bezier vertices, preserving sizes, styles and quoted text."""
    words = re.findall(r'"[^"]*"|\S+', line)
    if not words or words[0] == '#':
        return line
    start = 4 if words[0] == 'when' else 0
    command = words[start]
    pairs = []
    if command in ('rect', 'text', 'display', 'stretch-anchor'):
        if words[start + 1] != 'none':
            pairs.append(start + 1)
    elif command in ('key', 'annunciator', 'digits'):
        pairs.append(start + 2)
        if 'cover' in words:
            pairs.append(words.index('cover') + 1)
    elif command in ('path', 'path+'):
        for i, word in enumerate(words):
            if word in ('M', 'L', 'Q', 'C'):
                count = {'M': 1, 'L': 1, 'Q': 2, 'C': 3}[word]
                pairs.extend(range(i + 1, i + 1 + 2 * count, 2))
    elif command != 'matrix':
        raise ValueError(f'Unexpected Pioneer component: {line}')
    if 'uniform' in words:
        pairs.append(words.index('uniform') + 1)
    for i in pairs:
        for j, delta in enumerate((dx, dy), i):
            if delta:
                words[j] = f'{float(words[j]) + delta:.6f}'.rstrip('0').rstrip('.')
    return ' '.join(words)


def material(rect):
    return re.search(r'\b(?:gradient|fill) .*', rect)[0]


def stepped_panel(inset, bottom_left, bottom_right, paint, flat):
    """Rounded shoulders above the display and the lower right nameplate."""
    left, shoulder, right = 55 + inset, 1302 - inset, 2520 - inset
    top, shelf = 61 + inset, 248 + inset
    radius = 55 - inset
    # The upper insert steps down to the first row. The keyboard backing
    # has a common bottom edge and rounds both outside corners.
    if bottom_left == bottom_right:
        bottom = (f'L {right} {bottom_right-radius} Q {right} {bottom_right} {right-radius} {bottom_right} '
                  f'L {left+radius} {bottom_left} Q {left} {bottom_left} {left} {bottom_left-radius}')
    else:
        bottom = (f'L {right} {bottom_right} L 1330 {bottom_right} '
                  f'Q 1300 {bottom_right} 1300 {bottom_right+30} L 1300 {bottom_left-30} '
                  f'Q 1300 {bottom_left} 1270 {bottom_left} L {left} {bottom_left}')
    colors, texture, parameters = paint.partition(' texture ')
    color = colors.split()[1] + texture + parameters
    # Flat wordmarks are printed on the panel across the full upper band.
    shoulder_path = '' if flat else (
        f'L {shoulder-radius} {top} Q {shoulder} {top} {shoulder} {top+radius} '
        f'L {shoulder} {shelf-36} Q {shoulder} {shelf} {shoulder+36} {shelf} ')
    if flat:
        shelf = top
    return (f'path {color} M {left} {top+radius} Q {left} {top} {left+radius} {top} '
            f'{shoulder_path}'
            f'L {right-radius} {shelf} Q {right} {shelf} {right} {shelf+radius} {bottom} '
            f'L {left} {top+radius}')


def shade(start, end, fraction):
    a, b = bytes.fromhex(start[1:]), bytes.fromhex(end[1:])
    return '#' + bytes(round(x + (y-x) * fraction) for x, y in zip(a, b)).hex()


def shadow_bends(paint):
    # Paths have solid fills. Nest the two curves at two-unit intervals,
    # sampling the straight gradient halfway through each band. The straight
    # runs overlap their ends and the upper panel covers their inner edges.
    _, start, end, *texture = paint.split()
    for depth in range(34, 0, -2):
        color = shade(start, end, (depth - 1) / 34)
        fill = ' '.join([color, *texture])
        right, left = 452 + depth, 646 + depth
        yield (f'path {fill} M 1330 {right} Q 1300 {right} 1300 {right+30} '
               f'L 1296 {right+30} L 1296 450 L 1334 450 L 1334 {right} '
               f'M 1300 {left-30} Q 1300 {left} 1270 {left} L 1266 {left} L 1266 614 L 1300 614')


def landscape(lines, *, wide_legends):
    shell = next(i for i, line in enumerate(lines) if line.startswith('rect '))
    sep = lines.index('compact-group separator')
    panel = lines[next(i for i in range(shell, sep) if lines[i].startswith('rect 64 ')):sep]
    trim = next((s for s in panel if s.startswith('rect 64 910 ')), None)
    keyboard = material(panel[panel.index(trim)+1] if trim else panel[0])
    upper = material(next((s for s in panel if s.startswith('rect 70 ')), panel[0]))
    glass = sep + 3
    row = lines[glass] if lines[glass].startswith('rect 70 962 ') else None
    if row:
        glass += 1
    plate = lines.index('compact-group nameplate')
    display = lines.index('compact-group none', plate) + 1

    flat = lines[lines.index('# artwork emblem', plate) + 2].startswith('path ')
    result = [s.replace('size 1352 2510', 'size 2572 1404') for s in lines[:shell]]
    # Compact's rectangular surfaces sit underneath the Full shell.
    # The 32SII's two-color shift legends extend beyond the normal crop.
    # Its deeper bezel also needs more clearance above the left keyboard.
    left, right, top = (52, 2520, 232) if wide_legends else (76, 2496, 246)
    # Both parts of the Compact trim share one gradient. End the shorter
    # part at the same shade and overlap the edges to cover the keyboard.
    _, start, end, *texture = upper.split()
    short = ' '.join(['gradient', start, shade(start, end, (486-top)/(680-top)), *texture])
    result += [f'rect {left} {top} {right-left} {1318-top} {keyboard}',
               f'rect {left} {top} {1300-left} {680-top} {upper}',
               f'rect 1300 {top} {right-1300} {486-top} {short}',
               f'rect 1296 {top} 8 {486-top} {short}']
    # Compact begins 48 (or 62) pixels farther down the source. Its rim
    # fits between that edge and the glass. Cropping through Full's upper
    # corner arcs used to expose a horizontal shelf inside each corner.
    crop_y = 294
    screen_move = top - 96
    glass_y = 183 + screen_move
    for j, inset in enumerate((6, 14)):
        words = translate(lines[glass+j], *LCD).split()
        bottom = int(words[2]) + int(words[4]) + screen_move
        rim_y = crop_y + inset
        words[2], words[4] = str(rim_y), str(bottom-rim_y)
        words[6] = str(min(int(words[6]), glass_y-rim_y))
        result.append(' '.join(words))
    result.append('compact-group surround')
    for s in lines[shell:shell+3]:
        result.append(s.replace('1352 2510', '2572 1404').replace('1334 2493', '2554 1387'))
    result += [stepped_panel(0, 1326, 1326, 'fill #161518', flat),
               stepped_panel(8, 1316, 1316, keyboard, flat)]
    if trim:
        result += [stepped_panel(8, 1316, 1316, material(trim), flat),
                   stepped_panel(15, 1309, 1309, keyboard, flat)]
    shadow = material(lines[sep+1])
    result += [stepped_panel(14, 680, 486, shadow, flat),
               *shadow_bends(shadow),
               stepped_panel(15, 646, 452, upper, flat),
               f'rect 70 646 1200 34 {shadow}',
               f'rect 1330 452 1175 34 {shadow}', 'compact-group none']
    if row:
        result.append(row.replace('70 962 1214 211', '70 680 1230 211'))
    result.append('compact-group screen-trim')
    for component in lines[glass:plate]:
        if component.startswith(('rect 128 ', 'rect 125 ')):
            result.append('compact-group screen')
        result.append(translate(component, *LCD))
    for role, dx, group, edge in (
            ('emblem', 1900, 'badge', right), ('model', 1220, 'title', 1300),
            ('description', 1220, 'title', right)):
        begin = lines.index('# artwork ' + role, plate, display)
        end = lines.index('stretch-anchor none', begin)
        anchor_y = int(lines[begin+1].split()[2])
        dy = 133 - anchor_y if role == 'emblem' else 0
        result += ['compact-group ' + group, lines[begin], f'stretch-anchor {edge} {anchor_y+dy}',
                   *(translate(s, dx, dy) for s in lines[begin+2:end+1])]

    result.append('compact-group screen')
    digits = any(s.startswith('digits ') for s in lines)
    offset = LCD
    for s in lines[display:]:
        if s.startswith('compact '):
            break
        if digits and s.startswith('annunciator 0 '):
            result.append('compact-group none')  # digit electrodes follow the display
        if s.startswith('# Button '):
            code = int(s.split()[2][:-1])
            offset = LEFT_KEYS if code < 40 else RIGHT_KEYS
            if code == 71:
                result.append('compact-group none')
        if re.match(r'^key [1-6] ', s):
            result += ['compact-group screen', translate(s, *LCD), 'compact-group none']
            continue
        if s.startswith('# artwork medallion'):
            result.append('compact-group anniversary')
            offset = (380, 0)
        elif s.startswith('# artwork slogan'):
            result.append('compact-group none')
            offset = (1220, -1092)
        # The 14B prints lines between keys after emitting both key blocks.
        if s == 'stretch-anchor 1284 128' and offset == (380, 0):
            result.append('stretch-anchor 1300 128 compact-x 1300')
        elif s == 'stretch-anchor 1291 2377' and offset == (1220, -1092):
            result.append(f'stretch-anchor {right} 1285')
        elif re.fullmatch(r'rect .* 2\.6 radius 1 fill orange', s):
            bracket_offset = LEFT_KEYS if float(s.split()[2]) < 1550 else RIGHT_KEYS
            result.append(translate(s, *bracket_offset))
        else:
            result.append(translate(s, *offset))
    result += ['compact-group none', f'compact {left} {crop_y} {right-left} {1318-crop_y}', 'compact-hide surround',
               'compact-hide badge', f'compact-move screen 0 {top-96}', 'compact-move title 0 33',
               'compact-hide screen-trim']
    if 'compact-group anniversary' in result:
        result.append('compact-move anniversary 342 278')
    return '\n'.join(result) + '\n'


def generate(portrait):
    lines = portrait.read_text().splitlines()
    if sum(s.startswith('# Button ') for s in lines) != 37:
        return
    name = portrait.stem
    target = name + '-landscape'
    directory = portrait.parent
    (directory / (target + '.face')).write_text(landscape(lines, wide_legends=name.startswith('real32sii-')))
    settings = directory / (name + '-global.kmi')
    primary = re.sub(rb'^[ \t]*AlternateFace[^\n]*\n', b'', settings.read_bytes(), flags=re.M)

    def paired(data, alternate):
        return re.sub(rb'(?m)^(([ \t]*)Face[ \t]+"[^"]+")',
                      lambda m: m[1] + b'\n' + m[2] + f'AlternateFace "{alternate}.face"'.encode(), data)
    settings.write_bytes(paired(primary, target))
    (directory / (target + '-global.kmi')).write_bytes(
        paired(primary.replace(portrait.name.encode(), (target + '.face').encode()), name))
    full = portrait.with_suffix('.kml').read_bytes()
    full = full.replace((name + '-global.kmi').encode(), (target + '-global.kmi').encode())
    full = full.replace(b', Adaptive"', b', Adaptive Landscape"')
    (directory / (target + '.kml')).write_bytes(full)
    if not (directory / (name + '-compact.kml')).exists():
        return
    compact = full.replace(b' Landscape"', b' Landscape (Compact)"').replace(b'\nEnd', b'\n\tCompact\nEnd', 1)
    (directory / (target + '-compact.kml')).write_bytes(compact)


if __name__ == '__main__':
    for portrait in sorted(SKINS.glob('real*/*-adaptive.face')):
        generate(portrait)
    layout.finish()
