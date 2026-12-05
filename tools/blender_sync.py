"""Run inside Blender, on the active object (a static from tools/blender_import.py), after its faces were edited:

    TRS_DO = "refresh"; exec(open(r"...\\tools\\blender_sync.py").read())

  refresh        draws every face again as the Saturn would: its one texture whole, corner to corner. A cut in
                 Blender leaves the picture running on across the pieces, which the Saturn cannot do; this
                 puts the whole texture on each piece. Also the texel columns of the table (tr_units_...).
                 Reports the faces the Saturn cannot have (not 3 or 4 corners).
  turn           the selected faces' textures turned by one corner
  mirror         the selected faces' textures mirrored (a quad only: the level's flipped kinds)
  texture N      the selected faces given object texture N
  save FOLDER    refresh, then the object as an edit of the disc's mesh, written to FOLDER/<level>/<mesh>.json
                 (the game's tools/mesh_edits, read by trsat.meshes): vertices not on the disc's mesh added,
                 the disc's faces no longer there removed, the others added

A face's texture is tr_flags (packed as its tr_kind packs it); which of its corners the texture starts at is
tr_turn, counted round the face as the level winds it. A quad cut to a triangle becomes a whole triangle
(kind 2, the texture's bottom row pinched to its third corner), a triangle joined to a quad a quad (kind 9).
"""
import json
import math
import os

import bmesh
import bpy

UNIT = 1 / 1024
QUAD, QUAD_FLIP, QUAD_CLEAR, QUAD_FLIP_CLEAR, WHOLE = 9, 49, 17, 57, 2     # tools/trsat.py's face kinds
QUAD_KINDS = (QUAD, QUAD_FLIP, QUAD_CLEAR, QUAD_FLIP_CLEAR)
A, B, C, D = (0, 0), (1, 0), (1, 1), (0, 1)


def texture_of(kind, flags):
    return flags >> 4 if kind in QUAD_KINDS else flags & 0x1FFF


def layers(bm):
    F, L, V = bm.faces.layers, bm.loops.layers, bm.verts.layers
    turn = F.int.get("tr_turn") or F.int.new("tr_turn")
    return {"kind": F.int["tr_kind"], "flags": F.int["tr_flags"], "mode": F.int["tr_mode"], "turn": turn,
            "uvq": L.float_vector["tr_uvq"], "light": L.float_color["tr_light"],
            "w": F.int.get("tr_tex_w"), "h": F.int.get("tr_tex_h"),
            "across": F.float.get("tr_units_across"), "down": F.float.get("tr_units_down")}


def level_corners(face, lay):
    """The face's corners in the level's order, the texture's first corner first: Blender holds them wound
    the other way."""
    loops = list(face.loops)[::-1]
    k = face[lay["turn"]] % len(loops)
    return loops[k:] + loops[:k]


def game(co):
    return [co.x / UNIT, -co.z / UNIT, co.y / UNIT]


def refresh(obj, bm):
    atlas = json.loads(obj.active_material["tr_atlas"])
    (aw, ah), rects = atlas["size"], atlas["rects"]
    lay = layers(bm)
    bad = []
    for face in bm.faces:
        n = len(face.loops)
        kind, tex = face[lay["kind"]], texture_of(face[lay["kind"]], face[lay["flags"]])
        if n not in (3, 4) or str(tex) not in rects:
            bad.append(face.index)
            continue
        # a face whose corner count changed changes kind, keeping its texture; any other keeps its flags whole
        if n == 4 and kind not in QUAD_KINDS:
            face[lay["kind"]], face[lay["flags"]] = QUAD, tex << 4
        elif n == 3 and kind != WHOLE:
            face[lay["kind"]], face[lay["flags"]] = WHOLE, tex
        kind = face[lay["kind"]]
        face[lay["mode"]] = 1 if n == 4 else 2
        rx, ry, rw, rh = rects[str(tex)]
        corners = level_corners(face, lay)
        st = [A, B, C] if n == 3 else [B, A, D, C] if kind in (QUAD_FLIP, QUAD_FLIP_CLEAR) else [A, B, C, D]
        for k, (loop, (s, t)) in enumerate(zip(corners, st)):
            q = 0.0 if n == 3 and k == 2 else 1.0
            loop[lay["uvq"]] = ((rx + s * rw) / aw * q, 1 - (ry + t * rh) / ah, q)
        p = [game(loop.vert.co) for loop in corners]
        d = lambda i, j: math.dist(p[i], p[j])   # noqa: E731
        if n == 4:
            c = [st.index(k) for k in (A, B, C, D)]
            across, down = max(d(c[0], c[1]), d(c[3], c[2])), max(d(c[0], c[3]), d(c[1], c[2]))
        else:
            across, down = d(0, 1), max(d(0, 2), d(1, 2))
        if lay["w"]:
            face[lay["w"]], face[lay["h"]], face[lay["across"]], face[lay["down"]] = rw, rh, across / rw, down / rh
    return bad


def save(obj, bm, folder):
    bad = refresh(obj, bm)
    if bad:
        return {"not saved": "faces the Saturn cannot have (not 3 or 4 corners, or no texture)", "faces": bad}
    disc = json.loads(obj["tr_disc"])
    lay = layers(bm)
    number = {}
    for i, v in enumerate(disc["v"]):
        number.setdefault(tuple(v), i)
    own = bm.verts.layers.int["tr_vertex"]
    added = []

    def vertex(vert, loop):
        p = tuple(round(c) for c in game(vert.co))
        # the disc's own vertex where it still stands (the disc has several at one place, one a face)
        if 0 <= vert[own] < len(disc["v"]) and tuple(disc["v"][vert[own]]) == p:
            return vert[own]
        if p not in number:
            number[p] = len(disc["v"]) + len(added)
            # its light from the shade it is drawn with: 0 bright, 8191 black
            added.append(list(p) + [max(0, min(8191, round((1 - loop[lay["light"]][0]) * 8191)))])
        return number[p]

    faces = []
    for face in bm.faces:
        corners = level_corners(face, lay)
        faces.append([face[lay["kind"]], face[lay["flags"]], [vertex(loop.vert, loop) for loop in corners]])
    old = [[kind, flags, list(idx)] for kind, flags, idx in disc["f"]]
    edit = {"mesh": obj["tr_mesh"], "expect": [len(disc["v"]), len(old)], "vertices": added,
            "remove": [i for i, f in enumerate(old) if f not in faces], "faces": [f for f in faces if f not in old]}
    path = os.path.join(folder, obj["tr_level"], f"{obj['tr_mesh']}.json")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", newline="\n") as f:
        f.write("{\n" + ",\n".join(f' "{k}": {json.dumps(v)}' for k, v in edit.items()) + "\n}\n")
    return {"saved": path, "vertices added": len(added), "faces removed": len(edit["remove"]),
            "faces added": len(edit["faces"]), "faces in all": len(faces)}


def run(do):
    obj = bpy.context.active_object
    if "tr_disc" not in obj:
        return {"error": f"{obj.name} is not a static to edit"}
    editing = obj.mode == "EDIT"
    bm = bmesh.from_edit_mesh(obj.data) if editing else bmesh.new()
    if not editing:
        bm.from_mesh(obj.data)
    bm.faces.ensure_lookup_table()
    lay = layers(bm)
    word, _, arg = do.partition(" ")
    out = {"object": obj.name, "faces": len(bm.faces)}
    picked = [f for f in bm.faces if f.select]
    if word == "turn":
        for f in picked:
            f[lay["turn"]] = (f[lay["turn"]] + 1) % len(f.loops)
    elif word == "mirror":
        swap = {QUAD: QUAD_FLIP, QUAD_FLIP: QUAD, QUAD_CLEAR: QUAD_FLIP_CLEAR, QUAD_FLIP_CLEAR: QUAD_CLEAR}
        for f in picked:
            f[lay["kind"]] = swap.get(f[lay["kind"]], f[lay["kind"]])
    elif word == "texture":
        for f in picked:
            f[lay["flags"]] = int(arg, 0) << 4 if f[lay["kind"]] in QUAD_KINDS else int(arg, 0) | (f[lay["flags"]] & 0xE000)
    if word == "save":
        out.update(save(obj, bm, arg))
    else:
        out["faces the Saturn cannot have"] = refresh(obj, bm)
        out["selected"] = len(picked)
    if editing:
        bmesh.update_edit_mesh(obj.data)
    else:
        bm.to_mesh(obj.data)
        bm.free()
    return out


result = run(TRS_DO)  # noqa: F821
