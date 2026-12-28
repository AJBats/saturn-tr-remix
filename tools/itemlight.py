"""itemlight.py: every item of every level, as bright as the game draws it against the PlayStation, and against the
room round it on each. A check to run again after any change to the light, the curves, the fog or the levels.

For each item the level places: its model (every mesh, each face weighted by its area) or its sprite, lit as the
game lights it (renderer/pose.s poseLightAsm: its own shade, or its room's light at it; renderer/draws.s for a
sprite), by the steps saturn/render.cpp's objectShadeFine gives its shades (its curve read out of that file); and as the PlayStation
does (SLUS_001.52: 80057e6c and 800580e0 light an item, 800134e0 its vertices, 8004f548 draws a sprite, fogged),
its colours multiplied by the light and dithered. Both as the brightness the eye sees (luma), of 255. Round it: the
room's faces whose middles lie within 1536 units, on both consoles (tools/darkspots.py's sums). Remix lighting.

An item is a fault when it stands out from its room more than on the PlayStation: (item - room) here less (item -
room) there. Near: no fog. Far: at the distances given (12288: the fog's start; 20480: the far cut).

Not modelled: poses (each mesh as it is modelled, turned by the item's yaw alone), which side is seen, water.

    python -I tools/itemlight.py <DATA dir> <PSXDATA dir> [LEVEL ...] [--limit N] [--accept]
        build/itemlight/<LEVEL>.json, each item's numbers; prints the items past the limit (of 255, 8 by default),
        far ones only at distances they can be seen from; exits 1 if any isn't in tools/itemlight_known.txt.
        --accept writes that file for the levels given (one run at a time).
        --fit: writes saturn/item_lights/<LEVEL>.txt for them instead (tools/itemtables.py).
        --plain: as if there were no such files (NO_ITEM_LIGHTS=1 for the packer).
"""
import concurrent.futures
import json
import math
import os
import re
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
os.environ.update(PS1_LIGHTING="1", PS1_PALETTE="1", FINE_LIGHT="1")
os.environ.pop("NO_HAND_CURVES", None)
import numpy as np  # noqa: E402
import trsat  # noqa: E402
import trpsx  # noqa: E402
import pack_level  # noqa: E402
import planepack  # noqa: E402
import ps1art  # noqa: E402
import cornerfit  # noqa: E402
import lightfix  # noqa: E402
import darkspots  # noqa: E402
import itemtables  # noqa: E402
from texart import texels_of  # noqa: E402

ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "build", "itemlight")
KNOWN = os.path.join(HERE, "itemlight_known.txt")
HEAD = """# The items' own light (tools/itemtables.py), so that each has the PlayStation's colours, as near as may be:
# item, kind, light 1 .. 255 (128: the texture's own colours, less: brighter; the level's own in brackets); or 'kind', a kind that
# takes its room's light, the light its colours are stored for.
# Written by tools/itemlight.py --fit; a line can be changed by hand: with "by hand" after its #, --fit keeps it.
"""
LEVELS = ["GYM"] + [n for n, _, _ in darkspots.LEVELS]
BASE = planepack.PS1_BASE
Y, DITHER = darkspots.Y, darkspots.DITHER
FOG, FAR = 12288, 20480
DISTANCES = (0, 15360, 17408, 19456)    # 0: near
NAMES = {v: k for k, v in trsat.item_types().items()}
# what the level places but nothing is drawn for
UNSEEN = {"VIEW_TARGET", "TRAP_DART_EMITTER", "FLAME_EMITTER", "LAVA_EMITTER", "EARTHQUAKE", "CABIN", "LARA"}


def sprite_fogs():
    """Whether the game fogs an item's sprite with the PlayStation's colours (saturn/render.cpp renderSprite)."""
    with open(os.path.join(ROOT, "saturn", "render.cpp"), encoding="utf-8") as f:
        return "gPs1Colours" in re.search(r"void renderSprite\(.*?\n}", f.read(), re.S).group(0)


class Texture:
    """A texture's colours by how many texels hold each, drawn at a light: the game's and the PlayStation's."""

    def __init__(self, ours, theirs, use):
        rgb = lambda cols: np.array([[(c >> s) & 31 for s in (0, 5, 10)] for c in cols], int)
        self.ours, self.theirs, self.use = rgb(ours), rgb(theirs), use / (use.sum() or 1)
        self.cache = {}

    def sat(self, steps):
        key = ("s", int(steps))
        if key not in self.cache:
            self.cache[key] = float((np.clip(self.ours - steps, 0, 31) @ Y) @ self.use) * 255 / 31
        return self.cache[key]

    def ps1(self, light):
        """light: the vertex colour, 0 .. 255 (128: the texture's own colours)."""
        key = ("p", int(light))
        if key not in self.cache:
            e = np.minimum(255, self.theirs * 8 * int(light) // 128)
            self.cache[key] = float(((np.clip(e[..., None] + DITHER, 0, 255) >> 3).mean(-1) @ Y) @ self.use) * 255 / 31
        return self.cache[key]

    def apart(self, steps, light):
        """How far the texels' colours are from the PlayStation's: the mean square over them and their channels, of 255."""
        key = ("a", int(steps), int(light))
        if key not in self.cache:
            e = np.minimum(255, self.theirs * 8 * int(light) // 128)
            there = (np.clip(e[..., None] + DITHER, 0, 255) >> 3).mean(-1)
            self.cache[key] = float(((np.clip(self.ours - steps, 0, 31) - there) ** 2).mean(-1) @ self.use) * (255 / 31) ** 2
        return self.cache[key]


def blob_texture(ours, theirs, tile, clut, w, h, clear):
    a = np.frombuffer(ours, ">u2", 16, clut)
    b = np.frombuffer(theirs, ">u2", 16, clut)
    use = np.bincount(texels_of(bytes(ours[tile:tile + w * h // 2]), w, h).ravel(), minlength=16).astype(float)
    use[[i for i, c in enumerate(a) if not c & 0x8000]] = 0
    if clear:
        use[0] = 0
    if not use.sum():
        raise ValueError(f"a texture of no texels drawn: tile {tile}, colours {clut}")     # read from the wrong place
    return Texture(a, b, use)


class Items:
    """A level's object and sprite textures, meshes and items, as packed for Remix and as the PlayStation has them."""

    def __init__(self, lvl, psx):
        self.lvl = lvl
        full = (lvl.object_tex_data, lvl.item_tex_data, lvl.sprite_tex_data) if hasattr(lvl, "item_tex_data") else None
        light, pack_level.BASE_LIGHT = pack_level.BASE_LIGHT, None
        pack_level.ps1_objects(lvl, psx)            # the PlayStation's colours, at its own light
        self.objects1, self.sprites1 = bytes(lvl.object_tex_data), bytes(lvl.sprite_tex_data)
        lvl.object_tex_data, lvl.item_tex_data, lvl.sprite_tex_data = full
        pack_level.BASE_LIGHT = light
        pack_level.ps1_objects(lvl, psx)
        self.objects, self.sprites = bytes(lvl.object_tex_data), bytes(lvl.sprite_tex_data)
        self.flat = ps1art.flat_colours(psx)
        self.meshes = trsat.meshes(lvl)
        self.models = {m["type"]: m for m in lvl.models}
        self.sequences = {t: start for t, _, start in lvl.sprite_sequences}
        self.tex = {}

    def texture(self, kind, n):
        if (kind, n) not in self.tex:
            if kind == "flat":
                c = ps1art.flat(self.flat, n)
                t = Texture([ps1art.lit(c | 0x8000, pack_level.BASE_LIGHT)], [c], np.ones(1))
            elif kind == "sprite":
                s = self.lvl.sprite_textures[n]
                t = blob_texture(self.sprites, self.sprites1, s["tile"] * 8, s["clut"] * 8, s["w"], s["h"], True)
            else:
                o = self.lvl.object_textures[n]
                tile = o["tile"] if o["tile"] != 1 else next(v for v in o["sub"] if v != 1)
                t = blob_texture(self.objects, self.objects1, tile * 8, ((o["clut"] + tile) & 0xFFFF) * 8, o["w"], o["h"], False)
            self.tex[(kind, n)] = t
        return self.tex[(kind, n)]

    def faces(self, item_type):
        """[(texture, area, mesh, corners)] of the item's model, or its sprite's texture, or None."""
        m = self.models.get(item_type)
        if m is None:
            s = self.sequences.get(item_type)
            return None if s is None else self.texture("sprite", s)
        out = []
        for k in range(m["start"], m["start"] + m["count"]):
            mesh = self.meshes[k]
            p = np.array(mesh.vertices, float)
            for kind, idx, flags in mesh.faces:
                if kind in (trsat.MESH_T_COLOR, trsat.MESH_R_COLOR):
                    tex = self.texture("flat", flags)
                elif kind == trsat.MESH_T_TEX_WHOLE:
                    tex = self.texture("object", flags & 0x1FFF)
                elif kind in trsat.MESH_TRIANGLES:
                    tex = self.texture("object", flags & 0x0FFF)
                else:
                    tex = self.texture("object", flags >> 4)
                a, b, c = p[idx[0]], p[idx[1]], p[idx[2]]
                area = np.linalg.norm(np.cross(b - a, c - a)) / 2
                if len(idx) == 4:
                    area += np.linalg.norm(np.cross(c - a, p[idx[3]] - a)) / 2
                if area > 0:
                    out.append((tex, area, mesh, idx))
        return out or None


def room_light(lights, ambient, p, packed):
    """poseLightAsm / 80057e6c: (ambient, range, the unit vector the brightest light lies along), darkness 0 ..
    8191. packed: in the game's precision (tools/lightfix.py object_bright)."""
    if packed:
        ambient = (ambient >> 5) << 5
        lights = [(x, y, z, min(255, max(0, i) >> 5) << 5, min(255, r >> 8) << 8) for x, y, z, i, r in lights]
    if not lights:
        return ambient, 0, None
    base, top, at = 8191 - ambient, 0, None
    for x, y, z, i, r in lights:
        d = np.array([p[0] - x, p[1] - y, p[2] - z], float)
        att = r * r / 4096
        dist = d @ d / 4096
        lum = i * att / (dist + att) + base if dist + att else base
        if lum > top:
            top, at = lum, d
    mid = (top + base) / 2
    n = np.linalg.norm(at)
    return 8191 - mid, top - mid, at / n if n else None


def shades(mesh, light, yaw):
    """Each vertex's darkness: a mesh's own shades and the ambient, or its normals turned from the light."""
    ambient, reach, toward = light
    if mesh.normals is None:
        return np.array(mesh.intensities, float) + ambient
    if toward is None or not reach:
        return np.full(len(mesh.vertices), float(ambient))
    a = yaw / 65536 * 2 * math.pi
    c, s = math.cos(a), math.sin(a)
    x, y, z = toward                    # into the item's own space
    n = np.array(mesh.normals, float) / 16384
    return ambient + reach * (n @ np.array([x * c - z * s, y, x * s + z * c]))


def measure(items, it, steps, fogged, own, theirs, ours=None, distances=DISTANCES, apart=False):
    """The item's brightness at each of the distances, the game's (ours: its shade there, if not the PlayStation's)
    and the PlayStation's, or None if nothing is drawn. apart: Texture.apart instead of the PlayStation's (models)."""
    ours = it["intensity"] if ours is None else ours
    faces = items.faces(it["type"])
    if faces is None:
        return None
    room = items.lvl.rooms[it["room"]]
    p = (it["x"], it["y"] - 256, it["z"])
    out = []
    lit = it["intensity"] >= 0
    if lit:
        sat, ps1 = ((ours >> 5) << 5, 0, None), (it["intensity"], 0, None)
        if (it["intensity"] >> 5) == 0:
            lit = False         # packed 0: the game takes it for its room's light
    if it["intensity"] < 0 or not lit:
        sat = room_light(*own[it["room"]], p, True)
        ps1 = room_light(*theirs[it["room"]], p, False) if it["intensity"] < 0 else (it["intensity"], 0, None)
        off = 0
    else:
        off = 4096
    for d in distances:
        fog = max(0, d - FOG)
        if isinstance(faces, Texture):
            s = (ours >> 5 << 5) if it["intensity"] >= 0 else 0
            s = min(8191, s + fog) if fogged else s
            light = (8191 - it["intensity"]) // 32 - fog // 32
            at, light = steps[min(127, max(0, s >> 6))], max(0, min(255, light))
            out.append((faces.sat(at), faces.apart(at, light) if apart else faces.ps1(light)))
            continue
        a = min(8191, sat[0] - off + fog) if fog else sat[0] - off
        b = min(8191, ps1[0] - off + fog) if fog else ps1[0] - off
        got, total = np.zeros(2), 0
        seen = {}
        for tex, area, mesh, idx in faces:
            if id(mesh) not in seen:
                seen[id(mesh)] = (np.clip(shades(mesh, (a, sat[1], sat[2]), it["rotation"]) // 64, 0, 127).astype(int),
                                  255 - np.clip(shades(mesh, (b, ps1[1], ps1[2]), it["rotation"]) // 32, 0, 255).astype(int))
            q, l = seen[id(mesh)]
            got += area * np.array([np.mean([tex.sat(steps[q[i]]) for i in idx]),
                                    np.mean([tex.apart(steps[q[i]], l[i]) if apart else tex.ps1(l[i]) for i in idx])])
            total += area
        out.append(tuple(got / total))
    return out


class Rooms:
    """The room faces' brightness, the game's and the PlayStation's (tools/darkspots.py's sums), with the fog."""

    def __init__(self, lvl, psx, name):
        own = [[v[3] for v in r.vertices] for r in lvl.rooms], [[v[3] for v in r.vertices] for r in psx.rooms]
        darkened = set()
        lightfix.relight_rooms(lvl, psx, lightfix.load_rooms(name), darkened)
        fitted = cornerfit.fit(lvl, psx, name, darkened)
        table = pack_level.TextureTable(lvl)
        table.ps1_art(psx)
        hand, tables = planepack.level_curve(name), {}
        self.rooms = []
        for room in lvl.rooms:
            theirs = own[1][room.index]
            pl, sl = [], []
            for i, v in enumerate(room.vertices):
                held = own[0][room.index][i] & 31
                pl.append(theirs[i] / 8 if i < len(theirs) and abs(theirs[i] / 8 - held) <= 1 else held)
                sl.append(fitted[room.index].get(tuple(v), v[3] & 31))
            pts = np.array([(room.x + v[0], v[1], room.z + v[2]) for v in room.vertices], float)
            got = []
            for ids, t in [(q[:4], q[4]) for q in room.quads] + [((a, b, c, c), t) for a, b, c, t in (r[:4] for r in room.triangles)]:
                if t >= len(lvl.room_textures):
                    continue
                if t not in tables:
                    tables[t] = darkspots.texture_tables(lvl, table, t, hand)
                ids = list(ids)
                a, b, c, d = pts[ids]
                area = np.linalg.norm(np.cross(b - a, c - a)) / 2 + np.linalg.norm(np.cross(c - a, d - a)) / 2
                if area > 0:
                    got.append((pts[ids].mean(0), area, tables[t], np.array(sl)[ids], np.array(pl)[ids]))
            self.rooms.append(got)

    def round(self, room, p, d):
        """The mean brightness of the faces within reach of p, seen from d away: (the game's, the PlayStation's)."""
        faces = self.rooms[room]
        if not faces:
            return None
        near = sorted(faces, key=lambda f: np.linalg.norm(f[0] - p))
        near = [f for f in near if np.linalg.norm(f[0] - p) <= 1536] or near[:3]
        fog, got, total = max(0, d - FOG) / 256, np.zeros(2), 0
        for _, area, (steps, sat, ps1), sl, pl in near:
            s = steps[np.clip(np.round(np.maximum(sl - fog, 0) * 4), 0, 127).astype(int)] @ darkspots.WEIGHTS
            l8 = (np.maximum(pl - fog, 0) * 8) @ darkspots.WEIGHTS
            got += area * np.array([np.interp(s, darkspots.STEPS, sat).mean(), np.interp(l8, darkspots.LIGHT8, ps1).mean()])
            total += area
        return got / total * 255 / 31


class Sight:
    """How far off an item can be seen from: the farthest standing place, short of the far cut, with open air all the
    way to it. Whole sectors by their floors and ceilings (no slopes; closed doors count as open)."""

    def __init__(self, lvl):
        spare = {r.alternate for r in lvl.rooms}
        self.open, self.stands = {}, []     # (x, z) in sectors: [(ceiling, floor)]; (x, eye, z, room, floor)
        for room in lvl.rooms:
            if room.index in spare:
                continue
            for k, (_, _, below, floor, _, ceiling) in enumerate(room.sectors):
                if floor == -127 or ceiling == -127 or floor <= ceiling:
                    continue
                x, z = room.x // 1024 + k // room.z_sectors, room.z // 1024 + k % room.z_sectors
                self.open.setdefault((x, z), []).append((ceiling * 256, floor * 256))
                if below == 255 and floor - ceiling >= 3 and not room.flags & 1:
                    self.stands.append((x * 1024 + 512, floor * 256 - 768, z * 1024 + 512, room.index, floor * 256))
        deep = max(map(len, self.open.values()))
        xs, zs = [k[0] for k in self.open], [k[1] for k in self.open]
        self.x0, self.z0 = min(xs), min(zs)
        self.grid = np.zeros((max(xs) - self.x0 + 1, max(zs) - self.z0 + 1, deep, 2))
        for (x, z), spans in self.open.items():
            self.grid[x - self.x0, z - self.z0, :len(spans)] = spans
        self.places = np.array([s[:3] for s in self.stands], float)

    def farthest(self, p):
        """(distance, the place) of the farthest view of p there is, or (0, None)."""
        p = np.array([p[0], p[1] - 200, p[2]], float)
        d = np.linalg.norm(self.places - p, axis=1)
        for k in [k for k in np.argsort(-d) if d[k] < FAR - 512]:
            if d[k] < 2048:
                break
            n = int(d[k] // 128)
            at = self.places[k] + (p - self.places[k]) * (np.arange(n) / n)[:, None]
            gx, gz = (at[:, 0] // 1024).astype(int) - self.x0, (at[:, 2] // 1024).astype(int) - self.z0
            if ((gx < 0) | (gz < 0) | (gx >= self.grid.shape[0]) | (gz >= self.grid.shape[1])).any():
                continue
            spans, y = self.grid[gx, gz], at[:, 1:2]
            if ((spans[:, :, 0] <= y) & (y <= spans[:, :, 1]) & (spans[:, :, 0] < spans[:, :, 1])).any(1).all():
                return float(d[k]), self.stands[k]
        return 0.0, None


def opened(data_dir, psx_dir, name):
    lvl, psx = trsat.load(data_dir, name), trpsx.load(psx_dir, name)
    lights = lambda ls: [(l["x"], l["y"], l["z"], l["intensity"], l["radius"]) for l in ls]
    theirs = [([tuple(l) for l in r.lights], r.ambient) for r in psx.rooms]
    pack_level.ps1_light(lvl, psx)
    rooms = Rooms(lvl, psx, name)
    lightfix.apply_rooms(lvl, lightfix.load_rooms(name))
    own = [(lights(r.lights), r.ambient) for r in lvl.rooms]
    return lvl, rooms, Items(lvl, psx), own, theirs


def level(data_dir, psx_dir, name):
    lvl, rooms, items, own, theirs = opened(data_dir, psx_dir, name)
    given = [it["intensity"] for it in lvl.items]
    itemtables.apply(lvl)
    ours = [it["intensity"] for it in lvl.items]
    for it, shade in zip(lvl.items, given):
        it["intensity"] = shade
    steps, fogged, sight = np.array(itemtables.object_steps()), sprite_fogs(), Sight(lvl)
    out = []
    for i, it in enumerate(lvl.items):
        kind = NAMES.get(it["type"], str(it["type"]))
        if kind in UNSEEN:
            continue
        got = measure(items, it, steps, fogged, own, theirs, ours[i])
        if got is None:
            continue
        p = np.array([it["x"], it["y"], it["z"]], float)
        rows = []
        for d, (a, b) in zip(DISTANCES, got):
            r = rooms.round(it["room"], p, d)
            if r is None:
                r = (0.0, 0.0)
            rows.append([round(float(v), 1) for v in (a, b, r[0], r[1])])
        seen, place = sight.farthest(p)
        out.append(dict(item=i, kind=kind, seen=round(seen), place=place, sprite=it["type"] not in items.models, shade=it["intensity"], room=it["room"],
                        at=[it["x"], it["y"], it["z"]], rows=rows))
    return out


def over(row):
    """How much more the item stands out from its room than on the PlayStation."""
    a, b, ra, rb = row
    return (a - ra) - (b - rb)


def fit(data_dir, psx_dir, name):
    """The lines of saturn/item_lights/<level>.txt, each the light that brings the colours of what it is for, texel by
    texel, nearest the PlayStation's up close (their mean alone would turn a dark hole and a bright rim grey). An item
    with a shade of its own: that shade. A kind that takes its room's light, if an item of it still stands out by more
    than 8 of 255: the light its colours are stored for. The save crystal has a shine of its own, which the user
    chose."""
    lvl, rooms, items, own, theirs = opened(data_dir, psx_dir, name)
    steps, types = np.array(itemtables.object_steps()), trsat.item_types()
    kinds = lambda t: NAMES.get(t, str(t))
    gap = lambda it, ours=None: (lambda got: None if got is None else got[0][0] - got[0][1])(
        measure(items, it, steps, False, own, theirs, ours, (0,)))
    placed = {}
    for it in lvl.items:
        if kinds(it["type"]) not in UNSEEN | {"CRYSTAL"} and items.faces(it["type"]):
            placed.setdefault(it["type"], []).append(it)

    # the kinds' colours
    still = lambda t: t in items.models and t not in {types[n] for n in trsat.CREATURES}
    lit = {t for t, its in placed.items() if still(t) and all(it["intensity"] < 0 for it in its)}
    users = {lut: who for lut, who in itemtables.users(lvl).items() if who <= lit}
    blob0 = items.objects
    tables = lambda lut: struct.unpack_from(">16H", items.objects1, lut)
    chosen = {}

    def draw(at):
        blob = bytearray(blob0)
        for lut, who in users.items():
            if len({at.get(t) for t in who}) == 1 and None not in {at.get(t) for t in who}:
                struct.pack_into(">16H", blob, lut, *[itemtables.stored(c, at[next(iter(who))], steps) for c in tables(lut)])
        items.objects = bytes(blob)
        items.tex = {key: t for key, t in items.tex.items() if key[0] != "object"}

    for t in sorted(lit):
        # (with the kinds it shares a table with, together)
        joined, grown = {t}, True
        while grown:
            more = set().union(joined, *(who for who in users.values() if who & joined))
            grown, joined = more != joined, more
        if joined & set(chosen) or not any(who <= joined for who in users.values()):
            continue
        its = [it for k in joined for it in placed[k]]
        round_it = [rooms.round(it["room"], np.array([it["x"], it["y"], it["z"]], float), 0) for it in its]

        def judge(light):
            draw({**chosen, **({} if light is None else {k: light for k in joined})})
            gaps = [gap(it) for it in its]
            return (sum(measure(items, it, steps, False, own, theirs, None, (0,), True)[0][1] for it in its),
                    {n for n, (g, r) in enumerate(zip(gaps, round_it)) if g - (0 if r is None else r[0] - r[1]) > 8})
        before, was = judge(None)
        if not was:
            continue
        tried = [(judge(light), light) for light in range(16, 256, 8)]
        cost, at = min(((c, light) for (c, past), light in tried if past <= was), default=(before, None))
        if at is not None and cost < 0.7 * before:
            chosen.update({k: at for k in joined})
    draw(chosen)
    out = [f"kind {kinds(t)} {light}" for t, light in sorted(chosen.items(), key=lambda p: kinds(p[0]))]

    # the items' own shades
    done = {}
    for i, it in enumerate(lvl.items):
        t, has = it["type"], it["intensity"] >> 5
        if t not in placed or has <= 0:
            continue
        key = (t, it["intensity"])              # (a shade of its own lights it alike wherever it stands and turns)
        if key not in done:
            done[key], apart = has, lambda light: measure(items, it, steps, False, own, theirs, light << 5, (0,), True)[0][1]
            before = apart(has)
            if before >= 1:
                best = min(range(1, 256), key=lambda light: (round(apart(light), 2), abs(light - has)))
                if apart(best) < 0.9 * before:
                    done[key] = best
        if done[key] != has:
            out.append(f"{i} {kinds(t)} {done[key]}    # ({has})")
    return out


def with_hand_lines(path, lights):
    """The lines of a level's file, those marked "by hand" in the one there kept over the new ones."""
    kept = {}
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            kept = {tuple(line.split()[:2]): line.rstrip("\n") for line in f if not line.startswith("#") and "by hand" in line}
    lines = {tuple(line.split()[:2]): line for line in lights}
    lines.update(kept)
    order = lambda key: (key[0] != "kind", int(key[0]) if key[0] != "kind" else 0)
    return [lines[key] for key in sorted(lines, key=order)]


def fit_all(data_dir, psx_dir, names):
    """--fit: saturn/item_lights/<level>.txt written for the levels given."""
    os.makedirs(itemtables.LIGHTS, exist_ok=True)
    with concurrent.futures.ProcessPoolExecutor(3) as pool:
        for name, lights in zip(names, pool.map(fit, [data_dir] * len(names), [psx_dir] * len(names), names)):
            path = os.path.join(itemtables.LIGHTS, name + ".txt")
            lights = with_hand_lines(path, lights)
            with open(path, "w", encoding="utf-8", newline="\n") as f:
                f.write(HEAD + "".join(line + "\n" for line in lights))
            print(name, len(lights), "lines", [line for line in lights if line.startswith("kind")], flush=True)
    return 0


def known():
    """The items accepted as they are (KNOWN): {(level, item): line}."""
    if not os.path.exists(KNOWN):
        return {}
    with open(KNOWN, encoding="utf-8") as f:
        lines = [line.split() for line in f if line.strip() and not line.startswith("#")]
    return {(w[0], int(w[1])): w for w in lines}


def counted(g, k):
    """Whether item g's brightness at DISTANCES[k] is one a player can see: near, or a distance it can be viewed
    from in a straight line through the open rooms and doors."""
    return DISTANCES[k] <= max(g["seen"], 1)


def main():
    args = sys.argv[1:]
    limit = 8.0
    if "--limit" in args:
        k = args.index("--limit")
        limit = float(args[k + 1])
        del args[k:k + 2]
    accept, fitted, plain = "--accept" in args, "--fit" in args, "--plain" in args
    args = [a for a in args if a not in ("--accept", "--fit", "--plain")]
    data_dir, psx_dir, names = args[0], args[1], args[2:] or LEVELS
    if fitted or plain:
        os.environ["NO_ITEM_LIGHTS"] = "1"
    if fitted:
        return fit_all(data_dir, psx_dir, names)
    os.makedirs(OUT, exist_ok=True)
    accepted = known()
    new = 0
    for name in names:
        got = level(data_dir, psx_dir, name)
        with open(os.path.join(OUT, name + ("_plain" if plain else "") + ".json"), "w") as f:
            json.dump(dict(distances=DISTANCES, items=got), f, indent=0)
        # (the save crystal has a shine of its own, which the user chose)
        judged = [g for g in got if g["kind"] != "CRYSTAL"]
        print(f"\n{name}: {len(got)} items drawn, {len(got) - len(judged)} of them crystals (left out)")
        past = {}
        for k, d in enumerate(DISTANCES):
            rows = [g for g in judged if counted(g, k)]
            worst = [g for g in rows if over(g["rows"][k]) > limit]
            for g in worst:
                past.setdefault(g["item"], (g, k))
            print(f"  {'near' if not d else d}: {len(rows)} can be seen, {len(worst)} past {limit:g} of 255")
        for g, k in sorted(past.values(), key=lambda p: -over(p[0]["rows"][p[1]])):
            a, b, ra, rb = g["rows"][k]
            old = (name, g["item"]) in accepted
            new += not old
            print(f"      {'known' if old else 'NEW  '} item {g['item']:3} {g['kind']:16} room {g['room']:3} at {DISTANCES[k] or 'near'}: "
                  f"item {a:5.1f} / PS1 {b:5.1f}   room round it {ra:5.1f} / PS1 {rb:5.1f}")
        if accept:
            accepted = {key: w for key, w in accepted.items() if key[0] != name}
            accepted.update({(name, n): [name, str(n), g["kind"], str(DISTANCES[k]), f"{over(g['rows'][k]):.1f}"]
                             for n, (g, k) in past.items()})
    if accept:
        with open(KNOWN, "w", encoding="utf-8", newline="\n") as f:
            f.write("# itemlight.py --accept: the items past its limit, accepted as they are. Level, item, kind, the distance it\n"
                    "# is first past at (0: near), how far past the PlayStation it stands out from its room (of 255).\n")
            for key in sorted(accepted, key=lambda key: (LEVELS.index(key[0]), key[1])):
                f.write(" ".join(accepted[key]) + "\n")
        print(f"\n{len(accepted)} items in {os.path.relpath(KNOWN, ROOT)}")
        return 0
    print(f"\n{new} items past the limit that {os.path.basename(KNOWN)} doesn't list")
    return 1 if new else 0


if __name__ == "__main__":
    sys.exit(main())
