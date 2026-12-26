#!/usr/bin/env python3
"""Apply the shared Adaptive Pioneer key layout to existing face artwork."""

import argparse
from dataclasses import dataclass
from pathlib import Path

import layout
import re

MODELS = frozenset("10b 14b 17b 17bii 20s 21s 22s 27s 32s 32sii 42s".split())
FACE = re.compile(r"real(" + "|".join(sorted(MODELS, key=len, reverse=True)) +
                  r")(?:-(?:new|recessed|50th))?-adaptive(?:-landscape)?\.face")
BUTTON = re.compile(r"^# Button (\d+):")
ROWS = (range(11, 17), range(21, 27), range(31, 36),
        range(41, 46), range(51, 56), range(61, 66), range(71, 76))
SMALL_LEFT = (108, 309, 510, 711, 912, 1113)
WIDE_LEFT = (339, 583, 827, 1071)
VERTICES = {"M": 1, "L": 1, "Q": 2, "C": 3}


@dataclass(frozen=True)
class Box:
    x: int
    y: int
    w: int
    h: int

    @property
    def center(self):
        return self.x + self.w / 2, self.y + self.h / 2


def keyboard(landscape):
    """Design-space rectangles, with the landscape rows split around the LCD."""
    keys = {}
    for row, codes in enumerate(ROWS):
        y = 1046 + 198 * row
        dx, dy = ((0, -282) if row < 3 else (1228, -1074)) if landscape else (0, 0)
        for column, code in enumerate(codes):
            if code == 31:
                x, width = SMALL_LEFT[0], SMALL_LEFT[1] + 132 - SMALL_LEFT[0]
            elif row < 3 or column == 0:
                x, width = SMALL_LEFT[column + (row == 2)], 132
            else:
                x, width = WIDE_LEFT[column - 1], 174
            keys[code] = Box(x + dx, y + dy, width, 96)
    return keys


def read_rectangles(source):
    return {int(code): Box(*map(int, fields))
            for code, *fields in re.findall(r"(?m)^key (\d+) (\d+) (\d+) (\d+) (\d+)", source)}


def number(value):
    return f"{value:.6f}".rstrip("0").rstrip(".") if value else "0"


def move(pair, dx, dy):
    return [number(float(pair[0]) + dx), number(float(pair[1]) + dy)]


def move_art(words, start, dx, dy):
    """Translate the entire label, including its uniform and stretch anchors."""
    command = words[start]
    pairs = []
    if command in ("rect", "text", "stretch-anchor") and words[start + 1] != "none":
        pairs.append(start + 1)
    if command in ("path", "path+"):
        for i, word in enumerate(words):
            pairs.extend(range(i + 1, i + 1 + 2 * VERTICES.get(word, 0), 2))
    if "uniform" in words:
        pairs.append(words.index("uniform") + 1)
    for i in pairs:
        words[i:i + 2] = move(words[i:i + 2], dx, dy)


def resize_cap(words, start, old, new):
    """Keep the bezel insets and edge-highlight widths as the cap grows."""
    i = start + 1
    x, y, width, height = map(float, words[i:i + 4])

    def edge(p, origin, size, shift, grow):
        return p + shift + (grow if p >= origin + size / 2 else 0)

    dx, dy, dw, dh = new.x - old.x, new.y - old.y, new.w - old.w, new.h - old.h
    for j, p, length, origin, size, shift, grow in (
            (i, x, width, old.x, old.w, dx, dw),
            (i + 1, y, height, old.y, old.h, dy, dh)):
        if length > size / 2:
            words[j], words[j + 2] = number(p + shift), number(length + grow)
        else:
            words[j] = number(edge(p, origin, size, shift, grow))


def move_bracket(words, original, target):
    """The 14B's ruled groups are drawn after their individual legends."""
    x, y, width = map(float, words[1:4])
    middle = x + width / 2
    bank = (key for key, box in original.items()
            if key in target and (box.center[0] > 1300) == (middle > 1300))
    nearest = min(bank, key=lambda key: abs(original[key].center[1] - y))
    row = [key for key in original if key in target and key // 10 == nearest // 10]
    rows = [original[key] for key in row]
    on_key_row = min(box.y for box in rows) <= y <= max(box.y + box.h for box in rows)

    def endpoint(position):
        pairs = []
        for key in row:
            old, new = original[key], target[key]
            if on_key_row:
                pairs.extend(((old.x, new.x), (old.x + old.w, new.x + new.w)))
            else:
                pairs.append((old.center[0], new.center[0]))
        before, after = min(pairs, key=lambda pair: abs(pair[0] - position))
        return position + after - before

    left, right = endpoint(x), endpoint(x + width)
    y += target[nearest].center[1] - original[nearest].center[1]
    words[1:4] = [number(left), number(y), number(right - left)]


def normalize(source, landscape):
    old = read_rectangles(source)
    target = keyboard(landscape)
    assert target.keys() <= old.keys()
    if all(old[key] == box for key, box in target.items()):
        return source
    lines = []
    key = None
    in_art = False
    for line in source.splitlines():
        match = BUTTON.match(line)
        if match:
            key, in_art = int(match[1]), False
        if line.startswith(("compact ", "# artwork slogan", "# artwork medallion")):
            key = None
        if key is None or not line or line.startswith("#") or line.startswith("compact-"):
            lines.append(line)
            continue
        words = re.findall(r'"[^"]*"|\S+', line)
        start = 4 if words[0] == "when" else 0
        command = words[start]
        if command == "key" and int(words[1]) < 10:
            lines.append(line)
            continue
        if command == "rect" and not in_art and words[-5:] == ["2.6", "radius", "1", "fill", "orange"]:
            move_bracket(words, old, target)
        else:
            owner = 71 if command == "text" and words[-1] == '"ON"' and not in_art and not start else key
            before, after = old[owner], target[owner]
            if command == "key":
                words[2:6] = map(str, (after.x, after.y, after.w, after.h))
                if words[6:7] == ["cover"]:
                    cover = list(map(int, words[7:11]))
                    for i, change in enumerate((after.x-before.x, after.y-before.y, after.w-before.w, after.h-before.h)):
                        cover[i] += change
                    words[7:11] = map(str, cover)
            elif command == "rect" and not in_art:
                resize_cap(words, start, before, after)
            elif command in ("rect", "text", "path", "path+", "stretch-anchor"):
                dx, dy = (b - a for a, b in zip(before.center, after.center))
                move_art(words, start, dx, dy)
                if command == "stretch-anchor":
                    in_art = words[1] != "none"
            else:
                raise ValueError(line)
        lines.append(" ".join(words))
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.directory.resolve() == layout.SKINS:
        args.directory = layout.view() if args.check else layout.stage()
    models = set()
    count = 0
    for path in sorted(args.directory.rglob("*.face")):
        match = FACE.fullmatch(path.name)
        if not match:
            continue
        landscape = path.stem.endswith("-landscape")
        source = path.read_text()
        actual = read_rectangles(source)
        lcd = {key: box for key, box in actual.items() if key < 10}
        result = normalize(source, landscape)
        if args.check and result != source:
            raise SystemExit(f"{path}: keypad differs from the shared layout")
        if result != source:
            path.write_text(result)
        expected = keyboard(landscape)
        if read_rectangles(result) != expected | lcd:
            raise SystemExit(f"{path}: physical or LCD hit areas differ from the expected geometry")
        models.add(match[1])
        count += 1
    if models != MODELS:
        raise SystemExit(f"Missing Pioneer models: {', '.join(sorted(MODELS - models))}")
    print(f"PASS shared Pioneer geometry on {count} faces across {len(models)} models")


if __name__ == "__main__":
    main()
    layout.finish()
