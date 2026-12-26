#!/usr/bin/env python3
"""Make the on-key words and the letters beside the keys agree across the Pioneer faces.

Every word printed on a cap is set in the face's medium font at one cap height and one
condensing factor; the longest words are condensed further to stay on the key, and the C of the
ON key is larger and not condensed. INPUT and ENTER, on the wide keys, take the 14B's and the 32S's artwork. The dark
letter boxes of the 20S, 22S and 32S start at the edge of the key well, and the 21S letters A-F
keep their distance from it. Run it after pioneer_layout.py; it needs no scans.
"""

import argparse
from pathlib import Path

import layout
import re

from pioneer_layout import FACE, move_art, number, read_rectangles

BUTTON = re.compile(r"(?m)^# Button (\d+): (.+)$")
ON_CAP = re.compile(r"(?m)^stretch-anchor [^\n]+\nwhen key (\d+) ([01]) (?:path|text) [\s\S]*?^stretch-anchor none\n")
WORDS = frozenset("STO RCL SIN COS TAN LN LOG XEQ STAT EVAL EXIT DSP PRT CLR CST PRC MAR "
                  "PV PMT FV N K E C CFj RM M+ →M I/YR".split())
COPIED = {"INPUT": "14b", "ENTER": "32s"}
CAP_HEIGHT = 39
CONDENSE = 0.83          # of the font's own width, as on the printed keys
WIDEST = 103             # STAT and EVAL fill no more of a small key than this
ON_C_CAP_HEIGHT = 50     # the C of the ON key, at the font's own width
WELL_MARGIN = 7          # the key well reaches this far beyond the key
# Centres of the 21S statistics letters A-F beyond the wells.
STAT_GAP_21S = {11: 10.855, 12: 9.041, 13: 9.944, 14: 9.203, 15: 8.247, 16: 7.501}
STAT_LETTER = re.compile(r'(?m)^text (\S+)( \S+ \S+ #\w+ center bold yscale 1\.27 "[A-F]")$')
LETTER_RECT = re.compile(rf"(?m)^rect (\S+) (\S+) (\S+) (\S+) radius 3 fill (#37353a|#353438)$")   # 22S and 32S; 20S


def buttons(source):
    starts = list(BUTTON.finditer(source))
    for index, match in enumerate(starts):
        end = starts[index + 1].start() if index + 1 < len(starts) else len(source)
        yield int(match[1]), match[2], match.start(), end


def primary(block, key, state):
    return [match for match in ON_CAP.finditer(block)
            if int(match[1]) == key and int(match[2]) == state]


def move_primary(source, dx, dy, old_key, new_key):
    result = []
    for line in source.splitlines():
        fields = re.findall(r'"[^"]*"|\S+', line)
        condition = 4 if fields[0] == "when" else 0
        if condition:
            assert int(fields[2]) == old_key
            fields[2] = str(new_key)
        move_art(fields, condition, dx, dy)
        result.append(" ".join(fields))
    return "\n".join(result) + "\n"


def medium_word(block, label, font_path):
    """The word at the shared cap height, with its ink centred on the cap."""
    from fontTools.ttLib import TTFont

    with TTFont(font_path) as font:
        cmap = font.getBestCmap()
        metrics = font["hmtx"].metrics
        glyphs = font["glyf"]
        cursor = 0
        left, right = [], []
        for char in label:
            name = cmap[ord(char)]
            advance, bearing = metrics[name]
            glyph = glyphs[name]
            left.append(cursor + bearing)
            right.append(cursor + bearing + glyph.xMax - glyph.xMin)
            cursor += advance
        cap, condense = (ON_C_CAP_HEIGHT, 1) if label == "C" else (CAP_HEIGHT, CONDENSE)
        scale = cap / glyphs[cmap[ord("H")]].yMax
        wide = scale * min(condense, WIDEST / (scale * (max(right) - min(left))))
        anchor, condition = block.splitlines()[:2]
        cx, cy = map(float, anchor.split()[1:3])
        # The face text command centres the advances and the cap height.
        x = cx - wide * (min(left) + max(right) - cursor) / 2
        em = wide * font["head"].unitsPerEm
    return (f"{anchor}\n" +
            " ".join([*condition.split()[:4], "text", number(x), number(cy), number(em),
                      "white", "center", "medium", "yscale", number(scale / wide), f'"{label}"']) +
            "\nstretch-anchor none\n")


def place_side_letters(block, code, box, is_21s):
    well = box.x + box.w + WELL_MARGIN
    if is_21s and code in STAT_GAP_21S:
        block = STAT_LETTER.sub(lambda m: f"text {number(well + STAT_GAP_21S[code])}{m[2]}", block)
    rect = LETTER_RECT.search(block)
    if not rect:
        return block
    x, y, width, height = map(float, rect.groups()[:4])
    colour = rect[5]
    dx = well - x
    if not dx:
        return block
    if code in (16, 26):      # these fill the narrow margin up to the plate edge
        width -= dx
    head, tail = block[:rect.start()], block[rect.end():]
    start = head.rfind("stretch-anchor ")
    lines = []
    for line in (head[start:] + "\0" + tail).split("\n"):
        fields = re.findall(r'"[^"]*"|\0|\S+', line)
        if fields[:1] in (["text"], ["stretch-anchor"]) and fields[1] != "none":
            move_art(fields, 0, dx, 0)
            line = " ".join(fields)
        lines.append(line)
        if line == "stretch-anchor none":
            break
    group = head[start:] + "\0" + tail
    moved = "\n".join(lines + group.split("\n")[len(lines):])
    # A square strip under the rounded corners, so that the box meets the well all the way.
    new = (f"rect {number(well)} {number(y)} 4 {number(height)} fill {colour}\n"
           f"rect {number(well)} {number(y)} {number(width)} {number(height)} radius 3 fill {colour}")
    return head[:start] + moved.replace("\0", new)


def references(directory, landscape):
    """label: (key, block, box) of the faces whose wide-key artwork the others take."""
    result = {}
    for label, model in COPIED.items():
        path, = directory.rglob(f"real{model}-adaptive{landscape}.face")
        source = path.read_text()
        boxes = read_rectangles(source)
        for key, name, start, end in buttons(source):
            if name == label:
                result[label] = key, source[start:end], boxes[key]
    return result


def apply(path, source, copied):
    boxes = read_rectangles(source)
    updated = []
    cursor = 0
    for key, label, start, end in buttons(source):
        block = source[start:end]
        if label in WORDS or label in copied:
            for state in (0, 1):
                matches = primary(block, key, state)
                if not matches:
                    raise ValueError(f"{path}: missing primary artwork for {label}")
                if label in WORDS:
                    font = re.search(r'(?m)^font medium "([^"]+)"', source)[1]
                    replacement = medium_word(matches[0][0], label, path.with_name(font))
                else:
                    ref_key, ref_block, ref_box = copied[label]
                    dx, dy = (b - a for a, b in zip(ref_box.center, boxes[key].center))
                    replacement = "".join(move_primary(m[0], dx, dy, ref_key, key)
                                          for m in primary(ref_block, ref_key, state))
                for i, match in reversed(list(enumerate(matches))):
                    block = block[:match.start()] + (replacement if i == 0 else "") + block[match.end():]
        block = place_side_letters(block, key, boxes[key], path.name.startswith("real21s-"))
        updated += source[cursor:start], block
        cursor = end
    updated.append(source[cursor:])
    return "".join(updated)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--check", action="store_true", help="fail if a face would change")
    args = parser.parse_args()
    if args.directory.resolve() == layout.SKINS:
        args.directory = layout.view() if args.check else layout.stage()
    print(f"PASS shared Pioneer legends on {unify(args.directory, args.check)} faces")


def unify(directory, check=False):
    count = 0
    for landscape in ("", "-landscape"):
        copied = references(directory, landscape)
        for path in sorted(directory.rglob(f"*-adaptive{landscape}.face")):
            if not FACE.fullmatch(path.name) or path.stem.endswith("-landscape") != bool(landscape):
                continue
            source = path.read_text()
            result = apply(path, source, copied)
            if check and result != source:
                raise SystemExit(f"{path}: legends differ from the shared Pioneer legends")
            if result != source:
                path.write_text(result)
            count += 1
    return count


if __name__ == "__main__":
    main()
    layout.finish()
