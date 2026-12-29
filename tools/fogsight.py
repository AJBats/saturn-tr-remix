"""What a level's fog line (saturn/render.cpp gFogLines) could hide, everywhere Lara can stand and not only where the bot
went: rays from a camera over every sector's floor and behind to every room face the PlayStation's fog still leaves lit past it,
through the open space the rooms' sectors give, with the level as it starts and with its rooms flipped.

    python -I tools/fogsight.py LEVEL [PS1DATA]

For each line: the places that lose something clearly lit (over CLEAR of 31) and the most pixels one of them loses, looking
straight at it. An upper bound: the space is a sector's floor to its ceiling, without the slopes, statics and doors that
stand in the way. Prints the worst places at the line --at, as tools/hwtest.sh's `at` spot takes them.
"""
import argparse
import collections
import os
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import trpsx  # noqa: E402

WALL = -127
FOCAL = 210
CLEAR = 3               # of 31, as picsoak's 24 of 255
LEAST = 8               # pixels
LINES = range(15360, 20480, 256)
HEIGHTS = (1024,)
STEP = 192
BEHIND = 1536           # the camera, behind her
SPOTS = (.06, .35, .65, .94)    # across a face, its corners almost: one may be lit alone
ORDER = sorted(range(1, 20480 // STEP + 1), key=lambda k: f'{k:07b}'[::-1])
CELL = np.array((1024, 256, 1024), np.float32)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('level')
    ap.add_argument('data', nargs='?', default=os.path.join(ROOT, 'external_resources/ps1/files/files/PSXDATA'))
    ap.add_argument('--at', type=int, default=17408)
    a = ap.parse_args()
    lvl = trpsx.load(a.data, a.level)
    tiles = [np.stack([np.frombuffer(t, np.uint8) & 15, np.frombuffer(t, np.uint8) >> 4], axis=1).reshape(256, 256)
             for t in lvl.tiles]

    def top(t):
        """the brightest channel of a texture's texels but the rarest hundredth, of 31"""
        info = lvl.object_textures[t]
        x0, y0, x1, y1 = trpsx.texture_rect(info)
        n = np.bincount(tiles[info['tile']][y0:y1, x0:x1].ravel(), minlength=16).astype(float)
        pal = np.array(lvl.cluts[info['clut']])
        n[pal == 0] = 0
        m = np.maximum(np.maximum(pal & 31, pal >> 5 & 31), pal >> 10 & 31)
        o = np.argsort(-m)
        c = np.cumsum(n[o]) / max(1, n.sum())
        return int(m[o][np.argmax(c >= .01)])
    tops, pts = {}, []          # x y z, normal, light, top, area, room
    spots = [(u, v) for u in SPOTS for v in SPOTS]
    for i, r in enumerate(lvl.rooms):
        for q in list(r.quads) + list(r.triangles):
            k = len(q) - 1
            t = q[k]
            if t >= len(lvl.object_textures):
                continue
            tp = max(1, tops[t] if t in tops else tops.setdefault(t, top(t)))
            v = np.array([[r.vertices[c][0] + r.x, r.vertices[c][1], r.vertices[c][2] + r.z, r.vertices[c][3]]
                          for c in q[:k]], float)
            if 12288 + 32 * (v[:, 3].max() - 128 * CLEAR / tp) <= LINES[0]:
                continue
            if k == 3:
                v = np.vstack([v, v[2]])
            n = np.cross(v[2, :3] - v[0, :3], v[3, :3] - v[1, :3]) / 2
            area = np.linalg.norm(n)
            if area < 1:
                continue
            for u, w in spots:
                p = (v[0] * (1 - u) + v[1] * u) * (1 - w) + (v[3] * (1 - u) + v[2] * u) * w
                pts.append((*p[:3], *(n / area), p[3], tp, area / len(spots), i))
    pts = np.array(pts, np.float32)
    reach = 12288 + 32 * (pts[:, 6] - 128 * CLEAR / pts[:, 7])
    pts, reach = pts[reach > LINES[0]], reach[reach > LINES[0]]
    alternates = {r.alternate for r in lvl.rooms if r.alternate >= 0}
    worst = {}
    for flipped in (False, True):
        if flipped and not alternates:
            continue
        cells = collections.defaultdict(list)
        for i, r in enumerate(lvl.rooms):
            if (r.alternate >= 0 and flipped) or (i in alternates and not flipped):
                continue
            for x in range(r.x_sectors):
                for z in range(r.z_sectors):
                    _, _, _, floor, _, ceil = r.sectors[x * r.z_sectors + z]
                    if WALL in (floor, ceil) or floor <= ceil:
                        continue
                    cells[r.x // 1024 + x, r.z // 1024 + z].append((ceil, floor, i))
        keys = np.array(list(cells))
        lo = np.array([keys[:, 0].min(), min(c[0] for v in cells.values() for c in v), keys[:, 1].min()])
        hi = np.array([keys[:, 0].max(), max(c[1] for v in cells.values() for c in v), keys[:, 1].max()])
        space = np.zeros(hi - lo + 2, bool)
        for (x, z), v in cells.items():
            for c, f, _ in v:
                space[x - lo[0], c - lo[1]:f - lo[1], z - lo[2]] = True
        cams, homes = [], []
        for (x, z), v in cells.items():
            for c, f, i in v:
                solid = not any(c2 == f for c2, _, _ in v)      # a floor to stand on, not a portal down
                for h in HEIGHTS:
                    if solid and f * 256 - h > c * 256 + 64:
                        cams.append((x * 1024 + 512, f * 256 - h, z * 1024 + 512))
                        homes.append((i, f * 256))
        cams = np.array(cams, np.float32)
        here = np.isin(pts[:, 9], list({i for v in cells.values() for _, _, i in v}))
        P, R = pts[here], reach[here]
        lost = np.zeros((len(cams), len(LINES)))
        toward = np.zeros((len(cams), 3))
        for s in range(0, len(cams), 64):
            d = cams[s:s + 64, None] - P[None, :, :3]
            # the camera stands behind her, away from what it looks at, as far as the space is open there
            flat = d * np.array((1, 0, 1), np.float32)
            flat /= np.linalg.norm(flat, axis=2)[..., None] + 1
            back = np.zeros(d.shape[:2], np.float32)
            clear = np.ones(d.shape[:2], bool)
            for b in range(256, BEHIND + 1, 256):
                g = np.floor((cams[s:s + 64, None] + flat * b) / CELL).astype(int) - lo
                clear &= ((g >= 0) & (g < space.shape)).all(2)
                g = np.clip(g, 0, np.array(space.shape) - 1)
                clear &= space[g[..., 0], g[..., 1], g[..., 2]]
                back[clear] = b
            d = d + flat * back[..., None]
            r = np.linalg.norm(d, axis=2)
            ci, pi = np.nonzero((r > LINES[0]) & (r < R))
            for b in range(0, len(ci), 100000):
                c, p = ci[b:b + 100000], pi[b:b + 100000]
                dd, rr = d[c, p], r[c, p]
                face = np.einsum('ij,ij->i', dd, P[p, 3:6]) / rr
                good = np.abs(face) > .02
                c, p, dd, rr, face = c[good], p[good], dd[good], rr[good], np.abs(face[good])
                for k in ORDER:     # from a step off the face; the middle first, where most rays end
                    q = P[p, :3] + dd * (np.minimum(k * STEP / rr, 1))[:, None]
                    g = np.floor(q / CELL).astype(int) - lo
                    inside = ((g >= 0) & (g < space.shape)).all(1)
                    g[~inside] = 0
                    on = inside & space[g[:, 0], g[:, 1], g[:, 2]]
                    c, p, dd, rr, face = c[on], p[on], dd[on], rr[on], face[on]
                    if not len(c):
                        break
                px = P[p, 8] * face * (FOCAL / rr) ** 2
                for n, line in enumerate(LINES):
                    on = rr > line
                    np.add.at(lost[:, n], s + c[on], px[on])
                on = rr > a.at
                np.add.at(toward, s + c[on], -dd[on] * px[on, None])
        print(f'{a.level}{" flipped" if flipped else ""}: {len(cams) // len(HEIGHTS)} places; line: places losing {LEAST} px'
              f' or more, the most px: ' +
              ', '.join(f'{line}: {(lost[:, n] >= LEAST).sum()} {lost[:, n].max():.0f}' for n, line in enumerate(LINES)))
        n = list(LINES).index(a.at)
        seen = set()
        for c in np.argsort(-lost[:, n])[:4000]:
            if lost[c, n] < LEAST or len(seen) >= 6:
                break
            room, floor = homes[c]
            if room in seen:
                continue
            seen.add(room)
            yaw = int(np.arctan2(toward[c, 0], toward[c, 2]) / (2 * np.pi) * 65536) & 0xFFFF
            print(f'    {lost[c, n]:.0f} px past {a.at} from {room}@{cams[c, 0]:.0f}:{floor}:{cams[c, 2]:.0f} yaw 0x{yaw:04X},'
                  f' the camera {floor - cams[c, 1]:.0f} up')


main()
