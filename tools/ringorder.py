"""The order each of the inventory's items has its faces drawn in: all of an item's meshes' together, the nearest
first, found here against a depth test, so the game sorts nothing (renderer/ring.cpp). One order can't be right from
every side, so an item has one for each eighth of a turn, those near enough the same sharing it, and one for each part
of its opening, by its frames.

tools/ringorder.txt: an item by its meshes' geometry (key()), then its orders: "side" and the eighths it is for
(eighth()), or "open" and the last of the frames it is for; then the faces, each mesh's number (m0) before its own, by
their numbers in the level's mesh. The packer puts them in every level that has the item (section()).

    python -I tools/ringorder.py            finds the orders again and writes the file; ER as for a build
    python -I tools/ringorder.py test       wrong pixels a view from other angles, the faces' own buckets against these

A view is drawn as VDP1 draws it (build/stepwise/vdp1lib.dll, tools/stepwise.py). A pixel is wrong where a face behind
the nearest by more than CLOSE covers it.
"""
import ctypes
import math
import os
import re
import struct
import sys
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
TABLE = os.path.join(HERE, "ringorder.txt")
RUN, END = 0x80, 0xFF       # in an order: a mesh's number or'ed, the faces after it are its; the last
# what one more order must save for each face it has: wrong pixels a view, spinning; over the frames of an opening, those
# it can stop at (HELD, and the last) counted HELD_FOR times
MORE_SIDE = float(os.environ.get("MORE_SIDE", "0.012"))
MORE_OPEN = float(os.environ.get("MORE_OPEN", "1.5"))
HELD, HELD_FOR = {"INV_COMPASS": (10,), "INV_PASSPORT": (4, 14, 19, 24)}, 8
NEVER = "INV_EXPLOSIVE", "INV_MAP", "INV_GAMMA", "INV_SOUND"     # models no ring has (openlara/inventory.h INV_SLOTS)
CLOSE = 2                   # units of depth
ON_TOP = 16                 # the compass's needle, sorted a bucket nearer (renderer/faces.h MESH_ON_TOP)
FOCAL, WIDTH, HEIGHT = 209.75, 352, 224
RADIUS, CAMERA_Y, CAMERA_Z, RING_Y = 688, 96, 598, -256     # openlara/inventory.h's ring, open
# the passport's meshes by its frame (openlara/inventory.h updateVisMask)
PASSPORT = ((14, 0b1010111), (18, 0b1011111), (19, 0b1011011), (23, 0b1111011), (28, 0b0111011), (99, 0b0010011))


# --- the packer's -----------------------------------------------------------

def key(meshes):
    import faceorder
    return f"{zlib.crc32(' '.join(map(faceorder.key, meshes)).encode()):08x}"


def table():
    """{an item's key: ({eighth: order}, [(last frame, order)])}, an order [(mesh, face)]."""
    out, item = {}, None
    with open(TABLE) as f:
        for words in (line.split("#")[0].split() for line in f):
            if not words:
                continue
            if words[0] not in ("side", "open"):
                item = out.setdefault(words[0], ({}, []))
                continue
            order, mesh = [], None
            for w in words[2:]:
                if w[0] == "m":
                    mesh = int(w[1:])
                else:
                    order.append((mesh, int(w)))
            if words[0] == "side":
                item[0].update((int(k), order) for k in words[1])
            else:
                item[1].append((int(words[1]), order))
    return out


def packed(order, meshes):
    """An order as the game reads it, the faces by their places in the packed mesh: its quads, then its triangles."""
    place = {}
    for m, mesh in enumerate(meshes):
        kinds = [n for count in (4, 3) for n, f in enumerate(mesh.faces) if len(f[1]) == count]
        place.update(((m, n), k) for k, n in enumerate(kinds))
    if sorted(order) != sorted(place):
        raise ValueError("ringorder.txt: an order without all of its item's faces")
    out, mesh = bytearray(), None
    for m, n in order:
        if m != mesh:
            out.append(RUN | m)
            mesh = m
        out.append(place[m, n])
    return bytes(out) + bytes([END])


def section(items):
    """The orders for the game (saturn/render.cpp ringOrder): items: (type, meshes) each. In uint16s: how many items
    have orders; for each its type << 8 | how many it has for its opening, the places in the section of its eight
    sides', then for each of its opening's, the last frame and the place; then the orders. And the types without."""
    known, rows, data, places, without = table(), [], bytearray(), {}, []
    for kind, meshes in items:
        item = known.get(key(meshes))
        if not item or any(len(m.faces) >= RUN for m in meshes):
            without.append(kind)
            continue
        rows.append((kind, [packed(item[0][k], meshes) for k in range(8)], [(f, packed(o, meshes)) for f, o in item[1]]))
    at = 2 + sum(18 + 4 * len(opens) for _, _, opens in rows)

    def put(order):
        if order not in places:
            places[order] = at + len(data)
            data.extend(order)
        return places[order]

    head = struct.pack(">H", len(rows))
    for kind, sides, opens in rows:
        head += struct.pack(">9H", kind << 8 | len(opens), *[put(o) for o in sides])
        head += b"".join(struct.pack(">2H", last, put(o)) for last, o in opens)
    return head + bytes(data) + bytes(-(at + len(data)) % 16), without


# --- an item in the ring, as the game turns and draws it ----------------------

def slots():
    """{type's name: (its distance, turn before, turns x and y, as chosen)}, from INV_SLOTS."""
    with open(os.path.join(HERE, "../openlara/inventory.h")) as f:
        rows = re.findall(r"\{ ITEM_(INV_\w+)\s*,\s*\w+\s*,\s*([^,]+),\s*([^,]+),\s*([^,]+),\s*([^,]+),\s*STR_", f.read())
    angle = lambda s: int(eval(s.strip(), {"ANGLE": lambda a: a * 65536 / 360}))
    out = {name: tuple(angle(x) for x in chosen) for name, *chosen in rows}
    out["INV_PASSPORT_CLOSED"] = out["INV_PASSPORT"]
    return out


def turn(m, i, j, a):
    s, c = math.sin(a * math.pi / 32768), math.cos(a * math.pi / 32768)
    x, y = m[:, i].copy(), m[:, j].copy()
    m[:, i], m[:, j] = x * c - y * s, y * c + x * s


def turns(m, x, y, z):
    turn(m, 0, 2, y)
    turn(m, 2, 1, x)
    turn(m, 1, 0, z)


def move(m, x, y, z):
    import numpy as np
    m[:, 3] += m[:, :3] @ np.array([x, y, z], float)


def place(round_ring, own, chosen=(0, 0, 0, 0)):
    """The matrix an item is drawn under (openlara/inventory.h drawPage): its place round the ring from the front, its
    own turn, and how far it has come to be chosen."""
    import numpy as np
    camera = np.array([0, RING_Y, RADIUS + CAMERA_Z], float)
    ahead = np.array([0, -(RING_Y + CAMERA_Y), -CAMERA_Z], float)
    ahead /= np.linalg.norm(ahead)
    right = np.array([-1.0, 0, 0])
    m = np.zeros((3, 4))
    m[:, :3] = [right, np.cross(ahead, right), ahead]
    m[:, 3] = m[:, :3] @ -camera
    turn(m, 0, 2, round_ring - 16384)
    move(m, RADIUS, 0, 0)
    turn(m, 0, 2, 16384)
    if any(chosen):
        turn(m, 2, 1, chosen[1])
        move(m, 0, 0, chosen[0])
        turns(m, -chosen[2], -chosen[3], 0)
    turn(m, 0, 2, own)
    return m


def eighth(m):
    """Which side of the item the camera is on (saturn/render.cpp ringOrder)."""
    c = -m[:, :3].T @ m[:, 3]
    return (c[0] < 0) | (c[2] < 0) << 1 | (abs(c[0]) < abs(c[2])) << 2


class Item:
    def __init__(self, level, meshes, model, name):
        import diet
        self.name, self.count = name, model["count"]
        self.meshes = meshes[model["start"]:model["start"] + self.count]
        self.nodes = [level.nodes[model["node"] + 4 * k:model["node"] + 4 * k + 4] for k in range(self.count - 1)]
        anim = level.anims[model["anim"]]
        self.last = anim["frame_end"] - anim["frame_begin"]
        size = 10 + 2 * self.count
        self.poses = []
        for frame in range(self.last + 1):
            at = (anim["frame_offset"] >> 1) + frame // max(anim["frame_rate"], 1) * size
            pose = diet.frame_at(level, at, self.count)
            self.poses.append((pose["p"], [pose["r"][3 * k:3 * k + 3] for k in range(self.count)]))
        self.faces = [(m, n, f[1]) for m, mesh in enumerate(self.meshes) for n, f in enumerate(mesh.faces)]

    def matrices(self, base, frame, needle):
        at, angles = self.poses[frame]
        m = base.copy()
        move(m, *at)
        turns(m, *angles[0])
        out, stack = [m.copy()], []
        for k, node in enumerate(self.nodes):
            if node[0] & 1:
                m = stack.pop()
            if node[0] & 2:
                stack.append(m.copy())
            move(m, *node[1:4])
            turns(m, *angles[k + 1])
            out.append(m.copy())
        if self.name == "INV_COMPASS":
            turn(out[1], 0, 2, needle)
        return out

    def shown(self, m):
        return next(mask for last, mask in PASSPORT if m <= last) if self.name == "INV_PASSPORT" else ~0


_vdp1 = None


def pixels(xy):
    """Where VDP1 draws a face."""
    global _vdp1
    import numpy as np
    if _vdp1 is None:
        import depthstudy
        _vdp1 = depthstudy.Vdp1(dll=depthstudy.VDP1LIB)
        _vdp1.reset()
        for command, at, x, y in ((9, 10, WIDTH - 1, HEIGHT - 1), (10, 6, 0, 0)):   # the clip, the local coordinates
            _vdp1.vram[:16] = 0
            _vdp1.vram[0], _vdp1.vram[at], _vdp1.vram[at + 1] = command, x, y
            _vdp1.step(0, ctypes.c_int32(-1))
    v = _vdp1
    v.vram[:16] = 0
    v.vram[0], v.vram[2], v.vram[3] = 4, 0xC0, 0xFFFF
    for k, (x, y) in enumerate(xy):
        v.vram[6 + 2 * k], v.vram[7 + 2 * k] = x & 0xFFFF, y & 0xFFFF
    v.fb[:HEIGHT, :WIDTH] = 0
    v.step(0, ctypes.c_int32(-1))
    return np.flatnonzero(v.fb[:HEIGHT, :WIDTH])


def seen(item, view):
    """The faces a view shows: (number, bucket, pixels, the least depth each may have, the most)."""
    import depthstudy
    import numpy as np
    base, frame, needle = view
    points = []
    for mesh, m in zip(item.meshes, item.matrices(base, frame, needle)):
        p = np.array(mesh.vertices, float) @ m[:, :3].T + m[:, 3]
        z = np.maximum(np.rint(p[:, 2]).astype(int), 1)
        points.append([np.floor(FOCAL * p[:, k] / p[:, 2]).astype(int) + (WIDTH, HEIGHT)[k] // 2 for k in (0, 1)] + [z])
    mask, out = item.shown(frame), []
    for n, (mesh, _, corners) in enumerate(item.faces):
        if not mask >> mesh & 1:
            continue
        x, y, z = (q[list(corners)] for q in points[mesh])
        if (x[1] - x[0]) * (y[2] - y[0]) - (x[2] - x[0]) * (y[1] - y[0]) <= 0:
            continue
        xy, depths = [(int(a), int(b)) for a, b in zip(x, y)], [int(d) for d in z]
        if len(corners) == 3:
            xy.append(xy[2])
            depths.append(depths[2])
        px = pixels(xy)
        if not len(px):
            continue
        side = xy[0][0] + xy[2][0] - 352            # faces.h facesFan
        bucket = (depths[0] + depths[2]) * (1680 + side * side // 256) >> 16
        if item.name == "INV_COMPASS" and mesh == 1:
            depths = [d - ON_TOP for d in depths]
            bucket -= 1
        flat = depthstudy.plane(xy, depths, [True] * 4)
        if flat is None:
            least_z = most_z = np.full(len(px), float(np.mean(depths)))
        else:       # a pixel either way: VDP1's lines don't stop at a face's true edge
            w = flat[0] * (px % WIDTH) + flat[1] * (px // WIDTH) + flat[2]
            slack = abs(flat[0]) + abs(flat[1])
            least_z = np.clip(1 / np.maximum(w + slack, 1e-6), min(depths), max(depths))
            most_z = np.clip(1 / np.maximum(w - slack, 1e-6), min(depths), max(depths))
        out.append((n, bucket, px, least_z, most_z))
    return out


def nearest(faces):
    import numpy as np
    near, which = np.full(WIDTH * HEIGHT, np.inf), np.full(WIDTH * HEIGHT, -1)
    for n, _, px, _, most in faces:
        closer = most < near[px]
        near[px[closer]], which[px[closer]] = most[closer], n
    return near, which


def losses(item, views):
    """[a][b]: the pixels a view that need a over b."""
    import numpy as np
    out = np.zeros((len(item.faces),) * 2)
    for view in views:
        faces = seen(item, view)
        near, which = nearest(faces)
        for n, _, px, least_z, _ in faces:
            over, count = np.unique(which[px[least_z > near[px] + CLOSE]], return_counts=True)
            out[over, n] += count
    return out / max(len(views), 1)


def wrong(faces, order, near):
    """The pixels drawn wrong with faces drawn in order, the last on top."""
    import numpy as np
    last = np.zeros(WIDTH * HEIGHT)
    for k in order:
        last[faces[k][2]] = faces[k][3]
    drawn = np.isfinite(near)
    return int((last[drawn] > near[drawn] + CLOSE).sum())


# --- the orders ----------------------------------------------------------------

def least(loss):
    """The faces' order, the first on top, that loses least: one at a time to its best place, until none moves."""
    import numpy as np
    d = loss - loss.T
    order = sorted(range(len(loss)), key=lambda a: loss[:, a].sum() - loss[a].sum())
    moved, rounds = True, 0
    while moved and rounds < 60:
        moved, rounds = False, rounds + 1
        for a in list(order):
            at = order.index(a)
            rest = order[:at] + order[at + 1:]
            costs = np.concatenate([[0], np.cumsum(d[a][rest])])
            best = int(np.argmin(costs))
            if costs[best] < costs[at] - 1e-9:
                order, moved = rest[:best] + [a] + rest[best:], True
    return order


def lost(loss, order):
    import numpy as np
    return float(np.tril(loss[np.ix_(order, order)]).sum())


def runs(order, loss, item):
    """The order with faces moved past those they never meet, for longer runs of one mesh's quads or triangles."""
    kind = [(m, len(c)) for m, _, c in item.faces]
    meet = (loss + loss.T) > 0
    left, out, now = list(order), [], None
    while left:
        free = [a for k, a in enumerate(left) if not any(meet[a][b] for b in left[:k])]
        same = [a for a in free if kind[a] == now] or [a for a in free if now and kind[a] == (now[0], 3)]
        if not same:
            most = max({kind[a] for a in free}, key=lambda q: sum(kind[a] == q for a in free))
            same = [a for a in free if kind[a] == most]
        now = kind[same[0]]
        out.append(same[0])
        left.remove(same[0])
    return out


def views_of(item, chosen, test):
    """{what the ring does: its views}, others for the test."""
    import random
    r = random.Random(test)
    off = 0.37 if test else 0.0
    needle = lambda: r.randrange(65536)
    return {
        "spinning": [(place(0, int((k + off) * 512)), 0, needle()) for k in range(128)],
        "on its way": [(place(0, int((k + off) * 2048), tuple(int(c * part / 8) for c in chosen)), 0, needle())
                       for part in (2, 4, 6) for k in range(32)],
        "round the back": [(place(int(5000 + 6500 * t + 900 * off), int((k + off) * 4096)), 0, needle())
                           for t in range(9) for k in range(16)],
        "chosen": [(place(0, 0, chosen), f, needle()) for f in range(item.last + 1) for _ in
                   range(4 if item.name == "INV_COMPASS" else 1)],
    }


def fit(job):
    import numpy as np
    item, chosen = job
    views = views_of(item, chosen, 0)
    turning = [v for name in ("spinning", "on its way", "round the back") for v in views[name]]
    of = [[v for v in turning if eighth(v[0]) == k] for k in range(8)]
    loss = [losses(item, v) for v in of]
    groups = [([k], loss[k], least(loss[k])) for k in range(8)]     # losses: the sum over its eighths
    cost = lambda g: lost(g[1], g[2])
    while len(groups) > 1:
        best = None
        for i in range(len(groups)):
            for j in range(i):
                a, b = groups[j], groups[i]
                both = (a[0] + b[0], a[1] + b[1], least(a[1] + b[1]))
                more = (cost(both) - cost(a) - cost(b)) / 8
                if best is None or more < best[0]:
                    best = more, i, j, both
        if best[0] > MORE_SIDE * len(item.faces):
            break
        groups = [g for k, g in enumerate(groups) if k not in best[1:3]] + [best[3]]
    sides = [(sorted(g[0]), runs(g[2], g[1], item)) for g in groups]
    opens = []
    if item.last:
        more = MORE_OPEN * len(item.faces)
        held = HELD.get(item.name, (item.last,))
        by = [losses(item, [v for v in views["chosen"] if v[1] == f]) * (HELD_FOR if f in held else 1)
              for f in range(item.last + 1)]
        whole = [(0.0, [])]     # the least up to each frame
        for end in range(1, len(by) + 1):
            total, tries = np.zeros_like(by[0]), []
            for start in range(end - 1, -1, -1):
                total = total + by[start]
                order = least(total)
                price = lost(total, order)
                tries.append((whole[start][0] + price + more, start, order, total.copy()))
            price, start, order, total = min(tries, key=lambda t: t[0])
            whole.append((price, whole[start][1] + [(end - 1, runs(order, total, item))]))
        opens = whole[-1][1]
    return sides, opens


def test(job):
    """{what the ring does: (wrong pixels by the faces' buckets, by these orders) of each view}"""
    item, chosen, sides, opens = job
    names = {(m, n): k for k, (m, n, _) in enumerate(item.faces)}
    sides = {k: [names[f] for f in o] for k, o in sides.items()}
    opens = [(last, [names[f] for f in o]) for last, o in opens]
    out = {}
    for name, views in views_of(item, chosen, 1).items():
        for view in views:
            faces = seen(item, view)
            near, _ = nearest(faces)
            at = {f[0]: k for k, f in enumerate(faces)}
            order = next(o for last, o in opens if view[1] <= last) if view[1] and opens else sides[eighth(view[0])]
            out.setdefault(name, []).append(
                (wrong(faces, sorted(range(len(faces)), key=lambda k: (-faces[k][1], -faces[k][0])), near),
                 wrong(faces, [at[n] for n in reversed(order) if n in at], near)))
    return out


def items():
    """{an item's key: (item, what it is chosen with, the levels' names)}, for every model the ring draws."""
    import trsat
    data = os.path.join(os.environ["ER"], "disc/files/DATA")
    chosen = slots()
    types = trsat.item_types()
    names = {v: k for k, v in (types.items() if isinstance(types, dict) else ((n, k) for k, n in enumerate(types)))}
    out = {}
    for level_name in sorted(n[:-4] for n in os.listdir(os.path.join(HERE, "../build/data")) if n.endswith(".MSH")):
        level = trsat.load(data, level_name)
        meshes = trsat.meshes(level)
        import faceorder
        faceorder.apply(meshes)
        for model in level.models:
            name = names.get(model["type"], "")
            if name not in chosen:
                continue
            item = Item(level, meshes, model, name)
            out.setdefault(key(item.meshes), (item, chosen[name], []))[2].append(level_name)
    return out


def main():
    from multiprocessing import Pool
    sys.path[:0] = [HERE, os.path.join(HERE, "crunch")]
    every = items()
    with Pool(int(os.environ.get("JOBS", "6"))) as pool:
        if sys.argv[1:] != ["test"]:
            lines = ["# the inventory's items' faces, the nearest first: tools/ringorder.py\n"]
            for (k, (item, _, levels)), (sides, opens) in zip(every.items(), pool.imap(fit, [v[:2] for v in every.values()])):
                def text(order):
                    out, mesh = [], None
                    for m, n, _ in (item.faces[a] for a in order):
                        out += ([f"m{m}"] if m != mesh else []) + [str(n)]
                        mesh = m
                    return " ".join(out)
                lines.append(f"# {item.name}, {levels[0]}" + (f" and {len(levels) - 1} more" if levels[1:] else "") + f"\n{k}\n")
                lines += [f"side {''.join(map(str, eighths))} {text(o)}\n" for eighths, o in sides]
                lines += [f"open {last} {text(o)}\n" for last, o in opens]
                print(item.name, k, len(item.faces), "faces,", len(sides), "orders turning,", len(opens), "opening", flush=True)
            with open(TABLE, "w", newline="\n") as f:
                f.writelines(lines)
        for name in sorted({name for _, _, names in every.values() for name in names}):
            have = [(0, item.meshes) for item, _, names in every.values() if name in names]
            print(name, len(section(have)[0]), "bytes of orders")
        known = table()
        jobs = [(item, chosen, *known[k]) for k, (item, chosen, _) in every.items()]
        print("wrong pixels a view, by the faces' own buckets -> in these orders (the most)")
        for (item, *_), (k, (_, _, levels)), got in zip(jobs, every.items(), pool.imap(test, jobs)):
            print(f"{item.name:20} {levels[0]:9}" + "  ".join(
                f"{name} {sum(a for a, _ in g) / len(g):.1f} -> {sum(b for _, b in g) / len(g):.1f} ({max(b for _, b in g)})"
                for name, g in got.items()), flush=True)


if __name__ == "__main__":
    main()
