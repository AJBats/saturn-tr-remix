"""The whole-level curve tool (OPEN_ISSUES 398): every room texture of a level with the Remix disc's own
colours and vertex light, a corner of the level drawn live as VDP1 would shade it, the curves
the textures fade by edited by hand, and one texture's every step beside the PlayStation's
(tools/levelcurves.html). Game data inside, so it goes to build/.

usage: python tools/levelcurves.py <DATA dir> <PSXDATA dir> <out.html> [spot: caves, vilcabamba, ..., pyramid]
       python tools/levelcurves.py <DATA dir> <PSXDATA dir> <out dir> all

The level menu goes to levelcurves_<spot>.html beside the page: `all` builds every level's page there. The tint
(levelcurves.html Tint) previews each texture's steps split by channel as it darkens (issue 398).
"""
import collections
import json
import os
import sys

os.environ.update(PS1_LIGHTING="1", PS1_PALETTE="1", NO_HAND_CURVES="1")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402
import lightfix  # noqa: E402
import pack_level  # noqa: E402
import planepack  # noqa: E402
import trpsx  # noqa: E402
import trsat  # noqa: E402
from texart import texels_of  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
# level, name, where Lara stands, then the corner: how far ahead of her, and faces with a corner this near it
SPOTS = {"caves": ("LEVEL1", "Caves", (27238, 6656, 50674, 0x5A16), 2048, 4608),
         "damocles": ("LEVEL4", "St. Francis' Folly", (15872, 19968, 43520, 0xA000), 0, 2600),
         "colosseum": ("LEVEL5", "Colosseum", (42496, -768, 38400, 0x0000), 4096, 6144),
         "pumas": ("LEVEL8A", "City of Khamoon", (54784, 7424, 33536, 0x0000), 2048, 4608),
         "cistern": ("LEVEL7A", "The Cistern", (45157, -3328, 63405, 0x9965), 2048, 4608)}
# the other levels from Lara's own start (None: read from the level)
for _k, _l, _n in (("vilcabamba", "LEVEL2", "City of Vilcabamba"), ("valley", "LEVEL3A", "The Lost Valley"),
                   ("qualopec", "LEVEL3B", "Tomb of Qualopec"), ("midas", "LEVEL6", "Palace Midas"),
                   ("tihocan", "LEVEL7B", "Tomb of Tihocan"), ("obelisk", "LEVEL8B", "Obelisk of Khamoon"),
                   ("sanctuary", "LEVEL8C", "Sanctuary of the Scion"), ("mines", "LEVEL10A", "Natla's Mines"),
                   ("atlantis", "LEVEL10B", "Atlantis"), ("pyramid", "LEVEL10C", "The Great Pyramid")):
    SPOTS[_k] = (_l, _n, None, 2048, 4608)
DARK_SHOWN = 20     # each level's darkest spots on its page, and its brightest (tools/darkspots.py)
ORDER = ["caves", "vilcabamba", "valley", "qualopec", "damocles", "colosseum", "midas", "cistern", "tihocan", "pumas",
         "obelisk", "sanctuary", "mines", "atlantis", "pyramid"]
# other places to stand: name, x, y, z, yaw
GOTO = {"caves": [("Dark corridor (room 23)", 12800, 3840, 72192, 0xE000), ("Wolf ledge", 28773, 4352, 49888, 0xD08E)],
        "damocles": [("The back wall", 15872, 19968, 45000, 0x0800)],
        "colosseum": [("Arena, the far end", 42496, -768, 50000, 0x8000)],
        "pumas": [("The pumas' room, the far end", 54784, 7424, 38500, 0x8000),
                  ("Dark corridor (room 3): darker than the PS1", 26296, 3328, 15940, 0xBF77)],
        "cistern": [("Cistern, straight down the hall", 45157, -3328, 63405, 0x81B6),
                    ("The last hall, by the shaft down to the end (issue 439)", 40448, -6400, 24064, 0x0000)]}
SAME, MIN_USE, MIN_SHARED = 2, 0.03, 0.10
# seen from: the distance darkness takes a light off every 256 units past 12288 (on both machines)
DISTANCES = (0, 13312, 14336, 15360)
DITHER = np.array([-4, 0, -3, 1, 2, -2, 3, -1, -3, 1, -4, 0, 3, -1, 2, -2])
Y = np.array([77, 150, 29]) / 256
VISIBLE = 2.0       # a face needs the rebase when it darkens its texture's brightest quarter of pixels this much, of 31


def ps1_mean(v, l8):
    """What the PlayStation draws channel v (of 31) as under light l8 (eighths of a level, PS1_BASE * 8
    the base), the mean over its dither's 16 pixels, of 31 (levelcurves.html ps1Avg, the same)."""
    base = planepack.PS1_BASE * 8
    e = np.minimum(255, (np.asarray(v) * 8 * np.asarray(l8)) // base)
    return (np.clip(e[..., None] + DITHER, 0, 255) >> 3).mean(-1)


def luma_curve(groups):
    """The steps off at light 0 .. PS1_BASE nearest the PlayStation's brightness: for every texel the
    brightness the eye sees (luma) against the PlayStation's at the same light, least squares over the
    colours weighted as given, never lighter as the light falls. groups: (colours n x 3, weights n)."""
    base = planepack.PS1_BASE
    C = np.concatenate([g[0] for g in groups]).astype(float)
    W = np.concatenate([g[1] for g in groups])
    curve, last = [0] * (base + 1), 0
    for light in range(base - 1, -1, -1):
        want = ps1_mean(C.astype(int), light * 8) @ Y
        err = np.array([W @ ((np.maximum(C - d, 0) @ Y - want) ** 2) for d in range(32)])
        err[:last] = np.inf
        last = curve[light] = int(err.argmin())
    return curve


def light_stats(C, u, curve):
    """For each light in quarters (0 .. 127, as the game's FINE_LIGHT): what a texture of colours C used
    u draws as on the Saturn by this curve against the PlayStation, by the brightness the eye sees: the
    mean difference either way, the mean signed difference, and how much the rebase darkens its brightest
    quarter of pixels past what gouraud alone reaches (16 steps)."""
    base = planepack.PS1_BASE
    q = np.arange(128)
    light, part = q >> 2, q & 3
    c = np.array(curve + [curve[-1]])
    below = (c[np.minimum(light, base)] * (4 - part) + c[np.minimum(light + 1, base)] * part + 2) >> 2
    d = np.where(light >= base, -np.minimum((q - 4 * base + 2) >> 2, 15), below)
    sat = np.clip(C[None] - d[:, None, None], 0, 31) @ Y
    off = np.clip(C[None] - np.minimum(d, 16)[:, None, None], 0, 31) @ Y
    ps1 = ps1_mean(C[None].astype(int), 2 * q[:, None, None]) @ Y
    # the brightest quarter of its pixels (the brightest colour at the least): what stays lit without it
    order, top, used = np.argsort(-(C @ Y)), np.zeros(len(u)), 0.0
    for i in order:
        if used and used + u[i] > 0.25 + 1e-9:
            break
        top[i], used = u[i], used + u[i]
    return np.abs(sat - ps1) @ u, (sat - ps1) @ u, (off - sat) @ (top / (used or 1))


def lara_room(lvl, lara, spare):
    """The room the spot stands in: its sectors and height hold the point."""
    x, y, z = lara[:3]
    for n, r in enumerate(lvl.rooms):
        if n not in spare and r.x <= x < r.x + r.x_sectors * 1024 and r.z <= z < r.z + r.z_sectors * 1024 \
                and r.y_top <= y <= r.y_bottom:
            return n
    return -1


def compare(textures, verts, faces, rooms_of, curves):
    """Each way of picking the curves against the PlayStation's brightness, over every room face at its
    own corner lights, and where the rebase changes what is drawn: the faces that need it, room by
    room. curves: name -> (title, a curve for each texture)."""
    F = np.array([f[:5] for f in faces])
    fine = np.array([v[4] for v in verts])
    P = np.array([v[:3] for v in verts], float)
    corner = fine[F[:, :4]]
    real = np.ones((len(F), 4), bool)
    real[:, 3] = F[:, 3] != F[:, 2]
    a, b, c, d = (P[F[:, i]] for i in range(4))
    area = 0.5 * np.linalg.norm(np.cross(b - a, c - a), axis=1) + 0.5 * np.linalg.norm(np.cross(c - a, d - a), axis=1) * real[:, 3]
    room = np.array(rooms_of)
    out = {"distances": list(DISTANCES), "methods": [], "rows": {}}
    for key, (title, per) in curves.items():
        stats = {}
        for t in set(F[:, 4].tolist()):
            x = textures[t]
            C = np.array(x["colors"], float)
            u = np.array(x["use"]) * (1 - np.array(x["clear"]))
            stats[t] = light_stats(C, u / (u.sum() or 1), list(per[t]))
        absd = np.array([stats.get(t, (np.zeros(128),) * 3)[0] for t in range(len(textures))])
        bias = np.array([stats.get(t, (np.zeros(128),) * 3)[1] for t in range(len(textures))])
        change = np.array([stats.get(t, (np.zeros(128),) * 3)[2] for t in range(len(textures))])
        out["methods"].append([key, title])
        rows = out["rows"][key] = []
        for dist in DISTANCES:
            fog = max(0, (dist - 12288) / 256)
            q = np.clip(np.round(4 * np.maximum(corner - fog, 0)), 0, 127).astype(int)
            n = real.sum(1)
            t = F[:, 4:5]
            f_abs = (absd[t, q] * real).sum(1) / n
            f_bias = (bias[t, q] * real).sum(1) / n
            f_change = np.where(real, change[t, q], 0).max(1)
            seen = f_change >= VISIBLE
            per_room = {}
            for r in np.unique(room[seen]):
                m = seen & (room == r)
                per_room[int(r)] = [round(float((area[m] * f_change[m]).sum()) / 1048576, 1), int(m.sum())]
            rows.append({"abs": round(float(area @ f_abs / area.sum()), 2), "bias": round(float(area @ f_bias / area.sum()), 2),
                         "faces": int(seen.sum()), "share": round(float(area[seen].sum() / area.sum()) * 100, 1),
                         "rooms": sorted(([r, *v] for r, v in per_room.items()), key=lambda e: -e[1])})
    return out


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
    if spot == "all":
        for k in ORDER:
            print("===", k, flush=True)
            build(data_dir, psx_dir, os.path.join(out_path, f"levelcurves_{k}.html"), k)
        return
    build(data_dir, psx_dir, out_path, spot)


def palette_joints(textures, use_of, edges):
    """Joints alike under one palette: for each pair of textures, the colours the two share (within SAME, both
    used enough), and the edges where two such textures meet with the same light at an end (the two textures and
    those lights): (shared, joints)."""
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
    return shared, joints


def build(data_dir, psx_dir, out_path, spot):
    os.environ["NO_HAND_CURVES"] = "1"      # every texture's own curves first; the hand curve after
    LEVEL, title, LARA, AHEAD, REACH = SPOTS[spot]
    lvl, psx = trsat.load(data_dir, LEVEL), trpsx.load(psx_dir, LEVEL)
    if LARA is None:
        lara = next(i for i in lvl.items if i["type"] == 0)
        LARA = (lara["x"], lara["y"], lara["z"], lara["rotation"] & 0xFFFF)
    pack_level.ps1_light(lvl, psx)
    table = pack_level.TextureTable(lvl)
    table.ps1_art(psx)
    if pack_level.crunch_lab():
        table.room_art()
    count = len(lvl.room_textures)
    angle = LARA[3] / 65536 * 2 * np.pi
    point = np.array([LARA[0] + AHEAD * np.sin(angle), LARA[2] + AHEAD * np.cos(angle)])

    faces, verts, edges, rooms_of, vroom = [], [], collections.defaultdict(list), [], []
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
        vroom += [n] * len(r.vertices)
        for c, tex in [(q[:4], q[4]) for q in r.quads] + [(t[:3], t[3]) for t in r.triangles]:
            if tex >= count:
                continue
            ids = [base + i for i in c]
            pts = [verts[i] for i in ids]
            near = any(np.hypot(p[0] - point[0], p[2] - point[1]) <= REACH and abs(p[1] - LARA[1]) < 4096 for p in pts)
            faces.append(ids + [ids[-1]] * (4 - len(ids)) + [tex])
            rooms_of.append(n)
            area[tex] += 1
            corner[tex] += near
            for k in range(len(pts)):
                a, b = pts[k], pts[(k + 1) % len(pts)]
                if a[:3] != b[:3]:
                    edges[tuple(sorted((a[:3], b[:3])))].append((tex, {a[:3]: a[3], b[:3]: b[3]}, near))

    def make_textures(table):
        """Each room texture as the page has it, from this texture table."""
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
                             "luma": planepack.rebase_curve_luma(cols, np.bincount(tx.ravel(), minlength=16).tolist()),
                             "pixel": planepack.rebase_curve_pixel(cols, np.bincount(tx.ravel(), minlength=16).tolist()),
                             "faces": area[t], "corner": corner[t]})
        return textures, use_of

    textures, use_of = make_textures(table)
    shared, joints = palette_joints(textures, use_of, edges)
    # the Saturn's own palette and pictures (retail), lit at the PlayStation's base as PS1_LIGHTING holds every colour
    table_sat = pack_level.TextureTable(lvl)
    table_sat.ps1_art(None)
    if pack_level.crunch_lab():
        table_sat.room_art()
    textures_sat, use_sat = make_textures(table_sat)
    shared_sat, joints_sat = palette_joints(textures_sat, use_sat, edges)
    # the PlayStation's pictures with the crunch lab's rework, as make's CRUNCH_LAB=1 packs the Remix set
    table_crunch = pack_level.TextureTable(lvl)
    table_crunch.ps1_art(psx)
    table_crunch.room_art()
    textures_crunch, use_crunch = make_textures(table_crunch)
    shared_crunch, joints_crunch = palette_joints(textures_crunch, use_crunch, edges)
    for x, y in zip(textures, textures_sat):
        if x["texels"] == y["texels"]:
            y["texels"] = None      # the page takes the PlayStation's
    base = planepack.PS1_BASE
    os.environ.pop("NO_HAND_CURVES", None)
    locked = planepack.level_curve(LEVEL)

    # the PlayStation's brightness: each texture's own curve, and one for the level weighted by the room
    # faces' area each texture covers
    P = np.array([v[:3] for v in verts], float)
    tex_area = np.zeros(count)
    for f in faces:
        a, b, c, d = (P[i] for i in f[:4])
        tex_area[f[4]] += 0.5 * np.linalg.norm(np.cross(b - a, c - a)) + (0.5 * np.linalg.norm(np.cross(c - a, d - a)) if f[3] != f[2] else 0)
    def one_curve(texs):
        own = {}
        for t, x in enumerate(texs):
            u = np.array(x["use"]) * (1 - np.array(x["clear"]))
            own[t] = (np.array(x["colors"], float)[u > 0], u[u > 0] / (u.sum() or 1))
        return luma_curve([(own[t][0], own[t][1] * tex_area[t]) for t in range(count) if tex_area[t]])
    one_luma = one_curve(textures)
    methods = {"luma": ("Each its own: PS1 brightness (the game now, outside Caves)", [x["luma"] for x in textures]),
               "pixel": ("Each its own: every pixel (tried 2026-12-11, dropped 12-12)", [x["pixel"] for x in textures]),
               "oneLuma": ("One curve: PS1 brightness", [one_luma] * count)}
    if locked:
        methods["locked"] = ("One curve: your hand curve (the game now)", [list(locked)] * count)
    compared = compare(textures, verts, faces, rooms_of, methods)
    found = os.path.join(os.path.dirname(HERE), "build", "darkspots", "darkspots.json")
    spots = json.load(open(found)).get(LEVEL, []) if os.path.exists(found) else []
    dark = [r for r in spots if r["look"]][:DARK_SHOWN]
    bright = [{"room": r["room"], "spot": r["bright"], "dark": r["dark"], "look": r["lookBright"]}
              for r in sorted((r for r in spots if r.get("lookBright")), key=lambda r: -r["bright"])][:DARK_SHOWN]
    signed = lambda v: v - 65536 if v > 32767 else v
    # the user's own changes: the file's rooms without the fills the tool adds, rooms left as the level has them dropped
    bare = lambda ls: [[l[k] for k in ("x", "y", "z", "intensity", "radius")] for l in ls]
    user_edits = {}
    for r, v in lightfix.load_rooms(LEVEL).items():
        if v.get("auto"):
            continue        # a neighbour the tool softened, not the user's
        own = [l for l in v["lights"] if not l.get("fill")]
        if v["ambient"] != lvl.rooms[r].ambient or bare(own) != bare(lvl.rooms[r].lights) or v.get("darken"):
            user_edits[r] = {"ambient": v["ambient"], "lights": own, **({"darken": v["darken"]} if v.get("darken") else {})}
    room_lights = {r.index: {"ambient": r.ambient, "lights": [{k: l[k] for k in ("x", "y", "z", "intensity", "radius")} for l in r.lights]}
                   for r in lvl.rooms if r.index not in spare}
    ps1_lights = {p.index: {"ambient": p.ambient, "lights": [dict(x=l[0], y=l[1], z=l[2], intensity=signed(l[3]), radius=l[4]) for l in p.lights]}
                  for p in psx.rooms if p.index not in spare}
    curve_line = next(line for line in open(os.path.join(os.path.dirname(HERE), "saturn", "render.cpp")) if "kObjectCurve[32] =" in line)
    object_curve = [int(v) for v in curve_line.split("{")[1].split("}")[0].split(",") if v.strip()]
    data = {"goto": GOTO.get(spot, []), "dark": dark, "bright": bright, "level": LEVEL, "vroom": vroom,
            "openings": {r.index: [[o, *[sum(r.x * (k == 0) + r.z * (k == 2) + v[k] for v in verts) / len(verts) for k in range(3)],
                                    [[r.x + v[0], v[1], r.z + v[2]] for v in verts]] for o, _, verts in r.portals]
                         for r in lvl.rooms if r.index not in spare},
            "roomBox": {r.index: [r.x, r.y_top, r.z, r.x + r.x_sectors * 1024, r.y_bottom, r.z + r.z_sectors * 1024] for r in lvl.rooms if r.index not in spare},
            "roomLights": room_lights, "ps1RoomLights": ps1_lights, "roomEdits": user_edits, "objectCurve": object_curve,
            "locked": list(locked) if locked else None, "textures": textures, "verts": verts, "faces": faces, "base": base, "lara": LARA, "name": title, "spot": spot,
            "spots": [[k, SPOTS[k][1] + (" (one curve, locked)" if k == "caves" else "")] for k in ORDER], "oneLuma": one_luma, "compare": compared, "visible": VISIBLE, "room": lara_room(lvl, LARA, spare),
            "gouraud": [round(-planepack.gouraud_add(light)) for light in range(base + 1)],
            "trial": [27, 21, 18, 13, 11, 10, 8, 6, 5, 4, 3, 1, 0, 0],
            "trialOf": [14, 4, 21, 18],
            "pairs": {f"{a},{b}": p for (a, b), p in shared.items() if p},
            "joints": [[a, b, list(ls), c, n] for (a, b, ls, c), n in joints.items()],
            "texturesSat": textures_sat, "oneLumaSat": one_curve(textures_sat),
            "satPairs": {f"{a},{b}": p for (a, b), p in shared_sat.items() if p},
            "satJoints": [[a, b, list(ls), c, n] for (a, b, ls, c), n in joints_sat.items()],
            "texturesCrunch": textures_crunch, "oneLumaCrunch": one_curve(textures_crunch),
            "crunchPairs": {f"{a},{b}": p for (a, b), p in shared_crunch.items() if p},
            "crunchJoints": [[a, b, list(ls), c, n] for (a, b, ls, c), n in joints_crunch.items()]}
    html = open(os.path.join(HERE, "levelcurves.html"), encoding="utf-8").read()
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(html.replace("/*DATA*/null", json.dumps(data, separators=(",", ":"))))
    print(f"{out_path}: {sum(1 for t in textures if t['faces'])} textures in use, "
          f"{sum(1 for t in textures if t['corner'])} round the corner, {sum(joints.values())} joints, "
          f"{os.path.getsize(out_path) // 1024} KB")
    print("one curve, PS1 brightness:", one_luma, " hand:", list(locked) if locked else None)
    print("Lara stands in room", data["room"])
    for key, title in compared["methods"]:
        for dist, row in zip(DISTANCES, compared["rows"][key]):
            print(f"  {title[:44]:44} seen from {dist:5}: off {row['abs']:.2f} (bias {row['bias']:+.2f}), "
                  f"{row['faces']} faces need it ({row['share']}% of area), {len(row['rooms'])} rooms; top "
                  + ", ".join(f"{r}:{s}" for r, s, _ in row["rooms"][:8]))


if __name__ == "__main__":
    main()
