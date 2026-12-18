"""Shared, measured HP 48G series nameplate geometry.

Apply to a directory containing the six Adaptive faces. Coordinates are in
the supplied close-up's pixels, placed at the original graph size and anchor.
"""

import argparse
import json
from math import hypot
from pathlib import Path
import re

SCALE = 0.272
ORIGIN = (810.94, 63.76)
ANCHOR = (880.5, 105)
STRETCH = (992, 105)
REFERENCE_COLORS = ("#70e8f0", "#e0dbd9", "#ffffff")
INKS = {
    "g": ("#8ee6f0", "#cdd1d6", "#fffdfb"),
    "gp": ("#87dae9", "#c8c8ce", "#fffdfb"),
    "gx": ("#8ee6f0", "#e0dbd9", "#fffdfb"),
}

CURVE = (
    ((45.5, 247), (55, 206), (55, 167), (90, 167)),
    ((90, 167), (125, 167), (144, 207), (164, 237)),
    ((164, 237), (184, 267), (209, 271), (238, 271)),
    ((238, 271), (288, 271), (338, 221), (382, 159.5)),
)
STROKE = 11


def rectangle(x0, y0, x1, y1):
    return polygon(((x0, y0), (x1, y0), (x1, y1), (x0, y1)))


def polygon(points):
    return [["M", *points[0]], *[["L", *point] for point in points[1:]], ["L", *points[0]]]


def curve_outline():
    """Offset a drawn Bézier centerline, closing each end square to its tangent."""
    sides = ([], [])
    for segment in CURVE:
        p, q, r, s = segment
        for index in range(25):
            t, u = index / 24, 1 - index / 24
            x, y = (u**3*a + 3*u*u*t*b + 3*u*t*t*c + t**3*d for a,b,c,d in zip(p,q,r,s))
            dx, dy = (u*u*(b-a) + 2*u*t*(c-b) + t*t*(d-c) for a,b,c,d in zip(p,q,r,s))
            factor = STROKE / (2*hypot(dx,dy))
            for sign, side in zip((1,-1),sides):
                side.append((x-sign*dy*factor,y+sign*dx*factor))
    return polygon(sides[0] + sides[1][::-1])


def graph_art(colors):
    cyan, panel, white = colors
    return (
        (cyan, rectangle(142,20,480,53)),
        (cyan, polygon(((142,61), (480,61), (480,225), (416,225), (416,113), (400,113), (400,83), (142,83)))),
        (panel, rectangle(71,113,393,299)),
        (white, rectangle(177,113,190,299)),
        (white, rectangle(71,204,393,217)),
        (white, curve_outline()),
    )


def ram_art():
    """Cleaned silhouette of the original 32K RAM printing."""
    points = json.loads(Path(__file__).with_name("48g-32k-outline.json").read_text())
    out = []
    for command, *xy in points:
        if command == "M":
            start = xy
        if command == "Z":
            command, xy = "L", start
        out.append([command, *xy])
    return out


def map_coords(commands, dx):
    for op, *coords in commands:
        yield op, tuple((ORIGIN[i%2] + (dx if i%2==0 else 0) + v*SCALE) for i,v in enumerate(coords))


def face_path(color, commands, dx):
    lines = [f"path {color} uniform {ANCHOR[0]+dx:g} {ANCHOR[1]:g}"]
    for command, xy in map_coords(commands, dx):
        tokens = [command, *(f"{v:.2f}" for v in xy)]
        if len(lines[-1].split()) + len(tokens) > 60:
            lines.append("path+")
        lines[-1] += " " + " ".join(tokens)
    return "\n".join(lines)


def artwork(role, inks, dx):
    parts = [f"# artwork {role}", f"stretch-anchor {STRETCH[0]+dx} {STRETCH[1]}"]
    parts.extend(face_path(ink, path, dx) for ink, path in inks)
    return "\n".join([*parts, "stretch-anchor none", ""])


def replace_block(face, role, next_line, replacement):
    result, count = re.subn(rf"(?m)^# artwork {role}[^\n]*\n[\s\S]*?(?=^{next_line})",
                            lambda _: replacement, face, count=1)
    if count != 1:
        raise ValueError(f"Missing artwork block {role}")
    return result


def update_faces(directory):
    for orientation, dx in (("",0),("-landscape",954)):
        stem = f"-adaptive{orientation}.face"
        gx = (directory / f"real48gx{stem}").read_text()
        logo = re.search(r"(?ms)^# artwork emblem\n.*?(?=^# artwork model)", gx).group()
        for model, colors in INKS.items():
            path = directory / f"real48{model}{stem}"
            face = path.read_text()
            if model == "g":
                face = replace_block(face, "emblem", "# artwork model", logo)
                face = replace_block(face, "description", "# artwork graph",
                                     artwork("description: 32K RAM", [("#c8ccd0",ram_art())], dx))
            graph = artwork("graph",graph_art(colors),dx)
            # The artwork group ends before the next LCD or compact clause.
            face, count = re.subn(r"(?ms)^# artwork graph\n.*?^stretch-anchor none\n",
                                  lambda _: graph, face, count=1)
            if count != 1:
                raise ValueError(f"Missing graph in {path}")
            path.write_text(face)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("faces", type=Path)
    update_faces(parser.parse_args().faces)
