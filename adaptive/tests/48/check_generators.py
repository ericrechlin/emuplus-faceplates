#!/usr/bin/env python3
"""The faceplate generators give the committed files.

Each generator runs on a copy of the faceplates, which must come out unchanged.
make_landscape.py needs Python only and always runs. The others need inputs
and tools from outside this repository. Without them the check says NOT
COMPLETE, names what is missing and ends with status 77:

    GEN_PYTHON      a Python with NumPy, Pillow, fontTools, freetype-py and
                    skia-pathops
All but make_39gp.py also need potrace on PATH, and these (REALCALCS/48 means
that folder of the RealCalcs repository at the commit given):

    make_38g.py     REALCALCS_38G            REALCALCS/48 at d63a8258
    make_39g.py     REALCALCS_39G            the original real39g-l and real40g-l
                                             .kml and .png (hashes in the script)
                    JOST                     the folder with Jost-Italic.ttf and OFL.txt
    make_48sx.py    REALCALCS_48             REALCALCS/48 at d60c8ebc
                    NONPAREIL_TOOLS          tools/ of a Nonpareil+ checkout
                                             (default: ../nonpareil-plus/tools)
    make_49g.py     REALCALCS_49G            REALCALCS/48 at 66a46cfb
                    REALCALCS_49G_ADAPTIVE   the b797047b real49g-xxxl.png
                    JOST
    make_50g.py     REALCALCS_50G            real50g-xxxl at 15cbf049 and real49gp-xxxl
                                             at 66a46cfb
                    JOST_UPRIGHT             the folder with Jost.ttf and OFL.txt

The commercial fonts that make_38g.py, make_39g.py and make_49g.py can take
are left out: the outlines already in the faces are kept.
"""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'tools'))
from skin_layout import Layout  # noqa: E402

PYTHON = os.environ.get('GEN_PYTHON') or sys.executable


FOLDERS = ('shared', 'adaptive', 'photo')
missed = []


def skip(name, why):
    missed.append(name)
    print(f'{name}: NOT RUN: {why}')


def files(root):
    return {path.relative_to(root).as_posix(): path.read_bytes() for folder in FOLDERS
            for path in (root / folder).rglob('*') if path.is_file() and '__pycache__' not in path.parts}


def check(name, commands):
    """Run the commands (script, arguments; {view} is the flat view of the copy) and compare."""
    with tempfile.TemporaryDirectory() as work:
        copy, view = Path(work) / 'copy', Path(work) / 'view'
        for folder in (*FOLDERS, 'tools'):
            shutil.copytree(ROOT / folder, copy / folder, ignore=shutil.ignore_patterns('__pycache__'))
        subprocess.run([sys.executable, '-B', copy / 'tools/skin_layout.py', '48', view],
                       check=True, stdout=subprocess.DEVNULL)
        if name == 'make_landscape.py':
            # An unchanged face alone cannot tell us that the driver visited it.
            portraits = list((copy / 'adaptive/48').glob('*/*/*-adaptive.face'))
            assert len(portraits) == 16
            for portrait in portraits:
                partner = portrait.with_name(portrait.stem + '-landscape.face')
                partner.write_bytes(b'stale landscape\n')
        for script, *arguments in commands:
            run = subprocess.run([sys.executable if script == 'make_landscape.py' else PYTHON, '-B',
                                  copy / 'adaptive/48' / script, *(a.format(view=view) for a in arguments)],
                                 capture_output=True, text=True)
            if run.returncode:
                print(f'{name}: {script} failed\n{run.stderr}')
                return False
            if 'NOT written back' in run.stdout:        # then nothing below would differ
                print(f'{name}: {script}: {run.stdout.strip()}')
                return False
        before, after = files(ROOT), files(copy)
        different = sorted(k for k in before.keys() | after.keys() if before.get(k) != after.get(k))
        for path in different:
            print(f'{name}: {path} differs from what the generator writes')
        if not different:
            print(f'{name}: matches the committed files')
        return not different


def missing(*modules):
    probe = subprocess.run([PYTHON, '-c', 'import ' + ', '.join(modules)], capture_output=True, text=True)
    return probe.returncode and probe.stderr.strip().splitlines()[-1]


def main():
    if not (ROOT / 'photo/48').is_dir():
        print('NOT COMPLETE: the generators also need the Photo faceplates (the source package for photo)')
        return 77
    ok = check('make_landscape.py', [['make_landscape.py']])
    if why := missing('numpy', 'PIL', 'fontTools', 'pathops'):
        skip('all but make_landscape.py', why)
        return finish(ok)
    # The 48 generators read the drawing code and fonts of the Emu42+ faceplates from a flat view.
    emu42 = Layout('42').view()
    ok &= check('make_39gp.py', [
        ['make_39gp.py', f'{{view}}/{folder}', str(emu42), f'{{view}}/{folder}', '--model', model]
        for model, folder in (('39g+', 'real39gp-l'), ('39gs', 'real39gs-l'), ('40gs', 'real40gs-l'))])

    def inputs(script, *names):
        """The folders or files named, as paths; None, having said why, if one is missing."""
        unset = [n for n in names if not os.environ.get(n)]
        if unset or not shutil.which('potrace'):
            skip(script, 'set ' + ', '.join(unset) if unset else 'no potrace')
            return None
        return [str(Path(os.environ[n]).resolve()) for n in names]

    if found := inputs('make_49g.py', 'REALCALCS_49G', 'REALCALCS_49G_ADAPTIVE', 'JOST'):
        source, photo, jost = found
        ok &= check('make_49g.py', [['make_49g.py', source, str(emu42), jost, '{view}/real49g-xxxl',
                                     '--adaptive-photo', photo]])

    pioneer = str(emu42)
    why = missing('freetype')
    if why:
        skip('make_38g.py', why)
    elif found := inputs('make_38g.py', 'REALCALCS_38G'):
        ok &= check('make_38g.py', [['make_38g.py', *found, pioneer, '{view}/real38g-xxxl']])

    if found := inputs('make_39g.py', 'REALCALCS_39G', 'JOST'):
        source, jost = found
        ok &= check('make_39g.py', [
            ['make_39g.py', source, pioneer, f'{{view}}/{folder}', f'{jost}/Jost-Italic.ttf',
             '--model', model] for model, folder in (('39G', 'real39g-l'), ('40G', 'real40g-l'))])

    nonpareil = Path(os.environ.get('NONPAREIL_TOOLS') or ROOT.parent / 'nonpareil-plus/tools')
    outlines = [path for path in (os.environ.get('NAMEPLATE_OUTLINES') or ROOT / 'adaptive/42/nameplate-outlines.json',
                                  ROOT / 'adaptive/48/48sx-nameplate-outlines.json') if not Path(path).is_file()]
    if outlines:
        skip('make_48sx.py', f'no {Path(outlines[0]).name}, from a commercial font (adaptive/48/48sx/README.md)')
    elif not nonpareil.is_dir():
        skip('make_48sx.py', 'no Nonpareil+ tools (set NONPAREIL_TOOLS)')
    elif found := inputs('make_48sx.py', 'REALCALCS_48'):
        ok &= check('make_48sx.py', [['make_48sx.py', *gx, *found, pioneer, str(nonpareil.resolve())]
                                     for gx in ([], ['--gx'])])

    if found := inputs('make_50g.py', 'REALCALCS_50G', 'JOST_UPRIGHT'):
        source, jost = found
        ok &= check('make_50g.py', [
            ['make_50g.py', source, pioneer, jost, f'{{view}}/{folder}', '--model', model]
            for model, folder in (('50g', 'real50g-xxxl'), ('50g Blue', 'real50g-xxxl'),
                                  ('49g+', 'real49gp-xxxl'), ('48gII', 'real48gii-l'))])
    return finish(ok)


def finish(ok):
    if missed:
        print('NOT COMPLETE, not run:', ', '.join(missed))
    return 1 if not ok else 77 if missed else 0


if __name__ == '__main__':
    raise SystemExit(main())
