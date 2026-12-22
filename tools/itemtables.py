"""The colour tables of what stands still, stored for the light it stands in (OPEN_ISSUES 446). For the levels'
second set (Remix colours, PS1_LIGHTING=1).

The game darkens an object by taking the same steps off every colour (saturn/render.cpp kObjectCurve), where the
PlayStation multiplies: over all textures the mean is the PlayStation's, but a bright texture in a dim room comes out
too bright. An item that never moves to another light can have what the game will take off added to its colours first:
at that light every texel is then the PlayStation's, and near it, close. No work in the game.

saturn/item_lights/<level>.txt says which: an item's type, the light (the PlayStation's vertex colour, 128 the
texture's own colours). tools/itemlight.py --fit writes it: run it again after a change to kObjectCurve.
A table is stored so only if every model and static mesh drawing from it is of a type listed at the same light.
"""
import collections
import os
import re
import struct

import trsat

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LIGHTS = os.path.join(ROOT, "saturn", "item_lights")
DITHER = (-4, 0, -3, 1, 2, -2, 3, -1, -3, 1, -4, 0, 3, -1, 2, -2)      # the PlayStation's GPU's


def object_steps():
    """render.cpp's steps off (negative: brighter) for a mesh's or a sprite's shade in quarter levels, 0 .. 127."""
    with open(os.path.join(ROOT, "saturn", "render.cpp"), encoding="utf-8") as f:
        found = re.search(r"kObjectCurve\[[^\]]*\] = \{([^}]*)\}", f.read())
    at = [int(v) for v in found.group(1).split(",") if v.strip()]       # by light 0 .. 31
    if len(at) != 32:
        raise ValueError("render.cpp's kObjectCurve isn't a step for each of 32 lights")
    out = []
    for q in range(128):
        e = max(0, min(31 * 8, 2 * q - 3))
        g, part = e >> 3, e & 7
        out.append((at[31 - g] * (8 - part) + at[31 - min(g + 1, 31)] * part + 4) >> 3)
    return out


def stored(c, light, steps):
    """A 15-bit colour of the PlayStation's as the table holds it: what the game draws of it at light is the
    PlayStation's (the mean of its dither)."""
    if not c & 0x8000:
        return c
    off = steps[(255 - light) // 2]
    out = 0x8000
    for s in (0, 5, 10):
        e = min(255, ((c >> s) & 31) * 8 * light // 128)
        drawn = sum(min(255, max(0, e + d)) >> 3 for d in DITHER) / len(DITHER)
        out |= min(31, max(0, int(drawn + 0.5) + off)) << s
    return out


def texture_tables(t):
    """The offsets of an object texture's colour tables: its tile's and its smaller tiles'."""
    return [((t["clut"] + tile) & 0xFFFF) * 8 for tile in [t["tile"]] * (t["tile"] != 1) + [v for v in t["sub"] if v != 1]]


def mesh_textures(mesh):
    for kind, _, flags in mesh.faces:
        if kind in (trsat.MESH_T_COLOR, trsat.MESH_R_COLOR):
            continue
        if kind == trsat.MESH_T_TEX_WHOLE:
            yield flags & 0x1FFF
        elif kind in trsat.MESH_TRIANGLES:
            yield flags & 0x0FFF
        else:
            yield flags >> 4


def users(lvl):
    """{colour table: the types of the models drawn with it, 'static' a room's static mesh}"""
    meshes = trsat.meshes(lvl)
    out = collections.defaultdict(set)

    def add(mesh, who):
        for t in mesh_textures(mesh):
            for lut in texture_tables(lvl.object_textures[t]):
                out[lut].add(who)
    for m in lvl.models:
        for k in range(m["start"], m["start"] + m["count"]):
            add(meshes[k], m["type"])
    for s in lvl.static_meshes:
        add(meshes[s["mesh"]], "static")
    return out


def listed(name):
    """{type: light} of a level."""
    types, out = trsat.item_types(), {}
    path = os.path.join(LIGHTS, name + ".txt")
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            for line in f:
                w = line.split("#")[0].split()
                if w and w[0] not in types:
                    raise ValueError(f"{path}: no item type {w[0]}")
                if w:
                    out[types[w[0]]] = int(w[1])
    return out


def tables(lvl, lights=None):
    """{colour table: the light it is stored for} for a level (lights: {type: light} instead of the file's)."""
    lights = listed(lvl.name) if lights is None else lights
    out = {}
    if lights:
        for lut, who in users(lvl).items():
            at = {lights.get(t) for t in who}
            if len(at) == 1 and None not in at:
                out[lut] = at.pop()
    return out


def store(data, at):
    """An object texture blob, its colours still the PlayStation's own, with the tables of tables() stored."""
    out, steps = bytearray(data), object_steps()
    for lut, light in at.items():
        if lut + 32 <= len(out):
            struct.pack_into(">16H", out, lut, *[stored(c, light, steps) for c in struct.unpack_from(">16H", out, lut)])
    return bytes(out)
