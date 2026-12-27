"""Lay out the approved portrait artwork at its original scale.

Run directly to rebuild the landscapes from the committed portraits.
No source photos or outline fonts are needed.
"""
from decimal import Decimal
from math import exp
from pathlib import Path

import layout


LCD = (0, -126)
UPPER = (0, -232)
KEYPAD = (954, -988)
BADGE = (954, 0)


def translate(line, offset, *, keep_x=False, keep_label=False):
    """Move geometry, including path controls, per-key covers and stretch pivots."""
    words = line.split()
    start = 4 if words[0] == 'when' else 0
    command = words[start]

    def point(index):
        for axis, shift in enumerate(offset):
            if shift:
                value = words[index + axis]
                # The graph uses fixed decimals. On the keypad only the
                # single trailing .0 on whole-number X positions is retained.
                fixed_x = keep_x and axis == 0 and (offset == BADGE or value.endswith('.0'))
                if fixed_x or (keep_label and index == start + 1):
                    words[index + axis] = str(Decimal(value) + shift)
                else:
                    words[index + axis] = f'{float(value) + shift:.6f}'.rstrip('0').rstrip('.')

    if command in ('rect', 'ellipse', 'text', 'display', 'stretch-anchor') and words[start+1] != 'none':
        point(start+1)
    elif command in ('key', 'annunciator'):
        point(start+2)
    for option in ('cover', 'uniform'):
        if option in words:
            point(words.index(option)+1)
    if command in ('path', 'path+'):
        # A long outline is split: the 'path' line then holds only the paint and
        # its 'uniform' anchor, and the points follow on 'path+' lines.
        if command == 'path':
            i = words.index('M') if 'M' in words else len(words)
        else:
            i = start+1
        while i < len(words):
            if words[i] in ('M', 'L', 'Q', 'C', 'Z'):
                i += 1
            else:
                point(i)
                i += 2
    return ' '.join(words)


def case48(source, model):
    """Widen the case, stepping the upper faceplate down beneath the menu row."""
    def rect(prefix, geometry):
        original = next(line for line in source if line.startswith('rect ' + prefix + ' '))
        return 'rect ' + geometry + ' ' + original.split(' ', 5)[5]

    art = ['compact-group shell']
    for prefix, geometry in [
        ('0 0 1045 196', '0 0 1999 196'), ('0 0 1045 2326', '0 0 1999 1314'),
        ('8 6 1029 196', '8 6 1983 196'), ('8 6 1029 2311', '8 6 1983 1299'),
        ('47 36.5', '47 36.5 1905 1220'),
    ]:
        art.append(rect(prefix, geometry))
    if '# artwork alignment' in source:
        i = source.index('# artwork alignment')
        # The 48S draws the alignment mark before the inset rim.
        position = len(art) - (model == '48s')
        art[position:position] = source[i:source.index('stretch-anchor none', i)+1]
    art.extend(['compact-group none', rect('52 42', '52 42 1895 1208'),
                rect('53 43', '53 43 1893 419'),
                rect('53 852', '53 435 951 327'),
                rect('53 992', '53 758 951 19'), rect('53 992', '1004 442 942 19')])
    return art


def case38():
    grain = 'texture grain 10 4 5917 adaptive'
    return [
        'compact-group shell',
        f'rect 0 0 1999 1314 radius 24 gradient #181e20 #72787f horizontal {grain}',
        f'rect 11 5 1980 1299 radius 18 fill shell {grain}',
        f'rect 16 12 1970 1278 radius 13 gradient #414850 #51585f horizontal {grain}',
        'compact-group none',
        f'rect 22 17 1957 1250 radius 12 fill shell {grain}',
        'rect 44 633 966 631 radius 8 gradient #171e20 #263438',
        'rect 49 639 956 620 radius 5 fill teal',
        'rect 49 639 956 439 radius 4 fill slate',
        'rect 82 705 886 13 fill #4d696e',
        'rect 1003 444 960 820 radius 8 gradient #171e20 #263438',
        'rect 1008 450 950 809 radius 5 fill teal',
    ]


def landscape(source, model):
    is38 = model == '38g'
    # Keep the original decimal precision of the 48G and 48G+ artwork
    # and the ON label on all three variants that share a folder.
    g_series = model in ('48g', '48gp')
    first_rect = next(i for i, line in enumerate(source) if line.startswith('rect '))
    art = source[:first_rect]
    art[art.index('size 1045 2326')] = 'size 1999 1314'
    art.extend(case38() if is38 else case48(source, model))
    # Screen bevel and nameplate are independent on all three models.
    bevel = 'rect 54 169 ' if is38 else 'rect 85 199 '
    start = next(i for i, line in enumerate(source) if line.startswith(bevel))
    nameplate = source.index('compact-group nameplate')
    stop = source.index('compact-group ridge') if is38 else nameplate
    art.extend(translate(line, LCD) for line in source[start:stop])
    end = source.index('compact-group none', nameplate)
    if not is38:
        art.append('compact-group nameplate')   # lowered in Compact: the shell above it is hidden there
    keep_x = False
    for line in source[nameplate+1:end]:
        if line.startswith('# artwork '):
            keep_x = g_series and line in ('# artwork graph', '# artwork description: 32K RAM')
        # The mould mark above the 38G badge starts six units above the Compact crop.
        if is38 and line.startswith('path #14191c '):
            art.append('compact-group mark')
        art.append(translate(line, BADGE, keep_x=keep_x))
        if is38 and line.startswith('path #3b4348 '):
            art.append('compact-group none')
    if not is38:
        art.append('compact-group none')
    offset = LCD
    for line in source[end+1:]:
        if line.startswith('compact '):
            break
        if line.startswith('key '):
            code = int(line.split()[1])
            if code >= 100:
                offset = LCD
            elif code < 50:
                offset = UPPER
            else:
                offset = KEYPAD
            # Confine PREV/NXT to the left bay in both crops. The right edge
            # of the portrait would otherwise reach into the ENTER key.
            if code == 107:
                line = 'key 107 54 629 65 48'
            elif code == 108:
                line = 'key 108 937 629 66 48'
        elif line.startswith('annunciator 6 '):
            art.append(translate(line, LCD))
            # The 38G SETUP bracket precedes the keys. The GX has boxed
            # shifted functions in the lower keypad at this point instead.
            offset = UPPER if is38 else KEYPAD
            continue
        elif offset == LCD and (line.startswith('text ') or line == '# artwork legend'):
            # The standalone CANCEL, ATTN and LAST legends follow the LCD hits.
            offset = KEYPAD
        on_label = (g_series or model == '48s') and line.startswith('when key 91 ') and ' text ' in line
        art.append(translate(line, offset, keep_x=g_series and offset == KEYPAD, keep_label=on_label))
    if is38:
        art.extend(['compact 48 34 1912 1228', 'compact-move mark 0 12'])
    else:
        art.extend(['compact 66 57 1867 1186', 'compact-move edge107 12 0'])
    art.append('compact-hide shell')
    if not is38:
        art.append('compact-move nameplate 0 50')
    return '\n'.join(art) + '\n'


def case50(portrait, crop):
    # The skin supplies the paint for each moulded layer, including the
    # metallic sheen of the 49g+ plate and the grain on both case borders.
    paints = [line[5:line.index(' M ')] for line in portrait if line.startswith('path ')]
    shell_edge, shell, plate_edge, plate, bezel_edge, bezel = paints[:6]

    def perimeter(x, y, paint):
        r, b = 2020 - x, 1246 - y
        return (f'path {paint} M {x+94} {y+12} Q 1010 {y-12} {r-94} {y+12} '
                f'Q {r} {y+15} {r} {y+103} Q {r+6} 623 {r} {b-107} '
                f'Q {r} {b-20} {r-92} {b-13} Q 1010 {b+13} {x+92} {b-13} '
                f'Q {x} {b-20} {x} {b-107} Q {x-6} 623 {x} {y+103} '
                f'Q {x} {y+15} {x+94} {y+12}')

    def insert(d, paint):
        # A continuous matte surface wraps the glass and runs behind the
        # nameplate. Round the inside corner clear of the HIST shift legends.
        return (f'path {paint} M 119 {65+d} Q 1010 {46+d} 1897 {65+d} '
                f'Q {1945-d} {66+d} {1945-d} 109 L {1945-d} 165 '
                f'Q {1945-d} {202-d} 1906 {204-d} Q 1560 {219-d} 1046 {216-d} '
                f'Q {1014-d} {216-d} {1014-d} 247 Q {1014-d} 486 {993-d} 678 '
                f'Q {991-d} {704-d} 961 {706-d} Q 545 {737-d} 122 {706-d} '
                f'Q {94+d} {704-d} {92+d} 678 Q {72+d} 393 {74+d} 108 '
                f'Q {74+d} {68+d} 119 {65+d}')

    # Paint the plate under the moulding only where Compact shows it, as the
    # portrait does. A host that keys out the grey moulding rect (emu-web's
    # transparent faces) would otherwise show the plate around the case.
    return [
        f'rect {crop} fill {plate}', 'compact-group moulding',
        'rect 0 0 2020 1246 fill #7f7f7f',
        perimeter(8, 3, shell_edge), perimeter(16, 10, shell),
        perimeter(48, 35, plate_edge), perimeter(54, 41, plate),
        insert(0, bezel_edge), insert(5, bezel), 'compact-group none',
    ]


def placer(art):
    active_group = 'none'

    def place(lines, offset, group='none'):
        nonlocal active_group
        if group != active_group:
            art.append('compact-group ' + group)
            active_group = group

        art.extend(translate(line, offset) for line in lines)

    return place


def keyboard(source, legends, screen, upper, keypad, first_main_y, upper_group, place, edge_hits=((78, 64), (948, 64))):
    """Translate each drawing block with its key, preserving painter order."""
    i = legends
    while not source[i].startswith('key '):
        if source[i] == '# artwork legend':
            end = source.index('stretch-anchor none', i) + 1
            left = float(source[i+1].split()[2]) < first_main_y
            place(source[i:end], upper if left else keypad, upper_group if left else 'keypad')
            i = end
        else:
            # The well and the SETUP bracket both belong to the upper block.
            place([source[i]], upper, upper_group)
            i += 1

    while not source[i].startswith('compact '):
        line = source[i]
        if line.startswith('key '):
            fields = line.split()
            code = int(fields[1])
            if code >= 121:
                offset, group = screen, 'screen'
                if code in (127, 128):
                    # Leave the outer menu hits inside the LCD half of the case.
                    x, width = edge_hits[code - 127]
                    line = f'key {code} {x} {fields[3]} {width} {fields[5]}'
            elif code < 40 or 110 <= code <= 113:
                offset, group = upper, upper_group
            else:
                offset, group = keypad, 'keypad'
        elif line == '# artwork legend':
            # The standalone legends below the last row follow the LCD hits.
            offset, group = keypad, 'keypad'
        if not line.startswith('compact-group '):
            place([line], offset, group)
        i += 1


def landscape_metal(paint, box, well_y):
    """Sample the formed rim and arrow recess in their landscape positions."""
    material, _ = paint.split(' light-grid ', 1)
    # The blue-black 39/40 finish reflects about half as much light as the 49G.
    gain = 1.0 if material.startswith('#678097 ') else .54
    x0, y0, width, height = box
    cols, rows = 141, 93
    samples = bytearray()
    for j in range(rows):
        y = y0 + height * j / (rows - 1)
        for i in range(cols):
            x = x0 + width * i / (cols - 1)
            # A rounded crown and heel extend across the entire case. The
            # smooth lateral falloff avoids corners or seams in the reflection.
            side = ((x - 1395) / 1395) ** 8
            crown = 40 * exp(-((y - 78) / 44) ** 2) - 70 * exp(-(y / 45) ** 2)
            heel = 80 * exp(-((1840 - y) / 79) ** 2)
            recess = 32 * exp(-(((x - 1106) / 148) ** 2 + ((y - well_y) / 158) ** 2))
            samples.append(round(128 + gain * (42 - 16 * side + crown - heel - recess)))
    return f'{material} light-grid {cols} {rows} {samples.hex()}'


def landscape39(source):
    """Arrange the 39G, 40G, and 49G portraits around their original LCD surround."""
    shell = next(i for i, line in enumerate(source) if line.startswith('path '))
    paint = source[shell].split(' M ', 1)[0][5:]
    art = source[:shell]
    art[art.index('size 1478 3192')] = 'size 2790 1840'
    # The 49G has extra shifted functions above both key banks.
    model_x = 'compact-group edge128' in source
    crop = (100, 185, 2590, 1450) if model_x else (100, 235, 2590, 1330)
    upper_dy = -115 if model_x else -167
    crop_rect = ' '.join(map(str, crop))
    art.append(f'rect {crop_rect} fill {landscape_metal(paint, crop, 1510 + upper_dy)}')
    perimeter = (
        f'path {landscape_metal(paint, (0, 0, 2790, 1840), 1510)} M 1395 2 C 2010 2 2450 7 2600 38 '
        'Q 2743 64 2760 192 Q 2810 715 2773 1560 '
        'Q 2765 1768 2572 1804 Q 2230 1839 1395 1839 '
        'Q 560 1839 218 1804 Q 25 1768 17 1560 '
        'Q -20 715 30 192 Q 47 64 190 38 Q 400 2 1395 2')
    # Keep the portrait surround and its raised bars. The shorter inset under
    # the glass supplies the border when Compact hides both nameplates.
    bars = next(i for i, line in enumerate(source) if line.startswith('rect '))
    glass = bars + 4
    surround = bars - 4
    badge = source.index('compact-group badge')
    display = next(i for i, line in enumerate(source) if line.startswith('display '))
    legends = source.index('# artwork legend', display)
    screen, upper, keypad = (0, -60), (0, -65), (1330, -1500)
    place = placer(art)
    inset = source[bars-1].split()[1]
    compact_bezel = [f'rect 131 287 1220 685 radius 32 fill {inset}']
    for bar in source[bars:glass]:
        words = bar.split()
        words[2] = str(int(words[2]) + 88)
        words[4] = str(int(words[4]) - 209)
        compact_bezel.append(' '.join(words))
    place(compact_bezel, screen, 'screen')
    place([perimeter], (0, 0), 'moulding')
    place(source[surround:glass], screen, 'moulding')
    place([line for line in source[badge:display] if not line.startswith('compact-group ')],
          screen, 'moulding')
    place(source[glass:badge] + source[display:legends], screen, 'screen')
    keyboard(source, legends, screen, upper, keypad, 1750, 'upper', place,
             edge_hits=((101, 94), (1282, 95)))
    art.extend(['compact-group none', f'compact {crop_rect}',
                'compact-hide moulding', 'compact-move screen 0 42',
                f'compact-move upper 0 {upper_dy}', 'compact-move keypad 0 -25'])
    return '\n'.join(art) + '\n'


def landscape50(source, compact_left=72):
    screen, upper, keypad = (0, -115), (0, -108), (950, -1040)

    def first(prefix, start=0):
        return next(i for i in range(start, len(source)) if source[i].startswith(prefix))

    art = source[:first('rect ')]
    art[art.index('size 1102 2330')] = 'size 2020 1246'
    crop = f'{compact_left} 183 1870 994'
    art.extend(case50(source, crop))

    place = placer(art)

    # Move the original glass, dot matrix, annunciators and menu hit targets
    # together in both orientations, including the extra Compact translation.
    glass = source.index('compact-group none') + 1
    badge = source.index('compact-group nameplate')
    display = first('display ', badge)
    legends = source.index('# artwork legend', display)
    place(source[glass:badge], screen, 'screen')
    place(source[badge+1:source.index('compact-group none', badge)], (920, -9), 'nameplate')
    place(source[display:legends], screen, 'screen')

    small_lcd = 'matrix 131 64' in source
    upper_group = 'upper' if small_lcd else 'none'
    keyboard(source, legends, screen, upper, keypad, 1270, upper_group, place)
    art.extend(['compact-group none', f'compact {crop}',
                'compact-hide moulding', 'compact-hide nameplate',
                'compact-move screen 0 100', 'compact-move keypad 0 -27'])
    if small_lcd:
        art.append('compact-move upper 0 -52')
    return '\n'.join(art) + '\n'


def without_corner_strips(source):
    """The portrait 49G family's Compact corner strips (make_49g.py) belong to its case, not to a landscape."""
    if 'compact-group cornerleft' not in source:
        return source
    first = source.index('compact-group cornerleft')
    last = source.index('compact-group none', source.index('compact-group cornerright'))
    return [line for line in source[:first] + source[last+1:] if not line.startswith('compact-move corner')]


def write_landscape(skin, prefix):
    portrait = skin / (prefix + '.face')
    partner = prefix + '-landscape'
    source = without_corner_strips(portrait.read_text(encoding='utf-8').splitlines())
    if 'size 1478 3192' in source:
        wide = landscape39(source)
    elif 'size 1102 2330' in source:
        # Center the Compact crop on the wider 39-series keyboard print.
        # Its ink runs from x=118 through x=1949 (including SPACE).
        compact_left = 99 if skin.name in ('real39gp-l', 'real39gs-l', 'real40gs-l') else 72
        wide = landscape50(source, compact_left)
    else:
        wide = landscape(source, prefix.removeprefix('real').removesuffix('-adaptive'))
    (skin / (partner + '.face')).write_text(wide, encoding='utf-8')
    # Both orientations run the original button program. Keep the portrait
    # entry points intact and derive both Global includes from one source.
    globals_file = skin / (prefix + '-global.kmi')
    common = globals_file.read_text(encoding='cp1252').splitlines()
    common = [line for line in common if not line.lstrip().startswith('AlternateFace ')]
    index = common.index(f'\tFace "{prefix}.face"')
    for primary, alternate in ((prefix, partner), (partner, prefix)):
        lines = common.copy()
        lines[index:index+1] = [f'\tFace "{primary}.face"', f'\tAlternateFace "{alternate}.face"']
        (skin / (primary + '-global.kmi')).write_text('\n'.join(lines) + '\n', encoding='cp1252')
    for suffix in ('', '-compact'):
        template = (skin / (prefix + suffix + '.kml')).read_text(encoding='cp1252')
        body = template.replace(', Adaptive', ', Adaptive Landscape', 1)
        body = body.replace(prefix + '-global.kmi', partner + '-global.kmi')
        (skin / (partner + suffix + '.kml')).write_text(body, encoding='cp1252')


if __name__ == '__main__':
    # The SX and GX folders also hold the S, G and G+ portraits.
    for portrait in sorted(layout.stage().glob('real*/*-adaptive.face')):
        write_landscape(portrait.parent, portrait.stem)
    layout.finish()
