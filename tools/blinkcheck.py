"""What is there for one frame and gone the next, or gone for one: a soak's runs of pictures looked through.

    python -I tools/perfsoak.py run DISC REPLAY NAME --pictures 450 --picture-run 12
    python -I tools/blinkcheck.py NAME [--replay REPLAY] [--level LEVEL4] [--least 2] [--sheets 40]

In each run of a tick's pictures (tools/perfsoak.py --pictures, a vertical blank apart) the frames shown are taken,
a repeated one once. A pixel blinks in frame b of a, b, c if they are alike there and it is far from every pixel within 6 of it in
both: a texture sliding by as the camera turns has its colours near. An 8 x 8 block counts with BLOCK of its pixels
blinking. What is meant to blink comes out too: gun flashes, fire, lightning,
the health bar: the sheets (build/blinkcheck/NAME/, worst first: a, b, c and the blocks marked) are for looking at.
"""
import argparse
import glob
import os
import re

import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FAR, ALIKE, BLOCK, STEPS = 24, 40, 32, (1, 2, 3)     # a channel's difference: blinking at least, alike at most; a block's pixels, of 64


def load(path):
    return np.asarray(Image.open(path).convert('RGB'), np.int16)


def spread(im, most):
    """Each pixel the most (or least) of those within sum(STEPS) of it."""
    for axis in (0, 1):
        for n in STEPS:
            pad = np.pad(im, [(n, n) if k == axis else (0, 0) for k in range(3)], 'edge')
            m = pad.shape[axis]
            im = most(im, most(pad.take(range(0, m - 2 * n), axis), pad.take(range(2 * n, m), axis)))
    return im


def blinking(a, b, c):
    px = np.abs(a - c).max(axis=2) <= ALIKE
    for near in (a, c):
        most, least = spread(near, np.maximum), spread(near, np.minimum)
        px &= np.maximum(b - most, least - b).max(axis=2) >= FAR
    h, w = px.shape[0] // 8 * 8, px.shape[1] // 8 * 8
    return px[:h, :w].reshape(h // 8, 8, w // 8, 8).sum(axis=(1, 3)) >= BLOCK


def look(paths, least):
    """The worst triple of a run: (blocks, block map, its three pictures), or None."""
    frames = []
    for p in paths:
        im = load(p)
        if not frames or im.shape != frames[-1].shape or (np.abs(im - frames[-1]) > 2).any():
            frames.append(im)
    worst = None
    for a, b, c in zip(frames, frames[1:], frames[2:]):
        if not a.shape == b.shape == c.shape:
            continue
        m = blinking(a, b, c)
        n = int(m.sum())
        if n >= least and (worst is None or n > worst[0]):
            worst = n, m, (a, b, c)
    return worst


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('name')
    ap.add_argument('--replay', help="the soak's: names the levels (its carries, tools/perfsoak.py)")
    ap.add_argument('--level')
    ap.add_argument('--least', type=int, default=2, help='blocks a run must have blinking')
    ap.add_argument('--sheets', type=int, default=40)
    ap.add_argument('--jobs', type=int, default=4)
    a = ap.parse_args()
    folder = os.path.join(ROOT, 'build', 'perfsoak', a.name)
    starts = [(0, 'LEVEL1')]
    if a.replay:
        carries = os.path.splitext(os.path.basename(a.replay))[0] + '.txt'
        for line in open(os.path.join(ROOT, 'build', 'perfsoak', 'carries', carries)):
            p = line.split()
            if p[0] == 'carry':
                starts.append((int(p[1]), p[2]))

    def level(tick):
        return max(s for s in starts if s[0] <= tick)

    runs = {}
    for path in glob.glob(os.path.join(folder, '**', 'tick_*_*.png'), recursive=True):
        tick, k = map(int, re.search(r'tick_(\d+)_(\d+)\.png$', path).groups())
        if a.level and level(tick)[1] != a.level:
            continue
        runs.setdefault((os.path.dirname(path), tick), []).append((k, path))
    from concurrent.futures import ThreadPoolExecutor
    keys = sorted(runs)
    with ThreadPoolExecutor(a.jobs) as ex:
        found = [(w, k) for w, k in zip(ex.map(lambda k: look([p for _, p in sorted(runs[k])], a.least), keys), keys) if w]
    found.sort(key=lambda f: -f[0][0])
    out = os.path.join(ROOT, 'build', 'blinkcheck', a.name)
    os.makedirs(out, exist_ok=True)
    print(f'{len(keys)} runs of pictures, {len(found)} with something blinking')
    for i, ((n, m, (x, y, z)), (_, tick)) in enumerate(found[:a.sheets]):
        rows, cols = np.nonzero(m)
        mark = (y // 3).astype(np.uint8)
        big = np.kron(m, np.ones((8, 8), bool))
        mark[:big.shape[0], :big.shape[1]][big] = y[:big.shape[0], :big.shape[1]][big]
        sheet = np.concatenate([v.astype(np.uint8) for v in (x, y, z)] + [mark], axis=1)
        Image.fromarray(sheet).save(os.path.join(out, f'{i:03}_tick_{tick:07}.png'))
        print(f'  {i:3}: {level(tick)[1]} tick {tick} ({tick - level(tick)[0]} in), {n} blocks, x {cols.min() * 8}..{cols.max() * 8 + 7} y {rows.min() * 8}..{rows.max() * 8 + 7}')


if __name__ == '__main__':
    main()
