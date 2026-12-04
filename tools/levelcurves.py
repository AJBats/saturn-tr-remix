"""The whole-level curve tool (OPEN_ISSUES 398): every room texture of a level with the Remix disc's own
colours and vertex light, a corner of the level drawn live as VDP1 would shade it, the curves
the textures fade by edited by hand, and one texture's every step beside the PlayStation's
(tools/levelcurves.html). Game data inside, so it goes to build/.

usage: python tools/levelcurves.py <DATA dir> <PSXDATA dir> <out.html> [spot: caves, damocles]
"""
import collections
import json
import os
import sys

os.environ.update(PS1_LIGHTING="1", PS1_PALETTE="1", CRUNCH_LAB="1", NO_HAND_CURVES="1")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402
import pack_level  # noqa: E402
import planepack  # noqa: E402
import trpsx  # noqa: E402
import trsat  # noqa: E402
from texart import texels_of  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
# level, name, where Lara stands, then the corner: how far ahead of her, and faces with a corner this near it
SPOTS = {"caves": ("LEVEL1", "Caves", (27238, 6656, 50674, 0x5A16), 2048, 4608),
         "damocles": ("LEVEL4", "St. Francis' Folly", (15872, 19968, 43520, 0xA000), 0, 2600)}
# other places to stand: name, x, y, z, yaw
GOTO = {"caves": [("Dark corridor (room 23)", 12800, 3840, 72192, 0xE000), ("Wolf ledge", 28773, 4352, 49888, 0xD08E)],
        "damocles": [("The back wall", 15872, 19968, 45000, 0x0800)]}
SAME, MIN_USE, MIN_SHARED = 2, 0.03, 0.10


def earlier(cols, counts, rgb):
    """The steps off at light 0 .. PS1_BASE by the rules tried before: the texels' mean brightness nearest
    its share of the light, or (rgb) their mean colour."""
    base = planepack.PS1_BASE
    c = np.array([[(x >> s) & 31 for s in (0, 5, 10)] for x in cols])
    means = np.array([counts @ np.maximum(c - d, 0) / counts.sum() for d in range(32)])
    if not rgb:
        means = means @ np.array([[77], [150], [29]]) / 256
    out, last = [0] * (base + 1), 0
    for light in range(base - 1, -1, -1):
        err = ((means - means[0] * light / base) ** 2).sum(1).round(9)
        err[:last] = np.inf
        out[light] = last = int(err.argmin())
    return out


def main():
    data_dir, psx_dir, out_path = sys.argv[1:4]
    spot = sys.argv[4] if len(sys.argv) > 4 else "caves"
    LEVEL, title, LARA, AHEAD, REACH = SPOTS[spot]
    lvl, psx = trsat.load(data_dir, LEVEL), trpsx.load(psx_dir, LEVEL)
    pack_level.ps1_light(lvl, psx)
    table = pack_level.TextureTable(lvl)
    table.ps1_art(psx)
    table.room_art()
    count = len(lvl.room_textures)
    angle = LARA[3] / 65536 * 2 * np.pi
    point = np.array([LARA[0] + AHEAD * np.sin(angle), LARA[2] + AHEAD * np.cos(angle)])

    faces, verts, edges = [], [], collections.defaultdict(list)
    area, corner = collections.Counter(), collections.Counter()
    spare = {r.alternate for r in lvl.rooms}    # the rooms a flipped map swaps in
    for n, r in enumerate(lvl.rooms):
        if n in spare:
            continue
        base = len(verts)
        # each corner's light as the game has it, 0 .. 31, then in the PlayStation's own finer steps
        fine = psx.rooms[n].vertices if len(psx.rooms[n].vertices) == len(r.vertices) else []
        verts += [(r.x + v[0], v[1], r.z + v[2], v[3] & 31,
                   fine[i][3] / 8 if fine and tuple(fine[i][:3]) == tuple(v[:3]) and abs(fine[i][3] / 8 - (v[3] & 31)) <= 1 else v[3] & 31)
                  for i, v in enumerate(r.vertices)]
        for c, tex in [(q[:4], q[4]) for q in r.quads] + [(t[:3], t[3]) for t in r.triangles]:
            if tex >= count:
                continue
            ids = [base + i for i in c]
            pts = [verts[i] for i in ids]
            near = any(np.hypot(p[0] - point[0], p[2] - point[1]) <= REACH and abs(p[1] - LARA[1]) < 4096 for p in pts)
            faces.append(ids + [ids[-1]] * (4 - len(ids)) + [tex])
            area[tex] += 1
            corner[tex] += near
            for k in range(len(pts)):
                a, b = pts[k], pts[(k + 1) % len(pts)]
                if a[:3] != b[:3]:
                    edges[tuple(sorted((a[:3], b[:3])))].append((tex, {a[:3]: a[3], b[:3]: b[3]}, near))

    textures, use_of = [], []
    for t in range(count):
        pix, cols = table.sources[t][:2]
        rt = lvl.room_textures[t]
        w, h = rt["w"] * 2, rt["h"] * 2
        tx = texels_of(bytes(pix), w, h)
        use_of.append(np.bincount(tx.ravel(), minlength=16) / tx.size)
        textures.append({"w": w, "h": h, "colors": [[(c >> s) & 31 for s in (0, 5, 10)] for c in cols],
                         "clear": [int(c == 0) for c in cols], "use": [round(float(u), 4) for u in use_of[t]],
                         "texels": "".join("0123456789abcdef"[i] for i in tx.ravel()),
                         "own": earlier(cols, np.bincount(tx.ravel(), minlength=16), False),
                         "rgb": earlier(cols, np.bincount(tx.ravel(), minlength=16), True),
                         "pixel": planepack.rebase_curve([int((use_of[t][:, None] * tx.size * (np.array([[(c >> s) & 31 for s in (0, 5, 10)] for c in cols]) == v)).sum().round()) for v in range(32)]),
                         "faces": area[t], "corner": corner[t]})

    shared = {}

    def pairs(a, b):
        if (a, b) not in shared:
            ca, cb = np.array(textures[a]["colors"]), np.array(textures[b]["colors"])
            got, over_a, over_b = [], 0.0, set()
            for i in range(16):
                hits = [j for j in range(16) if use_of[b][j] >= MIN_USE and np.abs(ca[i] - cb[j]).max() <= SAME]
                if use_of[a][i] >= MIN_USE and hits:
                    over_a += use_of[a][i]
                    over_b.update(hits)
                    j = min(hits, key=lambda j: np.abs(ca[i] - cb[j]).sum())
                    got.append((int(ca[i].max()), int(cb[j].max())))
            ok = over_a >= MIN_SHARED and sum(use_of[b][j] for j in over_b) >= MIN_SHARED
            shared[a, b] = sorted(set(got)) if ok else []
        return shared[a, b]

    # joints alike: the two textures and the lights at the ends where both faces have the same light
    joints = collections.Counter()
    for key, on in edges.items():
        for x in range(len(on)):
            for y in range(x + 1, len(on)):
                p, q = sorted((on[x], on[y]), key=lambda o: o[0])
                if p[0] == q[0] or not pairs(p[0], q[0]):
                    continue
                lights = tuple(sorted(p[1][c] for c in key if p[1][c] == q[1][c]))
                if lights:
                    joints[p[0], q[0], lights, int(p[2] and q[2])] += 1
    base = planepack.PS1_BASE
    os.environ.pop("NO_HAND_CURVES")
    locked = planepack.level_curve(LEVEL)
    data = {"goto": GOTO.get(spot, []), "locked": list(locked) if locked else None, "textures": textures, "verts": verts, "faces": faces, "base": base, "lara": LARA, "name": title, "spot": spot,
            "gouraud": [round(-planepack.gouraud_add(light)) for light in range(base + 1)],
            "trial": [27, 21, 18, 13, 11, 10, 8, 6, 5, 4, 3, 1, 0, 0],
            "trialOf": [14, 4, 21, 18],
            "pairs": {f"{a},{b}": p for (a, b), p in shared.items() if p},
            "joints": [[a, b, list(ls), c, n] for (a, b, ls, c), n in joints.items()]}
    html = open(os.path.join(HERE, "levelcurves.html"), encoding="utf-8").read()
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(html.replace("/*DATA*/null", json.dumps(data, separators=(",", ":"))))
    print(f"{out_path}: {sum(1 for t in textures if t['faces'])} textures in use, "
          f"{sum(1 for t in textures if t['corner'])} round the corner, {sum(joints.values())} joints, "
          f"{os.path.getsize(out_path) // 1024} KB")


if __name__ == "__main__":
    main()
