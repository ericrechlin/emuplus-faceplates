"""Check the shipped clamshell materials and key/LCD repaints with and without grain.

Run it with the path to the face_paint built from an Emu42+ source package.
"""
import argparse
from pathlib import Path
from subprocess import DEVNULL, run
from tempfile import TemporaryDirectory

from PIL import Image, ImageChops
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'tools'))
from skin_layout import Layout

skin_layout = Layout('42')


def render(painter, face, target, dimensions, options):
    run([painter, face, target, *map(str, dimensions), *options], check=True, stdout=DEVNULL)
    with Image.open(target) as image:
        return image.convert('RGB')


def check_model(painter, model, target):
    directory = skin_layout.view() / f'real{model}-xl'
    face = directory / f'real{model}-adaptive.face'
    reference = target.parent / f'{model}-smooth.face'
    reference.write_text(face.read_text().replace(' texture grain 22 6 5917 adaptive', ''))
    for font in directory.glob('*.ttf'):
        (target.parent / font.name).symlink_to(font.resolve())
    faces = [reference, face]
    regions = {
        'left shell': ((4, 100, 17, 500), False),
        'chart rim': ((45, 15, 675, 31), False),
        'upper hinge ends': ((712, 18, 848, 146), False),
        'lower hinge ends': ((712, 1132, 848, 1264), False),
        'left keyboard rim': ((19, 610, 34, 1190), False),
        'bottom rim': ((60, 1262, 660, 1275), False),
        'right keyboard rim': ((1522, 610, 1533, 1190), False),
        'chart to keyboard band': ((76, 556, 647, 567), True),
        'screen to keyboard band': ((900, 544, 1496, 565), True),
        'hinge': ((710, 172, 847, 1100), True),
        'right shell': ((1534, 240, 1546, 491), False),
        'screen surround': ((938, 235, 1460, 297), True),
        'chart': ((45, 45, 676, 540), False),
        'nameplate': ((912, 55, 1488, 214), False),
        'glass': ((930, 320, 1460, 471), False),
        'left keyboard': ((48, 585, 662, 1234), False),
        'right keyboard': ((891, 591, 1505, 1234), False),
    }
    # Activate both independent layers in one paint. The annunciator lives
    # above the midpoint and key 71 below it in both layouts.
    for layout, size, options in [('Full', (388, 322), []), ('Compact', (653, 496), ['--compact'])]:
        idle = [render(painter, skin, target, size, options) for skin in faces]
        material = ImageChops.difference(*idle)
        assert material.getbbox(), (model, layout, 'missing grain')
        if layout == 'Full':
            for name, (box, textured) in regions.items():
                scaled = [(n + 2) // 4 for n in box]
                assert bool(material.crop(scaled).getbbox()) == textured, (model, name)
        active = [render(painter, skin, target, size, options + ['--key', '71', '--ann', '4'])
                  for skin in faces]
        assert ImageChops.difference(*active) == material, (model, layout, 'grain changed')
        width, height = size
        for before, after in zip(idle, active):
            changes = ImageChops.difference(before, after)
            assert changes.crop((0, 0, width, height // 2)).getbbox(), (model, layout, 'annunciator')
            assert changes.crop((0, height // 2, width, height)).getbbox(), (model, layout, 'key')
        print(f'{model} {layout} passed')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('painter', type=Path)
    args = parser.parse_args()
    with TemporaryDirectory() as scratch:
        for model in ('19bii', '28s'):
            directory = Path(scratch) / model
            directory.mkdir()
            check_model(args.painter.resolve(), model, directory / 'frame.ppm')
