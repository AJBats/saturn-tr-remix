"""The hue rows test card's data (fogcard/huecard.cpp, make huecard): room textures as the Remix set
draws them, a page a texture, each in four strips of 16 quads, light 16 (left) to 0 (right) a
level a quad:

    PS1         the PlayStation's multiply with its dither, worked out here pixel by pixel and
                drawn as a 16-bit picture
    TODAY       the game's room shading: a table darkened k steps, gouraud adding the rest, by the
                texture's curve (planepack.rebase_adds, the Caves' hand curve)
    HUE 5-BIT   hue rows (tools/huerows.py), CRAM at 5 bits a channel
    HUE 8-BIT   the same rows, CRAM at 8 bits a channel

and two floor pages, a floor texture of a level with VDP2 floors as the plane draws it, a flat light
a 16-texel tile (a quad), the light in steps: today's (the additive palettes of planepack), and
the steps the floors would drop to for the hue rows' CRAM, by the PlayStation's multiply at 5 and
at 8 bits.

The card runs CRAM in its 1024-colour mode (8 bits a channel) throughout: a 5-bit strip's entries
have their low 3 bits 0, which is what the 2048-colour mode shows. Each quad is a face: its table
made for its left edge's light (each colour the entry nearest it), gouraud's red taking the right
edge on by the light's change alone (huerows.steps), as a game would.

usage: python tools/huecard.py <DATA dir> <PSXDATA dir> <out.h>
"""
import math
import os
import sys

os.environ["PS1_LIGHTING"] = "1"
os.environ["PS1_PALETTE"] = "1"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402

import huerows  # noqa: E402
import planepack  # noqa: E402
from texart import texels_of, to_rgb  # noqa: E402

QUADS = 16
QUAD_W = 16
QUAD_H = 36
STRIP_X = 96            # fogcard/huecard.cpp's layout, which takes these
STRIP_Y = 40
STRIP_STEP = 44
STRIPS = 4
HUES = 24
BASE = planepack.PS1_BASE
GREY16 = 0x8000 | 16 << 10 | 16 << 5 | 16
NEUTRAL = 16 << 10 | 16 << 5 | 16

ROOMS = [
    ("LEVEL1", 14, "CAVES SNOW"),
    ("LEVEL1", 18, "CAVES ROCK"),
    ("LEVEL1", 21, "CAVES SNOW OVER ROCK"),
    ("LEVEL8A", 66, "KHAMOON PANTHER PIT WALL"),
    ("LEVEL8A", 13, "KHAMOON SANDSTONE BLOCKS"),
    ("LEVEL7A", 44, "CISTERN WALL"),
    ("LEVEL3A", 3, "LOST VALLEY ROCK"),
    ("LEVEL10B", 7, "ATLANTIS FLESH WALL"),
]
# a floor texture of a level with VDP2 floors: light steps today, for the 5-bit rows, for the 8-bit
FLOORS = [
    ("LEVEL7A", 15, "CISTERN FLOOR", (1, 2, 4)),
    ("LEVEL3A", 51, "LOST VALLEY FLOOR", (2, 3, 8)),
]
PS1_DITHER = planepack.PS1_DITHER


def rgb5(c):
    return [(c >> s) & 31 for s in (0, 5, 10)]


def pack5(v):
    return 0x8000 | int(v[2]) << 10 | int(v[1]) << 5 | int(v[0])


def ps1_strip(colors, texels, band, y0):
    """The PlayStation's picture of the strip: each pixel its texel x the light there (gouraud
    across the quad) / BASE, dithered by screen position, 5 bits a channel (planepack.ps1_channel's
    model, a pixel at a time). 16 quads, each QUAD_H rows of QUAD_W."""
    rgb = [rgb5(c) for c in colors]
    quads = []
    for q in range(QUADS):
        out = []
        for y in range(QUAD_H):
            for x in range(QUAD_W):
                v = rgb[texels[band + y][(q & 3) * QUAD_W + x]]
                light = (16 - q) - (x + 0.5) / QUAD_W
                d = PS1_DITHER[((y0 + y) & 3) * 4 + ((STRIP_X + q * QUAD_W + x) & 3)]
                out.append(pack5([min(31, max(int(c * 8 * light // BASE) + d, 0) >> 3) for c in v]))
        quads.append(out)
    return quads


def tables_for(corners):
    """Each quad's table depth: the table it follows while gouraud's 16 steps reach its far corner,
    else its lighter corner's (tools/fogcard.py's)."""
    ks, k = [], 0
    for q in range(QUADS):
        left, right = corners[q], corners[q + 1]
        if right - k > 16:
            k = left
        assert right - k <= 16, (corners, q)
        ks.append(k)
    return ks


def today_quads(colors, texels, level):
    """The game's room shading: (table, left gouraud, right gouraud) a quad."""
    adds = planepack.rebase_adds(list(colors), texels.tolist(), planepack.level_curve(level))
    corners = [-adds[16 - i] for i in range(QUADS + 1)]
    ks = tables_for(corners)
    out = []
    for q in range(QUADS):
        k = ks[q]
        table = [pack5([max(v - k, 0) for v in rgb5(c)]) for c in colors]

        def g(add):
            a = max(0, min(31, 16 + add))
            return 0x8000 | a << 10 | a << 5 | a
        out.append((table, g(k - corners[q]), g(k - corners[q + 1])))
    return out, corners


def hue_quads(colors, counts, hues, rows, local):
    """Hue rows: each quad's table (palette numbers on the texture's rows, local[row] in CRAM) for
    its left light, gouraud's red the light's change to its right edge; the seams at each quad's
    right edge against the next quad's left, in entries (texel-weighted mean, worst, colours that
    pop back from black)."""
    quads, seams, entries = [], [], []
    for q in range(QUADS):
        l0, l1 = 16 - q, 15 - q
        e = [huerows.nearest_entry(hues[rows[i]], np.array(rgb5(c), float) * l0 / BASE)
             for i, c in enumerate(colors)]
        red = int(max(0, min(31, 16 + round(huerows.steps(l1 / l0)))))
        entries.append((e, red - 16))
        quads.append(([local[rows[i]] << 5 | e[i] for i in range(16)], NEUTRAL, NEUTRAL & ~31 | red))
    for q in range(QUADS - 1):
        e, delta = entries[q]
        nxt = entries[q + 1][0]
        diffs = [abs(max(0, min(31, e[i] + delta)) - nxt[i]) for i in range(16) if counts[i]]
        w = [counts[i] for i in range(16) if counts[i]]
        # a colour gouraud takes to black that the next quad's table lights again: a pop
        pops = sum(1 for i in range(16) if counts[i] and e[i] + delta <= 0 < nxt[i])
        seams.append((round(float(np.average(diffs, weights=w)), 2), max(diffs), pops))
    return quads, seams


def floor_quads(colors, texels, level, step, how):
    """A floor strip: a quad a tile, flat at its middle's light rounded to 'step' levels; 'add':
    today's palettes (planepack's add at that light); 'mul5': multiply at 5 bits; 'mul8': multiply
    at 8 bits into CRAM (returns the entries too)."""
    adds = planepack.rebase_adds(list(colors), texels.tolist(), planepack.level_curve(level))
    quads, cram = [], []
    for q in range(QUADS):
        light = int((15.5 - q) / step + 0.5) * step
        if how == "add":
            k = round(planepack.add_at(adds, light))
            quads.append(([pack5([max(0, min(31, v + k)) for v in rgb5(c)]) for c in colors], GREY16, GREY16))
        elif how == "mul5":
            quads.append(([pack5([min(31, round(v * light / BASE)) for v in rgb5(c)]) for c in colors], GREY16, GREY16))
        else:
            for c in colors:
                r, g, b = (min(248, round(v * light / BASE * 8)) for v in rgb5(c))
                cram.append(b << 16 | g << 8 | r)
            quads.append(([q * 16 + i for i in range(16)], NEUTRAL, NEUTRAL))
    return quads, cram


def c_words(words, fmt="0x{:04X}"):
    return "{" + ", ".join(fmt.format(w) for w in words) + "}"


def main():
    data_dir, psx_dir, out_path = sys.argv[1:4]
    loaded, hue_sets = {}, {}

    def level(name):
        if name not in loaded:
            loaded[name] = huerows.load_game_art(data_dir, psx_dir, name)
            hue_sets[name] = huerows.level_hues(*loaded[name], count=HUES)
            print(f"{name}: {HUES} hue rows fitted to its rooms and objects")
        return loaded[name]

    pages = []      # (name, legend, strip names, strips, cram, bitmap, texture)
    textures = []
    for entry in ROOMS + FLOORS:
        name, tex, title = entry[:3]
        lvl, table = level(name)
        pixels, colors = table.sources[tex][:2]
        t = lvl.room_textures[tex]
        w, h = t["w"] * 2, t["h"] * 2
        assert w == 64 and h == 64 and len(pixels) == w * h // 2, (name, tex, w, h)
        texels = texels_of(pixels, w, h)
        counts = np.bincount(texels.ravel(), minlength=16).tolist()
        band = (h - QUAD_H) // 2
        textures.append(pixels)
        ti = len(textures) - 1
        bitmap = ps1_strip(colors, texels, band, STRIP_Y)
        strips = [("bitmap", None)]
        cram = []
        floor = next((f for f in FLOORS if f[:2] == (name, tex)), None)
        if floor is None:
            today, corners = today_quads(colors, texels, name)
            hues = hue_sets[name]
            rows, _ = huerows.place(to_rgb(colors), hues)
            used = sorted(set(rows.tolist()))
            local5 = {r: i for i, r in enumerate(used)}
            local8 = {r: len(used) + i for i, r in enumerate(used)}
            for r in used:
                cram += huerows.cram8(hues[r], five=True)
            for r in used:
                cram += huerows.cram8(hues[r])
            q5, seams = hue_quads(colors, counts, hues, rows, local5)
            q8, _ = hue_quads(colors, counts, hues, rows, local8)
            strips += [("lut", today), ("lut", q5), ("lut", q8)]
            names = ["PS1", "TODAY", "HUE 5-BIT", "HUE 8-BIT"]
            legend = f"HUE ROWS: {HUES} A LEVEL, {(huerows.STEP - 1) * 100:.1f}% AN ENTRY"
            placed = huerows.entries_of(hues)[rows, huerows.place(to_rgb(colors), hues)[1]]
            err = np.abs(to_rgb(colors) - placed).max(1)
            print(f"{title}: today's darkness at light 16..0 {corners}; rows {used}; "
                  f"colour error at the neutral light mean {np.average(err, weights=np.array(counts) + 1e-9):.2f} "
                  f"max {err[np.array(counts) > 0].max():.2f} of 31")
            print(f"  hue seams at quad edges 1..15 (entries: mean, worst) {seams}")
        else:
            s0, s1, s2 = floor[3]
            today, _ = floor_quads(colors, texels, name, s0, "add")
            m5, _ = floor_quads(colors, texels, name, s1, "mul5")
            m8, cram = floor_quads(colors, texels, name, s2, "mul8")
            strips += [("lut", today), ("lut", m5), ("lut", m8)]
            names = [f"PS1", f"NOW STEP {s0}", f"5-BIT ST {s1}", f"8-BIT ST {s2}"]
            legend = "FLOOR: A TILE A LIGHT, IN STEPS OF n"
            print(f"{title}: floor steps today {s0}, for 5-bit rows {s1}, for 8-bit rows {s2}")
        assert len(cram) <= 1024, (title, len(cram))
        pages.append((f"{title} ({name} {tex})", legend, names, strips, cram, bitmap, ti))

    lines = ["// tools/huecard.py: the hue rows test card's data (fogcard/huecard.cpp)",
             f"#define PAGES {len(pages)}", f"#define TEXTURES {len(textures)}", f"#define QUADS {QUADS}",
             f"#define QUAD_W {QUAD_W}", f"#define QUAD_H {QUAD_H}", f"#define STRIP_X {STRIP_X}",
             f"#define STRIP_Y {STRIP_Y}", f"#define STRIP_STEP {STRIP_STEP}", f"#define STRIPS {STRIPS}",
             f"#define BAND {(64 - QUAD_H) // 2}", "",
             "static const char* const gPageNames[PAGES] = {" + ", ".join(f'"{p[0]}"' for p in pages) + "};",
             "static const char* const gLegends[PAGES] = {" + ", ".join(f'"{p[1]}"' for p in pages) + "};",
             "static const char* const gStripNames[PAGES][STRIPS] = {" +
             ", ".join("{" + ", ".join(f'"{n}"' for n in p[2]) + "}" for p in pages) + "};",
             "static const uint8_t gPageTexture[PAGES] = {" + ", ".join(str(p[6]) for p in pages) + "};",
             "", "static const uint8_t gTexels[TEXTURES][64 * 64 / 2] = {"]
    for px in textures:
        lines.append("    {" + ", ".join(f"0x{b:02X}" for b in px) + "},")
    lines += ["};", "", "// a strip's kind: 0 a picture (gBitmaps), 1 quads on lookup tables with gouraud",
              "static const uint8_t gKinds[PAGES][STRIPS] = {" +
              ", ".join("{" + ", ".join("0" if k == "bitmap" else "1" for k, _ in p[3]) + "}" for p in pages) + "};",
              "static const HueQuad gQuads[PAGES][STRIPS][QUADS] = {"]
    for p in pages:
        lines.append("    {")
        for kind, quads in p[3]:
            if quads is None:
                lines.append("        {},")
                continue
            lines.append("        {" + ", ".join("{" + c_words(tbl) + f", 0x{gl:04X}, 0x{gr:04X}}}"
                                                 for tbl, gl, gr in quads) + "},")
        lines.append("    },")
    lines += ["};", "", "static const uint16_t gBitmaps[PAGES][QUADS][QUAD_H * QUAD_W] = {"]
    for p in pages:
        lines.append("    {" + ", ".join(c_words(q) for q in p[5]) + "},")
    lines += ["};", ""]
    starts, flat = [0], []
    for p in pages:
        flat += p[4]
        starts.append(len(flat))
    lines.append("static const uint16_t gCramStart[PAGES + 1] = {" + ", ".join(map(str, starts)) + "};")
    lines.append(f"static const uint32_t gCram[{max(len(flat), 1)}] = " + c_words(flat or [0], "0x{:06X}") + ";")
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    with open(out_path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")
    print(f"{out_path}: {len(pages)} pages")


if __name__ == "__main__":
    main()
