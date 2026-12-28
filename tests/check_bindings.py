#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Follow the PC key down and up paths in the shared keyboard scripts."""
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]


def stroke(script, key, modifier=None, memory=None, late=None):
    """The buttons a PC key presses. late is a modifier that goes down and up again while the key is held."""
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
    if late:
        send(late, True)
        assert buttons, (key, 'released by the modifier')
    send(key, False)
    if late:
        send(late, False)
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
    # The 20S and 21S share this map. A to F are printed on the top row and never depend on the mode.
    assert 'IfMem 40994' not in script
    top = [[n] for n in range(11, 17)]
    for memory in ({}, {0xa022: 8}, {0xa002: 8}, {0xa022: 8, 0xa002: 8}):
        for keys in (range(65, 71), range(112, 118)):
            assert [stroke(script, k, memory=memory) for k in keys] == top, memory
            assert [stroke(script, k, memory=memory, late=16) for k in keys] == top, memory
        # Shift changes E alone: it is the exponent, the shifted key 32.
        shifted = [stroke(script, k, 16, memory) for k in range(65, 71)]
        exponent = [32] if memory.get(0xa002) else [51, 32]
        assert shifted == [*top[:4], exponent, top[5]], (memory, shifted)
    # The 10B has a map of its own, without these letters.
    single = read('42', 'common', 'keyb10b-single-shift.kmi')
    normal = [stroke(single, k) for k in range(65, 71)]
    assert normal == [[26], [33], [24], [], [61, 41], [15]], normal
    print('20S and 21S: A to F press the six top keys in every mode, Shift+E is the exponent, 10B shortcuts unchanged')


if __name__ == '__main__':
    def read(family, folder, name):
        return (ROOT / 'shared' / family / folder / name).read_text('latin1')

    check_28(read)
    check_bert(read)
