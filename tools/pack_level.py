"""Pack a Tomb Raider (Saturn) level into the PKD layout the OpenLara fixed
core reads in place (openlara/fmt/pkd.h, structs in openlara/common.h with
__SATURN__ defined). Big-endian, section offsets relative to the file start.

The table layouts follow OpenLara's 32X packer (src/platform/gba/packer/
out_32X.h), which targets the same big-endian SH-2 core, with Saturn face
and texture layouts. Input is the original Saturn level files (tools/trsat.py).

Texture entries hold VDP1 command fields addressing the texture blob, which
the game loads into VDP1 VRAM at VRAM_TEX_BASE (saturn/vram.h), plus an
average colour for untextured drawing.

Room textures are drawn from the full-resolution set (ROOMTSUB), which goes
to a separate file the game keeps in work RAM and streams into VDP1 VRAM as
faces use it (saturn/detail.h): per texture, the whole texture. The original
stores it as four quadrants, for faces split near the camera, and draws the
rest with a quarter-resolution set (ROOMTQTR), which the blob leaves out but
for its colour tables. The game rearranges a texture into quadrants for the
faces it splits. Two mip levels follow the set, for faces drawn small.

A room texture's three colour tables (full res, half, quarter) lie side by
side in the blob, so a face drawn with a mip level takes its texture's
table + 4 or + 8 (in VDP1's 8-byte units). They are one table three times,
the mip levels dithered into it, unless CRUNCH_LAB=1 in the environment
(make's CRUNCH_LAB): then room textures are drawn as tools/texart.py's art
has them (as the crunch lab measured): each full-res texture's
texel-to-texel grain cut and its 2-6 texel detail lifted, in a colour table
fitted to it; each mip level reduced in a colour table of its own.

Sound effects are the PlayStation's samples, its SPU ADPCM as it keeps them,
which the sound CPU decodes; the original's (16-bit PCM) where the
PlayStation level has none (tools/sfx.py). They go to a separate file the
game loads into sound RAM; the PKD holds the sound map, the sound infos and
each sample's offset in that file with its format, rate and length
(saturn/sound.h).

The retail Saturn files lost sound data the PlayStation's keep, and the
level takes it from the PlayStation's (ps1_sounds): the sound sources
(every one a copy of the first in Lost Valley, Natla's Mines, Atlantis and
the Great Pyramid), animation sounds (the boulders' rumble, the doors',
the falling floors' and others), and the sounds those need that the Saturn
level leaves out of its sound map.

Inventory item textures go to another file, which the game puts in the VRAM
after the blob (where full-res room textures are cached during play) while
the inventory is open.

A level holds each mesh once: its record, the diet's where it has one
(tools/diet.py), in the renderer's store (<out>.MSH). The PKD keeps the
original's collision sphere, all the game's code reads of a mesh. The blob
holds of the level's object textures what those records' faces read
(TextureTable.drop_unread).

usage: python tools/pack_level.py <DATA dir> <LEVEL> <out.PKD> [<PSXDATA dir>]
       (also writes <out>.TEX, the texture blob loaded at VRAM_TEX_BASE,
       <out>.SUB, the full-resolution room textures, their mip levels and their shades' tables, <out>.SFX, the sound
       samples, <out>.ITX, the inventory item textures, and <out>.MSH, the
       meshes as the renderer reads them: tools/meshstore.py)

For testing, LARA_START=<room> in the environment starts Lara in that room,
on the walkable floor nearest its centre; LARA_START=<room>:<x>:<z> on that
sector; LARA_START=<room>:<x>:<z>:<degrees> also turns her to that heading,
to the nearest quarter turn (items keep only that); LARA_START=<room>@<x>:<y>:<z>
puts her at that world position exactly (make's START_YAW turns her exactly).
START_TRIGGER=<item>,<item>... puts a trigger under Lara's start that
activates those items, as the level's own triggers do (enemies awake around
her from the start), in place of her sector's own trigger. An entry
flip<N> in it turns flip map N on there once the save game has all of map
N's bits (a poke of gSaveGame.flipmaps[N] to 31 flips the rooms).

Three switches in the environment choose the level's look, each on its own:
  CRUNCH_LAB=1    the room textures with the crunch lab's rework (above); off unless 1
  PS1_PALETTE=1   the PlayStation's colours: its pictures and colour tables for the rooms, its
                  colours for objects, sprites, inventory items and coloured faces (tools/ps1art.py)
  PS1_LIGHTING=1  the PlayStation's light: the rooms' vertex light its own, to the nearest of the
                  Saturn's 32 levels, and every colour held as light BASE_LIGHT of 128 leaves it,
                  for the game's light table that adds nothing at that light (saturn/render.cpp
                  shadeLevel, PS1_BASE); the floor planes' palettes follow that table
                  (tools/planepack.py gouraud_add)
The game's second set of levels (saturn/os.cpp, its Lighting choice) is packed with the last two on.
OBJECT_ART=1 draws the meshes' textures (Lara, enemies, bridges, statics)
with the room textures' grain rework too, each in place in its own colour
table (TextureTable.object_art); they have no mip levels.
"""
import bisect
import collections
import copy
import math
import os
import re
import struct
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import crystalart  # noqa: E402
import diet  # noqa: E402
import facepack  # noqa: E402
import faceorder  # noqa: E402
import ringorder  # noqa: E402
import itemtables  # noqa: E402
import lightfix  # noqa: E402
import sfx  # noqa: E402
import texart  # noqa: E402
import trpsx  # noqa: E402
import meshstore  # noqa: E402
import planepack  # noqa: E402
import ps1art  # noqa: E402
import trsat  # noqa: E402
import viewfaces  # noqa: E402
import waterline  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

FACE_TYPE_F, FACE_TYPE_FT, FACE_TYPE_FTA = 1, 2, 3
FACE_TYPE_SHIFT = 14
FACE_UNDER_KEPT = 1 << 23       # a wall under a floor, sorted farther (renderer/faces.cpp)
FACE_LID = 1 << 20              # ... such a one that is the lid over a hall open to the sky (sky_lid)
TEX_ATTR_AKILL = 1
TEX_ATTR_SPARSE = 2     # see-through and at least this much of it empty: dropped when large (faces.cpp)
TEX_ATTR_UNLIT = facepack.TEX_ATTR_UNLIT    # drawn as its texels are, no light (the crystal's faces)
TEX_ATTR_NO_FAST = facepack.TEX_ATTR_NO_FAST
TEX_ATTR_HALF = facepack.TEX_ATTR_HALF
SPARSE_EMPTY = 0.8
MASK_RING = 1           # sectors round a dip whose plane tiles are masks too
FACE_TEXTURE_MAX = 0x3FFF
DETAIL_UNIT = 256   # Texture.reserved: full-res offset / DETAIL_UNIT + 1
ROOM_TABLES = 3     # a room texture's colour tables: full res, half, quarter (saturn/detail.h)
TABLE_BYTES = 32
ROOM_INFO_SIZE = 68 # common.h RoomInfo
VERTEX_SIZE = 8     # render.h Vertex

NODE_FLAG_ROTX, NODE_FLAG_ROTY, NODE_FLAG_ROTZ = 1 << 2, 1 << 3, 1 << 4
NODE_FLAG_ROTS = NODE_FLAG_ROTX | NODE_FLAG_ROTY | NODE_FLAG_ROTZ
NODE_FLAG_STILL = 1 << 5    # renderer/pose.s: a joint the diet holds still


ITEM = trsat.item_types()
LARA_SPEC_LEVELS = {"GYM", "LEVEL6", "LEVEL3A"}    # the levels that draw Lara's special model (Packer.undrawn_meshes)


def vram_tex_base():
    src = open(os.path.join(ROOT, "saturn", "vram.h")).read()
    return int(re.search(r"#define VRAM_TEX_BASE\s+(0x[0-9A-Fa-f]+)", src).group(1), 16)


VRAM_TEX_BASE = vram_tex_base()


def header_number(path, name):
    """A #define's number from one of the game's headers (its comment left off)."""
    src = open(os.path.join(ROOT, path)).read()
    return int(eval(re.search(rf"#define\s+{name}\s+(.*)", src).group(1).split("//")[0], {}, {}))


def vram_check(name, blob, sub, items):
    """The level's blob must leave VDP1 VRAM what the renderer takes at level load (saturn/detail.cpp
    detailInit, saturn/render.cpp renderLevelInit): the far pools where the level has mip levels, the
    full-res pool's floor, the shimmers' slot and the two caches of shaded copies, which the fog's and the
    dark's deepest steps draw on (issue 435). The game leaves out what doesn't fit without a word, so the
    pack stops here instead. The inventory's item textures must fit under the floor."""
    slot = header_number("renderer/types.h", "DETAIL_SLOT_SIZE")
    floor = header_number("saturn/detail.h", "DETAIL_MIN_FULL_SLOTS")
    mips = header_number("renderer/types.h", "DETAIL_MIP_SLOTS") * (slot // 4 + slot // 16)
    shimmers = header_number("renderer/faces.h", "SHIMMER_VRAM_BYTES")
    copies = 2 * 256 * header_number("renderer/types.h", "SHADE_TABLE_SIZE")
    full = sub // 21 * 16
    has_mips = full % DETAIL_UNIT == 0 and full // 16 * 21 == sub
    have = (0x80000 - ((VRAM_TEX_BASE + blob + 31) & ~31)) // slot
    want = [("the far pools", mips // slot if has_mips else 0), ("the full-res floor", floor),
            ("the shimmers", -(-shimmers // slot)), ("the shaded copies", copies // slot)]
    if have < sum(n for _, n in want):
        sys.exit(f"{name}: {blob} bytes of textures leave {have} slots of {slot} bytes of VDP1 VRAM, "
                 f"{sum(n for _, n in want)} needed (" + ", ".join(f"{w} {n}" for w, n in want) + ")")
    if -(-items // slot) > floor:
        sys.exit(f"{name}: the inventory's item textures take {-(-items // slot)} slots, past the floor of {floor}")
    return have - sum(n for _, n in want)

# VDP1 CMDCTRL direction bits, kept in texture attributes
TEX_ATTR_FLIP_H = 0x10
TEX_ATTR_DARK_ROCK = 0x800    # a room texture's colours held at the PlayStation's own, its shades fitted (saturn/render.cpp)
TEX_ATTR_FLIP_V = 0x20

# Turned object textures (render.cpp turnObjectQuads before step 8): a mesh
# quad drawn across a texture twice as tall as it is wide takes many short
# lines. Such a texture gets a transposed copy in the blob, as long as the
# copies fit TURNED_COPIES_MAX and the room texture cache keeps
# TURNED_KEEP_SLOTS of full-res slots (detail.h DETAIL_MIN_FULL_SLOTS, and
# the shaded tables' 16 KB), and an entry drawing it flipped horizontally;
# a quad with its corners taken round by one (D A B C) through it shows the
# same texels at its corners, its lines along its long side.
TURNED_COPIES_MAX = 32 * 1024
TURNED_KEEP_SLOTS = 40 + 8
DETAIL_SLOT_SIZE = 2048
DETAIL_MIP_BYTES = 64 * (DETAIL_SLOT_SIZE // 4 + DETAIL_SLOT_SIZE // 16)

# Joints rotated by enemy AI (head tracking), from OpenLara's TR1_PC::fixHeadMask.
HEAD_JOINTS = {
    "WOLF": [(2, NODE_FLAG_ROTY)], "BEAR": [(13, NODE_FLAG_ROTY)],
    "CROCODILE_LAND": [(7, NODE_FLAG_ROTY)], "CROCODILE_WATER": [(7, NODE_FLAG_ROTY)],
    "LION_MALE": [(19, NODE_FLAG_ROTY)], "LION_FEMALE": [(19, NODE_FLAG_ROTY)],
    "PUMA": [(19, NODE_FLAG_ROTY)], "GORILLA": [(13, NODE_FLAG_ROTY)],
    "RAT_LAND": [(1, NODE_FLAG_ROTY)], "RAT_WATER": [(1, NODE_FLAG_ROTY)],
    "REX": [(10, NODE_FLAG_ROTY), (11, NODE_FLAG_ROTY)], "RAPTOR": [(21, NODE_FLAG_ROTY)],
    "MUTANT_1": [(0, NODE_FLAG_ROTY), (2, NODE_FLAG_ROTY)],     # the other two mutants drawn by its model (level.h)
    "CENTAUR": [(10, NODE_FLAG_ROTX | NODE_FLAG_ROTY)], "MUMMY": [(2, NODE_FLAG_ROTY)],
    "LARSON": [(6, NODE_FLAG_ROTY)], "PIERRE": [(6, NODE_FLAG_ROTY)],
    "SKATER": [(0, NODE_FLAG_ROTY)], "COWBOY": [(0, NODE_FLAG_ROTY)], "MR_T": [(0, NODE_FLAG_ROTY)],
    "NATLA": [(2, NODE_FLAG_ROTX | NODE_FLAG_ROTZ)], "ADAM": [(1, NODE_FLAG_ROTY)],
}


class Out:
    def __init__(self):
        self.b = bytearray()

    def pos(self):
        return len(self.b)

    def align4(self):
        while len(self.b) & 3:
            self.b.append(0)
        return len(self.b)

    def pack(self, fmt, *values):
        self.b += struct.pack(">" + fmt, *values)

    def raw(self, data):
        self.b += data


def s16(v):
    return v - 0x10000 if v >= 0x8000 else v


def quadrant(angle):
    """TR yaw (int16) to the packer's 2-bit quadrant, (angle / 0x4000 + 2) as in C."""
    return int(s16(angle & 0xFFFF) / 0x4000) + 2


def static_reaches_out(room, m, vbox):
    """The rooms static placement m's visible box, turned as draws.s .Lstatic turns it, reaches into through its
    room's portals: what of it lies past its room's window on the frame may be seen through theirs, so while one of
    them is in view its draw isn't cut to that window (draws.cpp draws, frame.cpp frameWindow)."""
    x0, x1, y0, y1, z0, z1 = vbox
    bx, bz = {2: ((x0, x1), (z0, z1)), 3: ((z0, z1), (-x1, -x0)), 1: ((-z1, -z0), (x0, x1)),
              0: ((-x1, -x0), (-z1, -z0))}[quadrant(m["rotation"])]
    lo = (m["x"] - room.x + bx[0], m["y"] + y0, m["z"] - room.z + bz[0])
    hi = (m["x"] - room.x + bx[1], m["y"] + y1, m["z"] - room.z + bz[1])
    rooms = []
    for adjoining, normal, verts in room.portals:
        axis = [abs(c) for c in normal].index(1)
        plane = verts[0][axis]
        past = lo[axis] < plane if normal[axis] > 0 else hi[axis] > plane
        if past and all(min(v[a] for v in verts) < hi[a] and max(v[a] for v in verts) > lo[a]
                        for a in range(3) if a != axis):
            rooms.append(adjoining)
    return rooms


# How far a door reaches past a portal's plane to be listed for the room beyond: a shut one fills its frame, as deep
# as it is thick.
DOOR_PAST = 128


def doors_reach_out(lvl):
    """The doors and trap doors that swing out of their room, as (item, the room beyond) in order: an item is drawn
    with its own room, so one of these goes from the picture with it while its leaf still stands in the next room's
    (saturn/render.cpp renderWalkDoors draws it with that one). By the boxes of its model's keyframes, open, shut and
    on the way, against its room's portals."""
    kinds = {ITEM[f"DOOR_{i}"] for i in range(1, 9)} | {ITEM["TRAP_DOOR_1"], ITEM["TRAP_DOOR_2"]}
    models = {m["type"]: m["anim"] for m in lvl.models if m["type"] in kinds and m["anim"] != 0xFFFF}
    counts = {m["type"]: m["count"] for m in lvl.models}
    starts = sorted({m["anim"] for m in lvl.models if m["anim"] != 0xFFFF}) + [len(lvl.anims)]
    out = []
    for index, item in enumerate(lvl.items):
        first = models.get(item["type"])
        if first is None:
            continue
        room, turn, found = lvl.rooms[item["room"]], quadrant(item["rotation"]) & 3, set()
        for a in lvl.anims[first:next(s for s in starts if s > first)]:
            at = a["frame_offset"] // 2
            size = 10 + 2 * lvl.frames[at + 9]
            for k in range((a["frame_end"] - a["frame_begin"]) // max(1, a["frame_rate"]) + 1):
                x0, x1, y0, y1, z0, z1 = [s16(v) for v in lvl.frames[at + k * size:at + k * size + 6]]
                bx, bz = {2: ((x0, x1), (z0, z1)), 3: ((z0, z1), (-x1, -x0)), 1: ((-z1, -z0), (x0, x1)),
                          0: ((-x1, -x0), (-z1, -z0))}[turn]
                lo = item["x"] - room.x + bx[0], item["y"] + y0, item["z"] - room.z + bz[0]
                hi = item["x"] - room.x + bx[1], item["y"] + y1, item["z"] - room.z + bz[1]
                for beyond, normal, verts in room.portals:
                    axis = [abs(c) for c in normal].index(1)
                    plane = verts[0][axis]
                    past = plane - lo[axis] if normal[axis] > 0 else hi[axis] - plane
                    if past > DOOR_PAST and all(min(v[b] for v in verts) < hi[b] and max(v[b] for v in verts) > lo[b]
                                                for b in range(3) if b != axis):
                        found.add(beyond)
        if found and counts[item["type"]] != 1:
            sys.exit(f"{lvl.name}: door item {index} has {counts[item['type']]} nodes: roomsItemSeen would hide it")
        out += [(index, beyond) for beyond in sorted(found)]
    return out


def room_quad_facing(packed, quad):
    """Which axis-square plane a room quad lies in, as rooms.cpp roomFaces
    groups them: (2 * axis + 1 when its normal points down the axis, the
    plane's packed coordinate), or None for any other quad. The normal is
    (v1 - v0) x (v2 - v0), the corners faces.s BACKFACE tests."""
    p = [packed[i] for i in quad[:4]]
    e1 = [p[1][a] - p[0][a] for a in range(3)]
    e2 = [p[2][a] - p[0][a] for a in range(3)]
    n = (e1[1] * e2[2] - e1[2] * e2[1], e1[2] * e2[0] - e1[0] * e2[2], e1[0] * e2[1] - e1[1] * e2[0])
    for axis in range(3):
        square = all(n[a] == 0 for a in range(3) if a != axis)
        if n[axis] and square and all(q[axis] == p[0][axis] for q in p):
            return 2 * axis + (n[axis] < 0), p[0][axis]
    return None


UNDER_GAP = 512    # a wall's top at most so far under the floor over it


def under_floors(lvl, room):
    """The room's walls that lie under a floor of a room beside it (through one of its ways out), facing into the
    space under it: their corners. Wherever such a floor shows, the wall is behind it, but their middles' distances
    tie with the camera near the wall's plane, and its pitch decides (the Obelisk's ledges, in a jump)."""
    floors = getattr(lvl, "floor_squares", None)
    if floors is None:
        floors = lvl.floor_squares = {}
        for r in lvl.rooms:
            local = [v[:3] for v in r.vertices]
            for q in r.quads:
                f = room_quad_facing(local, q)
                if f is None or f[0] != 2:      # seen from above
                    continue
                xs, zs = [local[i][0] + r.x for i in q[:4]], [local[i][2] + r.z for i in q[:4]]
                for x in range(min(xs) >> 10, (max(xs) + 1023) >> 10):
                    for z in range(min(zs) >> 10, (max(zs) + 1023) >> 10):
                        floors.setdefault((x, z), []).append((f[1], r.index))
    beside = {p[0] for p in room.portals} | {r.index for r in lvl.rooms if any(p[0] == room.index for p in r.portals)}
    local, out = [v[:3] for v in room.vertices], set()
    for q in room.quads:
        f = room_quad_facing(local, q)
        if f is None or f[0] in (2, 3):
            continue
        p = [local[i] for i in q[:4]]
        middle = [sum(c[a] for c in p) // 4 for a in range(3)]
        middle[f[0] >> 1] += -512 if f[0] & 1 == 0 else 512
        top = min(c[1] for c in p)
        square = (middle[0] + room.x) >> 10, (middle[2] + room.z) >> 10
        if any(r in beside and 0 <= top - y <= UNDER_GAP for y, r in floors.get(square, ())):
            out.add(tuple(q[:4]))
    return out


EGGS = 163, 181         # the mutants' eggs' items, the small and the big
EGG_MIDDLE = 400        # one's middle, over its place
EGG_REACH = 1100        # as far as its arms go from there, about


BLADE = 36              # TRAP_SWING_BLADE: its blade's middle over its place and before it, in its own space
BLADE_MIDDLE = (-900, -472)
BLADE_IN = 100          # it may swing this deep in the wall it's hung on (the Great Pyramid's gate) and is seen all the same


def hanging_walls(lvl, room):
    """The room's walls an egg or a swinging blade hangs before, on the side they show: their corners. Such a wall never
    hides it, but a tall one comes towards a camera that looks down or up at it, and its middle is nearer than the egg
    (Atlantis's lava hall)."""
    hung = [((i["x"], i["y"] - EGG_MIDDLE, i["z"]), 0, None) for i in lvl.items if i["type"] in EGGS]
    for i in lvl.items:
        if i["type"] == BLADE:
            turn = i["rotation"] * math.pi / 32768
            up, before = BLADE_MIDDLE
            hung.append(((i["x"] + before * math.sin(turn), i["y"] + up, i["z"] + before * math.cos(turn)), BLADE_IN,
                         (math.sin(turn), math.cos(turn))))     # it swings across this: only a wall along its swing is behind it
    out = set()
    for q in room.quads if hung else ():
        p = [(room.vertices[i][0] + room.x, room.vertices[i][1], room.vertices[i][2] + room.z) for i in q[:4]]
        e1, e2 = [[p[k][a] - p[0][a] for a in range(3)] for k in (1, 2)]
        n = (e1[1] * e2[2] - e1[2] * e2[1], e1[2] * e2[0] - e1[0] * e2[2], e1[0] * e2[1] - e1[1] * e2[0])
        size = sum(c * c for c in n) ** 0.5
        if not size or abs(n[1]) > size / 2:
            continue
        for at, inside, across in hung:
            if across and abs(n[0] * across[0] + n[2] * across[1]) < size * 0.9:
                continue
            before = -sum(n[a] * (at[a] - p[0][a]) for a in range(3)) / size      # its normal points away from who sees it
            if -inside < before < EGG_REACH and all(min(c[a] for c in p) - EGG_REACH < at[a] < max(c[a] for c in p) + EGG_REACH for a in range(3)):
                out.add(tuple(q[:4]))
    return out


def sort_room_quads(packed, quads, apart=()):
    """The quads facing +x, -x, +y, -y, +z and -z, each run sorted by its
    plane's coordinate, then the rest, those of apart too; with the six runs' lengths."""
    runs = [[] for _ in range(6)]
    rest = []
    for q in quads:
        f = room_quad_facing(packed, q)
        if f is None or tuple(q[:4]) in apart:
            rest.append(q)
        else:
            runs[f[0]].append((f[1], q))
    ordered = []
    for run in runs:
        ordered += [q for _, q in sorted(run, key=lambda e: e[0])]
    return ordered + rest, [len(run) for run in runs]


def shade_from_color16(c):
    """Saturn room vertex colour 0x8000 | (k,k,k) (VDP1 gouraud, 16 = neutral)
    to OpenLara's 0 (lit) .. 31 (dark) shade."""
    return 31 - (c & 31)


def texture_average(pixels, colors, transparent, end_codes=False):
    """Average RGB555 colour of 4-bit pixels drawn with 16 colours, leaving out
    colour 0 when it is transparent and colour 15 when it is VDP1's end code
    (the triangle variants of object textures fill their unused half with it).
    Grey without pixels."""
    if pixels is None:
        return 0x8000 | (16 << 10) | (16 << 5) | 16
    nibbles = np.frombuffer(bytes(pixels), np.uint8)
    counts = (np.bincount(nibbles >> 4, minlength=16) + np.bincount(nibbles & 15, minlength=16)).tolist()
    if transparent:
        counts[0] = 0
    if end_codes:
        counts[15] = 0
    n = sum(counts)
    if n == 0:
        return 0x8000
    r, g, b = (sum(k * ((c >> s) & 31) for k, c in zip(counts, colors)) for s in (0, 5, 10))
    return 0x8000 | ((b // n) << 10) | ((g // n) << 5) | (r // n)


WATER_KINDS = 5        # specks, dashes, blobs, chunks, swirls
WATER_KEEP = (0, 3, 0, 4, 0)    # the commonest of each the shimmers use (faces.cpp shimmersBag: kind >> 1)


def water_kind(w, h, cells):
    """Which of the art's kinds a piece is, by its size."""
    if cells <= 2:
        return 0
    if h == 1:
        return 1
    if h <= 3 and 4 <= w <= 9 and cells >= 5:
        return 3
    return 2 if h <= 3 and w < 7 else 4


def water_art(lvl, sparse, sub):
    """The shimmers' art: the patches of connected pixels in the water texture's frames, each as it is in
    the texture, the commonest of each kind, with how often it comes and the texture's colour. colour H,
    pieces B, 0 B, then each piece w B, h B, kind B, count B, a big-endian H a row, top bit leftmost."""
    pieces = {}
    colours = {}
    for i in sorted(sparse):
        t = lvl.room_textures[i]
        w, h = t["w"] * 2, t["h"] * 2
        pix = t["sub"][0] * 8
        data = bytes(sub[pix:pix + w * h // 2])
        grid = [[(data[y * w // 2 + x // 2] >> (0 if x & 1 else 4)) & 15 for x in range(w)] for y in range(h)]
        lut = (t["clut"] + t["tile"]) & 0xFFFF
        seen = set()
        for y in range(h):
            for x in range(w):
                if grid[y][x]:
                    c = int.from_bytes(lvl.room_tex_qtr[lut * 8 + 2 * grid[y][x]:lut * 8 + 2 * grid[y][x] + 2], "big")
                    colours[c] = colours.get(c, 0) + 1
                if not grid[y][x] or (y, x) in seen:
                    continue
                stack, cells = [(y, x)], []
                seen.add((y, x))
                while stack:
                    b, a = stack.pop()
                    cells.append((b, a))
                    for bb in range(max(b - 1, 0), min(b + 2, h)):
                        for aa in range(max(a - 1, 0), min(a + 2, w)):
                            if grid[bb][aa] and (bb, aa) not in seen:
                                seen.add((bb, aa))
                                stack.append((bb, aa))
                top, left = min(c[0] for c in cells), min(c[1] for c in cells)
                pw, ph = max(c[1] for c in cells) - left + 1, max(c[0] for c in cells) - top + 1
                if pw > 16 or ph > 16:
                    continue
                rows = [0] * ph
                for b, a in cells:
                    rows[b - top] |= 0x8000 >> (a - left)
                key = (pw, ph, tuple(rows))
                pieces[key] = pieces.get(key, 0) + 1
    kept = []
    for kind in range(WATER_KINDS):
        ours = [(n, k) for k, n in pieces.items() if water_kind(k[0], k[1], sum(bin(r).count("1") for r in k[2])) == kind]
        ours.sort(key=lambda p: (-p[0], p[1]))
        kept.extend((kind, n, k) for n, k in ours[:WATER_KEEP[kind]])
    colour = max(colours, key=lambda c: (colours[c], c)) if colours else 0xDEF6
    out = struct.pack(">HBB", colour, len(kept), 0)
    for kind, n, (pw, ph, rows) in kept:
        out += struct.pack(">4B", pw, ph, kind, min(n, 255)) + struct.pack(f">{ph}H", *rows)
    return out


# Gaps in the levels' own walls, which retail's cleared frame shows black and ours would show the last frame
# through: room, three corners in world units (a vertex's places go by 256) wound to face the side seen, and the
# texture of the wall they carry on. tools/voidsweep.py finds them, those behind a door or a trapdoor too.
GAPS = {
    "LEVEL1": [(30, ((44032, 1792, 66560), (44032, 2304, 66560), (44800, 2304, 66560)), 92)],   # issue 294
}
def gap_face(axis, at, first, second, into):
    """A BLACK_GAPS rectangle's corners: flat on `axis` ("x", "y", "z") at `at`, over the ranges `first` and `second`
    of the other two axes in their order, seen from the side `into` (1: from greater values, -1: from lesser)."""
    a, b = "xyz".index(axis), [i for i in range(3) if "xyz"[i] != axis]
    corners = []
    for u, v in ((0, 0), (1, 0), (1, 1), (0, 1)):
        corner = [0, 0, 0]
        corner[a], corner[b[0]], corner[b[1]] = at, first[u], second[v]
        corners.append(tuple(corner))
    # a face is wound against the side it is seen from; round x, y, z in turn, y's rectangle goes the other way
    return tuple(corners if (into < 0) != (axis == "y") else corners[::-1])


# LEVEL10B rooms 7 and 96's floor: grates over the grates of the ceiling below, 256 apart with nothing round the edge.
GRATE_SIDES = [*(gap_face("x", at, (7680, 7936), (z, z + 1024), into) for at, into in ((56320, 1), (63488, -1))
                 for z in range(19456, 35840, 1024)),
               *(gap_face("z", at, along, (7680, 7936), into) for at, into in ((19456, 1), (35840, -1))
                 for along in ((x, x + 1024) for x in range(56320, 63488, 1024)))]


def sky_lid(room, y, x0, x1, z0, z1, size=4096):
    """Black over a room open to the sky, faces of up to `size` a side."""
    return [(room, gap_face("y", y, (x, min(x + size, x1)), (z, min(z + size, z1)), 1))
            for x in range(x0, x1, size) for z in range(z0, z1, size)]


# The lids over halls open to the sky: faces so wide that by their middles they'd cover the tops of the walls under them.
# Nothing lies behind them.
SKY_LIDS = {"LEVEL8C": [*sky_lid(3, -13056, 35840, 54272, 39936, 57344), *sky_lid(11, -13056, 35840, 54272, 57344, 60416),
                        *sky_lid(15, -13312, 43008, 53248, 32768, 39936, 2048)]}

# LEVEL8C rooms 21 and 53 (the same room, dry and flooded): the sectors its ceiling leaves open, x and z.
SANCTUARY_CEILING = [((26624, 27648), (44032, 45056)), ((28672, 29696), (47104, 48128)), ((29696, 30720), (46080, 47104)),
                     ((32768, 33792), (43008, 44032)), ((33792, 34816), (44032, 45056)), ((34816, 35840), (45056, 47104)),
                     ((36864, 37888), (51200, 53248)), ((38912, 40960), (48128, 49152)), ((38912, 40960), (50176, 51200)),
                     ((39936, 40960), (46080, 48128)), ((39936, 41984), (49152, 50176))]
# ... and those with nothing to carry on, closed in black: room, corners wound as a quad's or a triangle's.
BLACK_GAPS = {
    "LEVEL2": [(21, gap_face("y", -1024, (68608, 69632), (18432, 19456), -1)),      # the floor under a bed
               *((90, gap_face("z", 10240, (x, x + 1024), (-3072, -1024), 1)) for x in (76800, 77824))],     # a doorway
    "LEVEL3B": [(18, gap_face("z", 59392, (43008, 44032), (3584, 4864), 1)),
                (0, gap_face("z", 67584, (31744, 32768), (-1280, -256), -1)),
                (8, ((37888, 3840, 30720), (37888, 4864, 30720), (37888, 4864, 31488))),
                (8, ((33792, 3328, 30720), (33792, 4864, 31744), (33792, 4864, 30720)))],
    "LEVEL7B": [(112, gap_face("y", -2048, (31744, 32768), (100352, 101376), 1)),
                (109, gap_face("y", 0, (29696, 30720), (77824, 78848), 1)),
                (29, gap_face("x", 44032, (-1280, -256), (13312, 14336), -1))],
    "LEVEL8A": [(34, ((41984, -1536, 45056), (39936, -1536, 45056), (39936, -1536, 43008), (41984, -1536, 43008))),
                *((12, gap_face("x", 23552, (-2304, -256), (z, z + 1024), 1)) for z in (31744, 32768))],     # a doorway
    "LEVEL8B": [(59, gap_face("y", -6912, (34816, 37888), (41984, 45056), 1)),      # the recess over the pool
                *((room, gap_face("x", 52224, y, (z, z + 1024), -1)) for z in (21504, 22528, 23552)    # the tall
                  for room, y in ((20, (-3840, -2304)), (21, (-5120, -3840)), (21, (-6400, -5120)))),  # shaft's side
                (19, gap_face("x", 52224, (-1280, 0), (22528, 23552), -1)),
                *((9, gap_face("x", 19456, (-512, 1280), (z, z + 1024), 1)) for z in (20480, 21504)),     # a doorway
                *((8, gap_face("x", 44032, (-3584, -3072), (z, z + 1024), -1)) for z in (15360, 19456, 25600)),
                *((room, gap_face("z", 33792, (44032, 45056), (-6912, -5376), 1)) for room in (25, 28))],
    "LEVEL8C": [*SKY_LIDS["LEVEL8C"],
                *((15, gap_face("z", 39936, x, (-13312, -13056), -1)) for x in ((43008, 47104), (47104, 51200), (51200, 53248))),
                (15, gap_face("x", 53248, (-13312, -12544), (35840, 39936), -1)),
                (11, ((52224, -12544, 58368), (53248, -12544, 58368), (53248, -12032, 59392), (52224, -12032, 59392))),
                (11, gap_face("x", 54272, (-13056, -12800), (57344, 59392), -1)),
                *((room, gap_face("y", 2816, x, z, 1)) for room in (21, 53) for x, z in SANCTUARY_CEILING),
                *((room, face) for room in (21, 53) for face in (
                    ((27648, 2816, 48128), (28672, 3072, 48128), (28672, 3072, 49152), (27648, 2816, 49152)),
                    ((28672, 3072, 48128), (29696, 3584, 48128), (29696, 3584, 49152), (28672, 3072, 49152)),
                    ((32768, 2816, 54272), (33792, 2816, 54272), (33792, 3072, 54272)),
                    ((28672, 3072, 54272), (29696, 2816, 54272), (29696, 3072, 54272), (28672, 4864, 54272)),
                    ((29184, 3072, 53248), (29696, 2816, 53248), (29696, 3072, 53248)),
                    ((28672, 3072, 53248), (28672, 3328, 53248), (29184, 3072, 53248)),
                    ((32768, 3584, 47104), (32768, 4608, 48128), (32768, 5888, 48128), (32768, 3840, 47104)))),
                (54, ((27648, 8960, 43008), (27648, 12544, 41984), (27648, 8960, 41984))),
                (60, gap_face("x", 6144, (-3072, -1024), (48128, 50176), 1)),
                *((52, tuple((x, y, z) for y, z in corners)) for x, corners in (
                    (23552, ((2816, 52224), (3072, 52224), (2816, 51200))),
                    (23552, ((3072, 53248), (3584, 53248), (3072, 52224), (2816, 52224))),
                    (22528, ((2816, 51200), (3072, 51200), (2816, 50176))),
                    (22528, ((3072, 52224), (3328, 52224), (3072, 51200), (2816, 51200))),
                    (22528, ((3584, 53248), (4352, 53248), (3328, 52224), (3072, 52224)))))],
    "LEVEL10A": [(82, ((25600, -8960, 93184), (25600, -9216, 92160), (25600, -10496, 92160), (25600, -10752, 93184))),
                 (82, ((25600, -9216, 94208), (25600, -8960, 93184), (25600, -10752, 93184), (25600, -10496, 94208))),
                 *((room, gap_face("z", 44032, (77824, 78848), (-6912, -6656), -1)) for room in (45, 90))],
    "LEVEL10B": [(83, gap_face("x", 57344, (-11008, -9216), (54272, 55296), 1)),
                 (83, gap_face("x", 60416, (-9984, -8960), (54272, 55296), -1)),
                 *((room, face) for room in (7, 96) for face in GRATE_SIDES),
                 (13, gap_face("x", 66560, (10240, 10496), (43008, 44032), 1)),      # and room 13's
                 (13, gap_face("z", 43008, (66560, 68608), (10240, 10496), 1)),
                 (13, gap_face("z", 52224, (67584, 68608), (10240, 10496), -1))],
}
# See-through room textures with nothing behind them anywhere: their empty texels drawn black, the face solid.
BLACK_BACKS = {"LEVEL10A": (132,)}      # the bars' top row over the doorways between rooms 88 and 96 to 98
BLACK_CORNER = 0x8000   # a room vertex's colour at no light
BLACK_SIDE = 8          # their texture's quadrants, texels each way


# Tall walls drawn as one quad, their texture stretched over the whole height, cut into quads one above the
# other, each with the whole texture: saturn/wall_cuts/<level>.txt, a line "room quad" each by the level's own
# numbers (a file of its own, so a change repacks that level alone). Only for a texture that is a material (sand,
# rock) and reads the same repeated. Each piece sorts by its own far corner, so a wall that runs away from the
# camera no longer goes behind what its near end hides, and warps less. A line "room quad at Y ..." names the heights
# to cut at, top to bottom, for a wall whose top or foot slopes or that needs its short pieces only where Lara gets near.
WALL_CUT_STEP = 1024


def level_lines(folder, name):
    """The words of each line of saturn/<folder>/<name>.txt, # comments and blank lines left out."""
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "saturn", folder, name + ".txt")
    if not os.path.exists(path):
        return []
    return [f for f in (line.split("#")[0].split() for line in open(path, encoding="utf-8")) if f]


def wall_cuts(name):
    """(room, quad, None or the heights a line "room quad at Y ..." names)"""
    return [(int(words[0]), int(words[1]), [int(y) for y in words[3:]] or None)
            for words in level_lines("wall_cuts", name) if len(words) == 2 or words[2] == "at"]


# A line "room quad[,quad...] N [texture ...]" of the same file cuts a wall evenly: the quads, stacked one above the
# other between the same two upright edges, made again as N, each edge in N equal parts (so a wall that runs down a
# slope is cut along the slope). Each has the whole texture of the first quad named, or, top to bottom, the textures
# listed: for a wall whose texture has a trim at one end, which only the end piece keeps.
def even_cuts(name):
    out = []
    for words in level_lines("wall_cuts", name):
        if len(words) == 2 or words[2] in ("at", "slope"):
            continue
        quads, parts, textures = [int(q) for q in words[1].split(",")], int(words[2]), [int(t) for t in words[3:]]
        if parts < len(quads) or textures and len(textures) != parts:
            raise ValueError(f"{name}: wall cut {words}: 'room quad[,quad...] N [N textures]', N the quads named or more")
        out.append((int(words[0]), quads, parts, textures))
    return out


def drop_corners(lvl, room, corners):
    """The corners of these that no face of the room uses any more left out."""
    used = {i for q in room.quads for i in q[:4]} | {i for t in room.triangles for i in t[:3]} | \
           {vertex for vertex, _ in room.sprites}
    gone = corners - used
    if gone:
        renumber = {old: new for new, old in enumerate(i for i in range(len(room.vertices)) if i not in gone)}
        room.vertices = [v for i, v in enumerate(room.vertices) if i not in gone]
        room.quads = [(*[renumber[v] for v in q[:4]], *q[4:]) for q in room.quads]
        room.triangles = [(*[renumber[v] for v in t[:3]], *t[3:]) for t in room.triangles]
        room.sprites = [(renumber[vertex], tex) for vertex, tex in room.sprites]
        print(f"{lvl.name}: room {room.index}, {len(gone)} corners no face uses now left out")


def cut_walls_evenly(lvl):
    """The level's even wall cuts made: the quads keep their numbers as the first pieces from the top, the others are
    added after the room's last. A new corner's light is taken along the old corners of its edge."""
    made = 0
    for index, numbers, parts, textures in even_cuts(lvl.name):
        room = next(r for r in lvl.rooms if r.index == index)
        fine = getattr(room, "fine", None)
        where = f"{lvl.name} room {index} quads {numbers}"
        quads = [room.quads[n] for n in numbers]
        edges = {}          # x, z: the stack's corners on that upright edge, by height
        for q in quads:
            for i in q[:4]:
                x, y, z, _ = room.vertices[i]
                edges.setdefault((x, z), {})[y] = i
        if len(edges) != 2 or any(len(ys) != len(quads) + 1 for ys in edges.values()):
            raise ValueError(f"{where}: not upright walls stacked between the same two edges")

        def corner(at, k):
            """The room's vertex k parts of N down the upright edge at."""
            ys = sorted(edges[at])
            drop = (ys[-1] - ys[0]) * k
            y = ys[0] + drop // parts
            if drop % parts or y % 256:
                raise ValueError(f"{where}: a cut corner off the 256 grid")
            if y in edges[at]:
                return edges[at][y]
            above, below = max(h for h in ys if h < y), min(h for h in ys if h > y)
            a, b = (room.vertices[edges[at][h]] for h in (above, below))
            t = (y - above) / (below - above)
            light = round((a[3] & 31) + ((b[3] & 31) - (a[3] & 31)) * t)
            new = (at[0], y, at[1], (a[3] & 0x8000) | light << 10 | light << 5 | light)
            for i, v in enumerate(room.vertices):       # another wall's cut made it, or the level has it
                if v[:3] == new[:3] and abs((v[3] & 31) - light) <= 1:
                    return i
            room.vertices.append(new)
            if fine is not None:
                la, lb = (fine.get(c, 31 - shade_from_color16(c[3])) for c in (a, b))
                fine[new] = la + (lb - la) * t
            return len(room.vertices) - 1

        # each corner of the texture's place: which edge, and the top or the bottom
        first = [room.vertices[i] for i in quads[0][:4]]
        places = []
        for x, y, z, _ in first:
            heights = [c[1] for c in first if (c[0], c[2]) == (x, z)]
            places.append(((x, z), y == max(heights)))
        pieces = [(*[corner(at, k + low) for at, low in places], textures[k] if textures else quads[0][4], *quads[0][5:])
                  for k in range(parts)]
        for n, piece in zip(numbers, pieces):
            room.quads[n] = piece
        room.quads.extend(pieces[len(numbers):])
        drop_corners(lvl, room, {i for q in quads for i in q[:4]})
        made += parts - len(numbers)
    if made:
        print(f"{lvl.name}: walls cut evenly, {made} quads more")


# A line "room quad slope N" of the same file cuts a long face that leans (the Sanctuary statues' chests) in N down its
# length, each piece with the whole texture. A new corner goes on the packed room's 256 grid, at the edge or beside it on
# the side that opens no slit against the straight edge of the face that meets it there: behind the face, or before it
# where the other face stands out from it. Neighbours cut alike share the corner.
def slope_cuts(name):
    return [(int(words[0]), int(words[1]), int(words[3])) for words in level_lines("wall_cuts", name)
            if len(words) == 4 and words[2] == "slope"]


def cut_slopes(lvl):
    """The level's slope cuts made: the quad keeps its number as the first piece, the others go after the room's last."""
    made = 0
    cuts = slope_cuts(lvl.name)
    before = {r.index: [[r.vertices[i][:3] for i in q[:4]] for q in r.quads] for r in lvl.rooms
              if any(c[0] == r.index for c in cuts)}
    for index, number, parts in cuts:
        room = next(r for r in lvl.rooms if r.index == index)
        fine = getattr(room, "fine", None)
        where = f"{lvl.name} room {index} quad {number}"
        quad = room.quads[number]
        v = [room.vertices[i] for i in quad[:4]]

        def length(a, b):
            return sum((v[a][k] - v[b][k]) ** 2 for k in range(3))

        along_u = length(0, 1) + length(3, 2) > length(0, 3) + length(1, 2)
        edges = ((0, 1), (3, 2)) if along_u else ((0, 3), (1, 2))
        a, b = ([v[0][k] - v[c][k] for k in range(3)] for c in (1, 2))
        if a[0] * b[2] - a[2] * b[0] == 0 or parts < 2:
            raise ValueError(f"{where}: not a face that leans, cut in two or more")
        if (v[edges[0][0]][1] < v[edges[0][1]][1]) != (v[edges[1][0]][1] < v[edges[1][1]][1]):
            raise ValueError(f"{where}: its long edges don't both run down")

        # out from the face's drawn side (a face is wound against the side it is seen from)
        out = [a[(k + 1) % 3] * b[(k + 2) % 3] - a[(k + 2) % 3] * b[(k + 1) % 3] for k in range(3)]
        out = [-c for c in out]

        def stands_out(i, j):
            """Whether the faces that share the edge from corner i to j stand out from this one."""
            ends, mine = {v[i][:3], v[j][:3]}, {c[:3] for c in v}
            sides = set()
            for q in before[index]:
                if ends <= set(q) and set(q) != mine:
                    d = sum(sum((c[k] - v[0][k]) * out[k] for k in range(3)) for c in q)
                    sides.add(d > 0)
            if len(sides) > 1:
                raise ValueError(f"{where}: faces both before and behind it on one edge")
            return True in sides

        def corner(i, j, k):
            """The room's vertex k parts of N along the edge from corner i to j."""
            p, q = v[i], v[j]
            if any((q[c] - p[c]) * k % (parts * 256) for c in (0, 2)):
                raise ValueError(f"{where}: a cut corner off the 256 grid")
            x, z = (p[c] + (q[c] - p[c]) * k // parts for c in (0, 2))
            y = p[1] * parts + (q[1] - p[1]) * k
            up = stands_out(i, j) == (out[1] < 0)       # y grows downwards
            y = (y // (parts * 256) if up else -(-y // (parts * 256))) * 256
            light = round((p[3] & 31) + ((q[3] & 31) - (p[3] & 31)) * k / parts)
            for n, c in enumerate(room.vertices):
                if c[:3] == (x, y, z) and abs((c[3] & 31) - light) <= 1:
                    return n
            room.vertices.append((x, y, z, (p[3] & 0x8000) | light << 10 | light << 5 | light))
            if fine is not None:
                la, lb = (fine.get(c, 31 - shade_from_color16(c[3])) for c in (p, q))
                fine[room.vertices[-1]] = la + (lb - la) * k / parts
            return len(room.vertices) - 1

        rows = [[quad[i] if k == 0 else quad[j] if k == parts else corner(i, j, k) for i, j in edges]
                for k in range(parts + 1)]
        pieces = []
        for (a0, a1), (b0, b1) in zip(rows, rows[1:]):
            pieces.append((a0, b0, b1, a1, *quad[4:]) if along_u else (a0, a1, b1, b0, *quad[4:]))
        room.quads[number] = pieces[0]
        room.quads.extend(pieces[1:])
        made += parts - 1
    if made:
        print(f"{lvl.name}: leaning faces cut, {made} quads more")


# Object textures drawn without the fast shrink: saturn/no_fast/<level>.txt, object texture numbers as the level
# stores them. With it, a face drawn smaller than its texture reads only every other texel along each line, so
# a texture of lines one texel wide and one texel apart (the Gym harp's strings) shows all lines or none.
def no_fast(name):
    return {int(word) for words in level_lines("no_fast", name) for word in words}


# An object's panel drawn simpler far off: saturn/mips/<level>.txt. A line
#     mesh M quad TL TR BR BL textures T ...
# names a level mesh, the corners of its panel's whole quad (a picture's top left, top right, bottom right,
# bottom left) and the object textures of the faces that make the panel up; each line after it
#     BELOW PICTURE[:FLAGS] ...
# the pictures (saturn/mips/<level>/PICTURE, see-through where their alpha is 0) drawn on the panel in place of
# those textures while the panel is narrower on screen than BELOW pixels, the narrowest's last. Each picture
# is drawn through the panel's own faces, each face the piece of it its corners stand at, mirrored on a face
# that mirrors its texture (the panel's back). FLAGS, by commas: no_fast (drawn without the fast shrink),
# half (half-transparent).
MIP_FLAGS = {"no_fast": TEX_ATTR_NO_FAST, "half": TEX_ATTR_HALF}


def mip_specs(name):
    folder = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "saturn", "mips", name)
    where = f"saturn/mips/{name}.txt"
    specs = []
    for words in level_lines("mips", name):
        if words[0] == "mesh":
            if len(words) < 9 or words[2] != "quad" or words[7] != "textures":
                raise ValueError(f"{where}: {' '.join(words)}")
            specs.append({"mesh": int(words[1]), "quad": [int(w) for w in words[3:7]],
                          "textures": {int(w) for w in words[8:]}, "levels": []})
        elif len(words) >= 2 and words[0].isdigit() and specs:
            pictures = []
            for word in words[1:]:
                picture, _, flags = word.partition(":")
                attr = 0
                for flag in filter(None, flags.split(",")):
                    if flag not in MIP_FLAGS:
                        raise ValueError(f"{where}: {flag}?")
                    attr |= MIP_FLAGS[flag]
                pictures.append((os.path.join(folder, picture), attr))
            specs[-1]["levels"].append((int(words[0]), pictures))
        else:
            raise ValueError(f"{where}: {' '.join(words)}")
    for s in specs:
        belows = [below for below, _ in s["levels"]]
        if not belows or belows != sorted(belows, reverse=True) or len(set(belows)) != len(belows):
            raise ValueError(f"{where}, mesh {s['mesh']}: its levels' widths must fall")
    return specs


def cut_walls(lvl):
    """The level's wall cuts made: the quad keeps its number as the top piece, the others are added after the
    room's last, their new corners on the wall's two upright edges with the light between the ends'. The end
    pieces take the slope of a top or a foot that isn't level."""
    cuts = made = 0
    for index, number, heights in wall_cuts(lvl.name):
        room = next(r for r in lvl.rooms if r.index == index)
        fine = getattr(room, "fine", None)     # FINE_LIGHT's corners: a new one takes the light between its ends
        quad = room.quads[number]
        v = [room.vertices[i] for i in quad[:4]]
        where = f"{lvl.name} room {index} quad {number}"
        edges = {}
        for x, y, z, _ in v:
            edges.setdefault((x, z), []).append(y)
        if len(edges) != 2 or any(len(set(ys)) != 2 for ys in edges.values()):
            raise ValueError(f"{where}: not an upright wall")
        top, bottom = max(min(ys) for ys in edges.values()), min(max(ys) for ys in edges.values())
        if heights is None:
            # a piece each WALL_CUT_STEP from the top, the last taking a remainder under a quarter of a step
            if bottom <= top or any(min(ys) != top for ys in edges.values()):
                raise ValueError(f"{where}: not an upright wall with a level top")
            last = min(bottom, max(max(ys) for ys in edges.values()) - WALL_CUT_STEP // 4)
            inner = list(range(top + WALL_CUT_STEP, last, WALL_CUT_STEP))
        else:
            inner = heights
            if inner != sorted(set(inner)) or not top < inner[0] or not inner[-1] < bottom or any(y % 256 for y in inner):
                raise ValueError(f"{where}: cut heights {inner} not on the 256 grid between {top} and {bottom}, downwards")
        new = {}

        def corner(i, y):
            """The room's vertex on corner i's upright edge at height y."""
            x, _, z, light = v[i]
            if (x, y, z) not in new:
                other = next(c for c in v if c[0] == x and c[2] == z and c[1] != v[i][1])
                t = (y - v[i][1]) / (other[1] - v[i][1])
                k = round((light & 31) + ((other[3] & 31) - (light & 31)) * t)
                if heights is not None:     # one the level has there, or another wall's cut made
                    for n, c in enumerate(room.vertices):
                        if c[:3] == (x, y, z) and abs((c[3] & 31) - k) <= 1:
                            new[x, y, z] = n
                            return n
                room.vertices.append((x, y, z, (light & 0x8000) | k << 10 | k << 5 | k))
                new[x, y, z] = len(room.vertices) - 1
                if fine is not None:
                    a, b = (fine.get(c, 31 - shade_from_color16(c[3])) for c in (v[i], other))
                    fine[room.vertices[-1]] = a + (b - a) * t
            return new[x, y, z]

        pieces = []
        for a, b in zip([None] + inner, inner + [None]):
            ends = [a if c[1] == min(edges[c[0], c[2]]) else b for c in v]
            pieces.append((*[quad[i] if y is None else corner(i, y) for i, y in enumerate(ends)], *quad[4:]))
        room.quads[number] = pieces[0]
        room.quads.extend(pieces[1:])
        cuts += 1
        made += len(pieces) - 1
    if cuts:
        print(f"{lvl.name}: {cuts} tall walls cut, {made} quads more")


# Room quads split into strips across their texture: saturn/face_splits/<level>.txt, a line "room quad u N" (or
# "v N"), the quad's retail number, cut into N strips along the texture's u (corner A to B) or v (A to D). Each strip
# sorts by its own farthest corner, so a big face that ties with a face behind it on their shared far edge no longer
# paints over it from the side (issue 441: the Cistern's balcony, its underside against the walls standing on it).
# Each strip draws a texture of its own, cut from the quad's as derive_textures makes it: the same picture, its
# colour tables and mip levels the parent's, whatever the art passes make of the parent. A strip's texture must
# leave the game's near split (2x2, then 2x2 again) tiles 8 texels wide, VDP1's least: its full-res width (the cut
# axis u) at least 32. The quad keeps its number as the first strip; the others go after the room's last quad.
# A line "room quad u N up" cuts a wall whose top slopes: a new corner off the grid goes to the next step of it above,
# behind the sloped ceiling or floor that meets the wall there.
# A line "room quad near" was the farthest corner's order's (the Cistern hall's arch slopes): checked, and left at that.
FACE_SPLIT_MIN = 32


def face_splits(name):
    out = []
    for words in level_lines("face_splits", name):
        room, quad, axis = int(words[0]), int(words[1]), words[2]
        if axis == "near" and len(words) == 3:
            out.append((room, quad, axis, None, False))
            continue
        parts = int(words[3])
        if axis not in ("u", "v") or parts < 2 or words[4:] not in ([], ["up"]):
            raise ValueError(f"{name}: face split {words}: 'room quad u|v N [up]', N 2 or more, or 'room quad near'")
        out.append((room, quad, axis, parts, bool(words[4:])))
    if len({(room, quad) for room, quad, *_ in out}) != len(out):
        raise ValueError(f"{name}: a quad split or marked twice")
    return out


def split_faces(lvl):
    """The level's face splits made: new corners on the quad's edges at whole multiples of 256 (the packed room's
    grid), their light between the ends', shared with a neighbour's split that made the same corner; each strip
    drawing a texture derived from the quad's (lvl.room_textures' 'derived': (parent, axis, parts, part)), its texels
    appended to the full-res set (lvl.room_tex_sub) in the set's own quadrant order."""
    splits = face_splits(lvl.name) if os.environ.get("FACE_SPLITS") != "0" else []     # 0: a test's, none made
    if not splits:
        return
    animated = set()
    for first, last in lvl.anim_ranges:
        animated.update(range(first, last + 1))
    derived = {}                # (parent, axis, parts, part) -> texture index
    made = nearest = 0
    for index, number, axis, parts, up in splits:
        room = next(r for r in lvl.rooms if r.index == index)
        fine = getattr(room, "fine", None)
        quad = room.quads[number]
        if axis == "near":
            # marked by its corners' places, which later passes keep as they renumber the room's vertices
            if room_quad_facing([v[:3] for v in room.vertices], quad) is not None:
                raise ValueError(f"{lvl.name} room {index} quad {number}: square to an axis, can't be measured by its "
                                 f"nearest corner")
            nearest += 1    # not under the distance order
            continue
        tex, transparent = quad[4], quad[5]
        if tex in animated or transparent:
            raise ValueError(f"{lvl.name} room {index} quad {number}: an animated or see-through texture can't be split")
        t = lvl.room_textures[tex]
        full_w, full_h = t["w"] * 2, t["h"] * 2
        size = full_w if axis == "u" else full_h
        if size % parts or size // parts < (FACE_SPLIT_MIN if axis == "u" else 8) or (size // parts) % 8:
            raise ValueError(f"{lvl.name} room {index} quad {number}: texture {tex} ({full_w}x{full_h}) can't be cut "
                             f"in {parts} along {axis}: the near split's tiles would be under 8 texels")
        v = [room.vertices[i] for i in quad[:4]]
        # A B C D: u runs A to B (and D to C), v A to D (and B to C)
        ends = ((0, 1), (3, 2)) if axis == "u" else ((0, 3), (1, 2))

        def corner(a, b, k):
            """The room's vertex k/parts of the way from corner a to corner b."""
            if k == 0:
                return quad[a]
            if k == parts:
                return quad[b]
            pa, pb = v[a], v[b]
            pos = tuple(pa[j] + (pb[j] - pa[j]) * k // parts for j in range(3))
            if up:      # y grows downwards
                pos = (pos[0], pos[1] & -256, pos[2])
            if any((pb[j] - pa[j]) * k % parts for j in range(3)) or any(c % 256 for c in pos):
                raise ValueError(f"{lvl.name} room {index} quad {number}: a cut corner off the 256 grid: {pos}")
            for i, rv in enumerate(room.vertices):
                if rv[:3] == pos:
                    return i
            f = k / parts
            light = round((pa[3] & 31) + ((pb[3] & 31) - (pa[3] & 31)) * f)
            room.vertices.append((*pos, (pa[3] & 0x8000) | light << 10 | light << 5 | light))
            if fine is not None:
                la, lb = (fine.get(c, 31 - shade_from_color16(c[3])) for c in (pa, pb))
                fine[room.vertices[-1]] = la + (lb - la) * f
            return len(room.vertices) - 1

        pieces = []
        for k in range(parts):
            key = (tex, axis, parts, k)
            if key not in derived:
                derived[key] = derive_texture(lvl, tex, axis, parts, k)
            (a0, a1), (b0, b1) = ends
            p, q = corner(a0, a1, k), corner(a0, a1, k + 1)
            r, s = corner(b0, b1, k + 1), corner(b0, b1, k)
            pieces.append((p, q, r, s, derived[key], transparent) if axis == "u" else (p, s, r, q, derived[key], transparent))
        room.quads[number] = pieces[0]
        room.quads.extend(pieces[1:])
        made += parts - 1
    print(f"{lvl.name}: {len(splits) - nearest} faces split, {made} quads more, {len(derived)} textures derived; "
          f"{nearest} 'near' lines passed over")


def derive_texture(lvl, parent, axis, parts, part):
    """A room texture cut from texture parent: its part'th of parts strips along axis (u its columns, v its rows),
    its texels appended to the full-res set in the set's quadrant order (top left, top right, bottom right, bottom
    left), its colour tables the parent's (the same tile and clut). Its index."""
    t = lvl.room_textures[parent]
    w, h = t["w"] * 2, t["h"] * 2
    whole = whole_texture(lvl.room_tex_sub, t)
    cols = range(w * part // parts, w * (part + 1) // parts) if axis == "u" else range(w)
    rows = range(h * part // parts, h * (part + 1) // parts) if axis == "v" else range(h)
    dw, dh = len(cols), len(rows)
    image = [[(whole[y * w // 2 + x // 2] >> (0 if x & 1 else 4)) & 15 for x in cols] for y in rows]
    qw, qh = dw // 2, dh // 2
    data = bytearray()
    for ox, oy in ((0, 0), (1, 0), (1, 1), (0, 1)):
        for y in range(qh):
            row = image[oy * qh + y][ox * qw:(ox + 1) * qw]
            data += bytes(row[x] << 4 | row[x + 1] for x in range(0, qw, 2))
    sub = bytearray(lvl.room_tex_sub)
    sub += bytes(-len(sub) % DETAIL_UNIT)
    offset = len(sub)
    sub += data
    lvl.room_tex_sub = bytes(sub)
    quadrant = qw * qh // 2
    lvl.room_textures.append(dict(t, w=qw, h=qh, sub=[(offset + q * quadrant) // 8 for q in range(4)],
                                  derived=(parent, axis, parts, part)))
    return len(lvl.room_textures) - 1


def cut_texels(data, w, h, axis, parts, part):
    """A linear 4-bit picture w x h's part'th of parts strips along axis (u columns, v rows), linear too."""
    if axis == "v":
        rows = h // parts
        return bytes(data[part * rows * w // 2:(part + 1) * rows * w // 2])
    cw = w // parts
    out = bytearray()
    for y in range(h):
        out += data[y * w // 2 + part * cw // 2:y * w // 2 + (part + 1) * cw // 2]
    return bytes(out)


# Statics with a face trimmed, in a copy of their mesh: saturn/static_trims/<level>.txt, a line "room static face y":
# in that placement (the room's static by its retail number) the mesh's face (its number in the disc mesh, a
# textured quad whose corners A and B share one height and D and C a lower one, its texture running down from A to
# D) cut at the mesh's own height y, the part below taken off, and drawn with its texture's top rows alone (y must
# fall on a row's edge: the rows are the texture's own texels, no new ones). For a face whose lower part stands
# where something hides it from every view, yet sorts over it (issue 441: the Cistern's stair railings, their ends
# against the step above). Placements with the same static, face and height share a copy: a static of its own (a
# free id, the static's boxes) whose mesh is the copy.
def static_trims(name):
    out = []
    for words in level_lines("static_trims", name):
        if len(words) != 4:
            raise ValueError(f"{name}: static trim {words}: 'room static face y'")
        out.append(tuple(int(w) for w in words))
    return out


def trim_statics(lvl, meshes):
    """The level's static trims made (static_trims): each copy of a mesh appended to meshes, its offset in
    lvl.mesh_offsets one past the level's mesh data (so that it packs as a mesh of its own); its static appended to
    lvl.static_meshes; the face's texture's top rows an object texture of their own ('top_of' the texture: its
    texels and colour table); the placements turned to the copy's static."""
    trims = static_trims(lvl.name)
    if not trims:
        return
    statics = {s["id"]: s for s in lvl.static_meshes}
    free = [i for i in range(diet.STATIC_IDS) if i not in statics]
    copies = {}     # (static id, face, y) -> the copy's static id
    tops = {}       # (texture, rows) -> the top rows' object texture
    for index, number, face, y in trims:
        room = next(r for r in lvl.rooms if r.index == index)
        placed = room.static_meshes[number]
        key = (placed["mesh_id"], face, y)
        if key not in copies:
            where = f"saturn/static_trims/{lvl.name}.txt, room {index} static {number}"
            base = statics[placed["mesh_id"]]
            mesh = meshes[base["mesh"]]
            kind, idx, flags = mesh.faces[face]
            if kind not in (trsat.MESH_R_TEX, trsat.MESH_R_TRANSP) or not mesh.intensities:
                raise ValueError(f"{where}: face {face} isn't a textured quad, unflipped, of a mesh lit by intensities")
            a, b, c, d = (mesh.vertices[i] for i in idx)
            top, bottom = a[1], d[1]
            if b[1] != top or c[1] != bottom or not top < y < bottom:
                raise ValueError(f"{where}: face {face} doesn't run down from A B to D C across height {y}")
            tex = flags >> 4
            t = lvl.object_textures[tex]
            rows, part = divmod((y - top) * t["h"], bottom - top)
            if part:
                raise ValueError(f"{where}: height {y} cuts texture {tex} ({t['w']} x {t['h']}) between rows")
            if (tex, rows) not in tops:
                tops[(tex, rows)] = len(lvl.object_textures)
                lvl.object_textures.append(dict(t, h=rows, top_of=tex))
            f = (y - top) / (bottom - top)
            cut = copy.copy(mesh)
            cut.vertices = list(mesh.vertices)
            cut.intensities = list(mesh.intensities)
            new = []
            for upper, lower in ((idx[0], idx[3]), (idx[1], idx[2])):
                p, q = mesh.vertices[upper], mesh.vertices[lower]
                cut.vertices.append((round(p[0] + (q[0] - p[0]) * f), y, round(p[2] + (q[2] - p[2]) * f)))
                la, lb = mesh.intensities[upper], mesh.intensities[lower]
                cut.intensities.append(round(la + (lb - la) * f))
                new.append(len(cut.vertices) - 1)
            cut.faces = list(mesh.faces)
            cut.faces[face] = (kind, (idx[0], idx[1], new[1], new[0]), (tops[(tex, rows)] << 4) | (flags & 15))
            if not free:
                raise ValueError(f"{where}: no static id left for a trimmed copy")
            copies[key] = free.pop(0)
            meshes.append(cut)
            lvl.mesh_offsets.append(len(lvl.mesh_data) + 4 * len(copies))
            lvl.static_meshes.append(dict(base, id=copies[key], mesh=len(meshes) - 1))
        placed["mesh_id"] = copies[key]
    print(f"{lvl.name}: {len(trims)} static placements with a face trimmed, {len(copies)} mesh copies, "
          f"{len(tops)} textures of top rows")


# Statics with a long face cut in pieces: saturn/static_cuts/<level>.txt, a line "static face row[,row...]": the face of
# the static's mesh (its number in the disc mesh, a textured quad whose texture runs down from A and B to D and C) cut
# across at those rows of its texture, everywhere the static stands. The pieces draw the texture's own texels, so no
# texture memory. For a face longer than a square of the wall it hangs on: it sorts by its middle, and seen from an angle
# a square beside it is nearer and drew over its end (Natla's Mines, the beams over the tunnels).
def static_cuts(name):
    out = []
    for words in level_lines("static_cuts", name):
        if len(words) != 3:
            raise ValueError(f"{name}: static cut {words}: 'static face row[,row...]'")
        out.append((int(words[0]), int(words[1]), [int(r) for r in words[2].split(",")]))
    return out


def cut_statics(lvl, meshes):
    """The level's static cuts made (static_cuts), in the meshes: each piece's texture an object texture of its own,
    rows of the face's ('part_of' it, from its row 'first')."""
    for static, face, rows in static_cuts(lvl.name):
        where = f"{lvl.name}: static {static} face {face}"
        base = next(s for s in lvl.static_meshes if s["id"] == static)
        mesh = meshes[base["mesh"]]
        kind, idx, flags = mesh.faces[face]
        if kind not in (trsat.MESH_R_TEX, trsat.MESH_R_TRANSP) or not mesh.intensities:
            raise ValueError(f"{where} isn't a textured quad, unflipped, of a mesh lit by intensities")
        tex = flags >> 4
        t = lvl.object_textures[tex]
        at = [0, *rows, t["h"]]
        if at != sorted(set(at)):
            raise ValueError(f"{where}: rows {rows} of {t['h']}")
        mesh.vertices, mesh.intensities, mesh.faces = list(mesh.vertices), list(mesh.intensities), list(mesh.faces)
        ends = [tuple(idx[:2])]     # the corners along each cut: A's side, B's
        for row in rows:
            for upper, lower in ((idx[0], idx[3]), (idx[1], idx[2])):
                p, q = mesh.vertices[upper], mesh.vertices[lower]
                mesh.vertices.append(tuple(round(a + (b - a) * row / t["h"]) for a, b in zip(p, q)))
                la, lb = mesh.intensities[upper], mesh.intensities[lower]
                mesh.intensities.append(round(la + (lb - la) * row / t["h"]))
            ends.append((len(mesh.vertices) - 2, len(mesh.vertices) - 1))
        ends.append((idx[3], idx[2]))
        for k, (first, last) in enumerate(zip(at, at[1:])):
            skip, part = divmod(first * t["w"] // 2, 8)
            if part:
                raise ValueError(f"{where}: row {first} of texture {tex} ({t['w']} wide) isn't on 8 bytes")
            # a texture's colour table is told from its texels' place
            piece = dict(t, h=last - first, tile=t["tile"] + skip, clut=(t["clut"] - skip) & 0xFFFF, part_of=tex,
                         first=first)
            made = (kind, (*ends[k], ends[k + 1][1], ends[k + 1][0]),
                    (len(lvl.object_textures) << 4) | (flags & 15))
            lvl.object_textures.append(piece)
            if k == 0:
                mesh.faces[face] = made
            else:
                mesh.faces.append(made)
        print(f"{where}: cut in {len(rows) + 1}")


# Statics that hang from their room into another: saturn/static_parts/<level>.txt, a line
# "room static to-room face[,face...]". The faces named (their numbers in the disc mesh) leave that placement's mesh
# for a static of their own, placed in to-room at the same spot. A static is drawn while its room is in view, so a part
# in another room vanishes, still on screen, once the opening between the two leaves the frame (retail does this too).
# No face is added; the corners along the seam are held twice, at the same coordinates, so the two parts meet exactly.
def static_parts(name):
    out = []
    for words in level_lines("static_parts", name):
        if len(words) != 4:
            raise ValueError(f"{name}: static part {words}: 'room static to-room face[,face...]'")
        out.append((*(int(w) for w in words[:3]), [int(f) for f in words[3].split(",")]))
    return out


def part_statics(lvl, meshes):
    """The level's static parts made (static_parts): two new meshes a line, the faces that stay and those that go, each
    with the corners and the visible box its own faces need."""
    for index, number, to, faces in static_parts(lvl.name):
        where = f"{lvl.name}: static part, room {index} static {number}"
        room, beyond = (next(r for r in lvl.rooms if r.index == i) for i in (index, to))
        placed = room.static_meshes[number]
        base = next(s for s in lvl.static_meshes if s["id"] == placed["mesh_id"])
        mesh = meshes[base["mesh"]]
        if len(set(faces)) != len(faces) or not 0 < len(faces) < len(mesh.faces) or max(faces) >= len(mesh.faces):
            raise ValueError(f"{where}: faces {faces} of {len(mesh.faces)}")
        if tuple(base["cbox"]) != (1, 1, 1, 1, 1, 1):
            raise ValueError(f"{where}: it can be walked into, and its box would stand in both rooms")
        if sum(m["mesh_id"] == base["id"] for r in lvl.rooms for m in r.static_meshes) != 1:
            raise ValueError(f"{where}: its static stands in more places than this")
        used = {s["id"] for s in lvl.static_meshes}
        moved = next((i for i in range(diet.STATIC_IDS) if i not in used), None)
        if moved is None:
            raise ValueError(f"{where}: no static id left")

        def part(numbers):
            corners = sorted({i for f in numbers for i in mesh.faces[f][1]})
            at = {old: new for new, old in enumerate(corners)}
            cut = copy.copy(mesh)
            cut.vertices = [mesh.vertices[i] for i in corners]
            cut.intensities = mesh.intensities and [mesh.intensities[i] for i in corners]
            cut.normals = mesh.normals and [mesh.normals[i] for i in corners]
            cut.faces = [(kind, tuple(at[i] for i in idx), flags)
                         for kind, idx, flags in (mesh.faces[f] for f in numbers)]
            return cut, tuple(end(v[axis] for v in cut.vertices) for axis in range(3) for end in (min, max))

        stay, stay_box = part([f for f in range(len(mesh.faces)) if f not in faces])
        go, go_box = part(faces)
        meshes[base["mesh"]] = stay
        base["vbox"] = stay_box
        meshes.append(go)
        lvl.mesh_offsets.append(max(max(lvl.mesh_offsets), len(lvl.mesh_data)) + 4)
        lvl.static_meshes.append(dict(base, id=moved, mesh=len(meshes) - 1, vbox=go_box))
        beyond.static_meshes.append(dict(placed, mesh_id=moved))
        print(f"{where}: {len(faces)} of its {len(mesh.faces)} faces now a static of room {to}, "
              f"{len(stay.vertices) + len(go.vertices) - len(mesh.vertices)} corners held twice")


# Room quads given other corners of their room: saturn/wall_fixes/<level>.txt, a line "room quad" and the four
# corners in the quad's own order, each x:y:z in world units and one the room already has (a file of its own, so a
# change repacks that level alone). For a wall the level leaves short of the ceiling, a strip open onto nothing
# (the PlayStation clears it black, ours would show the last frame through it).
def fix_walls(lvl):
    left = {}       # room: the corners fixes took quads off, dropped if no face uses them any more
    for words in level_lines("wall_fixes", lvl.name):
        index, number = int(words[0]), int(words[1])
        room = next(r for r in lvl.rooms if r.index == index)
        at = []
        for corner in words[2:6]:
            x, y, z = (int(v) for v in corner.split(":"))
            local = (x - room.x, y, z - room.z)
            found = next((i for i, v in enumerate(room.vertices) if v[:3] == local), None)
            if found is None:
                raise ValueError(f"{lvl.name} room {index} quad {number}: no corner of the room at {corner}")
            at.append(found)
        left.setdefault(room, set()).update(set(room.quads[number][:4]) - set(at))
        room.quads[number] = (*at, *room.quads[number][4:])
        print(f"{lvl.name}: room {index} quad {number} given the corners {words[2:6]}")
    for room, corners in left.items():
        drop_corners(lvl, room, corners)


# The PlayStation's level where it differs from the Saturn's and the user chose it (OPEN_ISSUES.md 402-409, 378,
# 422; the PC's level files have them too): saturn/ps1_gaps/<level>.txt, written by tools/ps1gaps.py, whose header
# says what each line does. Numbers, not the PlayStation's files, so a build from the Saturn disc alone plays the
# same; a file of its own, so a change repacks that level alone.
def ps1_gaps(lvl, data_dir):
    made = collections.Counter()
    dropped = set()     # rooms faces left: their corners no face uses any more go too
    unplaced = {"model": set(), "static": set()}
    for words in level_lines("ps1_gaps", lvl.name):
        kind = words[0]
        if kind in ("floor", "heights"):
            room = lvl.rooms[int(words[1])]
            index = int(words[2]) * room.z_sectors + int(words[3])
            sector = room.sectors[index]
            if kind == "floor":
                data = [int(w, 16) for w in words[4:]]
                room.sectors[index] = (len(lvl.floors) if data else 0,) + sector[1:]
                lvl.floors += data
            else:
                room.sectors[index] = sector[:3] + (int(words[4]), sector[4], int(words[5]))
        elif kind in ("links", "sectorbox"):
            room = lvl.rooms[int(words[1])]
            index = int(words[2]) * room.z_sectors + int(words[3])
            s = room.sectors[index]
            if kind == "links":
                room.sectors[index] = (s[0], s[1], int(words[4]), s[3], int(words[5]), s[5])
            else:
                room.sectors[index] = (s[0], int(words[4])) + s[2:]
        elif kind == "portal":
            room, to = lvl.rooms[int(words[1])], int(words[2])
            corners = [tuple(int(v) for v in w.split(":")) for w in words[3:7]]
            (n,) = [i for i, p in enumerate(room.portals) if p[0] == to]
            room.portals[n] = (to, room.portals[n][1], [(x - room.x, y, z - room.z) for x, y, z in corners])
        elif kind == "box":
            i, place = int(words[1]), tuple(int(v) for v in words[2:7])
            if i == len(lvl.boxes):     # added: no overlaps and in no zone till its lines say
                lvl.boxes.append(place + (0xFFFF,))
                for zone in lvl.zones.values():
                    zone.append(0xFFFF)
            else:
                lvl.boxes[i] = place + (lvl.boxes[i][5],)
        elif kind == "overlaps":
            i, flags, boxes = int(words[1]), int(words[2], 16), [int(v) for v in words[3:]]
            at = 0x3FFF                 # none
            if boxes:
                at = len(lvl.overlaps)
                if at + len(boxes) > 0x3FFF:
                    raise ValueError(f"{lvl.name}: overlap lists past {0x3FFF}")
                lvl.overlaps += boxes[:-1] + [boxes[-1] | 0x8000]
            lvl.boxes[i] = lvl.boxes[i][:5] + (at | flags,)
        elif kind == "zone":
            lvl.zones[(words[1], words[2] == "1")][int(words[3])] = int(words[4])
        elif kind == "item":
            t, room, x, y, z, yaw, light = (int(v) for v in words[1:8])
            lvl.items.append(dict(type=t, room=room, x=x, y=y, z=z, rotation=yaw, intensity=light,
                                  intensity2=light, flags=int(words[8], 16)))
        elif kind == "flags":
            lvl.items[int(words[1])]["flags"] = int(words[2], 16)
        elif kind in ("drop", "face"):
            room = lvl.rooms[int(words[1])]
            see = kind == "face" and words[3] == "see"
            spots = [tuple(int(v) for v in c.split(":")) for c in words[(4 if see else 3) if kind == "face" else 2:]]
            local = [(x - room.x, y, z - room.z) for x, y, z in spots]
            if kind == "drop":
                faces = room.quads if len(local) == 4 else room.triangles
                found = [k for k, f in enumerate(faces)
                         if {room.vertices[i][:3] for i in f[:len(local)]} == set(local)]
                if len(found) != 1:
                    raise ValueError(f"{lvl.name} room {room.index}: {len(found)} faces at {words[2:]}")
                del faces[found[0]]
                dropped.add(room)
            else:
                fine = getattr(room, "fine", None)
                at = []
                for c in local:
                    i = next((k for k, v in enumerate(room.vertices) if v[:3] == c), None)
                    if i is None:
                        near = min(room.vertices, key=lambda v: sum(abs(a - b) for a, b in zip(v[:3], c)))
                        room.vertices.append((*c, near[3]))
                        i = len(room.vertices) - 1
                        if fine is not None:
                            fine[room.vertices[i]] = fine.get(near, 31 - shade_from_color16(near[3]))
                    at.append(i)
                texture = int(words[2])
                if len(at) == 4:
                    room.quads.append((*at, texture, see))
                else:
                    room.triangles.append((*at, texture))
        elif kind == "sprites":
            borrow_sprites(lvl, int(words[1]), trsat.load(data_dir, words[2]))
        elif kind == "unplaced":
            unplaced[words[1]].add(int(words[2]))
        else:
            raise ValueError(f"{lvl.name}: ps1_gaps line {' '.join(words)}")
        made[kind] += 1
    if unplaced["model"] or unplaced["static"]:
        drop_objects(lvl, unplaced["model"], unplaced["static"])
    if made:
        print(f"{lvl.name}: the PlayStation's level taken, " + ", ".join(f"{n} {k}" for k, n in sorted(made.items())))
    for room in dropped:
        used = {i for q in room.quads for i in q[:4]} | {i for t in room.triangles for i in t[:3]} | \
               {vertex for vertex, _ in room.sprites}
        gone = set(range(len(room.vertices))) - used
        if gone:
            renumber = {old: new for new, old in enumerate(i for i in range(len(room.vertices)) if i not in gone)}
            room.vertices = [v for i, v in enumerate(room.vertices) if i not in gone]
            room.quads = [(*[renumber[v] for v in q[:4]], *q[4:]) for q in room.quads]
            room.triangles = [(*[renumber[v] for v in t[:3]], *t[3:]) for t in room.triangles]
            room.sprites = [(renumber[vertex], tex) for vertex, tex in room.sprites]


def ps1_lara(lvl):
    """Lara's animations the PlayStation's where the user chose them (saturn/ps1_gaps/LARA.txt, written by
    tools/ps1gaps.py; issue 410): in a level whose model holds the animation as the Saturn's levels do, its last
    frame, its commands and the keyframes that differ, written over the Saturn's in place (the PlayStation's are
    no more of them). A level with another (a cutscene's Lara) keeps its own."""
    wanted = collections.defaultdict(list)
    for words in level_lines("ps1_gaps", "LARA"):
        wanted[(int(words[1]), int(words[2]))].append(words)
    frames = list(lvl.frames)
    commands = {}
    took = []
    for (t, n), lines in wanted.items():
        m = next((m for m in lvl.models if m["type"] == t and m["anim"] != 0xFFFF), None)
        if m is None or m["anim"] + n >= len(lvl.anims):
            continue
        a = lvl.anims[m["anim"] + n]
        _, _, _, begin, end_saturn, end = next(w for w in lines if w[0] == "anim")
        if (a["frame_begin"], a["frame_end"]) != (int(begin), int(end_saturn)):
            continue
        at = a["frame_offset"] // 2
        size = 10 + 2 * frames[at + 9]
        for words in lines:
            if words[0] == "keyframe":
                k, values = int(words[3]), [int(w, 16) for w in words[4:]]
                if len(values) != size or k > (a["frame_end"] - a["frame_begin"]) // a["frame_rate"]:
                    raise ValueError(f"{lvl.name}: object {t} animation {n} keyframe {k} doesn't fit")
                frames[at + k * size:at + (k + 1) * size] = values
            elif words[0] == "commands":
                commands[m["anim"] + n] = [tuple(int(v) for v in c.split(":")) for c in words[3:]]
        a["frame_end"] = int(end)
        took.append(f"object {t} animation {n}")
    if not took:
        return
    lvl.frames = frames
    out = []
    for i, a in enumerate(lvl.anims):
        cmds = commands.get(i, anim_commands(lvl.commands, a))
        a["commands_start"], a["commands_count"] = (len(out), len(cmds)) if cmds else (0, 0)
        for c in cmds:
            out += c
    lvl.commands = out
    print(f"{lvl.name}: the PlayStation's " + ", ".join(took))


def borrow_sprites(lvl, seq, donor):
    """Sprite sequence seq (an object's pictures) copied in from another of the Saturn's levels, its tiles and
    colour tables after the level's own, each 8-byte aligned."""
    if any(s[0] == seq for s in lvl.sprite_sequences):
        raise ValueError(f"{lvl.name}: sprite sequence {seq} is there already")
    _, count, start = next(s for s in donor.sprite_sequences if s[0] == seq)
    data = bytearray(lvl.sprite_tex_data)
    data += bytes(-len(data) % 8)
    first = len(lvl.sprite_textures)
    for t in donor.sprite_textures[start:start + count]:
        tile = donor.sprite_tex_data[t["tile"] * 8:t["tile"] * 8 + t["w"] * t["h"] // 2]     # 4-bit texels
        clut = donor.sprite_tex_data[t["clut"] * 8:t["clut"] * 8 + 32]
        at = len(data) // 8
        data += tile + bytes(-len(tile) % 8)
        lvl.sprite_textures.append(dict(t, tile=at, clut=len(data) // 8))
        data += clut
    lvl.sprite_tex_data = bytes(data)
    lvl.sprite_sequences.append((seq, count, first))


def drop_objects(lvl, types, statics):
    """Models (by object type) and statics (by id) that nothing in the level places taken out, with the meshes
    and animations (their frames, state changes, ranges and commands) only they use; every number after them
    moved down. A model's animations run from its first to the next model's first."""
    if any(it["type"] in types for it in lvl.items):
        raise ValueError(f"{lvl.name}: an item is one of the models {sorted(types)}")
    if any(m["mesh_id"] in statics for room in lvl.rooms for m in room.static_meshes):
        raise ValueError(f"{lvl.name}: a room places one of the statics {sorted(statics)}")
    gone_models = [m for m in lvl.models if m["type"] in types]
    gone_statics = [m for m in lvl.static_meshes if m["id"] in statics]
    if len(gone_models) != len(types) or len(gone_statics) != len(statics):
        raise ValueError(f"{lvl.name}: not every model {sorted(types)} and static {sorted(statics)} is there")
    models = [m for m in lvl.models if m["type"] not in types]
    statics_kept = [m for m in lvl.static_meshes if m["id"] not in statics]

    def below(gone, i):
        return bisect.bisect_left(gone, i)

    # meshes
    kept = {m["start"] + k for m in models for k in range(m["count"])} | {s["mesh"] for s in statics_kept}
    gone = sorted({m["start"] + k for m in gone_models for k in range(m["count"])} |
                  {s["mesh"] for s in gone_statics} - kept)
    gone_set = set(gone)
    lvl.mesh_offsets = [o for i, o in enumerate(lvl.mesh_offsets) if i not in gone_set]
    for m in models:
        m["start"] -= below(gone, m["start"])
    for s in statics_kept:
        s["mesh"] -= below(gone, s["mesh"])

    # animations: whole runs, each a dropped model's own
    starts = sorted({m["anim"] for m in lvl.models if m["anim"] != 0xFFFF}) + [len(lvl.anims)]
    keep_starts = {m["anim"] for m in models}
    runs = [(m["anim"], min(x for x in starts if x > m["anim"])) for m in gone_models
            if m["anim"] != 0xFFFF and m["anim"] not in keep_starts]
    anim_gone = sorted(i for a, b in runs for i in range(a, b))
    anim_set = set(anim_gone)
    keep = [i for i in range(len(lvl.anims)) if i not in anim_set]
    offsets = [a["frame_offset"] for a in lvl.anims] + [len(lvl.frames) * 2]
    if any(x > y for x, y in zip(offsets, offsets[1:])):
        raise ValueError(f"{lvl.name}: animation frames out of order")
    frame_gone = sorted((offsets[a], offsets[b]) for a, b in runs)     # byte spans
    for i in keep:
        a = lvl.anims[i]
        if a["next_anim"] in anim_set or any(lo <= a["frame_offset"] < hi for lo, hi in frame_gone):
            raise ValueError(f"{lvl.name}: animation {i} leads into a dropped model's")
    for i in keep:
        for k in range(lvl.anims[i]["states_count"]):
            state = lvl.states[lvl.anims[i]["states_start"] + k]
            if any(lvl.ranges[state[2] + r][2] in anim_set for r in range(state[1])):
                raise ValueError(f"{lvl.name}: animation {i}'s state change leads into a dropped model's")

    def frame_at(offset):
        return offset - sum(hi - lo for lo, hi in frame_gone if hi <= offset)

    frames = []
    at = 0
    for lo, hi in frame_gone + [(len(lvl.frames) * 2, len(lvl.frames) * 2)]:
        frames += lvl.frames[at // 2:lo // 2]
        at = hi
    # state changes, their ranges and the commands laid out afresh from the animations kept (a block shared
    # stays shared)
    anims, states, ranges, commands = [], [], [], []
    state_blocks, range_blocks = {}, {}
    def new_anim(i):     # (one range in the Obelisk names an animation past the last: it keeps its place after it)
        return i - below(anim_gone, i)

    for i in keep:
        a = dict(lvl.anims[i])
        cmds = anim_commands(lvl.commands, a)
        a["frame_offset"] = frame_at(a["frame_offset"])
        a["next_anim"] = new_anim(a["next_anim"])
        if a["states_count"]:
            key = (a["states_start"], a["states_count"])
            if key not in state_blocks:
                state_blocks[key] = len(states)
                for state, count, start in lvl.states[key[0]:key[0] + key[1]]:
                    if (start, count) not in range_blocks:
                        range_blocks[(start, count)] = len(ranges)
                        ranges += [(lo, hi, new_anim(na), nf) for lo, hi, na, nf in lvl.ranges[start:start + count]]
                    states.append((state, count, range_blocks[(start, count)]))
            a["states_start"] = state_blocks[key]
        else:
            a["states_start"] = 0
        a["commands_start"], a["commands_count"] = (len(commands), len(cmds)) if cmds else (0, 0)
        for c in cmds:
            commands += c
        anims.append(a)
    for m in models:
        if m["anim"] != 0xFFFF:
            m["anim"] = new_anim(m["anim"])
        m["frame"] = frame_at(m["frame"])
    sizes = (len(lvl.mesh_offsets) + len(gone), len(lvl.anims), len(lvl.frames), len(lvl.states), len(lvl.ranges),
             len(lvl.commands))
    lvl.models, lvl.static_meshes = models, statics_kept
    lvl.anims, lvl.frames, lvl.states, lvl.ranges, lvl.commands = anims, frames, states, ranges, commands
    print(f"{lvl.name}: models {sorted(types)} and statics {sorted(statics)} that nothing places left out: "
          f"meshes {sizes[0]} -> {len(lvl.mesh_offsets)}, animations {sizes[1]} -> {len(anims)}, frame words "
          f"{sizes[2]} -> {len(frames)}, state changes {sizes[3]} -> {len(states)}, ranges {sizes[4]} -> "
          f"{len(ranges)}, command words {sizes[5]} -> {len(commands)}")


def close_gaps(lvl):
    for index, corners, texture in GAPS.get(lvl.name, ()):
        room = lvl.rooms[index]
        at = []
        for x, y, z in corners:
            local = (x - room.x, y, z - room.z)
            found = next((i for i, v in enumerate(room.vertices) if v[:3] == local), None)
            if found is None:
                nearest = min(room.vertices, key=lambda v: abs(v[0] - local[0]) + abs(v[1] - local[1]) + abs(v[2] - local[2]))
                found = len(room.vertices)
                room.vertices.append((*local, nearest[3]))
            at.append(found)
        room.triangles.append((*at, texture))


def close_black_gaps(lvl):
    """BLACK_GAPS: a face each, on corners of its own at no light, its texture all black, so that the game draws a
    plain black polygon in either lighting (facesroom.s .Ldark; at no light a bright texture still shows). Call
    after split_faces, whose files number the level's own faces. BLACK_BACKS too."""
    for texture in BLACK_BACKS.get(lvl.name, ()):
        table = lvl.room_textures[texture]["clut"] * 8
        lvl.room_tex_qtr = bytes(lvl.room_tex_qtr[:table]) + struct.pack(">H", 0x8000) + \
            bytes(lvl.room_tex_qtr[table + 2:])
        for room in lvl.rooms:
            room.quads = [(*q[:5], False) if q[4] == texture else q for q in room.quads]
    gaps = BLACK_GAPS.get(lvl.name)
    if not gaps:
        return
    black = black_texture(lvl)
    for index, corners in gaps:
        room = lvl.rooms[index]
        at = range(len(room.vertices), len(room.vertices) + len(corners))
        room.vertices += [(x - room.x, y, z - room.z, BLACK_CORNER) for x, y, z in corners]
        if len(corners) == 4:
            room.quads.append((*at, black, False))
            if (index, corners) in SKY_LIDS.get(lvl.name, ()):
                room.lids = getattr(room, "lids", set()) | {tuple(at)}
        else:
            room.triangles.append((*at, black))


def black_texture(lvl):
    """A room texture of the smallest size, all black, put after the level's own, never swapped for a PlayStation
    one ("own"). Its index."""
    lvl.room_tex_qtr += bytes(-len(lvl.room_tex_qtr) % TABLE_BYTES)
    table = len(lvl.room_tex_qtr)
    lvl.room_tex_qtr += struct.pack(">16H", *[0x8000] * 16)
    lvl.room_tex_sub += bytes(-len(lvl.room_tex_sub) % DETAIL_UNIT)
    texels = len(lvl.room_tex_sub)
    lvl.room_tex_sub += b"\x11" * (4 * BLACK_SIDE * BLACK_SIDE // 2)
    quadrant = BLACK_SIDE * BLACK_SIDE // 2
    lvl.room_textures.append(dict(lvl.room_textures[0], tile=0, clut=table // 8, w=BLACK_SIDE, h=BLACK_SIDE,
                                  sub=[(texels + q * quadrant) // 8 for q in range(4)], own=True))
    return len(lvl.room_textures) - 1


# Retail data bugs in the levels' triggers, fixed as TRX's injections fix them: room, sector (x, z), the action,
# its parameter in the data and the right one.
TRIGGER_FIXES = {
    "LEVEL10C": [(64, 2, 1, 10, 0, 2)],     # secret 3's trigger names the first secret (TRX pyramid_fd.bin)
}


def fix_triggers(lvl):
    for index, x, z, action, old, new in TRIGGER_FIXES.get(lvl.name, ()):
        room = lvl.rooms[index]
        at = room.sectors[x * room.z_sectors + z][0]
        place = None
        while at and place is None:
            func = lvl.floors[at]
            kind = func & 0x1F
            at += 2 if kind in (1, 2, 3, 4) else 1     # portal, slants: one word; a trigger: its timer word
            while kind == 4:
                cmd = lvl.floors[at]
                if cmd >> 10 & 0x1F == action and cmd & 0x3FF == old:
                    place = at
                    break
                at += 2 if cmd >> 10 & 0x1F == 1 else 1     # a camera takes a second word
                if lvl.floors[at - 1] & 0x8000:
                    break
            if func & 0x8000:
                at = 0
        if place is None:
            raise ValueError(f"{lvl.name}: room {index} sector {x},{z} has no action {action} ({old}) to fix")
        lvl.floors[place] = lvl.floors[place] & ~0x3FF | new


def take_water(lvl):
    """Water's sparkle quads out of the rooms, with the vertices only they used: flat, a sector each, of
    an animated texture mostly empty. Left in each room as room.water, for the shimmers, and the texture's
    own pieces as lvl.water_art."""
    sub = whole_textures(lvl)
    animated = set()
    for first, last in lvl.anim_ranges:
        animated.update(range(first, last + 1))
    sparse = set()
    for i in animated:
        t = lvl.room_textures[i]
        pix = t["sub"][0] * 8
        if empty_share(bytes(sub[pix:pix + t["w"] * t["h"] * 2])) >= SPARSE_EMPTY:
            sparse.add(i)
    lvl.water_art = water_art(lvl, sparse, sub)
    quads_out = vertices_out = runs_out = 0
    for room in lvl.rooms:
        cells = {}      # (y, up) -> {(z, x): shade}
        kept = []
        for q in room.quads:
            vs = [room.vertices[i] for i in q[:4]]
            xs, ys, zs = [v[0] for v in vs], [v[1] for v in vs], [v[2] for v in vs]
            square = max(xs) - min(xs) == 1024 and max(zs) - min(zs) == 1024 and not min(xs) % 1024 and not min(zs) % 1024
            if q[4] not in sparse or len(set(ys)) != 1 or not square:
                kept.append(q)
                continue
            ax, az = vs[1][0] - vs[0][0], vs[1][2] - vs[0][2]
            bx, bz = vs[2][0] - vs[0][0], vs[2][2] - vs[0][2]
            up = 1 if ax * bz - az * bx < 0 else 0
            shade = sum(shade_from_color16(v[3]) for v in vs) // 4
            cells.setdefault((ys[0], up), {})[(min(zs) >> 10, min(xs) >> 10)] = shade
        if not cells:
            continue
        quads_out += len(room.quads) - len(kept)
        all_ys = [v[1] for v in room.vertices]
        room.water_ys = (min(all_ys), max(all_ys))
        room.quads = kept
        room.water = []
        for (y, up), sheet in sorted(cells.items()):
            runs = []
            for (z, x), shade in sorted(sheet.items()):
                if runs and runs[-1][0] == z and runs[-1][1] + runs[-1][2] == x and abs(runs[-1][3] - shade) <= 1:
                    runs[-1][2] += 1
                else:
                    runs.append([z, x, 1, shade])
            room.water.append((y, up, runs))
            runs_out += len(runs)
        used = set()
        for q in room.quads:
            used.update(q[:4])
        for t in room.triangles:
            used.update(t[:3])
        for vertex, _ in room.sprites:
            used.add(vertex)
        order = [i for i in range(len(room.vertices)) if i in used]
        renumber = {old: new for new, old in enumerate(order)}
        vertices_out += len(room.vertices) - len(order)
        room.vertices = [room.vertices[i] for i in order]
        room.quads = [(*[renumber[v] for v in q[:4]], q[4], q[5]) for q in room.quads]
        room.triangles = [(*[renumber[v] for v in t[:3]], t[3]) for t in room.triangles]
        room.sprites = [(renumber[vertex], tex) for vertex, tex in room.sprites]
    if quads_out:
        print(f"{lvl.name}: water textures {sorted(sparse)}: {quads_out} quads, {vertices_out} vertices out, {runs_out} runs of sectors")


RIM_MOST = 16           # sectors: past it, not a dip but ground of its own


def take_masks(lvl, heights, rims=0):
    """In a room with part of its floor on the plane, faces wholly at or under the floor, some of them under
    it, are a dip; with part of its ceiling on the plane, faces wholly at or over the ceiling, some over it,
    are a dip upward. VDP1 is always in front of VDP2, so a dip paints over the plane's tiles beside it, where
    a floor or ceiling face drawn after it would have hidden it. So the plane's tiles round each dip stay in
    the rooms as quads too, at the ends of their lists, room.masks of them, and draw as colour 0 where the
    dip's faces were drawn (faces.cpp facesFloorMasks), which shows the plane through: a floor or ceiling
    face's place in the draw order, VDP2's pixels. The dip's faces go before them: room.dip_quads,
    dip_triangles. The dip's faces are kept to its mouth on the frame as a room under the floor is to its
    opening (faces.cpp facesFloorDipRoom): lvl.plane_dips, each room's (room, ceiling, mouth x0 z0 x1 z1),
    the mouth a dip's sectors across all the rooms it lies in. So a ring of masks round it is enough, for the
    mouth's edges between its rows on the frame and what's drawn whole there. heights: the plane's
    {'floor': y, 'ceiling': y}, either None.

    rims (planes.txt): so many sectors of the floor's tiles round each opening into a room under it, and each
    doorway into one that goes on under it (take_floor_rooms, before this), are masks too. faces.cpp keeps such a
    room to its openings by boxes on the frame, which reach past their edges, and draws its items whole."""
    wanted = {}     # (set, sector x, sector z) -> (room, texture, corners)
    lvl.plane_dips = []
    for kind in ("floor", "ceiling"):
        height = heights.get(kind)
        if height is None:
            continue
        under = kind == "floor"
        tiles = {}      # (sector x, sector z) -> (room, texture, corners), this set's alone
        for room in lvl.rooms:
            for tex, corners in getattr(room, "plane_faces", []):
                if all(c[1] == height for c in corners):
                    xs = [c[0] + room.x for c in corners]
                    zs = [c[2] + room.z for c in corners]
                    tiles[(min(xs) >> 10, min(zs) >> 10)] = (room, tex, corners)
        rooms = {id(t[0]): t[0] for t in tiles.values()}
        mouths = []     # (room, box) of this set
        for room in rooms.values():
            boxes = []
            dips = {4: [], 3: []}
            for faces, count in ((room.quads, 4), (room.triangles, 3)):
                for f in faces:
                    ys = [room.vertices[i][1] for i in f[:count]]
                    if (min(ys) >= height and max(ys) > height) if under else (max(ys) <= height and min(ys) < height):
                        vs = [room.vertices[i] for i in f[:count]]
                        xs, zs = [v[0] + room.x for v in vs], [v[2] + room.z for v in vs]
                        boxes.append([min(xs), min(zs), max(xs), max(zs)])
                        dips[count].append(f)
            joined = True
            while joined:
                joined = False
                for a in range(len(boxes)):
                    for b in range(a + 1, len(boxes)):
                        p, q = boxes[a], boxes[b]
                        if p[0] <= q[2] and q[0] <= p[2] and p[1] <= q[3] and q[1] <= p[3]:
                            boxes[a] = [min(p[0], q[0]), min(p[1], q[1]), max(p[2], q[2]), max(p[3], q[3])]
                            del boxes[b]
                            joined = True
                            break
                    if joined:
                        break
            if sum((b[2] - b[0] + 1023 >> 10) * (b[3] - b[1] + 1023 >> 10) for b in boxes) > RIM_MOST:
                print(f"{lvl.name}: room {room.index}: too much {'under the floor' if under else 'over the ceiling'} for a dip, left")
                continue
            room.dip_quads = getattr(room, "dip_quads", []) + dips[4]
            room.dip_triangles = getattr(room, "dip_triangles", []) + dips[3]
            deep = max([abs(room.vertices[i][1] - height) for f in dips[4] for i in f[:4]] +
                       [abs(room.vertices[i][1] - height) for f in dips[3] for i in f[:3]] + [0])
            ring = MASK_RING
            mouths += [(room, b) for b in boxes]
            for x0, z0, x1, z1 in boxes:
                print(f"{lvl.name}: room {room.index}: a dip {'down' if under else 'up'} at sectors "
                      f"x {x0 >> 10}-{(x1 - 1) >> 10} z {z0 >> 10}-{(z1 - 1) >> 10}, {deep} deep")
                for sx in range((x0 >> 10) - ring, ((x1 - 1) >> 10) + ring + 1):
                    for sz in range((z0 >> 10) - ring, ((z1 - 1) >> 10) + ring + 1):
                        if (sx, sz) in tiles:
                            wanted[(kind, sx, sz)] = tiles[(sx, sz)]
        # a dip's mouth: its boxes and those they meet in other rooms, as one
        for room, box in mouths:
            mouth = list(box)
            grown = True
            while grown:
                grown = False
                for _, q in mouths:
                    if mouth[0] <= q[2] and q[0] <= mouth[2] and mouth[1] <= q[3] and q[1] <= mouth[3] and \
                            [min(mouth[0], q[0]), min(mouth[1], q[1]), max(mouth[2], q[2]), max(mouth[3], q[3])] != mouth:
                        mouth = [min(mouth[0], q[0]), min(mouth[1], q[1]), max(mouth[2], q[2]), max(mouth[3], q[3])]
                        grown = True
            lvl.plane_dips.append((room.index, not under, *mouth))
            print(f"{lvl.name}: room {room.index}: the dip's faces kept to its mouth, x {mouth[0]}-{mouth[2]} "
                  f"z {mouth[1]}-{mouth[3]}")
        if not under or not rims:
            continue
        # an opening into a room under the floor, a portal at its height; a doorway with its foot at it
        for room in lvl.rooms:
            if room.y_top >= height - 2:
                continue
            for to, normal, verts in room.portals:
                opening = normal[1] != 0 and abs(verts[0][1] - height) <= 2 and lvl.rooms[to].y_top >= height - 2
                doorway = normal[1] == 0 and abs(max(v[1] for v in verts) - height) <= 2 and \
                    getattr(lvl.rooms[to], "doorway", False)
                if not opening and not doorway:
                    continue
                xs, zs = [v[0] + room.x for v in verts], [v[2] + room.z for v in verts]
                x0, x1, z0, z1 = min(xs) >> 10, (max(xs) - 1) >> 10, min(zs) >> 10, (max(zs) - 1) >> 10
                taken = 0
                for sx in range(x0 - rims, x1 + rims + 1):
                    for sz in range(z0 - rims, z1 + rims + 1):
                        if (sx, sz) in tiles and (kind, sx, sz) not in wanted:
                            wanted[(kind, sx, sz)] = tiles[(sx, sz)]
                            taken += 1
                print(f"{lvl.name}: room {room.index}: {'an opening' if opening else 'a doorway'} into room {to} at "
                      f"sectors x {x0}-{x1} z {z0}-{z1}, {taken} more of the plane's tiles masks")
    for key in sorted(wanted):
        room, tex, corners = wanted[key]
        order = []
        for c in corners:
            if c not in room.vertices:
                room.vertices.append(c)
            order.append(room.vertices.index(c))
        room.quads.append((*order, tex, False))
        room.masks = getattr(room, "masks", 0) + 1
    if wanted:
        print(f"{lvl.name}: {len(wanted)} of the plane's tiles also masks")


ROOM_DOORWAY = 2        # a room's flags (types.h ROOM_DOORWAY, ROOM_UNDER, ROOM_EMPTY)
ROOM_UNDER = 4
ROOM_EMPTY = 8


def take_floor_rooms(lvl, heights):
    """A doorway with its foot at the floor's height out of a room with the plane's tiles, into a room that goes on
    under the floor: a tunnel's mouth, a ramp down beyond it. Its faces past the doorway reach under the floor on
    the frame, drawn whole, and VDP2 there is in front of nothing; so the room is kept to the doorway on the frame,
    as one under the floor is to its opening (faces.cpp underRoom), and those past it too: room.doorway, its flags'
    ROOM_DOORWAY. A room wholly under the floor, room.under, ROOM_UNDER: the walk enters it through any window,
    however small (rooms.s), for only the floor would show in its stead. heights: the plane's
    {'floor': y, 'ceiling': y}, either None."""
    height = heights.get("floor")
    if height is None:
        return
    for room in lvl.rooms:
        room.under = min((v[1] for v in room.vertices), default=room.y_top) >= height - 2
    for room in lvl.rooms:
        if room.y_top >= height - 2 or max((v[1] for v in room.vertices), default=height) <= height + 2 or \
                getattr(room, "plane_faces", None):
            continue        # not across the floor's height, or on the plane itself: a dip in it, its masks round it
        for to, normal, verts in room.portals:
            other = lvl.rooms[to]
            if normal[1] == 0 and abs(max(v[1] for v in verts) - height) <= 2 and other.y_top < height - 2 and \
                    getattr(other, "plane_faces", None):
                room.doorway = True
                print(f"{lvl.name}: room {room.index}: a doorway from room {to} at the floor's height, under it beyond")


def empty_share(pixels):
    """The share of 4-bit pixels that are colour 0."""
    return sum((byte >> 4 == 0) + (byte & 15 == 0) for byte in pixels) / (2 * len(pixels))


def hue_rows():
    """Whether the level is packed on hue rows (tools/pack_hue.py), which fade by VDP2 and take no tables of shades."""
    return "HUE_CURVE" in os.environ


def crunch_lab():
    """Whether the room textures take the crunch lab's rework (CRUNCH_LAB=1, read at the call)."""
    return os.environ.get("CRUNCH_LAB") == "1"


class TextureTable:
    """Texture entries as VDP1 command fields, plus the blob loaded at
    VRAM_TEX_BASE. Room textures come first with fixed indices (animated
    texture ranges refer to them): they have no character in the blob (srca
    0), only their colour tables, and their size is a quadrant's, half the
    full-res texture's each way; their colour tables are ROOM_TABLES each
    (until room_art fits the mip levels' own, all three the original's).
    Object texture variants are added as faces use them."""

    def __init__(self, lvl):
        self.lvl = lvl
        self.sub = bytearray(whole_textures(lvl))
        self.mips = {}      # (full-res offset, factor) -> a mip level's 4-bit texels (room_art)
        self.plain = None   # the room textures' sources before room_art's rework (shade_source)
        self.blob = bytearray()
        self.obj_off = self.add_segment(lvl.object_tex_data)
        self.room_off = self.add_segment(b"".join(lvl.room_tex_qtr[self.room_lut(t):self.room_lut(t) + TABLE_BYTES]
                                                  * ROOM_TABLES for t in lvl.room_textures))
        self.spr_off = self.add_segment(lvl.sprite_tex_data)
        # the VRAM after the blob: full-res room texture cache, or item textures
        self.cache_off = (len(self.blob) + 31) & ~31
        if self.cache_off + len(lvl.item_tex_data) > 0x80000 - VRAM_TEX_BASE:
            raise ValueError(f"textures need {self.cache_off + len(lvl.item_tex_data)} bytes of VDP1 VRAM")
        self.entries = []   # srca, colr, size, attr, full-res key
        self.sources = []   # each entry's pixels, colours, colour table's blob offset (None outside it), end codes
        self.index = {}
        for i, t in enumerate(lvl.room_textures):
            pix = t["sub"][0] * 8
            n = t["w"] * t["h"] * 2  # the whole full-res texture
            lut = self.room_lut(t)
            colr = self.room_off + i * TABLE_BYTES * ROOM_TABLES
            if pix + n > len(self.sub) or lut + 32 > len(lvl.room_tex_qtr):
                raise ValueError(f"room texture outside the level's data: {t}")
            self.sources.append((bytes(self.sub[pix:pix + n]), struct.unpack_from(">16H", lvl.room_tex_qtr, lut),
                                 colr, False))
            self.entries.append([0, (VRAM_TEX_BASE + colr) >> 3, ((t["w"] // 8) << 8) | t["h"], 0, self.detail_key(t)])

    @staticmethod
    def room_lut(t):
        return ((t["clut"] + t["tile"]) & 0xFFFF) * 8

    def add_segment(self, data):
        # colour lookup tables in VRAM must be 32-byte aligned
        while len(self.blob) & 31:
            self.blob.append(0)
        off = len(self.blob)
        self.blob += data
        return off

    def entry(self, data, seg_off, t, tile, attr, end_codes=False):
        """Texture t's tile in 'data', at seg_off in the blob (or in the VRAM
        after it, for item textures)."""
        pix = tile * 8
        lut = ((t["clut"] + tile) & 0xFFFF) * 8
        n = t["w"] * t["h"] // 2
        if pix + n > len(data) or lut + 32 > len(data):
            self.sources.append((None, None, None, False))
        else:
            in_blob = seg_off != self.cache_off
            self.sources.append((data[pix:pix + n], struct.unpack_from(">16H", data, lut),
                                 seg_off + lut if in_blob else None, end_codes))
        base = VRAM_TEX_BASE + seg_off
        return [(base + pix) >> 3, (base + lut) >> 3, ((t["w"] // 8) << 8) | t["h"], attr, 0]

    @staticmethod
    def detail_key(t):
        quadrant = t["w"] * t["h"] // 2
        offset = t["sub"][0] * 8
        if any(t["sub"][q] * 8 != offset + q * quadrant for q in range(4)) or offset % DETAIL_UNIT:
            raise ValueError(f"room texture quadrants not contiguous: {t}")
        return offset // DETAIL_UNIT + 1

    def room(self, tex, transparent):
        if transparent:
            self.entries[tex][3] |= TEX_ATTR_AKILL
        return tex

    def share_see_through(self, ranges):
        """Every texture of an animated range see-through if any is: the game
        turns a range's entries round, attribute and all, so a face drawn
        see-through shows each in turn, and one not marked drew its
        see-through texels in colour 0 (issue 401: Natla's Mines' waterfall
        striped green). Faces mark only the textures they draw. Call after
        the rooms are packed. Returns the ranges changed, as "first-last"."""
        changed = []
        for first, last in ranges:
            members = range(first, last + 1)
            marks = [self.entries[t][3] & TEX_ATTR_AKILL for t in members]
            if any(marks) and not all(marks):
                for t in members:
                    self.entries[t][3] |= TEX_ATTR_AKILL
                changed.append(f"{first}-{last}")
        return changed

    @staticmethod
    def turnable(t):
        return t["w"] and t["h"] >= 2 * t["w"] and t["h"] % 8 == 0

    def add_turned(self, textures):
        """Transposed copies of the object textures given (in turn, each
        tile once), as many as fit: their segment after the sprites', the
        cache after it."""
        self.turned = {}    # object texture -> its copy's blob offset
        copies = {}         # tile -> blob offset
        data = self.lvl.object_tex_data
        segment = bytearray()
        start = (len(self.blob) + 31) & ~31
        for tex in textures:
            t = self.lvl.object_textures[tex]
            if t["tile"] in copies:
                self.turned[tex] = copies[t["tile"]]
                continue
            w, h = t["w"], t["h"]
            pix = t["tile"] * 8
            src = data[pix:pix + w * h // 2]
            if len(src) < w * h // 2:
                continue
            size = len(segment) + w * h // 2
            cache = 0x80000 - VRAM_TEX_BASE - ((start + size + 31) & ~31)
            if size > TURNED_COPIES_MAX or (cache - DETAIL_MIP_BYTES) // DETAIL_SLOT_SIZE < TURNED_KEEP_SLOTS:
                continue
            copies[t["tile"]] = start + len(segment)
            self.turned[tex] = copies[t["tile"]]
            segment += transposed(src, w, h)
        if segment:
            self.add_segment(bytes(segment))
            self.cache_off = (len(self.blob) + 31) & ~31

    def turned_entry(self, tex, attr):
        """Object texture tex drawn through its transposed copy, flipped."""
        key = ("turned", tex, attr)
        if key not in self.index:
            t = self.lvl.object_textures[tex]
            lut = ((t["clut"] + t["tile"]) & 0xFFFF) * 8
            base = VRAM_TEX_BASE + self.obj_off
            pix = t["tile"] * 8
            data = self.lvl.object_tex_data
            self.index[key] = len(self.entries)
            self.sources.append((data[pix:pix + t["w"] * t["h"] // 2], struct.unpack_from(">16H", data, lut),
                                 self.obj_off + lut, False))
            self.entries.append([(VRAM_TEX_BASE + self.turned[tex]) >> 3, (base + lut) >> 3,
                                 ((t["h"] // 8) << 8) | t["w"], attr | TEX_ATTR_FLIP_H, 0])
        return self.index[key]

    def object(self, tex, variant, attr):
        key = ("obj", tex, variant, attr)
        if key not in self.index:
            t = self.lvl.object_textures[tex]
            tile = t["tile"] if variant == 0 else t["sub"][variant - 1]
            self.index[key] = len(self.entries)
            self.entries.append(self.entry(self.lvl.object_tex_data, self.obj_off, t, tile, attr, variant != 0))
        return self.index[key]

    def custom(self, pixels, colors, w, h, attr):
        """A texture made by the packer (tools/diet.py): its colour table and
        4-bit texels in a segment of their own, before the cache."""
        if any(k[0] == "item" for k in self.index):
            raise ValueError("custom textures go in before the inventory's")
        if w % 8 or not 8 <= w <= 504 or not 1 <= h <= 255:
            raise ValueError(f"a {w} x {h} texture: VDP1 takes widths of 8 .. 504 by 8 and heights to 255")
        seg = self.add_segment(struct.pack(">16H", *colors) + bytes(pixels))
        self.cache_off = (len(self.blob) + 31) & ~31
        if self.cache_off + len(self.lvl.item_tex_data) > 0x80000 - VRAM_TEX_BASE:
            raise ValueError(f"textures need {self.cache_off + len(self.lvl.item_tex_data)} bytes of VDP1 VRAM")
        self.sources.append((bytes(pixels), list(colors), seg, False))
        base = VRAM_TEX_BASE + seg
        self.entries.append([(base + 32) >> 3, base >> 3, ((w // 8) << 8) | h, attr, 0])
        return len(self.entries) - 1

    def mirrored(self, index):
        """Entry index's texels drawn mirrored left to right: an entry of its own, once."""
        key = ("mirrored", index)
        if key not in self.index:
            self.index[key] = len(self.entries)
            entry = list(self.entries[index])
            entry[3] ^= TEX_ATTR_FLIP_H
            self.entries.append(entry)
            self.sources.append(self.sources[index])
        return self.index[key]

    def dynamic(self, colors, w, h, count, attr):
        """count textures the game fills as it plays (saturn/render.cpp
        crystalShine): one colour table, then their texels side by side, none
        yet, in a segment of their own before the cache. Their entries."""
        if any(k[0] == "item" for k in self.index):
            raise ValueError("dynamic textures go in before the inventory's")
        n = w * h // 2
        seg = self.add_segment(struct.pack(">16H", *colors) + bytes(n * count))
        self.cache_off = (len(self.blob) + 31) & ~31
        if self.cache_off + len(self.lvl.item_tex_data) > 0x80000 - VRAM_TEX_BASE:
            raise ValueError(f"textures need {self.cache_off + len(self.lvl.item_tex_data)} bytes of VDP1 VRAM")
        base = VRAM_TEX_BASE + seg
        first = len(self.entries)
        for k in range(count):
            self.sources.append((bytes(n), list(colors), seg, False))
            self.entries.append([(base + 32 + k * n) >> 3, base >> 3, ((w // 8) << 8) | h, attr, 0])
        return list(range(first, first + count))

    def item(self, tex, attr):
        """Inventory item textures, in VRAM after the blob while the inventory is open."""
        key = ("item", tex, attr)
        if key not in self.index:
            t = self.lvl.item_textures[tex]
            self.index[key] = len(self.entries)
            self.entries.append(self.entry(self.lvl.item_tex_data, self.cache_off, t, t["tile"], attr))
        return self.index[key]

    def ps1_art(self, psx):
        """The room textures' texels and colours from the PlayStation's
        (tools/ps1art.py): the picture it has on the same faces, or for one
        with no face there the same picture by its looks
        (PS1_PALETTE; psx None: the Saturn's own), and their colours at the base light
        (PS1_LIGHTING). Call after the rooms are packed (faces mark textures
        see-through) and before room_art."""
        ps1 = ps1art.textures_of(psx) if psx else None
        if ps1 and not hasattr(self.lvl, "ps1_there"):      # main() reads it before the faces change
            self.lvl.ps1_there = ps1art.faces_there(self.lvl, psx)
            self.lvl.ps1_clear = ps1art.see_through(self.lvl)
        groups = {}
        for i, t in enumerate(self.lvl.room_textures):
            if "derived" not in t:
                groups.setdefault(t["sub"][0] * 8, []).append(i)
        kept, diffs, by_looks = [], [], []
        for offset, members in groups.items():
            t = self.lvl.room_textures[members[0]]
            w, h = t["w"] * 2, t["h"] * 2
            transparent = any(self.entries[i][3] & TEX_ATTR_AKILL for i in members)
            texels = texart.texels_of(bytes(self.sub[offset:offset + w * h // 2]), w, h)
            there = sum((self.lvl.ps1_there[i] for i in members if i in self.lvl.ps1_there), collections.Counter()) if ps1 else None
            rock = BASE_LIGHT is not None and members[0] in DARK_ROCK.get(self.lvl.name, ())
            held = DARK_ROCK_LIGHT if rock else BASE_LIGHT
            if rock:
                for i in members:
                    self.entries[i][3] |= TEX_ATTR_DARK_ROCK
            found = None
            if ps1 and "own" not in t:
                if there:
                    found = ps1art.picture(psx, there.most_common(1)[0][0], texels, self.sources[members[0]][1],
                                           transparent or any(i in self.lvl.ps1_clear for i in members))
                if found is None:
                    found = ps1.match(texels, self.sources[members[0]][1], transparent)
                    if found:
                        by_looks += members
            if found is None:       # the Saturn's own texels, its colours at the baseline all the same
                kept += members
                colors = [ps1art.lit(c, held) for c in self.sources[members[0]][1]]
                for i in members:
                    colr = self.sources[i][2]
                    self.sources[i] = (self.sources[i][0], tuple(colors), colr, False)
                    for level in range(ROOM_TABLES):
                        struct.pack_into(">16H", self.blob, colr + level * TABLE_BYTES, *colors)
                continue
            texels, colors, d = found
            diffs.append(d)
            colors = [ps1art.lit(c, held) for c in colors]
            pixels = texart.pack_texels(texels)
            self.sub[offset:offset + len(pixels)] = pixels
            for i in members:
                colr = self.sources[i][2]
                self.sources[i] = (pixels, tuple(colors), colr, False)
                for level in range(ROOM_TABLES):
                    struct.pack_into(">16H", self.blob, colr + level * TABLE_BYTES, *colors)
        self.derived_follow()
        if ps1:
            print(f"{self.lvl.name}: {len(self.lvl.room_textures) - len(kept)} of {len(self.lvl.room_textures)} room textures "
                  f"the PlayStation's (mean difference {sum(diffs) / max(len(diffs), 1):.2f} of 31, at most {max(diffs, default=0):.2f}); "
                  f"by looks: {by_looks}; the Saturn's kept: {kept}")

    def room_art(self):
        """The room textures as tools/texart.py draws them:
        each full-res texture's grain reworked in a table fitted to it
        (bands_reweighted), and each mip level reduced from that in a table of
        its own (own_palette), the tables side by side in the blob. Textures
        sharing texels must share their table. Call after the rooms are
        packed (faces mark textures see-through) and before pack."""
        if not hue_rows():
            self.plain = list(self.sources[:len(self.lvl.room_textures)])
        groups = {}
        for i, t in enumerate(self.lvl.room_textures):
            if "derived" not in t:
                groups.setdefault(t["sub"][0] * 8, []).append(i)
        for offset, members in groups.items():
            t = self.lvl.room_textures[members[0]]
            w, h = t["w"] * 2, t["h"] * 2
            colors = list(self.sources[members[0]][1])
            if any(list(self.sources[i][1]) != colors for i in members):
                raise ValueError(f"room textures at {offset:#x} share texels but not colour tables")
            attr = TEX_ATTR_AKILL if any(self.entries[i][3] & TEX_ATTR_AKILL for i in members) else 0
            texels = texart.texels_of(bytes(self.sub[offset:offset + w * h // 2]), w, h)
            texels, colors = texart.bands_reweighted(texels, colors, bool(attr))
            pixels = texart.pack_texels(texels)
            self.sub[offset:offset + len(pixels)] = pixels
            tables = [colors]
            for factor in (2, 4):
                if w % (factor * 2) or h % factor:
                    tables.append(colors)   # no such level (detail_set)
                    continue
                small, table = texart.own_palette(texels, colors, bool(attr), factor, factor)
                self.mips[(offset, factor)] = texart.pack_texels(small)
                tables.append(table)
            for i in members:
                colr = self.sources[i][2]
                self.sources[i] = (pixels, tuple(colors), colr, False)
                for level, table in enumerate(tables):
                    struct.pack_into(">16H", self.blob, colr + level * TABLE_BYTES, *table)
        self.derived_follow()

    def wet_red(self):
        """The colour tables of the textures only water's rooms draw (wet_textures) with their red as the PlayStation
        has it there. Call once the tables are done."""
        for i, t in enumerate(self.lvl.room_textures):
            if "wet" not in t:
                continue
            pixels, colors, colr, ends = self.sources[i]
            self.sources[i] = (pixels, tuple(wet(c) for c in colors), colr, ends)
            if self.plain:
                pixels, colors = self.plain[i][:2]
                self.plain[i] = (pixels, tuple(wet(c) for c in colors), colr, ends)
            words = struct.unpack_from(f">{16 * ROOM_TABLES}H", self.blob, colr)
            struct.pack_into(f">{16 * ROOM_TABLES}H", self.blob, colr, *(wet(c) for c in words))

    def shade_source(self, i):
        """The picture (its 4-bit pixels) and colours room texture i's shades are fitted to: its own, or before
        room_art's rework, so a level with it fades as the one without and needs no more tables of shades."""
        return (self.plain or self.sources)[i][:2]

    def shade_adds(self, i, rows):
        """planepack.rebase_adds of room texture i, its own picture's rows given."""
        pixels, colors = self.shade_source(i)
        if self.plain:
            t = self.lvl.room_textures[i]
            rows = texart.texels_of(bytes(pixels), t["w"] * 2, t["h"] * 2).tolist()
        return planepack.rebase_adds(colors, rows, planepack.level_curve(self.lvl.name))

    def shade_tables(self):
        """The room textures' shades as the game reads them after the .SUB (planepack.shade_tables), or only their
        length where the light isn't the PlayStation's or the hue rows fade. Call after pack."""
        off = os.environ.get("PS1_LIGHTING") != "1" or os.environ.get("NO_REBASE") == "1" or hue_rows()
        sources = []
        for i, t in enumerate(() if off else self.lvl.room_textures):
            pixels, colors = self.shade_source(i)
            if not self.entries[i][4] or pixels is None:
                sources.append(None)
                continue
            counts = np.bincount(texart.texels_of(bytes(pixels), t["w"] * 2, t["h"] * 2).ravel(), minlength=16)
            sources.append((colors, counts.tolist(), bool(self.entries[i][3] & TEX_ATTR_DARK_ROCK),
                            planepack.level_curve(self.lvl.name)))
        return planepack.shade_tables(sources)

    def derived_follow(self):
        """Each derived room texture (split_faces) as its parent now stands: its texels cut from the parent's, its
        colour tables (every level's) the parent's, its mip levels cut from the parent's where room_art made them."""
        for i, t in enumerate(self.lvl.room_textures):
            if "derived" not in t:
                continue
            parent, axis, parts, part = t["derived"]
            p = self.lvl.room_textures[parent]
            po, pw, ph = p["sub"][0] * 8, p["w"] * 2, p["h"] * 2
            offset = t["sub"][0] * 8
            pixels = cut_texels(self.sub[po:po + pw * ph // 2], pw, ph, axis, parts, part)
            self.sub[offset:offset + len(pixels)] = pixels
            pixels_p, colors, colr_p, _ = self.sources[parent]
            colr = self.sources[i][2]
            self.sources[i] = (pixels, colors, colr, False)
            self.entries[i][3] |= self.entries[parent][3] & TEX_ATTR_DARK_ROCK
            for level in range(ROOM_TABLES):
                at, src = colr + level * TABLE_BYTES, colr_p + level * TABLE_BYTES
                self.blob[at:at + TABLE_BYTES] = self.blob[src:src + TABLE_BYTES]
            for factor in (2, 4):
                if (po, factor) in self.mips:
                    self.mips[(offset, factor)] = cut_texels(self.mips[(po, factor)], pw // factor, ph // factor,
                                                             axis, parts, part)

    def object_art(self):
        """The meshes' textures as tools/texart.py draws them: each block of
        texels faces draw (an object texture, or a triangle's parallelogram
        variant, with end codes past the triangle) reworked in place by
        bands_reweighted, in its colour table, and a turned texture's
        transposed copy made again from it. A block must overlap no other
        nor any table but its own. Call after the meshes are packed (faces
        pick the variants) and before pack."""
        blocks = {}     # (texel offset, w, h, table offset) -> entries
        for key, i in self.index.items():
            if key[0] == "obj" and self.sources[i][0] is not None:
                e = self.entries[i]
                pix = (e[0] << 3) - VRAM_TEX_BASE
                t = self.lvl.object_textures[key[1]]
                h = self.lvl.object_textures[t["top_of"]]["h"] if "top_of" in t else e[2] & 0xFF    # a trim's top rows
                if "part_of" in t:      # a cut's rows: with the whole texture
                    pix -= t["first"] * t["w"] // 2
                    h = self.lvl.object_textures[t["part_of"]]["h"]
                blocks.setdefault((pix, (e[2] >> 8) * 8, h, self.sources[i][2]), []).append(i)
            elif key[0] == "turned":
                t = self.lvl.object_textures[key[1]]
                pix = self.obj_off + t["tile"] * 8
                blocks.setdefault((pix, t["w"], t["h"], self.sources[i][2]), []).append(i)
        spans = sorted([(p, p + w * h // 2) for p, w, h, _ in blocks] +
                       [(lut, lut + TABLE_BYTES) for _, _, _, lut in blocks])
        for (_, end), (start, _) in zip(spans, spans[1:]):
            if start < end:
                raise ValueError(f"object textures overlap at {start:#x}")
        for (pix, w, h, lut), members in blocks.items():
            # colour 0 and 15 stay wherever any face draws them see-through
            # or as end codes
            transparent = any(self.entries[i][3] & TEX_ATTR_AKILL for i in members)
            end_codes = any(self.sources[i][3] for i in members)
            texels = texart.texels_of(bytes(self.blob[pix:pix + w * h // 2]), w, h)
            colors = struct.unpack_from(">16H", self.blob, lut)
            texels, colors = texart.bands_reweighted(texels, colors, transparent, end_codes)
            pixels = texart.pack_texels(texels)
            self.blob[pix:pix + len(pixels)] = pixels
            struct.pack_into(">16H", self.blob, lut, *colors)
            for i in members:
                self.sources[i] = (pixels, tuple(colors), lut, self.sources[i][3])
        for tex, at in self.turned.items():
            t = self.lvl.object_textures[tex]
            pix = self.obj_off + t["tile"] * 8
            n = t["w"] * t["h"] // 2
            self.blob[at:at + n] = transposed(bytes(self.blob[pix:pix + n]), t["w"], t["h"])

    def drop_unread(self):
        """The object textures' segment, first in the blob, cut to the texels
        and colour tables the entries read, and everything after it moved
        down: the level's data holds them all as one block, among them those
        only the meshes the diet replaced read. A colour table stays 32-byte
        aligned and texels 8-byte. Call when the faces are packed and the art
        done, before pack. Texel blocks and colour tables alike are read
        once: an entry whose block or table repeats one before it reads that
        one (the level's data stores some pictures several times, Lara's
        skin among her weapon models for one)."""
        end = len(self.lvl.object_tex_data)
        first_block, first_table = {}, {}
        for i, e in enumerate(self.entries):
            srca, colr, size = e[:3]
            pix, lut = (srca << 3) - VRAM_TEX_BASE, (colr << 3) - VRAM_TEX_BASE
            if srca and 0 <= pix < end:
                n = (size >> 8) * 8 * (size & 0xFF) // 2
                e[0] = (VRAM_TEX_BASE + first_block.setdefault(bytes(self.blob[pix:pix + n]), pix)) >> 3
            if 0 <= lut < end:
                at = first_table.setdefault(bytes(self.blob[lut:lut + TABLE_BYTES]), lut)
                e[1] = (VRAM_TEX_BASE + at) >> 3
                pixels, colors, was, ends = self.sources[i]
                self.sources[i] = (pixels, colors, at if was == lut else was, ends)
        spans = []
        for srca, colr, size, *_ in self.entries:
            pix, lut = (srca << 3) - VRAM_TEX_BASE, (colr << 3) - VRAM_TEX_BASE
            if srca and pix < end:
                spans.append((pix, pix + (size >> 8) * 8 * (size & 0xFF) // 2, False))
            if lut < end:
                if lut % TABLE_BYTES:
                    raise ValueError(f"colour table at {lut:#x} not aligned")
                spans.append((lut, lut + TABLE_BYTES, True))
        joined = []
        for start, stop, table in sorted(spans):
            if joined and start <= joined[-1][1]:
                joined[-1][1:] = max(stop, joined[-1][1]), table or joined[-1][2]
            else:
                joined.append([start, stop, table])
        if joined and joined[-1][1] > end:
            raise ValueError(f"an object texture runs past the data's end, to {joined[-1][1]:#x}")
        kept = bytearray()
        moves = []          # each span's old start, new start
        for start, stop, table in joined:
            kept += bytes((start - len(kept)) % (TABLE_BYTES if table else 8))
            moves.append((start, len(kept)))
            kept += self.blob[start:stop]
        kept += bytes(-len(kept) % TABLE_BYTES)
        shift = self.room_off - len(kept)
        starts = [m[0] for m in moves]

        def moved(at):
            if at >= end:
                return at - shift
            old, new = moves[bisect.bisect_right(starts, at) - 1]
            return new + at - old
        for e in self.entries:
            if e[0]:
                e[0] = (VRAM_TEX_BASE + moved((e[0] << 3) - VRAM_TEX_BASE)) >> 3
            e[1] = (VRAM_TEX_BASE + moved((e[1] << 3) - VRAM_TEX_BASE)) >> 3
        self.sources = [(pixels, colors, None if lut is None else moved(lut), ends)
                        for pixels, colors, lut, ends in self.sources]
        self.turned = {tex: moved(at) for tex, at in self.turned.items()}
        self.blob = kept + self.blob[self.room_off:]
        self.room_off -= shift
        self.spr_off -= shift
        self.cache_off -= shift

    def pack(self):
        """Each entry: srca, colr, size, attr, mean colour, full-res key, the
        colour table with the camera under water or 0 (Texture.pad), and 0 for the game to fill (Texture.contrast)."""
        out = []
        for e, (pixels, colors, lut, end_codes) in zip(self.entries, self.sources):
            mean = texture_average(pixels, colors, e[3] & TEX_ATTR_AKILL, end_codes)
            attr = e[3]
            if attr & TEX_ATTR_AKILL and pixels is not None and empty_share(pixels) >= SPARSE_EMPTY:
                attr |= TEX_ATTR_SPARSE
            twin = self.lvl.room_textures[len(out)].get("twin") if len(out) < len(self.lvl.room_textures) else None
            under = self.entries[twin][1] if twin is not None else 0
            out.append(struct.pack(">8H", *e[:3], attr, mean, e[4], under, 0))
        return b"".join(out)

    def detail_set(self):
        """The full-res set (padded to DETAIL_UNIT) and its mip levels after
        it: each texture at half its size each way, at a quarter of its
        offset in the first set after the full-res one, and at a quarter of
        its size, at a sixteenth of its offset in the second (saturn/detail.h):
        room_art's, or else each texture reduced in its first colour table;
        colour 0 stays see-through if any face draws it so. Call after pack
        (faces mark textures see-through)."""
        full = bytearray(self.sub)
        full += bytes(-len(full) % DETAIL_UNIT)
        mip1 = bytearray(len(full) // 4)
        mip2 = bytearray(len(full) // 16)
        see_through = set()     # the offsets of textures a face draws see-through
        for e, u in zip(self.entries, self.lvl.room_textures):
            if e[3] & TEX_ATTR_AKILL:
                see_through.add(u["sub"][0] * 8)
        levels = []             # (offset, factor), in the order they go in
        jobs, job_of = [], {}   # mip_textures' jobs, and each one's (offset, factor)
        done = set()
        for i, t in enumerate(self.lvl.room_textures):
            offset = t["sub"][0] * 8
            if offset in done or "derived" in t:
                continue
            done.add(offset)
            w, h = t["w"] * 2, t["h"] * 2
            for factor in (2, 4):
                if w % (factor * 2) or h % factor:
                    continue
                levels.append((offset, factor))
                if not self.mips.get((offset, factor)):
                    job_of[(offset, factor)] = len(jobs)
                    jobs.append((self.sub[offset:offset + w * h // 2], self.sources[i][1], offset in see_through, w, h, factor))
        reduced = mip_textures(jobs)
        made = {}
        for offset, factor in levels:
            made[(offset, factor)] = self.mips.get((offset, factor)) or reduced[job_of[(offset, factor)]]
        # a derived texture's mip levels cut from its parent's, so the strips meet as the whole did
        for t in self.lvl.room_textures:
            if "derived" not in t:
                continue
            parent, axis, parts, part = t["derived"]
            p = self.lvl.room_textures[parent]
            po, pw, ph = p["sub"][0] * 8, p["w"] * 2, p["h"] * 2
            w, h = t["w"] * 2, t["h"] * 2
            for factor in (2, 4):
                if w % (factor * 2) or h % factor or (po, factor) not in made:
                    continue
                made[(t["sub"][0] * 8, factor)] = cut_texels(made[(po, factor)], pw // factor, ph // factor, axis, parts, part)
        for (offset, factor), data in made.items():
            out, scale = (mip1, 4) if factor == 2 else (mip2, 16)
            out[offset // scale:offset // scale + len(data)] = data
        return bytes(full + mip1 + mip2)


# Textured mesh triangles of kinds 8 and 16, after the original's handlers
# (0x0603ED00, one per code in the top 3 bits of the face flags; kind 2's,
# 0x0603EAD8, draws the quad v0 v1 v2 v2 with the whole texture): each is drawn as the
# parallelogram v0, v1, v1 + v2 - v0, with a texture variant whose end codes
# stop every line at the triangle's far edge. Per code: the variant
# (n = sub[n - 1]) and the corner arrangement packed with the indices,
# bit 0: v0 at corner D (else A), bit 1: the other two corners swapped.
TRIANGLE_VARIANT = {0: 1, 10: 1, 2: 2, 8: 2, 4: 3, 14: 3, 6: 4, 12: 4}
TRIANGLE_ARRANGEMENT = {0: 0, 4: 0, 10: 2, 14: 2, 2: 1, 6: 1, 8: 3, 12: 3}
TRIANGLE_PLAIN = 0x80   # a textured triangle drawn without the parallelogram
CRYSTAL_FACE = 16       # the crystal's face textures' texels a side (renderer/types.h CrystalArt)
CRYSTAL_FACES_MAX = 8   # ... and the most faces it may have (saturn/render.cpp CRYSTAL_FACES_MAX)
# Levels whose crystals' rings go in the mesh store (high work RAM), not after the level's file:
# their low work RAM is the pool of changeable sectors, and the bot's 100% run of Tihocan
# changes 1217 rooms' sectors where its 5 rings would leave the pool 844.
CRYSTAL_RINGS_HIGH = {"LEVEL7B"}
CRYSTAL_RINGS_IN_STORE = 0x80000000     # renderer/types.h CrystalArt.rings

# Mesh.hasNormals: what follows a mesh's vertices
MESH_LIGHT_NORMALS = 1  # an 8-bit normal (and a pad byte) per vertex
MESH_LIGHT_SHADES = 2   # a shade per vertex (intensity >> 5), padded to even


# A door's slab stands half in the wall around it, so its edge shows through that wall whenever the depth sort
# draws the edge last. The half in the wall comes off: what's left stands on the wall's plane, its back flush.
FLUSH_DOORS = {
    "LEVEL10A": ("DOOR_2",),    # the houses by Natla's Mines' alley
}


def flush_doors(lvl, meshes):
    for name in FLUSH_DOORS.get(lvl.name, ()):
        model = next(m for m in lvl.models if m["type"] == ITEM[name])
        slab = lvl.mesh_offsets[model["start"]]
        for offset, mesh in zip(lvl.mesh_offsets, meshes):
            if offset == slab:
                mesh.vertices = [(x, y, max(z, 0)) for x, y, z in mesh.vertices]


def box_inside(mesh):
    """The faces of a box drawn from both sides that show its inside: every face lies on a side of the mesh's
    bounding box and has one twin on its corners wound the other way. (Atlantis' push block, the wooden door of
    Natla's Mines, Midas' grate, Khamoon's and Vilcabamba's gates.) At a slant the far side's inside sorts over
    the near side; without them a see-through texel of the near side shows what is behind the box, not the back
    of its far side."""
    lo = [min(v[i] for v in mesh.vertices) for i in range(3)]
    hi = [max(v[i] for v in mesh.vertices) for i in range(3)]
    if not mesh.faces or min(h - l for h, l in zip(hi, lo)) == 0:
        return []
    twins, inside = {}, []
    for k, (ftype, idx, flags) in enumerate(mesh.faces):
        corners = [mesh.vertices[i] for i in idx]
        side = [(axis, corners[0][axis] == hi[axis]) for axis in range(3)
                if len({c[axis] for c in corners}) == 1 and corners[0][axis] in (lo[axis], hi[axis])]
        if len(side) != 1:
            return []
        axis, top = side[0]
        u = [corners[1][i] - corners[0][i] for i in range(3)]
        v = [corners[2][i] - corners[0][i] for i in range(3)]
        n = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])[axis]
        if n == 0:
            return []
        looks_in = (n > 0) == top       # the level's faces wind so that this cross product points away from the viewer
        twins.setdefault(frozenset(corners), []).append(looks_in)
        if looks_in:
            inside.append(k)
    if any(sorted(pair) != [False, True] for pair in twins.values()):
        return []
    return inside


def solid_boxes(meshes, skip):
    for index, mesh in enumerate(meshes):
        if index not in skip:
            inside = set(box_inside(mesh))
            mesh.faces = [f for k, f in enumerate(mesh.faces) if k not in inside]


# The Graphics item's sunglasses, the darkest model on the ring and nearly all of it one dark colour: the game lights
# a colour by adding and taking the same steps on every channel, which takes such a one to black on the side away from
# the ring's light and to a pale pink on the side towards it, where the PlayStation multiplies and it stays dark red.
# So its normals are shorter (the light turns less on it), and its two colours, the frame's and the lenses', are given
# as held: with both, all round the ring the nearest to the PlayStation's (issue 448). By their Saturn colour: with
# PS1_LIGHTING=1, and without.
GLASSES_NORMALS = 0.4
GLASSES_COLOURS = {0x8C83: ((5, 5, 5), (8, 8, 8)), 0x8C49: ((10, 2, 4), (13, 4, 7))}


DOOR_EDGE_BUCKETS = 12
CART_TOP_BUCKETS = 6            # no more than types.h OT_MESH_LEAD


class Packer:
    def __init__(self, lvl, sounds, object_art=False, ps1_art=None):
        self.lvl = lvl
        self.plants = []            # mesh_records': the plants drawn small
        self.reach = []             # write_rooms': (room << 8 | index, the room beyond) of each static reaching through a portal
        self.sounds = sounds
        self.object_art = object_art
        self.ps1_art = ps1_art      # the PlayStation level whose colours to take (PS1_PALETTE=1), or None
        self.face_colour = {}       # a face colour as that switch and PS1_LIGHTING leave it
        self.nudges = {}            # mesh_record's: a record's faces' (facepack.nudged)
        self.meshes = trsat.meshes(lvl)
        ordered = faceorder.apply(self.meshes)
        if ordered:
            print(f"{lvl.name}: {ordered} meshes' faces in the order of tools/faceorder.txt")
        faceorder.lengthen(lvl, self.meshes, TRIANGLE_VARIANT)
        cut_statics(lvl, self.meshes)
        facepack.read_face_depths(lvl.name)
        trim_statics(lvl, self.meshes)
        part_statics(lvl, self.meshes)
        flush_doors(lvl, self.meshes)
        if os.environ.get("DIET") != "0" and os.environ.get("VINE_MERGE") != "0":
            diet.vine_merge_plan(lvl, self.meshes)
        if os.environ.get("DIET") != "0":
            diet.egg_still(lvl, self.meshes, ITEM["MUTANT_EGG_SMALL"], ITEM["MUTANT_EGG_STILL"],
                           viewfaces.eggs(lvl.name)[0])
        self.palette = []           # RGB555 colours of coloured faces
        self.textures = TextureTable(lvl)
        self.no_fast = no_fast(lvl.name)
        self.item_tex_index = {t["index"]: i for i, t in enumerate(lvl.item_textures)}
        self.inventory_meshes = set()
        self.diet_textures = {}
        for m in lvl.models:
            name = next((n for n, v in ITEM.items() if v == m["type"]), "")
            if name.startswith("INV_") and lvl.item_textures:
                self.inventory_meshes.update(range(m["start"], m["start"] + m["count"]))
        entered = {k for m in lvl.models if m["type"] == ITEM["CABIN"]      # Natla's Mines' hut: Lara walks into it
                   for k in range(m["start"], m["start"] + m["count"])}
        solid_boxes(self.meshes, self.inventory_meshes | entered)
        self.undrawn = self.undrawn_meshes()
        self.glasses = {k for m in lvl.models if m["type"] == ITEM["INV_DETAIL"] for k in range(m["start"], m["start"] + m["count"])}
        for k in self.glasses:
            mesh = self.meshes[k]
            colours = {flags for ftype, _, flags in mesh.faces if ftype in (trsat.MESH_T_COLOR, trsat.MESH_R_COLOR)}
            if not mesh.normals or len(colours) != len(GLASSES_COLOURS) or colours != set(GLASSES_COLOURS):
                raise ValueError(f"{lvl.name}: the sunglasses (mesh {k}) aren't the model GLASSES_COLOURS is for")
            mesh.normals = [tuple(round(c * GLASSES_NORMALS) for c in n) for n in mesh.normals]

    def undrawn_meshes(self):
        """The meshes the game never draws in this level, packed without faces so that their textures
        leave the blob: Lara's special model outside the levels that swap it onto her (openlara/lara.h
        meshSwap: the Gym's tracksuit, Midas's gold, Lost Valley's T-rex kill; its animations are still
        played elsewhere). A mesh whose data another mesh shares stays as it is. Cutscenes keep theirs."""
        lvl = self.lvl
        if lvl.name in LARA_SPEC_LEVELS or lvl.name.startswith("CUT"):
            return set()
        spec = {k for m in lvl.models if m["type"] == ITEM["LARA_SPEC"]
                for k in range(m["start"], m["start"] + m["count"])}
        offsets = {lvl.mesh_offsets[k] for k in range(len(lvl.mesh_offsets)) if k not in spec}
        return {k for k in spec if k < len(lvl.mesh_offsets) and lvl.mesh_offsets[k] not in offsets}

    def color_index(self, color, held=False):
        """color's place in the level's palette; held: it is as the palette is to have it."""
        if not held and (self.ps1_art or BASE_LIGHT is not None):
            if color not in self.face_colour:
                if self.ps1_art and not hasattr(self, "ps1_flat"):
                    self.ps1_flat = ps1art.flat_colours(self.ps1_art)
                c = ps1art.flat(self.ps1_flat, color) if self.ps1_art else color
                self.face_colour[color] = ps1art.lit(c | 0x8000, BASE_LIGHT) & 0x7FFF | (color & 0x8000)
            color = self.face_colour[color]
        if color not in self.palette:
            if len(self.palette) == 256:
                raise ValueError("more than 256 face colours")
            self.palette.append(color)
        return self.palette.index(color)

    # --- rooms -----------------------------------------------------------

    def write_rooms(self, out):
        lvl = self.lvl
        vboxes = {s["id"]: s["vbox"] for s in lvl.static_meshes}
        base = out.align4()
        out.raw(bytes(ROOM_INFO_SIZE * len(lvl.rooms)))
        infos = []

        for room in lvl.rooms:
            if room.x % 256 or room.z % 256:
                raise ValueError(f"room {room.index}: origin not on a 256 grid")
            ys = [v[1] for v in room.vertices] + list(getattr(room, "water_ys", ()))
            y_top = min(ys) if ys else room.y_top
            y_bottom = max(ys) if ys else room.y_bottom
            packed = [(x >> 8, (y - y_top) >> 8, z >> 8) for x, y, z, _ in room.vertices]
            masks = getattr(room, "masks", 0)
            dip_quads = getattr(room, "dip_quads", [])
            dip_triangles = getattr(room, "dip_triangles", [])
            lids = getattr(room, "lids", set())
            under = under_floors(lvl, room) | hanging_walls(lvl, room) | lids
            room_quads, facing = sort_room_quads(packed, [q for q in room.quads[:len(room.quads) - masks] if q not in dip_quads], under)
            room_quads = room_quads + list(dip_quads) + room.quads[len(room.quads) - masks:]

            # corners as byte offsets into the room's projected vertices
            # (render.h cornerOffset), which faces.s adds without a shift
            if len(room.vertices) * VERTEX_SIZE > 0x10000:
                raise ValueError(f"room {room.index}: too many vertices for 16-bit corner offsets")
            quads = out.align4()
            rest = range(sum(facing), len(room_quads) - len(dip_quads) - masks)     # the run facesroom.s tests it in
            for i, (v0, v1, v2, v3, tex, transp) in enumerate(room_quads):
                ftype = FACE_TYPE_FTA if transp else FACE_TYPE_FT
                flags = (ftype << FACE_TYPE_SHIFT) | self.textures.room(tex, transp)
                if i in rest and (v0, v1, v2, v3) in under:
                    flags |= FACE_UNDER_KEPT | (FACE_LID if (v0, v1, v2, v3) in lids else 0)
                out.pack("I4H", flags, v0 * VERTEX_SIZE, v1 * VERTEX_SIZE, v2 * VERTEX_SIZE, v3 * VERTEX_SIZE)

            triangles = out.align4()
            for v0, v1, v2, tex in [t for t in room.triangles if t not in dip_triangles] + list(dip_triangles):
                out.pack("I4H", (FACE_TYPE_FT << FACE_TYPE_SHIFT) | self.textures.room(tex, False),
                         v0 * VERTEX_SIZE, v1 * VERTEX_SIZE, v2 * VERTEX_SIZE, 0)

            vertices = out.align4()
            fine = getattr(room, "fine", {})
            for x, y, z, color in room.vertices:
                px, py, pz = x >> 8, (y - y_top) >> 8, z >> 8
                if not (0 <= px < 256 and 0 <= py < 256 and 0 <= pz < 256):
                    raise ValueError(f"room {room.index}: vertex {x},{y},{z} out of packed range")
                shade = shade_from_color16(color)
                if os.environ.get("FINE_LIGHT") == "1":     # in quarters or eighths (cornerfit.STEPS_A_LEVEL)
                    q = int(os.environ.get("FINE_STEPS", "4"))
                    shade = max(0, min(31 * q, round((31 - fine.get((x, y, z, color), 31 - shade)) * q)))
                out.pack("4B", px, py, pz, shade)

            sprites = out.align4()
            for vertex, tex in room.sprites:
                x, y, z, color = room.vertices[vertex]
                out.pack("3h2B", x, y, z, shade_from_color16(color) * 8, tex)

            # right after its sprites (types.h RoomGeometry.water): how many quads and triangles at the ends
            # of its lists are a dip and how many quads after them masks; its water (faces.h facesShimmers):
            # sheets at a height, seen from above or below, each a list of runs of sectors along x
            out.pack("3H", len(dip_quads), len(dip_triangles), masks)
            sheets = getattr(room, "water", [])
            out.pack("H", len(sheets))
            for y, up, runs in sheets:
                # its sectors by the frame in 8 they're born on (faces.cpp facesShimmersFrame): how many
                # on each, then each's z, x, shade
                by_frame = [[] for _ in range(8)]
                for z, x0, count, shade in runs:
                    for x in range(x0, x0 + count):
                        by_frame[((z * 2654435761 + x * 40503 + room.index * 97) >> 13) & 7].append((z, x, shade))
                out.pack("hBB", y, up, 0)
                out.pack("4B", min(r[1] for r in runs), min(r[0] for r in runs),
                         max(r[1] + r[2] for r in runs) - 1, max(r[0] for r in runs))
                out.pack("8B", *[len(b) for b in by_frame])
                count = 0
                for b in by_frame:
                    for z, x, shade in b:
                        out.pack("3B", z, x, shade)
                        count += 1
                if count & 1:
                    out.pack("B", 0)

            portals = out.align4()
            for p_room, normal, verts in room.portals:
                out.pack("H3h", p_room, *normal)
                for v in verts:
                    out.pack("3h", *v)

            sectors = out.align4()
            for s in room.sectors:
                out.pack("2HBbBb", *s)

            lights = out.align4()
            for l in room.lights:
                out.pack("3h2B", l["x"] - room.x, l["y"], l["z"] - room.z,
                         min(255, l["radius"] >> 8), min(255, max(0, l["intensity"]) >> 5))

            meshes = out.align4()
            for i, m in enumerate(room.static_meshes):
                if m["mesh_id"] > 63:
                    raise ValueError(f"room {room.index}: static mesh id {m['mesh_id']} > 63")
                for beyond in static_reaches_out(room, m, vboxes[m["mesh_id"]]):
                    self.reach.append(((room.index << 8) | i, beyond))
                flags = (quadrant(m["rotation"]) << 6) | m["mesh_id"]
                xy = (((m["x"] - room.x) & 0xFFFF) << 16) | (m["y"] & 0xFFFF)
                zf = (((m["z"] - room.z) & 0xFFFF) << 16) | (min(255, m["intensity"] >> 5) << 8) | flags
                out.pack("2I", xy, zf)

            flags = (room.flags & 1) | (ROOM_DOORWAY if getattr(room, "doorway", False) else 0) | \
                (ROOM_UNDER if getattr(room, "under", False) else 0) | (ROOM_EMPTY if getattr(room, "empty", False) else 0)
            room.packed = quads, room_quads, facing, triangles
            infos.append(struct.pack(">4h4H4B4B6H8I",
                room.x // 256, room.z // 256, y_bottom, y_top,
                len(room.quads), len(room.triangles), len(room.vertices), len(room.sprites),
                len(room.portals), len(room.lights), len(room.static_meshes), min(255, room.ambient >> 5),
                room.x_sectors, room.z_sectors, room.alternate & 0xFF, flags,
                *facing,
                quads, triangles, vertices, sprites, portals, sectors, lights, meshes))

        out.b[base:base + ROOM_INFO_SIZE * len(lvl.rooms)] = b"".join(infos)
        return base

    # --- meshes ----------------------------------------------------------

    def mesh_face_flags(self, mesh_index, ftype, flags):
        lvl = self.lvl
        if ftype in (trsat.MESH_T_COLOR, trsat.MESH_R_COLOR):
            if mesh_index in self.glasses:
                r, g, b = GLASSES_COLOURS[flags][BASE_LIGHT is None]
                return (FACE_TYPE_F << FACE_TYPE_SHIFT) | self.color_index(0x8000 | b << 10 | g << 5 | r, held=True)
            return (FACE_TYPE_F << FACE_TYPE_SHIFT) | self.color_index(flags)

        transp = ftype in (trsat.MESH_T_TEX_TRANSP, trsat.MESH_R_TRANSP, trsat.MESH_R_FLIP_TRANSP)
        attr = TEX_ATTR_AKILL if transp else 0
        if ftype == trsat.MESH_T_TEX_WHOLE:
            tex, variant = flags & 0x1FFF, 0
        elif ftype in trsat.MESH_TRIANGLES:
            tex, variant = flags & 0x0FFF, TRIANGLE_VARIANT[flags >> 12]
        else:
            tex, variant = flags >> 4, 0
            if ftype in (trsat.MESH_R_FLIP_TEX, trsat.MESH_R_FLIP_TRANSP):
                attr |= TEX_ATTR_FLIP_H

        if mesh_index in self.inventory_meshes:
            index = self.textures.item(self.item_tex_index.get(tex, 0), attr)
        else:
            if tex >= len(lvl.object_textures):
                raise ValueError(f"mesh {mesh_index}: texture {tex} out of range")
            if tex in self.no_fast:
                attr |= TEX_ATTR_NO_FAST
            index = self.textures.object(tex, variant, attr)
        if index > FACE_TEXTURE_MAX:
            raise ValueError("texture index does not fit the face flags")
        return ((FACE_TYPE_FTA if transp else FACE_TYPE_FT) << FACE_TYPE_SHIFT) | index

    def mesh_quad(self, index, ftype, flags, idx):
        """A quad of mesh index: its face flags and corners, through its
        texture's transposed copy (its corners taken round by one) where it
        has one."""
        tex = flags >> 4
        if (index in self.inventory_meshes or ftype not in (trsat.MESH_R_TEX, trsat.MESH_R_TRANSP) or
                tex not in self.textures.turned):
            return self.mesh_face_flags(index, ftype, flags), idx
        transp = ftype == trsat.MESH_R_TRANSP
        entry = self.textures.turned_entry(tex, (TEX_ATTR_AKILL if transp else 0) |
                                           (TEX_ATTR_NO_FAST if tex in self.no_fast else 0))
        if entry > FACE_TEXTURE_MAX:
            raise ValueError("texture index does not fit the face flags")
        return ((FACE_TYPE_FTA if transp else FACE_TYPE_FT) << FACE_TYPE_SHIFT) | entry, (idx[3], idx[0], idx[1], idx[2])

    def mesh_triangle(self, index, ftype, flags, idx):
        """A triangle of mesh index: its face flags, corners and arrangement."""
        if ftype == trsat.MESH_T_COLOR:
            arrangement = 0
        elif index in self.inventory_meshes or ftype == trsat.MESH_T_TEX_WHOLE:
            arrangement = TRIANGLE_PLAIN    # no triangle variants: item textures, and this kind's
        else:
            arrangement = TRIANGLE_ARRANGEMENT[flags >> 12]
        return self.mesh_face_flags(index, ftype, flags), idx, arrangement

    def mesh_record(self, index, mesh):
        faces = [] if index in self.undrawn else mesh.faces
        quads = [self.mesh_quad(index, ftype, flags, idx) for ftype, idx, flags in faces if len(idx) == 4]
        tris = [self.mesh_triangle(index, ftype, flags, idx) for ftype, idx, flags in faces if len(idx) == 3]
        out = Out()
        write_mesh_record(out, f"mesh {index}", mesh.center, mesh.radius, mesh.vertices, mesh.normals or None,
                          mesh.intensities or None, quads, tris)
        # not in a cutscene, whose actors' faces are to be sorted among themselves exactly
        if getattr(mesh, "nudges", None) and faces and not self.lvl.name.startswith("CUT"):
            by_kind = [[n for f, n in zip(faces, mesh.nudges) if len(f[1]) == c] for c in (4, 3)]
            self.nudges[bytes(out.b)] = by_kind[0] + by_kind[1]
        return bytes(out.b)

    def turn_textures(self, simplified):
        """The object textures whose quads turn through a transposed copy:
        those of the quads the store will hold (simplified: the diet's meshes,
        by original index), each mesh once."""
        lvl = self.lvl
        turn, seen = [], set()
        for i, (src_offset, mesh) in enumerate(zip(lvl.mesh_offsets, self.meshes)):
            if i in simplified:
                faces = [f[:3] for f in simplified[i].faces if not isinstance(f, dict)]
            elif src_offset in seen or i in self.inventory_meshes or i in self.undrawn:
                continue
            else:
                seen.add(src_offset)
                faces = mesh.faces
            for ftype, idx, flags in faces:
                tex = flags >> 4
                if (len(idx) == 4 and ftype in (trsat.MESH_R_TEX, trsat.MESH_R_TRANSP) and
                        tex < len(lvl.object_textures) and tex not in turn and
                        TextureTable.turnable(lvl.object_textures[tex])):
                    turn.append(tex)
        self.textures.add_turned(turn)

    def mesh_records(self, simplified):
        """Each level mesh's record for the store: the diet's (made first, its
        textures going in before the inventory's), or its original's, once
        for the indices sharing it."""
        self.crystal = self.crystal_art()
        diet_records = {i: self.diet_mesh(dm) for i, dm in simplified.items()}
        # trees (diet.tree_diet): their level mesh, the record drawn small (half its texels across, diet.plant_far),
        # the radius on the screen it's drawn small below, the planes' normals and runs
        self.plants = [(i, self.diet_mesh(dm.plant["far"]), dm.plant["px"], dm.plant["planes"], dm.plant["runs"])
                       for i, dm in simplified.items() if dm.plant]
        self.mips = self.mip_records(simplified)
        originals = {}
        if self.crystal:
            mi = self.crystal["mesh"]
            originals[self.lvl.mesh_offsets[mi]] = self.crystal_record(self.meshes[mi])
        records = []
        for i, (src_offset, mesh) in enumerate(zip(self.lvl.mesh_offsets, self.meshes)):
            if i not in diet_records and src_offset not in originals:
                originals[src_offset] = self.mesh_record(i, mesh)
            records.append(diet_records[i] if i in diet_records else originals[src_offset])
        self.nudge_parts(records)
        return records

    def nudge_parts(self, records):
        """The parts of doors and mine carts sorted apart from the rest (facepack.nudged), as Lara's are, so the game
        does nothing for them: a door's thin edges farther, as it hangs in the thickness of its wall and open, its far
        edge stands behind the wall's corner; the tub on a cart nearer, as it hides the platform it stands on."""
        if self.lvl.name.startswith("CUT"):
            return
        for m in self.lvl.models:
            door = m["type"] in [ITEM[f"DOOR_{i}"] for i in range(1, 9)]
            if not door and m["type"] != ITEM["MOVING_OBJECT"]:
                continue
            for i in range(m["start"], m["start"] + m["count"]):
                record = records[i]
                nudges = facepack.thin_edges(record, DOOR_EDGE_BUCKETS) if door else facepack.on_top(record, -CART_TOP_BUCKETS)
                if any(nudges):
                    self.nudges[record] = nudges

    # --- panels drawn simpler far off (saturn/mips) -------------------------

    def mip_records(self, simplified):
        """Each panel of saturn/mips/<level>.txt: (its level mesh, its panel's side points (the middles of its
        quad's left and right edges, in the world as its static places them), [(a record, the width on screen it
        is drawn below)], the mesh's own first (None: its record as the level has it)). The mesh must stand in
        one placed static alone: the game picks its record for the frame."""
        lvl, out = self.lvl, []
        for spec in mip_specs(lvl.name):
            i = spec["mesh"]
            where = f"saturn/mips/{lvl.name}.txt, mesh {i}"
            statics = [s["id"] for s in lvl.static_meshes if s["mesh"] == i]
            placed = [s for room in lvl.rooms for s in room.static_meshes if s["mesh_id"] in statics]
            if (i >= len(self.meshes) or i in simplified or i in self.inventory_meshes or i in self.undrawn or
                    len(placed) != 1 or any(m["start"] <= i < m["start"] + m["count"] for m in lvl.models)):
                raise ValueError(f"{where}: not one placed static's mesh alone")
            mesh = self.meshes[i]
            panel = [f for f in mesh.faces if len(f[1]) == 4 and f[0] in trsat.MESH_QUADS and
                     f[0] != trsat.MESH_R_COLOR and f[2] >> 4 in spec["textures"]]
            transp = {f[0] in (trsat.MESH_R_TRANSP, trsat.MESH_R_FLIP_TRANSP) for f in panel}
            if not panel or len(transp) != 1 or {f[2] >> 4 for f in panel} != spec["textures"]:
                raise ValueError(f"{where}: its panel's faces aren't the quads of those textures")
            transp = transp.pop()
            pieces = [(idx, *self.panel_piece(mesh, spec["quad"], idx, where)) for _, idx, _ in panel]
            tl, tr, br, bl = (mesh.vertices[c] for c in spec["quad"])
            at = placed[0]
            if at["rotation"] & 0x3FFF:
                raise ValueError(f"{where}: its static isn't turned by quarters")
            cos, sin = ((1, 0), (0, 1), (-1, 0), (0, -1))[at["rotation"] >> 14]
            sides = []
            for p, q in ((tl, bl), (tr, br)):
                x, y, z = ((a + b) // 2 for a, b in zip(p, q))
                sides += [at["x"] + x * cos + z * sin, at["y"] + y, at["z"] + z * cos - x * sin]
            kept = [f for f in mesh.faces if f not in panel]
            levels = [(None, 0)]
            for below, pictures in spec["levels"]:
                quads = [self.mesh_quad(i, ftype, flags, idx) for ftype, idx, flags in kept if len(idx) == 4]
                for picture, attr in pictures:
                    quads += self.panel_quads(picture, attr, transp, pieces, where)
                tris = [self.mesh_triangle(i, ftype, flags, idx) for ftype, idx, flags in kept if len(idx) == 3]
                rec = Out()
                write_mesh_record(rec, f"mesh {i}'s {' '.join(os.path.basename(p) for p, _ in pictures)}",
                                  mesh.center, mesh.radius, mesh.vertices, mesh.normals or None,
                                  mesh.intensities or None, quads, tris)
                levels.append((bytes(rec.b), below))
            out.append((i, sides, levels))
        return out

    @staticmethod
    def panel_piece(mesh, quad, idx, where):
        """The piece of a picture panel face idx draws: (left, top, right, bottom) as fractions of the picture,
        and whether it draws it mirrored. Its corners lie on the panel's quad, each at a corner of the piece."""
        tl, tr, br, bl = (np.array(mesh.vertices[c], float) for c in quad)
        at = []
        for c in idx:
            p = np.array(mesh.vertices[c], float)
            u = v = 0.5
            for _ in range(20):     # the quad's u, v at p (as VDP1 lays a texture: rows between the side edges)
                left, right = tl + (bl - tl) * v, tr + (br - tr) * v
                q = left + (right - left) * u
                step = np.linalg.lstsq(np.stack([right - left, (bl - tl) + ((br - tr) - (bl - tl)) * u], 1),
                                       p - q, rcond=None)[0]
                u, v = u + step[0], v + step[1]
            left, right = tl + (bl - tl) * v, tr + (br - tr) * v
            if np.linalg.norm(left + (right - left) * u - p) > 1:
                raise ValueError(f"{where}: corner {c} isn't on the panel's quad")
            at.append((u, v))
        u0, u1 = min(u for u, _ in at), max(u for u, _ in at)
        v0, v1 = min(v for _, v in at), max(v for _, v in at)
        mirrored = at[0][0] > at[1][0]
        a, b = (u1, u0) if mirrored else (u0, u1)
        if any(abs(x - y) > 0.01 for p, q in zip(at, [(a, v0), (b, v0), (b, v1), (a, v1)]) for x, y in zip(p, q)):
            raise ValueError(f"{where}: face {idx} doesn't draw an upright piece of the panel")
        return (u0, v0, u1, v1), mirrored

    def panel_quads(self, path, attr, transparent, pieces, where):
        """A panel picture's quads: each piece's of it on its face, through a texture of that piece (none
        where the piece is wholly see-through)."""
        from PIL import Image   # only here: a level without mips needs no Pillow
        image = Image.open(path).convert("RGBA")
        w, h = image.size
        quads = []
        for idx, frac, mirrored in pieces:
            box = [frac[0] * w, frac[1] * h, frac[2] * w, frac[3] * h]
            if any(abs(x - round(x)) > 0.05 for x in box):
                raise ValueError(f"{where}: {os.path.basename(path)} doesn't split into the panel's faces' pieces")
            box = [round(x) for x in box]
            piece = image.crop(box)
            if piece.getchannel("A").getbbox() is None:
                continue
            pw, ph = piece.size
            pixels, colors = diet.quantize(pw, ph, piece.tobytes())
            flags = self.diet_texture(pixels, colors, pw, ph, transparent, attr)
            if mirrored:
                entry = self.textures.mirrored(flags & FACE_TEXTURE_MAX)
                if entry > FACE_TEXTURE_MAX:
                    raise ValueError("texture index does not fit the face flags")
                flags = (flags & ~FACE_TEXTURE_MAX) | entry
            quads.append((flags, idx))
        return quads

    # --- distant dead bodies (tools/diet.py far_body) -----------------------

    def far_bodies(self):
        """Each placed animal's death poses' distant versions (diet.ANIMALS "far"), as [(the animation a body
        rests in, its record, the distance it is drawn from in units)]: for each of the model's animations whose
        end makes its item inactive (ANIM_KILL), the one it goes on to and its frame there. DIET=0: none."""
        lvl, out = self.lvl, []
        if os.environ.get("DIET") == "0":
            return out
        placed = {it["type"] for it in lvl.items}
        names = {v: k for k, v in ITEM.items()}
        for m in lvl.models:
            spec = diet.ANIMALS.get(names.get(m["type"], ""), {}).get("far")
            if not spec or m["type"] not in placed:
                continue
            rests = []
            for ai in diet.model_anims(lvl, m):
                a = lvl.anims[ai]
                if any(c[0] == ANIM_KILL for c in anim_commands(lvl.commands, a)) and \
                        (a["next_anim"], a["next_frame"]) not in rests:
                    rests.append((a["next_anim"], a["next_frame"]))
            for anim, frame in rests:
                body = diet.far_body(lvl, m, self.meshes, spec, anim, frame)
                quads = [self.mesh_quad(mi, ftype, flags, tuple(c)) for mi, ftype, flags, c in body["quads"]]
                vs = body["vertices"]
                centre = [(min(v[q] for v in vs) + max(v[q] for v in vs)) // 2 for q in range(3)]
                radius = int(max(math.dist(v, centre) for v in vs)) + 1
                rec = Out()
                write_mesh_record(rec, f"model {m['type']}'s distant body {anim}", centre, radius, vs,
                                  body["normals"], None, quads, [])
                out.append((anim, bytes(rec.b), spec["from"] * 1024))
        return out

    # --- the save crystal (tools/crystalart.py) ---------------------------

    def crystal_art(self):
        """The crystal's picture, and a texture for each of its triangles that
        the game fills from it as it plays; None for a level without one, or
        with CRYSTAL_ART=0 in the environment."""
        lvl = self.lvl
        model = next((m for m in lvl.models if m["type"] == ITEM["CRYSTAL"]), None)
        if model is None or os.environ.get("CRYSTAL_ART") == "0":
            return None
        mesh = self.meshes[model["start"]]
        tris = [idx for _, idx, _ in mesh.faces if len(idx) == 3]
        if not mesh.normals or len(tris) != len(mesh.faces) or len(tris) > CRYSTAL_FACES_MAX:
            raise ValueError(f"the crystal's mesh: {len(mesh.faces)} faces, {len(tris)} triangles, "
                             f"{'with' if mesh.normals else 'no'} normals")
        art = crystalart.bake(lvl, self.textures.sources, os.environ.get("CRYSTAL_PNG"))
        if art is None:
            return None
        textures = self.textures.dynamic(art[0][2], CRYSTAL_FACE, CRYSTAL_FACE, len(tris), TEX_ATTR_UNLIT)
        return {"mesh": model["start"], "textures": textures, "triangles": tris, "rings": art,
                "normals": [[max(-127, min(127, c >> 7)) for c in n] for n in mesh.normals]}

    def crystal_record(self, mesh):
        """The crystal's mesh with each triangle on its own texture, drawn as a
        quad v0 v1 v2 v2 (TRIANGLE_PLAIN: its edges the triangle's own, where
        the mesh triangles' parallelogram would stop rows in steps a texel
        wide), as crystalShine fills it."""
        tris = [((FACE_TYPE_FT << FACE_TYPE_SHIFT) | tex, idx, TRIANGLE_PLAIN)
                for tex, idx in zip(self.crystal["textures"], self.crystal["triangles"])]
        out = Out()
        write_mesh_record(out, "the crystal", mesh.center, mesh.radius, mesh.vertices, mesh.normals, None, [], tris)
        return bytes(out.b)

    def crystal_rings(self, data):
        """The packed level with each crystal's ring after it, two texels a
        byte (the game keeps them in low work RAM with the level, and unpacks
        the nearest crystal's: saturn/render.cpp crystalNearest); in
        CRYSTAL_RINGS_HIGH's levels they go after the crystal's section
        instead."""
        c = self.crystal
        if not c:
            return data
        c["packed"] = b"".join(bytes((texels[k] << 4) | texels[k + 1] for k in range(0, len(texels), 2))
                               for _, texels, _ in c["rings"])
        if self.lvl.name in CRYSTAL_RINGS_HIGH:
            return data
        data += bytes(-len(data) % 16)
        c["rings_at"] = len(data)
        return data + c["packed"]

    def crystal_section(self, index, data):
        """What the game reads of the crystal (renderer/types.h CrystalArt),
        from the packed level's texture entries (where drop_unread left them);
        index: each level mesh's record. Empty without one."""
        c = self.crystal
        if not c:
            return b""
        counts = struct.unpack_from(">I14H", data, 0)[1:]
        offsets = struct.unpack_from(">35I", data, 32)
        srca = [struct.unpack_from(">H", data, offsets[15] + 16 * t)[0] << 3 for t in c["textures"]]
        face = CRYSTAL_FACE * CRYSTAL_FACE // 2
        if max(c["textures"]) >= counts[8] or any(a != srca[0] + k * face for k, a in enumerate(srca)):
            raise ValueError("the crystal's textures aren't side by side")
        out = b"".join(struct.pack(">4B", *t, 0) for t in c["triangles"])
        out += b"".join(struct.pack(">4b", *n, 0) for n in c["normals"])
        for item, _, colours in c["rings"]:
            out += struct.pack(">3i16H", item["x"], item["y"], item["z"], *colours)
        rings = c.get("rings_at")
        if rings is None:       # in the store, from the section's start
            rings = CRYSTAL_RINGS_IN_STORE | (16 + len(out))
            out += c["packed"]
        return struct.pack(">H6BII", index[c["mesh"]], len(c["triangles"]), len(c["normals"]), CRYSTAL_FACE,
                           len(c["rings"]), crystalart.WIDTH, crystalart.HEIGHT, srca[0], rings) + out

    # --- the diet (tools/diet.py) -----------------------------------------

    def diet(self):
        """The simplified meshes the renderer draws instead of the originals:
        {original index: DietMesh}; collision keeps the originals' spheres.
        The joints it holds still to
        self.still ({model type: joints}). DIET=0 in the environment packs
        none."""
        self.still = {}
        if os.environ.get("DIET") == "0":
            return {}
        out, self.still = diet.level_diet(self.lvl, self.meshes,
                                          lambda t: next((n for n, v in ITEM.items() if v == t), ""))
        return out

    def diet_texture(self, pixels, colors, w, h, transparent, attr=0):
        """The face flags of a texture made for the diet, once per texture."""
        key = (bytes(pixels), tuple(colors), w, h, transparent, attr)
        if key not in self.diet_textures:
            index = self.textures.custom(pixels, colors, w, h, attr | (TEX_ATTR_AKILL if transparent else 0))
            if index > FACE_TEXTURE_MAX:
                raise ValueError("texture index does not fit the face flags")
            face_type = FACE_TYPE_FTA if transparent else FACE_TYPE_FT
            self.diet_textures[key] = (face_type << FACE_TYPE_SHIFT) | index
        return self.diet_textures[key]

    def diet_quad(self, face):
        """A merged quad of the diet (diet.merge_tiles): its texture made from
        its tiles' image and its corners; a texture twice as tall as wide,
        transposed and drawn flipped, its corners taken round by one (as
        turned object textures are), so that VDP1 draws its long side's
        lines."""
        from PIL import Image   # only here: packing a level without the diet's quads needs no Pillow
        w, h, rgba = face["image"]
        corners = tuple(face["c"])
        if (h >= 2 * w or face.get("turn")) and h % 8 == 0:
            image = Image.frombytes("RGBA", (w, h), rgba).transpose(Image.TRANSPOSE)
            w, h, rgba = h, w, image.tobytes()
            corners = (corners[3], corners[0], corners[1], corners[2])
            turned = TEX_ATTR_FLIP_H
        else:
            turned = 0
        pixels, colors = diet.quantize(w, h, rgba)
        flags = self.diet_texture(pixels, colors, w, h, face["transp"])
        if turned:
            index = flags & FACE_TEXTURE_MAX
            self.textures.entries[index][3] |= turned
        return flags, corners

    def diet_card(self, card):
        """A card's face flags: its texture, which runs along it from its
        first end, drawn flipped top to bottom (its first row on the side of
        the line the renderer's corner A goes, renderer/faces.h, which is
        the side opposite the one tools/diet.py bakes it for)."""
        texture = card["texture"]
        if texture[0] == "image":
            (w, h, rgba), transparent = texture[1:]
            pixels, colors = diet.quantize(w, h, rgba)
        else:
            _, w, h, texels, colors, transparent = texture
            pixels = bytes((texels[i] << 4) | texels[i + 1] for i in range(0, len(texels), 2))
        return self.diet_texture(pixels, colors, w, h, transparent, TEX_ATTR_FLIP_V)

    def diet_mesh(self, dm):
        """A DietMesh in the game's layout (write_mesh_record): its cards after
        its triangles, each card's four vertices last (its ends, then copies
        of the second and the first), lit as its ends are. A mesh the diet
        empties (a joint it holds still, merged into its parent's) keeps one
        vertex and no faces: the renderer draws a mesh for every joint. A
        corner on its parent's vertex k is its vertex count + k."""
        count = dm.vertex_count()
        quads, tris = [], []
        for f in dm.faces:
            if isinstance(f, dict):
                quads.append(self.diet_quad(f))
                continue
            ftype, idx, flags, src, _ = f
            idx = tuple(i if i >= 0 else count - 1 - i for i in idx)
            if len(idx) == 4:
                quads.append(self.mesh_quad(src, ftype, flags, idx))
            else:
                tris.append(self.mesh_triangle(src, ftype, flags, idx))
        vertices = [list(v) for v in dm.vertices]
        normals = [list(n) for n in dm.normals] if dm.normals is not None else None
        intensities = list(dm.intensities) if dm.intensities is not None else None
        cards = []
        for c in dm.cards:
            for end in (1, 2, 2, 1):
                vertices.append([round(q) for q in (c["e0"] if end == 1 else c["e1"])])
                if c["light"][0] == "normals":
                    n = c["light"][end] or [0, 0, 0]
                    normals.append([round(16384 * diet.CARD_LIGHT * q) for q in n])
                else:
                    intensities.append(round(c["light"][end]))
            half = round(c["half"])
            if not 0 < half <= diet.CARD_HALF_MAX:
                raise ValueError(f"a card {half} units wide either side")
            length = round(diet.norm(diet.sub(c["e1"], c["e0"]))) if c.get("facing") else 0
            if length > 2 * diet.CARD_HALF_MAX:
                raise ValueError(f"a facing card {length} units long")
            cards.append((half, self.diet_card(c), length))
        if not vertices:
            vertices.append([0, 0, 0])
            if normals is not None:
                normals.append([0, 0, 0])
            if intensities is not None:
                intensities.append(0)
        out = Out()
        write_mesh_record(out, "a diet mesh", dm.center, dm.radius, vertices, normals, intensities, quads, tris,
                          cards, facepack.MESH_NEAR_CUT * 4 if dm.near_cut else dm.back, dm.seam_reach)
        return bytes(out.b)

    # --- animation -------------------------------------------------------

    def frames_pc_order(self):
        """Saturn stores each joint's two rotation words swapped relative to PC,
        which is the order the core decodes. Frames are consecutive and sized
        by their own joint count (word 9)."""
        f = list(self.lvl.frames)
        pos = 0
        while pos < len(f):
            count = f[pos + 9]
            for j in range(count):
                i = pos + 10 + j * 2
                f[i], f[i + 1] = f[i + 1], f[i]
            pos += 10 + 2 * count
        return f

    def node_flags(self):
        """The nodes' flags: the heads' extra angles; the joints the diet
        holds still (their node's, joint - 1), neither turned nor drawn, so
        taking no extra angle and the only model on their nodes."""
        nodes = list(self.lvl.nodes)
        if any(f & NODE_FLAG_STILL for f in nodes[0::4]):
            raise ValueError("a node's flags take NODE_FLAG_STILL already")
        for m in self.lvl.models:
            for name, joints in HEAD_JOINTS.items():
                if m["type"] == ITEM[name]:
                    for joint, mask in joints:
                        nodes[m["node"] + joint * 4] |= mask
        for m in self.lvl.models:
            for j in self.still.get(m["type"], ()):
                at = m["node"] + (j - 1) * 4
                if nodes[at] & NODE_FLAG_ROTS:
                    raise ValueError(f"model {m['type']} joint {j} is held still but takes an extra angle")
                if any(o is not m and o["count"] > 1 and o["node"] <= at < o["node"] + (o["count"] - 1) * 4
                       for o in self.lvl.models):
                    raise ValueError(f"model {m['type']} joint {j} is held still on nodes another shares")
                nodes[at] |= NODE_FLAG_STILL
        return nodes

    # --- level -----------------------------------------------------------

    def pack(self):
        lvl = self.lvl
        out = Out()
        out.raw(bytes(172))     # header, written last

        water_art = out.align4()
        out.raw(getattr(lvl, "water_art", bytes(4)))

        rooms = self.write_rooms(out)
        self.view_faces = viewfaces.section(lvl)
        shared = self.textures.share_see_through(lvl.anim_ranges)
        if shared:
            print(f"{lvl.name}: animated room textures {', '.join(shared)} see-through in every frame")

        # and a word of no type after the last: a floor tilt ending a sector's
        # data is followed by a look at the word after it for a ceiling tilt
        # (retail's GetCeiling, 060109d4, as the PC's); past the level's last
        # entry retail's memory holds a pointer's top half, never a tilt
        floors = out.align4()
        out.pack(f"{len(lvl.floors) + 1}H", *lvl.floors, 0)

        simplified = self.diet()
        self.turn_textures(simplified)
        self.records = self.mesh_records(simplified)
        self.far = self.far_bodies()

        # the game's own table: each mesh's collision sphere (common.h Mesh's
        # first fields), once for the indices sharing it
        mesh_base = out.align4()
        mesh_offsets = []
        written = {}
        for src_offset, mesh in zip(lvl.mesh_offsets, self.meshes):
            if src_offset not in written:
                written[src_offset] = out.pos() - mesh_base
                out.pack("4h", *mesh.center, mesh.radius)
            mesh_offsets.append(written[src_offset])

        mesh_offsets_pos = out.align4()
        out.pack(f"{len(mesh_offsets)}i", *mesh_offsets)

        anims = out.align4()
        for a in lvl.anims:
            out.pack("I2BH2i8H", a["frame_offset"], a["frame_rate"], a["frame_size"], a["state"],
                     s32(a["speed"]), s32(a["accel"]), a["frame_begin"], a["frame_end"],
                     a["next_anim"], a["next_frame"], a["states_count"], a["states_start"],
                     a["commands_count"], a["commands_start"])

        states = out.align4()
        for state, count, start in lvl.states:
            out.pack("2BH", state, count, start)

        ranges = out.align4()
        for r in lvl.ranges:
            out.pack("4H", *r)

        commands = out.align4()
        out.pack(f"{len(lvl.commands)}h", *lvl.commands)

        nodes = out.align4()
        n = self.node_flags()
        for i in range(0, len(n), 4):
            out.pack("3hH", n[i + 1], n[i + 2], n[i + 3], n[i])

        frames = out.align4()
        f = self.frames_pc_order()
        out.pack(f"{len(f)}H", *f)

        models = out.align4()
        for m in lvl.models:
            out.pack("BbHHH", m["type"], m["count"], m["start"], m["node"] // 4, m["anim"])

        static_meshes = out.align4()
        for s in lvl.static_meshes:
            vb = s["vbox"]
            cx, cy, cz = (vb[0] + vb[1]) >> 1, (vb[2] + vb[3]) >> 1, (vb[4] + vb[5]) >> 1
            dx, dy, dz = (vb[1] - vb[0]) >> 1, (vb[3] - vb[2]) >> 1, (vb[5] - vb[4]) >> 1
            radius = int(math.sqrt(dx * dx + dy * dy + dz * dz))
            out.pack("2HI", s["id"], s["mesh"], s["flags"])
            out.pack("2I", ((cx & 0xFFFF) << 16) | (cy & 0xFFFF), ((cz & 0xFFFF) << 16) | (radius & 0xFFFF))
            out.pack("6h", *vb)
            out.pack("6h", *s["cbox"])

        textures = out.align4()
        if self.ps1_art or BASE_LIGHT is not None:
            self.textures.ps1_art(self.ps1_art)
        if crunch_lab():
            self.textures.room_art()
        self.textures.wet_red()
        if self.object_art:
            self.textures.object_art()
        self.textures.drop_unread()
        out.raw(self.textures.pack())
        textures_count = len(self.textures.entries)

        sprites = out.align4()
        spr_base = VRAM_TEX_BASE + self.textures.spr_off
        for s in lvl.sprite_textures:
            out.pack("4H4h", (spr_base + s["tile"] * 8) >> 3, (spr_base + s["clut"] * 8) >> 3,
                     ((s["w"] // 8) << 8) | s["h"], TEX_ATTR_AKILL | s.get("attr", 0), s["l"], s["t"], s["r"], s["b"])

        sprite_sequences = out.align4()
        for stype, count, start in lvl.sprite_sequences:
            out.pack("2HhH", stype, 0, -count, start)

        cameras = out.align4()
        for c in lvl.cameras:
            out.pack("3ihH", *c)

        sound_sources = out.align4()
        for s in lvl.sound_sources:
            out.pack("3i2H", *s)

        boxes = out.align4()
        for min_z, max_z, min_x, max_x, floor, overlap in lvl.boxes:
            out.pack("4BhH", min_z // 1024, (max_z + 1) // 1024, min_x // 1024, (max_x + 1) // 1024,
                     floor, overlap)

        overlaps = out.align4()
        out.pack(f"{len(lvl.overlaps)}H", *lvl.overlaps)

        zones = []
        for flipped in (False, True):
            for tag in ("GND_ZONE", "GND_ZON2", "FLY_ZONE"):
                zones.append(out.align4())
                z = lvl.zones[(tag, flipped)]
                out.pack(f"{len(z)}H", *z)

        anim_tex = out.align4()
        out.pack("h", len(lvl.anim_ranges))
        for first, last in lvl.anim_ranges:
            out.pack("h", last - first)
            for t in range(first, last + 1):
                out.pack("H", t)

        items = out.align4()
        for it in lvl.items:
            room = lvl.rooms[it["room"]]
            if it["flags"] & ~0x3F1F:
                raise ValueError(f"item flags 0x{it['flags']:X}")
            intensity = 0 if it["intensity"] < 0 else it["intensity"] >> 5
            out.pack("2B3hHH", it["type"], it["room"], it["x"] - room.x, it["y"], it["z"] - room.z,
                     intensity, it["flags"] | (quadrant(it["rotation"]) << 14))

        camera_frames = out.align4()
        for frame in lvl.camera_frames:
            out.pack("8h", *frame)

        palette = out.align4()
        colors = self.palette + [0] * (256 - len(self.palette))
        out.pack("256H", *colors)

        sound_map = out.align4()
        out.pack(f"{len(lvl.sound_map)}h", *lvl.sound_map)

        sound_infos = out.align4()
        for info in lvl.sound_infos:
            out.pack("4H", *info)

        # the samples in the .SFX file: offsets with their formats, lengths
        sound_offsets = out.align4()
        self.sfx, offsets = self.sounds.build()
        out.pack(f"{len(offsets)}I", *offsets)

        header = struct.pack(">I14H", 0x53415431,     # 'SAT1'
            0, len(lvl.rooms), len(lvl.models), len(lvl.mesh_offsets), len(lvl.static_meshes),
            len(lvl.sprite_sequences), len(lvl.sound_sources), len(lvl.boxes), textures_count,
            len(lvl.sprite_textures), len(lvl.items), len(lvl.cameras), len(lvl.camera_frames), len(offsets) // 2)
        header += struct.pack(">35I",
            palette, 0, water_art, rooms, floors, mesh_base, mesh_offsets_pos, anims, states, ranges,
            commands, nodes, frames, models, static_meshes, textures, sprites, sprite_sequences,
            cameras, sound_sources, boxes, overlaps, *zones, anim_tex, items,
            camera_frames, sound_map, sound_infos, 0, sound_offsets)
        assert len(header) == 172
        out.b[0:172] = header
        return bytes(out.b)


MIP_DIFFUSION = 0.75    # how much of each texel's colour error its neighbours take


def transposed(src, w, h):
    """The w x h 4-bit texture src transposed, h x w: texel (x, y) to (y, x)."""
    texel = [(src[i >> 1] >> (4 if i & 1 == 0 else 0)) & 15 for i in range(w * h)]
    out = bytearray(w * h // 2)
    for x in range(w):
        for y in range(h):
            i = x * h + y
            out[i >> 1] |= texel[y * w + x] << (4 if i & 1 == 0 else 0)
    return bytes(out)


def mip_texture(pixels, w, h, colors, transparent, factor):
    """A w x h 4-bit texture (two texels a byte, the left one high) reduced
    'factor' times each way: each texel the mean of the block it covers,
    drawn in the texture's 16 colours with the error diffused (Floyd-Steinberg,
    serpentine), so the reduced texture keeps the full one's tones. With
    'transparent', colour 0 is see-through: a texel is when most of its block
    is, and no other texel takes colour 0."""
    return mip_textures([(pixels, colors, transparent, w, h, factor)])[0]


def mip_textures(jobs):
    """mip_texture for many textures at once, (pixels, colours, transparent, w, h, factor) each: the
    texels of each taken in the same order, its arithmetic the same to the bit (the squares by the C
    library's pow(), as Python's ** takes them; the nearest colour the first of equals). The order a
    texture's texels are taken in rests on its reduced width alone, so those as wide go together."""
    out = [None] * len(jobs)
    for ow in sorted({w // factor for _, _, _, w, _, factor in jobs}):
        group = [i for i, (_, _, _, w, _, factor) in enumerate(jobs) if w // factor == ow]
        oh = max(jobs[i][4] // jobs[i][5] for i in group)
        n = len(group)
        mean = np.zeros((n, oh, ow, 3))
        drawn = np.zeros((n, oh, ow), bool)     # else see-through, or past the texture's last line
        for (w, h, factor), members in _by_size([(k, jobs[i]) for k, i in enumerate(group)]).items():
            pixels = [jobs[group[k]][0] for k in members]
            texels = np.empty((len(members), h, w), np.int64)
            for j, px in enumerate(pixels):
                b = np.frombuffer(bytes(px[:w * h // 2]), np.uint8).reshape(h, w // 2)
                texels[j, :, 0::2] = b >> 4
                texels[j, :, 1::2] = b & 15
            rgb = np.array([_rgb_channels(jobs[group[k]][1]) for k in members], np.int64)
            see = np.array([bool(jobs[group[k]][2]) for k in members])
            blocks = texels.reshape(len(members), h // factor, factor, ow, factor).transpose(0, 1, 3, 2, 4)
            blocks = blocks.reshape(len(members), h // factor, ow, factor * factor)
            opaque = ~(see[:, None, None, None] & (blocks == 0))
            count = opaque.sum(axis=3)
            sums = np.where(opaque[..., None], rgb[np.arange(len(members))[:, None, None, None], blocks], 0).sum(axis=3)
            mean[members, :h // factor] = sums / np.maximum(count, 1)[..., None]
            drawn[members, :h // factor] = count * 2 >= factor * factor
        shades = np.array([_rgb_channels(jobs[i][1]) for i in group], np.float64)     # n x 16 x 3
        see = np.array([bool(jobs[i][2]) for i in group])
        closed = np.where(np.arange(16)[None, :] == 0, see[:, None], False)           # colour 0 not a choice
        two = np.full((n, 16), 2.0)
        err = np.zeros((n, oh + 1, ow + 2, 3))
        picked = np.zeros((n, oh, ow), np.int64)
        every = np.arange(n)
        for y in range(oh):
            xs = range(ow) if y % 2 == 0 else range(ow - 1, -1, -1)
            step = 1 if y % 2 == 0 else -1
            spread = ((step, 0, 7), (-step, 1, 3), (0, 1, 5), (step, 1, 1))
            for x in xs:
                on = drawn[:, y, x]
                if not on.any():
                    continue
                want = mean[:, y, x] + err[:, y, x + 1]
                d = shades - want[:, None, :]
                # The squares as x * x, 8 times quicker than pow(), and a few units in the last place off
                # it at most: they pick the colour pow()'s would unless the nearest two are within that,
                # and those few textures are weighed again by pow().
                far = np.where(closed, np.inf, (3 * (d[..., 0] * d[..., 0]) + 4 * (d[..., 1] * d[..., 1])) +
                               2 * (d[..., 2] * d[..., 2]))
                best = far.argmin(axis=1)
                least = far[every, best][:, None]
                close = np.flatnonzero((far - least <= 1e-12 * (least + 1)).sum(axis=1) > 1)
                if len(close):
                    dc, tc = d[close], two[close]
                    exact = (3 * np.power(dc[..., 0], tc) + 4 * np.power(dc[..., 1], tc)) + 2 * np.power(dc[..., 2], tc)
                    best[close] = np.where(closed[close], np.inf, exact).argmin(axis=1)
                picked[:, y, x] = np.where(on, best, 0)
                # the error on to the neighbours, none from a texel not drawn (adding 0.0 to what it
                # adds to changes nothing but a zero's sign, and that is only ever added to a mean)
                e = np.where(on[:, None], (want - shades[every, best]) * MIP_DIFFUSION, 0.0)
                for dx, dy, wgt in spread:
                    err[:, y + dy, x + 1 + dx] += e * wgt / 16
        packed = (picked[:, :, 0::2] << 4) | picked[:, :, 1::2]
        for k, i in enumerate(group):
            out[i] = bytes(packed[k, :jobs[i][4] // jobs[i][5]].astype(np.uint8).ravel())
    return out


def _by_size(jobs):
    """(w, h, factor) -> the places in jobs ((place, job) each) of the jobs of that size."""
    out = {}
    for k, (_, _, _, w, h, factor) in jobs:
        out.setdefault((w, h, factor), []).append(k)
    return out


def _rgb_channels(colors):
    return [(c & 31, (c >> 5) & 31, (c >> 10) & 31) for c in colors]


def whole_texture(sub, t):
    """Texture t's full-res texels from the set as the level holds it (quadrants), as one picture."""
    offset, w, h = t["sub"][0] * 8, t["w"], t["h"]
    row = w // 2
    out = bytearray(row * 2 * h * 2)
    for q, (ox, oy) in enumerate(((0, 0), (1, 0), (1, 1), (0, 1))):
        for r in range(h):
            src = offset + q * row * h + r * row
            dst = (oy * h + r) * row * 2 + ox * row
            out[dst:dst + row] = sub[src:src + row]
    return bytes(out)


def whole_textures(lvl):
    """The full-res set with each texture's four quadrants (clockwise from top
    left, as ROOMTSUB holds them) put together into one."""
    out = bytearray(lvl.room_tex_sub)
    done = set()
    for t in lvl.room_textures:
        offset, w, h = t["sub"][0] * 8, t["w"], t["h"]
        if offset in done:
            continue
        done.add(offset)
        row = w // 2
        quad = row * h
        for q, (ox, oy) in enumerate(((0, 0), (1, 0), (1, 1), (0, 1))):
            for r in range(h):
                src = offset + q * quad + r * row
                dst = offset + (oy * h + r) * row * 2 + ox * row
                out[dst:dst + row] = lvl.room_tex_sub[src:src + row]
    return bytes(out)


def s32(v):
    return v - 0x100000000 if v >= 0x80000000 else v


def borrow_title_glyphs(lvl, data_dir):
    """The levels' fonts stop short of the passport's arrow glyphs ($l, $m),
    which only TITLE has: copy the missing ones in. The font's sprites must be
    contiguous, so the sequence moves to the end, as a copy of the level's
    glyphs followed by the borrowed ones."""
    seq = next((i for i, s in enumerate(lvl.sprite_sequences) if s[0] == ITEM["GLYPHS"]), None)
    if seq is None or lvl.name == "TITLE":
        return
    title = trsat.load(data_dir, "TITLE")
    _, count, start = lvl.sprite_sequences[seq]
    _, title_count, title_start = next(s for s in title.sprite_sequences if s[0] == ITEM["GLYPHS"])
    if count >= title_count:
        return

    new_start = len(lvl.sprite_textures)
    lvl.sprite_textures += [dict(s) for s in lvl.sprite_textures[start:start + count]]
    data = bytearray(lvl.sprite_tex_data)
    data += bytes(-len(data) % 8)
    for s in title.sprite_textures[title_start + count:title_start + title_count]:
        tile = title.sprite_tex_data[s["tile"] * 8:s["tile"] * 8 + s["w"] * s["h"] // 2]  # 4-bit pixels
        clut = title.sprite_tex_data[s["clut"] * 8:s["clut"] * 8 + 32]
        lvl.sprite_textures.append(dict(s, tile=len(data) // 8, clut=(len(data) + len(tile)) // 8))
        data += tile + clut
    lvl.sprite_tex_data = bytes(data)
    lvl.sprite_sequences[seq] = (ITEM["GLYPHS"], title_count, new_start)


def read_camera_frames(lvl, data_dir):
    """A cutscene's camera path, CINDATA/<level>.CIN: a frame count, then per
    frame the target, the position, fov and roll as 16-bit values. Unlike the
    rest of the disc, these files are little-endian."""
    lvl.camera_frames = []
    path = os.path.join(data_dir, "..", "CINDATA", lvl.name + ".CIN")
    if not os.path.exists(path):
        return
    data = open(path, "rb").read()
    count = struct.unpack_from("<H", data)[0]
    if len(data) != 2 + count * 16:
        raise ValueError(f"{path}: {len(data)} bytes for {count} frames")
    lvl.camera_frames = [struct.unpack_from("<8h", data, 2 + i * 16) for i in range(count)]


def move_lara(lvl, room_index, sector=None):
    room = lvl.rooms[room_index]
    best = None
    for sx in range(1, room.x_sectors - 1):
        for sz in range(1, room.z_sectors - 1):
            if sector and (sx, sz) != sector:
                continue
            _, box, below, floor, _, _ = room.sectors[sx * room.z_sectors + sz]
            if box == 0xFFFF or below != 0xFF or floor == -127:
                continue
            d = (sx - room.x_sectors / 2) ** 2 + (sz - room.z_sectors / 2) ** 2
            if best is None or d < best[0]:
                best = (d, sx, sz, floor)
    if best is None:
        raise ValueError(f"room {room_index}: no walkable sector")
    _, sx, sz, floor = best
    lara = next(it for it in lvl.items if it["type"] == ITEM["LARA"])
    lara.update(room=room_index, x=room.x + sx * 1024 + 512, y=floor * 256, z=room.z + sz * 1024 + 512)


def start_trigger(lvl, items, flips, at=None, end=False):
    """A trigger on Lara's sector, or at (room, x, z), activating items, every
    mask bit set, as the level's floor triggers have it, turning flip maps on,
    and ending the level."""
    lara = next(it for it in lvl.items if it["type"] == ITEM["LARA"])
    room_index, x, z = at or (lara["room"], lara["x"], lara["z"])
    room = lvl.rooms[room_index]
    index = (x - room.x) // 1024 * room.z_sectors + (z - room.z) // 1024
    sector = room.sectors[index]
    own = []        # the sector's portal and slopes, kept before the trigger, which takes its own one's place
    place = sector[0]
    while place and lvl.floors[place] & 0x1F in (1, 2, 3) and not (own and own[-2] & 0x8000):
        own += lvl.floors[place:place + 2]
        place += 2
    if own:
        own[-2] &= 0x7FFF
    words = [0x8004, 0x3E00] + [i & 0x3FF for i in items]     # trigger (ACTIVATE), its mask
    words += [3 << 10 | f for f in flips]                       # FLIP: the mask above completes it
    if end:
        words.append(7 << 10)                                   # END
    words[-1] |= 0x8000
    room.sectors[index] = (len(lvl.floors),) + sector[1:]
    lvl.floors += own + words


# With PS1_LIGHTING=1 every colour is held as the PlayStation draws it under a vertex colour of
# BASE_LIGHT (128: unchanged): 8 x the game's PS1_BASE, the light that adds nothing there
BASE_LIGHT = 104 if os.environ.get("PS1_LIGHTING") == "1" else None


def ps1_light(lvl, psx):
    """PS1_LIGHTING=1: the rooms' vertex light from the PlayStation's level, which holds it in 256
    levels: the Saturn's 32 are those with their low 3 bits cut off, and take the nearest instead."""
    changed = total = other = 0
    for room, theirs in zip(lvl.rooms, psx.rooms):
        if len(room.vertices) != len(theirs.vertices) or any(a[:3] != b[:3] for a, b in zip(room.vertices, theirs.vertices)):
            other += len(room.vertices)     # a room built otherwise on the Saturn: its own light stays
            continue
        for i, (v, t) in enumerate(zip(room.vertices, theirs.vertices)):
            if v[3] & 31 != t[3] >> 3:     # lit otherwise on the Saturn: its own stays
                other += 1
                continue
            k = min(31, (t[3] + 4) >> 3)
            changed += k != v[3] & 31
            total += 1
            room.vertices[i] = (*v[:3], (v[3] & 0x8000) | k << 10 | k << 5 | k)
    print(f"{lvl.name}: {changed} of {total} room vertices a level brighter by the PlayStation's light; "
          f"{other} lit otherwise on the Saturn keep theirs")


def ps1_objects(lvl, psx):
    """The objects', sprites' and inventory items' colour tables the PlayStation's (tools/ps1art.py;
    psx None: the Saturn's own), and at the base light."""
    ps1 = ps1art.textures_of(psx) if psx else None
    groups = []
    for t in lvl.object_textures:
        tiles = [t["tile"]] * (t["tile"] != 1) + [v for v in t["sub"] if v != 1]
        groups.append([(tile * 8, t["w"], t["h"], ((t["clut"] + tile) & 0xFFFF) * 8, k > 0 or t["tile"] == 1)
                       for k, tile in enumerate(tiles)])
    if ps1:
        there, clear, trimmed = ps1art.object_faces_there(lvl, psx)
        there = [there[i].most_common(1)[0][0] if i in there else None for i in range(len(groups))]
        lvl.object_tex_data, objects = ps1art.recolour(ps1, lvl.object_tex_data, groups, (psx, there, clear, trimmed))
    object_groups = groups
    groups = [[(t["tile"] * 8, t["w"], t["h"], ((t["clut"] + t["tile"]) & 0xFFFF) * 8, False)] for t in lvl.item_textures]
    if ps1:
        lvl.item_tex_data, items = ps1art.recolour(ps1, lvl.item_tex_data, groups)
    item_groups = groups
    groups = [[(t["tile"] * 8, t["w"], t["h"], t["clut"] * 8, False)] for t in lvl.sprite_textures]
    if ps1:
        lvl.sprite_tex_data, sprites = ps1art.recolour(ps1, lvl.sprite_tex_data, groups)
    # (a kind of item stored for the light it stands in)
    held = itemtables.tables(lvl) if ps1 and BASE_LIGHT is not None else {}
    lvl.object_tex_data = itemtables.store(lvl.object_tex_data, held)
    lvl.object_tex_data = ps1art.lit_tables(lvl.object_tex_data, {tile[3] for g in object_groups for tile in g} - set(held), BASE_LIGHT)
    lvl.item_tex_data = ps1art.lit_tables(lvl.item_tex_data, [tile[3] for g in item_groups for tile in g], BASE_LIGHT)
    lvl.sprite_tex_data = ps1art.lit_tables(lvl.sprite_tex_data, [tile[3] for g in groups for tile in g], BASE_LIGHT)
    if ps1:
        print(f"{lvl.name}: colour tables the PlayStation's by picture: objects {objects[0]} of {objects[1]} tiles, "
              f"inventory items {items[0]} of {items[1]}, sprites {sprites[0]} of {sprites[1]}; the rest by colour")


ANIM_ARGS = {1: 3, 2: 2, 5: 2, 6: 2}     # an animation command's arguments by its op
ANIM_KILL = 4                           # the command that makes the item inactive at its animation's end
ANIM_SOUND = 5


def anim_commands(commands, anim):
    """An animation's commands, each (op, args...)."""
    out, k = [], anim["commands_start"]
    for _ in range(anim["commands_count"]):
        op = commands[k]
        n = ANIM_ARGS.get(op, 0)
        out.append((op,) + tuple(commands[k + 1:k + 1 + n]))
        k += 1 + n
    return out


def model_anims(lvl):
    """{object type: its animations' indices}"""
    starts = sorted({m["anim"] for m in lvl.models if m["anim"] != 0xFFFF}) + [len(lvl.anims)]
    return {m["type"]: range(m["anim"], min(x for x in starts if x > m["anim"]))
            for m in lvl.models if m["anim"] != 0xFFFF}


def ps1_sounds(lvl, ps1):
    """The sound data the retail Saturn level lost, the PlayStation level's:
    its sound sources where they differ; each animation's sounds the
    Saturn's lacks (by object and the animation's place among its own,
    the frame counted from the animation's first, a sound the Saturn's
    animation plays already left as it has it); and the sounds the
    PlayStation's sound map has and the Saturn's doesn't, with their infos,
    their samples the PlayStation's (tools/sfx.py takes them by sound and
    variant). Prints what it took."""
    took = []
    if [tuple(s) for s in lvl.sound_sources] != [tuple(s) for s in ps1.sound_sources]:
        took.append(f"{len(ps1.sound_sources)} sound sources ({len(set(lvl.sound_sources))} distinct before)")
        lvl.sound_sources = [tuple(s) for s in ps1.sound_sources]

    added = {}
    ours, theirs = model_anims(lvl), model_anims(ps1)
    for t in sorted(set(ours) & set(theirs)):
        for i, j in zip(ours[t], theirs[t]):
            a, b = lvl.anims[i], ps1.anims[j]
            have = {c[2] & 0x3FFF for c in anim_commands(lvl.commands, a) if c[0] == ANIM_SOUND}
            new = [(ANIM_SOUND, c[1] - b["frame_begin"] + a["frame_begin"], c[2])
                   for c in anim_commands(ps1.commands, b) if c[0] == ANIM_SOUND and c[2] & 0x3FFF not in have]
            new = [c for c in new if c[1] <= a["frame_end"]]
            if new:
                added[i] = new
                for c in new:
                    took.append(f"object {t} animation {i - ours[t][0]} sound {c[2] & 0x3FFF}")
    if added:
        commands = []
        for i, a in enumerate(lvl.anims):
            cmds = anim_commands(lvl.commands, a) + added.get(i, [])
            a["commands_start"], a["commands_count"] = (len(commands), len(cmds)) if cmds else (0, 0)
            for c in cmds:
                commands += c
        lvl.commands = commands

    for sid, m in enumerate(ps1.sound_map):
        if m < 0 or (sid < len(lvl.sound_map) and lvl.sound_map[sid] >= 0):
            continue
        first, volume, chance, flags = ps1.sound_infos[m]
        if any(first + k >= len(ps1.samples) or len(ps1.samples[first + k]) < sfx.ADPCM_BLOCK
               for k in range((flags >> 2) & 15)):
            continue    # the PlayStation's has no sample for it either
        lvl.sound_map[sid] = len(lvl.sound_infos)
        lvl.sound_infos.append((len(lvl.samples), volume, chance, flags))
        for _ in range((flags >> 2) & 15):
            lvl.samples[len(lvl.samples)] = b""
        took.append(f"sound {sid}")
    if took:
        print(f"{lvl.name}: the PlayStation's " + ", ".join(took))


def switch_sounds(lvl):
    """A switch's animations play no sound of their own: Lara's play it (38
    down, 57 up on a wall switch, 61 on an underwater lever). Natla's Mines'
    wall switch and Atlantis' underwater levers are the only ones with sounds;
    with them each pull plays twice: 22 and 14 frames apart in the Mines on
    the Saturn's data, 2 and 3 on the PlayStation's (issue 400), 1 frame apart
    in Atlantis on both (issue 489). Prints what it dropped."""
    anims = model_anims(lvl)
    switch = {i for name in ("SWITCH", "SWITCH_WATER") for i in anims.get(ITEM[name], ())}
    gone = [c[2] & 0x3FFF for i in sorted(switch) for c in anim_commands(lvl.commands, lvl.anims[i])
            if c[0] == ANIM_SOUND]
    if not gone:
        return
    commands = []
    for i, a in enumerate(lvl.anims):
        cmds = [c for c in anim_commands(lvl.commands, a) if not (i in switch and c[0] == ANIM_SOUND)]
        a["commands_start"], a["commands_count"] = (len(commands), len(cmds)) if cmds else (0, 0)
        for c in cmds:
            commands += c
    lvl.commands = commands
    print(f"{lvl.name}: the switches' own sounds {gone} dropped, Lara's play them")


SND_MUTANT_DEATH = 171      # the game's for a winged mutant's, a centaur's and the torso's burst
SND_CENTAUR_DEATH = 172


def burst_sound(lvl):
    """Tihocan's centaurs burst with sound 172, the only one of the two its data has; the other levels' data has
    171 alone. The game asks for 171 everywhere, so where only 172 is, 171 is that one too (issue 477)."""
    if len(lvl.sound_map) > SND_CENTAUR_DEATH and lvl.sound_map[SND_MUTANT_DEATH] < 0 <= lvl.sound_map[SND_CENTAUR_DEATH]:
        lvl.sound_map[SND_MUTANT_DEATH] = lvl.sound_map[SND_CENTAUR_DEATH]
        print(f"{lvl.name}: sound {SND_MUTANT_DEATH} is its {SND_CENTAUR_DEATH}")


# Sounds that restart as they play again, the PlayStation's and the PC's setting where the Saturn's waits
# for the last to play out (issue 411, the user's call): the Uzis' fire, whose shots come faster than its
# sound ends, so that on the Saturn's a burst was heard as a shot now and then.
RESTART_SOUNDS = (43,)


def restart_sounds(lvl):
    """The sounds of RESTART_SOUNDS the level has: their mode (an info's flags' low two bits) restart."""
    for sid in RESTART_SOUNDS:
        m = lvl.sound_map[sid] if sid < len(lvl.sound_map) else -1
        if m >= 0:
            first, volume, chance, flags = lvl.sound_infos[m]
            lvl.sound_infos[m] = (first, volume, chance, (flags & ~3) | 1)


def load_ps1(psx_dir, name):
    """The PlayStation level, if there is one with sound samples."""
    if psx_dir is None or not os.path.exists(os.path.join(psx_dir, name + ".PSX")):
        return None
    lvl = trpsx.load(psx_dir, name)
    return lvl if lvl.samples else None


def report_sounds(name, sounds, size):
    """Prints where the samples come from and the sound RAM they take."""
    c = sounds.counts
    print(f"{name}: {c['ps1']} sound samples the PlayStation's, {c['decoded']} those decoded here, "
          f"{c['saturn']} the original's, {c['none']} unplayed; {size} bytes, "
          f"{sounds.budget - size} of sound RAM spare")


# Textured faces' draw mode as the renderer draws them (render.cpp gTexturePmod:
# 4-bit colour tables, gouraud, the fast shrink).
TEXTURE_PMOD = 0x100C


def ring_meshes(lvl):
    """The level's meshes that only the inventory's ring draws: its models', no other model's nor a static's."""
    ring = {ITEM[n] for n in ITEM if n.startswith("INV_")}
    mine, others = set(), {s["mesh"] for s in lvl.static_meshes}
    for m in lvl.models:
        (mine if m["type"] in ring else others).update(range(m["start"], m["start"] + m["count"]))
    return mine - others


def ring_orders(lvl, meshes):
    """The orders the faces of the inventory's items are drawn in (ringorder.section)."""
    names = {t: n for n, t in ITEM.items() if n.startswith("INV_") and n not in ringorder.NEVER}
    items = [(m["type"], meshes[m["start"]:m["start"] + m["count"]]) for m in lvl.models if m["type"] in names]
    if not items:
        return b""
    out, without = ringorder.section(items)
    if without:
        raise ValueError(f"{lvl.name}: no order in tools/ringorder.txt for {', '.join(names[t] for t in without)}: "
                         "python -I tools/ringorder.py")
    print(f"{lvl.name}: {len(out)} bytes of orders for {len(items)} items of the inventory's")
    return out


def mesh_store(data, records, crystal=None, far=(), dry=None, mips=(), plants=(), reach=(), view=b"", ring=(),
               doors=(), nudges=None, orders=b""):
    """The packed level's meshes as the renderer reads them (meshstore.py):
    records, each level mesh's in order (Packer.mesh_records), each different
    one once, with the level's mesh indices to them; crystal: what makes the
    save crystal's section from those indices (Packer.crystal_section); far:
    the distant dead bodies' records (Packer.far_bodies), after the level's,
    and their table (renderer/bodies.h BodyFar: a count, then each one's rest
    animation, record and distance); dry: Lara's points above the water while
    she treads (waterline.py), by level mesh index; mips: the panels drawn
    simpler far off (Packer.mip_records), their records after the level's, and
    their table (renderer/types.h MeshMip: a count and a pad, then each
    one's); plants: the trees (Packer.plants), their records after the level's, and their table (renderer/types.h
    MeshPlant: a count and a pad, then each one's); reach: the statics reaching through a portal of their room
    (Packer.reach: room << 8 | index and the room beyond, a count first) and the doors that do (doors_reach_out, their
    count second, their pairs after); view: viewfaces.section's; ring: ring_meshes',
    whose records go last unless something else draws them too; nudges: Packer.nudges; orders:
    ring_orders'."""
    counts = struct.unpack_from(">I14H", data, 0)[1:]
    offsets = struct.unpack_from(">35I", data, 32)
    place = {}
    index = [place.setdefault(record, len(place)) for record in records]
    textures = [struct.unpack_from(">5H", data, offsets[15] + 16 * i) for i in range(counts[8])]
    palette = struct.unpack_from(">256H", data, offsets[0])
    table = [(anim, place.setdefault(record, len(place)), at) for anim, record, at in far]
    bodies = struct.pack(f">H{3 * len(table)}H", len(table), *[x for row in table for x in row]) if table else b""
    by_record = {}
    for i, words in (dry or {}).items():
        if by_record.setdefault(index[i], words) != words:
            raise ValueError(f"mesh record {index[i]}: two waterlines")
    panels = b""
    for mesh, sides, levels in mips:
        rows = [(index[mesh] if record is None else place.setdefault(record, len(place)), below)
                for record, below in levels]
        panels += struct.pack(">2H6i", mesh, len(rows), *sides) + b"".join(struct.pack(">2H", *r) for r in rows)
    panels = struct.pack(">2H", len(mips), 0) + panels if mips else b""
    small = b"".join(struct.pack(">4H6h12B", mesh, px, index[mesh], place.setdefault(far, len(place)),
                                 *[c for n in planes for c in n], *[c for r in runs for c in r])
                     for mesh, far, px, planes, runs in plants)
    small = struct.pack(">2H", len(plants), 0) + small if plants else b""
    out = struct.pack(">2H", len(reach), len(doors)) if reach or doors else b""
    out += b"".join(struct.pack(">2H", *r) for r in [*sorted(reach), *doors])
    drawn = {r for i, r in enumerate(index) if i not in ring} | {r for _, r, _ in table} | set(by_record)
    drawn |= {place[f] for _, f, *_ in plants} | {place[r] for _, _, levels in mips for r, _ in levels if r is not None}
    alone = {index[i] for i in ring} - drawn
    return meshstore.build(list(place), index, textures, palette, TEXTURE_PMOD,
                           crystal(index, data) if crystal else b"", bodies, by_record, panels, small, out, view,
                           alone, nudges, orders)


def write_mesh_record(out, name, center, radius, vertices, normals, intensities, quads, tris, cards=(), back=0,
                      seam_reach=0):
    """A mesh's record for the renderer's store (common.h Mesh's layout): the
    header (how far back its parent's job lies, in groups of 4 vertices, and
    its cards' count last),
    vertices, their lighting (normals as 8-bit vectors for meshes lit by the
    room's lights, or shades for pre-lit ones, or neither), quads
    [(flags, idx)], triangles [(flags, idx, arrangement)], and cards
    [(half, flags, length)] whose four vertices each are the last (length: a
    facing card's, else 0; renderer/faces.h: the renderer's mesh store's
    alone). seam_reach: how far from its centre its corners on its parent's
    can lie."""
    n = len(vertices)
    if n > 255 or len(cards) > 255 or back % 4 or back > facepack.MESH_NEAR_CUT * 4:
        raise ValueError(f"{name}: {n} vertices, {len(cards)} cards, {back} vertices back")
    lighting = MESH_LIGHT_NORMALS if normals else MESH_LIGHT_SHADES if intensities else 0
    intensity = sum(intensities) // len(intensities) if intensities else 0
    # the bound: every vertex lies within it (the radius is for collision,
    # and often leaves vertices out); a card's corners lie no farther from
    # its ends in x or y than half its width, so within root 2 halves
    cx, cy, cz = center
    reach = [math.sqrt((x - cx) ** 2 + (y - cy) ** 2 + (z - cz) ** 2) for x, y, z in vertices]
    for k, (half, _, length) in enumerate(cards):
        end = n - 4 * len(cards) + 4 * k
        reach += [reach[end] + 1.42 * half, reach[end + 1] + length + 1.42 * half]
    reach.append(seam_reach)
    bound = math.ceil(max(reach, default=0))
    if bound > 0x7FFF:
        raise ValueError(f"{name}: bounding radius {bound}")
    out.pack("4hH2B3h2B", cx, cy, cz, radius, intensity, n, lighting, len(quads), len(tris), bound, back // 4, len(cards))
    for v in vertices:
        out.pack("3h", *v)
    if lighting == MESH_LIGHT_NORMALS:
        for q in normals:   # 16384 long; 127 here
            out.pack("4b", *(max(-127, min(127, c >> 7)) for c in q), 0)
    elif lighting == MESH_LIGHT_SHADES:
        out.pack(f"{n}B", *(max(0, min(255, i >> 5)) for i in intensities))
        if n & 1:
            out.pack("B", 0)
    for packed, idx in quads:
        out.pack("H4B", packed, *idx)
    for packed, idx, arrangement in tris:
        out.pack("H4B", packed, *idx, arrangement)
    for half, packed, length in cards:
        out.pack("HH", half | (length + 1) // 2 << 8, packed)


def mark_empty(lvl):
    """The rooms the level gives nothing to draw, faces, sprites, statics or items, room.empty: a skylight's shaft
    (Tomb of Tihocan's 48 and 51), where only the sky would be, and with nothing drawn the frame before shows;
    the walk paints their windows black, as retail's cleared frame has them. Read from the level as it comes,
    before the packer moves faces out of rooms (water, floors on VDP2). Not where the frame is erased: Lost
    Valley and the levels with floors on VDP2 (render.cpp gSceneSwept; the Cistern's 47, 52, 74 and 138 are
    black already), nor the title, which walks no rooms."""
    placed = {it["room"] for it in lvl.items}
    for room in lvl.rooms:
        room.empty = not (room.quads or room.triangles or room.sprites or room.static_meshes or room.index in placed)


# Dark rock, a fifth of it black or more, and brightly lit somewhere: a level added to every channel past the base light turned its cracks grey where the
# PlayStation, multiplying, leaves them black. Its colours are held at light DARK_ROCK_LIGHT of 128 instead of
# BASE_LIGHT, and the game fits its shades to them at every light (TEX_ATTR_DARK_ROCK, planepack.rock_adds).
DARK_ROCK = {"LEVEL10A": (2, 7, 10, 11, 12, 73, 77, 78, 80, 83, 84, 88), "LEVEL10B": (46, 47, 51, 54, 55, 56, 87, 93, 114),
             "LEVEL10C": (43, 44, 49, 52, 53, 54, 76, 77, 78, 79, 81, 104)}
DARK_ROCK_LIGHT = 128


# Room textures that are rock running out into the black of the sky. Remix brightens past the base light by adding to
# every texel, where the PlayStation multiplies, so their black came out as grey squares: their corners go no
# lighter than the base, and the same corners of the faces beside them too, so no seam shows.
SKY_EDGES = {"LEVEL8C": (26, 33, 66)}


def dim_sky_edges(lvl):
    """SKY_EDGES' corners held at the base light, in the corners' fine lights (cornerfit). Call after cornerfit."""
    textures = SKY_EDGES.get(lvl.name, ())
    at = lambda room, v: (room.x + v[0], v[1], room.z + v[2])
    edge = {at(room, room.vertices[i]) for room in lvl.rooms
            for face in room.quads + room.triangles for n in (3 if len(face) == 4 else 4,) if face[n] in textures
            for i in face[:n]}
    dimmed = 0
    for room in lvl.rooms:
        for v, light in room.fine.items():
            if at(room, v) in edge and light > planepack.PS1_BASE:
                room.fine[v] = float(planepack.PS1_BASE)
                dimmed += 1
    if edge:
        print(f"{lvl.name}: {dimmed} corners of the sky's rock edge held at the base light")


# Gouraud takes at most 16 of 31 steps off a colour, so stone with more red than that stays red where water's fade
# should have it black: water's rooms draw it with its red held to WET_CAP. WET_RED 128 (of 256) is the PlayStation's
# own multiply, which turns near stone green too.
WET_RED = int(os.environ.get("WET_RED", "256"))
WET_CAP = int(os.environ.get("WET_CAP", "16"))
WET_TABLES = True       # a colour table of its own for each texture water's rooms draw; not on hue rows, which have a copy for water


WET_SIGHT = int(os.environ.get("WET_SIGHT", 1))     # doorways from water to the dry rooms seen in its colours from under it
WET_TEXTURES = 288      # renderer/frame.h MAX_ROOM_TEXTURES


def wet(c):
    return c & 0xFFE0 | min((c & 31) * WET_RED + 128 >> 8, WET_CAP)


def wet_textures(lvl):
    """The faces of water's rooms on textures of their own: the same texels, a colour table more (wet_red). An animated
    texture stays, its range counts on it. So for the textures of the dry rooms up to WET_SIGHT doorways from water: their
    faces keep them, and are drawn in the copy's colour table while the camera is under water (Texture.pad)."""
    animated = {t for first, last in lvl.anim_ranges for t in range(first, last + 1)}
    of = {}

    def own(tex):
        if tex in animated:
            return tex
        if tex not in of:
            of[tex] = len(lvl.room_textures)
            lvl.room_textures.append(dict(lvl.room_textures[tex], wet=True))
            lvl.room_textures[tex]["twin"] = of[tex]
        return of[tex]
    for room in lvl.rooms:
        if room.flags & 1:
            room.quads = [(*q[:4], own(q[4]), *q[5:]) for q in room.quads]
            room.triangles = [(*t[:3], own(t[3]), *t[4:]) for t in room.triangles]
    under = len(of)
    seen = {i for i, room in enumerate(lvl.rooms) if room.flags & 1}
    for _ in range(WET_SIGHT):
        near = sorted({p[0] for i in seen for p in lvl.rooms[i].portals} - seen)
        for tex in sorted({q[4] for i in near for q in lvl.rooms[i].quads} |
                          {t[3] for i in near for t in lvl.rooms[i].triangles}):
            if tex in of or len(lvl.room_textures) < WET_TEXTURES:
                own(tex)
        seen |= set(near)
    if len(of) > under:
        print(f"{lvl.name}: {len(of) - under} textures again for the rooms seen from water, {len(lvl.room_textures)} in all")
    if of:
        print(f"{lvl.name}: {under} textures again for water's rooms, their red at {WET_RED} of 256, {WET_CAP} at most")


# An item is drawn with its own room alone, as in the original. The hanging cabin of Natla's Mines is room 94's, a floor
# under the open air of room 30 where it hangs and falls: it went from the picture whenever that floor did.
ITEM_ROOMS = {"LEVEL10A": {84: ("CABIN", 94, 30)}}     # level: {item: (its type, its room, the room it stands in)}


def items_rooms(lvl):
    for i, (kind, room, stands) in ITEM_ROOMS.get(lvl.name, {}).items():
        item = lvl.items[i]
        if (item["type"], item["room"]) != (ITEM[kind], room):
            sys.exit(f"{lvl.name}: item {i} is no {kind} of room {room}")
        item["room"] = stands


def main():
    data_dir, name, out_path = sys.argv[1:4]
    lvl = trsat.load(data_dir, name)
    if name not in ("TITLE", "LEVEL3A") and not planepack.plan_for(name):
        mark_empty(lvl)
    if os.environ.get("PS1_PALETTE") == "1" and len(sys.argv) > 4 and os.path.exists(os.path.join(sys.argv[4], name + ".PSX")):
        lvl.ps1_there = ps1art.faces_there(lvl, trpsx.load(sys.argv[4], name))
        lvl.ps1_clear = ps1art.see_through(lvl)
    if os.environ.get("PS1_LIGHTING") == "1":
        if len(sys.argv) <= 4 or not os.path.exists(os.path.join(sys.argv[4], name + ".PSX")):
            sys.exit("PS1_LIGHTING=1 needs the PlayStation's level")
        psx = trpsx.load(sys.argv[4], name)
        ps1_light(lvl, psx)
        rooms = lightfix.load_rooms(name)      # the rooms' own lights as changed in the curve tool (saturn/lights/)
        darkened = set()
        touched = lightfix.relight_rooms(lvl, psx, rooms, darkened)   # their change on the rooms' corners
        lightfix.apply_rooms(lvl, rooms)                          # and the lists, for Lara and the objects
        itemtables.apply(lvl)                                     # the items' own light, matched to the PlayStation's
        if os.environ.get("FINE_LIGHT") == "1":
            import cornerfit
            # the curve tool's option 3 keeps every changed corner; a darkened room's always stay
            keep = touched if os.environ.get("LIGHTS_LAST") == "1" else darkened
            for room, lights in zip(lvl.rooms, cornerfit.fit(lvl, psx, name, keep)):
                room.fine = lights
            dim_sky_edges(lvl)
    fix_triggers(lvl)
    ps1_gaps(lvl, data_dir)
    items_rooms(lvl)
    ps1_lara(lvl)
    borrow_title_glyphs(lvl, data_dir)
    read_camera_frames(lvl, data_dir)
    spec = os.environ.get("LARA_START")
    if spec and "@" in spec:
        # room@x:y:z[:yaw], the yaw in hex as the overlay's scene page shows it (bf2f), to the nearest quarter turn
        room, pos = spec.split("@")
        x, y, z, *yaw = pos.split(":")
        lara = next(it for it in lvl.items if it["type"] == ITEM["LARA"])
        lara.update(room=int(room), x=int(x), y=int(y), z=int(z))
        if yaw:
            lara["rotation"] = (round(int(yaw[0], 16) / 0x4000) * 0x4000) & 0xFFFF
    elif spec:
        start = [int(v) for v in spec.split(":")]
        move_lara(lvl, start[0], tuple(start[1:3]) if len(start) >= 3 else None)
        if len(start) == 4:
            lara = next(it for it in lvl.items if it["type"] == ITEM["LARA"])
            lara["rotation"] = (round(start[3] / 90) * 0x4000) & 0xFFFF
    for placed in filter(None, os.environ.get("ITEMS_AT", "").split(",")):     # a test's: item@room:x:y:z
        item, at = placed.split("@")
        room, x, y, z = (int(v) for v in at.split(":"))
        lvl.items[int(item)].update(room=room, x=x, y=y, z=z)
        lvl.items[int(item)]["flags"] &= ~0x100     # not hidden until triggered
    swap = os.environ.get("CREATURES_AS")       # a test's: every creature made this item, to walk the level in peace
    if swap:
        creatures = {ITEM[n] for n in trsat.CREATURES}
        for it in lvl.items:
            if it["type"] in creatures:
                it["type"] = ITEM[swap]
    triggered = list(filter(None, os.environ.get("START_TRIGGER", "").split(",")))
    if triggered:
        start_trigger(lvl, [int(i) for i in triggered if i.isdigit()],
                      [int(i[4:]) for i in triggered if i.startswith("flip")],
                      tuple(int(v) for v in os.environ["TRIGGER_AT"].split(":")) if os.environ.get("TRIGGER_AT") else None,
                      "end" in triggered)
    close_gaps(lvl)
    fix_walls(lvl)
    cut_walls(lvl)
    cut_slopes(lvl)
    cut_walls_evenly(lvl)
    split_faces(lvl)
    close_black_gaps(lvl)
    plan = planepack.plan_for(name)
    plane_tiles = planepack.take_faces(lvl, plan) if plan else None
    if os.environ.get("SHIMMERS") != "0":
        take_water(lvl)
    if plan and os.environ.get("PLANES") != "0":
        take_floor_rooms(lvl, plan.heights)
        take_masks(lvl, plan.heights, plan.rims)
    if BASE_LIGHT is not None and WET_TABLES and (WET_RED < 256 or WET_CAP < 31):
        wet_textures(lvl)
    ps1 = load_ps1(sys.argv[4] if len(sys.argv) > 4 else None, name)
    if ps1:
        ps1_sounds(lvl, ps1)
    switch_sounds(lvl)
    restart_sounds(lvl)
    burst_sound(lvl)
    sounds = sfx.Sfx(lvl, ps1)
    ps1_art = None
    if os.environ.get("PS1_PALETTE") == "1":
        if len(sys.argv) <= 4 or not os.path.exists(os.path.join(sys.argv[4], name + ".PSX")):
            sys.exit("PS1_PALETTE=1 needs the PlayStation's level")
        ps1_art = trpsx.load(sys.argv[4], name)
    if ps1_art or BASE_LIGHT is not None:
        ps1_objects(lvl, ps1_art)
    packer = Packer(lvl, sounds, os.environ.get("OBJECT_ART") == "1", ps1_art)
    data = packer.crystal_rings(packer.pack())
    planepack.write_art(os.path.splitext(out_path)[0], lvl, packer.textures, plane_tiles)
    report_sounds(name, sounds, len(packer.sfx))
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    with trsat.write_new(out_path) as f:
        f.write(data)
    tex_path = os.path.splitext(out_path)[0] + ".TEX"
    with trsat.write_new(tex_path) as f:
        f.write(packer.textures.blob)
    sub_path = os.path.splitext(out_path)[0] + ".SUB"
    detail = packer.textures.detail_set()
    with trsat.write_new(sub_path) as f:
        f.write(detail + packer.textures.shade_tables())
    spare = vram_check(name, len(packer.textures.blob), len(detail), len(lvl.item_tex_data))
    sfx_path = os.path.splitext(out_path)[0] + ".SFX"
    with trsat.write_new(sfx_path) as f:
        f.write(packer.sfx)
    with trsat.write_new(os.path.splitext(out_path)[0] + ".ITX") as f:
        f.write(lvl.item_tex_data)
    report = [] if os.environ.get("WATERLINE_REPORT") else None
    dry = waterline.masks(lvl, packer.records, ITEM, report)
    for row in report or ():
        print("waterline: %s joint %d, mesh %d: %d points, %d above the water, %d that cross it" % row)
    store = mesh_store(data, packer.records, packer.crystal_section, packer.far, dry, packer.mips, packer.plants,
                       packer.reach, packer.view_faces, ring_meshes(lvl), doors_reach_out(lvl), packer.nudges,
                       ring_orders(lvl, packer.meshes))
    with trsat.write_new(os.path.splitext(out_path)[0] + ".MSH") as f:
        f.write(store)
    print(f"{name}: {len(data)} bytes -> {out_path}, {len(packer.textures.blob)} bytes -> {tex_path}, "
          f"{len(lvl.room_tex_sub)} bytes -> {sub_path}, {len(packer.sfx)} bytes -> {sfx_path}, "
          f"{len(packer.textures.entries)} textures ({spare} slots of VDP1 VRAM spare), "
          f"{len(store)} bytes of meshes for the renderer")


if __name__ == "__main__":
    main()
