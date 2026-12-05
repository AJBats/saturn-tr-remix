"""Two builds' pictures of one replay, tick by tick (tools/replaycheck.py
--pictures in each build's folder).

    python -I tools/replaypics.py BUILD_A BUILD_B [--out DIR]

A tick's pictures are the PICTURE_RUN vertical blanks from the one the tick
showed up in. The two builds need not show a frame at the same vertical
blank, so each tick's pictures are matched every way round and the pair
nearest alike counts: the number of pixels that differ between them. A tick
whose nearest pair still differs gets a picture in DIR: A, B, and the
differing pixels in white.
"""
import argparse
import glob
import os
import re

import numpy as np
from PIL import Image


def pictures(build):
    """tick: its pictures' paths, in vertical blank order."""
    out = {}
    for path in sorted(glob.glob(os.path.join(build, 'replaycheck_pictures', 'tick_*_*.png'))):
        tick = int(re.search(r'tick_(\d+)_', os.path.basename(path)).group(1))
        out.setdefault(tick, []).append(path)
    return out


def load(path):
    return np.asarray(Image.open(path).convert('RGB'), np.int16)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('a')
    ap.add_argument('b')
    ap.add_argument('--out', help='pictures of the ticks that differ (default: BUILD_B/replaypics)')
    a = ap.parse_args()
    out = a.out or os.path.join(a.b, 'replaypics')
    pa, pb = pictures(a.a), pictures(a.b)
    ticks = sorted(set(pa) & set(pb))
    if not ticks:
        raise SystemExit('no tick has pictures in both')
    alike = 0
    differ = []
    for tick in ticks:
        ia = [load(p) for p in pa[tick]]
        ib = [load(p) for p in pb[tick]]
        best = None
        for x in ia:
            for y in ib:
                d = (x != y).any(axis=2)
                n = int(d.sum())
                if best is None or n < best[0]:
                    best = (n, x, y, d)
            if best[0] == 0:
                break
        if best[0] == 0:
            alike += 1
            continue
        n, x, y, d = best
        ys, xs = np.nonzero(d)
        worst = int(np.abs(x - y).max())
        differ.append((tick, n, xs.min(), ys.min(), xs.max(), ys.max(), worst))
        os.makedirs(out, exist_ok=True)
        mask = np.repeat((d * 255).astype(np.uint8)[:, :, None], 3, axis=2)
        row = np.concatenate([x.astype(np.uint8), y.astype(np.uint8), mask], axis=1)
        Image.fromarray(row).save(os.path.join(out, f'tick_{tick:07}.png'))
    print(f'{len(ticks)} ticks with pictures in both; {alike} have a pair alike to the pixel; {len(differ)} differ')
    for tick, n, x0, y0, x1, y1, worst in differ:
        print(f'  tick {tick:7}: {n:6} pixels differ, within {x0},{y0} to {x1},{y1}; largest step in a channel {worst}')
    if differ:
        print(f'pictures (A, B, the differing pixels): {out}')


if __name__ == '__main__':
    main()
