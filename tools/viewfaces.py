"""The faces that can't show from a box: for a camera that stays in one place and looks into a large hall behind
something that hides most of it, or over water with caverns under the hall's floor. While the camera is in the box,
what no camera there can see isn't drawn (renderer/types.h ViewFaces, rooms.cpp jobsMake).

    python -I tools/viewfaces.py make LEVEL     writes the faces of saturn/view_faces/LEVEL.txt from its boxes and
                                                rooms (MinGW's gcc in WSL makes tools/viewfaces.c, into build/viewfaces)
    python -I tools/viewfaces.py make LEVEL 24 0-3      only runs 0 to 3 of viewfaces.c, of 24 that share the cameras, kept in
                                                build/viewfaces/LEVEL: a large level in jobs of Prime's fast lane, two hours
                                                of it otherwise; then "make LEVEL 24" with that folder along (docs/prime.md)
    pack_level.py                               packs them with the level

The file, in world units, a box's sides multiples of 1024 and its heights of 256, all boxes' heights the same:
    box x0 x1 y0 y1 z0 z1           a box
    cells STEP x0 x1 y0 y1 z0 z1    that box cut into boxes of STEP on x and z, those with no air left out
    rooms N ...                     the rooms that can show from them, of a flip map's two the one in its first state
    stands x0 x1 y z0 z1            where Lara stands on a floor at y and looks about, look held: the camera anywhere it
                                    goes then, at any heading and pitch, is added to the grid's, and prices the views
    still ITEM ...                  items that wait on their spot (a wrapped mutant), by their place in the file: till one
                                    leaves it, not drawn from the sectors where nothing within STILL of it can show
    most N                          at most so many rectangles of sectors (below): those that bring the views too heavy
                                    for 30 fps nearest to it. Without it, all that take anything off a view
    full MS                         a hall whose objects or fogged walls are dear themselves: the ms of rooms' faces that
                                    still leave its frame room for them, in place of FULL (and LIGHT, one more)
    eggs N ITEM ...                 mutant eggs that wait (diet.py egg_still), each drawn without the faces that the rock and
                                    the egg itself hide, by the sector: the best N sets of its faces to draw, for all of them

and what make wrote: "at" and the six sides, a line a box; and a line a room, its faces' checksum (the packer
stops if they have changed since: make it again), and its faces, q its quads and t its triangles in the room's
order; and a line a still item, its place's checksum and its rectangles; and a line a set of an egg's faces ("drawn", a
bit a face of diet.py egg_mesh's), and one an egg, its place's checksum and for each box its set, 0 all. A face alone can't show from any of the boxes; one with rectangles of sectors from the boxes that lie in
them, each in hexadecimal as the game has it (renderer/types.h ViewFaces). Neighbouring boxes hide much the same
faces, so a face takes 2 bytes and about 2.5 rectangles of 2, where a bit a box took it twelve and more.

A face can't show from a box if it shows in no camera of a grid over the box and five times as many anywhere in it,
looking all round, over both states of a flip map. Only the listed rooms' own faces hide others: a door, a trapdoor
or a see-through face never does, nor what is within 256 units of the camera: the game can't draw a wall that near
whole, and the rooms behind it show (viewfaces.c CUT). A box where no view is heavy is left out.
"""
import concurrent.futures
import hashlib
import math
import multiprocessing
import os
import pickle
import random
import struct
import subprocess
import sys
import tempfile
import zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STEP = 256          # the grid's
ITEM = 0x8000       # with a still item's number in place of a room's (renderer/types.h VIEW_ITEM)
STILL = 1300, 1100  # how far from its spot it may reach, fallen any way too, and how high
EGG_LOOKS = 4       # the eggs' faces are looked for from one camera in so many
ANY = 5             # places anywhere in the box, for each of the grid's


def path(name):
    return os.path.join(ROOT, "saturn", "view_faces", name + ".txt")


def corners(room, face, n):
    return [(room.x + room.vertices[v][0], room.vertices[v][1], room.z + room.vertices[v][2]) for v in face[:n]]


def checksum(room):
    faces = [corners(room, q, 4) + [bool(q[5])] for q in room.quads] + [corners(room, t, 3) for t in room.triangles]
    return zlib.crc32(repr(faces).encode())


def spot(lvl, item):
    """A still item's kind and place, as a checksum."""
    i = lvl.items[item]
    return zlib.crc32(repr([i[k] for k in ("type", "x", "y", "z", "rotation")]).encode())


def bounds(lvl, item):
    """The five sides of the box a still item keeps to, as faces that hide nothing: (four corners, normal)."""
    import numpy as np
    i = lvl.items[item]
    lo, hi = (np.array([i["x"] + s * STILL[0], i["y"] + min(s, 0) * STILL[1], i["z"] + s * STILL[0]], float) for s in (-1, 1))
    for axis, high in ((0, 0), (0, 1), (2, 0), (2, 1), (1, 0)):
        u, w = [a for a in range(3) if a != axis]
        p = np.tile(lo, (4, 1))
        p[:, axis] = (lo, hi)[high][axis]
        p[1:3, u], p[2:, w] = hi[u], hi[w]
        normal = np.zeros(3)
        normal[axis] = 1 - 2 * high         # inward: a face is seen from the side its normal points away from
        yield p, normal


def cover(cells, free, nx, nz):
    """Rectangles that hold every sector of cells, and besides them only free ones."""
    out, todo = [], set(cells)
    while todo:
        _, a, b, c, d = max((sum((x, z) in todo for x in range(a, b + 1) for z in range(c, d + 1)), a, b, c, d)
                            for a in range(nx) for b in range(a, nx) for c in range(nz) for d in range(c, nz)
                            if all((x, z) in cells or (x, z) in free for x in range(a, b + 1) for z in range(c, d + 1)))
        todo -= {(x, z) for x in range(a, b + 1) for z in range(c, d + 1)}
        out.append(a << 12 | 15 - b << 8 | c << 4 | 15 - d)
    return out


def read(name):
    """(the file's own lines, boxes, rooms, most, boxes made, {room: (checksum, {(kind, index): rectangles})}) or None."""
    if not os.path.exists(path(name)):
        return None
    own, boxes, rooms, most, made, left = [], [], None, None, [], {}     # (stands: read by make alone)
    for line in open(path(name), encoding="utf-8"):
        words = line.split("#")[0].split()
        if words and words[0] == "at":
            made.append([int(w) for w in words[1:]])
            continue
        if words and words[0] == "unseen":
            left[ITEM | int(words[1])] = int(words[2], 16), {("i", 0): [int(v, 16) for v in words[3:]]}
            continue
        if words and words[0] in ("drawn", "egg"):
            continue            # eggs'
        if words and words[0] == "room":
            left[int(words[1])] = int(words[2], 16), {
                (w[0], int(w[1:].split(":")[0])): [int(v, 16) for v in w.split(":")[1].split(",")] if ":" in w else []
                for w in words[3:]}
            continue
        own.append(line)
        if not words:
            continue
        if words[0] == "box":
            boxes.append((None, [int(w) for w in words[1:]]))
        elif words[0] == "cells":
            boxes.append((int(words[1]), [int(w) for w in words[2:]]))
        elif words[0] == "rooms":
            rooms = [int(w) for w in words[1:]]
        elif words[0] == "most":
            most = int(words[1])
        elif words[0] in ("stands", "still", "full", "eggs"):
            pass
        else:
            raise ValueError(f"{path(name)}: {line.strip()}")
    if not boxes or not rooms or any(len(b) != 6 or any(v % 1024 for v in b[:2] + b[4:]) or any(v % 256 for v in b[2:4]) or
                                     b[2:4] != boxes[0][1][2:4] for _, b in boxes):
        raise ValueError(f"{path(name)}: no boxes, no rooms, or a side out of step")
    return own, boxes, rooms, most, made, left


def eggs(name):
    """([a set of an egg's faces], {item: (checksum, a box's set each)}): the sets the packer makes a mesh each of."""
    sets, of = [], {}
    if os.path.exists(path(name)) and os.environ.get("VIEW_FACES") != "0":
        for line in open(path(name), encoding="utf-8"):
            words = line.split("#")[0].split()
            if words and words[0] == "drawn":
                bits = int(words[1], 16)
                sets.append({i for i in range(bits.bit_length()) if bits >> i & 1})
            elif words and words[0] == "egg":
                of[int(words[1])] = int(words[2], 16), [int(v) for v in words[3]]
    return sets, of


def section(lvl):
    """The level's for the mesh store (each room.packed by write_rooms before), empty for none."""
    spec = read(lvl.name)
    if not spec or os.environ.get("VIEW_FACES") == "0":     # a test's: packed without
        return b""
    boxes, left = spec[4:]
    if not left or len(boxes) > 254:
        raise ValueError(f"{path(lvl.name)}: python -I tools/viewfaces.py make {lvl.name}")
    x0, z0, nx, nz, sectors = grid(boxes)
    words, entries, faces_in = [], [], 0
    for index, (check, faces) in sorted(left.items()):
        if index & ITEM:
            if spot(lvl, index & ~ITEM) != check:
                raise ValueError(f"{lvl.name} item {index & ~ITEM}: it has moved since saturn/view_faces/{lvl.name}.txt "
                                 f"was made: python -I tools/viewfaces.py make {lvl.name}")
            entries.append(struct.pack(">6H", index, 0xFFFF, len(words), len(faces[("i", 0)]), 0xFFFF, 0))
            words += faces[("i", 0)]
            continue
        room = lvl.rooms[index]
        if checksum(room) != check:
            raise ValueError(f"{lvl.name} room {index}: its faces have changed since saturn/view_faces/{lvl.name}.txt "
                             f"was made: python -I tools/viewfaces.py make {lvl.name}")
        place = {id(q): i for i, q in enumerate(room.packed[1])}
        entries.append(struct.pack(">6H", index, 0xFFFF, len(words), len(faces), 0xFFFF, 0))
        faces_in += len(faces)
        for (kind, i), rects in sorted(faces.items()):
            at = place[id(room.quads[i])] if kind == "q" else i
            if at > 0xFFF or len(rects) > RECTS:
                raise ValueError(f"{lvl.name} room {index}: face {kind}{i} doesn't fit renderer/types.h ViewFaces")
            words += [(kind == "t") << 15 | len(rects) << 12 | at] + rects
    rooms_at = 16
    sectors_at = rooms_at + 12 * len(entries)
    faces_at = sectors_at + 2 * nx
    _, waiting = eggs(lvl.name)
    eggs_at = faces_at + 2 * len(words) if waiting else 0
    out = struct.pack(">4H4B2bH", len(entries), rooms_at, sectors_at, faces_at, x0, z0, nx, nz, boxes[0][2] // 256,
                      boxes[0][3] // 256, eggs_at) + b"".join(entries)
    out += struct.pack(f">{nx}H", *(sum(1 << z for z in range(nz) if (x, z) in sectors) for x in range(nx)))
    out += struct.pack(f">{len(words)}H", *words)
    for item, (check, of) in sorted(waiting.items()):
        if spot(lvl, item) != check or len(of) != len(boxes):
            raise ValueError(f"{lvl.name} item {item}: not as saturn/view_faces/{lvl.name}.txt was made: "
                             f"python -I tools/viewfaces.py make {lvl.name}")
        table = bytearray(8 * nx)
        for (x, z), k in sectors.items():
            table[8 * x + z // 2] |= of[k] << (0 if z & 1 else 4)
        out += struct.pack(">H", item) + table
    out += b"\xff\xff" * bool(waiting)
    print(f"{lvl.name}: {faces_in} faces of {len(entries)} rooms that can't show from some of {len(sectors)} sectors: "
          f"{len(out)} bytes")
    return out


RECTS = 7           # the most a face has, its field's 3 bits


def grid(boxes):
    """The boxes' bounds in sectors, x0, z0, their extents, and {(x, z) from their corner: box}."""
    x0, z0 = min(b[0] for b in boxes) // 1024, min(b[4] for b in boxes) // 1024
    nx, nz = max(b[1] for b in boxes) // 1024 - x0, max(b[5] for b in boxes) // 1024 - z0
    if nx > 15 or nz > 16 or x0 < 0 or z0 < 0 or x0 + nx > 255 or z0 + nz > 255:
        raise ValueError("saturn/view_faces: boxes over more than 15 by 16 sectors")
    return x0, z0, nx, nz, {(x, z): k for k, b in enumerate(boxes) for x in range(b[0] // 1024 - x0, b[1] // 1024 - x0)
                            for z in range(b[4] // 1024 - z0, b[5] // 1024 - z0)}


FOCAL, HALF_W, HALF_H = 210, 176, 120       # the frame's, at its tallest
NEAR = 64
LOOKS = 16, 9, 200                          # headings a camera, cameras a box, and in all at least
COMMAND, PIXEL = 0.015, 0.000145            # ms of VDP1 a face takes in Mednafen, and a pixel of it: fitted to 16 views
                                            # of Tihocan's lake, their rooms' faces within 3 ms of what they took
FULL = 24                                   # ms of rooms' faces that leave a 30 fps frame room for its objects and water:
                                            # the lake's south side holds it on the Saturn at 25.3, not at 26
LIGHT = 25                                  # a box none of whose views has more is left out


def windows(lvl, start, o, m):
    """The rooms the game's walk finds from o, looking by m's rows (right, down, ahead): {room: its rectangle}, each
    through its portals' rectangles from the camera's room on, as renderer/rooms.s."""
    import numpy as np
    whole = -HALF_W, -HALF_H, HALF_W, HALF_H
    seen, queue = {start: whole}, [(start, whole, 0)]
    while queue:
        index, w, deep = queue.pop()
        room = lvl.rooms[index]
        for to, normal, corners_ in room.portals if deep < 16 else ():
            p = np.array(corners_, float) + (room.x, 0, room.z) - o
            if np.dot(normal, p[0]) >= 0:
                continue
            p = near(p @ m.T)
            if len(p) < 3:
                continue
            p = p[:, :2] / p[:, 2:] * FOCAL
            x = max(w[0], p[:, 0].min()), max(w[1], p[:, 1].min()), min(w[2], p[:, 0].max()), min(w[3], p[:, 1].max())
            if x[0] >= x[2] or x[1] >= x[3]:
                continue
            had = seen.get(to)
            if had and had[0] <= x[0] and had[1] <= x[1] and had[2] >= x[2] and had[3] >= x[3]:
                continue
            seen[to] = x if not had else (min(had[0], x[0]), min(had[1], x[1]), max(had[2], x[2]), max(had[3], x[3]))
            queue.append((to, x, deep + 1))
    return seen


def near(p):
    """A polygon's corners in view space, cut at the near plane."""
    import numpy as np
    if (p[:, 2] >= NEAR).all():
        return p
    out = []
    for a, b in zip(p, np.roll(p, -1, axis=0)):
        if a[2] >= NEAR:
            out.append(a)
        if (a[2] >= NEAR) != (b[2] >= NEAR):
            out.append(a + (b - a) * (NEAR - a[2]) / (b[2] - a[2]))
    return np.array(out).reshape(-1, 3)


def solid(lvl):
    """{room: ([(room, kind, index)], corners, normals)}, a triangle's first corner twice."""
    import numpy as np
    out = {}
    for r, room in enumerate(lvl.rooms):
        ids, points, normals = [], [], []
        for kind, some, n in (("q", room.quads, 4), ("t", room.triangles, 3)):
            for i, q in enumerate(some):
                p = np.array(corners(room, q, n), float)
                normal = np.cross(p[1] - p[0], p[2] - p[0])
                if n == 4 and not normal.any():
                    normal = np.cross(p[2] - p[0], p[3] - p[0])
                ids.append((r, kind, i))
                points.append(np.vstack([p] + [p[:1]] * (4 - n)))
                normals.append(normal)
        if ids:
            out[r] = ids, np.array(points), np.array(normals)
    return out


def area(p):
    return abs(sum(p[i - 1][0] * p[i][1] - p[i][0] * p[i - 1][1] for i in range(len(p)))) / 2


def drawn(lvl, faces, start, o, m):
    """[(face, ms)]: what the game's walk draws of the rooms from o, looking by m's rows."""
    import numpy as np
    out = []
    for r, w in windows(lvl, start, o, m).items():
        if r not in faces:
            continue
        ids, points, normals = faces[r]
        p = (points - o) @ m.T
        front = (normals * (o - points[:, 0])).sum(1) < 0
        for i in np.flatnonzero(front & (p[:, :, 2].max(1) > NEAR)):
            q = near(p[i])
            if len(q) < 3:
                continue
            q = q[:, :2] / q[:, 2:] * FOCAL
            lo, hi = q.min(0), q.max(0)
            if lo[0] <= w[2] and hi[0] >= w[0] and lo[1] <= w[3] and hi[1] >= w[1]:
                out.append((ids[i], COMMAND + PIXEL * area(np.clip(q, w[:2], w[2:]).tolist())))
    return out


def loads(job):
    """[(box, [(face, ms)])] of a few cameras in each of some boxes, looking all round, at
    the height the game's has behind Lara on the floor there or in the water."""
    import numpy as np
    lvl, boxes, cameras = job
    faces = solid(lvl)
    out = []
    for k, some in cameras:
        rng = random.Random(k)
        for c in rng.sample(some, min(max(LOOKS[1], LOOKS[2] // len(boxes)), len(some))):
            for turn in range(LOOKS[0]):
                a, far = 2 * np.pi * (turn + rng.random()) / LOOKS[0], rng.uniform(1000, 1400)
                x, z = c[0] + np.sin(a) * far, c[2] + np.cos(a) * far
                there = air(lvl, x, c[1], z)
                if there is None:
                    continue
                level, (y0, y1) = floor(lvl.rooms[there], x, z), boxes[k][2:4]
                o = np.array([c[0], min(y1 - 1, max(y0, level - far * rng.uniform(0.25, 0.4))), c[2]])
                here = air(lvl, *o)
                if here is None:
                    continue
                b = np.arcsin(min(0.5, max(0, (level - o[1]) / far)))
                ahead = np.array([np.sin(a) * np.cos(b), np.sin(b), np.cos(a) * np.cos(b)])
                right = np.array([np.cos(a), 0, -np.sin(a)])
                out.append((k, drawn(lvl, faces, here, o, np.array([right, np.cross(ahead, right), ahead]))))
    return out


LOOKED, LOOK_PRICED = 60000, 800          # cameras of Lara looking about, and those priced
LOOK_FAR, EYES, CEILING = 1536, 700, 256     # the camera from her eyes with look held, her eyes over the floor, and the
                                            # camera under a ceiling


def looking(lvl, stands, rng, count):
    """count cameras of Lara looking about, look held: [(camera, heading, pitch, its room)], most of them looking well
    down; pulled in to a part of the way or held under the ceiling there, as walls and ceilings hold it."""
    out = []
    while len(out) < count:
        x0, x1, y, z0, z1 = rng.choice(stands)
        eyes = rng.uniform(x0, x1), y - EYES, rng.uniform(z0, z1)
        a = rng.uniform(0, 2 * math.pi)
        b = math.radians(rng.choice((rng.uniform(5, 88), rng.uniform(50, 88))))
        far = LOOK_FAR * rng.choice((1, 1, rng.uniform(0.2, 1)))
        o = [eyes[0] - math.sin(a) * math.cos(b) * far, eyes[1] - math.sin(b) * far, eyes[2] - math.cos(a) * math.cos(b) * far]
        at = air(lvl, *o)
        if at is None:
            here = air(lvl, o[0], eyes[1], o[2])
            if here is None:
                continue
            r = lvl.rooms[here]
            o[1] = r.sectors[int((o[0] - r.x) // 1024) * r.z_sectors + int((o[2] - r.z) // 1024)][5] * 256 + CEILING
            at = air(lvl, *o)
            if at is None:
                continue
        # she looks along a and b, or from a held camera at her eyes
        to = [e - c for e, c in zip(eyes, o)]
        level = math.hypot(to[0], to[2])
        out.append((tuple(o), math.atan2(to[0], to[2]) if level > 1 else a, min(math.radians(88), math.atan2(to[1], level)), at))
    return out


def looks(job):
    """loads' for cameras with look held: [(box, camera)] priced as they stand."""
    import numpy as np
    lvl, some = job
    faces, out = solid(lvl), []
    for k, (o, a, b, at) in some:
        ahead = np.array([np.sin(a) * np.cos(b), np.sin(b), np.cos(a) * np.cos(b)])
        right = np.array([np.cos(a), 0, -np.sin(a)])
        out.append((k, drawn(lvl, faces, at, np.array(o), np.array([right, np.cross(ahead, right), ahead]))))
    return out


def choose(views, hidden, boxes, most, full=FULL):
    """{face: rectangles}, those that bring the views nearest to full, the best first: hidden(face, box) tells what a
    rectangle may hold, and sectors in no box are free, the camera never taken for one of them."""
    import heapq
    import numpy as np
    _, _, nx, nz, sectors = grid(boxes)
    if len(boxes) > 1 and len(sectors) > len(boxes):
        raise ValueError("saturn/view_faces: several boxes of more than a sector")
    cells = {}
    for (x, z), k in sectors.items():
        cells.setdefault(k, []).append(x * nz + z)
    rects = np.array([(a, b, c, d) for a in range(nx) for b in range(a, nx) for c in range(nz) for d in range(c, nz)])
    a, b, c, d = rects.T
    whole = int(np.flatnonzero((a == 0) & (b == nx - 1) & (c == 0) & (d == nz - 1))[0])

    def held(some):
        """What each rectangle holds of an amount a sector."""
        p = np.zeros((nx + 1, nz + 1))
        p[1:, 1:] = some.reshape(nx, nz).cumsum(0).cumsum(1)
        return p[b + 1, d + 1] - p[a, d + 1] - p[b + 1, c] + p[a, c]
    faces = {}
    for n, (k, some) in enumerate(views):
        for f, ms in some:
            if hidden(f, k):
                faces.setdefault(f, []).append((n, ms, cells[k][0]))
    for f, some in faces.items():
        seen = np.zeros(nx * nz)
        for k, of in cells.items():
            seen[of] = not hidden(f, k)
        allowed = held(seen) < 0.5
        if len(boxes) == 1:         # its one box whole
            allowed &= np.arange(len(rects)) == whole
        n, ms, at = (np.array(v) for v in zip(*some))
        faces[f] = n, ms, at, allowed, np.zeros(len(n), bool)
    total = np.array([sum(ms for _, ms in some) for _, some in views])
    now, over = total.copy(), np.maximum(0, total - full)

    def best(f):
        n, ms, at, allowed, done = faces[f]
        gain = np.where(done, 0, np.minimum(ms, over[n]) + 0.002 * ms)     # and a little for what it takes in any view
        gain = np.where(allowed, held(np.bincount(at, gain, nx * nz)), 0)
        i = int(gain.argmax())
        return gain[i], i
    queue = [(-best(f)[0], f) for f in faces]
    heapq.heapify(queue)
    out, count = {}, 0
    while queue and count < (most or 1 << 30):
        _, f = heapq.heappop(queue)
        gain, i = best(f)
        if gain < 1e-6 or len(out.get(f, ())) == RECTS:
            continue
        if queue and gain < -queue[0][0] - 1e-9:        # less than when it was put there: again in its place
            heapq.heappush(queue, (-gain, f))
            continue
        n, ms, at, _, done = faces[f]
        x, z = at // nz, at % nz
        hit = (x >= a[i]) & (x <= b[i]) & (z >= c[i]) & (z <= d[i]) & ~done
        done |= hit
        now[n[hit]] -= ms[hit]
        over[n[hit]] = np.maximum(0, over[n[hit]] - ms[hit])
        out.setdefault(f, []).append(i)
        count += 1
        heapq.heappush(queue, (-best(f)[0], f))
    print(f"{len(faces)} faces can't show from some box; of {len(views)} views {(total > full).sum()} have more than "
          f"{full} ms of rooms' faces, {(now > full).sum()} with {len(out)} faces left out by {count} rectangles; the "
          f"heaviest hundredth {np.percentile(total, 99):.2f} ms and {np.percentile(now, 99):.2f}", flush=True)
    return {f: [] if whole in some else
            [int(a[i] << 12 | 15 - b[i] << 8 | c[i] << 4 | 15 - d[i]) for i in some] for f, some in out.items()}


def egg_faces(lvl, item):
    """A waiting egg's faces where it stands, in egg_mesh's order: (corners, normal, whether it hides)."""
    import numpy as np
    import diet
    import trsat
    i = lvl.items[item]
    model = next(m for m in lvl.models if m["type"] == i["type"])
    mesh = diet.egg_mesh(lvl, trsat.meshes(lvl), model)
    frame = diet.keyframes(lvl, model, model["anim"])[0]
    turn = np.array(diet.rot(0, i["rotation"], 0)) @ np.array(diet.rot(*frame["r"][:3]))
    at = np.array(diet.rot(0, i["rotation"], 0)) @ np.array(frame["p"]) + (i["x"], i["y"], i["z"])
    points = np.array(mesh.vertices, float) @ turn.T + at
    for ftype, corners_, *_ in mesh.faces:
        p = points[list(corners_)]
        yield p, np.cross(p[1] - p[0], p[2] - p[0]), ftype not in diet.TRANSP_TYPES


def egg_sets(shown, front, most):
    """Up to most sets of an egg's faces that make the least drawn, and each view's: shown and front, by view and face,
    whether it shows and how much of the view's places it faces."""
    import numpy as np
    sets = [np.ones(shown.shape[1], bool)]

    def drawn_with(s):
        return np.where((shown & ~s).any(1), np.inf, (front * s).sum(1))
    now = drawn_with(sets[0])
    seeds = np.unique(shown, axis=0)
    for _ in range(most):
        best = None
        for s in seeds:
            while True:
                gain = (now - np.minimum(now, drawn_with(s))).sum()
                if best is None or gain > best[0]:
                    best = gain, s
                more = (shown & ~s).sum(1)
                if not more.any() or s.sum() > 0.85 * len(s):
                    break
                s = s | shown[np.where(more, more, 1 << 30).argmin()]
        sets.append(best[1])
        now = np.minimum(now, drawn_with(best[1]))
    return sets, np.array([drawn_with(s) for s in sets]).argmin(0)


def floor(room, x, z):
    return room.sectors[int((x - room.x) // 1024) * room.z_sectors + int((z - room.z) // 1024)][3] * 256


def air(lvl, x, y, z):
    """The room there, None in rock: one whose own floor it is before one it's only the edge of."""
    edge = None
    for number, r in enumerate(lvl.rooms):
        i, j = int((x - r.x) // 1024), int((z - r.z) // 1024)
        if 0 <= i < r.x_sectors and 0 <= j < r.z_sectors:
            s = r.sectors[i * r.z_sectors + j]
            if s[3] != -127 and s[5] * 256 <= y <= s[3] * 256:
                if 0 < i < r.x_sectors - 1 and 0 < j < r.z_sectors - 1:
                    return number
                edge = number if edge is None else edge
    return edge


def room_faces(room):
    """A room's faces as viewfaces.c reads them, its quads first."""
    import numpy as np
    for some, n in ((room.quads, 4), (room.triangles, 3)):
        for q in some:
            p = np.array(corners(room, q, n), float)
            normal = np.cross(p[1] - p[0], p[2] - p[0])
            if n == 4 and not normal.any():
                normal = np.cross(p[2] - p[0], p[3] - p[0])
            yield (struct.pack("<ii", n, not (n == 4 and q[5])) + np.vstack([p] + [p[:1]] * (4 - n)).astype("<f4").tobytes() +
                   normal.astype("<f4").tobytes())


def workers():
    """How many programs at once: on Prime, the testing PC, the job's places."""
    return int(os.environ.get("PRIME_PLACES", 8))


def looked(out, faces, cameras, of, boxes, parts, only):
    """The pixels each box's cameras see of each face, by viewfaces.c in out: parts runs of it, each kept there by what it was
    made from. None if only some runs were asked for (only)."""
    import numpy as np
    shape = struct.pack("<i", len(faces)) + b"".join(faces)
    with open(program(), "rb") as f:
        text = shape + f.read()

    def run(k):
        c, g = np.array(cameras[k::parts], "<f4"), of[k::parts].astype("<i4")
        mine = struct.pack("<ii", len(c), boxes) + c.tobytes() + g.tobytes()
        seen = os.path.join(out, f"seen_{hashlib.sha1(text + mine).hexdigest()[:16]}.bin")
        if not os.path.exists(seen):
            looks, got = os.path.join(work, f"cameras{k}.bin"), os.path.join(work, f"out{k}.bin")
            with open(looks, "wb") as f:
                f.write(mine)
            # this PC's own programs come first; Prime's places are the job's
            quiet = 0 if "PRIME_WORK" in os.environ else subprocess.BELOW_NORMAL_PRIORITY_CLASS
            subprocess.run([program(), all_faces, looks, got], creationflags=quiet, check=True)
            os.replace(got, seen)
        return seen
    with tempfile.TemporaryDirectory(dir=out) as work, concurrent.futures.ThreadPoolExecutor(workers()) as pool:
        all_faces = os.path.join(work, "faces.bin")
        with open(all_faces, "wb") as f:
            f.write(shape)
        made = list(pool.map(run, only or range(parts)))
    print(f"{len(made)} of {parts} runs of viewfaces.c", flush=True)
    return None if only else np.sum([np.fromfile(seen, "<i8").reshape(boxes, len(faces)) for seen in made], axis=0)


def program():
    """viewfaces.c as a Windows program, for its low priority to hold (WSL's run at the usual one). Prime, the testing PC, has no
    compiler for it: tools/primebuild.py sends it made."""
    folder = os.path.join(ROOT, "build", "viewfaces")
    source, exe = os.path.join(ROOT, "tools", "viewfaces.c"), os.path.join(folder, "viewfaces.exe")
    with open(source, "rb") as f:
        text = f.read()
    made = os.path.join(folder, "viewfaces.sha1")
    key = hashlib.sha1(text.replace(b"\r\n", b"\n")).hexdigest()
    if os.path.exists(exe) and os.path.exists(made) and open(made).read() == key:
        return exe
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, "viewfaces.c"), "wb") as f:
        f.write(text)
    # x86-64-v3: what this PC and Prime both run
    subprocess.run(["wsl", "--", "x86_64-w64-mingw32-gcc", "-O3", "-march=x86-64-v3", "-fno-trapping-math",
                    "-Wa,-muse-unaligned-vector-move", "-static", "-w", "-o", "viewfaces.exe", "viewfaces.c", "-lm"], check=True, cwd=folder)
    with open(made, "w") as f:
        f.write(key)
    return exe


def make(name, parts=8, only=None):
    import numpy as np
    sys.path.insert(0, os.path.join(ROOT, "tools"))
    import maintree
    import pack_level

    class Ready(Exception):
        pass

    def ready(lvl, *_):
        raise Ready(lvl)
    # the level as the packer has it, its cuts and splits made
    pack_level.Packer = ready
    disc, psx = (os.path.join(os.environ.get("ER") or os.path.join(maintree.MAIN, "external_resources"), *p)
                 for p in (("disc", "files", "DATA"), ("ps1", "files", "files", "PSXDATA")))
    sys.argv = ["pack_level.py", disc, name, "-", psx]
    os.environ.update(FINE_LIGHT="1", FINE_STEPS="4", PS1_PALETTE="1", PS1_LIGHTING="1")
    try:
        pack_level.main()
    except Ready as e:
        lvl = e.args[0]
    own, asked, rooms, limit, _, _ = read(name)
    out = os.path.join(ROOT, "build", "viewfaces", name)       # a level's own: several may run side by side
    os.makedirs(out, exist_ok=True)
    here = os.getcwd()
    os.chdir(out)

    rng = random.Random(1)
    boxes, cameras, of = [], [], []
    for step, (x0, x1, y0, y1, z0, z1) in asked:
        for x in range(x0, x1, step or x1 - x0):
            for z in range(z0, z1, step or z1 - z0):
                b = [x, min(x1, x + step) if step else x1, y0, y1, z, min(z1, z + step) if step else z1]
                axes = [np.linspace(p + 1, q - 1, (q - p) // STEP * (2 if step else 1) + 1) for p, q in zip(b[0::2], b[1::2])]
                some = [(u, v, w) for u in axes[0] for v in axes[1] for w in axes[2]]
                some += [tuple(rng.uniform(p, q) for p, q in zip(b[0::2], b[1::2])) for _ in range(ANY * len(some))]
                some = [c for c in some if air(lvl, *c) is not None] if step else some
                if some:
                    of += [len(boxes)] * len(some)
                    boxes.append(b)
                    cameras += some
    still = [int(w) for line in own if line.startswith("still") for w in line.split("#")[0].split()[1:]]
    waiting = [int(w) for line in own if line.startswith("eggs") for w in line.split("#")[0].split()[1:]]
    stands = [[int(w) for w in line.split("#")[0].split()[1:]] for line in own if line.startswith("stands")]
    held = []
    for look in looking(lvl, stands, rng, LOOKED) if stands else ():
        o = look[0]
        k = next((k for k, b in enumerate(boxes) if all(p <= v < q for p, v, q in zip(b[0::2], o, b[1::2]))), None)
        if k is not None:
            held.append((k, look))
            of.append(k)
            cameras.append(o)
    of = np.array(of)
    print(f"{len(boxes)} boxes, {len(cameras)} cameras", flush=True)
    # made again only for other faces, cameras or a changed viewfaces.c; not for another "most"
    key = zlib.crc32(repr((cameras, rooms, [checksum(lvl.rooms[r]) for r in rooms],
                           open(os.path.join(ROOT, "tools", "viewfaces.c")).read())).encode())
    if still:
        key = zlib.crc32(repr([spot(lvl, i) for i in still]).encode(), key)
    cache = f"{name}_{key:08x}.pkl"
    pair = lambda r: lvl.rooms[r].alternate if 0 <= lvl.rooms[r].alternate < 255 else None     # noqa: E731
    swapped = [pair(r) if pair(r) is not None else r for r in rooms]
    shown, views = {}, []       # by face, pixels shown a box; loads'
    if os.path.exists(cache):
        with open(cache, "rb") as f:
            shown, views = pickle.load(f)
    for state, present in enumerate([] if shown else [rooms] + [swapped] * (swapped != rooms)):
        faces = [face for r in present for face in room_faces(lvl.rooms[r])]
        ids = [(r, kind, i) for r in present for kind, some in (("q", lvl.rooms[r].quads), ("t", lvl.rooms[r].triangles))
               for i in range(len(some))]
        for i in still:
            for p, normal in bounds(lvl, i):
                faces.append(struct.pack("<ii", 4, 0) + p.astype("<f4").tobytes() + normal.astype("<f4").tobytes())
                ids.append((ITEM | i, "i", 0))
        got = looked(out, faces, cameras, of, len(boxes), parts, only)
        if only:
            continue
        for i, face in enumerate(ids):
            shown[face] = shown.get(face, 0) + got[:, i]
    if not views and not only:
        some = [(k, [cameras[i] for i in np.flatnonzero(of == k)]) for k in range(len(boxes))]
        many = workers()
        with multiprocessing.Pool(many) as pool:
            if held:
                price = held[:LOOK_PRICED]
                views = sum(pool.map(looks, [(lvl, price[k::many]) for k in range(many)]), [])
            else:
                views = sum(pool.map(loads, [(lvl, boxes, some[k::many]) for k in range(many)]), [])
    if not only:
        with open(cache, "wb") as f:
            pickle.dump((shown, views), f)
    # the eggs: each behind the rooms' faces and its own alone
    if waiting:
        most, waiting = waiting[0], waiting[1:]
        bodies = [list(egg_faces(lvl, i)) for i in waiting]
        key = zlib.crc32(repr([spot(lvl, i) for i in waiting]).encode() + repr(bodies).encode(), key)
        cache = f"{name}_eggs_{key:08x}.pkl"
        if os.path.exists(cache):
            with open(cache, "rb") as f:
                there = pickle.load(f)
        else:
            there = 0
            for state, present in enumerate([rooms] + [swapped] * (swapped != rooms)):
                faces = [face for r in present for face in room_faces(lvl.rooms[r])]
                rock = len(faces)
                faces += [struct.pack("<ii", len(p), 2 * n + 2 + hides) +
                          np.vstack([p] + [p[:1]] * (4 - len(p))).astype("<f4").tobytes() + normal.astype("<f4").tobytes()
                          for n, body in enumerate(bodies) for p, normal, hides in body]
                got = looked(out, faces, cameras[::EGG_LOOKS], of[::EGG_LOOKS], len(boxes), parts, only)
                there = there if only else there + got[:, rock:]
            if only:
                return
            with open(cache, "wb") as f:
                pickle.dump(there, f)
        n = len(bodies[0])
        shown_ = np.vstack([there[:, k * n:(k + 1) * n] > 0 for k in range(len(waiting))])
        front = []
        for body in bodies:
            first, normals = np.array([p[0] for p, _, _ in body]), np.array([m for _, m, _ in body])
            for k in range(len(boxes)):
                some = np.array(cameras)[of == k][::EGG_LOOKS]
                front.append((((first[None] - some[:, None]) * normals[None]).sum(2) > 0).mean(0))
        front = np.array(front)
        sets, chosen = egg_sets(shown_, front, most)
        drawn_, all_ = (front * np.array(sets)[chosen]).sum(1).mean(), front.sum(1).mean()
        print(f"{len(waiting)} eggs of {n} faces, {all_:.0f} of them turned to a camera and {(front * shown_).sum(1).mean():.0f} "
              f"seen: {drawn_:.0f} drawn with sets of {', '.join(str(int(s.sum())) for s in sets[1:])}")
        chosen = chosen.reshape(len(waiting), len(boxes))
    os.chdir(here)
    if only:
        return

    # the boxes with a view heavy enough, all of them if none has, and the faces worth leaving out there
    full = next((float(line.split()[1]) for line in own if line.startswith("full")), FULL)
    light = full + LIGHT - FULL
    heavy = {k for k, some in views if sum(ms for _, ms in some) > light} or set(range(len(boxes)))
    views = [v for v in views if v[0] in heavy]
    print(f"{len(heavy)} boxes have a view of more than {light:g} ms")
    left = sorted(heavy)
    boxes, views = [boxes[k] for k in left], [(left.index(k), some) for k, some in views]
    kept = choose(views, lambda face, k: face in shown and shown[face][left[k]] == 0, boxes, limit, full)
    with open(path(name), "w", encoding="utf-8", newline="\n") as f:
        f.writelines(own)
        for b in boxes:
            f.write(f"at {' '.join(map(str, b))}\n")
        for r in sorted({face[0] for face in kept}):
            faces = [f"{kind}{i}" + ":" * bool(kept[(r, kind, i)]) + ",".join(f"{v:04x}" for v in kept[(r, kind, i)])
                     for room, kind, i in sorted(kept) if room == r]
            print(f"room {r}: {len(faces)} faces")
            f.write(f"room {r} {checksum(lvl.rooms[r]):08x} {' '.join(faces)}\n")
        x0, z0, nx, nz, sectors = grid(boxes)
        if waiting:
            for s in sets[1:]:
                f.write(f"drawn {sum(1 << int(i) for i in np.flatnonzero(s)):x}\n")
            for i, of_ in zip(waiting, chosen):
                f.write(f"egg {i} {spot(lvl, i):08x} {''.join(str(of_[k]) for k in left)}\n")
        for i in still:
            cells = {s for s, k in sectors.items() if shown[(ITEM | i, "i", 0)][left[k]] == 0}
            rects = cover(cells, {(x, z) for x in range(nx) for z in range(nz)} - set(sectors), nx, nz)
            print(f"item {i}: hidden from {len(cells)} of {len(sectors)} sectors")
            if rects:
                f.write(f"unseen {i} {spot(lvl, i):08x} {' '.join(f'{v:04x}' for v in rects)}\n")
    print(path(name))


if __name__ == "__main__":
    if len(sys.argv) not in (3, 4, 5) or sys.argv[1] != "make":
        sys.exit(__doc__)
    first, _, last = sys.argv[4].partition("-") if len(sys.argv) == 5 else ("", "", "")
    make(sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 8, range(int(first), int(last) + 1) if first else None)
