#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Follow the PC key down and up paths in the shared keyboard scripts."""
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]


def stroke(script, key, modifier=None, memory=None):
    blocks = {int(n): body for n, body in re.findall(
        r'^Scancode (\d+)\b(.*?)(?=^Scancode |\Z)', script, re.M | re.S)}
    held, flags, buttons, pressed = set(), set(), set(), []

    def send(code, down):
        (held.add if down else held.remove)(code)
        active = [True]
        for line in blocks.get(code, '').splitlines():
            words = line.partition('#')[0].split()
            if not words:
                continue
            op, *args = words
            a, *rest = list(map(int, args)) or [None]
            if op == 'End':
                active.pop()
            elif op == 'Else':
                active[-1] = not active[-1]
            elif op == 'IfPressed':
                active.append(a in held)
            elif op == 'IfFlag':
                active.append(a in flags)
            elif op == 'IfMem':
                mask, want = rest
                active.append((memory or {}).get(a, 0) & mask == want)
            elif all(active):
                if op in ('SetFlag', 'ResetFlag'):
                    (flags.add if op == 'SetFlag' else flags.discard)(a)
                else:
                    assert op in ('Press', 'Release', 'Map'), line
                    button = rest[0] if op == 'Map' else a
                    if op == 'Press' or (op == 'Map' and a in held):
                        buttons.add(button)
                        pressed.append(button)
                    else:
                        buttons.remove(button)
        assert not active or code not in blocks, code

    if modifier:
        send(modifier, True)
    send(key, True)
    if modifier:  # Release the modifier first, as a fast typist can.
        send(modifier, False)
    send(key, False)
    assert not flags and not buttons, (key, flags, buttons)
    return pressed


def check_28(read):
    for family, model, shift in [('28', '28c', 323850), ('42', '28s', 786702)]:
        for layout in ('gr', 'uk', 'us'):
            script = read(family, model, f'kb28-{layout}.kmi')
            if layout == 'gr':
                assert stroke(script, 55) == [42]
                assert stroke(script, 55, 18) == [154]
                assert stroke(script, 55, 16) == stroke(script, 111) == [45], (model, 'Shift+7')
            plain = 222 if layout == 'us' else 50
            assert stroke(script, plain) == ([41] if layout == 'us' else [63])
            # Windows sends 205 for a typed double quote when the map accepts it.
            assert stroke(script, 205, 16) == [21, 153], (model, layout, 'quote')
            assert stroke(script, 205, 16, {shift: 1}) == [153], (model, layout, 'shifted quote')
    print('28C and 28S: division, braces and quotes on the German, UK and US maps')


def check_bert(read):
    script = read('42', 'common', 'keyb10b.kmi')
    # The 20S and 21S share this map. Only the 20S has HEX mode.
    normal = [[12], [], [24], [], [51, 32], []]
    for memory in ({}, {0xa022: 7}):
        assert [stroke(script, k, memory=memory) for k in range(65, 71)] == normal
    assert stroke(script, 69, memory={0xa002: 8}) == [32]
    letters = [stroke(script, k, memory={0xa022: 8}) for k in range(65, 71)]
    assert letters == [stroke(script, k) for k in range(112, 118)] == [[n] for n in range(11, 17)], letters
    print('20S HEX: ABCDEF matches F1 to F6, normal 20S and 21S shortcuts preserved')


if __name__ == '__main__':
    def read(family, folder, name):
        return (ROOT / 'shared' / family / folder / name).read_text('latin1')

    check_28(read)
    check_bert(read)
