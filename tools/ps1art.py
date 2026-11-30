"""The PlayStation's room textures for the Saturn's (a lighting study:
PS1_ART=1 to tools/pack_level.py).

Both discs hold the same room textures at the same size, each 4-bit in 16
colours of its own; the Saturn's are about a tenth darker and reduced to
their 16 colours separately. A Saturn texture's PlayStation one is found by
picture: of the PlayStation's textures of its size, in the 8 ways one can
lie, the nearest.
"""
import os
import struct

import numpy as np

import texart
import trpsx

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


class Ps1Textures:
    def __init__(self, psx):
        self.by_size = {}   # (w, h) -> [(texels, colours, rgb)]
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

    def match(self, texels, colors, transparent):
        """The PlayStation texture nearest the Saturn one given, as the
        Saturn holds one: (texels, colours, mean difference), colour 0 the
        see-through one. None if nothing is near, or it can't be held so."""
        want = texart.to_rgb(colors)[texels]
        h, w = texels.shape
        best = None
        for cand, ccolors, rgb in self.by_size.get((w, h), ()):
            for o, turned in enumerate(orientations(rgb)):
                if turned.shape != want.shape:
                    continue
                d = float(np.abs(turned - want).mean())
                if best is None or d < best[0]:
                    best = (d, cand, ccolors, o)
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

    # --- objects, sprites, inventory items: the Saturn's texels in the PlayStation's colours ---

    def near(self, texels, colors, variant):
        """The PlayStation picture that is a Saturn tile's drawing (same_layout), of those near it in
        colour: its 15-bit colours texel for texel and which texels count (drawn on both), or None.
        A Saturn tile is as wide as the next 8; a triangle's variant ends each line in colour 15."""
        h, w = texels.shape
        table = np.array(colors)
        want = texart.to_rgb(colors)[texels]
        solid = (table[texels] & 0x8000) != 0
        if variant:
            solid &= texels != 15
        best = None
        for cw in range(w, max(w - 8, 0), -1):
            for cand, ccolors, rgb in self.by_size.get((cw, h), ()):
                for o, turned in enumerate(orientations(rgb)):
                    if turned.shape[:2] != (h, cw):
                        continue
                    theirs = np.array(ccolors)[orientations(cand)[o]]
                    mask = solid[:, :cw] & (theirs != 0)
                    if mask.sum() < 16:
                        continue
                    d = float(np.abs(turned - want[:, :cw])[mask].mean())
                    if d > MATCH_MAX:
                        continue
                    score = same_layout(texels[:, :cw][mask], theirs[mask])
                    if best is None or (score, -d) > (best[0], -best[1]):
                        best = (score, d, theirs, mask)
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


def scaled(c):
    """A Saturn colour as the PlayStation would have it by the levels' rule of thumb: the Saturn's
    channels are the PlayStation's times 0.9."""
    return 0x8000 | sum(min(31, round(((c >> s) & 31) / 0.9)) << s for s in (0, 5, 10))


def recolour(ps1, data, textures):
    """A blob of the Saturn's 4-bit textures (objects', sprites' or inventory items') with every
    colour table the PlayStation's colours: textures is a list of groups (one texture's tiles, a
    triangle's variants among them), each tile (texel offset, w, h, table offset, variant). A table
    entry takes the PlayStation colour its texels lie on most; one whose tile found no picture, or
    that no texel uses, the colour its own group or the level gave the same Saturn colour, or
    scaled(). Returns the new blob and (tiles matched, tiles)."""
    out = bytearray(data)
    level = {}      # Saturn colour -> {PlayStation colour: texels}
    found = []
    tiles = matched = 0
    for group in textures:
        own = {}
        entries = []
        for pix, w, h, lut, variant in group:
            if not w or not h or pix + w * h // 2 > len(data) or lut + 32 > len(data):
                continue
            tiles += 1
            colors = struct.unpack_from(">16H", data, lut)
            texels = texart.texels_of(bytes(data[pix:pix + w * h // 2]), w, h)
            fit = {}
            hit = ps1.near(texels, colors, variant)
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
    each channel x light / 128, rounded down: its dither averages half a level under the exact
    value, as rounding down does. A colour that isn't one (its top bit clear) stays."""
    if not c & 0x8000 or light is None:
        return c
    half = 64 if os.environ.get("BASE_ROUND") == "nearest" else 0     # BASE_ROUND=nearest: to the nearest level
    return 0x8000 | sum(min(31, (((c >> s) & 31) * light + half) >> 7) << s for s in (0, 5, 10))


def lit_tables(data, tables, light):
    """A blob with the colour tables at the offsets given lit()."""
    out = bytearray(data)
    for lut in sorted(set(tables)):
        if lut + 32 <= len(out):
            struct.pack_into(">16H", out, lut, *[lit(c, light) for c in struct.unpack_from(">16H", out, lut)])
    return bytes(out)
