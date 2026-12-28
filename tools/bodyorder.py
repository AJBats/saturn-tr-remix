"""The orders of the faces inside each of Lara's parts but her head (tools/faceorder.py finds the heads'), for
tools/faceorder.txt: her whole body in the game's own poses, from any side, as VDP1 draws it, and for each part the
order that covers the fewest pixels that should show, a pixel weighed by how much its colour changes.

Then what one part covers of another, her thighs of her hips as she runs: a face lies in the bucket of its own middle,
too coarse for parts that meet. Each face goes a bucket nearer or farther than it lies, or neither, which of them
worked out here as well, against the fewest pixels again. The faces of a part with the same nudge are a set of their
own (renderer/faces.h SET_MORE), so a part has few: GROUP is what one more must save.

    python -I tools/bodyorder.py fit VIEWS      finds them and writes them to the table, the heads' kept
    python -I tools/bodyorder.py test VIEWS     wrong pixels a view, the disc's orders against the table's: those a face
        of the same part covers, and those another part's does, apart by whether the two share a bucket

    python -I tools/bodyorder.py nudge VIEWS    finds the nudges, the orders in the table kept, and writes them to it
    python -I tools/bodyorder.py score VIEWS    wrong pixels a view without the nudges and with them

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
import facepack  # noqa: E402
import numpy as np  # noqa: E402
import trsat  # noqa: E402
from waterline import joint_transforms  # noqa: E402

S = f.SIZE = 240
PLACE = "63e4765e"      # her hips, which her weapons' models hold at each joint that isn't theirs
LEVELS = "LEVEL1", "GYM", "LEVEL3A", "LEVEL6", "CUT1", "CUT2", "CUT4"     # every mesh of hers is in one of them
SPECIAL = "GYM", "LEVEL3A", "LEVEL6"      # those that draw her special model; the others pack it empty
DATA = os.path.join(os.environ.get("ER", ""), "disc/files/DATA")
GROUP = float(os.environ.get("GROUP", "0.05"))      # pixels a view, by colour
HOLSTERS = 1, 4     # her thighs: with a gun put away, that gun's model's
LEAD = 9        # buckets her shins and feet go ahead of the rest of her on a floor (renderer/vertices.cpp verticesFlagsOf)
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
    out, left, more = [None] * len(faces), list(range(len(faces))), True
    while more:
        quads, triangles, cards, _ = struct.unpack_from(">4H", store, at)
        more, triangles = triangles & facepack.SET_MORE, triangles & ~facepack.SET_MORE
        if cards or quads + triangles > len(left):
            raise ValueError(f"{name}: mesh {number} is packed with other faces")
        for k in range(quads + triangles):
            w = struct.unpack_from(">6H", store, at + 8 + 12 * k)
            corners = tuple(c // 8 for c in w[:4 if k < quads else 3])
            n = next(n for n in left if faces[n] == corners or (k < quads and faces[n] == corners[1:] + corners[:1]))
            left.remove(n)
            out[n] = corners, struct.unpack_from(">3I", store, head[7] + 16 * w[4]), 0 if k < quads else w[3]
        at += 8 + 12 * (quads + triangles)
    if left:
        raise ValueError(f"{name}: mesh {number} is packed with other faces")
    return out


def bodies():
    """First herself as she mostly is, LEVEL1's with the pistols in their holsters; then each model of hers with a mesh
    no earlier one has: (its name, its 15 parts' (key, vertices, faces), the VRAM)."""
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
    (_, herself, textures), (_, pistols, _) = out[:2]
    return [("holstered", [(pistols if j in HOLSTERS else herself)[j] for j in range(15)], textures)] + out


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


_running = None


def nudge_start():
    """start(), and her run's poses, the main ones."""
    global _running
    start()
    level = trsat.load(DATA, "LEVEL1")
    lara = next(m for m in level.models if m["type"] == 0)
    _running = [frame["r"] for frame in diet.keyframes(level, lara, 0)]


def scene(seed):
    """A pose and view as play has them, half of them her run and most of those from behind: what it is, the faces
    shown, each one's (joint, key, number), its bucket with the game's lead, and by pixel the nearest and its colour."""
    all_bodies, poses, bones = _world
    r = random.Random(seed * 7 + 1)
    kind = seed % 5
    n = 0 if seed % 3 else r.randrange(len(all_bodies))     # as nudge_main's share has it
    turn = r.uniform(-45, 45) if kind < 2 else r.uniform(45, 315) if kind == 2 else r.uniform(0, 360)
    pitch = r.uniform(0, 35) if kind < 3 else r.uniform(-20, 60)
    turn = f.rotation(math.radians(turn), math.radians(pitch))
    away = (r.choice((900, 1300, 1700)) if r.random() < 0.85 else r.choice((500, 2600)),
            (r.uniform(-60, 60), r.uniform(-40, 40)))
    pose = r.choice(_running if kind < 3 else poses)
    _, parts, textures = all_bodies[n]
    vertices, faces, body, names = make(parts, textures, pose, bones)
    shown = f.seen(vertices, faces, body, (turn, *away))
    # her shins and feet ahead, but where one is seen behind the rest of her (vertices.cpp shinBehind)
    joints = [np.array(move) @ np.array(turn).T for _, move in joint_transforms(*bones, {"r": pose, "p": [0, 0, 0]})]
    behind = any((joints[k][2] + joints[k + 1][2]) / 2 - joints[0][2] > -50 and
                 (joints[k][1] + joints[k + 1][1]) / 2 - joints[0][1] < 250 for k in (2, 5))
    lead = 0 if behind or r.random() < 0.2 else LEAD
    buckets = [s[1] - lead * (names[s[0]][0] in (2, 3, 5, 6)) for s in shown]
    near, first, colour = np.full(S * S, np.inf), np.full(S * S, -1), np.zeros((3, S * S), int)
    for k, (_, _, px, _, most, rgb) in enumerate(shown):
        closer = most < near[px]
        at = px[closer]
        near[at], first[at], colour[:, at] = most[closer], k, rgb[:, closer]
    what = "her other models" if n else \
        ("her run, from behind", "her run, from behind", "her run, other sides", "any pose", "any pose")[kind]
    return what, shown, [names[s[0]] for s in shown], buckets, near, first, colour


def overlaps(seed):
    """scene(seed)'s {(face to show, face over it if drawn later: (joint, key, number) each, buckets the first is
    farther): cost}."""
    _, shown, names, buckets, near, first, colour = scene(seed)
    out = defaultdict(float)
    for k, (_, _, px, least, _, rgb) in enumerate(shown):
        behind = least > near[px] + f.CLOSE
        px = px[behind]
        price = 0.2 + np.minimum(np.abs(rgb[:, behind] - colour[:, px]).max(0), 10) / 10
        for a in np.unique(first[px]):
            apart = buckets[a] - buckets[k]
            if abs(apart) <= 2:
                out[names[a], names[k], apart] += float(price[first[px] == a].sum())
    return list(out.items())


def kept(nudge):
    """A nudge's set's place among the mesh's (facepack.nudged)."""
    return nudge % 3


def in_mesh(all_bodies, orders):
    """{(key, number): its place among its mesh's faces of its nudge}."""
    out = {}
    for _, parts, _ in all_bodies:
        for key, _, faces in parts:
            at = {n: k for k, n in enumerate(orders.get(key, range(len(faces))))}
            out.update({(key, n): (len(x[0]) == 3) * 1000 + at[n] for n, x in enumerate(faces)})
    return out


def score(job):
    """scene(seed) drawn with each of the nudges given: wrong pixels in all, inside a part, a thigh over the hips, the
    hips over a thigh."""
    seed, tables, orders = job
    place = in_mesh(_world[0], orders)
    what, shown, names, buckets, near, first, _ = scene(seed)
    out = []
    for nudges in tables:
        def list_place(k):
            nudge = nudges.get(names[k][1:], 0)
            return buckets[k] + nudge, names[k][0], kept(nudge), place[names[k][1:]]
        last, who = np.full(S * S, -1.0), np.full(S * S, -1)
        for k in sorted(range(len(shown)), key=list_place, reverse=True):
            last[shown[k][2]], who[shown[k][2]] = shown[k][3], k
        counts = [0] * 4
        for x in np.flatnonzero(last > near + f.CLOSE):
            a, b = names[first[x]][0], names[who[x]][0]
            counts[0] += 1
            counts[1] += a == b
            counts[2] += a == 0 and b in (1, 4)
            counts[3] += b == 0 and a in (1, 4)
        out.append(counts)
    return what, out


def nudged(weight, faces, place, views, share):
    """{(key, number): -1, 0, 1} for the least cost: a face at a time, then a mesh's whole set, until none moves.
    share: {mesh's key: how much of the views it is in}."""
    at = {x: k for k, x in enumerate(faces)}
    show, over = (np.array([at[k[i][1:]] for k in weight]) for i in (0, 1))
    joint, joint_over = (np.array([k[i][0] for k in weight]) for i in (0, 1))
    apart, cost = np.array([k[2] for k in weight]), np.array(list(weight.values())) / views
    rank = np.array([place[x] for x in faces])
    nudge = np.zeros(len(faces), int)
    meshes = defaultdict(list)
    for k, x in enumerate(faces):
        meshes[x[0]].append(k)
    of = [np.flatnonzero((show == k) | (over == k)) for k in range(len(faces))]

    def lost(some):
        a, b = show[some], over[some]
        na, nb = nudge[a], nudge[b]
        gap = apart[some] + na - nb
        first = np.where(joint[some] != joint_over[some], joint_over[some] < joint[some],
                         np.where(na != nb, kept(nb) < kept(na), rank[b] < rank[a]))
        return cost[some][(gap > 0) | ((gap == 0) & first)].sum()

    every = np.arange(len(show))
    began, moved, turn = lost(every), True, 0
    while moved and turn < 12:
        moved = False
        for k in np.random.RandomState(turn).permutation(len(faces)):
            was = nudge[k]
            have = {nudge[n] for n in meshes[faces[k][0]] if n != k} | {0}
            costs = []
            for v in (was, 0, -1, 1):
                nudge[k] = v
                costs.append((round(lost(of[k]) + GROUP * share[faces[k][0]] * (v not in have), 9), len(costs), v))
            nudge[k] = min(costs)[2]
            moved |= nudge[k] != was
        for key, own in meshes.items():
            own, group_cost = np.array(own), GROUP * share[key]
            some = np.unique(np.concatenate([of[k] for k in own]))
            for v in (-1, 1):
                group = own[nudge[own] == v]
                if not len(group):
                    continue
                now = lost(some)
                costs = []
                for to in (0, -v):
                    nudge[group] = to
                    costs.append((lost(some) - (group_cost if to == 0 or -v in nudge[np.setdiff1d(own, group)] else 0), to))
                nudge[group] = min(costs)[1] if min(costs)[0] < now - 1e-9 else v
                moved |= bool(min(costs)[0] < now - 1e-9)
        turn += 1
    print(f"cost a view {began:.1f} -> {lost(every):.1f} in {turn} turns")
    return {x: int(nudge[k]) for k, x in enumerate(faces)}


def nudge_main(what, count):
    from multiprocessing import Pool
    orders, nudges = f.table()
    now = {(key, n): v for key, order in orders.items() for n, v in zip(order, nudges[key])}
    with Pool(int(os.environ.get("JOBS", "8")), nudge_start) as pool:
        if what == "nudge":
            all_bodies = bodies()
            weight = defaultdict(float)
            for found in pool.imap_unordered(overlaps, range(count), 8):
                for k, cost in found:
                    weight[k] += cost
            faces = sorted({(key, n) for _, parts, _ in all_bodies for key, _, own in parts for n in range(len(own))})
            share = defaultdict(float)
            for n, (_, parts, _) in enumerate(all_bodies):
                for key in {p[0] for p in parts}:
                    share[key] += (2 / 3 if n == 0 else 0) + 1 / 3 / len(all_bodies)
            now = nudged(weight, faces, in_mesh(all_bodies, orders), count, share)
            lines = []
            with open(f.TABLE) as file:
                for line in file:
                    w = line.split("#")[0].split()
                    if w:
                        line = " ".join([w[0]] + [f"{n}{'-+'[v > 0] if v else ''}" for n in orders[w[0]]
                                                  for v in (now.get((w[0], n), 0),)]) + "\n"
                    lines.append(line)
            with open(f.TABLE, "w", newline="\n") as file:
                file.writelines(lines)
            sets = [len({now[key, n] for n in range(len(own))} | {0}) for key, _, own in all_bodies[0][1]]
            print(f"{sum(sets)} sets for her 15 parts: {sets}")
            count = 400
        got = pool.map(score, [(10 ** 6 + s, ({}, now), orders) for s in range(count)], 4)
    for kind in sorted({g[0] for g in got}):
        a = np.array([g[1] for g in got if g[0] == kind], float)
        for i, name in enumerate(("without", "nudged")):
            m = a[:, i].mean(0)
            print(f"{kind}, {len(a)} views, {name}: {m[0]:.1f} wrong pixels a view; inside a part {m[1]:.1f}, a thigh over "
                  f"the hips {m[2]:.1f} (10 or more in {100 * (a[:, i, 2] >= 10).mean():.0f}%), the hips over a thigh {m[3]:.1f}")


def main():
    from multiprocessing import Pool
    what, count = sys.argv[1], int(sys.argv[2])
    if what in ("nudge", "score"):
        nudge_main(what, count)
        return
    with open(f.TABLE) as file:
        table = file.read()
    orders = f.table()[0]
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
