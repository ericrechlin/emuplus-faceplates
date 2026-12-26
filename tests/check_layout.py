#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""What a generator changes in its view goes back to the right file.

Several views hold the same shared file. A change in one of them must reach shared/, whichever view
it is in; two different changes of one file must stop the generator before anything is written.
"""
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from skin_layout import PARTS, STYLES, VIEWS, Layout  # noqa: E402

# the generator: appends TEXT to each VIEW/NAME given as VIEW/NAME=TEXT
GENERATOR = '''
import sys
sys.path.insert(0, sys.argv[1] + '/tools')
from skin_layout import Layout
layout = Layout(sys.argv[2])
stage = layout.stage()
for change in sys.argv[3:]:
    name, text = change.split('=')
    with open(stage / name, 'ab') as file:
        file.write(text.encode())
layout.finish()
'''


def shared_files(number):
    """{shared file: the views that hold it} for the files of more than one view"""
    views = {}
    layout = Layout(number)
    for view in VIEWS[number]:
        for name, path in layout.sources(view).items():
            if path.parts[0] == 'shared':
                views.setdefault(path, []).append(view)
    return {path: names for path, names in views.items() if len(names) > 1}


def contents(root):
    return {path.relative_to(root): path.read_bytes() for part in PARTS for path in (root / part).rglob('*') if path.is_file()}


def generate(root, number, *changes):
    """Run the generator on the copy; returns its status, its output and the files it changed (then undone)."""
    before = contents(root)
    done = subprocess.run([sys.executable, '-B', '-c', GENERATOR, root, number, *changes], text=True,
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    after = contents(root)
    changed = {path: after.get(path) for path in before.keys() | after.keys() if before.get(path) != after.get(path)}
    for path in changed:
        if path in before:
            (root / path).write_bytes(before[path])
        else:
            (root / path).unlink()
    for line in done.stdout.splitlines():
        if line.startswith('Nothing was written back. The files are in '):
            shutil.rmtree(line.removeprefix('Nothing was written back. The files are in '))
    return done.returncode, done.stdout, changed


def check(number):
    files = shared_files(number)
    assert files, f'{number}: no file is in two views'
    with TemporaryDirectory() as work:
        root = Path(work)
        shutil.copytree(ROOT / 'tools', root / 'tools', ignore=shutil.ignore_patterns('__pycache__'))
        for part in PARTS:
            shutil.copytree(ROOT / part / number, root / part / number, ignore=shutil.ignore_patterns('__pycache__'))
        assert generate(root, number) == (0, '', {}), f'{number}: a generator that changes nothing changed something'
        for place in (0, -1):       # every shared file at once, in the first and then in the last view that has it
            status, output, changed = generate(root, number, *(f'{views[place]}/{path.name}=x' for path, views in files.items()))
            expected = {path: (ROOT / path).read_bytes() + b'x' for path in files}
            assert status == 0 and changed == expected, (number, status, output, sorted(expected.keys() ^ changed.keys()))
        path, views = next(iter(files.items()))
        status, _, changed = generate(root, number, *(f'{view}/{path.name}=x' for view in views))
        assert status == 0 and list(changed) == [path], f'{number}: the same change in all views'
        other = next(iter(VIEWS[number]))
        status, output, changed = generate(root, number, f'{views[0]}/{path.name}=x', f'{views[1]}/{path.name}=y',
                                           f'{other}/new.txt=z')
        assert status == 1 and not changed and str(path) in output, (number, status, output, list(changed))
        status, output, changed = generate(root, number, f'{other}/new.txt=z')
        assert status == 0 and [p.name for p in changed] == ['new.txt'], (number, status, output, list(changed))
    print(f'{number}: {len(files)} files of several views go back from the first and from the last; a clash writes nothing')


def main():
    missing = [style for style in STYLES if not (ROOT / style).is_dir()]
    if missing:
        print(f'NOT COMPLETE: a generator needs both kinds of faceplates; {missing[0]} is not here')
        return 77
    for number in VIEWS:
        if len(VIEWS[number]) > 1:
            check(number)
    return 0


if __name__ == '__main__':
    sys.exit(main())
