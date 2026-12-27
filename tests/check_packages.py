#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Make the packages and check them.

- Making them twice gives the same bytes.
- Each unpacked source ZIP makes the packages of its style again, byte for byte.
- Every file a script or face names is in the package, and every font has its licence there.
- Every file has the time of its own last change: never midnight, and not one time for all.
- With --released DIR: the faceplates have the same bytes as in the skin ZIPs under DIR
  (emu42plus-1.33.0.0-adaptive-skins.zip or emu42plus-adaptive-skins-1.0.zip). Texts may differ
  and are named.
"""
import argparse
import os
import re
import struct
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from package import NOTICES, REFERENCES  # noqa: E402
from skin_layout import EMULATORS, STYLES  # noqa: E402

TEXTS = ('.md', '.txt')
LICENCES = {'heros': 'GUST-FONT-LICENSE.txt', 'annunciators': 'GUST-FONT-LICENSE.txt', 'Inconsolata': 'OFL-Inconsolata.txt',
            'JetBrainsMono': 'OFL-JetBrainsMono.txt', 'TerminalCode': 'OFL-Cascadia.txt'}


def entry_time(info):
    assert info.extra[:5] == struct.pack('<HHB', 0x5455, 5, 1), f'{info.filename}: no exact time'
    return struct.unpack('<I', info.extra[5:9])[0]


def make(root, out, style=None):
    command = [sys.executable, '-B', root / 'tools/package.py', out, *(['--style', style] if style else [])]
    subprocess.run(command, check=True, stdout=subprocess.DEVNULL)
    return {path.relative_to(out).as_posix(): path for path in sorted(out.rglob('*')) if path.is_file()}


def same(first, second, what):
    assert first.keys() == second.keys(), (what, first.keys() ^ second.keys())
    for name in first:
        assert first[name].read_bytes() == second[name].read_bytes(), f'{what}: {name} differs'


def unpack(archive, folder):
    with ZipFile(archive) as bundle:
        for info in bundle.infolist():
            path = Path(bundle.extract(info, folder))
            path.chmod(info.external_attr >> 16 & 0o777)
            os.utime(path, (entry_time(info),) * 2)
    return folder / 'emuplus-faceplates'


def check_faceplates(archive, number, style):
    with ZipFile(archive) as bundle:
        names = bundle.namelist()
        assert len(names) == len({name.casefold() for name in names}), f'{archive.name}: a name twice'
        flat = {name for name in names if '/' not in name}
        # Both styles unpack beside the program and its own notices.
        for name in flat:
            assert name.casefold() not in {'notice.md', 'readme.md', 'readme.txt', 'copying', 'copying.txt'}, (
                f'{archive.name}: would replace the program file {name}')
        assert {name for name in names if '/' in name} == {f'LICENSES/{style}/{name}' for name in NOTICES[style][number]}
        for name, source in NOTICES[style][number].items():
            assert bundle.read(f'LICENSES/{style}/{name}') == (ROOT / source).read_bytes(), (archive.name, name)
        if number == '28':
            assert bundle.read(f'NOTICE-{style.upper()}-SKINS.md') == bundle.read(f'LICENSES/{style}/Faceplate-credits.md')
        for name in flat:
            if name.lower().endswith(('.kml', '.kmi', '.face')):
                for wanted in REFERENCES.findall(bundle.read(name).decode('latin1')):
                    assert wanted in flat, f'{archive.name}: {name} names {wanted}, which is missing'
        texts = {name.split('/')[-1] for name in names}
        for font in (name for name in flat if name.endswith('.ttf')):
            licence = next((text for part, text in LICENCES.items() if part in font), None)
            if licence is None:
                assert number == '48', font
                licence = 'OFL-Jost.txt'
            assert licence in texts, f'{archive.name}: {font} without {licence}'
        if number == '42' and style == 'photo':
            script = bundle.read('real27s-xxxl.kml')
            size = re.search(rb'Background\s+Offset\s+0\s+0\s+Size\s+(\d+)\s+(\d+)', script)
            width, height = struct.unpack('>II', bundle.read('real27s-xxxl.png')[16:24])
            assert int(size[1]) == width and int(size[2]) == height - 42, (archive.name, size.groups(), width, height)
            assert len(re.findall(rb"Down\s+\d+\s+2510\b", script)) == 7  # seven annunciator sprites
            assert archive.name != 'emu42plus-photo-skins-1.0.zip', '27S correction needs a new Photo version'
            # The minus, down triangle and six chevrons include the white
            # top row for color-key transparency. Their ink stays in place.
            for model in ('14b', '14b-50th', '22s', '32s', '32sii', '32sii-new'):
                script = bundle.read(f'real{model}-xxxl.kml')
                pattern = rb'Size (\d+) (\d+)\s+Offset \d+ (\d+)\s+Down (\d+) (\d+)'
                sprites = [tuple(map(int, m)) for m in re.findall(pattern, script)]
                assert sprites.count((40, 13, 120, 736, 2569)) == 1, model
                assert sprites.count((36, 41, 13, 8, 2511)) == 1, model
                assert sprites.count((38, 70, 206, 1105, 2511)) == 4, model
                assert sprites.count((38, 70, 210, 1105, 2511)) == 2, model
        times = {info.filename: entry_time(info) for info in bundle.infolist()}
    check_times(archive, times)


def check_times(archive, times):
    for name, when in times.items():
        assert when % 86400, f'{archive.name}: {name} is dated midnight'
    assert len(set(times.values())) > 1, f'{archive.name}: one time for all files'


def compare(archive, released):
    """The faceplates of the package against the released ZIP; returns the texts that differ."""
    with ZipFile(archive) as new, ZipFile(released) as old:
        ours, theirs = ({name: bundle.read(name) for name in bundle.namelist()} for bundle in (new, old))
        faces = [{name for name in files if not name.endswith(TEXTS)} for files in (ours, theirs)]
        assert faces[0] == faces[1], f'{archive.name}: other files than {released.name}: {sorted(faces[0] ^ faces[1])}'
        for name in faces[0]:
            assert ours[name] == theirs[name], f'{archive.name}: {name} differs from {released.name}'
        times = [{i.filename: entry_time(i) for i in bundle.infolist()} for bundle in (new, old)]
        moved = sorted(name for name in faces[0] if times[0][name] != times[1][name])
    texts = sorted(name for name in ours.keys() | theirs.keys() if ours.get(name) != theirs.get(name))
    return len(faces[0]), texts, moved


def check_repack(source, work):
    """An edited listed file belongs to the repack. Local working files do not."""
    root = unpack(source, work / 'edited')
    face = next((root / 'adaptive/48/48gx').glob('*/*-adaptive.face'))
    face.write_bytes(face.read_bytes() + b'# edit\n')
    extras = ['notes.e42', 'adaptive/42/nameplate-outlines.json', 'adaptive/48/48sx-nameplate-outlines.json',
              'local.ROM', 'backup.kml~', (face.parent / 'notes.txt').relative_to(root).as_posix()]
    for name in extras:
        (root / name).write_bytes(b'private')
    repacked = make(root, work / 'repacked')
    with ZipFile(next(path for path in repacked.values() if path.name == source.name)) as bundle:
        prefix = 'emuplus-faceplates/'
        assert bundle.read(prefix + face.relative_to(root).as_posix()) == face.read_bytes()
        unexpected = [name for name in extras if prefix + name in bundle.namelist()]
        assert not unexpected, unexpected
    with ZipFile(next(path for path in repacked.values() if path.name.startswith('emu48plus-'))) as bundle:
        assert bundle.read(face.name) == face.read_bytes() and 'notes.txt' not in bundle.namelist()


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--released', type=Path)
    arguments = parser.parse_args()
    styles = [style for style in STYLES if (ROOT / style).is_dir()]
    with TemporaryDirectory() as temporary:
        work = Path(temporary)
        first = make(ROOT, work / 'one')
        same(first, make(ROOT, work / 'two'), 'made twice')
        for style in styles:
            own = {name: path for name, path in first.items() if name.startswith(style)}
            source = next(path for path in own.values() if path.name.endswith('-source.zip'))
            with ZipFile(source) as bundle:
                check_times(source, {info.filename: entry_time(info) for info in bundle.infolist()})
            again = make(unpack(source, work / f'source-{style}'), work / f'again-{style}')
            same(own, again, f'made from {source.name}')
            if style == 'adaptive':
                check_repack(source, work)
        print(f'{len(first)} files: twice the same, and the same from the source packages')
        for number in EMULATORS:
            for style in styles:
                archive = next(p for p in first.values() if re.fullmatch(rf'emu{number}plus-{style}-skins-[^-]+\.zip', p.name))
                check_faceplates(archive, number, style)
                if arguments.released:
                    found = [p for p in arguments.released.rglob(f'emu{number}plus-*{style}-skins*.zip') if 'source' not in p.name]
                    assert len(found) == 1, f'{number} {style}: {len(found)} released ZIPs under {arguments.released}'
                    count, texts, moved = compare(archive, found[0])
                    print(f'{number} {style}: {count} faceplate files with the bytes of {found[0].name}'
                          + (f'; other times: {moved}' if moved else '') + (f'; texts changed: {texts}' if texts else ''))
    print('Packages complete: references, licences and times')


if __name__ == '__main__':
    main()
