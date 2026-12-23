"""The PlayStation's room textures for the Saturn's (a lighting study:
PS1_ART=1 to tools/pack_level.py).

Both discs hold the same room textures at the same size, each 4-bit in 16
colours of its own; the Saturn's are about a tenth darker and reduced to
their 16 colours separately. A Saturn texture's PlayStation one is the one
most of its faces have in the PlayStation's level, on the same corners
(faces_there). One with no face there is found by picture: of the
PlayStation's textures of its size, in the 8 ways one can lie, the nearest
(match).
"""
import collections
import os
import struct

import numpy as np

import texart
import trpsx
import trsat

MATCH_MAX = 3.5     # mean channel difference (of 31) past which two textures aren't the same picture


def orientations(a):
    out = []
    for k in range(4):
        r = np.rot90(a, k)
        out += [r, r[:, ::-1]]
    return out


def rect(t):
    """An object texture's rectangle: a triangle's (its fourth corner 0, 0) around its three."""
    uv = t["uv"]
    if uv[3] == (0, 0) and (0, 0) not in uv[:3]:
        uv = uv[:3]
    xs = [u for u, v in uv]
    ys = [v for u, v in uv]
    return min(xs), min(ys), max(xs) + 1, max(ys) + 1


def faces_there(lvl, psx):
    """Per room texture of the Saturn's, how many of its faces have each of the PlayStation's object textures on
    the same corners: {texture: Counter}. A frame of an animated texture that no face starts at has the
    PlayStation's frame as many places on from a known one. Both levels as read, before any face is
    moved, cut or taken away."""
    there = collections.defaultdict(collections.Counter)
    for ours, theirs in zip(lvl.rooms, psx.rooms):
        for faces, others, n in ((ours.quads, theirs.quads, 4), (ours.triangles, theirs.triangles, 3)):
            at = {frozenset(theirs.vertices[i][:3] for i in f[:n]): f[n] for f in reversed(others)}
            for f in faces:
                which = at.get(frozenset(ours.vertices[i][:3] for i in f[:n]))
                if which is not None:
                    there[f[n]][which] += 1
    for first, last in lvl.anim_ranges:
        known = {t: there[t].most_common(1)[0][0] for t in range(first, last + 1) if t in there}
        for frames in psx.anim_ranges:
            if len(frames) == last - first + 1 and known and all(w in frames for w in known.values()):
                shifts = {(frames.index(w) - t) % len(frames) for t, w in known.items()}
                if len(shifts) == 1:
                    shift = shifts.pop()
                    for t in range(first, last + 1):
                        if t not in known:
                            there[t][frames[(t + shift) % len(frames)]] = 1
    return there


def see_through(lvl):
    """The Saturn's room textures drawn see-through, with every frame of an animated one."""
    clear = {q[4] for room in lvl.rooms for q in room.quads if q[5]}
    return clear | {t for first, last in lvl.anim_ranges for t in range(first, last + 1)
                    if clear & set(range(first, last + 1))}


def picture(psx, which, texels, colors, clear=False):
    """The PlayStation's object texture `which` for a Saturn one of any size, as match() gives one: laid the way
    nearest the Saturn's, and brought to its size (the PlayStation has some textures half or three quarters as
    wide). clear: the Saturn draws colour 0 see-through, so the PlayStation's holes get it, and nothing else
    does. None if it isn't clear and the PlayStation's has holes."""
    t = psx.object_textures[which]
    x0, y0, x1, y1 = rect(t)
    rows = np.frombuffer(psx.tiles[t["tile"]], dtype=np.uint8).reshape(256, 128)[y0:y1]
    theirs = np.stack([rows & 15, rows >> 4], axis=2).reshape(y1 - y0, 256)[:, x0:x1]
    table = psx.cluts[t["clut"]]
    if clear:
        theirs, table = holes_first(theirs, table)
    elif 0 in [table[i] for i in np.unique(theirs)]:
        return None
    ours, rgb = texart.to_rgb(colors)[texels].astype(int), texart.to_rgb(table).astype(int)
    h, w = texels.shape
    best = None
    for o in orientations(theirs):
        if (w > h) != (o.shape[1] > o.shape[0]) and w != h and o.shape[0] != o.shape[1]:
            continue        # lying across
        o = o[np.arange(h) * o.shape[0] // h][:, np.arange(w) * o.shape[1] // w]
        d = float(np.abs(rgb[o] - ours).mean())
        if best is None or d < best[2]:
            best = (o.copy(), [(c & 0x7FFF) | 0x8000 for c in table], d)
    return best


def holes_first(texels, table):
    """A PlayStation picture with its holes (colour 0) at index 0 and no other texel there: the colour that was
    there takes an index no texel uses, or with none free, the two colours nearest each other become one."""
    table, holes = list(table), np.isin(texels, [i for i, c in enumerate(table) if c == 0])
    solid = [i for i in np.unique(texels[~holes])]
    out = texels.copy()
    if 0 in solid:
        free = [i for i in range(1, 16) if i not in solid]
        if not free:
            rgb, count = texart.to_rgb(table).astype(int), np.bincount(texels.ravel(), minlength=16)
            _, a, b = min((int(np.abs(rgb[a] - rgb[b]).sum()) * int(min(count[a], count[b])), a, b)
                          for a in range(16) for b in range(a))
            keep, gone = (a, b) if count[a] >= count[b] else (b, a)
            out[out == gone] = keep
            free = [gone] if gone else []
        if free:
            out[(out == 0) & ~holes] = free[0]
            table[free[0]] = table[0]
    out[holes] = 0
    return out, table


MADE = {}   # textures_of()'s, by what they are made of


def textures_of(psx):
    """Ps1Textures(psx), made once for a level's textures however often they are asked for (the corner
    fit's and the packer's own reading of the level): they hold what they have worked out."""
    key = (b"".join(psx.tiles), tuple(psx.cluts),
           tuple((t["tile"], t["clut"], rect(t)) for t in psx.object_textures + psx.sprite_textures))
    if key not in MADE:
        MADE[key] = Ps1Textures(psx)
    return MADE[key]


class Ps1Textures:
    def __init__(self, psx):
        self.by_size = {}   # (w, h) -> [(texels, colours, rgb)]
        self.lain = {}      # (h, w) -> lying()
        self.which = {}     # (h, w) -> lying()'s textures: (texels, colours, orientation) each
        tiles = []
        for t in psx.tiles:
            b = np.frombuffer(t, dtype=np.uint8).reshape(256, 128)
            tile = np.empty((256, 256), dtype=np.uint8)
            tile[:, 0::2] = b & 15
            tile[:, 1::2] = b >> 4
            tiles.append(tile)
        seen = set()
        for t in psx.object_textures + psx.sprite_textures:
            x0, y0, x1, y1 = rect(t)
            key = (t["tile"], t["clut"], x0, y0, x1, y1)
            if key in seen or t["tile"] >= len(tiles):
                continue
            seen.add(key)
            texels = tiles[t["tile"]][y0:y1, x0:x1]
            colors = psx.cluts[t["clut"]]
            rgb = texart.to_rgb(colors)[texels]
            for w, h in {(x1 - x0, y1 - y0), (y1 - y0, x1 - x0)}:
                self.by_size.setdefault((w, h), []).append((texels, colors, rgb))
        # every colour those textures' tables hold, for near()'s tables
        self.palette = np.array(sorted({c for entries in self.by_size.values() for _, colors, _ in entries
                                        for c in colors}), np.int64)
        self.palette_rgb = texart.to_rgb(self.palette).astype(np.int64).reshape(-1, 3)
        self.palette_of = {int(c): i for i, c in enumerate(self.palette)}
        self.found = {}     # near()'s answers, by its arguments
        self.matched = {}   # nearest_picture()'s, by its

    def match(self, texels, colors, transparent):
        """The PlayStation texture nearest the Saturn one given, as the
        Saturn holds one: (texels, colours, mean difference), colour 0 the
        see-through one. None if nothing is near, or it can't be held so.
        Of equals the first in by_size's order, then orientations'."""
        key = (texels.tobytes(), texels.shape, tuple(colors))
        if key not in self.matched:
            self.matched[key] = self.nearest_picture(texels, colors)
        best = self.matched[key]
        if best is None or best[0] > MATCH_MAX:
            return None
        d, cand, ccolors, o = best
        out = orientations(cand)[o].copy()
        table = [(c & 0x7FFF) | 0x8000 for c in ccolors]
        clear = [i for i, c in enumerate(ccolors) if c == 0 and (out == i).any()]
        if len(clear) > 1 or (transparent and not clear):
            return None
        if clear and clear[0] != 0:     # the see-through colour to index 0
            i = clear[0]
            a, b = out == i, out == 0
            out[a], out[b] = 0, i
            table[0], table[i] = table[i], table[0]
        if transparent and ((out == 0) != (texels == 0)).mean() > 0.02:
            return None                 # not the same shape cut out
        return out, table, d

    def nearest_picture(self, texels, colors):
        """match()'s search: of the PlayStation's textures of the size given, in the 8 ways they can lie,
        the one nearest in colour, (mean difference, texels, colours, orientation), or None if none is
        within MATCH_MAX. Of equals the first in by_size's order, then orientations'."""
        h, w = texels.shape
        lain = self.lying(h, w)
        if lain is None:
            return None
        # a texel's channel differences by the Saturn's index and the PlayStation's colour, summed exactly
        diff = np.abs(texart.to_rgb(colors).astype(np.int64)[:, None, :] - self.palette_rgb[None, :, :]).sum(axis=2).ravel()
        rows, places, count = texels.astype(np.int64) * len(self.palette), lain[0], h * w * 3
        # A texture's lines summed eighth by eighth (every 8th line, from line 0, then 1, ...): a sum so far
        # is no more than its whole, so a texture already past MATCH_MAX, or past the whole sum of one
        # (the nearest after the first eighth), can't be the answer, nor be one of equals; the rest go on.
        alive, sofar, least = np.arange(len(places)), np.zeros(len(places), np.int64), None
        for first in range(8):
            sofar[alive] += diff[rows[first::8] + places[alive, first::8]].sum(axis=(1, 2))
            alive = alive[sofar[alive] / count <= MATCH_MAX]
            if least is None and len(alive):
                lead = alive[np.argmin(sofar[alive])]
                least = int(diff[rows + places[lead]].sum())
            if least is not None:
                alive = alive[sofar[alive] <= least]
        if not len(alive):
            return None
        k = int(alive[np.argmin(sofar[alive])])
        return (float(sofar[k] / count),) + self.which[(h, w)][k]

    # --- objects, sprites, inventory items: the Saturn's texels in the PlayStation's colours ---

    def lying(self, h, w):
        """The PlayStation's textures that can lie h x w (by_size[(w, h)]), in each of the 8 ways
        (orientations) that is h x w, in that order, stacked (n x h x w): each texel's colour as its
        place in palette, and as its first index in its own table (the colours told apart as
        same_layout does); each one's texture (its place in the last two, n); and of each texture, its
        texels not colour 0, how many of them in each channel are at each level or below (textures x
        3 x 32), and how many they are."""
        key = (h, w)
        if key not in self.lain:
            places, ids, which, texture, below, drawn = [], [], [], [], [], []
            for cand, ccolors, rgb in self.by_size.get((w, h), ()):
                place = np.array([self.palette_of[c] for c in ccolors], np.int32)
                first = np.array([ccolors.index(c) for c in ccolors], np.uint8)
                lies = [(o, texels) for o, texels in enumerate(orientations(cand)) if texels.shape == (h, w)]
                if not lies:
                    continue
                # its texels not colour 0, how many in each channel are at each level or below: the same
                # however it lies
                seen = self.palette_rgb[place[cand]][np.array(ccolors)[cand] != 0]
                below.append(np.cumsum([np.bincount(seen[:, ch], minlength=32) for ch in range(3)], axis=1))
                drawn.append(len(seen))
                for o, texels in lies:
                    places.append(place[texels])
                    ids.append(first[texels])
                    which.append((cand, ccolors, o))
                    texture.append(len(below) - 1)
            self.lain[key] = (np.stack(places), np.stack(ids), np.array(texture), np.array(below), np.array(drawn))                 if places else None
            self.which[key] = which
        return self.lain[key]

    def near(self, texels, colors, variant):
        """The PlayStation picture that is a Saturn tile's drawing (same_layout), of those near it in
        colour: its 15-bit colours texel for texel and which texels count (drawn on both), or None.
        A Saturn tile is as wide as the next 8; a triangle's variant ends each line in colour 15.
        Of equals the first in the order widest first, then by_size's, then orientations'."""
        key = (texels.tobytes(), texels.shape, tuple(colors), bool(variant))
        if key not in self.found:
            self.found[key] = self.nearest(texels, colors, variant)
        return self.found[key]

    def nearest(self, texels, colors, variant):
        h, w = texels.shape
        # A texel counts where the Saturn's is drawn and the PlayStation's isn't colour 0, and differs
        # from it by its channels' differences: both by the Saturn's index and the PlayStation's
        # colour, a table of them (16 x palette), the difference in the low 32 bits, 1 above if it counts.
        solid = (np.array(colors) & 0x8000) != 0
        if variant:
            solid[15] = False
        counts = solid[:, None] & (self.palette != 0)[None, :]
        diff = np.abs(texart.to_rgb(colors).astype(np.int64)[:, None, :] - self.palette_rgb[None, :, :]).sum(axis=2)
        table = np.where(counts, diff + (1 << 32), 0).ravel()
        counts = counts.ravel()
        rows = texels.astype(np.int32) * len(self.palette)
        # With every texel of the tile drawn, a PlayStation texture's texels not colour 0 are the ones that
        # count, and lie each on a texel of the tile: in each channel their differences add up to no less
        # than moving their levels onto the tile's, at the least (each of them to a texel of its own). At
        # each step between two levels that moves the more of theirs at or below it than the tile has, or
        # of theirs above it than the tile has. A texture that can't come within MATCH_MAX even so is passed.
        whole = bool(solid[texels].all())
        levels = texart.to_rgb(colors).astype(np.int64)[texels]
        best = None
        for cw in range(w, max(w - 8, 0), -1):
            lain = self.lying(h, cw)
            if lain is None:
                continue
            places, ids, texture, below, drawn = lain
            if whole:
                ours = np.cumsum([np.bincount(levels[:, :cw, ch].ravel(), minlength=32) for ch in range(3)], axis=1)
                least = (np.maximum(below - ours, 0) + np.maximum((drawn[:, None, None] - below) - (h * cw - ours), 0)).sum(axis=(1, 2))
                with np.errstate(divide="ignore", invalid="ignore"):
                    passed = (drawn < 16) | (least / (drawn * 3) > MATCH_MAX)
                tried = np.flatnonzero(~passed[texture])
            else:
                tried = np.arange(len(places))
            at = rows[:, :cw] + places[tried]
            total = table[at].sum(axis=(1, 2))
            n, sums = total >> 32, total & 0xFFFFFFFF
            near = np.flatnonzero(n >= 16)
            # the mean channel difference over the texels that count, from exact sums as a mean of them is
            d = sums[near].astype(np.float64) / (n[near] * 3)
            near, d = near[d <= MATCH_MAX], d[d <= MATCH_MAX]
            if not len(near):
                continue
            masks = counts[at[near]]
            scores = same_layouts(texels[:, :cw], ids[tried[near]], masks, n[near])
            for i, k in enumerate(tried[near]):
                if best is None or (scores[i], -d[i]) > (best[0], -best[1]):
                    best = (scores[i], d[i], self.palette[places[k]], masks[i])
        if best is None or best[0] < LAYOUT_MIN:
            return None
        return best[2], best[3]


LAYOUT_MIN = 0.9    # the share of texels that must pair off, a Saturn colour with a PlayStation one


def same_layout(ours, theirs):
    """How far two pictures are one drawing in two sets of colours: the share of texels whose Saturn
    colour index lies on the PlayStation colour it mostly lies on, or the share whose PlayStation
    colour lies under the Saturn index it mostly lies under, whichever is less. A plain picture laid
    over a patterned one of like colours fails the second, where their mean colours agree."""
    values, ids = np.unique(theirs, return_inverse=True)
    joint = np.zeros((16, len(values)), np.int64)
    np.add.at(joint, (ours, ids), 1)
    return min(joint.max(axis=1).sum(), joint.max(axis=0).sum()) / len(ours)


def same_layouts(ours, theirs, masks, counts):
    """same_layout of one Saturn picture (h x w colour indices) against n PlayStation ones at once,
    each given as its colours' first indices in its table (n x h x w), over the texels its mask
    (n x h x w) counts, counts[i] of them."""
    n = len(theirs)
    keys = (np.arange(n, dtype=np.int64)[:, None, None] * 256 + ours.astype(np.int64) * 16 + theirs)[masks]
    joint = np.bincount(keys, minlength=n * 256).reshape(n, 16, 16)
    return np.minimum(joint.max(axis=2).sum(axis=1), joint.max(axis=1).sum(axis=1)) / counts


def scaled(c):
    """A Saturn colour as the PlayStation would have it by the levels' rule of thumb: the Saturn's
    channels are the PlayStation's times 0.9."""
    return 0x8000 | sum(min(31, round(((c >> s) & 31) / 0.9)) << s for s in (0, 5, 10))


SAME_DRAWING = 0.9      # laid()'s share from which the PlayStation's picture is the Saturn's drawing


def object_faces_there(lvl, psx):
    """Per object texture of the Saturn's, how many faces of its models and statics have each of the PlayStation's
    object textures on the same corners of the same mesh: {texture: Counter}; those drawn see-through; and those
    drawn by a trimmed triangle, whose colour 15 ends a line."""
    ours, theirs = trsat.meshes(lvl, edited=False), trpsx.meshes(psx)
    models = {m["type"]: m for m in psx.models}
    statics = {s["id"]: s for s in psx.static_meshes}
    pairs = {(m["start"] + k, models[m["type"]]["start"] + k) for m in lvl.models if m["type"] in models
             for k in range(min(m["count"], models[m["type"]]["count"]))}
    pairs |= {(s["mesh"], statics[s["id"]]["mesh"]) for s in lvl.static_meshes if s["id"] in statics}
    there = collections.defaultdict(collections.Counter)
    clear, trimmed = set(), set()
    for i, j in sorted(pairs):
        a, b = ours[i], theirs[j]
        at = {frozenset(b.vertices[k] for k in v): t for v, t in b.triangles + b.quads}
        for kind, idx, flags in a.faces:
            if kind in (trsat.MESH_T_COLOR, trsat.MESH_R_COLOR):
                continue
            t = flags & 0x1FFF if kind == trsat.MESH_T_TEX_WHOLE else flags & 0xFFF if kind in trsat.MESH_TRIANGLES else flags >> 4
            if kind in (trsat.MESH_T_TEX_TRANSP, trsat.MESH_R_TRANSP, trsat.MESH_R_FLIP_TRANSP):
                clear.add(t)
            if kind in (trsat.MESH_T_TEX, trsat.MESH_T_TEX_TRANSP):
                trimmed.add(t)
            which = at.get(frozenset(a.vertices[k] for k in idx))
            if which is not None and which >= 256:      # the first 256 are plain colours
                there[t][which] += 1
    return there, clear, trimmed


def laid(psx, which, texels, colors, variant):
    """The PlayStation's object texture `which` on a Saturn object tile, laid the way nearest it in colour and
    brought to its size: (its 15-bit colours, the texels drawn on both, how far it is the same drawing), or None
    with too few of them."""
    t = psx.object_textures[which]
    x0, y0, x1, y1 = rect(t)
    rows = np.frombuffer(psx.tiles[t["tile"]], dtype=np.uint8).reshape(256, 128)[y0:y1]
    theirs = np.array(psx.cluts[t["clut"]])[np.stack([rows & 15, rows >> 4], axis=2).reshape(y1 - y0, 256)[:, x0:x1]]
    solid = (np.array(colors) & 0x8000) != 0
    if variant:
        solid[15] = False
    h, w = texels.shape
    ours = texart.to_rgb(colors)[texels].astype(int)
    best = None
    for o in orientations(theirs):
        o = o[np.arange(h) * o.shape[0] // h][:, np.arange(w) * o.shape[1] // w]
        mask = solid[texels] & (o != 0)
        if mask.sum() < 8:
            continue
        rgb = np.stack([(o >> s) & 31 for s in (0, 5, 10)], axis=2)
        d = float(np.abs(rgb - ours)[mask].mean())
        if best is None or d < best[0]:
            best = (d, o, mask)
    if best is None:
        return None
    _, o, mask = best
    return o & 0x7FFF, mask, same_layout(texels[mask], o[mask])


def recolour(ps1, data, textures, there=None):
    """A blob of the Saturn's 4-bit textures (objects', sprites' or inventory items') with every
    colour table the PlayStation's colours: textures is a list of groups (one texture's tiles, a
    triangle's variants among them), each tile (texel offset, w, h, table offset, variant). A table
    entry takes the PlayStation colour its texels lie on most; one whose tile found no picture, or
    that no texel uses, the colour its own group or the level gave the same Saturn colour, or
    scaled(). there: (the PlayStation's level, per group its object texture on the same faces or None, the groups
    drawn see-through, those drawn by a trimmed triangle): where that picture is the same drawing, its colours
    come first; where it is another, a tile that no trimmed triangle draws takes the picture itself. Returns the new blob and (tiles matched, tiles)."""
    out = bytearray(data)
    level = {}      # Saturn colour -> {PlayStation colour: texels}
    found = []
    tiles = matched = 0
    for number, group in enumerate(textures):
        own = {}
        which = there[1][number] if there else None
        entries = []
        pictured = set()
        for pix, w, h, lut, variant in group:
            if pix in pictured:     # a texture's tile can stand among its variants again
                continue
            if not w or not h or pix + w * h // 2 > len(data) or lut + 32 > len(data):
                continue
            tiles += 1
            colors = struct.unpack_from(">16H", data, lut)
            texels = texart.texels_of(bytes(data[pix:pix + w * h // 2]), w, h)
            fit = {}
            placed = laid(there[0], which, texels, colors, variant) if which is not None else None
            if placed and placed[2] < SAME_DRAWING and not variant and number not in there[3]:
                own_picture = picture(there[0], which, texels, colors, number in there[2])
                if own_picture:
                    pictured.add(pix)
                    art = own_picture[0].astype(np.uint8)
                    out[pix:pix + w * h // 2] = (art[:, 0::2] << 4 | art[:, 1::2]).tobytes()
                    struct.pack_into(">16H", out, lut, *own_picture[1])
                    matched += 1
                    continue
            hit = placed[:2] if placed and placed[2] >= SAME_DRAWING else ps1.near(texels, colors, variant)
            if not hit and placed:
                hit = placed[:2]
            if hit:
                matched += 1
                theirs, mask = hit
                part = texels[:, :theirs.shape[1]]
                for i in np.unique(part[mask]):
                    values, counts = np.unique(theirs[mask & (part == i)], return_counts=True)
                    fit[int(i)] = int(values[counts.argmax()])
                    for v, n in zip(values, counts):
                        for book in (own, level):
                            book.setdefault(colors[i], {}).setdefault(int(v), 0)
                            book[colors[i]][int(v)] += int(n)
            entries.append((lut, colors, fit))
        found.append((own, entries))
    for own, entries in found:
        for lut, colors, fit in entries:
            table = []
            for i, c in enumerate(colors):
                if not c & 0x8000:
                    table.append(c)
                elif i in fit:
                    table.append(fit[i] | 0x8000)
                else:
                    book = own.get(c) or level.get(c)
                    table.append((max(book, key=book.get) | 0x8000) if book else scaled(c))
            struct.pack_into(">16H", out, lut, *table)
    return bytes(out), (matched, tiles)


def flat_colours(psx):
    """The PlayStation's 256 face colours: its first 256 object textures are single texels."""
    out = []
    for t in psx.object_textures[:256]:
        u, v = t["uv"][0]
        out.append(psx.cluts[t["clut"]][trpsx.texel(psx, t["tile"], u, v)] & 0x7FFF)
    return out


def flat(colours, c):
    """A Saturn face colour as the PlayStation's: of its face colours the one whose 0.9 is nearest,
    if any is within a level a channel; else scaled()."""
    rgb = np.array([(c >> s) & 31 for s in (0, 5, 10)])
    best = None
    for p in set(colours):
        d = np.abs(np.array([(p >> s) & 31 for s in (0, 5, 10)]) * 0.9 - rgb).max()
        if best is None or d < best[0]:
            best = (d, p)
    return (best[1] | (c & 0x8000)) if best and best[0] <= 1.0 else (scaled(c) & 0x7FFF) | (c & 0x8000)


def lit(c, light):
    """A 15-bit colour as the PlayStation's GPU draws it under vertex colour light (128: unchanged):
    each channel x light / 128, to the nearest level. A colour that isn't one (its top bit clear)
    stays, and all do with no light given."""
    if not c & 0x8000 or light is None:
        return c
    return 0x8000 | sum(min(31, (((c >> s) & 31) * light + 64) >> 7) << s for s in (0, 5, 10))


def lit_tables(data, tables, light):
    """A blob with the colour tables at the offsets given lit()."""
    out = bytearray(data)
    for lut in sorted(set(tables)):
        if lut + 32 <= len(out):
            struct.pack_into(">16H", out, lut, *[lit(c, light) for c in struct.unpack_from(">16H", out, lut)])
    return bytes(out)
