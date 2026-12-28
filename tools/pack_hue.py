"""pack_level.py with the level on hue rows (tools/huerows.py, the two ladders): the levels of the game's Multiply
Light choice (the Makefile's HUE_ROWS, build/data_hue). It changes pack_level.py's functions as it runs, so that the levels
packed without it owe it nothing.

    HUE_CURVE=ps1 python -I tools/pack_hue.py DATA LEVEL OUT.PKD PSXDATA      (as pack_level.py)
"""
import functools
import os
import struct
import sys

import numpy as np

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


ALL_OBJECTS = os.environ.get("HUE_OBJECTS", "all") == "all"
WATER_SIGHT = int(os.environ.get("WATER_SIGHT", "1"))


# Lara's meshes in the water, by joint: the thighs with their holsters, the shotgun on the back (openlara/lara.h)
SWIMMING = {"LARA": range(15), "LARA_SPEC": range(15), "LARA_PISTOLS": (1, 4), "LARA_MAGNUMS": (1, 4),
            "LARA_UZIS": (1, 4), "LARA_SHOTGUN": (7,)}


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
    if ALL_OBJECTS and any(water):      # Lara swims wherever there is water, her guns put away
        named = trsat.item_types()
        for name, joints in SWIMMING.items():
            if name == "LARA_SPEC" and lvl.name != "GYM":       # what she wears at home, elsewhere other things
                continue
            for m in lvl.models:
                if m["type"] == named.get(name):
                    drawn += [m["start"] + j for j in joints if j < m["count"]]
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
    if ALL_OBJECTS:     # Lara, creatures and items too: all but what only the inventory draws
        return {lut for lut, who in USERS(lvl).items() if not all(names.get(w, "").startswith("INV_") for w in who)}
    return {lut for lut, who in USERS(lvl).items()
            if all(w == "static" or names.get(w, "").startswith(WORLD) for w in who)}


USERS, TABLES = functools.lru_cache(None)(itemtables.users), functools.lru_cache(None)(itemtables.tables)


def tables_off_rows(lvl, *a):
    """Those on the rows keep the PlayStation's own colours, not stored for the additive light. Both sets are found
    here, as the level is read: later its meshes are cut (static_trims) and no longer read back."""
    on = world_tables(lvl)
    underwater(lvl)
    USERS(lvl)
    object_areas(lvl)
    return {lut: at for lut, at in TABLES(lvl, *a).items() if lut not in on}


itemtables.tables = tables_off_rows


# An item's own light stays the PlayStation's: saturn/item_lights/ is fitted to the steps the additive light takes off,
# and the rows multiply, as the PlayStation does (OPEN_ISSUES 490).
itemtables.apply = lambda lvl: None
pack_level.WET_TABLES = False     # huerows.apply's copy of the rooms' colours is water's alone
material = facepack.Materials.add


def material_on_rows(self, key, w0, w1, w2, flags):
    if ALL_OBJECTS and key[0] in ("colour", "mean"):    # no texture: its colour as its palette number
        own = w1 & 0x7FFF | 0x8000      # which it takes under water, as the textures do
        w1 = w1 & 0xFFFF0000 | HUE_OF[0].word(own)
        flags = facepack_MAT_HUE | facepack_MAT_HUE_WET | own - (w1 & 0xFFFF) << 16
    if key[0] == "texture" and w1 & 0xFFFF in CARD_COLR:
        apart = CARD_COLR[w1 & 0xFFFF]
        flags = facepack_MAT_HUE | (facepack_MAT_HUE_WET | apart << 16 if apart else 0)
    elif key[0] == "texture" and w1 & 0xFFFF in HUE_COLR:
        flags = facepack_MAT_HUE | (facepack_MAT_HUE_WET | 4 << 16 if w1 & 0xFFFF in WET_COLR else 0)
    return material(self, key, w0, w1, w2, flags)


facepack.Materials.add = material_on_rows
facepack_MAT_HUE, facepack_MAT_HUE_WET = 2, 4        # renderer/faces.h
HUE_COLR, WET_COLR, HUE_OF = set(), set(), []
CARD_COLR = {}      # a card's colour table: how far on its own colours are, in 8 bytes, or None


PLANE_FINE, PLANE_COARSE = [int(v) for v in os.environ.get("PLANE_ROWS", "14,6").split(",")]     # a level with a VDP2 plane: fewer rows, 22 palettes after them for the plane


# rows for walls, fine and coarse, and for objects, where Lara, creatures and items are on them too
ALL_ROWS = [int(v) for v in os.environ.get("ALL_ROWS", "18,6,7").split(",")]
ALL_PLANE_ROWS = [int(v) for v in os.environ.get("ALL_PLANE_ROWS", "12,5,6").split(",")]


@functools.lru_cache(None)
def object_areas(lvl):
    """[{object texture: the area drawn with it}] of Lara, of the creatures and of all else."""
    names = {v: k for k, v in trsat.item_types().items()}
    meshes, out = trsat.meshes(lvl), [{}, {}, {}]

    def add(mesh, kind):
        textured = [f for f in mesh.faces if f[0] not in (trsat.MESH_T_COLOR, trsat.MESH_R_COLOR)]
        for (_, corners, _), t in zip(textured, itemtables.mesh_textures(mesh)):
            p = np.array([mesh.vertices[k] for k in corners], float)
            p = p if len(p) == 4 else p[[0, 1, 2, 2]]
            area = np.linalg.norm(np.cross(p[1] - p[0], p[2] - p[0])) + np.linalg.norm(np.cross(p[2] - p[0], p[3] - p[0]))
            out[kind][t] = out[kind].get(t, 0) + area / 2
    for m in lvl.models:
        name = names.get(m["type"], "")
        kind = 0 if name in ("LARA", "LARA_BRAID") else 1 if name in trsat.CREATURES else 2
        for k in range(m["start"], m["start"] + m["count"]):
            if not name.startswith("INV_"):
                add(meshes[k], kind)
    for s in lvl.static_meshes:
        add(meshes[s["mesh"]], 2)
    return out


# sprites drawn as they are, or on the screen: they stay off the rows
BRIGHT = {"GLYPHS", "SPLASH", "BUBBLE", "BLOOD", "SMOKE", "RICOCHET", "EXPLOSION", "SPARKLES", "EXPLOSIVE", "FLAME",
          "LAVA_PARTICLE"}
SPRITE_HUE = 0x40           # their attribute: on the rows (renderer/facesother.s)
SPRITE_SHARE = 0.1


def lit_sprites(self):
    """The sprites the rooms' light falls on, pickups and plants, that share no colour table with others."""
    names, bright = {v: k for k, v in trsat.item_types().items()}, set()
    for kind, count, start in self.lvl.sprite_sequences:
        if names.get(kind, "") in BRIGHT:
            bright.update(range(start, start + count))
    sprites = self.lvl.sprite_textures
    theirs = {sprites[i]["clut"] for i in bright if i < len(sprites)}
    return [s for s in sprites if s["clut"] not in theirs]


def object_weights(self, luts):
    """{colour: weight} of the objects' colours by the area each covers, and Lara's alone: Lara, always in sight, half
    of it whatever else the level holds, creatures a quarter, the rest a quarter."""
    data, out, lara = self.lvl.object_tex_data, {}, {}
    for kind, share in zip(object_areas(self.lvl), LARA_SHARE):
        held = {}
        for t, area in kind.items():
            t = self.lvl.object_textures[t]
            pixels, n = t["tile"] * 8, t["w"] * t["h"] // 2
            lut = ((t["clut"] + t["tile"]) & 0xFFFF) * 8
            if lut not in luts or not n or pixels + n > len(data):
                continue
            b = np.frombuffer(bytes(data[pixels:pixels + n]), np.uint8)
            counts = np.bincount(np.concatenate([b >> 4, b & 15]), minlength=16) / (2 * n)
            for c, k in zip(struct.unpack_from(">16H", self.blob, self.obj_off + lut), counts):
                if k:
                    held[c & 0x7FFF] = held.get(c & 0x7FFF, 0) + area * k
        whole = sum(held.values())
        for c, k in held.items():
            out[c] = out.get(c, 0) + share * k / whole
        lara = lara or held
    sprites, data = lit_sprites(self), self.lvl.sprite_tex_data
    for s in sprites:
        b = np.frombuffer(bytes(data[s["tile"] * 8:s["tile"] * 8 + s["w"] * s["h"] // 2]), np.uint8)
        counts = np.bincount(np.concatenate([b >> 4, b & 15]), minlength=16)
        counts[0] = 0           # see-through
        for c, k in zip(struct.unpack_from(">16H", self.blob, self.spr_off + s["clut"] * 8), counts):
            if k:
                out[c & 0x7FFF] = out.get(c & 0x7FFF, 0) + SPRITE_SHARE * k / counts.sum() / len(sprites)
    return out, lara


LARA_SHARE = [float(v) for v in os.environ.get("LARA_SHARE", ".5,.25,.25").split(",")]


def merged(tables, used):
    """[(16 words, [names])]: tables that agree on every colour both read as one, the colours none reads 0."""
    out = []
    for name in sorted(tables, key=lambda n: (-len(used[n]), n)):
        mine = {k: tables[name][k] for k in used[name]}
        for held, members in out:
            if all(held.get(k, w) == w for k, w in mine.items()):
                held.update(mine)
                members.append(name)
                break
        else:
            out.append((mine, [name]))
    return [([held.get(k, 0) for k in range(16)], members) for held, members in out]


MADE, custom = {}, Table.custom
CARDS_DRY = {"LEVEL7B"}     # no VDP1 memory for its far cards' own colours: they go without the water's tint


def custom_noted(self, *a):
    MADE.setdefault(id(self), []).append(custom(self, *a))
    return MADE[id(self)][-1]


def drop_unread_on_rows(self):
    if ALL_OBJECTS:
        huerows.FINE_ROWS, huerows.COARSE_ROWS, huerows.OBJECT_ROWS = ALL_ROWS
    if planepack.plan_for(self.lvl.name) and os.environ.get("PLANES") != "0":
        huerows.FINE_ROWS, huerows.COARSE_ROWS = PLANE_FINE, PLANE_COARSE
        if ALL_OBJECTS:
            huerows.FINE_ROWS, huerows.COARSE_ROWS, huerows.OBJECT_ROWS = ALL_PLANE_ROWS
        rows = 1 + huerows.FINE_ROWS + huerows.COARSE_ROWS + huerows.OBJECT_ROWS
        planepack.HUE = {"first": rows * 2, "palettes": 64 - rows * 2}
    luts = world_tables(self.lvl)
    at = lambda e: (e[1] << 3) - pack_level.VRAM_TEX_BASE - self.obj_off
    on = [i for i, e in enumerate(self.entries) if at(e) in luts]
    wet = sorted({at(self.entries[i]) for i in on} & underwater(self.lvl))
    lights, steps, moved = TABLES(self.lvl), itemtables.object_steps(), {}
    used = {}                   # colour table -> the colours its textures read; the first and last, special, always
    for i in on:
        pixels = self.sources[i][0]
        read = range(16) if pixels is None else {v for b in set(bytes(pixels)) for v in (b >> 4, b & 15)}
        used.setdefault(at(self.entries[i]), {0, 15}).update(read)

    # the tables of the pictures the packer makes (tools/diet.py's cards), each with its texels
    table_of = lambda i: (self.entries[i][1] << 3) - pack_level.VRAM_TEX_BASE
    cards, moved_made = MADE.get(id(self), []) if ALL_OBJECTS else [], {}
    made = sorted({table_of(i) for i in cards})

    def pairs(rows):
        own = {}
        for lut in wet:
            words = struct.unpack_from(">16H", self.blob, self.obj_off + lut)
            own[lut] = ([rows.word(c) for c in words],
                        [itemtables.stored(c, lights[lut], steps) if lut in lights else c for c in words])
        blob = b""
        for held, members in merged({lut: rows for lut, (rows, _) in own.items()}, used):
            blob_at = len(blob)
            colours = [next((own[lut][1][k] for lut in members if k in used[lut]), 0) for k in range(16)]
            blob += struct.pack(">32H", *held, *colours)
            for lut in members:
                moved[lut] = blob_at
        own = {}
        for table in made:          # their row tables stay with the texels, their colours once each
            words = bytes(self.blob[table:table + 32])
            if self.lvl.name not in CARDS_DRY and any(room.flags & 1 for room in self.lvl.rooms):
                if words not in own:
                    own[words] = len(blob)
                    blob += words
                moved_made[table] = own[words]
            struct.pack_into(">16H", self.blob, table, *[rows.word(c) for c in struct.unpack(">16H", words)])
        base = self.add_segment(blob)
        for lut in wet:
            moved[lut] += base
        for table in moved_made:
            moved_made[table] += base

    weights = object_weights(self, luts) if ALL_OBJECTS else None
    self.hue, theirs = huerows.apply(self.lvl, self, pack_level.ROOM_TABLES, pack_level.TABLE_BYTES,
                             () if ALL_OBJECTS else sorted(self.obj_off + lut for lut in luts), pairs,
                                     weights[0] if weights else None, pack_level.wet)
    if weights and weights[1]:
        if os.environ.get("HUE_LOOK"):
            for c, k in sorted(weights[1].items(), key=lambda v: -v[1])[:12]:
                w = theirs.word(c)
                got = theirs.exact[theirs.places.index((w & 1023) >> 5), w & 31] * 8
                print("  Lara 255 off on", [(c >> s & 31) * 8 for s in (0, 5, 10)], "->", got.round().astype(int).tolist(), round(k))
        print(f"{self.lvl.name}: Lara: a colour {huerows.colours_off(theirs, weights[1]):.1f} of 255 off on average")
    HUE_OF.append(theirs)
    if ALL_OBJECTS:
        sprites = lit_sprites(self)
        for at_clut in {self.spr_off + s["clut"] * 8 for s in sprites}:
            words = struct.unpack_from(">16H", self.blob, at_clut)
            struct.pack_into(">16H", self.blob, at_clut, *[theirs.word(c) for c in words])
        for s in sprites:
            s["attr"] = SPRITE_HUE
        print(f"{self.lvl.name}: {len(sprites)} of {len(self.lvl.sprite_textures)} sprites on the coarse rows")
    dry = {}
    for lut in sorted({at(self.entries[i]) for i in on} - set(wet)):
        dry[lut] = [theirs.word(c) for c in struct.unpack_from(">16H", self.blob, self.obj_off + lut)]
    for held, members in merged(dry, used):
        for lut in members:         # equal tables are stored once (drop_unread)
            struct.pack_into(">16H", self.blob, self.obj_off + lut, *held)
    # the inventory's textures go after all of it but the block, which goes once read
    after = len(self.blob) - huerows.BLOCK_BYTES
    for i in {i for key, i in self.index.items() if key[0] == "item"}:
        e = self.entries[i]
        e[:2] = [v + (after - self.cache_off >> 3) if v else v for v in e[:2]]
        pixels, colors, lut, ends = self.sources[i]
        self.sources[i] = pixels, colors, lut if lut is None else lut + after - self.cache_off, ends
    self.cache_off = after
    both = [i for i in on if at(self.entries[i]) in moved]
    for i in both:
        to = moved[at(self.entries[i])]
        self.entries[i][1] = (pack_level.VRAM_TEX_BASE + to) >> 3
        pixels, colors, _, ends = self.sources[i]
        self.sources[i] = (pixels, colors, to, ends)
    apart = {i: (moved_made[table_of(i)] - table_of(i)) >> 3 for i in cards if moved_made}
    drop_unread(self)           # moves what follows the objects' textures as one, the cards and their colours
    CARD_COLR.update({self.entries[i][1]: apart.get(i) for i in cards})
    HUE_COLR.update(self.entries[i][1] for i in on)
    WET_COLR.update(self.entries[i][1] for i in both)
    print(f"{self.lvl.name}: {len(HUE_COLR)} colour tables of objects among the walls on the coarse rows, "
          f"{len(WET_COLR)} of them with their own colours too")


ROOM_OVER = 0.12            # of a texture's texels, how many may be cut at full


def room_up(self, i, table):
    """0 .. 3: the most fours of entries room texture i's colours go up with no more than ROOM_OVER of its texels past
    where a row's colours are cut at full."""
    pixels = self.sources[i][0]
    if pixels is None:
        return 0
    b = np.frombuffer(bytes(pixels), np.uint8)
    counts = np.bincount(np.concatenate([b >> 4, b & 15]), minlength=16)
    entries = np.array(struct.unpack_from(">16H", self.blob, table)) & 31
    return max(n for n in range(4) if not n or counts[entries + 4 * n > self.hue.high].sum() <= ROOM_OVER * counts.sum())


def pack_on_rows(self):
    """A room texture's mean colour, a face without its texture, as its palette number; in its colour table's address
    how far its colours may go up their rows (renderer/faces.h HUE_ROOM)."""
    out = bytearray(pack(self))
    for i in range(len(self.lvl.room_textures)):
        mean, = struct.unpack_from(">H", out, i * 16 + 8)
        struct.pack_into(">H", out, i * 16 + 8, self.hue.word(mean))
        colr, = struct.unpack_from(">H", out, i * 16 + 2)
        if colr & 3:
            raise ValueError(f"room texture {i}: its colour table at {colr:04x} isn't on 32 bytes")
        struct.pack_into(">H", out, i * 16 + 2, colr | room_up(self, i, (colr << 3) - pack_level.VRAM_TEX_BASE))
    return bytes(out)


# the block at the blob's end goes once the game has read it
vram_check = pack_level.vram_check
pack_level.vram_check = lambda name, blob, *rest: vram_check(name, blob - huerows.BLOCK_BYTES, *rest)

Table.custom, Table.drop_unread, Table.pack = custom_noted, drop_unread_on_rows, pack_on_rows
pack_level.main()
