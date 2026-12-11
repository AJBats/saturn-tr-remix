"""A 3D look at where two room textures meet with their shared colours darkened differently by
the per-texture curves (OPEN_ISSUES 398): the rooms round the joint, the two textures picked out,
every such edge between them drawn, the worst one marked, and Lara's start with her heading
(tools/seam_view.html). Game data inside, so it goes to build/.

usage: python tools/seam_view.py <DATA dir> <out.html>
"""
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import planepack  # noqa: E402
import trsat  # noqa: E402
from diet import rgb  # noqa: E402
from model_view import Atlas  # noqa: E402
from pack_level import TextureTable  # noqa: E402
from texart import texels_of  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
# level, title, the two textures, Lara's start (room, x, y, z, yaw): the starts the seam discs use
SPOTS = [
    ("LEVEL10A", "Mines: 9 | 18, lava floor, ranked first", 9, 18, (46, 72704, 3584, 59904, 0x52ED)),
    ("LEVEL1", "Caves: 14 | 21, snow floor, ranked third", 14, 21, (14, 27136, 6400, 50176, 0x8000)),
    ("LEVEL10C", "Pyramid: 46 | 60, a flat wall, 9 steps drawn", 46, 60, (21, 47616, -10752, 30208, 0xA000)),
    ("LEVEL8C", "Sanctuary: cliff rock 4 | 33", 4, 33, (15, 49664, -8448, 36352, 0x86BB)),
    ("LEVEL6", "Midas: 39 | 81", 39, 81, (42, 36352, -4608, 29184, 0x5B7E)),
    ("LEVEL8A", "Khamoon: 6 | 36", 6, 36, (62, 42496, 768, 42496, 0x7945)),
    ("LEVEL7B", "Tihocan: 51 | 56", 51, 56, (100, 20992, 2816, 68096, 0x9CDF)),
]
DEPTH = 2           # rooms through this many portals from Lara's


def near_rooms(lvl, start):
    seen, edge = [start], [start]
    for _ in range(DEPTH):
        nxt = []
        for r in edge:
            for p in lvl.rooms[r].portals:
                if p[0] not in seen:
                    seen.append(p[0])
                    nxt.append(p[0])
        edge = nxt
    return seen


def main():
    data_dir, out_path = sys.argv[1], sys.argv[2]
    atlas, places = None, []
    for level, title, ta, tb, (lroom, lx, ly, lz, lyaw) in SPOTS:
        lvl = trsat.load(data_dir, level)
        if atlas is None:
            atlas = Atlas(lvl)
        atlas.level(lvl)
        table, images = TextureTable(lvl), {}
        curves = {}
        for t in (ta, tb):
            pix, cols = table.sources[t][:2]
            rt = lvl.room_textures[t]
            curves[t] = [-a for a in planepack.rebase_adds(cols, texels_of(pix, rt["w"] * 2, rt["h"] * 2).tolist())[:17]]

        def image(tex):
            if tex not in images:
                pixels, colors = table.sources[tex][:2]
                t = lvl.room_textures[tex]
                rgba = bytearray()
                for byte in pixels:
                    for idx in (byte >> 4, byte & 15):
                        rgba += bytes(rgb(colors[idx]))
                        rgba.append(255)
                images[tex] = atlas.add_image(t["w"] * 2, t["h"] * 2, bytes(rgba))
            return images[tex]

        rooms, edges = [], {}
        for ri in near_rooms(lvl, lroom):
            room = lvl.rooms[ri]
            vs = [c for v in room.vertices for c in (room.x + v[0], v[1], room.z + v[2])]
            light = [v[3] & 31 for v in room.vertices]
            faces = []
            for corners, tex in [(q[:4], q[4]) for q in room.quads] + [((t[0], t[1], t[2], t[2]), t[3]) for t in room.triangles]:
                if tex >= len(lvl.room_textures):
                    continue
                faces.append({"c": list(corners), "t": image(tex), "k": 1 if tex == ta else 2 if tex == tb else 0})
                if tex in (ta, tb):
                    pts = [(vs[3 * i], vs[3 * i + 1], vs[3 * i + 2], light[i]) for i in dict.fromkeys(corners)]
                    for k in range(len(pts)):
                        p, q = pts[k], pts[(k + 1) % len(pts)]
                        key = tuple(sorted((p[:3], q[:3])))
                        edges.setdefault(key, {})[tex] = {p[:3]: p[3], q[:3]: q[3]}
            rooms.append({"v": vs, "l": light, "f": faces})
        seams = []
        for key, on in edges.items():
            if ta in on and tb in on:
                seam = max(abs(curves[ta][min(on[ta][c], 16)] - curves[tb][min(on[tb][c], 16)]) for c in key)
                seams.append({"a": list(key[0]), "b": list(key[1]), "s": seam})
        seams.sort(key=lambda e: -e["s"])
        worst = seams[0] if seams else None
        print(f"{title}: {len(rooms)} rooms, {len(seams)} edges between the two, worst {worst['s'] if worst else '-'} steps")
        places.append({"title": title, "rooms": rooms, "seams": seams,
                       "lara": [lx, ly, lz], "yaw": lyaw})
    png, aw, ah, rects = atlas.pack()
    data = {"atlas": {"png": png, "w": aw, "h": ah, "rects": rects}, "places": places}
    template = open(os.path.join(HERE, "seam_view.html"), encoding="utf-8").read()
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(template.replace("/*DATA*/null", json.dumps(data, separators=(",", ":"))))
    print(f"{out_path}: {os.path.getsize(out_path) // 1024} KB")


if __name__ == "__main__":
    main()
