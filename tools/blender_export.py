"""Static meshes and the rooms around them, written out for Blender (tools/blender_import.py reads the
result inside Blender). Game data, so the output stays in build/.

A face keeps what the Saturn draws it from: its kind and flags as the level stores them, and the picture of
its texture with the corners where VDP1 puts them. The three ways a textured face is drawn:
  quad    the texture's corners on the face's corners A B C D
  whole   a triangle of kind 2: the quad v0 v1 v2 v2, so every texture row runs from the edge v0 v2 to the
          edge v1 v2 and the bottom row ends up at the point v2
  para    a triangle of kinds 8 and 16: half of the parallelogram v0 v1 v1+v2-v0, the texture variant's end
          codes trimming the other half

usage: python tools/blender_export.py <DATA dir> <LEVEL> <out dir> --static ID[,ID...] --rooms N[,N...]

--static: static mesh ids; each is placed where the first of --rooms has it. --rooms: rooms to bring along.
"""
import argparse
import base64
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import trsat  # noqa: E402
from diet import COLOUR_TYPES, FLIP_TYPES, TRANSP_TYPES, TRIANGLE_ARRANGEMENT, TRIANGLE_VARIANT, rgb  # noqa: E402
from model_view import Atlas  # noqa: E402
from pack_level import TextureTable  # noqa: E402

# image corners A B C D as (s, t): s along a texture row, t down the rows
A, B, C, D = (0, 0), (1, 0), (1, 1), (0, 1)


def mesh_faces(mesh, atlas):
    """Each face: v its vertices, st the image corner at each (None for a colour face), t its image, col a
    colour face's colour, mode, and kind and flags as stored."""
    faces = []
    for ftype, idx, flags in mesh.faces:
        f = {"kind": ftype, "flags": flags, "v": list(idx), "t": 0}
        transp = ftype in TRANSP_TYPES
        if ftype in COLOUR_TYPES:
            f["mode"], f["col"], f["st"] = "colour", rgb(flags), None
        elif len(idx) == 4:
            f["mode"] = "quad"
            f["t"] = atlas.object(flags >> 4, 0, transp, False)
            f["st"] = [B, A, D, C] if ftype in FLIP_TYPES else [A, B, C, D]
        elif ftype == trsat.MESH_T_TEX_WHOLE:
            f["mode"] = "whole"
            f["t"] = atlas.object(flags & 0x1FFF, 0, transp, False)
            f["st"] = [A, B, C]     # C and D both sit on v2: blender_import.py pinches the rows there
        else:
            code = flags >> 12
            v0, v1, v2 = idx
            arrangement = TRIANGLE_ARRANGEMENT[code]
            if arrangement & 2:
                v1, v2 = v2, v1
                f["swapped"] = 1    # drawn the other way round from how it is stored and culled
            f["mode"] = "para"
            f["t"] = atlas.object(flags & 0x0FFF, TRIANGLE_VARIANT[code], transp, True)
            f["v"] = [v0, v1, v2]
            f["st"] = [D, A, C] if arrangement & 1 else [A, B, D]
        faces.append(f)
    return faces


def static_json(lvl, meshes, atlas, static_id, place):
    st = next(s for s in lvl.static_meshes if s["id"] == static_id)
    mesh = meshes[st["mesh"]]
    out = {"name": f"{lvl.name}_static{static_id}_mesh{st['mesh']}", "level": lvl.name, "static": static_id,
           "mesh": st["mesh"], "pos": [place["x"], place["y"], place["z"]], "rotation": place["rotation"],
           "v": [list(v) for v in mesh.vertices], "f": mesh_faces(mesh, atlas)}
    if mesh.normals:
        out["normals"] = [list(n) for n in mesh.normals]
        out["shade"] = [max(0.0, min(1.0, 1 - place["intensity"] / 8191))] * len(mesh.vertices)
    else:
        out["intensity"] = list(mesh.intensities)
        out["shade"] = [max(0.0, min(1.0, 1 - i / 8191)) for i in mesh.intensities]
    return out


def room_json(lvl, room, table, atlas, images):
    def image(tex, transp):
        if (tex, transp) not in images:
            pixels, colors = table.sources[tex][:2]
            t = lvl.room_textures[tex]
            rgba = bytearray()
            for byte in pixels:
                for i in (byte >> 4, byte & 15):
                    rgba += bytes(rgb(colors[i]))
                    rgba.append(0 if transp and i == 0 else 255)
            images[tex, transp] = atlas.add_image(t["w"] * 2, t["h"] * 2, bytes(rgba))
        return images[tex, transp]

    faces = [{"v": list(q[:4]), "st": [A, B, C, D], "t": image(q[4], q[5]), "mode": "quad", "kind": 0, "flags": q[4]}
             for q in room.quads if q[4] < len(lvl.room_textures)]
    # a room triangle is drawn as the quad a b c c (renderer/faces.cpp), like a mesh's whole triangle
    faces += [{"v": list(t[:3]), "st": [A, B, C], "t": image(t[3], False), "mode": "whole", "kind": 0, "flags": t[3]}
              for t in room.triangles if t[3] < len(lvl.room_textures)]
    return {"name": f"{lvl.name}_room{room.index}", "level": lvl.name, "room": room.index, "pos": [room.x, 0, room.z],
            "rotation": 0, "water": room.flags & 1, "v": [list(v[:3]) for v in room.vertices],
            "shade": [(v[3] & 31) / 16 for v in room.vertices], "f": faces}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("data"), ap.add_argument("level"), ap.add_argument("out")
    ap.add_argument("--static", default=""), ap.add_argument("--rooms", default="")
    args = ap.parse_args()
    lvl = trsat.load(args.data, args.level)
    meshes = trsat.meshes(lvl)
    rooms = [int(r) for r in args.rooms.split(",") if r]
    atlas = Atlas(lvl)
    objects = []
    for sid in (int(s) for s in args.static.split(",") if s):
        place = next(s for s in lvl.rooms[rooms[0]].static_meshes if s["mesh_id"] == sid)
        objects.append(static_json(lvl, meshes, atlas, sid, place))
    table, images = TextureTable(lvl), {}
    room_objects = [room_json(lvl, lvl.rooms[r], table, atlas, images) for r in rooms]
    png, aw, ah, rects = atlas.pack()
    os.makedirs(args.out, exist_ok=True)
    with open(os.path.join(args.out, "atlas.png"), "wb") as f:
        f.write(base64.b64decode(png))
    with open(os.path.join(args.out, "scene.json"), "w") as f:
        json.dump({"atlas": [aw, ah], "rects": rects, "statics": objects, "rooms": room_objects}, f)
    print(f"{args.out}: {len(objects)} statics, {len(room_objects)} rooms, atlas {aw}x{ah}, {len(atlas.images)} images")


if __name__ == "__main__":
    main()
