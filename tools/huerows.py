"""Hue rows: room and object colours shaded by CRAM instead of gouraud's add.

A texture's colour table holds palette numbers instead of colours (VDP1 writes them to the frame
buffer, VDP2 looks them up in CRAM). A palette number is row << 5 | entry: the row is a hue, its 32
entries that hue from black up to its brightest, and gouraud's red field (green and blue held at
16, adding nothing) moves a texel along its row. The entries are a fixed ratio STEP apart, so
moving n entries multiplies the colour by STEP ** n, as the PlayStation's multiply does, for every
colour sharing the row: a row serves every colour of its hue, so a level's rooms and objects need
some 24 rows, where a row a colour would need hundreds.

    entry 0                     black
    entries 1 .. 31             STEP apart, entry 31 the hue at a brightest channel of 31

Every entry must be STEP from the next: a face's gouraud moves all its texels by the same number of
entries for the light's change, so a stretch spaced otherwise (finer steps near black, say) would
drop texels there too far across the face and bring them back at the next face's table: a pop.

A row's entries in CRAM are rounded to 5 bits a channel (CRAM's 2048-colour mode) or to 8 (its
1024-colour mode, where dark colours keep the shades 5 bits round away).

    hues = fit(colours, weights, count)     hue vectors, each its brightest channel 1
    row, entry = place(colour, hues)        nearest entry of any row, colour as 0..31 channels
    entry = nearest_entry(hue, target)      on a given row, nearest a colour (a lit one)
"""
import contextlib
import io
import math
import os
import struct

import numpy as np

ENTRIES = 32
STEP = 1.10                             # entry 1 the hue at a brightest channel of 1.78 (of 31)
WEIGHTS = np.array([3.0, 4.0, 2.0])    # colour distance: red, green, blue (texart.WEIGHTS)


def brightness(entry):
    """An entry's brightest channel, of 31."""
    return 0.0 if entry == 0 else 31 * STEP ** (entry - (ENTRIES - 1))


BRIGHTNESS = np.array([brightness(n) for n in range(ENTRIES)])


def entries_of(hues):
    """Every row's entries as exact colours (0..31 channels, not yet rounded): rows x 32 x 3."""
    return np.asarray(hues)[:, None, :] * BRIGHTNESS[None, :, None]


def steps(factor):
    """Entries to move for a light change of 'factor'."""
    if factor <= 0:
        return -ENTRIES
    return math.log(factor) / math.log(STEP)


def place(colours, hues):
    """Each colour's (row, entry): the nearest of all rows' entries (exact, not rounded)."""
    v = np.asarray(colours, float)
    err = (((v[:, None, None] - entries_of(hues)[None]) ** 2) * WEIGHTS).sum(3)
    flat = err.reshape(len(v), -1).argmin(1)
    return flat // ENTRIES, flat % ENTRIES


def nearest_entry(hue, target):
    """On the row of 'hue', the entry for the colour 'target' (0..31 channels, may be fractional): its
    brightness along the hue, rounded in steps of STEP as gouraud moves it, black below half a step
    under entry 1. Rounded so, a texel a face's gouraud takes below entry 1 is where the next face's
    table puts it: black on both sides, never a lit sliver at the next face's edge."""
    u, t = np.asarray(hue, float), np.asarray(target, float)
    s = float((t * WEIGHTS * u).sum() / (u * WEIGHTS * u).sum())
    if s <= 0:
        return 0
    p = (ENTRIES - 1) + math.log(s / 31) / math.log(STEP)
    return 0 if p < 0.5 else int(min(ENTRIES - 1, round(p)))


def fit(colours, weights, count, rounds=25):
    """count hues for these colours (0..31 channels) weighted: lines through black (k-subspaces),
    seeded by the heaviest colours of distinct hue, each row's hue the weighted principal direction
    of the colours it holds."""
    v = np.asarray(colours, float)
    w = np.asarray(weights, float)
    keep = (v * WEIGHTS).sum(1) > 0
    d = v[keep] / np.maximum(v[keep].max(1, keepdims=True), 1e-9)
    seeds = []
    for i in np.argsort(-w[keep]):
        if len(seeds) == count:
            break
        if not seeds or min(np.abs(d[i] - s).max() for s in seeds) >= 0.12:
            seeds.append(d[i])
    hues = np.array(seeds)
    for _ in range(rounds):
        row, _ = place(v, hues)
        for j in range(len(hues)):
            m = (row == j) & keep
            if not m.any():
                continue
            x = v[m] * np.sqrt(WEIGHTS)
            e = np.abs(np.linalg.eigh((x * w[m, None]).T @ x)[1][:, -1] / np.sqrt(WEIGHTS))
            hues[j] = e / e.max()
    return hues


def cram5(hue):
    """A row's 32 entries as CRAM's 2048-colour mode holds them: RGB 555."""
    out = []
    for c in entries_of([hue])[0]:
        r, g, b = (int(min(31, max(0, round(x)))) for x in c)
        out.append(b << 10 | g << 5 | r)
    return out


def cram8(hue, five=False):
    """A row's 32 entries as CRAM's 1024-colour mode holds them: 8 bits a channel, blue high; a
    channel of 31 is 248, as VDP2 shows a 5-bit one. five: the 5-bit row's colours (the low 3
    bits 0, which is what the 2048-colour mode shows)."""
    out = []
    for c in entries_of([hue])[0]:
        if five:
            r, g, b = (int(min(31, max(0, round(x)))) * 8 for x in c)
        else:
            r, g, b = (int(min(248, max(0, round(x * 8)))) for x in c)
        out.append(b << 16 | g << 8 | r)
    return out


def level_colours(lvl, table, faces_only=True):
    """The level's room colours, weighted by drawn area (texels x faces, mip levels at half), and
    its object colours by texels: two dicts colour (RGB 555) -> weight. table: pack_level's
    TextureTable with the colours as the game draws them (ps1_art, room_art)."""
    from texart import texels_of
    faces = np.zeros(len(lvl.room_textures))
    for room in lvl.rooms:
        for f in list(room.quads) + list(room.triangles):
            tex = f[4] if len(f) == 6 else f[3]
            if tex < len(faces):
                faces[tex] += 1
    rooms = {}
    for tex, t in enumerate(lvl.room_textures):
        pixels, colors = table.sources[tex][:2]
        w, h = t["w"] * 2, t["h"] * 2
        if pixels is None or len(pixels) != w * h // 2 or (faces_only and not faces[tex]):
            continue
        counts = np.bincount(texels_of(pixels, w, h).ravel(), minlength=16)
        for c, n in zip(colors, counts):
            if n:
                rooms[c & 0x7FFF] = rooms.get(c & 0x7FFF, 0) + n / (w * h) * max(faces[tex], 1)
        off, colr = t["sub"][0] * 8, table.sources[tex][2]
        for level, f in ((1, 2), (2, 4)):
            if (off, f) not in table.mips:
                continue
            mt = struct.unpack_from(">16H", table.blob, colr + level * 32)
            mc = np.bincount(texels_of(table.mips[(off, f)], w // f, h // f).ravel(), minlength=16)
            for c, n in zip(mt, mc):
                if n:
                    rooms[c & 0x7FFF] = rooms.get(c & 0x7FFF, 0) + 0.5 * n / (w * h // f // f) * max(faces[tex], 1)
    objects = {}
    data = lvl.object_tex_data
    for t in lvl.object_textures:
        pix, n = t["tile"] * 8, t["w"] * t["h"] // 2
        lut = ((t["clut"] + t["tile"]) & 0xFFFF) * 8
        if pix + n > len(data) or lut + 32 > len(data):
            continue
        colors = struct.unpack_from(">16H", data, lut)
        counts = np.bincount(texels_of(data[pix:pix + n], t["w"], t["h"]).ravel(), minlength=16)
        for c, k in zip(colors, counts):
            if k:
                objects[c & 0x7FFF] = objects.get(c & 0x7FFF, 0) + k
    return rooms, objects


def level_hues(lvl, table, count=24, object_share=1 / 3):
    """count hues for a level's rooms and objects (objects weighing object_share of the rooms)."""
    from texart import to_rgb
    rooms, objects = level_colours(lvl, table)
    rs, os_ = sum(rooms.values()), sum(objects.values()) or 1
    allc = sorted(set(rooms) | set(objects))
    w = np.array([rooms.get(c, 0) / rs + object_share * objects.get(c, 0) / os_ for c in allc])
    return fit(to_rgb(allc), w + 1e-9, count)


def load_game_art(data_dir, psx_dir, name):
    """A level and its TextureTable with the room and object colours as the Remix set draws them
    (PS1_PALETTE, PS1_LIGHTING: set them before importing pack_level)."""
    import pack_level
    import trpsx
    import trsat
    with contextlib.redirect_stdout(io.StringIO()):
        lvl = trsat.load(data_dir, name)
        psx = trpsx.load(psx_dir, name)
        pack_level.ps1_objects(lvl, psx)
        table = pack_level.TextureTable(lvl)
        table.ps1_art(psx)
        table.room_art()
    return lvl, table


# --- in the game (tools/pack_level.py, tools/planepack.py, saturn/render.cpp) --------------------
#
# A level on hue rows (HUE_ROWS, a list of levels, with PS1_LIGHTING: the Remix set) has every room
# texture's colour tables as palette numbers: sprite type 4, colour number (10 bits) row << 5 |
# entry, from CRAM_FIRST (the sprite colour RAM offset, 3 x 256); priority bit 13 set (priority
# register 1), the pixels VDP2 darkens. Row 0 is black throughout (black texels: red can't brighten
# it); rows 1 .. HUES the level's hues. The rows go in the plane's colours (the .PLC), which load to
# CRAM with the floor's, kept below CRAM_FIRST.
HUES = 24
CRAM_FIRST = 768
PR_CALC = 0x2000


def enabled(level_name):
    return os.environ.get("PS1_LIGHTING") == "1" and level_name in os.environ.get("HUE_ROWS", "").split(",")


class LevelRows:
    """A level's hue rows: hues, each colour's palette number (word), the CRAM they take."""

    def __init__(self, hues):
        self.hues = hues
        self.words = {}

    def word(self, colour):
        """The palette number a colour (RGB 555, its top bit whatever) draws as at the neutral light."""
        c = colour & 0x7FFF
        if c not in self.words:
            from texart import to_rgb
            row, entry = place(to_rgb([c]), self.hues)
            self.words[c] = PR_CALC | ((1 + int(row[0])) << 5 | int(entry[0]) if entry[0] else 0)
        return self.words[c]

    def cram(self):
        """CRAM entry -> RGB 555 colour, the black row's included."""
        out = {CRAM_FIRST + n: 0 for n in range(ENTRIES)}
        for j, hue in enumerate(self.hues):
            for n, v in enumerate(cram5(hue)):
                out[CRAM_FIRST + (1 + j) * ENTRIES + n] = v
        return out


def apply(lvl, table, tables=3, table_bytes=32):
    """The level's room colour tables (each texture's 'tables', full res and its mip levels) rewritten
    as palette numbers on hue rows fitted to its rooms and objects; the rows."""
    rows = LevelRows(level_hues(lvl, table, HUES))
    done = set()
    for i in range(len(lvl.room_textures)):
        colr = table.sources[i][2]
        if colr is None or colr in done:
            continue
        done.add(colr)
        for level in range(tables):
            at = colr + level * table_bytes
            colours = struct.unpack_from(">16H", table.blob, at)
            struct.pack_into(">16H", table.blob, at, *[rows.word(c) for c in colours])
    print(f"{lvl.name}: room colour tables on {HUES} hue rows ({len(rows.words)} colours), CRAM {CRAM_FIRST} .. "
          f"{CRAM_FIRST + (HUES + 1) * ENTRIES - 1}")
    return rows
