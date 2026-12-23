"""pack_level.py with the level's room textures on hue rows (tools/huerows.py, the two ladders): a
trial, apart from pack_level.py so that the levels packed without it are the game's own.

    HUE_CURVE=ps1 python -I tools/pack_hue.py DATA LEVEL OUT.PKD PSXDATA      (as pack_level.py)
"""
import functools
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import facepack  # noqa: E402
import huerows  # noqa: E402
import itemtables  # noqa: E402
import pack_level  # noqa: E402
import planepack  # noqa: E402
import trsat  # noqa: E402

Table = pack_level.TextureTable
drop_unread, pack = Table.drop_unread, Table.pack


# The objects that stand among the walls and are of their stone: they go on the coarse rows in place, no copies,
# but for a colour table something else is drawn with too (Lara, creatures, what is held).
WORLD = ("BLOCK_", "MOVING_BLOCK", "DOOR_", "DRAWBRIDGE", "TRAP_", "HAMMER_", "SWITCH", "BRIDGE_", "KEYHOLE_", "PUZZLEHOLE_",
         "GEARS_", "MIDAS_HAND", "CENTAUR_STATUE", "SCION_HOLDER")


WATER_SIGHT = int(os.environ.get("WATER_SIGHT", "1"))


@functools.lru_cache(None)
def underwater(lvl):
    """The colour tables of the static meshes and items in water rooms and those up to WATER_SIGHT doorways away,
    which a camera under water sees tinted (saturn/render.cpp gCameraWater): the tint is a colour added, which
    palette numbers can't take, so these tables get their own colours too, right after the row numbers."""
    water = [bool(room.flags & 1) for room in lvl.rooms]
    for _ in range(WATER_SIGHT):
        water = [w or any(water[p[0]] for p in room.portals) for room, w in zip(lvl.rooms, water)]
    ids = {m["mesh_id"] for room, w in zip(lvl.rooms, water) if w for m in room.static_meshes}
    types = {i["type"] for i in lvl.items if water[i["room"]]}
    meshes, luts = trsat.meshes(lvl), set()
    drawn = [m["mesh"] for m in lvl.static_meshes if m["id"] in ids]
    for m in lvl.models:
        if m["type"] in types:
            drawn += range(m["start"], m["start"] + m["count"])
    for mesh in drawn:
        for t in itemtables.mesh_textures(meshes[mesh]):
            luts.update(itemtables.texture_tables(lvl.object_textures[t]))
    return luts


@functools.lru_cache(None)
def world_tables(lvl):
    """The colour tables in the level's object textures of the static meshes and WORLD alone."""
    if os.environ.get("HUE_OBJECTS") == "0":
        return set()
    names = {v: k for k, v in trsat.item_types().items()}
    return {lut for lut, who in USERS(lvl).items()
            if all(w == "static" or names.get(w, "").startswith(WORLD) for w in who)}


USERS, TABLES = itemtables.users, functools.lru_cache(None)(itemtables.tables)


def tables_off_rows(lvl, *a):
    """Those on the rows keep the PlayStation's own colours, not stored for the additive light. Both sets are found
    here, as the level is read: later its meshes are cut (static_trims) and no longer read back."""
    on = world_tables(lvl)
    underwater(lvl)
    return {lut: at for lut, at in TABLES(lvl, *a).items() if lut not in on}


itemtables.tables = tables_off_rows
material = facepack.Materials.add


def material_on_rows(self, key, w0, w1, w2, flags):
    if key[0] == "texture" and w1 & 0xFFFF in HUE_COLR:
        flags = facepack_MAT_HUE | (facepack_MAT_HUE_WET if w1 & 0xFFFF in WET_COLR else 0)
    return material(self, key, w0, w1, w2, flags)


facepack.Materials.add = material_on_rows
facepack_MAT_HUE, facepack_MAT_HUE_WET = 2, 4        # renderer/faces.h
HUE_COLR, WET_COLR = set(), set()


PLANE_FINE, PLANE_COARSE = 14, 6     # a level with a VDP2 plane: fewer rows, 22 palettes after them for the plane


def drop_unread_on_rows(self):
    if planepack.plan_for(self.lvl.name) and os.environ.get("PLANES") != "0":
        huerows.FINE_ROWS, huerows.COARSE_ROWS = PLANE_FINE, PLANE_COARSE
        rows = 1 + PLANE_FINE + PLANE_COARSE
        planepack.HUE = {"first": rows * 2, "palettes": 64 - rows * 2}
    luts = world_tables(self.lvl)
    at = lambda e: (e[1] << 3) - pack_level.VRAM_TEX_BASE - self.obj_off
    on = [i for i, e in enumerate(self.entries) if at(e) in luts]
    wet = sorted({at(self.entries[i]) for i in on} & underwater(self.lvl))
    lights, steps, moved = TABLES(self.lvl), itemtables.object_steps(), {}

    def pairs(rows):
        blob = b""
        for n, lut in enumerate(wet):
            words = struct.unpack_from(">16H", self.blob, self.obj_off + lut)
            blob += struct.pack(">16H", *[rows.word(c) for c in words])
            blob += struct.pack(">16H", *[itemtables.stored(c, lights[lut], steps) if lut in lights else c for c in words])
            moved[lut] = n * 2 * pack_level.TABLE_BYTES
        base = self.add_segment(blob)
        for lut in wet:
            moved[lut] += base

    self.hue = huerows.apply(self.lvl, self, pack_level.ROOM_TABLES, pack_level.TABLE_BYTES,
                             sorted(self.obj_off + lut for lut in luts), pairs)
    for lut in {at(self.entries[i]) for i in on} - set(wet):
        words = struct.unpack_from(">16H", self.blob, self.obj_off + lut)
        struct.pack_into(">16H", self.blob, self.obj_off + lut, *[self.hue.word(c) for c in words])
    both = [i for i in on if at(self.entries[i]) in moved]
    for i in both:
        to = moved[at(self.entries[i])]
        self.entries[i][1] = (pack_level.VRAM_TEX_BASE + to) >> 3
        pixels, colors, _, ends = self.sources[i]
        self.sources[i] = (pixels, colors, to, ends)
    drop_unread(self)
    HUE_COLR.update(self.entries[i][1] for i in on)
    WET_COLR.update(self.entries[i][1] for i in both)
    print(f"{self.lvl.name}: {len(HUE_COLR)} colour tables of objects among the walls on the coarse rows, "
          f"{len(WET_COLR)} of them with their own colours too")


def pack_on_rows(self):
    """A room texture's mean colour, a face without its texture, as its palette number."""
    out = bytearray(pack(self))
    for i in range(len(self.lvl.room_textures)):
        mean, = struct.unpack_from(">H", out, i * 16 + 8)
        struct.pack_into(">H", out, i * 16 + 8, self.hue.word(mean))
    return bytes(out)


# the block at the blob's end goes once the game has read it
vram_check = pack_level.vram_check
pack_level.vram_check = lambda name, blob, *rest: vram_check(name, blob - huerows.BLOCK_BYTES, *rest)

Table.drop_unread, Table.pack = drop_unread_on_rows, pack_on_rows
pack_level.main()
