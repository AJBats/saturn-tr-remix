"""A page of one frame's room faces in 3D, by what became of each: drawn, or worked on and left out, and why.

    python tools/wasted_view.py BUILD STATE.mc0 OUT.html [--far 17408] [--title TEXT]

The state is loaded in a private Mednafen, a few frames run, and the frame's rooms read as the renderer has them
(rooms.cpp gJobs): their points, faces, portal windows and matrices. The game's wireframe shows only what reached
VDP1's list; this shows the rest. No library: the page works from the file alone.
"""
import argparse
import json
import os
import struct
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import capture as cap  # noqa: E402

NEAR = 64
DRAWN, AWAY, OFF, PAST = range(4)


def frame(build, state):
    m = cap.Mednafen(f'{build}/disc/tomb.cue', 'wasted', fast=True, life=300)
    try:
        m.send(f'load_state {os.path.abspath(state).replace(os.sep, "/")}', 'load_state', 60)
        m.send('frame_advance 7', 'done frame_advance', 60)
        return m.read(0x00200000, 0x100000), m.read(0x06000000, 0x100000)
    finally:
        m.quit()


def rooms(build, low, high, far):
    syms = cap.symbols(f'{build}/0MAIN.elf')

    def at(name, size=None):
        return next(a for a, s in syms[name] if size is None or s == size)
    mem = cap.Memory(low, high)
    jobs = at('__ZN6renderL5gJobsE', 0x3800)
    s = mem.unpack('>i', at('__ZN6renderL9gFrameSetE'))[0]
    out = []
    for i in range(mem.unpack('>2i', at('__ZN6renderL10gJobCountsE'))[s]):
        a = jobs + s * 0x1C00 + i * 112
        q, t, p, _ = mem.unpack('>4I', a)
        nq, nt = mem.unpack('>2H', a + 16)
        mm = np.array(mem.unpack('>9h', a + 44), float).reshape(3, 3)
        tr = np.array(mem.unpack('>3i', a + 64), float)
        clip = mem.unpack('>4i', a + 76)
        nv, room = mem.unpack('>2H', a + 104)
        P = np.frombuffer(mem.bytes(p, 4 * nv), np.uint8).reshape(-1, 4).astype(float)
        V = (tr + 4 * P[:, :3] @ mm.T) / 256        # x and y at 256 to the frame's focal length, z true
        x0, y0, x1, y1 = clip
        x, y, z = V.T
        fl = ((256 * x < (x0 - 176) * z) * 1 | (256 * x > (x1 - 175) * z) * 2 | (256 * y < (y0 - 112) * z) * 4 |
              (256 * y > (y1 - 111) * z) * 8 | (z < NEAR) * 16)
        F = []
        for base, cnt, tri in ((q, nq, 0), (t, nt, 1)):
            for k in range(cnt):
                ix = [w >> 3 for w in mem.unpack('>4H', base + 12 * k + 4)]
                F.append(ix[:3] if tri else ix)
        use = [set() for _ in range(nv)]
        kinds = []
        for ix in F:
            A, B, C = V[ix[0]], V[ix[1]], V[ix[2]]
            front = A @ np.cross(B - A, C - A) > 0
            land = np.bitwise_and.reduce(fl[ix])
            kind = AWAY if not front else OFF if land else PAST if (z[ix] >= far).any() else DRAWN
            kinds.append(kind)
            for j in ix:
                use[j].add(kind)
        # a vertex that no drawn face has: for its faces' reason, off the window before past the line before away
        why = [DRAWN if DRAWN in u else OFF if OFF in u else PAST if PAST in u else AWAY for u in use]
        # to the world's axes, the camera at the origin: the matrix's rows are the view's axes, x and y scaled
        norm = np.linalg.norm(mm, axis=1)
        W = (V / (norm / norm[2])) @ (mm / norm[:, None])
        out.append(dict(room=room, clip=clip, pts=np.round(W).astype(int).tolist(), faces=F, kinds=kinds, why=why,
                        light=(P[:, 3]).astype(int).tolist(), axes=(mm / norm[:, None]).tolist(),
                        scale=float(norm[0] / norm[2]), z=[float(z.min()), float(z.max())]))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('build'), ap.add_argument('state'), ap.add_argument('out')
    ap.add_argument('--far', type=int, default=20480)
    ap.add_argument('--title', default='What the frame works on')
    ap.add_argument('--frame', help='a pickled (low, high) work RAM pair instead of running the state')
    a = ap.parse_args()
    if a.frame:
        import pickle
        low, high = pickle.load(open(a.frame, 'rb'))[-1]
    else:
        low, high = frame(a.build, a.state)
    R = rooms(a.build, low, high, a.far)
    totals = dict(faces=[sum(r['kinds'].count(k) for r in R) for k in range(4)],
                  points=[sum(r['why'].count(k) for r in R) for k in range(4)])
    page = open(os.path.join(ROOT, 'tools', 'wasted_view.html'), encoding='utf-8').read()
    data = json.dumps(dict(title=a.title, far=a.far, rooms=R, totals=totals), separators=(',', ':'))
    with open(a.out, 'w', encoding='utf-8', newline='\n') as f:
        f.write(page.replace('/*DATA*/null', data).replace('<!--TITLE-->', a.title))
    print(f'{a.out}: {len(R)} rooms; faces drawn, away, off, past {totals["faces"]}; vertices {totals["points"]}')


if __name__ == '__main__':
    main()
