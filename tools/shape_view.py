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
import os
import sys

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
    ('LEVEL8B', 75): 'The doorway is 1,024 tall on the Saturn, 2,048 on the PS1. Room 76 is room 75 flipped.',
    ('LEVEL6', 45): 'Midas rooms 45 and 78 between them: ceilings, a floor slope, one pathfinding box.',
    ('LEVEL6', 78): 'Midas rooms 45 and 78 between them: ceilings, a floor slope, one pathfinding box.',
    ('LEVEL10B', 43): 'A dip in the floor.',
}
SAT_UV = [0, 0, 1, 0, 1, 1, 0, 1]     # VDP1: the texture's corners on the face's A B C D (a triangle's D is its C)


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
                    rgba.append(0 if c == 0 else 255)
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
    atlas, places = None, []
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
            shown = list(base)
            for r in base:
                for p in sat.rooms[r].portals:
                    if p[0] not in shown and p[0] not in copies:
                        shown.append(p[0])
            wanted = shown + [sat.rooms[r].alternate for r in shown if sat.rooms[r].alternate >= 0]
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
                rooms.append({"i": r, "copy": r in copies, "alt": rs.alternate,
                              "s": sides[0].room(r, ms), "p": sides[1].room(r, mp), "sq": squares})
            n_s = sum(sum(marks[r][0]) for r in group)
            n_p = sum(sum(marks[r][1]) for r in group)
            n_sq = sum(len(x["sq"]) for x in rooms if x["i"] in group)
            names = ' and '.join(f"{r} (room {copies[r]} flipped)" if r in copies and copies[r] not in group else str(r)
                                 for r in group)
            title = f"{NAMES.get(level, level)}: room{'s' if len(group) > 1 else ''} {names}"
            note = NOTES.get((level, min(group)), '')
            print(f"{title}: {n_s} faces only on the Saturn, {n_p} only on the PS1, {n_sq} collision squares differ, "
                  f"{len(shown)} rooms shown")
            places.append({"title": title, "note": note, "level": level, "rooms": rooms, "changed": group,
                           "flips": any(sat.rooms[r].alternate >= 0 for r in base),
                           "flipFirst": all(r in copies for r in group),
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
