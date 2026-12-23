"""The room shapes the Saturn and the PlayStation have otherwise (OPEN_ISSUES 409) side by side in 3D: every
room whose faces differ, with the rooms through its doorways, the Saturn's rooms in the Saturn's textures beside
the PS1's in the PS1's, one camera for both, the faces only one of them has picked out, and the collision
squares that differ (tools/shape_view.html). Game data inside, so it goes to build/.

Faces are matched by their corners' places, not their numbers: a face is "only on the Saturn" when the PS1 has
no face on the same corners. Light is each vertex's own, 16 = full (the PS1's 0..255 >> 3, the Saturn's scale).
Static meshes and items are not drawn.

usage: python -I tools/shape_view.py <Saturn DATA dir> <PSXDATA dir> <out.html> [LEVEL ...]
"""
import collections
import json
import math
import os
import re
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import trpsx  # noqa: E402
import trsat  # noqa: E402
from diet import rgb  # noqa: E402
from model_view import Atlas  # noqa: E402
from pack_level import TextureTable  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
LEVELS = ['GYM', 'LEVEL1', 'LEVEL2', 'LEVEL3A', 'LEVEL3B', 'LEVEL4', 'LEVEL5', 'LEVEL6', 'LEVEL7A', 'LEVEL7B',
          'LEVEL8A', 'LEVEL8B', 'LEVEL8C', 'LEVEL10A', 'LEVEL10B', 'LEVEL10C']
NAMES = {'GYM': "Lara's Home", 'LEVEL1': 'Caves', 'LEVEL2': 'City of Vilcabamba', 'LEVEL3A': 'The Lost Valley',
         'LEVEL3B': 'Tomb of Qualopec', 'LEVEL4': "St. Francis' Folly", 'LEVEL5': 'Colosseum',
         'LEVEL6': 'Palace Midas', 'LEVEL7A': 'The Cistern', 'LEVEL7B': 'Tomb of Tihocan',
         'LEVEL8A': 'City of Khamoon', 'LEVEL8B': 'Obelisk of Khamoon', 'LEVEL8C': 'Sanctuary of the Scion',
         'LEVEL10A': "Natla's Mines", 'LEVEL10B': 'Atlantis', 'LEVEL10C': 'The Great Pyramid'}
# what OPEN_ISSUES 409 says of each place, by its level and lowest room
NOTES = {
    ('LEVEL8C', 53): 'The Saturn has an open shaft 15,360 tall over 5 squares with no room above; the PS1 gives it a ceiling.',
    ('LEVEL8C', 13): 'The Saturn has a vertical opening between rooms 13 and 14; the PS1 seals it with a slope.',
    ('LEVEL10A', 45): 'The PS1 reworked a corner: ceilings in 10 squares. Room 90 is room 45 flipped.',
    ('LEVEL8B', 75): 'The doorway between rooms 75 and 76 is 1,024 tall on the Saturn, 2,048 on the PS1.',
    ('LEVEL6', 45): 'Midas rooms 45 and 78 between them: ceilings, a floor slope, one pathfinding box.',
    ('LEVEL6', 78): 'Midas rooms 45 and 78 between them: ceilings, a floor slope, one pathfinding box.',
    ('LEVEL10B', 43): 'A dip in the floor.',
}
SAT_UV = [0, 0, 1, 0, 1, 1, 0, 1]
REACH = 12288       # rooms whose box comes this near the change are drawn too
EYE, TREAD = 800, 250   # Lara's eye above the floor; above the water treading


def item_names():
    """The engine's item type names (openlara/common.h ITEM_TYPES), in plain words."""
    text = open(os.path.join(os.path.dirname(HERE), 'openlara', 'common.h'), encoding='latin-1').read()
    body = text[text.index('#define ITEM_TYPES(E)'):]
    body = body[:body.index('\n\n')]
    return [n.lower().replace('_', ' ') for n in re.findall(r'E\(\s*(\w+)\s*\)', body)]


def absolute(room, v):
    return (room.x + v[0], v[1], room.z + v[2])


def face_keys(room):
    keys = [frozenset(absolute(room, room.vertices[i]) for i in q[:4]) for q in room.quads]
    return keys + [frozenset(absolute(room, room.vertices[i]) for i in t[:3]) for t in room.triangles]


def only_marks(mine, theirs):
    """For each of my faces, 1 if the other side has no face left on the same corners."""
    left, out = collections.Counter(theirs), []
    for k in mine:
        out.append(0 if left[k] > 0 else 1)
        left[k] -= 1
    return out


def slants(words, index):
    """The floor and ceiling slant words of a sector's floor data (0 for none)."""
    floor = ceiling = 0
    if not index:
        return floor, ceiling
    i = index
    while True:
        cmd = words[i]
        func = cmd & 0x1F
        if func == 2:
            floor = words[i + 1]
            i += 2
        elif func == 3:
            ceiling = words[i + 1]
            i += 2
        else:
            break
        if cmd & 0x8000:
            break
    return floor, ceiling


def s8(v):
    return v - 256 if v > 127 else v


def corner_heights(sector, words):
    """The floor's and the ceiling's height at the square's corners (x0 z0, x1 z0, x1 z1, x0 z1), None where
    the square is wall or opens to another room, as the game's Sector::getFloor and getCeiling slope them."""
    _fd, _box, below, floor, above, ceiling = sector
    if floor == -127:
        return None, None
    fs, cs = slants(words, sector[0])
    corners = [(0, 0), (1024, 0), (1024, 1024), (0, 1024)]
    out = []
    for base, word, is_floor, through in ((floor, fs, True, below), (ceiling, cs, False, above)):
        if through != 255:
            out.append(None)
            continue
        sx, sz = s8(word & 0xFF), s8(word >> 8)
        hs = []
        for dx, dz in corners:
            h = base * 256
            if is_floor:
                h += -(sx * dx >> 2) if sx < 0 else sx * (1024 - dx) >> 2
                h += -(sz * dz >> 2) if sz < 0 else sz * (1024 - dz) >> 2
            else:
                h += sx * (1024 - dx) >> 2 if sx < 0 else -(sx * dx >> 2)
                h += sz * dz >> 2 if sz < 0 else -(sz * (1024 - dz) >> 2)
            hs.append(h)
        out.append(hs)
    return out[0], out[1]


class Side:
    """One console's level: its rooms as the page draws them, textures into the shared atlas."""

    def __init__(self, lvl, atlas, psx):
        self.lvl, self.atlas, self.psx = lvl, atlas, psx
        self.images = {}
        if not psx:
            self.table = TextureTable(lvl)
        self.words = lvl.floor if psx else lvl.floors

    def sat_image(self, tex, see_through):
        key = (tex, see_through)
        if key not in self.images:
            pixels, colors = self.table.sources[tex][:2]
            t = self.lvl.room_textures[tex]
            rgba = bytearray()
            for byte in pixels:
                for idx in (byte >> 4, byte & 15):
                    rgba += bytes(rgb(colors[idx]))
                    rgba.append(0 if see_through and idx == 0 else 255)
            self.images[key] = self.atlas.add_image(t["w"] * 2, t["h"] * 2, bytes(rgba))
        return self.images[key]

    def psx_image(self, tex):
        """The object texture's rectangle of its tile in its colour table, and its corners' places in it."""
        t = self.lvl.object_textures[tex]
        x0, y0, x1, y1 = trpsx.texture_rect(t)
        if tex not in self.images:
            clut = self.lvl.cluts[t["clut"]]
            rgba = bytearray()
            for y in range(y0, y1):
                for x in range(x0, x1):
                    c = clut[trpsx.texel(self.lvl, t["tile"], x, y)]
                    rgba += bytes(rgb(c & 0x7FFF))
                    # colour 0 is see-through; on the blended (attribute 2) faces drawn solid, as the Saturn's are
                    rgba.append(0 if c == 0 and t["attribute"] != 2 else 255)
            self.images[tex] = self.atlas.add_image(x1 - x0, y1 - y0, bytes(rgba))
        w, h = x1 - x0, y1 - y0
        uv = [((u - x0 + 0.5) / w, (v - y0 + 0.5) / h) for u, v in t["uv"]]
        return self.images[tex], uv

    def room(self, index, marks):
        room = self.lvl.rooms[index]
        vs = [c for v in room.vertices for c in absolute(room, v)]
        light = [((v[3] & 0xFF) >> 3) if self.psx else (v[3] & 31) for v in room.vertices]
        faces = []
        shapes = [(q[:4], q[4], len(q) > 5 and q[5]) for q in room.quads]
        shapes += [((t[0], t[1], t[2], t[2]), t[3], False) for t in room.triangles]
        for (corners, tex, see_through), only in zip(shapes, marks):
            if self.psx:
                if tex < len(self.lvl.object_textures):
                    image, uv = self.psx_image(tex)
                    # the PS1's texture corners go in rows: a b first, then d c (tools/trpsx.py's Mesh)
                    order = (0, 1, 3, 2) if corners[2] != corners[3] else (0, 1, 2, 2)
                    flat = [c for k in order for c in uv[k]]
                else:
                    image, flat = 0, [0.5] * 8
            elif tex < len(self.lvl.room_textures):
                image, flat = self.sat_image(tex, see_through), SAT_UV
            else:
                image, flat = 0, [0.5] * 8
            faces.append({"c": list(corners), "t": image, "u": [round(x, 4) for x in flat], "o": only})
        return {"v": vs, "l": light, "f": faces}


def standing_spots(rooms, index):
    """Where Lara can be in a room: the middles of squares she can stand on and of water surfaces she can tread
    (the square opens down into a water room), as the eye's place (x, y, z) and whether she treads water."""
    room, out = rooms[index], []
    for k, (_fd, box, below, floor, _above, ceiling) in enumerate(room.sectors):
        x, z = k // room.z_sectors, k % room.z_sectors
        if floor == -127 or floor - ceiling < 4 or not (0 < x < room.x_sectors - 1 and 0 < z < room.z_sectors - 1):
            continue
        treading = below != 255 and rooms[below].flags & 1 and not room.flags & 1
        if below != 255 and not treading or box == 0xFFFF and not treading:
            continue
        out.append(((room.x + x * 1024 + 512, floor * 256 - (TREAD if treading else EYE), room.z + z * 1024 + 512),
                    bool(treading)))
    return out


def room_triangles(room):
    """A room's faces as triangles (a, b, c), the side the game draws the one (b - a) x (c - a) points away from
    (floors' point down)."""
    v = np.array([absolute(room, p) for p in room.vertices], dtype=np.float64).reshape(-1, 3)
    tris = []
    for q in room.quads:
        tris += [(q[0], q[1], q[2]), (q[0], q[2], q[3])]
    tris += [(t[0], t[1], t[2]) for t in room.triangles]
    return v[np.array(tris, dtype=np.int64).reshape(-1, 3)]


def changed_faces(room, marks):
    """The middles and normals of a room's faces that only this console has, the normal toward the drawn side."""
    out = []
    shapes = [q[:4] for q in room.quads] + [t[:3] for t in room.triangles]
    for corners, only in zip(shapes, marks):
        if only:
            p = np.array([absolute(room, room.vertices[i]) for i in corners], dtype=np.float64)
            out.append((p.mean(axis=0), np.cross(p[2] - p[0], p[1] - p[0])))
    return out


def blocked(eye, target, tris, lo, hi, slack=40.0):
    """Whether a face the game draws, seen from its drawn side, stands between the eye and the target."""
    d = target - eye
    length = np.linalg.norm(d)
    if length < 1:
        return False
    a, b = np.minimum(eye, target), np.maximum(eye, target)
    near = np.all(hi >= a, axis=1) & np.all(lo <= b, axis=1)
    t = tris[near]
    if not len(t):
        return False
    d = d / length
    e1, e2 = t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]
    pv = np.cross(d, e2)
    det = np.einsum('ij,ij->i', e1, pv)
    front = det < -1e-9         # the ray meets the face's drawn side
    inv = np.where(front, 1.0 / np.where(front, det, 1.0), 0.0)
    tv = eye - t[:, 0]
    u = np.einsum('ij,ij->i', tv, pv) * inv
    qv = np.cross(tv, e1)
    v = (qv @ d) * inv
    dist = np.einsum('ij,ij->i', e2, qv) * inv
    return bool(np.any(front & (u >= 0) & (u <= 1) & (v >= 0) & (u + v <= 1) & (dist > 1) & (dist < length - slack)))


def views_of(spots, samples, sides_tris, count=5):
    """The places Lara can be that see most of the change, the best first, apart from each other: each a view
    x:y:z:heading:pitch (degrees) at the middle of what it sees, from a step behind her eye where that sees as much
    (as the game's camera sits behind Lara), with the share of the change it sees."""
    boxes = [(t.min(axis=1), t.max(axis=1)) for t in sides_tris]

    def seen_from(eye):
        seen, share, sides, nearest = [], 0.0, 0, np.inf
        for k in (0, 1):
            if not samples[k]:
                continue
            sides += 1
            n = 0
            for mid, normal in samples[k]:
                if np.dot(normal, eye - mid) > 0 and not blocked(eye, mid, sides_tris[k], *boxes[k]):
                    n += 1
                    seen.append(mid)
                    nearest = min(nearest, np.linalg.norm(mid - eye))
            share += n / len(samples[k])
        return (share / sides if sides else 0.0), seen, nearest

    judged = []
    for eye, treading in spots:
        eye = np.array(eye, dtype=np.float64)
        share, seen, nearest = seen_from(eye)
        if seen:
            score = share - max(0.0, (2000 - nearest) / 2000) - max(0.0, (nearest - 9000) / 9000)
            judged.append((score, share, eye, np.mean(seen, axis=0), treading))
    judged.sort(key=lambda j: -j[0])
    out = []
    for score, share, eye, aim, treading in judged:
        if any(np.linalg.norm(eye - np.array(o["at"])) < 2048 for o in out):
            continue
        flat = np.array([aim[0] - eye[0], 0.0, aim[2] - eye[2]])
        flat = flat / max(1.0, np.linalg.norm(flat))
        cam, cam_share = eye, share
        for back in (1500, 1000, 500):
            c = eye - flat * back + np.array([0.0, -300.0, 0.0])
            c_share = seen_from(c)[0]
            if c_share >= share - 0.05:
                cam, cam_share = c, c_share
                break
        d = aim - cam
        heading = math.degrees(math.atan2(d[0], d[2])) % 360
        pitch = max(-60.0, min(60.0, math.degrees(math.atan2(-d[1], math.hypot(d[0], d[2])))))
        out.append({"at": [int(c) for c in eye], "view": [int(cam[0]), int(cam[1]), int(cam[2]), round(heading), round(pitch)],
                    "share": round(cam_share, 2), "treading": treading})
        if len(out) == count:
            break
    return out


def room_box(room):
    return (np.array([room.x, room.y_top, room.z], dtype=np.float64),
            np.array([room.x + room.x_sectors * 1024, room.y_bottom, room.z + room.z_sectors * 1024], dtype=np.float64))


def groups(rooms, diff):
    """Rooms with differences, joined when a doorway or a flip links them."""
    parent = {r: r for r in diff}

    def find(r):
        while parent[r] != r:
            r = parent[r]
        return r
    for r in diff:
        links = [p[0] for p in rooms[r].portals] + [rooms[r].alternate]
        for o in links:
            if o in parent:
                parent[find(r)] = find(o)
    out = collections.defaultdict(list)
    for r in diff:
        out[find(r)].append(r)
    return sorted(out.values())


def main():
    sat_dir, psx_dir, out_path = sys.argv[1:4]
    levels = sys.argv[4:] or LEVELS
    atlas, places, names = None, [], item_names()
    for level in levels:
        sat, psx = trsat.load(sat_dir, level), trpsx.load(psx_dir, level)
        if len(sat.rooms) != len(psx.rooms):
            print(f"{level}: {len(sat.rooms)} rooms on the Saturn, {len(psx.rooms)} on the PS1: skipped")
            continue
        marks = {}
        for i, (rs, rp) in enumerate(zip(sat.rooms, psx.rooms)):
            ks, kp = face_keys(rs), face_keys(rp)
            ms, mp = only_marks(ks, kp), only_marks(kp, ks)
            if any(ms) or any(mp):
                marks[i] = (ms, mp)
        if not marks:
            print(f"{level}: no face differs")
            continue
        if atlas is None:
            atlas = Atlas(sat)
        copies = {r.alternate: i for i, r in enumerate(sat.rooms) if r.alternate >= 0}
        sides = [Side(sat, atlas, False), Side(psx, atlas, True)]
        for group in groups(sat.rooms, sorted(marks)):
            base = sorted({copies.get(r, r) for r in group})
            flipped = all(r in copies for r in group)      # a change only in a flipped room is shown flipped first
            points = np.array([c for r in group for side, room in ((0, sat.rooms[r]), (1, psx.rooms[r]))
                               for keys in [face_keys(room)] for k, m in zip(keys, marks[r][side]) if m for c in k],
                              dtype=np.float64)
            lo, hi = points.min(axis=0), points.max(axis=0)
            shown = list(base)
            for i, room in enumerate(sat.rooms):
                if i in copies or i in shown:
                    continue
                a, b = room_box(room)
                if np.linalg.norm(np.maximum(0, np.maximum(a - hi, lo - b))) <= REACH:
                    shown.append(i)
            wanted = shown + [sat.rooms[r].alternate for r in shown if sat.rooms[r].alternate >= 0]
            drawn = [sat.rooms[r].alternate if flipped and sat.rooms[r].alternate >= 0 else r for r in shown]
            here = [r for r in drawn if r in group or copies.get(r, -1) in group or sat.rooms[r].alternate in group]
            tris = [np.concatenate([room_triangles(lvl.rooms[r]) for r in drawn]) for lvl in (sat, psx)]
            samples = [[f for r in here if r in marks for f in changed_faces(lvl.rooms[r], marks[r][k])]
                       for k, lvl in enumerate((sat, psx))]
            spots = [s_ for r in here for s_ in standing_spots(sat.rooms, r)]
            views = views_of(spots, samples, tris)
            rooms = []
            for r in wanted:
                rs, rp = sat.rooms[r], psx.rooms[r]
                ms, mp = marks.get(r, ([0] * len(face_keys(rs)), [0] * len(face_keys(rp))))
                squares = []
                if (rs.z_sectors, rs.x_sectors) == (rp.z_sectors, rp.x_sectors):
                    for k, (a, b) in enumerate(zip(rs.sectors, rp.sectors)):
                        ha, hb = corner_heights(a, sides[0].words), corner_heights(b, sides[1].words)
                        if ha != hb or a[2] != b[2] or a[4] != b[4]:
                            x, z = k // rs.z_sectors, k % rs.z_sectors
                            squares.append({"x": rs.x + x * 1024, "z": rs.z + z * 1024, "s": list(ha), "p": list(hb)})
                items = [{"n": names[it["type"]] if it["type"] < len(names) else f"item type {it['type']}",
                          "x": it["x"], "y": it["y"], "z": it["z"]} for it in sat.items if it["room"] == copies.get(r, r)]
                rooms.append({"i": r, "copy": r in copies, "alt": rs.alternate,
                              "s": sides[0].room(r, ms), "p": sides[1].room(r, mp), "sq": squares, "items": items})
            n_s = sum(sum(marks[r][0]) for r in group)
            n_p = sum(sum(marks[r][1]) for r in group)
            n_sq = sum(len(x["sq"]) for x in rooms if x["i"] in group)
            label = ' and '.join(f"{r} (room {copies[r]} flipped)" if r in copies and copies[r] not in group else str(r)
                                 for r in group)
            title = f"{NAMES.get(level, level)}: room{'s' if len(group) > 1 else ''} {label}"
            note = NOTES.get((level, min(group)), '')
            print(f"{title}: {n_s} faces only on the Saturn, {n_p} only on the PS1, {n_sq} collision squares differ, "
                  f"{len(shown)} rooms shown, best view sees {views[0]['share'] if views else '-'} of the change")
            places.append({"title": title, "note": note, "level": level, "rooms": rooms, "changed": group,
                           "flips": any(sat.rooms[r].alternate >= 0 for r in base),
                           "flipFirst": flipped, "views": views,
                           "counts": [n_s, n_p, n_sq]})
    png, aw, ah, rects = atlas.pack()
    print(f"atlas {aw} x {ah}")
    data = {"atlas": {"png": png, "w": aw, "h": ah, "rects": rects}, "places": places}
    template = open(os.path.join(HERE, "shape_view.html"), encoding="utf-8").read()
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(template.replace("/*DATA*/null", json.dumps(data, separators=(",", ":"))))
    print(f"{out_path}: {os.path.getsize(out_path) // 1024} KB")


if __name__ == "__main__":
    main()
