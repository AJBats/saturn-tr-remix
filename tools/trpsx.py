"""Read the PlayStation Tomb Raider's level files (PSXDATA/*.PSX) far enough
to compare them with the Saturn's: textures, rooms and their faces, meshes,
animations and their commands, models, object textures, cameras, sound
sources, items, sound samples and the sound map and infos. The layout
follows OpenLara's loadTR1_PSX (external_resources/OpenLara/src/format.h).

Usage: python tools/trpsx.py <PSXDATA dir> <LEVEL>   (prints a summary)
"""
import os
import struct
import sys

MAGIC = 0x56414270
TILE_SIZE = 256 * 256 // 2  # 4-bit indices
TILE_COUNT = 13
CLUT_COUNT = 1024


class Reader:
    def __init__(self, data, pos=0):
        self.data = data
        self.pos = pos

    def unpack(self, fmt):
        v = struct.unpack_from("<" + fmt, self.data, self.pos)
        self.pos += struct.calcsize("<" + fmt)
        return v

    def u8(self): return self.unpack("B")[0]
    def u16(self): return self.unpack("H")[0]
    def s16(self): return self.unpack("h")[0]
    def u32(self): return self.unpack("I")[0]
    def s32(self): return self.unpack("i")[0]

    def skip(self, count, size):
        self.pos += count * size

    def raw(self, n):
        v = self.data[self.pos:self.pos + n]
        self.pos += n
        return v


class Room:
    def __init__(self, index):
        self.index = index
        self.vertices = []   # (x, y, z, luminance 0..255: 255 bright)
        self.quads = []      # (v0, v1, v2, v3, texture) in the PC order
        self.triangles = []  # (v0, v1, v2, texture)
        self.sprites = []
        self.lights = []
        self.static_meshes = []
        self.portals = []    # (room, normal(xyz), [4 x (xyz)]), the corners from the room's x and z, as tools/trsat.py's


class Level:
    pass


def read_room(r, index):
    room = Room(index)
    room.x, room.z, room.y_bottom, room.y_top = r.s32(), r.s32(), r.s32(), r.s32()
    size = r.u32()
    start = r.pos
    r.u16()
    for _ in range(r.u16()):
        room.vertices.append(r.unpack("hhhH"))
    for _ in range(r.u16()):
        v = r.unpack("4HH")
        # quads are strips on the PlayStation: swap to the PC's order
        room.quads.append((v[0], v[1], v[3], v[2], v[4]))
    for _ in range(r.u16()):
        room.triangles.append(r.unpack("4H"))
    for _ in range(r.u16()):
        room.sprites.append(r.unpack("2H"))
    r.pos = start + size * 2

    for _ in range(r.u16()):
        v = r.unpack("H15h")
        room.portals.append((v[0], v[1:4], [v[4 + 3 * i:7 + 3 * i] for i in range(4)]))
    room.z_sectors, room.x_sectors = r.u16(), r.u16()
    # (floor_index, box_index, room_below, floor, room_above, ceiling), as tools/trsat.py's
    room.sectors = [r.unpack("HHBbBb") for _ in range(room.z_sectors * room.x_sectors)]
    room.ambient = r.u16()
    for _ in range(r.u16()):
        x, y, z, intensity, _pad, radius = r.unpack("iiiHHi")
        room.lights.append((x, y, z, intensity, radius))
    for _ in range(r.u16()):
        x, y, z, rotation, intensity, mesh, _pad = r.unpack("iiiHHHH")
        room.static_meshes.append(dict(x=x, y=y, z=z, rotation=rotation, intensity=intensity, mesh=mesh))
    room.alternate = r.s16()
    room.flags = r.u16()
    return room


def load(data_dir, name):
    data = open(os.path.join(data_dir, name + ".PSX"), "rb").read()
    lvl = Level()
    lvl.name = name
    r = Reader(data)

    lvl.samples = []
    if struct.unpack_from("<I", data, 4)[0] == MAGIC:
        r.pos = 16
        tex_offset = r.u32()
        count = struct.unpack_from("<H", data, 22)[0]
        r.pos = 2086 + count * 512
        sizes = [r.u16() * 8 for _ in range(count)]
        pos = 2600 + count * 512
        for size in sizes:
            lvl.samples.append(data[pos:pos + size])  # PlayStation ADPCM
            pos += size
        r.pos = tex_offset + 8
    else:
        r.pos = 8  # cutscenes: no sounds

    lvl.tiles = [r.raw(TILE_SIZE) for _ in range(TILE_COUNT)]
    lvl.cluts = [r.unpack("16H") for _ in range(CLUT_COUNT)]

    r.u32()
    lvl.rooms = [read_room(r, i) for i in range(r.u16())]
    n = r.u32()
    lvl.floor = list(r.unpack(f"{n}H"))
    lvl.mesh_data = r.raw(r.u32() * 2)
    lvl.mesh_offsets = list(r.unpack(f"{r.u32()}I"))
    lvl.anims = []
    for _ in range(r.u32()):
        v = r.unpack("IBBHiiHHHHHHHH")
        lvl.anims.append(dict(frame_offset=v[0], frame_rate=v[1], frame_size=v[2], state=v[3], speed=v[4],
                              accel=v[5], frame_begin=v[6], frame_end=v[7], next_anim=v[8], next_frame=v[9],
                              states_count=v[10], states_start=v[11], commands_count=v[12],
                              commands_start=v[13]))
    lvl.states = [r.unpack("3H") for _ in range(r.u32())]
    lvl.ranges = [r.unpack("4h") for _ in range(r.u32())]
    n = r.u32()
    lvl.commands = list(r.unpack(f"{n}h"))
    r.skip(r.u32(), 4)  # mesh tree
    lvl.frames = list(r.unpack(f"{r.u32()}H"))
    lvl.models = []
    for _ in range(r.u32()):
        t, count, start, node, frame, anim = r.unpack("IHHIIH")
        r.u16()
        lvl.models.append(dict(type=t, count=count, start=start, node=node, frame=frame, anim=anim))
    lvl.static_meshes = []
    for _ in range(r.u32()):
        sid, mesh = r.u32(), r.u16()
        lvl.static_meshes.append(dict(id=sid, mesh=mesh, vbox=r.unpack("6h"), cbox=r.unpack("6h"), flags=r.u16()))

    lvl.object_textures = []
    for _ in range(r.u32()):
        x0, y0, clut, x1, y1, tile, x2, y2, _u, x3, y3, attribute = r.unpack("BBHBBHBBHBBH")
        lvl.object_textures.append(dict(clut=clut, tile=tile & 0x3FFF, attribute=attribute,
                                        uv=[(x0, y0), (x1, y1), (x2, y2), (x3, y3)]))

    lvl.sprite_textures = []
    for _ in range(r.u32()):
        l, t, rgt, b, clut, tile, u0, v0, u1, v1 = r.unpack("4hHH4B")
        lvl.sprite_textures.append(dict(clut=clut, tile=tile & 0x3FFF, uv=[(u0, v0), (u1, v0), (u0, v1), (u1, v1)]))
    r.skip(r.u32(), 8)  # sprite sequences
    lvl.cameras = [r.unpack("iiihH") for _ in range(r.u32())]
    lvl.sound_sources = [r.unpack("iiiHH") for _ in range(r.u32())]
    count = r.u32()
    # pathfinding boxes (z from, z to, x from, x to, floor, overlap index and flags), their overlap lists and
    # zones, as tools/trsat.py's
    lvl.boxes = [r.unpack("iiiihH") for _ in range(count)]
    lvl.overlaps = list(r.unpack(f"{r.u32()}H"))
    lvl.zones = {}
    for flipped in (False, True):
        for tag in ("GND_ZONE", "GND_ZON2", "FLY_ZONE"):
            lvl.zones[(tag, flipped)] = list(r.unpack(f"{count}H"))
    # animated textures: ranges of object textures shown in turn
    words = list(r.unpack(f"{r.u32()}H"))
    lvl.anim_ranges, at = [], 1
    for _ in range(words[0] if words else 0):
        lvl.anim_ranges.append(words[at + 1:at + 2 + words[at]])
        at += 2 + words[at]
    lvl.items = []
    for _ in range(r.u32()):
        t, room, x, y, z, rot, inten, flags = r.unpack("HHiiihhH")
        lvl.items.append(dict(type=t, room=room, x=x, y=y, z=z, rotation=rot, intensity=inten, flags=flags))
    lvl.sound_map = list(r.unpack("256h"))
    lvl.sound_infos = [r.unpack("4H") for _ in range(r.u32())]
    return lvl


class Mesh:
    """A mesh from the mesh data: vertices, a light per vertex (0 bright, 8191 black) or normals, and faces as
    (vertex numbers, texture); a quad's corners go round it, a b c d, while its texture's go in rows (a b get the
    first two, d c the last two). Textures under 256 are one texel, a colour."""

    def __init__(self, data, offset):
        r = Reader(data, offset)
        self.center = r.unpack("3h")
        self.radius, self.flags = r.s16(), r.u16()
        count = r.s16()
        n = abs(count)
        self.vertices = [r.unpack("4h")[:3] for _ in range(n)]
        self.normals = [r.unpack("4h")[:3] for _ in range(n)] if count > 0 else None
        self.intensities = None if count > 0 else [r.s16() for _ in range(n)]
        self.quads = [(v[:4], v[4] & 0x7FFF) for v in (r.unpack("5H") for _ in range(r.u16()))]
        self.triangles = [(v[:3], v[3] & 0x7FFF) for v in (r.unpack("4H") for _ in range(r.u16()))]


def meshes(lvl):
    return [Mesh(lvl.mesh_data, off) for off in lvl.mesh_offsets]


def texel(lvl, tile, x, y):
    b = lvl.tiles[tile][(y * 256 + x) // 2]
    return (b >> 4) if (x & 1) else (b & 15)


def texture_rect(t):
    xs = [u for u, v in t["uv"]]
    ys = [v for u, v in t["uv"]]
    return min(xs), min(ys), max(xs) + 1, max(ys) + 1


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    lvl = load(sys.argv[1], sys.argv[2])
    faces = sum(len(r.quads) + len(r.triangles) for r in lvl.rooms)
    print(f"{lvl.name}: {len(lvl.rooms)} rooms, {faces} room faces, {len(lvl.object_textures)} object textures, "
          f"{len(set(t['clut'] for t in lvl.object_textures))} cluts used, {len(lvl.samples)} samples "
          f"({sum(map(len, lvl.samples))} bytes ADPCM)")


if __name__ == "__main__":
    main()
