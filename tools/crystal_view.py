"""Mock-up of a shinier save crystal under the Saturn's drawing rules, beside
the PS1's effect it copies (build/geo/crystal_view.html: game data inside, so
it stays in build/).

PS1 TR (SLUS_001.52: draw 80043d14, mesh 80050a8c, effect 800530b8) draws the
crystal with every vertex's normal, turned to the camera, picking a texel of
the frame being drawn: u = 128 + x * 127, v = 128 + y * 127 (normals 16300
long, >> 12 then >> 7), the texture page the draw buffer, colour 0xff4040
(texel * colour / 128: blue). The Saturn's VDP1 can't read its framebuffer
nor take a texel per vertex, so the page shows what it can do instead, from
a picture of the crystal's surroundings: a tile of it per face picked by the
face's normal, or a small texture per face made each frame by the CPU from
the picture through the face's three vertex normals (what the PS1 does, with
a still picture in place of the screen).

usage: python tools/crystal_view.py <DATA dir> <out.html>
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import diet  # noqa: E402
import trsat  # noqa: E402
from diet import rgb  # noqa: E402
from model_view import Atlas, mesh_json  # noqa: E402
from pack_level import ITEM, TextureTable  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))

# Places to look at: a level, which of its crystals, a title.
PLACES = [("LEVEL1", 0, "Caves, room 20"),
          ("LEVEL2", 0, "City of Vilcabamba"),
          ("LEVEL6", 0, "Palace Midas"),
          ("LEVEL7A", 0, "Cistern")]
ROOM_DEPTH = 2      # rooms through this many portals from the crystal's


def room_textured(lvl, room, table, atlas, images):
    """The room's faces in their textures (each texture once in the atlas),
    vertex shades as the room keeps them (1 = the texture as it is)."""
    vs = [c for v in room.vertices for c in (room.x + v[0], v[1], room.z + v[2])]
    shade = [round((v[3] & 31) / 16, 3) for v in room.vertices]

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
    faces = [{"c": list(q[:4]), "t": image(q[4])} for q in room.quads if q[4] < len(lvl.room_textures)]
    faces += [{"c": [t[0], t[1], t[2], t[2]], "t": image(t[3])} for t in room.triangles
              if t[3] < len(lvl.room_textures)]
    return {"v": vs, "s": shade, "f": faces}


def near_rooms(lvl, start):
    seen, edge = [start], [start]
    for _ in range(ROOM_DEPTH):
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
    for name, which, title in PLACES:
        lvl = trsat.load(data_dir, name)
        if atlas is None:
            atlas = Atlas(lvl)
        atlas.level(lvl)
        meshes = trsat.meshes(lvl)
        model = next(m for m in lvl.models if m["type"] == ITEM["CRYSTAL"])
        item = [it for it in lvl.items if it["type"] == ITEM["CRYSTAL"]][which]
        kf = diet.keyframes(lvl, model, model["anim"])
        a = lvl.anims[model["anim"]]
        table, images = TextureTable(lvl), {}
        rooms = near_rooms(lvl, item["room"])
        r = lvl.rooms[item["room"]]
        places.append({"title": title, "level": name, "room": item["room"],
                       "pos": [item["x"], item["y"], item["z"]],
                       "yaw": (item["rotation"] & 0xFFFF),
                       "ambient": r.ambient,
                       "lights": [[l["x"], l["y"], l["z"], l["intensity"], l["radius"]] for l in r.lights],
                       "mesh": mesh_json(meshes[model["start"]], atlas),
                       "anim": {"rate": a["frame_rate"], "kf": [{"p": k["p"], "r": k["r"][:3]} for k in kf]},
                       "rooms": [room_textured(lvl, lvl.rooms[ri], table, atlas, images) for ri in rooms]})
        print(f"{title}: crystal in room {item['room']}, {len(rooms)} rooms, {len(kf)} keyframes")
    png, aw, ah, rects = atlas.pack()
    data = {"atlas": {"png": png, "w": aw, "h": ah, "rects": rects}, "places": places}
    template = open(os.path.join(HERE, "crystal_view.html"), encoding="utf-8").read()
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(template.replace("/*DATA*/null", json.dumps(data, separators=(",", ":"))))
    print(f"{out_path}: {os.path.getsize(out_path) // 1024} KB, atlas {aw}x{ah}")


if __name__ == "__main__":
    main()
