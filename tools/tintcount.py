"""tintcount.py: per level, what per-channel curves (the tint, OPEN_ISSUES 398) would cost in shade tables.

For each room texture: its grey curve as the game makes it (planepack.rebase_curve), and that curve split by
channel (each channel's mean falls by the luma's share; a lean to a blue grey moves blue alone, cool 0.25 by
default; green rounds to the side that keeps green over red nearest the texture's own, as levelcurves.html's
Tint does). Counts distinct grey curves, distinct split curves, and both merged within 1 and 2 steps per
channel (a texture takes the first table, most used first, whose every entry is that close), at 256 bytes a
table (FINE_LIGHT quarters, 128 entries). The game also keeps apart tables whose picks differ (render.cpp
rebaseInit), so its own count runs a few above the grey curves.

usage: python tools/tintcount.py <DATA dir> <PSXDATA dir> [cool] [LEVEL ...]
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.update(PS1_LIGHTING="1", PS1_PALETTE="1", CRUNCH_LAB="1", NO_HAND_CURVES="1")
import numpy as np  # noqa: E402
import trsat  # noqa: E402
import trpsx  # noqa: E402
import pack_level  # noqa: E402
import planepack  # noqa: E402
import levelcurves  # noqa: E402
from texart import LUM  # noqa: E402

LEVELS = ['LEVEL2', 'LEVEL3A', 'LEVEL3B', 'LEVEL4', 'LEVEL5', 'LEVEL6', 'LEVEL7A', 'LEVEL7B', 'LEVEL8A', 'LEVEL8B',
          'LEVEL8C', 'LEVEL10A', 'LEVEL10B', 'LEVEL10C']
COOL = np.array([0.85, 0.95, 1.25]) / float(np.array([0.85, 0.95, 1.25]) @ LUM)
BASE = planepack.PS1_BASE


def split_curve(rgb, curve, cool):
    """The grey curve's steps at each light split into red, green and blue for a texture of these texels."""
    base = rgb.mean(axis=0)
    lum = float(base @ LUM)
    out = [[0] * (BASE + 1) for _ in range(3)]
    for light in range(BASE + 1):
        d = curve[light]
        share = float((np.maximum(rgb - d, 0) @ LUM).mean() / max((rgb @ LUM).mean(), 1e-9))
        a = cool * (1 - share)
        target = share * ((1 - a) * base + a * lum * COOL)
        target[:2] = share * base[:2]
        exact = [0.0] * 3
        for c in range(3):
            lo, hi = -15.0, 31.0
            for _ in range(30):
                mid = (lo + hi) / 2
                if np.maximum(rgb[:, c] - mid, 0).mean() > target[c]:
                    lo = mid
                else:
                    hi = mid
            exact[c] = hi
            out[c][light] = round(hi)
        if base[0] > 0 and base[1] > 0:
            red = np.maximum(rgb[:, 0] - out[0][light], 0).mean()
            want = base[1] / base[0]
            best = None
            for g in (int(np.floor(exact[1])), int(np.ceil(exact[1]))):
                green = np.maximum(rgb[:, 1] - g, 0).mean()
                err = green if red <= 0 else (99.0 if green <= 0 else abs(np.log((green / red) / want)))
                if best is None or err < best[0] - 1e-9 or (abs(err - best[0]) <= 1e-9 and g > best[1]):
                    best = (err, g)
            out[1][light] = best[1]
    return tuple(tuple(c) for c in out)


def merged(curves, tol):
    """Tables left when each curve takes the first kept one within tol steps everywhere, most used first."""
    reps = []
    for c, n in sorted(curves.items(), key=lambda x: -x[1]):
        a = np.array(c)
        if not any(np.abs(a - r).max() <= tol for r in reps):
            reps.append(a)
    return len(reps)


def main():
    data_dir, psx_dir = sys.argv[1:3]
    rest = sys.argv[3:]
    cool = float(rest.pop(0)) if rest and not rest[0].startswith('LEVEL') else 0.25
    kb = lambda n: n * 256 / 1024
    for name in rest or LEVELS:
        lvl, psx = trsat.load(data_dir, name), trpsx.load(psx_dir, name)
        pack_level.ps1_light(lvl, psx)
        table = pack_level.TextureTable(lvl)
        table.ps1_art(psx)
        table.room_art()
        used = {q[4] for r in lvl.rooms for q in r.quads} | {t[3] for r in lvl.rooms for t in r.triangles}
        grey, split = {}, {}
        for t in sorted(used):
            pix, cols = table.sources[t][:2]
            rt = lvl.room_textures[t]
            tx = levelcurves.texels_of(bytes(pix), rt["w"] * 2, rt["h"] * 2).ravel()
            g = tuple(planepack.rebase_curve(cols, np.bincount(tx, minlength=16).tolist()))
            grey[g] = grey.get(g, 0) + 1
            rgb = np.array([[(cols[c] >> s) & 31 for s in (0, 5, 10)] for c in tx], dtype=np.float64)
            sp = split_curve(rgb, g, cool)
            split[sp] = split.get(sp, 0) + 1
        print(f'{name:9} textures {sum(grey.values()):4} | grey curves {len(grey):4} (1 step {merged(grey, 1):3}, '
              f'2 steps {merged(grey, 2):3}) | split curves {len(split):4} = {kb(len(split)):4.1f} KB (1 step '
              f'{merged(split, 1):3} = {kb(merged(split, 1)):4.1f} KB, 2 steps {merged(split, 2):3} = '
              f'{kb(merged(split, 2)):4.1f} KB)', flush=True)


if __name__ == '__main__':
    main()
