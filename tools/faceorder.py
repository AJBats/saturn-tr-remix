"""The order a mesh's faces are kept in. Faces that share a depth bucket are drawn with the list's first on top
(renderer/facesmesh.s LINK: each goes before the last made), so where a mesh's faces lie closer together than a
bucket is deep, as on Lara's head, the order they are kept in decides what shows. As the disc has them her skin was
drawn over her hair.

tools/faceorder.txt: a line a mesh, by its geometry (key()), then its faces' numbers in their new order. The packer
(apply) puts every mesh with that geometry in it, in any level.

    python -I tools/faceorder.py [VIEWS]    finds the orders of Lara's heads again and writes the file: over random
        views, how many pixels each face should cover of each other in its bucket; then the order against fewest
"""
import math
import os
import sys
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
TABLE = os.path.join(HERE, "faceorder.txt")
HEAD = 14           # Lara's joint
LARAS = (0, 1, 2, 3, 4, 5, 77)      # her models: herself, with each weapon, her level's own; a cutscene's
SIZE, FOCAL = 160, 232.0
CLOSE = 2           # units of depth not counted as one face behind another


def key(mesh):
    faces = [tuple(f[1]) for f in mesh.faces]
    return f"{zlib.crc32(repr(([tuple(v) for v in mesh.vertices], faces)).encode()):08x}"


def apply(meshes):
    """The meshes (trsat.meshes) the table names, their faces in its order; how many."""
    with open(TABLE) as f:
        orders = {w[0]: [int(n) for n in w[1:]] for w in (line.split("#")[0].split() for line in f) if w}
    made = {}
    for mesh in meshes:
        if mesh.faces and id(mesh) not in made:
            order = orders.get(key(mesh))
            made[id(mesh)] = order is not None
            if order is not None:
                if sorted(order) != list(range(len(mesh.faces))):
                    raise ValueError("faceorder.txt: an order without all of its mesh's faces")
                mesh.faces = [mesh.faces[n] for n in order]
    return sum(made.values())


def rotation(heading, pitch):
    c, s, cp, sp = math.cos(heading), math.sin(heading), math.cos(pitch), math.sin(pitch)
    return ((c, 0, -s), (-sp * s, cp, -sp * c), (cp * s, sp, cp * c))


def views(count, seed):
    import random
    r = random.Random(seed)
    return [(rotation(r.uniform(0, 2 * math.pi), math.radians(r.uniform(-30, 60))), r.choice((500, 800, 1200, 1700)),
             (r.uniform(-150, 150), r.uniform(-150, 150))) for _ in range(count)]


def seen(vertices, faces, view):
    """The faces a view shows, as the game makes them: (number, corners on the frame, their depths, bucket)."""
    import numpy as np
    turn, distance, off = view
    p = np.array(vertices, float) @ np.array(turn).T + np.array([off[0], off[1], distance])
    z, sx, sy = np.rint(p[:, 2]), np.rint(FOCAL * p[:, 0] / p[:, 2]), np.rint(FOCAL * p[:, 1] / p[:, 2])
    cx, cy = np.rint(FOCAL * off[0] / distance), np.rint(FOCAL * off[1] / distance)
    out = []
    for n, corners in enumerate(faces):
        i = list(corners)
        x, y = sx[i], sy[i]
        if (x[1] - x[0]) * (y[2] - y[0]) - (x[2] - x[0]) * (y[1] - y[0]) <= 0:
            continue
        side = x[0] + x[2]          # faces.h facesFan
        bucket = int((z[i[0]] + z[i[2]]) * (1680 + side * side // 256)) >> 16
        out.append((n, x - cx + SIZE // 2, y - cy + SIZE // 2, z[i], bucket))
    return out


def raster(x, y, z):
    """A face's depth at each pixel, infinite off it: its triangles, 1 / z even over the frame."""
    import numpy as np
    out = np.full((SIZE, SIZE), np.inf, np.float32)
    for t in ((0, 1, 2), (0, 2, 3))[:len(x) - 2]:
        i = list(t)
        X, Y, Z = x[i], y[i], 1 / z[i]
        area = (X[1] - X[0]) * (Y[2] - Y[0]) - (X[2] - X[0]) * (Y[1] - Y[0])
        x0, x1 = int(max(X.min(), 0)), int(min(X.max(), SIZE - 1))
        y0, y1 = int(max(Y.min(), 0)), int(min(Y.max(), SIZE - 1))
        if not area or x1 < x0 or y1 < y0:
            continue
        gy, gx = np.mgrid[y0:y1 + 1, x0:x1 + 1]
        a = ((X[1] - gx) * (Y[2] - gy) - (X[2] - gx) * (Y[1] - gy)) / area
        b = ((X[2] - gx) * (Y[0] - gy) - (X[0] - gx) * (Y[2] - gy)) / area
        c = 1 - a - b
        on = (a >= -1e-9) & (b >= -1e-9) & (c >= -1e-9)
        part = out[y0:y1 + 1, x0:x1 + 1]
        part[on] = np.minimum(part[on], (1 / (a * Z[0] + b * Z[1] + c * Z[2]))[on])
    return out


def over(job):
    """{(a, b): pixels where a is the nearest and b, in its bucket, lies behind it}; and the same of the pixels drawn
    wrong by each of the orders given."""
    import numpy as np
    vertices, faces, view, orders = job
    shown = seen(vertices, faces, view)
    if not shown:
        return {}, [0] * len(orders), 0
    z = np.stack([raster(*f[1:4]) for f in shown])
    near, first = z.min(0), z.argmin(0)
    pairs = {}
    for n, f in enumerate(shown):
        behind = np.isfinite(z[n]) & (z[n] > near + CLOSE)
        for a, count in zip(*np.unique(first[behind], return_counts=True)):
            if shown[a][4] == f[4]:
                pairs[shown[a][0], f[0]] = int(count)
    wrong = []
    for order in orders:
        place = {f: k for k, f in enumerate(order)}
        last = np.full((SIZE, SIZE), np.nan, np.float32)
        for n in sorted(range(len(shown)), key=lambda n: (-shown[n][4], -place[shown[n][0]])):
            on = np.isfinite(z[n])
            last[on] = z[n][on]
        wrong.append(int((last > near + CLOSE).sum()))
    return pairs, wrong, int(np.isfinite(near).sum())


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
    sys.path[:0] = [HERE]
    import trsat
    count = int(sys.argv[1]) if len(sys.argv) > 1 else 2000
    data = os.environ.get("DATA") or os.path.join(os.environ["ER"], "disc/files/DATA")
    heads = {}
    for name in sorted(n[:-4] for n in os.listdir(data) if n.endswith(".SAT")):
        level = trsat.load(data, name)
        meshes = trsat.meshes(level)
        for m in level.models:
            if m["type"] in LARAS and m["count"] == 15 and len(meshes[m["start"] + HEAD].vertices) == 46:
                head = meshes[m["start"] + HEAD]
                heads.setdefault(key(head), (head, []))[1].append(f"{name}:{m['type']}")
    lines = []
    with Pool(int(os.environ.get("JOBS", "6"))) as pool:
        for k, (head, where) in heads.items():
            faces = [tuple(f[1]) for f in head.faces]
            n = len(faces)
            # the packer keeps the quads before the triangles
            groups = [[i for i in range(n) if len(faces[i]) == c] for c in (4, 3)]
            weight = [[0] * n for _ in range(n)]
            for pairs, _, _ in pool.imap_unordered(over, [(head.vertices, faces, v, ()) for v in views(count, 1)], 8):
                for (a, b), px in pairs.items():
                    weight[a][b] += px
            order = least(weight, groups[0]) + least(weight, groups[1])
            tests = [(head.vertices, faces, v, (groups[0] + groups[1], order)) for v in views(count // 2, 2)]
            got = [(w, px) for _, w, px in pool.imap_unordered(over, tests, 8)]
            mean = [sum(w[i] for w, px in got if px) / len(got) for i in (0, 1)]
            many = [100 * sum(w[i] >= 5 for w, px in got if px) / len(got) for i in (0, 1)]
            print(f"{k} {n} faces, {' '.join(where)}: wrong pixels a view {mean[0]:.2f} -> {mean[1]:.2f}, "
                  f"views with 5 or more {many[0]:.0f}% -> {many[1]:.0f}%, "
                  f"most {max(w[0] for w, _ in got)} -> {max(w[1] for w, _ in got)}", flush=True)
            lines.append(f"# Lara's head, {where[0]} and {len(where) - 1} more\n{k} {' '.join(map(str, order))}\n")
    with open(TABLE, "w", newline="\n") as f:
        f.write("# meshes' faces in the order they are kept: tools/faceorder.py\n" + "".join(lines))


if __name__ == "__main__":
    main()
