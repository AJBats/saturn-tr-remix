"""The hue rows test card's data (fogcard/huecard.cpp, make huecard): room textures as the Remix set
draws them, a page a texture, each in four strips of 16 quads, light 16 (left) to 0 (right) a
level a quad:

    PS1         the PlayStation's multiply with its dither, worked out here pixel by pixel and
                drawn as a 16-bit picture
    TODAY       the game's room shading: a table darkened k steps, gouraud adding the rest, by the
                texture's curve (planepack.rebase_adds, the Caves' hand curve)
    HUE ROWS    hue rows (tools/huerows.py) in CRAM's 2048-colour mode, 5 bits a channel
    HUE + VDP2  the same rows, and VDP2's colour calculation darkening each quad by one of 8
                strengths (STRENGTHS): sprite type 4 keeps 3 bits a pixel choosing the strength,
                at the bottom of gouraud's blue field, so a quad's blue picks it; a black line
                colour screen under the sprites is what each pixel is mixed with. The quad's
                table is made for what's left of its light after the strength, red as before

and two floor pages, a floor texture of a level with VDP2 floors as the plane draws it, a flat light
a 16-texel tile (a quad), the light in steps: today's (the additive palettes of planepack), and
the step the floors would drop to for the hue rows' CRAM, by the PlayStation's multiply.

Each quad is a face: its table made for its left edge's light (each colour the entry nearest it),
gouraud's red taking the right edge on by the light's change alone (huerows.steps), as a game would.
A table is never made brighter than the colours as they are: above that light red brightens them,
so a colour at the top of its row stops there on both sides of a quad edge (a table made for the
light would stop it there on one side only, and the other side's red would take it down a step).
Texels black in a table point at a row black throughout, which red can't brighten.

usage: python tools/huecard.py <DATA dir> <PSXDATA dir> <out.h>
"""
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
# VDP2's 8 strengths, in 32nds of the pixel kept (colour calculation ratio register = 31 - strength:
# top : second image = strength : 32 - strength, the second image black), about 1.6 apart
STRENGTHS = (31, 20, 13, 8, 5, 3, 2, 1)
PR_CALC = 0x2000        # sprite type 4's priority bit 0: priority register 1, the pixels VDP2 darkens
BLACK_ROW = 0           # a page's CRAM row 0: black throughout (and its entry 0 the line colour)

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
# a floor texture of a level with VDP2 floors: its light steps today, and with 24 hue rows in CRAM
FLOORS = [
    ("LEVEL7A", 15, "CISTERN FLOOR", (1, 2)),
    ("LEVEL3A", 51, "LOST VALLEY FLOOR", (2, 3)),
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


def band_of(factor, vdp2):
    """The strength (index into STRENGTHS) for a quad whose light is 'factor' of its table's: the
    weakest no darker than the light, so the table only ever darkens; 0 (no band) without VDP2."""
    if not vdp2:
        return None
    fits = [k for k, s in enumerate(STRENGTHS) if s / 32 >= factor]
    return fits[-1] if fits else 0


def shown(hue, entry, band):
    """What the screen shows for a row entry under a band, in channels of 31: CRAM's 5 bits, then
    VDP2's mix with black at 8 bits a channel."""
    c = np.array([min(31, max(0, round(x))) for x in huerows.entries_of([hue])[0][max(0, min(31, entry))]], float)
    if band is None:
        return c
    return np.floor(c * 8 * STRENGTHS[band] / 32) / 8


def hue_quads(colors, counts, hues, rows, local, vdp2):
    """Hue rows: each quad's table (palette numbers on the texture's rows, local[row] in CRAM) for
    its left light (after VDP2's strength, vdp2), gouraud's red the light's change to its right
    edge, blue the strength; the seams at each quad's right edge against the next quad's left as the
    screen shows them, in channels of 31 (texel-weighted mean, worst)."""
    quads, drawn = [], []
    for q in range(QUADS):
        l0, l1 = 16 - q, 15 - q
        band = band_of(l0 / BASE, vdp2)
        strength = STRENGTHS[band] / 32 if vdp2 else 1
        made = min(1.0, l0 / BASE / strength)      # the light the table is made for
        e = [huerows.nearest_entry(hues[rows[i]], np.array(rgb5(c), float) * made) for i, c in enumerate(colors)]
        red0, red1 = (int(max(0, min(31, 16 + round(huerows.steps(l / BASE / strength / made))))) for l in (l0, l1))
        blue = 16 + (band or 0)
        table = [(PR_CALC if vdp2 else 0) | (local[rows[i]] if e[i] else BLACK_ROW) << 5 | e[i] for i in range(16)]
        quads.append((table, blue << 10 | 16 << 5 | red0, blue << 10 | 16 << 5 | red1))
        drawn.append((e, red0 - 16, red1 - 16, band))
    seams = []
    def at(i, entry, add, band):
        return np.zeros(3) if entry == 0 else shown(hues[rows[i]], min(31, max(0, entry + add)), band)
    for q in range(QUADS - 1):
        e, _, add, band = drawn[q]
        nxt, nadd, _, nband = drawn[q + 1]
        diffs = [float(np.abs(at(i, e[i], add, band) - at(i, nxt[i], nadd, nband)).max()) for i in range(16) if counts[i]]
        w = [counts[i] for i in range(16) if counts[i]]
        seams.append((round(float(np.average(diffs, weights=w)), 2), round(max(diffs), 2)))
    return quads, seams, [d[3] for d in drawn]


def floor_quads(colors, texels, level, step, how):
    """A floor strip: a quad a tile, flat at its middle's light rounded to 'step' levels; 'add':
    today's palettes (planepack's add at that light); 'mul': the PlayStation's multiply."""
    adds = planepack.rebase_adds(list(colors), texels.tolist(), planepack.level_curve(level))
    quads = []
    for q in range(QUADS):
        light = int((15.5 - q) / step + 0.5) * step
        if how == "add":
            k = round(planepack.add_at(adds, light))
            quads.append(([pack5([max(0, min(31, v + k)) for v in rgb5(c)]) for c in colors], GREY16, GREY16))
        else:
            quads.append(([pack5([min(31, round(v * light / BASE)) for v in rgb5(c)]) for c in colors], GREY16, GREY16))
    return quads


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
            local = {r: 1 + i for i, r in enumerate(used)}
            cram += [0] * huerows.ENTRIES
            for r in used:
                cram += huerows.cram5(hues[r])
            plain, seams, _ = hue_quads(colors, counts, hues, rows, local, False)
            calc, calc_seams, bands = hue_quads(colors, counts, hues, rows, local, True)
            strips += [("lut", today), ("lut", plain), ("lut", calc)]
            names = ["PS1", "TODAY", "HUE ROWS", "HUE + VDP2"]
            legend = f"{HUES} HUE ROWS {(huerows.STEP - 1) * 100:.0f}% APART; VDP2 8 STRENGTHS"
            placed = huerows.entries_of(hues)[rows, huerows.place(to_rgb(colors), hues)[1]]
            err = np.abs(to_rgb(colors) - placed).max(1)
            print(f"{title}: today's darkness at light 16..0 {corners}; rows {used}; "
                  f"colour error at the neutral light mean {np.average(err, weights=np.array(counts) + 1e-9):.2f} "
                  f"max {err[np.array(counts) > 0].max():.2f} of 31")
            print(f"  hue rows seams at quad edges 1..15 (of 31: mean, worst) {seams}")
            print(f"  + VDP2 strengths a quad {[STRENGTHS[b] for b in bands]}, seams {calc_seams}")
        else:
            s0, s1 = floor[3]
            strips += [("lut", floor_quads(colors, texels, name, s0, "add")),
                       ("lut", floor_quads(colors, texels, name, s1, "mul"))]
            names = ["PS1", f"NOW STEP {s0}", f"HUE STEP {s1}"]
            legend = "FLOOR: A TILE A LIGHT, IN STEPS OF n"
            print(f"{title}: floor steps today {s0}, with 24 hue rows in CRAM {s1}")
        assert len(cram) <= 1024, (title, len(cram))
        pages.append((f"{title} ({name} {tex})", legend, names, strips, cram, bitmap, ti))

    def padded(p):
        return p[2] + [""] * (STRIPS - len(p[2]))

    lines = ["// tools/huecard.py: the hue rows test card's data (fogcard/huecard.cpp)",
             f"#define PAGES {len(pages)}", f"#define TEXTURES {len(textures)}", f"#define QUADS {QUADS}",
             f"#define QUAD_W {QUAD_W}", f"#define QUAD_H {QUAD_H}", f"#define STRIP_X {STRIP_X}",
             f"#define STRIP_Y {STRIP_Y}", f"#define STRIP_STEP {STRIP_STEP}", f"#define STRIPS {STRIPS}",
             f"#define BAND {(64 - QUAD_H) // 2}", "",
             "// VDP2's colour calculation ratio registers 0 .. 7: 31 - each strength",
             "static const uint8_t gRatios[8] = {" + ", ".join(str(31 - s) for s in STRENGTHS) + "};",
             "static const char* const gPageNames[PAGES] = {" + ", ".join(f'"{p[0]}"' for p in pages) + "};",
             "static const char* const gLegends[PAGES] = {" + ", ".join(f'"{p[1]}"' for p in pages) + "};",
             "static const char* const gStripNames[PAGES][STRIPS] = {" +
             ", ".join("{" + ", ".join(f'"{n}"' for n in padded(p)) + "}" for p in pages) + "};",
             "static const uint8_t gStripCount[PAGES] = {" + ", ".join(str(len(p[3])) for p in pages) + "};",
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
    lines.append(f"static const uint16_t gCram[{max(len(flat), 1)}] = " + c_words(flat or [0]) + ";")
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    with open(out_path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")
    print(f"{out_path}: {len(pages)} pages")


if __name__ == "__main__":
    main()
