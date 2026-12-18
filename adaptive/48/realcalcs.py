"""Artwork and KML helpers shared by the Emu48 RealCalcs skin generators."""
from contextlib import contextmanager
from io import BytesIO
import re
import shutil
import subprocess
from xml.etree import ElementTree

from fontTools.misc.transform import Transform
from fontTools.pens.recordingPen import RecordingPen
from fontTools.pens.transformPen import TransformPen
from fontTools.svgLib.path import parse_path
from PIL import Image

from make_face import Face
from make_landscape import write_landscape
from make_pioneer_dual_shift import draw_path


class KeyboardFace(Face):
    @contextmanager
    def artwork(self, x, y, role='legend'):
        self.add(f'# artwork {role}')
        self.add(f'stretch-anchor {x:g} {y:g}')
        yield
        self.add('stretch-anchor none')


def trace(mask, corner=0.7, tolerance=0.18):
    """Return design-space curves of one ink separation, including counters."""
    if not mask.any():
        raise ValueError('empty ink separation')
    pbm = BytesIO()
    Image.fromarray(~mask).save(pbm, format='PPM')
    svg = subprocess.check_output(['potrace', '-s', '-t', '2', '-a', str(corner), '-O', str(tolerance),
                                   '-o', '-', '-'], input=pbm.getvalue())
    pen = RecordingPen()
    transform = Transform(.1, 0, 0, -.1, 0, mask.shape[0])
    for node in ElementTree.fromstring(svg).findall('.//{*}path'):
        parse_path(node.attrib['d'], TransformPen(pen, transform))
    return pen


def tint_49gp_well(colour, plate):
    """Transfer the 49g+ carrier's shadows and highlights to a different coat."""
    reference = bytes.fromhex('c8c5b9')
    channels = []
    for base, shade, target in zip(reference, bytes.fromhex(colour[1:]), bytes.fromhex(plate[1:])):
        if shade < base:
            value = target * shade / base
        else:
            value = target + (255-target) * (shade-base) / (255-base)
        channels.append(round(value))
    return '#' + bytes(channels).hex()


def stacked_dots(face, dot, head, diameter, colour, anchor, *, comma_tail):
    # Both marks use the same circle. The rounded head carries a tail
    # continuing from its rightmost point to the lower left.
    circle = 'M 1 0 A 1 1 0 1 1 -1 0 A 1 1 0 1 1 1 0 Z'
    tail = 'M 1 0 C 1 1.15 .4 1.9 -.75 2.25 L -.9 1.9 Q .1 1.22 .04 .66 Z'
    for centre,paths in ((dot,(circle,)),(head,(circle,tail) if comma_tail else (circle,))):
        x,y = centre
        tr = Transform().translate(round(x,2),round(y,2)).scale(diameter/2)
        for path in paths:
            draw_path(face,path,tr,colour,anchor)


def guarded_rom_patches(script):
    pattern = r'(?im)^([ \t]*Rom[ \t]+"rom\.49g")(\r?\n)'
    if 'hp49-1196.gpatch' in script:     # an input that is one of our own skins
        return script

    def insert(match):
        newline = match[2]
        return match[0] + ''.join(f'\tPatch "hp49-{version}.gpatch"{newline}'
                                  for version in ('1196', '210', '215'))

    return re.sub(pattern, insert, script, count=1)


def write_photo_script(source, skin, photo, model, original_size, title):
    bitmap = source / f'{photo}.png'
    destination = skin / bitmap.name
    original = (source / f'{photo}.kml').read_bytes()
    # Global Color is the Win32 window-region chroma key. Preserve the
    # mask when changing it, including opaque greys inside the photograph.
    if model != '40G' and b'Color  0 190 190 190' in original.split(b'End', 1)[0]:
        import numpy as np
        with Image.open(bitmap) as image:
            rgb = np.array(image.convert('RGB'))
        old = (rgb == 190).all(axis=2)
        rgb[(rgb == 127).all(axis=2)] = 128
        rgb[old] = 127
        Image.fromarray(rgb).save(destination)
        original = original.replace(b'Color  0 190 190 190', b'Color  0 127 127 127', 1)
    else:
        shutil.copyfile(bitmap, destination)
    script = original.decode('cp1252').replace(f"Eric's Real {model} ({original_size})", title)
    (skin / f'{photo}.kml').write_bytes(guarded_rom_patches(script).encode('cp1252'))


def write_scripts(source, skin, photo, prefix, src, model, original_size='XXXL'):
    write_photo_script(source, skin, photo, model, original_size, f"Eric's Real HP {model}, Photo")
    write_adaptive_scripts(skin, prefix, src, model)


def write_adaptive_scripts(skin, prefix, src, model, name=None):
    """Write the shared button body and both layouts in each orientation.

    The chooser titles read "Eric's Real HP <model>". A variant with its own
    name, such as the 50g Blue, passes that name; every title keeps the HP."""
    calculator = f'HP {name or model}'
    global_block = guarded_rom_patches(src).split('Global\n')[1].split('\nEnd')[0]
    global_block = re.sub(r'(?m)^([ \t]*Color[ \t]+0)[ \t]+\d+[ \t]+\d+[ \t]+\d+', r'\1 127 127 127', global_block)
    global_block = re.sub(r'^\s*Title.*$', '', global_block,flags=re.M)
    global_block = re.sub(r'Bitmap\s+"[^"]+"',f'Face "{prefix}.face"',global_block)
    (skin / f'{prefix}-global.kmi').write_text(global_block+'\n',encoding='cp1252')
    body = src[src.index('Lcd\n'):]
    body = re.sub(r'^Annunciator \d+\n.*?^End\n','',body,flags=re.M|re.S)
    body = re.sub(r'^\s*(?:Offset|Size|Down|Zoom)\s+[\d \t]+$','',body,flags=re.M)
    (skin / f'{prefix}-body.kmi').write_text(re.sub(r'\n{3,}','\n\n',body),encoding='cp1252')
    for suffix, title, option in [('', 'Adaptive', ''),('-compact','Adaptive (Compact)','\tCompact\n')]:
        (skin / f'{prefix}{suffix}.kml').write_text(
            f'Global\n\tTitle "Eric\'s Real {calculator}, {title}"\n\tInclude "{prefix}-global.kmi"\n'
            f'{option}End\n\nInclude "{prefix}-body.kmi"\n', encoding='cp1252')
    write_landscape(skin, prefix)
