"""pack_level.py with the level's room textures on hue rows (tools/huerows.py, the two ladders): a
trial, apart from pack_level.py so that the levels packed without it are the game's own.

    HUE_CURVE=ps1 python -I tools/pack_hue.py DATA LEVEL OUT.PKD PSXDATA      (as pack_level.py)
"""
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import facepack  # noqa: E402
import huerows  # noqa: E402
import itemtables  # noqa: E402
import pack_level  # noqa: E402
import trsat  # noqa: E402

Table = pack_level.TextureTable
drop_unread, pack = Table.drop_unread, Table.pack


# The objects that stand among the walls and are of their stone: they go on the coarse rows in place, no copies,
# but for a colour table something else is drawn with too (Lara, creatures, what is held).
WORLD = ("BLOCK_", "DOOR_", "TRAP_DOOR", "SWITCH", "BRIDGE", "KEY_HOLE", "PUZZLE_HOLE", "PUZZLE_DONE", "DROP_BLOCK", "COLUMN")


WATER_SIGHT = int(os.environ.get("WATER_SIGHT", "1"))


def underwater(lvl):
    """The colour tables of the static meshes and items in water rooms and those up to WATER_SIGHT doorways away,
    which a camera under water sees tinted (saturn/render.cpp gCameraWater): the tint is a colour added, which
    palette numbers can't take, so they stay RGB."""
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


def world_tables(lvl):
    """The colour tables in the level's object textures of the static meshes and WORLD alone."""
    if os.environ.get("HUE_OBJECTS") == "0":
        return set()
    names = {v: k for k, v in trsat.item_types().items()}
    wet = underwater(lvl)
    return {lut for lut, who in USERS(lvl).items()
            if lut not in wet and all(w == "static" or names.get(w, "").startswith(WORLD) for w in who)}


USERS, TABLES = itemtables.users, itemtables.tables
# their colours the PlayStation's own, not stored for the additive light
itemtables.tables = lambda lvl, *a: {lut: at for lut, at in TABLES(lvl, *a).items() if lut not in world_tables(lvl)}
material = facepack.Materials.add


def material_on_rows(self, key, w0, w1, w2, flags):
    if key[0] == "texture" and w1 & 0xFFFF in HUE_COLR:
        flags = facepack_MAT_HUE
    return material(self, key, w0, w1, w2, flags)


facepack.Materials.add = material_on_rows
facepack_MAT_HUE = 2        # renderer/faces.h
HUE_COLR = set()


def drop_unread_on_rows(self):
    self.hue = huerows.apply(self.lvl, self, pack_level.ROOM_TABLES, pack_level.TABLE_BYTES,
                             sorted(self.obj_off + lut for lut in world_tables(self.lvl)))
    luts = {self.obj_off + lut for lut in world_tables(self.lvl)}
    on = [i for i, e in enumerate(self.entries) if (e[1] << 3) - pack_level.VRAM_TEX_BASE in luts]
    for lut in {(self.entries[i][1] << 3) - pack_level.VRAM_TEX_BASE for i in on}:
        words = struct.unpack_from(">16H", self.blob, lut)
        struct.pack_into(">16H", self.blob, lut, *[self.hue.word(c) for c in words])
    drop_unread(self)
    HUE_COLR.update(self.entries[i][1] for i in on)
    print(f"{self.lvl.name}: {len(HUE_COLR)} colour tables of objects among the walls on the coarse rows")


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
