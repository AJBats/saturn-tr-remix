"""The PlayStation's room textures for the Saturn's (a lighting study:
PS1_ART=1 to tools/pack_level.py).

Both discs hold the same room textures at the same size, each 4-bit in 16
colours of its own; the Saturn's are about a tenth darker and reduced to
their 16 colours separately. A Saturn texture's PlayStation one is found by
picture: of the PlayStation's textures of its size, in the 8 ways one can
lie, the nearest.
"""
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
        for t in psx.object_textures:
            x0, y0, x1, y1 = trpsx.texture_rect(t)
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
