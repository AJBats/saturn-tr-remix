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
--ps1 <PSXDATA dir>: the PlayStation's meshes of the same statics too, for telling what a face was meant to be.
"""
import argparse
import base64
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import trpsx  # noqa: E402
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


def ps1_static_json(psx, pmeshes, atlas, images, static_id, place):
    """The PlayStation's mesh for the same static, as a reference: any shape of its texture page on a face,
    mapped straight across each triangle (kind -1, flags the texture's number)."""
    st = next(s for s in psx.static_meshes if s["id"] == static_id)
    mesh = pmeshes[st["mesh"]]

    def face(idx, tex, corners):
        t = psx.object_textures[tex]
        uv = [t["uv"][k] for k in corners]      # a triangle's fourth is unused, and zero
        x0, y0 = min(u for u, v in uv), min(v for u, v in uv)
        x1, y1 = max(u for u, v in uv) + 1, max(v for u, v in uv) + 1
        key = (t["tile"], t["clut"], x0, y0, x1, y1)
        if key not in images:
            rgba = bytearray()
            for y in range(y0, y1):
                for x in range(x0, x1):
                    c = psx.cluts[t["clut"]][trpsx.texel(psx, t["tile"], x, y)]
                    rgba += bytes(rgb(c)) + bytes([255 if c else 0])
            images[key] = atlas.add_image(x1 - x0, y1 - y0, bytes(rgba))
        return {"kind": -1, "flags": tex, "v": list(idx), "t": images[key], "mode": "affine",
                "st": [[(u - x0 + (u > x0)) / (x1 - x0), (v - y0 + (v > y0)) / (y1 - y0)] for u, v in uv]}

    faces = [face(idx, tex, (0, 1, 3, 2)) for idx, tex in mesh.quads]
    faces += [face(idx, tex, (0, 1, 2)) for idx, tex in mesh.triangles]
    out = {"name": f"PS1_{psx.name}_static{static_id}_mesh{st['mesh']}", "level": psx.name, "static": static_id,
           "mesh": st["mesh"], "pos": [place["x"], place["y"], place["z"]], "rotation": place["rotation"],
           "v": [list(v) for v in mesh.vertices], "f": faces}
    if mesh.intensities:
        out["intensity"] = list(mesh.intensities)
        out["shade"] = [max(0.0, min(1.0, 1 - i / 8191)) for i in mesh.intensities]
    else:
        out["shade"] = [max(0.0, min(1.0, 1 - place["intensity"] / 8191))] * len(mesh.vertices)
    return out


def square_of(t, corners):
    """A PlayStation texture's square on its page, from the corners a face uses, and each corner's place in it."""
    uv = [t["uv"][k] for k in corners]
    x0, y0 = min(u for u, v in uv), min(v for u, v in uv)
    w, h = max(u for u, v in uv) - x0, max(v for u, v in uv) - y0
    return (t["tile"], t["clut"], x0, y0, w, h), [((u - x0) // w, (v - y0) // h) for u, v in uv]


def saturn_squares(o, mesh, pmesh, psx, atlas, size=64, grid=8):
    """The Saturn's picture of each PlayStation texture square the mesh's quads use, and the pieces it is in.
    The Saturn cut each such quad into a grid of smaller ones, a piece of the texture on each (new vertices
    after the PlayStation's own, on the quad's surface); a piece is placed by where its corners lie on the
    quad. Returns {square: image} and {square: [piece]}, a piece its texture (flags, t, transp) and where
    its image's corners A B C D sit in the square (st)."""
    def at(q, s, t):
        return [(q[0][k] * (1 - s) + q[1][k] * s) * (1 - t) + (q[3][k] * (1 - s) + q[2][k] * s) * t for k in range(3)]

    images, pieces = {}, {}
    for idx, ptex in pmesh.quads:
        square, places = square_of(psx.object_textures[ptex], (0, 1, 3, 2))
        # the quad's corners in the square's order: top left, top right, bottom right, bottom left
        ring = [mesh.vertices[idx[places.index(c)]] for c in ((0, 0), (1, 0), (1, 1), (0, 1))]
        spots = [(s / grid, t / grid, at(ring, s / grid, t / grid)) for s in range(grid + 1) for t in range(grid + 1)]

        def spot(v):
            p = mesh.vertices[v]
            d, s, t = min((sum((a - b) ** 2 for a, b in zip(p, q)), s, t) for s, t, q in spots)
            return (s, t) if d <= 4 else None

        rgba, found = None, []
        for f in o["f"]:
            if f["mode"] != "quad":
                continue
            st = [spot(v) for v in f["v"]]
            if None in st or len(set(st)) < 4:
                continue
            if rgba is None:
                rgba = bytearray(atlas.images[images[square]][2]) if square in images else bytearray(size * size * 4)
            w, h, px = atlas.images[f["t"]]
            own = [tuple(k) for k in f["st"]]
            corners = {c: st[own.index(c)] for c in (A, B, C, D)}
            found.append({"st": corners, "flags": f["flags"], "t": f["t"], "transp": f["kind"] in TRANSP_TYPES})
            # the piece's image over its part of the square: straight across from three of its corners
            (s0, t0), (s1, t1), (s3, t3) = corners[A], corners[B], corners[D]
            xs, ys = [c[0] for c in st], [c[1] for c in st]
            for y in range(round(min(ys) * size), round(max(ys) * size)):
                for x in range(round(min(xs) * size), round(max(xs) * size)):
                    ds, dt = (x + 0.5) / size - s0, (y + 0.5) / size - t0
                    det = (s1 - s0) * (t3 - t0) - (s3 - s0) * (t1 - t0)
                    u = (ds * (t3 - t0) - dt * (s3 - s0)) / det
                    v = (dt * (s1 - s0) - ds * (t1 - t0)) / det
                    q = (min(h - 1, int(v * h)) * w + min(w - 1, int(u * w))) * 4
                    rgba[(y * size + x) * 4:(y * size + x) * 4 + 4] = px[q:q + 4]
        if rgba is not None:
            if square in images:
                atlas.images[images[square]] = (size, size, bytes(rgba))
            else:
                images[square] = atlas.add_image(size, size, bytes(rgba))
            pieces.setdefault(square, found)
    return images, pieces


def relaid_json(o, mesh, pmesh, psx, atlas):
    """A static's Saturn mesh with its whole triangles (kind 2) laid out the way the PlayStation's texture
    corners say they were meant, in faces the Saturn can draw.
    Two triangles that share an edge and make up a texture's square become a quad, cut into the same pieces
    the Saturn cut that square's own quads into, each with the piece of texture it already has; the new
    vertices take their place and light from the quad's corners.
    Two of the rest that share an edge and lie as a quad become that one quad, their texture whole on it.
    A triangle left alone keeps the half of the square the PlayStation shows on it: kind 8, a parallelogram
    whose other half the texture's end codes stop, which needs that half square made as a texture.
    The meshes' triangles are the same list on both discs. Returns the object and what changed."""
    whole = [f for f in mesh.faces if f[0] == trsat.MESH_T_TEX_WHOLE]
    if [f[1] for f in whole] != [tuple(t[0]) for t in pmesh.triangles]:
        raise ValueError(f"{o['name']}: the two discs' triangles differ")
    if not mesh.intensities:
        raise ValueError(f"{o['name']}: a mesh lit by normals, not done yet")
    images, pieces = saturn_squares(o, mesh, pmesh, psx, atlas)
    tris = []
    for (ftype, idx, flags), (_, ptex) in zip(whole, pmesh.triangles):
        square, places = square_of(psx.object_textures[ptex], (0, 1, 2))
        if square not in images:
            raise ValueError(f"{o['name']}: a triangle on a texture square none of the mesh's quads shows")
        tris.append({"v": idx, "st": dict(zip(idx, places)), "square": square, "flags": flags})
    verts, light = [list(v) for v in mesh.vertices], list(mesh.intensities)

    def vertex(p, i):
        near = min(range(len(verts)), key=lambda k: sum((a - b) ** 2 for a, b in zip(verts[k], p)))
        if sum((a - b) ** 2 for a, b in zip(verts[near], p)) <= 4:
            return near
        verts.append([round(c) for c in p])
        light.append(round(i))
        return len(verts) - 1

    def sub(a, b): return [x - y for x, y in zip(a, b)]
    def cross(a, b): return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]

    faces = [f for f, src in zip(o["f"], mesh.faces) if src[0] != trsat.MESH_T_TEX_WHOLE]
    kept = len(faces)
    number = [k for k, f in enumerate(mesh.faces) if f[0] == trsat.MESH_T_TEX_WHOLE]    # a triangle's face number
    used, stats = set(), {"quads": 0, "pieces": 0, "halves": 0, "joined": 0, "made": set()}
    for i, a in enumerate(tris):
        if i in used:
            continue
        mate = next((j for j, b in enumerate(tris) if j > i and j not in used and b["square"] == a["square"]
                     and len(set(a["v"]) & set(b["v"])) == 2
                     and all(a["st"][v] == b["st"][v] for v in set(a["v"]) & set(b["v"]))
                     and len(set({**a["st"], **b["st"]}.values())) == 4), None)
        if mate is None:
            continue
        used.update((i, mate))
        corner = {st: v for v, st in {**a["st"], **tris[mate]["st"]}.items()}
        ring = [corner[c] for c in ((0, 0), (1, 0), (1, 1), (0, 1))]

        def on(values, s, t):
            return [(values[0][k] * (1 - s) + values[1][k] * s) * (1 - t) + (values[3][k] * (1 - s) + values[2][k] * s) * t
                    for k in range(len(values[0]))]

        facing = cross(sub(verts[a["v"][1]], verts[a["v"][0]]), sub(verts[a["v"][2]], verts[a["v"][0]]))
        for piece in pieces[a["square"]]:
            vs = [vertex(on([verts[v] for v in ring], *piece["st"][c]), on([[light[v]] for v in ring], *piece["st"][c])[0])
                  for c in (A, B, C, D)]
            n = cross(sub(verts[vs[1]], verts[vs[0]]), sub(verts[vs[3]], verts[vs[0]]))
            # wound against the triangles it replaces: turned over, its texture mirrored to stay as it was
            flip = sum(x * y for x, y in zip(n, facing)) < 0
            kind = ((trsat.MESH_R_FLIP_TRANSP if flip else trsat.MESH_R_TRANSP) if piece["transp"]
                    else (trsat.MESH_R_FLIP_TEX if flip else trsat.MESH_R_TEX))
            faces.append({"kind": kind, "flags": piece["flags"], "t": piece["t"], "mode": "quad",
                          "v": [vs[1], vs[0], vs[3], vs[2]] if flip else vs, "st": [B, A, D, C] if flip else [A, B, C, D]})
            stats["pieces"] += 1
        stats["quads"] += 1
    # Two of the triangles left that share an edge without making up the square (each shows the same half):
    # one quad with the triangles' own texture whole, turned the way most of their corners had it
    for i, a in enumerate(tris):
        if i in used:
            continue
        for j, b in enumerate(tris):
            shared = set(a["v"]) & set(b["v"])
            if j <= i or j in used or b["square"] != a["square"] or b["flags"] & 0x1FFF != a["flags"] & 0x1FFF                     or len(shared) != 2:
                continue
            other = next(v for v in b["v"] if v not in shared)
            apex = next(k for k, v in enumerate(a["v"]) if v not in shared)
            ring = [a["v"][apex], a["v"][(apex + 1) % 3], other, a["v"][(apex + 2) % 3]]
            p = [verts[v] for v in ring]
            turns = [cross(sub(p[(k + 1) % 4], p[k]), sub(p[(k + 2) % 4], p[(k + 1) % 4])) for k in range(4)]
            if any(sum(x * y for x, y in zip(turns[0], t)) <= 0 for t in turns[1:]):
                continue    # not a quad: folded or with a corner pointing in
            # the texture's corners round the ring, either way and from any corner: the one most corners agree with
            best = max(((sum((a["st"].get(v) == c) + (b["st"].get(v) == c) for v, c in zip(ring, order)), -n, order, mirrored)
                        for n, (order, mirrored) in enumerate(
                            [([A, B, C, D][r:] + [A, B, C, D][:r], False) for r in range(4)]
                            + [([B, A, D, C][r:] + [B, A, D, C][:r], True) for r in range(4)])))
            _, _, order, mirrored = best
            first = order.index(B if mirrored else A)
            faces.append({"kind": trsat.MESH_R_FLIP_TEX if mirrored else trsat.MESH_R_TEX, "flags": (a["flags"] & 0x1FFF) << 4,
                          "t": atlas.object(a["flags"] & 0x1FFF, 0, False, False), "mode": "quad",
                          "v": ring[first:] + ring[:first], "st": [B, A, D, C] if mirrored else [A, B, C, D]})
            used.update((i, j))
            stats["joined"] += 1
            break
    for i, a in enumerate(tris):
        if i not in used:
            faces.append({"kind": trsat.MESH_T_TEX, "flags": a["flags"], "v": list(a["v"]), "t": images[a["square"]],
                          "mode": "affine", "st": [list(a["st"][v]) for v in a["v"]]})
            stats["halves"] += 1
            stats["made"].add((a["square"], tuple(sorted(a["st"].values()))))
    # the edit for the game (trsat.meshes): the triangles gone and the quads in their place. The halves need
    # textures the packer does not make yet, so those triangles stay as the disc has them.
    edit = {"mesh": o["mesh"], "expect": [len(mesh.vertices), len(mesh.faces)],
            "vertices": [v + [i] for v, i in zip(verts[len(mesh.vertices):], light[len(mesh.vertices):])],
            "remove": sorted(number[i] for i in used),
            "faces": [[f["kind"], f["flags"], f["v"]] for f in faces[kept:] if f["mode"] == "quad"]}
    out = dict(o, name=o["name"] + "_relaid", v=verts, f=faces, intensity=light,
               shade=[max(0.0, min(1.0, 1 - i / 8191)) for i in light])
    return out, dict(stats, made=len(stats["made"]), vertices=len(verts) - len(mesh.vertices),
                     faces=len(faces) - len(mesh.faces)), edit


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("data"), ap.add_argument("level"), ap.add_argument("out")
    ap.add_argument("--static", default=""), ap.add_argument("--rooms", default="")
    ap.add_argument("--edits", action="store_true",
                    help="with --ps1: write each static's re-laid triangles as an edit for the game (tools/mesh_edits)")
    ap.add_argument("--ps1", help="the PlayStation disc's PSXDATA folder: the same statics from it, as a reference")
    args = ap.parse_args()
    lvl = trsat.load(args.data, args.level)
    meshes = trsat.meshes(lvl, edited=False)
    rooms = [int(r) for r in args.rooms.split(",") if r]
    atlas = Atlas(lvl)
    objects = []
    for sid in (int(s) for s in args.static.split(",") if s):
        place = next(s for s in lvl.rooms[rooms[0]].static_meshes if s["mesh_id"] == sid)
        objects.append(static_json(lvl, meshes, atlas, sid, place))
    ps1_objects = []
    if args.ps1:
        psx = trpsx.load(args.ps1, args.level)
        pmeshes, pimages = trpsx.meshes(psx), {}
        for o in objects:
            place = dict(zip(("x", "y", "z"), o["pos"]), rotation=o["rotation"], intensity=0)
            ps1_objects.append(ps1_static_json(psx, pmeshes, atlas, pimages, o["static"], place))
            pst = next(s for s in psx.static_meshes if s["id"] == o["static"])
            relaid, n, edit = relaid_json(o, meshes[o["mesh"]], pmeshes[pst["mesh"]], psx, atlas)
            ps1_objects.append(relaid)
            if args.edits:
                folder = os.path.join(trsat.MESH_EDITS, lvl.name)
                os.makedirs(folder, exist_ok=True)
                with open(os.path.join(folder, f"{o['mesh']}.json"), "w", newline="\n") as f:
                    f.write("{\n" + ",\n".join(f' "{k}": {json.dumps(v)}' for k, v in edit.items()) + "\n}\n")
            print(f"{relaid['name']}: {n['quads']} pairs of triangles into {n['pieces']} quads, {n['joined']} pairs into one "
                  f"quad each, {n['halves']} triangles as halves of {n['made']} textures to make; {n['vertices']:+d} vertices, {n['faces']:+d} faces")
    table, images = TextureTable(lvl), {}
    room_objects = [room_json(lvl, lvl.rooms[r], table, atlas, images) for r in rooms]
    png, aw, ah, rects = atlas.pack()
    os.makedirs(args.out, exist_ok=True)
    with open(os.path.join(args.out, "atlas.png"), "wb") as f:
        f.write(base64.b64decode(png))
    with open(os.path.join(args.out, "scene.json"), "w") as f:
        json.dump({"atlas": [aw, ah], "rects": rects, "statics": objects, "rooms": room_objects,
                   "ps1": ps1_objects}, f)
    print(f"{args.out}: {len(objects)} statics, {len(room_objects)} rooms, atlas {aw}x{ah}, {len(atlas.images)} images")


if __name__ == "__main__":
    main()
