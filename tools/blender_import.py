"""Run inside Blender: builds the objects of a tools/blender_export.py scene. An object that already exists is
left alone, so edits are never overwritten; rename or remove it to import it again.

    TRS_SCENE = r"...\\build\\blender\\statue"; exec(open(r"...\\tools\\blender_import.py").read())

A unit is a sector (1024 game units); game x y z is Blender x z -y, the game's y being down.

What each mesh carries, for the preview and for the way back:
  faces     tr_kind, tr_flags: the face as the level stores it (kind 0: a room face, flags its texture)
            tr_mode: 0 colour, 1 quad, 2 whole (kind 2 triangle), 3 para (kinds 8, 16 triangle), 4 affine
            (a PlayStation face, kind -1: its texture straight across each triangle)
  vertices  tr_vertex: the vertex's number in the level's mesh; tr_intensity: its light as stored (0 bright,
            8191 black), -1 where the mesh has normals
  corners   tr_uvq: where the Saturn samples the atlas, as (u * q, v, q); q is 0 at a whole triangle's
            pinched corner, 1 elsewhere, and the material divides by it
            tr_light: the vertex's shade times a colour face's colour
The material shows texture times light with no lamp, back faces hidden. Saturn objects get the modifier
"VDP1 rows" (vdp1_rows): quads drawn with VDP1's row by row mapping.
"""
import json
import math
import os

import bpy

UNIT = 1 / 1024
MODES = {"colour": 0, "quad": 1, "whole": 2, "para": 3, "affine": 4}


def trs_material(folder):
    """One material a scene folder: an export's faces point into its own atlas."""
    name = "TRS " + os.path.basename(os.path.normpath(folder))
    atlas_path = os.path.join(folder, "atlas.png")
    mat = bpy.data.materials.get(name)
    if mat:
        return mat
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.use_backface_culling = True
    nt = mat.node_tree
    nt.nodes.clear()
    image = bpy.data.images.load(atlas_path, check_existing=True)
    uvq = nt.nodes.new("ShaderNodeAttribute"); uvq.attribute_name = "tr_uvq"
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    div = nt.nodes.new("ShaderNodeMath"); div.operation = "DIVIDE"
    comb = nt.nodes.new("ShaderNodeCombineXYZ")
    tex = nt.nodes.new("ShaderNodeTexImage"); tex.image = image; tex.interpolation = "Closest"; tex.extension = "EXTEND"
    light = nt.nodes.new("ShaderNodeAttribute"); light.attribute_name = "tr_light"
    mul = nt.nodes.new("ShaderNodeMix"); mul.data_type = "RGBA"; mul.blend_type = "MULTIPLY"
    mul.inputs["Factor"].default_value = 1.0
    emit = nt.nodes.new("ShaderNodeEmission")
    clear = nt.nodes.new("ShaderNodeBsdfTransparent")
    mix = nt.nodes.new("ShaderNodeMixShader")
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    for i, n in enumerate((uvq, sep, div, comb, tex, mul, emit, mix, out)):
        n.location = (i * 220, 0)
    light.location, clear.location = (880, -320), (1320, -220)
    L = nt.links.new
    L(uvq.outputs["Vector"], sep.inputs[0])
    L(sep.outputs["X"], div.inputs[0]); L(sep.outputs["Z"], div.inputs[1])
    L(div.outputs[0], comb.inputs["X"]); L(sep.outputs["Y"], comb.inputs["Y"])
    L(comb.outputs[0], tex.inputs["Vector"])
    L(tex.outputs["Color"], mul.inputs["A"]); L(light.outputs["Color"], mul.inputs["B"])
    L(mul.outputs["Result"], emit.inputs["Color"])
    L(tex.outputs["Alpha"], mix.inputs["Fac"]); L(clear.outputs[0], mix.inputs[1]); L(emit.outputs[0], mix.inputs[2])
    L(mix.outputs[0], out.inputs["Surface"])
    return mat


def vdp1_rows(obj, level=4):
    """Draws the object's quads the way VDP1 fills them: each texture row a straight line from the edge A D to
    the edge B C, so a quad that tapers squeezes its rows at the narrow end. Blender alone would map each half
    of the quad straight across. A modifier cuts every face into a fine grid for drawing only: the faces to
    select and edit stay the mesh's own. (VDP1 does this on the screen, so on the Saturn the picture also
    shifts with the view; here it is fixed to the face.)"""
    group = bpy.data.node_groups.get("TRS VDP1 rows")
    if not group:
        group = bpy.data.node_groups.new("TRS VDP1 rows", "GeometryNodeTree")
        group.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
        group.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
        gin, cut, gout = (group.nodes.new(t) for t in ("NodeGroupInput", "GeometryNodeSubdivideMesh", "NodeGroupOutput"))
        cut.inputs["Level"].default_value = level
        cut.location, gout.location = (200, 0), (400, 0)
        group.links.new(gin.outputs[0], cut.inputs["Mesh"])
        group.links.new(cut.outputs["Mesh"], gout.inputs[0])
    if "VDP1 rows" not in obj.modifiers:
        mod = obj.modifiers.new("VDP1 rows", "NODES")
        mod.node_group = group
        mod.show_in_editmode, mod.show_on_cage = True, False


def signed_volume(o):
    total = 0.0
    for f in o["f"]:
        p = [o["v"][i] for i in f["v"]]
        for k in range(1, len(p) - 1):
            a, b, c = p[0], p[k], p[k + 1]
            total += (a[0] * (b[1] * c[2] - b[2] * c[1]) - a[1] * (b[0] * c[2] - b[2] * c[0])
                      + a[2] * (b[0] * c[1] - b[1] * c[0]))
    return total


def build(o, scene, mat, collection, reverse):
    if o["name"] in bpy.data.objects:
        return False
    aw, ah = scene["atlas"]
    verts = [(x * UNIT, z * UNIT, -y * UNIT) for x, y, z in o["v"]]
    faces, corners = [], []
    for f in o["f"]:
        rx, ry, rw, rh = scene["rects"][f["t"]]
        col = [c / 255 for c in f.get("col", (255, 255, 255))]
        cs = []
        for k, vi in enumerate(f["v"]):
            s, t = f["st"][k] if f["st"] else (0.5, 0.5)
            q = 0.0 if f["mode"] == "whole" and k == 2 else 1.0
            u, v = (rx + s * rw) / aw, 1 - (ry + t * rh) / ah
            shade = o["shade"][vi]
            # the plain UV map has no pinch: a whole triangle's third corner sits mid-bottom there
            plain = ((rx + 0.5 * rw) / aw, v) if q == 0 else (u, v)
            cs.append((vi, (u * q, v, q), [c * shade for c in col] + [1.0], plain))
        if reverse:
            cs.reverse()
        faces.append([c[0] for c in cs])
        corners += cs
    mesh = bpy.data.meshes.new(o["name"])
    mesh.from_pydata(verts, [], faces)
    A = mesh.attributes
    A.new("tr_uvq", "FLOAT_VECTOR", "CORNER").data.foreach_set("vector", [x for c in corners for x in c[1]])
    A.new("tr_light", "FLOAT_COLOR", "CORNER").data.foreach_set("color", [x for c in corners for x in c[2]])
    mesh.uv_layers.new(name="UVMap").data.foreach_set("uv", [x for c in corners for x in c[3]])
    A.new("tr_kind", "INT", "FACE").data.foreach_set("value", [f["kind"] for f in o["f"]])
    A.new("tr_flags", "INT", "FACE").data.foreach_set("value", [f["flags"] for f in o["f"]])
    A.new("tr_mode", "INT", "FACE").data.foreach_set("value", [MODES[f["mode"]] for f in o["f"]])
    A.new("tr_vertex", "INT", "POINT").data.foreach_set("value", list(range(len(verts))))
    A.new("tr_intensity", "INT", "POINT").data.foreach_set("value", o.get("intensity", [-1] * len(verts)))
    mesh.materials.append(mat)
    mesh.update()
    obj = bpy.data.objects.new(o["name"], mesh)
    x, y, z = o["pos"]
    obj.location = (x * UNIT, z * UNIT, -y * UNIT)
    obj.rotation_euler = (0, 0, -o["rotation"] / 65536 * 2 * math.pi)
    for key in ("level", "static", "mesh", "room", "water"):
        if key in o:
            obj["tr_" + key] = o[key]
    collection.objects.link(obj)
    return True


def run(folder):
    scene = json.load(open(os.path.join(folder, "scene.json")))
    mat = trs_material(folder)
    # the level's faces are wound the other way from Blender's if a closed mesh comes out inside out
    reverse = signed_volume(scene["statics"][0]) < 0 if scene["statics"] else False
    made, kept = [], []
    for group, name in ((scene["statics"], "TRS statics"), (scene["rooms"], "TRS rooms"),
                        (scene.get("ps1", []), "PS1 reference")):
        coll = bpy.data.collections.get(name)
        if not coll:
            coll = bpy.data.collections.new(name)
            bpy.context.scene.collection.children.link(coll)
        for o in group:
            (made if build(o, scene, mat, coll, reverse) else kept).append(o["name"])
            if not o["name"].startswith("PS1_"):
                vdp1_rows(bpy.data.objects[o["name"]])    # one imported before this existed gets it too
    return {"made": made, "left alone": kept, "reversed winding": reverse}


result = run(TRS_SCENE)  # noqa: F821
