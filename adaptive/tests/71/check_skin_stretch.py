"""Check printed artwork in production face_paint frames at both stretch extremes.

make facepaint
python3 adaptive/tests/71/check_skin_stretch.py /path/to/face_paint
Add --reference /path/to/base/skins --sheets /path/to/output for pixel parity
and before/after sheets, including each available Compact layout.
"""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
from math import ceil, isclose
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

from PIL import Image, ImageDraw, ImageChops

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'tools'))
from skin_layout import Layout

layout = Layout('71')
SKINS = layout.view()
DRAW = re.compile(r'^(?:when key \d+ [01] )?(rect|ellipse|line|text|path) ')


def panel_edges(face):
    if 'portrait' in face.stem:
        return {'emblem': 207, 'model': 761}
    return {'emblem': 1665, 'model': 2219}


def layout_spec(face, compact, lines):
    size = list(map(int, next(s for s in lines if s.startswith('size ')).split()[1:]))
    crop = [0, 0]
    hidden = set()
    if compact:
        rect = next(s for s in lines if s.startswith('compact ')).split()
        crop, size = list(map(int, rect[1:3])), list(map(int, rect[3:]))
        for line in lines:
            words = line.split()
            if line.startswith('compact-hide '):
                hidden.add(words[1])
            elif line.startswith('compact-collapse '):
                size['xy'.index(words[1])] -= int(words[3])

    # Group membership comes from printed component boundaries, independently
    # of the uniform clauses and the actual transforms returned by face_paint.
    groups = defaultdict(list)
    anchors = {}
    shift_paths = []
    roles = Counter()
    group = None
    section = 'none'
    count = 0
    panel = panel_edges(face)
    cap_center = None
    for number, line in enumerate(lines, 1):
        if line.startswith('compact-group '):
            section = line.split()[1]
        elif line.startswith('key '):
            words = line.split()
            travel = float(words[-1]) if 'travel' in words else -5
            cap_center = None
        elif cap_center is None and re.match(r'when key \d+ 0 rect ', line):
            # First resting rectangle is the visible cap. The wide hit boxes
            # on the landscape keyboard are registered to the photo.
            x, y, w, h = map(float, line.split()[5:9])
            cap_center = x + w / 2 - crop[0], y + h / 2 - crop[1]
            count += 1
        elif line.startswith('# artwork '):
            assert group is None, (face, number)
            group = number
            role = line.split()[2]
            if section in hidden:
                continue
            roles[role] += 1
            if role in panel:
                anchors[group] = (panel[role] - crop[0], None)
        elif line == 'stretch-anchor none':
            assert group is not None, (face, number)
            group = None
        elif section not in hidden and (match := DRAW.match(line)):
            if re.match(r'when key (402|403) [01] path ', line):
                assert group is None and ' uniform ' not in line
                shift_paths.append(count)
            if group is not None:
                groups[group].append(count)
                if role == 'primary':
                    state = int(line.split()[3])
                    anchors[group] = (cap_center[0], cap_center[1] + state * travel)
            elif match[1] == 'text':
                # A standalone text run has one em size for every glyph.
                groups[number].append(count)
            count += 1
    assert group is None and groups
    assert roles['primary'] > 0
    for role in panel:
        assert roles[role], (face, role)
    assert len(shift_paths) == 4, face
    return tuple(size), groups, anchors, count, shift_paths


def paint(painter, face, output, size, flags, *, measure=True, image=True):
    geometry = output.with_suffix('.txt')
    options = ['--geometry', geometry] if measure else []
    subprocess.run([painter, face, output if image else '-', *map(str, size), *options, *flags],
                   stdout=subprocess.DEVNULL, check=True)
    if not measure:
        return
    drawings, annunciators = [], {}
    matrices = {}
    for line in geometry.read_text().splitlines():
        if line.startswith('lcd'):
            policy, x, y, w, h = line.split()
            matrices[policy] = (int(w), int(h))
            continue
        if line.startswith('ann '):
            _, number, em, yscale = line.split()
            annunciators[int(number)] = (float(em), float(yscale))
        else:
            drawings.append(tuple(map(float, line.split())))
    return drawings, annunciators, matrices


def check_geometry(groups, anchors, design, target, sx, sy):
    scale = min(sx, sy)
    for line, indices in groups.items():
        first = indices[0]
        offset = [target[first][axis] - scale * design[first][axis] for axis in (0, 1)]
        if line in anchors:
            for axis, (anchor, axis_scale) in enumerate(zip(anchors[line], (sx, sy))):
                if anchor is not None:
                    assert isclose(offset[axis], (axis_scale - scale) * anchor, abs_tol=1e-7), (
                        line, 'panel or key offset', axis, offset[axis], anchor)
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
        draw.text((8, 32), 'Before', fill='black')
        draw.text((w + 20, 32), 'After', fill='black')
        img.paste(a, (0, 56))
        img.paste(b, (w + 12, 56))
        img.save(destination)


def compare_natural(before, after, size, regions):
    with Image.open(before) as a, Image.open(after) as b:
        assert a.size == b.size
        diff = ImageChops.difference(a, b)
        draw = ImageDraw.Draw(diff)
        sx, sy = a.width / size[0], a.height / size[1]
        for left, top, right, bottom in regions:
            draw.rectangle((int(left*sx)-1, int(top*sy)-1, ceil(right*sx)+1, ceil(bottom*sy)+1), fill=0)
        assert diff.getbbox() is None, ('natural pixel mismatch outside updated artwork', a.size, diff.getbbox())
        return sha256(b.tobytes()).hexdigest()


def check_face(args, face, compact, tmp):
    text = face.read_text()
    lines = text.splitlines()
    size, groups, anchors, count, shift_paths = layout_spec(face, compact, lines)
    w, h = size
    mode = 'compact' if compact else 'full'
    layout_flags = ['--compact'] if compact else []
    flags = layout_flags.copy()
    # Lit annunciators exercise the dynamic layer on the production paint path.
    for number in re.findall(r'^annunciator (\d+) ', text, re.M):
        flags += ['--ann', number]
    before, after = tmp/'before.ppm', tmp/'after.ppm'
    old = args.reference / face.relative_to(SKINS) if args.reference else None
    design, natural_ann, _ = paint(args.painter, face, after, size, flags, image=bool(old))
    assert len(design) == count, (face, count, len(design))
    if compact and 'portrait' not in face.name:
        # At the 4:5 script's raster size both joins fall between pixels.
        # The keyboard should grow lighter across them, even between keys.
        source = (ceil(w * 4 / 7), ceil(h * 4 / 7))
        keyboard = tmp / "keyboard.ppm"
        paint(args.painter, face, keyboard, source, [*layout_flags, '--source', *map(str, source)], measure=False)
        with Image.open(keyboard) as field:
            for join, row in ((1500, .973), (2130, .62)):
                x, y = round((join - 140) * field.width / w), round(row * field.height)
                strip = [sum(field.getpixel((i, y))) for i in range(x - 3, x + 4)]
                assert min(strip) >= strip[0] - 3, (join, strip)
    reference_painter = args.reference_painter or args.painter
    # Only the f and g cap glyphs changed from text to key-scaled outlines.
    if 'portrait' in face.name:
        regions = [(183, 1432, 217, 1482), (183, 1588, 217, 1640)]
        offset = (48, 192)
    else:
        regions = [(333, 1009, 367, 1060), (475, 1009, 509, 1060)]
        offset = (140, 246)
    if compact:
        dx, dy = offset
        regions = [(x-dx, y-dy, right-dx, bottom-dy) for x, y, right, bottom in regions]
    hashes = []
    if old:
        paint(reference_painter, old, before, size, flags, measure=False)
        hashes.append(compare_natural(before, after, size, regions))
        pressed = flags.copy()
        for key in re.findall(r'^key (\d+) ', text, re.M):
            pressed += ['--key', key]
        paint(reference_painter, old, before, size, pressed, measure=False)
        paint(args.painter, face, after, size, pressed, measure=False)
        hashes.append(compare_natural(before, after, size, regions))

        # An algebraically equivalent change of anchor can change a raster
        # sample at 1/3 scale. Exercise fractional *exact* natural sizes too.
        for divisor in (2, 3, 4):
            if w % divisor == 0 and h % divisor == 0:
                reduced = (w // divisor, h // divisor)
                paint(reference_painter, old, before, reduced, layout_flags, measure=False)
                paint(args.painter, face, after, reduced, layout_flags, measure=False)
                compare_natural(before, after, size, regions)

        # The FacePixels 1:1 and 4:5 KMLs round the source up before menu zoom.
        scales = [(1, 7), (4, 7)] if 'portrait' not in face.name else [(4, 7)]
        sources = [(ceil(w * n / d), ceil(h * n / d)) for n, d in scales]
        for source in sources:
            for zoom in (1, 2):
                canvas = tuple(n * zoom for n in source)
                zoom_flags = [*layout_flags, '--source', *map(str, source)]
                paint(reference_painter, old, before, canvas, zoom_flags, measure=False)
                paint(args.painter, face, after, canvas, zoom_flags, measure=False)
                compare_natural(before, after, size, regions)

    glass = next(line for line in lines if line.startswith('display '))
    dw, dh = map(int, glass.split()[3:5])
    ann_extremes = []
    for aspect, canvas in [('wide', (w // 2, round(h / 4))), ('tall', (round(w / 4), h // 2))]:
        sx, sy = canvas[0] / w, canvas[1] / h
        def check_matrix(matrices, source, width, height):
            rx, ry = canvas[0] / source[0], canvas[1] / source[1]
            for policy, ax, ay in [('lcd', min(rx, ry), min(rx, ry)), ('lcd-stretched', rx, ry)]:
                mw, mh = matrices[policy]
                assert abs(mw - width * ax) <= 1 and abs(mh - height * ay) <= 1, (
                    face.name, mode, aspect, source, policy, mw, mh)

        # Only the native face supplies artwork for the comparison sheet.
        target, anns, matrices = paint(args.painter, face, after, canvas, flags, image=bool(args.sheets))
        check_matrix(matrices, size, dw, dh)
        for px, py in ((1, 1), (4, 5)):
            source = (ceil(w * px / 7), ceil(h * px / 7))
            options = [*flags, '--source', *map(str, source), '--pixel-aspect', str(px), str(py)]
            _, _, matrices = paint(args.painter, face, after, canvas, options, image=False)
            check_matrix(matrices, source, 132 * px, 8 * py)
        for index in shift_paths:
            px, py = target[index][2:4]
            assert isclose(px, sx) and isclose(py, sy), ('shift legend', px, py, sx, sy)
        assert anns.keys() == natural_ann.keys()
        for number, (em, yscale) in anns.items():
            assert em > 0 and yscale == natural_ann[number][1], (face, number, aspect)
        ann_extremes.append((anns, min(sx, sy)))
        assert len(target) == count
        check_geometry(groups, anchors, design, target, sx, sy)
        if args.sheets:
            paint(reference_painter, old, before, canvas, flags, measure=False)
            name = f'{face.stem}-{mode}-{aspect}'
            sheet(args.sheets / (name + '.png'), before, after,
                  f'{face.stem} / {mode} / {aspect} / {canvas[0]} x {canvas[1]}')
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
    faces = [('real71b-adaptive/real71b-adaptive-full.face', (False,)),
             ('real71b-adaptive/real71b-adaptive.face', (True,)),
             ('real71b-adaptive/real71b-adaptive-portrait.face', (False, True))]
    print('Package\tLayout\tComponents\tPrimitives\tNatural RGB SHA256\tPressed RGB SHA256')
    with TemporaryDirectory() as temp:
        for name, layouts in faces:
            for compact in layouts:
                check_face(args, SKINS / name, compact, Path(temp))



if __name__ == '__main__':
    main()
