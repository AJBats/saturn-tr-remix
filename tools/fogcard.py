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

usage: python tools/fogcard.py <DATA dir> <out.h>     (FOGCARD=snow: the snow page; FOGCARD=ps1: the same
textures under the PlayStation's multiply, a light level a quad, above their own curves)
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import trsat  # noqa: E402
from pack_level import TextureTable  # noqa: E402
from texart import texels_of, to_rgb, LUM  # noqa: E402
import planepack  # noqa: E402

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
    """Its brightest channel, and each quad corner's darkness as whole gouraud steps."""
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
    return top, corners


def tables_for(corners):
    """Each quad's table depth k: the table it follows while gouraud's 16 steps reach its far
    corner, else its lightest corner's."""
    ks, k = [], 0
    for q in range(QUADS):
        left, right = corners[q], corners[q + 1]
        if right - k > GOURAUD_STEPS:
            k = left
        if right - k > GOURAUD_STEPS:
            raise ValueError(f"a quad spans {right - left} steps: more than gouraud's {GOURAUD_STEPS}")
        ks.append(k)
    return ks


# FOGCARD=snow: the Caves snow, snow meeting rock, and rock, each corner a light level 16 .. 0
# (QUADS + 1 of them), on top as the build shades each texture (its own curve,
# planepack.rebase_adds), below by one curve for every texture (one_curve)
SNOW = [
    ("LEVEL1", 14, "SNOW "),    # plain snow
    ("LEVEL1", 4, "S+R 4"),     # rock with a jagged snow edge
    ("LEVEL1", 21, "S+R21"),    # snow over rock on a diagonal
    ("LEVEL1", 18, "ROCK "),    # rock
]


def one_curve(light):
    """Today's step a level down to light 8, then the 23 steps left spread over lights 8 .. 0."""
    if light >= 8:
        return 16 - light
    return round(8 + (8 - light) * 23 / 8)


def strip(corners, multiply=False, explicit=False):
    if multiply or explicit:
        return f'{{{2 if explicit else 1}, {{0}}, {{0}}, {{0}}}}'
    ks = tables_for(corners)
    depths = sorted(set(ks))
    assert len(depths) <= TABLES, depths
    table = [depths.index(k) for k in ks]
    depths += [depths[-1]] * (TABLES - len(depths))
    return f'{{0, {{{", ".join(map(str, corners))}}}, {{{", ".join(map(str, table))}}}, {{{", ".join(map(str, depths))}}}}}'


def rgb5(c):
    return [(c >> s) & 31 for s in (0, 5, 10)]


def pack5(v):
    return 0x8000 | (v[2] << 10) | (v[1] << 5) | v[0]


def own_curve(colors, texels):
    """The build's per-texture darkness at light 0 .. 16 (planepack.rebase_adds)."""
    adds = planepack.rebase_adds(colors, texels.tolist())
    return [-adds[light] for light in range(17)]


def explicit_strip(colors, counts, entry_curve, own, multiply):
    """Each quad q on a table made for its left edge's light 16 - q, gouraud taking its right edge
    on by the texture's own curve, as a face would draw; the colours' seams at each quad's right
    edge against the next quad's left, in steps (the worst channel), texel-weighted: mean, max."""
    tables, deltas = [], []
    for q in range(QUADS):
        light = 16 - q
        if multiply:
            tables.append([[round(v * light / 16) for v in rgb5(c)] for c in colors])
        else:
            tables.append([[max(v - entry_curve[i][light], 0) for v in rgb5(c)] for i, c in enumerate(colors)])
        deltas.append(own[light - 1] - own[light])
    seams = []
    for q in range(QUADS - 1):
        total = worst = 0
        for i in range(16):
            if not counts[i]:
                continue
            left = [max(v - deltas[q], 0) for v in tables[q][i]]
            step = max(abs(a - b) for a, b in zip(left, tables[q + 1][i]))
            total += step * counts[i]
            worst = max(worst, step)
        seams.append((round(total / sum(counts), 2), worst))
    return [[pack5(v) for v in t] for t in tables], deltas, seams


def rebases(tables, counts):
    """The quads whose table no darkening of the table last switched to reaches within
    gouraud's 16 steps (every used colour the same steps down): where a face must switch."""
    marks, base = 0, 0
    for q in range(1, len(tables)):
        reached = False
        for s in range(GOURAUD_STEPS + 1):
            if all(counts[i] == 0 or [max(v - s, 0) for v in rgb5(tables[base][i])] == rgb5(tables[q][i])
                   for i in range(16)):
                reached = True
                break
        if not reached:
            marks |= 1 << q
            base = q
    return marks


def main():
    data_dir, out_path = sys.argv[1], sys.argv[2]
    lines = ["// tools/fogcard.py: room textures for the fog test card", "",
             "static const FogTexture gTextures[] = {"]
    levels = {}
    card = os.environ.get("FOGCARD", "")
    snow = card in ("snow", "ps1", "seams", "groups", "palettes")
    explicit = []
    ticks = []
    kept_k = {}
    if snow:
        lines.insert(1, '#define TOP_LINE "top: own curve  bottom: one curve"' if card == "snow" else
                     '#define TOP_LINE "top: PS1 multiply  bottom: own curve"' if card == "ps1" else
                     '#define TOP_LINE "top: palette mix  bottom: multiply"' if card == "seams" else
                     '#define TOP_LINE "light 16 -> 0, a level a quad"\n'
                     '#define GROUP_ROWS 4\n'
                     '#define GROUP_A "AS BUILT: OWN CURVE, ONE REBASE"\n'
                     '#define GROUP_B "PALETTES:  OWN         REBASED"' if card == "palettes" else
                     '#define TOP_LINE "light 16 -> 0, a level a quad"\n'
                     '#define GROUP_ROWS 4\n'
                     '#define GROUP_A "PALETTE MIX (gouraud between tables)"\n'
                     '#define GROUP_B "PS1 MULTIPLY (flat, a level a quad)"')
    mats = {}
    if card in ("seams", "groups"):
        # each material's own curve: the snow's and the rock's, for the colours nearest them
        for level, tex, label in SNOW:
            if tex in (14, 18):
                if level not in levels:
                    lv = trsat.load(data_dir, level)
                    levels[level] = (lv, TextureTable(lv))
                pix, cols = levels[level][1].sources[tex][:2]
                mats[tex] = (cols, own_curve(cols, texels_of(pix, 64, 64)))
    rows = SNOW if snow else TEXTURES
    if card in ("groups", "palettes"):
        group = [("LEVEL1", 14, "SNOW "), ("LEVEL1", 4, "S+R 4"), ("LEVEL1", 21, "S+R21"), ("LEVEL1", 18, "ROCK ")]
        rows = group + group
    for row, (level, tex, label) in enumerate(rows):
        if level not in levels:
            lvl = trsat.load(data_dir, level)
            levels[level] = (lvl, TextureTable(lvl))
        lvl, table = levels[level]
        pixels, colors = table.sources[tex][:2]
        t = lvl.room_textures[tex]
        w, h = t["w"] * 2, t["h"] * 2      # full res: the table's size is a quadrant's
        assert w == 64 and len(pixels) == w * h // 2, (level, tex, w, h, len(pixels))
        texels = texels_of(pixels, w, h)
        top, corners = even_fade(texels, colors)
        if snow:
            adds = planepack.rebase_adds(colors, texels.tolist())
            upper = [-adds[16 - i] for i in range(QUADS + 1)]
            lower = [one_curve(16 - i) for i in range(QUADS + 1)]
        else:
            upper = [i * 16 // QUADS for i in range(QUADS + 1)]     # today: gouraud alone
            lower = corners
        print(f"{label}: brightest {top:2}, top {upper}, bottom {lower}")
        if card in ("seams", "groups"):
            texels = texels_of(pixels, w, h)
            counts = [int((texels == i).sum()) for i in range(16)]
            own = own_curve(colors, texels)

            def nearest(c):
                best = None
                for cols, curve in mats.values():
                    for m in cols:
                        dist = sum((a - b) ** 2 for a, b in zip(rgb5(c), rgb5(m)))
                        if best is None or dist < best[0]:
                            best = (dist, curve)
                return best[1]
            entry_curve = [nearest(c) for c in colors]
            mix = explicit_strip(colors, counts, entry_curve, own, False)
            mul = explicit_strip(colors, counts, entry_curve, own, True)
            explicit.append((mix, mul))
            ticks.append(rebases(mix[0], counts) if not (card == "groups" and row >= len(rows) // 2) else 0)
            print(f"{label} rebases at quads {[q for q in range(QUADS) if ticks[-1] >> q & 1]}")
            print(f"{label} palette mix seams (mean, max steps) {mix[2]}")
            print(f"{label} multiply    seams (mean, max steps) {mul[2]}")
            if card == "groups" and row >= len(rows) // 2:
                lines.append(f'    {{"{label}", {h}, {top}, {{{strip(None, True)}, {strip(None, True)}}},')
            else:
                lines.append(f'    {{"{label}", {h}, {top}, {{{strip(None, explicit=True)}, {strip(None, explicit=True)}}},')
        elif card == "palettes":
            if row < len(rows) // 2:
                ks = tables_for(upper)
                first = next((q for q in range(QUADS) if ks[q]), None)
                ticks.append(0 if first is None else 1 << first)
                rebase_k = ks[-1]
                print(f"{label} own curve {upper}: rebase at light {None if first is None else 16 - first}, table k {rebase_k}")
                kept_k[tex] = rebase_k
                lines.append(f'    {{"{label}", {h}, {top}, {{{strip(upper)}, {strip(upper)}}},')
            else:
                ticks.append(0)
                k = kept_k[tex]
                pal = '{3, {0}, {0}, {' + str(k) + ', 0, 0, 0}}'
                lines.append(f'    {{"{label}", {h}, {top}, ' + '{' + pal + ', {3, {0}, {0}, {0}}},')
        elif card == "ps1":
            lines.append(f'    {{"{label}", {h}, {top}, {{{strip(None, True)}, {strip(upper)}}},')
        else:
            lines.append(f'    {{"{label}", {h}, {top}, {{{strip(upper)}, {strip(lower)}}},')
        lines.append(f'        {{{", ".join(f"0x{c | 0x8000:04X}" for c in colors)}}},')
        lines.append(f'        {{{", ".join(f"0x{b:02X}" for b in pixels)}}}}},')
    lines += ["};", ""]
    count = len(rows)
    lines.append(f"static const uint16_t gExplicit[{count}][2][{QUADS}][16] = {{")
    for k in range(count):
        if k < len(explicit):
            lines.append("    {" + ", ".join("{" + ", ".join("{" + ", ".join(f"0x{c:04X}" for c in t) + "}"
                                                             for t in st[0]) + "}" for st in explicit[k]) + "},")
        else:
            lines.append("    {},")
    lines.append("};")
    lines.append(f"static const uint16_t gTicks[{count}] = {{{', '.join(str(t) for t in ticks) or '0'}}};")
    lines.append(f"static const uint8_t gDelta[{count}][2][{QUADS}] = {{")
    for k in range(count):
        if k < len(explicit):
            lines.append("    {" + ", ".join("{" + ", ".join(map(str, st[1])) + "}" for st in explicit[k]) + "},")
        else:
            lines.append("    {},")
    lines += ["};", ""]
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    with open(out_path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines))
    print(f"{out_path}: {len(rows)} rows")


if __name__ == "__main__":
    main()
