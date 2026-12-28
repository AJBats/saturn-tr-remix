"""The orders of the faces inside each of Lara's parts but her head (tools/faceorder.py finds the heads'), for
tools/faceorder.txt: her whole body in the game's own poses, from any side, as VDP1 draws it, and for each part the
order that covers the fewest pixels that should show, a pixel weighed by how much its colour changes.

    python -I tools/bodyorder.py fit VIEWS      finds them and writes them to the table, the heads' kept
    python -I tools/bodyorder.py test VIEWS     wrong pixels a view, the disc's orders against the table's: those a face
        of the same part covers, and those another part's does, apart by whether the two share a bucket

ER as for a build; build/data packed; build/stepwise/vdp1lib.dll (tools/stepwise.py).
"""
import math
import os
import random
import struct
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "crunch")]
import diet  # noqa: E402
import faceorder as f  # noqa: E402
import numpy as np  # noqa: E402
import trsat  # noqa: E402
from waterline import joint_transforms  # noqa: E402

S = f.SIZE = 240
PLACE = "63e4765e"      # her hips, which her weapons' models hold at each joint that isn't theirs
LEVELS = "LEVEL1", "GYM", "LEVEL3A", "LEVEL6", "CUT1", "CUT2", "CUT4"     # every mesh of hers is in one of them
SPECIAL = "GYM", "LEVEL3A", "LEVEL6"      # those that draw her special model; the others pack it empty
DATA = os.path.join(os.environ.get("ER", ""), "disc/files/DATA")
PACKED = os.path.join(HERE, "../build/data")


class Body:
    """What faceorder.seen() draws: its faces' commands and the VRAM they read."""


def packed(name, number, faces):
    """A mesh's faces as the level packed holds them: (corners, in the packed order: a turned texture's quads start at
    another; its command's words; its triangle's flags) each."""
    with open(f"{PACKED}/{name}.MSH", "rb") as file:
        store = file.read()
    head = struct.unpack_from(">16I", store)
    record = struct.unpack_from(">H", store, head[4] + 2 * number)[0]
    at = head[6] + struct.unpack_from(">I", store, head[6] + 4 * record)[0]
    quads, triangles, cards, _ = struct.unpack_from(">4H", store, at)
    if cards or quads + triangles != len(faces):
        raise ValueError(f"{name}: mesh {number} is packed with other faces")
    out, left = [None] * len(faces), list(range(len(faces)))
    for k in range(quads + triangles):
        w = struct.unpack_from(">6H", store, at + 8 + 12 * k)
        corners = tuple(c // 8 for c in w[:4 if k < quads else 3])
        n = next(n for n in left if faces[n] == corners or (k < quads and faces[n] == corners[1:] + corners[:1]))
        left.remove(n)
        out[n] = corners, struct.unpack_from(">3I", store, head[7] + 16 * w[4]), 0 if k < quads else w[3]
    return out


def bodies():
    """Each model of hers with a mesh no earlier one has: (its name, its 15 parts' (key, vertices, faces), the VRAM)."""
    out, have = [], set()
    for name in LEVELS:
        level = trsat.load(DATA, name)
        meshes = trsat.meshes(level)
        models = [m for m in level.models if m["type"] in f.LARAS and m["count"] == 15]
        own = next(m for m in models if m["type"] in (0, 77))
        with open(f"{PACKED}/{name}.TEX", "rb") as file:
            textures = file.read()
        for m in models:
            if m["type"] == 5 and name not in SPECIAL:
                continue
            parts = []
            for j in range(15):
                k = m["start"] + j
                if not meshes[k].faces or (m["type"] not in (0, 5, 77) and f.key(meshes[k]) == PLACE):
                    k = own["start"] + j
                parts.append((f.key(meshes[k]), meshes[k].vertices, packed(name, k, [tuple(x[1]) for x in meshes[k].faces])))
            if {p[0] for p in parts} - have:
                out.append((f"{name}:{m['type']}", parts, textures))
                have |= {p[0] for p in parts}
    return out


def make(parts, textures, rotations, bones):
    """The parts posed: vertices, faces, what seen() draws, and each face's (joint, key, number in its mesh)."""
    vertices, faces, body, names = [], [], Body(), []
    body.commands, body.textures = [], textures
    at = joint_transforms(*bones, {"r": rotations, "p": [0, 0, 0]})
    for j, (key, own, packed_faces) in enumerate(parts):
        turn, move = at[j]
        first = len(vertices)
        vertices += (np.array(own, float) @ np.array(turn).T + np.array(move)).tolist()
        for i, (corners, words, flags) in enumerate(packed_faces):
            faces.append(tuple(c + first for c in corners))
            body.commands.append((words, flags))
            names.append((j, key, i))
    return vertices, faces, body, names


def view(r):
    pitch = r.uniform(-20, 60) if r.random() < 0.8 else r.uniform(-80, 85)
    return (f.rotation(r.uniform(0, 2 * math.pi), math.radians(pitch)), r.choice((900, 1300, 1800)),
            (r.uniform(-150, 150), r.uniform(-100, 100)))


def places(names, faces, orders):
    """Each face's place in the list the game draws from: the joints in turn, quads before triangles, in the orders."""
    at = {(key, i): n for key, order in orders.items() for n, i in enumerate(order)}
    line = sorted(range(len(names)), key=lambda k: (names[k][0], len(faces[k]) == 3, at.get(names[k][1:], names[k][2])))
    return {k: n for n, k in enumerate(line)}


_world = None


def start():
    global _world
    level = trsat.load(DATA, "LEVEL1")
    lara = next(m for m in level.models if m["type"] == 0)
    poses = [frame["r"] for a in diet.model_anims(level, lara) for frame in diet.keyframes(level, lara, a)]
    _world = bodies(), poses, diet.skeleton(level, lara)


def judge(job):
    """A random pose and view: {(key, face to show, face over it): cost} inside parts and buckets; and with each of the
    orders given, the wrong pixels [same part and bucket, same part, other part but same bucket, other part]."""
    seed, orders = job
    all_bodies, poses, bones = _world
    r = random.Random(seed)
    _, parts, textures = all_bodies[seed % len(all_bodies) if seed % 2 else 0]
    vertices, faces, body, names = make(parts, textures, r.choice(poses), bones)
    shown = f.seen(vertices, faces, body, view(r))
    near, first, colour = np.full(S * S, np.inf), np.full(S * S, -1), np.zeros((3, S * S), int)
    for k, (_, _, px, _, most, rgb) in enumerate(shown):
        closer = most < near[px]
        at = px[closer]
        near[at], first[at], colour[:, at] = most[closer], k, rgb[:, closer]
    pairs = {}
    for n, bucket, px, least, _, rgb in shown:
        behind = least > near[px] + f.CLOSE
        px = px[behind]
        price = 0.2 + np.minimum(np.abs(rgb[:, behind] - colour[:, px]).max(0), 10) / 10
        for k in np.unique(first[px]):
            a = names[shown[k][0]]
            if shown[k][1] == bucket and a[0] == names[n][0]:
                pairs[a[1], a[2], names[n][2]] = float(price[first[px] == k].sum())
    wrong = []
    for order in orders:
        place = places(names, faces, order)
        last, who, counts = np.full(S * S, -1.0), np.full(S * S, -1), [0] * 4
        for k in sorted(range(len(shown)), key=lambda k: (-shown[k][1], -place[shown[k][0]])):
            last[shown[k][2]], who[shown[k][2]] = shown[k][3], k
        for x in np.flatnonzero(last > near + f.CLOSE):
            a, b = shown[who[x]], shown[first[x]]
            counts[2 * (names[a[0]][0] != names[b[0]][0]) + (a[1] != b[1])] += 1
        wrong.append(counts)
    return pairs, wrong


def main():
    from multiprocessing import Pool
    what, count = sys.argv[1], int(sys.argv[2])
    with open(f.TABLE) as file:
        table = file.read()
    orders = {w[0]: [int(n) for n in w[1:]] for w in (line.split("#")[0].split() for line in table.splitlines()) if w}
    with Pool(int(os.environ.get("JOBS", "8")), start) as pool:
        if what == "test":
            got = pool.map(judge, [(10 ** 6 + s, ({}, orders)) for s in range(count)], 8)
            for i, name in enumerate(("disc", "table")):
                a = np.array([g[1][i] for g in got], float)
                print(f"{name}: wrong pixels a view, by the same part {a[:, 0].mean():.2f} in the bucket, {a[:, 1].mean():.2f} "
                      f"past it (5 or more in {100 * (a[:, :2].sum(1) >= 5).mean():.0f}% of views); by another part "
                      f"{a[:, 2].mean():.2f} in the bucket, {a[:, 3].mean():.2f} past it")
            return
        weight = defaultdict(float)
        for pairs, _ in pool.imap_unordered(judge, [(s, ()) for s in range(1, count + 1)], 8):
            for k, cost in pairs.items():
                weight[k] += cost
    lines = table.split("# her other parts")[0]
    lines += "# her other parts: tools/bodyorder.py\n"
    done = set()
    for name, parts, _ in bodies():
        for j, (key, _, faces) in enumerate(parts):
            if j == f.HEAD or key in done:
                continue
            done.add(key)
            n = range(len(faces))
            cost = [[weight.get((key, a, b), 0.0) for b in n] for a in n]
            order = [i for c in (4, 3) for i in f.least(cost, [i for i in n if len(faces[i][0]) == c])]
            lines += f"# {name}, joint {j}\n{key} {' '.join(map(str, order))}\n"
    with open(f.TABLE, "w", newline="\n") as file:
        file.write(lines)


if __name__ == "__main__":
    main()
