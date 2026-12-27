"""Check the font assets and references of every packaged Emu42 face."""
from pathlib import Path
import re
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'tools'))
from skin_layout import Layout

layout = Layout('42')


def check_flags(face):
    # Compare the ink at 4x design size. The cells have unequal margins,
    # and the 1 sits left of its cell's center on the actual display.
    from PIL import ImageFont
    text = face.read_text(encoding='utf-8')
    filename = re.search(r'^font regular "([^"]+)"', text, re.M)[1]
    # These two segments light together in GRAD mode. The web LCD copies
    # each whole rectangle, including the blank space beside its letters.
    boxes = {}
    for code in (41, 42):
        line = re.search(rf'^annunciator {code} .*$', text, re.M)[0].split()
        x, w = int(line[2]), int(line[4])
        boxes[code] = (x, x + w)
    assert boxes[41][1] <= boxes[42][0], (face, boxes)
    centers, heights, stems = [], [], []
    for code in (31, 32, 36, 38):  # flags 0, 1, 2, 3
        line = re.search(rf'^annunciator {code} .*$', text, re.M)[0].split()
        x, _, w, _, size = map(int, line[2:7])
        font = ImageFont.truetype(str(face.parent / filename), 4 * size)
        char = line[-1].strip('"')
        mask, (left, _) = font.getmask2(char)
        l, t, r, b = mask.getbbox()
        centers.append(x + w / 2 + (left + (l + r - font.getlength(char)) / 2) / 4)
        heights.append((b - t) / 4)
        # At 3/8 of the height only the zero has two strokes.
        row = t + round((b - t) * 3 / 8)
        ink = sum(mask.getpixel((col, row)) for col in range(l, r)) / (4 * 255)
        stems.append(ink / 2 if code == 31 else ink)
    assert max(heights) - min(heights) <= 1.5, (face, heights)
    assert abs(stems[1] - (stems[0] + stems[2] + stems[3]) / 3) <= 1, (face, stems)
    assert abs(centers[1] - (centers[0] + centers[2]) / 2) <= 1, (face, centers)


def check_fonts(skins):
    seen = set()
    for directory in sorted(skins.glob('real*')):
        name = directory.name.rsplit('-', 1)[0] + '-adaptive'
        files = {path.name for path in directory.glob('*.ttf')}
        assert files, directory
        for filename in files:
            assert re.fullmatch(re.escape(name) + r'-[a-z0-9-]+-(regular|medium|bold)\.ttf',
                                filename), filename
            assert filename.casefold() not in seen, filename
            seen.add(filename.casefold())
        for face in directory.glob('*.face'):
            if name.startswith(('real14b-', 'real22s-', 'real32s-', 'real32sii-')):
                check_flags(face)
            references = set(re.findall(r'^font \w+ "([^"]+)"$', face.read_text(encoding='utf-8'), re.M))
            assert references == files, (face, references ^ files)
    return len(seen)


if __name__ == '__main__':
    print(f'{check_fonts(layout.view())} face-scoped fonts verified')
