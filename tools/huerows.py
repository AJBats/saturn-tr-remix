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
#
# The light the rows follow below the neutral light (PS1_BASE, a colour as it is) is the level's
# curve: a factor of every colour at whole lights 0 .. PS1_BASE. With HUE_CURVE=ps1 the PlayStation's
# own, light / PS1_BASE. Otherwise as bright as the level is today: the least concave curve never
# darker than its rooms' mean brightness under gouraud's add (the level's hand curve, planepack's
# LEVEL_CURVES, else each texture's rebase_curve), textures weighted by face area. Concave, as a
# curve that held flat and then fell would keep bright texels up and drop them all at once; never
# under the mean, so where texels going black pull today's mean down (the dark end) the curve keeps
# on its line instead. Above the neutral light, the PlayStation's: light / PS1_BASE. The game reads
# each room shade's step code (faces.cpp) from CODES_AT, a code a word after the rows: no pixel
# reads them there.
#
# Brightening is gouraud's add, to white, as on a level not on hue rows (HUE_ADD=0: the rows'
# multiply): a face whose darkest corner lies at or above the neutral light draws its texture's
# colour tables as they were, RGB, a copy of them all after the rest of the textures; the game
# moves such a face's colour table on by the copy's distance, which follows the codes (two words,
# its 8-byte units' low then high 8 bits). The floor's palettes above the neutral light add too.
HUES = 24
CRAM_FIRST = 768
PR_CALC = 0x2000
PS1_BASE = 13                                   # planepack.PS1_BASE
HUE_CODE0 = 40                                  # renderer/faces.cpp: the neutral light's step code
ROOM_SHADES = 128                               # a room shade a quarter of a light, distance darkness and all
CODES_AT = CRAM_FIRST + (HUES + 1) * ENTRIES    # saturn/render.cpp HUE_CODES_AT
LUMA = np.array([77, 150, 29]) / 256


def enabled(level_name):
    return os.environ.get("PS1_LIGHTING") == "1" and level_name in os.environ.get("HUE_ROWS", "").split(",")


def face_areas(lvl):
    """Each room texture's face area in the level, in blocks (1024 x 1024 units)."""
    area = np.zeros(len(lvl.room_textures))
    for room in lvl.rooms:
        P = np.array([v[:3] for v in room.vertices], float)
        for ids, t in [(q[:4], q[4]) for q in room.quads] + [((r[0], r[1], r[2], r[2]), r[3]) for r in room.triangles]:
            if t >= len(area):
                continue
            a, b, c, d = P[list(ids)]
            area[t] += (np.linalg.norm(np.cross(b - a, c - a)) + np.linalg.norm(np.cross(c - a, d - a))) / 2 / 1024 ** 2
    return area


def light_curve(lvl, table):
    """The factor of every colour at whole lights 0 .. PS1_BASE (see above)."""
    if os.environ.get("HUE_CURVE") == "ps1":
        return [light / PS1_BASE for light in range(PS1_BASE + 1)]
    import planepack
    from texart import texels_of
    hand = planepack.level_curve(lvl.name)
    area = face_areas(lvl)
    mean = np.zeros(PS1_BASE + 1)
    for t, rt in enumerate(lvl.room_textures):
        pixels, colours = table.sources[t][:2]
        w, h = rt["w"] * 2, rt["h"] * 2
        if not area[t] or pixels is None or len(pixels) != w * h // 2:
            continue
        counts = np.bincount(texels_of(pixels, w, h).ravel(), minlength=16) * np.array([c != 0 for c in colours])
        if not counts.sum():
            continue
        C = np.array([[(c >> s) & 31 for s in (0, 5, 10)] for c in colours], float)
        curve = hand or planepack.rebase_curve(list(colours), counts.tolist())
        for light in range(PS1_BASE + 1):
            mean[light] += area[t] * (np.clip(C - curve[light], 0, 31) @ LUMA) @ (counts / counts.sum())
    mean = mean / mean[PS1_BASE]
    mean[0] = 0.0
    hull = []                                   # the upper hull of (light, mean), left to right
    for p in enumerate(mean):
        while len(hull) >= 2 and (hull[-1][1] - hull[-2][1]) * (p[0] - hull[-2][0]) <= \
                (p[1] - hull[-2][1]) * (hull[-1][0] - hull[-2][0]):
            hull.pop()
        hull.append(p)
    xs, ys = zip(*hull)
    return [float(np.interp(light, xs, ys)) for light in range(PS1_BASE + 1)]


def step_codes(curve):
    """Each room shade's step code (renderer/faces.cpp): HUE_CODE0 less 4 x the entries its factor
    moves a colour, 255 for black; shade s at light (124 - s) / 4."""
    out = []
    for s in range(ROOM_SHADES):
        light = (124 - s) / 4
        f = light / PS1_BASE if light >= PS1_BASE else float(np.interp(light, range(PS1_BASE + 1), curve))
        out.append(255 if f <= 0 else max(0, min(254, math.floor(HUE_CODE0 - 4 * steps(f) + 0.5))))
    return out


class LevelRows:
    """A level's hue rows: hues, each colour's palette number (word), the CRAM they take, the
    level's light curve (factors at whole lights 0 .. PS1_BASE) and its step codes."""

    def __init__(self, hues, curve):
        self.hues = hues
        self.words = {}
        self.curve = curve
        self.codes = step_codes(curve)
        self.rgb_delta = 0                      # the RGB copies' distance from the tables, in 8 bytes; 0: none

    def factor(self, light):
        """The factor of a colour at a light (0 .. 31, PS1_BASE neutral)."""
        if light >= PS1_BASE:
            return light / PS1_BASE
        return float(np.interp(max(light, 0.0), range(PS1_BASE + 1), self.curve))

    def channel(self, v, light):
        """A channel of 31 at a light (0 .. 31, PS1_BASE neutral), unclamped: above the neutral light
        gouraud's add when the level adds (a level a light, 15 at most), else the factor."""
        if light > PS1_BASE and self.rgb_delta:
            return v + min(light - PS1_BASE, 15)
        return v * self.factor(light)

    def word(self, colour):
        """The palette number a colour (RGB 555, its top bit whatever) draws as at the neutral light."""
        c = colour & 0x7FFF
        if c not in self.words:
            from texart import to_rgb
            row, entry = place(to_rgb([c]), self.hues)
            self.words[c] = PR_CALC | ((1 + int(row[0])) << 5 | int(entry[0]) if entry[0] else 0)
        return self.words[c]

    def cram(self):
        """CRAM entry -> word: the rows' RGB 555 colours, the black row's included, then the step codes."""
        import planepack
        if CODES_AT + ROOM_SHADES + 2 > planepack.BLACK_PALETTE * 16:
            raise ValueError("hue rows: no room for the step codes before the black palette")
        out = {CRAM_FIRST + n: 0 for n in range(ENTRIES)}
        for j, hue in enumerate(self.hues):
            for n, v in enumerate(cram5(hue)):
                out[CRAM_FIRST + (1 + j) * ENTRIES + n] = v
        for s, code in enumerate(self.codes):
            out[CODES_AT + s] = code
        out[CODES_AT + ROOM_SHADES] = self.rgb_delta & 0xFF
        out[CODES_AT + ROOM_SHADES + 1] = self.rgb_delta >> 8
        return out


# --- two ladders (the trial in the game: saturn/render.cpp HueBlock, renderer/faces.h HueRow) -------
#
# CRAM in its 1024-colour mode, 8 bits a channel: 32 rows of 32, row 0 black. FINE_ROWS of them step
# by FINE_STEP, in tiers of brightness (each row reaches only so far down), and serve every face whose
# lights lie within 16 such steps; COARSE_ROWS step by STEP and reach black for the rest. The room
# colour tables come three times: on the coarse rows in place, then a copy on the fine rows, then one
# as they were (RGB), for faces under water. The rows and codes go in a block of
# their own after them.
FINE_STEP, FINE_TIER, FINE_TIERS = 1.055, 1.9, 3
FINE_ROWS, COARSE_ROWS = 21, 9
OBJECT_ROWS = 0                         # ... and coarse ones beside those for the objects' colours
FINE_LOW = 9                            # a fine entry under this is kept for darker lights where another row serves
HEADROOM = 1.5                          # a row's top over its tier's: lights above the neutral one go up into it, each
                                        # channel cut at full as the PlayStation's multiply is
BLOCK_BYTES = 16 + 8 + ROOM_SHADES + 4096
BLOCK_MAGIC = (0x48554532, 0x524F5753, 0x5A5A1234, 0xC3C3A5A5)


def hue_means(v, w, k):
    """k hues of colours v weighted w: k-means of their directions, seeded by the heaviest distinct."""
    d = v / np.maximum(v.max(1, keepdims=True), 1e-9)
    seeds = []
    for apart in (.12, .08, .05, .03):
        for i in np.argsort(-w, kind="stable"):
            if len(seeds) < k and (not seeds or min(np.abs(d[i] - x).max() for x in seeds) >= apart):
                seeds.append(d[i])
    hues = np.array(seeds)
    for _ in range(20):
        nearest = (((d[:, None] - hues[None]) ** 2) * WEIGHTS).sum(2).argmin(1)
        for j in range(len(hues)):
            m = nearest == j
            if m.any():
                h = (d[m] * (w[m] * v[m].max(1))[:, None]).sum(0)
                hues[j] = h / h.max()
    return hues


def hue_spread(v, w, k, there=()):
    """k hues of colours v weighted w for the least colour error, beside those there: seeded one by one where the
    error left is most, then k-means; and that error."""
    d = v / np.maximum(v.max(1, keepdims=True), 1e-9)
    weight = w * v.max(1)       # dark colours count for their share: a cast shows as much on them
    apart = lambda hues: (((d[:, None] - np.array(hues)[None]) ** 2) * WEIGHTS).sum(2)
    hues = list(there) or [d[weight.argmax()]]
    k += len(there)
    while len(hues) < k:
        left = apart(hues).min(1) * weight
        hues.append(d[left.argmax()])
    hues = np.array(hues)
    for _ in range(40):
        nearest = apart(hues).argmin(1)
        for j in range(len(there), len(hues)):
            m = nearest == j
            if m.any():
                h = (d[m] * weight[m][:, None]).sum(0)
                hues[j] = h / h.max()
    return hues[len(there):], float((apart(hues).min(1) * weight).sum())


class Ladder:
    """Rows from 'first' on, 'step' apart, in tiers of brightness; word(colour) its palette number."""

    def __init__(self, v, w, first, count, step, tiers, beside=None):
        self.first, self.words = first, {}
        tops = [31 / FINE_TIER ** i for i in range(tiers)] + [0]
        bright = v.max(1)
        inside = [(bright <= tops[i]) & (bright > tops[i + 1]) for i in range(tiers)]
        held = [i for i in range(tiers) if inside[i].any()]
        self.hues = []
        if beside:      # more rows as those of another ladder, which its colours may take too
            hues = {0: hue_spread(v, w, count, beside.hues)[0]}
        elif tiers == 1:
            hues = {0: hue_means(v, w, count)}
        else:       # a row at a time to the tier whose colours it brings the nearest
            w = w ** 0.85
            share = {i: 1 for i in held}
            fit_of = lambda i, k: hue_spread(v[inside[i]], w[inside[i]], k)
            now, more = {i: fit_of(i, 1) for i in held}, {i: fit_of(i, 2) for i in held}
            while sum(share.values()) < count:
                i = max(held, key=lambda i: now[i][1] - more[i][1])
                share[i] += 1
                now[i], more[i] = more[i], fit_of(i, share[i] + 1)
            hues = {i: now[i][0] for i in held}
        rows = []
        for i in held:
            self.hues += list(hues[i])
            for hue in hues[i]:
                e = hue[None] * (tops[i] * HEADROOM * step ** (np.arange(ENTRIES) - 31.0))[:, None]
                if i == tiers - 1:
                    e[0] = 0
                rows.append(e)
        self.exact = np.array(rows)
        self.rows = np.minimum(np.round(self.exact * 8) / 8, 31)
        self.places = [self.first + i for i in range(len(self.rows))]
        if beside:
            self.exact = np.concatenate([beside.exact, self.exact])
            self.places = beside.places + self.places
        self.low = FINE_LOW if tiers > 1 else 0
        self.high = ENTRIES - math.ceil(math.log(HEADROOM) / math.log(step))    # past it a colour can't brighten

    def word(self, colour):
        c = colour & 0x7FFF
        if c not in self.words:
            d = (((self.exact - [(c >> s) & 31 for s in (0, 5, 10)]) ** 2) * WEIGHTS).sum(2)
            d[:, :self.low] += 1
            d[:, self.high:] += 8
            row, entry = divmod(int(d.argmin()), ENTRIES)
            self.words[c] = PR_CALC | (self.places[row] << 5 | entry if c else 0)
        return self.words[c]


def colours_off(ladder, weights):
    """How far the ladder's entry for a colour is from it, of 255, on average over {colour: weight}."""
    from texart import to_rgb
    held = sorted(c for c in weights if c)
    words = [ladder.word(c) for c in held]
    got = np.array([ladder.exact[ladder.places.index((w & 1023) >> 5), w & 31] for w in words])
    off = np.sqrt((((got - np.array(to_rgb(held), float)) ** 2) * WEIGHTS).sum(1) / WEIGHTS.sum())
    return 8 * float(np.average(off, weights=[weights[c] for c in held]))


def apply(lvl, table, tables=3, table_bytes=32, others=(), before_block=None, objects=None):
    """The level's room colour tables on the two ladders, their copies and block added; the coarse one. objects:
    {colour: weight}, OBJECT_ROWS more coarse rows for them, and the objects' ladder instead."""
    from texart import to_rgb
    rooms, _ = level_colours(lvl, table)
    share = float(os.environ.get("HUE_SHARE", "0.15")) * sum(rooms.values()) / max(len(others) * 16, 1)
    for lut in others:      # the objects' colour tables that go on the rows, 15% of the rooms' weight
        for c in struct.unpack_from(">16H", table.blob, lut):
            rooms[c & 0x7FFF] = rooms.get(c & 0x7FFF, 0) + share
    keep = sorted(c for c in rooms if c)
    v, w = np.array(to_rgb(keep), float), np.array([rooms[c] for c in keep])
    fine = Ladder(v, w, 1, FINE_ROWS, FINE_STEP, FINE_TIERS)
    coarse = Ladder(v, w, 1 + len(fine.rows), COARSE_ROWS, STEP, 1)
    theirs, more = coarse, []
    if objects:
        their = sorted(c for c in objects if c)
        tv, tw = np.array(to_rgb(their), float), np.array([objects[c] for c in their])
        theirs = Ladder(tv, tw, 1 + len(fine.rows) + len(coarse.rows), OBJECT_ROWS, STEP, 1, coarse)
        more = [theirs.rows]
    for what, ladder, held in (("walls, fine", fine, rooms), ("walls, coarse", coarse, rooms), ("objects", theirs, objects)):
        if held:
            print(f"{lvl.name}: {what}: a colour {colours_off(ladder, held):.1f} of 255 off on average")
    done = sorted({table.sources[i][2] for i in range(len(lvl.room_textures))} - {None})
    lo, hi = done[0], done[-1] + tables * table_bytes
    was = bytes(table.blob[lo:hi])

    def put(at, ladder):
        for colr in done:
            for level in range(tables):
                off = colr - lo + level * table_bytes
                struct.pack_into(">16H", table.blob, at + off,
                                 *[ladder.word(c) for c in struct.unpack_from(">16H", was, off)])
    fine_at = table.add_segment(was)
    rgb_at = table.add_segment(was)
    put(lo, coarse)
    put(fine_at, fine)
    cram = np.concatenate([np.zeros((1, ENTRIES, 3)), fine.rows, coarse.rows] + more) * 8
    cram = np.minimum(np.round(cram), 255).astype(int).reshape(-1, 3)
    if len(cram) > 1024:
        raise ValueError(f"hue rows: {len(cram)} colours")
    longs = [int(b) << 16 | int(g) << 8 | int(r) for r, g, b in cram] + [0] * (1024 - len(cram))
    deltas = [(at - lo) // 8 for at in (rgb_at, fine_at)]
    if (fine_at - lo) % 8 or (rgb_at - lo) % 8:
        raise ValueError("hue rows: the copies aren't 8-byte apart from the tables")
    if before_block:         # the block is to be the last
        before_block(theirs)
    table.add_segment(struct.pack(">4I2I", *BLOCK_MAGIC, *deltas) + bytes(step_codes(light_curve(lvl, table)))
                      + struct.pack(">1024I", *longs))
    print(f"{lvl.name}: two hue ladders, {len(fine.rows)} fine rows and {len(coarse.rows)} coarse, "
          f"{len(keep)} colours; copies 2 x {(hi - lo) / 1024:.1f} KB and a block of 4.2 KB")
    return coarse, theirs
