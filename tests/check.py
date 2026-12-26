#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Run the checks of the faceplates side by side.

    python3 tests/check.py [NAME ...] [--source 42=DIR ...] [--released DIR]

NAME picks the checks whose name contains it. The checks that paint faces need the painter of each
emulator: --source names an unpacked Emu28+, 42+, 48+ or 71+ source package, in which this builds
tests/face_paint.c with make and the C compiler. --released names a folder with released skin ZIPs;
the faceplates in the packages made here must have the same bytes.

A check that could not run in full ends with status 77. Then this says NOT COMPLETE, names it and
ends with 77 as well.
"""
import argparse
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from skin_layout import EMULATORS, Layout  # noqa: E402


def painter(number, source):
    program = source.resolve() / 'build/i686-w64-mingw32/face_paint'
    subprocess.run(['make', '-C', str(source), str(program)], check=True, stdout=subprocess.DEVNULL)
    return str(program)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('names', nargs='*')
    parser.add_argument('--source', action='append', default=[], metavar='NUMBER=DIR')
    parser.add_argument('--released', type=Path)
    arguments = parser.parse_args()
    sources = {number: Path(folder) for number, folder in (pair.split('=', 1) for pair in arguments.source)}

    # name: (command, emulator whose painter it needs)
    checks = {'packages': (['tests/check_packages.py', *(['--released', str(arguments.released)] if arguments.released else [])], None),
              'layout': (['tests/check_layout.py'], None),
              'generator safety': (['tests/check_safety.py'], None),
              'PC keys': (['tests/check_bindings.py'], None),
              '42 key codes': (['tests/42/check_key_codes.py'], None)}
    if (ROOT / 'adaptive').is_dir():
        a = 'adaptive/tests'
        checks |= {
            '42 legends': (['adaptive/42/pioneer_legends.py', '--check', 'adaptive/42'], None),
            '42 fonts': ([f'{a}/42/check_skin_fonts.py'], None),
            '42 titles': ([f'{a}/42/check_skin_titles.py'], None),
            '42 keyboard': ([f'{a}/42/check_keyb42s.py'], None),
            '42 generated keyboards': ([f'{a}/42/check_bert.py'], None),
            '42 clamshell': ([f'{a}/42/check_clamshell_finishes.py'], '42'),
            '48 keys': ([f'{a}/48/check_48_keys.py'], None),
            '48 scripts': ([f'{a}/48/check_adaptive_scripts.py'], None),
            '48 theme': ([f'{a}/48/check_skin_theme.py'], None),
            '48 generators': ([f'{a}/48/check_generators.py'], None),
        }
        checks |= {f'{n} stretch': ([f'{a}/{n}/check_skin_stretch.py'], n) for n in EMULATORS}
    checks = {name: check for name, check in checks.items()
              if not arguments.names or any(wanted in name for wanted in arguments.names)}
    if not checks:
        raise SystemExit('No check has that name.')
    for number in EMULATORS:        # once, before the checks read it side by side
        Layout(number).view()

    def run(item):
        name, (command, number) = item
        start = time.monotonic()
        if number and number not in sources:
            return name, 77, f'not run: it needs --source {number}=DIR\n', 0
        extra = [painters[number].result()] if number else []
        done = subprocess.run([sys.executable, '-B', *command, *extra], cwd=ROOT, text=True,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        return name, done.returncode, done.stdout, time.monotonic() - start

    needed = {number for _, number in checks.values() if number in sources}
    with ThreadPoolExecutor(len(EMULATORS)) as build, ThreadPoolExecutor(len(os.sched_getaffinity(0))) as pool:
        painters = {number: build.submit(painter, number, sources[number]) for number in needed}
        results = list(pool.map(run, checks.items()))
    for name, status, output, seconds in results:
        lines = output.strip().splitlines()
        print(f'{"PASS" if status == 0 else "NOT COMPLETE" if status == 77 else "FAIL"} {name} ({seconds:.0f} s)')
        print('\n'.join('    ' + line for line in (lines[-3:] if status == 0 else lines)))
    failed = [name for name, status, *_ in results if status not in (0, 77)]
    partly = [name for name, status, *_ in results if status == 77]
    if failed:
        print('FAILED:', ', '.join(failed))
    if partly:
        print('NOT COMPLETE:', ', '.join(partly))
    if not failed and not partly:
        print(f'All {len(results)} checks passed.')
    return 1 if failed else 77 if partly else 0


if __name__ == '__main__':
    sys.exit(main())
