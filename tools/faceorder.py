"""The order a mesh's faces are kept in. Faces that share a depth bucket are drawn with the list's first on top
(renderer/facesmesh.s LINK: each goes before the last made), so where a mesh's faces lie closer together than a
bucket is deep, as on Lara's head, the order they are kept in decides what shows. As the disc has them her skin was
drawn over her hair.

tools/faceorder.txt: a line a mesh, by its geometry (key()), then its faces' numbers in their new order. The packer
(apply) puts every mesh with that geometry in it, in any level. A number with - or + is a face drawn a bucket nearer
or farther than it lies (tools/bodyorder.py nudge; renderer/faces.h SET_MORE). @-9: all of them nine nearer besides, as
Lara's boots are, which her shadow and the floor's near squares would cover, and her shins, less.

    python -I tools/faceorder.py [VIEWS]    finds the orders of Lara's heads again and writes the file: over random
        views, how many pixels each face should cover of each other in its bucket; then the order against fewest
"""
import math
import os
import struct
import sys
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
TABLE = os.path.join(HERE, "faceorder.txt")
HEAD = 14           # Lara's joint
HEAD_VERTICES = 46  # her head's, where a model has it (her weapons' hold her hips there)
MORE = 2            # texels: 1 leaves gaps, 3 show as spikes with the camera close
LARAS = (0, 1, 2, 3, 4, 5, 77)      # her models: herself, with each weapon, her level's own; a cutscene's
SIZE, FOCAL = 160, 232.0
CLOSE = 2           # units of depth not counted as one face behind another
TEXTURES, GOURAUD = 71808, 0x400     # in VDP1 VRAM: saturn/vram.h VRAM_TEX_BASE; a table the level leaves free


def key(mesh):
    faces = [tuple(f[1]) for f in mesh.faces]
    return f"{zlib.crc32(repr(([tuple(v) for v in mesh.vertices], faces)).encode()):08x}"


def table():
    """{mesh's key: its order}, {mesh's key: its faces' nudges, in that order}."""
    orders, nudges = {}, {}
    with open(TABLE) as f:
        for words in (line.split("#")[0].split() for line in f):
            if words:
                every = sum(int(w[1:]) for w in words[1:] if w[0] == "@")
                faces = [w for w in words[1:] if w[0] != "@"]
                orders[words[0]] = [int(n.rstrip("+-")) for n in faces]
                nudges[words[0]] = [every + n.count("+") - n.count("-") for n in faces]
    return orders, nudges


def apply(meshes):
    """The meshes (trsat.meshes) the table names, their faces in its order and mesh.nudges theirs; how many."""
    orders, nudges = table()
    made = {}
    for mesh in meshes:
        if mesh.faces and id(mesh) not in made:
            order = orders.get(key(mesh))
            made[id(mesh)] = order is not None
            if order is not None:
                if sorted(order) != list(range(len(mesh.faces))):
                    raise ValueError("faceorder.txt: an order without all of its mesh's faces")
                if any(nudges[key(mesh)]):
                    mesh.nudges = nudges[key(mesh)]
                mesh.faces = [mesh.faces[n] for n in order]
    return sum(made.values())


def lengthen(lvl, meshes, variants):
    """The heads' textured triangles drawn a little past their far edge. VDP1 draws each as a parallelogram whose rows
    end codes stop at the triangle's edge; shrunk, several texels to a pixel, a row could stop a pixel short, and the
    floor showed through her hair. Each row's last texel goes on for MORE more, in lvl's object textures.
    variants: pack_level.TRIANGLE_VARIANT. How many textures."""
    import trsat
    rows = set()
    for m in lvl.models:
        if m["type"] not in LARAS or m["count"] != 15:
            continue
        mesh = meshes[m["start"] + HEAD]
        if len(mesh.vertices) != HEAD_VERTICES:
            continue
        for ftype, corners, flags in mesh.faces:
            if len(corners) == 3 and ftype not in (trsat.MESH_T_COLOR, trsat.MESH_T_TEX_WHOLE):
                t = lvl.object_textures[flags & 0x0FFF]
                rows.add((t["sub"][variants[flags >> 12] - 1] * 8, t["w"], t["h"]))
    data = bytearray(lvl.object_tex_data)
    for at, w, h in rows:
        for y in range(at, at + w * h // 2, w // 2):
            row = [b >> s & 15 for b in data[y:y + w // 2] for s in (4, 0)]
            end = row.index(15) if 15 in row else w
            if 0 < end < w:
                row[end:end + MORE] = [row[end - 1]] * (min(end + MORE, w) - end)
                data[y:y + w // 2] = bytes(row[i] << 4 | row[i + 1] for i in range(0, w, 2))
    lvl.object_tex_data = bytes(data)
    return len(rows)


def rotation(heading, pitch):
    c, s, cp, sp = math.cos(heading), math.sin(heading), math.cos(pitch), math.sin(pitch)
    return ((c, 0, -s), (-sp * s, cp, -sp * c), (cp * s, sp, cp * c))


def views(count, seed):
    import random
    r = random.Random(seed)
    return [(rotation(r.uniform(0, 2 * math.pi), math.radians(r.uniform(-30, 60))), r.choice((500, 800, 1200, 1700)),
             (r.uniform(-150, 150), r.uniform(-150, 150))) for _ in range(count)]


class Head:
    """A mesh as a packed level keeps it (DATA/<level>.MSH and .TEX), its faces' VDP1 commands ready but for their
    corners, and the VDP1 VRAM they read."""

    def __init__(self, folder, name, number, faces):
        with open(os.path.join(folder, name + ".MSH"), "rb") as f:
            store = f.read()
        head = struct.unpack_from(">16I", store)
        record = struct.unpack_from(">H", store, head[4] + 2 * number)[0]
        at = head[6] + struct.unpack_from(">I", store, head[6] + 4 * record)[0]
        quads, triangles, cards, _ = struct.unpack_from(">4H", store, at)
        if cards or quads + triangles != len(faces):
            raise ValueError(f"{name}: mesh {number} is packed with other faces")
        self.commands = [None] * len(faces)
        left = list(range(len(faces)))
        for k in range(quads + triangles):
            f = struct.unpack_from(">6H", store, at + 8 + 12 * k)
            corners = tuple(c // 8 for c in f[:4 if k < quads else 3])
            n = next(n for n in left if faces[n] == corners)
            left.remove(n)
            self.commands[n] = (struct.unpack_from(">3I", store, head[7] + 16 * f[4]), 0 if k < quads else f[3])
        with open(os.path.join(folder, name + ".TEX"), "rb") as f:
            self.textures = f.read()


def corners_of(corners, flags, x, y):
    """The four corners the game gives VDP1 for a face (facesmesh.s), on the frame, and its A's and C's vertices, which
    its bucket is of."""
    if len(corners) == 4:
        return [(x[i], y[i]) for i in corners], corners[0], corners[2]
    a, b, c = corners
    if not flags & 1:       # TRI_PARALLELOGRAM
        return [(x[i], y[i]) for i in (a, b, c, c)], a, c
    if flags & 4:           # TRI_SWAP
        b, c = c, b
    fourth = (x[b] + x[c] - x[a], y[b] + y[c] - y[a])
    at = [(x[i], y[i]) for i in (a, b, c)]
    if flags & 2:           # TRI_V0_AT_D
        return [at[1], fourth, at[2], at[0]], a, c
    return [at[0], at[1], fourth, at[2]], a, c


_vdp1 = None


def seen(vertices, faces, head, view):
    """The faces a view shows, as the game makes them and VDP1 draws them: (number, bucket, pixels, the least depth
    each may have, the most, colours)."""
    global _vdp1
    import ctypes
    import numpy as np
    import depthstudy
    if _vdp1 is None:
        _vdp1 = depthstudy.Vdp1(dll=depthstudy.VDP1LIB)
    if _vdp1.__dict__.get("head") is not head.textures:
        _vdp1.head = head.textures
        _vdp1.vram[:] = 0
        words = np.frombuffer(head.textures, dtype=">u2")
        _vdp1.vram[TEXTURES // 2:TEXTURES // 2 + len(words)] = words
        _vdp1.vram[GOURAUD // 2:GOURAUD // 2 + 4] = 0x4210       # no change
    v = _vdp1
    back = ctypes.c_int32(-1)
    v.reset()
    for command, x, y in ((9, SIZE - 1, SIZE - 1), (10, 0, 0)):     # the clip, the local coordinates
        v.vram[:16] = 0
        v.vram[0] = command
        v.vram[10 if command == 9 else 6], v.vram[11 if command == 9 else 7] = x, y
        v.step(0, back)
    turn, distance, off = view
    p = np.array(vertices, float) @ np.array(turn).T + np.array([off[0], off[1], distance])
    z = np.rint(p[:, 2]).astype(int)
    sx, sy = (np.rint(FOCAL * p[:, k] / p[:, 2]).astype(int) for k in (0, 1))
    cx, cy = (round(FOCAL * off[k] / distance) - SIZE // 2 for k in (0, 1))
    out = []
    for n, corners in enumerate(faces):
        i = list(corners)
        x, y = sx[i], sy[i]
        if (x[1] - x[0]) * (y[2] - y[0]) - (x[2] - x[0]) * (y[1] - y[0]) <= 0:
            continue
        words, flags = head.commands[n]
        xy, a, c = corners_of(corners, flags, sx, sy)
        side = int(sx[a] + sx[c])          # faces.h facesFan
        bucket = int(z[a] + z[c]) * (1680 + side * side // 256) >> 16
        v.vram[:16] = 0
        v.vram[0] = words[0] >> 16 & 0x0FFF
        for k, w in enumerate(words[1:]):
            v.vram[2 + 2 * k], v.vram[3 + 2 * k] = w >> 16, w & 0xFFFF
        for k, (px, py) in enumerate(xy):
            v.vram[6 + 2 * k], v.vram[7 + 2 * k] = (px - cx) & 0xFFFF, (py - cy) & 0xFFFF
        v.vram[14] = GOURAUD // 8
        frame = v.fb[:SIZE, :SIZE]
        drawn = np.zeros((SIZE, SIZE), bool)
        for empty in (0xFC1F, 0x83E0):
            frame[:] = empty
            v.step(0, back)
            drawn |= frame != empty
        px = np.flatnonzero(drawn)
        if not len(px):
            continue
        colour = frame.ravel()[px].astype(int)
        depths = z[i]
        flat = depthstudy.plane([(int(x[k]) - cx, int(y[k]) - cy) for k in range(len(i))] + [(0, 0)] * (4 - len(i)),
                                [int(d) for d in depths] + [1] * (4 - len(i)), [True] * len(i) + [False] * (4 - len(i)))
        if flat is None:
            least_z = most_z = np.full(len(px), depths.mean())
        else:       # a pixel either way: VDP1's lines don't stop at a face's true edge
            w = flat[0] * (px % SIZE) + flat[1] * (px // SIZE) + flat[2]
            slack = abs(flat[0]) + abs(flat[1])
            least_z = np.clip(1 / np.maximum(w + slack, 1e-6), depths.min(), depths.max())
            most_z = np.clip(1 / np.maximum(w - slack, 1e-6), depths.min(), depths.max())
        out.append((n, bucket, px, least_z, most_z, np.stack([colour >> s & 31 for s in (0, 5, 10)])))
    return out


def over(job):
    """{(a, b): what it costs to have b, in a's bucket, over a, the nearest: a pixel by how much its colour changes};
    and by each of the orders given, the pixels drawn wrong and what they cost."""
    import numpy as np
    vertices, faces, head, view, orders = job
    shown = seen(vertices, faces, head, view)
    near = np.full(SIZE * SIZE, np.inf)
    first = np.full(SIZE * SIZE, -1)
    colour = np.zeros((3, SIZE * SIZE), int)
    for k, (_, _, px, _, most, rgb) in enumerate(shown):
        closer = most < near[px]
        at = px[closer]
        near[at], first[at], colour[:, at] = most[closer], k, rgb[:, closer]

    def cost(px, rgb):
        return 0.2 + np.minimum(np.abs(rgb - colour[:, px]).max(0), 10) / 10

    pairs = {}
    for f in shown:
        behind = f[3] > near[f[2]] + CLOSE
        px = f[2][behind]
        price = cost(px, f[5][:, behind])
        for a in np.unique(first[px]):
            if shown[a][1] == f[1]:
                pairs[shown[a][0], f[0]] = float(price[first[px] == a].sum())
    got = []
    for order in orders:
        place = {f: k for k, f in enumerate(order)}
        last = np.full(SIZE * SIZE, -1.0)
        price = np.zeros(SIZE * SIZE)
        for f in sorted(shown, key=lambda f: (-f[1], -place[f[0]])):
            last[f[2]] = f[3]
            price[f[2]] = cost(f[2], f[5])
        wrong = last > near + CLOSE
        got.append((int(wrong.sum()), float(price[wrong].sum())))
    return pairs, got, int(np.isfinite(near).sum())


def least(weight, group):
    """group's order with the least weight[a][b] (a should be over b) lost to b before a: a face at a time to its best
    place, until none moves."""
    order = sorted(group, key=lambda a: sum(weight[b][a] - weight[a][b] for b in group))
    moved = True
    while moved:
        moved = False
        for a in list(order):
            at = order.index(a)
            rest = order[:at] + order[at + 1:]
            cost, costs = 0, [0]
            for b in rest:
                cost += weight[a][b] - weight[b][a]
                costs.append(cost)
            best = min(range(len(costs)), key=costs.__getitem__)
            if costs[best] < costs[at]:
                order = rest[:best] + [a] + rest[best:]
                moved = True
    return order


def main():
    from multiprocessing import Pool
    sys.path[:0] = [HERE, os.path.join(HERE, "crunch")]
    import trsat
    count = int(sys.argv[1]) if len(sys.argv) > 1 else 3000
    packed = sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, "../build/data")
    data = os.path.join(os.environ["ER"], "disc/files/DATA")
    heads = {}
    for name in sorted(n[:-4] for n in os.listdir(packed) if n.endswith(".MSH")):
        level = trsat.load(data, name)
        meshes = trsat.meshes(level)
        for m in level.models:
            number = m["start"] + HEAD
            if m["type"] in LARAS and m["count"] == 15 and len(meshes[number].vertices) == HEAD_VERTICES:
                heads.setdefault(key(meshes[number]), (meshes[number], name, number, []))[3].append(f"{name}:{m['type']}")
    lines = []
    with Pool(int(os.environ.get("JOBS", "8"))) as pool:
        for k, (mesh, name, number, where) in heads.items():
            faces = [tuple(f[1]) for f in mesh.faces]
            n = len(faces)
            head = Head(packed, name, number, faces)
            # the packer keeps the quads before the triangles
            groups = [[i for i in range(n) if len(faces[i]) == c] for c in (4, 3)]
            weight = [[0] * n for _ in range(n)]
            for pairs, _, _ in pool.imap_unordered(over, [(mesh.vertices, faces, head, v, ()) for v in views(count, 1)], 16):
                for (a, b), cost in pairs.items():
                    weight[a][b] += cost
            order = least(weight, groups[0]) + least(weight, groups[1])
            tests = [(mesh.vertices, faces, head, v, (groups[0] + groups[1], order)) for v in views(count // 2, 2)]
            got = [g for _, g, px in pool.imap_unordered(over, tests, 16) if px]
            said = [f"{sum(g[i][j] for g in got) / len(got):.2f}" for j in (0, 1) for i in (0, 1)]
            many = [100 * sum(g[i][0] >= 5 for g in got) / len(got) for i in (0, 1)]
            print(f"{k} {n} faces, {' '.join(where)}: wrong pixels a view {said[0]} -> {said[1]}, by colour {said[2]} -> "
                  f"{said[3]}, views with 5 or more {many[0]:.0f}% -> {many[1]:.0f}%, most {max(g[0][0] for g in got)} -> "
                  f"{max(g[1][0] for g in got)}", flush=True)
            lines.append(f"# Lara's head, {where[0]} and {len(where) - 1} more\n{k} {' '.join(map(str, order))}\n")
    with open(TABLE) as f:
        _, mark, others = f.read().partition("# her other parts")
    with open(TABLE, "w", newline="\n") as f:
        f.write("# meshes' faces in the order they are kept: tools/faceorder.py\n" + "".join(lines) + mark + others)


if __name__ == "__main__":
    main()
