"""Where a level has nothing to draw: rays from points all over every room, through its doorways, that meet no face.

Retail clears its frame, so a hole in a level is black there; ours draws over the frame before, so on a level whose frame
isn't erased (saturn/render.cpp gSceneSwept) a hole shows a hall of mirrors (OPEN_ISSUES.md 267, 442). pack_level.py's
mark_empty finds the rooms with nothing in them; this finds holes in rooms that have faces, those behind a door or a
trapdoor too: items and statics are left out, so whatever opens stands open. Both states of a flip map are swept.

    python -I tools/voidsweep.py [--json OUT] [LEVEL ...]     each hole: room, the side it leaves by, the sector, how
                                                              many rays found it, from which rooms, the items at it

Only a face turned to the ray stops it, as only those are drawn; one with see-through texels doesn't. A ray that passes the
back of a face isn't counted: it set out inside the rock. Whether a camera ever gets to where a hole shows isn't known here,
so look at one in the game before closing it. GAPS and BLACK_GAPS in pack_level.py are closed first.
"""
import functools
import json
import multiprocessing
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import trsat  # noqa: E402

LEVELS = ('GYM LEVEL1 LEVEL2 LEVEL3A LEVEL3B LEVEL4 LEVEL5 LEVEL6 LEVEL7A LEVEL7B LEVEL8A LEVEL8B LEVEL8C LEVEL10A '
          'LEVEL10B LEVEL10C').split()
WALL = -127
RAYS = int(os.environ.get('RAYS', '64'))           # from each point, turned its own way
HEIGHT = 1000       # over the floor on every other sector, as a chessboard, the camera's usual ...
UNDER_TOP = 150     # ... and on the others just under the ceiling, or lower down: a hole up a shaft is seen from below
REACH = 20 * 1024   # past the draw distance the walk fills black anyway
HOPS = 10
SEE_THROUGH = 0.02  # of a texture's texels open: a hole shows through it
IN_ROCK = 0.04      # of a point's rays meeting the back of a face first: the point is thrown out
CHUNK = 1500000     # rays x triangles at a time


def data_dir():
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    er = os.environ.get('ER') or os.path.join(root, 'external_resources')
    return os.path.join(er, 'disc', 'files', 'DATA')


class Solid:
    """A room's opaque faces and its portals, as triangles in world space."""

    def __init__(self, room, open_share):
        at = np.array([(room.x + v[0], v[1], room.z + v[2]) for v in room.vertices] or [(0, 0, 0)], np.float32)
        veils = [q for q in room.quads if q[5] and open_share(q[4]) >= SEE_THROUGH]
        self.veils = at[np.array([t for q in veils for t in ((q[0], q[1], q[2]), (q[0], q[2], q[3]))], int).reshape(-1, 3)]
        self.veil_texture = [q[4] for q in veils for _ in (0, 1)]
        tris = [t for q in room.quads if not (q[5] and open_share(q[4]) >= SEE_THROUGH) for t in ((q[0], q[1], q[2]), (q[0], q[2], q[3]))]
        tris += [t[:3] for t in room.triangles]
        self.faces = at[np.array(tris, int).reshape(-1, 3)]
        doors, to = [], []
        for target, normal, corners in room.portals:
            c = [(room.x + x, y, room.z + z) for x, y, z in corners]
            for t in ((c[0], c[1], c[2]), (c[0], c[2], c[3])):
                n = np.cross(np.subtract(t[1], t[0]), np.subtract(t[2], t[0]))
                # wound as faces are: seen by a ray going against the portal's normal
                doors.append(t if np.dot(n, normal) < 0 else (t[0], t[2], t[1]))
                to.append(target)
        self.doors = np.array(doors, np.float32).reshape(-1, 3, 3)
        self.to = np.array(to, int)
        self.low = (room.x + 1024, room.y_top, room.z + 1024)
        self.high = (room.x + (room.x_sectors - 1) * 1024, room.y_bottom, room.z + (room.z_sectors - 1) * 1024)


def nearest(origin, way, start, tris, slack, side=1):
    """For each ray, the distance to the first triangle turned to it (side -1: away from it) past start, and which
    (inf, -1: none)."""
    best = np.full(len(origin), np.inf, np.float32)
    which = np.full(len(origin), -1)
    if not len(tris):
        return best, which
    origin, tris = origin - tris[0, 0], tris - tris[0, 0]       # near zero, for the precision
    a, e1, e2 = tris[:, 0], tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0]
    n = np.cross(e1, e2)
    step = max(1, CHUNK // len(tris))
    for k in range(0, len(origin), step):
        o, d = origin[k:k + step], way[k:k + step]
        facing = d @ n.T
        with np.errstate(all='ignore'):
            # t = (a - o).n / d.n; then the crossing's place by the two edges
            t = ((a * n).sum(1) - o @ n.T) / facing
            m = np.cross(o[:, None], d[:, None])            # the ray's moment: d.(o x p) for each edge's side
            c1 = np.cross(a, e1)
            c2 = np.cross(a, e2)
            # o + td = a + u e1 + v e2 : u = d.((o - a) x e2) / d.n and v = -d.((o - a) x e1) / d.n
            m = m[:, 0]
            u = (-(m @ e2.T) - d @ c2.T) / facing
            v = ((m @ e1.T) + d @ c1.T) / facing
            ok = (facing * side > 0) & (t > start[k:k + step, None] - 1) & (u >= -slack) & (v >= -slack) & (u + v <= 1 + slack)
        t = np.where(ok, t, np.inf)
        w = t.argmin(1)
        best[k:k + step] = t[np.arange(len(o)), w]
        which[k:k + step] = np.where(np.isfinite(best[k:k + step]), w, -1)
    return best, which


def points(room):
    out = []
    for sx in range(1, room.x_sectors - 1):
        for sz in range(1, room.z_sectors - 1):
            _, _, _, floor, _, ceiling = room.sectors[sx * room.z_sectors + sz]
            if WALL in (floor, ceiling) or ceiling >= floor:
                continue
            floor, ceiling = floor * 256, ceiling * 256
            y = ceiling + UNDER_TOP if (sx + sz) & 1 else max(ceiling + UNDER_TOP, floor - HEIGHT)
            if y < floor:
                out.append((room.x + sx * 1024 + 500, y, room.z + sz * 1024 + 530))
    return np.array(out, np.float32).reshape(-1, 3)


def sweep(name):
    lvl = trsat.load(data_dir(), name)
    import pack_level
    pack_level.ps1_gaps(lvl, data_dir())       # the rooms the game takes from the PlayStation
    pack_level.close_gaps(lvl)
    pack_level.fix_walls(lvl)
    pack_level.close_black_gaps(lvl)
    names = {v: k for k, v in trsat.item_types().items()}

    @functools.lru_cache(None)
    def open_share(texture):
        t = lvl.room_textures[texture]
        texels = np.frombuffer(lvl.room_tex_qtr[t['tile'] * 8:t['tile'] * 8 + t['w'] * t['h'] // 2], np.uint8)
        return float(((texels >> 4 == 0).mean() + (texels & 15 == 0).mean()) / 2)

    solid = [Solid(r, open_share) for r in lvl.rooms]
    alternates = {r.alternate for r in lvl.rooms if r.alternate >= 0}
    k = np.arange(RAYS) + 0.5
    polar, turn = np.arccos(1 - 2 * k / RAYS), np.pi * (1 + 5 ** 0.5) * k
    ball = np.stack((np.cos(turn) * np.sin(polar), np.cos(polar), np.sin(turn) * np.sin(polar)), 1)
    random = np.random.default_rng(1)
    holes, shot = {}, 0
    for flipped in (False, True) if alternates else (False,):
        here = [r.alternate if flipped and r.alternate >= 0 else r.index for r in lvl.rooms]
        waiting = {}
        for i, room in enumerate(lvl.rooms):
            if i in alternates:
                continue
            if flipped and room.alternate < 0 and not any(lvl.rooms[p[0]].alternate >= 0 for p in room.portals):
                continue        # the same from here as unflipped, or seen from the flipped rooms' neighbours
            p = points(lvl.rooms[here[i]])
            if not len(p):
                continue
            ways = []
            for _ in range(len(p)):
                q, _r = np.linalg.qr(random.normal(size=(3, 3)))
                ways.append(ball @ q)
            shot += len(p) * RAYS
            waiting[i] = [(np.repeat(p, RAYS, 0), np.concatenate(ways).astype(np.float32),
                           np.zeros(len(p) * RAYS, np.float32), np.full(len(p) * RAYS, i))]
        for hop in range(HOPS):
            following = {}
            for i, parts in waiting.items():
                o, d, start, source = (np.concatenate(x) for x in zip(*parts))
                s = solid[here[i]]
                face, _w = nearest(o, d, start, s.faces, 1e-3)
                door, w = nearest(o, d, start, s.doors, 1e-4)
                if hop == 0:        # a point inside the rock (a sector's floor slants) sees the backs of faces
                    back, _w = nearest(o, d, start, s.faces, 1e-3, -1)
                    first = (back < face) & (back < door)
                    k = np.repeat(first.reshape(-1, RAYS).mean(1) > IN_ROCK, RAYS)
                    face[k] = 0     # its rays end here
                    door[k] = np.inf
                through = (door < face - 2) & (door < REACH)
                k = np.flatnonzero(through)
                if len(k):
                    back, _w = nearest(o[k], d[k], start[k], s.faces, 1e-3, -1)
                    through[k[back < door[k] - 2]] = False
                for target in np.unique(s.to[w[through]]):
                    m = through & (s.to[w] == target)
                    following.setdefault(int(target), []).append((o[m], d[m], door[m], source[m]))
                lost = ~np.isfinite(face) & ~np.isfinite(door)
                if not lost.any():
                    continue
                # past the back of a face: seen from inside the rock, or from behind a wall of one side
                behind = np.isfinite(nearest(o[lost], d[lost], np.zeros(lost.sum(), np.float32), s.faces, 1e-3, -1)[0])
                lost[np.flatnonzero(lost)[behind]] = False
                o, d, source = o[lost], d[lost], source[lost]
                _t, veil = nearest(o, d, start[lost], s.veils, 1e-3)
                with np.errstate(divide='ignore', invalid='ignore'):
                    out = np.where(d > 0, (s.high - o) / d, (s.low - o) / d)
                side = out.argmin(1)
                t = out.min(1)
                at = o + d * t[:, None]
                for j in np.flatnonzero((t < REACH) & (t > -64)):
                    r = lvl.rooms[here[i]]
                    sx = int(min(max((at[j][0] - r.x) // 1024, 1), r.x_sectors - 2))
                    sz = int(min(max((at[j][2] - r.z) // 1024, 1), r.z_sectors - 2))
                    axis = 'xyz'[side[j]] + ('+' if d[j][side[j]] > 0 else '-')
                    h = holes.setdefault((r.index, axis, sx, sz, s.veil_texture[veil[j]] if veil[j] >= 0 else -1), dict(
                        rays=0, sources=set(), eye=[here[int(source[j])]] + [int(v) for v in o[j]], hole=[int(v) for v in at[j]], points=[]))
                    h['rays'] += 1
                    h['points'].append([int(v) for v in o[j]] + [int(v) for v in at[j]])
                    h['sources'].add(here[int(source[j])])
            waiting = following
    out = []
    for (room, axis, sx, sz, veil), h in holes.items():
        r = lvl.rooms[room]
        x, z = r.x + sx * 1024 + 512, r.z + sz * 1024 + 512
        near = [f"{n}:{names.get(it['type'], it['type'])}" for n, it in enumerate(lvl.items)
                if abs(it['x'] - x) <= 1536 and abs(it['z'] - z) <= 1536 and r.y_top - 1024 <= it['y'] <= r.y_bottom + 1024
                and any(w in str(names.get(it['type'], '')) for w in ('DOOR', 'BLOCK', 'TRAP_FLOOR', 'BRIDGE'))]
        s = r.sectors[sx * r.z_sectors + sz]
        out.append(dict(level=name, veil=veil, open=round(open_share(veil), 2) if veil >= 0 else 1, room=room, side=axis, sector=[sx, sz], at=[x, z], rays=h['rays'], eye=h['eye'], hole=h['hole'], points=h['points'],
                        sources=sorted(h['sources']), items=near, floor=s[3] * 256, ceiling=s[5] * 256, above=s[4], below=s[2]))
    return name, shot, len(lvl.rooms), sorted(out, key=lambda h: (h['room'], h['side'], h['sector']))


def main():
    args = sys.argv[1:]
    path = None
    if '--json' in args:
        k = args.index('--json')
        path = args[k + 1]
        del args[k:k + 2]
    every = []
    with multiprocessing.Pool(int(os.environ.get('JOBS', '4'))) as pool:
        for name, shot, rooms, holes in pool.imap(sweep, args or LEVELS, chunksize=1):
            every += holes
            print(f'{name}: {rooms} rooms, {shot} rays, {sum(h["rays"] for h in holes)} met nothing', flush=True)
            groups = {}
            for h in holes:
                groups.setdefault((h['room'], h['side'], h['veil']), []).append(h)
            for (room, side, veil), hs in sorted(groups.items(), key=lambda g: -sum(h['rays'] for h in g[1])):
                rays = sum(h['rays'] for h in hs)
                if rays < 5:
                    continue
                print(f"  room {room} {side} {rays:6d} rays, sectors {' '.join('%d:%d' % tuple(h['sector']) for h in hs[:8])}"
                      f"{' ...' if len(hs) > 8 else ''}, from {sorted(set().union(*(h['sources'] for h in hs)))[:6]}, "
                      f"{sorted(set(sum((h['items'] for h in hs), [])))[:5]}"
                      + (f", behind texture {veil}, {hs[0]['open']:.0%} open" if veil >= 0 else ''))
    if path:
        with open(path, 'w') as f:
            json.dump(every, f)


if __name__ == '__main__':
    main()
