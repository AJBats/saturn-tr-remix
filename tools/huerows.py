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
    for i in np.argsort(-w[keep], kind="stable"):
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


# --- in the game (tools/pack_hue.py, saturn/render.cpp HueBlock, renderer/faces.h HueRow) --------
#
# The light the rows follow below the neutral light (PS1_BASE, a colour as it is) is the level's
# curve: a factor of every colour at whole lights 0 .. PS1_BASE. With HUE_CURVE=ps1, as make packs the
# levels, the PlayStation's own, light / PS1_BASE. Otherwise as bright as the level is without hue rows: the
# least concave curve never darker than its rooms' mean brightness under gouraud's add (the level's hand
# curve, planepack's LEVEL_CURVES, else each texture's rebase_curve), textures weighted by face area. Concave,
# as a curve that held flat and then fell would keep bright texels up and drop them all at once; never
# under the mean, so where texels going black pull the mean down (the dark end) the curve keeps
# on its line instead.
PR_CALC = 0x2000                                # sprite type 4's priority bit 13: priority register 1, the pixels VDP2 darkens
PS1_BASE = 13                                   # planepack.PS1_BASE
HUE_CODE0 = 40                                  # renderer/faces.cpp: the neutral light's step code
ROOM_SHADES = 128                               # a room shade a quarter of a light, distance darkness and all
LUMA = np.array([77, 150, 29]) / 256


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


# --- two ladders (saturn/render.cpp HueBlock, renderer/faces.h HueRow) ----------------------------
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


# How a face's corners take the rows, as renderer/faces.cpp hueRow and roomCorners do (faces.h HUE_REACH)
KEPT = (32, 22, 15, 10, 7, 5, 3, 2)                             # gHueStrengths
STRENGTH_CODES = (0, 0, -16, -32, -49, -64, -78, -99, -116)     # kHueStrengthCodes by row: rows 0 and 1 whole
FINE_RED, COARSE_RED, DARK_RED = 28, 24, 8
REACHES = 4
least_red = lambda reach: 1 + 4 * reach
FINE_REDS = [[-99 if c == 255 else ((HUE_CODE0 - c - s) * 456 + 512 >> 10) + 16 for c in range(256)] for s in STRENGTH_CODES]
COARSE_REDS = [[-99 if c == 255 else (HUE_CODE0 - c - s + 2 >> 2) + 16 for c in range(256)] for s in STRENGTH_CODES]
FIRST_ROW = [0 if c < HUE_CODE0 else max(r for r in range(1, 9) if r == 1 or STRENGTH_CODES[r] >= HUE_CODE0 - c)
             for c in range(256)]


def face_words(brightest, darkest, reach):
    """(fine, row) of a textured face with these step codes at its brightest and darkest corners."""
    first = row = FIRST_ROW[brightest]
    while FINE_REDS[row][darkest] < least_red(reach):
        row += 1
        if row > 8 or FINE_REDS[row][brightest] > FINE_RED:
            break
    else:
        return True, row
    row = first
    while row < 8 and COARSE_REDS[row][darkest] <= DARK_RED and COARSE_REDS[row + 1][brightest] <= COARSE_RED:
        row += 1
    return False, row


def corner_error(ladder, colours, counts, words, fine, row, code):
    """How far a texture's texels are from their light at a corner of this step code, against that light: each by itself
    and all together. words: its palette numbers on the rows the face takes."""
    red = max(0, min(31, (FINE_REDS if fine else COARSE_REDS)[row][code]))
    entries = np.clip((words & 31) + red - 16, 0, 31)
    drawn = ladder.cram[(words & 0x3E0) | entries] @ LUMA * KEPT[max(row - 1, 0)] / 32
    light = 0 if code == 255 else STEP ** ((HUE_CODE0 - code) / 4)
    want = np.minimum(colours * 8 * light, 248) @ LUMA
    off = drawn - want
    return (np.abs(off) @ counts + abs(off @ counts)) / (want @ counts + 12)


def reaches(lvl, table, ladder, table_of, shade_of, far=16):
    """Each room texture's HUE_REACH, 0 .. 3: the one its faces in the level's dry rooms come nearest their light with,
    drawn whole, whole in the dark of the distance ('far' shades more) and as the near quarters. table_of(i): where its
    coarse colour table lies in the blob; shade_of(room, vertex): its shade as packed."""
    faces = [{} for _ in lvl.room_textures]
    for room in lvl.rooms:
        if room.flags & 1:
            continue
        shades = [shade_of(room, v) for v in room.vertices]
        for ids, t in [(q[:4], q[4]) for q in room.quads] + [((r[0], r[1], r[2], r[2]), r[3]) for r in room.triangles]:
            if t >= len(faces):
                continue
            s = [shades[i] for i in ids]
            c = [ladder.codes[x] for x in s]
            mid, centre = [c[k] + c[(k + 1) % 4] >> 1 for k in range(4)], sum(c) >> 2
            for codes, weight in [(c, 1), ([ladder.codes[min(ROOM_SHADES - 1, x + far)] for x in s], .5)] + \
                    [((c[k], mid[k], centre, mid[k - 1]), .25) for k in range(4)]:
                codes = tuple(sorted(codes))
                faces[t][codes] = faces[t].get(codes, 0) + weight
    out = []
    for t, held in enumerate(faces):
        pixels, colours = table.sources[t][:2]
        if pixels is None or not held:
            out.append(0)
            continue
        b = np.frombuffer(bytes(pixels), np.uint8)
        counts = np.bincount(np.concatenate([b >> 4, b & 15]), minlength=16) / (2 * len(b))
        rgb = np.array([[(c >> s) & 31 for s in (0, 5, 10)] for c in colours], float)
        at = table_of(t)
        words = {fine: np.array(struct.unpack_from(">16H", table.blob, at + (ladder.fine_at if fine else 0))) for fine in (False, True)}
        errors = {}

        def error(fine, row, code):
            if (fine, row, code) not in errors:
                errors[fine, row, code] = corner_error(ladder, rgb, counts, words[fine], fine, row, code) ** 2
            return errors[fine, row, code]
        out.append(min(range(REACHES), key=lambda reach: sum(
            weight * sum(error(*face_words(codes[0], codes[-1], reach), code) for code in codes) for codes, weight in held.items())))
    return out


def colours_off(ladder, weights):
    """How far the ladder's entry for a colour is from it, of 255, on average over {colour: weight}."""
    from texart import to_rgb
    held = sorted(c for c in weights if c)
    words = [ladder.word(c) for c in held]
    got = np.array([ladder.exact[ladder.places.index((w & 1023) >> 5), w & 31] for w in words])
    off = np.sqrt((((got - np.array(to_rgb(held), float)) ** 2) * WEIGHTS).sum(1) / WEIGHTS.sum())
    return 8 * float(np.average(off, weights=[weights[c] for c in held]))


def apply(lvl, table, tables=3, table_bytes=32, others=(), before_block=None, objects=None, wet=lambda c: c):
    """The level's room colour tables on the two ladders, their copies and block added; the coarse one. objects:
    {colour: weight}, OBJECT_ROWS more coarse rows for them, and the objects' ladder instead. wet: a colour as the
    copy for faces under water holds it."""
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
    rgb_at = table.add_segment(struct.pack(f">{len(was) // 2}H", *(wet(c) for c in struct.unpack(f">{len(was) // 2}H", was))))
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
    coarse.codes, coarse.fine_at, coarse.cram = step_codes(light_curve(lvl, table)), fine_at - lo, cram
    table.add_segment(struct.pack(">4I2I", *BLOCK_MAGIC, *deltas) + bytes(coarse.codes)
                      + struct.pack(">1024I", *longs))
    print(f"{lvl.name}: two hue ladders, {len(fine.rows)} fine rows and {len(coarse.rows)} coarse, "
          f"{len(keep)} colours; copies 2 x {(hi - lo) / 1024:.1f} KB and a block of 4.2 KB")
    return coarse, theirs
