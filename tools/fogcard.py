"""The fog test card's textures (fogcard/card.cpp, make fogcard, OPEN_ISSUES 398):
room textures from several levels, full res, as the game uploads them, with
their 16-colour tables and each one's even fade to black, into a header (game
data inside, so it stays in build/).

The even fade: a texture's mean brightness (luma of its texels' 0..31 channels,
which the TV's gamma already makes close to how bright they look) falls in a
straight line from its own at the fog's start to black at the cut. Fog takes d
steps off every channel, clamped at 0, so the mean falls fast while every texel
is above d and slower as the dark ones reach black; the darkness at each quad's
corner is that curve turned round, d = mean^-1(start * (1 - x)), reaching the
texture's brightest channel at the cut. A quad draws on the colour table already
darkened k steps (k: its lightest corner when the table it would follow can't
reach its other corner within gouraud's 16 steps), gouraud doing the rest.

usage: python tools/fogcard.py <DATA dir> <out.h>
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import trsat  # noqa: E402
from pack_level import TextureTable  # noqa: E402
from texart import texels_of, to_rgb, LUM  # noqa: E402

QUADS = 16          # fogcard/card.cpp's: quads along a strip
TABLES = 4          # ... and darkened colour tables a texture at most
GOURAUD_STEPS = 16  # what gouraud takes off at most

# level, room texture, label (5 characters: the card's left margin)
TEXTURES = [
    ("LEVEL5", 65, "COL65"),    # Colosseum: the grandstand's step faces
    ("LEVEL5", 50, "COL50"),    # ... the steps' tops
    ("LEVEL5", 10, "COL10"),    # ... plain wall round the arena
    ("LEVEL5", 1, "COL01"),     # ... the arena wall's reliefs
    ("LEVEL5", 13, "COL13"),    # ... the arena's sand
    ("LEVEL1", 18, "CAV18"),    # Caves: rock, the level's commonest
    ("LEVEL1", 16, "CAV16"),    # ... ruin wall blocks
    ("LEVEL1", 8, "CAV08"),     # ... icy rock
    ("LEVEL1", 14, "CAV14"),    # ... snow, the brightest
    ("LEVEL2", 17, "VIL17"),    # Vilcabamba: ruin wall blocks
    ("LEVEL2", 11, "VIL11"),    # ... pale stone
    ("LEVEL3B", 46, "QUA46"),   # Qualopec: orange stone
    ("LEVEL3B", 37, "QUA37"),   # ... white rocks
    ("LEVEL8A", 13, "KHA13"),   # Khamoon: sandstone blocks
    ("LEVEL8A", 0, "KHA00"),    # ... pale sand rock
    ("LEVEL8A", 14, "KHA14"),   # ... sand
]


def mean_after(rgb, d):
    """The texels' mean luma with d steps taken off every channel."""
    return float((np.maximum(rgb - d, 0) @ LUM).mean())


def even_fade(texels, colors):
    """Each quad corner's darkness, as whole gouraud steps, and each quad's
    table depth k."""
    rgb = to_rgb(colors)[texels.ravel()]
    top = int(rgb.max())
    start = mean_after(rgb, 0)
    corners = []
    for i in range(QUADS + 1):
        want = start * (1 - i / QUADS)
        lo, hi = 0.0, float(top)        # the mean falls as d grows: bisect
        for _ in range(40):
            mid = (lo + hi) / 2
            if mean_after(rgb, mid) > want:
                lo = mid
            else:
                hi = mid
        corners.append(round(hi))
    corners[-1] = top
    ks, k = [], 0
    for q in range(QUADS):
        left, right = corners[q], corners[q + 1]
        if right - k > GOURAUD_STEPS:
            k = left
        if right - k > GOURAUD_STEPS:
            raise ValueError(f"a quad spans {right - left} steps: more than gouraud's {GOURAUD_STEPS}")
        ks.append(k)
    return top, corners, ks


def main():
    data_dir, out_path = sys.argv[1], sys.argv[2]
    lines = ["// tools/fogcard.py: room textures for the fog test card", "",
             "static const FogTexture gTextures[] = {"]
    levels = {}
    for level, tex, label in TEXTURES:
        if level not in levels:
            lvl = trsat.load(data_dir, level)
            levels[level] = (lvl, TextureTable(lvl))
        lvl, table = levels[level]
        pixels, colors = table.sources[tex][:2]
        t = lvl.room_textures[tex]
        w, h = t["w"] * 2, t["h"] * 2      # full res: the table's size is a quadrant's
        assert w == 64 and len(pixels) == w * h // 2, (level, tex, w, h, len(pixels))
        top, corners, ks = even_fade(texels_of(pixels, w, h), colors)
        depths = sorted(set(ks))
        assert len(depths) <= TABLES, (label, depths)
        print(f"{label}: brightest {top:2}, corners {corners}, tables {depths}")
        depths += [depths[-1]] * (TABLES - len(depths))
        lines.append(f'    {{"{label}", {h}, {top}, {{{", ".join(map(str, corners))}}}, '
                     f'{{{", ".join(str(depths.index(k)) for k in ks)}}}, {{{", ".join(map(str, depths))}}},')
        lines.append(f'        {{{", ".join(f"0x{c | 0x8000:04X}" for c in colors)}}},')
        lines.append(f'        {{{", ".join(f"0x{b:02X}" for b in pixels)}}}}},')
    lines += ["};", ""]
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    with open(out_path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines))
    print(f"{out_path}: {len(TEXTURES)} textures")


if __name__ == "__main__":
    main()
