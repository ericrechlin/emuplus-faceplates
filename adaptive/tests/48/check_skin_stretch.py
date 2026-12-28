"""Check printed artwork in production face_paint frames at both stretch extremes.

make facepaint
python3 adaptive/tests/48/check_skin_stretch.py /path/to/face_paint
Add --reference /path/to/base/skins to compare natural pixels with the prior artwork.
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

layout = Layout('48')


SKINS = layout.view()
DRAW = re.compile(r'^(?:when key \d+ [01] )?(rect|ellipse|line|text|path) ')


def panel_edges(face, compact):
    if compact:
        return {}
    if '50g' in face.name:
        return {'emblem': 1017, 'model': 74}
    edges = {'emblem': 53, 'model': 53, 'description': 992}
    if '48gx' in face.name:
        edges['graph'] = 992
    return edges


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
    shift_paths = []
    roles = Counter()
    group = None
    section = 'none'
    count = 0
    panel = panel_edges(face, compact)
    cap_center = None
    for number, line in enumerate(lines, 1):
        if line.startswith('compact-group '):
            section = line.split()[1]
        elif line.startswith('key '):
            words = line.split()
            x, y, w, h = map(float, words[2:6])
            # The photographed 50g medium rims sit three units lower inside
            # their KML hit areas (make_50g.py). Their legends follow the caps.
            seat = 3 if face.stem == 'real50g-adaptive' and 20 < int(words[1]) < 70 else 0
            cap_center = x + w / 2 - crop[0], y + h / 2 + seat - crop[1]
            travel = float(words[-1]) if 'travel' in words else -5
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
            if 'real48' in face.name and re.match(r'when key (71|81) [01] path ', line):
                assert group is None and ' uniform ' in line
                shift_paths.append(count)
            if match[1] == 'ellipse' and line.startswith('when key'):
                x,y,w,h = map(float, line.split()[5:9])
                dish_center = (x+w/2-crop[0], y+h/2-crop[1])
            if group is not None:
                groups[group].append(count)
                if role in ('primary', 'direction'):
                    centre = dish_center if role == 'direction' else cap_center
                    state = int(line.split()[3])
                    anchors[group] = (centre[0], centre[1] + state * travel)
            elif match[1] == 'text':
                # A standalone text run has one em size for every glyph.
                groups[number].append(count)
            count += 1
    assert group is None and groups
    assert roles['primary'] > 0
    for role in panel:
        assert roles[role], (face, role)
    assert len(shift_paths) == (4 if 'real48' in face.name else 0), face
    return tuple(size), groups, anchors, count, shift_paths


def paint(painter, face, output, size, flags, *, measure=True, pixels=False):
    geometry = output.with_suffix('.txt')
    options = ['--geometry', geometry] if measure else []
    subprocess.run([painter, face, output if pixels or not measure else "-", *map(str, size), *options, *flags],
                   stdout=subprocess.DEVNULL, check=True)
    if not measure:
        return
    drawings, annunciators = [], {}
    matrices = {}
    for line in geometry.read_text().splitlines():
        if line.startswith(('lcd ', 'stretch ')):
            mode, *rect = line.split()
            matrices[mode] = tuple(map(int, rect))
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
    size, groups, anchors, count, shift_paths = layout_spec(face, compact)
    w, h = size
    mode = 'compact' if compact else 'full'
    layout_flags = ['--compact'] if compact else []
    flags = layout_flags.copy()
    # Lit annunciators exercise the dynamic layer on the production paint path.
    for number in re.findall(r'^annunciator (\d+) ', face.read_text(), re.M):
        flags += ['--ann', number]
    before, after = tmp/'before.ppm', tmp/'after.ppm'
    old = args.reference / face.relative_to(SKINS) if args.reference else None
    compare = old is not None and old.is_file()
    design, natural_ann, _ = paint(args.painter, face, after, size, flags, pixels=compare)
    assert len(design) == count, (face, count, len(design))
    hashes = []
    if compare:
        reference_painter = args.reference_painter or args.painter
        # On the two 48s only the shift fields, arrowheads and their LCD glyphs
        # changed. In Compact the screen moves by the crop alone.
        keys = [(95,1807,194,1886), (95,1958,194,2038)]
        lamps = [(int(x),int(y),int(x)+int(w),int(y)+int(h))
                 for x,y,w,h in re.findall(r'^annunciator [12] (\d+) (\d+) (\d+) (\d+)', face.read_text(),re.M)]
        if compact:
            keys = [(x-54,y-327,r-54,b-327) for x,y,r,b in keys]
            lamps = [(x-54,y-195,r-54,b-195) for x,y,r,b in lamps]
        regions = keys + lamps
        paint(reference_painter, old, before, size, flags, measure=False)
        hashes.append(compare_natural(before, after, size, regions))
        pressed = flags.copy()
        for key in re.findall(r'^key (\d+) ', face.read_text(), re.M):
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

        # Rounded LCD 1x and 2x menu canvases.
        for zoom in (1, 2):
            canvas = tuple((n * zoom + 3) // 6 for n in size)
            paint(reference_painter, old, before, canvas, layout_flags, measure=False)
            paint(args.painter, face, after, canvas, layout_flags, measure=False)
            compare_natural(before, after, size, regions)

    ann_extremes = []
    for aspect, canvas in [('wide', (w // 2, round(h / 4))), ('tall', (round(w / 4), h // 2))]:
        sx, sy = canvas[0] / w, canvas[1] / h
        glass = next(line for line in face.read_text().splitlines() if line.startswith('display '))
        dw, dh = map(int, glass.split()[3:5])
        target, anns, matrices = paint(args.painter, face, after, canvas, flags)
        for stretch, (mx, my) in [('stretch', (sx, sy)), ('lcd', (min(sx, sy),) * 2)]:
            _, _, mw, mh = matrices[stretch]
            expected = dw * mx, dh * my
            assert abs(mw - expected[0]) <= 1 and abs(mh - expected[1]) <= 1, (
                face.name, mode, aspect, stretch, (mw, mh), expected)
        for index in shift_paths:
            px, py = target[index][2:4]
            assert isclose(px, min(sx,sy)) and isclose(py, px), ('arrowhead', px, py)
            # Both at rest and pressed, the printed field stays inside the
            # cap top, while its width and height track the two layout axes.
            for frame in (design,target):
                fx, fy, fw, fh = frame[index-1][:4]
                cx, cy, cw, ch = frame[index-5][:4]
                assert cx < fx < fx + fw < cx + cw and cy < fy < fy + fh < cy + ch
            for axis, scale in ((2,sx),(3,sy)):
                assert isclose(target[index-1][axis], design[index-1][axis]*scale)
        assert anns.keys() == natural_ann.keys()
        for number, (em, yscale) in anns.items():
            assert em > 0 and yscale == natural_ann[number][1], (face, number, aspect)
        ann_extremes.append((anns, min(canvas[0] / w, canvas[1] / h)))
        assert len(target) == count
        check_geometry(groups, anchors, design, target, canvas[0] / w, canvas[1] / h)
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
    args = parser.parse_args()
    columns = 'Package\tLayout\tComponents\tPrimitives'
    if args.reference:
        columns += '\tNatural RGB SHA256\tPressed RGB SHA256'
    print(columns)
    with TemporaryDirectory() as temp:
        # The whole 38G shows the triangle above the badge, Compact does not, in both layouts.
        from PIL import Image
        frame = Path(temp) / 'mark.ppm'
        for layout, size, options, box, shown in (
                ('-landscape', (1999, 1314), [], (1321, 28, 1358, 59), True),
                ('-landscape', (1912, 1228), ['--compact'], (1273, 0, 1310, 40), False),
                ('', (1045, 2326), [], (367, 28, 404, 59), True)):
            paint(args.painter, SKINS / f'real38g-xxxl/real38g-adaptive{layout}.face', frame, size, options, measure=False)
            with Image.open(frame) as image:
                dark = image.convert('RGB').crop(box).getextrema()[0][0] < 45
            assert dark == shown, ('38G triangle', layout, options, dark)
        portrait = (SKINS / 'real38g-xxxl/real38g-adaptive.face').read_text()
        assert portrait.count('path #14191c ') == 1 and 'compact-hide nameplate' in portrait
        nameplate = portrait.split('compact-group nameplate')[1].split('compact-group none')[0]
        assert 'path #14191c ' in nameplate and 'path #3b4348 ' in nameplate, '38G triangle in portrait Compact'
        for model in ('48sx', '48gx', '50g'):
            name = f'real{model}-xxxl/real{model}-adaptive.face'
            for compact in (False, True):
                check_face(args, SKINS / name, compact, Path(temp))


if __name__ == '__main__':
    main()
