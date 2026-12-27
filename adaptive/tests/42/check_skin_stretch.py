"""Check printed artwork at both stretch extremes with the production layout resolver.

make facepaint
python3 adaptive/tests/42/check_skin_stretch.py /path/to/face_paint
Add --reference /path/to/previous-release/skins --sheets /path/to/output for pixel parity
and before/after sheets, including each available Compact layout.
"""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
from math import ceil, isclose
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

from PIL import Image, ImageChops, ImageDraw
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'tools'))
from skin_layout import Layout

layout = Layout('42')

SKINS = layout.view()
DRAW = re.compile(r'^(?:when key \d+ [01] )?(rect|ellipse|line|text|path) ')
EDGE_ROLES = {'model', 'description', 'emblem', 'slogan', 'medallion'}


def shift_path_bounds(line, lines, next_line):
    path = line[line.index(' M '):]
    while lines[next_line].startswith('path+'):
        path += lines[next_line][5:]
        next_line += 1
    assert path.count(' M ') == 2, 'missing shift arrow cutout'
    coords = list(map(float, re.findall(r'-?\d+(?:\.\d+)?', path)))
    xs, ys = coords[::2], coords[1::2]
    return min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys)


def layout_spec(face, lines, compact):
    size = list(map(int, next(s for s in lines if s.startswith('size ')).split()[1:]))
    hidden = set()
    if compact:
        rect = next(s for s in lines if s.startswith('compact ')).split()
        size = list(map(int, rect[3:]))
        for line in lines:
            words = line.split()
            if line.startswith('compact-hide '):
                hidden.add(words[1])
            elif line.startswith('compact-collapse '):
                size['xy'.index(words[1])] -= int(words[3])

    # Group membership comes from printed component boundaries, independently
    # of the uniform clauses and the actual transforms returned by face_paint.
    groups = defaultdict(list)
    edges = {}
    panels = {}
    roles = Counter()
    group = None
    section = 'none'
    count = 0
    shift = False
    fills = []
    shift_boxes = []
    shift_centers = {}
    dual_shift = face.name.startswith(('real20s-', 'real21s-', 'real32sii-'))
    shift_surfaces = set()
    keys_started = False
    clam = face.parent.name.endswith('-xl')
    for number, line in enumerate(lines, 1):
        if line.startswith('# Button '):
            shift = line.endswith(': Shift')
        if line.startswith('compact-group '):
            section = line.split()[1]
        elif line.startswith('# artwork '):
            assert group is None, (face, number)
            group = number
            role = line.split()[2]
            if section in hidden:
                continue
            roles[role] += 1
            if role in EDGE_ROLES:
                right = role in ('description', 'medallion', 'slogan')
                if face.stem.endswith('-landscape'):
                    panel = 'right keys'
                    right = role in ('description', 'emblem', 'slogan')
                elif clam:
                    panel = 'chart' if compact else 'plaque'
                elif role == 'slogan' or 'upper' not in panels:
                    panel = 'backing'
                else:
                    panel = 'upper'
                edges[group] = (panels[panel], right)
        elif line == 'stretch-anchor none':
            assert group is not None, (face, number)
            group = None
        elif line.startswith('key '):
            keys_started = True
            if shift and not clam:
                code, x, y, w, h = map(int, line.split()[1:6])
                surface = (x + 4, y + 6, w - 8, h - 12)
                shift_surfaces.update((code, state) for state in (0, 1))
        elif section not in hidden and (match := DRAW.match(line)):
            # Identify the supporting rectangles independently of the artwork anchors.
            # The painter exports their actual positions, including the Compact crop.
            if line.startswith('rect '):
                x, y = line.split()[1:3]
                if face.stem.endswith('-landscape') and count == 1:
                    panels['left keys'] = count
                elif face.stem.endswith('-landscape') and count == 2:
                    panels['right keys'] = count
                elif (x, y) == ('897', '42'):
                    panels['plaque'] = count
                elif (x, y) == ('36', '34'):
                    panels['chart'] = count
                elif x == '64' and y in ('115', '251'):
                    panels['backing'] = count
                elif x == '70' and y in ('122', '258'):
                    panels['upper'] = count
            if shift and line.startswith('when key ') and group is None:
                # The bevel, cap and highlights follow the stretched key.
                assert match[1] == 'rect' and ' uniform ' not in line, (face, number)
                fills.append(count)
                if not clam and 'gradient #272727 #191919' in line:
                    assert tuple(map(float, line.split()[5:9])) == surface, (face, number)
                    shift_boxes.append(count)
            elif shift and not clam and line.startswith('when key ') and group is not None:
                # The printed legend is centered inside that cap, in both states.
                state = tuple(map(int, line.split()[2:4]))
                if dual_shift:
                    assert match[1] == 'path', (face, number)
                    left, top, width, height = shift_path_bounds(line, lines, number)
                    assert isclose(width, 101, abs_tol=.02) and isclose(height, 68, abs_tol=.1)
                else:
                    assert match[1] == 'rect' and ' fill ' in line, (face, number)
                    left, top, width, height = map(float, line.split()[5:9])
                    assert (width, height) == (100, 71)
                x, y, w, h = surface
                assert x < left and left + width < x + w and y < top and top + height < y + h
                assert abs(left + width/2 - (x + w/2)) < .02
                shift_centers[count] = (shift_boxes[-1], (left + width/2, top + height/2) if dual_shift else None)
                shift_surfaces.remove(state)
                groups[group].append(count)
            elif group is not None:
                groups[group].append(count)
            elif match[1] == 'text':
                # A standalone text run has one em size for every glyph.
                groups[number].append(count)
            elif match[1] == 'path':
                # The remaining ungrouped paths are the two LCD bevel faces.
                assert not keys_started and section in ('none', 'screen', 'screen-trim', 'surround') and ' uniform ' not in line, (face, number)
            count += 1
    assert group is None and groups
    if not compact or clam:
        for role in ('model', 'description', 'emblem'):
            assert roles[role] == 1, (face, role)
    if '50th' in face.name:
        assert roles['slogan'] == roles['medallion'] == 1
    assert not shift_surfaces, (face, shift_surfaces)
    return tuple(size), groups, edges, fills, shift_boxes, shift_centers, count


def paint(painter, face, output, size, flags):
    subprocess.run([painter, face, output, *map(str, size), *flags],
                   stdout=subprocess.DEVNULL, check=True)


def read_geometry(geometry):
    drawings, annunciators = [], {}
    for line in geometry.read_text().splitlines():
        if line.startswith('ann '):
            _, number, em, yscale = line.split()
            annunciators[int(number)] = (float(em), float(yscale))
        else:
            drawings.append(tuple(map(float, line.split())))
    return drawings, annunciators


def panel_margin(frame, item, panel, right):
    x, _, width, *_ = frame[panel]
    return frame[item][0] - (x + width if right else x)


def check_geometry(groups, edges, fills, shift_centers, design, target, sx, sy):
    for i in fills:
        for axis, factor in [(2, sx), (3, sy)]:
            assert isclose(target[i][axis], design[i][axis]*factor, abs_tol=1e-7), (i, 'shift fill', axis)
    scale = min(sx, sy)
    # A key can widen or lengthen independently. In both orientations the
    # centered print stays in the same position relative to the flat surface.
    for item, (surface, path_center) in shift_centers.items():
        centers = []
        for frame in (design, target):
            x, y, w, h, *_ = frame[item]
            cx, cy = (x + w/2, y + h/2) if path_center is None else (
                x + w * path_center[0], y + h * path_center[1])
            x, y, w, h, *_ = frame[surface]
            centers.append(((cx - x)/w, (cy - y)/h))
        assert all(isclose(a, b, abs_tol=1e-7) for a, b in zip(*centers)), (item, 'shift center')
    for line, indices in groups.items():
        first = indices[0]
        offset = [target[first][axis] - scale * design[first][axis] for axis in (0, 1)]
        if line in edges:
            panel, right = edges[line]
            expected = scale * panel_margin(design, first, panel, right)
            actual = panel_margin(target, first, panel, right)
            assert isclose(actual, expected, abs_tol=1e-7), (
                line, 'panel-relative margin', actual, expected)
        for i in indices:
            x, y, *lengths = design[i]
            expected = [scale * x + offset[0], scale * y + offset[1], *(scale * n for n in lengths)]
            assert all(isclose(a, b, rel_tol=0, abs_tol=1e-7) for a, b in zip(expected, target[i], strict=True)), (
                line, i, 'relative geometry', expected, target[i])


def sheet(destination, before, after, title):
    with Image.open(before) as a, Image.open(after) as b:
        w, h = a.size
        img = Image.new('RGB', (2 * w + 12, h + 56), '#f4f4f4')
        draw = ImageDraw.Draw(img)
        draw.text((8, 7), title, fill='black')
        draw.text((8, 32), 'Reference', fill='black')
        draw.text((w + 20, 32), 'Current', fill='black')
        img.paste(a, (0, 56))
        img.paste(b, (w + 12, 56))
        img.save(destination)


def compare_natural(before, after, allowed, design_size):
    with Image.open(before) as a, Image.open(after) as b:
        assert a.size == b.size
        diff = ImageChops.difference(a, b)
        mask = ImageDraw.Draw(diff)
        sx, sy = a.width/design_size[0], a.height/design_size[1]
        for x, y, right, bottom in allowed:
            mask.rectangle((int(x*sx)-1, int(y*sy)-1, ceil(right*sx)+1, ceil(bottom*sy)+1), fill=0)
        assert diff.getbbox() is None, ('unexpected natural pixel change', diff.getbbox())
        return sha256(b.tobytes()).hexdigest()


def check_face(args, face, lines, compact, tmp):
    size, groups, edges, fills, shift_boxes, shift_centers, count = layout_spec(face, lines, compact)
    w, h = size
    mode = 'compact' if compact else 'full'
    layout_flags = ['--compact'] if compact else []
    flags = layout_flags.copy()
    # Lit annunciators exercise the dynamic layer on the production paint path.
    for line in lines:
        if line.startswith('annunciator '):
            flags += ['--ann', line.split()[1]]
    before, after = tmp/'before.ppm', tmp/'after.ppm'
    old = args.reference / face.relative_to(SKINS) if args.reference else None
    if old and not old.exists() and face.stem.endswith('-landscape'):
        old = None  # Older references have no landscape faces.
    if old and not old.exists():
        for current, legacy in (('real14b-50th', 'real14b50th'), ('real32sii-new', 'real32siinew')):
            if face.name.startswith(current):
                old = args.reference / str(face.relative_to(SKINS)).replace(current, legacy)

    # Keep a real paint with all annunciators lit for every layout. Resolve
    # the other sizes directly unless a comparison needs their pixels.
    def measure(canvas, render=False):
        geometry = tmp / 'layout.txt'
        if render:
            paint(args.painter, face, after, canvas, ['--geometry', geometry, *flags])
        else:
            paint(args.painter, face, geometry, canvas, ['--layout-only', *layout_flags])
        return read_geometry(geometry)

    design, natural_ann = measure(size, render=bool(old))
    assert len(design) == count, (face, count, len(design))
    reference_painter = args.reference_painter or args.painter
    hashes = []
    if old:
        # Both states' ink may change inside the shift top surface (including
        # its pressed travel). All other keys must still match pixel for pixel.
        allowed = []
        ox = oy = collapse = 0
        if compact and shift_boxes:
            crop = next(s.split() for s in lines if s.startswith('compact '))
            ox, oy = map(int, crop[1:3])
            # Draw geometry precedes the rasterizer's removal of the band
            # between the LCD and all Pioneer shift keys.
            collapse = sum(int(s.split()[3]) for s in lines if s.startswith('compact-collapse y '))
        for index in shift_boxes:
            x, y, width, height, *_ = design[index]
            allowed.append((x, y-collapse, x+width, y+height-collapse))
        # The Bert comma tail and dual-shift status glyphs also changed.
        # These LCD boxes precede the Pioneer Compact keyboard collapse.
        bert = face.name.startswith(('real10b', 'real20s', 'real21s'))
        status = {2, 6, 8, 12} if face.name.startswith('real32sii') else (
            {8} if face.name.startswith(('real22s', 'real32s-')) else set())
        if bert:
            status.update((8, 10, 11, 12))
        for version in (old.read_text().splitlines(), lines):
            for line in version:
                if line.startswith('annunciator '):
                    n, x, y, aw, ah = map(int, line.split()[1:6])
                    if n in status:
                        allowed.append((x-ox, y-oy, x+aw-ox, y+ah-oy))
        if not compact and any(line.startswith('rect 120 83 452 123 ') for line in lines):
            allowed.append((120, 83, 572, 207))
        if face.name == 'real28s-adaptive.face':
            allowed.append((814,428,882,486) if compact else (1026,688,1094,746))
        paint(reference_painter, old, before, size, flags)
        hashes.append(compare_natural(before, after, allowed, size))
        pressed = flags.copy()
        for line in lines:
            if line.startswith('key '):
                pressed += ['--key', line.split()[1]]
        paint(reference_painter, old, before, size, pressed)
        paint(args.painter, face, after, size, pressed)
        hashes.append(compare_natural(before, after, allowed, size))

        # An algebraically equivalent change of anchor can change a raster
        # sample at 1/3 scale. Exercise fractional *exact* natural sizes too.
        for divisor in (2, 3, 4):
            if w % divisor == 0 and h % divisor == 0:
                reduced = (w // divisor, h // divisor)
                paint(reference_painter, old, before, reduced, layout_flags)
                paint(args.painter, face, after, reduced, layout_flags)
                compare_natural(before, after, allowed, size)

    ann_extremes = []
    for aspect, canvas in [('wide', (w // 2, round(h / 4))), ('tall', (round(w / 4), h // 2))]:
        target, anns = measure(canvas, render=aspect == 'wide' or bool(args.sheets and old))
        assert anns.keys() == natural_ann.keys()
        for number, (em, yscale) in anns.items():
            assert em > 0 and yscale == natural_ann[number][1], (face, number, aspect)
        ann_extremes.append((anns, min(canvas[0] / w, canvas[1] / h)))
        assert len(target) == count
        check_geometry(groups, edges, fills, shift_centers, design, target, canvas[0] / w, canvas[1] / h)
        if args.sheets and old:
            paint(reference_painter, old, before, canvas, flags)
            name = f'{face.stem}-{mode}-{aspect}'
            sheet(args.sheets / (name + '.png'), before, after,
                  f'{face.parent.name} / {mode} / {aspect} / {canvas[0]} x {canvas[1]}')
    # At four times the natural aspect ratio, the surrounding plastic rails
    # become wide enough to expose panel drift even on the inset clamshell plaque.
    canvas = (w, round(h / 4))
    target, _ = measure(canvas)
    check_geometry(groups, edges, fills, shift_centers, design, target, canvas[0] / w, canvas[1] / h)
    # A dynamic annunciator is one shaped string (sometimes one custom glyph).
    # With equal minor scales it must have the same em in either orientation.
    # Integer canvas rounding can change that scale slightly. The legibility
    # floor can reduce the difference all the way to zero.
    (wide, sw), (tall, st) = ann_extremes
    for number in natural_ann:
        ratio = wide[number][0] / tall[number][0]
        assert min(1, sw / st) - 1e-7 <= ratio <= max(1, sw / st) + 1e-7, (face, number, ratio)
    print(face.stem, mode, len(groups), sum(map(len, groups.values())), *hashes, sep='\t', flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('painter', type=Path)
    parser.add_argument('--reference', type=Path)
    parser.add_argument('--reference-painter', type=Path, help='painter built from the reference revision')
    parser.add_argument('--sheets', type=Path)
    args = parser.parse_args()
    if args.sheets:
        if not args.reference:
            parser.error('--sheets requires --reference')
        args.sheets.mkdir(parents=True, exist_ok=True)
    faces = sorted(SKINS.glob('real*/*.face'))
    assert len(faces) == 43
    print('Package\tLayout\tComponents\tPrimitives\tNatural RGB SHA256\tPressed RGB SHA256')
    with TemporaryDirectory() as temp:
        # Both ends of the stepped lip should darken like the straight runs.
        frame = Path(temp) / 'panel.ppm'
        paint(args.painter, SKINS / 'real10b-xxxl/real10b-adaptive-landscape.face', frame, (2572, 1404), [])
        with Image.open(frame) as image:
            for x, y in ((1320, 460), (1280, 650)):
                assert image.getpixel((x, y))[0] > image.getpixel((x, y + 18))[0] + 10, (x, y)
        # At a fractional scale the gold Compact trim must still cover its backing.
        paint(args.painter, SKINS / 'real17bii-xxxl/real17bii-adaptive-landscape.face', frame,
              (2255, 954), ['--compact'])
        with Image.open(frame) as image:
            x = round((1300 - 76) * image.width / 2420)
            red = [sum(image.getpixel((i, j))[0] for j in range(40, 140)) / 100 for i in range(x-3, x+4)]
            assert max(red) - min(red) < 5, red
        for face in faces:
            lines = face.read_text().splitlines()
            for compact in (False, True):
                if not compact or face.with_name(face.stem + '-compact.kml').exists():
                    check_face(args, face, lines, compact, Path(temp))


if __name__ == '__main__':
    main()
