"""Check printed artwork in production face_paint frames at both stretch extremes.

make facepaint
python3 adaptive/tests/28/check_skin_stretch.py /path/to/face_paint
Add --reference /path/to/base/skins --sheets /path/to/output for pixel parity
and before/after sheets, including the Compact layout. This option needs Pillow.
"""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
from math import ceil, isclose
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'tools'))
from skin_layout import Layout

layout = Layout('28')

SKINS = layout.view()
DRAW = re.compile(r'^(?:when key \d+ [01] )?(rect|ellipse|line|text|path) ')


def layout_spec(face, compact):
    lines = face.read_text().splitlines()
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
    roles = Counter()
    group = None
    section = 'none'
    count = 0
    # The Compact crop moves the emblem and model to the left chart field.
    panel = dict.fromkeys(('emblem', 'model'), 648 if compact else 1503)
    cap_center = None
    for number, line in enumerate(lines, 1):
        if line.startswith('compact-group '):
            section = line.split()[1]
        elif line.startswith('key '):
            words = line.split()
            x, y, w, h = map(float, words[2:6])
            cap_center = x + w / 2 - crop[0], y + h / 2 - crop[1]
            travel = float(words[-1]) if 'travel' in words else -5
        elif line.startswith('# artwork '):
            assert group is None, (face, number)
            group = number
            role = line.split()[2]
            if section in hidden:
                continue
            roles[role] += 1
            if role in panel:
                anchors[group] = (panel[role], None)
        elif line == 'stretch-anchor none':
            assert group is not None, (face, number)
            group = None
        elif section not in hidden and (match := DRAW.match(line)):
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
    return tuple(size), groups, anchors, count


def paint(painter, face, output, size, flags, *, measure=True, pixels=True):
    geometry = output.with_suffix('.txt')
    options = ['--geometry', geometry] if measure else []
    subprocess.run([painter, face, output if pixels else "-", *map(str, size), *options, *flags],
                   stdout=subprocess.DEVNULL, check=True)
    if not measure:
        return
    drawings, annunciators = [], {}
    matrices = {}
    for line in geometry.read_text().splitlines():
        if line.startswith('lcd '):
            _, stretch, w, h = line.split()
            matrices[int(stretch)] = (int(w), int(h))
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
    from PIL import Image, ImageDraw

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
    from PIL import Image, ImageDraw, ImageChops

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
    size, groups, anchors, count = layout_spec(face, compact)
    w, h = size
    mode = 'compact' if compact else 'full'
    layout_flags = ['--compact'] if compact else []
    flags = layout_flags.copy()
    # Lit annunciators exercise the dynamic layer on the production paint path.
    for number in re.findall(r'^annunciator (\d+) ', face.read_text(), re.M):
        flags += ['--ann', number]
    before, after = tmp/'before.ppm', tmp/'after.ppm'
    old = args.reference / face.relative_to(SKINS) if args.reference else None
    design, natural_ann, _ = paint(args.painter, face, after, size, flags, pixels=bool(old))
    assert len(design) == count, (face, count, len(design))
    reference_painter = args.reference_painter or args.painter
    # Right PROGRAM rule and the two vertical triangle tips. Compact closes the hinge.
    regions = ([(302, 540, 312, 563), (837, 429, 853, 459)] if compact else
               [(340, 800, 351, 823), (1050, 689, 1066, 719)])
    hashes = []
    if old:
        paint(reference_painter, old, before, size, flags, measure=False)
        hashes.append(compare_natural(before, after, size, regions))
        pressed = flags.copy()
        for key in re.findall(r'^key (\d+) ', face.read_text(), re.M):
            pressed += ['--key', key]
        paint(reference_painter, old, before, size, pressed, measure=False)
        paint(args.painter, face, after, size, pressed, measure=False)
        hashes.append(compare_natural(before, after, size, regions))

        # Fractional natural sizes and rounded 1x/2x menu canvases overlap
        # when the design dimensions divide exactly. Render each size once.
        canvases = {(w // d, h // d) for d in (2, 3, 4) if w % d == h % d == 0}
        canvases.update(tuple((n * zoom + 2) // 4 for n in size) for zoom in (1, 2))
        for canvas in sorted(canvases):
            paint(reference_painter, old, before, canvas, layout_flags, measure=False)
            paint(args.painter, face, after, canvas, layout_flags, measure=False)
            compare_natural(before, after, size, regions)

    ann_extremes = []
    glass = next(line for line in face.read_text().splitlines() if line.startswith('display '))
    dw, dh = map(int, glass.split()[3:5])
    for aspect, canvas in [('wide', (w // 2, round(h / 4))), ('tall', (round(w / 4), h // 2))]:
        sx, sy = canvas[0] / w, canvas[1] / h
        target, anns, matrices = paint(args.painter, face, after, canvas, flags, pixels=bool(args.sheets))
        for stretch in (0, 1):
            mw, mh = matrices[stretch]
            expected = (dw * sx, dh * sy) if stretch else (dw * min(sx, sy), dh * min(sx, sy))
            assert abs(mw - expected[0]) <= 1 and abs(mh - expected[1]) <= 1, (
                face.name, mode, aspect, stretch, (mw, mh), expected)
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
    face = SKINS / 'real28c-xl/real28c-adaptive.face'
    print('Package\tLayout\tComponents\tPrimitives\tNatural RGB SHA256\tPressed RGB SHA256')
    with TemporaryDirectory() as temp:
        for compact in (False, True):
            check_face(args, face, compact, Path(temp))


if __name__ == '__main__':
    main()
