#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Make the packages of a faceplate release.

    python3 tools/package.py OUT [--style adaptive|photo] [--previous DIR]

writes OUT/adaptive-VERSION/ and OUT/photo-VERSION/ (VERSION from adaptive/VERSION and photo/VERSION):
one flat ZIP of faceplates for each emulator, the source ZIP, and SHA256SUMS. A user needs only the
ZIP of their emulator. Both source ZIPs unpack into the folder emuplus-faceplates; each one makes its
own packages, and the two unpacked over each other give the whole repository.

Every file in a ZIP has the date and time of its own last change: of the commit that last changed it
or, in an unpacked source ZIP, of the file itself. Two runs give the same bytes.

--previous names the folder of the last release and refuses changed faceplates under the same version.
"""
import argparse
import hashlib
import json
import re
import struct
import subprocess
import time
from functools import cache
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from skin_layout import EMULATORS, ROOT, STYLES, Layout

TOP = 'emuplus-faceplates'
NOTICES = json.loads((ROOT / 'tools/notices.json').read_text())
REFERENCES = re.compile(
    r'^\s*(?:Include|Bitmap|Patch|Icon|Face|AlternateFace|TerminalTallFace|'
    r'TerminalSideFace\s+\d+\s+\d+|Font\s+\w+)\s+"([^"]+)"', re.I | re.M)
# The Large Screen of Emu71+ opens these by name.
TERMINAL_FILES = ('Inconsolata-Regular.ttf', 'JetBrainsMono-Terminal.ttf', 'Emu71TerminalCode-Regular.ttf',
                  'HP71B.ROM', 'Hpilrom.bin')
# Beside the faceplates: what to know before installing them.
READ_FIRST = {'28': lambda style: (f'NOTICE-{style.upper()}-SKINS.md', 'shared/28/CREDITS.md'),
              '42': lambda style: (f'README-{style.upper()}-SKINS.txt', f'{style}/42/notices/README-{style.upper()}-SKINS.txt')}


def git(*arguments):
    return subprocess.check_output(['git', *arguments], cwd=ROOT)


@cache
def in_git():
    return (ROOT / '.git').exists()


@cache
def changes():
    """{path: time of the commit that last changed it}"""
    if git('rev-parse', '--is-shallow-repository').strip() == b'true':
        raise SystemExit('The dates of the files need the full history: git fetch --unshallow')
    if git('status', '--porcelain'):
        raise SystemExit('Commit first: the packages take each file and its date from the history.')
    times, now = {}, None
    for line in git('-c', 'core.quotepath=off', 'log', '--format=@%ct', '--name-only', '--no-renames').decode().splitlines():
        if line.startswith('@'):
            now = int(line[1:])
        elif line:
            times.setdefault(line, now)
    return times


def changed(path):
    return changes()[path.relative_to(ROOT).as_posix()] if in_git() else int(path.stat().st_mtime)


def write(bundle, name, data, epoch, mode=0o644):
    info = ZipInfo(name, time.gmtime(epoch)[:6])
    info.create_system = 3
    info.external_attr = (0o100000 | mode) << 16
    info.extra = struct.pack('<HHBI', 0x5455, 5, 1, epoch)     # the full second, in UTC
    bundle.writestr(info, data, compress_type=ZIP_DEFLATED)


def faceplates(number, style, allowed):
    """{file name: the repository files with these contents} of one faceplate ZIP."""
    layout = Layout(number)
    skins, files = layout.view(), {}

    def collect(path):
        origin = layout.origin(path)
        if origin not in allowed:
            raise SystemExit(f'{origin}: missing from the source list')
        origins = files.setdefault(path.name, [])
        if origin in origins:
            return
        data = path.read_bytes()
        if origins and origins[0].read_bytes() != data:
            raise SystemExit(f'Two different files are named {path.name}')
        origins.append(origin)
        if path.suffix.lower() in ('.kml', '.kmi', '.face'):
            for name in REFERENCES.findall(data.decode('latin1')):
                collect(path.with_name(name))

    for script in sorted(skins.glob('real*/*.kml')):
        if layout.origin(script) not in allowed:
            continue
        terminal = '-terminal' in script.stem
        if ('-adaptive' in script.stem or terminal) == (style == 'adaptive'):
            collect(script)
            for name in TERMINAL_FILES if terminal else ():
                collect(script.with_name(name))
            for text in script.parent.glob('*.txt') if style == 'adaptive' else ():
                if layout.origin(text) in allowed:
                    collect(text)
    if number in READ_FIRST:
        name, source = READ_FIRST[number](style)
        files[name] = [ROOT / source]
    return files


def notices(number, style):
    return {f'LICENSES/{style}/{name}': [ROOT / source] for name, source in NOTICES[style][number].items()}


def source_files(style):
    """Only tracked files, or the list that travelled with this source ZIP."""
    if in_git():
        names = git('ls-files', '-z').decode().split('\0')
    else:
        manifest = ROOT / style / 'SOURCES.txt'
        if not manifest.is_file():
            raise SystemExit(f'Unpack the source ZIP again: {manifest} is missing.')
        names = manifest.read_text(encoding='utf-8').splitlines()
    paths = []
    for name in names:
        if not name or any(name.startswith(other + '/') for other in STYLES if other != style):
            continue
        path = ROOT / name
        if (not path.is_relative_to(ROOT) or path.resolve() != path or not path.is_file()
                or name.endswith('nameplate-outlines.json') or name == f'{style}/SOURCES.txt'):
            raise SystemExit(f'Cannot package source file {name!r}')
        paths.append(path)
    return sorted(paths)


def version(style):
    return (ROOT / style / 'VERSION').read_text().strip()


def package(style, destination):
    paths = source_files(style)
    allowed = set(paths)
    folder = destination / f'{style}-{version(style)}'
    folder.mkdir(parents=True, exist_ok=True)
    if any(folder.iterdir()):
        raise SystemExit(f'{folder} is not empty')
    made = []
    for number in EMULATORS:
        made.append(folder / f'emu{number}plus-{style}-skins-{version(style)}.zip')
        files = faceplates(number, style, allowed)
        with ZipFile(made[-1], 'w') as bundle:
            for name, origins in [*sorted(files.items()), *notices(number, style).items()]:
                write(bundle, name, origins[0].read_bytes(), max(map(changed, origins)))
        print(f'{made[-1].name}: {len(files)} files, {sum(n.endswith(".kml") for n in files)} entries in File > New')
    made.append(folder / f'emuplus-{style}-skins-{version(style)}-source.zip')
    with ZipFile(made[-1], 'w') as bundle:
        listing = ''.join(path.relative_to(ROOT).as_posix() + '\n' for path in paths)
        write(bundle, f'{TOP}/{style}/SOURCES.txt', listing.encode('utf-8'), max(map(changed, paths)))
        for path in paths:
            write(bundle, f'{TOP}/{path.relative_to(ROOT).as_posix()}', path.read_bytes(), changed(path),
                  0o755 if path.stat().st_mode & 0o100 else 0o644)
    print(f'{made[-1].name}: {len(paths) + 1} files')
    (folder / 'SHA256SUMS').write_text(''.join(
        f'{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.name}\n' for path in made))
    return made


def contents(path):
    with ZipFile(path) as bundle:
        return {name: bundle.read(name) for name in bundle.namelist() if not name.startswith('LICENSES/')}


def refuse_changed(made, previous):
    for path in made:
        old = next(iter(previous.rglob(path.name)), None)
        if old and not path.name.endswith('-source.zip') and contents(old) != contents(path):
            raise SystemExit(f'{path.name}: changed since {old}. Raise the version.')


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('out', type=Path)
    parser.add_argument('--style', choices=STYLES, action='append')
    parser.add_argument('--previous', type=Path)
    arguments = parser.parse_args()
    present = [style for style in STYLES if (ROOT / style / 'VERSION').is_file()]
    for style in arguments.style or present:
        made = package(style, arguments.out)
        if arguments.previous:
            refuse_changed(made, arguments.previous)


if __name__ == '__main__':
    main()
